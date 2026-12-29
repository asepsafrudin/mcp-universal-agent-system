use std::collections::HashMap;
use std::sync::OnceLock;

use ab_glyph::{Font, FontArc, PxScale, ScaleFont};
use graphlay::{
    Direction as GlDirection, Edge as GlEdge, GraphBuilder as GlGraphBuilder,
    LayoutOptions as GlLayoutOptions, Node as GlNode, Point as GlPoint, Size as GlSize,
    layout as graphlay_layout,
};

use crate::schema::{
    BlockSpec, CalloutSummaryData, CanvasRequest, ChronologicalTimelineData, FlowNetworkData,
    IsometricStackData, OutputMode, PrimitiveKind, QuadrantMatrixData, StatChartData,
    StructuredGraphData, StructuredMatrixData,
};

#[derive(Debug, Clone)]
pub struct LayoutError {
    pub status: &'static str,
    pub message: String,
}

pub const OUTER_PADDING: u32 = 32;
pub const GRID_GUTTER: u32 = 20;
pub const BLOCK_PADDING: u32 = 16;

#[derive(Debug, Clone)]
pub struct MeasuredCard {
    pub label_lines: Vec<String>,
    pub value_lines: Vec<String>,
    pub note_lines: Vec<String>,
    pub tone: Option<String>,
    pub x: u32,
    pub width: u32,
    pub height: u32,
}

#[derive(Debug, Clone)]
pub struct MeasuredMatrix {
    pub title: Option<String>,
    pub col_widths: Vec<u32>,
    pub header_cells: Vec<Vec<String>>,
    pub header_height: u32,
    pub body_rows: Vec<(Vec<Vec<String>>, u32)>,
}

#[derive(Debug, Clone)]
pub struct MeasuredIsoLayer {
    pub label_lines: Vec<String>,
    pub sublabel_lines: Vec<String>,
    pub tone: Option<String>,
}

#[derive(Debug, Clone)]
pub struct MeasuredTimelineEvent {
    pub date: String,
    pub actor: Option<String>,
    pub label_lines: Vec<String>,
    pub status: Option<String>,
    pub card_height: u32,
}

#[derive(Debug, Clone)]
pub struct MeasuredQuadrantCell {
    pub title: String,
    pub items_lines: Vec<Vec<String>>,
    pub tone: Option<String>,
}

#[derive(Debug, Clone)]
pub struct MeasuredQuadrant {
    pub title: Option<String>,
    pub x_axis_label: String,
    pub y_axis_label: String,
    pub cells: [Option<MeasuredQuadrantCell>; 4],
    pub row_heights: [u32; 2],
}

#[derive(Debug, Clone)]
pub struct MeasuredFlowNetwork {
    pub title: Option<String>,
    pub raw_svg: String,
    pub render_w: u32,
    pub render_h: u32,
}

#[derive(Debug, Clone)]
pub struct MeasuredGraphGroup {
    pub label: String,
    pub tone: Option<String>,
    pub x: f64,
    pub y: f64,
    pub width: f64,
    pub height: f64,
}

#[derive(Debug, Clone)]
pub struct MeasuredGraphNode {
    pub label_lines: Vec<String>,
    pub tone: Option<String>,
    pub x: f64,
    pub y: f64,
    pub width: f64,
    pub height: f64,
}

#[derive(Debug, Clone)]
pub struct MeasuredGraphEdge {
    pub points: Vec<(f64, f64)>,
    pub label: Option<String>,
    pub label_anchor: Option<(f64, f64)>,
}

#[derive(Debug, Clone)]
pub struct MeasuredStructuredGraph {
    pub title: Option<String>,
    pub groups: Vec<MeasuredGraphGroup>,
    pub nodes: Vec<MeasuredGraphNode>,
    pub edges: Vec<MeasuredGraphEdge>,
    pub offset_x: f64,
    pub offset_y: f64,
    pub scale: f64,
    pub render_w: u32,
}

#[derive(Debug, Clone)]
pub struct MeasuredStatChart {
    pub title: Option<String>,
    pub data: StatChartData,
    pub chart_w: u32,
    pub chart_h: u32,
}

