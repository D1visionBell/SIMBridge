import Foundation
import Combine

@MainActor
final class GatewayClient: ObservableObject {
    @Published private(set) var isConnected = false
    @Published private(set) var isConnecting = false
    @Published var status = "Disconnected"
    @Published var messages: [BridgeMessage] = []
    @Published var sims: [SimInfo] = []
    @Published var callState = "—"
    @Published var diagnostics: [String] = []

    init() {
        messages = IOSMessageStore.load()
    }

    private var task: URLSessionWebSocketTask?
    private var session: URLSession?
    private var pairingToken = ""
    private var authenticationRequested = false
    private var activeConnectionID: UUID?

    func connect(host: String, token: String) {
        // Replacing an old socket must never go through the user-facing Disconnect path.
        cleanupForReconnect()
        diagnostics.removeAll()
        record("BUILD MARKER: SIMBridge connection-state-fix 0.1.7")

        let cleanedHost = host.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !cleanedHost.isEmpty,
              let url = URL(string: "ws://\(cleanedHost):8765"),
              url.host != nil else {
            status = "Invalid Android host/IP"
            record("URL rejected: host=\(cleanedHost)")
            return
        }

        pairingToken = token.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !pairingToken.isEmpty else {
            status = "Pairing token is empty"
            record("Connect aborted: pairing token is empty")
            return
        }

        let connectionID = UUID()
        activeConnectionID = connectionID
        authenticationRequested = false
        isConnected = false
        isConnecting = true

        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 20
        config.timeoutIntervalForResource = 60
        let newSession = URLSession(configuration: config)
        session = newSession

        let socket = newSession.webSocketTask(with: url)
        task = socket
        status = "Connecting to Android Gateway…"
        record("STATUS Disconnected -> Connecting to Android Gateway…")
        record("CONNECT start host=\(cleanedHost) port=8765 id=\(shortID(connectionID))")
        socket.resume()
        record("WebSocket task resumed state=\(socket.state.rawValue)")
        Task { await receiveLoop(socket: socket, connectionID: connectionID) }
    }

    /// Called only by the explicit Disconnect button after authentication.
    func disconnect() {
        closeConnection(reason: "disconnect-button", finalStatus: "Disconnected")
    }

    /// Cancels an in-progress handshake; kept separate from Disconnect.
    func cancelConnection() {
        guard isConnecting else { return }
        closeConnection(reason: "cancel-button", finalStatus: "Connection attempt cancelled")
    }

    private func cleanupForReconnect() {
        if let oldTask = task {
            record("RECONNECT cleanup oldTaskState=\(oldTask.state.rawValue)")
            oldTask.cancel(with: .goingAway, reason: nil)
        }
        activeConnectionID = nil
        task = nil
        session?.invalidateAndCancel()
        session = nil
        isConnected = false
        isConnecting = false
        authenticationRequested = false
    }

