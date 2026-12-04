"""
Credential Management for Bridge Server

Layered, redaction-first credential loading.

Sources (lowest to highest precedence):
  1. services/modular-mcp/.env      (legacy bridge env — where MikroTik lives)
  2. config/env/.env.*              (project convention)
  3. process environment            (highest)

Secrets are NEVER logged, returned by any tool, or embedded in error messages.
`scrub()` strips known credential values and common token patterns from any
outbound text — this is mandatory for every provider error path.
"""
import os
import re
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG_ENV_DIR = Path(os.environ.get("BRIDGE_ENV_DIR", str(_REPO_ROOT / "config" / "env")))
LEGACY_ENV_FILE = Path(
    os.environ.get("BRIDGE_LEGACY_ENV", str(_REPO_ROOT / "services" / "modular-mcp" / ".env"))
)

REPO_ROOT = _REPO_ROOT

# --- Keys the Bridge Server consumes (explicit whitelist) --------------------
BRIDGE_KEYS: Dict[str, List[str]] = {
    "gemini": ["GEMINI_API_KEY", "GEMINI_MODEL", "GOOGLE_API_KEY"],
    "telegram": ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"],
    "gmail": [
        "GMAIL_CREDENTIALS_PATH",
        "GMAIL_TOKEN_PATH",
        "GOOGLE_WORKSPACE_CREDENTIALS_PATH",
        "GOOGLE_WORKSPACE_TOKEN_FILE",
        "GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE",
        "GOOGLE_WORKSPACE_OAUTH_CLIENT_FILE",
    ],
    "vision": [
        "GOOGLE_VISION_API_KEY",
        "GOOGLE_VISION_CREDENTIALS_PATH",
        "GOOGLE_WORKSPACE_CREDENTIALS_PATH",
        "GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE",
    ],
    "mikrotik": [
        "MIKROTIK_HOST", "MIKROTIK_PORT", "MIKROTIK_USER", "MIKROTIK_PASSWORD",
        "MIKROTIK_SCHEME", "MIKROTIK_TLS_VERIFY", "MIKROTIK_SSH_PORT",
        "MIKROTIK2_HOST", "MIKROTIK2_PORT", "MIKROTIK2_USER", "MIKROTIK2_PASSWORD",
        "MIKROTIK2_SCHEME", "MIKROTIK2_TLS_VERIFY", "MIKROTIK2_SSH_PORT",
    ],
}

ALL_BRIDGE_KEYS: List[str] = sorted({k for keys in BRIDGE_KEYS.values() for k in keys})

# Keys whose values are secret and must be redacted everywhere
SECRET_KEY_MARKERS = ("TOKEN", "PASSWORD", "SECRET", "API_KEY", "PAT", "_KEY")


class CredentialError(RuntimeError):
    """Raised when a required credential is missing or unusable."""


# --- Env file parsing --------------------------------------------------------
def _parse_env_file(path: Path) -> Dict[str, str]:
    """Parse KEY=VALUE lines from a dotenv-style file (no shell expansion)."""
    result: Dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return result

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            result[key] = value
    return result


# Only true `<domain>` files are live config: `.env.<lowercase-name>`
# This deliberately rejects stray variants such as `.env.ai.bak-rotate-…`,
# `.env.ai.malformedfix-…`, `.env.ai.orig` — a stale backup silently overriding
# the live file is exactly the "silent-override hazard" the project rules warn
# about (observed: a rotation backup reintroduced a retired credential).
LIVE_ENV_NAME_RE = re.compile(r"^\.env\.[a-z0-9_-]+$")

# Ambient process environment is NOT authoritative by default.
#
# Rationale (observed twice in practice): a stale duplicate exported from
# `~/.bashrc` silently shadowed the valid value in `config/env/.env.ai`, making
# a corrected credential appear broken. The project rule states that
# `config/env/` is the source of truth, so files win unless an operator
# explicitly opts into environment overrides (`BRIDGE_ENV_OVERRIDE=1`, the
# usual 12-factor behaviour for containers/CI).
ALLOW_ENV_OVERRIDE = os.environ.get("BRIDGE_ENV_OVERRIDE", "0").strip().lower() in (
    "1", "true", "yes", "on",
)


def _config_env_files() -> List[Path]:
    """Return the config/env dotenv files in deterministic order."""
    if not CONFIG_ENV_DIR.exists():
        return []
    return sorted(
        p for p in CONFIG_ENV_DIR.glob(".env.*")
        if p.is_file() and LIVE_ENV_NAME_RE.match(p.name)
    )


# --- Layered resolution (cached) ---------------------------------------------
_CACHE: Optional[Dict[str, Tuple[str, str]]] = None
_CONFLICTS: List[str] = []
_SHADOWED: Dict[str, str] = {}


