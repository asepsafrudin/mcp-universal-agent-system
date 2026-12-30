//! Helper kecil untuk paritas perilaku Python: `repr()`, truthiness, `int()`,
//! `float()`, dan pemotongan string berbasis code point.

use serde_json::Value;

/// `repr(str)` Python secukupnya (kutip tunggal, escape backslash/kontrol).
pub fn repr_str(text: &str) -> String {
    let quote = if text.contains('\'') && !text.contains('"') {
        '"'
    } else {
        '\''
    };
    let mut out = String::new();
    out.push(quote);
    for ch in text.chars() {
        match ch {
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c == quote => {
                out.push('\\');
                out.push(c);
            }
            c => out.push(c),
        }
    }
    out.push(quote);
    out
}

/// `repr()` Python untuk nilai JSON.
pub fn repr_value(value: &Value) -> String {
    match value {
        Value::Null => "None".to_string(),
        Value::Bool(flag) => {
            if *flag {
                "True".to_string()
            } else {
                "False".to_string()
            }
        }
        Value::Number(number) => number.to_string(),
        Value::String(text) => repr_str(text),
        Value::Array(items) => format!(
            "[{}]",
            items.iter().map(repr_value).collect::<Vec<_>>().join(", ")
        ),
        Value::Object(map) => format!(
            "{{{}}}",
            map.iter()
                .map(|(key, value)| format!("{}: {}", repr_str(key), repr_value(value)))
                .collect::<Vec<_>>()
                .join(", ")
        ),
    }
}

pub fn repr_str_list(items: &[&str]) -> String {
    format!(
        "[{}]",
        items
            .iter()
            .map(|item| repr_str(item))
            .collect::<Vec<_>>()
            .join(", ")
    )
}

/// Truthiness Python untuk nilai JSON.
pub fn truthy(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(flag) => *flag,
        Value::Number(number) => number.as_f64().map(|f| f != 0.0).unwrap_or(false),
        Value::String(text) => !text.is_empty(),
        Value::Array(items) => !items.is_empty(),
        Value::Object(map) => !map.is_empty(),
    }
}

pub fn chars_len(text: &str) -> usize {
    text.chars().count()
}

pub fn chars_prefix(text: &str, limit: usize) -> String {
    text.chars().take(limit).collect()
}

/// `int(value)` Python untuk scalar JSON.
pub fn py_int(value: &Value) -> Result<i64, String> {
    match value {
        Value::Bool(flag) => Ok(i64::from(*flag)),
        Value::Number(number) => number
            .as_i64()
            .or_else(|| number.as_f64().map(|f| f.trunc() as i64))
            .ok_or_else(|| format!("cannot convert {number} to int")),
        Value::String(text) => text
            .trim()
            .parse::<i64>()
            .map_err(|_| format!("invalid literal for int() with base 10: {}", repr_str(text))),
        other => Err(format!(
            "int() argument must be a string, a bytes-like object or a real number, not '{}'",
            py_type_name(other)
        )),
    }
}

/// `float(value)` Python untuk scalar JSON (hanya angka/string).
pub fn py_float(value: &Value) -> Result<f64, String> {
    match value {
        Value::Bool(flag) => Ok(if *flag { 1.0 } else { 0.0 }),
        Value::Number(number) => number
            .as_f64()
            .ok_or_else(|| format!("cannot convert {number} to float")),
        Value::String(text) => text
            .trim()
            .parse::<f64>()
            .map_err(|_| format!("could not convert string to float: {}", repr_str(text))),
        other => Err(format!(
            "float() argument must be a string or a real number, not '{}'",
            py_type_name(other)
        )),
    }
}

pub fn py_type_name(value: &Value) -> &'static str {
    match value {
        Value::Null => "NoneType",
        Value::Bool(_) => "bool",
        Value::Number(number) => {
            if number.is_i64() || number.is_u64() {
                "int"
            } else {
                "float"
            }
        }
        Value::String(_) => "str",
        Value::Array(_) => "list",
        Value::Object(_) => "dict",
    }
}

/// `int(payload.get(key, default) or default)`.
pub fn int_or_default(
    map: &serde_json::Map<String, Value>,
    key: &str,
    default: i64,
) -> Result<i64, String> {
    match map.get(key) {
        Some(value) if truthy(value) => py_int(value),
        _ => Ok(default),
    }
}

/// `float(payload.get(key, default) or default)`.
pub fn float_or_default(
    map: &serde_json::Map<String, Value>,
    key: &str,
    default: f64,
) -> Result<f64, String> {
    match map.get(key) {
        Some(value) if truthy(value) => py_float(value),
        _ => Ok(default),
    }
}
