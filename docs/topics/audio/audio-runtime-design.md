# Audio Runtime (Design)

**Status**: design, approved by the owner 2026-12-23 (W38.0). Implemented: the offline core (W38.1) and the Parametric EQ (PR [#568](https://github.com/Heliogrim/Heliogrim-Engine/pull/568)) are merged, and so are the STFT size in the format, the convolution EQ and the setting (PR [#575](https://github.com/Heliogrim/Heliogrim-Engine/pull/575)). Everything else is not implemented. First agreed in the design conversation of 2026-11-03 (log: [audio-dsp.md, section 10](audio-dsp-exploration.md#10-brainstorm-progress-2026-11-03)).

Markers: **Decided** = agreed by the owner. **Builder's call** = left to the implementer. Section 14 lists the calls of the approval round; "for now" there marks what may be revisited. *Vision* = engine direction that does not exist in code today.

## 1. Intent

Heliogrim has no sound playback. `Engine.Audio` only registers WAV, FLAC and Vorbis importers. The owner has built DSP, mixers, a Butterworth band compressor/EQ and trigonometric spatial attenuation before; that code is lost. This design rebuilds an engine-owned audio runtime: our own DSP, mixers, voices and spatialization, with a native output backend.

The first audible goal is a spatial scene sound: an emitter in the scene that pans and fades as the listener moves. The runtime must also make DSP chains and mixer banks easy to rearrange, because exploring spatial sound, environments and DSP pipelines is a goal in itself.

This is project 1 of 3. Project 2 is the designed integration with game events and controls. Project 3 is the editor composition UI, after the MSDF/reflow UI rework (*vision*).

## 2. Goals

1. **Decided.** Our own DSP graph, mixers, voices and spatialization. No middleware. FMOD, Wwise, Steam Audio, miniaudio and SoLoud are references ([research](../../sources/audio-research-middleware.md), [libraries](../../sources/audio-research-tools-libs.md)).
2. **Decided.** Native output through Windows Core Audio (WASAPI). SDL3 is not used for audio.
3. **Decided.** Sample rate follows the device: 44.1, 48 and 96 kHz must work.
4. **Decided.** Every connection between DSP nodes carries its signal domain (time domain or frequency domain). Nodes declare whether they commute, so the graph compiler can reorder chains to reduce FFT/IFFT conversions. Domain handling is proven in the first scope.
5. **Decided.** Graphs execute as recorded command buffers from pools. Buffers are recorded once per graph change and replayed every block, with caching and reuse of recorded (sub-)buffers.
6. **Decided.** Mixer banks nest: group sub-mixes feed further banks up to a master.
7. **Decided.** The first DSP scope covers every category once: multiband compressor, EQ, low-pass and high-pass, clipper and limiter, spatializer, attenuators, synthesizer (sine), plus one frequency-domain node (section 8).
8. **Decided.** An audio scene system maps pushed components to internal models, like physics.
9. Hooks for later work are in place from the start (section 11), so banks, streaming, codecs, clustering, HRTF and baked acoustics do not need a redesign ([optimisation research](../../sources/audio-research-optimisation.md)).

## 3. Non-goals

- Game event and control integration beyond a minimal play/stop/set-parameter API (project 2).
- Editor composition UI (project 3).
- Observability and metrics beyond the block timing hook (section 10.5); the engine-wide layer exists since W04.2.
- Streaming from disk, sound banks, Opus (no importer or vendor library exists today), HRTF, Ambisonics, reverb, occlusion, music, Windows Sonic / 7.1.4 objects, macOS Core Audio.
- Middleware bank formats (licence, see [audio-dsp.md section 8](audio-dsp-exploration.md#8-decisions-needed-and-claims-to-verify)).

## 4. Anti-goals

- Locks, allocation, blocking I/O or fiber yields on the device thread. An audible dropout is a failure even if the output is otherwise correct.
- Locks taken by the audio thread to connect or disconnect nodes (miniaudio does this) or one global mix lock (SoLoud does this).
- Building on today's scheduler internals or today's render command path. Both are naive placeholders that will be replaced (*vision*). The audio runtime takes ideas from them, not their structure.
- Ranking voices by their set volume instead of their audible level.

## 5. Constraints

- C++23, engine conventions: every bundle under `src/` is a named module, tests in `<Bundle>.Test` with GoogleTest.
- Audio is client-only. The device opens only when the process role has `hasAudio` ([process roles](../build-and-deploy/process-roles-design.md)); without it the runtime is not created and `play` returns an empty handle.
- No new dependency: the FFT (real, power of two) is our own code in the DSP bundle.
- Licences: only SADIE II, CIPIC and MIT KEMAR are cleared as later HRTF sets; AAC is not decoded by us.
- Threading: there is no game thread. Engine work runs as cooperative fiber tasks (`Engine.Scheduler`, worker groups Critical / IO / All). The scheduler will be replaced by one with task-graph dependencies, possibly EEVDF-like (*vision*). Audio may only assume "tasks can be submitted and may depend on each other".
- Scenes list their systems at compile time: `GameScene : Scene<PhysicsSceneSystem, RenderSceneSystem>` (`Engine.Scene.Game/GameScene.hpp`).
- Importers and loader chains will be reworked with the new storage system (*vision*). Audio uses the existing importers through a narrow media interface so the rework does not reach into the runtime.
- No shared BVH or spatial query service exists (*vision*). Milestone 1 does not need one.

> **As built (W38.2, in review, not merged)**: there is no `hasAudio` yet. Every process that boots the engine creates the `Audio` core module, and its `start` opens the output. `play` returns an empty handle only when the voice limit (64) is reached; without the module there is no runtime to call.

## 6. Architecture Overview

```
fiber tasks (scene update, gameplay, compile, decode)
    |  lock-free command queue (positions, params, play/stop, graph swaps)
    v
device thread (real-time, outside the fiber scheduler)
    per block: drain commands -> control step -> replay command buffers -> write device
    |  lock-free return queue (finished instances, retired graphs/buffers, readbacks)
    v
fiber tasks (free memory, publish readbacks)
```

- **Decided** (proposed, not objected): the device thread is a dedicated real-time thread outside the fiber scheduler. Fiber tasks talk to it only through the two queues.
- **Decided** (replaces the multi-producer queue): the frame's audio push stage is the only producer. Any fiber may call `play`, `stop` or `setParameter`; the calls are staged, and once per frame the push stage seals them with the scene's emitter and listener updates into one batch and pushes it into `concurrent::RingBuffer` (single producer, single consumer). If the ring is full the batch stays staged and merges with the next one: the newest value wins for transforms and parameters, play and stop are never dropped, and the event is reported.
- The push stage reads the settled world after the simulation steps, as a late reader in the frame graph ([engine loop](../engine-loop/engine-loop-exploration.md)).
- **Decided**: the device thread is an `async::AffineThread` for its lifetime (name, start, stop, join). Its inbox carries only device control (open, close, reconfigure), because posting and draining allocate and free a node; this is the one exception to the no-allocation rule and never happens while a stream plays. Block traffic uses the two rings and never the inbox. The rings carry pointers to batches; the device thread hands every batch back through the return queue.

- The device thread never frees memory. Anything it retires goes to the return queue.

> **As built (W38.2, in review, not merged)**: the publish stage (`AudioPublish`, after `SceneUpdatePostPhysics`) rebuilds voices after a rate change and publishes the commands. It sends no scene updates yet (W38.3). Calls wait in a staging area under a spin lock. The queues carry batches from a pool of 8; when none is free the commands stay staged and merge, counted in `audio.batches_deferred`. A `stop` of an instance whose `play` was not yet sent removes both. The device thread is an `AffineThread`; open, close and reopen are decided on that thread by the output driver, and nothing is posted to its inbox.

## 7. Signal Model

### 7.1 Blocks

- Signals are planar `float32` buffers of a fixed internal block size, independent of the WASAPI period.
- **Decided**: block size chosen for about 5 ms (256 frames at 48 kHz, 512 at 96 kHz), configurable. **Builder's call**: alignment for SIMD.
- The internal sample rate equals the device's mix rate, to avoid WASAPI shared-mode resampling (which also disables low-latency mode).

### 7.2 Domains

Every node port declares a domain:

| Domain | Payload | Parameters |
|---|---|---|
| `Time` | planar samples per channel | channel count |
| `Spectral` | complex bins per channel per frame | frame size N, hop H, window |

- **Decided**: domain is part of the port type. A connection between ports of different domains is legal in the graph description; the compiler inserts the conversion node (STFT analysis or overlap-add synthesis).
- Spectral frames do not align with blocks. The analysis node buffers input across blocks and emits zero or more frames per block; the synthesis node does overlap-add and emits exactly one block. **Builder's call**: H and the windows (H = N / 4, limited to the lowest set bit of the block size; sqrt-Hann analysis and synthesis).
- **Decided** (2026-12-24, A18): the STFT size N is a project audio setting, given for 48 kHz and scaled with the device rate (doubled at 96 kHz), so the time window and the low-band accuracy stay the same. It is one value per project, because nodes can only share a transform of the same size. N is part of the block format (on `master` still a fixed N = 1024 at every rate). The default is 1024 at 48 kHz (owner's decision). A larger N adds delay, N - H samples; delay and CPU cost per size are measured in [8.1](#81-eq-accuracy).
- Every node reports its latency in samples. A conversion pair adds N - H samples; H is chosen so that the block size is a multiple of it. **Decided** (Q38.3): the compiler inserts delay compensation for parallel paths inside one bank, in milestone 4. Compensation across banks waits until a real bank layout shows comb filtering.

### 7.3 Commutativity and reordering

- **Decided**: nodes declare whether they commute with neighbours, and only nodes with constant parameters are reordered in the first version (Q38.2).
- **Decided** for the rule: the graph description marks each parameter `Const` or `Live`. `Const` values are fixed in a cooked build. In the editor they can change without a recompile, because node order depends on which parameters are `Const`, not on their values (9.2). `Live` values are read from the parameter table every block. A node is reorderable if it is linear and time-invariant and all its parameters are `Const`. Every other node is a barrier. Bypass counts as a `Live` parameter: only nodes marked bypassable have it, and they are barriers. A bypassed node with latency keeps an equally delayed dry path.
- The compiler reorders only within a run between barriers, and only to group same-domain nodes. It never moves a node across a barrier, a send or a mix point.
- An STFT gain is only approximately time-invariant. The FFT EQ curve is smoothed so its impulse response stays short against N, and the tests compare original and reordered chains within a tolerance, not bit for bit.

- The compiler must be able to report the original and the reordered chain, so the editor (project 3) and tests can show what changed.

## 8. DSP Node Set (first scope)

Each node: one header/source pair, parameters described by name, type, range, default and mode (`Const` or `Live`, section 7.3), per-instance state separate from the node definition.

| Node | Category | Behaviour | Domain | Reorderable |
|---|---|---|---|---|
| Sine oscillator | synthesizer | phase accumulator (double phase), frequency, amplitude | Time | n/a (source) |
| Source reader | source | reads media frames, converts the asset rate to the device rate (polyphase windowed sinc), mono or stereo | Time | n/a (source) |
| Gain | utility | linear gain with smoothing | Time | yes |
| Low-pass / high-pass | filter | Butterworth, 2nd order biquad, cascade for higher order; TDF-II, `f64` state and math, `f32` buffers (**decided** 2026-12-24: `f32` state is audibly wrong near 10 Hz) | Time | yes |
| Parametric EQ | EQ | ten bands, each off, low shelf, peak (bell), high shelf or notch (biquad cascade); the accurate everyday EQ; the bell gains are solved for overlap when settings change (8.1) | Time | yes |
| FFT EQ | EQ (frequency domain) | per-bin gain from a curve; proves domain handling; for effects, gentle curves and linear phase, with the limits in 8.1; optional convolution mode for accurate free curves, built as its own node kind (convolution EQ) | Spectral; convolution mode Time | yes, within tolerance (7.3) |
| Multiband compressor | dynamics | 3 bands via Linkwitz-Riley 4th-order crossovers (cascaded Butterworth), per-band feed-forward compressor (threshold, ratio, attack, release, soft knee), sum; the band that skips the second crossover gets the matching all-pass, so the bands sum flat | Time | no (barrier) |
| Clipper | dynamics | soft (cubic or tanh) and hard modes | Time | no |
| Limiter | dynamics | look-ahead, true-peak detection on 4x oversampled signal, ceiling default -1 dBTP, with an internal margin because gain changes at the base rate create new inter-sample peaks | Time | no |
| Attenuator | spatial | distance curves: inverse, linear, exponential, custom spline (LUT); inner/outer radius as in [bounding volumes](../actors-and-scene/bounding-volumes.md#3-falloff-thresholds-and-curves) | Time | no (`Live`) |
| Spatializer | spatial | listener-relative azimuth/elevation, constant-power pan (sin/cos) to stereo; behind an interface that later takes VBAP, HRTF, Ambisonic encoders | Time | no (`Live`) |

- **Decided**: denormals are flushed (FTZ/DAZ on x86, FPCR.FZ on ARM64), set when the device thread starts.
- The "Reorderable" column applies only while every parameter of the node is `Const`.
- **Decided** (2026-12-06): attenuator and spatializer belong to the emitter, not to the sound graph. The compiler appends them to the voice chain. The graph gets read-only spatial inputs (distance, azimuth, elevation, occlusion, listener velocity; occlusion reads 0 until W38.6). A swappable spatializer slot comes when first needed; a graph that writes its own multichannel output stays open.
- **Decided** (2026-12-03): the loudness target is a project audio setting per platform, read by meters and the limiter preset.

### 8.1 EQ accuracy

**Decided** (2026-12-24, A17): an EQ must apply the gain that is set. Speed is not traded for an error in the audible range.

The Parametric EQ and the convolution EQ follow this rule, within the limits below. The STFT EQ does not at small sizes.

**Decided** (2026-12-25, A20): the Parametric EQ is the EQ for everyday work and the convolution EQ the one for free curves. The STFT EQ is offered as a spectral effect, not as a normal EQ. The STFT domain stays as the base for spectral effects; several of them in a row share one conversion and its delay.

The STFT EQ misses its curve where neighbouring low bands differ, because a short window cannot separate them. The error is the same with reordering off. Largest error in dB at the ten octave band centres (31.25 Hz to 16 kHz), from a response calculated before W38.8 was built, not from engine output:

| Design | Smile ±12 dB, 48 / 96 kHz | Alternating ±12 dB, 48 / 96 kHz | Step -24 to +24 dB, 48 / 96 kHz |
|---|---|---|---|
| STFT, N = 1024 (W38.1) | 2.4 / 4.4 | 17.4 / 16.7 | 9.7 / 19.7 |
| STFT, N = 4096 | 0.7 / 1.0 | 5.2 / 16.3 | 1.0 / 3.8 |
| STFT, N = 4096, solved gains | 0.0 / 0.0 | 0.0 / 12.7 | 0.0 / 0.0 |
| Convolution, minimum phase, 8192 taps | 0.1 / 0.1 | 0.4 / 0.9 | 0.1 / 0.2 |
| Convolution, minimum phase, 16384 taps | 0.0 / 0.1 | 0.2 / 0.4 | 0.0 / 0.1 |
| Biquads, solved gains | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 |

"Solved gains" are corrected for the overlap of the bands. Without that step the biquads miss by up to 16.6 dB on the step curve.

**Measured** (W38.8, engine output, 2026-12-25; the Parametric EQ is merged, PR [#568](https://github.com/Heliogrim/Heliogrim-Engine/pull/568); so are the STFT size and the convolution EQ, PR [#575](https://github.com/Heliogrim/Heliogrim-Engine/pull/575)). Curves: smile and alternating ±12 dB, step -24 to +24 dB. Columns:

- **Node**: the node and, for the STFT EQ, the STFT size N set for 48 kHz (at 96 kHz it runs with 2 N).
- **Rate**: sample rate in kHz.
- **Centres**: largest difference in dB from the set gain at the ten band centres.
- **Between**: largest difference in dB from the wanted curve between the centres. For the Parametric EQ the wanted curve is the sum of the analog band curves, on a grid of frequencies; for the STFT and convolution EQ it is a straight line in dB over log frequency, taken halfway between neighbouring centres. The two are not directly comparable.

| Node | Rate | Smile, centres / between | Alternating, centres / between | Step, centres / between |
|---|---|---|---|---|
| Parametric EQ, ten bells | 44.1 | <0.0001 / 0.44 | <0.0001 / 0.57 | <0.0001 / 0.77 |
| Parametric EQ, ten bells | 48 | <0.0001 / 0.37 | <0.0001 / 0.49 | <0.0001 / 0.59 |
| Parametric EQ, ten bells | 96 | <0.0001 / 0.07 | <0.0001 / 0.09 | <0.0001 / 0.13 |
| Convolution EQ | 44.1 | 0.032 / 0.0001 | 0.202 / 0.0025 | 0.045 / 0.0003 |
| Convolution EQ | 48 | 0.034 / 0.0004 | 0.217 / 0.0086 | 0.048 / 0.0001 |
| Convolution EQ | 96 | 0.034 / 0.0004 | 0.217 / 0.0086 | 0.048 / 0.0004 |
| STFT EQ, N = 1024 | 44.1 | 2.09 / 1.60 | 18.21 / 6.30 | 6.08 / 10.80 |
| STFT EQ, N = 1024 | 48 and 96 | 2.35 / 1.62 | 17.44 / 5.71 | 9.98 / 12.29 |
| STFT EQ, N = 2048 | 44.1 | 1.02 / 0.36 | 14.87 / 5.79 | 3.74 / 0.57 |
| STFT EQ, N = 2048 | 48 and 96 | 1.04 / 0.50 | 16.31 / 6.51 | 3.75 / 1.37 |
| STFT EQ, N = 4096 | 44.1 | 0.66 / 0.23 | 3.98 / 4.04 | 1.04 / 0.11 |
| STFT EQ, N = 4096 | 48 and 96 | 0.75 / 0.18 | 5.20 / 3.69 | 1.00 / 0.20 |
| STFT EQ, N = 8192 | 44.1 | 0.36 / 0.13 | 1.91 / 1.73 | 0.60 / 0.02 |
| STFT EQ, N = 8192 | 48 and 96 | 0.40 / 0.14 | 2.08 / 1.95 | 0.64 / 0.02 |

**Parametric EQ, band design and limits**:

- The gains of the bells are solved together, so that their sum has the set gain at each bell. Shelves and notches add on top. A changed gain stays within 40 dB either way. Close bells with opposite gains can be unsolvable; the node then plays the closest result it found and does not report it.
- Each bell and shelf is fitted to the analog curve up to half the sample rate. With gains up to 24 dB, bells and shelves with Q up to 4 stay within 1 dB of the analog curve. Steep shelves miss it by up to 3.1 dB (Q 20, 44.1 kHz).
- **Decided**: Q is not limited (0.1 to 20), shelves included; the measured worst case is 3.1 dB (Q 20, 44.1 kHz).
- A bell, high shelf or notch above half the sample rate is off. A low shelf is held at 0.49 of the rate.
- A notch is up to 2.8 dB off beside the notch at 20 kHz (44.1 kHz). Notches near half the rate ring longer than their analog band, up to 42 times from 0.45 of the rate on (0.51 ms at most at 44.1 kHz). Bells and shelves ring at most 8 times longer.
- A change ramps over one block. Moving a loud band far, or swapping two strong presets, in one update can thump.

**Decided** (2026-12-24, A19): the FFT EQ gets a convolution mode as an option next to the STFT mode. The curve becomes one long minimum-phase filter, applied by partitioned FFT convolution.

- It is time-invariant while its curve is constant, so it reorders with other linear nodes without the STFT error.
- It runs in the `Time` domain from the graph's view and cannot share the STFT frames of other spectral nodes.
- It shifts phase as biquads do. Linear phase stays with the STFT mode.
- A curve change rebuilds the filter outside the audio callback and crossfades to it.
- **Builder's call**, after a CPU and delay measurement on an optimized build: filter length and partition size. The length must keep the error at the band centres under 1 dB for the curves above at 44.1, 48 and 96 kHz; speed does not lower that bound. Chosen: 16384 taps up to 48 kHz, 32768 up to 96 kHz and 65536 above; the partition is the lowest set bit of the block size (256 for blocks of 256 or 768), so the node adds no delay. A curve change fades from the old filter to the new one over one block.
- Memory per voice at 2 channels, filter and state together: 532608 bytes at 48 kHz with 256 frames, 1063040 bytes at 96 kHz with 512 frames.

**STFT size** (A18): 1024 by default (**decided** by the owner), set for 48 kHz, doubled above 48 kHz and again above 96 kHz. The setting accepts powers of two from 1024 to 8192. The hop is N / 4, limited to the lowest set bit of the block size; the delay is N minus the hop.

**Delay and CPU cost** (RelWithDebInfo, Ryzen 9 5900X, one voice, caches warm; median of the run on the quieter machine). Two runs differ by more than 10 % in many cases, so read the figures as good to about a factor of 1.5. Columns: **Case** = node, sample rate / frames per block, channels; **Delay** = added delay in samples (ms); **Time** = median time per block in µs; **Share** = that time as a share of the block's duration. Convolution rows are the node alone; STFT rows are the whole graph with its two conversions.

| Case | Delay | Time | Share |
|---|---|---|---|
| Convolution EQ, 48 kHz / 256, 1 | 0 | 9.6 | 0.18 % |
| Convolution EQ, 48 kHz / 256, 2 | 0 | 18.9 | 0.35 % |
| Convolution EQ, 48 kHz / 768, 1 | 0 | 28.4 | 0.18 % |
| Convolution EQ, 96 kHz / 512, 1 | 0 | 27.7 | 0.52 % |
| Convolution EQ, 96 kHz / 512, 2 | 0 | 47.5 | 0.89 % |
| Convolution EQ, 96 kHz / 768, 1 | 0 | 64.4 | 0.81 % |
| Convolution EQ, 192 kHz / 512, 8 | 0 | 291 | 10.9 % |
| STFT EQ N = 1024, 48 kHz / 256, 1 | 768 (16 ms) | 15.6 | 0.29 % |
| STFT EQ N = 2048, 48 kHz / 256, 1 | 1792 (37.3 ms) | 32.5 | 0.61 % |
| STFT EQ N = 4096, 48 kHz / 256, 1 | 3840 (80 ms) | 41.6 | 0.78 % |
| STFT EQ N = 8192, 48 kHz / 256, 1 | 7936 (165.3 ms) | 90.9 | 1.70 % |
| STFT EQ N = 1024, 96 kHz / 512 (size 2048), 1 | 1536 (16 ms) | 19.6 | 0.37 % |
| STFT EQ N = 2048, 96 kHz / 512 (size 4096), 1 | 3584 (37.3 ms) | 60.1 | 1.13 % |
| STFT EQ N = 4096, 96 kHz / 512 (size 8192), 1 | 7680 (80 ms) | 146.7 | 2.75 % |
| STFT EQ N = 8192, 96 kHz / 512 (size 16384), 1 | 15872 (165.3 ms) | 340.7 | 6.39 % |

A block with a curve change runs the convolution twice: 0.89 % of the block at 48 kHz / 256 mono, 1.35 % at 96 kHz / 512 mono, 45.8 % at 192 kHz / 512 with 8 channels (99th percentile 52 to 68 % over the two runs). Building the filter of a new curve takes about 2.9, 8.0 and 16.1 ms at 48, 96 and 192 kHz, off the audio thread.
- **Builder's call**: oversampling for the clipper (aliasing) and the filter design for the limiter's 4x oversampler.
- Extending the set (delay, reverb, ducking, convolution) is later work; the categories are covered once.

## 9. Graph Description, Compilation and Command Buffers

### 9.1 Graph description

- The graph is plain, serializable data. In milestones 1 to 4 graphs are built in code; the editor (project 3) creates and edits the same data.
- **Decided**, asset types: `SoundGraph` (one voice chain template, referenced by `Sound` assets) and `MixerBank` (input buses, node chains, sends, one output bank; the master has no output). One asset per bank, so an edit recompiles one bank. Compilation has two steps (9.2): **compile** does the graph work and runs at cook time, **finalize** fills in what depends on the device rate and runs in the client.
- **Decided** (2026-12-23): a third asset type, `Sound`, is what an emitter and `play` reference. The imported audio data, today's `Sound` asset, is renamed to `SoundClip`. The rename is the first step of the asset work in milestone 3; the type id is built from the name, so check for saved sound assets first. A `Sound` holds: the `SoundClip`, optional `SoundGraph`, target bank, gain, priority, loop flag with loop points, and the when-inaudible policy. Attenuation, spatializer settings and autoplay belong to the emitter.
- **Decided** (2026-12-23): a bank has a scope, scene or global. Scene banks (SFX, ambience) are instantiated with their own state for every scene (level, universe) that uses them; global banks (master, UI) exist once. A scene names the scene banks it uses, so a level can bring banks of its own. A sound routes to its category bank, and the scene banks of one scene feed that scene's bus, which feeds the master.

**Compiled versus live** (the split Q38.1 asks for; "compiled" means fixed in the recorded buffer):

| Compiled | Live, changes without a recompile |
|---|---|
| node list, order and connections | every `Live` parameter |
| `Const` parameter values (in the bank's constant block, which the editor can replace) | bus fader, pan, mute, solo |
| domain conversions, delay compensation | send level |
| buffer assignment, voice state layout | bypass of nodes marked bypassable (the node stays, crossfaded) |
| which sends exist | spatial inputs, listener state |

- Later snapshots, states and ducking act only on the live column (**decided** 2026-12-06: snapshots are parameter-driven property layers, W38.5).
- Live mixing in the editor may also change structure: the bank recompiles on a fiber and swaps at a block boundary, so the sound never stops.

**Editor versus cooked release** (**decided** 2026-12-23): both run the same nodes, finalize step and executor, so a mix sounds the same in both.

| | Editor | Cooked release |
|---|---|---|
| Compile step | in process, only on structural edits, for the edited bank | at cook time; the compiler is not linked |
| `Const` value edit | finalizes that node again, no compile | not possible |
| Finalize step | after each compile and on a rate change | at load and on a rate change |
| Structural bank swap with crossfade | yes | no |
| `Live` values | yes | yes, driven by game code and later snapshots |
| Solo, analyser taps, node names | yes | no |


### 9.2 Compilation

- **Compile** turns one bank's description into: the reordered node list, inserted conversions and delay compensation points, buffer assignments (reusing buffers whose lifetimes do not overlap), and a recorded command buffer. None of this depends on the device rate.
- **Finalize** (**decided** 2026-12-23) is a linear pass over the compiled bank for the actual rate and block size: filter coefficients, frequency band mapping, delay lengths and state sizes. It cannot fail on a graph error, because compile has validated the graph.
- **Editing** (**decided** 2026-12-23), so that a burst of changes stays cheap:
    - A value edit (`Live` or `Const`) never compiles. A `Const` edit computes that node's coefficients again and publishes them as a new constant block for the next block boundary, ramped or crossfaded by the node.
    - A structural edit (add, remove, reorder or connect nodes, or a value that changes latency or state size, such as look-ahead or FFT size) compiles the edited bank in the background. While one compile or crossfade runs, later edits only mark the bank dirty; when it ends, the latest state compiles once. Intermediate states are skipped.
    - Playback keeps the last good bank until the new one is ready, also when the edited graph is invalid; the editor shows the error.
    - The compiled result stays in memory. The saved asset holds only the graph description, and cook compiles from that. A bank nobody edits keeps replaying its recorded buffer.
- In the client finalize runs as a fiber task, in the editor both steps do. While graphs are built in code (milestones 1 to 4), both run in process; the cooked form arrives with the bank assets.
- **Decided**: record once per graph change, replay every block. A bank that did not change keeps its recorded buffer.
- **Decided** for reuse ("derivatives"): a voice chain template compiles once into a buffer that addresses its state through a per-voice base offset. Every voice of that template replays the same buffer with its own state block. Variants (different parameters, same structure) share the buffer; only structural changes create a new one.
- Swapping in a recompiled bank: the compiled result is published through the command queue and swapped at a block boundary. The old buffer goes back through the return queue. If node order, conversions and latency are unchanged, node state carries over and the swap is immediate. Otherwise (**decided**) the old and new banks run in parallel for a short crossfade, the new one with fresh state, and then the old one retires. At most one bank crossfades at a time. State memory is allocated on the compiling fiber.

### 9.3 Command buffers

- Commands are small structs (process node with state X on buffers A to B, mix-add, convert domain, send with gain, copy, clear) stored contiguously in an arena from a pool. Execution is a linear walk; no virtual call per sample, one dispatch per command per block.
- Taken from the graphics path as ideas: a recording API separate from execution, arena-allocated commands released all at once, pooled buffers, keeping referenced resources alive with the buffer. Not taken: the linked-list storage and per-frame re-recording.
- Per block, execution reads a parameter table (one slot per `Live` parameter). Commands take effect at the next block boundary and `Live` values ramp across the block; `play` may carry a start offset in samples. Finer timestamps come with W38.5. Recorded buffers never contain `Live` values.
- Execution order: voice buffers, then bank buffers in dependency order to the master. **Decided**: expressed as a graph of coarse jobs (voice phase, then bank levels) even though milestone 1 runs it single-threaded on the device thread.

> **As built (W38.2, in review, not merged)**: there is no command buffer of the output's own: the mixer renders each voice with the DSP executor and sums it into one stereo mix. There are no banks, buses or sends, no start offset in `play`, and no coarse jobs. A batch takes effect at the next block the mixer renders. A stopped voice ramps down over one block. `play` and a rate change finalize graphs on the calling or producer side, not as a separate fiber task.

## 10. Voices, Scene and Device

### 10.1 Sound instances and voices

- `play` returns a handle to a **sound instance**: cheap, no audio-thread allocation, thousands allowed.
- Each control step scores instances by audibility (gain x distance attenuation x priority weight x media loudness, which is a peak measured at load until cook-time metadata exists) and gives the top N a **real voice** (budget configurable, default 64). The rest are **virtual**: their playback clock advances, nothing is rendered. Promotion starts at the virtual clock position with a short fade-in.
- **Builder's call**: the exact score and the per-sound "when inaudible" policy (pause, stop, keep running virtual), with keep-running-virtual as the default.

### 10.2 Scene integration

- **Decided** (Q38.1): `AudioSceneSystem` becomes the third system in `GameScene`, built on `SceneSystemTypeMappedRegistry` like `PhysicsSceneSystem`. Components: an emitter (sound reference, attenuation and spatializer settings) and a listener.
- Models push emitter positions as `emitter.relativeTo(listener)` ([large-world design](../render-graph-gpu-driven/large-world-design.md)); the device thread never sees world positions. `relativeTo` is on `master`, so milestone 3 does not wait for W07.2.
- **Decided** (Q38.1): one active listener. Several hearing points (split-screen, editor preview) stay a hook.
- **Decided**: the listener is process-wide. Each scene mixes into its own scene bus (9.1), and only the scene that owns the active listener is heard; instances of other scenes are virtual. Without a listener component the active camera is used, in the editor the viewport camera. Non-spatial sounds (editor feedback) go to a bus outside any scene.
- **Decided**: each bank says what a paused scene does to it: pause (default for scene banks; it fades out and its instances stop their clocks) or keep playing. Global banks keep playing, so menu music and UI sounds continue while the game halts. Time dilation does not change pitch.

### 10.3 Device backend

- An interface with: enumerate devices, open (shared mode takes the device's mix format; a requested rate applies only to the null device), start, stop, report the mix format, and device-lost/default-changed events.
- **Decided**: WASAPI shared mode first, event-driven. A null device renders at any rate in two modes: offline into memory as fast as possible (tests, bounces), and paced by a timer (device loss, machines without a device).
- **Decided**: milestone 2 uses the default shared-mode period (usually 10 ms) and aims for at most 30 ms from command to output, measured. `IAudioClient3` low-latency periods come later. The internal block and the device period differ, so a small ring sits between them and one wake may have to render several blocks.
- **Decided**: the mix is stereo through milestone 4. On a device with more channels it goes to front left and right; buses may carry any channel count. A stereo source on a spatial emitter is mixed to mono first.
- **Decided**: when the device is lost or the default changes, the runtime runs on the timer-paced null device, so instances keep their position, and reopens on the default device. A new sample rate finalizes all banks again.
- The device thread registers with MMCSS ("Pro Audio").
- **Decided**, bundles: `Engine.Audio` keeps importers and the module, plus `Engine.Audio.Dsp`, `Engine.Audio.Runtime`, `Engine.Audio.Scene` and `Support.Audio.Win32` (named like `Support.Input.Win32`).
- Exclusive mode is later work.

> **As built (W38.2, in review, not merged)**:
>
> - The engine starts the output in this package.
> - `OutputDevice` lists devices and opens one by id. The driver always opens the Windows default, until there is an editor setting.
> - The goal of 30 ms is the 99th percentile, counted from the `setParameter` call. A miss is reported with its parts; the goal does not change. Not yet measured on a real device.
> - The short hitch when the device's rate changes is accepted for now: the null device renders while the voices are rebuilt. Rebuilt voices keep their position but start with fresh DSP state.
> - The device runs on the default shared-mode period and fills all free space of the Windows buffer at each wake. Only 32-bit float mix formats are accepted. A mono device gets the average of left and right.
> - A lost device (a failed call, or no stream event for 2 s) is replaced by the null device and reopened every second. A default change of the console render device reopens at once.
> - There are no scene instances yet, and no `Engine.Audio.Scene`. `Engine.Audio.Schedule` was added.

### 10.4 Media

- Milestone 3 decodes a whole asset to float at load through the existing importers (WAV via dr_libs, FLAC, Vorbis), on a fiber task, never on the device thread.
- Before milestone 3: the importers must report failures ([#434](https://github.com/Heliogrim/Heliogrim-Engine/issues/434)), and `VorbisImporter` must stop writing 16-bit samples into a buffer it labels `eF32` ([#557](https://github.com/Heliogrim/Heliogrim-Engine/issues/557)).
- Hook: voices read media through an interface addressed by media id and chunk index, with a residency setting of which only "resident" is implemented. Voices have an explicit "media not ready" state.

### 10.5 Observability hook

- The device thread records per-block execution time into a fixed-size buffer readable through the return queue. The push stage publishes it as counters of the merged observability layer (W04.2).

> **As built (W38.2, in review, not merged)**: the mixer times each block (up to 64 per returned batch). `Playback::stats` holds them with the latencies from the call and from the seal to the output. The metrics are `audio.block_ns_worst`, `audio.latency_ns` and `audio.batches_deferred`.

## 11. Hooks for Later Work

Kept in the data model now so later work does not need a redesign: definition vs media split with chunk addressing and residency; codec interface; sound instance vs voice; per-source sends to shared buses (shared reverb, Ambisonic bus, baked acoustics); spatializer interface; coarse job graph; any channel count per bus; cook-time metadata slot (loudness, peak, seek table).

## 12. Testing

- Everything below runs on the null device, offline, in a `.Test` bundle.
- Per node: a sine through low-pass/high-pass is attenuated by the expected amount at test frequencies; EQ band gains at centre frequency; FFT EQ matches the equivalent time-domain gain within tolerance; Parametric EQ and the convolution mode of the FFT EQ are checked at and between band centres at 44.1, 48 and 96 kHz; compressor gain reduction matches its ratio above threshold; limiter output never exceeds the ceiling on 4x oversampled peaks; denormal test with a decaying tail stays fast (no denormal stall).
- Compiler: given chains with mixed domains, the reordered chain has the expected (minimal) number of conversions, never crosses a barrier, and renders the same output as the unreordered chain within tolerance.
- Command buffers: an unchanged bank is not re-recorded; two voices of one template share one buffer.
- Editing: a burst of value edits causes no compile; a burst of structural edits during a running compile causes exactly one more, with the latest state; an invalid graph leaves the last good bank playing.
- Instances: with budget N and N+k instances, exactly N render and the virtual ones keep their clock.
- Device thread: no allocation or free during replay (counting allocator in tests).
- Queues: a full ring loses no play or stop; `Live` values keep the newest.
- Source reader: a 44.1 kHz sine played at 48 and 96 kHz keeps its frequency, with aliasing below a stated level.
- Device loss: with a fake device that fails, instances keep their clock and playback resumes.
- Golden output is compared within a tolerance, never bit for bit.
- Cost: worst-case block time is recorded per milestone on an optimised build. **Decided**: 64 voices plus the milestone 4 banks stay under half the device period, counting every block that one wake renders.

## 13. Milestones

The accurate EQ (W38.8) follows milestone 1 and does not block milestone 2: Parametric EQ with solved gains, the convolution mode of the FFT EQ, and the STFT size setting.

1. **Offline core.** Signal model, node interface, sine, gain, low/high-pass, FFT EQ, compiler with domain conversion and reordering, `Const`/`Live` parameters, command buffers and pools, null device, tests. Proves domain handling first.
2. **Audible.** WASAPI backend, device thread, command and return queues, device loss. A sine through the master is heard at 44.1, 48 and 96 kHz.
3. **Scene sound** (first user-visible goal). `AudioSceneSystem`, emitter and listener, resident WAV playback, source reader with rate conversion, attenuator, spatializer, instances and voices.
4. **Full first DSP scope.** Multiband compressor, clipper, limiter, nested mixer banks, sends, in-bank delay compensation, voice-template buffer reuse.

## 14. Decisions and open calls

Answered since the first draft: reordering (Q38.2), delay compensation (Q38.3), one listener, device thread, scene system and bank compilation (Q38.1), spatializer on the emitter, snapshots (2026-12-06).

Calls accepted by the owner from 2026-12-22 to 2026-12-24:

| # | Call | Section |
|---|---|---|
| A1 | For now: `Const` and `Live` parameters; only all-`Const` linear nodes reorder | 7.3 |
| A2 | For now, with the editor and cooked columns: the compiled versus live split | 9.1 |
| A3 | Asset types `SoundGraph` and `MixerBank`, one asset per bank | 9.1 |
| A4 | For now: one sealed command batch per frame instead of a multi-producer queue; `play` starts up to one frame later | 6 |
| A5 | `AffineThread` for lifetime and device control only | 6 |
| A6 | Only the scene with the active listener is heard; camera fallback | 10.2 |
| A7 | Pause behaviour is a setting per bank, scene banks pause and global banks keep playing by default; time dilation leaves pitch alone | 10.2 |
| A8 | Stereo mix through milestone 4 | 10.3 |
| A9 | Device loss continues on the null clock and reopens the default device | 10.3 |
| A10 | 64 real voices by default, configurable (some games use 128), about 5 ms blocks, worst case under half the device period | 7.1, 10.1, 12 |
| A11 | Bundle split and names | 10.3 |
| A12 | Voice chain templates share one recorded buffer, with state per voice; execution expressed as coarse jobs | 9.2, 9.3 |
| A13 | `Sound` as the asset an emitter references, today's `Sound` becomes `SoundClip` | 9.1 |
| A14 | Scene and global banks | 9.1 |
| A15 | Compile at cook time, finalize for the device rate in the client; structural swaps (editor only) crossfade two running banks | 9.1, 9.2 |
| A16 | For now: default shared-mode period, at most 30 ms from command to output; low-latency mode later | 10.3 |
| A17 | 2026-12-24: the biquad Parametric EQ is the accurate EQ and moves ahead of milestone 4 (W38.8) | 8.1 |
| A18 | 2026-12-24: the STFT size is a project audio setting, scaled with the device rate | 7.2 |
| A19 | 2026-12-24: the FFT EQ gets an optional convolution mode with one long filter (W38.8) | 8.1 |
| A20 | 2026-12-25: the STFT EQ is offered as a spectral effect; Parametric EQ for everyday work, convolution EQ for free curves | 8.1 |

Still open, not blocking:

- A sound graph that writes its own multichannel output (spatializer level 3).
- A reader for the STFT size setting; it comes with the device. Nothing outside the tests reads it yet.
- Saving the STFT size setting to a file.
- Large frequency moves in the Parametric EQ can thump (8.1). Running the new cascade unheard before the change is a possible fix, not built.
- The band design of the Parametric EQ has had no patent check.

Decision records: [ADR-0016](../../decisions/adr/0016-audio-block-recording.md) (block recording), [ADR-0017](../../decisions/adr/0017-audio-domain-tagged-signals.md) (domain-tagged signals).

## References

- Exploration and brainstorm log: [audio-dsp.md](audio-dsp-exploration.md)
- Research: [middleware](../../sources/audio-research-middleware.md), [tools and libraries](../../sources/audio-research-tools-libs.md), [optimisation](../../sources/audio-research-optimisation.md)
- Related: [bounding volumes](../actors-and-scene/bounding-volumes.md), [actor archetypes](../actors-and-scene/actor-archetypes-design.md)
- Code: `src/Engine.Audio/`, `src/Engine.Scene/SceneSystem.hpp`, `src/Engine.Scene.Support/SceneSystemTypeMappedRegistry.hpp`, `src/Engine.Physics.Scene/PhysicsSceneSystem.cpp`, `src/Engine.Graphics.Render.Command/`
