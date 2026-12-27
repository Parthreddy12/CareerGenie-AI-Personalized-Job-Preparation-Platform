"""CareerGenie AI - Job Preparation module (Flask blueprint).

Integrates the Job Preparation service directly into the unified Flask app,
reusing CareerGenie's authentication system and existing SQLite/MySQL database.

Endpoints:
  GET    /job-preparation              -> redirects to /frontend/Job-Preparation.html
  GET    /frontend/JobPreparation.html -> redirects to /frontend/Job-Preparation.html
  GET    /api/jobprep/health           -> public module diagnostics (no secrets)
  GET    /api/jobprep/companies        -> public target employer list
  GET    /api/jobprep/jobs             -> public job listings (?refresh=1 optional)
  GET    /api/jobprep/profile          -> saved preferences + latest resume skills (auth-aware)
  PUT    /api/jobprep/profile          -> save Job Preparation preferences (auth-aware)
  POST   /api/jobprep/recommend        -> rank jobs by skill match & record history (auth-aware)
  GET    /api/jobprep/saved            -> list saved/applied jobs for current user (auth-aware)
  POST   /api/jobprep/saved            -> save or mark a job as applied (auth-aware)
  DELETE /api/jobprep/saved/<job_id>   -> remove a saved job for current user (auth-aware)
  GET    /api/jobprep/history          -> recent skill-match history for current user (auth-aware)
"""
from contextlib import contextmanager
import json
import logging
import math
import os
import sqlite3
import time
import uuid

from flask import Blueprint, current_app, jsonify, redirect, request

try:
    import job_service as js
except ImportError:
    from . import job_service as js

log = logging.getLogger(__name__)
bp = Blueprint("jobprep", __name__)

