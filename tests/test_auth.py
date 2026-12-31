import sqlite3
import stat

import pytest

from planner.auth import (AuthError, create_session, current_user, logout,
                          user_from_claims)

CLIENT = "my-client-id"
NOW = 1_800_000_000
DAY = 86_400


def claims(**changes):
    base = {"sub": "g-1", "email": "a@example.com", "email_verified": True,
            "aud": CLIENT, "iss": "https://accounts.google.com", "exp": NOW + 600}
    base.update(changes)
    return base


@pytest.fixture
def db(tmp_path):
    return tmp_path / "app.db"


def test_first_login_signs_up_and_second_logs_in(db):
    first = user_from_claims(db, claims(), CLIENT, NOW)
    again = user_from_claims(db, claims(email="new@example.com"), CLIENT, NOW)
    assert first == again


def test_different_google_accounts_are_different_users(db):
    a = user_from_claims(db, claims(), CLIENT, NOW)
    b = user_from_claims(db, claims(sub="g-2"), CLIENT, NOW)
    assert a != b


@pytest.mark.parametrize("bad", [
    {"sub": ""}, {"aud": "other-app"}, {"iss": "https://evil.example"},
    {"exp": NOW - 1}, {"email_verified": False},
])
def test_bad_claims_are_rejected(db, bad):
    with pytest.raises(AuthError):
        user_from_claims(db, claims(**bad), CLIENT, NOW)


def test_session_lasts_seven_days(db, tmp_path):
    session = tmp_path / "session"
    uid = user_from_claims(db, claims(), CLIENT, NOW)
    create_session(db, uid, session, NOW)
    assert current_user(db, session, NOW + 6 * DAY) == uid
    assert current_user(db, session, NOW + 8 * DAY) is None


def test_session_file_is_private_and_token_is_hashed(db, tmp_path):
    session = tmp_path / "session"
    uid = user_from_claims(db, claims(), CLIENT, NOW)
    create_session(db, uid, session, NOW)
    token = session.read_text().strip()
    assert len(token) >= 32
    assert stat.S_IMODE(session.stat().st_mode) == 0o600
    with sqlite3.connect(db) as con:
        assert token not in "\n".join(con.iterdump())


def test_forged_and_logged_out_sessions_fail(db, tmp_path):
    session = tmp_path / "session"
    uid = user_from_claims(db, claims(), CLIENT, NOW)
    create_session(db, uid, session, NOW)
    token = session.read_text()
    logout(db, session)
    assert not session.exists()
    session.write_text(token)  # replaying an old token must not work
    assert current_user(db, session, NOW) is None
    session.write_text("forged")
    assert current_user(db, session, NOW) is None


def test_no_session_file(db, tmp_path):
    assert current_user(db, tmp_path / "nothing", NOW) is None
