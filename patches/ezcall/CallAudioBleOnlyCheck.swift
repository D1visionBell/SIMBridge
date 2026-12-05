import Foundation

let root = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
let relayURL = root.appendingPathComponent("ios/ezcall/RelayController.swift")
let relay = try String(contentsOf: relayURL, encoding: .utf8)
precondition(relay.contains("let lanPCM = false"), "iOS must never negotiate LAN PCM for SIMBridge")
precondition(!relay.contains("LanAudio(hosts:"), "iOS must not create the optional LAN audio transport")
precondition(!relay.contains("\"lan_audio\": \"1\""), "iOS must not advertise LAN audio capability")
precondition(!relay.contains("\"lan_pcm_10\": \"1\""), "iOS must not advertise LAN PCM capability")

let infoURL = root.appendingPathComponent("ios/ezcall/Info.plist")
let infoData = try Data(contentsOf: infoURL)
let info = try PropertyListSerialization.propertyList(from: infoData, options: [], format: nil) as! [String: Any]
precondition(info["NSLocalNetworkUsageDescription"] == nil, "BLE-only SIMBridge must not request Local Network access")

let iosAudioURL = root.appendingPathComponent("ios/ezcall/CallAudio.swift")
let iosAudio = try String(contentsOf: iosAudioURL, encoding: .utf8)
let androidOpusURL = root.appendingPathComponent("android/shared/src/main/java/app/ezcall/android/Opus.kt")
let androidOpus = try String(contentsOf: androidOpusURL, encoding: .utf8)
precondition(iosAudio.contains("static let sampleRate = 48_000.0"), "iOS Opus sample rate changed unexpectedly")
precondition(iosAudio.contains("static let frameLength = 960"), "iOS Opus frame duration must remain 20 ms")
precondition(androidOpus.contains("const val SAMPLE_RATE = 48_000"), "Android Opus sample rate must match iOS")
precondition(androidOpus.contains("const val FRAME_SAMPLES = 960"), "Android Opus frame duration must match iOS")
precondition(androidOpus.contains("MAX_BIT_RATE = 56_000"), "Android Opus bitrate ceiling changed")
precondition(iosAudio.contains("min(56_000, payloadLimit * 400 * 2 / 3)"), "iOS Opus bitrate ceiling changed")
precondition(androidOpus.contains("minOf(MAX_BIT_RATE, payloadLimit * 400 * 2 / 3)"), "Android/iOS Opus bitrate budget diverged")

print("PASS: BLE-only call audio, no Local Network permission, and matched 48 kHz/20 ms Opus profile")
