"""Compiler Manager: discovers real Swift/LLVM/Clang installations, invokes builds, parses diagnostics."""

from __future__ import annotations

import glob
import os
import platform
import re
import shutil
from pathlib import Path
from typing import Any

from usr_core.config import load_config
from usr_core.models import CompilerDiagnostic, SwiftToolchainInfo
from usr_core.security import run_command_safe

DIAGNOSTIC_RE = re.compile(
    r"^(?P<file>[^:\n]+):(?P<line>\d+):(?P<col>\d+):\s+(?P<sev>error|warning|note):\s+(?P<msg>.+)$"
)
GENERAL_DIAG_RE = re.compile(
    r"^(?:(?:clang|clang\+\+|ld|ld\.lld|lld|swift|swiftc):\s+)?(?P<sev>error|warning):\s+(?P<msg>.+)$"
)
VERSION_RE = re.compile(r"Swift version\s+([0-9]+\.[0-9]+(?:\.[0-9]+)?[^\s]*)")
TARGET_RE = re.compile(r"Target:\s+([^\s]+)")


def detect_host_environment() -> dict[str, Any]:
    """Inspect real host OS, CPU architecture, memory, disk, and native tool availability."""
    sys_name = platform.system().lower()
    machine = platform.machine().lower()
    arch_map = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "aarch64",
        "arm64": "aarch64",
    }
    normalized_arch = arch_map.get(machine, machine)

    os_pretty = platform.platform()
    os_release = Path("/etc/os-release")
    if os_release.exists():
        for line in os_release.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("PRETTY_NAME="):
                os_pretty = line.split("=", 1)[1].strip().strip('"')
                break

    disk = shutil.disk_usage(Path.cwd())
    mem_total_mb = None
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("MemTotal:"):
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    mem_total_mb = round(int(parts[1]) / 1024.0, 1)
                break

    tools: dict[str, dict[str, Any]] = {}
    for tool in (
        "swift",
        "swiftc",
        "clang",
        "ld.lld",
        "gcc",
        "git",
        "python3",
        "cmake",
        "ninja",
        "strip",
        "readelf",
        "ldd",
        "wasmtime",
        "wasmer",
        "xcrun",
    ):
        found = shutil.which(tool)
        if not found and tool in ("ld.lld", "clang", "llvm-strip"):
            # Check alongside discovered Swift toolchains
            for cand in glob.glob(f"/opt/swift*/usr/bin/{tool}"):
                if os.access(cand, os.X_OK):
                    found = cand
                    break
        tools[tool] = {"installed": bool(found), "path": found}

    return {
        "os": sys_name,
        "os_pretty": os_pretty,
        "kernel": platform.release(),
        "architecture": normalized_arch,
        "raw_machine": machine,
        "cpu_count": os.cpu_count() or 1,
        "memory_total_mb": mem_total_mb,
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "python_version": platform.python_version(),
        "tools": tools,
    }


def _inspect_swift_binary(swift_bin: Path, source: str) -> SwiftToolchainInfo | None:
    if not swift_bin.exists() or not os.access(swift_bin, os.X_OK):
        return None
    res = run_command_safe([str(swift_bin), "--version"], timeout=15.0)
    if not res["ok"]:
        return None
    raw = (str(res["stdout"]) + "\n" + str(res["stderr"])).strip()
    ver_match = VERSION_RE.search(raw)
    tgt_match = TARGET_RE.search(raw)
    version = ver_match.group(1) if ver_match else "unknown"
    target_triple = tgt_match.group(1) if tgt_match else "unknown"

    bin_dir = swift_bin.resolve().parent
    swiftc = bin_dir / "swiftc"
    clang = bin_dir / "clang"
    lld = bin_dir / "ld.lld"
    strip_bin = bin_dir / "llvm-strip"
    if not strip_bin.exists():
        sys_strip = shutil.which("strip")
        strip_bin = Path(sys_strip) if sys_strip else strip_bin

    return SwiftToolchainInfo(
        path=str(swift_bin),
        swiftc_path=str(swiftc if swiftc.exists() else (shutil.which("swiftc") or "")),
        version=version,
        raw_version_output=raw,
        default_target_triple=target_triple,
        clang_path=str(clang) if clang.exists() else shutil.which("clang"),
        lld_path=str(lld) if lld.exists() else shutil.which("ld.lld"),
        strip_path=str(strip_bin) if strip_bin.exists() else None,
        source=source,
    )


