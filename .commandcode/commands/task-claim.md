Klaim task dan siapkan berkas klaim sesuai konvensi repo.

Task ID: ${1:-<TASK-NNN>}

Langkah:
1. Baca definisi task di `tasks/01_active/` atau `tasks/04_backlog/` (berkas `TASK-NNN-*.md`).
2. Buat `tasks/workspace/$1/CLAIMED_BY_AGENT.md` mengikuti contoh yang ada (mis. `tasks/workspace/TASK-158/CLAIMED_BY_AGENT.md`): header (Task, Epic file, **Claimed By: CommandCode**, Claimed At, Status: IN_PROGRESS), lalu seksi Scope sesi (subtask A/B/C…) dan Guardrails.
3. Buat `tasks/workspace/$1/ENV_CONTEXT.md` bila belum ada.
4. JANGAN memindahkan folder task (itu ranah Supervisor Agent). `tasks/tasks_manifest.json` bersifat **read-only**.
5. Ringkas scope + guardrails, lalu **berhenti** sebelum implementasi — tunggu go-ahead eksplisit.
