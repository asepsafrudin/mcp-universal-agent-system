"""Unit test untuk `medsos_catalog` di `services/satria-mcp`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from medsos_catalog import load_ig_official_accounts, suggest_ig_accounts  # noqa: E402


def test_load_and_suggest_ig_accounts(tmp_path: Path) -> None:
    idx = tmp_path / "ig_official_accounts.json"
    idx.write_text(
        json.dumps(
            {
                "records": [
                    {
                        "key": "bumn:pertamina",
                        "domain": "",
                        "tier": "bumn",
                        "label": "PT Pertamina (Persero)",
                        "query": "pertamina",
                        "best_match": {
                            "username": "pertamina",
                            "display_name": "PT Pertamina",
                            "subtitle": "PT Pertamina (Persero) • 1M followers",
                            "verified": True,
                            "profile_url": "https://www.instagram.com/pertamina/",
                        },
                    },
                    {
                        "key": "bi.go.id",
                        "domain": "bi.go.id",
                        "tier": "kl",
                        "label": "Bank Indonesia",
                        "query": "bank indonesia",
                        "best_match": {
                            "username": "bank_indonesia",
                            "display_name": "Bank Indonesia",
                            "subtitle": "Bank Indonesia • 1.2M followers",
                            "verified": True,
                            "profile_url": "https://www.instagram.com/bank_indonesia/",
                        },
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    loaded = load_ig_official_accounts(path=idx)
    assert len(loaded) == 2

    res = suggest_ig_accounts("kebijakan pertamina", path=idx)
    assert len(res) == 1
    assert res[0]["username"] == "pertamina"
    assert res[0]["verified"] is True

    kl_only = suggest_ig_accounts("bank indonesia", tier="kl", path=idx)
    assert len(kl_only) == 1
    assert kl_only[0]["profile_url"] == "https://www.instagram.com/bank_indonesia/"

    missing = suggest_ig_accounts("pertamina", path=tmp_path / "missing.json")
    assert missing == []
