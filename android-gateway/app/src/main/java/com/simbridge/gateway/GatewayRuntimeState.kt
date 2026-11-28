package com.simbridge.gateway

import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import java.net.Inet4Address
import java.net.NetworkInterface
import java.util.Collections

/** In-process state shared by the foreground service and the Compose screen. */
object GatewayRuntimeState {
    private val mainHandler = Handler(Looper.getMainLooper())

    var status by mutableStateOf("متوقف")
        private set
    var addresses by mutableStateOf<List<String>>(emptyList())
        private set
    var lastError by mutableStateOf("")
        private set
    var bleStatus by mutableStateOf("آماده‌به‌کار نیست")
        private set

    private fun onMain(block: () -> Unit) {
        if (Looper.myLooper() == Looper.getMainLooper()) block() else mainHandler.post(block)
    }

    fun starting() = onMain {
        status = "در حال راه‌اندازی"
        lastError = ""
        addresses = emptyList()
    }

    fun running(foundAddresses: List<String>) = onMain {
        status = "Gateway فعال است · پورت 8765"
        addresses = foundAddresses
        lastError = ""
    }

    fun refreshAddresses() = onMain {
        addresses = GatewayNetworkInfo.localIpv4Addresses()
    }

    fun updateBleStatus(message: String) = onMain { bleStatus = message }

    fun failed(message: String) = onMain {
        status = "خطا در راه‌اندازی Gateway"
        lastError = message
    }

    fun stopped() = onMain {
        status = "متوقف"
        addresses = emptyList()
        bleStatus = "متوقف"
    }
}

object GatewayNetworkInfo {
    /** Lists IPv4 addresses without reading phone, SIM, or subscriber identifiers. */
    fun localIpv4Addresses(): List<String> {
        return runCatching {
            val interfaces = NetworkInterface.getNetworkInterfaces() ?: return emptyList()
            Collections.list(interfaces)
                .filter { networkInterface ->
                    runCatching { networkInterface.isUp && !networkInterface.isLoopback }.getOrDefault(false)
                }
                .flatMap { networkInterface ->
                    Collections.list(networkInterface.inetAddresses)
                        .filterIsInstance<Inet4Address>()
                        .filter { !it.isLoopbackAddress && !it.isLinkLocalAddress }
                        .map { address ->
                            val name = networkInterface.name
                            val lower = name.lowercase()
                            val wifiLike = lower.contains("wlan") || lower.contains("wifi") || lower.contains("softap") || lower.startsWith("ap")
                            Triple(if (wifiLike) 0 else 1, name, address.hostAddress.orEmpty())
                        }
                }
                .distinctBy { "${it.second}:${it.third}" }
                .sortedWith(compareBy<Triple<Int, String, String>> { it.first }.thenBy { it.second })
                .map { (priority, name, address) ->
                    val label = if (priority == 0) "Wi-Fi/Hotspot" else name
                    "$label ($name): $address"
                }
        }.getOrDefault(emptyList())
    }
}
