# Verifikasi Registry & Discovery pada submodule `core/mcp-unified`

**Tujuan**: Melakukan audit manual pada sistem pendaftaran (registry) dan penemuan (discovery) tools di dalam submodule `core/mcp-unified` tanpa melakukan modifikasi kode langsung (F-08).

## 1. Analisis `core/bootstrap.py`
File bootstrap ini menangani proses inisialisasi yang ekstensif, baik untuk memori, skema database, maupun registrasi tool secara hardcoded dan dinamis.
- **Registrasi Statis**: Terdapat banyak blok `try-except` untuk mendaftarkan tool secara eksplisit (seperti *scheduler, gdrive, google_workspace, whatsapp, sync, knowledge, semantic, blackbox, monitoring, ocr, sql*).
- **Registrasi Dinamis**: Memanggil `discover_remote_tools()` dan `discover_all_standard_locations()` pada akhir inisialisasi untuk mendukung *auto-discovery*.
- **Observasi**: Pendekatan statis yang masif ini membuat bootstrap cukup berat, namun penggunaan `try-except` per komponen menjamin jika satu integrasi gagal, sisanya tetap berjalan (graceful degradation).

## 2. Analisis `execution/registry.py`
- **ToolRegistry**: Menggunakan pendekatan *singleton* (`registry = ToolRegistry()`) dengan dekorator `@registry.register`.
- **Sanitasi Docstring**: Memiliki mekanisme `_sanitize_docstring` yang secara otomatis menghapus baris komentar `[REVIEWER]` sebelum di-expose ke MCP schemas, menjaga agar catatan internal tidak bocor ke klien eksternal.
- **Proteksi Namespace**: Tools yang memodifikasi state/memory (seperti `memory_save`, `create_plan`) diwajibkan memiliki `namespace`. Jika absen, sistem memunculkan *warning* `memory_tool_called_without_namespace` untuk mencegah kontaminasi data antar proyek.
- **Eksekusi Remote**: Wrapper untuk remote tools menggunakan `_is_remote` flag yang akan memanggil `mcp_proxy.call_tool` jika terdeteksi.

## 3. Analisis `execution/discovery.py`
- **Multi-language Auto-discovery**: Sistem ini sangat fleksibel. Tidak hanya meng-import modul `.py` untuk men-trigger dekorator registrasi, tapi juga mendukung script bash (`.sh`) dan JavaScript (`.js` dengan Node) sebagai tool secara otomatis. Parameter untuk `.sh` diteruskan sebagai `--key value`, sedangkan untuk `.js` sebagai string JSON.
- **Path Isolation**: Melakukan pembersihan `sys.path` di awal untuk mencegah *path shadowing* dari *workspace* lama.

## 4. Analisis `mcp_server_sse.py`
- **Robust SSE Transport**: Terdapat override pada `SseServerTransport` untuk memperbaiki kebocoran sesi memori (bug *ClosedResourceError*) ketika klien terputus secara sepihak.
- **Background Bootstrap**: Inisialisasi dijalankan di *background* (`initialize_components_background`) sehingga HTTP endpoint untuk `/health` bisa segera merespons (`starting`, `ready`, atau `degraded`).

## Kesimpulan
Sistem registrasi dan penemuan di `core/mcp-unified` memang memiliki keunggulan (seperti guardrails namespace dan dukungan multi-language), namun **menegaskan kembali temuan kritis F-08**:
- Mekanisme *eager loading* dan *hardcoded registration* di `bootstrap.py` memuat puluhan tools secara statis ke memori tanpa *lazy-loading*.
- `discovery.py` mengonversi semua script yang ditemukan menjadi tool secara otomatis tanpa filter intensi (intent-based filtering).
Ini membuktikan bahwa masalah skalabilitas *context bloat* akibat 88+ tools di-load sekaligus **masih nyata**. 

**Tindak Lanjut**: 
Karena modifikasi pada submodule `core/mcp-unified` berada di luar cakupan TASK-105 (yang hanya bersifat *read-only* untuk submodule ini), masalah ini wajib diselesaikan dalam fase iterasi perbaikan core. 
Oleh karena itu, telah dibuat usulan **TASK-106: Refaktor MCP Unified Registry & Discovery** untuk mengubah mekanisme ini menjadi *lazy-loading* / *progressive discovery* di sisi server core.
