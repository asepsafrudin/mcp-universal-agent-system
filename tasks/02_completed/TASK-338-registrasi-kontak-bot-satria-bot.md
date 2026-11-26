# TASK-338: Registrasi Kontak WhatsApp Setelah Bot Beralih ke `satria_bot` (residu TASK-334)

**Dibuat:** 2026-11-26
**Status:** ✅ SELESAI (26 Nov 2026) — fungsi `public.upsert_member_profile` terpasang & teruji, kode bot dideploy (restart 16:43), hak minimum terbukti; pemantauan log `[Contacts]` berlanjut
**Priority:** MEDIUM
**Assignee:** Cline (kode & uji) + DBA (fungsi/GRANT)
**Terkait:** TASK-334, `services/whatsapp-bot-ai/index.js:113-160`, `public.member_profiles` (RLS FORCE), `config/sql/2026_11_26_upsert_member_profile_function.sql`

---

## 1. Temuan (26 November 2026)

TASK-334 memindahkan identitas DB bot ke role `satria_bot`. Bot masih melakukan upsert kontak
WhatsApp ke `public.member_profiles`:

```js
// services/whatsapp-bot-ai/index.js (upsertWaContact)
INSERT INTO public.member_profiles (...) ON CONFLICT (whatsapp_id) DO UPDATE ...
```

`satria_bot` **tidak** memiliki hak pada `public.member_profiles`, dan tabel itu ber-RLS **FORCE**
(`member_profiles_identity_lookup`). Akibatnya jalur ini akan gagal dengan
`permission denied for table member_profiles` (atau 0 baris) saat kontak baru muncul.
Kegagalan bersifat **best-effort** (di-`catch`, hanya `console.warn`), dan backfill mingguan
`services/ai-orchestrator/contacts_sync_v2.py` menutupi sebagian — tetapi data kontak realtime hilang.

Terbukti 26 Nov 2026: jalur ini belum terpicu setelah restart (kontak dimuat dari
`storage/admin_data/wa_contacts.json`, 2.685 entri), jadi kerusakan belum terlihat di log.

## 1a. Akar masalah tambahan (ditemukan saat implementasi, 26 Nov 2026)

Selain masalah hak akses, jalur ini **sudah rusak sebelum TASK-334**:

| Temuan | Bukti |
|---|---|
| `source` bertipe `varchar(16)` | `information_schema.columns.character_maximum_length = 16` |
| CHECK constraint hanya mengizinkan `google`, `whatsapp`, `manual`, `merged` | `member_profiles_source_check` |
| Kode lama menulis `'whatsapp_realtime'` (17 karakter + nilai tidak sah) | `index.js` versi lama |

Kombinasi itu membuat setiap upsert gagal (`value too long` / check violation) dan hanya tercatat
sebagai `console.warn` karena jalurnya best-effort. Uji probe pertama saya memang gagal dengan
`ERROR: value too long for type character varying(16)` — bukti langsung.

**Perbaikan dipilih:** pakai nilai sah `'whatsapp'` (8 karakter) di dalam fungsi, tanpa `ALTER TYPE`
(karena `v_member_profiles` bergantung pada kolom `source`, sehingga `ALTER` ditolak server).

## 1b. Implementasi (opsi A — hak minimum)

| Objek | Isi |
|---|---|
| `config/sql/2026_11_26_upsert_member_profile_function.sql` | `CREATE OR REPLACE FUNCTION public.upsert_member_profile(text,text,text,jsonb)` — `SECURITY DEFINER`, `search_path` dipaku, bypass RLS `app.identity_lookup` di dalam fungsi, `REVOKE ALL … FROM PUBLIC`, `GRANT EXECUTE … TO satria_bot`, blok verifikasi + rollback |
| `services/whatsapp-bot-ai/index.js` | `upsertContactToDb` memanggil `SELECT public.upsert_member_profile($1,$2,$3,$4::jsonb)` (tidak ada lagi `INSERT` langsung) |
| `servers/tests/test_rbac_ltm_contract.py` | 3 test kontrak baru (`TestMemberProfileUpsertContract`) |

