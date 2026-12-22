"""Unit test untuk jembatan lampiran WhatsApp -> LibreChat (Proposal 19)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
for p in (str(_REPO_ROOT), str(_SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from shared.wa_upload_bridge import mirror_wa_media_to_user_uploads  # noqa: E402

from upstream_bridge import resolve_safe_upload_path  # noqa: E402


def test_mirror_wa_media_and_resolve_latest_cross_channel(tmp_path: Path) -> None:
    wa_src = tmp_path / "incoming" / "surat_masuk.pdf"
    wa_src.parent.mkdir(parents=True)
    wa_src.write_bytes(b"%PDF-1.4 surat dari wa")

    mirrored = mirror_wa_media_to_user_uploads(
        wa_src,
        whatsapp_id="628123456789@s.whatsapp.net",
        repo_root=tmp_path,
        profile_resolver=lambda wa: "canon-asep-01",
    )
    assert mirrored is not None
    assert mirrored.is_file()
    assert "by_user/canon-asep-01" in str(mirrored)

    resolved = resolve_safe_upload_path(
        "latest",
        tmp_path,
        user_id="lc-user-asep",
        canonical_user_id="canon-asep-01",
    )
    assert resolved == mirrored.resolve()


def test_wa_bridge_zero_cross_user_leakage(tmp_path: Path) -> None:
    wa_src_a = tmp_path / "incoming" / "rahasia_a.pdf"
    wa_src_a.parent.mkdir(parents=True)
    wa_src_a.write_bytes(b"%PDF-1.4 rahasia user A")

    mirrored_a = mirror_wa_media_to_user_uploads(
        wa_src_a,
        canonical_user_id="canon-user-a",
        repo_root=tmp_path,
    )
    assert mirrored_a is not None

    with pytest.raises(ValueError, match="Belum ada berkas unggahan"):
        resolve_safe_upload_path(
            "latest",
            tmp_path,
            user_id="lc-user-b",
            canonical_user_id="canon-user-b",
        )


def test_wa_bridge_picks_newest_between_librechat_and_wa(tmp_path: Path) -> None:
    lc_dir = tmp_path / "storage" / "librechat" / "uploads" / "lc-user-1"
    lc_dir.mkdir(parents=True)
    lc_file = lc_dir / "lama_lc.pdf"
    lc_file.write_bytes(b"%PDF-1.4 lc")
    os.utime(lc_file, (1000, 1000))

    wa_src = tmp_path / "incoming" / "baru_wa.pdf"
    wa_src.parent.mkdir(parents=True)
    wa_src.write_bytes(b"%PDF-1.4 wa")
    mirrored = mirror_wa_media_to_user_uploads(
        wa_src,
        canonical_user_id="canon-1",
        repo_root=tmp_path,
    )
    assert mirrored is not None
    os.utime(mirrored, (2000, 2000))

    resolved = resolve_safe_upload_path(
        "latest",
        tmp_path,
        user_id="lc-user-1",
        canonical_user_id="canon-1",
    )
    assert resolved == mirrored.resolve()


def test_wa_bridge_rejects_unsupported_extension(tmp_path: Path) -> None:
    exe_file = tmp_path / "malware.exe"
    exe_file.write_bytes(b"MZ")
    assert (
        mirror_wa_media_to_user_uploads(
            exe_file,
            canonical_user_id="canon-1",
            repo_root=tmp_path,
        )
        is None
    )