def _load_layer(layer: Dict[str, str], source: str, store: Dict[str, Tuple[str, str]], seen: Dict[str, Tuple[str, str]]) -> None:
    """Merge one layer into the resolved store, tracking conflicts."""
    for key, value in layer.items():
        if key not in ALL_BRIDGE_KEYS:
            continue
        if key in seen and seen[key][0] != value:
            if key not in _CONFLICTS:
                _CONFLICTS.append(key)
                logger.warning(
                    "credential_conflict: key=%s sources=%s,%s (using highest-precedence source)",
                    key, seen[key][1], source
                )
        seen[key] = (value, source)
        store[key] = (value, source)


def _resolve_all() -> Dict[str, Tuple[str, str]]:
    """
    Resolve all bridge credentials across layers (lowest → highest precedence).

    Precedence:
      1. services/modular-mcp/.env      (legacy bridge env)
      2. config/env/.env.*              (project source of truth — authoritative)
      3. process environment            (only with BRIDGE_ENV_OVERRIDE=1)

    Ambient process-env values that differ from the file value are recorded in
    `_SHADOWED` (key -> winning file) so the divergence is visible rather than
    silent.
    """
    global _CACHE, _CONFLICTS, _SHADOWED
    if _CACHE is not None:
        return _CACHE

    _CONFLICTS = []
    _SHADOWED = {}
    store: Dict[str, Tuple[str, str]] = {}
    seen: Dict[str, Tuple[str, str]] = {}

    # Layer 1: legacy bridge env
    if LEGACY_ENV_FILE.exists():
        _load_layer(_parse_env_file(LEGACY_ENV_FILE), str(LEGACY_ENV_FILE), store, seen)

    # Layer 2: config/env/.env.*  (authoritative)
    for path in _config_env_files():
        _load_layer(_parse_env_file(path), str(path), store, seen)

    # Layer 3: process environment
    for key in ALL_BRIDGE_KEYS:
        env_val = os.environ.get(key)
        if env_val is None:
            continue

        file_entry = store.get(key)
        if file_entry and file_entry[0] and file_entry[0] != env_val:
            _SHADOWED[key] = file_entry[1]
            logger.warning(
                "process_env_shadowed: key=%s ignored_ambient_env, using %s "
                "(set BRIDGE_ENV_OVERRIDE=1 to let the environment win)",
                key, file_entry[1]
            )

        if ALLOW_ENV_OVERRIDE:
            _load_layer({key: env_val}, "process-env", store, seen)

    _CACHE = store
    return store


def reset_cache() -> None:
    """Clear the resolution cache (for tests / credential rotation)."""
    global _CACHE, _SHADOWED
    _CACHE = None
    _SHADOWED = {}


def resolve(key: str) -> Optional[Tuple[str, str]]:
    """Resolve a credential to (value, source_file). Never logged."""
    value, source = _resolve_all().get(key, ("", ""))
    return (value, source) if value else None


def get(key: str, default: str = "") -> str:
    """Get a credential value, or `default` when unset."""
    entry = resolve(key)
    return entry[0] if entry else default


def require(key: str) -> str:
    """Get a credential value or raise CredentialError with a safe message."""
    entry = resolve(key)
    if not entry:
        raise CredentialError(
            f"Credential '{key}' is not configured. "
            f"Add it to services/modular-mcp/.env or config/env/.env.<domain>."
        )
    return entry[0]


def is_configured(*keys: str) -> bool:
    """True when every given key has a non-empty value."""
    return all(resolve(k) for k in keys)


def source_of(key: str) -> str:
    """Return the source file that supplied a key (safe to expose)."""
    entry = resolve(key)
    return entry[1] if entry else ""


# --- Redaction ---------------------------------------------------------------
MASK_PLACEHOLDERS = ("", "changeme", "your_", "<empty>", "xxx", "placeholder", "todo")


def mask(value: str) -> str:
    """Return a non-reversible display form of a secret."""
    if not value:
        return "<EMPTY>"
    if len(value) <= 6:
        return "*" * len(value)
    return f"{value[:3]}…{value[-2:]} (len={len(value)})"


def _known_secret_values() -> List[str]:
    """Collect secret values to scrub from outbound text."""
    values = []
    for key, (value, _) in _resolve_all().items():
        upper = key.upper()
        if any(m in upper for m in SECRET_KEY_MARKERS) and len(value) >= 6:
            values.append(value)
    return values


# Common token shapes (defence in depth when a value is not in the env)
_TOKEN_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),           # Google API key
    re.compile(r"AQ\.[0-9A-Za-z_\-]{10,}"),           # Google Cloud key
    re.compile(r"ghp_[0-9A-Za-z]{30,}"),              # GitHub PAT
    re.compile(r"github_pat_[0-9A-Za-z_]{20,}"),
    re.compile(r"sk-[0-9A-Za-z]{20,}"),               # OpenAI-style
    re.compile(r"\d{6,12}:[A-Za-z0-9_\-]{30,}"),      # Telegram bot token
    re.compile(r"(?i)(key|token|password|secret)=([^&\s\"']+)"),  # URL query params
]


