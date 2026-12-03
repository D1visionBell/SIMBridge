# Call Companion migration spike — Tether 1.3.3

Status: source review complete; runtime behavior on the Galaxy A54 is not yet verified.

## Why this is the first code change

The pinned Tether 1.3.3 baseline builds, but its Android manifest and onboarding flow are explicitly for the default dialer:

- `DialerActivity` handles `ACTION_DIAL` and `tel:` intents.
- `TetherInCallService` declares `android.telecom.IN_CALL_SERVICE_UI=true`, which is the replacement in-call UI declaration.
- `MainActivity` requests `RoleManager.ROLE_DIALER`.
- The app includes the default-dialer screening and missed-call integration.

This conflicts with the SIMBridge requirement that Samsung Phone remains the default dialer. Do not install the unmodified baseline as a SIMBridge test build.

## Android's separate Call Companion path

Android exposes a distinct `CALL_COMPANION_APP` role. The platform documentation describes it as a service that exposes call information to another display surface and can be selected alongside the default phone app. The manifest requirements for this mode differ from default dialer mode:

- Declare `android.permission.CALL_COMPANION_APP`.
- Keep an `InCallService` protected by `android.permission.BIND_INCALL_SERVICE`.
- Do not declare `android.telecom.IN_CALL_SERVICE_UI`.
- Do not declare `android.telecom.IN_CALL_SERVICE_CAR_MODE_UI`.
- Request the Call Companion role, not `ROLE_DIALER`.

References:
- https://developer.android.com/reference/android/Manifest.permission#CALL_COMPANION_APP
- https://android.googlesource.com/platform/frameworks/base/+/3fdbf46ac172de22670d7faa824c2fcda19168ec/telecomm/java/android/telecom/InCallService.java
- https://developer.android.com/reference/android/telecom/InCallService

The Android documentation says a Call Companion can observe and control system calls. That does not by itself prove that it receives privileged PSTN call audio or can inject microphone audio. Audio capture/injection remains a separate capability that must be validated on the A54.

## Safe migration sequence

1. Preserve the current Tether baseline and its build workflow.
2. Create a separate experimental manifest/source flavor for Call Companion; do not remove the known-good default-dialer path yet.
3. In the experimental flavor, remove the dialer intent filters and default-dialer UI metadata, add the Call Companion permission, and request only the Call Companion role.
4. Retain the existing `InCallService` call registry/actions initially, but verify whether the Telecom framework binds it after the role is granted.
5. On the A54, record before and after:
   - `RoleManager.ROLE_DIALER` holder (must remain Samsung Phone).
   - `ROLE_CALL_COMPANION_APP` holder (SIMBridge).
   - incoming/outgoing call callbacks and answer/reject/disconnect results.
6. Only after Companion call signaling works, test the existing Shell audio helper during a real PSTN call. Confirm downlink capture and uplink injection independently.
7. Test the helper lifecycle with Wi-Fi off, Wireless Debugging off, Developer Options off, process death, and reboot. Do not infer persistence from a successful initial pairing.
8. Keep BLE SMS, contacts, and Opus transport unchanged while the call-control experiment is isolated.

## Explicit non-goals for this spike

- No request to change the default dialer.
- No changes to the user's Samsung Phone role.
- No claim that Call Companion alone grants call-audio interception.
- No claim that ADB pairing once makes a Shell process survive adbd shutdown or reboot.
- No deletion of Tether's existing dialer path until the experimental flavor passes device tests.

## Acceptance criteria

- Samsung Phone remains the `ROLE_DIALER` holder before, during, and after testing.
- SIMBridge appears only as a Call Companion.
- Telecom binds the companion `InCallService` for real carrier calls.
- Answer, reject, and hang-up commands work without taking over Samsung's in-call UI.
- Actual two-way call audio works on the A54; UI state or codec counters alone are insufficient.
- SMS and contacts continue to work over BLE with Wi-Fi disabled.
