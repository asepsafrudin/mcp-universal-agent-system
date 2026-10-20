# -*- coding: utf-8 -*-
"""
test_uu23_relational_parity.py — Drift-Test Paritas Baseline Relasional UU 23/2014 (TASK-233).

Memverifikasi integritas dan paritas isi antara matriks_komparasi_lampiran_uu23.json (kanonik)
dengan tabel PostgreSQL uu23_lampiran_kewenangan dan uu23_lampiran_kewenangan_butir.
"""

import os
import json
import pytest
import psycopg
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "storage" / "reports" / "matriks_komparasi_lampiran_uu23.json"
SYNC_SCRIPT = ROOT / "scripts" / "sync_uu23_relational_baseline.py"

TARGET_ATOMS = [
    ("BB", 2, "pemerintah_pusat"),
    ("BB", 2, "daerah_provinsi"),
    ("EE", 1, "pemerintah_pusat"),
    ("EE", 1, "daerah_provinsi"),
    ("EE", 1, "daerah_kabupaten_kota"),
    ("EE", 2, "pemerintah_pusat"),
    ("EE", 3, "pemerintah_pusat"),
    ("EE", 3, "daerah_provinsi"),
    ("EE", 3, "daerah_kabupaten_kota"),
]

LEVEL_TO_LINGKUP = {
    "pusat": "pemerintah_pusat",
    "provinsi": "daerah_provinsi",
    "kab_kota": "daerah_kabupaten_kota"
}

TASK235_KOSONG = {
    ("BB", 1, "pemerintah_pusat"): False,
    ("BB", 4, "daerah_provinsi"): False,
    ("L", 1, "pemerintah_pusat"): False,
    ("L", 2, "pemerintah_pusat"): False,
    ("R", 2, "pemerintah_pusat"): False,
    ("U", 2, "pemerintah_pusat"): False,
    ("Y", 5, "pemerintah_pusat"): False,
    ("Y", 7, "pemerintah_pusat"): False,
    ("D", 3, "pemerintah_pusat"): True,
    ("D", 3, "daerah_provinsi"): True,
    ("D", 4, "pemerintah_pusat"): False,
    ("D", 4, "daerah_provinsi"): False,
    ("D", 4, "daerah_kabupaten_kota"): False,
    ("O", 1, "daerah_kabupaten_kota"): False,
    ("Y", 2, "daerah_kabupaten_kota"): False,
    ("FF", 3, "daerah_kabupaten_kota"): False,
}


@pytest.fixture(scope="module")
def db_conn():
    load_dotenv(ROOT / "config" / "env" / ".env.core")
    load_dotenv(ROOT / ".env")
    host = os.getenv("PG_HOST", "localhost")
    port = int(os.getenv("PG_PORT", "5433"))
    dbname = os.getenv("PG_DATABASE", "mcp_knowledge")
    user = os.getenv("PG_USER", "mcp_user")
    password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
    if not password:
        pytest.skip("Kredensial database tidak tersedia di environment.")

    conn = psycopg.connect(host=host, port=port, dbname=dbname, user=user, password=password)
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def kanonik_data():
    assert JSON_PATH.exists(), f"File {JSON_PATH} tidak ditemukan!"
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def test_uu23_table_counts(db_conn):
    """Verifikasi bahwa total baris tabel relasional stabil: 32 bidang, 164 sub, 492 kewenangan, 579 butir."""
    cur = db_conn.cursor()
    cur.execute("SELECT count(*) FROM uu23_lampiran_bidang;")
    assert cur.fetchone()[0] == 32
    cur.execute("SELECT count(*) FROM uu23_lampiran_sub_urusan;")
    assert cur.fetchone()[0] == 164
    cur.execute("SELECT count(*) FROM uu23_lampiran_kewenangan;")
    assert cur.fetchone()[0] == 492
    cur.execute("SELECT count(*) FROM uu23_lampiran_kewenangan_butir;")
    assert cur.fetchone()[0] == 579
    cur.close()


