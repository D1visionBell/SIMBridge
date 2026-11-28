package com.simbridge.gateway

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothGattServer
import android.bluetooth.BluetoothGattServerCallback
import android.bluetooth.BluetoothGattService
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.le.AdvertiseCallback
import android.bluetooth.le.AdvertiseData
import android.bluetooth.le.AdvertiseSettings
import android.bluetooth.le.BluetoothLeAdvertiser
import android.content.Context
import android.content.pm.PackageManager
import android.os.ParcelUuid
import android.util.Log
import androidx.core.content.ContextCompat
import java.security.MessageDigest
import java.util.UUID

/**
 * Diagnostic-only GATT endpoint based on UUIDs observed in the user-supplied iTell APK.
 * It deliberately does NOT implement iTell's authenticated/encrypted pairing protocol.
 * The purpose is to establish whether a third-party iTell iOS client discovers/connects
 * and reaches the first GATT write, without impersonating a licensed iTell gateway.
 */
class ItellBleCompatibilityProbe(private val context: Context) {
    private val bluetoothManager = context.getSystemService(BluetoothManager::class.java)
    private var gattServer: BluetoothGattServer? = null
    private var advertiser: BluetoothLeAdvertiser? = null
    private var isAdvertising = false
    private var connectedDevice: BluetoothDevice? = null

    private val advertiseCallback = object : AdvertiseCallback() {
        override fun onStartSuccess(settingsInEffect: AdvertiseSettings?) {
            isAdvertising = true
            GatewayRuntimeState.updateBleStatus("در حال انتشار سرویس تشخیصی BLE؛ منتظر اتصال iPhone")
            Log.i(TAG, "BLE_ADVERTISE_STARTED service=$SERVICE_UUID")
        }

        override fun onStartFailure(errorCode: Int) {
            isAdvertising = false
            GatewayRuntimeState.updateBleStatus("خطا در انتشار BLE (کد $errorCode)")
            Log.e(TAG, "BLE_ADVERTISE_FAILED code=$errorCode")
        }
    }

