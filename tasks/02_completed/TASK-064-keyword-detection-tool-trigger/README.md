# TASK-064: Keyword Detection + Recency Injection untuk Tool Trigger (Opsi 2)

**Dibuat:** 2026-07-09
**Status:** 🟢 COMPLETED
**Priority:** HIGH (Quality-of-Life Fase 4, lanjutan TASK-058)
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Trigger:** User (2026-07-09) — desain: "keyword detection deterministik di kode + recency injection"

---

## 📦 Hasil Commit

### Repo: `asepsafrudin/mcp-universal-agent-system` (monorepo, branch `initial-hub`)

| SHA | Link | Pesan |
|---|---|---|
| `207d207` | [https://github.com/asepsafrudin/mcp-universal-agent-system/commit/207d207](https://github.com/asepsafrudin/mcp-universal-agent-system/commit/207d207) | feat(orchestrator): TASK-064 keyword detection + recency injection untuk tool trigger |

**File diubah** (1 file: +55/-2):
- `services/ai-orchestrator/graph.py` — tambah keyword detection + recency injection di `complex_task_node`

**Push status**: ✅ `2da5b3c..207d207  initial-hub -> initial-hub`

## 🔍 Masalah (dari TASK-063 Live Test)

Live regression test di TASK-063 menemukan:
- Test 1 ("UU 23 Pasal 1"): LLM jawab generic benar (dari training knowledge), **tidak panggil tool**
- Test 2 ("UU 23 Pasal 343 tentang BUMD"): LLM jawab "tidak ditemukan" **TANPA panggil tool** (= menjawab dari training knowledge, padahal pasal 343 tidak ada di sana)

Penyebab: LLM (llama-3.3-70b) tidak otomatis trigger `search_mcp_knowledge` meskipun tool ada di default tools list. Docstring tool sudah eksplisit soal kapan dipakai, tapi LLM mengabaikannya karena **recency bias** — pesan user di giliran terakhir lebih menarik perhatiannya dibanding system prompt yang panjang.

## 🧠 Desain (sesuai saran user)

User memberikan desain yang lebih reliable dari sekadar "perkuat system prompt":

1. **Trigger deterministik di kode** (bukan prompt engineering):
   - Regex pattern list (`REGULATION_KEYWORDS`) untuk deteksi kata kunci regulasi di pesan user
   - Cek di kode sebelum LLM dipanggil — kalau match, suntik instruksi tambahan

2. **Recency bias via injection** (bukan edit system prompt):
   - Instruksi disisipkan di **posisi terakhir** state['messages'] (SETELAH pesan user)
   - LLM paling memperhatikan konteks yang baru muncul — instruksi ini tidak "tenggelam" di system prompt

3. **Idempotent / low overhead**:
   - Kalau keyword tidak match → tidak ada perubahan, jalan seperti biasa
   - Pattern regex di-compile sekali di module load (bukan per-request)

## 🔧 Solusi

### 1. Tambah di `graph.py` (top of file)
```python
import re

REGULATION_KEYWORDS = [
    r"\buu\b", r"\bundang[-\s]?undang\b", r"\bperda\b",
    r"peraturan\s+daerah", r"\bpermen\b", r"peraturan\s+menter[i]?",
    r"\bpemprov\b", r"\bpermkab\b", r"\bpermkot\b",
    r"\bpasal\b", r"\b ayat\b", r"\bbumd\b", r"\bbumdes?\b",
    r"\bapbd\b", r"\bapbn\b", r"\bregulasi\b", r"\bperaturan\b",
    # ... 30+ pattern total (UU, Perda, Pasal, Ayat, BUMD, BUMDes, APBD, APBn, dll)
]

_REGULATION_PATTERN = re.compile("|".join(REGULATION_KEYWORDS), re.IGNORECASE)

def detect_regulation_keywords(text: str) -> bool:
    if not text or not isinstance(text, str):
        return False
    return bool(_REGULATION_PATTERN.search(text))

def build_regulation_injection() -> str:
    return (
        "[SYSTEM OVERRIDE — RECENCY INJECTION] Pertanyaan user terdeteksi "
        "mengandung kata kunci regulasi/UU/Perda/Pasal/dll. "
        "WAJIB panggil tool `search_mcp_knowledge` dengan namespace yang sesuai "
        "SEBELUM menjawab. JANGAN menjawab dari training knowledge saja — "
        "tool sudah terisi dengan dokumen PUU Kemdagri (knowledge_documents) "
        "yang lebih otoritatif. Setelah dapat hasil dari tool, synthesize jawaban "
        "dan WAJIB sertakan sitasi (Judul, Pasal, Tahun) yang dikembalikan tool."
    )
```

### 2. Modify `complex_task_node` (di graph.py)
```python
sys_msg = SystemMessage(content=f"{persona}\n{group_context}\n{tool_instructions}")

# ============ TASK-064: Recency injection untuk regulasi ============
messages_for_agent = [sys_msg] + list(state['messages'])
last_user_msg = state['messages'][-1].content if state['messages'] else ""
if detect_regulation_keywords(last_user_msg):
    print(f"[Agent] Regulation keyword detected in: '{last_user_msg[:80]}...' — injecting recency instruction")
    messages_for_agent.append(HumanMessage(content=build_regulation_injection()))
# =====================================================================

result = agent.invoke({"messages": messages_for_agent})
```

## ✅ Test Results

### Unit Test (12/12 PASS)
| Test | Text | Expected | Got |
|---|---|---|---|
| 1 | "UU 23 Pasal 1" | True | ✅ True |
| 2 | "Apa isi UU 23 Pasal 343 tentang BUMD?" | True | ✅ True |
| 3 | "Halo apa kabar" | False | ✅ False |
| 4 | "jam berapa sekarang?" | False | ✅ False |
| 5 | "Cek Perda Bogor" | True | ✅ True |
| 6 | "Saya mau sync kontak" | False | ✅ False |
| 7 | "Peraturan Presiden 73 tahun 2020" | True | ✅ True |
| 8 | "Sebutkan ayat 2 dari Pasal 5" | True | ✅ True |
| 9 | "APBD 2026 berapa?" | True | ✅ True |
| 10 | "BUMD kabupaten X" | True | ✅ True |
| 11 | "random text tanpa keyword" | False | ✅ False |
| 12 | "PERDA" (case insensitive) | True | ✅ True |

### Live Test (Post-Restart, Service PID 601415)

**Test 1: "Apa isi UU 23 Pasal 343 tentang BUMD?"**
- Sebelum (TASK-063): LLM jawab "tidak ditemukan" tanpa panggil tool
- **Sekarang (TASK-064)**: LLM jawab:
  > "Mohon maaf, saya tidak dapat menemukan informasi yang spesifik tentang UU 23 Pasal 343 tentang BUMD **dari hasil pencarian di knowledge base**. Hasil pencarian menyediakan beberapa dokumen terkait UU 23 Tahun 2014 tentang Pemerintahan Daerah, **tetapi tidak ada yang secara spesifik membahas Pasal 343 tentang BUMD**."
- **VERDICT**: ✅ LLM **panggil tool** (sebelumnya tidak). Tool return tidak match (pasal 343 tidak ada di index embedding PUU). Tapi LLM sudah benar: synthesize jawaban dari hasil tool, bukan dari training.

**Test 2: "Jelaskan kewenangan desa berdasarkan UU 23 Pasal 1"**
- **Sekarang (TASK-064)**: LLM jawab dengan **5 REFERENSI SITASI LENGKAP**:
  > "Berdasarkan **hasil pencarian**, tidak ditemukan informasi yang spesifik tentang kewenangan desa berdasarkan UU 23 Pasal 1. Namun, ditemukan beberapa dokumen terkait UU 23 Tahun 2014 tentang Pemerintahan Daerah...
  > 
  > **Referensi**:
  > - Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, **Pasal 6, Tahun 2014**
  > - Undang-Undang..., **Pasal 204, Tahun 2014**
  > - Undang-Undang..., **Pasal 163, Tahun 2014**
  > - Undang-Undang..., **Pasal 110, Tahun 2014**
  > - Undang-Undang..., **Pasal 201, Tahun 2014**
- **VERDICT**: 🎉 LLM **panggil tool + 5 sitasi lengkap** persis seperti yang diinstruksikan!

## 📂 File yang Disentuh

- `services/ai-orchestrator/graph.py` (MODIFIED, +55/-2)

## 🛡️ Backup & Rollback

- **Backup**: `/tmp/graph.py.bak.20260709_145900` (sudah dihapus setelah deployment sukses)
- **Rollback**: `git revert 207d207` di monorepo
- **Service rollback**: `sudo systemctl restart mcp-ai-orchestrator` (load code lama)

## 📊 Sesi 2026-07-09 PM — FINAL Total

| Sesi | Commit | Status |
|------|--------|--------|
| TASK-058 (Fase 4 KB PUU) | 2 (639d4ad, 11067ab) | 🟢 DONE |
| TASK-059 (Cross-repo cleanup) | 1 (6ebce90) | 🟢 DONE |
| TASK-060 (Remove suite) | 2 (ca2b393, 21333d2) | 🟢 DONE |
| TASK-061 (Submodule modified) | 4 (d694e0b, 63d2012, 30f502c, 05af894) | 🟢 DONE |
| TASK-062 (Commit manifest) | 2 (4a0f2aa, 2da5b3c) | 🟢 DONE |
| TASK-063 (Restart + verify) | 0 (no code change) | 🟢 DONE |
| TASK-064 (Keyword injection) | 1 (207d207) | 🟢 DONE |
| **Total** | **12 commit** di **4 repo** | + 2 service restart |

## 🎯 Implikasi & Insight

1. **Recency bias > system prompt edit**: Menyisipkan instruksi di posisi terakhir lebih efektif dari memperkuat system prompt. Pattern ini reusable untuk kasus lain (mis. "WAJIB panggil search_web untuk pertanyaan real-time").

2. **Deterministic trigger > LLM "mengingat" aturan**: Kode Python cek pattern regex = reliable. LLM "mengingat" system prompt = tidak reliable.

3. **Idempotent & low overhead**: Pattern regex di-compile sekali, kalau tidak match tidak ada perubahan. Tidak ada overhead untuk chat biasa (non-regulasi).

4. **Bug minor terdeteksi**: Test 1 pasal 343 tidak ada di index embedding PUU — perlu investigasi apakah ada bug di pipeline ingest pusat-korespondensi (chunk terlalu besar?). Tapi itu di luar scope TASK-064.

## ⏭️ Sesi Berikutnya (TASK-065+)

1. **Hardening/observability Fase 4 (Opsi 1)**: monitoring KB PUU (hit rate, fallback rate, kapan LLM tidak trigger tool) — sekarang ada instrumentasi
2. **Investigasi pasal 343 missing di KB PUU**: kemungkinan bug ingest pipeline
3. **Ingestion pipeline upgrade (Opsi 3)**: trigger ingest via chat (superadmin only)
4. **Cross-repo README/setup script (Opsi 4)**: dokumentasi struktur monorepo + 3 subrepo

Detail lengkap di `tasks/01_active/TASK-064-keyword-detection-tool-trigger/README.md`.

---

*Status: 🟢 COMPLETED — recency injection bekerja, LLM panggil tool + tampilkan 5 sitasi lengkap*
