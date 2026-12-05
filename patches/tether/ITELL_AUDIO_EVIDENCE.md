# iTell audio evidence

The iTell 1.7.52 APK was uploaded on 2026-12-03 and materialized from the user's Library for this session. Its DEX strings/method references were inspected directly; full Java decompilation was not available. The details below combine those static findings with the saved A54 live-call log. Full uncertainty notes are in ITELL_1_7_52_REVERSE_ENGINEERING.md.

## Exact iTell 1.7.52 APK

- Android Opus encoder/decoder use MediaCodec with MIME audio/opus.
- Encoder format is created at 16 kHz, mono; bitrate is supplied dynamically by the audio configuration, and max-input-size is 2,560 bytes.
- The APK contains a native libitellpcm.so backend for ALSA PCM/mixer probing and streaming. Static evidence does not prove that this backend was active during the saved A54 call.
- The APK uses a shell-UID process named itell_shell and a protected ShellBinderProvider/IShellTap Binder bridge.
- The prior static report identifies ensureCompanion, ShellMain, ShellBinderProvider, IShellTap and keepAdbOn/adbKeep references. ensureCompanion reportedly uses the MANAGE_ONGOING_CALLS app-op plus Telecom's companion-app allowlist, guarded by boot_id.
- The report suggests one-time Wireless Debugging setup and a keep-ADB recovery path, but the exact adbKeep() behavior and post-reboot transport are not established. TCP port 5555 is not verified as active or bound to any specific interface; SIMBridge must not enable it by default.

## Saved A54 live-call test (2026-11-28; app version not recorded in the log)

Observed values:
- Shell process UID 2000, process name BridgeShellTap.
- Capture source 3 (VOICE_DOWNLINK), 16 kHz mono, routed device ID 18.
- AudioTrack usage USAGE_CALL_ASSISTANT, content speech, FLAG_CALL_REDIRECTION, 16 kHz mono.
- Audio mode 2 -> 5 during the bridge and restored at close; mode 5 is MODE_CALL_REDIRECT on supported versions.
- Typical track buffer 40–80 ms.
- After startup, later 5-second windows showed zero dropped/silent frames and queue depth generally 1–5.
- Samsung policy logs exposed incall_music/telephony TX-RX and callrec_in routes.

The saved live log is not version-stamped, so these runtime settings must not be attributed specifically to 1.7.52. It does provide a strong A54 reference for controlled A/B testing.

## Quality target

The user directly tested iTell and Tether and found iTell's perceived call quality better. SIMBridge's target is at least equal to iTell in both directions. The first comparison should isolate audio route/attributes (VOICE_DOWNLINK, CALL_ASSISTANT, CALL_REDIRECTION, MODE_CALL_REDIRECT) before changing codec settings. Compare MediaCodec Opus with Tether's Concentus at identical sample rate, frame duration and bitrate. The exact iTell bitrate and frame duration remain unknown.
