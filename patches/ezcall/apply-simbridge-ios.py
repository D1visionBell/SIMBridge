#!/usr/bin/env python3
"""Make the EZcall iOS target suitable for SIMBridge + Apple Personal Team sideloading."""
from pathlib import Path
import plistlib
import re

ROOT = Path("upstream/ezcall")
PATCHES = Path(__file__).resolve().parents[2] / "patches/ezcall"
PROJECT = ROOT / "ios/ezcall.xcodeproj/project.pbxproj"

def once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one project anchor, found {count}")
    return text.replace(old, new, 1)

project = PROJECT.read_text()
# Remove the optional extension embed phase and dependencies from the main app.
project, n = re.subn(r'(?m)^\s*AA0000000000000000000080 /\* Embed App Extensions \*/,?\s*\n', '', project)
if n != 1: raise SystemExit('Expected one extension phase reference')
project, n = re.subn(r'(?ms)^\s*AA0000000000000000000080 /\* Embed App Extensions \*/ = \{.*?^\s*\};\s*\n', '', project)
if n != 1: raise SystemExit('Expected one extension phase definition')
# Drop PBXBuildFile records that refer to the removed embed phase.
project = '\n'.join(line for line in project.splitlines() if 'Embed App Extensions' not in line)
target = re.search(r'(?ms)(AA0000000000000000000040 /\* ezcall \*/ = \{.*?^\s*dependencies = )\([^;]*\);', project)
if not target: raise SystemExit('Could not locate main iOS target dependency list')
project = project[:target.start()] + target.group(1) + '();' + project[target.end():]
if 'Embed App Extensions' in project: raise SystemExit('Main app still embeds optional extensions')
PROJECT.write_text(project)

# Harden BLE recovery when iOS restores a stale CoreBluetooth peripheral.
CONTROLLER = ROOT / "ios/ezcall/RelayController.swift"
controller = CONTROLLER.read_text()
old_connect = """        if preferSavedPeer, let id = pairing?.peripheralID,
           let saved = manager.retrievePeripherals(withIdentifiers: [id]).first, saved.state != .disconnecting {
            connect(saved)
        } else {
            status = .searching
            scanForRelay(using: manager)
        }"""
new_connect = """        if preferSavedPeer, let id = pairing?.peripheralID,
           let saved = manager.retrievePeripherals(withIdentifiers: [id]).first,
           saved.state == .connected || saved.state == .disconnected || saved.state == .connecting {
            connect(saved)
        } else {
            status = .searching
            scanForRelay(using: manager)
        }"""
controller = once(controller, old_connect, new_connect, "avoid stale disconnecting saved BLE peer")
old_state = """        if candidate.state == .connected {
            beginDiscovery(candidate)
            return
        } else if candidate.state == .disconnected {
            if #available(iOS 17, *) {
                manager.connect(candidate, options: [CBConnectPeripheralOptionEnableAutoReconnect: true])
            } else {
                manager.connect(candidate, options: nil)
            }
        }
        if candidate.identifier == pairing?.peripheralID {
            // A system connection request survives suspension. Scan as well if Android changes its address.
            scanForRelay(using: manager)
        } else {
            armHandshakeDeadline(12, "Android didn’t respond. Looking for it again.")
        }"""
new_state = """        switch candidate.state {
        case .connected:
            beginDiscovery(candidate)
            return
        case .disconnected:
            if #available(iOS 17, *) {
                manager.connect(candidate, options: [CBConnectPeripheralOptionEnableAutoReconnect: true])
            } else {
                manager.connect(candidate, options: nil)
            }
            armHandshakeDeadline(18, "Android didn’t reconnect. Searching for it again.")
        case .connecting:
            armHandshakeDeadline(18, "Android’s Bluetooth connection stalled. Searching again.")
        case .disconnecting:
            peripheral = nil
            retryTimer = after(1) { relay in
                relay.retryTimer = nil
                relay.tryConnect(preferSavedPeer: false)
            }
            return
        @unknown default:
            peripheral = nil
            retryTimer = after(1) { relay in
                relay.retryTimer = nil
                relay.tryConnect(preferSavedPeer: false)
            }
            return
        }
        if candidate.identifier == pairing?.peripheralID || candidate.state == .disconnected {
            scanForRelay(using: manager)
        }"""
