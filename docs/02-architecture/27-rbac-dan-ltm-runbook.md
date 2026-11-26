# Runbook RBAC & LTM — Satria (WhatsApp, LibreChat, MCP)

> **Tanggal:** 26 November 2026
> **Status:** Aktif — Fase 0–2 terpasang, Fase 3 terpasang dengan satu langkah DBA tertunda (RLS `FORCE` di `:5433`)
> **Rujukan:** `docs/09-proposals/22-rencana-implementasi-rbac-dan-ltm-satria.md`, `docs/09-proposals/19-arsitektur-rbac-lintas-kanal-wa-librechat-srikandi-resilience.md`
> **Pemilik operasional:** OWNER (kredensial & keputusan) · DBA (hak/parameter PostgreSQL) · AGENT (kode & verifikasi)

---

## 1. Matriks akses ringkas

| Peran fungsional | Capability utama | Office | ULA | Tier satria-mcp |
|---|---|---|---|---|
| `PUBLIC_RETAIL` | `public_research` | ditolak (kecuali tool presentasi) | ditolak | `free` (6 tool) |
| `STAF_UNIT` | `office_naskah`, `office_arsip_internal`, `ula_read_unit` | baca arsip + tulis naskah | baca | sesuai entitlement |
| `LOKET_ULA` | + `office_nomor_puu`, `ula_write_register` | penomoran resmi | tulis register | sesuai entitlement |
| `PIMPINAN_UNIT` | + `ula_read_all`, `hitl_approve` | baca lintas unit | baca semua | sesuai entitlement |
| `SUPERADMIN` | + `admin_system` | semua | semua | maksimum |

Sumber kebenaran: `servers/identity_rbac.py` (`ROLE_CAPABILITIES`) dan `servers/capability_guard.py`.
Tier efektif = `min(tier token, entitlement aktif)`; **tanpa email → selalu `free`**.

---

## 2. Alur identitas

```
WhatsApp  → servers/identity_rbac.resolve_unified_profile(whatsapp_id)  ─┐
LibreChat → X-User-Email → services/satria-mcp/src/identity.py          ─┴→ public.member_profiles
```

Aturan yang tidak boleh dilanggar:

1. Identitas **selalu** diresolusi server-side; header `X-User-Id` bukan dasar otorisasi.
2. Header bertipe WhatsApp/LID yang tidak cocok dengan profil → **403**.
3. Email kosong atau literal `{{...}}` → anonim → tier `free`, `is_admin=false`.
4. `tenant_id` diturunkan dari profil; tenant eksplisit yang tidak sesuai → **403**.
5. `is_admin` hanya bila `functional_role = SUPERADMIN`.

---

## 3. Namespace LTM

Konvensi: `puu:{domain}:{agent}`, `ghs:{domain}:{agent}`, atau `shared_{scope}`.
Modul tunggal: `servers/memory/namespace.py` (`BOT_SATRIA = puu:satria:memory`, `QUARANTINE`).

| Aturan | Nilai |
|---|---|
| Namespace terlarang | `default`, `bot:satria:memory` (dialias), `antigravity` |
| Penulisan | wajib kanonik; legacy hanya bila `MEMORY_ALLOW_LEGACY_NAMESPACE=1` |
| Principal stdio | `MCP_PRINCIPAL_NAMESPACE` (disuntikkan `servers/stdio_runner.py`) |
| Mode ketat | `MEMORY_REQUIRE_PRINCIPAL=1` menolak semua tulis tanpa principal |

**Migrasi/karantina**

```bash
# pratinjau
.venv/bin/python scripts/maintenance/migrate_ltm_namespace_satria.py --dry-run --all-legacy
# terapkan (butuh backup S0-6; gunakan --force hanya bila darurat)
.venv/bin/python scripts/maintenance/migrate_ltm_namespace_satria.py --apply --all-legacy
# verifikasi
.venv/bin/python scripts/ops/rbac_ltm_metrics.py   # M2/M3/M4
```

Rollback: pulihkan `storage/backups/rbac-ltm/memory_v2-*.db` dan `pg_ltm-*.dump` (S0-6).
Bentrok `(namespace,key)` diselesaikan dengan sufiks `#legacy-<id>`; laporan JSON mencatat pemetaan asal.

---

## 4. Kredensial & rotasi

| Variabel | Fungsi | Lokasi | Dampak rotasi |
|---|---|---|---|
| `WEBHOOK_SECRET` | gateway ↔ orchestrator/bot | `config/env/.env.core` | gateway & webhook harus sinkron |
| `SATRIA_ADMIN_SECRET` | konsol admin/sandbox | `config/env/.env.satria-admin` | klien admin harus diperbarui |
| `MEMORY_MCP_TOKEN` | HTTP MCP memory | `config/env/.env.workspace` | orchestrator (Bearer) & klien HTTP |
| `SATRIA_MCP_{FREE,PRO,INSTANSI}_TOKEN` | tier LibreChat | `config/env/.env.satria-mcp` | LibreChat header |
| `OFFICE_MCP_TOKEN`, `ULA_MCP_TOKEN` | server MCP internal | `config/env/.env.office` | LibreChat servers |
| `WA_SCOPE_SALT` | HMAC `scope_id` | `config/env/.env.messaging` | `--rotate` menghitung ulang hash |
| `MCP_IDENTITY_PG_*` | lookup `member_profiles` | `config/env/.env.satria-mcp` | restart satria-mcp |

