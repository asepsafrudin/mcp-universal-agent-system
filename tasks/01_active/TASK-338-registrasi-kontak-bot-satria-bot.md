# TASK-338: Registrasi Kontak WhatsApp Setelah Bot Beralih ke `satria_bot` (residu TASK-334)

**Dibuat:** 2026-11-26
**Status:** ACTIVE
**Priority:** MEDIUM
**Assignee:** Cline (kode & uji) + DBA (fungsi/GRANT)
**Terkait:** TASK-334, `services/whatsapp-bot-ai/index.js:139-160`, `public.member_profiles` (RLS FORCE)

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

## 2. Opsi perbaikan

| Opsi | Mekanisme | Kelebihan | Kekurangan |
|---|---|---|---|
| **A (disarankan)** | Fungsi `SECURITY DEFINER` `public.upsert_member_profile(...)` dimiliki `mcp_user`, `GRANT EXECUTE` ke `satria_bot` | hak minimum; bot tidak perlu SELECT lintas-pengguna; bypass RLS terkendali di satu fungsi | perlu DDL + review keamanan fungsi |
| B | `GRANT INSERT, UPDATE, SELECT` pada `public.member_profiles` ke `satria_bot` + `set_config('app.identity_lookup','on')` di jalur kode | cepat | memberi bot kemampuan membaca **seluruh** profil (melebarkan akses PII) |
| C | Pindahkan upsert ke orchestrator/worker yang berjalan sebagai `mcp_user` | tidak menambah hak bot | menambah hop; latensi |

## 3. Kriteria selesai

| # | Kriteria | Ambang |
|---|---|---|
| T338-1 | Kontak baru tersimpan | setelah event kontak, baris `member_profiles` bertambah/ter-update (agregat) |
| T338-2 | Bot tidak mendapat baca-lintas-pengguna | (opsi A) `has_table_privilege('satria_bot','public.member_profiles','SELECT') = false` |
| T338-3 | Tidak ada regresi RLS | `M8_rls=2/2`, `M8_whatsapp_bot_rls=on` |
| T338-4 | Gate | `make gate` exit 0 |

## 4. Rollback

Opsi A: `DROP FUNCTION public.upsert_member_profile(...)` / `REVOKE EXECUTE`.
Opsi B: `REVOKE ... FROM satria_bot` + hapus GUC di jalur kode.

## 5. Log

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | ACTIVE | Cline | Task dibuat dari residu TASK-334; belum ada perubahan kode/hak |
