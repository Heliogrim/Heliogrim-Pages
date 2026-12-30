# Site Map

**Status**: <span class="hg-status summary">generated</span> by `python -I tools/map.py` (CI runs it before every build); do not edit by hand. One line per page. Type comes from the folder and file name, status from the page's own Status line. Decisions are indexed in the [decision register](decisions/index.md); for where an id is defined, run `python tools/related.py --id W38.2`.

## Systems: as built, how to use

| Page | Type | Status | Topic |
|---|---|---|---|
| [ASL Language](systems/accel/asl.md) | system | experimental |  |
| [Accel Compiler Integration](systems/accel/compiler.md) | system | experimental |  |
| [Accel Shader Toolchain](systems/accel/index.md) | system | experimental |  |
| [Accel IR and Passes](systems/accel/ir.md) | system | experimental |  |
| [Actors and Components](systems/actors/index.md) | system | experimental |  |
| [Animation Pipeline](systems/animation-pipeline/index.md) | system | planned |  |
| [Audio](systems/audio/index.md) | system | experimental |  |
| [Deferred Changes](systems/deferred-changes/index.md) | system | implemented for requests (`ApplyQueue`), merged 2026-12-25 with PR #566; the scene queue fix came wi … |  |
| [Diagnostics](systems/diagnostics/index.md) | system | experimental |  |
| [Engine Modules](systems/engine-modules/index.md) | system | implemented for registration, ordering, module access and the stop phases |  |
| [Text and Type Conventions](systems/engine-modules/text-and-types.md) | system | implemented |  |
| [GPU Scene Tables](systems/gpu-scene-tables/index.md) | system | experimental |  |
| [GPU Test Harness](systems/gpu-test-harness/index.md) | system | experimental |  |
| [Import Pipeline](systems/import-pipeline/index.md) | system | experimental |  |
| [Systems](systems/index.md) | system |  |  |
| [Materials](systems/materials/index.md) | system | experimental (assets and compile path, merged 2026-12-27; nothing draws with them yet) |  |
| [Memory](systems/memory/index.md) | system | implemented for render recording and reflow; PR #438, merged 2026-12-15 (24 commits, tip `5bc5d7b8a` … |  |
| [Micropoly Renderer](systems/micropoly-renderer/index.md) | system | planned |  |
| [Observability (tracing)](systems/observability/index.md) | system | implemented for spans, counters, the trace file, capture control, the `Heliogrim-Tool.Trace` convert … |  |
| [Package commits](systems/package-commits/index.md) | system | implemented (Windows; merged 2026-11-28) |  |
| [Physics](systems/physics/index.md) | system | implemented for boxes and spheres, queries, contact records and body tiers; merged 2026-12-20 with P … |  |
| [Reactors: A Guide for Game Code (W02.18)](systems/reactors/guide.md) | system | guide, written 2026-11-29 for readers who were not part of the design |  |
| [Reactors](systems/reactors/index.md) | system | experimental (core only: registration, build pass, record path, barrier; no stage runner, no schedul … |  |
| [GPU Resources and Frames in Flight](systems/render-graph/gpu-resources.md) | system | implemented on `master`. The GPU scene tables that will use the indirect draws and the bindless set  … |  |
| [Render Graph](systems/render-graph/index.md) | system | implemented (v2 on `master`) |  |
| [Affine Threads](systems/scheduler/affine-threads.md) | system | implemented |  |
| [Scheduler Reference Measurements](systems/scheduler/benchmarks.md) | system | reference |  |
| [Fibers and Workers](systems/scheduler/fibers-and-workers.md) | system | implemented |  |
| [Promise and Future](systems/scheduler/futures.md) | system | implemented |  |
| [Fiber Scheduler](systems/scheduler/index.md) | system | implemented |  |
| [Lanes and Priority](systems/scheduler/lanes.md) | system | implemented |  |
| [Task Graph and Frame Runner](systems/scheduler/task-graph.md) | system | implemented |  |
| [Waitables and Locks](systems/scheduler/waitables.md) | system | implemented |  |
| [Storage](systems/storage/index.md) | system | implemented for synchronous reads and writes, and since PR #180 (merged into `feat/wip` 2026-11-16,  … |  |
| [System Page Template](systems/template.md) | template | implemented \| experimental \| planned |  |
| [Editor Components](systems/uikit/editor-components.md) | system | implemented |  |
| [Uikit](systems/uikit/index.md) | system | implemented for the runtime core (incremental layout, phase-typed invalidation), routing and focus,  … |  |
| [World Partition Cells](systems/world-partition/index.md) | system | experimental, first slice, merged 2026-12-26 with PR #525 |  |

## Topics: research, work, explorations, designs

| Page | Type | Status | Topic |
|---|---|---|---|
| [ISA Measurement Loop (Exploration)](topics/accel-lang/accel-isa-measurement-exploration.md) | exploration | exploration, phase 1 desk study, written 2026-12-15, phase 1 accepted (owner, 2026-12-16) | accel-lang |
| [Accel Lang (Design)](topics/accel-lang/accel-lang-design.md) | design | design record, written 2026-11-13, section 7 (SPIR-V backend, W11.2) added 2026-11-16 (work chunk W1 … | accel-lang |
| [Accel Lang: Shader Language, IR, Pipeline Kinds, Variant Cache, JIT](topics/accel-lang/index.md) | hub | plan | accel-lang |
| [Variant and Pipeline Cache (Design)](topics/accel-lang/pipeline-cache-design.md) | design | design accepted by the owner 2026-11-27 (Q13.2-Q13.7 decided as recommended) | accel-lang |
| [Pipeline Kinds (Design)](topics/accel-lang/pipeline-kinds-design.md) | design | accepted as the base for Plan 1 (W12.1, owner 2026-12-08); Plan 1 merged 2026-12-10 as engine PR #42 … | accel-lang |
| [Research: Accel Lang, Shader IR, Variants, Pipeline Cache](topics/accel-lang/research.md) | research | research | accel-lang |
| [Work: Accel Lang, Pipeline Kinds, Variant Cache, JIT](topics/accel-lang/work.md) | work | plan | accel-lang |
| [ACS Pool and Storage: a Handle and a Space for Every Actor (Exploration, W02.20)](topics/actors-and-scene/acs-storage-exploration.md) | exploration | exploration, 2026-11-30, autonomous run; chunk split rewritten 2026-12-01 for owner rulings 44 to 54 … | actors-and-scene |
| [Sealed Actor Archetypes (Design)](topics/actors-and-scene/actor-archetypes-design.md) | design | design, approved 2026-11-03 | actors-and-scene |
| [Actor System (Exploration)](topics/actors-and-scene/actor-system.md) | exploration | exploration | actors-and-scene |
| [Bounding Volumes and Spatial Queries (Exploration)](topics/actors-and-scene/bounding-volumes.md) | exploration | exploration | actors-and-scene |
| [NPC Brain Tick (Exploration)](topics/actors-and-scene/brain-tick-exploration.md) | exploration | exploration, written 2026-12-07 | actors-and-scene |
| [Actors and Scene](topics/actors-and-scene/index.md) | hub | plan | actors-and-scene |
| [Pointer Sets for Small and Medium Datasets (Exploration)](topics/actors-and-scene/pointer-sets-exploration.md) | exploration | closed (2026-11-04) | actors-and-scene |
| [Cross-Actor Mutation: Tick Rule, Sends and Reactors (Design, W02.18)](topics/actors-and-scene/reactor-design.md) | design | design, written 2026-11-29 from the owner's rulings 1 to 42 in actor system 4.5 (work chunk W02.18) | actors-and-scene |
| [How scene change numbers work](topics/actors-and-scene/scene-change-numbers.md) | exploration | explanation | actors-and-scene |
| [How Scene Changes Are Recorded: Options and Cost (Exploration, W02.21)](topics/actors-and-scene/scene-change-options-exploration.md) | exploration | exploration written 2026-12-28 | actors-and-scene |
| [Scene Change Stream (Design, W02.21)](topics/actors-and-scene/scene-change-stream-design.md) | design | design accepted 2026-12-27 (owner, for now, as a starting point; work chunk W02.21) | actors-and-scene |
| [Scene Layer and Spatial Index (Exploration)](topics/actors-and-scene/scene-layer-exploration.md) | exploration | exploration | actors-and-scene |
| [Animation](topics/animation/index.md) | hub | plan | animation |
| [Research: Animation](topics/animation/research.md) | research | research | animation |
| [Work: Animation](topics/animation/work.md) | work | plan | animation |
| [Audio and DSP (Exploration)](topics/audio/audio-dsp-exploration.md) | exploration | exploration | audio |
| [Audio Runtime (Design)](topics/audio/audio-runtime-design.md) | design | design, approved by the owner 2026-12-23 (W38.0) | audio |
| [Audio](topics/audio/index.md) | hub | plan | audio |
| [Research: Audio](topics/audio/research.md) | research | research | audio |
| [Work: Audio](topics/audio/work.md) | work | plan | audio |
| [Game-Project Build System, Packaging and Headless Roles](topics/build-and-deploy/index.md) | hub | plan | build-and-deploy |
| [Process Roles (Design)](topics/build-and-deploy/process-roles-design.md) | design | Proposal, draft 2026-12-03, revised after the builder check and after verification round 2 the same  … | build-and-deploy |
| [Research: Build System, Packaging and Headless Roles](topics/build-and-deploy/research.md) | research | research | build-and-deploy |
| [Work: Game-Project Build System and Headless Roles](topics/build-and-deploy/work.md) | work | plan | build-and-deploy |
| [Affine Threads (Design)](topics/concurrency-fibers/affine-thread-design.md) | design | design, draft 2026-11-09 (work chunk W02.3, issue #84) | concurrency-fibers |
| [Deferred Changes (Design, W02.22)](topics/concurrency-fibers/deferred-apply-design.md) | design | design accepted 2026-12-25 (work chunk W02.22) | concurrency-fibers |
| [Fiber Scheduler Iteration (Exploration)](topics/concurrency-fibers/fiber-scheduler-exploration.md) | exploration | exploration | concurrency-fibers |
| [Focus-Dependent Worker Priority (Design)](topics/concurrency-fibers/focus-worker-priority-design.md) | design | design Proposal, draft 2026-12-03, fix round 1 applied 2026-12-03, waiting for owner acceptance | concurrency-fibers |
| [Concurrency: Fibers, Task Graph and Thread Bridges](topics/concurrency-fibers/index.md) | hub | plan | concurrency-fibers |
| [Scheduler Lanes and Priority (Design)](topics/concurrency-fibers/lane-policy-design.md) | design | design, accepted by the owner on 2026-11-18 as the starting point to iterate on (work chunk W02.14,  … | concurrency-fibers |
| [Scheduler Lanes and Priority (Exploration)](topics/concurrency-fibers/lane-policy-exploration.md) | exploration | exploration | concurrency-fibers |
| [Scheduler Lanes and Priority (Owner Review)](topics/concurrency-fibers/lane-policy-review.md) | review | closed 2026-11-19 | concurrency-fibers |
| [Promise and Future Rework (Design)](topics/concurrency-fibers/promise-future-design.md) | design | design, draft 2026-11-08 | concurrency-fibers |
| [Research: Concurrency, Fibers and Task Graph](topics/concurrency-fibers/research.md) | research | research | concurrency-fibers |
| [Scheduler Waitables, Parking and Fiber Sync Primitives (Design)](topics/concurrency-fibers/scheduler-waitable-design.md) | design | design, draft 2026-11-08 (work chunk W02.1, issues #84, #157, #77) | concurrency-fibers |
| [Task Graph (Design)](topics/concurrency-fibers/task-graph-design.md) | design | design, draft 2026-11-11, independently reviewed 2026-11-12 (work chunk W02.4, issue #84) | concurrency-fibers |
| [Work: Concurrency, Fibers, Task Graph](topics/concurrency-fibers/work.md) | work | plan | concurrency-fibers |
| [Worker Policy (Design)](topics/concurrency-fibers/worker-policy-design.md) | design | design, draft 2026-11-13 (work chunk W02.8, issue #84) | concurrency-fibers |
| [Import Pipeline (Design)](topics/dcc-plugins-vcs/import-pipeline-design.md) | design | W49.1, written 2026-12-05, **accepted 2026-12-05**. Owner calls 1 to 11 ruled on 2026-12-05 (section … | dcc-plugins-vcs |
| [DCC Live Link, Plugins and VCS Integration](topics/dcc-plugins-vcs/index.md) | hub | plan | dcc-plugins-vcs |
| [Research: DCC Live Link, Plugins and VCS](topics/dcc-plugins-vcs/research.md) | research | research | dcc-plugins-vcs |
| [Work: DCC Live Link, Plugins, VCS](topics/dcc-plugins-vcs/work.md) | work | plan | dcc-plugins-vcs |
| [Crash Handling (Exploration)](topics/diagnostics-and-crash/crash-handling-exploration.md) | exploration | exploration, written 2026-12-03, waiting for owner review | diagnostics-and-crash |
| [Diagnostics (Design)](topics/diagnostics-and-crash/diagnostics-design.md) | design | design, accepted 2026-11-14 (draft 2026-11-13) | diagnostics-and-crash |
| [Diagnostics, Observability and Crash Handling](topics/diagnostics-and-crash/index.md) | hub | plan | diagnostics-and-crash |
| [Observability: Spans, Trace Rings and Trace File (Design)](topics/diagnostics-and-crash/observability-design.md) | design | design, written 2026-12-03, **accepted by the owner 2026-12-09**, rulings folded in (section 2) (wor … | diagnostics-and-crash |
| [Observability and Profiling (Exploration)](topics/diagnostics-and-crash/observability-exploration.md) | exploration | exploration | diagnostics-and-crash |
| [Research: Diagnostics, Observability and Crash Handling](topics/diagnostics-and-crash/research.md) | research | research | diagnostics-and-crash |
| [Work: Diagnostics, Observability, Crash Handling](topics/diagnostics-and-crash/work.md) | work | plan | diagnostics-and-crash |
| [Editor Tool Screens (Exploration)](topics/editor-ui/editor-tools-exploration.md) | exploration | exploration, autonomous design run 2026-12-01, reviewed by the owner in rounds up to 2026-12-05 | editor-ui |
| [Editor UI Screens (Design)](topics/editor-ui/editor-ui-design.md) | design | design, screens accepted by the owner 2026-11-29 and 2026-11-30 | editor-ui |
| [Editor UI and UX (Exploration)](topics/editor-ui/editor-ui-exploration.md) | exploration | exploration | editor-ui |
| [Editor UI Design](topics/editor-ui/index.md) | hub | plan | editor-ui |
| [Editor Workflows: Picking and Gizmos, Actions and Undo, Asset Search, Test Automation](topics/editor-workflows/index.md) | hub | plan | editor-workflows |
| [Editor Startup, New Levels and the Viewport's View](topics/editor-workflows/level-startup-design.md) | design | direction accepted by the owner 2026-12-28; details marked **Proposal** are open | editor-workflows |
| [Play, Pause and Stop in the Editor](topics/editor-workflows/play-state-design.md) | design | design accepted by the owner 2026-12-28; points marked **Builder's call** were not discussed one by  … | editor-workflows |
| [Research: Editor Workflows](topics/editor-workflows/research.md) | research | research | editor-workflows |
| [Work: Editor Workflows: Picking and Gizmos, Actions v2, Asset Search, Test Automation](topics/editor-workflows/work.md) | work | plan | editor-workflows |
| [Engine Loop (Exploration)](topics/engine-loop/engine-loop-exploration.md) | exploration | exploration | engine-loop |
| [Engine Stop Teardown (Exploration)](topics/engine-loop/engine-stop-teardown-exploration.md) | exploration | closed | engine-loop |
| [Frame Pacing (Exploration)](topics/engine-loop/frame-pacing-exploration.md) | exploration | exploration, written 2026-12-03, waiting for owner review | engine-loop |
| [Frame-Safe Resource Access (Design)](topics/engine-loop/frame-safety-design.md) | design | design, draft 2026-12-04 | engine-loop |
| [Engine Loop and Frame](topics/engine-loop/index.md) | hub | plan | engine-loop |
| [Topics](topics/index.md) | index |  |  |
| [Input System](topics/input/index.md) | hub | plan | input |
| [Input Backends (Exploration)](topics/input/input-exploration.md) | exploration | closed 2026-11-09 | input |
| [Input v2 (Design)](topics/input/input-v2-design.md) | design | W39.1, written 2026-12-03, waiting for owner acceptance | input |
| [Research: Input System](topics/input/research.md) | research | research | input |
| [Work: Input v2](topics/input/work.md) | work | plan | input |
| [Localisation](topics/localization/index.md) | hub | plan | localization |
| [Research: Localisation](topics/localization/research.md) | research | research | localization |
| [Work: Localisation](topics/localization/work.md) | work | plan | localization |
| [Materials, Emissive, Transparency and Post-Processing](topics/materials-post/index.md) | hub | plan | materials-post |
| [Material system v2 (W16.1)](topics/materials-post/material-v2-design.md) | design | accepted by the owner 2026-12-26; the items marked **Default** are accepted for now | materials-post |
| [Post-processing chain design](topics/materials-post/post-processing-design.md) | design | design | materials-post |
| [Research: Materials v2, Transparency and Post-Processing](topics/materials-post/research.md) | research | research | materials-post |
| [Work: Materials v2, Transparency, Post-Processing](topics/materials-post/work.md) | work | plan | materials-post |
| [Micropolygon and Virtualised Geometry](topics/micropolygon/index.md) | hub | plan | micropolygon |
| [Research: Micropolygon and Virtualised Geometry](topics/micropolygon/research.md) | research | research | micropolygon |
| [Work: Micropolygon and Virtualised Geometry](topics/micropolygon/work.md) | work | plan | micropolygon |
| [Navigation at Open-World Scale](topics/navigation/index.md) | hub | plan | navigation |
| [Navmesh Library Fit (Exploration)](topics/navigation/navigation-exploration.md) | exploration | closed 2026-11-09 | navigation |
| [Research: Navigation](topics/navigation/research.md) | research | research | navigation |
| [Work: Navigation](topics/navigation/work.md) | work | plan | navigation |
| [Agent and Player Synchronisation (Exploration)](topics/networking-mmo/agent-sync-exploration.md) | exploration | exploration | networking-mmo |
| [Networking, Replication, MMO Server Mesh, Determinism and Replay](topics/networking-mmo/index.md) | hub | plan | networking-mmo |
| [Research: Networking, Replication, MMO Server Mesh, Determinism and Replay](topics/networking-mmo/research.md) | research | research | networking-mmo |
| [Work: Networking Transport, Replication, Server Mesh, Determinism and Replay](topics/networking-mmo/work.md) | work | plan | networking-mmo |
| [Ocean and Fluid Dynamics](topics/ocean-fluids/index.md) | hub | plan | ocean-fluids |
| [Research: Ocean and Fluids](topics/ocean-fluids/research.md) | research | research | ocean-fluids |
| [Work: Ocean and Fluids](topics/ocean-fluids/work.md) | work | plan | ocean-fluids |
| [Particles and Foliage](topics/particles-foliage/index.md) | hub | plan | particles-foliage |
| [Research: Particles and Foliage](topics/particles-foliage/research.md) | research | research | particles-foliage |
| [Work: Particles and Foliage](topics/particles-foliage/work.md) | work | plan | particles-foliage |
| [Physics and Cloth](topics/physics-cloth/index.md) | hub | plan | physics-cloth |
| [Jolt Build Options and Job Bridge (Exploration)](topics/physics-cloth/physics-exploration.md) | exploration | exploration | physics-cloth |
| [Physics v2: Wrapper Layer with Jolt Behind It (Design)](topics/physics-cloth/physics-v2-design.md) | design | design | physics-cloth |
| [Research: Physics v2 and Cloth](topics/physics-cloth/research.md) | research | research | physics-cloth |
| [Work: Physics v2 and Cloth](topics/physics-cloth/work.md) | work | plan | physics-cloth |
| [Procedural Generation](topics/procedural-generation/index.md) | hub | plan | procedural-generation |
| [Research: Procedural Generation](topics/procedural-generation/research.md) | research | research | procedural-generation |
| [Work: Procedural Generation](topics/procedural-generation/work.md) | work | plan | procedural-generation |
| [CI Design](topics/quality-and-process/ci-design.md) | design | design written 2026-12-03, waiting for owner acceptance | quality-and-process |
| [CLI Foundation Design](topics/quality-and-process/cli-design.md) | design | implemented (PR #562, merged 2026-12-26) | quality-and-process |
| [Coding Standard Design](topics/quality-and-process/coding-standard-design.md) | design | design, written 2026-12-03, waiting for owner acceptance | quality-and-process |
| [C++ Modules (Design)](topics/quality-and-process/cxx-modules-design.md) | design | implemented | quality-and-process |
| [Engine Module Access (Design)](topics/quality-and-process/engine-module-access-design.md) | design | implemented | quality-and-process |
| [GPU test harness design](topics/quality-and-process/gpu-test-harness-design.md) | design | design | quality-and-process |
| [Quality and Process](topics/quality-and-process/index.md) | hub | plan | quality-and-process |
| [Research: Quality and Process](topics/quality-and-process/research.md) | research | research | quality-and-process |
| [Shader performance adapter design](topics/quality-and-process/shader-perf-adapter-design.md) | design | design | quality-and-process |
| [Source Linter Design](topics/quality-and-process/source-linter-design.md) | design | design, written 2026-12-26; all owner calls in section 7 decided 2026-12-26 | quality-and-process |
| [Work: Quality and Process](topics/quality-and-process/work.md) | work | plan | quality-and-process |
| [Geometry Pool Addressing (Design)](topics/render-graph-gpu-driven/geometry-pool-addressing-design.md) | design | design, draft 2026-12-09, owner-proxy review 2026-12-09 (accept with changes, folded in), all owner  … | render-graph-gpu-driven |
| [GPU-Driven Renderer (Design)](topics/render-graph-gpu-driven/gpu-driven-design.md) | design | design | render-graph-gpu-driven |
| [GPU-Driven Spike Results (W15.8)](topics/render-graph-gpu-driven/gpu-driven-spike-results.md) | exploration | research, all runs measured 2026-12-20 (run (a3) added; spike round b added, ruled for now), owner r … | render-graph-gpu-driven |
| [GPU Minimum Spec (Feature Matrix)](topics/render-graph-gpu-driven/gpu-minimum-spec.md) | exploration | accepted (owner, 2026-12-15) | render-graph-gpu-driven |
| [Render Graph v2, GPU-Driven Rendering and Large-World Coordinates](topics/render-graph-gpu-driven/index.md) | hub | plan | render-graph-gpu-driven |
| [Large-World Coordinates (Design)](topics/render-graph-gpu-driven/large-world-design.md) | design | design, accepted by the owner 2026-12-17 ("roll with it for now": provisional, revisit with measurem … | render-graph-gpu-driven |
| [Queue Lanes, Async Graphs and Host Access (Design)](topics/render-graph-gpu-driven/queue-lanes-host-access-design.md) | design | design exploration, draft 2026-12-09, revised 2026-12-09 after an owner-proxy review (accepted with  … | render-graph-gpu-driven |
| [Render Graph v2 (Design)](topics/render-graph-gpu-driven/render-graph-v2-design.md) | design | **implemented, merged into `master` 2026-12-04 (PRs #364 and #343; split because GitHub's rebase-mer … | render-graph-gpu-driven |
| [Rendering Composition (Exploration)](topics/render-graph-gpu-driven/rendering-composition-exploration.md) | exploration | exploration | render-graph-gpu-driven |
| [Rendering Core (Exploration)](topics/render-graph-gpu-driven/rendering-core-exploration.md) | exploration | exploration, 2026-12-09 | render-graph-gpu-driven |
| [Research: Render Graph v2, GPU-Driven Renderer, Large-World Coordinates](topics/render-graph-gpu-driven/research.md) | research | research | render-graph-gpu-driven |
| [Work: Render Graph v2, GPU-Driven Renderer, Large-World Coordinates](topics/render-graph-gpu-driven/work.md) | work | plan | render-graph-gpu-driven |
| [Research](topics/research-index.md) | index | research |  |
| [Serialisation, Reflection and VCS-Friendly Formats](topics/serialization-and-reflection/index.md) | hub | plan | serialization-and-reflection |
| [Reflection v2 (Design)](topics/serialization-and-reflection/reflection-design.md) | design | design written 2026-12-03, waiting for owner acceptance | serialization-and-reflection |
| [Research: Serialisation, Reflection and VCS-Friendly Formats](topics/serialization-and-reflection/research.md) | research | research | serialization-and-reflection |
| [Serialisation: Schema Evolution and Robust Records (Design)](topics/serialization-and-reflection/serialization-design.md) | design | design, draft 2026-11-20, revision 3 | serialization-and-reflection |
| [Serializer Schema Evolution and VCS Integration (Exploration)](topics/serialization-and-reflection/serialization-evolution-exploration.md) | exploration | exploration | serialization-and-reflection |
| [Work: Serialisation, Reflection, VCS-Friendly Formats](topics/serialization-and-reflection/work.md) | work | plan | serialization-and-reflection |
| [Shadows and Global Illumination](topics/shadows-gi/index.md) | hub | plan | shadows-gi |
| [Research: Shadows and Global Illumination](topics/shadows-gi/research.md) | research | research | shadows-gi |
| [Work: Shadows and Global Illumination](topics/shadows-gi/work.md) | work | plan | shadows-gi |
| [Storage, Streaming, Virtual Textures and World Partition](topics/storage-streaming/index.md) | hub | plan | storage-streaming |
| [Memory Model: Engine.Memory (Design)](topics/storage-streaming/memory-model-design.md) | design | design, written 2026-12-10, **accepted by the owner 2026-12-10** (plan rulings in section 13) (work  … | storage-streaming |
| [Research: Storage, Streaming, Virtual Textures and World Partition](topics/storage-streaming/research.md) | research | research | storage-streaming |
| [Storage (Design)](topics/storage-streaming/storage-design.md) | design | design, draft 2026-11-09 | storage-streaming |
| [Storage Engine (Exploration)](topics/storage-streaming/storage-exploration.md) | exploration | exploration | storage-streaming |
| [Texture Storage and Sub-Region Reads (Design)](topics/storage-streaming/texture-storage-design.md) | design | W03.7, written 2026-12-03, **accepted 2026-12-05** with the owner rulings in section 14 (the ruling  … | storage-streaming |
| [Work: Storage, Streaming, Memory, Virtual Textures, World Partition](topics/storage-streaming/work.md) | work | plan | storage-streaming |
| [World Partition (Design)](topics/storage-streaming/world-partition-design.md) | design | Accepted by the owner 2026-12-20 ("for now": provisional) | storage-streaming |
| [Terrain: Heightfield Tiles, Multi-Level Layers, Live Deformation, Bounded Effects](topics/terrain/index.md) | hub | plan | terrain |
| [Research: Terrain, Multi-Level Layers, Deformation, Bounded Effects](topics/terrain/research.md) | research | research | terrain |
| [Work: Terrain, Multi-Level Layers, Deformation, Bounded Effects](topics/terrain/work.md) | work | plan | terrain |
| [Canvas: Primitive Set and Tiled Compute Rasteriser](topics/vector-ui-uikit/canvas-primitives-exploration.md) | exploration | exploration 2026-12-09 | vector-ui-uikit |
| [Canvas: Uber-Shader Draft (fine stage, ASL)](topics/vector-ui-uikit/canvas-uber-shader-draft.md) | exploration | exploration 2026-12-09 | vector-ui-uikit |
| [Vector UI Rendering and Uikit](topics/vector-ui-uikit/index.md) | hub | plan | vector-ui-uikit |
| [Research: Vector UI Rendering and Uikit](topics/vector-ui-uikit/research.md) | research | research | vector-ui-uikit |
| [Reflow and Uikit Runtime (Design)](topics/vector-ui-uikit/uikit-design.md) | design | design accepted by the owner 2026-11-16 (second revision, same day); the phase list may be adapted d … | vector-ui-uikit |
| [Uikit: Review of the Editor Widget Work](topics/vector-ui-uikit/uikit-exploration.md) | exploration | exploration done 2026-11-20 | vector-ui-uikit |
| [Work: Vector Canvas and Uikit](topics/vector-ui-uikit/work.md) | work | plan | vector-ui-uikit |
| [Visual Scripting to C++ and Hot Module Reload](topics/visual-scripting-hmr/index.md) | hub | plan | visual-scripting-hmr |
| [Research: Visual Scripting to C++ and Hot Module Reload](topics/visual-scripting-hmr/research.md) | research | research | visual-scripting-hmr |
| [Scripting by Native Code Generation (Exploration)](topics/visual-scripting-hmr/scripting-native-codegen-exploration.md) | exploration | exploration | visual-scripting-hmr |
| [Scripting Runtime and User Code (Exploration)](topics/visual-scripting-hmr/scripting-runtime-exploration.md) | exploration | exploration | visual-scripting-hmr |
| [Work: Visual Scripting Compiler and C++ Hot Module Reload](topics/visual-scripting-hmr/work.md) | work | plan | visual-scripting-hmr |
| [Volumetric Sky, Clouds, Fog and Weather Simulation](topics/volumetrics-weather/index.md) | hub | plan | volumetrics-weather |
| [Research: Volumetric Sky, Clouds, Fog and Weather](topics/volumetrics-weather/research.md) | research | research | volumetrics-weather |
| [Work: Volumetric Sky, Clouds, Fog, Weather](topics/volumetrics-weather/work.md) | work | plan | volumetrics-weather |

## Plan

| Page | Type | Status | Topic |
|---|---|---|---|
| [What Changed in December 2026](plan/changes-2026-12.md) | plan | summary of what reached engine `master` between 2026-12-05 (`f4ed2f8db`) and 2026-12-26 (`094d2f3bc` … |  |
| [Gap Analysis: Engine Against the Targets](plan/gap-analysis.md) | plan | plan |  |
| [Battle Plan](plan/index.md) | plan | plan |  |
| [Legal register: licences, patents, formats, data, trademarks](plan/legal-register.md) | plan |  |  |
| [Required Modules](plan/modules.md) | plan | plan |  |
| [Progress Board](plan/progress.md) | plan | generated from the systems catalog, the roadmap and the chunk headings on the work pages |  |
| [Roadmap: Dependency Line and Milestones](plan/roadmap.md) | plan | plan |  |
| [Systems to Build](plan/systems.md) | plan | plan |  |
| [Timeline](plan/timeline.md) | plan |  |  |
| [Vision](plan/vision.md) | plan | plan |  |
| [Work Packages](plan/work-packages.md) | plan | plan |  |

## Decisions

| Page | Type | Status | Topic |
|---|---|---|---|
| [ADR-0001: Keep `ankerl::unordered_dense` for Pointer Sets](decisions/adr/0001-pointer-sets.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0002: Drop the JSON Trace Profiler, Stopwatch and Macros](decisions/adr/0002-trace-profiler.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0003: Schema Versioning on Records](decisions/adr/0003-record-schema-versioning.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0004: Canonical Text Form as a YAML Subset](decisions/adr/0004-text-form-yaml.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0005: Per-Queue Ownership, No Single Submit Thread](decisions/adr/0005-queue-ownership.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0006: IOCP First, DirectStorage-Shaped Interface](decisions/adr/0006-io-backend-iocp-first.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0007: Diagnostics at System Boundaries](decisions/adr/0007-diagnostics-at-boundaries.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0008: In-House Crash Handler](decisions/adr/0008-in-house-crash-handler.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0009: Explicit Allocators with a Debug-Only Global Hook](decisions/adr/0009-explicit-allocators.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0010: Vendor recastnavigation for Navmesh Build and Queries](decisions/adr/0010-navmesh-recastnavigation.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0011: SDL3 as Base Input Backend, Native Capability Side Channels](decisions/adr/0011-input-backend-sdl3-base.md) | adr | accepted (recorded 2026-11-16) |  |
| [ADR-0012: Trunk-Based Development with Linear History](decisions/adr/0012-trunk-based-linear-history.md) | adr | accepted |  |
| [ADR-0013: Versioned, Forward-Only Releases from Immutable Tags](decisions/adr/0013-versioned-forward-only-releases.md) | adr | accepted |  |
| [ADR-0014: Security Policy: Private Reports, Latest Release Supported](decisions/adr/0014-security-policy.md) | adr | accepted |  |
| [ADR-0015: GPU Minimum Spec, Admitted by Feature Check](decisions/adr/0015-gpu-minimum-spec.md) | adr | accepted |  |
| [ADR-0016: Audio Graphs Execute as Recorded Command Buffers](decisions/adr/0016-audio-block-recording.md) | adr | accepted |  |
| [ADR-0017: Audio Signals Carry Their Domain](decisions/adr/0017-audio-domain-tagged-signals.md) | adr | accepted |  |
| [Architecture Decision Records](decisions/adr/README.md) | decisions |  |  |
| [ADR-NNNN: Decision Title](decisions/adr/template.md) | decisions | accepted \| deprecated \| superseded by ADR-NNNN |  |
| [Questions for the Owner](decisions/questions.md) | questions | plan |  |

## Sources

| Page | Type | Status | Topic |
|---|---|---|---|
| [Cross-object mutation semantics in parallel engines (desk research, 2026-11-18)](sources/actor-mutation-research.md) | source |  |  |
| [Iterating same-type components in sealed archetype clusters: desk research](sources/archetype-iteration-research.md) | source |  |  |
| [Audio and DSP design review (raw, Gemini)](sources/audio-dsp-gemini-review.md) | source |  |  |
| [Game Audio Middleware Feature Inventory: FMOD, Wwise, Steam Audio](sources/audio-research-middleware.md) | source |  |  |
| [Game audio optimisation landscape — research for Heliogrim audio engine](sources/audio-research-optimisation.md) | source |  |  |
| [Audio research: creative tools and open-source libraries](sources/audio-research-tools-libs.md) | source |  |  |
| [Bounding volumes and spatial queries (raw, Gemini)](sources/bounding-volumes-gemini-review.md) | source |  |  |
| [Research Sources](sources/index.md) | source |  |  |
| [Reactors: related work, genre matrix and scale estimate (exploration notes, 2026-11-28)](sources/reactor-exploration-notes.md) | source |  |  |
| [Research: UI, editor, tooling, quality](sources/research-editor-quality.md) | source | sources |  |
| [Editor Shell Prior Art](sources/research-editor-shell.md) | source |  |  |
| [Research: reference sources for open rendering topics](sources/research-open-topics.md) | source | sources |  |
| [Research: rendering core, foliage](sources/research-rendering-core-foliage.md) | source | research report, 2026-12-09, not a decision |  |
| [Research: rendering core, GI system architecture (W20.0 evidence base)](sources/research-rendering-core-gi-architecture.md) | source | research report, 2026-12-09, not a decision |  |
| [Rendering core research: inside a GI probe or cache entry](sources/research-rendering-core-gi-probes.md) | source | research report, 2026-12-09, not a decision |  |
| [Rendering core research: hair and fur](sources/research-rendering-core-hair-fur.md) | source | research report, 2026-12-09, not a decision |  |
| [Research: rendering core, lights and shadows](sources/research-rendering-core-lights-shadows.md) | source | research report, 2026-12-09, not a decision |  |
| [Rendering core research: materials and closure stacks](sources/research-rendering-core-materials.md) | source | research report, 2026-12-09, not a decision |  |
| [Research: rendering core, visibility (raster split, visibility buffer, occlusion culling)](sources/research-rendering-core-visibility.md) | source | research report, 2026-12-09, not a decision |  |
| [Rendering core research: volumetrics and particles](sources/research-rendering-core-volumetrics-particles.md) | source | research report, 2026-12-09, not a decision |  |
| [Research: Rendering core, water and translucency](sources/research-rendering-core-water-translucency.md) | source | research report, 2026-12-09, not a decision |  |
| [Research: rendering core](sources/research-rendering.md) | source | sources |  |
| [Research: scheduling, streaming, open world, networking](sources/research-runtime.md) | source | sources |  |
| [Research: SIGGRAPH 2019 to 2023, Filament, radiance cascades and the owner's thesis](sources/research-siggraph-2019-2023.md) | source | sources |  |
| [Research: SIGGRAPH 2025, 2024 and 2022 papers](sources/research-siggraph-2022-2025.md) | source | sources |  |
| [Research: SIGGRAPH 2026 papers](sources/research-siggraph-2026.md) | source | sources |  |
| [Research: physics, animation, navigation, DCC, input](sources/research-simulation.md) | source | sources |  |
| [Research: direct SPIR-V backend references](sources/research-spirv-backend.md) | source | sources |  |
| [Research: shader IR, hot reload, build, plugins, crash handling](sources/research-tooling.md) | source | sources |  |
| [Research: world, weather, fluids, terrain](sources/research-world.md) | source | sources |  |

## Architecture

| Page | Type | Status | Topic |
|---|---|---|---|
| [Code Documentation (Exploration)](architecture/code-documentation.md) | architecture | exploration |  |
| [Architecture](architecture/index.md) | architecture |  |  |
| [Module Layout (Design)](architecture/module-layout-design.md) | architecture | implemented |  |
| [Module Map](architecture/modules.md) | architecture |  |  |
| [Target Architecture](architecture/target-architecture.md) | architecture | plan |  |

## Guides

| Page | Type | Status | Topic |
|---|---|---|---|
| [Brand Identity](guides/brand-identity.md) | guide | accepted by the owner on 2026-11-16 (editor UI brainstorm) |  |
| [Compiler Cache](guides/compiler-cache.md) | guide | implemented for C and C++ under clang-cl |  |
| [Design System and Identity](guides/design-system.md) | guide |  |  |
| [Docs Consolidation Plan](guides/docs-consolidation-plan.md) | guide | plan, approved 2026-12-05 (section 6) |  |
| [Working on These Docs](guides/docs-workflow.md) | guide |  |  |
| [Getting Started](guides/getting-started.md) | guide |  |  |
| [Guides](guides/index.md) | guide |  |  |
| [Work and Release Workflow](guides/work-and-release.md) | guide | guide, partly open |  |
| [Writing an ADR](guides/writing-adrs.md) | guide |  |  |
| [Writing an Exploration](guides/writing-explorations.md) | guide |  |  |

## Contribute

| Page | Type | Status | Topic |
|---|---|---|---|
| [Contribute](contribute/index.md) | page |  |  |
| [Project Links](contribute/project-links.md) | page |  |  |
| [Propose a Change](contribute/propose-a-change.md) | page |  |  |
| [Report a Bug](contribute/report-a-bug.md) | page |  |  |
| [Request a Feature or Task](contribute/request-a-feature.md) | page |  |  |

## Legal

| Page | Type | Status | Topic |
|---|---|---|---|
| [Imprint](legal/imprint.md) | page |  |  |
| [Licenses and Credits](legal/licenses.md) | page |  |  |
| [Privacy](legal/privacy.md) | page |  |  |

## Site

| Page | Type | Status | Topic |
|---|---|---|---|
| [Glossary](glossary.md) | page |  |  |
| [index.md](index.md) | page |  |  |
