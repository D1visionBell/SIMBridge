# Supplemental source: Tether 1.3.3

Tether is **not** the primary SIMBridge foundation anymore. The primary foundation is pinned EZcall, documented in [UPSTREAM_EZCALL.md](UPSTREAM_EZCALL.md).

- Supplemental repository: https://github.com/amirwmr/tether
- Pinned ref: `v1.3.3`
- Submodule path: `upstream/tether`
- License: MIT (retain upstream license and notices).

## What we may reuse from Tether

Review and selectively integrate only features that are absent or need a different implementation in EZcall:

1. Tether's Android InCallService/CallRegistry lifecycle and call-state handling, which SIMBridge has experimented with adapting into a non-UI Call Companion. The non-UI companion behavior is our overlay, not an upstream Tether feature.
2. Telecom companion eligibility and AppOps reconciliation, including recovery after Telecom process restart.
3. iOS CarPlay integration and call audio route handling where compatible with EZcall.
4. Any tested call lifecycle, audio diagnostics or reliability improvements that outperform the EZcall implementation.

Do not replace EZcall's BLE protocol, pairing, sync or iOS app wholesale with Tether. Do not copy a Tether feature until its API/permission requirements and Android 17 Samsung behavior are verified.

## SIMBridge constraints

- Never request Android `ROLE_DIALER`.
- Never expose an Android `ACTION_DIAL` activity or `IN_CALL_SERVICE_UI` replacement.
- Wireless Debugging may be used for one-time, user-approved provisioning.
- Runtime phone-to-phone transport remains BLE; Wi-Fi must not be required for audio.
- Preserve upstream notices and test licenses independently.

The Tether submodule is retained as a technical reference and source of selected patches, not as the product base.
