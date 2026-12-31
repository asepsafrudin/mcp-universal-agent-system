"""Bangun snapshot metadata produk hukum terstruktur ke storage/datasets/produk_hukum_bangda/metadata_index.json."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC_DIR = _REPO_ROOT / "services/satria-mcp/src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from produk_hukum_index import load_produk_hukum_index  # noqa: E402

_OUT_PATH = _REPO_ROOT / "storage/datasets/produk_hukum_bangda/metadata_index.json"


def main() -> int:
    entries, _ = load_produk_hukum_index()
    entries_2026 = [e for e in entries if e.tahun == "2026"]

    payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_entries": len(entries),
        "total_2026": len(entries_2026),
        "by_tahun": dict(Counter(e.tahun for e in entries)),
        "by_triwulan_2026": dict(Counter(e.triwulan for e in entries_2026)),
        "by_status_2026": dict(Counter(e.status_kelengkapan for e in entries_2026)),
        "by_jenis_2026": dict(Counter(e.jenis_produk for e in entries_2026)),
        "entries": [e.to_dict() for e in entries],
    }

    _OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = _OUT_PATH.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp_path, _OUT_PATH)

    print(
        json.dumps(
            {
                "ok": True,
                "output_path": str(_OUT_PATH),
                "total_entries": payload["total_entries"],
                "total_2026": payload["total_2026"],
                "by_triwulan_2026": payload["by_triwulan_2026"],
                "by_status_2026": payload["by_status_2026"],
                "by_jenis_2026": payload["by_jenis_2026"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
