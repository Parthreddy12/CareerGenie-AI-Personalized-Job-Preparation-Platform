"""CareerGenie AI - Coding Practice module (a Flask blueprint).

    from coding_module import init_coding
    init_coding(app)
"""
import logging
import os
import sqlite3
import time
from contextlib import contextmanager
from urllib.parse import unquote, urlparse

from .routes import bp

__all__ = ["init_coding"]


class Database:
    """SQLite or MySQL. SQL uses "?" placeholders."""

    def __init__(self, url):
        self.mysql = url.startswith(("mysql://", "mysql+pymysql://"))
        if self.mysql:
            p = urlparse(url)
            self.params = dict(host=p.hostname or "127.0.0.1", port=p.port or 3306,
                               user=unquote(p.username or ""), password=unquote(p.password or ""),
                               database=p.path.lstrip("/"), charset="utf8mb4")
        elif url.startswith("sqlite:///"):
            self.path = url[len("sqlite:///"):]
        else:
            raise ValueError("CODING_DATABASE_URL must start with sqlite:/// or mysql://")

    @contextmanager
    def connect(self):
        if self.mysql:
            import pymysql
            conn = pymysql.connect(cursorclass=pymysql.cursors.DictCursor, **self.params)
        else:
            conn = sqlite3.connect(self.path, timeout=10)
            conn.row_factory = sqlite3.Row

        def run(sql, params=()):
            cur = conn.cursor()
            cur.execute(sql.replace("?", "%s") if self.mysql else sql, tuple(params))
            return cur

        try:
            yield run
            conn.commit()
        finally:
            conn.close()

    def all(self, sql, params=()):
        with self.connect() as run:
            return [dict(r) for r in run(sql, params).fetchall()]


def init_coding(app, **overrides):
    env = os.environ.get
    cfg = {
        "GEMINI_API_KEY": env("GEMINI_API_KEY", "").strip(),
        "GEMINI_MODEL": env("GEMINI_MODEL", "gemini-3.8-flash").strip(),
        "DATABASE_URL": env("CODING_DATABASE_URL", "sqlite:///coding.db"),
        "AUTH_MODE": env("CODING_AUTH_MODE", "session"),
        "SESSION_USER_KEY": env("CODING_SESSION_USER_KEY", "user_id"),
        "LOGIN_URL": env("CODING_LOGIN_URL", "/"),
        # Running submitted code is OFF unless explicitly switched on.
        "CODE_RUNNER": env("CODE_RUNNER", "off"),
    }
    cfg.update(overrides)
    db = Database(cfg["DATABASE_URL"])
    with db.connect() as run:
        run("CREATE TABLE IF NOT EXISTS cc_submissions ("
            "id VARCHAR(32) PRIMARY KEY, user_id VARCHAR(64) NOT NULL, problem_id VARCHAR(40) NOT NULL, "
            "language VARCHAR(10) NOT NULL, code MEDIUMTEXT NOT NULL, verdict VARCHAR(30) NOT NULL, "
            "passed INTEGER NOT NULL, total INTEGER NOT NULL, created_at DOUBLE PRECISION NOT NULL)")
    if cfg["CODE_RUNNER"] == "local":
        logging.getLogger(__name__).warning(
            "CODE_RUNNER=local runs submitted code on THIS computer without a sandbox. "
            "Use it only for your own local demo.")
    app.extensions["cg_coding"] = {"config": cfg, "db": db, "time": time}
    app.register_blueprint(bp)
    return app
