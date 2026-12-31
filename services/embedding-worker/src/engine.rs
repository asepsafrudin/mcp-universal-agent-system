use std::collections::HashMap;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use fastembed::{RerankInitOptions, TextEmbedding, TextInitOptions, TextRerank};
use tracing::{error, info};

use crate::cache::{CacheStats, EmbeddingCache};
use crate::error::AppError;
use crate::models::{CanonicalEmbedModel, CanonicalRerankModel};

struct LoadedEmbedder {
    engine: TextEmbedding,
    last_used: Instant,
}

struct LoadedReranker {
    engine: TextRerank,
    last_used: Instant,
}

#[derive(Debug, Clone)]
pub struct RerankItem {
    pub index: usize,
    pub relevance_score: f32,
    pub document: Option<String>,
}

/// Pengelola model on-demand dengan *idle TTL auto-unload* dan *hash cache*.
pub struct ModelManager {
    embedders: Arc<Mutex<HashMap<CanonicalEmbedModel, LoadedEmbedder>>>,
    rerankers: Arc<Mutex<HashMap<CanonicalRerankModel, LoadedReranker>>>,
    cache: Arc<EmbeddingCache>,
    idle_ttl: Duration,
    default_embed: CanonicalEmbedModel,
    default_rerank: CanonicalRerankModel,
}

impl ModelManager {
    pub fn new(
        idle_ttl: Duration,
        cache_capacity: usize,
        default_embed: CanonicalEmbedModel,
        default_rerank: CanonicalRerankModel,
    ) -> Self {
        Self {
            embedders: Arc::new(Mutex::new(HashMap::new())),
            rerankers: Arc::new(Mutex::new(HashMap::new())),
            cache: Arc::new(EmbeddingCache::new(cache_capacity)),
            idle_ttl,
            default_embed,
            default_rerank,
        }
    }

    pub fn default_embed_model(&self) -> CanonicalEmbedModel {
        self.default_embed
    }

    pub fn default_rerank_model(&self) -> CanonicalRerankModel {
        self.default_rerank
    }

    pub fn idle_ttl_secs(&self) -> u64 {
        self.idle_ttl.as_secs()
    }

    pub fn cache_stats(&self) -> CacheStats {
        self.cache.stats()
    }

