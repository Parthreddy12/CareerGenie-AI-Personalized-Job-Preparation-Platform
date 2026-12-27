import hmac
import logging
import os
import sqlite3
import sys
import threading
import time
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, make_response, redirect, request, send_from_directory, session
from flask_cors import CORS

# Make both `python backend/app.py` and `import backend.app` work consistently.
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Load environment variables (.env sits in the project root; backend/.env is optional override)
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("careergenie")

try:
    from aptitude import get_summary as get_aptitude_summary, init_aptitude
<<<<<<< HEAD
    from jobprep_routes import get_summary as get_jobprep_summary, init_jobprep
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
    from routes.resume_routes import resume_bp
    from coding_module import init_coding
    from interview_agent import register_interview
    from interview_agent.routes import current_user_id as interview_user_id, manager as interview_manager
except ModuleNotFoundError:
    from .aptitude import get_summary as get_aptitude_summary, init_aptitude
<<<<<<< HEAD
    from .jobprep_routes import get_summary as get_jobprep_summary, init_jobprep
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
    from .routes.resume_routes import resume_bp
    from .coding_module import init_coding
    from .interview_agent import register_interview
    from .interview_agent.routes import current_user_id as interview_user_id, manager as interview_manager

# Initialize the SINGLE unified Flask application
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "uploads")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

<<<<<<< HEAD
_cors_origins = [
    "http://127.0.0.1:5000", "http://localhost:5000",
    "http://127.0.0.1:5500", "http://localhost:5500",
    "http://127.0.0.1:5501", "http://localhost:5501",
    "http://127.0.0.1:5502", "http://localhost:5502",
    "http://127.0.0.1:8000", "http://localhost:8000",
]
_extra_origin = (os.getenv("ALLOWED_ORIGIN") or "").strip()
if _extra_origin and _extra_origin not in _cors_origins:
    _cors_origins.append(_extra_origin)

=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
# Same-origin requests need no CORS, while keeping local dev origins allowed if needed.
CORS(
    app,
    supports_credentials=True,
<<<<<<< HEAD
    origins=_cors_origins,
=======
    origins=[
        "http://127.0.0.1:5000", "http://localhost:5000",
        "http://127.0.0.1:5500", "http://localhost:5500",
        "http://127.0.0.1:5501", "http://localhost:5501",
        "http://127.0.0.1:5502", "http://localhost:5502",
        "http://127.0.0.1:8000", "http://localhost:8000",
    ],
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
)

FRONTEND_DIR = PROJECT_ROOT / "frontend"

# Register all integrated modules on this single Flask process:
# 1. Resume Analysis (/api/upload-resume, /api/analyze-resume, /api/resume/latest)
app.register_blueprint(resume_bp)

# 2. AI Interview (/api/interview/*) - works directly in dev mode (or enforces login when INTERVIEW_ALLOW_DEV_USER=0)
register_interview(app)

# 3. Coding Practice (/coding, /coding/static/*, /api/coding/*)
init_coding(
    app,
    DATABASE_URL=os.getenv("CODING_DATABASE_URL", f"sqlite:///{(BASE_DIR / 'coding.db').as_posix()}"),
    AUTH_MODE=os.getenv("CODING_AUTH_MODE", "dev"),
    LOGIN_URL=os.getenv("CODING_LOGIN_URL", "/frontend/Login.html"),
    CODE_RUNNER=os.getenv("CODE_RUNNER", "local"),
)


def aptitude_db():
    """Return a new DB-API connection for Aptitude attempts (SQLite by default, or MySQL)."""
    if os.getenv("INTERVIEW_STORAGE", "sqlite").strip().lower() == "mysql":
        import pymysql
        return pymysql.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "careergenie"),
            charset="utf8mb4",
        )
    db_path = os.getenv("APTITUDE_SQLITE_PATH", str(BASE_DIR / "aptitude.db"))
    return sqlite3.connect(db_path, timeout=10)