#[derive(Debug, Clone)]
pub enum MeasuredPrimitive {
    Callout {
        title: Option<String>,
        cards: Vec<MeasuredCard>,
    },
    Matrix(MeasuredMatrix),
    IsometricStack {
        title: Option<String>,
        layers: Vec<MeasuredIsoLayer>,
        layer_step: u32,
    },
    Timeline {
        title: Option<String>,
        horizontal: bool,
        events: Vec<MeasuredTimelineEvent>,
        max_card_height: u32,
    },
    Quadrant(Box<MeasuredQuadrant>),
    FlowNetwork(MeasuredFlowNetwork),
    StructuredGraph(Box<MeasuredStructuredGraph>),
    StatChart(MeasuredStatChart),
}

#[derive(Debug, Clone)]
pub struct MeasuredBlock {
    pub block_id: String,
    pub x: u32,
    pub y: u32,
    pub width: u32,
    pub height: u32,
    pub content: MeasuredPrimitive,
}

#[derive(Debug, Clone)]
pub struct ComposedLayout {
    pub mode: OutputMode,
    pub title_lines: Vec<String>,
    pub subtitle_lines: Vec<String>,
    pub header_height: u32,
    pub canvas_width: u32,
    pub total_height: u32,
    pub blocks: Vec<MeasuredBlock>,
}

/// Membungkus teks secara deterministik pada batas kata (aman untuk UTF-8).
pub fn word_wrap(text: &str, max_chars: usize) -> Vec<String> {
    let limit = max_chars.max(4);
    let mut lines = Vec::new();

    for raw_para in text.split('\n') {
        let trimmed = raw_para.trim();
        if trimmed.is_empty() {
            continue;
        }
        let mut current = String::new();
        let mut current_len = 0usize;

        for word in trimmed.split_whitespace() {
            let word_len = word.chars().count();
            if word_len > limit {
                if !current.is_empty() {
                    lines.push(std::mem::take(&mut current));
                    current_len = 0;
                }
                let chars: Vec<char> = word.chars().collect();
                for chunk in chars.chunks(limit) {
                    let part: String = chunk.iter().collect();
                    if chunk.len() == limit {
                        lines.push(part);
                    } else {
                        current = part;
                        current_len = chunk.len();
                    }
                }
                continue;
            }

            if current_len == 0 {
                current.push_str(word);
                current_len = word_len;
            } else if current_len + 1 + word_len <= limit {
                current.push(' ');
                current.push_str(word);
                current_len += 1 + word_len;
            } else {
                lines.push(std::mem::take(&mut current));
                current.push_str(word);
                current_len = word_len;
            }
        }

        if !current.is_empty() {
            lines.push(current);
        }
    }

    if lines.is_empty() {
        lines.push(String::new());
    }
    lines
}

static SYSTEM_FONT: OnceLock<Option<FontArc>> = OnceLock::new();

fn load_system_font() -> Option<&'static FontArc> {
    SYSTEM_FONT
        .get_or_init(|| {
            let candidates = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
                "/usr/share/fonts/TTF/DejaVuSans.ttf",
            ];
            for path in candidates {
                if let Ok(bytes) = std::fs::read(path)
                    && let Ok(font) = FontArc::try_from_vec(bytes)
                {
                    return Some(font);
                }
            }
            None
        })
        .as_ref()
}

fn measure_text_width_px(text: &str, font_size: u32) -> f64 {
    if let Some(font) = load_system_font() {
        let scale = PxScale::from(f32::from(font_size as u16));
        let scaled = font.as_scaled(scale);
        let mut width = 0.0_f64;
        let mut prev = None;
        for ch in text.chars() {
            let gid = scaled.glyph_id(ch);
            if let Some(p) = prev {
                width += f64::from(scaled.kern(p, gid));
            }
            width += f64::from(scaled.h_advance(gid));
            prev = Some(gid);
        }
        return width.max(1.0);
    }
    (text.chars().count() as f64) * (f64::from(font_size) * 0.58)
}

