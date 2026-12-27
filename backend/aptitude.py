"""CareerGenie AI - Aptitude Test module (Flask blueprint).

Add to your existing app.py:

    from aptitude import init_aptitude

    def aptitude_db():                      # must return a NEW DB-API connection
        return pymysql.connect(host=..., user=..., password=..., database=...)

    init_aptitude(app, aptitude_db)         # uses session["user_id"] by default

See INTEGRATION.md. Run this file directly for a local demo.
"""
import json
import os
import random
import sqlite3
import time
import uuid
from contextlib import contextmanager

from flask import Blueprint, current_app, jsonify, request, session

try:
    from aptitude_questions import CATEGORIES, DIFFICULTIES, QUESTIONS
except ImportError:
    from .aptitude_questions import CATEGORIES, DIFFICULTIES, QUESTIONS

bp = Blueprint("aptitude", __name__, url_prefix="/api/aptitude")

SECONDS_PER_QUESTION = 60
GRACE_SECONDS = 5          # allowance for network delay on the final submit
MIXED_PER_CATEGORY = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS aptitude_attempts (
    id VARCHAR(32) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    category VARCHAR(16) NOT NULL,
    difficulty VARCHAR(8) NOT NULL,
    question_ids TEXT NOT NULL,
    answers TEXT NOT NULL,
    marked TEXT NOT NULL,
    started_at DOUBLE NOT NULL,
    duration INT NOT NULL,
    status VARCHAR(10) NOT NULL,
    submitted_at DOUBLE NULL,
    time_taken INT NULL,
    total INT NULL,
    correct INT NULL,
    percentage DOUBLE NULL
)
"""


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


# ---------- database ----------

@contextmanager
def _db():
    conn = current_app.extensions["aptitude"]["connect"]()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _run(conn, sql, params=()):
    """Execute on either SQLite (?) or MySQL drivers (%s). Returns (rows, rowcount)."""
    if not isinstance(conn, sqlite3.Connection):
        sql = sql.replace("?", "%s")
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        rows = []
        if cur.description:
            names = [d[0] for d in cur.description]
            rows = [r if isinstance(r, dict) else dict(zip(names, r)) for r in cur.fetchall()]
        return rows, cur.rowcount
    finally:
        cur.close()


def _load(conn, attempt_id, user_id):
    rows, _ = _run(conn, "SELECT * FROM aptitude_attempts WHERE id=? AND user_id=?", (attempt_id, user_id))
    if not rows:
        raise ApiError("Attempt not found.", 404)
    return rows[0]


# ---------- helpers ----------

def _user():
    uid = current_app.extensions["aptitude"]["user"]()
    if uid is None or uid == "":
        raise ApiError("Please log in to take the aptitude test.", 401)
    return str(uid)


def _body():
    # JSON-only writes: a cross-site HTML form cannot send application/json.
    if not request.is_json:
        raise ApiError("Expected a JSON request.", 415)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Invalid JSON body.")
    return data


def _options(attempt_id, qid):
    """Stable shuffled option order for one question in one attempt."""
    opts = list(QUESTIONS[qid]["options"])
    random.Random(f"{attempt_id}:{qid}").shuffle(opts)
    return opts


def _clean(data, ids):
    """Validate client answers {qid: option index} and marked [qid]."""
    answers, marked = data.get("answers", {}), data.get("marked", [])
    if not isinstance(answers, dict) or not isinstance(marked, list):
        raise ApiError("Invalid answers format.")
    for qid, idx in answers.items():
        if qid not in ids:
            raise ApiError("Answer for a question that is not in this test.")
        if type(idx) is not int or not 0 <= idx < len(QUESTIONS[qid]["options"]):
            raise ApiError("Invalid option selected.")
    if any(m not in ids for m in marked):
        raise ApiError("Invalid review mark.")
    return answers, sorted(set(marked))


def _public_attempt(row):
    ids = json.loads(row["question_ids"])
    remaining = max(0, row["started_at"] + row["duration"] - time.time())
    return {
        "id": row["id"], "category": row["category"], "difficulty": row["difficulty"],
        "duration": row["duration"], "remaining": remaining,
        "answers": json.loads(row["answers"]), "marked": json.loads(row["marked"]),
        "questions": [{
            "id": q, "category": CATEGORIES[QUESTIONS[q]["category"]],
            "text": QUESTIONS[q]["text"], "options": _options(row["id"], q),
        } for q in ids],
    }


def _level(pct):
    if pct >= 80:
        return "Excellent"
    if pct >= 60:
        return "Good"
    if pct >= 40:
        return "Average"
    return "Needs practice"


def _result(row):
    ids = json.loads(row["question_ids"])
    answers = json.loads(row["answers"])
    review, cats = [], {}
    correct = incorrect = 0
    for qid in ids:
        q = QUESTIONS.get(qid)
        if q is None:          # question later removed from the bank
            continue
        opts = _options(row["id"], qid)
        chosen = opts[answers[qid]] if qid in answers else None
        ok = chosen == q["answer"]
        name = CATEGORIES[q["category"]]
        c = cats.setdefault(name, {"name": name, "correct": 0, "total": 0})
        c["total"] += 1
        if chosen is not None:
            if ok:
                correct += 1
                c["correct"] += 1
            else:
                incorrect += 1
        review.append({"text": q["text"], "options": opts, "chosen": chosen,
                       "correct": q["answer"], "isCorrect": ok, "explanation": q["explanation"]})
    total = len(review)
    attempted = correct + incorrect
    pct = round(correct * 100 / total, 1) if total else 0
    suggestions = [f"Revise {c['name']}: you got {c['correct']} of {c['total']}."
                   for c in cats.values() if c["correct"] / c["total"] < 0.6]
    if total - attempted:
        suggestions.append(f"You left {total - attempted} unanswered. There is no negative marking, so answer every question.")
    if attempted and correct / attempted < 0.6:
        suggestions.append("Slow down and re-read each question before choosing.")
    if not suggestions:
        suggestions.append("Strong result. Try a harder level or another category.")
    return {
        "id": row["id"], "category": row["category"], "difficulty": row["difficulty"],
        "total": total, "correct": correct, "incorrect": incorrect,
        "unattempted": total - attempted, "score": correct, "percentage": pct,
        "accuracy": round(correct * 100 / attempted, 1) if attempted else 0,
        "timeTaken": row["time_taken"], "level": _level(pct),
        "categories": list(cats.values()), "review": review, "suggestions": suggestions,
    }


def _finish(conn, row, answers=None, marked=None):
    """Grade and close an attempt exactly once. Late answers are ignored."""
    now = time.time()
    if row["status"] == "active":
        late = now > row["started_at"] + row["duration"] + GRACE_SECONDS
        if answers is not None and not late:
            row["answers"], row["marked"] = json.dumps(answers), json.dumps(marked)
        row["time_taken"] = int(min(now - row["started_at"], row["duration"]))
        graded = _result(row)
        _, changed = _run(conn,
            "UPDATE aptitude_attempts SET answers=?, marked=?, status='done', submitted_at=?, "
            "time_taken=?, total=?, correct=?, percentage=? WHERE id=? AND status='active'",
            (row["answers"], row["marked"], now, row["time_taken"], graded["total"],
             graded["correct"], graded["percentage"], row["id"]))
        if changed == 1:
            try:
                int_uid = int(str(row["user_id"]).strip())
            except (TypeError, ValueError):
                int_uid = None
            if int_uid is not None and int_uid > 0:
                try:
                    _run(
                        conn,
                        "INSERT INTO aptitude_scores "
                        "(user_id, total_questions, correct_answers, score, percentage, category, difficulty) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (
                            int_uid,
                            graded["total"],
                            graded["correct"],
                            float(graded["score"]),
                            float(graded["percentage"]),
                            str(row.get("category") or "mixed")[:32],
                            str(row.get("difficulty") or "easy")[:16],
                        ),
                    )
                except Exception:
                    current_app.logger.exception("Failed to record aptitude_scores history row")
            return graded
        conn.commit()   # end the transaction so MySQL shows the winning request's row
        row = _load(conn, row["id"], row["user_id"])
    return _result(row)


def _active(conn, user_id):
    """Return the user's running attempt, closing any that have expired."""
    rows, _ = _run(conn, "SELECT * FROM aptitude_attempts WHERE user_id=? AND status='active'", (user_id,))
    running = None
    for row in rows:
        if time.time() > row["started_at"] + row["duration"] + GRACE_SECONDS:
            _finish(conn, row)
        else:
            running = row
    return running