def aptitude_user_id():
    """Use the logged-in session user when available; allow demo-user in dev mode."""
    uid = interview_user_id()
    if uid:
        return uid
    if os.getenv("APTITUDE_AUTH_MODE", "dev").strip().lower() == "dev":
        return "demo-user"
    return None


# 4. Aptitude Test (/api/aptitude/*)
init_aptitude(app, aptitude_db, aptitude_user_id)


<<<<<<< HEAD
def jobprep_db():
    """Reuse the main CareerGenie database (MySQL when configured, else backend/careergenie.db)."""
    if os.getenv("INTERVIEW_STORAGE", "sqlite").strip().lower() == "mysql":
        import pymysql
        return pymysql.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "careergenie"),
            charset="utf8mb4",
        )
    db_path = os.getenv("INTERVIEW_SQLITE_PATH", str(BASE_DIR / "careergenie.db"))
    return sqlite3.connect(db_path, timeout=10)


def jobprep_user_id():
    """Respect CareerGenie's session/JWT authentication.

    When JOBPREP_AUTH_MODE=session, require a verified session/JWT user even if
    INTERVIEW_ALLOW_DEV_USER is enabled. Otherwise follow interview_user_id()
    (which enforces login whenever INTERVIEW_ALLOW_DEV_USER=0).
    """
    if os.getenv("JOBPREP_AUTH_MODE", "dev").strip().lower() == "session":
        for key in ("user_id", "uid", "id"):
            if session.get(key):
                return str(session[key])
        auth = request.headers.get("Authorization", "")
        secret = os.getenv("JWT_SECRET_KEY") or os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY")
        if auth.startswith("Bearer ") and secret:
            try:
                import jwt
                payload = jwt.decode(auth[7:], secret, algorithms=["HS256"])
                uid = (
                    payload.get("user_id") or payload.get("id") or payload.get("sub")
                    or (payload.get("identity") if not isinstance(payload.get("identity"), dict) else payload["identity"].get("id"))
                )
                if uid:
                    return str(uid)
            except Exception:
                return None
        return None
    return interview_user_id()


def _jobprep_get_resume(uid):
    return interview_manager().store.get_resume(uid)


# 5. Job Preparation (/api/jobprep/*, /job-preparation)
_jobprep_storage = "mysql" if os.getenv("INTERVIEW_STORAGE", "sqlite").strip().lower() == "mysql" else "sqlite"
init_jobprep(app, jobprep_db, jobprep_user_id, get_resume_fn=_jobprep_get_resume, storage_kind=_jobprep_storage)


=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
def _no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response


# ---------------------------------------------------------------------------
# Entry point & static frontend routes (single unified server)
# ---------------------------------------------------------------------------
@app.route("/")
def home():
    accept = request.headers.get("Accept", "")
    if "text/html" in accept and "application/json" not in accept.split(",")[0]:
        return redirect("/frontend/home.html")
    return jsonify({
        "message": "CareerGenie AI Unified Backend is Running!",
        "status": "success",
        "frontend_url": "/frontend/home.html",
        "unified": True,
    })


@app.route("/frontend/Ai-interview.html")
def protected_interview_page():
    """Require authenticated login before serving the AI Interview workspace."""
    if not interview_user_id():
        return redirect("/frontend/Login.html?next=/frontend/Ai-interview.html")
    resp = make_response(send_from_directory(FRONTEND_DIR, "Ai-interview.html"))
    return _no_store(resp)


@app.route("/frontend/Interview.html")
def legacy_interview_redirect():
    return redirect("/frontend/Ai-interview.html")


@app.route("/frontend/")
def frontend_index():
    return redirect("/frontend/home.html")


@app.route("/frontend/js/<path:filename>")
def frontend_js(filename):
    return send_from_directory(FRONTEND_DIR / "js", filename)


@app.route("/frontend/<path:filename>")
def frontend_file(filename):
    """Serve the unified CareerGenie AI website from the main Flask origin."""
    return send_from_directory(FRONTEND_DIR, filename)


