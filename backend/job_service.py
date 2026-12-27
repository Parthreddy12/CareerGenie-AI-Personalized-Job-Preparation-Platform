"""Job data service (Adzuna India API) and skill-matching engine.

No Flask dependency here so this module can be unit-tested or reused directly.
Never logs API keys or request URLs containing credentials.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import html
import logging
import math
import os
import re
import threading
import time

import requests

log = logging.getLogger(__name__)

_RAW_COMPANIES = [
    ("TCS", "IT services, consulting and business solutions", "https://www.tcs.com/careers", ["tcs", "tata consultancy"]),
    ("Infosys", "Digital services and consulting", "https://www.infosys.com/careers.html", ["infosys"]),
    ("Wipro", "Technology services and consulting", "https://careers.wipro.com", ["wipro"]),
    ("Accenture", "Global consulting and technology services", "https://www.accenture.com/in-en/careers", ["accenture"]),
    ("Cognizant", "IT services and digital engineering", "https://careers.cognizant.com", ["cognizant"]),
    ("Capgemini", "Consulting, technology and engineering", "https://www.capgemini.com/careers/", ["capgemini"]),
    ("HCLTech", "Engineering, software and IT services", "https://www.hcltech.com/careers", ["hcl"]),
    ("Tech Mahindra", "IT and telecom technology services", "https://careers.techmahindra.com", ["tech mahindra"]),
    ("IBM", "Hybrid cloud, AI and consulting", "https://www.ibm.com/careers", ["ibm"]),
    ("Deloitte", "Audit, consulting and advisory", "https://www.deloitte.com/global/en/careers.html", ["deloitte"]),
]

COMPANIES = [
    {"name": name, "description": desc, "careers": url, "aliases": aliases}
    for name, desc, url, aliases in _RAW_COMPANIES
]

SKILLS = [
    "python", "java", "javascript", "typescript", "sql", "mysql", "postgresql",
    "mongodb", "excel", "pandas", "numpy", "power bi", "tableau", "html", "css",
    "react", "node.js", "flask", "django", "spring boot", "rest api", "c++",
    "c#", "aws", "azure", "docker", "kubernetes", "linux", "git",
    "machine learning", "statistics", "testing", "selenium", "networking",
    "communication",
]

_TAG_RE = re.compile(r"<[^>]*>")
_WS_RE = re.compile(r"\s+")
_INTERN_RE = re.compile(r"\b(intern|internship)\b", re.IGNORECASE)
_FRESHER_RANGE_RE = re.compile(r"\b0\s*-\s*[1-2]\s*years?\b", re.IGNORECASE)
_SENIORITY_RE = re.compile(
    r"(?<!\w)(?:senior|sr\.?|lead|principal|staff|manager|architect|director|vp|head)(?!\w)",
    re.IGNORECASE,
)
_EXP_RE = re.compile(
    r"(?<!\w)(?:senior|sr\.?|lead|principal|staff|manager|architect|director|vp|head)(?!\w)|(?<!-)\b[1-9]\d?\+?\s*(?:-\s*\d+\s*)?years?\b",
    re.IGNORECASE,
)
_FRESHER_RE = re.compile(r"\b(fresher|trainee|entry[- ]level|graduate)\b", re.IGNORECASE)
_ONSITE_RE = re.compile(r"on[- ]?site", re.IGNORECASE)

_cache = {"at": 0.0, "key": None, "data": None}
_cache_lock = threading.Lock()


def _utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def _env_credentials():
    app_id = (os.getenv("ADZUNA_APP_ID") or "").strip()
    app_key = (os.getenv("ADZUNA_APP_KEY") or "").strip()
    country = (os.getenv("ADZUNA_COUNTRY") or "in").strip().lower() or "in"
    if not re.fullmatch(r"[a-z]{2}", country):
        country = "in"
    return app_id, app_key, country


def _cache_ttl():
    raw = (os.getenv("JOBPREP_CACHE_TTL") or "600").strip()
    try:
        return max(60, min(86400, int(raw)))
    except ValueError:
        return 600


def _refresh_cooldown():
    raw = (os.getenv("JOBPREP_REFRESH_COOLDOWN") or "30").strip()
    try:
        return max(0, min(300, int(raw)))
    except ValueError:
        return 30


def _cred_fingerprint(app_id, app_key, country):
    digest = hashlib.sha256(f"{country}:{app_id}:{app_key}".encode("utf-8")).hexdigest()[:16]
    return digest


def _clean_text(value):
    text = html.unescape(_TAG_RE.sub(" ", str(value or "")))
    return _WS_RE.sub(" ", text).strip()


def _safe_url(value):
    url = str(value or "").strip()
    return url if url.startswith(("https://", "http://")) else ""


def has(word, text):
    return re.search(r"(?<![\w+#])" + re.escape(word) + r"(?![\w+#])", text) is not None


def public_companies():
    """Return target employer metadata without internal matching aliases."""
    return [{k: v for k, v in c.items() if k != "aliases"} for c in COMPANIES]


def cache_info():
    """Return non-sensitive cache metadata for health diagnostics."""
    ttl = _cache_ttl()
    with _cache_lock:
        at = _cache["at"]
        has_data = _cache["data"] is not None
    age = int(max(0, time.time() - at)) if has_data and at > 0 else None
    return {"cached": has_data, "age_seconds": age, "ttl_seconds": ttl}


def normalise(raw, company):
    """Normalize an Adzuna listing dict into the module's canonical schema."""
    title = _clean_text(raw.get("title"))
    desc = _clean_text(raw.get("description"))
    text = f"{title} {desc}".lower()

    intern = bool(_INTERN_RE.search(title))
    if _EXP_RE.search(text) and not (_FRESHER_RANGE_RE.search(text) and not _SENIORITY_RE.search(text)):
        exp = "Experienced"
    elif intern or _FRESHER_RE.search(text) or _FRESHER_RANGE_RE.search(text):
        exp = "Fresher"
    else:
        exp = "Not stated"

    salary_str = "Not published"
    lo = raw.get("salary_min")
    is_pred = str(raw.get("salary_is_predicted")) == "1"
    if lo is not None and not is_pred:
        try:
            lo_val = float(lo)
            if math.isfinite(lo_val) and lo_val > 0:
                salary_str = f"INR {lo_val:,.0f} per year"
        except (TypeError, ValueError):
            pass

    loc_obj = raw.get("location")
    location = _clean_text(loc_obj.get("display_name")) if isinstance(loc_obj, dict) else ""

    if intern:
        job_type = "Internship"
    elif raw.get("contract_time") == "full_time":
        job_type = "Full-time"
    elif raw.get("contract_time") == "part_time":
        job_type = "Part-time"
    else:
        job_type = "Not stated"

    if "hybrid" in text:
        mode = "Hybrid"
    elif "remote" in text:
        mode = "Remote"
    elif _ONSITE_RE.search(text):
        mode = "On-site"
    else:
        mode = "Not stated"

    return {
        "id": str(raw.get("id") or ""),
        "title": title or "Untitled Role",
        "company": company,
        "location": location or "India",
        "salary": salary_str,
        "experience": exp,
        "skills": [s for s in SKILLS if has(s, text)],
        "type": job_type,
        "mode": mode,
        "description": desc,
        "deadline": "Not published",
        "url": _safe_url(raw.get("redirect_url")),
        "sample": False,
    }


