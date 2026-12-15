"""
CareerGenie AI - Flask pieces the new homepage expects.
Adapt names to your app.py: I could not see your real login route or session keys.
Here the session key is assumed to be session["user_id"]; change it to whatever
your existing login already sets.
"""

from functools import wraps
from urllib.parse import urlparse

from flask import jsonify, redirect, request, session, url_for


# 1) Tell the homepage whether a REAL Flask session exists ------------------
@app.route("/api/auth/status")
def auth_status():
    resp = jsonify(authenticated="user_id" in session)
    resp.headers["Cache-Control"] = "no-store"
    return resp


# 2) Protect every service route -------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            # Direct URL access: go home, open login, come back here afterwards
            return redirect(url_for("home", next=request.path, login=1))
        return view(*args, **kwargs)
    return wrapped

# Usage - add the decorator under each existing route, nothing else changes:
#
# @app.route("/Resume.html")
# @login_required
# def resume(): ...
#
# (same for Aptitude, Coding, Interview, Job-Preparation, Progress-Dashboard,
#  and your resume upload / API endpoints)


# 3) Safe "next" handling inside your EXISTING login route -------------------
def safe_next(target, fallback="/Progress-Dashboard.html"):
    """Only allow same-site relative paths, so 'next' can't be abused."""
    if not target:
        return fallback
    parts = urlparse(target)
    if parts.scheme or parts.netloc or target.startswith("//"):
        return fallback
    return target if target.startswith("/") else "/" + target


# In your existing login POST handler, after the password check succeeds and
# session["user_id"] = ... is set, replace the final redirect with:
#
#     dest = safe_next(request.args.get("next") or request.form.get("next"))
#     if request.args.get("embed") == "1" or request.form.get("embed") == "1":
#         # The form is inside the popup iframe: leave the iframe, go to the service
#         import json
#         return f'<script>window.top.location.href = {json.dumps(dest)};</script>'
#     return redirect(dest)
#
# And make sure the login form posts to the same URL with its query string kept
# (action="" or action="{{ request.full_path }}"), so embed/next survive a failed
# attempt and the existing error messages still show inside the popup.
