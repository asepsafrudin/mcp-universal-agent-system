# Proposal & PRD (v1.1): Custom Interactive Form untuk LibreChat `v0.8.9`

> **Versi:** 1.1.0 (Penyempurnaan Hasil Verifikasi Source Aktual LibreChat `v0.8.9` & Topologi Satria)  
> **Tanggal:** 21 Desember 2026  
> **Status:** ✅ Selesai Diimplementasikan ([`TASK-361`](../../tasks/02_completed/TASK-361-custom-interactive-form-librechat.md) — Tahap 0–4 selesai & aktif di `satria-librechat-web:v0.8.9-interactive-form`)  
> **Target Platform:** LibreChat `v0.8.9` (`services/librechat` `:3080`) + Suite MCP (`satria-mcp` `:8107`, `mcp-office` `:8017`, `mcp-ula` `:8018`)  
> **Strategi Integrasi:** Host–Slot / Extension First (`client/src` tanpa menyentuh `packages/chat` atau skema DB)  
> **Dokumen Terkait:** [`18-librechat-gemini-ux-audit-dan-rencana-implementasi.md`](./18-librechat-gemini-ux-audit-dan-rencana-implementasi.md) · [`30-arsitektur-satria-canvas-dan-sandbox-workspace.md`](./30-arsitektur-satria-canvas-dan-sandbox-workspace.md) · [`22-platform-ai-satria-librechat-mcp.md`](../02-architecture/22-platform-ai-satria-librechat-mcp.md)

---

## 0. Pertimbangan Kelayakan & Ringkasan Penyempurnaan (v1.0 → v1.1)

### 0.1 Kesimpulan Uji Kelayakan (*Feasibility Verdict*)

Berdasarkan audit empiris terhadap source code produksi `satria-librechat-web:/app` (LibreChat `v0.8.9`), dokumen PRD **Custom Interactive Form** dinyatakan **LAYAK DIIMPLEMENTASIKAN** tanpa mengubah paket internal `@librechat/chat` (`packages/chat`), tanpa menambah endpoint backend Express LibreChat, dan tanpa migrasi skema MongoDB.

Namun, verifikasi source aktual (penyelesaian dini **Tahap 0**) mengungkap **6 kendala arsitektural & operasional** yang harus disempurnakan dari draf PRD v1.0 agar implementasi tidak gagal di produksi:

