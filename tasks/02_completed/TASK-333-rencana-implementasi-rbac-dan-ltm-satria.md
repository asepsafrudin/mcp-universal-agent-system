# TASK-333: Rencana Implementasi RBAC & Isolasi LTM Satria (WhatsApp + LibreChat)

**Dibuat:** 2026-11-26
**Status:** ✅ SELESAI (26 Nov 2026) — G0–G3 lulus, TASK-334 (isolasi `whatsapp_bot.memories`) & TASK-335 (RLS billing) selesai; residu path guard dilacak di **TASK-336**
**Priority:** HIGH
**Assignee:** Cline (kode & verifikasi) + OWNER (kredensial/restart) + DBA (hak & konfigurasi PostgreSQL)
**Terkait:** `docs/09-proposals/22-rencana-implementasi-rbac-dan-ltm-satria.md` (rencana induk), `docs/09-proposals/19-arsitektur-rbac-lintas-kanal-wa-librechat-srikandi-resilience.md` (blueprint), `docs/09-proposals/18-librechat-gemini-ux-audit-dan-rencana-implementasi.md`, TASK-318 (postur PostgreSQL), TASK-324 (namespace legacy)

---

## Deskripsi

Menindaklanjuti audit RBAC & akses LTM database (26 November 2026) yang menemukan: kebocoran memori lintas-pengguna pada Satria Bot WhatsApp, `mcp-office`/`mcp-ula` terekspos ke seluruh akun LibreChat, otorisasi ULA fail-open, fragmentasi 3 konvensi namespace LTM, dan `db_select` yang membuka kolom PII.

Task ini mengeksekusi 31 langkah dalam 4 fase sebagaimana dokumen rencana induk. **Setiap langkah hanya boleh ditandai selesai bila perintah verifikasi dan ambang lulusnya terbukti** (bukti disimpan di `storage/reports/rbac-ltm/`).

## Progres Fase 0 — 26 November 2026

| Langkah | Status | Hasil terukur | Bukti |
|---|---|---|---|
| S0-1 | ✅ | `:5432` hanya `127.0.0.1`; data `satria_retail` utuh (2/1/4/4) | `storage/reports/rbac-ltm/S0-1.txt` |
| S0-2 | ✅ | `/health=200`, POST tanpa token `401`, dengan token `200` | `S0-2.txt` |
| S0-3 | ✅ | `registrationEnabled=false`; 7 user & 5 Agent utuh | `S0-3.txt` |
| S0-4 | ✅ | 4 server tetap terdefinisi di YAML (wajib oleh LibreChat), tetapi `chatMenu=false` memblokir chat non-Agent (dibuktikan docstring SDK v0.8.8) dan penugasan efektif per-Agent via `agent.mcpServerNames` (office→3 Agent, ula→1 Agent); `db.mcpservers`=0. Residu `interface.agents=true` diterima OWNER (opsi A) | `G0-s0-4.txt`, `S0-4.txt` |
| S0-5 | ✅ | webhook `401`, admin `200`, `/webhook/wa` tetap `422` | `S0-5.txt` |
| S0-6 | ✅ | backup 17 MB SQLite + 2 MB PG; baseline JSON | `S0-6-baseline.json`, `G0-post-fase0.json` |

**Keputusan yang masih terbuka**

1. ~~**S0-4 penuh = S1-3**~~ — **TERTUTUP (26 Nov 2026)**: capability gate `allocate_nomor_puu` + `query_preseden_naskah_dinas`/`query_register_puu` sudah terpasang di `servers/office` (S1-3), dan S0-4 diverifikasi ulang secara mekanisme (bukti `storage/reports/rbac-ltm/G0-s0-4.txt`).
2. **Klien konsol admin** wajib beralih ke `SATRIA_ADMIN_SECRET` (`config/env/.env.satria-admin`). Fallback legacy **default mati** dan hanya aktif bila `SATRIA_ALLOW_LEGACY_ADMIN=1` dieksplisitkan → aman secara default, tidak perlu task lanjutan.
3. **Server memori tidak dijalankan sebagai unit** — keputusan S2-7: transport terpilih `direct_sqlite` (`/health :8105` → `ltm_transport=direct_sqlite`, `ltm_active=true`), sehingga template unit sengaja tidak dipasang. Dicatat sebagai keputusan, bukan residu.
4. **Residu path guard** (temuan S1-3): penyempitan cakupan berkas office per-pengguna → **TASK-336**.

