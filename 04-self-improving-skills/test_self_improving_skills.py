"""
Demo: Self-Improving Skills — Pay the Reasoning Cost Once, Then Run It Free Forever

The vibecoding objection, evolution edition: your AI assistant hands you a travel agent with a
fixed toolset. It's flawless in the demo. Then production sends the same shape of deterministic
work a thousand times — total this itinerary's fares, count the flights over budget, find the
cheapest. A STATIC agent re-derives each answer with chain-of-thought every single time —
burning tokens on every call and staying one arithmetic slip away from a confident wrong total
it cannot verify. A SELF-IMPROVING agent notices the work is deterministic, writes a small
skill, UNIT-TESTS it, banks it, and reuses it — paying the thinking cost once, then running it
for ~free and exactly, forever after. That gap is the difference between a demo and production.

This implements the Memento-Skills pattern (Zhou et al., arXiv:2603.18743): an agent that
creates, tests, and reuses its own skills at inference time — a concrete form of the
self-evolution principle in SAGE (Peng et al., arXiv:2603.15255), with no retraining. NOTE:
this is a single agent improving its own toolkit, not a multi-agent system.

The work is REAL: the agent computes over live flight fares pulled from the Duffel sandbox
(travel_tools.fetch_fares), so the numbers are real and the arithmetic is non-trivial (sums of
fares like 229.92 + 360.67 + 395.14). Ground-truth answers are computed in Python, so they are
always exact.

What's native Strands here (and why it's built this way)
--------------------------------------------------------
- The skill creator uses NATIVE structured output (`structured_output_model=` with a Pydantic
  `Skill` model), so the model returns a validated {name, description, code} object — no
  hand-rolled ```json fence stripping.
- The static agent's answer is read with structured output too (a `NumberAnswer` model), so
  correctness is a numeric compare, not a regex scrape of free text.
- Token usage comes from Strands' real metrics API (result.metrics.accumulated_usage).

Why this contrast is HONEST (the lesson from the other demos: a strong model self-corrects and
erases any gap that depends on it FAILING — so don't build on its failure): a capable model
often gets the arithmetic RIGHT by brute-force reasoning. We don't pretend it can't. We measure
what that costs:
  * MODEL TOKENS (real, from result.metrics.accumulated_usage), and
  * whether the answer is a VERIFIED exact value or an unverifiable hand-computation.
A built-and-tested skill returns the exact reference value with ~zero model tokens and proves
it on a unit test; re-reasoning costs tokens every time and can only ever be "probably right."
Run the same workload more than once and the static agent re-pays in full while the evolving
agent's marginal cost is ~0.

The notebook imports the functions from THIS file and calls them, so the script and notebook
run the exact same code and cannot drift apart.

Model: OpenAI gpt-6-luna by default (OPENAI_API_KEY plus a free DUFFEL_API_KEY). Edit the model
block near the top to switch to Amazon Bedrock.

Agent-written skills never run on your machine: every skill test and execution runs in an
isolated Amazon Bedrock AgentCore Code Interpreter session, so you also need AWS credentials
(AWS_REGION, default us-west-2).

Run: uv run test_self_improving_skills.py
"""

import atexit
import json
import os

from dotenv import load_dotenv

load_dotenv()
os.environ["OTEL_SDK_DISABLED"] = "true"

from bedrock_agentcore.tools import CodeInterpreter
from pydantic import BaseModel, Field
from strands import Agent

# --- Model: OpenAI by default so it runs locally with just an OPENAI_API_KEY (no AWS setup) ---
# Using the OpenAI-compatible interface via the Strands SDK (not direct OpenAI usage)
from strands.models.openai import OpenAIModel

MODEL = OpenAIModel(model_id="gpt-6-luna")  # api_key read from the OPENAI_API_KEY env var

# To run on Amazon Bedrock instead (no OpenAI key; uses your AWS credentials), comment the two
# lines above and uncomment these:
# from strands.models import BedrockModel
# MODEL = BedrockModel(model_id="openai.gpt-oss-120b-1:0", region_name="us-west-2")

if type(MODEL).__name__ == "OpenAIModel" and not os.environ.get("OPENAI_API_KEY"):
    raise ValueError(
        "OPENAI_API_KEY not set. Get a key at https://platform.openai.com/api-keys and add it "
        "to a .env file, or switch to Amazon Bedrock by editing the model block at the top."
    )
if not os.environ.get("DUFFEL_API_KEY"):
    raise ValueError(
        "DUFFEL_API_KEY not set. Create a free sandbox token at https://app.duffel.com "
        "(More -> Developers -> Access tokens) and add it to a .env file."
    )

import travel_tools as T