    pub fn loaded_embed_models(&self) -> Vec<&'static str> {
        let guard = match self.embedders.lock() {
            Ok(g) => g,
            Err(poisoned) => poisoned.into_inner(),
        };
        guard.keys().map(|m| m.canonical_name()).collect()
    }

    pub fn loaded_rerank_models(&self) -> Vec<&'static str> {
        let guard = match self.rerankers.lock() {
            Ok(g) => g,
            Err(poisoned) => poisoned.into_inner(),
        };
        guard.keys().map(|m| m.canonical_name()).collect()
    }

    pub async fn embed(
        &self,
        model: CanonicalEmbedModel,
        texts: Vec<String>,
    ) -> Result<Vec<Vec<f32>>, AppError> {
        if texts.is_empty() {
            return Ok(Vec::new());
        }

        let model_name = model.canonical_name();
        let mut results: Vec<Option<Vec<f32>>> = Vec::with_capacity(texts.len());
        let mut missing_indices: Vec<usize> = Vec::new();
        let mut missing_texts: Vec<String> = Vec::new();
        let mut missing_keys: Vec<String> = Vec::new();

        for (idx, text) in texts.iter().enumerate() {
            let key = EmbeddingCache::compute_key(model_name, text);
            if let Some(vec) = self.cache.get(&key) {
                results.push(Some(vec));
            } else {
                results.push(None);
                missing_indices.push(idx);
                missing_texts.push(text.clone());
                missing_keys.push(key);
            }
        }

        if missing_texts.is_empty() {
            return Ok(results.into_iter().flatten().collect());
        }

        let embedders = Arc::clone(&self.embedders);
        let computed = tokio::task::spawn_blocking(move || -> Result<Vec<Vec<f32>>, AppError> {
            let mut guard = match embedders.lock() {
                Ok(g) => g,
                Err(poisoned) => poisoned.into_inner(),
            };

            if let std::collections::hash_map::Entry::Vacant(slot) = guard.entry(model) {
                info!(model = model.canonical_name(), "memuat model embedding ke memori");
                let opts = TextInitOptions::new(model.fastembed_model())
                    .with_show_download_progress(false);
                let engine = TextEmbedding::try_new(opts).map_err(|err| {
                    error!(model = model.canonical_name(), error = %err, "gagal memuat model embedding");
                    AppError::InferenceFailed
                })?;
                slot.insert(LoadedEmbedder {
                    engine,
                    last_used: Instant::now(),
                });
            }

            let entry = guard.get_mut(&model).ok_or(AppError::InferenceFailed)?;
            entry.last_used = Instant::now();
            entry.engine.embed(missing_texts, None).map_err(|err| {
                error!(model = model.canonical_name(), error = %err, "gagal menjalankan embedding");
                AppError::InferenceFailed
            })
        })
        .await
        .map_err(|_| AppError::Internal)??;

        if computed.len() != missing_indices.len() {
            return Err(AppError::InferenceFailed);
        }

        for ((idx, key), vec) in missing_indices.into_iter().zip(missing_keys).zip(computed) {
            self.cache.insert(key, vec.clone());
            results[idx] = Some(vec);
        }

        Ok(results.into_iter().flatten().collect())
    }

    pub async fn rerank(
        &self,
        model: CanonicalRerankModel,
        query: String,
        documents: Vec<String>,
        top_n: Option<usize>,
        return_documents: bool,
    ) -> Result<Vec<RerankItem>, AppError> {
        if documents.is_empty() {
            return Ok(Vec::new());
        }

        let rerankers = Arc::clone(&self.rerankers);
        tokio::task::spawn_blocking(move || -> Result<Vec<RerankItem>, AppError> {
            let mut guard = match rerankers.lock() {
                Ok(g) => g,
                Err(poisoned) => poisoned.into_inner(),
            };

            if let std::collections::hash_map::Entry::Vacant(slot) = guard.entry(model) {
                info!(model = model.canonical_name(), "memuat model reranker ke memori");
                let opts = RerankInitOptions::new(model.fastembed_model())
                    .with_show_download_progress(false);
                let engine = TextRerank::try_new(opts).map_err(|err| {
                    error!(model = model.canonical_name(), error = %err, "gagal memuat model reranker");
                    AppError::InferenceFailed
                })?;
                slot.insert(LoadedReranker {
                    engine,
                    last_used: Instant::now(),
                });
            }

            let entry = guard.get_mut(&model).ok_or(AppError::InferenceFailed)?;
            entry.last_used = Instant::now();
            let mut ranked = entry
                .engine
                .rerank(query, documents, return_documents, None)
                .map_err(|err| {
                    error!(model = model.canonical_name(), error = %err, "gagal menjalankan rerank");
                    AppError::InferenceFailed
                })?;

            if let Some(limit) = top_n {
                ranked.truncate(limit);
            }

            Ok(ranked
                .into_iter()
                .map(|item| RerankItem {
                    index: item.index,
                    relevance_score: item.score,
                    document: item.document,
                })
                .collect())
        })
        .await
        .map_err(|_| AppError::Internal)?
    }

    pub fn evict_idle(&self) -> (usize, usize) {
        if self.idle_ttl.is_zero() {
            return (0, 0);
        }
        let mut unloaded_embed = 0usize;
        if let Ok(mut guard) = self.embedders.lock() {
            let before = guard.len();
            guard.retain(|model, entry| {
                let keep = entry.last_used.elapsed() < self.idle_ttl;
                if !keep {
                    info!(
                        model = model.canonical_name(),
                        "melepas model embedding karena idle TTL"
                    );
                }
                keep
            });
            unloaded_embed = before.saturating_sub(guard.len());
        }

        let mut unloaded_rerank = 0usize;
        if let Ok(mut guard) = self.rerankers.lock() {
            let before = guard.len();
            guard.retain(|model, entry| {
                let keep = entry.last_used.elapsed() < self.idle_ttl;
                if !keep {
                    info!(
                        model = model.canonical_name(),
                        "melepas model reranker karena idle TTL"
                    );
                }
                keep
            });
            unloaded_rerank = before.saturating_sub(guard.len());
        }

        (unloaded_embed, unloaded_rerank)
    }
}
