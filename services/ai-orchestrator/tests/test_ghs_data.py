"""Tes ghs_data: iuran dari DB, peran admin berbasis tabel, pengumuman, dan tool list Hasanah."""
import sqlite3
import pytest
import ghs_data


@pytest.fixture()
def db(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    c = sqlite3.connect(path)
    c.executescript("""
    CREATE TABLE users(id INTEGER PRIMARY KEY, no_hp TEXT, nama_lengkap TEXT, status_akun TEXT);
    CREATE TABLE roles(id INTEGER PRIMARY KEY, name TEXT);
    CREATE TABLE user_roles(id INTEGER PRIMARY KEY, user_id INT, role_id INT, berlaku_mulai TEXT, berlaku_sampai TEXT);
    CREATE TABLE rumah_unit(id INTEGER PRIMARY KEY, blok_huruf TEXT, blok_nomor INT, nomor_rumah TEXT);
    CREATE TABLE user_rumah(id INTEGER PRIMARY KEY, user_id INT, rumah_unit_id INT, is_primary_billing INT);
    CREATE TABLE warga(id INTEGER PRIMARY KEY, nama TEXT, no_hp TEXT, blok TEXT, blok_huruf TEXT, blok_nomor INT);
    CREATE TABLE iuran_bulanan(id INTEGER PRIMARY KEY, periode_kode TEXT, status TEXT, nominal_kewajiban REAL, nominal_bayar REAL, rumah_unit_id INT);
    CREATE TABLE pengaturan_sistem(key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_by TEXT);
    INSERT INTO roles VALUES (1,'pengurus'),(2,'warga');
    INSERT INTO users VALUES (1,'6281111','Pak Pengurus','aktif'),(2,'6282222','Bu Marta','aktif'),(3,'6283333','Pak Nonaktif','belum_diklaim');
    INSERT INTO user_roles VALUES (1,1,1,NULL,NULL),(2,2,2,NULL,NULL),(3,3,1,NULL,NULL);
    INSERT INTO rumah_unit VALUES (1,'A',2,'A-2'),(2,'B',5,'B-5');
    INSERT INTO user_rumah VALUES (1,1,1,1),(2,2,2,1);
    INSERT INTO warga VALUES (1,'Pak Pengurus','6281111','A-2','A',2),(2,'Bu Marta','6282222','B-5','B',5);
    INSERT INTO iuran_bulanan VALUES (1,'2026-11','Belum Bayar',70000,0,1),(2,'2026-11','Lunas',70000,70000,2);
    """)
    c.commit(); c.close()
    monkeypatch.setenv("GHS_DB_PATH", str(path))
    return path


def test_admin_dari_tabel_bukan_nama(db):
    assert ghs_data.is_ghs_admin("6281111@s.whatsapp.net") is True
    assert ghs_data.is_ghs_admin("6282222:9@s.whatsapp.net") is False   # "Bu Marta" mengandung 'rt'
    assert ghs_data.is_ghs_admin("6283333") is False                    # akun belum diklaim
    assert ghs_data.is_ghs_admin("628999999999") is False               # nomor hardcode lama
    assert ghs_data.is_ghs_admin("") is False


def test_gagal_aman_bila_db_hilang(monkeypatch):
    monkeypatch.setenv("GHS_DB_PATH", "/tmp/tidak-ada.db")
    assert ghs_data.is_ghs_admin("6281111") is False


def test_ringkasan_tanpa_nama_dan_nominal_benar(db):
    out = ghs_data.dues_summary("november_2026")
    assert "Belum Bayar: 1 rumah" in out and "Lunas: 1 rumah" in out
    assert "Rp 70.000" in out and "Pak" not in out and "Bu " not in out


def test_detail_per_rumah_dan_periode_tidak_valid(db):
    assert "A-2: Belum Bayar" in ghs_data.dues_detail("2026-11")
    assert "Iuran Rumah A-2" in ghs_data.dues_detail("2026-11", "A2")
    assert "tidak valid" in ghs_data.dues_summary("bulan_ngawur")


def test_pengumuman_kosong_lalu_tersimpan(db):
    assert "Belum ada pengumuman resmi" in ghs_data.announcements_text()
    assert "tersimpan" in ghs_data.add_announcement("Kerja Bakti", "Minggu 07.00", author="tes")
    assert "Kerja Bakti" in ghs_data.announcements_text()
    assert "wajib" in ghs_data.add_announcement("", "x")


def test_tool_list_hasanah_tanpa_penulis_keuangan(db):
    from submodules.hasanah.tools import get_hasanah_tools
    def names(uid, sender):
        return {getattr(t, "name", getattr(t, "__name__", str(t))) for t in get_hasanah_tools(uid, sender_name=sender)}
    warga = names("6282222@s.whatsapp.net", "Bu Marta RT")   # nama 'rt' tidak boleh jadi admin
    admin = names("6281111@s.whatsapp.net", "Pak Pengurus")
    assert "add_ghs_announcement" not in warga and "get_ghs_dues_detail" not in warga
    assert "add_ghs_announcement" in admin and "get_ghs_dues_detail" in admin
    for n in (warga, admin):
        assert "update_ghs_dues" not in n and "update_ghs_ronda" not in n and "sync_ghs_document" not in n


def test_sinkronisasi_profil_kanonik_dan_pensiun_parser_llm(db):
    import mcp_tools
    import sync_ghs_doc

    items = ghs_data.collect_canonical_ghs_profiles()
    by_phone = {it["phone"]: it for it in items}
    assert "6281111" in by_phone and by_phone["6281111"]["block"] == "A-2"
    assert "pengurus" in by_phone["6281111"]["roles"]

    dry = ghs_data.sync_ghs_profiles_to_rbac(dry_run=True)
    assert "Dry-Run" in dry and "Total profil ber-nomor HP: 3" in dry

    # Tool sync_ghs_document harus menolak dan tidak menulis ghs_info.json
    msg = mcp_tools.sync_ghs_document.invoke({}) if hasattr(mcp_tools.sync_ghs_document, "invoke") else mcp_tools.sync_ghs_document()
    assert "dipensiunkan" in msg.lower()
    with pytest.raises(RuntimeError):
        sync_ghs_doc.parse_ghs_document("dummy")
