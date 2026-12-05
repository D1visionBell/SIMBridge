# SIMBridge — development record and EZcall integration plan

Date: 2026-12-05
Working branch: `simbridge/tether-1.3.3-migration`
Repository: https://github.com/D1visionBell/SIMBridge
Current branch head inspected: `dc934c76109d51f9ab2c65d199a9d5a8c5b93fc1`
Reference project: https://github.com/ehsatn/EZcall (user supplied `EZcall-main.zip`; archive inspected locally)

> This is the durable hand-off record of the SIMBridge work, observed test results, open risks, and the agreed direction. A CI artifact or compile success is not a claim of working PSTN audio on a physical Samsung.

## 1. Product requirements — do not regress

- SIM remains physically installed in the Samsung Android phone; iPhone is the remote UI.
- Samsung Phone remains the Android default dialer and owns the handset in-call UI. SIMBridge must not request `ROLE_DIALER`, replace the dialer, expose a default `ACTION_DIAL` handler, or show a competing in-call UI.
- Bluetooth LE is the normal connection for pairing, SMS, contacts, call events and controls.
- No Wi-Fi dependency for daily operation.
- No persistent Wireless Debugging/ADB requirement, no Root requirement, and no mandatory Shizuku/“Apps and ADB” requirement.
- Actual two-way PSTN call audio is mandatory: Android downlink to iPhone speaker and iPhone microphone uplink to the far end. Call signalling or buttons alone are insufficient.
- Preserve SMS send/receive, contacts, call history/events, encrypted commands, answer/reject/end, reconnect/recovery and native iOS CallKit.
- Verify dual-SIM selection on Samsung A54, and later A53 compatibility.
- Audio quality must be compared on the same carrier/devices against iTell; CarPlay/headset routing and background/locked operation must be tested, not assumed.
- User's target test devices: Samsung A54 SM-A546E/DS, Android 17 / SDK 37, dual Irancell SIM; iPhone iOS 27.x. Development is Windows-first with GitHub Actions and Sideloadly; macOS CI builds iOS.

## 2. Original SIMBridge progress before Tether migration

- Android gateway package used `com.simbridge.gateway`; iOS target/project was `SimBridge` under `ios-client`.
- Wi-Fi/WebSocket transport initially worked; connection/authentication issue fixed in 0.1.7.
- BLE transport was added; SMS send/receive was verified by the user without hotspot/Wi-Fi.
- Contacts sync initially crashed Android; that issue was fixed and contacts sync subsequently worked.
- Call UI/control path progressed to showing calls and accepting an answer command, but bidirectional audio was not complete.
- User later reported that iTell achieved two-way call audio over Bluetooth while Wi-Fi was off, with no persistent Wireless Debugging, no Root/“Apps and ADB”, and without replacing Samsung Phone as default.
- SIMBridge 0.1.21 was the target for a BLE audio channel while preserving SMS and contacts. This version was not certified as complete.

## 3. Tether migration branch — work recorded

The current migration branch uses upstream Tether v1.3.3 pinned as a git submodule at `upstream/tether`; SIMBridge-specific overlays live in `patches/tether/`. The default `main` branch was not changed by this migration work.

Important branch files:
- `.github/workflows/build-tether-baseline.yml`
- `patches/tether/apply-simbridge-companion.py`
- `patches/tether/apply-simbridge-ios.py`
- `patches/tether/CALL_COMPANION_SPIKE.md`
- `patches/tether/AUDIO_QUALITY_PARITY.md`
- `patches/tether/ITELL_AUDIO_EVIDENCE.md`
- `patches/tether/ITELL_1_7_52_REVERSE_ENGINEERING.md`
- `patches/tether/PRIVILEGED_AUDIO_AND_SHIZUKU_PLAN.md`
- `UPSTREAM_TETHER.md`
- `docs/SIMBRIDGE_TETHER_MIGRATION_FA.md`

The overlay experiments:
- Remove Tether's default-dialer onboarding/RoleManager request, dialer entry point, call-screen UI metadata, screening service and competing call UI from the SIMBridge experiment.
- Add the Android `CALL_COMPANION_APP` eligibility permission and a non-UI InCallService path.
- Keep `MANAGE_ONGOING_CALLS` out of the manifest; it is a shell-granted app-op, not an ordinary runtime permission.
- Experiment with Telecom's `cmd telecom add-or-remove-call-companion-app` registration and app-op provisioning.
- Harden helper token delivery by passing it in the process environment rather than command-line arguments.
- Add experiments for local ADB/TCP recovery and safer restoration of previous ADB settings; these are security-sensitive and must remain opt-in.
- iOS overlay builds a SIMBridge-branded iOS CallKit/BLE experiment with bundle ID `com.simbridge.ios`.

Recent commits on the migration branch include:
- `8f6c138` initial branch/docs/workflow
- `2c11835` Call Companion spike documentation
- `8048ed8` iTell audio evidence
- `7b5f42b` corrected Call Companion API assumptions
- `c60ddbe` lifecycle clarification
- `21b38fa` app-op-only model documentation
- `4ee57d0` removed invalid manifest assertion
- `8c7fdad` companion permission model alignment
- `4a167a2` keep MANAGE_ONGOING_CALLS as shell app-op only

