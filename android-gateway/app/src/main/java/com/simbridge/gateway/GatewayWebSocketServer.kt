package com.simbridge.gateway

import android.content.Context
import android.util.Log
import android.util.Base64
import java.security.SecureRandom
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import org.java_websocket.WebSocket
import org.java_websocket.handshake.ClientHandshake
import org.java_websocket.server.WebSocketServer
import org.json.JSONObject
import java.net.InetSocketAddress
import java.security.MessageDigest
import java.util.concurrent.ConcurrentHashMap

class GatewayWebSocketServer(private val context: Context) :
    WebSocketServer(InetSocketAddress("0.0.0.0", PORT)) {

    private val authenticated = ConcurrentHashMap.newKeySet<WebSocket>()
    private val pendingChallenges = ConcurrentHashMap<WebSocket, ByteArray>()
    private val token = GatewayPreferences(context).getOrCreatePairingToken()
    private val eventListener: (JSONObject) -> Unit = { event -> broadcast(event) }

    override fun onStart() {
        GatewayEventBus.subscribe(eventListener)
        val addresses = GatewayNetworkInfo.localIpv4Addresses()
        GatewayRuntimeState.running(addresses)
        Log.i(TAG, "WebSocket server listening on 0.0.0.0:$PORT; addresses=$addresses")
    }

    override fun onOpen(conn: WebSocket, handshake: ClientHandshake) {
        Log.i(TAG, "WS_OPEN remote=${conn.remoteSocketAddress} resource=${handshake.resourceDescriptor}")
        val challenge = ByteArray(32).also { SecureRandom().nextBytes(it) }
        pendingChallenges[conn] = challenge
        conn.send(JSONObject().put("type", "PAIRING_REQUIRED").put("challenge", b64(challenge)).toString())
        Log.i(TAG, "WS_SENT type=PAIRING_REQUIRED challengeBytes=${challenge.size} remote=${conn.remoteSocketAddress}")
    }

    override fun onMessage(conn: WebSocket, message: String) {
        runCatching {
            val json = JSONObject(message)
            val frameType = json.optString("type", "UNKNOWN")
            Log.i(TAG, "WS_RECEIVED type=$frameType remote=${conn.remoteSocketAddress} bytes=${message.toByteArray().size}")
            when (frameType) {
                "AUTH" -> {
                    val provided = json.optString("token")
                    val matches = MessageDigest.isEqual(token.toByteArray(), provided.toByteArray())
                    pendingChallenges.remove(conn)?.fill(0)
                    Log.i(TAG, "TOKEN_AUTH_CHECK matched=$matches providedLength=${provided.length}")
                    if (matches) authenticate(conn) else {
                        Log.w(TAG, "AUTH_REJECTED reason=invalid_token remote=${conn.remoteSocketAddress}")
                        conn.close(1008, "Authentication failed")
                    }
                }
                "BLE_AUTH" -> {
                    val challenge = pendingChallenges.remove(conn)
                    val secret = PairingSecretStore.load(context)
                    val supplied = runCatching { Base64.decode(json.optString("proof"), Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING) }.getOrNull()
                    val expected = if (challenge != null && secret != null) hmacSha256(secret, "SIMBridge WS auth v1".toByteArray(Charsets.UTF_8) + challenge) else null
                    val matches = expected != null && supplied != null && MessageDigest.isEqual(expected, supplied)
                    challenge?.fill(0); secret?.fill(0); expected?.fill(0); supplied?.fill(0)
                    Log.i(TAG, "BLE_AUTH_CHECK matched=$matches")
                    if (matches) authenticate(conn) else {
                        Log.w(TAG, "AUTH_REJECTED reason=invalid_ble_proof")
                        conn.close(1008, "BLE authentication failed")
                    }
                }
                "SIM_LIST_REQUEST" -> if (conn in authenticated) sendSimList(conn)
                "APNS_REGISTER" -> if (conn in authenticated) {
                    val deviceToken = json.optString("deviceToken").lowercase()
                    if (deviceToken.matches(Regex("^[0-9a-f]{64,256}$"))) {
                        GatewayPreferences(context).saveApnsDeviceToken(deviceToken)
                        Log.i(TAG, "APNS_TOKEN_REGISTERED length=${deviceToken.length}")
                        conn.send(JSONObject().put("type", "APNS_REGISTERED").toString())
                    } else {
                        Log.w(TAG, "APNS_TOKEN_REJECTED invalid_length_or_format")
                    }
                }
                "SMS_SEND_REQUEST" -> {
                    if (conn !in authenticated) return
                    val requestId = json.optString("requestId").ifBlank { java.util.UUID.randomUUID().toString() }
                    SmsSender(context).send(
                        requestId,
                        json.getInt("subscriptionId"),
                        json.getString("to"),
                        json.getString("body")
                    )
                }
            }
        }.onFailure { error ->
            Log.e(TAG, "Failed to process WebSocket message", error)
            if (conn.isOpen && conn in authenticated) {
                conn.send(JSONObject().put("type", "ERROR").put("message", error.message ?: "Request failed").toString())
            }
        }
    }

    override fun onClose(conn: WebSocket, code: Int, reason: String, remote: Boolean) {
        authenticated -= conn
        pendingChallenges.remove(conn)?.fill(0)
        Log.i(TAG, "WS_CLOSED remote=${conn.remoteSocketAddress} code=$code reason=$reason remoteInitiated=$remote")
    }

    override fun onError(conn: WebSocket?, ex: Exception) {
        Log.e(TAG, "WebSocket server error", ex)
        if (conn == null) {
            GatewayRuntimeState.failed(ex.localizedMessage ?: "WebSocket server error")
        }
    }

    private fun authenticate(conn: WebSocket) {
        authenticated += conn
        Log.i(TAG, "AUTH_ACCEPTED remote=${conn.remoteSocketAddress}")
        conn.send(JSONObject().put("type", "AUTH_OK").put("device", "SIMBridge Android Gateway").put("protocolVersion", 2).put("authMethod", "paired-device-or-token").toString())
        sendSimList(conn)
        val history = org.json.JSONArray()
        MessageStore(context).recent(100).forEach { item ->
            history.put(JSONObject().apply {
                put("id", item.id); put("direction", item.direction); put("address", item.address)
                put("body", item.body); put("subscriptionId", item.subscriptionId)
                put("timestamp", item.timestamp); put("status", item.status)
            })
        }
        conn.send(JSONObject().put("type", "SYNC_MESSAGES").put("messages", history).toString())
    }

    private fun hmacSha256(key: ByteArray, data: ByteArray): ByteArray {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(key, "HmacSHA256"))
        return mac.doFinal(data)
    }

    private fun b64(bytes: ByteArray): String = Base64.encodeToString(bytes, Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING)

    private fun sendSimList(conn: WebSocket) {
        conn.send(JSONObject().put("type", "SIM_LIST").put("sims", SimRepository(context).listAsJson()).toString())
    }

    private fun broadcast(event: JSONObject) {
        if (event.optString("type") == "SMS_RECEIVED") {
            val sender = event.optJSONObject("message")?.optString("address").orEmpty()
            ApnsPushClient(context).notifyIncomingSms(sender)
        }
        val wire = event.toString()
        authenticated.toList().forEach { socket ->
            if (socket.isOpen) runCatching { socket.send(wire) }
        }
    }

    fun dispose() {
        GatewayEventBus.unsubscribe(eventListener)
        authenticated.clear()
        pendingChallenges.values.forEach { it.fill(0) }
        pendingChallenges.clear()
        runCatching { stop(1000) }
    }

    companion object {
        private const val TAG = "SIMBridgeWebSocket"
        const val PORT = 8765
    }
}
