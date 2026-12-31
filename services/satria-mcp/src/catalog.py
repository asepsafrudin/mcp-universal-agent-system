"""Katalog resmi 11 tool Ritel & metadata promosi fitur `satria-mcp`."""

from __future__ import annotations

from pydantic import BaseModel

from rbac import RoleTier, ToolZone, UserContext, can_access_tool


class ToolMetadata(BaseModel):
    """Metadata operasional & promosi untuk setiap tool di katalog."""

    name: str
    slug: str
    title: str
    description: str
    zone: ToolZone
    min_tier: RoleTier
    quota_unit: str | None = None
    quota_cost: int = 0
    status: str = "live"
    promo_summary: str
    backend_target: str


RETAIL_TOOL_CATALOG: tuple[ToolMetadata, ...] = (
    ToolMetadata(
        name="cari_regulasi",
        slug="cari-regulasi",
        title="Pencarian Regulasi Terverifikasi",
        description="Telusuri pasal dan dasar hukum Indonesia dari sumber regulasi terkurasi.",
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        quota_unit="search_daily",
        quota_cost=1,
        promo_summary="Cari dasar hukum dan rujukan pasal secara cepat dan terverifikasi.",
        backend_target="vane_legal_search / legal_research",
    ),
    ToolMetadata(
        name="riset_cepat",
        slug="riset-cepat",
        title="Riset Web Terkurasi",
        description="Pencarian informasi kebijakan publik terkini dengan filter domain aman.",
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        quota_unit="search_daily",
        quota_cost=1,
        promo_summary="Rangkuman riset web cepat lengkap dengan sitasi sumber.",
        backend_target="vane_search",
    ),
    ToolMetadata(
        name="baca_halaman_web",
        slug="baca-halaman-web",
        title="Pembaca & Ekstraksi Halaman Web (Web Scraping)",
        description=(
            "Ambil dan ekstrak konten halaman web publik (HTTP/HTTPS) menjadi Markdown "
            "bersih dengan perlindungan SSRF dan sanitasi data eksternal pasif."
        ),
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        quota_unit="search_daily",
        quota_cost=1,
        promo_summary=(
            "Baca dan ringkas isi tautan web publik langsung ke Markdown aman anti-SSRF."
        ),
        backend_target="rust-crawler (:8110) / vane_scrape_url",
    ),
    ToolMetadata(
        name="cek_kewenangan_daerah",
        slug="cek-kewenangan-daerah",
        title="Uji Kewenangan & Hierarki (UU 23/2014)",
        description=(
            "Periksa pembagian urusan pemerintahan konkuren dan kesesuaian hierarki aturan."
        ),
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        promo_summary="Validasi kewenangan Pusat/Provinsi/Kabupaten-Kota sesuai UU 23/2014.",
        backend_target="legal_verify_jurisdiction + legal_verify_hierarchy",
    ),
    ToolMetadata(
        name="lacak_korespondensi",
        slug="lacak-korespondensi",
        title="Pelacakan Korespondensi & Arsip SRIKANDI",
        description=(
            "Catat, cari, dan pantau status tindak lanjut surat masuk/keluar milik pengguna "
            "secara terisolasi (kepatuhan UU PDP). Khusus Administrator, didukung pencarian lintas "
            "pengguna, arsip internal kedinasan (v_surat_masuk_puu), serta database hasil scraping "
            "SRIKANDI (srikandi_surat & lampiran srikandi_vector_index)."
        ),
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        promo_summary="Kelola agenda & progres tindak lanjut surat pribadi maupun arsip SRIKANDI.",
        backend_target="private_correspondence_store (:5432) + srikandi_korespondensi.db",
    ),
    ToolMetadata(
        name="kelola_profil_saya",
        slug="kelola-profil-saya",
        title="Kontrol Profil Kerja & Privasi",
        description="Lihat, ubah, atau hapus profil preferensi kerja non-PII (kepatuhan UU PDP).",
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        promo_summary="Transparansi penuh atas preferensi domain yang dipelajari asisten.",
        backend_target="recursive_profile_store (:5432)",
    ),
    ToolMetadata(
        name="cek_status_job",
        slug="cek-status-job",
        title="Cek Status Antrean Tugas Berat",
        description=(
            "Pantau progres pekerjaan asinkron (OCR atau riset mendalam) berdasarkan job_id."
        ),
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        promo_summary="Pantau proses dokumen besar tanpa memutus sesi percakapan.",
        backend_target="redis_job_queue (:6379)",
    ),
    ToolMetadata(
        name="analisis_naskah_hukum",
        slug="analisis-naskah-hukum",
        title="Analisis Naskah & 6 Dimensi BPHN",
        description=(
            "Audit norma deontik, struktur anatomi PUU, opini IRAC, atau evaluasi komprehensif "
            "Standar Baku 6 Dimensi BPHN (Pedoman No. PHN-HN.01.03-07)."
        ),
        zone=ToolZone.YELLOW,
        min_tier=RoleTier.PRO,
        quota_unit="heavy_monthly",
        quota_cost=1,
        promo_summary="Bedah draf peraturan dan susun evaluasi 6 Dimensi BPHN otomatis.",
        backend_target="maf_orchestrator (:8010) + legal_evaluate_bphn_6d (:8019)",
    ),
    ToolMetadata(
        name="riset_mendalam",
        slug="riset-mendalam",
        title="Riset Mendalam Multi-Query",
        description=(
            "Penelusuran berlapis lintas sumber resmi beserta penyimpanan ke KB privat user."
        ),
        zone=ToolZone.YELLOW,
        min_tier=RoleTier.PRO,
        quota_unit="heavy_monthly",
        quota_cost=1,
        promo_summary="Riset regulasi mendalam dengan penyimpanan referensi ke ruang kerja privat.",
        backend_target="vane_deep_research (private namespace :5432)",
    ),
    ToolMetadata(
        name="ekstrak_dokumen",
        slug="ekstrak-dokumen",
        title="Ekstraksi & OCR Dokumen Kompleks",
        description="Ekstraksi teks & tabel dokumen PDF/scan (docTR lokal / antrean Redis).",
        zone=ToolZone.YELLOW,
        min_tier=RoleTier.PRO,
        quota_unit="ocr_pages_monthly",
        quota_cost=1,
        promo_summary="Ubah dokumen scan/tabel rumit menjadi markdown rapi siap olah.",
        backend_target="universal_document_extract + doctr (:8090)",
    ),
    ToolMetadata(
        name="buat_visualisasi",
        slug="buat-visualisasi",
        title="Generator Grafik, Tabel Interaktif & Diagram",
        description=(
            "Hasilkan grafik data (bar, line, pie, doughnut), tabel interaktif "
            "(sort/filter), atau diagram Mermaid tervalidasi siap render di Artifacts."
        ),
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        promo_summary="Buat grafik SVG/HTML interaktif, tabel sortable, dan diagram alur siap tampil.",
        backend_target="local_visualizer (deterministik, zero-external-cdn)",
    ),
    ToolMetadata(
        name="kueri_korpus_terstruktur",
        slug="kueri-korpus-terstruktur",
        title="Query Terparameter Korpus & Korespondensi (Read-Only)",
        description=(
            "Jalankan pencarian terfilter atau agregasi eksak (hitung per kategori, "
            "ringkasan periode) atas indeks dokumentasi produk hukum & kebijakan GDrive "
            "(domain='produk_hukum'), master struktur organisasi & tim kerja Bangda "
            "(domain='struktur_tim'), korpus pengetahuan (domain='knowledge'), maupun "
            "korespondensi privat menggunakan parameter terstruktur (Zero Raw-SQL)."
        ),
        zone=ToolZone.GREEN,
        min_tier=RoleTier.FREE,
        quota_unit="search_daily",
        quota_cost=1,
        promo_summary="Query analitik & agregasi eksak tanpa halusinasi hitungan.",
        backend_target="structured_query_cli (read-only) + embedding-worker (:8114)",
    ),
)

TOOL_BY_NAME: dict[str, ToolMetadata] = {t.name: t for t in RETAIL_TOOL_CATALOG}


def list_allowed_tools(
    ctx: UserContext,
    deployment_mode: str = "retail",
) -> list[ToolMetadata]:
    """Kembalikan daftar tool yang diizinkan untuk konteks RBAC pengguna."""
    allowed: list[ToolMetadata] = []
    for tool in RETAIL_TOOL_CATALOG:
        ok, _ = can_access_tool(ctx, tool.min_tier, tool.zone, deployment_mode)
        if ok:
            allowed.append(tool)
    return allowed


def build_public_catalog() -> list[dict[str, object]]:
    """Bangun katalog fitur publik untuk sinkronisasi halaman promosi/pricing."""
    return [
        {
            "name": t.name,
            "slug": t.slug,
            "title": t.title,
            "zone": t.zone.value,
            "min_tier": t.min_tier.value,
            "status": t.status,
            "promo_summary": t.promo_summary,
        }
        for t in RETAIL_TOOL_CATALOG
    ]
