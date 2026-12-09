
import os
import uuid

from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from pathlib import Path
from flask import send_from_directory

# Load environment variables
load_dotenv()

# Initialize Flask
app = Flask(__name__)
# Frontend directory
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

# Serve CareerGenie JavaScript assets
@app.route("/frontend/js/<path:filename>")
def frontend_js(filename):
    return send_from_directory(FRONTEND_DIR / "js", filename)
CORS(app)

# Configuration
app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "uploads"
)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"pdf", "doc", "docx"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")


# Check file extension
def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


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


# Gemini configuration check
@app.route("/api/check-config")
def check_config():
    return jsonify({
        "gemini_configured": bool(GEMINI_API_KEY)
    })


# Resume upload API
@app.route("/api/upload-resume", methods=["POST"])
def upload_resume():

    # Check if file exists
    if "resume" not in request.files:
        return jsonify({
            "status": "error",
            "message": "No resume file received."
        }), 400

    file = request.files["resume"]

    if file.filename == "":
        return jsonify({
            "status": "error",
            "message": "Please select a resume."
        }), 400

    # Validate file extension
    if not allowed_file(file.filename):
        return jsonify({
            "status": "error",
            "message": "Only PDF, DOC and DOCX files are allowed."
        }), 400

    # Create a safe unique filename
    original_name = secure_filename(file.filename)

    if not original_name:
        return jsonify({
            "status": "error",
            "message": "Invalid filename."
        }), 400

    extension = original_name.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{extension}"

    # Save uploaded resume
    save_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        unique_name
    )

    file.save(save_path)

    return jsonify({
        "status": "success",
        "message": "Resume uploaded successfully!",
        "original_filename": original_name,
        "saved_filename": unique_name
    }), 200


# Handle file size errors
@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "status": "error",
        "message": "File is too large. Maximum size is 5 MB."
    }), 413


# Run application
if __name__ == "__main__":
    app.run(debug=True, port=5000)
