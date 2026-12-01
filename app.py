import logging

import click
from flask import Flask, jsonify, render_template, request, session

import config
from auth import auth_bp, get_current_user_id, login_required
from favorites_api import favorites_bp
from flight_filters import search_flights
from models import FavoriteFlight, MAX_FAVORITES_PER_USER, VALID_FLIGHT_STATUSES, db
from notifications_api import notifications_bp

logging.basicConfig(level=logging.INFO)

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # blocks cross-site POST/PATCH/DELETE

app.config["SQLALCHEMY_DATABASE_URI"] = config.DATABASE_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_pre_ping": True,
    "pool_size": 10,
    "max_overflow": 20,
}

db.init_app(app)
app.register_blueprint(auth_bp)
app.register_blueprint(favorites_bp)
app.register_blueprint(notifications_bp)


@app.context_processor
def inject_session_info():
    return {
        "logged_in": session.get("user_id") is not None,
        "current_username": session.get("username"),
    }


# ------------------------------------------------------------------ CLI commands
@app.cli.command("reset-db")
def reset_db():
    """Drop and recreate all tables and indexes (wipes all data)."""
    db.drop_all()
    db.create_all()
    print("Database schema and indexes recreated successfully.")


@app.cli.command("seed-db")
@click.option("--count", default=2000, show_default=True, help="Flights to create.")
@click.option("--clear", is_flag=True, help="Delete existing flights first.")
def seed_db(count, clear):
    """Create demo flights and the demo user (admin / admin)."""
    from seed import ensure_demo_user, seed_flights

    db.create_all()
    created = seed_flights(count, clear=clear)
    made_user = ensure_demo_user()
    print(f"Seeded {created} flights.")
    if made_user:
        print("Created demo user: admin / admin")


@app.cli.command("poll-once")
def poll_once():
    """Run one status-poll cycle right now (handy for demos and testing)."""
    from poller import poll_job

    print(f"{poll_job()} flight(s) changed status.")


# ------------------------------------------------------------------------ pages
@app.route("/")
@login_required
def index():
    filter_error = None
    result = None
    try:
        result = search_flights(request.args)
        flights = result["items"]
        applied_filters = result["applied_filters"]
    except ValueError as exc:
        filter_error = str(exc)
        flights = []
        applied_filters = request.args

    favorite_ids = {
        row.flight_id
        for row in FavoriteFlight.query.filter_by(user_id=get_current_user_id())
    }
    return render_template(
        "index.html",
        flights=flights,
        applied_filters=applied_filters,
        filter_error=filter_error,
        valid_statuses=VALID_FLIGHT_STATUSES,
        result=result,
        favorite_ids=favorite_ids,
        max_favorites=MAX_FAVORITES_PER_USER,
    )


@app.route("/favorites")
@login_required
def favorites_page():
    favorites = (
        FavoriteFlight.query.filter_by(user_id=get_current_user_id())
        .order_by(FavoriteFlight.created_at.desc(), FavoriteFlight.id.desc())
        .all()
    )
    return render_template(
        "favorites.html", favorites=favorites, max_favorites=MAX_FAVORITES_PER_USER
    )


@app.route("/contact")
def contact():
    return render_template("contact.html")


# -------------------------------------------------------------------------- API
@app.route("/api/flights", methods=["GET"])
@login_required
def get_flights():
    """
    Dynamic multi-parameter flight search endpoint (WBS 2.1.1 / FR 02).
    Example:
      GET /api/flights?destination=JFK&date=2026-12-01&status=Delayed&flight_number=KN
    """
    try:
        result = search_flights(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(
        {
            "count": len(result["items"]),
            "total": result["total"],
            "page": result["page"],
            "per_page": result["per_page"],
            "total_pages": result["total_pages"],
            "applied_filters": result["applied_filters"],
            "flights": [f.to_dict() for f in result["items"]],
        }
    ), 200


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
