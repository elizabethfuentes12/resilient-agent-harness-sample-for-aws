# Self-Improving AI Agents: Turn Repeated Reasoning Into Tools the Agent Writes Itself

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands Agents](https://img.shields.io/badge/Strands_Agents-1.44.0-blue.png)](https://strandsagents.com?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991.png?logo=openai)](https://platform.openai.com/) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-FF9900.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)

> **Last updated:** 2026-06-23 · Defaults to **OpenAI `gpt-4o-mini`** (just an `OPENAI_API_KEY` to try; that's a cloud API call, not a local model). Strands is model-agnostic, so switch to **Amazon Bedrock**, Anthropic, or a local Ollama model by editing the model block at the top.

**A runnable demo of an AI agent that writes its own Python tools at runtime (using Strands' native meta-tooling: `editor`, `load_tool`, `shell`) so deterministic work is computed exactly by a tool the agent authored, instead of re-reasoned (and miscounted) on every call.**

## The short version (no jargon)

Production sends the same deterministic work a thousand times: total these fares, count the ones over budget. A **static** agent re-derives each answer by hand every time: it burns tokens, and on long sums it's one slip from a confident wrong total it can't verify. A **self-improving** agent does what a developer would: it **writes a small tool, loads it into itself, and reuses it**, so the work is done exactly, by code, from then on.

> This is a *single* agent improving its own toolkit (the Memento-Skills pattern), not a multi-agent system. It uses Strands' documented [meta-tooling](https://strandsagents.com/docs/examples/python/meta_tooling/): the agent gets `editor` + `load_tool` + `shell` and writes its own `@tool` file. The pattern carries over to other frameworks.

---

## What does this demo show?

It runs four fare-math tasks over real Duffel fares (a 4th task repeats the first capability) **two ways**, and measures real tokens plus whether each answer is *verified*.

| | Static agent | Self-improving agent |
|---|---|---|
| How it answers | Re-reasons every task by hand | Writes a tool once with meta-tooling, loads it, reuses it |
| Correctness | Misses the long sums; **0/4 verifiable** | Exact, and verifiable (a tool that runs is deterministic) |
| Tokens | Re-pays full reasoning every call | **Expensive to build** a tool up front; reuse is a plain tool call |

### What you'll see (real output from an OpenAI `gpt-4o-mini` run)

```
BEFORE — static agent (re-reasons every time)
  Task 1: total of all JFK-CDG fares          -> WRONG
  ...
  solved exactly: 2/4  |  model tokens: 814

AFTER — the agent writes its own tools (editor / load_tool / shell)
  --- the tool the agent wrote (tools/total_fares.py) ---
  @tool
  def total_fares(fares: list[float]) -> float:
      return round(sum(fares), 2)

  Task 1-3: built tools total_fares / count_over_400 / cheapest_two_total
  Task 4:   reused total_fares
  agent's tools now: ['total_fares', 'count_over_400', 'cheapest_two_total']
  solved exactly: 4/4  |  model tokens: ~129,000  |  tools built: 3  |  reused: 1
```

> **Read the tokens honestly.** *Building* tools with meta-tooling is **expensive up front** (the agent writes a file, loads it, sometimes debugs it) so the self-improving total is *much larger* than the static one for a single pass. The headline is **not** "fewer tokens." It's **"build once, then run it exactly and free forever":** the static agent re-pays its full reasoning cost on every repeat *and keeps missing the hard sums*, while the self-improving agent already banked the tool and just calls it. The win is **reuse + correctness**, not a cheaper first run.

---

## How does it work? (Strands native meta-tooling)

![Self-improving agent loop: when a repeated task arrives the agent reuses a tool it already wrote; when the capability is missing it uses editor to write a tools/<name>.py file, load_tool to hot-load it into its own toolkit, and shell to debug, then calls the tool for an exact deterministic result](images/04-write-test-reuse-skill-loop.png)

The evolving agent is given three native tools and a builder prompt:

- **`editor`**: write the tool's `.py` file.
- **`load_tool`**: hot-load that file into the agent so it becomes one of its own tools.
- **`shell`**: run/debug if a load fails.

```python
from strands import Agent
from strands_tools import editor, load_tool, shell

agent = Agent(tools=[editor, load_tool, shell], system_prompt=BUILDER_PROMPT)
# The agent writes ./tools/total_fares.py with an @tool function, loads it, then calls it.
agent("Add a tool named total_fares that sums a list of fares, then use it on [229.92, 360.67, 395.14].")
print(agent.tool_names)   # -> [..., 'total_fares']  — the agent extended its own toolkit
```

For each task: if the agent already has a tool for that capability, it just **calls it** (a plain tool call, no re-authoring); otherwise it writes + loads a new one. The tool it built for task 1 is reused on task 4.

---

## Why this design? (the native-Strands choices)

| Choice | Why it's built this way |
|---|---|
| **Native meta-tooling** (`editor` / `load_tool` / `shell`) | The agent authors and hot-loads its own tools, Strands' documented "self-building agent" pattern. No homemade skill dict, no host-side registration: the agent does the building. |
| The static agent uses **`structured_output_model=`** (`NumberAnswer`) | Correctness is a numeric compare against Python ground truth, not a regex scrape of free text. |
| Tokens come from **`result.metrics.accumulated_usage`** | The real Strands metrics, which is why we can be honest that building is expensive. |
| `BYPASS_TOOL_CONSENT=true` is set knowingly | `editor`/`shell`/`load_tool` write files and run code; in a notebook they'd otherwise block on a confirmation prompt. For untrusted code in production, run them in Strands' `Sandbox` / `PosixShellSandbox`. |

**Why Strands fits this well:** "an agent that writes its own tools" isn't a homemade trick here, it's the documented [meta-tooling](https://strandsagents.com/docs/examples/python/meta_tooling/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) capability. Strands ships `editor`, `load_tool`, and `shell` as native tools, so the agent authors a `@tool` function, hot-loads it into its own toolkit, and calls it, all inside one loop. Real token and correctness numbers come straight from `result.metrics`, which is how we can be honest that building costs more up front.

---

## Quick Start

```bash
cd 04-self-improving-skills
uv venv && source .venv/bin/activate
uv pip install -r requirements.txt

# Default: OpenAI gpt-4o-mini (just an API key to try; Strands runs any provider).
echo "OPENAI_API_KEY=sk-..." > .env
echo "DUFFEL_API_KEY=duffel_test_..." >> .env   # free sandbox token from app.duffel.com
uv run test_self_improving_skills.py
```

The notebook (`test_self_improving_skills.ipynb`) tells the same story step by step: the static agent re-reasoning, then the agent writing its own tool with `editor`/`load_tool` (it prints the `.py` it wrote), then the full build-and-reuse loop. The agents are visible in the cells; the agent-written tools land under `./tools/`.

---

## Research background

- **[Memento-Skills: Let Agents Design Agents](https://arxiv.org/abs/2603.18743)** (Zhou et al., Mar 2026): the write-test-reuse loop where an agent creates and reuses its own skills (+26.2% relative on GAIA, +116.2% on HLE). *This demo implements the mechanism with native meta-tooling.*
- **[SAGE: Multi-Agent Self-Evolution for LLM Reasoning](https://arxiv.org/abs/2603.15255)** (Peng et al., Mar 2026): agents improve at inference time through feedback loops, no fine-tuning.

> The percentages are the papers' own benchmark results, **not** numbers this demo reproduces. What this demo produces is the real, measured token + correctness contrast on your chosen model, which varies per run.

---

## From this demo to production (Amazon Bedrock AgentCore)

| In this demo | In production (AgentCore) |
|---|---|
| Agent writes tools to `./tools/` and `load_tool`s them | the tools an agent earns persist in a **tool/skill registry**, versioned across sessions |
| `editor`/`shell` run on the host (gated by `BYPASS_TOOL_CONSENT`) | generated code runs in an **isolated runtime** (microVM per session); Strands ships `Sandbox` / `PosixShellSandbox` |
| Token meter on `accumulated_usage` | **observability**: token and tool-call metrics exported to CloudWatch |

The thesis holds at every scale: **deterministic work belongs in a tool the agent writes once and reuses, not re-derived and re-paid for on every call.**

---

## Frequently asked questions

**Is this a multi-agent system?**
No, it's a single agent improving its own toolkit. It does not use `GraphBuilder`/`Swarm`. The "self-improvement" is the agent writing and hot-loading its own tools via meta-tooling.

**Does the self-improving agent use fewer tokens?**
Not on a single pass, *more*, because authoring a tool with `editor`/`load_tool`/`shell` is token-heavy. The win is on repetition and correctness: once a tool exists, every later call is a plain, exact tool call, while the static agent re-pays its full reasoning cost each time and keeps missing the hard sums.

**Why does the static agent get answers wrong?**
Summing six real fares with decimals is a genuine weakness for a small model; it approximates and can't tell it's wrong. That's deterministic work that belongs in code. The self-improving agent writes that code once and is then exact.

**Is it safe to run agent-written code?**
The agent writes and runs code, so this is gated by `BYPASS_TOOL_CONSENT` and best isolated. For untrusted code in production, run the tools inside Strands' `Sandbox` / `PosixShellSandbox` rather than on the host.

**Does this only work with Strands or OpenAI?**
No. Self-authored tools are a general agent concept. This demo uses Strands' native meta-tooling and defaults to OpenAI `gpt-4o-mini`; switch to Amazon Bedrock by editing the model block at the top.

---

## File structure

```
04-self-improving-skills/
├── travel_tools.py                   # Real Duffel fare lookup the tasks compute over
├── test_self_improving_skills.py     # Full demo as a script: static vs self-improving (meta-tooling)
├── test_self_improving_skills.ipynb  # Same story, step by step (the agent writes its own tools in the cells)
├── requirements.txt
├── .env.example
└── README.md
```

---

## Cleanup

| Resource | What to do |
|---|---|
| **AWS resources** | **None created.** The demo calls model inference (OpenAI or Bedrock) and the Duffel sandbox; no S3, DynamoDB, or AgentCore resources. |
| **Local files** | The agent writes tool files under `./tools/` during the run; the demo removes that folder when it finishes. Delete it anytime if any remain (`rm -rf tools`). |
| **Local virtualenv** | `rm -rf .venv` to reclaim disk. |
| **API cost** | A few cents to a bit more of OpenAI tokens per run (meta-tooling is token-heavy); the Duffel sandbox is free. Nothing keeps running after the script exits. |

---

## References

- [Strands Agents: Meta-tooling example](https://strandsagents.com/docs/examples/python/meta_tooling/) · [Custom tools](https://strandsagents.com/docs/user-guide/concepts/tools/custom-tools/)
- [Memento-Skills: Let Agents Design Agents](https://arxiv.org/abs/2603.18743), Zhou et al., Mar 2026
- [SAGE: Multi-Agent Self-Evolution for LLM Reasoning](https://arxiv.org/abs/2603.15255), Peng et al., Mar 2026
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
