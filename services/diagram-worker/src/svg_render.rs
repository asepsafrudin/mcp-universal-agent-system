use std::fmt::Write as _;

use plotters::prelude::*;

use crate::layout::{
    BLOCK_PADDING, ComposedLayout, MeasuredBlock, MeasuredFlowNetwork, MeasuredIsoLayer,
    MeasuredMatrix, MeasuredPrimitive, MeasuredQuadrant, MeasuredStatChart,
    MeasuredStructuredGraph, MeasuredTimelineEvent, OUTER_PADDING,
};
use crate::schema::{OutputMode, OverflowInfo, WorkerResponse};

const FONT_STACK: &str = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif";

pub fn escape_xml(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    for ch in input.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&#39;"),
            _ => out.push(ch),
        }
    }
    out
}

/// Memastikan SVG bebas tag `<script>`, event handler `on*=`, dan URI eksternal.
pub fn sanitize_svg(svg: &str) -> Result<String, String> {
    let lower = svg
        .to_ascii_lowercase()
        .replace(r#"xmlns="http://www.w3.org/2000/svg""#, "");
    if lower.contains("<script") || lower.contains("</script") {
        return Err("SVG mengandung tag <script> terlarang".to_string());
    }
    if lower.contains("http://") || lower.contains("https://") {
        return Err("SVG mengandung URI eksternal terlarang".to_string());
    }
    for evt in ["onload=", "onclick=", "onerror=", "onmouseover="] {
        if lower.contains(evt) {
            return Err(format!("SVG mengandung event handler terlarang: {evt}"));
        }
    }
    Ok(svg.to_string())
}

fn tone_colors(tone: Option<&str>) -> (&'static str, &'static str, &'static str) {
    match tone.map(str::to_ascii_lowercase).as_deref() {
        Some("danger" | "alert" | "merah") => ("#fef2f2", "#ef4444", "#991b1b"),
        Some("warning" | "kuning") => ("#fffbeb", "#f59e0b", "#92400e"),
        Some("success" | "hijau") => ("#ecfdf5", "#10b981", "#065f46"),
        _ => ("#f8fafc", "#1d4ed8", "#0f172a"),
    }
}

fn render_callout_block(
    out: &mut String,
    block: &MeasuredBlock,
    title: Option<&str>,
    cards: &[crate::layout::MeasuredCard],
) {
    let mut y_cursor = BLOCK_PADDING;
    if let Some(t) = title.filter(|s| !s.trim().is_empty()) {
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" font-size="15" font-weight="700" fill="#0f172a">{}</text>"##,
            BLOCK_PADDING,
            y_cursor + 16,
            escape_xml(t)
        );
        y_cursor += 28;
    }

    let cols = cards.len().clamp(1, 4);
    for (idx, card) in cards.iter().enumerate() {
        let row_idx = idx / cols;
        let cy = y_cursor + (row_idx as u32) * (card.height + 12);
        let (bg, accent, val_color) = tone_colors(card.tone.as_deref());

        let _ = writeln!(
            out,
            r##"<rect x="{}" y="{}" width="{}" height="{}" rx="8" fill="{}" stroke="#e2e8f0" stroke-width="1"/>"##,
            card.x, cy, card.width, card.height, bg
        );
        let _ = writeln!(
            out,
            r#"<rect x="{}" y="{}" width="4" height="{}" rx="2" fill="{}"/>"#,
            card.x, cy, card.height, accent
        );

        let mut ty = cy + 22;
        for line in &card.label_lines {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="12" font-weight="600" fill="#475569">{}</text>"##,
                card.x + 14,
                ty,
                escape_xml(line)
            );
            ty += 18;
        }
        ty += 4;
        for line in &card.value_lines {
            let _ = writeln!(
                out,
                r#"<text x="{}" y="{}" font-size="20" font-weight="700" fill="{}">{}</text>"#,
                card.x + 14,
                ty,
                val_color,
                escape_xml(line)
            );
            ty += 26;
        }
        for line in &card.note_lines {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="11" fill="#64748b">{}</text>"##,
                card.x + 14,
                ty,
                escape_xml(line)
            );
            ty += 16;
        }
    }
    let _ = block;
}

