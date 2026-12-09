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

REASONS = {
    "listening": ("listen ask hear include concern everyone dissent", "shows how they would hear the group"),
    "reasoning": ("reason explain evidence fair compare trade-off criteria", "shows how they would explain a choice"),
    "planning": ("plan step time limit test option practical decide", "suggests a way to move the decision forward"),
}
FOLLOW_UP = {
    "listening": ("I'd ask the person who disagrees to name one concern before we decide.",
                  "How would you make sure the person who hasn't spoken gets a say?"),
    "reasoning": ("I'd ask which reason should carry the most weight if our preferences conflict.",
                  "Which piece of evidence would change your mind about that?"),
    "planning": ("I'd pick a first step and a time limit so we can actually try it.",
                 "What's the smallest version of that plan we could try first?"),
}
TOPIC_FOLLOW_UP = (
    (("budget", "cheap", "cost"), ("I'd compare the cheapest options and spell out what we'd give up with each.",
                                   "I'd name one thing we can't cut, then ask which option keeps it affordable.")),
    (("deadline", "time limit", "minutes"), ("I'd agree when to stop taking suggestions so we have time to compare them.",
                                             "Could we give each person the same amount of time to explain their choice?")),
    (("quiet", "disagree", "dissent"), ("I'd ask for the strongest objection before asking the group to choose.",
                                       "I would give the person who hasn't spoken the first chance to respond.")),
)
REPLY_SCHEMA = {"type": "object", "properties": {"text": {"type": "string", "maxLength": 170}},
                "required": ["text"], "additionalProperties": False}
COMMON_WORDS = set("about agree also could decision everyone group just maker make much only other player "
                   "should some than that them then they thing think this very want what when which will "
                   "with would your".split())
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
            for kind, start in (("reply", .07 + i*.14), ("recommend", .54 + i*.12)):
                jobs.append((now + duration * random.uniform(start, start + .07), p, kind))
        else:
            jobs.append((now + min(4, duration * .5) * random.uniform(.35, 1), p, "vote"))
    return sorted(jobs)


