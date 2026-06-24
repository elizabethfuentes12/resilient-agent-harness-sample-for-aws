"""Real flight-fare data for the self-improving-skills demo (Duffel sandbox).

The demo's recurring, deterministic work is computing over flight fares: totaling
an itinerary, counting flights over a budget, finding the cheapest. To make that work
REAL (not a toy string), we pull live offers from the Duffel sandbox once at setup
and turn them into fare lists the agent must compute over — the same "capture real
ground truth once" pattern the chaos demo uses for weather.

Adapted, with thanks, from Ricardo Ceci's open course
"curso-strands-agentcore-2026" (clase-1 / clase-4 travel agent):
https://github.com/ricardoceci/curso-strands-agentcore-2026
"""

import os
import time

import requests

DUFFEL_API_BASE_URL = "https://api.duffel.com"
DUFFEL_API_VERSION = "v2"

# The Duffel sandbox occasionally times out or rate-limits; retry a few times with
# backoff so a transient network hiccup doesn't fail the whole demo.
_RETRIES = 3
_TIMEOUT = 30

# Fares captured on 2026-06-22 from the Duffel sandbox, used ONLY as a fallback if the
# live call can't be reached after retries — so this demo (which is ABOUT skills, not
# about Duffel) still runs offline. The live numbers vary run to run; these are
# representative, real values, not invented.
FALLBACK_FARES = {
    "JFK-CDG": [229.92, 232.74, 235.6, 239.85, 382.1, 486.1],
    "CDG-HND": [360.67, 363.73, 365.34, 369.45, 812.5, 984.9],
    "HND-JFK": [395.14, 397.71, 414.98, 422.96, 500.03, 500.03],
}


def _duffel_headers() -> dict:
    api_key = os.environ.get("DUFFEL_API_KEY")
    if not api_key:
        raise RuntimeError(
            "DUFFEL_API_KEY is not set. Create a free sandbox token at "
            "https://app.duffel.com (More -> Developers -> Access tokens) and add it "
            "to your .env file as DUFFEL_API_KEY=duffel_test_..."
        )
    return {
        "Authorization": f"Bearer {api_key}",
        "Duffel-Version": DUFFEL_API_VERSION,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }


def fetch_fares(origin: str, destination: str, departure_date: str, max_results: int = 6) -> list[float]:
    """Return the real fares (USD floats) Duffel offers for one flight, cheapest first.

    Plain function (not a @tool): the demo calls it directly at setup to capture real
    numbers the agent then computes over. Retries on transient errors; falls back to
    representative captured fares only if the live API can't be reached, so the skills
    demo runs even when Duffel is briefly unavailable."""
    payload = {
        "data": {
            "slices": [{"origin": origin.upper(), "destination": destination.upper(),
                        "departure_date": departure_date}],
            "passengers": [{"type": "adult"}],
            "cabin_class": "economy",
        }
    }
    for attempt in range(_RETRIES):
        try:
            resp = requests.post(
                f"{DUFFEL_API_BASE_URL}/air/offer_requests",
                headers=_duffel_headers(), params={"return_offers": "true"},
                json=payload, timeout=_TIMEOUT,
            )
            if resp.status_code >= 400:
                break  # a real API error (bad key, bad route) — fall back, don't spin
            offers = resp.json().get("data", {}).get("offers", [])
            fares = sorted(float(o["total_amount"]) for o in offers if o.get("total_amount"))
            if fares:
                return fares[:max_results]
        except requests.RequestException:
            if attempt < _RETRIES - 1:
                time.sleep(2 * (attempt + 1))  # linear backoff
    # Live call exhausted retries — use the captured fallback so the demo still runs.
    print(f"    (Duffel unavailable for {origin}-{destination}; using captured fallback fares)")
    return FALLBACK_FARES.get(f"{origin.upper()}-{destination.upper()}", [])[:max_results]
