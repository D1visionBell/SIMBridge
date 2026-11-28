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
    private var pendingStartAfterPermission = false

    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { result ->
        permissionStatusState?.value = permissionSummary()
        activeSimsState?.value = SimRepository(this).activeSubscriptions()

        if (pendingStartAfterPermission) {
            pendingStartAfterPermission = false
            val requiredGranted = requiredPermissions().all { permission ->
                ContextCompat.checkSelfPermission(this, permission) == PackageManager.PERMISSION_GRANTED
            }
            if (requiredGranted) {
                startGatewayService()
            } else {
                val denied = result.filter { (permission, granted) ->
                    !granted && permission in requiredPermissions()
                }.keys.joinToString()
                GatewayRuntimeState.failed("مجوزهای ضروری اعطا نشدند: ${denied.ifBlank { "SMS و وضعیت تلفن" }}")
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val permissionStatus = remember { mutableStateOf(permissionSummary()) }
            val activeSims = remember { mutableStateOf(SimRepository(this).activeSubscriptions()) }
            permissionStatusState = permissionStatus
            activeSimsState = activeSims

            // Reading these snapshot states makes the screen react to service/server callbacks.
            val gatewayStatus = GatewayRuntimeState.status
            val gatewayAddresses = GatewayRuntimeState.addresses
            val gatewayError = GatewayRuntimeState.lastError

            MaterialTheme {
                GatewayHome(
                    onGrant = { requestRequiredPermissions() },
                    onStart = { startGateway() },
                    onStop = { stopGateway() },
                    onRefreshSims = { activeSims.value = SimRepository(this).activeSubscriptions() },
                    onRefreshNetwork = { GatewayRuntimeState.refreshAddresses() },
                    activeSims = activeSims.value,
                    pairingToken = GatewayPreferences(this).getOrCreatePairingToken(),
                    pushProviderUrl = GatewayPreferences(this).getPushProviderUrl(),
                    pushApiKey = GatewayPreferences(this).getPushApiKey(),
                    onSavePushSettings = { url, key -> GatewayPreferences(this).savePushSettings(url, key) },
                    permissionStatus = permissionStatus.value,
                    gatewayStatus = gatewayStatus,
                    gatewayAddresses = gatewayAddresses,
                    gatewayError = gatewayError,
                    bleStatus = GatewayRuntimeState.bleStatus
                )
            }
        }
    }

    private fun requiredPermissions(): List<String> = listOf(
        Manifest.permission.RECEIVE_SMS,
        Manifest.permission.SEND_SMS,
        Manifest.permission.READ_PHONE_STATE
    )

    private fun bluetoothRuntimePermissions(): List<String> = if (Build.VERSION.SDK_INT >= 31) {
        listOf(Manifest.permission.BLUETOOTH_CONNECT, Manifest.permission.BLUETOOTH_ADVERTISE)
    } else {
        emptyList()
    }

    private fun requestRequiredPermissions() {
        val permissions = buildList {
            addAll(requiredPermissions())
            addAll(bluetoothRuntimePermissions())
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }.distinct().toTypedArray()
        permissionLauncher.launch(permissions)
    }

    private fun permissionSummary(): String {
        val names = requiredPermissions()
        val granted = names.count {
            ContextCompat.checkSelfPermission(this, it) == PackageManager.PERMISSION_GRANTED
        }
        val bluetoothGranted = bluetoothRuntimePermissions().all {
            ContextCompat.checkSelfPermission(this, it) == PackageManager.PERMISSION_GRANTED
        }
        return "$granted از ${names.size} مجوز اصلی اعطا شده است · Bluetooth: ${if (bluetoothGranted) "مجاز" else "نیازمند مجوز"}"
    }

    private fun startGateway() {
        val requiredMissing = requiredPermissions().filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }
        val bluetoothMissing = bluetoothRuntimePermissions().filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }
        if (requiredMissing.isNotEmpty() || bluetoothMissing.isNotEmpty()) {
            pendingStartAfterPermission = true
            requestRequiredPermissions()
            return
        }
        startGatewayService()
    }

    private fun startGatewayService() {
        GatewayRuntimeState.starting()
        try {
            ContextCompat.startForegroundService(
                this,
                Intent(this, GatewayForegroundService::class.java)
            )
        } catch (error: Exception) {
            GatewayRuntimeState.failed(error.localizedMessage ?: error.javaClass.simpleName)
        }
    }

    private fun stopGateway() {
        stopService(Intent(this, GatewayForegroundService::class.java))
    }
}

