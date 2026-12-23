"""
resume_pdf_report.py
--------------------
Generate a downloadable, formatted PDF Resume Analysis Report using PyMuPDF (fitz).
No extra dependencies required.
"""

from datetime import datetime
import re
import textwrap

try:
    import pymupdf as fitz
except ImportError:
    import fitz

PAGE_W, PAGE_H = 595, 842  # A4 in points
MARGIN = 42
CONTENT_W = PAGE_W - MARGIN * 2

NAVY = (0.02, 0.07, 0.19)
BLUE = (0.145, 0.388, 0.922)     # #2563eb
CYAN = (0.09, 0.72, 0.98)
DARK_TEXT = (0.09, 0.13, 0.21)
MUTED = (0.37, 0.44, 0.55)
LIGHT_BG = (0.94, 0.96, 1.0)
BORDER = (0.82, 0.87, 0.95)
GREEN = (0.07, 0.65, 0.40)
AMBER = (0.82, 0.57, 0.05)
RED = (0.85, 0.20, 0.22)


def _safe(text):
    """Strip characters that built-in PDF Helvetica cannot render (e.g. emojis)."""
    s = str(text or "")
    s = s.replace("\u2013", "-").replace("\u2014", "-").replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"').replace("\u2022", "-").replace("\u2192", "->")
    s = re.sub(r"\s+", " ", s).strip()
    return s.encode("latin-1", "ignore").decode("latin-1")


def _score_rgb(score):
    if score >= 80:
        return GREEN
    if score >= 60:
        return BLUE
    if score >= 40:
        return AMBER
    return RED


class _PDFBuilder:
    def __init__(self):
        self.doc = fitz.open()
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        self.y = MARGIN

    def ensure(self, needed):
        if self.y + needed > PAGE_H - MARGIN - 18:
            self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
            self.y = MARGIN

    def text(self, s, size=9.5, bold=False, color=DARK_TEXT, indent=0, line_h=1.35):
        s = _safe(s)
        if not s:
            return
        fontname = "hebo" if bold else "helv"
        max_chars = max(25, int((CONTENT_W - indent) / (size * 0.51)))
        lines = textwrap.wrap(s, width=max_chars) or [s]
        step = size * line_h
        for line in lines:
            self.ensure(step + 2)
            self.page.insert_text(
                (MARGIN + indent, self.y + size),
                line,
                fontsize=size,
                fontname=fontname,
                color=color,
            )
            self.y += step

    def heading(self, title):
        self.y += 10
        self.ensure(30)
        self.page.draw_rect(
            fitz.Rect(MARGIN, self.y, MARGIN + 4, self.y + 16),
            color=None, fill=BLUE,
        )
        self.page.insert_text(
            (MARGIN + 11, self.y + 13),
            _safe(title),
            fontsize=12.5,
            fontname="hebo",
            color=NAVY,
        )
        self.y += 22
        self.page.draw_line(
            fitz.Point(MARGIN, self.y - 2),
            fitz.Point(PAGE_W - MARGIN, self.y - 2),
            color=BORDER, width=0.8,
        )
        self.y += 5

    def bullet(self, s, color=DARK_TEXT):
        self.text("- " + _safe(s), size=9.2, color=color, indent=8, line_h=1.32)

    def add_footers(self):
        total = len(self.doc)
        for i, page in enumerate(self.doc, 1):
            page.draw_line(
                fitz.Point(MARGIN, PAGE_H - 30),
                fitz.Point(PAGE_W - MARGIN, PAGE_H - 30),
                color=BORDER, width=0.5,
            )
            page.insert_text(
                (MARGIN, PAGE_H - 18),
                "CareerGenie AI - Personalized Job Preparation Platform",
                fontsize=8, fontname="helv", color=MUTED,
            )
            page.insert_text(
                (PAGE_W - MARGIN - 55, PAGE_H - 18),
                f"Page {i} of {total}",
                fontsize=8, fontname="helv", color=MUTED,
            )


