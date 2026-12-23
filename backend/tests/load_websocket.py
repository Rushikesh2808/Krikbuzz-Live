import asyncio
import json
from datetime import datetime, timezone
import httpx
from websockets import connect

API = "http://127.0.0.1:8000"
WS = "ws://127.0.0.1:8000/ws?matchId=demo"

async def latest_seq():
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{API}/api/matches")
        response.raise_for_status()
        return response.json()["matches"][0]["seq"]

async def read_ball(socket):
    while True:
        raw = await asyncio.wait_for(socket.recv(), timeout=10)
        event = json.loads(raw)
        if event["type"] == "ball":
            return event

async def test_reconnection():
    start = await latest_seq()

    async with connect(f"{WS}&since={start}") as socket:
        event = await read_ball(socket)
        last_seq = event["seq"]

    print(f"Disconnected after ball {last_seq}")
    await asyncio.sleep(7)
    cutoff = await latest_seq()

    assert cutoff > last_seq, "No missed deliveries generated"

    async with connect(f"{WS}&since={last_seq}") as socket:
        for expected in range(last_seq + 1, cutoff + 2):
            event = await read_ball(socket)
            assert event["seq"] == expected, "Missing or out-of-order ball"

    print("Reconnection test passed")

async def measure_client(socket, target):
    event = await read_ball(socket)

    while event["seq"] < target:
        event = await read_ball(socket)

    latencies = []

    for expected in range(target, target + 3):
        assert event["seq"] == expected, "Incorrect sequence"
        generated = datetime.fromisoformat(event["timestamp"])
        latency = (datetime.now(timezone.utc) - generated).total_seconds()
        latencies.append(latency)
        if expected < target + 2:
            event = await read_ball(socket)

    return latencies

async def test_load():
    start = await latest_seq()
    clients = await asyncio.gather(
        *(connect(f"{WS}&since={start}") for _ in range(50))
    )

    try:
        print("50 WebSocket clients connected")
        target = await latest_seq() + 1
        results = await asyncio.gather(
            *(measure_client(socket, target) for socket in clients)
        )
        latencies = [value for result in results for value in result]
        print(f"Total deliveries received: {len(latencies)}")
        print(f"Average latency: {sum(latencies)/len(latencies)*1000:.2f} ms")
        print(f"Maximum latency: {max(latencies)*1000:.2f} ms")
        assert len(latencies) == 150
        assert max(latencies) < 1, "Latency exceeded one second"
        print("Load test passed")
    finally:
        await asyncio.gather(
            *(socket.close() for socket in clients),
            return_exceptions=True
        )

async def main():
    await test_reconnection()
    await test_load()

if __name__ == "__main__":
    asyncio.run(main())