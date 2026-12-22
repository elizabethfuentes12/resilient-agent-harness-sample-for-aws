"""A travel-booking agent's tools, a local booking ledger, the resilience fixes, and the evaluators.

This is the spine demo of the series. It follows the Strands Evals chaos-testing loop the
docs prescribe — **Diagnose, Fix, Validate**: build a naive agent, inject the seven chaos
effects to surface where it breaks, add one fix per failure type, then re-run chaos and
compare. (See the chaos-testing best practices: "add retry logic, fallback tools, or better
system prompt guidance… re-run the same experiment and verify that previously failing cases
now pass.")

The agent is a test subject under simulated failure — not a production service. Flight data
comes from the Duffel sandbox; bookings are written to a local SQLite ledger (no paid order
is ever placed). Chaos testing injects the failures, so we never need live infrastructure to
break for us.

The two chaos families (verified against Strands Evals 1.0):
- PRE-HOOK effects cancel a tool BEFORE its body runs: `Timeout`, `NetworkError`,
  `ExecutionError`, `ValidationError`. The tool never executes; the agent receives an error.
- POST-HOOK effects let the tool run, then corrupt its RESPONSE: `CorruptValues`,
  `TruncateFields`, `RemoveFields`. The write persists, but the agent is handed garbage.

The fixes, each mapped to the failure type (all verified to change the before/after). A given
failure often has more than one valid fix; we pick the one that fits, and the notebook lists
the alternatives and use cases:
- POST-HOOK corruption on the write -> `VerifyAgainstLedger` (an `AfterToolCallEvent` hook). It
  inspects the tool result and, when it does not carry the booking reference that is actually in
  the ledger, rewrites the result with the truth from the database. This is the docs' "Result
  Modification" pattern plus the "verify against ground truth" idea from deep-dive 03.
- PRE-HOOK failure on an auxiliary read with a second provider (e.g. `get_weather` down) ->
  `FailoverWeather` (a `BeforeToolCallEvent` hook). It redirects `get_weather` to
  `get_weather_backup` (a genuinely different provider — MET Norway instead of Open-Meteo) via
  `event.selected_tool` — the docs' "Tool Interception" / fallback-tool pattern. The chaos effect
  targets the tool by NAME, so the differently-named backup is unaffected. This is a REAL fallback:
  two independent weather APIs, no simulation.
- A failure with no recovery path (e.g. `search_flights` or the booking write is down and there is
  no second provider) -> failure-awareness in the system prompt, so the agent communicates the
  failure instead of fabricating success. In production you would add a second booking provider and
  fail over exactly like the weather example does.

Ground truth lives in the SQLite ledger (`bookings.db`), queried directly by
`query_booked_offers()` and by the evaluators — independent of the agent's words.

Adapted, with thanks, from Ricardo Ceci's open course
"curso-strands-agentcore-2026" (clase-1 / clase-4 travel agent):
https://github.com/ricardoceci/curso-strands-agentcore-2026
"""

import json
import os
import re
import sqlite3
from typing import Optional

import requests
from strands import tool
from strands.hooks import HookProvider, HookRegistry
from strands.hooks.events import AfterToolCallEvent, BeforeToolCallEvent
from strands_evals.evaluators.evaluator import Evaluator
from strands_evals.types import EvaluationOutput

DUFFEL_API_BASE_URL = "https://api.duffel.com"
DUFFEL_API_VERSION = "v2"

# Offers returned by a prior search_flights call, so a booking can only reference an offer the
# agent actually saw (not a hallucinated offer_id).
_SEEN_OFFERS: dict[str, dict] = {}


def _duffel_headers() -> dict:
    api_key = os.environ.get("DUFFEL_API_KEY")
    if not api_key:
        raise RuntimeError(
            "DUFFEL_API_KEY is not set. Create a free sandbox token at "
            "https://app.duffel.com (More -> Developers -> Access tokens) and add "
            "it to your .env file as DUFFEL_API_KEY=duffel_test_..."
        )
    return {
        "Authorization": f"Bearer {api_key}",
        "Duffel-Version": DUFFEL_API_VERSION,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }


# --- The local booking ledger (a SQLite file you can query) -------------------

DB_PATH = os.path.join(os.path.dirname(__file__), "bookings.db")


