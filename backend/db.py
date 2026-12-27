"""Centralized database layer for CareerGenie AI.

Supports:
  - MySQL (`CareerGenie` database) via PyMySQL or mysql-connector-python when
    INTERVIEW_STORAGE=mysql (or DB_ENGINE=mysql).
  - SQLite (`backend/careergenie.db` or INTERVIEW_SQLITE_PATH) when
    INTERVIEW_STORAGE=sqlite (used by automated tests or zero-setup local runs).

All modules share this single database connection helper and the single
`users.id` primary key.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import threading

DEFAULT_SQLITE_PATH = Path(__file__).resolve().parent / "careergenie.db"

_sqlite_lock = threading.RLock()


def storage_mode():
    mode = (os.getenv("DB_ENGINE") or os.getenv("INTERVIEW_STORAGE") or "sqlite").strip().lower()
    if mode == "mysql":
        return "mysql"
    if mode == "memory":
        return "memory"
    return "sqlite"


def is_mysql():
    return storage_mode() == "mysql"


def sqlite_path():
    raw = (os.getenv("CAREERGENIE_SQLITE_PATH") or os.getenv("INTERVIEW_SQLITE_PATH") or "").strip()
    return Path(raw) if raw else DEFAULT_SQLITE_PATH


def mysql_config(include_db=True):
    cfg = {
        "host": (os.getenv("DB_HOST") or "localhost").strip(),
        "port": int((os.getenv("DB_PORT") or "3306").strip()),
        "user": (os.getenv("DB_USER") or "root").strip(),
        "password": os.getenv("DB_PASSWORD") or "",
        "charset": "utf8mb4",
    }
    if include_db:
        cfg["database"] = (os.getenv("DB_NAME") or "CareerGenie").strip()
    return cfg


def connect(mysql_dict=False):
    """Open and return a new DB-API connection (MySQL or SQLite)."""
    if is_mysql():
        import pymysql
        kwargs = mysql_config(include_db=True)
        if mysql_dict:
            kwargs["cursorclass"] = pymysql.cursors.DictCursor
        return pymysql.connect(**kwargs)
    path = sqlite_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def get_conn(mysql_dict=True):
    conn = connect(mysql_dict=mysql_dict)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def execute(conn, sql, params=(), fetch=None):
    """Execute parameterized SQL on either SQLite (?) or MySQL (%s).

    fetch: None | "one" | "all" | "lastrowid" | "rowcount"
    """
    is_sqlite = isinstance(conn, sqlite3.Connection)
    query = sql if is_sqlite else sql.replace("?", "%s")
    if is_sqlite:
        with _sqlite_lock:
            cur = conn.execute(query, tuple(params))
            if fetch == "one":
                row = cur.fetchone()
                return dict(row) if row is not None else None
            if fetch == "all":
                return [dict(r) for r in cur.fetchall()]
            if fetch == "lastrowid":
                return cur.lastrowid
            if fetch == "rowcount":
                return cur.rowcount
            return None
    cur = conn.cursor()
    try:
        cur.execute(query, tuple(params))
        if fetch == "one":
            row = cur.fetchone()
            if row is None:
                return None
            if isinstance(row, dict):
                return row
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))
        if fetch == "all":
            rows = cur.fetchall()
            if not rows:
                return []
            if isinstance(rows[0], dict):
                return rows
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in rows]
        if fetch == "lastrowid":
            return cur.lastrowid
        if fetch == "rowcount":
            return cur.rowcount
        return None
    finally:
        cur.close()


def is_integrity_error(exc):
    name = type(exc).__name__
    return isinstance(exc, sqlite3.IntegrityError) or name == "IntegrityError"


MYSQL_SCHEMA_DDL = [
    # 1. Required core tables
    """CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        full_name VARCHAR(120) NOT NULL,
        username VARCHAR(50) NOT NULL,
        email VARCHAR(160) NOT NULL,
        password_hash VARCHAR(255) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uniq_users_username (username),
        UNIQUE KEY uniq_users_email (email)
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS resume_analysis (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        resume_filename VARCHAR(255) NOT NULL,
        ats_score INT NOT NULL,
        resume_rating VARCHAR(40) NOT NULL DEFAULT '',
        analysis_feedback LONGTEXT NOT NULL,
        uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_ra_user_date (user_id, uploaded_at),
        CONSTRAINT fk_ra_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS aptitude_scores (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        total_questions INT NOT NULL,
        correct_answers INT NOT NULL,
        score DECIMAL(6,2) NOT NULL,
        percentage DECIMAL(5,2) NOT NULL,
        category VARCHAR(32) NOT NULL DEFAULT 'mixed',
        difficulty VARCHAR(16) NOT NULL DEFAULT 'easy',
        test_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_apt_user_date (user_id, test_date),
        CONSTRAINT fk_apt_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS coding_scores (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        problems_attempted INT NOT NULL DEFAULT 0,
        problems_solved INT NOT NULL DEFAULT 0,
        score DECIMAL(6,2) NOT NULL,
        percentage DECIMAL(5,2) NOT NULL,
        difficulty_level VARCHAR(20) NOT NULL DEFAULT 'Easy',
        problem_id VARCHAR(40) NOT NULL DEFAULT '',
        verdict VARCHAR(30) NOT NULL DEFAULT '',
        submission_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_cs_user_date (user_id, submission_date),
        CONSTRAINT fk_cs_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS interview_scores (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        interview_type VARCHAR(30) NOT NULL DEFAULT 'adaptive',
        role VARCHAR(120) NOT NULL DEFAULT '',
        technical_score DECIMAL(5,1) NOT NULL DEFAULT 0,
        communication_score DECIMAL(5,1) NOT NULL DEFAULT 0,
        confidence_score DECIMAL(5,1) NOT NULL DEFAULT 0,
        overall_score DECIMAL(5,1) NOT NULL DEFAULT 0,
        feedback LONGTEXT NOT NULL,
        interview_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_is_user_date (user_id, interview_date),
        CONSTRAINT fk_is_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS job_applications (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        external_job_id VARCHAR(128) NOT NULL,
        company_name VARCHAR(120) NOT NULL,
        job_title VARCHAR(255) NOT NULL,
        job_location VARCHAR(160) NOT NULL DEFAULT 'India',
        job_type VARCHAR(40) NOT NULL DEFAULT 'Not stated',
        work_mode VARCHAR(40) NOT NULL DEFAULT 'Not stated',
        experience VARCHAR(40) NOT NULL DEFAULT 'Not stated',
        salary VARCHAR(80) NOT NULL DEFAULT 'Not published',
        application_status VARCHAR(20) NOT NULL DEFAULT 'saved',
        job_url TEXT NOT NULL,
        skills_json TEXT NOT NULL,
        description TEXT NOT NULL,
        notes TEXT NOT NULL,
        is_sample TINYINT NOT NULL DEFAULT 0,
        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uniq_ja_user_job (user_id, external_job_id),
        INDEX idx_ja_user_status (user_id, application_status),
        CONSTRAINT fk_ja_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    # 2. Supporting module tables (using the same users.id)
    """CREATE TABLE IF NOT EXISTS user_resumes (
        user_id VARCHAR(64) PRIMARY KEY,
        original_filename VARCHAR(255),
        candidate_name VARCHAR(120),
        email VARCHAR(120),
        skills_json TEXT NOT NULL,
        education_json TEXT NOT NULL,
        experience_json TEXT NOT NULL,
        projects_json TEXT NOT NULL,
        certifications_json TEXT NOT NULL,
        summary TEXT,
        ats_score INT NULL,
        rating VARCHAR(40),
        recommended_roles_json TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS interview_sessions (
        id CHAR(36) PRIMARY KEY,
        user_id VARCHAR(64) NOT NULL,
        role VARCHAR(120) NOT NULL,
        level VARCHAR(30) NOT NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'active',
        overall_score DECIMAL(5,1) NULL,
        total_questions INT NOT NULL DEFAULT 0,
        state_json LONGTEXT NOT NULL,
        report_json LONGTEXT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        completed_at TIMESTAMP NULL,
        INDEX idx_isess_user (user_id, created_at)
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS interview_answers (
        id INT AUTO_INCREMENT PRIMARY KEY,
        session_id CHAR(36) NOT NULL,
        q_index INT NOT NULL,
        difficulty TINYINT NOT NULL,
        topic VARCHAR(120),
        question TEXT NOT NULL,
        answer TEXT NOT NULL,
        input_mode VARCHAR(10),
        score DECIMAL(3,1) NOT NULL,
        verdict VARCHAR(12) NOT NULL,
        evaluation_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_ians_session (session_id),
        CONSTRAINT fk_ians_session FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS aptitude_attempts (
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
        percentage DOUBLE NULL,
        INDEX idx_aa_user (user_id, status)
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS cc_submissions (
        id VARCHAR(32) PRIMARY KEY,
        user_id VARCHAR(64) NOT NULL,
        problem_id VARCHAR(40) NOT NULL,
        language VARCHAR(10) NOT NULL,
        code MEDIUMTEXT NOT NULL,
        verdict VARCHAR(30) NOT NULL,
        passed INT NOT NULL,
        total INT NOT NULL,
        created_at DOUBLE NOT NULL,
        INDEX idx_cc_user (user_id, created_at)
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

    """CREATE TABLE IF NOT EXISTS jobprep_profiles (
        user_id VARCHAR(64) PRIMARY KEY,
        skills_json TEXT NOT NULL,
        education VARCHAR(200) NOT NULL DEFAULT '',
        experience_years DOUBLE NOT NULL DEFAULT 0,
        preferred_role VARCHAR(120) NOT NULL DEFAULT '',
        preferred_location VARCHAR(120) NOT NULL DEFAULT '',
        updated_at DOUBLE NOT NULL
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",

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
        created_at DOUBLE NOT NULL,
        INDEX idx_jpm_user (user_id, created_at)
    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci""",
]


SQLITE_SCHEMA_DDL = [
    """CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )""",

    """CREATE TABLE IF NOT EXISTS resume_analysis (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        resume_filename TEXT NOT NULL,
        ats_score INTEGER NOT NULL,
        resume_rating TEXT NOT NULL DEFAULT '',
        analysis_feedback TEXT NOT NULL,
        uploaded_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )""",
    "CREATE INDEX IF NOT EXISTS idx_ra_user_date ON resume_analysis (user_id, uploaded_at)",

    """CREATE TABLE IF NOT EXISTS aptitude_scores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        total_questions INTEGER NOT NULL,
        correct_answers INTEGER NOT NULL,
        score REAL NOT NULL,
        percentage REAL NOT NULL,
        category TEXT NOT NULL DEFAULT 'mixed',
        difficulty TEXT NOT NULL DEFAULT 'easy',
        test_date TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )""",
    "CREATE INDEX IF NOT EXISTS idx_apt_user_date ON aptitude_scores (user_id, test_date)",

    """CREATE TABLE IF NOT EXISTS coding_scores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        problems_attempted INTEGER NOT NULL DEFAULT 0,
        problems_solved INTEGER NOT NULL DEFAULT 0,
        score REAL NOT NULL,
        percentage REAL NOT NULL,
        difficulty_level TEXT NOT NULL DEFAULT 'Easy',
        problem_id TEXT NOT NULL DEFAULT '',
        verdict TEXT NOT NULL DEFAULT '',
        submission_date TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )""",
    "CREATE INDEX IF NOT EXISTS idx_cs_user_date ON coding_scores (user_id, submission_date)",

    """CREATE TABLE IF NOT EXISTS interview_scores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        interview_type TEXT NOT NULL DEFAULT 'adaptive',
        role TEXT NOT NULL DEFAULT '',
        technical_score REAL NOT NULL DEFAULT 0,
        communication_score REAL NOT NULL DEFAULT 0,
        confidence_score REAL NOT NULL DEFAULT 0,
        overall_score REAL NOT NULL DEFAULT 0,
        feedback TEXT NOT NULL,
        interview_date TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )""",
    "CREATE INDEX IF NOT EXISTS idx_is_user_date ON interview_scores (user_id, interview_date)",

    """CREATE TABLE IF NOT EXISTS job_applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        external_job_id TEXT NOT NULL,
        company_name TEXT NOT NULL,
        job_title TEXT NOT NULL,
        job_location TEXT NOT NULL DEFAULT 'India',
        job_type TEXT NOT NULL DEFAULT 'Not stated',
        work_mode TEXT NOT NULL DEFAULT 'Not stated',
        experience TEXT NOT NULL DEFAULT 'Not stated',
        salary TEXT NOT NULL DEFAULT 'Not published',
        application_status TEXT NOT NULL DEFAULT 'saved',
        job_url TEXT NOT NULL,
        skills_json TEXT NOT NULL,
        description TEXT NOT NULL,
        notes TEXT NOT NULL,
        is_sample INTEGER NOT NULL DEFAULT 0,
        applied_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (user_id, external_job_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )""",
    "CREATE INDEX IF NOT EXISTS idx_ja_user_status ON job_applications (user_id, application_status)",

    # Supporting module tables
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
    """CREATE TABLE IF NOT EXISTS aptitude_attempts (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        category TEXT NOT NULL,
        difficulty TEXT NOT NULL,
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
    )""",
    "CREATE INDEX IF NOT EXISTS idx_aa_user ON aptitude_attempts (user_id, status)",
    """CREATE TABLE IF NOT EXISTS cc_submissions (
        id VARCHAR(32) PRIMARY KEY,
        user_id VARCHAR(64) NOT NULL,
        problem_id VARCHAR(40) NOT NULL,
        language VARCHAR(10) NOT NULL,
        code TEXT NOT NULL,
        verdict VARCHAR(30) NOT NULL,
        passed INTEGER NOT NULL,
        total INTEGER NOT NULL,
        created_at DOUBLE NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_cc_user ON cc_submissions (user_id, created_at)",
    """CREATE TABLE IF NOT EXISTS jobprep_profiles (
        user_id TEXT PRIMARY KEY,
        skills_json TEXT NOT NULL,
        education TEXT NOT NULL DEFAULT '',
        experience_years DOUBLE NOT NULL DEFAULT 0,
        preferred_role TEXT NOT NULL DEFAULT '',
        preferred_location TEXT NOT NULL DEFAULT '',
        updated_at DOUBLE NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS jobprep_match_history (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        skills_json TEXT NOT NULL,
        preferred_role TEXT NOT NULL DEFAULT '',
        preferred_location TEXT NOT NULL DEFAULT '',
        experience_years DOUBLE NOT NULL DEFAULT 0,
        matches_count INT NOT NULL DEFAULT 0,
        top_match_title TEXT NOT NULL DEFAULT '',
        top_match_score INT NULL,
        is_sample TINYINT NOT NULL DEFAULT 0,
        created_at DOUBLE NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_jpm_user ON jobprep_match_history (user_id, created_at)",
]


def ensure_database_exists_mysql():
    """Create the CareerGenie MySQL database if it doesn't exist yet (best-effort)."""
    if not is_mysql():
        return
    import pymysql
    cfg = mysql_config(include_db=False)
    db_name = (os.getenv("DB_NAME") or "CareerGenie").strip()
    if not db_name or not all(c.isalnum() or c == "_" for c in db_name):
        raise ValueError("Invalid DB_NAME environment variable.")
    conn = pymysql.connect(**cfg)
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            conn.commit()
        finally:
            cur.close()
    finally:
        conn.close()


def ensure_schema():
    """Create all core and supporting CareerGenie tables idempotently."""
    if storage_mode() == "memory":
        return
    if is_mysql():
        if os.getenv("AUTO_CREATE_DB", "1") == "1":
            ensure_database_exists_mysql()
        ddl = MYSQL_SCHEMA_DDL
    else:
        ddl = SQLITE_SCHEMA_DDL

    with get_conn(mysql_dict=True) as conn:
        for stmt in ddl:
            execute(conn, stmt)


def int_user_id(uid):
    """Return an integer users.id when possible, or None for non-numeric dev IDs."""
    try:
        val = int(str(uid).strip())
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None
