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


# Remove EZcall-only surfaces that are not part of SIMBridge's iPhone client:
# default calling/messaging URL handling, widgets, Phone Tools, AutoFill and TestFlight gating.
APP = ROOT / "ios/ezcall/EzcallApp.swift"
swift = APP.read_text()

def sub_once(text: str, pattern: str, replacement: str, label: str, flags=re.M | re.S) -> str:
    updated, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one Swift source block, found {count}")
    return updated

swift = swift.replace("import AuthenticationServices\n", "")
swift = swift.replace('    @State private var phoneToolDestination: PhoneToolDestination?\n', "")
swift = swift.replace('    @State private var defaultCallNumber: String?\n', "")
swift = swift.replace('    @State private var pendingDefaultMessage: String?\n', "")
swift = swift.replace('    @State private var messageFallbackRecipient: String?\n', "")
swift = swift.replace('    @State private var pendingWidgetAction: WidgetConnection.HistoryAction?\n', "")
swift = swift.replace('    @AppStorage("ezcall.minimumSupportedBuild") private var minimumSupportedBuild = 0\n', "")

swift = sub_once(
    swift,
    r'^    private var windowContent: some View \{.*?(?=^    private var updateRequired: Bool \{)',
    '    private var windowContent: some View { availableContent }\n\n',
    "remove forced TestFlight update gate",
)
swift = sub_once(
    swift,
    r'^    private var updateRequired: Bool \{.*?^\s*\}\n',
    "",
    "remove minimum-build enforcement",
)

# Remove default-app-only fallback UI from the redial alert.
swift = sub_once(
    swift,
    r'(?ms)^            \.alert\("Couldn’t Redial".*?(?=^            \.alert\(messageFallbackRecipient)',
    '''            .alert("Couldn’t Redial", isPresented: $showRedialError) {
                Button("OK", role: .cancel) {}
            } message: {
                Text(ezText(redialError))
            }
''',
    "remove default Phone fallback alert",
)

swift = sub_once(
    swift,
    r'^    private struct PendingRedial: Equatable \{.*?^\s*\}\n',
    '''    private struct PendingRedial: Equatable {
        let number: String
        let deadline: ContinuousClock.Instant
        var requiresIdle = false
    }
''',
    "remove default-calling-app redial state",
)
swift = swift.replace("        guard !updateRequired else { return }\n", "")
swift = swift.replace("        guard !updateRequired, ", "        guard ")
swift = sub_once(
    swift,
    r'^    private func dialRecentIfReady\(\) \{.*?(?=^    private func showRedialFailure)',
    '''    private func dialRecentIfReady() {
        guard let redial = pendingRedial else { return }
        if ContinuousClock.now >= redial.deadline {
            pendingRedial = nil
            showRedialFailure("Connect to Android and turn on Call control, then try again.")
            return
        }
        guard relay.isPaired, relay.status == .connected, relay.canDial else { return }
        if redial.requiresIdle, relay.phoneCall != nil {
            pendingRedial = nil
            showRedialFailure("Finish the current call first.")
            return
        }
        if relay.audioMode == .twoWay, RelayMicrophonePermission.current == .undetermined,
           UIApplication.shared.applicationState != .active { return }
        pendingRedial = nil
        relay.dial(redial.number)
    }

''',
    "remove default-calling-app redial flow",
)
swift = sub_once(
    swift,
    r'^    private func showRedialFailure\(.*?^\s*\}\n',
    '''    private func showRedialFailure(_ message: String) {
        redialError = message
        showRedialError = true
    }
''',
    "remove default Phone fallback number",
)

# Drop all widget/deep-link/default-messaging handlers; SMS notifications and Siri remain.
swift = sub_once(
    swift,
    r'^    private func openWidgetActionIfReady\(\) \{.*?(?=^    private func composerDismissed\(\))',
    "",
    "remove widget and default messaging URL handlers",
)
swift = swift.replace("        openDefaultMessageIfReady()\n", "")
swift = swift.replace("            .onOpenURL(perform: openURL)\n", "")

