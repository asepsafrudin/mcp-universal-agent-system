//! Modul proteksi Server-Side Request Forgery (SSRF) & validasi URL (`U1–U5`, `N1–N6`, `K4`).
//!
//! Memastikan hanya URL publik (`http`/`https`) dengan port standar (`80`/`443`),
//! tanpa kredensial (`user:pass@`), tanpa karakter kontrol, dan tanpa akses ke
//! alamat loopback, privat, link-local, maupun hostname internal.

use std::net::{IpAddr, Ipv4Addr, Ipv6Addr};
use thiserror::Error;
use url::{Host, Url};

/// Batas maksimum panjang URL masukan (kontrol `U5`).
pub const MAX_URL_BYTES: usize = 2048;

/// Error yang dihasilkan saat validasi URL/IP terhadap kebijakan anti-SSRF.
/// Pesan `Display` dirancang aman untuk klien tanpa membocorkan IP internal (`K4`).
#[derive(Debug, Error, PartialEq, Eq)]
pub enum SsrfError {
    #[error("URL tidak valid: {0}")]
    InvalidUrl(String),
    #[error("Panjang URL melebihi batas maksimum ({MAX_URL_BYTES} byte)")]
    UrlTooLong,
    #[error("Skema URL tidak diizinkan (hanya http/https)")]
    DisallowedScheme,
    #[error("URL tidak memiliki host")]
    MissingHost,
    #[error("Kredensial pada URL (user:pass@) tidak diizinkan")]
    DisallowedUserInfo,
    #[error("Port tujuan ({0}) tidak diizinkan (hanya port 80 dan 443)")]
    DisallowedPort(u16),
    #[error("Hostname tujuan tidak diizinkan oleh kebijakan keamanan")]
    DisallowedHost(String),
    #[error("Alamat IP tujuan tidak diizinkan oleh kebijakan keamanan")]
    DisallowedIp(IpAddr),
}

impl SsrfError {
    /// Detail teknis untuk log audit internal (`L4`), tidak dikirim ke klien.
    pub fn internal_detail(&self) -> String {
        match self {
            Self::DisallowedHost(host) => format!("host={host}"),
            Self::DisallowedIp(ip) => format!("ip={ip}"),
            Self::DisallowedPort(port) => format!("port={port}"),
            other => other.to_string(),
        }
    }
}

/// Memeriksa apakah alamat IPv4 termasuk rentang non-publik atau terlarang (`N3`).
fn is_disallowed_ipv4(ip: Ipv4Addr) -> bool {
    let octets = ip.octets();
    let is_cgnat = octets[0] == 100 && (64..=127).contains(&octets[1]);
    let is_benchmark = octets[0] == 198 && (octets[1] == 18 || octets[1] == 19);

    ip.is_private()
        || ip.is_loopback()
        || ip.is_link_local()
        || ip.is_broadcast()
        || ip.is_documentation()
        || ip.is_unspecified()
        || ip.is_multicast()
        || is_cgnat
        || is_benchmark
}

/// Memeriksa apakah alamat IPv6 termasuk rentang non-publik atau IPv4-mapped terlarang (`N3`).
fn is_disallowed_ipv6(ip: Ipv6Addr) -> bool {
    if let Some(v4) = ip.to_ipv4_mapped() {
        return is_disallowed_ipv4(v4);
    }

    ip.is_loopback()
        || ip.is_unspecified()
        || ip.is_multicast()
        || ip.is_unique_local()
        || ip.is_unicast_link_local()
}

/// Memeriksa apakah `IpAddr` tidak diizinkan untuk akses HTTP outbound.
pub fn is_disallowed_ip(ip: IpAddr) -> bool {
    match ip {
        IpAddr::V4(v4) => is_disallowed_ipv4(v4),
        IpAddr::V6(v6) => is_disallowed_ipv6(v6),
    }
}

/// Mengekstrak nama host secara aman tanpa query string/userinfo untuk keperluan logging (`L2`).
pub fn safe_host_for_log(raw: &str) -> String {
    Url::parse(raw.trim())
        .ok()
        .and_then(|u| u.host_str().map(str::to_string))
        .unwrap_or_else(|| "<invalid-url>".to_string())
}