fn estimate_chars_per_width(width_px: u32, font_size: u32) -> usize {
    // Gunakan metrik glyph aktual (ab_glyph) jika font sistem tersedia, dengan margin 10%
    let avg_char_px = if load_system_font().is_some() {
        let sample = "AaBbCcDdEeFfGgHhIiJjKkLlMmNnOoPpQqRrSsTtUuVvWwXxYyZz 0123456789";
        (measure_text_width_px(sample, font_size) / (sample.chars().count() as f64)).max(5.0)
    } else {
        (f64::from(font_size) * 0.58).max(5.0)
    };
    let usable = (f64::from(width_px) * 0.88).max(24.0);
    (usable / avg_char_px).floor().max(6.0) as usize
}

fn span_to_width(inner_width: u32, col_span: u8) -> u32 {
    let span = u32::from(col_span.clamp(1, 12));
    let total_gutters = 11 * GRID_GUTTER;
    let col_unit = f64::from(inner_width.saturating_sub(total_gutters)) / 12.0;
    let width = col_unit * f64::from(span) + f64::from((span - 1) * GRID_GUTTER);
    width.round().max(120.0) as u32
}

fn measure_callout(
    data: &CalloutSummaryData,
    block_width: u32,
    base_font: u32,
) -> (MeasuredPrimitive, u32) {
    let title_h = if data.title.as_deref().is_some_and(|t| !t.trim().is_empty()) {
        28
    } else {
        0
    };

    let inner_w = block_width.saturating_sub(BLOCK_PADDING * 2);
    let count = data.cards.len().max(1) as u32;
    let card_gap = 12u32;
    let cols = count.min(4);
    let card_w = inner_w.saturating_sub(card_gap * cols.saturating_sub(1)) / cols;
    let label_chars =
        estimate_chars_per_width(card_w.saturating_sub(24), base_font.saturating_sub(1));
    let value_chars = estimate_chars_per_width(card_w.saturating_sub(24), base_font + 6);
    let note_chars =
        estimate_chars_per_width(card_w.saturating_sub(24), base_font.saturating_sub(2));

    let mut cards = Vec::with_capacity(data.cards.len());
    let mut max_card_h = 84u32;

    for (idx, c) in data.cards.iter().enumerate() {
        let label_lines = word_wrap(&c.label, label_chars);
        let value_lines = word_wrap(&c.value, value_chars);
        let note_lines = match c.note.as_deref() {
            Some(n) if !n.trim().is_empty() => word_wrap(n, note_chars),
            _ => Vec::new(),
        };
        let h = 20
            + (label_lines.len() as u32) * 18
            + (value_lines.len() as u32) * 28
            + (note_lines.len() as u32) * 16
            + 12;
        max_card_h = max_card_h.max(h);
        let col_idx = (idx as u32) % cols;
        cards.push(MeasuredCard {
            label_lines,
            value_lines,
            note_lines,
            tone: c.tone.clone(),
            x: BLOCK_PADDING + col_idx * (card_w + card_gap),
            width: card_w,
            height: h,
        });
    }

    let num_rows = (data.cards.len() as u32).div_ceil(cols).max(1);
    for card in &mut cards {
        card.height = max_card_h;
    }

    let total_h =
        BLOCK_PADDING * 2 + title_h + num_rows * max_card_h + num_rows.saturating_sub(1) * card_gap;
    (
        MeasuredPrimitive::Callout {
            title: data.title.clone(),
            cards,
        },
        total_h,
    )
}

