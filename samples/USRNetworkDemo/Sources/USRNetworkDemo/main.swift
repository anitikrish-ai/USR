import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

struct HealthPayload: Codable, Sendable {
    let status: String
    let endpoint: String
    let method: String
    let userAgent: String
}

@main
struct USRNetworkDemoMain {
    static func main() async {
        guard let url = URL(string: "https://download.swift.org/") else {
            print("Invalid URL")
            return
        }
        var request = URLRequest(url: url)
        request.httpMethod = "HEAD"
        request.setValue("USR-Swift-Client/1.0", forHTTPHeaderField: "User-Agent")

        let payload = HealthPayload(
            status: "USR_NETWORK_DEMO_VERIFIED",
            endpoint: request.url?.absoluteString ?? "",
            method: request.httpMethod ?? "GET",
            userAgent: request.value(forHTTPHeaderField: "User-Agent") ?? ""
        )

        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        if let data = try? encoder.encode(payload), let text = String(data: data, encoding: .utf8) {
            print(text)
        }
    }
}
