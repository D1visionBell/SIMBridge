package com.simbridge.gateway

import android.Manifest
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.provider.Telephony
import android.telephony.SubscriptionManager
import androidx.core.content.ContextCompat
import org.json.JSONObject

class SmsReceivedReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Telephony.Sms.Intents.SMS_RECEIVED_ACTION) return
        val messages = runCatching { Telephony.Sms.Intents.getMessagesFromIntent(intent).orEmpty() }
            .getOrDefault(emptyArray())
        if (messages.isEmpty()) return
        val address = messages.first().originatingAddress.orEmpty()
        val body = messages.joinToString(separator = "") { it.messageBody.orEmpty() }
        val subId = resolveSubscriptionId(context, intent)
        val timestamp = messages.minOfOrNull { it.timestampMillis } ?: System.currentTimeMillis()

        runCatching {
            val record = MessageStore(context).insert("INCOMING", address, body, subId, timestamp, "RECEIVED")
            GatewayEventBus.publish(JSONObject().apply {
                put("type", "SMS_RECEIVED")
                put("message", JSONObject().apply {
                    put("id", record.id); put("direction", record.direction); put("address", record.address)
                    put("body", record.body); put("subscriptionId", record.subscriptionId)
                    put("timestamp", record.timestamp); put("status", record.status)
                })
            })
        }
    }

    /**
     * SMS_RECEIVED_ACTION does not standardize a SIM/subscription extra.
     * Some OEM builds expose subscription/slot extras; otherwise return INVALID.
     * Never guess the SIM from sender number or the user's default-SMS preference.
     */
    private fun resolveSubscriptionId(context: Context, intent: Intent): Int {
        val direct = when (val raw = intent.extras?.get("subscription")) {
            is Int -> raw
            is Long -> raw.toInt()
            else -> -1
        }
        if (direct >= 0) return direct

        val slot = intent.getIntExtra("slot", intent.getIntExtra("simSlotIndex", -1))
        if (slot < 0) return SubscriptionManager.INVALID_SUBSCRIPTION_ID
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED) {
            return SubscriptionManager.INVALID_SUBSCRIPTION_ID
        }
        val active = runCatching {
            context.getSystemService(SubscriptionManager::class.java).activeSubscriptionInfoList
        }.getOrNull().orEmpty()
        return active.firstOrNull { it.simSlotIndex == slot }?.subscriptionId
            ?: SubscriptionManager.INVALID_SUBSCRIPTION_ID
    }
}