# --- Structured-output schemas (native Strands structured output) ---

class Skill(BaseModel):
    """A small Python skill authored by the agent. Validated — no manual key checks."""
    name: str = Field(description="snake_case skill name")
    description: str = Field(description="one-line description of what the skill does")
    code: str = Field(description="Python that reads `fares` (a list of floats) and assigns the "
                                  "answer to `result`; basic Python only, no imports, 1-5 lines")


class NumberAnswer(BaseModel):
    """The static agent's answer to a fare-math task — a number, not free text."""
    value: float = Field(description="the exact numeric answer requested")


# Skill library persists and grows. Each entry carries a capability tag we control ("cap"),
# so reuse is matched deterministically, not by fuzzy description text.
SKILL_LIBRARY: list[dict] = []

# Model-written code is untrusted: it runs in an isolated AgentCore Code Interpreter session,
# never in this process. The session stops when Python exits.
AWS_REGION = os.environ.get("AWS_REGION", "us-west-2")
SANDBOX = CodeInterpreter(AWS_REGION)
atexit.register(SANDBOX.stop)


def start_sandbox() -> None:
    """Start the sandbox session with a 1-hour TTL (the SDK default is 15 minutes)."""
    if not SANDBOX.session_id:
        SANDBOX.start(session_timeout_seconds=3600)


def _exec_skill(code: str, fares: list[float]) -> str:
    """Run skill code in the AgentCore Code Interpreter sandbox. Uses ZERO model tokens —
    that is the whole point: once written, a skill runs for free."""
    program = f"fares = {json.dumps(list(fares))}\nresult = None\n{code}\nprint(result)"
    response = SANDBOX.execute_code(program, clear_context=True)
    for event in response["stream"]:
        out = event.get("result", {})
        run = out.get("structuredContent", {})
        if out.get("isError") or run.get("exitCode"):
            raise RuntimeError(run.get("stderr") or "skill failed in the sandbox")
        return run.get("stdout", "").strip()
    raise RuntimeError("no result from the Code Interpreter")


# ============================================================
# Token meter — real usage from Strands' metrics API.
# ============================================================
class Meter:
    def __init__(self):
        self.input_tokens = 0
        self.output_tokens = 0

    def record(self, result):
        try:
            u = result.metrics.accumulated_usage
            self.input_tokens += int(u.get("inputTokens", 0))
            self.output_tokens += int(u.get("outputTokens", 0))
        except Exception as e:
            print(f"   (meter: could not read metrics: {e})")
        return result

    @property
    def total(self):
        return self.input_tokens + self.output_tokens


# ============================================================
# Reference implementations — the ground truth we check against (exact Python).
# ============================================================
def ref_total(fares: list[float]) -> float:
    return round(sum(fares), 2)


def ref_count_over(fares: list[float], threshold: float = 400.0) -> int:
    return sum(1 for f in fares if f > threshold)


def ref_cheapest_total_2(fares: list[float]) -> float:
    return round(sum(sorted(fares)[:2]), 2)


# Real fares captured ONCE from Duffel at setup (so the demo has real, fixed ground truth).
FARES: dict[str, list[float]] = {}


def capture_fares() -> None:
    """Pull real fares from Duffel for three flights (cheapest-first lists)."""
    flights = [("JFK", "CDG", "2026-07-15"), ("CDG", "HND", "2026-07-18"), ("HND", "JFK", "2026-07-25")]
    for o, d, date in flights:
        FARES[f"{o}-{d}"] = T.fetch_fares(o, d, date)
    print("  Captured real Duffel fares (USD, cheapest first):")
    for route, fares in FARES.items():
        print(f"    {route}: {fares}")


def build_tasks() -> list[dict]:
    """Tasks over the real fares. Task 4 shares a cap with task 1 -> it must REUSE, not rebuild."""
    a, b, c = FARES["JFK-CDG"], FARES["CDG-HND"], FARES["HND-JFK"]
    return [
        {"label": "total of all JFK-CDG fares", "fares": a, "cap": "total_fares",
         "skill_desc": "sum all fares in the list and round to 2 decimals",
         "expect": ref_total(a), "test_in": [10.0, 20.5], "test_out": "30.5"},
        {"label": "how many CDG-HND fares over $400", "fares": b, "cap": "count_over_400",
         "skill_desc": "count how many fares in the list are greater than 400",
         "expect": float(ref_count_over(b)), "test_in": [100.0, 500.0, 401.0], "test_out": "2"},
        {"label": "cheapest-two total, HND-JFK", "fares": c, "cap": "cheapest_two_total",
         "skill_desc": "sum the two cheapest fares in the list and round to 2 decimals",
         "expect": ref_cheapest_total_2(c), "test_in": [9.0, 1.0, 5.0], "test_out": "6.0"},
        {"label": "total of all CDG-HND fares (REUSE of total_fares)", "fares": b, "cap": "total_fares",
         "skill_desc": "sum all fares in the list and round to 2 decimals",
         "expect": ref_total(b), "test_in": [10.0, 20.5], "test_out": "30.5"},
    ]


