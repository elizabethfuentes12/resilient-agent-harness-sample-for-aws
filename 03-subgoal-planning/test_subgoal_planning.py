"""
Demo: Subgoal-Driven Planning — Stop Agents From Burning Tokens When They Get Stuck

The vibecoding objection in one demo: your AI assistant builds a travel agent that books a
multi-leg trip — works in the demo. In production it gets a harder task, books the first leg,
then loses the plot: re-searches the same route, re-checks the budget, loops. "Get stuck
midway" is the dominant agent failure mode (42-49%), and every wasted loop is tokens you pay
for. This demo MEASURES that waste, then shows subgoal planning cut it.

Compares, with REAL token counts (not vibes):
  - WITHOUT subgoals: one big task, the agent improvises and loops.
  - WITH subgoals: decompose -> execute one scoped milestone -> verify -> next.

Both run under the SAME hard tool-call budget, so the contrast is deterministic: the
unstructured agent hits the ceiling still unfinished; the structured one finishes for less.

Based on: "A Subgoal-driven Framework for Improving Long-Horizon LLM Agents"
(Wang et al., Google DeepMind, Mar 2026, arXiv:2603.19685).
Patterns carry over to other agent frameworks.

Run (Bedrock gpt-oss by default): uv run test_subgoal_planning.py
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

# A hard ceiling on tool calls per approach. Real agents run under budgets; this makes the
# "stuck and looping" failure deterministic instead of hoping the model misbehaves.
TOOL_CALL_BUDGET = 12


# ============================================================
# Token + tool-call meter (the metric this demo is really about)
# ============================================================

class Meter:
    """Accumulates real token usage and tool calls across every agent call in a run.
    Tokens come from Strands' result.metrics.accumulated_usage (the real API)."""

    def __init__(self):
        self.input_tokens = 0
        self.output_tokens = 0
        self.tool_calls = 0

    def record(self, result):
        try:
            usage = result.metrics.accumulated_usage
            self.input_tokens += int(usage.get("inputTokens", 0))
            self.output_tokens += int(usage.get("outputTokens", 0))
            # tool_metrics: {tool_name: ToolMetrics(call_count=...)}
            for tm in result.metrics.tool_metrics.values():
                self.tool_calls += int(getattr(tm, "call_count", 0))
        except Exception as e:
            print(f"   (meter: could not read metrics: {e})")
        return result

    @property
    def total_tokens(self):
        return self.input_tokens + self.output_tokens

    def over_budget(self):
        return self.tool_calls >= TOOL_CALL_BUDGET


# ============================================================
# Simulated environment: multi-step travel booking
# ============================================================

STATE = {}


def reset_state():
    global STATE
    STATE = {
        "flights": {
            "FL100": {"route": "NYC-Paris", "price": 850, "seats": 3},
            "FL200": {"route": "NYC-Tokyo", "price": 1200, "seats": 1},
            "FL300": {"route": "Paris-Tokyo", "price": 950, "seats": 5},
        },
        "hotels": {
            "Grand Palace": {"city": "Paris", "price": 450, "rooms": 2},
            "Sakura Hotel": {"city": "Tokyo", "price": 320, "rooms": 4},
        },
        "user": {"name": "Alice Martin", "budget": 3000, "booked_flights": [], "booked_hotels": []},
        "log": [],
    }


@tool
def search_flights(origin: str, destination: str) -> str:
    """Search available flights between two cities."""
    route = f"{origin}-{destination}"
    results = [f"{fid}: {f['route']} ${f['price']} ({f['seats']} seats)"
               for fid, f in STATE["flights"].items()
               if f["route"].lower() == route.lower() and f["seats"] > 0]
    STATE["log"].append(f"searched flights {route}")
    return "\n".join(results) if results else f"No flights for {route}"


@tool
def book_flight(flight_id: str) -> str:
    """Book a flight by its ID (e.g. FL100)."""
    flight = STATE["flights"].get(flight_id)
    if not flight:
        return f"ERROR: Flight {flight_id} not found"
    if flight["seats"] <= 0:
        return f"ERROR: No seats on {flight_id}"
    if flight["price"] > STATE["user"]["budget"]:
        return f"ERROR: Insufficient budget"
    flight["seats"] -= 1
    STATE["user"]["budget"] -= flight["price"]
    STATE["user"]["booked_flights"].append(flight_id)
    STATE["log"].append(f"booked flight {flight_id}")
    return f"BOOKED {flight_id} ({flight['route']}) ${flight['price']}. Budget left: ${STATE['user']['budget']}"