fn measure_matrix(
    data: &StructuredMatrixData,
    block_width: u32,
    base_font: u32,
) -> (MeasuredPrimitive, u32) {
    let title_h = if data.title.as_deref().is_some_and(|t| !t.trim().is_empty()) {
        30
    } else {
        0
    };
    let num_cols = data
        .headers
        .len()
        .max(data.rows.iter().map(Vec::len).max().unwrap_or(0))
        .max(1);

    let table_w = block_width.saturating_sub(BLOCK_PADDING * 2);
    let col_w = (table_w / (num_cols as u32)).max(60);
    let col_widths = vec![col_w; num_cols];
    let cell_chars = estimate_chars_per_width(col_w.saturating_sub(16), base_font);
    let line_h = base_font + 6;

    let mut header_cells = Vec::with_capacity(num_cols);
    let mut header_max_lines = 1usize;
    for i in 0..num_cols {
        let text = data.headers.get(i).map(String::as_str).unwrap_or("");
        let wrapped = word_wrap(text, cell_chars);
        header_max_lines = header_max_lines.max(wrapped.len());
        header_cells.push(wrapped);
    }
    let header_height = if data.headers.is_empty() {
        0
    } else {
        (header_max_lines as u32) * line_h + 16
    };

    let mut body_rows = Vec::with_capacity(data.rows.len());
    let mut body_total_h = 0u32;
    for row in &data.rows {
        let mut cells = Vec::with_capacity(num_cols);
        let mut max_lines = 1usize;
        for i in 0..num_cols {
            let text = row.get(i).map(String::as_str).unwrap_or("");
            let wrapped = word_wrap(text, cell_chars);
            max_lines = max_lines.max(wrapped.len());
            cells.push(wrapped);
        }
        let row_h = (max_lines as u32) * line_h + 16;
        body_total_h += row_h;
        body_rows.push((cells, row_h));
    }

    let total_h = BLOCK_PADDING * 2 + title_h + header_height + body_total_h;
    (
        MeasuredPrimitive::Matrix(MeasuredMatrix {
            title: data.title.clone(),
            col_widths,
            header_cells,
            header_height,
            body_rows,
        }),
        total_h,
    )
}

fn measure_isometric(
    data: &IsometricStackData,
    block_width: u32,
    base_font: u32,
) -> (MeasuredPrimitive, u32) {
    let title_h = if data.title.as_deref().is_some_and(|t| !t.trim().is_empty()) {
        30
    } else {
        0
    };
    let label_area_w = (block_width.saturating_sub(BLOCK_PADDING * 2) / 2).max(160);
    let label_chars = estimate_chars_per_width(label_area_w, base_font);
    let sub_chars = estimate_chars_per_width(label_area_w, base_font.saturating_sub(2));

    let mut layers = Vec::with_capacity(data.layers.len());
    for l in &data.layers {
        let label_lines = word_wrap(&l.label, label_chars);
        let sublabel_lines = match l.sublabel.as_deref() {
            Some(s) if !s.trim().is_empty() => word_wrap(s, sub_chars),
            _ => Vec::new(),
        };
        layers.push(MeasuredIsoLayer {
            label_lines,
            sublabel_lines,
            tone: l.tone.clone(),
        });
    }

    let layer_step = 62u32;
    let count = layers.len().max(1) as u32;
    // Ruang ekstra untuk proyeksi top-diamond (56px) dan bottom depth (24px)
    let stack_h = count * layer_step + 60;
    let total_h = BLOCK_PADDING * 2 + title_h + stack_h;

    (
        MeasuredPrimitive::IsometricStack {
            title: data.title.clone(),
            layers,
            layer_step,
        },
        total_h,
    )
}

fn measure_timeline(
    data: &ChronologicalTimelineData,
    block_width: u32,
    base_font: u32,
) -> (MeasuredPrimitive, u32) {
    let title_h = if data.title.as_deref().is_some_and(|t| !t.trim().is_empty()) {
        30
    } else {
        0
    };
    let horizontal = data
        .orientation
        .as_deref()
        .is_some_and(|o| o.eq_ignore_ascii_case("horizontal"));

    let inner_w = block_width.saturating_sub(BLOCK_PADDING * 2);
    let count = data.events.len().max(1) as u32;
    let card_w = if horizontal {
        (inner_w.saturating_sub(12 * count.saturating_sub(1)) / count).max(110)
    } else {
        inner_w.saturating_sub(150).max(160)
    };
    let label_chars = estimate_chars_per_width(card_w.saturating_sub(24), base_font);
    let line_h = base_font + 6;

    let mut events = Vec::with_capacity(data.events.len());
    let mut max_card_h = 64u32;
    let mut vertical_sum_h = 0u32;

    for ev in &data.events {
        let label_lines = word_wrap(&ev.label, label_chars);
        let actor_h = if ev.actor.as_deref().is_some_and(|a| !a.trim().is_empty()) {
            20
        } else {
            0
        };
        let card_h = (26 + actor_h + (label_lines.len() as u32) * line_h).max(60);
        max_card_h = max_card_h.max(card_h);
        vertical_sum_h += card_h + 14;
        events.push(MeasuredTimelineEvent {
            date: ev.date.clone(),
            actor: ev.actor.clone(),
            label_lines,
            status: ev.status.clone(),
            card_height: card_h,
        });
    }

    let body_h = if horizontal {
        56 + max_card_h
    } else {
        vertical_sum_h.max(70)
    };
    let total_h = BLOCK_PADDING * 2 + title_h + body_h;

    (
        MeasuredPrimitive::Timeline {
            title: data.title.clone(),
            horizontal,
            events,
            max_card_height: max_card_h,
        },
        total_h,
    )
}

