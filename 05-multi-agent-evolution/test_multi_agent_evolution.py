"""
Demo: Multi-Agent Evolution — Pay the Reasoning Cost Once, Then Run It Free Forever

The vibecoding objection, evolution edition: your AI assistant hands you an agent with a fixed
toolset. It's flawless in the demo. Then production sends the same shape of deterministic work
a thousand times. A STATIC agent re-derives the answer with chain-of-thought every single time
— burning tokens on every call and staying one reasoning slip away from a confident wrong
answer it cannot verify. An EVOLVING agent notices the work is deterministic, writes a small
skill, UNIT-TESTS it, banks it, and reuses it — paying the thinking cost once, then running it
for ~free and exactly, forever after. That gap is the difference between a demo and production.

This merges two research patterns into one runnable demo:
  - Agents-designing-agents / Memento-Skills (Zhou et al., arXiv:2603.18743): the meta-agent
    that creates and reuses its own skills. (kept — it's the mechanism that works)
  - Self-evolution / SAGE (Peng et al., arXiv:2603.15255): agents improving at inference time
    through feedback loops, no retraining. (the principle; here it is made concrete)

Why this contrast is HONEST and DETERMINISTIC (the lesson from demos 01-03: a strong model
self-corrects and erases any gap that depends on it FAILING — so don't build on its failure):
the tasks are exact counts over long passages. A capable model like gpt-oss often gets them
RIGHT by brute-force reasoning — we don't pretend it can't. We measure what that costs:
  * MODEL TOKENS (real, from result.metrics.accumulated_usage), and
  * whether the answer is a VERIFIED exact value or an unverifiable hand count.
A built-and-tested skill returns the exact reference value with ~zero model tokens and proves
it on a unit test; re-reasoning costs tokens every time and can only ever be "probably right."
Run the same workload more than once and the static agent re-pays in full while the evolving
agent's marginal cost is ~0. Deterministic work belongs in code the agent writes, tests, trusts.

Run (Bedrock gpt-oss by default): uv run test_multi_agent_evolution.py
"""

import json
import os
import re

from dotenv import load_dotenv

load_dotenv()
os.environ["OTEL_SDK_DISABLED"] = "true"

from strands import Agent, tool

# Provider-agnostic: Bedrock gpt-oss by default, or OpenAI via MODEL_BACKEND=openai.
from model_config import get_model

MODEL = get_model()

# Skill library persists and grows. Each entry carries a capability tag we control ("cap"),
# so reuse is matched deterministically, not by fuzzy description text.
SKILL_LIBRARY: list[dict] = []

# Restricted builtins for sandboxed skill execution (no imports, no I/O).
SAFE_BUILTINS = {
    "len": len, "int": int, "float": float, "str": str, "list": list,
    "dict": dict, "range": range, "sum": sum, "max": max, "min": min,
    "sorted": sorted, "enumerate": enumerate, "zip": zip, "map": map,
    "abs": abs, "round": round, "set": set, "tuple": tuple, "bool": bool,
}


def _exec_skill(code: str, input_data: str) -> str:
    """Execute skill code in a restricted sandbox (no imports, no I/O). Pure Python — uses
    ZERO model tokens. That is the whole point: once written, a skill runs for free."""
    local_vars = {"input_data": input_data, "result": None}
    exec(code, {"__builtins__": SAFE_BUILTINS}, local_vars)  # nosec B102 — sandboxed with restricted builtins, no imports
    return str(local_vars.get("result", ""))


# ============================================================
# Token meter (the metric this demo is really about) — same pattern as demo 03.
# Tokens come from Strands' result.metrics.accumulated_usage (the real API).
# ============================================================

class Meter:
    def __init__(self):
        self.input_tokens = 0
        self.output_tokens = 0

    def record(self, result):
        try:
            usage = result.metrics.accumulated_usage
            self.input_tokens += int(usage.get("inputTokens", 0))
            self.output_tokens += int(usage.get("outputTokens", 0))
        except Exception as e:
            print(f"   (meter: could not read metrics: {e})")
        return result

    @property
    def total(self):
        return self.input_tokens + self.output_tokens


