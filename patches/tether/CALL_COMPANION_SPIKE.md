# Android Call Companion migration spike — verified against iTell 1.7.52

Status: iTell 1.7.52 static APK analysis completed; SIMBridge's build-time patch now implements the same non-default-dialer Telecom provisioning pattern. Galaxy A54 runtime binding remains unverified.

## Correct Android model

`CALL_COMPANION_APP` is a normal manifest permission, not a RoleManager role. Do not request `RoleManager.ROLE_DIALER`, and do not invent or request a `ROLE_CALL_COMPANION_APP` constant.

The verified iTell 1.7.52 manifest:
- Declares `android.permission.CALL_COMPANION_APP`.
- Declares an `InCallService` (`CompanionCalls`) protected by `android.permission.BIND_INCALL_SERVICE`.
- Does not declare `android.telecom.IN_CALL_SERVICE_UI`.
- Does not expose an ACTION_DIAL activity or request the default-dialer role.
- Declares a shell-facing `ContentProvider` protected by `INTERACT_ACROSS_USERS_FULL`.

Its shell-side `ensureCompanion(package, true)` method:
1. Reads `/proc/sys/kernel/random/boot_id` and avoids duplicate registration during the same boot.
2. Runs `appops set <package> MANAGE_ONGOING_CALLS allow`.
3. Runs `cmd telecom add-or-remove-call-companion-app <package> 1`.

SIMBridge's independent patch follows this documented behavior in Tether's existing ADB bootstrap. It does not copy iTell code.

## SIMBridge 1.3.3 overlay

`patches/tether/apply-simbridge-companion.py`:
- Declares `CALL_COMPANION_APP`.
- Removes the system ACTION_DIAL/tel entry point and default-dialer onboarding.
- Removes `IN_CALL_SERVICE_UI`, call-screen takeover, screening service and default-dialer-only missed-call receiver.
- Keeps `TetherInCallService` as a non-UI companion and retains internal app screens.
- Applies the MANAGE_ONGOING_CALLS app-op and Telecom companion allowlist once per boot from the existing shell ADB bootstrap.
- Gives the APK a distinct package suffix `.simbridge` and app label SIMBridge.
- Leaves the upstream baseline build unchanged.

The companion allowlist command is a hidden Telecom shell command rather than a stable public SDK API. It must be feature-tested on the A54. The app-op is repeated idempotently; the Telecom allowlist is guarded by boot ID to avoid duplicate entries.

## Audio and shell process are separate concerns

A companion InCallService grants call-state/control integration; it does not itself capture/inject PSTN audio. iTell 1.7.52 uses a separate shell-UID process for privileged audio access. See:
- `patches/tether/ITELL_1_7_52_REVERSE_ENGINEERING.md`
- `patches/tether/PRIVILEGED_AUDIO_AND_SHIZUKU_PLAN.md`
- `patches/tether/AUDIO_QUALITY_PARITY.md`

## A54 acceptance tests

1. Samsung Phone remains `ROLE_DIALER` before, during and after SIMBridge setup.
2. SIMBridge never requests `ROLE_DIALER` and never registers an ACTION_DIAL intent filter.
3. Telecom binds SIMBridge's non-UI InCallService on incoming and outgoing carrier calls.
4. Samsung Phone continues to own the handset in-call UI.
5. Answer, reject and hang-up commands work from the iPhone.
6. Actual two-way audio is audible in both directions.
7. BLE SMS and contacts continue with Wi-Fi disabled.
8. Test ADB/Wireless Debugging off, process death and reboot independently; no persistence claim is made before device validation.
