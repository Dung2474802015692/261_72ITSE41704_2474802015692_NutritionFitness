"""NutriLog: a personal nutrition and fitness logging web application."""
import os
import secrets
from datetime import timedelta

from flask import Flask, abort, render_template, request, session


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        # Without NUTRILOG_SECRET_KEY a random key is used, so sessions end when the app restarts.
        SECRET_KEY=os.environ.get("NUTRILOG_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=os.environ.get("NUTRILOG_DATABASE") or os.path.join(app.instance_path, "nutrilog.sqlite"),
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),   # NFR-03: idle sessions end after 30 minutes
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        CSRF_ENABLED=True,
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    from . import admin, auth, cli, db, views
    db.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(views.bp)
    app.register_blueprint(admin.bp)
    cli.init_app(app)

    @app.before_request
    def check_csrf():
        if request.method == "POST" and app.config["CSRF_ENABLED"]:
            sent, expected = request.form.get("csrf_token", ""), session.get("csrf_token", "")
            # An empty expected token must fail too: a fresh session has none, and "" == "".
            if not expected or not secrets.compare_digest(sent, expected):
                abort(400, "The form has expired. Reload the page and try again.")

    @app.context_processor
    def csrf_token():
        def token():
            if "csrf_token" not in session:
                session["csrf_token"] = secrets.token_urlsafe(32)
            return session["csrf_token"]
        return {"csrf_token": token}

    for code, title in ((400, "Bad request"), (403, "Forbidden"), (404, "Not found"), (500, "Server error")):
        app.register_error_handler(code, _error_page(code, title))

    return app


def _error_page(code: int, title: str):
    def handler(err):
        detail = getattr(err, "description", "") if code != 500 else "Something went wrong. Please try again."
        return render_template("error.html", code=code, title=title, detail=detail), code
    return handler
