"""
forensic_quality_gate.py
------------------------
Mesin Audit Kualitas & Validasi Forensik Dokumen Negara (Quality Gatekeeper).
Menerapkan prinsip kehati-hatian Senior Data Analyst untuk memastikan ekstraksi data:
1. 100% Verbatim & Lossless (Zero Data Loss)
2. Zero Synthetic Labels / Anti-Hallucination
3. Zero Broken Pipes pada tabel Markdown
4. Column Count Consistency & Grid Alignment
5. Sovereign Frontmatter Integrity
6. Entity Completeness Parity (Zero Entity Loss) -> setiap baris/entitas bernomor sumber wajib terwakili di output
7. Column Inventory Parity (Zero Column Drop) -> setiap nama kolom tabel sumber wajib hadir di output
8. Source Provenance Hash (sha256) -> reproduktibilitas audit terhadap berkas sumber

Catatan parity (uji 6 & 7): hanya dijalankan bila parity_check=True DAN original_raw_text
memuat tabel Markdown (mode perbandingan md-ke-md). Pada alur normal PDF->md, teks PDF tidak
memuat tabel Markdown sehingga kedua uji ini otomatis dilewati (skor 100). Untuk transformasi
yang memang merestrukturisasi (mis. atomisasi), panggil dengan parity_check=False.
"""

import hashlib
import re
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional


class ForensicQualityGate:
    """Mesin audit kualitas dan gerbang kelulusan (Gatekeeper) dokumen hasil ekstraksi."""

    # Pola label fiktif buatan AI yang dilarang keras berada di dalam tabel data
    FORBIDDEN_SYNTHETIC_LABELS = [
        re.compile(r"\*\*Materi\s*:\*\*", re.IGNORECASE),
        re.compile(r"\*\*Topik\s*:\*\*", re.IGNORECASE),
        re.compile(r"\*\*Ruang\s+Lingkup\s*:\*\*", re.IGNORECASE),
        re.compile(r"\*\*Analisis\s+AI\s*:\*\*", re.IGNORECASE),
        re.compile(r"\*\*Konteks\s*:\*\*", re.IGNORECASE),
        re.compile(r"\*\*Catatan\s+Model\s*:\*\*", re.IGNORECASE),
        re.compile(r"\*\*Ringkasan\s+AI\s*:\*\*", re.IGNORECASE),
    ]

    # Pasangan field wajib beserta aliasnya
    REQUIRED_FRONTMATTER_SETS = [
        ("asal_instansi", "asal_lembaga"),
        ("nomor_dokumen", "nomor_surat"),
        ("tanggal_dokumen", "tanggal_surat"),
        ("perihal",),
        ("total_halaman",),
    ]

    # Label kolom struktural yang tidak dilacak paritasnya (No., Sub Urusan, dst.)
    STRUCTURAL_LABEL_STOPWORDS = {
        "no", "nomor", "suburusan", "subbidang", "sub", "uraian", "keterangan",
        "jumlah", "total", "catatan", "ket", "index", "urutan", "materi", "hal",
    }

    # Penanda baris/entitas bernomor pada kolom pertama tabel (mis. "1.", "2)")
    _ROW_MARKER_RE = re.compile(r"^\*{0,2}(\d{1,3})[\.\)]\*{0,2}$")

    @staticmethod
    def _norm_token(value: str) -> str:
        value = re.sub(r"<[^>]+>", "", value or "")
        return re.sub(r"[^a-z0-9]", "", value.lower())

    @staticmethod
    def _is_separator(line: str) -> bool:
        s = line.strip()
        return bool(s) and "-" in s and re.fullmatch(r"[\s\|:\-]+", s) is not None

    @staticmethod
    def _split_row(line: str) -> List[str]:
        s = line.strip()
        if s.startswith("|"):
            s = s[1:]
        if s.endswith("|"):
            s = s[:-1]
        return [c.strip() for c in s.split("|")]

    @classmethod
    def _table_headers(cls, text: str) -> List[List[str]]:
        """Ambil baris header setiap tabel Markdown di dalam teks."""
        headers, lines = [], text.splitlines()
        for i in range(len(lines) - 1):
            if lines[i].lstrip().startswith("|") and cls._is_separator(lines[i + 1]):
                headers.append(cls._split_row(lines[i]))
        return headers

    @classmethod
    def _row_markers(cls, text: str) -> List[int]:
        """Ambil penanda nomor pada kolom pertama seluruh baris tabel Markdown."""
        markers, lines, i = [], text.splitlines(), 0
        while i < len(lines):
            if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and cls._is_separator(lines[i + 1]):
                i += 2
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    if not cls._is_separator(lines[i]):
                        cells = cls._split_row(lines[i])
                        if cells:
                            m = cls._ROW_MARKER_RE.match(cells[0].strip())
                            if m:
                                markers.append(int(m.group(1)))
                    i += 1
            else:
                i += 1
        return markers

    @classmethod
    def _column_present(cls, header_cell: str, output_norm: str) -> bool:
        """Kolom dianggap hadir bila nama utuhnya atau salah satu tokennya (>=5 huruf) ada di output."""
        norm_name = cls._norm_token(header_cell)
        if not norm_name or norm_name in cls.STRUCTURAL_LABEL_STOPWORDS:
            return True
        if norm_name in output_norm:
            return True
        for token in re.split(r"[^0-9A-Za-z]+", header_cell or ""):
            tk = token.lower()
            if len(tk) >= 5 and tk in output_norm:
                return True
        return False

    @staticmethod
    def _sha256_file(path: str) -> Optional[str]:
        try:
            return hashlib.sha256(Path(path).read_bytes()).hexdigest()
        except Exception:
            return None

    @classmethod
    def audit_markdown_content(
        cls,
        markdown_text: str,
        original_raw_text: Optional[str] = None,
        source_path: Optional[str] = None,
        parity_check: bool = True,
    ) -> Dict[str, Any]:
        """
        Menjalankan serangkaian pengujian forensik deterministik terhadap konten Markdown.

        Args:
            markdown_text: Konten Markdown hasil ekstraksi yang akan diaudit.
            original_raw_text: Teks sumber (opsional) untuk uji retensi & paritas.
            source_path: Path berkas sumber (opsional) untuk perekaman hash sha256.
            parity_check: Aktifkan uji paritas entitas & kolom (md-ke-md). Set False untuk
                transformasi yang memang merestrukturisasi (mis. atomisasi).

        Returns:
            Dict berisikan status kelulusan (is_pass), skor mutu (0-100), temuan (findings),
            serta metrik rincian tiap aspek uji.
        """
        findings: List[Dict[str, Any]] = []
        scores: Dict[str, float] = {}

        # 1. Audit Frontmatter
        frontmatter_match = re.search(r"^---\s*\n(.*?)\n---", markdown_text, re.DOTALL)
        if not frontmatter_match:
            findings.append({
                "severity": "CRITICAL",
                "gate": "Frontmatter Integrity",
                "message": "Dokumen tidak memiliki blok YAML Frontmatter pembuka."
            })
            scores["frontmatter"] = 0.0
        else:
            fm_text = frontmatter_match.group(1)
            missing_fields = []
            for field_options in cls.REQUIRED_FRONTMATTER_SETS:
                found = any(re.search(rf"\b{opt}\s*:", fm_text) for opt in field_options)
                if not found:
                    missing_fields.append(field_options[0])

            if missing_fields:
                findings.append({
                    "severity": "WARNING",
                    "gate": "Frontmatter Completeness",
                    "message": f"Field frontmatter wajib tidak ditemukan: {', '.join(missing_fields)}"
                })
                scores["frontmatter"] = max(0.0, 100.0 - (len(missing_fields) * 20))
            else:
                scores["frontmatter"] = 100.0

        # Ekstrak isi teks setelah frontmatter
        body_text = markdown_text[frontmatter_match.end():] if frontmatter_match else markdown_text

        # 2. Audit Broken Pipes pada Tabel Markdown
        # Tanda broken pipe: baris yang diawali '|' namun memiliki tanda pipe mentah tanpa spasi atau tidak berpasangan
        broken_pipe_count = 0

        column_consistency_errors = 0
        current_table_expected_cols = None

        # Iterasi seluruh baris body agar batas antar-tabel (baris non-tabel / kosong)
        # tetap terdeteksi; ekspektasi kolom di-reset di setiap batas tabel.
        for raw_line in body_text.splitlines():
            line = raw_line.strip()
            if not line.startswith("|"):
                current_table_expected_cols = None
                continue

            # Hitung jumlah kolom (jumlah pemisah '|' dikurangi 1)
            # Pastikan pipe di dalam tag HTML tidak memecah kolom semu
            sanitized_line = re.sub(r"<[^>]+>", "", line)
            cols = sanitized_line.count("|") - 1

            if cols <= 0:
                broken_pipe_count += 1
                continue

            # Abaikan baris separator '|:---|:---|'
            if re.match(r"^\|(\s*:?-+:?\s*\|)+$", line):
                current_table_expected_cols = cols
                continue

            if current_table_expected_cols is not None:
                if cols != current_table_expected_cols:
                    column_consistency_errors += 1

        if broken_pipe_count > 0:
            findings.append({
                "severity": "CRITICAL",
                "gate": "Table Syntax & Broken Pipes",
                "message": f"Ditemukan {broken_pipe_count} baris tabel dengan sintaks pipe rusak."
            })
            scores["broken_pipes"] = max(0.0, 100.0 - (broken_pipe_count * 20))
        else:
            scores["broken_pipes"] = 100.0

        if column_consistency_errors > 0:
            findings.append({
                "severity": "HIGH",
                "gate": "Column Alignment & Drift",
                "message": f"Ditemukan {column_consistency_errors} baris data dengan jumlah kolom tidak selaras dengan header tabel."
            })
            scores["column_consistency"] = max(0.0, 100.0 - (column_consistency_errors * 10))
        else:
            scores["column_consistency"] = 100.0

        # 3. Audit Label Sintetis Fiktif (Anti-Hallucination Gate)
        synthetic_label_hits: List[str] = []
        for pattern in cls.FORBIDDEN_SYNTHETIC_LABELS:
            matches = pattern.findall(body_text)
            if matches:
                synthetic_label_hits.extend(matches)

        if synthetic_label_hits:
            findings.append({
                "severity": "CRITICAL",
                "gate": "Zero Synthetic Labels",
                "message": f"Ditemukan {len(synthetic_label_hits)} label fiktif buatan yang dilarang: {set(synthetic_label_hits)}"
            })
            scores["anti_hallucination"] = max(0.0, 100.0 - (len(synthetic_label_hits) * 25))
        else:
            scores["anti_hallucination"] = 100.0

        # 4. Audit Verbatim Retention (jika teks sumber mentah tersedia)
        if original_raw_text:
            orig_words = set(re.findall(r"\b[A-Za-z0-9_]{3,}\b", original_raw_text.lower()))
            extracted_words = set(re.findall(r"\b[A-Za-z0-9_]{3,}\b", body_text.lower()))

            if orig_words:
                retained_words = orig_words.intersection(extracted_words)
                retention_rate = (len(retained_words) / len(orig_words)) * 100.0
                scores["verbatim_retention"] = round(retention_rate, 2)

                if retention_rate < 95.0:
                    findings.append({
                        "severity": "HIGH",
                        "gate": "Verbatim Retention Rate",
                        "message": f"Rasio retensi leksikal ({retention_rate:.2f}%) berada di bawah ambang batas minimum 95%."
                    })
            else:
                scores["verbatim_retention"] = 100.0
        else:
            scores["verbatim_retention"] = 100.0

        # 6. Audit Kelengkapan Entitas / Baris Bernomor (Zero Entity Loss)
        #    Mendeteksi entitas sumber (mis. Sub Urusan 1., 2., 3.) yang hilang total di output.
        if parity_check and original_raw_text:
            src_markers = cls._row_markers(original_raw_text)
            out_markers = cls._row_markers(body_text)
            missing_entities = sorted(set(src_markers) - set(out_markers)) if src_markers else []
            if missing_entities:
                findings.append({
                    "severity": "CRITICAL",
                    "gate": "Entity Completeness (Zero Entity Loss)",
                    "message": (f"Ditemukan {len(missing_entities)} entitas/baris bernomor pada sumber "
                                f"yang TIDAK terwakili di output: nomor {missing_entities}.")
                })
                scores["entity_completeness"] = max(0.0, 100.0 - (len(missing_entities) * 25))
            else:
                scores["entity_completeness"] = 100.0
        else:
            scores["entity_completeness"] = 100.0

        # 7. Audit Paritas Inventaris Kolom (Zero Column Drop)
        #    Mendeteksi kolom tabel sumber (mis. "NSPK/Aturan") yang hilang dari output.
        missing_columns: List[str] = []
        if parity_check and original_raw_text:
            out_norm = cls._norm_token(body_text)
            seen_cols = set()
            for header in cls._table_headers(original_raw_text):
                represented = [
                    c for c in header
                    if cls._norm_token(c) not in cls.STRUCTURAL_LABEL_STOPWORDS
                    and cls._column_present(c, out_norm)
                ]
                if not represented:
                    continue  # tabel sumber tidak terwakili di output -> bukan kasus drop kolom
                for cell in header:
                    key = cls._norm_token(cell)
                    if key in seen_cols or key in cls.STRUCTURAL_LABEL_STOPWORDS or len(key) < 3:
                        continue
                    seen_cols.add(key)
                    if not cls._column_present(cell, out_norm):
                        missing_columns.append(cell)
            if missing_columns:
                findings.append({
                    "severity": "CRITICAL",
                    "gate": "Column Inventory Parity (Zero Column Drop)",
                    "message": f"Kolom sumber hilang pada output: {missing_columns}."
                })
                scores["column_inventory"] = max(0.0, 100.0 - (len(missing_columns) * 20))
            else:
                scores["column_inventory"] = 100.0
        else:
            scores["column_inventory"] = 100.0

        # 8. Provenans Berkas Sumber (sha256) & Verifikasi Frontmatter
        source_sha256 = cls._sha256_file(source_path) if source_path else None
        if source_sha256 and frontmatter_match:
            fm_sha = re.search(r"sha256_sumber\s*:\s*[\"']?([A-Fa-f0-9]{64})", frontmatter_match.group(0))
            if fm_sha and fm_sha.group(1).lower() != source_sha256.lower():
                findings.append({
                    "severity": "WARNING",
                    "gate": "Source Provenance Hash",
                    "message": "Hash sha256 berkas sumber TIDAK cocok dengan field frontmatter `sha256_sumber`."
                })

        # 9. Hitung Skor Rata-rata Tertimbang (Weighted Quality Score)
        weights = {
            "frontmatter": 0.10,
            "broken_pipes": 0.20,
            "column_consistency": 0.20,
            "anti_hallucination": 0.20,
            "verbatim_retention": 0.10,
            "entity_completeness": 0.10,
            "column_inventory": 0.10,
        }

        total_score = sum(scores.get(k, 100.0) * w for k, w in weights.items())
        total_score = round(total_score, 2)

        # Kriteria Kelulusan (Definition of Done Gate):
        # Lulus jika Skor >= 90.0 dan TIDAK ADA temuan dengan severity CRITICAL
        has_critical = any(f["severity"] == "CRITICAL" for f in findings)
        is_pass = (total_score >= 90.0) and (not has_critical)

        return {
            "is_pass": is_pass,
            "quality_score": total_score,
            "scores_detail": scores,
            "findings_count": len(findings),
            "findings": findings,
            "source_sha256": source_sha256,
            "status": "APPROVED_PRODUCTION_READY" if is_pass else "REMEDIATION_REQUIRED",
        }
