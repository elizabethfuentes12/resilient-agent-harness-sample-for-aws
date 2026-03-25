# How AI Agents Evolve: Self-Improving Agents Without Retraining

[![License](https://img.shields.io/badge/License-MIT--0-blue.svg?style=for-the-badge)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.10+-green.svg?style=for-the-badge&logo=python)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-blue.svg?style=for-the-badge)](https://strandsagents.com) [![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-orange.svg?style=for-the-badge)](https://platform.openai.com/)

*Research-backed techniques for building AI agents that improve post-deployment: self-evolution, governed memory, mistake learning, agent-designed agents, security defenses, and subgoal planning.*

> This repository uses Strands Agents with OpenAI. Similar patterns can be applied in LangGraph, AutoGen, or other agent frameworks.

---

## Projects

| Project | Description | Paper |
|---------|-------------|-------|
| [**01 - Self-Evolving Agents**](./01-self-evolving-agents/) | Four co-evolving agents (Challenger, Planner, Solver, Critic) that generate their own training data and grow a dataset of increasingly difficult problems | ![SAGE](https://img.shields.io/badge/-SAGE-purple) |
| [**02 - Memory That Governs**](./02-memory-that-governs/) | Schema-enforced memory that validates, deduplicates, and redacts PII before storing agent observations | ![Governed](https://img.shields.io/badge/-Governed_Memory-blue) |
| [**03 - Learning From Mistakes**](./03-learning-from-mistakes/) | Agents that cluster past failures into a "mistake notebook" and use it as guidance for new tasks | ![Mistake](https://img.shields.io/badge/-Mistake_Notebook-red) |
| [**04 - Agents Designing Agents**](./04-agents-designing-agents/) | A meta-agent that creates task-specific agents by generating tools and skills from experience | ![Hyperagents](https://img.shields.io/badge/-Hyperagents-green) ![Memento](https://img.shields.io/badge/-Memento--Skills-green) |
| [**05 - Zombie Agent Defense**](./05-zombie-agent-defense/) | Detecting and defending against memory poisoning attacks that compromise self-evolving agents | ![Zombie](https://img.shields.io/badge/-Zombie_Agents-critical) |
| [**06 - Subgoal Planning**](./06-subgoal-planning/) | Decomposing complex tasks into verifiable subgoals to prevent agents from getting stuck midway | ![MiRA](https://img.shields.io/badge/-MiRA_SGO-orange) |

---

## The Big Picture

Traditional AI agents are static: each invocation starts from zero. These demos implement techniques from recent research (Sep 2025 - Mar 2026) that enable agents to **improve between sessions** without model fine-tuning.

```
Static Agent                    Self-Evolving Agent
─────────────                   ───────────────────
Session 1: solve task           Session 1: solve task → store experience
Session 2: solve task (no       Session 2: retrieve experience → solve better
           memory of session 1)  Session 3: retrieve + new patterns → solve even better
```

The key insight across all 6 demos: **agents can evolve at inference time** through structured memory, quality gates, and feedback loops. No retraining required.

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
- `OPENAI_API_KEY` environment variable

**Model Configuration:**
All demos use OpenAI with GPT-4o-mini by default. You can swap to any provider supported by Strands. See [Strands Model Providers](https://strandsagents.com/latest/user-guide/concepts/model-providers/) for configuration.

---

## Quick Start

```bash
git clone https://github.com/elizabethfuentes12/how-agents-evolve-sample-for-aws.git
cd how-agents-evolve-sample-for-aws/01-self-evolving-agents

uv venv && source .venv/bin/activate
uv pip install -r requirements.txt
echo "OPENAI_API_KEY=your-key" > .env

uv run test_self_evolving.py
```

Each demo folder is self-contained with its own `requirements.txt`, `.env.example`, Python script, and Jupyter notebook.

---

## Technologies Used

| Technology | Purpose |
|------------|---------|
| [**Strands Agents**](https://strandsagents.com) | AI agent framework with multi-agent orchestration, hooks, and state management |
| [**OpenAI GPT-4o-mini**](https://platform.openai.com/) | LLM backbone for all agent roles |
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