**Catatan teknis penting:** token memori **wajib** bernama `MEMORY_MCP_TOKEN` (bukan `MCP_API_TOKEN`). `MCP_API_TOKEN` adalah token default seluruh server MCP; memakainya untuk satu server memicu kegagalan lintas-server (terbukti saat eksekusi dan sudah diperbaiki).

## Progres Fase 1 — 26 November 2026 (S1-1 … S1-3)

| Langkah | Status | Hasil terukur | Bukti |
|---|---|---|---|
| S1-1 ULA fail-closed | ✅ | tanpa email `403`; owner `200`; unknown `403`; 4 unit case fail-closed | `S1-1.txt` |
| S1-2 Capability ULA | ✅ | 9 tool dipetakan; STAF `ula_register_intake` `403`, LOKET lolos, PUBLIC `ula_search_intake` `403` | `S1-2.txt` |
| S1-3 Capability office | ✅ | `query_register_puu`: no-email `403`, owner `200`; `allocate` unknown `403`; STAF `read_docx` `200` tetapi `allocate` `403` | `S1-3.txt` |

**Modul baru:** `servers/capability_guard.py` — satu sumber logika capability (`capabilities_for_email`, `enforce_capability`), dipakai `servers.office` dan `servers.ula`; 18 test regresi di `servers/tests/test_rbac_ltm_plan.py`.

**Temuan tambahan (sudah dimitigasi):** `servers/office/tools/path_guard.py` mengizinkan seluruh `/home/aseps/MCP` + OneDrive PUU, sehingga `read_docx`/`read_xlsx`/`extract_text_pdf`/`compress_pdf` adalah jalur baca data internal. Keempatnya ikut di-gate `office_arsip_internal`. Penyempitan path guard per-pengguna dijadwalkan Fase 3.

**Sisa Fase 1 (belum dieksekusi):** S1-4 identitas server-side, S1-5 auth endpoint gateway WA, S1-6 CORS, S1-7 hapus default `superadmin`, S1-8 rate limit, S1-9 `is_admin`, S1-10 entitlement fail-closed, S1-11 tenant wajib, S1-12 visibilitas tier.

## Progres Fase 1b — 26 November 2026 (S1-4, S1-5, S1-7, S1-9, S1-10, S1-11)

| Langkah | Status | Hasil terukur | Bukti |
|---|---|---|---|
| S1-4 identitas server-side | ✅ | owner → `satria:user:setditjen:ed9e7161-…`; spoof `X-User-Id` WhatsApp → `403` | `S1-4.txt` |
| S1-5 auth gateway WA | ✅ | 5 endpoint: tanpa secret `401`, dengan secret `200` | `S1-5.txt` |
| S1-7 hapus default superadmin | ✅ | tanpa `user_id` `403`; `superadmin` `403`; JID resmi `200` | `S1-7.txt` |
| S1-9 admin hanya SUPERADMIN | ✅ | audit internal owner `200`; peran non-superadmin `is_admin=False` | `S1-9.txt` |
| S1-10 entitlement fail-closed | ✅ | token PRO tanpa email → `free` (6 tool); email tak dikenal → `free` | `S1-10.txt` |
| S1-11 tenant terverifikasi | ✅ | `X-Tenant-Id: tenant-liar` → `403` | `S1-11.txt` |

**Modul/berkas baru:** `services/satria-mcp/src/identity.py` (resolusi profil dari `member_profiles`), `services/satria-mcp/tests/test_identity_s1.py` (7 test).

**Perubahan env (lokal, mode 600, gitignored):** `MCP_IDENTITY_PG_{HOST,PORT,DB,USER,PASSWORD}` di `config/env/.env.satria-mcp` agar proses tidak perlu memuat seluruh `.env.core`.

