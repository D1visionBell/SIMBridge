# SIMBridge local protocol v0.1

Transport: WebSocket over local Wi-Fi, `ws://<android-host>:8765` (development only). Production transport must be WSS with pinned TLS.

All frames are UTF-8 JSON objects. The client must authenticate first. The development token is not a production credential.

## Client → Android

### AUTH

```json
{"type":"AUTH","token":"<pairing-token>"}
```

### SMS_SEND_REQUEST

```json
{
  "type":"SMS_SEND_REQUEST",
  "requestId":"uuid",
  "subscriptionId":7,
  "to":"+98912XXXXXXX",
  "body":"سلام"
}
```

### SIM_LIST_REQUEST

```json
{"type":"SIM_LIST_REQUEST"}
```

## Android → Client

### AUTH_OK

```json
{"type":"AUTH_OK","device":"SIMBridge Android Gateway","protocolVersion":1}
```

### SIM_LIST

```json
{
  "type":"SIM_LIST",
  "sims":[
    {"subscriptionId":7,"slotIndex":0,"displayName":"SIM 1","carrierName":"Carrier A"}
  ]
}
```

### SMS_RECEIVED

```json
{
  "type":"SMS_RECEIVED",
  "message":{
    "id":"uuid","address":"+98912XXXXXXX","body":"سلام",
    "subscriptionId":7,"timestamp":1795600000000,"direction":"INCOMING","status":"RECEIVED"
  }
}
```

### SMS_SEND_RESULT

```json
{"type":"SMS_SEND_RESULT","requestId":"uuid","status":"SENT","resultCode":-1}
```

Status `FAILED` is sent for a non-OK platform result. Delivery receipts are not yet implemented.

### CALL_STATE_CHANGED

```json
{"type":"CALL_STATE_CHANGED","subscriptionId":7,"slotIndex":0,"state":"RINGING","phoneNumber":"+98912...","timestamp":1795600000000}
```

`state` is one of `RINGING`, `OFFHOOK`, `IDLE`. `phoneNumber` is optional and is populated only when Android exposes the incoming number and the user has granted the optional `READ_CALL_LOG` permission. The iOS client can match the number against synchronized contacts.

### CALL_CONTROL_REQUEST (0.1.20)

```json
{"type":"CALL_CONTROL_REQUEST","requestId":"uuid","action":"ANSWER"}
```

`action` is one of `ANSWER`, `DECLINE`, or `HANGUP`. The request is sent by iOS through the authenticated AES-GCM BLE DATA channel. Android executes it through `InCallService` only while SIMBridge holds the user-approved `ROLE_DIALER` role.

### CALL_CONTROL_RESULT

```json
{"type":"CALL_CONTROL_RESULT","requestId":"uuid","action":"ANSWER","success":true,"detail":"ANSWER_REQUEST_ACCEPTED","timestamp":1795600000000}
```

This acknowledges whether Android accepted the Telecom action. The subsequent `CALL_STATE_CHANGED` event remains the authoritative indication of the resulting call state. A failed result includes `success:false` and a diagnostic `detail`, such as `DEFAULT_DIALER_REQUIRED`, `IN_CALL_SERVICE_NOT_READY`, or `NO_MATCHING_CALL`.

Call control is signaling only. It does not transport cellular call audio to the iPhone.

### SYNC_MESSAGES

```json
{"type":"SYNC_MESSAGES","messages":[ /* recent message records */ ]}
```

## Reliability

- Each SMS send has a caller-generated `requestId`.
- Incoming events are persisted on Android before broadcast to connected clients.
- On reconnection, Android sends recent stored messages.
- The first version does not guarantee exactly-once SMS delivery. UI must treat a timeout as “unknown” and not retry automatically without user confirmation.


## Independent BLE pairing bootstrap (0.1.11, experimental)

This is a SIMBridge-only protocol and is not compatible with iTell QR codes or iTell BLE UUIDs.

### QR payload

`simbridgepair:v1:<base64url(X.509-encoded P-256 public key)>:<base64url(16-byte nonce)>`

