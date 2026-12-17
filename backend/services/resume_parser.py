"""
resume_parser.py
----------------
Step 1 of the pipeline: turn an uploaded PDF/DOCX file into

  (a) plain text            -> extract_text()
  (b) structured information -> parse_resume()

Only free libraries are used (PyMuPDF / pdfplumber for PDF, python-docx for DOCX).
No AI API is needed.
"""

import re
from pathlib import Path


class ResumeReadError(Exception):
    """Raised when a resume cannot be read. The message is safe to show to the user."""


# ---------------------------------------------------------------------------
# 1. TEXT EXTRACTION
# ---------------------------------------------------------------------------

def _extract_pdf(path):
    text = ""
    # Try PyMuPDF first (fast), fall back to pdfplumber.
    try:
        try:
            import pymupdf as fitz  # newer PyMuPDF name
        except ImportError:
            import fitz  # older PyMuPDF name
        with fitz.open(path) as doc:
            text = "\n".join(page.get_text() for page in doc)
    except Exception:
        text = ""

    if not text.strip():
        try:
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                text = "\n".join((page.extract_text() or "") for page in pdf.pages)
        except Exception:
            text = ""
    return text


def _extract_docx(path):
    try:
        import docx
    except ImportError:
        raise ResumeReadError("DOCX support is not installed (pip install python-docx).")

    try:
        document = docx.Document(path)
    except Exception:
        raise ResumeReadError("This DOCX file is corrupted or not a valid Word document.")

    lines = [p.text for p in document.paragraphs]
    # Many resumes keep content inside tables, so read those too.
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                lines.extend(p.text for p in cell.paragraphs)
    return "\n".join(lines)


def extract_text(path):
    """Return the text inside a PDF or DOCX file, or raise ResumeReadError."""
    ext = Path(path).suffix.lower()

    if ext == ".pdf":
        # A real PDF starts with "%PDF". This catches renamed/corrupted files.
        with open(path, "rb") as f:
            if not f.read(5).startswith(b"%PDF"):
                raise ResumeReadError("This file is not a valid PDF (it may be corrupted or renamed).")
        text = _extract_pdf(path)
    elif ext == ".docx":
        text = _extract_docx(path)
    elif ext == ".doc":
        raise ResumeReadError("Old .doc files are not supported. Please save your resume as PDF or DOCX.")
    else:
        raise ResumeReadError("Only PDF and DOCX resumes are supported.")

    text = _clean_text(text)
    if len(text) < 40:
        raise ResumeReadError(
            "No readable text found. The file may be empty or a scanned image. "
            "Please upload a text-based PDF or DOCX."
        )
    return text


def _clean_text(text):
    text = text.replace("\x00", " ").replace("•", "•")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


# ---------------------------------------------------------------------------
# 2. STRUCTURED PARSING
# ---------------------------------------------------------------------------

# Words that start a resume section. Keys are our internal names.
SECTION_HEADINGS = {
    "summary": ["summary", "professional summary", "career objective", "objective",
                "profile", "about me", "about"],
    "education": ["education", "academic background", "academic qualifications",
                  "educational qualification", "qualifications"],
    "skills": ["skills", "technical skills", "key skills", "core competencies",
               "technologies", "skills & tools", "tools & technologies"],
    "experience": ["experience", "work experience", "professional experience",
                   "internship", "internships", "employment history", "work history"],
    "projects": ["projects", "academic projects", "personal projects", "project work",
                 "key projects"],
    "certifications": ["certifications", "certification", "certificates",
                       "courses", "licenses", "training"],
    "achievements": ["achievements", "awards", "accomplishments", "honors",
                     "honours", "awards & achievements", "extracurricular"],
}

# A master list of skills we look for (lowercase). Extend freely.
SKILL_KEYWORDS = [
    # programming languages
    "python", "java", "c", "c++", "c#", "javascript", "typescript", "php", "go", "kotlin",
    "swift", "r", "dart", "ruby", "rust", "matlab", "bash",
    # web
    "html", "css", "react", "angular", "vue", "node.js", "nodejs", "express", "flask",
    "django", "fastapi", "bootstrap", "tailwind", "rest api", "jquery", "next.js",
    # databases
    "sql", "mysql", "postgresql", "mongodb", "sqlite", "oracle", "firebase", "nosql",
    # data / ML
    "pandas", "numpy", "matplotlib", "seaborn", "scikit-learn", "sklearn", "tensorflow",
    "keras", "pytorch", "machine learning", "deep learning", "nlp", "opencv",
    "data analysis", "data visualization", "statistics", "excel", "power bi", "tableau",
    "data cleaning", "eda", "jupyter",
    # tools / other
    "git", "github", "docker", "linux", "aws", "azure", "gcp", "postman", "jira",
    "figma", "vs code", "oop", "data structures", "algorithms", "dsa", "agile",
    "networking", "cybersecurity", "ethical hacking", "api",
]

SOFT_SKILLS = ["communication", "teamwork", "leadership", "problem solving",
               "problem-solving", "time management", "adaptability", "critical thinking"]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-]?)?(?:\(?\d{3,5}\)?[\s\-]?)?\d{3,5}[\s\-]?\d{4,5}")
LINKEDIN_RE = re.compile(r"linkedin\.com/[A-Za-z0-9_\-/%.]+", re.I)
GITHUB_RE = re.compile(r"github\.com/[A-Za-z0-9_\-/.]+", re.I)


