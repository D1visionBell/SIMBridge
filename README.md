# SIMBridge

SIMBridge is an Android-to-iPhone SIM gateway. The physical SIM remains in the Android phone; the iPhone is the receiving interface. The primary source foundation is the pinned [EZcall](https://github.com/ehsatn/EZcall) project, with selected Tether capabilities used only where they fill a verified gap. iTell is the quality and behavior benchmark.

## Current development line

- Branch: `simbridge/tether-1.3.3-migration`
- Primary upstream: [EZcall](https://github.com/ehsatn/EZcall), pinned at `f7a772f01a055a6c599d4be10a68c88bfef6883c` in `upstream/ezcall`
- Supplemental upstream: [Tether](https://github.com/amirwmr/tether), pinned at `v1.3.3` in `upstream/tether`
- Product overlay: `patches/ezcall/apply-simbridge-ezcall.py`
- Architecture and licensing notes: [UPSTREAM_EZCALL.md](UPSTREAM_EZCALL.md), [UPSTREAM_TETHER.md](UPSTREAM_TETHER.md)
- Persian roadmap: [docs/EZCALL_EVALUATION_AND_SIMBRIDGE_ROADMAP_FA.md](docs/EZCALL_EVALUATION_AND_SIMBRIDGE_ROADMAP_FA.md)
- Sideloadly IPA guide: [docs/SIMBRIDGE_IPA_SIDELOADLY_FA.md](docs/SIMBRIDGE_IPA_SIDELOADLY_FA.md)

## Non-negotiable product requirements

1. Samsung Phone remains Android's default dialer. SIMBridge must not request `ROLE_DIALER`, publish `ACTION_DIAL`, or expose an `IN_CALL_SERVICE_UI` replacement.
2. Wireless debugging is allowed for initial user-approved provisioning. The paired phones use Bluetooth LE for daily operation.
3. SMS, contacts, call signaling and call audio must not depend on Wi-Fi.
4. Calls require real two-way PSTN audio, not signaling-only behavior.
5. The iPhone uses native CallKit UI. TestFlight is not the delivery path; CI should provide an unsigned IPA and SHA-256 manifest for Sideloadly.
6. Preserve upstream MIT notices and all third-party licenses.

## Build and validation

The workflow `.github/workflows/build-tether-baseline.yml` currently contains:
- EZcall upstream baseline Android/iOS validation
- SIMBridge Android APK build from the EZcall overlay
- SIMBridge unsigned iOS IPA build from the EZcall overlay
- Tether baseline and Call Companion experiments retained as supplemental references

The Android test APK is signed during CI with a temporary test key; the iOS IPA remains unsigned for Sideloadly. The intended artifacts are:
- `simbridge-android-apk`
- `simbridge-ios-unsigned-ipa`

Do not treat an artifact as release-ready until its workflow job has actually run and passed, the APK manifest has been checked for the no-default-dialer requirement, and the IPA identity/signature packaging has been verified.

## Important implementation caveats

- The pinned EZcall source documents Opus mono 48 kHz with 20 ms frames, AES-256-GCM audio packets, QR-authenticated pairing and BLE fallback.
- Its documentation says that after Android restarts, Wireless debugging must be enabled again and call audio restarted. Re-pairing with a new code is not described as necessary, but A54 behavior must be confirmed.
- The SIMBridge overlay removes EZcall's Android dialer role UI and optional Wi-Fi media path, declares Call Companion eligibility and attempts shell provisioning during initial Wireless debugging pairing. This is an implementation experiment until Android CI and physical A54 tests pass.
- The Telecom companion allowlist command is not a stable public Android SDK API. Its behavior after Telecom process restart and on Samsung Android 17 remains a device acceptance test.
- No current CI artifact is declared ready for two-phone testing until both new EZcall-based jobs pass and the actual APK/IPA are inspected.

## Development principles

- EZcall supplies the product structure, BLE protocol, pairing, sync, iOS receiver and initial audio implementation.
- Tether contributes selected call lifecycle and audio-route code where it is stronger. SIMBridge adapts its call tracking into a non-UI Telecom companion; that companion behavior is our overlay, not an upstream Tether feature.
- iTell is used as the comparative benchmark for audio quality, Bluetooth-only behavior, latency, recovery and user experience; do not copy undocumented behavior without evidence.
