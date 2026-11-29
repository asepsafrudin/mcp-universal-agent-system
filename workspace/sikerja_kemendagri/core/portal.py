"""Operasi portal SIKERJA Kemendagri via Playwright.

Satu-satunya modul inti yang menyentuh browser. Seluruh injeksi JavaScript
memakai argumen terparameter (``page.evaluate(script, arg)``) sehingga teks yang
mengandung apostrof/backtick tidak merusak skrip (temuan P2-9).
"""

from __future__ import annotations

from datetime import datetime

from playwright.sync_api import Page

from core.guard import normalize_whitespace
from core.loader import Record
from core.matcher import RemoteRecord, normalize_time
from core.skp import Option

BASE_URL = "https://sikerja.kemendagri.go.id"
LOGIN_URL = f"{BASE_URL}/admin"
DASHBOARD_GLOB = "**/dashboard/home1**"
TRANSAKSI_URL = f"{BASE_URL}/transaksi/home2"
ADD_URL = f"{BASE_URL}/transaksi/home2/add"

DEFAULT_TIMEOUT_MS = 120_000
SUBMIT_TIMEOUT_MS = 60_000
OVERLAY_PAUSE_MS = 1_500
MAX_PAGES = 50

JS_READ_OPTIONS = """() => $('#urtug option').map(function () {
    return { value: this.value, text: $(this).text() };
}).get()"""

JS_SELECT_OPTION = """(value) => {
    $('#urtug').val(value).trigger('change');
    return $('#urtug').val();
}"""

JS_FILL_DATETIME = """(payload) => {
    $('#tgl_mulai').val(payload.tanggal);
    $('#tgl_selesai').val(payload.tanggal);
    $('#jam_mulai').val(payload.jam_mulai);
    $('#jam_selesai').val(payload.jam_selesai);
    return true;
}"""

JS_SCRAPE_ROWS = """() => {
    const rows = [];
    $('#table_belum_diperiksa tbody tr').each(function () {
        const tds = $(this).find('td');
        if (tds.length >= 5) {
            rows.push({
                tanggal: tds.eq(1).text(),
                uraian_tugas: tds.eq(3).text(),
                keterangan: tds.eq(4).text()
            });
        }
    });
    return rows;
}"""

JS_HAS_NEXT_PAGE = """() => !$('#table_belum_diperiksa_next').hasClass('disabled')"""

JS_CLICK_NEXT_PAGE = """() => { $('#table_belum_diperiksa_next a').click(); return true; }"""

JS_CLICK_SAVE = """() => { $('#btn_save').click(); return true; }"""


class PortalError(RuntimeError):
    """Kegagalan generik pada interaksi portal."""


class LoginError(PortalError):
    """Login tidak mencapai dashboard (kredensial/portal bermasalah)."""


def server_ready(page: Page, timeout_ms: int = SUBMIT_TIMEOUT_MS) -> bool:
    """Pre-flight check: halaman utama merespons HTTP 200."""

    try:
        response = page.request.get(f"{BASE_URL}/", ignore_https_errors=True, timeout=timeout_ms)
    except Exception:
        return False
    return response.status == 200


def login(
    page: Page,
    username: str,
    password: str,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
) -> None:
    """Login dan pastikan navigasi ke dashboard benar-benar terjadi."""

    try:
        page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=timeout_ms)
        page.fill("#nip", username)
        page.fill("#password", password)
        page.click("#btnlogin")
        page.wait_for_url(DASHBOARD_GLOB, timeout=timeout_ms)
    except Exception as exc:
        raise LoginError(f"login SIKERJA gagal: {exc}") from exc


def wait_overlay_hidden(page: Page, timeout_ms: int = DEFAULT_TIMEOUT_MS) -> None:
    """Tunggu tabir loading AJAX ``#loadprosess`` hilang (toleran bila absen)."""

    try:
        page.wait_for_selector("#loadprosess", state="hidden", timeout=timeout_ms)
    except Exception:
        return


