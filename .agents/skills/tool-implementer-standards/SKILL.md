---
name: tool-implementer-standards
description: Standar rekayasa perangkat lunak dan kode bagi pengembang atau agen yang MENULIS/MENGUBAH tools di MCP Unified Hub. Meliputi asinkron murni non-blocking (httpx), pencegahan File Descriptor (FD) leak, ProcessGuard subprocess, preservasi CommonMark/newline, dan validasi skema input/output.
---

# MCP Tool Implementer Standards

Pedoman teknis bagi AI Agent atau programmer saat merancang, menulis, atau memodifikasi tool di dalam `core/mcp-unified/` atau modular servers.

## 1. Asinkron Murni Non-Blocking (Strictly Non-Blocking Async)
- Semua fungsi tool yang didaftarkan ke MCP registry (`@registry.register` atau `@register_tool`) **WAJIB** beroperasi secara asinkron murni (`async def`).
- Gunakan `httpx.AsyncClient` dengan batas timeout eksplisit (misal: `timeout=15.0`) untuk semua panggilan HTTP eksternal.
- **DILARANG KERAS** memanggil pustaka sinkron I/O pemblokir (`requests.get`, `urllib.request.urlopen`, `time.sleep`) langsung di dalam coroutine utama event-loop karena akan membekukan seluruh daemon SSE/stdio.
- Jika pustaka pihak ketiga bersifat sinkron mutlak (seperti modul PyTorch/Pillow CPU-heavy):
  ```python
  loop = asyncio.get_running_loop()
  res = await loop.run_in_executor(None, sync_heavy_func, arg1, arg2)
  ```

## 2. Pencegahan Kebocoran File Descriptor (FD Leak Prevention)
- Selalu gunakan *context manager* (`with` atau `async with`) untuk operasi file, koneksi database, temporary files, dan sesi HTTP.
- Temporary files yang dibuat via `tempfile.NamedTemporaryFile` harus selalu dibersihkan dalam blok `finally:`:
  ```python
  tmp_path = None
  try:
      with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
          tmp.write(data)
          tmp_path = tmp.name
      # proses file
  finally:
      if tmp_path and os.path.exists(tmp_path):
          try:
              os.remove(tmp_path)
          except OSError:
              pass
  ```

## 3. ProcessGuard untuk Subprocess Shell
- Saat mengeksekusi binary atau proses eksternal via `asyncio.create_subprocess_exec` atau `subprocess.run`:
  - Selalu tetapkan batas waktu tunggu eksplisit (`timeout=...`).
  - Gunakan `asyncio.wait_for` untuk mencegah zombie process jika child process hang atau deadlock.
  - Jangan membaca unbounded stdout langsung ke memori tanpa batas ukuran buffer.

## 4. Preservasi CommonMark, Tipografi & Newline
- Ekstraksi teks dari PDF/OCR/dokumen harus mempertahankan spasi paragraf ganda (`\n\n`) dan pemisah baris (`\n`). Jangan melakukan *flattening* membabi buta menjadi teks satu baris tanpa struktur.
- Format Markdown hasil ekstraksi harus valid CommonMark tanpa tag HTML mentah yang tidak ditutup.

## 5. Serialisasi JSON Mutlak (JSON-RPC Protocol)
- Output kembalian tool MCP harus 100% JSON-serializable.
- Dilarang mengembalikan objek Protobuf (`AnnotateImageResponse`), objek `datetime` mentah, atau `bytes` biner langsung. Konversi `datetime` ke format ISO-8601 string (`.isoformat()`) dan biner ke Base64 sebelum mengembalikan respon.

