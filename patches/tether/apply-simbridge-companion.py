#!/usr/bin/env python3
"""Apply an isolated, reproducible SIMBridge Call Companion overlay to pinned Tether 1.3.3."""
from pathlib import Path
import re, xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]/"upstream"/"tether"
MANIFEST=ROOT/"android/app/src/main/AndroidManifest.xml"
MAIN=ROOT/"android/app/src/main/java/app/tether/ui/MainActivity.kt"
CALLS=ROOT/"android/app/src/main/java/app/tether/telecom/Calls.kt"
ADB=ROOT/"android/app/src/main/java/app/tether/adb/Adb.kt"
STRINGS=ROOT/"android/app/src/main/res/values/strings.xml"
GRADLE=ROOT/"android/app/build.gradle.kts"
CRYPTO=ROOT/"android/core/src/main/java/app/tether/core/Crypto.kt"
PHONE_TEST=ROOT/"android/app/src/test/java/app/tether/screens/PhoneMainScreenTest.kt"
VECTORS=ROOT/"protocol/vectors.json"
REPORT=ROOT/"android/core/src/main/java/app/tether/core/Report.kt"
REPORT_TEST=ROOT/"android/core/src/test/java/app/tether/core/ReportTest.kt"
SCREEN=ROOT/"android/app/src/main/java/app/tether/ui/Screen.kt"
CALL_TEST=ROOT/"android/app/src/test/java/app/tether/screens/PhoneCallScreenTest.kt"
HELPER_MAIN=ROOT/"android/helper/src/main/java/app/tether/helper/HelperMain.kt"
HELPER_BRIDGE=ROOT/"android/app/src/main/java/app/tether/audio/HelperBridge.kt"
CALL_AUDIO=ROOT/"android/helper/src/main/java/app/tether/helper/CallAudio.kt"
VENDOR_TEST=ROOT/"android/helper/src/test/java/app/tether/helper/VendorKeysTest.kt"
ADB_FILE=ROOT/"android/app/src/main/java/app/tether/adb/Adb.kt"
HELPER_LIFE=ROOT/"android/app/src/main/java/app/tether/adb/HelperLife.kt"
HELPER_LIFE_TEST=ROOT/"android/app/src/test/java/app/tether/adb/HelperLifeTest.kt"
LINK_SERVICE=ROOT/"android/app/src/main/java/app/tether/link/LinkService.kt"
CONNECT_ORDER=ROOT/"android/app/src/main/java/app/tether/adb/ConnectOrder.kt"
CONNECT_ORDER_TEST=ROOT/"android/app/src/test/java/app/tether/AdbConnectOrderTest.kt"
STRINGS_FA=ROOT/"android/app/src/main/res/values-fa/strings.xml"

def once(t,a,b,label):
    n=t.count(a)
    if n!=1: raise SystemExit(f"{label}: expected exactly one anchor, found {n}")
    return t.replace(a,b,1)

# No system dialer role, no ACTION_DIAL entry point, no replacement in-call UI.
m=MANIFEST.read_text()
m=re.sub(r'<activity\s+android:name="\.ui\.DialerActivity"[^>]*>.*?</activity>',
         '<activity android:name=".ui.DialerActivity" android:exported="false" />',m,count=1,flags=re.S)
m=re.sub(r'\s*<service\s+android:name="\.telecom\.TetherScreeningService".*?</service>','',m,count=1,flags=re.S)
m=re.sub(r'\s*<receiver\s+android:name="\.telecom\.MissedCallReceiver".*?</receiver>','',m,count=1,flags=re.S)
m=re.sub(r'\s*<meta-data android:name="android.telecom.IN_CALL_SERVICE_UI"[^>]*/>','',m,count=1)
m=once(m,'    <uses-permission android:name="android.permission.INTERNET" />',
       '    <uses-permission android:name="android.permission.CALL_COMPANION_APP" />\n    <uses-permission android:name="android.permission.INTERNET" />',"Call Companion permissions")
ET.fromstring(m)
MANIFEST.write_text(m)

# Remove the default-dialer onboarding step and its RoleManager request entirely.
s=MAIN.read_text()
s=once(s,'    private var dialerRequestMessage: Int? = null\n','',"dialer message state")
s=once(s,'''            Step(R.drawable.ic_ui_call, getString(R.string.ui_step_dialer_title), getString(R.string.ui_step_dialer_body),
                getString(R.string.ui_set_default), app.sims.isDialer()) { requestDialerRole() },
''','',"default dialer setup step")
s=once(s,'''        if (next == 1 && !app.sims.isDialer()) dialerRequestMessage?.let {
            content.addView(text(getString(it), 12f, R.color.warn), LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        }
''','',"default dialer setup message")
start=s.index('    // ------------------------------------------------------------------ default phone app')
end=s.index('    private companion object {',start)
s=s[:start]+s[end:]
s=once(s,'        const val REQUEST_DIALER_ROLE = 2\n','',"default dialer request constant")
MAIN.write_text(s)

