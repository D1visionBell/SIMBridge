import Foundation
@preconcurrency import CoreBluetooth
import CryptoKit
import SwiftUI
import VisionKit
import AVFoundation

@MainActor
final class BLEPairingManager: NSObject, ObservableObject, @preconcurrency CBCentralManagerDelegate, @preconcurrency CBPeripheralDelegate {
    @Published var status = "آماده اسکن QR"
    @Published var isScanningQR = false
    @Published var isPaired = false
    @Published private(set) var pairedSecret: Data?
    @Published var scannedPayload: String?
    private var central: CBCentralManager!
    private var peripheral: CBPeripheral?
    private var offerCharacteristic: CBCharacteristic?
    private var peerKeyCharacteristic: CBCharacteristic?
    private var authCharacteristic: CBCharacteristic?
    private var statusCharacteristic: CBCharacteristic?
    private var serverProofCharacteristic: CBCharacteristic?
    private var expectedServerKey: Data?
    private var nonce: Data?
    private var privateKey: P256.KeyAgreement.PrivateKey?
    private var sessionKey: SymmetricKey?
    private var timeoutTask: Task<Void, Never>?

    static let service = CBUUID(string: "A2F10001-7D3A-4E91-9B12-6C8E5F204001")
    static let offer = CBUUID(string: "A2F10002-7D3A-4E91-9B12-6C8E5F204001")
    static let peerKey = CBUUID(string: "A2F10003-7D3A-4E91-9B12-6C8E5F204001")
    static let statusUUID = CBUUID(string: "A2F10004-7D3A-4E91-9B12-6C8E5F204001")
    static let auth = CBUUID(string: "A2F10005-7D3A-4E91-9B12-6C8E5F204001")
    static let serverProof = CBUUID(string: "A2F10006-7D3A-4E91-9B12-6C8E5F204001")

    override init() {
        super.init()
        central = CBCentralManager(delegate: self, queue: .main)
    }

    func beginScan(payload: String) {
        do {
            let parts = payload.split(separator: ":").map(String.init)
            guard parts.count == 4, parts[0] == "simbridgepair", parts[1] == "v1",
                  let serverDER = Self.decodeBase64URL(parts[2]),
                  let nonceData = Self.decodeBase64URL(parts[3]), nonceData.count == 16 else {
                status = "QR سیم‌بریج معتبر نیست"
                return
            }
            _ = try P256.KeyAgreement.PublicKey(derRepresentation: serverDER)
            expectedServerKey = serverDER
            nonce = nonceData
            scannedPayload = payload
            isPaired = false
            status = "QR معتبر است؛ در انتظار آماده‌شدن Bluetooth"
            timeoutTask?.cancel()
            timeoutTask = Task {
                try? await Task.sleep(for: .seconds(300))
                if !Task.isCancelled && !isPaired {
                    status = "مهلت Pairing تمام شد"
                    stop()
                }
            }
            if central.state == .poweredOn {
                central.scanForPeripherals(withServices: [Self.service], options: [CBCentralManagerScanOptionAllowDuplicatesKey: false])
                status = "در حال یافتن SIMBridge Android از طریق BLE…"
            }
        } catch {
            status = "کلید عمومی QR نامعتبر است: \(error.localizedDescription)"
        }
    }


    func forgetPairing() {
        pairedSecret = nil
        stop()
    }

    func stop() {
        timeoutTask?.cancel()
        central.stopScan()
        if let peripheral { central.cancelPeripheralConnection(peripheral) }
        peripheral = nil
        offerCharacteristic = nil
        peerKeyCharacteristic = nil
        authCharacteristic = nil
        statusCharacteristic = nil
        serverProofCharacteristic = nil
        privateKey = nil
        sessionKey = nil
        expectedServerKey = nil
        nonce = nil
        isPaired = false
    }

    func centralManagerDidUpdateState(_ central: CBCentralManager) {
        switch central.state {
        case .poweredOn:
            if expectedServerKey != nil {
                central.scanForPeripherals(withServices: [Self.service], options: nil)
                status = "در حال جست‌وجوی دستگاه اندروید…"
            } else { status = "Bluetooth آماده است؛ QR را اسکن کنید" }
        case .poweredOff: status = "Bluetooth آیفون خاموش است"
        case .unauthorized: status = "دسترسی Bluetooth برای SIMBridge مجاز نیست"
        case .unsupported: status = "این آیفون از BLE پشتیبانی نمی‌کند"
        default: status = "در حال آماده‌سازی Bluetooth…"
        }
    }

