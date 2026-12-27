"""Comprehensive test suite for CareerGenie AI.

Tests:
  - Interview adaptive workflow (mocked Gemini)
  - SQLite persistence across restarts
  - Full authentication system (register, duplicate username/email, login by
    username & email, wrong password, session persistence, logout)
  - CSRF protection on state-changing API requests
  - Protected HTML pages & API routes (401 / 302 redirects)
  - All 6 relational tables (`users`, `resume_analysis`, `aptitude_scores`,
    `coding_scores`, `interview_scores`, `job_applications`) linked to users.id
  - Dynamic Progress Dashboard (real records, zero dummy data, empty state)
  - Strict two-account user data isolation across EVERY module
  - Job Preparation Adzuna live parsing, deduplication, Sr. filter, 401 message
"""
import io
import itertools
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import docx  # noqa: E402
from flask import Flask  # noqa: E402

import db as cg_db  # noqa: E402
from interview_agent import gemini_client, prompts, register_interview, routes  # noqa: E402
from interview_agent.interview_manager import InterviewManager  # noqa: E402
from interview_agent.storage import SQLiteStore  # noqa: E402

counter = itertools.count(1)
captured_prompts = []


def fake_gemini(system, prompt, temperature=0.5, retries=2):
    captured_prompts.append((system, prompt))
    if system == prompts.EVALUATOR_SYSTEM:
        ans = prompt.split("<candidate_answer>")[1]
        if "GARBLE" in ans and "NO - you must" not in prompt:
            return {"is_unclear": True, "unclear_reason": "garbled"}
        s = 9 if "STRONG" in ans else 6 if "OKAY" in ans else 2
        return {
            "is_unclear": False,
            "topic": "Topic",
            "scores": {k: s for k in ("technical", "conceptual", "relevance", "problem_solving", "communication")},
            "overall_score": s,
            "correct_points": ["Good explanation"] if s > 4 else [],
            "missing_points": ["Missing edge case"] if s < 9 else [],
            "incorrect_information": [],
            "improvement_suggestions": ["Give a concrete example"],
            "better_answer": "Model answer",
        }
    if system == prompts.REPORT_SYSTEM:
        raise gemini_client.GeminiError("simulated narrative outage")
    n = next(counter)
    qtype = "hr" if "Question type: hr" in prompt else "behavioral" if "Question type: behavioral" in prompt else "technical"
    return {
        "question": f"Unique interview question number {n} about core concept {n * 7}",
        "topic": f"Topic{n % 3}",
        "question_type": qtype,
        "acknowledgement": "Thanks for explaining that.",
    }


class InterviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        captured_prompts.clear()
        self._orig_gen = gemini_client.generate_json
        gemini_client.generate_json = fake_gemini
        self._orig_storage = os.environ.get("INTERVIEW_STORAGE")
        self._orig_dev = os.environ.get("INTERVIEW_ALLOW_DEV_USER")
        os.environ["INTERVIEW_STORAGE"] = "memory"
        os.environ["INTERVIEW_ALLOW_DEV_USER"] = "1"
        routes._mgr.clear()
        app = Flask(__name__)
        register_interview(app)
        self.c = app.test_client()

    def tearDown(self):
        gemini_client.generate_json = self._orig_gen
        for key, val in (("INTERVIEW_STORAGE", self._orig_storage), ("INTERVIEW_ALLOW_DEV_USER", self._orig_dev)):
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val
        routes._mgr.clear()

    def run_interview(self, answers, interview_type="adaptive"):
        r = self.c.post("/api/interview/start", json={
            "role": "Data Analyst", "level": "junior", "interview_type": interview_type
        }).get_json()
        sid, nxt, log = r["session_id"], r["next"], []
        for a in itertools.chain(answers, itertools.repeat(answers[-1])):
            r = self.c.post(f"/api/interview/{sid}/answer", json={
                "answer": a, "question_index": nxt["index"], "input_mode": "voice"
            }).get_json()
            log.append(r)
            if r.get("finished"):
                return r, log
            if r["status"] == "ok":
                nxt = r["next"]
            if len(log) > 40:
                self.fail("Interview never finished")

    def test_strong_goes_to_max_and_difficulty_rises(self):
        r, log = self.run_interview(["STRONG answer here"])
        self.assertEqual(r["report"]["counts"]["total"], 15)
        self.assertEqual(r["report"]["end_reason"], "max_reached")
        self.assertEqual(max(x["difficulty"] for x in r["report"]["difficulty_progression"]), 5)
        self.assertTrue(any(l["decision"]["mode"] == "follow_up_deeper" for l in log))

    def test_average_stops_at_ten(self):
        r, _ = self.run_interview(["OKAY answer here"])
        self.assertEqual(r["report"]["counts"]["total"], 10)
        self.assertEqual(r["report"]["end_reason"], "enough_assessed")

    def test_poor_warns_then_ends_early(self):
        r, log = self.run_interview(["WEAK idk"])
        self.assertEqual(r["report"]["end_reason"], "poor_fundamentals")
        self.assertLess(r["report"]["counts"]["total"], 8)
        self.assertTrue(any("step back" in (l.get("next") or {}).get("notice", "") for l in log))

    def test_unclear_speech_asks_repeat_then_grades(self):
        r = self.c.post("/api/interview/start", json={"role": "Java Developer", "level": "beginner"}).get_json()
        sid, idx = r["session_id"], r["next"]["index"]
        for _ in range(2):
            u = self.c.post(f"/api/interview/{sid}/answer", json={"answer": "GARBLE", "question_index": idx}).get_json()
            self.assertEqual(u["status"], "unclear")
        g = self.c.post(f"/api/interview/{sid}/answer", json={"answer": "GARBLE", "question_index": idx}).get_json()
        self.assertEqual(g["status"], "ok")

    def test_requires_login_when_dev_user_disabled(self):
        os.environ["INTERVIEW_ALLOW_DEV_USER"] = "0"
        self.assertEqual(self.c.post("/api/interview/start", json={"role": "Python Developer"}).status_code, 401)
        self.assertEqual(self.c.get("/api/interview/history").status_code, 401)


class SQLitePersistenceTests(unittest.TestCase):
    def setUp(self):
        self._orig_gen = gemini_client.generate_json
        gemini_client.generate_json = fake_gemini
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_careergenie.db"

    def tearDown(self):
        gemini_client.generate_json = self._orig_gen
        self.tmp.cleanup()

    def test_persists_sessions_reports_and_resumes_across_restarts(self):
        store1 = SQLiteStore(self.db_path)
        mgr1 = InterviewManager(store1)
        store1.save_resume("1", {
            "original_filename": "alice.docx",
            "candidate_name": "Alice Smith",
            "skills": ["python", "flask", "sql"],
            "projects": ["CareerGenie API"],
            "ats_score": 82,
            "rating": "Very Good",
            "recommended_roles": ["Python Developer"],
        })
        start = mgr1.start("1", "Python Developer", "junior", "Alice", "technical", store1.get_resume("1"))
        mgr1.submit_answer(start["session_id"], "1", "STRONG answer about Flask", "text", 1)
        mgr1.end(start["session_id"], "1")

        store2 = SQLiteStore(self.db_path)
        self.assertEqual(len(store2.list_sessions("1")), 1)
        self.assertEqual(store2.list_sessions("2"), [])
        self.assertEqual(store2.get_resume("1")["ats_score"], 82)


