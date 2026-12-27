"""CareerGenie AI - Centralized Authentication & CSRF Blueprint.

Single source of truth for authentication across ALL modules using the
`users` table (MySQL `CareerGenie` database, or SQLite in local test mode).
Passwords are hashed with Werkzeug (`generate_password_hash` / `check_password_hash`).
"""
import hmac
import logging
import re
import secrets
from functools import wraps

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

try:
    import db as cg_db
except ImportError:
    from . import db as cg_db

log = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def ensure_csrf_token():
    token = session.get("csrf_token")
    if not token or not isinstance(token, str) or len(token) < 20:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def set_csrf_cookie(response, token=None):
    tok = token or ensure_csrf_token()
    response.set_cookie(
        "cg_csrf",
        tok,
        httponly=False,
        samesite="Lax",
        secure=bool(request.is_secure),
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def verify_csrf():
    """Validate CSRF token header on state-changing requests."""
    expected = session.get("csrf_token")
    provided = request.headers.get("X-CSRF-Token") or request.headers.get("X-CSRFToken") or ""
    if not expected or not provided:
        return False
    return hmac.compare_digest(str(expected), str(provided))


def _serialize_user(row):
    if not row:
        return None
    created = row.get("created_at")
    updated = row.get("updated_at")
    return {
        "id": int(row["id"]),
        "full_name": row["full_name"],
        "username": row["username"],
        "email": row["email"],
        "created_at": created.isoformat() if hasattr(created, "isoformat") else str(created or ""),
        "updated_at": updated.isoformat() if hasattr(updated, "isoformat") else str(updated or ""),
    }


def get_session_user():
    """Return the authenticated user dict from the DB, or None if unauthenticated."""
    raw_id = session.get("user_id")
    uid = cg_db.int_user_id(raw_id)
    if uid is None:
        return None
    with cg_db.get_conn() as conn:
        row = cg_db.execute(
            conn,
            "SELECT id, full_name, username, email, created_at, updated_at FROM users WHERE id = ?",
            (uid,),
            fetch="one",
        )
    if not row:
        session.clear()
        return None
    return _serialize_user(row)


def current_authenticated_user_id():
    """Strict authenticated users.id (string) from server-side session."""
    raw_id = session.get("user_id")
    uid = cg_db.int_user_id(raw_id)
    return str(uid) if uid is not None else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        uid = current_authenticated_user_id()
        if not uid:
            return jsonify({"status": "error", "error": "Please log in to continue.", "message": "Please log in to continue."}), 401
        return fn(*args, **kwargs)
    return wrapper


def _json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify({"status": "error", "message": "Expected a JSON request body."}), 400)
    return data, None


@auth_bp.get("/api/auth/csrf")
def get_csrf():
    token = ensure_csrf_token()
    return set_csrf_cookie(jsonify({"status": "success", "csrf_token": token}), token)


@auth_bp.get("/api/auth/status")
def auth_status():
    user = get_session_user()
    token = ensure_csrf_token()
    payload = {
        "authenticated": user is not None,
        "user_id": user["id"] if user else None,
        "username": user["username"] if user else None,
        "full_name": user["full_name"] if user else None,
        "user": user,
        "csrf_token": token,
    }
    return set_csrf_cookie(jsonify(payload), token)


@auth_bp.get("/api/auth/me")
@login_required
def auth_me():
    user = get_session_user()
    if not user:
        return jsonify({"status": "error", "message": "Please log in to continue."}), 401
    resp = jsonify({"status": "success", "user": user})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@auth_bp.post("/api/auth/register")
