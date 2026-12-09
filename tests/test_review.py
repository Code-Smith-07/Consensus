import itertools
import unittest
from unittest.mock import patch

from backend.example import example_review
from backend.game import Game, Settings, alternatives, decision_path, elect


class DecisionTests(unittest.TestCase):
    def test_example_uses_earlier_round_with_no_identifiers(self):
        sample = example_review()
        self.assertEqual(set(sample), {"history", "winner", "reason", "discussions", "path", "alternatives"})
        self.assertEqual(sample["winner"], "A")
        self.assertEqual(sample["reason"], "Round 1")
        self.assertEqual(sample["path"][0]["leaders"], list("ABC"))
        self.assertEqual(sample["discussions"][0]["counts"], dict(A=2, B=2, C=1))

    def test_eliminated_candidate_cannot_return(self):
        history = [dict(A=1, B=0, C=2), dict(A=1, B=1, C=0)]
        self.assertEqual(decision_path(history), [
            dict(round=2, leaders=["A", "B"], votes=1),
            dict(round=1, leaders=["A"], votes=1)])
        self.assertEqual(elect(history), ("A", "Round 1"))

    def test_each_possible_final_tally_and_change(self):
        with patch("backend.game.secrets.choice") as draw:
            for values in itertools.product(range(4), repeat=3):
                if sum(values) > 3:
                    continue
                counts = dict(zip("ABC", values))
                history = [counts.copy()]
                options = alternatives(history)
                sources = {p for p in counts if counts[p]}
                if sum(values) < 3:
                    sources.add("skip")
                self.assertEqual(len(options), 3 * len(sources))
                self.assertEqual({o["source"] for o in options}, sources)
                for o in options:
                    result = o["counts"]
                    self.assertLessEqual(sum(result.values()), 3)
                    self.assertGreaterEqual(min(result.values()), 0)
                    self.assertEqual(o["path"][-1]["leaders"],
                                     [p for p in "ABC" if result[p] == max(result.values())])
                self.assertEqual(history, [counts])
            draw.assert_not_called()

    def test_review_appears_only_at_results_and_does_not_repeat_draw(self):
        game = Game(Settings(["human", "ai", "ai"], 2, 120, 10))
        game.discuss(0)
        for i in range(103):
            game.act("A", dict(type="chat", text=str(i), round=1), i + .9)
        game.advance(120)
        game.advance(130)
        self.assertNotIn("discussions", game.view("A", 131))
        game.advance(250)
        self.assertNotIn("alternatives", game.view("A", 251))
        with patch("backend.game.secrets.choice", return_value="C") as draw:
            game.advance(260)
            for p in "ABC":
                state = game.view(p, 270)
                self.assertEqual(state["winner"], "C")
                self.assertEqual(state["reason"], "Random draw")
                first, second = state["discussions"]
                self.assertEqual(first["counts"]["A"], 103)
                self.assertEqual(len(first["turns"]), 100)
                self.assertEqual(first["turns"][0], dict(player="A", text="3", second=3))
                self.assertEqual(second["turns"], [])
            draw.assert_called_once_with(list("ABC"))
