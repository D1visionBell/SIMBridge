import Foundation
import Combine
import Security
import CryptoKit
@preconcurrency import CallKit
import AVFAudio
#if canImport(UIKit)
import UIKit
#endif

@MainActor
final class GatewayClient: NSObject, ObservableObject, @preconcurrency CXProviderDelegate {
    @Published private(set) var isConnected = false
    @Published private(set) var isConnecting = false
    @Published var status = "Disconnected"
    @Published var messages: [BridgeMessage] = []
    @Published var sims: [SimInfo] = []
    @Published private(set) var contacts: [BridgeContact] = []
    @Published private(set) var contactsSyncStatus = "مخاطبین هنوز همگام‌سازی نشده‌اند"
    private var activeContactsSyncID = ""
    private var expectedContactBatches = 0
    private var contactBatches: [Int: [[String: Any]]] = [:]
    @Published var callState = "—"
    @Published private(set) var callNumber = ""
    @Published private(set) var callSlotIndex: Int?
    @Published var callControlStatus = "کنترل تماس آماده است"
    var callControlSender: ((String, String) -> Bool)?
    private var callProvider: CXProvider?
    private let callController = CXCallController()
    private var currentCallUUID: UUID?
    private var callKitTestUUID: UUID?
    private var callAnswerRequested = false
    private var pendingCallActions: [String: CXCallAction] = [:]
    var callContactName: String? {
        guard !callNumber.isEmpty else { return nil }
        let digits = callNumber.filter(\.isNumber)
        guard digits.count >= 7 else { return nil }
        return contacts.first(where: {
            let candidate = $0.phone.filter(\.isNumber)
            return candidate == digits || (candidate.count >= 7 && digits.suffix(7) == candidate.suffix(7))
        })?.name
    }
    @Published var diagnostics: [String] = []
    @Published private(set) var savedHost = ""
    @Published private(set) var savedToken = ""
    @Published private(set) var hasBLEPairingCredential = false
    @Published private(set) var reconnectEnabled = false

    override init() {
        super.init()
        configureCallKit()
        messages = IOSMessageStore.load()
        savedHost = keychainRead(account: "gateway-host") ?? ""
        savedToken = keychainRead(account: "gateway-token") ?? ""
        hasBLEPairingCredential = keychainRead(account: "ble-pairing-secret") != nil
        shouldAutoReconnect = UserDefaults.standard.bool(forKey: "simbridge.autoReconnect")
        reconnectEnabled = shouldAutoReconnect
        apnsObserver = NotificationCenter.default.addObserver(forName: .simBridgeAPNSTokenUpdated, object: nil, queue: .main) { [weak self] _ in
            Task { @MainActor in self?.registerAPNSTokenIfConnected() }
        }
    }

    private func configureCallKit() {
        let configuration = CXProviderConfiguration(localizedName: "SIMBridge")
        configuration.supportsVideo = false
        configuration.maximumCallGroups = 1
        configuration.maximumCallsPerCallGroup = 1
        configuration.supportedHandleTypes = [.phoneNumber, .generic]
        let provider = CXProvider(configuration: configuration)
        provider.setDelegate(self, queue: nil)
        callProvider = provider
        let backgroundModes = (Bundle.main.infoDictionary?["UIBackgroundModes"] as? [String] ?? []).joined(separator: ",")
        record("CALLKIT provider configured bundleID=\(Bundle.main.bundleIdentifier ?? "unknown") backgroundModes=[\(backgroundModes)] video=false groups=1 callsPerGroup=1 handles=phoneNumber,generic")
    }