def samples():
    """Return clearly labeled sample listings used when no live API key or feed is available."""
    rows = [
        ("Data Analyst Intern", "Pune", "Internship", "Hybrid", ["python", "sql", "excel", "pandas", "power bi"]),
        ("Junior Web Developer", "Bengaluru", "Full-time", "On-site", ["html", "css", "javascript", "react", "git"]),
        ("Python Developer Trainee", "Hyderabad", "Full-time", "Remote", ["python", "flask", "sql", "git"]),
    ]
    return [
        {
            "id": f"sample-{idx}",
            "title": title,
            "company": f"Sample Employer {'ABC'[idx]}",
            "location": loc,
            "salary": "Not published",
            "experience": "Fresher",
            "skills": skills,
            "type": job_type,
            "mode": mode,
            "description": "Made-up listing for trying the page. This is not a real vacancy.",
            "deadline": "Not published",
            "url": "",
            "sample": True,
        }
        for idx, (title, loc, job_type, mode, skills) in enumerate(rows)
    ]


def _fetch(company, app_id, app_key, country):
    endpoint = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
    params = {
        "app_id": app_id,
        "app_key": app_key,
        "what": company["name"],
        "results_per_page": 50,
        "sort_by": "date",
        "max_days_old": 30,
    }
    resp = None
    for attempt in range(2):
        resp = requests.get(endpoint, timeout=10, params=params)
        if resp.status_code in (429, 503) and attempt == 0:
            time.sleep(0.8)
            continue
        break
    if resp.status_code in (401, 403):
        return None, resp.status_code
    resp.raise_for_status()
    payload = resp.json()
    results = payload.get("results", []) if isinstance(payload, dict) else []
    matched = []
    for item in results:
        if not isinstance(item, dict):
            continue
        comp_obj = item.get("company")
        display_name = str(comp_obj.get("display_name") or "").lower() if isinstance(comp_obj, dict) else ""
        if any(has(alias, display_name) for alias in company["aliases"]):
            matched.append(normalise(item, company["name"]))
    return matched, resp.status_code


def clear_cache():
    with _cache_lock:
        _cache["at"] = 0.0
        _cache["key"] = None
        _cache["data"] = None


