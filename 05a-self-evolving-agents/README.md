# Self-Evolving Agents: Four Agents That Improve Together

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-framework-blue.png)](https://strandsagents.com) [![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-orange.svg)](https://platform.openai.com/)

**The Problem**: AI agents don't improve between sessions. Each invocation starts from zero — the agent never learns from past successes or failures, and its training data is static.

**The Solution**: Four co-evolving agents (Challenger, Planner, Solver, Critic) that generate their own training data, evaluate quality, and grow a dataset of increasingly difficult problems — all without model fine-tuning.

> This demo uses Strands Agents with OpenAI. Similar patterns can be applied in LangGraph, Microsoft Agent Framework (MAF), or other agent frameworks.

---

## Research Background

[SAGE: Multi-Agent Self-Evolution for LLM Reasoning](https://arxiv.org/abs/2603.15255) (Peng et al., Mar 2026) introduces a four-agent co-evolution framework:

- **+8.9%** on LiveCodeBench (code generation)
- **+10.7%** on OlympiadBench (math)
- **+4.2%** average OOD improvement
- Uses only seed data — no human-labeled training data needed

The key insight: **four specialized roles** (Challenger, Planner, Solver, Critic) can co-evolve when each agent's output feeds into the others' improvement.

---

## Recent Advances (April-May 2026)

Since SAGE and Live-Evo, newer research has expanded self-evolution techniques:

- **[AEL: Agent Evolving Learning](https://arxiv.org/abs/2604.21725)** (April 2026): Thompson Sampling + LLM-driven reflection for test-time learning without retraining
- **[EvoMaster](https://arxiv.org/abs/2604.17406)** (April 2026): Iterative hypothesis refinement achieving SOTA on 4 benchmarks with progressive knowledge accumulation
- **[Ctx2Skill](https://arxiv.org/abs/2604.27660)** (April 2026): Self-play with Challenger-Reasoner loops for autonomous skill discovery
- **[MemEvoBench](https://arxiv.org/abs/2604.15774)** (April 2026): First standardized benchmark for long-horizon memory safety across 36 adversarial scenarios

These advances complement SAGE's co-evolution pattern with additional learning mechanisms and evaluation frameworks.

---

## What This Demo Shows

The demo runs 6 iterations of the SAGE loop. Each iteration, the Challenger creates a new math problem, the Critic evaluates its quality, the Planner breaks it into steps, and the Solver attempts an answer. Problems that pass quality gates are added to a growing dataset.

| What happens | What to watch for |
|-------------|-------------------|
| Dataset starts at 5 seed problems | Size grows each iteration (5 → 6 → 7...) |
| Challenger generates harder variants | New problems based on random seeds |
| Critic rejects low-quality problems | Score < 0.6 = skipped |
| Solver follows the plan | Verified answer matches expected |

**Expected output:**

```
ITERATION 1/6
  Dataset size: 5
  [Challenger] Generating new problem from seed...
       New: A bookstore has a 15% discount on orders over $50...
  [Critic] Evaluating question quality...
       Score: 0.85 — Clear, well-defined, appropriate difficulty
  [Planner] Creating solution plan...
       Plan: 3 steps — Calculate subtotal, apply discount, add tax
  [Critic] Evaluating plan quality...
       Score: 0.90 — Complete and mathematically sound
  [Solver] Solving with plan...
  [Verify] [+] Answer: 46.75 (expected: 46.75)

ITERATION 2/6
  Dataset size: 6  <-- dataset grew!
```

---

## Architecture

![SAGE loop: 4 co-evolving agents with quality gates](images/sage-multi-agent-self-evolution-architecture.png)

### The Four Agents

| Agent | Role | Quality Gate |
|-------|------|-------------|
| **Challenger** | Generates new problems from seeds | Critic score >= 0.6 |
| **Critic** | Evaluates question and plan quality (0-1) | — |
| **Planner** | Decomposes problem into steps | Critic score >= 0.3 |
| **Solver** | Follows plan to produce answer | Verified against expected |

---

## Quick Start

### Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager
- OpenAI API key

### Setup

```bash
cd 01-self-evolving-agents

uv venv
source .venv/bin/activate
uv pip install -r requirements.txt

echo "OPENAI_API_KEY=your-key-here" > .env
```

### Run

```bash
uv run test_self_evolving.py
```

---

## How It Works

### The SAGE Loop (per iteration)

1. **Challenge**: Sample a problem from the growing dataset. Challenger creates a new, harder variant.
2. **Critique question**: Critic scores quality (0-1). Below 0.6 = rejected.
3. **Plan**: Planner breaks the problem into steps.
4. **Critique plan**: Critic scores the plan. Below 0.3 = solver works without it.
5. **Solve**: Solver follows the plan (or works alone) to produce a numeric answer.
6. **Verify**: Compare answer to expected. Good problems are added to the dataset.

### What makes it "self-evolving"?

- The **dataset grows** each iteration as Challenger adds new problems
- Later iterations sample from a **larger, more diverse** problem set
- The Critic acts as a **quality gate** preventing bad problems from polluting the dataset
- In the full SAGE paper, all 4 agents are additionally trained with RL (REINFORCE++) to improve their individual roles

### Inference-time vs. Full SAGE

This demo shows the **inference-time** pattern. The full SAGE paper adds:

- **RL training**: REINFORCE++ with per-role advantage normalization
- **LoRA fine-tuning**: All 4 agents share weights but have role-specific adapters
- **Difficulty reward**: Problems that are hard-but-solvable get higher rewards
- **Format reward**: Agents learn to produce structured outputs consistently

---

## Technologies

| Technology | Role |
|-----------|------|
| [Strands Agents](https://strandsagents.com) | 4 independent agents with different system prompts |
| [OpenAI GPT-4o-mini](https://platform.openai.com/) | Shared model backbone for all 4 roles |
| JSON verification | Automated answer checking |

---

## File Structure

```
01-self-evolving-agents/
├── test_self_evolving.py    # Main demo (SAGE loop with 4 agents)
├── data/
│   └── seeds.py             # 5 seed math problems
├── requirements.txt
├── .env.example
├── images/
└── README.md
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `OPENAI_API_KEY not set` | Create a `.env` file with your key |
| JSON parse errors | The agents sometimes return malformed JSON — the demo handles this gracefully |
| Low solver accuracy | Inherent LLM variance. Run multiple times for stable results |

---

## References

- [SAGE: Multi-Agent Self-Evolution for LLM Reasoning](https://arxiv.org/abs/2603.15255) — Peng et al., Mar 2026
- [Live-Evo: Online Evolution of Agentic Memory](https://arxiv.org/abs/2602.02369) — Zhang et al., Feb 2026 (related: online memory evolution)
- [Hyperagents](https://arxiv.org/abs/2603.19461) — Zhang et al., Mar 2026 (related: self-referential agents)

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
