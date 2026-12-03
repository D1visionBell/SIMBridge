# iTell audio evidence from the saved A54 live-test log

Source material in the user's Library:
- `itell-live-test.txt` (2026-11-28)
- `ITELL_APK_ANALYSIS_AND_PROBE_FA.md` (static APK + live-call analysis, 2026-11-28)

This note records only what those artifacts support. It does not claim a complete reverse engineering of iTell.

## Observed codec configuration

The Android media codec log shows:
- MIME: `audio/opus`
- Sample rate: `16000` Hz
- Channel count: `1` (mono)
- PCM output encoding: `2` (PCM 16-bit)

The saved APK-analysis report also identifies `libitellpcm.so`, Opus references, AudioRecord/AudioTrack, and telephony RX/TX audio-device constants. This indicates native/PCM audio handling and system telephony audio paths are present, but does not establish every internal stage or exact audio settings.

## Real-call log evidence

The saved report extracts two incoming iTell calls answered from the iPhone:
- Call A: about 21 seconds; 1,015 audio units sent to iPhone, 1,030 received from iPhone; iPhone microphone peak 919; errors 0.
- Call B: about 31 seconds; 1,518 sent to iPhone, 1,527 received from iPhone; iPhone microphone peak 9,291; errors 0.

The report notes Wi-Fi was reported off for these calls and Bluetooth/GATT activity was present. The logs support successful bidirectional audio during those two incoming calls, but they do not prove the exact BLE characteristic carrying every audio byte. Outgoing iTell calls were not covered by that capture.

## What remains unknown

The current artifacts do not conclusively reveal:
- Opus target bitrate, complexity, packet duration, FEC, DTX, or loss settings.
- Exact audio packet framing and fragmentation over GATT.
- Whether iTell uses notifications, indications, writes-with-response, or a mixture for each audio direction.
- Actual one-way latency, jitter-buffer policy, packet-loss concealment rate, and underrun counts.
- Echo cancellation, noise suppression, automatic gain control, and acoustic routing configuration.
- Whether the tested iTell 1.7.52 uses exactly the same codec configuration as the earlier captured 1.6.49 APK/log set.

## SIMBridge engineering decision

Use 16 kHz mono Opus as a measured compatibility point for the first controlled A/B experiment, not as a final hard-coded choice. Add runtime diagnostics for:
- negotiated Opus sample rate, channels, bitrate, frame duration and encoder controls;
- GATT MTU, connection interval, PHY, payload size, fragmentation and queue delay;
- send/receive sequence gaps, late frames, jitter-buffer occupancy, concealment and underruns;
- Android capture/injection path and actual audio route.

Do not optimize only for the Android-to-iPhone direction. Compare both directions and both listeners' perceived quality. The owner's direct A/B experience currently favors iTell over Tether, so Tether's audio pipeline is not accepted as the quality baseline.