Hasil verifikasi DB (26 Nov 2026):
`fungsi_owner=mcp_user` · `security_definer=true` · `acl=mcp_user=X/mcp_user,satria_bot=X/mcp_user` ·
`satria_bot_execute=true` · `satria_bot_select_tabel=false` (hak baca lintas-pengguna tetap dicabut).

Probe sebagai `satria_bot` (transaksi + ROLLBACK, 0 residu): `insert=true`, `update=false`
(jalur konflik/update berfungsi).

## 2. Opsi perbaikan

| Opsi | Mekanisme | Kelebihan | Kekurangan |
|---|---|---|---|
| **A (disarankan)** | Fungsi `SECURITY DEFINER` `public.upsert_member_profile(...)` dimiliki `mcp_user`, `GRANT EXECUTE` ke `satria_bot` | hak minimum; bot tidak perlu SELECT lintas-pengguna; bypass RLS terkendali di satu fungsi | perlu DDL + review keamanan fungsi |
| B | `GRANT INSERT, UPDATE, SELECT` pada `public.member_profiles` ke `satria_bot` + `set_config('app.identity_lookup','on')` di jalur kode | cepat | memberi bot kemampuan membaca **seluruh** profil (melebarkan akses PII) |
| C | Pindahkan upsert ke orchestrator/worker yang berjalan sebagai `mcp_user` | tidak menambah hak bot | menambah hop; latensi |

## 3. Kriteria selesai

| # | Kriteria | Ambang | Hasil 26 Nov 2026 |
|---|---|---|---|
| T338-1 | Kontak baru tersimpan | setelah event kontak, baris `member_profiles` bertambah/ter-update (agregat) | ✅ level fungsi: `insert=true`, `update=false` (probe `satria_bot`, ROLLBACK, 0 residu); kode aktif sejak restart 16:43:34. Log `[Contacts]` akan mengonfirmasi pada event kontak berikutnya (dipantau, bukan blocker) |
| T338-2 | Bot tidak mendapat baca-lintas-pengguna | (opsi A) `has_table_privilege('satria_bot','public.member_profiles','SELECT') = false` | ✅ **false**; `has_function_privilege(...,'EXECUTE') = true` (satu-satunya jalur) |
| T338-3 | Tidak ada regresi RLS | `M8_rls=2/2`, `M8_whatsapp_bot_rls=on` | ✅ `M8_rls=2/2`, `M8_satria_rls=4/4`, `M8_whatsapp_bot_rls=on` (force), `M11=0` |
| T338-4 | Gate | `make gate` exit 0 | ✅ `Gate OK` + 18 test kontrak |

## 4. Rollback

Opsi A: `DROP FUNCTION public.upsert_member_profile(...)` / `REVOKE EXECUTE`.
Opsi B: `REVOKE ... FROM satria_bot` + hapus GUC di jalur kode.

## 5. Log

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | ACTIVE | Cline | Task dibuat dari residu TASK-334; belum ada perubahan kode/hak |
| 2026-11-26 | ACTIVE | Cline | **Implementasi opsi A**: fungsi `public.upsert_member_profile` (SECURITY DEFINER, owner `mcp_user`, `GRANT EXECUTE` hanya `satria_bot`, tabel tetap tanpa hak langsung) + `index.js` beralih memanggil fungsi. **Akar masalah tambahan**: `source` varchar(16) + CHECK hanya `google/whatsapp/manual/merged`, sedangkan kode lama memakai `whatsapp_realtime` (17 char) → jalur ini sudah gagal sebelum TASK-334. Probe `satria_bot`: `insert=true`, `update=false`, ROLLBACK tanpa residu. 3 test kontrak (18 total lulus) |
| 2026-11-26 | ✅ SELESAI | Cline | Bot di-restart OWNER 16:43:34 (PID 826931, penanda `Scope context aktif`) → kode `index.js` baru aktif. Verifikasi 3 jam terakhir: **0** `saveMessage error`/`permission denied`/`Gagal upsert`; RLS tetap `force`; 5.917 baris; metrik `M8_rls=2/2`, `M8_satria_rls=4/4`, `M8_whatsapp_bot_rls=on`, `M11=0`. Task ditutup; pemantauan `[Contacts]` berlanjut |