fn render_matrix_block(out: &mut String, matrix: &MeasuredMatrix, base_font: u32) {
    let mut y_cursor = BLOCK_PADDING;
    if let Some(t) = matrix.title.as_deref().filter(|s| !s.trim().is_empty()) {
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" font-size="15" font-weight="700" fill="#0f172a">{}</text>"##,
            BLOCK_PADDING,
            y_cursor + 16,
            escape_xml(t)
        );
        y_cursor += 30;
    }

    let line_h = base_font + 6;
    let total_table_w: u32 = matrix.col_widths.iter().sum();

    if matrix.header_height > 0 {
        let _ = writeln!(
            out,
            r##"<rect x="{}" y="{}" width="{}" height="{}" rx="4" fill="#1e293b"/>"##,
            BLOCK_PADDING, y_cursor, total_table_w, matrix.header_height
        );
        let mut cx = BLOCK_PADDING;
        for (col_idx, lines) in matrix.header_cells.iter().enumerate() {
            let w = matrix.col_widths.get(col_idx).copied().unwrap_or(100);
            let mut ty = y_cursor + base_font + 6;
            for line in lines {
                let _ = writeln!(
                    out,
                    r##"<text x="{}" y="{}" font-size="{}" font-weight="700" fill="#ffffff">{}</text>"##,
                    cx + 10,
                    ty,
                    base_font,
                    escape_xml(line)
                );
                ty += line_h;
            }
            cx += w;
        }
        y_cursor += matrix.header_height;
    }

    for (row_idx, (cells, row_h)) in matrix.body_rows.iter().enumerate() {
        let fill = if row_idx % 2 == 0 {
            "#ffffff"
        } else {
            "#f8fafc"
        };
        let _ = writeln!(
            out,
            r##"<rect x="{}" y="{}" width="{}" height="{}" fill="{}" stroke="#e2e8f0" stroke-width="1"/>"##,
            BLOCK_PADDING, y_cursor, total_table_w, row_h, fill
        );
        let mut cx = BLOCK_PADDING;
        for (col_idx, lines) in cells.iter().enumerate() {
            let w = matrix.col_widths.get(col_idx).copied().unwrap_or(100);
            let mut ty = y_cursor + base_font + 6;
            for line in lines {
                let _ = writeln!(
                    out,
                    r##"<text x="{}" y="{}" font-size="{}" fill="#1e293b">{}</text>"##,
                    cx + 10,
                    ty,
                    base_font,
                    escape_xml(line)
                );
                ty += line_h;
            }
            cx += w;
        }
        y_cursor += *row_h;
    }
}

fn status_badge_colors(status: Option<&str>) -> (&'static str, &'static str) {
    match status.map(str::to_ascii_lowercase).as_deref() {
        Some("selesai" | "done" | "ok" | "setuju") => ("#dcfce7", "#166534"),
        Some("terlambat" | "lewat_sla" | "tolak" | "danger") => ("#fee2e2", "#991b1b"),
        Some("proses" | "pending" | "warning") => ("#fef3c7", "#92400e"),
        _ => ("#e0f2fe", "#075985"),
    }
}

fn iso_palette(idx: usize, tone: Option<&str>) -> (&'static str, &'static str, &'static str) {
    if let Some(t) = tone.map(str::to_ascii_lowercase) {
        match t.as_str() {
            "danger" | "merah" => return ("#fca5a5", "#ef4444", "#dc2626"),
            "warning" | "kuning" => return ("#fcd34d", "#f59e0b", "#d97706"),
            "success" | "hijau" => return ("#6ee7b7", "#10b981", "#059669"),
            "slate" | "netral" => return ("#cbd5e1", "#94a3b8", "#64748b"),
            _ => {}
        }
    }
    match idx % 4 {
        0 => ("#93c5fd", "#3b82f6", "#2563eb"),
        1 => ("#a5b4fc", "#6366f1", "#4f46e5"),
        2 => ("#6ee7b7", "#10b981", "#059669"),
        _ => ("#fcd34d", "#f59e0b", "#d97706"),
    }
}

