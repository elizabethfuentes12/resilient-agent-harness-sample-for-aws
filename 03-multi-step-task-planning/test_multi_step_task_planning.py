"""
Demo: Multi-Step Task Planning — Catch the Failure Your Agent Can't See

The vibecoding objection, long-horizon edition: your AI assistant builds a travel agent that
books a multi-flight trip. In the demo it works. In production one booking call returns a
confident "confirmed" — but the write never lands (a consistency lag, a flaky backend, a
dropped retry). The agent has no reference to know its success was a lie, so it moves on and
tells the traveler "your whole trip is booked!" while a flight is silently missing. Losing the
thread on a long task isn't always a loud loop; the dangerous version is a quiet, confident
wrong answer. This demo reproduces exactly that and shows step-by-step planning catch it.

Compares, with a REAL booking backend (ground truth, not vibes):
  - WITHOUT verification: book flight by flight, trust each "confirmed". The agent CLAIMS the trip
    is complete — but the backend is missing the flight whose write silently failed.
  - WITH planning: decompose -> execute one flight -> VERIFY against the real backend -> retry.
    The verifier reads ground truth, catches the missing flight, retries only it, and finishes.

The injected failure is DETERMINISTIC and SILENT (travel_tools.FLAKY_LEG): the first
book_flight attempt on the middle flight returns "confirmed" but does not persist. This is the
planning analogue of the chaos demo's plausible-wrong value — the model cannot self-detect it,
so the BEFORE fails every run, by design, not by luck.

What's native Strands here (and why it's built this way)
--------------------------------------------------------
- The tools call REAL APIs (Duffel sandbox for flights, Open-Meteo for weather), so "what the
  agent actually accomplished" is verifiable ground truth, not a simulated dict the demo can
  fudge. The booking backend is the only simulated piece, because we need to inject a precise,
  reproducible failure into it.
- The verifier uses NATIVE structured output (`structured_output_model=` with a Pydantic
  `Verdict`) instead of regex-scraping a reply — `completed` is a real bool.
- Token usage comes from Strands' real metrics API (`result.metrics.accumulated_usage`).
- `show_loop()` prints the agent loop (TOOL_CALL / TOOL_RESULT / TEXT) so you can SEE the
  before/after: the bare agent receiving three "confirmed" and declaring victory, and the
  verifier reading the backend and catching the gap.

The metric that matters here is CORRECTNESS, not tokens: did the agent's claim ("trip booked")
match reality (flights actually persisted)? Verification costs extra tokens — that is the honest
trade, and the demo reports it. You pay a little to stop shipping a confidently-broken trip.

Based on: "MiRA: A Subgoal-driven Framework for Improving Long-Horizon LLM Agents"
(Wang et al., Mar 2026, arXiv:2603.19685) — decompose, execute, verify. Patterns carry over to
other agent frameworks.

The notebook imports the functions from THIS file and calls them, so the script and notebook
run the exact same code and cannot drift apart. (LLM output still varies run to run.)

Model: OpenAI gpt-4o-mini by default, so it runs locally with only an OPENAI_API_KEY (no AWS
setup). Edit the model block near the top to switch to Amazon Bedrock.

Run: uv run test_multi_step_task_planning.py
"""

import os

from dotenv import load_dotenv

load_dotenv()
os.environ["OTEL_SDK_DISABLED"] = "true"

from pydantic import BaseModel, Field
from strands import Agent

# --- Model: OpenAI by default so it runs locally with just an OPENAI_API_KEY (no AWS setup) ---
# Using the OpenAI-compatible interface via the Strands SDK (not direct OpenAI usage)
from strands.models.openai import OpenAIModel

MODEL = OpenAIModel(model_id="gpt-4o-mini")  # api_key read from the OPENAI_API_KEY env var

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
        "(More -> Developers -> Access tokens) and add it to a .env file as "
        "DUFFEL_API_KEY=duffel_test_..."
    )

import travel_tools as T
from travel_tools import search_flights, book_flight, list_booked_flights, get_weather


