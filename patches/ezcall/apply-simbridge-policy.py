#!/usr/bin/env python3
"""Apply SIMBridge product policy to the pinned EZcall source tree.

This script is intentionally strict: it fails when upstream moves an anchor so
that a source update cannot silently reintroduce the Android default dialer UI.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path("upstream/ezcall")
PATCHES = Path(__file__).resolve().parents[2] / "patches/ezcall"
MANIFEST = ROOT / "android/app/src/main/AndroidManifest.xml"
MAIN = ROOT / "android/app/src/main/java/app/ezcall/android/MainActivity.kt"
INCALL = ROOT / "android/app/src/main/java/app/ezcall/android/SenderInCallService.kt"
PAIRING = ROOT / "android/app/src/main/java/app/ezcall/android/WirelessPairing.kt"
RELAY = ROOT / "android/app/src/main/java/app/ezcall/android/RelayService.kt"


def once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one source anchor, found {count}")
    return text.replace(old, new, 1)


# Android manifest: Samsung Phone remains the default dialer and owns call UI.
manifest = MANIFEST.read_text()
manifest, aliases = re.subn(
    r'\s*<activity-alias\s+android:name="\.SenderDialEntry".*?</activity-alias>',
    "",
    manifest,
    count=1,
    flags=re.S,
)
if aliases != 1:
    raise SystemExit(f"SenderDialEntry removal: expected one activity-alias, found {aliases}")

manifest, ui_meta = re.subn(
    r'\s*<meta-data\s+android:name="android\.telecom\.IN_CALL_SERVICE_UI"[^>]*/>',
    "",
    manifest,
    count=1,
)
if ui_meta != 1:
    raise SystemExit(f"IN_CALL_SERVICE_UI removal: expected one metadata element, found {ui_meta}")

manifest = once(
    manifest,
    '        <activity android:name=".SenderDialerActivity" android:exported="false" />',
    "",
    "remove Android replacement call activity",
)
manifest = once(
    manifest,
    '    <uses-permission android:name="android.permission.READ_CONTACTS" />',
    '    <uses-permission android:name="android.permission.CALL_COMPANION_APP" />\n'
    '    <uses-permission android:name="android.permission.READ_CONTACTS" />',
    "CALL_COMPANION_APP permission",
)
ET.fromstring(manifest)
if any(token in manifest for token in (
    "android.intent.action.DIAL", "IN_CALL_SERVICE_UI", "SenderDialerActivity"
)):
    raise SystemExit("Android manifest still exposes dialer or in-call UI")
MANIFEST.write_text(manifest)


# Remove the onboarding control that asks Android to make EZcall the default dialer.
main = MAIN.read_text()
main = once(
    main,
    '''    private val requestPhoneRole = registerForActivityResult(androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult()) {
        RelayState.refreshSharing?.invoke()
        renderSharing()
    }

''',
    "",
    "default dialer role activity result",
)
main = once(
    main,
    '''            if (!inGuide && RelayState.handsetAudioCallId != null) {
                panel.addView(outlineButton(getString(R.string.s_relay_open_call_audio)) {
                    if (RelayState.handsetAudioCallId != null) {
                        startActivity(Intent(this, SenderDialerActivity::class.java).setAction(SenderDialerActivity.SHOW_RELAY_CALL))
                    }
                }, space(top = 12))
            }
''',
    "",
    "remove Android-side replacement call screen entry",
)
main = once(
    main,
    '''        if (!inGuide && Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val roles = getSystemService(android.app.role.RoleManager::class.java)
            if (roles?.isRoleAvailable(android.app.role.RoleManager.ROLE_DIALER) == true) {
                val held = SenderInCallService.roleHeld(this)
                panel.addView(surfaceCard(settingsRow(R.drawable.ic_call, getString(R.string.s_native_calls),
                    getString(if (held) R.string.s_native_role_on else R.string.s_phone_app_optional)) {
                    if (held) startActivity(Intent(android.provider.Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS))
                    else requestPhoneRole.launch(roles.createRequestRoleIntent(android.app.role.RoleManager.ROLE_DIALER))
                }.view), space(top = 12))
                if (held) panel.addView(textButton(getString(R.string.s_native_open)) {
                    startActivity(Intent(this, SenderDialerActivity::class.java).setAction(Intent.ACTION_DIAL))
                }, space(top = 6))
            }
        }
''',
    "",
    "default dialer settings row",
)
if any(token in main for token in ("ROLE_DIALER", "requestPhoneRole", "SenderDialerActivity", "ACTION_DIAL")):
    raise SystemExit("MainActivity still contains a default-dialer request or replacement call UI")
main = once(
    main,
    '''            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) rows.add(settingsRow(R.drawable.ic_bluetooth,
                getString(R.string.s_ui_wireless_method),
                getString(if (display.paired) R.string.s_wireless_paired else R.string.s_ui_wireless_method_detail),
                enabled = !display.busy) {
                if (display.canStart) setupAudio() else showWirelessInstructions()
            })
''',
    '''            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) rows.add(settingsRow(R.drawable.ic_bluetooth,
                getString(R.string.s_ui_wireless_method),
                getString(if (display.paired) R.string.s_wireless_paired else R.string.s_ui_wireless_method_detail),
                enabled = !display.busy) {
                if (display.canStart) setupAudio() else showWirelessInstructions()
            })
            if (display.paired || AdbRecovery.isEnabled(this)) {
                var recoveryRow: SettingsRow? = null
                val row = settingsRow(R.drawable.ic_bluetooth, getString(R.string.s_adb_recovery_name),
                    getString(if (AdbRecovery.isEnabled(this)) {
                        if (AdbRecovery.isExposed(this)) R.string.s_adb_recovery_exposed
                        else R.string.s_adb_recovery_enabled
                    } else R.string.s_adb_recovery_detail), enabled = !display.busy) {
                    recoveryRow?.let { showAdbRecoveryDialog(it) }
                }
                recoveryRow = row
                rows.add(row)
            }
''',
    "opt-in ADB recovery settings row",
)
main = once(
    main,
    "    private fun setupAudio(connectPort: Int? = null, method: CallAudio.Setup.Method = CallAudio.Setup.Method.WIRELESS) {",
    '''    private fun showAdbRecoveryDialog(row: SettingsRow) {
        val enabled = AdbRecovery.isEnabled(this)
        androidx.appcompat.app.AlertDialog.Builder(this)
            .setTitle(getString(if (enabled) R.string.s_adb_recovery_disable_title else R.string.s_adb_recovery_enable_title))
            .setMessage(getString(if (enabled) R.string.s_adb_recovery_disable_detail else R.string.s_adb_recovery_warning))
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton(getString(if (enabled) R.string.s_adb_recovery_disable else R.string.s_adb_recovery_enable)) { _, _ ->
                val progress = androidx.appcompat.app.AlertDialog.Builder(this)
                    .setMessage(R.string.s_adb_recovery_working)
                    .create()
                progress.setCancelable(false)
                progress.show()
                Thread {
                    val result = runCatching {
                        if (enabled) {
                            AdbRecovery.disable(this@MainActivity)
                            false
                        } else AdbRecovery.enable(this@MainActivity)
                    }
                    runOnUiThread {
                        progress.dismiss()
                        row.detail.text = getString(
                            if (AdbRecovery.isEnabled(this)) {
                                if (AdbRecovery.isExposed(this)) R.string.s_adb_recovery_exposed
                                else R.string.s_adb_recovery_enabled
                            } else R.string.s_adb_recovery_detail
                        )
                        val messageRes = if (enabled) R.string.s_adb_recovery_disabled
                            else if (result.getOrNull() == true) R.string.s_adb_recovery_exposed
                            else R.string.s_adb_recovery_enabled_toast
                        val messageText = if (result.isSuccess) getString(messageRes)
                            else result.exceptionOrNull()?.message ?: getString(R.string.s_adb_recovery_failed)
                        android.widget.Toast.makeText(this, messageText, android.widget.Toast.LENGTH_LONG).show()
                    }
                }.start()
            }
            .show()
    }

    private fun setupAudio(connectPort: Int? = null, method: CallAudio.Setup.Method = CallAudio.Setup.Method.WIRELESS) {''',
    "ADB recovery confirmation dialog",
)
MAIN.write_text(main)


# Localize the opt-in ADB recovery control.
adb_strings = {
    ROOT / "android/app/src/main/res/values/sender_localized.xml": """    <string name="s_adb_recovery_name">Keep ADB available after setup</string>
    <string name="s_adb_recovery_detail">Optional recovery after one-time Wireless Debugging setup. May keep ADB TCP on port 5555 active.</string>
    <string name="s_adb_recovery_enabled">Enabled — ADB recovery on port 5555</string>
    <string name="s_adb_recovery_warning">SIMBridge will grant WRITE_SECURE_SETTINGS and try to keep Android ADB available so the shell helper can reconnect without Wi-Fi or Wireless Debugging. Device support is not guaranteed. It uses TCP port 5555, which may be reachable from other devices on your network. Enable only on trusted networks.</string>
    <string name="s_adb_recovery_enable_title">Enable ADB recovery?</string>
    <string name="s_adb_recovery_disable_title">Disable ADB recovery?</string>
    <string name="s_adb_recovery_enable">Enable</string>
    <string name="s_adb_recovery_disable">Disable</string>
    <string name="s_adb_recovery_working">Configuring ADB recovery…</string>
    <string name="s_adb_recovery_disabled">ADB keep-alive disabled. If the previous ADB state was not restored, turn it off manually in Developer options.</string>
    <string name="s_adb_recovery_enabled_toast">ADB recovery enabled on local port 5555.</string>
    <string name="s_adb_recovery_exposed">ADB recovery enabled, but port 5555 listens on all interfaces. Use only trusted networks.</string>
    <string name="s_adb_recovery_failed">ADB recovery could not be enabled.</string>
    <string name="s_adb_recovery_disable_detail">Stops SIMBridge from re-enabling ADB and attempts to restore the original Developer options and ADB settings. The WRITE_SECURE_SETTINGS grant or restricted-settings app-op may remain if shell cleanup cannot complete.</string>