**Perubahan perilaku disengaja:** PRO kini wajib email + baris `satria_user_entitlements`; sesi tanpa email hanya melihat 6 tool zona hijau; admin lintas-tenant memakai `search_all(tenant_id=None)`.

**Sisa Fase 1:** S1-6 (CORS), S1-8 (rate limit/dedup webhook), S1-12 (visibilitas tier LibreChat).

## Progres Fase 1c — 26 November 2026 (S1-6, S1-8, S1-12) — **Fase 1 selesai**

| Langkah | Status | Hasil terukur | Bukti |
|---|---|---|---|
| S1-6 CORS | ✅ | origin jahat tanpa ACAO; origin resmi ACAO benar; wildcard dibuang dari konfigurasi | `S1-6.txt` |
| S1-8 rate limit + dedup | ✅ | duplikat → `duplicate_ignored`; `/health.webhook_guard` `accepted=1, blocked=1`; 429 saat kuota habis (test) | `S1-8.txt` |
| S1-12 visibilitas tier | ✅ | 4 server MCP `chatMenu:false`; FREE 6 tool; PRO token tanpa entitlement 6 tool; PRO ber-entitlement 9 tool | `S1-12.txt` |

**Modul baru:** `workspace/satria-bot/src/webhook_guard.py` + `scripts/test_webhook_guard.py` (5 test).

**G1: 11/11 metrik lulus.** Fase 2 (isolasi & unifikasi LTM) siap dibuka.

## Progres Fase 2 — 26 November 2026 (S2-1 … S2-7) — **Fase 2 selesai**

| Langkah | Status | Hasil terukur | Bukti |
|---|---|---|---|
| S2-1 resolver kanonik | ✅ | `servers/memory/namespace.py`; 0 literal `bot:satria:memory` di kode produksi | `S2-1.txt` |
| S2-2 migrasi data | ✅ | 9 SQLite + 125 PG legacy; 44 namespace legacy → kanonik/karantina; total 745/771 utuh | `S2-2-migration-*.json` |
| S2-3 isolasi eksak | ✅ | 4 skenario; prefix nomor tidak bocor | `S2-3.txt` |
| S2-4 authz namespace | ✅ | 11 test (own, cross, shared baca/tulis, mode ketat) | `S2-4.txt` |
| S2-5 principal stdio | ✅ | `MCP_PRINCIPAL_NAMESPACE` diteruskan ke tool memori | `S2-5.txt` |
| S2-6 privasi identifier | ✅ | 5.901/5.901 ter-hash + mask; 0 tanpa hash; log `sha256:<8>` | `S2-6.txt` |
| S2-7 health jujur | ✅ | `ltm_transport=direct_sqlite`, `ltm_namespace=puu:satria:memory`, `ltm_degraded` | `S2-7.txt` |

**Metrik akhir Fase 2:** M2 20 namespace kanonik · M3 0 · M4 kanonik 100 % · M11 0 tanpa hash.

**Deviasi terdokumentasi:** M4 diukur sebagai higiene namespace (bukan visibilitas global tool); tool `ltm_*` tetap least-privilege pada `shared_tech`.

## Progres Fase 3 — 26 November 2026 (S3-1 … S3-6)

| Langkah | Status | Hasil terukur | Bukti |
|---|---|---|---|
| S3-1 RLS memori/profil | ✅ | `public.memories` + `member_profiles` **FORCE 2/2**; tanpa GUC = 0 baris, dengan GUC = 801 baris/21 ns; GUC di 8 jalur + 6 tambahan | live + `make gate` |
| S3-2 RLS tenant satria | ⚠️ 2/4 | `satria_user_profiles` & `satria_private_correspondence` FORCE; `satria_user_entitlements`/`satria_billing_orders` belum → **TASK-335** | live |
| S3-3 `db_select` PII | ✅ | 6 kolom PII + tabel `member_profiles` + filter namespace/tenant wajib + allowlist namespace | 11 test |
| S3-4 audit & retensi | ✅ | `:5432` + `:5433` aktif (`on/on/ddl`, SIGHUP 09:29); bukti `connection authorized` + DDL probe di log | `S3-audit-5433.txt` |
| S3-5 gate & kontrak | ✅ | `make test` mencakup satria-mcp + satria-bot; 6 test kontrak | gate |
| S3-6 runbook | ✅ | `docs/02-architecture/27-rbac-dan-ltm-runbook.md` | — |

