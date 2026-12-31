use std::collections::{HashMap, VecDeque};
use std::sync::Mutex;

use serde::Serialize;
use sha2::{Digest, Sha256};

#[derive(Debug, Serialize, Clone, Copy)]
pub struct CacheStats {
    pub entries: usize,
    pub capacity: usize,
    pub hits: u64,
    pub misses: u64,
}

struct InnerCache {
    capacity: usize,
    map: HashMap<String, Vec<f32>>,
    order: VecDeque<String>,
    hits: u64,
    misses: u64,
}

/// Cache vektor berbasis hash SHA-256 `(model, text)` dengan kebijakan eviksi LRU.
pub struct EmbeddingCache {
    inner: Mutex<InnerCache>,
}

impl EmbeddingCache {
    pub fn new(capacity: usize) -> Self {
        Self {
            inner: Mutex::new(InnerCache {
                capacity,
                map: HashMap::with_capacity(capacity.min(1024)),
                order: VecDeque::with_capacity(capacity.min(1024)),
                hits: 0,
                misses: 0,
            }),
        }
    }

    pub fn compute_key(model: &str, text: &str) -> String {
        let mut hasher = Sha256::new();
        hasher.update(model.as_bytes());
        hasher.update([0u8]);
        hasher.update(text.as_bytes());
        hex::encode(hasher.finalize())
    }

    fn touch(order: &mut VecDeque<String>, key: &str) {
        if let Some(pos) = order.iter().position(|k| k == key) {
            order.remove(pos);
        }
        order.push_back(key.to_string());
    }

    pub fn get(&self, key: &str) -> Option<Vec<f32>> {
        let mut guard = match self.inner.lock() {
            Ok(g) => g,
            Err(poisoned) => poisoned.into_inner(),
        };
        if guard.capacity == 0 {
            return None;
        }
        if let Some(vec) = guard.map.get(key).cloned() {
            guard.hits += 1;
            Self::touch(&mut guard.order, key);
            Some(vec)
        } else {
            guard.misses += 1;
            None
        }
    }

    pub fn insert(&self, key: String, vector: Vec<f32>) {
        let mut guard = match self.inner.lock() {
            Ok(g) => g,
            Err(poisoned) => poisoned.into_inner(),
        };
        if guard.capacity == 0 {
            return;
        }
        if let std::collections::hash_map::Entry::Occupied(mut entry) = guard.map.entry(key.clone())
        {
            entry.insert(vector);
            Self::touch(&mut guard.order, &key);
            return;
        }
        while guard.map.len() >= guard.capacity {
            if let Some(oldest) = guard.order.pop_front() {
                guard.map.remove(&oldest);
            } else {
                break;
            }
        }
        guard.order.push_back(key.clone());
        guard.map.insert(key, vector);
    }

    pub fn stats(&self) -> CacheStats {
        let guard = match self.inner.lock() {
            Ok(g) => g,
            Err(poisoned) => poisoned.into_inner(),
        };
        CacheStats {
            entries: guard.map.len(),
            capacity: guard.capacity,
            hits: guard.hits,
            misses: guard.misses,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::EmbeddingCache;

    #[test]
    fn cache_evicts_lru_when_full() {
        let cache = EmbeddingCache::new(2);
        let k1 = EmbeddingCache::compute_key("all-minilm", "a");
        let k2 = EmbeddingCache::compute_key("all-minilm", "b");
        let k3 = EmbeddingCache::compute_key("all-minilm", "c");

        cache.insert(k1.clone(), vec![1.0]);
        cache.insert(k2.clone(), vec![2.0]);
        // Akses k1 agar k2 menjadi least-recently-used
        assert_eq!(cache.get(&k1), Some(vec![1.0]));

        cache.insert(k3.clone(), vec![3.0]);
        assert_eq!(cache.get(&k1), Some(vec![1.0]));
        assert!(cache.get(&k2).is_none());
        assert_eq!(cache.get(&k3), Some(vec![3.0]));
    }
}
