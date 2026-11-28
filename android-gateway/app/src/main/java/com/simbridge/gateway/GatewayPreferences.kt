package com.simbridge.gateway

import android.content.Context
import java.security.SecureRandom

class GatewayPreferences(context: Context) {
    private val prefs = context.getSharedPreferences("simbridge", Context.MODE_PRIVATE)

    fun getOrCreatePairingToken(): String {
        val existing = prefs.getString("pairing_token", null)
        if (!existing.isNullOrBlank()) return existing
        val bytes = ByteArray(18).also { SecureRandom().nextBytes(it) }
        val token = bytes.joinToString("") { "%02x".format(it) }
        prefs.edit().putString("pairing_token", token).apply()
        return token
    }

    fun getPushProviderUrl(): String = prefs.getString("push_provider_url", "") ?: ""
    fun getPushApiKey(): String = prefs.getString("push_api_key", "") ?: ""
    fun savePushSettings(url: String, apiKey: String) {
        prefs.edit().putString("push_provider_url", url.trim().trimEnd('/'))
            .putString("push_api_key", apiKey.trim()).apply()
    }
    fun saveApnsDeviceToken(token: String) {
        prefs.edit().putString("apns_device_token", token).apply()
    }
    fun getApnsDeviceToken(): String = prefs.getString("apns_device_token", "") ?: ""
}
