"""Persistence layer: SQLite (default for local unified app), MySQL (production), or Memory (tests)."""
import copy
import json
import logging
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

DEFAULT_SQLITE_PATH = Path(__file__).resolve().parent.parent / "careergenie.db"

MYSQL_DDL = [
    """CREATE TABLE IF NOT EXISTS interview_sessions (
        id CHAR(36) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, role VARCHAR(120) NOT NULL, level VARCHAR(30) NOT NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'active', overall_score DECIMAL(5,1) NULL, total_questions INT NOT NULL DEFAULT 0,
        state_json LONGTEXT NOT NULL, report_json LONGTEXT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        completed_at TIMESTAMP NULL, INDEX idx_user (user_id, created_at)) CHARACTER SET utf8mb4""",
    """CREATE TABLE IF NOT EXISTS interview_answers (
        id INT AUTO_INCREMENT PRIMARY KEY, session_id CHAR(36) NOT NULL, q_index INT NOT NULL, difficulty TINYINT NOT NULL,
        topic VARCHAR(120), question TEXT NOT NULL, answer TEXT NOT NULL, input_mode VARCHAR(10), score DECIMAL(3,1) NOT NULL,
        verdict VARCHAR(12) NOT NULL, evaluation_json TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_session (session_id), CONSTRAINT fk_ia_session FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE
    ) CHARACTER SET utf8mb4""",
    """CREATE TABLE IF NOT EXISTS user_resumes (
        user_id VARCHAR(64) PRIMARY KEY, original_filename VARCHAR(255), candidate_name VARCHAR(120),
        email VARCHAR(120), skills_json TEXT NOT NULL, education_json TEXT NOT NULL,
        experience_json TEXT NOT NULL, projects_json TEXT NOT NULL, certifications_json TEXT NOT NULL,
        summary TEXT, ats_score INT NULL, rating VARCHAR(40), recommended_roles_json TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) CHARACTER SET utf8mb4""",
]

