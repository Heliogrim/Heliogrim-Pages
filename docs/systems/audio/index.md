# Audio

**Status**: experimental. Offline core merged 2026-12-24 ([PR #558](https://github.com/Heliogrim/Heliogrim-Engine/pull/558)); the [output](#output) is in review, not merged, and not yet run on real hardware.
**Verified against**: engine commit [`9c06847da`](https://github.com/Heliogrim/Heliogrim-Engine/tree/9c06847da59584e456fbdd87ac9b61edcf1091f3) (`master`), 2026-12-25. Snippets are taken from `NullDeviceTest.cpp`, shortened. The [Output](#output) section describes branch commit `8dea4e4a7`, not `master`.
**Modules**: `Engine.Audio.Dsp`, `Engine.Audio.Runtime`; with the output also `Engine.Audio.Schedule`, `Support.Audio.Win32`
**Related**: [audio topic](../../topics/audio/index.md), [runtime design](../../topics/audio/audio-runtime-design.md), [work packages](../../topics/audio/work.md), [ADR-0016](../../decisions/adr/0016-audio-block-recording.md), [ADR-0017](../../decisions/adr/0017-audio-domain-tagged-signals.md)

## Overview

A graph of audio nodes is compiled once, prepared for one sample rate, and rendered block by block into memory. Use it for tests and offline rendering. On `master` there is no sound output yet; the [output](#output) is in review (W38.2). Scene sounds, buses and asset types follow in W38.3 and W38.4. The importers in `Engine.Audio` are separate and not connected to it.

`Graph` → `compile` → `CompiledGraph` → `finalize` (one format) → `FinalizedGraph` → one `VoiceState` per playing voice → `render` per block

## Quick start

Render one block of a sine:

```cpp
auto pool = memory::PagePool { memory::Tag::eAudio };

auto graph = Graph {};
const auto sine = graph.add(NodeKind::eSine);
graph.connect(sine, graph.add(NodeKind::eOutput));

const auto format = BlockFormat { .sampleRate = 48000u, .blockSize = defaultBlockSize(48000u), .channels = 1u };
const auto finalized = finalize(
	pool,
	make_sptr<const CompiledGraph>(std::move(compile(pool, graph).value())),
	format
);

auto voice = VoiceState { pool, finalized };
setParameter(finalized, voice, sine, 0u, 1000.F);

auto block = std::array<f32, 256> {};
render(finalized, voice, {}, block);
```

`compile` returns a `Result`; check it before `value()` when the graph is not fixed in code.

## Concepts

- **Lifetimes**: the page pool must outlive everything made from it, and the `FinalizedGraph` must outlive its voices' use. A voice works only with the graph it was built from.
- **Blocks**: planar `f32`, all frames of channel 0, then channel 1. The block size is a multiple of 256, at most 4096, with 1 to 8 channels.
- **Domains**: a node works on time samples or on spectral frames (STFT). The STFT size is a field of the format, 1024 points by default, see [EQ nodes](#eq-nodes). The compiler inserts the conversions. Each round trip delays the signal by the STFT size minus the hop: 768 samples at 1024 points and 256-sample hop.
- **Reordering**: the compiler moves constant, linear time-invariant nodes so that a chain needs fewer conversions. Mark a parameter `eLive` or a node bypassable to keep the node in place.
- **Threads**: compile and finalize off the audio thread. `render` takes no locks and allocates nothing. `setParameter` must not overlap `render` on the same voice.

## Nodes

| Node | Domain | Parameters (index order) |
|---|---|---|
| `eInput`, `eOutput` | time | none |
| `eSine` | time | frequency 1 to 20000 Hz, gain -96 to 24 dB (initially -12) |
| `eGain` | time | gain -96 to 24 dB |
| `eLowPass`, `eHighPass` | time | cutoff 10 to 20000 Hz, Q 0.1 to 20 |
| `eSpectralEq` | spectral | ten octave bands from 31.25 Hz to 16 kHz, -24 to 24 dB each |

Values outside the range are clamped; NaN becomes the initial value.

## EQ nodes

Newer than the commit named at the top. `eParametricEq` is on `master` (PR [#568](https://github.com/Heliogrim/Heliogrim-Engine/pull/568)). `eConvolutionEq`, the STFT size in the format and the setting followed with PR [#575](https://github.com/Heliogrim/Heliogrim-Engine/pull/575), merged 2026-12-26. Use one of the two nodes when the set gain must be what is heard; `eSpectralEq` misses it at small STFT sizes. It is meant as a spectral effect, not as a normal EQ ([design 8.1](../../topics/audio/audio-runtime-design.md#81-eq-accuracy), A20). It was called `eFftEq` until PR [#603](https://github.com/Heliogrim/Heliogrim-Engine/pull/603).

| Node | Domain | Parameters (index order) | Delay |
|---|---|---|---|
| `eParametricEq` | time | ten bands of four: type (0 off, the initial value; 1 low shelf, 2 bell, 3 high shelf, 4 notch), frequency 10 to 20000 Hz (band i initially 31.25 x 2^i Hz), gain -24 to 24 dB, Q 0.1 to 20 (initially 1.414) | none |
| `eConvolutionEq` | time | the ten bands of `eSpectralEq` | none |

- **Changing a curve**: both are changed with `prepare` (any thread, may allocate) and `apply` (between blocks), not with `setParameter`, which asserts. `eSpectralEq` is changed the same way.
- **Parametric EQ**: a biquad cascade. The bell gains are solved together so that neighbours do not add up; shelves and notches add on top. The change ramps over one block.
- **Convolution EQ**: one minimum-phase filter of 16384 taps up to 48 kHz, 32768 up to 96 kHz and 65536 above, applied in partitions of the lowest set bit of the block size. A change fades over one block. At 2 channels a voice holds 532608 bytes at 48 kHz / 256 and 1063040 bytes at 96 kHz / 512.
- **STFT size**: `BlockFormat::stftSize`, a power of two from 1024 to 32768 (initially 1024). The hop is a quarter of it, limited to the lowest set bit of the block size. `FinalizedGraph::latency()` replaces `CompiledGraph::latency()`.
- **Setting**: `AudioConfig` in `Engine.Audio.Runtime` reads `cfg::AudioConfigProperty::eStftSize` (`u32`, the size at 48 kHz): powers of two from 1024 to 8192, anything else falls back to `defaultAudioConfig` (1024) without a message. `AudioConfig::format` doubles it above 48 kHz and again above 96 kHz. The editor initialises the key in the project configuration; it is not saved to a file, and nothing outside the tests reads it yet.

Errors per rate, limits, delay and CPU cost: [design 8.1](../../topics/audio/audio-runtime-design.md#81-eq-accuracy).

## Output

In review (W38.2), not merged, not yet run on real hardware.

### Path

1. `Playback::play`, `stop`, `setParameter` and `setParameters` (any thread) stage calls under a spin lock. `play` finalizes the graph on the calling thread and returns an empty handle when 64 instances already play.
2. The `AudioPublish` stage (after `SceneUpdatePostPhysics`) calls `AudioOutput::frame` once per frame: `rebuildForDevice`, then `publish`.
3. `publish` takes back returned batches, frees retired voices there, and seals the staged calls into one `CommandBatch`. There are 8 batches. With none free, the calls stay staged and merge: the newest value wins.
4. `Mixer` (a `BlockSource`, on the device thread) pops batches before a block, renders every voice and sums the stereo mix. A stopped voice ramps down over one block. It hands each batch back through the return queue with block times and the output time.
5. `BlockAdapter` cuts the fixed blocks into the frame counts the device asks for. More than two channels get the mix on front left and right; one channel gets the average.
6. `OutputDriver` runs on the thread `Audio Thread` (an `AffineThread`): one wait and one fill on the rendering device, then the device changes.

### Devices

- `OutputDevice` is the contract. `AudioOutput::devices` lists devices (id, name, default flag), and `open` takes an id. The driver always opens the Windows default.
- `makeWasapiDevice` (`Support.Audio.Win32`): shared mode, event driven, MMCSS "Pro Audio", 32-bit float mix formats only.
- `PacedNullDevice`: silent, takes frames in real time (10 ms period, at most 100 ms owed). It renders whenever the preferred device is missing, lost, or waiting for the mix to reach its sample rate.

### Device loss and reopening

- A failed call, or no stream event for 2 s, counts as loss. The driver closes the device, moves to the null device and tries again every second.
- A change of the default render device closes and reopens at once.
- The interval of a failed attempt counts from the step after it, so a device that starts but never signals gets the full second too.
- Each reason for a missing output is logged once, and again after a frame has played or on a new default device. Nothing is logged once a stream runs.
- A device with another sample rate is opened and asks for that rate. The publish side rebuilds all voices and sends them with the new format; until then the null device renders. Voices keep their position; their DSP state starts fresh. The short hitch is accepted for now.

### Start and stop

The `Audio` core module builds the `AudioOutput` in `setup`, starts it in `start`, stops it in `stop` and frees it in `destroy`. Editor and game engine mount the `AudioPipeline`. Every process that boots the engine opens the output: there is no `hasAudio` yet. The real device is opened by `start`, so automated tests must not start an `Audio` module.

### Threads and the device thread

| Thread | Does |
|---|---|
| any | `play`, `stop`, setters, `requestRate`, `state` |
| one producer (publish stage) | `rebuildForDevice`, `publish`, `stats` |
| `Audio Thread` | driver, mixer, device calls |

While the preferred device keeps playing, a step on the device thread must not allocate, lock or log. Voices are never freed there. Opening, closing and reopening a device happen on this thread too and are outside that rule.

### Measurements

`Playback::stats` holds block times and the latency from the call and from the seal to the output. Metrics: `audio.block_ns_worst`, `audio.latency_ns`, `audio.batches_deferred`. The listening, latency and block cost tests in `Support.Audio.Win32.Test` are disabled by default. The goal is 30 ms command to output at the 99th percentile, counted from the `setParameter` call; it has not been measured on a real device.

### TLA+ models

Both are beside the code in `src/Engine.Audio.Runtime`.

| Model | Covers | Does not cover |
|---|---|---|
| `CommandQueues.tla` | command and return queues, staging, one format change; ownership, no lost play or stop, freeing by the producer only | a second format change, two threads editing, block times and latency, voice limit and slot count, several parameters or curve nodes per instance; liveness with edits only for one instance and one edit |
| `OutputDriver.tla` | device states, loss, reopening, default and rate changes; playing ends up on a device at the mixer's rate | a missing preferred device, channel counts, `BlockAdapter`, `state` and logging, stop and wake, the clock of the reopen interval, batches without a format, the return of batches, memory orders |

## Recipes

### Render a source into memory

Derive from `BlockSource`, overwrite the whole block in `render`, and pass it to an `OfflineDevice`:

```cpp
auto device = OfflineDevice { { .sampleRate = rate, .blockSize = format.blockSize, .channels = 2u } };
const auto result = device.render(source, blocks);
```

The result is planar over its whole length, not block by block.

### Compare with the unreordered graph

Pass `CompileOptions { .reorder = false }` to `compile`. `originalOrder()` and `order()` show the node order before and after.

## Reference

| API | Header |
|---|---|
| `Graph`, `NodeId`, `Parameter` | [`Graph.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/9c06847da59584e456fbdd87ac9b61edcf1091f3/src/Engine.Audio.Dsp/Graph.ccm) |
| `compile`, `CompiledGraph`, `CompileError`, `CompileOptions` | [`Compiler.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/9c06847da59584e456fbdd87ac9b61edcf1091f3/src/Engine.Audio.Dsp/Compiler.ccm) |
| `finalize`, `FinalizedGraph` | [`Finalize.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/9c06847da59584e456fbdd87ac9b61edcf1091f3/src/Engine.Audio.Dsp/Finalize.ccm) |
| `VoiceState`, `setParameter`, `render`, `ScopedFlushDenormals` | [`Executor.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/9c06847da59584e456fbdd87ac9b61edcf1091f3/src/Engine.Audio.Dsp/Executor.ccm) |
| `BlockSource`, `OfflineDevice` | [`Device.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/9c06847da59584e456fbdd87ac9b61edcf1091f3/src/Engine.Audio.Runtime/Device.ccm), [`NullDevice.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/9c06847da59584e456fbdd87ac9b61edcf1091f3/src/Engine.Audio.Runtime/NullDevice.ccm) |

## Performance

Low-pass, FFT EQ, low-pass, FFT EQ, one stereo voice at 48 kHz with 256 frames (5333 µs per block). RelWithDebInfo, Ryzen 9 5900X, 20 runs of 10 s per option on a desktop in use, measured before the filter state changed to `f64`.

| Reordering | Median of the run medians | Worst block |
|---|---|---|
| on | 35.8 µs | 2110 µs |
| off | 63.1 µs | 2121 µs |

In 4 of the 40 runs the worst block took about 2 ms, otherwise it stayed below 330 µs. The cause was not traced.

## Limits and known issues

- **The FFT EQ misses its curve** where neighbouring low bands differ strongly, most at 96 kHz ([design 8.1](../../topics/audio/audio-runtime-design.md#81-eq-accuracy)). Use the Parametric EQ where the gain must be exact (the STFT size of the project setting scales with the rate, so 96 kHz behaves like 48 kHz).
- **Parametric EQ**: steep shelves miss the analog curve by up to 3.1 dB, a notch by up to 2.8 dB beside it at 20 kHz (44.1 kHz), close bells with opposite gains can be unsolvable without a report, bells, high shelves and notches above half the rate are off (a low shelf is held at 0.49 of it), and large moves in one update can thump.
- **Parallel paths with different latency are not aligned** and mix apart by the delay of their STFT round trips: one round trip is the STFT size minus the hop, so it depends on the size set and the sample rate (768 samples at the default size and 48 kHz). Delay compensation is part of W38.4.

## Changing

A new node needs a `NodeKind`, a row in the table in `Node.cpp`, and its kernel under `Node/`. Tests: `Heliogrim-Engine.Audio.Dsp.Test` and `Heliogrim-Engine.Audio.Runtime.Test`. `Executor.RenderDoesNotAllocate` runs only in a build with `HELIOGRIM_ALLOC_GATE=ON`.
