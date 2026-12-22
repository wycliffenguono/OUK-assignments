"""Open many WebSocket clients, create one event, and measure broadcast delivery."""
import asyncio
import sys
import time
import httpx
import websockets

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8018"
CLIENTS = int(sys.argv[2]) if len(sys.argv) > 2 else 50
WS_URL = URL.replace("http", "ws") + "/ws"


async def client(results, index):
    async with websockets.connect(WS_URL) as ws:
        await ws.recv()  # snapshot
        started = time.perf_counter()
        while True:
            msg = await ws.recv()
            if '"event_created"' in msg:
                results[index] = time.perf_counter() - started
                return


async def main():
    results = [None] * CLIENTS
    tasks = [asyncio.create_task(client(results, i)) for i in range(CLIENTS)]
    await asyncio.sleep(1.5)
    start = time.perf_counter()
    async with httpx.AsyncClient() as http:
        res = await http.post(
            URL + "/api/events",
            json={
                "title": f"Scale test {int(time.time())}",
                "description": "Broadcast test",
                "location": "Hall",
                "event_date": "2026-12-31T10:00:00",
                "capacity": 50,
            },
        )
        res.raise_for_status()
    await asyncio.gather(*tasks, return_exceptions=True)
    elapsed = time.perf_counter() - start
    got = [r for r in results if r is not None]
    if got:
        print(f"clients={CLIENTS} delivered={len(got)} total={elapsed:.3f}s max={max(got):.3f}s avg={sum(got)/len(got):.3f}s")
    else:
        print(f"clients={CLIENTS} delivered=0 total={elapsed:.3f}s")


if __name__ == "__main__":
    asyncio.run(main())
