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
        return cfg


def elect(history):
    tied = list(PLAYERS)
    for index in reversed(range(len(history))):
        counts = history[index]
        best = max(counts[p] for p in tied)
        tied = [p for p in tied if counts[p] == best]
        if len(tied) == 1:
            return tied[0], f"Round {index + 1}"
    return secrets.choice(tied), "Random draw"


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
        self.winner = self.reason = None

    def discuss(self, now):
        self.round += 1
        self.phase = "discussion"
        self.deadline = now + self.cfg.discussion_seconds
        self.ballots = {}
        self.messages = []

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
            self.messages.append({"player": player, "text": text.strip()})
            self.messages = self.messages[-100:]
            return True
        if self.phase == "voting" and action.get("type") == "vote":
            choice = action.get("choice")
            if choice not in list(PLAYERS) or player in self.ballots:
                return False
            self.ballots[player] = choice
            return True
        return False

    def view(self, player, now):
        return dict(you=player, phase=self.phase, round=self.round, rounds=self.cfg.rounds,
                    remaining=max(0, self.deadline - now) if self.deadline else None,
                    messages=self.messages, vote=self.ballots.get(player), history=self.history,
                    winner=self.winner, reason=self.reason)
