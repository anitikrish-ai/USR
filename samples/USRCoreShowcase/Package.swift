// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "USRCoreShowcase",
    products: [
        .executable(name: "USRCoreShowcase", targets: ["USRCoreShowcase"])
    ],
    dependencies: [
        .package(path: "../../adapters/USRPlatformKit")
    ],
    targets: [
        .executableTarget(
            name: "USRCoreShowcase",
            dependencies: [
                .product(name: "USRPlatformKit", package: "USRPlatformKit")
            ]
        ),
        .testTarget(
            name: "USRCoreShowcaseTests",
            dependencies: [
                .product(name: "USRPlatformKit", package: "USRPlatformKit")
            ]
        )
    ]
)
