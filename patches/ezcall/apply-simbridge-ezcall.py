#!/usr/bin/env python3
"""SIMBridge overlay for the pinned EZcall upstream."""
from pathlib import Path
import plistlib, re

ROOT = Path(__file__).resolve().parents[2] / "upstream" / "ezcall"
def once(text, old, new, label):
    n = text.count(old)
    if n != 1: raise SystemExit(f"{label}: expected one anchor, found {n}")
    return text.replace(old, new, 1)

mp = ROOT / "android/app/src/main/AndroidManifest.xml"
m = mp.read_text()
m, n = re.subn(r'\s*<activity-alias\s+android:name="\.SenderDialEntry".*?</activity-alias>', '', m, count=1, flags=re.S)
if n != 1: raise SystemExit("ACTION_DIAL alias not found")
m, n = re.subn(r'\s*<activity\s+android:name="\.SenderDialerActivity"[^>]*/>', '', m, count=1)
if n != 1: raise SystemExit("SenderDialerActivity declaration not found")
m, n = re.subn(r'\s*<meta-data\s+android:name="android.telecom.IN_CALL_SERVICE_UI"\s+android:value="true"\s*/>', '', m, count=1)
if n != 1: raise SystemExit("IN_CALL_SERVICE_UI declaration not found")
m = once(m, '    <uses-permission android:name="android.permission.ANSWER_PHONE_CALLS" />',
         '    <uses-permission android:name="android.permission.ANSWER_PHONE_CALLS" />\n    <uses-permission android:name="android.permission.CALL_COMPANION_APP" />', "CALL_COMPANION_APP")
m = once(m, 'android:label="@string/s_sender_name"', 'android:label="SIMBridge"', "Android label")
mp.write_text(m)

gp = ROOT / "android/app/build.gradle.kts"
g = gp.read_text()
g = once(g, 'applicationId = "app.ezcall.android"', 'applicationId = "com.simbridge.gateway"', "applicationId")
g = once(g, 'versionCode = 62', 'versionCode = 21', "versionCode")
g = once(g, 'versionName = "0.1.60"', 'versionName = "0.1.21"', "versionName")
gp.write_text(g)
ap = ROOT / "android/app/src/main/java/app/ezcall/android/CallAudio.kt"
ap.write_text(once(ap.read_text(), r'app\\.ezcall\\.android-', r'com\\.simbridge\\.gateway-', "root helper package path"))
tp = ROOT / "android/app/src/test/java/app/ezcall/android/ShizukuAudioLauncherTest.kt"
t = tp.read_text()
old_fixture = 'val apk = "/data/app/~~app=/app.ezcall.android-abc==/base.apk"'
if t.count(old_fixture) != 2: raise SystemExit(f"SIMBridge package path test fixtures: expected 2, found {t.count(old_fixture)}")
t = t.replace(old_fixture, 'val apk = "/data/app/~~app=/com.simbridge.gateway-abc==/base.apk"')
t = once(t, 'apk.replace("ezcall", "another")', 'apk.replace("com.simbridge.gateway", "com.another.gateway")', "SIMBridge package rejection test")
tp.write_text(t)

mainp = ROOT / "android/app/src/main/java/app/ezcall/android/MainActivity.kt"
main = mainp.read_text()
main = once(main, '''    private val requestPhoneRole = registerForActivityResult(androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult()) {
        RelayState.refreshSharing?.invoke()
        renderSharing()
    }

''', '', "ROLE_DIALER result launcher")
start = main.find('        if (!inGuide && Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {\n            val roles = getSystemService(android.app.role.RoleManager::class.java)')
end = main.find('        addSharingActions(panel, inGuide)', start)
if start < 0 or end < 0: raise SystemExit("default-dialer role UI block not found")
main = main[:start] + main[end:]
main, n = re.subn(r'\s*if \(!inGuide && RelayState\.handsetAudioCallId != null\) \{\s*panel\.addView\(outlineButton\(getString\(R\.string\.s_relay_open_call_audio\)\) \{.*?\n\s*\}, space\(top = 12\)\)\s*\}', '', main, count=1, flags=re.S)
if n != 1: raise SystemExit("replacement call-screen shortcut not found")
mainp.write_text(main)

# If the initial pairing registration could not discover adbd, retry from the explicit audio setup screen.
main = mainp.read_text()
main = once(main, '            val result = runCatching { CallAudio.Setup.start(context, connectPort, method, enableAudio, onRootGranted) }',
'''            val result = runCatching {
                if (method == CallAudio.Setup.Method.WIRELESS) {
                    val pkg = context.packageName
                    val registration = LocalAdb.shell(context,
                        "set -e; appops set $pkg MANAGE_ONGOING_CALLS allow; " +
                        "cmd telecom add-or-remove-call-companion-app $pkg 0; " +
                        "cmd telecom add-or-remove-call-companion-app $pkg 1; " +
                        "echo SIMBRIDGE_COMPANION_READY", connectPort)
                    check(registration.contains("SIMBRIDGE_COMPANION_READY")) { "Call Companion registration failed" }
                }
                CallAudio.Setup.start(context, connectPort, method, enableAudio, onRootGranted)
            }''', "audio setup companion retry")
mainp.write_text(main)