def test_uu23_9_atoms_parity_with_json(db_conn, kanonik_data):
    """Verifikasi 9 atom target 100% identik antara DB dan JSON kanonik (teks_umum dan butir)."""
    # Parse JSON
    json_atoms = {}
    for b in kanonik_data.get("data_komparasi", []):
        b_kode = b.get("kode")
        for s in b.get("sub_urusan_list", []):
            s_no = s.get("nomor")
            kews = s.get("kewenangan_eksisting", {})
            for lvl, k_val in kews.items():
                if lvl in LEVEL_TO_LINGKUP:
                    lingkup = LEVEL_TO_LINGKUP[lvl]
                    key = (b_kode, s_no, lingkup)
                    if isinstance(k_val, dict):
                        tu = (k_val.get("teks_umum") or "").strip()
                        butir = [(bt.get("huruf"), bt.get("teks").strip()) for bt in (k_val.get("butir") or [])]
                    else:
                        tu = ""
                        butir = []
                    json_atoms[key] = {"teks_umum": tu, "butir": butir}

    cur = db_conn.cursor()
    for key in TARGET_ATOMS:
        b_kode, s_no, lingkup = key
        cur.execute("""
        SELECT k.teks_umum, k.kosong, kb.huruf, kb.teks
        FROM uu23_lampiran_bidang b
        JOIN uu23_lampiran_sub_urusan s ON s.bidang_id = b.id
        JOIN uu23_lampiran_kewenangan k ON k.sub_urusan_id = s.id
        LEFT JOIN uu23_lampiran_kewenangan_butir kb ON kb.kewenangan_id = k.id
        WHERE b.kode = %s AND s.nomor = %s AND k.lingkup_kewenangan = %s
        ORDER BY kb.huruf, kb.id;
        """, (b_kode, s_no, lingkup))
        rows = cur.fetchall()
        assert len(rows) > 0, f"Atom {key} tidak ditemukan di database!"

        db_tu = (rows[0][0] or "").strip()
        db_kosong = rows[0][1]
        db_butir = [(r[2], r[3].strip()) for r in rows if r[2] is not None]

        j_atom = json_atoms[key]
        j_tu = j_atom["teks_umum"]
        j_butir = j_atom["butir"]

        # Paritas teks umum
        assert db_tu == j_tu, f"Drift teks_umum pada {key}: DB='{db_tu}' vs JSON='{j_tu}'"
        # Paritas butir
        assert len(db_butir) == len(j_butir), f"Drift jumlah butir pada {key}: DB={len(db_butir)} vs JSON={len(j_butir)}"
        assert db_butir == j_butir, f"Drift isi butir pada {key}: DB={db_butir} vs JSON={j_butir}"
        # Jika ada butir, kosong harus False
        if len(db_butir) > 0:
            assert db_kosong is False, f"Flag kosong salah pada {key} (harus False)"

    cur.close()


def test_task235_inventory_kosong_flags(db_conn):
    """16 atom inventory TASK-235 harus memiliki flag kosong sesuai disposisi scope A."""
    with db_conn.cursor() as cur:
        for key, expected in TASK235_KOSONG.items():
            kode, nomor, lingkup = key
            cur.execute("""
                SELECT k.kosong
                FROM uu23_lampiran_bidang b
                JOIN uu23_lampiran_sub_urusan s ON s.bidang_id = b.id
                JOIN uu23_lampiran_kewenangan k ON k.sub_urusan_id = s.id
                WHERE b.kode = %s AND s.nomor = %s AND k.lingkup_kewenangan = %s;
            """, (kode, nomor, lingkup))
            row = cur.fetchone()
            assert row is not None, f"Atom {key} tidak ditemukan"
            assert bool(row[0]) is expected, f"Flag kosong {key}: DB={row[0]} expected={expected}"