# Telecom companion is a non-UI InCallService. Never open a second on-device call screen.
c=CALLS.read_text()
c=once(c,'''        // A call dialed on this phone itself (Tether's dial pad, Samsung's, a tel: link) opens the call screen at once,
        // as any phone app does: the notification's full-screen intent does that only while the phone is locked. Not
        // for a client's dial (the client has the call), an MMI code (telephony shows its answer) or the test line.
        val info = CallRegistry.info(call)
        if (call.isOutgoing() && !CallScreen.isMmi(info.num) && !CallRegistry.isTestCall(this, info.cid) &&
            runCatching { (application as TetherApp).hub.callOnPhone() }.getOrDefault(true)) openCallScreen(false)''',
'''        // SIMBridge is a Call Companion: Samsung Phone remains responsible for the on-device in-call UI.
        // The companion forwards call state/actions to the paired iPhone and never opens a replacement call screen.''',
"outgoing call UI")
# Anchor the exact Telecom foreground comment so no earlier CallRegistry method can be swallowed.
pattern=r'    /\*\* Telecom\'s "show the call screen".*?    private fun openCallScreen\(keypad: Boolean\) \{.*?\n    \}'
c,n=re.subn(pattern,'''    /** Samsung Phone owns the in-call UI; this companion never replaces it. */
    override fun onBringToForeground(showDialpad: Boolean) { }''',c,count=1,flags=re.S)
if n!=1: raise SystemExit(f"foreground UI patch expected one exact block, found {n}")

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
c=once(c,old,new,"non-fullscreen call notification")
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

# Grant the non-default-dialer companion app-op and reconcile the Telecom test allowlist at bootstrap.
a=ADB.read_text()
a=once(a,'''            sb.append(adb.shell("pm grant $pkg android.permission.WRITE_SECURE_SETTINGS 2>&1"))''',
'''            sb.append(adb.shell("pm grant $pkg android.permission.WRITE_SECURE_SETTINGS 2>&1"))
            sb.append(adb.shell("cmd appops set $pkg ACCESS_RESTRICTED_SETTINGS allow 2>&1"))
            sb.append(allowCallCompanion(ctx, adb))''',"bootstrap companion setup")
anchor='''        /** Scheduled texts on time: exact alarms ("Alarms & reminders", off by default from Android 14), through adb. */'''
insert='''        /**
         * iTell-style Call Companion provisioning: CALL_COMPANION_APP is declared in the manifest;
         * shell grants MANAGE_ONGOING_CALLS app-op and adds the package to Telecom's companion allowlist.
         * The Telecom test allowlist is reconciled at each explicit bootstrap; remove-then-add avoids duplicate entries.
         */
        fun allowCallCompanion(ctx: Context, adb: Adb = get(ctx)): String {
            val pkg = ctx.packageName
            return try {
                val appOp = adb.shell("appops set $pkg MANAGE_ONGOING_CALLS allow 2>&1; echo __exit:$?")
                if (!appOp.contains("__exit:0")) return "companion app-op failed: $appOp"
                // This Telecom command is a shell/test override and its in-memory allowlist can be lost
                // when Telecom restarts, not only on reboot. Remove then add to keep one entry and reconcile it.
                val remove = adb.shell("cmd telecom add-or-remove-call-companion-app $pkg 0 2>&1; echo __exit:$?")
                if (!remove.contains("__exit:0")) return "Telecom companion allowlist cleanup failed: $remove"
                val telecom = adb.shell("cmd telecom add-or-remove-call-companion-app $pkg 1 2>&1; echo __exit:$?")
                if (telecom.contains("__exit:0")) {
                    "companion app-op and Telecom allowlist reconciled"
                } else {
                    "Telecom companion allowlist failed: $telecom"
                }
            } catch (t: Throwable) {
                "companion provisioning failed: ${t.message}"
            }
        }

'''
a=once(a,anchor,insert+anchor,"companion provisioner insertion")
ADB.write_text(a)

# Harden the shell helper launch: use an explicit process identity and keep its auth token out of argv.
hm=HELPER_MAIN.read_text()
hm=once(hm,'''                "serve" -> Server(args[1].toInt(), args[2]).serveForever()''',
'''                "serve" -> {
                    val port = args.getOrNull(1)?.toIntOrNull() ?: error("missing helper port")
                    val packageName = System.getenv("SIMBRIDGE_PACKAGE").orEmpty()
                    val version = System.getenv("SIMBRIDGE_VERSION") ?: "unknown"
                    val token = System.getenv("SIMBRIDGE_TOKEN") ?: args.getOrNull(2)
                        ?: error("missing helper authentication token")
                    require(packageName.isEmpty() || packageName.matches(Regex("[A-Za-z0-9_.]+"))) { "invalid SIMBridge package identity" }
                    require(token.matches(Regex("[0-9a-f]{32}"))) { "invalid helper authentication token" }
                    ShellEnv.log("SIMBridge shell helper $version for ${packageName.ifEmpty { "legacy" }}")
                    Server(port, token).serveForever()
                }''',"shell helper environment authentication")
HELPER_MAIN.write_text(hm)

