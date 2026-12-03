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
m=re.sub(r'<activity\s+android:name="\.ui\.DialerActivity"[^>]*>.*?</activity>',
         '<activity android:name=".ui.DialerActivity" android:exported="false" />',m,count=1,flags=re.S)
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
c=CALLS.read_text()
c,n=re.subn(r'    /\*\* Telecom.*?private fun openCallScreen\(keypad: Boolean\) \{.*?\n    \}', 
'''    /** Samsung Phone owns the in-call UI; this companion never replaces it. */
    override fun onBringToForeground(showDialpad: Boolean) { }''', c, count=1, flags=re.S)
if n!=1: raise SystemExit(f"call screen patch expected one block, found {n}")
CALLS.write_text(c)

# Keep the companion's ongoing notification non-intrusive: Samsung Phone owns the call UI.
c=CALLS.read_text()
old='''        val open = PendingIntent.getActivity(this, 1, Intent(this, CallActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE)
        // The pop-up: the same screen, marked as opened by itself so it closes again once the call is bridged and the
        // owner chose not to see it. The ongoing call notification (with its buttons) stays either way.
        val popup = PendingIntent.getActivity(this, 5, Intent(this, CallActivity::class.java).putExtra("auto", true)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE)
        val showScreen = runCatching { (application as TetherApp).hub.showsCallScreen() }.getOrDefault(true)
        val callStyle = CallNotice.usesCallStyle(Build.VERSION.SDK_INT, fullScreen = showScreen)
        try {
            nm.notify(NOTIF_CALL, callNotification(info, open, popup.takeIf { showScreen }, callStyle))
        } catch (e: RuntimeException) {
            // Never let the notification end the app: its Bluetooth link and the call's audio go with it (issue #43).
            Log.w(CallRegistry.TAG, "call notification refused: ${e.message}")
            if (callStyle) runCatching { nm.notify(NOTIF_CALL, callNotification(info, open, popup.takeIf { showScreen }, false)) }
        }'''
new='''        val open = PendingIntent.getActivity(this, 1, Intent(this, app.tether.ui.MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE)
        try {
            nm.notify(NOTIF_CALL, callNotification(info, open, null, false))
        } catch (e: RuntimeException) {
            Log.w(CallRegistry.TAG, "companion call notification refused: " + e.message)
        }'''
c=once(c,old,new,"non-UI call notification")
old_answer='''    /** Answer opens the call screen (over the lock screen too: showWhenLocked), as every phone app does. */
    private fun answerAction(cid: String) = PendingIntent.getActivity(this, 3,
        Intent(this, CallActivity::class.java).putExtra("action", "answer").putExtra("cid", cid)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)'''
new_answer='''    /** Answer through Telecom without launching a replacement in-call screen. */
    private fun answerAction(cid: String) = PendingIntent.getBroadcast(this, 3,
        Intent(this, CallActionReceiver::class.java).putExtra("action", "answer").putExtra("cid", cid),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)'''
c=once(c,old_answer,new_answer,"notification answer action")
c=once(c,'''            "decline" -> CallRegistry.reject(cid)
            "end" -> CallRegistry.end(cid)''',
'''            "answer" -> CallRegistry.answer(cid)
            "decline" -> CallRegistry.reject(cid)
            "end" -> CallRegistry.end(cid)''',"notification answer receiver")
CALLS.write_text(c)

for values_file in (ROOT/"android/app/src/main/res").glob("values*/strings.xml"):
    vt=ET.parse(values_file); vr=vt.getroot()
    app_name=vr.find("string[@name='app_name']")
    if app_name is not None:
        app_name.text="SIMBridge"
        ET.indent(vt,space="    ")
        vt.write(values_file,encoding="utf-8",xml_declaration=True)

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
    g=g.replace('        release {','        release {\n            applicationIdSuffix = ".simbridge"\n            versionNameSuffix = "-simbridge-companion"',1)
GRADLE.write_text(g)
assert "ROLE_DIALER" not in MAIN.read_text()
assert "IN_CALL_SERVICE_UI" not in MANIFEST.read_text()
assert "android.permission.CALL_COMPANION_APP" in MANIFEST.read_text()
print("SIMBridge Call Companion patch applied and static checks passed.")
