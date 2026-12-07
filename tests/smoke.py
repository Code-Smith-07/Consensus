"""Exercise real HTTP, WebSocket, and PostgreSQL paths using a disposable database."""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import asyncpg
import httpx
import websockets
import yaml

PORT = 18769


async def until(ws, condition):
    async with asyncio.timeout(10):
        while True:
            frame = json.loads(await ws.recv())
            assert not {"roles", "participants", "ballots", "jobs"} & frame.keys()
            if condition(frame):
                return frame


async def exercise(humans):
    async with httpx.AsyncClient() as client:
        for _ in range(50):
            try:
                res = await client.get(f"http://127.0.0.1:{PORT}/api/settings")
                assert res.json() == dict(rounds=2, discussion=2, voting=2)
                break
            except httpx.ConnectError:
                await asyncio.sleep(.1)
        else:
            raise RuntimeError("test server did not start")

    async def connect(token=None):
        ws = await websockets.connect(f"ws://127.0.0.1:{PORT}/ws")
        await ws.send(json.dumps({"token": token}))
        return ws

    clients = []
    for i in range(humans):
        ws = await connect()
        clients.append(ws)
        if i < humans-1:
            await until(ws, lambda f: f["phase"] == "waiting")
    frames = [await until(ws, lambda f: f["phase"] == "discussion") for ws in clients]
    assert len({f["you"] for f in frames}) == humans
    await clients[0].send(json.dumps(dict(type="chat", round=1, text="Let's listen.")))
    for ws in clients:
        await until(ws, lambda f: any(m["text"] == "Let's listen." for m in f["messages"]))
    await clients[0].close()
    clients[0] = await connect(frames[0]["token"])
    resumed = await until(clients[0], lambda f: f["phase"] == "discussion")
    assert resumed["you"] == frames[0]["you"] and resumed["messages"]
    for n in (1, 2):
        if n == 2:
            await until(clients[0], lambda f: f["phase"] == "discussion" and f["round"] == n)
            await clients[0].send(json.dumps(dict(type="chat", round=n, text="Let's compare which plan we can try.")))
        for i, ws in enumerate(clients):
            frame = await until(ws, lambda f: f["phase"] == "voting" and f["round"] == n)
            assert frame["vote"] is None
            if humans == 3 and i == 2 and n == 1:
                continue  # timeout and abstention
            await ws.send(json.dumps(dict(type="vote", round=n, choice="C")))
    results = [await until(ws, lambda f: f["phase"] == "results") for ws in clients]
    for f in results:
        assert f["history"] == results[0]["history"] and f["winner"] == results[0]["winner"]
        assert sum(f["history"][0].values()) == (2 if humans == 3 else 3)
        assert sum(f["history"][1].values()) == 3
        if humans > 1:
            assert f["winner"] == "C"
    for ws in clients:
        await ws.close()
    print(humans, "human(s) passed", results[0]["history"])


async def main():
    db = await asyncpg.connect(os.environ["DATABASE_URL"])
    with tempfile.TemporaryDirectory() as tmp:
        config = Path(tmp) / "config.yml"
        for humans in (1, 2, 3):
            config.write_text(yaml.safe_dump(dict(participants=["human"]*humans + ["ai"]*(3-humans),
                                                  rounds=2, discussion_seconds=2, voting_seconds=2)))
            proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app",
                                     "--port", str(PORT), "--log-level", "warning"],
                                    env={**os.environ, "CONFIG_PATH": str(config)})
            try:
                await exercise(humans)
                count = await db.fetchval("""SELECT count(*) FROM events WHERE kind='vote'
                    AND experiment_id=(SELECT id FROM experiments ORDER BY started_at DESC LIMIT 1)""")
                assert count == (5 if humans == 3 else 6)
                matched = await db.fetchval("""SELECT count(*) FROM events r JOIN events v
                    USING (experiment_id, round_number, player)
                    WHERE r.experiment_id=(SELECT id FROM experiments ORDER BY started_at DESC LIMIT 1)
                    AND r.kind='chat' AND v.kind='vote' AND r.id < v.id
                    AND r.payload->>'recommends' = v.payload->>'choice'
                    AND r.payload->>'reason' = v.payload->>'reason'
                    AND r.payload->>'evidence' = v.payload->>'evidence'""")
                assert matched == 2 * (3 - humans)
            finally:
                proc.terminate()
                proc.wait(timeout=8)
    await db.close()


if __name__ == "__main__":
    asyncio.run(main())
