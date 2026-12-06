# Consensus

Three anonymous players discuss who should make a decision for the group in a hypothetical follow-up task. Each discussion ends in a private ballot.

## Run

Start Docker Desktop in Linux container mode, or Docker Engine with Compose v2.17 or newer. After cloning, run the launcher for your system. It starts the services and opens the game when ready.

| System | Launcher |
| --- | --- |
| macOS | Double-click `Start Consensus.command` or run `sh start.sh` |
| Linux | Run `sh start.sh` |
| Windows | Double-click `Start Consensus.cmd` |

For a terminal-only launch on any of these systems, run this from the repository root.

```sh
docker compose up --build
```

Open [localhost:8000](http://localhost:8000) and select **Join experiment**. The default seats are one human and two agents. The first run needs internet for Docker images, packages and the [808 MB Llama 3.2 1B Instruct model](https://ollama.com/library/llama3.2:1b-instruct-q4_K_M). Built with Llama. See the [model license](https://www.llama.com/llama3_2/license/). Ollama runs on the CPU inside Docker. It downloads the model once into a named volume, checks the cache on later starts and loads the model before play. No API key or host Ollama installation is required.

Check `docker compose logs -f app` for progress and the active mode. A failed download or warm-up enables scripted replies. Run `docker compose restart app` to retry. Set `ollama_model: llama3.2:3b` for the [2 GB model](https://ollama.com/library/llama3.2:3b) or `ollama_model: null` for scripted play. Three-human rooms skip model setup. Run `docker compose down` to stop and keep the model and data.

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
4. **Agents.** Agents schedule two contributions per round. The model sees recent discussion through the internal Docker network. Slow or invalid replies fall back to local rules. Ballots use keyword scoring with random tie-breaking.
5. **Storage and limits.** PostgreSQL stores settings, assigned roles and timestamped chat, ballot and phase events. The UI retains the latest 100 messages per round. A connected tab can refresh during play. Leaving the waiting room releases the seat. Once started, the clock continues through disconnects. Active state is in memory, so use one Uvicorn worker. This local demo has no production authentication, consent workflow or automatic data deletion. Avoid personal information in chat.

## Code and checks

[Docker experiment checks](https://github.com/Code-Smith-07/Consensus/actions/workflows/docker.yml) build the image, start both services, check the published frontend and run the rules and multiplayer tests inside Docker. The short test rounds use temporary configuration files.

- [game.py](backend/game.py) contains the state transitions, ballot validation and election rules. [main.py](backend/main.py) manages sockets, scheduling and persistence. [agents.py](backend/agents.py) defines the agent policy.
- [main.jsx](frontend/main.jsx) renders the screens. [useRoom.js](frontend/useRoom.js) owns the socket and reconnects. [schema.sql](backend/schema.sql) defines the research records.
- With Python 3.11 and dependencies from `backend/requirements.txt`, run `python -m unittest discover -s tests -v`. To test the real server, set `DATABASE_URL` to an empty disposable PostgreSQL database and run `python tests/smoke.py`. It runs the three conditions on port 18769 and writes test records.
- See [AI usage](ai_prompts.md) for prompts and tools.