hb=HELPER_BRIDGE.read_text()
hb=once(hb,'''    fun launchCommand(): String {
        val apk = ctx.applicationInfo.sourceDir
        // Any older helper (previous install or token) is stopped first so the new one can take the port. The class
        // name is spelled through a variable so pkill never matches this launching shell itself.
        return "pkill -f 'app[.]tether[.]helper[.]HelperMain serve' 2>/dev/null; sleep 0.3; " +
            "(M=HelperMain; setsid sh -c \\"CLASSPATH=$apk exec app_process / app.tether.helper.\\$M serve $port $token\\" " +
            "</dev/null >/data/local/tmp/tether-helper.log 2>&1 &); sleep 1; echo launched"
    }''',
'''    fun launchCommand(): String {
        val apk = ctx.applicationInfo.sourceDir
        val version = runCatching { ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName }
            .getOrNull()?.replace(Regex("[^A-Za-z0-9._+-]"), "_") ?: "unknown"
        // Any older helper (previous install or token) is stopped first. The auth token is inherited through the
        // environment, not exposed in the helper process command line; --nice-name gives it a stable identity.
        return "pkill -f 'app[.]tether[.]helper[.]HelperMain serve' 2>/dev/null; sleep 0.3; " +
            "(M=HelperMain; export SIMBRIDGE_PACKAGE='${ctx.packageName}'; export SIMBRIDGE_VERSION='$version'; export SIMBRIDGE_TOKEN='$token'; " +
            "CLASSPATH='$apk' setsid app_process /system/bin --nice-name=simbridge_shell app.tether.helper.\\$M serve $port " +
            "</dev/null >/data/local/tmp/simbridge-helper.log 2>&1 &); sleep 1; echo launched"
    }''',"shell helper launch command")
HELPER_BRIDGE.write_text(hb)

# Samsung audio route parity with iTell: VOICE_DOWNLINK capture and guarded CALL_ASSISTANT injection.
ca=CALL_AUDIO.read_text()
ca=once(ca,'''    val captureMethods: List<String> get() = captureMethodsFor(Build.VERSION.SDK_INT)
    val injectMethods: List<String> get() = injectMethodsFor(Build.VERSION.SDK_INT) { interceptInjectDead }''',
'''    val captureMethods: List<String> get() = captureMethodsFor(Build.VERSION.SDK_INT, Build.MANUFACTURER.equals("samsung", true))
    val injectMethods: List<String> get() = injectMethodsFor(Build.VERSION.SDK_INT, Build.MANUFACTURER.equals("samsung", true)) { interceptInjectDead }''',
"Samsung audio method selection")
ca=once(ca,'''    fun captureMethodsFor(sdk: Int): List<String> = when {
        sdk >= FULL_SDK_AUDIO -> listOf("intercept", "voice_downlink", "telephony_rx", "voice_call")
        sdk >= MIN_SDK_AUDIO -> listOf("voice_downlink", "voice_call", "telephony_rx")
        else -> emptyList()
    }

    /** [injectMethods] on Android [sdk], best first; [interceptDead] is asked only on 13+. */
    fun injectMethodsFor(sdk: Int, interceptDead: () -> Boolean): List<String> = when {
        sdk >= FULL_SDK_AUDIO -> UplinkRoutes.injectOrder(listOf("intercept", "telephony_tx", "policy_mix"), interceptDead())
        sdk >= MIN_SDK_AUDIO -> listOf("telephony_tx")
        else -> emptyList()
    }''',
'''    fun captureMethodsFor(sdk: Int, samsung: Boolean = false): List<String> = when {
        sdk >= FULL_SDK_AUDIO && samsung -> listOf("voice_downlink", "intercept", "telephony_rx", "voice_call")
        sdk >= FULL_SDK_AUDIO -> listOf("intercept", "voice_downlink", "telephony_rx", "voice_call")
        sdk >= MIN_SDK_AUDIO -> listOf("voice_downlink", "voice_call", "telephony_rx")
        else -> emptyList()
    }

    /** [injectMethods] on Android [sdk], best first; [interceptDead] is asked only on 13+. */
    fun injectMethodsFor(sdk: Int, samsung: Boolean = false, interceptDead: () -> Boolean): List<String> = when {
        sdk >= 34 && samsung -> UplinkRoutes.injectOrder(listOf("call_assistant", "intercept", "telephony_tx", "policy_mix"), interceptDead())
        sdk >= FULL_SDK_AUDIO -> UplinkRoutes.injectOrder(listOf("intercept", "telephony_tx", "policy_mix"), interceptDead())
        sdk >= MIN_SDK_AUDIO -> listOf("telephony_tx")
        else -> emptyList()
    }''',"Samsung call-audio route order")
