"""HTTP layer. Success: {"ok": true, "data": ...}; failure: {"ok": false, "error": {...}}."""
import logging
import threading
import uuid
from functools import wraps
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, redirect, request, send_from_directory, session
from werkzeug.exceptions import HTTPException

from . import gemini, runner
from .problems import BY_ID, PROBLEMS

try:
    import db as cg_db
except ImportError:
    from .. import db as cg_db

log = logging.getLogger(__name__)
FRONTEND = Path(__file__).parent / "frontend"
bp = Blueprint("cg_coding", __name__)
slots = threading.BoundedSemaphore(2)  # at most two programs at once


class ApiError(Exception):
    def __init__(self, message, status=400, code="invalid_request"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


def ctx():
    return current_app.extensions["cg_coding"]


def current_user():
    cfg = ctx()["config"]
    if cfg["AUTH_MODE"] == "dev":
        return "demo-user"
    value = session.get(cfg["SESSION_USER_KEY"])
    return None if value in (None, "") else str(value)


def fail(message, status, code):
    return jsonify(ok=False, error={"code": code, "message": message}), status


def local_request():
    """In dev mode there is no login, so accept only this computer's own address.
    This stops other websites reaching the runner by re-pointing their domain here."""
    raw_host = (request.host or "").lower()
    host = raw_host if raw_host == "::1" else raw_host.rsplit(":", 1)[0]
    return ctx()["config"]["AUTH_MODE"] != "dev" or host in ("127.0.0.1", "localhost", "[::1]", "::1")


def api(rule, methods=("GET",)):
    def wrap(fn):
        @wraps(fn)
        def inner(*args, **kwargs):
            try:
                if not local_request():
                    return fail("Forbidden host.", 403, "forbidden_host")
                g.user_id = current_user()
                if not g.user_id:
                    return fail("Please log in first.", 401, "login_required")
                if request.method != "GET" and request.headers.get("X-CG-Request") != "1":
                    return fail("Missing request header.", 403, "csrf")
                if (request.content_length or 0) > 200_000:
                    return fail("Request is too large.", 413, "too_large")
                return jsonify(ok=True, data=fn(*args, **kwargs))
            except ApiError as exc:
                return fail(exc.message, exc.status, exc.code)
            except HTTPException as exc:
                return fail(exc.description, exc.code, "http_error")
            except Exception:
                log.exception("Unhandled error on %s", request.path)
                return fail("Something went wrong on the server.", 500, "server_error")
        bp.add_url_rule("/api/coding" + rule, fn.__name__, inner, methods=list(methods))
        return inner
    return wrap


@bp.get("/coding")
def page():
    if not local_request():
        return "Forbidden host.", 403
    if not current_user():
        return redirect(ctx()["config"]["LOGIN_URL"])
    return send_from_directory(FRONTEND, "coding.html")


@bp.get("/coding/static/<path:name>")
def static_files(name):
    return send_from_directory(FRONTEND, name)


def submission_input():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError("Send a JSON object.")
    language, code = body.get("language"), body.get("code")
    problem = BY_ID.get(str(body.get("problem_id")))
    if not problem:
        raise ApiError("Unknown question.", 404, "not_found")
    if language not in runner.LANGUAGES:
        raise ApiError("Choose Java, Python, C or C++.")
    if not isinstance(code, str) or not code.strip():
        raise ApiError("Please write some code first.")
    if len(code) > 20_000:
        raise ApiError("Code is too long (20,000 characters maximum).")
    return body, problem, language, code


def execute(language, code, inputs):
    if ctx()["config"]["CODE_RUNNER"] != "local":
        raise ApiError("Running code is switched off on this server.", 503, "runner_off")
    if not slots.acquire(timeout=20):
        raise ApiError("The server is busy. Try again in a moment.", 429, "busy")
    try:
        return runner.run_program(language, code, inputs)
    finally:
        slots.release()


def status_of(result):
    if result["timed_out"]:
        return "Time limit exceeded"
    return "Runtime error" if result["code"] != 0 else "OK"


@api("/problems")
def problems():
    solved = {r["problem_id"] for r in ctx()["db"].all(
        "SELECT DISTINCT problem_id FROM cc_submissions WHERE user_id = ? AND verdict = 'Accepted'",
        (g.user_id,))}
    return {
        "runner": ctx()["config"]["CODE_RUNNER"] == "local",
        "languages": {lang: bool(runner.toolchain(lang)) for lang in runner.LANGUAGES},
        "problems": [{**{k: p[k] for k in ("id", "level", "title", "text", "input_format", "hint")},
                      "example": {"input": p["tests"][0][0], "output": p["tests"][0][1]},
                      "solved": p["id"] in solved} for p in PROBLEMS],
    }


@api("/run", methods=["POST"])
def run_code():
    body, problem, language, code = submission_input()
    stdin = body.get("input")
    if stdin is None or stdin == "":
        stdin = problem["tests"][0][0]
    if not isinstance(stdin, str) or len(stdin) > 5000:
        raise ApiError("Input is too long.")
    error, results = execute(language, code, [stdin])
    if error:
        if "is not installed" in error:
            raise ApiError(error, 503, "toolchain_missing")
        return {"status": "Compilation error", "stdout": "", "stderr": error}
    r = results[0]
    return {"status": status_of(r), "stdout": r["stdout"], "stderr": r["stderr"]}


@api("/submit", methods=["POST"])
def submit():
    _, problem, language, code = submission_input()
    error, results = execute(language, code, [t[0] for t in problem["tests"]])
    total, passed, verdict, detail = len(problem["tests"]), 0, "Accepted", ""
    if error:
        if "is not installed" in error:
            raise ApiError(error, 503, "toolchain_missing")
        verdict, detail = "Compilation error", error
    for i, (r, (stdin, expected)) in enumerate(zip(results, problem["tests"])):
        state = status_of(r)
        if state == "OK" and r["stdout"].split() == expected.split():
            passed += 1
        elif verdict == "Accepted":
            verdict = "Wrong answer" if state == "OK" else state
            if i == 0:  # only the public example is revealed
                detail = "Input:\n%s\nExpected:\n%s\nYour output:\n%s%s" % (
                    stdin, expected, r["stdout"], r["stderr"])
            else:
                detail = "Hidden test %d failed. Think about edge cases." % (i + 1)
    if passed < total and verdict == "Accepted":
        verdict = "Wrong answer"
    with ctx()["db"].connect() as run:
        run("INSERT INTO cc_submissions (id, user_id, problem_id, language, code, verdict, passed, "
            "total, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (uuid.uuid4().hex, g.user_id, problem["id"], language, code, verdict, passed, total,
             ctx()["time"].time()))
    # Record attempt snapshot in relational coding_scores table (linked to users.id)
    int_uid = cg_db.int_user_id(g.user_id)
    if int_uid is not None:
        try:
            all_rows = ctx()["db"].all(
                "SELECT problem_id, verdict FROM cc_submissions WHERE user_id = ?",
                (g.user_id,),
            )
            attempted_cnt = len({r["problem_id"] for r in all_rows})
            solved_cnt = len({r["problem_id"] for r in all_rows if r.get("verdict") == "Accepted"})
            pct = round((passed * 100.0 / total), 2) if total else 0.0
            with cg_db.get_conn() as conn:
                cg_db.execute(
                    conn,
                    "INSERT INTO coding_scores "
                    "(user_id, problems_attempted, problems_solved, score, percentage, difficulty_level, problem_id, verdict) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        int_uid, attempted_cnt, solved_cnt, float(passed), pct,
                        str(problem.get("level") or "Easy")[:20],
                        str(problem.get("id") or "")[:40],
                        verdict[:30],
                    ),
                )
        except Exception:
            log.exception("Failed to record coding_scores row for user %s", g.user_id)
    return {"verdict": verdict, "passed": passed, "total": total, "detail": detail}