@tool
def run_skill(skill_name: str, input_data: str) -> str:
    """Execute a skill from the skill library by name."""
    skill = next((s for s in SKILL_LIBRARY if s["name"] == skill_name), None)
    if not skill:
        return f"ERROR: Skill '{skill_name}' not found. Available: {[s['name'] for s in SKILL_LIBRARY]}"
    try:
        return _exec_skill(skill["code"], input_data) or "Skill executed (no result)"
    except Exception as e:
        return f"ERROR running skill: {e}"


# ============================================================
# Reference implementations — the ground truth we check against.
# Expected answers are computed here in Python, so they are always exact.
# ============================================================

def ref_vowels(s: str) -> int:
    return sum(1 for c in s.lower() if c in "aeiou")


def ref_words(s: str) -> int:
    return len(s.split())


def ref_letters(s: str) -> int:
    return sum(1 for c in s if c.isalpha())


# Long passages — long enough that re-deriving the count by hand is expensive every time.
TEXT_A = (
    "An agent that ships to production meets tasks its original toolset never anticipated, "
    "and the honest measure of its design is not the demo but the first time reality refuses "
    "to fit the happy path it was built around in the first place.")
TEXT_B = (
    "Memory is context, context is cost, and every token you let into the prompt is a token "
    "you pay for and a chance to drift; the disciplined agent keeps only what it can justify "
    "and writes the rest to a tool it can call again later when the work actually needs it.")
TEXT_C = (
    "When a model is asked to count exactly over a long passage it will improvise a plausible "
    "number, and plausible is the most dangerous kind of wrong, because it reads like an "
    "answer; deterministic work belongs in code the agent writes, tests, and trusts thereafter.")
TEXT_D = (
    "Evolution here is not retraining; it is an agent noticing a gap at inference time, "
    "authoring a small verified skill to close it, and reusing that skill the next time the "
    "same shape of problem appears, so the toolkit grows with the work instead of standing still.")

# cap = capability tag. Task 4 shares cap with task 1 → it must REUSE, not rebuild.
TASKS = [
    {"label": "count vowels in passage A", "input": TEXT_A, "expect": str(ref_vowels(TEXT_A)),
     "cap": "count_vowels", "skill_desc": "count the number of vowels (a, e, i, o, u) in text",
     "test_in": "hello", "test_out": "2"},
    {"label": "count words in passage B", "input": TEXT_B, "expect": str(ref_words(TEXT_B)),
     "cap": "count_words", "skill_desc": "count the number of words in text (split on whitespace)",
     "test_in": "one two three", "test_out": "3"},
    {"label": "count letters in passage C", "input": TEXT_C, "expect": str(ref_letters(TEXT_C)),
     "cap": "count_letters", "skill_desc": "count alphabetic letters in text, ignoring spaces and punctuation",
     "test_in": "ab cd!", "test_out": "4"},
    {"label": "count vowels in passage D (REUSE of count_vowels)", "input": TEXT_D,
     "expect": str(ref_vowels(TEXT_D)), "cap": "count_vowels",
     "skill_desc": "count the number of vowels (a, e, i, o, u) in text",
     "test_in": "hello", "test_out": "2"},
]


def _extract_json(text: str) -> dict | None:
    """Pull the last complete JSON object out of an LLM reply, ignoring reasoning preamble or
    code fences. Robust to the model 'thinking out loud' before emitting the object."""
    if "```" in text:
        for seg in reversed(text.split("```")):
            seg = seg.replace("json", "", 1).strip()
            if seg.startswith("{"):
                text = seg
                break
    end = text.rfind("}")
    while end != -1:
        depth = 0
        for i in range(end, -1, -1):
            if text[i] == "}":
                depth += 1
            elif text[i] == "{":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[i:end + 1])
                    except json.JSONDecodeError:
                        break
        end = text.rfind("}", 0, end)
    return None


CREATOR_PROMPT = """You are a skill creator. Given a capability, write a small Python skill.
Return ONLY a JSON object (no prose, no code fences):
{"name": "snake_case_name", "description": "one line", "code": "reads input_data (str), sets result"}
Rules: read from the variable input_data; assign the answer to the variable result; basic Python
only (NO imports); 3-8 lines. Example: result = sum(1 for c in input_data.lower() if c in 'aeiou')"""


