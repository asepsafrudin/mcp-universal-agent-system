use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum OutputMode {
    #[default]
    ChatbotCanvas,
    DocAttachment,
    #[serde(rename = "presentation_16x9")]
    Presentation16x9,
}

impl OutputMode {
    pub fn canvas_width(self) -> u32 {
        match self {
            OutputMode::ChatbotCanvas => 1200,
            OutputMode::DocAttachment => 1000,
            OutputMode::Presentation16x9 => 1280,
        }
    }

    pub fn max_height(self) -> Option<u32> {
        match self {
            OutputMode::Presentation16x9 => Some(720),
            OutputMode::ChatbotCanvas | OutputMode::DocAttachment => None,
        }
    }

    pub fn base_font_size(self) -> u32 {
        match self {
            OutputMode::Presentation16x9 => 15,
            OutputMode::DocAttachment => 13,
            OutputMode::ChatbotCanvas => 14,
        }
    }
}

#[derive(Debug, Clone, Deserialize)]
pub struct CanvasRequest {
    #[serde(default)]
    pub mode: OutputMode,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub subtitle: Option<String>,
    #[serde(default)]
    pub export_png_path: Option<String>,
    #[serde(default)]
    pub blocks: Vec<BlockSpec>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct BlockSpec {
    pub block_id: String,
    #[serde(default = "default_col_span")]
    pub col_span: u8,
    #[serde(flatten)]
    pub primitive: PrimitiveKind,
}

fn default_col_span() -> u8 {
    12
}

#[derive(Debug, Clone, Deserialize)]
#[serde(tag = "type", content = "data", rename_all = "snake_case")]
pub enum PrimitiveKind {
    CalloutSummary(CalloutSummaryData),
    StructuredMatrix(StructuredMatrixData),
    IsometricStack(IsometricStackData),
    ChronologicalTimeline(ChronologicalTimelineData),
    QuadrantMatrix(QuadrantMatrixData),
    FlowNetwork(FlowNetworkData),
    StructuredGraph(StructuredGraphData),
    StatChart(StatChartData),
}

#[derive(Debug, Clone, Deserialize)]
pub struct StructuredGraphData {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub direction: Option<String>,
    #[serde(default)]
    pub groups: Vec<GraphGroup>,
    #[serde(default)]
    pub nodes: Vec<GraphNode>,
    #[serde(default)]
    pub edges: Vec<GraphEdge>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct GraphGroup {
    pub id: String,
    pub label: String,
    #[serde(default)]
    pub tone: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct GraphNode {
    pub id: String,
    pub label: String,
    #[serde(default)]
    pub group_id: Option<String>,
    #[serde(default)]
    pub tone: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct GraphEdge {
    pub from: String,
    pub to: String,
    #[serde(default)]
    pub label: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct FlowNetworkData {
    #[serde(default)]
    pub title: Option<String>,
    pub mermaid: String,
}

#[derive(Debug, Clone, Deserialize)]
pub struct StatChartData {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub chart_type: Option<String>,
    #[serde(default)]
    pub y_label: Option<String>,
    #[serde(default)]
    pub categories: Vec<String>,
    #[serde(default)]
    pub series: Vec<ChartSeries>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct ChartSeries {
    pub name: String,
    #[serde(default)]
    pub values: Vec<f64>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct IsometricStackData {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub layers: Vec<IsometricLayer>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct IsometricLayer {
    pub label: String,
    #[serde(default)]
    pub sublabel: Option<String>,
    #[serde(default)]
    pub tone: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct ChronologicalTimelineData {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub orientation: Option<String>,
    #[serde(default)]
    pub events: Vec<TimelineEvent>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct TimelineEvent {
    pub date: String,
    #[serde(default)]
    pub actor: Option<String>,
    pub label: String,
    #[serde(default)]
    pub status: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct QuadrantMatrixData {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub x_axis_label: Option<String>,
    #[serde(default)]
    pub y_axis_label: Option<String>,
    #[serde(default)]
    pub quadrants: Vec<QuadrantSpec>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct QuadrantSpec {
    pub position: String,
    pub title: String,
    #[serde(default)]
    pub items: Vec<String>,
    #[serde(default)]
    pub tone: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct CalloutSummaryData {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub cards: Vec<CalloutCard>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct CalloutCard {
    pub label: String,
    pub value: String,
    #[serde(default)]
    pub note: Option<String>,
    #[serde(default)]
    pub tone: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct StructuredMatrixData {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub headers: Vec<String>,
    #[serde(default)]
    pub rows: Vec<Vec<String>>,
}

#[derive(Debug, Clone, Serialize)]
pub struct OverflowInfo {
    pub current_height: u32,
    pub max_height: u32,
    pub suggested_action: String,
    pub recommended_splits: u32,
}

#[derive(Debug, Clone, Serialize)]
pub struct WorkerResponse {
    pub ok: bool,
    pub status: String,
    pub width: u32,
    pub height: u32,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub svg: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub png_path: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub overflow: Option<OverflowInfo>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub error: Option<String>,
}

impl WorkerResponse {
    pub fn error(msg: impl Into<String>) -> Self {
        Self::with_status("error", msg)
    }

    pub fn with_status(status: &str, msg: impl Into<String>) -> Self {
        Self {
            ok: false,
            status: status.to_string(),
            width: 0,
            height: 0,
            svg: None,
            png_path: None,
            overflow: None,
            error: Some(msg.into()),
        }
    }
}