fn measure_quadrant(
    data: &QuadrantMatrixData,
    block_width: u32,
    base_font: u32,
) -> (MeasuredPrimitive, u32) {
    let title_h = if data.title.as_deref().is_some_and(|t| !t.trim().is_empty()) {
        30
    } else {
        0
    };
    let inner_w = block_width.saturating_sub(BLOCK_PADDING * 2 + 36);
    let cell_w = (inner_w.saturating_sub(12) / 2).max(140);
    let item_chars =
        estimate_chars_per_width(cell_w.saturating_sub(28), base_font.saturating_sub(1));
    let line_h = base_font + 5;

    let mut cells: [Option<MeasuredQuadrantCell>; 4] = [None, None, None, None];
    let mut cell_heights = [120u32; 4];

    for q in &data.quadrants {
        let idx = match q.position.to_ascii_lowercase().as_str() {
            "top_left" | "tl" => 0,
            "top_right" | "tr" => 1,
            "bottom_left" | "bl" => 2,
            "bottom_right" | "br" => 3,
            _ => continue,
        };
        let mut items_lines = Vec::with_capacity(q.items.len());
        let mut total_lines = 0usize;
        for item in &q.items {
            let wrapped = word_wrap(item, item_chars);
            total_lines += wrapped.len();
            items_lines.push(wrapped);
        }
        let h = (42 + (total_lines as u32) * line_h + (q.items.len() as u32) * 4).max(120);
        cell_heights[idx] = h;
        cells[idx] = Some(MeasuredQuadrantCell {
            title: q.title.clone(),
            items_lines,
            tone: q.tone.clone(),
        });
    }

    let row0_h = cell_heights[0].max(cell_heights[1]);
    let row1_h = cell_heights[2].max(cell_heights[3]);
    let total_h = BLOCK_PADDING * 2 + title_h + row0_h + row1_h + 44;

    (
        MeasuredPrimitive::Quadrant(Box::new(MeasuredQuadrant {
            title: data.title.clone(),
            x_axis_label: data
                .x_axis_label
                .clone()
                .unwrap_or_else(|| "Kemudahan Implementasi →".to_string()),
            y_axis_label: data
                .y_axis_label
                .clone()
                .unwrap_or_else(|| "Dampak Strategis ↑".to_string()),
            cells,
            row_heights: [row0_h, row1_h],
        })),
        total_h,
    )
}

fn extract_svg_dimensions(svg: &str) -> (f64, f64) {
    if let Some(vb_start) = svg.find("viewBox=\"") {
        let rest = &svg[vb_start + 9..];
        if let Some(vb_end) = rest.find('"') {
            let parts: Vec<f64> = rest[..vb_end]
                .split_whitespace()
                .filter_map(|p| p.parse::<f64>().ok())
                .collect();
            if parts.len() == 4 && parts[2] > 0.0 && parts[3] > 0.0 {
                return (parts[2], parts[3]);
            }
        }
    }
    (600.0, 320.0)
}

