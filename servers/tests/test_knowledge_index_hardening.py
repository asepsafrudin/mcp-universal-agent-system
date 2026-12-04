"""Uji Fase 0 hardening knowledge index (2026-12-03).

Cakupan:
- HIGH-C02: direktori/berkas kredensial tidak boleh terindeks + isi diredaksi.
- Sandbox root: `root` di luar workspace ditolak, `project` traversal ditolak.
- Embedding batch: seluruh chunk ter-embed (deteksi silent failure lama).
- Retrieval jujur: `mode_effective` + `degraded_reason` saat embedding kosong.
"""
import sqlite3
from pathlib import Path

import pytest

import servers.security_primitives as security_primitives
from servers.knowledge.tools import database, knowledge_index

# Root repo diturunkan dari lokasi berkas agar tes portabel
# (CI memakai /home/runner/work/...). TASK-347 Fase E.
_REPO = str(Path(__file__).resolve().parents[2])


@pytest.fixture
def knowledge_db(tmp_path, monkeypatch):
    path = tmp_path / "knowledge.sqlite"
    monkeypatch.setattr(database, "DB_PATH", str(path))
    database.init_database()
    return path


def _chunk_contents(path):
    with sqlite3.connect(path) as conn:
        return [row[0] for row in conn.execute("SELECT content FROM knowledge_chunks")]


# --- HIGH-C02: pengecualian path & redaksi ---------------------------------

def test_discover_files_mengecualikan_kredensial(tmp_path):
    files = {
        "docs/a.md": "# dokumen publik",
        "docs/normal.json": "{}",
        "config/credentials/token.json": "{}",
        "config/credentials/client_secret_x.json": "{}",
        "config/env/notes.md": "rahasia",
        "storage/admin_data/data.json": "{}",
        "credentials.json": "{}",
    }
    for relative, content in files.items():
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    discovered = {path.rsplit("/", 1)[-1] for path in database.discover_files(str(tmp_path))}

    assert discovered == {"a.md", "normal.json"}


def test_index_file_menolak_berkas_kredensial(knowledge_db, tmp_path):
    secret = tmp_path / "config" / "credentials" / "token.json"
    secret.parent.mkdir(parents=True)
    secret.write_text('{"access_token": "abc"}', encoding="utf-8")

    result = database.index_file(project="uji", file_path=str(secret))

    assert result["status"] == "skipped"
    assert result["reason"] == "secret_path"
    assert _chunk_contents(knowledge_db) == []


def test_index_file_meredaksi_materi_secret(knowledge_db, tmp_path):
    dokumen = tmp_path / "catatan.md"
    dokumen.write_text(
        "Kunci uji AIzaSyDummyKeyForRedactionTest1234567890\n"
        "konfigurasi password=hunter2 dan token: abcdef123456\n",
        encoding="utf-8",
    )

    result = database.index_file(project="uji", file_path=str(dokumen))
    assert result["status"] == "indexed"

    isi = "\n".join(_chunk_contents(knowledge_db))
    assert "AIzaSyDummyKeyForRedactionTest1234567890" not in isi
    assert "hunter2" not in isi
    assert database.REDACTED_MARK in isi


# --- Sandbox root & nama project -------------------------------------------

@pytest.mark.parametrize(
    "project",
    ["../etc", "a/b", "", ".hidden", "x" * 65, "proyek spasi"],
)
def test_sanitize_project_menolak_nama_tidak_aman(project):
    with pytest.raises(ValueError):
        knowledge_index.sanitize_project(project)


def test_sanitize_project_menerima_nama_canonical():
    # Terdaftar di config/knowledge-namespaces.json
    assert knowledge_index.sanitize_project(" shared_docs_platform ") == "shared_docs_platform"
    # Namespace uji selalu diizinkan
    assert knowledge_index.sanitize_project("test_probe") == "test_probe"


def test_sanitize_project_menolak_namespace_tak_terdaftar():
    from servers.knowledge.namespace import NamespaceError

    with pytest.raises(NamespaceError) as exc:
        knowledge_index.sanitize_project("shared_tidak_ada")
    assert exc.value.code == "UNREGISTERED_PROJECT"

    with pytest.raises(NamespaceError) as exc:
        knowledge_index.sanitize_project("proyek-biasa")
    assert exc.value.code == "INVALID_PROJECT"