## 4. iTell reference findings already recorded

The project notes describe static inspection of iTell 1.7.52 and a separately saved A54 live-call log. The key findings are:
- iTell uses `CALL_COMPANION_APP`, a non-UI InCallService and a shell-side Binder/provider architecture; it does not rely on a default-dialer role.
- A shell UID process is started with `app_process`; the app-side provider is protected by `INTERACT_ACROSS_USERS_FULL`.
- Shell-side provisioning sets `MANAGE_ONGOING_CALLS` app-op and registers the package with Telecom, guarded by boot identity.
- iTell's setup UI describes one-time Wireless Debugging provisioning and optional recovery after reboot. Therefore “doesn't ask again” does not prove that the initial privileged setup never used ADB.
- The A54 live-call evidence records VOICE_DOWNLINK capture at 16 kHz, CALL_ASSISTANT/CALL_REDIRECTION AudioTrack attributes and short queue buffering. The exact iTell APK version for that runtime log is not established.
- The exact Opus bitrate, frame duration, FEC, DTX, complexity and relationship between the UI's `koala` label and internal audio profile remain unknown.
- The optional native PCM/ALSA library exists in the inspected APK, but the saved live log does not prove that backend was active.
- SIMBridge must independently implement public Android/AOSP behavior; do not copy iTell code, binaries, secrets or proprietary protocol.

## 5. Tether audio lifecycle limitation

The current Tether audio helper is launched through `adb shell app_process` and remains in the adbd process/cgroup lifecycle. Stopping/restarting adbd can kill it. Wireless Debugging can be turned off after initial provisioning, but if the shell helper later dies, the app cannot necessarily restart it until an approved ADB transport is available. The user observed that Tether call audio needed Wi-Fi enabled, while iTell audio worked with Wi-Fi off.

A persistent shell Binder/provider lifecycle and a secure recovery strategy remain incomplete. The optional local TCP ADB idea may expose port 5555 beyond loopback and must not be enabled by default. Before any such recovery is accepted, verify bind interfaces, security implications, user consent, state restoration and behavior across reboot. No claim is made that the no-Wi-Fi/no-ADB requirement is solved.

## 6. CI state at this record

Latest inspected workflow run:
- Run ID: `47402107776`
- Commit: `dc934c76109d51f9ab2c65d199a9d5a8c5b93fc1`
- Result: overall failure.
- Android baseline APKs/tests: success.
- iOS baseline unsigned IPA and Swift package: success.
- SIMBridge iOS CallKit/BLE experiment IPA: success.
- SIMBridge Android Call Companion experiment: failure.

Exact Android failure:
- Kotlin compilation of `upstream/tether/android/app/src/main/java/app/tether/ui/Screen.kt` failed because references `Adb.disableTcpKeep`, `R.string.adb_tcp_disabled` and `R.string.adb_tcp_disable_failed` were unresolved.
- The overlay script updates translated string entries only when the nodes already exist; it did not create missing string resources. This is the current immediate CI defect to fix.
- Successful iOS CI output is an **unsigned experiment IPA**, not a TestFlight-uploadable signed build. The Android baseline and iOS build successes do not validate physical call audio.
- Previous experiment artifacts were generated in an earlier successful workflow, but are not release-ready and should not be treated as current binaries.

Workflow link: https://github.com/D1visionBell/SIMBridge/actions/runs/47402107776

### Follow-up after the CI defect fix

The missing-string-resource defect was fixed in commit `53679efd70236ff0f2a31c653521cd2eb01d4ac8`: the overlay now creates a missing Android string resource instead of silently skipping it. A retry of workflow run `47477626384` still reported all jobs failed immediately, but the GitHub job records contained no steps and the log download endpoint returned no log blob. This retry therefore did not provide evidence that the source build reached compilation. The fix is committed, but it remains unverified by a successful CI run; do not treat the APK/IPA as current release artifacts.

## 7. Review of user-supplied EZcall source archive

Archive: `EZcall-main.zip`; 719 entries. The supplied archive was inspected; this is a source review, not a claim that the project was built or run on the user's devices.

Notable architecture/features found:
- Android source includes `CallAudio.kt`, `CallAudioServer.kt`, `AudioBridge.kt`, `CallAudioRoute.kt`, `CallEchoFilter.kt`, `CallRecovery.kt`, `ReceiverCallOwner.kt`, `SenderInCallService.kt`, `SenderCallControls.kt`, `ShizukuAudioLauncher.kt`, `LocalAdb.kt`, `WirelessPairing.kt`, `UsbAudioAuthorization.kt`, contacts/SMS modules, pairing and stability tests.
- iOS source has a native app, CallKit integration, BLE relay, call-audio buffering, UI tests and checks for protocol/call routing.
- README documents BLE pairing and SMS/contacts; call audio can use direct root, Shizuku, USB ADB or Wireless Debugging. It describes Bluetooth as fallback when Wi-Fi/direct path is unavailable.
- The Android manifest in the supplied archive includes a `DIAL` activity alias and `IN_CALL_SERVICE_UI=true`, and the README discusses default SIM behavior. These are not acceptable as-is for SIMBridge; the migration must remove any default-dialer takeover and competing handset call UI.
- EZcall's own documented audio setup is not equivalent to the requested zero-persistent-ADB/no-Wi-Fi operation. Its setup alternatives and lifecycle must be assessed individually.
- EZcall's iOS README provides a TestFlight join link for EZcall itself; this does not add SIMBridge to TestFlight and does not grant SIMBridge access to EZcall's App Store Connect account.
- Reuse concepts and independently authored compatible code only where licenses permit. Preserve notices and check dependency licenses before copying source files. Do not copy app identity, signing assets, credentials, or proprietary services.

