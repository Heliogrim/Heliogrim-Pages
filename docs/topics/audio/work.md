# Work: Audio

**Systems** S38 · **Issues** [#118](https://github.com/Heliogrim/Heliogrim-Engine/issues/118) · **Track** C · **Milestone** M4 (milestones 1 and 2 of the design can run earlier)
**Status**: <span class="hg-status summary">plan</span>. Work breakdown for [Audio](index.md). The runtime design is approved and the offline core (W38.1) is merged, the audible output (W38.2) is in review and not merged; of W38.8 the Parametric EQ is merged, the convolution EQ and the STFT size setting are not.
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).

## Cross-reference

| Existing page | What it already settles | Still open or in tension |
|---|---|---|
| [Audio runtime design](audio-runtime-design.md) (approved 2026-12-23) | Intent, goals, anti-goals, signal model with domain tags and commutativity, first-scope DSP node set, graph compilation and block-recorded command buffers, instances versus voices, scene integration as a `SceneSystem`, WASAPI device thread outside fibers, null device, media hooks, test plan, four milestones | Only a sound graph that writes its own multichannel output (spatializer level 3) |
| [Audio and DSP exploration](audio-dsp-exploration.md) | Research digest (middleware, tools, optimisation), owner corrections | Closed by the design, approved 2026-12-23 |
| Audio brainstorm memory (2026-11-03) | Owner decisions: own system, scene sound first, configurable rates incl. 96 kHz, block recording with cached sub-buffers, first scope includes one frequency-domain node, observability only as a hook, split into runtime, game-event integration, editor UI after the canvas | Nothing contradicting the plan |
| [Concurrency work](../concurrency-fibers/work.md) W02.3 | `AffineThread` seam | Resolves design question "device thread versus scheduler": the device thread is an affine service, its callback never enters the scheduler |
| [Storage work](../storage-streaming/work.md) | Residency manager | Bank streaming and the "media not ready" voice state |
| [Terrain work](../terrain/work.md) S29 | `LayerVolume` | Reverb regions |
| [Volumetrics work](../volumetrics-weather/work.md) S32 | Weather state | Wind and rain beds |
| [Vector UI work](../vector-ui-uikit/work.md) S42 | Canvas | Graph editor UI waits for it |

## Architecture

- **Bundles** (from the design): `Engine.Audio` (named `Engine.SFX` until W10.3) keeps importers and adds `Engine.Audio.Dsp` (signal model, nodes, compiler, command buffers), `Engine.Audio.Runtime` (instances, voices, buses, device interface, null device), `Support.Audio.Win32` (device thread), `Engine.Audio.Scene` (`AudioSceneSystem`), later `Editor.Audio` (graph composition, mixer view).
- **Provides**: scene sound, mixer banks, DSP graph, device output; audibility queries for gameplay.
- **Consumes**: `AffineThread` (S02), `WorldPosition` (S07), residency (S03), `LayerVolume` (S29), `WeatherState` (S32), bounds query service (S44), spans hook (S04), canvas (S42) for the editor.

## Code design

The design page holds the code design. Additions that the battle plan requires:

| Addition | Contract |
|---|---|
| Device thread as `AffineThread` client | The WASAPI event thread is created through the S02 seam; its inbox carries only device control, block traffic uses lock-free rings; nothing in the callback touches the scheduler. |
| `MediaResidency` | The "resident only" hook binds to `ResidencyManager` class `Audio`; chunk requests go through `IoQueue`. |
| `ReverbRegionProvider` | Reads `activeVolume(WorldPosition)` from S29 and selects the bus send. |
| `WeatherBedProvider` | Reads `WeatherState` and drives wind and rain bed parameters. |
| `AudibilityQuery` | Uses the shared bounds and physics query services for occlusion; exposed to gameplay without DSP. |
| Observability hook | The per-block timing buffer becomes S04 counters. The [counter API](../../systems/observability/index.md) exists; the hook is not built. |

## Work chunks

### W38.0 Close the design: builder check, open questions, approval · design · done 2026-12-23

- **Result**: [Audio runtime design](audio-runtime-design.md), approved by the owner after a builder check (calls A1 to A16, section 14). [ADR-0016](../../decisions/adr/0016-audio-block-recording.md) and [ADR-0017](../../decisions/adr/0017-audio-domain-tagged-signals.md) written.
- **Questions**: Q38.1, Q38.2, Q38.3 (all decided, see Decisions).

### W38.1 Implement design milestone 1 (offline core) · execute · done 2026-12-24 (on `master`, [#558](https://github.com/Heliogrim/Heliogrim-Engine/pull/558))

- **Done when**: nodes, compiler with reordering, command buffers and pools, null device, all design section 12 tests of this milestone pass.
- **Result**: `Engine.Audio.Dsp` and `Engine.Audio.Runtime`; system page: [Audio](../../systems/audio/index.md). The null device renders offline only; the timer-paced mode moved to W38.2, where device loss needs it.

### W38.2 Implement design milestone 2 (audible, WASAPI) · execute · after W38.1, W02.3