    private val gattCallback = object : BluetoothGattServerCallback() {
        override fun onServiceAdded(status: Int, service: BluetoothGattService) {
            if (status == BluetoothGatt.GATT_SUCCESS && service.uuid == SERVICE_UUID) {
                Log.i(TAG, "BLE_GATT_SERVICE_ADDED uuid=${service.uuid}")
                startAdvertising()
            } else {
                GatewayRuntimeState.updateBleStatus("ثبت سرویس GATT شکست خورد (status=$status)")
                Log.e(TAG, "BLE_GATT_SERVICE_ADD_FAILED status=$status uuid=${service.uuid}")
            }
        }
        override fun onConnectionStateChange(device: BluetoothDevice, status: Int, newState: Int) {
            val state = when (newState) {
                BluetoothProfile.STATE_CONNECTED -> "CONNECTED"
                BluetoothProfile.STATE_DISCONNECTED -> "DISCONNECTED"
                BluetoothProfile.STATE_CONNECTING -> "CONNECTING"
                BluetoothProfile.STATE_DISCONNECTING -> "DISCONNECTING"
                else -> "UNKNOWN($newState)"
            }
            if (newState == BluetoothProfile.STATE_CONNECTED) connectedDevice = device
            if (newState == BluetoothProfile.STATE_DISCONNECTED && connectedDevice?.address == device.address) {
                connectedDevice = null
            }
            GatewayRuntimeState.updateBleStatus("GATT $state · status=$status")
            Log.i(TAG, "BLE_CONNECTION state=$state status=$status")
        }

        override fun onMtuChanged(device: BluetoothDevice, mtu: Int) {
            Log.i(TAG, "BLE_MTU mtu=$mtu")
        }

        override fun onCharacteristicWriteRequest(
            device: BluetoothDevice,
            requestId: Int,
            characteristic: BluetoothGattCharacteristic,
            preparedWrite: Boolean,
            responseNeeded: Boolean,
            offset: Int,
            value: ByteArray
        ) {
            val characteristicName = when (characteristic.uuid) {
                CHARACTERISTIC_0002_UUID -> "observed_char_0002"
                CHARACTERISTIC_0003_UUID -> "observed_char_0003"
                else -> "unknown"
            }
            val digest = sha256Prefix(value)
            Log.i(
                TAG,
                "BLE_WRITE characteristic=$characteristicName bytes=${value.size} offset=$offset " +
                    "prepared=$preparedWrite sha256=$digest response=$responseNeeded"
            )
            GatewayRuntimeState.updateBleStatus(
                "iPhone به GATT وصل شد؛ اولین Write دریافت شد ($characteristicName، ${value.size} بایت). احراز هویت انجام نشده است."
            )

            val responseStatus = if (preparedWrite || offset != 0) {
                BluetoothGatt.GATT_REQUEST_NOT_SUPPORTED
            } else {
                BluetoothGatt.GATT_SUCCESS
            }
            if (responseNeeded) {
                runCatching {
                    gattServer?.sendResponse(device, requestId, responseStatus, offset, null)
                }.onFailure { Log.w(TAG, "BLE_WRITE_RESPONSE_FAILED", it) }
            }
        }

        override fun onCharacteristicReadRequest(
            device: BluetoothDevice,
            requestId: Int,
            offset: Int,
            characteristic: BluetoothGattCharacteristic
        ) {
            // Explicit diagnostic marker: this is not an authenticated iTell response.
            val marker = "SIMBridge diagnostic endpoint; iTell auth not implemented".toByteArray(Charsets.UTF_8)
            val value = if (offset in 0..marker.size) marker.copyOfRange(offset, marker.size) else ByteArray(0)
            runCatching {
                gattServer?.sendResponse(device, requestId, BluetoothGatt.GATT_SUCCESS, offset, value)
            }.onFailure { Log.w(TAG, "BLE_READ_RESPONSE_FAILED", it) }
            Log.i(TAG, "BLE_READ characteristic=${characteristic.uuid} offset=$offset")
        }

        override fun onDescriptorReadRequest(
            device: BluetoothDevice,
            requestId: Int,
            offset: Int,
            descriptor: BluetoothGattDescriptor
        ) {
            val descriptorValue = descriptor.value ?: byteArrayOf(0x00, 0x00)
            val validOffset = offset in 0..descriptorValue.size
            val response = if (validOffset) descriptorValue.copyOfRange(offset, descriptorValue.size) else null
            runCatching {
                gattServer?.sendResponse(
                    device,
                    requestId,
                    if (validOffset) BluetoothGatt.GATT_SUCCESS else BluetoothGatt.GATT_INVALID_OFFSET,
                    offset,
                    response
                )
            }.onFailure { Log.w(TAG, "BLE_CCCD_READ_RESPONSE_FAILED", it) }
            Log.i(TAG, "BLE_CCCD_READ offset=$offset")
        }

        override fun onDescriptorWriteRequest(
            device: BluetoothDevice,
            requestId: Int,
            descriptor: BluetoothGattDescriptor,
            preparedWrite: Boolean,
            responseNeeded: Boolean,
            offset: Int,
            value: ByteArray
        ) {
            descriptor.value = value
            Log.i(TAG, "BLE_CCCD_WRITE enabled=${value.contentEquals(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE) || value.contentEquals(BluetoothGattDescriptor.ENABLE_INDICATION_VALUE)}")
            if (responseNeeded) {
                runCatching {
                    gattServer?.sendResponse(device, requestId, BluetoothGatt.GATT_SUCCESS, offset, null)
                }.onFailure { Log.w(TAG, "BLE_CCCD_RESPONSE_FAILED", it) }
            }
        }
    }

    @SuppressLint("MissingPermission")
    fun start() {
        if (!hasBluetoothPermissions()) {
            GatewayRuntimeState.updateBleStatus("مجوزهای Bluetooth Connect و Advertise اعطا نشده‌اند")
            Log.w(TAG, "BLE_START_SKIPPED reason=missing_runtime_permission")
            return
        }

        val adapter = bluetoothManager?.adapter
        if (adapter == null || !adapter.isEnabled) {
            GatewayRuntimeState.updateBleStatus("Bluetooth خاموش است یا BLE در دسترس نیست")
            Log.w(TAG, "BLE_START_SKIPPED reason=adapter_unavailable_or_disabled")
            return
        }
        val bleAdvertiser = adapter.bluetoothLeAdvertiser
        if (bleAdvertiser == null) {
            GatewayRuntimeState.updateBleStatus("این گوشی امکان BLE Advertising را ارائه نمی‌کند")
            Log.w(TAG, "BLE_START_SKIPPED reason=advertiser_unavailable")
            return
        }

        try {
            advertiser = bleAdvertiser
            gattServer = bluetoothManager?.openGattServer(context, gattCallback)
            if (gattServer == null) {
                GatewayRuntimeState.updateBleStatus("بازکردن GATT Server ناموفق بود")
                Log.e(TAG, "BLE_GATT_SERVER_OPEN_FAILED")
                return
            }

            val service = BluetoothGattService(SERVICE_UUID, BluetoothGattService.SERVICE_TYPE_PRIMARY)
            service.addCharacteristic(createCharacteristic(CHARACTERISTIC_0002_UUID))
            service.addCharacteristic(createCharacteristic(CHARACTERISTIC_0003_UUID))
            if (!gattServer!!.addService(service)) {
                GatewayRuntimeState.updateBleStatus("ثبت سرویس GATT ناموفق بود")
                Log.e(TAG, "BLE_GATT_ADD_SERVICE_FAILED")
                stop()
                return
            }
            GatewayRuntimeState.updateBleStatus("GATT Server آماده است؛ در حال آماده‌سازی تبلیغ BLE")
            Log.i(TAG, "BLE_GATT_SERVICE_REGISTER_REQUESTED uuid=$SERVICE_UUID")
        } catch (error: SecurityException) {
            GatewayRuntimeState.updateBleStatus("مجوز Bluetooth برای اجرای GATT کافی نیست")
            Log.e(TAG, "BLE_START_SECURITY_EXCEPTION", error)
            stop()
        } catch (error: Exception) {
            GatewayRuntimeState.updateBleStatus("خطا در راه‌اندازی BLE: ${error.javaClass.simpleName}")
            Log.e(TAG, "BLE_START_FAILED", error)
            stop()
        }
    }

