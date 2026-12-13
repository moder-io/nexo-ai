import hashlib
import os
import secrets
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet
from fastapi import HTTPException
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    text,
)
from sqlalchemy.orm import declarative_base, sessionmaker

env = os.getenv
engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
DB = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()
vault = Fernet(os.environ["MASTER_KEY"].encode())


def now():
    return int(time.time())


def token():
    return secrets.token_urlsafe(32)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def check(ok, status=400, msg="Solicitud no válida"):
    if not ok:
        raise HTTPException(status, msg)


def local():
    return datetime.now(ZoneInfo(env("TZ", "Europe/Madrid")))


def db():
    with DB() as session:
        yield session


class Row:
    id = Column(Integer, primary_key=True)
    created = Column(Integer, default=now, index=True)

    def data(self):
        return {
            c.name: getattr(self, c.name)
            for c in self.__table__.columns
            if c.name not in {"hash", "otp", "embedding", "secret", "pair"}
        }


class User(Row, Base):
    __tablename__ = "users"
    name = Column(String, unique=True)
    hash = Column(String)
    role = Column(String)
    otp = Column(String)


class Login(Row, Base):
    __tablename__ = "sessions"
    user = Column(Integer, ForeignKey("users.id"))
    hash = Column(String, unique=True)


class Setting(Base):
    __tablename__ = "settings"
    key = Column(String, primary_key=True)
    secret = Column(Text)


def setting(s, key, default=""):
    r = s.get(Setting, key)
    return vault.decrypt(r.secret.encode()).decode() if r else env(key, default)


def save(s, key, value):
    s.merge(Setting(key=key, secret=vault.encrypt(value.encode()).decode()))


class Record(Row, Base):
    __tablename__ = "records"
    kind = Column(String, index=True)
    body = Column(Text)
    due = Column(Integer)
    done = Column(Integer, default=0)
    embedding = Column(Vector().with_variant(JSON, "sqlite"))
    fingerprint = Column(String, unique=True)


class Message(Row, Base):
    __tablename__ = "messages"
    channel = Column(String)
    role = Column(String)
    body = Column(Text)
    model = Column(String)
    tokens = Column(Integer)
    cost = Column(Float)


class Host(Row, Base):
    __tablename__ = "hosts"
    name = Column(String, unique=True)
    pair = Column(String, unique=True)
    hash = Column(String, unique=True)
    seen = Column(Integer)
    metrics = Column(JSON, default=dict)
    allowed = Column(JSON, default=list)


class Sample(Row, Base):
    __tablename__ = "samples"
    host = Column(Integer, index=True)
    metrics = Column(JSON)


class Job(Row, Base):
    __tablename__ = "jobs"
    host = Column(Integer)
    action = Column(String)
    state = Column(String, default="pending")
    result = Column(Text)


class Incident(Row, Base):
    __tablename__ = "incidents"
    host = Column(Integer)
    title = Column(String)
    level = Column(String)
    closed = Column(Integer)
    sent = Column(Integer)


class Rule(Row, Base):
    __tablename__ = "rules"
    trigger = Column(String)
    body = Column(String)
    last = Column(String)


class Log(Row, Base):
    __tablename__ = "logs"
    event = Column(String)


class Receipt(Base):
    __tablename__ = "receipts"
    key = Column(String, primary_key=True)
    created = Column(Integer, default=now)


def audit(s, event):
    s.add(Log(event=event))


def init():
    if engine.dialect.name == "postgresql":
        with engine.begin() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)


class Usage(Row, Base):
    __tablename__ = "usage"
    model = Column(String)
    tokens = Column(Integer)
    cost = Column(Float)