ca=once(ca,'if (method != "telephony_tx") return openInjectOnce(method, rate, bufferMs, lowLatency = false)',
'''if (method !in listOf("telephony_tx", "call_assistant")) return openInjectOnce(method, rate, bufferMs, lowLatency = false)''',
"call assistant route validation")
ca=once(ca,'''            "telephony_tx" -> buildTrack(rate, AudioAttributes.USAGE_MEDIA, lowLatency = lowLatency).also { t ->
                val dev = telephonyDevice(true) ?: run { t.release(); error("no telephony output device") }
                if (!t.setPreferredDevice(dev)) { t.release(); error("setPreferredDevice refused") }
            }''',
'''            // USAGE_CALL_ASSISTANT is hidden system usage 17; setForCallRedirection() is hidden too,
            // so the shell-UID helper invokes that builder method reflectively.
            "call_assistant" -> buildTrack(rate, 17, lowLatency = lowLatency, callRedirection = true).also { t ->
                val dev = telephonyDevice(true) ?: run { t.release(); error("no telephony output device") }
                if (!t.setPreferredDevice(dev)) { t.release(); error("call-assistant setPreferredDevice refused") }
            }
            "telephony_tx" -> buildTrack(rate, AudioAttributes.USAGE_MEDIA, lowLatency = lowLatency).also { t ->
                val dev = telephonyDevice(true) ?: run { t.release(); error("no telephony output device") }
                if (!t.setPreferredDevice(dev)) { t.release(); error("setPreferredDevice refused") }
            }''',"call assistant AudioTrack")
ca=once(ca,'''        if (method == "telephony_tx" && type >= 0 && type != AudioDeviceInfo.TYPE_TELEPHONY) {''',
'''        if ((method == "telephony_tx" && type >= 0 && type != AudioDeviceInfo.TYPE_TELEPHONY) ||
            (method == "call_assistant" && type != AudioDeviceInfo.TYPE_TELEPHONY)) {''',"call assistant route guard")
ca=once(ca,'''    private fun buildTrack(rate: Int, usage: Int, lowLatency: Boolean = true): AudioTrack {
        val min = AudioTrack.getMinBufferSize(rate, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
        return AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(usage)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())''',
'''    private fun buildTrack(rate: Int, usage: Int, lowLatency: Boolean = true, callRedirection: Boolean = false): AudioTrack {
        val min = AudioTrack.getMinBufferSize(rate, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val attributes = AudioAttributes.Builder().setUsage(usage)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
        if (callRedirection) {
            val setter = AudioAttributes.Builder::class.java.getMethod("setForCallRedirection")
            setter.invoke(attributes)
        }
        return AudioTrack.Builder()
            .setAudioAttributes(attributes.build())''',"AudioTrack flags")
CALL_AUDIO.write_text(ca)

vt=VENDOR_TEST.read_text()
vt=once(vt,'''        assertEquals(listOf("intercept", "voice_downlink", "telephony_rx", "voice_call"), CallAudio.captureMethodsFor(33))
        assertEquals(listOf("intercept", "telephony_tx", "policy_mix"), CallAudio.injectMethodsFor(36) { false })''',
'''        assertEquals(listOf("intercept", "voice_downlink", "telephony_rx", "voice_call"), CallAudio.captureMethodsFor(33))
        assertEquals(listOf("voice_downlink", "intercept", "telephony_rx", "voice_call"), CallAudio.captureMethodsFor(37, samsung = true))
        assertEquals(listOf("call_assistant", "intercept", "telephony_tx", "policy_mix"), CallAudio.injectMethodsFor(37, samsung = true) { false })
        assertEquals(listOf("intercept", "telephony_tx", "policy_mix"), CallAudio.injectMethodsFor(36) { false })''',
"Samsung iTell audio profile tests")
CALL_AUDIO.write_text(ca)
VENDOR_TEST.write_text(vt)

# Optional, user-consented classic ADB transport for this boot: allows helper recovery with Wi-Fi/Wireless debugging off.
ad=ADB_FILE.read_text()
ad=once(ad,'''        const val PREF_LEGACY = "adb_legacy"
        const val PREF_LEGACY_PORT = "adb_legacy_port"''',
'''        const val PREF_LEGACY = "adb_legacy"
        const val PREF_LEGACY_PORT = "adb_legacy_port"
        const val PREF_LEGACY_BIND = "adb_legacy_bind"
        const val PREF_ORIG_ADB_ENABLED = "adb_legacy_original_adb_enabled"''',"legacy ADB state keys")
