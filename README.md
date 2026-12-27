# CareerGenie AI

> **Prepare Smarter. Practice Better. Get Career Ready.**

CareerGenie AI is a **single-server, unified AI-powered job preparation platform** combining Resume Analysis, Aptitude Testing, Coding Practice, Adaptive AI Voice & Text Mock Interviews, and a Progress Dashboard under one Flask application.

---

## Unified Architecture

- **One Backend & Frontend Server**: `backend/app.py` (Python Flask) running at `http://127.0.0.1:5000`
- **No separate interview frontend/backend servers** and **no Java Spring Boot service** (the repository is pure Python Flask + HTML/CSS/JS)
- **One Startup Command**: `start_careergenie.bat`
- **Integrated Persistence**:
  - AI Interview sessions, answers, reports, and saved user resume context persist in **SQLite** by default (`backend/careergenie.db`) with zero external database setup required.
  - Optional **MySQL** support (`INTERVIEW_STORAGE=mysql`) using `sql/schema.sql`.
  - Coding Practice submissions persist in `backend/coding.db`.
  - Aptitude Test attempts persist in `backend/aptitude.db` (or MySQL when `INTERVIEW_STORAGE=mysql`).

---

## Modules

| Module | Route | Description |
|--------|-------|-------------|
| Home | `/frontend/home.html` (or `/`) | Main landing page and Services navigation |
| Login | `/frontend/Login.html` | Session-based authentication (`ADMIN_USER_ID` / `ADMIN_PASSWORD`) |
| Resume Analysis | `/frontend/Resume.html` | PDF/DOCX parsing, estimated ATS score, corrections, job role matches, auto-saved for logged-in users |
| Aptitude Test | `/frontend/Aptitude.html` | Timed tests across 5 categories & 3 difficulties, autosave, server-side scoring, explanations & attempt history |
| Coding Practice | `/frontend/Coding.html` (or `/coding`) | Multi-language coding challenges, local runner, history, optional Gemini AI review |
| AI Interview | `/frontend/Ai-interview.html` | Auth-protected adaptive voice & text mock interview (Mixed, Technical, HR, Behavioral), resume-based questions, live radar/feedback, final report, history |
<<<<<<< HEAD
| Job Preparation | `/frontend/Job-Preparation.html` (or `/job-preparation`) | Live Adzuna India listings (or labeled sample fallback), skill match engine synced with Resume Analysis, Top 10 employers, saved/applied job tracking, match history |
| Progress Dashboard | `/frontend/Progress-Dashboard.html` | Live authenticated summary of completed interviews, aptitude tests, coding problems solved, resume ATS score, and job preparation progress |
=======
| Progress Dashboard | `/frontend/Progress-Dashboard.html` | Live authenticated summary of completed interviews, coding problems solved, and resume ATS score |
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab

---

## Quick Start (Windows)

### 1. Set up Python virtual environment & dependencies
```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### 2. Configure `.env`
Copy `.env.example` to `.env` in the project root and set:
- `GEMINI_API_KEY` — required for live AI Interview question generation, answer evaluation, and narrative reports
- `FLASK_SECRET_KEY` — long random string for secure session cookies
- `ADMIN_USER_ID` / `ADMIN_PASSWORD` — login credentials

### 3. Start CareerGenie AI
Double-click or run:
```bat
start_careergenie.bat
```

Open **http://127.0.0.1:5000/frontend/home.html** in your browser (opens automatically when using `start_careergenie.bat`, or visit **http://127.0.0.1:5000/**).

### 4. Stop the server
Press `Ctrl+C` in the server window, or click **Exit Application** in the website footer.

---

## Running Automated Tests

```bat
.venv\Scripts\python -m unittest discover -s tests -v
```

---

## Project Structure

```text
CareerGenie AI/
├── backend/
│   ├── app.py                   # Single unified Flask entry point
│   ├── aptitude.py              # Integrated Aptitude Test blueprint & scoring
│   ├── aptitude_questions.py    # Server-side aptitude question bank (75 questions)
<<<<<<< HEAD
│   ├── job_service.py           # Adzuna India job aggregator & skill matching engine
│   ├── jobprep_routes.py        # Integrated Job Preparation blueprint & persistence
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
│   ├── interview_agent/         # Integrated AI Interview blueprint & services
│   ├── coding_module/           # Integrated Coding Practice blueprint & runner
│   ├── routes/resume_routes.py  # Resume upload, analysis & profile persistence
│   ├── services/                # Resume parser, ATS analyzer, job recommender
│   ├── uploads/                 # Uploaded resume storage (gitignored)
│   └── requirements.txt
├── frontend/
│   ├── home.html                # Main entry point & Services navigation
│   ├── Login.html               # Authentication page
│   ├── Ai-interview.html        # Integrated AI Interview workspace (auth-protected)
│   ├── Resume.html              # Resume Analysis UI
│   ├── Aptitude.html            # Aptitude Test UI
│   ├── Coding.html              # Coding Practice UI
<<<<<<< HEAD
│   ├── Job-Preparation.html     # Job Preparation hub (jobs, matching, saved/applied)
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
│   ├── Progress-Dashboard.html  # Progress Dashboard UI
│   ├── css/                     # Stylesheets (incl. interview.css)
│   └── js/                      # config.js, home.js, interview.js, speech.js, etc.
├── sql/schema.sql               # Optional MySQL schema reference
├── tests/test_interview_flow.py # Integrated backend & workflow test suite
├── API_INTEGRATION.md           # Complete API reference
├── .env.example                 # Safe configuration template
├── requirements.txt             # Python dependencies
└── start_careergenie.bat        # Single Windows startup script
```

---

## Security & Notes

- Never commit `.env` or share real API keys; `GEMINI_API_KEY` stays strictly server-side.
- AI Interview never trusts a `user_id` or resume payload sent from the browser—both are verified and loaded server-side from `session["user_id"]`.
- Voice mode uses the browser Web Speech API (Chrome or Edge recommended). Typed answer mode works in all browsers.
- `CODE_RUNNER=local` executes submitted coding-round code locally without a container sandbox; keep it for local demonstration only.
- See [`API_INTEGRATION.md`](API_INTEGRATION.md) for full endpoint documentation.
