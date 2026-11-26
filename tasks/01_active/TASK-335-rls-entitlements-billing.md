# TASK-335: RLS `satria_user_entitlements` & `satria_billing_orders` (:5432)

**Dibuat:** 2026-11-26
**Status:** ACTIVE — tahap 1 (kode + test) **selesai**; tahap 2 (policy/FORCE) menunggu DBA
**Priority:** HIGH
**Assignee:** Cline (kode & verifikasi) + DBA (policy/ FORCE di klaster `:5432`)
**Terkait:** TASK-333 (G3 4/6), `services/satria-mcp/src/entitlement_store.py`, `workspace/satria-billing/src/ledger.py`

---

## 1. Temuan (26 November 2026, saat verifikasi G3)

| Tabel | Owner | RLS | FORCE | Baris | Grant |
|---|---|---|---|---|---|
| `satria_user_entitlements` | `satria_app` | **f** | f | 4 | `satria_app` ALL, `satria_readonly` SELECT |
| `satria_billing_orders` | `satria_app` | **f** | f | 4 | `satria_app` ALL, `satria_readonly` SELECT |

Keduanya berisi data sensitif (tier berbayar, kuota, nominal, `snap_token`, `midtrans_transaction_id`).
`satria_readonly` (role pelaporan) dapat membaca **seluruh** baris semua pengguna.

**Pembaca/penulis kode:**
- `services/satria-mcp/src/entitlement_store.py` — `SELECT/UPDATE ... WHERE email = %s`, tanpa GUC.
- `workspace/satria-billing/src/ledger.py` — `INSERT/SELECT/UPDATE` berbasis `email`/`order_id`, tanpa GUC.

## 2. Rencana (dua tahap, tidak boleh langsung FORCE)

### Tahap 1 — kode men-set GUC (agen, tanpa risiko) — ✅ SELESAI 26 Nov 2026

1. ✅ `entitlement_store.py`: `_set_entitlement_context()` menjalankan
   `SELECT set_config('app.user_email', %s, true)` sebelum `SELECT`/`UPDATE`.
2. ✅ `workspace/satria-billing/src/ledger.py`: `_set_billing_rls_context()` menjalankan
   `SELECT set_config('app.identity_lookup','on',true)` di `create_order`, `get_order`,
   `claim_paid_order`, `mark_order_status`.
3. ✅ Test kontrak: `services/satria-mcp/tests/test_rls_guc_contract.py` — **6 test**
   (GUC selalu query pertama; tabel yang benar pada query kedua). Suite satria-mcp: **32 passed**.
4. ✅ Berkas SQL DBA: `config/sql/2026_11_26_rls_satria_entitlements_billing.sql` (idempoten,
   `FORCE` masih dikomentari).

### Tahap 2 — policy + FORCE (DBA)

```sql
ALTER TABLE public.satria_user_entitlements ENABLE ROW LEVEL SECURITY;
CREATE POLICY entitlements_owner ON public.satria_user_entitlements
  USING (current_setting('app.identity_lookup', true) = 'on'
         OR email = current_setting('app.user_email', true))
  WITH CHECK (current_setting('app.identity_lookup', true) = 'on'
         OR email = current_setting('app.user_email', true));

ALTER TABLE public.satria_billing_orders ENABLE ROW LEVEL SECURITY;
CREATE POLICY billing_owner ON public.satria_billing_orders
  USING (current_setting('app.identity_lookup', true) = 'on'
         OR email = current_setting('app.user_email', true))
  WITH CHECK (current_setting('app.identity_lookup', true) = 'on'
         OR email = current_setting('app.user_email', true));

ALTER TABLE public.satria_user_entitlements FORCE ROW LEVEL SECURITY;
ALTER TABLE public.satria_billing_orders FORCE ROW LEVEL SECURITY;
```

## 3. Verifikasi (G5)

| # | Kriteria | Perintah | Ambang |
|---|---|---|---|
| G5-1 | Tanpa GUC | `select count(*) from satria_user_entitlements` (role non-owner) | 0 |
| G5-2 | Owner email | `set_config('app.user_email','<email>',true)` | hanya baris email itu |
| G5-3 | Service billing | `app.identity_lookup='on'` | semua baris (wajar) |
| G5-4 | Tier tidak rusak | `pytest services/satria-mcp/tests` | semua lulus; tier efektif sama |
| G5-5 | Metrik | `M8_satria_rls` | `4/4` |
| G5-6 | Rollback | `ALTER TABLE ... NO FORCE` | data utuh |

## 4. Risiko

| Risiko | Mitigasi |
|---|---|
| Pemeriksaan tier berbayar gagal → user turun ke FREE | Tahap 1 (GUC) dulu + test tier; FORCE hanya setelah uji manual 1 akun berbayar |
| Billing tidak bisa membuat order untuk email lain | Policy mengizinkan `app.identity_lookup='on'` khusus layanan billing |
| `satria_readonly` kehilangan akses laporan | Beri role tersebut GUC lewat fungsi pelaporan; atau grant SELECT + policy `identity_lookup` untuk sesi laporan |

## 5. Log

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | ACTIVE | Cline | Temuan 2/4 tabel tanpa RLS; rencana disusun, menunggu persetujuan implementasi tahap 1 |
| 2026-11-26 | ACTIVE | Cline | **Tahap 1 selesai**: GUC `app.user_email` (entitlement) + `app.identity_lookup` (billing) dipasang di 6 titik akses; 6 test kontrak baru (suite satria-mcp 32 passed); SQL DBA siap. Tahap 2 menunggu eksekusi DBA |