| # | Asumsi / Celah pada Draf v1.0 | Fakta Source Aktual LibreChat `v0.8.9` | Penyempurnaan pada Proposal v1.1 |
|---|---|---|---|
| **1** | Mendaftarkan form hanya sebagai tool card biasa di `PartRenderers` | `ContentPartsBody` (`packages/chat/src/components/ContentParts.tsx:228-348`) dan `groupSequentialToolCalls` (`core/parts/groups.ts:12-95`) **otomatis melipat (*auto-collapse*)** semua `TOOL_CALL` ke dalam akordeon tertutup (`"Ran N tools"`) segera setelah turn selesai atau bila diselingi `THINK` / tool lain. Form akan tersembunyi dari pengguna. | Gunakan **Top-Level Row Hoisting** pada wrapper `client/src/components/Chat/Messages/Content/ContentParts.tsx` (dan/atau intersepsi `contentSlots.renderApp` untuk `ui://interactive-form/v1`), sehingga form selalu tampil terbuka di luar akordeon, sedangkan `PartRenderers.matchTool` merender chip ringkas anti-duplikasi. |
| **2** | Pencocokan nama tool statis `display_interactive_form` & baca langsung dari `args` | Tool yang berasal dari server MCP diberi nama `<toolName>_mcp_<serverName>` (`Constants.mcp_delimiter = '_mcp_'`, `config.ts:7366`). Selain itu, saat SSE streaming (`on_run_step_delta`), `toolCall.args` masih berupa JSON terpotong sehingga memicu flash error validasi palsu, dan meminta LLM menulis skema form besar di `args` boros token. | Pencocokan wajib via `matchTool` terhadap nama dasar maupun prefix `*_mcp_*`. `FormAdapter` menunda validasi selama `toolCall` masih streaming (menampilkan `<Shimmer>`), serta mendukung pembacaan kontrak dari **`toolCall.output` (prioritas utama untuk MCP Server Python)** dengan fallback ke `toolCall.args`. |
| **3** | Target integrasi di `Parts/toolCallSlots.tsx` & pengiriman via `useSubmitMessage.ts` | `Content/toolCallSlots.tsx` hanya memetakan `TAttachment[]`, bukan tool renderer. Sementara `useSubmitMessage.ts` terikat pada `ChatFormContext` composer utama dan tanpa `overrideFiles: []` akan menyeret/menghapus berkas draf pengguna yang belum dikirim (`useAppBridge.ts:463-474`). | Target registrasi dikoreksi ke `Content/Part.tsx` + `Content/ContentParts.tsx`. Pengiriman jawaban wajib memakai `useOptionalMessagesOperations().ask({ text }, { overrideFiles: [], overrideManualSkills: [], overrideQuotes: [], overrideReasoning: null })` + guard `useIsMessagesViewReadOnly()`. |
| **4** | State `FormProvider` disimpan lokal di komponen | `MessagesView.tsx` memakai virtualisasi `useProgressiveRowMount` & `OffscreenRowsProvider` yang meng-unmount baris pesan saat di-scroll, serta reload browser mereset memori komponen (melanggar `AC-15`). | State dua-lapis tanpa ubah DB: (a) Jotai `atomFamily` ber-key `${conversationId}::${messageId}::${toolCallId}` untuk ketahanan scroll/remount, dan (b) **Message Tree Reconciliation** terhadap `getMessages()` untuk mengunci status `SUBMITTED` secara permanen setelah reload browser. |
| **5** | Pengiriman jawaban berupa raw JSON murni sebagai pesan baru | Pesan yang dikirim lewat `ask()` tampil sebagai gelembung chat pengguna. Raw JSON murni merusak keterbacaan percakapan bagi pengguna kedinasan, dan `form_id` saja ambigu bila form yang sama dipanggil dua kali dalam satu sesi. | Gunakan **Dual-Envelope Submission** (ringkasan bullet `Label: Nilai` ramah manusia + blok fenced ```` ```json ```` berisi kontrak `interactive_form_submission` yang diperkaya `tool_call_id` dan `submitted_at`). |
| **6** | Belum memperhitungkan topologi container `run-librechat.sh` | `services/librechat/run-librechat.sh` menjalankan image prebuilt `ghcr.io/librechat-ai/librechat-dev:latest` (bundle Vite `/app/client/dist` sudah terkompilasi). Tag `:latest` berisiko mematahkan patch frontend saat image ditarik ulang. | Kunci tag image ke `v0.8.9`, sediakan pipeline build overlay `client/dist` (`Dockerfile.satria-ui` terisolasi), serta jaga kompatibilitas 100% `FormContract` dengan **MCP Apps (`ui://`)** sebagai jalur fallback *zero-fork*. |

---

## 1. Ringkasan Produk

### 1.1 Latar Belakang

LibreChat `v0.8.9` menyediakan antarmuka percakapan AI yang mendukung Agents, MCP Tools, `ask_user_question` (maksimum 4 pertanyaan sederhana), dan Artifacts (`:::artifact`). Namun, skenario kedinasan di Satria AI—seperti pengisian parameter Nota Dinas/Surat Dinas (`mcp-office`), registrasi intake surat non-SRIKANDI (`mcp-ula`), maupun penapisan parameter audit kewenangan daerah (`satria-mcp`)—membutuhkan pengumpulan data terstruktur dengan **banyak jenis input ( hingga 8 tipe kontrol), validasi deterministik di sisi klien, dan tata letak form utuh dalam satu kartu percakapan**.

**Custom Interactive Form** dikembangkan sebagai modul ekstensi yang memungkinkan AI Agent atau MCP Server menampilkan form interaktif langsung di dalam aliran percakapan LibreChat, tanpa mengarahkan pengguna ke halaman eksternal.

### 1.2 Tujuan Produk

1. Menyediakan komponen form interaktif Native React yang reusable dan agnostik domain bisnis.
2. Memungkinkan konfigurasi form ditentukan secara dinamis melalui JSON (`Form Contract v1.0`) baik dari output MCP Tool (direkomendasikan) maupun argumen tool Agent.
3. Menampilkan form secara terbuka di dalam percakapan LibreChat tanpa tertutup oleh *auto-collapse* grup tool.
4. Mendukung 8 jenis field input beserta validasi klien yang aman.
5. Mengirim jawaban pengguna kembali ke AI Agent melalui mekanisme turn standar yang terisolasi dari draf composer.
6. Meminimalkan perubahan terhadap kode inti LibreChat (0 baris perubahan pada `packages/chat`, `api/`, maupun skema MongoDB).
7. Menjaga satu kontrak data yang kompatibel penuh antara Native React Renderer (Fase 1) dan MCP Apps `ui://` Adapter.

### 1.3 Prinsip Desain

- **Native React UI & Theme-Aware:** Memakai token warna semantik LibreChat (`--surface-*`, `--text-*`, `--border-*`) dan primitif `@librechat/client`.
- **Dynamic Schema-Driven Rendering:** Seluruh UI dibangkitkan dari skema JSON tervalidasi (Zod), tanpa `eval` atau injeksi HTML.
- **Host–Slot Extension First:** Hanya menyentuh lapisan aplikasi `client/src` pada titik ekstensi resmi.
- **MCP-Output Friendly:** Mendukung pembangkitan skema form secara deterministik oleh server Python MCP agar hemat token LLM dan bebas halusinasi skema.
- **Durable Client State:** Tahan terhadap virtualisasi scroll (`OffscreenRowsProvider`) maupun muat ulang halaman (*browser refresh*).

---

## 2. Ruang Lingkup Produk

### 2.1 In Scope — Fase 1 MVP

- Kontrak konfigurasi JSON `interactive_form` (`v1.0`) dengan validasi Zod ketat.
- Pembacaan kontrak dari `toolCall.output` (jalur MCP Server) dan `toolCall.args` (jalur Agent langsung) dengan proteksi *streaming partial-JSON*.
- Perenderan form *top-level* di dalam percakapan (bebas dari pelipatan otomatis `ActivityPhaseGroup` / `ToolCallGroup`).
- Delapan jenis field input: `text`, `textarea`, `number`, `date`, `radio`, `checkbox`, `select`, `segmented`.
- Validasi dasar per tipe field (`required`, `min`, `max`, `minLength`, `maxLength`, `pattern`, `allowed options`).
- Pengelolaan state berbasis Jotai `atomFamily` + rekonsiliasi pohon pesan untuk status `SUBMITTED`.
- Aksi `Submit` dan `Cancel` beserta perlindungan *double-submit* dan mode *read-only* (`/share`, `/search`).
- Pengiriman jawaban format *Dual-Envelope* (ringkasan manusia + blok JSON `interactive_form_submission`) melalui `MessagesOperations.ask`.
- Strategi build overlay `client/dist` terpin pada LibreChat `v0.8.9` serta rangkaian unit, component, integration, dan regression test.

### 2.2 Out of Scope — Fase 1

- Multi-step wizard form (untuk 1–4 pertanyaan bertahap sederhana tetap dapat menggunakan tool bawaan `ask_user_question`).
- Conditional visibility / *field dependencies* antar-input.
- Form builder visual (*drag-and-drop*).
- Penyimpanan draf belum terkirim lintas perangkat di database server.
- Input upload berkas atau tanda tangan elektronik di dalam form.
- Koneksi mutasi langsung dari form ke database bisnis tanpa melewati Agent / MCP.
- Modifikasi pada `packages/chat`, backend Express LibreChat, atau skema MongoDB.

---

## 3. Pengguna dan Skenario Penggunaan

### 3.1 Aktor

| Aktor | Tanggung Jawab |
|---|---|
| **AI Agent** | Mendeteksi kebutuhan pengumpulan parameter terstruktur dan memanggil tool pemicu form (atau menerima hasil tool MCP pembangkit form). |
| **MCP Server (`satria-mcp`, `mcp-office`, `mcp-ula`)** | *(Direkomendasikan)* Menghasilkan payload JSON `Form Contract` deterministik pada output tool (mis. template field Nota Dinas atau registrasi surat). |
| **Form Adapter & Renderer (`client/src`)** | Memvalidasi kontrak JSON, mengangkat (*hoist*) form keluar dari lipatan grup tool, dan merender 8 jenis input. |
| **Pengguna** | Mengisi input, meninjau validasi, dan menekan `Submit` atau `Cancel`. |
| **LibreChat Host** | Menyediakan `MessagesOperations.ask`, pohon riwayat `getMessages()`, status `readOnly`, dan tema aktif. |

### 3.2 User Stories

- **US-01 — Menampilkan Form Langsung:** Sebagai pengguna Satria AI, saya ingin form muncul langsung terbuka di bawah pesan Agent tanpa harus mencari dan membuka akordeon log eksekusi tool.
- **US-02 — Input Dinamis Sesuai Konteks:** Sebagai pengguna, saya ingin jenis kontrol input (pilihan klasifikasi surat, tanggal kegiatan, jumlah peserta, uraian) sesuai dengan tipe data yang diminta.
- **US-03 — Validasi Seketika:** Sebagai pengguna, saya ingin pesan kesalahan tampil jelas di bawah field yang belum valid sebelum jawaban dikirim.
- **US-04 — Submit Bersih & Terbaca:** Sebagai pengguna, saya ingin mengirimkan seluruh jawaban lewat satu tombol `Submit` tanpa merusak draf lampiran di kotak ketik bawah, serta melihat ringkasan jawaban yang rapi di riwayat chat.
- **US-05 — Agent Memproses Jawaban Terstruktur:** Sebagai Agent/MCP, saya ingin menerima blok JSON `interactive_form_submission` yang pasti valid untuk langsung mengeksekusi langkah berikutnya (mis. `generate_nota_dinas`).
- **US-06 — Satu Kontrak Lintas Domain:** Sebagai pengembang MCP, saya ingin memakai satu spesifikasi JSON `interactive_form` untuk `mcp-office`, `mcp-ula`, dan `satria-mcp`.

---

## 4. Arsitektur Sistem & Integrasi LibreChat `v0.8.9`

### 4.1 Diagram Alur Arsitektur Terverifikasi

```mermaid
flowchart TD
    Agent["AI Agent / Persona Satria"] -->|"Memanggil display_interactive_form<br/>atau tool *_mcp_<server>"| MCP["MCP Server / Tool Output<br/>Form Contract JSON v1.0"]
    MCP --> Stream["SSE StepEvents -> StoredContentPart<br/>(ContentTypes.TOOL_CALL)"]
    Stream --> Wrapper["Host ContentParts Wrapper<br/>(client/src/components/Chat/Messages/Content/ContentParts.tsx)"]

    Wrapper -->|"1. ChatContentParts (@librechat/chat)"| Fold["ActivityPhaseGroup / ToolCallGroup"]
    Fold --> Chip["Part.tsx -> matchTool()<br/>InteractiveFormChip (1 baris ringkas)"]

    Wrapper -->|"2. Top-Level Hoisted Form Row<br/>(Tidak ikut terlipat)"| Adapter["FormAdapter<br/>(Streaming Guard + Zod Schema Parser)"]
    Adapter -->|"Masih streaming"| Shimmer["Skeleton / Shimmer State"]
    Adapter -->|"Schema tidak valid"| SafeErr["Alert Error Konfigurasi Aman"]
    Adapter -->|"Schema valid"| Provider["FormProvider<br/>(Jotai atomFamily + getMessages() Reconciler)"]

    Provider --> Fields["FormRenderer & 8 Field Components"]
    Fields -->|"Submit Valid"| Submit["FormSubmission -> Dual-Envelope Markdown + JSON"]
    Submit -->|"useOptionalMessagesOperations().ask()<br/>(overrideFiles: [] isolated)"| NextTurn["POST /api/agents/chat -> AI Agent Memproses Jawaban"]
```

### 4.2 Strategi Integrasi Host–Slot (Tanpa Mengubah `packages/chat`)

Berdasarkan verifikasi source `/app/client/src/components/Chat/Messages/Content/`:

1. **Pencegahan Auto-Collapse via Top-Level Hoisting (`Content/ContentParts.tsx` & `Content/register.tsx`):**
   - Komponen aplikasi `ContentParts` di `client/src/components/Chat/Messages/Content/ContentParts.tsx` membungkus `ChatContentParts` dari `@librechat/chat`.
   - Seperti pola `renderApp` pada `packages/chat/src/components/ContentParts.tsx:1480-1523`, wrapper di `client/src` mengekstrak setiap `TOOL_CALL` yang memenuhi predikat `isInteractiveFormTool(toolCall)` dan merender `<InteractiveFormHost>` sebagai baris *top-level* tepat di bawah segmen pesan terkait (di luar `ActivityPhaseGroup` dan `ToolCallGroup`).
   - Sebagai jembatan masa depan ke **MCP Apps Adapter**, `contentSlots.renderApp` (`Content/ContentParts.tsx:21`) juga memeriksa URI `ui://interactive-form/*`: jika cocok, ia merender `<FormRenderer>` secara Native React (tanpa iframe), sedangkan URI `ui://` lain tetap diteruskan ke `<MCPAppViews>`.
2. **Pencegahan Duplikasi di Dalam Detail Tool (`Content/Part.tsx`):**
   - Pada `client/src/components/Chat/Messages/Content/Part.tsx` (`L20`), objek `partRenderers()` diperluas melalui `matchTool`: ketika pengguna membuka rincian lipatan tool (`ToolCallGroup`), pemanggilan `display_interactive_form*` merender `<InteractiveFormToolChip>` (baris status ringan berisi ikon + judul form + status *Menunggu pengisian / Terkirim / Dibatalkan*), bukan merender form kedua kalinya dan bukan membuang raw JSON panjang.
3. **Resolusi Nama Tool Lintas Agent & MCP (`isInteractiveFormTool`):**
   - Mengenali:
     - Nama langsung: `display_interactive_form`
     - Nama ter-namespace MCP (`Constants.mcp_delimiter = '_mcp_'`): `display_interactive_form_mcp_<serverName>` (mis. `display_interactive_form_mcp_satria-pro`, `display_interactive_form_mcp_mcp-office`, `display_interactive_form_mcp_mcp-ula`).
4. **Resolusi Sumber Payload & Proteksi Streaming (`FormAdapter`):**
   - Selama `isSubmitting === true` dan tool belum selesai (`!toolCall.output && toolCall.progress !== 1 && toolCall.runStepStatus == null`), `FormAdapter` **tidak menjalankan validasi error**, melainkan menampilkan skeleton pemuatan (`"Menyiapkan formulir..."`).
   - Setelah tool selesai:
     1. Jika `toolCall.output` berisi JSON objek (atau blok JSON) bertipe `"interactive_form"`, gunakan `toolCall.output` sebagai sumber otoritatif (memungkinkan MCP Server Python menghasilkan skema 30 field dengan konsumsi token input LLM minimal).
     2. Jika tidak, baca dari `toolCall.args` (mendukung properti langsung `{ type: "interactive_form", ... }` maupun wrapper argumen `{ form: { type: "interactive_form", ... } }`).

---

## 5. Form Contract Specification (`v1.0`)

### 5.1 Root Schema

| Properti | Tipe | Wajib | Batas & Keterangan |
|---|---|---|---|
| `type` | `string` | Ya | Literal `"interactive_form"` |
| `version` | `string` | Ya | Versi kontrak, MVP: `"1.0"` |
| `form_id` | `string` | Ya | Pola `^[a-zA-Z][a-zA-Z0-9_-]{0,63}$` |
| `title` | `string` | Ya | `1..200` karakter (teks polos, tanpa HTML) |
| `description` | `string` | Tidak | Maks `2.000` karakter (teks polos) |
| `fields` | `FieldSchema[]` | Ya | `1..30` item; seluruh `field.id` wajib unik dalam satu form |
| `submit_label` | `string` | Tidak | Maks `60` karakter (default: `"Kirim"` / `"Submit"`) |
| `cancel_label` | `string` | Tidak | Maks `60` karakter (default: `"Batal"` / `"Cancel"`) |
| `metadata` | `Record<string, string \| number \| boolean>` | Tidak | Metadata pasif maks 16 pasangan kunci-nilai skalar (diteruskan kembali saat submit untuk korelasi MCP, mis. `domain: "nota_dinas"`) |

### 5.2 Field Schema

| Properti | Tipe | Wajib | Batas & Keterangan |
|---|---|---|---|
| `id` | `string` | Ya | Pola `^[a-zA-Z][a-zA-Z0-9_-]{0,63}$`, unik per form |
| `type` | `FieldType` | Ya | Salah satu dari 8 tipe MVP (lihat 5.3) |
| `label` | `string` | Ya | `1..200` karakter |
| `description` | `string` | Tidak | Petunjuk tambahan, maks `1.000` karakter |
| `placeholder` | `string` | Tidak | Maks `200` karakter |
| `required` | `boolean` | Tidak | Default `false` |
| `default_value` | Sesuai `type` | Tidak | Divalidasi terhadap tipe field & daftar `options` saat parse |
| `options` | `FieldOption[]` | Kondisional | **Wajib** (`1..100` item) untuk `radio`, `checkbox`, `select`, `segmented`; ditolak pada tipe lain |
| `validation` | `FieldValidation` | Tidak | Aturan validasi sesuai tipe field (lihat 5.5) |

### 5.3 Jenis Field MVP

| `type` | Komponen React | Tipe Nilai Jawaban (`answers[id]`) | Nilai Kosong (Saat Tidak Diisi & `required: false`) |
|---|---|---|---|
| `text` | `TextField` | `string` | `""` atau dihilangkan sesuai normalisasi konsisten (`""`) |
| `textarea` | `TextareaField` | `string` | `""` |
| `number` | `NumberField` | `number` (`Number.isFinite`) | `null` |
| `date` | `DateField` | `string` (format ISO `YYYY-MM-DD`) | `""` |
| `radio` | `RadioField` | `string` | `""` |
| `checkbox` | `CheckboxField` | `string[]` | `[]` |
| `select` | `SelectField` | `string` | `""` |
| `segmented` | `SegmentedField` | `string` (`2..6` opsi direkomendasikan) | `""` |

### 5.4 Aturan Options

```json
{
  "label": "Rapat Koordinasi Lintas K/L",
  "value": "rapat_koordinasi"
}
```

- `label` (`1..200` karakter) ditampilkan kepada pengguna; `value` (`1..200` karakter) dikirim di dalam `answers`.
- Seluruh `value` dalam satu field **wajib unik** (duplikasi ditolak pada validasi skema `AC-02`).

### 5.5 Matriks Validasi per Tipe Field

| Aturan `validation` | Tipe Field yang Berlaku | Perilaku |
|---|---|---|
| `required` (properti field) | Semua tipe | String tidak boleh kosong setelah `.trim()`, `number` bukan `null`/`NaN`, `checkbox` minimal 1 elemen, pilihan tunggal wajib salah satu `options.value`. |
| `minLength`, `maxLength` | `text`, `textarea` | Memeriksa panjang string (`0 <= minLength <= maxLength <= 10000`). |
| `pattern` | `text`, `textarea` | String RegExp yang dikompilasi dengan *safe regex check* (menolak pola invalid atau *catastrophic backtracking* panjang > 256 karakter). Opsional disertai `pattern_message`. |
| `min`, `max` | `number` (angka), `date` (string ISO `YYYY-MM-DD`), `checkbox` (jumlah pilihan dipilih) | Memastikan nilai numerik, tanggal kalender, atau kardinalitas array berada pada rentang `[min, max]`. |
| `allowed options` (implisit) | `radio`, `checkbox`, `select`, `segmented` | Nilai jawaban wajib merupakan anggota himpunan `options.map(o => o.value)`. |

---

## 6. Form State Management & Ketahanan Lifecycle

### 6.1 State Lifecycle

```
STREAMING_TOOL ---> INITIALIZED / EDITING ---> VALIDATING
                          ^      |                 |
                          |      +-- (Cancel) --> CANCELLED
                          |                        |
                          +------- Invalid --------+
                          |                        v
                          +------- Failed ---- SUBMITTING ---> SUBMITTED (Locked)
```

### 6.2 Arsitektur Penyimpanan State Dua-Lapis (Tanpa Ubah Database)

1. **Lapisan 1 — Session Atom Store (Tahan Virtualisasi Scroll & Re-render):**
   - Menggunakan `atomFamily` Jotai (sudah menjadi dependensi inti `client/src` di LibreChat `v0.8.9`) dengan kunci komposit:
     `formInstanceKey = "${conversationId ?? 'new'}::${messageId}::${toolCallId ?? form_id}"`.
   - Menyimpan `{ values, touched, errors, status, submittedAt }`, sehingga ketika `MessagesView` meng-unmount baris offscreen saat pengguna menggulir percakapan panjang, isian form tidak hilang.
2. **Lapisan 2 — Message Tree Reconciliation (Tahan Refresh Halaman / Lintas Perangkat):**
   - Saat komponen di-mount, selector rekonsiliasi memindai daftar pesan aktif dari `useOptionalMessagesOperations().getMessages()` untuk mencari pesan pengguna (`isCreatedByUser === true`) yang muncul **setelah** pesan asisten pemilik form dan memuat blok JSON `interactive_form_submission` dengan pasangan `(form_id, tool_call_id)` (atau `(form_id, source_message_id)`) yang cocok.
   - Bila ditemukan, state otomatis dihidrasi ke status `SUBMITTED` beserta nilai `answers` historisnya dalam mode *read-only* terkunci—memenuhi **AC-15** secara permanen tanpa mengubah koleksi MongoDB LibreChat.
3. **Mode Read-Only & Percakapan Aktif:**
   - Bila `useIsMessagesViewReadOnly() === true` (halaman tautan bagikan `/share` atau pratinjau `/search`), seluruh kontrol form dinonaktifkan (`<fieldset disabled>`) dengan keterangan bahwa form tidak dapat dikirim dari tampilan baca-saja.
   - Selama percakapan sedang menjalankan generasi aktif (`useMessagesIsSubmitting() === true`), tombol `Submit` ditahan sementara dengan tooltip *"Tunggu balasan selesai sebelum mengirim formulir"* agar tidak ditolak oleh guard `askInFlightRef`.

---

## 7. Form Submission Contract (`v1.1` Dual-Envelope)

### 7.1 Struktur JSON Kanonik

```json
{
  "type": "interactive_form_submission",
  "version": "1.0",
  "form_id": "registrasi_kegiatan",
  "tool_call_id": "call_9f8a7b6c",
  "source_message_id": "6740a1b2-c3d4-4e5f-8a9b-0c1d2e3f4a5b",
  "submitted_at": "2026-12-21T11:15:00.000Z",
  "answers": {
    "nama": "Asep",
    "jenis_kegiatan": "rapat_koordinasi",
    "jumlah_peserta": 25
  },
  "metadata": {
    "domain": "nota_dinas"
  }
}
```

### 7.2 Amplop Pesan (*Dual-Envelope: Human Summary + Machine JSON*)

Karena jawaban dikirim sebagai turn pesan baru pengguna, `FormSubmission.ts` memformat teks pesan menjadi ringkasan singkat yang rapi di gelembung chat diikuti blok JSON terstruktur untuk Agent:

````markdown
**Pengiriman Formulir: Registrasi Kegiatan**
- **Nama:** Asep
- **Jenis Kegiatan:** Rapat Koordinasi Lintas K/L
- **Jumlah Peserta:** 25

```json
{
  "type": "interactive_form_submission",
  "version": "1.0",
  "form_id": "registrasi_kegiatan",
  "tool_call_id": "call_9f8a7b6c",
  "source_message_id": "6740a1b2-c3d4-4e5f-8a9b-0c1d2e3f4a5b",
  "submitted_at": "2026-12-21T11:15:00.000Z",
  "answers": {
    "nama": "Asep",
    "jenis_kegiatan": "rapat_koordinasi",
    "jumlah_peserta": 25
  }
}
```
````

### 7.3 Kontrak Pemanggilan `ask()` yang Terverifikasi

```ts
const { ask } = useOptionalMessagesOperations();

const accepted = ask?.(
  { text: serializedDualEnvelope },
  {
    // Isolasi wajib (pola useAppBridge.ts:466-474): jangan menguras file, skill,
    // kutipan, atau override reasoning yang sedang disiapkan user di composer bawah.
    overrideFiles: [],
    overrideManualSkills: [],
    overrideQuotes: [],
    overrideReasoning: null,
  },
);

if (!accepted) {
  // Transisi SUBMITTING -> EDITING dengan banner kegagalan pengiriman
}
```

- **Tanpa HITL Resume (`/api/agents/chat/resume`):** Form ini bekerja pada turn yang sudah selesai (stateless antar-turn), sehingga tidak menahan koneksi worker/lease selama pengguna berpikir atau mengisi 20 field.
- **Tanpa Mid-Run Steer (`/api/agents/chat/steer`):** Pengiriman form hanya diizinkan saat generasi sebelumnya selesai sehingga selalu menjadi turn percakapan normal yang bersih.

---

## 8. UI/UX & Aksesibilitas

### 8.1 Struktur Visual Kartu Form

1. **Header Kartu:** Ikon formulir, `title`, badge status (`Menunggu Pengisian` / `Terkirim` / `Dibatalkan`), dan `description` opsional.
2. **Body Field:** Tata letak vertikal responsif (`max-w-2xl`), label eksplisit dengan tanda bintang merah `aria-hidden` + atribut `aria-required="true"` untuk field wajib, `description` bantu, serta pesan error per field (`role="alert"` terhubung via `aria-describedby`).
3. **Footer Aksi:** Tombol `Cancel` (`variant="outline"`) dan `Submit` (`variant="submit"` / primary dengan indikator spinner saat `SUBMITTING`).
4. **Tampilan Pasca-Submit / Cancel:** Setelah `SUBMITTED`, input dikunci atau diringkas rapi menjadi kartu rekaman jawaban dengan indikator centang hijau agar percakapan panjang tetap ringkas.

### 8.2 Tema & Responsivitas

- Menggunakan kelas utilitas Tailwind + variabel tema LibreChat (`bg-surface-secondary`, `border-border-light`, `text-text-primary`, `text-text-secondary`, `rounded-2xl`) sehingga otomatis mengikuti mode Terang/Gelap serta kustomisasi tema Satria AI.
- `SegmentedField` otomatis membungkus (*flex-wrap*) atau berubah menjadi tumpukan nyaman pada layar mobile sempit (`< 640px`).

---

## 9. Persyaratan Keamanan (Security Hardening)

1. **Zero Code Execution & XSS Prevention:** Seluruh string (`title`, `description`, `label`, `placeholder`, `options[].label`) dirender murni sebagai React text node (otomatis di-escape); dilarang menggunakan `dangerouslySetInnerHTML`, `eval`, atau `new Function`.
2. **Prototype Pollution Guard:** Lookup nilai field dan rekonsiliasi `answers` wajib menggunakan `Object.create(null)` atau `Object.prototype.hasOwnProperty.call(...)` serta menolak `id` bernilai `__proto__`, `constructor`, atau `prototype` (selaras dengan pola `ownEntry` di `Part.tsx:23-27`).
3. **Batas Kuota Payload Ketat (DoS & Memory Guard):**
   - Ukuran mentah JSON kontrak form maksimum **64 KB** (`65.536` karakter).
   - Maksimum **30 field** per form dan **100 opsi** per field pilihan.
   - Maksimum **10.000 karakter** per input `textarea` dan total payload submission maksimum **32 KB**.
   - Panjang pola RegExp pada `validation.pattern` maksimum **256 karakter** dengan penolakan konstruktor `RegExp` yang melempar `SyntaxError`.
4. **Respect Host Permissions:** Mematuhi `useIsMessagesViewReadOnly()` serta seluruh middleware PII filter, moderasi teks, dan RBAC Agent pada `POST /api/agents/chat`.

---

## 10. Struktur Modul (`client/src/components/InteractiveForm/`)

```text
client/src/components/InteractiveForm/
├── index.ts                  # Public exports (InteractiveFormHost, InteractiveFormToolChip, isInteractiveFormTool)
├── types.ts                  # Definisi TypeScript FormContract, FieldSchema, SubmissionPayload, State
├── schema.ts                 # Parser Zod ketat + batas ukuran + anti-prototype-pollution + safe regex check
├── adapter.ts                # Ekstraksi kontrak dari toolCall.output / toolCall.args + deteksi streaming
├── store.ts                  # Jotai atomFamily per instance + reconciler pohon pesan getMessages()
├── FormProvider.tsx          # Context state, perubahan nilai, touch tracking, submit & cancel handlers
├── FormValidator.ts          # Validator deterministik per tipe field
├── FormSubmission.ts         # Serializer Dual-Envelope + pemanggil ask() terisolasi
├── FormRenderer.tsx          # Kartu UI utama, error boundary/fallback konfigurasi, & tampilan read-only/submitted
├── InteractiveFormChip.tsx   # Chip ringkas 1 baris untuk tampilan di dalam akordeon ToolCallGroup
└── fields/
    ├── TextField.tsx
    ├── TextareaField.tsx
    ├── NumberField.tsx
    ├── DateField.tsx
    ├── RadioField.tsx
    ├── CheckboxField.tsx
    ├── SelectField.tsx
    └── SegmentedField.tsx
```

---

## 11. Daftar File Integrasi Aktual di LibreChat `v0.8.9`

Seluruh perubahan dibatasi hanya pada **`client/src`** (0 file diubah di `packages/chat`, `packages/api`, maupun `api/server`):

| File di `/app` (`LibreChat v0.8.9`) | Tindakan Pasti | Alasan Teknis Terverifikasi |
|---|---|---|
| `client/src/components/InteractiveForm/*` | **Buat modul baru** | Implementasi mandiri kontrak, state, validator, submission, dan 8 komponen field. |
| `client/src/components/Chat/Messages/Content/ContentParts.tsx` | **Ubah tipis (~25 baris)** | Mengangkat (*hoist*) `InteractiveFormHost` ke baris *top-level* pesan agar tidak tersembunyi di dalam auto-collapse `ActivityPhaseGroup` / `ToolCallGroup`, sekaligus mendukung URI `ui://interactive-form/*` pada `contentSlots.renderApp`. |
| `client/src/components/Chat/Messages/Content/register.tsx` | **Periksa / sesuaikan (~3 baris)** | Memastikan `setAppContentParts` memakai wrapper `ContentParts` yang sudah menyertakan hoisting `InteractiveFormHost` untuk permukaan layar utama, subagent panel, dan share view. |
| `client/src/components/Chat/Messages/Content/Part.tsx` | **Ubah tipis (~15 baris)** | Menambahkan `matchTool` pada `renderers` untuk memetakan `display_interactive_form` dan `display_interactive_form_mcp_*` ke `<InteractiveFormToolChip>` di dalam daftar rincian tool. |

> **Catatan File yang TIDAK Diubah (Koreksi atas Draf v1.0):**
> - `client/src/components/Chat/Messages/Content/toolCallSlots.tsx` → Tidak diubah (hanya merender `TAttachment[]` file & MCP App views).
> - `client/src/hooks/Messages/useSubmitMessage.ts` → Tidak diubah (pengiriman menggunakan `useOptionalMessagesOperations().ask` dari `~/Providers/MessagesViewContext`).
> - `client/src/hooks/MCP/useAppBridge.ts` & `packages/chat/*` → Tidak diubah sama sekali.

---

## 12. Strategi Build & Deployment pada Ekosistem `/home/aseps/MCP`

Karena `services/librechat/run-librechat.sh` saat ini menjalankan container dari image prebuilt `ghcr.io/librechat-ai/librechat-dev:latest`, implementasi di `client/src` wajib mengikuti tata kelola deployment berikut agar aman dan mudah dipelihara:

1. **Pinning Versi Image Induk (`v0.8.9`):**
   - Ubah referensi image dari `:latest` ke tag/digest eksplisit `v0.8.9` agar pembaruan container tidak diam-diam mengganti kontrak internal `@librechat/chat`.
2. **Overlay Build Terisolasi (`services/librechat/custom-frontend/`):**
   - Simpan kode sumber `InteractiveForm/` beserta patch tipis 3 file integrasi (`ContentParts.tsx`, `register.tsx`, `Part.tsx`) di dalam repositori `/home/aseps/MCP/services/librechat/` (terlacak Git).
   - Bangun image turunan ringan melalui multi-stage `Dockerfile.satria-librechat`:
     - *Stage 1 (builder):* Berbasis image `librechat` `v0.8.9`, menyalin modul `InteractiveForm` + 3 file slot ke `/app/client/src`, menjalankan typecheck + test + `npm run frontend` untuk menghasilkan `/app/client/dist`.
     - *Stage 2 (runtime):* Menyalin `/app/client/dist` hasil build ke image runtime `v0.8.9` bersih tanpa meninggalkan artefak build sementara.
3. **Integrasi Sisi MCP Server (`satria-mcp`, `mcp-office`, `mcp-ula`):**
   - Sediakan helper Python bersama `shared/interactive_form.py` (Pydantic model `InteractiveFormContract`) agar setiap server MCP dapat mengembalikan konfigurasi form yang dijamin patuh kontrak `v1.0`.

---

## 13. Acceptance Criteria (AC-01 s.d. AC-20)

| ID | Kriteria | Hasil yang Diharapkan |
|---|---|---|
| **AC-01** | Form valid diterima (via `output` MCP maupun `args` Agent) | Form tampil terbuka di percakapan (tidak tersembunyi dalam akordeon tertutup). |
| **AC-02** | Form tidak valid / melebihi batas kuota | Renderer menolak render input dan menampilkan kartu error konfigurasi yang aman tanpa crash pesan. |
| **AC-03** | Streaming partial JSON | Selama tool masih streaming, tampil skeleton pemuatan (bukan flash error `AC-02`). |
| **AC-04** | Text & Textarea input | Menerima string, menghormati `minLength`, `maxLength`, dan `pattern`. |
| **AC-05** | Number input | Hanya menerima angka finite valid serta memeriksa batas `min`/`max`. |
| **AC-06** | Date input | Menghasilkan string tanggal ISO `YYYY-MM-DD` dan memeriksa rentang `min`/`max`. |
| **AC-07** | Radio, Select, & Segmented | Hanya memilih satu nilai dari `options` yang diizinkan. |
| **AC-08** | Checkbox | Memilih beberapa nilai `string[]` dari `options` serta memeriksa jumlah `min`/`max` pilihan. |
| **AC-09** | Required validation | Mencegah submit dan menampilkan pesan error aksesibel (`role="alert"`) pada field wajib yang kosong. |
| **AC-10** | Submit terisolasi | Payload Dual-Envelope terkirim ke Agent via `ask()` **tanpa** membawa atau menghapus file/quote draf di composer utama. |
| **AC-11** | Double-submit & active-run guard | Klik ganda atau klik saat Agent sedang streaming tidak menghasilkan pengiriman ganda. |
| **AC-12** | Cancel behavior | Menekan `Cancel` mengunci form ke status `CANCELLED` tanpa mengirim pesan ke Agent. |
| **AC-13** | Ketahanan virtualisasi scroll | Menggulir percakapan panjang hingga baris form ter-unmount lalu kembali tidak menghapus isian yang sedang diketik. |
| **AC-14** | Ketahanan reload halaman (`Submitted state`) | Setelah halaman di-refresh, form yang jawabannya sudah ada di pohon pesan otomatis terkunci pada status `SUBMITTED`. |
| **AC-15** | Read-only view (`/share` & `/search`) | Form tampil dalam kondisi nonaktif (`disabled`) dan tidak dapat disubmit. |
| **AC-16** | MCP namespace compatibility | Mengenali baik `display_interactive_form` maupun `display_interactive_form_mcp_<serverName>`. |
| **AC-17** | Responsif & Tema | Selaras penuh pada mode Terang/Gelap serta layar desktop maupun mobile. |

---

## 14. Strategi Pengujian

1. **Unit Tests (Jest):**
   - Validasi Zod pada `schema.ts` (kontrak valid, field duplikat, `id` berbahaya `__proto__`/`constructor`, regex invalid, payload > 64 KB).
   - `FormValidator.ts` untuk ke-8 tipe field dan seluruh kombinasi aturan validasi.
   - `adapter.ts` (prioritas `toolCall.output` atas `toolCall.args`, deteksi tool `_mcp_`, dan status streaming).
   - `FormSubmission.ts` (serialisasi Dual-Envelope & rekonsiliasi pesan user pada pohon `getMessages()`).
2. **Component Tests (`@testing-library/react`):**
   - Render & interaksi keyboard/mouse pada ke-8 komponen field, fokus error, status loading `SUBMITTING`, `CANCELLED`, `SUBMITTED`, dan `readOnly`.
3. **Integration & Regression Tests:**
   - Memastikan form tetap tampil di luar lipatan ketika diselingi `ContentTypes.THINK` dan pemanggilan tool lain dalam satu turn.
   - Memastikan `ask()` dipanggil dengan `overrideFiles: []` dan tidak merusak tool card standar, `ask_user_question`, MCP Apps (`MCPAppViews`), maupun `:::artifact`.

---

## 15. Tahapan Implementasi Terencana

> **Catatan Tata Kelola (`AGENTS.md`):** Tahap 0 telah dituntaskan melalui audit source code ini. Eksekusi Tahap 1–4 baru dimulai setelah pengguna memberikan persetujuan (*go-ahead*) eksplisit.

- **Tahap 0 — Source Verification & Technical Integration Spec *(SELESAI)*:**
  - Verifikasi signature `PartRenderers`, mekanisme auto-collapse `ContentParts.tsx`, suffix `_mcp_`, konteks `useOptionalMessagesOperations`, dan topologi Docker `v0.8.9`.
- **Tahap 1 — Core Form Module (`InteractiveForm/`):**
  - Implementasi `types.ts`, `schema.ts`, `FormValidator.ts`, `store.ts`, `FormProvider.tsx`, `FormSubmission.ts`, `FormRenderer.tsx`, dan 8 komponen `fields/*` beserta unit/component tests.
- **Tahap 2 — Host–Slot Integration & Custom Dist Build (`services/librechat`):**
  - Integrasi tipis pada `Content/ContentParts.tsx`, `Content/register.tsx`, dan `Content/Part.tsx`, pembuatan `Dockerfile.satria-librechat` terpin `v0.8.9`, serta verifikasi build TypeScript & Vite.
- **Tahap 3 — Helper Pydantic MCP & Integrasi Pilot Domain:**
  - Pembuatan helper `FormContract` di ekosistem Python MCP dan uji coba pilot pada 1 alur nyata (mis. formulir parameter Nota Dinas di `mcp-office` atau registrasi surat di `mcp-ula`).
- **Tahap 4 — End-to-End QA, Regression Gate, & Dokumentasi Developer:**
  - Pengujian regresi UI penuh di `:3080`, `make gate` pada workspace MCP, dan panduan penggunaan bagi pembuat Agent/Tool.

---

## 16. Roadmap Lanjutan

| Fase | Fokus Pengembangan |
|---|---|
| **Fase 1 — MVP** | Native React Renderer (8 jenis field), Top-Level Hoisting, Jotai + Tree Reconciliation, & Helper MCP Python |
| **Fase 2** | Conditional fields (`visible_when`), field groups, dan multi-step wizard |
| **Fase 3** | *Zero-Fork* MCP Apps (`ui://`) Standalone Bundle menggunakan `FormContract` yang sama untuk deployment LibreChat standar |
| **Fase 4** | Pre-fill otomatis dari memori organisasi / profil RBAC pengguna (`X-User-Email`) & template form kedinasan siap pakai |
