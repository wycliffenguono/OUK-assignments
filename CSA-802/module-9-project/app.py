"""Order integration service with OAuth2 token, API key webhook, retries and monitoring."""
import json
import os
import secrets
import time
import uuid
from datetime import datetime

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import create_engine, text
import integrations

BASE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(BASE, "frontend", "dist")
DB_URL = "postgresql+psycopg2://etl_user:etl_pass@localhost:5432/module9_db"
CLIENT_ID = os.getenv("OAUTH_CLIENT_ID", "shop-client")
CLIENT_SECRET = os.getenv("OAUTH_CLIENT_SECRET", "shop-secret")
WEBHOOK_API_KEY = os.getenv("WEBHOOK_API_KEY", "webhook-secret-key")
engine = create_engine(DB_URL, pool_pre_ping=True)

app = FastAPI(title="Cloud Integration Service", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
bearer = HTTPBearer(auto_error=False)
tokens: dict[str, float] = {}


def init_db():
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                order_ref VARCHAR(40) UNIQUE NOT NULL,
                customer_email VARCHAR(160) NOT NULL,
                item VARCHAR(160) NOT NULL,
                quantity INT NOT NULL,
                amount NUMERIC(10, 2) NOT NULL,
                currency VARCHAR(10) NOT NULL DEFAULT 'USD',
                status VARCHAR(30) NOT NULL DEFAULT 'pending',
                payment_id VARCHAR(80),
                sheet_synced BOOLEAN NOT NULL DEFAULT FALSE,
                email_sent BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS sync_log (
                id SERIAL PRIMARY KEY,
                order_ref VARCHAR(40) NOT NULL,
                target VARCHAR(30) NOT NULL,
                action VARCHAR(30) NOT NULL,
                status VARCHAR(20) NOT NULL,
                attempt INT NOT NULL,
                message TEXT,
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS webhook_events (
                id SERIAL PRIMARY KEY,
                event_id VARCHAR(80) UNIQUE NOT NULL,
                payload JSONB NOT NULL,
                received_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """))


def serialize_order(row):
    out = dict(row)
    out["amount"] = float(out["amount"])
    out["created_at"] = out["created_at"].isoformat()
    out["updated_at"] = out["updated_at"].isoformat()
    return out


def log_sync(order_ref, target, action, status, attempt, message=""):
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO sync_log (order_ref, target, action, status, attempt, message)
                VALUES (:o, :t, :a, :s, :n, :m)
            """),
            {"o": order_ref, "t": target, "a": action, "s": status, "n": attempt, "m": message[:500]},
        )


def get_order(conn, order_ref):
    row = conn.execute(text("SELECT * FROM orders WHERE order_ref = :r"), {"r": order_ref}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Order not found")
    return serialize_order(row)


def with_retry(order_ref, target, action, func, order, max_attempts=3):
    for attempt in range(1, max_attempts + 1):
        try:
            func(order)
            log_sync(order_ref, target, action, "success", attempt)
            return True
        except Exception as exc:
            log_sync(order_ref, target, action, "failed", attempt, f"{type(exc).__name__}: {exc}")
            if attempt < max_attempts:
                time.sleep(0.2 * (2 ** (attempt - 1)))
    return False


def set_flag(order_ref, field, value):
    with engine.begin() as conn:
        conn.execute(
            text(f"UPDATE orders SET {field} = :v, updated_at = NOW() WHERE order_ref = :r"),
            {"v": value, "r": order_ref},
        )


def sync_order(order_ref):
    with engine.connect() as conn:
        order = get_order(conn, order_ref)
    result = {"order_ref": order_ref, "sheet": order["sheet_synced"], "email": order["email_sent"]}
    if not order["sheet_synced"]:
        if with_retry(order_ref, "google_sheets", "append_row", integrations.sync_order_to_sheet, order):
            set_flag(order_ref, "sheet_synced", True)
            result["sheet"] = True
    if not order["email_sent"]:
        if with_retry(order_ref, "email", "send_confirmation", integrations.send_confirmation_email, order):
            set_flag(order_ref, "email_sent", True)
            result["email"] = True
    return result


class TokenRequest(BaseModel):
    client_id: str
    client_secret: str
    grant_type: str = "client_credentials"


class OrderCreate(BaseModel):
    customer_email: str
    item: str
    quantity: int = 1
    amount: float
    currency: str = "USD"


class PaymentEvent(BaseModel):
    event_id: str
    event_type: str = "payment_intent.succeeded"
    order_ref: str
    payment_id: str


def require_token(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    if not creds or creds.credentials not in tokens:
        raise HTTPException(status_code=401, detail="Missing or invalid token")
    if tokens[creds.credentials] < time.time():
        tokens.pop(creds.credentials, None)
        raise HTTPException(status_code=401, detail="Token expired")
    return creds.credentials


@app.on_event("startup")
def startup():
    init_db()


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/oauth/token")
def issue_token(req: TokenRequest):
    if req.client_id != CLIENT_ID or req.client_secret != CLIENT_SECRET or req.grant_type != "client_credentials":
        raise HTTPException(status_code=401, detail="Invalid client credentials")
    token = secrets.token_urlsafe(24)
    tokens[token] = time.time() + 3600
    return {"access_token": token, "token_type": "bearer", "expires_in": 3600}


@app.get("/api/orders")
def list_orders(token: str = Depends(require_token)):
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM orders ORDER BY id DESC")).mappings().all()
    return [serialize_order(r) for r in rows]


@app.post("/api/orders", status_code=201)
def create_order(order: OrderCreate, token: str = Depends(require_token)):
    if order.quantity < 1 or order.amount <= 0:
        raise HTTPException(status_code=400, detail="quantity and amount must be positive")
    order_ref = "ORD-" + uuid.uuid4().hex[:8].upper()
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO orders (order_ref, customer_email, item, quantity, amount, currency)
                VALUES (:r, :e, :i, :q, :a, :c)
            """),
            {
                "r": order_ref,
                "e": order.customer_email,
                "i": order.item,
                "q": order.quantity,
                "a": order.amount,
                "c": order.currency,
            },
        )
    try:
        payment = integrations.charge_payment(order_ref, order.amount, order.currency)
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE orders SET status = 'paid', payment_id = :p, updated_at = NOW() WHERE order_ref = :r"),
                {"p": payment["payment_id"], "r": order_ref},
            )
        log_sync(order_ref, "payment", "charge", "success", 1)
    except Exception as exc:
        log_sync(order_ref, "payment", "charge", "failed", 1, str(exc))
        with engine.begin() as conn:
            conn.execute(text("UPDATE orders SET status = 'payment_failed', updated_at = NOW() WHERE order_ref = :r"), {"r": order_ref})
    with engine.connect() as conn:
        current = get_order(conn, order_ref)
    sync_result = sync_order(order_ref)
    with engine.connect() as conn:
        current = get_order(conn, order_ref)
    return {"order": current, "sync": sync_result}


@app.post("/webhooks/payment")
def payment_webhook(event: PaymentEvent, x_api_key: str = Header(default="")):
    if x_api_key != WEBHOOK_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    with engine.begin() as conn:
        exists = conn.execute(text("SELECT id FROM webhook_events WHERE event_id = :e"), {"e": event.event_id}).first()
        if exists:
            return {"status": "duplicate_ignored"}
        conn.execute(
            text("INSERT INTO webhook_events (event_id, payload) VALUES (:e, CAST(:p AS JSONB))"),
            {"e": event.event_id, "p": json.dumps(event.model_dump())},
        )
        updated = conn.execute(
            text("""
                UPDATE orders SET status = 'paid', payment_id = COALESCE(:p, payment_id), updated_at = NOW()
                WHERE order_ref = :r RETURNING order_ref
            """),
            {"p": event.payment_id, "r": event.order_ref},
        ).first()
    if not updated:
        raise HTTPException(status_code=404, detail="Order not found")
    result = sync_order(event.order_ref)
    return {"status": "processed", "sync": result}


@app.post("/api/orders/{order_ref}/retry")
def retry_order(order_ref: str, token: str = Depends(require_token)):
    with engine.connect() as conn:
        get_order(conn, order_ref)
    return {"order_ref": order_ref, "sync": sync_order(order_ref)}


@app.get("/api/logs")
def logs(token: str = Depends(require_token)):
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM sync_log ORDER BY id DESC LIMIT 100")).mappings().all()
    out = []
    for r in rows:
        item = dict(r)
        item["created_at"] = item["created_at"].isoformat()
        out.append(item)
    return out


@app.get("/api/monitor/summary")
def monitor_summary(token: str = Depends(require_token)):
    with engine.connect() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM orders")).scalar()
        synced = conn.execute(text("SELECT COUNT(*) FROM orders WHERE sheet_synced AND email_sent")).scalar()
        failed = conn.execute(text("SELECT COUNT(*) FROM orders WHERE NOT sheet_synced OR NOT email_sent")).scalar()
        last_log = conn.execute(text("SELECT target, status, message, created_at FROM sync_log ORDER BY id DESC LIMIT 1")).mappings().first()
        attempts = conn.execute(text("SELECT COUNT(*) FROM sync_log")).scalar()
    services = {}
    for name, url in [
        ("google_sheets", integrations.SHEETS_URL),
        ("email", integrations.EMAIL_URL),
        ("payment", integrations.PAYMENT_URL),
    ]:
        base = url.split("/google-sheets")[0].split("/email")[0].split("/payments")[0]
        try:
            httpx.get(base + ("/docs" if name != "email" else "/openapi.json"), timeout=2)
            services[name] = "reachable"
        except Exception:
            services[name] = "unreachable"
    return {
        "total_orders": total,
        "fully_synced": synced,
        "pending_sync": failed,
        "sync_attempts": attempts,
        "last_event": dict(last_log) if last_log else None,
        "services": services,
    }


if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(DIST, "index.html"))