ad=once(ad,'''    private fun discover(type: String, timeoutSec: Long): Pair<String, Int>? {''',
'''    /**
     * Switch the already-paired adbd to classic TCP on loopback. This is opt-in because many Android builds expose
     * port 5555 on every network interface. The mode lasts only until adbd/device restart.
     */
    @Synchronized fun enableTcpKeep(port: Int): String {
        require(port in 1024..65535) { "invalid ADB TCP port" }
        val prefs = (ctx as? TetherApp)?.prefs ?: throw IllegalStateException("app preferences unavailable")
        val alreadyEnabled = prefs.getBoolean(PREF_LEGACY, false)
        if (alreadyEnabled && ensureConnected()) return prefs.getString(PREF_LEGACY_BIND, "already active") ?: "already active"
        if (!ensureConnected()) throw IllegalStateException("pair over Wireless debugging first")
        val previousAdb = Settings.Global.getInt(ctx.contentResolver, Settings.Global.ADB_ENABLED, 0)
        if (!alreadyEnabled) prefs.edit().putInt(PREF_ORIG_ADB_ENABLED, previousAdb).apply()
        val response = runCatching {
            openStream("tcpip:$port").use { stream -> stream.openInputStream().readBytes().toString(Charsets.UTF_8) }
        }.getOrDefault("")
        prefs.edit().putBoolean(PREF_LEGACY, true).putInt(PREF_LEGACY_PORT, port).apply()
        reset()
        val local = get(ctx)
        var connected = false
        for (attempt in 1..12) {
            if (runCatching { local.connect("127.0.0.1", port) }.getOrDefault(false)) {
                connected = true
                break
            }
            Thread.sleep(500)
        }
        if (!connected) {
            prefs.edit().putBoolean(PREF_LEGACY, false).remove(PREF_LEGACY_BIND).remove(PREF_ORIG_ADB_ENABLED).apply()
            reset()
            throw IllegalStateException("adbd did not reopen on 127.0.0.1:$port")
        }
        if (!Settings.Global.putInt(ctx.contentResolver, Settings.Global.ADB_ENABLED, 1)) {
            disableTcpKeep(ctx)
            throw IllegalStateException("could not keep adbd enabled")
        }
        val listeners = runCatching { local.shell("ss -ltn 2>/dev/null | grep ':$port '") }.getOrDefault("unavailable")
        prefs.edit().putString(PREF_LEGACY_BIND, listeners).apply()
        return (response + "\\n" + listeners).trim()
    }

    /** Return adbd to USB mode and restore the ADB-enabled state observed before the user opted in. */
    fun disableTcpKeep(ctx: Context): String {
        val prefs = (ctx.applicationContext as? TetherApp)?.prefs
        val wasEnabled = prefs?.getBoolean(PREF_LEGACY, false) == true
        if (wasEnabled) {
            val adb = get(ctx)
            if (!adb.ensureConnected()) return "adbd not reachable; TCP mode may still be active"
            try { adb.openStream("usb:").close() }
            catch (t: Throwable) { return "could not switch adbd to USB mode: ${t.message}" }
        }
        val original = prefs?.getInt(PREF_ORIG_ADB_ENABLED, -1) ?: -1
        prefs?.edit()?.putBoolean(PREF_LEGACY, false)?.remove(PREF_LEGACY_BIND)?.apply()
        reset()
        if (original >= 0) runCatching { Settings.Global.putInt(ctx.contentResolver, Settings.Global.ADB_ENABLED, original) }
        prefs?.edit()?.remove(PREF_ORIG_ADB_ENABLED)?.apply()
        return "disabled"
    }

    private fun discover(type: String, timeoutSec: Long): Pair<String, Int>? {''',"classic ADB lifecycle")
ADB_FILE.write_text(ad)

hl=HELPER_LIFE.read_text()
hl=once(hl,'''    fun needsWifi(running: Boolean, sdk: Int, usbDebugging: Boolean): Boolean =
        running && ConnectOrder.tlsSupported(sdk) && !usbDebugging''',
'''    fun needsWifi(running: Boolean, sdk: Int, usbDebugging: Boolean, legacy: Boolean = false): Boolean =
        running && ConnectOrder.tlsSupported(sdk) && !usbDebugging && !legacy''',"helper Wi-Fi requirement")
HELPER_LIFE.write_text(hl)

hb=HELPER_BRIDGE.read_text()
hb=once(hb,'''                if (HelperLife.needsWifi(connected, android.os.Build.VERSION.SDK_INT, usb)) put("needsWifi", true)''',
'''                if (HelperLife.needsWifi(connected, android.os.Build.VERSION.SDK_INT, usb, legacy())) put("needsWifi", true)''',
"helper legacy lifecycle status")
HELPER_BRIDGE.write_text(hb)

ht=HELPER_LIFE_TEST.read_text()
ht=once(ht,'''        assertFalse(HelperLife.needsWifi(running = true, sdk = 29, usbDebugging = false))''',
'''        assertFalse(HelperLife.needsWifi(running = true, sdk = 29, usbDebugging = false))
        assertFalse(HelperLife.needsWifi(running = true, sdk = 37, usbDebugging = false, legacy = true))''',
"helper legacy lifecycle test")
HELPER_LIFE_TEST.write_text(ht)

