from pathlib import Path

import vision_gaps


def test_deep_text_mengambil_konten_dari_output_job():
    payload = [
        {
            "choices": [
                {"index": 0, "message": {"role": "assistant", "content": "Judul: Pokok Bahasan"}},
            ]
        }
    ]
    assert vision_gaps._deep_text(payload).strip() == "Judul: Pokok Bahasan"


def test_deep_text_menggabungkan_beberapa_konten():
    payload = {"output": [{"choices": [{"text": "bagian satu"}]}, {"choices": [{"text": "bagian dua"}]}]}
    hasil = vision_gaps._deep_text(payload)
    assert "bagian satu" in hasil and "bagian dua" in hasil


def test_deep_text_mengabaikan_kunci_bukan_teks():
    assert vision_gaps._deep_text({"tokens": 12, "finish_reason": "stop"}) == ""


def test_vision_quality_menilai_panjang_dan_fragmen():
    assert vision_gaps.vision_quality("")["weak"] is True
    assert vision_gaps.vision_quality("Ok.")["weak"] is True
    deskripsi = "Judul halaman: Pokok Bahasan. Teks terbaca: penataan daerah, kawasan khusus. " * 3
    assert vision_gaps.vision_quality(deskripsi)["weak"] is False
