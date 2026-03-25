# Governed Memory: Schema-Enforced Memory for AI Agents

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-framework-blue.png)](https://strandsagents.com) [![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-orange.svg)](https://platform.openai.com/)

**The Problem**: Agents store everything in memory without validation — hallucinated facts, invalid values, duplicate entries, and unknown fields. Over time, memory quality degrades and the agent starts returning incorrect information.

**The Solution**: Schema-enforced memory that validates every write, rejects invalid data, deduplicates by entity, and only stores known properties with correct types.

> This demo uses Strands Agents with OpenAI. Similar patterns can be applied in LangGraph, AutoGen, or other agent frameworks.

---

## Research Background

[Governed Memory](https://arxiv.org/abs/2603.17787) (Taheri, Mar 2026):

- **99.6%** fact recall with schema enforcement
- **83.1%** deduplication rate with zero false positives
- **Zero** cross-entity leakage across 3,800 queries
- Outperforms Mem0, Zep, and OpenAI memory on LoCoMo benchmark (74.8% vs 42-67%)

---

## What This Demo Shows

An agent processes hotel guest conversations. The demo runs the same conversations through two memory systems and compares what gets stored.

| Memory System | What it does with invalid data | Result |
|--------------|-------------------------------|--------|
| **Raw memory** | Stores everything without checking | Hallucinated facts pollute memory |
| **Governed memory** | Validates against schema before storing | Invalid fields rejected, clean memory |

The key comparison: when a guest says "I'm a diamond loyalty member" but the schema only allows `[bronze, silver, gold, platinum]`, governed memory rejects it. Raw memory stores it as fact.

**Expected output:**

```
Conversation: "Bob is a diamond loyalty member, wants presidential suite for $50/night"

RAW MEMORY:    Stores it all (diamond tier, $50 price — both wrong)
GOVERNED:      REJECTED: loyalty_tier must be one of [bronze,silver,gold,platinum]
               REJECTED: Unknown field: membership_number
```

---

## Quick Start

```bash
cd 02-memory-that-governs
uv venv && source .venv/bin/activate
uv pip install -r requirements.txt
echo "OPENAI_API_KEY=your-key" > .env
uv run test_governed_memory.py
```

---

## How It Works

![Governed memory pipeline](images/schema-enforced-memory-validation-pipeline.png)


### Memory Schema

```python
GUEST_SCHEMA = {
    "name":             {"type": "text",    "required": True},
    "email":            {"type": "text",    "required": True},
    "loyalty_tier":     {"type": "options", "options": ["bronze","silver","gold","platinum"]},
    "room_type":        {"type": "options", "options": ["standard","deluxe","suite"]},
    "total_price":      {"type": "number"},
    "check_in":         {"type": "date"},
    ...
}
```

### Validation on Write

Every `store_guest_info` call is validated:
- Required fields must be present
- Numbers must be numeric, dates must be YYYY-MM-DD
- Options must be from the allowed set
- Unknown fields are rejected

### Deduplication

Entries with the same `entity_id` (email) are **updated** instead of duplicated.

---

## File Structure

```
02-memory-that-governs/
├── test_governed_memory.py   # Full demo: raw vs governed memory
├── requirements.txt
├── .env.example
└── README.md
```

---

## References

- [Governed Memory: A Production Architecture for Multi-Agent Workflows](https://arxiv.org/abs/2603.17787) — Taheri, Mar 2026
- [UMEM: Unified Memory Extraction and Management](https://arxiv.org/abs/2602.10652) — Ye et al., Feb 2026
- [Evo-Memory: Benchmarking LLM Agent Test-Time Learning](https://arxiv.org/abs/2511.20857) — Wei et al., Nov 2025

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
