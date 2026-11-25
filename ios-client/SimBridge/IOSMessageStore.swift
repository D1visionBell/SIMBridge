import Foundation

/// Small local-only store for the MVP. The file is protected by iOS Data Protection.
enum IOSMessageStore {
    private static var fileURL: URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        return base.appendingPathComponent("simbridge-messages.json")
    }

    static func load() -> [BridgeMessage] {
        guard let data = try? Data(contentsOf: fileURL) else { return [] }
        return (try? JSONDecoder().decode([BridgeMessage].self, from: data)) ?? []
    }

    static func save(_ messages: [BridgeMessage]) {
        guard let data = try? JSONEncoder().encode(messages) else { return }
        do {
            try data.write(to: fileURL, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        } catch {
            // Do not log message contents or phone numbers.
        }
    }
}
