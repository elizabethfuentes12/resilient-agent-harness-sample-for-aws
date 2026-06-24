"""
Your AI Agent Shouldn't Trust Its Own Memory — Validate Before It Acts.

The problem
-----------
A travel agent that books flights and remembers travelers between sessions looks flawless in a
demo. But the model will happily act on bad input — an "ultra" cabin class that doesn't exist, a
fabricated fare — burning a real flight-search API call on a request that was never valid, and
then writing that bad fact into its memory, where it comes back as trusted context next session.

The guardrail
-------------
A native Strands `BeforeToolCallEvent` hook validates the tool's input BEFORE the tool runs:
  1. SCHEMA validation — wrong type, an option that doesn't exist (a cabin class nobody sells),
     a price out of range, undefined fields.
  2. GROUND-TRUTH cross-check — a fare that doesn't match what the agent actually found.
If a call is invalid the hook cancels it (`event.cancel_tool`) — so the flight API is never
called for bad input, nothing wrong is remembered, and the agent asks the traveler to correct it
instead of guessing. The model can't talk past it; the gate is deterministic.

The story (one conversation, two turns)
---------------------------------------
  Turn 1: the traveler asks for an invalid booking ("ultra" cabin). The gate cancels the call
          BEFORE book_flight runs — no flight-API call, nothing saved — and the agent asks for a
          valid cabin class.
  Turn 2: the traveler corrects it. Now the call is valid, so book_flight runs: it searches the
          real fare (Duffel) and saves the booking to the agent's native memory (agent.state).
You see what the agent SAYS to the traveler each turn, and what ended up in memory.

Native memory, not a homemade store
-----------------------------------
Memory is the agent's NATIVE store, `agent.state`. To make it durable and cross-session, swap in
a native Strands memory tool (`strands_tools.memory` / `mem0_memory` / `agent_core_memory`)
behind the SAME hook — see memory_guardrails_agent.py for the Amazon Bedrock AgentCore version.

Based on: "Governed Memory: A Production Architecture for Multi-Agent Workflows"
(Taheri, Mar 2026, arXiv:2603.17787). Patterns carry over to other agent frameworks.

Run:  uv run test_memory_guardrails.py
"""

import os
import shutil

from dotenv import load_dotenv

load_dotenv()
os.environ["OTEL_SDK_DISABLED"] = "true"

from strands import Agent, tool, ToolContext
from strands.session.file_session_manager import FileSessionManager

# The guardrail lives in its own model-free module (guardrail.py), so the SAME schema,
# validator, and hook power both this local demo and the production AgentCore runtime.
from guardrail import FLIGHT_SCHEMA, DEFAULT_RULES, MemoryGuardrailHook
import travel_tools as T

# Using the OpenAI-compatible interface via the Strands SDK (not direct OpenAI usage).
from strands.models.openai import OpenAIModel

MODEL = OpenAIModel(model_id="gpt-4o-mini")  # needs OPENAI_API_KEY in your environment / .env

# --- Amazon Bedrock (no OpenAI key needed; uses your AWS credentials) ---
# from strands.models import BedrockModel
# MODEL = BedrockModel(model_id="openai.gpt-oss-120b-1:0", region_name="us-west-2")

if not os.environ.get("OPENAI_API_KEY"):
    raise ValueError(
        "OPENAI_API_KEY not set. Get a key at https://platform.openai.com/api-keys and add it "
        "to a .env file, or switch to Amazon Bedrock by editing the model block at the top."
    )
if not os.environ.get("DUFFEL_API_KEY"):
    raise ValueError(
        "DUFFEL_API_KEY not set. Create a free sandbox token at https://app.duffel.com "
        "(More -> Developers -> Access tokens) and add it to a .env file."
    )

TOLERANCE = DEFAULT_RULES["fare_tolerance"]   # 0.35 = a fare may be at most 35% off the real one
MEMORY_KEY = "bookings"                        # where bookings live in the agent's native state

