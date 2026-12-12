"""Runtime Manager: inspects native runtime dependencies, linking mode, and binary footprint."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

from usr_core.security import run_command_safe

LDD_LIB_RE = re.compile(r"^\s*([^\s]+)\s+=>\s+([^\s(]+)")
READELF_NEEDED_RE = re.compile(r"\(NEEDED\)\s+Shared library:\s+\[([^\]]+)\]")


def inspect_binary_runtime(binary_path: Path) -> dict[str, Any]:
    """Inspect real dynamic/static runtime library dependencies of a compiled binary."""
    if not binary_path.exists() or not binary_path.is_file():
        return {
            "exists": False,
            "path": str(binary_path),
            "size_bytes": 0,
            "linking_mode": "unknown",
            "swift_runtime_libs": [],
            "system_libs": [],
            "all_needed": [],
        }

    size_bytes = binary_path.stat().st_size
    needed: list[str] = []
    resolved_paths: dict[str, str] = {}

    readelf = shutil.which("readelf")
    ldd = shutil.which("ldd")
    otool = shutil.which("otool")

    if readelf:
        res = run_command_safe([readelf, "-d", str(binary_path)], timeout=10.0)
        if res["ok"]:
            for line in str(res["stdout"]).splitlines():
                m = READELF_NEEDED_RE.search(line)
                if m:
                    needed.append(m.group(1))

    if ldd:
        res = run_command_safe([ldd, str(binary_path)], timeout=10.0)
        if res["ok"]:
            for line in str(res["stdout"]).splitlines():
                m = LDD_LIB_RE.match(line)
                if m:
                    lib_name, lib_path = m.group(1), m.group(2)
                    resolved_paths[lib_name] = lib_path
                    if lib_name not in needed:
                        needed.append(lib_name)
    elif otool:
        res = run_command_safe([otool, "-L", str(binary_path)], timeout=10.0)
        if res["ok"]:
            for line in str(res["stdout"]).splitlines()[1:]:
                lib = line.strip().split(" ", 1)[0]
                if lib:
                    needed.append(lib)

    swift_libs = [lib for lib in needed if "swift" in lib.lower() or "foundation" in lib.lower() or "dispatch" in lib.lower() or "blocksruntime" in lib.lower()]
    system_libs = [lib for lib in needed if lib not in swift_libs]
    linking_mode = "static" if not needed else "dynamic"

    return {
        "exists": True,
        "path": str(binary_path),
        "size_bytes": size_bytes,
        "linking_mode": linking_mode,
        "swift_runtime_libs": swift_libs,
        "system_libs": system_libs,
        "all_needed": needed,
        "resolved_paths": resolved_paths,
    }