### Current public EZcall repository cross-check (2026-12-05)

After inspecting the uploaded ZIP, the live public `ehsatn/EZcall` main branch was also checked. Its current main commit at review time is `f7a772f01a055a6c599d4be10a68c88bfef6883c` (2026-12-04, “Release iPhone build 94 and Android AutoFill”). Its Persian README advertises Sender 0.1.56, Receiver 0.1.39 and the iPhone TestFlight invitation. The README explicitly says call audio setup is optional but requires connecting the Sender to Wi-Fi and pairing EZcall through Wireless debugging; after setup, audio is carried over Bluetooth. Therefore it is not accurate to say the audio setup has no ADB/Wi-Fi step at all. The daily audio transport can be BLE after provisioning. The live README also describes encrypted direct BLE operation, QR pairing, up to eight saved pairings, up to 100 SMS records and 5,000 contacts. Use this live commit as the current comparison reference, not only the uploaded ZIP.

## 8. Proposed SIMBridge architecture using EZcall as a technical reference

Keep SIMBridge as the product and its own repository. Do not make EZcall the upstream project or rename SIMBridge to EZcall.

Adopt after code-level review and tests:
1. BLE pairing, secure session/authentication and reliable event transport.
2. SMS inbox/outbox, receipts, contacts sync and call history.
3. Native iOS CallKit call UI and call controls.
4. Two-way call-audio pipeline with clear ownership, audio route recovery, echo handling, mute, Bluetooth/headset routing and metrics.
5. Audio quality test harness (test cue + loopback, queue P95/max, sequence gaps, codec/bitrate/frame settings) and repeatable A54/iPhone comparisons.
6. Telecom Companion integration without `ROLE_DIALER`, `ACTION_DIAL`, `IN_CALL_SERVICE_UI` or Samsung call UI replacement.
7. An independently implemented shell/Binder process lifecycle, with authentication, crash detection and recovery; ADB is setup/bootstrap only if the device requires it. Any optional post-reboot recovery must be explicit, secure and reversible.
8. Automated Android unit/instrumentation tests, iOS protocol/UI checks, shared wire fixtures and CI artifact provenance.
9. Explicit acceptance tests for Wi-Fi off, Wireless Debugging off after provisioning, no root, no Shizuku, locked/background iPhone, dual SIM, call answer/reject/end, incoming/outgoing two-way audio, handset isolation, Bluetooth disconnect/reconnect, CarPlay and Samsung A53 later.

Integration priority: use EZcall's tested UX/protocol/test patterns as reference; compare source modules individually against SIMBridge/Tether and choose the cleanest maintainable implementation. Avoid importing the whole app wholesale.

## 9. TestFlight — account and release constraints

- TestFlight distribution requires Apple Developer Program membership, which Apple lists at USD 99/year (local pricing may vary). A free Apple Account/Personal Team can build and install on personal devices with limitations, but it does not provide App Store Connect/TestFlight access.
- Before upload, create the SIMBridge app record in App Store Connect using the exact bundle identifier and register required capabilities/App Groups/notification settings.
- Build a signed Archive for Any iOS Device (arm64) using an App Store distribution signing team and a unique, incrementing build number.
- In Xcode Organizer choose Distribute App → TestFlight & App Store → Upload. Alternatively upload using Transporter.
- Wait for Apple processing and complete export-compliance/encryption questions and Test Information.
- Internal testing: create an Internal Testing group, add eligible App Store Connect team members (up to 100), attach a build and invite them.
- External testing: create an External Testing group, add a processed build, complete What to Test and beta review information, submit for TestFlight App Review; after approval invite by email or public link (up to 10,000).
- TestFlight builds are available for up to 90 days. TestFlight is not a way to upload an unsigned IPA from GitHub Actions or Sideloadly directly.
- Keep the existing free-account + Sideloadly route for local device testing until a paid team is available.

## 10. Definition of “ready for the user's two-phone test”

Do not ask the user to test an APK/IPA until:
- Android and iOS CI builds succeed from the same commit.
- Android manifest checks prove no dialer role, no ACTION_DIAL, no InCall UI metadata and no unintended permissions.
- Protocol and audio tests pass.
- A clear setup flow exists and does not claim unsupported no-ADB persistence.
- APK/IPA artifacts are verified and linked to their workflow run, with SHA-256 checksums.
- Known remaining hardware-only acceptance tests are listed honestly.
- The final test handoff includes installation instructions and an explicit test checklist for the A54 and iPhone.
