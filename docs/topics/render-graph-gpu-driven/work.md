# Work: Render Graph v2, GPU-Driven Renderer, Large-World Coordinates

**Systems** S07, S14, S15 · **Issues** [#89](https://github.com/Heliogrim/Heliogrim-Engine/issues/89), [#94](https://github.com/Heliogrim/Heliogrim-Engine/issues/94), [#95](https://github.com/Heliogrim/Heliogrim-Engine/issues/95) · **Track** B · **Milestone** M2
**Status**: <span class="hg-status summary">plan</span>. Work breakdown for [Render graph v2, GPU-driven rendering and large world](index.md).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).

## Cross-reference

| Existing page | What it already settles | Still open or in tension |
|---|---|---|
| [Render graph system page](../../systems/render-graph/index.md) | The "as is" graph (W14.0, verified on `master` `67dfe30b`): lifecycle, symbols, semaphore chain, limits, and what v2 keeps | Whether `Diverge`, `Converge`, `Selector` and `Bin` survive for data-dependent paths (W14.1) |
| [Engine vision note](../../plan/vision.md) and memory (2026-10-31) | Double world positions and camera-relative rendering are required by the MMO target; float ulp at 10 km is about 1 mm (jitter claim overstated) | Rebasing threshold decided by measurement, not by the claim |
| [Bounding volumes exploration](../actors-and-scene/bounding-volumes.md) | Options for CPU spatial queries | GPU culling owns its own bounds; CPU bounds stay for picking (S44) and interest |
| [Actor archetypes design](../actors-and-scene/actor-archetypes-design.md) | Scene mirror from archetype components | The render scene becomes GPU tables fed by the mirror |
| Viewport and gizmo notes (memory) | Large-world coordinates affect picking and gizmos | S44 works in camera-relative space |
| [Accel Lang work](../accel-lang/work.md) | `InterfaceDesc` per entry point | Pass declarations consume it (W14.1) |

## Architecture

- **Bundles**: `Engine.Graphics.RenderGraph` (+`.Compile`) evolve into v2 in place (declarations, compile cache, derived barriers, aliasing, queues). `Engine.Graphics.Render.Subpass/Impl` is superseded by declarative passes in a new `Engine.Graphics.Render.Passes`. New `Engine.Graphics.Scene.Gpu` (instance, material, geometry, light tables, upload rings) and `Engine.Graphics.Render.Culling` (frustum, HZB, meshlet culling, indirect argument generation), `Engine.Graphics.Render.Visibility` (visibility pass, classification, resolve). `Engine.Math` split out of `Engine.Common` with `dvec3` and `WorldPosition`. `Engine.Driver.Vulkan` gains bindless layout, timeline semaphores, multi-queue.
- **Layer**: L3 rendering, `Engine.Math` in L1.
- **Provides**: pass declaration API, compiled frame graph, GPU-resident scene, indirect draw pipeline, visibility buffer; `WorldPosition` for every system.
- **Consumes**: `InterfaceDesc` (S11), pipeline kinds (S12), `Waitable` for fences (S02), spans (S04), cell origin (S40), material requirements (S16).

```hg-diagram
flowchart LR
    MIR["Scene mirror<br/>components to models"] --> TAB["GPU tables<br/>instances, materials, geometry, lights"]
    TAB --> CULL["Culling<br/>frustum, HZB, meshlets → indirect args"]
    CULL --> VIS["Visibility pass<br/>{instance, triangle}"]
    VIS --> CLS["Classification<br/>tiles per material"] --> RESV["Resolve<br/>barycentrics, derivatives, shade"]
    DECL["Pass declarations<br/>+ InterfaceDesc"] --> CMP["Graph compile<br/>cull, order, barriers, alias, queues"] --> EXE["Record per pass on fibers → submit"]
```

## Code design

| Type | Contract |
|---|---|
| `PassDecl` | `{ name, kind, module: ref<InterfaceDesc>, extraUses (indirect args, readback), flags { asyncHint, persistent } }`; inputs and outputs come from the interface, never from hand-written lists. |
| `GraphBuilder` | Collects `PassDecl`s and resource declarations; `compile(hash) -> ref<CompiledGraph>` cached by graph hash; culling of unused passes, topological order, synchronization2 barriers and layout transitions, transient aliasing by lifetime interval in a pooled heap, queue assignment with ownership transfers. Errors are `Diagnostic`s naming the passes. |
| `CompiledGraph::execute` | Records each pass on a fiber into its own command buffer, submits in order; timeline semaphores complete into waitables for cross-queue and cross-frame waits. |
| `GpuSceneTables` | SoA buffers: `Instance { basis, int3 cell, float3 offset, materialIndex, geometryIndex, flags }` (camera-relative position computed on the GPU by the ASL built-in function `cameraRelative`), `MaterialEntry { paramOffset, featureBits }`, `GeometryEntry { meshletRange, bounds, cone }`, `Light`. Persistent mapped upload rings; dirty ranges from the mirror. |
| `CullingPipeline` | Instance frustum and HZB pass, meshlet cone and bounds pass, indirect argument buffer; two-pass occlusion with the previous frame's HZB. |
| `VisibilityBuffer` | `R32G32_UINT` or 64-bit `{ instance id, triangle id }`; classification pass bins pixels into per-material tile lists; resolve per permutation computes barycentrics and analytic derivatives. Deferred or forward output per Q15.2. |
| `BindlessSet` | One descriptor set with runtime arrays for sampled images, storage buffers, samplers; `nonuniformEXT` indexing expressed in ASL. |
| `Transform` | `Transform { Location(dvec3) translation; Rotator rotation; vec3f scale }`, translation parent-relative; `getUniverseTransform` folds translation in double. |
| Per-view camera | Sticky reference cell plus the camera's float offset to it per view, passed to `cameraRelative`; views within about 1 km share one conversion; no rebasing in rendering (the CPU never rebuilds camera-relative floats). |

Placement: `Engine.Graphics.RenderGraph/{PassDecl,GraphBuilder,CompiledGraph}`, `Engine.Graphics.Scene.Gpu/Tables.hpp`, `Engine.Graphics.Render.Culling/`, `Engine.Graphics.Render.Visibility/`, `Engine.Math/{DVec3,Transform}.hpp` (math split later as `Engine.Math`). Tests: graph compile tests without a device (barrier derivation on fixtures), harness tests for culling and visibility, a 100 km origin test.

