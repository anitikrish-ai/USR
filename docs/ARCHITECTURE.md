# Universal Swift Runtime (USR) — System Architecture

## Design Principles

1. **Upstream Compiler Preservation**: USR orchestrates the official `swift`, `swiftc`, `swift-build`, `swift-package`, `swift-test`, and `swift sdk` tools without forking Swift or LLVM.
2. **Strict Separation of Concerns**: The Python stdlib engine (`usr_core/`) and CLI (`bin/usr`) operate completely independently of the optional React/Express developer dashboard.
3. **Honest Validation Ladder**: Every build and test reports one of five evidence-backed states:
   1. `STATIC_CHECKED` — Source files scanned and manifest validated.
   2. `BUILD_PLANNED` — Exact compiler/linker command graph generated; target SDK/host unavailable for native compilation.
   3. `COMPILED` — Official Swift compiler produced a real binary artifact on disk with exit code 0.
   4. `EXECUTED` — Compiled binary was executed in the target/host runtime and exited with code 0.
   5. `VERIFIED` — Executed binary output and/or `swift test` assertions matched expected checks.

---

## Module Breakdown

```
                   +-------------------------------+
                   | Optional Web Dashboard (UI)   |
                   | React 19 + TypeScript + Vite  |
                   +---------------+---------------+
                                   | HTTP JSON (/api/*)
                   +---------------v---------------+
                   | Express Security Bridge       |
                   | server.ts (path confinement,  |
                   | arg allowlists, no shell=True)|
                   +---------------+---------------+
                                   | execFile(python3, -m usr_core.cli, --json)
+----------------------------------v------------------------------------+
|                    USR CLI & Core Engine (usr_core/)                  |
|                                                                       |
|  +------------------+  +----------------------+  +-----------------+  |
|  | CompilerManager  |  | CompatibilityEngine  |  |  SDKManager     |  |
|  | - Swift/LLVM     |  | - Import & API scan  |  | - swift sdk     |  |
|  | - Real builds    |  | - #if os() analysis  |  | - NDK/Win/Apple |  |
|  | - Diagnostics    |  | - Migration advisor  |  | - SHA256 verify |  |
|  +------------------+  +----------------------+  +-----------------+  |
|                                                                       |
|  +------------------+  +----------------------+  +-----------------+  |
|  | PlatformBridge   |  | OptimizationEngine   |  | PackageManager  |  |
|  | - Linux/Static   |  | - dev/balanced/rel/  |  | - SPM manifest  |  |
|  | - Android NDK    |  |   size/perf profiles |  | - Dep resolve   |  |
|  | - Windows MSVC   |  | - WMO, LTO, strip    |  | - Artifact cache|  |
|  | - Apple / WASI   |  | - Incremental cache  |  | - Reproducible  |  |
|  +------------------+  +----------------------+  +-----------------+  |
|                                                                       |
|  +------------------+  +----------------------+  +-----------------+  |
|  | RuntimeManager   |  |  BenchmarkEngine     |  | ProjectManager  |  |
|  | - ELF/Mach-O/PE  |  | - Build duration     |  | - usr init      |  |
|  | - ldd/readelf    |  | - Binary byte size   |  | - Import/Export |  |
|  | - Link mode      |  | - Startup ms + RSS   |  | - usr package   |  |
|  +------------------+  +----------------------+  +-----------------+  |
+-----------------------------------------------------------------------+
                                   |
                   +---------------v---------------+
                   | Official Swift / LLVM / SPM   |
                   | swift, swiftc, clang, ld.lld  |
                   +-------------------------------+
```

## Security & Reliability Architecture

- **No Shell Execution**: Both `usr_core/security.py` and `server.ts` invoke subprocesses strictly via argv arrays (`shell=False` / `execFile`), eliminating shell injection.
- **Strict Path Confinement**: Project paths, export archives, and source files are resolved with `os.path.realpath` / `path.resolve` and verified against allowed workspace roots (`resolved.startswith(base + os.sep)`).
- **No Auto-Execution of Imported Code**: Importing or analyzing a Swift project performs static inspection only; compilation and execution occur exclusively on explicit user command.
- **Overwrite Protection**: `usr init` and project imports refuse to overwrite existing directories unless `--force` is explicitly supplied.
- **Checksum Verification**: `usr sdk install` validates SHA-256 digests against verified catalog checksums or user-provided `--checksum` before extracting or registering any SDK archive.
- **Isolated Build Artifacts**: Builds write into per-target `.build/usr/<target>-<arch>-<profile>/` scratch directories so user source trees remain untouched and cross-target caches never collide.