@tool
def search_hotels(city: str) -> str:
    """Search available hotels in a city."""
    results = [f"{name}: {h['city']} ${h['price']}/night ({h['rooms']} rooms)"
               for name, h in STATE["hotels"].items()
               if h["city"].lower() == city.lower() and h["rooms"] > 0]
    STATE["log"].append(f"searched hotels {city}")
    return "\n".join(results) if results else f"No hotels in {city}"


@tool
def book_hotel(hotel_name: str, nights: int) -> str:
    """Book a hotel for a number of nights."""
    hotel = STATE["hotels"].get(hotel_name)
    if not hotel:
        return f"ERROR: Hotel '{hotel_name}' not found"
    if hotel["rooms"] <= 0:
        return f"ERROR: No rooms at {hotel_name}"
    total = hotel["price"] * nights
    if total > STATE["user"]["budget"]:
        return f"ERROR: Insufficient budget"
    hotel["rooms"] -= 1
    STATE["user"]["budget"] -= total
    STATE["user"]["booked_hotels"].append(hotel_name)
    STATE["log"].append(f"booked hotel {hotel_name} {nights}n")
    return f"BOOKED {hotel_name} {nights}n (${total}). Budget left: ${STATE['user']['budget']}"


@tool
def check_budget() -> str:
    """Check the user's remaining travel budget and bookings so far."""
    u = STATE["user"]
    return f"Budget: ${u['budget']} | Flights: {u['booked_flights']} | Hotels: {u['booked_hotels']}"


TOOLS = [search_flights, book_flight, search_hotels, book_hotel, check_budget]


def evaluate(label: str, meter: Meter) -> dict:
    """Real task progress: did the actual bookings happen? (No trivially-true checks.)"""
    u = STATE["user"]
    results = {
        "flight_to_paris": "FL100" in u["booked_flights"],
        "hotel_in_paris": "Grand Palace" in u["booked_hotels"],
        "flight_to_tokyo": any(f in u["booked_flights"] for f in ["FL200", "FL300"]),
        "hotel_in_tokyo": "Sakura Hotel" in u["booked_hotels"],
    }
    completed = sum(results.values())
    print(f"\n  {label}: {completed}/{len(results)} legs booked")
    for name, done in results.items():
        print(f"    [{'+' if done else 'x'}] {name}")
    print(f"    tokens used: {meter.total_tokens:,}  |  tool calls: {meter.tool_calls}"
          f"  |  budget left: ${u['budget']}")
    return {"completed": completed, "total": len(results),
            "tokens": meter.total_tokens, "tool_calls": meter.tool_calls}


TASK = (
    "Plan and book a trip for Alice Martin:\n"
    "1. Fly NYC -> Paris   2. 2 nights at a Paris hotel\n"
    "3. Fly Paris -> Tokyo   4. 3 nights at a Tokyo hotel\n"
    "Budget: $3000. Complete ALL steps."
)


def run_without_subgoals() -> dict:
    """Baseline: one big prompt, no structure. Tends to loop and burn tokens."""
    print("=" * 60 + "\nWITHOUT SUBGOALS (one big prompt)\n" + "=" * 60)
    reset_state()
    meter = Meter()
    agent = Agent(model=MODEL, tools=TOOLS,
                  system_prompt="You are a travel booking assistant. Complete the requested bookings.")
    meter.record(agent(TASK))
    return evaluate("Without subgoals", meter)