    func centralManager(_ central: CBCentralManager, didDiscover peripheral: CBPeripheral,
                        advertisementData: [String : Any], rssi RSSI: NSNumber) {
        guard self.peripheral == nil else { return }
        self.peripheral = peripheral
        central.stopScan()
        peripheral.delegate = self
        status = "دستگاه پیدا شد؛ در حال اتصال…"
        central.connect(peripheral, options: nil)
    }

    func centralManager(_ central: CBCentralManager, didConnect peripheral: CBPeripheral) {
        status = "BLE متصل شد؛ در حال کشف سرویس…"
        peripheral.discoverServices([Self.service])
    }

    func centralManager(_ central: CBCentralManager, didFailToConnect peripheral: CBPeripheral, error: Error?) {
        status = "اتصال BLE ناموفق: \(error?.localizedDescription ?? "unknown")"
        self.peripheral = nil
    }

    func centralManager(_ central: CBCentralManager, didDisconnectPeripheral peripheral: CBPeripheral, error: Error?) {
        if !isPaired { status = "اتصال BLE قطع شد" }
        self.peripheral = nil
    }

    func peripheral(_ peripheral: CBPeripheral, didDiscoverServices error: Error?) {
        guard error == nil, let service = peripheral.services?.first(where: { $0.uuid == Self.service }) else {
            status = "سرویس SIMBridge پیدا نشد"
            return
        }
        peripheral.discoverCharacteristics([Self.offer, Self.peerKey, Self.auth, Self.serverProof, Self.statusUUID], for: service)
    }

    func peripheral(_ peripheral: CBPeripheral, didDiscoverCharacteristicsFor service: CBService, error: Error?) {
        guard error == nil else { status = "خطا در کشف مشخصه‌های BLE"; return }
        for characteristic in service.characteristics ?? [] {
            switch characteristic.uuid {
            case Self.offer: offerCharacteristic = characteristic
            case Self.peerKey: peerKeyCharacteristic = characteristic
            case Self.auth: authCharacteristic = characteristic
            case Self.statusUUID: statusCharacteristic = characteristic
            case Self.serverProof: serverProofCharacteristic = characteristic
            default: break
            }
        }
        guard let offerCharacteristic, peerKeyCharacteristic != nil, authCharacteristic != nil, statusCharacteristic != nil, serverProofCharacteristic != nil else {
            status = "مشخصه‌های Pairing کامل نیستند"
            return
        }
        peripheral.readValue(for: offerCharacteristic)
        status = "در حال اعتبارسنجی QR با اطلاعات دستگاه…"
    }