    /// Presents a local, synthetic CallKit incoming call. It does not contact Android.
    func runCallKitSelfTest() {
        guard let callProvider else {
            record("CALLKIT SELFTEST failed: provider is nil")
            callControlStatus = "CallKit provider آماده نیست"
            return
        }
        guard callKitTestUUID == nil else {
            record("CALLKIT SELFTEST skipped: test call already pending")
            callControlStatus = "تماس آزمایشی قبلی هنوز فعال است"
            return
        }
        guard currentCallUUID == nil && callState != "RINGING" && callState != "OFFHOOK" else {
            record("CALLKIT SELFTEST skipped: a real call is active or being reported")
            callControlStatus = "ابتدا تماس واقعی را پایان دهید"
            return
        }
        let uuid = UUID()
        callKitTestUUID = uuid
        let update = CXCallUpdate()
        update.remoteHandle = CXHandle(type: .generic, value: "SIMBridge Test Call")
        update.localizedCallerName = "SIMBridge Test"
        update.hasVideo = false
        let modes = (Bundle.main.infoDictionary?["UIBackgroundModes"] as? [String] ?? []).joined(separator: ",")
        #if canImport(UIKit)
        let appState = UIApplication.shared.applicationState.rawValue
        #else
        let appState = -1
        #endif
        record("CALLKIT SELFTEST started uuid=\(uuid.uuidString) bundleID=\(Bundle.main.bundleIdentifier ?? "unknown") backgroundModes=[\(modes)] appState=\(appState) handleType=generic")
        callProvider.reportNewIncomingCall(with: uuid, update: update) { [weak self] error in
            Task { @MainActor in
                guard let self else { return }
                if let error {
                    self.record("CALLKIT SELFTEST failed uuid=\(uuid.uuidString) \(self.describeCallKitError(error))")
                    if self.callKitTestUUID == uuid { self.callKitTestUUID = nil }
                    self.callControlStatus = "آزمایش CallKit ناموفق بود؛ گزارش را بررسی کنید"
                } else {
                    self.record("CALLKIT SELFTEST reported successfully uuid=\(uuid.uuidString)")
                    self.callControlStatus = "تماس آزمایشی CallKit گزارش شد؛ نمایش آیفون را بررسی کنید"
                }
            }
        }
    }

    private func describeCallKitError(_ error: Error) -> String {
        let nsError = error as NSError
        let details = nsError.userInfo
            .map { "\($0.key)=\(String(describing: $0.value))" }
            .sorted()
            .joined(separator: ";")
        let underlying: String
        if let value = nsError.userInfo[NSUnderlyingErrorKey] as? NSError {
            underlying = "\(value.domain)/\(value.code):\(value.localizedDescription)"
        } else {
            underlying = "none"
        }
        return "domain=\(nsError.domain) code=\(nsError.code) description=\(nsError.localizedDescription) userInfo={\(details)} underlying={\(underlying)}"
    }

    private func reportIncomingCall() {
        guard let callProvider else {
            record("CALLKIT incoming report skipped: provider is nil")
            return
        }
        guard currentCallUUID == nil else {
            record("CALLKIT incoming report skipped: call already tracked uuid=\(currentCallUUID!.uuidString)")
            return
        }
        callAnswerRequested = false
        let uuid = UUID()
        currentCallUUID = uuid
        let value = callNumber.isEmpty ? "شماره ناشناس" : callNumber
        let handleType: CXHandle.HandleType = callNumber.isEmpty ? .generic : .phoneNumber
        let update = CXCallUpdate()
        update.remoteHandle = CXHandle(type: handleType, value: value)
        update.localizedCallerName = callContactName
        update.hasVideo = false
        let handleTypeLabel = callNumber.isEmpty ? "generic" : "phoneNumber"
        let modes = (Bundle.main.infoDictionary?["UIBackgroundModes"] as? [String] ?? []).joined(separator: ",")
        #if canImport(UIKit)
        let appState = UIApplication.shared.applicationState.rawValue
        #else
        let appState = -1
        #endif
        record("CALLKIT incoming report started uuid=\(uuid.uuidString) handleType=\(handleTypeLabel) numberPresent=\(!callNumber.isEmpty) contactNamePresent=\(callContactName != nil) bundleID=\(Bundle.main.bundleIdentifier ?? "unknown") backgroundModes=[\(modes)] appState=\(appState)")
        callProvider.reportNewIncomingCall(with: uuid, update: update) { [weak self] error in
            Task { @MainActor in
                guard let self else { return }
                if let error {
                    self.record("CALLKIT incoming report failed \(self.describeCallKitError(error))")
                    if self.currentCallUUID == uuid { self.currentCallUUID = nil }
                } else {
                    self.record("CALLKIT incoming call reported uuid=\(uuid.uuidString)")
                }
            }
        }
    }

