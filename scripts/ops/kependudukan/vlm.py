"""Ekstraksi KK via VLM RunPod (Qwen2.5-VL) untuk halaman yang gagal OCR lokal.

Endpoint vision memakai API OpenAI-compatible; hasil diminta sebagai JSON lalu
dinormalisasi ke struktur payload yang sama dengan jalur ekstraksi lain.
"""

from __future__ import annotations

import base64
import json
import os
import re
import time
from pathlib import Path

import httpx

from .ekstraksi import (
    KANONIK_AGAMA,
    KANONIK_GOL_DARAH,
    KANONIK_PEKERJAAN,
    KANONIK_PENDIDIKAN,
    _kanonik,
    bersihkan_nama,
    jenis_kelamin,
    rapi,
    tanggal_iso,
)

AKAR_REPO = Path(__file__).resolve().parents[3]
JALUR_ENV = AKAR_REPO / "config" / "env" / ".env.cloud"
PROMPT = (
    "Baca Kartu Keluarga pada gambar. Kembalikan HANYA JSON valid dengan bentuk: "
    '{"nomor_kk":"16 digit","kepala_keluarga":"","alamat":"","rt":"","rw":"",'
    '"desa_kelurahan":"","kecamatan":"","kabupaten_kota":"","provinsi":"","kode_pos":"",'
    '"tanggal_dikeluarkan":"YYYY-MM-DD atau kosong",'
    '"anggota":[{"nama":"","nik":"16 digit","jenis_kelamin":"LAKI-LAKI/PEREMPUAN",'
    '"tempat_lahir":"","tanggal_lahir":"YYYY-MM-DD atau kosong","agama":"","pendidikan":"",'
    '"pekerjaan":"","golongan_darah":"","status_perkawinan":"","status_hubungan":"",'
    '"kewarganegaraan":"","nama_ayah":"","nama_ibu":""}]} '
    "Salin apa adanya dari gambar; jangan mengarang. Kosongkan bila tidak terbaca."
)
KOLOM_HEADER = (
    "kepala_keluarga", "alamat", "rt", "rw", "desa_kelurahan", "kecamatan",
    "kabupaten_kota", "provinsi", "kode_pos", "tanggal_dikeluarkan",
)
INTI_ANGGOTA = ("nama", "nik", "jenis_kelamin", "tempat_lahir", "tanggal_lahir", "agama")


def muat_env() -> None:
    if os.environ.get("RUNPOD_VLLM_API_KEY"):
        return
    from dotenv import load_dotenv

    load_dotenv(JALUR_ENV)


def _kredensial() -> tuple[str, str, str]:
    muat_env()
    return (
        os.environ["RUNPOD_VLLM_VISION_ENDPOINT_ID"],
        os.environ["RUNPOD_VLLM_API_KEY"],
        os.environ.get("RUNPOD_VLLM_MODEL", "qwen/qwen2.5-vl-7b-instruct"),
    )


def health() -> dict:
    endpoint, kunci, _ = _kredensial()
    return httpx.get(
        f"https://api.runpod.ai/v2/{endpoint}/health",
        headers={"Authorization": f"Bearer {kunci}"},
        timeout=30,
    ).json()


def tunggu_siap(batas_detik: int = 480) -> bool:
    mulai = time.time()
    while time.time() - mulai < batas_detik:
        pekerja = health().get("workers") or {}
        if (pekerja.get("ready") or 0) >= 1:
            return True
        time.sleep(15)
    return False


def atur_worker(maks: int, endpoint: str | None = None, nama: str = "vLLM v2.26.0",
                gpu: str = "ADA_80_PRO,AMPERE_80", template: str = "jhx7d340t0") -> bool:
    """Patch workersMax endpoint vision lewat GraphQL (butuh key account-level)."""
    muat_env()
    kunci = os.environ["RUNPOD_VLLM_API_KEY"]
    endpoint = endpoint or os.environ["RUNPOD_VLLM_VISION_ENDPOINT_ID"]
    kueri = (
        'mutation { saveEndpoint(input: { id: "%s", gpuIds: "%s", name: "%s", '
        'templateId: "%s", workersMin: 0, workersMax: %d }) { id workersMin workersMax } }'
        % (endpoint, gpu, nama, template, maks)
    )
    respons = httpx.post(
        "https://api.runpod.io/graphql", params={"api_key": kunci},
        json={"query": kueri}, timeout=60,
    )
    return respons.status_code == 200 and "saveEndpoint" in respons.text


