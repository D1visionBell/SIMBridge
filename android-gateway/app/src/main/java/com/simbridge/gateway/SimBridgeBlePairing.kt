package com.simbridge.gateway

import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattServer
import android.bluetooth.BluetoothGattServerCallback
import android.bluetooth.BluetoothGattService
import android.bluetooth.BluetoothManager
import android.bluetooth.le.AdvertiseCallback
import android.bluetooth.le.AdvertiseData
import android.bluetooth.le.AdvertiseSettings
import android.content.Context
import android.Manifest
import android.content.pm.PackageManager
import android.provider.ContactsContract
import androidx.core.content.ContextCompat
import android.os.ParcelUuid
import android.os.Handler
import android.os.Looper
import android.util.Base64
import android.util.Log
import java.nio.charset.StandardCharsets
import java.security.KeyFactory
import java.security.KeyPair
import java.security.KeyPairGenerator
import java.security.SecureRandom
import java.security.MessageDigest
import java.security.spec.X509EncodedKeySpec
import javax.crypto.KeyAgreement
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import java.nio.ByteBuffer
import java.util.UUID
import java.util.ArrayDeque
import org.json.JSONObject

/** Foreground-only SIMBridge peripheral pairing bootstrap. It deliberately uses SIMBridge UUIDs. */
class SimBridgeBlePairing(
    private val context: Context,
    private val onStatus: (String) -> Unit
) {
    private val adapter: BluetoothAdapter? =
        (context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
    private var gattServer: BluetoothGattServer? = null
    private var advertising = false
    private var keyPair: KeyPair? = null
    private var nonce: ByteArray? = null
    private var sessionKey: ByteArray? = null
    private var dataCharacteristic: BluetoothGattCharacteristic? = null
    private val lastClientSequence = java.util.concurrent.atomic.AtomicLong(0)
    private val serverSequence = java.util.concurrent.atomic.AtomicLong(0)
    private var connectedDevice: android.bluetooth.BluetoothDevice? = null
    private var negotiatedMtu = 23
    private var notificationsEnabled = false
    private val notifyQueue = ArrayDeque<ByteArray>()
    private var notificationInFlight = false
    private var rxMessageId = -1
    private var rxFragmentCount = 0
    private var rxTotalLength = 0
    private val rxFragments = ArrayList<ByteArray>()
    private val eventListener: (JSONObject) -> Unit = { event -> sendSecureJson(event) }
    private val expiryHandler = Handler(Looper.getMainLooper())
    private val expiryRunnable = Runnable {
        onStatus("مهلت Pairing تمام شد؛ برای امنیت، QR جدید بسازید")
        stop()
    }
    private val advertiseCallback = object : AdvertiseCallback() {
        override fun onStartSuccess(settingsInEffect: AdvertiseSettings) { advertising = true; onStatus("Pairing فعال است؛ منتظر اتصال آیفون") }
        override fun onStartFailure(errorCode: Int) { advertising = false; onStatus("شروع BLE Advertising ناموفق: $errorCode") }
    }

    val qrPayload: String
        get() {
            val pair = keyPair ?: throw IllegalStateException("ابتدا Pairing را شروع کنید")
            val n = nonce ?: throw IllegalStateException("Nonce موجود نیست")
            return "simbridgepair:v1:${b64(pair.public.encoded)}:${b64(n)}"
        }

    fun start(): Boolean {
        return try {
            val bluetooth = adapter ?: run { onStatus("Bluetooth در این دستگاه موجود نیست"); return false }
            if (!bluetooth.isEnabled) { onStatus("ابتدا Bluetooth را روشن کنید"); return false }
            if (!bluetooth.isMultipleAdvertisementSupported) { onStatus("BLE Advertising توسط این دستگاه پشتیبانی نمی‌شود"); return false }
            stop()
            val generator = KeyPairGenerator.getInstance("EC")
            generator.initialize(java.security.spec.ECGenParameterSpec("secp256r1"))
            keyPair = generator.generateKeyPair()
            nonce = ByteArray(16).also { SecureRandom().nextBytes(it) }
            sessionKey = null
            expiryHandler.removeCallbacks(expiryRunnable)
            expiryHandler.postDelayed(expiryRunnable, 5 * 60 * 1000L)
            val offer = qrPayload.toByteArray(StandardCharsets.UTF_8)

            val service = BluetoothGattService(SERVICE_UUID, BluetoothGattService.SERVICE_TYPE_PRIMARY)
            val offerCharacteristic = BluetoothGattCharacteristic(
                OFFER_UUID,
                BluetoothGattCharacteristic.PROPERTY_READ,
                BluetoothGattCharacteristic.PERMISSION_READ
            ).apply { value = offer }
            val peerKeyCharacteristic = BluetoothGattCharacteristic(
                PEER_KEY_UUID,
                BluetoothGattCharacteristic.PROPERTY_WRITE,
                BluetoothGattCharacteristic.PERMISSION_WRITE
            )
            val statusCharacteristic = BluetoothGattCharacteristic(
                STATUS_UUID,
                BluetoothGattCharacteristic.PROPERTY_READ,
                BluetoothGattCharacteristic.PERMISSION_READ
            ).apply { value = "WAITING_FOR_PEER".toByteArray(StandardCharsets.UTF_8) }
            val authCharacteristic = BluetoothGattCharacteristic(
                AUTH_UUID,
                BluetoothGattCharacteristic.PROPERTY_WRITE,
                BluetoothGattCharacteristic.PERMISSION_WRITE
            )
            val serverProofCharacteristic = BluetoothGattCharacteristic(
                SERVER_PROOF_UUID,
                BluetoothGattCharacteristic.PROPERTY_READ,
                BluetoothGattCharacteristic.PERMISSION_READ
            ).apply { value = byteArrayOf() }
            service.addCharacteristic(offerCharacteristic)
            service.addCharacteristic(peerKeyCharacteristic)
            service.addCharacteristic(authCharacteristic)
            service.addCharacteristic(serverProofCharacteristic)
            val data = BluetoothGattCharacteristic(
                DATA_UUID,
                BluetoothGattCharacteristic.PROPERTY_WRITE or BluetoothGattCharacteristic.PROPERTY_NOTIFY,
                BluetoothGattCharacteristic.PERMISSION_WRITE
            )
            data.addDescriptor(android.bluetooth.BluetoothGattDescriptor(
                CCCD_UUID,
                android.bluetooth.BluetoothGattDescriptor.PERMISSION_READ or android.bluetooth.BluetoothGattDescriptor.PERMISSION_WRITE
            ))
            dataCharacteristic = data
            service.addCharacteristic(statusCharacteristic)
            service.addCharacteristic(data)

            val advertiser = bluetooth.bluetoothLeAdvertiser ?: run { onStatus("BLE Advertiser در دسترس نیست"); return false }
            gattServer = (context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager)
                .openGattServer(context, object : BluetoothGattServerCallback() {
                    override fun onServiceAdded(status: Int, service: BluetoothGattService) {
                        if (status != BluetoothGatt.GATT_SUCCESS) {
                            onStatus("ثبت سرویس BLE ناموفق بود: $status")
                            return
                        }
                        val settings = AdvertiseSettings.Builder()
                            .setAdvertiseMode(AdvertiseSettings.ADVERTISE_MODE_LOW_LATENCY)
                            .setTxPowerLevel(AdvertiseSettings.ADVERTISE_TX_POWER_MEDIUM)
                            .setConnectable(true)
                            .setTimeout(0)
                            .build()
                        val data = AdvertiseData.Builder().addServiceUuid(ParcelUuid(SERVICE_UUID)).setIncludeDeviceName(false).build()
                        advertiser.startAdvertising(settings, data, advertiseCallback)
                    }

                    override fun onConnectionStateChange(device: android.bluetooth.BluetoothDevice, status: Int, newState: Int) {
                        if (newState == BluetoothGatt.STATE_CONNECTED) {
                            connectedDevice = device
                            lastClientSequence.set(0); serverSequence.set(0); negotiatedMtu = 23
                            notificationsEnabled = false; notifyQueue.clear(); notificationInFlight = false
                            resetRxFragments()
                            onStatus("آیفون به BLE متصل شد")
                        } else {
                            connectedDevice = null
                            notificationsEnabled = false; notifyQueue.clear(); notificationInFlight = false
                            GatewayEventBus.unsubscribe(eventListener)
                            lastClientSequence.set(0); serverSequence.set(0); resetRxFragments()
                            onStatus("اتصال BLE قطع شد")
                        }
                    }

                    override fun onMtuChanged(device: android.bluetooth.BluetoothDevice, mtu: Int) {
                        // ATT MTU can be 517, but a GATT attribute value is capped at 512 bytes.
                        // Keep the negotiated value bounded and build notifications against both limits.
                        if (connectedDevice?.address == device.address) {
                            negotiatedMtu = mtu.coerceIn(MIN_ATT_MTU, MAX_ATT_MTU)
                            onStatus("BLE MTU مذاکره شد: $negotiatedMtu")
                        }
                    }

                    override fun onNotificationSent(device: android.bluetooth.BluetoothDevice, status: Int) {
                        expiryHandler.post {
                            notificationInFlight = false
                            if (status != BluetoothGatt.GATT_SUCCESS) {
                                onStatus("ارسال قطعه پیام از BLE ناموفق بود: $status")
                                notifyQueue.clear()
                                return@post
                            }
                            notifyNext()
                        }
                    }

                    override fun onDescriptorWriteRequest(
                        device: android.bluetooth.BluetoothDevice, requestId: Int,
                        descriptor: android.bluetooth.BluetoothGattDescriptor,
                        preparedWrite: Boolean, responseNeeded: Boolean, offset: Int, value: ByteArray
                    ) {
                        val ok = descriptor.uuid == CCCD_UUID && value.contentEquals(
                            android.bluetooth.BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
                        )
                        if (descriptor.uuid == CCCD_UUID && value.contentEquals(
                            android.bluetooth.BluetoothGattDescriptor.DISABLE_NOTIFICATION_VALUE
                        )) {
                            notificationsEnabled = false
                            GatewayEventBus.unsubscribe(eventListener)
                            notifyQueue.clear()
                        }
                        if (ok) {
                            descriptor.value = value
                            GatewayEventBus.unsubscribe(eventListener)
                            notificationsEnabled = true
                            onStatus("کانال امن BLE فعال شد؛ همگام‌سازی پیامک‌ها…")
                            GatewayEventBus.subscribe(eventListener)
                            sendSecureJson(JSONObject().put("type", "SIM_LIST").put("sims", SimRepository(context).listAsJson()))
                            val history = org.json.JSONArray()
                            MessageStore(context).recent(15).forEach { item ->
                                history.put(JSONObject().apply {
                                    put("id", item.id); put("direction", item.direction); put("address", item.address)
                                    put("body", item.body); put("subscriptionId", item.subscriptionId)
                                    put("timestamp", item.timestamp); put("status", item.status)
                                })
                            }
                            sendSecureJson(JSONObject().put("type", "SYNC_MESSAGES").put("messages", history))
                        }
                        if (responseNeeded) gattServer?.sendResponse(device, requestId,
                            if (ok) BluetoothGatt.GATT_SUCCESS else BluetoothGatt.GATT_FAILURE, 0, null)
                    }

                    override fun onCharacteristicReadRequest(device: android.bluetooth.BluetoothDevice, requestId: Int, offset: Int, characteristic: BluetoothGattCharacteristic) {
                        val data = when (characteristic.uuid) {
                            OFFER_UUID -> offer
                            STATUS_UUID -> statusCharacteristic.value ?: byteArrayOf()
                            SERVER_PROOF_UUID -> serverProofCharacteristic.value ?: byteArrayOf()
                            else -> byteArrayOf()
                        }
                        if (offset > data.size) {
                            gattServer?.sendResponse(device, requestId, BluetoothGatt.GATT_INVALID_OFFSET, offset, null)
                        } else {
                            gattServer?.sendResponse(device, requestId, BluetoothGatt.GATT_SUCCESS, offset, data.copyOfRange(offset, data.size))
                        }
                    }

                    override fun onCharacteristicWriteRequest(
                        device: android.bluetooth.BluetoothDevice,
                        requestId: Int,
                        characteristic: BluetoothGattCharacteristic,
                        preparedWrite: Boolean,
                        responseNeeded: Boolean,
                        offset: Int,
                        value: ByteArray
                    ) {
                        var result = BluetoothGatt.GATT_FAILURE
                        if (!preparedWrite && offset == 0 && characteristic.uuid == PEER_KEY_UUID) {
                            try {
                                val peerPublic = KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(value))
                                val agreement = KeyAgreement.getInstance("ECDH")
                                agreement.init(keyPair!!.private)
                                agreement.doPhase(peerPublic, true)
                                val shared = agreement.generateSecret()
                                sessionKey?.fill(0)
                                sessionKey = hkdfSha256(shared, nonce!!, "SIMBridge BLE Pairing v1".toByteArray(StandardCharsets.UTF_8), 32)
                                peerKeyCharacteristic.value = value
                                statusCharacteristic.value = "KEY_EXCHANGED_PENDING_CONFIRMATION".toByteArray(StandardCharsets.UTF_8)
                                shared.fill(0)
                                onStatus("کلید مشترک محاسبه شد؛ منتظر اثبات مالکیت کلید آیفون")
                                result = BluetoothGatt.GATT_SUCCESS
                            } catch (e: Exception) {
                                Log.w(TAG, "Peer key rejected", e)
                                statusCharacteristic.value = "INVALID_PEER_KEY".toByteArray(StandardCharsets.UTF_8)
                            }
                        } else if (!preparedWrite && offset == 0 && characteristic.uuid == AUTH_UUID) {
                            val key = sessionKey
                            val peer = peerKeyCharacteristic.value
                            val expected = if (key != null && peer != null) {
                                hmacSha256(key, "SIMBridge client proof v1".toByteArray(StandardCharsets.UTF_8) + nonce!! + peer)
                            } else byteArrayOf()
                            if (expected.isNotEmpty() && MessageDigest.isEqual(expected, value)) {
                                val serverProofInput = "SIMBridge server proof v1".toByteArray(StandardCharsets.UTF_8) + nonce!! + peer!!
                                serverProofCharacteristic.value = hmacSha256(key!!, serverProofInput)
                                val stored = runCatching { PairingSecretStore.save(context, key!!) }.isSuccess
                                if (stored) {
                                    expiryHandler.removeCallbacks(expiryRunnable)
                                    statusCharacteristic.value = "PAIRED".toByteArray(StandardCharsets.UTF_8)
                                    onStatus("Pairing مستقل موفق شد؛ کلید امن برای اتصال خودکار ذخیره شد")
                                    result = BluetoothGatt.GATT_SUCCESS
                                } else {
                                    statusCharacteristic.value = "PAIRING_STORAGE_FAILED".toByteArray(StandardCharsets.UTF_8)
                                    onStatus("Pairing تأیید شد اما ذخیره امن کلید ناموفق بود")
                                }
                            } else {
                                statusCharacteristic.value = "AUTH_FAILED".toByteArray(StandardCharsets.UTF_8)
                                sessionKey?.fill(0)
                                sessionKey = null
                                onStatus("تأیید هویت آیفون ناموفق بود")
                            }
                            expected.fill(0)
                        }
                        if (characteristic.uuid == DATA_UUID && !preparedWrite && offset == 0) {
                            result = acceptDataFragment(device, value)
                        }
                        if (responseNeeded) gattServer?.sendResponse(device, requestId, result, 0, null)
                    }
                })
            if (gattServer == null) { onStatus("بازکردن GATT Server ناموفق بود"); return false }
            if (!gattServer!!.addService(service)) { onStatus("ثبت سرویس BLE ناموفق بود"); stop(); return false }
            onStatus("در حال آماده‌سازی سرویس BLE")
            true
        } catch (e: SecurityException) {
            onStatus("مجوز Bluetooth اعطا نشده است")
            false
        } catch (e: Exception) {
            Log.e(TAG, "Unable to start BLE pairing", e)
            onStatus("خطای Pairing: ${e.localizedMessage ?: e.javaClass.simpleName}")
            false
        }
    }


    private fun acceptDataFragment(device: android.bluetooth.BluetoothDevice, fragment: ByteArray): Int {
        if (fragment.size < 9) return BluetoothGatt.GATT_INVALID_ATTRIBUTE_LENGTH
        return try {
            val buffer = ByteBuffer.wrap(fragment)
            val messageId = buffer.short.toInt() and 0xffff
            val index = buffer.short.toInt() and 0xffff
            val count = buffer.short.toInt() and 0xffff
            val total = buffer.short.toInt() and 0xffff
            if (count == 0 || index >= count || total == 0 || total > 60000) return BluetoothGatt.GATT_INVALID_ATTRIBUTE_LENGTH
            val chunk = ByteArray(buffer.remaining()).also { buffer.get(it) }
            if (index == 0) {
                rxMessageId = messageId; rxFragmentCount = count; rxTotalLength = total
                rxFragments.clear()
            }
            if (messageId != rxMessageId || count != rxFragmentCount || total != rxTotalLength || index != rxFragments.size) {
                resetRxFragments()
                return BluetoothGatt.GATT_FAILURE
            }
            rxFragments.add(chunk)
            if (rxFragments.size == rxFragmentCount) {
                val frame = rxFragments.fold(ByteArray(0)) { acc, part -> acc + part }
                resetRxFragments()
                if (frame.size != total) return BluetoothGatt.GATT_INVALID_ATTRIBUTE_LENGTH
                handleSecureData(device, frame)
            } else BluetoothGatt.GATT_SUCCESS
        } catch (e: Exception) {
            Log.w(TAG, "BLE fragment rejected", e)
            resetRxFragments()
            BluetoothGatt.GATT_FAILURE
        }
    }

    private fun resetRxFragments() {
        rxMessageId = -1; rxFragmentCount = 0; rxTotalLength = 0; rxFragments.clear()
    }

    private fun handleSecureData(device: android.bluetooth.BluetoothDevice, frame: ByteArray): Int {
        val key = sessionKey ?: PairingSecretStore.load(context) ?: return BluetoothGatt.GATT_FAILURE
        var requestId = ""
        var requestType = ""
        var requestAction = ""
        return try {
            if (frame.size < 8 + 12 + 16) return BluetoothGatt.GATT_INVALID_ATTRIBUTE_LENGTH
            val buffer = ByteBuffer.wrap(frame)
            val sequence = buffer.long
            if (sequence <= lastClientSequence.get()) return BluetoothGatt.GATT_FAILURE
            val nonce = ByteArray(12).also { buffer.get(it) }
            val encrypted = ByteArray(buffer.remaining()).also { buffer.get(it) }
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, nonce))
            cipher.updateAAD(ByteBuffer.allocate(8).putLong(sequence).array())
            val plain = cipher.doFinal(encrypted)
            lastClientSequence.set(sequence)
            val request = JSONObject(String(plain, StandardCharsets.UTF_8))
            plain.fill(0)
            requestType = request.optString("type")
            when (requestType) {
                "PING" -> sendSecureJson(JSONObject().put("type", "PONG"))
                "CONTACTS_REQUEST" -> sendContacts()
                "SMS_SEND_REQUEST" -> {
                    requestId = request.optString("requestId").ifBlank { UUID.randomUUID().toString() }
                    SmsSender(context).send(requestId, request.getInt("subscriptionId"), request.getString("to"), request.getString("body"))
                    onStatus("درخواست ارسال پیامک از BLE دریافت شد")
                }
                "CALL_CONTROL_REQUEST" -> {
                    requestId = request.optString("requestId").ifBlank { UUID.randomUUID().toString() }
                    val action = request.optString("action")
                    requestAction = action
                    val (success, detail) = CallControlBridge.execute(context, action)
                    Log.i(TAG, "CALL_CONTROL action=$action success=$success detail=$detail")
                    sendSecureJson(JSONObject().apply {
                        put("type", "CALL_CONTROL_RESULT")
                        put("requestId", requestId)
                        put("action", action)
                        put("success", success)
                        put("detail", detail)
                        put("timestamp", System.currentTimeMillis())
                    })
                    onStatus(if (success) "فرمان تماس $action اجرا/پذیرفته شد" else "فرمان تماس ناموفق: $detail")
                }
                else -> return BluetoothGatt.GATT_FAILURE
            }
            BluetoothGatt.GATT_SUCCESS
        } catch (e: Exception) {
            Log.w(TAG, "Secure BLE application frame rejected", e)
            if (requestType == "CALL_CONTROL_REQUEST" && requestId.isNotBlank()) {
                sendSecureJson(JSONObject().apply {
                    put("type", "CALL_CONTROL_RESULT")
                    put("requestId", requestId)
                    put("action", requestAction)
                    put("success", false)
                    put("detail", e.localizedMessage ?: "CALL_CONTROL_FAILED")
                    put("timestamp", System.currentTimeMillis())
                })
            } else if (requestType == "SMS_SEND_REQUEST" && requestId.isNotBlank()) {
                runCatching { MessageStore(context).updateStatus(requestId, "FAILED") }
                sendSecureJson(JSONObject().put("type", "SMS_SEND_RESULT").put("requestId", requestId).put("status", "FAILED"))
            } else {
                sendSecureJson(JSONObject().put("type", "ERROR").put("message", e.localizedMessage ?: "BLE request failed"))
            }
            BluetoothGatt.GATT_FAILURE
        } finally {
            if (sessionKey == null) key.fill(0)
        }
    }

    /** Exports contacts only after the Android user has granted READ_CONTACTS. */
    fun sendContacts() {
        if (!notificationsEnabled || connectedDevice == null || sessionKey == null) {
            onStatus("برای انتقال مخاطبین ابتدا آیفون را با BLE متصل کنید")
            return
        }
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
            sendSecureJson(JSONObject().put("type", "CONTACTS_SYNC_ERROR").put("message", "READ_CONTACTS permission is not granted"))
            onStatus("مجوز مخاطبین صادر نشده است؛ ابتدا مجوز را در اندروید فعال کنید")
            return
        }
        try {
            val rows = ArrayList<JSONObject>()
            val projection = arrayOf(
                ContactsContract.CommonDataKinds.Phone.CONTACT_ID,
                ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                ContactsContract.CommonDataKinds.Phone.NUMBER,
                ContactsContract.CommonDataKinds.Phone.TYPE
            )
            context.contentResolver.query(
                ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                projection, null, null,
                "${ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME} COLLATE NOCASE ASC"
            )?.use { cursor ->
                val idIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.CONTACT_ID)
                val nameIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME)
                val numberIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER)
                val typeIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.TYPE)
                while (cursor.moveToNext()) {
                    val contactId = if (idIndex >= 0) cursor.getString(idIndex).orEmpty() else ""
                    val name = if (nameIndex >= 0) cursor.getString(nameIndex).orEmpty() else ""
                    val number = if (numberIndex >= 0) cursor.getString(numberIndex).orEmpty() else ""
                    val type = if (typeIndex >= 0) cursor.getInt(typeIndex) else 0
                    if (number.isNotBlank()) {
                        rows.add(JSONObject().put("id", "$contactId:$number")
                            .put("name", name.ifBlank { number })
                            .put("phone", number)
                            .put("label", ContactsContract.CommonDataKinds.Phone.getTypeLabel(context.resources, type, "").toString()))
                    }
                }
            }
            val batchSize = 20
            val batches = rows.chunked(batchSize).ifEmpty { listOf(emptyList()) }
            val syncId = UUID.randomUUID().toString()
            batches.forEachIndexed { index, batch ->
                val payload = org.json.JSONArray()
                batch.forEach { payload.put(it) }
                sendSecureJson(JSONObject().put("type", "CONTACTS_SYNC")
                    .put("syncId", syncId).put("batchIndex", index)
                    .put("batchCount", batches.size).put("totalContacts", rows.size)
                    .put("contacts", payload))
            }
            onStatus("ارسال ${rows.size} شماره مخاطب از طریق BLE آغاز شد")
        } catch (e: Exception) {
            Log.w(TAG, "Unable to read contacts", e)
            sendSecureJson(JSONObject().put("type", "CONTACTS_SYNC_ERROR")
                .put("message", e.localizedMessage ?: "Unable to read contacts"))
        }
    }

    private fun sendSecureJson(json: JSONObject) {
        expiryHandler.post { enqueueSecureJson(json) }
    }

    private fun enqueueSecureJson(json: JSONObject) {
        val key = sessionKey ?: PairingSecretStore.load(context) ?: return
        if (!notificationsEnabled || connectedDevice == null) { if (sessionKey == null) key.fill(0); return }
        try {
            val sequence = serverSequence.incrementAndGet()
            val nonce = ByteArray(12).also { SecureRandom().nextBytes(it) }
            val aad = ByteBuffer.allocate(8).putLong(sequence).array()
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, nonce))
            cipher.updateAAD(aad)
            val encrypted = cipher.doFinal(json.toString().toByteArray(StandardCharsets.UTF_8))
            val frame = ByteBuffer.allocate(8 + 12 + encrypted.size).put(aad).put(nonce).put(encrypted).array()
            if (frame.size > 60000) return
            // Notification value length is min(ATT_MTU - 3, 512). The 8-byte
            // SIMBridge fragment header is included in that limit. In particular,
            // MTU 517 must not produce a 514-byte notification (Android rejects it).
            val notificationLimit = minOf((negotiatedMtu - 3).coerceAtLeast(20), MAX_GATT_ATTRIBUTE_VALUE_LENGTH)
            val chunkSize = (notificationLimit - FRAGMENT_HEADER_LENGTH).coerceAtLeast(1)
            val count = (frame.size + chunkSize - 1) / chunkSize
            if (count > 65535) { onStatus("پیام برای انتقال BLE بیش از حد بزرگ است"); return }
            val messageId = (sequence and 0xffff).toInt()
            var offset = 0
            for (index in 0 until count) {
                val end = minOf(frame.size, offset + chunkSize)
                val packet = ByteBuffer.allocate(FRAGMENT_HEADER_LENGTH + end - offset)
                    .putShort(messageId.toShort()).putShort(index.toShort()).putShort(count.toShort())
                    .putShort(frame.size.toShort()).put(frame, offset, end - offset).array()
                notifyQueue.add(packet)
                offset = end
            }
            expiryHandler.post { notifyNext() }
        } catch (e: Exception) {
            Log.w(TAG, "Unable to encrypt BLE message", e)
        } finally {
            if (sessionKey == null) key.fill(0)
        }
    }

    private fun notifyNext() {
        if (notificationInFlight || notifyQueue.isEmpty() || !notificationsEnabled) return
        val device = connectedDevice ?: return
        val characteristic = dataCharacteristic ?: return
        val packet = notifyQueue.removeFirst()
        val server = gattServer ?: return
        val notificationLimit = minOf((negotiatedMtu - 3).coerceAtLeast(20), MAX_GATT_ATTRIBUTE_VALUE_LENGTH)
        if (packet.size > notificationLimit || packet.size > MAX_GATT_ATTRIBUTE_VALUE_LENGTH) {
            notifyQueue.clear()
            notificationInFlight = false
            Log.e(TAG, "Oversized queued BLE notification: ${packet.size} bytes; allowed=$notificationLimit, mtu=$negotiatedMtu")
            onStatus("بسته BLE بزرگ‌تر از ظرفیت اتصال بود؛ انتقال متوقف شد. دوباره همگام‌سازی کنید")
            return
        }
        try {
            val result = if (android.os.Build.VERSION.SDK_INT >= 33) {
                server.notifyCharacteristicChanged(device, characteristic, false, packet)
            } else {
                @Suppress("DEPRECATION")
                run { characteristic.value = packet; server.notifyCharacteristicChanged(device, characteristic, false) }
            }
            if (result == BluetoothGatt.GATT_SUCCESS) notificationInFlight = true
            else { notifyQueue.clear(); onStatus("ارسال BLE notification شروع نشد: $result") }
        } catch (e: IllegalArgumentException) {
            notificationInFlight = false
            notifyQueue.clear()
            Log.e(TAG, "Android rejected BLE notification length=${packet.size}, mtu=$negotiatedMtu", e)
            onStatus("اندازه بسته BLE توسط Android رد شد؛ برنامه پایدار ماند. دوباره همگام‌سازی کنید")
        } catch (e: SecurityException) {
            notificationInFlight = false
            notifyQueue.clear()
            Log.e(TAG, "BLE notification permission failure", e)
            onStatus("مجوز ارسال BLE در دسترس نیست")
        }
    }

    fun stop() {
        expiryHandler.removeCallbacks(expiryRunnable)
        try {
            if (advertising) adapter?.bluetoothLeAdvertiser?.stopAdvertising(advertiseCallback)
            gattServer?.clearServices()
            gattServer?.close()
        } catch (_: SecurityException) { }
        advertising = false
        GatewayEventBus.unsubscribe(eventListener)
        notificationsEnabled = false; notifyQueue.clear(); notificationInFlight = false; resetRxFragments()
        gattServer = null
        keyPair = null
        nonce = null
        sessionKey?.fill(0)
        sessionKey = null
        connectedDevice = null
        dataCharacteristic = null
    }

    private fun b64(bytes: ByteArray) = Base64.encodeToString(bytes, Base64.URL_SAFE or Base64.NO_WRAP or Base64.NO_PADDING)

    private fun hmacSha256(key: ByteArray, data: ByteArray): ByteArray {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(key, "HmacSHA256"))
        return mac.doFinal(data)
    }

    private fun hkdfSha256(ikm: ByteArray, salt: ByteArray, info: ByteArray, length: Int): ByteArray {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(salt, "HmacSHA256"))
        val prk = mac.doFinal(ikm)
        val output = ByteArray(length)
        var previous = byteArrayOf()
        var offset = 0
        var counter = 1
        while (offset < length) {
            mac.init(SecretKeySpec(prk, "HmacSHA256"))
            mac.update(previous); mac.update(info); mac.update(counter.toByte())
            previous = mac.doFinal()
            val count = minOf(previous.size, length - offset)
            System.arraycopy(previous, 0, output, offset, count)
            offset += count; counter++
        }
        prk.fill(0); previous.fill(0)
        return output
    }

    companion object {
        private const val TAG = "SIMBridgeBLE"
        private const val MIN_ATT_MTU = 23
        private const val MAX_ATT_MTU = 517
        private const val MAX_GATT_ATTRIBUTE_VALUE_LENGTH = 512
        private const val FRAGMENT_HEADER_LENGTH = 8
        val SERVICE_UUID: UUID = UUID.fromString("a2f10001-7d3a-4e91-9b12-6c8e5f204001")
        val OFFER_UUID: UUID = UUID.fromString("a2f10002-7d3a-4e91-9b12-6c8e5f204001")
        val PEER_KEY_UUID: UUID = UUID.fromString("a2f10003-7d3a-4e91-9b12-6c8e5f204001")
        val STATUS_UUID: UUID = UUID.fromString("a2f10004-7d3a-4e91-9b12-6c8e5f204001")
        val AUTH_UUID: UUID = UUID.fromString("a2f10005-7d3a-4e91-9b12-6c8e5f204001")
        val SERVER_PROOF_UUID: UUID = UUID.fromString("a2f10006-7d3a-4e91-9b12-6c8e5f204001")
        val DATA_UUID: UUID = UUID.fromString("a2f10007-7d3a-4e91-9b12-6c8e5f204001")
        val CCCD_UUID: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
    }
}
