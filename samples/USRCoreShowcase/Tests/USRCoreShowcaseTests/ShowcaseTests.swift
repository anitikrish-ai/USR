import Foundation
import XCTest
import USRPlatformKit

final class ShowcaseTests: XCTestCase {
    func testPlatformKitIntegration() {
        let info = USRPlatformDescriptor.current()
        XCTAssertFalse(info.osFamily.isEmpty)
        XCTAssertEqual(usrPlatformChecksum(7, 3), 220)
    }

    func testAsyncConcurrencyPrimitive() async {
        actor Counter {
            var value = 0
            func inc() { value += 1 }
        }
        let c = Counter()
        await c.inc()
        await c.inc()
        let v = await c.value
        XCTAssertEqual(v, 2)
    }
}