fn measure_flow_network(
    block_id: &str,
    data: &FlowNetworkData,
    block_width: u32,
) -> Result<(MeasuredPrimitive, u32), LayoutError> {
    if data.mermaid.trim().is_empty() {
        return Err(LayoutError {
            status: "syntax_error",
            message: format!("Blok '{block_id}': kode Mermaid kosong"),
        });
    }
    let raw_svg = mermaid_svg::render(&data.mermaid).map_err(|err| LayoutError {
        status: "syntax_error",
        message: format!("Blok '{block_id}' gagal parse Mermaid: {err}"),
    })?;

    let title_h = if data.title.as_deref().is_some_and(|t| !t.trim().is_empty()) {
        30
    } else {
        0
    };
    let max_w = f64::from(block_width.saturating_sub(BLOCK_PADDING * 2).max(160));
    let (nat_w, nat_h) = extract_svg_dimensions(&raw_svg);
    let scale = (max_w / nat_w).min(1.6);
    let render_w = (nat_w * scale).round().max(160.0) as u32;
    let render_h = (nat_h * scale).round().clamp(140.0, 480.0) as u32;
    let total_h = BLOCK_PADDING * 2 + title_h + render_h;

    Ok((
        MeasuredPrimitive::FlowNetwork(MeasuredFlowNetwork {
            title: data.title.clone(),
            raw_svg,
            render_w,
            render_h,
        }),
        total_h,
    ))
}