fn render_isometric_block(
    out: &mut String,
    block_width: u32,
    title: Option<&str>,
    layers: &[MeasuredIsoLayer],
    layer_step: u32,
    base_font: u32,
) {
    let mut y_cursor = BLOCK_PADDING;
    if let Some(t) = title.filter(|s| !s.trim().is_empty()) {
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" font-size="15" font-weight="700" fill="#0f172a">{}</text>"##,
            BLOCK_PADDING,
            y_cursor + 16,
            escape_xml(t)
        );
        y_cursor += 30;
    }

    if layers.is_empty() {
        return;
    }

    let iso_cx = BLOCK_PADDING + ((block_width.saturating_sub(BLOCK_PADDING * 2)) / 4).max(120);
    let rx = 110i32;
    let ry = 36i32;
    let depth = 22i32;
    let label_x = iso_cx + (rx as u32) + 34;

    // Gambar dari lapisan terbawah ke teratas agar tumpang tindih 2.5D benar
    let n = layers.len();
    for rev_i in (0..n).rev() {
        let layer = &layers[rev_i];
        let cy = (y_cursor + 44 + (rev_i as u32) * layer_step) as i32;
        let cx = iso_cx as i32;
        let (top_c, left_c, right_c) = iso_palette(rev_i, layer.tone.as_deref());

        let top_pts = format!(
            "{},{} {},{} {},{} {},{}",
            cx,
            cy - ry,
            cx + rx,
            cy,
            cx,
            cy + ry,
            cx - rx,
            cy
        );
        let left_pts = format!(
            "{},{} {},{} {},{} {},{}",
            cx - rx,
            cy,
            cx,
            cy + ry,
            cx,
            cy + ry + depth,
            cx - rx,
            cy + depth
        );
        let right_pts = format!(
            "{},{} {},{} {},{} {},{}",
            cx,
            cy + ry,
            cx + rx,
            cy,
            cx + rx,
            cy + depth,
            cx,
            cy + ry + depth
        );

        let _ = writeln!(
            out,
            r##"<polygon points="{}" fill="{}" stroke="#ffffff" stroke-width="1.5"/>"##,
            left_pts, left_c
        );
        let _ = writeln!(
            out,
            r##"<polygon points="{}" fill="{}" stroke="#ffffff" stroke-width="1.5"/>"##,
            right_pts, right_c
        );
        let _ = writeln!(
            out,
            r##"<polygon points="{}" fill="{}" stroke="#ffffff" stroke-width="1.5"/>"##,
            top_pts, top_c
        );

        let _ = writeln!(
            out,
            r##"<line x1="{}" y1="{}" x2="{}" y2="{}" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="3,3"/>"##,
            cx + rx + 4,
            cy,
            label_x.saturating_sub(8),
            cy
        );

        let mut ty = cy - 2;
        for line in &layer.label_lines {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="{}" font-weight="700" fill="#0f172a">{}</text>"##,
                label_x,
                ty,
                base_font,
                escape_xml(line)
            );
            ty += (base_font + 4) as i32;
        }
        for line in &layer.sublabel_lines {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="{}" fill="#475569">{}</text>"##,
                label_x,
                ty,
                base_font.saturating_sub(2),
                escape_xml(line)
            );
            ty += (base_font + 2) as i32;
        }
    }
}

fn render_timeline_block(
    out: &mut String,
    block_width: u32,
    title: Option<&str>,
    horizontal: bool,
    events: &[MeasuredTimelineEvent],
    max_card_height: u32,
    base_font: u32,
) {
    let mut y_cursor = BLOCK_PADDING;
    if let Some(t) = title.filter(|s| !s.trim().is_empty()) {
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" font-size="15" font-weight="700" fill="#0f172a">{}</text>"##,
            BLOCK_PADDING,
            y_cursor + 16,
            escape_xml(t)
        );
        y_cursor += 30;
    }

    if events.is_empty() {
        return;
    }

    let inner_w = block_width.saturating_sub(BLOCK_PADDING * 2);
    let line_h = base_font + 6;

    if horizontal {
        let count = events.len() as u32;
        let gap = 12u32;
        let card_w = (inner_w.saturating_sub(gap * count.saturating_sub(1)) / count).max(110);
        let axis_y = y_cursor + 20;
        let start_x = BLOCK_PADDING + card_w / 2;
        let end_x = BLOCK_PADDING + (count - 1) * (card_w + gap) + card_w / 2;
        if end_x > start_x {
            let _ = writeln!(
                out,
                r##"<line x1="{}" y1="{}" x2="{}" y2="{}" stroke="#cbd5e1" stroke-width="3"/>"##,
                start_x, axis_y, end_x, axis_y
            );
        }

        for (idx, ev) in events.iter().enumerate() {
            let cx = BLOCK_PADDING + (idx as u32) * (card_w + gap);
            let mid_x = cx + card_w / 2;
            let (badge_bg, badge_fg) = status_badge_colors(ev.status.as_deref());

            let _ = writeln!(
                out,
                r##"<circle cx="{}" cy="{}" r="7" fill="{}" stroke="#1e293b" stroke-width="2"/>"##,
                mid_x, axis_y, badge_bg
            );
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" text-anchor="middle" font-size="11" font-weight="700" fill="#334155">{}</text>"##,
                mid_x,
                axis_y.saturating_sub(12),
                escape_xml(&ev.date)
            );

            let card_y = axis_y + 18;
            let _ = writeln!(
                out,
                r##"<rect x="{}" y="{}" width="{}" height="{}" rx="8" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>"##,
                cx, card_y, card_w, max_card_height
            );

            let mut ty = card_y + 20;
            if let Some(actor) = ev.actor.as_deref().filter(|a| !a.trim().is_empty()) {
                let _ = writeln!(
                    out,
                    r##"<text x="{}" y="{}" font-size="11" font-weight="700" fill="{}">{}</text>"##,
                    cx + 10,
                    ty,
                    badge_fg,
                    escape_xml(actor)
                );
                ty += 18;
            }
            for line in &ev.label_lines {
                let _ = writeln!(
                    out,
                    r##"<text x="{}" y="{}" font-size="{}" fill="#0f172a">{}</text>"##,
                    cx + 10,
                    ty,
                    base_font.saturating_sub(1),
                    escape_xml(line)
                );
                ty += line_h;
            }
        }
        return;
    }

    // Orientasi Vertikal
    let axis_x = BLOCK_PADDING + 116;
    let card_x = axis_x + 22;
    let card_w = inner_w.saturating_sub(138).max(160);
    let mut cy = y_cursor;
    let total_v: u32 = events.iter().map(|e| e.card_height + 14).sum();
    if total_v > 24 {
        let _ = writeln!(
            out,
            r##"<line x1="{}" y1="{}" x2="{}" y2="{}" stroke="#cbd5e1" stroke-width="2.5"/>"##,
            axis_x,
            cy + 18,
            axis_x,
            cy + total_v.saturating_sub(24)
        );
    }

    for ev in events {
        let (badge_bg, badge_fg) = status_badge_colors(ev.status.as_deref());
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" text-anchor="end" font-size="12" font-weight="700" fill="#334155">{}</text>"##,
            axis_x.saturating_sub(14),
            cy + 22,
            escape_xml(&ev.date)
        );
        let _ = writeln!(
            out,
            r##"<circle cx="{}" cy="{}" r="6.5" fill="{}" stroke="#1e293b" stroke-width="2"/>"##,
            axis_x,
            cy + 18,
            badge_bg
        );
        let _ = writeln!(
            out,
            r##"<rect x="{}" y="{}" width="{}" height="{}" rx="8" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>"##,
            card_x, cy, card_w, ev.card_height
        );

        let mut ty = cy + 22;
        if let Some(actor) = ev.actor.as_deref().filter(|a| !a.trim().is_empty()) {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="12" font-weight="700" fill="{}">{}</text>"##,
                card_x + 12,
                ty,
                badge_fg,
                escape_xml(actor)
            );
            ty += 20;
        }
        for line in &ev.label_lines {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="{}" fill="#0f172a">{}</text>"##,
                card_x + 12,
                ty,
                base_font,
                escape_xml(line)
            );
            ty += line_h;
        }
        cy += ev.card_height + 14;
    }
}

