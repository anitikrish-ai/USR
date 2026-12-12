"""Platform SDK Bridge: modular target adapters for Linux, Android, Windows, Apple, and WebAssembly."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from usr_core.compiler_manager import detect_host_environment, get_active_toolchain
from usr_core.models import BuildPlan, CompatibilityStatus
from usr_core.optimization_engine import build_swiftpm_optimization_flags
from usr_core.sdk_manager import list_installed_swift_sdks

TARGET_SPECS: dict[str, dict[str, Any]] = {
    "linux": {
        "display_name": "Linux (Native glibc)",
        "default_arch": "x86_64",
        "architectures": ["x86_64", "aarch64"],
        "triples": {
            "x86_64": "x86_64-unknown-linux-gnu",
            "aarch64": "aarch64-unknown-linux-gnu",
        },
        "linker_mode": "dynamic",
        "host_os_required": "linux",
        "ui_recommendation": "CLI / Server / GTK4 via C interop / Web frontend",
    },
    "linux-static": {
        "display_name": "Linux Static (musl SDK)",
        "default_arch": "x86_64",
        "architectures": ["x86_64", "aarch64"],
        "triples": {
            "x86_64": "x86_64-swift-linux-musl",
            "aarch64": "aarch64-swift-linux-musl",
        },
        "linker_mode": "static",
        "host_os_required": None,
        "ui_recommendation": "Self-contained static CLI / microservice binary",
    },
    "android": {
        "display_name": "Android (Native NDK + Swift Android SDK)",
        "default_arch": "aarch64",
        "architectures": ["aarch64", "x86_64", "armv7"],
        "triples": {
            "aarch64": "aarch64-unknown-linux-android28",
            "x86_64": "x86_64-unknown-linux-android28",
            "armv7": "armv7-unknown-linux-androideabi28",
        },
        "linker_mode": "dynamic (.so JNI/C ABI)",
        "host_os_required": None,
        "ui_recommendation": "Native Kotlin / Jetpack Compose UI bridged via @_cdecl C ABI or swift-java JNI",
    },
    "windows": {
        "display_name": "Windows (MSVC + WinSDK)",
        "default_arch": "x86_64",
        "architectures": ["x86_64", "aarch64"],
        "triples": {
            "x86_64": "x86_64-unknown-windows-msvc",
            "aarch64": "aarch64-unknown-windows-msvc",
        },
        "linker_mode": "dynamic (.exe / .dll)",
        "host_os_required": "windows",
        "ui_recommendation": "Native WinUI 3 / Win32 bridged via C ABI or swift-winrt",
    },
    "macos": {
        "display_name": "macOS (Apple Xcode SDK)",
        "default_arch": "arm64",
        "architectures": ["arm64", "x86_64"],
        "triples": {
            "arm64": "arm64-apple-macosx",
            "x86_64": "x86_64-apple-macosx",
        },
        "linker_mode": "dynamic (Mach-O)",
        "host_os_required": "darwin",
        "ui_recommendation": "Native SwiftUI / AppKit on macOS",
    },
    "ios": {
        "display_name": "iOS (Apple iPhoneOS SDK)",
        "default_arch": "arm64",
        "architectures": ["arm64"],
        "triples": {
            "arm64": "arm64-apple-ios",
        },
        "linker_mode": "dynamic (Mach-O / XCFramework)",
        "host_os_required": "darwin",
        "ui_recommendation": "Native SwiftUI / UIKit on iOS",
    },
    "ipados": {
        "display_name": "iPadOS (Apple iPhoneOS SDK)",
        "default_arch": "arm64",
        "architectures": ["arm64"],
        "triples": {
            "arm64": "arm64-apple-ios",
        },
        "linker_mode": "dynamic (Mach-O / XCFramework)",
        "host_os_required": "darwin",
        "ui_recommendation": "Native SwiftUI / UIKit on iPadOS",
    },
    "wasm": {
        "display_name": "WebAssembly (WASI)",
        "default_arch": "wasm32",
        "architectures": ["wasm32"],
        "triples": {
            "wasm32": "wasm32-unknown-wasi",
        },
        "linker_mode": "static (.wasm WASI module)",
        "host_os_required": None,
        "ui_recommendation": "Browser JS/HTML DOM or WASI CLI runtime (Wasmtime / WasmKit)",
    },
}


def get_targets_overview() -> list[dict[str, Any]]:
    """Return every target platform with honest host-specific readiness and prerequisites."""
    host = detect_host_environment()
    toolchain = get_active_toolchain()
    sdks = list_installed_swift_sdks()
    installed_sdk_ids: list[str] = sdks["installed_swift_sdks"]

    rows: list[dict[str, Any]] = []
    for target_id, spec in TARGET_SPECS.items():
        missing: list[str] = []
        can_compile = False
        can_execute = False
        status = CompatibilityStatus.NOT_VERIFIED.value

        if not toolchain:
            missing.append("Swift toolchain (swift / swiftc) not installed on host")

        if target_id == "linux":
            if host["os"] == "linux" and toolchain:
                can_compile = True
                can_execute = True
                status = CompatibilityStatus.SUPPORTED.value
            else:
                missing.append("Native Linux host + Swift toolchain required (or use linux-static SDK)")
                status = CompatibilityStatus.NOT_VERIFIED.value
        elif target_id == "linux-static":
            has_static_sdk = any("musl" in s.lower() or "static" in s.lower() for s in installed_sdk_ids)
            if toolchain and has_static_sdk:
                can_compile = True
                can_execute = host["os"] == "linux"
                status = CompatibilityStatus.SUPPORTED.value
            else:
                missing.append("Swift Static Linux SDK not installed (`usr sdk install swift-6.0.3-static-linux`)")
                status = CompatibilityStatus.NOT_VERIFIED.value
        elif target_id == "android":
            has_android_sdk = any("android" in s.lower() for s in installed_sdk_ids)
            has_ndk = bool(sdks["android_ndk"]["installed"])
            if not has_ndk:
                missing.append("Android NDK r27d+ not detected (set ANDROID_NDK_HOME)")
            if not has_android_sdk:
                missing.append("Swift Android SDK bundle not installed (`swiftlang/swift-android-sdk`)")
            if toolchain and has_ndk and has_android_sdk:
                can_compile = True
                status = CompatibilityStatus.REQUIRES_ADAPTER.value
            else:
                status = CompatibilityStatus.NOT_VERIFIED.value
        elif target_id == "windows":
            if host["os"] == "windows" and toolchain and sdks["windows_sdk"]["installed"]:
                can_compile = True
                can_execute = True
                status = CompatibilityStatus.SUPPORTED.value
            else:
                missing.append("Windows host with official Swift Windows toolchain, MSVC & Windows SDK required")
                status = CompatibilityStatus.NOT_VERIFIED.value
        elif target_id in ("macos", "ios", "ipados"):
            has_apple_sdk = bool(sdks["apple_sdks"])
            if host["os"] == "darwin" and toolchain and has_apple_sdk:
                can_compile = True
                can_execute = target_id == "macos"
                status = CompatibilityStatus.SUPPORTED.value
            else:
                missing.append(
                    f"Apple {spec['display_name']} requires macOS host with Xcode and licensed Apple SDKs"
                )
                status = CompatibilityStatus.UNSUPPORTED.value if host["os"] != "darwin" else CompatibilityStatus.NOT_VERIFIED.value
        elif target_id == "wasm":
            has_wasm_sdk = any("wasm" in s.lower() for s in installed_sdk_ids)
            if not has_wasm_sdk:
                missing.append("Swift WebAssembly SDK (`--swift-sdk`) not installed")
            if not sdks["wasi_runtimes"]:
                missing.append("WASI runtime (`wasmtime`, `wasmer`, or `wasmkit`) not detected for local execution")
            if toolchain and has_wasm_sdk:
                can_compile = True
                can_execute = bool(sdks["wasi_runtimes"])
                status = CompatibilityStatus.PARTIALLY_SUPPORTED.value
            else:
                status = CompatibilityStatus.NOT_VERIFIED.value

        rows.append(
            {
                "id": target_id,
                "display_name": spec["display_name"],
                "default_arch": spec["default_arch"],
                "architectures": spec["architectures"],
                "triples": spec["triples"],
                "linker_mode": spec["linker_mode"],
                "can_compile_on_host": can_compile,
                "can_execute_on_host": can_execute,
                "host_readiness": status,
                "missing_prerequisites": missing,
                "ui_recommendation": spec["ui_recommendation"],
            }
        )
    return rows


def create_build_plan(
    project_name: str,
    project_path: Path,
    target: str,
    arch: str | None = None,
    profile: str = "balanced",
    android_api_level: int = 28,
) -> BuildPlan:
    """Construct an exact, real SwiftPM compilation command and prerequisite audit for a target."""
    if target not in TARGET_SPECS:
        raise ValueError(f"Unsupported target '{target}'. Supported targets: {list(TARGET_SPECS)}")

    spec = TARGET_SPECS[target]
    host = detect_host_environment()
    toolchain = get_active_toolchain()
    sdks = list_installed_swift_sdks()
    installed_sdk_ids: list[str] = sdks["installed_swift_sdks"]

    resolved_arch = arch or (
        host["architecture"] if target == "linux" and host["architecture"] in spec["architectures"] else spec["default_arch"]
    )
    if resolved_arch not in spec["architectures"]:
        raise ValueError(
            f"Architecture '{resolved_arch}' is not valid for target '{target}'. Choose from: {spec['architectures']}"
        )

    triple = spec["triples"][resolved_arch]
    if target == "android":
        if resolved_arch == "armv7":
            triple = f"armv7-unknown-linux-androideabi{android_api_level}"
        else:
            triple = f"{resolved_arch}-unknown-linux-android{android_api_level}"

    opt_flags, opt_meta = build_swiftpm_optimization_flags(
        profile=profile,
        target_family=target,
        has_lld=bool(toolchain and toolchain.lld_path),
    )

    scratch_path = project_path / ".build" / "usr" / f"{target}-{resolved_arch}-{profile}"
    swift_bin = toolchain.path if toolchain else "swift"

    cmd: list[str] = [swift_bin, "build", "--scratch-path", str(scratch_path)]
    cmd.extend(opt_flags)

    missing: list[str] = []
    notes: list[str] = []
    can_compile = False
    can_execute = False

    if not toolchain:
        missing.append("Swift compiler (`swift`) is not installed on this host.")

    if target == "linux":
        if host["os"] != "linux":
            missing.append("Native glibc Linux target requires a Linux host or Static Linux SDK.")
        elif resolved_arch != host["architecture"]:
            missing.append(
                f"Cross-compiling Linux {resolved_arch} on {host['architecture']} host requires a matching sysroot or Static Linux SDK."
            )
            cmd.extend(["--triple", triple])
        elif toolchain:
            can_compile = True
            can_execute = True
            notes.append(f"Native host compilation via {toolchain.path} ({toolchain.version}).")

    elif target == "linux-static":
        matching_sdk = next((s for s in installed_sdk_ids if "musl" in s.lower() or "static" in s.lower()), None)
        sdk_arg = matching_sdk or f"{resolved_arch}-swift-linux-musl"
        cmd.extend(["--swift-sdk", sdk_arg])
        if toolchain and matching_sdk:
            can_compile = True
            can_execute = host["os"] == "linux" and resolved_arch == host["architecture"]
            notes.append(f"Using installed Static Linux SDK: {matching_sdk}")
        else:
            missing.append("Install the official Swift Static Linux SDK via `usr sdk install swift-6.0.3-static-linux`.")

    elif target == "android":
        matching_sdk = next((s for s in installed_sdk_ids if "android" in s.lower()), None)
        ndk = sdks["android_ndk"]
        cmd.extend(["--swift-sdk", matching_sdk or triple])
        if not ndk["installed"]:
            missing.append("Android NDK r27d+ is not installed (set ANDROID_NDK_HOME).")
        if not matching_sdk:
            missing.append("Swift Android SDK bundle is not installed (`swift sdk install <swift-android-sdk-url>`).")
        if toolchain and ndk["installed"] and matching_sdk:
            can_compile = True
            notes.append(f"Android NDK {ndk['version']} + SDK {matching_sdk} ready for ABI {resolved_arch} (API {android_api_level}).")
        notes.append("Android builds emit native ARM64/x86_64 binaries/libraries; bridge UI to Kotlin/Jetpack Compose via @_cdecl or swift-java.")

    elif target == "windows":
        cmd.extend(["--triple", triple])
        if host["os"] == "windows" and toolchain and sdks["windows_sdk"]["installed"]:
            can_compile = True
            can_execute = resolved_arch == host["architecture"]
        else:
            missing.append("Windows MSVC target requires a Windows host with Visual Studio Build Tools and the Swift Windows toolchain.")

    elif target in ("macos", "ios", "ipados"):
        cmd.extend(["--triple", triple])
        if host["os"] == "darwin" and toolchain and sdks["apple_sdks"]:
            can_compile = True
            can_execute = target == "macos"
        else:
            missing.append(f"Apple target '{target}' requires macOS with Xcode and Apple's licensed platform SDKs.")
            notes.append("USR strictly respects Apple's platform and SDK licensing boundaries.")

    elif target == "wasm":
        matching_sdk = next((s for s in installed_sdk_ids if "wasm" in s.lower()), None)
        cmd.extend(["--swift-sdk", matching_sdk or "wasm32-unknown-wasi"])
        if not matching_sdk:
            missing.append("Official Swift WebAssembly SDK (`--swift-sdk`) is not installed.")
        if toolchain and matching_sdk:
            can_compile = True
            can_execute = bool(sdks["wasi_runtimes"])
            if not can_execute:
                notes.append("No WASI runtime (`wasmtime`/`wasmer`/`wasmkit`) found; artifact will compile without local execution.")

    expected_dir = scratch_path / opt_meta["configuration"]
    return BuildPlan(
        project_name=project_name,
        project_path=str(project_path),
        target=target,
        architecture=resolved_arch,
        target_triple=triple,
        profile=profile,
        command=cmd,
        scratch_path=str(scratch_path),
        expected_artifact_dir=str(expected_dir),
        executable_on_host=can_execute,
        can_compile_on_host=can_compile,
        missing_prerequisites=missing,
        flags_applied=opt_meta["flags"],
        linker_mode=spec["linker_mode"],
        notes=notes,
    )
