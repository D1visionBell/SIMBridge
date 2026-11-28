package com.simbridge.gateway

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat
import android.util.Log
import androidx.core.app.NotificationCompat

class GatewayForegroundService : Service() {
    private var server: GatewayWebSocketServer? = null
    private var callMonitor: CallStateMonitor? = null
    private var bleProbe: ItellBleCompatibilityProbe? = null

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
                val bluetoothReady =
                    ContextCompat.checkSelfPermission(this, android.Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED &&
                    ContextCompat.checkSelfPermission(this, android.Manifest.permission.BLUETOOTH_ADVERTISE) == PackageManager.PERMISSION_GRANTED
                var foregroundTypes = ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING
                if (bluetoothReady) {
                    foregroundTypes = foregroundTypes or ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE
                }
                startForeground(NOTIFICATION_ID, notification, foregroundTypes)
            } else {
                startForeground(NOTIFICATION_ID, notification)
            }

            server = GatewayWebSocketServer(applicationContext).also { it.start() }
            callMonitor = CallStateMonitor(applicationContext).also { it.start() }
            bleProbe = ItellBleCompatibilityProbe(applicationContext).also { it.start() }
            Log.i(TAG, "SIMBridge gateway service created; WebSocket server start requested")
        } catch (error: Exception) {
            Log.e(TAG, "Unable to start SIMBridge gateway", error)
            GatewayRuntimeState.failed(error.localizedMessage ?: error.javaClass.simpleName)
            stopSelf()
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int = START_STICKY

    override fun onDestroy() {
        bleProbe?.stop()
        bleProbe = null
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
