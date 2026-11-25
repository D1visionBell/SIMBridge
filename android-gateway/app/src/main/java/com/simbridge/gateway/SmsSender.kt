package com.simbridge.gateway

import android.Manifest
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.telephony.SmsManager
import androidx.core.content.ContextCompat
import org.json.JSONObject
import java.util.UUID

class SmsSender(private val context: Context) {
    fun send(requestId: String, subscriptionId: Int, destination: String, body: String) {
        require(destination.isNotBlank()) { "Recipient is empty" }
        require(body.isNotBlank()) { "Message is empty" }
        check(ContextCompat.checkSelfPermission(context, Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
            "SEND_SMS permission not granted"
        }
        val sms = context.getSystemService(SmsManager::class.java).createForSubscriptionId(subscriptionId)
        val parts = sms.divideMessage(body)
        val sentIntents = ArrayList<PendingIntent>()
        parts.forEachIndexed { index, _ ->
            val intent = Intent(context, SmsSentReceiver::class.java).apply {
                action = "com.simbridge.gateway.SMS_SENT"
                putExtra("requestId", requestId)
                putExtra("partIndex", index)
                putExtra("partCount", parts.size)
            }
            sentIntents += PendingIntent.getBroadcast(
                context, (requestId.hashCode() * 31) + index, intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
        }
        val record = MessageStore(context).insert(
            "OUTGOING", destination, body, subscriptionId,
            System.currentTimeMillis(), "QUEUED", id = requestId
        )
        GatewayEventBus.publish(org.json.JSONObject().apply {
            put("type", "SMS_MESSAGE")
            put("message", org.json.JSONObject().apply {
                put("id", record.id); put("direction", record.direction); put("address", record.address)
                put("body", record.body); put("subscriptionId", record.subscriptionId)
                put("timestamp", record.timestamp); put("status", record.status)
            })
        })
        if (parts.size == 1) {
            sms.sendTextMessage(destination, null, body, sentIntents.first(), null)
        } else {
            sms.sendMultipartTextMessage(destination, null, parts, sentIntents, null)
        }
    }
}