    @SuppressLint("MissingPermission")
    private fun startAdvertising() {
        val currentAdvertiser = advertiser ?: return
        try {
            val settings = AdvertiseSettings.Builder()
                .setAdvertiseMode(AdvertiseSettings.ADVERTISE_MODE_BALANCED)
                .setTxPowerLevel(AdvertiseSettings.ADVERTISE_TX_POWER_HIGH)
                .setConnectable(true)
                .setTimeout(0)
                .build()
            val data = AdvertiseData.Builder()
                .addServiceUuid(ParcelUuid(SERVICE_UUID))
                .setIncludeDeviceName(false)
                .build()
            currentAdvertiser.startAdvertising(settings, data, advertiseCallback)
            Log.i(TAG, "BLE_ADVERTISE_REQUESTED")
        } catch (error: SecurityException) {
            GatewayRuntimeState.updateBleStatus("مجوز انتشار BLE کافی نیست")
            Log.e(TAG, "BLE_ADVERTISE_SECURITY_EXCEPTION", error)
        } catch (error: Exception) {
            GatewayRuntimeState.updateBleStatus("شروع تبلیغ BLE ناموفق بود")
            Log.e(TAG, "BLE_ADVERTISE_EXCEPTION", error)
        }
    }

    override fun toString(): String = "ItellBleCompatibilityProbe"

    @SuppressLint("MissingPermission")
    fun stop() {
        if (hasBluetoothPermissions()) {
            runCatching { if (isAdvertising) advertiser?.stopAdvertising(advertiseCallback) }
            connectedDevice?.let { device: BluetoothDevice -> runCatching { gattServer?.cancelConnection(device) } }
        }
        runCatching { gattServer?.close() }
        advertiser = null
        gattServer = null
        connectedDevice = null
        isAdvertising = false
        GatewayRuntimeState.updateBleStatus("متوقف")
        Log.i(TAG, "BLE_PROBE_STOPPED")
    }

    private fun createCharacteristic(uuid: UUID): BluetoothGattCharacteristic {
        val properties = BluetoothGattCharacteristic.PROPERTY_READ or
            BluetoothGattCharacteristic.PROPERTY_WRITE or
            BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE or
            BluetoothGattCharacteristic.PROPERTY_NOTIFY or
            BluetoothGattCharacteristic.PROPERTY_INDICATE
        val characteristic = BluetoothGattCharacteristic(
            uuid,
            properties,
            BluetoothGattCharacteristic.PERMISSION_READ or BluetoothGattCharacteristic.PERMISSION_WRITE
        )
        characteristic.addDescriptor(
            BluetoothGattDescriptor(
                CLIENT_CONFIGURATION_UUID,
                BluetoothGattDescriptor.PERMISSION_READ or BluetoothGattDescriptor.PERMISSION_WRITE
            )
        )
        return characteristic
    }

    private fun hasBluetoothPermissions(): Boolean {
        val connect = ContextCompat.checkSelfPermission(context, android.Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED
        val advertise = ContextCompat.checkSelfPermission(context, android.Manifest.permission.BLUETOOTH_ADVERTISE) == PackageManager.PERMISSION_GRANTED
        return connect && advertise
    }

    private fun sha256Prefix(bytes: ByteArray): String = runCatching {
        MessageDigest.getInstance("SHA-256").digest(bytes).take(6).joinToString("") { "%02x".format(it) }
    }.getOrDefault("unavailable")

    companion object {
        private const val TAG = "SIMBridgeBLEProbe"

        // Exact UUIDs observed in the supplied iTell APK. Diagnostic use only.
        val SERVICE_UUID: UUID = UUID.fromString("7e1a0001-5b8f-4c2a-9d3e-2f6a1b0c9d01")
        val CHARACTERISTIC_0002_UUID: UUID = UUID.fromString("7e1a0002-5b8f-4c2a-9d3e-2f6a1b0c9d01")
        val CHARACTERISTIC_0003_UUID: UUID = UUID.fromString("7e1a0003-5b8f-4c2a-9d3e-2f6a1b0c9d01")
        val CLIENT_CONFIGURATION_UUID: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
    }
}
