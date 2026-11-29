import os
from flask import Flask, redirect, render_template, request, session, url_for
from models import db, Flight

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
    return redirect(url_for("login"))


@app.route("/")
def index():
    if not session.get("logged_in"):
        return redirect(url_for("login"))

    # Limit default view so 100k+ seeded rows do not stall initial page load
    flights = Flight.query.order_by(Flight.departure_time.asc()).limit(100).all()
    return render_template("index.html", flights=flights)


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)