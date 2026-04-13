import functools
from datetime import datetime
from datetime import timedelta
from datetime import timezone

from flask import Blueprint
from flask import current_app
from flask import flash
from flask import g
from flask import redirect
from flask import render_template
from flask import request
from flask import session
from flask import url_for
from werkzeug.security import check_password_hash
from werkzeug.security import generate_password_hash

from .db import get_db

bp = Blueprint("auth", __name__, url_prefix="/auth")

#: Default session timeout in seconds (30 minutes).  Can be overridden
#: via the ``AUTH_SESSION_TIMEOUT`` config key.
DEFAULT_SESSION_TIMEOUT = 1800


def _check_session_timeout(sess, req):
    """Session validator that invalidates sessions older than the
    configured timeout.

    The timeout is read from ``AUTH_SESSION_TIMEOUT`` in the app
    config.  A value of ``None`` disables the check.
    """
    timeout = current_app.config.get(
        "AUTH_SESSION_TIMEOUT", DEFAULT_SESSION_TIMEOUT
    )
    if timeout is None:
        return

    login_ts = sess.get("_login_ts")
    if login_ts is None:
        return

    try:
        login_time = datetime.fromisoformat(login_ts)
    except (TypeError, ValueError):
        # Corrupted timestamp – force re-authentication.
        sess.clear()
        return

    if datetime.now(timezone.utc) - login_time > timedelta(seconds=timeout):
        sess.clear()


@bp.record_once
def _register_session_validator(state):
    """Register the session-timeout validator with the parent app the
    first time this blueprint is registered."""
    state.app.register_session_validator(_check_session_timeout)


def login_required(view):
    """View decorator that redirects anonymous users to the login page.

    Preserves the originally requested URL so that after login the user
    is redirected back to where they intended to go.
    """

    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.url))

        return view(**kwargs)

    return wrapped_view


def _is_safe_redirect(target):
    """Validate that a redirect target is safe (same-origin only).

    Prevents open-redirect attacks by ensuring the target URL points to
    the same host as the current request.
    """
    from urllib.parse import urlparse

    host_url = urlparse(request.host_url)
    redirect_url = urlparse(target)
    return (
        redirect_url.scheme in ("", "http", "https")
        and redirect_url.netloc in ("", host_url.netloc)
    )


def _login_user(user):
    """Set up the session for an authenticated user.

    Stores the user id and the login timestamp in the session. The
    timestamp can be used later for session-age checks.
    """
    session.clear()
    session["user_id"] = user["id"]
    session["_login_ts"] = datetime.now(timezone.utc).isoformat()


@bp.before_app_request
def load_logged_in_user():
    """If a user id is stored in the session, load the user object from
    the database into ``g.user``."""
    user_id = session.get("user_id")

    if user_id is None:
        g.user = None
    else:
        g.user = (
            get_db().execute("SELECT * FROM user WHERE id = ?", (user_id,)).fetchone()
        )


@bp.route("/register", methods=("GET", "POST"))
def register():
    """Register a new user.

    Validates that the username is not already taken. Hashes the
    password for security. On success the user is automatically logged
    in and redirected to the index page.
    """
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        db = get_db()
        error = None

        if not username:
            error = "Username is required."
        elif not password:
            error = "Password is required."

        if error is None:
            try:
                db.execute(
                    "INSERT INTO user (username, password) VALUES (?, ?)",
                    (username, generate_password_hash(password)),
                )
                db.commit()
            except db.IntegrityError:
                # The username was already taken, which caused the
                # commit to fail. Show a validation error.
                error = f"User {username} is already registered."
            else:
                # Auto-login: fetch the newly created user and start a
                # session so the user does not have to log in manually.
                user = db.execute(
                    "SELECT * FROM user WHERE username = ?", (username,)
                ).fetchone()
                _login_user(user)
                return redirect(url_for("index"))

        flash(error)

    return render_template("auth/register.html")


@bp.route("/login", methods=("GET", "POST"))
def login():
    """Log in a registered user by adding the user id to the session.

    Supports a ``next`` query parameter so that the user is redirected
    back to the page they originally requested after a successful login.
    """
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        db = get_db()
        error = None
        user = db.execute(
            "SELECT * FROM user WHERE username = ?", (username,)
        ).fetchone()

        if user is None:
            error = "Incorrect username."
        elif not check_password_hash(user["password"], password):
            error = "Incorrect password."

        if error is None:
            _login_user(user)
            next_url = request.args.get("next")
            if next_url and _is_safe_redirect(next_url):
                return redirect(next_url)
            return redirect(url_for("index"))

        flash(error)

    return render_template("auth/login.html")


@bp.route("/logout")
def logout():
    """Clear the current session, including the stored user id."""
    session.clear()
    return redirect(url_for("index"))