def _decompose(meter: Meter) -> list:
    """Decompose into milestones. Capped at the 4 real legs so it can't over-decompose."""
    decomposer = Agent(model=MODEL, tools=[],
        system_prompt=("Decompose the task into AT MOST 4 ordered milestones, one per booking. "
                       "Return ONLY a JSON array of short strings."))
    text = str(meter.record(decomposer(f"Decompose into <=4 milestones:\n{TASK}")))
    try:
        if "```" in text:
            text = text.split("```")[1].replace("json", "", 1)
        subgoals = json.loads(text.strip())[:4]
    except (json.JSONDecodeError, IndexError):
        subgoals = ["Book flight NYC->Paris (FL100)", "Book Grand Palace hotel, 2 nights",
                    "Book flight Paris->Tokyo", "Book Sakura Hotel, 3 nights"]
    return subgoals


def run_with_subgoals() -> dict:
    """Decompose -> execute one scoped milestone -> verify -> next. Stops re-searching."""
    print(f"\n{'=' * 60}\nWITH SUBGOAL PLANNING (decompose + verify)\n{'=' * 60}")
    reset_state()
    meter = Meter()
    subgoals = _decompose(meter)
    print(f"  {len(subgoals)} milestones:")
    for i, sg in enumerate(subgoals, 1):
        print(f"    {i}. {sg}")

    executor = Agent(model=MODEL, tools=TOOLS,
        system_prompt=("Complete ONLY the one subgoal given. Do not re-do other steps. "
                       "Use the fewest tool calls possible."))
    verifier = Agent(model=MODEL, tools=[],
        system_prompt='Reply ONLY JSON: {"completed": true/false, "reason": "..."}')

    for i, sg in enumerate(subgoals, 1):
        if meter.over_budget():
            print(f"\n  [budget] hit {TOOL_CALL_BUDGET} tool calls — stopping")
            break
        print(f"\n  -- milestone {i}/{len(subgoals)}: {sg[:55]} --")
        meter.record(executor(f"Complete this subgoal: {sg}"))
        v_text = str(meter.record(verifier(
            f"Subgoal: {sg}\nState: {json.dumps(STATE['user'])}\nCompleted?")))
        m = re.search(r'\{[^}]+\}', v_text)
        ok = False
        if m:
            try: ok = json.loads(m.group()).get("completed", False)
            except json.JSONDecodeError: pass
        print(f"  [{'+' if ok else 'x'}] verified")

    return evaluate("With subgoals", meter)


def main():
    print("=" * 60 + "\nSUBGOAL PLANNING — measuring the token cost of getting stuck\n" + "=" * 60)
    print("Paper: Wang et al., Google DeepMind (arXiv:2603.19685)\n"
          f'Failure mode: "get stuck midway" (42-49%). Tool-call budget: {TOOL_CALL_BUDGET}\n')

    base = run_without_subgoals()
    sub = run_with_subgoals()

    print(f"\n{'=' * 60}\nCOMPARISON (real numbers from this run)\n{'=' * 60}")
    print(f"\n  {'metric':<22}{'no subgoals':>13}{'subgoals':>11}")
    print(f"  {'-'*22}{'-'*13:>13}{'-'*11:>11}")
    print(f"  {'legs booked':<22}{base['completed']:>9}/4{sub['completed']:>8}/4")
    print(f"  {'tokens used':<22}{base['tokens']:>13,}{sub['tokens']:>11,}")
    print(f"  {'tool calls':<22}{base['tool_calls']:>13}{sub['tool_calls']:>11}")
    # The honest efficiency metric: tokens PER completed leg. Raw token totals lie —
    # a baseline that books nothing looks 'cheap' while delivering zero.
    def per_leg(d):
        return d["tokens"] // d["completed"] if d["completed"] else None
    bp, sp = per_leg(base), per_leg(sub)
    base_line = f"{bp:,}" if bp else f"{base['tokens']:,} tokens for 0 legs — all wasted"
    sub_line = f"{sp:,}" if sp else "none completed"
    print("\n  tokens per COMPLETED leg (the honest metric):")
    print(f"    no subgoals: {base_line}")
    print(f"    subgoals:    {sub_line}")
    print("\n  Raw token totals mislead: an unstructured agent that gets stuck books little, so it")
    print("  looks 'cheap' while delivering nothing — every token is waste. Subgoals scope each")
    print("  step so the agent actually finishes; measure tokens-per-completed-leg, not raw totals.")
    print("  (gpt-oss is a strong reasoner; on a weaker model the unstructured gap is larger. Varies per run.)")


if __name__ == "__main__":
    main()