fn measure_structured_graph(
    block_id: &str,
    data: &StructuredGraphData,
    block_width: u32,
    base_font: u32,
) -> Result<(MeasuredPrimitive, u32), LayoutError> {
    if data.nodes.is_empty() {
        return Err(LayoutError {
            status: "syntax_error",
            message: format!("Blok '{block_id}': structured_graph wajib memiliki minimal 1 node"),
        });
    }

    let node_font = base_font.saturating_sub(1).max(11);
    let line_h = f64::from(node_font + 5);
    let mut builder = GlGraphBuilder::new();
    let mut id_map = HashMap::with_capacity(data.nodes.len());
    let mut node_meta: Vec<(Vec<String>, Option<String>, Option<String>)> =
        Vec::with_capacity(data.nodes.len());

    for n in &data.nodes {
        if id_map.contains_key(&n.id) {
            return Err(LayoutError {
                status: "syntax_error",
                message: format!("Blok '{block_id}': duplikat node id '{}'", n.id),
            });
        }
        let wrapped = word_wrap(&n.label, 24);
        let max_line_w = wrapped
            .iter()
            .map(|l| measure_text_width_px(l, node_font))
            .fold(64.0_f64, f64::max);
        let box_w = (max_line_w + 28.0).clamp(110.0, 260.0);
        let box_h = ((wrapped.len() as f64) * line_h + 22.0).max(46.0);
        let gid = builder.add_node(GlNode {
            size: GlSize::new(box_w, box_h),
            ..GlNode::default()
        });
        id_map.insert(n.id.clone(), gid);
        node_meta.push((wrapped, n.group_id.clone(), n.tone.clone()));
    }

    let mut edge_labels: Vec<Option<String>> = Vec::with_capacity(data.edges.len());
    for e in &data.edges {
        let Some(&src) = id_map.get(&e.from) else {
            return Err(LayoutError {
                status: "syntax_error",
                message: format!("Blok '{block_id}': edge from '{}' tidak ditemukan", e.from),
            });
        };
        let Some(&dst) = id_map.get(&e.to) else {
            return Err(LayoutError {
                status: "syntax_error",
                message: format!("Blok '{block_id}': edge to '{}' tidak ditemukan", e.to),
            });
        };
        let label_size = e
            .label
            .as_deref()
            .filter(|l| !l.trim().is_empty())
            .map(|l| {
                GlSize::new(
                    (measure_text_width_px(l, node_font.saturating_sub(1)) + 12.0).max(36.0),
                    20.0,
                )
            });
        builder.add_edge(GlEdge {
            label_size,
            ..GlEdge::new(src, dst)
        });
        edge_labels.push(e.label.clone().filter(|l| !l.trim().is_empty()));
    }

    let graph = builder.build();
    let direction = if data
        .direction
        .as_deref()
        .is_some_and(|d| d.eq_ignore_ascii_case("LR"))
    {
        GlDirection::LeftRight
    } else {
        GlDirection::TopBottom
    };
    let opts = GlLayoutOptions {
        direction,
        ..GlLayoutOptions::layered_default()
    };
    let drawing = graphlay_layout(&graph, &opts).map_err(|err| LayoutError {
        status: "syntax_error",
        message: format!("Blok '{block_id}' gagal layout graphlay: {err}"),
    })?;

    let mut nodes = Vec::with_capacity(drawing.nodes.len());
    let mut group_bounds: HashMap<String, (f64, f64, f64, f64)> = HashMap::new();
    for (idx, placement) in drawing.nodes.iter().enumerate() {
        let (lines, group_id, tone) = &node_meta[idx];
        let x = placement.center.x - placement.size.width / 2.0;
        let y = placement.center.y - placement.size.height / 2.0;
        let w = placement.size.width;
        let h = placement.size.height;
        if let Some(gid) = group_id {
            group_bounds
                .entry(gid.clone())
                .and_modify(|b| {
                    b.0 = b.0.min(x);
                    b.1 = b.1.min(y);
                    b.2 = b.2.max(x + w);
                    b.3 = b.3.max(y + h);
                })
                .or_insert((x, y, x + w, y + h));
        }
        nodes.push(MeasuredGraphNode {
            label_lines: lines.clone(),
            tone: tone.clone(),
            x,
            y,
            width: w,
            height: h,
        });
    }

    let mut groups = Vec::new();
    let mut min_x = drawing.bounds.min.x;
    let mut min_y = drawing.bounds.min.y;
    let mut max_x = drawing.bounds.max.x;
    let mut max_y = drawing.bounds.max.y;

    for g in &data.groups {
        if let Some(&(gx0, gy0, gx1, gy1)) = group_bounds.get(&g.id) {
            let pad = 16.0;
            let top_pad = 30.0;
            let rx = gx0 - pad;
            let ry = gy0 - top_pad;
            let rw = (gx1 - gx0) + pad * 2.0;
            let rh = (gy1 - gy0) + top_pad + pad;
            min_x = min_x.min(rx);
            min_y = min_y.min(ry);
            max_x = max_x.max(rx + rw);
            max_y = max_y.max(ry + rh);
            groups.push(MeasuredGraphGroup {
                label: g.label.clone(),
                tone: g.tone.clone(),
                x: rx,
                y: ry,
                width: rw,
                height: rh,
            });
        }
    }

    let edges = drawing
        .edges
        .iter()
        .enumerate()
        .map(|(idx, route)| MeasuredGraphEdge {
            points: route
                .points
                .iter()
                .map(|GlPoint { x, y }| (*x, *y))
                .collect(),
            label: edge_labels[idx].clone(),
            label_anchor: route.label_anchor.map(|p| (p.x, p.y)),
        })
        .collect();

    let nat_w = (max_x - min_x).max(120.0);
    let nat_h = (max_y - min_y).max(80.0);
    let avail_w = f64::from(block_width.saturating_sub(BLOCK_PADDING * 2).max(180));
    let scale = (avail_w / nat_w).min(1.1);
    let render_w = (nat_w * scale).round().max(180.0) as u32;
    let render_h = (nat_h * scale).round().clamp(140.0, 560.0) as u32;
    let title_h = if data.title.as_deref().is_some_and(|t| !t.trim().is_empty()) {
        30
    } else {
        0
    };
    let total_h = BLOCK_PADDING * 2 + title_h + render_h;

    Ok((
        MeasuredPrimitive::StructuredGraph(Box::new(MeasuredStructuredGraph {
            title: data.title.clone(),
            groups,
            nodes,
            edges,
            offset_x: -min_x,
            offset_y: -min_y,
            scale,
            render_w,
        })),
        total_h,
    ))
}

fn measure_stat_chart(data: &StatChartData, block_width: u32) -> (MeasuredPrimitive, u32) {
    let title_h = if data.title.as_deref().is_some_and(|t| !t.trim().is_empty()) {
        30
    } else {
        0
    };
    let chart_w = block_width.saturating_sub(BLOCK_PADDING * 2).max(240);
    let chart_h = (f64::from(chart_w) * 0.46).clamp(220.0, 320.0) as u32;
    let total_h = BLOCK_PADDING * 2 + title_h + chart_h;

    (
        MeasuredPrimitive::StatChart(MeasuredStatChart {
            title: data.title.clone(),
            data: data.clone(),
            chart_w,
            chart_h,
        }),
        total_h,
    )
}

