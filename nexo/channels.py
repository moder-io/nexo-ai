import hmac
import io
import json

import httpx
from fastapi import APIRouter, BackgroundTasks, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.exc import IntegrityError

from .brain import conversation, parse, voice
from .db import DB, Receipt, audit, check, env, setting
from .plugins import invoke

router = APIRouter()


def allowed(name):
    return set(
        filter(None, env(name.upper() + "_USERS", "").replace(" ", "").split(","))
    )


def wa_enabled():
    return env("WHATSAPP_PERMITTED") == "yes"


def tg(method, **kw):
    r = httpx.post(
        "https://api.telegram.org/bot" + env("TELEGRAM_TOKEN") + "/" + method,
        timeout=40,
        **kw,
    )
    r.raise_for_status()
    return r.json()["result"]


def graph(path, **kw):
    r = httpx.request(
        "POST" if kw else "GET",
        "https://graph.facebook.com/" + env("WHATSAPP_VERSION", "v23.0") + "/" + path,
        headers={"Authorization": "Bearer " + env("WHATSAPP_TOKEN")},
        timeout=40,
        **kw,
    )
    r.raise_for_status()
    return r.json()


def send(name, to, text, opus=None, file=False, proactive=False):
    check(to in allowed(name), 403)
    if name == "telegram":
        if file or len(text) > 4000:
            tg(
                "sendDocument",
                data={"chat_id": to},
                files={"document": ("nexo.txt", text.encode(), "text/plain")},
            )
        else:
            tg("sendMessage", json={"chat_id": to, "text": text})
        if opus:
            tg(
                "sendVoice",
                data={"chat_id": to},
                files={"voice": ("voz.ogg", opus, "audio/ogg")},
            )
    else:
        check(wa_enabled(), 403)
        phone = env("WHATSAPP_PHONE")

        def message(kind, payload):
            graph(
                phone + "/messages",
                json={
                    "messaging_product": "whatsapp",
                    "to": to,
                    "type": kind,
                    kind: payload,
                },
            )

        if proactive:
            check(env("WHATSAPP_TEMPLATE"), 409)
            message(
                "template",
                {
                    "name": env("WHATSAPP_TEMPLATE"),
                    "language": {"code": env("WHATSAPP_LANGUAGE", "es")},
                    "components": [
                        {
                            "type": "body",
                            "parameters": [
                                {"type": "text", "text": " ".join(text.split())[:850]}
                            ],
                        }
                    ],
                },
            )
            return

        def upload(kind, filename, data, mime):
            media = graph(
                phone + "/media",
                data={"messaging_product": "whatsapp", "type": mime},
                files={"file": (filename, data, mime)},
            )
            message(
                kind,
                {"id": media["id"]}
                | ({"voice": True} if kind == "audio" else {"filename": filename}),
            )

        if file or len(text) > 4000:
            upload("document", "nexo.txt", text.encode(), "text/plain")
        else:
            message("text", {"body": text})
        if opus:
            upload("audio", "voz.ogg", opus, "audio/ogg")


def download(url, headers):
    with httpx.stream("GET", url, headers=headers, timeout=30) as r:
        r.raise_for_status()
        buf = io.BytesIO()
        for chunk in r.iter_bytes():
            check(buf.tell() + len(chunk) <= 8_000_000, 413)
            buf.write(chunk)
        return buf.getvalue()


def chat(s, body, channel, image=None):
    cmd, _, query = body.partition(" ")
    from .plugins import plugins

    if cmd.startswith("/") and cmd[1:] in plugins:
        external = invoke(s, cmd[1:], query)
        return conversation(
            s, body + " · resume los resultados", channel, image, external
        )
    return conversation(s, body, channel, image)


