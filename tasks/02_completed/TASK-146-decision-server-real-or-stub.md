# TASK-146: Decision Server — Implement Real ML atau Rename ke decision-stub

**Dibuat:** 2026-09-29  
**Status:** COMPLETED (Opsi A — diimplementasi sebagai Phase 8 TASK-115, 2026-09-29)  
**Priority:** HIGH  
**Assignee:** Cline IDE (user memilih Opsi A)  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #4 (HIGH):** Server `servers/decision/server.py` saat ini mengandung **placebo pattern** — menggunakan `time.sleep(1.1)` untuk menyamar sebagai ML inference padahal tidak ada model yang dipanggil. Ini **DECEPTIVE** karena:

1. Client percaya mereka dapat hasil ML inference
2. Audit trail menunjukkan "decision made by ML" padahal random/sleep
3. Bisa menyebabkan keputusan bisnis salah di production
4. Melanggar prinsip transparansi AI (EU AI Act, ISO 42001)

## Opsi Implementasi

### Opsi A: Implement Real ML Inference (Recommended untuk production)
- Integrasikan model ML ringan (sklearn, ONNX Runtime, atau transformers quantised)
- Decision types: priority queue, routing, fallback selection
- Tambah confidence score + explanation
- Fallback ke deterministic rule-based jika model unavailable (dengan explicit warning)

### Opsi B: Rename ke decision-stub (Quick win untuk transparency)
- Rename `servers/decision/server.py` → `servers/decision_stub/server.py`
- Update semua references di `config/*.json`, README, docs
- Tool description jujur: "Deterministic placeholder for future ML inference"
- Schedule TASK-XXX-FUTURE untuk real ML implementation

### Opsi C: Hybrid — Deterministic + Honest
- Implement deterministic decision logic (rule-based, configurable)
- **Tidak** pakai `time.sleep()` — langsung return result
- Mark sebagai "experimental" atau "alpha" di version
- Tambahkan TODO comment untuk future ML upgrade

## Acceptance Criteria (tergantung opsi yang dipilih)

### Jika Opsi A:
- [x] Model ML lightweight (sklearn atau ONNX) ter-integrasi
- [x] Inference time <500ms (no sleep!)
- [x] Confidence score returned
- [x] Fallback ke rule-based dengan explicit warning (bukan silent)
- [x] Tests verifying real inference output (bukan random)
- [x] Documentation jujur: "Decision server menggunakan [model name]"

### Jika Opsi B:
- [ ] Folder/file renamed ke `decision-stub` atau `decision-placeholder`
- [ ] Tool description menjelaskan: ini stub, bukan ML
- [ ] README + config di-update
- [ ] Backward compatibility: alias `decision` → `decision-stub` deprecation warning

### Jika Opsi C:
- [ ] `time.sleep()` dihapus total
- [ ] Deterministic rule logic implemented
- [ ] Version bumped ke 0.2.0-alpha dengan explicit warning
- [ ] Tests verifying deterministic output (same input → same output)

## Subtasks

- [x] **146-A:** Diskusi user: pilih Opsi A, B, atau C → **Opsi A** dipilih user
- [x] **146-B (jika A):** Pilih ML model + integrate → TF-IDF + LogisticRegression (sklearn)
- [ ] **146-B (jika B):** Rename + update references (tidak dipilih)
- [ ] **146-B (jika C):** Implement deterministic rule logic (rule-based tetap dipakai sebagai fallback eksplisit, bukan inti)
- [x] **146-C:** Update tests + docs sesuai opsi

## Dependensi

- **Depends on:** User decision (A/B/C)
- **Blocks:** None
- **Diskusi urgent:** Karena deceptive pattern, jangan di-merge ke production sampai salah satu opsi diimplementasi

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Opsi A: ML model tidak akurat | Pakai model sederhana + human review untuk critical decisions |
| Opsi B: Breaking change untuk existing clients | Deprecation warning + 2-release cycle untuk remove alias |
| Opsi C: Terlalu simple untuk use case | Tambahkan TODO untuk future ML, bukan final solution |

## Rekomendasi Auditor

**Opsi A** paling sesuai untuk repositori AI-focused, **Opsi B** paling aman secara legal/compliance, **Opsi C** paling cepat selesai. Diskusikan dengan user sebelum eksekusi.

## Catatan untuk Agent

- File target: `servers/decision/server.py`, `config/*.json`, `README.md`, `ARCHITECTURE.md`
- JANGAN push perubahan ke production sampai user konfirmasi opsi
- Tandai semua perubahan dengan `# TASK-146:` comment untuk traceability

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #4 — menunggu diskusi user |
| 2026-09-29 | COMPLETED | Cline IDE | Opsi A diimplementasi sebagai Phase 8 (TASK-115-S): `servers/decision/ml/` (TF-IDF+LogReg, 220 sampel bilingual), CV accuracy 90.9% (stratified 5-fold), latensi ~1.1 ms, anti-deception guard. Lihat `docs/09-proposals/proposal_modular_mcp.md` Phase 8 |