def discover_swift_toolchains(disable_discovery: bool = False) -> list[SwiftToolchainInfo]:
    """Discover all genuinely installed Swift toolchains on the host without duplicates."""
    if disable_discovery or os.environ.get("USR_DISABLE_SWIFT_DISCOVERY") == "1":
        return []

    candidates: list[tuple[Path, str]] = []
    cfg = load_config()
    preferred = cfg.get("preferred_swift_path", "")
    if preferred:
        p = Path(preferred)
        if p.is_dir():
            p = p / "swift"
        candidates.append((p, "config"))

    which_swift = shutil.which("swift")
    if which_swift:
        candidates.append((Path(which_swift), "PATH"))

    search_globs = [
        ("/opt/swift*/usr/bin/swift", "opt"),
        ("/usr/share/swift/usr/bin/swift", "system"),
        (str(Path.home() / ".swiftly/bin/swift"), "swiftly"),
        ("/Applications/Xcode.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin/swift", "xcode"),
        ("/Library/Developer/Toolchains/*/usr/bin/swift", "macos-toolchain"),
    ]
    for pattern, label in search_globs:
        for match in sorted(glob.glob(pattern)):
            candidates.append((Path(match), label))

    seen_real: set[str] = set()
    discovered: list[SwiftToolchainInfo] = []
    for cand_path, label in candidates:
        try:
            real = os.path.realpath(str(cand_path))
        except OSError:
            continue
        if real in seen_real:
            continue
        info = _inspect_swift_binary(cand_path, label)
        if info:
            seen_real.add(real)
            discovered.append(info)
    return discovered


def get_active_toolchain() -> SwiftToolchainInfo | None:
    toolchains = discover_swift_toolchains()
    return toolchains[0] if toolchains else None


def parse_compiler_diagnostics(stdout: str, stderr: str) -> list[dict[str, Any]]:
    """Parse real Swift/Clang diagnostics into structured records."""
    combined = "\n".join(part for part in (stdout, stderr) if part)
    diagnostics: list[dict[str, Any]] = []
    seen: set[tuple[str, int, int, str, str]] = set()
    for line in combined.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = DIAGNOSTIC_RE.match(stripped)
        if m:
            key = (m.group("file"), int(m.group("line")), int(m.group("col")), m.group("sev"), m.group("msg"))
            if key not in seen:
                seen.add(key)
                diagnostics.append(
                    CompilerDiagnostic(
                        severity=m.group("sev"),
                        message=m.group("msg"),
                        file=m.group("file"),
                        line=int(m.group("line")),
                        column=int(m.group("col")),
                    ).to_dict()
                )
            continue
        g = GENERAL_DIAG_RE.match(stripped)
        if g:
            key = ("", 0, 0, g.group("sev"), g.group("msg"))
            if key not in seen:
                seen.add(key)
                diagnostics.append(
                    CompilerDiagnostic(severity=g.group("sev"), message=g.group("msg")).to_dict()
                )
    return diagnostics


def verify_binary_artifact(artifact_path: Path) -> dict[str, Any]:
    """Validate that a generated binary actually exists and check its binary format magic bytes."""
    if not artifact_path.exists() or not artifact_path.is_file():
        return {"valid": False, "reason": "Artifact file does not exist"}
    size = artifact_path.stat().st_size
    if size == 0:
        return {"valid": False, "reason": "Artifact file is empty (0 bytes)"}
    with open(artifact_path, "rb") as fh:
        magic = fh.read(4)

    fmt = "unknown"
    if magic == b"\x7fELF":
        fmt = "ELF"
    elif magic in (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe"):
        fmt = "Mach-O"
    elif magic[:2] == b"MZ":
        fmt = "PE/COFF"
    elif magic == b"\x00asm":
        fmt = "WebAssembly"
    elif magic == b"!<ar":
        fmt = "Static Archive"

    return {
        "valid": fmt != "unknown",
        "format": fmt,
        "size_bytes": size,
        "executable": os.access(artifact_path, os.X_OK),
        "path": str(artifact_path),
    }