async def generate(model, deadline, instruction, data, schema=None):
    # Each request is stateless, with a new seed and no shared conversation ID.
    budget = min(15, (deadline - monotonic()) * .7)
    if not model or budget < 1:
        return None
    chat_reply = schema is REPLY_SCHEMA
    body = {
        "model": model, "stream": False, "keep_alive": "20m",
        "options": {"num_predict": 128 if chat_reply else 64, "num_ctx": 2048, "seed": secrets.randbits(31)},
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
            if 0 < len(text) <= (600 if chat_reply else 300) and "\x00" not in text:
                return text
    except (httpx.HTTPError, TimeoutError, ValueError, KeyError, AttributeError, TypeError):
        pass
    return None


def clean_reply(text):
    # Small models sometimes add a signature or try to write the next turn.
    text = text.strip()
    if text.startswith("```"):
        _, _, body = text.partition("\n")
        text, _, _ = body.rpartition("```")
        text = text.strip()
    if text.startswith(("{", "[")):
        try:
            data = json.loads(text)
            text = data["text"]
        except (ValueError, KeyError, TypeError):
            return None
        if not isinstance(text, str):
            return None
    line = text.strip().partition("\n")[0].strip(' "“”')
    line = re.sub(r"^(?:(?:Player )?[ABC]|Decision Maker|Reply|Response):\s*", "", line, flags=re.I)
    line = re.sub(r"\s+[-–—]\s*(?:Player )?[ABC]\.?$", "", line).strip(' "“”')
    if len(line.split()) > 35:
        line = re.split(r"(?<=[.!?])\s+", line, maxsplit=1)[0]
    if not 4 <= len(line.split()) <= 35 or re.search(
        r"\b(ai|bot|human|model|ollama|assistant|prompt|profile|upvotes?)\b|<think>|\w[\w ]*:\s",
        line, re.I
    ):
        return None
    return line


def excerpts(messages, player, count=1):
    return [text[:220] for p, text in messages if p == player][-count:]


def quote(text, limit=145):
    snippet = " ".join(text.split())
    if len(snippet) <= limit:
        return snippet
    head, _, _ = snippet[:limit].rpartition(" ")
    return (head if len(head) > limit // 2 else snippet[:limit]).rstrip() + "…"


def relevant_words(text):
    return {word for word in re.findall(r"[a-z]{4,}", text.lower()) if word not in COMMON_WORDS}


def fallback_reply(target, profile, used):
    text = target.lower()

    def in_profile_order(lines):
        return lines if profile == "planner" else reversed(lines)

    topic_lines = [line for hints, replies in TOPIC_FOLLOW_UP if any(hint in text for hint in hints)
                   for line in in_profile_order(replies)]
    default = "listening" if profile == "listener" else "planning"
    ranked = sorted(REASONS, key=lambda key: (rubric_score(target, key), key == default), reverse=True)
    options = topic_lines + [line for criterion in ranked for line in in_profile_order(FOLLOW_UP[criterion])]
    return next((line for line in options if line not in used), options[0])


def rubric_score(text, reason):
    words = text.lower()
    return sum(hint in words for hint in REASONS[reason][0].split())


@dataclass(frozen=True)
class Reply:
    contribution: str
    source: str
    addressee: str | None = None
    evidence: str = ""

    @property
    def text(self):
        if self.addressee:
            return f'Player {self.addressee}, on “{self.evidence}”: {self.contribution}'
        return self.contribution


@dataclass(frozen=True)
class Decision:
    choice: str
    source: str
    reason: str = ""
    evidence: str = ""

    def recommendation(self, speaker):
        pronoun = "My" if speaker == self.choice else "Their"
        return f'I’m leaning toward Player {self.choice}. {pronoun} point “{self.evidence}” {self.reason}.'


def decision_from(messages, player, source, criterion=None):
    points = excerpts(messages, player, 3)
    if not points:
        return Decision(player, source)
    criteria = (criterion,) if criterion else tuple(REASONS)
    point, category = max(((text, key) for text in reversed(points) for key in criteria),
                          key=lambda entry: rubric_score(*entry))
    reason = REASONS[category][1] if criterion or rubric_score(point, category) else "is a contribution we can discuss"
    return Decision(player, source, reason, quote(point))


def offline_vote(messages):
    points = {p: excerpts(messages, p, 3) for p in PLAYERS}
    eligible = [p for p in PLAYERS if points[p]] or list(PLAYERS)
    scores = {p: max((rubric_score(text, reason) for text in points[p] for reason in REASONS),
                     default=0) for p in eligible}
    choice = secrets.choice([p for p in eligible if scores[p] == max(scores.values())])
    return decision_from(messages, choice, "rules")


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

    async def chat(self, model, deadline, messages, round_number, totals, *, target=None):
        context = MEMORY.format(seat=self.seat, round_number=round_number, own=self.own or "None",
                                others=self.others or "None", totals=totals or "None")
        if target is None:
            target = next(((p, text) for p, text in reversed(messages) if p != self.seat), None)
        public = [{"player": p, "text": text[:180]} for p, text in messages[-5:]]
        request = {"recent_public_chat": public}
        if target:
            player, target_text = target
            target_terms = relevant_words(target_text)
            hints = list(dict.fromkeys(re.findall(r"[a-z]{4,}", target_text.lower())))
            request["reply_to"] = {"player": player, "text": target_text[:400],
                                   "reference_words": [word for word in hints if word in target_terms][:6]}
        text = await generate(model, deadline, PROFILES[self.profile] + context, request, REPLY_SCHEMA)
        used = {line for _, line in messages}
        line = clean_reply(text) if text else None
        if target:
            evidence = quote(target_text)
            if line and line not in used and target_terms & relevant_words(line):
                return Reply(line, "model", player, evidence)
            return Reply(fallback_reply(target_text, self.profile, used), "rules", player, evidence)
        if line and line not in used:
            return Reply(line, "model")
        options = OFFLINE[self.profile]
        line = random.choice([t for t in options if t not in used and t != self.own] or options)
        return Reply(line, "rules")

    async def vote(self, model, deadline, messages):
        # Independent permutations hide which candidate is this agent. Neither its
        # private profile nor the previous tally is part of this fresh request.
        labels = ["X", "Y", "Z"]
        candidates = dict(zip(labels, random.sample(list(PLAYERS), len(PLAYERS))))
        aliases = {seat: label for label, seat in candidates.items()}

        def mask(text):
            return re.sub(r"\bPlayer\s+([ABC])\b", lambda m: aliases[m[1].upper()], text, flags=re.I)

        data = {label: [mask(t) for t in excerpts(messages, p, 3)] for label, p in candidates.items()}
        schema = {"type": "object", "properties": {"choice": {"type": "string", "enum": labels},
                                                   "reason": {"type": "string", "enum": list(REASONS)}},
                  "required": ["choice", "reason"], "additionalProperties": False}
        if messages:
            response = await generate(model, deadline, BALLOT, data, schema)
            if response:
                try:
                    selection = json.loads(response)
                    label, reason = selection["choice"], selection["reason"]
                    if data[label] and reason in REASONS:
                        return decision_from(messages, candidates[label], "model", reason)
                except (ValueError, KeyError, TypeError):
                    pass
        return offline_vote(messages)
