"""Real flight-fare capture for the memory-guardrails demo (Duffel sandbox).

The guardrail's second layer cross-checks an extracted fare against the REAL fare
for that route. To have a real fare to check against, we capture live offers from
the Duffel sandbox once at setup — the same "capture ground truth once" pattern the
chaos demo uses for weather.

Plain functions (no @tool, no model imports) so this stays usable from both the local
demo and any cross-check, and so guardrail.py can remain model-free.

Adapted, with thanks, from Ricardo Ceci's open course
"curso-strands-agentcore-2026" (clase-1 / clase-4 travel agent):
https://github.com/ricardoceci/curso-strands-agentcore-2026
"""

import os
import time

import requests

DUFFEL_API_BASE_URL = "https://api.duffel.com"
DUFFEL_API_VERSION = "v2"
_RETRIES = 3
_TIMEOUT = 30

# Real cheapest fares captured 2026-06-22 from the Duffel sandbox, used ONLY as a fallback
# if the live API can't be reached after retries. Real, representative values — not invented.
FALLBACK_CHEAPEST = {"JFK-CDG": 229.92, "CDG-HND": 360.67, "HND-JFK": 395.14}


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


def cheapest_fare(origin: str, destination: str, departure_date: str) -> float | None:
    """Return the real cheapest fare (USD float) Duffel offers for one flight, or a captured
    fallback if the live API is briefly unavailable. None only if even the fallback is missing."""
    route = f"{origin.upper()}-{destination.upper()}"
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
                break
            offers = resp.json().get("data", {}).get("offers", [])
            fares = sorted(float(o["total_amount"]) for o in offers if o.get("total_amount"))
            if fares:
                return fares[0]
        except requests.RequestException:
            if attempt < _RETRIES - 1:
                time.sleep(2 * (attempt + 1))
    print(f"    (Duffel unavailable for {route}; using captured fallback fare)")
    return FALLBACK_CHEAPEST.get(route)


def capture_route_fares(routes: list[tuple[str, str, str]]) -> dict:
    """Capture real cheapest fares for several flights -> {route: fare}. Used at demo setup to
    give the guardrail's ground-truth layer something real to cross-check against."""
    fares = {}
    for origin, dest, date in routes:
        fare = cheapest_fare(origin, dest, date)
        if fare is not None:
            fares[f"{origin.upper()}-{dest.upper()}"] = round(fare, 2)
    return fares
