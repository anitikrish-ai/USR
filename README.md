# USR — Universal Swift Runtime

**USR (Universal Swift Runtime)** is a lightweight, upstream-aligned cross-platform Swift compilation, compatibility analysis, SDK management, and runtime engineering ecosystem.

It orchestrates the official open-source Swift compiler, LLVM/Clang toolchain, and Swift Package Manager without forking Swift or introducing a heavyweight virtual machine.

## Architecture Overview

- **Standalone CLI (`bin/usr`, `usr_core/`)**: Zero third-party Python dependencies (Python 3.10+ standard library only). Operates completely independently of the optional web dashboard.
- **Official Compiler Integration**: Discovers and invokes the genuine `swift`, `swiftc`, `swift-build`, `swift-test`, `swift-package`, `swift sdk`, `clang`, and `ld.lld` binaries.
- **Portable Swift Adapter Kit (`adapters/USRPlatformKit`)**: Reusable Swift 6 package providing cross-platform OS/arch introspection, Foundation file utilities, and `@_cdecl` C ABI exports for Android JNI and Windows FFI.
- **Optional Developer Dashboard (`server.ts` + `src/`)**: React 19 + TypeScript developer interface communicating with `usr_core` over a security-hardened Express API (no compiler logic in browser JavaScript).

---

## Quick Start (Reproducible Setup)

### 1. Install Official Swift 6.0.3 (Debian 12 / Linux x86_64)

```bash
bash scripts/install-swift-linux.sh
```

On macOS, install Xcode Command Line Tools (`xcode-select --install`). On Windows, install the official Swift Windows toolchain from [swift.org/install/windows](https://www.swift.org/install/windows/). Alternatively, open this repository in GitHub Codespaces using `.devcontainer/devcontainer.json`.

### 2. Install the `usr` CLI

```bash
bash scripts/install-usr.sh
usr doctor
```

### 3. Essential CLI Commands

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

### 4. Optional Developer Dashboard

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

# 2. TypeScript server security & UI helper unit tests
npx --yes tsx --test src/server/security.test.ts src/utils/usrHelpers.test.ts

# 3. Native Swift package test suites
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
