#!/usr/bin/env python3
"""Benchmark akurasi router intent (Satria) antara provider lokal dan cloud.

Membandingkan klasifikasi biner ``COMPLEX_TASK`` vs ``GENERAL_CHAT`` memakai
prompt & aturan parsing yang identik dengan produksi
(``services/ai-orchestrator/submodules/satria/maf_workflow.py``).

Contoh:
    python scripts/ops/bench_router_local_vs_cloud.py
    python scripts/ops/bench_router_local_vs_cloud.py --only ollama --ollama-model qwen2.5:1.5b
    python scripts/ops/bench_router_local_vs_cloud.py --limit 10
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from scripts.load_env import load_env  # noqa: E402

load_env()

from openai import AsyncOpenAI  # noqa: E402

ROUTER_PROMPT_TMPL = """
You are an intent router for a unified AI bot.
Your job is to read the User message and classify it into EXACTLY ONE of these two intents:

1. COMPLEX_TASK
Select this if the user:
- Asks for the current time, date, day, or year (e.g., "jam berapa", "hari apa", "tanggal berapa", "sekarang").
- Asks to search the web, social media, YouTube, Twitter/X, or get real-time information.
- Asks to search for documents, rules, legislation (PUU), archives, policies, or SOPs (e.g., "carikan aturan", "apa undang-undangnya", "cek arsip").
- Asks about incoming letters, correspondence, PUU or ULA mail, meeting agenda, or disposition status (e.g., "surat masuk", "surat ke puu", "surat ula", "agenda rapat", "cek disposisi").
- Asks to sync, update, or list contacts (e.g., "sync kontak", "update google contacts", "tampilkan data kontak", "lihat kontak").
- Asks to find a contact, check group members, check recent group messages, or search WhatsApp memory (e.g., "siapa nama kontak ini", "apa riwayat pesan tadi", "siapa saja anggota grup").
- Asks to modify files, write long code, read external systems, or do step-by-step actions.
- Asks to list or run specialist server agents (e.g., "jalankan agent", "specialist agent", "legal_drafting", "legal_counsel", "nd_laporan", "memory").

2. GENERAL_CHAT
Select this for everything else, such as:
- Simple questions, casual chat, greetings, or fact-checking (EXCEPT questions about time/date).
- Jokes, empathy, or general knowledge.

User message: {message}

