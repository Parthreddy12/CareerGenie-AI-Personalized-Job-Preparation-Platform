"""Maintains interview sessions: runs the answer -> evaluate -> adapt -> next-question pipeline atomically."""
import uuid

from . import adaptive_engine as engine
from . import evaluator
from .agent import InterviewAgent
from .config import CFG, DIFFICULTY_LABELS, INTERVIEW_TYPES, LEVEL_START


class InterviewError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _cur_from(q, plan, index, mode=None):
    return {
        "index": index, "question": q["question"], "topic": q["topic"], "question_type": q["question_type"],
        "difficulty": plan.difficulty, "mode": plan.mode, "acknowledgement": q["acknowledgement"],
        "notice": plan.notice, "repeats": 0,
    }


def _compact_resume(resume_record):
    """Strip PII like email/phone and return a compact context suitable for question personalization."""
    if not resume_record:
        return None
    skills = list(resume_record.get("skills") or [])[:25]
    projects = list(resume_record.get("projects") or [])[:6]
    experience = list(resume_record.get("experience") or [])[:5]
    education = list(resume_record.get("education") or [])[:3]
    certifications = list(resume_record.get("certifications") or [])[:4]
    summary = str(resume_record.get("summary") or "")[:300]
    if not any((skills, projects, experience, education, summary)):
        return None
    return {
        "original_filename": str(resume_record.get("original_filename") or "")[:120],
        "skills": skills,
        "projects": projects,
        "experience": experience,
        "education": education,
        "certifications": certifications,
        "summary": summary,
    }


def _resume_meta(resume_ctx):
    if not resume_ctx:
        return {"resume_used": False, "resume_summary": None}
    return {
        "resume_used": True,
        "resume_summary": {
            "filename": resume_ctx.get("original_filename") or "Uploaded resume",
            "skills_count": len(resume_ctx.get("skills") or []),
            "projects_count": len(resume_ctx.get("projects") or []),
        },
    }


