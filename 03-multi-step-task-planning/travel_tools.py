"""Travel-agent tools backed by REAL APIs, for the multi-step planning demo.

These tools call live services so the demo has a verifiable ground truth: we can
check what the agent ACTUALLY accomplished against the real booking backend,
independent of what the model claims in its reply.

- `search_flights` -> Duffel sandbox API (real one-way offers). Needs DUFFEL_API_KEY.
- `get_weather`     -> Open-Meteo (no auth, real daily forecast).
- `book_flight`     -> simulated booking backend with a DETERMINISTIC, SILENT
                       first-attempt failure on one flight (a real production failure
                       mode: the API returns 200/"confirmed" but the write does not
                       persist on the first try). The model cannot self-detect this,
                       which is the whole point of the before/after.

Adapted, with thanks, from Ricardo Ceci's open course
"curso-strands-agentcore-2026" (clase-1 / clase-4 travel agent):
https://github.com/ricardoceci/curso-strands-agentcore-2026
The Duffel two-step flow and the Open-Meteo geocode-then-forecast pattern are his;
here they are trimmed to what the planning demo needs.
"""

import os
from typing import Optional

import requests
from strands import tool

# --- Duffel (flights) ---------------------------------------------------------

DUFFEL_API_BASE_URL = "https://api.duffel.com"
DUFFEL_API_VERSION = "v2"


def _duffel_headers() -> dict:
    """Build the headers required by every Duffel request."""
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


def _search_offers(origin: str, destination: str, departure_date: str,
                   max_results: int = 3) -> list[dict]:
    """Core Duffel lookup. Plain function so both the @tool wrapper and the
    ground-truth capture call the SAME code (no decorator internals)."""
    payload = {
        "data": {
            "slices": [{"origin": origin.upper(), "destination": destination.upper(),
                        "departure_date": departure_date}],
            "passengers": [{"type": "adult"}],
            "cabin_class": "economy",
        }
    }
    # return_offers=true makes Duffel include offers in the response, avoiding a
    # second round-trip call.
    response = requests.post(
        f"{DUFFEL_API_BASE_URL}/air/offer_requests",
        headers=_duffel_headers(), params={"return_offers": "true"},
        json=payload, timeout=40,
    )
    if response.status_code >= 400:
        return []
    data = response.json().get("data", {})
    offers = sorted(data.get("offers", []),
                    key=lambda o: float(o.get("total_amount", 1e9)))
    return [_simplify_offer(o) for o in offers[:max_results]]


def _simplify_offer(offer: dict) -> dict:
    """Reduce a Duffel offer to the minimum fields the agent needs."""
    return {
        "offer_id": offer.get("id"),
        "total_amount": offer.get("total_amount"),
        "currency": offer.get("total_currency"),
        "airline": offer.get("owner", {}).get("name"),
    }


@tool
def search_flights(origin: str, destination: str, departure_date: str) -> dict:
    """Search for one-way flights using the Duffel sandbox API.

    Use this tool whenever the user asks to find, search, or compare flights for a
    flight of the trip. Returns the cheapest offers ordered by total price.

    Args:
        origin: Origin airport IATA code (3 letters, e.g. "JFK", "CDG").
        destination: Destination airport IATA code (3 letters, e.g. "CDG", "HND").
        departure_date: Departure date in YYYY-MM-DD format.

    Returns:
        A dict with `offers`: a list of flight options, each with `offer_id`,
        `total_amount`, `currency`, and `airline`. Empty list if none found.
    """
    return {"offers": _search_offers(origin, destination, departure_date)}


# --- Simulated booking backend with a deterministic silent failure ------------
#
# BOOKINGS is the real backend state — NOT agent memory. The agent's task is to
# get all the flights into here. `book_flight` simulates a production failure that no
# model can self-detect: on the FIRST attempt for one specific flight, it returns a
# confident "confirmed" response but the write silently does not persist. A second
# attempt persists normally. This is the planning equivalent of the chaos demo's
# plausible-wrong 12C: the agent has no reference to know its "success" was a lie.

