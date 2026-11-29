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
                            onStatus("آیفون به BLE متصل شد")
                        } else {
                            connectedDevice = null
                            lastClientSequence.set(0); serverSequence.set(0)
                            onStatus("اتصال BLE قطع شد")
                        }
                    }

                    override fun onMtuChanged(device: android.bluetooth.BluetoothDevice, mtu: Int) {
                        negotiatedMtu = mtu
                    }

                    override fun onDescriptorWriteRequest(
                        device: android.bluetooth.BluetoothDevice, requestId: Int,
                        descriptor: android.bluetooth.BluetoothGattDescriptor,
                        preparedWrite: Boolean, responseNeeded: Boolean, offset: Int, value: ByteArray
                    ) {
                        val ok = descriptor.uuid == CCCD_UUID && value.contentEquals(
                            android.bluetooth.BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
                        )
                        if (ok) onStatus("کانال BLE آماده تبادل داده امن است")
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
                            result = handleSecureData(device, value)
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


    private fun handleSecureData(device: android.bluetooth.BluetoothDevice, frame: ByteArray): Int {
        val key = sessionKey ?: return BluetoothGatt.GATT_FAILURE
        if (frame.size < 8 + 12 + 16 || negotiatedMtu < frame.size + 3) return BluetoothGatt.GATT_INVALID_ATTRIBUTE_LENGTH
        return try {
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
            val request = String(plain, StandardCharsets.UTF_8)
            plain.fill(0)
            if (request != "PING") return BluetoothGatt.GATT_FAILURE
            val responseSequence = serverSequence.incrementAndGet()
            val responseNonce = ByteArray(12).also { SecureRandom().nextBytes(it) }
            val encrypt = Cipher.getInstance("AES/GCM/NoPadding")
            encrypt.init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, responseNonce))
            encrypt.updateAAD(ByteBuffer.allocate(8).putLong(responseSequence).array())
            val encryptedResponse = encrypt.doFinal("PONG".toByteArray(StandardCharsets.UTF_8))
            val response = ByteBuffer.allocate(8 + 12 + encryptedResponse.size)
                .putLong(responseSequence).put(responseNonce).put(encryptedResponse).array()
            if (response.size + 3 > negotiatedMtu) return BluetoothGatt.GATT_INVALID_ATTRIBUTE_LENGTH
            val characteristic = dataCharacteristic ?: return BluetoothGatt.GATT_FAILURE
            characteristic.value = response
            val server = gattServer ?: return BluetoothGatt.GATT_FAILURE
            val notified = if (android.os.Build.VERSION.SDK_INT >= 33) {
                server.notifyCharacteristicChanged(device, characteristic, false, response) == BluetoothGatt.GATT_SUCCESS
            } else {
                @Suppress("DEPRECATION")
                characteristic.value = response
                @Suppress("DEPRECATION")
                server.notifyCharacteristicChanged(device, characteristic, false)
            }
            if (notified) {
                onStatus("کانال امن BLE: پیام رمزنگاری‌شده دریافت و پاسخ ارسال شد")
                BluetoothGatt.GATT_SUCCESS
            } else BluetoothGatt.GATT_FAILURE
        } catch (e: Exception) {
            Log.w(TAG, "Secure BLE frame rejected", e)
            BluetoothGatt.GATT_FAILURE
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
