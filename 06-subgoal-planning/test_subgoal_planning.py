"""
Demo: Subgoal-Driven Planning for Long-Horizon Tasks

Shows how decomposing tasks into verifiable milestones prevents agents
from "getting stuck midway" — the dominant failure mode (42-49% of failures).

Compares: agent WITHOUT subgoals vs agent WITH milestone-based planning.

Based on: "A Subgoal-driven Framework for Improving Long-Horizon LLM Agents"
(Wang et al., Google DeepMind, Mar 2026, arXiv:2603.19685)

Similar patterns can be applied in LangGraph, AutoGen, or other agent frameworks.

Run: uv run test_subgoal_planning.py
"""

import json
import os
import re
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
# Simulated environment: multi-step travel booking system
# ============================================================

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
    """Search available flights between two cities.

    Args:
        origin: Departure city.
        destination: Arrival city.
    """
    route = f"{origin}-{destination}"
    results = []
    for fid, f in STATE["flights"].items():
        if f["route"].lower() == route.lower() and f["seats"] > 0:
            results.append(f"{fid}: {f['route']} ${f['price']} ({f['seats']} seats left)")
    STATE["log"].append(f"searched flights {route}")
    return "\n".join(results) if results else f"No flights found for {route}"


@tool
def book_flight(flight_id: str) -> str:
    """Book a flight by its ID.

    Args:
        flight_id: The flight ID to book (e.g. FL100).
    """
    flight = STATE["flights"].get(flight_id)
    if not flight:
        return f"ERROR: Flight {flight_id} not found"
    if flight["seats"] <= 0:
        return f"ERROR: No seats available on {flight_id}"
    if flight["price"] > STATE["user"]["budget"]:
        return f"ERROR: Insufficient budget (${STATE['user']['budget']} < ${flight['price']})"
    flight["seats"] -= 1
    STATE["user"]["budget"] -= flight["price"]
    STATE["user"]["booked_flights"].append(flight_id)
    STATE["log"].append(f"booked flight {flight_id}")
    return f"BOOKED: {flight_id} ({flight['route']}) for ${flight['price']}. Remaining budget: ${STATE['user']['budget']}"


@tool
def search_hotels(city: str) -> str:
    """Search available hotels in a city.

    Args:
        city: City to search hotels in.
    """
    results = []
    for name, h in STATE["hotels"].items():
        if h["city"].lower() == city.lower() and h["rooms"] > 0:
            results.append(f"{name}: {h['city']} ${h['price']}/night ({h['rooms']} rooms)")
    STATE["log"].append(f"searched hotels {city}")
    return "\n".join(results) if results else f"No hotels found in {city}"


@tool
def book_hotel(hotel_name: str, nights: int) -> str:
    """Book a hotel for a number of nights.

    Args:
        hotel_name: Name of the hotel.
        nights: Number of nights.
    """
    hotel = STATE["hotels"].get(hotel_name)
    if not hotel:
        return f"ERROR: Hotel '{hotel_name}' not found"
    if hotel["rooms"] <= 0:
        return f"ERROR: No rooms available at {hotel_name}"
    total = hotel["price"] * nights
    if total > STATE["user"]["budget"]:
        return f"ERROR: Insufficient budget (${STATE['user']['budget']} < ${total})"
    hotel["rooms"] -= 1
    STATE["user"]["budget"] -= total
    STATE["user"]["booked_hotels"].append(hotel_name)
    STATE["log"].append(f"booked hotel {hotel_name} {nights}n")
    return f"BOOKED: {hotel_name} for {nights} nights (${total}). Remaining budget: ${STATE['user']['budget']}"


@tool
def check_budget() -> str:
    """Check the user's remaining travel budget."""
    u = STATE["user"]
    return (
        f"Budget: ${u['budget']} | "
        f"Flights: {u['booked_flights']} | "
        f"Hotels: {u['booked_hotels']}"
    )


def reset_state():
    """Reset booking state for a fresh run."""
    STATE["flights"]["FL100"]["seats"] = 3
    STATE["flights"]["FL200"]["seats"] = 1
    STATE["flights"]["FL300"]["seats"] = 5
    STATE["hotels"]["Grand Palace"]["rooms"] = 2
    STATE["hotels"]["Sakura Hotel"]["rooms"] = 4
    STATE["user"] = {"name": "Alice Martin", "budget": 3000, "booked_flights": [], "booked_hotels": []}
    STATE["log"] = []


def evaluate(label: str) -> dict:
    """Check if the multi-step task was completed correctly."""
    u = STATE["user"]
    results = {
        "flight_to_paris": any("FL100" in f for f in u["booked_flights"]),
        "hotel_in_paris": "Grand Palace" in u["booked_hotels"],
        "flight_to_tokyo": any(f in u["booked_flights"] for f in ["FL200", "FL300"]),
        "hotel_in_tokyo": "Sakura Hotel" in u["booked_hotels"],
        "within_budget": u["budget"] >= 0,
    }
    completed = sum(results.values())
    total = len(results)

    print(f"\n  {label} — Milestones: {completed}/{total}")
    for name, done in results.items():
        icon = "+" if done else "x"
        print(f"    [{icon}] {name}")
    print(f"    Remaining budget: ${u['budget']}")
    print(f"    Actions taken: {len(STATE['log'])}")
    return results


TASK = (
    "Plan and book a trip for Alice Martin:\n"
    "1. Fly from NYC to Paris\n"
    "2. Stay 2 nights at a hotel in Paris\n"
    "3. Then fly from Paris to Tokyo\n"
    "4. Stay 3 nights at a hotel in Tokyo\n"
    "Budget: $3000. Complete ALL steps."
)


def run_without_subgoals():
    """Baseline: single prompt, no milestone tracking."""
    print("=" * 60)
    print("APPROACH 1: WITHOUT SUBGOALS (single prompt)")
    print("=" * 60)
    print("\n  Agent receives the full task in one shot.\n")

    reset_state()
    tools = [search_flights, book_flight, search_hotels, book_hotel, check_budget]
    agent = Agent(
        model=MODEL,
        tools=tools,
        system_prompt="You are a travel booking assistant. Complete the requested bookings.",
    )
    agent(TASK)
    return evaluate("Without subgoals")


def run_with_subgoals():
    """MiRA-inspired: decompose into subgoals, verify each, re-plan if needed."""
    print(f"\n{'=' * 60}")
    print("APPROACH 2: WITH SUBGOAL PLANNING (MiRA pattern)")
    print("=" * 60)
    print("\n  Task decomposed into milestones. Each verified before proceeding.\n")

    reset_state()
    tools = [search_flights, book_flight, search_hotels, book_hotel, check_budget]

    # Step 1: Decompose into subgoals (the paper calls this "milestoning")
    decomposer = Agent(
        model=MODEL,
        tools=[],
        system_prompt="Decompose travel tasks into ordered milestones. Return ONLY a JSON array of strings.",
    )
    resp = decomposer(f"Break this task into ordered milestones:\n{TASK}")
    text = str(resp)
    try:
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]
        subgoals = json.loads(text.strip())
    except (json.JSONDecodeError, IndexError):
        subgoals = [
            "Search and book a flight from NYC to Paris",
            "Search and book a hotel in Paris for 2 nights",
            "Search and book a flight from Paris to Tokyo",
            "Search and book a hotel in Tokyo for 3 nights",
        ]

    print(f"  Subgoals ({len(subgoals)}):")
    for i, sg in enumerate(subgoals):
        print(f"    {i+1}. {sg}")

    # Step 2: Execute each subgoal with verification
    executor = Agent(
        model=MODEL,
        tools=tools,
        system_prompt=(
            "You are a travel booking assistant. Complete ONLY the specific "
            "subgoal you are given. Do not do anything else. Check budget first."
        ),
    )

    verifier = Agent(
        model=MODEL,
        tools=[],
        system_prompt=(
            "You verify if a subgoal was completed. Return ONLY JSON: "
            '{"completed": true/false, "reason": "brief explanation"}'
        ),
    )

    for i, subgoal in enumerate(subgoals):
        print(f"\n  --- Subgoal {i+1}/{len(subgoals)}: {subgoal[:60]} ---")

        # Execute
        result = executor(f"Complete this subgoal: {subgoal}")

        # Verify (LLM-as-Judge, the paper's AutoRater)
        verification = verifier(
            f"Subgoal: {subgoal}\nAgent response: {str(result)[:500]}\n"
            f"Current state: {json.dumps(STATE['user'])}\n"
            "Was the subgoal completed?"
        )
        v_text = str(verification)
        try:
            if "```json" in v_text:
                v_text = v_text.split("```json")[1].split("```")[0]
            match = re.search(r'\{[^}]+\}', v_text)
            v = json.loads(match.group()) if match else {"completed": False, "reason": "could not parse verification"}
        except (json.JSONDecodeError, AttributeError):
            v = {"completed": False, "reason": "verification parse error"}

        icon = "+" if v.get("completed") else "x"
        print(f"  [{icon}] Verified: {v.get('reason', '?')[:60]}")

        if not v.get("completed"):
            print(f"  [!] Retrying subgoal...")
            executor(f"The previous attempt failed. Try again: {subgoal}")

    return evaluate("With subgoals")


def main():
    print("=" * 60)
    print("SUBGOAL PLANNING — Milestone-Based Agent Execution")
    print("=" * 60)
    print()
    print("Paper: Wang et al., Google DeepMind (arXiv:2603.19685)")
    print('Dominant failure mode: "Get Stuck Midway" (42-49%)')
    print("Solution: Decompose → Execute → Verify → Re-plan")
    print()

    r1 = run_without_subgoals()
    r2 = run_with_subgoals()

    print(f"\n{'=' * 60}")
    print("COMPARISON")
    print("=" * 60)

    s1 = sum(r1.values())
    s2 = sum(r2.values())
    print(f"""
  Without subgoals:  {s1}/5 milestones completed
  With subgoals:     {s2}/5 milestones completed
  Delta:             {s2 - s1:+d}

  The MiRA paper showed +9.1pp improvement (inference-only)
  and +19.6pp with RL training (Gemma3-12B: 6.4% -> 43%).

  Key insight: explicit milestone tracking prevents the agent
  from getting stuck or skipping steps in multi-step tasks.
""")


if __name__ == "__main__":
    main()
