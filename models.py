import hashlib
import hmac
import os

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from flask_sqlalchemy import SQLAlchemy

import config

db = SQLAlchemy()

# AES-256 Password Helper (NFR 4). Key comes from the environment, not source.
SECRET_KEY_256 = hashlib.sha256(config.PASSWORD_AES_KEY.encode("utf-8")).digest()

# Standardized statuses from the updated COS / RBS
VALID_FLIGHT_STATUSES = (
    "On Time",
    "Delayed",
    "Departing",
    "In Flight",
    "Arriving",
    "Landed",
)

# Map lowercase user input to canonical status strings
STATUS_LOOKUP = {status.lower(): status for status in VALID_FLIGHT_STATUSES}

# Hard cap per user for WBS 3.1.2 (FR 3)
MAX_FAVORITES_PER_USER = 25


def hash_password_aes256(plain_password: str) -> str:
    """Encrypt a password with AES-256-CBC and a random per-password IV.

    Returns hex of IV (16 bytes) + ciphertext, so identical passwords no
    longer produce identical stored values.
    """
    iv = os.urandom(AES.block_size)
    cipher = AES.new(SECRET_KEY_256, AES.MODE_CBC, iv)
    padded_data = pad(plain_password.encode("utf-8"), AES.block_size)
    return (iv + cipher.encrypt(padded_data)).hex()


def verify_password_aes256(plain_password: str, stored_hex: str) -> bool:
    """Decrypt the stored value and compare in constant time."""
    try:
        raw = bytes.fromhex(stored_hex)
        iv, ciphertext = raw[:AES.block_size], raw[AES.block_size:]
        cipher = AES.new(SECRET_KEY_256, AES.MODE_CBC, iv)
        stored_plain = unpad(cipher.decrypt(ciphertext), AES.block_size)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(stored_plain, plain_password.encode("utf-8"))


class Flight(db.Model):
    __tablename__ = "flights"

    id = db.Column(db.Integer, primary_key=True)
    # Non-unique because the same flight number recurs across different dates
    flight_number = db.Column(db.String(16), nullable=False)
    destination = db.Column(db.String(80), nullable=False)
    # Minute-level precision timestamps (FR 1)
    departure_time = db.Column(db.DateTime, nullable=False)
    arrival_time = db.Column(db.DateTime, nullable=False)
    # Standardized status ("On Time" corresponds to 0 minutes of delay)
    status = db.Column(db.String(20), nullable=False, default="On Time")
    delay_minutes = db.Column(db.Integer, nullable=False, default=0)
    # Tracks last status modification for background polling (WBS 3.2.1)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=db.func.current_timestamp(),
        onupdate=db.func.current_timestamp(),
    )

    favorites = db.relationship(
        "FavoriteFlight",
        back_populates="flight",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="flight",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    # B-Tree indexes tuned for >= 100,000 rows (NFR 2) and <= 2s search latency (NFR 1)
    __table_args__ = (
        db.Index("ix_flights_flight_number", "flight_number"),
        db.Index("ix_flights_destination", "destination"),
        db.Index("ix_flights_departure_time", "departure_time"),
        db.Index("ix_flights_status", "status"),
        # Composite indexes for >= 3 simultaneous filter params (WBS 2.1.1 / 2.1.2)
        db.Index("idx_flight_search", "destination", "departure_time", "status"),
        db.Index("idx_flight_status_departure", "status", "departure_time"),
        # Case-insensitive status guard so seeder/poller casing mismatches do not break inserts
        db.CheckConstraint(
            "LOWER(status) IN ('on time', 'delayed', 'departing', 'in flight', 'arriving', 'landed')",
            name="ck_flights_valid_status",
        ),
        db.CheckConstraint(
            "delay_minutes >= 0",
            name="ck_flights_non_negative_delay",
        ),
    )

    def to_dict(self) -> dict:
        """Serialize flight record with minute-level timestamps and null-safe defaults."""
        return {
            "id": self.id,
            "flight_number": self.flight_number or "N/A",
            "destination": self.destination or "N/A",
            "departure_time": (
                self.departure_time.strftime("%Y-%m-%d %H:%M")
                if self.departure_time
                else "TBD"
            ),
            "arrival_time": (
                self.arrival_time.strftime("%Y-%m-%d %H:%M")
                if self.arrival_time
                else "TBD"
            ),
            "status": self.status or "Unknown",
            "delay_minutes": self.delay_minutes if self.delay_minutes is not None else 0,
            "updated_at": (
                self.updated_at.strftime("%Y-%m-%d %H:%M")
                if self.updated_at
                else None
            ),
        }


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)

    favorites = db.relationship(
        "FavoriteFlight",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )


class FavoriteFlight(db.Model):
    __tablename__ = "favorite_flights"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    flight_id = db.Column(
        db.Integer, db.ForeignKey("flights.id", ondelete="CASCADE"), nullable=False
    )
    # Tracks last status sent to user for WBS 3.2.1 background poller
    last_notified_status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=db.func.current_timestamp()
    )

    user = db.relationship("User", back_populates="favorites")
    flight = db.relationship("Flight", back_populates="favorites")

    __table_args__ = (
        db.UniqueConstraint("user_id", "flight_id", name="unique_user_flight"),
        db.Index("ix_favorite_flights_user_id", "user_id"),
        db.Index("ix_favorite_flights_flight_id", "flight_id"),
    )

    def to_dict(self) -> dict:
        """Serialize favorite entry alongside its linked flight summary."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "flight_id": self.flight_id,
            "last_notified_status": self.last_notified_status,
            "created_at": (
                self.created_at.strftime("%Y-%m-%d %H:%M")
                if self.created_at
                else None
            ),
            "flight": self.flight.to_dict() if self.flight else None,
        }


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    flight_id = db.Column(
        db.Integer, db.ForeignKey("flights.id", ondelete="CASCADE"), nullable=False
    )
    message = db.Column(db.String(255), nullable=False)
    alert_type = db.Column(db.String(20), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=db.func.current_timestamp()
    )

    user = db.relationship("User", back_populates="notifications")
    flight = db.relationship("Flight", back_populates="notifications")

    __table_args__ = (
        # Composite index for fast unread-notification polling (WBS 3.2.2)
        db.Index("ix_notifications_user_unread", "user_id", "is_read", "created_at"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "flight_id": self.flight_id,
            "message": self.message,
            "alert_type": self.alert_type,
            "is_read": self.is_read,
            "created_at": (
                self.created_at.strftime("%Y-%m-%d %H:%M")
                if self.created_at
                else None
            ),
        }