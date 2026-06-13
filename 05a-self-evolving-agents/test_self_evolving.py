"""
Demo: SAGE-Inspired Self-Evolving Multi-Agent System

Four co-evolving agents improve reasoning through iterative self-play:
  Challenger -> Critic -> Planner -> Critic -> Solver -> Verify

Based on: "SAGE: Multi-Agent Self-Evolution for LLM Reasoning"
(Peng et al., Mar 2026, arXiv:2603.15255)

Similar patterns can be applied in LangGraph, Microsoft Agent Framework (MAF), or other agent frameworks.

Run: uv run test_self_evolving.py
"""

import json
import os
import random
import re
import sys

from dotenv import load_dotenv

load_dotenv()

if not os.environ.get("OPENAI_API_KEY"):
    print("OPENAI_API_KEY not set. Get yours at https://platform.openai.com/api-keys")
    sys.exit(1)

os.environ["OTEL_SDK_DISABLED"] = "true"

from strands import Agent
# Using OpenAI-compatible interface via Strands SDK (not direct OpenAI usage)
from strands.models.openai import OpenAIModel

from data.seeds import SEED_PROBLEMS

MODEL = OpenAIModel(model_id="gpt-4o-mini")

# ============================================================
# Agent Definitions (4 roles, same model, different prompts)
# ============================================================

challenger = Agent(
    model=MODEL,
    tools=[],
    system_prompt="""You are the CHALLENGER. Your job is to create new math problems.

Given a reference problem, generate a NEW problem that:
- Tests a similar concept but is harder or requires a different approach
- Has a single numeric answer that can be verified
- Is clearly worded and self-contained

Return ONLY a JSON object with:
{"question": "your new problem", "answer": <numeric_answer>, "domain": "<domain>"}

Return ONLY valid JSON, no other text.""",
)

critic = Agent(
    model=MODEL,
    tools=[],
    system_prompt="""You are the CRITIC. You evaluate quality on a scale of 0.0 to 1.0.

When evaluating a QUESTION, score based on:
- Clarity: Is it unambiguous?
- Difficulty: Is it challenging but solvable?
- Correctness: Is the stated answer correct?

When evaluating a PLAN, score based on:
- Completeness: Does it cover all steps needed?
- Correctness: Is the approach mathematically sound?
- Clarity: Are steps clear and actionable?

Return ONLY a JSON object: {"score": <float>, "reason": "<brief explanation>"}
Return ONLY valid JSON, no other text.""",
)

planner = Agent(
    model=MODEL,
    tools=[],
    system_prompt="""You are the PLANNER. Break down math problems into clear steps.

Given a problem, create a step-by-step plan to solve it. Each step should be:
- Specific and actionable
- Building on the previous step
- Leading toward the numeric answer

Return ONLY a JSON object:
{"steps": ["step 1", "step 2", ...], "approach": "<brief strategy>"}
Return ONLY valid JSON, no other text.""",
)

solver = Agent(
    model=MODEL,
    tools=[],
    system_prompt="""You are the SOLVER. Follow the plan to solve the math problem.

You will receive a problem and a plan. Execute each step and arrive at the answer.
Show your work for each step.

Return ONLY a JSON object:
{"work": "step-by-step solution", "answer": <numeric_answer>}
Return ONLY valid JSON, no other text.""",
)


