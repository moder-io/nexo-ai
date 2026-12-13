import json

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field

from .auth import limit, owner, user
from .db import Host, Job, Sample, audit, check, db, digest, env, now, token

router = APIRouter()


def host(s, id):
    h = s.get(Host, id)
    check(h, 404, "Servidor desconocido")
    return h


class Access(BaseModel):
    name: str = Field(max_length=80, min_length=1)
    allowed: list[str] = Field(default_factory=list, max_length=100)


@router.post("/hosts")
def add(a: Access, s=Depends(db), u=Depends(owner)):
    check(not s.query(Host).filter_by(name=a.name).first(), 409, "Nombre en uso")
    key = token()
    h = Host(name=a.name, pair=digest(key), allowed=a.allowed)
    s.add(h)
    audit(s, "Alta de " + a.name)
    s.commit()
    return {"id": h.id, "pair": key}


@router.put("/hosts/{id}")
def permissions(id: int, a: Access, s=Depends(db), u=Depends(owner)):
    h = host(s, id)
    h.allowed = a.allowed
    audit(s, f"Permisos {id} {a.allowed}")
    s.commit()


@router.delete("/hosts/{id}")
def revoke(id: int, s=Depends(db), u=Depends(owner)):
    h = host(s, id)
    h.hash = h.pair = h.seen = None
    h.allowed = []
    audit(s, f"Revocado {id}")
    s.commit()


@router.post("/agent/pair")
def pair(authorization: str = Header(), s=Depends(db)):
    limit("pair")
    key = token()
    n = (
        s.query(Host)
        .filter(
            Host.pair == digest(authorization.removeprefix("Bearer ")),
            Host.created > now() - 600,
        )
        .update({"pair": None, "hash": digest(key)})
    )
    check(n, 403, "Código no válido o caducado")
    audit(s, "Vinculación de agente")
    s.commit()
    return {"token": key}


class Result(BaseModel):
    id: int
    ok: bool
    output: str = Field(max_length=8000)


class Report(BaseModel):
    metrics: dict
    results: list[Result] = []


@router.post("/agent/report")
def report(r: Report, authorization: str = Header(), s=Depends(db)):
    h = (
        s.query(Host)
        .filter_by(hash=digest(authorization.removeprefix("Bearer ")))
        .with_for_update()
        .first()
    )
    check(h, 403)
    limit(f"host{h.id}", 30)
    m = r.metrics
    check(len(json.dumps(m)) < 250000, 413)
    for k in ("cpu", "ram", "disk", "temp", "up", "down", "errors", "gpu", "power"):
        check(m.get(k) is None or type(m[k]) in (int, float))
    check(
        isinstance(m.get("actions", []), list)
        and all(isinstance(a, str) and len(a) <= 150 for a in m.get("actions", []))
    )
    for k in ("backups", "containers", "web", "smart"):
        check(m.get(k) is None or isinstance(m[k], dict))
    for value in (m.get("backups") or {}).values():
        check(
            value is None or isinstance(value, dict) and type(value.get("time")) is int
        )
    h.seen = now()
    h.metrics = m
    s.add(
        Sample(
            host=h.id,
            metrics={k: v for k, v in m.items() if isinstance(v, (int, float))},
        )
    )
    for result in r.results:
        j = s.query(Job).filter_by(id=result.id, host=h.id, state="sent").first()
        if j:
            j.state = "done" if result.ok else "failed"
            j.result = result.output
            audit(s, f"Resultado #{j.id} {j.state}")
    out = []
    for j in (
        s.query(Job).filter_by(host=h.id, state="approved").order_by(Job.id).limit(1)
    ):
        if (
            j.action in h.allowed
            and j.action in m.get("actions", [])
            and j.created > now() - 300
        ):
            j.state = "sent"
            out.append(j.data())
            audit(s, f"Enviado #{j.id}")
        else:
            j.state = "expired"
    s.commit()
    return out


def permitted(h, action):
    check(
        h.hash and h.seen and now() - h.seen < int(env("STALE_SECONDS", "150")),
        409,
        "Agente sin conexión",
    )
    check(
        action in h.allowed and action in h.metrics.get("actions", []),
        403,
        "Acción no permitida",
    )


def propose(s, id, action):
    h = host(s, id)
    permitted(h, action)
    j = Job(host=id, action=action)
    s.add(j)
    audit(s, f"Propuesta {id} {action}")
    s.flush()
    return j


class Action(BaseModel):
    action: str


@router.post("/hosts/{id}/jobs")
def request(id: int, a: Action, s=Depends(db), u=Depends(owner)):
    j = propose(s, id, a.action)
    s.commit()
    return j.data()


@router.post("/jobs/{id}/confirm")
def confirm(id: int, a: Action, s=Depends(db), u=Depends(owner)):
    j = s.query(Job).filter_by(id=id, state="pending").with_for_update().first()
    check(
        j and j.created > now() - 240 and j.action == a.action,
        409,
        "Propuesta caducada o incorrecta",
    )
    permitted(host(s, j.host), j.action)
    j.state = "approved"
    audit(s, f"{u.name} confirmó #{id} {j.action}")
    s.commit()


@router.get("/history/{id}")
def history(id: int, start: int, end: int, s=Depends(db), u=Depends(user)):
    check(0 < end - start <= 366 * 86400)
    # Última muestra por intervalo, sin interpolar valores ausentes
    from sqlalchemy import Integer, cast, func

    width = max(1, (end - start) // 500)
    sub = (
        s.query(func.max(Sample.id))
        .filter(Sample.host == id, Sample.created.between(start, end))
        .group_by(cast(Sample.created / width, Integer))
    )
    return [
        dict(r.metrics, t=r.created)
        for r in s.query(Sample).filter(Sample.id.in_(sub)).order_by(Sample.created)
    ]
