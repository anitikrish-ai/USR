"""Package Manager: real Swift Package Manager manifest inspection, resolution, and dependency analysis."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from usr_core.compiler_manager import get_active_toolchain
from usr_core.config import load_config
from usr_core.security import run_command_safe

TOOLS_VERSION_RE = re.compile(r"swift-tools-version:\s*([0-9]+\.[0-9]+(?:\.[0-9]+)?)")
PKG_NAME_RE = re.compile(r'name:\s*"([^"]+)"')
DEP_URL_RE = re.compile(r'\.package\(\s*url:\s*"([^"]+)"[^)]*\)')
DEP_PATH_RE = re.compile(r'\.package\(\s*path:\s*"([^"]+)"[^)]*\)')


def inspect_package_manifest(project_path: Path, use_swiftpm: bool = True) -> dict[str, Any]:
    """Inspect Package.swift via real `swift package dump-package` with fast static extraction mode."""
    manifest = project_path / "Package.swift"
    if not manifest.exists():
        return {
            "has_package_swift": False,
            "project_path": str(project_path),
            "error": "No Package.swift manifest found in project directory.",
        }

    text = manifest.read_text(encoding="utf-8", errors="ignore")
    tools_match = TOOLS_VERSION_RE.search(text)
    name_match = PKG_NAME_RE.search(text)

    result: dict[str, Any] = {
        "has_package_swift": True,
        "manifest_path": str(manifest),
        "swift_tools_version": tools_match.group(1) if tools_match else "unknown",
        "name": name_match.group(1) if name_match else project_path.name,
        "products": [],
        "targets": [],
        "dependencies": [],
        "platforms": [],
        "dumped_via_swiftpm": False,
    }

    toolchain = get_active_toolchain() if use_swiftpm else None
    if toolchain:
        dump = run_command_safe(
            [toolchain.path, "package", "dump-package"],
            cwd=project_path,
            timeout=25.0,
        )
        if dump["ok"] and str(dump["stdout"]).strip():
            try:
                parsed = json.loads(str(dump["stdout"]))
                result["dumped_via_swiftpm"] = True
                result["name"] = parsed.get("name", result["name"])
                result["products"] = [
                    {
                        "name": p.get("name", ""),
                        "type": next(iter(p.get("type", {}).keys()), "unknown")
                        if isinstance(p.get("type"), dict)
                        else str(p.get("type", "")),
                        "targets": p.get("targets", []),
                    }
                    for p in parsed.get("products", [])
                ]
                result["targets"] = [
                    {
                        "name": t.get("name", ""),
                        "type": t.get("type", "regular"),
                        "dependencies": [
                            d.get("byName", [None])[0]
                            if isinstance(d, dict) and "byName" in d
                            else str(d)
                            for d in t.get("dependencies", [])
                        ],
                    }
                    for t in parsed.get("targets", [])
                ]
                deps = []
                for dep in parsed.get("dependencies", []):
                    if "sourceControl" in dep:
                        for sc in dep["sourceControl"]:
                            deps.append(
                                {
                                    "kind": "remote",
                                    "identity": sc.get("identity", ""),
                                    "location": sc.get("location", {}).get("remote", [{}])[0].get("urlString", ""),
                                    "requirement": sc.get("requirement", {}),
                                }
                            )
                    elif "fileSystem" in dep:
                        for fs_dep in dep["fileSystem"]:
                            deps.append(
                                {
                                    "kind": "local",
                                    "identity": fs_dep.get("identity", ""),
                                    "location": fs_dep.get("path", ""),
                                    "requirement": "local-path",
                                }
                            )
                result["dependencies"] = deps
                result["platforms"] = parsed.get("platforms", [])
                return result
            except json.JSONDecodeError:
                pass

    # Fallback static extraction when SwiftPM isn't installed
    static_deps: list[dict[str, Any]] = []
    for url in DEP_URL_RE.findall(text):
        static_deps.append({"kind": "remote", "identity": url.rstrip("/").split("/")[-1], "location": url})
    for p in DEP_PATH_RE.findall(text):
        static_deps.append({"kind": "local", "identity": Path(p).name, "location": p})
    result["dependencies"] = static_deps
    return result


def resolve_dependencies(project_path: Path) -> dict[str, Any]:
    """Execute genuine `swift package resolve` using isolated cache directory."""
    toolchain = get_active_toolchain()
    if not toolchain:
        return {
            "ok": False,
            "error": "Swift toolchain is not installed; cannot run `swift package resolve`.",
        }
    cfg = load_config()
    cache_dir = Path(cfg["build_cache_dir"]) / "spm-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    res = run_command_safe(
        [toolchain.path, "package", "--cache-path", str(cache_dir), "resolve"],
        cwd=project_path,
        timeout=120.0,
    )
    resolved_file = project_path / "Package.resolved"
    return {
        "ok": bool(res["ok"]),
        "exit_code": res["exit_code"],
        "duration_ms": res["duration_ms"],
        "stdout": res["stdout"],
        "stderr": res["stderr"],
        "package_resolved_exists": resolved_file.exists(),
    }
