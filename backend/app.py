"""CareerGenie AI - Unified Single-Server Flask Application.

Connects Authentication (MySQL `users`), Resume Analysis, Aptitude Test,
Coding Practice, AI Mock Interview, Job Preparation, and Progress Dashboard
under ONE Flask server and ONE authenticated `users.id`.
"""
from datetime import timedelta
import json
import logging
import os
import secrets
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlparse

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
    import db as cg_db
    from auth_routes import auth_bp, current_authenticated_user_id, get_session_user, verify_csrf
    from aptitude import get_summary as get_aptitude_summary, init_aptitude
    from jobprep_routes import get_summary as get_jobprep_summary, init_jobprep
    from routes.resume_routes import resume_bp
    from coding_module import init_coding
    from interview_agent import register_interview
    from interview_agent.routes import current_user_id as interview_user_id, manager as interview_manager
except ModuleNotFoundError:
    from . import db as cg_db
    from .auth_routes import auth_bp, current_authenticated_user_id, get_session_user, verify_csrf
    from .aptitude import get_summary as get_aptitude_summary, init_aptitude
    from .jobprep_routes import get_summary as get_jobprep_summary, init_jobprep
    from .routes.resume_routes import resume_bp
    from .coding_module import init_coding
    from .interview_agent import register_interview
    from .interview_agent.routes import current_user_id as interview_user_id, manager as interview_manager


def _coding_db_url():
    explicit = (os.getenv("CODING_DATABASE_URL") or "").strip()
    if explicit:
        return explicit
    if cg_db.is_mysql():
        cfg = cg_db.mysql_config(include_db=True)
        user = quote(cfg["user"], safe="")
        pw = quote(cfg["password"], safe="")
        return f"mysql+pymysql://{user}:{pw}@{cfg['host']}:{cfg['port']}/{cfg['database']}"
    return f"sqlite:///{cg_db.sqlite_path().as_posix()}"


def _strict_user_id():
    """Single common User ID (`users.id`) from authenticated session."""
    return current_authenticated_user_id()


def _aptitude_user_id():
    uid = _strict_user_id()
    if uid:
        return uid
    if os.getenv("APTITUDE_AUTH_MODE", "session").strip().lower() == "dev":
        return interview_user_id()
    return None


def _jobprep_user_id():
    uid = _strict_user_id()
    if uid:
        return uid
    if os.getenv("JOBPREP_AUTH_MODE", "session").strip().lower() == "dev":
        return interview_user_id()
    return None


def _no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def _ts(val):
    if val is None:
        return ""
    return val.isoformat() if hasattr(val, "isoformat") else str(val)


def _create_app():
    application = Flask(__name__)

    env_secret = (os.getenv("FLASK_SECRET_KEY") or "").strip()
    if not env_secret:
        log.warning("FLASK_SECRET_KEY is not set in .env; generating an ephemeral key for this process.")
        env_secret = secrets.token_hex(32)

    application.secret_key = env_secret
    application.config["SESSION_COOKIE_HTTPONLY"] = True
    application.config["SESSION_COOKIE_SAMESITE"] = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    application.config["SESSION_COOKIE_SECURE"] = os.getenv("SESSION_COOKIE_SECURE", "0").strip() == "1"
    application.config["PERMANENT_SESSION_LIFETIME"] = timedelta(
        hours=max(1, int((os.getenv("SESSION_LIFETIME_HOURS") or "12").strip()))
    )
    application.config["UPLOAD_FOLDER"] = os.path.join(application.root_path, "uploads")
    application.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB

    os.makedirs(application.config["UPLOAD_FOLDER"], exist_ok=True)

    cors_origins = [
        "http://127.0.0.1:5000", "http://localhost:5000",
        "http://127.0.0.1:5500", "http://localhost:5500",
        "http://127.0.0.1:5501", "http://localhost:5501",
        "http://127.0.0.1:5502", "http://localhost:5502",
        "http://127.0.0.1:8000", "http://localhost:8000",
    ]
    extra_origin = (os.getenv("ALLOWED_ORIGIN") or "").strip()
    if extra_origin and extra_origin not in cors_origins:
        cors_origins.append(extra_origin)

    CORS(application, supports_credentials=True, origins=cors_origins)

    # Ensure ALL required core + supporting database tables exist.
    cg_db.ensure_schema()

    # 0. Centralized Authentication (/api/auth/*)
    application.register_blueprint(auth_bp)

    # 1. Resume Analysis (/api/upload-resume, /api/analyze-resume, /api/resume/*)
    application.register_blueprint(resume_bp)

    # 2. AI Interview (/api/interview/*) - strict session auth by default (INTERVIEW_ALLOW_DEV_USER=0)
    register_interview(application)

    # 3. Coding Practice (/coding, /coding/static/*, /api/coding/*)
    init_coding(
        application,
        DATABASE_URL=_coding_db_url(),
        AUTH_MODE=os.getenv("CODING_AUTH_MODE", "session"),
        LOGIN_URL=os.getenv("CODING_LOGIN_URL", "/frontend/Login.html?next=/frontend/Coding.html"),
        CODE_RUNNER=os.getenv("CODE_RUNNER", "local"),
    )

    # 4. Aptitude Test (/api/aptitude/*)
    init_aptitude(application, lambda: cg_db.connect(mysql_dict=False), _aptitude_user_id)

    # 5. Job Preparation (/api/jobprep/*, /job-preparation)
    init_jobprep(
        application,
        lambda: cg_db.connect(mysql_dict=False),
        _jobprep_user_id,
        get_resume_fn=lambda uid: interview_manager().store.get_resume(uid),
        storage_kind=cg_db.storage_mode(),
    )

    return application