def ekstrak(gambar: bytes, prompt: str = PROMPT) -> dict:
    endpoint, kunci, model = _kredensial()
    payload = {
        "model": model,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {
                    "url": "data:image/jpeg;base64," + base64.b64encode(gambar).decode()
                }},
            ],
        }],
        "temperature": 0,
        "max_tokens": 4096,
    }
    terakhir: Exception | None = None
    for percobaan in range(4):
        try:
            respons = httpx.post(
                f"https://api.runpod.ai/v2/{endpoint}/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {kunci}", "Content-Type": "application/json"},
                json=payload,
                timeout=420,
            )
            if respons.status_code in (502, 503, 504):
                terakhir = RuntimeError(f"gateway {respons.status_code}")
                time.sleep(20)
                continue
            respons.raise_for_status()
            isi = respons.json()["choices"][0]["message"]["content"]
            data = _ambil_json(isi)
            return data
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            terakhir = exc
            time.sleep(10)
    raise ValueError(f"VLM gagal setelah 4 percobaan: {terakhir}")


def _ambil_json(teks: str) -> dict:
    teks = re.sub(r"^```(?:json)?|```$", "", teks.strip(), flags=re.M).strip()
    awal, akhir = teks.find("{"), teks.rfind("}")
    if awal < 0 or akhir <= awal:
        raise ValueError("VLM tidak mengembalikan JSON")
    try:
        return json.loads(teks[awal: akhir + 1])
    except json.JSONDecodeError:
        hasil = _perbaiki_json(teks[awal:])
        if hasil is not None:
            return hasil
        raise ValueError("JSON VLM tidak valid")


def _perbaiki_json(teks: str) -> dict | None:
    """Pulihkan JSON yang terpotong di tengah (umum pada keluaran VLM)."""
    awal = teks.find("{")
    if awal < 0:
        return None
    tubuh = teks[awal:]
    posisi = [i for i, huruf in enumerate(tubuh) if huruf == "}"]
    for i in reversed(posisi[-200:]):
        try:
            return json.loads(tubuh[: i + 1])
        except json.JSONDecodeError:
            continue
    for ekor in ("}]}", "]}", "}", '"]}]}', '"}]}]}'):
        try:
            return json.loads(tubuh.rstrip().rstrip(",") + ekor)
        except json.JSONDecodeError:
            continue
    return None


def normalisasi(data: dict) -> dict:
    hasil: dict = {}
    nomor = re.sub(r"\D", "", str(data.get("nomor_kk") or ""))
    hasil["nomor_kk"] = nomor if re.fullmatch(r"\d{16}", nomor) else None
    for kolom in KOLOM_HEADER:
        nilai = rapi(str(data.get(kolom) or "")).upper()
        hasil[kolom] = nilai or None
    hasil["tanggal_dikeluarkan"] = tanggal_iso(hasil.get("tanggal_dikeluarkan") or "")

    anggota = []
    for urutan, mentah in enumerate(data.get("anggota") or [], start=1):
        nama = bersihkan_nama(str(mentah.get("nama") or ""))
        if not nama:
            continue
        nik = re.sub(r"\D", "", str(mentah.get("nik") or ""))
        entri = {
            "nama": nama,
            "nik": nik if re.fullmatch(r"\d{16}", nik) else None,
            "jenis_kelamin": jenis_kelamin(str(mentah.get("jenis_kelamin") or "")),
            "tempat_lahir": rapi(str(mentah.get("tempat_lahir") or "")).upper() or None,
            "tanggal_lahir": tanggal_iso(str(mentah.get("tanggal_lahir") or "")),
            "agama": _kanonik(str(mentah.get("agama") or ""), KANONIK_AGAMA),
            "pendidikan": _kanonik(str(mentah.get("pendidikan") or ""), KANONIK_PENDIDIKAN, 0.8),
            "pekerjaan": _kanonik(str(mentah.get("pekerjaan") or ""), KANONIK_PEKERJAAN, 0.8),
            "golongan_darah": _kanonik(str(mentah.get("golongan_darah") or ""), KANONIK_GOL_DARAH, 0.9),
            "status_perkawinan": rapi(str(mentah.get("status_perkawinan") or "")).upper() or None,
            "tanggal_perkawinan": tanggal_iso(str(mentah.get("tanggal_perkawinan") or "")),
            "status_hubungan": rapi(str(mentah.get("status_hubungan") or "")).upper() or None,
            "kewarganegaraan": rapi(str(mentah.get("kewarganegaraan") or "")).upper() or None,
            "nama_ayah": bersihkan_nama(str(mentah.get("nama_ayah") or "")),
            "nama_ibu": bersihkan_nama(str(mentah.get("nama_ibu") or "")),
            "urutan": urutan,
        }
        anggota.append(entri)

    hasil["anggota"] = anggota
    inti = len(INTI_ANGGOTA)
    terisi = sum(1 for a in anggota for kunci in INTI_ANGGOTA if a.get(kunci))
    skor_anggota = terisi / (len(anggota) * inti) if anggota else 0.0
    header_core = (
        "kepala_keluarga", "alamat", "desa_kelurahan", "kecamatan",
        "kabupaten_kota", "provinsi",
    )
    skor_header = sum(1 for k in header_core if hasil.get(k)) / len(header_core)
    skor = 0.7 * skor_anggota + 0.3 * skor_header
    if hasil["nomor_kk"]:
        skor = min(1.0, skor + 0.1)
    hasil["skor"] = round(skor, 3)
    return hasil
