#!/usr/bin/env python3
"""Apply SIMBridge product policy to the pinned EZcall source tree.

This script is intentionally strict: it fails when upstream moves an anchor so
that a source update cannot silently reintroduce the Android default dialer UI.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path("upstream/ezcall")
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
    '    <uses-permission android:name="android.permission.WRITE_SECURE_SETTINGS" />\n'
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
            if (display.paired) {
                var recoveryRow: SettingsRow? = null
                val row = settingsRow(R.drawable.ic_bluetooth, getString(R.string.s_adb_recovery_name),
                    getString(if (AdbRecovery.isEnabled(this)) R.string.s_adb_recovery_enabled
                        else R.string.s_adb_recovery_detail), enabled = !display.busy) {
                    recoveryRow?.let { showAdbRecoveryDialog(it, display.port) }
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
    '''    private fun showAdbRecoveryDialog(row: SettingsRow, connectPort: Int?) {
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
                            AdbRecovery.disable(this@MainActivity, connectPort)
                            false
                        } else AdbRecovery.enable(this@MainActivity, connectPort)
                    }
                    runOnUiThread {
                        progress.dismiss()
                        row.detail.text = getString(
                            if (AdbRecovery.isEnabled(this)) R.string.s_adb_recovery_enabled
                            else R.string.s_adb_recovery_detail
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
    <string name="s_adb_recovery_disabled">ADB keep-alive disabled. Previous Developer options and ADB state restored.</string>
    <string name="s_adb_recovery_enabled_toast">ADB recovery enabled on local port 5555.</string>
    <string name="s_adb_recovery_exposed">ADB recovery enabled, but port 5555 listens on all interfaces. Use only trusted networks.</string>
    <string name="s_adb_recovery_failed">ADB recovery could not be enabled.</string>
    <string name="s_adb_recovery_disable_detail">Stops SIMBridge from re-enabling ADB and restores the original Developer options and ADB settings. The WRITE_SECURE_SETTINGS grant may remain until SIMBridge is uninstalled.</string>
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
    <string name="s_adb_recovery_disabled">حفظ ADB غیرفعال شد و تنظیمات قبلی توسعه‌دهنده و ADB بازگردانده شد.</string>
    <string name="s_adb_recovery_enabled_toast">بازیابی ADB از درگاه محلی ۵۵۵۵ فعال شد.</string>
    <string name="s_adb_recovery_exposed">بازیابی ADB فعال شد، اما درگاه ۵۵۵۵ روی همهٔ رابط‌های شبکه گوش می‌دهد. فقط در شبکهٔ مورد اعتماد استفاده کن.</string>
    <string name="s_adb_recovery_failed">فعال‌سازی بازیابی ADB ناموفق بود.</string>
    <string name="s_adb_recovery_disable_detail">از فعال‌سازی دوبارهٔ ADB توسط SIMBridge جلوگیری می‌کند و تنظیمات قبلی را بازمی‌گرداند. مجوز WRITE_SECURE_SETTINGS ممکن است تا حذف SIMBridge باقی بماند.</string>
""",
}
for resource, entries in adb_strings.items():
    xml = resource.read_text()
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
            adb.setTimeout(8, TimeUnit.SECONDS)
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
RECOVERY.write_text("""package app.ezcall.android

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.provider.Settings
import android.util.Log
import java.io.IOException

internal object AdbRecovery {
    private const val PREFS = "simbridge_adb_recovery"
    private const val ENABLED = "enabled"
    private const val ORIGINAL_ADB = "original_adb_enabled"
    private const val ORIGINAL_DEV = "original_development_settings_enabled"
    private const val ORIGINAL_TCP = "original_service_adb_tcp_port"
    private const val ORIGINAL_WRITE = "original_write_secure_settings"
    private const val EXPOSED = "external_bind"
    private const val PORT = 5555

    private fun prefs(context: Context) =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun isEnabled(context: Context) = prefs(context).getBoolean(ENABLED, false)
    fun isExposed(context: Context) = prefs(context).getBoolean(EXPOSED, false)

    fun enable(context: Context, connectPort: Int? = null): Boolean {
        if (isEnabled(context)) return isExposed(context)
        val packageName = context.packageName
        val originalAdb = Settings.Global.getInt(
            context.contentResolver, Settings.Global.ADB_ENABLED, 0
        )
        val originalDev = Settings.Global.getInt(
            context.contentResolver, Settings.Global.DEVELOPMENT_SETTINGS_ENABLED, 0
        )
        val originalTcp = checkedShell(context, "getprop service.adb.tcp.port", connectPort)
            .substringBefore("__exit:").trim().ifBlank { "-1" }
        val originalWrite = context.checkSelfPermission(Manifest.permission.WRITE_SECURE_SETTINGS) ==
            PackageManager.PERMISSION_GRANTED

        requireSuccess(
            checkedShell(context,
                "pm grant $packageName android.permission.WRITE_SECURE_SETTINGS", connectPort),
            "grant WRITE_SECURE_SETTINGS"
        )
        requireSuccess(
            checkedShell(context,
                "cmd appops set $packageName ACCESS_RESTRICTED_SETTINGS allow", connectPort),
            "grant ACCESS_RESTRICTED_SETTINGS app-op"
        )
        requireSuccess(
            checkedShell(context,
                "settings put global development_settings_enabled 1; settings put global adb_enabled 1",
                connectPort),
            "enable ADB"
        )

        // adbd may restart while changing transports; verify the classic port instead of trusting
        // the command's return text. The user explicitly opts into this port in the settings UI.
        runCatching { LocalAdb.enableTcpip(context, PORT, connectPort) }
        var ready = false
        repeat(8) {
            if (!ready) {
                ready = runCatching {
                    LocalAdb.shellLegacy(context, "echo SIMBRIDGE_ADB_READY", PORT)
                        .contains("SIMBRIDGE_ADB_READY")
                }.getOrDefault(false)
                if (!ready) Thread.sleep(700)
            }
        }
        if (!ready) {
            runCatching {
                LocalAdb.shell(context,
                    (if (originalWrite) "" else "pm revoke $packageName android.permission.WRITE_SECURE_SETTINGS; ") +
                        "cmd appops set $packageName ACCESS_RESTRICTED_SETTINGS default; " +
                        "settings put global development_settings_enabled $originalDev; " +
                        "settings put global adb_enabled $originalAdb; " +
                        "setprop service.adb.tcp.port $originalTcp",
                    connectPort)
            }
            throw IOException("Local ADB port 5555 did not become available. Wireless Debugging is still required.")
        }

        val listeners = runCatching {
            LocalAdb.shellLegacy(context, "ss -ltn | grep ':5555' || true", PORT)
        }.getOrDefault("")
        val exposed = listOf("0.0.0.0:5555", ":::5555", "[::]:5555", "*:5555").any(listeners::contains)
        prefs(context).edit()
            .putBoolean(ENABLED, true)
            .putInt(ORIGINAL_ADB, originalAdb)
            .putInt(ORIGINAL_DEV, originalDev)
            .putString(ORIGINAL_TCP, originalTcp)
            .putBoolean(ORIGINAL_WRITE, originalWrite)
            .putBoolean(EXPOSED, exposed)
            .apply()
        return exposed
    }

    fun disable(context: Context, connectPort: Int? = null) {
        if (!isEnabled(context)) return
        val p = prefs(context)
        val originalAdb = p.getInt(ORIGINAL_ADB, 0)
        val originalDev = p.getInt(ORIGINAL_DEV, 0)
        val originalTcp = p.getString(ORIGINAL_TCP, "-1") ?: "-1"
        val originalWrite = p.getBoolean(ORIGINAL_WRITE, false)
        val packageName = context.packageName
        val cleanup = (if (originalWrite) "" else
            "pm revoke $packageName android.permission.WRITE_SECURE_SETTINGS; ") +
            "cmd appops set $packageName ACCESS_RESTRICTED_SETTINGS default; " +
            "settings put global development_settings_enabled $originalDev; " +
            "settings put global adb_enabled $originalAdb; " +
            "setprop service.adb.tcp.port $originalTcp"
        runCatching { LocalAdb.shell(context, cleanup, connectPort) }
            .onFailure {
                try {
                    Settings.Global.putInt(context.contentResolver,
                        Settings.Global.DEVELOPMENT_SETTINGS_ENABLED, originalDev)
                    Settings.Global.putInt(context.contentResolver, Settings.Global.ADB_ENABLED, originalAdb)
                } catch (error: SecurityException) {
                    Log.w("SimBridgeAdb", "Could not restore the original ADB settings", error)
                }
            }
        p.edit().putBoolean(ENABLED, false).putBoolean(EXPOSED, false).apply()
    }

    fun onBoot(context: Context) = ensureEnabled(context)

    fun ensureEnabled(context: Context) {
        if (!isEnabled(context)) return
        try {
            val resolver = context.contentResolver
            if (Settings.Global.getInt(resolver, Settings.Global.DEVELOPMENT_SETTINGS_ENABLED, 0) != 1) {
                Settings.Global.putInt(resolver, Settings.Global.DEVELOPMENT_SETTINGS_ENABLED, 1)
            }
            if (Settings.Global.getInt(resolver, Settings.Global.ADB_ENABLED, 0) != 1) {
                Settings.Global.putInt(resolver, Settings.Global.ADB_ENABLED, 1)
            }
        } catch (error: SecurityException) {
            Log.w("SimBridgeAdb", "ADB keep-alive permission is missing", error)
        }
    }

    private fun checkedShell(context: Context, command: String, connectPort: Int?): String =
        LocalAdb.shell(context, "$command; echo __exit:$?", connectPort)

    private fun requireSuccess(output: String, action: String) {
        if (!output.contains("__exit:0")) throw IOException("$action failed: $output")
    }
}
""")