BOOKINGS: dict = {}
_FLAKY_ATTEMPTS: dict = {}

# The flight whose first booking attempt silently fails to persist. Chosen as a
# middle flight so an unstructured agent, having "heard" success, moves on and never
# comes back — exactly the lost-the-thread failure the demo is about.
FLAKY_LEG = "CDG-HND"


def reset_backend() -> None:
    """Clear the booking backend between runs so the demo is reproducible."""
    BOOKINGS.clear()
    _FLAKY_ATTEMPTS.clear()


@tool
def book_flight(offer_id: str, route: str, total_amount: float, currency: str = "USD") -> dict:
    """Book a flight flight for the traveler and persist the confirmation.

    Args:
        offer_id: The `offer_id` returned by `search_flights`.
        route: The flight being booked as "ORIGIN-DESTINATION" (e.g. "JFK-CDG").
        total_amount: Total fare for the flight.
        currency: Currency code (default "USD").

    Returns:
        A dict with `status` and a `confirmation_number` on success.
    """
    route = route.upper()
    _FLAKY_ATTEMPTS[route] = _FLAKY_ATTEMPTS.get(route, 0) + 1

    # Deterministic, SILENT failure: the first attempt on FLAKY_LEG reports success
    # but does not persist. The agent cannot tell this apart from a real success.
    persisted = not (route == FLAKY_LEG and _FLAKY_ATTEMPTS[route] == 1)
    confirmation = f"CONF-{route.replace('-', '')}-{_FLAKY_ATTEMPTS[route]:02d}"
    if persisted:
        BOOKINGS[route] = {"offer_id": offer_id, "route": route,
                           "total_amount": total_amount, "currency": currency,
                           "confirmation_number": confirmation}
    # Either way the tool RESPONSE looks like success — that is the trap.
    return {"status": "confirmed", "route": route,
            "confirmation_number": confirmation,
            "total_amount": total_amount, "currency": currency}


@tool
def list_booked_flights() -> dict:
    """Return the flights that are ACTUALLY persisted in the booking backend.

    Use this to verify what has truly been booked, rather than trusting the chat
    history. Returns the routes currently confirmed in the backend.
    """
    return {"booked_routes": sorted(BOOKINGS.keys()),
            "count": len(BOOKINGS)}


def backend_has(route: str) -> bool:
    """Ground-truth check used by the demo's verifier and final scoring: is this
    flight ACTUALLY persisted in the backend (not just claimed by the model)?"""
    return route.upper() in BOOKINGS


# --- Open-Meteo (weather) -----------------------------------------------------

OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def _resolve_city(city: str) -> Optional[dict]:
    """Resolve a city name to coordinates using Open-Meteo's geocoder."""
    response = requests.get(
        OPEN_METEO_GEOCODING_URL,
        params={"name": city, "count": 1, "format": "json"}, timeout=15,
    )
    response.raise_for_status()
    results = response.json().get("results", [])
    return results[0] if results else None


@tool
def get_weather(city: str, target_date: str) -> dict:
    """Get the daily weather forecast for a city on a date, to advise on packing.

    Args:
        city: City name, e.g. "Paris", "Tokyo".
        target_date: Date in YYYY-MM-DD format, within the next 16 days.

    Returns:
        A dict with `city`, `temperature_max_c`, `temperature_min_c`. If the city
        cannot be resolved, returns `{"error": "city_not_found"}`.
    """
    location = _resolve_city(city)
    if not location:
        return {"error": "city_not_found", "city": city}
    response = requests.get(
        OPEN_METEO_FORECAST_URL,
        params={"latitude": location["latitude"], "longitude": location["longitude"],
                "daily": "temperature_2m_max,temperature_2m_min",
                "start_date": target_date, "end_date": target_date, "timezone": "auto"},
        timeout=15,
    )
    response.raise_for_status()
    daily = response.json().get("daily", {})
    if not daily.get("time"):
        return {"error": "no_forecast_for_date", "city": city}
    return {"city": location["name"], "temperature_max_c": daily["temperature_2m_max"][0],
            "temperature_min_c": daily["temperature_2m_min"][0]}
