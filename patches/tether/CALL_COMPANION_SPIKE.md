# Android Call Companion migration spike — API-verified model

Status: Android API model verified from current AOSP / Android documentation; Galaxy A54 runtime binding remains unverified.

## Correct Android role model

Android's current InCallService documentation explicitly describes a Call Companion role and directs apps to request the role name `android.app.role.CALL_COMPANION_APP`. The current public RoleManager reference does not expose a named Java constant for this role in all SDK revisions, so the experiment uses the documented role-name string with `RoleManager.isRoleAvailable()`, `createRequestRoleIntent()`, and `isRoleHeld()`.

Manifest requirements:
- Declare `android.permission.CALL_COMPANION_APP` (normal permission).
- Keep an exported `InCallService` protected by `android.permission.BIND_INCALL_SERVICE`.
- Do NOT declare `android.telecom.IN_CALL_SERVICE_UI`.
- Do NOT declare `android.telecom.IN_CALL_SERVICE_CAR_MODE_UI`.

The separate wearable-companion path documented by Android uses `MANAGE_ONGOING_CALLS` plus a `CompanionDeviceManager` association. That is an alternate route for wearable integrations, not the role-request flow being tested here. Do not assume the existing iPhone BLE pairing is a CompanionDeviceManager association.

Official references:
- https://developer.android.com/reference/android/telecom/InCallService (section “Becoming a Call Companion App”)
- https://developer.android.com/reference/android/app/role/RoleManager
- https://developer.android.com/reference/android/Manifest.permission#CALL_COMPANION_APP
- https://developer.android.com/reference/android/telecom/TelecomManager#hasManageOngoingCallsPermission()

## Tether 1.3.3 incompatibilities

The upstream Android app currently:
- Requests `RoleManager.ROLE_DIALER` in `ui/MainActivity.kt`.
- Declares ACTION_DIAL / tel intent filters for `DialerActivity`.
- Marks `TetherInCallService` with `android.telecom.IN_CALL_SERVICE_UI=true`, replacing the system in-call UI.
- Declares default-dialer call screening and missed-call integration.
- Opens its own on-device call screen for calls placed from the handset.

These conflict with SIMBridge's requirement that Samsung Phone remains default and owns the on-device call UI.

## Implemented isolated experiment

The CI patch script `patches/tether/apply-simbridge-companion.py` applies a separate build-time overlay to the pinned Tether 1.3.3 checkout:
- Requests the Call Companion role by the documented role string; it never requests ROLE_DIALER.
- Declares CALL_COMPANION_APP and removes IN_CALL_SERVICE_UI metadata.
- Removes system dialer intent filters and default-dialer-only screening/missed-call components.
- Keeps the local dial pad as an internal-only app screen.
- Stops launching Tether's replacement in-call screen; Samsung Phone retains the handset UI.
- Uses a distinct Android application ID suffix so the experiment does not overwrite upstream Tether.

The baseline Tether build remains a separate CI job and is not modified.

## What this role does and does not prove

A successful Call Companion role grant should make Telecom bind the companion InCallService for active calls and permit call-state observation/control. It does **not** by itself grant privileged PSTN call audio capture/injection. Audio must be validated independently.

Tether's audio helper is launched through `adb shell app_process` and remains in adbd's cgroup; upstream source documents that it can die when adbd stops. A one-time pairing flow is not proof that the helper survives disabling Wireless Debugging, Developer Options, process death or reboot.

## A54 acceptance tests

1. Samsung Phone remains the `ROLE_DIALER` holder before, during and after testing.
2. SIMBridge obtains only `android.app.role.CALL_COMPANION_APP`.
3. Android's Phone UI remains in control of carrier calls.
4. Telecom binds the companion `InCallService` for incoming and outgoing calls.
5. Answer, reject and hang-up commands work from the iPhone without taking over Samsung's in-call UI.
6. Actual two-way call audio is audible in both directions.
7. BLE SMS and contacts continue with Wi-Fi disabled.
8. Test Wireless Debugging off, Developer Options off, process death and reboot independently; do not claim persistence until observed on device.
