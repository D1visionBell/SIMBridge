#!/usr/bin/env python3
"""Make the EZcall iOS target suitable for SIMBridge + Apple Personal Team sideloading."""
from pathlib import Path
import plistlib
import re

ROOT = Path("upstream/ezcall")
PROJECT = ROOT / "ios/ezcall.xcodeproj/project.pbxproj"

def once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one project anchor, found {count}")
    return text.replace(old, new, 1)

project = PROJECT.read_text()
project = once(
    project,
    '                AA0000000000000000000080 /* Embed App Extensions */,\n',
    "",
    "remove embedded app extensions build phase",
)
project = once(
    project,
    '            dependencies = (AA0000000000000000000082 /* PBXTargetDependency */, AF110000000000000000000C /* PBXTargetDependency */,);',
    '            dependencies = ();',
    "remove widget and autofill target dependencies",
)
if "Embed App Extensions" in project:
    raise SystemExit("Main app still embeds optional extensions")
PROJECT.write_text(project)

# Rebrand the static Info.plist; the upstream target does not generate it from build settings.
INFO = ROOT / "ios/ezcall/Info.plist"
info = plistlib.loads(INFO.read_bytes())
info["CFBundleDisplayName"] = "SIMBridge"
info["CFBundleName"] = "SIMBridge"
info.pop("CFBundleURLTypes", None)  # No widget deep link or default-messaging URL scheme in the Personal Team build.
INFO.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_XML, sort_keys=False))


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
APP.write_text(swift)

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
ENTITLEMENTS = ROOT / "upstream/ezcall/ios/SimBridge.entitlements"
ENTITLEMENTS.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
    <key>com.apple.developer.siri</key><true/>
</dict></plist>
""")

# The Sideloadly build deliberately has no App Groups, Siri, default-calling,
# messaging-app or credential-provider entitlement. Core BLE, SMS relay and
# CallKit remain in the main app; widgets/Autofill/Siri are excluded.
print("SIMBridge iOS Personal Team policy overlay applied")