    func requestCallControl(_ action: String) {
        guard let uuid = currentCallUUID else {
            let requestID = UUID().uuidString
            guard let sender = callControlSender, sender(action, requestID) else {
                callControlStatus = "فرمان ارسال نشد؛ اتصال BLE را بررسی کنید"
                record("CALL_CONTROL direct fallback failed action=\(action)")
                return
            }
            callControlStatus = "فرمان \(action) ارسال شد؛ در انتظار تأیید Android…"
            record("CALL_CONTROL direct fallback sent action=\(action) requestId=\(requestID)")
            return
        }
        let callAction: CXCallAction
        switch action {
        case "ANSWER": callAction = CXAnswerCallAction(call: uuid)
        case "DECLINE", "HANGUP": callAction = CXEndCallAction(call: uuid)
        default:
            callControlStatus = "فرمان تماس ناشناخته است"
            return
        }
        callController.request(CXTransaction(action: callAction)) { [weak self] error in
            Task { @MainActor in
                guard let self else { return }
                if let error {
                    self.callControlStatus = "ثبت فرمان تماس در iOS ناموفق بود: \(error.localizedDescription)"
                    self.record("CALL_CONTROL CallKit transaction failed: \(error.localizedDescription)")
                } else {
                    self.record("CALL_CONTROL CallKit transaction submitted action=\(action)")
                }
            }
        }
        callControlStatus = "درخواست \(action) به CallKit ارسال شد…"
    }

    private func submitCallKitAction(_ action: CXCallAction, command: String) {
        if command == "ANSWER" { callAnswerRequested = true }
        let requestID = UUID().uuidString
        guard let sender = callControlSender, sender(command, requestID) else {
            action.fail()
            callControlStatus = "فرمان \(command) ارسال نشد؛ اتصال امن BLE در دسترس نیست"
            record("CALLKIT action failed before send command=\(command)")
            return
        }
        pendingCallActions[requestID] = action
        callControlStatus = "فرمان \(command) ارسال شد؛ در انتظار تأیید Android…"
        record("CALLKIT action sent command=\(command) requestId=\(requestID)")
    }

    func providerDidReset(_ provider: CXProvider) {
        record("CALLKIT providerDidReset callback received")
        pendingCallActions.values.forEach { $0.fail() }
        pendingCallActions.removeAll()
        currentCallUUID = nil
        callKitTestUUID = nil
        callAnswerRequested = false
        callState = "—"
        callNumber = ""
        callSlotIndex = nil
        record("CALLKIT provider reset")
    }

    func provider(_ provider: CXProvider, perform action: CXAnswerCallAction) {
        record("CALLKIT answer action received uuid=\(action.callUUID.uuidString)")
        if callKitTestUUID == action.callUUID {
            action.fulfill()
            provider.reportCall(with: action.callUUID, endedAt: Date(), reason: .remoteEnded)
            callKitTestUUID = nil
            record("CALLKIT SELFTEST answered locally; no Android command sent")
            return
        }
        submitCallKitAction(action, command: "ANSWER")
    }

    func provider(_ provider: CXProvider, perform action: CXEndCallAction) {
        record("CALLKIT end action received uuid=\(action.callUUID.uuidString) state=\(callState)")
        if callKitTestUUID == action.callUUID {
            action.fulfill()
            callKitTestUUID = nil
            record("CALLKIT SELFTEST ended locally; no Android command sent")
            return
        }
        let command = (callState == "RINGING" && !callAnswerRequested) ? "DECLINE" : "HANGUP"
        submitCallKitAction(action, command: command)
    }

    func provider(_ provider: CXProvider, didActivate audioSession: AVAudioSession) {
        let inputs = audioSession.currentRoute.inputs.map { "\\($0.portType.rawValue):\\($0.portName)" }.joined(separator: ",")
        let outputs = audioSession.currentRoute.outputs.map { "\\($0.portType.rawValue):\\($0.portName)" }.joined(separator: ",")
        record("CALLKIT audio session activated category=\\(audioSession.category.rawValue) mode=\\(audioSession.mode.rawValue) sampleRate=\\(audioSession.sampleRate) ioBuffer=\\(audioSession.ioBufferDuration) inputs=[\\(inputs)] outputs=[\\(outputs)]")
        record("AUDIO_DIAG iOS CallKit session active; media bridge not yet connected")
    }

