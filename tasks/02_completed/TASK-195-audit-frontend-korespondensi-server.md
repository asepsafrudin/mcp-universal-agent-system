# TASK-195: Audit Frontend Korespondensi Server (React 19 + Tailwind v4)

**Dibuat:** 2026-10-14  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Supervisor (Senior Agent) + Antigravity IDE Agent  

---

## Deskripsi

Melakukan audit komprehensif terhadap React SPA di `workspace/korespondensi-server/frontend/` — proyek fullstack dengan ±25 halaman, modul UU23 (14 nested page), dan puluhan modal — namun memiliki **nol frontend test coverage**, styling terdistribusi tanpa design system terpusat, dan berbagai potensi anti-pattern yang perlu diidentifikasi dan diperbaiki.

**Metodologi:** Kolaborasi antara **Senior Supervisor** (strategi, quality gate, triage risiko) dan **Antigravity IDE Agent** (eksekusi scan teknis per-fase). Setiap fase memiliki input/output eksplisit untuk handoff yang bersih.

**Tujuan:** Menghasilkan laporan audit actionable (`frontend-audit-report.md`) dengan temuan terklasifikasi (`CRITICAL` / `HIGH` / `MEDIUM` / `LOW`) dan daftar perbaikan yang bisa dieksekusi oleh Antigravity IDE Agent.

---

## 🤝 Protokol Kolaborasi: Supervisor ↔ Antigravity Agent

### 1. Pembagian Peran

| Aspek | Senior Supervisor (Saya) | Antigravity IDE Agent |
|-------|--------------------------|------------------------|
| **Tanggung Jawab** | Strategi audit, validasi hasil, risk triage, final report | Eksekusi static scan per-fase, generate raw dump |
| **Decision** | Menentukan scope, prioritas, apakah temuan valid/false positive | Menentukan method scan terbaik per teknologi, implementasi grep/pattern |
| **Output** | Laporan final + task list fixable vs manual review | Scratch pad berisi hasil mentah per-fase |
| **Quality Gate** | Validasi semua temuan sebelum masuk laporan akhir | Self-check: pastikan scan thorough, minimal false negative |

### 2. Alur Kerja Per-Fase

```
[Supervisor] → Tetapkan scope + pattern target → Brief ke Agen
                     ↓
           [Agen] → Jalankan scan → Generate scratch pad (raw dump)
                     ↓
           [Supervisor] → Review scratch pad → Validasi/eliminasi false positive
                     ↓
           [Supervisor] → Tambahkan temuan valid ke laporan → Brief ke Agen untuk Fase berikutnya
```

### 3. Aturan Handoff

- **Input dari Supervisor:** Brief berisi target path, patterns yang dicari, context relevan, constraint (misal: "jangan scan node_modules")
- **Output ke Supervisor:** Scratch pad Markdown berisi tabel terstruktur (file, line, kategori, evidence) — bukan paragraf prose
- **Validasi:** Supervisor berhak menolak temuan sebagai false positive; Agen wajib patuh tanpa argumen
- **Iteration:** Jika Supervisor merasa scan kurang dalam, brief ulang dengan spec lebih spesifik

---

## 📋 Tugas Spesifik Tiap Pihak

### ✅ Supervisor (Senior Agent) — HARUS DILAKUKAN OLEH SAYA

1. **Fase Planning** — Tentukan priority matrix setiap fase, definisi temuan valid vs noise
2. **Briefing Per-Fase** — Kirim instruction ke Antigravity Agent yang presisi (paths, patterns, scope)
3. **Review Scratch Pad** — Baca output agen, cross-reference dengan kode aktual, eliminasi false positive
4. **Risk Triage** — Klasifikasikan temuan: `CRITICAL` / `HIGH` / `MEDIUM` / `LOW`
5. **Final Report** — Tulis `frontend-audit-report.md` terstruktur + prioritized action items
6. **Decision on Deletion** — Putuskan apakah file orphan benar-benar dead code atau punya dependency tersembunyi

