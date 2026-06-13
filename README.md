# How AI Agents Evolve: Self-Improving Agents Without Retraining

[![License](https://img.shields.io/badge/License-MIT--0-blue.svg?style=for-the-badge)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.10+-green.svg?style=for-the-badge&logo=python)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-blue.svg?style=for-the-badge)](https://strandsagents.com) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-gpt--oss-orange.svg?style=for-the-badge)](https://aws.amazon.com/bedrock/) [![AgentCore](https://img.shields.io/badge/Bedrock_AgentCore-production-green.svg?style=for-the-badge)](https://aws.amazon.com/bedrock/agentcore/)

*Research-backed techniques for building agents that don't hallucinate and don't waste tokens — then taking them to production. Governed memory, security defenses, subgoal planning, mistake learning, and multi-agent evolution, built with Strands Agents and Amazon Bedrock AgentCore.*

> Demos run on **Amazon Bedrock** (OpenAI open-weight `gpt-oss`) by default, or **OpenAI** directly with one switch. The same patterns carry over to other agent frameworks.

---

## Projects

| Project | Description | Paper |
|---------|-------------|-------|
| [**01 - Memory That Governs**](./01-memory-that-governs/) | Governed memory as context engineering: a deterministic gate validates and deduplicates every write, so hallucinated facts never reach memory and recalls stay token-lean. Runs on Bedrock (gpt-oss) or OpenAI; ships to AgentCore Memory for production | ![Governed](https://img.shields.io/badge/-Governed_Memory-blue) |
| [**02 - Zombie Agent Defense**](./02-zombie-agent-defense/) | Detecting and defending against memory poisoning attacks that compromise self-evolving agents | ![Zombie](https://img.shields.io/badge/-Zombie_Agents-critical) |
| [**03 - Subgoal Planning**](./03-subgoal-planning/) | Decomposing complex tasks into verifiable subgoals to prevent agents from getting stuck midway and burning tokens | ![MiRA](https://img.shields.io/badge/-MiRA_SGO-orange) |
| [**04 - Learning From Mistakes**](./04-learning-from-mistakes/) | Agents that cluster past failures into a "mistake notebook" and use it as guidance for new tasks | ![Mistake](https://img.shields.io/badge/-Mistake_Notebook-red) |
| [**05 - Multi-Agent Evolution**](./05a-self-evolving-agents/) | _(merge in progress)_ Co-evolving agents (Challenger/Planner/Solver/Critic) and meta-agents that design other agents, consolidated into one advanced multi-agent demo | ![SAGE](https://img.shields.io/badge/-SAGE-purple) ![Memento](https://img.shields.io/badge/-Memento--Skills-green) |

---

## The Big Picture

Traditional AI agents are static: each invocation starts from zero. These demos implement techniques from recent research (Sep 2025 - Mar 2026) that enable agents to **improve between sessions** without model fine-tuning.

![Static agent vs self-evolving agent: memory and feedback loops make the difference](images/how-ai-agents-evolve-static-vs-self-improving-comparison.png)

The key insight across the demos: **agents can evolve at inference time** through structured memory, quality gates, and feedback loops — no retraining required. But "evolving" only helps if the agent stays accurate and efficient, so each demo ties back to the same question: *your AI assistant builds an agent that works in the demo — why does it fail in production, and how do you stop it from hallucinating and burning tokens?*

---

## Research Background

This repository implements findings from 30+ papers analyzed in our [research](./research/PAPERS.md). The top trending topics in agent evolution (March 2026):

1. **Self-modifying agents** — Hyperagents (Facebook Research) is the most viral agent paper
2. **Agent memory systems** — MemOS, Mem0 dominate infrastructure
3. **Long-horizon web agents** — MiRA took Gemma3-12B from 6.4% to 43% on WebArena
4. **Agents designing agents** — Memento-Skills, MetaClaw
5. **Agent security** — Zombie Agents, SUDO attacks

For implementation analysis and framework comparison, see [research/ANALYSIS.md](./research/ANALYSIS.md).

---

## Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager
- AWS credentials with Amazon Bedrock access (default), **or** an `OPENAI_API_KEY`

**Model Configuration:**
Demos are provider-agnostic via a `get_model()` helper. By **default** they run on **Amazon
Bedrock** using OpenAI's open-weight `gpt-oss` models (no OpenAI key required). Set
`MODEL_BACKEND=openai` with an `OPENAI_API_KEY` to use OpenAI directly instead — the agent
code never changes. See [Strands Model Providers](https://strandsagents.com/latest/user-guide/concepts/model-providers/).

---

## Quick Start

```bash
git clone https://github.com/elizabethfuentes12/how-agents-evolve-sample-for-aws.git
cd how-agents-evolve-sample-for-aws/01-memory-that-governs

uv venv && source .venv/bin/activate
uv pip install -r requirements.txt

# Default: Amazon Bedrock with OpenAI's open-weight gpt-oss (uses your AWS credentials).
uv run test_governed_memory.py

# Prefer OpenAI directly? Set the backend and your key, then run the same script:
#   echo "MODEL_BACKEND=openai"  > .env
#   echo "OPENAI_API_KEY=sk-..." >> .env
```

Each demo folder is self-contained with its own `requirements.txt`, `.env.example`, Python script, and Jupyter notebook.

---

## Technologies Used

| Technology | Purpose |
|------------|---------|
| [**Strands Agents**](https://strandsagents.com) | The agent harness: agent loop, tools, hooks, state, multi-agent orchestration |
| [**Amazon Bedrock**](https://aws.amazon.com/bedrock/) | Default model backend — OpenAI open-weight `gpt-oss` (swap to OpenAI directly with one flag) |
| [**Amazon Bedrock AgentCore**](https://aws.amazon.com/bedrock/agentcore/) | Production runtime + managed Memory for the same agents |
| [**OpenTelemetry**](https://opentelemetry.io/) | Distributed tracing (disabled by default in demos) |

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
