import statistics
import hmac
import re

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field

from .auth import owner
from .channels import allowed, send
from .db import (
    DB,
    Host,
    Incident,
    Job,
    Login,
    Receipt,
    Record,
    Rule,
    Sample,
    audit,
    check,
    db,
    digest,
    env,
    local,
    now,
    save,
    setting,
)
from .plugins import invoke

router = APIRouter()


class Policy(BaseModel):
    cpu: int = Field(90, ge=1, le=100)
    ram: int = Field(90, ge=1, le=100)
    disk: int = Field(90, ge=1, le=100)
    temp: int = Field(85, ge=1, le=150)
    errors: int = Field(5, ge=1)
    anomalies: bool = True
    cooldown: int = Field(60, ge=1)
    start: int = Field(0, ge=0, le=23)
    end: int = Field(24, ge=1, le=24)
    priority: str = Field("alta", pattern="^(alta|media|baja)$")
    telegram: bool = True
    whatsapp: bool = False


def policy(s):
    return Policy.model_validate_json(setting(s, "policy", "{}"))


@router.put("/policy")
def change(p: Policy, s=Depends(db), u=Depends(owner)):
    check(p.start < p.end)
    save(s, "policy", p.model_dump_json())
    s.commit()


def notify(s, body, p):
    audit(s, "Aviso · " + body[:1000])
    for name in ("telegram", "whatsapp"):
        if getattr(p, name):
            for to in allowed(name):
                try:
                    send(name, to, body, proactive=True)
                except Exception:
                    audit(s, "Fallo de envío · " + name)


def schedule(s, text):
    if m := re.fullmatch(
        r"avísame si (?:el |la )?(disco|cpu|ram|temperatura) (?:supera|supera el|pasa de) (\d{1,3}) ?(?:%|°C)?",
        text,
        re.I,
    ):
        metric = {"disco": "disk", "temperatura": "temp"}.get(
            m[1].lower(), m[1].lower()
        )
        text = f"{metric}>{m[2]} Umbral superado · {m[1]}"
    if text.lower().startswith("avísame cuando termine una copia"):
        text = "backup Copia finalizada"
    m = re.fullmatch(
        r"(?:cada día a las |diario )?([01]?\d|2[0-3]):([0-5]\d) (.+)", text, re.I
    )
    if m:
        trigger = f"{int(m[1]):02}:{m[2]}"
        body = m[3]
    else:
        m = re.fullmatch(
            r"(webhook/[\w-]+|agenda|gmail|alerta|backup|(?:cpu|ram|disk|temp|gpu|power)[<>]\d+) (.+)",
            text,
        )
        check(
            m,
            422,
            "Usa cada día a las 08:00 resumen, cpu>90 mensaje o webhook/nombre mensaje",
        )
        trigger, body = m.groups()
    r = Rule(trigger=trigger, body=body)
    s.add(r)
    s.flush()
    return r


class Automation(BaseModel):
    text: str = Field(max_length=500)


@router.post("/rules")
def create(a: Automation, s=Depends(db), u=Depends(owner)):
    r = schedule(s, a.text)
    s.commit()
    return r.data()


@router.delete("/rules/{id}")
def remove(id: int, s=Depends(db), u=Depends(owner)):
    s.query(Rule).filter_by(id=id).delete()
    s.commit()


@router.post("/hooks/event/{name}")
def event(name: str, authorization: str = Header(), s=Depends(db)):
    check(
        env("EVENT_TOKEN")
        and hmac.compare_digest(authorization, "Bearer " + env("EVENT_TOKEN")),
        403,
    )
    for rule in s.query(Rule).filter_by(trigger="webhook/" + name):
        notify(s, rule.body, policy(s))
    s.commit()


def problems(h, p):
    if not h.seen:
        return []
    if now() - h.seen > int(env("STALE_SECONDS", "150")):
        return ["Sin conexión"]
    m = h.metrics
    out = [
        k + " ≥ " + str(getattr(p, k))
        for k in ("cpu", "ram", "temp", "disk", "errors")
        if (m.get(k) or 0) >= getattr(p, k)
    ]
    for k, field in [
        ("containers", "state"),
        ("web", "ok"),
        ("backups", "ok"),
        ("smart", None),
    ]:
        items = m.get(k)
        if not isinstance(items, dict):
            continue
        for name, data in items.items():
            val = data.get(field) if field and isinstance(data, dict) else data
            if val is False or (field == "state" and val and val != "running"):
                out.append(k + " · " + name)
    return out


