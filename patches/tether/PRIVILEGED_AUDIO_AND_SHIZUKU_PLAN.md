# Privileged call audio and persistent shell bridge — engineering plan

Status: AOSP Android 17 permission model reviewed; independent implementation not yet merged into the app. No GPL source code has been copied.

## Findings

AOSP Android 17 declares:
- `CALL_COMPANION_APP` as a normal permission. It makes an app implementing `InCallService` eligible to receive active-call state and control.
- `MANAGE_ONGOING_CALLS` as `signature|appop`; an ordinary app cannot grant itself this permission.
- `CALL_AUDIO_INTERCEPTION` as a hidden system permission protected by `signature|privileged|role`, intended for access to call uplink/downlink audio. A normal app cannot obtain it merely by declaring it.
- The shell UID (2000) has the privileged permissions needed for Android's call-audio interception APIs on AOSP. Tether's existing helper already uses shell UID for this reason.

A current Android 17 engineering write-up documents a working non-default-dialer companion path using three pieces:
1. Declare `CALL_COMPANION_APP`.
2. Have shell set the app-op `MANAGE_ONGOING_CALLS` to allow for the app package.
3. Have shell add the package to Telecom's companion-app allowlist with `cmd telecom add-or-remove-call-companion-app <package> 1`.

The Telecom override is in-memory and is lost on reboot or Telecom process restart. It must be reconciled idempotently at app startup and periodically. The exact command must be feature-detected and tested on the A54; it is not a public stable API.

## Why the current Tether helper is not enough

Tether 1.3.3 launches its shell audio helper through its own TLS ADB client and `adb shell app_process`. Its source comments and A54 observations show that adbd restarts can kill that helper; on Samsung, unplugging USB can restart adbd, and Wireless Debugging depends on Wi-Fi. This explains why the current helper can lose audio when Wi-Fi/debugging state changes.

## Candidate persistent bridge

Use a Shizuku UserService as the long-lived shell-UID process:
- Normal SIMBridge process: UI, BLE, SMS, contacts, CallKit, call state machine, Opus encoding/decoding.
- Shell UserService: narrowly scoped call-audio capture/injection, `appops` and Telecom companion reconciliation.
- IPC: authenticated Binder for control and a local socket/descriptor channel for PCM. Never expose a raw unauthenticated audio port.
- The UserService runs as UID 2000 and can use hidden APIs; its lifecycle is tied to Shizuku rather than directly to adbd's process group.
- Shizuku must be started through Wireless Debugging or one-time ADB and, per its documentation, must be started again after every reboot. Once running, the user can turn Wireless Debugging off; persistence until reboot and survival of Samsung-specific adbd restarts must be measured on the A54.

Do not state that this path is already implemented or proven on the A54. It is the next architecture spike. The exact iTell 1.7.52 implementation is still unknown; this plan is an independently researched fallback, not a claim about iTell.

## Audio implementation notes

- Start from the device's actual audio policy and framework, not generic Android assumptions.
- Verify that the A54 exposes telephony RX/TX routes and that both capture and injection APIs work while a real carrier call is active.
- Use the exact hidden audio attributes and call-redirection mode required by the A54 framework. A stream of PCM frames alone does not prove that the correct telephony route is connected.
- Keep microphone muting and local earpiece behavior explicit and reversible when the call ends or the privileged process dies.
- Preserve the existing Tether audio transport initially; only after the shell-side audio source is proven should Opus parameters or BLE framing be tuned against iTell.

## References

- AOSP Android 17 manifest: https://android.googlesource.com/platform/frameworks/base/+/android17-release/core/res/AndroidManifest.xml
- Android Telecom InCallController: https://android.googlesource.com/platform/packages/services/Telecomm/+/refs/heads/android15-qpr1-s3-release/src/com/android/server/telecom/InCallController.java
- Shizuku UserService developer guide: https://github.com/RikkaApps/Shizuku-API/blob/master/README.md
- Independent Android 17 implementation notes (used as architecture reference only): https://blog.sparktour.me/en/posts/2026/10/10/android-shizuku-cellular-sip-gateway/

## License boundary

Tether 1.3.3 remains the application base under its upstream license. The separate Voice SIP Agent implementation is GPL-2.0; this project uses only public Android/AOSP behavior and independently authored code/design notes, not its source files.
