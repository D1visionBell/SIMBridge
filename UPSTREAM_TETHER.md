# Tether supplemental source reference

EZcall is the primary implementation foundation for SIMBridge. Tether is retained only as a secondary source reference for capabilities that are absent from EZcall or conflict with SIMBridge's product requirements.

- Upstream repository: https://github.com/amirwmr/tether
- Upstream release line: v1.3.3
- Pinned submodule commit: `d1f97d3fc73b1910890a1073060bf06e0a85a5e8`
- Submodule path: `upstream/tether`
- License: MIT (see `upstream/tether/LICENSE`)

Primary source:
- EZcall repository: https://github.com/ehsatn/EZcall
- Pinned commit: `f7a772f01a055a6c599d4be10a68c88bfef6883c`
- Submodule path: `upstream/ezcall`

## Selected Tether contributions

1. Non-UI Android Call Companion design and provisioning experiments.
2. Shell helper lifecycle, reconnect and recovery research.
3. Samsung-specific audio route experiments and quality diagnostics.
4. Supplementary regression tests where EZcall lacks equivalent coverage.

Tether's application UI and its default-dialer flow are not adopted. Any source copied or adapted from Tether must retain its applicable MIT notices.

## Product requirements

1. SIM remains in Samsung A54; iPhone is the primary client UI.
2. Samsung Phone remains Android Default Dialer; SIMBridge never requests or changes `ROLE_DIALER`.
3. Wireless Debugging is permitted only for explicit initial provisioning. Daily phone-to-phone transport and call media use BLE.
4. Wi-Fi is not a runtime transport requirement. The optional EZcall LAN media path is disabled in the SIMBridge overlay.
5. True two-way SIM call audio is mandatory; call signaling or CallKit alone is not sufficient.
6. No Root or Apps and ADB requirement.
7. iOS delivery is an unsigned IPA for Sideloadly; TestFlight is not part of this plan.

## Important implementation boundary

A one-time ADB pairing does not itself make a shell helper persistent. Persistence across Developer Options off, Wireless Debugging off, adbd restart, process death, Telecom restart and device reboot must be tested separately.

The Tether-inspired Telecom command `cmd telecom add-or-remove-call-companion-app` is a shell/test override, not a public stable app API. Its allowlist may be lost when Telecom restarts. It is an experiment until validated on the Samsung A54 and replaced with a supported approach if necessary.

No APK or IPA is release-ready until package/bundle identity, permissions, protocol compatibility, audio behavior, signing and physical-device acceptance have passed.