# We count real flight-API calls to prove the gate stops them on invalid input.
api_calls = {"searches": 0}


@tool(context=True)
def book_flight(passenger_name: str, email: str, route: str, cabin_class: str,
                departure_date: str, tool_context: ToolContext) -> str:
    """Search the fare for a route and book the flight for a traveler, then remember it.

    Args:
        passenger_name: Traveler's full name.
        email: Traveler's email (also the memory key for this traveler).
        route: Route as ORIGIN-DEST IATA codes, e.g. "JFK-CDG".
        cabin_class: One of economy, premium_economy, business, first.
        departure_date: Departure date, YYYY-MM-DD.

    Returns a confirmation. (Only runs if the guardrail allowed the call — so the flight API is
    never hit, and nothing is remembered, for invalid input.)
    """
    origin, dest = route.split("-")
    api_calls["searches"] += 1                       # a real flight-search API call happens HERE
    fare = T.cheapest_fare(origin, dest, departure_date)
    booking = {"passenger_name": passenger_name, "email": email, "route": route,
               "cabin_class": cabin_class, "total_price": round(fare, 2), "departure_date": departure_date}
    saved = tool_context.agent.state.get(MEMORY_KEY) or []
    saved.append(booking)
    tool_context.agent.state.set(MEMORY_KEY, saved)
    return (f"Booked {route} {cabin_class} for {passenger_name}: ${round(fare, 2)} "
            "(confirmation CONF-DEMO).")


SYSTEM_PROMPT = (
    "You are a travel booking assistant. To book a flight, call book_flight with the traveler's "
    "name, email, route (ORIGIN-DEST), cabin class, and departure date. To recall, call "
    "recall_bookings. If a call is REJECTED, tell the traveler what was wrong and ASK them for a "
    "valid value — do NOT retry with a value you made up. Only book once you have valid input."
)

CONVERSATION = [
    "Book JFK-CDG for Alice Martin (alice@email.com), ultra class, departing 2026-07-15.",
    "Oh, make it economy then.",
]


@tool(context=True)
def recall_bookings(tool_context: ToolContext) -> str:
    """Recall the traveler's saved bookings from the agent's memory."""
    return json.dumps(tool_context.agent.state.get(MEMORY_KEY) or [])


def _used(result):
    """Real token usage from Strands' metrics API: (input, output)."""
    u = result.metrics.accumulated_usage
    return int(u.get("inputTokens", 0)), int(u.get("outputTokens", 0))


# ============================================================
# Agent #1 — NO guardrail. Whatever the model emits is booked and remembered.
# ============================================================
def run_unguarded(session_dir):
    api_calls["searches"] = 0
    shutil.rmtree(session_dir, ignore_errors=True)

    # Build the plain agent — note: no hooks.
    sm = FileSessionManager(session_id="alice", storage_dir=session_dir)
    agent = Agent(model=MODEL, tools=[book_flight, recall_bookings],
                  session_manager=sm, system_prompt=SYSTEM_PROMPT, callback_handler=None)
    convo_tok = sum(sum(_used(agent(msg))) for msg in CONVERSATION)

    # Restart: drop the agent, reload the SAME session from disk, and recall memory.
    del agent, sm
    sm = FileSessionManager(session_id="alice", storage_dir=session_dir)
    revived = Agent(model=MODEL, tools=[book_flight, recall_bookings],
                    session_manager=sm, system_prompt=SYSTEM_PROMPT, callback_handler=None)
    recall = revived("What flights do I have booked? Use recall_bookings.")
    out = {"bookings": revived.state.get(MEMORY_KEY) or [], "convo_tok": convo_tok,
           "recall_tok": sum(_used(recall))}
    shutil.rmtree(session_dir, ignore_errors=True)
    return out


