import SwiftUI
import UIKit
import UserNotifications

@MainActor
final class SimBridgeAppDelegate: NSObject, UIApplicationDelegate, @preconcurrency UNUserNotificationCenterDelegate {
    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil) -> Bool {
        let center = UNUserNotificationCenter.current()
        center.delegate = self
        center.requestAuthorization(options: [.alert, .sound, .badge]) { granted, error in
            if let error {
                UserDefaults.standard.set("permission-error: \(error.localizedDescription)", forKey: "simbridge.apns.status")
                return
            }
            UserDefaults.standard.set(granted ? "permission-granted" : "permission-denied", forKey: "simbridge.apns.status")
            guard granted else { return }
            DispatchQueue.main.async { application.registerForRemoteNotifications() }
        }
        return true
    }

    func application(_ application: UIApplication, didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data) {
        let token = deviceToken.map { String(format: "%02x", $0) }.joined()
        UserDefaults.standard.set(token, forKey: "simbridge.apns.deviceToken")
        UserDefaults.standard.set("registered", forKey: "simbridge.apns.status")
        NotificationCenter.default.post(name: .simBridgeAPNSTokenUpdated, object: nil)
    }

    func application(_ application: UIApplication, didFailToRegisterForRemoteNotificationsWithError error: Error) {
        UserDefaults.standard.set("registration-failed: \(error.localizedDescription)", forKey: "simbridge.apns.status")
    }

    func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification, withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        completionHandler([.banner, .sound, .badge])
    }
}

extension Notification.Name {
    static let simBridgeAPNSTokenUpdated = Notification.Name("SIMBridgeAPNSTokenUpdated")
}

@main
struct SimBridgeApp: App {
    @UIApplicationDelegateAdaptor(SimBridgeAppDelegate.self) private var appDelegate
    @StateObject private var gateway = GatewayClient()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(gateway)
        }
    }
}
