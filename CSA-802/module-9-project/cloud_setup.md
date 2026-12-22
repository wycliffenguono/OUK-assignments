# Cloud Integration Setup

The system runs locally against a mock cloud service (`mock_cloud.py`). The same code uses real services when environment variables are set.

## 1. Environment variables

| Variable | Use | Local default |
| --- | --- | --- |
| `GOOGLE_SHEETS_WEBHOOK_URL` | URL that receives order rows | `http://127.0.0.1:9001/google-sheets/values/orders:append` |
| `GOOGLE_SHEETS_TOKEN` | Bearer token for the sheet webhook | `cloud-demo-token` |
| `EMAIL_API_URL` | Email service endpoint | `http://127.0.0.1:9001/email/send` |
| `EMAIL_API_KEY` | API key for the email service | `mock-email-key` |
| `SENDGRID_API_KEY` | If set, real SendGrid API is used instead of `EMAIL_API_URL` | not set |
| `EMAIL_FROM` | Sender address for SendGrid | `no-reply@shop.example.com` |
| `PAYMENT_API_URL` | Payment service endpoint | `http://127.0.0.1:9001/payments/charge` |
| `PAYMENT_API_KEY` | API key for the payment service | `mock-payment-key` |
| `OAUTH_CLIENT_ID` | Client ID for the token endpoint | `shop-client` |
| `OAUTH_CLIENT_SECRET` | Client secret for the token endpoint | `shop-secret` |
| `WEBHOOK_API_KEY` | API key required by `/webhooks/payment` | `webhook-secret-key` |

## 2. Google Sheets

1. Create a Google Sheet with one tab named `orders`.
2. In the sheet, open Extensions > Apps Script and add a script that appends the posted values to the sheet and returns JSON. Check the `Authorization` header for your secret token.
3. Deploy the script as a web app. Set access to "Anyone with the link".
4. Copy the web app URL into `GOOGLE_SHEETS_WEBHOOK_URL` and your token into `GOOGLE_SHEETS_TOKEN`.
5. The function `integrations.sync_order_to_sheet` posts `{"values": [...]}` to that URL. This keeps the code unchanged when moving from the mock to Google.

## 3. Email with SendGrid

1. Create a SendGrid account and verify the sender address.
2. Create an API key with mail send permission.
3. Set `SENDGRID_API_KEY` and `EMAIL_FROM` before starting the API. The code switches to the SendGrid API automatically.

## 4. Payments (Stripe-compatible webhook)

1. Create a Stripe account in test mode and get a test API key.
2. Point `PAYMENT_API_URL` and `PAYMENT_API_KEY` to your payment endpoint, or keep the mock for local tests.
3. Configure the Stripe webhook to send `payment_intent.succeeded` events to `POST /webhooks/payment` with header `X-API-Key: <WEBHOOK_API_KEY>`.
4. The webhook is idempotent: repeated `event_id` values are ignored.

## 5. Deploying to AWS (free-tier friendly)

1. Package the FastAPI app with `app.py`, `integrations.py` and a Lambda adapter (for example Mangum).
2. Create an AWS Lambda function (Python 3.11) and upload the package.
3. Create an API Gateway HTTP API with routes `/api/*`, `/oauth/*` and `/webhooks/payment` pointing to the Lambda.
4. Create an RDS PostgreSQL instance (or use Neon/Supabase) and set the `DB_URL` environment variable to it.
5. For retries at scale, move `sync_order` calls to an SQS queue triggered by the order request and let a worker Lambda process the queue. The current code retries in-process with backoff.
6. Store secrets in AWS Secrets Manager or Lambda environment variables.

## 6. Azure and GCP equivalents

- Azure: Azure Functions (Python) + API Management + Azure Database for PostgreSQL. Use Service Bus for the retry queue.
- GCP: Cloud Functions (Python) + Cloud Run + Cloud SQL for PostgreSQL. Use Pub/Sub for the retry queue.

## 7. Local run

```bash
# terminal 1
uvicorn mock_cloud:app --port 9001

# terminal 2
uvicorn app:app --port 8019

# terminal 3
cd frontend && npm run dev
```

Monitoring endpoints need a token from `POST /oauth/token`.