swift = sub_once(
    swift,
    r'(?ms)^            \.alert\(messageFallbackRecipient\?.*?(?=^            \.alert\("Call Audio Unavailable")',
    "",
    "remove default messaging fallback alert",
)
swift = swift.replace("                phoneToolDestination = nil\n", "")
swift = swift.replace("                openPhoneToolIfReady()\n", "")
swift = swift.replace("                openWidgetActionIfReady()\n", "")
swift = swift.replace("                openDefaultMessageIfReady()\n", "")
swift = swift.replace("            .onChange(of: relay.phoneToolDestination) { _ in openPhoneToolIfReady() }\n", "")
swift = swift.replace("            .onChange(of: setupComplete) { _ in openPhoneToolIfReady() }\n", "")
swift = swift.replace("            .onChange(of: relay.widgetHistoryIntent) { _ in openWidgetActionIfReady() }\n", "")
swift = swift.replace("                pendingWidgetAction = nil\n", "")
swift = swift.replace("                relay.widgetHistoryIntent = nil\n", "")
swift = swift.replace("                pendingDefaultMessage = nil\n", "")
swift = swift.replace("                messageFallbackRecipient = nil\n", "")
swift = swift.replace("            openWidgetActionIfReady()\n", "")
swift = swift.replace("            openDefaultMessageIfReady()\n", "")
swift = sub_once(
    swift,
    r'^    private func openPhoneToolIfReady\(\) \{.*?(?=^    private struct HomeNavigation)',
    "",
    "remove Phone Tools navigation bridge",
)

swift = swift.replace(
    "NavigationStack { RelaySettings(relay: relay, phoneToolDestination: $phoneToolDestination) }",
    "NavigationStack { RelaySettings(relay: relay) }",
)
swift = swift.replace("    @Binding var phoneToolDestination: PhoneToolDestination?\n", "")
swift = sub_once(
    swift,
    r'(?ms)^                if relay\.isPaired \{\n                    NavigationLink \{\n                        PhoneToolsView\(relay: relay\).*?^                \}\n',
    "",
    "remove Phone Tools settings link",
)
swift = swift.replace('            Section("EasyCall") {', '            Section("SIMBridge") {')
swift = swift.replace("Import Contacts to EasyCall", "Import Contacts to SIMBridge")
swift = swift.replace(
    '''        .ezcallDestination(item: $phoneToolDestination) { destination in
            PhoneToolsView(relay: relay, focus: destination)
        }
''',
    "",
)
swift = swift.replace(
    'URL(string: "https://github.com/ehsatn/EZcall/issues")!',
    'URL(string: "https://github.com/D1visionBell/SIMBridge/issues")!',
)

# The main app has no credential-provider extension in the Personal Team build.
swift = sub_once(
    swift,
    r'^            if #available\(iOS 18\.0, \*\) \{\n                Section \{\n                    PasscodeAutoFillPermission\(relay: relay\).*?^            \}\n',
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
if any(token in swift for token in (
    "TestFlight", "IOSUpdatePolicy.testFlightURL", "PhoneToolsView(",
    "PasscodeAutoFillPermission", "openDefaultMessageIfReady",
    "openWidgetActionIfReady", "openPhoneToolIfReady", "phoneToolDestination",
    "pendingDefaultMessage", "messageFallbackRecipient", "defaultCallNumber",
    "fromDefaultCalling", "WidgetDestination(", "onOpenURL(perform: openURL)"
)):
    raise SystemExit("iOS app still exposes an EZcall-only extension/default-app/TestFlight path")
APP.write_text(swift)


# The Sideloadly build deliberately has no App Groups, Siri, default-calling,
# messaging-app or credential-provider entitlement. Core BLE, SMS relay and
# CallKit remain in the main app; widgets/Autofill/Siri are excluded.
print("SIMBridge iOS Personal Team policy overlay applied")