class UnifiedAuthAndModulesTests(unittest.TestCase):
    def setUp(self):
        captured_prompts.clear()
        self._orig_gen = gemini_client.generate_json
        gemini_client.generate_json = fake_gemini
        self.tmp = tempfile.TemporaryDirectory()
        self.db_file = Path(self.tmp.name) / "cg_main_test.db"
        keys = (
            "INTERVIEW_STORAGE", "DB_ENGINE", "CAREERGENIE_SQLITE_PATH",
            "INTERVIEW_SQLITE_PATH", "CODING_DATABASE_URL",
            "INTERVIEW_ALLOW_DEV_USER", "APTITUDE_AUTH_MODE",
            "CODING_AUTH_MODE", "JOBPREP_AUTH_MODE",
            "ADZUNA_APP_ID", "ADZUNA_APP_KEY", "FLASK_SECRET_KEY",
        )
        self._env_backup = {k: os.environ.get(k) for k in keys}
        os.environ["INTERVIEW_STORAGE"] = "sqlite"
        os.environ["DB_ENGINE"] = "sqlite"
        os.environ["CAREERGENIE_SQLITE_PATH"] = str(self.db_file)
        os.environ["INTERVIEW_SQLITE_PATH"] = str(self.db_file)
        os.environ["CODING_DATABASE_URL"] = f"sqlite:///{self.db_file.as_posix()}"
        os.environ["INTERVIEW_ALLOW_DEV_USER"] = "0"
        os.environ["APTITUDE_AUTH_MODE"] = "session"
        os.environ["CODING_AUTH_MODE"] = "session"
        os.environ["JOBPREP_AUTH_MODE"] = "session"
        os.environ["FLASK_SECRET_KEY"] = "test-secret-key-for-unit-tests-only-123456"
        os.environ.pop("ADZUNA_APP_ID", None)
        os.environ.pop("ADZUNA_APP_KEY", None)
        routes._mgr.clear()

        import importlib
        import app as main_app
        importlib.reload(main_app)
        main_app.app.config["TESTING"] = True
        self.app = main_app.app
        self.client = self.app.test_client()

    def tearDown(self):
        gemini_client.generate_json = self._orig_gen
        for k, v in self._env_backup.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        routes._mgr.clear()
        self.tmp.cleanup()

    def _make_sample_docx(self, name="Aarav Patel"):
        doc = docx.Document()
        doc.add_paragraph(name)
        doc.add_paragraph("student@example.com | +91 9876543210 | github.com/student")
        doc.add_paragraph("Summary")
        doc.add_paragraph("Computer science student building Python Flask APIs and SQL applications.")
        doc.add_paragraph("Technical Skills")
        doc.add_paragraph("Python, Flask, SQL, MySQL, Pandas, HTML, CSS, JavaScript, Git, Docker")
        doc.add_paragraph("Projects")
        doc.add_paragraph("Smart Resume Tracker")
        doc.add_paragraph("- Built a Flask REST API with MySQL storing 500+ resume evaluations.")
        doc.add_paragraph("Education")
        doc.add_paragraph("B.Tech Computer Science, 2026")
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)
        return buf

    def _register(self, client, full_name, username, email, password="Password123", confirm=None):
        return client.post("/api/auth/register", json={
            "full_name": full_name,
            "username": username,
            "email": email,
            "password": password,
            "confirm_password": password if confirm is None else confirm,
        })

    def _login(self, client, identifier, password="Password123"):
        res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
        token = (res.get_json() or {}).get("csrf_token", "")
        return res, token

    def _headers(self, token, extra=None):
        h = {"X-CSRF-Token": token}
        if extra:
            h.update(extra)
        return h

    def test_public_pages_health_and_protected_redirects(self):
        # Public pages load 200
        for url in ("/frontend/home.html", "/frontend/Login.html", "/frontend/signup.html",
                    "/frontend/forgot.html", "/frontend/About.html", "/frontend/contact.html",
                    "/frontend/js/config.js", "/frontend/js/progress.js", "/frontend/css/job-preparation.css"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            r.close()

        # Root redirect + health check
        self.assertEqual(self.client.get("/", headers={"Accept": "text/html"}).status_code, 302)
        h = self.client.get("/api/health").get_json()
        self.assertTrue(h["unified"])
        self.assertTrue(h["modules"]["auth"])
        self.assertTrue(h["modules"]["job_preparation"])

        # Private HTML pages redirect unauthenticated visitors to Login
        for page in ("/frontend/Progress-Dashboard.html", "/frontend/Resume.html",
                     "/frontend/Aptitude.html", "/frontend/Coding.html",
                     "/frontend/Ai-interview.html", "/frontend/Job-Preparation.html"):
            resp = self.client.get(page)
            self.assertEqual(resp.status_code, 302, page)
            self.assertIn("/frontend/Login.html?next=", resp.headers["Location"])

        # Legacy redirects preserved
        self.assertEqual(self.client.get("/frontend/Interview.html").status_code, 302)
        self.assertEqual(self.client.get("/job-preparation").status_code, 302)
        self.assertEqual(self.client.get("/frontend/JobPreparation.html").status_code, 302)

    def test_full_auth_lifecycle_and_csrf_protection(self):
        # 1. Weak password & mismatch rejected
        self.assertEqual(self._register(self.client, "Bad User", "baduser", "bad@example.com", "short", "short").status_code, 400)
        self.assertEqual(self._register(self.client, "Bad User", "baduser", "bad@example.com", "Password123", "Other1234").status_code, 400)

        # 2. Successful registration (password stored hashed, never returned)
        r = self._register(self.client, "Alice Student", "alice_cg", "alice@example.com")
        self.assertEqual(r.status_code, 201)
        alice_id = r.get_json()["user"]["id"]
        self.assertNotIn("password_hash", r.get_json()["user"])
        with cg_db.get_conn() as conn:
            row = cg_db.execute(conn, "SELECT password_hash FROM users WHERE id = ?", (alice_id,), fetch="one")
            self.assertNotEqual(row["password_hash"], "Password123")
            self.assertIn(":", row["password_hash"])

        # 3. Duplicate username & email prevention (case-insensitive)
        self.assertEqual(self._register(self.client, "Alice 2", "ALICE_CG", "alice2@example.com").status_code, 409)
        self.assertEqual(self._register(self.client, "Alice 3", "alice_three", "ALICE@EXAMPLE.COM").status_code, 409)

        # 4. Wrong password rejected
        bad_login, _ = self._login(self.client, "alice_cg", "WrongPass99")
        self.assertEqual(bad_login.status_code, 401)

        # 5. Login with username works + persists session
        ok_u, csrf = self._login(self.client, "alice_cg")
        self.assertEqual(ok_u.status_code, 200)
        self.assertTrue(csrf)
        st = self.client.get("/api/auth/status").get_json()
        self.assertTrue(st["authenticated"])
        self.assertEqual(st["user"]["id"], alice_id)
        self.assertEqual(self.client.get("/api/auth/me").get_json()["user"]["username"], "alice_cg")

        # 6. CSRF check rejects mutating request without token
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 403)

        # 7. Logout clears session & revokes protected access
        self.assertEqual(self.client.post("/api/auth/logout", headers=self._headers(csrf)).status_code, 200)
        self.assertFalse(self.client.get("/api/auth/status").get_json()["authenticated"])
        self.assertEqual(self.client.get("/api/dashboard/summary").status_code, 401)

        # 8. Login with email works
        ok_e, _ = self._login(self.client, "ALICE@example.com")
        self.assertEqual(ok_e.status_code, 200)

    def test_all_modules_save_to_relational_tables_and_isolate_two_users(self):
        c1 = self.app.test_client()
        c2 = self.app.test_client()

        # Register & login two separate users
        u1 = self._register(c1, "Alice One", "alice_one", "alice1@example.com").get_json()["user"]
        u2 = self._register(c2, "Bob Two", "bob_two", "bob2@example.com").get_json()["user"]
        self.assertNotEqual(u1["id"], u2["id"])

        _, t1 = self._login(c1, "alice_one")
        _, t2 = self._login(c2, "bob_two")
        h1 = self._headers(t1)
        h2 = self._headers(t2)

        # Fresh user dashboard must be empty (zero dummy numbers)
        empty_dash = c2.get("/api/dashboard/summary").get_json()
        self.assertEqual(empty_dash["overall_progress"], 0.0)
        self.assertEqual(empty_dash["aptitude"]["attempts"], 0)
        self.assertEqual(empty_dash["coding"]["attempted"], 0)
        self.assertEqual(empty_dash["interviews"]["completed"], 0)
        self.assertFalse(empty_dash["resume"]["uploaded"])
        self.assertEqual(empty_dash["job_preparation"]["saved_jobs"], 0)

        # 1. Resume Analysis -> resume_analysis + history
        up = c1.post(
            "/api/upload-resume",
            data={"resume": (self._make_sample_docx("Alice One"), "alice_cv.docx")},
            content_type="multipart/form-data",
            headers=h1,
        )
        self.assertEqual(up.status_code, 200)
        saved_file = BACKEND / "uploads" / up.get_json()["saved_filename"]
        if saved_file.exists():
            saved_file.unlink()
        rh1 = c1.get("/api/resume/history").get_json()["history"]
        self.assertEqual(len(rh1), 1)
        self.assertEqual(rh1[0]["resume_filename"], "alice_cv.docx")
        self.assertEqual(c2.get("/api/resume/history").get_json()["history"], [])

        # 2. Aptitude Test -> aptitude_scores + history
        apt_start = c1.post("/api/aptitude/attempts", json={"category": "quant", "difficulty": "easy"}, headers=h1)
        self.assertEqual(apt_start.status_code, 201)
        aid = apt_start.get_json()["id"]
        qid = apt_start.get_json()["questions"][0]["id"]
        apt_sub = c1.post(f"/api/aptitude/attempts/{aid}/submit", json={"answers": {qid: 0}, "marked": []}, headers=h1)
        self.assertEqual(apt_sub.status_code, 200)
        self.assertEqual(len(c1.get("/api/aptitude/scores").get_json()["scores"]), 1)
        self.assertEqual(c2.get("/api/aptitude/scores").get_json()["scores"], [])
        self.assertEqual(c2.get(f"/api/aptitude/attempts/{aid}").status_code, 404)

        # 3. Coding Practice -> coding_scores + history
        c_probs = c1.get("/api/coding/problems").get_json()
        self.assertTrue(c_probs["ok"])
        first_pid = c_probs["data"]["problems"][0]["id"]
        c_sub = c1.post(
            "/api/coding/submit",
            json={"problem_id": first_pid, "language": "Python", "code": "print(0)"},
            headers=self._headers(t1, {"X-CG-Request": "1"}),
        )
        self.assertEqual(c_sub.status_code, 200)
        cs1 = c1.get("/api/coding/scores").get_json()["data"]
        self.assertEqual(len(cs1), 1)
        self.assertEqual(cs1[0]["problems_attempted"], 1)
        self.assertEqual(c2.get("/api/coding/scores").get_json()["data"], [])

        # 4. AI Interview -> interview_scores + history (spoofed user_id ignored)
        iv_st = c1.post("/api/interview/start", json={
            "role": "Python Developer", "level": "junior", "interview_type": "technical",
            "use_resume": True, "user_id": u2["id"], "resume_text": "INJECTED",
        }, headers=h1).get_json()
        sid = iv_st["session_id"]
        self.assertTrue(iv_st["resume_used"])
        self.assertEqual(
            c1.post(f"/api/interview/{sid}/answer", json={"answer": "STRONG Flask answer", "input_mode": "text", "question_index": 1}, headers=h1).status_code,
            200,
        )
        self.assertEqual(c1.post(f"/api/interview/{sid}/end", headers=h1).status_code, 200)
        iv_scores = c1.get("/api/interview/scores").get_json()["scores"]
        self.assertEqual(len(iv_scores), 1)
        self.assertGreater(iv_scores[0]["overall_score"], 0)
        self.assertEqual(c2.get("/api/interview/scores").get_json()["scores"], [])
        self.assertEqual(c2.get(f"/api/interview/{sid}/report").status_code, 404)

        # 5. Job Preparation -> job_applications + match history
        import job_service as js
        js.clear_cache()
        self.assertEqual(self.client.get("/api/jobprep/jobs").status_code, 401)
        self.assertEqual(len(c1.get("/api/jobprep/companies").get_json()), 10)
        rec = c1.post("/api/jobprep/recommend", json={
            "skills": ["Python", "SQL", "Excel", "Pandas"],
            "role": "Data Analyst", "location": "Pune", "experience": 0, "save_profile": True,
        }, headers=h1)
        self.assertEqual(rec.status_code, 200)
        top = rec.get_json()[0]
        self.assertEqual((top["title"], top["match"], top["missing"]), ("Data Analyst Intern", 80, ["power bi"]))

        sv = c1.post("/api/jobprep/saved", json={
            "id": top["id"], "title": top["title"], "company": top["company"],
            "location": top["location"], "type": top["type"], "mode": top["mode"],
            "status": "applied", "notes": "Submitted online", "sample": True,
        }, headers=h1)
        self.assertEqual(sv.status_code, 200)
        self.assertEqual(sv.get_json()["job"]["status"], "applied")
        self.assertEqual(len(c1.get("/api/jobprep/applications").get_json()["jobs"]), 1)
        self.assertEqual(c2.get("/api/jobprep/applications").get_json()["jobs"], [])
        self.assertEqual(c2.delete(f"/api/jobprep/saved/{top['id']}", headers=h2).status_code, 404)

        # 6. Dashboard reflects ALL 5 modules for Alice, and STILL 0 for Bob!
        d1 = c1.get("/api/dashboard/summary").get_json()
        self.assertEqual(d1["user"]["id"], u1["id"])
        self.assertTrue(d1["resume"]["uploaded"])
        self.assertEqual(d1["aptitude"]["attempts"], 1)
        self.assertEqual(d1["coding"]["attempted"], 1)
        self.assertEqual(d1["interviews"]["completed"], 1)
        self.assertEqual(d1["job_preparation"]["saved_jobs"], 1)
        self.assertEqual(d1["job_preparation"]["applied_jobs"], 1)
        self.assertEqual(d1["job_preparation"]["best_match_score"], 80)
        self.assertGreater(len(d1["recent_activity"]), 0)

        d2 = c2.get("/api/dashboard/summary").get_json()
        self.assertEqual(d2["user"]["id"], u2["id"])
        self.assertFalse(d2["resume"]["uploaded"])
        self.assertEqual(d2["aptitude"]["attempts"], 0)
        self.assertEqual(d2["coding"]["attempted"], 0)
        self.assertEqual(d2["interviews"]["completed"], 0)
        self.assertEqual(d2["job_preparation"]["saved_jobs"], 0)
        self.assertEqual(d2["recent_activity"], [])

        # Verify all 6 required tables contain real rows in DB
        with cg_db.get_conn() as conn:
            for tbl in ("users", "resume_analysis", "aptitude_scores", "coding_scores", "interview_scores", "job_applications"):
                cnt = cg_db.execute(conn, f"SELECT COUNT(*) AS n FROM {tbl}", fetch="one")["n"]
                self.assertGreaterEqual(cnt, 1, f"Expected rows in {tbl}")

    def test_jobprep_adzuna_normalization_dedup_and_401_message(self):
        import job_service as js
        orig_get = js.requests.get
        try:
            class _FakeResp:
                status_code = 200
                def raise_for_status(self): pass
                def json(self):
                    return {"results": [
                        {"id": 1, "title": "Python <b>Intern</b>", "description": "SQL, Flask, hybrid &amp; 0-1 years",
                         "company": {"display_name": "Infosys Ltd"}, "location": {"display_name": "Pune"},
                         "redirect_url": "https://example.com/1"},
                        {"id": 2, "title": "Python Intern", "description": "Duplicate repost",
                         "company": {"display_name": "Infosys Ltd"}, "location": {"display_name": "Pune"},
                         "redirect_url": "https://example.com/2"},
                        {"id": 3, "title": "Sr. Java Developer", "description": "Java, Spring Boot",
                         "company": {"display_name": "Infosys Ltd"}, "location": {"display_name": "Bengaluru"},
                         "redirect_url": "https://example.com/3"},
                    ]}
            os.environ["ADZUNA_APP_ID"] = "testid12"
            os.environ["ADZUNA_APP_KEY"] = "testkey1234567890"
            js.clear_cache()
            js.requests.get = lambda *a, **k: _FakeResp()
            live = js.get_jobs(refresh=True)
            self.assertTrue(live["live"])
            self.assertEqual(len(live["jobs"]), 2)
            self.assertEqual(live["jobs"][0]["experience"], "Fresher")
            self.assertEqual(live["jobs"][1]["experience"], "Experienced")
            self.assertNotIn("<b>", live["jobs"][0]["title"])
            self.assertIn("&", live["jobs"][0]["description"])

            class _Fake401:
                status_code = 401
            js.clear_cache()
            js.requests.get = lambda *a, **k: _Fake401()
            denied = js.get_jobs(refresh=True)
            self.assertFalse(denied["live"])
            self.assertIn("authentication failed", denied["message"].lower())
        finally:
            js.requests.get = orig_get
            js.clear_cache()


if __name__ == "__main__":
    unittest.main(verbosity=2)
