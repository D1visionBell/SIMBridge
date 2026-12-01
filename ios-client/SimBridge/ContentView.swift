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
    @State private var contactsQuery = ""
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
                    Text("این QR فقط برای SIMBridge است. پس از Pairing، پیامک‌ها مستقیماً و رمزنگاری‌شده از BLE منتقل می‌شوند و برای این مسیر Hotspot لازم نیست.")
                        .font(.footnote).foregroundStyle(.secondary)
                    if !DataScannerViewController.isSupported || !DataScannerViewController.isAvailable {
                        Text("اسکنر زنده QR در این دستگاه/وضعیت در دسترس نیست.")
                            .font(.footnote).foregroundStyle(.orange)
                    }
                }
                Section("Android Gateway (Wi-Fi optional)") {
                    TextField("Android IP (optional Wi-Fi fallback)", text: $host)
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
                    Text(blePairing.isDataChannelReady ? "کانال BLE فعال است؛ ارسال و دریافت پیامک بدون Hotspot انجام می‌شود. اتصال Wi-Fi فقط مسیر جایگزین است." : "برای انتقال پیامک بدون Hotspot، ابتدا QR را Pair کنید. اتصال Wi-Fi اختیاری و صرفاً مسیر جایگزین است.")
                        .font(.footnote).foregroundStyle(.secondary)
                    Text("اتصال مجدد خودکار: \(gateway.reconnectEnabled ? "فعال" : "غیرفعال")").font(.footnote).foregroundStyle(.secondary)
                    VStack(alignment: .leading, spacing: 8) {
                        Text("وضعیت تماس: \(callStateLabel(gateway.callState))")
                        if gateway.callState == "RINGING" || gateway.callState == "OFFHOOK" {
                            Text(gateway.callContactName ?? (gateway.callNumber.isEmpty ? "شماره تماس‌گیرنده در دسترس نیست" : gateway.callNumber))
                                .font(.headline)
                            if let slot = gateway.callSlotIndex { Text("سیم‌کارت: Slot \(slot + 1)").font(.caption).foregroundStyle(.secondary) }
                            HStack {
                                if gateway.callState == "RINGING" {
                                    Button("پاسخ", systemImage: "phone.fill") { gateway.requestCallControl("ANSWER") }
                                        .buttonStyle(.borderedProminent).tint(.green)
                                    Button("رد تماس", systemImage: "phone.down.fill", role: .destructive) { gateway.requestCallControl("DECLINE") }
                                        .buttonStyle(.bordered)
                                } else {
                                    Button("قطع تماس", systemImage: "phone.down.fill", role: .destructive) { gateway.requestCallControl("HANGUP") }
                                        .buttonStyle(.borderedProminent)
                                }
                            }
                            Text(gateway.callControlStatus).font(.caption).foregroundStyle(.secondary)
                            Text("کنترل تماس فعال است؛ مسیر صوتی در حال بررسی سازگاری و دسترسی سامسونگ است.")
                                .font(.caption2).foregroundStyle(.orange)
                        }
                    }
                    .font(.footnote)
                }

                Section("Connection diagnostics") {
                    Button("آزمایش نمایش تماس iOS (بدون تماس واقعی)", systemImage: "phone.badge.waveform") {
                        gateway.runCallKitSelfTest()
                    }
                    Text("این آزمایش یک تماس ساختگی با نام SIMBridge Test را مستقیماً به CallKit می‌دهد؛ به A54 فرمان نمی‌فرستد و تماس سیم‌کارتی واقعی نیست. پس از زدن دکمه، نمایش صفحه تماس و لاگ SELFTEST را بررسی کنید.")
                        .font(.footnote).foregroundStyle(.secondary)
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

                Section("Android Contacts • BLE") {
                    Text(gateway.contactsSyncStatus).font(.footnote).foregroundStyle(.secondary)
                    Button("همگام‌سازی مخاطبین از اندروید") {
                        if !blePairing.requestContacts() {
                            gateway.status = "ابتدا اتصال BLE را برقرار کنید"
                        }
                    }
                    .disabled(!blePairing.isDataChannelReady)
                    if !gateway.contacts.isEmpty {
                        TextField("جست‌وجوی نام یا شماره", text: $contactsQuery)
                        let filtered = gateway.contacts.filter {
                            contactsQuery.isEmpty || $0.name.localizedCaseInsensitiveContains(contactsQuery) || $0.phone.localizedCaseInsensitiveContains(contactsQuery)
                        }
                        ForEach(filtered.prefix(300)) { contact in
                            VStack(alignment: .leading, spacing: 3) {
                                Text(contact.name).font(.headline)
                                HStack {
                                    Text(contact.phone)
                                    Spacer()
                                    if !contact.label.isEmpty { Text(contact.label).foregroundStyle(.secondary) }
                                }.font(.caption)
                            }
                            .textSelection(.enabled)
                        }
                        if filtered.count > 300 {
                            Text("برای نمایش سریع، ۳۰۰ نتیجه اول نشان داده می‌شود.").font(.footnote).foregroundStyle(.secondary)
                        }
                    }
                }

                Section("Compose SMS") {
                    TextField("Recipient phone number", text: $recipient)
                        .keyboardType(.phonePad)
                    TextField("Message", text: $bodyText, axis: .vertical)
                        .lineLimit(2...5)
                    Button(blePairing.isDataChannelReady ? "ارسال پیامک از طریق BLE" : "ارسال پیامک از طریق Wi-Fi") {
                        if !blePairing.sendSMS(to: recipient, body: bodyText, subscriptionId: selectedSIM) {
                            gateway.sendSMS(to: recipient, body: bodyText, subscriptionId: selectedSIM)
                        }
                        bodyText = ""
                    }
                    .disabled((!blePairing.isDataChannelReady && !gateway.isConnected) || selectedSIM < 0 || recipient.isEmpty || bodyText.isEmpty)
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
                blePairing.onMessage = { object in gateway.receiveBLEMessage(object) }
                gateway.callControlSender = { action, requestID in
                    blePairing.sendCallControl(action: action, requestId: requestID)
                }
                gateway.sceneDidChange(isActive: true, isBackground: false)
            }
            .onChange(of: blePairing.pairedSecret) { _, secret in
                guard let secret else { return }
                gateway.saveBLEPairingSecret(secret)
                // BLE is the primary SMS transport; WebSocket remains optional fallback.
            }
            .onChange(of: scenePhase) { _, phase in
                gateway.sceneDidChange(isActive: phase == .active, isBackground: phase != .active)
            }
        }
    }
}

private func callStateLabel(_ state: String) -> String {
    switch state {
    case "RINGING": return "تماس ورودی"
    case "OFFHOOK": return "مکالمه فعال"
    case "IDLE": return "بدون تماس"
    default: return "نامشخص"
    }
}
