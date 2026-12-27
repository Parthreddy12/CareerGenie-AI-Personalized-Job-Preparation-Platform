# CareerGenie AI - Integrated API Documentation

All API endpoints are served by the **single unified Flask backend** (`backend/app.py`) at `http://127.0.0.1:5000` (same origin as the frontend served under `/frontend/*`).

Frontend JavaScript pages use the centralized helper [`frontend/js/config.js`](frontend/js/config.js) (`window.CG_CONFIG.apiUrl(path)`), which resolves to relative same-origin URLs when served by Flask—eliminating CORS issues and hardcoded port mismatches.

---

## 1. Health & System

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/` | Public | Redirects browser HTML requests to `/frontend/home.html`; returns JSON status for API probes. |
<<<<<<< HEAD
| `GET` | `/api/health` | Public | Unified health check reporting `resume`, `aptitude`, `coding`, `interview`, `job_preparation`, `adzuna_configured`, and `interview_storage`. |
=======
| `GET` | `/api/health` | Public | Unified health check reporting `resume`, `coding`, `interview`, `interview_storage`, and `gemini_configured`. |
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
| `GET` | `/api/check-config` | Public | Checks whether `GEMINI_API_KEY` is configured (never returns the key). |
| `POST` | `/api/application/shutdown` | Local only | Gracefully shuts down the unified Flask server (`127.0.0.1` / `::1` only). |

---

## 2. Authentication & Session

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/admin/login` | Public | Authenticates against `ADMIN_USER_ID` and `ADMIN_PASSWORD` in `.env` using constant-time comparison and creates an HttpOnly Flask session cookie. |
| `GET` | `/api/auth/status` | Public | Returns `{"authenticated": bool, "user_id": str\|null}` with `Cache-Control: no-store`. |
| `POST` | `/api/logout` | Public | Clears the server-side session cookie. |

Protected AI Interview HTML access:
- `GET /frontend/Ai-interview.html` checks server-side session authentication. Unauthenticated visitors are redirected (`302`) to `/frontend/Login.html?next=/frontend/Ai-interview.html`.
- `GET /frontend/Interview.html` redirects to `/frontend/Ai-interview.html`.

---

