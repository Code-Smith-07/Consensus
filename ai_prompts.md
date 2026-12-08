# AI usage log

This guide summarizes the prompts that shaped Consensus. The selected prompts and the more detailed [development prompt record](docs/ai-prompt-record.md) paraphrase the requests while preserving their technical meaning. The [image generation prompts](artwork/prompts.md) and [runtime agent prompts](backend/personas/) are available separately.

## Tools and models

| Tool | Model | Work |
| --- | --- | --- |
| OpenAI Codex desktop | `gpt-6.2-astra`, `gpt-6-astra`, `gpt-6.2-sol` | Planning, implementation, review and testing |
| Cursor Grok Build cloud agent | Grok 4.7 | Investigated the Docker CI failure and verified the workflow locally |
| OpenAI ImageGen | Model version unavailable in the tool output | Created the icon, hero illustration, individual player sprites and conference table |
| Ollama | `llama3.2:1b-instruct-q4_K_M` | Default runtime model for discussion replies and voting recommendations |
| Ollama | `hf-lexi-llama-3-8b-uncensored_q4_k_m:latest` | Earlier local test of the model adapter |

## Selected development prompts

1. **Design the experiment.** Plan a lightweight three-participant election. Show how people join, discuss, vote privately and see the results. Support the three required human and AI configurations.
2. **Make local startup straightforward.** Provide launchers for macOS, Linux and Windows. Once Docker is available, download and start the default local model automatically. Cache the model for later launches.
3. **Investigate Docker CI.** Identify the cause of the failing workflow and keep its existing checks intact. Reproduce the workflow commands locally and verify the one-human and two-human flows.
4. **Give the agents separate context.** Create distinct Listener and Planner personas with separate round memories. Use anonymous labels and the same criteria when generating each agent's recommendation.
5. **Ground discussion and voting in evidence.** Address the player whose point is being answered and cite that contribution. Ask each agent to name a candidate and explain its reasoning before discussion closes. Record the corresponding ballot privately.
6. **Build a responsive conference scene.** Give each seat an illustrated player and a speech bubble that grows with its message. Keep the chat readable on small screens and at larger text sizes.
7. **Verify the complete flow.** Test the running app with real model responses. Check self-votes, duplicate vote rejection, phase timing and the match between published recommendations and recorded ballots.

## Outcomes and limits

- The Docker CI investigation traced the failed run to a GitHub billing lock that prevented runner assignment. The workflow commands passed locally. [Failed workflow run](https://github.com/Code-Smith-07/Consensus/actions/runs/47689812905)
- Local checks covered all three participant configurations, reconnects, expired timers, tied results and long messages with enlarged text. In a two-round model test, all four private AI ballots matched the recommendations posted before the voting phase.
- The 1B model can produce weak, slow or invalid responses. The app records whether each generated reply or ballot used the model or the fallback rules. The two agents use separate prompts and share the same model weights.
