import hashlib
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# AES-256 Password Helper (NFR 4)
SECRET_KEY_256 = hashlib.sha256(b"koh-i-noor-se480-secret-key").digest()
FIXED_IV = hashlib.md5(b"koh-i-noor-iv").digest()

def hash_password_aes256(plain_password: str) -> str:
    cipher = AES.new(SECRET_KEY_256, AES.MODE_CBC, FIXED_IV)
    padded_data = pad(plain_password.encode("utf-8"), AES.block_size)
    return cipher.encrypt(padded_data).hex()

class Flight(db.Model):
    __tablename__ = "flights"
    id = db.Column(db.Integer, primary_key=True)
    flight_number = db.Column(db.String(12), nullable=False, index=True)
    destination = db.Column(db.String(80), nullable=False, index=True)
    departure_time = db.Column(db.DateTime, nullable=False, index=True)
    arrival_time = db.Column(db.DateTime, nullable=False)
    price = db.Column(db.Numeric(8, 2), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="On Time")

    __table_args__ = (
        db.Index("idx_flight_search", "destination", "departure_time", "price"),
    )

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)

class FavoriteFlight(db.Model):
    __tablename__ = "favorite_flights"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    flight_id = db.Column(db.Integer, db.ForeignKey("flights.id"), nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "flight_id", name="unique_user_flight"),)

class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    flight_id = db.Column(db.Integer, db.ForeignKey("flights.id"), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    alert_type = db.Column(db.String(20), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())