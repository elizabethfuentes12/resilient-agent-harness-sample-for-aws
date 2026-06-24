# Stop AI Agent Hallucinations: Validate Before the Agent Writes to Memory

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands Agents](https://img.shields.io/badge/Strands_Agents-hooks-blue.png)](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-Claude-FF9900.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![AgentCore](https://img.shields.io/badge/Bedrock_AgentCore-Runtime_+_Memory-232F3E.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/agentcore/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) [![DynamoDB](https://img.shields.io/badge/DynamoDB-rules-4053D6.png?logo=amazon-dynamodb)](https://aws.amazon.com/dynamodb/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)

A **memory guardrail** is a deterministic check that runs *before* an AI agent acts and writes to memory: it validates the data against a schema and cancels the call if it doesn't fit, so the tool never runs on bad input and only clean facts are stored. Without one, an agent will happily act on an invalid value — an `ultra` cabin class that doesn't exist, fields nobody defined — wasting a real API call and saving a fact it then reloads as **context** every future session, compounding wrong answers and token cost.

In this demo the guardrail is a native [Strands Agents](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) `BeforeToolCallEvent` hook, and memory is the agent's native store — `agent.state` persisted by a `FileSessionManager`. The demo even **restarts the session** to show only validated facts survived. The same *pattern* — validate at the tool boundary before the write — maps onto cross-session [Amazon Bedrock AgentCore Memory](https://aws.amazon.com/bedrock/agentcore/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) in production, and carries over to other agent frameworks.

> **Last updated:** June 2026 · Concept name: *Memory Guardrails*

> This sample works with Amazon Bedrock AgentCore. Code in this repository is provided "as is" and is not officially supported by Amazon.

---

## What does this demo show?

A travel agent that books flights and remembers travelers looks flawless in a demo. Then the model acts on bad input — an "ultra" cabin class that doesn't exist — burns a real flight-search API call on a request that was never valid, saves it to memory, and re-reads that bad fact after a restart. The guardrail (a native `BeforeToolCallEvent` hook) validates the call **before** the tool runs.

The notebook tells it as a story with **two separate agents** — the only difference is `hooks=[guardrail]`:

- **Without the guardrail:** the agent books the invalid "ultra" cabin, it saves to `agent.state`, **survives a `FileSessionManager` session restart**, and the agent re-reads it on recall (and bills you for it).
- **With the guardrail:** the gate cancels the invalid `book_flight` before it runs — **no API call wasted, nothing bad saved** — and the agent asks the traveler to correct it. After the restart, memory holds only the valid booking.

The before/after compares bookings recovered after the restart and the tokens each recall costs. The guardrail's *decision* is deterministic (pure-Python schema validation); whether the model emits bad data on any given run is not — that's exactly why the hook, not a prompt, is what you ship.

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
OPENAI_API_KEY=sk-... python test_memory_guardrails.py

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
| [`test_memory_guardrails.ipynb`](test_memory_guardrails.ipynb) | The local demo as a runnable, explained notebook (the story, step by step). |
| [`memory_guardrails_agent.py`](memory_guardrails_agent.py) | **Production** — AgentCore Runtime entrypoint. Claude on Bedrock, guardrail hook, writes only validated facts to AgentCore Memory. |
| [`rules_store.py`](rules_store.py) | DynamoDB-backed editable rules with TTL (Time To Live) cache and safe fallback. |
| [`agent_requirements.txt`](agent_requirements.txt) | Container dependencies — Bedrock only, **no OpenAI**. |

---

## How does it run in production (AgentCore Runtime)?

`memory_guardrails_agent.py` is a real [AgentCore Runtime](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) app — `BedrockAgentCoreApp` exposing `/invocations` and `/ping`. Each `InvokeAgentRuntime` call arrives as one `invoke(payload, context)`:

- **The prompt arrives per invocation** in `payload["prompt"]` — nothing is hardcoded, so scaling out more containers never re-ingests anything.
- **Memory is scoped by actor + session** (from the runtime context), so users on different containers never share state.
- **Only validated facts are written** to AgentCore Memory via `create_event`. An invalid write is cancelled at the hook and never persisted — so AgentCore's long-term strategies can only ever extract validated facts.
- **The model is Anthropic Claude on Bedrock.** The container authenticates with its execution role (SigV4) — there is no API key in the container.

### Editable rules without redeploying (DynamoDB)

The guardrail's editable values (allowed cabin classes, price range, fare tolerance) live in a DynamoDB table, not in code. Change a row and the next invocation picks it up — **no redeploy**.

| Concern | How it's handled |
|---|---|
| How the table reaches the container | Its **name** is a runtime environment variable (`GUARDRAIL_RULES_TABLE`) — config, not a secret. |
| How the container reads it | The runtime **execution role** (SigV4) — no credentials in the container. |
| Least privilege | `dynamodb:GetItem` is scoped to the **exact table ARN**, not `*`. |
| If DynamoDB is briefly unavailable | TTL cache serves the last known rules; with no cache it falls back to code defaults — the guardrail never fully disables. |

---

## Pricing (this demo provisions billable AWS resources)

The production path creates real, billable resources. Review current pricing before deploying, and tear resources down when finished:

- **Amazon Bedrock AgentCore** (Runtime + Memory) — [pricing](https://aws.amazon.com/bedrock/agentcore/pricing/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)
- **Amazon Bedrock models** (Claude inference) — [pricing](https://aws.amazon.com/bedrock/pricing/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)
- **Amazon DynamoDB** (rules table, on-demand) — [pricing](https://aws.amazon.com/dynamodb/pricing/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)

The local demo (`test_memory_guardrails.py`) costs nothing on AWS — it runs in memory (model inference is billed only if you point it at a hosted model).

---

## How do I clean up the architecture?

The production path creates several billable resources. Delete them all when you're done so nothing is left running. The deploy creates:

| Resource | What to delete |
|---|---|
| AgentCore Runtime + endpoint | `delete_agent_runtime` (and the ECR image repository it pushed to) |
| AgentCore Memory | `delete_memory` (control plane) |
| DynamoDB rules table | `delete_table` |
| IAM execution role | the runtime role + the CodeBuild role the toolkit created |

```bash
# Delete the runtime + ECR image (starter toolkit), then the memory, table, and roles.
aws bedrock-agentcore-control delete-memory --memory-id <MEMORY_ID> --region us-west-2
aws dynamodb delete-table --table-name MemoryGuardrailRules --region us-west-2
```

After cleanup, verify nothing remains: `aws bedrock-agentcore-control list-memories`, `aws dynamodb list-tables`, and check the AgentCore Runtime console. The local demo leaves nothing on AWS to clean up.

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
No. The local demo can use OpenAI or Bedrock; the production AgentCore runtime uses Anthropic Claude on Bedrock with no API key in the container.

**How do I change what's allowed without redeploying?**
Edit the rules row in the DynamoDB table. The container reads rules with a short TTL cache, so the next invocation after the cache expires uses the new rules.

---

## References

- [Amazon Bedrock AgentCore — How it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)
- [Get started with AgentCore Memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-get-started.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)
- [Strands Agents — deploy to Bedrock AgentCore](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)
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