def _heading_key(line):
    """If this line looks like a section heading, return its internal name."""
    cleaned = re.sub(r"[^a-zA-Z&\s]", "", line).strip().lower()
    if not cleaned or len(cleaned.split()) > 4:
        return None
    for key, names in SECTION_HEADINGS.items():
        if cleaned in names:
            return key
    return None


def split_sections(text):
    """Split the resume text into {section_name: text} using headings."""
    sections = {}
    current = "header"
    buffer = []
    for line in text.split("\n"):
        key = _heading_key(line)
        if key:
            sections[current] = "\n".join(buffer).strip()
            current = key
            buffer = []
        else:
            buffer.append(line)
    sections[current] = "\n".join(buffer).strip()
    # If a heading appeared twice, the later one overwrote the earlier text; that is fine.
    return sections


def _find_name(text):
    """The name is usually in the first few lines: short, letters only, no email/phone."""
    for line in text.split("\n")[:8]:
        line = line.strip()
        if not line or "@" in line or re.search(r"\d", line):
            continue
        if _heading_key(line):
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(re.fullmatch(r"[A-Za-z.\-']+", w) for w in words):
            return line.title() if line.isupper() else line
    return ""


def _find_phone(text):
    for match in PHONE_RE.finditer(text):
        digits = re.sub(r"\D", "", match.group())
        if 10 <= len(digits) <= 13:
            return match.group().strip()
    return ""


def _skill_in_text(skill, text_lower):
    # Word-boundary match so "c" does not match inside "science", and "r" inside "react".
    pattern = r"(?<![a-z0-9+#.])" + re.escape(skill) + r"(?![a-z0-9+#])"
    return re.search(pattern, text_lower) is not None


def find_skills(text, skills_section=""):
    """Return the technical skills found anywhere in the resume."""
    lower = text.lower()
    found = []
    for skill in SKILL_KEYWORDS:
        # Single letters ("c", "r", "go") are risky: only trust them inside the Skills section.
        if len(skill) <= 2:
            if skills_section and _skill_in_text(skill, skills_section.lower()):
                found.append(skill)
        elif _skill_in_text(skill, lower):
            found.append(skill)
    # Normalise duplicates such as nodejs / node.js and sklearn / scikit-learn.
    aliases = {"nodejs": "node.js", "sklearn": "scikit-learn", "dsa": "data structures"}
    normalised = []
    for s in found:
        s = aliases.get(s, s)
        if s not in normalised:
            normalised.append(s)
    return normalised


def _bullets(section_text):
    """Return non-empty lines of a section."""
    return [l.strip(" •-–*\t") for l in section_text.split("\n") if l.strip(" •-–*\t")]


def parse_resume(text):
    """Turn resume text into a dictionary of the important information."""
    sections = split_sections(text)

    email = EMAIL_RE.search(text)
    linkedin = LINKEDIN_RE.search(text)
    github = GITHUB_RE.search(text)

    skills = find_skills(text, sections.get("skills", ""))
    soft = [s for s in SOFT_SKILLS if s in text.lower()]

    education_text = sections.get("education", "")
    education_lines = _bullets(education_text)
    degree_re = re.compile(
        r"\b(b\.?\s?sc|b\.?\s?tech|b\.?\s?e\b|b\.?\s?c\.?\s?a|bca|bachelor|master|m\.?\s?sc|"
        r"m\.?\s?tech|mca|mba|diploma|hsc|ssc|12th|10th|b\.?com|ph\.?d)\b", re.I)
    has_degree = bool(degree_re.search(education_text or text))

    experience_lines = _bullets(sections.get("experience", ""))
    project_lines = _bullets(sections.get("projects", ""))
    cert_lines = _bullets(sections.get("certifications", ""))
    achievement_lines = _bullets(sections.get("achievements", ""))

    # Count how many separate projects there are (lines that look like titles).
    project_count = 0
    for line in project_lines:
        words = line.split()
        if 1 <= len(words) <= 9 and not line.endswith("."):
            project_count += 1
    if project_lines and project_count == 0:
        project_count = 1

    all_lines = [l for l in text.split("\n") if l.strip()]
    bullet_lines = [l for l in all_lines if l.strip().startswith(("•", "-", "–", "*"))]
    numbers = re.findall(r"\d+\s?%|\b\d{2,}\+?\b|\$\s?\d+|₹\s?\d+", " ".join(
        experience_lines + project_lines + achievement_lines))

    return {
        "name": _find_name(text),
        "email": email.group() if email else "",
        "phone": _find_phone(text),
        "linkedin": linkedin.group() if linkedin else "",
        "github": github.group() if github else "",
        "summary": sections.get("summary", ""),
        "education": education_lines,
        "has_degree": has_degree,
        "skills": skills,
        "soft_skills": soft,
        "experience": experience_lines,
        "projects": project_lines,
        "project_count": project_count,
        "certifications": cert_lines,
        "achievements": achievement_lines,
        "sections_found": [k for k, v in sections.items() if k != "header" and v.strip()],
        "word_count": len(text.split()),
        "line_count": len(all_lines),
        "bullet_count": len(bullet_lines),
        "metric_count": len(numbers),
        "raw_text": text,
    }
