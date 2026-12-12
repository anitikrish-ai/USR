import Foundation

public struct USRPlatformDescriptor: Codable, Sendable, Equatable {
    public let osFamily: String
    public let libcFamily: String
    public let architecture: String
    public let osVersion: String
    public let processorCount: Int

    public static func current() -> USRPlatformDescriptor {
        #if os(Linux)
        let osName = "Linux"
        #elseif os(macOS)
        let osName = "macOS"
        #elseif os(iOS)
        let osName = "iOS"
        #elseif os(Windows)
        let osName = "Windows"
        #elseif os(Android)
        let osName = "Android"
        #elseif os(WASI)
        let osName = "WASI"
        #else
        let osName = "Unknown"
        #endif

        #if canImport(Darwin)
        let libc = "Darwin"
        #elseif canImport(Glibc)
        let libc = "glibc"
        #elseif canImport(Musl)
        let libc = "musl"
        #elseif canImport(Android)
        let libc = "bionic"
        #elseif canImport(WinSDK)
        let libc = "ucrt"
        #elseif canImport(WASILibc)
        let libc = "wasi-libc"
        #else
        let libc = "unknown"
        #endif

        #if arch(x86_64)
        let arch = "x86_64"
        #elseif arch(arm64)
        let arch = "aarch64"
        #elseif arch(arm)
        let arch = "armv7"
        #elseif arch(wasm32)
        let arch = "wasm32"
        #else
        let arch = "unknown"
        #endif

        return USRPlatformDescriptor(
            osFamily: osName,
            libcFamily: libc,
            architecture: arch,
            osVersion: ProcessInfo.processInfo.operatingSystemVersionString,
            processorCount: ProcessInfo.processInfo.processorCount
        )
    }
}

public enum USRFileError: Error, Equatable {
    case encodingFailed
    case decodingFailed
}

public struct USRFileStore: Sendable {
    public init() {}

    public func writeUTF8(_ content: String, to path: URL) throws {
        guard let data = content.data(using: .utf8) else {
            throw USRFileError.encodingFailed
        }
        try data.write(to: path, options: [.atomic])
    }

    public func readUTF8(from path: URL) throws -> String {
        let data = try Data(contentsOf: path)
        guard let text = String(data: data, encoding: .utf8) else {
            throw USRFileError.decodingFailed
        }
        return text
    }
}

/// C-ABI export usable by Android JNI (via C/Kotlin bridge), Windows FFI, and Python ctypes.
@_cdecl("usr_platform_checksum")
public func usrPlatformChecksum(_ a: Int32, _ b: Int32) -> Int32 {
    return (a &* 31) &+ b
}
