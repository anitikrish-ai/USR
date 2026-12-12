"""SDK Manager: detects installed Swift SDKs, NDK, Apple/Windows SDKs, and handles verified SDK installation."""

from __future__ import annotations

import glob
import os
import shutil
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from usr_core.compiler_manager import get_active_toolchain
from usr_core.config import load_config
from usr_core.security import (
    SecurityValidationError,
    run_command_safe,
    validate_download_url,
    verify_sha256,
)

# Official upstream Swift SDK catalog with real upstream sources & checksums where published
OFFICIAL_SDK_CATALOG: list[dict[str, Any]] = [
    {
        "id": "swift-6.0.3-static-linux",
        "name": "Swift 6.0.3 Static Linux SDK (musl)",
        "target": "linux-static",
        "architectures": ["x86_64", "aarch64"],
        "swift_version": "6.0.3",
        "url": "https://download.swift.org/swift-6.0.3-release/static-sdk/swift-6.0.3-RELEASE/swift-6.0.3-RELEASE_static-linux-0.0.1.artifactbundle.tar.gz",
        "checksum_sha256": "67f765e0030e661a7450f7e4877cfe008db4f57f177d5a08a6e96fd464170147",
        "install_method": "swift-sdk",
        "license": "Apache-2.0 with Runtime Library Exception",
        "notes": "Builds statically linked musl Linux executables that run across Linux distros without libswiftCore.so.",
    },
    {
        "id": "swift-6.0-static-linux",
        "name": "Swift 6.0.0 Static Linux SDK (musl)",
        "target": "linux-static",
        "architectures": ["x86_64", "aarch64"],
        "swift_version": "6.0",
        "url": "https://download.swift.org/swift-6.0-release/static-sdk/swift-6.0-RELEASE/swift-6.0-RELEASE_static-linux-0.0.1.artifactbundle.tar.gz",
        "checksum_sha256": "7984c2cf175bde52ba6ea1fcbe27fc4a148a6237c41c719209c9288ed3ceb652",
        "install_method": "swift-sdk",
        "license": "Apache-2.0 with Runtime Library Exception",
        "notes": "Official Swift 6.0 static Linux artifact bundle.",
    },
    {
        "id": "swift-android-sdk",
        "name": "Official Swift SDK for Android",
        "target": "android",
        "architectures": ["aarch64", "x86_64", "armv7"],
        "swift_version": "6.x",
        "url": "https://www.swift.org/documentation/articles/swift-sdk-for-android-getting-started.html",
        "checksum_sha256": "",
        "install_method": "external-release-bundle",
        "license": "Apache-2.0 with Runtime Library Exception",
        "notes": "Requires matching Swift toolchain and Android NDK r27d+. Pass an official release artifactbundle URL and --checksum to install (NOT_VERIFIED on this host).",
    },
    {
        "id": "swift-wasm-sdk",
        "name": "Swift WebAssembly WASI SDK (wasm32-unknown-wasi)",
        "target": "wasm",
        "architectures": ["wasm32"],
        "swift_version": "6.x",
        "url": "https://www.swift.org/documentation/articles/wasm-getting-started.html",
        "checksum_sha256": "",
        "install_method": "external-release-bundle",
        "license": "Apache-2.0 with Runtime Library Exception",
        "notes": "NOT_VERIFIED until real wasm32-unknown-wasi compilation and WASI runtime execution are demonstrated. Pass an official artifactbundle URL and --checksum matching the active Swift host version.",
    },
    {
        "id": "swift-windows-sdk",
        "name": "Official Swift Windows Toolchain & WinSDK",
        "target": "windows",
        "architectures": ["x86_64", "aarch64"],
        "swift_version": "6.0.3",
        "url": "https://www.swift.org/install/windows/",
        "checksum_sha256": "",
        "install_method": "host-installer",
        "license": "Apache-2.0 / Microsoft Windows SDK License",
        "notes": "Requires Windows host with Visual Studio Build Tools and Windows 10/11 SDK.",
    },
    {
        "id": "apple-xcode-sdks",
        "name": "Apple Platform SDKs (macOS, iOS, iPadOS)",
        "target": "macos",
        "architectures": ["arm64", "x86_64"],
        "swift_version": "6.x",
        "url": "https://developer.apple.com/xcode/",
        "checksum_sha256": "",
        "install_method": "apple-xcode-only",
        "license": "Apple Xcode & Apple SDKs Agreement",
        "notes": "Available exclusively on macOS via Xcode. USR does not redistribute or bypass Apple SDK licensing.",
    },
]


