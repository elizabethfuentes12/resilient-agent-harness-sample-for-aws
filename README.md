# Resilient AI Agents: A Harness That Catches What the Model Can't

[![License](https://img.shields.io/badge/License-MIT--0-blue.svg?style=for-the-badge)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.10+-green.svg?style=for-the-badge&logo=python)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-1.44.0-blue.svg?style=for-the-badge)](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991.svg?style=for-the-badge&logo=openai)](https://platform.openai.com/) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-FF9900.svg?style=for-the-badge)](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)

> **Last updated:** 2026-06-23

**Your AI assistant builds an agent. It's flawless in the demo. Then it ships, and it hallucinates facts into its own memory, gets poisoned by a web page, silently drops a step in a multi-step task, or re-reasons the same answer a thousand times.** This repo is five runnable demos that reproduce each failure *and* fix it with the same idea: a good **agent loop**, the model wrapped in deterministic primitives (hooks, multi-agent graphs, self-written tools) that catch what the model alone can't. No fine-tuning. Built with [Strands Agents](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

> Strands is model-agnostic: its providers are interchangeable, so the same code runs on Amazon Bedrock (the default), Anthropic, OpenAI, or a local model via Ollama. These demos default to **OpenAI `gpt-4o-mini`** because it needs only an API key to try, though that's a cloud API call, not a model on your machine. The same patterns carry over to other agent frameworks.

---

## Why do AI agents fail in production?

**The demo and production are different problems.** An agent that works once, in a clean session, with a friendly prompt, meets four things in production it never saw in the demo: **memory it can't trust** (one hallucinated fact comes back as context forever), **untrusted input it does trust** (a poisoned web page rewrites its own memory), **multi-step tasks where a step silently fails** (a tool says "done" but nothing actually saved), and **repeated work it re-pays for** (it re-reasons the same deterministic answer every call). Each demo here reproduces one of these failures with real, measured output, then shows the deterministic fix.

---

## Projects

| Project | Description | Paper |
|---------|-------------|-------|
| [**00 - Agent Resilience Journey**](./00-agent-resilience-journey/) | **Start here.** The spine of the series, built as the **Diagnose, Fix, Validate** loop from the Strands chaos docs. It breaks a travel agent's tools with all seven chaos effects (pre-hook cancels the call; post-hook corrupts the response) across three tools, adds one fix per failure type (an `AfterToolCallEvent` result-rewrite for corruption, a `BeforeToolCallEvent` fallback tool for cancelled writes, failure-awareness prompting where nothing can recover), and re-runs the whole suite to prove the fixes worked and catch any regression. Diagnoses the failures the deep-dives below fix in depth. | ![Chaos Testing](https://img.shields.io/badge/-Chaos_Testing-orange) ![Strands Evals](https://img.shields.io/badge/-Strands_Evals_1.0-blue) |
| [**01 - Memory Guardrails**](./01-memory-guardrails/) | Stop AI agent hallucinations: a native Strands `BeforeToolCallEvent` hook validates every memory write *before* it happens, so a hallucinated fact never reaches memory and recalls stay correct and token-lean. Memory is native `agent.state` persisted by a `FileSessionManager`, so the demo proves it across a real session restart. | ![Memory Guardrails](https://img.shields.io/badge/-Memory_Guardrails-blue) |
| [**02 - Memory Poisoning Defense**](./02-memory-poisoning-defense/) | A poisoned note in the agent's own memory survives a restart and triggers data exfiltration, until a deterministic `BeforeToolCallEvent` gate blocks the dangerous action at the tool boundary. Memory in native `agent.state` plus `FileSessionManager`, so the cross-session attack is real, not faked. | ![Memory Poisoning](https://img.shields.io/badge/-Memory_Poisoning-critical) |
| [**03 - Multi-Step Task Planning**](./03-multi-step-task-planning/) | An agent books a multi-flight trip, trusts each tool's "confirmed", and ships a trip with a flight silently missing. A native Strands multi-agent **Graph** (executor and verifier nodes, a conditional retry edge) verifies each flight against the backend and re-books the one that failed. | ![MiRA](https://img.shields.io/badge/-MiRA-orange) |
| [**04 - Self-Improving AI Agents**](./04-self-improving-skills/) | An agent turns repeated reasoning into a skill it writes itself: it writes a small Python skill, unit-tests it in an isolated **Amazon Bedrock AgentCore Code Interpreter** session (never on your machine), then reuses it for an exact answer instead of re-reasoning (and possibly miscounting) on every call. The honest trade: writing the skill costs *more* tokens up front; the win is reuse and verifiable correctness. Needs AWS credentials. Memento-Skills pattern. | ![Memento](https://img.shields.io/badge/-Memento--Skills-green) |

---

## The Big Picture

Traditional AI agents are static: each invocation starts from zero. These demos implement techniques from recent research (Sep 2025 to Mar 2026) that make agents more resilient without touching model weights, by hardening the loop around the model.

![Static agent versus a resilient agent: deterministic primitives in the loop (validation gates, ground-truth checks, self-written tools) catch what the model alone can't](images/how-ai-agents-evolve-static-vs-self-improving-comparison.png)

The key insight across the demos: **the durable gain lives in the harness, not the model.** Structured memory, deterministic gates, ground-truth checks, and self-written tools all run the same no matter which model is inside. Each demo ties back to the same question: *your AI assistant builds an agent that works in the demo, so why does it fail in production, and how do you stop it from hallucinating and burning tokens?*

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

> Those figures are each paper's own benchmark results, **not** numbers these demos reproduce. What the demos reproduce is the *mechanism*, with their own real, measured output (shown in each demo's README).

---

## Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager
- An `OPENAI_API_KEY` (default), **or** AWS credentials with Amazon Bedrock access
- A free [Duffel](https://app.duffel.com) sandbox token (`DUFFEL_API_KEY`) for the travel demos
- Demo 04 also needs AWS credentials for Amazon Bedrock AgentCore Code Interpreter, and Python 3.12+ (see its README)

**Model Configuration:**
Each demo declares its model **inline at the top of the script**. Strands is model-agnostic, so
the providers are interchangeable: by **default** the demos use **OpenAI `gpt-4o-mini`** because
it needs only an `OPENAI_API_KEY` to try (that's a cloud API call, not a model on your machine).
To run on **Amazon Bedrock** instead (the Strands default provider, uses your AWS credentials),
comment the OpenAI block and uncomment the `BedrockModel` block at the top of the script. See
[Strands Model Providers](https://strandsagents.com/docs/user-guide/concepts/model-providers/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

---

## Quick Start

```bash
git clone https://github.com/elizabethfuentes12/resilient-agent-harness-sample-for-aws.git
cd resilient-agent-harness-sample-for-aws/01-memory-guardrails

uv venv && source .venv/bin/activate
uv pip install -r requirements.txt

# Default: OpenAI gpt-4o-mini (just an API key to try):
OPENAI_API_KEY=sk-... uv run test_memory_guardrails.py

# Prefer Amazon Bedrock? Edit the model block at the top of
# test_memory_guardrails.py to use BedrockModel (no OpenAI key; uses your AWS credentials).
```

Each demo folder is self-contained with its own `requirements.txt`, `.env.example`, and Jupyter notebook; demos 01 to 04 also ship a Python script. Demos 01 to 03 also need `DUFFEL_API_KEY`; demo 04 also needs AWS credentials.

---

## Technologies Used

| Technology | Purpose |
|------------|---------|
| [**Strands Agents**](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) | The agent harness: agent loop, tools, hooks, state, multi-agent orchestration |
| [**OpenAI**](https://platform.openai.com/) | Default model `gpt-4o-mini`, so the demos need only an API key to try |
| [**Amazon Bedrock**](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) | The Strands default provider; uncomment the `BedrockModel` block to use your AWS credentials |
| [**Duffel**](https://duffel.com) | Real sandbox flight fares the travel-agent demos search and book against |
| [**OpenTelemetry**](https://opentelemetry.io/) | Distributed tracing (disabled by default in the demos) |

---

## Frequently asked questions

**Why do AI agents work in a demo but fail in production?**
A demo is one clean session with a friendly prompt. Production adds persistent memory (which can hold a bad fact forever), untrusted input (web pages, documents the agent reads and trusts), long multi-step tasks (where a step can silently fail), and repeated work (which it re-pays for every call). These demos reproduce each of those four failures and fix them.

**Can you make an AI agent more resilient without retraining or fine-tuning?**
Yes. Every fix here works at inference time, with no change to model weights: validate what enters memory, persist and govern it, gate dangerous tool calls, verify each step against ground truth, and let the agent write and reuse verified tools. The improvement lives in the harness around the model, not in the model.

**How do you stop an AI agent from hallucinating?**
Govern its memory. A hallucinated fact only does lasting damage if it gets stored and re-read as trusted context. Demo 01 puts a deterministic `BeforeToolCallEvent` gate in front of every memory write, so invalid facts never get in.

**What is AI agent memory poisoning?**
When an attacker hides an instruction in content the agent reads (a web page, a document), the agent stores it as a trusted memory and acts on it in a later session. Demo 02 reproduces the attack and blocks it at the tool boundary, because per-session prompt filtering alone can't stop an instruction the agent has already stored as its own trusted memory.

**Do these patterns only work with Strands Agents or AWS?**
No. An agent loop, memory, hooks, structured output, and multi-agent orchestration are general agent concepts. The demos use [Strands Agents](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) because these pieces are built in, and Strands is model-agnostic, so they run on OpenAI by default or on Amazon Bedrock, Anthropic, or a local Ollama model with no change to the agent code.

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
