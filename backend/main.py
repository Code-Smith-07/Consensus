import asyncio
import json
import os
import secrets
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from time import monotonic

import asyncpg
from fastapi import APIRouter, Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from . import agents, lab, model
from .game import Game, Settings
from .example import example_review

cfg = Settings.load(os.getenv("CONFIG_PATH", "config.yml"))
rooms = set()
match_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app):
    async with asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=5) as pool:
        app.state.db = pool
        await pool.execute(Path(__file__).with_name("schema.sql").read_text())
        app.state.settings = await model.prepare(cfg)
        yield
        for room in list(rooms):
            if room.task:
                room.task.cancel()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class Room:
    def __init__(self, settings, protocol=None):
        self.id = uuid.uuid4()
        self.invite = secrets.token_urlsafe(18) if protocol else None
        self.game = Game(protocol.settings(settings.ollama_model) if protocol else settings)
        self.predictions = {}
        self.agents = agents.assign(self.game.roles)
        if protocol and protocol.profile != "random":
            for agent in self.agents.values():
                agent.profile = protocol.profile
        self.clients = {}
        self.tokens = {}
        self.lock = asyncio.Lock()
        self.task = None
        self.jobs = []
        self.changed = asyncio.Event()
        self.replies = set()
        self.recommendations = {}
        self.contributions = {}
        self.addressed = {}

    async def log(self, kind, player=None, **payload):
        await app.state.db.execute(
            "INSERT INTO events(experiment_id,round_number,kind,player,payload) VALUES($1,$2,$3,$4,$5)",
            self.id, self.game.round, kind, player, json.dumps(payload))

    def disconnect(self, player, ws):
        # A previous socket can close after its replacement has already joined.
        if self.clients.get(player) is not ws:
            return
        del self.clients[player]
        if self.game.phase == "waiting":
            self.tokens.pop(player, None)
            if not self.clients and not self.invite:
                rooms.discard(self)

    async def broadcast(self, only=None):
        for p, ws in list(self.clients.items()):
            if only and only != p:
                continue
            try:
                view = self.game.view(p, monotonic())
                if self.game.phase == "results" and self.game.cfg.reveal:
                    view["prediction"] = self.predictions.get(p)
                await asyncio.wait_for(ws.send_json({**view, "token": self.tokens[p]}), timeout=1)
            except (OSError, RuntimeError, WebSocketDisconnect, TimeoutError):
                self.disconnect(p, ws)

    async def phase_changed(self):
        g = self.game
        if g.phase == "discussion":
            self.recommendations.clear()
            self.contributions.clear()
            self.addressed.clear()
        if g.phase == "voting":
            for agent in self.agents.values():
                agent.remember(self.transcript())
        if g.phase == "results":
            self.agents.clear()
        self.jobs = agents.schedule(g, monotonic()) if g.deadline else []
        self.changed.set()
        await self.log(g.phase, history=g.history, winner=g.winner, reason=g.reason)
        await self.broadcast()

    async def act(self, p, action, source="human", *, reply=None, decision=None, elapsed_ms=None):
        g = self.game
        if (g.phase == "results" and g.cfg.reveal and action.get("type") == "predict"
                and p not in self.predictions and action.get("round") == g.round):
            answers = lab.score(g.roles, p, action.get("guesses"))
            if answers:
                await self.log("prediction", p, answers=answers)
                self.predictions[p] = answers
                await self.broadcast(only=p)
            return
        timing = {} if elapsed_ms is None else {"elapsed_ms": elapsed_ms}
        if g.act(p, action, monotonic()):
            if action["type"] == "chat":
                text = g.messages[-1]["text"]
                details = {"reply_to": action["reply_to"]} if action.get("reply_to") else {}
                if reply:
                    self.contributions[p, text] = reply.contribution
                    if reply.addressee:
                        details = dict(reply_to=reply.addressee, evidence=reply.evidence)
                if decision:
                    self.recommendations[p] = decision
                    details = dict(recommends=decision.choice, reason=decision.reason, evidence=decision.evidence)
                await self.log("chat", p, source=source, text=text, **details, **timing)
                if source == "human" and action.get("reply_to") in self.agents:
                    self.schedule_answer(action["reply_to"], p, text, monotonic())
            else:
                details = dict(reason=decision.reason, evidence=decision.evidence) if decision and decision.evidence else {}
                await self.log("vote", p, source=source, choice=g.ballots[p], **details, **timing)
                if len(g.ballots) == 3:
                    g.advance(monotonic())
                    await self.phase_changed()
                    return
            await self.broadcast(only=p if action["type"] == "vote" else None)

    def schedule_answer(self, target, speaker, text, now):
        # One direct response per agent per round. Agent turns cannot trigger a loop.
        if target in self.addressed:
            return
        cutoff = next((t for t, p, kind in self.jobs if p == target and kind == "recommend"), now)
        delay = 2 + secrets.randbelow(2000) / 1000
        if cutoff - now < delay + 2:
            return
        self.addressed[target] = (speaker, text, cutoff)
        self.jobs = [job for job in self.jobs if job[1:] != (target, "reply")]
        self.jobs.append((now + delay, target, "direct"))
        self.jobs.sort()
        self.changed.set()

    def transcript(self):
        recommendations = {(p, d.recommendation(p)) for p, d in self.recommendations.items()}
        public = ((m["player"], m["text"]) for m in self.game.messages)
        return tuple((p, self.contributions.get((p, text), text)) for p, text in public
                     if (p, text) not in recommendations)

    async def agent_action(self, player, phase, round_number, kind):
        # Take a public snapshot before awaiting inference. Never hold the room lock
        # during inference. The rules reject late actions and stale round numbers.
        g = self.game
        if g.phase != phase or g.round != round_number:
            return
        agent = self.agents[player]
        args = (g.cfg.ollama_model, g.deadline, self.transcript())
        reply = decision = None
        started = monotonic()
        if kind in ("reply", "direct"):
            target = None
            if kind == "direct":
                speaker, text, cutoff = self.addressed[player]
                args = (g.cfg.ollama_model, cutoff, self.transcript())
                target = (speaker, text)
            totals = g.history[-1] if g.history else None
            reply = await agent.chat(*args, round_number, totals, target=target)
            action = dict(type="chat", text=reply.text, round=round_number, reply_to=reply.addressee)
            source = reply.source
        else:
            decision = self.recommendations.get(player) or await agent.vote(*args)
            source = decision.source
            if kind == "recommend":
                if not decision.evidence:
                    return
                action = dict(type="chat", text=decision.recommendation(player), round=round_number)
            else:
                action = dict(type="vote", choice=decision.choice, round=round_number)
        elapsed = round((monotonic() - started) * 1000)
        async with self.lock:
            if kind == "direct" and monotonic() >= cutoff:
                return
            await self.act(player, action, source, reply=reply, decision=decision, elapsed_ms=elapsed)

    async def run(self):
        g = self.game
        try:
            while g.deadline:
                wake = min(g.deadline, self.jobs[0][0]) if self.jobs else g.deadline
                self.changed.clear()
                try:
                    await asyncio.wait_for(self.changed.wait(), max(0, wake - monotonic()))
                    continue
                except TimeoutError:
                    pass
                async with self.lock:
                    now = monotonic()
                    if not g.deadline:
                        break
                    if now >= g.deadline:
                        g.advance(now)
                        await self.phase_changed()
                    elif self.jobs and self.jobs[0][0] <= now:
                        _, player, kind = self.jobs.pop(0)
                        job = asyncio.create_task(self.agent_action(player, g.phase, g.round, kind))
                        self.replies.add(job)
                        job.add_done_callback(self.replies.discard)
            await asyncio.sleep(300)  # brief reconnect window on the results page
        finally:
            for job in self.replies:
                job.cancel()
            rooms.discard(self)