def test_resolve_root_menolak_path_di_luar_workspace():
    resolved, code = knowledge_index.resolve_root("proyek", "/etc")
    assert resolved is None
    assert code == "SYSTEM_PATH"

    resolved, code = knowledge_index.resolve_root("proyek", "/opt/bukan-workspace")
    assert resolved is None
    assert code == "OUTSIDE_ALLOWED"


def test_resolve_root_default_memakai_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(security_primitives, "WORKSPACE_ROOT", tmp_path)
    target = tmp_path / "workspace" / "test_proyek_demo"
    target.mkdir(parents=True)

    resolved, code = knowledge_index.resolve_root("test_proyek_demo", None)

    assert code == ""
    assert resolved == target.resolve()


def test_resolve_root_default_memakai_root_manifest():
    resolved, code = knowledge_index.resolve_root("shared_docs_platform", None)

    assert code == ""
    assert resolved == Path(_REPO + "/docs").resolve()


def test_resolve_root_menolak_di_luar_batas_namespace():
    resolved, code = knowledge_index.resolve_root("shared_docs_platform", _REPO + "/servers")

    assert resolved is None
    assert code == "ROOT_OUTSIDE_NAMESPACE"


def test_run_index_menolak_root_sistem(knowledge_db):
    result = knowledge_index.run_index("test_proyek", root="/etc")

    assert result["success"] is False
    assert result["error_code"] == "SYSTEM_PATH"


# --- Embedding batch -------------------------------------------------------

def test_index_file_batch_backend_mengisi_semua_chunk(knowledge_db, tmp_path):
    dokumen = tmp_path / "panjang.md"
    dokumen.write_text("kalimat uji. " * 200, encoding="utf-8")

    panggilan = []

    def backend(texts):
        panggilan.append(list(texts))
        return [[0.1, 0.2, 0.3] for _ in texts]

    result = database.index_file(
        project="uji", file_path=str(dokumen), chunk_size=200, overlap=20,
        embedding_backend=backend,
    )

    assert result["status"] == "indexed"
    assert result["chunks"] > 1
    assert result["embeddings_missing"] == 0
    assert len(panggilan) == 1, "embedding harus dipanggil sekali (batch)"

    stats = database.get_stats("uji")
    assert stats["chunk_count"] == stats["embedded_chunks"] == result["chunks"]


def test_index_file_batch_gagal_jatuh_ke_embedding_tunggal(knowledge_db, tmp_path):
    dokumen = tmp_path / "cadangan.md"
    dokumen.write_text("isi dokumen cadangan", encoding="utf-8")

    def backend_gagal(_texts):
        raise RuntimeError("ollama mati")

    result = database.index_file(
        project="uji",
        file_path=str(dokumen),
        chunk_size=200,
        embedding_backend=backend_gagal,
        embedding_fn=lambda _chunk: [0.5, 0.5],
    )

    assert result["status"] == "indexed"
    assert result["embeddings_missing"] == 0


def test_index_file_tanpa_embedding_melaporkan_kekurangan(knowledge_db, tmp_path):
    dokumen = tmp_path / "tanpa-vektor.md"
    dokumen.write_text("isi tanpa vektor", encoding="utf-8")

    result = database.index_file(project="uji", file_path=str(dokumen))

    assert result["status"] == "indexed"
    assert result["embeddings_missing"] == result["chunks"]


def test_run_index_melaporkan_verifikasi_lengkap(knowledge_db, tmp_path, monkeypatch):
    dokumen = tmp_path / "dok.md"
    dokumen.write_text("dokumen untuk verifikasi embedding", encoding="utf-8")
    monkeypatch.setattr(
        knowledge_index, "_make_embedding_backend",
        lambda: (lambda texts: [[0.2, 0.4] for _ in texts]),
    )

    result = knowledge_index.run_index("test_verifikasi", root=str(tmp_path))

    assert result["success"] is True
    assert result["files_indexed"] == 1
    assert result["verification"]["complete"] is True
    assert result["verification"]["chunk_count"] == result["verification"]["embedded_chunks"]


