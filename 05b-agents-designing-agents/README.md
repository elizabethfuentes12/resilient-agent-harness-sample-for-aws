# Agents Designing Agents: Self-Evolving Skill Library

[![Python](https://img.shields.io/badge/Python-3.10+-green.png)](https://python.org) [![Strands](https://img.shields.io/badge/Strands_Agents-framework-blue.png)](https://strandsagents.com) [![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-orange.svg)](https://platform.openai.com/)

**The Problem**: Agents are limited to their pre-defined tools. When they encounter a task outside their capabilities, they fail — even if the solution is straightforward.

**The Solution**: An agent that creates, tests, and evolves its own skill library at runtime. When it encounters a task it cannot solve, it designs a new skill, validates it, and adds it for future use.

> This demo uses Strands Agents with OpenAI. Similar patterns can be applied in LangGraph, Microsoft Agent Framework (MAF), or other agent frameworks.

---

## Research Background

[Memento-Skills: Let Agents Design Agents](https://arxiv.org/abs/2603.18743) (Zhou et al., Mar 2026):

- **+26.2%** relative accuracy improvement on GAIA benchmark
- **+116.2%** relative accuracy improvement on HLE (Humanity's Last Exam)
- Read-Execute-Reflect-Write continual learning loop
- Skills are tested before being added to the library

---

## Recent Advances (April-May 2026)

Since Memento-Skills and Hyperagents, newer research has expanded autonomous skill creation:

- **[Ctx2Skill](https://arxiv.org/abs/2604.27660)** (April 2026): Self-play with Challenger-Reasoner loops for autonomous skill discovery without human intervention
- **[EvoMaster](https://arxiv.org/abs/2604.17406)** (April 2026): Progressive knowledge accumulation through iterative skill refinement
- **[Claw-Eval-Live](https://arxiv.org/abs/2604.28139)** (April 2026): Live benchmark for evaluating evolving agent workflows (leading models: 66.7% success)

These advances confirm that agents designing their own capabilities is a viable approach, with benchmarks now available to measure progress.

---

## What This Demo Shows

The demo runs 5 tasks in sequence. The agent starts with zero skills and builds its library as it encounters new problems.

| Task | What happens | Skill Library |
|:----:|-------------|:-------------:|
| 1 | Uses existing calculator tool | 0 skills |
| 2 | No skill found → creates `text_to_uppercase` → tests it → adds to library | 1 skill |
| 3-4 | Creates more skills as needed | 2-3 skills |
| 5 | Reuses a previously created skill (no creation needed) | 3 skills |

The key moment: Task 5 succeeds by reusing a skill from Task 2. The agent remembers what it built.

**Expected output:**

```
TASK 1: "What is 15% of 240?"
  Skills: 0 → Uses calculator tool → 36.0

TASK 2: "Convert to uppercase: hello world"
  [Reflect] No skill found
  [Write]   Creating text_to_uppercase skill...
  [Test]    [+] Passed
  [Added]   Skill library: 1 skill
  [Result]  HELLO WORLD

TASK 5: "Use uppercase skill on: agents that evolve"
  [Execute] Reuses previously created skill
  [Result]  AGENTS THAT EVOLVE
```

---

## Quick Start

```bash
cd 04-agents-designing-agents
uv venv && source .venv/bin/activate
uv pip install -r requirements.txt
echo "OPENAI_API_KEY=your-key" > .env
uv run test_agents_designing_agents.py
```

---

## How It Works

![Meta-agent read-execute-reflect-write loop](images/agents-designing-agents-read-execute-reflect-write-loop.png)


### The Read-Execute-Reflect-Write Loop

1. **READ**: Check skill library for matching capability
2. **EXECUTE**: Run the task with available tools
3. **REFLECT**: If no skill exists, analyze what is needed
4. **WRITE**: Creator agent designs a new skill, tests it, adds to library

### Skill Creation

A dedicated Creator agent generates Python code:

```python
{
  "name": "count_vowels",
  "description": "Count vowels in text",
  "code": "vowels = sum(1 for c in input_data.lower() if c in 'aeiou')\nresult = str(vowels)"
}
```

Skills are tested with sample input/output before being added.

---

## File Structure

```
04-agents-designing-agents/
├── test_agents_designing_agents.py   # Full demo: skill creation + reuse
├── requirements.txt
├── .env.example
└── README.md
```

---

## References

- [Memento-Skills: Let Agents Design Agents](https://arxiv.org/abs/2603.18743) — Zhou et al., Mar 2026
- [Hyperagents](https://arxiv.org/abs/2603.19461) — Zhang et al., Facebook Research, Mar 2026 (related: self-referential agents)
- [CASCADE: Cumulative Agentic Skill Creation](https://arxiv.org/abs/2512.23880) — Huang et al., Dec 2025

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](../CONTRIBUTING.md) for more information.

---

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

---

## License

This library is licensed under the MIT-0 License. See the [LICENSE](../LICENSE) file for details.
