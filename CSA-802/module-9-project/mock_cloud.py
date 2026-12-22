"""Local stand-in for cloud services: Google Sheets webhook, email API, payment gateway."""
import json
import os
import time
import uuid
from datetime import datetime
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from typing import Any

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "outputs")
os.makedirs(OUT, exist_ok=True)

app = FastAPI(title="Mock Cloud Services", version="1.0.0")
SHEET_TOKEN = "cloud-demo-token"
EMAIL_API_KEY = "mock-email-key"
PAYMENT_API_KEY = "mock-payment-key"


def store(name, record):
    path = os.path.join(OUT, name)
    data = []
    if os.path.exists(path):
        with open(path) as f:
            data = json.load(f)
    data.append(record)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


class SheetRow(BaseModel):
    values: list[Any]


class Email(BaseModel):
    to: str
    subject: str
    body: str


class Charge(BaseModel):
    order_ref: str
    amount: float
    currency: str = "USD"


@app.post("/google-sheets/values/orders:append")
def append_sheet(row: SheetRow, authorization: str = Header(default="")):
    if authorization != f"Bearer {SHEET_TOKEN}":
        raise HTTPException(status_code=401, detail="Invalid token")
    record = {"row": row.values, "time": datetime.utcnow().isoformat()}
    store("google_sheet_rows.json", record)
    return {"updatedRows": 1, "row": row.values}


@app.get("/google-sheets/values/orders")
def get_sheet(authorization: str = Header(default="")):
    if authorization != f"Bearer {SHEET_TOKEN}":
        raise HTTPException(status_code=401, detail="Invalid token")
    path = os.path.join(OUT, "google_sheet_rows.json")
    if not os.path.exists(path):
        return {"rows": []}
    with open(path) as f:
        return {"rows": json.load(f)}


@app.post("/email/send")
def send_email(email: Email, x_api_key: str = Header(default="")):
    if x_api_key != EMAIL_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    record = {"id": f"msg_{uuid.uuid4().hex[:10]}", **email.model_dump(), "time": datetime.utcnow().isoformat()}
    store("emails.json", record)
    return {"id": record["id"], "status": "queued"}


@app.post("/payments/charge")
def charge(payment: Charge, x_api_key: str = Header(default="")):
    if x_api_key != PAYMENT_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return {
        "payment_id": f"pay_{uuid.uuid4().hex[:12]}",
        "order_ref": payment.order_ref,
        "amount": payment.amount,
        "currency": payment.currency,
        "status": "succeeded",
        "time": int(time.time()),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=9001)
