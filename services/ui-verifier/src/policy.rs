//! Validasi URL (`U1–U5`) dan kebijakan target lokal/publik (`N1–N6`).

use std::net::IpAddr;

use url::Url;

use crate::error::VerifierError;

const MAX_URL_BYTES: usize = 2048;

/// Kebijakan target yang diizinkan untuk `ui-verifier`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum TargetPolicy {
    /// Hanya URL HTTPS/HTTP publik (menolak IP privat/loopback/link-local).
    #[default]
    PublicOnly,
    /// Mengizinkan loopback (`127.0.0.1` / `localhost`) khusus untuk UI staging lokal.
    AllowLoopbackUi,
}

/// Memvalidasi URL target sesuai aturan `U1–U5` dan kebijakan `TargetPolicy`.
pub fn validate_target_url(raw: &str, policy: TargetPolicy) -> Result<Url, VerifierError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err(VerifierError::InvalidUrl("URL kosong".to_string()));
    }
    if trimmed.len() > MAX_URL_BYTES {
        return Err(VerifierError::InvalidUrl(format!(
            "panjang URL melebihi {MAX_URL_BYTES} byte"
        )));
    }
    if trimmed.chars().any(char::is_control)
        || trimmed.to_ascii_lowercase().contains("%0d")
        || trimmed.to_ascii_lowercase().contains("%0a")
    {
        return Err(VerifierError::InvalidUrl(
            "URL mengandung karakter kontrol terlarang".to_string(),
        ));
    }

    let parsed = Url::parse(trimmed)
        .map_err(|e| VerifierError::InvalidUrl(format!("format URL salah: {e}")))?;

    if !matches!(parsed.scheme(), "http" | "https") {
        return Err(VerifierError::InvalidUrl(format!(
            "skema '{}' tidak diizinkan (hanya http/https)",
            parsed.scheme()
        )));
    }
    if !parsed.username().is_empty() || parsed.password().is_some() {
        return Err(VerifierError::InvalidUrl(
            "kredensial user:pass@host pada URL dilarang".to_string(),
        ));
    }

    let host = parsed
        .host_str()
        .ok_or_else(|| VerifierError::InvalidUrl("host URL kosong".to_string()))?
        .to_ascii_lowercase();

    let is_loopback_host = host == "localhost" || host == "127.0.0.1" || host == "::1";
    if is_loopback_host {
        if policy != TargetPolicy::AllowLoopbackUi {
            return Err(VerifierError::SsrfBlocked(
                "host loopback ditolak pada mode PublicOnly".to_string(),
            ));
        }
        return Ok(parsed);
    }

    if let Some(port) = parsed.port()
        && !matches!(port, 80 | 443)
    {
        return Err(VerifierError::InvalidUrl(format!(
            "port {port} tidak ada di allowlist (80/443)"
        )));
    }

    if host == "metadata.google.internal" || host.ends_with(".internal") || host.ends_with(".local")
    {
        return Err(VerifierError::SsrfBlocked(
            "domain internal/metadata dilarang".to_string(),
        ));
    }

    if let Ok(ip) = host.trim_matches(['[', ']']).parse::<IpAddr>()
        && is_disallowed_ip(ip)
    {
        return Err(VerifierError::SsrfBlocked(
            "alamat IP privat/terlarang ditolak".to_string(),
        ));
    }

    Ok(parsed)
}

fn is_disallowed_ip(ip: IpAddr) -> bool {
    match ip {
        IpAddr::V4(v4) => {
            v4.is_private()
                || v4.is_loopback()
                || v4.is_link_local()
                || v4.is_multicast()
                || v4.is_unspecified()
                || v4.is_broadcast()
        }
        IpAddr::V6(v6) => {
            v6.is_loopback()
                || v6.is_multicast()
                || v6.is_unspecified()
                || v6.is_unique_local()
                || v6.is_unicast_link_local()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_private_and_loopback_in_public_mode() {
        assert!(validate_target_url("http://127.0.0.1:3080/", TargetPolicy::PublicOnly).is_err());
        assert!(validate_target_url("http://10.0.0.5/", TargetPolicy::PublicOnly).is_err());
        assert!(
            validate_target_url("http://169.254.169.254/latest", TargetPolicy::PublicOnly).is_err()
        );
    }

    #[test]
    fn allows_loopback_only_when_explicitly_enabled() {
        let parsed = validate_target_url(
            "http://127.0.0.1:3080/workspace/marketplace",
            TargetPolicy::AllowLoopbackUi,
        );
        assert!(parsed.is_ok());
    }

    #[test]
    fn rejects_credentials_and_bad_schemes() {
        assert!(
            validate_target_url("https://user:pass@example.com/", TargetPolicy::PublicOnly)
                .is_err()
        );
        assert!(validate_target_url("file:///etc/passwd", TargetPolicy::PublicOnly).is_err());
    }
}
