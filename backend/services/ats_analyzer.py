"""
ats_analyzer.py
---------------
Step 2: calculate an *estimated* ATS compatibility score (0-100) from the
information extracted by resume_parser.py.

The score is NOT random and NOT from a real employer's ATS. It is the sum of
clearly defined rules (see SCORING_RULES below), so the same resume always
gets the same score.

Maximum points per category (total = 100):

    Contact information ........ 10
    Structure & formatting ..... 15
    Skills ..................... 20
    Education .................. 10
    Work experience ............ 15
    Projects ................... 15
    Keywords & achievements .... 10
    Certifications .............  5
"""

import re

SCORING_RULES = {
    "contact": 10,
    "structure": 15,
    "skills": 20,
    "education": 10,
    "experience": 15,
    "projects": 15,
    "keywords": 10,
    "certifications": 5,
}

ACTION_VERBS = [
    "developed", "built", "designed", "implemented", "created", "analyzed", "analysed",
    "managed", "led", "improved", "optimized", "optimised", "automated", "integrated",
    "deployed", "tested", "collaborated", "organized", "organised", "achieved",
    "engineered", "launched", "reduced", "increased", "trained", "visualized",
    "cleaned", "performed", "configured", "maintained", "researched", "coordinated",
]

DISCLAIMER = (
    "This is an estimated ATS compatibility score calculated from fixed rules "
    "(contact info, structure, skills, education, experience, projects, keywords "
    "and certifications). It is not a score from any particular employer's ATS."
)


def _rating(score):
    if score >= 80:
        return "Excellent"
    if score >= 60:
        return "Good"
    if score >= 40:
        return "Needs Improvement"
    return "Poor"


def _color(score):
    """Colour used by the circular meter and progress bars."""
    if score >= 80:
        return "#36dc91"   # green
    if score >= 60:
        return "#2563eb"   # CareerGenie blue
    if score >= 40:
        return "#ffd23f"   # amber
    return "#ff5252"       # red


def _scale(value, full_at, max_points):
    """Give max_points when value >= full_at, otherwise a proportional share."""
    if full_at <= 0:
        return 0
    return round(min(value / full_at, 1.0) * max_points, 1)


# ---------------------------------------------------------------------------
# Individual category scorers. Each returns (points, notes_for_strengths, notes_for_missing)
# ---------------------------------------------------------------------------

def _score_contact(info):
    pts = 0
    strengths, missing = [], []
    if info["name"]:
        pts += 2
    else:
        missing.append("Your full name could not be detected at the top of the resume.")
    if info["email"]:
        pts += 3
        strengths.append("Email address is present.")
    else:
        missing.append("Email address is missing.")
    if info["phone"]:
        pts += 3
        strengths.append("Phone number is present.")
    else:
        missing.append("Phone number is missing.")
    if info["linkedin"] or info["github"]:
        pts += 2
        strengths.append("Professional profile link (LinkedIn/GitHub) is included.")
    else:
        missing.append("No LinkedIn or GitHub link found.")
    return pts, strengths, missing


def _score_structure(info):
    pts = 0
    strengths, missing = [], []
    found = set(info["sections_found"])

    # 1 point for each key section (max 6): summary, education, skills, experience/internship, projects, certs/achievements
    key_groups = [
        {"summary"}, {"education"}, {"skills"}, {"experience"}, {"projects"},
        {"certifications", "achievements"},
    ]
    present = sum(1 for g in key_groups if g & found)
    pts += present
    if present >= 5:
        strengths.append("Resume has clear, standard section headings.")
    elif present <= 3:
        missing.append("Several standard sections are missing, so ATS parsers may not recognise your content.")

    # Length: 1-2 pages is roughly 250-900 words (5 pts)
    words = info["word_count"]
    if 250 <= words <= 900:
        pts += 5
        strengths.append("Resume length is in the ideal range.")
    elif 150 <= words < 250 or 900 < words <= 1200:
        pts += 3
        missing.append("Resume length is slightly outside the ideal 250-900 words.")
    else:
        pts += 1
        missing.append("Resume is much too short or too long for ATS and recruiters.")

    # Bullet points make text scannable (4 pts)
    if info["bullet_count"] >= 8:
        pts += 4
        strengths.append("Bullet points are used, which keeps the resume easy to scan.")
    elif info["bullet_count"] >= 3:
        pts += 2
    else:
        missing.append("Few or no bullet points detected.")
    return min(pts, SCORING_RULES["structure"]), strengths, missing


def _score_skills(info):
    n = len(info["skills"])
    pts = _scale(n, 12, SCORING_RULES["skills"])
    strengths, missing = [], []
    if n >= 12:
        strengths.append(f"{n} technical skills detected, a strong skills section.")
    elif n >= 6:
        strengths.append(f"{n} technical skills detected.")
        missing.append("Adding more relevant tools and technologies would raise keyword coverage.")
    else:
        missing.append("Very few technical skills were detected.")
    return pts, strengths, missing