sc=SCREEN.read_text()
sc=once(sc,'''    protected fun enableTcpAdb() {
        val port = tcpPort()
        android.app.AlertDialog.Builder(this).setMessage(getString(R.string.adb_tcp_howto))
            .setPositiveButton(R.string.action_enable) { _, _ ->
                app.prefs.edit().putBoolean(Adb.PREF_LEGACY, true).apply()
                android.widget.Toast.makeText(this, R.string.adb_tcp_connecting, android.widget.Toast.LENGTH_SHORT).show()
                Thread {
                    Adb.reset()
                    val ok = try { Adb.get(this).ensureConnected() } catch (_: Throwable) { false }
                    if (ok) {
                        runCatching { Adb.bootstrap(this) }
                        app.prefs.edit().putBoolean("adb_paired", true).apply()
                        app.hub.helper.ensureRunning(); app.hub.refresh()
                    }
                    main.post {
                        android.widget.Toast.makeText(this, if (ok) getString(R.string.adb_tcp_connected) else getString(R.string.adb_tcp_failed, port),
                            android.widget.Toast.LENGTH_LONG).show()
                        render()
                    }
                }.start()
            }
            .setNegativeButton(android.R.string.cancel, null).show()
    }

    protected fun turnOffTcpAdb() {
        app.prefs.edit().putBoolean(Adb.PREF_LEGACY, false).apply()
        Adb.reset()
        render()
    }''',
'''    protected fun enableTcpAdb() {
        val port = tcpPort()
        android.app.AlertDialog.Builder(this).setMessage(getString(R.string.adb_tcp_howto))
            .setPositiveButton(R.string.action_enable) { _, _ ->
                android.widget.Toast.makeText(this, R.string.adb_tcp_connecting, android.widget.Toast.LENGTH_SHORT).show()
                Thread {
                    val result = runCatching {
                        Adb.get(this).enableTcpKeep(port)
                        runCatching { Adb.bootstrap(this) }
                        app.prefs.edit().putBoolean("adb_paired", true).apply()
                        app.hub.helper.ensureRunning()
                        app.hub.refresh()
                    }.exceptionOrNull()
                    main.post {
                        val msg = if (result == null) getString(R.string.adb_tcp_connected)
                            else getString(R.string.adb_tcp_failed, port) + ": " + (result.message ?: "unknown error")
                        android.widget.Toast.makeText(this, msg, android.widget.Toast.LENGTH_LONG).show()
                        render()
                    }
                }.start()
            }
            .setNegativeButton(android.R.string.cancel, null).show()
    }

    protected fun turnOffTcpAdb() {
        Thread {
            val result = Adb.get(this).disableTcpKeep(this)
            main.post {
                val msg = if (result == "disabled") getString(R.string.adb_tcp_disabled)
                    else getString(R.string.adb_tcp_disable_failed, result)
                android.widget.Toast.makeText(this, msg, android.widget.Toast.LENGTH_LONG).show()
                render()
            }
        }.start()
    }''',"TCP ADB user controls")
SCREEN.write_text(sc)

ls=LINK_SERVICE.read_text()
ls=once(ls,'''class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        Log.i("Tether", "boot/update: ${intent.action}")''',
'''class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED) {
            val prefs = (context.applicationContext as? TetherApp)?.prefs
            val originalAdb = prefs?.getInt(Adb.PREF_ORIG_ADB_ENABLED, -1) ?: -1
            if (originalAdb >= 0) runCatching {
                Settings.Global.putInt(context.contentResolver, Settings.Global.ADB_ENABLED, originalAdb)
            }
            prefs?.edit()
                ?.putBoolean(Adb.PREF_LEGACY, false)
                ?.remove(Adb.PREF_LEGACY_BIND)
                ?.remove(Adb.PREF_ORIG_ADB_ENABLED)
                ?.apply()
        }
        Log.i("Tether", "boot/update: ${intent.action}")''',"clear non-persistent TCP mode after reboot")
LINK_SERVICE.write_text(ls)

for values_file in (STRINGS, STRINGS_FA):
    vt=ET.parse(values_file); vr=vt.getroot()
    texts={
      "adb_tcp_howto": "After one-time ADB pairing, SIMBridge can switch adbd to TCP port 5555 so the helper can restart with Wi-Fi and Wireless debugging off until the next reboot. SECURITY: ADB remains enabled and TCP may listen on every network interface, not just this phone. Only enable it on trusted networks; turn it off before joining an untrusted network. This is optional and is never enabled automatically.",
      "adb_tcp_connected": "ADB remains enabled and TCP is active for this boot. The helper can restart without Wi-Fi; port 5555 may be reachable from other devices on your network.",
      "adb_tcp_failed": "Could not enable local ADB TCP on port %1$d. Pair over Wireless debugging first, then retry.",
      "adb_tcp_disabled": "ADB TCP disabled and the previous ADB state was restored.",
      "adb_tcp_disable_failed": "Could not turn off ADB TCP: %1$s. The port may still be active; reconnect to ADB and retry."
    }
    if values_file == STRINGS_FA:
      texts={
       "adb_tcp_howto":"پس از جفت‌سازی اولیه ADB، سیم‌بریج می‌تواند ADB را روی درگاه TCP شمارهٔ ۵۵۵۵ فعال کند تا تا زمان راه‌اندازی مجدد گوشی، دستیار صوتی بدون Wi‑Fi و Wireless Debugging دوباره اجرا شود. هشدار امنیتی: ADB روشن می‌ماند و این درگاه ممکن است روی همهٔ رابط‌های شبکه قابل دسترسی باشد، نه فقط داخل گوشی. فقط در شبکهٔ مورد اعتماد فعالش کن و پیش از اتصال به شبکهٔ عمومی آن را خاموش کن. این قابلیت اختیاری است و خودکار فعال نمی‌شود.",
       "adb_tcp_connected":"ADB روشن می‌ماند و TCP تا زمان راه‌اندازی مجدد فعال است. دستیار صوتی می‌تواند بدون Wi‑Fi دوباره اجرا شود؛ درگاه ۵۵۵۵ ممکن است از دستگاه‌های دیگر شبکه نیز قابل دسترسی باشد.",
       "adb_tcp_failed":"فعال‌سازی ADB TCP محلی روی درگاه %1$d ممکن نشد. ابتدا از طریق Wireless Debugging جفت‌سازی کن و دوباره تلاش کن.",
       "adb_tcp_disabled":"ADB TCP خاموش شد و وضعیت قبلی ADB بازیابی شد.",
       "adb_tcp_disable_failed":"خاموش‌کردن ADB TCP ممکن نشد: %1$s. ممکن است درگاه هنوز فعال باشد؛ اتصال ADB را برقرار کن و دوباره تلاش کن."
      }
    for name,value in texts.items():
        node=vr.find(f"string[@name='{name}']")
        if node is None:
            node=ET.SubElement(vr, "string", {"name": name})
        node.text=value
    vt.write(values_file,encoding="utf-8",xml_declaration=True)

