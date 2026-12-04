"""Backend VLM Gemini (Google Generative Language) untuk halaman KK.

Memakai kunci yang sudah tersedia di `config/env/.env.ai` (`GOOGLE_API_KEY`),
tanpa RunPod. Model default `gemini-3.5-flash-lite` karena model 2.5 sudah
pensiun untuk kunci ini.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import httpx

from .ekstraksi import (
    KANONIK_AGAMA,
    KANONIK_GOL_DARAH,
    KANONIK_PEKERJAAN,
    _kanonik,
    bersihkan_nama,
    jenis_kelamin,
    rapi,
    tanggal_iso,
)
from .vlm import PROMPT, _ambil_json

AKAR_REPO = Path(__file__).resolve().parents[3]
JALUR_ENV = AKAR_REPO / "config" / "env" / ".env.ai"
BASIS = "https://generativelanguage.googleapis.com/v1beta/models"
MODEL_BAWAAN = "gemini-3.5-flash-lite"
TIMEOUT = 180

PROMPT_KTP = (
    "Baca e-KTP pada gambar. Balas HANYA JSON valid: "
    '{"nik":"16 digit","nama":"","tempat_lahir":"","tanggal_lahir":"YYYY-MM-DD atau kosong",'
    '"jenis_kelamin":"LAKI-LAKI/PEREMPUAN","golongan_darah":"","alamat":"","rt":"","rw":"",'
    '"desa_kelurahan":"","kecamatan":"","agama":"","status_perkawinan":"","pekerjaan":"",'
    '"kewarganegaraan":"","berlaku_sampai":""} '
    "Salin apa adanya dari gambar; kosongkan bila tidak terbaca; jangan mengarang."
)


def muat_env() -> None:
    if os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"):
        return
    from dotenv import load_dotenv

    load_dotenv(JALUR_ENV)


def kunci() -> str | None:
    muat_env()
    return (
        os.environ.get("GEMINI_VLM_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or os.environ.get("GEMINI_API_KEY")
    )


def tersedia() -> bool:
    return bool(kunci())


def ekstrak(gambar: bytes, prompt: str = PROMPT, model: str | None = None) -> dict:
    api_key = kunci()
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY/GEMINI_API_KEY tidak tersedia")
    model = model or os.environ.get("GEMINI_VLM_MODEL") or MODEL_BAWAAN
    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": "image/jpeg", "data": _base64(gambar)}},
            ],
        }],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 4096},
    }
    respons = httpx.post(
        f"{BASIS}/{model}:generateContent",
        json=payload,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        timeout=TIMEOUT,
    )
    respons.raise_for_status()
    teks = respons.json()["candidates"][0]["content"]["parts"][0]["text"]
    return _ambil_json(teks)


def _base64(data: bytes) -> str:
    import base64

    return base64.b64encode(data).decode()


def ekstrak_ktp(gambar: bytes, model: str | None = None) -> dict:
    return ekstrak(gambar, prompt=PROMPT_KTP, model=model)


def normalisasi_ktp(data: dict) -> dict:
    nik = re.sub(r"\D", "", str(data.get("nik") or ""))
    hasil = {
        "nik": nik if re.fullmatch(r"\d{16}", nik) else None,
        "nama": bersihkan_nama(str(data.get("nama") or "")),
        "tempat_lahir": rapi(str(data.get("tempat_lahir") or "")).upper() or None,
        "tanggal_lahir": tanggal_iso(str(data.get("tanggal_lahir") or "")),
        "jenis_kelamin": jenis_kelamin(str(data.get("jenis_kelamin") or "")),
        "golongan_darah": _kanonik(str(data.get("golongan_darah") or ""), KANONIK_GOL_DARAH, 0.9),
        "alamat": rapi(str(data.get("alamat") or "")) or None,
        "rt": _angka(data.get("rt"), 3),
        "rw": _angka(data.get("rw"), 3),
        "desa_kelurahan": rapi(str(data.get("desa_kelurahan") or "")).upper() or None,
        "kecamatan": rapi(str(data.get("kecamatan") or "")).upper() or None,
        "agama": _kanonik(str(data.get("agama") or ""), KANONIK_AGAMA),
        "status_perkawinan": rapi(str(data.get("status_perkawinan") or "")).upper() or None,
        "pekerjaan": _kanonik(str(data.get("pekerjaan") or ""), KANONIK_PEKERJAAN, 0.8),
        "kewarganegaraan": _kewarganegaraan(data.get("kewarganegaraan")),
        "berlaku_sampai": rapi(str(data.get("berlaku_sampai") or "")).upper() or None,
    }
    inti = ("nik", "nama", "tempat_lahir", "tanggal_lahir", "jenis_kelamin", "alamat")
    skor = sum(1 for k in inti if hasil.get(k)) / len(inti)
    hasil["skor"] = round(skor, 3)
    return {k: v for k, v in hasil.items() if v is not None}


def _angka(nilai, maks_digit: int) -> str | None:
    teks = str(nilai or "").strip()
    cocok = re.findall(rf"(?<!\d)(\d{{1,{maks_digit}}})(?!\d)", teks)
    return cocok[0] if len(cocok) == 1 else (teks if re.fullmatch(rf"\d{{1,{maks_digit}}}", teks) else None)


def _kewarganegaraan(nilai) -> str | None:
    teks = str(nilai or "").upper()
    for kode in ("WNI", "WNA"):
        if kode in teks:
            return kode
    return None