SCHEMA_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS jobprep_profiles (
        user_id VARCHAR(64) PRIMARY KEY,
        skills_json TEXT NOT NULL,
        education VARCHAR(200) NOT NULL DEFAULT '',
        experience_years DOUBLE NOT NULL DEFAULT 0,
        preferred_role VARCHAR(120) NOT NULL DEFAULT '',
        preferred_location VARCHAR(120) NOT NULL DEFAULT '',
        updated_at DOUBLE NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS jobprep_saved_jobs (
        id VARCHAR(32) PRIMARY KEY,
        user_id VARCHAR(64) NOT NULL,
        job_id VARCHAR(128) NOT NULL,
        title VARCHAR(255) NOT NULL,
        company VARCHAR(120) NOT NULL,
        location VARCHAR(160) NOT NULL,
        job_type VARCHAR(40) NOT NULL DEFAULT '',
        work_mode VARCHAR(40) NOT NULL DEFAULT '',
        experience VARCHAR(40) NOT NULL DEFAULT '',
        salary VARCHAR(80) NOT NULL DEFAULT '',
        url TEXT NOT NULL,
        skills_json TEXT NOT NULL,
        description TEXT NOT NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'saved',
        notes TEXT NOT NULL,
        is_sample TINYINT NOT NULL DEFAULT 0,
        created_at DOUBLE NOT NULL,
        updated_at DOUBLE NOT NULL,
        UNIQUE (user_id, job_id)
    )""",
    """CREATE TABLE IF NOT EXISTS jobprep_match_history (
        id VARCHAR(32) PRIMARY KEY,
        user_id VARCHAR(64) NOT NULL,
        skills_json TEXT NOT NULL,
        preferred_role VARCHAR(120) NOT NULL DEFAULT '',
        preferred_location VARCHAR(120) NOT NULL DEFAULT '',
        experience_years DOUBLE NOT NULL DEFAULT 0,
        matches_count INT NOT NULL DEFAULT 0,
        top_match_title VARCHAR(255) NOT NULL DEFAULT '',
        top_match_score INT NULL,
        is_sample TINYINT NOT NULL DEFAULT 0,
        created_at DOUBLE NOT NULL
    )""",
]

ALLOWED_SAVED_STATUSES = {"saved", "applied"}


@contextmanager
def _db():
    conn = current_app.extensions["jobprep"]["connect"]()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _run(conn, sql, params=()):
    """Execute SQL safely on either SQLite (?) or MySQL (%s) connections."""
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


def _no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def _error(message, status=400):
    return jsonify({"error": message, "status": "error"}), status


def _require_user():
    uid = current_app.extensions["jobprep"]["user"]()
    if not uid:
        return None
    return str(uid)


def _json_body():
    if not request.is_json:
        return None, _error("Expected a JSON request.", 415)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, _error("Invalid JSON body.", 400)
    return payload, None


def _clean_skills(raw):
    if not isinstance(raw, list) or not all(isinstance(s, str) for s in raw):
        return None
    seen = set()
    cleaned = []
    for item in raw:
        s = item.strip()
        if not s:
            continue
        low = s.lower()
        if low in seen:
            continue
        seen.add(low)
        cleaned.append(s[:60])
        if len(cleaned) >= 40:
            break
    return cleaned


def _parse_experience(raw):
    if raw is None or raw == "":
        return 0.0
    val = float(raw)
    if not math.isfinite(val) or val < 0 or val > 60:
        raise ValueError("Experience must be a number between 0 and 60.")
    return val


def _safe_url(value):
    url = str(value or "").strip()
    return url[:500] if url.startswith(("https://", "http://")) else ""


def _load_saved_resume(uid):
    """Fetch the user's latest saved resume summary from CareerGenie's unified store."""
    try:
        resume_getter = current_app.extensions["jobprep"].get("get_resume")
        rec = resume_getter(uid) if resume_getter else None
    except Exception:
        log.exception("Failed to read saved resume for job preparation (user=%s)", uid)
        return None
    if not rec:
        return None
    return {
        "original_filename": rec.get("original_filename") or "",
        "skills": list(rec.get("skills") or [])[:40],
        "education": list(rec.get("education") or [])[:3],
        "experience_count": len(rec.get("experience") or []),
        "ats_score": rec.get("ats_score"),
        "rating": rec.get("rating") or "",
        "recommended_roles": list(rec.get("recommended_roles") or [])[:5],
        "updated_at": rec.get("updated_at"),
    }


def _row_to_profile(row):
    if not row:
        return None
    return {
        "skills": json.loads(row.get("skills_json") or "[]"),
        "education": row.get("education") or "",
        "experience": float(row.get("experience_years") or 0),
        "role": row.get("preferred_role") or "",
        "location": row.get("preferred_location") or "",
        "updated_at": row.get("updated_at"),
    }


def _upsert_profile(conn, uid, skills, education, exp_years, role, location):
    now = time.time()
    skills_json = json.dumps(skills)
    existing, _ = _run(conn, "SELECT user_id FROM jobprep_profiles WHERE user_id = ?", (uid,))
    if existing:
        _run(
            conn,
            "UPDATE jobprep_profiles SET skills_json=?, education=?, experience_years=?, "
            "preferred_role=?, preferred_location=?, updated_at=? WHERE user_id=?",
            (skills_json, education, exp_years, role, location, now, uid),
        )
    else:
        _run(
            conn,
            "INSERT INTO jobprep_profiles (user_id, skills_json, education, experience_years, "
            "preferred_role, preferred_location, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (uid, skills_json, education, exp_years, role, location, now),
        )
    return {
        "skills": skills,
        "education": education,
        "experience": exp_years,
        "role": role,
        "location": location,
        "updated_at": now,
    }


def _row_to_saved_job(row):
    return {
        "id": row["job_id"],
        "record_id": row["id"],
        "title": row["title"],
        "company": row["company"],
        "location": row["location"],
        "type": row["job_type"] or "Not stated",
        "mode": row["work_mode"] or "Not stated",
        "experience": row["experience"] or "Not stated",
        "salary": row["salary"] or "Not published",
        "url": row["url"] or "",
        "skills": json.loads(row.get("skills_json") or "[]"),
        "description": row["description"] or "",
        "deadline": "Not published",
        "status": row["status"] or "saved",
        "notes": row["notes"] or "",
        "sample": bool(row.get("is_sample")),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_summary(conn, user_id):
    """Aggregate Job Preparation progress for the authenticated user's dashboard."""
    uid = str(user_id)
    saved_rows, _ = _run(
        conn,
        "SELECT job_id, title, company, status, updated_at FROM jobprep_saved_jobs "
        "WHERE user_id = ? ORDER BY updated_at DESC",
        (uid,),
    )
    hist_rows, _ = _run(
        conn,
        "SELECT top_match_score, matches_count, created_at FROM jobprep_match_history "
        "WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
        (uid,),
    )
    saved_count = len(saved_rows)
    applied_count = sum(1 for r in saved_rows if r.get("status") == "applied")
    scores = [int(r["top_match_score"]) for r in hist_rows if r.get("top_match_score") is not None]
    return {
        "saved_jobs": saved_count,
        "applied_jobs": applied_count,
        "match_runs": len(hist_rows),
        "best_match_score": max(scores) if scores else None,
        "recent_saved": [
            {
                "id": r["job_id"],
                "title": r["title"],
                "company": r["company"],
                "status": r["status"],
                "updated_at": r["updated_at"],
            }
            for r in saved_rows[:5]
        ],
    }


# ---------------------------------------------------------------------------
# Canonical page redirects (preserve old guide/bookmark URLs without duplicate HTML)
# ---------------------------------------------------------------------------
@bp.get("/job-preparation")
def legacy_jobprep_page():
    return redirect("/frontend/Job-Preparation.html")


@bp.get("/frontend/JobPreparation.html")
def legacy_jobprep_filename():
    return redirect("/frontend/Job-Preparation.html")


# ---------------------------------------------------------------------------
# Public catalog & diagnostics
# ---------------------------------------------------------------------------
@bp.get("/api/jobprep/health")
def health():
    app_id, app_key, country = js._env_credentials()
    auth_mode = os.getenv("JOBPREP_AUTH_MODE", "dev").strip().lower()
    auth_required = auth_mode == "session" or os.getenv("INTERVIEW_ALLOW_DEV_USER", "1") != "1"
    storage_kind = current_app.extensions["jobprep"].get("storage_kind", "sqlite")
    return _no_store(jsonify({
        "ok": True,
        "storage": storage_kind,
        "adzuna_configured": bool(app_id and app_key),
        "country": country,
        "companies_count": len(js.COMPANIES),
        "cache": js.cache_info(),
        "auth_required": auth_required,
    }))


@bp.get("/api/jobprep/companies")
def companies():
    return jsonify(js.public_companies())


@bp.get("/api/jobprep/jobs")
def jobs():
    refresh = request.args.get("refresh", "").strip().lower() in ("1", "true", "yes")
    return _no_store(jsonify(js.get_jobs(refresh=refresh)))


# ---------------------------------------------------------------------------
# Auth-aware user profile, recommendations, saved jobs & match history
# ---------------------------------------------------------------------------
@bp.get("/api/jobprep/profile")
def get_profile():
    uid = _require_user()
    if not uid:
        return _error("Please log in to access your job preparation profile.", 401)
    try:
        with _db() as conn:
            rows, _ = _run(conn, "SELECT * FROM jobprep_profiles WHERE user_id = ?", (uid,))
        profile = _row_to_profile(rows[0]) if rows else None
    except Exception:
        log.exception("Failed to read jobprep profile for user %s", uid)
        return _error("Could not load your saved preferences.", 500)

    return _no_store(jsonify({
        "status": "success",
        "user_id": uid,
        "profile": profile,
        "resume": _load_saved_resume(uid),
    }))


@bp.put("/api/jobprep/profile")
def save_profile():
    uid = _require_user()
    if not uid:
        return _error("Please log in to save your job preparation profile.", 401)
    payload, err = _json_body()
    if err:
        return err

    skills = _clean_skills(payload.get("skills", []))
    if skills is None:
        return _error("Skills must be a list of text items.", 400)
    for field in ("role", "location", "education"):
        if not isinstance(payload.get(field, ""), str):
            return _error("Profile fields must be text.", 400)
    try:
        exp_years = _parse_experience(payload.get("experience", 0))
    except (ValueError, TypeError):
        return _error("Experience must be a non-negative number.", 400)

    education = payload.get("education", "").strip()[:200]
    role = payload.get("role", "").strip()[:120]
    location = payload.get("location", "").strip()[:120]

    try:
        with _db() as conn:
            saved = _upsert_profile(conn, uid, skills, education, exp_years, role, location)
    except Exception:
        log.exception("Failed to save jobprep profile for user %s", uid)
        return _error("Could not save your preferences.", 500)

    return _no_store(jsonify({"status": "success", "profile": saved}))


@bp.post("/api/jobprep/recommend")
def recommend():
    uid = _require_user()
    if not uid:
        return _error("Please log in to get personalized job matches.", 401)
    payload, err = _json_body()
    if err:
        return err

    for field in ("role", "location", "education"):
        val = payload.get(field, "")
        if val is not None and not isinstance(val, str):
            return _error("Profile fields must be text.", 400)

    use_resume = bool(payload.get("use_resume"))
    raw_skills = payload.get("skills")
    if use_resume and not raw_skills:
        resume = _load_saved_resume(uid)
        raw_skills = resume["skills"] if resume else []
        if not raw_skills:
            return _error("No saved resume skills found. Upload a resume or enter your skills manually.", 400)

    skills = _clean_skills(raw_skills)
    if not skills:
        return _error("Enter at least one skill.", 400)

    try:
        exp_years = _parse_experience(payload.get("experience", 0))
    except (ValueError, TypeError):
        return _error("Experience must be a non-negative number.", 400)

    education = str(payload.get("education") or "").strip()[:200]
    role = str(payload.get("role") or "").strip()[:120]
    location = str(payload.get("location") or "").strip()[:120]

    feed = js.get_jobs()
    profile_input = {
        "skills": skills,
        "education": education,
        "experience": exp_years,
        "role": role,
        "location": location,
    }
    try:
        matches = js.recommend(profile_input, feed["jobs"])
    except (ValueError, TypeError):
        return _error("Experience must be a non-negative number.", 400)

    # Persist preferences (when requested) and match history safely in DB.
    save_prefs = bool(payload.get("save_profile", False))
    record_history = payload.get("record_history", True) is not False
    if save_prefs or record_history:
        try:
            with _db() as conn:
                if save_prefs:
                    _upsert_profile(conn, uid, skills, education, exp_years, role, location)
                if record_history:
                    top_title = matches[0]["title"][:255] if matches else ""
                    top_score = int(matches[0]["match"]) if matches else None
                    _run(
                        conn,
                        "INSERT INTO jobprep_match_history "
                        "(id, user_id, skills_json, preferred_role, preferred_location, experience_years, "
                        "matches_count, top_match_title, top_match_score, is_sample, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            uuid.uuid4().hex, uid, json.dumps(skills), role, location,
                            exp_years, len(matches), top_title, top_score,
                            0 if feed.get("live") else 1, time.time(),
                        ),
                    )
        except Exception:
            log.exception("Failed to record jobprep match history for user %s", uid)

    return _no_store(jsonify(matches))


