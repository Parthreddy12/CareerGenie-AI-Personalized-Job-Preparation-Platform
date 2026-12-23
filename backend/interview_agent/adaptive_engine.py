"""Adaptive difficulty + interview-length decisions. Pure Python: every decision comes from the
candidate's real evaluated history (recent trend + overall average), never from a single answer."""
from dataclasses import dataclass

from .config import CFG

TYPE_CYCLES = {
    "adaptive": [
        "technical", "technical", "scenario", "hr", "technical", "practical",
        "scenario", "behavioral", "technical", "scenario", "technical", "hr",
    ],
    "technical": ["technical", "technical", "scenario", "practical"],
    "hr": ["hr", "hr", "behavioral", "hr"],
    "behavioral": ["behavioral", "scenario", "behavioral", "hr"],
}

WARN = ("I want to be upfront: the last few answers show some gaps, which is completely normal. "
        "Let's step back and check a few fundamentals so we can see exactly where to focus.")
RECOVER = "Good, your fundamentals look solid. Let's move back up a little."


@dataclass
class Plan:
    action: str = "ask"          # ask | end
    difficulty: int = 2
    change: str = "same"         # up | same | down
    mode: str = "new"
    qtype: str = "technical"
    state_mode: str = "normal"   # normal | fundamentals
    notice: str = ""
    end_reason: str = ""


def _recent(scores, n=3):
    r = scores[-n:]
    w = range(1, len(r) + 1)
    return sum(s * x for s, x in zip(r, w)) / sum(w)


def _base_type(state):
    itype = state.get("interview_type", "adaptive")
    if itype == "hr":
        return "hr"
    if itype == "behavioral":
        return "behavioral"
    return "technical"


def _qtype(state, mode):
    if mode in ("fundamentals", "foundation"):
        return _base_type(state)
    if mode.startswith("follow_up") and state["turns"]:
        return state["turns"][-1]["question_type"]
    itype = state.get("interview_type", "adaptive")
    cycle = TYPE_CYCLES.get(itype, TYPE_CYCLES["adaptive"])
    idx = sum(1 for t in state["turns"] if not t["mode"].startswith("follow_up"))
    return cycle[idx % len(cycle)]


def initial_plan(state):
    start = state["difficulty"]
    d = max(1, start - 1) if start >= 3 else start      # gentle warm-up for stronger levels
    return Plan(difficulty=d, mode="new", qtype=_base_type(state))


def _end(state, reason):
    return Plan(action="end", difficulty=state["difficulty"], end_reason=reason, state_mode=state.get("mode", "normal"))


def decide(state):
    turns = state["turns"]
    n = len(turns)
    scores = [t["evaluation"]["score"] for t in turns]
    last, overall, roll = scores[-1], sum(scores) / n, _recent(scores)
    diff, mode_state = state["difficulty"], state.get("mode", "normal")

    if n >= CFG.max_questions:
        return _end(state, "max_reached")

    if mode_state == "fundamentals":
        fund = [t["evaluation"]["score"] for t in turns if t["mode"] == "fundamentals"]
        if len(fund) < CFG.fundamentals_checks:
            return Plan(difficulty=1, change="same", mode="fundamentals", qtype=_base_type(state), state_mode="fundamentals")
        if sum(fund) / len(fund) < 5:
            return _end(state, "poor_fundamentals")
        return Plan(difficulty=2, change="up", mode="new", qtype=_qtype(state, "new"), notice=RECOVER)

    if n >= 3 and last <= 4 and roll <= 4.0:
        if state.get("poor_warned"):
            return _end(state, "poor_performance")
        return Plan(difficulty=1, change="down", mode="fundamentals", qtype=_base_type(state), state_mode="fundamentals", notice=WARN)

    if n >= CFG.min_questions:
        strong = roll >= 7.5 and overall >= 7.0
        if not strong and n >= CFG.average_stop_at:
            return _end(state, "enough_assessed")

    change = "same"
    if (n == 1 and last >= 9) or (n >= 2 and last >= 8 and roll >= 7.5):
        change = "up"
    elif (n == 1 and last <= 2) or (n >= 2 and last <= 4 and roll <= 4.5):
        change = "down"
    new = max(1, min(5, diff + {"up": 1, "down": -1, "same": 0}[change]))
    change = "up" if new > diff else "down" if new < diff else "same"

    streak = state.get("followup_streak", 0)
    if last >= 8:
        mode = "follow_up_deeper" if streak == 0 else "new"
    elif last >= 5:
        mode = "follow_up_gap" if streak == 0 and turns[-1]["evaluation"]["missing_points"] else "related"
    else:
        mode = "foundation"
    return Plan(difficulty=new, change=change, mode=mode, qtype=_qtype(state, mode))


def apply_plan(state, plan):
    state["difficulty"] = plan.difficulty
    if plan.state_mode == "fundamentals" and state.get("mode") != "fundamentals":
        state["poor_warned"] = True
    state["mode"] = plan.state_mode
    state["followup_streak"] = state.get("followup_streak", 0) + 1 if plan.mode.startswith("follow_up") else 0


def closing_message(reason):
    if reason in ("poor_performance", "poor_fundamentals"):
        return ("Thank you for your effort. I'd like to stop here. I've prepared a report with a clear plan "
                "of what to practise, and I'm confident you can improve quickly with focused work.")
    if reason == "user_ended":
        return "Thanks for your time. I've put together your report from the answers so far."
    return "That brings us to the end of the interview. Thank you, your detailed report is ready."