app = _create_app()
FRONTEND_DIR = PROJECT_ROOT / "frontend"

# ---------------------------------------------------------------------------
# Security: CSRF protection on state-changing API requests + Origin validation
# ---------------------------------------------------------------------------
_CSRF_EXEMPT_PATHS = {
    "/api/auth/login",
    "/api/admin/login",
    "/api/auth/register",
}

_PROTECTED_FRONTEND_PAGES = {
    "Progress-Dashboard.html",
    "Resume.html",
    "resume.html",
    "Aptitude.html",
    "Coding.html",
    "Ai-interview.html",
    "Job-Preparation.html",
}


@app.before_request
def security_csrf_guard():
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    if not request.path.startswith("/api/"):
        return None

    # Validate Origin header when supplied by browsers
    origin = request.headers.get("Origin")
    if origin:
        parsed = urlparse(origin)
        host_origin = f"{parsed.scheme}://{parsed.netloc}".lower()
        request_origin = f"{request.scheme}://{request.host}".lower()
        allowed = {
            request_origin,
            "http://127.0.0.1:5000", "http://localhost:5000",
            "http://127.0.0.1:5500", "http://localhost:5500",
            "http://127.0.0.1:5501", "http://localhost:5501",
            "http://127.0.0.1:5502", "http://localhost:5502",
            "http://127.0.0.1:8000", "http://localhost:8000",
        }
        extra = (os.getenv("ALLOWED_ORIGIN") or "").strip().lower()
        if extra:
            allowed.add(extra)
        if host_origin not in allowed:
            return jsonify({"status": "error", "error": "Forbidden origin.", "message": "Forbidden origin."}), 403

    if request.path in _CSRF_EXEMPT_PATHS:
        return None

    if app.config.get("WTF_CSRF_ENABLED") is False:
        return None

    if not verify_csrf():
        return jsonify({
            "status": "error",
            "error": "Invalid or missing CSRF token. Refresh the page and try again.",
            "message": "Invalid or missing CSRF token. Refresh the page and try again.",
        }), 403
    return None


@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


# ---------------------------------------------------------------------------
# Entry point & static frontend routes (protected pages enforce login)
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
        "database": cg_db.storage_mode(),
        "unified": True,
    })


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
    """Serve CareerGenie frontend pages, enforcing login on protected module pages."""
    if filename in _PROTECTED_FRONTEND_PAGES:
        if not _strict_user_id():
            # Support dev mode only if explicitly opted in
            if not (filename == "Ai-interview.html" and os.getenv("INTERVIEW_ALLOW_DEV_USER", "0") == "1"):
                return redirect(f"/frontend/Login.html?next=/frontend/{filename}")
        resp = make_response(send_from_directory(FRONTEND_DIR, filename))
        return _no_store(resp)
    return send_from_directory(FRONTEND_DIR, filename)


