# CareerGenie AI

> **Prepare Smarter. Practice Better. Get Career Ready.**

CareerGenie AI is a **single-server, unified AI-powered job preparation platform** combining User Authentication, Resume Analysis, Aptitude Testing, Coding Practice, Adaptive AI Mock Interviews, Job Preparation, and a fully dynamic Progress Dashboard — all connected through one Flask backend (`backend/app.py`) and one relational MySQL database (`CareerGenie`).

---

## Key Features & Architecture

- **One Backend & Frontend Server**: `backend/app.py` (Python Flask) at `http://127.0.0.1:5000`
- **One Common User ID (`users.id`)**: Every module uses the same authenticated session user with Werkzeug password hashing, HttpOnly + SameSite=Lax cookies, and `X-CSRF-Token` protection on state-changing API calls.
- **Primary Database — MySQL (`CareerGenie`)**: Defined in [`sql/schema.sql`](sql/schema.sql) with 6 core relational tables (`users`, `resume_analysis`, `aptitude_scores`, `coding_scores`, `interview_scores`, `job_applications`) plus supporting module tables (`user_resumes`, `interview_sessions`, `interview_answers`, `aptitude_attempts`, `cc_submissions`, `jobprep_profiles`, `jobprep_match_history`).
- **SQLite Fallback for Testing**: Set `INTERVIEW_STORAGE=sqlite` in `.env` for zero-setup local testing (`backend/careergenie.db`).

---

## Quick Start (Windows)

### 1. Install Python dependencies
```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### 2. Configure `.env`
Copy `.env.example` to `.env` in the project root and set:
- `GEMINI_API_KEY` — Gemini API key for AI Interview & optional Resume/Coding AI features
- `FLASK_SECRET_KEY` — long random string for session signing
- `INTERVIEW_STORAGE=mysql`, `DB_HOST=localhost`, `DB_PORT=3306`, `DB_USER=root`, `DB_PASSWORD=<your_mysql_password>`, `DB_NAME=CareerGenie`
- (Optional) `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` for live Adzuna India job listings

*(Optional: run [`sql/schema.sql`](sql/schema.sql) in MySQL Workbench; otherwise `backend/app.py` creates missing database & tables automatically when `AUTO_CREATE_DB=1`.)*

### 3. Start CareerGenie AI
```bat
start_careergenie.bat
```
Open **http://127.0.0.1:5000/frontend/home.html**, sign up for an account, log in, and use every module seamlessly.

---

## Modules

| Module | Route | Auth | Data Table(s) |
|--------|-------|------|---------------|
| Home | `/frontend/home.html` | Public | — |
| Sign Up / Login | `/frontend/signup.html`, `/frontend/Login.html` | Public | `users` |
| Resume Analysis | `/frontend/Resume.html` | Required | `resume_analysis`, `user_resumes` |
| Aptitude Test | `/frontend/Aptitude.html` | Required | `aptitude_scores`, `aptitude_attempts` |
| Coding Practice | `/frontend/Coding.html` | Required | `coding_scores`, `cc_submissions` |
| AI Interview | `/frontend/Ai-interview.html` | Required | `interview_scores`, `interview_sessions`, `interview_answers` |
| Job Preparation | `/frontend/Job-Preparation.html` | Required | `job_applications`, `jobprep_profiles`, `jobprep_match_history` |
| Progress Dashboard | `/frontend/Progress-Dashboard.html` | Required | Dynamic live aggregation of all modules |

---

## Running Automated Tests

```bat
.venv\Scripts\python -m unittest discover -s tests -v
```

See [`API_INTEGRATION.md`](API_INTEGRATION.md) for the complete API contract.
