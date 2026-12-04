# Persistent shell audio bridge — iTell-style implementation plan

Status: exact iTell 1.7.52 APK inspected. SIMBridge now has an explicitly named shell helper process, environment-based token delivery, and guarded Samsung audio-route parity experiments. The independent protected Binder provider and robust post-adbd recovery are still pending. Shizuku is not the primary plan.

## Verified iTell architecture

The exact APK contains:
- ShellMain, ShellBinderProvider and IShellTap.
- A shell process named itell_shell started with app_process /system/bin.
- A ContentProvider protected by INTERACT_ACROSS_USERS_FULL, allowing the shell UID to obtain a Binder interface from the app.
- A shell-side context attributed to com.android.shell.
- A boot/package-replacement receiver and adbKeep control.
- ensureCompanion(package, enabled), which sets MANAGE_ONGOING_CALLS app-op and registers the package with Telecom once per boot.

The saved A54 live log records a shell-UID process named BridgeShellTap. This is direct evidence of the shell process being active during the test.

## ADB lifecycle: what the APK says

iTell's UI resources describe one-time Wireless Debugging setup on unrooted devices. They also say the user may turn Wireless Debugging off after the shell helper is started. Optional recovery settings can:
- Turn Wireless Debugging back on after a restart.
- Open ADB TCP port 5555 after each restart until the next restart, so the helper can start without Wi-Fi; the authorized ADB key is still required.

This explains why a previously provisioned iTell installation may not ask for Wireless Debugging again. It does not prove that the helper can survive every adbd restart or reboot without any recovery setting.

## SIMBridge implementation plan

### Phase A — Companion setup (implemented in the current patch)

- Declare CALL_COMPANION_APP. Do not declare MANAGE_ONGOING_CALLS in the app manifest: the iTell reference relies on the shell-granted app-op, and AOSP Telecom checks it through PermissionChecker.
- Keep an exported InCallService protected by BIND_INCALL_SERVICE, without IN_CALL_SERVICE_UI or CAR_MODE_UI metadata.
- Never request ROLE_DIALER or a Call Companion RoleManager role.
- From the existing ADB bootstrap, set appops MANAGE_ONGOING_CALLS allow and run cmd telecom add-or-remove-call-companion-app <package> 1 once per boot, using /proc/sys/kernel/random/boot_id to avoid duplicate registrations.
- Keep Samsung Phone as the UI owner.

### Phase B — shell Binder process

Partially implemented: the Tether helper now launches as `simbridge_shell` using `app_process /system/bin`; the authentication token is inherited through `SIMBRIDGE_TOKEN` rather than exposed in the helper command line, and package/version identity is passed in the environment. The existing authenticated loopback PCM socket remains in use.

Still to implement independently:
1. A SIMBridge ShellBinderProvider protected by INTERACT_ACROSS_USERS_FULL.
2. A small AIDL contract for authenticated shell-service attach/status/stop operations.
3. A ShellMain entry point launched through the existing ADB pairing key and app_process.
4. A shell context attributed to com.android.shell, with strict package/token/version validation.
5. The current Tether audio helper can initially keep its authenticated loopback PCM socket; the Binder provider manages its lifecycle and health. A later change may move PCM to Binder file descriptors if measurements justify it.
6. A boot-scoped helper manager that detects a dead shell process and restarts it when an approved ADB path is available.

Do not copy iTell's classes, binary, secrets or proprietary protocol. Implement only the public Android/AOSP behavior independently.

### Phase C — recovery after Wi-Fi/debugging changes

- Reuse Tether's existing TLS ADB pairing and stored RSA key.
- Add an explicit opt-in setting for post-reboot recovery.
- Test the Android Global ADB settings and local TCP 5555 behavior on the A54 before enabling any automatic port.
- Do not expose TCP 5555 by default. Verify whether adbd binds to all network interfaces; if it does, show a clear security warning and provide a safer alternative.
- Reconcile Telecom companion allowlist once per boot and after observed Telecom restart; avoid duplicate additions.
- The user must be able to disable the recovery feature and restore previous ADB settings.

### Phase D — audio path and quality

Use the exact A54 iTell live-log profile as an experimental target. The current patch implements the first two items as guarded Samsung defaults: Samsung capture prefers VOICE_DOWNLINK, and Android 14+ tries CALL_ASSISTANT/FLAG_CALL_REDIRECTION injection only when the telephony route can be verified. MODE_CALL_REDIRECT remains disabled on Samsung pending a controlled test:
- VOICE_DOWNLINK AudioRecord, 16 kHz mono, verify the telephony device ID dynamically.
- AudioTrack usage CALL_ASSISTANT with FLAG_CALL_REDIRECTION.
- MODE_CALL_REDIRECT only as a guarded experiment; restore the prior mode after the call.
- Do not copy iTell's call-volume or mic-mute changes without separate tests.
- Compare Android MediaCodec Opus against Tether Concentus at matched sample rate, frame duration and bitrate.
- Probe the optional native ALSA backend independently; the live log does not prove it was active.

## Shizuku status

Shizuku is not present in the inspected iTell APK and is not required for the primary SIMBridge design. It remains a possible fallback only if the independent ShellBinderProvider process cannot be kept alive on the A54. Do not add a Shizuku dependency unless device tests demonstrate a concrete need.

## Acceptance

- Wireless Debugging can be turned off after initial provisioning while SMS, contacts, call controls and two-way audio continue.
- The helper recovers from process death and, if enabled, after reboot without requiring Wi-Fi.
- Samsung Phone remains default and owns the in-call UI.
- Two-way audio is at least as clear as iTell on the same A54/iPhone/carrier.
- No permanent audio mode, microphone mute, call-volume or exposed ADB-port side effect remains after the call/session.
