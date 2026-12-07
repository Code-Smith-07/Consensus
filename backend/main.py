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
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from . import agents, model
from .game import Game, Settings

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
    def __init__(self):
        self.id = uuid.uuid4()
        self.game = Game(app.state.settings)
        self.agents = agents.assign(self.game.roles)
        self.clients = {}
        self.tokens = {}
        self.lock = asyncio.Lock()
        self.task = None
        self.jobs = []
        self.changed = asyncio.Event()
        self.replies = set()
        self.recommendations = {}
        self.contributions = {}

    async def log(self, kind, player=None, **payload):
        await app.state.db.execute(
            "INSERT INTO events(experiment_id,round_number,kind,player,payload) VALUES($1,$2,$3,$4,$5)",
            self.id, self.game.round, kind, player, json.dumps(payload))

    async def broadcast(self, only=None):
        for p, ws in list(self.clients.items()):
            if only and only != p:
                continue
            try:
                await asyncio.wait_for(ws.send_json({
                    **self.game.view(p, monotonic()), "token": self.tokens[p]
                }), timeout=1)
            except (OSError, RuntimeError, WebSocketDisconnect, TimeoutError):
                self.clients.pop(p, None)

    async def phase_changed(self):
        g = self.game
        if g.phase == "discussion":
            self.recommendations.clear()
            self.contributions.clear()
        if g.phase == "voting":
            for agent in self.agents.values():
                agent.remember(self.transcript())
        if g.phase == "results":
            self.agents.clear()
        self.jobs = agents.schedule(g, monotonic()) if g.deadline else []
        self.changed.set()
        await self.log(g.phase, history=g.history, winner=g.winner, reason=g.reason)
        await self.broadcast()

    async def act(self, p, action, source="human", *, reply=None, decision=None):
        g = self.game
        if g.act(p, action, monotonic()):
            if action["type"] == "chat":
                text = g.messages[-1]["text"]
                details = {}
                if reply:
                    self.contributions[p, text] = reply.contribution
                    if reply.addressee:
                        details = dict(reply_to=reply.addressee, evidence=reply.evidence)
                if decision:
                    self.recommendations[p] = decision
                    details = dict(recommends=decision.choice, reason=decision.reason, evidence=decision.evidence)
                await self.log("chat", p, source=source, text=text, **details)
            else:
                details = dict(reason=decision.reason, evidence=decision.evidence) if decision and decision.evidence else {}
                await self.log("vote", p, source=source, choice=g.ballots[p], **details)
                if len(g.ballots) == 3:
                    g.advance(monotonic())
                    await self.phase_changed()
                    return
            await self.broadcast(only=p if action["type"] == "vote" else None)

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
        if kind == "reply":
            totals = g.history[-1] if g.history else None
            reply = await agent.chat(*args, round_number, totals)
            action = dict(type="chat", text=reply.text, round=round_number)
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
        async with self.lock:
            await self.act(player, action, source, reply=reply, decision=decision)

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


async def join(ws, token):
    async with match_lock:
        room = next((r for r in rooms if token and token in r.tokens.values()), None)
        if token and room is None:
            await ws.send_json({"expired": True})
            return None, None
        if room is None:
            room = next((r for r in rooms if r.game.phase == "waiting"), None) or Room()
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
            if room.game.phase == "waiting" and len(room.clients) == cfg.participants.count("human"):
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
def settings():
    return {"rounds": cfg.rounds, "discussion": cfg.discussion_seconds, "voting": cfg.voting_seconds}


@app.websocket("/ws")
async def session(ws: WebSocket):
    await ws.accept()
    room = None
    try:
        hello = await asyncio.wait_for(ws.receive_json(), timeout=10)
        if not isinstance(hello, dict):
            return
        room, p = await join(ws, hello.get("token"))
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
                if room.clients.get(p) is ws:
                    del room.clients[p]
                    if room.game.phase == "waiting":
                        del room.tokens[p]
                        if not room.clients:
                            rooms.discard(room)
        if ws.client_state.name == "CONNECTED" and ws.application_state.name == "CONNECTED":
            await ws.close()


app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
