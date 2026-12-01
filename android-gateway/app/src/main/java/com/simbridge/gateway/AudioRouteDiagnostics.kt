package com.simbridge.gateway

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.media.MediaCodecList
import android.os.Build
import androidx.core.content.ContextCompat

/**
 * Read-only audio capability diagnostics.
 *
 * This deliberately does not capture microphone/call audio, change audio routing,
 * request privileged permissions, or start a vendor PCM helper.
 */
object AudioRouteDiagnostics {
    fun collect(context: Context): List<String> {
        val lines = mutableListOf<String>()
        val audio = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
        lines += "AUDIO_DIAG version=1 sdk=${Build.VERSION.SDK_INT}"
        lines += "AUDIO_DIAG mode=${audio.mode} musicVolume=${audio.getStreamVolume(AudioManager.STREAM_MUSIC)}"
        lines += "AUDIO_DIAG recordAudioGranted=${ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED}"
        lines += "AUDIO_DIAG captureAudioOutputGranted=${ContextCompat.checkSelfPermission(context, "android.permission.CAPTURE_AUDIO_OUTPUT") == PackageManager.PERMISSION_GRANTED}"
        lines += "AUDIO_DIAG communicationDevice=${if (Build.VERSION.SDK_INT >= 31) audio.communicationDevice?.let { deviceLabel(it) } ?: "none" else "api<31"}"

        runCatching {
            audio.getDevices(AudioManager.GET_DEVICES_INPUTS).forEach {
                lines += "AUDIO_DIAG input ${deviceLabel(it)}"
            }
            audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS).forEach {
                lines += "AUDIO_DIAG output ${deviceLabel(it)}"
            }
        }.onFailure { lines += "AUDIO_DIAG deviceEnumerationError=${it.javaClass.simpleName}" }

        runCatching {
            val opus = MediaCodecList(MediaCodecList.REGULAR_CODECS).codecInfos
                .filter { info -> info.supportedTypes.any { it.equals("audio/opus", ignoreCase = true) } }
            if (opus.isEmpty()) lines += "AUDIO_DIAG opusCodec=unavailable"
            opus.forEach { info ->
                lines += "AUDIO_DIAG opusCodec name=${info.name} encoder=${info.isEncoder}"
            }
        }.onFailure { lines += "AUDIO_DIAG codecEnumerationError=${it.javaClass.simpleName}" }

        lines += "AUDIO_DIAG limitation=public_app_api_does_not_grant_cellular_call_capture_or_telephony_tx_injection"
        return lines
    }

    private fun deviceLabel(device: AudioDeviceInfo): String =
        "type=${device.type} product=${device.productName} id=${device.id} source=${device.isSource} sink=${device.isSink}"
}
