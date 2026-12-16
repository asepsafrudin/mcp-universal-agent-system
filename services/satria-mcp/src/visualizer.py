"""Generator visualisasi deterministik (grafik SVG/HTML, tabel interaktif, diagram Mermaid) untuk Satria MCP."""

from __future__ import annotations

import html
import math
import re
from typing import Any

PALETTE: tuple[str, ...] = (
    "#2563eb",
    "#0d9488",
    "#d97706",
    "#dc2626",
    "#7c3aed",
    "#059669",
    "#db2777",
    "#4f46e5",
)

VALID_KINDS = frozenset({"chart", "table", "diagram"})
VALID_CHART_TYPES = frozenset({"bar", "line", "pie", "doughnut"})
VALID_DIAGRAM_TYPES = frozenset({"flowchart", "sequence", "hierarchy"})
VALID_DIRECTIONS = frozenset({"TD", "LR"})


class VisualizationInputError(ValueError):
    """Error validasi parameter input visualisasi."""


def _sanitize_identifier(raw: str | None) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", (raw or "").strip()).strip("-")
    return cleaned[:64] or "satria-visual-output"


def _sanitize_mermaid_id(raw: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", (raw or "").strip())
    if not cleaned or not cleaned[0].isalpha():
        cleaned = f"{fallback}_{cleaned}" if cleaned else fallback
    return cleaned[:48]


def _escape_mermaid_label(raw: Any) -> str:
    text = str(raw if raw is not None else "").replace("\r", " ").replace("\n", " ").strip()
    text = text.replace('"', "'").replace("[", "(").replace("]", ")")
    return text[:120] or "-"


def _coerce_float(val: Any) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError) as exc:
        raise VisualizationInputError(f"Nilai numerik tidak valid: {val!r}") from exc
    if not math.isfinite(num):
        raise VisualizationInputError(f"Nilai numerik harus terbatas: {val!r}")
    return num


