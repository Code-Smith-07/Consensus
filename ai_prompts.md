# AI usage log

## Tools

- OpenAI Codex desktop, GPT-6 coding assistant. The chat identifies the model family as GPT-6. A more specific serving build is unavailable in the conversation.
- Built-in OpenAI image_gen tool for the icon and table illustration. The tool did not report a model version. The [two image prompts](artwork/prompts.md) are recorded verbatim.
- Local command-line builds and testing used Git, npm, Vite, Python, PostgreSQL, Docker Compose configuration validation and Playwright Core with headless Chrome.
- The default running experiment uses rule-based agents. The optional local Ollama prompt is in [agents.py](backend/agents.py). The adapter was tested with simulated responses. No local language model was run during development.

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

## Development notes

The assistant proposed using the election itself as the game. The implementation kept scheduling, identity assignment and vote validation on the server. Tests covered the three human/agent combinations, timer expiry, reconnecting, invalid votes and tied results. The narrow-screen check exposed a fixed-width tally row at double text size. The fix moves the bar below its labels when space is limited.