# Prefer the already-enabled local TCP transport before waiting for a Wireless Debugging mDNS timeout.
co=CONNECT_ORDER.read_text()
co=once(co,'''fun connectInOrder(e: AdbEndpoints, tlsSupported: Boolean, legacyEnabled: Boolean, legacyPort: Int, log: (String) -> Unit = {}): String? {
    if (tlsSupported) {
        try { if (e.connectTls()) return "tls" } catch (t: Throwable) { log("wireless debugging connect failed: ${t.message}") }
    }
    if (legacyEnabled) {
        try { if (e.connectLegacy(legacyPort)) return "legacy" } catch (t: Throwable) { log("TCP adb connect failed: ${t.message}") }
    }
    return null
}''',
'''fun connectInOrder(e: AdbEndpoints, tlsSupported: Boolean, legacyEnabled: Boolean, legacyPort: Int,
                   preferLegacy: Boolean = false, log: (String) -> Unit = {}): String? {
    if (preferLegacy && legacyEnabled) {
        try { if (e.connectLegacy(legacyPort)) return "legacy" } catch (t: Throwable) { log("TCP adb connect failed: ${t.message}") }
    }
    if (tlsSupported) {
        try { if (e.connectTls()) return "tls" } catch (t: Throwable) { log("wireless debugging connect failed: ${t.message}") }
    }
    if (legacyEnabled && !preferLegacy) {
        try { if (e.connectLegacy(legacyPort)) return "legacy" } catch (t: Throwable) { log("TCP adb connect failed: ${t.message}") }
    }
    return null
}''',"legacy-first connection order")
CONNECT_ORDER.write_text(co)

ad=ADB_FILE.read_text()
ad=once(ad,'''        val how = connectInOrder(object : AdbEndpoints {
            override fun connectTls() = autoConnect(ctx, 10_000)
            override fun connectLegacy(port: Int) = connect("127.0.0.1", port)
        }, ConnectOrder.tlsSupported(Build.VERSION.SDK_INT), legacy, port) { Log.i(TAG, it) }''',
'''        val how = connectInOrder(object : AdbEndpoints {
            override fun connectTls() = autoConnect(ctx, 10_000)
            override fun connectLegacy(port: Int) = connect("127.0.0.1", port)
        }, ConnectOrder.tlsSupported(Build.VERSION.SDK_INT), legacy, port, preferLegacy = legacy) { Log.i(TAG, it) }''',
"legacy-first ADB reconnect")
ADB_FILE.write_text(ad)

ct=CONNECT_ORDER_TEST.read_text()
ct=once(ct,'''    @Test fun legacyIsOptIn() {
        val f = Fake(no(), ok())
        assertNull(connectInOrder(f, true, false, 5555))
        assertEquals(listOf("tls"), f.calls)
    }''',
'''    @Test fun legacyIsOptIn() {
        val f = Fake(no(), ok())
        assertNull(connectInOrder(f, true, false, 5555))
        assertEquals(listOf("tls"), f.calls)
    }

    @Test fun optedInLegacyIsTriedBeforeWirelessDebugging() {
        val f = Fake(ok(), ok())
        assertEquals("legacy", connectInOrder(f, true, true, 5555, preferLegacy = true))
        assertEquals(listOf("legacy:5555"), f.calls)
    }

    @Test fun preferredLegacyFallsBackToTls() {
        val f = Fake(ok(), no())
        assertEquals("tls", connectInOrder(f, true, true, 5555, preferLegacy = true))
        assertEquals(listOf("legacy:5555", "tls"), f.calls)
    }''',"legacy-first connection order tests")
CONNECT_ORDER_TEST.write_text(ct)

# Brand all Android app labels as SIMBridge.
for values_file in (ROOT/"android/app/src/main/res").glob("values*/strings.xml"):
    vt=ET.parse(values_file); vr=vt.getroot()
    for node in vr.findall("string"):
        if node.text:
            node.text=node.text.replace("Tether","SIMBridge").replace("tether://pair","simbridge://pair")
    app_name=vr.find("string[@name='app_name']")
    if app_name is not None:
        app_name.text="SIMBridge"
    ET.indent(vt,space="    ")
    vt.write(values_file,encoding="utf-8",xml_declaration=True)

# Keep the historic SIMBridge Android package identity.
g=GRADLE.read_text()
g=once(g,'applicationId = "app.tether.android"','applicationId = "com.simbridge.gateway"',"SIMBridge Android application id")
if 'versionNameSuffix = "-simbridge-companion"' not in g:
    marker='        release {'
    if marker not in g: raise SystemExit("release build type missing")
    g=g.replace(marker,marker+'\n            versionNameSuffix = "-simbridge-companion"',1)
