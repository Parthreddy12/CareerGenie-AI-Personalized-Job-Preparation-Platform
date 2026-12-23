"""Answer evaluation (Gemini) + validation + score aggregation. No keyword matching and no canned scores."""
import logging

from . import gemini_client, prompts
from .speech_handler import is_empty, normalize_transcript

log = logging.getLogger(__name__)
DIMS = ("technical", "conceptual", "relevance", "problem_solving", "communication")
WEIGHTS = {"technical": .35, "conceptual": .25, "relevance": .15, "problem_solving": .15, "communication": .10}


class EvaluationError(Exception):
    pass


def verdict_for(score):
    return "correct" if score >= 8 else "partial" if score >= 5 else "incorrect"


def _num(v):
    try:
        return max(0.0, min(10.0, float(v)))
    except (TypeError, ValueError):
        return None


def _list(v, n=4):
    if not isinstance(v, list):
        return []
    return [str(x).strip()[:300] for x in v if str(x).strip()][:n]


def validate_evaluation(raw):
    """Validate Gemini's JSON. Raises EvaluationError when unusable."""
    if not isinstance(raw, dict):
        raise EvaluationError("evaluation is not an object")
    if raw.get("is_unclear") is True:
        return {"is_unclear": True, "unclear_reason": str(raw.get("unclear_reason", ""))[:200]}
    scores = raw.get("scores")
    if not isinstance(scores, dict):
        raise EvaluationError("missing scores")
    dims = {}
    for d in DIMS:
        v = _num(scores.get(d))
        if v is None:
            raise EvaluationError(f"missing score: {d}")
        dims[d] = round(v, 1)
    weighted = sum(dims[d] * WEIGHTS[d] for d in DIMS)
    model_overall = _num(raw.get("overall_score"))
    score = round((weighted + model_overall) / 2, 1) if model_overall is not None else round(weighted, 1)
    return {
        "is_unclear": False, "score": score, "verdict": verdict_for(score), "dimensions": dims,
        "correct_points": _list(raw.get("correct_points")), "missing_points": _list(raw.get("missing_points")),
        "incorrect_information": _list(raw.get("incorrect_information")),
        "improvement_suggestions": _list(raw.get("improvement_suggestions")),
        "better_answer": str(raw.get("better_answer", ""))[:1200], "topic": str(raw.get("topic", ""))[:80],
    }


def evaluate_answer(state, current, answer, input_mode, allow_unclear=True):
    cleaned = normalize_transcript(answer)
    if is_empty(cleaned):
        return {"is_unclear": True, "unclear_reason": "empty answer", "cleaned": cleaned}
    prompt = prompts.evaluation_prompt(state, current, cleaned, input_mode, allow_unclear)
    last = None
    for _ in range(2):
        try:
            ev = validate_evaluation(gemini_client.generate_json(prompts.EVALUATOR_SYSTEM, prompt, temperature=0.2))
            if ev["is_unclear"] and not allow_unclear:
                prompt += "\nYou must grade the answer as given; do not mark it unclear."
                continue
            ev["cleaned"] = cleaned
            return ev
        except EvaluationError as exc:
            last = exc
            log.warning("Invalid evaluation, retrying: %s", exc)
    raise EvaluationError(f"Could not obtain a valid evaluation: {last}")


def _wavg(turns, fn):
    tw = sum(0.7 + 0.15 * t["difficulty"] for t in turns)
    return sum(fn(t) * (0.7 + 0.15 * t["difficulty"]) for t in turns) / tw if tw else 0.0


def compute_scores(turns):
    """Difficulty-weighted aggregates (harder questions count more). Scores are 0-100."""
    if not turns:
        return {"overall": 0, "technical": 0, "communication": 0, "problem_solving": 0, "relevance": 0, "concepts": 0, "avg_score": 0}
    d = lambda k: (lambda t: t["evaluation"]["dimensions"][k])
    tech = (_wavg(turns, d("technical")) + _wavg(turns, d("conceptual"))) / 2 * 10
    comm, ps, rel = (_wavg(turns, d(k)) * 10 for k in ("communication", "problem_solving", "relevance"))
    overall = .40 * tech + .25 * ps + .20 * comm + .15 * rel
    r = lambda x: round(x, 1)
    return {"overall": r(overall), "technical": r(tech), "communication": r(comm), "problem_solving": r(ps), "relevance": r(rel),
            "concepts": r(_wavg(turns, d("conceptual")) * 10), "avg_score": r(sum(t["evaluation"]["score"] for t in turns) / len(turns))}


def compute_stats(state):
    turns = state["turns"]
    topics = {}
    for t in turns:
        topics.setdefault(t["topic"], []).append(t["evaluation"]["score"])
    return {
        "scores": compute_scores(turns),
        "counts": {"total": len(turns), **{v: sum(1 for t in turns if t["evaluation"]["verdict"] == v) for v in ("correct", "partial", "incorrect")}},
        "difficulty_progression": [{"q": t["index"], "difficulty": t["difficulty"], "score": t["evaluation"]["score"]} for t in turns],
        "topics": {k: round(sum(v) / len(v), 1) for k, v in topics.items()},
    }
