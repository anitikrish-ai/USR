#!/usr/bin/env bash
set -euo pipefail

# Install the USR (Universal Swift Runtime) standalone CLI into /usr/local/bin/usr
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
chmod +x "${REPO_ROOT}/bin/usr"

TARGET_BIN="${USR_INSTALL_DIR:-/usr/local/bin}/usr"
mkdir -p "$(dirname "${TARGET_BIN}")"
ln -sf "${REPO_ROOT}/bin/usr" "${TARGET_BIN}"

echo "Installed USR CLI at ${TARGET_BIN} -> ${REPO_ROOT}/bin/usr"
echo "Note: Keep ${REPO_ROOT} in place because ${TARGET_BIN} symlinks directly to it."
"${TARGET_BIN}" --version
"${TARGET_BIN}" doctor || true