fn render_quadrant_block(out: &mut String, block_width: u32, q: &MeasuredQuadrant, base_font: u32) {
    let mut y_cursor = BLOCK_PADDING;
    if let Some(t) = q.title.as_deref().filter(|s| !s.trim().is_empty()) {
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" font-size="15" font-weight="700" fill="#0f172a">{}</text>"##,
            BLOCK_PADDING,
            y_cursor + 16,
            escape_xml(t)
        );
        y_cursor += 30;
    }

    let left_margin = BLOCK_PADDING + 26;
    let inner_w = block_width.saturating_sub(BLOCK_PADDING * 2 + 36);
    let cell_w = (inner_w.saturating_sub(12) / 2).max(140);
    let grid_h = q.row_heights[0] + q.row_heights[1] + 12;
    let line_h = base_font + 5;

    // Label sumbu Y (vertikal) & sumbu X (horizontal)
    let y_mid = y_cursor + grid_h / 2;
    let _ = writeln!(
        out,
        r##"<text x="{}" y="{}" transform="rotate(-90 {} {})" text-anchor="middle" font-size="12" font-weight="700" fill="#334155">{}</text>"##,
        BLOCK_PADDING + 12,
        y_mid,
        BLOCK_PADDING + 12,
        y_mid,
        escape_xml(&q.y_axis_label)
    );
    let _ = writeln!(
        out,
        r##"<text x="{}" y="{}" text-anchor="middle" font-size="12" font-weight="700" fill="#334155">{}</text>"##,
        left_margin + cell_w + 6,
        y_cursor + grid_h + 24,
        escape_xml(&q.x_axis_label)
    );

    let default_tones = ["warning", "success", "slate", "info"];
    for (idx, cell_opt) in q.cells.iter().enumerate() {
        let col = (idx % 2) as u32;
        let row = idx / 2;
        let cx = left_margin + col * (cell_w + 12);
        let cy = y_cursor + (row as u32) * (q.row_heights[0] + 12);
        let ch = q.row_heights[row];
        let tone = cell_opt
            .as_ref()
            .and_then(|c| c.tone.as_deref())
            .or(Some(default_tones[idx]));
        let (bg, accent, hdr_c) = tone_colors(tone);

        let _ = writeln!(
            out,
            r##"<rect x="{}" y="{}" width="{}" height="{}" rx="8" fill="{}" stroke="{}" stroke-width="1.2"/>"##,
            cx, cy, cell_w, ch, bg, accent
        );
        if let Some(cell) = cell_opt {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="13" font-weight="700" fill="{}">{}</text>"##,
                cx + 12,
                cy + 22,
                hdr_c,
                escape_xml(&cell.title)
            );
            let mut ty = cy + 42;
            for item_lines in &cell.items_lines {
                for (l_idx, line) in item_lines.iter().enumerate() {
                    let prefix = if l_idx == 0 { "• " } else { "  " };
                    let _ = writeln!(
                        out,
                        r##"<text x="{}" y="{}" font-size="{}" fill="#1e293b">{}{}</text>"##,
                        cx + 12,
                        ty,
                        base_font.saturating_sub(1),
                        prefix,
                        escape_xml(line)
                    );
                    ty += line_h;
                }
                ty += 4;
            }
        }
    }
}