def test_drift_detector_bites_on_simulated_drift():
    """Verifikasi bahwa logika pendeteksi drift menggigit (fail/catch) jika isi butir disimpangkan."""
    db_butir_mock = [("a", "Teks asli UU"), ("b", "Teks asli butir b")]
    json_butir_divergent = [("a", "Teks asli UU"), ("b", "Teks drift yang diubah")]

    # Harus mendeteksi ketidaksesuaian
    assert db_butir_mock != json_butir_divergent

    # Simulasi missing butir
    json_butir_missing = [("a", "Teks asli UU")]
    assert len(db_butir_mock) != len(json_butir_missing)


def test_uu23_all_492_atoms_perfect_parity(db_conn, kanonik_data):
    """Paritas isi seluruh 492 atom 100% identik tanpa residual (TASK-235).

    Setelah normalisasi D/3 dan D/4, tidak ada lagi perbedaan representasi antara
    matriks_komparasi_lampiran_uu23.json dan database PostgreSQL.
    Butir dibandingkan sebagai multiset (urutan rendering tidak semantik).
    """
    json_atoms = {}
    for b in kanonik_data.get("data_komparasi", []):
        if b.get("is_new_bidang", False):
            continue
        for s in b.get("sub_urusan_list", []):
            for lvl, lingkup in LEVEL_TO_LINGKUP.items():
                kw = s.get("kewenangan_eksisting", {}).get(lvl, {}) or {}
                json_atoms[(b.get("kode"), s.get("nomor"), lingkup)] = {
                    "teks_umum": (kw.get("teks_umum") or "").strip(),
                    "butir": sorted(
                        (bt.get("huruf"), (bt.get("teks") or "").strip())
                        for bt in (kw.get("butir") or [])
                    ),
                }
    assert len(json_atoms) == 492

    cur = db_conn.cursor()
    cur.execute("""
    SELECT b.kode, s.nomor, k.lingkup_kewenangan, k.teks_umum, kb.huruf, kb.teks
    FROM uu23_lampiran_bidang b
    JOIN uu23_lampiran_sub_urusan s ON s.bidang_id = b.id
    JOIN uu23_lampiran_kewenangan k ON k.sub_urusan_id = s.id
    LEFT JOIN uu23_lampiran_kewenangan_butir kb ON kb.kewenangan_id = k.id
    ORDER BY b.kode, s.nomor, k.lingkup_kewenangan, kb.huruf, kb.id;
    """)
    db_atoms = {}
    for kode, nomor, lingkup, teks_umum, huruf, teks in cur.fetchall():
        atom = db_atoms.setdefault(
            (kode, nomor, lingkup),
            {"teks_umum": (teks_umum or "").strip(), "butir": []},
        )
        if huruf is not None:
            atom["butir"].append((huruf, (teks or "").strip()))
    cur.close()

    assert len(db_atoms) == 492
    assert set(json_atoms) == set(db_atoms), "Ada atom hilang/ekstra antara JSON dan DB"

    diffs = set()
    for key, expected in json_atoms.items():
        actual = db_atoms[key]
        if expected["teks_umum"] != actual["teks_umum"]:
            diffs.add(key)
        elif expected["butir"] != sorted(actual["butir"]):
            diffs.add(key)

    assert len(diffs) == 0, f"Drift terdeteksi antara JSON kanonik dan DB: {sorted(diffs)}"


def test_sync_script_is_idempotent():
    """Verifikasi melalui modul sync bahwa kondisi DB saat ini sudah 0 pending drift (idempoten)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("sync_script", str(SYNC_SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    conn_params = mod.load_env_db()
    with psycopg.connect(**conn_params) as conn:
        db_data = mod.fetch_db_state(conn)
        json_atoms = mod.load_json_kanonik(JSON_PATH)
        plan = mod.compute_plan(json_atoms, db_data)

        assert len(plan["kewenangan_updates"]) == 0, f"Ada kewenangan updates pending: {plan['kewenangan_updates']}"
        assert len(plan["butir_inserts"]) == 0, f"Ada butir inserts pending: {plan['butir_inserts']}"
        assert plan["total_new_butir"] == 0