# Keep the opt-in ADB recovery permission alive while the foreground relay is running.
RELAY_ADB = RELAY.read_text()
RELAY_ADB = once(
    RELAY_ADB,
    '    private val handler = Handler(Looper.getMainLooper())\n',
    '''    private val handler = Handler(Looper.getMainLooper())
    private val keepAdbOn = object : Runnable {
        override fun run() {
            if (!AdbRecovery.isEnabled(this@RelayService)) return
            AdbRecovery.ensureEnabled(this@RelayService)
            handler.postDelayed(this, 15_000L)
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
        if (AdbRecovery.isEnabled(this)) {
            handler.removeCallbacks(keepAdbOn)
            handler.post(keepAdbOn)
        }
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
route_test.write_text("""package app.ezcall.android

import org.junit.Assert.*
import org.junit.Test

class SimBridgeAudioRouteTest {
    @Test fun a54PrefersRedirectAndCanFallBackToNormal() {
        val route = CallAudioRoute.initial(
            "a54", normalOnly = false, trial = null,
            model = "SM-A546E", build = "CP2A.260605.016.A546EXXUNGZJ5"
        )
        assertFalse(route.normal)
        assertTrue(route.canSwitch)
        val fallback = route.alternate()
        assertNotNull(fallback)
        assertTrue(fallback!!.normal)
        assertFalse(fallback.canSwitch)
    }

    @Test fun explicitNormalChoiceWins() {
        val route = CallAudioRoute.initial(
            "a54-normal", normalOnly = true, trial = null,
            model = "SM-A546E", build = "CP2A.260605.016.A546EXXUNGZJ5"
        )
        assertTrue(route.normal)
        assertFalse(route.canSwitch)
    }

    @Test fun explicitTrialIsNeverOverridden() {
        val redirect = CallAudioRoute.initial(
            "trial-redirect", normalOnly = true, trial = RealCallAudioTest.Mode.REDIRECT,
            model = "SM-A546E", build = "CP2A.260605.016.A546EXXUNGZJ5"
        )
        val normal = CallAudioRoute.initial(
            "trial-normal", normalOnly = false, trial = RealCallAudioTest.Mode.NORMAL,
            model = "SM-A546E", build = "CP2A.260605.016.A546EXXUNGZJ5"
        )
        assertFalse(redirect.normal)
        assertTrue(normal.normal)
        assertFalse(redirect.canSwitch)
        assertFalse(normal.canSwitch)
    }

    @Test fun knownNormalOnlyFirmwareRemainsNormal() {
        val route = CallAudioRoute.initial(
            "a05", normalOnly = false, trial = null,
            model = "SM-A055F", build = "A055FXXUJDZJ1"
        )
        assertTrue(route.normal)
        assertFalse(route.canSwitch)
    }
}
""")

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
(ROOT / "android/app/src/main/java/app/ezcall/android/CallCompanionAccess.kt").write_text("""package app.ezcall.android

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.telecom.TelecomManager

/** Eligibility check for the non-UI Call Companion path; it never requests ROLE_DIALER. */
internal object CallCompanionAccess {
    fun isEnabled(context: Context): Boolean {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) return false
        if (context.checkSelfPermission(Manifest.permission.CALL_COMPANION_APP) != PackageManager.PERMISSION_GRANTED) {
            return false
        }
        return runCatching {
            context.getSystemService(TelecomManager::class.java).hasManageOngoingCallsPermission()
        }.getOrDefault(false)
    }
}
""")

# MANAGE_ONGOING_CALLS is a shell AppOp only, not a manifest permission.
(ROOT / "android/app/src/main/java/app/ezcall/android/CallCompanionProvisioning.kt").write_text("""package app.ezcall.android

import android.content.Context
import java.io.IOException

/** Shell-only Call Companion setup, guarded once per Android boot. */
internal object CallCompanionProvisioning {
    private const val PREFS = "simbridge_companion"
    private const val BOOT_ID = "companion_boot_id"

    fun provision(context: Context, connectPort: Int? = null): String {
        val bootId = LocalAdb.shell(context, "cat /proc/sys/kernel/random/boot_id", connectPort).trim()
        if (bootId.isBlank()) throw IOException("Could not read Android boot_id")
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        if (prefs.getString(BOOT_ID, null) == bootId) return "Call Companion already provisioned for this boot"

        val pkg = context.packageName
        fun run(command: String, label: String) {
            val output = LocalAdb.shell(context, "$command 2>&1; echo __exit:\\$?", connectPort)
            if (!output.contains("__exit:0")) throw IOException("$label failed: $output")
        }
        run("appops set $pkg MANAGE_ONGOING_CALLS allow", "MANAGE_ONGOING_CALLS AppOp")
        run("cmd telecom add-or-remove-call-companion-app $pkg 1", "Telecom companion allowlist")
        if (!prefs.edit().putString(BOOT_ID, bootId).commit()) {
            throw IOException("Could not persist Call Companion boot marker")
        }
        return "SIMBridge Call Companion provisioned for boot $bootId"
    }
}
""")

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
MANIFEST.write_text(manifest)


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
assert "ROLE_DIALER" not in android_sources and "ACTION_DIAL" not in android_sources and "SenderDialerActivity" not in android_sources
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
