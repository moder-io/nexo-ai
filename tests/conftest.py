import os, tempfile, secrets
from cryptography.fernet import Fernet
import pytest
from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
url = os.getenv("NEXO_TEST_DB", "sqlite:///" + tmp.name + "/test.db")
if not url.startswith("sqlite:") and not url.endswith("/nexo_test"):
    raise RuntimeError("Solo se admite nexo_test")
os.environ.update(
    DATABASE_URL=url,
    MASTER_KEY=Fernet.generate_key().decode(),
    SETUP_TOKEN=secrets.token_hex(),
    SCHEDULER="0",
    COOKIE_SECURE="0",
)
from nexo.main import app
from nexo.db import Base, engine
from nexo.auth import hits


@pytest.fixture()
def client():
    hits.clear()
    Base.metadata.drop_all(engine)
    with TestClient(app, headers={"X-Nexo": "1"}) as c:
        yield c


@pytest.fixture()
def owner(client):
    data = dict(
        name="owner", password=secrets.token_urlsafe(), code=os.environ["SETUP_TOKEN"]
    )
    assert client.post("/api/login", json=data).status_code == 200
    client.credentials = data
    return client
