# USR v1.0.0 — Compatibility & Validation Matrix

USR strictly distinguishes between **actual verified platform support** (real binaries compiled, executed, and validated on a target) and **theoretical upstream compatibility** (what official Swift toolchains/SDKs document in principle and what USR's static Compatibility Engine checks).

Untested platforms are never marked `SUPPORTED` or `VERIFIED`.

---

## 1. Actual Verified Platform Support (USR v1.0.0 Release Evidence)

This table reflects **only** what has been genuinely compiled, executed, and verified for USR v1.0.0 on the Debian 12 `x86_64` verification host with official Swift `6.0.3`:

| Target | Architectures | Release Validation Level | Verified Status | Evidence / Host Requirements |
| --- | --- | --- | --- | --- |
| **Linux (Native glibc)** | `x86_64` | **Level 5: `VERIFIED`** | **`SUPPORTED` & `VERIFIED`** | Compiled, linked, executed, XCTest-verified (`USRPlatformKit`, `USRCoreShowcase`), packaged, and 5-profile benchmarked with Swift `6.0.3` |
| **Linux Static (musl)** | `x86_64`, `aarch64` | `BUILD_PLANNED` | `NOT_VERIFIED` | Requires `usr sdk install swift-6.0.3-static-linux`; cleanly refuses build until installed |
| **Android** | `aarch64`, `x86_64`, `armv7` | `BUILD_PLANNED` | `NOT_VERIFIED` | Requires Android NDK r27d+ (`ANDROID_NDK_HOME`) + official [Swift SDK for Android](https://www.swift.org/documentation/articles/swift-sdk-for-android-getting-started.html) |
| **Windows** | `x86_64`, `aarch64` | `BUILD_PLANNED` | `NOT_VERIFIED` | Requires Windows host + [Swift for Windows](https://www.swift.org/install/windows/) + MSVC / WinSDK |
| **macOS** | `arm64`, `x86_64` | `BUILD_PLANNED` | `NOT_VERIFIED` (`UNSUPPORTED` on Linux host) | Requires macOS host + [Xcode](https://developer.apple.com/xcode/) + licensed Apple SDKs |
| **iOS / iPadOS** | `arm64` | `BUILD_PLANNED` | `NOT_VERIFIED` (`UNSUPPORTED` on Linux host) | Requires macOS host + Xcode + licensed iPhoneOS SDK |
| **WebAssembly (WASI)** | `wasm32` | `BUILD_PLANNED` | **`NOT_VERIFIED`** | Explicitly `NOT_VERIFIED` until real `wasm32-unknown-wasi` compilation and WASI runtime execution (`wasmtime`/`wasmer`/`wasmkit`) are demonstrated |

---

## 2. Theoretical Upstream Portability (Static Analysis Reference Only)

The matrix below summarizes **theoretical upstream Swift language and framework portability** used by USR's static Compatibility Engine (`usr compatibility` / `usr analyze`). Except for the **Linux (`x86_64` glibc)** column, entries below are **not runtime-verified** in USR v1.0.0.

| Module / Capability | Linux (`x86_64` — **Verified**) | Linux Static *(Theoretical — `NOT_VERIFIED`)* | Android *(Theoretical — `NOT_VERIFIED`)* | Windows *(Theoretical — `NOT_VERIFIED`)* | macOS / iOS / iPadOS *(Theoretical — `NOT_VERIFIED`)* | WebAssembly / WASI *(Theoretical — `NOT_VERIFIED`)* |
| --- | --- | --- | --- | --- | --- | --- |
| Swift Standard Library | `SUPPORTED` (`VERIFIED`) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `NOT_VERIFIED` *(upstream WASI stdlib exists; unverified in USR)* |
| Swift Concurrency (`async`/`await`, `actor`) | `SUPPORTED` (`VERIFIED`) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `NOT_VERIFIED` *(partial upstream WASI threading)* |
| `FoundationEssentials` | `SUPPORTED` (`VERIFIED`) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `NOT_VERIFIED` |
| `Foundation` | `SUPPORTED` (`VERIFIED`) | `SUPPORTED` (theoretical) | `PARTIALLY_SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `NOT_VERIFIED` *(partial upstream WASI support)* |
| `FoundationNetworking` | `SUPPORTED` (`VERIFIED`) | `PARTIALLY_SUPPORTED` (theoretical) | `PARTIALLY_SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `REQUIRES_ADAPTER` | `UNSUPPORTED` / `NOT_VERIFIED` |
| `USRPlatformKit` (File/OS/`@_cdecl`) | `SUPPORTED` (`VERIFIED`) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `SUPPORTED` (theoretical) | `NOT_VERIFIED` |
| `Darwin` / `Glibc` / `WinSDK` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` / `NOT_VERIFIED` |
| `SwiftUI` / `UIKit` / `AppKit` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | Apple-only (`NOT_VERIFIED` here) | `UNSUPPORTED` |
| `Combine` / `CoreData` / `CloudKit` / `Metal` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | Apple-only (`NOT_VERIFIED` here) | `UNSUPPORTED` |
| `ObjectiveC` / `@objc` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | Apple-only (`NOT_VERIFIED` here) | `UNSUPPORTED` |
