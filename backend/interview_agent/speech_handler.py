"""Backend speech helpers. Recognition and synthesis run in the browser (Web Speech API);
this module cleans recognised text so a better speech service can be dropped in later."""
import re

_FIXES = [
    (r"\bnum ?pie\b", "NumPy"), (r"\bpie ?torch\b", "PyTorch"), (r"\bjava script\b", "JavaScript"),
    (r"\bpost ?gr(?:e|es|ess)\b(?: ?sql)?\b", "PostgreSQL"), (r"\bmy sequel\b", "MySQL"),
    (r"\bsequel(?= (?:query|queries|join|joins|server|database|table|tables)\b)", "SQL"),
    (r"\bscikit learn\b", "scikit-learn"), (r"\btensor flow\b", "TensorFlow"),
    (r"\bjason(?= (?:file|format|data|object|parsing|response)\b)", "JSON"), (r"\bpandaz\b", "Pandas"),
]
_FILLERS = re.compile(r"\b(?:um+|uh+|erm|you know)\b[,]?\s*", re.I)


def normalize_transcript(text):
    text = re.sub(r"\s+", " ", (text or "")).strip()[:4000]
    for pat, rep in _FIXES:
        text = re.sub(pat, rep, text, flags=re.I)
    return _FILLERS.sub("", text).strip()


def is_empty(text):
    return len(re.findall(r"[A-Za-z0-9]", text or "")) < 2
