# TASK-150: Implement Error Rate Limit + Circuit Breaker untuk Downstream Calls

**Dibuat:** 2026-09-29  
**Status:** BACKLOG  
**Priority:** MEDIUM  
**Assignee:** TBD  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #8 (MEDIUM):** Repositori tidak memiliki:
1. **Rate limiting** per-client/per-tool
2. **Circuit breaker** untuk downstream API calls (LLM provider, database, Mikrotik)
3. **Retry budget** (retry tanpa batas bisa cascade failure)
4. **Backpressure handling** (slow consumer protection)

Saat ini `shared/server_runner.py` hanya pass-through tanpa throttle. Bridge servers (Mikrotik, Gmail, Telegram) langsung call external API tanpa protection.

## Dampak

- ⚠️ Single client bisa DoS service dengan rapid-fire requests
- ⚠️ Downstream API outage → cascade ke semua requests
- ⚠️ LLM API rate limit → silent failure
- ⚠️ No observability untuk failure rate trends

## Acceptance Criteria

- [ ] **WAJIB** implementasi `RateLimiter` class di `shared/rate_limiter.py` (token bucket algorithm)
- [ ] **WAJIB** implementasi `CircuitBreaker` class di `shared/circuit_breaker.py` (3-state: CLOSED/OPEN/HALF_OPEN)
- [ ] **WAJIB** integration di `shared/server_runner.py` (apply ke every tool call)
- [ ] **WAJIB** integration di `servers/bridge/*.py` (apply sebelum external API call)
- [ ] Configurable via env vars: `RATE_LIMIT_PER_MINUTE`, `CIRCUIT_BREAKER_THRESHOLD`
- [ ] Metrics/log: hit rate, circuit state transitions, retry counts
- [ ] Tests: `tests/test_rate_limiter.py`, `tests/test_circuit_breaker.py`
- [ ] Push commit: `feat: add rate limit + circuit breaker (TASK-150)`

## Subtasks

- [ ] **150-A:** Design RateLimiter (token bucket, sliding window)
- [ ] **150-B:** Design CircuitBreaker (CLOSED → OPEN → HALF_OPEN)
- [ ] **150-C:** Implement `shared/rate_limiter.py`
- [ ] **150-D:** Implement `shared/circuit_breaker.py`
- [ ] **150-E:** Integration di `shared/server_runner.py`
- [ ] **150-F:** Integration di `servers/bridge/*.py`
- [ ] **150-G:** Configuration via env vars
- [ ] **150-H:** Observability hooks (logging + metrics)
- [ ] **150-I:** Tests + edge cases

## Pola Circuit Breaker (Template)

```python
class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, reset_timeout: float = 60.0):
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.state = "CLOSED"  # CLOSED | OPEN | HALF_OPEN
        self.last_failure_time: float | None = None
    
    async def call(self, func: Callable, *args, **kwargs):
        if self.state == "OPEN":
            if time.time() - self.last_failure_time > self.reset_timeout:
                self.state = "HALF_OPEN"
            else:
                raise CircuitOpenError("Circuit breaker is OPEN")
        
        try:
            result = await func(*args, **kwargs)
            if self.state == "HALF_OPEN":
                self.state = "CLOSED"
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            if self.failure_count >= self.failure_threshold:
                self.state = "OPEN"
            raise
```

## Dependensi

- **Depends on:** None
- **Blocks:** None
- **Quick win:** Bisa mulai independent dari epic lainnya

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Rate limit terlalu ketat → legitimate user terbanned | Default conservative (60/min), configurable |
| Circuit breaker false positive (transient error → OPEN) | Half-open state dengan probe request |
| State management di distributed setup (multiple workers) | Pakai Redis (lihat `shared/redis_client.py`) untuk shared state |
| Overhead latency | Async + non-blocking untuk high-throughput |

## Catatan untuk Agent

- File target: `shared/rate_limiter.py`, `shared/circuit_breaker.py`, `shared/server_runner.py`, `servers/bridge/*.py`
- Library options: tulis sendiri (simple) atau pakai `pybreaker`, `aiolimiter`, `tenacity`
- Rekomendasi: tulis sendiri untuk kontrol penuh + tidak ada external dep
- Observability: log ke `shared/logging.py` dengan structured format

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #8 |