fn measure_block(
    spec: &BlockSpec,
    block_width: u32,
    base_font: u32,
) -> Result<(MeasuredPrimitive, u32), LayoutError> {
    match &spec.primitive {
        PrimitiveKind::CalloutSummary(data) => Ok(measure_callout(data, block_width, base_font)),
        PrimitiveKind::StructuredMatrix(data) => Ok(measure_matrix(data, block_width, base_font)),
        PrimitiveKind::IsometricStack(data) => Ok(measure_isometric(data, block_width, base_font)),
        PrimitiveKind::ChronologicalTimeline(data) => {
            Ok(measure_timeline(data, block_width, base_font))
        }
        PrimitiveKind::QuadrantMatrix(data) => Ok(measure_quadrant(data, block_width, base_font)),
        PrimitiveKind::FlowNetwork(data) => measure_flow_network(&spec.block_id, data, block_width),
        PrimitiveKind::StructuredGraph(data) => {
            measure_structured_graph(&spec.block_id, data, block_width, base_font)
        }
        PrimitiveKind::StatChart(data) => Ok(measure_stat_chart(data, block_width)),
    }
}

/// Menjalankan Fase 1 (Measure) & Fase 2 (Arrange) pada grid 12-kolom.
pub fn compose_layout(req: &CanvasRequest) -> Result<ComposedLayout, LayoutError> {
    let canvas_width = req.mode.canvas_width();
    let inner_width = canvas_width.saturating_sub(OUTER_PADDING * 2);
    let base_font = req.mode.base_font_size();

    let title_chars = estimate_chars_per_width(inner_width, base_font + 8);
    let subtitle_chars = estimate_chars_per_width(inner_width, base_font);
    let title_lines = if req.title.trim().is_empty() {
        Vec::new()
    } else {
        word_wrap(&req.title, title_chars)
    };
    let subtitle_lines = match req.subtitle.as_deref() {
        Some(s) if !s.trim().is_empty() => word_wrap(s, subtitle_chars),
        _ => Vec::new(),
    };

    let header_height = if title_lines.is_empty() && subtitle_lines.is_empty() {
        0
    } else {
        (title_lines.len() as u32) * 30 + (subtitle_lines.len() as u32) * 20 + 16
    };

    // Kelompokkan blok ke baris berdasarkan col_span (12-kolom)
    let mut rows: Vec<Vec<MeasuredBlock>> = Vec::new();
    let mut current_row: Vec<MeasuredBlock> = Vec::new();
    let mut col_cursor: u8 = 0;

    for spec in &req.blocks {
        let span = spec.col_span.clamp(1, 12);
        if col_cursor + span > 12 && !current_row.is_empty() {
            rows.push(std::mem::take(&mut current_row));
            col_cursor = 0;
        }
        let x_offset = if col_cursor == 0 {
            OUTER_PADDING
        } else {
            let prev_w = span_to_width(inner_width, col_cursor);
            OUTER_PADDING + prev_w + GRID_GUTTER
        };
        let block_w = span_to_width(inner_width, span);
        let (content, height) = measure_block(spec, block_w, base_font)?;

        current_row.push(MeasuredBlock {
            block_id: spec.block_id.clone(),
            x: x_offset,
            y: 0,
            width: block_w,
            height,
            content,
        });
        col_cursor += span;
    }
    if !current_row.is_empty() {
        rows.push(current_row);
    }

    // Fase 2: Arrange (selaraskan tinggi tiap baris)
    let mut y_cursor = OUTER_PADDING + header_height;
    let mut arranged = Vec::new();
    for mut row in rows {
        let row_h = row.iter().map(|b| b.height).max().unwrap_or(80);
        for b in &mut row {
            b.y = y_cursor;
            b.height = row_h;
        }
        arranged.extend(row);
        y_cursor += row_h + GRID_GUTTER;
    }

    let total_height = if arranged.is_empty() {
        OUTER_PADDING * 2 + header_height + 60
    } else {
        y_cursor.saturating_sub(GRID_GUTTER) + OUTER_PADDING
    };

    Ok(ComposedLayout {
        mode: req.mode,
        title_lines,
        subtitle_lines,
        header_height,
        canvas_width,
        total_height,
        blocks: arranged,
    })
}
