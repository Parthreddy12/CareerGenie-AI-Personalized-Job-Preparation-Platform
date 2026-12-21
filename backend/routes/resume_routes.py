"""
resume_routes.py
----------------
Flask Blueprint with the resume APIs.

  POST /api/upload-resume   (your existing route, kept)  -> saves file, now also analyses it
  POST /api/analyze-resume  (alias of the same function)

Flow: validate -> save -> extract text -> parse -> ATS score -> job roles -> JSON
"""

import os
import uuid

from flask import Blueprint, current_app, jsonify, request
from werkzeug.utils import secure_filename

from services.ats_analyzer import analyze
from services.job_recommender import recommend
from services.resume_parser import ResumeReadError, extract_text, parse_resume

resume_bp = Blueprint("resume", __name__)

ALLOWED_EXTENSIONS = {"pdf", "docx", "doc"}


def _error(message, code=400):
    return jsonify({"status": "error", "message": message}), code


def _allowed(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@resume_bp.route("/api/upload-resume", methods=["POST"])
@resume_bp.route("/api/analyze-resume", methods=["POST"])
def upload_and_analyze():
    # 1. Validate the request ------------------------------------------------
    if "resume" not in request.files:
        return _error("No resume file received.")

    file = request.files["resume"]
    if file.filename == "":
        return _error("Please select a resume.")
    if not _allowed(file.filename):
        return _error("Only PDF and DOCX files are allowed.")

    original_name = secure_filename(file.filename)
    if not original_name or "." not in original_name:
        return _error("Invalid filename.")

    # 2. Save with a random name so files can never overwrite each other ------
    extension = original_name.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{extension}"
    save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], unique_name)
    file.save(save_path)

    if os.path.getsize(save_path) == 0:
        os.remove(save_path)
        return _error("The uploaded file is empty.")

    # 3. Extract text, parse, score, recommend -------------------------------
    try:
        text = extract_text(save_path)
        info = parse_resume(text)
        analysis = analyze(info)
        jobs = recommend(info)
    except ResumeReadError as err:
        # Unreadable files are not kept on the server.
        os.remove(save_path)
        return _error(str(err), 422)
    except Exception as err:  # unexpected bug: log it, show a friendly message
        current_app.logger.exception("Resume analysis failed")
        return _error("Something went wrong while analysing the resume.", 500)

    # 4. Return structured JSON ---------------------------------------------
    return jsonify({
        "status": "success",
        "message": "Resume analysed successfully!",
        "original_filename": original_name,
        "saved_filename": unique_name,
        "candidate": {
            "name": info["name"],
            "email": info["email"],
            "phone": info["phone"],
            "skills": info["skills"],
            "education": info["education"][:4],
            "projects_found": info["project_count"],
            "certifications_found": len(info["certifications"]),
        },
        "analysis": analysis,
        "jobs": jobs,
    }), 200