def get_summary(conn, user_id, limit=10):
    """Totals and recent attempts. Also usable from your Progress Dashboard code."""
    rows, _ = _run(conn,
        "SELECT COUNT(*) AS n, AVG(percentage) AS avg_pct, MAX(percentage) AS best "
        "FROM aptitude_attempts WHERE user_id=? AND status='done'", (str(user_id),))
    stats = rows[0]
    history, _ = _run(conn,
        "SELECT id, category, difficulty, total, correct, percentage, time_taken, submitted_at "
        "FROM aptitude_attempts WHERE user_id=? AND status='done' ORDER BY submitted_at DESC LIMIT ?",
        (str(user_id), int(limit)))
    return {
        "attempts": int(stats["n"]),
        "average": round(float(stats["avg_pct"] or 0), 1),
        "best": float(stats["best"] or 0),
        "history": history,
    }


# ---------- routes ----------

@bp.get("/dashboard")
def dashboard():
    uid = _user()
    with _db() as conn:
        running = _active(conn, uid)
        data = get_summary(conn, uid)
    data.update(categories=CATEGORIES, difficulties=DIFFICULTIES,
                secondsPerQuestion=SECONDS_PER_QUESTION,
                counts={"mixed": MIXED_PER_CATEGORY * len(CATEGORIES), "single": 5},
                activeId=running["id"] if running else None)
    return jsonify(data)


