"""Operasi portal SIKERJA Kemendagri via Playwright.

Satu-satunya modul inti yang menyentuh browser. Seluruh injeksi JavaScript
memakai argumen terparameter (``page.evaluate(script, arg)``) sehingga teks yang
mengandung apostrof/backtick tidak merusak skrip (temuan P2-9).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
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

JS_SCRAPE_TABLE = """(tableId) => {
    const headers = $('#' + tableId + ' thead th').map(function () {
        return $(this).text().trim().toLowerCase();
    }).get();
    const findCol = (needle, fallback) => {
        const idx = headers.findIndex((h) => h.includes(needle));
        return idx >= 0 ? idx : fallback;
    };
    const idxTanggal = findCol('tanggal, jam mulai', 1);
    const idxUraian = findCol('uraian tugas', 3);
    const idxKet = findCol('keterangan pekerjaan', 4);
    const minLen = Math.max(idxTanggal, idxUraian, idxKet) + 1;

    const rows = [];
    $('#' + tableId + ' tbody tr').each(function () {
        const tds = $(this).find('td');
        if (tds.length >= minLen) {
            rows.push({
                tanggal: tds.eq(idxTanggal).text(),
                uraian_tugas: tds.eq(idxUraian).text(),
                keterangan: tds.eq(idxKet).text()
            });
        }
    });
    return rows;
}"""

JS_TABLE_HAS_NEXT = """(tableId) => {
    const selector = '#' + tableId + '_next';
    return $(selector).length > 0 && !$(selector).hasClass('disabled');
}"""

JS_TABLE_CLICK_NEXT = """(tableId) => {
    $('#' + tableId + '_next a').click();
    return true;
}"""

JS_TAB_INVENTORY = """() => {
    const tabs = [];
    $('li[id^="tab_"]').each(function () {
        tabs.push({
            tab_id: this.id,
            label: $(this).find('a').first().text().trim(),
            anchor: $(this).find('a').first().attr('href') || ''
        });
    });
    const tables = [];
    $('table[id^="table_"]').each(function () { tables.push(this.id); });
    return { tabs: tabs, tables: tables };
}"""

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

@dataclass(frozen=True)
class TabRef:
    """Satu tabel status pada halaman transaksi."""

    tab_id: str | None
    label: str
    table_id: str


@dataclass
class ScrapeResult:
    """Hasil sapuan seluruh tab status."""

    tabs: list[TabRef] = field(default_factory=list)
    records: list[RemoteRecord] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)


def build_tab_plan(inventory: dict) -> list[TabRef]:
    """Susun rencana sapuan dari inventaris DOM (murni, dapat diuji tanpa browser).

    Pasangan ``tab_<suffix>`` → ``table_<suffix>`` dipakai lebih dulu; tabel yang
    tidak punya tab tetap disapu (fail-safe) dengan label = id tabel.
    """

    tables = [str(item) for item in (inventory.get("tables") or [])]
    plan: list[TabRef] = []
    covered: set[str] = set()

    for item in inventory.get("tabs") or []:
        tab_id = str(item.get("tab_id") or "")
        if not tab_id:
            continue
        suffix = tab_id[len("tab_") :] if tab_id.startswith("tab_") else tab_id
        table_id = f"table_{suffix}"
        if table_id not in tables:
            continue
        covered.add(table_id)
        label = normalize_whitespace(item.get("label") or "") or suffix
        plan.append(TabRef(tab_id=tab_id, label=label, table_id=table_id))

    for table_id in tables:
        if table_id in covered:
            continue
        plan.append(TabRef(tab_id=None, label=table_id, table_id=table_id))

    return plan


def _collect_rows(page: Page, table_id: str, label: str, timeout_ms: int, max_pages: int) -> list[RemoteRecord]:
    if page.locator(f"#{table_id}").count() == 0:
        return []

    collected: list[RemoteRecord] = []
    for _ in range(max_pages):
        for row in page.evaluate(JS_SCRAPE_TABLE, table_id) or []:
            tanggal, jam = _ui_datetime(row.get("tanggal", ""))
            if not tanggal:
                continue
            collected.append(
                RemoteRecord(
                    tanggal=tanggal,
                    jam_mulai=jam,
                    uraian_tugas=normalize_whitespace(row.get("uraian_tugas", "")),
                    keterangan=normalize_whitespace(row.get("keterangan", "")),
                    sumber=label,
                )
            )
        if not page.evaluate(JS_TABLE_HAS_NEXT, table_id):
            break
        page.evaluate(JS_TABLE_CLICK_NEXT, table_id)
        page.wait_for_timeout(OVERLAY_PAUSE_MS)
    return collected


def scrape_table(
    page: Page,
    table_id: str,
    label: str = "",
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    max_pages: int = MAX_PAGES,
) -> list[RemoteRecord]:
    """Sapu satu tabel status, termasuk seluruh halaman paginasi."""

    try:
        page.wait_for_selector(f"#{table_id}", state="attached", timeout=timeout_ms)
    except Exception:
        return []
    return _collect_rows(page, table_id, label or table_id, timeout_ms, max_pages)


def scrape_all_status(
    page: Page,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    max_pages: int = MAX_PAGES,
) -> ScrapeResult:
    """Sapu **seluruh** tab status (Belum diperiksa / Disetujui / Ditolak / lain).

    Rekaman yang sudah disetujui atau ditolak tetap terhitung "sudah ada"
    sehingga tidak diinjeksi ulang (idempotensi lintas status).
    """

    page.goto(TRANSAKSI_URL, wait_until="domcontentloaded", timeout=timeout_ms)
    inventory = page.evaluate(JS_TAB_INVENTORY) or {}
    plan = build_tab_plan(inventory)
    if not plan:
        raise PortalError("tidak ada tabel status yang ditemukan pada halaman transaksi")

    result = ScrapeResult(tabs=plan)
    for tab in plan:
        if tab.tab_id:
            try:
                page.click(f"#{tab.tab_id} a", timeout=5_000)
                page.wait_for_timeout(OVERLAY_PAUSE_MS)
            except Exception:
                pass
        rows = scrape_table(page, tab.table_id, tab.label, timeout_ms, max_pages)
        result.counts[tab.label] = len(rows)
        result.records.extend(rows)
    return result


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


SAVE_PATHS = ("/transaksi/home2/add", "/transaksi/add_pekerjaan_without_file")


def _is_save_response(response) -> bool:
    """Respons simpan portal.

    Portal memakai dua jalur berbeda: ``/transaksi/home2/add`` (dokumen lama) dan
    ``/transaksi/add_pekerjaan_without_file`` (tombol Simpan pada form Tambah Data
    Kinerja saat tanpa lampiran). Keduanya wajib dikenali; bila tidak, submit yang
    sebenarnya **berhasil** akan salah diklasifikasikan gagal (temuan 2026-11-29).
    """

    if response.request.method != "POST":
        return False
    path = response.url.split("?", 1)[0].rstrip("/")
    return path.endswith(SAVE_PATHS)


@dataclass(frozen=True)
class SubmitResult:
    """Hasil satu upaya penyimpanan (belum berarti terverifikasi)."""

    ok: bool
    status_code: int | None
    schema: str
    indicator: str | None
    detail: str = ""

    @property
    def submitted(self) -> bool:
        return self.ok


_FAIL_WORDS = {"error", "fail", "failure", "false", "0", "gagal"}
_OK_WORDS = {"success", "ok", "true", "1", "berhasil"}


def classify_save_response(status_code: int | None, body: str | None) -> SubmitResult:
    """Nilai respons simpan secara terstruktur (murni, dapat diuji tanpa browser).

    Aturan: ``ok`` hanya bila HTTP 200 **dan** tidak ada indikator kegagalan
    eksplisit. Respons non-JSON (HTML) dianggap "diterima, belum terbukti" —
    pembuktian tetap dilakukan lewat sapuan verifikasi.
    """

    if status_code != 200:
        return SubmitResult(False, status_code, "none", None, f"HTTP {status_code}")

    text = (body or "").strip()
    if not text:
        return SubmitResult(True, status_code, "empty", None, "respons kosong")

    try:
        payload = json.loads(text)
    except (ValueError, TypeError):
        return SubmitResult(True, status_code, "html", None, "respons non-JSON")

    if not isinstance(payload, dict):
        return SubmitResult(True, status_code, "json", None, "JSON non-objek")

    for key in ("success", "ok", "status", "result"):
        value = payload.get(key)
        if isinstance(value, bool):
            return SubmitResult(value, status_code, "json", "ok" if value else "fail", f"{key}={value}")
        if isinstance(value, int) and value in (0, 1):
            # Portal SIKERJA menjawab {"status": 1} saat simpan diterima, {"status": 0} saat gagal.
            ok = value == 1
            return SubmitResult(ok, status_code, "json", "ok" if ok else "fail", f"{key}={value}")
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in _FAIL_WORDS:
                return SubmitResult(False, status_code, "json", "fail", f"{key}={value}")
            if lowered in _OK_WORDS:
                return SubmitResult(True, status_code, "json", "ok", f"{key}={value}")

    if payload.get("error"):
        return SubmitResult(False, status_code, "json", "fail", "field error terisi")

    return SubmitResult(True, status_code, "json", None, "JSON tanpa indikator eksplisit")


def submit_record(page: Page, timeout_ms: int = SUBMIT_TIMEOUT_MS) -> SubmitResult:
    """Klik simpan, tunggu respons POST, lalu klasifikasikan hasilnya.

    Catatan: ``ok`` hanya berarti portal **menerima** permintaan. Status akhir
    wajib dibuktikan dengan sapuan verifikasi (:func:`core.verify.verify_injection`).
    """

    try:
        with page.expect_response(_is_save_response, timeout=timeout_ms) as info:
            page.evaluate(JS_CLICK_SAVE)
    except Exception as exc:
        return SubmitResult(False, None, "none", None, f"tidak ada respons simpan: {exc}")

    response = info.value
    try:
        body = response.text()
    except Exception:
        body = None
    return classify_save_response(response.status, body)


def scrape_belum_diperiksa(
    page: Page,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    max_pages: int = MAX_PAGES,
) -> list[RemoteRecord]:
    """Kompatibilitas: sapu hanya tab "Tahap Belum diperiksa".

    Untuk idempotensi lintas status gunakan :func:`scrape_all_status`.
    """

    page.goto(TRANSAKSI_URL, wait_until="domcontentloaded", timeout=timeout_ms)
    try:
        page.click("#tab_belum_diperiksa a")
        page.wait_for_timeout(OVERLAY_PAUSE_MS)
    except Exception:
        pass
    return scrape_table(page, "table_belum_diperiksa", "Tahap Belum diperiksa", timeout_ms, max_pages)

JS_DELETABLE_ROWS = """(tableId) => {
    const rows = [];
    $('#' + tableId + ' tbody tr').each(function () {
        const cells = $(this).find('td');
        if (cells.length < 5) { return; }
        const link = $(this).find('a[onclick*="del"], button[onclick*="del"], a.btn-danger').first();
        rows.push({
            tabel: tableId,
            teks: $(this).text(),
            onclick: link.attr('onclick') || '',
            ada_tombol: link.length > 0
        });
    });
    return rows;
}"""

JS_DELETE_RECORD = """(itemId) => { window.del(itemId); return true; }"""

CONFIRM_SELECTOR = ".swal2-confirm, button:has-text('Yes'), .modal button.btn-success, .confirm"


def scrape_deletable_rows(page: Page, table_id: str, timeout_ms: int = DEFAULT_TIMEOUT_MS) -> list[dict]:
    """Ambil baris tabel beserta tombol hapus (onclick) untuk keperluan audit."""

    try:
        page.wait_for_selector(f"#{table_id}", state="attached", timeout=timeout_ms)
    except Exception:
        return []
    return page.evaluate(JS_DELETABLE_ROWS, table_id) or []


def confirm_delete(page: Page, timeout_ms: int = 5_000) -> bool:
    """Klik tombol konfirmasi dialog SweetAlert bila muncul."""

    try:
        page.locator(CONFIRM_SELECTOR).first.click(timeout=timeout_ms)
        return True
    except Exception:
        return False


def delete_record(page: Page, item_id: str, wait_ms: int = 2_000) -> bool:
    """Hapus satu rekaman lewat ``window.del`` (argumen terparameter, bukan f-string)."""

    if not item_id:
        return False
    page.evaluate(JS_DELETE_RECORD, str(item_id))
    page.wait_for_timeout(min(wait_ms, 2_000))
    confirm_delete(page)
    page.wait_for_timeout(1_000)
    return True
