package com.simbridge.gateway

import android.telecom.Call
import android.telecom.InCallService
import android.telecom.VideoProfile
import android.app.role.RoleManager
import android.content.Context
import android.util.Log
import java.util.concurrent.CopyOnWriteArrayList

/**
 * Receives Telecom calls while SIMBridge is explicitly selected as the default dialer.
 * The iPhone sends authenticated commands over the existing AES-GCM BLE channel;
 * this service performs only the corresponding Telecom action on the Android phone.
 */
class SimBridgeInCallService : InCallService() {
    override fun onCreate() {
        super.onCreate()
        Log.i(TAG, "InCallService attached")
        CallControlBridge.setServiceAvailable(true)
    }

    override fun onCallAdded(call: Call) {
        super.onCallAdded(call)
        CallControlBridge.add(call)
        Log.i(TAG, "Call added state=${call.state} handle=${call.details.handle}")
        call.registerCallback(object : Call.Callback() {
            override fun onStateChanged(call: Call, state: Int) {
                Log.i(TAG, "Call state changed state=$state")
                CallControlBridge.notifyStateChanged()
            }
        })
        CallControlBridge.notifyStateChanged()
        runCatching {
            startActivity(android.content.Intent(this, InCallActivity::class.java).apply {
                addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_SINGLE_TOP)
            })
        }.onFailure { Log.w(TAG, "Unable to launch in-call UI", it) }
    }

    override fun onCallRemoved(call: Call) {
        CallControlBridge.remove(call)
        CallControlBridge.notifyStateChanged()
        Log.i(TAG, "Call removed")
        super.onCallRemoved(call)
    }

    override fun onDestroy() {
        CallControlBridge.clear()
        CallControlBridge.setServiceAvailable(false)
        super.onDestroy()
    }

    companion object { private const val TAG = "SIMBridgeInCall" }
}

object CallControlBridge {
    private val calls = CopyOnWriteArrayList<Call>()
    @Volatile private var serviceAvailable = false
    @Volatile var stateListener: ((String, String) -> Unit)? = null

    fun setServiceAvailable(available: Boolean) { serviceAvailable = available }
    fun add(call: Call) { if (!calls.contains(call)) calls.add(call); notifyStateChanged() }
    fun remove(call: Call) { calls.remove(call); notifyStateChanged() }
    fun clear() { calls.clear(); notifyStateChanged() }

    fun currentState(): String = calls.firstOrNull { it.state == Call.STATE_RINGING }?.let { "RINGING" }
        ?: calls.firstOrNull { it.state == Call.STATE_ACTIVE }?.let { "ACTIVE" }
        ?: calls.firstOrNull { it.state == Call.STATE_DIALING }?.let { "DIALING" }
        ?: calls.firstOrNull { it.state == Call.STATE_CONNECTING }?.let { "CONNECTING" }
        ?: calls.firstOrNull { it.state == Call.STATE_HOLDING }?.let { "HOLDING" }
        ?: "IDLE"

    fun currentNumber(): String = calls.firstOrNull { it.state != Call.STATE_DISCONNECTED }
        ?.details?.handle?.schemeSpecificPart.orEmpty()

    fun notifyStateChanged() { stateListener?.invoke(currentState(), currentNumber()) }

    fun execute(context: Context, action: String): Pair<Boolean, String> {
        val roleManager = context.getSystemService(RoleManager::class.java)
        if (!roleManager.isRoleAvailable(RoleManager.ROLE_DIALER) ||
            !roleManager.isRoleHeld(RoleManager.ROLE_DIALER)) {
            return false to "DEFAULT_DIALER_REQUIRED"
        }
        if (!serviceAvailable) return false to "IN_CALL_SERVICE_NOT_READY"

        val target = when (action) {
            "ANSWER", "DECLINE" -> calls.firstOrNull { it.state == Call.STATE_RINGING }
            "HANGUP" -> calls.firstOrNull {
                it.state == Call.STATE_ACTIVE || it.state == Call.STATE_DIALING ||
                    it.state == Call.STATE_CONNECTING || it.state == Call.STATE_HOLDING
            }
            else -> return false to "UNSUPPORTED_CALL_ACTION"
        } ?: return false to "NO_MATCHING_CALL"

        return try {
            when (action) {
                "ANSWER" -> target.answer(VideoProfile.STATE_AUDIO_ONLY)
                "DECLINE" -> target.reject(false, null)
                "HANGUP" -> target.disconnect()
            }
            true to "${action}_REQUEST_ACCEPTED"
        } catch (error: SecurityException) {
            false to "SECURITY_EXCEPTION:${error.localizedMessage ?: "permission denied"}"
        } catch (error: Exception) {
            false to "CALL_ACTION_FAILED:${error.localizedMessage ?: error.javaClass.simpleName}"
        }
    }
}