@api("/review", methods=["POST"])
def review():
    """AI feedback on style and efficiency. It never changes the verdict."""
    _, problem, language, code = submission_input()
    try:
        out = gemini.ask_json(ctx()["config"],
            "Review this %s solution to the problem %s: %s\nCode: %s\n"
            "In under 120 words cover correctness risks, time complexity and one improvement. "
            'Do not rewrite the whole solution. JSON: {"review": str}'
            % (language, problem["title"], problem["text"], gemini.data(code)))
        text = str(out.get("review") or "").strip()[:1500]
        if not text:
            raise gemini.AIError("bad_response")
    except gemini.AIError as exc:
        if str(exc) == "no_key":
            raise ApiError("AI review needs a Gemini API key (see README).", 503, "no_key")
        raise ApiError("Gemini is unavailable right now (%s)." % exc, 502, "ai_error")
    return {"review": text}


@api("/history")
def history():
    return ctx()["db"].all(
        "SELECT problem_id, language, verdict, passed, total, code, created_at FROM cc_submissions "
        "WHERE user_id = ? ORDER BY created_at DESC LIMIT 20", (g.user_id,))


@api("/scores")
def coding_scores():
    int_uid = cg_db.int_user_id(g.user_id)
    if int_uid is None:
        return []
    with cg_db.get_conn() as conn:
        rows = cg_db.execute(
            conn,
            "SELECT id, problems_attempted, problems_solved, score, percentage, difficulty_level, "
            "problem_id, verdict, submission_date FROM coding_scores "
            "WHERE user_id = ? ORDER BY submission_date DESC, id DESC LIMIT 30",
            (int_uid,),
            fetch="all",
        )
    out = []
    for r in rows:
        dt = r.get("submission_date")
        out.append({
            "id": int(r["id"]),
            "problems_attempted": int(r["problems_attempted"]),
            "problems_solved": int(r["problems_solved"]),
            "score": float(r["score"]),
            "percentage": float(r["percentage"]),
            "difficulty_level": r.get("difficulty_level") or "Easy",
            "problem_id": r.get("problem_id") or "",
            "verdict": r.get("verdict") or "",
            "submission_date": dt.isoformat() if hasattr(dt, "isoformat") else str(dt or ""),
        })
    return out