SQLITE_DDL = [
    """CREATE TABLE IF NOT EXISTS interview_sessions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        role TEXT NOT NULL,
        level TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active',
        overall_score REAL NULL,
        total_questions INTEGER NOT NULL DEFAULT 0,
        state_json TEXT NOT NULL,
        report_json TEXT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        completed_at TEXT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_interview_sessions_user ON interview_sessions (user_id, created_at)",
    """CREATE TABLE IF NOT EXISTS interview_answers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        q_index INTEGER NOT NULL,
        difficulty INTEGER NOT NULL,
        topic TEXT,
        question TEXT NOT NULL,
        answer TEXT NOT NULL,
        input_mode TEXT,
        score REAL NOT NULL,
        verdict TEXT NOT NULL,
        evaluation_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE
    )""",
    "CREATE INDEX IF NOT EXISTS idx_interview_answers_session ON interview_answers (session_id)",
    """CREATE TABLE IF NOT EXISTS user_resumes (
        user_id TEXT PRIMARY KEY,
        original_filename TEXT,
        candidate_name TEXT,
        email TEXT,
        skills_json TEXT NOT NULL,
        education_json TEXT NOT NULL,
        experience_json TEXT NOT NULL,
        projects_json TEXT NOT NULL,
        certifications_json TEXT NOT NULL,
        summary TEXT,
        ats_score INTEGER NULL,
        rating TEXT,
        recommended_roles_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""",
]


def _now():
    return datetime.now(timezone.utc).isoformat()


def _normalize_resume_record(user_id, data):
    return {
        "user_id": str(user_id),
        "original_filename": str(data.get("original_filename") or "")[:255],
        "candidate_name": str(data.get("candidate_name") or "")[:120],
        "email": str(data.get("email") or "")[:120],
        "skills": list(data.get("skills") or [])[:50],
        "education": list(data.get("education") or [])[:8],
        "experience": list(data.get("experience") or [])[:15],
        "projects": list(data.get("projects") or [])[:15],
        "certifications": list(data.get("certifications") or [])[:10],
        "summary": str(data.get("summary") or "")[:1500],
        "ats_score": int(data["ats_score"]) if data.get("ats_score") is not None else None,
        "rating": str(data.get("rating") or "")[:40],
        "recommended_roles": list(data.get("recommended_roles") or [])[:5],
    }


class MemoryStore:
    kind = "memory"

    def __init__(self):
        self.s, self.resumes, self.lock = {}, {}, threading.Lock()

    def create_session(self, sid, user_id, role, level, state):
        now = _now()
        with self.lock:
            self.s[sid] = {
                "id": sid, "user_id": str(user_id), "role": role, "level": level,
                "status": "active", "overall_score": None, "total_questions": 0,
                "state": json.dumps(state), "report": None,
                "created_at": now, "updated_at": now, "completed_at": None, "turns": [],
            }

    def update_session(self, sid, state=None, status=None, overall=None, total=None, report=None):
        with self.lock:
            r = self.s[sid]
            if state is not None:
                r["state"] = json.dumps(state)
            if status:
                r["status"] = status
            if overall is not None:
                r["overall_score"] = overall
            if total is not None:
                r["total_questions"] = total
            if report is not None:
                r["report"] = json.dumps(report)
            r["updated_at"] = _now()
            if status in ("completed", "abandoned"):
                r["completed_at"] = r["updated_at"]

    def add_turn(self, sid, turn):
        with self.lock:
            self.s[sid]["turns"].append(copy.deepcopy(turn))

    def get_session(self, sid):
        with self.lock:
            r = self.s.get(sid)
            if not r:
                return None
            return {
                **{k: r[k] for k in ("id", "user_id", "role", "level", "status", "overall_score", "total_questions", "created_at", "completed_at")},
                "state": json.loads(r["state"]),
                "report": json.loads(r["report"]) if r["report"] else None,
            }

    def list_sessions(self, user_id, limit=30):
        with self.lock:
            rows = [r for r in self.s.values() if r["user_id"] == str(user_id)]
        rows.sort(key=lambda r: r["created_at"], reverse=True)
        out = []
        for r in rows[:limit]:
            try:
                itype = json.loads(r["state"]).get("interview_type", "adaptive")
            except Exception:
                itype = "adaptive"
            out.append({
                **{k: r[k] for k in ("id", "role", "level", "status", "overall_score", "total_questions", "created_at", "completed_at")},
                "interview_type": itype,
            })
        return out

    def get_active(self, user_id):
        active_rows = [r for r in self.list_sessions(user_id, 100) if r["status"] == "active"]
        return self.get_session(active_rows[0]["id"]) if active_rows else None

    def save_resume(self, user_id, data):
        rec = _normalize_resume_record(user_id, data)
        rec["updated_at"] = _now()
        with self.lock:
            self.resumes[str(user_id)] = rec
        return copy.deepcopy(rec)

    def get_resume(self, user_id):
        with self.lock:
            rec = self.resumes.get(str(user_id))
            return copy.deepcopy(rec) if rec else None


class SQLiteStore:
    kind = "sqlite"

    def __init__(self, db_path=None):
        raw_path = db_path or os.getenv("INTERVIEW_SQLITE_PATH") or os.getenv("CAREERGENIE_DB_PATH")
        self.path = Path(raw_path) if raw_path else DEFAULT_SQLITE_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.init_schema()

    def _conn(self):
        conn = sqlite3.connect(str(self.path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _run(self, sql, args=(), fetch=None):
        with self.lock:
            conn = self._conn()
            try:
                cur = conn.execute(sql, args)
                if fetch == "all":
                    rows = [dict(r) for r in cur.fetchall()]
                elif fetch == "one":
                    r = cur.fetchone()
                    rows = dict(r) if r else None
                else:
                    rows = None
                conn.commit()
                return rows
            finally:
                conn.close()

    def init_schema(self):
        with self.lock:
            conn = self._conn()
            try:
                for stmt in SQLITE_DDL:
                    conn.execute(stmt)
                conn.commit()
            finally:
                conn.close()

    def create_session(self, sid, user_id, role, level, state):
        now = _now()
        self._run(
            "INSERT INTO interview_sessions (id, user_id, role, level, status, total_questions, state_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 'active', 0, ?, ?, ?)",
            (sid, str(user_id), role, level, json.dumps(state), now, now),
        )

    def update_session(self, sid, state=None, status=None, overall=None, total=None, report=None):
        now = _now()
        sets, args = ["updated_at = ?"], [now]
        for col, val in (
            ("state_json", json.dumps(state) if state is not None else None),
            ("status", status),
            ("overall_score", overall),
            ("total_questions", total),
            ("report_json", json.dumps(report) if report is not None else None),
        ):
            if val is not None:
                sets.append(f"{col} = ?")
                args.append(val)
        if status in ("completed", "abandoned"):
            sets.append("completed_at = ?")
            args.append(now)
        self._run(f"UPDATE interview_sessions SET {', '.join(sets)} WHERE id = ?", (*args, sid))

    def add_turn(self, sid, t):
        ev = t["evaluation"]
        self._run(
            "INSERT INTO interview_answers (session_id, q_index, difficulty, topic, question, answer, input_mode, score, verdict, evaluation_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (sid, t["index"], t["difficulty"], t["topic"][:120], t["question"], t["answer"],
             t.get("input_mode"), ev["score"], ev["verdict"], json.dumps(ev), _now()),
        )

    @staticmethod
    def _full(r):
        if not r:
            return None
        r["state"] = json.loads(r.pop("state_json"))
        rep = r.pop("report_json", None)
        r["report"] = json.loads(rep) if rep else None
        r.pop("updated_at", None)
        if r.get("overall_score") is not None:
            r["overall_score"] = float(r["overall_score"])
        return r

    def get_session(self, sid):
        return self._full(self._run("SELECT * FROM interview_sessions WHERE id = ?", (sid,), "one"))

    def list_sessions(self, user_id, limit=30):
        rows = self._run(
            "SELECT id, role, level, status, overall_score, total_questions, state_json, created_at, completed_at "
            "FROM interview_sessions WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (str(user_id), limit), "all",
        )
        for r in rows:
            raw_state = r.pop("state_json", None)
            try:
                r["interview_type"] = json.loads(raw_state).get("interview_type", "adaptive") if raw_state else "adaptive"
            except Exception:
                r["interview_type"] = "adaptive"
            if r["overall_score"] is not None:
                r["overall_score"] = float(r["overall_score"])
        return rows

    def get_active(self, user_id):
        return self._full(self._run(
            "SELECT * FROM interview_sessions WHERE user_id = ? AND status = 'active' ORDER BY updated_at DESC LIMIT 1",
            (str(user_id),), "one",
        ))

    def save_resume(self, user_id, data):
        rec = _normalize_resume_record(user_id, data)
        now = _now()
        self._run(
            """INSERT INTO user_resumes (
                user_id, original_filename, candidate_name, email, skills_json, education_json,
                experience_json, projects_json, certifications_json, summary, ats_score, rating,
                recommended_roles_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                original_filename = excluded.original_filename,
                candidate_name = excluded.candidate_name,
                email = excluded.email,
                skills_json = excluded.skills_json,
                education_json = excluded.education_json,
                experience_json = excluded.experience_json,
                projects_json = excluded.projects_json,
                certifications_json = excluded.certifications_json,
                summary = excluded.summary,
                ats_score = excluded.ats_score,
                rating = excluded.rating,
                recommended_roles_json = excluded.recommended_roles_json,
                updated_at = excluded.updated_at""",
            (
                rec["user_id"], rec["original_filename"], rec["candidate_name"], rec["email"],
                json.dumps(rec["skills"]), json.dumps(rec["education"]),
                json.dumps(rec["experience"]), json.dumps(rec["projects"]),
                json.dumps(rec["certifications"]), rec["summary"], rec["ats_score"],
                rec["rating"], json.dumps(rec["recommended_roles"]), now,
            ),
        )
        rec["updated_at"] = now
        return rec

    def get_resume(self, user_id):
        row = self._run("SELECT * FROM user_resumes WHERE user_id = ?", (str(user_id),), "one")
        if not row:
            return None
        return {
            "user_id": row["user_id"],
            "original_filename": row["original_filename"],
            "candidate_name": row["candidate_name"],
            "email": row["email"],
            "skills": json.loads(row["skills_json"] or "[]"),
            "education": json.loads(row["education_json"] or "[]"),
            "experience": json.loads(row["experience_json"] or "[]"),
            "projects": json.loads(row["projects_json"] or "[]"),
            "certifications": json.loads(row["certifications_json"] or "[]"),
            "summary": row["summary"] or "",
            "ats_score": row["ats_score"],
            "rating": row["rating"] or "",
            "recommended_roles": json.loads(row["recommended_roles_json"] or "[]"),
            "updated_at": row["updated_at"],
        }


class MySQLStore:
    kind = "mysql"

    def _conn(self):
        cfg = dict(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "CareerGenie"),
            autocommit=True,
            charset="utf8mb4",
        )
        try:
            import mysql.connector
            return mysql.connector.connect(**cfg), "mysql_connector"
        except ImportError:
            import pymysql
            return pymysql.connect(cursorclass=pymysql.cursors.DictCursor, **cfg), "pymysql"

    def _run(self, sql, args=(), fetch=None):
        conn, driver = self._conn()
        try:
            cur = conn.cursor(dictionary=True) if driver == "mysql_connector" else conn.cursor()
            cur.execute(sql, args)
            if fetch == "all":
                return cur.fetchall()
            if fetch == "one":
                return cur.fetchone()
            return None
        finally:
            conn.close()

    def init_schema(self):
        for stmt in MYSQL_DDL:
            self._run(stmt)

    def create_session(self, sid, user_id, role, level, state):
        self._run(
            "INSERT INTO interview_sessions (id,user_id,role,level,state_json) VALUES (%s,%s,%s,%s,%s)",
            (sid, str(user_id), role, level, json.dumps(state)),
        )

    def update_session(self, sid, state=None, status=None, overall=None, total=None, report=None):
        sets, args = [], []
        for col, val in (
            ("state_json", json.dumps(state) if state is not None else None),
            ("status", status),
            ("overall_score", overall),
            ("total_questions", total),
            ("report_json", json.dumps(report) if report is not None else None),
        ):
            if val is not None:
                sets.append(f"{col}=%s")
                args.append(val)
        if status in ("completed", "abandoned"):
            sets.append("completed_at=NOW()")
        if sets:
            self._run(f"UPDATE interview_sessions SET {', '.join(sets)} WHERE id=%s", (*args, sid))

    def add_turn(self, sid, t):
        ev = t["evaluation"]
        self._run(
            "INSERT INTO interview_answers (session_id,q_index,difficulty,topic,question,answer,input_mode,score,verdict,evaluation_json) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (sid, t["index"], t["difficulty"], t["topic"][:120], t["question"], t["answer"],
             t.get("input_mode"), ev["score"], ev["verdict"], json.dumps(ev)),
        )

    @staticmethod
    def _full(r):
        if not r:
            return None
        r["state"] = json.loads(r.pop("state_json"))
        rep = r.pop("report_json", None)
        r["report"] = json.loads(rep) if rep else None
        for k in ("created_at", "completed_at"):
            r[k] = r[k].isoformat() if r.get(k) else None
        r.pop("updated_at", None)
        if r.get("overall_score") is not None:
            r["overall_score"] = float(r["overall_score"])
        return r

    def get_session(self, sid):
        return self._full(self._run("SELECT * FROM interview_sessions WHERE id=%s", (sid,), "one"))

    def list_sessions(self, user_id, limit=30):
        rows = self._run(
            "SELECT id,role,level,status,overall_score,total_questions,state_json,created_at,completed_at "
            "FROM interview_sessions WHERE user_id=%s ORDER BY created_at DESC LIMIT %s",
            (str(user_id), limit), "all",
        )
        for r in rows:
            raw_state = r.pop("state_json", None)
            try:
                r["interview_type"] = json.loads(raw_state).get("interview_type", "adaptive") if raw_state else "adaptive"
            except Exception:
                r["interview_type"] = "adaptive"
            for k in ("created_at", "completed_at"):
                r[k] = r[k].isoformat() if r.get(k) else None
            if r["overall_score"] is not None:
                r["overall_score"] = float(r["overall_score"])
        return rows

    def get_active(self, user_id):
        return self._full(self._run(
            "SELECT * FROM interview_sessions WHERE user_id=%s AND status='active' ORDER BY updated_at DESC LIMIT 1",
            (str(user_id),), "one",
        ))

    def save_resume(self, user_id, data):
        rec = _normalize_resume_record(user_id, data)
        now = _now()
        self._run(
            """INSERT INTO user_resumes (
                user_id, original_filename, candidate_name, email, skills_json, education_json,
                experience_json, projects_json, certifications_json, summary, ats_score, rating,
                recommended_roles_json
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE
                original_filename=VALUES(original_filename), candidate_name=VALUES(candidate_name),
                email=VALUES(email), skills_json=VALUES(skills_json), education_json=VALUES(education_json),
                experience_json=VALUES(experience_json), projects_json=VALUES(projects_json),
                certifications_json=VALUES(certifications_json), summary=VALUES(summary),
                ats_score=VALUES(ats_score), rating=VALUES(rating),
                recommended_roles_json=VALUES(recommended_roles_json)""",
            (
                rec["user_id"], rec["original_filename"], rec["candidate_name"], rec["email"],
                json.dumps(rec["skills"]), json.dumps(rec["education"]),
                json.dumps(rec["experience"]), json.dumps(rec["projects"]),
                json.dumps(rec["certifications"]), rec["summary"], rec["ats_score"],
                rec["rating"], json.dumps(rec["recommended_roles"]),
            ),
        )
        rec["updated_at"] = now
        return rec

    def get_resume(self, user_id):
        row = self._run("SELECT * FROM user_resumes WHERE user_id=%s", (str(user_id),), "one")
        if not row:
            return None
        updated = row.get("updated_at")
        return {
            "user_id": row["user_id"],
            "original_filename": row["original_filename"],
            "candidate_name": row["candidate_name"],
            "email": row["email"],
            "skills": json.loads(row["skills_json"] or "[]"),
            "education": json.loads(row["education_json"] or "[]"),
            "experience": json.loads(row["experience_json"] or "[]"),
            "projects": json.loads(row["projects_json"] or "[]"),
            "certifications": json.loads(row["certifications_json"] or "[]"),
            "summary": row["summary"] or "",
            "ats_score": row["ats_score"],
            "rating": row["rating"] or "",
            "recommended_roles": json.loads(row["recommended_roles_json"] or "[]"),
            "updated_at": updated.isoformat() if hasattr(updated, "isoformat") else updated,
        }


def make_store():
    mode = (os.getenv("DB_ENGINE") or os.getenv("INTERVIEW_STORAGE") or "").strip().lower()
    if mode == "memory":
        log.warning("Interview storage: IN-MEMORY (results are lost on restart).")
        return MemoryStore()
    if mode == "mysql" or (mode != "sqlite" and os.getenv("DB_NAME", "").strip()):
        store = MySQLStore()
        if os.getenv("INTERVIEW_AUTO_CREATE_TABLES", "1") == "1":
            store.init_schema()
        log.info("Interview storage: MySQL (%s)", os.getenv("DB_NAME"))
        return store
    store = SQLiteStore()
    log.info("Interview storage: SQLite (%s)", store.path)
    return store