""",
    ROOT / "android/app/src/main/res/values-fa/sender_localized.xml": """    <string name="s_adb_recovery_name">حفظ دسترسی ADB پس از راه‌اندازی</string>
    <string name="s_adb_recovery_detail">اختیاری؛ پس از جفت‌سازی یک‌باره با Wireless Debugging، برای اتصال مجدد دستیار صوتی استفاده می‌شود.</string>
    <string name="s_adb_recovery_enabled">فعال — بازیابی ADB از درگاه ۵۵۵۵</string>
    <string name="s_adb_recovery_warning">SIMBridge مجوز WRITE_SECURE_SETTINGS می‌گیرد و تلاش می‌کند ADB را فعال نگه دارد تا دستیار صوتی بدون Wi-Fi یا Wireless Debugging دوباره وصل شود؛ پشتیبانی دستگاه تضمین‌شده نیست. درگاه TCP شمارهٔ ۵۵۵۵ ممکن است از دستگاه‌های دیگر شبکه قابل دسترسی باشد. فقط در شبکهٔ مورد اعتماد فعال کن.</string>
    <string name="s_adb_recovery_enable_title">بازیابی ADB فعال شود؟</string>
    <string name="s_adb_recovery_disable_title">بازیابی ADB غیرفعال شود؟</string>
    <string name="s_adb_recovery_enable">فعال‌سازی</string>
    <string name="s_adb_recovery_disable">غیرفعال‌سازی</string>
    <string name="s_adb_recovery_working">در حال تنظیم بازیابی ADB…</string>
    <string name="s_adb_recovery_disabled">حفظ ADB غیرفعال شد. اگر وضعیت قبلی ADB بازنگشت، آن را دستی از تنظیمات توسعه‌دهنده خاموش کن.</string>
    <string name="s_adb_recovery_enabled_toast">بازیابی ADB از درگاه محلی ۵۵۵۵ فعال شد.</string>
    <string name="s_adb_recovery_exposed">بازیابی ADB فعال شد، اما درگاه ۵۵۵۵ روی همهٔ رابط‌های شبکه گوش می‌دهد. فقط در شبکهٔ مورد اعتماد استفاده کن.</string>
    <string name="s_adb_recovery_failed">فعال‌سازی بازیابی ADB ناموفق بود.</string>
    <string name="s_adb_recovery_disable_detail">از فعال‌سازی دوبارهٔ ADB توسط SIMBridge جلوگیری می‌کند و تلاش می‌کند تنظیمات قبلی را بازگرداند. مجوز WRITE_SECURE_SETTINGS یا app-op دسترسی محدود ممکن است در صورت کامل‌نشدن پاک‌سازی shell باقی بماند.</string>
