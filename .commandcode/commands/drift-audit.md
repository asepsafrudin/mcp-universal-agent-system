Audit drift konfigurasi mesin dan laporkan temuan (bahasa Indonesia, sertakan bukti perintah).

Jalankan pemeriksaan berikut:

1. Manifest vs port-registry — `.venv/bin/python -m pytest servers/tests/test_modular_manifest.py -q`
2. Hook Command Code — `make hooks-check`
3. Rulebook — pastikan `.agents/AGENTS.md` ada dan `AGENT_RULES.md`, `.kimi-code/AGENTS.md`, `.blackboxrules` adalah **symlink** ke sana (`ls -l`).
4. Path type-check — `pyrightconfig.json` & `pyrefly.toml` tidak menunjuk path yang tidak ada.
5. Gate keseluruhan — `make gate`

Laporkan ringkas: cek yang hijau, yang merah, akar masalah, dan usul perbaikan. **Jangan perbaiki tanpa go-ahead.**

Fokus tambahan: $ARGUMENTS