def build_report_pdf(data):
    """Build a PDF byte buffer from a resume analysis JSON payload."""
    b = _PDFBuilder()
    analysis = data.get("analysis") or {}
    candidate = data.get("candidate") or {}
    skills_a = data.get("skills_analysis") or {}
    jobs = data.get("jobs") or []
    improvements = data.get("improvements") or {}
    recs = data.get("recommendations") or []
    ai_meta = data.get("ai") or {}

    # Top banner
    b.page.draw_rect(fitz.Rect(0, 0, PAGE_W, 88), color=None, fill=NAVY)
    b.page.draw_rect(fitz.Rect(0, 84, PAGE_W, 88), color=None, fill=BLUE)
    b.page.insert_text((MARGIN, 34), "CareerGenie AI", fontsize=20, fontname="hebo", color=(1, 1, 1))
    b.page.insert_text((MARGIN, 54), "AI Resume Analysis Report", fontsize=12, fontname="helv", color=(0.76, 0.85, 1.0))
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    fname = _safe(data.get("original_filename") or "Uploaded Resume")[:52]
    mode = "Gemini AI Powered" if ai_meta.get("powered") else "Rule-Based Analysis"
    b.page.insert_text((MARGIN, 72), f"File: {fname}   |   {ts}   |   {mode}", fontsize=8.5, fontname="helv", color=(0.68, 0.78, 0.94))
    b.y = 104

    # ATS score hero card
    score = int(analysis.get("score") or 0)
    rating = _safe(analysis.get("rating") or "")
    s_rgb = _score_rgb(score)
    card_rect = fitz.Rect(MARGIN, b.y, PAGE_W - MARGIN, b.y + 78)
    b.page.draw_rect(card_rect, color=BORDER, fill=LIGHT_BG, width=0.8)
    # Left score badge
    badge_rect = fitz.Rect(MARGIN + 14, b.y + 12, MARGIN + 104, b.y + 66)
    b.page.draw_rect(badge_rect, color=None, fill=s_rgb)
    b.page.insert_text((MARGIN + 28, b.y + 42), f"{score}", fontsize=24, fontname="hebo", color=(1, 1, 1))
    b.page.insert_text((MARGIN + 64, b.y + 42), "/100", fontsize=10, fontname="helv", color=(0.95, 0.98, 1))
    b.page.insert_text((MARGIN + 26, b.y + 58), rating[:16], fontsize=8.5, fontname="hebo", color=(1, 1, 1))
    # Explanation text
    b.page.insert_text((MARGIN + 120, b.y + 24), "ATS Compatibility Summary", fontsize=11, fontname="hebo", color=NAVY)
    eval_lines = textwrap.wrap(_safe(analysis.get("evaluation") or ""), width=64)[:3]
    ey = b.y + 40
    for ln in eval_lines:
        b.page.insert_text((MARGIN + 120, ey), ln, fontsize=9.2, fontname="helv", color=DARK_TEXT)
        ey += 13
    b.y += 90

    # Score breakdown bars
    breakdown = analysis.get("breakdown") or {}
    if breakdown:
        b.heading("Resume Score Breakdown")
        for label, val in breakdown.items():
            pct = max(0, min(100, int(round(float(val or 0)))))
            b.ensure(22)
            b.page.insert_text((MARGIN + 2, b.y + 10), _safe(label), fontsize=9.5, fontname="helv", color=DARK_TEXT)
            b.page.insert_text((PAGE_W - MARGIN - 34, b.y + 10), f"{pct}%", fontsize=9.5, fontname="hebo", color=NAVY)
            bar_x = MARGIN + 185
            bar_w = CONTENT_W - 228
            b.page.draw_rect(fitz.Rect(bar_x, b.y + 3, bar_x + bar_w, b.y + 11), color=None, fill=(0.86, 0.90, 0.96))
            if pct > 0:
                b.page.draw_rect(fitz.Rect(bar_x, b.y + 3, bar_x + bar_w * (pct / 100.0), b.y + 11), color=None, fill=_score_rgb(pct))
            b.y += 20

    # Resume overview (only extracted items)
    b.heading("Resume Overview (Extracted Data)")
    meta_rows = [
        ("Candidate Name", candidate.get("name")),
        ("Email", candidate.get("email")),
        ("Phone", candidate.get("phone")),
        ("LinkedIn", candidate.get("linkedin")),
        ("GitHub", candidate.get("github")),
    ]
    for lbl, val in meta_rows:
        if val:
            b.text(f"{lbl}: {val}", size=9.4, bold=False)
    for lbl, key in (
        ("Education", "education"),
        ("Work Experience", "experience"),
        ("Projects", "projects"),
        ("Certifications", "certifications"),
    ):
        items = candidate.get(key) or []
        if items:
            b.y += 3
            b.text(lbl + ":", size=9.6, bold=True, color=NAVY)
            for item in items[:6]:
                b.bullet(item)

    # Skills analysis
    b.heading("Skills Analysis")
    for lbl, key in (
        ("Technical Skills", "technical_skills"),
        ("Programming Languages", "programming_languages"),
        ("Frameworks & Libraries", "frameworks_libraries"),
        ("Database Skills", "database_skills"),
        ("Soft Skills", "soft_skills"),
        ("Missing / Recommended for Top Role", "missing_recommended"),
    ):
        vals = skills_a.get(key) or []
        if vals:
            b.text(f"{lbl}: " + ", ".join(_safe(v) for v in vals), size=9.2, color=RED if key == "missing_recommended" else DARK_TEXT)
            b.y += 2

    # Job role predictions
    if jobs:
        b.heading("Predicted Job Roles (Top Matches)")
        for r in jobs[:5]:
            b.ensure(56)
            title = _safe(r.get("title") or "")
            match = int(r.get("match") or 0)
            b.text(f"{title}  -  {match}% match", size=10.5, bold=True, color=BLUE)
            if r.get("why"):
                b.text(r["why"], size=9.0, color=MUTED, indent=8)
            if r.get("required_skills"):
                b.text("Required: " + ", ".join(_safe(s) for s in r["required_skills"]), size=8.8, indent=8)
            if r.get("missing_skills"):
                b.text("Missing: " + ", ".join(_safe(s) for s in r["missing_skills"]), size=8.8, color=RED, indent=8)
            b.y += 5

    # Improvements
    b.heading("Resume Improvements")
    for lbl, key in (
        ("Missing Information", "missing_information"),
        ("Formatting Problems", "formatting_problems"),
        ("Missing Keywords", "missing_keywords"),
        ("Actionable Improvements", "actionable_improvements"),
    ):
        items = improvements.get(key) or []
        if items:
            b.text(lbl + ":", size=9.6, bold=True, color=NAVY)
            for item in items[:8]:
                b.bullet(item)
            b.y += 2

    for lbl, key in (
        ("Weak Sentences (Original -> Improved)", "weak_sentences"),
        ("Grammar Suggestions (Original -> Improved)", "grammar_suggestions"),
    ):
        items = improvements.get(key) or []
        if items:
            b.y += 3
            b.text(lbl + ":", size=9.6, bold=True, color=NAVY)
            for item in items[:5]:
                b.bullet(f"Original: {item.get('original', '')}", color=MUTED)
                b.text(f"   Improved: {item.get('improved', '')}", size=9.0, bold=False, color=GREEN, indent=14)
                if item.get("reason"):
                    b.text(f"   Reason: {item.get('reason', '')}", size=8.4, color=MUTED, indent=14)

    # AI Recommendations
    if recs:
        b.heading("AI Recommendations")
        for r in recs:
            b.bullet(r)

    if analysis.get("disclaimer"):
        b.y += 10
        b.text("Note: " + analysis["disclaimer"], size=8.0, color=MUTED)

    b.add_footers()
    pdf_bytes = b.doc.tobytes(deflate=True)
    b.doc.close()
    return pdf_bytes