@bp.get("/api/jobprep/saved")
def list_saved():
    uid = _require_user()
    if not uid:
        return _error("Please log in to view your saved jobs.", 401)
    try:
        with _db() as conn:
            rows, _ = _run(
                conn,
                "SELECT * FROM jobprep_saved_jobs WHERE user_id = ? ORDER BY updated_at DESC",
                (uid,),
            )
    except Exception:
        log.exception("Failed to list saved jobs for user %s", uid)
        return _error("Could not load saved jobs.", 500)
    return _no_store(jsonify({"status": "success", "jobs": [_row_to_saved_job(r) for r in rows]}))


@bp.post("/api/jobprep/saved")
def save_job():
    uid = _require_user()
    if not uid:
        return _error("Please log in to save jobs.", 401)
    payload, err = _json_body()
    if err:
        return err

    job_id = str(payload.get("id") or payload.get("job_id") or "").strip()[:128]
    title = str(payload.get("title") or "").strip()[:255]
    company = str(payload.get("company") or "").strip()[:120]
    if not job_id or not title or not company:
        return _error("Job id, title, and company are required.", 400)

    status = str(payload.get("status") or "saved").strip().lower()
    if status not in ALLOWED_SAVED_STATUSES:
        return _error("Status must be 'saved' or 'applied'.", 400)

    skills_raw = payload.get("skills", [])
    skills = _clean_skills(skills_raw) if isinstance(skills_raw, list) else []
    if skills is None:
        skills = []

    location = str(payload.get("location") or "India").strip()[:160]
    job_type = str(payload.get("type") or "Not stated").strip()[:40]
    work_mode = str(payload.get("mode") or "Not stated").strip()[:40]
    experience = str(payload.get("experience") or "Not stated").strip()[:40]
    salary = str(payload.get("salary") or "Not published").strip()[:80]
    url = _safe_url(payload.get("url"))
    description = str(payload.get("description") or "").strip()[:4000]
    notes = str(payload.get("notes") or "").strip()[:1000]
    is_sample = 1 if payload.get("sample") else 0
    now = time.time()

    try:
        with _db() as conn:
            existing, _ = _run(
                conn,
                "SELECT * FROM jobprep_saved_jobs WHERE user_id = ? AND job_id = ?",
                (uid, job_id),
            )
            if existing:
                rec_id = existing[0]["id"]
                _run(
                    conn,
                    "UPDATE jobprep_saved_jobs SET title=?, company=?, location=?, job_type=?, "
                    "work_mode=?, experience=?, salary=?, url=?, skills_json=?, description=?, "
                    "status=?, notes=?, is_sample=?, updated_at=? WHERE user_id=? AND job_id=?",
                    (
                        title, company, location, job_type, work_mode, experience, salary, url,
                        json.dumps(skills), description, status, notes, is_sample, now, uid, job_id,
                    ),
                )
            else:
                rec_id = uuid.uuid4().hex
                _run(
                    conn,
                    "INSERT INTO jobprep_saved_jobs "
                    "(id, user_id, job_id, title, company, location, job_type, work_mode, experience, "
                    "salary, url, skills_json, description, status, notes, is_sample, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        rec_id, uid, job_id, title, company, location, job_type, work_mode, experience,
                        salary, url, json.dumps(skills), description, status, notes, is_sample, now, now,
                    ),
                )
            rows, _ = _run(
                conn,
                "SELECT * FROM jobprep_saved_jobs WHERE user_id = ? AND job_id = ?",
                (uid, job_id),
            )
    except Exception:
        log.exception("Failed to save job %s for user %s", job_id, uid)
        return _error("Could not save job.", 500)

    return _no_store(jsonify({"status": "success", "job": _row_to_saved_job(rows[0])})), 200


