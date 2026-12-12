"""USR Command-Line Interface (`usr`).

Standalone, zero-dependency Python 3 stdlib CLI for Universal Swift Runtime.
Every subcommand supports `--json` for structured machine consumption as well
as clean terminal formatting for interactive developers.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from usr_core import __version__
from usr_core.benchmark_engine import benchmark_project
from usr_core.compatibility_engine import analyze_project, analyze_swift_source_text
from usr_core.compiler_manager import (
    detect_host_environment,
    discover_swift_toolchains,
    get_active_toolchain,
)
from usr_core.config import (
    WORKSPACE_ROOT,
    load_benchmark_history,
    load_build_history,
    load_config,
    save_config,
)
from usr_core.optimization_engine import list_profiles
from usr_core.package_manager import inspect_package_manifest, resolve_dependencies
from usr_core.platform_bridge import get_targets_overview
from usr_core.project_manager import (
    build_project,
    clean_project,
    init_project,
    list_projects,
    package_project_artifact,
    resolve_project_path,
    run_swift_tests,
)
from usr_core.sdk_manager import install_sdk, list_installed_swift_sdks
from usr_core.security import SecurityValidationError


def _emit(payload: Any, as_json: bool, formatter: Any = None) -> None:
    if as_json:
        print(json.dumps(payload, indent=2))
    elif formatter:
        formatter(payload)
    else:
        print(json.dumps(payload, indent=2))


def _format_doctor(data: dict[str, Any]) -> None:
    host = data["host"]
    print(f"USR Doctor — Universal Swift Runtime v{data['usr_version']}")
    print(f"Host: {host['os_pretty']} ({host['architecture']}, {host['cpu_count']} CPUs, {host['disk_free_gb']} GiB free)")
    print("")
    print("Checks:")
    for chk in data["checks"]:
        status = chk["status"].upper().ljust(6)
        print(f"  [{status}] {chk['name']}: {chk['detail']}")
    print("")
    print(f"Overall: {data['summary']}")


def _format_targets(rows: list[dict[str, Any]]) -> None:
    print(f"{'TARGET':<14} {'ARCHS':<20} {'HOST READY':<18} {'COMPILE':<9} {'EXEC':<6} NOTES")
    print("-" * 98)
    for r in rows:
        archs = ",".join(r["architectures"])
        note = r["missing_prerequisites"][0] if r["missing_prerequisites"] else "Ready on host"
        print(
            f"{r['id']:<14} {archs:<20} {r['host_readiness']:<18} "
            f"{('yes' if r['can_compile_on_host'] else 'no'):<9} "
            f"{('yes' if r['can_execute_on_host'] else 'no'):<6} {note}"
        )


def _format_analyze(data: dict[str, Any]) -> None:
    print(f"Compatibility Report: {data['project_name']} ({data['files_scanned']} Swift files scanned)")
    print(f"Validation Level: {data['validation_level']}")
    print(f"Imported Modules: {', '.join(data['imported_modules']) or '(none)'}")
    print("")
    print("Target Compatibility Matrix:")
    for tgt, row in data["target_compatibility"].items():
        print(
            f"  {tgt:<14} {row['status']:<20} "
            f"(blockers={row['blocker_count']}, adapters={row['adapter_count']}, partial={row['partial_count']})"
        )
    if data["findings"]:
        print("")
        print(f"Findings ({len(data['findings'])}):")
        for f in data["findings"]:
            print(f"  [{f['status']}] {f['file']}:{f['line']} {f['symbol']} -> {f['message']}")
            print(f"      Recommendation: {f['recommendation']}")
    else:
        print("\nNo compatibility blockers detected in scanned Swift sources.")


def _format_build(data: dict[str, Any]) -> None:
    print(f"Build {data['build_id']} — {data['project_name']}")
    print(f"Target: {data['target']} ({data['target_triple']}) | Profile: {data['profile']}")
    print(f"Status: {'SUCCESS' if data['success'] else 'UNAVAILABLE / FAILED'} | Validation: {data['validation_level']} | Duration: {data['duration_ms']} ms")
    print(f"Command: {' '.join(data['command'])}")
    if data.get("artifact_path"):
        print(f"Artifact: {data['artifact_path']} ({data['artifact_size_bytes']} bytes)")
    if data.get("execution_output") is not None:
        print(f"Execution (exit {data['execution_exit_code']}, {data['execution_duration_ms']} ms):")
        print(data["execution_output"].rstrip())
    if data.get("missing_prerequisites"):
        print("Missing Prerequisites:")
        for m in data["missing_prerequisites"]:
            print(f"  - {m}")
    if data.get("diagnostics"):
        print(f"Diagnostics ({len(data['diagnostics'])}):")
        for d in data["diagnostics"]:
            loc = f"{d['file']}:{d['line']}:{d['column']}: " if d.get("file") else ""
            print(f"  [{d['severity']}] {loc}{d['message']}")
    if not data["success"] and not data.get("missing_prerequisites"):
        if data.get("stderr"):
            print("Stderr:")
            print(data["stderr"].rstrip())
        if data.get("stdout"):
            print("Compiler Output:")
            print(data["stdout"].rstrip())


def run_doctor() -> dict[str, Any]:
    host = detect_host_environment()
    toolchains = discover_swift_toolchains()
    sdks = list_installed_swift_sdks()
    checks: list[dict[str, str]] = []

    if toolchains:
        active = toolchains[0]
        checks.append({"name": "Swift Compiler", "status": "ok", "detail": f"Swift {active.version} ({active.path})"})
        checks.append(
            {
                "name": "Bundled Clang / LLVM Linker",
                "status": "ok" if active.clang_path else "warn",
                "detail": f"clang={active.clang_path or 'missing'}, ld.lld={active.lld_path or 'missing'}",
            }
        )
    else:
        checks.append(
            {
                "name": "Swift Compiler",
                "status": "error",
                "detail": "No Swift toolchain detected. Run scripts/install-swift-linux.sh or install from swift.org.",
            }
        )

    for tool_name, label, required in (
        ("git", "Git", True),
        ("gcc", "System C Compiler / Linker", False),
        ("strip", "ELF Symbol Stripper", False),
        ("cmake", "CMake", False),
        ("ninja", "Ninja", False),
    ):
        info = host["tools"].get(tool_name, {})
        checks.append(
            {
                "name": label,
                "status": "ok" if info.get("installed") else ("error" if required else "warn"),
                "detail": info["path"] if info.get("installed") else "Not installed (optional unless building native C/C++ deps)",
            }
        )

    checks.append(
        {
            "name": "Swift SDK Bundles",
            "status": "ok" if sdks["installed_swift_sdks"] else "warn",
            "detail": ", ".join(sdks["installed_swift_sdks"]) if sdks["installed_swift_sdks"] else "None installed (host native target still available)",
        }
    )
    checks.append(
        {
            "name": "Android NDK",
            "status": "ok" if sdks["android_ndk"]["installed"] else "warn",
            "detail": f"{sdks['android_ndk']['version']} ({sdks['android_ndk']['path']})"
            if sdks["android_ndk"]["installed"]
            else "Not detected (required only for Android targets)",
        }
    )

    errors = sum(1 for c in checks if c["status"] == "error")
    warns = sum(1 for c in checks if c["status"] == "warn")
    summary = (
        f"Ready for native host builds ({warns} optional warnings)."
        if errors == 0
        else f"{errors} critical requirement(s) missing; native compilation unavailable until resolved."
    )

    return {
        "usr_version": __version__,
        "workspace_root": str(WORKSPACE_ROOT),
        "host": host,
        "toolchains": [t.to_dict() for t in toolchains],
        "sdks": sdks,
        "checks": checks,
        "errors": errors,
        "warnings": warns,
        "summary": summary,
    }


def run_info() -> dict[str, Any]:
    return {
        "usr_version": __version__,
        "workspace_root": str(WORKSPACE_ROOT),
        "host": detect_host_environment(),
        "toolchains": [t.to_dict() for t in discover_swift_toolchains()],
        "sdks": list_installed_swift_sdks(),
        "targets": get_targets_overview(),
        "optimization_profiles": list_profiles(),
        "projects": list_projects(),
        "recent_builds": load_build_history()[:15],
        "recent_benchmarks": load_benchmark_history()[:10],
        "config": load_config(),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="usr",
        description="USR — Universal Swift Runtime cross-platform toolchain & compatibility CLI",
    )
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    parser.add_argument("--version", action="version", version=f"usr {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # usr init
    p_init = sub.add_parser("init", help="Initialize a new cross-platform Swift 6 project")
    p_init.add_argument("name", help="Project name (e.g. MyProject)")
    p_init.add_argument("--dir", default="", help="Optional parent directory")
    p_init.add_argument("--template", choices=["executable", "library"], default="executable")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing directory if present")

    # usr doctor / info / targets
    sub.add_parser("doctor", help="Audit host compiler, LLVM, SDKs, and system tools")
    sub.add_parser("info", help="Display complete USR environment and workspace summary")
    sub.add_parser("targets", help="List all supported & planned compilation targets")

    # usr sdk list | install
    p_sdk = sub.add_parser("sdk", help="Inspect and install Swift SDK bundles")
    sdk_sub = p_sdk.add_subparsers(dest="sdk_command", required=True)
    sdk_sub.add_parser("list", help="List detected SDKs and official SDK catalog")
    p_sdk_inst = sdk_sub.add_parser("install", help="Install a verified Swift SDK artifact bundle")
    p_sdk_inst.add_argument("sdk_id", help="Catalog SDK ID or official HTTPS URL")
    p_sdk_inst.add_argument("--checksum", default="", help="Expected SHA-256 checksum")

    # usr compatibility / analyze
    for cmd_name, help_text in (
        ("compatibility", "Generate target compatibility matrix for a Swift project"),
        ("analyze", "Deeply analyze Swift sources for non-portable imports and APIs"),
    ):
        p_an = sub.add_parser(cmd_name, help=help_text)
        p_an.add_argument("project", nargs="?", default="", help="Project name or path")
        p_an.add_argument("--target", default="", help="Filter findings for a specific target")

    # usr build
    p_bld = sub.add_parser("build", help="Compile a Swift project for a target and optimization profile")
    p_bld.add_argument("project", nargs="?", default="", help="Project name or path")
    p_bld.add_argument(
        "--target",
        required=True,
        choices=["linux", "linux-static", "android", "windows", "macos", "ios", "ipados", "wasm"],
    )
    p_bld.add_argument("--arch", default="", help="Target CPU architecture")
    p_bld.add_argument("--profile", choices=["dev", "balanced", "release", "size", "perf"], default="balanced")
    p_bld.add_argument("--run", action="store_true", help="Execute compiled binary when host supports target")
    p_bld.add_argument("--plan-only", action="store_true", help="Generate build plan without invoking compiler")
    p_bld.add_argument("--android-api", type=int, default=28, help="Android API level (default 28)")

    # usr test
    p_tst = sub.add_parser("test", help="Run real `swift test` suite for a Swift project")
    p_tst.add_argument("project", nargs="?", default="", help="Project name or path")

    # usr benchmark
    p_bm = sub.add_parser("benchmark", help="Measure real build duration, binary size, startup latency, and RSS memory")
    p_bm.add_argument("project", nargs="?", default="", help="Project name or path")
    p_bm.add_argument("--profiles", default="dev,release,size,perf", help="Comma-separated profiles")
    p_bm.add_argument("--runs", type=int, default=5, help="Native executions per profile")
    p_bm.add_argument("--target", default="linux", help="Target platform (default linux)")

    # usr package
    p_pkg = sub.add_parser("package", help="Package compiled binary artifact with SHA-256 manifest")
    p_pkg.add_argument("project", nargs="?", default="", help="Project name or path")
    p_pkg.add_argument("--target", default="linux")
    p_pkg.add_argument("--profile", choices=["dev", "balanced", "release", "size", "perf"], default="release")

    # usr clean
    p_cln = sub.add_parser("clean", help="Clean isolated USR build caches while preserving sources")
    p_cln.add_argument("project", nargs="?", default="", help="Project name or path")
    p_cln.add_argument("--all", action="store_true", help="Clean all workspace projects")

    # usr projects / deps / config
    p_proj = sub.add_parser("projects", help="List workspace Swift projects and manifests")
    p_proj.add_argument("action", choices=["list", "resolve"], default="list", nargs="?")
    p_proj.add_argument("project", nargs="?", default="")

    p_cfg = sub.add_parser("config", help="View or update persistent USR settings")
    p_cfg.add_argument("action", choices=["show", "set"], default="show", nargs="?")
    p_cfg.add_argument("--profile", default="")
    p_cfg.add_argument("--verbosity", default="")
    p_cfg.add_argument("--jobs", type=int, default=0)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    as_json = bool(args.json)

    try:
        if args.command == "init":
            parent = Path(args.dir) if args.dir else None
            res = init_project(args.name, parent_dir=parent, template=args.template, force=args.force)
            _emit(res, as_json, lambda d: print(f"Initialized Swift 6 project '{d['name']}' at {d['path']}"))
            return 0

        if args.command == "doctor":
            data = run_doctor()
            _emit(data, as_json, _format_doctor)
            return 0 if data["errors"] == 0 else 1

        if args.command == "info":
            data = run_info()
            _emit(
                data,
                as_json,
                lambda d: print(
                    f"USR v{d['usr_version']} | Host: {d['host']['os_pretty']} ({d['host']['architecture']})\n"
                    f"Swift Toolchains: {len(d['toolchains'])} | Projects: {len(d['projects'])} | Recent Builds: {len(d['recent_builds'])}"
                ),
            )
            return 0

        if args.command == "targets":
            rows = get_targets_overview()
            _emit(rows, as_json, _format_targets)
            return 0

        if args.command == "sdk":
            if args.sdk_command == "list":
                data = list_installed_swift_sdks()
                _emit(
                    data,
                    as_json,
                    lambda d: print(
                        f"Swift Toolchain: {d['swift_version'] or 'not installed'}\n"
                        f"Installed Swift SDKs: {', '.join(d['installed_swift_sdks']) or '(none)'}\n"
                        f"Android NDK: {d['android_ndk']['version'] if d['android_ndk']['installed'] else 'not detected'}\n"
                        f"Catalog entries: {len(d['catalog'])}"
                    ),
                )
                return 0
            if args.sdk_command == "install":
                res = install_sdk(args.sdk_id, checksum=args.checksum or None)
                _emit(
                    res,
                    as_json,
                    lambda d: print(f"SDK install {'succeeded' if d['ok'] else 'failed'}: {d.get('error') or d.get('stdout', '')}"),
                )
                return 0 if res["ok"] else 1

        if args.command in ("compatibility", "analyze"):
            proj_path = resolve_project_path(args.project or None)
            # Determine targets verified in recent successful builds for this project
            verified_targets = {
                b["target"]
                for b in load_build_history()
                if b.get("project_path") == str(proj_path) and b.get("validation_level") == "VERIFIED"
            }
            report = analyze_project(proj_path, target_filter=args.target or None, verified_targets=verified_targets)
            report["manifest"] = inspect_package_manifest(proj_path)
            _emit(report, as_json, _format_analyze)
            return 0

        if args.command == "build":
            proj_path = resolve_project_path(args.project or None)
            res = build_project(
                proj_path,
                target=args.target,
                arch=args.arch or None,
                profile=args.profile,
                run_after_build=args.run,
                plan_only=args.plan_only,
                android_api_level=args.android_api,
            )
            _emit(res, as_json, _format_build)
            return 0 if res["success"] else (res["exit_code"] or 1)

        if args.command == "test":
            proj_path = resolve_project_path(args.project or None)
            res = run_swift_tests(proj_path)
            _emit(
                res,
                as_json,
                lambda d: print(
                    f"Test {'PASSED' if d['ok'] else 'FAILED'} ({d['validation_level']}) in {d.get('duration_ms', 0)} ms\n"
                    f"{d.get('stdout', '')}{d.get('stderr', '')}{d.get('error', '')}"
                ),
            )
            return 0 if res["ok"] else 1

        if args.command == "benchmark":
            proj_path = resolve_project_path(args.project or None)
            profs = [p.strip() for p in args.profiles.split(",") if p.strip()]
            res = benchmark_project(proj_path, profiles=profs, runs=args.runs, target=args.target)
            _emit(
                res,
                as_json,
                lambda d: print(
                    f"Benchmark: {d['project_name']} ({d['target']}, {d['runs_per_profile']} runs)\n"
                    + "\n".join(
                        f"  {r['profile']:<10} build={r['build_duration_ms']}ms size={r['binary_size_bytes']}B "
                        f"startup_med={r['startup_median_ms']}ms rss_med={r['peak_rss_kb_median']}KB [{r['validation_level']}]"
                        for r in d["results"]
                    )
                ),
            )
            return 0

        if args.command == "package":
            proj_path = resolve_project_path(args.project or None)
            res = package_project_artifact(proj_path, target=args.target, profile=args.profile)
            _emit(
                res,
                as_json,
                lambda d: print(
                    f"Packaged: {d['archive_path']} ({d['archive_size_bytes']} bytes, sha256={d['archive_sha256']})"
                    if d["ok"]
                    else f"Package failed: {d['error']}"
                ),
            )
            return 0 if res["ok"] else 1

        if args.command == "clean":
            if args.all:
                res = clean_project(clean_all=True)
            else:
                proj_path = resolve_project_path(args.project or None)
                res = clean_project(project_path=proj_path)
            _emit(res, as_json, lambda d: print(f"Cleaned {d['count']} isolated cache path(s)."))
            return 0

        if args.command == "projects":
            if args.action == "resolve":
                proj_path = resolve_project_path(args.project or None)
                res = resolve_dependencies(proj_path)
                _emit(res, as_json)
                return 0 if res["ok"] else 1
            projs = list_projects()
            _emit(projs, as_json)
            return 0

        if args.command == "config":
            if args.action == "set":
                updates: dict[str, Any] = {}
                if args.profile:
                    updates["default_optimization_profile"] = args.profile
                if args.verbosity:
                    updates["diagnostic_verbosity"] = args.verbosity
                if args.jobs > 0:
                    updates["parallel_jobs"] = args.jobs
                cfg = save_config(updates)
                _emit(cfg, as_json)
                return 0
            _emit(load_config(), as_json)
            return 0

        return 1
    except (SecurityValidationError, FileNotFoundError, FileExistsError, ValueError) as exc:
        err = {"ok": False, "error": str(exc)}
        if as_json:
            print(json.dumps(err, indent=2))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
