// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "USRPlatformKit",
    products: [
        .library(name: "USRPlatformKit", targets: ["USRPlatformKit"])
    ],
    targets: [
        .target(name: "USRPlatformKit"),
        .testTarget(name: "USRPlatformKitTests", dependencies: ["USRPlatformKit"])
    ]
)
