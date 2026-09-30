# TASK-144: Add LICENSE MIT File di Root Repo Publik

**Dibuat:** 2026-09-29  
**Status:** BACKLOG  
**Priority:** CRITICAL  
**Assignee:** TBD (claimed Cline IDE)  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #2 (CRITICAL):** Repositori publik `asepsafrudin/multiple-mcp-server-by-kimi` **TIDAK memiliki LICENSE file** di root. Tanpa LICENSE, secara default hukum copyright membuat **semua hak dilindungi** — orang lain tidak punya hak legal untuk menggunakan, memodifikasi, atau mendistribusikan kode. Ini **adoption blocker** dan **compliance issue** untuk penggunaan enterprise.

## Dampak

- ❌ Adoption blocker (corporate legal akan reject penggunaan tanpa LICENSE)
- ❌ GitHub tidak bisa detect license → no license badge
- ❌ Contributor bingung: mereka dapat pull request di-merge tapi unsure legal status
- ❌ Conflict dengan `pyproject.toml` jika ada license declaration (cek dulu)

## Acceptance Criteria

- [ ] **WAJIB** cek `pyproject.toml` dulu — apakah sudah ada `[project].license` field
- [ ] Jika belum: buat `LICENSE` file (MIT, copyright 2026 asepsafrudin)
- [ ] Tambahkan badge di `README.md`: `[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)`
- [ ] Tambahkan section "License" di `README.md` jika belum ada
- [ ] Update `pyproject.toml`: `[project].license = {text = "MIT"}`
- [ ] Verify: `gh repo view asepsafrudin/multiple-mcp-server-by-kimi --json licenseInfo` (via `mcp-github-bridge__github_get_repo`)
- [ ] Push commit dengan message: `docs: add MIT license file (TASK-144)`

## Subtasks

- [ ] **144-A:** Verify LICENSE absent + cek pyproject.toml conflict
- [ ] **144-B:** Tulis `LICENSE` file (MIT standard text, copyright asepsafrudin 2026)
- [ ] **144-C:** Update `pyproject.toml` license field
- [ ] **144-D:** Update `README.md` license badge + section
- [ ] **144-E:** Commit + push ke repo publik

## Dependensi

- **Depends on:** None
- **Blocks:** None
- **Quick win:** Bisa selesai dalam 15-30 menit

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Pilih license salah (GPL vs MIT vs Apache) | Default MIT (permissive, common untuk AI/ML projects). Diskusikan jika user prefer lain |
| Copyright holder question | Default: asepsafrudin (GitHub owner). Bisa diubah ke organization name nanti |
| Conflict dengan fork hub `/home/aseps/MCP/` | LICENSE hanya untuk repo publik. Hub punya LICENSE sendiri (cek) |

## Template LICENSE (MIT)

```
MIT License

Copyright (c) 2026 asepsafrudin

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Catatan untuk Agent

- File target: `/LICENSE` (root), `pyproject.toml`, `README.md`
- Push via git (cloned repo di `/tmp/mcp-audit-kimi/`) atau langsung via `mcp-github-bridge`
- **WAJIB push ke publik repo** (sudah dapat approval dari user di TASK-142 handover)

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #2 |
