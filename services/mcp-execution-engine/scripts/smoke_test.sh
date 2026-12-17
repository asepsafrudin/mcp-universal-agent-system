#!/usr/bin/env bash
# End-to-end smoke test: pipe a scripted MCP session through the real binary
# over stdio and print the JSON-RPC responses.
#
# Usage: scripts/smoke_test.sh [path-to-binary]
set -euo pipefail

BIN="${1:-target/debug/mcp-execution-engine}"
WORKSPACE="$(mktemp -d)"
trap 'rm -rf "$WORKSPACE"' EXIT

if [[ ! -x "$BIN" ]]; then
  echo "binary not found: $BIN — run 'cargo build' first" >&2
  exit 1
fi

MCP_LOG="${MCP_LOG:-warn}" "$BIN" --workspace "$WORKSPACE" <<'EOF'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"smoke","version":"0.1.0"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"ping"}
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"execute_code","arguments":{"language":"python","code":"print('halo dari Python')"}}}
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"execute_code","arguments":{"language":"javascript","code":"console.log('halo dari Node', 40 + 2);"}}}
{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"execute_code","arguments":{"language":"python","code":"import sys\nprint('stdout baris')\nsys.stderr.write('stderr baris\\n')\nsys.exit(7)"}}}
{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"execute_code","arguments":{"language":"python","code":"import time\ntime.sleep(30)","timeout_secs":1}}}
{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"validate_syntax","arguments":{"language":"typescript","code":"const greet = (name: string): string => `hi ${name}`;"}}}
{"jsonrpc":"2.0","id":9,"method":"tools/call","params":{"name":"validate_syntax","arguments":{"language":"python","code":"def broken(:\n    pass"}}}
EOF