Prosedur rotasi: (1) tambahkan nilai baru, (2) restart konsumen, (3) verifikasi 200/401, (4) hapus nilai lama.
Jangan pernah menulis nilai ke repo/log; semua berkas env mode `600` dan di-*ignore* Git.

---

## 5. RLS & database

| Klaster | Tabel | Status | Keterangan |
|---|---|---|---|
| `:5433` mcp_knowledge | `public.memories` | ENABLE, belum FORCE | owner `mcp_user` masih melewati policy |
| `:5433` | `public.member_profiles` | ENABLE, belum FORCE | lookup identitas men-set `app.identity_lookup` |
| `:5432` satria_retail | `satria_user_profiles` | **ENABLE + FORCE** | policy `app.tenant_id` |
| `:5432` | `satria_private_correspondence` | **ENABLE + FORCE** | policy `app.tenant_id` |
| `:5432` | `satria_user_entitlements`, `satria_billing_orders` | belum RLS | semantik lintas-tenant (billing) — ditunda |

GUC yang dipakai: `app.namespace` (memori), `app.namespace_all` (audit), `app.identity_lookup`, `app.tenant_id` (`*` = admin).

**Langkah DBA untuk menegakkan `:5433`** (hanya setelah aplikasi diverifikasi):

```sql
-- 1) backup: pg_dump -Fc -t public.memories -t public.member_profiles mcp_knowledge
-- 2) terapkan policy (idempoten)
\i config/sql/2026_11_26_rls_memories_profiles.sql
-- 3) aktifkan penegakan
ALTER TABLE public.memories FORCE ROW LEVEL SECURITY;
ALTER TABLE public.member_profiles FORCE ROW LEVEL SECURITY;
-- 4) verifikasi
SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class
WHERE relname IN ('memories','member_profiles');
```

Rollback: `ALTER TABLE ... NO FORCE ROW LEVEL SECURITY;` lalu `DISABLE` bila perlu.
Isolasi tenant `:5432` sudah terbukti: tanpa GUC → 0 baris; `setditjen` → 1; `*` → semua.

---

## 6. Audit logging & retensi

| Klaster | Status | Perintah verifikasi |
|---|---|---|
| `:5432` (container) | aktif: `log_connections=on`, `log_disconnections=on`, `log_statement=ddl` | `docker exec mcp-postgres psql -U aseps -d postgres -c "SHOW log_statement"` |
| `:5433` | **belum** (butuh superuser) | `ALTER SYSTEM SET log_connections='on'; ALTER SYSTEM SET log_statement='ddl'; SELECT pg_reload_conf();` |

Retensi memori: `recent` 30 hari (trigger `expires_at`); baris kedaluwarsa tidak muncul pada `list/search`
(diuji `servers/tests/test_memory_database.py::test_memori_kedaluwarsa_tidak_terlihat`).
Arsipkan log ≥14 hari ke `storage/logs/`.

---

## 7. Prosedur operasional

1. **Menambah pengguna** — `INSERT INTO public.member_profiles (canonical_user_id, email, whatsapp_id, segment, unit_code, functional_role, tier, updated_at) VALUES (...)`; verifikasi `/mcp/tools` menampilkan tool sesuai peran.
2. **Mengubah peran** — ubah `functional_role`; cache profil 60 detik (`clear_profile_cache()` untuk instan).
3. **Rotasi kredensial** — lihat §4.
4. **Migrasi namespace** — lihat §3; wajib `--dry-run` + backup.
5. **Insiden kebocoran LTM** — (a) hentikan penulis, (b) identifikasi namespace/pelaku via `metadata.sender_id`, (c) `memory_delete`/karantina, (d) rotasi `WA_SCOPE_SALT` bila identifier bocor, (e) catat di `TASK-333`.
6. **Menambah tabel ke `db_select`** — pastikan bukan tabel identitas; bila ber-tenant, tambahkan ke `_TENANT_FILTER_REQUIRED` dan tulis test.

---

## 8. Verifikasi rutin (Definition of Done)

```bash
.venv/bin/python scripts/ops/rbac_ltm_metrics.py     # M2/M3/M4/M8/M11/M12
make tasks-check
make gate                                             # lint + seluruh test
bash scripts/ops/mcp_health_check.sh
curl -s http://127.0.0.1:8105/health | python3 -m json.tool   # ltm_*
curl -s http://127.0.0.1:8001/health | python3 -m json.tool   # runtime=maf
```

Ambang: M3=0, M4≥95 %, M11=0, `M8_rls 2/2`, `M8_satria_rls 2/2`, `make gate` exit 0.

---

## 9. Eskalasi

| Gejala | Pemeriksaan pertama | PIC |
|---|---|---|
| Pengguna valid ditolak 403 | `member_profiles` (email/role/unit), cache 60 s | AGENT |
| Tool PRO tidak muncul | `satria_user_entitlements` + `tier` | OWNER |
| LTM kosong setelah RLS | GUC `app.namespace` / `app.tenant_id` ter-set? | AGENT/DBA |
| Migrasi mengulang namespace lama | cari penulis (`grep -rn "<namespace>" scripts/ services/`) | AGENT |
| `:5433` butuh FORCE/role baru | jalankan §5 sebagai DBA | DBA |

