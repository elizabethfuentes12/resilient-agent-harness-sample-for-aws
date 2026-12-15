# Stop AI Agent Hallucinations: Validate Before the Agent Writes to Memory

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands Agents](https://img.shields.io/badge/Strands_Agents-1.44.0-blue.png)](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991.png?logo=openai)](https://platform.openai.com/) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-FF9900.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)

> **Last updated:** 2026-06-23 · Defaults to **OpenAI `gpt-4o-mini`** (just an `OPENAI_API_KEY` to try; that's a cloud API call, not a local model). Strands is model-agnostic, so switch to **Amazon Bedrock**, Anthropic, or a local Ollama model by editing the model block at the top.

A **memory guardrail** is a deterministic check that runs *before* an AI agent acts and writes to memory: it validates the data against a schema and cancels the call if it doesn't fit, so the tool never runs on bad input and only clean facts are stored. Without one, an agent will happily act on an invalid value (an `ultra` cabin class that doesn't exist, fields nobody defined), wasting a real API call and saving a fact it then reloads as **context** every future session, compounding wrong answers and token cost.

In this demo the guardrail is a native [Strands Agents](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) `BeforeToolCallEvent` hook, and memory is the agent's native store: `agent.state` persisted by a `FileSessionManager`. The demo even **restarts the session** to show only validated facts survived. The same pattern, validate at the tool boundary before the write, carries over to other agent frameworks.

---

## What does this demo show?

A travel agent that books flights and remembers travelers looks flawless in a demo. Then the model acts on bad input (an "ultra" cabin class that doesn't exist), burns a real flight-search API call on a request that was never valid, saves it to memory, and re-reads that bad fact after a restart. The guardrail (a native `BeforeToolCallEvent` hook) validates the call **before** the tool runs.

The notebook tells it as a story with **two separate agents**, where the only difference is `hooks=[guardrail]`:

- **Without the guardrail:** the agent books the invalid "ultra" cabin, it saves to `agent.state`, **survives a `FileSessionManager` session restart**, and the agent re-reads it on recall (and bills you for it).
- **With the guardrail:** the gate cancels the invalid `book_flight` before it runs (no API call wasted, nothing bad saved), and the agent asks the traveler to correct it. After the restart, memory holds only the valid booking.

The before/after compares bookings recovered after the restart and the tokens each recall costs. The guardrail's *decision* is deterministic (pure-Python schema validation); whether the model emits bad data on any given run is not, which is exactly why the hook, not a prompt, is what you ship.

---

## How does the guardrail work?

The store doesn't make the mistake — the model does, at extraction. The guardrail stops a hallucinated fact from becoming a permanent memory by validating **before** the write happens.

![Memory guardrail flow: the model can hallucinate at extraction; a deterministic BeforeToolCallEvent hook validates each write against a schema and cancels invalid writes before they reach the store, so only validated facts persist](images/01-governed-memory-write-gate.png)

```python
# guardrail.py — the hook runs BEFORE the memory-write tool and cancels invalid writes.
class MemoryGuardrailHook(HookProvider):
    def register_hooks(self, registry):
        registry.add_callback(BeforeToolCallEvent, self._gate)

    def _gate(self, event):
        if event.tool_use["name"] not in self.write_tool_names:
            return                                   # only gate the booking/memory-write tool
        data = event.tool_use.get("input", {})       # the data the model wants to write
        valid, errors = validate_entry(data, self._current_schema())
        if not valid:
            event.cancel_tool = f"REJECTED: {'; '.join(errors)}"  # tool never runs
```

The schema is your agent's definition of reality: required fields, numeric types, dates as `YYYY-MM-DD`, options from an allowed set, unknown fields rejected, and price bounds. Register the hook once and it governs **every** memory-write tool — including tools you didn't write.

---

## Quick start (local, no AWS)

```bash
cd 01-memory-guardrails
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# OpenAI backend (default in the local file)
OPENAI_API_KEY=sk-... DUFFEL_API_KEY=duffel_test_... python test_memory_guardrails.py   # free sandbox token: app.duffel.com

# Or Amazon Bedrock with Claude (uses your AWS credentials, no OpenAI key) —
#   edit the model block at the top of test_memory_guardrails.py to use BedrockModel
```

Prefer notebooks? Open `test_memory_guardrails.ipynb` in JupyterLab or VS Code.

---

## What are the files?

| File | Purpose |
|------|---------|
| [`guardrail.py`](guardrail.py) | **Single source of truth** — schema, validator, and the `BeforeToolCallEvent` hook. Model-free (no OpenAI, no Bedrock, no boto3). |
| [`travel_tools.py`](travel_tools.py) | The agent's flight tool + real Duffel fare lookup used by the demo. |
| [`test_memory_guardrails.py`](test_memory_guardrails.py) | **Local demo** — the two agents (without vs with the guardrail), session restart, token comparison. |
| [`test_memory_guardrails.ipynb`](test_memory_guardrails.ipynb) | The demo as a runnable, explained notebook (the story, step by step). |

> **Production note:** the same `BeforeToolCallEvent` hook moves unchanged in front of a durable, managed store like [Amazon Bedrock AgentCore Memory](https://aws.amazon.com/bedrock/agentcore/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el), so only validated facts are ever persisted across sessions. That deployment path is a topic for a later post; this demo stays local and writes nothing to AWS.

---

## Research background

[Governed Memory: A Production Architecture for Multi-Agent Workflows](https://arxiv.org/abs/2603.17787) (Taheri, Mar 2026) reports **99.6% fact recall** and **74.8% overall accuracy** on the LoCoMo benchmark, with **zero cross-entity leakage** across 500 adversarial queries.

> Those figures are the paper's own benchmark results — **not** numbers this demo reproduces. The table above is the actual, deterministic output of this code.

---

## FAQ

**What is a memory guardrail?**
A deterministic check that runs before an AI agent writes to memory. It validates the data against a schema and rejects anything that doesn't fit, so hallucinated or invalid facts never get stored and reloaded as context.

**Why a hook instead of validation inside the tool?**
A `BeforeToolCallEvent` hook is decoupled and reusable: register it once and it governs every memory-write tool, including tools you didn't write. The tool body stays a plain writer.

**Can a schema catch every bad value?**
No. A schema stops type, option, unknown-field, and range errors. It cannot catch *plausible-but-wrong* values (a valid-looking price that's simply incorrect). The demo is explicit about this limit.

**Do I need OpenAI?**
No. Strands is model-agnostic: the demo defaults to OpenAI `gpt-4o-mini` because it needs only an API key to try, but the same code runs on Amazon Bedrock, Anthropic, or a local Ollama model by editing the model block. That's a cloud API call, not a model on your machine (unless you use Ollama).

---

## References

- [Strands Agents: Hooks](https://strandsagents.com/docs/user-guide/concepts/agents/hooks/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) · [Agent state](https://strandsagents.com/docs/user-guide/concepts/agents/state/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) · [Session management](https://strandsagents.com/docs/user-guide/concepts/agents/session-management/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)
- [Governed Memory (Taheri, Mar 2026, arXiv:2603.17787)](https://arxiv.org/abs/2603.17787)

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