def scrub(text: Any) -> str:
    """
    Remove credential material from arbitrary text.

    Mandatory before returning any provider error to a caller.
    """
    if text is None:
        return ""
    out = str(text)

    for value in _known_secret_values():
        if value and value in out:
            out = out.replace(value, "<REDACTED>")

    for pattern in _TOKEN_PATTERNS:
        if pattern.groups >= 2:
            out = pattern.sub(lambda m: f"{m.group(1)}=<REDACTED>", out)
        else:
            out = pattern.sub("<REDACTED>", out)

    return out


def _looks_placeholder(value: str) -> bool:
    lowered = value.lower()
    return any(p and p in lowered for p in MASK_PLACEHOLDERS)


class SecretRedactingFilter(logging.Filter):
    """
    Logging filter that scrubs credential material from every log record.

    Defence in depth: some dependencies (notably `httpx`) log full request URLs
    at INFO level. For APIs that embed a token in the URL path — the Telegram
    Bot API is the canonical example — that would write the token into logs.
    Installing this filter on the root logger prevents any such leak.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            original = record.getMessage()
            safe = scrub(original)
            if safe != original:
                record.msg = safe
                record.args = ()
        except Exception:  # noqa: BLE001 - never break logging
            pass
        return True


def install_log_redaction(quiet_loggers: tuple = ("httpx", "httpcore", "urllib3")) -> None:
    """Attach the redacting filter to the root logger and quiet noisy HTTP loggers."""
    root = logging.getLogger()
    if not any(isinstance(f, SecretRedactingFilter) for f in root.filters):
        root.addFilter(SecretRedactingFilter())

    # Also attach to existing handlers so records are filtered even if a handler
    # bypasses logger-level filters.
    for handler in root.handlers:
        if not any(isinstance(f, SecretRedactingFilter) for f in handler.filters):
            handler.addFilter(SecretRedactingFilter())

    for name in quiet_loggers:
        logging.getLogger(name).setLevel(logging.WARNING)


# --- Provider status ---------------------------------------------------------
# A provider is "configured" when all of `required` are present; `any_of`
# (when given) means any ONE of the listed keys is sufficient.
PROVIDER_REQUIREMENTS: Dict[str, Dict[str, List[str]]] = {
    "gemini": {"any_of": ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_VISION_API_KEY"]},
    "telegram": {"required": ["TELEGRAM_BOT_TOKEN"]},
    "gmail": {"required": ["GMAIL_TOKEN_PATH"]},
    # Vision rejects API keys outright ("API keys are not supported by this API"),
    # so the service-account path is listed first as the effective auth mode.
    "vision": {"any_of": ["GOOGLE_WORKSPACE_CREDENTIALS_PATH", "GOOGLE_VISION_API_KEY"]},
    "mikrotik": {"required": ["MIKROTIK_HOST", "MIKROTIK_USER", "MIKROTIK_PASSWORD"]},
    "mikrotik2": {"required": ["MIKROTIK2_HOST", "MIKROTIK2_USER", "MIKROTIK2_PASSWORD"]},
}


def inventory() -> Dict[str, Any]:
    """
    Return a masked inventory of bridge credentials.

    Only key names, configured/source flags, and masked display forms are
    exposed — never raw values.
    """
    providers: Dict[str, Any] = {}
    for provider, spec in PROVIDER_REQUIREMENTS.items():
        required = spec.get("required", [])
        any_of = spec.get("any_of", [])

        missing: List[str] = []
        satisfied_by: Optional[str] = None

        if any_of:
            satisfied_by = next((k for k in any_of if resolve(k)), None)
            if not satisfied_by:
                missing = list(any_of)
        else:
            missing = [k for k in required if not resolve(k)]

        checked = required or any_of
        placeholder = [
            k for k in checked
            if resolve(k) and _looks_placeholder(resolve(k)[0])
        ]

        providers[provider] = {
            "configured": not missing,
            "required_keys": checked,
            "any_of": any_of or None,
            "satisfied_by": satisfied_by,
            "missing_keys": missing,
            "placeholder_keys": placeholder,
        }

    keys: Dict[str, Any] = {}
    for key in ALL_BRIDGE_KEYS:
        entry = resolve(key)
        if not entry:
            keys[key] = {"configured": False, "source": "", "preview": "<EMPTY>"}
            continue
        value, source = entry
        is_secret = any(m in key.upper() for m in SECRET_KEY_MARKERS)
        keys[key] = {
            "configured": True,
            "source": source,
            "preview": mask(value) if is_secret else value,
        }

    return {
        "providers": providers,
        "keys": keys,
        "conflicts": list(_CONFLICTS),
        "process_env_shadowed": dict(_SHADOWED),
        "env_override_enabled": ALLOW_ENV_OVERRIDE,
        "env_sources": {
            "legacy": str(LEGACY_ENV_FILE) if LEGACY_ENV_FILE.exists() else None,
            "config_dir": str(CONFIG_ENV_DIR) if CONFIG_ENV_DIR.exists() else None,
            "config_files": [str(p) for p in _config_env_files()],
        },
    }