controller = once(controller, old_state, new_state, "recover stale CoreBluetooth connection state")
CONTROLLER.write_text(controller)
# Rebrand the static Info.plist; the upstream target does not generate it from build settings.
INFO = ROOT / "ios/ezcall/Info.plist"
info = plistlib.loads(INFO.read_bytes())
info["CFBundleDisplayName"] = "SIMBridge"
info["CFBundleName"] = "SIMBridge"
info.pop("CFBundleURLTypes", None)  # No widget deep link or default-messaging URL scheme in the Personal Team build.
info.pop("NSLocalNetworkUsageDescription", None)  # Call media is BLE-only.
INFO.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_XML, sort_keys=False))
import struct
import zlib

def write_simbridge_icon(path: Path, size: int = 1024) -> None:
    navy = (11, 31, 51, 255)
    teal = (66, 214, 195, 255)
    white = (246, 250, 252, 255)
    rows = bytearray()
    def distance(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        t = max(0.0, min(1.0, ((px-x1)*dx + (py-y1)*dy) / (dx*dx + dy*dy or 1)))
        return ((px-(x1+t*dx))**2 + (py-(y1+t*dy))**2) ** 0.5
    for y in range(size):
        rows.append(0)
        for x in range(size):
            color = navy
            if distance(x, y, 250, 390, 512, 265) < 18 or distance(x, y, 512, 265, 774, 390) < 18:
                color = teal
            if (abs(x-250) < 23 or abs(x-774) < 23) and 250 <= y <= 730:
                color = teal
            if 700 <= y <= 742 and 140 <= x <= 884:
                color = white
            if any(abs(x-hx) < 9 and (265 + int(125 * abs(hx-512) / 262)) <= y <= 700 for hx in (330, 420, 512, 604, 694)):
                color = white
            rows.extend(color)
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(rows), 9))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)

write_simbridge_icon(ROOT / "ios/ezcall/Assets.xcassets/EzcallAppIcon.appiconset/AppIcon.png")
strings_path = ROOT / "ios/ezcall/Localizable.xcstrings"
if strings_path.exists():
    strings = strings_path.read_text()
    strings = strings.replace("EasyCall", "SIMBridge").replace("EZcall", "SIMBridge")
    strings_path.write_text(strings)


# SIMBridge transports call audio exclusively over BLE; never instantiate the optional LAN path.
RELAY_CONTROLLER = ROOT / "ios/ezcall/RelayController.swift"
relay = RELAY_CONTROLLER.read_text()
lan_caps = '"audio_route_v2": "1", "lan_audio": "1", "lan_pcm_10": "1", "call_controls": "1"'
if relay.count(lan_caps) != 2:
    raise SystemExit("Expected two iOS ready messages advertising optional LAN audio")
relay = relay.replace(lan_caps, '"audio_route_v2": "1", "call_controls": "1"')
relay = once(
    relay,
    "let lanPCM = session != nil && start.lan_pcm_10 == true",
    "let lanPCM = false",
    "force BLE-only iOS call audio",
)
relay, lan_removed = re.subn(
    r"(?ms)^            if audioSession != nil, let hosts = start\.lan_hosts, let port = start\.lan_port \{\n.*?^            \}\n",
    "",
    relay,
    count=1,
)
if lan_removed != 1:
    raise SystemExit("Could not remove iOS LAN audio transport")
if "LanAudio(hosts:" in relay or "let lanPCM = session != nil" in relay:
    raise SystemExit("SIMBridge BLE-only iOS audio invariant failed")
RELAY_CONTROLLER.write_text(relay)

