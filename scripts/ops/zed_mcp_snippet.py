#!/usr/bin/env python3
"""
Generator snippet `context_servers` Zed dari `.mcp.json` workspace.

Masalah yang diselesaikan: Zed Agent TIDAK membaca `.mcp.json`, melainkan
`context_servers` di settings Zed sendiri (bentuk flat `command`/`args`/`env`
atau `url`). Salinan manual cepat basi — misalnya entri lama masih menunjuk
monolit `core/mcp-unified/dist/index.js` yang sudah dipensiunkan.

Dukungan mode WSL: bila Zed berjalan di Windows dan membuka proyek via WSL,
settings aktif berada di `C:\\Users\\<user>\\AppData\\Roaming\\Zed\\settings.json`
dan command-nya harus dijembatani lewat `wsl.exe`. Aktifkan dengan `--wsl`.

Usage:
    python3 scripts/ops/zed_mcp_snippet.py                     # cetak snippet (settings Zed lokal/WSL)
    python3 scripts/ops/zed_mcp_snippet.py --wsl               # cetak snippet untuk Zed Windows + WSL
    python3 scripts/ops/zed_mcp_snippet.py --wsl --only core,memory --apply
    python3 scripts/ops/zed_mcp_snippet.py --wsl --check       # exit 1 bila settings Windows drift
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / ".mcp.json").exists()),
    Path(__file__).resolve().parents[2],
)
DEFAULT_MCP = ROOT / ".mcp.json"

try:  # JSONC (komentar + trailing comma) untuk settings Zed di Windows
    import json5  # type: ignore
    HAVE_JSON5 = True
except Exception:  # pragma: no cover
    HAVE_JSON5 = False

_SSE_WARN = (
    "transport 'sse' legacy tidak didukung penuh oleh klien remote Zed "
    "(butuh Streamable HTTP) — pertimbangkan entri stdio"
)


def _warn(msg: str) -> None:
    print(f"WARN: {msg}", file=sys.stderr)


def default_zed_path(wsl: bool) -> Path:
    if wsl:
        for candidate in Path("/mnt/c/Users").glob("*/AppData/Roaming/Zed/settings.json"):
            if candidate.exists():
                return candidate
        user = Path.home().name
        return Path(f"/mnt/c/Users/{user}/AppData/Roaming/Zed/settings.json")
    return Path.home() / ".config" / "zed" / "settings.json"


def load_mcp(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    servers = data.get("mcpServers")
    if not isinstance(servers, dict):
        raise ValueError(f"{path}: kunci 'mcpServers' tidak ditemukan")
    return servers


def _tokens(spec: Dict[str, Any], name: str) -> List[str]:
    tokens = [name, name.replace("mcp-", "").replace("-server", "")]
    args = spec.get("args")
    if isinstance(args, list):
        tokens.extend(str(a) for a in args if isinstance(a, str) and not a.startswith("-"))
    return tokens


def _matches(name: str, spec: Dict[str, Any], needles: Iterable[str]) -> bool:
    toks = [t.lower() for t in _tokens(spec, name)]
    return any(n.strip().lower() in tok for n in needles if n.strip() for tok in toks)


def _wsl_shell_command(command: str, args: List[str], env: Dict[str, str]) -> str:
    """Rakit satu baris shell untuk dieksekusi di dalam distro WSL."""
    parts: List[str] = []
    for key, val in env.items():
        parts.append(f"{key}={shlex.quote(str(val))}")
    parts.append("exec")
    parts.append(shlex.quote(command))
    parts.extend(shlex.quote(str(a)) for a in args)
    return " ".join(parts)


def to_zed_entry(
    name: str, spec: Dict[str, Any], wsl: bool = False, distro: str = "Ubuntu"
) -> Optional[Dict[str, Any]]:
    """Konversi satu entri `.mcp.json` ke bentuk `context_servers` Zed."""
    kind = str(spec.get("type", "stdio")).lower()

    if kind in ("http", "streamable-http", "sse"):
        url = spec.get("url") or spec.get("serverUrl")
        if not url:
            _warn(f"{name}: tipe '{kind}' tanpa 'url' — dilewati")
            return None
        if kind == "sse":
            _warn(f"{name}: {_SSE_WARN}")
        entry: Dict[str, Any] = {"url": url}
        headers = spec.get("headers")
        if isinstance(headers, dict) and headers:
            entry["headers"] = headers
        return entry

    if kind != "stdio":
        _warn(f"{name}: tipe '{kind}' tidak dikenal — dilewati")
        return None

    command = spec.get("command")
    if not command:
        _warn(f"{name}: 'command' kosong — dilewati")
        return None

    args = [str(a) for a in spec.get("args", [])]
    env = {str(k): str(v) for k, v in spec.get("env", {}).items()} if spec.get("env") else {}

    if wsl:
        return {
            "command": "wsl.exe",
            "args": ["-d", distro, "--", "bash", "-c", _wsl_shell_command(command, args, env)],
            "env": {},
        }

    entry = {"command": command}
    if args:
        entry["args"] = args
    if env:
        entry["env"] = env
    return entry


def build_context_servers(
    mcp_servers: Dict[str, Any],
    only: Optional[Iterable[str]] = None,
    exclude: Optional[Iterable[str]] = None,
    wsl: bool = False,
    distro: str = "Ubuntu",
) -> Dict[str, Dict[str, Any]]:
    only = list(only) if only else None
    exclude = list(exclude) if exclude else None

    result: Dict[str, Dict[str, Any]] = {}
    for name, spec in mcp_servers.items():
        if not isinstance(spec, dict):
            _warn(f"{name}: entri bukan objek — dilewati")
            continue
        if only and not _matches(name, spec, only):
            continue
        if exclude and _matches(name, spec, exclude):
            continue
        entry = to_zed_entry(name, spec, wsl=wsl, distro=distro)
        if entry:
            result[name] = entry
    return result


def validate_commands(entries: Dict[str, Dict[str, Any]], wsl: bool = False) -> List[str]:
    """Kembalikan daftar command yang tidak ada di disk (penyebab handshake gagal)."""
    missing: List[str] = []
    for name, entry in entries.items():
        cmd = entry.get("command")
        if isinstance(cmd, str) and cmd:
            if wsl and cmd == "wsl.exe":
                wsl_bin = Path("/mnt/c/Windows/System32/wsl.exe")
                if not wsl_bin.exists():
                    missing.append(f"{name}: wsl.exe tidak ditemukan -> {wsl_bin}")
                continue
            exists = Path(cmd).exists() if ("/" in cmd or "\\" in cmd) else bool(shutil.which(cmd))
            if not exists:
                missing.append(f"{name}: command tidak ditemukan -> {cmd}")
            continue
        if entry.get("url") and not entry.get("headers"):
            _warn(f"{name}: server remote tanpa header Authorization (Zed akan meminta OAuth)")
    return missing


def merge_settings(
    settings: Dict[str, Any],
    generated: Dict[str, Dict[str, Any]],
    prune: bool = False,
) -> Dict[str, Any]:
    """Merge entri hasil generate ke dict settings Zed tanpa menyentuh kunci lain."""
    merged = dict(settings)
    current = settings.get("context_servers")
    current = dict(current) if isinstance(current, dict) else {}
    if prune:
        current = {k: v for k, v in current.items() if k in generated}
    current.update(generated)
    merged["context_servers"] = current
    return merged


def load_settings_text(path: Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        if HAVE_JSON5:
            return json5.loads(text)
        raise


def _reindent(text: str, prefix: str) -> str:
    return "\n".join((prefix + line) if line.strip() else line for line in text.splitlines())


def _match_brace(text: str, start: int) -> int:
    """Dari index '{' pada start, kembalikan index '}' pasangannya."""
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


def apply_to_settings_text(text: str, generated: Dict[str, Dict[str, Any]], prune: bool) -> str:
    """Sisipkan/perbarui `context_servers` pada teks settings (JSON/JSONC) tanpa merusak bagian lain."""
    try:
        parsed = json.loads(text)
    except Exception:
        parsed = json5.loads(text) if HAVE_JSON5 else {}
    existing = parsed.get("context_servers") if isinstance(parsed, dict) else None
    if existing is None or prune:
        merged = dict(generated)
    else:
        merged = {**existing, **generated}

    block = json.dumps(merged, indent=2, ensure_ascii=False)

    m = re.search(r'"context_servers"\s*:', text)
    if m:
        line_start = text.rfind("\n", 0, m.start()) + 1
        indent = text[line_start:m.start()]
        if any(c not in " \t" for c in indent):
            indent = ""
        value_start = m.end()
        i = value_start
        while i < len(text) and text[i] in " \t\r\n":
            i += 1
        if i < len(text) and text[i] == "{":
            j = _match_brace(text, i)
            if j != -1:
                reindented = _reindent(block, indent).lstrip()
                return text[: m.end()] + " " + reindented + text[j + 1 :]

    # Tidak ada kunci: sisipkan setelah kurung kurawal pembuka root.
    brace = text.find("{")
    if brace == -1:
        return text
    reindented = _reindent(block, "  ")
    key_plain = '  "context_servers": ' + reindented.lstrip() + "\n"
    key_comma = '  "context_servers": ' + reindented.lstrip() + ",\n"

    k = brace + 1
    while k < len(text) and text[k] in " \t\r\n":
        k += 1
    if k < len(text) and text[k] == "}":
        # objek kosong `{}` -> sisipkan tanpa trailing comma
        return text[: brace + 1] + "\n" + key_plain + text[brace + 1 :]
    nl = text.find("\n", brace)
    if nl == -1:
        return text[: brace + 1] + "\n" + key_comma + text[brace + 1 :]
    return text[: nl + 1] + key_comma + text[nl + 1 :]


def find_drift(
    settings: Dict[str, Any], generated: Dict[str, Dict[str, Any]]
) -> List[str]:
    current = settings.get("context_servers") if isinstance(settings, dict) else None
    current = current if isinstance(current, dict) else {}
    diffs: List[str] = []
    for name, entry in generated.items():
        if name not in current:
            diffs.append(f"hilang: {name}")
        elif current[name] != entry:
            diffs.append(f"berbeda: {name}")
    return diffs


def _write_settings(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = path.with_name(f"{path.name}.bak.{time.strftime('%Y%m%d-%H%M%S')}")
    if path.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    return backup


def _split_list(value: Optional[str]) -> Optional[List[str]]:
    if not value:
        return None
    return [v.strip() for v in value.split(",") if v.strip()]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mcp", type=Path, default=DEFAULT_MCP, help="path .mcp.json sumber")
    parser.add_argument("--zed-settings", type=Path, default=None, help="path settings.json Zed (override)")
    parser.add_argument("--wsl", action="store_true", help="target settings Zed di Windows + jembatan wsl.exe")
    parser.add_argument("--distro", default="Ubuntu", help="nama distro WSL (default: Ubuntu)")
    parser.add_argument("--only", default=None, help="comma-separated nama/domain yang diambil")
    parser.add_argument("--exclude", default=None, help="comma-separated nama/domain yang dibuang")
    parser.add_argument("-o", "--output", type=Path, default=None, help="tulis snippet ke berkas")
    parser.add_argument("--apply", action="store_true", help="merge ke settings Zed (dengan backup)")
    parser.add_argument("--prune", action="store_true", help="buang entri asing saat merge")
    parser.add_argument("--check", action="store_true", help="exit 1 bila settings Zed drift")
    parser.add_argument("--no-validate", action="store_true", help="lewati cek keberadaan command")
    args = parser.parse_args(argv)

    zed_path = args.zed_settings or default_zed_path(args.wsl)

    try:
        mcp_servers = load_mcp(args.mcp)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: gagal membaca {args.mcp}: {exc}", file=sys.stderr)
        return 2

    generated = build_context_servers(
        mcp_servers,
        only=_split_list(args.only),
        exclude=_split_list(args.exclude),
        wsl=args.wsl,
        distro=args.distro,
    )
    if not generated:
        print("ERROR: tidak ada server yang cocok untuk digenerate", file=sys.stderr)
        return 2

    if not args.no_validate:
        for problem in validate_commands(generated, wsl=args.wsl):
            print(f"WARN: {problem}", file=sys.stderr)

    snippet = json.dumps({"context_servers": generated}, indent=2, ensure_ascii=False)

    if args.check:
        if not zed_path.exists():
            print(f"DRIFT: settings Zed tidak ada -> {zed_path}")
            return 1
        try:
            settings = load_settings_text(zed_path)
        except (OSError, ValueError) as exc:
            print(f"ERROR: gagal membaca {zed_path}: {exc}", file=sys.stderr)
            return 2
        drift = find_drift(settings, generated)
        if drift:
            print(f"DRIFT: {zed_path} tidak sinkron dengan {args.mcp}")
            for item in drift:
                print(f"  - {item}")
            return 1
        print(f"OK: {len(generated)} server sinkron di {zed_path}")
        return 0

    if args.apply:
        original = zed_path.read_text(encoding="utf-8") if zed_path.exists() else "{}\n"
        new_text = apply_to_settings_text(original, generated, prune=args.prune)
        if zed_path.exists() and new_text == original:
            print(f"OK: {len(generated)} server sudah sinkron di {zed_path}")
        else:
            backup = _write_settings(zed_path, new_text)
            try:
                final = json.loads(new_text)
            except Exception:
                final = json5.loads(new_text) if HAVE_JSON5 else {}
            touched = len(final.get("context_servers", {})) if isinstance(final, dict) else 0
            print(f"OK: {len(generated)} server ditulis ke {zed_path} (total {touched})")
            if backup.exists():
                print(f"backup: {backup}")

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(snippet + "\n", encoding="utf-8")
        print(f"OK: snippet ditulis ke {args.output}")
    elif not args.apply:
        print(snippet)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
