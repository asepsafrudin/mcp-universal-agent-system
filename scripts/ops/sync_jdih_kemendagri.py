"""Sinkronisasi inkremental katalog Produk Hukum JDIH Kemendagri ke storage lokal & nspk_regulasi_master.

Sumber resmi: https://jdih.kemendagri.go.id/api/v1/produk-hukum
Output lokal: storage/admin_data/jdih_kemendagri_state.json (siap dikonsumsi satria-bot)
Opsional (--sync-pg): upsert metadata ke PostgreSQL `nspk_regulasi_master` (:5433).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

JDIH_API_URL = "https://jdih.kemendagri.go.id/api/v1/produk-hukum"
JDIH_BASE_URL = "https://jdih.kemendagri.go.id/produk-hukum"
DEFAULT_STATE_PATH = REPO_ROOT / "storage" / "admin_data" / "jdih_kemendagri_state.json"


def infer_jenis_regulasi(title: str, slug: str) -> str:
    """Menentukan jenis regulasi kanonik dari judul/slug JDIH Kemendagri."""
    hay = f"{title} {slug}".lower()
    if "peraturan menteri" in hay or "permendagri" in hay:
        return "PERMENDAGRI"
    if "keputusan menteri" in hay or "kepmendagri" in hay:
        return "KEPMENDAGRI"
    if "instruksi menteri" in hay or "inmendagri" in hay:
        return "INMENDAGRI"
    if "surat edaran" in hay:
        return "SE_MENDAGRI"
    if "peraturan pemerintah" in hay:
        return "PP"
    if "undang-undang" in hay or re.search(r"\buu\b", hay):
        return "UU"
    return "REGULASI_KEMENDAGRI"


def normalize_jdih_item(item: dict[str, Any]) -> dict[str, Any]:
    """Menormalisasi satu entri JSON API JDIH Kemendagri ke skema kanonik lokal."""
    slug = str(item.get("slug") or "").strip()
    title = str(item.get("title") or "").strip()
    tentang = str(item.get("tentang") or "").strip()
    nomor_raw = str(item.get("nomor") or "").strip()
    nomor = nomor_raw if nomor_raw else f"ID-{item.get('id') or 0}"
    raw_tahun = item.get("tahun")
    try:
        tahun = int(raw_tahun) if raw_tahun is not None else 0
    except (TypeError, ValueError):
        tahun = 0

    status_raw = str(item.get("status_berlaku") or "BERLAKU").upper()
    if "CABUT" in status_raw:
        status_kanonik = "DICABUT"
    elif "UBAH" in status_raw:
        status_kanonik = "DIUBAH"
    else:
        status_kanonik = "BERLAKU"

    url_sumber = f"{JDIH_BASE_URL}/{slug}" if slug else JDIH_BASE_URL
    url_pdf = f"{url_sumber}/download" if slug else None
    judul_lengkap = f"{title} tentang {tentang}".strip() if tentang and tentang.lower() not in title.lower() else title

    return {
        "id": int(item.get("id") or 0),
        "slug": slug,
        "jenis_regulasi": infer_jenis_regulasi(title, slug),
        "nomor": nomor[:100],
        "tahun": tahun,
        "title": title,
        "tentang": tentang,
        "judul": judul_lengkap,
        "subjek": str(item.get("subjek") or "").strip(),
        "status_keberlakuan": status_kanonik,
        "instansi_pemrakarsa": str(item.get("teu_badan") or "Kementerian Dalam Negeri").strip(),
        "tanggal_penetapan": item.get("tanggal_penetapan"),
        "tanggal_pengundangan": item.get("tanggal_pengundangan"),
        "updated_at": str(item.get("updated_at") or ""),
        "url_sumber": url_sumber,
        "url_pdf": url_pdf,
        "sumber_data": "JDIH_KEMENDAGRI_API",
    }


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_state(state_path: Path = DEFAULT_STATE_PATH) -> dict[str, Any]:
    """Memuat berkas state katalog JDIH Kemendagri dari storage."""
    if not state_path.is_file():
        return {"last_updated_at": "", "total_api": 0, "items": {}}
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and isinstance(raw.get("items"), dict):
            return raw
    except (OSError, ValueError):
        pass
    return {"last_updated_at": "", "total_api": 0, "items": {}}


def sync_jdih_catalog(
    *,
    max_pages: int = 3,
    full: bool = False,
    delay_secs: float = 0.0,
    state_path: Path = DEFAULT_STATE_PATH,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Menarik katalog JDIH Kemendagri secara inkremental dan menyimpannya ke storage lokal."""
    state = load_state(state_path)
    items_map: dict[str, dict[str, Any]] = state.get("items", {})
    prev_watermark = "" if full else str(state.get("last_updated_at") or "")
    newest_watermark = str(state.get("last_updated_at") or "")

    added = 0
    updated = 0
    pages_fetched = 0
    total_api = int(state.get("total_api") or 0)

    kwargs: dict[str, Any] = {"timeout": 20.0}
    if transport is not None:
        kwargs["transport"] = transport

    with httpx.Client(**kwargs) as client:
        page = 1
        while True:
            if not full and page > max_pages:
                break

            if delay_secs > 0 and page > 1:
                time.sleep(delay_secs)

            resp = None
            for attempt in range(4):
                try:
                    resp = client.get(JDIH_API_URL, params={"page": page, "per_page": 50})
                except httpx.TransportError:
                    if attempt == 3:
                        raise
                    time.sleep(float(3 * (attempt + 1)))
                    continue
                if resp.status_code != 429:
                    break
                retry_after = resp.headers.get("Retry-After")
                wait_s = float(retry_after) if (retry_after and retry_after.isdigit()) else float(10 * (attempt + 1))
                time.sleep(min(wait_s, 65.0))

            assert resp is not None
            resp.raise_for_status()
            payload = resp.json()
            data_block = payload.get("data") or {}
            rows = data_block.get("data") or []
            total_api = int(data_block.get("total") or total_api)
            last_page = int(data_block.get("last_page") or page)
            pages_fetched += 1

            if not rows:
                break

            hit_watermark = False
            for raw_item in rows:
                norm = normalize_jdih_item(raw_item)
                key = norm["slug"] or str(norm["id"])
                item_updated = norm["updated_at"]

                if item_updated > newest_watermark:
                    newest_watermark = item_updated

                if prev_watermark and item_updated and item_updated <= prev_watermark and key in items_map:
                    hit_watermark = True
                    continue

                if key in items_map:
                    updated += 1
                else:
                    added += 1
                items_map[key] = norm

            if hit_watermark or page >= last_page:
                break
            page += 1

    new_state = {
        "source": JDIH_API_URL,
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "last_updated_at": newest_watermark,
        "total_api": total_api,
        "local_count": len(items_map),
        "items": items_map,
    }
    _atomic_write_json(state_path, new_state)

    return {
        "pages_fetched": pages_fetched,
        "added": added,
        "updated": updated,
        "local_count": len(items_map),
        "total_api": total_api,
        "last_updated_at": newest_watermark,
        "state_path": str(state_path),
    }