def detect_android_ndk() -> dict[str, Any]:
    cfg = load_config()
    candidates = [
        cfg.get("sdk_locations", {}).get("android_ndk", ""),
        os.environ.get("ANDROID_NDK_HOME", ""),
        os.environ.get("ANDROID_NDK_ROOT", ""),
    ]
    candidates.extend(sorted(glob.glob("/opt/android-ndk*"), reverse=True))
    candidates.extend(sorted(glob.glob(str(Path.home() / "Android/Sdk/ndk/*")), reverse=True))

    for cand in candidates:
        if not cand:
            continue
        p = Path(cand)
        prop_file = p / "source.properties"
        if p.is_dir() and (prop_file.exists() or (p / "toolchains").is_dir()):
            version = "unknown"
            if prop_file.exists():
                for line in prop_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.startswith("Pkg.Revision"):
                        version = line.split("=", 1)[1].strip()
                        break
            return {"installed": True, "path": str(p), "version": version}
    return {"installed": False, "path": None, "version": None}


def detect_apple_sdks() -> list[dict[str, Any]]:
    xcrun = shutil.which("xcrun")
    if not xcrun:
        return []
    found: list[dict[str, Any]] = []
    for sdk_name, target in (
        ("macosx", "macos"),
        ("iphoneos", "ios"),
        ("iphonesimulator", "ios-simulator"),
    ):
        res = run_command_safe([xcrun, "--sdk", sdk_name, "--show-sdk-path"], timeout=10.0)
        if res["ok"] and str(res["stdout"]).strip():
            ver_res = run_command_safe([xcrun, "--sdk", sdk_name, "--show-sdk-version"], timeout=10.0)
            found.append(
                {
                    "id": sdk_name,
                    "target": target,
                    "path": str(res["stdout"]).strip(),
                    "version": str(ver_res["stdout"]).strip() if ver_res["ok"] else "unknown",
                    "source": "xcode",
                }
            )
    return found


def detect_windows_sdk() -> dict[str, Any]:
    cfg = load_config()
    candidates = [
        cfg.get("sdk_locations", {}).get("windows_sdk", ""),
        os.environ.get("SDKROOT", "") if os.name == "nt" else "",
        r"C:\Library\Developer\Platforms\Windows.platform\Developer\SDKs\Windows.sdk",
    ]
    for cand in candidates:
        if cand and Path(cand).is_dir():
            return {"installed": True, "path": cand}
    return {"installed": False, "path": None}


def detect_wasi_runtimes() -> list[dict[str, Any]]:
    runtimes: list[dict[str, Any]] = []
    for rt in ("wasmtime", "wasmer", "wasmkit"):
        path = shutil.which(rt)
        if path:
            res = run_command_safe([path, "--version"], timeout=8.0)
            runtimes.append(
                {
                    "name": rt,
                    "path": path,
                    "version": str(res["stdout"]).strip().splitlines()[0] if res["ok"] and res["stdout"] else "unknown",
                }
            )
    return runtimes


