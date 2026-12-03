#!/usr/bin/env python3
from pathlib import Path
import re, xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[2]/"upstream"/"tether"
MANIFEST=ROOT/"android/app/src/main/AndroidManifest.xml"
MAIN=ROOT/"android/app/src/main/java/app/tether/ui/MainActivity.kt"
CALLS=ROOT/"android/app/src/main/java/app/tether/telecom/Calls.kt"
STRINGS=ROOT/"android/app/src/main/res/values/strings.xml"
GRADLE=ROOT/"android/app/build.gradle.kts"
def once(t,a,b,label):
    n=t.count(a)
    if n!=1: raise SystemExit(f"{label}: expected 1 anchor, found {n}")
    return t.replace(a,b,1)

m=MANIFEST.read_text()
m=re.sub(r'(<activity\s+android:name="\.ui\.DialerActivity"[^>]*>).*?(</activity>)',
         r'\1\n            <intent-filter>\n                <action android:name="android.intent.action.MAIN" />\n            </intent-filter>\n        \2',m,count=1,flags=re.S)
m=re.sub(r'(<activity\s+android:name="\.ui\.DialerActivity")\s+android:exported="true"',r'\1 android:exported="false"',m,count=1)
m=re.sub(r'\s*<service\s+android:name="\.telecom\.TetherScreeningService".*?</service>','',m,count=1,flags=re.S)
m=re.sub(r'\s*<receiver\s+android:name="\.telecom\.MissedCallReceiver".*?</receiver>','',m,count=1,flags=re.S)
m=re.sub(r'\s*<meta-data android:name="android.telecom.IN_CALL_SERVICE_UI"[^>]*/>','',m,count=1)
m=once(m,'    <uses-permission android:name="android.permission.INTERNET" />',
       '    <uses-permission android:name="android.permission.CALL_COMPANION_APP" />\n    <uses-permission android:name="android.permission.INTERNET" />',"manifest permission")
ET.fromstring(m); MANIFEST.write_text(m)

s=MAIN.read_text()
s=once(s,'''            Step(R.drawable.ic_ui_call, getString(R.string.ui_step_dialer_title), getString(R.string.ui_step_dialer_body),
                getString(R.string.ui_set_default), app.sims.isDialer()) { requestDialerRole() },''',
'''            Step(R.drawable.ic_ui_call, getString(R.string.simbridge_companion_title), getString(R.string.simbridge_companion_body),
                getString(R.string.simbridge_companion_action), isCallCompanion()) { requestCallCompanionRole() },''',"setup step")
s=once(s,'''        if (next == 1 && !app.sims.isDialer()) dialerRequestMessage?.let {
            content.addView(text(getString(it), 12f, R.color.warn), LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        }''',
'''        if (next == 1 && !isCallCompanion()) callCompanionRequestMessage?.let {
            content.addView(text(getString(it), 12f, R.color.warn), LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        }''',"setup message")
start=s.index('    // ------------------------------------------------------------------ default phone app')
end=s.index('    private companion object {',start)
replacement='''    // ------------------------------------------------------------------ Call Companion (never the default dialer)
    private var callCompanionRequestMessage: Int? = null
    private fun isCallCompanion(): Boolean = if (Build.VERSION.SDK_INT >= 29) {
        runCatching { getSystemService(RoleManager::class.java)?.isRoleHeld(ROLE_CALL_COMPANION) == true }.getOrDefault(false)
    } else false

    @Suppress("DEPRECATION")
    private fun requestCallCompanionRole() {
        if (Build.VERSION.SDK_INT < 29) {
            callCompanionRequestMessage = R.string.simbridge_companion_unavailable
            render()
            return
        }
        try {
            val roles = getSystemService(RoleManager::class.java)
            if (roles == null || !roles.isRoleAvailable(ROLE_CALL_COMPANION)) {
                callCompanionRequestMessage = R.string.simbridge_companion_unavailable
                render()
                return
            }
            callCompanionRequestMessage = null
            startActivityForResult(roles.createRequestRoleIntent(ROLE_CALL_COMPANION), REQUEST_CALL_COMPANION)
        } catch (e: RuntimeException) {
            Log.w("Tether", "Could not open Call Companion role request", e)
            callCompanionRequestMessage = R.string.simbridge_companion_request_failed
            render()
        }
    }

    @Deprecated("The platform role request uses the Activity result API.")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQUEST_CALL_COMPANION) return
        val held = isCallCompanion()
        Log.i("Tether", "Call Companion result=" + resultCode + " held=" + held +
            " sdk=" + Build.VERSION.SDK_INT + "; defaultDialer=" + app.sims.isDialer())
        callCompanionRequestMessage = when {
            held -> null
            resultCode == Activity.RESULT_OK -> R.string.simbridge_companion_unconfirmed
            else -> R.string.simbridge_companion_not_granted
        }
        render()
        if (held) app.hub.refresh()
    }

'''
s=s[:start]+replacement+s[end:]
s=once(s,'        const val REQUEST_DIALER_ROLE = 2',
       '        const val REQUEST_CALL_COMPANION = 3\n        const val ROLE_CALL_COMPANION = "android.app.role.CALL_COMPANION_APP"',"role constants")
