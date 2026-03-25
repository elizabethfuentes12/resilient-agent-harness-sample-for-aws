"""
Demo: Agents Designing Agents — Self-Evolving Skill Library

An agent that creates, tests, and evolves its own skills (tools) at runtime.
When it encounters a task it cannot solve, it designs a new skill, tests it,
and adds it to its toolkit for future use.

Based on: "Memento-Skills: Let Agents Design Agents"
(Zhou et al., Mar 2026, arXiv:2603.18743)

Similar patterns can be applied in LangGraph, AutoGen, or other agent frameworks.

Run: uv run test_agents_designing_agents.py
"""

import json
import os
import sys

from dotenv import load_dotenv

load_dotenv()

if not os.environ.get("OPENAI_API_KEY"):
    print("OPENAI_API_KEY not set. Get yours at https://platform.openai.com/api-keys")
    sys.exit(1)

os.environ["OTEL_SDK_DISABLED"] = "true"

from strands import Agent, tool
# Using OpenAI-compatible interface via Strands SDK (not direct OpenAI usage)
from strands.models.openai import OpenAIModel

MODEL = OpenAIModel(model_id="gpt-4o-mini")

# ============================================================
# Skill Library — grows as the agent creates new skills
# ============================================================

SKILL_LIBRARY: list[dict] = []

# Restricted builtins for sandboxed skill execution (no imports, no I/O)
SAFE_BUILTINS = {
    "len": len, "int": int, "float": float, "str": str, "list": list,
    "dict": dict, "range": range, "sum": sum, "max": max, "min": min,
    "sorted": sorted, "enumerate": enumerate, "zip": zip, "map": map,
    "abs": abs, "round": round,
}


def _exec_skill(code: str, input_data: str) -> str:
    """Execute skill code in a restricted sandbox."""
    local_vars = {"input_data": input_data, "result": None}
    exec(code, {"__builtins__": SAFE_BUILTINS}, local_vars)  # nosec B102 — sandboxed with restricted builtins, no imports
    return str(local_vars.get("result", ""))


def get_skill_descriptions() -> str:
    """Format skill library for agent context."""
    if not SKILL_LIBRARY:
        return "No skills in library yet."
    lines = []
    for s in SKILL_LIBRARY:
        lines.append(f"- {s['name']}: {s['description']}")
    return "\n".join(lines)


# ============================================================
# Base tools the agent always has
# ============================================================

@tool
def calculator(expression: str) -> str:
    """Evaluate a math expression safely.

    Args:
        expression: A Python math expression to evaluate (e.g., "2 + 3 * 4").
    """
    allowed = set("0123456789+-*/.() ")
    if not all(c in allowed for c in expression):
        return f"ERROR: Invalid characters in expression"
    try:
        result = eval(expression)  # nosec B307 — input restricted to digits and math operators only
        return str(result)
    except Exception as e:
        return f"ERROR: {e}"


@tool
def run_skill(skill_name: str, input_data: str) -> str:
    """Execute a skill from the skill library.

    Args:
        skill_name: Name of the skill to run.
        input_data: Input data for the skill as a string.
    """
    skill = next((s for s in SKILL_LIBRARY if s["name"] == skill_name), None)
    if not skill:
        available = [s["name"] for s in SKILL_LIBRARY]
        return f"ERROR: Skill '{skill_name}' not found. Available: {available}"
    try:
        result = _exec_skill(skill["code"], input_data)
        return result or "Skill executed (no result returned)"
    except Exception as e:
        return f"ERROR running skill: {e}"


# ============================================================
# The Skill Creator agent — designs new tools
# ============================================================

CREATOR_PROMPT = """You are a skill creator. Given a task description, create a Python skill.

Return ONLY a JSON object with:
{
  "name": "skill_name_snake_case",
  "description": "what the skill does in one line",
  "code": "python code that reads 'input_data' (string) and sets 'result' (string)"
}

Rules for the code:
- Read input from the variable 'input_data' (a string)
- Set the variable 'result' to the output (a string)
- Only use basic Python (no imports allowed)
- Keep it simple — 5-10 lines max

Return ONLY valid JSON, no other text."""


def create_skill(task_description: str) -> dict | None:
    """Use the creator agent to design a new skill."""
    creator = Agent(
        model=MODEL,
        tools=[],
        system_prompt=CREATOR_PROMPT,
    )
    resp = creator(f"Create a skill for this task: {task_description}")
    text = str(resp)
    try:
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]
        skill = json.loads(text.strip())
        if all(k in skill for k in ["name", "description", "code"]):
            return skill
    except (json.JSONDecodeError, IndexError):
        pass
    return None


