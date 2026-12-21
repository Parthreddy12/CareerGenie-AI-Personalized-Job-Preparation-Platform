"""
job_recommender.py
------------------
Step 3: recommend suitable job ROLES (career suggestions, not live vacancies)
by comparing the skills found in the resume with the skills each role needs.

Match % = weighted share of the role's skills that the resume already has.
Core skills count double. A small bonus is added when the education or
projects clearly relate to the role.
"""

# Each role: core skills (must-have), extra skills (nice-to-have), learn (what to study next),
# and hint words used to look for related projects/education.
ROLES = [
    {
        "title": "Data Analyst",
        "core": ["sql", "excel", "python", "pandas"],
        "extra": ["numpy", "matplotlib", "power bi", "tableau", "statistics",
                  "data visualization", "data cleaning"],
        "learn": ["power bi", "tableau", "statistics"],
        "hints": ["data", "analysis", "analytics", "dashboard", "visualization"],
    },
    {
        "title": "Python Developer",
        "core": ["python", "git", "sql"],
        "extra": ["flask", "django", "fastapi", "rest api", "mysql", "postgresql",
                  "oop", "docker", "data structures"],
        "learn": ["django", "fastapi", "docker"],
        "hints": ["python", "backend", "api", "flask", "django"],
    },
    {
        "title": "Junior Web Developer",
        "core": ["html", "css", "javascript"],
        "extra": ["react", "bootstrap", "git", "node.js", "flask", "rest api", "mysql",
                  "tailwind"],
        "learn": ["react", "node.js", "git"],
        "hints": ["website", "web", "frontend", "portfolio", "responsive"],
    },
    {
        "title": "Software Developer",
        "core": ["java", "data structures", "oop", "git"],
        "extra": ["c++", "python", "sql", "algorithms", "mysql", "rest api", "linux"],
        "learn": ["algorithms", "rest api", "linux"],
        "hints": ["application", "software", "system", "management system"],
    },
    {
        "title": "SQL Developer",
        "core": ["sql", "mysql"],
        "extra": ["postgresql", "oracle", "sqlite", "excel", "python", "data analysis",
                  "mongodb"],
        "learn": ["postgresql", "oracle", "data analysis"],
        "hints": ["database", "query", "sql"],
    },
    {
        "title": "Machine Learning Intern",
        "core": ["python", "machine learning", "pandas", "numpy"],
        "extra": ["scikit-learn", "matplotlib", "tensorflow", "pytorch", "statistics",
                  "jupyter", "deep learning"],
        "learn": ["scikit-learn", "tensorflow", "statistics"],
        "hints": ["model", "prediction", "classification", "machine learning", "ml"],
    },
    {
        "title": "AI/ML Intern",
        "core": ["python", "machine learning", "deep learning"],
        "extra": ["tensorflow", "pytorch", "keras", "nlp", "opencv", "numpy", "pandas",
                  "scikit-learn"],
        "learn": ["pytorch", "nlp", "opencv"],
        "hints": ["ai", "neural", "nlp", "gemini", "chatbot", "deep learning"],
    },
    {
        "title": "Cybersecurity Analyst (Entry Level)",
        "core": ["linux", "networking", "cybersecurity"],
        "extra": ["python", "ethical hacking", "bash", "git", "sql"],
        "learn": ["networking", "linux", "ethical hacking"],
        "hints": ["security", "hacking", "vulnerability", "network", "penetration"],
    },
    {
        "title": "Backend Developer",
        "core": ["sql", "rest api"],
        "extra": ["python", "flask", "django", "node.js", "java", "mysql", "mongodb",
                  "docker", "git", "postgresql"],
        "learn": ["docker", "django", "postgresql"],
        "hints": ["backend", "api", "server", "database"],
    },
]


def _education_bonus(info):
    text = " ".join(info["education"]).lower()
    if any(w in text for w in ("computer", "information technology", "bca", "mca",
                               "b.tech", "btech", "b.sc", "bsc", "software", "data science")):
        return 5
    return 0


def _project_bonus(info, hints):
    text = " ".join(info["projects"] + info["experience"]).lower()
    hits = sum(1 for h in hints if h in text)
    return min(hits * 3, 8)


def recommend(info, limit=5):
    """Return up to `limit` roles ranked by match percentage."""
    have = set(info["skills"])
    results = []

    for role in ROLES:
        core_have = [s for s in role["core"] if s in have]
        extra_have = [s for s in role["extra"] if s in have]
        core_missing = [s for s in role["core"] if s not in have]
        extra_missing = [s for s in role["extra"] if s not in have]

        # core skills are worth 2 points each, extra skills 1 point each
        max_points = len(role["core"]) * 2 + len(role["extra"])
        got = len(core_have) * 2 + len(extra_have)
        match = got / max_points * 85  # skills can give up to 85%
        match += _education_bonus(info) + _project_bonus(info, role["hints"])

        # Small bonus if the resume itself names this role (e.g. in the summary/objective)
        title_words = role["title"].lower().replace(" (entry level)", "")
        title_in_resume = title_words in info["raw_text"].lower()
        if title_in_resume:
            match += 6
        match = int(round(min(match, 98)))

        # Skip roles that share nothing with this resume.
        if not core_have and not extra_have:
            continue

        # Build a short, honest reason using real extracted data.
        reasons = []
        if core_have:
            reasons.append("you already have core skills like " + ", ".join(core_have[:4]))
        if extra_have:
            reasons.append("plus useful extras such as " + ", ".join(extra_have[:3]))
        if _project_bonus(info, role["hints"]) > 0:
            reasons.append("your projects/experience relate to this field")
        if _education_bonus(info):
            reasons.append("your education is relevant")
        if title_in_resume:
            reasons.append("your resume mentions this role directly")
        why = "Matches because " + "; ".join(reasons) + "."

        missing = core_missing + extra_missing[:3]
        learn = [s for s in role["learn"] if s not in have]

        results.append({
            "title": role["title"],
            "match": match,
            "why": why,
            "required_skills": role["core"],
            "matched_skills": core_have + extra_have,
            "missing_skills": missing,
            "skills_to_learn": learn[:3],
        })

    results.sort(key=lambda r: r["match"], reverse=True)
    # Only show roles that are a realistic fit.
    results = [r for r in results if r["match"] >= 25][:limit]
    return results
