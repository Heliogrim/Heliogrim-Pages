# What Changed in December 2026

**Status**: <span class="hg-status summary">summary</span> of what reached engine `master` between 2026-12-05 (`f4ed2f8db`) and 2026-12-26 (`094d2f3bc`), and of the design decisions that changed on the way. Every row points to the page that holds the text that counts. The day by day log is the [timeline](timeline.md), the state per chunk is the [progress board](progress.md).

## New systems

| System | What it is | Page | PR |
|---|---|---|---|
| World partition | Cells that load and unload around streaming sources, cell packages, the Cells panel | [World partition](../systems/world-partition/index.md) | [#525](https://github.com/Heliogrim/Heliogrim-Engine/pull/525) |
| GPU scene tables | Instance, geometry and material-slot tables with block allocation; nothing uploads them in production yet | [GPU scene tables](../systems/gpu-scene-tables/index.md) | [#583](https://github.com/Heliogrim/Heliogrim-Engine/pull/583) |
| Physics layer | Engine types in front of Jolt, jobs on the fiber scheduler, double positions | [Physics](../systems/physics/index.md) | [#502](https://github.com/Heliogrim/Heliogrim-Engine/pull/502) |
| Import pipeline | Translator, pipeline and factory with an import record; glTF is the first format | [Import pipeline](../systems/import-pipeline/index.md) | [#406](https://github.com/Heliogrim/Heliogrim-Engine/pull/406) |
| Audio core | Signal graphs, compiler and block replay, offline only | [Audio](../systems/audio/index.md) | [#558](https://github.com/Heliogrim/Heliogrim-Engine/pull/558), [#568](https://github.com/Heliogrim/Heliogrim-Engine/pull/568) |
| Deferred changes | One queue type for changes requested now and applied at a fixed point | [Deferred changes](../systems/deferred-changes/index.md) | [#565](https://github.com/Heliogrim/Heliogrim-Engine/pull/565), [#566](https://github.com/Heliogrim/Heliogrim-Engine/pull/566) |
| Observability | Spans, counters, trace file and trace tool | [Observability](../systems/observability/index.md) | [#424](https://github.com/Heliogrim/Heliogrim-Engine/pull/424), [#455](https://github.com/Heliogrim/Heliogrim-Engine/pull/455), [#472](https://github.com/Heliogrim/Heliogrim-Engine/pull/472) |
| Memory | Page pool, arenas and typed allocators for render and reflow | [Memory](../systems/memory/index.md) | [#438](https://github.com/Heliogrim/Heliogrim-Engine/pull/438) |
| Engine modules | Module setup in its own bundle, stop phases between frames | [Engine modules](../systems/engine-modules/index.md) | [#492](https://github.com/Heliogrim/Heliogrim-Engine/pull/492), [#478](https://github.com/Heliogrim/Heliogrim-Engine/pull/478) |
| Compiler cache | C++ modules through a patched sccache, shared between worktrees | [Compiler cache](../guides/compiler-cache.md) | [#507](https://github.com/Heliogrim/Heliogrim-Engine/pull/507), [#585](https://github.com/Heliogrim/Heliogrim-Engine/pull/585) |

## Changed systems

| System | What changed | Page |
|---|---|---|
| Render graph and GPU resources | Frame-safe access, two frames in flight, retire queue, host readback, indirect commands, bindless set, startup checks for features and limits | [Render graph](../systems/render-graph/index.md), [GPU resources](../systems/render-graph/gpu-resources.md) |
| Accel | Compute as a pipeline kind, descriptor arrays with `nonuniform`, `cameraRelative`, `hg::Result` for errors | [Accel](../systems/accel/index.md) |
| Uikit and editor shell | Dock shell, theme tokens, first primitive set, text editing and property fields | [Uikit](../systems/uikit/index.md), [Editor components](../systems/uikit/editor-components.md) |
| Actors | References resolve after a level load, level load time linear in the actor count | [Actors](../systems/actors/index.md) |
| Diagnostics | Storage, import and serialisation report through it | [Diagnostics](../systems/diagnostics/index.md) |
| Package format | Version 2 with append and flip commits | [Package commits](../systems/package-commits/index.md) |
| Scheduler | Fiber pool with free lists per worker | [Fibers and workers](../systems/scheduler/fibers-and-workers.md) |

## Designs that changed direction

"For now" marks an owner ruling that is open to change after a measurement.

| Subject | Before | Now | Text that counts |
|---|---|---|---|
| Material parameter names | glTF names as the engine's own | The engine's own names; OpenPBR is the reference, importers map onto them | [Q16.2](../topics/materials-post/work.md#decisions-2026-11-09) |
| Where a load creates actors | Always in the final domain when it is known | Only if nothing else can see them before the load is accepted; otherwise staged as volatile | [Ruling 51](../topics/actors-and-scene/actor-system.md), amended 2026-12-25 |
| World partition bundles | In `Engine.Level` and `Engine.Level.Schedule` | Own bundles `Engine.Cell`, `.Package` and `.Schedule`; a level holds no cell set | [Design 8.2](../topics/storage-streaming/world-partition-design.md) |
| Freed GPU scene slots | Held back for extra frames | Reused as soon as the freeing frame has finished; readbacks must check the slot's age | [Design 4.4](../topics/render-graph-gpu-driven/gpu-driven-design.md#44-stable-ids-allocation-live-counts-compaction-proposal-owner-call-oc3) |
| Culling of moving instances | GPU-built hierarchy (W15.9) | Flat culling stays, the hierarchy is deferred, for now | [Rulings 20.13.0](../topics/render-graph-gpu-driven/gpu-driven-design.md#20130-rulings-2026-12-20) |
| Local-light culling | Open: froxel lists or tiles with Z-binning | 3D cells with 16-bit light ids, for now | [Rulings 19.14.0](../topics/render-graph-gpu-driven/gpu-driven-design.md#19140-rulings-owner-2026-12-25) |
| Draws per raster bin | Device-generated commands considered | Plain indirect draws; the driver could not be measured | [Rulings 18.15.0](../topics/render-graph-gpu-driven/gpu-driven-design.md#18150-rulings-2026-12-19) |
| GPU times of the culling spike | Used as evidence | Every time before run (k) counts as invalid until it is repeated with optimised shaders | [Spike results](../topics/render-graph-gpu-driven/gpu-driven-spike-results.md#setup) |
| `view_index` in ASL | Uniform | Differs per lane; indexing with it needs `nonuniform` | [Accel Lang design](../topics/accel-lang/accel-lang-design.md#8-w115-b5-nonuniform-descriptor-indices) |
| Audio commands | Multi-producer queue | One sealed batch per frame, for now | [Audio design 14](../topics/audio/audio-runtime-design.md#14-decisions-and-open-calls) |
| Audio filter state | `f32` | `f64`, because `f32` is audibly wrong near 10 Hz | [Audio design 8](../topics/audio/audio-runtime-design.md#8-dsp-node-set-first-scope) |
| Accurate EQ | The STFT EQ | Parametric EQ (merged) and convolution EQ (draft); the STFT EQ is an effect | [Audio design 8.1](../topics/audio/audio-runtime-design.md#81-eq-accuracy) |
| `Sound` asset | The imported audio data | Planned: what an emitter plays; the data becomes `SoundClip` | [Audio design 9.1](../topics/audio/audio-runtime-design.md#91-graph-description) |
| Command line | Parsed by the config provider of the role | Parsed by `Engine.Cli` | [CLI design](../topics/quality-and-process/cli-design.md) |
| C++ compiler cache | C only, expected to work with sccache 0.20 | C and C++ modules, needs a patched sccache | [Compiler cache](../guides/compiler-cache.md) |
