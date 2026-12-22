"""HTTP clients for Google Sheets, email and payment services.

By default these call the local mock cloud service. Set the environment
variables to point at real services.
"""
import os
import httpx

SHEETS_URL = os.getenv("GOOGLE_SHEETS_WEBHOOK_URL", "http://127.0.0.1:9001/google-sheets/values/orders:append")
SHEETS_TOKEN = os.getenv("GOOGLE_SHEETS_TOKEN", "cloud-demo-token")
EMAIL_URL = os.getenv("EMAIL_API_URL", "http://127.0.0.1:9001/email/send")
EMAIL_API_KEY = os.getenv("EMAIL_API_KEY", "mock-email-key")
PAYMENT_URL = os.getenv("PAYMENT_API_URL", "http://127.0.0.1:9001/payments/charge")
PAYMENT_API_KEY = os.getenv("PAYMENT_API_KEY", "mock-payment-key")
TIMEOUT = 5


def sync_order_to_sheet(order):
    row = [
        order["order_ref"],
        order["customer_email"],
        order["item"],
        order["quantity"],
        order["amount"],
        order["status"],
    ]
    res = httpx.post(SHEETS_URL, json={"values": row}, headers={"Authorization": f"Bearer {SHEETS_TOKEN}"}, timeout=TIMEOUT)
    res.raise_for_status()
    return res.json()


def send_confirmation_email(order):
    if os.getenv("SENDGRID_API_KEY"):
        res = httpx.post(
            "https://api.sendgrid.com/v3/mail/send",
            headers={"Authorization": f"Bearer {os.getenv('SENDGRID_API_KEY')}", "Content-Type": "application/json"},
            json={
                "personalizations": [{"to": [{"email": order["customer_email"]}]}],
                "from": {"email": os.getenv("EMAIL_FROM", "no-reply@shop.example.com")},
                "subject": f"Order {order['order_ref']} confirmed",
                "content": [{
                    "type": "text/plain",
                    "value": f"Thank you. Order {order['order_ref']} for {order['quantity']} x {order['item']} is confirmed. Total: {order['amount']}.",
                }],
            },
            timeout=TIMEOUT,
        )
        res.raise_for_status()
        return {"status": "sent"}
    res = httpx.post(
        EMAIL_URL,
        json={
            "to": order["customer_email"],
            "subject": f"Order {order['order_ref']} confirmed",
            "body": f"Thank you. Order {order['order_ref']} for {order['quantity']} x {order['item']} is confirmed. Total: {order['amount']}.",
        },
        headers={"X-Api-Key": EMAIL_API_KEY},
        timeout=TIMEOUT,
    )
    res.raise_for_status()
    return res.json()


def charge_payment(order_ref, amount, currency="USD"):
    res = httpx.post(
        PAYMENT_URL,
        json={"order_ref": order_ref, "amount": amount, "currency": currency},
        headers={"X-Api-Key": PAYMENT_API_KEY},
        timeout=TIMEOUT,
    )
    res.raise_for_status()
    return res.json()
