import importlib.util
import sys
from pathlib import Path

GENERATOR_PATH = (
    Path(__file__).resolve().parents[1]
    / "apps/gdrive-index/build_index_readme.py"
)
SPEC = importlib.util.spec_from_file_location("build_index_readme", GENERATOR_PATH)
assert SPEC is not None and SPEC.loader is not None
GENERATOR = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = GENERATOR
SPEC.loader.exec_module(GENERATOR)


def make_document(
    *,
    doc_type: str,
    name: str,
    title: str,
    summary: str = "",
    status: str = "verified",
    reasons: list[str] | None = None,
) -> dict:
    return {
        "doc_type": doc_type,
        "name": name,
        "title": title,
        "summary": summary,
        "number": "1 Tahun 2026",
        "status": status,
        "reasons": reasons or [],
        "url": f"https://drive.google.com/file/d/{name}/view",
    }


def test_render_block_lists_requested_fields_under_two_categories():
    documents = [
        make_document(
            doc_type="Peraturan Menteri",
            name="Permendagri.pdf",
            title="Pedoman Perencanaan Daerah",
            summary="Mengatur pedoman perencanaan.",
        ),
        make_document(
            doc_type="Keputusan Menteri",
            name="Kepmendagri.pdf",
            title="Pembentukan Tim",
            summary="Membentuk tim koordinasi.",
        ),
    ]

    block = GENERATOR.render_block(documents, 2026, [], 0)

    assert "### Hirarki Peraturan Perundang-undangan" in block
    assert "### Produk Kebijakan" in block
    assert (
        "| No. | Nama Berkas | Jenis | Nomor | Judul Peraturan | "
        "Intisari/Pokok Substansi | Autentikasi (Jabatan; Nama Pejabat) | Tautan Google Drive |"
    ) in block
    assert (
        "| 1 | Permendagri.pdf | Peraturan Menteri | 1 Tahun 2026 | Pedoman Perencanaan Daerah | "
        "Mengatur pedoman perencanaan. | - | [Buka berkas]"
    ) in block
    assert (
        "| 1 | Kepmendagri.pdf | Keputusan Menteri | 1 Tahun 2026 | Pembentukan Tim | "
        "Membentuk tim koordinasi. | - | [Buka berkas]"
    ) in block
    assert "https://drive.google.com/file/d/Permendagri.pdf/view" in block


def test_render_block_classifies_full_mendagri_decision_type_as_policy():
    document = make_document(
        doc_type="Keputusan Menteri Dalam Negeri",
        name="Kepmendagri.pdf",
        title="Evaluasi Raperda RPJMD",
        summary="Evaluasi rancangan RPJMD.",
    )

    block = GENERATOR.render_block([document], 2025, [], 0)

    assert "### Produk Kebijakan\n\n| No. | Nama Berkas | Jenis | Nomor |" in block
    assert "| 1 | Kepmendagri.pdf | Keputusan Menteri Dalam Negeri | 1 Tahun 2026 | Evaluasi Raperda RPJMD |" in block
    assert "### Belum Terklasifikasi" not in block


def test_render_block_classifies_mendagri_instruction_as_policy():
    document = make_document(
        doc_type="Instruksi Menteri Dalam Negeri",
        name="Inmendagri.pdf",
        title="Penganekaragaman Pangan Berbasis Potensi Sumber Daya Lokal",
    )

    block = GENERATOR.render_block([document], 2025, [], 0)

    assert "### Produk Kebijakan\n\n| No. | Nama Berkas | Jenis | Nomor |" in block
    assert "| 1 | Inmendagri.pdf | Instruksi Menteri Dalam Negeri | 1 Tahun 2026 | Penganekaragaman Pangan" in block
    assert "### Belum Terklasifikasi" not in block


def test_normalize_type_recognizes_mendagri_instruction():
    assert (
        GENERATOR.normalize_type(
            "",
            "INSTRUKSI MENTERI DALAM NEGERI NOMOR 1 TAHUN 2025",
            "INMENDAGRI NO 1 TAHUN 2025.pdf",
        )
        == "Instruksi Menteri Dalam Negeri"
    )


def test_render_block_keeps_unverified_and_unknown_documents_unclassified():
    documents = [
        make_document(
            doc_type="Surat Edaran",
            name="SE-belum-terverifikasi.pdf",
            title="Pedoman Sementara",
            status="needs_review",
            reasons=["nomor tidak terdeteksi"],
        ),
        make_document(
            doc_type="Lainnya",
            name="dokumen-lain.pdf",
            title="Dokumen Belum Dikenali",
        ),
    ]

    block = GENERATOR.render_block(documents, 2026, [], 0)

    assert "### Belum Terklasifikasi (Perlu Verifikasi)" in block
    assert "SE-belum-terverifikasi.pdf" in block
    assert "dokumen-lain.pdf" in block
    assert "nomor tidak terdeteksi" in block
    assert "jenis dokumen belum dikenali" in block
    assert "### Surat Edaran" not in block
    assert "### Lainnya" not in block