**Temuan:** penulis `sync-antigravity-brain` mengembalikan 112 baris ke namespace legacy tiap jam → dipindah ke `puu:antigravity:brain`; M4 kembali 100 %.

**Sisa yang butuh DBA/OWNER:** role DB terbatas (`memory_ro`, `satria_bot`), RLS 2 tabel satria (**TASK-335**), dan isolasi `whatsapp_bot.memories` (**TASK-334**).

## Acceptance Criteria

- [x] Gerbang G0 lulus 6/6: `:5432` hanya loopback, token server memori aktif (POST tanpa token = 401), registrasi tertutup, 0 server internal global, secret webhook ≠ admin, snapshot baseline tercatat. **S0-4 diverifikasi ulang 26 Nov 2026**: 0 server internal terjangkau chat non-Agent (bukti `storage/reports/rbac-ltm/G0-s0-4.txt`; residu `interface.agents=true` diterima OWNER, opsi A).
- [x] Gerbang G1 lulus: ULA fail-closed 6/6 kasus, capability per tool, `PUBLIC_RETAIL` 403 pada 3 alat office internal, spoof identitas 403, 0 endpoint gateway tanpa auth, 0 CORS wildcard, admin hanya `SUPERADMIN`, tanpa email = FREE, tanpa tenant = 400.
- [x] Gerbang G2 lulus: 0 kebocoran pada 6 skenario isolasi, 1 konvensi namespace (`puu:satria:memory`), 0 baris `default`/`bot:satria:memory`, cakupan tool ≥ 95 %, otorisasi namespace 4/4, 0 JID mentah pada log baru, health LTM jujur.
- [x] Gerbang G3 lulus: **RLS 6/6 ✅** (`public.memories`, `public.member_profiles` + 4 tabel `satria_*` semuanya FORCE), 7/7 kolom PII ditolak `db_select`, **role DB 3/3 ✅** (`satria_readonly`, `memory_ro` NOLOGIN+SELECT, `satria_bot` LOGIN+DML terbatas), audit log aktif (`:5432` + `:5433` ✅), `make gate` exit 0, runbook tersedia.
- [x] `make tasks-check` dan `make gate` exit 0; `git status -sb` bersih untuk seluruh path TASK-333/334; commit atomik per langkah. *(Catatan: drift pra-ada di `.agents/*`, `.mcp.json`, `config/modular-servers.json`, `core`, `.github/*` bukan bagian task ini dan tidak diubah.)*
- [x] Tidak ada `sudo` dari agen; tidak ada penghapusan data tanpa backup terverifikasi. *(Langkah superuser dijalankan OWNER; agen hanya DDL sebagai pemilik tabel `satria_bot` yang tidak butuh sudo.)*

## Subtasks

- [x] TASK-333-A: Fase 0 — Containment (S0-1…S0-6) + gerbang G0 — **6/6 lulus** (S0-4 diverifikasi ulang 26 Nov 2026; capability gate tetap di S1-3 sebagai lapisan kedua)
- [x] TASK-333-B: Fase 1a — ULA & office (S1-1…S1-3)
- [x] TASK-333-C: Fase 1b — Identitas & tier satria-mcp (S1-4, S1-9…S1-11)
- [x] TASK-333-D: Fase 1c — Gateway WhatsApp & LibreChat (S1-5…S1-8, S1-12) + gerbang G1
- [x] TASK-333-E: Fase 2a — Resolver namespace, migrasi data, filter isolasi (S2-1…S2-3)
- [x] TASK-333-F: Fase 2b — Otorisasi namespace, redaksi PII, health (S2-4…S2-7) + gerbang G2
- [ ] TASK-333-G: Fase 3a — RLS, role DB, denylist PII, audit (S3-1…S3-4) — RLS+audit selesai; sisa role DB (DBA) + 2 tabel satria (TASK-335)
- [x] TASK-333-H: Fase 3b — Gate regresi, test kontrak, runbook (S3-5, S3-6)