    func provider(_ provider: CXProvider, didDeactivate audioSession: AVAudioSession) {
        record("CALLKIT audio session deactivated")
    }

    private func registerAPNSTokenIfConnected() {
        guard isConnected,
              let deviceToken = UserDefaults.standard.string(forKey: "simbridge.apns.deviceToken"),
              !deviceToken.isEmpty else { return }
        sendRaw(["type": "APNS_REGISTER", "deviceToken": deviceToken])
        record("APNS device token forwarded to Android Gateway")
    }

    private var task: URLSessionWebSocketTask?
    private var session: URLSession?
    private var pairingToken = ""
    private var authenticationRequested = false
    private var activeConnectionID: UUID?
    private var shouldAutoReconnect = false
    private var sceneIsActive = true
    private var wasBackgrounded = false
    private var reconnectTask: Task<Void, Never>?
    private var reconnectAttempt = 0
    private var apnsObserver: NSObjectProtocol?

    func sceneDidChange(isActive: Bool, isBackground: Bool) {
        sceneIsActive = isActive
        if isBackground {
            wasBackgrounded = true
            record("LIFECYCLE inactive/background; socket left to iOS lifecycle")
            reconnectTask?.cancel()
            reconnectTask = nil
            return
        }
        guard isActive else { return }
        record("LIFECYCLE became active")
        guard shouldAutoReconnect else { return }
        if wasBackgrounded {
            wasBackgrounded = false
            record("LIFECYCLE foreground resume; refreshing WebSocket")
            connect(host: savedHost, token: savedToken, isAutomatic: true)
        } else if !isConnected && !isConnecting {
            scheduleReconnect()
        }
    }

    private func scheduleReconnect() {
        guard shouldAutoReconnect, sceneIsActive, reconnectTask == nil,
              !savedHost.isEmpty, (!savedToken.isEmpty || hasBLEPairingCredential) else { return }
        reconnectTask = Task { @MainActor [weak self] in
            guard let self else { return }
            var delay: UInt64 = 2
            while !Task.isCancelled && self.shouldAutoReconnect && self.sceneIsActive {
                try? await Task.sleep(nanoseconds: delay * 1_000_000_000)
                if Task.isCancelled || !self.shouldAutoReconnect || !self.sceneIsActive { break }
                if self.isConnected { break }
                if !self.isConnecting {
                    self.reconnectAttempt += 1
                    self.record("AUTO_RECONNECT attempt=\(self.reconnectAttempt) delay=\(delay)s")
                    self.connect(host: self.savedHost, token: self.savedToken, isAutomatic: true)
                }
                try? await Task.sleep(nanoseconds: 12_000_000_000)
                delay = min(delay * 2, 30)
            }
            self.reconnectTask = nil
        }
    }

    private func persistConnectionSettings(host: String, token: String) {
        savedHost = host
        savedToken = token
        _ = keychainWrite(value: host, account: "gateway-host")
        _ = keychainWrite(value: token, account: "gateway-token")
        UserDefaults.standard.set(true, forKey: "simbridge.autoReconnect")
        shouldAutoReconnect = true
        reconnectEnabled = true
    }

