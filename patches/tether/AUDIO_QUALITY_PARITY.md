# Audio quality parity gate: iTell vs Tether

The owner has directly tested both apps and reports that iTell call quality is better than Tether. Treat this as a first-class product requirement: SIMBridge must not inherit Tether's audio settings or claim parity merely because its audio path works.

## Current Tether 1.3.3 source observations

- The app/helper bridge transports PCM frames between the Android app and a Shell-UID helper over a loopback TCP socket.
- The bridge sends raw PCM uplink frames to the helper and receives raw PCM downlink frames.
- The app-side receive thread is explicitly raised to `THREAD_PRIORITY_URGENT_AUDIO`; the source comments report a substantial Opus encode timing improvement when the thread runs at audio priority.
- The start protocol exposes sample rate, capture method, inject method, and inject buffer duration (`injectMs`).
- The helper is launched through `adb shell app_process`; the source documents that it remains in adbd's cgroup and can die when adbd stops. On this A54 workflow that is a reliability risk separate from audio fidelity.
- The A54 device notes document real-call Samsung-specific behavior, including the TX key and fallback capture/injection choices. These observations are device-specific and must not be generalized to all Android phones.

## Requirement

Before using Tether's audio implementation as the SIMBridge default, run a controlled side-by-side comparison against iTell 1.7.52 on the same A54, SIM, network conditions, iPhone, and remote test endpoint. Keep the existing iTell reference APK unmodified.

## Measurement protocol

For at least three incoming and three outgoing calls per app, record:

1. Subjective ratings from both ends separately: voice naturalness, clarity, loudness, noise, echo, clipping, robotic artifacts, and interruptions.
2. Round-trip latency (clap/tone loop or timestamped test phrase), separately from one-way audio delay where measurable.
3. Packet/frame statistics: Opus bitrate, frame duration, sequence gaps, late frames, retransmissions if applicable, BLE connection interval/PHY, jitter-buffer target/occupancy, PLC/concealment, underruns, and queue depth.
4. Android audio path: capture source, injection path, sample rate, channel count, AudioRecord/AudioTrack buffer sizes, audio thread priorities, and actual device routing.
5. Call stability: time to first audio, stalls longer than 100 ms, helper restarts, audio loss after screen lock, Wi-Fi off, and Bluetooth interference.

Do not compare calls made under different radio conditions or with different Bluetooth PAN/Wi-Fi routing.

## Tuning order

1. Confirm the Android capture and injection paths carry the correct voice in both directions during real PSTN calls.
2. Confirm PCM sample rate, channel count, frame boundaries, timestamps, and Opus encoder/decoder settings agree end-to-end.
3. Measure BLE throughput and scheduling under simultaneous bidirectional audio. Do not assume a higher nominal PHY guarantees better audio.
4. Tune jitter buffering adaptively from measured arrival jitter; avoid a large fixed buffer that makes conversation feel delayed.
5. Tune Opus bitrate, complexity, packet duration, DTX/FEC only after transport loss and CPU headroom are measured.
6. Verify audio focus, routing, echo cancellation, noise suppression, gain, clipping, and microphone path independently on each endpoint.
7. Re-run the same blind A/B call protocol after each change.

## Acceptance gate

- SIMBridge must be no worse than iTell in intelligibility, naturalness, echo, clipping, interruptions, and conversational delay in the controlled test.
- No single aggregate MOS-like score may hide a serious failure in one direction.
- Both ends must be evaluated: good sound on the iPhone does not prove good sound on the remote caller's phone.
- A successful codec counter or active audio indicator is not evidence of audible two-way voice.
- Keep a copy of the exact app versions, build commits, settings, and diagnostic logs for each run.

## Important constraint

Do not copy iTell's proprietary implementation, keys, or protocol. Use it as a behavioral and quality reference, and implement an independently designed, documented transport/audio pipeline in SIMBridge.


## Additional codec source comparison (Tether 1.3.3)

The pinned source makes the current Tether baseline settings explicit:

- Android uses the pure-Java Concentus Opus encoder/decoder.
- Default encoder: 16 kHz, mono, 20 ms frames, VOIP application, 32 kbit/s constrained VBR, complexity 3, voice signal hint, wideband maximum bandwidth, DTX off, in-band FEC off.
- iOS uses vendored native libopus. Its encoder defaults are also 16 kHz mono, 32 kbit/s, complexity 3, VOIP application, voice signal hint; the wrapper does not explicitly set all of the Android-side VBR/DTX/FEC/bandwidth controls.
- Tether's Android source comments cite about 3.7 ms/frame for Concentus at complexity 3 on its benchmark device, versus about 5.2 ms at complexity 5. This is a source comment, not an A54 measurement.

This gives us a concrete baseline, but not a proven reason for the user's perceived quality difference. The iTell log evidence establishes Opus at 16 kHz mono PCM16, but does not reveal its bitrate, complexity, frame duration or encoder implementation parameters. The exact iTell 1.7.52 APK is not currently present in the accessible project files; the saved static report refers to iTell 1.6.49, so it must not be presented as a verified 1.7.52 analysis.

## Next controlled engineering comparisons

1. Keep Tether's 16 kHz mono 20 ms baseline to isolate changes.
2. Benchmark Concentus versus native libopus on the A54 at complexity 3, 5 and 7; record real-time factor, CPU load, thermal state, battery cost and frame deadline misses.
3. Compare 20 ms against 10 ms only after BLE transport and scheduler capacity are measured; shorter frames can reduce packetization delay but increase overhead.
4. Test bitrate bands (e.g. 24/32/40 kbit/s) under identical radio conditions and compare both talk directions. These are test points, not chosen defaults.
5. Test adaptive jitter buffer and PLC behavior using measured arrival-time distributions. Tether's L2CAP reliable channel and GATT fallback must be measured separately.
6. Only consider FEC/DTX changes after confirming actual packet-loss behavior; L2CAP reliability does not eliminate application queue drops or late-frame discards.

No audio setting is changed solely from the current static evidence. The first implementation goal is to capture a repeatable A54 baseline and then tune against the user's iTell reference.
