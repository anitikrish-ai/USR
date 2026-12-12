# USR Compatibility & Validation Matrix

USR strictly distinguishes between **static compatibility**, **planned builds**, **compiled binaries**, **executed binaries**, and **verified runs**. Untested platforms are never marked `SUPPORTED` or `VERIFIED`.

## Target Platform Verification Status (Current Debian 12 x86_64 Host)

| Target | Architectures | Host Validation Level | Status | Notes / Requirements |
| --- | --- | --- | --- | --- |
| **Linux (glibc)** | `x86_64`, `aarch64` | **Level 5: `VERIFIED`** (`x86_64`) | `SUPPORTED` | Compiled, linked, executed, and verified with Swift 6.0.3 (`USRCoreShowcase`, `USRNetworkDemo`, `USRPlatformKit`, `usr init` apps) |
| **Linux Static (musl)** | `x86_64`, `aarch64` | `BUILD_PLANNED` | `NOT_VERIFIED` | Requires `usr sdk install swift-6.0.3-static-linux` |
| **Android** | `aarch64`, `x86_64`, `armv7` | `BUILD_PLANNED` | `NOT_VERIFIED` | Requires Android NDK r27d+ (`ANDROID_NDK_HOME`) + `swiftlang/swift-android-sdk` bundle; UI bridged to native Kotlin/Jetpack Compose via `@_cdecl` / `swift-java` |
| **Windows** | `x86_64`, `aarch64` | `BUILD_PLANNED` | `NOT_VERIFIED` | Requires Windows host + official Swift Windows toolchain + MSVC / WinSDK |
| **macOS** | `arm64`, `x86_64` | `BUILD_PLANNED` | `UNSUPPORTED` (on Linux host) | Requires macOS + Xcode + licensed Apple SDKs |
| **iOS / iPadOS** | `arm64` | `BUILD_PLANNED` | `UNSUPPORTED` (on Linux host) | Requires macOS + Xcode + licensed iPhoneOS SDK |
| **WebAssembly (WASI)** | `wasm32` | `BUILD_PLANNED` | `NOT_VERIFIED` | Requires official Swift Wasm SDK bundle + WASI runtime (`wasmtime`/`wasmer`/`wasmkit`) |

## Framework & Language Portability Matrix

| Module / Capability | Linux | Linux Static | Android | Windows | macOS / iOS / iPadOS | WebAssembly (WASI) |
| --- | --- | --- | --- | --- | --- | --- |
| Swift Standard Library | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` |
| Swift Concurrency (`async`/`await`, `actor`) | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `PARTIALLY_SUPPORTED` |
| `FoundationEssentials` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` |
| `Foundation` | `SUPPORTED` | `SUPPORTED` | `PARTIALLY_SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `PARTIALLY_SUPPORTED` |
| `FoundationNetworking` | `SUPPORTED` | `PARTIALLY_SUPPORTED` | `PARTIALLY_SUPPORTED` | `SUPPORTED` | `REQUIRES_ADAPTER` | `UNSUPPORTED` |
| `USRPlatformKit` (File/OS/`@_cdecl`) | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `SUPPORTED` | `PARTIALLY_SUPPORTED` |
| `Darwin` / `Glibc` / `WinSDK` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` | `REQUIRES_ADAPTER` |
| `SwiftUI` / `UIKit` / `AppKit` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `SUPPORTED` | `UNSUPPORTED` |
| `Combine` / `CoreData` / `CloudKit` / `Metal` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `SUPPORTED` | `UNSUPPORTED` |
| `ObjectiveC` / `@objc` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `UNSUPPORTED` | `SUPPORTED` | `UNSUPPORTED` |