# --- Retrieval jujur -------------------------------------------------------

def test_search_semantic_memakai_cosine(knowledge_db, tmp_path, monkeypatch):
    dokumen_a = tmp_path / "anggaran.md"
    dokumen_a.write_text("anggaran pendidikan daerah", encoding="utf-8")
    dokumen_b = tmp_path / "naskah.md"
    dokumen_b.write_text("naskah dinas tata naskah", encoding="utf-8")

    vektor = {
        str(dokumen_a): [1.0, 0.0],
        str(dokumen_b): [0.0, 1.0],
    }
    for path, vector in vektor.items():
        database.index_file(
            project="uji",
            file_path=path,
            embedding_backend=lambda texts, vec=vector: [vec for _ in texts],
        )

    monkeypatch.setattr(database, "_query_embedding", lambda _query: [1.0, 0.0])

    hasil = database.search_chunks("istilah apa saja", mode="semantic", limit=2)

    assert hasil["mode_effective"] == "semantic"
    assert hasil["degraded_reason"] is None
    assert hasil["results"][0]["file_path"].endswith("anggaran.md")
    assert hasil["results"][0]["vector_score"] == pytest.approx(1.0)


def test_search_hybrid_degraded_tanpa_embedding(knowledge_db, tmp_path):
    dokumen = tmp_path / "kebijakan.md"
    dokumen.write_text("kebijakan anggaran daerah", encoding="utf-8")
    database.index_file(project="uji", file_path=str(dokumen))

    hasil = database.search_chunks("anggaran", mode="hybrid")

    assert hasil["mode_effective"] == "keyword"
    assert hasil["degraded_reason"] == "no_embeddings"
    assert hasil["results"]
    assert hasil["results"][0]["has_embedding"] == 0


def test_cosine_similarity_aman_untuk_vektor_kosong():
    assert database.cosine_similarity([], [1.0]) == 0.0
    assert database.cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)


# --- Eksklusi tetap berlaku saat root bukan root workspace ------------------

def test_is_secret_path_berlaku_untuk_path_absolut():
    assert database.is_secret_path(_REPO + "/config/credentials/google/token_user.json")
    assert database.is_secret_path(_REPO + "/config/env/.env.core")
    assert database.is_secret_path(_REPO + "/storage/admin_data/memory_v2.db")
    assert not database.is_secret_path(
        _REPO + "/docs/04-operations/02-security-hardening.md"
    )


def test_discover_files_root_config_tidak_memuat_kredensial():
    files = database.discover_files(_REPO + "/config")

    assert files, "root config seharusnya masih menghasilkan berkas non-rahasia"
    assert not [f for f in files if "config/credentials" in f]
    assert not [f for f in files if "config/env/" in f or "/.env" in f]


# --- Ketahanan embedding terhadap batas konteks model ----------------------

def test_get_embeddings_memotong_teks_saat_konteks_terlampaui(monkeypatch):
    import shared.embedding_client as embedding_client

    def fake_batch(texts, model, timeout):
        if len(texts) > 1 or len(texts[0]) > 700:
            raise ValueError("ollama_embed_error: the input length exceeds the context length")
        return [[float(len(texts[0]))]]

    monkeypatch.setattr(embedding_client, "_embed_batch", fake_batch)
    monkeypatch.setattr(embedding_client, "DEFAULT_TIMEOUT", 1.0)

    vectors = embedding_client.get_embeddings(["x" * 1000])

    assert vectors == [[600.0]], "harus turun ke batas 600 karakter"


def test_get_embeddings_batch_ditolak_jatuh_ke_per_teks(monkeypatch):
    import shared.embedding_client as embedding_client

    def fake_batch(texts, model, timeout):
        if len(texts) > 1:
            raise ValueError("ollama_embed_error: batch rejected")
        return [[0.25, 0.75]]

    monkeypatch.setattr(embedding_client, "_embed_batch", fake_batch)
    monkeypatch.setattr(embedding_client, "DEFAULT_TIMEOUT", 1.0)

    vectors = embedding_client.get_embeddings(["a" * 100, "b" * 100])

    assert vectors == [[0.25, 0.75], [0.25, 0.75]]

