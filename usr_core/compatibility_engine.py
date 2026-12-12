"""Compatibility Engine: analyzes Swift source trees, imports, conditional guards, and platform API usage."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from usr_core.models import CompatibilityFinding, CompatibilityStatus, ValidationLevel

ALL_TARGETS = ("linux", "linux-static", "android", "windows", "macos", "ios", "ipados", "wasm")

# Grounded knowledge base of Swift modules and Apple-exclusive / platform-specific frameworks.
# Never promises Apple proprietary frameworks work on non-Apple OSes.
MODULE_RULES: dict[str, dict[str, Any]] = {
    "Swift": {
        "category": "Standard Library",
        "support": {t: CompatibilityStatus.SUPPORTED.value for t in ALL_TARGETS},
        "recommendation": "Fully portable across all Swift targets.",
    },
    "Foundation": {
        "category": "Core Library",
        "support": {
            "linux": CompatibilityStatus.SUPPORTED.value,
            "linux-static": CompatibilityStatus.SUPPORTED.value,
            "android": CompatibilityStatus.PARTIALLY_SUPPORTED.value,
            "windows": CompatibilityStatus.SUPPORTED.value,
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            "wasm": CompatibilityStatus.PARTIALLY_SUPPORTED.value,
        },
        "recommendation": "Use FoundationEssentials where possible; guard networking APIs with `#if canImport(FoundationNetworking)` on Linux/Android/Windows.",
    },
    "FoundationEssentials": {
        "category": "Core Library",
        "support": {t: CompatibilityStatus.SUPPORTED.value for t in ALL_TARGETS},
        "recommendation": "Recommended lightweight cross-platform Foundation subset.",
    },
    "FoundationNetworking": {
        "category": "Networking",
        "support": {
            "linux": CompatibilityStatus.SUPPORTED.value,
            "linux-static": CompatibilityStatus.PARTIALLY_SUPPORTED.value,
            "android": CompatibilityStatus.PARTIALLY_SUPPORTED.value,
            "windows": CompatibilityStatus.SUPPORTED.value,
            "macos": CompatibilityStatus.REQUIRES_ADAPTER.value,
            "ios": CompatibilityStatus.REQUIRES_ADAPTER.value,
            "ipados": CompatibilityStatus.REQUIRES_ADAPTER.value,
            "wasm": CompatibilityStatus.UNSUPPORTED.value,
        },
        "recommendation": "Always wrap with `#if canImport(FoundationNetworking) import FoundationNetworking #endif`; on macOS/iOS URLSession lives in Foundation.",
    },
    "Dispatch": {
        "category": "Concurrency",
        "support": {
            "linux": CompatibilityStatus.SUPPORTED.value,
            "linux-static": CompatibilityStatus.SUPPORTED.value,
            "android": CompatibilityStatus.SUPPORTED.value,
            "windows": CompatibilityStatus.SUPPORTED.value,
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            "wasm": CompatibilityStatus.PARTIALLY_SUPPORTED.value,
        },
        "recommendation": "Prefer Swift Structured Concurrency (`async`/`await`, `Task`, `actor`) for maximum portability including WASI.",
    },
    "Darwin": {
        "category": "OS C Library",
        "support": {
            "linux": CompatibilityStatus.UNSUPPORTED.value,
            "linux-static": CompatibilityStatus.UNSUPPORTED.value,
            "android": CompatibilityStatus.UNSUPPORTED.value,
            "windows": CompatibilityStatus.UNSUPPORTED.value,
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            "wasm": CompatibilityStatus.UNSUPPORTED.value,
        },
        "recommendation": "Replace direct `import Darwin` with `#if canImport(Darwin) import Darwin #elseif canImport(Glibc) import Glibc #elseif canImport(Musl) import Musl #elseif canImport(Android) import Android #elseif canImport(WinSDK) import WinSDK #elseif canImport(WASILibc) import WASILibc #endif`.",
    },
    "Glibc": {
        "category": "OS C Library",
        "support": {
            "linux": CompatibilityStatus.SUPPORTED.value,
            "linux-static": CompatibilityStatus.UNSUPPORTED.value,
            "android": CompatibilityStatus.UNSUPPORTED.value,
            "windows": CompatibilityStatus.UNSUPPORTED.value,
            "macos": CompatibilityStatus.UNSUPPORTED.value,
            "ios": CompatibilityStatus.UNSUPPORTED.value,
            "ipados": CompatibilityStatus.UNSUPPORTED.value,
            "wasm": CompatibilityStatus.UNSUPPORTED.value,
        },
        "recommendation": "Guard `import Glibc` with `#if canImport(Glibc)` and provide `Darwin`/`Musl`/`WinSDK` branches.",
    },
    "WinSDK": {
        "category": "OS C Library",
        "support": {
            "windows": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t != "windows"},
        },
        "recommendation": "Guard `import WinSDK` with `#if os(Windows)` or `#if canImport(WinSDK)`.",
    },
    "SwiftUI": {
        "category": "Apple UI Framework",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            "linux": CompatibilityStatus.UNSUPPORTED.value,
            "linux-static": CompatibilityStatus.UNSUPPORTED.value,
            "android": CompatibilityStatus.UNSUPPORTED.value,
            "windows": CompatibilityStatus.UNSUPPORTED.value,
            "wasm": CompatibilityStatus.UNSUPPORTED.value,
        },
        "recommendation": "SwiftUI is Apple-proprietary. Extract shared state & business logic into a portable SwiftPM library; implement native UI per platform (Jetpack Compose on Android, WinUI on Windows, GTK4/Web on Linux/Wasm).",
    },
    "UIKit": {
        "category": "Apple UI Framework",
        "support": {
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            "macos": CompatibilityStatus.PARTIALLY_SUPPORTED.value,
            "linux": CompatibilityStatus.UNSUPPORTED.value,
            "linux-static": CompatibilityStatus.UNSUPPORTED.value,
            "android": CompatibilityStatus.UNSUPPORTED.value,
            "windows": CompatibilityStatus.UNSUPPORTED.value,
            "wasm": CompatibilityStatus.UNSUPPORTED.value,
        },
        "recommendation": "UIKit is exclusive to iOS/iPadOS/Mac Catalyst. Decouple business logic from UIViewController and bridge platform UI via USRPlatformKit C ABI.",
    },
    "AppKit": {
        "category": "Apple UI Framework",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t != "macos"},
        },
        "recommendation": "AppKit is exclusive to macOS. Move core logic into a platform-independent Swift module.",
    },
    "Combine": {
        "category": "Apple Reactive Framework",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            "linux": CompatibilityStatus.UNSUPPORTED.value,
            "linux-static": CompatibilityStatus.UNSUPPORTED.value,
            "android": CompatibilityStatus.UNSUPPORTED.value,
            "windows": CompatibilityStatus.UNSUPPORTED.value,
            "wasm": CompatibilityStatus.UNSUPPORTED.value,
        },
        "recommendation": "Replace Combine publishers with Swift Concurrency `AsyncSequence` / `AsyncStream` (`swift-async-algorithms`), which are portable across all platforms.",
    },
    "CoreData": {
        "category": "Apple Persistence Framework",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t not in ("macos", "ios", "ipados")},
        },
        "recommendation": "CoreData is Apple-only. Use SQLite via portable Swift wrappers (e.g., GRDB/SQLite C bridge) or Codable file persistence via USRPlatformKit.",
    },
    "CloudKit": {
        "category": "Apple Cloud Service",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t not in ("macos", "ios", "ipados")},
        },
        "recommendation": "CloudKit is an Apple proprietary service. Abstract cloud sync behind a protocol backed by standard HTTPS REST/JSON APIs on non-Apple targets.",
    },
    "Metal": {
        "category": "Apple GPU API",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t not in ("macos", "ios", "ipados")},
        },
        "recommendation": "Metal is Apple-only. Use Vulkan/OpenGL ES on Android/Linux, Direct3D/Vulkan on Windows, or WebGPU on WebAssembly behind a renderer protocol.",
    },
    "ObjectiveC": {
        "category": "Apple Runtime Interop",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t not in ("macos", "ios", "ipados")},
        },
        "recommendation": "Objective-C runtime does not exist on Linux, Windows, Android, or WebAssembly. Remove `@objc` / `NSObject` inheritance from portable models.",
    },
    "CoreGraphics": {
        "category": "Apple Graphics Framework",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t not in ("macos", "ios", "ipados")},
        },
        "recommendation": "Replace `CGFloat`/`CGPoint`/`CGRect` in shared logic with portable Swift structs (`Double` / custom `USRRect`).",
    },
    "Security": {
        "category": "Apple Security/Keychain",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t not in ("macos", "ios", "ipados")},
        },
        "recommendation": "Apple Security/Keychain APIs are unavailable on Linux/Android/Windows. Use `swift-crypto` for cryptography and platform adapters (Android Keystore / DPAPI / libsecret) for credential storage.",
    },
    "HealthKit": {
        "category": "Apple Proprietary Framework",
        "support": {
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t not in ("ios", "ipados")},
        },
        "recommendation": "HealthKit is Apple-exclusive. Define a portable repository protocol and implement Android Health Connect on Android.",
    },
    "StoreKit": {
        "category": "Apple Commerce Framework",
        "support": {
            "macos": CompatibilityStatus.SUPPORTED.value,
            "ios": CompatibilityStatus.SUPPORTED.value,
            "ipados": CompatibilityStatus.SUPPORTED.value,
            **{t: CompatibilityStatus.UNSUPPORTED.value for t in ALL_TARGETS if t not in ("macos", "ios", "ipados")},
        },
        "recommendation": "StoreKit is Apple-exclusive. Use an adapter protocol for Google Play Billing on Android or web checkout on desktop/web.",
    },
}

API_PATTERN_RULES: list[tuple[re.Pattern[str], str, str, list[str], str]] = [
    (
        re.compile(r"(?<!\w)@objc\b"),
        "@objc attribute",
        CompatibilityStatus.UNSUPPORTED.value,
        ["linux", "linux-static", "android", "windows", "wasm"],
        "The Objective-C runtime is unavailable on non-Apple targets. Use pure Swift types or `@_cdecl` for C FFI exports.",
    ),
    (
        re.compile(r"\bNSObject\b"),
        "NSObject inheritance",
        CompatibilityStatus.PARTIALLY_SUPPORTED.value,
        ["linux", "linux-static", "android", "windows", "wasm"],
        "Prefer value types (`struct`) or pure Swift classes instead of inheriting from `NSObject`.",
    ),
    (
        re.compile(r"\bURLSession\b"),
        "URLSession networking",
        CompatibilityStatus.REQUIRES_ADAPTER.value,
        ["linux", "linux-static", "android", "windows", "wasm"],
        "On Linux/Android/Windows, `URLSession` requires `#if canImport(FoundationNetworking) import FoundationNetworking #endif`; on Wasm use JS Fetch / WASI HTTP adapter.",
    ),
    (
        re.compile(r"\bUserDefaults\b"),
        "UserDefaults persistence",
        CompatibilityStatus.REQUIRES_ADAPTER.value,
        ["android", "wasm"],
        "`UserDefaults` behavior varies across non-Apple platforms. Use JSON/Codable file storage or a key-value adapter protocol.",
    ),
    (
        re.compile(r"\bFileManager\b"),
        "FileManager I/O",
        CompatibilityStatus.PARTIALLY_SUPPORTED.value,
        ["wasm"],
        "FileManager is supported on Linux/Windows/macOS/Android (within app sandbox), while WASI requires preopened directory descriptors.",
    ),
]

IMPORT_RE = re.compile(r"^\s*(?:@preconcurrency\s+)?(?:(?:public|internal|private|fileprivate|package)\s+)?import\s+(?:(?:typealias|struct|class|enum|protocol|let|var|func)\s+)?([A-Za-z_][A-Za-z0-9_]*)")
COND_IF_RE = re.compile(r"^\s*#if\s+(.+)$")
COND_ELSE_RE = re.compile(r"^\s*#(?:elseif|else)\b")
COND_ENDIF_RE = re.compile(r"^\s*#endif\b")


def analyze_swift_source_text(
    source_code: str,
    virtual_filename: str = "Input.swift",
    target_filter: str | None = None,
) -> dict[str, Any]:
    """Analyze a single Swift source string for imports, guarded blocks, and API portability."""
    imports_found: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    feature_usage = {
        "async_await": bool(re.search(r"\b(async|await)\b", source_code)),
        "actors": bool(re.search(r"\bactor\s+[A-Za-z_]", source_code)),
        "generics": bool(re.search(r"<[A-Z][A-Za-z0-9_]*(\s*:\s*[A-Za-z0-9_&\s]+)?>", source_code)),
        "protocols": bool(re.search(r"\bprotocol\s+[A-Za-z_]", source_code)),
        "closures": bool(re.search(r"\{\s*(?:\[[^\]]*\]\s*)?(?:\([^)]*\)|[A-Za-z_][A-Za-z0-9_,\s]*)\s+in\b", source_code)),
        "error_handling": bool(re.search(r"\b(throws|try|catch)\b", source_code)),
        "c_ffi_exports": bool(re.search(r"@_cdecl\s*\(", source_code)),
        "conditional_compilation": bool(re.search(r"#if\s+(os|canImport|arch)\(", source_code)),
    }

    cond_stack: list[str] = []
    has_foundation_networking_import = "FoundationNetworking" in source_code

    for line_no, raw_line in enumerate(source_code.splitlines(), start=1):
        code_line = raw_line.split("//", 1)[0]
        m_if = COND_IF_RE.match(code_line)
        if m_if:
            cond_stack.append(m_if.group(1).strip())
            continue
        if COND_ELSE_RE.match(code_line):
            if cond_stack:
                cond_stack[-1] = f"else({cond_stack[-1]})"
            continue
        if COND_ENDIF_RE.match(code_line):
            if cond_stack:
                cond_stack.pop()
            continue

        guarded = len(cond_stack) > 0
        m_imp = IMPORT_RE.match(code_line)
        if m_imp:
            mod_name = m_imp.group(1)
            imports_found.append(
                {
                    "module": mod_name,
                    "file": virtual_filename,
                    "line": line_no,
                    "guarded": guarded,
                    "condition": " && ".join(cond_stack) if guarded else None,
                }
            )
            rule = MODULE_RULES.get(mod_name)
            if rule:
                per_target: dict[str, str] = {}
                for t, st in rule["support"].items():
                    if st == CompatibilityStatus.SUPPORTED.value:
                        continue
                    if target_filter and t != target_filter:
                        continue
                    per_target[t] = (
                        CompatibilityStatus.REQUIRES_ADAPTER.value
                        if guarded and st == CompatibilityStatus.UNSUPPORTED.value
                        else st
                    )
                non_supported = list(per_target.keys())
                if non_supported:
                    worst = CompatibilityStatus.SUPPORTED.value
                    priority = [
                        CompatibilityStatus.UNSUPPORTED.value,
                        CompatibilityStatus.REQUIRES_ADAPTER.value,
                        CompatibilityStatus.PARTIALLY_SUPPORTED.value,
                        CompatibilityStatus.NOT_VERIFIED.value,
                    ]
                    for p in priority:
                        if any(per_target[t] == p for t in non_supported):
                            worst = p
                            break
                    finding_dict = CompatibilityFinding(
                        file=virtual_filename,
                        line=line_no,
                        symbol=f"import {mod_name}",
                        category=rule["category"],
                        status=worst,
                        affected_targets=non_supported,
                        guarded_by_conditional=guarded,
                        message=(
                            f"Guarded import `{mod_name}` ({' && '.join(cond_stack)}) is platform-specific."
                            if guarded
                            else f"Unconditional `import {mod_name}` ({rule['category']}) is not universally supported on: {', '.join(non_supported)}."
                        ),
                        recommendation=rule["recommendation"],
                    ).to_dict()
                    finding_dict["target_statuses"] = per_target
                    findings.append(finding_dict)
            else:
                targets_list = list(ALL_TARGETS if not target_filter else (target_filter,))
                finding_dict = CompatibilityFinding(
                    file=virtual_filename,
                    line=line_no,
                    symbol=f"import {mod_name}",
                    category="External / Local Module",
                    status=CompatibilityStatus.NOT_VERIFIED.value,
                    affected_targets=targets_list,
                    guarded_by_conditional=guarded,
                    message=f"Module `{mod_name}` is not a built-in cataloged framework; verify package portability on target SDK.",
                    recommendation="Ensure this Swift package target has no Apple-only dependencies and builds cleanly with `usr build`.",
                ).to_dict()
                finding_dict["target_statuses"] = {t: CompatibilityStatus.NOT_VERIFIED.value for t in targets_list}
                findings.append(finding_dict)

        for regex, sym_name, status, affected, rec in API_PATTERN_RULES:
            if regex.search(code_line):
                if sym_name == "URLSession networking" and has_foundation_networking_import:
                    effective_affected = [t for t in affected if t == "wasm"]
                    if not effective_affected:
                        continue
                else:
                    effective_affected = affected
                if target_filter:
                    effective_affected = [t for t in effective_affected if t == target_filter]
                if not effective_affected:
                    continue
                eff_status = status if not guarded else CompatibilityStatus.PARTIALLY_SUPPORTED.value
                finding_dict = CompatibilityFinding(
                    file=virtual_filename,
                    line=line_no,
                    symbol=sym_name,
                    category="Platform API Usage",
                    status=eff_status,
                    affected_targets=effective_affected,
                    guarded_by_conditional=guarded,
                    message=f"Detected `{sym_name}` which requires care on: {', '.join(effective_affected)}.",
                    recommendation=rec,
                ).to_dict()
                finding_dict["target_statuses"] = {t: eff_status for t in effective_affected}
                findings.append(finding_dict)

    return {
        "imports": imports_found,
        "findings": findings,
        "features": feature_usage,
    }


def _compute_target_matrix(
    findings: list[dict[str, Any]],
    local_target_names: set[str],
    verified_targets: set[str] | None = None,
) -> dict[str, dict[str, Any]]:
    verified_targets = verified_targets or set()
    matrix: dict[str, dict[str, Any]] = {}
    for target in ALL_TARGETS:
        blockers = []
        adapters = []
        partials = []
        unverified = []
        for f in findings:
            sym = f["symbol"]
            if sym.startswith("import "):
                mod = sym.split(" ", 1)[1].strip()
                if mod in local_target_names:
                    continue
            if target not in f["affected_targets"]:
                continue
            st = f.get("target_statuses", {}).get(target, f["status"])
            if st == CompatibilityStatus.UNSUPPORTED.value:
                blockers.append(f)
            elif st == CompatibilityStatus.REQUIRES_ADAPTER.value:
                adapters.append(f)
            elif st == CompatibilityStatus.PARTIALLY_SUPPORTED.value:
                partials.append(f)
            elif st == CompatibilityStatus.NOT_VERIFIED.value:
                unverified.append(f)

        if blockers:
            classification = CompatibilityStatus.UNSUPPORTED.value
        elif adapters:
            classification = CompatibilityStatus.REQUIRES_ADAPTER.value
        elif partials:
            classification = CompatibilityStatus.PARTIALLY_SUPPORTED.value
        elif unverified:
            classification = CompatibilityStatus.NOT_VERIFIED.value
        elif target in verified_targets:
            classification = CompatibilityStatus.SUPPORTED.value
        else:
            classification = CompatibilityStatus.NOT_VERIFIED.value

        matrix[target] = {
            "target": target,
            "status": classification,
            "blocker_count": len(blockers),
            "adapter_count": len(adapters),
            "partial_count": len(partials),
            "unverified_count": len(unverified),
        }
    return matrix


def analyze_project(
    project_path: Path,
    target_filter: str | None = None,
    verified_targets: set[str] | None = None,
) -> dict[str, Any]:
    """Perform static compatibility analysis across all Swift sources in a project."""
    if not project_path.exists():
        raise FileNotFoundError(f"Project path does not exist: {project_path}")

    swift_files = sorted(
        p
        for p in project_path.rglob("*.swift")
        if ".build" not in p.parts and "Package.swift" != p.name
    )

    # Identify local SwiftPM module names from Package.swift & Sources/ so we don't flag internal imports as unknown
    local_modules: set[str] = set()
    sources_dir = project_path / "Sources"
    if sources_dir.is_dir():
        for child in sources_dir.iterdir():
            if child.is_dir():
                local_modules.add(child.name)

    all_imports: list[dict[str, Any]] = []
    all_findings: list[dict[str, Any]] = []
    merged_features: dict[str, bool] = {}

    for sf in swift_files:
        rel = str(sf.relative_to(project_path))
        content = sf.read_text(encoding="utf-8", errors="ignore")
        res = analyze_swift_source_text(content, virtual_filename=rel, target_filter=target_filter)
        all_imports.extend(res["imports"])
        for f in res["findings"]:
            if f["symbol"].startswith("import "):
                mod = f["symbol"].split(" ", 1)[1].strip()
                if mod in local_modules:
                    continue
            all_findings.append(f)
        for k, v in res["features"].items():
            merged_features[k] = merged_features.get(k, False) or v

    target_matrix = _compute_target_matrix(all_findings, local_modules, verified_targets=verified_targets)
    unique_modules = sorted({imp["module"] for imp in all_imports})

    # Deduplicated recommendations
    recommendations: list[dict[str, str]] = []
    seen_recs: set[str] = set()
    for f in all_findings:
        rec = f["recommendation"]
        if rec not in seen_recs:
            seen_recs.add(rec)
            recommendations.append(
                {
                    "symbol": f["symbol"],
                    "status": f["status"],
                    "recommendation": rec,
                }
            )

    return {
        "project_name": project_path.name,
        "project_path": str(project_path),
        "validation_level": ValidationLevel.STATIC_CHECKED.value,
        "files_scanned": len(swift_files),
        "scanned_files": [str(sf.relative_to(project_path)) for sf in swift_files],
        "local_modules": sorted(local_modules),
        "imported_modules": unique_modules,
        "features_detected": merged_features,
        "findings": all_findings,
        "recommendations": recommendations,
        "target_compatibility": target_matrix,
        "summary": {
            "total_findings": len(all_findings),
            "unsupported_count": sum(1 for f in all_findings if f["status"] == CompatibilityStatus.UNSUPPORTED.value),
            "adapter_required_count": sum(1 for f in all_findings if f["status"] == CompatibilityStatus.REQUIRES_ADAPTER.value),
            "partial_count": sum(1 for f in all_findings if f["status"] == CompatibilityStatus.PARTIALLY_SUPPORTED.value),
            "not_verified_count": sum(1 for f in all_findings if f["status"] == CompatibilityStatus.NOT_VERIFIED.value),
        },
    }