fn rewrite_nested_svg_bounds(raw_svg: &str, x: u32, y: u32, w: u32, h: u32) -> String {
    let trimmed = raw_svg.trim();
    if let Some(open_end) = trimmed.find('>') {
        let open_tag = &trimmed[..open_end];
        let rest = &trimmed[open_end..];
        let mut attrs = String::new();
        // Pertahankan viewBox bila ada
        if let Some(vb_start) = open_tag.find("viewBox=\"")
            && let Some(vb_end) = open_tag[vb_start + 9..].find('"')
        {
            let vb = &open_tag[vb_start + 9..vb_start + 9 + vb_end];
            let _ = write!(attrs, r#" viewBox="{}""#, escape_xml(vb));
        }
        return format!(
            r#"<svg xmlns="http://www.w3.org/2000/svg" x="{x}" y="{y}" width="{w}" height="{h}"{attrs} preserveAspectRatio="xMidYMid meet"{rest}"#
        );
    }
    trimmed.to_string()
}

fn render_flow_network_block(out: &mut String, flow: &MeasuredFlowNetwork) {
    let mut y_cursor = BLOCK_PADDING;
    if let Some(t) = flow.title.as_deref().filter(|s| !s.trim().is_empty()) {
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" font-size="15" font-weight="700" fill="#0f172a">{}</text>"##,
            BLOCK_PADDING,
            y_cursor + 16,
            escape_xml(t)
        );
        y_cursor += 30;
    }
    let nested = rewrite_nested_svg_bounds(
        &flow.raw_svg,
        BLOCK_PADDING,
        y_cursor,
        flow.render_w,
        flow.render_h,
    );
    let _ = writeln!(out, "{nested}");
}

