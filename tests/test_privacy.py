import unittest
from time import monotonic
from unittest.mock import patch

from backend import agents


class ContextTests(unittest.IsolatedAsyncioTestCase):
    def test_chat_rejects_empty_or_impersonated_turns(self):
        self.assertIsNone(agents.clean_reply("A."))
        self.assertIsNone(agents.clean_reply("   "))
        self.assertEqual(agents.clean_reply('"Let us hear everyone first."\n\n-B'),
                         "Let us hear everyone first.")
        self.assertEqual(agents.clean_reply("Player A: What does everyone think?\nPlayer B: I agree."),
                         "What does everyone think?")

    async def test_only_public_history_crosses_seats(self):
        first = agents.assign({"A": "human", "B": "ai", "C": "ai"})
        other_room = agents.assign({"A": "human", "B": "ai", "C": "ai"})
        first["B"].remember((("A", "Public point"), ("B", "My promise")))
        self.assertEqual(first["B"].own, "My promise")
        self.assertEqual(first["C"].own, "")
        self.assertEqual(other_room["B"].own, "")
        with patch.object(agents, "generate", return_value="How would you decide?") as request:
            await first["B"].chat("test", monotonic()+10, (), 2, {"A": 3, "B": 0, "C": 0})
            prompt = request.call_args.args[2]
            self.assertIn("My promise", prompt)
            self.assertIn("Public point", prompt)
            self.assertIn(agents.PROFILES[first["B"].profile], prompt)
            self.assertNotIn(agents.PROFILES[first["C"].profile], prompt)
            await other_room["B"].chat("test", monotonic()+10, (), 1, None)
            self.assertNotIn("My promise", request.call_args.args[2])

    async def test_separate_blind_ballots(self):
        players = agents.assign({"A": "human", "B": "ai", "C": "ai"})
        transcript = (("A", "One"), ("B", "Ask Player A"), ("C", "Three"))
        with patch("backend.agents.random.sample", side_effect=[list("CAB"), list("BCA")]), \
             patch.object(agents, "generate", return_value='{"choice":"X"}') as request:
            for player, winner in (("B", "C"), ("C", "B")):
                agent = players[player]
                agent.own = "Private reminder"
                vote = await agent.vote("test", monotonic()+10, transcript)
                self.assertEqual(vote, (winner, "model"))
                prompt, data = request.call_args.args[2:4]
                self.assertEqual(prompt, agents.BALLOT)
                self.assertNotIn("Private reminder", str(request.call_args))
                self.assertNotIn("Player A", str(data))
                self.assertEqual(set(data), {"X", "Y", "Z"})
            self.assertEqual(request.await_count, 2)
            self.assertNotEqual(request.call_args_list[0].args[3], request.call_args_list[1].args[3])

    async def test_invalid_model_ballots_use_rules(self):
        agent = agents.Agent("C", "planner")
        for text in (None, "I vote A", '{"choice":"A"}', '{"choice":["Z"]}'):
            with patch.object(agents, "generate", return_value=text):
                self.assertEqual(await agent.vote("test", monotonic()+10, (("B", "listen"),)),
                                 ("B", "rules"))
