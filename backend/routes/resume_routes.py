"""
resume_routes.py
----------------
Flask Blueprint with the resume APIs.

  POST /api/upload-resume      -> validates PDF/DOC/DOCX, extracts text, scores ATS,
                                  runs Gemini AI enhancement, saves profile context
  POST /api/analyze-resume     -> alias of /api/upload-resume
  GET  /api/resume/latest      -> returns the current user's latest saved resume summary
  POST /api/resume/report-pdf  -> generates and streams a downloadable PDF analysis report
"""

import io
import json
import logging
import os
import uuid

from flask import Blueprint, current_app, jsonify, request, send_file
from werkzeug.utils import secure_filename

try:
    import db as cg_db
except ImportError:
    from .. import db as cg_db

from services.ats_analyzer import analyze
from services.gemini_resume_analyzer import analyze_with_gemini, build_fallback_improvements
from services.job_recommender import recommend
from services.resume_parser import ResumeReadError, categorize_skills, extract_text, parse_resume
from services.resume_pdf_report import build_report_pdf

log = logging.getLogger(__name__)
resume_bp = Blueprint("resume", __name__)

ALLOWED_EXTENSIONS = {"pdf", "docx", "doc"}


def _error(message, code=400):
    return jsonify({"status": "error", "message": message}), code


def _allowed(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _get_verified_user_id():
    """Return the authenticated users.id string from server-side session/JWT."""
    try:
        from auth_routes import current_authenticated_user_id
        uid = current_authenticated_user_id()
        if uid:
            return uid
    except Exception:
        pass
    try:
        from interview_agent.routes import current_user_id
        return current_user_id()
    except Exception:
        from flask import session
        uid = session.get("user_id")
        return str(uid) if uid else None


def _save_resume_for_user(uid, original_name, info, analysis, jobs):
    """Persist parsed resume context + history row in resume_analysis."""
    if not uid:
        return False
    saved_any = False
    try:
        from interview_agent.routes import manager
        manager().store.save_resume(
            uid,
            {
                "original_filename": original_name,
                "candidate_name": info.get("name", ""),
                "email": info.get("email", ""),
                "skills": info.get("skills", []),
                "education": info.get("education", []),
                "experience": info.get("experience", []),
                "projects": info.get("projects", []),
                "certifications": info.get("certifications", []),
                "summary": info.get("summary", ""),
                "ats_score": analysis.get("score"),
                "rating": analysis.get("rating", ""),
                "recommended_roles": [j.get("title", "") for j in (jobs or []) if j.get("title")],
            },
        )
        saved_any = True
    except Exception:
        log.exception("Failed to save parsed resume context for user %s", uid)

    int_uid = cg_db.int_user_id(uid)
    if int_uid is not None:
        try:
            feedback_payload = json.dumps({
                "evaluation": analysis.get("evaluation", ""),
                "strengths": list(analysis.get("strengths") or [])[:6],
                "missing": list(analysis.get("missing") or [])[:6],
                "skills_count": len(info.get("skills") or []),
                "recommended_roles": [j.get("title", "") for j in (jobs or []) if j.get("title")][:5],
            })
            with cg_db.get_conn() as conn:
                cg_db.execute(
                    conn,
                    "INSERT INTO resume_analysis (user_id, resume_filename, ats_score, resume_rating, analysis_feedback) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        int_uid,
                        original_name[:255],
                        int(round(float(analysis.get("score") or 0))),
                        str(analysis.get("rating") or "")[:40],
                        feedback_payload,
                    ),
                )
            saved_any = True
        except Exception:
            log.exception("Failed to insert resume_analysis history row for user %s", uid)
    return saved_any


