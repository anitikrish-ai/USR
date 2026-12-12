#!/usr/bin/env bash
set -euo pipefail

# Reproducible installer for the official Swift 6.0.3 Debian 12 (bookworm) x86_64 toolchain.
SWIFT_VERSION="6.0.3"
TARBALL_URL="https://download.swift.org/swift-${SWIFT_VERSION}-release/debian12/swift-${SWIFT_VERSION}-RELEASE/swift-${SWIFT_VERSION}-RELEASE-debian12.tar.gz"
EXPECTED_SHA256="6f78203e4b0037c8ecfae89096433eb0ef198d20ae4b2ebfadf3c04209d2cde2"
INSTALL_DIR="/opt/swift-${SWIFT_VERSION}"
TMP_ARCHIVE="/tmp/swift-${SWIFT_VERSION}-debian12.tar.gz"

MINIMAL=0
if [[ "${1:-}" == "--minimal" ]]; then
  MINIMAL=1
fi

if [[ -x "${INSTALL_DIR}/usr/bin/swift" ]]; then
  echo "Swift ${SWIFT_VERSION} already installed at ${INSTALL_DIR}."
else
  echo "Downloading & extracting official Swift ${SWIFT_VERSION} (Debian 12 x86_64) with streaming SHA-256 verification..."
  mkdir -p "${INSTALL_DIR}"
  SHA_FILE="$(mktemp)"
  trap 'rm -f "${SHA_FILE}"' EXIT

  TAR_EXCLUDES=()
  if [[ "${MINIMAL}" == "1" ]]; then
    TAR_EXCLUDES=(
      --exclude='*/usr/bin/lldb*'
      --exclude='*/usr/lib/liblldb*'
      --exclude='*/usr/bin/swift-docc*'
      --exclude='*/usr/bin/sourcekit-lsp'
      --exclude='*/usr/share/doc/*'
    )
  fi

  curl -fSL "${TARBALL_URL}" \
    | tee >(sha256sum | awk '{print $1}' > "${SHA_FILE}") \
    | tar --no-same-owner --no-same-permissions "${TAR_EXCLUDES[@]}" -xz --strip-components=1 -C "${INSTALL_DIR}"

  for _ in 1 2 3 4 5; do
    [[ -s "${SHA_FILE}" ]] && break
    sleep 0.2
  done

  ACTUAL_SHA256="$(cat "${SHA_FILE}")"
  if [[ "${ACTUAL_SHA256}" != "${EXPECTED_SHA256}" ]]; then
    echo "ERROR: SHA-256 mismatch! Expected ${EXPECTED_SHA256}, got ${ACTUAL_SHA256}" >&2
    rm -rf "${INSTALL_DIR}"
    exit 1
  fi
  echo "SHA-256 verified: ${ACTUAL_SHA256}"
fi

ln -sf "${INSTALL_DIR}/usr/bin/swift" /usr/local/bin/swift
ln -sf "${INSTALL_DIR}/usr/bin/swiftc" /usr/local/bin/swiftc
ln -sf "${INSTALL_DIR}/usr/bin/clang" /usr/local/bin/clang
ln -sf "${INSTALL_DIR}/usr/bin/clang++" /usr/local/bin/clang++

swift --version
