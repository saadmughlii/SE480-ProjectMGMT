"""Demo data: realistic Koh-I-Noor flights plus a demo user."""
import random
from datetime import datetime, timedelta

from models import Flight, User, db, hash_password_aes256
from status_logic import derive_status

DESTINATIONS = [
    "New York (JFK)", "London (LHR)", "Dubai (DXB)", "Chicago (ORD)", "Los Angeles (LAX)",
    "Paris (CDG)", "Frankfurt (FRA)", "Toronto (YYZ)", "Doha (DOH)", "Istanbul (IST)",
    "Singapore (SIN)", "Tokyo (HND)", "Sydney (SYD)", "Mumbai (BOM)", "Delhi (DEL)",
    "Karachi (KHI)", "Lahore (LHE)", "Islamabad (ISB)", "Amsterdam (AMS)", "Madrid (MAD)",
    "Rome (FCO)", "Zurich (ZRH)", "Hong Kong (HKG)", "Bangkok (BKK)", "Seoul (ICN)",
    "San Francisco (SFO)", "Atlanta (ATL)", "Miami (MIA)", "Mexico City (MEX)", "Cairo (CAI)",
]

DEMO_USERNAME = "admin"
DEMO_PASSWORD = "admin"


def ensure_demo_user() -> bool:
    """Create admin/admin if missing. Returns True when created."""
    if User.query.filter_by(username=DEMO_USERNAME).first():
        return False
    db.session.add(User(username=DEMO_USERNAME,
                        password_hash=hash_password_aes256(DEMO_PASSWORD)))
    db.session.commit()
    return True


def seed_flights(count: int, clear: bool = False, rng: random.Random | None = None) -> int:
    rng = rng or random.Random()
    if clear:
        Flight.query.delete()
        db.session.commit()

    now = datetime.now().replace(second=0, microsecond=0)
    rows = []
    for _ in range(count):
        departure = now + timedelta(minutes=rng.randrange(-2 * 24 * 60, 14 * 24 * 60, 5))
        duration = timedelta(minutes=rng.randrange(90, 13 * 60, 5))
        delay = rng.choice([10, 15, 20, 30, 45, 60, 90, 120]) if rng.random() < 0.15 else 0
        arrival = departure + duration
        rows.append({
            "flight_number": f"KN-{rng.randint(100, 999)}",
            "destination": rng.choice(DESTINATIONS),
            "departure_time": departure,
            "arrival_time": arrival,
            "delay_minutes": delay,
            "status": derive_status(departure, arrival, delay, now),
            "updated_at": now,
        })

    for i in range(0, len(rows), 5000):
        db.session.execute(db.insert(Flight), rows[i:i + 5000])
    db.session.commit()
    return len(rows)
