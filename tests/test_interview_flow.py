"""Comprehensive tests for the unified CareerGenie AI app and integrated AI Interview module.

Gemini calls are mocked in unit/workflow tests with explicit marker words
(STRONG / OKAY / WEAK / GARBLE). Production code never uses fake responses.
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
        if self._orig_storage is None:
            os.environ.pop("INTERVIEW_STORAGE", None)
        else:
            os.environ["INTERVIEW_STORAGE"] = self._orig_storage
        if self._orig_dev is None:
            os.environ.pop("INTERVIEW_ALLOW_DEV_USER", None)
        else:
            os.environ["INTERVIEW_ALLOW_DEV_USER"] = self._orig_dev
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
        self.assertGreater(r["report"]["scores"]["overall"], 80)
        self.assertTrue(any(l["decision"]["mode"] == "follow_up_deeper" for l in log))

    def test_average_stops_at_ten(self):
        r, _ = self.run_interview(["OKAY answer here"])
        self.assertEqual(r["report"]["counts"]["total"], 10)
        self.assertEqual(r["report"]["end_reason"], "enough_assessed")
        self.assertEqual(r["report"]["counts"]["partial"], 10)

    def test_poor_warns_then_ends_early(self):
        r, log = self.run_interview(["WEAK idk"])
        self.assertEqual(r["report"]["end_reason"], "poor_fundamentals")
        self.assertLess(r["report"]["counts"]["total"], 8)
        self.assertTrue(any("step back" in (l.get("next") or {}).get("notice", "") for l in log))
        self.assertEqual(r["report"]["source"], "computed")

    def test_one_bad_answer_does_not_end(self):
        r, _ = self.run_interview(["WEAK x", "STRONG a", "STRONG b", "STRONG c", "STRONG d", "STRONG e", "STRONG f"])
        self.assertGreaterEqual(r["report"]["counts"]["total"], 10)

    def test_unclear_speech_asks_repeat_then_grades(self):
        r = self.c.post("/api/interview/start", json={"role": "Java Developer", "level": "beginner"}).get_json()
        sid, idx = r["session_id"], r["next"]["index"]
        for _ in range(2):
            u = self.c.post(f"/api/interview/{sid}/answer", json={"answer": "GARBLE", "question_index": idx}).get_json()
            self.assertEqual(u["status"], "unclear")
        g = self.c.post(f"/api/interview/{sid}/answer", json={"answer": "GARBLE", "question_index": idx}).get_json()
        self.assertEqual(g["status"], "ok")

    def test_hr_and_behavioral_modes_drive_question_type(self):
        hr_res = self.c.post("/api/interview/start", json={
            "role": "Software Developer", "level": "junior", "interview_type": "hr"
        }).get_json()
        self.assertEqual(hr_res["interview_type"], "hr")
        self.assertEqual(hr_res["next"]["type"], "hr")

        beh_res = self.c.post("/api/interview/start", json={
            "role": "Software Developer", "level": "junior", "interview_type": "behavioral"
        }).get_json()
        self.assertEqual(beh_res["interview_type"], "behavioral")
        self.assertEqual(beh_res["next"]["type"], "behavioral")

    def test_stale_question_index_rejected_and_history(self):
        r = self.c.post("/api/interview/start", json={"role": "Web Developer", "level": "senior"}).get_json()
        sid = r["session_id"]
        self.assertEqual(self.c.post(f"/api/interview/{sid}/answer", json={"answer": "STRONG", "question_index": 99}).status_code, 409)
        self.c.post(f"/api/interview/{sid}/answer", json={"answer": "STRONG one", "question_index": 1})
        e = self.c.post(f"/api/interview/{sid}/end").get_json()
        self.assertEqual(e["report"]["counts"]["total"], 1)
        self.assertEqual(len(self.c.get("/api/interview/history").get_json()["interviews"]), 1)
        self.assertEqual(self.c.get(f"/api/interview/{sid}/report").status_code, 200)

    def test_requires_login_when_dev_user_disabled(self):
        os.environ["INTERVIEW_ALLOW_DEV_USER"] = "0"
        self.assertEqual(self.c.post("/api/interview/start", json={"role": "Python Developer"}).status_code, 401)
        self.assertEqual(self.c.get("/api/interview/history").status_code, 401)
        self.assertEqual(self.c.get("/api/interview/active").status_code, 401)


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
        store1.save_resume("alice", {
            "original_filename": "alice.docx",
            "candidate_name": "Alice Smith",
            "skills": ["python", "flask", "sql"],
            "projects": ["CareerGenie API"],
            "ats_score": 82,
            "rating": "Very Good",
            "recommended_roles": ["Python Developer"],
        })
        start = mgr1.start("alice", "Python Developer", "junior", "Alice", "technical", store1.get_resume("alice"))
        sid = start["session_id"]
        self.assertTrue(start["resume_used"])
        mgr1.submit_answer(sid, "alice", "STRONG answer about Flask", "text", 1)
        mgr1.end(sid, "alice")

        # Simulate full server restart with fresh SQLiteStore instance
        store2 = SQLiteStore(self.db_path)
        mgr2 = InterviewManager(store2)
        history = store2.list_sessions("alice")
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["status"], "completed")
        self.assertEqual(history[0]["interview_type"], "technical")
        rep = mgr2.report(sid, "alice")
        self.assertEqual(rep["report"]["counts"]["total"], 1)
        self.assertTrue(rep["report"]["resume_used"])
        self.assertEqual(store2.get_resume("alice")["ats_score"], 82)
        # User isolation check
        self.assertEqual(store2.list_sessions("bob"), [])


class UnifiedAppIntegrationTests(unittest.TestCase):
    def setUp(self):
        captured_prompts.clear()
        self._orig_gen = gemini_client.generate_json
        gemini_client.generate_json = fake_gemini
        self.tmp = tempfile.TemporaryDirectory()
        self._env_backup = {k: os.environ.get(k) for k in ("INTERVIEW_STORAGE", "INTERVIEW_SQLITE_PATH", "INTERVIEW_ALLOW_DEV_USER", "ADMIN_USER_ID", "ADMIN_PASSWORD", "APTITUDE_SQLITE_PATH", "APTITUDE_AUTH_MODE")}
        os.environ["INTERVIEW_STORAGE"] = "sqlite"
        os.environ["INTERVIEW_SQLITE_PATH"] = str(Path(self.tmp.name) / "cg_int.db")
        os.environ["APTITUDE_SQLITE_PATH"] = str(Path(self.tmp.name) / "apt_int.db")
        os.environ["APTITUDE_AUTH_MODE"] = "dev"
        os.environ["INTERVIEW_ALLOW_DEV_USER"] = "0"
        os.environ["ADMIN_USER_ID"] = "admin_test"
        os.environ["ADMIN_PASSWORD"] = "secret_pw"
        routes._mgr.clear()

        import app as main_app
        import sqlite3
        from aptitude import SCHEMA as APTITUDE_SCHEMA
<<<<<<< HEAD
        from jobprep_routes import SCHEMA_STATEMENTS as JOBPREP_SCHEMA
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
        conn = sqlite3.connect(os.environ["APTITUDE_SQLITE_PATH"])
        conn.execute(APTITUDE_SCHEMA)
        conn.commit()
        conn.close()
<<<<<<< HEAD
        jp_conn = sqlite3.connect(os.environ["INTERVIEW_SQLITE_PATH"])
        for stmt in JOBPREP_SCHEMA:
            jp_conn.execute(stmt)
        jp_conn.commit()
        jp_conn.close()
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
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

    def _make_sample_docx(self):
        doc = docx.Document()
        doc.add_paragraph("Aarav Patel")
        doc.add_paragraph("aarav@example.com | +91 9876543210 | github.com/aarav")
        doc.add_paragraph("Summary")
        doc.add_paragraph("Final year computer science student building Python Flask web APIs and SQL analytics apps.")
        doc.add_paragraph("Technical Skills")
        doc.add_paragraph("Python, Flask, SQL, MySQL, Pandas, HTML, CSS, JavaScript, Git, Docker, REST API")
        doc.add_paragraph("Projects")
        doc.add_paragraph("Smart Resume Tracker")
        doc.add_paragraph("- Built a Flask REST API with SQLite storing 500+ resume evaluations and reduced latency by 30%.")
        doc.add_paragraph("Education")
        doc.add_paragraph("B.Tech Computer Science, 2026")
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)
        return buf

    def _login(self, uid="admin_test", pw="secret_pw"):
        return self.client.post("/api/admin/login", json={"user_id": uid, "password": pw})

    def test_root_and_health_endpoints(self):
        r_html = self.client.get("/", headers={"Accept": "text/html"})
        self.assertEqual(r_html.status_code, 302)
        self.assertIn("/frontend/home.html", r_html.headers["Location"])

        r_json = self.client.get("/", headers={"Accept": "application/json"})
        self.assertEqual(r_json.status_code, 200)
        self.assertTrue(r_json.get_json()["unified"])

        h = self.client.get("/api/health").get_json()
        self.assertEqual(h["status"], "success")
        self.assertTrue(h["unified"])
        self.assertTrue(h["modules"]["resume"])
        self.assertTrue(h["modules"]["aptitude"])
        self.assertTrue(h["modules"]["coding"])
        self.assertTrue(h["modules"]["interview"])
<<<<<<< HEAD
        self.assertTrue(h["modules"]["job_preparation"])
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
        self.assertEqual(h["modules"]["interview_storage"], "sqlite")

        ih = self.client.get("/api/interview/health").get_json()
        self.assertTrue(ih["ok"])
        self.assertTrue(ih["auth_required"])

        roles = self.client.get("/api/interview/roles").get_json()
        self.assertIn("Python Developer", roles["roles"])
        self.assertEqual({t["id"] for t in roles["interview_types"]}, {"adaptive", "technical", "hr", "behavioral"})

    def test_static_pages_and_assets_load(self):
        pages = [
            "/frontend/home.html", "/frontend/Login.html", "/frontend/Resume.html",
<<<<<<< HEAD
            "/frontend/Aptitude.html", "/frontend/Coding.html", "/frontend/Job-Preparation.html",
            "/frontend/Progress-Dashboard.html",
            "/frontend/About.html", "/frontend/contact.html",
            "/frontend/css/interview.css", "/frontend/css/aptitude.css", "/frontend/css/job-preparation.css",
            "/frontend/js/config.js",
            "/frontend/js/speech.js", "/frontend/js/interview.js", "/frontend/js/aptitude.js",
            "/frontend/js/job-preparation.js",
=======
            "/frontend/Aptitude.html", "/frontend/Coding.html", "/frontend/Progress-Dashboard.html",
            "/frontend/About.html", "/frontend/contact.html",
            "/frontend/css/interview.css", "/frontend/css/aptitude.css", "/frontend/js/config.js",
            "/frontend/js/speech.js", "/frontend/js/interview.js", "/frontend/js/aptitude.js",
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
            "/frontend/js/home.js", "/frontend/js/progress.js",
        ]
        for url in pages:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Failed to load {url}")

        redir = self.client.get("/frontend/Interview.html")
        self.assertEqual(redir.status_code, 302)
        self.assertIn("/frontend/Ai-interview.html", redir.headers["Location"])

<<<<<<< HEAD
        jp_redir = self.client.get("/job-preparation")
        self.assertEqual(jp_redir.status_code, 302)
        self.assertIn("/frontend/Job-Preparation.html", jp_redir.headers["Location"])

        jp_legacy = self.client.get("/frontend/JobPreparation.html")
        self.assertEqual(jp_legacy.status_code, 302)
        self.assertIn("/frontend/Job-Preparation.html", jp_legacy.headers["Location"])

=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
    def test_auth_protection_and_full_resume_to_interview_flow(self):
        # Unauthenticated redirects and 401s
        unauth_page = self.client.get("/frontend/Ai-interview.html")
        self.assertEqual(unauth_page.status_code, 302)
        self.assertIn("/frontend/Login.html?next=/frontend/Ai-interview.html", unauth_page.headers["Location"])
        self.assertEqual(self.client.get("/api/interview/history").status_code, 401)
        self.assertEqual(self.client.get("/api/resume/latest").status_code, 401)
        self.assertEqual(self.client.get("/api/dashboard/summary").status_code, 401)

        # Wrong password rejected
        self.assertEqual(self._login(pw="wrong").status_code, 401)

        # Login succeeds
        ok_login = self._login()
        self.assertEqual(ok_login.status_code, 200)
        status = self.client.get("/api/auth/status").get_json()
        self.assertTrue(status["authenticated"])
        self.assertEqual(status["user_id"], "admin_test")

        # Protected interview page now loads with no-store
        page = self.client.get("/frontend/Ai-interview.html")
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.headers.get("Cache-Control"), "no-store")
        self.assertIn(b"js/interview.js", page.data)

        # Upload resume while logged in -> persists to user profile
        up = self.client.post(
            "/api/upload-resume",
            data={"resume": (self._make_sample_docx(), "aarav_resume.docx")},
            content_type="multipart/form-data",
        )
        self.assertEqual(up.status_code, 200)
        up_json = up.get_json()
        self.assertEqual(up_json["status"], "success")
        self.assertTrue(up_json["saved_to_profile"])
        # Clean up uploaded temp docx file from backend/uploads
        saved_file = BACKEND / "uploads" / up_json["saved_filename"]
        if saved_file.exists():
            saved_file.unlink()

        latest = self.client.get("/api/resume/latest").get_json()
        self.assertIsNotNone(latest["resume"])
        self.assertIn("flask", latest["resume"]["skills"])

        # Start interview with resume context; spoofed user_id & resume_text must be ignored
        st = self.client.post("/api/interview/start", json={
            "role": "Python Developer",
            "level": "junior",
            "interview_type": "technical",
            "use_resume": True,
            "user_id": "spoofed-user",
            "resume_text": "INJECTED_FAKE_RESUME",
        })
        self.assertEqual(st.status_code, 200)
        st_json = st.get_json()
        sid = st_json["session_id"]
        self.assertTrue(st_json["resume_used"])

        # Verify real resume skills entered prompt, spoofed text did NOT
        q_prompts = [p for s, p in captured_prompts if s == prompts.INTERVIEWER_SYSTEM]
        self.assertTrue(any("Smart Resume Tracker" in p for p in q_prompts))
        self.assertFalse(any("INJECTED_FAKE_RESUME" in p for p in q_prompts))

        # Submit an answer & end interview
        ans = self.client.post(f"/api/interview/{sid}/answer", json={
            "answer": "STRONG explanation using Flask blueprints and SQLite.",
            "input_mode": "text",
            "question_index": 1,
        })
        self.assertEqual(ans.status_code, 200)
        self.assertEqual(ans.get_json()["status"], "ok")

        ended = self.client.post(f"/api/interview/{sid}/end")
        self.assertEqual(ended.status_code, 200)
        self.assertIsNotNone(ended.get_json()["report"])

        # Dashboard summary reflects real interview & resume data
        dash = self.client.get("/api/dashboard/summary").get_json()
        self.assertEqual(dash["interviews"]["completed"], 1)
        self.assertTrue(dash["resume"]["uploaded"])
        self.assertIsNotNone(dash["resume"]["ats_score"])

        # Verify Coding module still responds
        coding = self.client.get("/api/coding/problems")
        self.assertEqual(coding.status_code, 200)
        self.assertTrue(coding.get_json()["ok"])

        # Verify Aptitude module works for logged-in user and updates dashboard
        apt_dash = self.client.get("/api/aptitude/dashboard")
        self.assertEqual(apt_dash.status_code, 200)
        self.assertIn("quant", apt_dash.get_json()["categories"])

        apt_start = self.client.post("/api/aptitude/attempts", json={"category": "quant", "difficulty": "easy"})
        self.assertEqual(apt_start.status_code, 201)
        apt_data = apt_start.get_json()
        aid = apt_data["id"]
        self.assertEqual(len(apt_data["questions"]), 5)
        first_qid = apt_data["questions"][0]["id"]

        apt_save = self.client.put(f"/api/aptitude/attempts/{aid}", json={"answers": {first_qid: 0}, "marked": [first_qid]})
        self.assertEqual(apt_save.status_code, 200)
        self.assertTrue(apt_save.get_json()["saved"])

        apt_submit = self.client.post(f"/api/aptitude/attempts/{aid}/submit", json={"answers": {first_qid: 0}, "marked": []})
        self.assertEqual(apt_submit.status_code, 200)
        self.assertEqual(apt_submit.get_json()["result"]["total"], 5)

        dash_after_apt = self.client.get("/api/dashboard/summary").get_json()
        self.assertEqual(dash_after_apt["aptitude"]["attempts"], 1)

        # User isolation: a different logged-in user cannot access admin_test's report
        with self.client.session_transaction() as sess:
            sess["user_id"] = "other_user"
        self.assertEqual(self.client.get(f"/api/interview/{sid}/report").status_code, 404)
        self.assertEqual(self.client.get("/api/interview/history").get_json()["interviews"], [])
        self.assertEqual(self.client.get(f"/api/aptitude/attempts/{aid}").status_code, 404)
        self.assertEqual(self.client.get("/api/aptitude/dashboard").get_json()["attempts"], 0)

        # Logout revokes access
        self.assertEqual(self.client.post("/api/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/interview/history").status_code, 401)

    def test_ai_interview_works_directly_without_login_by_default(self):
        prev = os.environ.pop("INTERVIEW_ALLOW_DEV_USER", None)
        try:
            page = self.client.get("/frontend/Ai-interview.html")
            self.assertEqual(page.status_code, 200)
            self.assertEqual(self.client.get("/api/interview/history").status_code, 200)
            self.assertEqual(self.client.get("/api/interview/active").status_code, 200)
            ih = self.client.get("/api/interview/health").get_json()
            self.assertFalse(ih["auth_required"])
            launch = self.client.post("/api/interview/launch").get_json()
            self.assertEqual(launch["url"], "/frontend/Ai-interview.html")
            self.assertTrue(launch["authenticated"])
        finally:
            if prev is not None:
                os.environ["INTERVIEW_ALLOW_DEV_USER"] = prev

    def test_aptitude_works_without_login_in_dev_mode_and_blocks_in_session_mode(self):
        # Dev mode (default): works directly when opened from homepage Services dropdown
        r = self.client.get("/api/aptitude/dashboard")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["counts"]["mixed"], 10)

        # Session mode: requires authentication
        os.environ["APTITUDE_AUTH_MODE"] = "session"
        r2 = self.client.get("/api/aptitude/dashboard")
        self.assertEqual(r2.status_code, 401)
        os.environ["APTITUDE_AUTH_MODE"] = "dev"

    def test_missing_gemini_key_returns_explicit_503_not_dummy_data(self):
        gemini_client.generate_json = self._orig_gen
        old_key = os.environ.pop("GEMINI_API_KEY", None)
        try:
            self._login()
            resp = self.client.post("/api/interview/start", json={
                "role": "Python Developer", "level": "junior"
            })
            self.assertEqual(resp.status_code, 503)
            self.assertIn("GEMINI_API_KEY", resp.get_json()["error"])
        finally:
            if old_key is not None:
                os.environ["GEMINI_API_KEY"] = old_key

<<<<<<< HEAD
    def test_jobprep_full_workflow_auth_and_persistence(self):
        import job_service as js

        # Public catalog endpoints remain reachable without login
        old_id = os.environ.pop("ADZUNA_APP_ID", None)
        old_key = os.environ.pop("ADZUNA_APP_KEY", None)
        old_mode = os.environ.get("JOBPREP_AUTH_MODE")
        js.clear_cache()
        try:
            comps = self.client.get("/api/jobprep/companies")
            self.assertEqual(comps.status_code, 200)
            self.assertEqual(len(comps.get_json()), 10)
            self.assertNotIn("aliases", comps.get_json()[0])

            feed = self.client.get("/api/jobprep/jobs").get_json()
            self.assertFalse(feed["live"])
            self.assertTrue(feed["jobs"][0]["sample"])

            # Protected endpoints return 401 when INTERVIEW_ALLOW_DEV_USER=0
            self.assertEqual(self.client.get("/api/jobprep/profile").status_code, 401)
            self.assertEqual(self.client.get("/api/jobprep/saved").status_code, 401)
            self.assertEqual(self.client.get("/api/jobprep/history").status_code, 401)
            self.assertEqual(self.client.post("/api/jobprep/recommend", json={"skills": ["Python"]}).status_code, 401)

            # Login succeeds -> personalized Job Preparation features work end-to-end
            self._login()
            self.assertEqual(self.client.post("/api/jobprep/recommend", json={}).status_code, 400)
            self.assertEqual(self.client.post("/api/jobprep/recommend", json={"skills": ["Python"], "experience": -2}).status_code, 400)

            rec = self.client.post("/api/jobprep/recommend", json={
                "skills": ["Python", "SQL", "Excel", "Pandas"],
                "role": "Data Analyst",
                "location": "Pune",
                "experience": 0,
                "save_profile": True,
            })
            self.assertEqual(rec.status_code, 200)
            matches = rec.get_json()
            self.assertEqual(matches[0]["title"], "Data Analyst Intern")
            self.assertEqual(matches[0]["match"], 80)
            self.assertEqual(matches[0]["missing"], ["power bi"])

            # Saved profile & match history persist in DB
            prof = self.client.get("/api/jobprep/profile").get_json()
            self.assertEqual(prof["profile"]["role"], "Data Analyst")
            hist = self.client.get("/api/jobprep/history").get_json()["history"]
            self.assertEqual(len(hist), 1)
            self.assertEqual(hist[0]["top_match_score"], 80)

            # Save -> mark applied -> list -> update dashboard -> isolate other user -> delete
            save_res = self.client.post("/api/jobprep/saved", json={
                "id": matches[0]["id"],
                "title": matches[0]["title"],
                "company": matches[0]["company"],
                "location": matches[0]["location"],
                "type": matches[0]["type"],
                "mode": matches[0]["mode"],
                "experience": matches[0]["experience"],
                "skills": matches[0]["skills"],
                "sample": True,
                "status": "saved",
                "notes": "Revise SQL joins",
            })
            self.assertEqual(save_res.status_code, 200)
            self.assertEqual(save_res.get_json()["job"]["status"], "saved")

            app_res = self.client.post("/api/jobprep/saved", json={
                "id": matches[0]["id"],
                "title": matches[0]["title"],
                "company": matches[0]["company"],
                "location": matches[0]["location"],
                "status": "applied",
                "notes": "Applied on portal",
            })
            self.assertEqual(app_res.status_code, 200)
            self.assertEqual(app_res.get_json()["job"]["status"], "applied")

            dash = self.client.get("/api/dashboard/summary").get_json()
            self.assertEqual(dash["job_preparation"]["saved_jobs"], 1)
            self.assertEqual(dash["job_preparation"]["applied_jobs"], 1)
            self.assertEqual(dash["job_preparation"]["best_match_score"], 80)

            # Upload resume -> use_resume=True pulls skills server-side
            up = self.client.post(
                "/api/upload-resume",
                data={"resume": (self._make_sample_docx(), "jp_resume.docx")},
                content_type="multipart/form-data",
            )
            self.assertEqual(up.status_code, 200)
            saved_file = BACKEND / "uploads" / up.get_json()["saved_filename"]
            if saved_file.exists():
                saved_file.unlink()

            resume_match = self.client.post("/api/jobprep/recommend", json={"use_resume": True})
            self.assertEqual(resume_match.status_code, 200)
            self.assertGreaterEqual(len(resume_match.get_json()), 1)

            # User isolation check
            with self.client.session_transaction() as sess:
                sess["user_id"] = "other_user"
            self.assertEqual(self.client.get("/api/jobprep/saved").get_json()["jobs"], [])
            self.assertEqual(self.client.get("/api/jobprep/history").get_json()["history"], [])
            self.assertEqual(self.client.delete(f"/api/jobprep/saved/{matches[0]['id']}").status_code, 404)

            # Switch back and delete cleanly
            with self.client.session_transaction() as sess:
                sess["user_id"] = "admin_test"
            self.assertEqual(self.client.delete(f"/api/jobprep/saved/{matches[0]['id']}").status_code, 200)

            # JOBPREP_AUTH_MODE=session blocks even if INTERVIEW_ALLOW_DEV_USER=1
            os.environ["INTERVIEW_ALLOW_DEV_USER"] = "1"
            os.environ["JOBPREP_AUTH_MODE"] = "session"
            self.client.post("/api/logout")
            self.assertEqual(self.client.get("/api/jobprep/saved").status_code, 401)

            # Mocked live Adzuna path (and 401 message)
            orig_get = js.requests.get
            try:
                class _FakeResp:
                    status_code = 200
                    def raise_for_status(self): pass
                    def json(self):
                        return {"results": [
                            {
                                "id": 99,
                                "title": "Python <b>Intern</b>",
                                "description": "SQL, Flask, hybrid &amp; 0-1 years",
                                "company": {"display_name": "Infosys Ltd"},
                                "location": {"display_name": "Pune"},
                                "redirect_url": "https://example.com/job/99",
                            },
                            {
                                "id": 100,
                                "title": "Python Intern",
                                "description": "Duplicate repost",
                                "company": {"display_name": "Infosys Ltd"},
                                "location": {"display_name": "Pune"},
                                "redirect_url": "https://example.com/job/100",
                            },
                            {
                                "id": 101,
                                "title": "Sr. Java Developer",
                                "description": "Java, Spring Boot",
                                "company": {"display_name": "Infosys Ltd"},
                                "location": {"display_name": "Bengaluru"},
                                "redirect_url": "https://example.com/job/101",
                            },
                        ]}
                os.environ["ADZUNA_APP_ID"] = "testid12"
                os.environ["ADZUNA_APP_KEY"] = "testkey1234567890"
                js.clear_cache()
                js.requests.get = lambda *a, **k: _FakeResp()
                live = js.get_jobs(refresh=True)
                self.assertTrue(live["live"])
                self.assertEqual(len(live["jobs"]), 2)
                j = live["jobs"][0]
                self.assertEqual((j["company"], j["type"], j["mode"], j["experience"]), ("Infosys", "Internship", "Hybrid", "Fresher"))
                self.assertNotIn("<b>", j["title"])
                self.assertIn("&", j["description"])
                self.assertEqual(live["jobs"][1]["experience"], "Experienced")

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
        finally:
            if old_id is None:
                os.environ.pop("ADZUNA_APP_ID", None)
            else:
                os.environ["ADZUNA_APP_ID"] = old_id
            if old_key is None:
                os.environ.pop("ADZUNA_APP_KEY", None)
            else:
                os.environ["ADZUNA_APP_KEY"] = old_key
            if old_mode is None:
                os.environ.pop("JOBPREP_AUTH_MODE", None)
            else:
                os.environ["JOBPREP_AUTH_MODE"] = old_mode
            os.environ["INTERVIEW_ALLOW_DEV_USER"] = "0"

=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab

if __name__ == "__main__":
    unittest.main(verbosity=2)
