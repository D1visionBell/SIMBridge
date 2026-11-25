package com.simbridge.gateway

import org.json.JSONObject
import java.util.concurrent.CopyOnWriteArrayList

object GatewayEventBus {
    private val listeners = CopyOnWriteArrayList<(JSONObject) -> Unit>()
    fun subscribe(listener: (JSONObject) -> Unit) { listeners += listener }
    fun unsubscribe(listener: (JSONObject) -> Unit) { listeners -= listener }
    fun publish(event: JSONObject) { listeners.forEach { listener -> runCatching { listener(event) } } }
}
