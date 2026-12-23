"""
gemini_resume_analyzer.py
-------------------------
Uses the existing server-side Gemini REST client (interview_agent.gemini_client)
to enrich a parsed resume with AI-powered:
  - ATS score explanation
  - Categorized skills + missing recommended skills
  - Up to 5 tailored job role predictions
  - Weak sentences & grammar suggestions (original -> improved)
  - Missing information, formatting issues, missing keywords, actionable improvements
  - Practical ATS & career recommendations

Never exposes GEMINI_API_KEY to the browser. Never invents missing resume details.
If Gemini is unavailable, returns a clear warning while callers use deterministic
rule-based output honestly (ai.powered = False).
"""

import logging
import os

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are CareerGenie AI, a strict senior technical recruiter and ATS resume engineer.
Analyze ONLY the resume text actually provided by the user.
CRITICAL RULES:
1. NEVER invent, guess, or fabricate a candidate name, email, phone number, company, degree, project, skill, or certification that is not present in the resume text.
2. Return ONLY valid JSON matching the exact schema requested.
3. For weak_sentences and grammar_suggestions, quote real text verbatim from the resume in "original" and provide a stronger, concrete rewrite in "improved" (do not invent fake metrics unless using a placeholder like [X%]).
4. Be concise, honest, specific, and practical for ATS compatibility.
5. Predict up to 5 realistic job roles based strictly on the skills, education, and projects present in the resume."""


def _clean_str_list(items, limit=12, max_len=240):
    if not isinstance(items, list):
        return []
    out, seen = [], set()
    for item in items:
        s = str(item or "").strip()
        if not s:
            continue
        s = s[:max_len]
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
        if len(out) >= limit:
            break
    return out


def _clean_rewrite_list(items, limit=6):
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        orig = str(item.get("original") or "").strip()[:400]
        impr = str(item.get("improved") or "").strip()[:400]
        reason = str(item.get("reason") or "").strip()[:240]
        if orig and impr and orig != impr:
            out.append({"original": orig, "improved": impr, "reason": reason})
        if len(out) >= limit:
            break
    return out


def _clean_roles(items, limit=5):
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()[:80]
        if not title:
            continue
        try:
            match = int(round(float(item.get("match", 0))))
        except (TypeError, ValueError):
            match = 0
        match = max(0, min(100, match))
        why = str(item.get("why") or "").strip()[:360]
        req = _clean_str_list(item.get("required_skills"), limit=8, max_len=50)
        matched = _clean_str_list(item.get("matched_skills"), limit=10, max_len=50)
        missing = _clean_str_list(item.get("missing_skills"), limit=8, max_len=50)
        learn = _clean_str_list(item.get("skills_to_learn") or missing, limit=5, max_len=50)
        out.append({
            "title": title,
            "match": match,
            "why": why,
            "required_skills": req,
            "matched_skills": matched,
            "missing_skills": missing,
            "skills_to_learn": learn,
        })
        if len(out) >= limit:
            break
    out.sort(key=lambda r: r["match"], reverse=True)
    return out


def build_fallback_improvements(info, analysis, jobs):
    """Deterministic, evidence-based improvements when Gemini is unavailable."""
    missing_info = []
    if not info.get("name"):
        missing_info.append("Full name could not be detected clearly at the top of the resume.")
    if not info.get("email"):
        missing_info.append("Email address is missing.")
    if not info.get("phone"):
        missing_info.append("Phone number is missing.")
    if not (info.get("linkedin") or info.get("github")):
        missing_info.append("No LinkedIn or GitHub profile link found.")
    if not info.get("summary"):
        missing_info.append("Professional summary / objective section is missing.")
    if not info.get("education"):
        missing_info.append("Education section is missing.")
    if not info.get("experience"):
        missing_info.append("Work experience or internship section is missing.")
    if not info.get("projects"):
        missing_info.append("Projects section is missing.")
    if not info.get("certifications"):
        missing_info.append("Certifications / courses section is missing.")

    formatting = []
    if info.get("word_count", 0) < 150:
        formatting.append(f"Resume is very short ({info['word_count']} words). Aim for 250–900 words.")
    elif info.get("word_count", 0) > 1200:
        formatting.append(f"Resume is quite long ({info['word_count']} words). Condense to 1–2 pages (250–900 words).")
    if info.get("bullet_count", 0) < 3:
        formatting.append("Use concise bullet points under experience and projects so ATS and recruiters can scan quickly.")
    if len(info.get("sections_found", [])) < 4:
        formatting.append("Use standard section headings: Summary, Education, Skills, Experience, Projects, Certifications.")

    missing_keywords = []
    if jobs:
        seen = set()
        for role in jobs[:2]:
            for sk in role.get("missing_skills", []):
                if sk.lower() not in seen:
                    seen.add(sk.lower())
                    missing_keywords.append(sk)

    actionable = [c["fix"] for c in analysis.get("corrections", []) if c.get("fix")]

    recommendations = []
    if missing_keywords:
        recommendations.append(
            f"Add genuine experience or projects showcasing high-impact keywords for your target role: {', '.join(missing_keywords[:5])}."
        )
    if info.get("metric_count", 0) < 3:
        recommendations.append(
            "Quantify results in project and experience bullets (e.g., users served, records processed, latency or accuracy improved)."
        )
    recommendations.append(
        "Keep formatting ATS-safe: single-column layout, standard fonts, plain-text contact details, and consistent bullet verbs."
    )
    recommendations.append(
        "Tailor your summary and Technical Skills order to match the exact job description before each application."
    )
    if not (info.get("linkedin") or info.get("github")):
        recommendations.append("Include active GitHub and LinkedIn URLs so recruiters can verify your projects.")

    return {
        "missing_information": missing_info,
        "weak_sentences": [],
        "grammar_suggestions": [],
        "formatting_problems": formatting,
        "missing_keywords": missing_keywords[:10],
        "actionable_improvements": actionable[:8],
    }, recommendations[:6]


def _build_prompt(info, analysis, baseline_roles):
    raw_excerpt = (info.get("raw_text") or "")[:9000]
    role_hints = [
        {"title": r["title"], "match": r["match"], "missing": r["missing_skills"]}
        for r in (baseline_roles or [])
    ]
    return f"""Analyze the following resume text and return ONE JSON object with this exact schema:
{{
  "score_explanation": "2 clear sentences explaining why the resume earned an estimated ATS score of {analysis['score']}/100 ({analysis['rating']}).",
  "categorized_skills": {{
    "technical_skills": ["..."],
    "programming_languages": ["..."],
    "frameworks_libraries": ["..."],
    "database_skills": ["..."],
    "soft_skills": ["..."],
    "missing_recommended": ["skills missing from resume that matter for the top predicted role"]
  }},
  "job_roles": [
    {{
      "title": "Job role title",
      "match": 78,
      "why": "Evidence-based explanation referencing skills/projects from the resume",
      "required_skills": ["..."],
      "matched_skills": ["..."],
      "missing_skills": ["..."],
      "skills_to_learn": ["..."]
    }}
  ],
  "improvements": {{
    "missing_information": ["missing resume fields or sections"],
    "weak_sentences": [
      {{"original": "verbatim weak bullet/sentence from resume", "improved": "stronger rewritten version", "reason": "brief reason"}}
    ],
    "grammar_suggestions": [
      {{"original": "verbatim line with grammar/phrasing issue", "improved": "corrected version", "reason": "brief reason"}}
    ],
    "formatting_problems": ["formatting or structure issues observed"],
    "missing_keywords": ["important ATS keywords missing for the top role"],
    "actionable_improvements": ["concrete steps to improve the resume"]
  }},
  "ai_recommendations": ["5 to 7 practical suggestions to improve ATS compatibility and interview readiness"]
}}

