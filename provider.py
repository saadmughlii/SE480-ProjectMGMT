"""Flight status providers.

PROVIDER_MODE=simulate      (default) offline simulator; works for the fictional
                            Koh-I-Noor flights and costs no API quota.
PROVIDER_MODE=aviationstack real data; only useful for real flight numbers.

The poller only calls `get_update(flight, now)`.
"""
import logging
import random

import requests

import config
from status_logic import derive_status

log = logging.getLogger(__name__)

PRE_DEPARTURE = {"On Time", "Delayed", "Departing"}


# ---------------------------------------------------------------- real provider
def fetch_flights(flight_iata: str, limit: int = 10):
    """Return provider records for one flight number (e.g. 'DL123')."""
    r = requests.get(
        f"{config.AVIATIONSTACK_BASE}/flights",
        params={"access_key": config.AVIATIONSTACK_KEY,
                "flight_iata": flight_iata, "limit": limit},
        timeout=10,
    )
    r.raise_for_status()
    body = r.json()
    if "error" in body:
        raise RuntimeError(f"Provider error: {body['error'].get('code')}")
    return body.get("data") or []


def pick_record(records, departure_dt):
    """Flight numbers repeat daily; choose the record for the same calendar day."""
    for item in records:
        scheduled = (item.get("departure") or {}).get("scheduled") or ""
        if scheduled[:10] == departure_dt.strftime("%Y-%m-%d"):
            return item
    return None


def map_status(item: dict, flight, now):
    """Translate a provider record to (canonical_status, delay) or (None, 0).

    Provider says scheduled/active/landed; Departing and Arriving are derived
    from the flight's own times. cancelled/incident/diverted are skipped.
    """
    raw = item.get("flight_status")
    delay = max(0, int((item.get("departure") or {}).get("delay") or 0))
    if raw not in ("scheduled", "active", "landed"):
        return None, 0
    if raw == "landed":
        return "Landed", delay

    derived = derive_status(flight.departure_time, flight.arrival_time, delay, now)
    if raw == "scheduled":
        # provider says it has not left: never show in-flight states
        return (derived if derived in PRE_DEPARTURE else "Departing"), delay
    # raw == "active": it has left
    return (derived if derived not in PRE_DEPARTURE else "In Flight"), delay


# -------------------------------------------------------------------- simulator
def simulate(flight, now):
    """Time-driven status plus occasional random delays before departure."""
    delay = flight.delay_minutes or 0
    if now < flight.departure_time and flight.status in ("On Time", "Delayed"):
        roll = random.random()
        if delay == 0 and roll < 0.10:
            delay = random.choice([10, 15, 20, 30, 45, 60, 90])
        elif delay > 0 and roll < 0.15:
            delay = 0 if random.random() < 0.4 else max(5, delay + random.choice([-15, 15]))
    status = derive_status(flight.departure_time, flight.arrival_time, delay, now)
    return status, delay


# ------------------------------------------------------------------- public API
def get_update(flight, now):
    """Return (status, delay_minutes) for a flight, or None to leave it alone."""
    if config.PROVIDER_MODE == "aviationstack":
        records = fetch_flights(flight.flight_number.replace("-", ""))
        item = pick_record(records, flight.departure_time)
        if not item:
            return None
        status, delay = map_status(item, flight, now)
        return (status, delay) if status else None
    return simulate(flight, now)


def uses_quota() -> bool:
    return config.PROVIDER_MODE == "aviationstack"