# ---------------------------------------------------------------------------
# Health & configuration checks
# ---------------------------------------------------------------------------
@app.route("/api/health")
def health():
    try:
        storage_kind = cg_db.storage_mode()
    except Exception:
        storage_kind = "error"
    return jsonify({
        "status": "success",
        "message": "Backend is working!",
        "unified": True,
        "database": storage_kind,
        "gemini_configured": bool((os.getenv("GEMINI_API_KEY") or "").strip()),
        "modules": {
            "auth": "auth" in app.blueprints,
            "resume": True,
            "aptitude": "aptitude" in app.extensions,
            "coding": "cg_coding" in app.extensions,
            "interview": "interview_agent" in app.blueprints,
            "job_preparation": "jobprep" in app.extensions,
            "adzuna_configured": bool((os.getenv("ADZUNA_APP_ID") or "").strip() and (os.getenv("ADZUNA_APP_KEY") or "").strip()),
            "interview_storage": storage_kind,
        },
    })


@app.route("/api/check-config")
def check_config():
    return jsonify({
        "gemini_configured": bool((os.getenv("GEMINI_API_KEY") or "").strip()),
        "database": cg_db.storage_mode(),
        "unified": True,
    })


@app.route("/api/interview/status", methods=["GET"])
def interview_status():
    return jsonify({
        "success": True,
        "running": True,
        "ready": True,
        "integrated": True,
        "storage": cg_db.storage_mode(),
        "gemini_configured": bool((os.getenv("GEMINI_API_KEY") or "").strip()),
        "frontend_url": "/frontend/Ai-interview.html",
    })


@app.route("/api/interview/launch", methods=["POST"])
def launch_interview():
    authenticated = bool(_strict_user_id())
    return jsonify({
        "success": True,
        "integrated": True,
        "authenticated": authenticated,
        "message": "AI Interview is integrated into the main CareerGenie AI server.",
        "url": "/frontend/Ai-interview.html" if authenticated else "/frontend/Login.html?next=/frontend/Ai-interview.html",
    })