/// Memvalidasi URL masukan sebelum koneksi keluar dilakukan (`U1–U5`, `N3`, `N5`).
pub fn validate_public_url(raw: &str) -> Result<Url, SsrfError> {
    let trimmed = raw.trim();

    if trimmed.len() > MAX_URL_BYTES {
        return Err(SsrfError::UrlTooLong);
    }

    if trimmed.chars().any(char::is_control) {
        return Err(SsrfError::InvalidUrl(
            "URL mengandung karakter kontrol terlarang".to_string(),
        ));
    }

    let lower_raw = trimmed.to_ascii_lowercase();
    if lower_raw.contains("%0d") || lower_raw.contains("%0a") || lower_raw.contains("%00") {
        return Err(SsrfError::InvalidUrl(
            "URL mengandung urutan CRLF/null terlarang".to_string(),
        ));
    }

    let parsed = Url::parse(trimmed).map_err(|e| SsrfError::InvalidUrl(e.to_string()))?;

    match parsed.scheme() {
        "http" | "https" => {}
        _ => return Err(SsrfError::DisallowedScheme),
    }

    if !parsed.username().is_empty() || parsed.password().is_some() {
        return Err(SsrfError::DisallowedUserInfo);
    }

    let port = parsed
        .port_or_known_default()
        .ok_or(SsrfError::MissingHost)?;
    if port != 80 && port != 443 {
        return Err(SsrfError::DisallowedPort(port));
    }

    let host = parsed.host().ok_or(SsrfError::MissingHost)?;
    match host {
        Host::Domain(domain) => {
            let lower = domain.trim_end_matches('.').to_ascii_lowercase();
            if lower == "localhost"
                || lower.ends_with(".localhost")
                || lower.ends_with(".local")
                || lower.ends_with(".internal")
            {
                return Err(SsrfError::DisallowedHost(lower));
            }
        }
        Host::Ipv4(v4) => {
            let ip = IpAddr::V4(v4);
            if is_disallowed_ip(ip) {
                return Err(SsrfError::DisallowedIp(ip));
            }
        }
        Host::Ipv6(v6) => {
            let ip = IpAddr::V6(v6);
            if is_disallowed_ip(ip) {
                return Err(SsrfError::DisallowedIp(ip));
            }
        }
    }

    Ok(parsed)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn allows_valid_public_urls() {
        assert!(validate_public_url("https://example.com/peraturan").is_ok());
        assert!(validate_public_url("http://jdih.kemendagri.go.id/").is_ok());
    }

    #[test]
    fn rejects_non_http_schemes() {
        for target in [
            "file:///etc/passwd",
            "ftp://example.com/a",
            "gopher://example.com/",
            "javascript:alert(1)",
        ] {
            assert_eq!(
                validate_public_url(target).unwrap_err(),
                SsrfError::DisallowedScheme
            );
        }
    }

    #[test]
    fn rejects_userinfo_disallowed_ports_and_oversized_or_crlf_urls() {
        assert_eq!(
            validate_public_url("http://trusted.com@evil.com/").unwrap_err(),
            SsrfError::DisallowedUserInfo
        );
        assert_eq!(
            validate_public_url("https://example.com:22/").unwrap_err(),
            SsrfError::DisallowedPort(22)
        );
        assert_eq!(
            validate_public_url("http://example.com:6379/").unwrap_err(),
            SsrfError::DisallowedPort(6379)
        );
        assert_eq!(
            validate_public_url("http://example.com:8110/health").unwrap_err(),
            SsrfError::DisallowedPort(8110)
        );

        let huge_url = format!("https://example.com/{}", "a".repeat(MAX_URL_BYTES));
        assert_eq!(
            validate_public_url(&huge_url).unwrap_err(),
            SsrfError::UrlTooLong
        );
        assert!(matches!(
            validate_public_url("https://example.com/a%0d%0ab"),
            Err(SsrfError::InvalidUrl(_))
        ));
    }

    #[test]
    fn rejects_internal_hostnames_and_private_ips_without_leaking_ip_in_display() {
        for target in [
            "http://localhost/health",
            "http://api.localhost/test",
            "http://printer.local/",
            "http://metadata.google.internal/",
        ] {
            assert!(
                matches!(
                    validate_public_url(target),
                    Err(SsrfError::DisallowedHost(_))
                ),
                "Seharusnya menolak host internal: {target}"
            );
        }

        for target in [
            "http://127.0.0.1/",
            "http://10.0.0.5/",
            "http://172.16.0.1/",
            "http://192.168.1.10/",
            "http://169.254.169.254/latest/meta-data/",
            "http://100.64.0.1/",
            "http://[::1]/",
            "http://[::ffff:127.0.0.1]/",
            "http://2130706433/",
        ] {
            let err = validate_public_url(target).unwrap_err();
            assert!(
                matches!(err, SsrfError::DisallowedIp(_)),
                "Seharusnya menolak IP non-publik: {target}"
            );
            // Kontrol K4: pesan Display tidak boleh membocorkan IP target.
            assert!(!err.to_string().contains("127.0.0.1"));
            assert!(!err.to_string().contains("169.254"));
        }
    }
}
