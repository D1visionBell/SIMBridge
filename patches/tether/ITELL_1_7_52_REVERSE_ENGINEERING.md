# iTell 1.7.52 — static APK and A54 runtime findings

Analysis target: iTell 1.7.52 (package com.itellapp.android), uploaded in prior project work on 2026-12-03. The APK was materialized from the user's Library in this turn and its DEX string/method references were inspected directly; a full Java decompilation was not available. Findings below combine that fresh DEX inspection with the saved A54 live-call log. Static findings are not runtime proof. No iTell source, binary, keys or proprietary protocol secrets are included in SIMBridge.

## 1. Android integration: no default-dialer takeover

The binary AndroidManifest.xml declares:
- android.permission.CALL_COMPANION_APP.
- CompanionCalls as an InCallService protected by android.permission.BIND_INCALL_SERVICE.
- ShellBinderProvider as an exported ContentProvider protected by android.permission.INTERACT_ACROSS_USERS_FULL.
- BootReceiver and a foreground BridgeService.

The manifest does not declare an ACTION_DIAL activity, does not expose a system dialer entry point, and does not declare android.telecom.IN_CALL_SERVICE_UI. This matches the observed behavior that Samsung Phone remains the default dialer and owns the handset call UI.

## 2. Companion provisioning

The app's shell Binder interface (IShellTap) exposes methods including ensureCompanion(package, enabled), grantSelf(permission), adbKeep(), rootState() and tryInCallMode(enabled).

Direct DEX string/method inspection of the uploaded APK confirms the following command references in ensureCompanion:
- It validates the target package.
- It reads /proc/sys/kernel/random/boot_id and stores a per-boot marker to avoid duplicate Telecom registrations.
- It executes appops set <package> MANAGE_ONGOING_CALLS allow.
- It executes cmd telecom add-or-remove-call-companion-app <package> 1 when enabling the companion.

The manifest does not declare MANAGE_ONGOING_CALLS; the app-op is set by the shell process. This is a static-code finding to reproduce independently in SIMBridge, not a RoleManager role request.

## 3. Shell process and Binder bridge

The APK includes ShellMain, ShellBinderProvider, IShellTap and a shell audio service/context. The shell process is named itell_shell and is started through app_process /system/bin with environment values including ITELL_PACKAGE, ITELL_VERSION and ITELL_TOKEN.

The shell side creates a com.android.shell-attributed context and uses Android hidden ActivityThread/ActivityManager provider APIs to attach to the app's ShellBinderProvider. The provider validates the binder client/token/version and returns a Binder interface. The uploaded DEX confirms the ShellBinderProvider/IShellTap/ShellMain symbols and the provider attachment path. SIMBridge currently retains EZcall's authenticated loopback TCP/HMAC audio-helper transport; a separate Binder control bridge remains a possible hardening/management improvement, not yet implemented.

This is a custom iTell implementation, not Shizuku. The SIMBridge implementation must be independently authored; no iTell classes, binaries, keys, or protocol secrets are to be copied.

## 4. ADB setup and persistence behavior

Fresh DEX string/method inspection found the following references:

- `grantSelf` contains shell command strings for `pm grant <package> android.permission.WRITE_SECURE_SETTINGS` and `cmd appops set <package> ACCESS_RESTRICTED_SETTINGS allow`.
- `ensureCompanion` reads `/proc/sys/kernel/random/boot_id`, sets the `MANAGE_ONGOING_CALLS` AppOp and adds the package using `cmd telecom add-or-remove-call-companion-app <package> 1`.
- The ADB controller contains the messages `connected on the classic port`, `connected over Wireless debugging` and `adb proof: same adbd key as the last proof`.
- The DEX contains `tcpip:5555`, a check of `service.adb.tcp.port`, `settings put global adb_enabled 1`, and the status text `adb kept on, launching`.
- `keepAdbOn` and `keepAdbOn$lambda$11` reference `adb_enabled`; this appears to be an ADB keep-alive/re-enable path.
- The APK contains a `127.0.0.1` string, but that alone does not establish the ADB daemon's listening interface.

These findings suggest that iTell has more than one ADB connection path and an optional keep-ADB mechanism. They do **not** establish which mode is enabled by default, the exact control flow of `adbKeep()`, whether the TCP port is enabled after every reboot, or whether adbd binds only to loopback or to all interfaces.

The user reported that iTell can continue working after Wireless Debugging is switched off. The saved A54 log contains an adbd shell,v2 service request at 18:06:37.131, so ADB was active during that capture; it does not prove that Wireless Debugging was off or that the app recovered after a reboot. No live reboot test was recorded.