fn render_structured_graph_block(
    out: &mut String,
    block_width: u32,
    sg: &MeasuredStructuredGraph,
    base_font: u32,
) {
    let mut y_cursor = BLOCK_PADDING;
    if let Some(t) = sg.title.as_deref().filter(|s| !s.trim().is_empty()) {
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" font-size="15" font-weight="700" fill="#0f172a">{}</text>"##,
            BLOCK_PADDING,
            y_cursor + 16,
            escape_xml(t)
        );
        y_cursor += 30;
    }

    let inner_w = f64::from(block_width.saturating_sub(BLOCK_PADDING * 2));
    let x_pad = f64::from(BLOCK_PADDING) + ((inner_w - f64::from(sg.render_w)).max(0.0) / 2.0);
    let y_pad = f64::from(y_cursor);
    let sc = sg.scale;

    let tx = |vx: f64| -> f64 { x_pad + (vx + sg.offset_x) * sc };
    let ty = |vy: f64| -> f64 { y_pad + (vy + sg.offset_y) * sc };

    // 1. Render group containers terlebih dahulu (di belakang node)
    for g in &sg.groups {
        let (bg, border, fg) = tone_colors(g.tone.as_deref());
        let gx = tx(g.x);
        let gy = ty(g.y);
        let gw = (g.width * sc).max(40.0);
        let gh = (g.height * sc).max(32.0);
        let _ = writeln!(
            out,
            r##"<rect x="{gx:.1}" y="{gy:.1}" width="{gw:.1}" height="{gh:.1}" rx="10" fill="{bg}" fill-opacity="0.45" stroke="{border}" stroke-width="1.5" stroke-dasharray="5 3"/>"##
        );
        let _ = writeln!(
            out,
            r##"<text x="{:.1}" y="{:.1}" font-size="12" font-weight="700" fill="{fg}">{}</text>"##,
            gx + 10.0,
            gy + 17.0,
            escape_xml(&g.label)
        );
    }

    // 2. Render edges (polyline + arrowhead deterministik)
    for edge in &sg.edges {
        if edge.points.len() >= 2 {
            let pts: Vec<String> = edge
                .points
                .iter()
                .map(|(px, py)| format!("{:.1},{:.1}", tx(*px), ty(*py)))
                .collect();
            let _ = writeln!(
                out,
                r##"<polyline points="{}" fill="none" stroke="#475569" stroke-width="1.6" stroke-linejoin="round"/>"##,
                pts.join(" ")
            );
            let (p0x, p0y) = edge.points[edge.points.len() - 2];
            let (p1x, p1y) = edge.points[edge.points.len() - 1];
            let ax = tx(p1x);
            let ay = ty(p1y);
            let dx = ax - tx(p0x);
            let dy = ay - ty(p0y);
            let len = (dx * dx + dy * dy).sqrt().max(1.0);
            let ux = dx / len;
            let uy = dy / len;
            let back = 8.0;
            let wing = 4.0;
            let bx = ax - ux * back;
            let by = ay - uy * back;
            let lx = bx - uy * wing;
            let ly = by + ux * wing;
            let rx = bx + uy * wing;
            let ry = by - ux * wing;
            let _ = writeln!(
                out,
                r##"<polygon points="{ax:.1},{ay:.1} {lx:.1},{ly:.1} {rx:.1},{ry:.1}" fill="#475569"/>"##
            );
        }
        if let (Some(lbl), Some((lx, ly))) = (edge.label.as_deref(), edge.label_anchor) {
            let cx = tx(lx);
            let cy = ty(ly);
            let pill_w = ((lbl.chars().count() as f64) * 6.5 + 12.0).max(28.0);
            let _ = writeln!(
                out,
                r##"<rect x="{:.1}" y="{:.1}" width="{pill_w:.1}" height="18" rx="4" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>"##,
                cx - pill_w / 2.0,
                cy - 9.0
            );
            let _ = writeln!(
                out,
                r##"<text x="{cx:.1}" y="{:.1}" text-anchor="middle" font-size="11" font-weight="600" fill="#334155">{}</text>"##,
                cy + 4.0,
                escape_xml(lbl)
            );
        }
    }

    // 3. Render nodes
    let font_sz = base_font.saturating_sub(1).max(11);
    let line_h = f64::from(font_sz + 4) * sc.clamp(0.75, 1.05);
    for node in &sg.nodes {
        let (bg, border, fg) = tone_colors(node.tone.as_deref());
        let nx = tx(node.x);
        let ny = ty(node.y);
        let nw = (node.width * sc).max(50.0);
        let nh = (node.height * sc).max(28.0);
        let _ = writeln!(
            out,
            r##"<rect x="{nx:.1}" y="{ny:.1}" width="{nw:.1}" height="{nh:.1}" rx="8" fill="{bg}" stroke="{border}" stroke-width="1.5"/>"##
        );
        let total_text_h = (node.label_lines.len() as f64) * line_h;
        let start_y = ny + (nh - total_text_h) / 2.0 + line_h * 0.78;
        let cx = nx + nw / 2.0;
        let scaled_font = (f64::from(font_sz) * sc.clamp(0.78, 1.0)).round() as u32;
        for (idx, line) in node.label_lines.iter().enumerate() {
            let ly = start_y + (idx as f64) * line_h;
            let _ = writeln!(
                out,
                r##"<text x="{cx:.1}" y="{ly:.1}" text-anchor="middle" font-size="{scaled_font}" font-weight="600" fill="{fg}">{}</text>"##,
                escape_xml(line)
            );
        }
    }
}

