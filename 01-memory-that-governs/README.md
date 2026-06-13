# Governed Memory: Your Agent's Memory IS Its Context (and That's Why It Hallucinates)

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands Agents](https://img.shields.io/badge/Strands_Agents-harness-blue.png)](https://strandsagents.com) [![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-gpt--oss--120b-FF9900.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/) [![Amazon Bedrock AgentCore](https://img.shields.io/badge/Bedrock_AgentCore-Memory-232F3E.png?logo=amazon-aws)](https://aws.amazon.com/bedrock/agentcore/)

**The vibecoding objection**: *"Why learn this if I ask my assistant, it builds the agent with memory, and it works?"* Because whatever lands in memory comes back as **context** next session. Your assistant builds the agent that remembers — but let one invalid or hallucinated fact in (a loyalty tier that doesn't exist, fields nobody defined) and the agent re-reads it as truth every conversation after: more tokens you pay for, more answers you can't trust, compounding silently. **Context engineering doesn't start at the prompt — it starts at what you let into memory.**

**The solution**: a deterministic governance gate. Validate every write against a schema, reject what doesn't fit, store only clean facts — so memory (and therefore context) stays lean and trustworthy, on any model.

> This demo runs on Amazon Bedrock (gpt-oss-120b) by default, with a one-flag switch to the OpenAI API. The pattern is a general agent concept and carries over to other agent frameworks.

---

## What this demo shows (two ways, on purpose)

An earlier lesson from this series: a strong model often *self-corrects*, so a demo that depends on the model emitting bad data is non-deterministic — sometimes the gate never fires and the point is invisible. So this demo proves it twice:

**Part 1 — Deterministic proof.** The same four raw extracted records go into a raw store and a governed store. `validate_entry` is pure Python, so the contrast is identical on every run and on any model:

| metric | raw memory | governed memory |
|---|---:|---:|
| write attempts | 4 | 4 |
| records kept | 4 | 1 |
| rejected at the gate | 0 | 2 |

Raw keeps Bob's `diamond` tier (not a real tier), his invalid room type, two undefined fields (`membership_number`, `phone`), **and** a duplicate Alice row — every one re-enters context next session. Governed stores one clean Alice (the second Alice merges by `entity_id`) and rejects the rest **with explicit reasons**.

> **Honest caveat, in the code itself:** the absurd `$50` suite price passes *both* stores — it's a valid number, so a schema gate can't catch it. Schemas stop type/option/unknown-field errors, not bad semantics. We say so in the output rather than overclaiming.

**Part 2 — Live agent.** A real Strands agent processes the conversations through the same gate. gpt-oss is strong, so sometimes it self-corrects before the gate sees anything (lucky, not safe); other runs it passes unknown fields like `check_in_date` or `price_per_night` and **the gate rejects them deterministically**. Either way, the gate — not the model's mood — is what you ship.

---

## Run it

```bash
cd 01-memory-that-governs
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # defaults to Bedrock; no API key needed

# Bedrock gpt-oss-120b (default) — uses your AWS credentials, region us-west-2
AWS_REGION=us-west-2 python test_governed_memory.py

# Or switch to the OpenAI API with one flag
MODEL_BACKEND=openai OPENAI_API_KEY=sk-... python test_governed_memory.py
```

**What to expect** (Part 1 is identical every run; Part 2 varies because gpt-oss is non-deterministic):
- **Part 1** prints the table above every time — raw keeps 4, governed keeps 1 and rejects 2 with reasons.
- **Part 2** runs the live agent; you'll see either self-correction (0 rejected, with an honest note that this is luck) or the gate catching invalid writes. Both outcomes make the same point.

---

## How it works

![Governed memory flow: the LLM can hallucinate at extraction, a deterministic validation gate rejects invalid facts before they reach the store (local list in dev, Amazon Bedrock AgentCore Memory in production), keeping context lean and token-efficient](images/governed-memory-validation-gate-flow.png)

The store doesn't make the mistake — the LLM does, at extraction. The deterministic gate is what stops a hallucinated fact (a `diamond` tier that doesn't exist, invented fields) from becoming a permanent memory. The same gate works for a local Python list in dev and AgentCore Memory in production.

### Memory schema

```python
GUEST_SCHEMA = {
    "name":         {"type": "text",    "required": True},
    "email":        {"type": "text",    "required": True},
    "loyalty_tier": {"type": "options", "options": ["bronze","silver","gold","platinum"]},
    "room_type":    {"type": "options", "options": ["standard","deluxe","suite"]},
    "total_price":  {"type": "number"},
    "check_in":     {"type": "date"},
    ...
}
```

Every write is validated: required fields present, numbers numeric, dates `YYYY-MM-DD`, options from the allowed set, unknown fields rejected. Entries with the same `entity_id` (email) are **updated**, not duplicated.

---

## Research background

[Governed Memory: A Production Architecture for Multi-Agent Workflows](https://arxiv.org/abs/2603.17787) (Taheri, Mar 2026) reports **99.6%** fact recall with schema enforcement, an **83.1%** dedup rate with zero false positives, and zero cross-entity leakage across 3,800 queries on the LoCoMo benchmark.

> Those figures are the paper's own benchmark results — **not** numbers this demo reproduces. The table above is the actual, deterministic output of this code.

**Recent advances (April–May 2026):** [Evo-MedAgent](https://arxiv.org/abs/2604.14475) (three memory types for test-time learning), [SEARL](https://arxiv.org/abs/2604.07791) (structured experience memory), [MemEvoBench](https://arxiv.org/abs/2604.15774) (memory-safety benchmark, 36 adversarial risk types).

---

## From this demo to production (Amazon Bedrock AgentCore)

`test_governed_memory.py` keeps memory in a Python list so you can read the whole mechanism in one file. `test_governed_memory_agentcore.py` runs the **same** `validate_entry` gate in front of **Amazon Bedrock AgentCore Memory** — managed, persistent, cross-session long-term memory. The gap between them is exactly the vibecoding objection: your assistant gives you the in-memory demo that "works"; production needs the durable, governed store that survives restarts and is shared across agents.

| In this demo | In production (AgentCore) |
|---|---|
| `validate_entry` before a list append | the **same** gate before a durable write |
| Python list (dies on exit) | **AgentCore Memory** (persistent, cross-session) |
| dedup by `entity_id` in code | semantic / user-preference strategies with namespaces |

```bash
# Production counterpart (provisions AWS resources)
pip install bedrock-agentcore strands-agents
AWS_REGION=us-west-2 python test_governed_memory_agentcore.py
```

---

## File structure

```
01-memory-that-governs/
├── test_governed_memory.py            # LOCAL: deterministic proof + live agent
├── test_governed_memory_agentcore.py  # PRODUCTION: same gate, AgentCore Memory
├── model_config.py                    # Bedrock (default) / OpenAI provider switch
├── requirements.txt
├── .env.example
└── README.md
```

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
