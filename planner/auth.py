import hashlib
import os
import secrets
import sqlite3
from pathlib import Path
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from google_auth_oauthlib.flow import InstalledAppFlow
from .db import get_db

class AuthError(Exception):
    pass

def login(client_secrets_file: Path, db_path: Path, session_file: Path, now: int) -> None:
    if not client_secrets_file.exists():
        raise AuthError(f"Missing {client_secrets_file}. Please download it from Google Cloud Console.")

    flow = InstalledAppFlow.from_client_secrets_file(
        str(client_secrets_file),
        scopes=["openid", "https://www.googleapis.com/auth/userinfo.email"],
    )

    # This will open the system browser
    credentials = flow.run_local_server(
        host="127.0.0.1",
        port=0,
        authorization_prompt_message="Please authorize the app in your browser.",
        success_message="Authorization successful! You can close this window.",
        open_browser=True
    )

    id_info = id_token.verify_oauth2_token(
        credentials.id_token,
        google_requests.Request(),
        flow.client_config["client_id"]
    )

    if id_info["iss"] not in ["accounts.google.com", "https://accounts.google.com"]:
        raise AuthError("Wrong issuer.")

    if not id_info.get("email_verified"):
        raise AuthError("Email not verified.")

    user_id = user_from_claims(db_path, id_info, flow.client_config["client_id"], now)
    create_session(db_path, user_id, session_file, now)
    print(f"Successfully logged in as {id_info['email']}")

def user_from_claims(db_path: Path, claims: dict, client_id: str, now: int) -> int:
    # Validation is expected to be done before calling this in the real flow,
    # but we'll ensure sub is present.
    if claims.get("aud") != client_id:
        raise AuthError("Token was issued for a different app")
    if claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise AuthError("Token was not issued by Google")
    if claims.get("exp", 0) <= now:
        raise AuthError("Token has expired")
    sub = claims.get("sub")
    email = claims.get("email")
    email_verified = claims.get("email_verified")

    if not sub or not email or not email_verified:
        raise AuthError("Invalid claims: sub, email, and email_verified are required.")

    conn = get_db(db_path)
    try:
        # Create user if not exists
        conn.execute(
            "INSERT INTO users (google_sub, email) VALUES (?, ?) ON CONFLICT(google_sub) DO UPDATE SET email=excluded.email",
            (sub, email)
        )
        user_id = conn.execute("SELECT id FROM users WHERE google_sub = ?", (sub,)).fetchone()["id"]
        conn.commit()
        return user_id
    finally:
        conn.close()

def create_session(db_path: Path, user_id: int, session_file: Path, now: int) -> None:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires_at = now + (7 * 24 * 60 * 60)

    # Save to DB
    conn = get_db(db_path)
    try:
        conn.execute(
            "INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
            (user_id, token_hash, expires_at)
        )
        conn.commit()
    finally:
        conn.close()

    # Save to local file
    session_file.parent.mkdir(parents=True, exist_ok=True)
    session_file.write_text(token)
    session_file.chmod(0o600)

def current_user(db_path: Path, session_file: Path, now: int) -> int | None:
    if not session_file.exists():
        return None

    token = session_file.read_text().strip()
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    conn = get_db(db_path)
    try:
        row = conn.execute(
            "SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (token_hash, now)
        )
        result = row.fetchone()
        return result["user_id"] if result else None
    finally:
        conn.close()

def logout(db_path: Path, session_file: Path) -> None:
    if not session_file.exists():
        return

    token = session_file.read_text().strip()
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    conn = get_db(db_path)
    try:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        conn.commit()
    finally:
        conn.close()

    if session_file.exists():
        session_file.unlink()
