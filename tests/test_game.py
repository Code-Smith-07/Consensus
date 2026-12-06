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
        self.assertIn("fairness", agents.reply(g, "B", 0))
        self.assertEqual(agents.vote(g, "B"), "A")
        self.assertEqual(len(agents.schedule(g, 0)), 4)
