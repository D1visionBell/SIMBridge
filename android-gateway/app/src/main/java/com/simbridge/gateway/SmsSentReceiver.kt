package com.simbridge.gateway

import android.app.Activity
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import org.json.JSONArray
import org.json.JSONObject

class SmsSentReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val requestId = intent.getStringExtra("requestId") ?: return
        val partIndex = intent.getIntExtra("partIndex", 0)
        val partCount = intent.getIntExtra("partCount", 1)
        val partStatus = if (resultCode == Activity.RESULT_OK) "SENT" else "FAILED"
        val prefs = context.getSharedPreferences("simbridge_sms_parts", Context.MODE_PRIVATE)
        val key = "result_$requestId"
        val results = runCatching { JSONArray(prefs.getString(key, "[]")) }.getOrDefault(JSONArray())
        results.put(JSONObject().put("partIndex", partIndex).put("status", partStatus))
        prefs.edit().putString(key, results.toString()).apply()

        if (results.length() >= partCount) {
            val finalStatus = (0 until results.length()).all { index ->
                results.optJSONObject(index)?.optString("status") == "SENT"
            }.let { if (it) "SENT" else "FAILED" }
            MessageStore(context).updateStatus(requestId, finalStatus)
            prefs.edit().remove(key).apply()
            GatewayEventBus.publish(JSONObject().apply {
                put("type", "SMS_SEND_RESULT")
                put("requestId", requestId)
                put("status", finalStatus)
                put("parts", partCount)
            })
        }
    }
}
