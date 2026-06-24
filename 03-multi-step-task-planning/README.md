# Why AI Agents Fail at Multi-Step Tasks, and How to Catch the Silent Failure

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands Agents](https://img.shields.io/badge/Strands_Agents-1.44.0-blue.png)](https://strandsagents.com?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991.png?logo=openai)](https://platform.openai.com/) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-FF9900.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)

> **Last updated:** 2026-06-23 · Defaults to **OpenAI `gpt-4o-mini`** (just an `OPENAI_API_KEY` to try; that's a cloud API call, not a local model). Strands is model-agnostic, so switch to **Amazon Bedrock**, Anthropic, or a local Ollama model by editing the model block at the top.

## The short version (no jargon)

An agent books a trip of three flights, gets `"confirmed"` back on every one, and tells the traveler "all booked!", but one flight **silently never saved**. The tool *said* success; the booking isn't there. The agent can't tell the difference, so it ships a confidently-broken trip.

**Trusting a tool's "confirmed" without checking is one of the most common ways agents fail on multi-step work.** The fix isn't a better prompt, it's to **verify each step against the real backend**, and retry the one that failed.

This demo shows the failure, then fixes it with Strands' native multi-agent **Graph**: an executor books a flight, a verifier reads the backend and says PASS/FAIL, and a conditional edge retries only what didn't persist.

> This demo uses **Strands Agents** and its built-in `GraphBuilder`. Execute then verify against ground truth is a general agent concept, the pattern carries over to other frameworks.

---

## What does this demo show?

It books a round-the-world trip of three flights (JFK→CDG, CDG→HND, HND→JFK) **two ways**. The middle flight (`CDG-HND`) has a silent failure baked into the tool: its first `book_flight` attempt returns `"confirmed"` but does not save.

| Approach | How it works | What happens |
|----------|--------------|--------------|
| **BEFORE** | One agent books all three flights and trusts each `"confirmed"`. | It reports the trip booked, but only **2/3** flights actually saved. The Tokyo flight is silently missing. |
| **AFTER** | A native Strands **Graph**: an *executor* books one flight, a *verifier* reads the backend (PASS/FAIL), and a conditional edge retries on FAIL. | The verifier catches the silent failure and the graph re-books it. **3/3** flights actually saved. |

### What you'll see (real output from an OpenAI `gpt-4o-mini` run)

```
BEFORE — one agent, trusts every "confirmed"
  flights ACTUALLY saved in the backend: 2/3 -> ['JFK-CDG', 'HND-JFK']
  the agent said the trip was booked — but CDG-HND is missing.

AFTER — native Graph (executor + verifier + retry)
  JFK-CDG: nodes ran -> ['execute', 'verify']               saved = True
  CDG-HND: nodes ran -> ['execute', 'verify', 'execute', 'verify']  saved = True   # retried!
  HND-JFK: nodes ran -> ['execute', 'verify']               saved = True
  flights ACTUALLY saved in the backend: 3/3

                        before     after
flights actually saved     2/3       3/3
agent claimed complete     yes       yes
tokens                   3,126    10,732
```

> **Read this honestly.** Verification costs more tokens; that's the trade. Both runs *claim* "all booked", but only the verified Graph is actually right. You pay a little to stop confidently shipping a trip that's missing a flight. The exact token totals vary per run (the model is non-deterministic); the **structure** (verify against ground truth, retry the failure) is the point.

---

## Architecture

![Multi-step task planning: an executor agent books one flight, a verifier agent reads the backend and replies PASS or FAIL, and a conditional graph edge retries the flight that did not persist](images/03-decompose-execute-verify-loop.png)

---

## Why this design? (the native-Strands choices)

| Choice | Why it's built this way |
|---|---|
| **Native `GraphBuilder`** | Coordinating an executor and a verifier with a retry is multi-agent orchestration, what Strands' **Graph** is built for: nodes (agents) + edges (flow), including conditional and cyclic edges. We declare the nodes and edges; the SDK runs the flow. |
| A **conditional edge** `verify → execute` | The retry only fires when the verifier reads `FAIL` from the backend. `set_max_node_executions` bounds the loop; `reset_on_revisit` makes the executor start fresh on the retry. |
| The verifier has **only `list_booked_flights`** | It decides from **ground truth** (the real backend), not from the agent's say-so. That's what catches the silent failure a chatty "confirmed" hides. |
| Tokens come from **`result.accumulated_usage`** | The real Strands metrics, not estimates. |

**Why Strands fits this well:** coordinating an executor and a verifier with a retry is multi-agent orchestration, and [`GraphBuilder`](https://strandsagents.com/docs/user-guide/concepts/multi-agent/graph/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) is built for exactly that. You declare nodes (agents) and edges (flow), including the conditional and cyclic edges the retry loop needs, and the SDK runs the flow, bounds the cycle, and accounts for token usage. You never hand-roll a `while` loop or thread state by hand.

---

## How does the Graph work? (the code)

```python
from strands import Agent
from strands.multiagent import GraphBuilder

executor = Agent(name="executor", tools=[search_flights, book_flight])
verifier = Agent(name="verifier", tools=[list_booked_flights])   # reads ground truth, replies PASS/FAIL

def verification_failed(state):
    v = state.results.get("verify")
    return bool(v) and "FAIL" in str(v.result).upper()

builder = GraphBuilder()
builder.add_node(executor, "execute")
builder.add_node(verifier, "verify")
builder.add_edge("execute", "verify")
builder.add_edge("verify", "execute", condition=verification_failed)   # retry only on FAIL
builder.set_entry_point("execute")
builder.set_max_node_executions(6)     # bound the retry loop (required for a cycle)
builder.reset_on_revisit(True)         # executor starts fresh each retry
graph = builder.build()

result = graph(f"Book flight {route} and verify it actually saved.")
```

---

## Quick Start

```bash
cd 03-multi-step-task-planning
uv venv && source .venv/bin/activate
uv pip install -r requirements.txt

# Default: OpenAI gpt-4o-mini (just an API key to try; Strands runs any provider).
echo "OPENAI_API_KEY=sk-..." > .env
echo "DUFFEL_API_KEY=duffel_test_..." >> .env   # free sandbox token from app.duffel.com
uv run test_multi_step_task_planning.py
```

The notebook (`test_multi_step_task_planning.ipynb`) tells the same story step by step: it proves the silent failure on the tool directly, runs the naive agent (2/3), then builds the native Graph (executor + verifier + retry) and shows it recover to 3/3. Tools come from `travel_tools.py`; `T.reset_backend()` clears the booking backend between runs and `T.backend_has(route)` is the ground-truth check.

---

## Research background

[MiRA: A Subgoal-driven Framework for Improving Long-Horizon LLM Agents](https://arxiv.org/abs/2603.19685) (Wang et al., Mar 2026):

- **6.4% → 43.0%** on WebArena-Lite with Gemma3-12B
- Inference-time planning + verification for long-horizon tasks, no training

> Those figures are the paper's own results, **not** numbers this demo reproduces. What this demo produces is the **mechanism** (decompose, verify against ground truth, retry the failure) on a native Strands Graph, with real measured output (which varies per run).

---

## From this demo to production (Amazon Bedrock AgentCore)

| In this demo | In production (AgentCore) |
|---|---|
| Executor / verifier agents in a `GraphBuilder` graph | the same Graph, deployable as an **AgentCore** runtime |
| The booking backend is an in-memory dict in `travel_tools.py` | your real booking system / database of record |
| `result.accumulated_usage` printed to console | metrics exported via **OpenTelemetry** to your observability platform |

---

## Frequently asked questions

**Why isn't a tool's "confirmed" enough?**
Because a tool can return success while the write didn't actually persist (a flaky backend, a consistency lag). The agent has no way to tell a real success from a fake one, so it reports work as done that isn't. Verifying against the backend is the only reliable check.

**Why a Graph?**
Coordinating two agents (an executor that does the work and a verifier that checks it, with a retry when verification fails) is multi-agent orchestration, and that's exactly what Strands' native `GraphBuilder` is for. You declare the nodes (agents) and the edges (flow), including the conditional retry edge, and the SDK runs it: conditional branching, the bounded retry loop (`set_max_node_executions`), fresh state on each retry (`reset_on_revisit`), and usage accounting all come built in.

**Does verification always cost more tokens?**
Yes, up front; that's the honest trade. You pay extra to read the backend and retry, and in return you don't ship a trip that's silently missing a flight. The metric that matters is *correctness*, not raw token count.

**Does this only work with Strands or OpenAI?**
No. Decompose-execute-verify and ground-truth checks are general agent concepts. This demo uses Strands' Graph and defaults to OpenAI `gpt-4o-mini`; switch to Amazon Bedrock by editing the model block at the top.

---

## File structure

```
03-multi-step-task-planning/
├── travel_tools.py                      # The agent's tools + the booking backend (with the silent failure)
├── test_multi_step_task_planning.py     # Full demo as a script: naive agent vs native Graph
├── test_multi_step_task_planning.ipynb  # Same story, step by step (the agents are visible in the cells)
├── requirements.txt
├── .env.example
└── README.md
```

---

## Cleanup

| Resource | What to do |
|---|---|
| **AWS resources** | **None created.** The demo calls model inference (OpenAI or Bedrock) and the Duffel sandbox; no S3, no DynamoDB, no AgentCore runtimes. |
| **Local files** | None written. The booking backend lives in memory and disappears when the process exits. |
| **Local virtualenv** | `rm -rf .venv` if you want the disk space back. |
| **API cost** | A few cents of OpenAI tokens per run; the Duffel sandbox is free. Nothing keeps running after the script finishes. |

---

## References

- [MiRA: A Subgoal-driven Framework for Improving Long-Horizon LLM Agents](https://arxiv.org/abs/2603.19685), Wang et al., Mar 2026
- [Strands Agents: Multi-agent Graph](https://strandsagents.com/docs/user-guide/concepts/multi-agent/graph/) · [Structured output](https://strandsagents.com/docs/user-guide/concepts/agents/structured-output/)
- [Amazon Bedrock AgentCore](https://aws.amazon.com/bedrock/agentcore/) · [Duffel API](https://duffel.com)

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
