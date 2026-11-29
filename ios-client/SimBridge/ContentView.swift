import SwiftUI
import VisionKit
#if canImport(UIKit)
import UIKit
#endif

struct ContentView: View {
    @EnvironmentObject private var gateway: GatewayClient
    @Environment(\.scenePhase) private var scenePhase
    @State private var host = ""
    @State private var token = ""
    @State private var selectedSIM = -1
    @State private var recipient = ""
    @State private var bodyText = ""
    @StateObject private var blePairing = BLEPairingManager()
    @State private var showQRScanner = false

    var body: some View {
        NavigationStack {
            List {
                Section("Pairing مستقل با BLE") {
                    Label(blePairing.status, systemImage: blePairing.isPaired ? "checkmark.shield.fill" : "dot.radiowaves.left.and.right")
                        .foregroundStyle(blePairing.isPaired ? .green : .primary)
                    Button("اسکن QR سیم‌بریج با دوربین") {
                        showQRScanner = true
                    }
                    .disabled(!DataScannerViewController.isSupported || !DataScannerViewController.isAvailable)
                    if blePairing.isPaired {
                        Button("قطع Pairing", role: .destructive) { blePairing.stop() }
                    }
                    Text("این QR فقط برای SIMBridge است و با QR اختصاصی iTell سازگار نیست. برای Pairing، Bluetooth هر دو گوشی باید روشن باشد.")
                        .font(.footnote).foregroundStyle(.secondary)
                    if !DataScannerViewController.isSupported || !DataScannerViewController.isAvailable {
                        Text("اسکنر زنده QR در این دستگاه/وضعیت در دسترس نیست.")
                            .font(.footnote).foregroundStyle(.orange)
                    }
                }
                Section("Android Gateway") {
                    TextField("Android hotspot IP (e.g. 10.65.247.178)", text: $host)
                        .textInputAutocapitalization(.never)
                        .keyboardType(.numbersAndPunctuation)
                    SecureField("Pairing token (اختیاری؛ با Pairing BLE لازم نیست)", text: $token)
                    HStack {
                        if gateway.isConnected {
                            Label("Connected", systemImage: "checkmark.circle.fill")
                                .foregroundStyle(.green)
                            Spacer()
                            Button("Disconnect", role: .destructive) { gateway.disconnect() }
                        } else if gateway.isConnecting {
                            ProgressView()
                            Text("Connecting…")
                            Spacer()
                            Button("Cancel", role: .destructive) { gateway.cancelConnection() }
                        } else {
                            Button("Connect") { gateway.connect(host: host, token: token) }
                                .disabled(host.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || (token.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && !gateway.hasBLEPairingCredential))
                        }
                    }
                    Label(gateway.status, systemImage: gateway.isConnected ? "checkmark.circle.fill" : "wifi.slash")
                    Text(gateway.hasBLEPairingCredential ? "Pairing امن ذخیره شده است؛ برای اتصال پیامک دیگر نیازی به واردکردن Token نیست. آدرس IP اندروید همچنان لازم است." : "آدرس IP اندروید را وارد کنید. پس از Pairing موفق QR، Token دیگر لازم نخواهد بود. پورت 8765 خودکار استفاده می‌شود.")
                        .font(.footnote).foregroundStyle(.secondary)
                    Text("اتصال مجدد خودکار: \(gateway.reconnectEnabled ? "فعال" : "غیرفعال")").font(.footnote).foregroundStyle(.secondary)
                    Text("Call state: \(gateway.callState)").font(.footnote).foregroundStyle(.secondary)
                }

                Section("Connection diagnostics") {
                    if gateway.diagnostics.isEmpty {
                        Text("After Connect, diagnostic events will appear here.")
                            .font(.footnote).foregroundStyle(.secondary)
                    } else {
                        ForEach(Array(gateway.diagnostics.suffix(18).enumerated()), id: \.offset) { item in
                            Text(item.element)
                                .font(.system(.caption2, design: .monospaced))
                                .textSelection(.enabled)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        Button("Copy diagnostics") {
                            #if canImport(UIKit)
                            UIPasteboard.general.string = gateway.diagnostics.joined(separator: "\n")
                            #endif
                        }
                    }
                }

                Section("SIM cards") {
                    if gateway.sims.isEmpty {
                        Text("No SIM list received yet").foregroundStyle(.secondary)
                    } else {
                        Picker("Send using", selection: $selectedSIM) {
                            ForEach(gateway.sims) { sim in
                                Text("\(sim.displayName) • Slot \(sim.slotIndex + 1)").tag(sim.subscriptionId)
                            }
                        }
                        .onAppear {
                            if selectedSIM == -1, let first = gateway.sims.first { selectedSIM = first.subscriptionId }
                        }
                        .onChange(of: gateway.sims.map(\.subscriptionId)) { _, ids in
                            if !ids.contains(selectedSIM) { selectedSIM = ids.first ?? -1 }
                        }
                    }
                }

                Section("Compose SMS") {
                    TextField("Recipient phone number", text: $recipient)
                        .keyboardType(.phonePad)
                    TextField("Message", text: $bodyText, axis: .vertical)
                        .lineLimit(2...5)
                    Button("Send SMS through selected SIM") {
                        gateway.sendSMS(to: recipient, body: bodyText, subscriptionId: selectedSIM)
                        bodyText = ""
                    }
                    .disabled(!gateway.isConnected || selectedSIM < 0 || recipient.isEmpty || bodyText.isEmpty)
                }

                Section("Messages received / synced") {
                    if gateway.messages.isEmpty {
                        Text("No messages yet").foregroundStyle(.secondary)
                    } else {
                        ForEach(gateway.messages) { message in
                            VStack(alignment: .leading, spacing: 5) {
                                HStack {
                                    Text(message.address).font(.headline)
                                    Spacer()
                                    Text(message.direction == "INCOMING" ? "Incoming" : "Outgoing")
                                        .font(.caption).foregroundStyle(.secondary)
                                }
                                Text(message.body)
                                Text("SIM ID \(message.subscriptionId) • \(message.status)")
                                    .font(.caption2).foregroundStyle(.secondary)
                            }
                            .padding(.vertical, 3)
                        }
                    }
                }
            }
            .navigationTitle("SIMBridge")
            .sheet(isPresented: $showQRScanner) {
                NavigationStack {
                    SIMBridgeQRScanner { payload in
                        showQRScanner = false
                        blePairing.beginScan(payload: payload)
                    }
                    .ignoresSafeArea()
                    .navigationTitle("اسکن QR سیم‌بریج")
                    .toolbar {
                        ToolbarItem(placement: .topBarTrailing) {
                            Button("بستن") { showQRScanner = false }
                        }
                    }
                }
            }
            .onAppear {
                if host.isEmpty { host = gateway.savedHost }
                if token.isEmpty { token = gateway.savedToken }
                gateway.sceneDidChange(isActive: true, isBackground: false)
            }
            .onChange(of: blePairing.pairedSecret) { _, secret in
                guard let secret else { return }
                gateway.saveBLEPairingSecret(secret)
                // If this iPhone already knows the Android Gateway IP, continue straight to SMS connection.
                if !gateway.isConnected && !gateway.isConnecting && !gateway.savedHost.isEmpty {
                    gateway.connect(host: gateway.savedHost, token: "")
                }
            }
            .onChange(of: scenePhase) { _, phase in
                gateway.sceneDidChange(isActive: phase == .active, isBackground: phase != .active)
            }
        }
    }
}
