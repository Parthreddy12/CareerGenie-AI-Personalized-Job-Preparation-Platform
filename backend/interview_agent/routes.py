"""Flask blueprint: /api/interview/*  (uses the host app's session / JWT authentication)."""
import json
import logging
import os

from flask import Blueprint, current_app, jsonify, request, session

from .agent import AgentError
from .config import CFG, INTERVIEW_TYPES, LEVEL_START, ROLE_HINTS
from .evaluator import EvaluationError
from .gemini_client import GeminiError
from .interview_manager import InterviewError, InterviewManager
from .storage import make_store

try:
    import db as cg_db
except ImportError:
    from .. import db as cg_db

log = logging.getLogger(__name__)
bp = Blueprint("interview_agent", __name__, url_prefix="/api/interview")
_mgr = {}


def manager():
    if "m" not in _mgr:
        _mgr["m"] = InterviewManager(make_store())
    return _mgr["m"]


def current_user_id():
    """Order: custom hook -> Flask session -> Bearer JWT -> dev user (enabled by default unless INTERVIEW_ALLOW_DEV_USER=0)."""
    hook = current_app.config.get("INTERVIEW_AUTH_HOOK")
    if hook:
        uid = hook()
        if uid:
            return str(uid)
    for key in ("user_id", "uid", "id"):
        if session.get(key):
            return str(session[key])
    auth = request.headers.get("Authorization", "")
    secret = os.getenv("JWT_SECRET_KEY") or os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY")
    if auth.startswith("Bearer ") and secret:
        try:
            import jwt
            p = jwt.decode(auth[7:], secret, algorithms=["HS256"])
            uid = (
                p.get("user_id") or p.get("id") or p.get("sub")
                or (p.get("identity") if not isinstance(p.get("identity"), dict) else p["identity"].get("id"))
            )
            if uid:
                return str(uid)
        except Exception as exc:
            log.info("JWT rejected: %s", exc)
    if os.getenv("INTERVIEW_ALLOW_DEV_USER", "0") == "1":
        return "dev-user"
    return None


def _record_interview_score(uid, report):
    """Save completed interview summary into relational interview_scores table."""
    int_uid = cg_db.int_user_id(uid)
    if int_uid is None or not isinstance(report, dict):
        return
    scores = report.get("scores") or {}
    tech = float(scores.get("technical") or 0)
    comm = float(scores.get("communication") or 0)
    rel = float(scores.get("relevance") or 0)
    # Derive confidence honestly from evaluated communication + relevance dimensions (no fake numbers).
    conf = round((comm + rel) / 2.0, 1)
    overall = float(scores.get("overall") or 0)
    feedback = json.dumps({
        "summary": str(report.get("summary") or "")[:1000],
        "strengths": list(report.get("strengths") or [])[:6],
        "weaknesses": list(report.get("weaknesses") or [])[:6],
        "recommendations": list(report.get("recommendations") or [])[:6],
        "topics": report.get("topics") or {},
    })
    try:
        with cg_db.get_conn() as conn:
            cg_db.execute(
                conn,
                "INSERT INTO interview_scores "
                "(user_id, interview_type, role, technical_score, communication_score, "
                "confidence_score, overall_score, feedback) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    int_uid,
                    str(report.get("interview_type") or "adaptive")[:30],
                    str(report.get("role") or "")[:120],
                    tech, comm, conf, overall, feedback,
                ),
            )
    except Exception:
        log.exception("Failed to record interview_scores row for user %s", uid)


def _guard(fn):
    def wrapper(*a, **kw):
        uid = current_user_id()
        if not uid:
            return jsonify(error="Please log in to use the AI interview."), 401
        try:
            return fn(uid, *a, **kw)
        except InterviewError as e:
            return jsonify(error=str(e)), e.status
        except GeminiError as e:
            log.error("Gemini failure: %s", e)
            return jsonify(error=str(e), retryable=True), 503
        except (EvaluationError, AgentError) as e:
            log.error("AI failure: %s", e)
            return jsonify(
                error="The AI interviewer is temporarily unavailable. Your progress is saved - please try again.",
                retryable=True,
            ), 503
        except Exception:
            log.exception("Unexpected interview error")
            return jsonify(error="Something went wrong on the server.", retryable=True), 500
    wrapper.__name__ = fn.__name__
    return wrapper


