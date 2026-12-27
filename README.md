# CareerGenie AI

> **Prepare Smarter. Practice Better. Get Career Ready.**

CareerGenie AI is a **single-server, unified AI-powered job preparation platform** combining User Authentication, Resume Analysis, Aptitude Testing, Coding Practice, Adaptive AI Mock Interviews, Job Preparation, and a dynamic Progress Dashboard — all served by one Python Flask backend (`backend/app.py`) and backed by one relational database (**MySQL** `CareerGenie` by default, or **SQLite** for quick local testing).

---

## Table of Contents

1. [Architecture & Modules](#architecture--modules)
2. [Required Software & API Keys](#required-software--api-keys)
3. [Step-by-Step Installation (Windows)](#step-by-step-installation-windows)
4. [MySQL Database Setup & Permissions](#mysql-database-setup--permissions)
5. [Optional: SQLite Quick Local Testing (No MySQL)](#optional-sqlite-quick-local-testing-no-mysql)
6. [Configuring `.env` and API Keys](#configuring-env-and-api-keys)
7. [Starting & Stopping CareerGenie AI](#starting--stopping-careergenie-ai)
8. [Running Automated Tests](#running-automated-tests)
9. [Optional Coding Practice Compilers](#optional-coding-practice-compilers)
10. [Project Structure](#project-structure)
11. [Troubleshooting](#troubleshooting)
12. [Security & Deployment Limitations](#security--deployment-limitations)

---

## Architecture & Modules

- **Single Unified Server**: `backend/app.py` (Flask) serves both the frontend HTML/CSS/JS pages and all `/api/*` endpoints from `http://127.0.0.1:5000`.
- **Single User Identity (`users.id`)**: Every module shares one authenticated Flask session (`HttpOnly`, `SameSite=Lax`) with Werkzeug password hashing and `X-CSRF-Token` validation on state-changing API requests.
- **Relative Same-Origin API URLs**: `frontend/js/config.js` automatically calls the same host and port serving the page (so changing `HOST` or `PORT` in `.env` works automatically when opened from Flask).
- **13 Relational Tables** defined in [`sql/schema.sql`](sql/schema.sql):
  - **6 core tables**: `users`, `resume_analysis`, `aptitude_scores`, `coding_scores`, `interview_scores`, `job_applications`
  - **7 supporting module tables**: `user_resumes`, `interview_sessions`, `interview_answers`, `aptitude_attempts`, `cc_submissions`, `jobprep_profiles`, `jobprep_match_history`

| Module | URL | Auth | Data Table(s) |
|--------|-----|------|---------------|
| Home | `/frontend/home.html` | Public | — |
| Sign Up / Login | `/frontend/signup.html`, `/frontend/Login.html` | Public | `users` |
| About / Contact | `/frontend/About.html`, `/frontend/contact.html` | Public | — |
| Resume Analysis | `/frontend/resume.html` | Required | `resume_analysis`, `user_resumes` |
| Aptitude Test | `/frontend/Aptitude.html` | Required | `aptitude_scores`, `aptitude_attempts` |
| Coding Practice | `/frontend/Coding.html` (also `/coding`) | Required | `coding_scores`, `cc_submissions` |
| AI Interview | `/frontend/Ai-interview.html` | Required | `interview_scores`, `interview_sessions`, `interview_answers` |
| Job Preparation | `/frontend/Job-Preparation.html` | Required | `job_applications`, `jobprep_profiles`, `jobprep_match_history` |
| Progress Dashboard | `/frontend/Progress-Dashboard.html` | Required | Live aggregation across all modules |

See [`API_INTEGRATION.md`](API_INTEGRATION.md) for the complete API endpoint reference.

---

## Required Software & API Keys

### Required Software (Windows 10 / 11)

| Software | Version | Purpose |
|----------|---------|---------|
| **Git** | Any recent | Cloning the repository |
| **Python** | **3.10 – 3.13** *(check "Add python.exe to PATH" during install)* | Running the Flask backend & virtual environment |
| **MySQL Server** *(recommended)* | **8.0+** (or MariaDB 10.6+) | Primary `CareerGenie` relational database *(skip if using SQLite testing mode)* |
| **Modern Browser** | Chrome or Microsoft Edge recommended | Web Speech API voice features in AI Interview |

### Optional Software

- **MySQL Workbench** — GUI tool for inspecting tables and running `sql/schema.sql`.
- **JDK (`javac` / `java`)** — To run **Java** solutions in Coding Practice.
- **MinGW-w64 / MSYS2 (`gcc` / `g++`)** — To run **C / C++** solutions in Coding Practice.
- **LibreOffice (`soffice`)** — Optional fallback for legacy binary `.doc` resumes (`.pdf` and `.docx` work with Python libraries only).

### API Keys

| Variable | Required? | Where to get it | Behavior if omitted |
|----------|-----------|-----------------|---------------------|
| `GEMINI_API_KEY` | **Required for AI Interview**; optional for Resume & Coding AI features | [Google AI Studio](https://aistudio.google.com/apikey) | AI Interview shows an error until configured; Resume Analysis falls back to deterministic rule-based ATS scoring; Coding Practice AI Review returns HTTP 503. |
| `ADZUNA_APP_ID` & `ADZUNA_APP_KEY` | Optional | [Adzuna Developer Portal](https://developer.adzuna.com/) | Job Preparation displays clearly labeled **sample** job listings instead of live Adzuna India vacancies. |
| `FLASK_SECRET_KEY` | Strongly recommended | Generate locally (command below) | An ephemeral random key is generated on every restart (logging users out on restart). |

---

## Step-by-Step Installation (Windows)

Open **Command Prompt (`cmd`)** or **PowerShell** and follow each step.

### Step 1: Clone the repository

```bat
git clone <your-github-repo-url>
cd CareerGenie-AI-Personalized-Job-Preparation-Platform
```

*(Replace `<your-github-repo-url>` with the repository URL from GitHub.)*

### Step 2: Verify Python is installed

```bat
python --version
```

You should see Python `3.10.x` through `3.13.x`. If `python` is not found, try `py --version` (or install Python from [python.org](https://www.python.org/downloads/windows/) with **Add python.exe to PATH** checked).

### Step 3: Create and populate the virtual environment (`.venv`)

> **Important:** The launcher script `start_careergenie.bat` expects the virtual environment folder to be named **`.venv`** inside the project root.

```bat
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt
```

If you only have the `py` launcher:

```bat
py -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt
```

### Step 4: Create your `.env` file

Copy the template `.env.example` to `.env`:

```bat
copy .env.example .env
```

*(In PowerShell: `Copy-Item .env.example .env`)*

Generate a strong `FLASK_SECRET_KEY`:

```bat
.venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
```

Open `.env` in Notepad or VS Code and fill in your credentials (see [Configuring `.env` and API Keys](#configuring-env-and-api-keys) below). **Never commit `.env` to Git.**

### Step 5: Set up the database

Choose **one** option:
- **Option A (Recommended):** Follow [MySQL Database Setup & Permissions](#mysql-database-setup--permissions).
- **Option B (No MySQL installed):** Follow [Optional: SQLite Quick Local Testing](#optional-sqlite-quick-local-testing-no-mysql).

### Step 6: Start CareerGenie AI

Double-click **`start_careergenie.bat`** or run from Command Prompt:

```bat
start_careergenie.bat
```

Your browser will open automatically to:

```text
http://127.0.0.1:5000/frontend/home.html
```

Click **Sign Up** to create your account, then **Login** to access every module.

---

## MySQL Database Setup & Permissions

1. **Install & start MySQL Server** (Windows installer: [dev.mysql.com/downloads/installer](https://dev.mysql.com/downloads/installer/)).
   - Ensure the Windows service (typically `MySQL80`) is **Running** (`services.msc`).
   - Note the port (default `3306`) and your `root` password.

2. **Initialize the `CareerGenie` database and tables**:
   - **Automatic (easiest for `root`):** Set `AUTO_CREATE_DB=1` and `INTERVIEW_AUTO_CREATE_TABLES=1` in `.env`. On startup, `backend/app.py` creates the `CareerGenie` database and all 13 tables automatically.
   - **Manual (recommended for verification or restricted DB users):** Open **MySQL Workbench**, load [`sql/schema.sql`](sql/schema.sql), and execute the entire script — or run from CLI:

     ```bat
     mysql -u root -p < sql\schema.sql
     ```

3. **Recommended dedicated least-privilege MySQL user** *(optional, better than using `root`)*:
   Run this in MySQL Workbench or `mysql -u root -p`:

   ```sql
   CREATE DATABASE IF NOT EXISTS CareerGenie
       CHARACTER SET utf8mb4
       COLLATE utf8mb4_unicode_ci;

   CREATE USER 'careergenie_user'@'localhost' IDENTIFIED BY 'replace_with_a_strong_password';
   GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
       ON CareerGenie.* TO 'careergenie_user'@'localhost';
   FLUSH PRIVILEGES;
   ```

   Then set these in `.env`:

   ```env
   INTERVIEW_STORAGE=mysql
   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=careergenie_user
   DB_PASSWORD=replace_with_a_strong_password
   DB_NAME=CareerGenie
   AUTO_CREATE_DB=0
   INTERVIEW_AUTO_CREATE_TABLES=1
   ```

   > **Note on privileges:**
   > - Use **`AUTO_CREATE_DB=1`** only when `DB_USER` has permission to run `CREATE DATABASE` (for example, `root`).
   > - Use **`AUTO_CREATE_DB=0`** when `CareerGenie` already exists (created via `sql/schema.sql`) and `DB_USER` only has privileges on `CareerGenie.*`.
   > - Once all tables exist, `SELECT, INSERT, UPDATE, DELETE` are the minimum runtime privileges if you also set `INTERVIEW_AUTO_CREATE_TABLES=0`.
   > - **Case sensitivity:** Keep `DB_NAME=CareerGenie` matching `sql/schema.sql` exactly (important if ever run on Linux MySQL).

4. **Check MySQL 8 authentication support:**
   `requirements.txt` includes both `PyMySQL` and `cryptography`, which are required for MySQL 8's default `caching_sha2_password` / `sha256_password` authentication plugin.

---

## Optional: SQLite Quick Local Testing (No MySQL)

If you want to run CareerGenie AI immediately **without installing MySQL**, edit `.env`:

```env
INTERVIEW_STORAGE=sqlite
# Optional custom path (default is backend/careergenie.db)
# CAREERGENIE_SQLITE_PATH=backend/careergenie.db
```

When `INTERVIEW_STORAGE=sqlite` is set:
- The database file is created automatically at `backend/careergenie.db` (excluded by `.gitignore`).
- All 13 tables are initialized automatically on first startup.
- Registration, login, Resume Analysis, Aptitude, Coding Practice, AI Interview, Job Preparation, and Progress Dashboard all persist locally across restarts.

*(Even if `.env` does not exist at all, `backend/app.py` defaults to SQLite mode with AI disabled.)*

---

## Configuring `.env` and API Keys

Edit `.env` in the **project root** (copied from `.env.example`):

```env
# AI features (Google AI Studio)
GEMINI_API_KEY=your_gemini_api_key_here
# Optional model override if a default model returns HTTP 404 for your key:
# GEMINI_MODEL=gemini-3.5-flash-lite
# INTERVIEW_GEMINI_MODEL=gemini-3.5-flash-lite

# Flask session signing (use a long random hex string)
FLASK_SECRET_KEY=replace_with_a_long_random_secret
SESSION_COOKIE_SECURE=0
SESSION_COOKIE_SAMESITE=Lax
SESSION_LIFETIME_HOURS=12

# Server bind address & port
HOST=127.0.0.1
PORT=5000

# Database: mysql (default) or sqlite (local testing)
INTERVIEW_STORAGE=mysql
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password_here
DB_NAME=CareerGenie
AUTO_CREATE_DB=1
INTERVIEW_AUTO_CREATE_TABLES=1

# Strict session authentication (keep enabled)
INTERVIEW_ALLOW_DEV_USER=0
APTITUDE_AUTH_MODE=session
CODING_AUTH_MODE=session
JOBPREP_AUTH_MODE=session

# Optional live job listings (leave blank for sample listings)
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
```

> **Important `.env` tips:**
> - If your password or key contains `#` or spaces, wrap it in double quotes: `DB_PASSWORD="my#secret"`.
> - Never place API keys inside HTML or JavaScript files. All keys stay strictly server-side.
> - Changing `PORT` (e.g., `PORT=5001`) automatically updates `start_careergenie.bat` and all same-origin frontend API calls.

---

## Starting & Stopping CareerGenie AI

### Option 1: One-click Windows launcher (recommended)

```bat
start_careergenie.bat
```

This checks `.venv`, verifies required Python packages, reads `HOST` and `PORT` from `.env`, checks if port `5000` is already running CareerGenie AI, starts `backend/app.py`, and opens the browser.

### Option 2: Direct command (manual startup)

```bat
.venv\Scripts\python backend\app.py
```

Then open **http://127.0.0.1:5000/frontend/home.html** in your browser.

> **Do NOT double-click HTML files directly (`file://`)** or rely on VS Code Live Server for normal use. Always open pages through the Flask server (`http://127.0.0.1:5000/frontend/home.html`) so login sessions, redirects, and CSRF cookies work reliably.

### Verify the server is healthy

Open **http://127.0.0.1:5000/api/health** — you should see JSON with `"status": "success"`, `"unified": true`, `"database": "mysql"` (or `"sqlite"`), and `"modules"` flags showing all modules loaded.

### Stop the server

- Press **`Ctrl + C`** in the terminal window, **or**
- Click **Exit Application** in the homepage footer (localhost only).

---

## Running Automated Tests

The test suite uses Python's built-in `unittest` module with an isolated temporary SQLite database and mocked Gemini/Adzuna calls (so it does **not** touch your MySQL database or require live API keys):

```bat
.venv\Scripts\python -m unittest discover -s tests -v
```

---

## Optional Coding Practice Compilers

Python code runs automatically using the server's `.venv` Python interpreter. To enable **Java**, **C**, or **C++** in Coding Practice, install the corresponding toolchain and make sure it is on your Windows `PATH`:

| Language | Required Commands | Install Option |
|----------|-------------------|----------------|
| Python | *(included)* | Uses `.venv\Scripts\python.exe` |
| Java | `javac`, `java` | Eclipse Temurin / Oracle JDK 17+ |
| C | `gcc` | MinGW-w64 (e.g., via MSYS2 or WinLibs) |
| C++ | `g++` | MinGW-w64 (e.g., via MSYS2 or WinLibs) |

Restart `start_careergenie.bat` after updating `PATH`. Verify with `javac -version`, `gcc --version`, and `g++ --version`.

To turn off local code execution entirely, set `CODE_RUNNER=off` in `.env`.

---

## Project Structure

```text
CareerGenie-AI-Personalized-Job-Preparation-Platform/
├── backend/
│   ├── app.py                     # Unified Flask server entry point & dashboard API
│   ├── auth_routes.py             # Registration, login, logout, session & CSRF APIs
│   ├── db.py                      # Centralized MySQL/SQLite connection & DDL layer
│   ├── aptitude.py                # Aptitude test blueprint & scoring logic
│   ├── aptitude_questions.py      # Aptitude question bank
│   ├── job_service.py             # Adzuna India API client & skill matcher
│   ├── jobprep_routes.py          # Job preparation blueprint
│   ├── flask_auth_snippet.py      # Legacy reference snippet (not imported at runtime)
│   ├── requirements.txt           # Synced copy of root requirements.txt
│   ├── coding_module/             # Coding practice blueprint, runner, Gemini reviewer
│   ├── interview_agent/           # Adaptive AI mock interview engine & storage
│   ├── routes/resume_routes.py    # Resume upload, analysis, history & PDF report API
│   ├── services/                  # Resume parser, ATS scorer, Gemini analyzer, PDF report
│   ├── uploads/                   # Runtime resume uploads (gitignored via .gitkeep)
│   └── logs/                      # Runtime logs (gitignored via .gitkeep)
├── frontend/
│   ├── home.html                  # Public landing page
│   ├── Login.html / signup.html   # Authentication pages
│   ├── forgot.html                # Password reset info page (SMTP not configured)
│   ├── About.html / contact.html  # Team & contact pages
│   ├── resume.html                # Resume Analysis UI
│   ├── Aptitude.html              # Aptitude Test UI
│   ├── Coding.html                # Coding Practice UI
│   ├── Ai-interview.html          # AI Mock Interview UI
│   ├── Job-Preparation.html       # Job Preparation UI
│   ├── Progress-Dashboard.html    # Dynamic Progress Dashboard UI
│   ├── css/                       # Stylesheets
│   └── js/                        # Frontend logic (config.js handles API URLs & CSRF)
├── sql/
│   └── schema.sql                 # Complete MySQL schema (13 tables)
├── tests/
│   └── test_interview_flow.py     # End-to-end automated unit & integration tests
├── .env.example                   # Environment variable template (safe to commit)
├── .gitignore                     # Excludes .env, .venv, DBs, uploads, logs, backups
├── API_INTEGRATION.md             # Full API contract reference
├── README.md                      # This guide
├── requirements.txt               # Python dependencies
└── start_careergenie.bat          # Windows one-click server launcher
```

---

## Troubleshooting

### `Virtual environment not found at .venv\Scripts\python.exe`
Create `.venv` in the project root and install dependencies:
```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### `python` is not recognized / opens the Microsoft Store
Install Python 3.10–3.13 from [python.org](https://www.python.org/downloads/windows/) and check **Add python.exe to PATH**. Alternatively, use `py -m venv .venv`.

### `One or more required Python packages are missing`
Reinstall dependencies into `.venv`:
```bat
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt
```

### `Can't connect to MySQL server on 'localhost' (10061)`
1. Press `Win + R`, type `services.msc`, and make sure **MySQL80** (or your MySQL service) is **Running**.
2. Verify `DB_HOST` and `DB_PORT` (default `3306`) in `.env`.
3. If you do not want to install MySQL right now, set `INTERVIEW_STORAGE=sqlite` in `.env`.

### `Access denied for user ... (using password: YES)`
- Double-check `DB_USER` and `DB_PASSWORD` in `.env`.
- If your password contains `#` or spaces, wrap it in quotes: `DB_PASSWORD="your#password"`.
- If using a non-root user that only has privileges on `CareerGenie.*`, run `sql/schema.sql` first as `root` and set `AUTO_CREATE_DB=0` in `.env`.

### `'cryptography' package is required for sha256_password or caching_sha2_password`
Install dependencies from the updated `requirements.txt`:
```bat
.venv\Scripts\pip install -r requirements.txt
```

### `Port 5000 is already in use` / `404 Not Found` on `/frontend/home.html`
- Another server or older process is occupying port `5000`.
- `start_careergenie.bat` offers to stop that PID automatically, **or** you can change `PORT=5001` in `.env` and restart.

### `Invalid or missing CSRF token` (HTTP 403)
- Make sure you opened the site through `http://127.0.0.1:5000/frontend/home.html` (not `file://` or Live Server).
- Refresh the page (or log out and log back in) so the `cg_csrf` cookie is issued.
- Avoid mixing `http://localhost:5000` and `http://127.0.0.1:5000` in the same browser session — pick one consistently.

### `GEMINI_API_KEY is not configured` or Gemini HTTP `400` / `401` / `403` / `404` / `429`
- **Missing / 400 / 401 / 403:** Set a valid `GEMINI_API_KEY` from [Google AI Studio](https://aistudio.google.com/apikey) in `.env` and restart the server.
- **404 (model not found):** Set `GEMINI_MODEL` (and `INTERVIEW_GEMINI_MODEL` if different) in `.env` to a Gemini model currently enabled for your key, then restart.
- **429 (quota/rate limit):** Wait a minute or check your Google AI Studio quota.

### Job Preparation shows "Sample Employer A/B/C"
`ADZUNA_APP_ID` and `ADZUNA_APP_KEY` are empty or rejected. This is expected without Adzuna credentials — add valid keys in `.env` and restart for live India listings.

### AI Interview microphone / voice not working
- Use **Google Chrome** or **Microsoft Edge** (Web Speech API has limited support in Firefox).
- Allow microphone permission for `http://127.0.0.1:5000` in browser site settings.
- You can always click **Type your answer instead** (`Ctrl + Enter` to submit).

### Coding Practice says `Java/C/C++ is not installed on this computer`
Install JDK (for Java) or MinGW-w64 (for C/C++), add its `bin` folder to your Windows `PATH`, reopen your terminal, and restart `start_careergenie.bat`.

---

## Security & Deployment Limitations

CareerGenie AI is designed for **local development and personal/college demonstrations**. Before deploying publicly on the internet, note these limitations:

- **Unsandboxed local code runner (`CODE_RUNNER=local`)**: By default, `backend/app.py` executes submitted Coding Practice code directly on the host machine with timeout/output limits, **not** a security sandbox. Set `CODE_RUNNER=off` (or replace the runner with isolated containers) before exposing the app to untrusted users.
- **Flask development server**: `app.run(...)` is single-process and not hardened for public production traffic. Use a production WSGI server (e.g., Gunicorn/Waitress) behind HTTPS reverse proxy and set `SESSION_COOKIE_SECURE=1`.
- **No SMTP password reset**: `frontend/forgot.html` is an informational page; email-verified password reset is not implemented.
- **Placeholder contact details & missing team images**: `frontend/contact.html` uses placeholder contact values (`support@example.com`, `+91 00000 00000`), and `frontend/About.html` references `frontend/images/*.jpg|jpeg` files that are not committed in this repository (initials avatars render as fallback).
- **Filename casing on Linux/macOS**: `frontend/resume.html` is lowercase on disk while several navigation links and docs reference `Resume.html`. This works on Windows (case-insensitive NTFS) but would return `404` on case-sensitive Linux/macOS servers unless standardized.
- **Uploaded resume retention**: Uploaded files in `backend/uploads/` are saved under UUID names and are not automatically purged.
- **External CDN assets**: Some pages load Font Awesome / Google Fonts from CDNs; an internet connection is needed for those icons/fonts (core functionality and Progress Dashboard charts work offline).
