# SIMBridge 0.1.21 — iTell 1.7.50 static analysis and audio transport readiness

## Scope and evidence
Analysed the user-supplied `itell-1.7-50(1).apk` (5,073,348 bytes) and `SIMBridge-main(2).zip` (source version 0.1.20). This is static APK inspection; no live Bluetooth HCI trace, runtime memory inspection, or Samsung kernel trace was supplied. Therefore packet directions, MTU negotiation values, packet headers, and exact Koala implementation cannot be asserted from this evidence alone.

## Confirmed GATT identifiers in the APK
The DEX contains these literal UUIDs:

| UUID | What can be said from static evidence |
|---|---|
| `7e1a0001-5b8f-4c2a-9d3e-2f6a1b0c9d01` | iTell BLE service UUID (also present in SIMBridge's diagnostic compatibility probe) |
| `7e1a0002-5b8f-4c2a-9d3e-2f6a1b0c9d01` | iTell characteristic; SIMBridge probe labels it `observed_char_0002`, but its actual semantic role is not established |
| `7e1a0003-5b8f-4c2a-9d3e-2f6a1b0c9d01` | iTell characteristic; SIMBridge probe labels it `observed_char_0003`, but its actual semantic role is not established |
| `7e1a0f01-0000-4000-8000-00000000f00d` | Additional iTell UUID found in DEX; exact service/characteristic role not resolved |
| `7e1a0f03-0000-4000-8000-00000000f00d` | Additional iTell UUID found in DEX; exact service/characteristic role not resolved |
| `00002902-0000-1000-8000-00805f9b34fb` | Standard Client Characteristic Configuration Descriptor |

The APK contains references to GATT server operations, MTU changes, link parameters and reconnect/reopen behaviour. Static strings do not reveal the negotiated MTU on the A54 or the audio packet sizes.

## Audio implementation clues confirmed in the APK
The DEX contains:
- `VOICE_DOWNLINK`, `VOICE_UPLINK`, `VOICE_TX`
- `AudioRecord`, `AudioTrack`, `audio/opus`, Opus encoder/decoder diagnostics
- method selection, method preview and server-provided method list strings
- `link_mtu`, `link_rate`, `link_params`, and Wi-Fi Opus fallback strings

The native libraries `lib/arm64-v8a/libitellpcm.so` and `lib/armeabi-v7a/libitellpcm.so` contain:
- `Incall_Music Audio Mixer MultiMedia%d`
- `ITELL_PCM_R`, `ITELL_PCM_W`
- `/dev/snd/pcmC%dD%dc`, `/dev/snd/pcmC%dD%dp`
- `/proc/asound/card%d/pcm%dp/sub0/status`
- `MultiMedia%d Mixer VOC_REC_UL`
- `Voice Tx Device Mute`
- `usage: itellpcm probe | off | serve | spawn <cmd>`
- `no Incall_Music controls (not an msm-pcm-routing kernel)`

This is strong evidence that iTell has a device-specific native PCM / mixer path in addition to its application-level audio and Opus components. It is not proof that every A54 firmware build uses the same path or that the library can be reused independently.

## Koala
The literal string `Koala` is not present in the supplied APK's DEX or native-library strings. The APK contains strings indicating that audio-method choices can be supplied by a server/configuration source. Consequently, the exact meaning of the displayed `Koala` label cannot be resolved from this APK alone. It should be treated as an opaque iTell method identifier/preset, not assumed to be a codec or a public Android audio API. Keep it selected because it is the method the user verified works on their A54.

## Android platform boundary
Android's public API documents that `VOICE_CALL`, `VOICE_UPLINK`, and `VOICE_DOWNLINK` capture require `CAPTURE_AUDIO_OUTPUT`, which is not available to ordinary third-party apps. iTell's native mixer/PCM route appears to be a separate vendor/device-specific path. SIMBridge must not claim to have reproduced this path until the exact runtime behaviour is validated on the A54.

## Current SIMBridge 0.1.20 baseline
- SIMBridge GATT service is independent: `a2f10001-7d3a-4e91-9b12-6c8e5f204001`.
- Its DATA characteristic is `a2f10007-7d3a-4e91-9b12-6c8e5f204001`.
- Existing app data uses sequence + AES-GCM and fragmentation for SMS/contacts/call signalling.
- There is no live audio capture/encode/playback pipeline and no audio-specific BLE stream implementation in the supplied source.
- Android `SimBridgeInCallService` and UI contain a `ROLE_DIALER` request path. This 0.1.21 package does not automatically invoke that request, but the old UI still exposes it. Do not select it; this release has not changed the Android default dialer.
- iOS CallKit audio-session activation is currently logged as separate from an audio bridge.

## 0.1.21 package status
This package increments Android/iOS version metadata to 0.1.21 and includes this analysis report. It deliberately does not pretend that the audio path is implemented. No unverified iTell packet format, UUID direction, MTU, codec framing, or Koala internals have been fabricated. Existing SMS, contacts, pairing and call-state code is left intact.

## Required next capture to finish the protocol extraction
A live Bluetooth HCI snoop capture from the A54 during one successful iTell call is required to establish:
1. which side writes/notifies each characteristic;
2. ATT MTU and actual payload lengths;
3. audio packet direction and framing;
4. whether the `0f01`/`0f03` UUIDs carry media or control;
5. whether the payload is Opus frames or another wrapper.

A separate Samsung runtime diagnostic is needed to map the Koala preset to the `Incall_Music`/PCM controls observed in the native library.