def _load_env_files() -> None:
    """Memuat variabel environment dari `config/env/` tanpa hardcode kredensial."""
    env_dir = REPO_ROOT / "config" / "env"
    for fname in (".env.workspace", ".env.core", ".env.ai"):
        fpath = env_dir / fname
        if not fpath.is_file():
            continue
        for raw_line in fpath.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v


def upsert_to_nspk_postgres(items: list[dict[str, Any]]) -> int:
    """Menyinkronkan daftar item ke tabel PostgreSQL `nspk_regulasi_master` (:5433)."""
    import psycopg2

    _load_env_files()
    pg_password = os.getenv("POSTGRES_PASSWORD")
    if not pg_password:
        raise RuntimeError("POSTGRES_PASSWORD tidak ditemukan di config/env/.")

    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        dbname=os.getenv("POSTGRES_DB", "mcp_knowledge"),
        user=os.getenv("POSTGRES_USER", "mcp_user"),
        password=pg_password,
    )
    upserted = 0
    try:
        with conn:
            with conn.cursor() as cur:
                query = """
                    INSERT INTO nspk_regulasi_master (
                        jenis_regulasi, nomor, tahun, judul,
                        instansi_pemrakarsa, status_keberlakuan,
                        url_sumber, url_pdf, ringkasan_nspk, sumber_data
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'JDIH_KEMENDAGRI_API')
                    ON CONFLICT (jenis_regulasi, nomor, tahun) DO UPDATE SET
                        judul = EXCLUDED.judul,
                        instansi_pemrakarsa = COALESCE(EXCLUDED.instansi_pemrakarsa, nspk_regulasi_master.instansi_pemrakarsa),
                        status_keberlakuan = EXCLUDED.status_keberlakuan,
                        url_sumber = COALESCE(EXCLUDED.url_sumber, nspk_regulasi_master.url_sumber),
                        url_pdf = COALESCE(EXCLUDED.url_pdf, nspk_regulasi_master.url_pdf),
                        ringkasan_nspk = COALESCE(EXCLUDED.ringkasan_nspk, nspk_regulasi_master.ringkasan_nspk),
                        updated_at = CURRENT_TIMESTAMP;
                """
                for it in items:
                    if not it.get("tahun"):
                        continue
                    ringkasan = (it.get("tentang") or it.get("judul") or "")[:500]
                    cur.execute(
                        query,
                        (
                            it["jenis_regulasi"],
                            it["nomor"],
                            it["tahun"],
                            it["judul"],
                            it["instansi_pemrakarsa"],
                            it["status_keberlakuan"],
                            it["url_sumber"],
                            it["url_pdf"],
                            ringkasan,
                        ),
                    )
                    upserted += 1
    finally:
        conn.close()
    return upserted


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync katalog JDIH Kemendagri ke storage lokal / PostgreSQL.")
    parser.add_argument("--max-pages", type=int, default=3, help="Batas halaman saat sync inkremental (default: 3).")
    parser.add_argument("--full", action="store_true", help="Tarik seluruh halaman katalog dari awal.")
    parser.add_argument("--delay", type=float, default=0.5, help="Jeda politeness antar-request dalam detik (default: 0.5).")
    parser.add_argument("--sync-pg", action="store_true", help="Upsert hasil ke PostgreSQL nspk_regulasi_master.")
    args = parser.parse_args()

    summary = sync_jdih_catalog(max_pages=args.max_pages, full=args.full, delay_secs=args.delay)
    if args.sync_pg:
        state = load_state()
        summary["pg_upserted"] = upsert_to_nspk_postgres(list(state.get("items", {}).values()))

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