def _merge_skills_analysis(info, jobs, ai_result):
    base = info.get("categorized_skills") or categorize_skills(info.get("skills", []), info.get("soft_skills", []))
    missing_rec = []
    if jobs:
        seen = set()
        for role in jobs[:2]:
            for sk in role.get("missing_skills", []):
                if sk.lower() not in seen:
                    seen.add(sk.lower())
                    missing_rec.append(sk)

    if not ai_result:
        return {
            "technical_skills": base["technical_skills"],
            "programming_languages": base["programming_languages"],
            "frameworks_libraries": base["frameworks_libraries"],
            "database_skills": base["database_skills"],
            "soft_skills": base["soft_skills"],
            "missing_recommended": missing_rec[:10],
        }

    ai_cats = ai_result.get("categorized_skills") or {}

    def _merge_list(a, b, limit=18):
        out, seen = [], set()
        for item in list(a or []) + list(b or []):
            s = str(item or "").strip()
            if not s or s.lower() in seen:
                continue
            seen.add(s.lower())
            out.append(s)
            if len(out) >= limit:
                break
        return out

    return {
        "technical_skills": _merge_list(base["technical_skills"], ai_cats.get("technical_skills")),
        "programming_languages": _merge_list(base["programming_languages"], ai_cats.get("programming_languages")),
        "frameworks_libraries": _merge_list(base["frameworks_libraries"], ai_cats.get("frameworks_libraries")),
        "database_skills": _merge_list(base["database_skills"], ai_cats.get("database_skills")),
        "soft_skills": _merge_list(base["soft_skills"], ai_cats.get("soft_skills")),
        "missing_recommended": _merge_list(ai_cats.get("missing_recommended"), missing_rec, limit=10),
    }


@resume_bp.route("/api/upload-resume", methods=["POST"])
@resume_bp.route("/api/analyze-resume", methods=["POST"])
def upload_and_analyze():
    uid = _get_verified_user_id()
    if not uid:
        return _error("Please log in to analyze your resume.", 401)
    # 1. Validate the request ------------------------------------------------
    if "resume" not in request.files:
        return _error("No resume file received.")

    file = request.files["resume"]
    if not file.filename:
        return _error("Please select a resume.")
    if not _allowed(file.filename):
        return _error("Only PDF, DOC, and DOCX files are allowed.")

    original_name = secure_filename(file.filename)
    if not original_name or "." not in original_name:
        return _error("Invalid filename.")

    # 2. Save with a random name so files can never overwrite each other ------
    extension = original_name.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{extension}"
    save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], unique_name)
    file.save(save_path)

    file_size = os.path.getsize(save_path)
    if file_size == 0:
        os.remove(save_path)
        return _error("The uploaded file is empty.")

    # 3. Extract text, parse, score, recommend, enhance with Gemini ----------
    try:
        text = extract_text(save_path)
        info = parse_resume(text)
        analysis = analyze(info)
        baseline_jobs = recommend(info, limit=5)
    except ResumeReadError as err:
        if os.path.exists(save_path):
            os.remove(save_path)
        return _error(str(err), 422)
    except Exception:
        current_app.logger.exception("Resume analysis failed")
        if os.path.exists(save_path):
            os.remove(save_path)
        return _error("Something went wrong while analyzing the resume.", 500)

    # AI enhancement (runs safely server-side; falls back honestly if unavailable)
    ai_result, ai_meta = analyze_with_gemini(info, analysis, baseline_jobs)
    fallback_improvements, fallback_recs = build_fallback_improvements(info, analysis, baseline_jobs)

    if ai_result:
        jobs = ai_result.get("job_roles") or baseline_jobs
        if ai_result.get("score_explanation"):
            analysis["evaluation"] = ai_result["score_explanation"]
        ai_imp = ai_result.get("improvements") or {}
        improvements = {
            "missing_information": ai_imp.get("missing_information") or fallback_improvements["missing_information"],
            "weak_sentences": ai_imp.get("weak_sentences") or [],
            "grammar_suggestions": ai_imp.get("grammar_suggestions") or [],
            "formatting_problems": ai_imp.get("formatting_problems") or fallback_improvements["formatting_problems"],
            "missing_keywords": ai_imp.get("missing_keywords") or fallback_improvements["missing_keywords"],
            "actionable_improvements": ai_imp.get("actionable_improvements") or fallback_improvements["actionable_improvements"],
        }
        recommendations = ai_result.get("ai_recommendations") or fallback_recs
    else:
        jobs = baseline_jobs
        improvements = fallback_improvements
        recommendations = fallback_recs

    skills_analysis = _merge_skills_analysis(info, jobs, ai_result)

    # 4. Persist parsed context for the user profile (AI Interview & Dashboard)
    saved_to_profile = _save_resume_for_user(uid, original_name, info, analysis, jobs)

    # 5. Return structured JSON ---------------------------------------------
    return jsonify({
        "status": "success",
        "message": (
            "Resume analyzed with Gemini AI!"
            if ai_meta["powered"]
            else "Resume analyzed successfully (rule-based mode)."
        ),
        "original_filename": original_name,
        "file_size": file_size,
        "file_format": extension.upper(),
        "saved_filename": unique_name,
        "saved_to_profile": saved_to_profile,
        "ai": ai_meta,
        "candidate": {
            "name": info["name"],
            "email": info["email"],
            "phone": info["phone"],
            "linkedin": info["linkedin"],
            "github": info["github"],
            "summary": info["summary"],
            "skills": info["skills"],
            "soft_skills": info["soft_skills"],
            "education": info["education"][:6],
            "experience": info["experience"][:12],
            "projects": info["projects"][:12],
            "certifications": info["certifications"][:10],
            "achievements": info["achievements"][:8],
            "projects_found": info["project_count"],
            "certifications_found": len(info["certifications"]),
            "word_count": info["word_count"],
        },
        "skills_analysis": skills_analysis,
        "analysis": analysis,
        "jobs": jobs[:5],
        "improvements": improvements,
        "recommendations": recommendations,
    }), 200


