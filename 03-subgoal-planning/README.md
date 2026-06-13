# Subgoal Planning: Stop Agents From Getting Stuck Midway

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-framework-blue.png)](https://strandsagents.com) [![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-orange.svg)](https://platform.openai.com/)

**The Problem**: "Getting stuck midway" is the dominant failure mode for LLM agents — accounting for 42-49% of all failures. Agents lose track of progress, skip steps, or loop on the same action in multi-step tasks.

**The Solution**: Decompose tasks into verifiable milestones, verify each before proceeding, and re-plan when stuck. No fine-tuning needed — works at inference time.

> This demo uses Strands Agents with OpenAI. Similar patterns can be applied in LangGraph, Microsoft Agent Framework (MAF), or other agent frameworks.

---

## Research Background

[MiRA: A Subgoal-driven Framework](https://arxiv.org/abs/2603.19685) (Wang et al., Google DeepMind, Mar 2026):

- **+9.1pp** improvement with inference-time planning alone (no training)
- **6.4% to 43%** on WebArena with Gemma3-12B (full RL training)
- "Get Stuck Midway" = **42-49%** of all agent failures
- Milestone-based verification via LLM-as-Judge (AutoRater)

---

## Recent Advances (April-May 2026)

Since MiRA, newer research has validated and extended subgoal-based planning:

- **[Claw-Eval-Live](https://arxiv.org/abs/2604.28139)** (April 2026): Live benchmark for evaluating multi-step workflows. Leading models achieve 66.7% success with subgoal tracking
- **[WindowsWorld](https://arxiv.org/abs/2604.27776)** (April 2026): Exposes critical gaps in multi-application coordination (<21% success without milestone planning)
- **[SEARL](https://arxiv.org/abs/2604.07791)** (April 2026): Integrates subgoal planning with structured experience memory for improved replanning

These advances confirm that milestone-based planning is essential for long-horizon tasks and multi-step reasoning.

---

## What This Demo Shows

A multi-step travel booking task: NYC → Paris (flight + hotel) → Tokyo (flight + hotel). The demo runs the same task with and without subgoal planning.

| Approach | How it works | Milestones completed |
|----------|-------------|:--------------------:|
| **Without subgoals** | Agent receives the full task in one shot | 3/5 (skips steps) |
| **With subgoal planning** | Task decomposed into 4 verified milestones | 5/5 |

The difference: without subgoals, the agent loses track of what it has and has not done. With subgoals, each step is verified before moving to the next.

**Expected output:**

```
APPROACH 1: WITHOUT SUBGOALS
  Agent receives full task in one shot.
  Milestones: 3/5 (missed some steps)

APPROACH 2: WITH SUBGOAL PLANNING
  Subgoals: 4 milestones, each verified.
  [+] Search and book flight NYC-Paris     ✓
  [+] Book hotel in Paris 2 nights         ✓
  [+] Search and book flight Paris-Tokyo   ✓
  [+] Book hotel in Tokyo 3 nights         ✓
  Milestones: 5/5
```

---

## Quick Start

```bash
cd 06-subgoal-planning
uv venv && source .venv/bin/activate
uv pip install -r requirements.txt
echo "OPENAI_API_KEY=your-key" > .env
uv run test_subgoal_planning.py
```

---

## How It Works

![Subgoal planning with milestone verification](images/subgoal-planning-milestone-verification-flow.png)

### The MiRA Pattern (3 agents)

1. **Decomposer**: Breaks task into ordered milestones
2. **Executor**: Completes one subgoal at a time using tools
3. **Verifier**: LLM-as-Judge checks if each subgoal was achieved

---

## File Structure

```
06-subgoal-planning/
├── test_subgoal_planning.py   # Full demo: baseline vs subgoal planning
├── requirements.txt
├── .env.example
└── README.md
```

---

## References

- [A Subgoal-driven Framework for Improving Long-Horizon LLM Agents](https://arxiv.org/abs/2603.19685) — Wang et al., Google DeepMind, Mar 2026
- [SPIRAL: Symbolic LLM Planning via Grounded and Reflective Search](https://arxiv.org/abs/2512.23167) — Zhang et al., Dec 2025
- [ToolGym: Open-world Tool-using Environment](https://arxiv.org/abs/2601.06328) — Xi et al., Jan 2026

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
