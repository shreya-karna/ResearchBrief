import hashlib
import hmac
import os
import secrets
import sqlite3

from fastapi import Header, HTTPException

from .store import DATA


def _db():
    c = sqlite3.connect(DATA / "users.db")
    c.execute("create table if not exists users(name text primary key, salt blob, hash blob)")
    c.execute("create table if not exists sessions(token text primary key, name text)")
    return c


def _hash(pw: str, salt: bytes) -> bytes:
    return hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1)


def register(name: str, pw: str) -> None:
    salt = os.urandom(16)
    try:
        with _db() as c:
            c.execute("insert into users values(?,?,?)", (name.lower(), salt, _hash(pw, salt)))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "That username is taken.")


def login(name: str, pw: str) -> str:
    with _db() as c:
        row = c.execute("select salt, hash from users where name=?", (name.lower(),)).fetchone()
        if not row or not hmac.compare_digest(_hash(pw, row[0]), row[1]):
            raise HTTPException(401, "Wrong username or password.")
        token = secrets.token_urlsafe(32)
        c.execute("insert into sessions values(?,?)", (token, name.lower()))
    return token


def current_user(authorization: str = Header(default="")) -> str:
    with _db() as c:
        row = c.execute("select name from sessions where token=?", (authorization.removeprefix("Bearer "),)).fetchone()
    if not row:
        raise HTTPException(401, "Please log in.")
    return row[0]
