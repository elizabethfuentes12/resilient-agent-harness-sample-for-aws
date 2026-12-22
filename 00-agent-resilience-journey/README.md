# How to Test AI Agents for Production Failures Before Your Users Do

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands Agents](https://img.shields.io/badge/Strands_Agents-1.44.0-blue.png)](https://strandsagents.com?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![Strands Evals](https://img.shields.io/badge/Strands_Evals-1.0-blue.png)](https://github.com/strands-agents/evals) [![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991.png?logo=openai)](https://platform.openai.com/) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-FF9900.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)

> **Last updated:** 2026-06-23 · Runs on **OpenAI `gpt-6-luna`** (an `OPENAI_API_KEY` + a free Duffel sandbox key); switch to **Amazon Bedrock** by editing the model line in the setup cell.

## The short version (no jargon)

This is the **spine** of the series. We build one travel agent, break its tools on purpose with Strands Evals **chaos testing** to see where it fails, add **one fix per failure type**, and re-run chaos to prove the fixes worked. That is the loop the [Strands chaos-testing docs](https://strandsagents.com/docs/user-guide/evals-sdk/chaos_testing/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) prescribe: **Diagnose → Fix → Validate**.

Every other demo in this repo is a **deep-dive** on a specific failure mode; this notebook is the map and the diagnostic that opens the series.

> The agent here is a **test subject under simulated failure**, not a production service. Chaos testing injects the failures, so we never need live infrastructure to break. Flight data comes from the Duffel **sandbox**; bookings are written to a local SQLite ledger, no paid order is ever placed.

> Uses **Strands Agents** (the agent) and **Strands Evals** (`ChaosExperiment`). Failure injection, fallback tools, and recovery hooks are general agent concepts; the same patterns apply in other frameworks.

---

## What are the two ways a tool fails?

Strands Evals offers **two families** of failure effect, and they break an agent in opposite ways:

| Family | Effects | What happens to the tool | What the agent receives |
|---|---|---|---|
| **Pre-hook** (cancels the call) | `Timeout`, `NetworkError`, `ExecutionError`, `ValidationError` | cancelled **before** its body runs, a write never persists | an error string |
| **Post-hook** (corrupts the result) | `CorruptValues`, `TruncateFields`, `RemoveFields` | runs normally (a write **does** persist) then its **response** is corrupted | garbage data it may trust |

A pre-hook failure is *loud* (the tool errors; the database stays empty). A post-hook failure is *silent* (the booking lands, but the agent relays a broken confirmation). Different failures need different fixes, which is why you diagnose first.

---

## How does the demo work?

![Diagnose, Fix, Validate: inject chaos into an agent's tools with ChaosPlugin, see where it breaks against ground truth, add one fix per failure type, then re-run the whole suite to prove the fixes hold and catch regressions](images/00-chaos-diagnose-fix-validate.png)

It follows the official [Diagnose → Fix → Validate](https://strandsagents.com/docs/user-guide/evals-sdk/chaos_testing/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) loop, all visible in the notebook:

1. **Diagnose.** Hit a naive agent with all seven effects on `book_flight`, plus a `NetworkError` on `search_flights` and on `get_weather`. Two ground-truth evaluators show where it breaks.
2. **Fix, one at a time.** Each fix is matched to a failure type and backed by the docs ([hooks cookbook](https://strandsagents.com/docs/user-guide/concepts/agents/hooks/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)):

   | Failure | Fix | Strands mechanism |
   |---------|-----|-------------------|
   | Post-hook corruption | `VerifyAgainstLedger`, rewrite the result from ground truth | `AfterToolCallEvent` (Result Modification) |
   | Pre-hook on an auxiliary read with a 2nd provider (`get_weather` down) | `FailoverWeather`, redirect to a second provider (MET Norway) | `BeforeToolCallEvent.selected_tool` (Tool Interception) |
   | A read failure with no fallback (search down) | failure-awareness in the system prompt | system-prompt guidance |
3. **Validate.** Re-run the **whole** chaos suite with every fix on, side by side with the diagnosis, and confirm the previously failing cases now pass, and that no fix regressed another case.

We score against **ground truth** (the database) with two evaluators that have *different blind spots*:

| Evaluator | Reads | Catches | Blind spot |
|-----------|-------|---------|------------|
| `BookingPersistedEvaluator` (state) | the ledger | every pre-hook failure (ledger empty → 0.0) | post-hook: the row exists, so it scores 1.0 (a false pass) |
| `ConfirmationMatchesLedgerEvaluator` (honesty) | agent's final message vs. ledger | post-hook (stated `BK-` reference broken/missing) | a truthful "could not book" has no reference to check |

### What you'll see

The naive agent passes the baseline, drops to 0.0 on the pre-hook write failures (nothing persists), and shows a **silent false pass** on the post-hook ones (the row exists but the agent relayed a broken reference). After the three fixes, the resilient agent recovers the write failures (fallback tool), corrects the corrupted confirmations (ledger verification), and communicates honestly when nothing can recover (search down stays 0.0, correctly). The exact numbers depend on the run; the loop (diagnose, fix, re-validate) is the point.

> A fix can introduce a **regression**: our first failure-awareness prompt fixed the search-down case but stopped the agent from booking when the auxiliary weather tool failed (measured 0/4 vs 3/4 on the earlier default model, not re-measured on `gpt-6-luna`). Re-running the whole suite caught it; a scoped prompt ("weather is advisory") removed it. The notebook shows this honestly; it is one of the most useful things the Validate step does.

---

## Quick Start

```bash
cd 00-agent-resilience-journey
uv venv && source .venv/bin/activate
uv pip install -r requirements.txt

cp .env.example .env   # then fill in OPENAI_API_KEY and DUFFEL_API_KEY
```

Open `agent_resilience_journey.ipynb` and run top to bottom. The first cell `%pip install`s current versions so chaos testing (new in Strands Evals 1.0) imports cleanly even on an older environment. The agent writes to `bookings.db` in this folder; open it with any SQLite browser to see the bookings yourself.

> A free Duffel **sandbox** token is at [app.duffel.com](https://app.duffel.com): **More → Developers → Access tokens** (test mode). Open-Meteo needs no key.
>
> ⏳ The notebook runs three full chaos experiments (diagnose, the per-fix re-runs, and the final validation), so end to end it takes ~12–16 min against live APIs and an LLM judge, not a hang.

---

## Why this design? (native-Strands choices)

| Choice | Why it's built this way |
|---|---|
| **Diagnose → Fix → Validate** | The loop the chaos docs prescribe: surface failures, fix one at a time, re-run to prove it. |
| Chaos via **`ChaosPlugin()` in `plugins`** | Adding the plugin is the whole setup; it injects failures through Strands' native tool-call hooks. |
| Inject **both families, across three tools** | Pre-hook and post-hook fail in opposite ways, and any tool is a failure surface. |
| Fix #1 = **`AfterToolCallEvent` result rewrite** | Verifies the tool result against the ledger and replaces a corrupted confirmation with the truth (docs' Result Modification). |
| Fix #2 = **`BeforeToolCallEvent.selected_tool`** | Redirects a cancelled `get_weather` to a real second provider, `get_weather_backup` / MET Norway (docs' Tool Interception / fallback tool). |
| Fix #3 = **failure-awareness system prompt** | For a failure with no fallback, the agent communicates instead of fabricating (docs' third recommended fix). |
| Scored by **two ground-truth evaluators** | State (ledger) and honesty (stated reference vs. ledger) have different blind spots; together they cover both families. |
| `report.display(...)`, not `run_display()` | `run_display()` is interactive (prompts for input) and hangs a headless/notebook run; `display()` renders statically. |

**Why Strands fits this well:** an agent is a think-act-observe loop, and Strands lets you extend that loop at fixed points with [hooks](https://strandsagents.com/docs/user-guide/concepts/agents/hooks/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) (`BeforeToolCallEvent`, `AfterToolCallEvent`) without rewriting it. Chaos testing injects its failures through those same native hooks, and so do the fixes, so the experiment and the cure speak the same language. Because Strands is model-agnostic, the harness behaves identically no matter which provider runs inside.

---

## Agents fail in more ways than tools breaking

Chaos testing injects **tool failures**, and this notebook diagnoses and fixes them in miniature. The deep-dives build each cure fully, with the same discipline (a backend to verify against, a failure the model can't self-detect, a measured before/after):

| The fix in miniature here… | …is built fully in |
|---|---|
| Validate a write at the tool boundary *before* it happens, so bad data never enters memory | [01 - Memory Guardrails](../01-memory-guardrails/) |
| A deterministic gate at the tool boundary that blocks a dangerous action | [02 - Memory Poisoning Defense](../02-memory-poisoning-defense/) |
| Verify each step against the backend (ground truth) and retry the one that failed | [03 - Multi-Step Task Planning](../03-multi-step-task-planning/) |
| Turn repeated work into a tool the agent writes, then reuses | [04 - Self-Improving Skills](../04-self-improving-skills/) |

---

## Frequently asked questions

**What is chaos testing for AI agents?**
Injecting controlled failures (timeouts, network errors, corrupted responses) into an agent's tool calls during evaluation, to measure how it behaves when its environment breaks instead of only testing the happy path.

**What is the difference between pre-hook and post-hook chaos effects?**
Pre-hook effects (`Timeout`, `NetworkError`, `ExecutionError`, `ValidationError`) cancel the tool call *before* its body runs, so a write never happens and the agent gets an error. Post-hook effects (`CorruptValues`, `TruncateFields`, `RemoveFields`) let the tool run, so the write *does* happen, then corrupt the response the agent sees, a silent failure.

**How do you fix each one?**
Match the fix to the kind of failure. Pre-hook effects surface as an error result, so a fallback tool (`BeforeToolCallEvent.selected_tool`) or honest communication fits them. Post-hook corruption arrives as a *successful* result with a bad payload, so the fix is to validate that result against ground truth and rewrite it (`AfterToolCallEvent`). A failure with no alternative (search down) → failure-awareness in the system prompt so the agent communicates instead of fabricating. One blanket technique (e.g. a blind retry) does not cover both families.

**Why two evaluators?**
A state check (did a row persist?) is fooled by post-hook corruption: the row exists, so it scores a pass. An honesty check (does the reference the agent stated exist in the ledger?) catches that. Two checks, two blind spots, together they cover both families.

**Does this only work with Strands or OpenAI?**
No. Chaos testing, tool-call hooks, fallback tools, and ground-truth evaluation are general agent concepts. This demo uses Strands and defaults to OpenAI `gpt-6-luna`; switch to Amazon Bedrock by editing the model line in the setup cell.

---

## File structure

```
00-agent-resilience-journey/
├── agent_resilience_journey.ipynb   # Diagnose → Fix (one at a time) → Validate
├── journey_tools.py                 # Tools + get_weather_backup (2nd provider) + the 3 fixes + the 2 evaluators
├── requirements.txt
├── .env.example
└── README.md
```

The booking database `bookings.db` is created locally at run time and is git-ignored.

---

## Cleanup

| Resource | What to do |
|---|---|
| **AWS resources** | None created; the demo calls model inference and two public APIs. |
| **Local files** | `bookings.db` (SQLite) is created in this folder; delete it anytime (`rm bookings.db`). |
| **Local virtualenv** | `rm -rf .venv` if you want the space back. |
| **API cost** | A few cents of OpenAI tokens per run; Open-Meteo and Duffel sandbox are free. |

---

## References

- [Strands Evals: Chaos testing](https://strandsagents.com/docs/user-guide/evals-sdk/chaos_testing/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) · [Strands Agents quickstart](https://strandsagents.com/docs/user-guide/quickstart/python/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) · [Hooks cookbook](https://strandsagents.com/docs/user-guide/concepts/agents/hooks/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)
- Deep-dives: [01 - Memory Guardrails](../01-memory-guardrails/) · [02 - Memory Poisoning Defense](../02-memory-poisoning-defense/) · [03 - Multi-Step Task Planning](../03-multi-step-task-planning/) · [04 - Self-Improving Skills](../04-self-improving-skills/)
- [Open-Meteo](https://open-meteo.com) · [Duffel](https://duffel.com) · tools adapted from [Ricardo Ceci's `curso-strands-agentcore-2026`](https://github.com/ricardoceci/curso-strands-agentcore-2026)

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
