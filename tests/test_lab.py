import unittest
from unittest.mock import AsyncMock

from fastapi import HTTPException
from pydantic import ValidationError

from backend.game import Game, Settings
from backend.main import Room
from backend.agents import Agent
from backend.lab import Protocol, score


class LabTests(unittest.TestCase):
    def setUp(self):
        self.fields = dict(humans=2, rounds=2, discussion=30, voting=10)

    def test_protocol(self):
        s = Protocol(**self.fields, reveal=True).settings("local")
        self.assertIsNone(s.ollama_model)
        self.assertTrue(s.reveal)
        self.assertEqual(s.participants, ["human", "human", "ai"])
        with self.assertRaises(HTTPException):
            Protocol(**self.fields, model=True).settings(None)
        for change in ({"rounds": True}, {"profile": "unknown"}, {"humans": 0},
                       {"voting": -1}, {"discussion": 10000}, {"url": "bad"}):
            with self.assertRaises(ValidationError):
                Protocol(**{**self.fields, **change})

    def test_prediction_validation(self):
        roles = {"A": "human", "B": "human", "C": "ai"}
        guess = dict(role="human", confidence=80)
        self.assertEqual(score(roles, "A", dict(B=guess, C=guess))["C"]["actual"], "ai")
        for bad in (None, 1, dict(B=guess), dict(A=guess, C=guess),
                    dict(B=guess, C=dict(guess, confidence=110)), dict(B=guess, C=dict(guess, actual="ai"))):
            self.assertIsNone(score(roles, "A", bad))

    def test_directed_messages(self):
        g = Game(Protocol(**self.fields).settings(None))
        g.discuss(0)
        msg = dict(type="chat", text="I agree", round=1)
        for bad in ("A", "D", ["B"], {}):
            self.assertFalse(g.act("A", dict(msg, reply_to=bad), 1))
        self.assertTrue(g.act("A", dict(msg, reply_to="B", source="model"), 1))
        self.assertEqual(g.messages, [dict(player="A", text="I agree", reply_to="B")])


class DirectedReplyTests(unittest.IsolatedAsyncioTestCase):
    async def test_target_survives_intervening_chat(self):
        messages = (("A", "Can we agree on a budget?"), ("B", "What about time limits?"))
        agent = Agent("C", "listener")
        answer = await agent.chat(None, 0, messages, 1, None, target=messages[0])
        self.assertEqual(answer.addressee, "A")
        self.assertIn("budget", answer.text)

    async def test_only_one_answer_before_recommendation(self):
        room = Room(Settings(["human", "ai", "ai"], 1, 60, 15))
        room.jobs = [(10, "B", "reply"), (20, "C", "reply"), (30, "B", "recommend")]
        room.schedule_answer("B", "A", "First", 2)
        room.schedule_answer("B", "A", "Second", 3)
        room.schedule_answer("C", "A", "No recommendation left", 4)
        self.assertEqual(room.addressed, {"B": ("A", "First", 30)})
        self.assertEqual([job[2] for job in room.jobs], ["direct", "reply", "recommend"])
        self.assertTrue(room.changed.is_set())


class SeatCleanupTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_waiting_send_releases_seat(self):
        room = Room(Settings(["human"] * 3, 1, 60, 15))
        socket = AsyncMock()
        socket.send_json.side_effect = OSError("lost connection")
        room.clients["A"] = socket
        room.tokens["A"] = "waiting"
        await room.broadcast()
        self.assertNotIn("A", room.clients)
        self.assertNotIn("A", room.tokens)

    async def test_failed_live_send_preserves_reconnect_token(self):
        room = Room(Settings(["human"] * 3, 1, 60, 15))
        room.game.discuss(0)
        socket = AsyncMock()
        socket.send_json.side_effect = TimeoutError()
        room.clients["B"] = socket
        room.tokens["B"] = "live"
        await room.broadcast()
        self.assertNotIn("B", room.clients)
        self.assertEqual(room.tokens["B"], "live")