@bp.delete("/api/jobprep/saved/<path:job_id>")
def delete_saved(job_id):
    uid = _require_user()
    if not uid:
        return _error("Please log in to remove saved jobs.", 401)
    clean_id = job_id.strip()[:128]
    if not clean_id:
        return _error("Invalid job id.", 400)
    try:
        with _db() as conn:
            _, count = _run(
                conn,
                "DELETE FROM jobprep_saved_jobs WHERE user_id = ? AND job_id = ?",
                (uid, clean_id),
            )
    except Exception:
        log.exception("Failed to delete saved job %s for user %s", clean_id, uid)
        return _error("Could not remove saved job.", 500)
    if not count:
        return _error("Saved job not found.", 404)
    return _no_store(jsonify({"status": "success", "deleted": clean_id}))


@bp.get("/api/jobprep/history")
def match_history():
    uid = _require_user()
    if not uid:
        return _error("Please log in to view match history.", 401)
    try:
        with _db() as conn:
            rows, _ = _run(
                conn,
                "SELECT id, skills_json, preferred_role, preferred_location, experience_years, "
                "matches_count, top_match_title, top_match_score, is_sample, created_at "
                "FROM jobprep_match_history WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
                (uid,),
            )
    except Exception:
        log.exception("Failed to fetch match history for user %s", uid)
        return _error("Could not load match history.", 500)
    history = [
        {
            "id": r["id"],
            "skills": json.loads(r.get("skills_json") or "[]"),
            "role": r.get("preferred_role") or "",
            "location": r.get("preferred_location") or "",
            "experience": float(r.get("experience_years") or 0),
            "matches_count": int(r.get("matches_count") or 0),
            "top_match_title": r.get("top_match_title") or "",
            "top_match_score": r.get("top_match_score"),
            "sample": bool(r.get("is_sample")),
            "created_at": r.get("created_at"),
        }
        for r in rows
    ]
    return _no_store(jsonify({"status": "success", "history": history}))


def init_jobprep(app, db_factory, user_id_fn, get_resume_fn=None, storage_kind="sqlite"):
    """Register the Job Preparation blueprint and create missing tables idempotently."""
    conn = db_factory()
    try:
        for stmt in SCHEMA_STATEMENTS:
            _run(conn, stmt)
        conn.commit()
    finally:
        conn.close()

    app.extensions["jobprep"] = {
        "connect": db_factory,
        "user": user_id_fn,
        "get_resume": get_resume_fn,
        "storage_kind": storage_kind,
    }
    if "jobprep" not in app.blueprints:
        app.register_blueprint(bp)
    return app
