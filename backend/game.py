"""Experiment rules. Times are seconds on the server's monotonic clock."""
import random
import secrets
from collections import Counter
from dataclasses import dataclass

import yaml

PLAYERS = "ABC"


@dataclass(frozen=True)
class Settings:
    participants: list[str]
    rounds: int
    discussion_seconds: int
    voting_seconds: int
    ollama_model: str | None = None
    reveal: bool = False

    @classmethod
    def load(cls, path):
        with open(path) as file:
            cfg = cls(**yaml.safe_load(file))
        if (not isinstance(cfg.participants, list) or len(cfg.participants) != 3
                or "human" not in cfg.participants
                or any(p not in ("human", "ai") for p in cfg.participants)):
            raise ValueError("Choose three human/ai seats including at least one human")
        for value in (cfg.rounds, cfg.discussion_seconds, cfg.voting_seconds):
            if type(value) is not int or value < 1:
                raise ValueError("Rounds and durations must be positive integers")
        if type(cfg.reveal) is not bool:
            raise ValueError("reveal must be true or false")
        return cfg


def decision_path(history):
    """Narrow the tied set using aggregate counts, without ever drawing a winner."""
    tied = list(PLAYERS)
    steps = []
    for index in reversed(range(len(history))):
        counts = history[index]
        best = max(counts[p] for p in tied)
        tied = [p for p in tied if counts[p] == best]
        steps.append(dict(round=index + 1, leaders=tied, votes=best))
        if len(tied) == 1:
            break
    return steps


def elect(history):
    last = decision_path(history)[-1]
    if len(last["leaders"]) == 1:
        return last["leaders"][0], f"Round {last['round']}"
    return secrets.choice(last["leaders"]), "Random draw"


def alternatives(history):
    """All distinct changes to one final ballot, including an abstention."""
    counts = {**history[-1], "skip": 3 - sum(history[-1].values())}
    options = []
    for source, number in counts.items():
        if not number:
            continue
        for target in counts:
            if target == source:
                continue
            changed = dict(history[-1])
            if source != "skip":
                changed[source] -= 1
            if target != "skip":
                changed[target] += 1
            options.append(dict(source=source, target=target, counts=changed,
                                path=decision_path([*history[:-1], changed])))
    return options


class Game:
    def __init__(self, cfg):
        self.cfg = cfg
        self.roles = dict(zip(PLAYERS, random.sample(cfg.participants, 3)))
        self.phase = "waiting"
        self.round = 0
        self.deadline = None
        self.messages = []
        self.ballots = {}
        self.history = []
        self.discussions = []
        self.winner = self.reason = None

    def discuss(self, now):
        self.round += 1
        self.phase = "discussion"
        self.deadline = now + self.cfg.discussion_seconds
        self.ballots = {}
        self.messages = []
        self.discussions.append(dict(turns=[], counts=dict.fromkeys(PLAYERS, 0)))

    def advance(self, now):
        if self.phase == "discussion":
            self.phase = "voting"
            self.deadline = now + self.cfg.voting_seconds
        elif self.phase == "voting":
            counts = Counter(self.ballots.values())
            self.history.append({p: counts[p] for p in PLAYERS})
            if self.round == self.cfg.rounds:
                self.phase = "results"
                self.deadline = None
                self.winner, self.reason = elect(self.history)
            else:
                self.discuss(now)

    def act(self, player, action, now):
        if self.deadline is None or now >= self.deadline or action.get("round") != self.round:
            return False
        if self.phase == "discussion" and action.get("type") == "chat":
            text = action.get("text")
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 500 or "\x00" in text:
                return False
            target = action.get("reply_to")
            if target is not None and (target not in list(PLAYERS) or target == player):
                return False
            message = dict(player=player, text=text.strip())
            if target:
                message["reply_to"] = target
            self.messages.append(message)
            self.messages = self.messages[-100:]
            # Store only public speech. Keep the same window as the live chat.
            discussion = self.discussions[-1]
            discussion["counts"][player] += 1
            elapsed = now - (self.deadline - self.cfg.discussion_seconds)
            discussion["turns"].append(dict(**message, second=int(elapsed)))
            discussion["turns"] = discussion["turns"][-100:]
            return True
        if self.phase == "voting" and action.get("type") == "vote":
            choice = action.get("choice")
            if choice not in list(PLAYERS) or player in self.ballots:
                return False
            self.ballots[player] = choice
            return True
        return False

    def view(self, player, now):
        state = dict(you=player, phase=self.phase, round=self.round, rounds=self.cfg.rounds,
                    remaining=max(0, self.deadline - now) if self.deadline else None,
                    messages=self.messages, vote=self.ballots.get(player), history=self.history,
                    winner=self.winner, reason=self.reason)
        if self.phase == "results":
            state.update(self.review())
        return state

    def review(self):
        return dict(history=self.history, winner=self.winner, reason=self.reason,
                    discussions=self.discussions, path=decision_path(self.history),
                    alternatives=alternatives(self.history))