def anomalous(s, h):
    if not h.seen or now() - h.seen > int(env("STALE_SECONDS", "150")):
        return []
    samples = (
        s.query(Sample.metrics)
        .filter(Sample.host == h.id, Sample.created > now() - 3600)
        .order_by(Sample.id.desc())
        .limit(63)
        .all()
    )
    out = []
    for field in ("cpu", "ram"):
        values = [row.metrics.get(field) for row in samples]
        baseline = [v for v in values[3:] if v is not None]
        if len(baseline) < 20:
            continue
        cutoff = statistics.mean(baseline) + max(20, 3 * statistics.pstdev(baseline))
        if all(v is not None and v > cutoff for v in values[:3]):
            out.append("Aumento anómalo · " + field)
    return out


def tick():
    with DB() as s:
        p = policy(s)
        t = local()
        alerts = []
        hosts = s.query(Host).all()
        for h in hosts:
            current = problems(h, p) + (anomalous(s, h) if p.anomalies else [])
            active = {
                i.title: i for i in s.query(Incident).filter_by(host=h.id, closed=None)
            }
            for title, i in active.items():
                if title not in current:
                    i.closed = now()
            for title in current:
                i = active.get(title)
                if not i:
                    i = Incident(host=h.id, title=title, level=p.priority)
                    s.add(i)
                if p.start <= t.hour < p.end and (
                    not i.sent or now() - i.sent >= 60 * p.cooldown
                ):
                    alerts.append(f"{h.name} · {title}")
                    i.sent = now()
        if alerts:
            notify(s, p.priority.upper() + "\n" + "\n".join(alerts), p)
        for r in s.query(Record).filter(
            Record.due <= now(),
            Record.done == 0,
            Record.kind.in_(["recordatorio", "evento"]),
        ):
            notify(s, r.body, p)
            r.done = 1
        for r in s.query(Rule):
            trigger = r.trigger
            key = None
            body = r.body
            if trigger == t.strftime("%H:%M"):
                key = t.date().isoformat()
            elif trigger == "alerta" and alerts:
                key = str(now())
                body += " · " + ", ".join(alerts)
            elif trigger in ("gmail", "agenda") and (
                not r.last or r.last.split("|")[0] != str(now() // 300)
            ):
                try:
                    data = invoke(s, trigger, "")
                    fp = digest(data)
                    old = r.last
                    r.last = str(now() // 300) + "|" + fp
                    if old and not old.endswith(fp):
                        notify(s, body + " · " + data[:800], p)
                except Exception:
                    r.last = str(now() // 300) + "|error"
                    audit(s, "No disponible · " + trigger)
                continue
            elif trigger == "backup":
                latest = max(
                    (
                        v["time"]
                        for h in hosts
                        for v in (h.metrics.get("backups") or {}).values()
                        if isinstance(v, dict) and v.get("time", 0) > 0
                    ),
                    default=0,
                )
                if not r.last:
                    r.last = str(latest)
                elif latest > int(r.last):
                    key = str(latest)
            elif m := re.fullmatch(r"(\w+)([<>])(\d+)", trigger):
                names = [
                    h.name
                    for h in hosts
                    if h.seen
                    and now() - h.seen < int(env("STALE_SECONDS", "150"))
                    and (v := h.metrics.get(m[1])) is not None
                    and (v > int(m[3]) if m[2] == ">" else v < int(m[3]))
                ]
                if names:
                    key = ", ".join(names)
                    body += " · " + key
                else:
                    r.last = None
            if key and key != r.last:
                if body == "resumen":
                    body = (
                        "\n".join(
                            h.name
                            + " · "
                            + (
                                ", ".join(problems(h, p))
                                or (
                                    "CPU " + str(h.metrics.get("cpu", "N/D")) + "%"
                                    if h.seen
                                    else "Sin datos"
                                )
                            )
                            for h in hosts
                        )
                        or "Sin servidores"
                    )
                if body == "tareas":
                    body = (
                        "\n".join(
                            x.body
                            for x in s.query(Record).filter_by(kind="tarea", done=0)
                        )
                        or "Sin tareas"
                    )
                notify(s, body, p)
                r.last = key
        s.query(Job).filter(
            Job.state.in_(["pending", "approved"]), Job.created < now() - 300
        ).update({"state": "expired"})
        s.query(Login).filter(Login.created < now() - 43200).delete()
        s.query(Receipt).filter(Receipt.created < now() - 604800).delete()
        s.query(Sample).filter(
            Sample.created < now() - 86400 * int(env("HISTORY_DAYS", "90"))
        ).delete()
        s.commit()
