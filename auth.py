"""Authentication: session helpers plus login / register / logout routes."""
import re
from functools import wraps

from flask import (
    Blueprint, jsonify, redirect, render_template, request, session, url_for,
)
from sqlalchemy.exc import IntegrityError

from models import User, db, hash_password_aes256, verify_password_aes256

auth_bp = Blueprint("auth", __name__)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,50}$")
MIN_PASSWORD_LEN = 4      # relaxed so demo accounts like admin/admin still work
MAX_PASSWORD_LEN = 64     # keeps the encrypted hex within password_hash's 256 chars


def get_current_user_id():
    """Return the logged-in user's id, or None.

    Also clears the session if it points at a user that no longer exists
    (for example after `flask reset-db`).
    """
    user_id = session.get("user_id")
    if user_id is None:
        return None
    user = db.session.get(User, user_id)
    if user is None:
        session.clear()
        return None
    return user.id


def login_required(view):
    """Page routes: redirect to /login. API routes (/api/...): JSON 401."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_current_user_id() is None:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def _safe_next(target):
    """Only allow same-site relative redirects."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("index")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if get_current_user_id() is not None:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = User.query.filter_by(username=username).first()
        if user and verify_password_aes256(password, user.password_hash):
            session.clear()
            session["user_id"] = user.id
            session["username"] = user.username
            return redirect(_safe_next(request.args.get("next")))
        error = "Invalid username or password."
    return render_template("login.html", error=error)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if get_current_user_id() is not None:
        return redirect(url_for("index"))

    error = None
    username = ""
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""

        if not USERNAME_RE.match(username):
            error = "Username must be 3-50 characters: letters, numbers, . _ -"
        elif not (MIN_PASSWORD_LEN <= len(password) <= MAX_PASSWORD_LEN):
            error = f"Password must be {MIN_PASSWORD_LEN}-{MAX_PASSWORD_LEN} characters."
        elif password != confirm:
            error = "Passwords do not match."
        elif User.query.filter_by(username=username).first():
            error = "That username is already taken."
        else:
            user = User(username=username, password_hash=hash_password_aes256(password))
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:  # race with another registration
                db.session.rollback()
                error = "That username is already taken."
            else:
                session.clear()
                session["user_id"] = user.id
                session["username"] = user.username
                return redirect(url_for("index"))
    return render_template("register.html", error=error, username=username)


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