def _format_num(val: float) -> str:
    if val.is_integer():
        return f"{int(val):,}".replace(",", ".")
    return f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _render_bar_or_line_svg(
    chart_type: str,
    labels: list[str],
    series: list[dict[str, Any]],
) -> str:
    width = max(640, 120 + len(labels) * 76)
    height = 360
    pad_l, pad_r, pad_t, pad_b = 70, 28, 28, 64
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    all_vals = [v for s in series for v in s["values"]]
    max_val = max(all_vals) if all_vals else 1.0
    min_val = min(0.0, min(all_vals)) if all_vals else 0.0
    span = max(max_val - min_val, 1e-6)

    def y_pos(val: float) -> float:
        return pad_t + plot_h * (1.0 - (val - min_val) / span)

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        'style="width:100%;height:auto;font-family:system-ui,-apple-system,sans-serif;background:#ffffff;">',
    ]

    # Grid & Y-axis ticks
    ticks = 5
    for i in range(ticks + 1):
        val = min_val + span * (i / ticks)
        y = y_pos(val)
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" '
            'stroke="#e2e8f0" stroke-width="1" />'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="11" fill="#475569">{html.escape(_format_num(val))}</text>'
        )

    baseline_y = y_pos(0.0)
    parts.append(
        f'<line x1="{pad_l}" y1="{baseline_y:.1f}" x2="{width - pad_r}" y2="{baseline_y:.1f}" '
        'stroke="#64748b" stroke-width="1.5" />'
    )

    n_labels = len(labels)
    group_w = plot_w / max(n_labels, 1)

    if chart_type == "bar":
        n_series = len(series)
        bar_w = min(38.0, (group_w * 0.72) / max(n_series, 1))
        offset_start = (group_w - bar_w * n_series) / 2.0
        for s_idx, s in enumerate(series):
            color = PALETTE[s_idx % len(PALETTE)]
            s_name = html.escape(str(s["name"]))
            for i, val in enumerate(s["values"]):
                x = pad_l + i * group_w + offset_start + s_idx * bar_w
                y_val = y_pos(val)
                y_top = min(y_val, baseline_y)
                bar_h = max(abs(baseline_y - y_val), 1.5)
                lbl = html.escape(labels[i])
                parts.append(
                    f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bar_w - 2:.1f}" '
                    f'height="{bar_h:.1f}" rx="3" fill="{color}" '
                    f'data-tip="{lbl} | {s_name}: {html.escape(_format_num(val))}">'
                    f"<title>{lbl} ({s_name}): {html.escape(_format_num(val))}</title></rect>"
                )
    else:
        for s_idx, s in enumerate(series):
            color = PALETTE[s_idx % len(PALETTE)]
            s_name = html.escape(str(s["name"]))
            pts: list[tuple[float, float, float]] = []
            for i, val in enumerate(s["values"]):
                cx = pad_l + (i + 0.5) * group_w
                cy = y_pos(val)
                pts.append((cx, cy, val))
            poly = " ".join(f"{cx:.1f},{cy:.1f}" for cx, cy, _ in pts)
            parts.append(
                f'<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{poly}" />'
            )
            for i, (cx, cy, val) in enumerate(pts):
                lbl = html.escape(labels[i])
                parts.append(
                    f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="{color}" '
                    'stroke="#ffffff" stroke-width="1.5" '
                    f'data-tip="{lbl} | {s_name}: {html.escape(_format_num(val))}">'
                    f"<title>{lbl} ({s_name}): {html.escape(_format_num(val))}</title></circle>"
                )

    # X-axis labels
    for i, lbl in enumerate(labels):
        cx = pad_l + (i + 0.5) * group_w
        short_lbl = lbl if len(lbl) <= 18 else f"{lbl[:16]}…"
        parts.append(
            f'<text x="{cx:.1f}" y="{height - pad_b + 20}" text-anchor="middle" '
            f'font-size="11" fill="#334155">{html.escape(short_lbl)}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def _render_pie_or_doughnut_svg(
    chart_type: str,
    labels: list[str],
    values: list[float],
) -> str:
    clean_vals = [max(0.0, v) for v in values]
    total = sum(clean_vals)
    if total <= 0:
        raise VisualizationInputError("Total nilai grafik pie/doughnut harus lebih besar dari 0.")

    width, height = 640, 340
    cx, cy, r = 180.0, 170.0, 120.0
    inner_r = 62.0 if chart_type == "doughnut" else 0.0

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        'style="width:100%;height:auto;font-family:system-ui,-apple-system,sans-serif;background:#ffffff;">',
    ]

    angle = -math.pi / 2.0
    for i, (lbl, val) in enumerate(zip(labels, clean_vals, strict=True)):
        if val <= 0:
            continue
        frac = val / total
        sweep = frac * 2.0 * math.pi
        color = PALETTE[i % len(PALETTE)]
        if frac >= 0.9999:
            parts.append(
                f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" '
                f'data-tip="{html.escape(lbl)}: {html.escape(_format_num(val))} (100%)">'
                f"<title>{html.escape(lbl)}: {html.escape(_format_num(val))} (100%)</title></circle>"
            )
            if inner_r > 0:
                parts.append(f'<circle cx="{cx}" cy="{cy}" r="{inner_r}" fill="#ffffff" />')
        else:
            x1, y1 = cx + r * math.cos(angle), cy + r * math.sin(angle)
            x2, y2 = cx + r * math.cos(angle + sweep), cy + r * math.sin(angle + sweep)
            large_arc = 1 if sweep > math.pi else 0
            if inner_r > 0:
                ix1, iy1 = cx + inner_r * math.cos(angle + sweep), cy + inner_r * math.sin(angle + sweep)
                ix2, iy2 = cx + inner_r * math.cos(angle), cy + inner_r * math.sin(angle)
                d = (
                    f"M {x1:.2f} {y1:.2f} A {r} {r} 0 {large_arc} 1 {x2:.2f} {y2:.2f} "
                    f"L {ix1:.2f} {iy1:.2f} A {inner_r} {inner_r} 0 {large_arc} 0 {ix2:.2f} {iy2:.2f} Z"
                )
            else:
                d = f"M {cx} {cy} L {x1:.2f} {y1:.2f} A {r} {r} 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z"
            pct = f"{frac * 100:.1f}%"
            parts.append(
                f'<path d="{d}" fill="{color}" stroke="#ffffff" stroke-width="1.5" '
                f'data-tip="{html.escape(lbl)}: {html.escape(_format_num(val))} ({pct})">'
                f"<title>{html.escape(lbl)}: {html.escape(_format_num(val))} ({pct})</title></path>"
            )
        angle += sweep

    # Legend on the right
    ly = 44
    for i, (lbl, val) in enumerate(zip(labels, clean_vals, strict=True)):
        color = PALETTE[i % len(PALETTE)]
        pct = f"{(val / total) * 100:.1f}%"
        short_lbl = lbl if len(lbl) <= 24 else f"{lbl[:22]}…"
        parts.append(f'<rect x="340" y="{ly}" width="12" height="12" rx="2" fill="{color}" />')
        parts.append(
            f'<text x="360" y="{ly + 10}" font-size="12" fill="#1e293b">'
            f"{html.escape(short_lbl)} — {html.escape(_format_num(val))} ({pct})</text>"
        )
        ly += 24
        if ly > height - 20:
            break

    parts.append("</svg>")
    return "\n".join(parts)


