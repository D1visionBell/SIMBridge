# Upstream base: Tether 1.3.3

SIMBridge's new development line is based on the upstream source release
[amirwmr/tether v1.3.3](https://github.com/amirwmr/tether/tree/v1.3.3).

- Upstream repository: https://github.com/amirwmr/tether
- Pinned ref: `v1.3.3`
- Upstream license: MIT (see upstream `LICENSE`)
- Upstream source is checked out by the baseline workflow; it is not copied into
  this repository yet.
- Do not remove upstream copyright/license notices when source files are
  imported or modified.
- Review licenses of bundled libraries and assets independently before
  redistribution.

The migration branch deliberately keeps the previous SIMBridge implementation
on `main`. All Tether-based work is isolated on
`simbridge/tether-1.3.3-migration` until the new Android and iOS builds pass
the device acceptance tests.

## Product requirements

1. Preserve Tether's existing SMS, contacts, call UI, CallKit, Bluetooth LE,
   Opus audio and CarPlay-related iOS integration where technically possible.
2. Do not request or hold Android's `ROLE_DIALER`; Samsung Phone remains the
   default dialer.
3. Use a one-time, user-approved provisioning flow for the Android call
   companion and shell audio helper, then operate over Bluetooth at runtime.
4. Keep phone-to-phone data and audio on Bluetooth; Wi-Fi must not be a
   runtime transport requirement.
5. Keep the existing Tether pairing/encryption model unless a documented
   security review requires a change.

## Important implementation boundary

A one-time ADB pairing does not itself make the shell helper persistent.
Persistence across turning Developer Options off, Wireless debugging off,
process death, and device reboot must be tested separately. The A54's
Samsung-specific `adbd` restart behavior is a known risk.

No release APK or IPA should be labelled SIMBridge until the package/bundle
identity, branding, update/signing configuration, permissions, and protocol
compatibility have been deliberately migrated.
