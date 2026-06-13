# Multi-Agent Evolution: Pay the Reasoning Cost Once, Run It Free Forever

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands Agents](https://img.shields.io/badge/Strands_Agents-harness-blue.png)](https://strandsagents.com) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-gpt--oss--120b-FF9900.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/) [![Amazon Bedrock AgentCore](https://img.shields.io/badge/Bedrock_AgentCore-production-232F3E.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/agentcore/)

**The vibecoding objection**: *"Why learn this if I ask my assistant, it builds the agent, and it works?"* Because the demo and production are different problems. Your assistant hands you an agent with a fixed toolset. It's flawless on the first task. Then production sends the **same shape of deterministic work a thousand times** — and a static agent re-derives the answer with chain-of-thought on every single call, paying the token tax over and over, one reasoning slip away from a confident wrong answer it can't verify.

**The solution**: an agent that notices the work is deterministic, **writes a small skill, unit-tests it, banks it, and reuses it.** It pays the thinking cost *once*, then runs the tool for ~zero tokens and exact, every time after. That is evolution that matters in production: not the model getting smarter, but the *architecture* turning a one-off guess into a verified, reusable tool.

> This demo uses Strands Agents on Amazon Bedrock (gpt-oss-120b) by default, with a one-flag switch to the OpenAI API. The pattern is a general agent concept and carries over to other agent frameworks.

---

## The honest version of the contrast

Earlier demos in this series taught a lesson the hard way: **a strong model self-corrects, so any contrast that depends on it *failing* evaporates.** gpt-oss-120b is strong enough to count vowels in a 70-word passage by hand — and in our runs, it does, correctly. We do **not** fake a failure.

So we measure what that correctness *costs*, and whether it can be *trusted*:

- **Model tokens** — read from `result.metrics.accumulated_usage` (the real Strands API), not estimated.
- **Verifiability** — a built-and-unit-tested skill returns the exact reference value and *proves* it; a hand count is only ever "probably right."

The tasks are exact counts (vowels, words, letters) over long passages, with the correct answer computed in Python as ground truth. Run the workload more than once and the gap compounds: the static agent re-pays in full; the evolving agent's marginal cost is ~0.

### Real numbers from a live `gpt-oss-120b` run

| metric | static agent | evolving agent |
|---|---:|---:|
| tasks solved exactly | 4/4 | 4/4 |
| **model tokens spent** | **5,862** | **1,427** |
| skills built (reusable) | 0 | 3 |
| skills reused (0-token calls) | 0 | 1 |
| **answers that are verified** | **0/4** | **4/4** |

Both get the right answers. The evolving agent spent **~76% fewer tokens** *and* every one of its answers is provably exact — because the 4th task (another vowel count) **reused** the skill built for the 1st, at zero model-token cost. gpt-oss is non-deterministic, so token totals vary per run; the loop, not luck, is the point.

---

## How it works: Read → Execute → Reflect → Write

```
task ── bare attempt? ──► already have a skill for this? ──yes──► run it (0 model tokens) ──► exact answer
                              │ no
                              ▼
                    author a skill (LLM)  ──►  UNIT-TEST it  ──fail──► retry once ──► skip if still failing
                              │ pass
                              ▼
                    add to library  ──►  run it on the real input  ──►  exact answer  ──►  reused next time
```

The agent starts with an empty skill library and a `run_skill` tool. Each new capability is **authored, then unit-tested on a tiny known case before it is trusted** — and only added to the library if it passes. Skills are executed in a restricted sandbox (no imports, no I/O). The library persists and grows across tasks, so a capability built once is reused for free.

---

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # defaults to Bedrock; no API key needed

# Bedrock gpt-oss-120b (default) — uses your AWS credentials, region us-west-2
AWS_REGION=us-west-2 python test_multi_agent_evolution.py

# Or switch to the OpenAI API with one flag
MODEL_BACKEND=openai OPENAI_API_KEY=sk-... python test_multi_agent_evolution.py
```

**What to expect** (qualitatively — exact numbers vary because gpt-oss is non-deterministic):
- The **static** phase answers each task by reasoning it out, spending model tokens on every task — including the repeated vowel count.
- The **evolving** phase builds a skill for each new capability, unit-tests it, and **reuses** the vowel-count skill on the last task for zero model tokens.
- A deterministic check at the end runs every built skill and confirms it returns the exact reference value.
- The evolving phase should spend noticeably fewer model tokens, and its answers are verified rather than "probably right."

---

## Research background

This demo merges two 2026 research patterns into one runnable story:

- **[Memento-Skills: Let Agents Design Agents](https://arxiv.org/abs/2603.18743)** (Zhou et al., Mar 2026) — the Read-Execute-Reflect-Write loop where an agent creates, tests, and reuses its own skills (+26.2% relative on GAIA, +116.2% on HLE). *This is the mechanism this demo keeps.*
- **[SAGE: Multi-Agent Self-Evolution for LLM Reasoning](https://arxiv.org/abs/2603.15255)** (Peng et al., Mar 2026) — the principle that agents improve at inference time through feedback loops, no fine-tuning (+8.9% LiveCodeBench, +10.7% OlympiadBench). *This demo makes that principle concrete and measurable.*

> Note on metrics: the percentages above are the papers' own benchmark results, not numbers this demo reproduces. The table in this README is from a single live run of this code and will vary per run.

### Recent advances (April–May 2026)
- **[Ctx2Skill](https://arxiv.org/abs/2604.27660)** — self-play loops for autonomous skill discovery.
- **[EvoMaster](https://arxiv.org/abs/2604.17406)** — progressive knowledge accumulation through iterative skill refinement.
- **[Claw-Eval-Live](https://arxiv.org/abs/2604.28139)** — live benchmark for evolving agent workflows.

---

## From this demo to production (Amazon Bedrock AgentCore)

This demo keeps the skill library in a Python list so you can read the whole mechanism in one file. In production, the same loop maps onto managed AWS components so the tools an agent *earns* persist and are governed, instead of being re-guessed each session:

| In this demo | In production (AgentCore) |
|---|---|
| Skill library = a Python list | A **tool/skill registry** — skills persist across sessions and are versioned |
| `_exec_skill` restricted sandbox | An **isolated runtime** (microVM per session) — generated code runs without touching the host |
| Unit test before adding a skill | A **gate / evaluation step** before a skill is promoted for reuse |
| Token meter on `accumulated_usage` | **Observability** — token and tool-call metrics exported to CloudWatch |

The thesis stays the same at every scale: **deterministic work belongs in code the agent writes, tests, and trusts — not in the model's head, re-derived and re-paid for on every call.** Token savings plus no hallucinated answers is what makes an evolving agent production-ready.
