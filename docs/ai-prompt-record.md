# Development prompt record

This record paraphrases the implementation and testing requests for Consensus. Each entry preserves the requested work and its constraints. The [AI usage log](../ai_prompts.md) provides a shorter overview and identifies the tools and models used.

## Planning and implementation

1. Plan how to implement and demonstrate the assessment. Evaluate whether a three-player game would provide a clear demonstration.
2. Begin implementing the application using the project's established design preferences.
3. Complete the Docker setup and the remaining project implementation.

## Docker CI investigation

1. Diagnose the Docker CI failure and make the smallest change that addresses its root cause. Preserve every existing test and check, as well as the app's design, flow, and features. Verify the workflow end to end, including complete browser sessions with one human and two AI agents and with two humans and one AI agent.

## Agents and runtime verification

1. Give the two AI agents in the one-human configuration distinct personas and memory contexts defined in Markdown. Keep their reasoning paths independent to reduce influence on each other's votes.
2. Test the running application from the terminal. Confirm whether self-voting is intentional and verify whether the AI agents use a language model or rule-based behavior.
3. Have each agent address the player it is replying to and refer to the specific statement it is answering. Before the round deadline, have each agent state in chat whom it intends to vote for and explain its reasoning. Use the discussion itself as evidence for those decisions.

## Conference interface

1. Seat the three illustrated players around a round conference table. Show each player's messages in a bubble above their head. Let the bubbles expand for longer messages while keeping them separate. Create individual 3D-style PNG illustrations and add movement where practical.
2. Keep enlarged text contained within the interface.
3. Try a vivid yellow background behind the players. Move the transcript to the right of the table or use another placement that improves the layout.
4. Keep the logo green and use vivid yellow or orange for the other green interface elements.
5. Set the conference background to green and remove the narrow colored stripe beside each transcript message.

## Cross-platform startup

1. Provide launch scripts for macOS, Linux, and Windows so reviewers can start the app after cloning the repository. Have the scripts download a lightweight local AI model, connect it to the application, and start the system automatically.
2. Consider Llama 3.2 1B for a smaller download of about 0.8 GB and Llama 3.2 3B for a more capable option of about 2 GB.

## Repository documentation and discussion timing

1. Follow the documentation style of the existing repositories. Add a detailed file tree, an entity-relationship diagram, and related technical documentation to the README.
2. Give human participants two minutes per discussion round so they have enough time to type their responses.

The [image generation prompts](../artwork/prompts.md) are stored with the artwork. The [runtime agent prompts](../backend/personas/) are stored with the backend.

## Post-submission extension

Paraphrased development request, separate from the original assessment work.

1. Extend Consensus with a distinctive demonstration of its research potential for technical reviewers.

2. Implement the proposed researcher controls, optional post-election identity predictions, agent decision records, directed interaction map and comparisons across participant configurations. Make the experience more interactive through animated play and moving agents.

3. Check the game for reproducible defects and fix confirmed issues. Review whether more game elements would improve the participant experience.

The sample dialogue is fictional and was written for the walkthrough. OpenAI Codex desktop (GPT-6) implemented the review, tested it using Python, PostgreSQL, Vite and headless Chrome, adapted the existing game artwork and added motion, controls, local research tools and validation. The follow-up checks used scripted agents with PostgreSQL and headless Chrome. This verification did not run a fresh model download.
