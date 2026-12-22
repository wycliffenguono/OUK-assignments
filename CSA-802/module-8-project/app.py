"""Real-time school event management API with WebSocket sync and web push."""
import asyncio
import base64
import json
import os
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pywebpush import WebPushException, webpush
from py_vapid import Vapid01
from sqlalchemy import create_engine, text
from cryptography.hazmat.primitives import serialization

BASE = os.path.dirname(os.path.abspath(__file__))
DB_URL = "postgresql+psycopg2://etl_user:etl_pass@localhost:5432/module8_db"
DIST = os.path.join(BASE, "frontend", "dist")
VAPID_PRIVATE = os.path.join(BASE, "vapid_private.pem")
VAPID_PUBLIC = os.path.join(BASE, "vapid_public.pem")
engine = create_engine(DB_URL, pool_pre_ping=True)

app = FastAPI(title="School Event Management API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class ConnectionManager:
    def __init__(self):
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in list(self.active):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


def ensure_vapid():
    if not (os.path.exists(VAPID_PRIVATE) and os.path.exists(VAPID_PUBLIC)):
        vapid = Vapid01()
        vapid.generate_keys()
        vapid.save_key(VAPID_PRIVATE)
        vapid.save_public_key(VAPID_PUBLIC)


def public_key_b64():
    ensure_vapid()
    with open(VAPID_PUBLIC, "rb") as f:
        key = serialization.load_pem_public_key(f.read())
    raw = key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def init_db():
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS events (
                id SERIAL PRIMARY KEY,
                title VARCHAR(200) NOT NULL,
                description TEXT,
                location VARCHAR(200),
                event_date TIMESTAMP NOT NULL,
                capacity INT NOT NULL DEFAULT 100,
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS registrations (
                id SERIAL PRIMARY KEY,
                event_id INT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
                name VARCHAR(120) NOT NULL,
                email VARCHAR(160) NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                UNIQUE (event_id, email)
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS push_subscriptions (
                id SERIAL PRIMARY KEY,
                endpoint TEXT UNIQUE NOT NULL,
                p256dh TEXT NOT NULL,
                auth TEXT NOT NULL
            )
        """))


def row_to_event(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "location": row["location"],
        "event_date": row["event_date"].isoformat(),
        "capacity": row["capacity"],
        "registered": row["registered"],
    }


def fetch_events(conn):
    rows = conn.execute(text("""
        SELECT e.*, COUNT(r.id) AS registered
        FROM events e LEFT JOIN registrations r ON r.event_id = e.id
        GROUP BY e.id ORDER BY e.event_date
    """)).mappings().all()
    return [row_to_event(r) for r in rows]


class EventCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    location: Optional[str] = ""
    event_date: str
    capacity: int = 100


class RegistrationCreate(BaseModel):
    name: str
    email: str


class PushSubscription(BaseModel):
    endpoint: str
    keys: dict


async def send_push(title: str, body: str, url: str = "/"):
    ensure_vapid()
    payload = json.dumps({"title": title, "body": body, "url": url})
    with engine.connect() as conn:
        subs = conn.execute(text("SELECT * FROM push_subscriptions")).mappings().all()
    dead = []
    for sub in subs:
        info = {"endpoint": sub["endpoint"], "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]}}
        try:
            webpush(
                subscription_info=info,
                data=payload,
                vapid_private_key=VAPID_PRIVATE,
                vapid_claims={"sub": "mailto:admin@school.ac.ke"},
                timeout=8,
            )
        except WebPushException as exc:
            if exc.response is not None and exc.response.status_code in (404, 410):
                dead.append(sub["endpoint"])
        except Exception:
            pass
    if dead:
        with engine.begin() as conn:
            for endpoint in dead:
                conn.execute(text("DELETE FROM push_subscriptions WHERE endpoint = :e"), {"e": endpoint})


@app.on_event("startup")
def startup():
    init_db()
    ensure_vapid()


@app.get("/api/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "connections": len(manager.active), "time": datetime.utcnow().isoformat()}


@app.get("/api/events")
def list_events():
    with engine.connect() as conn:
        return fetch_events(conn)


@app.post("/api/events", status_code=201)
async def create_event(event: EventCreate):
    try:
        event_dt = datetime.fromisoformat(event.event_date.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        raise HTTPException(status_code=400, detail="event_date must be ISO format")
    if event.capacity < 1:
        raise HTTPException(status_code=400, detail="capacity must be positive")
    with engine.begin() as conn:
        row = conn.execute(
            text("""
                INSERT INTO events (title, description, location, event_date, capacity)
                VALUES (:t, :d, :l, :dt, :c) RETURNING id
            """),
            {"t": event.title, "d": event.description, "l": event.location, "dt": event_dt, "c": event.capacity},
        ).mappings().one()
        created = next(e for e in fetch_events(conn) if e["id"] == row["id"])
    await manager.broadcast({"type": "event_created", "event": created})
    asyncio.create_task(send_push("New school event", f"{created['title']} on {created['event_date'][:10]}"))
    return created


@app.post("/api/events/{event_id}/register", status_code=201)
async def register(event_id: int, reg: RegistrationCreate):
    with engine.begin() as conn:
        event = conn.execute(text("SELECT * FROM events WHERE id = :id"), {"id": event_id}).mappings().first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")
        count = conn.execute(text("SELECT COUNT(*) FROM registrations WHERE event_id = :id"), {"id": event_id}).scalar()
        if count >= event["capacity"]:
            raise HTTPException(status_code=400, detail="Event is full")
        existing = conn.execute(
            text("SELECT id FROM registrations WHERE event_id = :e AND email = :m"),
            {"e": event_id, "m": reg.email},
        ).first()
        if existing:
            raise HTTPException(status_code=409, detail="Already registered with this email")
        new_id = conn.execute(
            text("INSERT INTO registrations (event_id, name, email) VALUES (:e, :n, :m) RETURNING id"),
            {"e": event_id, "n": reg.name, "m": reg.email},
        ).scalar()
    message = {
        "type": "registration",
        "event_id": event_id,
        "registered": count + 1,
        "registration": {"id": new_id, "name": reg.name, "email": reg.email},
    }
    await manager.broadcast(message)
    return message["registration"]


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await manager.connect(ws)
    try:
        with engine.connect() as conn:
            events = fetch_events(conn)
        await ws.send_json({"type": "snapshot", "events": events})
        while True:
            text_msg = await ws.receive_text()
            if text_msg == "ping":
                await ws.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception:
        manager.disconnect(ws)


@app.get("/api/push/public-key")
def push_public_key():
    return {"publicKey": public_key_b64()}


@app.post("/api/push/subscribe", status_code=201)
def subscribe(sub: PushSubscription):
    keys = sub.keys or {}
    if "p256dh" not in keys or "auth" not in keys:
        raise HTTPException(status_code=400, detail="keys.p256dh and keys.auth are required")
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO push_subscriptions (endpoint, p256dh, auth)
                VALUES (:e, :p, :a)
                ON CONFLICT (endpoint) DO UPDATE SET p256dh = :p, auth = :a
            """),
            {"e": sub.endpoint, "p": keys["p256dh"], "a": keys["auth"]},
        )
    return {"status": "subscribed"}


@app.post("/api/push/test")
async def test_push():
    await send_push("Test notification", "Push notifications are connected.")
    return {"status": "sent"}


if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/sw.js")
    def service_worker():
        return FileResponse(os.path.join(DIST, "sw.js"), media_type="application/javascript")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(DIST, "index.html"))