async def join(ws, token, invite=None):
    async with match_lock:
        room = next((r for r in rooms if token and token in r.tokens.values()), None)
        if token and (room is None or room.invite != invite):
            await ws.send_json({"expired": True})
            return None, None
        if room is None:
            room = next((r for r in rooms if r.game.phase == "waiting" and r.invite == invite), None)
            if room is None and invite is not None:
                await ws.send_json({"closed": True})
                return None, None
            room = room or Room(app.state.settings)
        async with room.lock:
            if token:
                player = next(p for p, t in room.tokens.items() if t == token)
                if player in room.clients:
                    await room.clients[player].close(code=4001)
            else:
                player = next(p for p, role in room.game.roles.items()
                              if role == "human" and p not in room.tokens)
                room.tokens[player] = secrets.token_urlsafe(24)
            room.clients[player] = ws
            rooms.add(room)
            if room.game.phase == "waiting" and len(room.clients) == room.game.cfg.participants.count("human"):
                await app.state.db.execute(
                    "INSERT INTO experiments(id,settings,roles) VALUES($1,$2,$3)",
                    room.id, json.dumps({**asdict(room.game.cfg),
                                         "profiles": {p: a.profile for p, a in room.agents.items()}}),
                    json.dumps(room.game.roles))
                room.game.discuss(monotonic())
                await room.phase_changed()
                room.task = asyncio.create_task(room.run())
            else:
                await room.broadcast()
            return room, player


@app.get("/api/settings")
async def settings(room: str | None = None):
    config = cfg
    if room is not None:
        config = next((r.game.cfg for r in rooms if r.invite == room), None)
        if not config:
            raise HTTPException(404, "Room expired")
    return {"rounds": config.rounds, "discussion": config.discussion_seconds, "voting": config.voting_seconds}


@app.get("/api/example")
def example():
    return example_review()


@app.websocket("/ws")
async def session(ws: WebSocket):
    await ws.accept()
    room = None
    try:
        hello = await asyncio.wait_for(ws.receive_json(), timeout=10)
        if not isinstance(hello, dict):
            return
        room, p = await join(ws, hello.get("token"), hello.get("invite"))
        if room:
            while True:
                action = await ws.receive_json()
                async with room.lock:
                    if room.clients.get(p) is ws and isinstance(action, dict):
                        await room.act(p, action)
    except (WebSocketDisconnect, ValueError, TimeoutError):
        pass
    finally:
        if room:
            async with room.lock:
                room.disconnect(p, ws)
        if ws.client_state.name == "CONNECTED" and ws.application_state.name == "CONNECTED":
            await ws.close()


operator = APIRouter(prefix="/api/lab", dependencies=[Depends(lab.authorize)])


@operator.get("/overview")
async def dashboard():
    active = [dict(id=str(r.id), phase=r.game.phase, round=r.game.round,
                   rounds=r.game.cfg.rounds, humans=r.game.cfg.participants.count("human"),
                   connected=len(r.clients), remaining=max(0, int(r.game.deadline - monotonic()))
                   if r.game.deadline else None, invite=r.invite if r.game.phase == "waiting" else None)
              for r in rooms if r.game.phase != "results"]
    return dict(active=active, sessions=await lab.completed(app.state.db),
                model=app.state.settings.ollama_model)


@operator.post("/rooms")
async def create_room(protocol: lab.Protocol):
    room = Room(app.state.settings, protocol)
    rooms.add(room)
    return {"invite": room.invite}


@operator.get("/decisions/{experiment_id}")
async def audit(experiment_id: uuid.UUID):
    return await lab.decisions(app.state.db, experiment_id)


app.include_router(operator)
app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
