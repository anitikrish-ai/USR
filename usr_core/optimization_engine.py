"""Optimization Engine: real Swift/LLVM compiler and linker optimization profiles."""

from __future__ import annotations

from typing import Any

OPTIMIZATION_PROFILES: dict[str, dict[str, Any]] = {
    "dev": {
        "name": "Development",
        "swift_configuration": "debug",
        "swiftc_flags": ["-Onone", "-g"],
        "linker_flags_elf": [],
        "linker_flags_macho": [],
        "strip_binary": False,
        "use_lto": False,
        "description": "Fast incremental builds with full debug symbols and zero optimization passes.",
    },
    "balanced": {
        "name": "Balanced",
        "swift_configuration": "release",
        "swiftc_flags": ["-O"],
        "linker_flags_elf": [],
        "linker_flags_macho": [],
        "strip_binary": False,
        "use_lto": False,
        "description": "Standard release optimization (-O) with incremental compilation and fast turnaround.",
    },
    "release": {
        "name": "Release",
        "swift_configuration": "release",
        "swiftc_flags": ["-O", "-whole-module-optimization"],
        "linker_flags_elf": ["-Xlinker", "--gc-sections"],
        "linker_flags_macho": ["-Xlinker", "-dead_strip"],
        "strip_binary": False,
        "use_lto": False,
        "description": "Whole-module optimization and dead-code section garbage collection for production binaries.",
    },
    "size": {
        "name": "Size Optimized",
        "swift_configuration": "release",
        "swiftc_flags": ["-Osize", "-whole-module-optimization"],
        "linker_flags_elf": ["-Xlinker", "--gc-sections"],
        "linker_flags_macho": ["-Xlinker", "-dead_strip"],
        "strip_binary": True,
        "use_lto": False,
        "description": "Minimizes binary footprint via -Osize, WMO, dead-code elimination, and symbol stripping while preserving safety checks.",
    },
    "perf": {
        "name": "Performance Optimized",
        "swift_configuration": "release",
        "swiftc_flags": ["-O", "-whole-module-optimization", "-cross-module-optimization"],
        "linker_flags_elf": ["-Xlinker", "--gc-sections"],
        "linker_flags_macho": ["-Xlinker", "-dead_strip"],
        "strip_binary": False,
        "use_lto": True,
        "description": "Maximum native throughput using WMO, cross-module optimization, and Thin LTO where supported by the host linker.",
    },
}


def list_profiles() -> list[dict[str, Any]]:
    return [{"id": key, **val} for key, val in OPTIMIZATION_PROFILES.items()]


def build_swiftpm_optimization_flags(
    profile: str,
    target_family: str,
    has_lld: bool = False,
) -> tuple[list[str], dict[str, Any]]:
    """Translate a USR optimization profile into genuine SwiftPM / swiftc CLI flags."""
    if profile not in OPTIMIZATION_PROFILES:
        raise ValueError(
            f"Unknown optimization profile '{profile}'. Valid profiles: {list(OPTIMIZATION_PROFILES)}"
        )
    spec = OPTIMIZATION_PROFILES[profile]
    args: list[str] = ["-c", spec["swift_configuration"]]

    for flag in spec["swiftc_flags"]:
        args.extend(["-Xswiftc", flag])

    if target_family in ("linux", "linux-static", "android"):
        args.extend(spec["linker_flags_elf"])
    elif target_family in ("macos", "ios", "ipados"):
        args.extend(spec["linker_flags_macho"])

    # Use LLVM lld via Swift driver (-Xswiftc -use-ld=lld) on ELF targets when available;
    # enable Thin LTO on Apple ld64 where SwiftPM natively orchestrates LTO object lists.
    lto_applied = False
    if spec["use_lto"]:
        if target_family in ("macos", "ios", "ipados"):
            args.extend(["-Xswiftc", "-lto=llvm-thin"])
            lto_applied = True
        elif target_family == "linux" and has_lld:
            args.extend(["-Xswiftc", "-use-ld=lld"])
            lto_applied = False

    return args, {
        "profile": profile,
        "name": spec["name"],
        "configuration": spec["swift_configuration"],
        "strip_binary": spec["strip_binary"],
        "lto_applied": lto_applied,
        "flags": args,
    }
