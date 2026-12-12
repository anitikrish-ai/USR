# USR v1.0.0 — Final Release Engineering Audit Report

## 1. Verification Environment

- **Host OS / Architecture**: Linux x86_64 (Debian-based container, 4.0 GiB RAM, 0 B swap)
- **Swift Toolchain Verified**: Official upstream `Swift version 6.0.3 (swift-6.0.3-RELEASE)` for `x86_64-unknown-linux-gnu`
  - Installed via `bash scripts/install-swift-linux.sh --minimal`
  - Upstream tarball SHA-256 verified during streaming download: `6f78203e4b0037c8ecfae89096433eb0ef198d20ae4b2ebfadf3c04209d2cde2`
- **Python Runtime**: Python 3 standard library only (`usr_core/` has zero third-party Python dependencies)
- **Web Dashboard & API**: Express 4 + React 19 + TypeScript + Vite 8 + Tailwind CSS 4

---

## 2. Release Verification Checklist Summary

| # | Release Gate | Status | Evidence |
|---|---|---|---|
| 1 | `npm run lint` (`tsc --noEmit`) | **PASS** | 0 TypeScript errors |
| 2 | Live browser verification of all 7 dashboard views | **PASS** | Headless Chromium (`1440x900` + `390x844`): 0 console errors, 0 console warnings across Dashboard, Project Manager, Compatibility Analyzer, Build Center, SDK Manager, Performance Center, and Settings |
| 3 | Frontend-to-Express API communication | **PASS** | Verified `/api/health`, `/api/info`, `/api/doctor`, `/api/projects`, `/api/projects/import`, `/api/analyze`, `/api/build`, `/api/package`, `/api/sdks/install`, `/api/benchmark`, `/api/settings`, `/api/release/download` |
| 4 | Dashboard error handling without Swift compiler | **PASS** | Tested prior to Swift installation: UI displays `Not Installed`, `0 / 8` host-ready targets, and explicit crimson diagnostic banner; `/api/build` returns `success: false`, `validation_level: BUILD_PLANNED`, and missing prerequisites |
| 5 | Interactive UI workflows (create, import, analyze, build, package) | **PASS** | Created and imported projects via UI with disk persistence verified across page reload; analyzed `AppleLegacyAuditSample`; built, executed (`USR_CORE_SHOWCASE_VERIFIED`), and packaged `USRCoreShowcase` (`USRCoreShowcase-linux-x86_64-size.zip`) |
| 6 | Release ZIP completeness check | **PASS** | Verified presence of `bin/usr`, `usr_core/`, `adapters/USRPlatformKit`, all 3 `samples/`, `server.ts`, `src/`, `tests/`, `scripts/`, `.devcontainer/`, `docs/`, `README.md`, `LICENSE`; excluded `.build/`, `node_modules/`, `dist/`, `.usr/`, `.playwright-cli/`, ephemeral `projects/` |
| 7 | Deterministic SHA-256 reproducibility | **PASS** | Consecutive runs of `python3 scripts/build-release-zip.py` produce identical ZIP bytes and SHA-256 digest matching `sha256sum` |
| 8 | Clean-environment ZIP extraction & re-test | **PASS** | Extracted to `/tmp/usr_clean_verify`, ran `scripts/install-usr.sh`, full Python `unittest` suite, native Swift build & execution (`USRCoreShowcase`), and `USRPlatformKit` XCTests |
| 9 | Python, TypeScript, and Swift test suites | **PASS** | TypeScript: 7/7 passing; Python: 16/16 passing; Swift XCTest: 5/5 passing (`USRPlatformKitTests` 3/3, `USRCoreShowcaseTests` 2/2) |
| 10 | Optimization profiles & benchmark methodology | **PASS** | Verified `dev`, `balanced`, `release`, `size`, and `perf` profiles on `USRCoreShowcase` (5 execution runs per profile, median/mean startup latency, binary size, and `/usr/bin/time -f %M` peak RSS) |
| 11 | SDK installation security & checksum validation | **PASS** | Verified HTTPS-only enforcement, upstream host allowlist rejection, mandatory SHA-256 enforcement, tampered-archive checksum rejection, and non-macOS Apple SDK refusal |
| 12 | Unsupported / unready target build refusal | **PASS** | Verified `android`, `windows`, `macos`, `ios`, `ipados`, `wasm`, and `linux-static` all exit non-zero (`code=2`), `success=false`, `validation_level=BUILD_PLANNED`, with explicit missing prerequisites |

---

## 3. Defects Found & Fixed During Release Verification

1. **Compatibility Analyzer `@objc` Detection (`usr_core/compatibility_engine.py`)**:
   - `\b@objc\b` failed to match because `@` is a non-word character. Fixed to `(?<!\w)@objc\b`.
2. **Per-Target Compatibility Status Isolation (`usr_core/compatibility_engine.py`)**:
   - Findings such as `UIKit` (unsupported on Linux, partially supported on macOS via Mac Catalyst) previously promoted macOS to `UNSUPPORTED`. Fixed by storing per-target status maps (`target_statuses`) on each finding and aggregating each target independently.
