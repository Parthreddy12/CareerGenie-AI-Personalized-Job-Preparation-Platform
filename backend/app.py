import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.exceptions import HTTPException
from flask_cors import CORS
from dotenv import load_dotenv

from routes.resume_routes import resume_bp

# Load environment variables (.env sits in the project root, one level above backend/)
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")

# Initialize Flask
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")

# Session cookie works between 127.0.0.1:5501 (Live Server) and 127.0.0.1:5000 (Flask)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True

# Allow the frontend (Live Server / python http.server) to call this backend with cookies
CORS(
    app,
    supports_credentials=True,
    # any port on localhost / 127.0.0.1 (Live Server may use 5500, 5501, 5502 ...)
    origins=[r"http://(127\.0\.0\.1|localhost)(:\d+)?$"],
)

# Frontend directory
FRONTEND_DIR = BASE_DIR.parent / "frontend"


# Serve CareerGenie JavaScript assets (your existing route)
@app.route("/frontend/js/<path:filename>")
def frontend_js(filename):
    return send_from_directory(FRONTEND_DIR / "js", filename)


# Configuration
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "uploads")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

# Resume upload + analysis routes live in routes/resume_routes.py
app.register_blueprint(resume_bp)


# Home route
@app.route("/")
def home():
    return jsonify({
        "message": "CareerGenie AI Backend is Running!",
        "status": "success"
    })


# Health check
@app.route("/api/health")
def health():
    return jsonify({
        "status": "success",
        "message": "Backend is working!"
    })


# Gemini configuration check (Gemini is optional; resume analysis does not need it)
@app.route("/api/check-config")
def check_config():
    return jsonify({
        "gemini_configured": bool(GEMINI_API_KEY)
    })


# ---------------------------------------------------------------------------
# Login (used by frontend/Login.html)
# ---------------------------------------------------------------------------
@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json(silent=True) or {}
    user_id = (data.get("user_id") or "").strip()
    password = data.get("password") or ""

    if not ADMIN_USER_ID or not ADMIN_PASSWORD:
        return jsonify({
            "status": "error",
            "message": "Login is not configured. Set ADMIN_USER_ID and ADMIN_PASSWORD in .env."
        }), 500

    if user_id == ADMIN_USER_ID and password == ADMIN_PASSWORD:
        session["user_id"] = user_id
        return jsonify({"status": "success", "message": "Login successful!"})

    return jsonify({"status": "error", "message": "Invalid username or password."}), 401


@app.route("/api/auth/status")
def auth_status():
    resp = jsonify(authenticated="user_id" in session)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"status": "success", "message": "Logged out."})


# Handle file size errors
@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "status": "error",
        "message": "File is too large. Maximum size is 5 MB."
    }), 413


# Always answer errors with JSON, so the page can show the real reason
# (an HTML error page has no CORS headers and the browser only says "Failed to fetch")
@app.errorhandler(Exception)
def handle_any_error(error):
    if isinstance(error, HTTPException):
        return jsonify({"status": "error", "message": error.description}), error.code
    app.logger.exception("Unhandled error")
    return jsonify({
        "status": "error",
        "message": "Server error: " + str(error)
    }), 500


# Run application
if __name__ == "__main__":
    app.run(debug=True, port=5000)