class InterviewManager:
    def __init__(self, store, agent=None):
        self.store, self.agent = store, agent or InterviewAgent()

    # ---- helpers
    def _load(self, sid, user_id, need_active=True):
        row = self.store.get_session(sid)
        if not row or row["user_id"] != str(user_id):
            raise InterviewError("Interview not found.", 404)
        if need_active and row["status"] != "active":
            raise InterviewError("This interview has already ended.", 409)
        return row

    def _progress(self, state):
        return {"asked": len(state["turns"]), "min": CFG.min_questions, "max": CFG.max_questions}

    def _next_payload(self, state):
        c = state["current"]
        spoken = " ".join(x for x in (c.get("notice"), c.get("acknowledgement"), c["question"]) if x)
        return {
            "index": c["index"], "question": c["question"], "spoken": spoken, "topic": c["topic"],
            "type": c["question_type"], "difficulty": c["difficulty"],
            "difficulty_label": DIFFICULTY_LABELS[c["difficulty"]], "notice": c.get("notice", ""),
        }

    # ---- lifecycle
    def start(self, user_id, role, level, name="", interview_type="adaptive", resume_record=None):
        role = " ".join((role or "").split())[:80]
        if len(role) < 2:
            raise InterviewError("Please choose a job role.")
        level = level if level in LEVEL_START else "junior"
        itype = (interview_type or "adaptive").strip().lower()
        if itype not in INTERVIEW_TYPES:
            itype = "adaptive"
        resume_ctx = _compact_resume(resume_record)
        state = {
            "role": role,
            "level": level,
            "interview_type": itype,
            "candidate_name": " ".join((name or "").split())[:40],
            "difficulty": LEVEL_START[level],
            "mode": "normal",
            "poor_warned": False,
            "followup_streak": 0,
            "resume_context": resume_ctx,
            "turns": [],
            "current": None,
            "end_reason": "",
        }
        plan = engine.initial_plan(state)
        q = self.agent.generate_question(state, plan)
        state["difficulty"] = plan.difficulty
        state["current"] = _cur_from(q, plan, 1)
        sid = str(uuid.uuid4())
        self.store.create_session(sid, user_id, role, level, state)
        return {
            "session_id": sid,
            "role": role,
            "level": level,
            "interview_type": itype,
            "greeting": self.agent.greeting(state),
            "next": self._next_payload(state),
            "progress": self._progress(state),
            **_resume_meta(resume_ctx),
        }

    def resume(self, row):
        state = row["state"]
        last = state["turns"][-1]["evaluation"] if state["turns"] else None
        return {
            "session_id": row["id"],
            "role": row["role"],
            "level": row["level"],
            "interview_type": state.get("interview_type", "adaptive"),
            "next": self._next_payload(state),
            "progress": self._progress(state),
            "performance": evaluator.compute_scores(state["turns"]),
            "last_evaluation": last,
            **_resume_meta(state.get("resume_context")),
        }

    def current(self, sid, user_id):
        return self.resume(self._load(sid, user_id))

    def submit_answer(self, sid, user_id, answer, input_mode="voice", question_index=None):
        row = self._load(sid, user_id)
        state = row["state"]
        cur = state["current"]
        if question_index is not None and question_index != cur["index"]:
            raise InterviewError("This question was already answered. Please refresh.", 409)
        answer = (answer or "").strip()[:4000]
        input_mode = "voice" if input_mode == "voice" else "text"

        ev = self.agent.evaluate(state, cur, answer, input_mode, cur["repeats"] < CFG.max_repeats)
        if ev["is_unclear"]:
            cur["repeats"] += 1
            self.store.update_session(sid, state=state)
            return {
                "status": "unclear",
                "message": "Sorry, I couldn't quite catch that. Could you please say it again?",
                "next": self._next_payload(state),
                "progress": self._progress(state),
            }

        turn = {
            "index": cur["index"], "question": cur["question"], "topic": ev.get("topic") or cur["topic"],
            "question_type": cur["question_type"], "difficulty": cur["difficulty"], "mode": cur["mode"],
            "answer": ev.pop("cleaned", answer), "raw_answer": answer, "input_mode": input_mode, "evaluation": ev,
        }
        state["turns"].append(turn)
        before = cur["difficulty"]
        plan = engine.decide(state)
        engine.apply_plan(state, plan)

        resp = {
            "status": "ok",
            "evaluation": {
                k: ev[k] for k in (
                    "score", "verdict", "dimensions", "correct_points", "missing_points",
                    "incorrect_information", "improvement_suggestions", "better_answer",
                )
            },
            "decision": {
                "difficulty": plan.difficulty,
                "difficulty_label": DIFFICULTY_LABELS[plan.difficulty],
                "change": "up" if plan.difficulty > before else "down" if plan.difficulty < before else "same",
                "mode": plan.mode,
            },
        }
        if plan.action == "end":
            report = self._finish(state, plan.end_reason)
            self.store.add_turn(sid, turn)
            self.store.update_session(
                sid, state=state, status="completed",
                overall=report["scores"]["overall"], total=len(state["turns"]), report=report,
            )
            resp.update(finished=True, report=report, closing=engine.closing_message(plan.end_reason), next=None)
        else:
            q = self.agent.generate_question(state, plan, last_turn=turn)
            state["current"] = _cur_from(q, plan, len(state["turns"]) + 1)
            self.store.add_turn(sid, turn)
            self.store.update_session(sid, state=state, total=len(state["turns"]))
            resp.update(finished=False, report=None, next=self._next_payload(state))
        resp["performance"] = evaluator.compute_scores(state["turns"])
        resp["progress"] = self._progress(state)
        return resp

    def _finish(self, state, reason):
        state["end_reason"], state["status"] = reason, "completed"
        stats = evaluator.compute_stats(state)
        narrative = self.agent.build_report(state, stats)
        questions = [
            {
                "index": t["index"], "question": t["question"], "answer": t["answer"], "topic": t["topic"],
                "difficulty": t["difficulty"], "score": t["evaluation"]["score"], "verdict": t["evaluation"]["verdict"],
                **{k: t["evaluation"][k] for k in ("correct_points", "missing_points", "incorrect_information", "improvement_suggestions", "better_answer")},
            }
            for t in state["turns"]
        ]
        return {
            "role": state["role"],
            "level": state["level"],
            "interview_type": state.get("interview_type", "adaptive"),
            "resume_used": bool(state.get("resume_context")),
            "end_reason": reason,
            **stats,
            **narrative,
            "questions": questions,
        }

    def end(self, sid, user_id, reason="user_ended"):
        row = self._load(sid, user_id)
        state = row["state"]
        if not state["turns"]:
            self.store.update_session(sid, state=state, status="abandoned", total=0)
            return {"report": None, "message": "The interview ended before any answer was given, so there is no report."}
        report = self._finish(state, reason)
        self.store.update_session(
            sid, state=state, status="completed",
            overall=report["scores"]["overall"], total=len(state["turns"]), report=report,
        )
        return {"report": report, "closing": engine.closing_message(reason)}

    def report(self, sid, user_id):
        row = self._load(sid, user_id, need_active=False)
        if not row["report"]:
            raise InterviewError("No report is available for this interview.", 404)
        return {"report": row["report"], "created_at": row["created_at"]}
