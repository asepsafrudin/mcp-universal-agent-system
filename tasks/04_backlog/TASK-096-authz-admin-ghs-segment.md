# TASK-096: Authz Admin GHS Berbasis Segment (Bukan Substring Nama Profil)

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** CRITICAL  
**Assignee:** TBD

---

## Deskripsi

Commit 17 Juli menambahkan gating admin GHS di `services/ai-orchestrator/graph.py`:

```python
is_ghs_admin = "rt" in (state.get('sender_name') or '').lower() or "628999999999" in state['user_id']
```

Cek ini menggerbang tool **tulis** (`update_ghs_dues`, `update_ghs_ronda`, `add_ghs_announcement`, `sync_supabase_to_ghs`) tetapi:

1. **Trivially spoofable** — siapa pun bisa mengganti nama profil WhatsApp menjadi mengandung "rt" (mis. "RT 05") lalu mengubah data iuran warga.
2. **False-positive/negative** — substring "rt" bisa cocok/tidak cocok secara kebetulan pada nama asli; nomor hardcode `628999999999` adalah placeholder yang tidak bermakna.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] Keputusan admin diambil dari data otoritatif: lookup `public.member_profiles` berdasarkan `whatsapp_id` pengirim, cek `metadata->>'ghs_role' IN ('ketua_rt','bendahara','admin')` (atau kolom peran setara), BUKAN dari nama profil.
- [ ] Fallback konfigurasi: daftar nomor admin di env `GHS_ADMIN_PHONES` (comma-separated) untuk bootstrap sebelum metadata terisi.
- [ ] Tool tulis GHS menolak dengan pesan sopan saat caller bukan admin, dan penolakan tercatat di log.
- [ ] Test: simulasi pengirim dengan nama profil "RT Gadungan" (bukan admin di DB) → DITOLAK; admin sah dari DB → DITERIMA.

## Subtasks

- [ ] 096-A: Helper `is_ghs_admin(user_id) -> bool` berbasis member_profiles (+ env fallback)
- [ ] 096-B: Ganti cek substring di `graph.py` dengan helper tersebut
- [ ] 096-C: Test spoof & test admin sah

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Data peran admin belum ada di member_profiles | Sediakan seeding minimal via env `GHS_ADMIN_PHONES`; dokumentasikan cara set `metadata->>'ghs_role'` |

## Catatan

Pola yang sama (keputusan authz dari nama profil) harus diaudit juga di tempat lain — grep `sender_name` di seluruh `services/` dan pastikan tidak ada keputusan keamanan lain yang bergantung padanya.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |