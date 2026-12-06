"""Offline policy. Seats get independent schedules, talking points and votes."""
import random
import re

from .game import PLAYERS

OPENERS = [
    "I'd want someone who checks both sides first. What matters most to you?",
    "I can take the lead. I'd ask for one concern from each person before choosing.",
    "How should we decide if two of us disagree with the third?",
]
FOLLOWUPS = [
    "I'd give the person who disagrees a chance to explain before we move on.",
    "I'd like our choice to explain the trade-off, even if we all agree.",
    "If time is short, I'd pick the option that's easiest to undo.",
]
TOPICS = {
    "listen|hear|opinion": "How would you make sure the quietest person gets heard?",
    "fair|bias|equal": "For fairness, I'd use the same criteria for all three options.",
    "time|quick|fast": "A time limit makes sense. I'd still save a moment to check for objections.",
    "lead|volunteer|choose me|vote for me": "What would you do first if the other two players disagreed?",
    "trust|honest|reason": "I'd trust someone who explains what would change their mind.",
}


def schedule(game, now):
    jobs = []
    duration = game.deadline - now
    agents = [p for p in PLAYERS if game.roles[p] == "ai"]
    random.shuffle(agents)
    for i, p in enumerate(agents):
        if game.phase == "discussion":
            jobs.append((now + duration * random.uniform(.07 + i*.14, .17 + i*.14), p, i))
            jobs.append((now + duration * random.uniform(.50 + i*.16, .64 + i*.16), p, i+2))
        else:
            jobs.append((now + min(6, duration * .75) * random.uniform(.35, 1), p, 0))
    return sorted(jobs)


def reply(game, player, turn):
    used = {m["text"] for m in game.messages}
    others = [m for m in game.messages if m["player"] != player]
    if others:
        last = others[-1]
        for pattern, answer in TOPICS.items():
            if re.search(pattern, last["text"], re.I) and answer not in used:
                return answer
        if turn >= 2 and "?" in last["text"]:
            return f'Player {last["player"]}, {random.choice(FOLLOWUPS)}'
    if game.history and turn < 2:
        prev = game.history[-1]
        leaders = [p for p in PLAYERS if prev[p] == max(prev.values())]
        if len(leaders) == 1:
            line = f"Player {leaders[0]} led last time. What would make us change our minds?"
        else:
            line = "We were split last time. Can we agree on one quality we all want?"
        if line not in used:
            return line
    options = OPENERS if turn < 2 else FOLLOWUPS
    return random.choice([s for s in options if s not in used] or options)


def vote(game, player):
    # Prefer constructive contributions. Resolve equal scores without a seat bias.
    def score(p):
        words = " ".join(m["text"].lower() for m in game.messages if m["player"] == p)
        return sum(key in words for key in ("listen", "fair", "reason", "ask", "agree", "check", "?"))
    return max(random.sample(list(PLAYERS), 3), key=score)
