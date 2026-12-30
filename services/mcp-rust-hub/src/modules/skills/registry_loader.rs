//! Port Rust dari bagian registry loader `servers/skills/tools/database.py`
//! (`load_registry`, `_parse_agent_skill_file`, `_iter_registry_files`).

use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use regex::Regex;
use rusqlite::Connection;
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};

use super::db::{self, RegisterSkill};

static AGENT_SKILL_NAME_RE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^[a-z0-9]+(?:-[a-z0-9]+)*$").expect("regex valid"));

fn truthy(value: Option<&Value>) -> bool {
    match value {
        None | Some(Value::Null) => false,
        Some(Value::Bool(flag)) => *flag,
        Some(Value::String(text)) => !text.is_empty(),
        Some(Value::Number(number)) => number.as_f64().map(|f| f != 0.0).unwrap_or(false),
        Some(Value::Array(items)) => !items.is_empty(),
        Some(Value::Object(map)) => !map.is_empty(),
    }
}

fn yaml_to_json(value: &serde_yaml::Value) -> Value {
    match value {
        serde_yaml::Value::Null => Value::Null,
        serde_yaml::Value::Bool(flag) => json!(flag),
        serde_yaml::Value::Number(number) => {
            if let Some(int) = number.as_i64() {
                json!(int)
            } else if let Some(uint) = number.as_u64() {
                json!(uint)
            } else if let Some(float) = number.as_f64() {
                json!(float)
            } else {
                Value::Null
            }
        }
        serde_yaml::Value::String(text) => json!(text),
        serde_yaml::Value::Sequence(items) => {
            Value::Array(items.iter().map(yaml_to_json).collect())
        }
        serde_yaml::Value::Mapping(mapping) => {
            let mut object = Map::new();
            for (key, item) in mapping {
                let key_text = match key {
                    serde_yaml::Value::String(text) => text.clone(),
                    other => serde_yaml::to_string(other)
                        .unwrap_or_default()
                        .trim()
                        .to_string(),
                };
                object.insert(key_text, yaml_to_json(item));
            }
            Value::Object(object)
        }
        serde_yaml::Value::Tagged(tagged) => yaml_to_json(&tagged.value),
    }
}