Return ONLY the exact string: GENERAL_CHAT or COMPLEX_TASK.
"""


DATASET: List[Tuple[str, str]] = [
    ("jam berapa sekarang?", "COMPLEX_TASK"),
    ("hari ini tanggal berapa?", "COMPLEX_TASK"),
    ("carikan peraturan tentang pemekaran daerah", "COMPLEX_TASK"),
    ("cek surat masuk terbaru di PUU", "COMPLEX_TASK"),
    ("berapa agenda rapat minggu ini?", "COMPLEX_TASK"),
    ("sync kontak google sekarang", "COMPLEX_TASK"),
    ("siapa saja anggota grup ini?", "COMPLEX_TASK"),
    ("tolong buatkan script python untuk parsing pdf", "COMPLEX_TASK"),
    ("jalankan agent legal_drafting", "COMPLEX_TASK"),
    ("cari di youtube tutorial naskah dinas", "COMPLEX_TASK"),
    ("cek disposisi surat nomor 023", "COMPLEX_TASK"),
    ("apa isi UU 23 Tahun 2014?", "COMPLEX_TASK"),
    ("cari di twitter tentang reformasi birokrasi", "COMPLEX_TASK"),
    ("tampilkan riwayat pesan kemarin", "COMPLEX_TASK"),
    ("update data kontak dari google", "COMPLEX_TASK"),
    ("carikan SOP pengelolaan arsip", "COMPLEX_TASK"),
    ("apa undang-undang tentang keuangan desa?", "COMPLEX_TASK"),
    ("cek status surat ula saya", "COMPLEX_TASK"),
    ("tolong tulis kode panjang untuk scraper web", "COMPLEX_TASK"),
    ("cari berita terbaru hari ini", "COMPLEX_TASK"),
    ("besok tanggal berapa?", "COMPLEX_TASK"),
    ("buatkan nota dinas untuk rapat koordinasi", "COMPLEX_TASK"),
    ("halo", "GENERAL_CHAT"),
    ("apa kabar?", "GENERAL_CHAT"),
    ("terima kasih banyak", "GENERAL_CHAT"),
    ("siapa presiden pertama Indonesia?", "GENERAL_CHAT"),
    ("ceritakan sebuah lelucon", "GENERAL_CHAT"),
    ("kamu robot atau manusia?", "GENERAL_CHAT"),
    ("apa itu gotong royong?", "GENERAL_CHAT"),
    ("selamat pagi!", "GENERAL_CHAT"),
    ("siapa nama ibu kota Jawa Barat?", "GENERAL_CHAT"),
    ("apakah kamu suka kopi?", "GENERAL_CHAT"),
    ("apa warna langit?", "GENERAL_CHAT"),
    ("makasih ya", "GENERAL_CHAT"),
    ("siapa penemu lampu?", "GENERAL_CHAT"),
    ("lagi ngapain?", "GENERAL_CHAT"),
    ("apakah bumi itu bulat?", "GENERAL_CHAT"),
    ("siapa proklamator Indonesia?", "GENERAL_CHAT"),
    ("jelaskan singkat tentang Pancasila", "GENERAL_CHAT"),
    ("ceritakan tentang dirimu", "GENERAL_CHAT"),
    ("tell me a joke", "GENERAL_CHAT"),
    ("siapa pencipta lagu Indonesia Raya?", "GENERAL_CHAT"),
    ("apa ibu kota negara Indonesia?", "GENERAL_CHAT"),
    ("nota dinas itu apa?", "GENERAL_CHAT"),
]


def parse_intent(raw: str) -> str:
    return "COMPLEX_TASK" if "COMPLEX" in (raw or "").strip().upper() else "GENERAL_CHAT"


def _build_providers(ollama_model: str) -> List[Dict[str, Any]]:
    return [
        {
            "key": "ollama",
            "label": f"OLLAMA({ollama_model})",
            "base_url": os.getenv("OLLAMA_CHAT_BASE_URL", "http://localhost:11434/v1"),
            "api_key": "ollama",
            "model": ollama_model,
            "max_tokens": 16,
        },
        {
            "key": "groq",
            "label": f"GROQ({os.getenv('GROQ_MODEL', 'openai/gpt-oss-120b')})",
            "base_url": "https://api.groq.com/openai/v1",
            "api_key": os.getenv("GROQ_API_KEY_BOT_WHATSAPP") or os.getenv("GROQ_API_KEY") or "",
            "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            "max_tokens": None,
        },
    ]


async def classify(client: AsyncOpenAI, cfg: Dict[str, Any], message: str) -> Tuple[str, str, float, Any]:
    prompt = ROUTER_PROMPT_TMPL.format(message=message)
    kwargs: Dict[str, Any] = {"temperature": 0.0}
    if cfg.get("max_tokens") is not None:
        kwargs["max_tokens"] = cfg["max_tokens"]
    started = time.perf_counter()
    resp = await client.chat.completions.create(
        model=cfg["model"],
        messages=[{"role": "user", "content": prompt}],
        **kwargs,
    )
    latency_ms = (time.perf_counter() - started) * 1000.0
    raw = (resp.choices[0].message.content or "").strip()
    return parse_intent(raw), raw, latency_ms, resp.usage


def _metrics(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(rows)
    correct = sum(1 for r in rows if r["pred"] == r["expected"])
    tp = fp = fn = 0
    for r in rows:
        is_exp = r["expected"] == "COMPLEX_TASK"
        is_pred = r["pred"] == "COMPLEX_TASK"
        if is_exp and is_pred:
            tp += 1
        elif is_pred:
            fp += 1
        elif is_exp:
            fn += 1
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "correct": correct,
        "total": total,
        "accuracy": round(correct / total, 4) if total else 0.0,
        "precision_COMPLEX": round(precision, 4),
        "recall_COMPLEX": round(recall, 4),
        "f1_COMPLEX": round(f1, 4),
    }


async def run_provider(cfg: Dict[str, Any], dataset: List[Tuple[str, str]]) -> Dict[str, Any]:
    if not cfg.get("api_key"):
        return {"key": cfg["key"], "label": cfg["label"], "skipped": True, "reason": "no api_key"}
    client = AsyncOpenAI(api_key=cfg["api_key"], base_url=cfg["base_url"], timeout=45)
    await classify(client, cfg, "halo")  # warmup (tidak diukur)
    rows: List[Dict[str, Any]] = []
    latencies: List[float] = []
    prompt_tokens: List[int] = []
    completion_tokens: List[int] = []
    errors: List[Dict[str, str]] = []
    for message, expected in dataset:
        try:
            pred, raw, latency_ms, usage = await classify(client, cfg, message)
            latencies.append(latency_ms)
            if usage is not None:
                prompt_tokens.append(getattr(usage, "prompt_tokens", 0) or 0)
                completion_tokens.append(getattr(usage, "completion_tokens", 0) or 0)
            rows.append({"msg": message, "expected": expected, "pred": pred, "raw": raw, "latency_ms": round(latency_ms, 1)})
        except Exception as exc:  # noqa: BLE001
            errors.append({"msg": message, "error": str(exc)})
            rows.append({"msg": message, "expected": expected, "pred": "ERROR", "raw": str(exc), "latency_ms": None})
    result = _metrics(rows)
    result.update({
        "key": cfg["key"],
        "label": cfg["label"],
        "skipped": False,
        "avg_latency_ms": round(statistics.mean(latencies), 1) if latencies else None,
        "p90_latency_ms": round(statistics.quantiles(latencies, n=10)[8], 1) if len(latencies) >= 10 else None,
        "total_prompt_tokens": sum(prompt_tokens),
        "total_completion_tokens": sum(completion_tokens),
        "errors": errors,
        "rows": rows,
    })
    return result


async def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Benchmark router intent lokal vs cloud")
    parser.add_argument("--only", choices=["ollama", "groq", "all"], default="all")
    parser.add_argument("--ollama-model", default=os.getenv("OLLAMA_CHAT_MODEL", "qwen2.5:0.5b"))
    parser.add_argument("--limit", type=int, default=0, help="Batasi jumlah pesan (0 = semua)")
    parser.add_argument("--tag", default="", help="Suffix nama berkas laporan")
    parser.add_argument("--out", default=os.path.join(_REPO_ROOT, "storage", "reports"))
    args = parser.parse_args(argv)

    dataset = DATASET[: args.limit] if args.limit > 0 else DATASET
    providers = _build_providers(args.ollama_model)
    if args.only != "all":
        providers = [p for p in providers if p["key"] == args.only]

    results = []
    for cfg in providers:
        print(f"[bench] {cfg['label']} ...", flush=True)
        res = await run_provider(cfg, dataset)
        results.append(res)
        if res.get("skipped"):
            print(f"[bench] {cfg['label']} SKIP: {res.get('reason')}", flush=True)
        else:
            print(
                f"[bench] {cfg['label']}: acc={res['accuracy']} P={res['precision_COMPLEX']} "
                f"R={res['recall_COMPLEX']} F1={res['f1_COMPLEX']} avg={res['avg_latency_ms']}ms err={len(res['errors'])}",
                flush=True,
            )

    os.makedirs(args.out, exist_ok=True)
    tag = f"-{args.tag}" if args.tag else ""
    out_path = os.path.join(args.out, f"ROUTER-BENCHMARK{tag}-{time.strftime('%Y%m%d-%H%M%S')}.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(
            {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "dataset_size": len(dataset), "results": results},
            fh,
            ensure_ascii=False,
            indent=2,
        )
    print(f"[bench] laporan tersimpan: {out_path}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
