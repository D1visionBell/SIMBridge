import Foundation

struct BridgeMessage: Identifiable, Codable, Hashable {
    let id: String
    let direction: String
    let address: String
    let body: String
    let subscriptionId: Int
    let timestamp: Double
    let status: String

    var date: Date { Date(timeIntervalSince1970: timestamp / 1000.0) }
}

struct SimInfo: Identifiable, Hashable {
    let subscriptionId: Int
    let slotIndex: Int
    let displayName: String
    let carrierName: String
    var id: Int { subscriptionId }
}

struct BridgeContact: Identifiable, Hashable {
    let id: String
    let name: String
    let phone: String
    let label: String
}
