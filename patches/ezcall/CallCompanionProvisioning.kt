package app.ezcall.android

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