sp = ROOT / "android/app/src/main/java/app/ezcall/android/SenderInCallService.kt"
s = sp.read_text().replace('import android.app.role.RoleManager\n', '')
s = s.replace('import android.telecom.VideoProfile\n', 'import android.telecom.VideoProfile\nimport android.telecom.TelecomManager\n')
s = once(s, '''    override fun onBringToForeground(showDialpad: Boolean) {
        startActivity(callScreen().putExtra(SHOW_DIALPAD, showDialpad))
    }''', '    // Samsung Phone owns the handset in-call UI.\n    override fun onBringToForeground(showDialpad: Boolean) = Unit', "non-UI service")
s = once(s, '        val open = PendingIntent.getActivity(this, 0, callScreen(), PendingIntent.FLAG_IMMUTABLE)',
        '        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)', "notification target")
s = once(s, '            .apply { if (ringing != null) setFullScreenIntent(open, true) }', '', "full screen intent")
s = once(s, '    private fun callScreen() = Intent(this, SenderDialerActivity::class.java).setAction(SHOW_CALL)\n        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)\n\n', '', "custom call screen")
s = once(s, '''        fun roleHeld(context: Context) = Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q &&
            context.getSystemService(RoleManager::class.java)?.isRoleHeld(RoleManager.ROLE_DIALER) == true''',
'''        fun hasCompanionAccess(context: Context): Boolean = Build.VERSION.SDK_INT >= Build.VERSION_CODES.S &&
            runCatching { context.getSystemService(TelecomManager::class.java).hasManageOngoingCallsPermission() }
                .getOrDefault(false)''', "Telecom access")
s = s.replace('SenderInCallService.roleHeld(context)', 'SenderInCallService.hasCompanionAccess(context)')
sp.write_text(s)
cp = ROOT / "android/app/src/main/java/app/ezcall/android/SenderCallControls.kt"
cp.write_text(cp.read_text().replace('SenderInCallService.roleHeld(context)', 'SenderInCallService.hasCompanionAccess(context)'))
dp = ROOT / "android/app/src/main/java/app/ezcall/android/SenderDialerActivity.kt"
dp.write_text(dp.read_text().replace('SenderInCallService.roleHeld(this)', 'SenderInCallService.hasCompanionAccess(this)'))

wp = ROOT / "android/app/src/main/java/app/ezcall/android/WirelessPairing.kt"
w = once(wp.read_text(), '''                        preferences(context).edit().putBoolean("paired", true).apply()
                        notifications.notify(NOTICE_ID, notification(context,
                            context.ezcallContext().getString(R.string.s_wireless_success)).setAutoCancel(true).build())''',
'''                        preferences(context).edit().putBoolean("paired", true).apply()
                        val pkg = context.packageName
                        val companion = runCatching {
                            LocalAdb.shell(context,
                                "set -e; appops set $pkg MANAGE_ONGOING_CALLS allow; " +
                                "cmd telecom add-or-remove-call-companion-app $pkg 0; " +
                                "cmd telecom add-or-remove-call-companion-app $pkg 1; " +
                                "echo SIMBRIDGE_COMPANION_READY")
                        }.getOrElse { "Call Companion provisioning failed" }
                        val message = if (companion.contains("SIMBRIDGE_COMPANION_READY"))
                            "Wireless debugging paired; Call Companion provisioned. Samsung Phone remains default."
                        else "Wireless debugging paired, but Call Companion provisioning needs attention."
                        notifications.notify(NOTICE_ID, notification(context, message).setAutoCancel(true).build())''', "one-time companion provisioning")
wp.write_text(w)

ip = ROOT / "ios/ezcall/Info.plist"
with ip.open("rb") as f: info = plistlib.load(f)
info["CFBundleDisplayName"] = "SIMBridge"
info["CFBundleName"] = "SIMBridge"
info.pop("NSLocalNetworkUsageDescription", None)
with ip.open("wb") as f: plistlib.dump(info, f, sort_keys=False)
for child in (ROOT / "ios/ezcallWidgets/Info.plist", ROOT / "ios/ezcallAutoFill/Info.plist"):
    if child.exists():
        with child.open("rb") as f: data = plistlib.load(f)
        data["CFBundleDisplayName"] = "SIMBridge"
        with child.open("wb") as f: plistlib.dump(data, f, sort_keys=False)

rp = ROOT / "ios/ezcall/RelayController.swift"
r = once(rp.read_text(), '        let lanPCM = session != nil && start.lan_pcm_10 == true',
         '        let lanPCM = false // SIMBridge uses authenticated BLE for all call audio.', "BLE-only PCM")
r, n = re.subn(r'            if audioSession != nil, let hosts = start\.lan_hosts, let port = start\.lan_port \{.*?\n            \}', '', r, count=1, flags=re.S)
if n != 1: raise SystemExit("optional Wi-Fi audio path not found")
rp.write_text(r)

assert "android.permission.CALL_COMPANION_APP" in m
assert "android.intent.action.DIAL" not in m and "IN_CALL_SERVICE_UI" not in m
assert "ROLE_DIALER" not in main and "createRequestRoleIntent" not in main
assert "hasManageOngoingCallsPermission" in s
assert 'applicationId = "com.simbridge.gateway"' in g
print("SIMBridge EZcall overlay applied.")
