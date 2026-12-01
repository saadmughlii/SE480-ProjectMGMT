# provider.py
import os
import requests

BASE = os.getenv("AVIATIONSTACK_BASE", "http://api.aviationstack.com/v1")
KEY = os.getenv("AVIATIONSTACK_KEY")

def fetch_flight(flight_iata: str):
    """Return the provider record for one flight number (e.g. 'DL123'), or None."""
    r = requests.get(
        f"{BASE}/flights",
        params={"access_key": KEY, "flight_iata": flight_iata, "limit": 1},
        timeout=10,
    )
    r.raise_for_status()
    body = r.json()
    if "error" in body:
        raise RuntimeError(f"Provider error: {body['error'].get('code')}")
    data = body.get("data") or []
    return data[0] if data else None

def map_status(item: dict):
    """Translate provider status to your six canonical statuses. None = skip."""
    raw = item.get("flight_status")
    delay = (item.get("departure") or {}).get("delay") or 0
    if raw == "scheduled":
        return ("Delayed" if delay > 0 else "On Time"), delay
    if raw == "active":
        return "In Flight", delay
    if raw == "landed":
        return "Landed", delay
    return None, 0   # cancelled/incident/diverted: not in VALID_FLIGHT_STATUSES