def _score_education(info):
    pts = 0
    strengths, missing = [], []
    if info["education"]:
        pts += 4
        if info["has_degree"]:
            pts += 4
            strengths.append("Education section with a degree is present.")
        else:
            missing.append("Education section found but no degree name was detected.")
        text = " ".join(info["education"])
        if re.search(r"(19|20)\d{2}", text):
            pts += 2
        else:
            missing.append("Education has no graduation year or duration.")
    else:
        missing.append("No Education section found.")
    return pts, strengths, missing


def _score_experience(info):
    strengths, missing = [], []
    lines = info["experience"]
    if not lines:
        missing.append("No work experience or internship section found.")
        return 0, strengths, missing
    pts = _scale(len(lines), 6, 10)
    text = " ".join(lines).lower()
    if re.search(r"(19|20)\d{2}", text):
        pts += 2
    else:
        missing.append("Experience entries have no dates.")
    verbs = sum(1 for v in ACTION_VERBS if v in text)
    pts += _scale(verbs, 3, 3)
    strengths.append("Work experience / internship section is present.")
    return min(round(pts, 1), SCORING_RULES["experience"]), strengths, missing


def _score_projects(info):
    strengths, missing = [], []
    lines = info["projects"]
    if not lines:
        missing.append("No Projects section found.")
        return 0, strengths, missing
    pts = _scale(info["project_count"], 3, 6)
    pts += _scale(len(lines), 9, 6)
    text = " ".join(lines).lower()
    tech_hits = sum(1 for s in info["skills"] if s in text)
    pts += _scale(tech_hits, 3, 3)
    if info["project_count"] >= 2:
        strengths.append(f"{info['project_count']} projects are listed.")
    if tech_hits >= 3:
        strengths.append("Projects mention the technologies used.")
    return min(round(pts, 1), SCORING_RULES["projects"]), strengths, missing


def _score_keywords(info):
    strengths, missing = [], []
    text = info["raw_text"].lower()
    verbs = sum(1 for v in ACTION_VERBS if re.search(r"\b" + v + r"\b", text))
    pts = _scale(verbs, 8, 5)
    pts += _scale(info["metric_count"], 3, 5)
    if verbs >= 8:
        strengths.append("Strong action verbs are used to describe your work.")
    else:
        missing.append("Few action verbs (e.g. built, developed, analysed) were found.")
    if info["metric_count"] >= 3:
        strengths.append("Measurable results (numbers/percentages) are included.")
    else:
        missing.append("Very few numbers or measurable results were found.")
    return round(pts, 1), strengths, missing


def _score_certifications(info):
    strengths, missing = [], []
    n = len(info["certifications"]) + (1 if info["achievements"] else 0)
    pts = _scale(n, 2, SCORING_RULES["certifications"])
    if info["certifications"]:
        strengths.append("Certifications are listed.")
    else:
        missing.append("No certifications section found.")
    return pts, strengths, missing


# ---------------------------------------------------------------------------
# Corrections: what is wrong, why it matters, how to fix. Only added when needed.
# ---------------------------------------------------------------------------

