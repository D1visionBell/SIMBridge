package app.ezcall.android

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.telecom.TelecomManager

/** Eligibility check for the non-UI Call Companion path; Samsung Phone keeps call UI ownership. */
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