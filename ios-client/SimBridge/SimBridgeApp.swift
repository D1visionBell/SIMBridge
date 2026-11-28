import SwiftUI

@main
struct SimBridgeApp: App {
    @StateObject private var gateway = GatewayClient()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(gateway)
        }
    }
}