3. **Linux SwiftPM `perf` Profile Linker Failure (`usr_core/optimization_engine.py`, `usr_core/compiler_manager.py`, `usr_core/cli.py`)**:
   - Passing `-Xswiftc -lto=llvm-thin` together with `-Xlinker -fuse-ld=lld` broke SwiftPM's `.swift.o` driver link command on Linux x86_64. Fixed by using `-Xswiftc -use-ld=lld` on Linux ELF and reserving `-lto=llvm-thin` for Apple `ld64`; expanded diagnostic regexes to capture `clang`/`ld`/`lld`/`swiftc` errors and surfaced compiler stdout on failure.
4. **ProjectsView Tab Switch Race (`src/components/ProjectsView.tsx`)**:
   - Calling `setMode('list')` after `await onRefresh()` pulled the user back to the list tab if they switched tabs while refreshing. Fixed by transitioning state before awaiting refresh.
5. **Workspace Listing Latency (`usr_core/package_manager.py`, `usr_core/project_manager.py`, `src/components/SettingsView.tsx`)**:
   - `list_projects()` previously invoked `swift package dump-package` for every project on every `/api/info` call (~10s). Switched `list_projects()` to fast manifest parsing (`use_swiftpm=False`, <200ms) while preserving full `swift package dump-package` during `analyze`, `build`, and `test`.
6. **Low-Memory Container Streaming Installer (`scripts/install-swift-linux.sh`)**:
   - Replaced disk-buffered `/tmp` download with zero-buffer streaming `curl | tee >(sha256sum) | tar` and added `--minimal` extraction to stay well within 4 GiB RAM containers without sacrificing SHA-256 verification.
7. **Mobile Header Title Truncation (`src/components/TopBar.tsx`)**:
   - Made the `Refresh State` button icon-only below the `sm` breakpoint (`aria-label="Refresh workspace state"`) so mobile (`390px`) displays the full active view title cleanly.

---

## 4. Measured Optimization Profile Benchmarks (`USRCoreShowcase`, Linux x86_64, Swift 6.0.3)

Methodology: Each profile performs a clean native compilation via `swift build`, records wall-clock build time and final ELF executable byte size (with `strip --strip-unneeded` applied for `size`), then executes the compiled binary 5 times to measure median/mean startup latency (`time.perf_counter`) and Peak RSS (`/usr/bin/time -f %M`).

| Profile | Build Time (ms) | Binary Size (bytes) | Delta vs `dev` | Median Startup (ms) | Peak RSS (KB) | Validation |
|---|---:|---:|---:|---:|---:|---|
| `dev` | 3113.79 | 275,512 | baseline | 14.726 | 40,384.0 | `VERIFIED` |
| `balanced` | 4570.03 | 159,720 | -42.0% | 14.202 | 44,404.0 | `VERIFIED` |
| `release` | 2948.10 | 159,712 | -42.0% | 13.359 | 42,660.0 | `VERIFIED` |
| `size` | 2933.12 | 56,176 | -79.6% | 15.168 | 40,928.0 | `VERIFIED` |
| `perf` | 2911.15 | 158,224 | -42.6% | 15.004 | 45,400.0 | `VERIFIED` |

---

## 5. Honest Target Platform Verification Matrix

| Target | Triple | Host Readiness (This Linux x86_64 Host) | Validation Status | Notes |
|---|---|---|---|---|
| `linux` (Native glibc) | `x86_64-unknown-linux-gnu` | **READY** | **VERIFIED** | Native Swift 6.0.3 compilation, execution, XCTest, packaging, and 5-profile benchmarks verified end-to-end |
| `linux-static` (Static Musl SDK) | `x86_64-swift-linux-musl` | Requires Swift Static Linux SDK (`swift sdk install`) | `NOT_VERIFIED` | Refuses build cleanly until official Static Linux SDK is installed |
| `android` (arm64-v8a / x86_64) | `aarch64-unknown-linux-android28` | Requires official Swift Android SDK + Android NDK (`ANDROID_NDK_HOME`) | `NOT_VERIFIED` | Refuses build cleanly; no fake cross-compilation |
| `windows` (MSVC x86_64) | `x86_64-unknown-windows-msvc` | Requires native Windows host with Swift for Windows + MSVC Build Tools | `NOT_VERIFIED` | Refuses build cleanly on Linux |
| `macos` (arm64 / x86_64) | `arm64-apple-macosx` | Requires macOS host with Xcode / Command Line Tools | `NOT_VERIFIED` | Apple SDK licensing and Mach-O toolchain require macOS |
| `ios` (arm64) | `arm64-apple-ios` | Requires macOS host with Xcode + iOS SDK | `NOT_VERIFIED` | Apple-exclusive frameworks (`SwiftUI`, `UIKit`) are accurately flagged by compatibility engine |
| `ipados` (arm64) | `arm64-apple-ios` | Requires macOS host with Xcode + iPadOS SDK | `NOT_VERIFIED` | Requires macOS + Xcode |
| `wasm` (WASI) | `wasm32-unknown-wasi` | Requires compatible Swift WASI SDK (`swift sdk install`) | `NOT_VERIFIED` | Refuses build cleanly until official/compatible WASI SDK is installed |
