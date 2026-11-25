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
}
