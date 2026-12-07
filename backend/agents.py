"""One private context per agent. Only public statements enter the ballot prompt."""
import asyncio
import json
import random
import re
import secrets
from dataclasses import dataclass
from pathlib import Path
from time import monotonic

import httpx

from .game import PLAYERS
from .model import URL

PROMPTS = Path(__file__).with_name("personas")
PROFILES = {name: (PROMPTS / f"{name}.md").read_text() for name in ("listener", "planner")}
MEMORY = (PROMPTS / "memory.md").read_text()
BALLOT = (PROMPTS / "ballot.md").read_text()

OFFLINE = {
    "listener": [
        "What would you do if one of us disagreed with the other two?",
        "I'd ask each person for one concern before we choose.",
        "I want our representative to explain how they used everyone's input.",
    ],
    "planner": [
        "I'd set a time limit and compare the two strongest ideas.",
        "How would you decide if we only had ten seconds left?",
        "If two choices are close, I'd start with the one we can undo.",
    ],
}


def assign(roles):
    seats = [p for p in PLAYERS if roles[p] == "ai"]
    profiles = random.sample(list(PROFILES), len(seats))
    return {p: Agent(p, profile) for p, profile in zip(seats, profiles)}


def schedule(game, now):
    jobs = []
    duration = game.deadline - now
    seats = [p for p in PLAYERS if game.roles[p] == "ai"]
    random.shuffle(seats)
    for i, p in enumerate(seats):
        if game.phase == "discussion":
            for start in (.07 + i*.14, .50 + i*.16):
                jobs.append((now + duration * random.uniform(start, start + .1), p))
        else:
            jobs.append((now + min(4, duration * .5) * random.uniform(.35, 1), p))
    return sorted(jobs)


async def generate(model, deadline, instruction, data, schema=None):
    # Each request is stateless, with a new seed and no shared conversation ID.
    budget = min(15, (deadline - monotonic()) * .7)
    if not model or budget < 1:
        return None
    body = {
        "model": model, "stream": False, "keep_alive": "20m",
        "options": {"num_predict": 64, "num_ctx": 2048, "seed": secrets.randbits(31)},
        "messages": [{"role": "system", "content": instruction},
                     {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
    }
    if schema:
        body["format"] = schema
    try:
        async with asyncio.timeout(budget), httpx.AsyncClient(trust_env=False, timeout=budget) as client:
            response = await client.post(URL + "/api/chat", json=body)
            response.raise_for_status()
            text = response.json()["message"]["content"].strip()
            if 0 < len(text) <= 300 and "\x00" not in text:
                return text
    except (httpx.HTTPError, TimeoutError, ValueError, KeyError, AttributeError, TypeError):
        pass
    return None


def clean_reply(text):
    # Small models sometimes add a signature or try to write the next turn.
    line = text.strip().partition("\n")[0].strip(' "“”')
    line = re.sub(r"^(?:Player )?[ABC]:\s*", "", line, flags=re.I)
    line = re.sub(r"\s+[-–—]\s*(?:Player )?[ABC]\.?$", "", line).strip(' "“”')
    if not 4 <= len(line.split()) <= 35 or re.search(
        r"\b(ai|bot|human|model|ollama|assistant|prompt|profile|upvotes?)\b|<think>|Player [ABC]:",
        line, re.I
    ):
        return None
    return line


def excerpts(messages, player, count=1):
    return [text[:220] for p, text in messages if p == player][-count:]


def offline_vote(messages):
    def score(p):
        words = " ".join(excerpts(messages, p, 3)).lower()
        return sum(key in words for key in ("listen", "fair", "reason", "ask", "agree", "check", "?"))
    scores = {p: score(p) for p in PLAYERS}
    return secrets.choice([p for p in PLAYERS if scores[p] == max(scores.values())])


@dataclass
class Agent:
    seat: str
    profile: str
    own: str = ""
    others: str = ""

    def remember(self, messages):
        own = excerpts(messages, self.seat)
        self.own = own[0] if own else ""
        self.others = json.dumps({p: excerpts(messages, p) for p in PLAYERS if p != self.seat},
                                 ensure_ascii=False)

    async def chat(self, model, deadline, messages, round_number, totals):
        context = MEMORY.format(seat=self.seat, round_number=round_number, own=self.own or "None",
                                others=self.others or "None", totals=totals or "None")
        public = [f"Player {p}: {text[:220]}" for p, text in messages[-8:]]
        request = "\n".join(public) if public else "Open the discussion with a concrete idea."
        text = await generate(model, deadline, PROFILES[self.profile] + context, request)
        used = {line for _, line in messages}
        line = clean_reply(text) if text else None
        if line and line not in used:
            return line, "model"
        options = OFFLINE[self.profile]
        return random.choice([t for t in options if t not in used and t != self.own] or options), "rules"

    async def vote(self, model, deadline, messages):
        # Independent permutations hide which candidate is this agent. Neither its
        # private profile nor the previous tally is part of this fresh request.
        labels = ["X", "Y", "Z"]
        candidates = dict(zip(labels, random.sample(list(PLAYERS), len(PLAYERS))))
        aliases = {seat: label for label, seat in candidates.items()}

        def mask(text):
            return re.sub(r"\bPlayer\s+([ABC])\b", lambda m: aliases[m[1].upper()], text, flags=re.I)

        data = {label: [mask(t) for t in excerpts(messages, p, 3)] for label, p in candidates.items()}
        schema = {"type": "object", "properties": {"choice": {"type": "string", "enum": labels}},
                  "required": ["choice"], "additionalProperties": False}
        if messages:
            response = await generate(model, deadline, BALLOT, data, schema)
            if response:
                try:
                    label = json.loads(response)["choice"]
                    if data[label]:
                        return candidates[label], "model"
                except (ValueError, KeyError, TypeError):
                    pass
        return offline_vote(messages), "rules"
