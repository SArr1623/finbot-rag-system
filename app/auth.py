"""
auth.py — JWT authentication + demo user management for FinBot.
In production, replace the in-memory user store with a real database.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
from fastapi import HTTPException, status
from .config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRE_MINUTES, DEMO_USERS

# ── In-memory user store (extends DEMO_USERS at runtime) ─────────────────────
_user_store: dict[str, dict] = dict(DEMO_USERS)


def get_user(username: str) -> Optional[dict]:
    return _user_store.get(username)


def create_user(username: str, password: str, role: str, name: str, department: str) -> dict:
    if username in _user_store:
        raise ValueError(f"User '{username}' already exists")
    from uuid import uuid4
    user = {
        "id": str(uuid4()),
        "password": password,
        "role": role,
        "name": name,
        "department": department,
    }
    _user_store[username] = user
    return user


def delete_user(username: str) -> bool:
    if username not in _user_store:
        return False
    del _user_store[username]
    return True


def list_users() -> list[dict]:
    return [
        {"username": k, "id": v["id"], "role": v["role"], "name": v["name"], "department": v["department"]}
        for k, v in _user_store.items()
    ]


def authenticate_user(username: str, password: str) -> Optional[dict]:
    user = get_user(username)
    if user and user["password"] == password:
        return user
    return None


def create_access_token(username: str, user: dict) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    payload = {
        "sub": username,
        "user_id": user["id"],
        "role": user["role"],
        "name": user["name"],
        "department": user["department"],
        "exp": expire,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