GRADLE.write_text(g)

# Generate SIMBridge QR links while continuing to parse legacy Tether QR links.
pc=CRYPTO.read_text()
pc=once(pc,'const val LINK_PREFIX = "tether://pair?c="','const val LINK_PREFIX = "simbridge://pair?c="',"SIMBridge QR link prefix")
pc=once(pc,'return t.startsWith("tether://pair?") || t.startsWith("tether:pair?") || t.startsWith("tether://pair/?")',
'''return t.startsWith("simbridge://pair?") || t.startsWith("simbridge:pair?") || t.startsWith("simbridge://pair/?") ||
                t.startsWith("tether://pair?") || t.startsWith("tether:pair?") || t.startsWith("tether://pair/?")''',
"legacy QR parser")
CRYPTO.write_text(pc)

# Keep the patched Android tests aligned with the non-dialer setup and SIMBridge identity.
t=PHONE_TEST.read_text()
old='''    @Test fun theDialerStepAsksForTheRoleAndSaysWhenItWasNotGiven() {
        grantAllSetupPerms()
        shadowOf(app.getSystemService(RoleManager::class.java)).addAvailableRole(RoleManager.ROLE_DIALER)
        c.pause(); c.resume(); Screens.idle()
        assertTrue(texts(a).toString(), has(a, s(R.string.ui_step_dialer_title)))
        tap(a, s(R.string.ui_set_default))
        val asked = shadowOf(a).nextStartedActivityForResult
        assertNotNull("the role request opens", asked)
        shadowOf(a).receiveResult(asked.intent, android.app.Activity.RESULT_CANCELED, null)
        Screens.idle()
        assertTrue(texts(a).toString(), has(a, s(R.string.dialer_role_not_granted)))
    }

    @Test fun withoutTheRoleOnThisPhoneItSaysSo() {
        grantAllSetupPerms()
        c.pause(); c.resume(); Screens.idle()
        tap(a, s(R.string.ui_set_default))
        assertTrue(texts(a).toString(), has(a, s(R.string.dialer_role_unavailable)))
    }
'''
new='''    @Test fun setupNeverAsksToBecomeTheDefaultDialer() {
        grantAllSetupPerms()
        c.pause(); c.resume(); Screens.idle()
        assertFalse(texts(a).toString(), has(a, s(R.string.ui_step_dialer_title)))
        assertFalse(texts(a).toString(), has(a, s(R.string.ui_set_default)))
    }
'''
t=once(t,old,new,"remove default dialer tests")
t=once(t,'''        val rm = shadowOf(app.getSystemService(RoleManager::class.java))
        rm.addAvailableRole(RoleManager.ROLE_DIALER)
        rm.addHeldRole(RoleManager.ROLE_DIALER)
''','',"remove dialer role setup from battery test")
t=t.replace("import android.app.role.RoleManager\\n","")
t=t.replace("Tether ","SIMBridge ")
PHONE_TEST.write_text(t)

v=VECTORS.read_text()
v=once(v,"tether://pair?c=","simbridge://pair?c=","protocol vector QR scheme")
VECTORS.write_text(v)

r=REPORT.read_text()
r=once(r,'fun appLine(versionName: String, versionCode: Long, which: String) = "Tether $versionName ($versionCode) · $which"',
       'fun appLine(versionName: String, versionCode: Long, which: String) = "SIMBridge $versionName ($versionCode) · $which"',
       "problem report app identity")
REPORT.write_text(r)
rt=REPORT_TEST.read_text()
rt=once(rt,'assertEquals("App: Tether 1.2.3 (1020399) · Android phone app", lines[1])',
        'assertEquals("App: SIMBridge 1.2.3 (1020399) · Android phone app", lines[1])',
        "problem report test identity")
REPORT_TEST.write_text(rt)

sc=SCREEN.read_text()
sc=once(sc,r'val header = "Tether ${versionName()} · ${Build.MANUFACTURER} ${Build.MODEL} · Android ${Build.VERSION.RELEASE} (SDK ${Build.VERSION.SDK_INT})"',
        r'val header = "SIMBridge ${versionName()} · ${Build.MANUFACTURER} ${Build.MODEL} · Android ${Build.VERSION.RELEASE} (SDK ${Build.VERSION.SDK_INT})"',
        "link log app identity")
SCREEN.write_text(sc)

ct=CALL_TEST.read_text()
ct=once(ct,'assertNotNull("rings over the lock screen", n.fullScreenIntent)',
        'assertNull("companion must not take over the system call UI", n.fullScreenIntent)',
        "non-UI companion notification test")
CALL_TEST.write_text(ct)

assert "ROLE_DIALER" not in MAIN.read_text()
assert "requestDialerRole" not in MAIN.read_text()
assert "IN_CALL_SERVICE_UI" not in MANIFEST.read_text()
assert "android.permission.CALL_COMPANION_APP" in MANIFEST.read_text()
assert "MANAGE_ONGOING_CALLS allow" in ADB.read_text()
assert "cmd telecom add-or-remove-call-companion-app" in ADB.read_text()
print("SIMBridge Call Companion patch applied: no default-dialer request, non-UI InCallService, bootstrap Telecom reconciliation.")
