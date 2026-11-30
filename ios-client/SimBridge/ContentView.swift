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
                    VStack(alignment: .leading, spacing: 4) {
                        Text("وضعیت تماس: \(callStateLabel(gateway.callState))")
                        if gateway.callState == "RINGING" {
                            Text(gateway.callContactName ?? (gateway.callNumber.isEmpty ? "شماره تماس‌گیرنده در دسترس نیست" : gateway.callNumber))
                                .font(.headline)
                            if let slot = gateway.callSlotIndex { Text("سیم‌کارت: Slot \(slot + 1)").font(.caption).foregroundStyle(.secondary) }
                        }
                    }
                    .font(.footnote)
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
            .overlay {
                if gateway.callState == "RINGING" {
                    IncomingCallOverlay(
                        contactName: gateway.callContactName,
                        phoneNumber: gateway.callNumber,
                        slotIndex: gateway.callSlotIndex
                    )
                    .transition(.opacity.combined(with: .scale(scale: 0.97)))
                    .zIndex(100)
                }
            }
            .animation(.easeInOut(duration: 0.2), value: gateway.callState == "RINGING")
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


private struct IncomingCallOverlay: View {
    let contactName: String?
    let phoneNumber: String
    let slotIndex: Int?

    private var displayName: String {
        if let contactName, !contactName.isEmpty { return contactName }
        if !phoneNumber.isEmpty { return phoneNumber }
        return "شماره ناشناس"
    }

    var body: some View {
        ZStack {
            Color(red: 0.055, green: 0.075, blue: 0.11)
                .ignoresSafeArea()

            VStack(spacing: 0) {
                Spacer()
                Text("SIMBridge")
                    .font(.headline.weight(.semibold))
                    .foregroundStyle(.white.opacity(0.7))

                Image(systemName: "phone.arrow.down.left.fill")
                    .font(.system(size: 38, weight: .medium))
                    .foregroundStyle(.white)
                    .frame(width: 104, height: 104)
                    .background(.white.opacity(0.12), in: Circle())
                    .padding(.top, 42)

                Text("تماس ورودی")
                    .font(.title3)
                    .foregroundStyle(.white.opacity(0.8))
                    .padding(.top, 28)

                Text(displayName)
                    .font(.system(size: 30, weight: .semibold))
                    .multilineTextAlignment(.center)
                    .foregroundStyle(.white)
                    .padding(.horizontal, 24)
                    .padding(.top, 12)
                    .lineLimit(2)
                    .minimumScaleFactor(0.75)

                if let contactName, !phoneNumber.isEmpty {
                    Text(phoneNumber)
                        .font(.title3.monospacedDigit())
                        .foregroundStyle(.white.opacity(0.72))
                        .padding(.top, 8)
                }

                if let slotIndex {
                    Label("سیم‌کارت \(slotIndex + 1)", systemImage: "simcard")
                        .font(.subheadline)
                        .foregroundStyle(.white.opacity(0.7))
                        .padding(.top, 18)
                }

                Spacer()
                HStack(spacing: 8) {
                    Circle().fill(.green).frame(width: 8, height: 8)
                    Text("در حال زنگ خوردن")
                        .font(.subheadline.weight(.medium))
                }
                .foregroundStyle(.white.opacity(0.9))
                .padding(.bottom, 58)
            }
            .padding(.top, 24)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("تماس ورودی از \(displayName)")
    }
}
