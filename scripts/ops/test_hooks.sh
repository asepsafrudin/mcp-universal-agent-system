#!/usr/bin/env bash
# scripts/test_hooks.sh
# Uji offline hook Command Code: pipe payload JSON palsu ke tiap skrip, periksa stdout
# dan exit code. Tanpa perlu menjalankan Command Code.
# Rujukan: reference/hooks.md ("Testing a hook locally").
set -uo pipefail

if [[ -f "$(dirname "${BASH_SOURCE[0]}")/../../config/modular-servers.json" ]]; then
    ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
elif [[ -f "$(dirname "${BASH_SOURCE[0]}")/../config/modular-servers.json" ]]; then
    ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
else
    ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
fi
HOOKS="$ROOT/.commandcode/hooks"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY=python3
export COMMANDCODE_PROJECT_DIR="$ROOT"

pass=0
fail=0
ok()  { echo "  ok   - $1"; pass=$((pass + 1)); }
bad() { echo "  FAIL - $1"; fail=$((fail + 1)); }
has() { printf '%s' "$1" | grep -qi -- "$2"; }

OUT=""
RC=0
run() { # <script> <payload>
  OUT=$(printf '%s' "$2" | "$1" 2>/dev/null)
  RC=$?
}

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "[guard_shell.py]"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"sudo apt-get install x"}}'
{ [ "$RC" = 0 ] && has "$OUT" '"deny"'; } && ok "menolak sudo" || bad "menolak sudo"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"rm -rf /"}}'
has "$OUT" '"deny"' && ok "menolak rm -rf /" || bad "menolak rm -rf /"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"ls -la"}}'
{ [ "$RC" = 0 ] && [ -z "$OUT" ]; } && ok "mengizinkan ls -la (tanpa opini)" || bad "mengizinkan ls -la"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"python3 - <<PY\nprint(1)\nPY"}}'
{ [ "$RC" = 0 ] && has "$OUT" '"deny"' && has "$OUT" 'python -c'; } \
  && ok "menolak heredoc ke interpreter dengan alasan" || bad "menolak heredoc ke interpreter dengan alasan"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"bash <<< \"echo hi\""}}'
has "$OUT" '"deny"' && ok "menolak here-string ke interpreter" || bad "menolak here-string ke interpreter"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"python3 -c \"print(1)\""}}'
{ [ "$RC" = 0 ] && [ -z "$OUT" ]; } && ok "mengizinkan python -c (bentuk terverifikasi)" || bad "mengizinkan python -c"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"python3 -c \"print(1 << 2)\""}}'
{ [ "$RC" = 0 ] && [ -z "$OUT" ]; } && ok "tidak salah tuduh bit-shift di dalam kutip" || bad "tidak salah tuduh bit-shift di dalam kutip"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"git commit -F - <<EOF\nmsg\nEOF"}}'
{ [ "$RC" = 0 ] && [ -z "$OUT" ]; } && ok "tidak menyentuh heredoc git commit" || bad "tidak menyentuh heredoc git commit"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"git reset --hard HEAD~1"}}'
has "$OUT" '"deny"' && ok "menolak git reset --hard" || bad "menolak git reset --hard"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"git push --force origin main"}}'
has "$OUT" '"deny"' && ok "menolak git push --force" || bad "menolak git push --force"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"rm -rf storage/admin_data/"}}'
has "$OUT" '"deny"' && ok "menolak rm -rf path terproteksi" || bad "menolak rm -rf path terproteksi"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"rm -rf src/"}}'
has "$OUT" '"deny"' && ok "menolak rm -rf direktori kode di luar manifest" || bad "menolak rm -rf direktori kode di luar manifest"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"mv src archive/src"}}'
has "$OUT" '"deny"' && ok "menolak mv manual ke archive/ di luar manifest" || bad "menolak mv manual ke archive/ di luar manifest"
run "$HOOKS/guard_shell.py" '{"tool_input":{"command":"rm -rf /tmp/mcp_test_cache"}}'
{ [ "$RC" = 0 ] && [ -z "$OUT" ]; } && ok "mengizinkan rm -rf /tmp/..." || bad "mengizinkan rm -rf /tmp/..."

echo "[guard_write.py]"
run "$HOOKS/guard_write.py" '{"tool_input":{"file_path":"'"$ROOT"'/config/env/.env.core"}}'
has "$OUT" '"deny"' && ok "menolak menulis .env" || bad "menolak menulis .env"
run "$HOOKS/guard_write.py" '{"tool_input":{"file_path":"'"$ROOT"'/core/out.log"}}'
{ has "$OUT" 'storage isolation' && ! has "$OUT" '"deny"'; } \
  && ok "pengingat storage isolation" || bad "pengingat storage isolation"
run "$HOOKS/guard_write.py" '{"tool_input":{"file_path":"'"$ROOT"'/servers/core/main.py"}}'
[ -z "$OUT" ] && ok "mengizinkan .py biasa" || bad "mengizinkan .py biasa"

echo "[sensitive_read.py]"
run "$HOOKS/sensitive_read.py" '{"tool_input":{"absolute_path":"'"$ROOT"'/config/env/.env.core"}}'
has "$OUT" 'BACA SENSITIF' && ok "menandai baca sensitif" || bad "menandai baca sensitif"

echo "[secret_scan.py]"
printf 'token=%s\n' "ghp_$(printf 'a%.0s' $(seq 1 30))" > "$TMP/leak.txt"
run "$HOOKS/secret_scan.py" '{"tool_input":{"file_path":"'"$TMP"'/leak.txt"}}'
[ "$RC" = 2 ] && ok "exit 2 saat rahasia terdeteksi" || bad "exit 2 saat rahasia terdeteksi"

echo "[test_on_edit.py]"
printf 'x = undefined_name\n' > "$TMP/broken.py"
run "$HOOKS/test_on_edit.py" '{"tool_input":{"file_path":"'"$TMP"'/broken.py"}}'
[ "$RC" = 2 ] && ok "exit 2 saat ruff gagal" || bad "exit 2 saat ruff gagal"
printf 'x = 1\n' > "$TMP/clean.py"
run "$HOOKS/test_on_edit.py" '{"tool_input":{"file_path":"'"$TMP"'/clean.py"}}'
[ "$RC" = 0 ] && ok "exit 0 saat bersih" || bad "exit 0 saat bersih"

echo "[no_ship_gate.py]"
run "$HOOKS/no_ship_gate.py" '{"stop_hook_active":true}'
[ "$RC" = 0 ] && ok "loop-guard stop_hook_active" || bad "loop-guard stop_hook_active"

echo "[session_start.py]"
run "$HOOKS/session_start.py" '{"hook_event_name":"SessionStart"}'
has "$OUT" 'additionalContext' && ok "menyuntik additionalContext" || bad "menyuntik additionalContext"

echo
echo "Ringkasan: $pass lulus, $fail gagal"
[ "$fail" = 0 ]