## Work chunks

### W14.0 Write the render graph "as is" system page · explore · done 2026-11-24

- **Goal**: read `Engine.Graphics.RenderGraph` and `.Compile`, the subpass implementations and `VkRCmdTranslator`; describe the lifecycle with source links; list what v2 keeps.
- **Output**: `systems/render-graph.md` filled from the template.
- **Result**: [Render graph system page](../../systems/render-graph/index.md), first written 2026-11-16 against `a7252c7f`, re-verified on `master` `67dfe30b` (the modules conversion moved `RenderTarget` to `Engine.Graphics.Render`, `Graphics` to `Engine.Graphics.Core` and `SubPass` to `Engine.Graphics.RenderGraph`; behaviour unchanged). New section [What v2 keeps](render-graph-v2-design.md#appendix-a-what-v2-keeps-from-the-v1-system-page): keep the compile/runtime split, gather-before-record phases, resource descriptions, imported targets, the command buffer and translator, the renderer registry; replace links and visitors, the semaphore chain, per-pass fence waits, pass-owned textures; delete the `rep` adapter; open for W14.1: the data-dependent node types. No engine change.

### W07.1 Large-world coordinates design · design · done 2026-12-17 (accepted by the owner; written 2026-12-03, owner rulings recorded 2026-12-16; [design](large-world-design.md))

- **Goal**: `Transform` change (`Location` as dvec3, `Rotator` kept), `getUniverseTransform`, per-instance cell plus offset with camera-relative evaluation through an ASL built-in function, no rebasing in rendering, math split later as `Engine.Math` (C10/C11), a fixed-origin project mode for small-scale games (Q07.1), consumers list (physics, audio, navigation, picking, gizmos).
- **Inputs**: `HierarchyComponent`, `Engine.Math.Test`, UE5 LWC docs (verified).
- **Output**: `architecture/large-world-design.md`; plan.
- **Questions**: Q07.1, Q07.2.
- **Result**: [Large-world design](large-world-design.md), accepted by the owner 2026-12-17: double `WorldPosition`, a 48-byte `Transform`, a double fold, GPU instance data as `int3` cell plus `float3` offset with the camera-relative position computed per frame by an ASL built-in (no rebase machinery), a compiled-out cell part for small games, consumers and a W07.2 step order. The 15 owner rulings are recorded 2026-12-16 (section 17 of the design) and were accepted 2026-12-17; Q-017 is ruled B (one registered step `0 -> 1`).

### W07.2 Implement double world positions · execute · after W07.1

- **Done when**: a test world 100 km from the origin renders without jitter, shown by differential tests that store no reference data (no golden video, ruling 12); transforms fold translation in double. `Engine.Math` becomes its own bundle in the module-splits run (#75), not in W07.2 (rulings 10 and 11).
- **Note (owner, 2026-12-20)**: W15.10 to W15.19 run before W07.2 on an interim (large-world record layout, today's float translation, cell 0); only W15.20 waits for W07.2. The W07.2 step order is amended for now ([large-world design 16](large-world-design.md#16-migration-order-for-w072)). The physics wrapper in review already adds `WorldPosition`.

### W14.1 Render graph v2 design · design · done 2026-11-25

- **Goal**: declaration API, compile and cache, barrier derivation with synchronization2, aliasing, queue assignment, fiber recording, editor versus game composition fragments.
- **Output**: `architecture/render-graph-v2-design.md`; plan.
- **Questions**: Q14.1, Q14.2.
- **Result**: [Render graph v2 design](render-graph-v2-design.md), accepted by the owner 2026-11-25 after a builder check and a review of design and plan. Owner decisions in the design and the [exploration](rendering-composition-exploration.md): Q14.3 to Q14.11 and Q15.4 (blocks in declarative C++, shape hysteresis, settings recompile, switches one-of with diverge zones, release delay, reorder-only optimiser, material outputs as own resource set, channel packing designed but off, dynamic rendering after a benchmark, side-by-side migration with a legacy rename). Plan untracked in the engine checkout: `docs/superpowers/plans/2026-11-25-render-graph-v2.md` (22 tasks: legacy split, device-free core with next-generation fixtures, Accel storage access, device layer, migration, measurements).
- **Owner input (2026-11-24)**: the owner's picture of the whole rendering system is recorded in [Rendering composition](rendering-composition-exploration.md): engine shape, effect blocks and materials feed one demand-driven graph that owns resources and gets an optimiser step. Proposed for this chunk, not confirmed: block format, [demand flow](rendering-composition-exploration.md#demand-flow-proposal), [resources](rendering-composition-exploration.md#resources-and-intermediates-proposal), [optimiser](rendering-composition-exploration.md#optimiser-proposal); follow-up questions Q14.3 to Q14.8 are [listed there](rendering-composition-exploration.md#open-questions-for-the-owner).

### W14.2 Implement render graph v2 and migrate existing passes · execute · done 2026-12-04 (merged: PRs [#364](https://github.com/Heliogrim/Heliogrim-Engine/pull/364) and [#343](https://github.com/Heliogrim/Heliogrim-Engine/pull/343))

- **Result**: [system page](../../systems/render-graph/index.md) describes the merged system; [design 13a](render-graph-v2-design.md#13a-rulings-and-changes-from-the-w142-run-merged-2026-12-04) lists the rulings. Built, not wired: `Demand`, host tasks, `Unwritten` runtime actions, event-driven switches. Not delivered against #94: parallel recording proof (#302), image match (replaced by per-block checks). Legacy graph deleted 2026-12-05 (#298, PR #369). Open: #299 to #342, #355 to #362; frame-safe resource access is #360.

- **Also (from W11.2, 2026-11-16)**: delete the `rep` symbol adapter of [Accel Lang design 7.8](../accel-lang/accel-lang-design.md#78-what-is-removed); resource binding moves to interface string ids.
- **Done when**: the existing passes run as declarations; validation layer reports no synchronisation errors; transient memory drops measurably.
- **Owner input (2026-11-24)**: the graph allocates its own resources with a stable, delayed release; the two-generation cache that already exists is unwired, see the [reality check](rendering-composition-exploration.md#current-code-reality-check). BRDF-IBL is the owner's example of a block that is skipped when no material uses it.

### W14.3 Implement host read (queue lanes C3) · execute · in progress (readback on `master`; engine access and test migration in draft PR #606; slot-age check waits for W15.13)

- **Result, second part** (draft PR [#606](https://github.com/Heliogrim/Heliogrim-Engine/pull/606), 2026-12-26, not merged): the `rendered` hook of `GraphFrameDriver` receives the `FrameResult`, so engine renderers can use readbacks; `ComputeKindTest` reads back through `readback()` and waits on the frame's timeline value. The wait in `FunctionTier` was never a `waitIdle` readback: it already waits on the queue timeline.
- **Open**: the condition below (no check or test for reused slots yet; it starts when W15.13 is merged). For C7: `Engine.Graphics.Gpu.Test` had 144 `waitIdle` calls before #606, not 108, and has 141 after it. 33 of them still guard a readback, 76 are teardown waits, and 32 fit neither column of the C7 row (owner call in #606). When #606 is merged, the limits on `GraphFrameDriver::frame` in the render graph and GPU resources system pages are out of date.
- **Goal** (accepted 2026-12-18, from [W15.1 section 17](gpu-driven-design.md#17-left-for-later-and-row-changes-applied-2026-12-18)): chunk C3 of the [queue lanes and host access design](queue-lanes-host-access-design.md#8-migration-one-plan-per-chunk): `Access::eHostRead`, `readback()` for buffers and images, the readback ring at adoption, the `eWhenReadbackSlotFree` run policy, the `FrameResult` readback list, the host barrier and `ReadbackProbe`; `SceneGpu::readImage` and `IblHelpers` move to it. Consumers: the Dev overflow counters (W15.2), editor picking (W44.3), virtual-texture and page feedback (W18.7); C7 (test migration) follows it. It needs a single lane only.
- **Condition (owner, 2026-12-25)**: slots of the GPU scene tables are reused as soon as the freeing frame retires. Record the frame in which a slot was handed out, and ignore readback results from older frames, for instance and geometry ids. Test it with a slot that is freed and reused while a readback is in flight.
- **Output**: code on its own branch; section in the render graph system page.
- **Done when**: the tests that read back today read back by awaiting the frame's timeline value, with no `waitIdle` (queue lanes C3 done-when).

### W15.0 Decide the GPU minimum spec · explore · done 2026-12-15 (accepted by the owner; [page](gpu-minimum-spec.md))

- **Goal**: record the feature matrix for the decided minimum spec (RDNA3 and Ada Lovelace, mesh shaders and ray query required, Q12.2 and Q15.1) in #95 and on the site; no optional tiers.
- **Questions**: Q12.2, Q15.1.
- **Result**: [GPU minimum spec](gpu-minimum-spec.md): feature matrix for RDNA3 and Ada Lovelace (RTX 4070, RX 7600, lowest Ada part, lavapipe) with sources, status on `master` and #343; gap: no feature that the rulings or their dependencies require (mesh, ray query, acceleration structures, buffer device address, descriptor indexing, 64-bit atomics) is enabled on either, where "required" means named by a ruling or design, not checked at startup (`shaderInt64` and `multiDrawIndirect` are enabled only when supported, through the core 1.0 feature struct, and not checked); conflicts with the #95 text and stale Questions rows listed; unnumbered ADR draft and #95 text draft. Owner calls 1 to 9 open (call 1 may already be settled by accel-lang-design.md:145).
- **Result (2026-12-15)**: accepted by the owner. Owner calls OC1 to OC9 ruled: Vulkan 1.3; no driver version floor; admission by feature check only (full section 3.2 set, message names the missing feature); parts outside the RDNA3 and Ada class that pass run with no guarantee (not tested, not supported), not a tier; Mesa 24.1.0 or later for lavapipe; mesh stability recorded as a risk; `shaderBufferInt64Atomics` and `shaderInt64` in the startup check, image atomics with QSG.16. Recorded as [ADR-0015](../../decisions/adr/0015-gpu-minimum-spec.md).

### W15.1 GPU-driven data contracts and binding design · design · done 2026-12-18 (accepted by the owner, several calls for now; [design](gpu-driven-design.md))

- **Goal**: first part of the split GPU-driven design (owner ruling 2026-12-18; parts: W15.1, W15.4, W15.5). GPU tables (instance with cell and offset and basis encoding, geometry, material slot as boundary only, light, skinned and deformed bounded by W36.1) with live counts; ID contract (instance, visible-cluster and triangle id widths) and the visibility-buffer payload (2x32 now, 64-bit at S18 stage 3); the previous-frame record; light data under large-world ruling 22; the geometry source for W15.2 (legacy clamped sparse pool or page pool G3/G4) with its B8 consequence, and the B8 seams (TLAS instance buffer, DGC); the TLAS from the instance table and graph-owned acceleration-structure allocation (pipeline-kinds ruling 14); `BindlessSet` and the push-constant block that replace W12.2's test-only indirect-bindable layout (pipeline-kinds ruling 12), reconciled with render graph N1; the scene mirror's change stream, dirty ranges, persistent scatter upload and readback declarations; the render graph 4a vocabulary (resource sets, views, write versions, `previous()`, buffer size rules) and the chunk that builds it; the device features whose first user is W15.2.
- **Output**: [gpu-driven-design.md](gpu-driven-design.md) (sections for this part; the old `architecture/gpu-driven-design.md` path is stale); the W15.2 plan is written after W15.4 is accepted.
- **Questions**: QSG.16 (with W18.5; recommended: 2x32 until S18 stage 3, then one 64-bit target; see [visibility buffer](../../sources/research-open-topics.md#visibility-buffer)).
- **Result**: [design](gpu-driven-design.md) written 2026-12-18, accepted by the owner 2026-12-18. All owner calls OC1 to OC10 ruled (OC2, OC4 with QSG.16 = yes, OC5, OC6, OC7, OC9 and OC10 "for now"; OC3 = B' with the owner's density goal handed to W15.4 as a dynamic-instance culling seam; OC6 = A with both legacy pool buffers clamped to `min(maxBufferSize, maxStorageBufferRange, 2 GiB)` on all vendors; OC7 = A with the rename rule and the last-reader retire tag; OC9 amends the TLAS sentence of large-world ruling 17 for now). No B8 for W15.2 (u32 indices); the first B8 consumer is the TLAS (W15.6). The new work ids W11.8, W12.5, W02.21, W14.3, W18.9, W18.10, W18.11 and W15.6 were accepted 2026-12-18 and exist as rows. Part 2 (W15.4) and part 3 (W15.5) are open.

### W15.4 GPU culling and draw generation design · design · done 2026-12-20 (accepted by the owner with the text fixes of the independent review; OC11 to OC21 for now where marked; [design](gpu-driven-design.md#18-part-2-culling-and-draw-generation))

- **Goal**: second part of the split GPU-driven design (see W15.1). Views, view groups, shadow views and multi-view batching, and the `GpuDrivenPush` fields; static blocks, the escaped list and the cull-node contract that the dynamic-instance hierarchy (W15.7) fills; bounds with R4 and `boundGrow`, and the layer test; two-phase HZB including its build; item reservation, the expansion pass, the visible-item list, the overflow and sentinel rule and the item bit split; draw records, draw granularity and `drawBase`; raster bins (geometry-effect variants of Q15.2, masked, Q16.10 tier variants, mirrored, the bin count as a budget); commands and the count split; the vertex fetch mode on the legacy pool (fixed-function, u32 decode, or `scalarBlockLayout` with an ASL packing item and an ADR-0015 amendment); the DGC decision rule for raster and shading bins (W15.5 consumes it) and DGC preprocess; naming the chunk that runs the mesh-task measurement; the B6 first user; the LOD hook for S18 (W18.3); async hints (Q14.1); the per-instance camera-relative switch point. The dynamic hierarchy is not part of W15.4 except the cull-node contract (split ruled by the owner 2026-12-19, S1 = A).
- **Output**: sections of [gpu-driven-design.md](gpu-driven-design.md); the W15.2 plan (with W15.1). The owner round runs after W15.8 reports. The W15.2 plan is written (2026-12-20): W15.2 is split into the chunk rows W11.9 and W15.10 to W15.22, with W15.2 kept as the closing umbrella (see the W15.2 row below).
- **Questions**: Q16.10 (deformation tiers, shared with W16.1, W18.1 and W18.5), R4 of the [rendering core exploration](rendering-core-exploration.md) (bound contract). Q15.2 and Q15.4 are decided inputs.
- **Owner input (2026-11-24)**: culling and HiZ are engine shape, never a material requirement. See [layers](rendering-composition-exploration.md#layers-proposal) and the decided Q15.4 (one render path) under [open questions](rendering-composition-exploration.md#open-questions-for-the-owner).
- **Result**: draft written 2026-12-19 ([design, section 18](gpu-driven-design.md)), revised the same day after an adversarial review; owner calls OC11 to OC21 (OC14, OC15, OC17 to OC20 decidable now; OC11, OC12, OC13, OC16, OC21 pending W15.8); row changes proposed in 18.18; owner round after W15.8; owner rounds 1 to 3 on 2026-12-19: OC11 to OC21 ruled (OC11, OC12, OC13, OC16, OC19, OC21 for now, pending W15.8). W15.8 owner round and spike round b on 2026-12-20, independent review 2026-12-20 (0 blockers, 9 major text fixes applied), accepted 2026-12-20.

### W15.7 Dynamic-instance culling hierarchy design · design · done 2026-12-20 (designed and ruled 2026-12-20 (section 20), OC22 to OC27 for now; [design](gpu-driven-design.md#20-part-4-dynamic-instance-culling-hierarchy-w157))

- **Goal** (accepted 2026-12-19): a per-frame GPU-built culling hierarchy over dynamic (moving) instances for the owner's density goal (massive density of static and moving entities, [gpu-driven-design 14.0 item 3](gpu-driven-design.md)), ids unchanged, filling the cull-node contract of W15.4. Bounded by pipeline-kinds ruling 13: the round count follows from known sizes, a data-dependent depth is a loop inside one workgroup, or the levels are fixed. Game-facing policies: cell size, rebuild or refit cadence.
- **Output**: a section of [gpu-driven-design.md](gpu-driven-design.md); the W15.9 plan.
- **Result** (2026-12-20): [section 20](gpu-driven-design.md#20-part-4-dynamic-instance-culling-hierarchy-w157) drafted, adversarially reviewed and ruled by the owner (OC22 C sorted leaves with F as fallback, OC23 A, OC24 A, OC25 A, OC26 B amending OC19's size wording, OC27 A; all for now, pending run (a3)).
- **Result (W15.4 acceptance, 2026-12-20)**: fills the cull-node contract of 18.4 in section 20.3 of [the design](gpu-driven-design.md#20-part-4-dynamic-instance-culling-hierarchy-w157).

### W15.8 GPU-driven culling and draw measurement spike · explore · done 2026-12-20 (all runs measured, owner round and spike round b ruled; [results](gpu-driven-spike-results.md))

- **Goal** (accepted 2026-12-19): a standalone Vulkan harness, optimized build only, on the owner's RX 9070 XT (RDNA4). It measures the candidates the W15.4 draft names: (a) flat instance cull at 100k and 1M instances with 0, 10 and 50 % moving share; (b) HZB build at 1440p and 4K, plus the second-phase overhead; (c) `drawIndexedIndirectCount` at 1M draws with `instanceCount = 1` against instanced batches; (d) the cost of N mostly-empty per-bin count draws; (e) fixed-function fetch against u32-decode pulling on 52 B vertices (scalar only if W15.4 keeps it); (f) optional: visibility-buffer overhead at low density, for W15.5. Not measurable here: RTX 4070 and Ada, the RDNA3 floor (RX 7600), DGC execution-set switches (pipeline-kinds ruling 18). Calls decided on these numbers stay "for now" with a named re-measure point.
- **Runs added (design 18.18, applied 2026-12-20)**: (a2) multi-view batching, (g) DGC and flattened dispatch, (h) shadow views without occlusion, (i) size bound, (j) emit aggregation; options B and C in run (c). Not measurable: single-pipeline DGC sequences (enabling the feature stops ordinary draws on driver 26.12.1).
- **Re-measure hardware (owner, 2026-12-20)**: the owner's only GPU is the RX 9070 XT. The re-measures of the "for now" calls in the W15.2 chunks run on that machine. Re-measures on an RTX 4070 or RX 7600 wait for a distributable measurement setup and gate no chunk.
- **Output**: numbers in [research.md](research.md) (or a page linked from it); runs before the W15.4 and W15.7 owner rounds.
- **Follow-up (2026-12-20, measured 2026-12-20, [results](gpu-driven-spike-results.md#run-a3-dynamic-instance-hierarchy-w157))**: run (a3) in the same harness decides OC22, OC23, OC24 and OC25 "for now" and gates W15.9 (rules and parameters in [design 20.10](gpu-driven-design.md#2010-what-must-be-measured-run-a3-proposal)).
- **Spike round b (2026-12-20, 9 repeats, [results](gpu-driven-spike-results.md#spike-round-b-2026-12-20))**: re-measure of the phase-mode key (OC11) and the OC13 C modifier; owner ruled both "for now": the main view is mixed into the shadow batch, and the min/max sampler is taken for the HZB build (test side stays 4-tap; open check whether ADR-0015's minimum spec guarantees `samplerFilterMinmax`). Re-check the key once the frame graph has a separate shadow-culling lane ([design 18.15.0](gpu-driven-design.md#18150-rulings-2026-12-19)).

### W15.9 Implement the dynamic-instance culling hierarchy · execute · deferred (run (a3), owner 2026-12-20)

- **Goal** (accepted 2026-12-19): the hierarchy of W15.7 on W15.2's culling.
- **After (W15.2 split, owner 2026-12-20)**: W15.21, W15.7 (it fills the cull-node GPU segment that W15.14 lays out and W15.21 walks).
- **Scope (design 20.15, 2026-12-20)**: the host's written-slot list over every write path (12.2's scatter and bulk regions, spawn, despawn, `GeometryCullClass` writes), `DynBlockFirst` and `DynCellIndex` ([design 20.2](gpu-driven-design.md#202-shape-of-c-proposal)).
- **Done when**: a scene with a high moving-instance share culls dynamic instances through the hierarchy, measured against `noBlockCull` (estimate, measured in W15.9); (a3)'s decision rule holds on the W15.9 re-measure and the coverage check of [design 20.10](gpu-driven-design.md#2010-what-must-be-measured-run-a3-proposal) passes (every live dynamic id exactly once in `ids`, every leaf box contains its members' bounds).
- **Deferred (run (a3), owner ruling 2026-12-20)**: flat stays the default for dynamic instances; no trigger inside the measured range. If leaves are ever built: OC24 refit every 4 frames, OC23 64 m sub-cells (`b = 2` at 256 m cells, leaf size 64), no size bit, `DynCull` kept. Option F (host grid) is the first thing to try if dynamic culling ever shows as a cost; not designed now.
- **Gate (2026-12-20)**: go or no-go on run (a3): `sortedLeaves` must beat flat by the 10 % rule of design 20.10 (OC25), otherwise W15.9 is deferred with a recorded trigger.
- **Plan**: written after W15.7 is accepted; W15.7 is accepted, the plan waits for (a3).

### W15.5 Visibility-buffer classification, resolve and light culling design · design · after W15.1

- **Goal**: third part of the split GPU-driven design (see W15.1). Classification and shading bins; resolve (barycentrics, derivatives, attribute fetch); the thin G-buffer (QSG.24, closure budget Q16.9, ownership Q14.8); the boundary of the uber shader per material class (R3) to W16.1; the material table boundary to W16.1; cell-aware shader functions (large-world 7.5, joint with W16.1); light culling (QSG.7, froxels or tiles with Z-binning; QSG.15 froxel slice shared with W21.1; the execute row that owns it is W15.3); virtual-texture feedback writes from resolve and forward (S17); the decal-list slot only (decals are W16.1); the forward-pass seam only (transparency W22.1, hair and water are owned elsewhere).
- **Output**: sections of [gpu-driven-design.md](gpu-driven-design.md); the W15.3 plan is written after W16.1.
- **Questions**: QSG.7, QSG.15, QSG.24, Q16.9; Q15.2 and Q15.3 as decided inputs (decided 2026-11-09, see the Decisions table below).
- **Owner input (2026-11-24)**: intermediates such as the G-buffer belong to the system, not to materials (Q14.8). See [layers](rendering-composition-exploration.md#layers-proposal).

### W15.2 Implement GPU tables, culling and indirect draws · execute · after W15.19, W15.17

- **Split (owner, 2026-12-20)**: W15.2 is the closing umbrella of the chunk rows W11.9 and W15.10 to W15.22 below; it is closed when W15.19 and W15.17 are done (W15.17 is not on W15.19's chain). Dependencies before the split: `after W15.1, W15.4, W14.2, W07.2, W11.5 (B5, B6)`. W15.1 and W15.4 are done; W14.2 and W14.3 come through W15.10 and W15.11; B5 comes through W11.9; B6 is dropped (OC21 = B, OC13 without D-q leave it no user); W07.2 moves to W15.20 (OC-P2 = B, interim accepted by the owner). W15.20 is not part of this row's done-when. The 4-tap test of W15.16 reads the HZB with `sample_lod` at texel centres ([design 18.7](gpu-driven-design.md#187-two-phase-hzb-and-its-build-proposal-owner-call-oc13)); a texel read with an explicit level is the proposed W11.5 item B11 (chunk W11.10), which gates no chunk of this split.
- **Scope added by Part 2 (W15.4, accepted 2026-12-20; distributed by the split)**: the at-most-once guards and the Dev uniqueness check of 18.4 (W15.21); Morton-ordered block fill of 18.3 (W15.12); the flat batch with leaves as roots and the main view mixed into the shadow batch (OC11 = B, spike round b; W15.21); OC19's size rule with caps from run (i) (W15.14, W15.19); the HZB test and sizing of 18.7 with the per-level build and the min/max sampler on the build side, test side 4-tap (OC13 = A plus C; W15.16); the 2D indirect dispatch rule of 18.2 (W15.21); the count split with one count per sub-range of 18.10 (W15.10); `rasterBinBudget` default 512 (OC14; W15.22); the ADR-0015 amendment for `samplerFilterMinmax` and `filterMinmaxSingleComponentFormats` (OC-P3 = A; W15.16). Not added: cell nodes and the overlap batching of OC11 = C; the subgroup admission item of OC21 = A.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`. The scope and done-when lines below are the row as it stood before the split.

- **Scope (from [W15.1](gpu-driven-design.md#17-left-for-later-and-row-changes-applied-2026-12-18), accepted 2026-12-18)**: B5 for the `BindlessSet`, no B8 (u32 indices); GPU tables, size-class blocks, `scene::blockBounds` and the escaped list; flags and masks of OC10; scatter upload with the previous copy on the graphics lane; interim dirty marks; imported read-only resource sets (render graph 4a core; W11.8 adds reached sets and writer tables on it); the indexed-indirect, indirect-count and fill commands; the device features and limits of design section 13, including the storage-range gate and the clamp of both legacy pool buffers to `min(maxBufferSize, maxStorageBufferRange, 2 GiB)`; the ADR-0015 amendment of OC8.
- **Scope (OC26 = B, 2026-12-20, [design 20.15](gpu-driven-design.md#2015-row-changes-proposal-for-the-owner))**: the host's per-cell dynamic instance counts and `DynCellIndex` for OC19's dynamic term (they serve OC19 without W15.9's leaves); taken here if W15.2's re-measure of run (i) shows the dynamic term above 30 % of a view's bound, otherwise with W15.9 (OC26).
- **Done when**: a 1M-instance scene is culled and drawn by indirect draws; CPU submission time is near constant in instance count.

### W15.10 Indirect commands, W15.2 device features and limits, legacy pool clamp · execute · after W14.2, W14.3

- **Goal**: add the closed-set commands W15.2 needs and the features and limits they use, with the ADR-0015 amendment of OC8. W15.10 adds only the checks for its own features; the full ADR-0015 admission check is W15.23 (OC-P6 = A). Its own limits include `maxPerStageDescriptorStorageBuffers` and `maxDescriptorSetStorageBuffers` (owner, 2026-12-20: both join the ADR-0015 list with this chunk as first user; required value is the largest set-1 storage-buffer count of any W15.2 pass, [design 13](gpu-driven-design.md#13-render-graph-vocabulary-commands-and-device-features-w15-needs-proposal)); its first step confirms both values on the pinned lavapipe build.
- **Also (OC-P5, owner 2026-12-20)**: the Dev-only GPU timestamp query for the measurement points, taken from W26.4's scope and built through `RenderCommandBuffer` as W26.4 will use it.
- **Done when**: the three commands record and execute; the split path runs; the clamp holds on lavapipe; a device without one of the three features fails startup with its name.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.11 Imported read-only resource sets and the BindlessSet · execute · after W11.9, W14.2, W14.3

- **Goal**: build the render graph 4a resource-set core (imported, read-only: bind, contract check, set-level access) and the device-owned `BindlessSet` at set 0 with the 64 B `GpuDrivenPush` range (11.1 to 11.3), as amended N1.
- **Done when**: an N1 pass samples textures through set 0 by `nonuniform` index; a texture rename and a free during in-flight frames never rewrite a pending descriptor; legacy passes (shadow `u32 cascade` push) still render.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.12 GPU scene tables, block allocation, the cameraRelative built-in and the measurement scene · execute · after W15.10

- **Goal**: create `GpuSceneTables` per render scene with the records of 4.1 and 4.5, the cull-class tables `CullClasses` and `GeometryCullClass` of 18.6 (OC17 = D; read by W15.14's node distances and W15.21's tests) and the allocator of 4.4, and the one ASL built-in `cameraRelative` (large world 7.1) so every later pass converts positions in one place. Build the 1M measurement scene and its runner, since this is the first chunk that measures on it. Runs on the interim of OC-P2 = B: large-world record layout, today's float translation, cell 0.
- **Done when**: tables fill from a test scene through the seam; growth keeps content; the built-in passes large world test 1 (function tier); the legacy `staticInstancePool` path is untouched and still renders.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.13 Scatter upload, previous copy and interim dirty marks · execute · after W15.12

- **Goal**: move instance changes to the GPU tables per design 6 and 12.2 and stop the per-update full rewrite (12.1 interim).
- **Done when**: moving, teleporting and respawning instances in a test scene give `InstancePrevious` and `InstanceStamps` equal to a CPU model of section 6, including two updates between two draws and a redrawn update.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.14 Views, the node list and block bounds · execute · after W15.13, W15.11

- **Goal**: give the GPU the per-view data and the node bounds culling reads: `Views` with the 18.3 fields, the node list host segment (no `NodeChildren` and no cell nodes under OC11 = B), `scene::blockBounds` with node distances, the escaped list, and the OC19 host size bound. Shadow views (cascades, local lights) are view kinds of `Views` from this chunk on.
- **Done when**: every block bound read back equals a CPU reference of the derivation; the Dev bound check counts 0 violations on the test scene and 1 on a deliberately shrunk CPU bound; the host bound of each view is at least the CPU reference visible count, including a scene with escaped static instances.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.21 Cull nodes and instances: the flat batch cull · execute · after W15.14

- **Goal**: cull every instance for a batch of views on the GPU, without occlusion: `cull::prepare`, `cull::nodes`, `cull::instances` (single phase), node and instance tests in the order of 18.6, the LOD hook, the host batching rule, the mixed batch of round b with shadow views in it, and the conversion of GPU-grown counters into indirect dispatch arguments.
- **Done when**: for 1, 5 and 21 views, including a mixed batch of the main view and 4 synthetic cascade views, the per-view visible (instance, view) set equals a CPU reference exactly; 0 overflow; escaped instances emit once; an instance on an excluded layer never emits; the leaf list holds every host-segment leaf exactly once; the indirect arguments written by the appending threads (18.2) give correct dispatches at 0, 1, 65535, 65536 and above 65535 groups, and with a cursor past capacity.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.15 Draw generation: pairs, scan, scatter and item reservation · execute · after W15.21

- **Goal**: turn visible pairs into indirect draw commands per OC12 C: pair list per view partition, `cmd::scan`, `cmd::scatter`, `DrawRecord`, `SlotIndex`, `SlotBins`, item reservation.
- **Done when**: on a 10 K-instance scene the commands, draw records and item reservations read back equal a CPU model built from the CPU reference visible set; the slot-sum Dev check counts 0 faults; each of the three guards has a passing test that fails when the guard is removed; scan time and slot-structure memory are reported at 1 and 21 views (21 views plus the main view's phase 2) with the decision mix on the 1M measurement scene, beside the calc figures, and go to the owner (OC12 measurement point, design 18.8 and 18.15.0).
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.22 Raster bins and item expansion · execute · after W15.15

- **Goal**: draw the generated commands in raster bins and build the visible-item list: one `drawIndexedIndirectCount` per bin and phase, inline items and `cull::expandItems`. Main and shadow views both draw through bins (shadow views into depth-only targets). The bins draw today's forward effect until W15.3 (OC-P8 = A).
- **Done when**: a 10 K-instance scene drawn through the bins gives bitwise the same depth and colour as the legacy CPU loop drawing the CPU reference visible set (same vertex math on both sides, as the spike did); the synthetic cascade depth targets equal a CPU-loop draw of the same views; item ranges are disjoint and their sum equals the CPU sum.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.16 Two-phase HZB with the min/max build · execute · after W15.22

- **Goal**: two-phase occlusion for two-phase views: phase 1 against the previous HZB, `hzb::build` (OC13 A, per-level chain, with the C min/max sampler modifier for the build only), `cull::retest`, phase 2 draws, the history; 4-tap occlusion test; invalid history and cut handling. Carries the ADR-0015 amendment for `samplerFilterMinmax` and `filterMinmaxSingleComponentFormats` (OC-P3 = A); its first step confirms the feature bits and the HZB format feature on the pinned lavapipe build. Two HZB builds per frame (OC-P4), with the one-against-two measurement point here.
- **ASL**: the 4-tap test reads four texels with `sample_lod` and a nearest sampler at texel centres, and the HZB uses separate set-1 bindings (design 18.7, text fix 2026-12-20). W11.10 (texel read with an explicit level, proposed W11.5 item B11) replaces the read later and does not gate this chunk; the tests stay unchanged.
- **Done when**: every HZB level equals a CPU reference bitwise at 1917 x 1077, 1440p and 4K, MAX and MIN reductions; the two-phase visible set equals the CPU reference (phase 2 rescues disocclusion in the same frame); a camera cut draws only instances above `cutOccluderMinSize` in phase 1 and stays exact after phase 2.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.17 Dev overflow counters through readback · execute · after W15.15, W14.3

- **Goal**: read the Dev overflow and fault counters (12.3: 64 B per view) through `readback()` and show them in the Dev overlay and the log.
- **Done when**: forced overflow (a cap set below the visible count) shows the dropped count one readback ring depth later; the escaped-instance scene of W15.14 runs with 0 dropped pairs and items; Build has no readback.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.18 Switch the main scene passes to GPU culling · execute · after W15.16

- **Goal**: make the main view render through W15.12 to W15.16: render models write the GPU tables, the main view draws through the culled batch, and the legacy CPU draw loop and per-draw bind are removed from the main scene passes. Production shadow passes (today's four sun cascades, `DirectionalShadowPass`, and local-light shadow passes) stay on the legacy path until W19.2 (OC-P1 = A).
- **Done when**: the editor test scene renders against the legacy path (differential check, both paths in the same run, no stored reference image) within a stated per-pixel colour tolerance and a stated depth tolerance, in the form of large world test 3; the tolerance values are set in this chunk from the rounding-order change of `cameraRelative` and recorded in the test, not tuned after a failure. Lighting from point and spot lights and cascade shadows is inside the tolerance. Validation layer reports no synchronisation errors. The main passes no longer read `staticInstancePool`; lights stay on `lightSourcePool` until W15.20; geometry stays on the clamped legacy pool (OC6).
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.19 1M-instance done-when and baseline re-measure · execute · after W15.18

- **Goal**: carry the W15.2 row's done-when and re-measure every "for now" ruling that W15.2 can re-check on a real scene: a 1M-instance scene culled and drawn by indirect draws, CPU submission time near constant in instance count. Includes the ruling 21 switch point of design 18.12 (`cameraRelativeMode` `perVertex` against `perInstance`, 100 to 100 K vertices per drawn instance, 1M instances) on the interim cell 0.
- **Done when**: (1) the 1M measurement scene renders exactly (CPU-reference visible set on a counted frame); (2) at 10 K, 100 K and 1M instances, with the same view set, the recorded render command count per frame and the submit count per frame are identical; (3) host submission time is reported at the same three instance counts, OC19's per-view box tests included as their own column, nothing exempted from the total. If the total at 1M is not within the repeat spread of the total at 10 K, the table goes to the owner with the growing components named; W15.19 does not redefine the done-when.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.20 Large-world wiring: view groups and view lights · execute · after W15.19, W07.2

- **Goal**: the parts of W15.1's design that need W07.2's real cells: view groups (ruling 20), per-view sticky reference cells in `Views`, `WorldLights` and `ViewLights` with `lights::toView` (design 7, ruling 22: lights rewritten relative to a non-zero reference cell, only on their own change or a reference-cell change), the fixed-mode 48 B record and the cook-time built-in selection wired to the tables. The shader-side `cameraOffset` subtraction per light is already in W15.18. Not part of the W15.2 done-when.
- **Done when**: a scene 100 km from the origin culls and draws through W15.18's path without jitter (W07.2's differential tests extended to the culled path); lights are rewritten only on their own change or a reference-cell change.
- **Plan**: chunk plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-20-gpu-tables-culling.md`.

### W15.23 Implement the ADR-0015 admission check · execute · after W15.0

- **Goal** (owner ruling OC-P6 = A of the W15.2 plan, 2026-12-20): the full startup check of the [GPU minimum spec](gpu-minimum-spec.md) section 3.2 feature set, and the replacement of the wholesale core 1.0 feature copy (`Device.cpp:253-258`) with explicit enables. W15.10 adds only the checks for its own features; feature enables still land with their first user (pipeline-kinds ruling 24).

### W15.3 Implement visibility buffer and material resolve · execute · after W15.2, W15.5, W16.1 (material table layout)

- **Scope (from W15.1, accepted 2026-12-18)**: the storage usage of the legacy buffers (if W15.2 did not add it), the fragment `PrimitiveId` gate of OC8, and the item-based resolve fetch.
- **Scope (from W15.4, accepted 2026-12-20)**: the `u32[]` decode of `vertex_t` as a shared helper (18.11 of [the design](gpu-driven-design.md#18-part-2-culling-and-draw-generation)); its first user is the resolve fetch, since W15.2 draws with fixed-function fetch (OC15 = A).
- **Done when**: ten material permutations resolve from the visibility buffer and match the forward reference in the harness; light culling (W15.5) runs and feeds the resolve and forward passes.
- **Plan**: written after W16.1 is accepted (W15.3 runs after W16.1).

### W15.6 Implement GPU TLAS from the instance table · execute · after W15.12, W12.3, W11.5 (B3), W11.8

- **Goal** (accepted 2026-12-18, from [W15.1 sections 9 and 10](gpu-driven-design.md#10-tlas-from-the-instance-table-and-graph-owned-acceleration-structures-proposal)): the BLAS builder for legacy meshes (BLAS policy of section 10), the `blasTable` address table, the `rt::instances` pass writing the frame-transient TLAS instance buffer (OC9 = A), graph-owned acceleration-structure allocation (pipeline kinds ruling 14), and the build-input, scratch and device-address buffer usages. The TLAS is the first B8 consumer in S15.
- **Output**: code on its own branch; section in the render graph system page.
- **Done when**: a TLAS built from the instance table of a test scene is traced by the ray-query test of W12.3 and matches a CPU-built reference; skipped with a recorded reason on lavapipe. Runs before W19.4.

## Decisions (2026-11-09)

| ID | Decision |
|---|---|
| Q15.1 | Baseline GPU is the RTX 4070. Frame budget stays the proposed 16.6 ms at 1440p until the owner states otherwise. |
| Q12.2 | Shared with S12: RDNA3 and Ada Lovelace class, mesh shaders and ray query required. W15.0 records the feature matrix against that class only. |
| Q12.2a | Owner, 2026-12-15: the engine never uses driver-ID, vendor or architecture allowlists or blocklists for device admission; admission is by feature check only. lavapipe passes or fails the same check. Parts outside the RDNA3 and Ada class that pass the check run with no guarantee (not tested, not supported); this is not a tier. Details: [GPU minimum spec](gpu-minimum-spec.md#5-owner-calls), [ADR-0015](../../decisions/adr/0015-gpu-minimum-spec.md). |
| Q07.1 | Per-cell origin once S40 exists, fixed 1 km threshold until then. Large-world adoption is the primary focus, but small-scale games must run without the overhead: the design includes a fixed-origin project mode in which rebasing never triggers and the camera-relative path costs nothing beyond the double-precision storage. |
| Q07.2 | Per-region offset first; the Jolt double-precision build is evaluated in W34.0. |
| Q14.1 | Hint-only in the render graph v2 that W14.2 implements: passes declare queue affinity and the graph derives the barriers, but everything submits on the graphics queue. Async compute is enabled after a measurement, with no API change. Intended async-compute work once enabled: GI probe updates, SSAO and SSR denoise, particle simulation, next-frame cluster culling, VSM page allocation, froxel integration, light culling and atmosphere LUTs, overlapped with the shadow and depth passes that leave ALUs idle. |
| Q14.2 | One primary command buffer per pass, recorded in parallel on fibers and submitted in graph order. Secondaries only if a single pass needs parallel recording inside one render pass instance, which dynamic rendering makes rare. |
| Q15.3 | Visibility buffer as 2x32 for the hardware raster path; the 64-bit atomic path arrives with the software rasteriser in S18. Conflict: Nanite writes 64-bit atomics from both raster paths; how the S18 hardware path writes the 64-bit target is open (QSG.16), the [thesis](../../sources/research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan) used fragment-shader atomics into the same storage buffer; see [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan). |

| Q15.2 | Resolve the visibility buffer into a thin G-buffer through material-classified resolve passes; transparency and exotic BRDFs forward. Two additions from the owner: materials with tessellation, displacement or other geometry effects need a separate geometry variant that runs before the visibility buffer is written; and W16.1 analyses whether materials can be merged, up to uber-shaders per material class, to cut control and dispatch overhead in the resolve. Counter-evidence for the merge analysis: [TLOU2](../../sources/research-siggraph-2019-2023.md#tlou2-tech-art) kept one G-buffer shader per material and de-duplicated only depth and shadow. |

## Questions for the owner

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q07.1 | Rebasing threshold: fixed distance (e.g. 1 km) or per-cell origin aligned with S40's cell grid? | W07.1 | Per-cell origin once S40 exists; fixed 1 km until then |
| Q07.2 | Jolt: double-precision build or per-region base offset? (shared with S34) | W07.1, W34.1 | Per-region offset first; Jolt double build evaluated in W34.0 |
| Q14.1 | Async compute from the first version or hint-only later? | W14.1 | Hint-only; queue assignment designed in, enabled after measurement |
| Q14.2 | Recording granularity: one primary command buffer per pass, or secondaries merged per queue? | W14.1 | Primary per pass; measure |
| Q15.1 | Baseline GPU for budgets: name a concrete card and a frame budget. | W15.0 | RTX 2070 or RX 6600 class, 16.6 ms at 1440p |
| Q15.2 | Visibility buffer resolve into a G-buffer (deferred) or shade directly (forward from VB)? Decides S16, S20, S22 shapes. | W15.5 | **Decided 2026-11-09 (owner)**: resolve into a thin G-buffer; transparency stays forward |
| Q15.3 | Visibility buffer format: 64-bit atomics required (software raster later) or 2x32 now and 64-bit only for S18? | W15.5 | **Decided 2026-11-09 (owner)**: 2x32 for hardware raster; 64-bit path added in S18 |
