// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "USRNetworkDemo",
    products: [
        .executable(name: "USRNetworkDemo", targets: ["USRNetworkDemo"])
    ],
    targets: [
        .executableTarget(name: "USRNetworkDemo")
    ]
)
