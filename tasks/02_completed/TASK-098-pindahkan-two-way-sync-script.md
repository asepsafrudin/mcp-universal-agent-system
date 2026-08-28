# TASK-098: Pindahkan two_way_contacts_sync.py ke Dalam Repo

**Dibuat:** 2026-07-17  
**Status:** COMPLETED  
**Priority:** MEDIUM  
**Assignee:** TBD

---

## Deskripsi

`services/ai-orchestrator/mcp_tools.py::sync_contacts_two_way` mengeksekusi script dari path:

```
/home/aseps/.gemini/antigravity-ide/brain/65e6d448-eeb4-45cb-a6ea-0634379b536f/scratch/two_way_contacts_sync.py
```

Path ini berada di dalam folder *brain* sesi IDE — bersifat temporer dan akan hilang/berubah antar sesi. Tool produksi tidak boleh bergantung pada artefak scratch IDE.

## Acceptance Criteria

- [x] Script `two_way_contacts_sync.py` dipindahkan ke `scripts/two_way_contacts_sync.py` (repo hub), ikut version control.
- [x] Referensi path di `sync_contacts_two_way` diganti resolusi relatif terhadap root workspace (mis. `Path(os.getenv("MCP_HOME", "/home/aseps/MCP")) / "scripts" / "two_way_contacts_sync.py"`).
- [x] Tool gagal dengan pesan jelas jika script tidak ditemukan (sudah ada, pertahankan).
- [x] Audit menyeluruh: grep seluruh repo untuk pola path `.gemini/`, `antigravity-ide/brain`, dan `/scratch/` — tidak ada path IDE lain yang dirujuk kode produksi.

## Subtasks

- [x] 098-A: Pindahkan script + commit ke repo
- [x] 098-B: Update resolusi path di mcp_tools.py
- [x] 098-C: Grep audit path IDE di seluruh repo

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Versi di folder brain lebih baru dari yang dipindahkan | Diff dulu sebelum memindahkan; ambil versi terbaru sebagai sumber |

## Catatan

Kecil tapi penting untuk reprodusibilitas — salah satu prinsip "Code is Code, Data is Storage" (AGENTS.md §4).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |
| 2026-08-28 | COMPLETED | openhands-colab | Selesai dieksekusi via Autonomous Coding Delegation (TASK-098) |