def list_installed_swift_sdks() -> dict[str, Any]:
    """Query the real `swift sdk list` command and inspect platform SDK locations."""
    toolchain = get_active_toolchain()
    swift_sdks: list[str] = []
    swift_sdk_error: str | None = None

    if toolchain:
        res = run_command_safe([toolchain.path, "sdk", "list"], timeout=15.0)
        raw = str(res["stdout"]).strip()
        if res["ok"]:
            for line in raw.splitlines():
                stripped = line.strip()
                if stripped and not stripped.lower().startswith("no swift sdks"):
                    swift_sdks.append(stripped)
        else:
            swift_sdk_error = str(res["stderr"]).strip() or "Failed to run `swift sdk list`"
    else:
        swift_sdk_error = "No Swift toolchain installed; cannot query Swift SDK bundles."

    android_ndk = detect_android_ndk()
    apple_sdks = detect_apple_sdks()
    windows_sdk = detect_windows_sdk()
    wasi_runtimes = detect_wasi_runtimes()

    return {
        "swift_toolchain_installed": toolchain is not None,
        "swift_version": toolchain.version if toolchain else None,
        "installed_swift_sdks": swift_sdks,
        "swift_sdk_error": swift_sdk_error,
        "android_ndk": android_ndk,
        "apple_sdks": apple_sdks,
        "windows_sdk": windows_sdk,
        "wasi_runtimes": wasi_runtimes,
        "catalog": OFFICIAL_SDK_CATALOG,
    }


def install_sdk(sdk_id_or_url: str, checksum: str | None = None) -> dict[str, Any]:
    """Install a Swift SDK artifact bundle with strict URL allowlist and SHA-256 verification."""
    toolchain = get_active_toolchain()
    if not toolchain:
        return {
            "ok": False,
            "sdk": sdk_id_or_url,
            "error": "No Swift toolchain detected. Install Swift first before installing Swift SDK bundles.",
        }

    catalog_entry = next((item for item in OFFICIAL_SDK_CATALOG if item["id"] == sdk_id_or_url), None)
    if catalog_entry:
        method = catalog_entry["install_method"]
        if method != "swift-sdk":
            return {
                "ok": False,
                "sdk": sdk_id_or_url,
                "error": (
                    f"SDK '{catalog_entry['name']}' cannot be auto-installed by ID alone ({method}). "
                    f"{catalog_entry['notes']} Official source: {catalog_entry['url']}"
                ),
                "official_url": catalog_entry["url"],
            }
        url = catalog_entry["url"]
        expected_checksum = checksum or catalog_entry["checksum_sha256"]
    else:
        url = sdk_id_or_url
        expected_checksum = checksum or ""

    try:
        validate_download_url(url)
    except SecurityValidationError as exc:
        return {"ok": False, "sdk": sdk_id_or_url, "error": str(exc)}

    if not expected_checksum:
        return {
            "ok": False,
            "sdk": sdk_id_or_url,
            "error": "A 64-character SHA-256 --checksum is mandatory for security-verified SDK installation.",
        }

    # Download to an isolated temp file, verify SHA-256 before passing to `swift sdk install`
    tmp_dir = Path(tempfile.mkdtemp(prefix="usr_sdk_dl_"))
    archive_name = Path(url.split("?", 1)[0]).name or "sdk.artifactbundle.tar.gz"
    local_archive = tmp_dir / archive_name
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "USR-Swift-Runtime/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp, open(local_archive, "wb") as out:
            shutil.copyfileobj(resp, out)

        verified, actual_sha = verify_sha256(local_archive, expected_checksum)
        if not verified:
            return {
                "ok": False,
                "sdk": sdk_id_or_url,
                "error": (
                    f"SHA-256 checksum mismatch! Expected {expected_checksum}, got {actual_sha}. "
                    "Installation aborted to protect toolchain integrity."
                ),
                "expected_checksum": expected_checksum,
                "actual_checksum": actual_sha,
            }

        res = run_command_safe(
            [toolchain.path, "sdk", "install", str(local_archive), "--checksum", expected_checksum],
            timeout=240.0,
        )
        return {
            "ok": bool(res["ok"]),
            "sdk": sdk_id_or_url,
            "verified_sha256": actual_sha,
            "exit_code": res["exit_code"],
            "stdout": res["stdout"],
            "stderr": res["stderr"],
            "error": None if res["ok"] else (str(res["stderr"]).strip() or str(res["stdout"]).strip()),
        }
    except (urllib.error.URLError, OSError, SecurityValidationError) as exc:
        return {"ok": False, "sdk": sdk_id_or_url, "error": f"SDK download/verification failed: {exc}"}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
