# poller.py
import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from app import app
from models import db, Flight, FavoriteFlight, Notification
from provider import fetch_flight, map_status

log = logging.getLogger(__name__)

def poll_job():
    with app.app_context():
        # Only poll flights somebody favorited (API quota is tiny)
        flights = (
            Flight.query
            .join(FavoriteFlight, FavoriteFlight.flight_id == Flight.id)
            .distinct()
            .all()
        )
        for flight in flights:
            try:
                item = fetch_flight(flight.flight_number.replace("-", ""))
            except Exception as exc:
                log.warning("poll failed for %s: %s", flight.flight_number, exc)
                continue
            if not item:
                continue

            new_status, delay = map_status(item)
            if new_status:
                flight.status = new_status
                flight.delay_minutes = delay

            # Notify each user whose last-seen status differs
            for fav in FavoriteFlight.query.filter_by(flight_id=flight.id):
                if fav.last_notified_status != flight.status:
                    db.session.add(Notification(
                        user_id=fav.user_id,
                        flight_id=flight.id,
                        message=f"{flight.flight_number} is now {flight.status}",
                        alert_type="status_change",
                    ))
                    fav.last_notified_status = flight.status
        db.session.commit()

if __name__ == "__main__":
    sched = BlockingScheduler()
    sched.add_job(poll_job, "interval", minutes=5, max_instances=1)
    sched.start()