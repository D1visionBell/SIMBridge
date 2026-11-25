import Foundation
import Combine

@MainActor
final class GatewayClient: ObservableObject {
    @Published var isConnected = false
    @Published var status = "Disconnected"
    @Published var messages: [BridgeMessage] = []
    @Published var sims: [SimInfo] = []
    @Published var callState = "—"

    init() {
        messages = IOSMessageStore.load()
    }

    private var task: URLSessionWebSocketTask?
    private var session: URLSession?
    private var pairingToken = ""
    private var authenticationRequested = false
    private var requestCallbacks: [String: (Bool, String)] = [:]

    func connect(host: String, token: String) {
        disconnect()
        let cleanedHost = host.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let url = URL(string: "ws://\(cleanedHost):8765") else {
            status = "Invalid Android host/IP"
            return
        }
        pairingToken = token.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !pairingToken.isEmpty else {
            status = "Pairing token is empty"
            return
        }
        authenticationRequested = false
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 15
        let newSession = URLSession(configuration: config)
        session = newSession
        let socket = newSession.webSocketTask(with: url)
        task = socket
        status = "Connecting to Android Gateway…"
        socket.resume()
        // Wait for the server's PAIRING_REQUIRED frame before sending AUTH.
        // This avoids racing an authentication frame ahead of WebSocket establishment.
        Task { await receiveLoop() }
    }

    func disconnect() {
        task?.cancel(with: .goingAway, reason: nil)
        task = nil
        session?.invalidateAndCancel()
        session = nil
        isConnected = false
        authenticationRequested = false
        status = "Disconnected"
    }

    func sendSMS(to: String, body: String, subscriptionId: Int) {
        let requestId = UUID().uuidString
        sendRaw([
            "type": "SMS_SEND_REQUEST",
            "requestId": requestId,
            "subscriptionId": subscriptionId,
            "to": to,
            "body": body
        ])
        status = "SMS request queued locally"
    }

    private func sendRaw(_ object: [String: Any]) {
        guard let task else { return }
        do {
            let data = try JSONSerialization.data(withJSONObject: object)
            let text = String(decoding: data, as: UTF8.self)
            task.send(.string(text)) { [weak self] error in
                guard let error else { return }
                Task { @MainActor in self?.status = "Send failed: \(error.localizedDescription)" }
            }
        } catch {
            status = "JSON encode error: \(error.localizedDescription)"
        }
    }

    private func receiveLoop() async {
        guard let task else { return }
        while !Task.isCancelled {
            do {
                let result = try await task.receive()
                switch result {
                case .string(let text): handle(text)
                case .data(let data): handle(String(decoding: data, as: UTF8.self))
                @unknown default: break
                }
            } catch {
                isConnected = false
                status = "Connection closed: \(error.localizedDescription)"
                return
            }
        }
    }

    private func handle(_ text: String) {
        guard let data = text.data(using: .utf8),
              let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let type = root["type"] as? String else { return }

        switch type {
        case "PAIRING_REQUIRED":
            guard !authenticationRequested else { return }
            authenticationRequested = true
            status = "Gateway found; authenticating…"
            sendRaw(["type": "AUTH", "token": pairingToken])
        case "AUTH_OK":
            isConnected = true
            status = "Connected to Android Gateway"
            sendRaw(["type": "SIM_LIST_REQUEST"])
        case "SIM_LIST":
            let rows = root["sims"] as? [[String: Any]] ?? []
            sims = rows.compactMap { row in
                guard let sub = row["subscriptionId"] as? Int,
                      let slot = row["slotIndex"] as? Int else { return nil }
                return SimInfo(subscriptionId: sub, slotIndex: slot,
                               displayName: row["displayName"] as? String ?? "SIM \(slot + 1)",
                               carrierName: row["carrierName"] as? String ?? "")
            }.sorted { $0.slotIndex < $1.slotIndex }
        case "SMS_RECEIVED", "SMS_MESSAGE":
            if let row = root["message"] as? [String: Any], let message = decodeMessage(row) { upsert(message) }
        case "SYNC_MESSAGES":
            let rows = root["messages"] as? [[String: Any]] ?? []
            rows.compactMap(decodeMessage).forEach(upsert)
        case "SMS_SEND_RESULT":
            let result = root["status"] as? String ?? "UNKNOWN"
            let requestId = root["requestId"] as? String ?? ""
            if let index = messages.firstIndex(where: { $0.id == requestId }) {
                let old = messages[index]
                messages[index] = BridgeMessage(id: old.id, direction: old.direction, address: old.address,
                                                body: old.body, subscriptionId: old.subscriptionId,
                                                timestamp: old.timestamp, status: result)
                IOSMessageStore.save(messages)
            }
            status = "SMS send: \(result)"
        case "CALL_STATE_CHANGED":
            callState = root["state"] as? String ?? "—"
        case "ERROR":
            status = root["message"] as? String ?? "Gateway error"
        default:
            break
        }
    }

    private func decodeMessage(_ row: [String: Any]) -> BridgeMessage? {
        guard let id = row["id"] as? String,
              let address = row["address"] as? String,
              let body = row["body"] as? String,
              let timestamp = row["timestamp"] as? Double else { return nil }
        return BridgeMessage(id: id,
                             direction: row["direction"] as? String ?? "INCOMING",
                             address: address,
                             body: body,
                             subscriptionId: row["subscriptionId"] as? Int ?? -1,
                             timestamp: timestamp,
                             status: row["status"] as? String ?? "UNKNOWN")
    }

    private func upsert(_ message: BridgeMessage) {
        if let index = messages.firstIndex(where: { $0.id == message.id }) {
            messages[index] = message
        } else {
            messages.append(message)
        }
        messages.sort { $0.timestamp > $1.timestamp }
        IOSMessageStore.save(messages)
    }
}
