import asyncio
import json
import statistics
import time
import httpx
import websockets


async def run_load_test(
    base_http: str = "http://127.0.0.1:8000",
    base_ws: str = "ws://127.0.0.1:8000",
    num_clients: int = 50,
    num_broadcasts: int = 5,
) -> dict:
    received_seqs: list[list[int]] = [[] for _ in range(num_clients)]
    latencies_ms: list[float] = []
    connected_count = 0
    errors = 0
    broadcast_times: dict[int, float] = {}
    recv_records: list[tuple[int, float]] = []

    async def client_worker(idx: int, ready_event: asyncio.Event, stop_event: asyncio.Event):
        nonlocal connected_count, errors
        uri = f"{base_ws}/ws?matchId=demo&since=0"
        try:
            async with websockets.connect(uri, open_timeout=10) as ws:
                connected_count += 1
                # Drain initial replay until sync_complete
                while True:
                    raw = await asyncio.wait_for(ws.recv(), timeout=10)
                    msg = json.loads(raw)
                    if msg.get("type") == "ball":
                        received_seqs[idx].append(int(msg["data"]["seq"]))
                    elif msg.get("type") == "sync_complete":
                        break

                ready_event.set()

                while not stop_event.is_set():
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                        recv_ts = time.perf_counter()
                        msg = json.loads(raw)
                        if msg.get("type") == "ball":
                            seq = int(msg["data"]["seq"])
                            received_seqs[idx].append(seq)
                            recv_records.append((seq, recv_ts))
                    except asyncio.TimeoutError:
                        continue
        except Exception:
            errors += 1
            ready_event.set()

    ready_events = [asyncio.Event() for _ in range(num_clients)]
    stop_event = asyncio.Event()

    # Wait until server health endpoint is ready
    async with httpx.AsyncClient(base_url=base_http, timeout=2.0) as probe:
        for _ in range(30):
            try:
                r = await probe.get("/api/health")
                if r.status_code == 200:
                    break
            except Exception:
                pass
            await asyncio.sleep(0.5)

    tasks = [
        asyncio.create_task(client_worker(i, ready_events[i], stop_event))
        for i in range(num_clients)
    ]

    await asyncio.gather(*(ev.wait() for ev in ready_events))

    async with httpx.AsyncClient(base_url=base_http, timeout=10.0) as http:
        for _ in range(num_broadcasts):
            t0 = time.perf_counter()
            resp = await http.post("/api/matches/demo/simulate", json={"count": 1, "outcome": "auto"})
            if resp.status_code == 200:
                seq = int(resp.json()["balls"][0]["seq"])
                broadcast_times[seq] = t0
            await asyncio.sleep(0.35)

    await asyncio.sleep(1.0)
    stop_event.set()
    await asyncio.gather(*tasks, return_exceptions=True)

    target_seqs = set(broadcast_times.keys())
    for seq, recv_ts in recv_records:
        if seq in broadcast_times:
            latencies_ms.append(max(0.0, (recv_ts - broadcast_times[seq]) * 1000.0))
    delivered_all = sum(1 for seqs in received_seqs if target_seqs.issubset(set(seqs)))
    duplicates = sum(len(seqs) - len(set(seqs)) for seqs in received_seqs)

    summary = {
        "concurrent_clients": num_clients,
        "connected_clients": connected_count,
        "connection_errors": errors,
        "broadcasts_triggered": len(target_seqs),
        "clients_received_100pct": delivered_all,
        "duplicate_deliveries": duplicates,
        "latency_ms_min": round(min(latencies_ms), 2) if latencies_ms else None,
        "latency_ms_p50": round(statistics.median(latencies_ms), 2) if latencies_ms else None,
        "latency_ms_p95": (
            round(sorted(latencies_ms)[int(0.95 * len(latencies_ms)) - 1], 2)
            if latencies_ms
            else None
        ),
        "latency_ms_max": round(max(latencies_ms), 2) if latencies_ms else None,
    }
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    asyncio.run(run_load_test())