BLE_CHECK = ROOT / "ios/Checks/CallAudioBleOnlyCheck.swift"
BLE_CHECK.write_text((PATCHES / "CallAudioBleOnlyCheck.swift").read_text())



# Remove the TestFlight update gate and AutoFill UI unavailable in the Sideloadly build.
APP = ROOT / "ios/ezcall/EzcallApp.swift"
swift = APP.read_text()

def sub_once(text: str, pattern: str, replacement: str, label: str, flags=re.M | re.S) -> str:
    updated, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one Swift source block, found {count}")
    return updated

swift = swift.replace("import AuthenticationServices\n", "")
swift = swift.replace('    @AppStorage("ezcall.minimumSupportedBuild") private var minimumSupportedBuild = 0\n', "")
swift = sub_once(
    swift,
    r'^    private var windowContent: some View \{.*?(?=^    private var updateRequired: Bool \{)',
    '''    private var windowContent: some View {
        availableContent
            .onAppear {
                presentVisibleCall()
                scenePhaseChanged(scenePhase)
            }
            .environment(\\.locale, language.locale)
            .environment(\\.layoutDirection, language.direction)
            .preferredColorScheme(appearance.colorScheme)
    }

''',
    "remove TestFlight fetch and forced-update gate",
)
swift = sub_once(
    swift,
    r'^    private var updateRequired: Bool \{.*?^\s*\}\n',
    '    private var updateRequired: Bool { false }\n',
    "disable remote minimum-build gate",
)
swift = sub_once(
    swift,
    r'(?ms)^            if #available\(iOS 18\.0, \*\) \{\n                Section \{\n                    PasscodeAutoFillPermission\(relay: relay\).*?^            \}\n',
    "",
    "remove AutoFill extension settings row",
)
swift = sub_once(
    swift,
    r'^@available\(iOS 18\.0, \*\)\nprivate struct PasscodeAutoFillPermission: View \{.*?(?=^@MainActor\nprivate final class KeypadTones)',
    "",
    "remove AutoFill extension controller",
)
swift = sub_once(
    swift,
    r'(?ms)^private struct RequiredUpdateView: View \{.*\Z',
    "",
    "remove TestFlight-only forced update screen",
)
swift = swift.replace('            Section("EasyCall") {', '            Section("SIMBridge") {')
swift = swift.replace("Import Contacts to EasyCall", "Import Contacts to SIMBridge")
swift = swift.replace(
    'URL(string: "https://github.com/ehsatn/EZcall/issues")!',
    'URL(string: "https://github.com/D1visionBell/SIMBridge/issues")!',
)
if "TestFlight" in swift or "RequiredUpdateView" in swift or "PasscodeAutoFillPermission" in swift:
    raise SystemExit("iOS app still exposes TestFlight or unavailable AutoFill UI")
# Replace remaining user-visible EasyCall/EZcall labels without changing
# persistent preference keys or Swift symbol names.
for old, new in (
    ('Link your Android to ezcall, then try again.', 'Link your Android to SIMBridge, then try again.'),
    ('Open ezcall on your Android and tap **Start pairing**.', 'Open SIMBridge on your Android and tap **Start pairing**.'),
    ('ezcall can notify you when your Android gets a call or SMS.', 'SIMBridge can notify you when your Android gets a call or SMS.'),
    ('Allow Live Activities for EasyCall in iPhone Settings and try again.', 'Allow Live Activities for SIMBridge in iPhone Settings and try again.'),
    ('Update ezcall on Android to enable automatic checks for missed messages and contact changes.', 'Update SIMBridge on Android to enable automatic checks for missed messages and contact changes.'),
    ('Import Contacts to EasyCall', 'Import Contacts to SIMBridge'),
    ('Install the latest beta to keep using EasyCall.', 'Install the latest SIMBridge build to keep using the app.'),
    ('Turn on Automatic Updates under App Information on EasyCall’s TestFlight page.', 'Install the latest SIMBridge build to receive updates.'),
):
    swift = swift.replace(old, new)
