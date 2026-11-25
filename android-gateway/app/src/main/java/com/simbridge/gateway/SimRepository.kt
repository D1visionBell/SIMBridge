package com.simbridge.gateway

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.telephony.SubscriptionInfo
import android.telephony.SubscriptionManager
import androidx.core.content.ContextCompat
import org.json.JSONArray
import org.json.JSONObject

/** Safe, user-visible SIM metadata. Deliberately excludes phone number, ICCID and IMEI. */
data class ActiveSimInfo(
    val subscriptionId: Int,
    val slotIndex: Int,
    val displayName: String,
    val carrierName: String
)

class SimRepository(private val context: Context) {
    fun activeSubscriptions(): List<ActiveSimInfo> {
        if (ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.READ_PHONE_STATE
            ) != PackageManager.PERMISSION_GRANTED
        ) return emptyList()

        return runCatching {
            val manager = context.getSystemService(SubscriptionManager::class.java)
            manager.activeSubscriptionInfoList.orEmpty()
                .sortedWith(compareBy<SubscriptionInfo> { it.simSlotIndex }.thenBy { it.subscriptionId })
                .map { sim ->
                    ActiveSimInfo(
                        subscriptionId = sim.subscriptionId,
                        slotIndex = sim.simSlotIndex,
                        displayName = sim.displayName?.toString()?.takeIf { it.isNotBlank() }
                            ?: "SIM ${sim.simSlotIndex + 1}",
                        carrierName = sim.carrierName?.toString().orEmpty()
                    )
                }
        }.getOrDefault(emptyList())
    }

    fun listAsJson(): JSONArray = JSONArray().apply {
        activeSubscriptions().forEach { sim ->
            put(JSONObject().apply {
                put("subscriptionId", sim.subscriptionId)
                put("slotIndex", sim.slotIndex)
                put("displayName", sim.displayName)
                put("carrierName", sim.carrierName)
            })
        }
    }
}
