"""
Penyimpanan metrik penggunaan token LLM (SQLite, penulis latar non-blocking).

Kontrak:
- `track_tokens(...)` aman dipanggil dari event loop: hanya memasukkan ke antrean.
- Penulisan SQLite dilakukan thread daemon terpisah (WAL + busy_timeout).
- `get_summary()` & `export_prometheus_metrics()` dipakai endpoint /metrics.
"""

from __future__ import annotations

import json
import os
import queue
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

DEFAULT_DB_PATH = os.getenv("TOKEN_USAGE_DB_PATH", "/home/aseps/MCP/storage/token_usage.sqlite3")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS token_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    task_id TEXT,
    agent_id TEXT,
    model TEXT,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms REAL,
    source TEXT,
    metadata TEXT
);
CREATE INDEX IF NOT EXISTS idx_token_usage_ts ON token_usage(ts);
CREATE INDEX IF NOT EXISTS idx_token_usage_agent ON token_usage(agent_id, model);
"""


def _escape_label(value: Any) -> str:
    return str(value or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


class TokenUsageTracker:
    """Penulis metrik token berbasis antrean + SQLite."""

    def __init__(
        self,
        db_path: Optional[str] = None,
        max_queue: int = 2000,
        autostart: bool = True,
    ) -> None:
        self.db_path = db_path or DEFAULT_DB_PATH
        self._queue: "queue.Queue[Optional[Dict[str, Any]]]" = queue.Queue(maxsize=max_queue)
        self._lock = threading.Lock()
        self._worker: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._dropped = 0
        self._errors = 0
        self._autostart = autostart
        directory = os.path.dirname(self.db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        if autostart:
            self._ensure_worker()

    # ── koneksi & skema ────────────────────────────────────────────────────
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 10000;")
        conn.executescript(_SCHEMA)
        conn.commit()
        return conn

    # ── API publik ─────────────────────────────────────────────────────────
    def record(
        self,
        task_id: str = "unknown",
        agent_id: str = "unknown",
        model: str = "unknown",
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        metadata: Optional[Dict[str, Any]] = None,
        source: str = "unknown",
        latency_ms: Optional[float] = None,
    ) -> None:
        """Masukkan satu catatan pemakaian token ke antrean (tidak memblokir)."""
        prompt = int(prompt_tokens or 0)
        completion = int(completion_tokens or 0)
        item = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "task_id": str(task_id or "unknown"),
            "agent_id": str(agent_id or "unknown"),
            "model": str(model or "unknown"),
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "total_tokens": prompt + completion,
            "latency_ms": float(latency_ms) if latency_ms is not None else None,
            "source": source,
            "metadata": json.dumps(metadata or {}, ensure_ascii=False),
        }
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            self._dropped += 1
            return
        if self._autostart:
            self._ensure_worker()

    def flush(self, timeout: float = 5.0) -> bool:
        """Tunggu hingga seluruh antrean selesai ditulis (untuk test/shutdown)."""
        joiner = threading.Thread(target=self._queue.join, daemon=True)
        joiner.start()
        joiner.join(timeout)
        return not joiner.is_alive()

    def drain_now(self) -> int:
        """Tulis seluruh isi antrean secara sinkron (khusus test)."""
        batch: List[Dict[str, Any]] = []
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break
            if item is not None:
                batch.append(item)
            self._queue.task_done()
        if batch:
            conn = self._connect()
            try:
                self._write(conn, batch)
            finally:
                conn.close()
        return len(batch)

    def shutdown(self, timeout: float = 5.0) -> None:
        if self._worker and self._worker.is_alive():
            try:
                self._queue.put_nowait(None)
            except queue.Full:
                pass
            self._worker.join(timeout)

    # ── worker latar ───────────────────────────────────────────────────────
    def _ensure_worker(self) -> None:
        if self._worker and self._worker.is_alive():
            return
        with self._lock:
            if self._worker and self._worker.is_alive():
                return
            self._worker = threading.Thread(
                target=self._run,
                name="token-usage-writer",
                daemon=True,
            )
            self._worker.start()
            self._ready.wait(timeout=2.0)

    def _run(self) -> None:
        conn: Optional[sqlite3.Connection] = None
        try:
            conn = self._connect()
            self._ready.set()
            while True:
                item = self._queue.get()
                if item is None:
                    self._queue.task_done()
                    break
                batch = [item]
                while len(batch) < 50:
                    try:
                        nxt = self._queue.get_nowait()
                    except queue.Empty:
                        break
                    if nxt is None:
                        self._queue.task_done()
                        break
                    batch.append(nxt)
                try:
                    self._write(conn, batch)
                except Exception as exc:  # pragma: no cover - jalur IO
                    self._errors += len(batch)
                    print(f"[TokenTracker] Gagal menulis metrik token: {exc}")
                finally:
                    for _ in batch:
                        self._queue.task_done()
        finally:
            if conn is not None:
                conn.close()

    @staticmethod
    def _write(conn: sqlite3.Connection, batch: List[Dict[str, Any]]) -> None:
        conn.executemany(
            """
            INSERT INTO token_usage (
                ts, task_id, agent_id, model, prompt_tokens, completion_tokens,
                total_tokens, latency_ms, source, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    row["ts"], row["task_id"], row["agent_id"], row["model"],
                    row["prompt_tokens"], row["completion_tokens"], row["total_tokens"],
                    row["latency_ms"], row["source"], row["metadata"],
                )
                for row in batch
            ],
        )
        conn.commit()


    # ── pembacaan & ekspor ─────────────────────────────────────────────────
    def get_summary(self, hours: int = 24) -> Dict[str, Any]:
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        try:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT agent_id, model, COUNT(*) AS requests,
                           COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                           COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                           COALESCE(AVG(latency_ms), 0) AS avg_latency_ms
                    FROM token_usage WHERE ts >= ?
                    GROUP BY agent_id, model ORDER BY requests DESC
                    """,
                    (since,),
                ).fetchall()
            finally:
                conn.close()
        except Exception as exc:
            return {"status": "error", "error": str(exc), "window_hours": hours, "items": []}

        items = [
            {
                "agent_id": row[0],
                "model": row[1],
                "requests": row[2],
                "prompt_tokens": row[3],
                "completion_tokens": row[4],
                "total_tokens": row[3] + row[4],
                "avg_latency_ms": round(row[5] or 0.0, 2),
            }
            for row in rows
        ]
        return {
            "status": "healthy",
            "window_hours": hours,
            "total_requests": sum(i["requests"] for i in items),
            "total_tokens": sum(i["total_tokens"] for i in items),
            "queue_depth": self._queue.qsize(),
            "dropped": self._dropped,
            "errors": self._errors,
            "items": items,
        }


    def export_prometheus_metrics(self, hours: int = 24) -> str:
        summary = self.get_summary(hours=hours)
        lines = [
            "# HELP llm_tokens_total Total token LLM per agent/model/type",
            "# TYPE llm_tokens_total counter",
        ]
        for item in summary.get("items", []):
            agent = _escape_label(item["agent_id"])
            model = _escape_label(item["model"])
            lines.append(
                f'llm_tokens_total{{agent="{agent}",model="{model}",type="prompt"}} {item["prompt_tokens"]}'
            )
            lines.append(
                f'llm_tokens_total{{agent="{agent}",model="{model}",type="completion"}} '
                f'{item["completion_tokens"]}'
            )

        lines.extend(
            [
                "",
                "# HELP llm_requests_total Jumlah panggilan LLM terukur",
                "# TYPE llm_requests_total counter",
            ]
        )
        for item in summary.get("items", []):
            lines.append(
                f'llm_requests_total{{agent="{_escape_label(item["agent_id"])}",'
                f'model="{_escape_label(item["model"])}"}} {item["requests"]}'
            )

        lines.extend(
            [
                "",
                "# HELP llm_request_latency_ms_avg Rata-rata latensi LLM (ms)",
                "# TYPE llm_request_latency_ms_avg gauge",
            ]
        )
        for item in summary.get("items", []):
            lines.append(
                f'llm_request_latency_ms_avg{{agent="{_escape_label(item["agent_id"])}",'
                f'model="{_escape_label(item["model"])}"}} {item["avg_latency_ms"]}'
            )

        lines.extend(
            [
                "",
                "# HELP llm_token_tracker_queue_depth Kedalaman antrean penulis metrik token",
                "# TYPE llm_token_tracker_queue_depth gauge",
                f'llm_token_tracker_queue_depth {summary.get("queue_depth", 0)}',
                "# HELP llm_token_tracker_dropped_total Catatan token yang dibuang",
                "# TYPE llm_token_tracker_dropped_total counter",
                f'llm_token_tracker_dropped_total {summary.get("dropped", 0)}',
            ]
        )
        if summary.get("status") == "error":
            lines.append(f'# TokenTracker error: {summary.get("error")}')
        lines.append("")
        return "\n".join(lines)


_token_tracker: Optional[TokenUsageTracker] = None
_token_tracker_lock = threading.Lock()


def get_token_tracker() -> TokenUsageTracker:
    """Singleton lazy agar modul aman diimpor tanpa efek samping IO."""
    global _token_tracker
    if _token_tracker is None:
        with _token_tracker_lock:
            if _token_tracker is None:
                _token_tracker = TokenUsageTracker()
    return _token_tracker


def track_tokens(
    task_id: str = "unknown",
    agent_id: str = "unknown",
    model: str = "unknown",
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    metadata: Optional[Dict[str, Any]] = None,
    source: str = "unknown",
    latency_ms: Optional[float] = None,
) -> None:
    """Entry point kompatibel untuk `TokenTrackerCallback` dan middleware MAF."""
    get_token_tracker().record(
        task_id=task_id,
        agent_id=agent_id,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        metadata=metadata,
        source=source,
        latency_ms=latency_ms,
    )

