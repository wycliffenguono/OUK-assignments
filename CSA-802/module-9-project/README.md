# Module 9: Real-Time Data Synchronization Using Cloud Integration

An e-commerce order service syncs new orders to a Google Sheets style endpoint and sends a confirmation email. Payment is charged through a payment endpoint and a webhook marks orders paid. A monitoring dashboard shows sync state, retries and logs.

## Files

- `app.py` - FastAPI backend, PostgreSQL (`module9_db`), OAuth2 client-credentials token, webhook with API key, retries and monitoring.
- `integrations.py` - HTTP clients for Sheets, email and payment. Uses environment variables to switch from local mock to real services.
- `mock_cloud.py` - local mock cloud service on port 9001 (Sheets, email, payment).
- `cloud_setup.md` - steps for Google Sheets, SendGrid, Stripe and AWS/Azure/GCP deployment.
- `frontend/` - Vue monitoring dashboard.
- `report.odt` - project report.

## Run

```bash
source ../.venv/bin/activate
cd module-9-project
uvicorn mock_cloud:app --port 9001
uvicorn app:app --port 8019
```

Open `http://127.0.0.1:8019/` for the built dashboard or run `npm run dev` in `frontend/` (port 5175). Sign in with the default client id `shop-client` and secret `shop-secret`.

## Flow

1. Client gets a token from `POST /oauth/token` (client credentials).
2. Client creates an order: `POST /api/orders`.
3. Backend stores the order, charges the payment service, then syncs the row to Sheets and sends the confirmation email. Each target is retried up to 3 times with backoff and every attempt is logged.
4. Payment webhook `POST /webhooks/payment` (header `X-API-Key`) is idempotent by `event_id` and runs the same sync.
5. Failed orders can be retried from the dashboard or with `POST /api/orders/{ref}/retry`.

## Monitoring

- `GET /api/monitor/summary`
- `GET /api/orders`
- `GET /api/logs`

All need `Authorization: Bearer <token>`.
