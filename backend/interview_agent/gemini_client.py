"""Thin Gemini REST client. The API key is read from the server environment and never reaches the browser."""
import json
import logging
import os
import re
import time

import requests

from .config import CFG

log = logging.getLogger(__name__)


class GeminiError(Exception):
    pass


def _extract_json(text):
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.S)
        if m:
            return json.loads(m.group(0))
        raise


def _safe_error_detail(response, key):
    try:
        err = response.json().get("error", {})
        msg = str(err.get("message") or "")
    except Exception:
        msg = ""
    if key:
        msg = msg.replace(key, "[REDACTED]")
    return msg.strip()[:180]


def generate_json(system, prompt, temperature=0.5, retries=2):
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        raise GeminiError("GEMINI_API_KEY is not configured on the server. Add it to .env and restart.")
    model = CFG.gemini_model
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }
    last = None
    for attempt in range(retries + 1):
        try:
            r = requests.post(url, json=body, headers={"x-goog-api-key": key}, timeout=45)
            if r.status_code in (429, 500, 502, 503, 504):
                last = f"HTTP {r.status_code}"
                if r.status_code == 429:
                    last = "Gemini API rate limit or quota exceeded (HTTP 429)."
                time.sleep(1.5 * (attempt + 1))
                continue
            if r.status_code == 404:
                raise GeminiError(f"Gemini model '{model}' was not found (HTTP 404). Update GEMINI_MODEL in .env.")
            if r.status_code in (400, 401, 403):
                detail = _safe_error_detail(r, key)
                log.warning("Gemini auth/request error HTTP %s: %s", r.status_code, detail)
                if "api key" in detail.lower() or r.status_code in (401, 403):
                    raise GeminiError(f"Gemini API rejected the configured key (HTTP {r.status_code}). Check GEMINI_API_KEY in .env.")
                raise GeminiError(f"Gemini returned HTTP {r.status_code}: {detail or 'invalid request'}")
            if r.status_code != 200:
                detail = _safe_error_detail(r, key)
                raise GeminiError(f"Gemini returned HTTP {r.status_code}" + (f": {detail}" if detail else ""))
            cands = r.json().get("candidates") or []
            parts = (cands[0].get("content", {}).get("parts") if cands else None) or []
            text = "".join(p.get("text", "") for p in parts)
            if not text:
                last = "empty response"
                continue
            return _extract_json(text)
        except GeminiError:
            raise
        except requests.RequestException as exc:
            last = f"network error ({type(exc).__name__})"
            log.warning("Gemini network attempt %s failed: %s", attempt + 1, type(exc).__name__)
            time.sleep(1.0 * (attempt + 1))
        except (json.JSONDecodeError, ValueError) as exc:
            last = f"invalid JSON ({type(exc).__name__})"
            log.warning("Gemini parse attempt %s failed: %s", attempt + 1, exc)
            time.sleep(1.0 * (attempt + 1))
    raise GeminiError(f"Gemini request failed: {last}")
