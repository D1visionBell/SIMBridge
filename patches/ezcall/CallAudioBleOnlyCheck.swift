import Foundation

let root = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
let relayURL = root.appendingPathComponent("ios/ezcall/RelayController.swift")
let relay = try String(contentsOf: relayURL, encoding: .utf8)
precondition(relay.contains("let lanPCM = false"), "iOS must never negotiate LAN PCM for SIMBridge")
precondition(!relay.contains("LanAudio(hosts:"), "iOS must not create the optional LAN audio transport")

let infoURL = root.appendingPathComponent("ios/ezcall/Info.plist")
let infoData = try Data(contentsOf: infoURL)
let info = try PropertyListSerialization.propertyList(from: infoData, options: [], format: nil) as! [String: Any]
precondition(info["NSLocalNetworkUsageDescription"] == nil, "BLE-only SIMBridge must not request Local Network access")

print("PASS: iOS call audio is BLE-only; Local Network permission is not requested")
