import hashlib
import hmac
import os
import sqlite3
import time
import secrets
from contextlib import contextmanager

from fastapi import Header, HTTPException

from .store import DATA

SESSION_TTL_SECONDS = 7 * 24 * 60 * 60


@contextmanager
def _db():
    connection = sqlite3.connect(DATA / "users.db")
    try:
        connection.execute(
            "create table if not exists users(name text primary key, salt blob, hash blob)"
        )
        connection.execute(
            "create table if not exists sessions(token text primary key, name text)"
        )

        columns = {
            row[1] for row in connection.execute("pragma table_info(sessions)")
        }
        if "created_at" not in columns:
            connection.execute("alter table sessions add column created_at integer")
        if "expires_at" not in columns:
            connection.execute("alter table sessions add column expires_at integer")

        # Sessions created by older versions had no expiry and are invalidated.
        connection.execute("update sessions set expires_at=0 where expires_at is null")
        connection.execute(
            "delete from sessions where expires_at <= ?", (int(time.time()),)
        )
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _bearer_token(authorization: str) -> str:
    scheme, separator, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not token.strip():
        raise HTTPException(401, "Please log in.")
    return token.strip()


def register(name: str, password: str) -> None:
    normalized_name = name.strip().lower()
    if not 3 <= len(normalized_name) <= 50:
        raise HTTPException(400, "Username must be between 3 and 50 characters.")
    salt = os.urandom(16)
    try:
        with _db() as connection:
            connection.execute(
                "insert into users values(?,?,?)",
                (normalized_name, salt, _hash(password, salt)),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "That username is taken.")


def login(name: str, password: str) -> str:
    normalized_name = name.strip().lower()
    with _db() as connection:
        row = connection.execute(
            "select salt, hash from users where name=?",
            (normalized_name,),
        ).fetchone()
        if not row or not hmac.compare_digest(_hash(password, row[0]), row[1]):
            raise HTTPException(401, "Wrong username or password.")

        token = secrets.token_urlsafe(32)
        now = int(time.time())
        connection.execute(
            "insert into sessions(token,name,created_at,expires_at) values(?,?,?,?)",
            (_token_digest(token), normalized_name, now, now + SESSION_TTL_SECONDS),
        )
    return token


def current_user(authorization: str = Header(default="")) -> str:
    try:
        token = _bearer_token(authorization)
    except HTTPException:
        raise

    with _db() as connection:
        row = connection.execute(
            "select name from sessions where token=? and expires_at>?",
            (_token_digest(token), int(time.time())),
        ).fetchone()

    if not row:
        raise HTTPException(401, "Your session is invalid or has expired. Please log in.")
    return row[0]


def logout(authorization: str) -> None:
    token = _bearer_token(authorization)
    with _db() as connection:
        connection.execute(
            "delete from sessions where token=?",
            (_token_digest(token),),
        )