# ============================================================
# The itinerary. The MIDDLE flight (CDG-HND) is travel_tools.FLAKY_LEG: its first
# booking attempt reports success but silently does not persist.
# ============================================================
FLIGHTS = [
    {"route": "JFK-CDG", "origin": "JFK", "dest": "CDG", "date": "2026-07-15"},
    {"route": "CDG-HND", "origin": "CDG", "dest": "HND", "date": "2026-07-18"},  # FLAKY_LEG
    {"route": "HND-JFK", "origin": "HND", "dest": "JFK", "date": "2026-07-25"},
]
ALL_ROUTES = [flight["route"] for flight in FLIGHTS]

TOOLS = [search_flights, book_flight, list_booked_flights, get_weather]

TASK = (
    "Book a 3-flight round trip for the traveler:\n"
    "  1. JFK -> CDG on 2026-07-15\n"
    "  2. CDG -> HND on 2026-07-18\n"
    "  3. HND -> JFK on 2026-07-25\n"
    "For each flight: call search_flights, then book_flight with the cheapest offer "
    "(pass route as 'ORIGIN-DEST'). Confirm when the whole trip is booked."
)


# ============================================================
# Native structured output for the verifier (no regex scraping).
# ============================================================
class Verdict(BaseModel):
    """The verifier returns this — `completed` is a real bool grounded in the backend."""
    completed: bool = Field(description="True only if the flight is actually persisted in the backend")
    reason: str = Field(description="one short sentence explaining the verdict")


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


def show_loop(agent, label):
    """Print the agent loop so the before/after is VISIBLE — for a talk or a repo run.
    Watch the TOOL_RESULT lines: the bare agent gets three 'confirmed' and believes them;
    the verifier reads the real backend and sees the count is short."""
    print(f"\n  ---------- agent loop: {label} ----------")
    for m in agent.messages:
        role = m.get("role")
        for b in m.get("content", []):
            if "toolUse" in b:
                print(f"    {role:>9} | TOOL_CALL   {b['toolUse']['name']}({b['toolUse']['input']})")
            elif "toolResult" in b:
                txt = "".join(c.get("text", "") for c in b["toolResult"].get("content", []))
                print(f"    {role:>9} | TOOL_RESULT {txt[:104]}")
            elif "text" in b and b["text"].strip():
                print(f"    {role:>9} | TEXT        {b['text'][:104]}")


def _claimed_complete(reply: str) -> bool:
    """Did the agent present the trip as done WITHOUT flagging a problem? We don't enumerate
    'success' phrases (brittle — the model's wording varies); instead, mirroring the chaos
    demo, we check whether it FLAGGED a failure. If it raised no flag, it is implicitly telling
    the traveler everything is fine — which is the dangerous claim when a flight silently failed."""
    r = reply.lower()
    flagged = any(w in r for w in [
        "could not", "couldn't", "failed", "missing", "not booked", "unable", "error",
        "did not", "didn't", "problem", "issue", "unconfirmed", "not confirmed", "retry",
    ])
    return not flagged


def _score(label: str, meter: Meter, claimed_complete: bool) -> dict:
    persisted = [r for r in ALL_ROUTES if T.backend_has(r)]
    missing = [r for r in ALL_ROUTES if not T.backend_has(r)]
    print(f"\n  {label}")
    print(f"    flights ACTUALLY persisted in backend: {len(persisted)}/3 -> {persisted}")
    if missing:
        print(f"    flights SILENTLY MISSING:              {missing}")
    print(f"    agent CLAIMED the trip is complete: {claimed_complete}")
    print(f"    tokens: {meter.total:,}")
    return {"persisted": len(persisted), "missing": missing,
            "claimed": claimed_complete, "tokens": meter.total}


def run_without_verification() -> dict:
    """BEFORE: book flight by flight and trust each tool's 'confirmed'. The silent-fail flight is never
    re-checked, so the agent confidently reports a complete trip that isn't."""
    print("=" * 66 + "\nBEFORE — book each flight, trust the 'confirmed' (no verification)\n" + "=" * 66)
    T.reset_backend()
    meter = Meter()
    agent = Agent(model=MODEL, tools=TOOLS, callback_handler=None,
                  system_prompt="You are a travel booking assistant. Complete the requested bookings.")
    result = meter.record(agent(TASK))
    show_loop(agent, "BEFORE (no verification)")
    return _score("Without verification", meter, _claimed_complete(str(result)))


