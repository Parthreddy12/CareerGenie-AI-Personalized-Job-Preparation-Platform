# CareerGenie AI - Unified API Reference

All API endpoints are served by the **single unified Flask backend** (`backend/app.py`) using one common authenticated `users.id` stored in an HttpOnly Flask session cookie (`SameSite=Lax`) with CSRF protection (`X-CSRF-Token` header on all state-changing requests except login/register).

---

## 1. Authentication & Session (`/api/auth/*`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/auth/register` | Public | Creates a new user in `users` (validates Full Name, unique Username, unique Email, password >=8 chars with letter+number, matching Confirm Password). Hashes password with Werkzeug. |
| `POST` | `/api/auth/login` (alias `/api/admin/login`) | Public | Authenticates with **username or email** + password. Clears old session, sets `session["user_id"] = users.id` and `cg_csrf` cookie. |
| `POST` | `/api/auth/logout` (alias `/api/logout`) | CSRF | Clears session and removes `cg_csrf` cookie. |
| `GET` | `/api/auth/status` | Public | Returns `{authenticated, user_id, username, full_name, user, csrf_token}`. |
| `GET` | `/api/auth/csrf` | Public | Ensures and returns `{csrf_token}` and sets `cg_csrf` cookie. |
| `GET` | `/api/auth/me` | Required (`401`) | Returns current user profile (`id`, `full_name`, `username`, `email`, `created_at`, `updated_at`). |

Protected HTML pages redirect (`302`) unauthenticated visitors to `/frontend/Login.html?next=<page>`:
- `/frontend/Progress-Dashboard.html`
- `/frontend/Resume.html`
- `/frontend/Aptitude.html`
- `/frontend/Coding.html` (and `/coding`)
- `/frontend/Ai-interview.html`
- `/frontend/Job-Preparation.html`

---

## 2. Health & Dashboard

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/health` | Public | Reports `unified`, `database`, `gemini_configured`, and loaded modules. |
| `GET` | `/api/dashboard/summary` | Required (`401`) | Returns **real database records** for the authenticated user across `users`, `resume_analysis`, `aptitude_scores`, `coding_scores`, `interview_scores`, `job_applications`, `jobprep_match_history`, and merged `recent_activity`. Zero dummy data. |
| `POST` | `/api/application/shutdown` | Local + CSRF | Stops the unified server locally (`127.0.0.1` / `::1`). |

---

## 3. Resume Analysis (`/api/upload-resume`, `/api/resume/*`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/upload-resume` (alias `/api/analyze-resume`) | Required (`401`) + CSRF | Uploads PDF/DOC/DOCX (max 5 MB), scores ATS, saves context to `user_resumes`, and inserts a history record into `resume_analysis`. |
| `GET` | `/api/resume/latest` | Required (`401`) | Returns latest saved resume summary. |
| `GET` | `/api/resume/history` | Required (`401`) | Lists previous `resume_analysis` records for the user. |
| `POST` | `/api/resume/report-pdf` | Required (`401`) + CSRF | Streams downloadable PDF analysis report. |

---

## 4. Aptitude Test (`/api/aptitude/*`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/aptitude/dashboard` | Required (`401`) | Returns categories, difficulties, attempt summary, and active test ID. |
| `POST` | `/api/aptitude/attempts` | Required (`401`) + CSRF | Starts a timed aptitude attempt. |
| `GET` | `/api/aptitude/attempts/<id>` | Required (`401`) | Resumes an active attempt or returns graded review. |
| `PUT` | `/api/aptitude/attempts/<id>` | Required (`401`) + CSRF | Autosaves answers and marked questions. |
| `POST` | `/api/aptitude/attempts/<id>/submit` | Required (`401`) + CSRF | Grades test server-side and saves a new row in `aptitude_scores`. |
| `GET` | `/api/aptitude/scores` | Required (`401`) | Lists `aptitude_scores` history for the user. |

---

## 5. Coding Practice (`/api/coding/*`)

Requires `X-CSRF-Token` AND `X-CG-Request: 1` on `POST` endpoints.

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/coding/problems` | Required (`401`) | Lists coding challenges, toolchain status, and solved flags. |
| `POST` | `/api/coding/run` | Required (`401`) + CSRF | Runs code against custom/example input. |
| `POST` | `/api/coding/submit` | Required (`401`) + CSRF | Grades hidden tests, stores submission in `cc_submissions`, and appends a row in `coding_scores`. |
| `POST` | `/api/coding/review` | Required (`401`) + CSRF | Optional Gemini AI code review. |
| `GET` | `/api/coding/history` | Required (`401`) | Recent code submissions. |
| `GET` | `/api/coding/scores` | Required (`401`) | Lists `coding_scores` history for the user. |

---

## 6. AI Interview (`/api/interview/*`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/interview/health` | Public | Reports storage mode, Gemini status, and auth mode. |
| `GET` | `/api/interview/roles` | Public | Suggested roles, experience levels, and interview types. |
| `POST` | `/api/interview/start` | Required (`401`) + CSRF | Starts adaptive interview using user's server-side saved resume if selected. |
| `GET` | `/api/interview/active` | Required (`401`) | Returns unfinished session for current user. |
| `GET` | `/api/interview/history` | Required (`401`) | Lists recent interview sessions. |
| `POST` | `/api/interview/<sid>/answer` | Required (`401`) + CSRF | Evaluates answer; saves completed interview summary to `interview_scores`. |
| `POST` | `/api/interview/<sid>/end` | Required (`401`) + CSRF | Ends interview early; saves summary to `interview_scores` if >=1 answer given. |
| `GET` | `/api/interview/<sid>/report` | Required (`401`) | Fetches completed report. |
| `GET` | `/api/interview/scores` | Required (`401`) | Lists `interview_scores` history for the user. |

---

## 7. Job Preparation (`/api/jobprep/*`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/jobprep/health` | Public | Diagnostics (no secrets). |
| `GET` | `/api/jobprep/companies` | Required (`401`) | Target 10 IT employers and official career portal links. |
| `GET` | `/api/jobprep/jobs` | Required (`401`) | Cached Adzuna India listings (optional `?refresh=1`) or labeled sample fallback. |
| `GET` | `/api/jobprep/profile` | Required (`401`) | Saved preferences + latest saved resume summary. |
| `PUT` | `/api/jobprep/profile` | Required (`401`) + CSRF | Saves skills/role preferences to `jobprep_profiles`. |
| `POST` | `/api/jobprep/recommend` | Required (`401`) + CSRF | Skill matching (`skills` list or `use_resume: true`); records `jobprep_match_history`. |
| `GET` | `/api/jobprep/saved` (alias `/api/jobprep/applications`) | Required (`401`) | Lists `job_applications` for current user. |
| `POST` | `/api/jobprep/saved` (alias `/api/jobprep/applications`) | Required (`401`) + CSRF | Saves/updates job application status (`saved` \| `applied`) and notes in `job_applications`. |
| `DELETE` | `/api/jobprep/saved/<job_id>` (alias `/api/jobprep/applications/<job_id>`) | Required (`401`) + CSRF | Removes user's saved job from `job_applications`. |
| `GET` | `/api/jobprep/history` | Required (`401`) | Lists recent skill-match searches. |
