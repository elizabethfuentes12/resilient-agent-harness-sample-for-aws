# Why AI Agents Fail in Production — and How to Make Them Evolve Instead

[![License](https://img.shields.io/badge/License-MIT--0-blue.svg?style=for-the-badge)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.10+-green.svg?style=for-the-badge&logo=python)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-1.43.0-blue.svg?style=for-the-badge)](https://strandsagents.com) [![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991.svg?style=for-the-badge&logo=openai)](https://platform.openai.com/) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-gpt--oss-orange.svg?style=for-the-badge)](https://aws.amazon.com/bedrock/)

> **Last updated:** 2026-06-17

**Your AI assistant builds an agent. It's flawless in the demo. Then it ships — and hallucinates facts into its own memory, gets poisoned by a web page, silently drops a step in a multi-step task, or re-reasons the same answer a thousand times.** This repo is four runnable demos that reproduce each failure *and* fix it with the same idea: a good **agent loop** — the model wrapped in deterministic primitives (hooks, multi-agent graphs, self-written tools) that catch what the model alone can't. No fine-tuning. Built with [Strands Agents](https://strandsagents.com); runs locally on OpenAI, ships to Amazon Bedrock AgentCore.

> Demos run on **OpenAI `gpt-4o-mini`** by default (just an API key, no AWS setup), or switch to **Amazon Bedrock** (open-weight `gpt-oss`) by editing the model block at the top of each script. The same patterns carry over to other agent frameworks.

---

## Why do AI agents fail in production?

**The demo and production are different problems.** An agent that works once, in a clean session, with a friendly prompt, meets four things in production it never saw in the demo: **memory it can't trust** (one hallucinated fact comes back as context forever), **untrusted input it does trust** (a poisoned web page rewrites its own memory), **multi-step tasks where a step silently fails** (a tool says "done" but nothing actually saved), and **repeated work it re-pays for** (it re-reasons the same deterministic answer every call). Each demo here reproduces one of these failures with real, measured output — then shows the deterministic fix.

---

## Projects

| Project | Description | Paper |
|---------|-------------|-------|
| [**00 - Agent Resilience Journey**](./00-agent-resilience-journey/) | **Start here.** The spine of the series, built as the **Diagnose → Fix → Validate** loop from the Strands chaos docs: break a travel agent's tools with all seven chaos effects (pre-hook cancels the call; post-hook corrupts the response) across three tools, then add one fix per failure type — an `AfterToolCallEvent` result-rewrite for corruption, a `BeforeToolCallEvent` fallback tool for cancelled writes, failure-awareness prompting where nothing can recover — and re-run the whole suite to prove the fixes worked (and catch any regression). Diagnoses the failures the deep-dives below fix in depth | ![Chaos Testing](https://img.shields.io/badge/-Chaos_Testing-orange) ![Strands Evals](https://img.shields.io/badge/-Strands_Evals_1.0-blue) |
| [**01 - Memory Guardrails**](./01-memory-guardrails/) | Stop AI agent hallucinations: a native Strands `BeforeToolCallEvent` hook validates and deduplicates every memory write *before* it happens, so hallucinated facts never reach memory and recalls stay token-lean. Local demo (OpenAI or Bedrock) ships to AgentCore Runtime + Memory, with guardrail rules editable live in DynamoDB | ![Memory Guardrails](https://img.shields.io/badge/-Memory_Guardrails-blue) |
| [**02 - Memory Poisoning Defense**](./02-memory-poisoning-defense/) | A poisoned note in the agent's own memory survives a restart and triggers data exfiltration — until a deterministic `BeforeToolCallEvent` gate blocks the dangerous action. Memory in native `agent.state` + `FileSessionManager`; runs on Bedrock (gpt-oss) or OpenAI | ![Memory Poisoning](https://img.shields.io/badge/-Memory_Poisoning-critical) |
| [**03 - Multi-Step Task Planning**](./03-multi-step-task-planning/) | An agent books a multi-flight trip, trusts each tool's "confirmed", and ships a trip with a flight silently missing. A native Strands multi-agent **Graph** (executor + verifier nodes, a conditional retry edge) verifies each flight against the backend and re-books the one that failed | ![MiRA](https://img.shields.io/badge/-MiRA-orange) |
| [**04 - Self-Improving AI Agents**](./04-self-improving-skills/) | An agent turns repeated reasoning into a tool it writes itself — using Strands' native meta-tooling (`editor`, `load_tool`, `shell`) — then reuses that tool for an exact answer every time, instead of re-reasoning (and miscounting) on every call. The honest trade: writing the tool costs *more* tokens up front; the win is reuse and correctness. Memento-Skills pattern | ![Memento](https://img.shields.io/badge/-Memento--Skills-green) |

---

## The Big Picture

Traditional AI agents are static: each invocation starts from zero. These demos implement techniques from recent research (Sep 2025 - Mar 2026) that enable agents to **improve between sessions** without model fine-tuning.

![Static agent vs self-evolving agent: memory and feedback loops make the difference](images/how-ai-agents-evolve-static-vs-self-improving-comparison.png)

The key insight across the demos: **agents can evolve at inference time** through structured memory, quality gates, and feedback loops — no retraining required. But "evolving" only helps if the agent stays accurate and efficient, so each demo ties back to the same question: *your AI assistant builds an agent that works in the demo — why does it fail in production, and how do you stop it from hallucinating and burning tokens?*

---

## Research Background

Each demo implements a specific, peer-reviewed result. These papers were verified on arXiv (title, authors, date, and the figures quoted below) — they are the actual basis for the demos, not background color:

| Demo | Paper (verified on arXiv) | Headline result (the paper's own) |
|------|---------------------------|-----------------------------------|
| 00 | [PALADIN: Self-Correcting Language Model Agents to Cure Tool-Failure Cases](https://arxiv.org/abs/2509.25238) — Sep 2025 | Trains recovery from injected tool failures; reports tool-failure recovery rate **32.8% → 89.7%** on ToolBench (the paper's own; the demo measures the *mechanism* — chaos injection + recovery — not this number) |
| 01 | [Governed Memory: A Production Architecture for Multi-Agent Workflows](https://arxiv.org/abs/2603.17787) — Taheri, Mar 2026 | Schema-governed shared memory layer for multi-agent workflows |
| 02 | [Zombie Agents: Persistent Control of Self-Evolving LLM Agents](https://arxiv.org/abs/2602.15654) — Yang et al., Feb 2026 (ICLR 2026 workshop) | Memory poisoning converts a one-time injection into persistent compromise |
| 03 | [A Subgoal-driven Framework for Improving Long-Horizon LLM Agents (MiRA)](https://arxiv.org/abs/2603.19685) — Wang et al., Mar 2026 | Gemma3-12B from **6.4% → 43.0%** on WebArena-Lite |
| 04 | [Memento-Skills: Let Agents Design Agents](https://arxiv.org/abs/2603.18743) — Zhou et al., Mar 2026; and [SAGE](https://arxiv.org/abs/2603.15255) — Peng et al., Mar 2026 | Memento-Skills: **+26.2%** (GAIA) and **+116.2%** (HLE) relative accuracy |

> Those figures are each paper's own benchmark results — **not** numbers these demos reproduce. What the demos reproduce is the *mechanism*, with their own real, measured output (shown in each demo's README). For the wider paper survey, see [research/PAPERS.md](./research/PAPERS.md) and [research/ANALYSIS.md](./research/ANALYSIS.md).

---

## Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager
- An `OPENAI_API_KEY` (default), **or** AWS credentials with Amazon Bedrock access

**Model Configuration:**
Each demo declares its model **inline at the top of the script**. By **default** the demos run
on **OpenAI `gpt-4o-mini`**, so they work locally with just an `OPENAI_API_KEY` and no AWS
setup. To run on **Amazon Bedrock** instead (open-weight `gpt-oss`, no OpenAI key — uses your
AWS credentials), comment the OpenAI block and uncomment the `BedrockModel` block at the top of
the script. See [Strands Model Providers](https://strandsagents.com/docs/user-guide/concepts/model-providers/).

---

## Quick Start

```bash
git clone https://github.com/elizabethfuentes12/how-agents-evolve-sample-for-aws.git
cd how-agents-evolve-sample-for-aws/01-memory-guardrails

uv venv && source .venv/bin/activate
uv pip install -r requirements.txt

# Local demo, OpenAI backend (the default in the file):
OPENAI_API_KEY=sk-... uv run test_memory_guardrails.py

# Prefer Amazon Bedrock with Anthropic Claude? Edit the model block at the top of
# test_memory_guardrails.py to use BedrockModel (no OpenAI key; uses your AWS credentials).
```

Each demo folder is self-contained with its own `requirements.txt`, `.env.example`, Python script, and Jupyter notebook.

---

## Technologies Used

| Technology | Purpose |
|------------|---------|
| [**Strands Agents**](https://strandsagents.com) | The agent harness: agent loop, tools, hooks, state, multi-agent orchestration |
| [**OpenAI**](https://platform.openai.com/) | Default model — `gpt-4o-mini`, so demos run locally with just an API key |
| [**Amazon Bedrock**](https://aws.amazon.com/bedrock/) | Alternative backend — open-weight `gpt-oss` (uncomment the BedrockModel block to use your AWS credentials) |
| [**Amazon Bedrock AgentCore**](https://aws.amazon.com/bedrock/agentcore/) | Production runtime + managed Memory for the same agents |
| [**OpenTelemetry**](https://opentelemetry.io/) | Distributed tracing (disabled by default in demos) |

---

## Frequently asked questions

**Why do AI agents work in a demo but fail in production?**
A demo is one clean session with a friendly prompt. Production adds persistent memory (which can hold a bad fact forever), untrusted input (web pages, documents the agent reads and trusts), long multi-step tasks (where it loses track and loops), and repeated work (which it re-pays for every call). These demos reproduce each of those four failures and fix them.

**Can you make an AI agent improve without retraining or fine-tuning?**
Yes. Every fix here works at inference time, with no change to model weights: validate what enters memory, persist and govern it, gate dangerous tool calls, and let the agent write and reuse verified tools. The improvement lives in the agent's memory and toolkit, not the model.

**How do you stop an AI agent from hallucinating?**
Govern its memory. A hallucinated fact only does lasting damage if it gets stored and re-read as trusted context. Demo 01 puts a deterministic `BeforeToolCallEvent` gate in front of every memory write, so invalid facts never get in.

**What is AI agent memory poisoning?**
When an attacker hides an instruction in content the agent reads (a web page, a document), the agent stores it as a trusted memory and acts on it in a later session. Demo 02 reproduces the attack and blocks it at the tool boundary — because per-session prompt filtering alone can't stop an instruction the agent has already stored as its own trusted memory.

**Do these patterns only work with Strands Agents or AWS?**
No. An agent loop, memory, hooks, structured output, and tool budgets are general agent concepts. The demos use [Strands Agents](https://strandsagents.com) and run on OpenAI by default (just an API key); Amazon Bedrock + AgentCore is the optional production path.

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
