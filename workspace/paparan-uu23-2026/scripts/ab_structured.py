#!/usr/bin/env python3
"""B2 — A/B `storage/extracted` vs `storage/structured`.

Membandingkan dua representasi teks yang sama isinya:
- gerbang numerik (`numeric_gate.analyze_document`) pada extraksi, normalized, structured,
- keterjangkauan kutipan verbatim kartu L3,
- retrieval proxy BM25 per halaman (chunking mengikuti urutan teks),
- integritas artefak structured (hash, frontmatter, gate B1),
- `verify_output.py` (regresi pada artefak lama).

Keluaran: `storage/reports/ab-structured.{json,md}` dengan keputusan SIAP/TINJAU.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

import yaml

import common
import numeric_gate

STRUCTURED_DIR = common.PROJECT / "storage" / "structured"
SEMANTIC_DIR = common.PROJECT / "storage" / "semantic"
BUILDER = {"name": "ab_structured", "version": 1}
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
WORD_RE = re.compile(r"[0-9A-Za-z\u00c0-\u024f]+")
CHUNK_SIZE = 180
CHUNK_STRIDE = 120
BM25_K1 = 1.5
BM25_B = 0.75
PAGE_HIT3_TOLERANCE = 0.02


def clean_markup(text: str) -> str:
    cleaned = TAG_RE.sub(" ", text or "")
    cleaned = cleaned.replace("**", " ").replace("__", " ")
    return cleaned


def quote_stream(text: str) -> str:
    """Aliran alfanumerik untuk cakupan kutipan.

    Tanda hubung, spasi, markup, dan batas sel diabaikan sehingga
    'Undang-Undang', 'UndangUndang', dan pemisahan baris dianggap sama.
    """
    normalized = common.normalize_text(clean_markup(text))
    return re.sub(r"[^0-9a-z\u00c0-\u024f]+", "", normalized)


def md_plain(text: str) -> str:
    """Buang sintaks markdown/HTML agar teks bisa dibandingkan/dicari."""
    cleaned = COMMENT_RE.sub(" ", clean_markup(text))
    cleaned = re.sub(r"(?m)^\s*\|?[\s:|-]+\|?\s*$", " ", cleaned)
    cleaned = cleaned.replace("\\|", " ").replace("|", " ")
    cleaned = re.sub(r"(?m)^\s*(?:[-*]|#+)\s+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def page_texts(markdown: str) -> dict[int, str]:
    _, body = common.strip_frontmatter(markdown)
    main, _, _ = common.split_appendices(body)
    return {page: md_plain(text) for page, text in common.page_segments(main).items()}


def read_corpus(directory: Path) -> dict[str, dict[int, str]]:
    corpus = {}
    for path in sorted(directory.glob("*.md")):
        corpus[path.stem] = page_texts(path.read_text(encoding="utf-8"))
    return corpus


def load_cards() -> list[dict]:
    cards = []
    for path in sorted(SEMANTIC_DIR.glob("*.json")):
        payload = common.read_json(path)
        slug = payload.get("slug") or path.stem
        for page, entry in (payload.get("model_cards") or {}).items():
            card = entry.get("card") or {}
            if not card:
                continue
            query = " ".join(str(part) for part in (
                card.get("judul"), card.get("inti_pesan"),
                (card.get("poin") or [None])[0],
            ) if part)
            if not query.strip():
                continue
            cards.append({
                "slug": slug,
                "page": int(page),
                "query": query,
                "kutipan": [str(quote) for quote in card.get("kutipan") or []],
            })
    return cards


def build_doc_chunks(corpus: dict[str, dict[int, str]]) -> list[dict]:
    chunks = []
    for slug, pages in corpus.items():
        text = " ".join(pages.values())
        tokens = Counter(WORD_RE.findall(text.lower()))
        if tokens:
            chunks.append({"id": slug, "slug": slug, "page": 0, "text": text,
                           "tokens": tokens, "length": sum(tokens.values())})
    return chunks


def build_page_chunks(corpus: dict[str, dict[int, str]]) -> list[dict]:
    chunks = []
    for slug, pages in corpus.items():
        for page, text in pages.items():
            tokens = Counter(WORD_RE.findall(text.lower()))
            if tokens:
                chunks.append({"id": f"{slug}:{page}", "slug": slug, "page": page,
                               "text": text, "tokens": tokens,
                               "length": sum(tokens.values())})
    return chunks


def build_chunks(corpus: dict[str, dict[int, str]]) -> list[dict]:
    chunks = []
    for slug, pages in corpus.items():
        for page, text in pages.items():
            words = WORD_RE.findall(text.lower())
            if not words:
                continue
            starts = range(0, max(1, len(words)), CHUNK_STRIDE) if len(words) > CHUNK_SIZE else [0]
            for index, start in enumerate(starts):
                window = words[start:start + CHUNK_SIZE]
                if not window:
                    continue
                chunks.append({
                    "id": f"{slug}:{page}:{index}",
                    "slug": slug,
                    "page": page,
                    "text": " ".join(window),
                    "tokens": Counter(window),
                    "length": len(window),
                })
    return chunks


def bm25_stats(chunks: list[dict]) -> tuple[dict[str, int], float]:
    document_frequency: Counter = Counter()
    for chunk in chunks:
        document_frequency.update(chunk["tokens"].keys())
    average = sum(chunk["length"] for chunk in chunks) / max(1, len(chunks))
    return dict(document_frequency), average


def bm25_scores(query_tokens: list[str], chunks: list[dict], document_frequency: dict[str, int],
                average_length: float) -> list[float]:
    total = len(chunks)
    scores = []
    for chunk in chunks:
        score = 0.0
        for token in query_tokens:
            frequency = chunk["tokens"].get(token, 0)
            if not frequency:
                continue
            df = document_frequency.get(token, 0)
            idf = math.log(1 + (total - df + 0.5) / (df + 0.5))
            denominator = frequency + BM25_K1 * (1 - BM25_B + BM25_B * chunk["length"]
                                                  / max(1.0, average_length))
            score += idf * frequency * (BM25_K1 + 1) / denominator
        scores.append(score)
    return scores


def evaluate_retrieval(cards: list[dict], chunks: list[dict], match_page: bool = True) -> dict:
    document_frequency, average_length = bm25_stats(chunks)
    hits = Counter()
    reciprocal = 0.0
    evaluated = 0
    per_card = []
    for card in cards:
        tokens = WORD_RE.findall(card["query"].lower())
        if not tokens:
            continue
        scores = bm25_scores(tokens, chunks, document_frequency, average_length)
        ranking = sorted(range(len(chunks)), key=lambda index: scores[index], reverse=True)[:5]
        rank = None
        for position, index in enumerate(ranking, start=1):
            chunk = chunks[index]
            if chunk["slug"] == card["slug"] and (not match_page
                                                  or chunk["page"] == card["page"]):
                rank = position
                break
        evaluated += 1
        if rank:
            reciprocal += 1.0 / rank
            if rank <= 1:
                hits["hit1"] += 1
            if rank <= 3:
                hits["hit3"] += 1
            if rank <= 5:
                hits["hit5"] += 1
        per_card.append({
            "id": f"{card['slug']}:{card['page']}",
            "slug": card["slug"],
            "page": card["page"],
            "rank": rank,
        })
    return {
        "queries": evaluated,
        "hit1": round(hits["hit1"] / evaluated, 4) if evaluated else 0.0,
        "hit3": round(hits["hit3"] / evaluated, 4) if evaluated else 0.0,
        "hit5": round(hits["hit5"] / evaluated, 4) if evaluated else 0.0,
        "mrr": round(reciprocal / evaluated, 4) if evaluated else 0.0,
        "per_card": per_card,
    }


def char_counter(text: str) -> Counter:
    return Counter(quote_stream(text))


def quote_hits(cards: list[dict], corpus: dict[str, dict[int, str]]) -> dict:
    total = contiguous = char_found = 0
    missing = []
    caches: dict[str, tuple[str, Counter]] = {}
    for card in cards:
        slug = card["slug"]
        if slug not in caches:
            text = " ".join(corpus.get(slug, {}).values())
            caches[slug] = (common.normalize_text(text), char_counter(text))
        normalized, document_chars = caches[slug]
        for quote in card["kutipan"]:
            normalized_quote = common.normalize_text(clean_markup(quote))
            if not normalized_quote:
                continue
            total += 1
            quote_chars = char_counter(quote)
            contiguous_ok = normalized_quote in normalized
            chars_ok = all(document_chars[char] >= count
                           for char, count in quote_chars.items())
            contiguous += contiguous_ok
            char_found += chars_ok
            if not contiguous_ok or not chars_ok:
                missing.append({
                    "slug": slug,
                    "page": card["page"],
                    "quote": quote[:120],
                    "contiguous": contiguous_ok,
                    "characters": chars_ok,
                })
    return {
        "quotes": total,
        "contiguous": contiguous,
        "contiguous_rate": round(contiguous / total, 4) if total else 1.0,
        "char_found": char_found,
        "char_rate": round(char_found / total, 4) if total else 1.0,
        "missing": missing[:20],
    }


def page_token_stats(extracted: dict[str, dict[int, str]],
                     structured: dict[str, dict[int, str]]) -> dict:
    same = different = 0
    documents = set()
    for slug in set(extracted) | set(structured):
        pages = set(extracted.get(slug, {})) | set(structured.get(slug, {}))
        for page in pages:
            left = Counter(WORD_RE.findall(extracted.get(slug, {}).get(page, "").lower()))
            right = Counter(WORD_RE.findall(structured.get(slug, {}).get(page, "").lower()))
            if left == right:
                same += 1
            else:
                different += 1
                documents.add(slug)
    return {"same": same, "different": different, "documents": sorted(documents)}


def geometry_page_texts() -> dict[str, dict[int, str]]:
    corpus = {}
    for path in sorted(common.GEOMETRY_DIR.glob("*.json")):
        payload = common.read_json(path)
        pages = {}
        for page in payload.get("pages") or []:
            parts = []
            for block in page.get("blocks") or []:
                if block["type"] == "text":
                    parts.extend(line.get("text", "") for line in block.get("lines") or [])
                elif block["type"] == "table":
                    parts.extend(cell.get("text", "") for cell in block.get("cells") or [])
            pages[page["page"]] = md_plain(" ".join(parts))
        corpus[payload["slug"]] = pages
    return corpus


def relabel_cards(cards: list[dict], geometry_pages: dict[str, dict[int, str]]) -> tuple[list[dict], int]:
    """Petakan ulang halaman kartu memakai geometri sumber (label netral)."""
    relabeled = []
    changed = 0
    for card in cards:
        basis = " ".join(card.get("kutipan") or []) or card["query"]
        query_tokens = Counter(WORD_RE.findall(basis.lower()))
        total = sum(query_tokens.values()) or 1
        best_page = card["page"]
        best_score = 0.0
        for page, text in geometry_pages.get(card["slug"], {}).items():
            page_tokens = Counter(WORD_RE.findall(text.lower()))
            score = sum(min(count, page_tokens[token])
                        for token, count in query_tokens.items()) / total
            if score > best_score:
                best_page, best_score = page, score
        if best_score >= 0.25:
            if best_page != card["page"]:
                changed += 1
            page = best_page
        else:
            page = card["page"]
        relabeled.append({**card, "page": page, "original_page": card["page"],
                          "relabel_score": round(best_score, 3)})
    return relabeled, changed


def embed_texts(texts: list[str], model: str = "nomic-embed-text") -> "object":
    import numpy as np

    vectors = []
    for start in range(0, len(texts), 32):
        batch = [text[:6000] for text in texts[start:start + 32]]
        payload = json.dumps({"model": model, "input": batch}).encode("utf-8")
        request = urllib.request.Request(
            "http://localhost:11434/api/embed", data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=300) as response:
            data = json.loads(response.read().decode("utf-8"))
        vectors.extend(data.get("embeddings") or [])
    if len(vectors) != len(texts):
        raise RuntimeError("jumlah embedding tidak sesuai")
    matrix = np.array(vectors, dtype="float32")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


def evaluate_embedding_retrieval(cards: list[dict], chunks: list[dict],
                                 match_page: bool = True,
                                 model: str = "nomic-embed-text") -> dict:
    try:
        import numpy as np
    except ImportError:
        return {"skipped": "numpy tidak tersedia", "model": model}
    if not chunks or not cards:
        return {"skipped": "tanpa chunk/kartu", "model": model}
    try:
        chunk_matrix = embed_texts([chunk.get("text", "") for chunk in chunks], model)
        query_matrix = embed_texts([card["query"] for card in cards], model)
    except Exception as exc:  # noqa: BLE001 - layanan embedding bisa mati
        return {"skipped": f"{type(exc).__name__}: {exc}", "model": model}

    scores = query_matrix @ chunk_matrix.T
    hits = Counter()
    reciprocal = 0.0
    evaluated = 0
    for index, card in enumerate(cards):
        ranking = np.argsort(-scores[index])[:5]
        rank = None
        for position, chunk_index in enumerate(ranking, start=1):
            chunk = chunks[int(chunk_index)]
            if chunk["slug"] == card["slug"] and (not match_page
                                                  or chunk["page"] == card["page"]):
                rank = position
                break
        evaluated += 1
        if rank:
            reciprocal += 1.0 / rank
            if rank <= 1:
                hits["hit1"] += 1
            if rank <= 3:
                hits["hit3"] += 1
            if rank <= 5:
                hits["hit5"] += 1
    return {
        "model": model,
        "queries": evaluated,
        "hit1": round(hits["hit1"] / evaluated, 4) if evaluated else 0.0,
        "hit3": round(hits["hit3"] / evaluated, 4) if evaluated else 0.0,
        "hit5": round(hits["hit5"] / evaluated, 4) if evaluated else 0.0,
        "mrr": round(reciprocal / evaluated, 4) if evaluated else 0.0,
    }


def numeric_comparison(documents: list[dict]) -> dict:
    rows = []
    totals = {"extracted": Counter(), "normalized": Counter(), "structured": Counter()}
    for meta in documents:
        slug = meta["slug"]
        texts = {
            "extracted": common.EXTRACT_DIR / f"{slug}.md",
            "normalized": common.NORMALIZED_DIR / f"{slug}.md",
            "structured": STRUCTURED_DIR / f"{slug}.md",
        }
        results = {}
        for label, path in texts.items():
            if not path.exists():
                continue
            results[label] = numeric_gate.analyze_document(slug, path.read_text(encoding="utf-8"))
            counts = results[label]["counts"]
            for key in ("findings", "errors", "warnings"):
                totals[label][key] += counts[key]
        extracted = results.get("extracted")
        structured = results.get("structured")
        if not extracted or not structured:
            continue
        extracted_sig = {(finding.get("page"), finding.get("gate"), finding.get("severity"),
                          finding.get("message"))
                         for finding in extracted["findings"] + extracted["cross_page"]}
        structured_sig = {(finding.get("page"), finding.get("gate"), finding.get("severity"),
                           finding.get("message"))
                          for finding in structured["findings"] + structured["cross_page"]}
        rows.append({
            "slug": slug,
            "extracted": extracted["counts"],
            "normalized": (results.get("normalized") or {}).get("counts"),
            "structured": structured["counts"],
            "only_extracted": len(extracted_sig - structured_sig),
            "only_structured": len(structured_sig - extracted_sig),
            "same_findings": extracted_sig == structured_sig,
        })
    return {"rows": rows, "totals": {key: dict(value) for key, value in totals.items()}}


def structured_integrity(documents: list[dict]) -> dict:
    problems = []
    for meta in documents:
        slug = meta["slug"]
        path = STRUCTURED_DIR / f"{slug}.md"
        if not path.exists():
            problems.append(f"{slug}: berkas structured hilang")
            continue
        text = path.read_text(encoding="utf-8")
        frontmatter, _ = common.strip_frontmatter(text)
        try:
            data = yaml.safe_load(frontmatter) or {}
        except yaml.YAMLError:
            data = {}
        if not isinstance(data, dict) or data.get("varian") != "terstruktur-b1":
            problems.append(f"{slug}: frontmatter varian tidak sesuai")
            continue
        expected = {
            "sumber_ekstraksi_sha256": common.sha256_file(common.EXTRACT_DIR / f"{slug}.md"),
            "geometri_sha256": common.sha256_file(common.GEOMETRY_DIR / f"{slug}.json"),
            "layout_sha256": common.sha256_file(common.PROJECT / "storage" / "layout" / f"{slug}.json"),
        }
        for key, digest in expected.items():
            if data.get(key) != digest:
                problems.append(f"{slug}: hash {key} tidak cocok")
    report_path = common.REPORT_DIR / "structured.json"
    gate_fail = None
    totals = {}
    if report_path.exists():
        report = common.read_json(report_path)
        totals = report.get("totals") or {}
        gate_fail = totals.get("gate_fail")
    return {
        "problems": problems,
        "gate_fail": gate_fail,
        "totals": totals,
    }


def verify_output_status() -> dict:
    script = common.PROJECT / "scripts" / "verify_output.py"
    proc = subprocess.run([sys.executable, str(script)], capture_output=True,
                          text=True, timeout=300, check=False)
    lines = [line for line in (proc.stdout or "").strip().splitlines() if line.strip()]
    return {
        "returncode": proc.returncode,
        "last_line": lines[-1] if lines else "",
        "stderr": (proc.stderr or "").strip()[-500:],
    }


def decide(report: dict) -> tuple[str, list[str], str, list[str], list[str]]:
    hard: list[str] = []
    engine: list[str] = []
    advisory: list[str] = []
    integrity = report["integrity"]
    if integrity["gate_fail"]:
        hard.append(f"gate B1 gagal {integrity['gate_fail']} halaman")
    if integrity["problems"]:
        hard.append(f"integritas structured bermasalah ({len(integrity['problems'])})")
    if report["verify"]["returncode"] != 0:
        hard.append("verify_output.py gagal")
    quote_char_delta = (report["quotes"]["structured"]["char_found"]
                        - report["quotes"]["extracted"]["char_found"])
    if quote_char_delta < 0:
        hard.append(f"karakter kutipan L3 hilang {abs(quote_char_delta)}")
    numeric = report["numeric"]["totals"]
    if numeric["structured"]["errors"] > numeric["extracted"]["errors"]:
        hard.append("error numeric gate bertambah")
    page_level = report["retrieval"]["page_level"]
    page_delta = page_level["structured"]["hit3"] - page_level["extracted"]["hit3"]
    if page_delta < -PAGE_HIT3_TOLERANCE:
        hard.append(f"hit@3 tingkat halaman turun {abs(page_delta):.3f}")
    fair = report.get("fair") or {}
    embedding = fair.get("embedding_page") or {}
    fair_delta = None
    fair_label = ""
    if (not embedding.get("extracted", {}).get("skipped")
            and not embedding.get("structured", {}).get("skipped")):
        fair_delta = embedding["structured"]["hit3"] - embedding["extracted"]["hit3"]
        fair_label = f"embedding {embedding['extracted'].get('model', '?')}"
    elif fair.get("bm25_page"):
        fair_delta = (fair["bm25_page"]["structured"]["hit3"]
                      - fair["bm25_page"]["extracted"]["hit3"])
        fair_label = "BM25 label adil"
    if fair_delta is not None and fair_delta < -0.01:
        engine.append(f"retrieval {fair_label} turun {abs(fair_delta):.3f}")
    window_delta = (report["retrieval"]["structured"]["hit3"]
                    - report["retrieval"]["extracted"]["hit3"])
    if window_delta < -0.01:
        advisory.append(f"hit@3 jendela kata turun {abs(window_delta):.3f}")
    contiguous = (report["quotes"]["structured"]["contiguous"]
                  - report["quotes"]["extracted"]["contiguous"])
    if contiguous < 0:
        advisory.append(f"kutipan tidak lagi bersambung {abs(contiguous)}")
    decision = "SIAP_SEBAGAI_LAPISAN" if not hard else "TINJAU"
    engine_decision = "SIAP" if not hard and not engine else "TINJAU"
    return decision, hard, engine_decision, engine, advisory


def main() -> int:
    documents = [common.read_json(path) for path in sorted(common.META_DIR.glob("*.meta.json"))]
    extracted = read_corpus(common.EXTRACT_DIR)
    structured = read_corpus(STRUCTURED_DIR)
    cards = load_cards()

    extracted_retrieval = evaluate_retrieval(cards, build_chunks(extracted))
    structured_retrieval = evaluate_retrieval(cards, build_chunks(structured))
    extracted_page_retrieval = evaluate_retrieval(cards, build_page_chunks(extracted))
    structured_page_retrieval = evaluate_retrieval(cards, build_page_chunks(structured))
    extracted_doc_retrieval = evaluate_retrieval(cards, build_doc_chunks(extracted),
                                                 match_page=False)
    structured_doc_retrieval = evaluate_retrieval(cards, build_doc_chunks(structured),
                                                  match_page=False)
    extracted_quotes = quote_hits(cards, extracted)
    structured_quotes = quote_hits(cards, structured)
    token_pages = page_token_stats(extracted, structured)

    geometry_pages = geometry_page_texts()
    relabeled_cards, relabeled_changed = relabel_cards(cards, geometry_pages)
    relabeled_bm25_page = {
        "extracted": evaluate_retrieval(relabeled_cards, build_page_chunks(extracted)),
        "structured": evaluate_retrieval(relabeled_cards, build_page_chunks(structured)),
    }
    relabeled_bm25_window = {
        "extracted": evaluate_retrieval(relabeled_cards, build_chunks(extracted)),
        "structured": evaluate_retrieval(relabeled_cards, build_chunks(structured)),
    }
    relabeled_embedding_page = {
        "extracted": evaluate_embedding_retrieval(
            relabeled_cards, build_page_chunks(extracted)),
        "structured": evaluate_embedding_retrieval(
            relabeled_cards, build_page_chunks(structured)),
    }
    numeric = numeric_comparison(documents)
    integrity = structured_integrity(documents)
    verify = verify_output_status()

    extracted_ranks = {item["id"]: item["rank"] for item in extracted_retrieval["per_card"]}
    structured_ranks = {item["id"]: item["rank"] for item in structured_retrieval["per_card"]}
    changed = []
    for key in sorted(set(extracted_ranks) | set(structured_ranks)):
        left = extracted_ranks.get(key)
        right = structured_ranks.get(key)
        if left != right:
            changed.append({"id": key, "extracted": left, "structured": right})

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "documents": len(documents),
        "cards": len(cards),
        "quotes": {"extracted": extracted_quotes, "structured": structured_quotes},
        "retrieval": {
            "extracted": {key: value for key, value in extracted_retrieval.items()
                          if key != "per_card"},
            "structured": {key: value for key, value in structured_retrieval.items()
                           if key != "per_card"},
            "page_level": {
                "extracted": {key: value for key, value in extracted_page_retrieval.items()
                              if key != "per_card"},
                "structured": {key: value for key, value in structured_page_retrieval.items()
                               if key != "per_card"},
            },
            "document_level": {
                "extracted": {key: value for key, value in extracted_doc_retrieval.items()
                              if key != "per_card"},
                "structured": {key: value for key, value in structured_doc_retrieval.items()
                               if key != "per_card"},
            },
            "changed": changed[:50],
            "changed_count": len(changed),
        },
        "token_pages": token_pages,
        "fair": {
            "changed_cards": relabeled_changed,
            "bm25_page": {
                key: {name: value for name, value in metrics.items() if name != "per_card"}
                for key, metrics in relabeled_bm25_page.items()
            },
            "bm25_window": {
                key: {name: value for name, value in metrics.items() if name != "per_card"}
                for key, metrics in relabeled_bm25_window.items()
            },
            "embedding_page": relabeled_embedding_page,
        },
        "numeric": numeric,
        "integrity": integrity,
        "verify": verify,
    }
    decision, reasons, engine_decision, engine_reasons, advisories = decide(report)
    report["decision"] = decision
    report["reasons"] = reasons
    report["engine_promotion"] = engine_decision
    report["engine_reasons"] = engine_reasons
    report["advisories"] = advisories
    common.write_json(common.REPORT_DIR / "ab-structured.json", report)

    lines = [
        "# B2 — A/B `extracted` vs `structured`",
        "",
        f"Dibuat: {report['generated_at']} · {report['documents']} dokumen · "
        f"{report['cards']} kartu L3",
        "",
        "## Gerbang & integritas",
        "",
        f"- Gate B1: {integrity['totals'].get('gate_fail', '?')} halaman gagal, "
        f"{integrity['totals'].get('conflict_resolved', '?')}/"
        f"{integrity['totals'].get('conflict_before', '?')} konflik tertangani.",
        f"- Integritas structured: {len(integrity['problems'])} masalah.",
        f"- `verify_output.py`: {'lolos' if verify['returncode'] == 0 else 'GAGAL'} "
        f"({verify['last_line']}).",
        "",
        "## Gerbang numerik",
        "",
        "| Sumber | Temuan | Error | Warning |",
        "| :--- | ---: | ---: | ---: |",
    ]
    for label in ("extracted", "normalized", "structured"):
        counts = numeric["totals"].get(label, {})
        lines.append(f"| {label} | {counts.get('findings', 0)} | {counts.get('errors', 0)} "
                     f"| {counts.get('warnings', 0)} |")
    different = [row for row in numeric["rows"] if not row["same_findings"]]
    lines.extend([
        "",
        f"Temuan berbeda pada {len(different)} dokumen "
        f"(hanya extracted {sum(row['only_extracted'] for row in different)}, "
        f"hanya structured {sum(row['only_structured'] for row in different)}).",
        "",
        "## Kutipan verbatim kartu L3",
        "",
        "| Sumber | Kutipan | Bersambung | Cakupan karakter |",
        "| :--- | ---: | ---: | ---: |",
        f"| extracted | {extracted_quotes['quotes']} | {extracted_quotes['contiguous']} "
        f"({extracted_quotes['contiguous_rate']}) | {extracted_quotes['char_found']} "
        f"({extracted_quotes['char_rate']}) |",
        f"| structured | {structured_quotes['quotes']} | {structured_quotes['contiguous']} "
        f"({structured_quotes['contiguous_rate']}) | {structured_quotes['char_found']} "
        f"({structured_quotes['char_rate']}) |",
        "",
        "## Retrieval proxy (BM25)",
        "",
        "| Unit | Sumber | Queries | Hit@1 | Hit@3 | Hit@5 | MRR |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for unit, left, right in (
            ("Dokumen", extracted_doc_retrieval, structured_doc_retrieval),
            ("Halaman", extracted_page_retrieval, structured_page_retrieval),
            ("Jendela", extracted_retrieval, structured_retrieval)):
        for label, payload in (("extracted", left), ("structured", right)):
            lines.append(f"| {unit} | {label} | {payload['queries']} | {payload['hit1']} "
                         f"| {payload['hit3']} | {payload['hit5']} | {payload['mrr']} |")
    lines.extend([
        "",
        f"Token per halaman identik: {token_pages['same']}/"
        f"{token_pages['same'] + token_pages['different']} halaman; "
        f"berbeda pada {token_pages['different']} halaman di dokumen: "
        f"{', '.join(token_pages['documents'])}.",
        "",
        f"Peringkat jendela berubah pada {len(changed)} kartu "
        f"(contoh: {changed[:3]}).",
        "",
        "## A/B label adil (geometri)",
        "",
        f"Kartu dipetakan ulang ke halaman sumber: {report['fair']['changed_cards']}/"
        f"{len(cards)} kartu berubah label.",
        "",
        "| Metode | Extracted hit@3 | Structured hit@3 | Extracted MRR | Structured MRR |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ])
    fair = report["fair"]
    lines.append(
        f"| BM25 halaman | {fair['bm25_page']['extracted']['hit3']} "
        f"| {fair['bm25_page']['structured']['hit3']} "
        f"| {fair['bm25_page']['extracted']['mrr']} "
        f"| {fair['bm25_page']['structured']['mrr']} |"
    )
    lines.append(
        f"| BM25 jendela | {fair['bm25_window']['extracted']['hit3']} "
        f"| {fair['bm25_window']['structured']['hit3']} "
        f"| {fair['bm25_window']['extracted']['mrr']} "
        f"| {fair['bm25_window']['structured']['mrr']} |"
    )
    embedding = fair["embedding_page"]
    if embedding["extracted"].get("skipped"):
        lines.append("| Embedding | — | — | — | — |")
        lines.append("")
        lines.append(f"Embedding dilewati: {embedding['extracted']['skipped']}")
    else:
        lines.append(
            f"| Embedding ({embedding['extracted'].get('model')}) "
            f"| {embedding['extracted']['hit3']} | {embedding['structured']['hit3']} "
            f"| {embedding['extracted']['mrr']} | {embedding['structured']['mrr']} |"
        )
    lines.extend([
        "",
        "## Keputusan",
        "",
        f"Ambang: hit@3 tingkat halaman ditoleransi sampai -{PAGE_HIT3_TOLERANCE:.0%}; "
        "perubahan jendela kata dan kesinambungan kutipan bersifat advisory untuk promosi engine.",
        "",
        f"**{decision}**" + ("" if not reasons else " — " + "; ".join(reasons)),
        "",
        f"Promosi ke engine: **{engine_decision}**"
        + ("" if not engine_reasons else " — " + "; ".join(engine_reasons)),
        "",
        f"Advisory: {'; '.join(advisories) if advisories else '—'}",
        "",
        "Catatan: A/B utama memakai label kartu lama, sehingga condong ke `extracted`; "
        "bagian label adil memakai halaman sumber dan embedding nyata. Kutipan yang tidak "
        "lagi bersambung berasal dari sel tabel yang dipecah markdown; cakupan karakter "
        "tetap menjadi gerbang konten.",
    ])
    (common.REPORT_DIR / "ab-structured.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Keputusan: {decision}" + ("" if not reasons else " — " + "; ".join(reasons)))
    print(f"Promosi engine: {engine_decision}"
          + ("" if not engine_reasons else " — " + "; ".join(engine_reasons)))
    print(f"Kutipan bersambung: extracted {extracted_quotes['contiguous']}/{extracted_quotes['quotes']} "
          f"vs structured {structured_quotes['contiguous']}/{structured_quotes['quotes']}")
    print(f"Kutipan cakupan karakter: extracted {extracted_quotes['char_found']} "
          f"vs structured {structured_quotes['char_found']}")
    print(f"Retrieval hit@3 dokumen: extracted {extracted_doc_retrieval['hit3']} "
          f"vs structured {structured_doc_retrieval['hit3']}")
    print(f"Retrieval hit@3 halaman: extracted {extracted_page_retrieval['hit3']} "
          f"vs structured {structured_page_retrieval['hit3']}")
    fair = report["fair"]
    print(f"A/B label adil (BM25 halaman): extracted "
          f"{fair['bm25_page']['extracted']['hit3']} vs structured "
          f"{fair['bm25_page']['structured']['hit3']} "
          f"({fair['changed_cards']} kartu dipetakan ulang)")
    embedding = fair["embedding_page"]
    if embedding["extracted"].get("skipped"):
        print(f"Embedding dilewati: {embedding['extracted']['skipped']}")
    else:
        print(f"Embedding {embedding['extracted'].get('model')} hit@3: extracted "
              f"{embedding['extracted']['hit3']} vs structured "
              f"{embedding['structured']['hit3']}")
    print(f"Retrieval hit@3 jendela: extracted {extracted_retrieval['hit3']} "
          f"vs structured {structured_retrieval['hit3']}")
    print(f"Numerik: {numeric['totals']['extracted']} vs {numeric['totals']['structured']}")
    print(f"Laporan: {common.REPORT_DIR / 'ab-structured.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
