import time
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_tc_p01_concurrent_health_and_latency_sla():
    def hit_health(_):
        t0 = time.perf_counter()
        r = client.get("/health/live")
        elapsed_ms = (time.perf_counter() - t0) * 1000
        return r.status_code, elapsed_ms

    with ThreadPoolExecutor(max_workers=10) as ex:
        results = list(ex.map(hit_health, range(20)))

    statuses = [s for s, _ in results]
    latencies = sorted(ms for _, ms in results)
    p95 = latencies[int(len(latencies) * 0.95) - 1]

    assert all(s == 200 for s in statuses), f"Non-200 status observed: {statuses}"
    assert p95 < 2000.0, f"P95 latency exceeded 2000ms SLA: {p95:.2f}ms"