""",
}
for resource, entries in adb_strings.items():
    xml = resource.read_text()
    # These ADB recovery labels are intentionally English fallback strings;
    # suppress MissingTranslation lint until localized copies are provided.
    if resource.parent.name == "values":
        entries = re.sub(r'<string name="(s_adb_recovery_[^"]+)"', r'<string name="\\1" translatable="false"', entries)
    if "s_adb_recovery_name" not in xml:
        xml = xml.replace("</resources>", entries + "</resources>")
    resource.write_text(xml)


# Keep the InCallService as a non-UI companion. Never launch a replacement call screen.
incall = INCALL.read_text().replace("import android.app.role.RoleManager\n", "")
incall = once(
    incall,
    '''    override fun onBringToForeground(showDialpad: Boolean) {
        startActivity(callScreen().putExtra(SHOW_DIALPAD, showDialpad))
    }
''',
    '''    // Samsung Phone owns the on-device in-call UI.
    override fun onBringToForeground(showDialpad: Boolean) { }
''',
    "non-UI onBringToForeground",
)
incall = once(
    incall,
    '        val open = PendingIntent.getActivity(this, 0, callScreen(), PendingIntent.FLAG_IMMUTABLE)',
    '''        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)''',
    "companion notification destination",
)
incall = once(
    incall,
    '''            .apply { if (ringing != null) setFullScreenIntent(open, true) }
''',
    "",
    "remove full-screen in-call UI",
)
incall = once(
    incall,
    '''    private fun callScreen() = Intent(this, SenderDialerActivity::class.java).setAction(SHOW_CALL)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)

''',
    "",
    "remove call screen launcher",
)
incall = once(
    incall,
    '''        fun roleHeld(context: Context) = Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q &&
            context.getSystemService(RoleManager::class.java)?.isRoleHeld(RoleManager.ROLE_DIALER) == true
''',
    '''        fun roleHeld(context: Context) = CallCompanionAccess.isEnabled(context)
''',
    "replace dialer role gate with companion eligibility",
)
if any(token in incall for token in ("ROLE_DIALER", "SenderDialerActivity", "setFullScreenIntent")):
    raise SystemExit("InCallService still contains default-dialer UI behavior")
INCALL.write_text(incall)


# Delete the now-unreachable replacement dialer activity source entirely.
DIALER_ACTIVITY = ROOT / "android/app/src/main/java/app/ezcall/android/SenderDialerActivity.kt"
if DIALER_ACTIVITY.exists():
    DIALER_ACTIVITY.unlink()

# Relay notification also opens the main app, never an Android-side call screen.
relay = RELAY.read_text()
relay = once(
    relay,
    '''        val target = if (control == null) {
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        } else {
            Intent(this, SenderDialerActivity::class.java).setAction(SenderDialerActivity.SHOW_RELAY_CALL)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        }
''',
    '''        // SIMBridge keeps Samsung Phone as the only on-device call UI.
        val target = Intent(this, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
''',
    "remove replacement call UI from relay notification",
)

# SIMBridge media is BLE-only. Keep the optional LAN audio path out of the active call route.
relay = once(
    relay,
    '''                    closeLanAudio()
                    if (audioRouteV2 && transport?.supportsLanAudio() == true) {
                        lanAudio = LanAudio.listen(this@RelayService, key, onAudio = { path, packet ->
                            val receivedAt = SystemClock.elapsedRealtime()
                            handler.post {
                                if (lanAudio === path && audioCommitted) callAudio?.receive(packet, receivedAt, wifi = true)
                            }
                        }, onFallback = { path, packet, expires ->
                            handler.post {
                                if (lanAudio === path && audioCommitted && !lanPcm) sendBluetoothAudio(packet, expires)
                            }
                        })
                    }
                    lanPcmNegotiated = lanPcm && lanAudio != null
''',
    '''                    closeLanAudio()
                    // SIMBridge uses the dedicated BLE Audio RX/TX characteristics for all call media.
                    lanPcmNegotiated = false
''',
    "disable Android LAN audio route",
)
relay = once(
    relay,
    '''                        .apply { if (lanPcmNegotiated) put(LanPcm.CAPABILITY, true) }
                        .apply { lanAudio?.offer(this) }
''',
    "",
    "remove LAN audio offer",
)
relay = once(
    relay,
    '''            lanPcm = audioRouteV2 && channel.supportsLanAudio() && channel.supportsLanPcm())''',
    '''            lanPcm = false)''',
    "force BLE PCM framing",
)
if any(token in relay for token in ("LanAudio.listen", "lanPcm = audioRouteV2", "SenderDialerActivity")):
    raise SystemExit("Android relay still enables LAN media or replacement call UI")
RELAY.write_text(relay)


# iOS media stays on the authenticated BLE audio characteristics.
IOS_RELAY = ROOT / "ios/ezcall/RelayController.swift"
ios = IOS_RELAY.read_text()
ios = once(
    ios,
    "        let lanPCM = session != nil && start.lan_pcm_10 == true",
    "        let lanPCM = false",
    "force iOS BLE media",
)
ios = once(
    ios,
    '''            if audioSession != nil, let hosts = start.lan_hosts, let port = start.lan_port {
                lanAudio = LanAudio(hosts: hosts, port: port, key: key, onAudio: { [weak self] packet in
                    guard let self, self.audioStreamID == streamID else { return }
                    self.receiveCallAudio(packet, over: .wifi)
                }, onFallback: { [weak self] packet, expires in
                    guard !lanPCM, let self, self.audioStreamID == streamID else { return }
                    self.queueBluetoothAudio(packet, readyAt: expires.advanced(by: .zero - CallAudio.microphoneBudget), expires: expires)
                }, onPCMPreferred: { [weak audio] preferred in
                    audio?.setLANPCMPreferred(lanPCM && preferred)
                })
            }
''',
    '''            // SIMBridge keeps call media on the authenticated BLE audio characteristics.
            lanAudio = nil
''',
    "disable iOS LAN media route",
)
if "let lanPCM = session != nil" in ios or "lanAudio = LanAudio(" in ios:
    raise SystemExit("iOS relay still enables LAN media")
IOS_RELAY.write_text(ios)


# Provision Call Companion once the user explicitly completes Wireless debugging pairing.
pairing = PAIRING.read_text()
pairing = once(
    pairing,
    '''                        preferences(context).edit().putBoolean("paired", true).apply()
                        notifications.notify(NOTICE_ID, notification(context,
''',
    '''                        preferences(context).edit().putBoolean("paired", true).apply()
                        runCatching { CallCompanionProvisioning.provision(context) }
                            .onSuccess { Log.i("SIMBridgeCompanion", it) }
                            .onFailure { Log.w("SIMBridgeCompanion", "Call Companion provisioning failed", it) }
                        notifications.notify(NOTICE_ID, notification(context,
''',
    "one-time companion provisioning after Wireless debugging pairing",
)
PAIRING.write_text(pairing)



# Optional iTell-style ADB recovery: classic localhost port first, Wireless-debugging TLS fallback.
LOCAL_ADB = ROOT / "android/app/src/main/java/app/ezcall/android/LocalAdb.kt"
local_adb = LOCAL_ADB.read_text()
local_adb = once(
    local_adb,
    '''        require(connectPort == null || connectPort in 1024..65535)
''',
    '''        require(connectPort == null || connectPort in 1024..65535)
        if (AdbRecovery.isEnabled(context)) {
            val legacy = runCatching { verifiedLegacyConnection(context, 5555) }.getOrNull()
            if (legacy != null) return legacy.use { exec(it, command) }
        }
''',
    "prefer verified local ADB when recovery is enabled",
)
legacy_methods = '''    fun shellLegacy(context: Context, command: String, port: Int = 5555): String =
        verifiedLegacyConnection(context, port).use { exec(it, command) }

    fun enableTcpip(context: Context, port: Int = 5555, connectPort: Int? = null): String {
        val adb = verifiedAnyConnection(context, connectPort)
        return try {
            execHost(adb, "tcpip:$port")
        } finally {
            adb.close()
        }
    }

    private fun verifiedAnyConnection(context: Context, connectPort: Int?): Connection {
        require(connectPort == null || connectPort in 1024..65535)
        val preferences = context.getSharedPreferences("wireless_debugging", Context.MODE_PRIVATE)
        val remembered = preferences.getInt(LAST_PORT, 0).takeIf { it in 1024..65535 }
        if (connectPort == null && remembered != null) {
            val previous = runCatching { verifiedConnection(context, remembered) }.getOrNull()
            if (previous != null) return previous
            preferences.edit().remove(LAST_PORT).apply()
        }
        val port = connectPort ?: findPort(context, TLS_CONNECT, 5_000) ?: throw PortNotFound()
        return verifiedConnection(context, port).also {
            preferences.edit().putInt(LAST_PORT, port).apply()
        }
    }

    private fun verifiedLegacyConnection(context: Context, port: Int): Connection {
        val adb = Connection(key())
        try {
            adb.setApi(Build.VERSION.SDK_INT)
            adb.setTimeout(4, TimeUnit.SECONDS)
            if (!adb.connect("127.0.0.1", port)) throw IOException("Local ADB port $port refused the connection")
            val nonce = AdbIdentity.newNonce()
            exec(adb, AdbIdentity.command(
                context.packageName + AdbIdentity.AUTHORITY_SUFFIX,
                Process.myUid() / 100_000,
                nonce,
            ))
            if (!AdbIdentity.consume(nonce)) throw AdbIdentity.Unverified()
            return adb
        } catch (error: Exception) {
            runCatching { adb.close() }
            throw error
        }
    }

'''
local_adb = once(
    local_adb,
    "    private fun verifiedConnection(context: Context, port: Int): Connection {",
    legacy_methods + "    private fun verifiedConnection(context: Context, port: Int): Connection {",
    "legacy ADB connection and host tcpip command",
)
exec_anchor = '''    private fun exec(adb: AbsAdbConnectionManager, command: String): String {
'''
exec_host = '''    private fun execHost(adb: AbsAdbConnectionManager, command: String): String {
        adb.openStream(command).use { stream ->
            val input = stream.openInputStream()
            val output = ByteArrayOutputStream()
            val buffer = ByteArray(1_024)
            try {
                while (output.size() < 16_384) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    output.write(buffer, 0, count)
                }
            } catch (error: IOException) {
                if (!stream.isClosed) throw error
            }
            return output.toString(Charsets.UTF_8.name())
        }
    }

'''
local_adb = once(local_adb, exec_anchor, exec_host + exec_anchor, "ADB host command stream")
LOCAL_ADB.write_text(local_adb)

RECOVERY = ROOT / "android/app/src/main/java/app/ezcall/android/AdbRecovery.kt"
RECOVERY_SOURCE = PATCHES / "AdbRecovery.kt"
RECOVERY.write_text(RECOVERY_SOURCE.read_text())


# Keep the opt-in ADB recovery permission alive while the foreground relay is running.
RELAY_ADB = RELAY.read_text()
RELAY_ADB = once(
    RELAY_ADB,
    '    private val handler = Handler(Looper.getMainLooper())\n',
    '''    private val handler = Handler(Looper.getMainLooper())
    private val companionExecutor = Executors.newSingleThreadExecutor()
    private val keepAdbOn = object : Runnable {
        override fun run() {
            if (AdbRecovery.isEnabled(this@RelayService)) {
                AdbRecovery.ensureEnabled(this@RelayService)
            }
            handler.postDelayed(this, 15_000L)
        }
    }
    private val companionRefresh = object : Runnable {
        override fun run() {
            if (LocalAdb.hasKey() &&
                (AdbRecovery.isEnabled(this@RelayService) || LocalAdb.hasVerifiedSetup(this@RelayService))) {
                companionExecutor.execute {
                    runCatching { CallCompanionProvisioning.provision(this@RelayService) }
                        .onFailure { Log.i("SimBridgeCompanion", "Telecom allowlist refresh deferred: ${it.message}") }
                }
            }
            handler.postDelayed(this, 60_000L)
        }
    }
''',
    "ADB keep-alive runnable",
)
RELAY_ADB = once(
    RELAY_ADB,
    '''    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (stopped) return START_NOT_STICKY
''',
    '''    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (stopped) return START_NOT_STICKY
        handler.removeCallbacks(keepAdbOn)
        handler.post(keepAdbOn)
        handler.removeCallbacks(companionRefresh)
        handler.post(companionRefresh)
''',
    "start ADB keep-alive monitor",
)
RELAY_ADB = once(
    RELAY_ADB,
    '''    override fun onDestroy() {
        if (instance === this) instance = null
''',
    '''    override fun onDestroy() {
        handler.removeCallbacks(keepAdbOn)
        handler.removeCallbacks(companionRefresh)
        companionExecutor.shutdownNow()
        if (instance === this) instance = null
''',
    "stop ADB keep-alive monitor",
)
RELAY_ADB = once(
    RELAY_ADB,
    '''        try {
            context.startForegroundService(Intent(context, RelayService::class.java))
''',
    '''        try {
            AdbRecovery.onBoot(context)
            context.startForegroundService(Intent(context, RelayService::class.java))
''',
    "restore ADB after boot",
)
RELAY.write_text(RELAY_ADB)

# The earlier policy block already disables LAN media and verifies BLE-only routing.


# Add lightweight 5-second Opus transport counters for A54/iTell A-B testing.
CALL_AUDIO = ROOT / "android/app/src/main/java/app/ezcall/android/CallAudio.kt"
audio = CALL_AUDIO.read_text()
audio = once(audio, "import android.os.SystemClock\n",
    "import android.os.SystemClock\nimport android.util.Log\n", "CallAudio diagnostics Log import")
audio = once(
    audio,
    '''        val expiredUplink = AtomicInteger()
        var encoder: Opus.Encoder? = null''',
    '''        val expiredUplink = AtomicInteger()
        val txPackets = AtomicInteger()
        val rxPackets = AtomicInteger()
        val rxInjected = AtomicInteger()
        val encodeErrors = AtomicInteger()
        val decodeErrors = AtomicInteger()
        val authFailures = AtomicInteger()
        val invalidPackets = AtomicInteger()
        val writeErrors = AtomicInteger()
        @Volatile var lastStatsAt = SystemClock.elapsedRealtime()
        var encoder: Opus.Encoder? = null''',
    "CallAudio per-stream counters",
)
audio = once(
    audio,
    "    fun connect(launch: Boolean) = post { ensureLink(launch) }",
    '''    private fun maybeReport(current: Stream) {
        val now = SystemClock.elapsedRealtime()
        synchronized(current) {
            if (now - current.lastStatsAt < 5_000L) return
            current.lastStatsAt = now
            Log.i("SimBridgeAudio",
                "audio 5s [opus] tx=${current.txPackets.get()} rx=${current.rxPackets.get()} " +
                    "injected=${current.rxInjected.get()} encErr=${current.encodeErrors.get()} " +
                    "decErr=${current.decodeErrors.get()} authErr=${current.authFailures.get()} " +
                    "invalid=${current.invalidPackets.get()} expired=${current.expiredUplink.get()} " +
                    "writeErr=${current.writeErrors.get()}")
        }
    }

    fun connect(launch: Boolean) = post { ensureLink(launch) }''',
    "CallAudio 5-second stats reporter",
)
audio = once(
    audio,
    '''        val raw = wifi && current.lanPcm
        if (raw && packet.size != LanPcm.PACKET_BYTES) return
        synchronized(current.seal) {
            val payload = current.seal.open(packet) ?: return
            val number = Wire.AudioSeal.sequence(packet)
            current.uplink.record(number)
            decoding.execute { decode(current, readiness, payload, receivedAt, number, raw) }
        }''',
    '''        val raw = wifi && current.lanPcm
        if (raw && packet.size != LanPcm.PACKET_BYTES) {
            current.invalidPackets.incrementAndGet()
            maybeReport(current)
            return
        }
        synchronized(current.seal) {
            val payload = current.seal.open(packet)
            if (payload == null) {
                current.authFailures.incrementAndGet()
                maybeReport(current)
                return
            }
            current.rxPackets.incrementAndGet()
            val number = Wire.AudioSeal.sequence(packet)
            current.uplink.record(number)
            decoding.execute { decode(current, readiness, payload, receivedAt, number, raw) }
        }
        maybeReport(current)''',
    "CallAudio receive counters",
)
audio = once(
    audio,
    "        if (current.uplinkExpired(receivedAt)) return\n",
    "        if (current.uplinkExpired(receivedAt)) {\n            maybeReport(current)\n            return\n        }\n",
    "CallAudio expired packet diagnostics",
)
audio = once(
    audio,
    '''                val frames = runCatching { current.encoder?.encode(frame) }.getOrNull() ?: return
                current.downlink.pack(frames)''',
    '''                val frames = runCatching { current.encoder?.encode(frame) }.getOrNull() ?: run {
                    current.encodeErrors.incrementAndGet()
                    maybeReport(current)
                    return
                }
                current.downlink.pack(frames)''',
    "CallAudio Opus encode errors",
)
audio = once(
    audio,
    '''        for (packet in packets) events.onAudioPacket(current.attempt, readiness, current.seal.seal(packet), raw)''',
    '''        for (packet in packets) {
            events.onAudioPacket(current.attempt, readiness, current.seal.seal(packet), raw)
            current.txPackets.incrementAndGet()
            maybeReport(current)
        }''',
    "CallAudio transmitted packet counters",
)
audio = once(
    audio,
    '''            else {
                current.receivedHalves.clear()
                runCatching { current.decoder?.decode(payload) }.getOrNull()
            }
        } ?: return
        val output = link?.output ?: return
        synchronized(output) {
            if (stream === current && current.activeReadiness == readiness && !current.uplinkExpired(receivedAt)) {
                runCatching { AudioBridge.write(output, AudioBridge.PCM, AudioBridge.tagged(readiness, pcm)) }
            }
        }''',
    '''            else {
                current.receivedHalves.clear()
                runCatching { current.decoder?.decode(payload) }.getOrNull().also {
                    if (it == null) current.decodeErrors.incrementAndGet()
                }
            }
        } ?: run {
            maybeReport(current)
            return
        }
        val output = link?.output ?: run {
            current.writeErrors.incrementAndGet()
            maybeReport(current)
            return
        }
        synchronized(output) {
            if (stream === current && current.activeReadiness == readiness && !current.uplinkExpired(receivedAt)) {
                if (runCatching { AudioBridge.write(output, AudioBridge.PCM, AudioBridge.tagged(readiness, pcm)) }.isSuccess) {
                    current.rxInjected.incrementAndGet()
                } else {
                    current.writeErrors.incrementAndGet()
                }
            }
        }
        maybeReport(current)''',
    "CallAudio decode and helper-injection counters",
)
audio = once(
    audio,
    '''        events.onAudioStopped(current.attempt, reason, routeFailed,
            "Call uplink RX: ${current.uplink.report(20)}, expired before helper=${current.expiredUplink.get()}")''',
    '''        Log.i("SimBridgeAudio",
            "audio final [opus] tx=${current.txPackets.get()} rx=${current.rxPackets.get()} " +
                "injected=${current.rxInjected.get()} encErr=${current.encodeErrors.get()} " +
                "decErr=${current.decodeErrors.get()} authErr=${current.authFailures.get()} " +
                "invalid=${current.invalidPackets.get()} expired=${current.expiredUplink.get()} " +
                "writeErr=${current.writeErrors.get()}")
        events.onAudioStopped(current.attempt, reason, routeFailed,
            "Call uplink RX: ${current.uplink.report(20)}, expired before helper=${current.expiredUplink.get()}")''',
    "CallAudio final stats",
)
CALL_AUDIO.write_text(audio)
if "audio 5s [opus]" not in audio or "current.txPackets.incrementAndGet()" not in audio:
    raise SystemExit("CallAudio diagnostics invariant failed")



# On the tested Samsung A54 firmware, try the iTell-compatible redirect route first.
# Keep the normal Telecom route as a one-time fallback; other devices retain EZcall defaults.
CALL_ROUTE = ROOT / "android/app/src/main/java/app/ezcall/android/CallAudioRoute.kt"
call_route = CALL_ROUTE.read_text()
call_route = once(
    call_route,
    '''        fun initial(callId: String, normalOnly: Boolean, trial: RealCallAudioTest.Mode?, model: String, build: String) =
            CallAudioRoute(callId, normal = trial != RealCallAudioTest.Mode.REDIRECT,
                canSwitch = trial == null && !normalOnly && !prefersNormal(model, build))
''',
    '''        fun prefersRedirect(model: String, build: String) =
            model == "SM-A546E" && build.startsWith("CP2A.260605.016")

        fun initial(callId: String, normalOnly: Boolean, trial: RealCallAudioTest.Mode?, model: String, build: String): CallAudioRoute {
            val normal = when (trial) {
                RealCallAudioTest.Mode.REDIRECT -> false
                RealCallAudioTest.Mode.NORMAL -> true
                null -> normalOnly || prefersNormal(model, build) || !prefersRedirect(model, build)
            }
            return CallAudioRoute(callId, normal = normal,
                canSwitch = trial == null && !normalOnly && !prefersNormal(model, build))
        }
''',
    "A54 iTell-compatible redirect-first route",
)
CALL_ROUTE.write_text(call_route)

# Regression tests lock the A54 route preference and the normal-route fallback.
route_test = ROOT / "android/app/src/test/java/app/ezcall/android/SimBridgeAudioRouteTest.kt"
route_test.parent.mkdir(parents=True, exist_ok=True)
route_test.write_text((PATCHES / "CallAudioRouteTest.kt").read_text())

# Provision the non-UI Call Companion in the same one-time Wireless-debugging setup
# that starts the privileged audio helper. The boot_id guard avoids duplicate registration.
CALL_AUDIO = ROOT / "android/app/src/main/java/app/ezcall/android/CallAudio.kt"
call_audio = CALL_AUDIO.read_text()
call_audio = once(
    call_audio,
    '''            return launch(context, connectPort, method, interactive = true, onRootGranted = onRootGranted).let {''',
    '''            if (method == Method.WIRELESS) CallCompanionProvisioning.provision(context, connectPort)
            return launch(context, connectPort, method, interactive = true, onRootGranted = onRootGranted).let {''',
    "one-time provisioning in audio setup",
)
CALL_AUDIO.write_text(call_audio)

# Add the Call Companion eligibility and shell provisioner.
(ROOT / "android/app/src/main/java/app/ezcall/android/CallCompanionAccess.kt").write_text((PATCHES / "CallCompanionAccess.kt").read_text())

# MANAGE_ONGOING_CALLS is a shell AppOp only, not a manifest permission.
(ROOT / "android/app/src/main/java/app/ezcall/android/CallCompanionProvisioning.kt").write_text((PATCHES / "CallCompanionProvisioning.kt").read_text())

# SIMBridge Android application identity and installable package name.
APP_BUILD = ROOT / "android/app/build.gradle.kts"
build = APP_BUILD.read_text()
build = once(build, 'applicationId = "app.ezcall.android"', 'applicationId = "com.simbridge.gateway"',
             "Android application ID")
build = once(build, 'versionCode = 62', 'versionCode = 21', "Android version code")
build = once(build, 'versionName = "0.1.60"', 'versionName = "0.1.21"', "Android version name")
APP_BUILD.write_text(build)
manifest = once(
    MANIFEST.read_text(),
    'android:label="@string/s_sender_name"',
    'android:label="SIMBridge"',
    "Android launcher label",
)
launcher = ROOT / "android/app/src/main/res/mipmap-anydpi/ic_sender_launcher.xml"
launcher.write_text("""<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@android:color/white" />
    <foreground android:drawable="@drawable/simbridge_launcher_foreground" />
    <monochrome android:drawable="@drawable/simbridge_launcher_foreground" />
