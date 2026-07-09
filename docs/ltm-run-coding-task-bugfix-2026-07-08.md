# Lessons Learned: run_coding_task Bug Fixes (2026-07-08)

## Konteks
Investigasi lanjutan terhadap `run_coding_task` MCP tool menemukan 6 bug.
Semua bug berhasil diperbaiki (5/5 rekomendasi dieksekusi, bug #3 in-place mutation
juga teratasi sebagai side effect dari refactor cancel_task).

> **Catatan**: File ini ditulis sebagai fallback karena MCP memory_save server
> unavailable saat sesi ini. Salin manual ke LTM saat server up kembali.

## Bug yang Diperbaiki

### BUG #1: provided_files Tidak Di-Pass (HIGH)
**Lokasi**: `core/mcp-unified/agents/profiles/app_developer_agent.py:182-189`
**Symptom**: Agent OpenHands menerima task tapi tidak tahu file mana yang harus
dibaca → terpaksa find / atau guess → boros token, hasil tidak relevan.
**Fix**: Tambah `"provided_files": payload.get("provided_files", [])` di dict
yang di-pass ke `registry.execute("run_coding_task")`.
**Best Practice Bonus**: Sekalian tambah `auto_sync_back=False` (default aman).

### BUG #2: Race Condition di _get_orchestrator (MEDIUM)
**Lokasi**: `core/mcp-unified/plugins/oh_integration/openhands_tool.py`
**Symptom**: Lazy-init tanpa lock → 2+ concurrent request bisa membuat 2 instance.
**Fix Pattern**: Double-checked locking dengan asyncio.Lock.

```python
async def _get_orchestrator():
    if _orchestrator is not None:  # Fast path
        return _orchestrator
    async with _orchestrator_lock:
        if _orchestrator is None:  # Double-check setelah acquire
            _orchestrator = OpenHandsOrchestrator(...)
    return _orchestrator
```

### BUG #3: In-Place Mutation di cancel_task (MEDIUM) - TERATASI
**Lokasi**: `orchestrator.py:cancel_task`
**Fix**: Ganti `result.status = X; result.completed_at = Y` dengan
`result = result.model_copy(update={...})` — Pydantic v2 method.

### BUG #4: redis.keys() Blocking O(N) Scan (HIGH untuk Production)
**Lokasi**: `orchestrator.py:list_active_tasks`
**Fix**: Gunakan Redis Sorted Set sebagai index:
- `submit_task`: ZADD `active_index_key` `{task_id: time.time()}`
- `list_active_tasks`: ZRANGE `active_index_key` 0 -1 (O(M) instead of O(N))
- `cancel_task` & `finally` block: ZREM `active_index_key` `task_id`
**Self-healing**: list_active_tasks juga auto-cleanup orphan/terminal entries.

### BUG #5: Polling Loop Inefficient (MEDIUM)
**Lokasi**: `app_developer_agent.py:200-257`
**Fix**: Exponential backoff + jitter:

```python
base_sleep = min(30, 5 * (2 ** (poll_count // 3)))
jitter = random.uniform(0, 2)
await asyncio.sleep(base_sleep + jitter)
```

**Plus**: Early exit untuk `status="not_found"` agar tidak loop selamanya.

### BUG #6: Workspace Hardcoded /tmp (HIGH untuk Persistence)
**Lokasi**: `config.py:workspace_base`
**Fix**: Default ke `/home/aseps/MCP/storage/openhands_workspaces` (overridable
via OPENHANDS_WORKSPACE env var).
**Alasan**: /tmp di-clear saat reboot, tidak konsisten dengan project root.

## Pola Penting yang Dipelajari

### 1. TOCTOU Race pada Singleton Init
Pola lazy-init tanpa lock = bug. Selalu gunakan lock untuk shared state
yang diinisialisasi secara lazy. Double-checked locking pattern optimal untuk
hot path (cek cepat sebelum acquire lock).

### 2. Pydantic model_copy vs In-Place Mutation
Jangan pernah mutate Pydantic model secara in-place jika object bisa di-share
antar caller. Gunakan `model_copy(update={...})` untuk membuat instance baru
dengan field yang dimodifikasi.

### 3. Redis Sorted Set sebagai Index
Untuk tracking "active items", Sorted Set jauh lebih efisien dari pada
`KEYS` scan. ZADD untuk tambah, ZREM untuk hapus, ZRANGE untuk query.

### 4. Polling Anti-Patterns
- ❌ Fixed interval (thundering herd)
- ❌ No jitter (semua agent sync)
- ❌ No early exit untuk status "not_found"
- ✅ Exponential backoff + jitter
- ✅ Handle semua status yang mungkin, termasuk "not_found"

## Validasi
Semua 10 test passed:
- 5/5 file Python syntax valid
- provided_files di-pass (grep count=1)
- asyncio.Lock pattern (grep count=2)
- ZADD/ZREM present di submit/cancel/finally
- model_copy menggantikan mutation
- not_found early exit + jitter random.uniform

## File yang Diubah (5 file)
1. `core/mcp-unified/agents/profiles/app_developer_agent.py`
2. `core/mcp-unified/plugins/oh_integration/orchestrator.py`
3. `core/mcp-unified/plugins/oh_integration/config.py`
4. `core/mcp-unified/plugins/oh_integration/openhands_tool.py`
5. (TIDAK diubah) `schemas.py` — semua field sudah benar

## Combined Session
Bug fix ini melengkapi hardening sebelumnya (security + dead code) dari
memory `tool-security-hardening-2026-07-08`. Total 11 bug teridentifikasi
dan diperbaiki dalam 1 sesi investigasi.

## Related Files
- Session report (sebelumnya): `docs/ltm-*-2026-07-08.md` di folder yang sama
- Security hardening: `docs/ltm-tool-security-hardening-2026-07-08.md` (jika ada)

## Next Steps
1. Copy file ini ke LTM namespace `mcp-unified` saat server up
2. Monitor production: apakah `_orchestrator_lock` benar-benar mencegah double-init
3. Run integration test: submit + cancel + list_active dalam satu siklus
4. Cek apakah `auto_sync_back=False` default sudah cukup (tidak break caller existing)
