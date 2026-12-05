package app.ezcall.android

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
    private const val ORIGINAL_APP_OP = "original_access_restricted_settings_appop"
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
        val originalAppOp = runCatching {
            val output = checkedShell(context,
                "cmd appops get $packageName ACCESS_RESTRICTED_SETTINGS", connectPort)
                .substringBefore("__exit:")
            Regex("ACCESS_RESTRICTED_SETTINGS:\\s*(allow|ignore|deny|default|foreground|errored)")
                .find(output)?.groupValues?.get(1)
        }.getOrNull() ?: "default"
        val originalWrite = context.checkSelfPermission(Manifest.permission.WRITE_SECURE_SETTINGS) ==
            PackageManager.PERMISSION_GRANTED

        try {
            requireSuccess(
                checkedShell(context,
                    "pm grant $packageName android.permission.WRITE_SECURE_SETTINGS", connectPort),
                "grant WRITE_SECURE_SETTINGS"
            )
            if (context.checkSelfPermission(Manifest.permission.WRITE_SECURE_SETTINGS) !=
                PackageManager.PERMISSION_GRANTED) {
                throw IOException("WRITE_SECURE_SETTINGS was not granted to SIMBridge")
            }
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
                throw IOException("Local ADB port 5555 did not become available. Wireless Debugging is still required.")
            }

            val listeners = runCatching {
                LocalAdb.shellLegacy(context, "ss -ltn | grep ':5555' || true", PORT)
            }.getOrDefault("")
            val exposed = listOf("0.0.0.0:5555", ":::5555", "[::]:5555", "*:5555")
                .any(listeners::contains)
            prefs(context).edit()
                .putBoolean(ENABLED, true)
                .putInt(ORIGINAL_ADB, originalAdb)
                .putInt(ORIGINAL_DEV, originalDev)
                .putString(ORIGINAL_TCP, originalTcp)
                .putBoolean(ORIGINAL_WRITE, originalWrite)
                .putString(ORIGINAL_APP_OP, originalAppOp)
                .putBoolean(EXPOSED, exposed)
                .apply()
            return exposed
        } catch (error: Exception) {
            val cleanup = (if (originalWrite) "" else
                "pm revoke $packageName android.permission.WRITE_SECURE_SETTINGS; ") +
                "cmd appops set $packageName ACCESS_RESTRICTED_SETTINGS $originalAppOp; " +
                "settings put global development_settings_enabled $originalDev; " +
                "settings put global adb_enabled $originalAdb; " +
                "setprop service.adb.tcp.port $originalTcp"
            val localCleanup = runCatching { LocalAdb.shellLegacy(context, cleanup, PORT) }
            if (localCleanup.isFailure) {
                runCatching { LocalAdb.shell(context, cleanup, connectPort) }
            }
            throw error
        }
    }

    fun disable(context: Context, connectPort: Int? = null) {
        if (!isEnabled(context)) return
        val p = prefs(context)
        val originalAdb = p.getInt(ORIGINAL_ADB, 0)
        val originalDev = p.getInt(ORIGINAL_DEV, 0)
        val originalTcp = p.getString(ORIGINAL_TCP, "-1") ?: "-1"
        val originalWrite = p.getBoolean(ORIGINAL_WRITE, false)
        val originalAppOp = p.getString(ORIGINAL_APP_OP, "default") ?: "default"
        val packageName = context.packageName
        val cleanup = (if (originalWrite) "" else
            "pm revoke $packageName android.permission.WRITE_SECURE_SETTINGS; ") +
            "cmd appops set $packageName ACCESS_RESTRICTED_SETTINGS $originalAppOp; " +
            "settings put global development_settings_enabled $originalDev; " +
            "settings put global adb_enabled $originalAdb; " +
            "setprop service.adb.tcp.port $originalTcp"
        val localCleanup = runCatching { LocalAdb.shellLegacy(context, cleanup, PORT) }
        if (localCleanup.isFailure) {
            runCatching { LocalAdb.shell(context, cleanup, connectPort) }
                .onFailure {
                    try {
                        Settings.Global.putInt(context.contentResolver,
                            Settings.Global.DEVELOPMENT_SETTINGS_ENABLED, originalDev)
                        Settings.Global.putInt(context.contentResolver,
                            Settings.Global.ADB_ENABLED, originalAdb)
                    } catch (error: SecurityException) {
                        Log.w("SimBridgeAdb", "Could not restore the original ADB settings", error)
                    }
                }
        }
        p.edit().putBoolean(ENABLED, false).putBoolean(EXPOSED, false).apply()
    }

    fun onBoot(context: Context) = ensureEnabled(context)

    fun ensureEnabled(context: Context) {
        if (!isEnabled(context)) return
        if (context.checkSelfPermission(Manifest.permission.WRITE_SECURE_SETTINGS) !=
            PackageManager.PERMISSION_GRANTED) {
            prefs(context).edit().putBoolean(ENABLED, false).apply()
            Log.w("SimBridgeAdb", "ADB recovery disabled because WRITE_SECURE_SETTINGS was revoked")
            return
        }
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
