"""
Metrik latensi & keputusan route orkestrator (in-memory, Prometheus-friendly).

Modul ini sengaja bebas dependensi eksternal dan thread-safe agar dapat dipakai
dari node async MAF maupun endpoint /metrics.
"""

from __future__ import annotations

import functools
import threading
import time
from collections import defaultdict
from typing import Any, Callable, Dict, List, Tuple

_BUCKETS: Tuple[float, ...] = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0)
_MAX_SAMPLES = 1000


class OrchestratorMetrics:
    """Tracker metrik operasi orkestrator (durasi node + counter kejadian)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counts: Dict[Tuple[str, str], int] = defaultdict(int)
        self._totals: Dict[Tuple[str, str], float] = defaultdict(float)
        self._last: Dict[Tuple[str, str], float] = {}
        self._bucket_counts: Dict[Tuple[str, str, str], int] = defaultdict(int)
        self._samples: Dict[str, List[float]] = defaultdict(list)
        self._events: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], int] = defaultdict(int)
        self._gauges: Dict[str, float] = {}

    def observe(self, name: str, seconds: float, status: str = "ok") -> None:
        """Catat satu durasi operasi (detik)."""
        duration = max(0.0, float(seconds))
        key = (name, status)
        with self._lock:
            self._counts[key] += 1
            self._totals[key] += duration
            self._last[key] = round(duration, 6)
            for le in _BUCKETS:
                if duration <= le:
                    self._bucket_counts[(name, status, str(le))] += 1
            self._bucket_counts[(name, status, "+Inf")] += 1
            samples = self._samples[name]
            samples.append(duration)
            if len(samples) > _MAX_SAMPLES:
                del samples[: len(samples) - _MAX_SAMPLES]

    def increment(self, metric: str, **labels: str) -> None:
        """Tambahkan counter kejadian dengan label arbitrer."""
        key = (metric, tuple(sorted((str(k), str(v)) for k, v in labels.items())))
        with self._lock:
            self._events[key] += 1

    def set_gauge(self, name: str, value: float) -> None:
        """Set nilai gauge (mis. jumlah task tertunda)."""
        with self._lock:
            self._gauges[name] = float(value)

    @staticmethod
    def _quantile(samples: List[float], q: float) -> float:
        if not samples:
            return 0.0
        ordered = sorted(samples)
        idx = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * q))))
        return round(ordered[idx], 6)

    def get_summary(self) -> Dict[str, Any]:
        with self._lock:
            nodes = []
            for (name, status), count in sorted(self._counts.items()):
                samples = list(self._samples.get(name, []))
                nodes.append(
                    {
                        "node": name,
                        "status": status,
                        "count": count,
                        "avg_sec": round(self._totals[(name, status)] / max(1, count), 6),
                        "last_sec": self._last.get((name, status), 0.0),
                        "p50_sec": self._quantile(samples, 0.50),
                        "p95_sec": self._quantile(samples, 0.95),
                    }
                )
            events = [
                {"metric": metric, "labels": dict(labels), "count": count}
                for (metric, labels), count in sorted(self._events.items())
            ]
        return {
            "status": "healthy",
            "nodes": nodes,
            "events": events,
            "gauges": dict(self._gauges),
            "total_observations": sum(self._counts.values()),
        }

    def export_prometheus_metrics(self) -> str:
        with self._lock:
            counts = dict(self._counts)
            totals = dict(self._totals)
            last = dict(self._last)
            buckets = dict(self._bucket_counts)
            events = dict(self._events)

        lines = [
            "# HELP orchestrator_node_duration_seconds Durasi node/operasi orkestrator",
            "# TYPE orchestrator_node_duration_seconds histogram",
        ]
        for (name, status), count in sorted(counts.items()):
            for le in _BUCKETS + ("+Inf",):
                le_key = str(le)
                value = buckets.get((name, status, le_key), 0)
                lines.append(
                    f'orchestrator_node_duration_seconds_bucket{{node="{name}",status="{status}",le="{le_key}"}} {value}'
                )
            lines.append(
                f'orchestrator_node_duration_seconds_count{{node="{name}",status="{status}"}} {count}'
            )
            lines.append(
                f'orchestrator_node_duration_seconds_sum{{node="{name}",status="{status}"}} '
                f'{round(totals.get((name, status), 0.0), 6)}'
            )

        lines.extend(
            [
                "",
                "# HELP orchestrator_node_last_duration_seconds Durasi terakhir per node/status",
                "# TYPE orchestrator_node_last_duration_seconds gauge",
            ]
        )
        for (name, status), value in sorted(last.items()):
            lines.append(
                f'orchestrator_node_last_duration_seconds{{node="{name}",status="{status}"}} {value}'
            )

        with self._lock:
            gauges = dict(self._gauges)
        if gauges:
            lines.extend(
                [
                    "",
                    "# HELP orchestrator_gauge Nilai gauge internal orkestrator",
                    "# TYPE orchestrator_gauge gauge",
                ]
            )
            for name, value in sorted(gauges.items()):
                lines.append(f'orchestrator_gauge{{name="{name}"}} {value}')

        if events:
            lines.extend(
                [
                    "",
                    "# HELP orchestrator_events_total Counter kejadian internal orkestrator",
                    "# TYPE orchestrator_events_total counter",
                ]
            )
            for (metric, labels), count in sorted(events.items()):
                label_text = ",".join(f'{k}="{v}"' for k, v in labels)
                suffix = f"{{{label_text}}}" if label_text else ""
                lines.append(f"{metric}{suffix} {count}")

        lines.append("")
        return "\n".join(lines)


def track_node(name: str) -> Callable[..., Any]:
    """Decorator async untuk mencatat durasi node ke `orchestrator_metrics`."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            status = "ok"
            try:
                return await func(*args, **kwargs)
            except Exception:
                status = "error"
                raise
            finally:
                orchestrator_metrics.observe(name, time.perf_counter() - started, status)

        return wrapper

    return decorator


# Singleton
orchestrator_metrics = OrchestratorMetrics()