    func clearBLEPairingCredential() {
        let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
                                    kSecAttrService as String: "com.d1visionbell.simbridge",
                                    kSecAttrAccount as String: "ble-pairing-secret"]
        SecItemDelete(query as CFDictionary)
        hasBLEPairingCredential = false
        record("BLE pairing credential removed from Keychain")
    }

    func saveBLEPairingSecret(_ secret: Data) {
        guard secret.count == 32 else {
            record("BLE pairing secret rejected: invalid length")
            return
        }
        let encoded = secret.base64EncodedString()
        if keychainWrite(value: encoded, account: "ble-pairing-secret") {
            hasBLEPairingCredential = true
            record("BLE pairing credential stored in iOS Keychain")
        } else {
            record("BLE pairing credential could not be stored in Keychain")
        }
    }

    private func loadBLEPairingSecret() -> Data? {
        guard let encoded = keychainRead(account: "ble-pairing-secret"),
              let data = Data(base64Encoded: encoded), data.count == 32 else { return nil }
        return data
    }

    private func keychainRead(account: String) -> String? {
        let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
                                    kSecAttrService as String: "com.d1visionbell.simbridge",
                                    kSecAttrAccount as String: account,
                                    kSecReturnData as String: true,
                                    kSecMatchLimit as String: kSecMatchLimitOne]
        var result: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess,
              let data = result as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }

    @discardableResult private func keychainWrite(value: String, account: String) -> Bool {
        let key: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
                                  kSecAttrService as String: "com.d1visionbell.simbridge",
                                  kSecAttrAccount as String: account]
        let data = Data(value.utf8)
        let status = SecItemUpdate(key as CFDictionary, [kSecValueData as String: data] as CFDictionary)
        if status == errSecItemNotFound {
            var add = key
            add[kSecValueData as String] = data
            return SecItemAdd(add as CFDictionary, nil) == errSecSuccess
        }
        return status == errSecSuccess
    }

    func connect(host: String, token: String) { connect(host: host, token: token, isAutomatic: false) }

    private func connect(host: String, token: String, isAutomatic: Bool) {
        // Replacing an old socket must never go through the user-facing Disconnect path.
        cleanupForReconnect()
        if !isAutomatic { diagnostics.removeAll() }
        record("BUILD MARKER: SIMBridge 0.1.23 CallKit self-test + VoIP background-mode experiment")

        let cleanedHost = host.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !cleanedHost.isEmpty,
              let url = URL(string: "ws://\(cleanedHost):8765"),
              url.host != nil else {
            status = "Invalid Android host/IP"
            record("URL rejected: host=\(cleanedHost)")
            return
        }

        pairingToken = token.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !pairingToken.isEmpty || hasBLEPairingCredential else {
            status = "ابتدا QR را Pair کنید یا Token را وارد کنید"
            record("Connect aborted: no BLE credential or token")
            return
        }
        if !isAutomatic { persistConnectionSettings(host: cleanedHost, token: pairingToken) }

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
        shouldAutoReconnect = false
        reconnectEnabled = false
        UserDefaults.standard.set(false, forKey: "simbridge.autoReconnect")
        reconnectTask?.cancel()
        reconnectTask = nil
        closeConnection(reason: "disconnect-button", finalStatus: "Disconnected")
    }

    /// Cancels an in-progress handshake; kept separate from Disconnect.
    func cancelConnection() {
        guard isConnecting else { return }
        shouldAutoReconnect = false
        reconnectEnabled = false
        UserDefaults.standard.set(false, forKey: "simbridge.autoReconnect")
        reconnectTask?.cancel()
        reconnectTask = nil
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

    func receiveBLEMessage(_ object: [String: Any]) {
        guard JSONSerialization.isValidJSONObject(object),
              let data = try? JSONSerialization.data(withJSONObject: object) else { return }
        handle(String(decoding: data, as: UTF8.self))
        record("BLE application frame received type=\(object["type"] as? String ?? "UNKNOWN")")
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
                scheduleReconnect()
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
            if let challengeText = root["challenge"] as? String,
               let challenge = Self.decodeBase64URL(challengeText),
               let secret = loadBLEPairingSecret() {
                let message = Data("SIMBridge WS auth v1".utf8) + challenge
                let proof = Data(HMAC<SHA256>.authenticationCode(for: message, using: SymmetricKey(data: secret)))
                record("BLE challenge-response authentication requested (secret not logged)")
                sendRaw(["type": "BLE_AUTH", "proof": Self.encodeBase64URL(proof)])
            } else if !pairingToken.isEmpty {
                record("Legacy token authentication requested (token not logged)")
                sendRaw(["type": "AUTH", "token": pairingToken])
            } else {
                status = "Pairing BLE روی این آیفون ذخیره نشده؛ QR را دوباره اسکن کنید"
                record("AUTH unavailable: no BLE credential or token")
                closeConnection(reason: "missing-credential", finalStatus: status)
            }
        case "AUTH_OK":
            isConnected = true
            isConnecting = false
            status = "Connected to Android Gateway"
            record("STATUS -> Connected to Android Gateway")
            record("AUTH accepted by Android")
            reconnectAttempt = 0
            reconnectTask?.cancel()
            reconnectTask = nil
            registerAPNSTokenIfConnected()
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
        case "CONTACTS_SYNC":
            receiveContactsBatch(root)
        case "CONTACTS_SYNC_ERROR":
            contactsSyncStatus = root["message"] as? String ?? "همگام‌سازی مخاطبین ناموفق بود"
            record("CONTACTS sync error")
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
        case "APNS_REGISTERED":
            record("APNS device token accepted by Android Gateway")
        case "CALL_STATE_CHANGED":
            callState = root["state"] as? String ?? "—"
            callNumber = root["phoneNumber"] as? String ?? ""
            callSlotIndex = root["slotIndex"] as? Int
            if callState == "RINGING" {
                reportIncomingCall()
            } else if callState == "OFFHOOK" {
                callAnswerRequested = true
            } else if callState == "IDLE" {
                if let uuid = currentCallUUID {
                    callProvider?.reportCall(with: uuid, endedAt: Date(), reason: .remoteEnded)
                    record("CALLKIT call ended uuid=\(uuid.uuidString)")
                }
                currentCallUUID = nil
                callAnswerRequested = false
                callNumber = ""
                callSlotIndex = nil
            }
            record("CALL state=\(callState) slot=\(callSlotIndex.map { String($0 + 1) } ?? "?") numberPresent=\(!callNumber.isEmpty)")
        case "CALL_CONTROL_RESULT":
            let requestID = root["requestId"] as? String ?? ""
            let actionName = root["action"] as? String ?? "UNKNOWN"
            let success = root["success"] as? Bool ?? false
            let detail = root["detail"] as? String ?? "No detail from Android"
            if let pending = pendingCallActions.removeValue(forKey: requestID) {
                if success { pending.fulfill() } else { pending.fail() }
            }
            callControlStatus = success ? "فرمان \(actionName) توسط Android پذیرفته شد" : "فرمان \(actionName) ناموفق بود: \(detail)"
            record("CALL_CONTROL_RESULT action=\(actionName) success=\(success) detail=\(detail)")
        case "ERROR":
            let message = root["message"] as? String ?? "Gateway error"
            record("GATEWAY ERROR: \(message)")
            status = message
        default:
            record("PROTOCOL unhandled type=\(type)")
        }
    }

    private func receiveContactsBatch(_ root: [String: Any]) {
        let syncID = root["syncId"] as? String ?? ""
        let batchIndex = root["batchIndex"] as? Int ?? -1
        let batchCount = root["batchCount"] as? Int ?? 0
        let rows = root["contacts"] as? [[String: Any]] ?? []
        guard !syncID.isEmpty, batchIndex >= 0, batchCount > 0, batchCount <= 1000, batchIndex < batchCount else {
            contactsSyncStatus = "بسته مخاطبین نامعتبر بود"
            return
        }
        if activeContactsSyncID != syncID {
            activeContactsSyncID = syncID
            expectedContactBatches = batchCount
            contactBatches.removeAll()
            contactsSyncStatus = "در حال دریافت مخاطبین از اندروید…"
        }
        guard expectedContactBatches == batchCount else { return }
        contactBatches[batchIndex] = rows
        contactsSyncStatus = "دریافت بسته \(contactBatches.count) از \(expectedContactBatches)…"
        guard contactBatches.count == expectedContactBatches else { return }
        let allRows = (0..<expectedContactBatches).flatMap { contactBatches[$0] ?? [] }
        var seen = Set<String>()
        contacts = allRows.compactMap { row in
            guard let id = row["id"] as? String, let phone = row["phone"] as? String,
                  !id.isEmpty, !phone.isEmpty, seen.insert(id).inserted else { return nil }
            return BridgeContact(id: id, name: row["name"] as? String ?? phone,
                                 phone: phone, label: row["label"] as? String ?? "")
        }.sorted { $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending }
        contactsSyncStatus = "\(contacts.count) شماره مخاطب دریافت شد"
        record("CONTACTS sync complete count=\(contacts.count)")
        contactBatches.removeAll()
        expectedContactBatches = 0
        activeContactsSyncID = ""
    }

    private static func decodeBase64URL(_ value: String) -> Data? {
        var text = value.replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
        let remainder = text.count % 4
        if remainder != 0 { text += String(repeating: "=", count: 4 - remainder) }
        return Data(base64Encoded: text)
    }

    private static func encodeBase64URL(_ data: Data) -> String {
        data.base64EncodedString().replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_").replacingOccurrences(of: "=", with: "")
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
