# SIMBridge 0.1.14 — Secure BLE Data Channel (experimental)

## What changed
- Added BLE GATT data characteristic `a2f10007-7d3a-4e91-9b12-6c8e5f204001`.
- Added encrypted `PING` / `PONG` diagnostic exchange after successful QR pairing.
- AES-256-GCM is used with a fresh 96-bit nonce per frame.
- Each frame carries a 64-bit sequence number; receivers reject non-increasing sequence numbers.
- The sequence number is authenticated as AES-GCM additional authenticated data (AAD).
- Android sends the encrypted response using GATT notifications; iOS writes the request with response.
- Existing WebSocket SMS path and BLE-to-WebSocket authentication are unchanged.

## Wire format
`sequence(8 bytes, unsigned big-endian) || AES-GCM combined box`

The CryptoKit combined box is `nonce(12) || ciphertext || tag(16)`. AAD is the exact 8-byte sequence prefix. The current diagnostic payloads are UTF-8 `PING` and `PONG`.

## Important limitations
- This is an experimental channel smoke test, not yet the production data transport for SMS, contacts, calls, or audio.
- It currently uses the pairing session key directly for this short diagnostic exchange. Before production use, the protocol must derive independent directional transport keys and perform a fresh authenticated reconnect handshake from the stored long-term pairing secret.
- A single GATT frame must fit the negotiated ATT MTU. Fragmentation/reassembly is not included yet; iOS reports an MTU error rather than silently truncating a frame.
- Pairing and secure-channel reconnect behavior must be tested on the target Samsung A54 and iPhone. No device build/test is claimed by this source package.

## Test sequence
1. Build/install Android 0.1.14.
2. Build/install the iOS app from the matching source.
3. Start BLE pairing on Android and scan the new SIMBridge QR on iPhone.
4. Wait for `کانال امن BLE فعال شد؛ Ping/Pong رمزنگاری‌شده تأیید شد` on iPhone.
5. Confirm Android reports that an encrypted BLE message was received and a response sent.
6. Confirm SMS still works through the existing WebSocket connection.
