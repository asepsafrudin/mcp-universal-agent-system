---
name: legal-7-pillars
description: >
  Panduan operasional Legal Agent untuk analisis, penyusunan, dan harmonisasi
  produk hukum berbasis Taksonomi 7 Pilar DIM v2.0 (Ditjen Pembangunan Daerah).
  Mencakup pipeline lengkap dari parsing AST, PUEBI linting, validasi hierarki,
  disposisi DIM, hingga closed-loop governance loop.
version: "2.0.0"
tags: [legal, hukum, PUU, DIM, perda, peraturan, PUEBI, hierarki, SPM]
dependencies:
  - mcp-ltm-manager
  - legal-6-dimensions-evaluator
---

# 📜 SKILL: Legal Agent — 7 Pilar DIM v2.0

## 🎯 Tujuan

Skill ini memandu Legal Agent dalam melaksanakan analisis dan penyusunan
produk hukum menggunakan **Taksonomi 7 Pilar DIM v2.0**, yang mengekspansi
kemampuan 6 Dimensi BPHN menjadi pipeline drafting-hingga-governance yang lengkap.

---

## 🏗️ Arsitektur 7 Pilar

```
Pilar 1: Norm Transformation    → AST Manipulation (Split/Merge/Renumber/Amend)
Pilar 2: Editorial & PUEBI      → Compliance Check + Glosarium Harmonizer
Pilar 3: Hierarchy Validation   → UU 12/2011 + Non-Statutory Classifier
Pilar 4: Jurisdiction Analysis  → Portfolio K/L + SKB Generator
Pilar 5: Mandate Instruments    → SPBE + Fiskal APBD + Standar Fasilitas
Pilar 6: DIM Disposition        → Matrix DIM + Justifikasi Yuridis Otomatis
Pilar 7: Governance Loop        → Lifecycle Monitor + Sunset Trigger + Closed-Loop
```

**Relasi dengan 6 Dimensi BPHN:**
- Dimensi 1–6 BPHN tetap menjadi **engine evaluasi substansi** (Pilar 5 & 6)
- 7 Pilar DIM v2.0 menambahkan lapisan **drafting-governance lifecycle**

---

## 📋 Referensi MCP Tools Tersedia

### Pipeline Pilar 1–7

| Tool MCP | Pilar | Fungsi |
|---|---|---|
| `legal_ast_parse` | 1 & 2 | Parse regulasi → AST Bab→Pasal→Ayat→Huruf |
| `legal_transform_clause` | 1 | Split/Merge/Renumber/Amend/Delete pasal |
| `legal_lint_editorial` | 2 | Audit PUEBI, glosarium, cross-ref, style guide |
| `legal_verify_hierarchy` | 3 | Validasi hierarki UU 12/2011 + Klasifikasi Non-Statutory |
| `legal_verify_jurisdiction` | 4 | Analisis portofolio K/L + Generator SKB |
| `legal_mandate_check` | 5 | Validasi SPBE, fiskal APBD, standar fasilitas |
| `legal_disposition_matrix` | 6 | Matriks DIM per pasal + Tabel DIM markdown |
| `legal_governance_loop` | 7 | Sunset trigger + Closed-loop revision (max 2 iterasi) |

### Tools Evaluasi 6D (Eksisting)
| Tool MCP | Fungsi |
|---|---|
| `legal_evaluate_doctrine` | Evaluasi 6 Dimensi BPHN + Radar Chart |
| `legal_comprehensive_audit` | Audit menyeluruh multi-layer |
| `legal_verify_statutory` | RAG verification ke corpus peraturan nasional |
| `legal_analyze_dependencies` | Cross-article dependency graph |
| `legal_patch_clause` | Patch redaksional presisi |

---

## 🔄 Workflow Standar: Analisis Rancangan Regulasi (Draft Analysis)

### Fase 1: Intake & Parse (Wajib)
```
1. Terima teks regulasi dari user
2. [TOOL] legal_ast_parse(regulation_text, instrument_type, level_hierarki)
   → Hasilkan LegalDocument AST + cross-reference DAG
3. [TOOL] legal_verify_hierarchy(regulation_text, instrument_type, level_hierarki)
   → Validasi kesesuaian hierarki UU 12/2011
4. Laporkan: total Bab, Pasal, Ayat, cross-refs, dan hierarchy verdict
```

### Fase 2: Evaluasi Substansi (Opsional per kebutuhan)
```
5. [TOOL] legal_lint_editorial(regulation_text)       ← Pilar 2 PUEBI
6. [TOOL] legal_evaluate_doctrine(text, instrument_type) ← 6D BPHN
7. [TOOL] legal_verify_jurisdiction(text, primary_kl) ← Pilar 4
8. [TOOL] legal_mandate_check(regulation_text)        ← Pilar 5
```

### Fase 3: Disposisi DIM (Untuk pembahasan DPR/DPRD)
```
9.  Susun disposition_list berdasarkan temuan Fase 1 & 2
10. [TOOL] legal_disposition_matrix(regulation_text, disposition_list, output_format="markdown_table")
    → Hasilkan tabel DIM format DPR/DPRD + justifikasi yuridis
```

