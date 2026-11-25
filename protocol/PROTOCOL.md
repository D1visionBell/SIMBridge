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
{"type":"CALL_STATE_CHANGED","subscriptionId":7,"slotIndex":0,"state":"RINGING","timestamp":1795600000000}
```

`state` is one of `RINGING`, `OFFHOOK`, `IDLE`. This is status-only; it does not answer or reject a cellular call.

### SYNC_MESSAGES

```json
{"type":"SYNC_MESSAGES","messages":[ /* recent message records */ ]}
```

## Reliability

- Each SMS send has a caller-generated `requestId`.
- Incoming events are persisted on Android before broadcast to connected clients.
- On reconnection, Android sends recent stored messages.
- The first version does not guarantee exactly-once SMS delivery. UI must treat a timeout as “unknown” and not retry automatically without user confirmation.
