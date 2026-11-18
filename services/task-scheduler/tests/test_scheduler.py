import pytest
import os
import sys
from pathlib import Path

# Add services/task-scheduler to sys.path
SCHEDULER_DIR = Path(__file__).resolve().parents[1]
if str(SCHEDULER_DIR) not in sys.path:
    sys.path.insert(0, str(SCHEDULER_DIR))

from config import settings
from pools import pool_manager, PriorityLevel
from templates import list_templates, get_template, create_job_from_template
from redis_queue import scheduler_queue


def test_scheduler_config():
    """Verifikasi konfigurasi task-scheduler."""
    assert settings.PROJECT_NAME == "MCP Autonomous Task Scheduler"
    assert settings.POSTGRES_PORT == 5433
    assert settings.POSTGRES_DB == "mcp_knowledge"
    assert settings.REDIS_URL.startswith("redis://")


def test_pool_manager():
    """Verifikasi pool manager dan priority levels."""
    assert "default" in pool_manager._pools
    assert "cpu" in pool_manager._pools
    assert "io" in pool_manager._pools
    assert "network" in pool_manager._pools

    assert PriorityLevel.from_priority(95) == PriorityLevel.CRITICAL
    assert PriorityLevel.from_priority(75) == PriorityLevel.HIGH
    assert PriorityLevel.from_priority(50) == PriorityLevel.MEDIUM
    assert PriorityLevel.from_priority(10) == PriorityLevel.LOW


def test_job_templates():
    """Verifikasi loading dan pembuatan job dari template."""
    templates = list_templates()
    assert len(templates) > 0
    assert "backup_full" in templates
    assert "health_check" in templates

    tmpl = get_template("health_check")
    assert tmpl is not None
    assert tmpl.name == "health_check"
    assert tmpl.category == "monitoring"

    res = create_job_from_template(
        template_name="health_check",
        job_name="test_health_check_job",
        namespace="testing"
    )
    assert res["success"] is True
    assert res["config"]["name"] == "test_health_check_job"
    assert res["config"]["namespace"] == "testing"
    assert res["config"]["job_type"] == "health_check"


@pytest.mark.asyncio
async def test_redis_queue_ping():
    """Verifikasi konektivitas ke Redis runtime."""
    try:
        await scheduler_queue.connect()
        heartbeat = await scheduler_queue.get_heartbeat()
        # Jika redis aktif, setidaknya heartbeat bisa dipanggil tanpa unhandled exception
        assert heartbeat is None or isinstance(heartbeat, dict)
    except Exception as e:
        pytest.skip(f"Redis not available in current test environment: {e}")
    finally:
        await scheduler_queue.disconnect()