Baseline extracted info (verify against text; do NOT invent missing items):
- Name: {info.get('name') or 'not detected'}
- Email: {info.get('email') or 'not detected'}
- Phone: {info.get('phone') or 'not detected'}
- Word count: {info.get('word_count', 0)}
- Baseline score breakdown: {analysis.get('breakdown')}
- Baseline role hints: {role_hints}

<resume_text>
{raw_excerpt}
</resume_text>"""


def analyze_with_gemini(info, analysis, baseline_roles):
    """Run Gemini analysis and return (result_dict_or_None, meta_dict)."""
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        return None, {
            "powered": False,
            "provider": "rule-based",
            "model": "",
            "warning": "GEMINI_API_KEY is not configured in .env. Showing deterministic rule-based analysis.",
        }

    try:
        from interview_agent import gemini_client
        from interview_agent.config import CFG
    except Exception:
        return None, {
            "powered": False,
            "provider": "rule-based",
            "model": "",
            "warning": "Gemini client module is unavailable. Showing rule-based analysis.",
        }

    try:
        raw = gemini_client.generate_json(
            SYSTEM_PROMPT,
            _build_prompt(info, analysis, baseline_roles),
            temperature=0.3,
            retries=1,
        )
        if not isinstance(raw, dict):
            raise ValueError("Gemini did not return a JSON object.")
    except Exception as exc:
        msg = str(exc) or "Gemini request failed."
        # Safety: ensure key never leaks into warning
        msg = msg.replace(key, "[REDACTED]")
        log.warning("Gemini resume analysis unavailable: %s", msg)
        return None, {
            "powered": False,
            "provider": "rule-based",
            "model": "",
            "warning": f"AI enhancement temporarily unavailable ({msg}). Showing verified rule-based analysis.",
        }

    cats_raw = raw.get("categorized_skills") if isinstance(raw.get("categorized_skills"), dict) else {}
    imp_raw = raw.get("improvements") if isinstance(raw.get("improvements"), dict) else {}

    cleaned = {
        "score_explanation": str(raw.get("score_explanation") or "").strip()[:450],
        "categorized_skills": {
            "technical_skills": _clean_str_list(cats_raw.get("technical_skills"), limit=18, max_len=50),
            "programming_languages": _clean_str_list(cats_raw.get("programming_languages"), limit=15, max_len=40),
            "frameworks_libraries": _clean_str_list(cats_raw.get("frameworks_libraries"), limit=18, max_len=50),
            "database_skills": _clean_str_list(cats_raw.get("database_skills"), limit=12, max_len=40),
            "soft_skills": _clean_str_list(cats_raw.get("soft_skills"), limit=12, max_len=40),
            "missing_recommended": _clean_str_list(cats_raw.get("missing_recommended"), limit=10, max_len=50),
        },
        "job_roles": _clean_roles(raw.get("job_roles"), limit=5),
        "improvements": {
            "missing_information": _clean_str_list(imp_raw.get("missing_information"), limit=10, max_len=240),
            "weak_sentences": _clean_rewrite_list(imp_raw.get("weak_sentences"), limit=6),
            "grammar_suggestions": _clean_rewrite_list(imp_raw.get("grammar_suggestions"), limit=6),
            "formatting_problems": _clean_str_list(imp_raw.get("formatting_problems"), limit=8, max_len=240),
            "missing_keywords": _clean_str_list(imp_raw.get("missing_keywords"), limit=12, max_len=60),
            "actionable_improvements": _clean_str_list(imp_raw.get("actionable_improvements"), limit=10, max_len=280),
        },
        "ai_recommendations": _clean_str_list(raw.get("ai_recommendations"), limit=8, max_len=280),
    }

    return cleaned, {
        "powered": True,
        "provider": "gemini",
        "model": CFG.gemini_model,
        "warning": "",
    }