def _ui_datetime(raw: object) -> tuple[str, str]:
    """Pisahkan kolom tanggal portal menjadi (DD-MM-YYYY, HH:MM)."""

    text = normalize_whitespace(raw)
    if not text:
        return "", ""
    token = text.split(" ")[0]
    tanggal = ""
    for pattern in ("%Y-%m-%d", "%d-%m-%Y"):
        try:
            tanggal = datetime.strptime(token, pattern).strftime("%d-%m-%Y")
            break
        except ValueError:
            continue
    remainder = text[len(token) :].strip()
    jam = ""
    if remainder:
        jam = normalize_time(remainder)
    return tanggal or token, jam

def scrape_belum_diperiksa(
    page: Page,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    max_pages: int = MAX_PAGES,
) -> list[RemoteRecord]:
    """Ambil seluruh baris tab "Tahap Belum diperiksa" (menembus paginasi)."""

    page.goto(TRANSAKSI_URL, wait_until="domcontentloaded", timeout=timeout_ms)
    try:
        page.click("#tab_belum_diperiksa a")
        page.wait_for_timeout(OVERLAY_PAUSE_MS)
    except Exception:
        pass
    page.wait_for_selector("#table_belum_diperiksa", state="attached", timeout=timeout_ms)

    collected: list[RemoteRecord] = []
    for _ in range(max_pages):
        for row in page.evaluate(JS_SCRAPE_ROWS) or []:
            tanggal, jam = _ui_datetime(row.get("tanggal", ""))
            if not tanggal:
                continue
            collected.append(
                RemoteRecord(
                    tanggal=tanggal,
                    jam_mulai=jam,
                    uraian_tugas=normalize_whitespace(row.get("uraian_tugas", "")),
                    keterangan=normalize_whitespace(row.get("keterangan", "")),
                )
            )
        if not page.evaluate(JS_HAS_NEXT_PAGE):
            break
        page.evaluate(JS_CLICK_NEXT_PAGE)
        page.wait_for_timeout(OVERLAY_PAUSE_MS)
    return collected


def open_add_form(page: Page, timeout_ms: int = DEFAULT_TIMEOUT_MS) -> None:
    """Buka form "Tambah Data Kinerja" (hard reset state DOM tiap iterasi)."""

    page.goto(ADD_URL, wait_until="domcontentloaded", timeout=timeout_ms)


def read_uraian_options(page: Page) -> list[Option]:
    """Baca seluruh opsi dropdown ``#urtug``."""

    raw = page.evaluate(JS_READ_OPTIONS) or []
    options: list[Option] = []
    for item in raw:
        value = str(item.get("value", "")).strip()
        text = normalize_whitespace(item.get("text", ""))
        if value:
            options.append(Option(value=value, text=text))
    return options


def apply_uraian_option(page: Page, value: str) -> None:
    """Terapkan opsi SKP yang sudah diputuskan oleh :func:`core.skp.choose_option`."""

    selected = page.evaluate(JS_SELECT_OPTION, value)
    if not selected:
        raise PortalError(f"gagal memilih opsi uraian tugas (value={value!r})")


def fill_record(page: Page, record: Record) -> None:
    """Isi tanggal/jam + keterangan pekerjaan pada form."""

    page.evaluate(
        JS_FILL_DATETIME,
        {
            "tanggal": record.tanggal,
            "jam_mulai": record.jam_mulai,
            "jam_selesai": record.jam_selesai,
        },
    )
    page.fill("textarea[name='ket_pekerjaan']", record.keterangan)


def _is_save_response(response) -> bool:
    if response.request.method != "POST":
        return False
    path = response.url.split("?", 1)[0].rstrip("/")
    return path.endswith("/transaksi/home2/add")


def submit_record(page: Page, timeout_ms: int = SUBMIT_TIMEOUT_MS) -> tuple[bool, int | None]:
    """Klik simpan dan tunggu respons POST penyimpanan.

    Returns:
        (True, status) bila portal membalas HTTP 200; (False, status|None) bila
        tidak ada respons atau status bukan 200.
    """

    try:
        with page.expect_response(_is_save_response, timeout=timeout_ms) as info:
            page.evaluate(JS_CLICK_SAVE)
    except Exception:
        return False, None
    response = info.value
    return response.status == 200, response.status