@Composable
private fun GatewayHome(
    onGrant: () -> Unit,
    onStart: () -> Unit,
    onStop: () -> Unit,
    onRefreshSims: () -> Unit,
    onRefreshNetwork: () -> Unit,
    activeSims: List<ActiveSimInfo>,
    pairingToken: String,
    pushProviderUrl: String,
    pushApiKey: String,
    onSavePushSettings: (String, String) -> Unit,
    permissionStatus: String,
    gatewayStatus: String,
    gatewayAddresses: List<String>,
    gatewayError: String,
    bleStatus: String
) {
    var disclosed by remember { mutableStateOf(false) }
    var providerUrl by remember { mutableStateOf(pushProviderUrl) }
    var providerKey by remember { mutableStateOf(pushApiKey) }
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        Text("SIMBridge Gateway", style = MaterialTheme.typography.headlineMedium)
        Text("Android 14+ • SMS: WebSocket/Wi-Fi • BLE: iTell compatibility probe")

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
            Text("درخواست مجوزهای SMS، تماس و Bluetooth")
        }
        Button(onClick = onStart, modifier = Modifier.fillMaxWidth()) { Text("شروع Gateway") }
        OutlinedButton(onClick = onStop, modifier = Modifier.fillMaxWidth()) { Text("توقف Gateway") }

        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("وضعیت Gateway", style = MaterialTheme.typography.titleMedium)
                Text(gatewayStatus, style = MaterialTheme.typography.titleSmall)
                if (gatewayError.isNotBlank()) {
                    Text("جزئیات خطا: $gatewayError", color = MaterialTheme.colorScheme.error)
                }
                Text("آدرس‌های شبکه این گوشی:", style = MaterialTheme.typography.bodyMedium)
                if (gatewayAddresses.isEmpty()) {
                    Text(
                        "هنوز آدرس IPv4 پیدا نشده است. ابتدا Hotspot را روشن کنید، سپس Gateway را شروع یا آدرس شبکه را تازه‌سازی کنید.",
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodySmall
                    )
                } else {
                    gatewayAddresses.forEach { address ->
                        Text(address, style = MaterialTheme.typography.bodySmall)
                    }
                }
                OutlinedButton(onClick = onRefreshNetwork, modifier = Modifier.fillMaxWidth()) {
                    Text("تازه‌سازی آدرس‌های شبکه")
                }
                Text("پورت WebSocket پیامک: 8765", style = MaterialTheme.typography.bodySmall)
                HorizontalDivider()
                Text("Bluetooth / iTell compatibility probe", style = MaterialTheme.typography.titleSmall)
                Text(bleStatus, style = MaterialTheme.typography.bodyMedium)
                Text("این تست فقط کشف سرویس، اتصال GATT و اندازه پیام‌های اولیه را ثبت می‌کند؛ احراز هویت اختصاصی iTell یا انتقال صدا را انجام نمی‌دهد.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }


        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("اعلان پیامک در پس‌زمینه (APNs)", style = MaterialTheme.typography.titleMedium)
                Text("پس از فعال‌سازی Push در حساب Apple، آدرس سرور APNs و کلید مشترک سرویس را اینجا وارد کنید. کلید خصوصی .p8 اپل نباید در این گوشی ذخیره شود؛ فقط روی سرور امن Push Provider قرار می‌گیرد.", style = MaterialTheme.typography.bodySmall)
                OutlinedTextField(value = providerUrl, onValueChange = { providerUrl = it }, label = { Text("Push Provider URL (HTTPS)") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                OutlinedTextField(value = providerKey, onValueChange = { providerKey = it }, label = { Text("Shared API key") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                Button(onClick = { onSavePushSettings(providerUrl, providerKey) }, modifier = Modifier.fillMaxWidth()) { Text("ذخیره تنظیمات APNs") }
                Text("اعلان‌ها فقط برای SMS ورودی ارسال می‌شوند و متن پیامک در اعلان قرار نمی‌گیرد.", style = MaterialTheme.typography.bodySmall)
            }
        }

        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("اتصال آیفون", style = MaterialTheme.typography.titleMedium)
                Text("اتصال Wi-Fi به‌تنهایی کافی نیست. برنامه SIMBridge آیفون را جداگانه نصب و باز کنید؛ یکی از IPهای محلی Wi-Fi/Hotspot بالا را همراه پورت 8765 و Pairing Token وارد کنید و در آیفون روی Connect بزنید.")
                Text("Pairing Token — فقط برای تست محلی", style = MaterialTheme.typography.titleSmall)
                Text(pairingToken, style = MaterialTheme.typography.bodyLarge)
                Text("تا وقتی کلاینت آیفون متصل نشده باشد، رویداد تماس یا پیام به آیفون نمی‌رسد.", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
        }
        Text(
            "تماس: این نسخه فقط وضعیت تماس و اسلات را به کلاینت متصل گزارش می‌کند. رابط تماس بومی آیفون، پاسخ/رد تماس و انتقال صدای مکالمه هنوز پیاده‌سازی نشده است.",
            color = MaterialTheme.colorScheme.error
        )
    }
}