# ---------------------------------------------------------------------------
# Health & configuration checks
# ---------------------------------------------------------------------------
@app.route("/api/health")
def health():
    try:
        storage_kind = interview_manager().store.kind
    except Exception:
        storage_kind = "error"
    return jsonify({
        "status": "success",
        "message": "Backend is working!",
        "unified": True,
        "gemini_configured": bool((os.getenv("GEMINI_API_KEY") or "").strip()),
        "modules": {
            "resume": True,
            "aptitude": "aptitude" in app.extensions,
            "coding": "cg_coding" in app.extensions,
            "interview": "interview_agent" in app.blueprints,
<<<<<<< HEAD
            "job_preparation": "jobprep" in app.extensions,
            "adzuna_configured": bool((os.getenv("ADZUNA_APP_ID") or "").strip() and (os.getenv("ADZUNA_APP_KEY") or "").strip()),
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
            "interview_storage": storage_kind,
        },
    })


@app.route("/api/check-config")
def check_config():
    return jsonify({
        "gemini_configured": bool((os.getenv("GEMINI_API_KEY") or "").strip()),
        "unified": True,
    })


@app.route("/api/interview/status", methods=["GET"])
def interview_status():
    return jsonify({
        "success": True,
        "running": True,
        "ready": True,
        "integrated": True,
        "storage": interview_manager().store.kind,
        "gemini_configured": bool((os.getenv("GEMINI_API_KEY") or "").strip()),
        "frontend_url": "/frontend/Ai-interview.html",
    })


@app.route("/api/interview/launch", methods=["POST"])
def launch_interview():
    authenticated = bool(interview_user_id())
    return jsonify({
        "success": True,
        "integrated": True,
        "authenticated": authenticated,
        "message": "AI Interview is integrated into the main CareerGenie AI server.",
        "url": "/frontend/Ai-interview.html" if authenticated else "/frontend/Login.html?next=/frontend/Ai-interview.html",
    })


# ---------------------------------------------------------------------------
# Dashboard summary (used by Progress-Dashboard.html)
# ---------------------------------------------------------------------------
@app.route("/api/dashboard/summary", methods=["GET"])
def dashboard_summary():
    uid = interview_user_id()
    if not uid:
        return jsonify({"status": "error", "message": "Please log in to view your progress."}), 401

    store = interview_manager().store
    interviews = store.list_sessions(uid, limit=50)
    completed = [i for i in interviews if i.get("status") == "completed"]
    scored = [i["overall_score"] for i in completed if i.get("overall_score") is not None]
    avg_score = round(sum(scored) / len(scored), 1) if scored else None

    resume_rec = store.get_resume(uid)
    resume_summary = (
        {
            "uploaded": True,
            "original_filename": resume_rec["original_filename"],
            "ats_score": resume_rec["ats_score"],
            "rating": resume_rec["rating"],
            "skills_count": len(resume_rec["skills"]),
            "updated_at": resume_rec["updated_at"],
        }
        if resume_rec
        else {"uploaded": False, "ats_score": None, "rating": "", "skills_count": 0}
    )

    coding_solved = 0
    coding_total = 0
    coding_ext = app.extensions.get("cg_coding")
    if coding_ext:
        coding_uid = "demo-user" if coding_ext["config"]["AUTH_MODE"] == "dev" else uid
        try:
            rows = coding_ext["db"].all(
                "SELECT problem_id, verdict FROM cc_submissions WHERE user_id = ?",
                (coding_uid,),
            )
            coding_total = len(rows)
            coding_solved = len({r["problem_id"] for r in rows if r.get("verdict") == "Accepted"})
        except Exception:
            log.exception("Failed to read coding stats for dashboard")

    aptitude_summary = {"attempts": 0, "average": 0, "best": 0, "history": []}
    if "aptitude" in app.extensions:
        conn = None
        try:
            conn = aptitude_db()
            aptitude_summary = get_aptitude_summary(conn, uid)
        except Exception:
            log.exception("Failed to read aptitude stats for dashboard")
        finally:
            if conn is not None:
                conn.close()

