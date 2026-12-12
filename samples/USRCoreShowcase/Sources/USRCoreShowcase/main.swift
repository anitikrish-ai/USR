import Foundation
import USRPlatformKit

// 1. Protocols & Generics
protocol Summarizable: Sendable {
    var summaryLabel: String { get }
}

struct MetricRecord<Value: Numeric & Sendable>: Summarizable {
    let key: String
    let value: Value
    var summaryLabel: String { "\(key)=\(value)" }
}

// 2. Classes & Error Handling
enum PipelineError: Error, Equatable {
    case negativeInput(Int)
    case emptyPayload
}

final class Accumulator {
    private(set) var total: Int = 0
    func add(_ value: Int) throws {
        guard value >= 0 else { throw PipelineError.negativeInput(value) }
        total += value
    }
}

// 3. Closures & Basic Functions
func transformAndSum(_ items: [Int], using transform: (Int) -> Int) -> Int {
    return items.map(transform).reduce(0, +)
}

// 4. Swift Concurrency: Actors & async/await
actor ConcurrentLedger {
    private var entries: [String] = []

    func append(_ entry: String) {
        entries.append(entry)
    }

    func count() -> Int {
        return entries.count
    }
}

struct ShowcaseSummary: Codable, Sendable {
    let status: String
    let platform: USRPlatformDescriptor
    let closureSum: Int
    let accumulatorTotal: Int
    let handledNegativeError: Bool
    let ledgerEntries: Int
    let fileRoundTripOK: Bool
    let cAbiChecksum: Int32
}

@main
struct USRCoreShowcaseMain {
    static func main() async {
        // Basic function + closure
        let closureSum = transformAndSum([1, 2, 3, 4, 5]) { $0 * $0 } // 55

        // Class + error handling
        let acc = Accumulator()
        var caughtNegative = false
        do {
            try acc.add(15)
            try acc.add(27)
            try acc.add(-1)
        } catch PipelineError.negativeInput {
            caughtNegative = true
        } catch {
            caughtNegative = false
        }

        // Generics + Protocol
        let metric = MetricRecord(key: "squares", value: closureSum)

        // Actor + structured async/await TaskGroup
        let ledger = ConcurrentLedger()
        await withTaskGroup(of: Void.self) { group in
            for idx in 1...4 {
                group.addTask {
                    await ledger.append("task-\(idx)-\(metric.summaryLabel)")
                }
            }
        }
        let ledgerCount = await ledger.count()

        // Foundation + File I/O via USRPlatformKit
        let store = USRFileStore()
        let tmpFile = FileManager.default.temporaryDirectory
            .appendingPathComponent("usr-showcase-\(UUID().uuidString).txt")
        var fileOK = false
        do {
            try store.writeUTF8("swift-portable-io", to: tmpFile)
            let readBack = try store.readUTF8(from: tmpFile)
            fileOK = (readBack == "swift-portable-io")
            try? FileManager.default.removeItem(at: tmpFile)
        } catch {
            fileOK = false
        }

        let summary = ShowcaseSummary(
            status: (closureSum == 55 && acc.total == 42 && caughtNegative && ledgerCount == 4 && fileOK)
                ? "USR_CORE_SHOWCASE_VERIFIED"
                : "USR_CORE_SHOWCASE_FAILED",
            platform: USRPlatformDescriptor.current(),
            closureSum: closureSum,
            accumulatorTotal: acc.total,
            handledNegativeError: caughtNegative,
            ledgerEntries: ledgerCount,
            fileRoundTripOK: fileOK,
            cAbiChecksum: usrPlatformChecksum(7, 3)
        )

        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        if let data = try? encoder.encode(summary), let json = String(data: data, encoding: .utf8) {
            print(json)
        }
    }
}