def process(name, to, m):
    with DB() as s:
        try:
            image = None
            body = m.get("caption", "")
            if name == "telegram":
                body = m.get("text", body)
                media = (
                    m.get("voice")
                    or m.get("audio")
                    or m.get("document")
                    or (m.get("photo") or [None])[-1]
                )
                if media:
                    path = tg("getFile", json={"file_id": media["file_id"]})[
                        "file_path"
                    ]
                    data = download(
                        "https://api.telegram.org/file/bot"
                        + env("TELEGRAM_TOKEN")
                        + "/"
                        + path,
                        {},
                    )
                    extra, image = parse(
                        data, media.get("mime_type", "image/jpeg").split(";")[0]
                    )
                    body += "\n" + extra
            else:
                kind = m["type"]
                media = m[kind]
                if kind == "text":
                    body = media["body"]
                    media = None
                elif kind in ("image", "audio", "document"):
                    meta = graph(media["id"])
                    extra, image = parse(
                        download(
                            meta["url"],
                            {"Authorization": "Bearer " + env("WHATSAPP_TOKEN")},
                        ),
                        meta["mime_type"].split(";")[0],
                    )
                    body = media.get("caption", "") + "\n" + extra
                else:
                    return
            if (
                media
                and not image
                and not media.get("mime_type", "").startswith("audio/")
            ):
                body = "Contenido adjunto:\n" + body
            file = body.startswith("/archivo ")
            reply = chat(
                s,
                (body[9:] if file else body).strip() or "Describe la imagen",
                name + ":" + to,
                image,
            )
            send(name, to, reply, file=file)
            if setting(s, "speak") == "1" and env("OPENAI_KEY") and not file:
                audio = voice(s, reply)
                if name == "telegram":
                    tg(
                        "sendVoice",
                        data={"chat_id": to},
                        files={"voice": ("voz.ogg", audio, "audio/ogg")},
                    )
                else:
                    send(name, to, "🎙", audio)
        except Exception as e:
            s.rollback()
            audit(s, f"Error de canal {name} {type(e).__name__}")
            s.commit()
            try:
                send(
                    name,
                    to,
                    "No pude procesar la solicitud. Revisa los registros del panel.",
                )
            except Exception:
                pass


def enqueue(bg, name, to, id, m):
    if to not in allowed(name):
        return
    with DB() as s:
        try:
            s.add(Receipt(key=name + str(id)))
            s.commit()
        except IntegrityError:
            return
    bg.add_task(process, name, to, m)


@router.post("/hooks/telegram")
async def telegram(request: Request, bg: BackgroundTasks):
    check(
        env("TELEGRAM_SECRET")
        and hmac.compare_digest(
            request.headers.get("x-telegram-bot-api-secret-token", ""),
            env("TELEGRAM_SECRET"),
        ),
        403,
    )
    d = await request.json()
    m = d.get("message", {})
    if m.get("chat", {}).get("type") == "private":
        enqueue(bg, "telegram", str(m["chat"]["id"]), d["update_id"], m)
    return {"ok": True}


@router.get("/hooks/whatsapp", response_class=PlainTextResponse)
def verify(
    mode: str = Query(alias="hub.mode"),
    token: str = Query(alias="hub.verify_token"),
    challenge: str = Query(alias="hub.challenge"),
):
    check(
        wa_enabled()
        and mode == "subscribe"
        and env("WHATSAPP_VERIFY")
        and hmac.compare_digest(token, env("WHATSAPP_VERIFY")),
        403,
    )
    return challenge


@router.post("/hooks/whatsapp")
async def whatsapp(request: Request, bg: BackgroundTasks):
    raw = await request.body()
    check(
        wa_enabled()
        and env("WHATSAPP_SECRET")
        and hmac.compare_digest(
            "sha256="
            + hmac.new(env("WHATSAPP_SECRET").encode(), raw, "sha256").hexdigest(),
            request.headers.get("x-hub-signature-256", ""),
        ),
        403,
    )
    for e in json.loads(raw)["entry"]:
        for c in e["changes"]:
            if c["value"].get("metadata", {}).get("phone_number_id") == env(
                "WHATSAPP_PHONE"
            ):
                for m in c["value"].get("messages", []):
                    enqueue(bg, "whatsapp", m["from"], m["id"], m)
    return {"ok": True}
