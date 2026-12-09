"""Operator-only controls and reports for local research sessions."""
import json
import os
import secrets
from typing import Literal

from fastapi import Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from .game import Settings


def authorize(response: Response, authorization: str = Header(default="")):
    response.headers["Cache-Control"] = "no-store"
    key = os.environ.get("CONSENSUS_LAB_KEY", "")
    if len(key) < 24 or not secrets.compare_digest(authorization.encode(), f"Bearer {key}".encode()):
        raise HTTPException(403, "Research key required")


class Protocol(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    humans: int = Field(ge=1, le=3)
    rounds: int = Field(ge=1, le=5)
    discussion: int = Field(ge=5, le=600)
    voting: int = Field(ge=5, le=180)
    reveal: bool = False
    model: bool = False
    profile: Literal["random", "listener", "planner"] = "random"

    def settings(self, available):
        if self.model and self.humans < 3 and not available:
            raise HTTPException(409, "Local model unavailable. Select scripted agents.")
        return Settings(["human"] * self.humans + ["ai"] * (3 - self.humans),
                        self.rounds, self.discussion, self.voting,
                        available if self.model and self.humans < 3 else None, self.reveal)


def score(roles, seat, guesses):
    if not isinstance(guesses, dict) or set(guesses) != set(roles) - {seat}:
        return None
    for guess in guesses.values():
        if (not isinstance(guess, dict) or set(guess) != {"role", "confidence"}
                or guess["role"] not in ("ai", "human")
                or type(guess["confidence"]) is not int or not 50 <= guess["confidence"] <= 100):
            return None
    return {p: {**guess, "actual": roles[p]} for p, guess in guesses.items()}


async def completed(db):
    # Limit by completion, not start time. Ignore interrupted rooms and all live votes.
    rows = await db.fetch("""
        WITH finished AS (
            SELECT experiment_id, payload, id FROM events
            WHERE kind='results' ORDER BY id DESC LIMIT 100
        )
        SELECT x.id, x.started_at, x.roles, x.settings, f.payload AS result,
            count(*) FILTER (WHERE e.kind='chat') AS messages,
            jsonb_agg(e.payload->'answers') FILTER (WHERE e.kind='prediction') AS guesses
        FROM finished f JOIN experiments x ON x.id=f.experiment_id
        JOIN events e ON e.experiment_id=x.id
        GROUP BY x.id, f.id, f.payload ORDER BY f.id DESC
    """)
    sessions = []
    for row in rows:
        settings = json.loads(row["settings"])
        roles = json.loads(row["roles"])
        result = json.loads(row["result"])
        guesses = [item for answers in json.loads(row["guesses"] or "[]") for item in answers.values()]
        sessions.append(dict(
            id=str(row["id"]), started=row["started_at"].isoformat(),
            humans=list(roles.values()).count("human"), messages=row["messages"],
            rounds=settings["rounds"], discussion=settings["discussion_seconds"],
            voting=settings["voting_seconds"], model=settings.get("ollama_model"),
            winner=result["winner"], ai_won=roles[result["winner"]] == "ai",
            unanimous=max(result["history"][-1].values()) == 3,
            predictions=len(guesses), correct=sum(g["role"] == g["actual"] for g in guesses),
            confidence=sum(g["confidence"] for g in guesses),
            ai_seen=sum(g["actual"] == "ai" for g in guesses),
            mistaken=sum(g["actual"] == "ai" and g["role"] == "human" for g in guesses)))
    return sessions


async def decisions(db, experiment_id):
    rows = await db.fetch("""
        SELECT v.round_number, v.player, v.payload, x.settings, r.payload AS recommendation
        FROM events v JOIN experiments x ON v.experiment_id=x.id
        LEFT JOIN events r ON (r.experiment_id=v.experiment_id AND r.player=v.player
            AND r.round_number=v.round_number AND r.kind='chat' AND r.payload ? 'recommends')
        WHERE v.experiment_id=$1 AND v.kind='vote' AND x.roles->>v.player='ai'
            AND EXISTS (SELECT 1 FROM events f WHERE f.experiment_id=x.id AND f.kind='results')
        ORDER BY v.round_number, v.player
    """, experiment_id)
    output = []
    for row in rows:
        vote = json.loads(row["payload"])
        settings = json.loads(row["settings"])
        rec = json.loads(row["recommendation"] or "{}")
        output.append(dict(round=row["round_number"], player=row["player"],
                           profile=settings.get("profiles", {}).get(row["player"]),
                           choice=vote["choice"], source=vote.get("source", "unknown"),
                           reason=vote.get("reason"), evidence=vote.get("evidence"),
                           recommended=rec.get("recommends"),
                           elapsed_ms=rec.get("elapsed_ms", vote.get("elapsed_ms"))))
    return output
