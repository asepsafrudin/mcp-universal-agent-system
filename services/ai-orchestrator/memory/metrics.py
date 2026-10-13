"""
services/ai-orchestrator/memory/metrics.py
TASK-116 Epic 3 (116-M): Observability & Metrics Exporter untuk MemForge Native.

Menyediakan:
1. Pelacakan in-memory metrik: latency, counter sukses/gagal operasi memory (recall, remember, forget).
2. Prometheus text format generator (untuk endpoint /metrics).
3. JSON summary reporter (untuk endpoint /api/v1/memory/stats).
"""

from __future__ import annotations

import time
import logging
from collections import defaultdict
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


class MemForgeMetricsTracker:
    """Singleton tracker untuk telemetry & latency operasi memori MemForge."""

    def __init__(self):
        # Counter: { (op_type, agent_name, status): count }
        self._op_counts: Dict[tuple, int] = defaultdict(int)
        # Latency terakhir: { (op_type, agent_name): seconds }
        self._latencies: Dict[tuple, float] = {}
        # Total latency & call count untuk average
        self._total_latencies: Dict[tuple, float] = defaultdict(float)
        self._latency_counts: Dict[tuple, int] = defaultdict(int)

    def record_operation(
        self,
        op_type: str,
        agent_name: str,
        status: str,
        duration_sec: float,
    ) -> None:
        """Catat hasil eksekusi operasi memori."""
        key_op = (op_type, agent_name, status)
        self._op_counts[key_op] += 1

        key_lat = (op_type, agent_name)
        self._latencies[key_lat] = round(duration_sec, 4)
        self._total_latencies[key_lat] += duration_sec
        self._latency_counts[key_lat] += 1

    def get_summary(self) -> Dict[str, Any]:
        """Kembalikan data ringkasan dalam format dictionary."""
        operations = []
        for (op, agent, status), count in self._op_counts.items():
            key_lat = (op, agent)
            last_lat = self._latencies.get(key_lat, 0.0)
            avg_lat = (
                round(self._total_latencies[key_lat] / self._latency_counts[key_lat], 4)
                if self._latency_counts[key_lat] > 0
                else 0.0
            )
            operations.append({
                "operation": op,
                "agent": agent,
                "status": status,
                "count": count,
                "last_latency_sec": last_lat,
                "avg_latency_sec": avg_lat,
            })

        return {
            "status": "healthy",
            "total_operations_recorded": sum(self._op_counts.values()),
            "operations": operations,
        }

    def export_prometheus_metrics(self) -> str:
        """Generate Prometheus exposition format text."""
        lines = [
            "# HELP memforge_memory_operations_total Total memory operations by type, agent, and status",
            "# TYPE memforge_memory_operations_total counter",
        ]
        for (op, agent, status), count in sorted(self._op_counts.items()):
            lines.append(
                f'memforge_memory_operations_total{{operation="{op}",agent="{agent}",status="{status}"}} {count}'
            )

        lines.extend([
            "",
            "# HELP memforge_operation_last_duration_seconds Last duration in seconds for memory operation",
            "# TYPE memforge_operation_last_duration_seconds gauge",
        ])
        for (op, agent), lat in sorted(self._latencies.items()):
            lines.append(
                f'memforge_operation_last_duration_seconds{{operation="{op}",agent="{agent}"}} {lat}'
            )

        lines.extend([
            "",
            "# HELP memforge_operation_avg_duration_seconds Average duration in seconds for memory operation",
            "# TYPE memforge_operation_avg_duration_seconds gauge",
        ])
        for (op, agent), total_lat in sorted(self._total_latencies.items()):
            cnt = self._latency_counts.get((op, agent), 1)
            avg = round(total_lat / cnt, 4) if cnt > 0 else 0.0
            lines.append(
                f'memforge_operation_avg_duration_seconds{{operation="{op}",agent="{agent}"}} {avg}'
            )

        lines.append("")
        return "\n".join(lines)


# Singleton instance
memforge_metrics = MemForgeMetricsTracker()