- **Done when**: a sine through the master is heard at 44.1, 48 and 96 kHz; device thread runs as an affine service; the null device also runs paced by a timer and takes over when the device is lost.
- **Status**: in review, not merged; not yet run on real hardware. Branch commits `8cef21c21..8dea4e4a7`. As built: [Audio](../../systems/audio/index.md#output); differences from the design: notes in [the design](audio-runtime-design.md).
- **Built**: publish stage (`Engine.Audio.Schedule`), command and return queues, playback and mixer, output driver on an affine thread, WASAPI device (`Support.Audio.Win32`), timer-paced null device, reopening after device loss and a default change, device listing and open by id, output started by the engine, TLA+ models of the queues and the driver, listening and latency tests (disabled by default).
- **Left**: the listening check at 44.1, 48 and 96 kHz, unplugging the device, and the latency measurement on a real device. The goal is 30 ms at the 99th percentile, counted from the `setParameter` call; a miss is reported with its parts and the goal stays.
- **Goes to later items**: the first user of the output (scene sounds, W38.3); gating the module by `hasAudio` ([W58.2](../build-and-deploy/work.md)); an editor setting and saved configuration for the device (until then the Windows default device is used); `IAudioClient3` low-latency periods (design 10.3); the short hitch when the device's rate changes, accepted for now.

### W38.3 Implement design milestone 3 (scene sound) · execute · after W38.2

- **First step**: rename the `Sound` asset to `SoundClip` and add the new `Sound` (design 9.1); check for saved sound assets and open branches first. The importers must report failures ([#434](https://github.com/Heliogrim/Heliogrim-Engine/issues/434)) and `VorbisImporter` must write the format it declares ([#557](https://github.com/Heliogrim/Heliogrim-Engine/issues/557)).
- **Done when**: a scene sound pans and fades with the camera; the null device golden-compares the same graph.

### W38.4 Implement design milestone 4 (full first DSP scope, banks, sends) · execute · after W38.3, W38.8

### W38.5 Game-event and control integration design · design · after W38.3, W09.1

- **Goal**: the second project from the split: events, parameters, states, switches as reflected assets; control from gameplay and the editor.
- **Output**: `architecture/audio-events-design.md`; plan.
- **Questions**: Q38.4.

### W38.6 Implement events, reverb regions, weather beds, bank streaming · execute · after W38.5, W29.2, W32.2, W03.4

- **Done when**: a cave layer applies its reverb; a weather state changes wind and rain beds; banks stream through residency.

### W38.7 Editor audio UI design and implementation · design then execute · after W42.3, W43.2

### W38.8 Accurate EQ: biquad Parametric EQ, FFT EQ convolution mode, STFT size setting · execute · done 2026-12-26 (on `master`, [#568](https://github.com/Heliogrim/Heliogrim-Engine/pull/568) and [#575](https://github.com/Heliogrim/Heliogrim-Engine/pull/575))

- **Status** (2026-12-26): implemented, measured and merged. Values: [design 8.1](audio-runtime-design.md#81-eq-accuracy).
- **Merged, PR [#568](https://github.com/Heliogrim/Heliogrim-Engine/pull/568)**: the Parametric EQ with solved gains, `prepare` / `apply` for curve changes off the audio thread, and the review points from W38.1.
- **Done, PR [#575](https://github.com/Heliogrim/Heliogrim-Engine/pull/575)**: the STFT size in the format, the convolution EQ, the project setting, and the CPU and delay measurement on an optimised build.
- **Left for later**: a reader for the setting, which nothing outside the tests reads yet (it comes with the device; `AudioOutput` reads it on the W38.2 branch, not merged); saving the setting to a file.
- **Goal**: the applied gain matches the set gain ([design 8.1](audio-runtime-design.md#81-eq-accuracy)). Next audio chunk after W38.1.
- **First step**: measure CPU cost and delay of the convolution mode on an optimized build, then choose filter length and partition size.
- **Done when**: the Parametric EQ solves its band gains for overlap and passes tests at and between the band centres at 44.1, 48 and 96 kHz; the convolution mode stays under 1 dB error at the band centres at the same rates, is tested between them, and changes its curve without a click; the STFT size is a project setting that scales with the device rate; delay and CPU cost per STFT size are measured on an optimized build.
- **Order**: Parametric EQ first, then the convolution mode.
- **From the W38.1 review** (minor): share the "all values finite" test helper, which exists three times; check a normal signal after the filter overload, and each half of the reset condition; decide whether the filter state is also checked inside a block.

## Decisions (2026-11-09)

| ID | Decision |
|---|---|
| Q38.2 | Constant-parameter nodes only are reorderable in the first version; optimiser passes that handle smoothed gains can be added later. |
| Q38.1 | Approved: one listener in milestone 1; the device thread outside the fiber scheduler (an affine thread with lock-free queues, as planned in Batch 1); graph data compiled per bank, with the caveat that live mixing and reaction must stay possible, so W38.0 states the split between what is compiled into a bank and what stays live; `AudioSceneSystem` as the third system in the game scene is explicitly encouraged. Multi-listener means several hearing points (split-screen, editor preview), not speaker layout, and stays a hook. The graph description is an asset; W38.0 settles only its granularity (own asset type, compiled into banks at cook). |
| Q38.3 | Delay compensation within a bank in milestone 4, every node reporting its latency; cross-bank compensation later, once a real bank layout shows comb filtering on parallel buses. |
| Q38.4 | Events plus parameters plus states, with states scopable to a game object (covers switches such as footstep surface). Beat-quantised triggers come later with interactive music; game-sync inheritance across object owners is approximated later through reflection lookup, not part of the event surface. |

## Questions for the owner

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q38.1 | Approve the design's proposals as written (one listener in milestone 1, device thread outside fibers, graph as data compiled per bank, `AudioSceneSystem` third in `GameScene`)? | W38.0 | Approve; multi-listener stays a hook |
| Q38.2 | Reordering of nodes with smoothed (time-varying) gains: allowed, or only constant-parameter nodes reorder? | W38.0 | Constant-parameter nodes only in the first version |
| Q38.3 | Delay compensation across banks: in scope for milestone 4 or later? | W38.0 | Later, with a measured latency report in milestone 4 |
| Q38.4 | Event model: Wwise-style events, switches, states and RTPCs, or a smaller event plus parameter set? | W38.5 | Events plus parameters plus states; switches as a parameter kind |