def register():
    data, err = _json_body()
    if err:
        return err

    full_name = " ".join(str(data.get("full_name") or "").split())
    username = str(data.get("username") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    confirm = data.get("confirm_password")

    if len(full_name) < 2 or len(full_name) > 120:
        return jsonify({"status": "error", "message": "Full name must be between 2 and 120 characters."}), 400
    if not USERNAME_RE.match(username):
        return jsonify({
            "status": "error",
            "message": "Username must be 3-40 characters using letters, numbers, dots, underscores, or hyphens.",
        }), 400
    if len(email) > 160 or not EMAIL_RE.match(email):
        return jsonify({"status": "error", "message": "Please enter a valid email address."}), 400
    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        return jsonify({"status": "error", "message": "Password must be between 8 and 128 characters."}), 400
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return jsonify({"status": "error", "message": "Password must contain at least one letter and one number."}), 400
    if confirm is None or password != confirm:
        return jsonify({"status": "error", "message": "Password and confirm password do not match."}), 400

    pw_hash = generate_password_hash(password)
    try:
        with cg_db.get_conn() as conn:
            dup_u = cg_db.execute(
                conn,
                "SELECT id FROM users WHERE LOWER(username) = LOWER(?)",
                (username,),
                fetch="one",
            )
            if dup_u:
                return jsonify({"status": "error", "message": "This username is already taken."}), 409

            dup_e = cg_db.execute(
                conn,
                "SELECT id FROM users WHERE LOWER(email) = LOWER(?)",
                (email,),
                fetch="one",
            )
            if dup_e:
                return jsonify({"status": "error", "message": "An account with this email already exists."}), 409

            new_id = cg_db.execute(
                conn,
                "INSERT INTO users (full_name, username, email, password_hash) VALUES (?, ?, ?, ?)",
                (full_name, username, email, pw_hash),
                fetch="lastrowid",
            )
            user_row = cg_db.execute(
                conn,
                "SELECT id, full_name, username, email, created_at, updated_at FROM users WHERE id = ?",
                (new_id,),
                fetch="one",
            )
    except Exception as exc:
        if cg_db.is_integrity_error(exc):
            return jsonify({"status": "error", "message": "Username or email is already registered."}), 409
        log.exception("Registration failed")
        return jsonify({"status": "error", "message": "Could not create account. Please try again."}), 500

    user = _serialize_user(user_row)
    return jsonify({
        "status": "success",
        "message": "Account created successfully! Please log in.",
        "user": user,
    }), 201


@auth_bp.post("/api/auth/login")
@auth_bp.post("/api/admin/login")
def login():
    data, err = _json_body()
    if err:
        return err

    identifier = str(
        data.get("identifier") or data.get("username") or data.get("email") or data.get("user_id") or ""
    ).strip()
    password = data.get("password") or ""

    if not identifier or not isinstance(password, str) or not password:
        return jsonify({"status": "error", "message": "Please enter your username/email and password."}), 400

    try:
        with cg_db.get_conn() as conn:
            row = cg_db.execute(
                conn,
                "SELECT id, full_name, username, email, password_hash, created_at, updated_at "
                "FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
                (identifier, identifier),
                fetch="one",
            )
    except Exception:
        log.exception("Login query failed")
        return jsonify({"status": "error", "message": "Unable to sign in right now. Please try again."}), 500

    if not row or not check_password_hash(row["password_hash"], password):
        return jsonify({"status": "error", "message": "Invalid username/email or password."}), 401

    session.clear()
    session.permanent = True
    session["user_id"] = int(row["id"])
    session["username"] = row["username"]
    token = ensure_csrf_token()
    user = _serialize_user(row)

    resp = jsonify({
        "status": "success",
        "message": "Login successful!",
        "user_id": user["id"],
        "username": user["username"],
        "full_name": user["full_name"],
        "user": user,
        "csrf_token": token,
    })
    return set_csrf_cookie(resp, token)


@auth_bp.post("/api/auth/logout")
@auth_bp.post("/api/logout")
def logout():
    session.clear()
    resp = jsonify({"status": "success", "message": "Logged out successfully."})
    resp.delete_cookie("cg_csrf", path="/")
    resp.headers["Cache-Control"] = "no-store"
    return resp
