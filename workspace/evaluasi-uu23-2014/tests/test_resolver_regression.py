"""Regression test resolver TASK-223 (259 record LAMPIRAN_URUSAN aktif + render 776)."""

import copy

FIX1_EXPECTED = {
    "SARM-DAERAH-06-120": "K",
    "SARM-DAERAH-08-148": "D",
    "SARM-DAERAH-08-149": "D",
    "SARM-DAERAH-08-152": "D",
    "SARM-KL-11-007": "AA",
}

CONFLICTS = {
    "SARM-DAERAH-04-027": ("K", "Persampahan"),
    "SARM-DAERAH-06-123": ("BB", "Pengelolaan Daerah Aliran Sungai (DAS)"),
    "SARM-DAERAH-10-017": ("K", "Pembinaan dan pengawasan terhadap izin lingkungan dan izin perlindungan dan pengelolaan lingkungan hidup (PPLH)"),
    "SARM-KL-01-020": ("F", "Sertifikasi dan Akreditasi"),
    "SARM-KL-01-021": ("F", "Sertifikasi dan Akreditasi"),
    "SARM-KL-05-005": ("Y", "Kelautan, Pesisir, dan Pulau-Pulau Kecil"),
    "SARM-KL-05-006": ("Y", "Kelautan, Pesisir, dan Pulau-Pulau Kecil"),
}


def test_diff_gate(snapshots):
    meta = snapshots["meta"]
    assert meta["n_rows"] == 274
    assert meta["n_master"] == 787
    assert meta["n_berubah_tak_disengaja"] == 0
    assert meta["n_violasi_klasifikasi"] == 0
    assert meta["n_kasus_konflik_stabil"] == "7/7"
    assert meta["gate_lulus"] is True
    assert meta["n_tidak_berubah"] + meta["n_berubah_disengaja"] == 274


def test_fix1_tidak_ada_sub_global(snapshots):
    reg = snapshots["reg"]
    assert all(r["resolver_metode"] != "sub-global" for r in reg.values())
    for rid, kode in FIX1_EXPECTED.items():
        assert reg[rid]["resolver_kode"] == kode
        assert reg[rid]["resolver_metode"] == "bidang"


def test_fix2_ambiguitas_eksplisit(gen, ctx):
    bidang_map, canon = ctx["bidang_map"], ctx["canon_norm"]
    for sub in ("Persampahan", "Akreditasi dan Sertifikasi", "Perizinan"):
        rec = {"bidang_urusan": "ZZZ TIDAK DIKENAL", "sub_bidang_urusan": sub}
        kode, metode = gen.resolve_bidang(rec, canon, bidang_map)
        assert (kode, metode) == (None, "AMBIGU"), sub


def test_fix2_global_unik_tetap_bekerja(gen, ctx):
    rec = {"bidang_urusan": "ZZZ TIDAK DIKENAL", "sub_bidang_urusan": "Formasi Arsiparis"}
    kode, metode = gen.resolve_bidang(rec, ctx["canon_norm"], ctx["bidang_map"])
    assert (kode, metode) == ("X", "sub-global")


def test_fix3_multi_sub_tiga_sumber(gen, ctx):
    records = {r["id_usulan"]: r for r in ctx["records"]}
    for rid in ("SARM-DAERAH-10-018", "SARM-DAERAH-10-020", "SARM-DAERAH-14-033"):
        pairs = gen.resolve_multi_sub(records[rid])
        assert len(pairs) >= 2
        assert all(p["sub_urusan"] for p in pairs)

    rec = copy.deepcopy(records["SARM-DAERAH-10-018"])
    rec["sub_urusan_multi"] = [{"bidang_kode": "O", "sub_urusan": "Pelayaran"}]
    assert gen.resolve_multi_sub(rec) == [{"bidang_kode": "O", "sub_urusan": "Pelayaran"}]

    rec2 = {"id_usulan": "SYNTHETIC", "naskah_asli_ref": {
        "bidang_kode": "O", "sub_urusan_list": ["Pelayaran", "Penerbangan"]}}
    assert [p["sub_urusan"] for p in gen.resolve_multi_sub(rec2)] == ["Pelayaran", "Penerbangan"]


def test_fix4_lookup_sub_tidak_lintas_bidang(gen, ctx, snapshots):
    bidang_map = ctx["bidang_map"]
    for rid, row in snapshots["reg"].items():
        if row["sub_nama"] and row["resolver_kode"]:
            norms = {s["norm"] for s in bidang_map[row["resolver_kode"]]["subs"]}
            assert row["sub_norm"] in norms, f"{rid} meminjam sub bidang lain"
    assert snapshots["reg"]["SARM-KL-18-007"]["sub_nama"] is None
    assert snapshots["base"]["SARM-KL-18-007"]["sub_nama"] == "Pemberdayaan Sosial"


def test_kasus_konflik_stabil(snapshots):
    for rid, (kode, sub_nama) in CONFLICTS.items():
        assert snapshots["reg"][rid]["resolver_kode"] == kode, rid
        assert snapshots["reg"][rid]["sub_nama"] == sub_nama, rid


def test_render_zero_entity_loss(rendered):
    _, stats = rendered
    assert stats["total"] == 769
    assert stats["n_batang"] + stats["n_k1"] + stats["n_k2"] + stats["n_k3"] + stats["n_k4"] == 538
    assert stats["n_batang"] == 157
    assert stats["n_lampiran"] == 231
    assert stats["n_k1"] == 75
    assert stats["n_k2"] == 116
    assert stats["n_k3"] == 99
    assert stats["n_k4"] == 91
    assert stats["n_lamp_unmapped"] == 0


def test_render_multi_sub_cells(rendered):
    doc, _ = rendered
    lines = {rid: next((line for line in doc if rid in line), "") for rid in
             ("SARM-DAERAH-10-018", "SARM-DAERAH-10-020", "SARM-DAERAH-14-033")}
    assert "Lalu Lintas dan Angkutan Jalan (LLAJ)" in lines["SARM-DAERAH-10-018"]
    assert "Pelayaran" in lines["SARM-DAERAH-10-018"]
    assert "Penerbangan" in lines["SARM-DAERAH-10-018"]
    assert "Sarana Pertanian" in lines["SARM-DAERAH-10-020"]
    assert "Pengembangan SDM Masyarakat Kelautan dan Perikanan" in lines["SARM-DAERAH-10-020"]
    assert "lintas bidang Y" in lines["SARM-DAERAH-10-020"]
    assert "Mineral dan Batubara" in lines["SARM-DAERAH-14-033"]
    assert "Energi Baru Terbarukan" in lines["SARM-DAERAH-14-033"]
