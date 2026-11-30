package com.simbridge.gateway

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.telephony.PhoneStateListener
import android.telephony.TelephonyManager
import android.util.Log
import androidx.core.content.ContextCompat
import org.json.JSONObject

/** Per-subscription call-state observer. Caller number is available only when Android
 * permits it (normally READ_CALL_LOG plus device/OS policy). The monitor still reports
 * call state when that optional permission is absent.
 */
@Suppress("DEPRECATION")
class CallStateMonitor(private val context: Context) {
    private val registrations = mutableListOf<Pair<TelephonyManager, PhoneStateListener>>()

    fun start() {
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED) {
            Log.w(TAG, "READ_PHONE_STATE not granted; call monitoring skipped")
            return
        }
        val hasCallLog = ContextCompat.checkSelfPermission(context, Manifest.permission.READ_CALL_LOG) == PackageManager.PERMISSION_GRANTED
        val subscriptionManager = context.getSystemService(android.telephony.SubscriptionManager::class.java)
        val active = runCatching { subscriptionManager.activeSubscriptionInfoList }.getOrNull().orEmpty()
        val base = context.getSystemService(TelephonyManager::class.java)
        active.forEach { info ->
            val tm = base.createForSubscriptionId(info.subscriptionId)
            val listener = object : PhoneStateListener() {
                override fun onCallStateChanged(state: Int, incomingNumber: String?) {
                    val stateName = when (state) {
                        TelephonyManager.CALL_STATE_RINGING -> "RINGING"
                        TelephonyManager.CALL_STATE_OFFHOOK -> "OFFHOOK"
                        else -> "IDLE"
                    }
                    val number = if (state == TelephonyManager.CALL_STATE_RINGING && hasCallLog) incomingNumber.orEmpty() else ""
                    GatewayEventBus.publish(JSONObject().apply {
                        put("type", "CALL_STATE_CHANGED")
                        put("subscriptionId", info.subscriptionId)
                        put("slotIndex", info.simSlotIndex)
                        put("state", stateName)
                        put("phoneNumber", number)
                        put("timestamp", System.currentTimeMillis())
                    })
                }
            }
            runCatching {
                tm.listen(listener, PhoneStateListener.LISTEN_CALL_STATE)
                registrations += tm to listener
            }.onFailure { Log.w(TAG, "Unable to register call listener for slot ${info.simSlotIndex}", it) }
        }
        Log.i(TAG, "Call monitoring registered for ${registrations.size} SIM(s); caller number permission=$hasCallLog")
    }

    fun stop() {
        registrations.forEach { (manager, listener) -> runCatching { manager.listen(listener, PhoneStateListener.LISTEN_NONE) } }
        registrations.clear()
    }

    companion object { private const val TAG = "SIMBridgeCalls" }
}
