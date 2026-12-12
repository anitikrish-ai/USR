"""Project Manager: project initialization, workspace discovery, real builds, tests, packaging, and clean."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from usr_core.compiler_manager import (
    get_active_toolchain,
    parse_compiler_diagnostics,
    verify_binary_artifact,
)
from usr_core.config import (
    WORKSPACE_ROOT,
    append_build_history,
    load_build_history,
    load_config,
)
from usr_core.models import BuildResult, ValidationLevel
from usr_core.optimization_engine import OPTIMIZATION_PROFILES
from usr_core.package_manager import inspect_package_manifest
from usr_core.platform_bridge import create_build_plan
from usr_core.runtime_manager import inspect_binary_runtime
from usr_core.security import (
    SecurityValidationError,
    compute_sha256,
    confine_path,
    run_command_safe,
    validate_project_name,
)

PROJECTS_DIR = WORKSPACE_ROOT / "projects"
SAMPLES_DIR = WORKSPACE_ROOT / "samples"
ADAPTERS_DIR = WORKSPACE_ROOT / "adapters"


def get_allowed_project_roots() -> list[Path]:
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    return [PROJECTS_DIR, SAMPLES_DIR, ADAPTERS_DIR, WORKSPACE_ROOT]


def resolve_project_path(project_ref: str | None) -> Path:
    """Resolve a project name or relative/absolute path strictly inside workspace roots."""
    if not project_ref:
        # Default to USRCoreShowcase sample if present
        default_sample = SAMPLES_DIR / "USRCoreShowcase"
        if default_sample.exists():
            return default_sample
        raise FileNotFoundError("No project path supplied and default sample not found.")

    direct = Path(project_ref)
    if direct.exists() and direct.is_dir():
        return confine_path(direct, get_allowed_project_roots())

    for base in (PROJECTS_DIR, SAMPLES_DIR, ADAPTERS_DIR, WORKSPACE_ROOT):
        cand = base / project_ref
        if cand.exists() and cand.is_dir():
            return confine_path(cand, get_allowed_project_roots())

    raise FileNotFoundError(f"Swift project not found: {project_ref}")


def init_project(
    name: str,
    parent_dir: Path | None = None,
    template: str = "executable",
    force: bool = False,
) -> dict[str, Any]:
    """Create a genuine Swift 6 cross-platform project with Package.swift, sources, tests, and usr.json."""
    clean_name = validate_project_name(name)
    base_dir = parent_dir if parent_dir else PROJECTS_DIR
    base_dir.mkdir(parents=True, exist_ok=True)
    project_dir = base_dir / clean_name

    if project_dir.exists() and not force:
        raise FileExistsError(
            f"Project directory '{project_dir}' already exists. Pass --force to overwrite."
        )
    if project_dir.exists() and force:
        shutil.rmtree(project_dir)

    src_dir = project_dir / "Sources" / clean_name
    test_dir = project_dir / "Tests" / f"{clean_name}Tests"
    src_dir.mkdir(parents=True, exist_ok=True)
    test_dir.mkdir(parents=True, exist_ok=True)

    is_lib = template == "library"

    if is_lib:
        package_swift = f'''// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "{clean_name}",
    products: [
        .library(name: "{clean_name}", targets: ["{clean_name}"])
    ],
    targets: [
        .target(name: "{clean_name}"),
        .testTarget(name: "{clean_name}Tests", dependencies: ["{clean_name}"])
    ]
)
'''
        main_swift = f'''import Foundation

public struct {clean_name}RuntimeInfo: Sendable, Codable {{
    public let name: String
    public let operatingSystem: String
    public let version: String

    public init(name: String = "{clean_name}", version: String = "1.0.0") {{
        self.name = name
        self.operatingSystem = ProcessInfo.processInfo.operatingSystemVersionString
        self.version = version
    }}
}}

public func portableGreeting(for subject: String) -> String {{
    return "Hello from {clean_name}, \\(subject)!"
}}
'''
    else:
        package_swift = f'''// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "{clean_name}",
    products: [
        .executable(name: "{clean_name}", targets: ["{clean_name}"])
    ],
    targets: [
        .executableTarget(name: "{clean_name}"),
        .testTarget(name: "{clean_name}Tests", dependencies: ["{clean_name}"])
    ]
)
'''
        main_swift = f'''import Foundation

#if canImport(Darwin)
let usrHostPlatform = "Apple (Darwin)"
#elseif canImport(Glibc)
let usrHostPlatform = "Linux (glibc)"
#elseif canImport(Musl)
let usrHostPlatform = "Linux (musl static)"
#elseif canImport(Android)
let usrHostPlatform = "Android (NDK)"
#elseif canImport(WinSDK)
let usrHostPlatform = "Windows (MSVC)"
#elseif canImport(WASILibc)
let usrHostPlatform = "WebAssembly (WASI)"
#else
let usrHostPlatform = "Unknown"
#endif

struct PortableReport: Codable, Sendable {{
    let project: String
    let platform: String
    let sumCheck: Int
}}

func computeChecksum(_ values: [Int]) -> Int {{
    return values.reduce(0, +)
}}

let report = PortableReport(
    project: "{clean_name}",
    platform: usrHostPlatform,
    sumCheck: computeChecksum([10, 20, 30, 40])
)

let encoder = JSONEncoder()
encoder.outputFormatting = [.sortedKeys]
if let data = try? encoder.encode(report), let json = String(data: data, encoding: .utf8) {{
    print(json)
}} else {{
    print("{clean_name}: \\(usrHostPlatform) checksum=\\(report.sumCheck)")
}}
'''

    test_swift = f'''import XCTest
{"@testable import " + clean_name if is_lib else ""}

final class {clean_name}Tests: XCTestCase {{
    func testPortableArithmetic() {{
        let values = [10, 20, 30, 40]
        XCTAssertEqual(values.reduce(0, +), 100)
    }}
}}
'''

    usr_json = {
        "name": clean_name,
        "template": template,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "default_profile": "balanced",
        "targets": ["linux", "linux-static", "android", "windows", "macos", "wasm"],
        "expected_output_contains": f'"{clean_name}"' if not is_lib else "",
    }

    (project_dir / "Package.swift").write_text(package_swift, encoding="utf-8")
    (src_dir / ("Library.swift" if is_lib else "main.swift")).write_text(main_swift, encoding="utf-8")
    (test_dir / f"{clean_name}Tests.swift").write_text(test_swift, encoding="utf-8")
    (project_dir / "usr.json").write_text(json.dumps(usr_json, indent=2) + "\n", encoding="utf-8")
    (project_dir / ".gitignore").write_text(".build/\n.swiftpm/\nPackage.resolved\n", encoding="utf-8")

    return {
        "ok": True,
        "name": clean_name,
        "path": str(project_dir),
        "template": template,
        "files_created": [
            "Package.swift",
            f"Sources/{clean_name}/{'Library.swift' if is_lib else 'main.swift'}",
            f"Tests/{clean_name}Tests/{clean_name}Tests.swift",
            "usr.json",
            ".gitignore",
        ],
    }


def list_projects() -> list[dict[str, Any]]:
    """Discover all Swift projects in samples/, projects/, and adapters/."""
    discovered: list[dict[str, Any]] = []
    for category, root in (("sample", SAMPLES_DIR), ("project", PROJECTS_DIR), ("adapter", ADAPTERS_DIR)):
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir()):
            if not entry.is_dir() or not (entry / "Package.swift").exists():
                continue
            usr_meta: dict[str, Any] = {}
            usr_json = entry / "usr.json"
            if usr_json.exists():
                try:
                    usr_meta = json.loads(usr_json.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    pass
            manifest = inspect_package_manifest(entry, use_swiftpm=False)
            swift_file_count = sum(
                1 for p in entry.rglob("*.swift") if ".build" not in p.parts and p.name != "Package.swift"
            )
            discovered.append(
                {
                    "name": manifest.get("name", entry.name),
                    "directory_name": entry.name,
                    "category": category,
                    "path": str(entry),
                    "relative_path": str(entry.relative_to(WORKSPACE_ROOT)),
                    "swift_tools_version": manifest.get("swift_tools_version", "unknown"),
                    "swift_file_count": swift_file_count,
                    "products": manifest.get("products", []),
                    "dependencies": manifest.get("dependencies", []),
                    "configured_targets": usr_meta.get("targets", ["linux", "android", "windows", "macos", "wasm"]),
                    "default_profile": usr_meta.get("default_profile", "balanced"),
                    "description": usr_meta.get("description", ""),
                }
            )
    return discovered


def import_swift_project_from_files(
    project_name: str,
    files: dict[str, str],
    force: bool = False,
) -> dict[str, Any]:
    """Safely import user-supplied Swift source files into projects/<name> without executing code."""
    clean_name = validate_project_name(project_name)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    dest = PROJECTS_DIR / clean_name

    if dest.exists() and not force:
        raise FileExistsError(f"Project '{clean_name}' already exists. Enable overwrite confirmation to replace.")
    if dest.exists() and force:
        shutil.rmtree(dest)

    dest.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    has_manifest = any(Path(k).name == "Package.swift" for k in files)
    for rel_path, content in files.items():
        if not isinstance(content, str):
            continue
        clean_rel = Path(rel_path)
        if clean_rel.is_absolute() or ".." in clean_rel.parts:
            raise SecurityValidationError(f"Rejected unsafe file path during import: {rel_path}")
        target_file = confine_path(dest / clean_rel, [dest])
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text(content, encoding="utf-8")
        written.append(str(target_file.relative_to(dest)))

    if not has_manifest:
        # Generate a minimal Package.swift wrapper so the imported files can be analyzed & built
        pkg = f'''// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "{clean_name}",
    targets: [
        .executableTarget(name: "{clean_name}", path: "Sources/{clean_name}")
    ]
)
'''
        (dest / "Package.swift").write_text(pkg, encoding="utf-8")
        written.append("Package.swift")

    usr_json = {
        "name": clean_name,
        "imported_at": datetime.now(timezone.utc).isoformat(),
        "default_profile": "balanced",
        "targets": ["linux", "linux-static", "android", "windows", "macos", "wasm"],
    }
    (dest / "usr.json").write_text(json.dumps(usr_json, indent=2) + "\n", encoding="utf-8")
    written.append("usr.json")

    return {"ok": True, "name": clean_name, "path": str(dest), "files_written": written}


def update_project_config(project_path: Path, targets: list[str] | None = None, default_profile: str | None = None) -> dict[str, Any]:
    usr_json_path = project_path / "usr.json"
    data: dict[str, Any] = {}
    if usr_json_path.exists():
        try:
            data = json.loads(usr_json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    if targets is not None:
        data["targets"] = targets
    if default_profile is not None and default_profile in OPTIMIZATION_PROFILES:
        data["default_profile"] = default_profile
    data.setdefault("name", project_path.name)
    usr_json_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "project_path": str(project_path), "config": data}


def _find_built_executable(expected_dir: Path, project_name: str, manifest: dict[str, Any]) -> Path | None:
    candidates: list[str] = []
    for prod in manifest.get("products", []):
        if prod.get("type") == "executable" and prod.get("name"):
            candidates.append(prod["name"])
    for tgt in manifest.get("targets", []):
        if tgt.get("type") == "executable" and tgt.get("name"):
            candidates.append(tgt["name"])
    candidates.append(project_name)

    for cand in candidates:
        p = expected_dir / cand
        if p.is_file() and os.access(p, os.X_OK):
            return p
        p_wasm = expected_dir / f"{cand}.wasm"
        if p_wasm.is_file():
            return p_wasm
        p_exe = expected_dir / f"{cand}.exe"
        if p_exe.is_file():
            return p_exe
    return None


def build_project(
    project_path: Path,
    target: str = "linux",
    arch: str | None = None,
    profile: str = "balanced",
    run_after_build: bool = False,
    plan_only: bool = False,
    android_api_level: int = 28,
) -> dict[str, Any]:
    """Execute a genuine Swift compilation for a project and return honest validation status."""
    manifest = inspect_package_manifest(project_path)
    project_name = manifest.get("name", project_path.name)
    plan = create_build_plan(
        project_name=project_name,
        project_path=project_path,
        target=target,
        arch=arch,
        profile=profile,
        android_api_level=android_api_level,
    )

    build_id = f"bld-{uuid.uuid4().hex[:8]}"
    ts = datetime.now(timezone.utc).isoformat()

    if plan_only or not plan.can_compile_on_host:
        notes = list(plan.notes)
        if plan_only:
            notes.append("Plan-only mode requested; compiler was not invoked.")
        else:
            notes.append("Compilation skipped because required target SDK/toolchain is unavailable on this host.")
        result = BuildResult(
            build_id=build_id,
            timestamp=ts,
            project_name=project_name,
            project_path=str(project_path),
            target=plan.target,
            architecture=plan.architecture,
            target_triple=plan.target_triple,
            profile=plan.profile,
            validation_level=ValidationLevel.BUILD_PLANNED.value,
            success=plan_only,
            exit_code=0 if plan_only else 2,
            duration_ms=0.0,
            command=plan.command,
            stdout="",
            stderr="" if plan_only else "\n".join(plan.missing_prerequisites),
            diagnostics=[],
            missing_prerequisites=plan.missing_prerequisites,
            notes=notes,
        ).to_dict()
        append_build_history(result)
        return result

    cfg = load_config()
    cmd = list(plan.command)
    jobs = int(cfg.get("parallel_jobs", 2))
    cmd.extend(["-j", str(jobs)])

    res = run_command_safe(cmd, cwd=project_path, timeout=300.0)
    diagnostics = parse_compiler_diagnostics(str(res["stdout"]), str(res["stderr"]))
    validation_level = ValidationLevel.BUILD_PLANNED.value
    artifact_path: Path | None = None
    artifact_size: int | None = None
    runtime_deps: list[str] = []
    exec_output: str | None = None
    exec_exit: int | None = None
    exec_dur: float | None = None
    notes = list(plan.notes)

    if res["ok"]:
        expected_dir = Path(plan.expected_artifact_dir)
        artifact_path = _find_built_executable(expected_dir, project_name, manifest)
        if artifact_path:
            # Optional binary strip for size profile on ELF binaries
            if profile == "size" and cfg.get("auto_strip_size_profile", True):
                toolchain = get_active_toolchain()
                strip_bin = (toolchain.strip_path if toolchain else None) or shutil.which("strip")
                if strip_bin and target in ("linux", "linux-static"):
                    strip_res = run_command_safe([strip_bin, "--strip-unneeded", str(artifact_path)], timeout=30.0)
                    if strip_res["ok"]:
                        notes.append(f"Stripped debug/unneeded symbols using {Path(strip_bin).name}.")
            verify = verify_binary_artifact(artifact_path)
            if verify["valid"]:
                validation_level = ValidationLevel.COMPILED.value
                artifact_size = verify["size_bytes"]
                rt_info = inspect_binary_runtime(artifact_path)
                runtime_deps = rt_info["all_needed"]
            else:
                notes.append(f"Artifact validation warning: {verify.get('reason')}")
        else:
            # Library target succeeded compilation
            validation_level = ValidationLevel.COMPILED.value
            notes.append("Library target compiled cleanly (no executable product to run).")

        # Execute native binary when requested and supported on host
        if run_after_build and artifact_path and plan.executable_on_host:
            exec_res = run_command_safe([str(artifact_path)], cwd=project_path, timeout=30.0)
            exec_output = str(exec_res["stdout"])
            exec_exit = int(exec_res["exit_code"])
            exec_dur = float(exec_res["duration_ms"])
            if exec_res["ok"]:
                validation_level = ValidationLevel.EXECUTED.value
                # Check expected output assertion in usr.json if defined
                usr_json = project_path / "usr.json"
                expected_marker = ""
                if usr_json.exists():
                    try:
                        expected_marker = json.loads(usr_json.read_text(encoding="utf-8")).get(
                            "expected_output_contains", ""
                        )
                    except (OSError, json.JSONDecodeError):
                        pass
                if expected_marker:
                    if expected_marker in exec_output:
                        validation_level = ValidationLevel.VERIFIED.value
                        notes.append(f"Verified expected runtime output marker: {expected_marker!r}")
                    else:
                        notes.append(f"Executed, but output did not contain expected marker: {expected_marker!r}")
                elif exec_output.strip():
                    validation_level = ValidationLevel.VERIFIED.value
                    notes.append("Binary executed cleanly with non-empty stdout and exit code 0.")

    result = BuildResult(
        build_id=build_id,
        timestamp=ts,
        project_name=project_name,
        project_path=str(project_path),
        target=plan.target,
        architecture=plan.architecture,
        target_triple=plan.target_triple,
        profile=plan.profile,
        validation_level=validation_level,
        success=bool(res["ok"]),
        exit_code=int(res["exit_code"]),
        duration_ms=float(res["duration_ms"]),
        command=cmd,
        stdout=str(res["stdout"]),
        stderr=str(res["stderr"]),
        diagnostics=diagnostics,
        artifact_path=str(artifact_path) if artifact_path else None,
        artifact_size_bytes=artifact_size,
        runtime_dependencies=runtime_deps,
        execution_output=exec_output,
        execution_exit_code=exec_exit,
        execution_duration_ms=exec_dur,
        missing_prerequisites=plan.missing_prerequisites,
        notes=notes,
    ).to_dict()
    append_build_history(result)
    return result


def run_swift_tests(project_path: Path) -> dict[str, Any]:
    """Run real `swift test` on a Swift package and report exact results."""
    toolchain = get_active_toolchain()
    if not toolchain:
        return {
            "ok": False,
            "validation_level": ValidationLevel.STATIC_CHECKED.value,
            "error": "Swift toolchain is not installed; cannot execute `swift test`.",
        }
    scratch = project_path / ".build" / "usr" / "tests"
    cmd = [toolchain.path, "test", "--scratch-path", str(scratch)]
    res = run_command_safe(cmd, cwd=project_path, timeout=240.0)
    diagnostics = parse_compiler_diagnostics(str(res["stdout"]), str(res["stderr"]))
    return {
        "ok": bool(res["ok"]),
        "project_path": str(project_path),
        "command": cmd,
        "exit_code": int(res["exit_code"]),
        "duration_ms": float(res["duration_ms"]),
        "stdout": str(res["stdout"]),
        "stderr": str(res["stderr"]),
        "diagnostics": diagnostics,
        "validation_level": ValidationLevel.VERIFIED.value if res["ok"] else ValidationLevel.BUILD_PLANNED.value,
    }


def package_project_artifact(
    project_path: Path,
    target: str = "linux",
    profile: str = "release",
) -> dict[str, Any]:
    """Build (if needed) and package a real compiled artifact + runtime manifest + SHA-256 into a ZIP bundle."""
    build = build_project(project_path, target=target, profile=profile, run_after_build=(target == "linux"))
    if not build["success"] or not build["artifact_path"]:
        return {
            "ok": False,
            "error": "Packaging requires a compiled native binary. Build did not produce a verified artifact.",
            "build": build,
        }

    artifact = Path(build["artifact_path"])
    dist_dir = project_path / ".build" / "usr-dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"{build['project_name']}-{build['target']}-{build['architecture']}-{build['profile']}.zip"
    archive_path = dist_dir / archive_name

    artifact_sha = compute_sha256(artifact)
    manifest_data = {
        "project": build["project_name"],
        "target": build["target"],
        "architecture": build["architecture"],
        "target_triple": build["target_triple"],
        "profile": build["profile"],
        "validation_level": build["validation_level"],
        "artifact_filename": artifact.name,
        "artifact_size_bytes": build["artifact_size_bytes"],
        "artifact_sha256": artifact_sha,
        "runtime_dependencies": build["runtime_dependencies"],
        "packaged_at": datetime.now(timezone.utc).isoformat(),
    }

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(artifact, arcname=f"bin/{artifact.name}")
        zf.writestr("usr-artifact-manifest.json", json.dumps(manifest_data, indent=2) + "\n")

    archive_sha = compute_sha256(archive_path)
    return {
        "ok": True,
        "archive_path": str(archive_path),
        "archive_size_bytes": archive_path.stat().st_size,
        "archive_sha256": archive_sha,
        "manifest": manifest_data,
    }


def clean_project(project_path: Path | None = None, clean_all: bool = False) -> dict[str, Any]:
    """Safely remove isolated USR build scratch caches while preserving all user source files."""
    removed: list[str] = []
    if clean_all:
        for proj in list_projects():
            p = Path(proj["path"]) / ".build" / "usr"
            if p.exists():
                shutil.rmtree(p, ignore_errors=True)
                removed.append(str(p))
            d = Path(proj["path"]) / ".build" / "usr-dist"
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
                removed.append(str(d))
    elif project_path:
        for sub in (".build/usr", ".build/usr-dist"):
            target_dir = project_path / sub
            if target_dir.exists():
                shutil.rmtree(target_dir, ignore_errors=True)
                removed.append(str(target_dir))
    return {"ok": True, "removed_paths": removed, "count": len(removed)}