### ✅ Antigravity IDE Agent — DIDELEGASIKAN KE GEN

1. **Static Scan Execution** — Grep pattern, analyze imports, trace references
2. **Multi-file Comparison** — Cross-reference route definitions vs component files vs sidebar navigation
3. **Import Chain Tracing** — Verifikasi import/export relationship antar file
4. **Raw Data Generation** — Format hasil scan ke scratch pad (bukan laporan prose)
5. **Tool Selection** — Pilih tools optimal (grep, glob, read_file, shell_command) berdasarkan konteks
6. **Re-scan pada Request** — Jika supervisor ingin scan tambahan atau lebih dalam, jalankan ulang

---

## Acceptance Criteria

- [ ] (Wajib) Seluruh fase scan (Fase 1–6) telah dijalankan dan outputnya disimpan di `workspace/korespondensi-server/docs/frontend-audit-report.md`.
- [ ] (Wajib) Setiap temuan mengandung minimal 3 atribut: **file path**, **line number**, **kategori temuan**.
- [ ] (Wajib) Temuan diklasifikasikan ke priority matrix: `CRITICAL` (bug blocking/security), `HIGH` (UX broken/perf killer), `MEDIUM` (tech debt), `LOW` (cosmetic).
- [ ] (Wajib) Daftar item fixable dipisahkan dari item manual review untuk memudahkan eksekusi.
- [ ] (Wajib) Setiap fase memiliki scratch pad interim di `tasks/workspace/TASK-195/` + brief handoff tercatat.

---

## Subtasks

**Catatan:** Setiap subtask memiliki kolom `Owner` — siapa yang mengeksekusi vs siapa yang validasi.

### Fase 1 — Dead Code & Orphan Imports
| Subtask | Scope | Owner | Validator |
|---------|-------|-------|-----------|
| **195-A** | Scan import tidak dipakai (unused-imports pattern grep) | Antigravity Agent | Supervisor |
| **195-B** | Identifikasi komponen didefinisikan tapi tidak direferensikan | Antigravity Agent | Supervisor |
| **195-C** | Halaman/router terdaftar di route tapi komponen hilang atau sebaliknya | Antigravity Agent | Supervisor |
| **195-D** | Deteksi `console.log`, `debugger`, komentar TODO/FIXME prod | Antigravity Agent | Supervisor |

### Fase 2 — Component Duplication Audit
| Subtask | Scope | Owner | Validator |
|---------|-------|-------|-----------|
| **195-E** | Identifikasi duplikasi UI pattern antar halaman (modal, table, card grid) | Antigravity Agent | Supervisor |
| **195-F** | Evaluasi reusabilitas komponen modal (±10 modal berbeda) | Antigravity Agent | Supervisor |
| **195-G** | Cek polyfill patterns di multiple halaman (empty state, loading skeleton) | Antigravity Agent | Supervisor |

### Fase 3 — Hardcoded Values & Anti-patterns
| Subtask | Scope | Owner | Validator |
|---------|-------|-------|-----------|
| **195-H** | Magic numbers/string hardcoded luar Tailwind, inline style, CSS-in-JS ad-hoc | Antigravity Agent | Supervisor |
| **195-I** | Deteksi prop drilling berantai (>3 level tanpa context/store) | Antigravity Agent | Supervisor |
| **195-J** | String panjang JSX yang seharusnya externalized/CMS-configured | Antigravity Agent | Supervisor |

### Fase 4 — Type Safety Gap
| Subtask | Scope | Owner | Validator |
|---------|-------|-------|-----------|
| **195-K** | Grep `any` types, `@ts-ignore`, `// @ts-expect-error`, interface kosong `{}` | Antigravity Agent | Supervisor |
| **195-L** | Missing optional props pada komponen reused | Antigravity Agent | Supervisor |
| **195-M** | Type coverage pada API response shapes (axios → store → page) | Antigravity Agent | Supervisor |

