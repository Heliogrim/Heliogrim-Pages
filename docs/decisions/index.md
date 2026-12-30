# Decisions

**Status**: <span class="hg-status summary">generated</span> by `python -I tools/map.py`; do not edit by hand. A register of pointers: every decision's text stays on the page where it was argued, and that text is what counts. Open questions are in [questions for the owner](questions.md).

## Which one wins

| Rank | Kind | Who and how |
|---|---|---|
| 1 | ADR | Owner-accepted, written with context, options and consequences; changed only by a new ADR that supersedes it |
| 2 | Owner ruling | Owner, in a design conversation, narrow scope; numbered per page or series (rulings 1 to 55 are the actor-system series) |
| 3 | Answered question (`Q..`, `D..`) | Owner, answering a work-page question; usually a default or scope choice for one chunk |
| 4 | Design **Decided** marker | Agreed in the design conversation, written down by whoever wrote the design |
| 5 | Research verdict | Should / Can / Revisit / Ignore on the topic's research page: input, not a decision |
| 6 | Proposal, builder's call | Agent; holds until anything above says otherwise |

Within a rank the newer item wins and the older one is marked superseded. Across ranks the higher rank holds even when the lower item is newer: apply the higher one and add a question to [questions for the owner](questions.md) naming both. Reasoning: [consolidation plan, 2.3](../guides/docs-consolidation-plan.md#23-decisions).

## Architecture decision records (17)

| ADR | Status |
|---|---|
| [ADR-0001: Keep `ankerl::unordered_dense` for Pointer Sets](adr/0001-pointer-sets.md) | accepted (recorded 2026-11-16) |
| [ADR-0002: Drop the JSON Trace Profiler, Stopwatch and Macros](adr/0002-trace-profiler.md) | accepted (recorded 2026-11-16) |
| [ADR-0003: Schema Versioning on Records](adr/0003-record-schema-versioning.md) | accepted (recorded 2026-11-16) |
| [ADR-0004: Canonical Text Form as a YAML Subset](adr/0004-text-form-yaml.md) | accepted (recorded 2026-11-16) |
| [ADR-0005: Per-Queue Ownership, No Single Submit Thread](adr/0005-queue-ownership.md) | accepted (recorded 2026-11-16) |
| [ADR-0006: IOCP First, DirectStorage-Shaped Interface](adr/0006-io-backend-iocp-first.md) | accepted (recorded 2026-11-16) |
| [ADR-0007: Diagnostics at System Boundaries](adr/0007-diagnostics-at-boundaries.md) | accepted (recorded 2026-11-16) |
| [ADR-0008: In-House Crash Handler](adr/0008-in-house-crash-handler.md) | accepted (recorded 2026-11-16) |
| [ADR-0009: Explicit Allocators with a Debug-Only Global Hook](adr/0009-explicit-allocators.md) | accepted (recorded 2026-11-16) |
| [ADR-0010: Vendor recastnavigation for Navmesh Build and Queries](adr/0010-navmesh-recastnavigation.md) | accepted (recorded 2026-11-16) |
| [ADR-0011: SDL3 as Base Input Backend, Native Capability Side Channels](adr/0011-input-backend-sdl3-base.md) | accepted (recorded 2026-11-16) |
| [ADR-0012: Trunk-Based Development with Linear History](adr/0012-trunk-based-linear-history.md) | accepted |
| [ADR-0013: Versioned, Forward-Only Releases from Immutable Tags](adr/0013-versioned-forward-only-releases.md) | accepted |
| [ADR-0014: Security Policy: Private Reports, Latest Release Supported](adr/0014-security-policy.md) | accepted |
| [ADR-0015: GPU Minimum Spec, Admitted by Feature Check](adr/0015-gpu-minimum-spec.md) | accepted |
| [ADR-0016: Audio Graphs Execute as Recorded Command Buffers](adr/0016-audio-block-recording.md) | accepted |
| [ADR-0017: Audio Signals Carry Their Domain](adr/0017-audio-domain-tagged-signals.md) | accepted |

## Owner rulings (51 sections)

Sections that hold owner rulings. Numbering is per page or series, so cite a ruling with its page.

| Section | Topic |
|---|---|
| [1a. Owner ruling (2026-12-15)](../topics/accel-lang/accel-isa-measurement-exploration.md#1a-owner-ruling-2026-12-15) | accel-lang |
| [11.1 Goal, rulings and settled text](../topics/accel-lang/accel-lang-design.md#111-goal-rulings-and-settled-text) | accel-lang |
| [4. Rulings (Decided, owner 2026-12-08 unless dated otherwise)](../topics/accel-lang/pipeline-kinds-design.md#4-rulings-decided-owner-2026-12-08-unless-dated-otherwise) | accel-lang |
| [Ruling 44 (owner-ruled 2026-11-30): pooled actors get a handle table entry in front of their pools, as the first step · OWNER](../topics/actors-and-scene/acs-storage-exploration.md#ruling-44-owner-ruled-2026-11-30-pooled-actors-get-a-handle-table-entry-in-front-of-their-pools-as-the-first-step-owner) | actors-and-scene |
| [Ruling 45 (owner-ruled 2026-11-30; ordinal superseded by ruling 52): `ComponentRef` names actor, type and ordinal · OWNER](../topics/actors-and-scene/acs-storage-exploration.md#ruling-45-owner-ruled-2026-11-30-ordinal-superseded-by-ruling-52-componentref-names-actor-type-and-ordinal-owner) | actors-and-scene |
| [Ruling 46 (owner-ruled 2026-11-30; with ruling 47 it covers cooked layout bundles): saved data holds guids, never handles · OWNER](../topics/actors-and-scene/acs-storage-exploration.md#ruling-46-owner-ruled-2026-11-30-with-ruling-47-it-covers-cooked-layout-bundles-saved-data-holds-guids-never-handles-owner) | actors-and-scene |
| [Owner-settled with rulings 50 to 52 (2026-12-01)](../topics/actors-and-scene/acs-storage-exploration.md#owner-settled-with-rulings-50-to-52-2026-12-01) | actors-and-scene |
| [4.5 Tick rule and reactors (direction **accepted**, owner 2026-11-28, W02.18; core built, merged 2026-12-03 as PR #350, see reactors)](../topics/actors-and-scene/actor-system.md#45-tick-rule-and-reactors-direction-accepted-owner-2026-11-28-w0218-core-built-merged-2026-12-03-as-pr-350-see-reactors) | actors-and-scene |
| [1.1 Binding rulings (verbatim)](../topics/build-and-deploy/process-roles-design.md#11-binding-rulings-verbatim) | build-and-deploy |
| [15.7 Owner decisions (2026-11-19)](../topics/concurrency-fibers/lane-policy-design.md#157-owner-decisions-2026-11-19) | concurrency-fibers |
| [2. Rulings made during the run](../topics/concurrency-fibers/lane-policy-review.md#2-rulings-made-during-the-run) | concurrency-fibers |
| [3. Constraints (rulings, as written)](../topics/dcc-plugins-vcs/import-pipeline-design.md#3-constraints-rulings-as-written) | dcc-plugins-vcs |
| [2. Rulings that apply](../topics/diagnostics-and-crash/crash-handling-exploration.md#2-rulings-that-apply) | diagnostics-and-crash |
| [2. Binding rulings](../topics/diagnostics-and-crash/observability-design.md#2-binding-rulings) | diagnostics-and-crash |
| [5.2j Owner decisions on 5.2d to 5.2i (2026-11-16)](../topics/engine-loop/engine-loop-exploration.md#52j-owner-decisions-on-52d-to-52i-2026-11-16) | engine-loop |
| [2. Rulings this page builds on (verbatim)](../topics/engine-loop/frame-pacing-exploration.md#2-rulings-this-page-builds-on-verbatim) | engine-loop |
| [Answered by rulings](../topics/input/input-v2-design.md#answered-by-rulings) | input |
| [1. Intent and rulings](../topics/materials-post/post-processing-design.md#1-intent-and-rulings) | materials-post |
| [10.2 The upscaler seam (Ruling Q23.2)](../topics/materials-post/post-processing-design.md#102-the-upscaler-seam-ruling-q232) | materials-post |
| [2. Settled rulings the work stayed inside](../topics/physics-cloth/physics-exploration.md#2-settled-rulings-the-work-stayed-inside) | physics-cloth |
| [2.1 Owner rulings of 2026-12-19](../topics/physics-cloth/physics-exploration.md#21-owner-rulings-of-2026-12-19) | physics-cloth |
| [7.9 Ruling](../topics/physics-cloth/physics-exploration.md#79-ruling) | physics-cloth |
| [10. Owner rulings (2026-12-19 and 2026-12-20)](../topics/physics-cloth/physics-v2-design.md#10-owner-rulings-2026-12-19-and-2026-12-20) | physics-cloth |
| [2. Rulings in force](../topics/quality-and-process/ci-design.md#2-rulings-in-force) | quality-and-process |
| [2. Rulings in force (verbatim)](../topics/quality-and-process/coding-standard-design.md#2-rulings-in-force-verbatim) | quality-and-process |
| [1. Intent and rulings](../topics/quality-and-process/shader-perf-adapter-design.md#1-intent-and-rulings) | quality-and-process |
| [7. Lights under ruling 22 (Proposal)](../topics/render-graph-gpu-driven/gpu-driven-design.md#7-lights-under-ruling-22-proposal) | render-graph-gpu-driven |
| [11.3 Push-constant block and the indirect-bindable layout (ruling 12)](../topics/render-graph-gpu-driven/gpu-driven-design.md#113-push-constant-block-and-the-indirect-bindable-layout-ruling-12) | render-graph-gpu-driven |
| [14.0 Rulings (2026-12-18)](../topics/render-graph-gpu-driven/gpu-driven-design.md#140-rulings-2026-12-18) | render-graph-gpu-driven |
| [OC9. TLAS instance buffer: B8-4 against large-world ruling 17 (Decided A for now, 2026-12-18)](../topics/render-graph-gpu-driven/gpu-driven-design.md#oc9-tlas-instance-buffer-b8-4-against-large-world-ruling-17-decided-a-for-now-2026-12-18) | render-graph-gpu-driven |
| [18.12 Per-instance camera-relative switch point (ruling 21) (Proposal)](../topics/render-graph-gpu-driven/gpu-driven-design.md#1812-per-instance-camera-relative-switch-point-ruling-21-proposal) | render-graph-gpu-driven |
| [18.15.0 Rulings (2026-12-19)](../topics/render-graph-gpu-driven/gpu-driven-design.md#18150-rulings-2026-12-19) | render-graph-gpu-driven |
| [19.14.0 Rulings (owner, 2026-12-25)](../topics/render-graph-gpu-driven/gpu-driven-design.md#19140-rulings-owner-2026-12-25) | render-graph-gpu-driven |
| [20.5 Bounded rounds (pipeline-kinds ruling 13)](../topics/render-graph-gpu-driven/gpu-driven-design.md#205-bounded-rounds-pipeline-kinds-ruling-13) | render-graph-gpu-driven |
| [20.13.0 Rulings (2026-12-20)](../topics/render-graph-gpu-driven/gpu-driven-design.md#20130-rulings-2026-12-20) | render-graph-gpu-driven |
| [Owner rulings on the round (2026-12-20, for now)](../topics/render-graph-gpu-driven/gpu-driven-spike-results.md#owner-rulings-on-the-round-2026-12-20-for-now) | render-graph-gpu-driven |
| [1. Rulings (verbatim, Decided)](../topics/render-graph-gpu-driven/gpu-minimum-spec.md#1-rulings-verbatim-decided) | render-graph-gpu-driven |
| [17. Rulings (2026-12-16, 2026-12-17)](../topics/render-graph-gpu-driven/large-world-design.md#17-rulings-2026-12-16-2026-12-17) | render-graph-gpu-driven |
| [13a. Rulings and changes from the W14.2 run (merged 2026-12-04)](../topics/render-graph-gpu-driven/render-graph-v2-design.md#13a-rulings-and-changes-from-the-w142-run-merged-2026-12-04) | render-graph-gpu-driven |
| [16.9 Owner decisions (2026-11-24)](../topics/render-graph-gpu-driven/render-graph-v2-design.md#169-owner-decisions-2026-11-24) | render-graph-gpu-driven |
| [5. Tensions with rulings](../topics/render-graph-gpu-driven/rendering-core-exploration.md#5-tensions-with-rulings) | render-graph-gpu-driven |
| [2. Rulings this design follows](../topics/serialization-and-reflection/reflection-design.md#2-rulings-this-design-follows) | serialization-and-reflection |
| [14.1 Rulings this section builds on](../topics/serialization-and-reflection/serialization-design.md#141-rulings-this-section-builds-on) | serialization-and-reflection |
| [2. Binding rulings](../topics/storage-streaming/memory-model-design.md#2-binding-rulings) | storage-streaming |
| [3. Constraints (rulings, quoted verbatim)](../topics/storage-streaming/texture-storage-design.md#3-constraints-rulings-quoted-verbatim) | storage-streaming |
| [Readings of the rulings](../topics/storage-streaming/texture-storage-design.md#readings-of-the-rulings) | storage-streaming |
| [1.1 Binding rulings (verbatim)](../topics/storage-streaming/world-partition-design.md#11-binding-rulings-verbatim) | storage-streaming |
| [Settled after the builder check (2026-11-16)](../topics/vector-ui-uikit/uikit-design.md#settled-after-the-builder-check-2026-11-16) | vector-ui-uikit |
| [Settled after the builder check (2026-11-24)](../topics/vector-ui-uikit/uikit-design.md#settled-after-the-builder-check-2026-11-24) | vector-ui-uikit |
| [Owner decisions (2026-11-24)](../topics/vector-ui-uikit/uikit-design.md#owner-decisions-2026-11-24) | vector-ui-uikit |
| [Owner decisions (2026-11-16)](../topics/vector-ui-uikit/uikit-design.md#owner-decisions-2026-11-16) | vector-ui-uikit |

## Answered questions (150)

From the Decisions table on each work page. Search this page for an id such as `Q38.1`.

| Id | Answer, shortened | Where |
|---|---|---|
| Q11.1 | The Accel IR milestone 2 has landed. W11.0 shrinks to recording the IR shape, rules and region-borrow spec on  … | [accel-lang](../topics/accel-lang/work.md#decisions-2026-11-09) |
| Q11.2 | Neither. Slang is not a dependency, not as an oracle and not as a backend; the shader toolchain is written in  … | [accel-lang](../topics/accel-lang/work.md#decisions-2026-11-09) |
| Q11.3 | No general optimiser of our own. `spirv-opt` plus the driver cover the generic passes; the project writes only … | [accel-lang](../topics/accel-lang/work.md#decisions-2026-11-09) |
| Q12.1 | Reserve the work-graph pipeline kind as an enum value, no code. | [accel-lang](../topics/accel-lang/work.md#decisions-2026-11-09) |
| Q12.2 | Minimum spec is RDNA3 and Ada Lovelace class. Mesh shaders and ray query are required features, together with  … | [accel-lang](../topics/accel-lang/work.md#decisions-2026-11-09) |
| Q13.1 | Pipeline library: design for it now, implement after a measured first-use hitch. | [accel-lang](../topics/accel-lang/work.md#decisions-2026-11-09) |
| Q12.3 | (2026-12-08, owner) No change to Q12.1: work graphs stay an enum value until a cross-vendor extension exists.  … | [accel-lang](../topics/accel-lang/work.md#decisions-2026-11-09) |
| Q60.1 | S60 closes now with the gate recorded; it reopens on evidence from W60.1. Scope note from the owner: the JIT i … | [accel-lang](../topics/accel-lang/work.md#decisions-2026-11-09) |
| Q36.1 | Vendor ACL (Animation Compression Library, MIT, header-only) for clip compression if W36.0 builds it cleanly u … | [animation](../topics/animation/work.md#decisions-2026-11-08) |
| Q36.2 | Dual quaternion skinning as a per-asset option from the start, same skinning pass behind a flag. | [animation](../topics/animation/work.md#decisions-2026-11-08) |
| Q36.3 | Motion matching after the first version, once clip sampling, blending and inertialisation exist. | [animation](../topics/animation/work.md#decisions-2026-11-08) |
| Q38.2 | Constant-parameter nodes only are reorderable in the first version; optimiser passes that handle smoothed gain … | [audio](../topics/audio/work.md#decisions-2026-11-09) |
| Q38.1 | Approved: one listener in milestone 1; the device thread outside the fiber scheduler (an affine thread with lo … | [audio](../topics/audio/work.md#decisions-2026-11-09) |
| Q38.3 | Delay compensation within a bank in milestone 4, every node reporting its latency; cross-bank compensation lat … | [audio](../topics/audio/work.md#decisions-2026-11-09) |
| Q38.4 | Events plus parameters plus states, with states scopable to a game object (covers switches such as footstep su … | [audio](../topics/audio/work.md#decisions-2026-11-09) |
| Q53.1 | Game modules static in shipping, DLL in development. Shipping still has to load DLLs: allocators, the C++ runt … | [build-and-deploy](../topics/build-and-deploy/work.md#decisions-2026-11-09) |
| Q53.2 | Signing is required at some point and is the game developer's authority: obtaining a certificate from a public … | [build-and-deploy](../topics/build-and-deploy/work.md#decisions-2026-11-09) |
| Q53.3 | Decided 2026-11-27 (owner): cooked packages carry a manifest of per-archive SHA-256 hashes, signed by the Q53. … | [build-and-deploy](../topics/build-and-deploy/work.md#decisions-2026-11-09) |
| Q58.1 | Plain Kubernetes probes and StatefulSets for the single shard now; an Agones mapping as an adapter later. The  … | [build-and-deploy](../topics/build-and-deploy/work.md#decisions-2026-11-09) |
| Q58.2 | A Linux toolchain (clang on Ubuntu) enters CI as soon as W58.2 lands; no earlier date. | [build-and-deploy](../topics/build-and-deploy/work.md#decisions-2026-11-09) |
| Q02.1 | Cancellation token per task with cooperative checks. | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.2 | Keep the global per-priority FIFO and fix waiting first. FIFO is safe because of the ready checks and re-sched … | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.3 | Measure (W02.0). Whatever the stack size, the number of live fibers must be bounded so fibers cannot eat the m … | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.5 | All coroutines run on fibers. | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.6 | `std::execution` vocabulary does not matter for the public API now. | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.7 | (2026-11-12) Lift the one-worker override: auto worker count by default, `USE_WORKER_COUNT` to force. Done in  … | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.9 | (2026-11-12) Worker policy, all five parts: park idle workers; count from cores against the hot non-worker thr … | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.8 | (2026-11-13) Ageing is removed, not re-timed: three lanes by deadline, inheritance, wait boost, Frame-first al … | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.10 | (2026-11-12) Access keys are a closed set: `AccessKey::of()` only, `T` registered in `Engine.Scheduler/Graph/A … | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q02.4 | No single submit thread. Multi-threaded submission was a reason for choosing Vulkan and stays a capability. Ru … | [concurrency-fibers](../topics/concurrency-fibers/work.md#decisions-2026-11-08) |
| Q49.1 | FBX through `ufbx` only; no Autodesk SDK. glTF stays the primary interchange format. The vendored assimp has i … | [dcc-plugins-vcs](../topics/dcc-plugins-vcs/work.md#decisions-2026-11-08) |
| Q49.1 | Format libraries (assimp, `ufbx`, image and audio decoders) are editor-only dependencies; the runtime never li … | [dcc-plugins-vcs](../topics/dcc-plugins-vcs/work.md#decisions-2026-11-08) |
| Q51.1 | Perforce is not mandatory right away; the provider API leaves room for a Perforce provider later. | [dcc-plugins-vcs](../topics/dcc-plugins-vcs/work.md#decisions-2026-11-08) |
| Q50.1 | Same-toolchain plugins only; no binary C-ABI table is built, the layering merely leaves room for one. The owne … | [dcc-plugins-vcs](../topics/dcc-plugins-vcs/work.md#decisions-2026-11-08) |
| Q05.1 | `Result` at system boundaries only. It shall not affect hot paths in any way, and it shall not make interfaces … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q04.1 | Own binary trace format plus a Perfetto converter; in-editor viewer waits for S43. The owner also profiles wit … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q04.2 | Overwrite oldest with a dropped-count counter. | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q04.4 | First OTLP metrics: frame time percentiles, cell count, memory per subsystem, request queue depth. Server and  … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q04.3 | Metered runs belong to S59, not S04. Scope as the owner states it: pre-determined, pre-coded or recorded runs  … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q05.2 | Fixes carry text edits in the first version (ASL source, text-form assets). The `Fix` edit variant stays open  … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q06.2 | Crash dumps stay in a local database. Next iteration attaches them to the project's bug and crash reports (iss … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q05.3 | (2026-12-09) `Fix` gains a record-edit kind now (`RecordEdit { AssetPath at; String value }`, a second list be … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q05.4 | (2026-12-09) Storage keeps its typed error signatures; a `toDiagnostic(error, location)` helper converts at th … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q05.5 | (2026-12-09, agent ruling; owner confirmed for now 2026-12-15) The default-material guid is injected (`Opt` on … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q05.6 | (2026-12-09, agent ruling; owner confirmed for now 2026-12-15) Import record override key `material` is the pe … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q05.7 | (2026-12-09, agent ruling; owner confirmed for now 2026-12-15) Override values are typed by key: `material` an … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q06.1 | In-house crash handler. "Crashpad" in earlier notes was a generic phrase for the need, not Google's library; n … | [diagnostics-and-crash](../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) |
| Q46.1 | In-house, no SQLite. Scale assumed: a few hundred tree types with variations, a few hundred rocks, each with c … | [editor-workflows](../topics/editor-workflows/work.md#decisions-2026-11-08) |
| Q44.1 | Mode-switched transform gizmo (translate, rotate, scale by mode) plus a selection outline always on; bounds, l … | [editor-workflows](../topics/editor-workflows/work.md#decisions-2026-11-08) |
| Q44.2 | Day-one picking: geometry, light icons and gizmo handles; audio and physics proxies through the richness toggl … | [editor-workflows](../topics/editor-workflows/work.md#decisions-2026-11-08) |
| Q44.3 | Richness gizmos editor-only first; the overlay fragment is written so a game debug overlay can reuse it. | [editor-workflows](../topics/editor-workflows/work.md#decisions-2026-11-08) |
| Q54.1 | First acceptance scenario for the test driver: import a glTF, place it, move it with a gizmo, save, reload, co … | [editor-workflows](../topics/editor-workflows/work.md#decisions-2026-11-08) |
| Q45.1 | Per-asset undo sessions: one linear undo and redo stream per open document plus the scene's own; cross-documen … | [editor-workflows](../topics/editor-workflows/work.md#decisions-2026-11-08) |
| Q39.1 | Not simply SDL3. Spike the difference (W39.0) with the goal of native integration for Win32, iOS, macOS, Wayla … | [input](../topics/input/work.md#decisions-2026-11-09) |
| Q39.2 | Prioritised set of contexts. Known downsides accepted: priorities form a shared namespace that must be named c … | [input](../topics/input/work.md#decisions-2026-11-09) |
| Q52.2 | ICU with trimmed data. | [localization](../topics/localization/work.md#decisions-2026-11-08) |
| Q52.1 | In-house Fluent-like message syntax subset now, kept MessageFormat 2 compatible; no wait for ICU MF2. | [localization](../topics/localization/work.md#decisions-2026-11-08) |
| Q23.2 | Plan the upscaler seam but do not focus on it: relying on an upscaler means something upstream went wrong. FSR … | [materials-post](../topics/materials-post/work.md#decisions-2026-11-08) |
| Q16.2 | The engine defines its own canonical parameter set, derived from its layer model. Importers map glTF (and late … | [materials-post](../topics/materials-post/work.md#decisions-2026-11-09) |
| Q22.1 | Moment-based OIT only if weighted blended fails the quality bar set in the design. | [materials-post](../topics/materials-post/work.md#decisions-2026-11-09) |
| Q16.1 | Fixed layer set now; the open layer stack is a planned later feature, so the layer model and the material tabl … | [materials-post](../topics/materials-post/work.md#decisions-2026-11-09) |
| Q23.1 | AgX (filmic) as the game view default; Khronos PBR Neutral for asset verification. The asset preview can switc … | [materials-post](../topics/materials-post/work.md#decisions-2026-11-09) |
| Q18.1 | Start with a vendored meshlet builder. W18.1 first produces a comprehensive comparison of the options (meshopt … | [micropolygon](../topics/micropolygon/work.md#decisions-2026-11-08) |
| Q18.2 | Mesh shaders are a required feature (Q12.2), so the mesh-shader path is the baseline cluster raster path and t … | [micropolygon](../topics/micropolygon/work.md#decisions-2026-11-08) |
| Q18.3 | Geometry page is 128 KiB, two storage chunks, as an explained `inline constexpr static` (see the constants rul … | [micropolygon](../topics/micropolygon/work.md#decisions-2026-11-08) |
| Q37.1 | Start with a vendored navmesh library. W37.0 first produces a comprehensive comparison of the options (Recast  … | [navigation](../topics/navigation/work.md#decisions-2026-11-08) |
| Q37.2 | Server-only simulation with 100 to 200 ms visible reaction latency is rejected: combat will be snappy and part … | [navigation](../topics/navigation/work.md#decisions-2026-11-08) |
| Q55.1 | A C QUIC library under MIT or BSD is acceptable if it is frequently maintained, has a security reporting proce … | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q59.1 | (b) same compiler across machines for the simulation bundles, (a) same binary elsewhere. The agent-sync explor … | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q55.2 | Custom UDP protocol first for the real-time channel. QUIC, HTTP/3, HTTP/2 and the web protocols exist for buil … | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q56.1 | Prediction scope: local actor and its mount (tier T0), for now. | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q56.2 | Scheduled-start delay `d` per cell from the 90th-percentile one-way delay of clients in range, clamped to 40 t … | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q56.3 | Players whose link exceeds the cap see late actions; `d` never grows for everyone in range. In dense areas a g … | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q56.4 | Engaged-tier (T1) cap starts at 32 predicted non-local entities per client, as an adjustable floating value tu … | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q57.1 | Tick-rate degradation with admission limits as the baseline. Two further candidates need measurement in W57.0  … | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q57.2 | Own journal files through the storage system; an external database adapter interface is reserved. | [networking-mmo](../topics/networking-mmo/work.md#decisions-2026-11-08) |
| Q30.1 | Spike (W30.0) decides between Gerstner and spectral components for the authoritative height layer. The owner i … | [ocean-fluids](../topics/ocean-fluids/work.md#decisions-2026-11-09) |
| Q30.2 | Four cascades at 256² as the measured starting point; W30.1 raises resolution where the spike shows aliasing. | [ocean-fluids](../topics/ocean-fluids/work.md#decisions-2026-11-09) |
| Q31.1 | Own bundle. Fluids are a separate domain and get their own bundle (`Engine.Fluids` after the W10.3 rename) wit … | [ocean-fluids](../topics/ocean-fluids/work.md#decisions-2026-11-09) |
| Q31.2 | First version: splashes and spray plus a local gas solver (smoke, fire, dust); shallow-water inserts and the f … | [ocean-fluids](../topics/ocean-fluids/work.md#decisions-2026-11-09) |
| Q24.2 | The owner will rename `Engine.PFX` to `Engine.Physics` and `Engine.GFX` to `Engine.Graphics`. Following that s … | [particles-foliage](../topics/particles-foliage/work.md#decisions-2026-11-09) |
| Q24.1 | Particle-specific stage compiler over the shared node definitions first; migrate to the S47 IR when it exists. | [particles-foliage](../topics/particles-foliage/work.md#decisions-2026-11-09) |
| Q25.1 | Skip aggregate leaf LOD in the first version but plan for it: foliage overdraw is certain. W25.1 designs the a … | [particles-foliage](../topics/particles-foliage/work.md#decisions-2026-11-09) |
| Q34.1 | Accept `JPH_DOUBLE_PRECISION` if the measured cost is at or below 10%. The owner notes that if Jolt becomes a  … | [physics-cloth](../topics/physics-cloth/work.md#decisions-2026-11-09) |
| Q34.3 | Split builds per role: the Jolt debug renderer is compiled only into roles with a GPU. | [physics-cloth](../topics/physics-cloth/work.md#decisions-2026-11-09) |
| Q34.2 | Design for level 3 (adaptive body tier per actor: full body near players or during game events such as a siege … | [physics-cloth](../topics/physics-cloth/work.md#decisions-2026-11-09) |
| Q35.1 | Not a first-release target. Jolt soft bodies with LOD first (W35.2); GPU XPBD cloth stays the later chunk W35. … | [physics-cloth](../topics/physics-cloth/work.md#decisions-2026-11-09) |
| Q33.2 | Wait for the S47 graph compiler before any procedural graph authoring; generators are hand-written until then. | [procedural-generation](../topics/procedural-generation/work.md#decisions-2026-11-09) |
| Q33.1 | Default classification. Authoritative: terrain deltas and erosion, roads, rivers, settlements and structures,  … | [procedural-generation](../topics/procedural-generation/work.md#decisions-2026-11-09) |
| Q63.1 | MISRA C++:2023 is a reading list, not a compliance claim. | [quality-and-process](../topics/quality-and-process/work.md#decisions-2026-11-08) |
| Q63.2 | Exceptions banned in `Engine.*`; allowed in `Editor.*` tooling and in tests. | [quality-and-process](../topics/quality-and-process/work.md#decisions-2026-11-08) |
| Q62.2 | Performance band p95 within 10%; first scenarios: transform update, IO 1,000-request, scheduler fan-out. | [quality-and-process](../topics/quality-and-process/work.md#decisions-2026-11-08) |
| Q62.3 | clang-tidy plus CodeQL; no paid analyzer. | [quality-and-process](../topics/quality-and-process/work.md#decisions-2026-11-08) |
| Q26.1 | FLIP threshold per test, with a global default. | [quality-and-process](../topics/quality-and-process/work.md#decisions-2026-11-08) |
| Q64.1 | Doxygen is acceptable as a fallback to `clang-doc`, but only if it needs no additional annotations, macros or  … | [quality-and-process](../topics/quality-and-process/work.md#decisions-2026-11-08) |
| Q10.1 | Superseded 2026-11-24: modules adopted by the phased route (W10.2, PR #233). Originally: not a goal; W10.2 clo … | [quality-and-process](../topics/quality-and-process/work.md#decisions-2026-11-08) |
| Q62.1 | GitHub-hosted runners with lavapipe for unit and small automated tests, without stressing the runners. Evidenc … | [quality-and-process](../topics/quality-and-process/work.md#decisions-2026-11-08) |
| Q15.1 | Baseline GPU is the RTX 4070. Frame budget stays the proposed 16.6 ms at 1440p until the owner states otherwis … | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q12.2 | Shared with S12: RDNA3 and Ada Lovelace class, mesh shaders and ray query required. W15.0 records the feature  … | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q12.2a | Owner, 2026-12-15: the engine never uses driver-ID, vendor or architecture allowlists or blocklists for device … | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q07.1 | Per-cell origin once S40 exists, fixed 1 km threshold until then. Large-world adoption is the primary focus, b … | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q07.2 | Per-region offset first; the Jolt double-precision build is evaluated in W34.0. | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q14.1 | Hint-only in the render graph v2 that W14.2 implements: passes declare queue affinity and the graph derives th … | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q14.2 | One primary command buffer per pass, recorded in parallel on fibers and submitted in graph order. Secondaries  … | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q15.3 | Visibility buffer as 2x32 for the hardware raster path; the 64-bit atomic path arrives with the software raste … | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q15.2 | Resolve the visibility buffer into a thin G-buffer through material-classified resolve passes; transparency an … | [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md#decisions-2026-11-09) |
| Q01.2 | Upcasters per type by choice; record bytes by default, native structs where a type opts in. | [serialization-and-reflection](../topics/serialization-and-reflection/work.md#decisions-2026-11-08) |
| Q01.3 | Canonical YAML subset through the vendored `ryml`, schema-typed scalars, deterministic emitter rules (see code … | [serialization-and-reflection](../topics/serialization-and-reflection/work.md#decisions-2026-11-08) |
| Q09.2 | Closed attribute set first, safe and strict in-engine types. Plugin compatibility is kept in mind for later, n … | [serialization-and-reflection](../topics/serialization-and-reflection/work.md#decisions-2026-11-08) |
| Q01.4 | Decided 2026-11-20 (owner review): a record the reader did not fully understand loads, its save is refused (`s … | [serialization-and-reflection](../topics/serialization-and-reflection/work.md#decisions-2026-11-08) |
| Q01.1 | Required for evolution: type identity plus schema version, as Kubernetes' `apiVersion` and `kind` do. Top-leve … | [serialization-and-reflection](../topics/serialization-and-reflection/work.md#decisions-2026-11-08) |
| Q09.1 | No overload or template reflection. Visual scripting nodes are an instruction set, each node binds one reflect … | [serialization-and-reflection](../topics/serialization-and-reflection/work.md#decisions-2026-11-08) |
| Q19.1 | Virtual shadow maps are required; cascaded shadow maps are only the first implementation on the way there. W19 … | [shadows-gi](../topics/shadows-gi/work.md#decisions-2026-11-09) |
| Q20.2 | Probes are the probable target for diffuse GI. How they are built (grid, cascades, hardware traced, hybrid) is … | [shadows-gi](../topics/shadows-gi/work.md#decisions-2026-11-09) |
| Q20.1 | Deferred to W20.0 with a widened brief (see the chunk goal): the owner wants a detailed comparison that accoun … | [shadows-gi](../topics/shadows-gi/work.md#decisions-2026-11-09) |
| Q03.2 | Applied in the storage design section 2. IOCP first. The design and layout keep a DirectStorage backend in vie … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.3 | Benchmark decides. Candidates must be legally clear and must include a codec DirectStorage can decompress on t … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.4 | A package layout PDF exists at `docs/packages.pdf` in the engine checkout; the code is probably more complete, … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q08.1 | Explicit allocators plus a debug-only global hook. | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.1 | Applied in the storage design section 1.2: key = (storage instance, resource type). Not a flat key. Cache per  … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q40.3 | `Level` survives as a named cell set in the public API. | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.5 | In-flight cap 64 as the starting value, a constructor argument tuned by the W03.4 benchmark sweep (8 to 128).  … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.6 | A dropped batch future never cancels. `IoRequest` carries an optional `Arci keepAlive` that the batch holds un … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q40.2 | World scope stated by the owner for the partition design: massive terrains; multi-layered terrain-scale tunnel … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q40.1 | Recommendation accepted as the starting point: fixed leaf cells (256 m to start; forest and cave interiors dec … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.3 | **LZ4HC 9 per 64 KiB chunk**, not the zstd proposal: about one core at full drive speed (ratio 1.29) and fast  … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.5 | Default cap lowered from 64 to **32** and made a setting (W03.6). Measuring the drive at runtime to auto-adjus … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.7 | Package chunks are read unbuffered; buffered reads stay for metadata and editor files. Decided on the measurem … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.8 | No DirectStorage backend now; kept in view (GDeflate, `VK_EXT_memory_decompression`). | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.9 | Adjacent wanted chunks coalesce into requests of about 256 KiB. Never read more than was requested to make a r … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q03.10 | Texture import default changes; lossless while authoring in the editor. The image loader and stream chain need … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q40.2 | 2D columns with explicit, authored height layers (surface, cave levels), each with its own height band and pac … | [storage-streaming](../topics/storage-streaming/work.md#decisions-2026-11-08) |
| Q28.2 | Terrain v2 may ship before navigation consumes height layers. | [terrain](../topics/terrain/work.md#decisions-2026-11-09) |
| Q27.1 | 64 m tiles at 1 m height spacing (65x65 samples), 4x4 tiles per 256 m leaf cell; the tile matches the navmesh  … | [terrain](../topics/terrain/work.md#decisions-2026-11-09) |
| Q27.2 | 16-bit heights with per-tile min and max, plus a per-tile float32 fallback flag for extreme relief (tall cliff … | [terrain](../topics/terrain/work.md#decisions-2026-11-09) |
| Q28.1 | Dual Contouring (Hermite data, sharp carved edges for cave architecture) with Transvoxel-style LOD seams; a fi … | [terrain](../topics/terrain/work.md#decisions-2026-11-09) |
| Q29.1 | Authored volumes first; derivation from voxel caves follows once S28 exists. | [terrain](../topics/terrain/work.md#decisions-2026-11-09) |
| Q42.1 | HarfBuzz, FreeType and ICU are acceptable text vendors, ICU with trimmed data. The design chunk records each l … | [vector-ui-uikit](../topics/vector-ui-uikit/work.md#decisions-2026-11-08) |
| Q42.2 | Full primitive list for day one, paths last; W42.1 first checks GitHub issues #12 to #17 for what each primiti … | [vector-ui-uikit](../topics/vector-ui-uikit/work.md#decisions-2026-11-08) |
| Q43.1 | Semantic tree first, the Windows UI Automation provider planned as a later chunk; the design plans for it, but … | [vector-ui-uikit](../topics/vector-ui-uikit/work.md#decisions-2026-11-08) |
| Q42.3 | The shape-kind sort goes before binning: the encoder writes one stream per kind, so binning waves are uniform. … | [vector-ui-uikit](../topics/vector-ui-uikit/work.md#decisions-owner-2026-12-09) |
| Q42.4 | Curves in v1: quadratic Béziers exact in the shader; cubic Béziers flattened on the CPU into polylines, tolera … | [vector-ui-uikit](../topics/vector-ui-uikit/work.md#decisions-owner-2026-12-09) |
| Q42.5 | No backdrop blur in v1: the modal scrim is a plain dim. The layer split with a blur pass is W42.8's second ste … | [vector-ui-uikit](../topics/vector-ui-uikit/work.md#decisions-owner-2026-12-09) |
| Q42.6 | The fine stage skips unchanged tiles by running over a compacted dirty-tile list through `vkCmdDispatchIndirec … | [vector-ui-uikit](../topics/vector-ui-uikit/work.md#decisions-owner-2026-12-09) |
| Q48.1 | No licensed or paid software. In-house patcher only; Live++ is out, including the trial. W48.0 measures the in … | [visual-scripting-hmr](../topics/visual-scripting-hmr/work.md#decisions-2026-11-08) |
| Q47.1 | Confirmed for now: no C# or other managed runtime in the plan horizon; visual scripts compile to C++ (W47.0 wr … | [visual-scripting-hmr](../topics/visual-scripting-hmr/work.md#decisions-2026-11-08) |
| Q47.2 | Interpreter is editor-only for now; emitted C++ is mandatory for a shipped build. | [visual-scripting-hmr](../topics/visual-scripting-hmr/work.md#decisions-2026-11-08) |
| Q48.2 | First-party only: a shipped game loads only modules the game developer built and signed (including store plugi … | [visual-scripting-hmr](../topics/visual-scripting-hmr/work.md#decisions-2026-11-08) |
| Q21.2 | Both paths are likely needed in the end: procedural clouds for projects that will not author volumes, authored … | [volumetrics-weather](../topics/volumetrics-weather/work.md#decisions-2026-11-09) |
| Q21.1 | 32 km horizon for clouds and aerial perspective, 2 km froxel far plane with exponential slices. Defaults for n … | [volumetrics-weather](../topics/volumetrics-weather/work.md#decisions-2026-11-09) |

## Design sections marked Decided (17)

| Section | Topic |
|---|---|
| [6.1 Layout template (**Decided**)](../topics/actors-and-scene/actor-archetypes-design.md#61-layout-template-decided) | actors-and-scene |
| [6.3 Actor class and inheritance (**Decided**)](../topics/actors-and-scene/actor-archetypes-design.md#63-actor-class-and-inheritance-decided) | actors-and-scene |
| [6.4 Plain bodies by default, deducing this when overriding (**Decided**)](../topics/actors-and-scene/actor-archetypes-design.md#64-plain-bodies-by-default-deducing-this-when-overriding-decided) | actors-and-scene |
| [6.5 Registration and ActorClass (**Decided**)](../topics/actors-and-scene/actor-archetypes-design.md#65-registration-and-actorclass-decided) | actors-and-scene |
| [7.0 Component enumeration (**Decided**)](../topics/actors-and-scene/actor-archetypes-design.md#70-component-enumeration-decided) | actors-and-scene |
| [7.1 Moving slots (**Decided**)](../topics/actors-and-scene/actor-archetypes-design.md#71-moving-slots-decided) | actors-and-scene |
| [6.4 Frame reserve (**Decided** in direction by the owner 2026-11-18; the mechanism is **Proposal 6.2**)](../topics/concurrency-fibers/lane-policy-design.md#64-frame-reserve-decided-in-direction-by-the-owner-2026-11-18-the-mechanism-is-proposal-62) | concurrency-fibers |
| [2. Goals (**Decided**)](../topics/concurrency-fibers/promise-future-design.md#2-goals-decided) | concurrency-fibers |
| [7.3 Chaining (**Decided** semantics, **Proposal** mechanics)](../topics/concurrency-fibers/promise-future-design.md#73-chaining-decided-semantics-proposal-mechanics) | concurrency-fibers |
| [6.6 Cancellation token (**Decided** Q02.1, shape is a **Proposal**)](../topics/concurrency-fibers/scheduler-waitable-design.md#66-cancellation-token-decided-q021-shape-is-a-proposal) | concurrency-fibers |
| [7.3 Model (**Decided**: the repository rule for atomics in `Engine.Scheduler`)](../topics/concurrency-fibers/task-graph-design.md#73-model-decided-the-repository-rule-for-atomics-in-enginescheduler) | concurrency-fibers |
| [6. Park and wake (**Decided** by the owner 2026-11-13: park immediately, cascade wakes, no spinner budget)](../topics/concurrency-fibers/worker-policy-design.md#6-park-and-wake-decided-by-the-owner-2026-11-13-park-immediately-cascade-wakes-no-spinner-budget) | concurrency-fibers |
| [6.4 No spinner budget (**Decided**)](../topics/concurrency-fibers/worker-policy-design.md#64-no-spinner-budget-decided) | concurrency-fibers |
| [7.1 Count (**Decided** by the owner 2026-11-13: logical processors, a logarithmic system reserve, config)](../topics/concurrency-fibers/worker-policy-design.md#71-count-decided-by-the-owner-2026-11-13-logical-processors-a-logarithmic-system-reserve-config) | concurrency-fibers |
| [8. Config (**Decided**: the count comes from `Engine.Config`)](../topics/concurrency-fibers/worker-policy-design.md#8-config-decided-the-count-comes-from-engineconfig) | concurrency-fibers |
| [9. Model (**Decided**: the repository rule for atomics in `Engine.Scheduler`)](../topics/concurrency-fibers/worker-policy-design.md#9-model-decided-the-repository-rule-for-atomics-in-enginescheduler) | concurrency-fibers |
| [14.3 Where k is known: batch tasks and `parallelFor` (**Decided** by the owner 2026-11-20 in direction; shape **Proposal**)](../topics/concurrency-fibers/worker-policy-design.md#143-where-k-is-known-batch-tasks-and-parallelfor-decided-by-the-owner-2026-11-20-in-direction-shape-proposal) | concurrency-fibers |
