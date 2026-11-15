from flask import Flask, redirect, render_template, request, session, url_for
from models import db, Flight

app = Flask(__name__)
app.secret_key = "koh-i-noor-secret-key"  # Required for Flask sessions

# Update with your local PostgreSQL credentials and password
app.config["SQLALCHEMY_DATABASE_URI"] = (
    "postgresql://postgres:admin@localhost:5432/kohinoor_db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)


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

  flights = Flight.query.order_by(Flight.departure_time.asc()).all()
  return render_template("index.html", flights=flights)


if __name__ == "__main__":
  with app.app_context():
    db.create_all()
  app.run(debug=True)