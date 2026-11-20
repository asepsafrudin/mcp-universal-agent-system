"""Verifikasi deterministik klaim angka turunan dan audit store sesi (v2.1)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

from .catalog import REPORTS_DIR, SlideCatalog, load_catalog

DEFAULT_AUDIT_PATH = REPORTS_DIR / "paparan" / "audit_verifications.json"
SUPPORTED_CLAIM_TYPES = {"delta_points", "delta_pct", "yoy", "sum", "share", "cagr"}


class SessionAuditStore:
    """Penyimpanan audit verification_id berbasis hash agar tidak dapat dikarang LLM."""

    def __init__(self, persist_path: Path | None = None) -> None:
        self.persist_path = persist_path
        self._records: dict[str, dict[str, Any]] = {}
        if self.persist_path and self.persist_path.exists():
            try:
                data = json.loads(self.persist_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._records.update(data)
            except Exception:
                pass

    def register(self, verification_id: str, record: dict[str, Any]) -> None:
        self._records[verification_id] = record
        if self.persist_path:
            self.persist_path.parent.mkdir(parents=True, exist_ok=True)
            self.persist_path.write_text(
                json.dumps(self._records, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

    def is_valid(self, verification_id: str) -> bool:
        rec = self._records.get(verification_id)
        return bool(rec and rec.get("verified") is True)

    def get(self, verification_id: str) -> dict[str, Any] | None:
        return self._records.get(verification_id)

    def all_records(self) -> dict[str, dict[str, Any]]:
        return dict(self._records)


_GLOBAL_AUDIT_STORE = SessionAuditStore()


def get_default_audit_store() -> SessionAuditStore:
    return _GLOBAL_AUDIT_STORE


def _compute_verification_id(series: list[float], claim_type: str, stated: str) -> str:
    canonical = json.dumps(
        {
            "series": [round(float(x), 4) for x in series],
            "type": claim_type.strip().lower(),
            "stated": " ".join(stated.strip().lower().split()),
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:10]
    return f"ver_{digest}"


def _extract_numbers_from_text(text: str) -> list[float]:
    """Ekstrak angka dari teks Bahasa Indonesia (koma desimal) maupun Inggris (titik desimal)."""
    nums: list[float] = []
    # Tangkap angka desimal dengan koma atau titik, mis. 26,5 atau 78.4
    for m in re.finditer(r"(?<![A-Za-z0-9])(-?\d+(?:[.,]\d+)?)", text):
        raw = m.group(1).replace(",", ".")
        try:
            nums.append(float(raw))
        except ValueError:
            continue
    return nums


def _compute_series(claim_type: str, series: list[float]) -> tuple[list[float], str]:
    if not series:
        raise ValueError("Series angka tidak boleh kosong.")

    if claim_type == "sum":
        total = round(sum(series), 2)
        return [total], f"Total penjumlahan deret adalah {total}."

    if len(series) < 2:
        raise ValueError(f"Tipe kalkulasi {claim_type!r} membutuhkan minimal 2 angka pada series.")

    if claim_type == "delta_points":
        deltas = [round(series[i] - series[i - 1], 2) for i in range(1, len(series))]
        if len(deltas) >= 2:
            max_diff = max(deltas) - min(deltas)
            mean_abs = sum(abs(d) for d in deltas) / len(deltas) if any(deltas) else 0.0
            is_steady = mean_abs > 0 and (max_diff / mean_abs) <= 0.15
            pace_note = (
                "laju perubahan relatif konstan (bukan akselerasi eksponensial)."
                if is_steady
                else "laju perubahan bervariasi antar-periode."
            )
        else:
            pace_note = f"selisih tunggal {deltas[0]} poin."
        return deltas, f"Selisih antar-periode: {deltas}; {pace_note}"

    if claim_type == "delta_pct":
        pcts: list[float] = []
        for i in range(1, len(series)):
            prev = series[i - 1]
            if prev == 0:
                raise ValueError("Pembagian dengan nol pada delta_pct.")
            pcts.append(round(((series[i] - prev) / abs(prev)) * 100.0, 2))
        return pcts, f"Persentase perubahan antar-periode: {pcts}%."

    if claim_type == "yoy":
        first, last = series[0], series[-1]
        if first == 0:
            raise ValueError("Nilai awal 0 tidak valid untuk kalkulasi yoy.")
        yoy_val = round(((last - first) / abs(first)) * 100.0, 2)
        return [yoy_val], f"Perubahan awal-ke-akhir (YoY/kumulatif): {yoy_val}%."

    if claim_type == "share":
        if len(series) == 2 and series[1] >= series[0] and series[1] > 0:
            share_val = round((series[0] / series[1]) * 100.0, 2)
            return [share_val], f"Porsi {series[0]} terhadap {series[1]} adalah {share_val}%."
        total = sum(series)
        if total <= 0:
            raise ValueError("Total series untuk share harus > 0.")
        shares = [round((x / total) * 100.0, 2) for x in series]
        return shares, f"Distribusi porsi terhadap total ({round(total, 2)}): {shares}%."

    if claim_type == "cagr":
        first, last = series[0], series[-1]
        periods = len(series) - 1
        if first <= 0 or last <= 0 or periods < 1:
            raise ValueError("CAGR membutuhkan nilai awal dan akhir positif.")
        cagr_val = round((((last / first) ** (1.0 / periods)) - 1.0) * 100.0, 2)
        return [cagr_val], f"CAGR selama {periods} periode adalah {cagr_val}%."

    raise ValueError(f"Tipe kalkulasi tidak didukung: {claim_type!r}")


def _validate_stated_claim(
    claim_type: str,
    series: list[float],
    computed: list[float],
    stated: str,
    strong_keywords: list[str],
) -> tuple[bool, str]:
    low = stated.lower()

    # 1. Periksa penyalahgunaan diksi tren kuat / hiperbolis
    used_strong = [kw for kw in strong_keywords if kw in low]
    if used_strong:
        if claim_type == "delta_points" and len(computed) >= 2:
            max_diff = max(computed) - min(computed)
            mean_abs = sum(abs(d) for d in computed) / len(computed) if any(computed) else 0.0
            if mean_abs == 0 or (max_diff / mean_abs) <= 0.15 or computed[-1] <= computed[0]:
                return (
                    False,
                    f"Diksi tren kuat {used_strong} tidak didukung data: selisih {computed} menunjukkan laju relatif konstan/stabil.",
                )
        elif max(abs(x) for x in computed) < 25.0:
            return (
                False,
                f"Diksi tren kuat {used_strong} tidak proporsional dengan besaran nilai terhitung {computed}.",
            )

    # 2. Periksa kecocokan angka yang disebut di dalam `stated` terhadap `computed`
    stated_nums = [abs(x) for x in _extract_numbers_from_text(stated)]
    comp_abs = [abs(x) for x in computed]
    if not stated_nums:
        return False, "Teks klaim (`stated`) harus menyebut angka hasil perhitungan agar dapat diverifikasi."

    # Cek apakah setiap nilai computed (atau rentang min..max computed) terwakili dalam stated_nums
    c_min, c_max = min(comp_abs), max(comp_abs)
    matched_any = False
    for s_val in stated_nums:
        # Cocok langsung dalam toleransi pembulatan +-0.6, atau masuk dalam rentang [floor(c_min), ceil(c_max)]
        if any(abs(s_val - c_val) <= 0.6 for c_val in comp_abs):
            matched_any = True
            break
        if (c_min - 0.6) <= s_val <= (c_max + 0.6):
            matched_any = True
            break

    if not matched_any:
        return (
            False,
            f"Angka pada klaim ({stated_nums}) menyimpang dari hasil perhitungan deterministik ({computed}).",
        )

    return True, "OK"


def verify_numbers(
    claims: list[dict[str, Any]],
    audit_store: SessionAuditStore | None = None,
    catalog: SlideCatalog | None = None,
) -> dict[str, Any]:
    """Hitung dan verifikasi klaim angka turunan secara deterministik, serta terbitkan verification_id."""
    store = audit_store if audit_store is not None else get_default_audit_store()
    cat = catalog or load_catalog()
    strong_keywords = [k.lower() for k in cat.policy_raw.get("strong_trend_keywords", [])]

    results: list[dict[str, Any]] = []
    for item in claims:
        claim_id = str(item.get("claim_id", "c0"))
        claim_type = str(item.get("type", "")).strip().lower()
        raw_series = item.get("series", [])
        stated = str(item.get("stated", "")).strip()

        if claim_type not in SUPPORTED_CLAIM_TYPES:
            results.append(
                {
                    "claim_id": claim_id,
                    "verification_id": None,
                    "verified": False,
                    "computed": [],
                    "note": f"Tipe kalkulasi {claim_type!r} tidak didukung. Gunakan salah satu dari {sorted(SUPPORTED_CLAIM_TYPES)}.",
                }
            )
            continue

        try:
            series = [float(x) for x in raw_series]
            computed, base_note = _compute_series(claim_type, series)
            is_ok, reason = _validate_stated_claim(claim_type, series, computed, stated, strong_keywords)
        except Exception as exc:
            results.append(
                {
                    "claim_id": claim_id,
                    "verification_id": None,
                    "verified": False,
                    "computed": [],
                    "note": f"Gagal memverifikasi klaim: {exc}",
                }
            )
            continue

        ver_id = _compute_verification_id(series, claim_type, stated) if is_ok else None
        final_note = base_note if is_ok else f"{reason} ({base_note})"

        record = {
            "claim_id": claim_id,
            "verification_id": ver_id,
            "verified": is_ok,
            "type": claim_type,
            "series": series,
            "stated": stated,
            "computed": computed,
            "note": final_note,
        }
        if is_ok and ver_id:
            store.register(ver_id, record)

        results.append(
            {
                "claim_id": claim_id,
                "verification_id": ver_id,
                "verified": is_ok,
                "computed": computed,
                "note": final_note,
            }
        )

    return {"results": results}
