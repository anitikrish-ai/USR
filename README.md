# USR v1.0.0 — Universal Swift Runtime

**USR (Universal Swift Runtime) v1.0.0** is a lightweight, upstream-aligned cross-platform Swift compilation, compatibility analysis, SDK management, and runtime engineering ecosystem.

It orchestrates the official open-source Swift compiler, LLVM/Clang toolchain, and Swift Package Manager without forking Swift or introducing a heavyweight virtual machine.

- **Repository**: [github.com/anitikrish-ai/USR](https://github.com/anitikrish-ai/USR)
- **Version**: `1.0.0` (consistent across `package.json`, `pyproject.toml`, and `usr_core/__init__.py`)

---

## Verified vs. Theoretical Platform Support (v1.0.0)

USR strictly separates **verified platform execution** from **theoretical upstream Swift / SDK compatibility**. Only targets that have been genuinely compiled, executed, and verified are marked `VERIFIED`.

### Actually Verified in v1.0.0

| Target | Triple | Validation Level | Notes |
| --- | --- | --- | --- |
| **Linux (Native glibc)** | `x86_64-unknown-linux-gnu` | **Level 5: `VERIFIED`** | Compiled, executed, XCTest-verified, packaged, and 5-profile benchmarked with official Swift `6.0.3` on Debian 12 `x86_64` |

### Theoretical / Unverified Targets (Requires External Host or SDK)

| Target | Triple | Status in v1.0.0 | External Requirements |
| --- | --- | --- | --- |
| **Linux Static (musl)** | `x86_64-swift-linux-musl` | `NOT_VERIFIED` | Official Static Linux SDK (`usr sdk install swift-6.0.3-static-linux`) |
| **Android** | `aarch64-unknown-linux-android28` | `NOT_VERIFIED` | Official [Swift SDK for Android](https://www.swift.org/documentation/articles/swift-sdk-for-android-getting-started.html) + Android NDK r27d+ (`ANDROID_NDK_HOME`) |
| **Windows** | `x86_64-unknown-windows-msvc` | `NOT_VERIFIED` | Windows host + [Swift for Windows](https://www.swift.org/install/windows/) + MSVC / Windows SDK |
| **macOS / iOS / iPadOS** | `arm64-apple-macosx` / `arm64-apple-ios` | `NOT_VERIFIED` | macOS host + [Xcode](https://developer.apple.com/xcode/) + licensed Apple SDKs |
| **WebAssembly (WASI)** | `wasm32-unknown-wasi` | **`NOT_VERIFIED`** | Explicitly `NOT_VERIFIED` until real `wasm32-unknown-wasi` compilation and WASI runtime execution (`wasmtime`/`wasmer`/`wasmkit`) are demonstrated ([Swift Wasm guide](https://www.swift.org/documentation/articles/wasm-getting-started.html)) |

See [docs/COMPATIBILITY_MATRIX.md](docs/COMPATIBILITY_MATRIX.md) for the full separation between verified runtime support and theoretical static-analysis rules.

---

## Architecture Overview

- **Standalone CLI (`bin/usr`, `usr_core/`)**: Zero third-party Python dependencies (Python 3.10+ standard library only). Operates completely independently of the optional web dashboard.
- **Official Compiler Integration**: Discovers and invokes the genuine `swift`, `swiftc`, `swift-build`, `swift-test`, `swift-package`, `swift sdk`, `clang`, and `ld.lld` binaries.
- **Portable Swift Adapter Kit (`adapters/USRPlatformKit`)**: Reusable Swift 6 package providing cross-platform OS/arch introspection, Foundation file utilities, and `@_cdecl` C ABI exports for Android JNI and Windows FFI.
- **Optional Developer Dashboard (`server.ts` + `src/`)**: React 19 + TypeScript developer interface communicating with `usr_core` over a security-hardened Express API (no compiler logic in browser JavaScript).

---

## Installation & Quick Start

### 1. Download & Verify Release Archive (or Clone Repository)

```bash
# Verify checksum against the published .sha256 file
sha256sum -c usr-release-v1.0.0.zip.sha256

# Extract to a permanent directory (for example /opt/usr-v1.0.0 or ~/.local/share/usr-v1.0.0)
unzip usr-release-v1.0.0.zip -d ~/.local/share/
cd ~/.local/share/usr-v1.0.0
```

> **Important — Keep the extracted repository directory in place:** `scripts/install-usr.sh` installs a symlink at `/usr/local/bin/usr` pointing to `<extracted-directory>/bin/usr`, which loads `usr_core/` from that directory. Do **not** delete or move the extracted folder after running `scripts/install-usr.sh`. If you move the folder later, re-run `bash scripts/install-usr.sh` (or install as a Python package via `pip install .`).

### 2. Install Official Swift 6.0.3

On Debian 12 / Linux `x86_64` (SHA-256 verified streaming installer; add `--minimal` for low-RAM containers):

```bash
bash scripts/install-swift-linux.sh
# Low-RAM / container option:
# bash scripts/install-swift-linux.sh --minimal
```

On other platforms, install the official upstream Swift toolchain from [swift.org/install](https://www.swift.org/install/):
- **macOS**: Xcode / Xcode Command Line Tools (`xcode-select --install`)
- **Windows**: [swift.org/install/windows](https://www.swift.org/install/windows/)
- **Dev Container / Codespaces**: `.devcontainer/devcontainer.json`

### 3. Install the `usr` CLI

```bash
# Run from the permanent extracted repository directory:
bash scripts/install-usr.sh
usr --version
usr doctor
```

To install into a custom directory without root access:

```bash
USR_INSTALL_DIR="$HOME/.local/bin" bash scripts/install-usr.sh
```

### 4. Essential CLI Commands

```bash
usr init MyProject                                      # Scaffold a portable Swift 6 package
usr doctor                                              # Audit compiler, LLVM, linker & SDKs
usr info                                                # Full workspace & host summary
usr targets                                             # View all target platforms & host readiness
usr sdk list                                            # List detected SDKs & official catalog
usr sdk install swift-6.0.3-static-linux                # SHA-256 verified SDK bundle install
usr compatibility samples/AppleLegacyAuditSample        # Platform compatibility matrix
usr analyze samples/AppleLegacyAuditSample              # Detailed API & migration diagnostics
usr build USRCoreShowcase --target linux --profile size --run
usr build USRCoreShowcase --target android --plan-only  # Inspect exact Android NDK plan
usr test USRCoreShowcase                                # Run real `swift test` suite
usr benchmark USRCoreShowcase --profiles dev,release,size,perf --runs 5
usr package USRCoreShowcase --target linux --profile size
usr clean USRCoreShowcase                               # Clean isolated USR build caches
```

Add `--json` before any subcommand (e.g. `usr --json targets`) for structured machine output.

### 5. Optional Developer Dashboard

```bash
npm install
npm run dev
# Opens on http://localhost:3000
```

---

## Automated Tests

```bash
# 1. Python CLI, compiler, execution, security & packaging suite
python3 -m unittest discover -s tests -v

# 2. TypeScript lint, server security & UI helper unit tests
npm run lint
npx --yes tsx --test src/server/security.test.ts src/utils/usrHelpers.test.ts

# 3. Native Swift package test suites (requires Swift toolchain)
usr test USRPlatformKit
usr test USRCoreShowcase
```

---

## Documentation

- [Technical Feasibility Report](docs/FEASIBILITY_REPORT.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Compatibility Matrix](docs/COMPATIBILITY_MATRIX.md)
- [Engineering Roadmap](docs/ROADMAP.md)
- [Final Engineering & Release Audit Report](docs/ENGINEERING_AUDIT_REPORT.md)

## License & Upstream Attribution

Licensed under the **Apache License 2.0** (matching upstream Swift). See [LICENSE](LICENSE) for full attribution of upstream open-source Swift, LLVM, and Swift Package Manager projects.
