"""Rekonstruksi visual (diagram, paparan, tabel, gambar) berbasis VLM Tier-1 dan deteksi OCR lemah."""

from __future__ import annotations

import base64
import io
import logging
import os
from pathlib import Path
from typing import Any

import httpx
from PIL import Image

logger = logging.getLogger("satria_mcp.vision")

_IMAGE_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp"})


def is_image_file(path: Path) -> bool:
    """Periksa apakah berkas merupakan format gambar raster langsung."""
    return path.suffix.lower() in _IMAGE_EXTS


def is_weak_ocr(text: str, min_chars: int = 200, max_single_word_ratio: float = 0.40) -> bool:
    """Deteksi apakah hasil OCR lemah (ciri halaman diagram/bagan/paparan visual)."""
    cleaned = (text or "").strip()
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    if not lines:
        return True
    single_word = sum(1 for ln in lines if len(ln.split()) == 1)
    ratio = single_word / len(lines)
    return len(cleaned) < min_chars or ratio > max_single_word_ratio


def prepare_image_bytes(source: Path | bytes, max_side: int = 1200) -> bytes:
    """Perkecil citra ke sisi maksimum `max_side` px dan konversi ke PNG bytes."""
    img = Image.open(source) if isinstance(source, Path) else Image.open(io.BytesIO(source))
    with img:
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        elif img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[3])
            img = bg
        width, height = img.size
        longest = max(width, height)
        if longest > max_side:
            scale = max_side / float(longest)
            img = img.resize((max(1, int(width * scale)), max(1, int(height * scale))), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        return buf.getvalue()


def render_pdf_page_png(pdf_path: Path, page_num: int, dpi: int = 150, max_side: int = 1200) -> bytes:
    """Render satu halaman PDF (1-based) menjadi PNG bytes ter-downscale."""
    import fitz

    with fitz.open(str(pdf_path)) as doc:
        pix = doc[page_num - 1].get_pixmap(dpi=dpi)
        raw_png = pix.tobytes("png")
    return prepare_image_bytes(raw_png, max_side=max_side)


def page_has_significant_images(page: Any, min_area_ratio: float = 0.04) -> bool:
    """Deteksi apakah halaman PDF memuat gambar/diagram signifikan (area >= 4% halaman)."""
    try:
        page_area = float(page.rect.width * page.rect.height)
        if page_area <= 0:
            return False
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            for rect in page.get_image_rects(xref):
                if (rect.width * rect.height) / page_area >= min_area_ratio:
                    return True
    except Exception:
        return False
    return False


def _load_env_ai(repo_root: Path) -> dict[str, str]:
    """Muat kunci konfigurasi dari os.environ dan fallback ke config/env/.env.ai."""
    env_map: dict[str, str] = {}
    env_file = repo_root / "config" / "env" / ".env.ai"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env_map[k.strip()] = v.strip().strip('"').strip("'")
    for key in ("GEMINI_API_KEY", "OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "OPENROUTER_DEFAULT_MODEL"):
        if os.getenv(key):
            env_map[key] = os.environ[key]
    return env_map


def _build_reconstruction_prompt(mode: str, page_label: str) -> str:
    """Susun prompt rekonstruksi visual sesuai mode dan tipe diagram Mermaid yang paling tepat."""
    mode_focus = {
        "diagram": "Fokus utama: rekonstruksi seluruh diagram/flowchart/bagan menjadi blok kode ```mermaid yang valid.",
        "table": "Fokus utama: rekonstruksi seluruh tabel dan angka pada grafik menjadi Tabel Markdown yang rapi dan lengkap.",
        "verbatim": "Fokus utama: transkripsikan seluruh teks yang terlihat secara verbatim per blok tanpa meringkas.",
    }.get(
        mode,
        "Lakukan rekonstruksi menyeluruh: teks verbatim, tabel Markdown bila ada tabel/data, dan diagram Mermaid bila ada bagan/alur.",
    )
    return (
        f"Anda sedang merekonstruksi objek visual ({page_label}) menjadi versi digital terstruktur dalam Bahasa Indonesia.\n"
        f"{mode_focus}\n\n"
        "Pemetaan tipe visual Mermaid (pilih yang paling sesuai dengan data gambar):\n"
        "- Alur proses/SOP/disposisi/struktur organisasi/hierarki norma -> `flowchart TD` atau `flowchart LR` (gunakan `subgraph` & `classDef` warna semantik bila perlu).\n"
        "- Interaksi antar-instansi/aktor lintas waktu -> `sequenceDiagram`.\n"
        "- Grafik proporsi/persentase atau batang/garis -> `pie` atau `xychart-beta` disertai Tabel Markdown angka presisi.\n"
        "- Relasi entitas/basis data -> `erDiagram`.\n\n"
        "Aturan sintaks wajib:\n"
        "1. Tuliskan judul/konteks halaman apa adanya.\n"
        "2. Transkripsikan teks yang terbaca secara akurat; jika bagian tidak terbaca tulis [tidak terbaca] — JANGAN mengarang angka atau kata.\n"
        "3. Untuk blok ```mermaid: selalu kutip label node `id[\"Teks Label\"]`, tutup semua `subgraph ... end`, jangan gunakan tag `<br>`, dan jaga ringkas (<= 20 node per diagram)."
    )


async def reconstruct_image_with_vlm(
    image_bytes: bytes,
    *,
    repo_root: Path,
    mode: str = "auto",
    page_label: str = "Gambar",
    timeout_seconds: float = 45.0,
) -> dict[str, Any]:
    """Rekonstruksi citra menjadi Markdown/Mermaid/Tabel memakai Tier-1 VLM (Gemini -> OpenRouter)."""
    env_map = _load_env_ai(repo_root)
    b64 = base64.b64encode(image_bytes).decode("ascii")
    prompt = _build_reconstruction_prompt(mode, page_label)

    providers: list[tuple[str, str, str, str]] = []
    if env_map.get("GEMINI_API_KEY"):
        providers.append(
            (
                "gemini_vision",
                env_map["GEMINI_API_KEY"],
                "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                "gemini-2.5-flash",
            )
        )
    if env_map.get("OPENROUTER_API_KEY"):
        base_url = env_map.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
        providers.append(
            (
                "openrouter_vision",
                env_map["OPENROUTER_API_KEY"],
                f"{base_url}/chat/completions",
                "google/gemini-2.5-flash",
            )
        )

    if not providers:
        return {"ok": False, "error": "Kredensial VLM Tier-1 (GEMINI_API_KEY / OPENROUTER_API_KEY) belum tersedia."}

    last_err = "unknown"
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        for provider_name, api_key, endpoint, model_name in providers:
            try:
                resp = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model_name,
                        "temperature": 0.1,
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": prompt},
                                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                                ],
                            }
                        ],
                    },
                )
                if resp.status_code != 200:
                    last_err = f"{provider_name} HTTP {resp.status_code}"
                    continue
                data = resp.json()
                content = (
                    ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                ).strip()
                if content:
                    return {
                        "ok": True,
                        "provider": provider_name,
                        "model": model_name,
                        "markdown": content,
                    }
                last_err = f"{provider_name} mengembalikan konten kosong"
            except Exception as exc:  # noqa: BLE001
                last_err = f"{provider_name} error: {type(exc).__name__}"
                logger.warning("VLM rekonstruksi gagal pada %s: %s", provider_name, exc)

    return {"ok": False, "error": last_err}
