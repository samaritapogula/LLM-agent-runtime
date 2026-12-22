# Stress test (simulated model)

Simulated model latency 0.5s per call, 2 calls + 1 tool run + 1 SQLite save per request.

| Run | Workers | Sessions | Requests | Wall time | Throughput | Avg latency | p95 latency | Errors | Sessions intact |
|---|---|---|---|---|---|---|---|---|---|
| Sequential | 1 | 20 | 20 | 20.1s | 1.0 req/s | 1.00s | 1.00s | 0 | 20/20 |
| Concurrent | 100 | 100 | 500 | 5.9s | 84.8 req/s | 1.06s | 1.21s | 0 | 100/100 |

**Speedup: 85× throughput vs sequential.** Avg latency includes time waiting behind earlier requests of the same session.
