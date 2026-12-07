import unittest

from backend import agents
from backend.game import Game, Settings, elect


class GameTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(Settings(["human", "ai", "ai"], 2, 60, 30))
        self.game.discuss(0)

    def test_deadline_phase_and_round(self):
        g = self.game
        message = dict(type="chat", text="Hello", round=1)
        self.assertFalse(g.act("A", message, 60))
        self.assertTrue(g.act("A", message, 59))
        g.advance(60)
        self.assertFalse(g.act("A", message, 61))
        g.advance(90)
        self.assertFalse(g.act("A", message, 91))
        self.assertEqual(g.history, [dict(A=0, B=0, C=0)])

    def test_private_single_ballot(self):
        g = self.game
        ballot = dict(type="vote", choice="B", round=1)
        self.assertFalse(g.act("A", ballot, 10))
        g.advance(60)
        self.assertFalse(g.act("A", {**ballot, "choice": "AB"}, 61))
        self.assertTrue(g.act("A", ballot, 61))
        self.assertFalse(g.act("A", ballot, 62))
        self.assertIsNone(g.view("B", 63)["vote"])
        self.assertNotIn("roles", g.view("B", 63))
        self.assertEqual(g.view("A", 63)["vote"], "B")

    def test_election(self):
        first = dict(A=1, B=2, C=0)
        self.assertEqual(elect([first, dict(A=0, B=1, C=2)]), ("C", "Round 2"))
        self.assertEqual(elect([first, dict(A=1, B=1, C=1)]), ("B", "Round 1"))
        self.assertIn(elect([dict(A=1, B=0, C=1)])[0], "AC")

    def test_agents(self):
        g = self.game
        g.act("A", dict(type="chat", round=1, text="Fairness matters"), 1)
        self.assertEqual(agents.offline_vote([("A", "Fairness matters")]).choice, "A")
        assigned = agents.assign(g.roles)
        self.assertEqual({a.profile for a in assigned.values()}, {"listener", "planner"})
        self.assertEqual(len(agents.schedule(g, 0)), 4)


class ModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_local_response_and_safe_fallback(self):
        from time import monotonic
        from unittest.mock import patch, AsyncMock
        import httpx

        game = Game(Settings(["human", "ai", "ai"], 2, 60, 30, "test"))
        game.discuss(monotonic())
        agent = agents.Agent("B", "listener")
        args = (game.cfg.ollama_model, game.deadline, (), 1, None)
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as post:
            def response(text):
                return httpx.Response(200, json={"message": {"content": text}},
                                      request=httpx.Request("POST", "http://localhost"))
            post.return_value = response("Let's agree on a time limit.")
            self.assertEqual(await agent.chat(*args), agents.Reply("Let's agree on a time limit.", "model"))
            post.return_value = response("I am an AI.")
            self.assertIn((await agent.chat(*args)).text, agents.OFFLINE["listener"])
            post.side_effect = httpx.ConnectError("offline")
            self.assertIn((await agent.chat(*args)).text, agents.OFFLINE["listener"])
