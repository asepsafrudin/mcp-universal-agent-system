#!/usr/bin/env bash
# fetch.sh — unduh & verifikasi engine Impeccable (linux-x64) ke vendor/impeccable/bin/
# Bagian TASK-188 Fase 1. Tanpa sudo. Tanpa node/cargo.
set -euo pipefail

PKG="@impeccable/cli-linux-x64"
VERSION="0.1.14"
TARBALL_URL="https://registry.npmjs.org/${PKG}/-/cli-linux-x64-${VERSION}.tgz"
TARBALL_SHA256="246a35ffa0cc76f69ef5ccaea822d08b9444a6a9ba62af84c80c8420ddc03cf1"
BINARY_SHA256="3d31ec1a664ac35c815ea1d7c10abad1155ce364d0f461157eb837a34368efb6"
EXPECTED_ENGINE_VERSION="4.0.0"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo ">> Mengunduh ${PKG}@${VERSION} ..."
curl -fsSL "$TARBALL_URL" -o "$TMP/pkg.tgz"

echo ">> Verifikasi checksum tarball ..."
echo "$TARBALL_SHA256  $TMP/pkg.tgz" | sha256sum -c -

echo ">> Ekstrak ..."
tar -xzf "$TMP/pkg.tgz" -C "$TMP"

echo ">> Pasang binary ke ${HERE}/bin/ ..."
mkdir -p "$HERE/bin"
cp "$TMP/package/bin/impeccable" "$HERE/bin/impeccable"
chmod +x "$HERE/bin/impeccable"
cp "$TMP/package/LICENSE" "$HERE/LICENSE"

echo ">> Verifikasi checksum binary ..."
echo "$BINARY_SHA256  $HERE/bin/impeccable" | sha256sum -c -

echo ">> Verifikasi engine version ..."
GOT="$(DO_NOT_TRACK=1 "$HERE/bin/impeccable" --version)"
if [ "$GOT" != "$EXPECTED_ENGINE_VERSION" ]; then
  echo "ERROR: engine version '$GOT' != '$EXPECTED_ENGINE_VERSION'" >&2
  exit 1
fi

echo "✅ Engine Impeccable v${GOT} siap di ${HERE}/bin/impeccable"
