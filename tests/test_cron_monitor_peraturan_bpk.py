"""Unit test untuk idempotensi, ekstraksi PDF, dan early-stop cron_monitor_peraturan_bpk."""

from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup

from scripts.cron.cron_monitor_peraturan_bpk import (
    PeraturanBPKMonitor,
    _extract_pdf_download_url,
    _is_valid_pdf_file,
)


def test_extract_pdf_download_url_prefers_download_over_read():
    html = """
    <html><body>
      <a href="/Read/381991/Perpres%20Nomor%2061%20Tahun%202025.pdf">Preview</a>
      <a class="download-file" href="/Download/381991/Perpres%20Nomor%2061%20Tahun%202025.pdf">Download</a>
    </body></html>
    """
    soup = BeautifulSoup(html, "html.parser")
    assert _extract_pdf_download_url(soup) == (
        "https://peraturan.bpk.go.id/Download/381991/Perpres%20Nomor%2061%20Tahun%202025.pdf"
    )


def test_extract_pdf_download_url_rewrites_read_fallback():
    html = '<a href="/Read/12345/PP%20No%201%20Tahun%202026.pdf">Preview</a>'
    soup = BeautifulSoup(html, "html.parser")
    assert _extract_pdf_download_url(soup) == (
        "https://peraturan.bpk.go.id/Download/12345/PP%20No%201%20Tahun%202026.pdf"
    )


def test_is_valid_pdf_file_checks_magic_bytes_and_size(tmp_path: Path):
    valid_pdf = tmp_path / "valid.pdf"
    valid_pdf.write_bytes(b"%PDF-1.4\n" + b"0" * 1200)
    assert _is_valid_pdf_file(valid_pdf) is True

    html_pdf = tmp_path / "viewer.pdf"
    html_pdf.write_bytes(b"<!DOCTYPE html><html>" + b"x" * 2000)
    assert _is_valid_pdf_file(html_pdf) is False

    tiny_pdf = tmp_path / "tiny.pdf"
    tiny_pdf.write_bytes(b"%PDF-1.4\n")
    assert _is_valid_pdf_file(tiny_pdf) is False


def test_is_primary_search_link_filters_inline_old_year_badges():
    html = """
    <div>
      <div class="col-lg-8 fw-semibold fs-5">
        <a href="/Details/350096/uu-no-5-tahun-2026">Undang-undang (UU) Nomor 5 Tahun 2026</a>
      </div>
      <div>
        <a href="/Details/246523/uu-no-6-tahun-2023">UU No. 6 Tahun 2023</a>
      </div>
    </div>
    """
    soup = BeautifulSoup(html, "html.parser")
    links = soup.find_all("a", href=True)
    assert PeraturanBPKMonitor._is_primary_search_link(links[0], links[0]["href"], links[0].get_text(strip=True), 2026) is True
    assert PeraturanBPKMonitor._is_primary_search_link(links[1], links[1]["href"], links[1].get_text(strip=True), 2026) is False


def test_search_regulations_early_stop_after_two_known_pages(tmp_path: Path):
    def _page_html(reg_id: str, year: int = 2026) -> str:
        return (
            f'<div class="col-lg-8 fw-semibold fs-5">'
            f'<a href="/Details/{reg_id}/uu-no-{reg_id}-tahun-{year}">UU Nomor {reg_id} Tahun {year}</a>'
            f"</div>"
        )

    fetched_urls = []

    def fake_fetch(self, url: str, timeout: int = 20) -> str:
        fetched_urls.append(url)
        if "q=Peraturan+Menteri" in url:
            return "<html></html>"
        if "p=1" in url:
            return _page_html("101")
        if "p=2" in url:
            return _page_html("102")
        if "p=3" in url:
            return _page_html("103")
        return "<html></html>"

    with patch.object(PeraturanBPKMonitor, "_fetch_html", fake_fetch), patch(
        "scripts.cron.cron_monitor_peraturan_bpk.time.sleep"
    ):
        monitor = PeraturanBPKMonitor(target_years=[2026], max_batch=10, download_pdf=False)
        items = monitor.search_regulations(2026, processed_ids={"101", "102", "103"})

    assert len(items) == 2
    assert not any("p=3" in u for u in fetched_urls)
