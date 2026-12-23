"""Main AI interviewer: question generation, answer evaluation and report writing via Gemini."""
import difflib
import logging
import re

from . import evaluator, gemini_client, prompts

log = logging.getLogger(__name__)


class AgentError(Exception):
    pass


def _clean(s, n):
    return re.sub(r"\s+", " ", re.sub(r"[*#`_]+", "", str(s or ""))).strip()[:n]


def _is_duplicate(q, state):
    seen = [t["question"] for t in state["turns"]] + ([state["current"]["question"]] if state.get("current") else [])
    return any(difflib.SequenceMatcher(None, q.lower(), s.lower()).ratio() > 0.8 for s in seen)


class InterviewAgent:
    def greeting(self, state):
        return prompts.greeting_text(
            state.get("candidate_name"),
            state["role"],
            state.get("interview_type", "adaptive"),
            bool(state.get("resume_context")),
        )

    def generate_question(self, state, plan, last_turn=None):
        note, fallback = "", None
        for _ in range(2):
            raw = gemini_client.generate_json(
                prompts.INTERVIEWER_SYSTEM,
                prompts.question_prompt(state, plan, last_turn, note),
                temperature=0.8,
            )
            q = _clean(raw.get("question") if isinstance(raw, dict) else "", 400)
            if len(q) < 10:
                note = "Your previous output had no valid question. Return the JSON with a real question."
                continue
            item = {
                "question": q,
                "topic": _clean(raw.get("topic"), 80) or state["role"],
                "question_type": _clean(raw.get("question_type"), 20) or plan.qtype,
                "acknowledgement": _clean(raw.get("acknowledgement"), 200) if last_turn else "",
            }
            if not _is_duplicate(q, state):
                return item
            fallback, note = item, "Your previous question repeated an earlier one. Ask a clearly different question."
        if fallback:
            return fallback
        raise AgentError("The AI did not return a usable question.")

    def evaluate(self, state, current, answer, input_mode, allow_unclear):
        return evaluator.evaluate_answer(state, current, answer, input_mode, allow_unclear)

    def build_report(self, state, stats):
        try:
            raw = gemini_client.generate_json(prompts.REPORT_SYSTEM, prompts.report_prompt(state, stats), temperature=0.4)
            nar = self._validate_narrative(raw)
            nar["source"] = "gemini"
            return nar
        except Exception as exc:  # report must always be produced from the real data
            log.warning("Narrative generation failed, using computed summary: %s", exc)
            nar = self._computed_narrative(state, stats)
            nar["source"] = "computed"
            return nar

    @staticmethod
    def _validate_narrative(raw):
        if not isinstance(raw, dict):
            raise ValueError("not an object")
        lst = lambda v: [str(x)[:300] for x in v if str(x).strip()][:8] if isinstance(v, list) else []
        road = []
        for p in raw.get("learning_roadmap") or []:
            if isinstance(p, dict) and p.get("focus"):
                road.append({"phase": str(p.get("phase", ""))[:60], "focus": str(p["focus"])[:200], "actions": lst(p.get("actions"))})
        exp = raw.get("score_explanations") if isinstance(raw.get("score_explanations"), dict) else {}
        keys = ("overall", "technical", "communication", "problem_solving", "relevance")
        if not road or not raw.get("final_assessment") or not all(exp.get(k) for k in keys):
            raise ValueError("incomplete narrative")
        return {
            "strong_areas": lst(raw.get("strong_areas")),
            "weak_areas": lst(raw.get("weak_areas")),
            "topics_to_improve": lst(raw.get("topics_to_improve")),
            "learning_roadmap": road[:4],
            "final_assessment": str(raw["final_assessment"])[:1500],
            "score_explanations": {k: str(exp[k])[:500] for k in keys},
        }

    @staticmethod
    def _computed_narrative(state, stats):
        sc, n = stats["scores"], stats["counts"]["total"]
        strong = [f"{k} ({v}/10)" for k, v in stats["topics"].items() if v >= 7]
        weak = [f"{k} ({v}/10)" for k, v in sorted(stats["topics"].items(), key=lambda kv: kv[1]) if v < 5.5]
        gaps = []
        for t in state["turns"]:
            if t["evaluation"]["score"] < 7:
                gaps += t["evaluation"]["missing_points"][:2]
        gaps = list(dict.fromkeys(gaps))[:6]
        band = "strong" if sc["overall"] >= 75 else "developing" if sc["overall"] >= 50 else "early-stage"
        why = lambda name, v, what: f"{name} is {v}/100: the difficulty-weighted average of {what} across {n} answers (harder questions count more)."
        return {
            "strong_areas": strong,
            "weak_areas": weak,
            "topics_to_improve": gaps or weak,
            "learning_roadmap": [
                {
                    "phase": "Weeks 1-2: Fundamentals",
                    "focus": ", ".join(k for k in stats["topics"] if stats["topics"][k] < 5.5) or "Revise core concepts",
                    "actions": gaps[:3] or ["Revise core concepts for the role"],
                },
                {
                    "phase": "Weeks 3-4: Practice",
                    "focus": "Apply concepts to small real tasks",
                    "actions": ["Build one small project using the weak topics", "Explain solutions out loud for 2 minutes each"],
                },
                {
                    "phase": "Week 5+: Mock interviews",
                    "focus": "Structure and confidence",
                    "actions": ["Repeat this mock interview and compare scores"],
                },
            ],
            "final_assessment": f"Your overall performance is {band} with an overall score of {sc['overall']}/100 across {n} questions. See the topic breakdown for where to focus next.",
            "score_explanations": {
                "overall": why("Overall", sc["overall"], "technical knowledge (40%), problem solving (25%), communication (20%) and relevance (15%)"),
                "technical": why("Technical knowledge", sc["technical"], "technical accuracy and conceptual understanding"),
                "communication": why("Communication", sc["communication"], "clarity and structure"),
                "problem_solving": why("Problem solving", sc["problem_solving"], "reasoning, trade-offs and edge-case handling"),
                "relevance": why("Relevance", sc["relevance"], "how directly answers addressed the question"),
            },
        }