APP.write_text(swift)

swift = swift.replace('navigationTitle("EasyCall")', 'navigationTitle("SIMBridge")')
APP.write_text(swift)

for relative, replacements in {
    'ios/ezcall/ContactViews.swift': [('EasyCall sends the names and phone numbers you selected to the linked Sender.', 'SIMBridge sends the names and phone numbers you selected to the linked Android phone.')],
    'ios/ezcall/SiriShortcuts.swift': [
        ('EasyCall hasn’t recorded any missed calls yet.', 'SIMBridge hasn’t recorded any missed calls yet.'),
        ('Confirm the phone number in EasyCall.', 'Confirm the phone number in SIMBridge.'),
        ('Allow call control in ezcall on Android.', 'Allow call control in SIMBridge on Android.'),
    ],
    'ios/ezcall/RelayController.swift': [
        ('Open EasyCall to continue this call using the Android phone for audio.', 'Open SIMBridge to continue this call using the Android phone for audio.'),
        ('Link your Android to EasyCall first.', 'Link your Android to SIMBridge first.'),
    ],
    'ios/ezcallWidgets/EzcallWidgets.swift': [('See EasyCall status and open Calls or Messages.', 'See SIMBridge status and open Calls or Messages.')],
}.items():
    path = ROOT / relative
    source = path.read_text()
    for old, new in replacements:
        source = source.replace(old, new)
    path.write_text(source)

for relative in ('ios/ezcall/InfoPlist.xcstrings', 'ios/ezcallWidgets/Localizable.xcstrings'):
    path = ROOT / relative
    if path.exists():
        source = path.read_text().replace('EasyCall', 'SIMBridge').replace('ezcall', 'SIMBridge')
        path.write_text(source)
    'ios/ezcall/ScannerSheet.swift': [('Use the code shown by ezcall on Android.', 'Use the code shown by SIMBridge on Android.')],
    'ios/ezcall/InCallView.swift': [('ezcall Audio', 'SIMBridge Audio')],
}.items():
    path = ROOT / relative
    source = path.read_text()
    for old, new in replacements:
        source = source.replace(old, new)
    path.write_text(source)

# Allow the update-policy parser test to compile on Linux hosts too.
POLICY = ROOT / "ios/ezcall/IOSUpdatePolicy.swift"
policy = POLICY.read_text()
if "#if canImport(FoundationNetworking)" not in policy:
    policy = policy.replace(
        "import Foundation\n",
        "import Foundation\n#if canImport(FoundationNetworking)\nimport FoundationNetworking\n#endif\n",
        1,
    )
policy = policy.replace('    static let testFlightURL = URL(string: "https://testflight.apple.com/join/gRnJCZ5E")!\n', "")
policy = policy.replace('    private static let policyURL = URL(string: "https://ehsatn.github.io/EZcall/ios-update.json")!\n', "")
policy = sub_once(
    policy,
    r'(?ms)^    static func fetchMinimumSupportedBuild\(\) async -> Int\? \{.*?^    \}\n',
    "",
    "remove remote EZcall/TestFlight update fetch",
)
if "testflight.apple.com" in policy.lower() or "ehsatn.github.io/EZcall" in policy:
    raise SystemExit("iOS update policy still references EZcall/TestFlight")
POLICY.write_text(policy)

# Keep Siri shortcuts, but remove AutoFill and App Group entitlements for Personal Team signing.
ENTITLEMENTS = ROOT / "ios/SimBridge.entitlements"
ENTITLEMENTS.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
    <key>com.apple.developer.siri</key><true/>
</dict></plist>
""")

# The Sideloadly build has no App Groups, default-calling, messaging-app or
# credential-provider entitlement. The Siri entitlement is retained for the
# app's shortcut integration; BLE, SMS relay and CallKit remain in the main app.
print("SIMBridge iOS Personal Team policy overlay applied")
