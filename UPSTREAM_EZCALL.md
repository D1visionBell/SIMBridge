# SIMBridge foundation: EZcall

SIMBridge now uses the upstream [ehsatn/EZcall](https://github.com/ehsatn/EZcall) source as its primary product foundation.

- Pinned upstream commit: `f7a772f01a055a6c599d4be10a68c88bfef6883c` (2026-12-04)
- Submodule path: `upstream/ezcall`
- License: MIT. Preserve the upstream LICENSE, copyright notices, and third-party notices when adapting or redistributing source.
- The previous Tether submodule remains at `upstream/tether` as a secondary source for features that EZcall does not provide or that need a different implementation.

## Source-supported capabilities in the pinned EZcall tree

The checked-in source and its documentation describe:

- Android Sender and Android Receiver plus an iOS receiver.
- BLE GATT pairing and everyday relay, QR enrollment, reconnect, encrypted protocol frames, shared Kotlin/Swift test vectors.
- SMS send/receive, contact sync, call state/control, SIM selection and multi-receiver pairing.
- Opus audio at 48 kHz mono with 20 ms frames, encrypted per-call audio packets and a Bluetooth audio fallback.
- iOS CallKit, local call UI, Recents, Contacts, Keypad, Messages, widgets, Siri shortcuts and Live Activity-related code.
- A Wireless debugging pairing flow, USB, Shizuku and root-based audio setup options.

The protocol's documented AES-GCM packet format, nonce direction separation, sequence checks, QR-authenticated handshake and test vectors are retained as the baseline unless a security review finds a concrete reason to change them.

## SIMBridge product constraints (overrides to upstream defaults)

1. Android Samsung Phone remains the default dialer. SIMBridge must not request `ROLE_DIALER`, publish `ACTION_DIAL`, or expose an `IN_CALL_SERVICE_UI` replacement.
2. Keep the iPhone app as a native receiver with CallKit. Do not require TestFlight; deliver an unsigned IPA artifact for the user's Sideloadly signing/install workflow.
3. Wireless debugging is allowed for initial, user-approved provisioning. Daily phone-to-phone transport remains BLE; Wi-Fi must not be required for SMS, contacts, signaling or audio.
4. The pinned EZcall Android Sender originally declared a dialer UI InCallService and a DIAL activity alias, and its MainActivity offered a dialer-role request. The current overlay script removes those declarations and the role-request UI, changes the service to a non-UI companion, and provisions the Telecom allowlist during Wireless debugging setup. This overlay is not yet build- or device-validated; do not treat it as proven until CI executes and A54 tests pass.
5. The pinned EZcall audio guide states that after an Android restart the user must enable Wireless debugging and restart call audio. Therefore "one-time setup" must not be described as "survives reboot without any action" until A54 tests prove it. The user's accepted requirement is one-time initial pairing/provisioning, not a persistent Wi-Fi transport.
6. Do not enable EZcall's optional iPhone default calling/messaging entitlements unless the user explicitly requests those iOS roles. Native CallKit functionality should remain.

## Integration strategy

- EZcall is the source of truth for product structure, BLE protocol, pairing, data sync, iOS UX, call/audio implementation and its shared tests.
- Tether is supplemental. Reuse its non-UI Call Companion work, Android Telecom lifecycle handling, iOS CarPlay integration and any other capability that is demonstrably absent or weaker in the pinned EZcall tree.
- iTell is the quality benchmark, not a source to copy blindly. Compare connection recovery, call setup latency, audio continuity, echo/noise, duplex behavior, Bluetooth-only operation and UX on the same A54/iPhone setup.
- Keep upstream code isolated behind documented SIMBridge overlays. Preserve upstream notices and test vectors.

## Required implementation gates

### Gate A — establish upstream baseline
Build EZcall Android Sender/Receiver and iOS app from the pinned submodule in CI. Run the upstream unit/protocol checks. Do not publish these unmodified builds as SIMBridge.

### Gate B — Android call architecture
Replace EZcall's dialer-role InCallService/UI path with the Tether-derived non-UI Call Companion approach. Verify Samsung Phone remains default before and after install, provisioning, calls, app updates and reboot. The shell AppOp/Telecom allowlist must be reconciled safely and its behavior after Telecom process restart must be tested.

### Gate C — BLE-only real call audio
Retain EZcall's 48 kHz Opus baseline and authenticated packet format initially. Remove any requirement for local Wi-Fi audio routing in SIMBridge's default mode. Validate both directions on physical A54/iPhone with Wi-Fi off, including incoming and outgoing PSTN calls, audio route changes, mute, disconnect and reconnect. Only change codec parameters after controlled A/B measurements against iTell.

### Gate D — iOS and release
Apply SIMBridge branding and bundle identifiers while preserving required extensions only when they are part of the selected build. Produce a valid unsigned IPA with SHA-256 manifest for Sideloadly. Build Android APKs with SIMBridge application IDs and no default-dialer declarations.

## Acceptance matrix

| Area | Acceptance |
| --- | --- |
| Android default Phone | Remains Samsung Phone; SIMBridge never requests dialer role |
| Initial setup | One user-approved Wireless debugging pairing/provisioning |
| Daily link | BLE only; no Wi-Fi dependency |
| SMS and contacts | Send/receive, incremental sync, deletion and recovery |
| Calls | Incoming/outgoing, answer/reject/hang-up, correct SIM |
| Audio | Real bidirectional PSTN audio over BLE, both directions audible |
| iOS | CallKit controls, Recents, contacts, messages and reconnect |
| Stability | Lock screen, background, Bluetooth toggle, process death, reboot |
| Quality | A/B against iTell with packet loss, latency, jitter and subjective speech quality |
| Delivery | Android APK(s) and unsigned SIMBridge IPA with checksums |

## Attribution

EZcall source is MIT-licensed. Tether source remains governed by its own upstream license and notices. Maintain both attributions and review third-party licenses before any public redistribution.