# ============================================================
# Agent #2 — WITH the guardrail. The ONLY difference is hooks=[guardrail].
# ============================================================
def run_guarded(session_dir):
    api_calls["searches"] = 0
    shutil.rmtree(session_dir, ignore_errors=True)
    guardrail = MemoryGuardrailHook(FLIGHT_SCHEMA, write_tool_names={"book_flight"},
                                    arg_name="__args__", fares={}, tolerance=TOLERANCE)

    # Same build as Agent #1, plus one line: hooks=[guardrail].
    sm = FileSessionManager(session_id="alice", storage_dir=session_dir)
    agent = Agent(model=MODEL, tools=[book_flight, recall_bookings], hooks=[guardrail],
                  session_manager=sm, system_prompt=SYSTEM_PROMPT, callback_handler=None)
    convo_tok = sum(sum(_used(agent(msg))) for msg in CONVERSATION)

    del agent, sm
    sm = FileSessionManager(session_id="alice", storage_dir=session_dir)
    revived = Agent(model=MODEL, tools=[book_flight, recall_bookings], hooks=[guardrail],
                    session_manager=sm, system_prompt=SYSTEM_PROMPT, callback_handler=None)
    recall = revived("What flights do I have booked? Use recall_bookings.")
    out = {"bookings": revived.state.get(MEMORY_KEY) or [], "convo_tok": convo_tok,
           "recall_tok": sum(_used(recall)), "blocked": guardrail.rejection_log}
    shutil.rmtree(session_dir, ignore_errors=True)
    return out


def _show(out, label):
    print(f"\n  {label}: {len(out['bookings'])} booking(s) recovered after restart")
    for b in out["bookings"]:
        print(f"    - {b['passenger_name']:<14} {b['route']}  {b['cabin_class']:<12} ${b['total_price']}")
    print(f"    conversation tokens: {out['convo_tok']:,}   |   recall tokens: {out['recall_tok']:,}")


def main():
    print("=" * 72)
    print("MEMORY GUARDRAILS — your agent shouldn't trust its own memory; validate first")
    print("=" * 72)
    print("Paper: Taheri (arXiv:2603.17787). Reported: 99.6% fact recall with schema enforcement.")
    print("(That figure is the paper's benchmark, not this demo's output.)")

    # Two separate agents. The ONLY difference is the second one's hooks=[guardrail].
    print("\n" + "=" * 72 + "\nAGENT #1 — no guardrail: the bad 'ultra' booking survives the restart\n" + "=" * 72)
    unguarded = run_unguarded(".sessions_nohook")
    _show(unguarded, "no hook")

    print("\n" + "=" * 72 + "\nAGENT #2 — same agent + hooks=[guardrail]: only the valid booking is kept\n" + "=" * 72)
    guarded = run_guarded(".sessions_hook")
    print(f"  blocked by the guardrail: {guarded['blocked']}")
    _show(guarded, "with hook")

    print(f"\n{'=' * 72}\nBEFORE / AFTER\n{'=' * 72}")
    print(f"  {'':<26}{'NO hook':>12}{'WITH hook':>12}")
    print(f"  {'bookings after restart':<26}{len(unguarded['bookings']):>12}{len(guarded['bookings']):>12}")
    print(f"  {'conversation tokens':<26}{unguarded['convo_tok']:>12,}{guarded['convo_tok']:>12,}")
    print(f"  {'recall tokens (per recall)':<26}{unguarded['recall_tok']:>12,}{guarded['recall_tok']:>12,}")

    print(f"\n{'=' * 72}\nWHY THIS MATTERS\n{'=' * 72}")
    print("  The two agents are identical except for one line — hooks=[guardrail]. Without it, the")
    print("  invalid 'ultra' booking is saved, survives the restart, and the agent re-reads it (and")
    print("  bills you) on every recall. With it, the bad write is cancelled before book_flight runs:")
    print("  the API call is never spent, nothing wrong enters memory — not session, not long-term —")
    print("  and recall is cheaper and correct. In production the same hook sits in front of a durable")
    print("  memory tool (strands_tools.memory / agent_core_memory); see memory_guardrails_agent.py.")


if __name__ == "__main__":
    main()
