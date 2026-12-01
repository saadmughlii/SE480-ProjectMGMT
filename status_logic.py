"""Single source of truth for turning times + delay into one of the six statuses."""
from datetime import datetime, timedelta

# How long before departure/arrival the "Departing"/"Arriving" statuses apply
BOARDING_WINDOW = timedelta(minutes=30)
APPROACH_WINDOW = timedelta(minutes=30)


def derive_status(departure: datetime, arrival: datetime, delay_minutes: int,
                  now: datetime) -> str:
    """Compute the canonical status for a flight at `now`.

    A delay pushes both the effective departure and arrival back.
    """
    delay = timedelta(minutes=max(0, delay_minutes or 0))
    eff_dep = departure + delay
    eff_arr = arrival + delay

    if now >= eff_arr:
        return "Landed"
    if now >= eff_arr - APPROACH_WINDOW:
        return "Arriving"
    if now >= eff_dep:
        return "In Flight"
    if now >= eff_dep - BOARDING_WINDOW:
        return "Departing"
    return "Delayed" if delay > timedelta(0) else "On Time"