fn render_stat_chart_block(out: &mut String, chart: &MeasuredStatChart) -> Result<(), String> {
    let mut y_cursor = BLOCK_PADDING;
    if let Some(t) = chart.title.as_deref().filter(|s| !s.trim().is_empty()) {
        let _ = writeln!(
            out,
            r##"<text x="{}" y="{}" font-size="15" font-weight="700" fill="#0f172a">{}</text>"##,
            BLOCK_PADDING,
            y_cursor + 16,
            escape_xml(t)
        );
        y_cursor += 30;
    }

    let mut chart_svg = String::new();
    let max_val = chart
        .data
        .series
        .iter()
        .flat_map(|s| s.values.iter().copied())
        .fold(0.0_f64, f64::max);
    let y_max = if max_val <= 0.0 { 10.0 } else { max_val * 1.15 };
    let x_count = chart
        .data
        .categories
        .len()
        .max(
            chart
                .data
                .series
                .iter()
                .map(|s| s.values.len())
                .max()
                .unwrap_or(1),
        )
        .max(1);

    let is_line = chart
        .data
        .chart_type
        .as_deref()
        .is_some_and(|t| t.eq_ignore_ascii_case("line"));

    let palette = [
        RGBColor(37, 99, 235),
        RGBColor(16, 185, 129),
        RGBColor(245, 158, 11),
        RGBColor(239, 68, 68),
    ];

    {
        let backend = SVGBackend::with_string(&mut chart_svg, (chart.chart_w, chart.chart_h));
        let root = backend.into_drawing_area();
        root.fill(&WHITE).map_err(|e| e.to_string())?;

        let mut builder = ChartBuilder::on(&root);
        builder
            .margin(14)
            .x_label_area_size(34)
            .y_label_area_size(48);

        let mut ctx = builder
            .build_cartesian_2d(0usize..x_count, 0.0_f64..y_max)
            .map_err(|e| e.to_string())?;

        let cats = &chart.data.categories;
        ctx.configure_mesh()
            .disable_x_mesh()
            .y_desc(chart.data.y_label.as_deref().unwrap_or(""))
            .x_labels(x_count.min(12))
            .x_label_formatter(&|idx| cats.get(*idx).cloned().unwrap_or_else(|| idx.to_string()))
            .label_style(("sans-serif", 11).into_font().color(&RGBColor(51, 65, 85)))
            .draw()
            .map_err(|e| e.to_string())?;

        let n_series = chart.data.series.len().max(1);
        for (s_idx, series) in chart.data.series.iter().enumerate() {
            let color = palette[s_idx % palette.len()];
            if is_line {
                ctx.draw_series(LineSeries::new(
                    series.values.iter().enumerate().map(|(i, v)| (i, *v)),
                    color.stroke_width(2),
                ))
                .map_err(|e| e.to_string())?
                .label(&series.name)
                .legend(move |(x, y)| PathElement::new(vec![(x, y), (x + 16, y)], color));
            } else {
                let slot_w = 0.72 / (n_series as f64);
                let offset = 0.14 + (s_idx as f64) * slot_w;
                ctx.draw_series(series.values.iter().enumerate().map(|(i, v)| {
                    let x0 = (i as f64) + offset;
                    let x1 = x0 + slot_w * 0.9;
                    let mut bar = Rectangle::new(
                        [(x0 as usize, 0.0), (x1.ceil() as usize, *v)],
                        color.filled(),
                    );
                    bar.set_margin(
                        0,
                        0,
                        (s_idx * 4) as u32,
                        ((n_series - 1 - s_idx) * 4) as u32,
                    );
                    bar
                }))
                .map_err(|e| e.to_string())?
                .label(&series.name)
                .legend(move |(x, y)| {
                    Rectangle::new([(x, y - 5), (x + 12, y + 5)], color.filled())
                });
            }
        }

        if !chart.data.series.is_empty() {
            ctx.configure_series_labels()
                .background_style(WHITE.mix(0.85))
                .border_style(RGBColor(203, 213, 225))
                .label_font(("sans-serif", 11))
                .draw()
                .map_err(|e| e.to_string())?;
        }
        root.present().map_err(|e| e.to_string())?;
    }

    let nested = rewrite_nested_svg_bounds(
        &chart_svg,
        BLOCK_PADDING,
        y_cursor,
        chart.chart_w,
        chart.chart_h,
    );
    let _ = writeln!(out, "{nested}");
    Ok(())
}

