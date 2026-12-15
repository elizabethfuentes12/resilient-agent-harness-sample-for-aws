# Self-Improving AI Agents: Turn Repeated Reasoning Into Tools the Agent Writes Itself

[![Python](https://img.shields.io/badge/Python-3.12+-green.png)](https://python.org) [![Strands Agents](https://img.shields.io/badge/Strands_Agents-1.69.0-blue.png)](https://strandsagents.com?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991.png?logo=openai)](https://platform.openai.com/) [![Amazon Bedrock AgentCore](https://img.shields.io/badge/AgentCore-Code_Interpreter-FF9900.png?logo=amazon-aws)](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-tool.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)

> **Last updated:** 2026-12-15 · Defaults to **OpenAI `gpt-4o-mini`** (a cloud API call, not a local model). Strands is model-agnostic, so switch to **Amazon Bedrock**, Anthropic, or a local Ollama model by editing the model block at the top. Agent-written code runs in **Amazon Bedrock AgentCore Code Interpreter**, so you also need AWS credentials.

**A runnable demo of an AI agent that writes its own small Python skills at runtime, unit-tests them, and reuses them, so deterministic work is computed exactly by code the agent authored instead of re-reasoned (and miscounted) on every call. The agent-written code never runs on your machine: it runs in an isolated AgentCore Code Interpreter session.**

## The short version (no jargon)

Production sends the same deterministic work a thousand times: total these fares, count the ones over budget. A **static** agent re-derives each answer by hand every time: it burns tokens, and on long sums it's one slip from a confident wrong total it can't verify. A **self-improving** agent does what a developer would: it **writes a small skill, tests it, and reuses it**, so the work is done exactly, by code, from then on.

> This is a *single* agent improving its own toolkit (the Memento-Skills pattern), not a multi-agent system. The agent returns each skill as a validated `Skill` object (native structured output), and every test and run of that code happens in a sandbox. The pattern carries over to other frameworks.

---

## What does this demo show?

It runs four fare-math tasks over real Duffel fares (a 4th task repeats the first capability) **two ways**, and measures real tokens plus whether each answer is *verified*.

| | Static agent | Self-improving agent |
|---|---|---|
| How it answers | Re-reasons every task by hand | Writes a skill once, unit-tests it in a sandbox, reuses it |
| Correctness | Can miss the long sums, and **0/4 are verifiable** (even a right answer is only "probably right") | Exact and verifiable when the skill passes its test; a skill that passed is deterministic |
| Tokens | Re-pays full reasoning every call | Pays once to author a skill; every run after that costs **zero model tokens** |

### What you'll see (shape of the output; numbers vary per run)

```
BEFORE — static agent (fixed toolset, re-reasons every fare math)
  Task 1: total of all JFK-CDG fares                   -> WRONG (expected ...)
  ...
  solved exactly: .../4  |  model tokens spent: ...  |  skills built: 0  |  reuses: 0

AFTER — evolving agent (writes + tests + reuses its own skills)
  Task 1: total of all JFK-CDG fares                   -> exact | built + unit-tested 'total_fares' (library now 1)
  ...
  Task 4: ...                                          -> exact | REUSED 'total_fares' (0 model tokens)
  solved exactly: .../4  |  model tokens spent: ...  |  skills built: ...  |  reuses: ...

  Deterministic check — each built skill returns the EXACT reference value:
    [+] total_fares        -> ...  (expected ...)
```

> **Read the tokens honestly.** Authoring and testing a skill costs tokens once. The win is **reuse + correctness**: the static agent re-pays its full reasoning cost on every repeat *and can keep missing the hard sums*, while the self-improving agent runs the skill it already banked for zero model tokens.

---

## How does it work? (write, test in a sandbox, reuse)

1. **Write:** the agent returns a `Skill` (`name`, `description`, `code`) with native `structured_output_model=`. The code reads `fares` and assigns `result`.
2. **Test:** `test_skill` runs the code on a tiny known case in [AgentCore Code Interpreter](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-tool.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) and banks it only if the answer matches.
3. **Reuse:** a later task with the same capability runs the banked skill in the sandbox. No model call, zero tokens.

```python
from bedrock_agentcore.tools import CodeInterpreter

SANDBOX = CodeInterpreter("us-west-2")
skill_code = "result = round(sum(fares), 2)"   # what the agent wrote
program = "fares = [229.92, 360.67, 395.14]\nresult = None\n" + skill_code + "\nprint(result)"
SANDBOX.start(session_timeout_seconds=3600)
try:
    response = SANDBOX.execute_code(program, clear_context=True)
    for event in response["stream"]:
        print(event["result"]["structuredContent"]["stdout"])   # the skill's exact answer
finally:
    SANDBOX.stop()
```

The skill built for task 1 is reused on task 4. Agent-written code never runs in your Python process or on your laptop's shell.

---

## Why this design? (the native-Strands choices)

| Choice | Why it's built this way |
|---|---|
| **Skills run in AgentCore Code Interpreter** | Model-written code is untrusted. A managed, isolated sandbox runs it, so the demo needs no host shell, no in-process `exec`, and no tool-consent bypass. Each run uses `clear_context=True`, so skills can't leak state into each other. |
| The skill creator uses **`structured_output_model=`** (`Skill`) | The model returns a validated `{name, description, code}` object, no JSON fence stripping. |
| The static agent uses **`structured_output_model=`** (`NumberAnswer`) | Correctness is a numeric compare against Python ground truth, not a regex scrape of free text. |
| Tokens come from **`result.metrics.accumulated_usage`** | The real Strands metrics, so the token contrast is measured, not estimated. |

**Why Strands fits this well:** structured output gives you a typed skill object in one call, and `result.metrics` gives you the real token cost of authoring it, which is how the demo can be honest about what building costs versus reusing.

---

## Quick Start

```bash
cd 04-self-improving-skills
uv venv -p 3.12 && source .venv/bin/activate
uv pip install -r requirements.txt

# Default: OpenAI gpt-4o-mini (just an API key to try; Strands runs any provider).
echo "OPENAI_API_KEY=sk-..." > .env
echo "DUFFEL_API_KEY=duffel_test_..." >> .env   # free sandbox token from app.duffel.com
echo "AWS_REGION=us-west-2" >> .env              # AgentCore Code Interpreter region
uv run test_self_improving_skills.py
```

You also need AWS credentials (for example `aws configure` or `AWS_PROFILE`) whose identity can start, invoke and stop AgentCore Code Interpreter sessions (`bedrock-agentcore:StartCodeInterpreterSession`, `InvokeCodeInterpreter`, `StopCodeInterpreterSession`) on the AWS-managed interpreter, resource `arn:aws:bedrock-agentcore:<region>:aws:code-interpreter/aws.codeinterpreter.v1`. The script starts the session before any model call, so missing access fails fast.

The notebook (`test_self_improving_skills.ipynb`) tells the same story step by step by calling the functions in `test_self_improving_skills.py`: the static agent re-reasoning, then the agent writing and testing one skill (it prints the code), then the full build-and-reuse loop.

---

## Research background

- **[Memento-Skills: Let Agents Design Agents](https://arxiv.org/abs/2603.18743)** (Zhou et al., Mar 2026): the write-test-reuse loop where an agent creates and reuses its own skills (+26.2% relative on GAIA, +116.2% on HLE). *This demo implements the mechanism with structured output and a sandboxed unit test.*
- **[SAGE: Multi-Agent Self-Evolution for LLM Reasoning](https://arxiv.org/abs/2603.15255)** (Peng et al., Mar 2026): agents improve at inference time through feedback loops, no fine-tuning.

> The percentages are the papers' own benchmark results, **not** numbers this demo reproduces. What this demo produces is the real, measured token + correctness contrast on your chosen model, which varies per run.

---

## From this demo to production (Amazon Bedrock AgentCore)

| In this demo | In production (AgentCore) |
|---|---|
| Skills live in an in-memory `SKILL_LIBRARY` | the skills an agent earns persist in a **tool/skill registry**, versioned across sessions |
| Each skill runs in an AgentCore Code Interpreter session | same sandbox, with a custom interpreter (VPC networking, session timeouts) when you need it |
| Token meter on `accumulated_usage` | **observability**: token and tool-call metrics exported to CloudWatch |

The thesis holds at every scale: **deterministic work belongs in a tool the agent writes once and reuses, not re-derived and re-paid for on every call.**

---

## Frequently asked questions

**Is this a multi-agent system?**
No, it's a single agent improving its own toolkit. It does not use `GraphBuilder`/`Swarm`. The "self-improvement" is the agent writing, testing and reusing its own skills.

**Does the self-improving agent use fewer tokens?**
Authoring a skill costs tokens once. After that, every run of the skill (including the task-4 reuse) costs zero model tokens, while the static agent re-pays its full reasoning cost each time and can keep missing the hard sums.

**Why does the static agent get answers wrong?**
Summing many real fares with decimals is a known weakness for a small model; when it slips, it can't tell it's wrong, and even a right answer is unverifiable. That's deterministic work that belongs in code. The self-improving agent writes that code once and, once the skill passes its test, gets the exact value from then on. The demo is non-deterministic: `gpt-4o-mini` may get some static answers right, and a generated skill may need its one retry.

**Is it safe to run agent-written code?**
The demo treats agent-written code as untrusted and never runs it on your machine. Every unit test and run goes to an isolated [AgentCore Code Interpreter](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-tool.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) session. Avoid restricted-builtins `exec` or a host shell for model-written code: neither is a sandbox.

**Does this only work with Strands or OpenAI?**
No. Self-authored skills are a general agent concept. This demo defaults to OpenAI `gpt-4o-mini`; switch to Amazon Bedrock by editing the model block at the top. The sandbox is AgentCore Code Interpreter in either case.

---

## File structure

```
04-self-improving-skills/
├── travel_tools.py                   # Real Duffel fare lookup the tasks compute over
├── test_self_improving_skills.py     # Full demo as a script: static vs self-improving (skills run in Code Interpreter)
├── test_self_improving_skills.ipynb  # Same story, step by step (calls the functions in the .py)
├── requirements.txt
├── .env.example
└── README.md
```

---

## Cleanup

| Resource | What to do |
|---|---|
| **AWS resources** | **No persistent resources.** The demo starts one AgentCore Code Interpreter session on the AWS-managed interpreter and stops it when Python exits (the notebook stops it in its last code cell). Sessions also end on their own after the 1-hour timeout set in `start_sandbox()`. |
| **Local files** | None written by the demo. |
| **Local virtualenv** | `rm -rf .venv` to reclaim disk. |
| **API cost** | A few cents of OpenAI tokens per run, plus AgentCore Code Interpreter usage for the short session (see [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)). The Duffel sandbox is free. |

---

## References

- [Amazon Bedrock AgentCore Code Interpreter](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-tool.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) · [Strands Agents structured output](https://strandsagents.com/docs/user-guide/sdk/agents/structured-output/)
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