    private func closeConnection(reason: String, finalStatus: String) {
        guard task != nil || session != nil || isConnecting || isConnected else {
            record("CLOSE ignored reason=\(reason): no active connection")
            return
        }
        let oldTask = task
        let caller = Thread.callStackSymbols.prefix(8).joined(separator: " | ")
        record("CLOSE requested reason=\(reason) state=\(oldTask?.state.rawValue ?? -1) closeCode=\(oldTask?.closeCode.rawValue ?? -1)")
        record("CLOSE caller stack: \(caller)")
        oldTask?.cancel(with: .goingAway, reason: nil)
        activeConnectionID = nil
        task = nil
        session?.invalidateAndCancel()
        session = nil
        isConnected = false
        isConnecting = false
        authenticationRequested = false
        status = finalStatus
        record("STATUS -> \(finalStatus)")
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
        guard let socket = task, let connectionID = activeConnectionID else {
            record("SEND skipped: no active WebSocket task")
            return
        }
        let frameType = object["type"] as? String ?? "UNKNOWN"
        do {
            let data = try JSONSerialization.data(withJSONObject: object)
            let text = String(decoding: data, as: UTF8.self)
            record("SEND begin type=\(frameType) state=\(socket.state.rawValue) closeCode=\(socket.closeCode.rawValue)")
            socket.send(.string(text)) { [weak self, weak socket] error in
                Task { @MainActor in
                    guard let self, self.activeConnectionID == connectionID else { return }
                    guard let error else {
                        self.record("SEND success type=\(frameType)")
                        return
                    }
                    let nsError = error as NSError
                    let currentSocket = socket
                    let closeReason = currentSocket?.closeReason.flatMap { String(data: $0, encoding: .utf8) } ?? ""
                    let detail = "SEND failed type=\(frameType) domain=\(nsError.domain) code=\(nsError.code) desc=\(nsError.localizedDescription) taskState=\(currentSocket?.state.rawValue ?? -1) closeCode=\(currentSocket?.closeCode.rawValue ?? -1) closeReason=\(closeReason)"
                    self.record(detail)
                    self.status = "Send failed: \(nsError.localizedDescription) [\(nsError.domain):\(nsError.code)]"
                }
            }
        } catch {
            let nsError = error as NSError
            record("JSON encode failed domain=\(nsError.domain) code=\(nsError.code) desc=\(nsError.localizedDescription)")
            status = "JSON encode error: \(error.localizedDescription)"
        }
    }

    private func receiveLoop(socket: URLSessionWebSocketTask, connectionID: UUID) async {
        record("RECEIVE loop started id=\(shortID(connectionID))")
        while !Task.isCancelled && activeConnectionID == connectionID {
            do {
                let result = try await socket.receive()
                guard activeConnectionID == connectionID else { return }
                switch result {
                case .string(let text):
                    record("RECEIVE text bytes=\(text.utf8.count)")
                    handle(text)
                case .data(let data):
                    record("RECEIVE data bytes=\(data.count)")
                    handle(String(decoding: data, as: UTF8.self))
                @unknown default:
                    record("RECEIVE unknown frame type")
                }
            } catch {
                guard activeConnectionID == connectionID else { return }
                let nsError = error as NSError
                let closeReason = socket.closeReason.flatMap { String(data: $0, encoding: .utf8) } ?? ""
                record("RECEIVE failed domain=\(nsError.domain) code=\(nsError.code) desc=\(nsError.localizedDescription) taskState=\(socket.state.rawValue) closeCode=\(socket.closeCode.rawValue) closeReason=\(closeReason)")
                isConnected = false
                isConnecting = false
                status = "Connection closed: \(nsError.localizedDescription) [\(nsError.domain):\(nsError.code)]"
                record("STATUS -> \(status)")
                return
            }
        }
        record("RECEIVE loop ended id=\(shortID(connectionID))")
    }

    private func handle(_ text: String) {
        guard let data = text.data(using: .utf8),
              let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let type = root["type"] as? String else {
            record("PROTOCOL invalid JSON/frame")
            return
        }
        record("PROTOCOL received type=\(type)")

        switch type {
        case "PAIRING_REQUIRED":
            guard !authenticationRequested else {
                record("AUTH ignored: already requested")
                return
            }
            authenticationRequested = true
            status = "Gateway found; authenticating…"
            record("AUTH requested tokenLength=\(pairingToken.count) (token not logged)")
            sendRaw(["type": "AUTH", "token": pairingToken])
        case "AUTH_OK":
            isConnected = true
            isConnecting = false
            status = "Connected to Android Gateway"
            record("STATUS -> Connected to Android Gateway")
            record("AUTH accepted by Android")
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
            record("SIM_LIST parsed count=\(sims.count)")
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
            let message = root["message"] as? String ?? "Gateway error"
            record("GATEWAY ERROR: \(message)")
            status = message
        default:
            record("PROTOCOL unhandled type=\(type)")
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

    private func record(_ message: String) {
        let timestamp = ISO8601DateFormatter().string(from: Date())
        diagnostics.append("\(timestamp)  \(message)")
        if diagnostics.count > 40 { diagnostics.removeFirst(diagnostics.count - 40) }
    }

    private func shortID(_ id: UUID) -> String {
        String(id.uuidString.prefix(8))
    }
}