<<<<<<< HEAD
    jobprep_summary = {"saved_jobs": 0, "applied_jobs": 0, "match_runs": 0, "best_match_score": None, "recent_saved": []}
    if "jobprep" in app.extensions:
        jp_conn = None
        try:
            jp_conn = jobprep_db()
            jobprep_summary = get_jobprep_summary(jp_conn, uid)
        except Exception:
            log.exception("Failed to read job preparation stats for dashboard")
        finally:
            if jp_conn is not None:
                jp_conn.close()

=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
    return _no_store(jsonify({
        "status": "success",
        "user_id": uid,
        "interviews": {
            "total": len(interviews),
            "completed": len(completed),
            "average_score": avg_score,
            "recent": interviews[:5],
        },
        "resume": resume_summary,
        "coding": {
            "solved": coding_solved,
            "submissions": coding_total,
        },
        "aptitude": aptitude_summary,
<<<<<<< HEAD
        "job_preparation": jobprep_summary,
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
    }))


@app.route("/api/application/shutdown", methods=["POST"])
def shutdown_application():
    """Stop the unified CareerGenie AI server through an explicit local action."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"success": False, "message": "Shutdown is available only locally."}), 403

    def stop_server():
        time.sleep(0.35)  # allow the HTTP response to reach the browser first
        os._exit(0)

    threading.Thread(target=stop_server, name="careergenie-shutdown", daemon=True).start()
    return jsonify({
        "success": True,
        "message": "CareerGenie AI server is shutting down.",
    })


# ---------------------------------------------------------------------------
# Authentication (used by Login.html, home.js, Ai-interview.html)
# ---------------------------------------------------------------------------
@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json(silent=True) or {}
    user_id = (data.get("user_id") or "").strip()
    password = data.get("password") or ""

    admin_user = os.getenv("ADMIN_USER_ID") or ""
    admin_pass = os.getenv("ADMIN_PASSWORD") or ""
    if not admin_user or not admin_pass:
        return jsonify({
            "status": "error",
            "message": "Login is not configured. Set ADMIN_USER_ID and ADMIN_PASSWORD in .env.",
        }), 500

    if hmac.compare_digest(user_id, admin_user) and hmac.compare_digest(password, admin_pass):
        session.clear()
        session["user_id"] = user_id
        return jsonify({
            "status": "success",
            "message": "Login successful!",
            "user_id": user_id,
        })

    return jsonify({"status": "error", "message": "Invalid username or password."}), 401


@app.route("/api/auth/status")
def auth_status():
    uid = interview_user_id()
    return _no_store(jsonify(authenticated=bool(uid), user_id=uid))


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"status": "success", "message": "Logged out."})


# Handle file size errors
@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "status": "error",
        "message": "File is too large. Maximum size is 5 MB.",
    }), 413


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    log.info("Starting unified CareerGenie AI server on http://%s:%s", host, port)
    log.info("Open http://%s:%s/frontend/home.html in your browser", host, port)
    # Keep a single process on Windows (no reloader child process issues).
    if os.getenv("OPEN_BROWSER") == "1":
        browser_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
        target_url = f"http://{browser_host}:{port}/frontend/home.html"
        health_url = f"http://{browser_host}:{port}/api/health"

        def _open_browser():
            import urllib.request
            import webbrowser
            for _ in range(30):
                time.sleep(0.4)
                try:
                    with urllib.request.urlopen(health_url, timeout=1) as resp:
                        if resp.status == 200:
                            webbrowser.open(target_url)
                            return
                except Exception:
                    pass

        threading.Thread(target=_open_browser, name="careergenie-browser", daemon=True).start()

    app.run(host=host, port=port, debug=False, use_reloader=False)
