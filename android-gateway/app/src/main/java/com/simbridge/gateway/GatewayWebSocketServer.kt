package com.simbridge.gateway

import android.content.Context
import android.util.Log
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
    private val token = GatewayPreferences(context).getOrCreatePairingToken()
    private val eventListener: (JSONObject) -> Unit = { event -> broadcast(event) }

    override fun onStart() {
        GatewayEventBus.subscribe(eventListener)
        val addresses = GatewayNetworkInfo.localIpv4Addresses()
        GatewayRuntimeState.running(addresses)
        Log.i(TAG, "WebSocket server listening on 0.0.0.0:$PORT; addresses=$addresses")
    }

    override fun onOpen(conn: WebSocket, handshake: ClientHandshake) {
        Log.i(TAG, "Client connected from ${conn.remoteSocketAddress}")
        conn.send(JSONObject().put("type", "PAIRING_REQUIRED").toString())
    }

    override fun onMessage(conn: WebSocket, message: String) {
        runCatching {
            val json = JSONObject(message)
            when (json.optString("type")) {
                "AUTH" -> {
                    val provided = json.optString("token")
                    val matches = MessageDigest.isEqual(token.toByteArray(), provided.toByteArray())
                    if (!matches) {
                        Log.w(TAG, "Pairing rejected: invalid token")
                        conn.close(1008, "Authentication failed")
                    } else {
                        authenticated += conn
                        Log.i(TAG, "iPhone client authenticated")
                        conn.send(JSONObject().put("type", "AUTH_OK").put("device", "SIMBridge Android Gateway").put("protocolVersion", 1).toString())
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
                }
                "SIM_LIST_REQUEST" -> if (conn in authenticated) sendSimList(conn)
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
        Log.i(TAG, "Client disconnected: code=$code reason=$reason")
    }

    override fun onError(conn: WebSocket?, ex: Exception) {
        Log.e(TAG, "WebSocket server error", ex)
        if (conn == null) {
            GatewayRuntimeState.failed(ex.localizedMessage ?: "WebSocket server error")
        }
    }

    private fun sendSimList(conn: WebSocket) {
        conn.send(JSONObject().put("type", "SIM_LIST").put("sims", SimRepository(context).listAsJson()).toString())
    }

    private fun broadcast(event: JSONObject) {
        val wire = event.toString()
        authenticated.toList().forEach { socket ->
            if (socket.isOpen) runCatching { socket.send(wire) }
        }
    }

    fun dispose() {
        GatewayEventBus.unsubscribe(eventListener)
        authenticated.clear()
        runCatching { stop(1000) }
    }

    companion object {
        private const val TAG = "SIMBridgeWebSocket"
        const val PORT = 8765
    }
}
