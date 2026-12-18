"""
Detector deterministik untuk kualitas teks & anti-AI slop pada domain naskah/laporan.

Modul utilitas murni tanpa ``@register_tool`` dan tanpa efek samping import,
sehingga aman dipakai oleh ``servers.office``, ``servers.legal``, maupun
``servers.orchestrator``.

Fase 1 (docs/09-proposals/31-anti-ai-slop-quality-gate-arsitektur-mcp.md):
- Mendeteksi kebocoran meta-AI ("sebagai model bahasa", "tentu, berikut adalah", dll.)
- Mendeteksi frasa klise/pengisi generik LLM berbahasa Indonesia & Inggris
- Mendeteksi klaim regulasi/kuantitatif tanpa rujukan konkret (ungrounded claims)
- Mendeteksi kepadatan transisi berulang dalam teks pendek
- Menghasilkan skor kualitas (0–100) & temuan terstruktur (advisory, bukan blocker global)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any, Dict, List, Tuple


@dataclass(frozen=True)
class SlopFinding:
    """Satu temuan kualitas teks yang terdeteksi secara deterministik."""

    category: str
    severity: str  # "high" | "medium" | "low"
    message: str
    snippet: str
    suggestion: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SlopReport:
    """Ringkasan hasil evaluasi kualitas teks."""

    quality_score: int
    passed: bool
    word_count: int
    findings: List[SlopFinding] = field(default_factory=list)
    summary: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "quality_score": self.quality_score,
            "passed": self.passed,
            "word_count": self.word_count,
            "findings": [f.to_dict() for f in self.findings],
            "summary": dict(self.summary),
        }


# Kebocoran persona/meta-respons AI yang tidak boleh lolos ke naskah resmi.
_META_AI_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsebagai\s+(?:model\s+bahasa|asisten\s+ai|ai)\b", re.I), "Kebocoran persona AI"),
    (re.compile(r"\bas\s+an\s+ai(?:\s+language\s+model)?\b", re.I), "Kebocoran persona AI (EN)"),
    (re.compile(r"^\s*(?:tentu|baik),?\s+berikut\s+(?:adalah|ini)\b", re.I | re.M), "Pembuka percakapan asisten"),
    (re.compile(r"\bsemoga\s+(?:informasi|penjelasan)\s+ini\s+(?:bermanfaat|membantu)\b", re.I), "Penutup percakapan asisten"),
    (re.compile(r"\bjangan\s+ragu\s+untuk\s+(?:bertanya|menghubungi)\b", re.I), "Penutup percakapan asisten"),
)

# Frasa klise/pengisi generik yang menurunkan kepadatan informasi naskah.
_CLICHE_PATTERNS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bdi\s+era\s+digital\s+yang\s+terus\s+berkembang\b", re.I), "Frasa klise pembuka generik"),
    (re.compile(r"\bdalam\s+lanskap\s+yang\s+terus\s+berubah\b", re.I), "Frasa klise generik"),
    (re.compile(r"\btidak\s+dapat\s+dipungkiri\s+bahwa\b", re.I), "Frasa pengisi normatif"),
    (re.compile(r"\bpenting\s+untuk\s+dicatat\s+bahwa\b", re.I), "Frasa pengisi terjemahan literal"),
    (re.compile(r"\bperlu\s+digarisbawahi\s+bahwa\b", re.I), "Frasa pengisi generik"),
    (re.compile(r"\bmari\s+kita\s+(?:selami|bahas)\s+lebih\s+dalam\b", re.I), "Gaya bahasa blog/populer"),
    (re.compile(r"\bin\s+today'?s\s+fast-paced\s+world\b", re.I), "Frasa klise generik (EN)"),
    (re.compile(r"\bdelve\s+into\b", re.I), "Frasa klise generik (EN)"),
)

# Klaim regulasi generik tanpa penyebutan instrumen hukum yang konkret.
_GENERIC_LEGAL_CLAIM_RE = re.compile(
    r"\b(?:sesuai|berdasarkan|menurut)\s+"
    r"(?:peraturan\s+(?:yang\s+berlaku|perundang-undangan)|"
    r"ketentuan\s+(?:yang\s+berlaku|hukum\s+yang\s+berlaku)|"
    r"undang-undang\s+yang\s+berlaku)\b",
    re.I,
)

# Penanda rujukan hukum/dokumen yang konkret pada kalimat yang sama.
_CONCRETE_CITATION_RE = re.compile(
    r"\b(?:"
    r"(?:UU|PP|Perpres|Permendagri|Permen|Kepmendagri|Perda|Perkada|SE|Surat\s+Edaran)\s*"
    r"(?:No\.?|Nomor)?\s*\d+"
    r"|Pasal\s+\d+"
    r"|Tahun\s+(?:19|20)\d{2}"
    r")\b",
    re.I,
)

_TRANSITION_WORDS_RE = re.compile(
    r"\b(?:selain\s+itu|lebih\s+lanjut|oleh\s+karena\s+itu|di\s+sisi\s+lain|dengan\s+demikian)\b",
    re.I,
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")

_PENALTY_BY_SEVERITY = {
    "high": 30,
    "medium": 12,
    "low": 6,
}


def _excerpt(text: str, start: int, end: int, radius: int = 24) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    snippet = text[left:right].strip().replace("\n", " ")
    if left > 0:
        snippet = "..." + snippet
    if right < len(text):
        snippet = snippet + "..."
    return snippet


def analyze_text_quality(
    text: str,
    *,
    min_score: int = 70,
    strict_grounding: bool = True,
) -> SlopReport:
    """
    Analisis kualitas teks secara deterministik untuk mendeteksi indikasi AI slop.

    Args:
        text: Teks naskah, laporan, atau draf narasi yang akan diperiksa.
        min_score: Ambang batas skor minimum untuk status ``passed=True``.
        strict_grounding: Jika True, tandai klaim regulasi generik tanpa sitasi konkret.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        finding = SlopFinding(
            category="empty_input",
            severity="high",
            message="Teks kosong atau hanya berisi spasi.",
            snippet="",
            suggestion="Sediakan konten naskah yang lengkap sebelum validasi.",
        )
        return SlopReport(
            quality_score=0,
            passed=False,
            word_count=0,
            findings=[finding],
            summary={"empty_input": 1},
        )

    words = re.findall(r"\S+", cleaned)
    word_count = len(words)
    findings: List[SlopFinding] = []

    for pattern, label in _META_AI_PATTERNS:
        for match in pattern.finditer(cleaned):
            findings.append(
                SlopFinding(
                    category="meta_ai_leak",
                    severity="high",
                    message=f"{label}: '{match.group(0)}' terdeteksi di dalam naskah.",
                    snippet=_excerpt(cleaned, match.start(), match.end()),
                    suggestion="Hapus frasa meta-percakapan AI dan langsung sajikan substansi naskah.",
                )
            )

    for pattern, label in _CLICHE_PATTERNS:
        for match in pattern.finditer(cleaned):
            findings.append(
                SlopFinding(
                    category="cliche_filler",
                    severity="medium",
                    message=f"{label}: '{match.group(0)}'.",
                    snippet=_excerpt(cleaned, match.start(), match.end()),
                    suggestion="Ganti dengan kalimat faktual, ringkas, dan spesifik sesuai konteks.",
                )
            )

    if strict_grounding:
        for sentence in _SENTENCE_SPLIT_RE.split(cleaned):
            s = sentence.strip()
            if not s:
                continue
            claim = _GENERIC_LEGAL_CLAIM_RE.search(s)
            if claim and not _CONCRETE_CITATION_RE.search(s):
                findings.append(
                    SlopFinding(
                        category="ungrounded_claim",
                        severity="medium",
                        message=f"Klaim regulasi generik tanpa nomor/pasal rujukan: '{claim.group(0)}'.",
                        snippet=s[:160] + ("..." if len(s) > 160 else ""),
                        suggestion="Sebutkan nama peraturan, nomor, tahun, atau pasal secara eksplisit.",
                    )
                )

    transitions = _TRANSITION_WORDS_RE.findall(cleaned)
    if word_count > 0 and len(transitions) >= 3:
        density = len(transitions) / max(word_count / 100.0, 1.0)
        if density > 3.0:
            findings.append(
                SlopFinding(
                    category="repetition_filler",
                    severity="low",
                    message=(
                        f"Kepadatan kata transisi klise tinggi ({len(transitions)} kemunculan "
                        f"dalam {word_count} kata)."
                    ),
                    snippet=", ".join(transitions[:5]),
                    suggestion="Variasikan struktur kalimat atau gunakan poin bernomor yang lebih lugas.",
                )
            )

    penalty = sum(_PENALTY_BY_SEVERITY.get(f.severity, 6) for f in findings)
    score = max(0, 100 - penalty)
    has_high = any(f.severity == "high" for f in findings)
    passed = (score >= min_score) and (not has_high)

    summary: Dict[str, int] = {}
    for f in findings:
        summary[f.category] = summary.get(f.category, 0) + 1

    return SlopReport(
        quality_score=score,
        passed=passed,
        word_count=word_count,
        findings=findings,
        summary=summary,
    )


