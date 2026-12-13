import secrets
import threading
from collections import defaultdict, deque

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from .db import Login, User, audit, check, db, digest, env, now, token, vault

router = APIRouter()
hasher = PasswordHasher()
lock = threading.Lock()
hits = defaultdict(deque)


def limit(key, n=10):
    with lock:
        q = hits[key]
        while q and q[0] < now() - 60:
            q.popleft()
        check(len(q) < n, 429, "Demasiadas solicitudes")
        q.append(now())


def identify(s, cookie):
    r = s.query(Login).filter_by(hash=digest(cookie or "")).first()
    if r and r.created > now() - 43200:
        return s.get(User, r.user)


def user(request: Request, s=Depends(db)):
    u = identify(s, request.cookies.get("nexo"))
    check(u, 401, "Inicia sesión")
    return u


def owner(u=Depends(user)):
    check(u.role == "owner", 403, "Solo propietario")
    return u


class Credentials(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=12, max_length=256)
    code: str = ""


def create(s, c, role):
    check(not s.query(User).filter_by(name=c.name).first(), 409)
    u = User(name=c.name, hash=hasher.hash(c.password), role=role)
    s.add(u)
    s.flush()
    return u


@router.get("/status")
def status(request: Request, s=Depends(db)):
    u = identify(s, request.cookies.get("nexo"))
    return {
        "setup": not s.query(User).first(),
        "user": u.data() | {"mfa": bool(u.otp)} if u else None,
    }


@router.post("/login")
def login(c: Credentials, response: Response, request: Request, s=Depends(db)):
    limit(request.client.host)
    with lock:
        if not s.query(User).first():
            check(
                env("SETUP_TOKEN")
                and secrets.compare_digest(c.code, env("SETUP_TOKEN")),
                403,
                "Código inicial incorrecto",
            )
            u = create(s, c, "owner")
        else:
            u = s.query(User).filter_by(name=c.name).first()
            try:
                ok = u and hasher.verify(u.hash, c.password)
            except VerificationError:
                ok = False
            check(
                ok
                and (
                    not u.otp
                    or pyotp.TOTP(vault.decrypt(u.otp.encode()).decode()).verify(c.code)
                ),
                401,
                "Credenciales incorrectas",
            )
        key = token()
        s.add(Login(user=u.id, hash=digest(key)))
        audit(s, f"Acceso de {u.name}")
        s.commit()
    response.set_cookie(
        "nexo",
        key,
        max_age=43200,
        secure=env("COOKIE_SECURE", "1") == "1",
        httponly=True,
        samesite="strict",
    )
    return u.data()


@router.post("/logout")
def logout(response: Response, request: Request, s=Depends(db)):
    s.query(Login).filter_by(hash=digest(request.cookies.get("nexo", ""))).delete()
    s.commit()
    response.delete_cookie("nexo")


@router.post("/users")
def viewer(c: Credentials, s=Depends(db), u=Depends(owner)):
    create(s, c, "viewer")
    audit(s, "Alta de observador")
    s.commit()


@router.delete("/users/{uid}")
def remove(uid: int, s=Depends(db), u=Depends(owner)):
    check(uid != u.id)
    s.query(Login).filter_by(user=uid).delete()
    s.query(User).filter_by(id=uid).delete()
    audit(s, "Baja de observador")
    s.commit()


@router.delete("/sessions/{sid}")
def revoke(sid: int, s=Depends(db), u=Depends(owner)):
    s.query(Login).filter_by(id=sid).delete()
    audit(s, "Sesión revocada")
    s.commit()


@router.post("/mfa")
def mfa(c: Credentials, s=Depends(db), u=Depends(owner)):
    limit("mfa")
    try:
        hasher.verify(u.hash, c.password)
    except VerificationError:
        check(False, 403)
    if u.otp:
        check(pyotp.TOTP(vault.decrypt(u.otp.encode()).decode()).verify(c.code), 403)
        u.otp = None
    elif c.name == "new":
        return {"secret": pyotp.random_base32()}
    else:
        check(
            len(c.name) == 32
            and all(ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for ch in c.name)
            and pyotp.TOTP(c.name).verify(c.code),
            400,
            "Código incorrecto",
        )
        u.otp = vault.encrypt(c.name.encode()).decode()
    s.query(Login).filter_by(user=u.id).delete()
    audit(s, "Cambio de MFA")
    s.commit()
