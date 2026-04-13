"""Regression tests for session access tracking.

The session's ``accessed`` flag should only be set to ``True`` when
application code explicitly reads or writes the session.  Routes that
never touch the session must not trigger the ``Vary: Cookie`` response
header, because that would defeat HTTP caching for anonymous visitors.
"""

import flask
from flask.globals import app_ctx


def _make_app():
    app = flask.Flask(__name__)
    app.config["SECRET_KEY"] = "testing-key"
    app.config["TESTING"] = True

    @app.get("/no-session")
    def no_session():
        return "hello"

    @app.post("/write-session")
    def write_session():
        flask.session["val"] = flask.request.form["val"]
        return "ok"

    @app.get("/read-session")
    def read_session():
        return flask.session.get("val", "")

    return app


class TestSessionAccessedFlag:
    """Ensure the session ``accessed`` attribute is only ``True`` when
    application code actually uses the session."""

    def test_no_session_access_means_not_accessed(self):
        """A route that never touches ``flask.session`` must leave
        ``accessed`` as ``False``."""
        app = _make_app()
        with app.test_client() as c:
            c.get("/no-session")
            assert not app_ctx._session.accessed

    def test_no_session_access_means_not_modified(self):
        """A route that never touches ``flask.session`` must leave
        ``modified`` as ``False``."""
        app = _make_app()
        with app.test_client() as c:
            c.get("/no-session")
            assert not app_ctx._session.modified

    def test_read_only_session_not_modified(self):
        """Reading from the session sets ``accessed`` but must not set
        ``modified``."""
        app = _make_app()
        client = app.test_client()
        # First write something so there is data to read.
        client.post("/write-session", data={"val": "42"})
        with client:
            client.get("/read-session")
            assert app_ctx._session.accessed
            assert not app_ctx._session.modified


class TestVaryCookieHeader:
    """The ``Vary: Cookie`` header must only appear when the session was
    actually accessed during the request."""

    def test_no_vary_cookie_when_session_unused(self):
        """A route that ignores the session must not add
        ``Vary: Cookie``."""
        app = _make_app()
        client = app.test_client()
        rv = client.get("/no-session")
        assert "cookie" not in rv.vary

    def test_vary_cookie_present_when_session_written(self):
        """Writing to the session must cause ``Vary: Cookie``."""
        app = _make_app()
        client = app.test_client()
        rv = client.post("/write-session", data={"val": "x"})
        assert "cookie" in rv.vary

    def test_no_vary_on_subsequent_unrelated_route(self):
        """After a session-setting request, a route that does *not*
        access the session must still be free of ``Vary: Cookie``."""
        app = _make_app()
        client = app.test_client()
        # Establish a session.
        client.post("/write-session", data={"val": "x"})
        # Now hit a route that ignores the session.
        rv = client.get("/no-session")
        assert "Vary" not in rv.headers
