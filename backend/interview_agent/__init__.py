"""CareerGenie AI - integrated adaptive voice & text interview agent.

Register on the main Flask app:

    from interview_agent import register_interview
    register_interview(app)
"""
from .routes import bp


def register_interview(app, auth_hook=None):
    """Register the interview blueprint on an existing Flask app.

    When auth_hook is omitted, authentication uses the main Flask session
    (`session["user_id"]`) or an optional Bearer JWT.
    """
    if auth_hook is not None:
        app.config["INTERVIEW_AUTH_HOOK"] = auth_hook
    if "interview_agent" not in app.blueprints:
        app.register_blueprint(bp)
    return app