</adaptive-icon>
""")
(ROOT / "android/app/src/main/res/drawable/simbridge_launcher_foreground.xml").write_text("""<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#0B1F33" android:pathData="M0,0h108v108H0z" />
    <path android:fillColor="#42D6C3" android:pathData="M25,25h5v49h-5z M78,25h5v49h-5z M27,28 C39,48 69,48 81,28 L81,33 C68,54 40,54 27,33z" />
    <path android:fillColor="#FFFFFF" android:pathData="M13,72h82v5h-82z M39,47h3v25h-3z M53,52h3v20h-3z M67,47h3v25h-3z M19,82h70v4h-70z" />
</vector>
""")
MANIFEST.write_text(manifest)

# Replace user-facing EZcall branding while retaining the original QR brand tile,
# which is part of the pairing-code encoding and must not be modified.
main = MAIN.read_text()
main = main.replace('addView(artwork(if (welcome) R.drawable.sender_welcome_brand else R.drawable.sender_header_brand),',
                    'addView(artwork(R.drawable.simbridge_launcher_foreground),')
main = main.replace('ezcall audio report', 'SIMBridge audio report')
main = main.replace('ezcall Sender $version audio report', 'SIMBridge Sender $version audio report')
MAIN.write_text(main)
support_layout = ROOT / 'android/app/src/main/res/layout/sender_support.xml'
if support_layout.exists():
    layout_text = support_layout.read_text().replace('@drawable/sender_header_brand', '@drawable/simbridge_launcher_foreground')
    support_layout.write_text(layout_text)
support_source = ROOT / 'android/shared/src/main/java/app/ezcall/android/Support.kt'
if support_source.exists():
    support_text = support_source.read_text().replace('https://github.com/ehsatn/EZcall/issues', 'https://github.com/D1visionBell/SIMBridge/issues').replace('https://github.com/ehsatn/EZcall', 'https://github.com/D1visionBell/SIMBridge')
    support_source.write_text(support_text)
adb_identity = ROOT / 'android/app/src/main/java/app/ezcall/android/LocalAdb.kt'
if adb_identity.exists():
    adb_text = adb_identity.read_text().replace('CN=ezcall', 'CN=SIMBridge')
    adb_identity.write_text(adb_text)
for resource in (ROOT / 'android/app/src/main/res').glob('values*/sender_localized.xml'):
    resource_text = resource.read_text()
    resource_text = re.sub(r'>([^<]*)<', lambda m: '>' + m.group(1).replace('ezcall', 'SIMBridge').replace('EasyCall', 'SIMBridge').replace('EZcall', 'SIMBridge') + '<', resource_text)
    resource.write_text(resource_text)
for resource in (ROOT / 'android/shared/src/main/res').glob('values*/ezcall_localized.xml'):
    resource_text = resource.read_text()
    resource_text = re.sub(r'>([^<]*)<', lambda m: '>' + m.group(1).replace('ezcall', 'SIMBridge').replace('EZcall', 'SIMBridge').replace('ایزی‌کال', 'SIMBridge') + '<', resource_text)
    resource.write_text(resource_text)
notification_icon = ROOT / 'android/app/src/main/res/drawable/ic_simbridge_notification.xml'
notification_icon.write_text('''<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF" android:pathData="M2,17h20v2H2z M5,17V7h2v10z M17,17V7h2v10z M4,8 C8,14 16,14 20,8v2 C16,17 8,17 4,10z M9,12h1v5H9z M14,12h1v5h-1z" />
</vector>''')
for relative in ('android/app/src/main/java/app/ezcall/android/RelayService.kt', 'android/app/src/main/java/app/ezcall/android/WirelessPairing.kt'):
    source_path = ROOT / relative
    source = source_path.read_text().replace('R.drawable.ic_ezcall_notification', 'R.drawable.ic_simbridge_notification')
    source_path.write_text(source)

# Static policy assertions used by CI after this script has run.
manifest = MANIFEST.read_text()
main = MAIN.read_text()
incall = INCALL.read_text()
relay = RELAY.read_text()
ios = IOS_RELAY.read_text()
assert "android.permission.CALL_COMPANION_APP" in manifest
assert "android.permission.MANAGE_ONGOING_CALLS" not in manifest
assert "android.intent.action.DIAL" not in manifest and "SenderDialerActivity" not in manifest
assert not (ROOT / "android/app/src/main/java/app/ezcall/android/SenderDialerActivity.kt").exists()
android_sources = "\n".join(p.read_text() for p in (ROOT / "android/app/src/main/java").rglob("*.kt"))
violations = [token for token in ("ROLE_DIALER", "ACTION_DIAL", "SenderDialerActivity") if token in android_sources]
assert not violations, f"Unexpected Android dialer references remain: {violations}"
assert "IN_CALL_SERVICE_UI" not in manifest
assert "ROLE_DIALER" not in main and "requestPhoneRole" not in main
assert "SenderDialerActivity" not in main
assert "ROLE_DIALER" not in incall and "SenderDialerActivity" not in incall
assert "CallCompanionAccess.isEnabled(context)" in incall
assert "LanAudio.listen" not in relay and "lanPcm = false" in relay and "SenderDialerActivity" not in relay
assert "let lanPCM = false" in ios and "lanAudio = LanAudio(" not in ios
assert "MANAGE_ONGOING_CALLS allow" in (
    ROOT / "android/app/src/main/java/app/ezcall/android/CallCompanionProvisioning.kt"
).read_text()
print("SIMBridge EZcall policy overlay applied and verified")
