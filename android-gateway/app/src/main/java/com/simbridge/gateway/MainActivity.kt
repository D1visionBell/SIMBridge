package com.simbridge.gateway

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat

class MainActivity : ComponentActivity() {
    private var permissionStatusState: androidx.compose.runtime.MutableState<String>? = null
    private var activeSimsState: androidx.compose.runtime.MutableState<List<ActiveSimInfo>>? = null
    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) {
        permissionStatusState?.value = permissionSummary()
        activeSimsState?.value = SimRepository(this).activeSubscriptions()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val permissionStatus = remember { mutableStateOf(permissionSummary()) }
            val activeSims = remember { mutableStateOf(SimRepository(this).activeSubscriptions()) }
            permissionStatusState = permissionStatus
            activeSimsState = activeSims
            MaterialTheme {
                GatewayHome(
                    onGrant = { requestRequiredPermissions() },
                    onStart = { startGateway() },
                    onStop = { stopService(Intent(this, GatewayForegroundService::class.java)) },
                    onRefreshSims = { activeSims.value = SimRepository(this).activeSubscriptions() },
                    activeSims = activeSims.value,
                    pairingToken = GatewayPreferences(this).getOrCreatePairingToken(),
                    permissionStatus = permissionStatus.value
                )
            }
        }
    }

    private fun requestRequiredPermissions() {
        val permissions = buildList {
            add(Manifest.permission.RECEIVE_SMS)
            add(Manifest.permission.SEND_SMS)
            add(Manifest.permission.READ_PHONE_STATE)
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }.toTypedArray()
        permissionLauncher.launch(permissions)
    }

    private fun permissionSummary(): String {
        val names = listOf(
            Manifest.permission.RECEIVE_SMS,
            Manifest.permission.SEND_SMS,
            Manifest.permission.READ_PHONE_STATE
        )
        val granted = names.count { ContextCompat.checkSelfPermission(this, it) == PackageManager.PERMISSION_GRANTED }
        return "$granted از ${names.size} مجوز اصلی اعطا شده است"
    }

    private fun startGateway() {
        val required = listOf(Manifest.permission.RECEIVE_SMS, Manifest.permission.SEND_SMS)
        if (required.any { ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED }) {
            requestRequiredPermissions()
            return
        }
        ContextCompat.startForegroundService(this, Intent(this, GatewayForegroundService::class.java))
    }
}

@Composable
private fun GatewayHome(
    onGrant: () -> Unit,
    onStart: () -> Unit,
    onStop: () -> Unit,
    onRefreshSims: () -> Unit,
    activeSims: List<ActiveSimInfo>,
    pairingToken: String,
    permissionStatus: String
) {
    var disclosed by remember { mutableStateOf(false) }
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        Text("SIMBridge Gateway", style = MaterialTheme.typography.headlineMedium)
        Text("Android 14+ • compile API 37 • target API 36 • Local Wi-Fi bridge")
        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("اطلاع‌رسانی و رضایت", style = MaterialTheme.typography.titleMedium)
                Text("برای انتقال پیامک‌های جدید، متن پیام و شماره فرستنده از این گوشی به آیفون جفت‌شده ارسال می‌شود. پیامک‌ها در دستگاه اندرویدی نیز در برنامه پیامک پیش‌فرض قابل مشاهده خواهند بود. نسخه آزمایشی ارتباط رمزنگاری‌شده production ندارد.")
                Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    Checkbox(checked = disclosed, onCheckedChange = { disclosed = it })
                    Text("متوجه شدم و با انتقال پیامک‌های جدید به دستگاه جفت‌شده موافقم")
                }
            }
        }
        Text(permissionStatus, style = MaterialTheme.typography.bodyMedium)
        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = androidx.compose.ui.Alignment.CenterVertically
                ) {
                    Text("تشخیص سیم‌کارت‌ها", style = MaterialTheme.typography.titleMedium)
                    Text("${activeSims.size} فعال", style = MaterialTheme.typography.labelLarge)
                }
                if (activeSims.isEmpty()) {
                    Text(
                        "اشتراک فعالی از طریق API اندروید دریافت نشد. مجوز READ_PHONE_STATE را اعطا و دوباره بررسی کنید.",
                        color = MaterialTheme.colorScheme.error
                    )
                } else {
                    activeSims.forEach { sim ->
                        HorizontalDivider()
                        Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                            Text("${sim.displayName} · اسلات ${sim.slotIndex + 1}", style = MaterialTheme.typography.titleSmall)
                            Text("اپراتور: ${sim.carrierName.ifBlank { "نامشخص" }}", style = MaterialTheme.typography.bodySmall)
                            Text("Subscription ID: ${sim.subscriptionId}", style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
                OutlinedButton(onClick = onRefreshSims, modifier = Modifier.fillMaxWidth()) {
                    Text("به‌روزرسانی فهرست سیم‌کارت‌ها")
                }
                Text(
                    "این صفحه شماره تلفن، ICCID یا IMEI را نمی‌خواند یا نمایش نمی‌دهد.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
        Button(onClick = onGrant, enabled = disclosed, modifier = Modifier.fillMaxWidth()) {
            Text("درخواست مجوزهای SMS و وضعیت تماس")
        }
        Button(onClick = onStart, modifier = Modifier.fillMaxWidth()) { Text("شروع Gateway") }
        OutlinedButton(onClick = onStop, modifier = Modifier.fillMaxWidth()) { Text("توقف Gateway") }
        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Pairing Token — فقط برای تست محلی", style = MaterialTheme.typography.titleMedium)
                Text(pairingToken, style = MaterialTheme.typography.bodyLarge)
                Text("پورت: 8765 • در نسخه فعلی، گوشی آیفون و اندروید باید روی یک Hotspot باشند.")
            }
        }
        Text("تماس: این نسخه فقط وضعیت تماس و اسلات را گزارش می‌کند. پاسخ/رد و صدای تماس از آیفون فعال نیست.", color = MaterialTheme.colorScheme.error)
    }
}
