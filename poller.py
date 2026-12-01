"""Background status poller (WBS 3.2.1). Run separately: `python poller.py`."""
import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler

import config
from app import app
from models import db, Flight, FavoriteFlight, Notification
from provider import get_update, uses_quota

log = logging.getLogger(__name__)

# Only look at flights that are not finished and fall in this window around now
WINDOW_BEHIND = timedelta(days=1)
WINDOW_AHEAD = timedelta(days=2)
SIM_BATCH = 200


def _flights_to_poll(now):
    query = Flight.query.filter(
        Flight.status != "Landed",
        Flight.departure_time >= now - WINDOW_BEHIND,
        Flight.departure_time <= now + WINDOW_AHEAD,
    )
    if uses_quota():
        # Real API quota is tiny: only flights somebody favorited
        query = query.filter(
            Flight.id.in_(db.session.query(FavoriteFlight.flight_id))
        )
    return query.order_by(Flight.departure_time).all()


def _notify_followers(flight):
    delay_note = f" (+{flight.delay_minutes} min)" if flight.status == "Delayed" else ""
    for fav in FavoriteFlight.query.filter_by(flight_id=flight.id):
        if fav.last_notified_status != flight.status:
            db.session.add(Notification(
                user_id=fav.user_id,
                flight_id=flight.id,
                message=f"{flight.flight_number} is now {flight.status}{delay_note}",
                alert_type="status_change",
            ))
            fav.last_notified_status = flight.status


def poll_job():
    """Poll once. Returns the number of flights whose status changed."""
    changed = 0
    with app.app_context():
        now = datetime.now()
        flights = _flights_to_poll(now)
        batch = 1 if uses_quota() else SIM_BATCH
        pending = 0

        for flight in flights:
            try:
                update = get_update(flight, now)
            except Exception as exc:
                log.warning("poll failed for %s: %s", flight.flight_number, exc)
                continue
            if update is None:
                continue

            new_status, delay = update
            delay = max(0, delay)  # DB check constraint: delay_minutes >= 0
            if new_status != flight.status or delay != flight.delay_minutes:
                if new_status != flight.status:
                    changed += 1
                flight.status = new_status
                flight.delay_minutes = delay
                db.session.flush()
                _notify_followers(flight)
                pending += 1

            if pending >= batch:
                _commit()
                pending = 0
        if pending:
            _commit()
    log.info("poll finished: %d flights changed", changed)
    return changed


def _commit():
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        log.exception("commit failed; batch rolled back")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    sched = BlockingScheduler()
    sched.add_job(poll_job, "interval", minutes=config.POLL_INTERVAL_MINUTES,
                  max_instances=1, next_run_time=datetime.now())
    log.info("Poller started (%s mode, every %d min)", config.PROVIDER_MODE,
             config.POLL_INTERVAL_MINUTES)
    sched.start()
