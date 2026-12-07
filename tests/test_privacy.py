import unittest
from time import monotonic
from unittest.mock import patch

from backend import agents


class ContextTests(unittest.IsolatedAsyncioTestCase):
    def test_chat_rejects_empty_or_impersonated_turns(self):
        self.assertIsNone(agents.clean_reply("A."))
        self.assertIsNone(agents.clean_reply("   "))
        self.assertEqual(agents.clean_reply("Decision Maker: Ask who pays for each option."),
                         "Ask who pays for each option.")
        self.assertEqual(agents.clean_reply('{"replied_player":"B","text":"Ask what each option would cost."}'),
                         "Ask what each option would cost.")
        self.assertIsNone(agents.clean_reply('{"text":["Ask about the budget."]}'))
        self.assertIsNone(agents.clean_reply('{"replied_player":"B","text":'))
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
             patch.object(agents, "generate", return_value='{"choice":"X","reason":"listening"}') as request:
            for player, winner in (("B", "C"), ("C", "B")):
                agent = players[player]
                agent.own = "Private reminder"
                vote = await agent.vote("test", monotonic()+10, transcript)
                self.assertEqual((vote.choice, vote.source), (winner, "model"))
                self.assertEqual(vote.evidence, dict(transcript)[winner])
                self.assertIn(f"Player {winner}", vote.recommendation(player))
                prompt, data = request.call_args.args[2:4]
                self.assertEqual(prompt, agents.BALLOT)
                self.assertNotIn("Private reminder", str(request.call_args))
                self.assertNotIn("Player A", str(data))
                self.assertEqual(set(data), {"X", "Y", "Z"})
            self.assertEqual(request.await_count, 2)
            self.assertNotEqual(request.call_args_list[0].args[3], request.call_args_list[1].args[3])

    async def test_invalid_model_ballots_use_rules(self):
        agent = agents.Agent("C", "planner")
        for text in (None, "I vote A", '{"choice":"A"}', '{"choice":["Z"]}', '{"choice":"X","reason":[]}'):
            with patch.object(agents, "generate", return_value=text):
                vote = await agent.vote("test", monotonic()+10, (("B", "listen"),))
                self.assertEqual((vote.choice, vote.source, vote.evidence), ("B", "rules", "listen"))

    async def test_reply_targets_latest_other_player_and_rejects_vague_output(self):
        agent = agents.Agent("B", "planner")
        point = "What if the budget rules out the original plan?"
        history = (("C", "We should decide now."), ("A", point), ("B", "I want a clear plan."))
        with patch.object(agents, "generate", return_value='{"text":"I would test the budget against a cheaper option."}') as request:
            reply = await agent.chat("test", monotonic()+10, history, 1, None)
            self.assertEqual((reply.addressee, reply.evidence, reply.source), ("A", point, "model"))
            self.assertIn(point, reply.text)
            self.assertNotIn("{", reply.text)
            target = request.call_args.args[3]["reply_to"]
            self.assertEqual((target["player"], target["text"]), ("A", point))
            self.assertIn("budget", target["reference_words"])
        with patch.object(agents, "generate", return_value="It is important to work together anyway."):
            reply = await agent.chat("test", monotonic()+10, history, 1, None)
            self.assertEqual((reply.addressee, reply.evidence, reply.source), ("A", point, "rules"))
            self.assertIn("cheapest options", reply.contribution)
            another = await agent.chat("test", monotonic()+10, history + (("B", reply.contribution),), 1, None)
            self.assertNotEqual(another.contribution, reply.contribution)

    def test_profiles_offer_distinct_fallbacks_on_the_same_budget_point(self):
        point = "Our budget might rule out the plan."
        replies = [agents.fallback_reply(point, profile, set()) for profile in ("planner", "listener")]
        self.assertNotEqual(*replies)
        self.assertTrue(all("cheap" in text or "affordable" in text for text in replies))
