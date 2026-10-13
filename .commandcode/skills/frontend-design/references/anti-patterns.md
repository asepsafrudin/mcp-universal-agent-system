# Katalog Anti-Pattern Frontend (Gate `frontend_detect`)

Katalog rule yang ditangkap detector Impeccable (59 aturan deterministik, tanpa LLM/API key).
Setiap entri: rule id → gejala → mengapa → perbaikan. Rule id = field `antipattern` di output JSON.

## Slop Tells (kategori `slop`)

- **ai-color-palette**: gradien ungu-indigo / palet default AI. Fix: palet tinted yang disengaja, bukan default.
- **overused-font**: Inter/Arial/system untuk segalanya. Fix: pilih tipografi berkarakter; pasangkan display + body.
- **bounce-easing**: animasi bounce/elastic. Fix: easing halus (cubic-bezier ease-out), bukan bounce.
- **icon-tile-stack**: rounded-square icon tile di atas tiap heading. Fix: ikon inline/selaras, bukan tile generik.
- **nested-cards**: kartu di dalam kartu. Fix: flattening — satu lapis kontainer.
- **side-tab-borders**: border dekoratif pada tab samping. Fix: border fungsional atau hilangkan.
- **dark-glow**: text-shadow/glow gelap berlebih. Fix: hilangkan/kurangi.

## Quality (kategori `quality`)

- **gray-on-color**: teks abu (`#6b7280`/`#d1d5db`) di atas background berwarna. Fix: tinted lebih gelap dari bg, atau white/near-white.
- **low-contrast**: < WCAG AA (4.5:1 body, 3:1 large). Fix: tingkatkan rasio kontras.
- **cramped-padding**: padding terlalu sempit. Fix: naikkan ritme spacing.
- **small-touch-targets**: target < 44px. Fix: ≥ 44px.
- **skipped-headings**: lompat level heading (h1 → h3). Fix: urut hierarki.
- **long-line-length**: baris > ~75 char. Fix: batasi max-width.

## Aturan umum detector

- exit `0` = bersih; `2` = ada primary findings; `1` = target tak terbaca (operasional).
- **Advisory findings** (severity `advisory`) terdaftar tetapi tidak mengubah exit code (tidak memblokir otomatis).
- Severity: `warning` (primary, memblokir bila slop) vs `advisory`.
- Inline waiver per-file: `<!-- impeccable-disable <rule>: alasan -->`; per-baris: `impeccable-disable-line` / `impeccable-disable-next-line`.
- Output `--json`: array findings, field kunci `antipattern`, `name`, `description`, `severity`, `category`, `file`, `line`, `snippet`.

## Referensi

- Engine vendored: `vendor/impeccable/bin/impeccable` (engine v4.0.0, Apache-2.0).
- Telemetry WAJIB mati: `DO_NOT_TRACK=1`.
- Upstream docs: https://impeccable.style/docs/detector
