# Load test (mock LLM, 0.5s latency)

Simulated model latency 0.5s per call, 2 calls + 1 tool run + 1 SQLite save per request.

| Run | Workers | Sessions | Requests | Wall time | Throughput | Processing time avg / p95 | End-to-end avg | Errors | Sessions intact |
|---|---|---|---|---|---|---|---|---|---|
| Sequential | 1 | 20 | 20 | 20.1s | 1.0 req/s | 1.00s / 1.00s | 10.53s | 0 | 20/20 |
| Concurrent | 100 | 100 | 500 | 5.2s | 95.7 req/s | 1.00s / 1.00s | 3.06s | 0 | 100/100 |

**Speedup: 96× throughput vs sequential.** Processing time is one turn's own work; end-to-end adds time queued behind earlier turns (all requests are submitted at once, 5 per session in the concurrent run).
