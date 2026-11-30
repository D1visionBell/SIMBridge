package com.simbridge.gateway

import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

/** Minimal on-device fallback UI required for a default phone app. The iPhone remains
 * the primary remote control surface when SIMBridge BLE is connected. */
class InCallActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            var state by remember { mutableStateOf(CallControlBridge.currentState()) }
            var number by remember { mutableStateOf(CallControlBridge.currentNumber()) }
            DisposableEffect(Unit) {
                CallControlBridge.stateListener = { newState, newNumber ->
                    runOnUiThread { state = newState; number = newNumber }
                }
                onDispose { CallControlBridge.stateListener = null }
            }
            MaterialTheme {
                Surface(Modifier.fillMaxSize()) {
                    Column(
                        Modifier.fillMaxSize().padding(24.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center
                    ) {
                        Text("SIMBridge • تماس", style = MaterialTheme.typography.headlineMedium)
                        Spacer(Modifier.height(24.dp))
                        Text(number.ifBlank { "شماره ناشناس" }, style = MaterialTheme.typography.titleLarge)
                        Text(stateLabel(state), style = MaterialTheme.typography.bodyLarge)
                        Spacer(Modifier.height(32.dp))
                        if (state == "RINGING") {
                            Button(onClick = { runAction("ANSWER") }, modifier = Modifier.fillMaxWidth()) { Text("پاسخ") }
                            OutlinedButton(onClick = { runAction("DECLINE") }, modifier = Modifier.fillMaxWidth()) { Text("رد تماس") }
                        } else if (state == "ACTIVE" || state == "DIALING" || state == "CONNECTING" || state == "HOLDING") {
                            Button(onClick = { runAction("HANGUP") }, modifier = Modifier.fillMaxWidth(), colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)) { Text("قطع تماس") }
                        } else {
                            Text("تماسی برای کنترل وجود ندارد")
                        }
                        Spacer(Modifier.height(20.dp))
                        Text("در صورت اتصال آیفون، کنترل تماس از طریق SIMBridge BLE نیز در دسترس است.", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }
    }

    private fun runAction(action: String) {
        val (success, detail) = CallControlBridge.execute(this, action)
        Toast.makeText(this, if (success) "فرمان ارسال شد" else "ناموفق: $detail", Toast.LENGTH_SHORT).show()
    }

    private fun stateLabel(state: String): String = when (state) {
        "RINGING" -> "تماس ورودی"
        "ACTIVE" -> "مکالمه فعال"
        "DIALING", "CONNECTING" -> "در حال برقراری تماس"
        "HOLDING" -> "تماس در انتظار"
        else -> "تماس پایان یافته"
    }
}
