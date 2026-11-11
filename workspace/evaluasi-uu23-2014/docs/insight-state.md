# Status Panel Insight — Audit Paparan UU 23/2014

Sumber angka: `scripts/insight_status.py`; jangan ketik ulang, salin dari `--emit-block`.

## Layanan
- Internal `127.0.0.1:8085` · publik `127.0.0.1:8086` · tunnel `https://uu23.supd2.net`
- `/insight` di balik `_akses_gate`; panel read-only (menilai, tidak mengubah data)

## Metrik
<!-- insight-metrics:start -->
{"task_version": "v1", "user": "asep_safrudin", "urutan": {"cocok": 6, "dijawab": 10, "total": 10, "per_arketipe": {"RELATION_CARDS": {"cocok": 0, "dijawab": 3, "tugas": 3}, "SIDEBAR_LIST": {"cocok": 4, "dijawab": 4, "tugas": 4}, "TIMELINE": {"cocok": 0, "dijawab": 1, "tugas": 1}, "LIST_BULLETS": {"cocok": 1, "dijawab": 1, "tugas": 1}, "CHART_ANNOTATED": {"cocok": 1, "dijawab": 1, "tugas": 1}}}, "kartu": {"lama": 3, "baru": 1, "tie": 0, "ragu": 1, "dijawab": 5, "total": 5, "alasan": {"inti": 2, "kutipan": 4, "data": 4, "kelengkapan": 2, "kesesuaian": 3}}, "kutipan": "either", "provenance": {"assisted": 16, "total": 16}, "catatan_mentok_limit": 0}
<!-- insight-metrics:end -->
- Urutan: **6/10** cocok · dijawab 10/10 · `RELATION_CARDS` 0/3, `TIMELINE` 0/1, sisanya cocok
- Kartu: **3 lama : 1 baru : 1 ragu** · dijawab 5/5 · alasan: inti 2, kutipan 4, data 4, kelengkapan 2, kesesuaian 3
- Kutipan **`either`** · provenance **16/16** dibantu vision · catatan mentok limit **0** (8000)

## Keputusan
- Usulan rubrik urutan bergantung arketipe (`RELATION_CARDS`→`relation`, `TIMELINE`→kolom turun +
  anotasi samping, `SIDEBAR_LIST`→`column`) — menunggu persetujuan; engine **belum** diubah.
- Panel tanpa kontrol edit data; jawaban append-only, dipakai yang terakhir per `(user, task_type, task_id)`.
- Catatan vision = bahan diagnosis, bukan ground truth; keputusan tetap pada pilihan manusia.

## Terbuka
- 3 `RELATION_CARDS` + 1 `TIMELINE` tidak cocok: `row-major`/linear tidak mewakili pasangan kiri–kanan → tunggu putusan rubrik, lalu skor ulang dengan `task_version` baru.
- Catatan kutipan pernah terkirim terpotong 4000 karakter; tempel ulang versi lengkap bila perlu.
- 9 test non-insight masih gagal (`test_gate_bagian_i`, `test_resolver_regression`, `test_strict_presentation`) — triase terpisah.

## Invarian
- Jangan menyunting `storage/insights/answers.jsonl`; jangan ubah engine/ekstraksi/kartu L3.
- Aset hanya `pNNN.png` dari slug tugas; `/insight` hanya di bawah gate akses.
- Kartu ini ≤40 baris; `--check` wajib exit 0 sebelum sesi dinyatakan selesai.

## Perintah
```bash
cd /home/aseps/MCP/workspace/evaluasi-uu23-2014
/home/aseps/MCP/.venv/bin/python scripts/insight_status.py --check   # gerbang
/home/aseps/MCP/.venv/bin/python scripts/insight_status.py           # ringkasan + mismatch
```

Riwayat: `storage/reports/insight-riwayat.md` · Rubrik: `storage/reports/rubrik-urutan-arketipe.md`