## 3. Resume Analysis & Context Persistence

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/upload-resume` | Optional | Multipart form upload (`resume` field: PDF/DOCX, max 5 MB). Extracts text, calculates estimated ATS score, generates corrections and job role matches. When logged in, automatically persists parsed resume context to `user_resumes` for AI Interview personalization. |
| `POST` | `/api/analyze-resume` | Optional | Alias of `/api/upload-resume`. |
| `GET` | `/api/resume/latest` | Required (`401`) | Returns the authenticated user's latest saved resume summary (filename, skills, project count, education, ATS score, rating, recommended roles). |

---

## 4. AI Interview Module (`/api/interview/*`)

All session endpoints require a verified Flask session cookie (`session["user_id"]`) or an optional HS256 Bearer JWT (`JWT_SECRET_KEY`). **Browser-supplied user IDs and resume payloads are ignored.** Users can only read or modify their own interview sessions (`404` for other users' IDs).

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/interview/health` | Public | Reports `ok`, `storage` (`sqlite`/`mysql`/`memory`), `gemini_configured`, `model`, `auth_required`, and question limits. |
| `GET` | `/api/interview/roles` | Public | Returns suggested roles, experience levels, and interview types (`adaptive`, `technical`, `hr`, `behavioral`). |
| `GET` | `/api/interview/status` | Public | Backward-compatible integrated-mode status metadata pointing to `/frontend/Ai-interview.html`. |
| `POST` | `/api/interview/launch` | Public | Backward-compatible navigation metadata returning `/frontend/Ai-interview.html` (or Login URL if unauthenticated). |
| `POST` | `/api/interview/start` | Required (`401`) | Starts a new interview session. Body: `{"role", "level", "interview_type", "use_resume", "candidate_name"}`. When `use_resume` is true, loads the user's saved resume securely server-side. Generates Q1 via Gemini. |
| `GET` | `/api/interview/active` | Required (`401`) | Returns the authenticated user's unfinished interview session (if any). |
| `GET` | `/api/interview/history` | Required (`401`) | Lists up to 30 recent interviews for the authenticated user. |
| `GET` | `/api/interview/<sid>/question` | Required (`401`) | Returns the current question and progress for session `<sid>`. |
| `GET` | `/api/interview/<sid>/state` | Required (`401`) | Returns current difficulty, progress, and live dimension scores. |
| `POST` | `/api/interview/<sid>/answer` | Required (`401`) | Submits an answer: `{"answer", "input_mode": "voice"\|"text", "question_index"}`. Evaluates with Gemini across 5 dimensions, updates difficulty adaptively, stores the turn, and returns either the next follow-up/new question or the final report. |
| `POST` | `/api/interview/<sid>/end` | Required (`401`) | Ends an active interview early and builds the final report from answers given so far. |
| `GET` | `/api/interview/<sid>/report` | Required (`401`) | Fetches the completed report JSON for session `<sid>`. |

### AI Error Handling
- The interview module **never returns fake or dummy questions/evaluations** in production.
- Missing API key, rejected key (401/403), invalid model (404), rate limit (429), or network errors return HTTP `503` with `{"error": "...", "retryable": true}` so the user sees the exact safe reason without exposing any secret keys.

---

## 5. Progress Dashboard Summary

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
<<<<<<< HEAD
| `GET` | `/api/dashboard/summary` | Required (`401`) | Aggregates live completed interview count, average interview score, coding solved count, aptitude attempts/average, latest saved resume ATS score, and Job Preparation saved/applied jobs & match stats for the authenticated user. |
=======
| `GET` | `/api/dashboard/summary` | Required (`401`) | Aggregates live completed interview count, average interview score, coding solved count, and latest saved resume ATS score for the authenticated user. |
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab

---

## 6. Coding Practice Module (`/api/coding/*`)

Preserved from the existing backend integration (SQLite `backend/coding.db`).

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/coding` | Configurable | Standalone coding practice route (also accessible via `/frontend/Coding.html`). |
| `GET` | `/api/coding/problems` | Configurable | Lists problems, toolchain availability, and solved status. |
| `POST` | `/api/coding/run` | Configurable | Runs code against custom or example input (requires `X-CG-Request: 1` header). |
| `POST` | `/api/coding/submit` | Configurable | Evaluates code against hidden tests and records submission (requires `X-CG-Request: 1`). |
| `POST` | `/api/coding/review` | Configurable | Requests optional Gemini code review (requires `X-CG-Request: 1`). |
| `GET` | `/api/coding/history` | Configurable | Returns recent submissions. |
<<<<<<< HEAD

---

## 7. Job Preparation Module (`/api/jobprep/*`)

Integrated into the main Flask server and reusing `backend/careergenie.db` (or MySQL when `INTERVIEW_STORAGE=mysql`) with tables `jobprep_profiles`, `jobprep_saved_jobs`, and `jobprep_match_history`.

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/job-preparation` | Public | Redirects (`302`) to `/frontend/Job-Preparation.html`. |
| `GET` | `/frontend/JobPreparation.html` | Public | Legacy filename redirect (`302`) to `/frontend/Job-Preparation.html`. |
| `GET` | `/api/jobprep/health` | Public | Reports `ok`, `storage`, `adzuna_configured`, `country`, `companies_count`, `cache`, and `auth_required`. |
| `GET` | `/api/jobprep/companies` | Public | Returns the 10 target IT employers and official career portal links. |
| `GET` | `/api/jobprep/jobs` | Public | Returns cached Adzuna India listings (optional `?refresh=1`, 30s cooldown) or clearly labeled sample listings when API keys are missing/unavailable. |
| `GET` | `/api/jobprep/profile` | Auth-aware | Returns saved Job Preparation preferences and the authenticated user's latest saved resume summary (`user_resumes`). |
| `PUT` | `/api/jobprep/profile` | Auth-aware | Saves Job Preparation preferences (skills, education, experience, preferred role, location). |
| `POST` | `/api/jobprep/recommend` | Auth-aware | Ranks jobs by skill match % and missing skills (accepts `skills` list or `use_resume: true`). Records match history; returns a JSON array. |
| `GET` | `/api/jobprep/saved` | Auth-aware | Lists saved/applied jobs for the authenticated user. |
| `POST` | `/api/jobprep/saved` | Auth-aware | Saves a job or updates its status (`saved` \| `applied`) and personal notes. |
| `DELETE` | `/api/jobprep/saved/<job_id>` | Auth-aware | Removes a saved job belonging to the authenticated user. |
| `GET` | `/api/jobprep/history` | Auth-aware | Lists up to 20 recent skill-match searches for the authenticated user. |
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
