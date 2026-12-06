"""Password hashing and opaque, revocable server-side sessions."""
import hashlib
import hmac
import re
import secrets
import time
import uuid

from fastapi import Depends, HTTPException, Request
from . import storage as db

SESSION_TTL = 8 * 60 * 60
COOKIE = "sdp_session"
SESSIONS = {}
ROLES = {"Admin", "Data Scientist", "User"}


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 310000).hex()
    return f"pbkdf2_sha256$310000${salt}${digest}"


def verify_password(password, hashed):
    try:
        _, _, salt, _ = hashed.split("$")
        return hmac.compare_digest(hash_password(password, salt), hashed)
    except (ValueError, AttributeError):
        return False


def public(user):
    return {key: value for key, value in user.items() if key != "password_hash"}


def accounts():
    return db.read_json("users.json", [])


def create_account(name, email, password, role="User"):
    email = email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Enter a valid email address.")
    if not 10 <= len(password) <= 128:
        raise ValueError("Password must contain between 10 and 128 characters.")
    if role not in ROLES or not name.strip():
        raise ValueError("Invalid account details.")
    with db.LOCK:
        users = accounts()
        if any(user["email"] == email for user in users):
            raise ValueError("An account with this email already exists.")
        user = {"id": uuid.uuid4().hex, "name": name.strip(), "email": email, "role": role,
                "active": True, "created_at": db.now(), "password_hash": hash_password(password)}
        users.append(user)
        db.save_json("users.json", users)
        return public(user)


def invalidate(user_id):
    with db.LOCK:
        for token in list(SESSIONS):
            if SESSIONS[token]["user_id"] == user_id:
                del SESSIONS[token]


def current_user(request: Request):
    token = request.cookies.get(COOKIE, "")
    key = hashlib.sha256(token.encode()).hexdigest()
    with db.LOCK:
        session = SESSIONS.get(key)
        if session and session["expires"] > time.time():
            user = next((u for u in accounts() if u["id"] == session["user_id"] and u["active"]), None)
            if user:
                request.state.user = public(user)
                return public(user)
        SESSIONS.pop(key, None)
    raise HTTPException(401, "Please sign in to continue.")


def require(*roles):
    def permission(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, "Your account does not have access to this function.")
        return user
    return permission
