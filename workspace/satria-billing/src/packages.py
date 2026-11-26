"""Definisi katalog paket top-up kredit LibreChat & kuota tool Satria MCP."""

from __future__ import annotations

from pydantic import BaseModel


class BillingPackage(BaseModel):
    """Spesifikasi satu paket top-up Ritel."""

    code: str
    name: str
    price_idr: int
    token_credits: int
    granted_tier: str
    ocr_pages_quota: int
    heavy_ops_quota: int
    description: str


RETAIL_PACKAGES: tuple[BillingPackage, ...] = (
    BillingPackage(
        code="hemat",
        name="Paket Hemat",
        price_idr=35000,
        token_credits=1_000_000,
        granted_tier="pro",
        ocr_pages_quota=50,
        heavy_ops_quota=100,
        description=(
            "1.000.000 tokenCredits ($1.00 nilai API) + akses Pro (50 hal OCR, 100 analisis)."
        ),
    ),
    BillingPackage(
        code="analis",
        name="Paket Analis",
        price_idr=99000,
        token_credits=3_000_000,
        granted_tier="pro",
        ocr_pages_quota=250,
        heavy_ops_quota=250,
        description=(
            "3.000.000 tokenCredits ($3.00 nilai API) + akses Pro (250 hal OCR, 250 analisis)."
        ),
    ),
    BillingPackage(
        code="prosumer",
        name="Paket Prosumer",
        price_idr=249000,
        token_credits=8_000_000,
        granted_tier="pro",
        ocr_pages_quota=1000,
        heavy_ops_quota=1000,
        description=(
            "8.000.000 tokenCredits ($8.00 nilai API) + akses Pro (1.000 hal OCR, 1.000 analisis)."
        ),
    ),
)

PACKAGE_BY_CODE: dict[str, BillingPackage] = {p.code: p for p in RETAIL_PACKAGES}
