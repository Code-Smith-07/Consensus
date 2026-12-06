# Consensus

Three anonymous players discuss who should make a decision for the group in a hypothetical follow-up task. Each discussion ends in a private ballot.

## Run

With Docker and Docker Compose installed, run this from the repository root.

```sh
docker compose up --build
```

Open [localhost:8000](http://localhost:8000) and select **Join experiment**. The default starts immediately with two offline agents. No account, API key or model download is required. The first build needs internet access for images and packages.

## Change conditions

Edit `participants` in [config.yml](config.yml), then run `docker compose up -d --force-recreate app`. Open a fresh tab for each person and click Join in each one. Duplicating a joined tab can copy its seat token.

| Participants | YAML value | Tabs |
| --- | --- | --- |
| One human, two agents | `[human, ai, ai]` | 1 |
| Two humans, one agent | `[human, human, ai]` | 2 |
| Three humans | `[human, human, human]` | 3 |

The default is two rounds with 60 seconds to discuss and up to 30 seconds to vote. For a short rehearsal, set both durations to 15 seconds and recreate the app. Restore the defaults for the study. Restarting ends live rooms. Run `docker compose down` to stop while retaining records.

## Design decisions

1. **One server clock.** FastAPI serves the built React client and a WebSocket endpoint. A lock serializes each room's actions. The server checks round, phase, deadline and ballot ownership. Browsers render a relative countdown. Voting ends as soon as all three ballots arrive.
2. **Blind seats.** The server shuffles A, B and C. It starts when every human seat is filled. Each browser gets its own opaque reconnect token, its own ballot and the public discussion. No role map or individual voting progress is sent. Timing and wording may still give clues.
3. **Election.** Self-votes are allowed. Missed ballots count as abstentions. Each new discussion shows the previous totals and starts with an empty chat. The final plurality wins. Among tied players, compare earlier totals from newest to oldest, then draw uniformly if needed. The results page shows the deciding rule and every round's counts.
4. **Agents.** Offline rules schedule two contributions at varied times, react to keywords and previous results, and prefer contributions mentioning constructive actions or questions. Equal scores are randomized. These are simple simulated participants with a limited vocabulary. For optional generated chat, set `ollama_model` to a locally installed model name and make Ollama reachable at `host.docker.internal:11434` from Docker Desktop. The last eight messages go to that service. A timeout, invalid answer or unavailable model falls back to the offline policy. Ballots always use the same scoring rules.
5. **Storage and limits.** PostgreSQL stores settings, assigned roles and timestamped chat, ballot and phase events. The UI retains the latest 100 messages per round. A connected tab can refresh during play. Leaving the waiting room releases the seat. Once started, the clock continues through disconnects. Active state is in memory, so use one Uvicorn worker. This local demo has no production authentication, consent workflow or automatic data deletion. Avoid personal information in chat.

## Code and checks

[Docker experiment checks](https://github.com/Code-Smith-07/Consensus/actions/workflows/docker.yml) build the image, start both services, check the published frontend and run the rules and multiplayer tests inside Docker. The short test rounds use temporary configuration files.

- [game.py](backend/game.py) contains the state transitions, ballot validation and election rules. [main.py](backend/main.py) manages sockets, scheduling and persistence. [agents.py](backend/agents.py) defines the agent policy.
- [main.jsx](frontend/main.jsx) renders the screens. [useRoom.js](frontend/useRoom.js) owns the socket and reconnects. [schema.sql](backend/schema.sql) defines the research records.
- With Python 3.11 and dependencies from `backend/requirements.txt`, run `python -m unittest discover -s tests -v`. To test the real server, set `DATABASE_URL` to an empty disposable PostgreSQL database and run `python tests/smoke.py`. It runs the three conditions on port 18769 and writes test records.
- See [AI usage](ai_prompts.md) for prompts and tools.
