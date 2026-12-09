# Consensus

A local research demo for the Max Planck Institute for Human Development coding assessment. Three anonymous participants discuss who should make a decision for the group in a hypothetical follow-up task. Each discussion ends in a private ballot.

The original assessment submission ended with the vote tally. This update adds interactive play, an election replay and a local research dashboard.

## Contents

- [Quick start](#quick-start)
- [Try the replay](#try-the-replay)
- [Research lab](#research-lab)
- [Change conditions](#change-conditions)
- [Experiment flow](#experiment-flow)
- [System architecture](#system-architecture)
- [Data model](#data-model)
- [Repository map](#repository-map)
- [Tests and limits](#tests-and-limits)

## Quick start

Start Docker Desktop in Linux container mode, or Docker Engine with Compose v2.17 or newer. After cloning, run the launcher for your system.

| System | Launcher |
| --- | --- |
| macOS | Double-click `Start Consensus.command` or run `sh start.sh` |
| Linux | Run `sh start.sh` |
| Windows | Double-click `Start Consensus.cmd` |

For a terminal-only launch on any of these systems, run this from the repository root.

```sh
docker compose up --build
```

Open [localhost:8000](http://localhost:8000) and select **Join experiment**. The default room has one human and two agents. The first run needs internet for Docker images, packages and the [808 MB Llama 3.2 1B Instruct model](https://ollama.com/library/llama3.2:1b-instruct-q4_K_M). Ollama runs on the CPU inside Docker. Startup downloads the model once, reuses it on later launches and loads it before play. No API key or separate Ollama install is needed. Built with Llama. See the [model license](https://www.llama.com/llama3_2/license/).

Check `docker compose logs -f app` for progress and the active mode. If the download or warm-up fails, the game opens with scripted agents. Run `docker compose restart app` to retry. Run `docker compose down` to stop while keeping the model and stored records.

## Try the replay

After startup, open [the demo page](http://localhost:8000/?demo=1) in a fresh tab and select **Explore sample**. The example uses a fictional discussion. It runs through the same election rules without joining a room, running inference or writing to PostgreSQL. The ordinary participant page omits this button to avoid suggesting arguments before play.

1. In **Replay**, switch to round 2. Select the message where B asks about cost. The table shows what each player had said up to that moment. The times show seconds and minutes since the discussion began. Playback advances one message every three seconds.
2. In **Results**, the final vote is 1–1–1. Round 1 gave A two votes, so A wins. Message counts describe participation. They do not measure persuasion.
3. In **What if?**, move a single final vote from A to B. B now wins 2–1 over C. Switch back to **Results** to see the unchanged original result.
4. **Save totals as CSV** exports one row per round with message counts, vote totals, abstentions and the outcome. The dataset column distinguishes the example from a real run. The file omits chat text, individual ballots, roles and identifiers.

Live groups get the same review only after the final vote. The server keeps the latest 100 public messages per round for replay and counts all accepted turns. Each seat receives the same review through its existing WebSocket. Participants cannot retrieve a previous room by ID. The results reconnect window lasts five minutes. PostgreSQL retains the original research records separately.

The server computes the alternatives from aggregate totals. A vote can move to or from an abstention. Only tied candidates advance to the preceding tally. If a hypothetical result still needs a random draw, the review lists eligible winners and leaves the draw unresolved.

## Research lab

The operator interface is optional. The default game needs no key. For a local demo, generate a fresh random key and put it in an untracked `.env` file beside `compose.yaml` as `CONSENSUS_LAB_KEY=<random key>`. Use at least 24 characters. Keep it private. The running app can generate a key with this command.

```sh
docker compose exec app python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Run `docker compose up -d --force-recreate app` before starting any rooms. Open [Research lab](http://localhost:8000/?lab=1), enter the same key and unlock the dashboard. Keys stay in memory in the lab tab. Lock it before sharing your screen. The API rejects requests when the key is missing, too short or incorrect. This shared key is for local demos only.

1. Set the human count, rounds and timers. Choose scripted agents or the model already prepared at startup. If no model is loaded, only scripted play is available. Choose the default mix of profiles or assign the same discussion style to every agent.
2. Enable the optional identity challenge for a post-election reveal. Create a room and open its local invitation in a fresh tab per person. The lab updates every four seconds. Each invitation is for a single game, separate from the ordinary waiting room. Waiting invitations last until the server restarts or play begins.
3. Tap another pawn to address it in public. Early in a round, an addressed agent can respond to that specific turn once before making its recommendation. The server reserves time for voting. Late questions can go unanswered. Motion can be paused independently of the game clock.
4. After voting, open **Map** to filter directed exchanges in the replay by speaker and recipient. Untargeted comments count as group messages. The map does not infer agreement or causation. Use **Identities** to predict both other seats and record confidence. Each human receives the answers privately only after submitting both guesses. Agent seats include scripted and model-backed play.
5. Examine the most recent 100 completed sessions. Select one condition to filter the prediction statistics and CSV. Unanimity means all three final ballots went to the same seat. The identification score counts individual guesses, including two per completed response. CSV confidence is the sum of percentage points across guesses. The comparison is descriptive because timers, profiles and models can differ.
6. Inspect a completed game for agent ballots, supporting excerpts, rubric explanations and timing. Decision time includes rule processing or fallback. It uses the original recommendation time when a vote reused that recommendation. Older records may lack timings. Keep this screen private because it includes quotes and individual agent decisions.

## Change conditions

Edit [config.yml](config.yml), then run `docker compose up -d --force-recreate app`. Open a fresh tab for each person and select **Join experiment** in each one. Duplicating a joined tab can copy its seat token.

| Participants | `participants` value | Tabs |
| --- | --- | --- |
| One human, two agents | `[human, ai, ai]` | 1 |
| Two humans, one agent | `[human, human, ai]` | 2 |
| Three humans | `[human, human, human]` | 3 |

| Setting | Default | What it controls |
| --- | --- | --- |
| `rounds` | `2` | Number of discussion and vote cycles |
| `discussion_seconds` | `120` | Time to discuss in each round. Use `60` for the pace suggested in the assessment. |
| `voting_seconds` | `30` | Maximum time to vote in each round |
| `reveal` | `false` | Optional identity challenge after results. Lab rooms have their own setting. |
| `ollama_model` | `llama3.2:1b-instruct-q4_K_M` | Set to `null` for scripted agents, or `llama3.2:3b` for the [2 GB model](https://ollama.com/library/llama3.2:3b) |

The default gives participants two minutes per discussion so they have more time to type. For a quick rehearsal, set both durations to 15 seconds and recreate the app. Short rounds give the model less time to respond. Three-human rooms skip model preparation.

## Experiment flow

```mermaid
flowchart LR
    W["Waiting room"] -->|"All human seats filled"| D["Discussion"]
    D -->|"Discussion clock expires"| V["Private ballot"]
    V -->|"Next round: show tally and clear chat"| D
    V -->|"Final round counted"| R["Results"]
```

- **Blind seats.** The server shuffles A, B and C. Each human receives a reconnect token, their own ballot and the public discussion. The server withholds identities throughout the election and keeps other players' ballots private. Only an enabled post-election challenge can reveal identities. Timing and wording can still give clues.
- **Conference table.** Each seat shows its latest public message above its game piece, with the conversation panel beside the table on wider screens. On narrow screens, the panel stacks below and one wide bubble points to the latest speaker. The conversation log retains up to 100 messages from the current round. Piece movement respects the reduced-motion preference.
- **Private ballots.** Each player can vote once per round for any of the three seats, including their own. Voting ends when all three ballots arrive or the clock expires. Missing ballots count as abstentions.
- **Final result.** The most votes in the last round wins. For a tie, compare earlier tallies among the tied players from newest to oldest, then draw uniformly if they are still tied. Everyone sees the round totals and the deciding rule.

## System architecture

```mermaid
flowchart LR
    B["Browser tabs<br/>React UI and reconnect token"]
    C["config.yml<br/>Seats, rounds, timers, model"]

    subgraph D["Docker Compose"]
        A["FastAPI and Uvicorn<br/>One worker, one lock per room"]
        P[("PostgreSQL<br/>Experiment and event records")]
        O["Ollama<br/>Local CPU inference"]
        R[("records volume")]
        M[("models volume")]
        A -->|"Append rows"| P
        A <-->|"Download, warm up, generate"| O
        P --- R
        O --- M
    end

    C -->|"Mounted read-only"| A
    B <-->|"HTTP for UI and settings, WebSocket for play"| A
```

**One server clock.** The Docker build compiles React using Vite. FastAPI serves those files, `GET /api/settings` and `/ws` on port 8000. Each browser stores its seat token in session storage. The server owns the clock, checks actions against the current round and phase, and sends each seat its own view. Inference runs outside the room lock so it does not hold up human actions.

**Agent context.** The [Listener](backend/personas/listener.md) and [Planner](backend/personas/planner.md) have separate [round memories](backend/personas/memory.md). A reply targets the latest contribution from another seat or the original question when addressed directly. The app supplies that player's name and an excerpt of their point. If the model goes off topic or runs out of time, a rule-based follow-up still addresses that point. Memory is cleared when the room reaches results.

**Agent recommendations and ballots.** Before the discussion ends, each bot uses the same [rubric](backend/personas/ballot.md) to choose a player and a reason. It gets independently shuffled labels and up to three excerpts per candidate. Private memory, identity, prior recommendations, other ballots and past tallies are excluded. The bot names its recommendation in chat and quotes the contribution that supports it. If that chat turn is accepted before the deadline, the bot submits the same choice privately when voting opens. Players can infer a bot's preference from its recommendation. Both bots share the same model weights, and slow or invalid output uses a rule-based fallback.

## Data model

The schema lives in [backend/schema.sql](backend/schema.sql). An experiment row is created when the waiting room fills. The server appends an event for each accepted chat message, vote and phase change.

```mermaid
erDiagram
    EXPERIMENTS ||--o{ EVENTS : records

    EXPERIMENTS {
        uuid id PK
        timestamptz started_at
        jsonb settings
        jsonb roles
    }

    EVENTS {
        bigserial id PK
        uuid experiment_id FK
        timestamptz recorded_at
        integer round_number
        text kind
        text player
        jsonb payload
    }
```

| Data | Contents |
| --- | --- |
| `experiments.settings` | Effective configuration for that run, including agent profiles and the model in use |
| `experiments.roles` | Mapping of A, B and C to human or AI |
| `events.player` | Seat label on chat and vote events. Empty on phase events |
| `events.payload` for `chat` and `vote` | Message text or ballot choice, plus `source` (`human`, `model` or `rules`). Bot replies record their addressee and excerpt. Recommendations and corresponding ballots record the choice, reason and evidence. |
| `events.payload` for phase changes | Round totals so far, winner and deciding rule when available |

A `prediction` event records an optional pair of identity guesses, their confidence scores and the actual roles after the election.

The live room, reconnect tokens and agent memories are kept in process memory. PostgreSQL retains the research records after a restart. A restart ends active rooms.

## Repository map

```text
Consensus/
├── .github/
│   └── workflows/
│       └── docker.yml            Build, health checks and multiplayer smoke test
├── .dockerignore                Keep local files out of the Docker build
├── .gitattributes               Repository line endings
├── .gitignore                   Local outputs and dependencies
├── Dockerfile                   Ollama runtime, Vite build and FastAPI image
├── compose.yaml                 Services, health checks and persistent volumes
├── config.yml                   Seat mix, timers, rounds and model
├── start.sh                     macOS and Linux launcher
├── Start Consensus.command      Double-click launcher for macOS
├── Start Consensus.cmd          Double-click launcher for Windows
├── README.md                    Run guide and architecture
├── ai_prompts.md                Development prompts and tool disclosure
├── docs/
│   └── ai-prompt-record.md       Paraphrased development prompts
├── artwork/
│   └── prompts.md               Prompts for the icon and table illustration
├── backend/
│   ├── __init__.py              Python package marker
│   ├── main.py                  HTTP, WebSockets, matching and event logging
│   ├── lab.py                   Operator authentication, protocols and database reports
│   ├── game.py                  Room state, clock, ballot rules and decision paths
│   ├── example.py               Fictional two-round walkthrough
│   ├── agents.py                Agent scheduling, model calls and fallback rules
│   ├── model.py                 Download, cache check and model warm-up
│   ├── requirements.txt         Pinned Python dependencies
│   ├── schema.sql               PostgreSQL tables and foreign key
│   └── personas/
│       ├── listener.md          Discussion profile focused on inclusion
│       ├── planner.md           Discussion profile focused on practical choices
│       ├── memory.md            Prompt template for private round context
│       └── ballot.md            Shared rubric for the independent ballots
├── frontend/
│   ├── index.html               Vite entry page and browser metadata
│   ├── main.jsx                 Landing, lobby, discussion and vote
│   ├── Discovery.jsx            Directed-message map and optional identity challenge
│   ├── Lab.jsx                  Research dashboard and invitations
│   ├── lab.css                  Responsive research layout
│   ├── play.css                 Table motion, game controls and reduced motion
│   ├── Review.jsx               Results, replay, simulation and aggregate CSV
│   ├── review.css               Responsive review controls and cards
│   ├── ConferenceTable.jsx      Discussion scene, live bubbles and game pieces
│   ├── useRoom.js                WebSocket lifecycle and reconnect token
│   ├── styles.css               Responsive layouts and visual styles
│   ├── package.json             React, Vite and frontend scripts
│   ├── package-lock.json        Locked frontend dependencies
│   └── public/
│       ├── conference/
│       │   ├── player-a.png     Cobalt game piece
│       │   ├── player-b.png     Amber game piece
│       │   ├── player-c.png     Coral game piece
│       │   └── table.png        Round table cutout
│       ├── icon-32.png          Browser tab icon
│       ├── icon-180.png         Apple touch icon
│       ├── icon-192.png         Web app icon
│       ├── icon-512.png         Large web app icon
│       ├── manifest.webmanifest  Home screen metadata and icons
│       └── table.webp           Three-player table artwork
└── tests/
    ├── smoke.py                 Real WebSocket and PostgreSQL test for all seat mixes
    ├── test_game.py             Election rules and agent response handling
    ├── test_lab.py              Protocol, prediction and directed reply checks
    ├── test_review.py           Tie paths, ballot alternatives and transcript privacy
    ├── test_privacy.py          Separate context and anonymised ballots
    └── test_setup.py            Model cache, startup fallback and skipped setup
```

## Tests and limits

- [Docker experiment checks](https://github.com/Code-Smith-07/Consensus/actions/workflows/docker.yml) build the image, start the services, check the frontend and exercise all three participant mixes using short rounds.
- With Python 3.11 and dependencies from [backend/requirements.txt](backend/requirements.txt), run `python -m unittest discover -s tests -v`. For the full WebSocket smoke test, set `DATABASE_URL` to an empty disposable PostgreSQL database and run `python tests/smoke.py`. It starts a temporary server on port 18769 and writes test records.
- The Mac launcher, first model download, cached restart and a full model-backed game were tested on Apple Silicon. Linux amd64 runs in GitHub Actions. A full native Windows Docker session is unverified.
- Allow at least 3 GB of Docker RAM for the 1B model and several GB of disk space. The 3B model needs more memory and CPU time. First model preparation has a ten-minute limit.
- This is a local demo with a single Uvicorn worker. The operator key is local only. It has no production authentication, consent workflow or automatic data deletion. Avoid entering personal information in chat.

See the [AI usage log](ai_prompts.md) for development prompts and tools.