## Dependensi

- Depends on: TASK-318 (backup PostgreSQL terverifikasi sebagai prasyarat rollback data)
- Blocks: improvisasi fitur Satria WhatsApp & LibreChat (tidak ada fitur baru sebelum G1 lulus)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| RLS memutus kueri aplikasi | `SET LOCAL app.namespace` di semua jalur koneksi; uji DB salinan; rollback `NO FORCE` (lalu `DISABLE` bila perlu) |
| Migrasi namespace kehilangan baris | `--dry-run` wajib, backup S0-6, idempoten, verifikasi total baris sebelum = sesudah |
| Rotasi token memutus klien | jendela dual-token 24 jam; restart berurutan; monitor 401 |
| Perubahan `listen_addresses` memutus layanan | maintenance terjadwal; `pg_isready` + koneksi aplikasi diverifikasi |
| Perluasan gate flaky/lambat | pisahkan target `test-extended`; perbaiki flake sebelum masuk `gate` |
| LibreChat tidak punya ACL per-user | gate di sisi MCP (entitlement + capability), bukan UI |

## Catatan

- Rencana induk memuat perintah verifikasi, ambang lulus, rollback, PIC, dan estimasi per langkah: [`docs/09-proposals/22-rencana-implementasi-rbac-dan-ltm-satria.md`](../../docs/09-proposals/22-rencana-implementasi-rbac-dan-ltm-satria.md).
- Baseline metrik (M1–M12) diukur 26 November 2026; setiap gerbang wajib menjalankan ulang `scripts/ops/rbac_ltm_metrics.py` (dibuat pada S0-6).
- Perubahan hak/parameter PostgreSQL dikerjakan `OWNER`/`DBA`; agen hanya memverifikasi dan mencatat bukti.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-11-26 | ACTIVE | Cline | Task dibuat dari audit RBAC & LTM; Fase 0 siap dijalankan, menunggu eksekusi OWNER/DBA untuk S0-1/S0-3 |
| 2026-11-26 | ACTIVE | Cline | Fase 0 dieksekusi: S0-1, S0-2, S0-3, S0-5, S0-6 lulus; S0-4 parsial (capability gate → S1-3). Regresi: 510+ test hijau; temuan blast-radius `MCP_API_TOKEN` dikoreksi menjadi `MEMORY_MCP_TOKEN` |
| 2026-11-26 | ACTIVE | Cline | S1-1/S1-2/S1-3 selesai: ULA fail-closed, capability ULA 9 tool, capability office 12 tool via `servers/capability_guard.py`; 18 test regresi; bukti live 403/200 sesuai matriks peran |
| 2026-11-26 | ACTIVE | Cline | S1-4/S1-5/S1-7/S1-9/S1-10/S1-11 selesai: identitas dari `member_profiles`, gateway WA 5 endpoint ber-auth, admin hanya SUPERADMIN, entitlement & tenant fail-closed; 26 test satria-mcp hijau |
| 2026-11-26 | ACTIVE | Cline | Fase 1 selesai: S1-6 CORS allowlist, S1-8 rate-limit+dedup webhook (5 test), S1-12 chatMenu+tier; G1 11/11 lulus |
| 2026-11-26 | ACTIVE | Cline | Fase 2 selesai: namespace kanonik (57→20), migrasi 134 baris legacy + karantina, isolasi eksak, authz+principal, hash JID 5.901 baris, health jujur; G2 7/7 |
| 2026-11-26 | ACTIVE | Cline | Koreksi: jalur WhatsApp memakai MAF di `:8001`; `/health` memisahkan `maf_runtime` dari `legacy_mcp_init`; `POST /api/v1/chat/sync` diverifikasi 200 (5,4 s) |
| 2026-11-26 | ACTIVE | Cline | Fase 3: RLS `:5433` ENABLE (FORCE menunggu DBA), RLS+FORCE tenant `:5432` terbukti (0/1/2), `db_select` PII ditutup, audit `:5432` aktif, gate diperluas, runbook; M4 100% |
| 2026-11-26 | ACTIVE | Cline | Prasyarat FORCE dilengkapi: GUC di `tool_bindings`, `mcp_tools`, `native_memory_client`, `sync_antigravity_*`, `harvest_naskah`, `sync_contacts`; `db_select` allowlist namespace; runbook prosedur 2 tahap (1a profil, 1b memori) |
| 2026-11-26 | ACTIVE | OWNER | **Tahap 1a selesai**: `member_profiles` `relforcerowsecurity=t` (backup `storage/backups/rbac-ltm/pre_force_member_profiles_20261126T092341.dump`); `/mcp/tools` identitas owner tetap HTTP 200 |
| 2026-11-26 | ACTIVE | Cline | Temuan verifikasi: `whatsapp_bot.memories` (5.905 baris/14 MB) RLS **off** di luar schema `public`; tidak di-FORCE agar bot `:3001` tidak putus → **TASK-334**; metrik `M8_whatsapp_bot_rls=off` ditambahkan + verifikasi skrip kini schema-qualified |
| 2026-11-26 | ACTIVE | OWNER+Cline | **Audit `:5433` aktif & terbukti**: SIGHUP 09:29 mencatat `log_connections/disconnections=on`, `log_statement=ddl`; `connection authorized` dan DDL probe ter-log. Bukti: `storage/reports/rbac-ltm/S3-audit-5433.txt`. Tahap 1b (`memories`) menunggu jendela 24 jam |
| 2026-11-26 | ACTIVE | OWNER+Cline | **Tahap 1b selesai**: `public.memories` FORCE (`t\|t`); tanpa GUC = 0 baris, dengan bypass = **801 baris/21 ns** (data utuh); probe INSERT+ROLLBACK sukses; 24 test memori lulus; antigravity dry-run membaca 112 baris |
| 2026-11-26 | ACTIVE | Cline | Metrik pasca-FORCE dipulihkan: `app.namespace_all='on'` di `rbac_ltm_metrics.py` + `migrate_ltm_namespace_satria.py` (sebelumnya 0 baris → M4 0 %); hasil M2=21, M4=100 %. Temuan `satria_user_entitlements`/`satria_billing_orders` RLS off → **TASK-335** |
| 2026-11-26 | ACTIVE | Cline | **G3 RLS 6/6 tercapai**: TASK-335 policy+FORCE 2/2 via container `mcp-postgres` (tanpa GUC=0, user=1, service=4; tier `pro` tetap). Sisa G3: role `memory_ro`/`satria_bot` (butuh `sudo` lokal) |
| 2026-11-26 | ACTIVE | OWNER+Cline | **G3 LULUS**: role terverifikasi — `satria_bot` LOGIN non-super (DML `whatsapp_bot.memories`), `memory_ro` NOLOGIN (SELECT `public.memories`/`member_profiles`) → role 3/3. Proyek `workspace/satria-billing` kini dilacak Git (`.gitignore` dikecualikan; `.env.example` template ikut) |
| 2026-11-26 | ACTIVE | OWNER+Cline | **G0 LULUS 6/6** — S0-4 diverifikasi ulang secara mekanisme: 4 server tetap di YAML (wajib LibreChat), `chatMenu=false` memblokir chat non-Agent, penugasan per-Agent via `agent.mcpServerNames`, `db.mcpservers=0`. Residu `interface.agents=true` diterima OWNER (opsi A); residu path guard office → **TASK-336**. Bukti: `storage/reports/rbac-ltm/G0-s0-4.txt` |
| 2026-11-26 | ✅ SELESAI | OWNER+Cline | **TASK DITUTUP**: G0–G3 lulus; TASK-334 (kepemilikan `satria_bot` + RLS per-scope `whatsapp_bot.memories`, `M8_whatsapp_bot_rls=on`) dan TASK-335 (RLS billing) selesai; `make gate` → **Gate OK**; runbook §4/§5/§7.7/§8 diperbarui. Residu path guard office dilanjutkan di TASK-336 |
