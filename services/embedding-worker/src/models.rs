use fastembed::{EmbeddingModel, RerankerModel};
use serde::Serialize;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum CanonicalEmbedModel {
    AllMiniLML6V2,
    NomicEmbedTextV15Q,
    NomicEmbedTextV15,
    MultilingualE5Small,
    MultilingualE5Base,
}

impl CanonicalEmbedModel {
    pub fn from_alias(raw: &str) -> Option<Self> {
        let normalized = raw.trim().to_ascii_lowercase();
        let base = normalized.split(':').next().unwrap_or(&normalized);
        match base {
            "all-minilm" | "all-minilm-l6-v2" | "allminilml6v2" => Some(Self::AllMiniLML6V2),
            "nomic-embed-text"
            | "nomic-embed-text-q"
            | "nomic-embed-text-v1.5-q"
            | "nomicembedtextv15q" => Some(Self::NomicEmbedTextV15Q),
            "nomic-embed-text-fp32" | "nomic-embed-text-v1.5" | "nomicembedtextv15" => {
                Some(Self::NomicEmbedTextV15)
            }
            "multilingual-e5-small" | "multilinguale5small" => Some(Self::MultilingualE5Small),
            "multilingual-e5-base" | "multilinguale5base" => Some(Self::MultilingualE5Base),
            _ => None,
        }
    }

    pub fn canonical_name(self) -> &'static str {
        match self {
            Self::AllMiniLML6V2 => "all-minilm",
            Self::NomicEmbedTextV15Q => "nomic-embed-text-q",
            Self::NomicEmbedTextV15 => "nomic-embed-text-fp32",
            Self::MultilingualE5Small => "multilingual-e5-small",
            Self::MultilingualE5Base => "multilingual-e5-base",
        }
    }

    pub fn fastembed_model(self) -> EmbeddingModel {
        match self {
            Self::AllMiniLML6V2 => EmbeddingModel::AllMiniLML6V2,
            Self::NomicEmbedTextV15Q => EmbeddingModel::NomicEmbedTextV15Q,
            Self::NomicEmbedTextV15 => EmbeddingModel::NomicEmbedTextV15,
            Self::MultilingualE5Small => EmbeddingModel::MultilingualE5Small,
            Self::MultilingualE5Base => EmbeddingModel::MultilingualE5Base,
        }
    }

    pub fn dimension(self) -> usize {
        match self {
            Self::AllMiniLML6V2 | Self::MultilingualE5Small => 384,
            Self::NomicEmbedTextV15Q | Self::NomicEmbedTextV15 | Self::MultilingualE5Base => 768,
        }
    }

    pub fn all() -> &'static [Self] {
        &[
            Self::AllMiniLML6V2,
            Self::NomicEmbedTextV15Q,
            Self::NomicEmbedTextV15,
            Self::MultilingualE5Small,
            Self::MultilingualE5Base,
        ]
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum CanonicalRerankModel {
    JinaRerankerV2BaseMultilingual,
    BgeRerankerV2M3,
    BgeRerankerBase,
    JinaRerankerV1TurboEn,
}

impl CanonicalRerankModel {
    pub fn from_alias(raw: &str) -> Option<Self> {
        let normalized = raw.trim().to_ascii_lowercase();
        match normalized.as_str() {
            "jina-reranker-v2-base-multilingual" | "jinarerankerv2basemultilingual" => {
                Some(Self::JinaRerankerV2BaseMultilingual)
            }
            "bge-reranker-v2-m3" | "bgererankerv2m3" => Some(Self::BgeRerankerV2M3),
            "bge-reranker-base" | "bgererankerbase" => Some(Self::BgeRerankerBase),
            "jina-reranker-v1-turbo-en" | "jinarerankerv1turboen" => {
                Some(Self::JinaRerankerV1TurboEn)
            }
            _ => None,
        }
    }

    pub fn canonical_name(self) -> &'static str {
        match self {
            Self::JinaRerankerV2BaseMultilingual => "jina-reranker-v2-base-multilingual",
            Self::BgeRerankerV2M3 => "bge-reranker-v2-m3",
            Self::BgeRerankerBase => "bge-reranker-base",
            Self::JinaRerankerV1TurboEn => "jina-reranker-v1-turbo-en",
        }
    }

    pub fn fastembed_model(self) -> RerankerModel {
        match self {
            Self::JinaRerankerV2BaseMultilingual => RerankerModel::JINARerankerV2BaseMultilingual,
            Self::BgeRerankerV2M3 => RerankerModel::BGERerankerV2M3,
            Self::BgeRerankerBase => RerankerModel::BGERerankerBase,
            Self::JinaRerankerV1TurboEn => RerankerModel::JINARerankerV1TurboEn,
        }
    }

    pub fn all() -> &'static [Self] {
        &[
            Self::JinaRerankerV2BaseMultilingual,
            Self::BgeRerankerV2M3,
            Self::BgeRerankerBase,
            Self::JinaRerankerV1TurboEn,
        ]
    }
}

#[derive(Debug, Serialize)]
pub struct ModelDescriptor {
    pub id: &'static str,
    pub kind: &'static str,
    pub dimension: Option<usize>,
    pub loaded: bool,
}
