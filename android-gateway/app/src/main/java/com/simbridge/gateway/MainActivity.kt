package com.simbridge.gateway

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.app.role.RoleManager
import android.provider.Settings
import android.graphics.Bitmap
import com.google.zxing.BarcodeFormat
import com.google.zxing.qrcode.QRCodeWriter
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.Image
import androidx.compose.ui.graphics.asImageBitmap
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
    private var pendingBleStart = false
    private var callLogPermissionStatusState: androidx.compose.runtime.MutableState<String>? = null
    private var bleManager: SimBridgeBlePairing? = null
    private var bleStatusState: androidx.compose.runtime.MutableState<String>? = null
    private var qrPayloadState: androidx.compose.runtime.MutableState<String?>? = null
    private var dialerRoleState: androidx.compose.runtime.MutableState<Boolean>? = null

    private val dialerRoleLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) {
        dialerRoleState?.value = isDefaultDialer()
    }

    private val blePermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { result ->
        val granted = result.values.all { it }
        if (pendingBleStart) {
            pendingBleStart = false
            if (granted) startBlePairingNow() else bleStatusState?.value = "مجوزهای Bluetooth اعطا نشدند"
        }
    }

    private val contactsPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) bleManager?.sendContacts()
        else bleStatusState?.value = "مجوز مخاطبین صادر نشد؛ انتقال مخاطبین انجام نشد"
    }

    private val callLogPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        callLogPermissionStatusState?.value = if (granted) "مجوز نمایش شماره تماس‌گیرنده فعال شد؛ Gateway را یک‌بار متوقف و دوباره شروع کنید" else "مجوز اختیاری نمایش شماره داده نشد؛ وضعیت تماس همچنان قابل تشخیص است"
    }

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
            val bleStatus = remember { mutableStateOf("Pairing هنوز شروع نشده است") }
            val callLogStatus = remember { mutableStateOf(callLogPermissionSummary()) }
            callLogPermissionStatusState = callLogStatus
            val qrPayload = remember { mutableStateOf<String?>(null) }
            val dialerRoleSnapshot = remember { mutableStateOf(isDefaultDialer()) }
            dialerRoleState = dialerRoleSnapshot
            bleStatusState = bleStatus
            qrPayloadState = qrPayload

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
                    bleStatus = bleStatus.value,
                    qrPayload = qrPayload.value,
                    onStartPairing = { startBlePairing() },
                    onStopPairing = { bleManager?.stop(); qrPayload.value = null; bleStatus.value = "Pairing متوقف شد" },
                    onSyncContacts = { requestContactsAccess() },
                    callLogPermissionStatus = callLogStatus.value,
                    onEnableCallerId = { requestCallLogAccess() },
                    isDefaultDialer = dialerRoleSnapshot.value,
                    onRequestDefaultDialer = { requestDefaultDialerRole() },
                    onRestorePhoneApp = { openDefaultAppsSettings() }
                )
            }
        }
    }

    override fun onResume() {
        super.onResume()
        dialerRoleState?.value = isDefaultDialer()
    }

    private fun isDefaultDialer(): Boolean = runCatching {
        getSystemService(RoleManager::class.java).isRoleHeld(RoleManager.ROLE_DIALER)
    }.getOrDefault(false)

    private fun requestDefaultDialerRole() {
        val manager = getSystemService(RoleManager::class.java)
        if (!manager.isRoleAvailable(RoleManager.ROLE_DIALER)) {
            bleStatusState?.value = "نقش برنامه پیش‌فرض تماس در این نسخه اندروید در دسترس نیست"
            return
        }
        if (manager.isRoleHeld(RoleManager.ROLE_DIALER)) {
            dialerRoleState?.value = true
            return
        }
        dialerRoleLauncher.launch(manager.createRequestRoleIntent(RoleManager.ROLE_DIALER))
    }

    private fun openDefaultAppsSettings() {
        runCatching { startActivity(Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS)) }
            .onFailure { bleStatusState?.value = "بازکردن تنظیمات برنامه‌های پیش‌فرض ناموفق بود: ${it.localizedMessage}" }
    }

    override fun onDestroy() {
        bleManager?.stop()
        bleManager = null
        super.onDestroy()
    }

    private fun requestCallLogAccess() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.READ_CALL_LOG) == PackageManager.PERMISSION_GRANTED) {
            callLogPermissionStatusState?.value = "مجوز نمایش شماره تماس‌گیرنده فعال است"
        } else {
            callLogPermissionLauncher.launch(Manifest.permission.READ_CALL_LOG)
        }
    }

    private fun callLogPermissionSummary(): String = if (
        ContextCompat.checkSelfPermission(this, Manifest.permission.READ_CALL_LOG) == PackageManager.PERMISSION_GRANTED
    ) "مجوز نمایش شماره تماس‌گیرنده فعال است" else "مجوز اختیاری نمایش شماره تماس‌گیرنده فعال نیست"

    private fun requestContactsAccess() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.READ_CONTACTS) == PackageManager.PERMISSION_GRANTED) {
            bleManager?.sendContacts()
        } else {
            contactsPermissionLauncher.launch(Manifest.permission.READ_CONTACTS)
        }
    }

    private fun startBlePairing() {
        val required = if (Build.VERSION.SDK_INT >= 31) listOf(
            Manifest.permission.BLUETOOTH_ADVERTISE,
            Manifest.permission.BLUETOOTH_CONNECT
        ) else emptyList()
        val missing = required.filter { ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isNotEmpty()) {
            pendingBleStart = true
            blePermissionLauncher.launch(missing.toTypedArray())
        } else startBlePairingNow()
    }

    private fun startBlePairingNow() {
        val manager = SimBridgeBlePairing(this) { status -> runOnUiThread { bleStatusState?.value = status } }
        bleManager?.stop()
        bleManager = manager
        if (manager.start()) qrPayloadState?.value = manager.qrPayload
    }

    private fun requiredPermissions(): List<String> = listOf(
        Manifest.permission.RECEIVE_SMS,
        Manifest.permission.SEND_SMS,
        Manifest.permission.READ_PHONE_STATE
    )

    private fun requestRequiredPermissions() {
        val permissions = buildList {
            addAll(requiredPermissions())
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }.distinct().toTypedArray()
        permissionLauncher.launch(permissions)
    }

    private fun permissionSummary(): String {
        val names = requiredPermissions()
        val granted = names.count {
            ContextCompat.checkSelfPermission(this, it) == PackageManager.PERMISSION_GRANTED
        }
        return "$granted از ${names.size} مجوز اصلی اعطا شده است"
    }

    private fun startGateway() {
        val requiredMissing = requiredPermissions().filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }
        if (requiredMissing.isNotEmpty()) {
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
    bleStatus: String,
    qrPayload: String?,
    onStartPairing: () -> Unit,
    onStopPairing: () -> Unit,
    onSyncContacts: () -> Unit,
    callLogPermissionStatus: String,
    onEnableCallerId: () -> Unit,
    isDefaultDialer: Boolean,
    onRequestDefaultDialer: () -> Unit,
    onRestorePhoneApp: () -> Unit,
) {
    var disclosed by remember { mutableStateOf(false) }
    var providerUrl by remember { mutableStateOf(pushProviderUrl) }
    var providerKey by remember { mutableStateOf(pushApiKey) }
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        Text("SIMBridge Gateway", style = MaterialTheme.typography.headlineMedium)
        Text("Android 14+ • SMS و مخاطبین: BLE رمزنگاری‌شده • Wi-Fi اختیاری")

        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("اطلاع‌رسانی و رضایت", style = MaterialTheme.typography.titleMedium)
                Text("برای انتقال پیامک‌ها و مخاطبین، اطلاعات انتخاب‌شده از این گوشی به آیفون جفت‌شده ارسال می‌شود. پیامک‌ها از مسیر BLE رمزنگاری‌شده منتقل می‌شوند. مخاطبین فقط پس از اعطای مجوز جداگانه READ_CONTACTS و اقدام صریح کاربر منتقل خواهند شد.")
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
            Text("درخواست مجوزهای SMS و وضعیت تلفن")
        }
        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("نمایش شماره تماس‌گیرنده (اختیاری)", style = MaterialTheme.typography.titleMedium)
                Text("برای دریافت شماره تماس ورودی، اندروید ممکن است مجوز حساس READ_CALL_LOG را لازم بداند. بدون این مجوز، وضعیت زنگ‌خوردن و سیم‌کارت همچنان گزارش می‌شود؛ شماره فقط در صورت ارائه توسط سیستم ارسال خواهد شد.", style = MaterialTheme.typography.bodySmall)
                Text(callLogPermissionStatus, style = MaterialTheme.typography.bodySmall)
                OutlinedButton(onClick = onEnableCallerId, modifier = Modifier.fillMaxWidth()) { Text("فعال‌سازی اختیاری نمایش شماره") }
            }
        }
        ElevatedCard {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("کنترل تماس از آیفون", style = MaterialTheme.typography.titleMedium)
                Text(
                    if (isDefaultDialer) "SIMBridge برنامه پیش‌فرض تماس است؛ سرویس Telecom برای پاسخ و رد تماس فعال می‌شود."
                    else "برای پاسخ و رد واقعی تماس از آیفون، Android باید SIMBridge را به‌عنوان برنامه پیش‌فرض تماس بشناسد. این تغییر فقط با تأیید شما انجام می‌شود.",
                    style = MaterialTheme.typography.bodySmall
                )
                if (isDefaultDialer) {
                    Text("وضعیت: برنامه پیش‌فرض تماس فعال است", color = MaterialTheme.colorScheme.primary)
                    OutlinedButton(onClick = onRestorePhoneApp, modifier = Modifier.fillMaxWidth()) {
                        Text("بازگرداندن Phone سامسونگ به‌عنوان پیش‌فرض")
                    }
                    Text("در صفحه تنظیمات، Default apps سپس Phone app و برنامه Phone سامسونگ را انتخاب کنید.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else {
                    Button(onClick = onRequestDefaultDialer, modifier = Modifier.fillMaxWidth()) {
                        Text("فعال‌سازی SIMBridge به‌عنوان برنامه پیش‌فرض تماس")
                    }
                }
                Text("تغییر برنامه پیش‌فرض، تماس‌های عادی گوشی را تحت تأثیر قرار می‌دهد. هر زمان بخواهید می‌توانید Phone سامسونگ را از تنظیمات دوباره انتخاب کنید.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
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
                Text("Pairing مستقل SIMBridge", style = MaterialTheme.typography.titleSmall)
                Text("این بخش فقط هنگام درخواست کاربر BLE را فعال می‌کند و از UUIDهای اختصاصی SIMBridge استفاده می‌کند. برای جفت‌سازی، این QR را با کلاینت SIMBridge آیفون اسکن کنید؛ iTell قادر به استفاده از این QR اختصاصی نیست.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text("همگام‌سازی مخاطبین فقط پس از تأیید مجوز READ_CONTACTS انجام می‌شود. نام و شماره تلفن مخاطبین از طریق کانال رمزنگاری‌شده BLE به آیفون جفت‌شده منتقل خواهد شد.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                OutlinedButton(onClick = onSyncContacts, modifier = Modifier.fillMaxWidth()) { Text("اجازه دسترسی و همگام‌سازی مخاطبین") }
                Text(bleStatus, style = MaterialTheme.typography.bodySmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = onStartPairing) { Text("شروع Pairing و نمایش QR") }
                    OutlinedButton(onClick = onStopPairing) { Text("توقف") }
                }
                if (qrPayload != null) {
                    val qrBitmap = remember(qrPayload) { createQrBitmap(qrPayload, 720) }
                    qrBitmap?.let { bitmap ->
                        Image(bitmap = bitmap.asImageBitmap(), contentDescription = "SIMBridge Pairing QR", modifier = Modifier.fillMaxWidth().aspectRatio(1f).padding(12.dp))
                    }
                    Text("QR موقت است و با توقف Pairing یا بسته‌شدن صفحه معتبر نخواهد بود.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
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
                Text("برای انتقال پیامک و مخاطبین از BLE، نیازی به IP، Hotspot یا WebSocket نیست. اتصال Wi-Fi و پورت 8765 فقط برای مسیر جایگزین/تشخیصی نسخه توسعه باقی مانده است.")
                Text("Pairing Token — فقط برای تست محلی", style = MaterialTheme.typography.titleSmall)
                Text(pairingToken, style = MaterialTheme.typography.bodyLarge)
                Text("برای SMS و مخاطبین، اتصال امن BLE کافی است؛ قابلیت‌های تماس در مراحل بعدی توسعه داده می‌شوند.", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
        }
        Text(
            "کنترل پاسخ/رد/قطع تماس از طریق InCallService و کانال رمزنگاری‌شده BLE انجام می‌شود. انتقال صدای مکالمه به آیفون هنوز مرحله جداگانه‌ای است.",
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            style = MaterialTheme.typography.bodySmall
        )
    }
}


private fun createQrBitmap(content: String, size: Int): Bitmap? = try {
    val matrix = QRCodeWriter().encode(content, BarcodeFormat.QR_CODE, size, size)
    val bitmap = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
    for (x in 0 until size) for (y in 0 until size) {
        bitmap.setPixel(x, y, if (matrix[x, y]) android.graphics.Color.BLACK else android.graphics.Color.WHITE)
    }
    bitmap
} catch (_: Exception) { null }
