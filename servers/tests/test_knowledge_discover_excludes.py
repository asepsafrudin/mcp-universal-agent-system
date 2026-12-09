"""Uji pengecualian artefak build pada pemindaian knowledge (TASK-353 Fase A).

Konteks: audit 8 Des 2026 menemukan `.next/` menyumbang 8.103 chunk (81,5%)
pada `puu:sipdades:app`. Artefak build tidak boleh lagi dipindai, sementara
berkas sumber yang sah (termasuk direktori bernama mirip) tetap terpilih.
"""
from pathlib import Path

from servers.knowledge.tools import database

ARTEFAK = (
    ".next/server/page.js",
    ".next/static/chunk.js",
    ".next/types/x.ts",
    ".nuxt/dist/app.js",
    ".turbo/cache/a.json",
    ".svelte-kit/output/b.js",
    ".output/public/c.js",
    "dist/bundle.js",
    "build/main.js",
    "out/index.html",
    "coverage/lcov.info",
    "node_modules/pkg/index.js",
    ".venv/lib/python3.12/site-packages/x.py",
    "__pycache__/m.pyc",
)

SUMBER_SAH = (
    "src/app/page.tsx",
    "src/components/Card.jsx",
    "src/app/layout.ts",
    "src/lib/mcpClient.ts",
    "docs/workflows/alur.md",
    "scripts/build_report.py",
    "next.config.js",
    "coverage-policy.md",
)


def _buat_pohon(root: Path, relatives) -> None:
    for relative in relatives:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("isi uji\n", encoding="utf-8")


def test_artefak_build_dikecualikan_secara_default(tmp_path):
    _buat_pohon(tmp_path, ARTEFAK + SUMBER_SAH)

    ditemukan = {
        Path(path).relative_to(tmp_path).as_posix()
        for path in database.discover_files(str(tmp_path))
    }

    assert ditemukan == set(SUMBER_SAH), (
        f"artefak bocor: {sorted(ditemukan - set(SUMBER_SAH))}"
    )


def test_konstanta_artefak_terdokumentasi():
    assert ".next" in database.BUILD_ARTIFACT_DIRS
    assert set(database.BUILD_ARTIFACT_DIRS) <= set(database.DEFAULT_EXCLUDE_DIRS)
    # node_modules tetap dikecualikan walau tidak lagi ditulis ganda.
    assert database.DEFAULT_EXCLUDE_DIRS.count("node_modules") == 1


def test_exclude_eksplisit_tetap_menang(tmp_path):
    """Parameter `exclude_patterns` eksplisit menggantikan daftar default."""
    _buat_pohon(tmp_path, (".next/server/page.js", "src/app/page.ts"))

    ditemukan = {
        Path(path).relative_to(tmp_path).as_posix()
        for path in database.discover_files(str(tmp_path), exclude_patterns=["docs"])
    }

    # Default tidak dipakai -> `.next` ikut terbaca (perilaku eksplisit pemanggil).
    assert ".next/server/page.js" in ditemukan


def test_ekstensi_belum_tercakup_terdokumentasi():
    """Catatan cakupan: `.vue`/`.svelte` belum masuk TEXT_EXTENSIONS.

    TASK-354 menambahkan `.tsx`/`.jsx`; sisa kerangka lain masih keputusan
    tersendiri. Tes ini menjaga agar asumsi tersebut tidak berubah diam-diam.
    """
    assert {".tsx", ".jsx"} <= set(database.TEXT_EXTENSIONS)
    for ekstensi in (".vue", ".svelte", ".astro"):
        assert ekstensi not in database.TEXT_EXTENSIONS