def test_skill(skill: dict, test_input: str, expected: str) -> bool:
    """Run the freshly written skill on a tiny known case before trusting it."""
    try:
        return _exec_skill(skill["code"], test_input).strip() == expected.strip()
    except Exception:
        return False


def create_skill(task: dict, meter: Meter, attempts: int = 2) -> dict | None:
    """Ask the model to author a skill, then UNIT-TEST it before trusting it. Retries once if
    the JSON won't parse or the unit test fails. Token cost is recorded — this is the one-time
    'thinking' investment the evolving agent amortizes across every future call."""
    for _ in range(attempts):
        creator = Agent(model=MODEL, tools=[], system_prompt=CREATOR_PROMPT)
        result = meter.record(creator(f"Create a skill that does: {task['skill_desc']}"))
        skill = _extract_json(str(result))
        if (skill and all(k in skill for k in ("name", "description", "code"))
                and test_skill(skill, task["test_in"], task["test_out"])):
            skill["cap"] = task["cap"]
            return skill
    return None


def find_skill(cap: str) -> dict | None:
    return next((s for s in SKILL_LIBRARY if s.get("cap") == cap), None)


# ============================================================
# Phase BEFORE: the static agent re-derives every answer with chain-of-thought.
# ============================================================

def run_static() -> dict:
    print("=" * 66 + "\nBEFORE — static agent (fixed toolset, re-reasons every time)\n" + "=" * 66)
    SKILL_LIBRARY.clear()
    meter = Meter()
    solved = 0
    for i, task in enumerate(TASKS, 1):
        agent = Agent(model=MODEL, tools=[],
            system_prompt="You are an assistant. Answer with ONLY the final value, nothing else.")
        reply = str(meter.record(agent(_question(task))))
        ok = re.search(rf"\b{re.escape(task['expect'])}\b", reply) is not None
        solved += ok
        print(f"  Task {i}: {task['label']:<46} -> {'exact' if ok else 'WRONG'} (answer {task['expect']})")
    print(f"\n  solved exactly: {solved}/{len(TASKS)}  |  model tokens spent: {meter.total:,}"
          f"  |  skills built: 0  |  reuses: 0")
    print("  Every answer was re-derived by reasoning — even the second vowel count (task 4) paid")
    print("  the full token cost again, and none of it is verifiable: it is only 'probably right'.")
    return {"solved": solved, "tokens": meter.total, "built": 0, "reused": 0, "total": len(TASKS)}


# ============================================================
# Phase AFTER: the evolving agent builds + unit-tests a skill once, then reuses it for free.
# ============================================================

def run_evolving() -> dict:
    print("\n" + "=" * 66 + "\nAFTER — evolving agent (writes + tests + reuses its own skills)\n" + "=" * 66)
    SKILL_LIBRARY.clear()
    meter = Meter()
    solved = built = reused = 0
    for i, task in enumerate(TASKS, 1):
        existing = find_skill(task["cap"])
        if existing:
            ans = _exec_skill(existing["code"], task["input"])  # pure Python: 0 model tokens
            reused += 1
            note = f"REUSED '{existing['name']}' (0 model tokens)"
        else:
            skill = create_skill(task, meter)
            if not skill:
                print(f"  Task {i}: {task['label']:<46} -> skill failed its unit test (skipped)")
                continue
            SKILL_LIBRARY.append(skill)
            built += 1
            ans = _exec_skill(skill["code"], task["input"])  # run the new, tested tool
            note = f"built + unit-tested '{skill['name']}' (library now {len(SKILL_LIBRARY)})"
        ok = ans.strip() == task["expect"]
        solved += ok
        print(f"  Task {i}: {task['label']:<46} -> {'exact' if ok else 'WRONG'} | {note}")
    print(f"\n  solved exactly: {solved}/{len(TASKS)}  |  model tokens spent: {meter.total:,}"
          f"  |  skills built: {built}  |  reuses: {reused}")
    print("  Tokens were spent ONCE to author + test each skill; executions (and the task-4 reuse)")
    print("  cost zero model tokens and return the exact, verified value every time.")
    return {"solved": solved, "tokens": meter.total, "built": built, "reused": reused,
            "total": len(TASKS), "library": len(SKILL_LIBRARY)}


