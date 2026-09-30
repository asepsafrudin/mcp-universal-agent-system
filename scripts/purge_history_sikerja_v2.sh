#!/usr/bin/env bash
# purge_history_sikerja_v2.sh — remove a hardcoded credential from git history.
#
# CONTEXT (TASK-154)
# Commit 2b3adab ("chore: routine maintenance and sync update") introduced the
# SIKERJA credentials as default argument values in scripts/sikerja_injector.py.
# The working tree removed them, but the values remain in history on two remote
# branches (feature/TASK-104-integrasi-ecc and task-136-rotasi-purge-kredensial-ltm-publik).
#
# ORDER OF OPERATIONS MATTERS
# Rotate the credential FIRST, then purge. Rewriting history without rotating
# leaves a still-valid password readable in every existing clone, and gives a
# false sense of safety. This script therefore refuses to force-push unless you
# confirm the credential has already been changed.
#
# HOW IT WORKS
#   1. full mirror backup to /tmp (restorable)
#   2. extract the secret from git WITHOUT printing it, build a
#      git-filter-repo --replace-text expressions file
#   3. rewrite history in a throwaway mirror clone and verify the secret is gone
#   4. only with --apply --confirmed-rotated: rewrite the real repo and print the
#      force-push commands (it does not push for you)
#
# Usage:
#   bash scripts/purge_history_sikerja_v2.sh                          # dry-run
#   bash scripts/purge_history_sikerja_v2.sh --apply --confirmed-rotated
set -euo pipefail

REPO="${MCP_REPO_ROOT:-/home/aseps/MCP}"
STAMP="$(date +%Y%m%d_%H%M%S)"
WORK="/tmp/sikerja-purge-${STAMP}"
BACKUP="${WORK}/mirror-backup.git"
PROBE="${WORK}/probe-clone"
EXPR="${WORK}/redactions.txt"
TARGET_FILE="scripts/sikerja_injector.py"
TARGET_KEYS=("SIKERJA_PASSWORD_ASEP" "SIKERJA_USER_ASEP")
PYTHON="${REPO}/.venv/bin/python"

APPLY=0
CONFIRMED=0
for arg in "$@"; do
    [[ "${arg}" == "--apply" ]] && APPLY=1
    [[ "${arg}" == "--confirmed-rotated" ]] && CONFIRMED=1
done

echo "=== purge history: hardcoded SIKERJA credentials in ${TARGET_FILE} ==="
echo "mode: $([[ ${APPLY} == 1 ]] && echo APPLY || echo DRY-RUN)"
echo "workdir: ${WORK}"
mkdir -p "${WORK}"

# ---------------------------------------------------------------- 1. backup
echo
echo "STEP 1 — mirror backup"
git clone --mirror "${REPO}" "${BACKUP}" 2>&1 | sed -E 's#//[^/]*@#//<REDACTED>@#' | tail -2
echo "backup: ${BACKUP}"

# ---------------------------------------------------- 2. build redactions
echo
echo "STEP 2 — build redaction expressions (secret never printed)"
git clone -q --no-hardlinks "${BACKUP}" "${PROBE}"
"${PYTHON}" - "${PROBE}" "${EXPR}" "${TARGET_FILE}" "${TARGET_KEYS[@]}" <<'PY'
import re
import subprocess
import sys
from pathlib import Path

probe, expr_path, target = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
keys = sys.argv[4:]

revs = subprocess.run(
    ["git", "log", "--all", "--format=%H", "--", target],
    cwd=probe, capture_output=True, text=True, check=False,
).stdout.split()

secrets: set[str] = set()
# Matches the shape actually used in the file:
#     os.environ.get("SIKERJA_PASSWORD_ASEP", "<secret>")
# i.e. the key is followed by a closing quote, a comma, then the default value.
patterns = [
    re.compile(rf'{re.escape(k)}["\']?\s*,\s*["\']([^"\']+)["\']') for k in keys
]

for rev in revs:
    blob = subprocess.run(
        ["git", "show", f"{rev}:{target}"],
        cwd=probe, capture_output=True, text=True, check=False,
    ).stdout
    for pat in patterns:
        for m in pat.finditer(blob):
            secrets.add(m.group(1))

if not secrets:
    print("  no hardcoded default values found next to", ", ".join(keys))
    expr_path.write_text("", encoding="utf-8")
    raise SystemExit(3)

expr_path.write_text(
    "\n".join(f"{s}==>***REMOVED-BY-TASK-154***" for s in secrets) + "\n",
    encoding="utf-8",
)
print(f"  scanned {len(revs)} revision(s) of {target}")
print(f"  built {len(secrets)} redaction entr(y/ies) -> {expr_path.name}")
print("  (values deliberately not printed)")
PY

# ------------------------------------------- 3. rewrite + verify on probe
echo
echo "STEP 3 — rewrite a throwaway clone and verify"
if [[ ! -s "${EXPR}" ]]; then
    echo "  nothing to redact — aborting"
    exit 0
fi
git -C "${PROBE}" filter-repo --replace-text "${EXPR}" --force 2>&1 | tail -3 || {
    echo "  ABORT: filter-repo failed"; exit 1;
}

remaining="$("${PYTHON}" - "${PROBE}" "${EXPR}" <<'PY'
import sys
from pathlib import Path

probe = Path(sys.argv[1])
expr = Path(sys.argv[2]).read_text(encoding="utf-8").splitlines()
secrets = [line.split("==>", 1)[0] for line in expr if line.strip()]

import subprocess
hits = 0
for s in secrets:
    out = subprocess.run(
        ["git", "grep", "-F", "-c", s, "--all"],
        cwd=probe, capture_output=True, text=True, check=False,
    ).stdout
    if out.strip():
        hits += 1
print(hits)
PY
)"

if [[ "${remaining}" == "0" ]]; then
    echo "  VERIFIED: no secret remains in the rewritten history"
else
    echo "  ABORT: ${remaining} secret(s) still present after rewrite"
    exit 1
fi

if [[ "${APPLY}" == "0" ]]; then
    echo
    echo "DRY-RUN complete. The rewrite works (verified on a throwaway clone)."
    echo
    echo "BEFORE applying, rotate the credential. Then:"
    echo "    bash scripts/purge_history_sikerja_v2.sh --apply --confirmed-rotated"
    echo
    echo "Restore from backup if needed:  git clone ${BACKUP} <dir>"
    exit 0
fi

# ---------------------------------------------------------------- 4. apply
if [[ "${CONFIRMED}" == "0" ]]; then
    cat >&2 <<'EOF'
REFUSING TO APPLY.

Rewriting history without rotating first leaves the credential valid and still
readable in every existing clone. Rotate it (change the SIKERJA password), then
re-run with --apply --confirmed-rotated.
EOF
    exit 1
fi

echo
echo "STEP 4 — rewriting the real repository"
echo "  A mirror backup exists at ${BACKUP}"
git -C "${REPO}" filter-repo --replace-text "${EXPR}" --force 2>&1 | tail -3

cat <<EOF

REWRITE DONE (local only). History has changed, so the remotes are stale.

filter-repo removes the 'origin' remote by design. Re-add and force-push:

    cd ${REPO}
    git remote add origin https://github.com/asepsafrudin/mcp-universal-agent-system.git
    git config credential.helper '${REPO}/scripts/git_credential_helper.sh'
    git push --force --all origin
    git push --force --tags origin

Then tell every collaborator to re-clone (old clones still contain the secret).

Rollback:
    rm -rf ${REPO} && git clone ${BACKUP} ${REPO}
EOF