package com.simbridge.gateway

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.telephony.TelephonyCallback
import android.telephony.TelephonyManager
import androidx.core.content.ContextCompat
import org.json.JSONObject

class CallStateMonitor(private val context: Context) {
    private val registrations = mutableListOf<Pair<TelephonyManager, TelephonyCallback>>()

    fun start() {
        if (Build.VERSION.SDK_INT < 31) return
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED) return
        val subscriptionManager = context.getSystemService(android.telephony.SubscriptionManager::class.java)
        val active = runCatching { subscriptionManager.activeSubscriptionInfoList }.getOrNull().orEmpty()
        active.forEach { info ->
            val tm = context.getSystemService(TelephonyManager::class.java).createForSubscriptionId(info.subscriptionId)
            val callback = object : TelephonyCallback(), TelephonyCallback.CallStateListener {
                override fun onCallStateChanged(state: Int) {
                    val stateName = when (state) {
                        TelephonyManager.CALL_STATE_RINGING -> "RINGING"
                        TelephonyManager.CALL_STATE_OFFHOOK -> "OFFHOOK"
                        else -> "IDLE"
                    }
                    GatewayEventBus.publish(JSONObject().apply {
                        put("type", "CALL_STATE_CHANGED")
                        put("subscriptionId", info.subscriptionId)
                        put("slotIndex", info.simSlotIndex)
                        put("state", stateName)
                        put("timestamp", System.currentTimeMillis())
                    })
                }
            }
            runCatching {
                tm.registerTelephonyCallback(context.mainExecutor, callback)
                registrations += tm to callback
            }
        }
    }

    fun stop() {
        registrations.forEach { (manager, callback) -> runCatching { manager.unregisterTelephonyCallback(callback) } }
        registrations.clear()
    }
}