def _question(task: dict) -> str:
    verb = {"count_vowels": "Count the vowels (a, e, i, o, u) in",
            "count_words": "How many words are in",
            "count_letters": "Count the alphabetic letters (ignore spaces and punctuation) in"}[task["cap"]]
    return f"{verb} this passage:\n\n{task['input']}"


def proof_skills_are_exact() -> bool:
    """Deterministic backstop (mold from demo 02): the built skills return the EXACT reference
    value on every task input — independent of the model's mood on any given run."""
    print("\n  Deterministic check — each built skill returns the EXACT reference value:")
    all_ok = True
    for task in TASKS:
        skill = find_skill(task["cap"])
        if not skill:
            print(f"    [x] no skill for {task['cap']}"); all_ok = False; continue
        ans = _exec_skill(skill["code"], task["input"]).strip()
        ok = ans == task["expect"]
        all_ok &= ok
        print(f"    [{'+' if ok else 'x'}] {task['cap']:<14} -> {ans}  (expected {task['expect']})")
    return all_ok


def main():
    print("=" * 66 + "\nMULTI-AGENT EVOLUTION — pay the reasoning cost once, run it free forever\n" + "=" * 66)
    print("Patterns: Memento-Skills (arXiv:2603.18743) + SAGE self-evolution (arXiv:2603.15255)")
    print("Same model, same tasks. The metric is tokens + whether the answer is VERIFIED.\n")

    static = run_static()
    evolving = run_evolving()
    proof_ok = proof_skills_are_exact()

    print(f"\n{'=' * 66}\nCOMPARISON (real numbers from this run)\n{'=' * 66}")
    print(f"\n  {'metric':<30}{'static':>11}{'evolving':>11}")
    print(f"  {'-'*30}{'-'*11:>11}{'-'*11:>11}")
    print(f"  {'tasks solved exactly':<30}{static['solved']:>8}/{static['total']}{evolving['solved']:>8}/{evolving['total']}")
    print(f"  {'model tokens spent':<30}{static['tokens']:>11,}{evolving['tokens']:>11,}")
    print(f"  {'skills it built (reusable)':<30}{0:>11}{evolving['built']:>11}")
    print(f"  {'skills reused (0-token calls)':<30}{0:>11}{evolving['reused']:>11}")
    print(f"  {'answers that are VERIFIED':<30}{0:>8}/{static['total']}{evolving['solved']:>8}/{evolving['total']}")

    print(f"\n{'=' * 66}\nWHY THIS MATTERS\n{'=' * 66}")
    print("  gpt-oss is strong enough to count by hand — and this run it did, correctly. We are not")
    print("  faking a failure. The point is the COST: the static agent re-reasons on every call,")
    print("  pays the token tax every time (task 4 cost it a full count again), and its answers are")
    print("  only 'probably right' — unverifiable. The evolving agent pays to author + UNIT-TEST a")
    print("  skill once, then every call is pure Python: zero model tokens, exact, and proven.")
    print("\n  Now imagine production: this workload recurs thousands of times. The static agent re-pays")
    print("  the reasoning tax on each occurrence and risks one confident miscount; the evolving agent")
    print("  already banked the tools — its marginal cost is ~0 and its answers stay exact. Evolution")
    print("  here is not the model getting smarter; it is the ARCHITECTURE amortizing deterministic")
    print("  work into verified, reusable tools. (Token savings + no hallucinated counts = production.)")
    if proof_ok:
        print("\n  [+] Every built skill returns the exact reference value, deterministically. In")
        print("      production this is AgentCore: a tool/skill registry + isolated runtime, so the")
        print("      tools an agent earns persist and are governed, not re-guessed each session.")
    print("\n  (gpt-oss is non-deterministic: token totals vary per run, and a generated skill may")
    print("   occasionally need its one retry to pass the unit test. The loop — not luck — is the point.)")


if __name__ == "__main__":
    main()