def parse_json(text: str) -> dict:
    """Extract JSON from agent response."""
    text = str(text)
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        text = text.split("```")[1].split("```")[0]
    # Try to find JSON object in text
    match = re.search(r'\{[^{}]*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        return {}


verifier = Agent(
    model=MODEL,
    tools=[],
    system_prompt="""You are the VERIFIER. Solve the math problem independently and return the numeric answer.

Show brief work, then return ONLY a JSON object:
{"answer": <numeric_answer>, "work": "<brief calculation>"}
Return ONLY valid JSON, no other text.""",
)


def verify_answer(generated: float, expected: float, tolerance: float = 0.05) -> bool:
    """Check if the generated answer matches expected within tolerance."""
    try:
        return abs(float(generated) - float(expected)) <= tolerance * max(1, abs(expected))
    except (ValueError, TypeError):
        return False


def run_sage_iteration(seed: dict, iteration: int, dataset: list[dict]) -> dict:
    """Run one SAGE iteration: Challenge -> Critique -> Plan -> Critique -> Solve -> Verify."""

    result = {
        "iteration": iteration,
        "seed": seed["question"][:60],
        "challenge_quality": 0,
        "plan_quality": 0,
        "solver_correct": False,
        "new_problem": None,
    }

    # Step 1: CHALLENGER generates a new problem from seed
    print(f"\n  [Challenger] Generating new problem from seed...")
    resp = challenger(f"Reference problem:\n{seed['question']}\nAnswer: {seed['answer']}\nDomain: {seed['domain']}")
    new_problem = parse_json(str(resp))

    if not new_problem.get("question") or new_problem.get("answer") is None:
        print(f"       Failed to generate valid problem")
        return result

    print(f"       New: {new_problem['question'][:80]}...")
    print(f"       Expected answer: {new_problem.get('answer')}")

    # Step 2: CRITIC evaluates question quality
    print(f"  [Critic] Evaluating question quality...")
    resp = critic(f"Evaluate this QUESTION:\n{new_problem['question']}\nStated answer: {new_problem.get('answer')}")
    critique = parse_json(str(resp))
    q_score = float(critique.get("score", 0.5))
    result["challenge_quality"] = q_score
    print(f"       Score: {q_score:.2f} — {critique.get('reason', 'no reason')[:60]}")

    # Quality gate (paper uses alpha=0.7)
    QUALITY_THRESHOLD = 0.6
    if q_score < QUALITY_THRESHOLD:
        print(f"       Below threshold ({QUALITY_THRESHOLD}), skipping...")
        return result

    # Step 2b: VERIFIER independently solves to get true answer
    print(f"  [Verifier] Computing true answer...")
    resp = verifier(f"Solve: {new_problem['question']}")
    verified = parse_json(str(resp))
    true_answer = verified.get("answer", new_problem.get("answer"))
    print(f"       Verified answer: {true_answer} (challenger said: {new_problem.get('answer')})")
    new_problem["answer"] = true_answer  # Use verified answer

    # Step 3: PLANNER creates a plan
    print(f"  [Planner] Creating solution plan...")
    resp = planner(f"Problem: {new_problem['question']}")
    plan = parse_json(str(resp))
    steps = plan.get("steps", [])
    print(f"       Plan: {len(steps)} steps — {plan.get('approach', '?')[:60]}")

    # Step 4: CRITIC evaluates plan quality
    print(f"  [Critic] Evaluating plan quality...")
    resp = critic(f"Evaluate this PLAN for the problem '{new_problem['question']}':\n{json.dumps(steps)}")
    plan_critique = parse_json(str(resp))
    p_score = float(plan_critique.get("score", 0.5))
    result["plan_quality"] = p_score
    print(f"       Score: {p_score:.2f} — {plan_critique.get('reason', 'no reason')[:60]}")

    # Plan gating (paper uses beta=0.3)
    PLAN_GATE = 0.3
    use_plan = p_score >= PLAN_GATE

    # Step 5: SOLVER executes
    if use_plan:
        print(f"  [Solver] Solving with plan...")
        prompt = f"Problem: {new_problem['question']}\n\nPlan:\n" + "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps))
    else:
        print(f"  [Solver] Solving WITHOUT plan (quality too low)...")
        prompt = f"Problem: {new_problem['question']}"

    resp = solver(prompt)
    solution = parse_json(str(resp))
    solver_answer = solution.get("answer")

    # Step 6: VERIFY
    correct = verify_answer(solver_answer, new_problem.get("answer", 0))
    result["solver_correct"] = correct
    icon = "+" if correct else "x"
    print(f"  [Verify] [{icon}] Answer: {solver_answer} (expected: {new_problem.get('answer')})")

    # Add to growing dataset if quality is good
    if q_score >= QUALITY_THRESHOLD:
        result["new_problem"] = new_problem
        dataset.append(new_problem)

    return result


def main():
    print("=" * 60)
    print("SAGE — Self-Evolving Multi-Agent Reasoning")
    print("=" * 60)
    print()
    print("Paper: Peng et al. (arXiv:2603.15255)")
    print("4 agents: Challenger -> Critic -> Planner -> Critic -> Solver")
    print("The dataset GROWS as the Challenger creates new problems.")
    print()

    NUM_ITERATIONS = 6
    dataset = list(SEED_PROBLEMS)  # Growing dataset
    all_results = []

    print(f"Starting with {len(dataset)} seed problems")
    print(f"Running {NUM_ITERATIONS} iterations\n")

    for i in range(NUM_ITERATIONS):
        print(f"{'=' * 60}")
        print(f"ITERATION {i+1}/{NUM_ITERATIONS}")
        print(f"{'=' * 60}")
        print(f"  Dataset size: {len(dataset)}")

        # Sample a seed from the growing dataset
        seed = random.choice(dataset)
        result = run_sage_iteration(seed, i + 1, dataset)
        all_results.append(result)

    # ============================================================
    # Summary
    # ============================================================
    print(f"\n{'=' * 60}")
    print("EVOLUTION SUMMARY")
    print(f"{'=' * 60}")

    total = len(all_results)
    correct = sum(1 for r in all_results if r["solver_correct"])
    avg_q = sum(r["challenge_quality"] for r in all_results) / total if total else 0
    avg_p = sum(r["plan_quality"] for r in all_results if r["plan_quality"] > 0) / max(1, sum(1 for r in all_results if r["plan_quality"] > 0))
    new_problems = sum(1 for r in all_results if r["new_problem"])

    print(f"""
  Iterations:          {total}
  Solver accuracy:     {correct}/{total} ({100*correct//total}%)
  Avg question score:  {avg_q:.2f}
  Avg plan score:      {avg_p:.2f}
  New problems added:  {new_problems}
  Final dataset size:  {len(dataset)} (started with {len(SEED_PROBLEMS)})

  Per-iteration breakdown:
  +------+----------------+----------+-----------+---------+
  | Iter | Challenge Score| Plan Score| Solved?  | Added?  |
  +------+----------------+----------+-----------+---------+""")

    for r in all_results:
        solved = "yes" if r["solver_correct"] else "no"
        added = "yes" if r["new_problem"] else "no"
        print(f"  | {r['iteration']:>4} | {r['challenge_quality']:>14.2f} | {r['plan_quality']:>8.2f} | {solved:>9} | {added:>7} |")

    print(f"  +------+----------------+----------+-----------+---------+")

    print(f"""
  KEY OBSERVATIONS:
  - The Challenger generates new problems from the GROWING dataset
  - The Critic acts as quality gate (threshold: 0.6)
  - Plan gating: low-quality plans are discarded (threshold: 0.3)
  - Each iteration adds to the dataset, increasing diversity
  - In the full SAGE paper, all 4 agents are fine-tuned with RL
    (REINFORCE++) — here we show the inference-time pattern

  With RL training (paper results on Qwen-2.5-7B):
    +8.9% LiveCodeBench, +10.7% OlympiadBench
""")


if __name__ == "__main__":
    main()
