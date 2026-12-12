import Foundation
import SwiftUI
import UIKit
import Combine
import CoreData
import Darwin

@objc final class LegacySessionController: NSObject {
    var cancellables = Set<AnyCancellable>()
    let session = URLSession.shared
    let defaults = UserDefaults.standard
}

struct LegacyDashboardView: View {
    var body: some View {
        Text("Apple-Only UI Fixture")
    }
}