SIMBridge should therefore:
1. Grant `WRITE_SECURE_SETTINGS` and `ACCESS_RESTRICTED_SETTINGS` only during an explicit, clearly explained initial provisioning step if the user opts into post-reboot recovery.
2. Keep any ADB keep-alive/TCP mode disabled by default until the exact behavior and listening interface are verified on the A54.
3. Never silently enable TCP 5555 or re-enable debugging without explicit user consent.
4. Test separately: Wireless Debugging off during the same boot, Developer Options off, adbd restart, device reboot, Wi-Fi off, and recovery after reboot.

## 5. Audio stack

### Android Opus

The APK uses Android MediaCodec with MIME audio/opus for both encoding and decoding. Static code references show:
- Encoder format created at 16,000 Hz and one channel.
- Bitrate is supplied as a constructor/configuration value; it is not a fixed literal in the encoder class.
- max-input-size is set to 2,560 bytes.
- Decoder configures OpusHead/csd buffers and logs the decoder output sample rate.

The APK contains audio_order, audio_recipes, audioProfile and audio method chosen by strings, suggesting device/profile-specific settings are fetched or selected dynamically. The exact bitrate, frame duration, complexity, FEC and DTX settings are not established by static evidence. The UI label koala was not found as a static string and may be remote configuration; this remains unverified.

### Native PCM backend

The APK includes libitellpcm.so for arm64-v8a and armeabi-v7a. Its static strings show an optional native ALSA/mixer backend with probe/off/serve/spawn operations, /dev/snd PCM nodes, /proc/asound status paths, and Samsung-style mixer names such as Incall_Music Audio Mixer MultiMedia%d and MultiMedia%d Mixer VOC_REC_UL. The string "spawn needs root" indicates that at least one spawn mode is root-only. The saved live-call log does not prove that this native backend was active.

### Saved A54 live-call log (version not identified)

The separate saved live-call log from 2026-11-28 records:
- Shell process UID 2000, process name BridgeShellTap.
- tap open: k7 rate=16000 rec=16000Hz src=3 dev=18 trackDev=18.
- Android audio source 3 (VOICE_DOWNLINK), 16 kHz mono.
- AudioTrack usage USAGE_CALL_ASSISTANT, content type speech and FLAG_CALL_REDIRECTION, 16 kHz mono.
- Audio mode changed 2 to 5 during the bridge and restored at close; mode 5 is MODE_CALL_REDIRECT on supported versions.
- Typical track buffering 40–80 ms.
- After the first startup window, later 5-second windows showed zero dropped/silent frames and queue depth generally 1–5.
- Samsung audio policy exposed incall_music/telephony TX-RX and callrec_in routes.

The log does not identify the exact app version. Do not attribute these runtime values specifically to 1.7.52 without a version-stamped capture.

## 6. Consequences for SIMBridge

1. Keep Samsung Phone as ROLE_DIALER; implement the non-UI CompanionCalls path.
2. Apply MANAGE_ONGOING_CALLS app-op and Telecom companion allowlist from the shell helper, guarded by boot_id.
3. Build an independently authored ShellMain/ShellBinderProvider equivalent so the shell audio process can be managed and recovered without making Wireless Debugging a permanent runtime requirement.
4. Investigate keepAdbOn/adbKeep and any ADB recovery option. Do not assume TCP 5555 is used; do not implement or enable it unless the actual behavior and bind scope are verified and the user explicitly opts in.
5. Add an experimental A54 audio profile using VOICE_DOWNLINK capture and CALL_ASSISTANT/CALL_REDIRECTION injection, with MODE_CALL_REDIRECT guarded and restored. Keep the existing Tether Samsung-safe profile as fallback.
6. Compare MediaCodec Opus with Tether's Concentus and measure both listeners before changing defaults.
7. Test the native ALSA path only as a separate backend, based on A54 probe results. Do not copy libitellpcm.so.

## 7. Confidence boundaries

High confidence: manifest permissions/components, shell interface names, ensureCompanion command strings and boot_id guard, MediaCodec Opus usage, presence and broad capability of libitellpcm.so.

Medium confidence: exact shell Binder startup lifecycle and the reported keepAdbOn background behavior. Unknown: whether adbKeep re-enables Wireless Debugging, opens TCP 5555, or uses another recovery transport; no bind address or network exposure has been verified.

Runtime-observed but version-uncertain: A54 source 3/device 18, CALL_ASSISTANT track attributes, MODE_CALL_REDIRECT and queue metrics.

Unknown: exact iTell 1.7.52 bitrate/complexity/frame duration/FEC/DTX, whether koala maps to k7, and whether the native ALSA backend was used during the saved call.