_HTML_SLOP_PATTERNS: Tuple[Tuple[re.Pattern[str], str, str], ...] = (
    (
        re.compile(r"linear-gradient\s*\([^)]*(?:#1e3a8a|#1e293b|#0f172a|#3b82f6)[^)]*\)", re.I),
        "Header gradien gelap generik LLM",
        "Gunakan latar belakang datar bersih dan tipografi editorial berhierarki.",
    ),
    (
        re.compile(r"\.(?:stats-grid|stat-card|badge-dept)\b", re.I),
        "Komponen kartu statistik/pill kosmetik generik",
        "Sajikan ringkasan angka langsung dalam tabel ringkas atau poin terstruktur.",
    ),
    (
        re.compile(r":::artifact\{[^}]+\}\s*\n\s*`{3,4}", re.I),
        "Pagar kode Markdown membungkus isi :::artifact",
        "Tulis kode HTML/Mermaid mentah langsung di dalam blok :::artifact tanpa ```/````.",
    ),
)


def analyze_html_artifact_quality(raw: str, *, min_score: int = 75) -> SlopReport:
    """Evaluasi kualitas teks sekaligus deteksi pola visual AI slop pada artifact HTML/Canvas."""
    cleaned_raw = (raw or "").strip()
    if not cleaned_raw:
        return analyze_text_quality("", min_score=min_score)

    body = re.sub(r"<style\b[^>]*>.*?</style>", " ", cleaned_raw, flags=re.I | re.S)
    body = re.sub(r"<script\b[^>]*>.*?</script>", " ", body, flags=re.I | re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    body = re.sub(r"\s+", " ", body).strip()

    text_report = analyze_text_quality(body, strict_grounding=False, min_score=min_score)
    findings: List[SlopFinding] = list(text_report.findings)

    for pattern, label, suggestion in _HTML_SLOP_PATTERNS:
        match = pattern.search(cleaned_raw)
        if match:
            findings.append(
                SlopFinding(
                    category="html_visual_slop",
                    severity="medium",
                    message=f"{label}: '{match.group(0)[:60]}'.",
                    snippet=_excerpt(cleaned_raw, match.start(), match.end()),
                    suggestion=suggestion,
                )
            )

    penalty = sum(_PENALTY_BY_SEVERITY.get(f.severity, 6) for f in findings)
    score = max(0, 100 - penalty)
    has_high = any(f.severity == "high" for f in findings)
    passed = (score >= min_score) and (not has_high)

    summary: Dict[str, int] = {}
    for f in findings:
        summary[f.category] = summary.get(f.category, 0) + 1

    return SlopReport(
        quality_score=score,
        passed=passed,
        word_count=text_report.word_count,
        findings=findings,
        summary=summary,
    )
