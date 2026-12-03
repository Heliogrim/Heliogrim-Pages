# Architecture

Overview documents for the engine and editor systems. Exploration notes are not decisions; accepted parts move to [`adr/`](../adr/README.md), and what is built is described under [Systems](../systems/index.md). Priorities and order of work live in the [battle plan](../plan/index.md); the [timeline](timeline.md) logs what happened when.

<span class="hg-status exploration">exploration</span> options and evidence, nothing decided · <span class="hg-status design">design</span> a chosen direction · <span class="hg-status closed">closed</span> kept for the record · <span class="hg-status summary">summary</span> cross-cutting overview

## Designs

| Page | Status | Scope |
|------|--------|-------|
| [Sealed actor archetypes](actor-archetypes-design.md) | <span class="hg-status design">design</span> approved 2026-11-03 | Actor storage and dispatch |
| [Audio runtime](audio-runtime-design.md) | <span class="hg-status design">design</span> draft | Sound runtime; follows the audio exploration |
| [Scheduler waitables](scheduler-waitable-design.md) | <span class="hg-status design">design</span> draft 2026-11-08 | Parking, events, join counter, fiber mutexes; follows the fiber scheduler exploration |
| [Promise and future](promise-future-design.md) | <span class="hg-status design">design</span> draft 2026-11-08 | Move-only promise and future over the scheduler event, task-scheduled chaining, Send constraint |
| [Affine threads](affine-thread-design.md) | <span class="hg-status design">design</span> draft 2026-11-09 | One owned-thread seam for the platform pump and IO: inbox, OS waker, `post` returning a future, modal-safe drain |
| [Task graph](task-graph-design.md) | <span class="hg-status design">design</span> draft 2026-11-11, reviewed 2026-11-12 | Declared stages `{ name, reads, writes, lane, after, before }`, a checked builder (cycles, conflicts), a counting runner with a TLA+ model, lanes stamped on the task; every frame stage with its sets |
| [Storage](storage-design.md) | <span class="hg-status design">design</span> draft 2026-11-09 | Resolved-stack reuse (per-stage cache, invalidation after commit) and the async path: IOCP `IoSystem` with DirectStorage-shaped batches, fibers park per read, windowed archive residency |
| [Render graph v2](render-graph-v2-design.md) | <span class="hg-status design">design</span> accepted 2026-11-25 | Effect blocks in declarative C++, demand-driven graph with shape hysteresis, views and write versions, derived barriers, memory aliasing, one-of switches and diverge zones, fiber recording; next-generation carry (W14.1) |
| [Accel Lang](accel-lang-design.md) | <span class="hg-status design">design</span> record 2026-11-13 | Intent, layer and binding rules, IR part list, region-borrow rules and reserved names of the shader toolchain, moved from the engine-side specs |
| [Diagnostics](diagnostics-design.md) | <span class="hg-status design">design</span> accepted 2026-11-14 | One pointer-sized, deep-copied `Diagnostic` with registered codes, four location kinds, text-edit fixes, renderer and LSP shape; `Result<T, Diagnostic>` at boundaries only, measured free on the success path; migration order ASL (done in W05.2), storage, importers, serialisation, editor |
| [Serialisation](serialization-design.md) | <span class="hg-status design">design</span> draft 2026-11-20 (rev 3) | Structured path: bounded reader, validate then hydrate, first-error latch, all-or-nothing loads; schema revision derived from registered migrations (`@rev` only when > 0); unknown data refuses save; bounded package open plus verified CRC. Layout path: one check per stream, constant `memcpy` copy plan, UB-free contract, benchmark against `memcpy`; `SER`/`STO` codes |
| [Module layout](module-layout-design.md) | <span class="hg-status closed">closed</span> implemented 2026-11-24 (PR #233) | Acyclic bundle layout for C++ modules: Heliogrim is the top-only facade (R1), actor/component bases and archetypes into Engine.ACS, prebuilt components per domain (`Engine.*.Components`), `Heliogrim.Actors`, `Engine.Graphics.Types`, graphics base/front split, Reflow sub-projects |
| [Engine module access](engine-module-access-design.md) | <span class="hg-status closed">closed</span> implemented 2026-11-24 (PR #248) | Replaces the `Engine` service-locator getters and their cross-module forward declarations with per-module atomic slots (`Graphics::get()`, `engine::module<T>()`) published by the `Modules` registry; prerequisite for phase-2 named modules |
| [Reflow and uikit runtime](uikit-design.md) | <span class="hg-status design">design</span> accepted 2026-11-16 | W43.1: phases and phase-typed attributes, flat named slots, style cascade, polled-by-default bindings with pipes, cell-based contexts, virtualisation by extent, motion and layout transitions, tunnel and bubble events, world panels |
| [Editor UI screens](editor-ui-design.md) | <span class="hg-status design">design</span> accepted 2026-11-30 | Shared component language (tokens, field states, segments, checkbox, fixed-size rows, path field, token autocompletion), interaction behaviour per component and in combination, and five screens: import dialogs, properties panel, settings tab, Search Anywhere, reimport on disk change |

## Explorations

| Page | Status | Scope |
|------|--------|-------|
| [Actor system](actor-system.md) | <span class="hg-status exploration">exploration</span> | Archetype storage, dispatch, causality, serialization |
| [ACS pool and storage](acs-storage-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-30 | W02.20: a handle and a space for every actor; pools stay behind the handle table, handle order is not memory order, saved data holds guids (rulings 44 to 53, owner) |
| [Agent and player sync](agent-sync-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-09 | Tiered prediction, scheduled actions, cost per player (W56.0 desk study) |
| [Audio and DSP](audio-dsp.md) | <span class="hg-status exploration">exploration</span> | Middleware, DAW ingestion, live and baked processing |
| [Bounding volumes](bounding-volumes.md) | <span class="hg-status exploration">exploration</span> | Spatial queries |
| [Editor UI and UX](editor-ui-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-16 | Editor shell, tabs, panels, asset tiles, in-place scene editing, current UI construction cost; identity accepted separately in [Brand identity](../guides/brand-identity.md) |
| [Editor tool screens](editor-tools-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-12-01 | Autonomous run, awaiting owner review: shared graph, timeline, viewport/brush and ops kits; tool screens for materials, logic graphs, PCG, particles, animation and Sequence, texture, mesh and sculpt, gizmos and landscape brush, log, notifications, build, profiler, GPU capture, memory, version control |
| [Uikit: editor widget review](uikit-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-20 | W43.0: editor input widgets move to `Engine.Reflow.Uikit` almost as-is; `InputAsset` and `InputBindingProvider` stay editor; bench changes for #209 sorted |
| [Engine loop](engine-loop-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-14 | The frame as intended, data dependencies, other engines' loops, fixed step and overload, render on a snapshot, UI and scene render cycle (W02.11) |
| [Scene layer and spatial index](scene-layer-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-14 | How the scene mediates changes (CRUD fan-out, change log, change ticks, replicas, observers) and whether a central spatial index fits; current state, scenarios, comparison, migration (W02.11) |
| [Engine stop teardown](engine-stop-teardown-exploration.md) | <span class="hg-status closed">closed</span> implemented 2026-11-27 (PR #264) | Stop vs. in-flight frames: ownership retire, stage-owned teardown on `CorePipeline::Teardown` (#178) |
| [Fiber scheduler iteration](fiber-scheduler-exploration.md) | <span class="hg-status exploration">exploration</span> | Waiting, wake lists, task dependencies |
| [Input backends](input-exploration.md) | <span class="hg-status closed">closed</span> 2026-11-09 | Result: SDL3 base, native capability side channels, [ADR-0011](../adr/0011-input-backend-sdl3-base.md) |
| [Navmesh library fit](navigation-exploration.md) | <span class="hg-status closed">closed</span> 2026-11-09 | Result: vendor recastnavigation, [ADR-0010](../adr/0010-navmesh-recastnavigation.md); detail-mesh patch halves tile builds with byte-identical output |
| [Observability and profiling](observability-exploration.md) | <span class="hg-status exploration">exploration</span> | Fiber-aware spans, ring buffers, tiered builds |
| [Code documentation](code-documentation.md) | <span class="hg-status exploration">exploration</span> | Symbol-level reference without annotations in the engine |
| [Pointer sets](pointer-sets-exploration.md) | <span class="hg-status closed">closed</span> 2026-11-04 | Result: keep ankerl, [ADR-0001](../adr/0001-pointer-sets.md) |
| [Rendering composition](rendering-composition-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-24 | The owner's picture of the rendering system: engine shape, effect blocks, materials, demand-driven graph, graph-owned resources, optimiser; per work package (W14.1, W16.1 and others) |
| [Scripting by native codegen](scripting-native-codegen-exploration.md) | <span class="hg-status exploration">exploration</span> | Graph IR to C++ |
| [Scripting runtime](scripting-runtime-exploration.md) | <span class="hg-status exploration">exploration</span> | Embedded C# and fiber awaiters |
| [Serializer evolution and VCS](serialization-evolution-exploration.md) | <span class="hg-status exploration">exploration</span> | Schema versioning, Git-friendly text form |
| [Storage engine](storage-exploration.md) | <span class="hg-status exploration">exploration</span> | Async I/O, batching, Windows backend |

## Overviews

| Page | Status | Scope |
|------|--------|-------|
| [Module map](modules.md) | <span class="hg-status summary">generated</span> | Modules, groups and links, from the engine's CMake targets |
| [Timeline](timeline.md) | <span class="hg-status summary">summary</span> | Dated log of explorations, designs, decisions and merges |
| [Battle plan](../plan/index.md) | <span class="hg-status summary">plan</span> | Vision, target architecture, systems catalog, roadmap and per-topic research and guidance |

Raw research behind some pages lives under *Sources* in the navigation.