MAIN.write_text(s)

c=CALLS.read_text()
c=once(c,'''        // A call dialed on this phone itself (Tether's dial pad, Samsung's, a tel: link) opens the call screen at once,
        // as any phone app does: the notification's full-screen intent does that only while the phone is locked. Not
        // for a client's dial (the client has the call), an MMI code (telephony shows its answer) or the test line.
        val info = CallRegistry.info(call)
        if (call.isOutgoing() && !CallScreen.isMmi(info.num) && !CallRegistry.isTestCall(this, info.cid) &&
            runCatching { (application as TetherApp).hub.callOnPhone() }.getOrDefault(true)) openCallScreen(false)''',
'''        // SIMBridge is a Call Companion: Samsung Phone remains responsible for the on-device in-call UI.
        // The companion forwards call state/actions to the paired iPhone and never opens a replacement call screen.''',"call UI")
c=once(c,'''    /** Telecom's "show the call screen" (another app's in-call button, TelecomManager.showInCallScreen). */
    override fun onBringToForeground(showDialpad: Boolean) = openCallScreen(showDialpad)

    private fun openCallScreen(keypad: Boolean) {
        runCatching {
            startActivity(Intent(this, CallActivity::class.java).putExtra("keypad", keypad).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }.onFailure { Log.w(CallRegistry.TAG, "call screen not opened: \${it.javaClass.simpleName}") }
    }''',
'''    /** Samsung Phone owns the in-call UI; this companion never replaces it. */
    override fun onBringToForeground(showDialpad: Boolean) { }''',"foreground UI")
CALLS.write_text(c)

tree=ET.parse(STRINGS); root=tree.getroot()
for k,v in {
"simbridge_companion_title":"Connect call companion",
"simbridge_companion_body":"Allow SIMBridge to relay call status and controls to your paired iPhone. Samsung Phone remains your default phone app and keeps its call screen.",
"simbridge_companion_action":"Enable companion",
"simbridge_companion_unavailable":"This Android version does not expose the Call Companion role.",
"simbridge_companion_request_failed":"Android could not open the Call Companion permission screen.",
"simbridge_companion_unconfirmed":"Android did not confirm the Call Companion role. Samsung Phone remains unchanged.",
"simbridge_companion_not_granted":"Call Companion access was not enabled. Samsung Phone remains unchanged."
}.items():
    if root.find(f"string[@name='{k}']") is None: ET.SubElement(root,"string",{"name":k}).text=v
ET.indent(tree,space="    "); tree.write(STRINGS,encoding="utf-8",xml_declaration=True)

g=GRADLE.read_text()
if 'applicationIdSuffix += ".simbridge"' not in g:
    marker='    buildTypes {'
    if marker not in g: raise SystemExit("buildTypes block missing")
    g=g.replace(marker,marker+'\n        release {\n            applicationIdSuffix += ".simbridge"\n            versionNameSuffix = "-simbridge-companion"\n        }',1)
GRADLE.write_text(g)
assert "ROLE_DIALER" not in MAIN.read_text()
assert "IN_CALL_SERVICE_UI" not in MANIFEST.read_text()
assert "android.permission.CALL_COMPANION_APP" in MANIFEST.read_text()
print("SIMBridge Call Companion patch applied and static checks passed.")