# ---------------------------------------------------------------------------
# Fully Dynamic Progress Dashboard Summary (real DB records only, zero dummy data)
# ---------------------------------------------------------------------------
@app.route("/api/dashboard/summary", methods=["GET"])
def dashboard_summary():
    user = get_session_user()
    if not user:
        return jsonify({"status": "error", "message": "Please log in to view your progress."}), 401

    uid_int = int(user["id"])
    uid_str = str(uid_int)

    resume_history = []
    aptitude_scores = []
    coding_scores = []
    interview_scores = []
    jobprep_summary = {
        "saved_jobs": 0, "applied_jobs": 0, "match_runs": 0,
        "best_match_score": None, "recent_saved": [], "applications": [], "recent_matches": [],
    }
    coding_attempted = 0
    coding_solved = 0
    coding_submissions = 0
    difficulty_counts = {"Easy": 0, "Medium": 0, "Hard": 0}
    aptitude_summary = {"attempts": 0, "average": 0, "best": 0, "history": []}

    with cg_db.get_conn() as conn:
        # 1. Resume history from resume_analysis
        ra_rows = cg_db.execute(
            conn,
            "SELECT id, resume_filename, ats_score, resume_rating, analysis_feedback, uploaded_at "
            "FROM resume_analysis WHERE user_id = ? ORDER BY uploaded_at DESC, id DESC LIMIT 20",
            (uid_int,),
            fetch="all",
        )
        for r in ra_rows:
            fb_raw = r.get("analysis_feedback") or ""
            try:
                fb = json.loads(fb_raw) if fb_raw.strip().startswith("{") else {"evaluation": fb_raw}
            except Exception:
                fb = {"evaluation": fb_raw}
            resume_history.append({
                "id": int(r["id"]),
                "filename": r["resume_filename"],
                "ats_score": int(r["ats_score"]),
                "rating": r["resume_rating"] or "",
                "feedback": fb,
                "uploaded_at": _ts(r.get("uploaded_at")),
            })

        # 2. Aptitude scores from aptitude_scores
        apt_rows = cg_db.execute(
            conn,
            "SELECT id, total_questions, correct_answers, score, percentage, category, difficulty, test_date "
            "FROM aptitude_scores WHERE user_id = ? ORDER BY test_date DESC, id DESC LIMIT 30",
            (uid_int,),
            fetch="all",
        )
        for r in apt_rows:
            aptitude_scores.append({
                "id": int(r["id"]),
                "total_questions": int(r["total_questions"]),
                "correct_answers": int(r["correct_answers"]),
                "score": float(r["score"]),
                "percentage": float(r["percentage"]),
                "category": r.get("category") or "mixed",
                "difficulty": r.get("difficulty") or "easy",
                "test_date": _ts(r.get("test_date")),
            })
        if aptitude_scores:
            pcts = [a["percentage"] for a in aptitude_scores]
            aptitude_summary = {
                "attempts": len(aptitude_scores),
                "average": round(sum(pcts) / len(pcts), 1),
                "best": round(max(pcts), 1),
                "latest": aptitude_scores[0],
                "history": aptitude_scores,
            }
        else:
            aptitude_summary = {"attempts": 0, "average": 0, "best": 0, "latest": None, "history": []}

        # 3. Coding scores from coding_scores + cc_submissions distinct counts
        cs_rows = cg_db.execute(
            conn,
            "SELECT id, problems_attempted, problems_solved, score, percentage, difficulty_level, "
            "problem_id, verdict, submission_date FROM coding_scores "
            "WHERE user_id = ? ORDER BY submission_date DESC, id DESC LIMIT 30",
            (uid_int,),
            fetch="all",
        )
        for r in cs_rows:
            lvl = r.get("difficulty_level") or "Easy"
            if lvl in difficulty_counts and r.get("verdict") == "Accepted":
                difficulty_counts[lvl] += 1
            coding_scores.append({
                "id": int(r["id"]),
                "problems_attempted": int(r["problems_attempted"]),
                "problems_solved": int(r["problems_solved"]),
                "score": float(r["score"]),
                "percentage": float(r["percentage"]),
                "difficulty_level": lvl,
                "problem_id": r.get("problem_id") or "",
                "verdict": r.get("verdict") or "",
                "submission_date": _ts(r.get("submission_date")),
            })

        try:
            cc_rows = cg_db.execute(
                conn,
                "SELECT problem_id, verdict FROM cc_submissions WHERE user_id = ?",
                (uid_str,),
                fetch="all",
            )
            coding_submissions = len(cc_rows)
            coding_attempted = len({r["problem_id"] for r in cc_rows})
            coding_solved = len({r["problem_id"] for r in cc_rows if r.get("verdict") == "Accepted"})
        except Exception:
            if coding_scores:
                coding_attempted = coding_scores[0]["problems_attempted"]
                coding_solved = coding_scores[0]["problems_solved"]
                coding_submissions = len(coding_scores)

        # 4. AI Interview scores from interview_scores
        iv_rows = cg_db.execute(
            conn,
            "SELECT id, interview_type, role, technical_score, communication_score, "
            "confidence_score, overall_score, feedback, interview_date "
            "FROM interview_scores WHERE user_id = ? ORDER BY interview_date DESC, id DESC LIMIT 30",
            (uid_int,),
            fetch="all",
        )
        for r in iv_rows:
            fb_raw = r.get("feedback") or ""
            try:
                fb = json.loads(fb_raw) if fb_raw.strip().startswith("{") else {"summary": fb_raw}
            except Exception:
                fb = {"summary": fb_raw}
            interview_scores.append({
                "id": int(r["id"]),
                "interview_type": r["interview_type"],
                "role": r.get("role") or "",
                "technical_score": float(r["technical_score"]),
                "communication_score": float(r["communication_score"]),
                "confidence_score": float(r["confidence_score"]),
                "overall_score": float(r["overall_score"]),
                "feedback": fb,
                "interview_date": _ts(r.get("interview_date")),
            })

        # 5. Job Preparation summary from job_applications + jobprep_match_history
        try:
            jobprep_summary = get_jobprep_summary(conn, uid_int)
        except Exception:
            log.exception("Failed to read job preparation stats for dashboard")

    # Latest resume summary (from resume_analysis + optional user_resumes skills count)
    latest_resume_ctx = None
    try:
        latest_resume_ctx = interview_manager().store.get_resume(uid_str)
    except Exception:
        pass

    if resume_history:
        latest_ra = resume_history[0]
        resume_summary = {
            "uploaded": True,
            "original_filename": latest_ra["filename"],
            "ats_score": latest_ra["ats_score"],
            "rating": latest_ra["rating"],
            "skills_count": len(latest_resume_ctx["skills"]) if latest_resume_ctx else int(latest_ra["feedback"].get("skills_count") or 0),
            "recommended_roles": latest_resume_ctx["recommended_roles"] if latest_resume_ctx else (latest_ra["feedback"].get("recommended_roles") or []),
            "updated_at": latest_ra["uploaded_at"],
            "history": resume_history,
        }
    elif latest_resume_ctx:
        resume_summary = {
            "uploaded": True,
            "original_filename": latest_resume_ctx["original_filename"],
            "ats_score": latest_resume_ctx["ats_score"],
            "rating": latest_resume_ctx["rating"],
            "skills_count": len(latest_resume_ctx["skills"]),
            "recommended_roles": latest_resume_ctx["recommended_roles"],
            "updated_at": latest_resume_ctx["updated_at"],
            "history": [],
        }
    else:
        resume_summary = {
            "uploaded": False, "ats_score": None, "rating": "",
            "skills_count": 0, "recommended_roles": [], "history": [],
        }

    iv_avg = (
        round(sum(x["overall_score"] for x in interview_scores) / len(interview_scores), 1)
        if interview_scores
        else None
    )

    # Compute overall readiness honestly from modules the user actually completed
    component_scores = []
    if resume_summary["ats_score"] is not None:
        component_scores.append(float(resume_summary["ats_score"]))
    if aptitude_summary["attempts"] > 0:
        component_scores.append(float(aptitude_summary["average"]))
    if coding_scores:
        component_scores.append(round(sum(c["percentage"] for c in coding_scores) / len(coding_scores), 1))
    if iv_avg is not None:
        component_scores.append(float(iv_avg))
    overall_progress = round(sum(component_scores) / len(component_scores), 1) if component_scores else 0.0

    # Merge real recent activity events
    activity = []
    for r in resume_history[:3]:
        activity.append({
            "type": "resume",
            "title": f"Resume Analyzed: {r['filename']}",
            "detail": f"ATS Score {r['ats_score']}% ({r['rating']})",
            "timestamp": r["uploaded_at"],
        })
    for a in aptitude_scores[:3]:
        activity.append({
            "type": "aptitude",
            "title": f"Aptitude Test ({a['category'].title()} · {a['difficulty'].title()})",
            "detail": f"Scored {a['correct_answers']}/{a['total_questions']} ({a['percentage']}%)",
            "timestamp": a["test_date"],
        })
    for c in coding_scores[:3]:
        activity.append({
            "type": "coding",
            "title": f"Coding Submission ({c['difficulty_level']})",
            "detail": f"{c['verdict']} · {c['percentage']}% tests passed",
            "timestamp": c["submission_date"],
        })
    for iv in interview_scores[:3]:
        activity.append({
            "type": "interview",
            "title": f"AI Interview ({iv['interview_type'].title()})",
            "detail": f"{iv['role']} · Overall {iv['overall_score']}/100",
            "timestamp": iv["interview_date"],
        })
    for ja in jobprep_summary["recent_saved"][:3]:
        activity.append({
            "type": "job",
            "title": f"Job {ja['status'].title()}: {ja['title']}",
            "detail": f"{ja['company']} · {ja['location']}",
            "timestamp": ja["updated_at"] or ja["applied_at"],
        })
    activity.sort(key=lambda x: str(x["timestamp"] or ""), reverse=True)

    return _no_store(jsonify({
        "status": "success",
        "user_id": uid_int,
        "user": user,
        "overall_progress": overall_progress,
        "active_modules_count": len(component_scores),
        "resume": resume_summary,
        "aptitude": aptitude_summary,
        "coding": {
            "attempted": coding_attempted,
            "solved": coding_solved,
            "submissions": coding_submissions,
            "latest_score": coding_scores[0]["score"] if coding_scores else None,
            "latest_percentage": coding_scores[0]["percentage"] if coding_scores else None,
            "difficulty_counts": difficulty_counts,
            "history": coding_scores,
        },
        "interviews": {
            "total": len(interview_scores),
            "completed": len(interview_scores),
            "average_score": iv_avg,
            "latest": interview_scores[0] if interview_scores else None,
            "recent": interview_scores[:5],
            "history": interview_scores,
        },
        "job_preparation": jobprep_summary,
        "recent_activity": activity[:10],
    }))


@app.route("/api/application/shutdown", methods=["POST"])
def shutdown_application():
    """Stop the unified CareerGenie AI server through an explicit local action."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"success": False, "message": "Shutdown is available only locally."}), 403

    def stop_server():
        time.sleep(0.35)
        os._exit(0)

    threading.Thread(target=stop_server, name="careergenie-shutdown", daemon=True).start()
    return jsonify({
        "success": True,
        "message": "CareerGenie AI server is shutting down.",
    })


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "status": "error",
        "message": "File is too large. Maximum size is 5 MB.",
    }), 413


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    log.info("Starting unified CareerGenie AI server on http://%s:%s (db=%s)", host, port, cg_db.storage_mode())
    log.info("Open http://%s:%s/frontend/home.html in your browser", host, port)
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