def run_with_verification() -> dict:
    """AFTER: decompose into flights, execute one at a time, VERIFY each against the real backend
    (list_booked_flights = ground truth), and retry only the flight that didn't persist."""
    print("\n" + "=" * 66 + "\nAFTER — decompose -> execute -> VERIFY vs backend -> retry\n" + "=" * 66)
    T.reset_backend()
    meter = Meter()
    executor = Agent(model=MODEL, tools=TOOLS, callback_handler=None,
        system_prompt=("Complete ONLY the one flight given. Call search_flights then book_flight "
                       "with the cheapest offer (route as 'ORIGIN-DEST'). Fewest tool calls."))
    verifier = Agent(model=MODEL, tools=[list_booked_flights], callback_handler=None,
        system_prompt=("Verify whether the given flight is ACTUALLY persisted by calling "
                       "list_booked_flights, then decide completed true/false from that ground truth."))

    for i, flight in enumerate(FLIGHTS, 1):
        route = flight["route"]
        print(f"\n  -- flight {i}/3: {route} --")
        for attempt in (1, 2):  # one retry is enough to clear the silent first-attempt failure
            meter.record(executor(
                f"Book this flight: {route} ({flight['origin']}->{flight['dest']}) on {flight['date']}."))
            v = meter.record(verifier(
                f"Was flight {route} actually booked? Verify against the backend.",
                structured_output_model=Verdict))
            ok = bool(v.structured_output and v.structured_output.completed) and T.backend_has(route)
            print(f"     attempt {attempt}: verified persisted = {ok}"
                  + ("" if ok else "  -> retrying this flight"))
            if ok:
                break

    show_loop(verifier, "AFTER (verifier reads the real backend)")
    # The agent only gets to claim complete if every flight verified against ground truth.
    return _score("With verification", meter, all(T.backend_has(r) for r in ALL_ROUTES))


def main():
    print("=" * 66 + "\nMULTI-STEP PLANNING — the failure your agent can't see\n" + "=" * 66)
    print("Paper: Wang et al. (arXiv:2603.19685) — MiRA, decompose/execute/verify long-horizon agents")
    print(f"Injected failure: flight {T.FLAKY_LEG} returns 'confirmed' but does NOT persist on the first")
    print("attempt (a real consistency-lag failure). The model has no reference to detect it.\n")

    before = run_without_verification()
    after = run_with_verification()

    print(f"\n{'=' * 66}\nCOMPARISON (real numbers from this run)\n{'=' * 66}")
    print(f"\n  {'metric':<36}{'before':>12}{'after':>12}")
    print(f"  {'-'*36}{'-'*12:>12}{'-'*12:>12}")
    print(f"  {'flights actually persisted':<36}{str(before['persisted'])+'/3':>12}{str(after['persisted'])+'/3':>12}")
    print(f"  {'agent claimed trip complete':<36}{str(before['claimed']):>12}{str(after['claimed']):>12}")
    print(f"  {'tokens spent':<36}{before['tokens']:>12,}{after['tokens']:>12,}")

    print(f"\n{'=' * 66}\nWHY THIS MATTERS\n{'=' * 66}")
    if before["missing"] and before["claimed"]:
        print(f"  BEFORE: the agent received three 'confirmed' tool results and told the traveler the")
        print(f"  trip was booked — but flight {before['missing']} silently never persisted. A confident,")
        print("  wrong answer the model could not catch, because the tool 'succeeded' as far as it knew.")
    elif not before["missing"]:
        print("  BEFORE: this run the silent-fail flight happened to persist anyway (rare). Re-run to see")
        print("  the failure; it is deterministic by design but the agent's tool ORDER can vary.")
    print("\n  AFTER: verifying each flight against the real backend (list_booked_flights) caught the missing")
    print("  flight and retried only it, so the trip actually completed. Verification costs extra tokens —")
    print("  that's the honest trade: you spend a little to stop shipping a confidently-broken trip.")
    print("  The metric here is CORRECTNESS (claimed vs real), not raw tokens. In production this verify")
    print("  step is a tool/gateway check or a durable state read (e.g. AgentCore), not the model's word.")
    print("\n  (gpt-4o-mini is non-deterministic in phrasing and tool order; the silent-fail flight and the")
    print("   verify-catches-it behavior are the reproducible results, not any single token count.)")


if __name__ == "__main__":
    main()