def test_skill(skill: dict, test_input: str, expected_contains: str) -> bool:
    """Test a skill with sample input before adding to library."""
    try:
        result = _exec_skill(skill["code"], test_input)
        return expected_contains.lower() in result.lower()
    except Exception:
        return False


# ============================================================
# Demo Tasks — some need skills that don't exist yet
# ============================================================

TASKS = [
    {
        "request": "What is 15% of 240?",
        "needs_skill": False,
        "description": "Basic calculation — calculator tool handles this",
    },
    {
        "request": "Convert this text to uppercase: hello world",
        "needs_skill": True,
        "skill_description": "Convert text to uppercase",
        "test_input": "test",
        "test_expected": "TEST",
        "description": "No text tool exists — agent must create one",
    },
    {
        "request": "Count the vowels in: artificial intelligence",
        "needs_skill": True,
        "skill_description": "Count vowels in text",
        "test_input": "hello",
        "test_expected": "2",
        "description": "No vowel counter exists — agent must create one",
    },
    {
        "request": "Reverse this sentence word by word: the quick brown fox",
        "needs_skill": True,
        "skill_description": "Reverse words in a sentence",
        "test_input": "one two three",
        "test_expected": "three two one",
        "description": "No word reverser exists — agent must create one",
    },
    {
        "request": "Now use the uppercase skill on: agents that evolve",
        "needs_skill": False,
        "description": "Reuses previously created skill",
    },
]


def main():
    print("=" * 60)
    print("AGENTS DESIGNING AGENTS — Self-Evolving Skill Library")
    print("=" * 60)
    print()
    print("Paper: Zhou et al. (arXiv:2603.18743)")
    print("Pattern: Read → Execute → Reflect → Write (new skill)")
    print("The agent creates tools it doesn't have yet.")
    print()

    for i, task in enumerate(TASKS):
        print(f"{'=' * 60}")
        print(f"TASK {i+1}/{len(TASKS)}: {task['request']}")
        print(f"  ({task['description']})")
        print(f"  Skills in library: {len(SKILL_LIBRARY)}")
        print(f"{'=' * 60}")

        if task.get("needs_skill"):
            # Phase: READ — check if skill exists
            skill_name_hint = task["skill_description"]
            existing = [s for s in SKILL_LIBRARY if skill_name_hint.lower() in s["description"].lower()]

            if not existing:
                # Phase: REFLECT — no skill available, create one
                print(f"\n  [Reflect] No skill found for: {skill_name_hint}")
                print(f"  [Write]   Creating new skill...")

                skill = create_skill(task["skill_description"])
                if skill:
                    # Test before adding
                    passed = test_skill(skill, task["test_input"], task["test_expected"])
                    icon = "+" if passed else "x"
                    print(f"  [Test]    [{icon}] {skill['name']}: {skill['description']}")
                    if passed:
                        SKILL_LIBRARY.append(skill)
                        print(f"  [Added]   Skill library now has {len(SKILL_LIBRARY)} skills")
                    else:
                        print(f"  [Skip]    Skill failed test, not added")
                else:
                    print(f"  [Error]   Could not create skill")

        # Phase: EXECUTE — run the task with available tools
        print(f"\n  [Execute] Running task with {1 + len(SKILL_LIBRARY)} tools...")
        skill_context = f"\n\nAvailable skills (use run_skill to call them):\n{get_skill_descriptions()}" if SKILL_LIBRARY else ""

        agent = Agent(
            model=MODEL,
            tools=[calculator, run_skill],
            system_prompt=(
                "You are a helpful assistant with a calculator and a skill library.\n"
                "Use calculator for math. Use run_skill for text operations.\n"
                f"{skill_context}"
            ),
        )
        result = agent(task["request"])
        print(f"  [Result]  {str(result)[:120]}")

    # Summary
    print(f"\n{'=' * 60}")
    print("EVOLUTION SUMMARY")
    print(f"{'=' * 60}")
    print(f"""
  Tasks completed:    {len(TASKS)}
  Skills created:     {len(SKILL_LIBRARY)}
  Final skill library:""")
    for s in SKILL_LIBRARY:
        print(f"    - {s['name']}: {s['description']}")

    print(f"""
  The agent started with 1 tool (calculator) and ended with
  {1 + len(SKILL_LIBRARY)} tools by designing its own skills.

  Key pattern from the paper:
  1. READ:    Check skill library for matching capability
  2. EXECUTE: Run the task with available tools
  3. REFLECT: If failed, analyze what skill is missing
  4. WRITE:   Create, test, and add new skill to library

  Paper results: +26.2% on GAIA, +116.2% on HLE benchmarks
  through progressive skill library evolution.
""")


if __name__ == "__main__":
    main()