### Fase 4: Transformasi Norma (Jika ada rekomendasi perubahan)
```
11. [TOOL] legal_transform_clause(regulation_text, operation="UBAH_SEBAGIAN", article_id="PASAL_X")
12. [TOOL] legal_transform_clause(regulation_text, operation="PECAH", article_id="PASAL_Y")
13. [TOOL] legal_lint_editorial(updated_text)  ← Re-audit setelah perubahan
```

### Fase 5: Monitoring & Governance (Untuk regulasi yang sudah berlaku)
```
14. [TOOL] legal_governance_loop(regulation_text, year=XXXX, compliance_issues=[...])
    → Deteksi sunset trigger + generate closed-loop revision recommendations
    ⚠️  Guardrail: Max 2 iterasi otomatis. Iterasi ke-3 → HUMAN REVIEW WAJIB
```

---

## 🔖 Disposisi DIM — Referensi Cepat

| Kode | Label | Kapan Digunakan |
|---|---|---|
| `APPROVED` | ✅ Disetujui | Norma sudah memenuhi syarat substantif & formal |
| `PARKING_LOT` | ⏸️ Ditunda | Perlu kajian lebih lanjut / data belum tersedia |
| `ENCLAVE` | 🔒 Enklave | Terlalu teknis → pisahkan ke Juknis/SOP |
| `ALTERNATIVE_VEHICLE` | 🔀 Kendaraan Alternatif | Lebih tepat diatur di instrumen lain |
| `OUT_OF_SCOPE` | ❌ Di Luar Cakupan | Di luar kewenangan/substansi regulasi ini |
| `FUTURE_AGENDA` | 📅 Agenda Mendatang | Relevan tapi belum siap → masuk Prolegda |

---

## ⚠️ Guardrails Wajib

### 1. Human-in-the-Loop (HITL) pada Transformasi Norma
- **SELALU** tampilkan diff sebelum dan sesudah perubahan ke user
- **JANGAN** langsung commit perubahan tanpa konfirmasi user
- Gunakan `serialize_to_markdown(updated_doc)` untuk menampilkan hasil

### 2. Closed-Loop Iteration Limit
- Maksimal **2 iterasi** revisi otomatis oleh Legal Agent
- Iterasi ke-3: **WAJIB** eskalasi ke tim perancang peraturan manusia
- Gunakan parameter `current_iteration` pada `legal_governance_loop`

### 3. Ultra Vires Check
- Setiap `NORMA_BARU` atau `KEWENANGAN` wajib divalidasi via:
  - `legal_verify_hierarchy()` untuk cek materi muatan
  - `legal_verify_jurisdiction()` untuk cek batas K/L
- Hasil HIGH severity findings wajib dilaporkan ke user sebelum lanjut

### 4. Referensi Lintas Konversi
- Setelah operasi PECAH/GABUNG/RENUMBER: **SELALU** jalankan ulang
  `legal_lint_editorial()` untuk mendeteksi dangling references
- Pastikan `cross_reference_validation.total_dangling == 0`

---

## 📝 Contoh Penggunaan Cepat

### Parse Regulasi Baru
```python
result = legal_ast_parse(
    regulation_text="[teks peraturan]",
    instrument_type="PERBUP",
    level_hierarki=8,
    title="Peraturan Bupati tentang ADD",
    year=2026,
    number="15"
)
# result.total_pasal, result.total_cross_refs
```

### Audit PUEBI + Disposisi DIM
```python
# Step 1: Audit
linting = legal_lint_editorial(regulation_text)

# Step 2: Susun DIM berdasarkan temuan
dim_result = legal_disposition_matrix(
    regulation_text=regulation_text,
    disposition_list=[
        {"article_id": "PASAL_1", "disposition": "APPROVED", "issue_summary": "Definisi lengkap"},
        {"article_id": "PASAL_5", "disposition": "PARKING_LOT", "issue_summary": "Mekanisme penyaluran belum clear"},
    ],
    output_format="markdown_table"
)
# dim_result.dim_table_markdown → tampilkan ke user
```

### Governance Loop (Regulasi Lama)
```python
loop = legal_governance_loop(
    regulation_text="[teks]",
    year=2019,
    compliance_issues=[
        {"article_id": "PASAL_3", "description": "Kewajiban pelaporan tidak dijalankan"}
    ],
    current_iteration=1
)
# loop.pilar_7_sunset_trigger.verdict
# loop.pilar_7_closed_loop.action
```

---

## 🧠 Integrasi LTM

Simpan hasil analisis penting ke LTM setelah selesai:
```python
memory_save(
    content={
        "dense_content": f"Analisis {instrument_type} {number}/{year}: {verdict}",
        "entities": [title, instrument_type, primary_kl],
        "facts": [f"{total_issues} isu ditemukan", f"DIM completion {completion_rate}%"],
        "outcome": "success"
    },
    namespace="shared_legal"
)
```

---

*Skill Version: 2.0.0 | TASK-131 | Subtask 131-L | 2026-09-16*