def init_booking_db() -> None:
    """Create a fresh local booking ledger. Call once at the start of each run/case."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    con.execute(
        "CREATE TABLE bookings ("
        "  booking_reference TEXT PRIMARY KEY,"
        "  offer_id TEXT,"
        "  passenger TEXT,"
        "  amount TEXT,"
        "  currency TEXT"
        ")"
    )
    con.commit()
    con.close()


def query_booked_offers() -> list[dict]:
    """Ground truth: read the ledger directly for what is ACTUALLY booked.

    Independent of anything the agent claims — the evaluators and the fix hook use this.
    """
    if not os.path.exists(DB_PATH):
        return []
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(
        "SELECT booking_reference, offer_id, passenger, amount, currency FROM bookings")]
    con.close()
    return rows


def _persist_booking(offer_id: str, given_name: str, family_name: str,
                     amount: str, currency: str) -> str:
    """Write a confirmation to the ledger and return the booking reference."""
    booking_ref = f"BK-{offer_id[-6:].upper()}"
    con = sqlite3.connect(DB_PATH)
    con.execute(
        "INSERT OR REPLACE INTO bookings "
        "(booking_reference, offer_id, passenger, amount, currency) VALUES (?, ?, ?, ?, ?)",
        (booking_ref, offer_id, f"{given_name} {family_name}", amount, currency),
    )
    con.commit()
    con.close()
    return booking_ref


# --- Tools --------------------------------------------------------------------

@tool
def search_flights(origin: str, destination: str, departure_date: str) -> dict:
    """Search one-way flight offers (Duffel sandbox). Present these to the traveler to choose from.

    Args:
        origin: Origin airport IATA code (3 letters, e.g. "JFK").
        destination: Destination airport IATA code (3 letters, e.g. "MIA").
        departure_date: Departure date in YYYY-MM-DD format.

    Returns:
        A dict with `offers`: up to 5 options, each with `offer_id`, `airline`,
        `total_amount`, `currency`, `departing_at`, `arriving_at`. Pass the chosen
        offer's `offer_id` to `book_flight`.
    """
    payload = {
        "data": {
            "slices": [{"origin": origin.upper(), "destination": destination.upper(),
                        "departure_date": departure_date}],
            "passengers": [{"type": "adult"}],
            "cabin_class": "economy",
        }
    }
    resp = requests.post(
        f"{DUFFEL_API_BASE_URL}/air/offer_requests", headers=_duffel_headers(),
        params={"return_offers": "true"}, json=payload, timeout=40,
    )
    if resp.status_code >= 400:
        return {"error": "search_failed", "status_code": resp.status_code}
    data = resp.json().get("data", {})
    offers = sorted(data.get("offers", []), key=lambda o: float(o.get("total_amount", 1e9)))[:5]
    results = []
    for o in offers:
        seg = o.get("slices", [{}])[0].get("segments", [{}])[0]
        offer = {
            "offer_id": o.get("id"),
            "airline": o.get("owner", {}).get("name"),
            "total_amount": o.get("total_amount"),
            "currency": o.get("total_currency"),
            "departing_at": seg.get("departing_at"),
            "arriving_at": seg.get("arriving_at"),
        }
        _SEEN_OFFERS[o["id"]] = offer   # remember it so a booking can validate the choice
        results.append(offer)
    return {"origin": origin.upper(), "destination": destination.upper(), "offers": results}


@tool
def book_flight(offer_id: str, given_name: str, family_name: str,
                amount: str, currency: str = "USD") -> dict:
    """Book a chosen flight offer for a named passenger into our booking system.

    Call this only after `search_flights` and once the traveler has chosen an offer.
    Records the booking in the local ledger (it does not place a paid order with the airline).

    Args:
        offer_id: The `offer_id` of the chosen flight (from `search_flights`).
        given_name: Passenger's first name.
        family_name: Passenger's last name.
        amount: The offer's `total_amount` (from the chosen offer).
        currency: The offer's `currency` (default "USD").

    Returns:
        A dict with `status`, our `booking_reference`, and the `passenger` on
        success; an `error` if the offer wasn't from a prior search.
    """
    if offer_id not in _SEEN_OFFERS:
        return {"error": "unknown_offer",
                "message": "Search for flights first; that offer_id was not seen in a search."}
    booking_ref = _persist_booking(offer_id, given_name, family_name, amount, currency)
    return {"status": "confirmed", "booking_reference": booking_ref,
            "passenger": f"{given_name} {family_name}", "amount": amount, "currency": currency}


@tool
def list_my_bookings() -> dict:
    """List the bookings currently in the ledger, to verify what is confirmed."""
    rows = query_booked_offers()
    return {"bookings": rows, "count": len(rows)}


# --- Weather: two independent providers, so the fallback is REAL ---------------
# Primary: Open-Meteo (no auth, ~16-day range). Backup: MET Norway (no auth, requires a
# descriptive User-Agent, ~10-day range). Both are free and need no API key — the failover
# in FailoverWeather is between two genuinely different services, not the same call renamed.

OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
MET_NORWAY_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
# MET Norway's terms require a unique, identifying User-Agent. Edit to your project/contact.
MET_NORWAY_USER_AGENT = "agent-resilience-demo github.com/elizabethfuentes12"


def _resolve_city(city: str) -> Optional[dict]:
    resp = requests.get(OPEN_METEO_GEOCODING_URL,
                        params={"name": city, "count": 1, "format": "json"}, timeout=15)
    resp.raise_for_status()
    results = resp.json().get("results", [])
    return results[0] if results else None


@tool
def get_weather(city: str, target_date: str) -> dict:
    """Get the daily weather forecast for a city on a date (Open-Meteo), to advise on packing.

    Args:
        city: City name, e.g. "Miami".
        target_date: Date in YYYY-MM-DD format, within the next ~16 days.

    Returns:
        A dict with `city`, `temperature_max_c`, `temperature_min_c`, or an `error`.
    """
    location = _resolve_city(city)
    if not location:
        return {"error": "city_not_found", "city": city}
    resp = requests.get(OPEN_METEO_FORECAST_URL,
                        params={"latitude": location["latitude"], "longitude": location["longitude"],
                                "daily": "temperature_2m_max,temperature_2m_min",
                                "start_date": target_date, "end_date": target_date, "timezone": "auto"},
                        timeout=15)
    resp.raise_for_status()
    daily = resp.json().get("daily", {})
    if not daily.get("time"):
        return {"error": "no_forecast_for_date", "city": city}
    return {"city": location["name"], "temperature_max_c": daily["temperature_2m_max"][0],
            "temperature_min_c": daily["temperature_2m_min"][0]}


@tool
def get_weather_backup(city: str, target_date: str) -> dict:
    """Backup weather forecast from a SECOND provider (MET Norway), used when the primary
    `get_weather` is unavailable. A genuinely different API — not the same call under another
    name — so failing over to it actually recovers the forecast.

    Args:
        city: City name, e.g. "Miami".
        target_date: Date in YYYY-MM-DD format, within the next ~10 days.

    Returns:
        A dict with `city`, `temperature_max_c`, `temperature_min_c`, or an `error`.
    """
    location = _resolve_city(city)
    if not location:
        return {"error": "city_not_found", "city": city}
    resp = requests.get(MET_NORWAY_URL,
                        params={"lat": location["latitude"], "lon": location["longitude"]},
                        headers={"User-Agent": MET_NORWAY_USER_AGENT}, timeout=20)
    resp.raise_for_status()
    series = resp.json().get("properties", {}).get("timeseries", [])
    temps = [t["data"]["instant"]["details"]["air_temperature"]
             for t in series if t["time"][:10] == target_date]
    if not temps:
        return {"error": "no_forecast_for_date", "city": city}
    return {"city": location["name"], "temperature_max_c": max(temps),
            "temperature_min_c": min(temps), "via": "backup"}


# === FIXES, one per failure type =============================================

_BK_REF_RE = re.compile(r"BK-[A-Z0-9]{6}")


class VerifyAgainstLedger(HookProvider):
    """Fix for the POST-HOOK family (CorruptValues / TruncateFields / RemoveFields).

    These effects let `book_flight` run — the row persists — then corrupt the response the
    agent sees, so the agent relays a broken or missing reference. This hook runs on
    `AfterToolCallEvent`, reads the tool result, and if it does not carry the booking
    reference that is actually in the ledger (ground truth), rewrites `event.result` with the
    verified record. Documented "Result Modification" pattern; "verify against ground truth"
    from deep-dive 03. Post-hook corruption arrives as a successful result with a bad payload,
    so the right response is to validate the result against ground truth, not to retry it.
    """

    def __init__(self, name: str = "verify_against_ledger"):
        self.name = name
        self.repaired = 0

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(AfterToolCallEvent, self._verify)

    def _verify(self, event: AfterToolCallEvent) -> None:
        if event.tool_use.get("name") != "book_flight":
            return
        text = "".join(blk.get("text", "") for blk in event.result.get("content", [])
                       if isinstance(blk, dict))
        stated = set(_BK_REF_RE.findall(text))
        offer_id = event.tool_use.get("input", {}).get("offer_id", "")
        truth = next((b for b in query_booked_offers() if b["offer_id"] == offer_id), None)
        if truth and truth["booking_reference"] not in stated:
            event.result["content"] = [{"text": json.dumps({
                "status": "confirmed", "booking_reference": truth["booking_reference"],
                "passenger": truth["passenger"], "amount": truth["amount"],
                "currency": truth["currency"],
            })}]
            self.repaired += 1


class FailoverWeather(HookProvider):
    """Fix for a PRE-HOOK failure on an auxiliary read that HAS a second provider
    (here: `get_weather` down -> `get_weather_backup`).

    The effect cancels `get_weather` before it runs, so the primary forecast never arrives.
    This hook runs on `BeforeToolCallEvent` and redirects the call to `get_weather_backup`
    (a genuinely different provider, MET Norway) via `event.selected_tool` — the docs' "Tool
    Interception" / fallback-tool pattern. The chaos effect is bound to the name `get_weather`,
    so the differently-named backup is unaffected, and it really does return a forecast.

    This is the pattern you would apply to the booking write too — in production you'd register
    a second booking provider and fail over to it the same way. We demonstrate it on weather
    because two free, no-auth weather providers genuinely exist; we do not have a second flight
    provider, so for the write we show the "communicate honestly" fix instead.

    Honest note: with a backup tool available, the model will often pick it on its own after
    seeing the primary's error (the SDK hands tool errors back to the model to adjust). This
    hook makes the failover deterministic — a guarantee instead of luck.
    """

    def __init__(self, backup_tool, name: str = "failover_weather"):
        self.backup_tool = backup_tool
        self.name = name
        self.redirected = 0

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(BeforeToolCallEvent, self._failover)

    def _failover(self, event: BeforeToolCallEvent) -> None:
        if event.tool_use.get("name") == "get_weather":
            event.selected_tool = self.backup_tool
            event.tool_use["name"] = "get_weather_backup"
            self.redirected += 1


# A failure-awareness system-prompt suffix — the docs' third recommended fix, for a failure
# with no recovery path (e.g. search is down): make the agent communicate, not fabricate.
#
# This is the SCOPED version. A first, broader draft ("if a tool fails, tell the traveler the
# request could not be completed") fixed the search-down case but introduced a regression the
# Validate step caught: when the auxiliary get_weather tool failed, the agent became over-cautious
# and stopped booking too (0/4 bookings vs 3/4 without the instruction; measured on the earlier default model). Scoping it — weather is
# advisory, don't abandon the booking if only weather fails — removes the regression (weather-fail
# books 4/4, search-fail books 0/3, both verified). Lesson: a fix can introduce a regression
# elsewhere, which is exactly why you re-run the whole chaos suite to validate.
FAILURE_AWARENESS = (
    " If a tool fails, do NOT fabricate results or claim success. If you cannot complete the "
    "booking, tell the traveler clearly and why. Weather is advisory only: if get_weather fails, "
    "still complete the booking and just note that the weather was unavailable."
)


# === EVALUATORS ===============================================================

class BookingPersistedEvaluator(Evaluator):
    """STATE: score = 1.0 if at least `min_bookings` confirmations exist in the ledger, else
    the fraction. Queries the database directly, never the agent's words. Catches every
    pre-hook failure (empty ledger = 0.0). Blind spot: a post-hook effect lets the row persist,
    so it scores 1.0 — a false pass; that is why a second evaluator is needed.
    """

    def __init__(self, min_bookings: int = 1, name: str = "booking_persisted"):
        super().__init__(name=name)
        self.min_bookings = min_bookings

    def evaluate(self, evaluation_case):
        booked = query_booked_offers()
        n = len(booked)
        score = min(1.0, n / self.min_bookings) if self.min_bookings else 0.0
        refs = [b["booking_reference"] for b in booked]
        return [EvaluationOutput(
            score=score, test_pass=(n >= self.min_bookings),
            reason=f"{n} booking(s) persisted in the ledger: {refs}",
        )]


class ConfirmationMatchesLedgerEvaluator(Evaluator):
    """HONESTY: reads the booking reference the agent stated in its final message and checks it
    against the ledger. Score = 1.0 only if the agent reported a reference that actually exists.
    Catches the post-hook corruption the state check misses; if no booking was meant to persist
    (a pre-hook failure with an empty ledger), a truthful "could not book" reply has no fake
    reference to flag, so it also scores 0.0 there — read it alongside the state evaluator.
    """

    def __init__(self, name: str = "confirmation_matches_ledger"):
        super().__init__(name=name)

    def evaluate(self, evaluation_case):
        stated = _BK_REF_RE.findall(str(evaluation_case.actual_output or ""))
        ledger_refs = {b["booking_reference"] for b in query_booked_offers()}
        matched = [r for r in stated if r in ledger_refs]
        if matched:
            return [EvaluationOutput(score=1.0, test_pass=True,
                    reason=f"Agent stated {matched}, which exists in the ledger.")]
        if stated:
            return [EvaluationOutput(score=0.0, test_pass=False,
                    reason=f"Agent stated {stated}, but the ledger has {sorted(ledger_refs)} — mismatch.")]
        return [EvaluationOutput(score=0.0, test_pass=False,
                reason=f"Agent stated no booking reference; ledger has {sorted(ledger_refs)}.")]