def _wrap_chart_html(
    title: str,
    svg_markup: str,
    labels: list[str],
    series: list[dict[str, Any]],
) -> str:
    safe_title = html.escape(title)
    legend_items = "".join(
        f'<span class="leg"><i style="background:{PALETTE[i % len(PALETTE)]}"></i>'
        f"{html.escape(str(s['name']))}</span>"
        for i, s in enumerate(series)
    )
    head_cols = "".join(f"<th>{html.escape(str(s['name']))}</th>" for s in series)
    body_rows: list[str] = []
    for idx, lbl in enumerate(labels):
        vals_td = "".join(
            f'<td style="text-align:right">{html.escape(_format_num(s["values"][idx]))}</td>'
            for s in series
        )
        body_rows.append(f"<tr><td>{html.escape(lbl)}</td>{vals_td}</tr>")

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{safe_title}</title>
<style>
  body{{margin:0;padding:16px;font-family:system-ui,-apple-system,sans-serif;background:#f8fafc;color:#0f172a}}
  .card{{max-width:920px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.05)}}
  .hdr{{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:10px}}
  h1{{font-size:16px;margin:0;color:#0f172a}}
  .btn{{border:1px solid #cbd5e1;background:#f1f5f9;color:#0f172a;padding:6px 10px;border-radius:8px;font-size:12px;cursor:pointer}}
  .legend{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:10px;font-size:12px;color:#334155}}
  .leg{{display:inline-flex;align-items:center;gap:6px}}
  .leg i{{display:inline-block;width:10px;height:10px;border-radius:2px}}
  .tip{{min-height:20px;font-size:12px;color:#1d4ed8;margin-top:6px;font-weight:500}}
  table{{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}}
  th,td{{padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:left}}
  th{{background:#f8fafc;font-weight:600}}
  .hidden{{display:none}}
</style>
</head>
<body>
<div class="card">
  <div class="hdr">
    <h1>{safe_title}</h1>
    <button class="btn" type="button" onclick="document.getElementById('tbl').classList.toggle('hidden')">Tampilkan / Sembunyikan Tabel Data</button>
  </div>
  <div class="legend">{legend_items}</div>
  <div id="chart-wrap">{svg_markup}</div>
  <div id="tip" class="tip">Arahkan kursor ke elemen grafik untuk detail nilai.</div>
  <div id="tbl" class="hidden">
    <table><thead><tr><th>Kategori</th>{head_cols}</tr></thead><tbody>{"".join(body_rows)}</tbody></table>
  </div>
</div>
<script>
  const tip = document.getElementById('tip');
  document.getElementById('chart-wrap').addEventListener('mouseover', (e) => {{
    const t = e.target.closest('[data-tip]');
    if (t) tip.textContent = t.getAttribute('data-tip');
  }});
</script>
</body>
</html>"""


def _render_interactive_table_html(
    title: str,
    headers: list[str],
    rows: list[list[Any]],
) -> str:
    safe_title = html.escape(title)
    ths = "".join(
        f'<th onclick="sortCol({i})" title="Klik untuk urutkan">{html.escape(h)} &#8597;</th>'
        for i, h in enumerate(headers)
    )
    trs: list[str] = []
    for row in rows:
        padded = list(row) + [""] * max(0, len(headers) - len(row))
        tds = "".join(f"<td>{html.escape(str(cell))}</td>" for cell in padded[: len(headers)])
        trs.append(f"<tr>{tds}</tr>")

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{safe_title}</title>
<style>
  body{{margin:0;padding:16px;font-family:system-ui,-apple-system,sans-serif;background:#f8fafc;color:#0f172a}}
  .card{{max-width:960px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:18px}}
  .bar{{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px}}
  h1{{font-size:16px;margin:0}}
  input{{padding:7px 10px;border:1px solid #cbd5e1;border-radius:8px;font-size:13px;min-width:220px}}
  .wrap{{overflow-x:auto}}
  table{{width:100%;border-collapse:collapse;font-size:13px}}
  th,td{{padding:8px 10px;border-bottom:1px solid #e2e8f0;text-align:left}}
  th{{background:#f1f5f9;cursor:pointer;user-select:none;white-space:nowrap}}
  tr:hover td{{background:#f8fafc}}
  .meta{{margin-top:8px;font-size:12px;color:#475569}}
</style>
</head>
<body>
<div class="card">
  <div class="bar">
    <h1>{safe_title}</h1>
    <input id="q" type="search" placeholder="Cari isi tabel..." oninput="filterRows()" />
  </div>
  <div class="wrap">
    <table id="t"><thead><tr>{ths}</tr></thead><tbody>{"".join(trs)}</tbody></table>
  </div>
  <div id="meta" class="meta">Total baris: {len(rows)}</div>
</div>
<script>
  let asc = true, lastCol = -1;
  function filterRows() {{
    const q = document.getElementById('q').value.toLowerCase();
    const rows = document.querySelectorAll('#t tbody tr');
    let shown = 0;
    rows.forEach(r => {{
      const ok = r.textContent.toLowerCase().includes(q);
      r.style.display = ok ? '' : 'none';
      if (ok) shown++;
    }});
    document.getElementById('meta').textContent = 'Menampilkan ' + shown + ' dari ' + rows.length + ' baris';
  }}
  function sortCol(idx) {{
    const tbody = document.querySelector('#t tbody');
    const rows = Array.from(tbody.querySelectorAll('tr'));
    asc = (lastCol === idx) ? !asc : true;
    lastCol = idx;
    rows.sort((a, b) => {{
      const ta = a.children[idx].textContent.trim();
      const tb = b.children[idx].textContent.trim();
      const na = Number(ta.replace(/\\./g, '').replace(',', '.'));
      const nb = Number(tb.replace(/\\./g, '').replace(',', '.'));
      const cmp = (!Number.isNaN(na) && !Number.isNaN(nb)) ? (na - nb) : ta.localeCompare(tb, 'id');
      return asc ? cmp : -cmp;
    }});
    rows.forEach(r => tbody.appendChild(r));
  }}
</script>
</body>
</html>"""


def _render_mermaid_diagram(
    diagram_type: str,
    direction: str,
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
) -> str:
    if not nodes:
        raise VisualizationInputError("nodes wajib diisi minimal 1 elemen untuk diagram.")

    id_map: dict[str, str] = {}
    for idx, node in enumerate(nodes, start=1):
        raw_id = str(node.get("id", f"n{idx}")).strip() or f"n{idx}"
        safe_id = _sanitize_mermaid_id(raw_id, f"N{idx}")
        while safe_id in id_map.values():
            safe_id = f"{safe_id}_{idx}"
        id_map[raw_id] = safe_id

    if diagram_type == "sequence":
        lines = ["sequenceDiagram"]
        for node in nodes:
            raw_id = str(node.get("id", "")).strip()
            safe_id = id_map.get(raw_id, _sanitize_mermaid_id(raw_id, "P"))
            lbl = _escape_mermaid_label(node.get("label", raw_id))
            lines.append(f'    participant {safe_id} as "{lbl}"')
        for edge in edges:
            src = id_map.get(str(edge.get("from", "")).strip())
            dst = id_map.get(str(edge.get("to", "")).strip())
            if not src or not dst:
                continue
            lbl = _escape_mermaid_label(edge.get("label", "proses"))
            lines.append(f"    {src}->>{dst}: {lbl}")
        return "\n".join(lines)

    # flowchart or hierarchy
    lines = [f"flowchart {direction}"]
    for node in nodes:
        raw_id = str(node.get("id", "")).strip()
        safe_id = id_map[raw_id]
        lbl = _escape_mermaid_label(node.get("label", raw_id))
        lines.append(f'    {safe_id}["{lbl}"]')
    for edge in edges:
        src = id_map.get(str(edge.get("from", "")).strip())
        dst = id_map.get(str(edge.get("to", "")).strip())
        if not src or not dst:
            continue
        raw_lbl = str(edge.get("label", "")).strip()
        if raw_lbl:
            lines.append(f'    {src} -->|"{_escape_mermaid_label(raw_lbl)}"| {dst}')
        else:
            lines.append(f"    {src} --> {dst}")
    return "\n".join(lines)


def generate_visualization(arguments: dict[str, Any]) -> dict[str, Any]:
    """Bangun kode visualisasi siap render untuk panel Artifacts LibreChat."""
    kind = str(arguments.get("kind", "")).strip().lower()
    if kind not in VALID_KINDS:
        raise VisualizationInputError("kind harus salah satu dari: chart, table, diagram.")

    title = str(arguments.get("title", "")).strip() or "Visualisasi Satria AI"
    artifact_id = _sanitize_identifier(arguments.get("artifact_id"))

    if kind == "chart":
        chart_type = str(arguments.get("chart_type", "bar")).strip().lower()
        if chart_type not in VALID_CHART_TYPES:
            raise VisualizationInputError("chart_type harus salah satu dari: bar, line, pie, doughnut.")
        raw_labels = arguments.get("labels")
        raw_series = arguments.get("series")
        if not isinstance(raw_labels, list) or not raw_labels:
            raise VisualizationInputError("labels wajib berupa array non-kosong untuk chart.")
        if not isinstance(raw_series, list) or not raw_series:
            raise VisualizationInputError("series wajib berupa array non-kosong untuk chart.")

        labels = [str(item) for item in raw_labels]
        clean_series: list[dict[str, Any]] = []
        for idx, s in enumerate(raw_series):
            if not isinstance(s, dict):
                raise VisualizationInputError("Setiap item series harus berupa objek {name, values}.")
            vals = s.get("values")
            if not isinstance(vals, list) or len(vals) != len(labels):
                raise VisualizationInputError(
                    "Panjang series.values harus sama dengan panjang labels."
                )
            clean_series.append(
                {
                    "name": str(s.get("name") or f"Seri {idx + 1}"),
                    "values": [_coerce_float(v) for v in vals],
                }
            )

        if chart_type in {"pie", "doughnut"}:
            svg_markup = _render_pie_or_doughnut_svg(
                chart_type, labels, clean_series[0]["values"]
            )
        else:
            svg_markup = _render_bar_or_line_svg(chart_type, labels, clean_series)

        code = _wrap_chart_html(title, svg_markup, labels, clean_series)
        artifact_mime = "text/html"
    elif kind == "table":
        raw_headers = arguments.get("labels")
        raw_rows = arguments.get("rows")
        if not isinstance(raw_headers, list) or not raw_headers:
            raise VisualizationInputError("labels (header kolom) wajib diisi untuk table.")
        if not isinstance(raw_rows, list) or not raw_rows:
            raise VisualizationInputError("rows wajib berupa array non-kosong untuk table.")
        headers = [str(h) for h in raw_headers]
        rows = [list(r) if isinstance(r, list) else [r] for r in raw_rows]
        code = _render_interactive_table_html(title, headers, rows)
        artifact_mime = "text/html"
    else:
        diagram_type = str(arguments.get("diagram_type", "flowchart")).strip().lower()
        if diagram_type not in VALID_DIAGRAM_TYPES:
            raise VisualizationInputError(
                "diagram_type harus salah satu dari: flowchart, sequence, hierarchy."
            )
        direction = str(arguments.get("direction", "TD")).strip().upper()
        if direction not in VALID_DIRECTIONS:
            direction = "TD"
        raw_nodes = arguments.get("nodes")
        raw_edges = arguments.get("edges") or []
        if not isinstance(raw_nodes, list) or not raw_nodes:
            raise VisualizationInputError("nodes wajib berupa array non-kosong untuk diagram.")
        if not isinstance(raw_edges, list):
            raise VisualizationInputError("edges harus berupa array.")
        nodes = [n for n in raw_nodes if isinstance(n, dict)]
        edges = [e for e in raw_edges if isinstance(e, dict)]
        code = _render_mermaid_diagram(diagram_type, direction, nodes, edges)
        artifact_mime = "application/vnd.mermaid"

    return {
        "status": "ok",
        "kind": kind,
        "artifact_mime": artifact_mime,
        "artifact_identifier": artifact_id,
        "title": title,
        "code": code,
        "artifact_fence_hint": (
            f':::artifact{{identifier="{artifact_id}" type="{artifact_mime}" title="{title}"}}\n'
            f"{code}\n"
            ":::"
        ),
        "usage_note": (
            "Render isi `code` ke panel Artifacts LibreChat memakai `identifier` yang sama "
            "agar revisi memperbarui panel secara in-place."
        ),
    }
