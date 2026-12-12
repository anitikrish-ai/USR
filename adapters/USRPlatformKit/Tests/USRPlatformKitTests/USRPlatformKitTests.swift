import Foundation
import XCTest
@testable import USRPlatformKit

final class USRPlatformKitTests: XCTestCase {
    func testPlatformDescriptorIsPopulated() {
        let desc = USRPlatformDescriptor.current()
        XCTAssertFalse(desc.osFamily.isEmpty)
        XCTAssertFalse(desc.architecture.isEmpty)
        XCTAssertGreaterThanOrEqual(desc.processorCount, 1)
    }

    func testPortableFileStoreRoundTrip() throws {
        let store = USRFileStore()
        let tempURL = FileManager.default.temporaryDirectory
            .appendingPathComponent("usr-platformkit-\(UUID().uuidString).txt")
        defer { try? FileManager.default.removeItem(at: tempURL) }

        try store.writeUTF8("USR_PORTABLE_IO_OK", to: tempURL)
        let loaded = try store.readUTF8(from: tempURL)
        XCTAssertEqual(loaded, "USR_PORTABLE_IO_OK")
    }

    func testCAbiExport() {
        XCTAssertEqual(usrPlatformChecksum(10, 5), 315)
    }
}