def test_render_block_marks_missing_summary_and_escapes_table_delimiters():
    document = make_document(
        doc_type="Peraturan Menteri",
        name="Permendagri|2026.pdf",
        title="Pedoman\nPerencanaan",
        summary="Ruang lingkup | tata cara",
    )

    block = GENERATOR.render_block([document], 2026, [], 0)

    assert "Permendagri\\|2026.pdf" in block
    assert "Pedoman Perencanaan" in block
    assert "Ruang lingkup \\| tata cara" in block

    document["summary"] = ""
    block_without_summary = GENERATOR.render_block([document], 2026, [], 0)
    assert "Belum tersedia" in block_without_summary


def test_merge_metadata_excludes_out_of_scope_document_with_reason():
    reason = "Penerbit bukan Ditjen Bina Pembangunan Daerah."
    document = {
        "name": "Kemenkeu.pdf",
        "target_name": "Kemenkeu.pdf",
        "text": "",
        "folder_path": "2026",
        "url": "https://drive.google.com/file/d/kemenkeu/view",
    }

    merged = GENERATOR.merge_metadata(
        document,
        {},
        {
            "kemenkeu.pdf": {
                "doc_type": "Keputusan Menteri Keuangan",
                "number": "57 Tahun 2026",
                "title": "Rincian Indeks Standar Biaya Keluaran",
                "exclude": True,
                "exclusion_reason": reason,
            }
        },
        2026,
    )
    block = GENERATOR.render_block([merged], 2026, [merged], 0)

    assert merged["status"] == "excluded"
    assert merged["source"] == "exclusion"
    assert "Kemenkeu.pdf" not in "\n".join(
        line for line in block.splitlines() if line.startswith("| ")
    )
    assert f"Kemenkeu.pdf` — {reason}" in block


def test_build_documents_refreshes_cached_pdf_when_drive_fingerprint_changes(
    monkeypatch, tmp_path
):
    target_id = "drive-file-id"
    pdf_path = tmp_path / f"{target_id}.pdf"
    pdf_path.write_bytes(b"old pdf")
    downloads = []

    class FakeRequest:
        def execute(self):
            return b"updated pdf"

    class FakeFiles:
        def get_media(self, fileId):
            downloads.append(fileId)
            return FakeRequest()

    class FakeService:
        def files(self):
            return FakeFiles()

    def fake_find_child(_service, parent_id, name):
        if parent_id == GENERATOR.ROOT_FOLDER_ID and name == "KEPMENDAGRI":
            return {"id": "category-id"}
        if parent_id == "category-id" and name == "2025":
            return {"id": "year-id"}
        return None

    candidate = {
        "id": target_id,
        "target_id": target_id,
        "name": "updated.pdf",
        "shortcut": False,
        "path": "2025/updated.pdf",
        "target": {
            "name": "updated.pdf",
            "size": "12",
            "modifiedTime": "2026-12-11T17:00:00Z",
            "webViewLink": "https://drive.google.com/file/d/drive-file-id/view",
        },
    }

    monkeypatch.setattr(GENERATOR, "PDF_DIR", tmp_path)
    monkeypatch.setattr(GENERATOR, "find_child", fake_find_child)
    monkeypatch.setattr(
        GENERATOR,
        "collect_folder_files",
        lambda _service, _folder_id: [candidate],
    )
    monkeypatch.setattr(
        GENERATOR,
        "extract_first_pages",
        lambda path: path.read_bytes().decode("utf-8"),
    )
    cache = {
        "entries": {
            target_id: {
                "fingerprint": "old-modified-time|7",
                "text": "old pdf",
            }
        }
    }

    documents, duplicates = GENERATOR.build_documents(FakeService(), 2025, cache, {})

    assert downloads == [target_id]
    assert pdf_path.read_bytes() == b"updated pdf"
    assert documents[0]["text"] == "updated pdf"
    assert duplicates == 0


def test_legacy_scripts_wrapper_points_to_apps_runner():
    root = Path(__file__).resolve().parents[1]
    wrapper_path = root / "scripts" / "run_gdrive_index.py"
    spec = importlib.util.spec_from_file_location("legacy_run_gdrive_index", wrapper_path)
    assert spec is not None and spec.loader is not None
    wrapper_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper_mod)

    assert wrapper_mod.APP_RUNNER == root / "apps" / "gdrive-index" / "run_gdrive_index.py"
    assert wrapper_mod.APP_RUNNER.is_file()
    app_runner_mod = wrapper_mod._load_app_runner()
    assert app_runner_mod.GENERATOR == root / "apps" / "gdrive-index" / "build_index_readme.py"
    assert app_runner_mod.PROJECT_DIR == (
        root / "workspace" / "Gdrive-sync" / "dokumentasi-produk-hukum-kebijakan"
    )
