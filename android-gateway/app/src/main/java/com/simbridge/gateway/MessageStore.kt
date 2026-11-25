package com.simbridge.gateway

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

 data class StoredMessage(
    val id: String,
    val direction: String,
    val address: String,
    val body: String,
    val subscriptionId: Int,
    val timestamp: Long,
    val status: String
)

class MessageStore(context: Context) : SQLiteOpenHelper(context, "simbridge.db", null, 1) {
    private val appContext = context.applicationContext

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("CREATE TABLE messages (id TEXT PRIMARY KEY, direction TEXT NOT NULL, payload TEXT NOT NULL, subscription_id INTEGER NOT NULL, timestamp INTEGER NOT NULL, status TEXT NOT NULL)")
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit

    fun insert(
        direction: String,
        address: String,
        body: String,
        subscriptionId: Int,
        timestamp: Long,
        status: String,
        id: String = UUID.randomUUID().toString()
    ): StoredMessage {
        val payload = CryptoBox().encrypt("$address\u0000$body")
        val values = ContentValues().apply {
            put("id", id); put("direction", direction); put("payload", payload)
            put("subscription_id", subscriptionId); put("timestamp", timestamp); put("status", status)
        }
        writableDatabase.insertOrThrow("messages", null, values)
        return StoredMessage(id, direction, address, body, subscriptionId, timestamp, status)
    }

    fun recent(limit: Int = 100): List<StoredMessage> {
        val out = mutableListOf<StoredMessage>()
        readableDatabase.rawQuery(
            "SELECT id,direction,payload,subscription_id,timestamp,status FROM messages ORDER BY timestamp DESC LIMIT ?",
            arrayOf(limit.coerceIn(1, 500).toString())
        ).use { c ->
            while (c.moveToNext()) {
                val clear = CryptoBox().decrypt(c.getString(2)).split('\u0000', limit = 2)
                if (clear.size == 2) out += StoredMessage(c.getString(0), c.getString(1), clear[0], clear[1], c.getInt(3), c.getLong(4), c.getString(5))
            }
        }
        return out
    }

    fun updateStatus(id: String, status: String) {
        writableDatabase.update("messages", ContentValues().apply { put("status", status) }, "id=?", arrayOf(id))
    }
}

private class CryptoBox {
    private val alias = "simbridge_sms_aes_gcm_v1"
    init { getOrCreateKey() }

    private fun getOrCreateKey(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(alias, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .setRandomizedEncryptionRequired(true)
                .build()
        )
        return generator.generateKey()
    }

    fun encrypt(value: String): String {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val encrypted = cipher.doFinal(value.toByteArray(Charsets.UTF_8))
        return Base64.encodeToString(cipher.iv + encrypted, Base64.NO_WRAP)
    }

    fun decrypt(value: String): String {
        val packed = Base64.decode(value, Base64.NO_WRAP)
        require(packed.size > 12) { "Invalid encrypted record" }
        val iv = packed.copyOfRange(0, 12)
        val ciphertext = packed.copyOfRange(12, packed.size)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(128, iv))
        return String(cipher.doFinal(ciphertext), Charsets.UTF_8)
    }
}
