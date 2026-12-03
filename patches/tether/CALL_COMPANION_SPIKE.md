# Android Call Companion migration spike — corrected API model

Status: source review and Android API documentation review complete; Galaxy A54 runtime validation remains pending.

## Critical correction

The Android platform does **not** expose a public `RoleManager.ROLE_CALL_COMPANION_APP` constant in the current RoleManager API. Do not implement or request such a role. The earlier draft incorrectly described Call Companion as a RoleManager role; this revision supersedes that wording.

Android documents third-party companion access to `InCallService` for wearable devices as:

1. Declare `android.permission.MANAGE_ONGOING_CALLS`.
2. Associate the app with a physical companion device using `CompanionDeviceManager`.
3. Implement an `InCallService` protected by `android.permission.BIND_INCALL_SERVICE`.

Android also defines `android.permission.CALL_COMPANION_APP` as normal permission eligibility for an app implementing `InCallService`; it is not itself a RoleManager role and does not, by itself, prove that Telecom will bind the service.

Official references:
- https://developer.android.com/reference/android/telecom/InCallService (section “Access to InCallService for Wearable Devices”)
- https://developer.android.com/reference/android/Manifest.permission#MANAGE_ONGOING_CALLS
- https://developer.android.com/reference/android/Manifest.permission#CALL_COMPANION_APP
- https://developer.android.com/reference/android/companion/CompanionDeviceManager

## Tether 1.3.3 incompatibilities

The upstream Android app currently:
- Requests `RoleManager.ROLE_DIALER` in `ui/MainActivity.kt`.
- Declares ACTION_DIAL / tel intent filters for `DialerActivity`.
- Marks `TetherInCallService` with `android.telecom.IN_CALL_SERVICE_UI=true`, replacing the system in-call UI.
- Declares default-dialer call screening and missed-call integration.

These must not ship in the SIMBridge companion experiment because Samsung Phone must remain the default dialer and own the in-call UI.

## Safe experimental plan

1. Preserve the upstream Tether 1.3.3 baseline build unchanged.
2. Build a separately identified SIMBridge companion experiment; never reuse the baseline package identity.
3. Remove ACTION_DIAL / tel intent filters, default-dialer setup prompts, screening service and default-dialer-only metadata from the experiment.
4. Keep an exported `InCallService` protected by `BIND_INCALL_SERVICE`, without `IN_CALL_SERVICE_UI` or car-mode UI metadata, so it does not claim the system in-call UI.
5. Investigate the supported `MANAGE_ONGOING_CALLS` + `CompanionDeviceManager` association flow. Do not assume the existing iPhone BLE pairing record is automatically a CDM association.
6. Treat `CALL_COMPANION_APP` as an eligibility permission, not as a role or an audio privilege.
7. Verify on the A54 that Samsung Phone remains `ROLE_DIALER`, the companion association is present, and Telecom actually binds the companion `InCallService`.
8. Only after binding and call-control behavior are verified, test the audio helper during incoming and outgoing carrier calls.

## Audio and provisioning caveats

- Call Companion access to call state/control does not by itself grant PSTN call audio capture or injection.
- Tether's helper is launched through `adb shell app_process` and remains in adbd's cgroup; upstream source documents that it can die when adbd stops. A one-time pairing flow is not proof that the helper survives disabling Wireless Debugging, Developer Options, process death or reboot.
- Keep the A54 audio capture/injection experiment separate from the Call Companion binding experiment.

## Acceptance criteria

- Samsung Phone remains the Android `ROLE_DIALER` holder before, during and after testing.
- SIMBridge never requests `ROLE_DIALER`.
- Android's own Phone UI remains in control of the carrier call.
- Telecom binds the companion `InCallService` through a documented and user-approved companion access path.
- Answer, reject and hang-up commands work without taking over Samsung's in-call UI.
- Actual two-way call audio is audible in both directions; call state and codec counters are insufficient.
- BLE SMS and contacts continue to work with Wi-Fi disabled.
- Wireless Debugging / Developer Options shutdown and reboot persistence are tested separately; no unsupported persistence claim is made.