    func peripheral(_ peripheral: CBPeripheral, didUpdateValueFor characteristic: CBCharacteristic, error: Error?) {
        guard error == nil, let value = characteristic.value else {
            status = "خواندن اطلاعات BLE ناموفق بود"
            return
        }
        if characteristic.uuid == Self.offer {
            guard let offerText = String(data: value, encoding: .utf8),
                  offerText == scannedPayload,
                  let serverDER = expectedServerKey,
                  let nonce else {
                status = "اطلاعات BLE با QR اسکن‌شده مطابقت ندارد"
                stop()
                return
            }
            do {
                let serverPublic = try P256.KeyAgreement.PublicKey(derRepresentation: serverDER)
                let clientPrivate = P256.KeyAgreement.PrivateKey()
                let shared = try clientPrivate.sharedSecretFromKeyAgreement(with: serverPublic)
                let material = shared.withUnsafeBytes { Data($0) }
                sessionKey = HKDF<SHA256>.deriveKey(
                    inputKeyMaterial: SymmetricKey(data: material),
                    salt: nonce,
                    info: Data("SIMBridge BLE Pairing v1".utf8),
                    outputByteCount: 32
                )
                privateKey = clientPrivate
                let clientDER = clientPrivate.publicKey.derRepresentation
                peripheral.writeValue(clientDER, for: peerKeyCharacteristic!, type: .withResponse)
                status = "کلید مشترک ساخته شد؛ در حال اثبات هویت آیفون…"
            } catch {
                status = "تبادل کلید ناموفق: \(error.localizedDescription)"
            }
        } else if characteristic.uuid == Self.serverProof {
            guard let sessionKey, let nonce, let privateKey,
                  let statusCharacteristic else {
                status = "اطلاعات نشست برای تأیید سرور موجود نیست"
                return
            }
            var proofInput = Data("SIMBridge server proof v1".utf8)
            proofInput.append(nonce)
            proofInput.append(privateKey.publicKey.derRepresentation)
            let expected = Data(HMAC<SHA256>.authenticationCode(for: proofInput, using: sessionKey))
            guard value == expected else {
                status = "اثبات هویت اندروید نامعتبر است"
                stop()
                return
            }
            peripheral.readValue(for: statusCharacteristic)
            status = "هویت اندروید تأیید شد؛ در حال نهایی‌سازی Pairing…"
        } else if characteristic.uuid == Self.statusUUID {
            let valueText = String(data: value, encoding: .utf8) ?? "UNKNOWN"
            if valueText == "PAIRED" {
                guard let sessionKey else {
                    status = "کلید Pairing برای ذخیره‌سازی موجود نیست"
                    return
                }
                pairedSecret = sessionKey.withUnsafeBytes { Data($0) }
                isPaired = true
                status = "Pairing مستقل موفق شد؛ مجوز اتصال خودکار آماده است"
                timeoutTask?.cancel()
            } else if valueText == "AUTH_FAILED" || valueText == "INVALID_PEER_KEY" {
                status = "تأیید امنیتی ناموفق بود: \(valueText)"
                stop()
            } else if valueText == "KEY_EXCHANGED_PENDING_CONFIRMATION" {
                status = "کلید مبادله شد؛ ارسال اثبات رمزنگاری‌شده…"
            }
        }
    }

    func peripheral(_ peripheral: CBPeripheral, didWriteValueFor characteristic: CBCharacteristic, error: Error?) {
        guard error == nil else { status = "ارسال کلید/اثبات ناموفق بود"; return }
        if characteristic.uuid == Self.peerKey {
            guard let sessionKey, let nonce, let privateKey, let authCharacteristic else { return }
            let clientDER = privateKey.publicKey.derRepresentation
            var proofInput = Data("SIMBridge client proof v1".utf8)
            proofInput.append(nonce)
            proofInput.append(clientDER)
            let proof = Data(HMAC<SHA256>.authenticationCode(for: proofInput, using: sessionKey))
            peripheral.writeValue(proof, for: authCharacteristic, type: .withResponse)
            status = "اثبات رمزنگاری‌شده ارسال شد؛ بررسی سمت اندروید…"
        } else if characteristic.uuid == Self.auth {
            if let serverProofCharacteristic { peripheral.readValue(for: serverProofCharacteristic) }
        }
    }

    private static func decodeBase64URL(_ value: String) -> Data? {
        var text = value.replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
        let remainder = text.count % 4
        if remainder != 0 { text += String(repeating: "=", count: 4 - remainder) }
        return Data(base64Encoded: text)
    }
}

struct SIMBridgeQRScanner: UIViewControllerRepresentable {
    let onCode: (String) -> Void
    func makeUIViewController(context: Context) -> DataScannerViewController {
        let controller = DataScannerViewController(
            recognizedDataTypes: [.barcode(symbologies: [.qr])],
            qualityLevel: .accurate,
            recognizesMultipleItems: false,
            isHighFrameRateTrackingEnabled: true
        )
        controller.delegate = context.coordinator
        try? controller.startScanning()
        return controller
    }
    func updateUIViewController(_ uiViewController: DataScannerViewController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(onCode: onCode) }

    final class Coordinator: NSObject, DataScannerViewControllerDelegate {
        let onCode: (String) -> Void
        private var delivered = false
        init(onCode: @escaping (String) -> Void) { self.onCode = onCode }
        func dataScanner(_ dataScanner: DataScannerViewController, didAdd addedItems: [RecognizedItem], allItems: [RecognizedItem]) {
            guard !delivered else { return }
            for item in addedItems {
                if case .barcode(let barcode) = item, let payload = barcode.payloadStringValue {
                    delivered = true
                    onCode(payload)
                    dataScanner.stopScanning()
                    break
                }
            }
        }
    }
}
