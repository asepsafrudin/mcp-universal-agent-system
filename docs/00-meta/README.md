# 00-meta — Meta & Standar Proyek

> Pusat aturan, standar, dan panduan operasional untuk ekosistem MCP Unified.

---

## 📋 Konten Meta

Folder ini berisi "Source of Truth" mengenai bagaimana proyek ini diatur dan bagaimana Agent harus berperilaku.

| File | Deskripsi |
|------|-----------|
| [`01-documentation-standards.md`](./01-documentation-standards.md) | Aturan penulisan, penamaan file, dan struktur markdown. |
| [`02-agent-operational-rules.md`](./02-agent-operational-rules.md) | Protokol wajib bagi AI Agent (Blackbox, Integrity, dll). |
| [`03-tool-priority-guide.md`](./03-tool-priority-guide.md) | Panduan cepat kapan menggunakan tool tertentu (Priority Services). |
| [`04-project-conventions.md`](./04-project-conventions.md) | Konvensi penamaan kode, struktur folder, dan standar keamanan. |
| [`05-human-interaction-protocol.md`](./05-human-interaction-protocol.md) | Protokol interaksi manusia-AI dalam fase kritis (Human-in-the-loop). |
| [`07-agent-ltm-procedure.md`](./07-agent-ltm-procedure.md) | Prosedur pembuatan, penyimpanan, dan sinkronisasi Long Term Memory (LTM). |
| [`08-agent-skill-authoring.md`](./08-agent-skill-authoring.md) | Prosedur baku membuat Agent Skill (Open Standard) yang dapat dipakai ulang lintas agent. |
| [`09-antigravity-native-config.md`](./09-antigravity-native-config.md) | Config native Antigravity (GEMINI.md + Skills): mekanisme, anti-drift global `~/.gemini`, cara deploy. |
| [`15-gate-wajib-ci-dan-proteksi-branch.md`](./15-gate-wajib-ci-dan-proteksi-branch.md) | Gate wajib CI: `make pr-gate PR=n`, daftar check wajib, status proteksi branch `main` + langkah aktivasinya. |

---

## 🎯 Mengapa Meta Penting?

Tanpa aturan meta yang konsisten:
1.  **Agent Kebingungan**: Agent AI akan membuat struktur file yang berantakan.
2.  **Technical Debt**: Penamaan yang tidak konsisten menyulitkan pencarian kode/docs.
3.  **Resiko Keamanan**: Protokol yang tidak jelas dapat menyebabkan kebocoran data atau eksekusi yang tidak aman.

---

## 🚀 Cara Berkontribusi pada Meta

1.  Jika Anda menemukan pola kerja yang sukses (misal: prompt baru yang efektif), dokumentasikan di `02-agent-operational-rules.md`.
2.  Jika ada tool baru yang sangat sering digunakan, tambahkan ke `03-tool-priority-guide.md`.
3.  Selalu update file-file ini jika ada perubahan pada standar teknis tim.

---

*Last Updated: 2026-10-14*
