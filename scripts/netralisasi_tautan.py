#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""netralisasi_tautan.py — kebijakan netralisasi tautan HTML publik (TASK-272).

Modul bersama untuk:
  - scripts/render_matriks_html.py (render matriks terbit)
  - workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py (kanal /arsip/)
  - workspace/evaluasi-uu23-2014/scripts/apply_netralisasi_tautan_publik.py

Aturan:
  - tautan eksternal (http/https), /review, berkas .md, dan file:// menjadi teks;
  - fragmen NIP diredaksi mengikuti konvensi yang sudah dipakai HTML publik.
"""

from __future__ import annotations

import re

REDAKSI_NIP = "NIP. «NIP/NIK teredaksi»"
KINDS = ("drive", "eksternal", "review", ".md", "file://")

ANCHOR_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.S | re.I)
HREF_RE = re.compile(r"""href\s*=\s*(?P<q>["'])(?P<href>.*?)(?P=q)""", re.S | re.I)
NIP_RE = re.compile(r"NIP\.[ \t]*\d[0-9.\- ]{6,}\d")


def classify(href: str) -> str | None:
    """Kembalikan jenis tautan yang harus dinetralkan, atau None bila dibiarkan."""
    low = href.strip().lower()
    if low.startswith(("https://wa.me/", "http://wa.me/")):
        return None
    if low.startswith(("http://", "https://", "//")):
        return "drive" if "drive.google.com" in low else "eksternal"
    if low.startswith("file://"):
        return "file://"
    if low.startswith("/review"):
        return "review"
    path = low.split("#", 1)[0].split("?", 1)[0]
    if path.endswith(".md"):
        return ".md"
    return None


def neutralize(text: str) -> tuple[str, dict[str, int]]:
    """Ubah tautan terlarang menjadi teks dan redaksi fragmen NIP."""
    counts = dict.fromkeys((*KINDS, "nip"), 0)

    openers = len(re.findall(r"<a\b", text, re.I))
    anchors = list(ANCHOR_RE.finditer(text))
    if openers != len(anchors):
        raise ValueError(
            f"struktur anchor tidak konsisten: {openers} pembuka, {len(anchors)} pasangan"
        )

    def repl_anchor(match: re.Match[str]) -> str:
        attrs, inner = match.group(1), match.group(2)
        href_match = HREF_RE.search(attrs)
        if not href_match:
            return match.group(0)
        if "<a" in inner.lower():
            raise ValueError("anchor bersarang terdeteksi; hentikan")
        kind = classify(href_match.group("href"))
        if kind is None:
            return match.group(0)
        counts[kind] += 1
        return f"<span>{inner}</span>"

    text = ANCHOR_RE.sub(repl_anchor, text)

    def repl_nip(match: re.Match[str]) -> str:
        counts["nip"] += 1
        return REDAKSI_NIP

    text = NIP_RE.sub(repl_nip, text)
    return text, counts


def scan(text: str) -> dict[str, int]:
    """Hitung tautan terlarang dan fragmen NIP pada teks HTML."""
    counts = dict.fromkeys((*KINDS, "nip"), 0)
    for match in ANCHOR_RE.finditer(text):
        href_match = HREF_RE.search(match.group(1))
        if not href_match:
            continue
        kind = classify(href_match.group("href"))
        if kind:
            counts[kind] += 1
    counts["nip"] = len(NIP_RE.findall(text))
    return counts