@bp.get("/health")
def health():
    return jsonify(
        ok=True,
        storage=manager().store.kind,
        gemini_configured=bool((os.getenv("GEMINI_API_KEY") or "").strip()),
        model=CFG.gemini_model,
        auth_required=os.getenv("INTERVIEW_ALLOW_DEV_USER", "0") != "1",
        limits={"min": CFG.min_questions, "max": CFG.max_questions},
    )


@bp.get("/roles")
def roles():
    return jsonify(
        roles=[r.title().replace("Ai/Ml", "AI/ML") for r in ROLE_HINTS],
        levels=list(LEVEL_START),
        interview_types=[{"id": k, "label": v} for k, v in INTERVIEW_TYPES.items()],
        custom_roles_allowed=True,
    )


@bp.post("/start")
@_guard
def start(uid):
    d = request.get_json(silent=True) or {}
    use_resume = bool(d.get("use_resume", True))
    # Security: never trust a user_id or resume payload sent directly by the browser.
    resume_record = manager().store.get_resume(uid) if use_resume else None
    return jsonify(
        manager().start(
            uid,
            d.get("role"),
            d.get("level"),
            d.get("candidate_name", ""),
            interview_type=d.get("interview_type", "adaptive"),
            resume_record=resume_record,
        )
    )


@bp.get("/active")
@_guard
def active(uid):
    row = manager().store.get_active(uid)
    return jsonify(session=manager().resume(row) if row else None)


@bp.get("/history")
@_guard
def history(uid):
    return jsonify(interviews=manager().store.list_sessions(uid))


@bp.get("/<sid>/question")
@_guard
def question(uid, sid):
    return jsonify(manager().current(sid, uid))


@bp.get("/<sid>/state")
@_guard
def state(uid, sid):
    r = manager().current(sid, uid)
    return jsonify(
        difficulty=r["next"]["difficulty"],
        difficulty_label=r["next"]["difficulty_label"],
        progress=r["progress"],
        performance=r["performance"],
    )


@bp.post("/<sid>/answer")
@_guard
def answer(uid, sid):
    d = request.get_json(silent=True) or {}
    resp = manager().submit_answer(
        sid, uid, d.get("answer"), d.get("input_mode", "voice"), d.get("question_index")
    )
    if resp.get("finished") and resp.get("report"):
        _record_interview_score(uid, resp["report"])
    return jsonify(resp)


@bp.post("/<sid>/end")
@_guard
def end(uid, sid):
    resp = manager().end(sid, uid)
    if resp.get("report"):
        _record_interview_score(uid, resp["report"])
    return jsonify(resp)


@bp.get("/scores")
@_guard
def scores(uid):
    int_uid = cg_db.int_user_id(uid)
    if int_uid is None:
        return jsonify(scores=[])
    with cg_db.get_conn() as conn:
        rows = cg_db.execute(
            conn,
            "SELECT id, interview_type, role, technical_score, communication_score, "
            "confidence_score, overall_score, feedback, interview_date "
            "FROM interview_scores WHERE user_id = ? ORDER BY interview_date DESC, id DESC LIMIT 30",
            (int_uid,),
            fetch="all",
        )
    out = []
    for r in rows:
        fb_raw = r.get("feedback") or ""
        try:
            fb = json.loads(fb_raw) if fb_raw.strip().startswith("{") else {"summary": fb_raw}
        except Exception:
            fb = {"summary": fb_raw}
        dt = r.get("interview_date")
        out.append({
            "id": int(r["id"]),
            "interview_type": r["interview_type"],
            "role": r.get("role") or "",
            "technical_score": float(r["technical_score"]),
            "communication_score": float(r["communication_score"]),
            "confidence_score": float(r["confidence_score"]),
            "overall_score": float(r["overall_score"]),
            "feedback": fb,
            "interview_date": dt.isoformat() if hasattr(dt, "isoformat") else str(dt or ""),
        })
    return jsonify(scores=out)


@bp.get("/<sid>/report")
@_guard
def report(uid, sid):
    return jsonify(manager().report(sid, uid))
