# Audio

**Systems**: S38 · **Track** C · **Milestone** M4
**Status**: <span class="hg-status summary">plan</span>. The research for this topic was done in November 2026 and lives in the [audio and DSP exploration](audio-dsp-exploration.md) with its [sources](../../sources/audio-research-middleware.md); the [audio runtime design](audio-runtime-design.md) was approved on 2026-12-23, and its offline core is merged ([system page](../../systems/audio/index.md)). This page places it in the plan.
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).
**Work**: [work packages and owner decisions](work.md).

## Pages

Explorations, designs and reviews for this topic. The [map](../../map.md) lists every page with its type.

| Page | Status | Scope |
|------|--------|-------|
| [Audio runtime](audio-runtime-design.md) | <span class="hg-status design">design</span> approved 2026-12-23 | Sound runtime; follows the audio exploration |
| [Audio and DSP](audio-dsp-exploration.md) | <span class="hg-status exploration">exploration</span> | Middleware, DAW ingestion, live and baked processing |

## Target

A fully integrated sound engine written in the project: a scene system mapping sound components to voices, a compiled DSP graph with domain tags (time versus frequency) and commutativity-driven reordering, hierarchical mixer banks, a spatialiser, a native Windows backend (WASAPI shared-mode event thread; Windows Sonic for 7.1.4 and objects), configurable sample rate (44.1, 48, 96 kHz), bank and streaming support, lock-free command and return queues, observability metrics, game-event integration, and an editor UI for graph composition after the canvas (S42).

## Current state (2026-12-26)

- `Engine.Audio`: WAV, FLAC and Vorbis importers, `Audio` and `AudioFormat` types. Opus is not supported (the design wants it).
- `Engine.Audio.Dsp` and `Engine.Audio.Runtime`: signal graphs, compiler, block replay and an offline null device; see the [system page](../../systems/audio/index.md). There is no device output and no scene sound yet.
- The runtime design covers: instance to control step (audibility score, real and virtual voices), voice with a compiled per-voice chain, bus graph, device thread outside fibers, null device for offline tests, milestone 1 as an in-memory WAV emitter with camera listener, pan and distance, master bus, WASAPI.

## Guidance

- Run it as its own project in three steps as agreed: (1) runtime, (2) game-event and control integration, (3) editor UI after the canvas.
- Dependencies on this plan: the device thread is an affine service of the scheduler (S02); command buffers follow the block-recording decision (record once per graph change, replay per block with a per-block parameter table); the sound scene system reads `WorldPosition` (S07) and `LayerVolume` reverb regions (S29); banks stream through the residency manager (S03); observability metrics go through S04; loaders are reworked with storage.
- Keep the DSP node set from the design for the first scope (multiband compressor, EQ, low and high pass, limiter, spatialiser, attenuators, sine synth, one FFT-domain node to prove domain tags).
- Determinism: audio is client-only; the server never evaluates DSP, but audibility and occlusion queries use the shared bounds service (S44) so gameplay logic can reason about hearing.

## Done when

- The design's milestone 1 plays a scene sound that pans and fades with the camera through WASAPI; the null device runs the same graph in a test and the output is golden-compared.
- The first-scope DSP set runs in a compiled graph with a frequency-domain node reordered by the compiler.
- A cave layer applies its reverb volume; a weather state changes wind and rain beds.

## Open decisions

- A sound graph that writes its own multichannel output (spatializer level 3), not blocking.