@resume_bp.route("/api/resume/report-pdf", methods=["POST"])
def download_report_pdf():
    """Generate and return a downloadable PDF analysis report."""
    if not _get_verified_user_id():
        return _error("Please log in to download your resume report.", 401)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("analysis"), dict):
        return _error("Please analyze a resume first before downloading the report.", 400)
    try:
        pdf_bytes = build_report_pdf(payload)
    except Exception:
        current_app.logger.exception("Failed to generate resume analysis PDF report")
        return _error("Could not generate PDF report. Please try again.", 500)

    base = secure_filename(str(payload.get("original_filename") or "resume").rsplit(".", 1)[0]) or "resume"
    download_name = f"CareerGenie_Analysis_{base}.pdf"
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )


@resume_bp.route("/api/resume/latest", methods=["GET"])
def latest_resume():
    """Return the authenticated user's most recently analyzed resume summary."""
    uid = _get_verified_user_id()
    if not uid:
        return _error("Please log in to access your saved resume.", 401)
    try:
        from interview_agent.routes import manager
        rec = manager().store.get_resume(uid)
    except Exception:
        log.exception("Failed to read latest resume for user %s", uid)
        return _error("Could not retrieve saved resume.", 500)
    if not rec:
        return jsonify({"status": "success", "resume": None}), 200
    return jsonify({
        "status": "success",
        "resume": {
            "original_filename": rec["original_filename"],
            "candidate_name": rec["candidate_name"],
            "skills": rec["skills"],
            "projects_count": len(rec["projects"]),
            "experience_count": len(rec["experience"]),
            "education": rec["education"][:3],
            "ats_score": rec["ats_score"],
            "rating": rec["rating"],
            "recommended_roles": rec["recommended_roles"],
            "updated_at": rec["updated_at"],
        },
    }), 200


@resume_bp.route("/api/resume/history", methods=["GET"])
def resume_history():
    """Return all previous resume_analysis records for the authenticated user."""
    uid = _get_verified_user_id()
    int_uid = cg_db.int_user_id(uid)
    if not uid:
        return _error("Please log in to view your resume history.", 401)
    if int_uid is None:
        return jsonify({"status": "success", "history": []}), 200
    try:
        with cg_db.get_conn() as conn:
            rows = cg_db.execute(
                conn,
                "SELECT id, resume_filename, ats_score, resume_rating, analysis_feedback, uploaded_at "
                "FROM resume_analysis WHERE user_id = ? ORDER BY uploaded_at DESC, id DESC LIMIT 30",
                (int_uid,),
                fetch="all",
            )
    except Exception:
        log.exception("Failed to read resume_analysis history for user %s", uid)
        return _error("Could not load resume history.", 500)

    history = []
    for r in rows:
        fb_raw = r.get("analysis_feedback") or ""
        try:
            fb = json.loads(fb_raw) if fb_raw.strip().startswith("{") else {"evaluation": fb_raw}
        except Exception:
            fb = {"evaluation": fb_raw}
        ts = r.get("uploaded_at")
        history.append({
            "id": int(r["id"]),
            "resume_filename": r["resume_filename"],
            "ats_score": int(r["ats_score"]),
            "resume_rating": r["resume_rating"] or "",
            "feedback": fb,
            "uploaded_at": ts.isoformat() if hasattr(ts, "isoformat") else str(ts or ""),
        })
    resp = jsonify({"status": "success", "history": history})
    resp.headers["Cache-Control"] = "no-store"
    return resp, 200
