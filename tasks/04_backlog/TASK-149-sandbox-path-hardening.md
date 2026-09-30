# TASK-149: Sandbox Path Validation Hardening Lanjutan (post TASK-138)

**Dibuat:** 2026-09-29  
**Status:** BACKLOG  
**Priority:** MEDIUM  
**Assignee:** TBD  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #7 (MEDIUM):** TASK-138 sudah patch awal `is_relative_to()` untuk sandbox path validation di `servers/core/sandbox.py`. Namun hardening lanjutan masih diperlukan:

1. **Symlink attack** — sandbox bisa di-escape via `ln -s /etc/passwd sandbox/`
2. **TOCTOU race** — path check + actual access bisa beda (file diganti antara check dan use)
3. **Path normalization** — Unicode normalization tricks (`ﬁ` vs `fi`)
4. **Null byte injection** — `path/file\x00.txt`
5. **Hardlink detection** — `ln /etc/shadow sandbox/shadow`

## Acceptance Criteria

- [ ] **WAJIB** cek patch TASK-138 dulu (lihat `tasks/02_completed/` atau git log)
- [ ] **WAJIB** tambah symlink resolution check sebelum path validation
- [ ] **WAJIB** null byte sanitization di `shared/security.py:validate_path()`
- [ ] **WAJIB** Unicode normalization (`unicodedata.normalize('NFC', path)`)
- [ ] Hardlink detection: compare inode dengan trusted files
- [ ] TOCTOU mitigation: pakai `os.open()` dengan `O_NOFOLLOW` + `O_EXCL`
- [ ] Security tests baru: `tests/test_sandbox_path_attacks.py` dengan 10+ attack vectors
- [ ] Push commit: `security: harden sandbox path validation (TASK-149)`

## Subtasks

- [ ] **149-A:** Review patch TASK-138 yang sudah ada
- [ ] **149-B:** Symlink resolution check (`Path.resolve(strict=True)`)
- [ ] **149-C:** Null byte sanitization
- [ ] **149-D:** Unicode NFC normalization
- [ ] **149-E:** Hardlink detection via inode comparison
- [ ] **149-F:** TOCTOU mitigation dengan `O_NOFOLLOW`
- [ ] **149-G:** Attack vector test suite
- [ ] **149-H:** Security audit doc update

## Attack Vector Tests (Minimum 10)

```python
def test_symlink_escape_attack(tmp_path):
    """Attacker creates symlink sandbox/secret → /etc/passwd"""
    secret = tmp_path / "secret"
    secret.symlink_to("/etc/passwd")
    with pytest.raises(PermissionError):
        validate_path(secret, sandbox_root=tmp_path)

def test_null_byte_injection():
    """path = 'safe.txt\x00../../etc/passwd'"""
    with pytest.raises(ValueError):
        validate_path("safe.txt\x00../../etc/passwd")

def test_unicode_normalization_trick(tmp_path):
    """path = 'ﬁle.txt' (ﬁ ligature) → normalized to 'file.txt'"""
    # ...

def test_hardlink_to_shadow(tmp_path):
    """ln /etc/shadow sandbox/shadow → inode comparison detects"""
    # ...

def test_toctou_race(tmp_path):
    """Replace file between check and use"""
    # ...

# +5 more: dotfiles, case-insensitive filesystems, mount points, etc.
```

## Dependensi

- **Depends on:** TASK-138 (sudah patch `is_relative_to` di hub + repo publik)
- **Related:** `shared/security.py`, `servers/core/sandbox.py`
- **Related:** TASK-139 (sandbox-tool-path-arbitrer, masih BLOCKED — rotasi kredensial pending)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Symlink resolution bisa break legitimate workflows (symlinks dalam workspace) | Audit use cases dulu, dokumentasikan exceptions |
| TOCTOU mitigation dengan `O_NOFOLLOW` bisa break tools yang butuh follow | Hanya apply untuk sensitive operations (write, delete) |
| False positive dari inode comparison | Whitelist certain patterns (Docker overlay, etc.) |
| Performance overhead | Cache resolved paths dengan invalidation on directory change |

## Catatan untuk Agent

- File target: `shared/security.py`, `servers/core/sandbox.py`, `tests/test_sandbox_path_attacks.py`
- Pattern `os.path.realpath()` + `os.path.commonpath()` untuk symlink resolution
- Lihat OWASP Path Traversal cheat sheet untuk attack vector completeness
- Coordinate dengan TASK-139 (path arbitrer) setelah TASK-138 + rotasi credential clear

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #7 |
