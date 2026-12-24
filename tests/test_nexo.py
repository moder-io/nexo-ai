import secrets, hmac, hashlib, json
import pyotp, pytest
from nexo import brain, channels
from nexo.db import DB, Host, now, engine
from nexo.scheduler import tick
from agent.main import Collector, execute


def test_login(client):
    assert client.get("/api/state").status_code == 401
    assert (
        client.post(
            "/api/login",
            json={"name": "abc", "password": secrets.token_hex(), "code": "x"},
        ).status_code
        == 403
    )
    client.headers.pop("X-Nexo")
    assert client.post("/api/logout").status_code == 403


def test_viewer(owner):
    cred = {"name": "v", "password": secrets.token_hex()}
    owner.post("/api/users", json=cred)
    owner.post("/api/logout")
    assert owner.post("/api/login", json=cred).status_code == 200
    assert "records" not in owner.get("/api/state").json()
    assert owner.get("/api/export").status_code == 403
    assert owner.post("/api/hosts", json={"name": "test"}).status_code == 403


def test_mfa(owner):
    c = owner.credentials
    key = owner.post("/api/mfa", json={**c, "name": "new"}).json()["secret"]
    code = pyotp.TOTP(key).now()
    assert (
        owner.post("/api/mfa", json={**c, "name": key, "code": code}).status_code == 200
    )
    assert owner.get("/api/state").status_code == 401
    assert owner.post("/api/login", json=c).status_code == 401
    assert owner.post("/api/login", json={**c, "code": code}).status_code == 200


def test_memory(owner):
    for body in ["proyecto", " PROYECTO "]:
        assert owner.post(
            "/api/records", json={"body": body, "kind": "nota"}
        ).is_success
    rows = owner.get("/api/export").json()["records"]
    assert len(rows) == 1
    assert owner.delete("/api/records/" + str(rows[0]["id"])).is_success
    assert not owner.get("/api/export").json()["records"]


def test_vectors(owner, monkeypatch):
    if engine.dialect.name != "postgresql":
        pytest.skip("Requiere pgvector")
    monkeypatch.setattr(
        brain, "embed", lambda t: [0.0, 1.0] if t == "A" else [1.0, 0.0]
    )
    for body in ["B", "A"]:
        owner.post("/api/records", json=dict(body=body, kind="nota"))
    with DB() as s:
        assert brain.recall(s, "X")[0].body == "B"


def connect(owner):
    data = owner.post("/api/hosts", json=dict(name="atlas", allowed=["check"])).json()
    h = {"Authorization": "Bearer " + data["pair"]}
    key = owner.post("/api/agent/pair", headers=h).json()["token"]
    assert owner.post("/api/agent/pair", headers=h).status_code == 403
    return {"Authorization": "Bearer " + key}


def test_jobs(owner):
    h = connect(owner)

    def report():
        return owner.post(
            "/api/agent/report",
            headers=h,
            json={"metrics": {"actions": ["check"], "cpu": 15}},
        )

    assert report().json() == []
    assert owner.post("/api/hosts/1/jobs", json={"action": "x"}).status_code == 403
    a = dict(action="check")
    j = owner.post("/api/hosts/1/jobs", json=a).json()
    assert report().json() == []
    assert owner.post("/api/jobs/1/confirm", json=a).is_success
    assert report().json()[0]["id"] == j["id"]
    assert report().json() == []
    assert owner.post("/api/jobs/1/confirm", json=a).status_code == 409
    assert (
        owner.get(f"/api/history/1?start={now() - 100}&end={now()}").json()[0]["cpu"]
        == 15
    )
    owner.delete("/api/hosts/1")
    assert report().status_code == 403


def test_alerts(owner):
    h = connect(owner)
    owner.post("/api/agent/report", headers=h, json={"metrics": {"cpu": 99}})
    owner.post(
        "/api/records", json={"kind": "recordatorio", "body": "aviso", "due": now() - 1}
    )
    tick()
    tick()
    d = owner.get("/api/state").json()
    assert len(d["incidents"]) == 1
    assert len([l for l in d["logs"] if "Aviso" in l["event"]]) == 2
    with DB() as s:
        s.get(Host, 1).seen = now() - 500
        s.commit()
    tick()
    assert owner.get("/api/state").json()["incidents"][0]["title"] == "Sin conexión"


def test_commands(owner):
    for cmd in ["/tarea comprar", "/automatiza cada día a las 07:15 tareas", "/tareas"]:
        r = owner.post("/api/chat", data={"body": cmd})
        assert r.is_success
    assert r.json() == "comprar"
    assert owner.get("/api/state").json()["rules"][0]["trigger"] == "07:15"
    assert owner.post(
        "/api/chat", files={"file": ("a.txt", b"/tarea inyectada", "text/plain")}
    ).is_success
    assert len(owner.get("/api/state").json()["records"]) == 1


def test_telegram(owner, monkeypatch):
    key = secrets.token_hex()
    monkeypatch.setenv("TELEGRAM_USERS", "1")
    monkeypatch.setenv("TELEGRAM_SECRET", key)
    sent = []
    monkeypatch.setattr(channels, "send", lambda *a, **kw: sent.append(a))
    d = {
        "update_id": 4,
        "message": {"chat": {"type": "private", "id": 1}, "text": "/tareas"},
    }
    path = "/api/hooks/telegram"
    assert owner.post(path, json=d).status_code == 403
    for _ in range(2):
        owner.post(path, json=d, headers={"x-telegram-bot-api-secret-token": key})
    assert len(sent) == 1 and "pendientes" in sent[0][2]


