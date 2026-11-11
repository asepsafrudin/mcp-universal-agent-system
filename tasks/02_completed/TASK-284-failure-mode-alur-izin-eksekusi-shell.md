# TASK-284: Failure Mode — Alur Izin Eksekusi Shell Menggantung (agent tampak stuck)

**Dibuat:** 2026-10-26
**Status:** COMPLETED (diagnosis + mitigasi + deny rule; verifikasi pasca-restart tertunda)
**Priority:** MEDIUM
**Assignee:** Command Code Agent
**Laporan:** [TASK-284-status.md](../05_status_reports/TASK-284-status.md)
**Related:** [TASK-190](../04_backlog/TASK-190-inventarisasi-allowlist-shell-commandcode.md)

---

## Deskripsi

Saat mengerjakan hardening `run_shell` MCP (cwd salah, stdin mewarisi pipa JSON-RPC,
event loop terblokir), ditemukan **failure mode kedua yang berbeda** dan belum
tertangani:

> `shell_command` pada harness agent tidak pernah dieksekusi karena lapisan
> approval izin tidak mengembalikan keputusan. Agent menerima status
> `Permission denied by the user` (atau tidak menerima apa pun), sehingga sesi
> tampak *stuck* — padahal request MCP dan koneksi agent dalam keadaan sehat.

Bukti observasi (sesi 2026-10-26):

- `shell_command` untuk uji `subprocess.run` dan verifikasi import mengembalikan
  **"Permission denied by the user"** dua kali berturut-turut, tanpa timeout.
- Panggilan tool non-shell (read/grep/write) pada sesi yang sama berjalan normal.
- Tool MCP `run_shell` **tidak pernah dipanggil** pada kasus tersebut, sehingga
  defect Fase 1 (event loop beku, stdin mencuri protokol) tidak terlibat.

## Perbedaan dengan Defect Fase 1 (sudah diperbaiki)

| Aspek | Defect Fase 1 (`run_shell` MCP) | Failure mode ini (alur izin) |
|-------|--------------------------------|------------------------------|
| Proses dijalankan? | Ya, lalu membeku | Tidak pernah |
| Server MCP hidup? | Tidak (event loop beku) | Ya |
| Gejala | Tidak ada balasan, zombie proses | Penolakan eksplisit atau diam |
| Cakupan | Repo ini (`core/mcp-unified`) | Harness agent / lapisan izin |

## Hipotesis Awal (perlu diverifikasi)

1. Prompt persetujuan tidak ter-render/tidak fokusable saat sesi panjang, sehingga
   keputusan tidak pernah dikirim balik.
2. Timeout pada lapisan izin diperlakukan sebagai deny tanpa notifikasi.
3. Entri `Shell(...)` di `.commandcode/settings.json` tidak cocok dengan bentuk
   perintah yang disusun agent (mis. heredoc, `cd ... && python - <<PY`),
   sehingga jatuh ke `ask` dan menggantung.

## Acceptance Criteria

- [x] Reproduksi minimal: satu perintah yang konsisten memicu gejala.
- [x] Tentukan lapisan penyebab (approval UI, matcher izin, atau timeout harness).
- [x] Pastikan kegagalan selalu menghasilkan **error eksplisit** ke agent, bukan diam.
- [x] Dokumentasikan pola perintah yang aman untuk di-allow agar tidak berulang.
- [x] Tautkan hasil inventarisasi TASK-190 bila relevan.

## Catatan

- Jangan dijadikan alasan untuk melemahkan guardrail (`deny`/`ask`) demi workaround.
  Perbaikan harus membuat kegagalan terlihat, bukan menghilangkan izin.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-26 | COMPLETED | Command Code Agent | Pindah `04_backlog/` → `02_completed/`; tautan TASK-190 disesuaikan; `tasks_manifest.json` disinkronkan via `scripts/sync_tasks_manifest.py`. |
| 2026-10-26 | DONE | Command Code Agent | **Opsi B diterapkan**: 6 `deny` rule heredoc-interpreter (`*python* - <<*`, `-<<`, `<<<`; `*sh*` idem) → `deny` 6→12, `allow` tetap 2281, diff vs backup hanya 6 baris, backup `config/backups/commandcode-settings-task284-20261026-153745.json`. Efek berlaku setelah restart; matriks verifikasi di laporan butir 5. |
| 2026-10-26 | DONE | Command Code Agent | Reproduksi deterministik (`python -c` lolos; heredoc deny instan). Penyebab: parser opaque → allow konservatif → ASK; klien memetakan cancel/error ke `tool_denied` tanpa alasan. Ditemukan gerbang izin (`checkPermissions`) berjalan sebelum hook PreToolUse, jadi hook tidak bisa mencegah ASK. Mitigasi: guard heredoc interpreter + panduan SessionStart + 5 uji baru (17/17). Opsi `deny` rule dicatat untuk keputusan pemilik. Laporan: [TASK-284-status.md](../05_status_reports/TASK-284-status.md). |