CREATOR_PROMPT = """You are a skill creator. Given a capability, write a small Python skill.
The code must read from the variable `fares` (a list of floats) and assign the answer to the
variable `result`. Basic Python only (NO imports), 1-5 lines.
Example: result = round(sum(fares), 2)"""


def _numbers_equal(a: str, b) -> bool:
    """Compare a skill's string output to an expected number, tolerant of int/float formatting."""
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (ValueError, TypeError):
        return False


def test_skill(code: str, test_input: list[float], expected: str) -> bool:
    """Run the freshly written skill on a tiny known case before trusting it."""
    try:
        return _numbers_equal(_exec_skill(code, test_input).strip(), expected)
    except RuntimeError:  # the skill failed; AWS errors (credentials, IAM) propagate
        return False


def create_skill(task: dict, meter: Meter, attempts: int = 2) -> dict | None:
    """Ask the model to author a skill (native structured output -> validated Skill object),
    then UNIT-TEST it before trusting it. Retries once if the unit test fails."""
    for _ in range(attempts):
        creator = Agent(model=MODEL, tools=[], callback_handler=None, system_prompt=CREATOR_PROMPT)
        result = meter.record(creator(f"Create a skill that does: {task['skill_desc']}",
                                      structured_output_model=Skill))
        skill_obj = result.structured_output
        if skill_obj and test_skill(skill_obj.code, task["test_in"], task["test_out"]):
            return {"name": skill_obj.name, "description": skill_obj.description,
                    "code": skill_obj.code, "cap": task["cap"]}
    return None


def find_skill(cap: str) -> dict | None:
    return next((s for s in SKILL_LIBRARY if s.get("cap") == cap), None)


def _question(task: dict) -> str:
    return (f"{task['skill_desc'].capitalize()}.\nFares (USD): {task['fares']}\n"
            "Return the exact number.")


# ============================================================
# Phase BEFORE: the static agent re-derives every answer with chain-of-thought.
# ============================================================
def run_static(tasks: list[dict]) -> dict:
    print("\n" + "=" * 66 + "\nBEFORE — static agent (fixed toolset, re-reasons every fare math)\n" + "=" * 66)
    SKILL_LIBRARY.clear()
    meter = Meter()
    solved = 0
    for i, task in enumerate(tasks, 1):
        agent = Agent(model=MODEL, tools=[], callback_handler=None,
                      system_prompt="You are an assistant. Compute the exact number requested.")
        result = meter.record(agent(_question(task), structured_output_model=NumberAnswer))
        answer = result.structured_output.value if result.structured_output else None
        ok = answer is not None and abs(answer - task["expect"]) < 1e-6
        solved += ok
        print(f"  Task {i}: {task['label']:<48} -> {'exact' if ok else 'WRONG'} (expected {task['expect']})")
    print(f"\n  solved exactly: {solved}/{len(tasks)}  |  model tokens spent: {meter.total:,}"
          f"  |  skills built: 0  |  reuses: 0")
    print("  Every answer was re-derived by reasoning — even the second total (task 4) paid the full")
    print("  token cost again, and none of it is verifiable: it is only 'probably right'.")
    return {"solved": solved, "tokens": meter.total, "built": 0, "reused": 0, "total": len(tasks)}


# ============================================================
# Phase AFTER: the evolving agent builds + unit-tests a skill once, then reuses it for free.
# ============================================================
def run_evolving(tasks: list[dict]) -> dict:
    print("\n" + "=" * 66 + "\nAFTER — evolving agent (writes + tests + reuses its own skills)\n" + "=" * 66)
    start_sandbox()
    SKILL_LIBRARY.clear()
    meter = Meter()
    solved = built = reused = 0
    for i, task in enumerate(tasks, 1):
        existing = find_skill(task["cap"])
        if existing:
            ans = _exec_skill(existing["code"], task["fares"])  # sandboxed code: 0 model tokens
            reused += 1
            note = f"REUSED '{existing['name']}' (0 model tokens)"
        else:
            skill = create_skill(task, meter)
            if not skill:
                print(f"  Task {i}: {task['label']:<48} -> skill failed its unit test (skipped)")
                continue
            SKILL_LIBRARY.append(skill)
            built += 1
            ans = _exec_skill(skill["code"], task["fares"])  # run the new, tested tool
            note = f"built + unit-tested '{skill['name']}' (library now {len(SKILL_LIBRARY)})"
        ok = _numbers_equal(ans, task["expect"])
        solved += ok
        print(f"  Task {i}: {task['label']:<48} -> {'exact' if ok else 'WRONG'} | {note}")
    print(f"\n  solved exactly: {solved}/{len(tasks)}  |  model tokens spent: {meter.total:,}"
          f"  |  skills built: {built}  |  reuses: {reused}")
    print("  Tokens were spent ONCE to author + test each skill; executions (and the task-4 reuse)")
    print("  cost zero model tokens and return the exact, verified value every time.")
    return {"solved": solved, "tokens": meter.total, "built": built, "reused": reused,
            "total": len(tasks), "library": len(SKILL_LIBRARY)}


