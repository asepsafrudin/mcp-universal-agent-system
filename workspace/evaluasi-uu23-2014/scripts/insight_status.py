#!/usr/bin/env python3
"""Sumber kebenaran angka untuk Panel Insight.

Menghitung ulang metrik dari `storage/insights/answers.jsonl` (jawaban terakhir
per `(user, task_type, task_id)`) lalu membandingkannya dengan blok metrik di
`docs/insight-state.md`.

Keluaran:
- bawaan        : ringkasan manusia (termasuk ketidakcocokan per halaman)
- `--json`      : snapshot kanonik (angka yang boleh masuk kartu status)
- `--emit-block`: blok metrik siap tempel ke kartu status
- `--check`     : exit 1 bila kartu status tidak ada, >40 baris, atau angkanya
                  menyimpang dari data

Modul ini tidak mengubah jawaban, engine, ekstraksi, atau kartu L3.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from serve import insight  # noqa: E402

STATE_PATH = ROOT / "docs/insight-state.md"
MARK_START = "<!-- insight-metrics:start -->"
MARK_END = "<!-- insight-metrics:end -->"
MAX_STATE_LINES = 40


def _pick_user(latest: dict, explicit: str | None) -> str:
    if explicit:
        return explicit
    users = sorted({key[0] for key in latest})
    if not users:
        return "internal"
    if len(users) == 1:
        return users[0]
    counts = {user: sum(1 for key in latest if key[0] == user) for user in users}
    return max(counts, key=lambda user: (counts[user], user))


def _card_winner(task: dict, choice: str) -> str | None:
    if choice == "a":
        return task["a_is"]
    if choice == "b":
        return "new" if task["a_is"] == "old" else "old"
    if choice in ("tie", "unsure"):
        return choice
    return None


def compute(user: str | None = None) -> dict:
    latest = insight.latest_answers()
    uid = _pick_user(latest, user)
    mine = {key[1:]: value for key, value in latest.items() if key[0] == uid}

    reading = insight.reading_tasks()
    cards = insight.card_tasks()

    per_archetype: dict[str, dict[str, int]] = {}
    agree = answered = 0
    mismatches = []
    for task in reading:
        slot = per_archetype.setdefault(
            task["archetype"], {"cocok": 0, "dijawab": 0, "tugas": 0})
        slot["tugas"] += 1
        answer = mine.get(("urutan", task["id"]))
        if not answer:
            continue
        answered += 1
        slot["dijawab"] += 1
        is_agree = answer.get("choice") == insight._expected_mode(task["order_mode"])
        if is_agree:
            agree += 1
            slot["cocok"] += 1
        else:
            mismatches.append({
                "id": task["id"],
                "page": task["page"],
                "archetype": task["archetype"],
                "order_mode": task["order_mode"],
                "confidence": task.get("confidence"),
                "choice": answer.get("choice"),
            })

    votes = {"lama": 0, "baru": 0, "tie": 0, "ragu": 0}
    reasons = {key: 0 for key in insight.REASONS}
    card_answered = 0
    for task in cards:
        answer = mine.get(("kartu", task["id"]))
        if not answer:
            continue
        card_answered += 1
        winner = _card_winner(task, str(answer.get("choice")))
        if winner == "old":
            votes["lama"] += 1
        elif winner == "new":
            votes["baru"] += 1
        elif winner == "tie":
            votes["tie"] += 1
        elif winner == "unsure":
            votes["ragu"] += 1
        for reason in answer.get("reasons") or []:
            if reason in reasons:
                reasons[reason] += 1

    quote = mine.get(("kutipan", "kutipan:kebijakan")) or {}
    assisted = sum(1 for entry in mine.values() if entry.get("note_assisted"))
    limit = insight.NOTE_LIMIT
    mentok = [f"{kind}:{task_id}" for (kind, task_id), entry in mine.items()
              if len(entry.get("note") or "") >= limit]

    return {
        "task_version": insight.TASK_VERSION,
        "user": uid,
        "urutan": {
            "cocok": agree,
            "dijawab": answered,
            "total": len(reading),
            "per_arketipe": per_archetype,
        },
        "kartu": {
            "lama": votes["lama"],
            "baru": votes["baru"],
            "tie": votes["tie"],
            "ragu": votes["ragu"],
            "dijawab": card_answered,
            "total": len(cards),
            "alasan": reasons,
        },
        "kutipan": quote.get("choice"),
        "provenance": {"assisted": assisted, "total": len(mine)},
        "catatan_mentok_limit": len(mentok),
        "_mismatch": mismatches,
        "_mentok_detail": mentok,
    }


def canonical(snapshot: dict) -> dict:
    return {key: value for key, value in snapshot.items() if not key.startswith("_")}


def block(snapshot: dict) -> str:
    payload = json.dumps(canonical(snapshot), ensure_ascii=False, separators=(", ", ": "))
    return f"{MARK_START}\n{payload}\n{MARK_END}"


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def card_payload(text: str) -> tuple[dict | None, str]:
    if MARK_START not in text or MARK_END not in text:
        return None, "penanda metrik tidak ditemukan"
    raw = text.split(MARK_START, 1)[1].split(MARK_END, 1)[0].strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else ""
        raw = raw.rsplit("```", 1)[0]
    try:
        return json.loads(raw), ""
    except ValueError as exc:
        return None, f"blok metrik bukan JSON valid: {exc}"


def _diff(expected: object, actual: object, path: str = "") -> list[str]:
    if isinstance(expected, dict) and isinstance(actual, dict):
        out = []
        for key in expected:
            out.extend(_diff(expected[key], actual.get(key, "<hilang>"),
                            f"{path}.{key}" if path else key))
        for key in actual:
            if key not in expected:
                out.append(f"{path}.{key}: kunci tak dikenal di kartu")
        return out
    if expected != actual:
        return [f"{path}: kartu={actual!r} data={expected!r}"]
    return []


def check(snapshot: dict) -> tuple[bool, list[str]]:
    problems: list[str] = []
    if not STATE_PATH.is_file():
        return False, [f"kartu status tidak ada: {STATE_PATH}"]
    text = STATE_PATH.read_text(encoding="utf-8", errors="replace")
    lines = len(text.splitlines())
    if lines > MAX_STATE_LINES:
        problems.append(f"kartu status {lines} baris > {MAX_STATE_LINES}")
    payload, error = card_payload(text)
    if error:
        problems.append(error)
    else:
        problems.extend(_diff(canonical(snapshot), payload))
    return not problems, problems


def human(snapshot: dict) -> str:
    urutan = snapshot["urutan"]
    kartu = snapshot["kartu"]
    arche = " · ".join(
        f"{key} {slot['cocok']}/{slot['dijawab']}"
        for key, slot in urutan["per_arketipe"].items()
    )
    alasan = ", ".join(f"{key} {value}" for key, value in kartu["alasan"].items() if value) or "—"
    provenance = snapshot["provenance"]
    out = [
        f"Panel Insight — {time.strftime('%Y-%m-%dT%H:%M:%S')}",
        f"user: {snapshot['user']} · task_version {snapshot['task_version']}",
        f"urutan: {urutan['cocok']}/{urutan['total']} cocok (dijawab {urutan['dijawab']})",
        f"  per arketipe: {arche}",
        f"kartu: lama {kartu['lama']} · baru {kartu['baru']} · setara {kartu['tie']}"
        f" · ragu {kartu['ragu']} (dijawab {kartu['dijawab']}/{kartu['total']})",
        f"alasan: {alasan}",
        f"kutipan: {snapshot['kutipan'] or 'belum dijawab'}",
        f"provenance: {provenance['assisted']}/{provenance['total']} catatan dibantu vision",
        f"catatan mentok limit: {snapshot['catatan_mentok_limit']} "
        f"(limit {insight.NOTE_LIMIT})",
    ]
    for item in snapshot["_mismatch"]:
        out.append(f"  tidak cocok: {item['id']} ({item['archetype']}, "
                   f"model={item['order_mode']} conf={item['confidence']}, "
                   f"pilihan={item['choice']})")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="cetak snapshot kanonik")
    mode.add_argument("--emit-block", action="store_true",
                      help="cetak blok metrik untuk kartu status")
    mode.add_argument("--check", action="store_true",
                      help="bandingkan kartu status dengan data (exit 1 bila beda)")
    parser.add_argument("--user", help="user id; bawaan: satu-satunya pemilik jawaban")
    args = parser.parse_args(argv)

    snapshot = compute(args.user)
    if args.json:
        print(json.dumps(canonical(snapshot), ensure_ascii=False, indent=2))
        return 0
    if args.emit_block:
        print(block(snapshot))
        return 0
    if args.check:
        ok, problems = check(snapshot)
        if ok:
            lines = len(_lines(STATE_PATH))
            print(f"OK: kartu status cocok ({lines} baris)")
            return 0
        for problem in problems:
            print(f"GAGAL: {problem}")
        return 1
    print(human(snapshot))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