fn load_file(path: &Path) -> Option<Value> {
    let suffix = path
        .extension()
        .and_then(|ext| ext.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    let raw = fs::read_to_string(path).ok()?;
    match suffix.as_str() {
        "json" => serde_json::from_str::<Value>(&raw).ok(),
        "yaml" | "yml" => serde_yaml::from_str::<serde_yaml::Value>(&raw)
            .ok()
            .map(|value| yaml_to_json(&value)),
        _ => None,
    }
}

fn collect_tree(root: &Path, out: &mut Vec<PathBuf>) -> Result<(), String> {
    let mut entries: Vec<PathBuf> = fs::read_dir(root)
        .map_err(|err| format!("gagal membaca direktori {}: {err}", root.display()))?
        .filter_map(|entry| entry.ok().map(|item| item.path()))
        .collect();
    entries.sort();
    for entry in entries {
        let meta = fs::symlink_metadata(&entry).map_err(|err| err.to_string())?;
        if meta.file_type().is_symlink() {
            return Err(format!(
                "nested symlink is not supported: {}",
                entry.display()
            ));
        }
        if meta.is_dir() {
            collect_tree(&entry, out)?;
        } else if meta.is_file() {
            out.push(entry);
        }
    }
    Ok(())
}

fn iter_registry_files(registry_root: &Path, trusted_root: &Path) -> Result<Vec<PathBuf>, String> {
    if let Ok(meta) = fs::symlink_metadata(registry_root)
        && meta.file_type().is_symlink()
    {
        return Err("registry root must not be a symbolic link".to_string());
    }

    let mut children: Vec<PathBuf> = fs::read_dir(registry_root)
        .map_err(|err| format!("gagal membaca direktori {}: {err}", registry_root.display()))?
        .filter_map(|entry| entry.ok().map(|item| item.path()))
        .collect();
    children.sort();

    let mut files = Vec::new();
    for child in children {
        let meta = fs::symlink_metadata(&child).map_err(|err| err.to_string())?;
        if meta.file_type().is_symlink() {
            let is_dir = fs::metadata(&child).map(|m| m.is_dir()).unwrap_or(false);
            if !is_dir {
                return Err(format!("unsupported file symlink: {}", child.display()));
            }
            let resolved = fs::canonicalize(&child).map_err(|err| err.to_string())?;
            let trusted = resolved == trusted_root || resolved.starts_with(trusted_root);
            if !trusted {
                return Err(format!(
                    "skill directory symlink target is not trusted: {}",
                    child.display()
                ));
            }
            let mut resolved_files = Vec::new();
            collect_tree(&resolved, &mut resolved_files)?;
            for entry in resolved_files {
                let relative = entry
                    .strip_prefix(&resolved)
                    .map_err(|err| err.to_string())?;
                files.push(child.join(relative));
            }
        } else if meta.is_dir() {
            collect_tree(&child, &mut files)?;
        } else if meta.is_file() {
            files.push(child);
        }
    }
    Ok(files)
}

fn is_agent_skill_support_file(file_path: &Path, registry_root: &Path) -> bool {
    let Some(parent) = file_path.parent() else {
        return false;
    };
    let Ok(relative_parent) = parent.strip_prefix(registry_root) else {
        return false;
    };
    if registry_root.join("SKILL.md").is_file() {
        return true;
    }
    let mut current = registry_root.to_path_buf();
    for part in relative_parent.components() {
        current.push(part);
        if current.join("SKILL.md").is_file() {
            return true;
        }
    }
    false
}

struct AgentSkill {
    name: String,
    namespace: String,
    category: String,
    description: String,
    prompt_template: String,
    version: i64,
    source_hash: String,
}

impl AgentSkill {
    fn into_item(self) -> Map<String, Value> {
        let mut map = Map::new();
        map.insert("name".into(), json!(self.name));
        map.insert("namespace".into(), json!(self.namespace));
        map.insert("category".into(), json!(self.category));
        map.insert("description".into(), json!(self.description));
        map.insert("prompt_template".into(), json!(self.prompt_template));
        map.insert("triggers".into(), json!([]));
        map.insert("tools_required".into(), json!([]));
        map.insert("examples".into(), json!([]));
        map.insert("version".into(), json!(self.version));
        map.insert("source_hash".into(), json!(self.source_hash));
        map
    }
}

fn parse_agent_skill_file(path: &Path) -> Result<AgentSkill, String> {
    let raw = fs::read_to_string(path).map_err(|err| err.to_string())?;
    let lines: Vec<&str> = raw.lines().collect();
    if lines.first().copied() != Some("---") {
        return Err("frontmatter must begin on the first line".to_string());
    }
    let closing = lines
        .iter()
        .enumerate()
        .skip(1)
        .find(|(_, line)| **line == "---")
        .map(|(index, _)| index)
        .ok_or_else(|| "frontmatter closing delimiter is missing".to_string())?;

    let frontmatter = lines[1..closing].join("\n");
    let parsed = serde_yaml::from_str::<serde_yaml::Value>(&frontmatter)
        .map_err(|err| format!("invalid YAML frontmatter: {err}"))?;
    let metadata = yaml_to_json(&parsed);
    let metadata = metadata
        .as_object()
        .ok_or_else(|| "frontmatter must be a YAML mapping".to_string())?;

    let name = metadata
        .get("name")
        .and_then(|value| value.as_str())
        .ok_or_else(|| "name must use lowercase letters, digits, and single hyphens".to_string())?;
    if !AGENT_SKILL_NAME_RE.is_match(name) {
        return Err("name must use lowercase letters, digits, and single hyphens".to_string());
    }
    if name.chars().count() > 64 {
        return Err("name must not exceed 64 characters".to_string());
    }
    let parent_name = path
        .parent()
        .and_then(|parent| parent.file_name())
        .and_then(|value| value.to_str())
        .unwrap_or("");
    if name != parent_name {
        return Err("name must match the skill directory name".to_string());
    }

    let description = metadata
        .get("description")
        .and_then(|value| value.as_str())
        .ok_or_else(|| "description is required".to_string())?;
    if description.trim().is_empty() {
        return Err("description is required".to_string());
    }
    if description.chars().count() > 1024 {
        return Err("description must not exceed 1024 characters".to_string());
    }

    let prompt_content = lines[closing + 1..].join("\n").trim().to_string();
    if prompt_content.is_empty() {
        return Err("skill instructions after frontmatter are empty".to_string());
    }

    let extra = metadata.get("metadata");
    let version = match extra {
        None | Some(Value::Null) => 1,
        Some(Value::Object(map)) => match map.get("version") {
            None | Some(Value::Null) => 1,
            Some(Value::Number(number)) => number
                .as_i64()
                .or_else(|| number.as_f64().map(|f| f as i64))
                .unwrap_or(1),
            Some(Value::String(text)) => text.trim().parse::<i64>().unwrap_or(1),
            Some(Value::Bool(flag)) => i64::from(*flag),
            _ => 1,
        },
        Some(_) => return Err("metadata must be a mapping when provided".to_string()),
    };

    let resolved = fs::canonicalize(path).map_err(|err| err.to_string())?;
    let prompt_template = format!("Skill source: {}\n\n{}", resolved.display(), prompt_content);
    let mut hasher = Sha256::new();
    hasher.update(raw.as_bytes());
    let source_hash = format!("{:x}", hasher.finalize());

    Ok(AgentSkill {
        name: name.to_string(),
        namespace: db::AGENT_SKILL_NAMESPACE.to_string(),
        category: "agent-skill".to_string(),
        description: description.trim().to_string(),
        prompt_template,
        version,
        source_hash,
    })
}

fn synthesize_template(item: &Map<String, Value>) -> String {
    let mut parts: Vec<String> = Vec::new();
    let name = item
        .get("name")
        .and_then(|value| value.as_str())
        .unwrap_or("unknown");
    parts.push(format!("# Skill: {name}"));
    if let Some(description) = item.get("description") {
        if truthy(Some(description)) && !description.is_string() {
            parts.push(description.to_string());
        } else if let Some(text) = description.as_str()
            && !text.trim().is_empty()
        {
            parts.push(text.trim().to_string());
        }
    }
    if truthy(item.get("triggers"))
        && let Some(items) = item.get("triggers").and_then(|value| value.as_array())
    {
        let joined = items
            .iter()
            .map(|value| value.as_str().unwrap_or("").to_string())
            .collect::<Vec<_>>()
            .join(", ");
        parts.push(format!("Triggers: {joined}"));
    }
    if truthy(item.get("tools_required"))
        && let Some(items) = item
            .get("tools_required")
            .and_then(|value| value.as_array())
    {
        let joined = items
            .iter()
            .map(|value| value.as_str().unwrap_or("").to_string())
            .collect::<Vec<_>>()
            .join(", ");
        parts.push(format!("Tools required: {joined}"));
    }
    if truthy(item.get("examples"))
        && let Some(items) = item.get("examples").and_then(|value| value.as_array())
    {
        let joined = items
            .iter()
            .map(|value| format!("- {}", value.as_str().unwrap_or("")))
            .collect::<Vec<_>>()
            .join("\n");
        parts.push(format!("Examples:\n{joined}"));
    }
    parts.join("\n\n")
}

fn normalize_array(item: &Map<String, Value>, key: &str) -> Value {
    match item.get(key) {
        Some(value) if truthy(Some(value)) => value.clone(),
        _ => json!([]),
    }
}

fn parse_version(item: &Map<String, Value>) -> i64 {
    match item.get("version") {
        None | Some(Value::Null) => 1,
        Some(Value::Number(number)) => number
            .as_i64()
            .or_else(|| number.as_f64().map(|f| f as i64))
            .unwrap_or(1),
        Some(Value::String(text)) => text.trim().parse::<i64>().unwrap_or(1),
        Some(Value::Bool(flag)) => i64::from(*flag),
        _ => 1,
    }
}

pub fn load_registry(registry_dir: Option<&str>, dry_run: bool) -> Result<Value, String> {
    let path: PathBuf = match registry_dir {
        Some(raw) => PathBuf::from(raw),
        None => db::default_registry_dir(),
    };
    let path_text = path.to_string_lossy().to_string();

    if !path.exists() {
        return Ok(json!({
            "success": true,
            "status": "registry_not_found",
            "registry": path_text,
            "dry_run": dry_run,
            "registered": 0,
            "updated": 0,
            "unchanged": 0,
            "errors": 0,
            "stale_skills": [],
        }));
    }

    let files = match iter_registry_files(&path, &db::trusted_skill_symlink_root()) {
        Ok(files) => files,
        Err(error) => {
            return Ok(json!({
                "success": false,
                "status": "invalid_registry_source",
                "registry": path_text,
                "dry_run": dry_run,
                "registered": 0,
                "updated": 0,
                "unchanged": 0,
                "errors": 1,
                "stale_skills": [],
                "details": [{
                    "file": path_text,
                    "status": "invalid_registry_source",
                    "error": error,
                }],
            }));
        }
    };

    let conn: Connection = db::get_connection().map_err(|err| err.to_string())?;
    let mut registered = 0i64;
    let mut updated = 0i64;
    let mut unchanged = 0i64;
    let mut errors = 0i64;
    let mut details: Vec<Value> = Vec::new();
    let mut seen_agent_names: HashSet<String> = HashSet::new();
    let mut has_agent_sources = false;

    for file_path in files {
        let is_skill_md = file_path.file_name().and_then(|name| name.to_str()) == Some("SKILL.md");
        let is_agent_skill;
        let mut items: Vec<Value>;

        if is_skill_md {
            has_agent_sources = true;
            match parse_agent_skill_file(&file_path) {
                Ok(skill) => {
                    if seen_agent_names.contains(&skill.name) {
                        errors += 1;
                        details.push(json!({
                            "file": file_path.to_string_lossy(),
                            "name": skill.name,
                            "status": "duplicate_agent_skill_name",
                        }));
                        continue;
                    }
                    seen_agent_names.insert(skill.name.clone());
                    let item = skill.into_item();
                    items = vec![Value::Object(item)];
                    is_agent_skill = true;
                }
                Err(error) => {
                    errors += 1;
                    details.push(json!({
                        "file": file_path.to_string_lossy(),
                        "status": "invalid_agent_skill",
                        "error": error,
                    }));
                    continue;
                }
            }
        } else if is_agent_skill_support_file(&file_path, &path) {
            continue;
        } else {
            let suffix = file_path
                .extension()
                .and_then(|ext| ext.to_str())
                .unwrap_or("")
                .to_ascii_lowercase();
            if !matches!(suffix.as_str(), "json" | "yaml" | "yml") {
                continue;
            }
            match load_file(&file_path) {
                Some(data) => {
                    items = if let Value::Array(list) = data {
                        list
                    } else {
                        vec![data]
                    };
                    is_agent_skill = false;
                }
                None => {
                    errors += 1;
                    details.push(json!({
                        "file": file_path.to_string_lossy(),
                        "status": "invalid_registry_file",
                    }));
                    continue;
                }
            }
        }

        let file_text = file_path.to_string_lossy().to_string();
        for item_value in items.drain(..) {
            let Some(item) = item_value.as_object() else {
                errors += 1;
                details.push(json!({"file": file_text, "status": "invalid_entry"}));
                continue;
            };
            let Some(name) = item
                .get("name")
                .and_then(|value| value.as_str())
                .filter(|text| !text.is_empty())
            else {
                errors += 1;
                details.push(json!({"file": file_text, "status": "missing_name"}));
                continue;
            };

            let prompt_value = item.get("prompt_template");
            let synthesized = !truthy(prompt_value);
            let template = if synthesized {
                synthesize_template(item)
            } else {
                match prompt_value {
                    Some(Value::String(text)) => text.clone(),
                    Some(other) => other.to_string(),
                    None => String::new(),
                }
            };
            let namespace = item
                .get("namespace")
                .and_then(|value| value.as_str())
                .unwrap_or("global")
                .to_string();
            let category = item
                .get("category")
                .and_then(|value| value.as_str())
                .unwrap_or("general")
                .to_string();
            let description = item
                .get("description")
                .and_then(|value| value.as_str())
                .unwrap_or("")
                .to_string();
            let triggers = normalize_array(item, "triggers");
            let tools_required = normalize_array(item, "tools_required");
            let examples = normalize_array(item, "examples");
            let version = parse_version(item);

            let existing_result = db::load_skill(&conn, name, &namespace)?;
            let existing = if existing_result.get("success") == Some(&Value::Bool(true)) {
                existing_result.get("skill").cloned()
            } else {
                None
            };

            let unchanged_entry = existing
                .as_ref()
                .map(|skill| {
                    skill.get("category") == Some(&Value::String(category.clone()))
                        && skill.get("description") == Some(&Value::String(description.clone()))
                        && skill.get("prompt_template") == Some(&Value::String(template.clone()))
                        && skill.get("triggers") == Some(&triggers)
                        && skill.get("tools_required") == Some(&tools_required)
                        && skill.get("examples") == Some(&examples)
                        && skill.get("version") == Some(&json!(version))
                })
                .unwrap_or(false);

            let status = if unchanged_entry {
                unchanged += 1;
                "unchanged"
            } else if existing.is_some() {
                updated += 1;
                if dry_run { "would_update" } else { "updated" }
            } else {
                registered += 1;
                if dry_run {
                    "would_register"
                } else {
                    "registered"
                }
            };

            if !dry_run && !unchanged_entry {
                db::register_skill(
                    &conn,
                    RegisterSkill {
                        name,
                        description: &description,
                        prompt_template: &template,
                        namespace: &namespace,
                        category: &category,
                        triggers: &triggers,
                        tools_required: &tools_required,
                        examples: &examples,
                        version,
                        embedding: None,
                    },
                )?;
            }

            let mut detail = Map::new();
            detail.insert("file".into(), json!(file_text));
            detail.insert("name".into(), json!(name));
            detail.insert("namespace".into(), json!(namespace));
            detail.insert("status".into(), json!(status));
            detail.insert("template_synthesized".into(), json!(synthesized));
            if is_agent_skill && let Some(source_hash) = item.get("source_hash") {
                detail.insert("source_hash".into(), source_hash.clone());
            }
            details.push(Value::Object(detail));
        }
    }

    let mut stale_skills: Vec<String> = Vec::new();
    if has_agent_sources {
        let listed = db::list_skills(&conn, Some(db::AGENT_SKILL_NAMESPACE), None, 1000)?;
        if let Some(items) = listed.get("skills").and_then(|value| value.as_array()) {
            for item in items {
                if let Some(name) = item.get("name").and_then(|value| value.as_str())
                    && !seen_agent_names.contains(name)
                {
                    stale_skills.push(name.to_string());
                }
            }
        }
        stale_skills.sort();
    }

    details.truncate(50);
    Ok(json!({
        "success": true,
        "status": if dry_run { "preview" } else { "loaded" },
        "registry": path_text,
        "dry_run": dry_run,
        "registered": registered,
        "updated": updated,
        "unchanged": unchanged,
        "errors": errors,
        "stale_skills": stale_skills,
        "details": details,
    }))
}
