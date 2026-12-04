# TASK-148: Improve Type-Hint Coverage + Enable Ruff Strict Mode

**Dibuat:** 2026-09-29  
**Status:** BACKLOG — sebagian prasyarat sudah terpasang (mypy + target `make typecheck`); sisa utang terukur dicatat di §Status pengukuran ulang  
**Priority:** MEDIUM  
**Assignee:** TBD  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #6 (MEDIUM):** Type-hint coverage di repositori rendah. Banyak fungsi mengembalikan `Dict`, `Any`, `List` tanpa parameterized types. ruff saat ini di config `pyproject.toml` tapi tidak strict mode. mypy belum di-setup sama sekali.

Hasil pengukuran audit (2026-09-29):
- ~**55%** functions dengan return type hints
- ~**40%** parameters dengan type hints
- `Dict` tanpa value type: **23 occurrences**
- `Any` type: **18 occurrences**

## Dampak

- ⚠️ IDE autocomplete kurang akurat
- ⚠️ Refactoring berisiko tinggi (type changes tidak terdeteksi)
- ⚠️ Runtime errors dari type mismatch
- ⚠️ Onboarding developer baru lebih lambat

## Status pengukuran ulang (2026-12-03, dari TASK-345)

Klaim awal task ini ("mypy belum di-setup sama sekali") **sudah tidak akurat**. Kondisi nyata:

- `mypy 1.19.1` terpasang di `.venv` dan dipakai target baru **`make typecheck`**
  (`Makefile:83`) yang juga sudah masuk `gate` (`Makefile:129`).
- Namun `TYPECHECK_FILES` baru mencakup **6 berkas**: `security_primitives.py`,
  `capability_guard.py`, `identity_rbac.py`, `stdio_runner.py`, `core/tools/dev_tasks.py`,
  `core/agent_framework/mcp_registry.py` → `no issues found in 6 source files`.
- Saat diukur menyeluruh pada `servers/` + `core/shared/`: **±231 temuan mypy di 53 berkas**
  (utang lama, bukan regresi baru — rincian di TASK-345 §8b).
- **Celah reproduksibilitas:** `mypy` **tidak ada** di `requirements-ci.txt` (hanya `pytest`,
  `pytest-asyncio`, `ruff`). Karena `typecheck` sekarang bagian dari `gate`, `make gate`
  di lingkungan bersih/CI akan gagal sampai `mypy>=1.11` ditambahkan ke requirements CI.

**Rencana bertahap yang disarankan (menggantikan target "sekali jalan"):**
1. Tambahkan `mypy>=1.11` ke `requirements-ci.txt` (prasyarat, diff 1 baris).
2. Perluas `TYPECHECK_FILES` **per batch domain** (mis. `servers/core/`, lalu `servers/memory/`,
   dst.), target **0 temuan per batch** sebelum menambah batch berikutnya.
3. Larang penambahan `# type: ignore` massal; setiap ignore harus disertai alasan.
4. Setelah semua batch bersih, baru naikkan ke `--check-untyped-defs` / `--strict` bertahap.

## Acceptance Criteria

- [ ] **WAJIB** tambah mypy ke `[project.optional-dependencies]` di `pyproject.toml`
- [ ] **WAJIB** type-hint coverage naik ke **>85%** untuk `shared/` dan `servers/core/`
- [ ] **WAJIB** ruff `[tool.ruff.lint]` extend dengan `mypy-init-return`, `mypy-returns`
- [ ] **WAJIB** `mypy.ini` atau `[tool.mypy]` di pyproject.toml dengan `--check-untyped-defs`
- [ ] Target bertahap ke `mypy --strict` (tapi gradual — jangan sekaligus)
- [ ] Hapus semua `Dict` tanpa parameter → ganti `Dict[str, Any]` atau specific type
- [ ] Tests baru: `tests/test_type_hints.py` verifying coverage threshold
- [ ] Push commit: `chore: improve type hints + enable ruff strict (TASK-148)`

## Subtasks

- [ ] **148-A:** Baseline measurement — type coverage report
- [ ] **148-B:** Update `pyproject.toml`: mypy dep, ruff lint rules
- [ ] **148-C:** Add type hints ke `shared/*.py` (priority 1)
- [ ] **148-D:** Add type hints ke `servers/core/*.py` (priority 2)
- [ ] **148-E:** Add type hints ke `servers/bridge/*.py` (priority 3)
- [ ] **148-F:** Add type hints ke `servers/orchestrator/`, `decision/`, dll (priority 4)
- [ ] **148-G:** Enable mypy di CI (TASK-145 workflows)
- [ ] **148-H:** Add coverage test + threshold

## Dependensi

- **Depends on:** TASK-145 (CI/CD untuk enforce typecheck)
- **Blocks:** None
- **Bisa partial:** Bisa mulai add hints tanpa CI dulu

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| mypy --strict breaking runtime | Pakai `--check-untyped-defs` gradual, naik ke strict setelah hints lengkap |
| Generic types terlalu verbose | Gunakan `TypedDict` untuk structured dicts |
| Third-party lib tanpa stubs | `--ignore-missing-imports` di mypy |
| Banyak effort untuk type hints existing code | Fokus ke public API dulu, internal bisa gradual |

## Strategi Type-Hint Priority

1. **Public API** — semua functions di `__init__.py`, exported interfaces (priority 1)
2. **Core logic** — `shared/config.py`, `shared/db.py`, `shared/security.py` (priority 1)
3. **Server handlers** — semua `@mcp.tool()` decorated functions (priority 2)
4. **Internal helpers** — private functions (priority 3, gradual)

## Contoh Refactor

**Before:**
```python
def process_data(data, options=None):
    if options:
        return {"result": data, "meta": options}
    return {"result": data}
```

**After:**
```python
from typing import TypedDict

class ProcessResult(TypedDict):
    result: Any
    meta: dict[str, Any] | None

def process_data(data: Any, options: dict[str, Any] | None = None) -> ProcessResult:
    if options:
        return {"result": data, "meta": options}
    return {"result": data, "meta": None}
```

## Catatan untuk Agent

- File target: `pyproject.toml`, `shared/*.py`, `servers/**/*.py`
- Pakai `mypy --install-types` untuk install stubs (`pip install types-requests`)
- Tools bantu: `monkeytype` untuk auto-generate hints dari runtime
- Verification: `mypy shared/ servers/ --ignore-missing-imports` harus exit 0

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #6 |
