#!/usr/bin/env python3
"""Apply SIMBridge product policy to the pinned EZcall source tree.

This script is intentionally strict: it fails when upstream moves an anchor so
that a source update cannot silently reintroduce the Android default dialer UI.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path("upstream/ezcall")
PATCHES = Path(__file__).resolve().parents[2] / "patches/ezcall"
MANIFEST = ROOT / "android/app/src/main/AndroidManifest.xml"
MAIN = ROOT / "android/app/src/main/java/app/ezcall/android/MainActivity.kt"
INCALL = ROOT / "android/app/src/main/java/app/ezcall/android/SenderInCallService.kt"
PAIRING = ROOT / "android/app/src/main/java/app/ezcall/android/WirelessPairing.kt"
RELAY = ROOT / "android/app/src/main/java/app/ezcall/android/RelayService.kt"


def once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one source anchor, found {count}")
    return text.replace(old, new, 1)


# Android manifest: Samsung Phone remains the default dialer and owns call UI.
manifest = MANIFEST.read_text()
manifest, aliases = re.subn(
    r'\s*<activity-alias\s+android:name="\.SenderDialEntry".*?</activity-alias>',
    "",
    manifest,
    count=1,
    flags=re.S,
)
if aliases != 1:
    raise SystemExit(f"SenderDialEntry removal: expected one activity-alias, found {aliases}")

manifest, ui_meta = re.subn(
    r'\s*<meta-data\s+android:name="android\.telecom\.IN_CALL_SERVICE_UI"[^>]*/>',
    "",
    manifest,
    count=1,
)
if ui_meta != 1:
    raise SystemExit(f"IN_CALL_SERVICE_UI removal: expected one metadata element, found {ui_meta}")

manifest = once(
    manifest,
    '        <activity android:name=".SenderDialerActivity" android:exported="false" />',
    "",
    "remove Android replacement call activity",
)
manifest = once(
    manifest,
    '    <uses-permission android:name="android.permission.READ_CONTACTS" />',
    '    <uses-permission android:name="android.permission.CALL_COMPANION_APP" />\n'
    '    <uses-permission android:name="android.permission.READ_CONTACTS" />',
    "CALL_COMPANION_APP permission",
)
ET.fromstring(manifest)
if any(token in manifest for token in (
    "android.intent.action.DIAL", "IN_CALL_SERVICE_UI", "SenderDialerActivity"
)):
    raise SystemExit("Android manifest still exposes dialer or in-call UI")
MANIFEST.write_text(manifest)


# Remove the onboarding control that asks Android to make EZcall the default dialer.
main = MAIN.read_text()
main = once(
    main,
    '''    private val requestPhoneRole = registerForActivityResult(androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult()) {
        RelayState.refreshSharing?.invoke()
        renderSharing()
    }

''',
    "",
    "default dialer role activity result",
)
main = once(
    main,
    '''            if (!inGuide && RelayState.handsetAudioCallId != null) {
                panel.addView(outlineButton(getString(R.string.s_relay_open_call_audio)) {
                    if (RelayState.handsetAudioCallId != null) {
                        startActivity(Intent(this, SenderDialerActivity::class.java).setAction(SenderDialerActivity.SHOW_RELAY_CALL))
                    }
                }, space(top = 12))
            }
''',
    "",
    "remove Android-side replacement call screen entry",
)
main = once(
    main,
    '''        if (!inGuide && Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val roles = getSystemService(android.app.role.RoleManager::class.java)
            if (roles?.isRoleAvailable(android.app.role.RoleManager.ROLE_DIALER) == true) {
                val held = SenderInCallService.roleHeld(this)
                panel.addView(surfaceCard(settingsRow(R.drawable.ic_call, getString(R.string.s_native_calls),
                    getString(if (held) R.string.s_native_role_on else R.string.s_phone_app_optional)) {
                    if (held) startActivity(Intent(android.provider.Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS))
                    else requestPhoneRole.launch(roles.createRequestRoleIntent(android.app.role.RoleManager.ROLE_DIALER))
                }.view), space(top = 12))
                if (held) panel.addView(textButton(getString(R.string.s_native_open)) {
                    startActivity(Intent(this, SenderDialerActivity::class.java).setAction(Intent.ACTION_DIAL))
                }, space(top = 6))
            }
        }
''',
    "",
    "default dialer settings row",
)
if any(token in main for token in ("ROLE_DIALER", "requestPhoneRole", "SenderDialerActivity", "ACTION_DIAL")):
    raise SystemExit("MainActivity still contains a default-dialer request or replacement call UI")
MAIN.write_text(main)

MAIN.write_text(main)


# Keep the InCallService as a non-UI companion. Never launch a replacement call screen.
incall = INCALL.read_text().replace("import android.app.role.RoleManager\n", "")
incall = once(
    incall,
    '''    override fun onBringToForeground(showDialpad: Boolean) {
        startActivity(callScreen().putExtra(SHOW_DIALPAD, showDialpad))
    }
''',
    '''    // Samsung Phone owns the on-device in-call UI.
    override fun onBringToForeground(showDialpad: Boolean) { }
''',
    "non-UI onBringToForeground",
)
incall = once(
    incall,
    '        val open = PendingIntent.getActivity(this, 0, callScreen(), PendingIntent.FLAG_IMMUTABLE)',
    '''        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)''',
    "companion notification destination",
)
incall = once(
    incall,
    '''            .apply { if (ringing != null) setFullScreenIntent(open, true) }
''',
    "",
    "remove full-screen in-call UI",
)
incall = once(
    incall,
    '''    private fun callScreen() = Intent(this, SenderDialerActivity::class.java).setAction(SHOW_CALL)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)

''',
    "",
    "remove call screen launcher",
)
incall = once(
    incall,
    '''        fun roleHeld(context: Context) = Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q &&
            context.getSystemService(RoleManager::class.java)?.isRoleHeld(RoleManager.ROLE_DIALER) == true
''',
    '''        fun roleHeld(context: Context) = CallCompanionAccess.isEnabled(context)
''',
    "replace dialer role gate with companion eligibility",
)
if any(token in incall for token in ("ROLE_DIALER", "SenderDialerActivity", "setFullScreenIntent")):
    raise SystemExit("InCallService still contains default-dialer UI behavior")
INCALL.write_text(incall)


# Delete the now-unreachable replacement dialer activity source entirely.
DIALER_ACTIVITY = ROOT / "android/app/src/main/java/app/ezcall/android/SenderDialerActivity.kt"
if DIALER_ACTIVITY.exists():
    DIALER_ACTIVITY.unlink()

# Relay notification also opens the main app, never an Android-side call screen.
relay = RELAY.read_text()
relay = once(
    relay,
    '''        val target = if (control == null) {
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        } else {
            Intent(this, SenderDialerActivity::class.java).setAction(SenderDialerActivity.SHOW_RELAY_CALL)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        }
''',
    '''        // SIMBridge keeps Samsung Phone as the only on-device call UI.
        val target = Intent(this, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
''',
    "remove replacement call UI from relay notification",
)

# SIMBridge media is BLE-only. Keep the optional LAN audio path out of the active call route.
relay = once(
    relay,
    '''                    closeLanAudio()
                    if (audioRouteV2 && transport?.supportsLanAudio() == true) {
                        lanAudio = LanAudio.listen(this@RelayService, key, onAudio = { path, packet ->
                            val receivedAt = SystemClock.elapsedRealtime()
                            handler.post {
                                if (lanAudio === path && audioCommitted) callAudio?.receive(packet, receivedAt, wifi = true)
                            }
                        }, onFallback = { path, packet, expires ->
                            handler.post {
                                if (lanAudio === path && audioCommitted && !lanPcm) sendBluetoothAudio(packet, expires)
                            }
                        })
                    }
                    lanPcmNegotiated = lanPcm && lanAudio != null
''',
    '''                    closeLanAudio()
                    // SIMBridge uses the dedicated BLE Audio RX/TX characteristics for all call media.
                    lanPcmNegotiated = false
''',
    "disable Android LAN audio route",
)
relay = once(
    relay,
    '''                        .apply { if (lanPcmNegotiated) put(LanPcm.CAPABILITY, true) }
                        .apply { lanAudio?.offer(this) }
''',
    "",
    "remove LAN audio offer",
)
relay = once(
    relay,
    '''            lanPcm = audioRouteV2 && channel.supportsLanAudio() && channel.supportsLanPcm())''',
    '''            lanPcm = false)''',
    "force BLE PCM framing",
)
if any(token in relay for token in ("LanAudio.listen", "lanPcm = audioRouteV2", "SenderDialerActivity")):
    raise SystemExit("Android relay still enables LAN media or replacement call UI")
RELAY.write_text(relay)


# iOS media stays on the authenticated BLE audio characteristics.
IOS_RELAY = ROOT / "ios/ezcall/RelayController.swift"
ios = IOS_RELAY.read_text()
ios = once(
    ios,
    "        let lanPCM = session != nil && start.lan_pcm_10 == true",
    "        let lanPCM = false",
    "force iOS BLE media",
)
ios = once(
    ios,
    '''            if audioSession != nil, let hosts = start.lan_hosts, let port = start.lan_port {
                lanAudio = LanAudio(hosts: hosts, port: port, key: key, onAudio: { [weak self] packet in
                    guard let self, self.audioStreamID == streamID else { return }
                    self.receiveCallAudio(packet, over: .wifi)
                }, onFallback: { [weak self] packet, expires in
                    guard !lanPCM, let self, self.audioStreamID == streamID else { return }
                    self.queueBluetoothAudio(packet, readyAt: expires.advanced(by: .zero - CallAudio.microphoneBudget), expires: expires)
                }, onPCMPreferred: { [weak audio] preferred in
                    audio?.setLANPCMPreferred(lanPCM && preferred)
                })
            }
''',
    '''            // SIMBridge keeps call media on the authenticated BLE audio characteristics.
            lanAudio = nil
''',
    "disable iOS LAN media route",
)
if "let lanPCM = session != nil" in ios or "lanAudio = LanAudio(" in ios:
    raise SystemExit("iOS relay still enables LAN media")
IOS_RELAY.write_text(ios)


# Provision Call Companion once the user explicitly completes Wireless debugging pairing.
pairing = PAIRING.read_text()
pairing = once(
    pairing,
    '''                        preferences(context).edit().putBoolean("paired", true).apply()
                        notifications.notify(NOTICE_ID, notification(context,
''',
    '''                        preferences(context).edit().putBoolean("paired", true).apply()
                        runCatching { CallCompanionProvisioning.provision(context) }
                            .onSuccess { Log.i("SIMBridgeCompanion", it) }
                            .onFailure { Log.w("SIMBridgeCompanion", "Call Companion provisioning failed", it) }
                        notifications.notify(NOTICE_ID, notification(context,
''',
    "one-time companion provisioning after Wireless debugging pairing",
)
PAIRING.write_text(pairing)



# The earlier policy block already disables LAN media and verifies BLE-only routing.


# Add lightweight 5-second Opus transport counters for A54/iTell A-B testing.
CALL_AUDIO = ROOT / "android/app/src/main/java/app/ezcall/android/CallAudio.kt"
audio = CALL_AUDIO.read_text()
audio = once(audio, "import android.os.SystemClock\n",
    "import android.os.SystemClock\nimport android.util.Log\n", "CallAudio diagnostics Log import")
audio = once(
    audio,
    '''        val expiredUplink = AtomicInteger()
        var encoder: Opus.Encoder? = null''',
    '''        val expiredUplink = AtomicInteger()
        val txPackets = AtomicInteger()
        val rxPackets = AtomicInteger()
        val rxInjected = AtomicInteger()
        val encodeErrors = AtomicInteger()
        val decodeErrors = AtomicInteger()
        val authFailures = AtomicInteger()
        val invalidPackets = AtomicInteger()
        val writeErrors = AtomicInteger()
        @Volatile var lastStatsAt = SystemClock.elapsedRealtime()
        var encoder: Opus.Encoder? = null''',
    "CallAudio per-stream counters",
)
audio = once(
    audio,
    "    fun connect(launch: Boolean) = post { ensureLink(launch) }",
    '''    private fun maybeReport(current: Stream) {
        val now = SystemClock.elapsedRealtime()
        synchronized(current) {
            if (now - current.lastStatsAt < 5_000L) return
            current.lastStatsAt = now
            Log.i("SimBridgeAudio",
                "audio 5s [opus] tx=${current.txPackets.get()} rx=${current.rxPackets.get()} " +
                    "injected=${current.rxInjected.get()} encErr=${current.encodeErrors.get()} " +
                    "decErr=${current.decodeErrors.get()} authErr=${current.authFailures.get()} " +
                    "invalid=${current.invalidPackets.get()} expired=${current.expiredUplink.get()} " +
                    "writeErr=${current.writeErrors.get()}")
        }
    }

    fun connect(launch: Boolean) = post { ensureLink(launch) }''',
    "CallAudio 5-second stats reporter",
)
audio = once(
    audio,
    '''        val raw = wifi && current.lanPcm
        if (raw && packet.size != LanPcm.PACKET_BYTES) return
        synchronized(current.seal) {
            val payload = current.seal.open(packet) ?: return
            val number = Wire.AudioSeal.sequence(packet)
            current.uplink.record(number)
            decoding.execute { decode(current, readiness, payload, receivedAt, number, raw) }
        }''',
    '''        val raw = wifi && current.lanPcm
        if (raw && packet.size != LanPcm.PACKET_BYTES) {
            current.invalidPackets.incrementAndGet()
            maybeReport(current)
            return
        }
        synchronized(current.seal) {
            val payload = current.seal.open(packet)
            if (payload == null) {
                current.authFailures.incrementAndGet()
                maybeReport(current)
                return
            }
            current.rxPackets.incrementAndGet()
            val number = Wire.AudioSeal.sequence(packet)
            current.uplink.record(number)
            decoding.execute { decode(current, readiness, payload, receivedAt, number, raw) }
        }
        maybeReport(current)''',
    "CallAudio receive counters",
)
audio = once(
    audio,
    "        if (current.uplinkExpired(receivedAt)) return\n",
    "        if (current.uplinkExpired(receivedAt)) {\n            maybeReport(current)\n            return\n        }\n",
    "CallAudio expired packet diagnostics",
)
audio = once(
    audio,
    '''                val frames = runCatching { current.encoder?.encode(frame) }.getOrNull() ?: return
                current.downlink.pack(frames)''',
    '''                val frames = runCatching { current.encoder?.encode(frame) }.getOrNull() ?: run {
                    current.encodeErrors.incrementAndGet()
                    maybeReport(current)
                    return
                }
                current.downlink.pack(frames)''',
    "CallAudio Opus encode errors",
)
audio = once(
    audio,
    '''        for (packet in packets) events.onAudioPacket(current.attempt, readiness, current.seal.seal(packet), raw)''',
    '''        for (packet in packets) {
            events.onAudioPacket(current.attempt, readiness, current.seal.seal(packet), raw)
            current.txPackets.incrementAndGet()
            maybeReport(current)
        }''',
    "CallAudio transmitted packet counters",
)
audio = once(
    audio,
    '''            else {
                current.receivedHalves.clear()
                runCatching { current.decoder?.decode(payload) }.getOrNull()
            }
        } ?: return
        val output = link?.output ?: return
        synchronized(output) {
            if (stream === current && current.activeReadiness == readiness && !current.uplinkExpired(receivedAt)) {
                runCatching { AudioBridge.write(output, AudioBridge.PCM, AudioBridge.tagged(readiness, pcm)) }
            }
        }''',
    '''            else {
                current.receivedHalves.clear()
                runCatching { current.decoder?.decode(payload) }.getOrNull().also {
                    if (it == null) current.decodeErrors.incrementAndGet()
                }
            }
        } ?: run {
            maybeReport(current)
            return
        }
        val output = link?.output ?: run {
            current.writeErrors.incrementAndGet()
            maybeReport(current)
            return
        }
        synchronized(output) {
            if (stream === current && current.activeReadiness == readiness && !current.uplinkExpired(receivedAt)) {
                if (runCatching { AudioBridge.write(output, AudioBridge.PCM, AudioBridge.tagged(readiness, pcm)) }.isSuccess) {
                    current.rxInjected.incrementAndGet()
                } else {
                    current.writeErrors.incrementAndGet()
                }
            }
        }
        maybeReport(current)''',
    "CallAudio decode and helper-injection counters",
)
audio = once(
    audio,
    '''        events.onAudioStopped(current.attempt, reason, routeFailed,
            "Call uplink RX: ${current.uplink.report(20)}, expired before helper=${current.expiredUplink.get()}")''',
    '''        Log.i("SimBridgeAudio",
            "audio final [opus] tx=${current.txPackets.get()} rx=${current.rxPackets.get()} " +
                "injected=${current.rxInjected.get()} encErr=${current.encodeErrors.get()} " +
                "decErr=${current.decodeErrors.get()} authErr=${current.authFailures.get()} " +
                "invalid=${current.invalidPackets.get()} expired=${current.expiredUplink.get()} " +
                "writeErr=${current.writeErrors.get()}")
        events.onAudioStopped(current.attempt, reason, routeFailed,
            "Call uplink RX: ${current.uplink.report(20)}, expired before helper=${current.expiredUplink.get()}")''',
    "CallAudio final stats",
)
CALL_AUDIO.write_text(audio)
if "audio 5s [opus]" not in audio or "current.txPackets.incrementAndGet()" not in audio:
    raise SystemExit("CallAudio diagnostics invariant failed")



# On the tested Samsung A54 firmware, try the iTell-compatible redirect route first.
# Keep the normal Telecom route as a one-time fallback; other devices retain EZcall defaults.
CALL_ROUTE = ROOT / "android/app/src/main/java/app/ezcall/android/CallAudioRoute.kt"
call_route = CALL_ROUTE.read_text()
call_route = once(
    call_route,
    '''        fun initial(callId: String, normalOnly: Boolean, trial: RealCallAudioTest.Mode?, model: String, build: String) =
            CallAudioRoute(callId, normal = trial != RealCallAudioTest.Mode.REDIRECT,
                canSwitch = trial == null && !normalOnly && !prefersNormal(model, build))
''',
    '''        fun prefersRedirect(model: String, build: String) =
            model == "SM-A546E" && build.startsWith("CP2A.260605.016")

        fun initial(callId: String, normalOnly: Boolean, trial: RealCallAudioTest.Mode?, model: String, build: String): CallAudioRoute {
            val normal = when (trial) {
                RealCallAudioTest.Mode.REDIRECT -> false
                RealCallAudioTest.Mode.NORMAL -> true
                null -> normalOnly || prefersNormal(model, build) || !prefersRedirect(model, build)
            }
            return CallAudioRoute(callId, normal = normal,
                canSwitch = trial == null && !normalOnly && !prefersNormal(model, build))
        }
''',
    "A54 iTell-compatible redirect-first route",
)
CALL_ROUTE.write_text(call_route)

# Regression tests lock the A54 route preference and the normal-route fallback.
route_test = ROOT / "android/app/src/test/java/app/ezcall/android/SimBridgeAudioRouteTest.kt"
route_test.parent.mkdir(parents=True, exist_ok=True)
route_test.write_text((PATCHES / "CallAudioRouteTest.kt").read_text())

# Provision the non-UI Call Companion in the same one-time Wireless-debugging setup
# that starts the privileged audio helper. The boot_id guard avoids duplicate registration.
CALL_AUDIO = ROOT / "android/app/src/main/java/app/ezcall/android/CallAudio.kt"
call_audio = CALL_AUDIO.read_text()
call_audio = once(
    call_audio,
    '''            return launch(context, connectPort, method, interactive = true, onRootGranted = onRootGranted).let {''',
    '''            if (method == Method.WIRELESS) CallCompanionProvisioning.provision(context, connectPort)
            return launch(context, connectPort, method, interactive = true, onRootGranted = onRootGranted).let {''',
    "one-time provisioning in audio setup",
)
CALL_AUDIO.write_text(call_audio)

# Add the Call Companion eligibility and shell provisioner.
(ROOT / "android/app/src/main/java/app/ezcall/android/CallCompanionAccess.kt").write_text((PATCHES / "CallCompanionAccess.kt").read_text())

# MANAGE_ONGOING_CALLS is a shell AppOp only, not a manifest permission.
(ROOT / "android/app/src/main/java/app/ezcall/android/CallCompanionProvisioning.kt").write_text((PATCHES / "CallCompanionProvisioning.kt").read_text())

# Preserve EZcall's original Android application identity. Only the visible
# product name changes; package IDs, namespace and provider authorities are
# compatibility-critical for existing pairing state and companion provisioning.
APP_BUILD = ROOT / "android/app/build.gradle.kts"
build = APP_BUILD.read_text()
if 'applicationId = "app.ezcall.android"' not in build:
    raise SystemExit("Unexpected Android applicationId; refusing to alter the upstream app identity")
if 'namespace = "app.ezcall.android"' not in build:
    raise SystemExit("Unexpected Android namespace; refusing to alter the upstream code namespace")
build = once(build, 'versionCode = 62', 'versionCode = 122', "Android monotonic version code")
build = once(build, 'versionName = "0.1.60"', 'versionName = "0.1.22"', "Android version name")
APP_BUILD.write_text(build)
manifest = once(
    MANIFEST.read_text(),
    'android:label="@string/s_sender_name"',
    'android:label="SIMBridge"',
    "Android launcher label",
)
MANIFEST.write_text(manifest)

# Preserve the original EZcall launcher artwork; only enlarge its existing mark
# slightly so it remains fully visible and legible inside Android's adaptive mask.
for icon_path in (
    ROOT / "android/app/src/main/res/drawable/ic_sender_icon_mark.xml",
    ROOT / "android/shared/src/main/res/drawable/ezcall_icon_mark.xml",
):
    icon = icon_path.read_text()
    icon = once(
        icon,
        '    <group android:translateX="32" android:translateY="32">',
        '    <group android:pivotX="128" android:pivotY="128" android:scaleX="0.83" android:scaleY="0.83">\n'
        '        <group android:translateX="32" android:translateY="32">',
        f"scale original Android launcher mark: {icon_path.name}",
    )
    icon = once(icon, '    </group>\n</vector>', '        </group>\n    </group>\n</vector>',
                f"close scaled original Android launcher mark: {icon_path.name}")
    icon_path.write_text(icon)

# Replace user-facing EZcall branding while retaining the original QR brand tile,
# which is part of the pairing-code encoding and must not be modified.
main = MAIN.read_text()
main = main.replace('ezcall audio report', 'SIMBridge audio report')
main = main.replace('ezcall Sender $version audio report', 'SIMBridge Sender $version audio report')
MAIN.write_text(main)
support_source = ROOT / 'android/shared/src/main/java/app/ezcall/android/Support.kt'
if support_source.exists():
    support_text = support_source.read_text().replace('https://github.com/ehsatn/EZcall/issues', 'https://github.com/D1visionBell/SIMBridge/issues').replace('https://github.com/ehsatn/EZcall', 'https://github.com/D1visionBell/SIMBridge')
    support_source.write_text(support_text)
adb_identity = ROOT / 'android/app/src/main/java/app/ezcall/android/LocalAdb.kt'
if adb_identity.exists():
    adb_text = adb_identity.read_text().replace('CN=ezcall', 'CN=SIMBridge')
    adb_identity.write_text(adb_text)
for resource in (ROOT / 'android/app/src/main/res').glob('values*/sender_localized.xml'):
    resource_text = resource.read_text()
    resource_text = re.sub(r'>([^<]*)<', lambda m: '>' + m.group(1).replace('ezcall', 'SIMBridge').replace('EasyCall', 'SIMBridge').replace('EZcall', 'SIMBridge') + '<', resource_text)
    resource.write_text(resource_text)
for resource in (ROOT / 'android/shared/src/main/res').glob('values*/ezcall_localized.xml'):
    resource_text = resource.read_text()
    resource_text = re.sub(r'>([^<]*)<', lambda m: '>' + m.group(1).replace('ezcall', 'SIMBridge').replace('EZcall', 'SIMBridge').replace('ایزی‌کال', 'SIMBridge') + '<', resource_text)
    resource.write_text(resource_text)
notification_icon = ROOT / 'android/app/src/main/res/drawable/ic_simbridge_notification.xml'
notification_icon.write_text('''<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#FFFFFFFF" android:pathData="M2,17h20v2H2z M5,17V7h2v10z M17,17V7h2v10z M4,8 C8,14 16,14 20,8v2 C16,17 8,17 4,10z M9,12h1v5H9z M14,12h1v5h-1z" />
</vector>''')
for relative in ('android/app/src/main/java/app/ezcall/android/RelayService.kt', 'android/app/src/main/java/app/ezcall/android/WirelessPairing.kt'):
    source_path = ROOT / relative
    source = source_path.read_text().replace('R.drawable.ic_ezcall_notification', 'R.drawable.ic_simbridge_notification')
    source_path.write_text(source)

# Static policy assertions used by CI after this script has run.
manifest = MANIFEST.read_text()
main = MAIN.read_text()
incall = INCALL.read_text()
relay = RELAY.read_text()
ios = IOS_RELAY.read_text()
assert "android.permission.CALL_COMPANION_APP" in manifest
assert 'applicationId = "app.ezcall.android"' in (ROOT / "android/app/build.gradle.kts").read_text()
assert 'namespace = "app.ezcall.android"' in (ROOT / "android/app/build.gradle.kts").read_text()
assert "android.permission.MANAGE_ONGOING_CALLS" not in manifest
assert "android.intent.action.DIAL" not in manifest and "SenderDialerActivity" not in manifest
assert not (ROOT / "android/app/src/main/java/app/ezcall/android/SenderDialerActivity.kt").exists()
android_sources = "\n".join(p.read_text() for p in (ROOT / "android/app/src/main/java").rglob("*.kt"))
violations = [token for token in ("ROLE_DIALER", "ACTION_DIAL", "SenderDialerActivity") if token in android_sources]
assert not violations, f"Unexpected Android dialer references remain: {violations}"
assert "IN_CALL_SERVICE_UI" not in manifest
assert "ROLE_DIALER" not in main and "requestPhoneRole" not in main
assert "SenderDialerActivity" not in main
assert "ROLE_DIALER" not in incall and "SenderDialerActivity" not in incall
assert "CallCompanionAccess.isEnabled(context)" in incall
assert "LanAudio.listen" not in relay and "lanPcm = false" in relay and "SenderDialerActivity" not in relay
assert "let lanPCM = false" in ios and "lanAudio = LanAudio(" not in ios
assert "MANAGE_ONGOING_CALLS allow" in (
    ROOT / "android/app/src/main/java/app/ezcall/android/CallCompanionProvisioning.kt"
).read_text()
print("SIMBridge EZcall policy overlay applied and verified")
