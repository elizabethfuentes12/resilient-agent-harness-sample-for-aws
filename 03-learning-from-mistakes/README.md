# Mistake Notebook Learning: Agents That Learn From Their Errors

[![Python](https://img.shields.io/badge/Python-3.10+-green.svg)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-framework-blue.svg)](https://strandsagents.com) [![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-orange.svg)](https://platform.openai.com/)

**The Problem**: AI agents repeat the same mistakes across tasks — they generate incorrect SQL, misuse JOINs, forget HAVING clauses, and miscalculate dates. Each session starts from zero with no memory of past failures.

**The Solution**: The Mistake Notebook pattern extracts structured guidance from batch-clustered failures and retrieves it at inference time. No fine-tuning required — the LLM stays frozen while an external memory of lessons improves performance.

> This demo uses Strands Agents with OpenAI. Similar patterns can be applied in LangGraph, AutoGen, or other agent frameworks.

---

## Research Background

[Mistake Notebook Learning](https://arxiv.org/abs/2512.11485) (Su et al., Dec 2025) demonstrates that batch-level failure analysis with structured guidance extraction can dramatically improve agent performance:

- **+40pp** accuracy improvement on KaggleDBQA (SQL generation)
- **+3pp** on AIME 2024/2025 (mathematical reasoning)
- No model fine-tuning — all improvement via external memory augmentation
- Single-epoch learning prevents overfitting (multi-epoch degrades test performance)

The key insight: **batch-level abstraction** captures generalizable patterns while preventing overfitting to individual errors.

---

## What This Demo Shows

A SQL generation agent answers questions about a hotel booking database:

```
PHASE 1: Baseline (no memory)
  [q04] How many nights did each guest stay?
       [x] FAIL — Row count mismatch

PHASE 2: Learning
  Clustering failures...
  Extracting guidance for: Date arithmetic in SQLite
  Extracting guidance for: LEFT JOIN for missing records
  Mistake notebook now has 3 entries

PHASE 3: With Memory
  [q04] How many nights did each guest stay?
       Retrieved 1 lesson: ['Date arithmetic in SQLite']
       [+] PASS
```

---

## Architecture

![Mistake notebook: baseline failures to clustered guidance to improved agent](images/mistake-notebook-architecture.svg)


```
                    PHASE 1: Baseline
                    ┌─────────────┐
  Question ───────> │  SQL Agent   │ ──> Execute ──> Evaluate
                    │ (no memory)  │         │
                    └─────────────┘         │
                                     failures collected
                                            │
                    PHASE 2: Learning        ▼
                    ┌─────────────┐   ┌──────────────┐
                    │ Tuner Agent │──>│ Cluster by   │
                    │ (analyzer)  │   │ subject      │
                    └─────────────┘   └──────┬───────┘
                                             │
                                    ┌────────▼────────┐
                                    │ Extract 5-part  │
                                    │ guidance per    │
                                    │ cluster         │
                                    └────────┬────────┘
                                             │
                                    ┌────────▼────────┐
                                    │ JSONL + embed   │
                                    │ (Mistake        │
                                    │  Notebook)      │
                                    └────────┬────────┘
                                             │
                    PHASE 3: With Memory     │
                    ┌─────────────┐   ┌──────▼───────┐
  Question ───────> │  SQL Agent   │<──│ Retrieve     │
                    │ + lessons    │   │ top-k via    │
                    │  in context  │   │ cosine sim   │
                    └─────────────┘   └──────────────┘
```

### Five-Component Guidance Structure

Each mistake notebook entry contains:

| Component | Purpose |
|-----------|---------|
| **Corrected Examples** | Incorrect SQL + corrected version |
| **Correct Approach** | Step-by-step methodology |
| **Mistake Summary** | Root cause analysis |
| **Generalizable Strategy** | Reusable patterns |
| **Anti-Patterns** | What NOT to do |

---

## Quick Start

### Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager
- OpenAI API key

### Setup

```bash
cd 03-learning-from-mistakes

# Create virtual environment
uv venv
source .venv/bin/activate

# Install dependencies
uv pip install -r requirements.txt

# Configure API key
echo "OPENAI_API_KEY=your-key-here" > .env
```

### Run

```bash
uv run test_mistake_notebook.py
```

---

## How It Works

### Phase 1: Baseline Evaluation

The agent answers 8 SQL questions without any memory. Common failure patterns include:

- Using `WHERE` instead of `HAVING` for aggregate filters
- Missing `LEFT JOIN` when finding absent records
- Incorrect date arithmetic (SQLite uses `julianday()`)
- Forgetting `COALESCE` for NULL handling

### Phase 2: Learning from Mistakes

Failed questions are processed through the MNL pipeline:

1. **Cluster by subject** — Group similar failures (e.g., all date-related errors)
2. **Extract guidance** — For each cluster, generate five-component structured notes
3. **Store with embeddings** — Save to JSONL with `all-MiniLM-L6-v2` embeddings

### Phase 3: Evaluation with Memory

For each new question:

1. **Retrieve** relevant lessons via cosine similarity (threshold: 0.3, top-k: 3)
2. **Inject** lessons into the agent's system prompt
3. **Execute** — the agent now has context about past mistakes
4. **Compare** accuracy before vs. after

---

## Technologies

| Technology | Role |
|-----------|------|
| [Strands Agents](https://strandsagents.com) | Agent framework with @tool decorators |
| [OpenAI GPT-4o-mini](https://platform.openai.com/) | LLM for SQL generation and analysis |
| [sentence-transformers](https://www.sbert.net/) | Embedding model for semantic retrieval |
| SQLite | In-memory database for evaluation |

---

## File Structure

```
03-learning-from-mistakes/
├── test_mistake_notebook.py   # Main demo script (before/after comparison)
├── mistake_notebook.py        # MNL core library (JSONL store + retrieval)
├── tools.py                   # Strands @tool definitions (execute_sql, get_schema)
├── data/
│   └── dataset.py             # Hotel DB schema + 12 evaluation questions
├── requirements.txt
├── images/
└── README.md
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `OPENAI_API_KEY not set` | Create a `.env` file with your key |
| Low improvement | Run multiple MNL iterations (the paper shows single-epoch is optimal for generalization) |
| `sentence-transformers` slow first run | The embedding model downloads on first use (~90MB) |

---

## References

- [Mistake Notebook Learning: Batch-Clustered Failures for Training-Free Agent Adaptation](https://arxiv.org/abs/2512.11485) — Su et al., Dec 2025
- [Advances and Challenges in Foundation Agents](https://arxiv.org/abs/2504.01990) — Liu et al., Apr 2025 (comprehensive survey)
- [SAMULE: Self-Learning Agents with Multi-level Reflection](https://arxiv.org/abs/2509.20562) — Ge et al., Sep 2025 (related: multi-level reflection)

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
