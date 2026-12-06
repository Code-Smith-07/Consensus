# AI usage log

## Tools

- OpenAI Codex desktop with `gpt-6.2-astra` for planning, implementation, debugging and release. The session metadata confirms the same model for all four turns.
- Built-in OpenAI image_gen tool for the icon and table illustration. The tool did not report a model version. The [two image prompts](artwork/prompts.md) are recorded verbatim.
- Local command-line builds and testing used Git, npm, Vite, Python, PostgreSQL, Docker Compose, GitHub Actions and Playwright Core with headless Chrome.
- Cursor Grok Build cloud agent with Grok 4.7 for the Docker CI investigation below.
- The default running experiment uses rule-based agents. The optional local Ollama prompt is in [agents.py](backend/agents.py). The adapter was tested with simulated responses and with a local Ollama model, `hf-lexi-llama-3-8b-uncensored_q4_k_m:latest`. The synthetic player message was “How could we decide fairly if the group disagrees?” The test checked that the answer came from the model. This model is optional and is not bundled with the application.

## User prompts in order

The first message included private hiring correspondence and the supplied assessment. Those source documents and personal workspace settings are excluded from this public-facing log. The text below preserves the candidate's requests, including spelling.

1. Initial review

   > i received this mail:

   [Private email omitted]

   > and also see this file attached

   The attached document was the v4 multi-participant human-AI experiment assessment.

2. Planning

   > ok whats ur plan how we gonna achieve this? shall we make any game 3 player or how we will demonstrate them

3. Implementation

   > ok start building now, u already know my design language

4. Permission to run automated localhost layout and multiplayer checks

   > Yes, automated local tests only

5. Final checks and publication

   > finish docker and everything remaining bro and push to github already

6. Docker CI failure

   Cursor Grok Build cloud agent, model Grok 4.7.

   > Fix the failing Docker CI workflow with a minimal root-cause change. Do not weaken, skip or delete any test or check, and do not change the app's design, flow or features. Verify the workflow commands end to end, including a full browser session in the default `[human, ai, ai]` config and in `[human, human, ai]`.

## Development notes

The assistant proposed using the election itself as the game. The implementation kept scheduling, identity assignment and vote validation on the server. Tests covered the three human/agent combinations, timer expiry, reconnecting, invalid votes and tied results. The narrow-screen check exposed a fixed-width tally row at double text size. The fix moves the bar below its labels when space is limited.

The Docker CI investigation found no defect in the workflow, image, Compose file, or experiment. Run [47689812905](https://github.com/Code-Smith-07/Consensus/actions/runs/47689812905) failed in about three seconds. Job `experiment` was never assigned a runner and recorded no steps. GitHub's annotation was: "The job was not started because your account is locked due to a billing issue." The run log archive is empty. The same commands the workflow runs — `docker compose up --build -d --wait --wait-timeout 90`, the three curl checks, `python -m unittest discover -s tests -v`, and `python - < tests/smoke.py` — passed locally. A headless Chrome session of `[human, ai, ai]` reached "Player A elected", and two sessions of `[human, human, ai]` both reached "Player B elected" with the same tally. No test or check was removed or weakened.