@bp.post("/attempts")
def start():
    uid, data = _user(), _body()
    category, difficulty = data.get("category"), data.get("difficulty")
    if category != "mixed" and category not in CATEGORIES:
        raise ApiError("Unknown category.")
    if difficulty not in DIFFICULTIES:
        raise ApiError("Unknown difficulty.")
    with _db() as conn:
        running = _active(conn, uid)
        if running:            # never create a second running test
            return jsonify(_public_attempt(running))
        ids = []
        for cat in (CATEGORIES if category == "mixed" else [category]):
            pool = [q["id"] for q in QUESTIONS.values()
                    if q["category"] == cat and q["difficulty"] == difficulty]
            n = MIXED_PER_CATEGORY if category == "mixed" else len(pool)
            ids += random.sample(pool, n)
        attempt_id = uuid.uuid4().hex
        _run(conn,
             "INSERT INTO aptitude_attempts (id, user_id, category, difficulty, question_ids, answers, "
             "marked, started_at, duration, status) VALUES (?,?,?,?,?,?,?,?,?,'active')",
             (attempt_id, uid, category, difficulty, json.dumps(ids), "{}", "[]",
              time.time(), len(ids) * SECONDS_PER_QUESTION))
        row = _load(conn, attempt_id, uid)
    return jsonify(_public_attempt(row)), 201


@bp.get("/attempts/<attempt_id>")
def get_attempt(attempt_id):
    uid = _user()
    with _db() as conn:
        _active(conn, uid)
        row = _load(conn, attempt_id, uid)
        if row["status"] == "active":
            return jsonify(_public_attempt(row))
        return jsonify(result=_result(row))


@bp.put("/attempts/<attempt_id>")
def save_progress(attempt_id):
    uid, data = _user(), _body()
    with _db() as conn:
        row = _load(conn, attempt_id, uid)
        if row["status"] != "active" or time.time() > row["started_at"] + row["duration"] + GRACE_SECONDS:
            raise ApiError("This test has already ended.", 409)
        answers, marked = _clean(data, json.loads(row["question_ids"]))
        _run(conn, "UPDATE aptitude_attempts SET answers=?, marked=? WHERE id=? AND status='active'",
             (json.dumps(answers), json.dumps(marked), attempt_id))
    return jsonify(saved=True)


@bp.post("/attempts/<attempt_id>/submit")
def submit(attempt_id):
    uid, data = _user(), _body()
    with _db() as conn:
        row = _load(conn, attempt_id, uid)
        answers, marked = _clean(data, json.loads(row["question_ids"]))
        result = _finish(conn, row, answers, marked)
    return jsonify(result=result)


@bp.get("/scores")
def scores_history():
    """Return relational aptitude_scores history for the logged-in user."""
    uid = _user()
    try:
        int_uid = int(str(uid).strip())
    except (TypeError, ValueError):
        return jsonify(scores=[])
    with _db() as conn:
        rows, _ = _run(
            conn,
            "SELECT id, total_questions, correct_answers, score, percentage, category, difficulty, test_date "
            "FROM aptitude_scores WHERE user_id = ? ORDER BY test_date DESC, id DESC LIMIT 30",
            (int_uid,),
        )
    out = []
    for r in rows:
        td = r.get("test_date")
        out.append({
            "id": int(r["id"]),
            "total_questions": int(r["total_questions"]),
            "correct_answers": int(r["correct_answers"]),
            "score": float(r["score"]),
            "percentage": float(r["percentage"]),
            "category": r.get("category") or "mixed",
            "difficulty": r.get("difficulty") or "easy",
            "test_date": td.isoformat() if hasattr(td, "isoformat") else str(td or ""),
        })
    return jsonify(scores=out)


@bp.errorhandler(ApiError)
def handle_api_error(err):
    return jsonify(error=err.message), err.status


@bp.errorhandler(Exception)
def handle_crash(err):
    current_app.logger.exception("Aptitude module error")
    return jsonify(error="Something went wrong on the server. Please try again."), 500


def init_aptitude(app, connect, get_user_id=None):
    """Register the module. `connect` returns a new DB-API connection (MySQL or SQLite)."""
    app.extensions["aptitude"] = {
        "connect": connect,
        "user": get_user_id or (lambda: session.get("user_id")),
    }
    app.register_blueprint(bp)
    with app.app_context(), _db() as conn:
        _run(conn, SCHEMA)


# ---------- local demo only (not used when imported by your app.py) ----------

if __name__ == "__main__":
    from flask import Flask, redirect, send_from_directory

    here = os.path.dirname(os.path.abspath(__file__))
    front = os.path.join(here, "..", "frontend")
    demo = Flask(__name__, static_folder=None)
    demo.secret_key = os.urandom(32)

    @demo.before_request
    def demo_login():
        session.setdefault("user_id", "demo-user")

    @demo.get("/")
    def index():
        return redirect("/frontend/Aptitude.html")

    @demo.get("/frontend/<path:name>")
    def files(name):
        return send_from_directory(front, name)

    init_aptitude(demo, lambda: sqlite3.connect(os.path.join(here, "aptitude_demo.db"), timeout=10))
    demo.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
