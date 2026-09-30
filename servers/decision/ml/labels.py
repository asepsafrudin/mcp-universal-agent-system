"""
Decision labels — routing targets, risk levels and priority bands.

These are the *classes* the ML router predicts and the vocabulary the
deterministic fallback uses. Keeping them in one place means the model, the
rules and the docs can never drift apart.
"""
from typing import Dict, List

# --------------------------------------------------------------------------- #
# Routing targets = the modular servers this decision layer dispatches to.
# Ports match config/port-registry.json.
# --------------------------------------------------------------------------- #
SERVER_TARGETS: Dict[str, Dict[str, object]] = {
    "core": {
        "port": 8002,
        "summary": "filesystem, shell, system, web and security tools",
        "tool_hints": [
            "read_file", "write_file", "list_dir", "copy_file", "move_file",
            "delete_file", "grep_files", "run_shell", "validate_path",
            "validate_command", "check_rate_limit", "http_request",
        ],
    },
    "memory": {
        "port": 8004,
        "summary": "long-term memory: store, recall and curate durable facts",
        "tool_hints": [
            "memory_save", "memory_search", "memory_list", "memory_delete",
            "memory_quantize", "memory_evaluate",
        ],
    },
    "knowledge": {
        "port": 8005,
        "summary": "workspace RAG: index files and hybrid semantic/keyword retrieval",
        "tool_hints": [
            "knowledge_index", "knowledge_search", "knowledge_reindex",
            "knowledge_forget_project", "knowledge_stats",
        ],
    },
    "skills": {
        "port": 8006,
        "summary": "procedural memory: reusable prompt patterns and workflows",
        "tool_hints": [
            "skill_register", "skill_recall", "skill_list", "skill_load",
            "skill_update", "skill_delete", "skill_load_registry",
        ],
    },
    "document": {
        "port": 8007,
        "summary": "OCR and PDF processing: extract text and document structure",
        "tool_hints": ["ocr_extract_text", "ocr_parse_document"],
    },
    "bridge": {
        "port": 8008,
        "summary": "external integrations: mail, chat, LLM, vision API, network devices",
        "tool_hints": [
            "gemini_generate", "telegram_send_message", "telegram_get_updates",
            "gmail_list_messages", "gmail_get_message", "gmail_send_message",
            "vision_ocr", "mikrotik_get_identity", "mikrotik_get_system_resource",
            "mikrotik_run_rest", "mikrotik_ssh_command", "mikrotik_export_config",
        ],
    },
}

CLASSES: List[str] = sorted(SERVER_TARGETS.keys())

# --------------------------------------------------------------------------- #
# Risk levels — how much blast radius a decision carries.
# --------------------------------------------------------------------------- #
RISK_LEVELS = ("low", "medium", "high", "critical")

# Actions that escalate risk regardless of predicted target
RISK_ESCALATORS: Dict[str, str] = {
    # destructive
    "delete": "high", "hapus": "high", "remove": "high", "drop": "critical",
    "rm ": "high", "truncate": "critical", "wipe": "critical", "format": "critical",
    # privileged / credential touching
    "sudo": "critical", "root": "high", "credential": "high", "password": "high",
    "secret": "high", "api_key": "high", "token": "high",
    # irreversible external effects
    "send": "medium", "kirim": "medium", "deploy": "high", "reboot": "critical",
    "restart": "high", "shutdown": "critical", "failover": "critical",
    # writes
    "write": "medium", "tulis": "medium", "overwrite": "high", "edit": "medium",
    "update": "medium", "modify": "medium", "patch": "medium",
}

# Risk floor implied by the target server
SERVER_RISK_FLOOR: Dict[str, str] = {
    "core": "medium",       # can write files / run shell
    "memory": "low",
    "knowledge": "low",
    "skills": "low",
    "document": "low",
    "bridge": "medium",     # can send mail/chat and reconfigure network
}

# --------------------------------------------------------------------------- #
# Priority bands for queue ordering. Deterministic mapping from a score.
# --------------------------------------------------------------------------- #
PRIORITY_BANDS = (
    (80, "P0-critical"),
    (60, "P1-high"),
    (40, "P2-normal"),
    (20, "P3-low"),
    (0, "P4-backlog"),
)


def risk_rank(level: str) -> int:
    """Numeric rank for a risk level (higher = riskier)."""
    try:
        return RISK_LEVELS.index(level)
    except ValueError:
        return 0


def priority_band(score: float) -> str:
    """Map a 0-100 priority score to a band label."""
    for threshold, label in PRIORITY_BANDS:
        if score >= threshold:
            return label
    return PRIORITY_BANDS[-1][1]


def target_for(server: str) -> Dict[str, object]:
    """Metadata for a routing target, or an empty dict if unknown."""
    return SERVER_TARGETS.get(server, {})
