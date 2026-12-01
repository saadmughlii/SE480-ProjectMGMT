import os
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from models import db, VALID_FLIGHT_STATUSES
from flight_filters import search_flights
from favorites_api import favorites_bp
from notifications_api import notifications_bp

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "koh-i-noor-secret-key")

app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:admin@localhost:5432/kohinoor_db",
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_pre_ping": True,
    "pool_size": 10,
    "max_overflow": 20,
}

db.init_app(app)
app.register_blueprint(favorites_bp)
app.register_blueprint(notifications_bp)


@app.cli.command("reset-db")
def reset_db():
    """Drop and recreate all tables and indexes in PostgreSQL."""
    db.drop_all()
    db.create_all()
    print("Database schema and indexes recreated successfully.")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if username == "admin" and password == "admin":
            session["logged_in"] = True
            return redirect(url_for("index"))
        else:
            error = "Invalid username or password. Try admin / admin."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.pop("logged_in", None)
    session.pop("user_id", None)
    return redirect(url_for("login"))


@app.route("/")
def index():
    if not session.get("logged_in") and session.get("user_id") is None:
        return redirect(url_for("login"))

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

    return render_template(
        "index.html",
        flights=flights,
        applied_filters=applied_filters,
        filter_error=filter_error,
        valid_statuses=VALID_FLIGHT_STATUSES,
        result=result,
    )


@app.route("/api/flights", methods=["GET"])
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