The Android gateway creates an ephemeral P-256 key pair and random nonce for each pairing session. The QR is displayed only after the user explicitly starts Pairing.

### GATT service

- Service: `a2f10001-7d3a-4e91-9b12-6c8e5f204001`
- Offer characteristic (READ): `a2f10002-7d3a-4e91-9b12-6c8e5f204001`; returns the same QR payload.
- Peer public key characteristic (WRITE): `a2f10003-7d3a-4e91-9b12-6c8e5f204001`; accepts an X.509-encoded P-256 public key.
- Status characteristic (READ): `a2f10004-7d3a-4e91-9b12-6c8e5f204001`.

On receipt of a valid peer public key, Android performs ECDH P-256 and derives a 32-byte key using HKDF-SHA256 with the QR nonce as salt and `SIMBridge BLE Pairing v1` as info. Status becomes `KEY_EXCHANGED_PENDING_CONFIRMATION`.

### Important implementation boundary

0.1.11 implements the Android QR offer, BLE advertiser/GATT endpoint, and initial ECDH/HKDF calculation only. The iOS CoreBluetooth scanner/client, transcript authentication, key confirmation, encrypted application records, trusted-device persistence/revocation, and reconnect protocol are not yet implemented. Therefore this is **not yet a completed or production-secure pairing** and must not be used to transmit SMS, contacts, or call data. The existing WebSocket SMS channel is unchanged.


## Experimental BLE data channel (0.1.14)

- Service: `a2f10001-7d3a-4e91-9b12-6c8e5f204001`
- Data characteristic: `a2f10007-7d3a-4e91-9b12-6c8e5f204001` (Write + Notify)
- CCCD: `00002902-0000-1000-8000-00805f9b34fb`
- Frame: 8-byte unsigned big-endian sequence followed by CryptoKit/JCA AES-GCM combined payload (`12-byte nonce || ciphertext || 16-byte tag`).
- AAD: the 8-byte sequence prefix.
- Current smoke-test payloads: `PING` and `PONG`.
- Receiver rejects sequence values less than or equal to the last accepted value for the current BLE connection.

This channel is experimental. It is not yet used for SMS, contacts, call signaling, or audio. It requires a negotiated ATT MTU large enough for the complete frame; fragmentation is a later task. Production transport requires independent directional keys and a fresh authenticated reconnect handshake.


## BLE application transport v1 (0.1.15)

The existing DATA characteristic carries encrypted JSON application messages in both directions. The encrypted frame is `sequence(8, big-endian) || AES-GCM-combined(nonce(12) || ciphertext || tag)`. The sequence prefix is AES-GCM AAD. Payloads are UTF-8 JSON objects such as `SIM_LIST`, `SYNC_MESSAGES`, `SMS_RECEIVED`, `SMS_MESSAGE`, `SMS_SEND_REQUEST`, `SMS_SEND_RESULT`, `ERROR`, `PING`, and `PONG`.

Because ATT payload size varies, the encrypted frame is fragmented. Each ATT fragment starts with `messageId(2) || fragmentIndex(2) || fragmentCount(2) || totalFrameLength(2) || fragmentBytes`, all integer fields big-endian. Fragments are written with response and reassembled in order before AES-GCM validation. Notifications use the same fragment header and are sent sequentially. Maximum encrypted frame length is 60,000 bytes.

BLE is the primary transport for SMS when the secure GATT channel is active. WebSocket remains an optional Wi-Fi fallback and is not required for the BLE SMS path.


## BLE Contacts Sync (v0.1.16)

- iOS → Android: `CONTACTS_REQUEST` over the authenticated AES-GCM BLE data channel.
- Android → iOS: one or more `CONTACTS_SYNC` frames with `syncId`, `batchIndex`, `batchCount`, `totalContacts`, and `contacts`.
- Each contact row contains `id`, `name`, `phone`, and `label`.
- Android requires explicit runtime `READ_CONTACTS` permission. If permission is missing, the Android UI prompts the user; no contacts are read before consent.
- The Android implementation sends at most 20 phone-number rows per batch.
- Errors are reported as `CONTACTS_SYNC_ERROR`.
