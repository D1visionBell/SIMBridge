package com.simbridge.gateway

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.core.app.NotificationCompat

class GatewayForegroundService : Service() {
    private var server: GatewayWebSocketServer? = null
    private var callMonitor: CallStateMonitor? = null

    override fun onCreate() {
        super.onCreate()
        GatewayRuntimeState.starting()
        try {
            createNotificationChannel()
            val notification: Notification = NotificationCompat.Builder(this, CHANNEL_ID)
                .setSmallIcon(android.R.drawable.stat_sys_upload)
                .setContentTitle("SIMBridge فعال است")
                .setContentText("درگاه محلی روی پورت 8765 اجرا می‌شود")
                .setOngoing(true)
                .build()

            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(
                    NOTIFICATION_ID,
                    notification,
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING
                )
            } else {
                startForeground(NOTIFICATION_ID, notification)
            }

            server = GatewayWebSocketServer(applicationContext).also { it.start() }
            callMonitor = CallStateMonitor(applicationContext).also { it.start() }
            Log.i(TAG, "SIMBridge gateway service created; WebSocket server start requested")
        } catch (error: Exception) {
            Log.e(TAG, "Unable to start SIMBridge gateway", error)
            GatewayRuntimeState.failed(error.localizedMessage ?: error.javaClass.simpleName)
            stopSelf()
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int = START_STICKY

    override fun onDestroy() {
        callMonitor?.stop()
        server?.dispose()
        server = null
        callMonitor = null
        GatewayRuntimeState.stopped()
        Log.i(TAG, "SIMBridge gateway service stopped")
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private fun createNotificationChannel() {
        val channel = NotificationChannel(CHANNEL_ID, "SIMBridge Gateway", NotificationManager.IMPORTANCE_LOW)
        getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    companion object {
        private const val TAG = "SIMBridgeGateway"
        private const val CHANNEL_ID = "simbridge_gateway"
        private const val NOTIFICATION_ID = 4201
    }
}