def test_whatsapp(owner, monkeypatch):
    key = secrets.token_hex()
    monkeypatch.setenv("WHATSAPP_USERS", "1")
    monkeypatch.setenv("WHATSAPP_SECRET", key)
    monkeypatch.setenv("WHATSAPP_PHONE", "id")
    sent = []
    monkeypatch.setattr(channels, "send", lambda *a, **kw: sent.append(a))
    m = {"from": "1", "id": "a", "type": "text", "text": {"body": "/tareas"}}
    data = json.dumps(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {"phone_number_id": "id"},
                                "messages": [m],
                            }
                        }
                    ]
                }
            ]
        }
    ).encode()
    headers = {
        "x-hub-signature-256": "sha256="
        + hmac.new(key.encode(), data, hashlib.sha256).hexdigest()
    }
    path = "/api/hooks/whatsapp"
    assert owner.post(path, content=data, headers=headers).status_code == 403
    monkeypatch.setenv("WHATSAPP_PERMITTED", "yes")
    assert owner.post(path, content=data).status_code == 403
    assert owner.post(path, content=data, headers=headers).is_success
    assert "pendientes" in sent[0][2]


def test_collector():
    r = Collector().read({})
    assert 0 <= r["cpu"] <= 100 and r["down"] is None
    assert not execute({}, {"id": 1, "action": "unknown"})["ok"]


def test_limit(owner, monkeypatch):
    cfg = owner.get("/api/state").json()["config"]
    owner.put("/api/config", json={**cfg, "provider": "ollama", "model": "test"})
    monkeypatch.setenv("DAILY_REQUESTS", "1")
    monkeypatch.setattr(brain, "complete", lambda *args: ("hola", 1, 2))
    assert owner.post("/api/chat", data={"body": "hola"}).json() == "hola"
    assert owner.post("/api/chat", data={"body": "otra"}).status_code == 429


def test_natural_commands(owner):
    for command in [
        "Recuérdame en 30 minutos revisar",
        "Avísame si el disco supera el 90 %",
        "Cada día a las 08:30 resumen",
    ]:
        assert owner.post("/api/chat", data={"body": command}).is_success
    data = owner.get("/api/state").json()
    assert data["records"][0]["kind"] == "recordatorio"
    assert {r["trigger"] for r in data["rules"]} == {"08:30", "disk>90"}


def test_cost_after_delete(owner, monkeypatch):
    cfg = owner.get("/api/state").json()["config"]
    owner.put("/api/config", json={**cfg, "provider": "ollama", "model": "test"})
    monkeypatch.setenv("MODEL_PRICES", json.dumps({"ollama/test": [1, 1]}))
    monkeypatch.setenv("DAILY_USD", "0.001")
    monkeypatch.setattr(brain, "complete", lambda *a: ("ok", 500, 600))
    owner.post("/api/chat", data={"body": "hola"})
    owner.delete("/api/messages")
    assert owner.post("/api/chat", data={"body": "otra"}).status_code == 429


def test_local_permissions(monkeypatch):
    from agent.actions import actions

    monkeypatch.setattr("shutil.which", lambda app: "/bin/" + app)
    assert actions({}) == {}
    table = actions(
        {
            "manage_containers": ["db", "--flag"],
            "manage_services": ["proxy"],
            "power_actions": ["reboot"],
        }
    )
    assert "docker.restart.db" in table and "service.stop.proxy" in table
    assert "docker.stop.--flag" not in table and "poweroff" not in table


def test_anomaly(owner):
    from nexo.db import Sample

    with DB() as s:
        s.add(Host(id=1, name="sample", seen=now(), metrics={"cpu": 70}))
        s.add_all(
            [Sample(host=1, metrics={"cpu": value}) for value in [10] * 25 + [70] * 3]
        )
        s.commit()
    tick()
    assert "anómalo" in owner.get("/api/state").json()["incidents"][0]["title"]


def test_plugin(owner, monkeypatch):
    from nexo.plugins import plugins

    monkeypatch.setitem(plugins["tiempo"], "run", lambda q: "Consulta " + q)
    assert owner.get("/api/tools/tiempo").status_code == 403
    owner.put("/api/plugins/tiempo?enabled=true")
    assert owner.get("/api/tools/tiempo?q=Madrid").json() == "Consulta Madrid"


def test_voice_and_invalid_pdf(owner, monkeypatch):
    monkeypatch.setattr(brain, "speech", lambda data, mime: "/tarea audio")
    assert owner.post(
        "/api/chat", files={"file": ("a.webm", b"data", "audio/webm")}
    ).is_success
    assert owner.get("/api/state").json()["records"][0]["body"] == "audio"
    assert (
        owner.post(
            "/api/chat", files={"file": ("file.pdf", b"x", "application/pdf")}
        ).status_code
        == 422
    )


def test_backup_rule_only_notifies_on_newer_marker(owner):
    headers = connect(owner)
    assert owner.post("/api/chat", data={"body": "/automatiza backup Copia lista"}).is_success
    for timestamp, expected in [(100, 0), (None, 0), (90, 0), (100, 0), (110, 1), (110, 1)]:
        backups = {} if timestamp is None else {"db": {"time": timestamp, "ok": True}}
        assert owner.post(
            "/api/agent/report", headers=headers, json={"metrics": {"backups": backups}}
        ).is_success
        tick()
        logs = owner.get("/api/state").json()["logs"]
        assert sum(log["event"] == "Aviso · Copia lista" for log in logs) == expected
