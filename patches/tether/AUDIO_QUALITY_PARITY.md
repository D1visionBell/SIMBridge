# SIMBridge audio quality parity plan

User's direct A/B testing establishes that iTell call quality is better than the current Tether baseline. This is a first-class acceptance requirement: SIMBridge must reach or exceed iTell's perceived quality in both directions, not merely establish call signaling.

## iTell 1.7.52: exact APK findings

The iTell 1.7.52 APK was materialized from the user's Library and its DEX strings/method references were inspected in this session. Android uses MediaCodec with MIME audio/opus for both encoder and decoder; the saved A54 log supplies the runtime measurements. This is static inspection plus prior runtime evidence, not a new live call test. The encoder creates an Opus format at 16 kHz, mono, and accepts a bitrate supplied dynamically by the selected audio configuration; it sets max-input-size=2560. The decoder configures OpusHead/csd buffers and reports its output sample rate.

The APK contains audio_order, audio_recipes, audioProfile and "audio method chosen by" strings, indicating device/audio configuration is selected dynamically. The exact bitrate, frame duration, encoder complexity, FEC and DTX settings are not recoverable from the current static evidence. The UI label "koala" is not present as a static string; it may be a server-supplied profile label, but that is not proven.

The APK also contains libitellpcm.so for arm64 and armeabi-v7a. Static strings show a native ALSA/mixer backend that can probe/serve PCM devices such as /dev/snd/pcmC%dD%d%c, inspect /proc/asound, and address mixer controls including Incall_Music Audio Mixer MultiMedia%d and MultiMedia%d Mixer VOC_REC_UL. This is an available backend; the live-call log below does not prove that it was active during that call.

## iTell live-call evidence from the saved A54 log

The saved live-call log (2026-11-28; the log itself does not identify the exact app version) records:
- A shell-UID process (uid=2000) named BridgeShellTap.
- tap open: k7 rate=16000 rec=16000Hz src=3 dev=18 trackDev=18.
- Android audio source 3, which is VOICE_DOWNLINK, at 16 kHz mono.
- An AudioTrack with usage USAGE_CALL_ASSISTANT, content type speech and FLAG_CALL_REDIRECTION, also 16 kHz mono.
- Audio mode changed from 2 to 5 during the bridge and restored at close. Mode 5 is MODE_CALL_REDIRECT on supported Android versions.
- The bridge temporarily changed call-volume/microphone state and restored it at close. SIMBridge must not copy those side effects without a controlled test.
- Audio buffering was typically 40–80 ms. After initial startup, later 5-second windows showed zero dropped/silent frames and queue depth generally 1–5. The first window had transient drops/silence.
- The Samsung audio policy exposed telephony TX/RX and call-recording PCM paths; the log shows incall_music and callrec_in routes.

This is the most useful known A54 reference. It is not proof that the native ALSA backend was active, nor proof that every iTell 1.7.52 device uses the same profile.

## Tether 1.3.3 baseline differences

Pinned Tether source currently uses:
- Android Concentus Opus at 16 kHz mono, 20 ms frames, VOIP application, 32 kbit/s constrained VBR, complexity 3, voice signal hint, DTX off and in-band FEC off.
- iOS native libopus at 16 kHz mono and 32 kbit/s, complexity 3; some Android-side controls are not explicitly set in the iOS wrapper.
- A telephony_tx AudioTrack path with USAGE_MEDIA; the iTell live log instead shows USAGE_CALL_ASSISTANT and FLAG_CALL_REDIRECTION.
- Android's platform call-interception APIs and voice-downlink fallbacks. Samsung-specific comments in Tether warn that some redirect-mode combinations previously silenced downlink on A54/A73.

These differences are concrete A/B candidates. Do not blindly switch the Samsung default: test the full capture/injection/mode combination because individual attributes can interact with Samsung's audio policy.

## EZcall primary baseline and Tether experimental status

The EZcall primary source uses 48 kHz mono Opus with 20 ms frames (960 samples). Android uses MediaCodec and derives the target bitrate from the available BLE payload limit, capped at 56 kbit/s; it prefers CBR when the codec supports it. iOS uses AVAudioConverter with a 48 kHz mono Opus stream. These are upstream defaults, not proven to be better than iTell.

SIMBridge disables EZcall's optional LAN/Wi-Fi media route. All call media is intended to travel over its BLE audio characteristics. The 48 kHz/20 ms Opus profile therefore needs to be evaluated against the actual negotiated BLE MTU and packet cadence.

The SIMBridge overlay now selects `MODE_CALL_REDIRECT` first on the tested A54 firmware prefix (`SM-A546E`, `CP2A.260605.016...`) and retains the normal Telecom mode as a one-time fallback if redirect setup fails. This is only a mode-selection change: it does not yet replace EZcall's hidden telephony AudioRecord/AudioTrack APIs with iTell's observed 16 kHz VOICE_DOWNLINK + CALL_ASSISTANT AudioTrack profile. That full iTell-style path remains a separate A/B candidate and must not be considered implemented or quality-matched yet.

The VOICE_DOWNLINK + CALL_ASSISTANT AudioTrack changes described above belong to the separate Tether migration experiment. They are not active in the EZcall mainline overlay. They may be ported only as isolated A/B candidates after the EZcall BLE-only baseline is measured on the A54. The Tether experiment avoids enabling MODE_CALL_REDIRECT by default because prior A54/A73 testing documented downlink regressions. It also does not copy iTell's call-volume or microphone-state side effects.

The current EZcall-based branch has not yet been tested on the A54. This section is a measurement plan, not a claim of audio parity.

## Implementation and measurement sequence

1. Preserve the current Tether profile as a control.
2. Add a separate experimental A54 profile matching the observed iTell route: VOICE_DOWNLINK capture at 16 kHz mono; CALL_ASSISTANT AudioTrack with FLAG_CALL_REDIRECTION; controlled MODE_CALL_REDIRECT entry/restore. Verify the correct telephony device ID rather than hard-coding 18.
3. Add a second capture/injection candidate using the native ALSA probe only if the Android AudioRecord/AudioTrack path is still inferior. Never copy iTell's binary or proprietary code; implement independently.
4. A/B Android Opus MediaCodec versus Concentus at identical sample rate, frame duration and bitrate. Record the actual encoder output format; bitrate is currently unknown on iTell.
5. Compare bitrate test points (24/32/40 kbit/s) and frame duration (10/20 ms) only after confirming the packet cadence and BLE transport capacity. These are experiments, not defaults.
6. Measure both directions: intelligibility, naturalness, clipping, echo, background noise, latency, jitter, underruns, dropped frames, PLC, queue depth, CPU, temperature and battery.
7. Test incoming and outgoing carrier calls, both SIM slots, Wi-Fi off, screen locked, and Bluetooth/CarPlay coexistence.

## Release acceptance

- User-perceived quality at least equal to iTell on the same A54/iPhone/carrier and test call.
- Two-way audio remains continuous for at least 10 minutes with Wi-Fi off.
- No persistent audio route, call-volume or microphone-mute side effects after hang-up or process death.
- Samsung Phone remains default; no default-dialer role is requested.
- Audio statistics and error reporting are available without recording or retaining call content.
