# Module 8: Real-Time School Event Management

Web application for creating school events, registering students and sending live updates. Real-time sync uses WebSockets. Push notifications use the Web Push API with VAPID keys.

## Files

- `app.py` - FastAPI backend, PostgreSQL (`module8_db`), WebSocket endpoint, push sender.
- `scale_test.py` - opens many WebSocket clients and measures broadcast delivery.
- `frontend/` - Vue app with live event list, registration, browser notifications.
- `vapid_private.pem` and `vapid_public.pem` are generated on first start.
- `report.odt` - project report.

## Run

```bash
source ../.venv/bin/activate
cd module-8-project
uvicorn app:app --port 8018
```

The backend serves the built frontend at `http://127.0.0.1:8018/`. For development, run `npm run dev` in `frontend/` (port 5174, proxy to 8018).

## Test scalability

With the server running:

```bash
python scale_test.py http://127.0.0.1:8018 50
```

 50 connected clients received the broadcast in under 0.2 seconds.

## Push notifications

Click "Enable notifications" in the browser. The page asks for permission, registers a service worker (`/sw.js`) and sends the subscription to `/api/push/subscribe`. The server sends a push when an event is created. Browser push needs a secure context: `localhost` is accepted.

## API

- `GET /api/health` - status and active WebSocket count.
- `GET /api/events`, `POST /api/events`.
- `POST /api/events/{id}/register`.
- `WS /ws` - sends a snapshot on connect, then event and registration updates.
- `GET /api/push/public-key`, `POST /api/push/subscribe`, `POST /api/push/test`.

## Scaling notes

One server process keeps WebSocket connections in memory. For multiple processes or servers, add a message broker such as Redis Pub/Sub so each process rebroadcasts messages. 