### Fase 5 — Performance Hotspots
| Subtask | Scope | Owner | Validator |
|---------|-------|-------|-----------|
| **195-N** | Deteksi `useEffect` tanpa deps array atau deps tidak lengkap | Antigravity Agent | Supervisor |
| **195-O** | Re-render risk: useState di atas tree, object/array baru di render body | Antigravity Agent | Supervisor |
| **195-P** | Library berat di render loop, gambar tanpa lazy loading, bundle size outlier | Antigravity Agent | Supervisor |

### Fase 6 — Accessibility Quick-pass
| Subtask | Scope | Owner | Validator |
|---------|-------|-------|-----------|
| **195-Q** | Cek kontras warna — Slate palette rawan low-contrast | Antigravity Agent | Supervisor |
| **195-R** | Missing alt, button tanpa label, keyboard focus management di modal | Antigravity Agent | Supervisor |
| **195-S** | ARIA attributes pada custom interactive elements (dropdown, tab, accordion) | Antigravity Agent | Supervisor |

---

## Dependensi

- Depends on: None
- Blocks: None (task independen)
- Related: TASK-188 (Frontend Agent Impeccable — prinsip anti-"AI slop" yang relevan)

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| False positive dari static scan (grep-based) | Supervisor validasi setiap temuan dengan membaca konteks kode sebelum melaporkannya |
| Modifikasi destruktif saat fixing dead code | Gunakan `edit_file_patch` mode aman; jangan hapus tanpa verifikasi referensi dinamis (misal dynamic import) |
| Duplikasi temuan lintas fase | Supervisor konsolidasi semua output ke satu tabel unified sebelum finalisasi |
| Waktu scan memakan banyak context budget | Setiap fase produce ringkasan paragraf + tabel, bukan dump mentah semua file |

---

## Catatan

- Proyek menggunakan **React 19 + TS 5.8 + Vite 6.4 + Tailwind v4 + Zustand + TanStack Query**
- Backend FastAPI berjalan di port **8082**; Vite dev server proxy `/api` ke sana
- Port frontend: **3005** (lihat `vite.config.ts`)
- Modul UU23 adalah yang terbesar: 14 halaman nested di `/evaluasi-uu23/*`
- **Tidak ada testing infrastructure** di frontend — scope audit hanya scan, bukan setup testing
- **Lokasi Output Utama:** `workspace/korespondensi-server/docs/frontend-audit-report.md`
- **Scratch Pad Temporer:** `tasks/workspace/TASK-195/` (dump per-fase sebelum konsolidasi)

---

## 📎 Lampiran: Template Brief Handoff Per-Fase

Setiap brief dari Supervisor ke Antigravity Agent HARUS memuat struktur berikut:

```
=== BRIEF AUDIT FASE {N} ===

Target: workspace/korespondensi-server/frontend/src/...
Scope: {deskripsi area yang dioptimalkan — jangan include node_modules/dist}
Patterns to Search: {pattern regex/glob spesifik yang dicari}
Output Expected: Scratch pad Markdown berisi tabel (file, line, kategori, evidence snippet)
Constraint: {misal "jangan modifikasi file", "utamakan accuracy over speed"}

=== END BRIEF ===
```

Contoh implementasi untuk Fase 1A:

```
=== BRIEF AUDIT FASE 1A ===

Target: workspace/korespondensi-server/frontend/src/
Scope: Seluruh TypeScript files (.ts/.tsx)
Patterns to Search: console\.log, console\.debug, console\.table, console\.time, debugger\b, TODO|FIXME.*prod
Output Expected: Tabel dengan kolom [file | line | pattern_matched | context_snippet]
Constraint: Distinguish antara console.error() valid (error handling) vs console.log/debugger (debug left-in-prod)

=== END BRIEF ===
```

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-14 | BACKLOG | supervisor | Task dibuat, 6 fase audit ditetapkan |
