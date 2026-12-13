import asyncio
import os
from contextlib import asynccontextmanager

import httpx
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import (
    Depends,
    FastAPI,
    Form,
    Request,
    Response,
    UploadFile,
    WebSocket,
)
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth, brain, channels, fleet, plugins, scheduler
from .db import (
    DB,
    Host,
    Incident,
    Job,
    Log,
    Login,
    Message,
    Record,
    Rule,
    Usage,
    User,
    audit,
    check,
    db,
    env,
    init,
    now,
    save,
)


@asynccontextmanager
async def lifespan(app):
    init()
    cron = BackgroundScheduler()
    cron.add_job(scheduler.tick, "interval", seconds=20, max_instances=1)
    if env("SCHEDULER", "1") == "1":
        cron.start()
    yield
    if cron.running:
        cron.shutdown()


app = FastAPI(
    title="NEXO AI",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
)
for router in [auth.router, fleet.router, channels.router, scheduler.router]:
    app.include_router(router, prefix="/api")


@app.middleware("http")
async def protect(req: Request, next):
    if (
        req.method not in ("GET", "HEAD")
        and not req.url.path.startswith(("/api/hooks/", "/api/agent/"))
        and req.headers.get("x-nexo") != "1"
    ):
        return JSONResponse({"detail": "Falta X-Nexo"}, 403)
    if int(req.headers.get("content-length", "0")) > 9_000_000:
        return Response(status_code=413)
    res = await next(req)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["X-Frame-Options"] = "DENY"
    if req.url.path.startswith("/api"):
        res.headers["Cache-Control"] = "no-store"
    else:
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
    return res


@app.exception_handler(httpx.HTTPError)
def upstream(req, exc):
    return JSONResponse({"detail": "Proveedor no disponible"}, 502)


def rows(s, cls, n=100):
    return [r.data() for r in s.query(cls).order_by(cls.id.desc()).limit(n)]


def fleet_state(s):
    return dict(
        hosts=rows(s, Host, 1000),
        incidents=rows(s, Incident),
        stale=int(env("STALE_SECONDS", "150")),
        time=now(),
    )


@app.websocket("/api/live")
async def live(ws: WebSocket):
    from urllib.parse import urlparse

    if urlparse(ws.headers.get("origin", "")).netloc != ws.headers.get("host"):
        return await ws.close()
    await ws.accept()
    try:
        while True:
            with DB() as s:
                if not auth.identify(s, ws.cookies.get("nexo")):
                    return await ws.close(code=4401)
                data = fleet_state(s)
            await ws.send_json(data)
            await asyncio.sleep(5)
    except (RuntimeError, OSError):
        pass


@app.get("/api/state")
def state(s=Depends(db), u=Depends(auth.user)):
    d = fleet_state(s)
    if u.role == "owner":
        d.update(
            records=rows(s, Record, 1000),
            usage=rows(s, Usage),
            messages=rows(s, Message)[::-1],
            jobs=rows(s, Job),
            users=rows(s, User),
            sessions=rows(s, Login),
            logs=rows(s, Log),
            rules=rows(s, Rule),
            policy=scheduler.policy(s),
            config=brain.config(s),
            plugins=plugins.catalog(s),
            channels={
                "telegram": bool(
                    env("TELEGRAM_TOKEN") and channels.allowed("telegram")
                ),
                "whatsapp": bool(channels.wa_enabled() and env("WHATSAPP_TOKEN")),
            },
        )
    return d


@app.get("/api/export")
def export(s=Depends(db), u=Depends(auth.owner)):
    return JSONResponse(
        dict(records=rows(s, Record, None), messages=rows(s, Message, None)),
        headers={"Content-Disposition": "attachment; filename=nexo.json"},
    )


@app.delete("/api/messages")
def clear(s=Depends(db), u=Depends(auth.owner)):
    s.query(Message).delete()
    audit(s, "Historial borrado")
    s.commit()


@app.post("/api/records")
@app.put("/api/records/{id}")
def record(
    item: brain.Item, id: int | None = None, s=Depends(db), u=Depends(auth.owner)
):
    r = brain.remember(s, item, s.get(Record, id) if id else None)
    s.commit()
    return r.data()


@app.delete("/api/records/{id}")
def erase(id: int, s=Depends(db), u=Depends(auth.owner)):
    s.query(Record).filter_by(id=id).delete()
    s.commit()


@app.put("/api/plugins/{name}")
def toggle(name: str, enabled: bool, s=Depends(db), u=Depends(auth.owner)):
    check(name in plugins.plugins)
    save(s, "plugin." + name, str(int(enabled)))
    audit(s, "Plugin " + name + " " + str(enabled))
    s.commit()


@app.get("/api/tools/{name}")
def tool(name: str, q: str = "", s=Depends(db), u=Depends(auth.owner)):
    return plugins.invoke(s, name, q)


class Config(BaseModel):
    provider: str
    model: str = Field(max_length=128)
    personality: str = Field(max_length=3000)
    voice: str
    speak: str


@app.put("/api/config")
def config(c: Config, s=Depends(db), u=Depends(auth.owner)):
    check(c.provider in ["local", *brain.urls])
    for k, v in c.model_dump().items():
        save(s, k, v)
    audit(s, "Cambio de configuración IA")
    s.commit()


@app.post("/api/chat")
def chat(
    body: str = Form(""),
    file: UploadFile | None = None,
    s=Depends(db),
    u=Depends(auth.owner),
):
    auth.limit("chat", 25)
    image = None
    if file:
        data = file.file.read(8000001)
        check(len(data) <= 8000000, 413)
        extra, image = brain.parse(data, file.content_type.split(";")[0])
        if extra and file.content_type.startswith("audio/") and not body:
            body = extra
        elif extra:
            body = "Petición: " + body + "\nDatos adjuntos:\n" + extra
    return channels.chat(s, body or "Describe la imagen", "web", image)


@app.get("/api/voice/{id}")
def speech(id: int, s=Depends(db), u=Depends(auth.owner)):
    auth.limit("voice")
    m = s.get(Message, id)
    check(m and env("OPENAI_KEY"), 409, "Falta OPENAI_KEY")
    return Response(brain.voice(s, m.body), media_type="audio/ogg")


if os.path.isdir("web/dist"):
    app.mount("/", StaticFiles(directory="web/dist", html=True))