pub fn render_svg_response(layout: &ComposedLayout) -> WorkerResponse {
    if let Some(max_h) = layout.mode.max_height()
        && layout.total_height > max_h
    {
        let splits = layout.total_height.div_ceil(max_h).max(2);
        return WorkerResponse {
            ok: false,
            status: "overflow_detected".to_string(),
            width: layout.canvas_width,
            height: layout.total_height,
            svg: None,
            png_path: None,
            overflow: Some(OverflowInfo {
                current_height: layout.total_height,
                max_height: max_h,
                suggested_action: "split_into_slides".to_string(),
                recommended_splits: splits,
            }),
            error: None,
        };
    }

    let bg = match layout.mode {
        OutputMode::DocAttachment => "#ffffff",
        OutputMode::ChatbotCanvas | OutputMode::Presentation16x9 => "#f8fafc",
    };
    let render_h = layout.mode.max_height().unwrap_or(layout.total_height);
    let base_font = layout.mode.base_font_size();

    let mut out = String::with_capacity(4096);
    let _ = writeln!(
        out,
        r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {} {}" width="{}" height="{}" font-family="{}">"#,
        layout.canvas_width, render_h, layout.canvas_width, render_h, FONT_STACK
    );
    let _ = writeln!(
        out,
        r#"<rect x="0" y="0" width="{}" height="{}" fill="{}"/>"#,
        layout.canvas_width, render_h, bg
    );

    if layout.header_height > 0 {
        let mut hy = OUTER_PADDING + 22;
        for line in &layout.title_lines {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="22" font-weight="700" fill="#0f172a">{}</text>"##,
                OUTER_PADDING,
                hy,
                escape_xml(line)
            );
            hy += 30;
        }
        for line in &layout.subtitle_lines {
            let _ = writeln!(
                out,
                r##"<text x="{}" y="{}" font-size="14" fill="#475569">{}</text>"##,
                OUTER_PADDING,
                hy,
                escape_xml(line)
            );
            hy += 20;
        }
    }

    for block in &layout.blocks {
        let _ = writeln!(
            out,
            r#"<g id="block-{}" transform="translate({}, {})">"#,
            escape_xml(&block.block_id),
            block.x,
            block.y
        );
        let _ = writeln!(
            out,
            r##"<rect x="0" y="0" width="{}" height="{}" rx="12" fill="#ffffff" stroke="#cbd5e1" stroke-width="1"/>"##,
            block.width, block.height
        );

        match &block.content {
            MeasuredPrimitive::Callout { title, cards } => {
                render_callout_block(&mut out, block, title.as_deref(), cards);
            }
            MeasuredPrimitive::Matrix(matrix) => {
                render_matrix_block(&mut out, matrix, base_font);
            }
            MeasuredPrimitive::IsometricStack {
                title,
                layers,
                layer_step,
            } => {
                render_isometric_block(
                    &mut out,
                    block.width,
                    title.as_deref(),
                    layers,
                    *layer_step,
                    base_font,
                );
            }
            MeasuredPrimitive::Timeline {
                title,
                horizontal,
                events,
                max_card_height,
            } => {
                render_timeline_block(
                    &mut out,
                    block.width,
                    title.as_deref(),
                    *horizontal,
                    events,
                    *max_card_height,
                    base_font,
                );
            }
            MeasuredPrimitive::Quadrant(q) => {
                render_quadrant_block(&mut out, block.width, q, base_font);
            }
            MeasuredPrimitive::FlowNetwork(flow) => {
                render_flow_network_block(&mut out, flow);
            }
            MeasuredPrimitive::StructuredGraph(sg) => {
                render_structured_graph_block(&mut out, block.width, sg, base_font);
            }
            MeasuredPrimitive::StatChart(chart) => {
                if let Err(err) = render_stat_chart_block(&mut out, chart) {
                    return WorkerResponse::error(format!("Gagal render stat_chart: {err}"));
                }
            }
        }
        let _ = writeln!(out, "</g>");
    }
    let _ = writeln!(out, "</svg>");

    match sanitize_svg(&out) {
        Ok(clean) => WorkerResponse {
            ok: true,
            status: "ok".to_string(),
            width: layout.canvas_width,
            height: render_h,
            svg: Some(clean),
            png_path: None,
            overflow: None,
            error: None,
        },
        Err(err) => WorkerResponse::error(err),
    }
}

pub fn export_svg_to_png(svg: &str, mode: OutputMode, out_path: &str) -> Result<String, String> {
    let path = std::path::Path::new(out_path);
    if let Some(parent) = path.parent()
        && !parent.as_os_str().is_empty()
    {
        std::fs::create_dir_all(parent).map_err(|e| format!("Gagal membuat direktori PNG: {e}"))?;
    }

    let mut opt = resvg::usvg::Options::default();
    opt.fontdb_mut().load_system_fonts();
    let tree = resvg::usvg::Tree::from_str(svg, &opt)
        .map_err(|e| format!("Gagal parse SVG untuk PNG: {e}"))?;

    let scale = match mode {
        OutputMode::DocAttachment => 3.0_f32, // ~300 DPI untuk sisipan cetak
        OutputMode::Presentation16x9 => 2.0_f32, // 2560x1440 @2x
        OutputMode::ChatbotCanvas => 1.0_f32,
    };

    let size = tree.size();
    let width = ((size.width() * scale).ceil() as u32).max(1);
    let height = ((size.height() * scale).ceil() as u32).max(1);
    let mut pixmap = resvg::tiny_skia::Pixmap::new(width, height)
        .ok_or_else(|| "Gagal mengalokasikan buffer Pixmap PNG".to_string())?;
    let transform = resvg::tiny_skia::Transform::from_scale(scale, scale);
    resvg::render(&tree, transform, &mut pixmap.as_mut());
    pixmap
        .save_png(path)
        .map_err(|e| format!("Gagal menyimpan berkas PNG: {e}"))?;
    Ok(out_path.to_string())
}
