from flask import Blueprint, jsonify, request, session
from sqlalchemy.exc import IntegrityError
from models import (
    db,
    Flight,
    User,
    FavoriteFlight,
    MAX_FAVORITES_PER_USER,
    VALID_FLIGHT_STATUSES,
    hash_password_aes256,
)

favorites_bp = Blueprint("favorites", __name__, url_prefix="/api/favorites")

STATUS_LOOKUP = {status.lower(): status for status in VALID_FLIGHT_STATUSES}


def _get_current_user_id():
    """
    Resolve the authenticated user's ID from the Flask session.
    Supports Elias's WBS 3.1.1 session['user_id'] directly, and falls back
    to the default 'admin' user while the temporary login in app.py is active.
    """
    user_id = session.get("user_id")
    if user_id is not None:
        user = db.session.get(User, user_id)
        return user.id if user else None

    if session.get("logged_in"):
        admin_user = User.query.filter_by(username="admin").first()
        if not admin_user:
            admin_user = User(
                username="admin",
                password_hash=hash_password_aes256("admin"),
            )
            db.session.add(admin_user)
            db.session.commit()
        session["user_id"] = admin_user.id
        return admin_user.id

    return None


@favorites_bp.route("", methods=["GET"])
def list_favorites():
    """Return all favorite flights for the logged-in user (max 25)."""
    user_id = _get_current_user_id()
    if user_id is None:
        return jsonify({"error": "Authentication required."}), 401

    favorites = (
        FavoriteFlight.query.filter_by(user_id=user_id)
        .order_by(FavoriteFlight.created_at.desc(), FavoriteFlight.id.desc())
        .all()
    )

    return jsonify(
        {
            "count": len(favorites),
            "max_limit": MAX_FAVORITES_PER_USER,
            "remaining_slots": max(0, MAX_FAVORITES_PER_USER - len(favorites)),
            "favorites": [fav.to_dict() for fav in favorites],
        }
    ), 200


@favorites_bp.route("/<int:flight_id>", methods=["GET"])
def get_favorite(flight_id):
    """Fetch a single favorite entry by flight_id for the logged-in user."""
    user_id = _get_current_user_id()
    if user_id is None:
        return jsonify({"error": "Authentication required."}), 401

    favorite = FavoriteFlight.query.filter_by(
        user_id=user_id, flight_id=flight_id
    ).first()
    if not favorite:
        return jsonify({"error": "Flight is not in your favorites."}), 404

    return jsonify({"favorite": favorite.to_dict()}), 200


@favorites_bp.route("", methods=["POST"])
def add_favorite():
    """
    Add a flight to the logged-in user's favorites.
    Request JSON: {"flight_id": <int>}
    Enforces MAX_FAVORITES_PER_USER (25) and prevents duplicates.
    """
    user_id = _get_current_user_id()
    if user_id is None:
        return jsonify({"error": "Authentication required."}), 401

    payload = request.get_json(silent=True) or {}
    flight_id = payload.get("flight_id")

    if isinstance(flight_id, bool) or not isinstance(flight_id, int) or flight_id < 1:
        return jsonify({"error": "A valid positive integer 'flight_id' is required."}), 400

    flight = db.session.get(Flight, flight_id)
    if not flight:
        return jsonify({"error": f"Flight {flight_id} not found."}), 404

    existing = FavoriteFlight.query.filter_by(
        user_id=user_id, flight_id=flight_id
    ).first()
    if existing:
        return jsonify({"error": "Flight is already in your favorites."}), 409

    current_count = FavoriteFlight.query.filter_by(user_id=user_id).count()
    if current_count >= MAX_FAVORITES_PER_USER:
        return jsonify(
            {
                "error": f"Maximum limit of {MAX_FAVORITES_PER_USER} favorite flights reached.",
                "count": current_count,
                "max_limit": MAX_FAVORITES_PER_USER,
            }
        ), 400

    favorite = FavoriteFlight(
        user_id=user_id,
        flight_id=flight.id,
        # Seed baseline status so WBS 3.2.1 only alerts on actual status changes
        last_notified_status=flight.status,
    )

    try:
        db.session.add(favorite)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Flight is already in your favorites."}), 409

    return jsonify(
        {
            "message": "Flight added to favorites.",
            "count": current_count + 1,
            "max_limit": MAX_FAVORITES_PER_USER,
            "favorite": favorite.to_dict(),
        }
    ), 201


@favorites_bp.route("/<int:flight_id>", methods=["PATCH"])
def update_favorite(flight_id):
    """
    Update last_notified_status for a favorited flight (supports WBS 3.2.1 polling).
    Request JSON: {"last_notified_status": "Delayed"}
    """
    user_id = _get_current_user_id()
    if user_id is None:
        return jsonify({"error": "Authentication required."}), 401

    favorite = FavoriteFlight.query.filter_by(
        user_id=user_id, flight_id=flight_id
    ).first()
    if not favorite:
        return jsonify({"error": "Flight is not in your favorites."}), 404

    payload = request.get_json(silent=True) or {}
    raw_status = (payload.get("last_notified_status") or "").strip()
    canonical_status = STATUS_LOOKUP.get(raw_status.lower())

    if not canonical_status:
        valid_list = ", ".join(VALID_FLIGHT_STATUSES)
        return jsonify(
            {
                "error": f"Invalid 'last_notified_status'. Valid options: {valid_list}."
            }
        ), 400

    favorite.last_notified_status = canonical_status
    db.session.commit()

    return jsonify(
        {
            "message": "Favorite updated.",
            "favorite": favorite.to_dict(),
        }
    ), 200


@favorites_bp.route("/<int:flight_id>", methods=["DELETE"])
def remove_favorite(flight_id):
    """Remove a flight from the logged-in user's favorites."""
    user_id = _get_current_user_id()
    if user_id is None:
        return jsonify({"error": "Authentication required."}), 401

    favorite = FavoriteFlight.query.filter_by(
        user_id=user_id, flight_id=flight_id
    ).first()
    if not favorite:
        return jsonify({"error": "Flight is not in your favorites."}), 404

    db.session.delete(favorite)
    db.session.commit()

    remaining_count = FavoriteFlight.query.filter_by(user_id=user_id).count()
    return jsonify(
        {
            "message": "Flight removed from favorites.",
            "flight_id": flight_id,
            "count": remaining_count,
            "max_limit": MAX_FAVORITES_PER_USER,
        }
    ), 200