def build_corrections(info):
    fixes = []

    def add(title, problem, why, fix, severity="medium"):
        fixes.append({"title": title, "problem": problem, "why": why, "fix": fix,
                      "severity": severity})

    if not info["email"] or not info["phone"]:
        gone = " and ".join(x for x, v in (("email", info["email"]), ("phone number", info["phone"])) if not v)
        add("Missing contact details",
            f"Your {gone} could not be found.",
            "Recruiters and ATS software use these fields to contact and register you.",
            "Add them in plain text at the top of the resume, not inside an image or header box.",
            "high")

    if not (info["linkedin"] or info["github"]):
        add("No profile links",
            "No LinkedIn or GitHub link was found.",
            "Links let recruiters verify your work, which matters a lot for technical roles.",
            "Add your GitHub (and LinkedIn) URL next to your contact details.", "low")

    if len(info["skills"]) < 6:
        add("Too few technical skills",
            f"Only {len(info['skills'])} technical skills were detected.",
            "ATS software matches your skills against the job description keywords.",
            "Create a 'Technical Skills' section grouped by Languages, Databases, Tools and "
            "list every technology you have genuinely used.", "high")

    if not info["summary"] or len(info["summary"].split()) < 15:
        why_text = "A summary is the first thing recruiters read and a good place for target-role keywords."
        if not info["summary"]:
            add("Missing resume summary", "No summary or objective section was found.",
                why_text,
                "Add 2-3 lines: your degree, your strongest skills and the role you are targeting.")
        else:
            add("Weak resume summary", "Your summary is very short.", why_text,
                "Expand it to 2-3 lines mentioning your degree, top skills and target role.", "low")

    if not info["projects"]:
        add("Missing projects",
            "No Projects section was found.",
            "For students and freshers, projects are the main proof of practical skill.",
            "Add 2-3 projects, each with a title, the technologies used and 2 bullet points "
            "describing what you built.", "high")
    else:
        proj_text = " ".join(info["projects"]).lower()
        if len(info["projects"]) < 6:
            add("Projects need more detail",
                "Your project descriptions are very brief.",
                "Short descriptions do not show what you actually did or which skills you used.",
                "For each project write: what it does, the tech stack, and your own contribution "
                "(e.g. 'Built a Flask REST API with MySQL storing user results').")
        if not any(s in proj_text for s in info["skills"]):
            add("Projects do not mention technologies",
                "No known technologies were found in the project descriptions.",
                "ATS keyword matching often looks inside the project section.",
                "Add a 'Tech Stack:' line under every project.", "medium")

    if not info["experience"]:
        add("No experience or internship section",
            "No work experience, internship or training entries were found.",
            "Even small experiences show initiative and teamwork.",
            "If you have none, add internships, freelance work, hackathons or open-source "
            "contributions, or keep projects as the main section.", "low")
    else:
        exp_text = " ".join(info["experience"]).lower()
        if sum(1 for v in ACTION_VERBS if v in exp_text) < 2:
            add("Experience descriptions are weak",
                "Experience bullets do not start with strong action verbs.",
                "Action verbs make your contribution clear and are common ATS keywords.",
                "Start each bullet with a verb such as Developed, Built, Automated or Analysed.")

    if info["metric_count"] < 2:
        add("No measurable achievements",
            "Very few numbers or percentages were found.",
            "Numbers prove impact and make your bullets stand out.",
            "Add figures where true, e.g. 'processed 5,000+ records' or 'reduced load time by 30%'.")

    if not info["education"]:
        add("Missing education details", "No Education section was found.",
            "Education is a basic ATS filter for most roles.",
            "Add degree, college/university, and years of study (and CGPA/SGPA if good).", "high")

    if not info["certifications"]:
        add("No certifications",
            "No certifications or courses were found.",
            "Certifications show self-driven learning and add keywords.",
            "List relevant courses (Coursera, NPTEL, Google, Microsoft, etc.) with the year.", "low")

    if info["word_count"] < 150 or info["word_count"] > 1200:
        add("Resume length",
            f"The resume has about {info['word_count']} words.",
            "Resumes that are too short lack keywords; too long ones are skimmed or truncated.",
            "Aim for 1-2 pages (about 250-900 words).", "medium")

    if info["bullet_count"] < 3:
        add("Poor formatting for scanning",
            "Few or no bullet points were detected.",
            "Bullets help both ATS parsers and recruiters read quickly.",
            "Write achievements as short bullet points instead of long paragraphs.", "medium")

    order = {"high": 0, "medium": 1, "low": 2}
    fixes.sort(key=lambda f: order[f["severity"]])
    return fixes


# ---------------------------------------------------------------------------
# Main function used by the route
# ---------------------------------------------------------------------------

def analyze(info):
    scorers = {
        "contact": _score_contact,
        "structure": _score_structure,
        "skills": _score_skills,
        "education": _score_education,
        "experience": _score_experience,
        "projects": _score_projects,
        "keywords": _score_keywords,
        "certifications": _score_certifications,
    }

    points, strengths, missing = {}, [], []
    for name, func in scorers.items():
        p, s, m = func(info)
        points[name] = min(p, SCORING_RULES[name])
        strengths.extend(s)
        missing.extend(m)

    total = int(round(sum(points.values())))
    total = max(0, min(100, total))

    def pct(*names):
        got = sum(points[n] for n in names)
        mx = sum(SCORING_RULES[n] for n in names)
        return int(round(got / mx * 100))

    # 6 required breakdown categories for the dashboard
    bars = {
        "Skills Relevance": pct("skills"),
        "Education": pct("education"),
        "Work Experience": pct("experience"),
        "Projects": pct("projects"),
        "Resume Formatting": pct("structure", "contact"),
        "Keywords & ATS Compatibility": pct("keywords", "certifications"),
    }

    rating = _rating(total)
    if total >= 80:
        evaluation = (f"Excellent ATS readiness ({rating}). Your resume is well structured, "
                      "keyword-rich, and ready for top applications with minor polish.")
    elif total >= 60:
        evaluation = (f"Good foundation ({rating}). Targeted keyword, project, and phrasing "
                      "improvements can push your score into the Excellent tier.")
    elif total >= 40:
        evaluation = (f"Your resume needs improvement ({rating}). Important sections, metrics, "
                      "or role-specific keywords are missing and may limit ATS ranking.")
    else:
        evaluation = ("Your resume has critical gaps (Poor) that will likely block ATS parsing. "
                      "Start with the high-priority improvements below.")

    return {
        "score": total,
        "rating": rating,
        "color": _color(total),
        "evaluation": evaluation,
        "disclaimer": DISCLAIMER,
        "breakdown": bars,
        "points": {k: {"earned": round(points[k], 1), "max": SCORING_RULES[k]} for k in points},
        "strengths": strengths,
        "missing": missing,
        "corrections": build_corrections(info),
    }
