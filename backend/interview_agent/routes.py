"""Flask blueprint: /api/interview/*  (uses the host app's session / JWT authentication)."""
import logging
import os

from flask import Blueprint, current_app, jsonify, request, session

from .agent import AgentError
from .config import CFG, INTERVIEW_TYPES, LEVEL_START, ROLE_HINTS
from .evaluator import EvaluationError
from .gemini_client import GeminiError
from .interview_manager import InterviewError, InterviewManager
from .storage import make_store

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
    if os.getenv("INTERVIEW_ALLOW_DEV_USER", "1") == "1":
        return "dev-user"
    return None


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
        auth_required=os.getenv("INTERVIEW_ALLOW_DEV_USER", "1") != "1",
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
    return jsonify(
        manager().submit_answer(
            sid, uid, d.get("answer"), d.get("input_mode", "voice"), d.get("question_index")
        )
    )


@bp.post("/<sid>/end")
@_guard
def end(uid, sid):
    return jsonify(manager().end(sid, uid))


@bp.get("/<sid>/report")
@_guard
def report(uid, sid):
    return jsonify(manager().report(sid, uid))