def proof_skills_are_exact(tasks: list[dict]) -> bool:
    """Deterministic backstop: the built skills return the EXACT reference value on every task,
    independent of the model's mood on any given run."""
    print("\n  Deterministic check — each built skill returns the EXACT reference value:")
    all_ok = True
    for task in tasks:
        skill = find_skill(task["cap"])
        if not skill:
            print(f"    [x] no skill for {task['cap']}"); all_ok = False; continue
        ans = _exec_skill(skill["code"], task["fares"]).strip()
        ok = _numbers_equal(ans, task["expect"])
        all_ok &= ok
        print(f"    [{'+' if ok else 'x'}] {task['cap']:<18} -> {ans}  (expected {task['expect']})")
    return all_ok


def main():
    print("=" * 66 + "\nSELF-IMPROVING SKILLS — pay the reasoning cost once, run it free forever\n" + "=" * 66)
    print("Pattern: Memento-Skills (arXiv:2603.18743), a concrete form of SAGE self-evolution (arXiv:2603.15255)")
    print("Same model, same tasks, REAL Duffel fares. Metric: tokens + whether the answer is VERIFIED.\n")

    start_sandbox()  # fail on missing AWS access before spending model tokens
    capture_fares()
    tasks = build_tasks()

    static = run_static(tasks)
    evolving = run_evolving(tasks)
    proof_ok = proof_skills_are_exact(tasks)

    print(f"\n{'=' * 66}\nCOMPARISON (real numbers from this run)\n{'=' * 66}")
    print(f"\n  {'metric':<32}{'static':>11}{'evolving':>11}")
    print(f"  {'-'*32}{'-'*11:>11}{'-'*11:>11}")
    print(f"  {'tasks solved exactly':<32}{str(static['solved'])+'/'+str(static['total']):>11}{str(evolving['solved'])+'/'+str(evolving['total']):>11}")
    print(f"  {'model tokens spent':<32}{static['tokens']:>11,}{evolving['tokens']:>11,}")
    print(f"  {'skills built (reusable)':<32}{0:>11}{evolving['built']:>11}")
    print(f"  {'skills reused (0-token calls)':<32}{0:>11}{evolving['reused']:>11}")
    print(f"  {'answers that are VERIFIED':<32}{'0/'+str(static['total']):>11}{str(evolving['solved'])+'/'+str(evolving['total']):>11}")

    print(f"\n{'=' * 66}\nWHY THIS MATTERS\n{'=' * 66}")
    print("  This is not a faked failure. Measured on the earlier default model (not re-measured on gpt-6-luna), that model handled the SHORT")
    print("  ops fine (counting fares over $400, summing the two cheapest) but MISSES the long sums —")
    print("  totalling six real fares with decimals is wrong run after run (often by hundreds of")
    print("  dollars), and it cannot tell, so it reports a confident, unverifiable total. The evolving")
    print("  agent pays to author + UNIT-TEST a skill once, then every call is pure Python: zero model")
    print("  tokens, exact, and proven — including the task-4 reuse that cost nothing.")
    print("\n  Now imagine production: this fare math recurs thousands of times. The static agent re-pays")
    print("  the reasoning tax on each occurrence and may keep missing the hard sums; the evolving agent")
    print("  already banked the tools — its marginal cost is ~0 and its answers stay exact. Evolution")
    print("  here is the ARCHITECTURE amortizing deterministic work into verified, reusable tools.")
    if proof_ok:
        print("\n  [+] Every built skill returns the exact reference value, deterministically, and ran in")
        print("      an isolated AgentCore Code Interpreter session, never on this machine.")
    print("\n  (gpt-6-luna is non-deterministic: token totals vary per run, and a generated skill may")
    print("   occasionally need its one retry to pass the unit test. The loop — not luck — is the point.)")


if __name__ == "__main__":
    main()
