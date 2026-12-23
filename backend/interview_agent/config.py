"""Tunable settings for the interview agent. Override any value with an environment variable."""
import os


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


class _Config:
    @property
    def min_questions(self):          # interview never ends "normally" before this
        return _int("INTERVIEW_MIN_QUESTIONS", 5)

    @property
    def max_questions(self):          # hard cap; follow-ups count towards it
        return max(self.min_questions, _int("INTERVIEW_MAX_QUESTIONS", 15))

    @property
    def average_stop_at(self):        # average performers are assessed after this many questions
        return min(self.max_questions, _int("INTERVIEW_AVERAGE_STOP_AT", 10))

    @property
    def fundamentals_checks(self):    # basic questions asked when a candidate struggles
        return _int("INTERVIEW_FUNDAMENTALS_CHECKS", 3)

    @property
    def max_repeats(self):            # "please repeat" requests per question for unclear speech
        return _int("INTERVIEW_MAX_REPEATS", 2)

    @property
    def gemini_model(self):
        return (
            os.getenv("INTERVIEW_GEMINI_MODEL")
            or os.getenv("GEMINI_MODEL")
            or "gemini-3.5-flash-lite"
        ).strip()


CFG = _Config()

DIFFICULTY_LABELS = {1: "Basic", 2: "Easy", 3: "Intermediate", 4: "Advanced", 5: "Expert"}
LEVEL_START = {"beginner": 1, "junior": 2, "intermediate": 3, "senior": 4}
INTERVIEW_TYPES = {
    "adaptive": "Mixed (Adaptive)",
    "technical": "Technical",
    "hr": "HR",
    "behavioral": "Behavioral",
}

# Optional hints only. Any other role works too: Gemini derives topics from the role name.
ROLE_HINTS = {
    "data analyst": "Python, SQL, Excel, Pandas, NumPy, data cleaning, visualization, statistics, analytical problem solving",
    "python developer": "Python core, OOP, data structures, decorators/generators, testing, APIs, Flask/Django, databases",
    "java developer": "Java core, OOP, collections, concurrency, JVM, Spring, REST, SQL, design patterns",
    "web developer": "HTML, CSS, JavaScript, responsive design, browser APIs, accessibility, performance, REST",
    "full stack developer": "frontend frameworks, backend APIs, databases, authentication, deployment, system design",
    "ai/ml engineer": "ML fundamentals, model evaluation, feature engineering, deep learning, NLP, MLOps, Python libraries",
    "software developer": "OOP, data structures, algorithms, databases, Git, REST APIs, debugging, software design",
    "backend developer": "REST APIs, databases, SQL, authentication, caching, scalability, error handling, testing",
}