def get_jobs(refresh=False):
    """Fetch jobs from Adzuna (cached) or return labeled sample listings on missing/unavailable API."""
    app_id, app_key, country = _env_credentials()
    if not (app_id and app_key):
        return {
            "live": False,
            "cached": False,
            "country": country,
            "failed_companies": 0,
            "fetched_at": _utc_now_iso(),
            "message": "No Adzuna API key configured. Showing sample listings, not real vacancies.",
            "jobs": samples(),
        }

    ttl = _cache_ttl()
    cooldown = _refresh_cooldown()
    key = _cred_fingerprint(app_id, app_key, country)
    now = time.time()

    with _cache_lock:
        cached_data = _cache["data"]
        age = now - _cache["at"]
        if cached_data is not None and _cache["key"] == key:
            if not refresh and age < ttl:
                return {**cached_data, "cached": True}
            if refresh and age < cooldown:
                return {**cached_data, "cached": True}

    jobs = []
    seen_ids = set()
    failed = 0
    auth_failed = 0

    def safe(company):
        try:
            return _fetch(company, app_id, app_key, country)
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            log.warning("Adzuna fetch HTTP error for %s (status=%s)", company["name"], status)
            return None, status
        except (requests.RequestException, ValueError) as exc:
            # Log only exception type to avoid leaking query parameters (app_key).
            log.warning("Adzuna fetch failed for %s (%s)", company["name"], type(exc).__name__)
            return None, None

    with ThreadPoolExecutor(max_workers=3) as pool:
        for res, status in pool.map(safe, COMPANIES):
            if res is None:
                failed += 1
                if status in (401, 403):
                    auth_failed += 1
            else:
                for job in res:
                    jid = job.get("id")
                    content_key = (
                        job["company"].lower(),
                        job["title"].lower(),
                        job["location"].lower(),
                    )
                    if (jid and (job["company"], jid) in seen_ids) or content_key in seen_ids:
                        continue
                    if jid:
                        seen_ids.add((job["company"], jid))
                    seen_ids.add(content_key)
                    jobs.append(job)

    if failed == len(COMPANIES):
        if auth_failed == len(COMPANIES):
            msg = (
                "Live job source authentication failed (verify ADZUNA_APP_ID and "
                "ADZUNA_APP_KEY in .env). Showing sample listings."
            )
        else:
            msg = "Live job source unavailable (check API credentials or network connection). Showing sample listings."
        return {
            "live": False,
            "cached": False,
            "country": country,
            "failed_companies": failed,
            "fetched_at": _utc_now_iso(),
            "message": msg,
            "jobs": samples(),
        }

    jobs.sort(key=lambda j: j["experience"] != "Fresher")
    note = f" {failed} company searches failed." if failed else ""
    data = {
        "live": True,
        "cached": False,
        "country": country,
        "failed_companies": failed,
        "fetched_at": _utc_now_iso(),
        "message": (
            f"Listings from Adzuna ({country.upper()}), posted in the last 30 days. "
            "Confirm on the employer's site before applying." + note
        ),
        "jobs": jobs,
    }
    with _cache_lock:
        _cache["at"] = time.time()
        _cache["key"] = key
        _cache["data"] = data
    return data


def recommend(profile, jobs, limit=6):
    """Score jobs by skill overlap: match % = matching required skills / job skills."""
    if not isinstance(profile, dict):
        raise ValueError("Profile must be an object.")

    raw_exp = profile.get("experience")
    if raw_exp is None or raw_exp == "":
        exp_years = 0.0
    else:
        exp_years = float(raw_exp)
        if not math.isfinite(exp_years) or exp_years < 0:
            raise ValueError("Experience must be a non-negative number.")

    mine = {str(s).strip().lower() for s in (profile.get("skills") or []) if str(s).strip()}
    if not mine:
        return []

    role_tokens = set(str(profile.get("role") or "").lower().split())
    place = str(profile.get("location") or "").strip().lower()
    education = str(profile.get("education") or "").strip()
    fresher = exp_years < 1

    out = []
    for job in jobs or []:
        need = {str(s).strip().lower() for s in (job.get("skills") or []) if str(s).strip()}
        if not need:
            continue
        if fresher and job.get("experience") == "Experienced":
            continue
        have = sorted(need & mine)
        if not have:
            continue
        miss = sorted(need - mine)
        tips = [f"Learn {skill} and add a small project that uses it." for skill in miss[:3]]
        if education:
            tips.append("Check the degree requirement against your education on the job page.")
        title_tokens = set(str(job.get("title") or "").lower().split())
        out.append({
            **job,
            "match": round(100 * len(have) / len(need)),
            "matching": have,
            "missing": miss,
            "tips": tips,
            "rank": (len(role_tokens & title_tokens), bool(place) and place in str(job.get("location") or "").lower()),
        })

    out.sort(key=lambda j: (j["match"], j["rank"]), reverse=True)
    return out[:max(1, int(limit))]
