"""Fictional walkthrough. No room, model call, database access or real participant data."""
from .game import Game, PLAYERS, Settings


def example_review():
    game = Game(Settings(["human"] * 3, 2, 120, 30))
    rounds = [
        ([
            (6, "B", "If we only had a minute to decide, what would you do first?"),
            (22, "A", "Give everyone ten seconds to name a risk. Save the last thirty for the decision."),
            (45, "C", "A, what if we all worry about different things?"),
            (70, "A", "I’d start with the mistake that would be hardest to undo."),
            (96, "B", "I like A’s time limit. It gives everyone a turn."),
        ], "AAB"),
        ([
            (8, "C", "A, can we try your rule? One choice costs more. The other locks us in for a year."),
            (27, "B", "How much more? If we can’t afford it, the shorter deal won’t help."),
            (51, "A", "Fair point, B. I’d rule out anything over budget before comparing risks."),
            (76, "C", "That changes my mind. B spotted the missing constraint."),
            (103, "B", "C made the trade-off concrete. I’d trust C to explain the decision."),
        ], "ABC"),
    ]
    game.discuss(0)
    for index, (turns, votes) in enumerate(rounds):
        start = index * 150
        targets = [None, "B", "A", "C", "A"] if not index else ["A", "C", "B", "B", "C"]
        for (second, player, text), target in zip(turns, targets):
            game.act(player, dict(type="chat", text=text, round=game.round, reply_to=target), start + second)
        game.advance(start + 120)
        for player, choice in zip(PLAYERS, votes):
            game.act(player, dict(type="vote", choice=choice, round=game.round), start + 125)
        game.advance(start + 150)
    return game.review()
