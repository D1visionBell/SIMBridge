package com.simbridge.gateway

import android.content.Context
import android.util.Log
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/** Sends an incoming-SMS alert to the separately hosted APNs provider. Never stores APNs private keys on Android. */
class ApnsPushClient(context: Context) {
    private val appContext = context.applicationContext

    fun notifyIncomingSms(sender: String) {
        val prefs = GatewayPreferences(appContext)
        val endpoint = prefs.getPushProviderUrl().trimEnd('/')
        val apiKey = prefs.getPushApiKey()
        val deviceToken = prefs.getApnsDeviceToken()
        if (endpoint.isBlank() || apiKey.isBlank() || deviceToken.isBlank()) {
            Log.i(TAG, "APNS_SKIP configured=${endpoint.isNotBlank() && apiKey.isNotBlank()} token=${deviceToken.isNotBlank()}")
            return
        }
        if (!endpoint.startsWith("https://", ignoreCase = true)) {
            Log.w(TAG, "APNS_SKIP provider URL must use HTTPS")
            return
        }
        executor.execute {
            var connection: HttpURLConnection? = null
            try {
                connection = (URL("$endpoint/v1/notify").openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 8000
                    readTimeout = 8000
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json")
                    setRequestProperty("Authorization", "Bearer $apiKey")
                }
                val payload = JSONObject().put("deviceToken", deviceToken)
                    .put("title", "پیامک جدید")
                    .put("body", "پیامک جدید از ${sender.ifBlank { "شماره ناشناس" }}")
                connection.outputStream.use { it.write(payload.toString().toByteArray(Charsets.UTF_8)) }
                val code = connection.responseCode
                Log.i(TAG, "APNS_NOTIFY responseCode=$code")
                if (code !in 200..299) {
                    val error = connection.errorStream?.bufferedReader()?.use { it.readText() }.orEmpty()
                    Log.w(TAG, "APNS_NOTIFY rejected code=$code body=${error.take(300)}")
                }
            } catch (error: Exception) {
                Log.w(TAG, "APNS_NOTIFY failed: ${error.localizedMessage}")
            } finally {
                connection?.disconnect()
            }
        }
    }

    companion object {
        private const val TAG = "SIMBridgeAPNS"
        private val executor = Executors.newSingleThreadExecutor()
    }
}
