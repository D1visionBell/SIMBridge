package com.simbridge.gateway

import android.Manifest
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.telecom.TelecomManager
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import android.content.pm.PackageManager

/** Basic functional ACTION_DIAL surface so SIMBridge can satisfy the dialer-role contract. */
class DialerActivity : ComponentActivity() {
    private var pendingNumber = ""
    private val callPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) placeCallNow(pendingNumber)
        else Toast.makeText(this, "مجوز تماس صادر نشد", Toast.LENGTH_SHORT).show()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val initial = intent?.data?.schemeSpecificPart.orEmpty()
        setContent {
            var number by remember { mutableStateOf(initial) }
            MaterialTheme {
                Scaffold { padding ->
                    Column(Modifier.fillMaxSize().padding(padding).padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text("SIMBridge Dialer", style = MaterialTheme.typography.headlineMedium)
                        OutlinedTextField(value = number, onValueChange = { number = it }, label = { Text("شماره تلفن") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                        val rows = listOf(listOf("1", "2", "3"), listOf("4", "5", "6"), listOf("7", "8", "9"), listOf("*", "0", "#"))
                        rows.forEach { row ->
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                row.forEach { digit ->
                                    OutlinedButton(onClick = { number += digit }, modifier = Modifier.weight(1f)) { Text(digit, style = MaterialTheme.typography.titleLarge) }
                                }
                            }
                        }
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedButton(onClick = { if (number.isNotEmpty()) number = number.dropLast(1) }, modifier = Modifier.weight(1f)) { Text("حذف") }
                            Button(onClick = { beginCall(number) }, modifier = Modifier.weight(1f), enabled = number.isNotBlank()) { Text("تماس") }
                        }
                    }
                }
            }
        }
    }

    private fun beginCall(number: String) {
        val cleaned = number.trim()
        if (cleaned.isEmpty()) return
        pendingNumber = cleaned
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CALL_PHONE) != PackageManager.PERMISSION_GRANTED) {
            callPermission.launch(Manifest.permission.CALL_PHONE)
        } else placeCallNow(cleaned)
    }

    private fun placeCallNow(number: String) {
        try {
            val telecom = getSystemService(TelecomManager::class.java)
            telecom.placeCall(Uri.fromParts("tel", number, null), Bundle())
        } catch (error: Exception) {
            Toast.makeText(this, "برقراری تماس ناموفق بود: ${error.localizedMessage}", Toast.LENGTH_LONG).show()
        }
    }
}
