# GPU-Driven Renderer (Design)

**Status**: design. Part 4 (W15.7, dynamic-instance culling hierarchy, section 20) drafted, reviewed and ruled 2026-12-20 (OC22 to OC27, all "for now", see 20.13.0); run (a3) measured and ruled 2026-12-20 (flat stays default, W15.9 deferred, see 20.10 and 20.13.0). Part 2 (W15.4, culling and draw generation, section 18) drafted 2026-12-19 and revised the same day after an adversarial review (B1 to B3, S1 to S19, N1 to N16 applied), owner calls OC11 to OC21 ruled 2026-12-19 (see 18.15.0; 18.15 lists which are decidable now and which wait for W15.8); the owner round runs after the W15.8 spike reports (*text fix 2026-12-20, verification: the owner rounds ran on 2026-12-20, see 18.15.0; Part 2 was accepted on 2026-12-20 with the text fixes of an independent review, W15.4 done*) (W15.4 split 2026-12-19 into W15.4, W15.7 hierarchy design, W15.8 spike, W15.9 hierarchy execute). Part 1 of 3 (W15.1, data contracts and binding) drafted 2026-12-18, revised the same day after an adversarial review (17 findings applied); all owner calls (section 14, OC1 to OC10) ruled 2026-12-18, several "for now" (section 14.0); the new work ids of section 17 (W11.8, W12.5, W02.21, W14.3, W18.9 to W18.11, W15.6) accepted 2026-12-18 and created as rows. Part 3 (W15.5, classification, resolve and light culling, section 19) drafted and reviewed 2026-12-25, owner calls OC28 to OC35 ruled 2026-12-25 (OC28 for now, after spike run (k)). Work chunk [W15.1](work.md) (system S15). Split ruled by the owner on 2026-12-18. Code read on `master` (`5bb414f18`, 2026-12-18) through a survey; paths are relative to `src/` of the engine repository.

Markers: **Decided** = owner ruling, quoted with its source. **(Proposal)** = this page's call, open until the owner accepts the page. **Owner call** = section 14, with a recommendation. **Builder's call** = left to the implementer (section 15). **(verified)** = read in the engine code or an accepted page. **(spec)** = checked on docs.vulkan.org on 2026-12-18 (by the review of this page or by this revision), with the section or VUID. **(inference)** = follows from verified facts, not checked on its own. **(from knowledge, not verified)** = a hardware or specification claim not checked against a source. **(calc)** = arithmetic from the numbers on this page. Numbers that are guesses are marked "(estimate, measured in Wxx.y)".

Related: [large-world design](large-world-design.md) (sections 7, 9.2, 10, 17), [geometry pool addressing](geometry-pool-addressing-design.md) (6, 7, 10), [render graph v2](render-graph-v2-design.md) (4a, 9, 13a), [Accel language design](../accel-lang/accel-lang-design.md) (8.8 B5 seam, 12 B8), [pipeline kinds](../accel-lang/pipeline-kinds-design.md) (rulings 6, 12, 14, 18, 24; 8.1; 9), [GPU minimum spec](gpu-minimum-spec.md) and [ADR-0015](../../decisions/adr/0015-gpu-minimum-spec.md), [queue lanes and host access](queue-lanes-host-access-design.md), [frame safety](../engine-loop/frame-safety-design.md), [scene layer exploration](../actors-and-scene/scene-layer-exploration.md).

## 1. Intent

Part 1 fixes what every later GPU-driven pass reads and how it is bound: the GPU scene tables, their IDs and lifetimes, the per-instance flags and masks game developers control, the visibility-buffer payload, the previous-frame record, light data under large-world ruling 22, the geometry source of W15.2, the ray-tracing TLAS built from the instance table, the bindless set and push-constant block, the recorded commands, the CPU to GPU update path and readbacks, the render graph vocabulary W15 needs, and the device features whose first user is W15.2.

It does not design culling, draw generation, raster bins, the vertex fetch mode (part 2, W15.4), classification, resolve or light culling (part 3, W15.5); the dynamic-instance culling hierarchy is W15.7, a later subsection of part 2 or its own part (sections 18 and 19 are not renumbered). It writes no plan; the W15.2 plan follows W15.4.

Three properties drive every choice below, in this order: frame time and stability at MMO scale (1M instances, the W15.2 target), zero cost for small games (fixed mode of large-world section 10, no cells, few instances), and one render path (Q15.4). Where a value is game-specific, the engine exposes a setting and a policy, not one fixed number.

## 2. What exists (survey of `master` `5bb414f18`, 2026-12-18)

| Area | Today | Cite |
|---|---|---|
| Change detection | None. `RenderSceneSystem::update` polls every live model each scene update; `StaticGeometryModel::update` rewrites the full `mat4` every update unconditionally | `Engine.Render.Scene/RenderSceneSystem.cpp:42-55`; `Engine.Graphics.Scene.Model/StaticGeometryModel.cpp:71-124`, write at `:123` |
| Instance storage | `SparseInstancePooled<math::mat4> staticInstancePool` (128 slots reserved), sparse-bound storage buffer, CPU mirror plus one dirty bit per slot, grow-only live count, `takeUploads()` coalesces dirty runs into regions, `requeue()` on a failed frame, `grow()` re-uploads everything and retires the old buffer, panics above `maxBufferSize` | `Engine.Graphics/Pool/SceneResourcePool.hpp`; `Engine.Graphics/Pool/SparseInstancePooled.hpp:61-62` (usage), `:141-158` (mirror, dirty bits), `:185-268` (grow, panic `:202`), `:373` (write), `:403` (takeUploads), `:464` (requeue) |
| Bounds | `staticAabbPool` acquired per model, written nowhere found, read by no pass | survey section 1 |
| Reaching the GPU | `SceneViewSource::fill` takes the uploads and imports `sceneInstances` and `sceneLights` keyed by pool generation; a transfer pass records `UploadBufferRCmd` regions from the slot's upload arena | `Engine.Graphics.Render.Passes/Shape/SceneView.cpp:224-247`; `Engine.Graphics.Render.Passes/Shape/SceneInputs.cpp:49-72` |
| Draws | CPU loop, one draw per model, `instance_index` is the instance id, only `material(0)`'s first effect, no indirect draws in scene passes | `Engine.Graphics.Render.Passes/Shape/SceneView.cpp:110-160`; `Engine.Graphics.Render.Passes/Shape/SceneInputs.hpp:13-20` |
| Materials | fixed `MaterialTextures { std::array<u64, 3> views }` from the first draw's material | `Engine.Graphics.Render.Passes/Material/ForwardMaterialPass.hpp:18-21` |
| Lights | `GlslLight` 64 B (luminance, position, direction, limit) in `lightSourcePool` (32 slots), `lightCount = min(liveCount, capacity)` per frame; sun cascades on the CPU | `Engine.Graphics/Light/Light.hpp`; `Engine.Graphics/Light/ShadowCascades.cpp` |
| Geometry | one global sparse vertex buffer and one index buffer, usage vertex or index plus transfer, no storage and no device-address usage; clamped to `maxBufferSize` (G0 clamp present); per-draw bind of buffer views by offset | `Engine.Graphics/Pool/GlobalResourcePool.cpp:35-52`; `Engine.Graphics/Pool/SparseRangePooled.hpp:47`; `Engine.Graphics.Render.Passes/Shape/SceneView.cpp:140-160` |
| Meshlets, page pool G3 to G6 | not in code | survey section 5 |
| Render graph 4a | views, write versions, `previous()` (history only), resting state and size rules (`eSceneCount` with growth re-plan) are built; resource sets are vocabulary only (`SetDesc`), tracked as `None` in barriers, not bound by the executor | `Engine.Graphics.RenderGraph/Vocabulary/ResourceDesc.hpp:11-16`, `:41-46`, `:85-100`, `:127-132`; `Engine.Graphics.RenderGraph/Declare/BlockBuilder.hpp:68`; `Engine.Graphics.RenderGraph/Compile/Barriers.cpp:217`, `:336` |
| Acceleration structures | vocabulary only (`eAccelerationStructure`, `AccelDesc`, `eAccelRead` mapped in barriers); no import path, no build command, no BLAS or TLAS code | `Engine.Graphics.RenderGraph/Vocabulary/ResourceDesc.hpp:120-125`; `Engine.Graphics.RenderGraph/Compile/Barriers.cpp:205-206` |
| Descriptors | per (slot, worker) `VkDescriptorArena`, frame-scoped, "pools carry no flags (no free, no update-after-bind)"; update-after-bind only in the legacy resource table; no `DescriptorBindingFlags` anywhere | `Engine.Graphics.RenderGraph.Device/Executor.hpp:52-61`; `Engine.Driver.Vulkan/VkDescriptorArena.hpp`; `Engine.Driver.Vulkan/VkScopedResourceTable.cpp:250`; `Engine.Accel.Compile/Pass/VkPipelineCompiler.cpp:753` |
| Commands | 39 kinds, closed set; `drawIndirect` and `dispatchIndirect`; indexed indirect has a hard-coded stride and no range check (`#95` note); no indirect count, no mesh-task indirect, no generated commands, no buffer fill | `Engine.Graphics.Render.Command/RenderCommand.hpp:22-62`; `Engine.Driver.Vulkan/VkRCmdTranslator.cpp:419-468`, note at `:436`; `Engine.Graphics/Buffer/IndirectBufferView.hpp` |
| Indirect-bindable layout (W12.2) | not in code; DGC was deferred by pipeline kinds ruling 18 | survey section 7 |
| Device features | extensions: swapchain, multiview, separate depth stencil layouts; all supported core 1.0 features on (so `multiDrawIndirect`, `drawIndirectFirstInstance`, `shaderInt64`, `geometryShader` on where present, unchecked); 1.2: `shaderInt8`, `separateDepthStencilLayouts`, `timelineSemaphore`; 1.3: `synchronization2`, `dynamicRendering`. No descriptor indexing, `drawIndirectCount`, `bufferDeviceAddress`, mesh, ray query, DGC. The ADR-0015 startup check is not in code | `Engine.Graphics/Device/Device.cpp:21-30`, `:84-95`, `:253-285` |
| Upload and readback | `VkUploadArena` per (slot, worker): persistently mapped host-coherent 64 KiB chunks; no graph readback API (queue lanes C3 not built) | `Engine.Driver.Vulkan/VkUploadArena.hpp` |

**Consequence (inference).** Everything W15.1 specifies is new code except the upload arena, the `UploadBufferRCmd` path, the 4a vocabulary listed as built, and the import-by-generation pattern. The O(objects) poll and the per-update `mat4` rewrite are the first scale blockers, before any GPU work.

## 3. Inputs (Decided, recorded, not reopened)

- **Q15.2** (2026-11-09): resolve into a thin G-buffer; transparency stays forward. **Q15.3** (2026-11-09): 2x32 visibility buffer for hardware raster; 64-bit path added in S18. **Q15.4** (2026-11-24): one render path.
- **Large world, section 17**: ruling 1 (GPU stores `int3` cell plus `float3` offset; camera-relative position computed on the GPU by the built-in; cell part compiled out for small games), 8 (fused multiply-add allowed; the CPU fold is not bit-identical across compilers), 13 (bounds `{ int3 cell, float3 min/max }`), 17 and 20 (sticky view reference cells; views within about 1 km share one conversion, leave above 1.5 km; ruling 17 also says "Ray-tracing TLAS instances update only for moved instances or on a reference-cell change"), 21 (per-vertex conversion by default; a per-instance camera-relative buffer only if W15.2 measures it faster; "the TLAS is rebuilt or refitted every frame in dynamic scenes anyway"), 22 (lights stored relative to the view's reference cell, rewritten only when the light or the reference cell changes), 24 (world-anchored caches keyed in integer cell space). The fold produces a float `Matrix3` basis (rotation times scale, may carry shear) and a `WorldPosition` (large world 6.1, Proposal there, input here).
- **Geometry pool 10.1 to 10.5** (2026-12-09): 256 MiB slabs, buffer device addresses for the slab table, groups split across pages with a page id per cluster, legacy pool clamped not bridged, no persistent dice cache.
- **B5** (accepted 2026-12-15): `nonuniform(expr)` on descriptor array indices; no buffer descriptor arrays; the runtime-array-last constraint applies only if W15.1 picks a variable descriptor count (8.10 #5).
- **B8** (ruled "for now" 2026-12-17): address tables `addr_table<T, N>`, `u32` indices or `handle<tbl>`, no author pointers; call 2: "no integer to address, ever", `address_of(place)` gives `as_address` only for TLAS `accelerationStructureReference` and DGC; B8-4: writer tables are frame-transient, "rebuilt in full each run", and `address_of` sources are persistent imports only (accel-lang-design 12.10 items 5 and 9); 12.11 item 3 replaced the typed field `as_address` of the earlier draft.
- **Pipeline kinds**: ruling 6 (W15.1 owns the real TLAS from the instance table and the BLAS policy for meshes), 12 (W15.1 fills the indirect-bindable layout with `BindlessSet` plus the push-constant block), 14 (W15.1 adds graph-owned acceleration-structure allocation), 18 (DGC deferred), 24 (feature gates narrow).
- **Render graph v2 N1** (2026-11-27): bodies record only through `RenderCommandBuffer`; closed command set; "Descriptors come from a per-slot, per-worker arena without the update-after-bind flag" (render graph v2, N1).
- **ADR-0015**: Vulkan 1.3 plus the section 3.2 feature set, admission by feature check only.

## 4. GPU scene tables (Proposal)

### 4.1 Overview and ownership

`GpuSceneTables` (placement `Engine.Graphics.Scene.Gpu`, per the work page) owns one set of tables per render scene. The tables outlive graphs and are shared by every target and renderer that draws the scene (the editor draws one scene in several viewports), so they are **engine-owned and imported** into each graph, keyed by a generation that changes only on growth, as `sceneInstances` is today (`Engine.Graphics.Render.Passes/Shape/SceneView.cpp:233-241`). They are not graph persistents: the graph's persistent store is keyed per target or content serial (`Engine.Graphics.RenderGraph.Device/PersistentStore.hpp`), and a size-rule growth of a persistent buffer does not carry content (not built; inference from the survey).

| Table | Record | Bytes (large world / fixed mode) | Count drives | Written by |
|---|---|---|---|---|
| `InstanceTransform` | 3 rows `{ basis row, offset component }` plus `int3 cell` and a reserved word (large world only) | 64 / 48 | instances | `scene::scatter` from host deltas (12.2) |
| `InstancePrevious` | same layout as `InstanceTransform` | 64 / 48 | instances | GPU copy in `scene::scatter` on the first move since the last draw (6) |
| `InstanceStamps` | `u32` scene update serial of the last transform write | 4 | instances | `scene::scatter` (6) |
| `InstanceRefs` | `geometry`, `materialBase`, `flags`, `deform` (16 B); plus `layerMask`, `customData[2]`, reserved under OC10 = B (32 B) | 16 or 32 (OC10) | instances | host delta, rarely |
| `InstanceBlocks` | `int3 cell`, `first u32`, `float3 min`, `count u32`, `float3 max`, `flags u32` (order corrected 2026-12-19 so std430 needs no padding, 18.4) | 48 | blocks (4.4) | host on allocation; bounds of static blocks by `scene::blockBounds` (4.4) |
| `EscapedInstances` | `u32` instance id | 4 per entry | escaped static instances (4.4) | host |
| `Geometry` | header plus legacy or cluster payload (4.5) | 64 | meshes (device-wide) | host at load |
| `MaterialSlots` | boundary only: `u32` index in, W16.1 content out (4.5) | W16.1 | material instances | host |
| `WorldLights` | `int3 cell`, `float3 offset`, shape and radiometry (7) | 64 | lights | host delta |
| `ViewLights` | per view group, positions relative to the group's reference cell (7) | 64 | lights per group | GPU pass on change |
| `DeformRefs` | tier, current and previous data index, bound growth (4.7) | 16 | deformed instances | host and W36 passes |
| `Views` | per view, current and previous view data, layer masks, `lastDrawnSerial` (6, OC10) | 256 (estimate, measured in W15.2; Part 2 fields raise it to about 512, 18.3) | views | host per frame (upload arena) |
| `SceneCounts` | high-water marks and live counts of each table | 64 | 1 | host per frame |

The split is by access group (AoSoA by use, 4.3). Each table is one ordinary storage-buffer binding indexed by `u32`; there are fewer than 16 tables, so no buffer descriptor array and no B8 is needed for them (section 9).

*Text fix 2026-12-20, verification:* Part 2 adds tables the list above does not show: `CullClasses` and `GeometryCullClass` (18.6, OC17), `SlotIndex` (18.8), `SlotBins` (18.9) and `NodeInstanceIds` (18.4, written by W15.7's leaves). Each pass binds only the tables it reads, as ordinary storage-buffer bindings; the per-pass count is the limit check of section 13.

### 4.2 Instance record and basis encoding (Proposal; owner call OC1)

```cpp
struct InstanceTransform {            // 64 B large world, 48 B fixed mode; 16 B aligned; std430 mirror checked by the layout pass
    math::fvec4 row0;                 // basis row 0 (m00 m01 m02), offset.x
    math::fvec4 row1;                 // basis row 1, offset.y
    math::fvec4 row2;                 // basis row 2, offset.z
    math::ivec3 cell;                 // large-world mode only; compiled out in fixed mode
    u32 reserved;                     // large-world mode only; zero
};
```

- The basis is the fold's `Matrix3` (large world 6.1): rotation times scale, including the shear a non-uniform parent scale produces under a rotated child. The record stores exactly what the fold computed, rounded to `float`. GPU and CPU evaluate the vertex transform with different contraction (ruling 8 allows fused multiply-add), so results agree to rounding, not bit for bit. A quaternion plus scale cannot represent the shear (inference from 6.1's matrix product).
- `cameraRelative(cell, offset, camCell, camOffset)` (large world 7.1; as built with the cell size as fifth argument) gives the instance origin; the vertex is `origin + basis * p`. The 3x4 row form is one `float4` dot per output component (9 FMA). At 64 B and a 64 B-aligned table the record is one 64 B line (line sizes from knowledge, not verified: 64 B on AMD, 128 B lines with 32 B sectors on NVIDIA).
- The rows are the layout of `VkTransformMatrixKHR` ("a 3x4 row-major affine transformation matrix", `float matrix[3][4]`; spec, `VkTransformMatrixKHR` reference page), so the TLAS instance pass (section 10) copies them after the reference-cell shift.
- Normals: `inverse-transpose(basis)` is computed in the shader as the adjugate (about 15 FMA, estimate, measured in W15.2) and normalised; no stored normal matrix. Uniform-scale instances (flag bit, OC10) skip it. A basis with negative determinant sets the `mirrored` flag so the raster bin flips the front face (part 2).
- **Stamp in its own table.** The scene update serial of the last write is `InstanceStamps[i]`, not a record member: with the stamp inside, the fixed-mode record would be 52 B and pad to a 64 B stride under 16 B alignment (calc). The vertex shader reads the stamp only in passes that write motion vectors.
- Fixed mode (large world 10.2): `cell` and `reserved` are compiled out and the record is 48 B, so no cell bytes are stored or uploaded (10.3 point 2 holds). At a 48 B stride half of the records straddle a 64 B line (calc); fixed-mode instance counts make this irrelevant (inference).
- Budget at 1M instances, large world (calc): transform 64 MB, previous 64 MB, stamps 4 MB, refs 16 or 32 MB (OC10): 148 to 164 MB device memory. Upload per moved instance: one 64 B record plus an 8 B scatter header (72 B); the previous record is a GPU copy (section 6).

### 4.3 SoA or AoS (Proposal)

Pure SoA (one buffer per field) costs the vertex shader several scattered loads per instance and the CPU several writes per change. Pure AoS makes culling read the whole instance (80 to 96 B with refs, OC10) when it needs only the transform and the flags, and makes every move dirty cold fields. The access groups are stable: culling reads transform plus refs; the vertex shader reads transform (and previous plus stamp for motion vectors); resolve reads refs and transform; block culling reads blocks only. One table per group (4.1) gives each pass whole cache lines it uses. Measured in W15.2: culling throughput at 1M instances against an AoS record (estimate: within 10 %, measured in W15.2).

### 4.4 Stable IDs, allocation, live counts, compaction (Proposal; owner call OC3)

*As built 2026-12-26 (W15.12, PR [#583](https://github.com/Heliogrim/Heliogrim-Engine/pull/583), [GPU scene tables](../../systems/gpu-scene-tables/index.md)):* block classes are fixed, not a setting; there are no generation side buffer, block bounds, discontinuity flag, grid cell size or compaction threshold yet; a block's `count` is one past its highest live slot; a freed slot of a cell group stays unused until its block is freed; going over the maximum is a logged refusal, but running out of video memory while growing still panics (changes in W15.13).

- **Instance id** = slot index, `u32`, `0xFFFFFFFF` invalid. The CPU holds `{ index, generation }` in the render model; the GPU sees only the index. Generations are host-only; a Dev side buffer keyed by index mirrors them for checks, as B8 12.9 does for tables.
- **Blocks and size classes** (OC3 recommendation). Slots are allocated in blocks of a size class: 32, 64, 128 or 256 slots (per-world setting `instanceBlockClasses`; a world may set a single class; defaults estimate, measured in W15.2). A block belongs to one owner group: the static content of one W40 cell, or the dynamic pool. A hydrating cell takes the smallest class that holds its instances (several blocks above 256) and fills them in one bulk upload; unloading frees whole blocks. Dynamic-pool blocks use the largest class.
- **Block bounds.** Static blocks: the GPU pass `scene::blockBounds` computes the union of the derived instance bounds (4.6) for blocks marked dirty (hydrate, add, remove, a cold change), excluding escaped instances; one source of truth with OC2, no CPU bound upload. Dynamic blocks carry the flag `noBlockCull`: a union of scattered movers rejects nothing, so their instances go straight to per-instance culling.
- **Escaped static instances.** A static instance that starts moving (physics wake, scripted move) keeps its id and its slot: an id change would break previous-frame data and readbacks. The host sets the flag `escaped` (OC10), appends the id to `EscapedInstances`, and marks the block dirty, so its bound no longer covers the instance; culling tests the escaped list per instance. When the instance settles, the host may clear the flag and re-bound the block (Builder's call: settle rule). Block-level per-instance culling skips instances with the `escaped` flag; they are drawn only via the escaped list.
- **Games without cells.** All instances live in the dynamic pool, so culling is per instance over the high-water mark, which is what small counts need. A game with much static content and no cells can bucket it by a coarse grid (`staticGridCellSize`, a per-world tool, off by default), which makes the buckets owner groups with static blocks.
- **Free and reuse.** A freed slot (or block) is released through the `RetireQueue` and returns once the tag of the frame that freed it completes. Owner, 2026-12-25: no extra quarantine frames (the earlier `idQuarantineFrames`). A readback that returns an instance id (picking, feedback) can therefore name a slot that was reused since; W14.3 ignores results from frames before the slot was handed out. Reuse is lowest-block-first and lowest-slot-first inside the dynamic pool, so holes fill and the high-water mark stays low. A reused slot gets the discontinuity flag on its first write (section 6).
- **Live counts.** Per block `count`; per table a high-water mark in `SceneCounts`. Culling dispatches over blocks, so holes inside a live block cost one rejected thread each, and empty blocks cost nothing.
- **Compaction.** None by moving instances: a move changes an id that previous-frame data and readbacks still name. Fragmentation is bounded by size classes and block reuse. A dynamic pool fragmented above `compactThreshold` is compacted only by a bulk respawn the game asks for (a tool, not a policy; Builder's call on the API).
- **Growth.** A table grows by allocating a larger buffer, one GPU `copy` of the old content in the frame of the growth, and retiring the old buffer through the retire queue; the import generation changes, the description does not, so nothing recompiles (render graph 5.3). Capacity and maximum are per-world settings (`GpuSceneBudget`: initial instances, maximum instances, growth factor 1.5, estimate, measured in W15.2). Reaching the maximum is a logged allocation failure for the spawn, not a panic (today `SparseInstancePooled` panics, `Engine.Graphics/Pool/SparseInstancePooled.hpp:202`).
- **Sparse binding.** The tables use plain buffers, not sparse ones (geometry pool section 3 measured the bind cost; G2 clamps the existing sparse pools). 1M instances is 148 to 164 MB (4.2), far below `maxBufferSize` (2 GiB on the RX 9070 XT, geometry pool section 2).

### 4.5 Geometry table and the material slot boundary (Proposal)

```cpp
struct GeometryHeader {               // 16 B, common to all sources
    math::fvec4 localSphere;          // centre, radius, mesh-local space
};
struct GeometryEntry {                // 64 B
    GeometryHeader header;
    math::fvec3 localMin; u32 kind;   // eLegacy, eCluster (W18.1), eProcedural
    math::fvec3 localMax; u32 sectionCount;
    std::array<u32, 4> payload;       // legacy: firstSection, vertexOffset, lodFirst, lodCount; cluster: W18.1
};
struct GeometrySection {              // 16 B, legacy: one indexed range per material section
    u32 firstIndex; u32 indexCount; s32 vertexOffset; u32 flags;
};
```

- Geometry ids are device-wide (meshes are shared across scenes), allocated at load, freed through the retire queue like instance ids.
- The legacy payload addresses the one global vertex and index buffer by element offsets (`firstIndex`, `vertexOffset`), which is what an indexed indirect draw and a pulling shader both need (section 8). The cluster payload is W18.1's (page format, cluster ranges, LOD DAG root); W15.1 fixes only the header and the `kind` tag.
- **Material slot boundary.** An instance's section `k` uses material slot `materialBase + k`; slots of one instance are contiguous. `MaterialSlots` is indexed by `u32`; its record is W16.1's (work page sketch `{ paramOffset, featureBits }`). Until W16.1, W15.2 uses an interim record `{ u32 classId; std::array<u32, 3> texture; }` (bindless indices for the three textures of today's `MaterialTextures`). W16.1 replaces the record and keeps the index space and the table identity.

### 4.6 Bounds (Proposal; owner call OC2)

Instance bounds are derived on the GPU: culling transforms the geometry's local box by the instance basis (Arvo's absolute-matrix method, 9 multiply-adds, from knowledge) into `{ cell, min, max }` relative to the instance cell, which is the ruled representation (ruling 13). The CPU bounds of large world 7.3 are maintained on the CPU either way (interest, picking) and are not uploaded. Instances whose geometry moves outside the local box (deformation tiers, 4.7) widen it by `boundGrow` from `DeformRefs`, or name an explicit bound override slot. Static block bounds (4.4) are the GPU union of these derived boxes.

This changes the wording "W15.1 uploads it unchanged" in large world 7.3 (a seam sentence, not a ruling item). Ruling 13 (the representation) is unchanged.

### 4.7 Skinned and deformed instances (Proposal; boundary to W36.1 and Q16.10)

W36.1 owns the skinning pass and the pose buffers (animation work page). W15.1 gives only the slot:

```cpp
struct DeformRef {                    // 16 B, index in InstanceRefs::deform
    u32 tierAndFlags;                 // Q16.10 tier: static, bounded dynamic, detail-adding, large
    u32 current;                      // index into the tier owner's data (pose range, deformed-position range)
    u32 previous;                     // same for the previous frame (motion vectors, Q16.10 "evaluable for the previous frame")
    f32 boundGrow;                    // widening of the local box, metres
};
```

The data behind `current` and `previous` lives in buffers the tier owner declares as graph resources (a pose ring, a deformed-position history buffer), bound as ordinary storage buffers in the passes that read them. No address is stored, so no B8. A "large" tier instance's BLAS refit is the tier owner's pass; the TLAS (section 10) only reads its BLAS table entry.

## 5. ID contract and visibility-buffer payload (Proposal; owner call OC4)

| ID | Width in tables | Space and lifetime |
|---|---|---|
| Instance id | `u32` | per render scene; stable while the instance lives; reused after the freeing frame retires (4.4) |
| Geometry id, material slot, light id | `u32` | geometry and slots device-wide, lights per scene; retire-deferred free |
| Visible item id | `u32` (2x32), 25 bits (R64) | per frame, per view; index into the frame's visible-item list (below) |
| Triangle in item | 7 bits | 0 to 127 |
| Draw record id | `u32` | per frame; one record per drawn instance, passed through `firstInstance`, read as `InstanceIndex` (below) |
| Bindless index | `u32` | per device (section 11) |

**One id scheme from W15.2 on (Proposal).** The visibility payload is `{ visible item id, triangle in item }`.

- **Item list entry.** One 8 B entry per item: `{ u32 instance; u32 ref; }`. For a cluster item `ref` is the cluster id; for a legacy item `ref = section (12 bits) | chunk (20 bits)` (bit split Builder's call). Resolve reads one entry and has instance, section and chunk.
- A cluster draw (S18 stage 1 onward) is one item per visible cluster: `triangle = local triangle (< 128)`, which fits 124- and 128-triangle meshlets (geometry pool 6).
- A legacy section draw reserves `ceil(indexCount / 3 / 128)` consecutive items (no chunk culling, only the reservation); the draw record holds `itemBase`. The fragment shader writes `item = itemBase + (PrimitiveId >> 7)`, `triangle = PrimitiveId & 127`. Resolve fetches the triangle as `firstIndex + 3 * (128 * chunk + triangle)`.
- **Who writes the entries.** Culling reserves item ranges with one atomic add per drawn section; an expansion pass (part 2 names it) writes one entry per reserved item, so a 1M-triangle section (7813 items, calc) is spread over threads instead of one culling thread. Cost: one 8 B write per 128 drawn triangles (calc), small against drawing them. One entry per section plus a lookup was rejected: resolve would need a search from item to draw record per pixel.
- **Overflow.** The list is a size rule (`eSceneCount`, growth re-plan, render graph 5.3). A draw whose range ends past the list capacity is not drawn in that frame and is counted (Dev overflow counter, 12.3). The visible-item list's `eSceneCount` size rule takes its capacity from a host upper bound: the sum of the reserved items of all live sections (exact upper bound, no readback), so overflow cannot occur; the Dev counter stays as a check. *Superseded by OC19 = D (18.15.0): the size is the per-view coarse bound; overflow is possible under a cap or a failed bound (text fix 2026-12-20, verification).* The 2^25 cap applies only to the R64 packing (S18 stage 3); there the dropped draw plus the counter and a log line is the policy, and the game's budget settings (LOD bias, distance cut) are the tool. Alternative recorded for part 2: draw over-budget draws with a sentinel item shaded in a debug colour.
- **PrimitiveId and instancing.** Without geometry or mesh shaders, `PrimitiveId` counts from zero per instance drawn (from knowledge, not verified). So every drawn instance has its own draw record: a plain draw has `instanceCount = 1` and `firstInstance = record`; instanced foliage (W25.1) draws `n` instances with `firstInstance` = the first of `n` consecutive records, and `InstanceIndex` (which includes `firstInstance` in Vulkan, from knowledge, not verified) names each record. The item mapping holds per instance.
- **2x32 now** (Q15.3): `R32G32_UINT`, word 0 the item id, word 1 the triangle in its low 7 bits and the remaining 25 bits zero (reserved). Depth is the hardware depth attachment.
- **S18 stage 3** (QSG.16): one `R64_UINT`, `depth (32) | item (25) | triangle (7)` by 64-bit atomic max, the Nanite packing (from knowledge, not verified against the Nanite talk). Only the packing changes; resolve code reads the same two fields. 2^25 = 33.5 M items per view; a 1440p frame at one triangle per pixel needs about 29 K full 128-triangle items (calc), so the budget holds with headroom for partial items (estimate, measured in W15.2 by the item overflow counter).
- So legacy (non-cluster) meshes reach the R64 target without G6 and without a merge pass. G6 stays the geometry pool's retirement step, not a QSG.16 precondition.
- **`PrimitiveId` gate.** A fragment shader that reads `PrimitiveId` must declare one of the `MeshShadingEXT`, `MeshShadingNV`, `Geometry` or `Tessellation` capabilities (spec, VUID-PrimitiveId-Fragment-04333). `Geometry` needs the `geometryShader` feature (spec, SPIR-V environment appendix), enabled today only through the all-core-1.0 struct (`Engine.Graphics/Device/Device.cpp:253`) and not in the ADR-0015 set. `MeshShadingEXT` needs `VK_EXT_mesh_shader`, which ADR-0015 already requires. Which one W15.3 declares is part of OC8.

**QSG.16 (co-owned with W18.5).** Recommendation recorded for the owner (OC4): yes, one 64-bit buffer at S18 stage 3 for hardware and software raster, no merge pass. Whether the 64-bit target is a storage image (`shaderImageInt64Atomics`, ADR-0015 leaves it to QSG.16) or a linear storage buffer with `shaderBufferInt64Atomics` (already required) is W18.5's measurement; the id scheme above does not depend on it.

## 6. Previous-frame record (Proposal; owner call OC5; large world 7.4 "W15.1 picks one")

**Pick (OC5 recommendation): `InstancePrevious` holds the transform at the last draw; it is selected by `stamp > view.lastDrawnSerial`; the copy from current to previous runs on the GPU; teleports, spawns and slot reuse are discontinuities.**

Scene updates and frames are not 1:1: a frame can redraw an update it already drew, and two updates can land between two draws. The rule below is exact in both cases.

- **Serials.** The scene counts updates (`n`). The host keeps `scene.lastDrawnSerial`, the update the last drawn frame showed, and per slot the stamp of the last transform write (4 MB at 1M, host only). Each view's record in `Views` holds the view's own `lastDrawnSerial`.
- **First move since the last draw.** `savePrevious` is decided in `takeUploads`, not at move time: every coalesced slot that was not uploaded since the last draw gets `savePrevious`; flags combine by OR, and `discontinuity` wins. So when instance `i` moves in update `n` and its stamp is `<= scene.lastDrawnSerial`, the scatter entry carries `savePrevious`: `scene::scatter` copies `InstanceTransform[i]` to `InstancePrevious[i]` on the GPU, then writes the new current and `InstanceStamps[i] = n`. A later move before the next draw overwrites only the current and the stamp, so `InstancePrevious` keeps the transform at the last draw.
- **Discontinuity.** A teleport (game call), a spawn and a slot reuse (4.4) carry `discontinuity`: the scatter writes the new transform to both tables, so the instance has no object motion in that frame.
- **Shader select.** `previous = (InstanceStamps[i] > view.lastDrawnSerial) ? InstancePrevious[i] : InstanceTransform[i]`. A frame that redraws update `n` has `view.lastDrawnSerial = n`, so nothing moved in it reads as moved. An instance that did not move reads its current transform: no write, no copy, no per-frame pass.
- **Cost.** Upload per move is 72 B (64 B record plus header, 4.2) instead of 128 B, and no CPU mirror of `InstancePrevious` exists.
- The motion vector runs the built-in twice, with the previous record and the view's previous reference cell and camera offset, as 7.4 requires; it is never a difference of two float positions.
- `Views` holds, per view, the current and previous `{ referenceCell, cameraOffset, rotation view, projection, jitter }` and `lastDrawnSerial`. The host keeps the previous values (CPU history), so a reference-cell change between frames is exact.
- Deformed geometry: `DeformRef::previous` (4.7), per the Q16.10 rule that every tier is evaluable for the previous frame.
- The previous HZB is a render graph history resource (`previous()`, built and tested in `Engine.Graphics.RenderGraph.Test/NextGenFixtureTest.cpp:99-136`); its use is part 2.

*As built 2026-12-26, PR [#612](https://github.com/Heliogrim/Heliogrim-Engine/pull/612), final with W02.21, accepted 2026-12-27 (call D2):* there is no host stamp array and no per-scene update count. Every upload that writes stamps takes the next value of one process-wide counter as its serial, and all its entries get it as their stamp. `savePrevious` is simply "not a discontinuity": every accepted upload is a drawn frame, so every slot in it is on its first upload since the last draw. The shader select (not built yet) still works because it only compares order: two uploads never share a serial, so a newer stamp is always larger than what a view has drawn, also after a target changes its scene. A target that has not drawn the scene yet starts at the serial of the open upload, so its first frame shows no motion instead of false motion. Scenes are told apart by a unique id, not by their address.

Why not the previous view-relative transform: it is per view group, so it must be rewritten for every visible instance every frame or kept per group, and it exists only with the per-instance camera-relative buffer that ruling 21 makes an option measured in W15.2. The pick works with per-vertex conversion (the default) and with that option.

**Open point (multi-cadence targets).** `InstancePrevious` is per scene, so it holds the transform at the scene's last draw. A view that draws less often (an editor viewport drawing every other frame) has an older `lastDrawnSerial`; for an instance that moved in both intervals it gets the motion of the last interval only, which under-estimates the motion. Its TAA history is not invalid for static content; only moved instances are affected. Options for part 3: the view's TAA rejects history for instances whose stamp is newer than the scene's previous drawn serial, or such views draw without TAA. Builder's call, part 3 names it.

*As built 2026-12-26, PR [#612](https://github.com/Heliogrim/Heliogrim-Engine/pull/612):* with several targets of one scene, `InstancePrevious` is the state before the last accepted upload, not that target's own last draw.

## 7. Lights under ruling 22 (Proposal)

Ruling 22 stores lights relative to the view's reference cell and rewrites a light only when it changes or the reference cell changes. Large world 7.4 says lights use "the same layout" as instances. Both hold with two tables:

- `WorldLights` (source of truth, per scene): `{ int3 cell, float3 offset }` plus direction, shape and radiometry, 64 B. Same cell and offset layout as instances (7.4). Host deltas only.
- `ViewLights` (per view group, ruling 20): position as a float offset to the group's reference cell, plus the unchanged fields, 64 B, the layout `GlslLight` has today. The shader subtracts the view's `cameraOffset` per light, as 7.2 states; the built-in is never called per fragment per light.
- A compute pass `lights::toView` writes `ViewLights` entries only for lights whose `WorldLights` entry changed this update (the scatter list of 12.2 names them), and all entries when the group's reference cell changed. So a light is rewritten only on its own change or a reference-cell change, as ruled. `ViewLights` is a per-group persistent buffer with a resting state; its validity resets when the group is created.
- Cost: a full rebuild of 64 K lights is one dispatch of 4 MB writes (calc; estimate below 0.05 ms on the baseline GPU, measured in W15.2). Groups exist only for views more than 1.5 km apart, so most games have one.
- Light culling (froxels or tiles, QSG.7) reads `ViewLights`; it is part 3.

## 8. Geometry source for W15.2 (Proposal; owner call OC6)

**Pick: the legacy clamped sparse pool as the geometry source.** The vertex fetch mode (fixed-function or vertex pulling) is W15.4's: its row says "vertex pulling first and mesh shaders measured" (work page, W15.4). This section hands W15.4 the seam only.

- Today's pool is one vertex buffer and one index buffer per device (`Engine.Graphics/Pool/GlobalResourcePool.cpp:35-52`), so one bind serves every draw. An indexed indirect draw names `firstIndex` and `vertexOffset` from `GeometrySection` and `firstInstance` = draw record id. A pulling vertex shader reads the same offsets from `GeometrySection` and the two buffers as storage buffers. No B8, no G3, no G4, no meshlet format.
- **Storage usage.** The two legacy buffers gain `eStorageBuffer` usage: in W15.2 if W15.4 picks pulling, else in W15.3 (resolve fetches indices and vertices by triangle id either way). Once the usage is there, pulling from the legacy buffers costs nothing extra in memory (inference).
- **Storage-range gate (W15.2).** A storage-buffer binding covers at most `maxStorageBufferRange` bytes, minimum 2^27 (128 MiB) (spec, Limits, required limits). Verified on the gpuinfo reports of 2026-12-18: `maxStorageBufferRange` is 2^32-1 on the RX 7600 (G24407) and the RTX 4070 Laptop (G33043). `maxBufferSize` is 1 TiB on NVIDIA, so today's 52 GiB vertex reservation is never clamped there and exceeds one storage descriptor (a 2 GiB clamp on the RX 9070 XT). The RTX 4070 desktop limits are not verified. **Ruled (OC6 = A, for now, 2026-12-18): fallback (c) is required, on all vendors.** W15.2 clamps both legacy pool buffers to `min(maxBufferSize, maxStorageBufferRange, 2 GiB)`. Capacity at 2 GiB: 41.3 M vertices of 52 B and 536 M indices (calc). Not chosen: (a) bind 128 MiB windows and bin draws by window (part 2 cost); (b) reach the buffers through an address table (`bufferDeviceAddress` is required in Vulkan 1.3, spec, Versions appendix); not a W15.2 fallback, because it would make W15.2 wait for W11.8, which runs after W15.2 (cycle); a later option once W11.8 lands; (d) require the value in the admission check (OC8 may still add the limit).
- **Vertex layout for pulling (seam to W15.4).** `vertex_t` (`Engine.Graphics/Geometry/Vertex.hpp:24`) is 52 B with `vec3` members at offsets 16, 28 and 40, which std430 cannot express (inference from the layout rules). Vertex pulling therefore needs `scalarBlockLayout` (true on both reports read; ADR-0015 status not checked) or a manual decode from `u32[]`. W15.4 decides (OC8 list note); fixed-function fetch needs neither.
- The page pool path (G3, G4) needs B8's execute chunk (W11.8, accepted), G3, G4 (W18.9, W18.10) and W18.1's page format, and W18.1 runs after W15.4 (micropolygon work page). Making W15.2 wait for it would serialise S15 behind S18 for no gain at the W15.2 done-when (1M instances, instance-level culling).
- Consequence for the W15.2 row: no B8 and no G3 or G4 dependency (fallback (b) is not a W15.2 fallback, see below). It gains W11.5 (B5) for the bindless set (section 11), the storage-range gate, and, if the owner accepts OC8, an ADR-0015 amendment. Proposed row text is in section 17.

## 9. Buffer device addresses: who needs B8 (answer to B8 12.11 item 2) (Proposal)

- **W15.1's tables and W15.2 need no B8.** Each table is one storage-buffer binding indexed by `u32` (4.1). The pointee types are fixed-size records; no `span<T>` is needed (B8-2 stays B). W15.2 writes no writer table and is not the first user of `bufferDeviceAddress`,.
- **The TLAS (W15.6) is a B8 consumer.** BLASes are published in a persistent, imported address table `blasTable` (one entry per geometry id and ray-tracing LOD), written only by the host's typed table wrapper from `vkGetAccelerationStructureDeviceAddressKHR`. The instance pass fills `accelerationStructureReference` with `address_of(blasTable[g])`, the `as_address` of B8 call 2 and 12.11 item 3. No integer becomes an address and no `u64` field is stored or copied by a shader. Whether the instance buffer is frame-transient (B8-4) or persistent is OC9. How a BLAS is spelled as the table's pointee type is B3's and B8's (open check, section 16).
- **Reached sets.** `rt::instances` reads `blasTable` only through `address_of` and never dereferences it; the BLAS set is read by the TLAS build (`eAccelBuildInput`), declared as one imported resource set (render graph 4a, B8 12.8). W15.2 builds the imported read-only set core; W11.8 adds reached sets and writer tables on it (section 13).
- **Feature.** `bufferDeviceAddress` is enabled by whichever of W11.8 (B8's execute chunk) and the acceleration-structure kind lands first (B8 12.9). W15.6 runs after both.
- **DGC** (deferred, ruling 18): the indirect-bindable content needs the scene tables reachable from the push-constant block, because the layout allows no other binding (pipeline kinds 8.1). That needs one B8 address table in the push block (section 11.3). So the DGC chunk (W12.5, accepted) depends on W11.8; W15.2 does not.
- **Geometry page pool G4** is B8's first consumer (B8 12.11 item 1), unchanged.

## 10. TLAS from the instance table and graph-owned acceleration structures (Proposal)

**BLAS policy (pipeline kinds ruling 6: meshes are W15.1's).**

| Geometry | BLAS | Build | Owner |
|---|---|---|---|
| Legacy static mesh | one per geometry id and ray-tracing LOD, mesh-local (large world 9.2 row 1) | at load, `PREFER_FAST_TRACE`, `ALLOW_COMPACTION`, compacted once (from knowledge) | W15.1 policy, built by W15.6 |
| Skinned or large-tier deformed | one per instance | refit per frame within a budget, rebuilt on topology change | Q16.10 tier owner (W36 for skinning) |
| Clusters (S18) | CLAS or per-page BLAS | W18's design | W18.7 |
| Foliage | instanced BLAS, non-opaque for alpha test | at load | W25.1 |

Game tools: per mesh `rayTracingProxy` (none, a chosen LOD, or a proxy mesh), per instance the `rtVisible` flag and the 8-bit `rtMask` (OC10), and a per-world `rtInstanceBudget` with a distance cut. The defaults are the engine's; the policy is the game's.

**TLAS.** One per view group (large world 9.2: per frame, per group, exempt from rules 1 and 2). A compute pass `rt::instances` reads `InstanceTransform`, `InstanceRefs`, the group's view data and `blasTable`, and writes one `VkAccelerationStructureInstanceKHR` per eligible instance: the 3x4 transform (the record's rows, 4.2) with the translation made relative to the group's reference cell by the built-in; `instanceCustomIndex` = instance id (24 bits, so more than 16 M ray-traced instances per TLAS need a remap list; estimate of need: none below MMO scale, measured in W19.4); `mask` = `rtMask`; SBT offset; flags; `accelerationStructureReference = address_of(blasTable[g])`. The record is 64 B, `transform` (48 B), then 24-bit custom index and 8-bit mask, 24-bit SBT offset and 8-bit flags, then the 64-bit reference, and the buffer is 16 B aligned (spec, VUID `…-pInfos-03715` of the build command). **Lifetime of the instance buffer: OC9.** Under OC9 = A (recommended) it is a frame-transient writer table rebuilt in full each run (B8-4), and ruling 17's TLAS sentence is amended; under OC9 = B it is a per-group persistent buffer updated only for moved instances and on a reference-cell change (ruling 17), and B8-4 is amended. Whether a rebuild or a refit follows each frame is measured (large world 9.2 and ruling 21, estimate, measured in W19.4 and W20.1).

**Graph-owned allocation (ruling 14).** `AccelDesc { topLevel = true, maxInstances = SizeRule(eSceneCount, "rtInstances", capacity, growth) }` becomes a graph-owned history or persistent resource. At frame-state planning the executor queries `vkGetAccelerationStructureBuildSizesKHR` for `maxInstances`, allocates the backing buffer and the structure, and re-plans on growth like a buffer size rule. Buffer usages:

| Buffer | Usage |
|---|---|
| Acceleration-structure backing (TLAS, BLAS) | `ACCELERATION_STRUCTURE_STORAGE_BIT_KHR`, `SHADER_DEVICE_ADDRESS_BIT` |
| Build inputs: the instance buffer, and the legacy vertex and index buffers BLAS builds read | `ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR` (spec, VUID `…-geometry-03673`), `SHADER_DEVICE_ADDRESS_BIT`; the instance buffer also `STORAGE_BUFFER` (written by `rt::instances`) |
| Scratch | `STORAGE_BUFFER_BIT` (spec, VUID `…-pInfos-12261`), `SHADER_DEVICE_ADDRESS_BIT`; a transient, with `eAccelBuild` giving read and write in the build stage (the gap pipeline kinds 9 names) |

So W15.6 adds the build-input and device-address usages to the legacy pool buffers, and the allocator sets the device-address memory flag (B8 12.9). BLASes are engine-owned and imported as one resource set (`.reads(blasSet, eAccelBuildInput)`, 4a).

**Chunk.** W12.3 adds the import and the build command; the GPU TLAS from the instance table, the BLAS builder and graph-owned allocation need an execute chunk before the first ray-query consumer (W19.4): proposed row W15.6, after W11.8 (section 17).

## 11. `BindlessSet` and the push-constant block (Proposal; owner call OC7)

### 11.1 Set content (B5 8.8 items 1 to 5, 7)

One persistent descriptor set per device, at **set index 0** of every pipeline layout that uses it, reserved by the layout pass. The layout pass assigns all other sets around it (accel-lang section 2: "never authored").

| Binding | ASL class | Array bound (default, per project setting) | Flags |
|---|---|---|---|
| 0 | `texture2D[]` | 65536 | partially bound, update after bind, update unused while pending |
| 1 | `texture2DArray[]` | 4096 | same |
| 2 | `textureCube[]` | 4096 | same |
| 3 | `texture3D[]` | 4096 | same |
| 4 | `sampler[]` | 256 (the device sampler cache, N1) | same |

- **Storage images deferred.** A `image2D[]` binding has no W15.2 user, so it and its features (`descriptorBindingStorageImageUpdateAfterBind`, `shaderStorageImageArrayNonUniformIndexing`) wait for their first consumer (pipeline kinds ruling 24). `shaderStorageImageArrayNonUniformIndexing` is not an ADR-0015 section 3.2 row (gpu-minimum-spec 3.2 lists `shaderSampledImageArrayNonUniformIndexing` and `shaderStorageBufferArrayNonUniformIndexing`), so that consumer brings an ADR amendment or indexes uniformly. A new binding index at the end of the set keeps the existing layout compatible for everything else.
- **Bounds** (item 2): fixed upper bounds from a project setting (`bindlessCapacity`), clamped at startup against `maxDescriptorSetUpdateAfterBindSampledImages` and the per-stage limits (1048576 on the RTX 4070 report; the RX 7600 value was not read, gpu-minimum-spec 3.2 and 3.4; at least 500000 wherever the feature is supported, spec, Limits). Defaults are estimates, measured in W15.2 and W16.1 against real content.
- **Flags** (item 3): `PARTIALLY_BOUND | UPDATE_AFTER_BIND | UPDATE_UNUSED_WHILE_PENDING` on every binding; layout and pool created with the update-after-bind flags. The sampler binding is covered by `descriptorBindingSampledImageUpdateAfterBind` (spec, VUID `…-descriptorBindingSampledImageUpdateAfterBind-03006`). **No variable descriptor count** (item 4), so no binding has to be last and the layout pass gets no new constraint (B5 8.10 #5 stays "no constraint").
- **Live count** (item 5): shaders never index past a slot a table names; `SceneCounts` and a `BindlessCounts` record (per binding, the high-water mark) feed the Dev check `index < count` and a slot generation in the Dev side buffer. Build has no check: a recycled slot holds a fallback descriptor (a 1x1 texture per class), so a stale index samples the fallback, never an invalid descriptor.
- **Features** (item 7), enabled by W15.2 per ruling 24: `runtimeDescriptorArray`, `descriptorBindingPartiallyBound`, `descriptorBindingSampledImageUpdateAfterBind`, `descriptorBindingUpdateUnusedWhilePending`, `shaderSampledImageArrayNonUniformIndexing`. All five are ADR-0015 section 3.2 rows (gpu-minimum-spec 3.2).
- **Slot lifetime.** With `UPDATE_UNUSED_WHILE_PENDING` and `PARTIALLY_BOUND`, a descriptor may be updated while the set is in use only if no pending command buffer uses it dynamically (spec, Descriptor Sets, `VkDescriptorBindingFlagBits`). So:
  - Registration writes a free slot, which no pending work uses.
  - Free (**decided as part of OC7, 2026-12-18**): the host drops every table reference to the slot; that change lands in a frame's upload. The slot is tagged with the retire tag of the **last submission that read a table naming it**, not the frame that freed it (set-0 reads on non-graphics lanes need per-queue tags, the rule of 12.2). When that tag completes, the host writes the fallback descriptor, destroys the image view and returns the slot to the FIFO free list (as B8 12.9 does for table entries). Until then the old descriptor and view stay valid for in-flight work.
  - **Rename rule** (decided as part of OC7): a texture whose image view changes (mip streaming, reload) gets a new slot: write the new slot, swap the index in the tables, retire the old slot. A slot possibly read by in-flight frames is never rewritten in place, since a live rewrite is illegal while a pending submission uses the descriptor (spec).
  - **`TextureSlots` indirection** (Proposal): material to texture slot through one `u32` table, so a rename is one write instead of one write per material that uses the texture (the interim `MaterialSlots` record stores texture slots directly; cost one scalar load per texture, estimate, measured in W16.1).
  - Different descriptors of the set may be updated from different threads at once (spec, per the review of 2026-12-18), so registration needs no device-wide lock beyond the free list.

### 11.2 Reconciling with N1 (an N1 amendment)

N1 says "Descriptors come from a per-slot, per-worker arena without the update-after-bind flag". The `BindlessSet` is a second, device-owned allocation beside that arena, with its own update-after-bind pool, as samplers already come from a device-owned cache. This is an **amendment of N1** and needs the owner's acceptance with OC7. What stays: per-pass sets (graph resources, scene tables, transients) still come from the arena at set index 1 and above, and bodies still record only `RenderCommandBuffer` commands.

**Keeping set 0 bound.** Layouts are compatible for set N only if their set layouts 0 to N are identical and their push-constant ranges are identical (spec, Descriptor Sets, "Pipeline Layout Compatibility"). Binding a pipeline never disturbs set 0. Binding descriptor sets or pushing constants with a layout that is incompatible for set 0 does. Set-0 identity includes the update-after-bind pool flag. The bounds are clamped per device, so pipeline-layout cache keys must include them. So:

- Every layout that places `BindlessSet` at set 0 declares the same single push-constant range: `{ stageFlags = VK_SHADER_STAGE_ALL, offset 0, size 64 }` (`GpuDrivenPush`, 11.3), whether or not its shaders read all of it.
- Legacy pipelines (for example the shadow pass's `u32 cascade` push block) and N1 passes whose arena set sits at index 0 are incompatible for set 0. Each pass has its own primary command buffer (Q14.2), so the executor binds set 0 at the first bind of a pass whose interface names it (a pass-level flag from the interface, no body command), tracks the last bound layout per bind point, and rebinds set 0 after any incompatible layout in the same command buffer.
- The contract check rejects a pass whose shaders use bindless classes without the flag.
- **Hardening option** (Proposal): every pipeline layout reserves set 0 and the 64 B push range, which removes the rebind path and costs 1 of the 32 bound sets the reports show. Owner call not needed now; revisit if the rebind path shows up in measurements.

### 11.3 Push-constant block and the indirect-bindable layout (ruling 12)

```cpp
struct GpuDrivenPush {                // 32 B now; the range is declared at 64 B (11.2)
    u32 view;                         // index into Views
    u32 viewGroup;                    // index into per-group data (ViewLights, TLAS)
    u32 pass;                         // bin, cascade or pass parameter
    u32 drawBase;                     // first draw record of this pass
    u32 flags;
    std::array<u32, 3> user;          // effect-defined
};
```

- Every GPU-driven pipeline uses this block, so variants share one layout. 64 B stays within the 128 B minimum of `maxPushConstantsSize` (spec, Limits; 256 B from Vulkan 1.4); the AMD cost of push data beyond the user-data registers is not verified (section 16).
- **Indirect-bindable content (replaces W12.2's test-only content, which is not in code):** set 0 `BindlessSet` plus `GpuDrivenPush` extended by one B8 address table `addr_table<SceneTableSet, 1>` (8 B) that reaches the scene tables and the frame's visible lists. The layout pass rejects any other binding (pipeline kinds 8.1). That extension waits for W12.5 (DGC, accepted) and W11.8; W15.2's indirect draws and compute passes bind tables at set 1 through N1 and do not need it.

## 12. CPU side: change stream, dirty ranges, scatter upload, readbacks (Proposal)

### 12.1 What W15.1 needs from the scene layer

The [scene layer exploration](../actors-and-scene/scene-layer-exploration.md) is unruled (combinations C-A to C-D, 6.1). W15.1 depends only on this contract, whichever combination wins:

1. Per scene update, each render model learns whether its transform, geometry, material, flags or masks changed, without the system polling every model (today: `Engine.Render.Scene/RenderSceneSystem.cpp:42-55`).
2. Structural changes (add, remove) arrive as records, batched per W40 cell for streaming (exploration 6.3 "structural changes stay records, batched per streaming cell or per frame"), so block allocation (4.4) sees a cell's instances together.
3. Values are last-value-wins; one write per changed model per update. Teleports are marked as such (section 6).

Interim, without the scene-layer ruling: C-A item 5 of the exploration, a real dirty mark set by the setters so `update` skips clean models. It removes the unconditional rewrite at `Engine.Graphics.Scene.Model/StaticGeometryModel.cpp:123` and is local to the render models. Proposed in W15.2 (section 17). The full change stream belongs to a scene-layer design chunk: row W02.21 (section 17), in the series of W02.11, where the exploration started.

### 12.2 Dirty ranges to persistent tables

*As built 2026-12-26 ([GPU scene tables](../../systems/gpu-scene-tables/index.md)):* mirrors and dirty tracking are on `master` (PR [#583](https://github.com/Heliogrim/Heliogrim-Engine/pull/583)). Scatter, stamps, the previous copy and the upload budget are on `master` too (PR [#612](https://github.com/Heliogrim/Heliogrim-Engine/pull/612)). Models still write their record on every update; W02.21 removes that.

- Each table keeps the existing proven parts of `SparseInstancePooled`: a CPU mirror, one dirty bit per slot, any-thread writes under its lock, `takeUploads` and `requeue` for failed frames (`Engine.Graphics/Pool/SparseInstancePooled.hpp:373`, `:403`, `:464`). It drops the sparse buffer and the panic. Memory: mirrors of `InstanceTransform` and `InstanceRefs` plus the host stamps, 84 to 100 MB at 1M instances (calc, OC10); `InstancePrevious` has no mirror (section 6). Per-world settings bound it.
- **Moved instances always go through `scene::scatter`.** A scatter entry is `{ u32 dst; u32 flags (savePrevious, discontinuity); payload }` in the slot's upload arena. One dispatch per table applies the list, does the previous copy of section 6 and writes the stamps; for each entry the cur-to-prev copy and the new write happen in the same thread, with at most one entry per slot per dispatch. Random single-instance moves at MMO scale cost one dispatch, not thousands of copy regions.
- **Bulk writes.** Hydrate of a cell and cold changes (material, flags, masks) with dirty runs of at least `scatterRunBytes` (Builder's call, 4 KiB estimate, measured in W15.2) become `UploadBufferRCmd` regions. Hydrated instances are spawns (discontinuity): the run is written to `InstanceTransform` and `InstancePrevious` both.
- **Budget**: `uploadBytesPerFrame` (per-world setting). Transform writes of moved instances are never deferred; bulk hydrate and cold changes spread over frames, and a block becomes visible (block flag) only when its last upload landed. *(Text fix 2026-12-20, verification: `CullNode` has no such bit; the flag is host-segment membership, see "Segments" in 18.4.)*
- **Order**: the upload runs once per scene update, in the first graph that draws the scene after the update; later graphs in the same frame import the table at its resting state. The barrier at the end of the first graph covers later submissions on the same queue (from knowledge, as today's path relies on it).
- **Lane rule.** `scene::scatter`, the upload copies, `scene::blockBounds` and `lights::toView` run on the graphics lane only. Q14.1 async hints do not apply to them until the per-queue retire tags of frame safety 5.3 (Proposal, not built) exist; B8 12.9 rejects table use on non-graphics lanes for the same reason.

*As built 2026-12-26, PR [#612](https://github.com/Heliogrim/Heliogrim-Engine/pull/612); W15.26 changes parts of it:*

- **Budget (call D3).** `uploadBytesPerFrame` (8 MiB by default) only defers instances the GPU cannot show yet: transform, previous transform, stamp and refs of a slot together, told by a per-slot `onGpu` bit. At least 256 such instances go out with each upload. Moves, teleports of drawn instances, removals and cold changes are never deferred, so moves have no limit: the worst case is 151 MB in one frame (2,097,152 entries of 72 B). Blocks are not held back with a deferred instance. Changed refs of the same instances come on top (about 218 MB together). Only the budget works this way. When a table or the buffer for the scatter entries cannot grow, the upload is held back until a growth succeeds, except for one thing: instances that were removed, or whose refs changed, get empty refs at once. No record on the GPU then names freed geometry, but an object with a changed mesh or material disappears until the growth succeeds.
- **Cold tables (call D4).** Refs, blocks and the other tables always use copy regions, for every run length. Only transforms are scattered. New instances in a run of at least `scatterRunBytes` (4 KiB) are copied to both transform tables and the stamps instead.
- **Scatter entries (call D7).** They pass through a device buffer owned by the tables, not straight from the upload arena, because arena data bound to a shader is capped at 4 KiB. The buffer keeps its largest size, up to 151 MB.

### 12.3 Readback declarations

| Readback | Producer | Consumer | Size | Chunk |
|---|---|---|---|---|
| Item and draw overflow counters | culling (part 2) | budget tuning, Dev overlay | 64 B per view | W15.2 (Dev only) |
| Geometry page last-used | culling | G5 residency (geometry pool 6) | 4 B per page | W18.7 (G5, proposed in its scope) |
| Virtual-texture feedback | resolve and forward (part 3) | S17 | per-target size rule, 1 entry per 8x8 pixels (estimate, measured in W15.5) | W15.3, W17.2 |
| Picking (instance id at a pixel) | visibility buffer and visible-item list | editor | 16 B | W44.3 (design W44.2) |

All use the queue lanes `readback()` (C3, on `master` since 2026-12-22, W14.3). W15.2 needs it only for the Dev overflow counters; if W14.3 is not ready, the counters stay GPU-side and the Dev overlay reads them through a draw.

## 13. Render graph vocabulary, commands and device features W15 needs (Proposal)

**4a vocabulary.**

| Item | Built in W14.2 | W15 need | Builder |
|---|---|---|---|
| Views (mips, layers) | yes (`Engine.Graphics.RenderGraph/Vocabulary/ResourceDesc.hpp:41-46`) | HZB mip chain | none |
| Write versions | yes | two-pass culling, scene colour | none |
| `previous()` | yes, history only | previous HZB | none |
| Resting state | yes | imported tables, `ViewLights` | none |
| Buffer size rules | yes, `eSceneCount` with growth | visible lists, item lists, draw records, scatter lists | none |
| Resource sets | vocabulary only | `BindlessSet` (imported, read, no per-element barriers); BLAS set (`eAccelBuildInput`) | **W15.2** builds imported read-only sets: bind, contract check, set-level access. **W11.8** (accepted 2026-12-18) adds reached sets and writer tables on that core (B8 12.8) |
| Acceleration structures | vocabulary only | TLAS allocation, BLAS import | W12.3 (import, build command), W15.6 (graph-owned allocation) |
| Host write and readback | readback built 2026-12-22 | overflow counters (Dev) | W14.3 (queue lanes C3) |

**Recorded commands (closed set additions).**

| Command | Vulkan | First user | Chunk |
|---|---|---|---|
| Indexed indirect factory with range check, stride from the view | `vkCmdDrawIndexedIndirect` | W15.2 | W15.2 (closes the `#95` note at `Engine.Driver.Vulkan/VkRCmdTranslator.cpp:436`) |
| `drawIndirectCount`, `drawIndexedIndirectCount`; the translator splits a call at `maxDrawIndirectCount` | `vkCmdDraw[Indexed]IndirectCount` (core since 1.2, feature `drawIndirectCount` optional, spec) | W15.2 | W15.2 |
| `fillBuffer` (counter reset) | `vkCmdFillBuffer` | W15.2 | W15.2 |
| `drawMeshTasksIndirect[Count]` | `vkCmdDrawMeshTasksIndirect[Count]EXT` | the measured mesh-shader option (micropolygon research, 2026-12-10) | the chunk that runs that measurement (W18.6 or W15.2's measurement; W15.4 names it) |
| `buildAccelerationStructures` | `vkCmdBuildAccelerationStructuresKHR` | ray-query test | W12.3 (pipeline kinds 9) |
| `executeGeneratedCommands` | `vkCmdExecuteGeneratedCommandsEXT` | DGC | W12.5 (accepted; ruling 18) |

**Device features and limits whose first user is W15.2 (ruling 24, narrow).**

- Features: `drawIndirectCount` (not enabled today); the descriptor-indexing set of 11.1 (five features, binding 5's deferred); `multiDrawIndirect` and `drawIndirectFirstInstance` (on today only through the all-core-1.0 struct, unchecked; W15.2 makes them explicit); `samplerFilterMinmax` (feature) with `filterMinmaxSingleComponentFormats` (a property, so the admission check reads it as a property), first user `hzb::build` (W15.16), ADR-0015 amendment ruled 2026-12-20 (18.15.0), plus a startup check of the min/max filter format feature on the HZB format and the sampled depth format (18.7, ruled build).
- Limits checked: `maxDrawIndirectCount`, at least 2^16 - 1 when `multiDrawIndirect` is supported (spec, Limits), 4294967295 on both reports read (gpu-minimum-spec 3.4); `maxStorageBufferRange` against the legacy pool size (section 8); `maxPerStageDescriptorStorageBuffers` and `maxDescriptorSetStorageBuffers` (a culling pass binds about 10 or more storage buffers at set 1; spec minimums 4 and 24, Limits, Required Limits table, verified); the bindless bounds (11.1). *Text fix 2026-12-20, verification:* under the ruled shape of Part 2, `cull::instances` reads or writes about 20 storage buffers (count from the text of 18.2 to 18.8, not measured). The required value is the largest set-1 storage-buffer count of any W15.2 pass; W15.10 fixes that count from the built passes and checks it against `maxPerStageDescriptorStorageBuffers` and `maxDescriptorSetStorageBuffers` at startup. These two limits are not among OC8's two limits. *Ruled 2026-12-20 (owner, 18.15.0): both join the ADR-0015 list, first user W15.10; the ADR text changes with W15.10, which also confirms the values on the pinned CI build.*
- Spec status (spec, Versions appendix): `drawIndirectCount` is optional in 1.2, 1.3 and 1.4; `multiDrawIndirect` is in neither the 1.3 nor the 1.4 required list; `drawIndirectFirstInstance` is required only from 1.4; `bufferDeviceAddress` is required in 1.3. `drawIndirectCount`, `multiDrawIndirect` and `drawIndirectFirstInstance` are in gpu-minimum-spec 3.3 and 3.4, not in the ADR-0015 set: OC8.
- Not W15.2: `shaderDrawParameters` (avoided: `firstInstance` carries the draw record), `bufferDeviceAddress` (W11.8 or the acceleration-structure kind), 64-bit atomics (S18), the fragment `PrimitiveId` gate (W15.3, section 5, OC8), storage-image bindless (first consumer), mesh, ray query, DGC.

## 14. Owner calls

Rulings are recorded in 14.0; the options and recommendations below are kept as written. Each call: what, options, comparison, recommendation, why. Section 14.11 says per call whether the recommendation is the best this page can give and what is unverified.

### 14.0 Rulings (2026-12-18)

Owner rulings, recorded. "For now" means provisional: revisit when a measurement or a new need argues against it. Call text below is unchanged. The new work ids of section 17 (W11.8, W12.5, W02.21, W14.3, W18.9 to W18.11, W15.6) were accepted by the owner on 2026-12-18 (second round) and created as rows.

1. **OC1 = A (2026-12-18).** 3x4 float rows with the offset in the fourth column, as recommended.
2. **OC2 = B, for now (2026-12-18).** Bounds derived on the GPU, as recommended; provisional.
3. **OC3 = B' (2026-12-18).** Size-class blocks with GPU-computed static block bounds and the escaped-static rule, as recommended. Owner input: "Yes we are doing MMO, but the quality goal is high-end single-player/cinematic, so we will have a massive density and amount of static AND moving entities, over small and large scale." Consequence (Proposal): `noBlockCull` on dynamic blocks is acceptable only as the W15.2 starting point. With massive moving-entity counts, dynamic instances need their own culling hierarchy built on the GPU each frame (for example per-frame spatial binning or a refit hierarchy over dynamic instances, ids unchanged; GPU-recomputed dynamic block bounds are the cheapest step). Handed to W15.4 as a named seam (section 18); W15.2 measures culling cost with a high moving-instance share (estimate, measured in W15.2). Re-pointed 2026-12-19 (owner, S1 = A): the hierarchy seam moved from W15.4 to W15.7 (design) and W15.9 (execute); W15.4 keeps the cull-node contract.
4. **OC4 = B, for now (2026-12-18); QSG.16 = yes, for now.** `{ visible item id, triangle in item }`, one 64-bit buffer at stage 3; provisional.
5. **OC5 = A', for now (2026-12-18).** `InstancePrevious` copied on the GPU at the first move since the last draw; provisional.
6. **OC6 = A, for now (2026-12-18).** Legacy pool as the W15.2 geometry source, plus: both legacy pool buffers clamp to `min(maxBufferSize, maxStorageBufferRange, 2 GiB)` on all vendors (NVIDIA `maxBufferSize` is 1 TiB, so today's 52 GiB vertex buffer is never clamped; RX 7600 G24407 and RTX 4070 Laptop G33043 read; RTX 4070 desktop unverified). Provisional.
7. **OC7 = A, for now (2026-12-18).** Persistent update-after-bind set, with two decided rules: (1) rename rule, a texture whose image view changes gets a new slot and a slot possibly read by in-flight frames is never rewritten in place; (2) retire tag, a freed slot is recycled only after the last submission that read a table naming it completes. Provisional. `TextureSlots` and the set-0 reservation hardening are (Proposal)s (11.1, 11.2).
8. **OC8 = A (2026-12-18).** ADR-0015 amendment with the three features and two limits, as recommended.
9. **OC9 = A, for now (2026-12-18).** TLAS instance buffer rebuilt in full each frame, B8-4 kept; amends the TLAS sentence of large-world ruling 17 for now (amendment note added beside ruling 17 there; ruling 17's own text unchanged).
10. **OC10 = B, for now (2026-12-18).** 32 B refs with layer mask and custom data, as recommended. Owner note: compacting or reducing the record when its fields are not fully used may come later as a micro-optimisation, only when measured as needed.

### OC1. Basis encoding of the instance record (Decided A, 2026-12-18)

- **What**: how the fold's basis (large world 6.1, a float `Matrix3`) is stored per instance. The stamp is in its own table for every option (4.2).
- **Options**: A: 3x4 float rows with the offset in the fourth column; 64 B with cell (large world), 48 B fixed mode. B: quaternion plus `float3` scale plus offset plus cell: 52 B of data (16 + 12 + 12 + 12). C: packed quaternion (`snorm16` x4) plus scale, offset and cell: 44 B of data.

| | A: 3x4 rows | B: quat + scale | C: packed quat |
|---|---|---|---|
| Exact for the fold | stores what the fold computed, shear included | no shear (inference) | no shear; rotation error about 3e-5 rad (calc) |
| Record stride (large world) | 64 B | 52 B with scalar members (4 B alignment), 64 B with `vec4` members (16 B alignment) | 44 B scalar, 48 B with 16 B alignment |
| Bytes at 1M, current + previous | 128 MB | 104 MB (scalar) or 128 MB | 88 to 96 MB |
| 64 B lines touched by one random record (line size from knowledge) | 1 | 2 for 3 in 4 records at 52 B; 1 at 64 B | 2 for about 2 in 3 records at 44 B, half at 48 B |
| Bytes read per instance in a sequential cull | 64 | 52 or 64 | 44 or 48 |
| Vertex ALU | 9 FMA plus adjugate for normals (about 15 FMA, estimate, measured in W15.2) | about 15 to 20 for rotate plus scale (estimate, measured in W15.2); normals need only the inverse scale | B plus unpack |
| TLAS instance write | rows are `VkTransformMatrixKHR`'s 3x4 row-major layout (spec): copy after the cell shift | quaternion to matrix per instance per build | as B |

- **Recommendation**: A.
- **Why**: it stores exactly what the fold computed (to `float` rounding; ruling 8 rules out bit-identical results anyway), shear included; it writes the TLAS transform by copy; a random access touches one line. B saves 24 MB and C up to 40 MB at 1M instances (calc), small next to geometry, and only at a stride that straddles lines; C's precision cost grows with object size.

### OC2. Instance bounds: derived on the GPU or uploaded (Decided B for now, 2026-12-18)

- **What**: whether culling transforms geometry-local bounds per instance or reads per-instance bounds uploaded from the CPU (large world 7.3 says "uploads it unchanged").
- **Options**: A: upload `{ cell, min, max }` per instance (36 B), copied from the CPU bounds ruling 13 maintains. B: derive on the GPU from `GeometryEntry` local bounds and the basis; overrides only for deformed tiers.

| | A: uploaded | B: derived |
|---|---|---|
| Memory at 1M | +36 MB | 0 |
| Upload per move | +36 B (the CPU bound exists anyway under ruling 13; no extra CPU work) | none |
| Culling cost | one 36 B load | 9 multiply-adds on data culling already reads (from knowledge) |
| Consistency with the transform | consistent when written in the same scatter; the box comes from the CPU's copy of the local bounds, a second source | one source by construction |
| Static block bounds (4.4) | union of uploaded boxes | union of derived boxes (`scene::blockBounds`) |
| Deformed instances | needs a correct CPU bound | `boundGrow` or override slot |

- **Recommendation**: B; ruling 13's representation is kept (the derived box is in it).
- **Why**: one source of truth, 36 MB and 36 B per move saved, and cluster culling transforms local cluster bounds anyway.

### OC3. Instance allocation (Decided B', 2026-12-18)

- **What**: how instance slots are allocated, so streaming and culling scale, and how much memory sparse cells waste.
- **Options**: A: one flat free list, culling over the high-water mark. B: fixed 256-slot blocks per W40 cell (static) plus a dynamic pool, block bounds culled first. B': B with size classes (32 to 256, per-world `instanceBlockClasses`), GPU-computed static block bounds, dynamic blocks not block-culled, and the escaped-static rule (4.4). C: A plus periodic compaction that renumbers instances.

| | A: flat | B: fixed blocks | B': blocks with size classes | C: flat + compaction |
|---|---|---|---|---|
| Cell unload | scattered frees, holes | whole blocks freed | whole blocks freed | holes, then a renumber |
| Culling of unloaded or far static regions | per instance | per block (1/256 of the instance work, calc) | per block | per instance |
| Dynamic instances | per instance | union bounds of scattered movers reject nothing | per instance (`noBlockCull`), no wasted block test | per instance |
| Static instance that starts moving | n/a | block bound wrong or widened for good | `escaped` list, culled per instance | n/a |
| Internal fragmentation, example 10 K cells of 20 instances, 148 B per slot (OC10 = A sizes; with OC10 = B, 164 B per slot: about 387 MB and 20 MB) (calc) | none | 236 slots per cell, about 349 MB | 12 slots per cell (32-class), about 18 MB | none |
| ID stability | yes | yes | yes | no (breaks previous-frame data and readbacks) |
| Small games | simplest | one pool, 48 B per 256 instances | same as B; static grid bucketing a tool | n/a |
| Cost | none | block bookkeeping | B plus class allocator, `scene::blockBounds`, escaped list | a renumber pass and remaps |

- **Recommendation**: B'. Class set per world (a world may fix one block size); the starting classes are measured in W15.2.
- **Why**: it follows the W40 cell lifecycle (large world 9.2 rule 3), makes the first culling level nearly free for static content, never renumbers, does not pretend that dynamic blocks have useful bounds, and keeps the fragmentation of sparse cells to about a class step instead of up to 255 slots per cell.

### OC4. ID contract and visibility payload (with QSG.16) (Decided B, QSG.16 = yes, for now, 2026-12-18)

- **What**: what the visibility buffer stores now and at S18 stage 3, and how legacy meshes fit the 64-bit target.
- **Options**: A: `{ instance id, primitive id }` now (work page sketch); clusters later; legacy meshes need G6 before stage 3. B: `{ visible item id, triangle in item }` from W15.2 on; legacy sections reserve 128-triangle item ranges; one 8 B item-list entry per reserved item, written by an expansion pass; one draw record per drawn instance; stage 3 is a repack (section 5). C: A, plus a separate legacy 2x32 target merged at stage 3.

| | A | B | C |
|---|---|---|---|
| Stage 3 for legacy meshes | needs G6 first | works | works, merge pass |
| Resolve code across stages | two schemes | one | two plus merge |
| Per-frame list | none for legacy | visible items, 8 B per 128 drawn triangles (calc) | none for legacy |
| Extra resolve load | none | one (item entry) | none |
| Overflow | none | none by construction (size rule from the host upper bound of reserved items; Dev counter check); 2^25 cap at stage 3 only, dropped draw plus counter (*superseded by OC19 = D, 18.15.0: overflow is possible under a cap or a failed bound; text fix 2026-12-20, verification*) | none |
| QSG.16 "no merge pass" | yes | yes | no |

- **Recommendation**: B, and QSG.16 = yes (one 64-bit buffer at stage 3); image or buffer atomics left to W18.5's measurement.
- **Why**: one id scheme for all geometry ends the legacy/cluster split in resolve and removes G6 as a precondition for stage 3; the expansion pass costs one write per 128 drawn triangles.

### OC5. Previous-frame record (Decided A' for now, 2026-12-18)

- **What**: large world 7.4 leaves W15.1 to pick the previous-frame record. Scene updates and frames are not 1:1 (a frame may redraw an update; two updates may land between draws).
- **Options**: A: previous cell, offset and basis in `InstancePrevious`, written by the host with the old transform on every move, selected by `stamp == view.sceneSerial` (the first draft; also needs the stamps, 4 MB). A': `InstancePrevious` = transform at the last draw, copied on the GPU on the first move since the last draw, selected by `stamp > view.lastDrawnSerial`, discontinuity flag for teleport, spawn and slot reuse (section 6). B: previous view-relative transform per instance and view group, written every frame.

| | A | A' | B |
|---|---|---|---|
| Frame redraws update `n` | shows the motion of `n` again for still objects (TAA smear) | zero motion, exact | exact |
| Two updates between draws | previous = update `n - 1`, not the drawn one | previous = transform at the last draw | exact |
| Teleport, spawn, slot reuse | streak unless handled | discontinuity: no object motion | rebuild |
| Upload per move | 128 B | 72 B | none (GPU writes) |
| CPU memory at 1M | 64 MB mirror of previous, plus 4 MB stamps | 4 MB stamps | none |
| Writes per frame | moved instances | moved instances (GPU copy) | every visible instance per group |
| Works with per-vertex conversion (ruling 21 default) | yes | yes | needs the per-instance buffer option |
| Across a reference-cell change | exact (built-in on both frames) | exact | needs a rebuild of the previous buffer |
| Device memory at 1M | 64 MB plus 4 MB stamps | 64 MB plus 4 MB stamps | 48 MB per group |

- **Recommendation**: A'.
- **Why**: it is exact when updates and frames do not line up, halves the upload per move, removes the CPU mirror, and keeps 7.4's rule that motion vectors come from the built-in on both frames. Views that draw less often than the scene keep the open point of section 6.

### OC6. Geometry source for W15.2 (Decided A (for now), 2026-12-18)

- **What**: whether W15.2 draws from the legacy clamped pool or from the page pool. The fetch mode (fixed-function or vertex pulling) is W15.4's call, not this one (section 8).
- **Options**: A: legacy pool; storage usage on its buffers (W15.2 if W15.4 picks pulling, else W15.3), gated by `maxStorageBufferRange`. B: page pool G3 and G4 (W18.9, W18.10) with vertex pulling.

| | A: legacy pool | B: page pool |
|---|---|---|
| New dependencies | none for geometry; the storage-range gate | W11.8, W18.9 (G3), W18.10 (G4), W18.1 page format |
| Order | W15.2 after W15.4 | W15.2 after W18.1 (which is after W15.4) |
| Vertex pulling | storage usage on the legacy buffers; nearly free once added (inference) | native |
| Culling granularity | instance and section | cluster possible |
| Throwaway work | legacy pool retired at G6 anyway | none |

- **Recommendation**: A.
- **Why**: W15.2's done-when needs instance-level culling and indirect draws only; B would serialise S15 behind S18. Either fetch mode W15.4 picks works on A.
- **Ruled (for now)**: A, with the refinement that both buffers clamp to `min(maxBufferSize, maxStorageBufferRange, 2 GiB)` on all vendors (section 8). Optional (Proposal): pre-bind a `legacyGeometryBudget` at startup so the render queue never binds at runtime. Change the call if G3 and G4 land before W15.2 starts, content exhausts or stalls the pool before G6, or W15.4 measures 52 B pulling clearly slower than fixed-function fetch.

### OC7. `BindlessSet` update model (Decided A (for now), 2026-12-18)

- **What**: how the bindless set coexists with N1's per-slot, no-update-after-bind arena.
- **Options**: A: one persistent set per device with update-after-bind and update-unused-while-pending; slots recycled at retire-tag completion; scene tables stay in N1 sets (section 11). B: one copy of the set per frame slot (shared by all targets), without update-after-bind; registrations and frees replayed into each copy when its slot is idle; scene tables as fixed bindings in it. C: `VK_EXT_descriptor_buffer` or the descriptor heap (not in ADR-0015).

| | A | B | C |
|---|---|---|---|
| Registration cost | one write | one write per frame slot (2 to 3, independent of the target count) | one write |
| Memory | one set | frame slots x set size | one buffer |
| Free | fallback, view destroy, slot recycle at retire-tag completion | the same, per copy when its slot is idle | as A |
| Spec features | ADR-0015 3.2 rows (required anyway) | partially bound and runtime arrays; no update-after-bind | outside the minimum spec |
| Set 0 across pipeline switches | identical set 0 and push ranges; rebind after an incompatible layout (spec) | same | n/a |
| DGC content | needs B8 (W11.8) for the tables | scene tables as fixed bindings; no B8 | n/a |
| N1 | amendment: device-owned update-after-bind pool beside the arena | amendment: device-owned per-slot sets beside the arena | new binding model |
| Driver cost | update-after-bind pool cost not verified | none extra | n/a |

- **Decided parts (2026-12-18)**: (1) rename rule: a texture whose image view changes (mip streaming, reload) gets a new slot; a slot possibly read by in-flight frames is never rewritten in place. (2) Retire tag: a freed slot is recycled only after the last submission that read a table naming it completes (not "the frame that freed it"). Proposals: `TextureSlots` indirection; every pipeline layout reserves set 0 and the 64 B push range. Verified limits (gpuinfo, 2026-12-18): RX 7600 (G24407) every UAB limit 2^32-1, push constants 128 B; RTX 4070 Laptop (G33043) 1,048,576 UAB sampled images per stage and per set, push constants 256 B; both 32 bound sets and all five features. Change to B if W15.2 measures the UAB set over 2 % slower than an arena set on either vendor, GPU-AV shows driver faults, or S17 needs in-place view swaps.
- **Recommendation**: A, with the N1 amendment of 11.2.
- **Why**: one write per registration and one set, with features ADR-0015 already requires. B is a sound alternative (2 to 3 writes, 2 to 3 times the memory) and the fallback if update-after-bind pools cost measurably on either vendor; it would also spare DGC a B8 table, which matters only when DGC returns.

### OC8. Indirect features, limits and the `PrimitiveId` gate in the admission check (Decided A, 2026-12-18)

- **What**: W15.2 makes `drawIndirectCount`, `multiDrawIndirect` and `drawIndirectFirstInstance` load-bearing, plus the limits `maxDrawIndirectCount` and `maxStorageBufferRange`; W15.3 needs a fragment `PrimitiveId` capability. None of the three features is required by Vulkan 1.3 (spec, Versions appendix, section 13) and none is in the ADR-0015 set.
- **Options**: A: ADR-0015 amendment adding the three features and the two limits (`maxStorageBufferRange` at least the legacy pool size, else fallback (c) of section 8 (fallback (a) is the other W15.2 option; (b) only after W11.8)), enabled and checked in W15.2. B: optional enables with a CPU-count fallback path. C: require Vulkan 1.4 (brings `drawIndirectFirstInstance` and a 256 B push minimum, but not `drawIndirectCount` or `multiDrawIndirect`, so A's amendment is still needed for those).

| | A: amend ADR-0015 | B: optional | C: Vulkan 1.4 plus A's rest |
|---|---|---|---|
| Render paths | one (Q15.4) | two | one |
| Devices lost | none in the RDNA3 and Ada reports read (gpu-minimum-spec 3.3, 3.4); lowest Ada and lavapipe not verified | none | any device or driver without 1.4 (not checked) |
| ADR change | three features, two limits | none | core version plus two features |

`PrimitiveId` gate, part of the same amendment:

| | Geometry capability | `MeshShadingEXT` capability | Tessellation capability |
|---|---|---|---|
| Allowed in a fragment shader (spec, VUID-PrimitiveId-Fragment-04333) | yes | yes | yes |
| Device requirement | `geometryShader` feature (spec, SPIR-V environment appendix) | `VK_EXT_mesh_shader`, already required by ADR-0015 | `tessellationShader` feature |
| ADR change | add `geometryShader` | none | add `tessellationShader` |
| Risk | none known | driver acceptance in a vertex-pipeline fragment shader not verified | as Geometry |

- **Recommendation**: A; for `PrimitiveId`, `MeshShadingEXT` if W15.3 confirms driver acceptance on both vendors and lavapipe, else `geometryShader` added to the check. The storage-image binding (11.1) and its features stay out until their first consumer. Admission-list note: `scalarBlockLayout` (needed for 52 B vertex pulling, section 8) is a possible fourth feature, (Proposal), decided in W15.4; it is not part of the ruling.
- **Why**: one render path, and the class supports all of them on the reports read. C buys one feature and a bigger push minimum at the price of changing the core version the owner ruled (gpu-minimum-spec OC1 = Vulkan 1.3).

### OC9. TLAS instance buffer: B8-4 against large-world ruling 17 (Decided A for now, 2026-12-18)

- **What**: two owner rulings disagree. B8-4 makes writer tables frame-transient, "rebuilt in full each run", and names the TLAS instance buffer as one (accel-lang-design 12.10 item 9, 12.8). Ruling 17 says "Ray-tracing TLAS instances update only for moved instances or on a reference-cell change". This page flips neither; each option names the ruling it would amend.
- **Options**: A: frame-transient instance buffer rebuilt in full each frame by `rt::instances` (B8-4 as ruled); amends ruling 17's TLAS sentence to "the instance table changes only for moved instances; TLAS instance records are rebuilt each frame from it". Ruling 21 already says the TLAS is rebuilt or refitted every frame in dynamic scenes (itself an estimate in ruling 21, large-world-design.md section 17). B: per-group persistent writer table updated only for moved instances and on a reference-cell change (ruling 17 as ruled); amends B8-4 to its alternative "persistent writer tables": a BLAS is freed only after the writer has rewritten every record naming it, with handles and generations on `blasTable` entries. C: both kept by the letter: a persistent, address-free per-group cache (transform relative to the group's reference cell, mask, flags, SBT offset, geometry index), updated only for moved instances and reference-cell changes, plus a frame-transient instance buffer that copies the cache each frame and fills `address_of(blasTable[g])`.

| | A | B | C |
|---|---|---|---|
| Ruling amended | 17 (TLAS sentence) | B8-4 | none |
| Instance writes per frame | every eligible instance, 64 B each (1M: 64 MB written plus 64 MB transforms and 16 to 32 MB refs read, about 150 to 160 MB, about 0.3 ms at 504 GB/s; estimate, measured in W19.4; bandwidth figure from knowledge) | moved instances only | every eligible instance (copy) |
| Stale BLAS address in GPU data | impossible beyond a frame | possible until rewritten; needs the generation protocol | impossible beyond a frame |
| Extra memory | none beyond the 64 MB instance buffer at 1M (transient, aliased) | the 64 MB instance buffer at 1M, persistent | the 64 MB instance buffer at 1M plus a cache of the same size (64 B per RT instance per group) |
| Distance cut and `rtInstanceBudget` | reselected each frame for free | needs compaction of the persistent buffer as the set changes | reselection in the copy pass |
| TLAS build | full build or refit, measured in W19.4, W20.1 | same | same |

- **Recommendation**: A.
- **Why**: the eligible set changes every frame anyway under a distance cut and budget, ruling 21 already expects a per-frame rebuild or refit in dynamic scenes (itself an estimate there), and the write is bandwidth-bound and small next to the build itself. A keeps B8-4's stability property: no BLAS address outlives a frame. C keeps both rulings literally but saves no bandwidth (it reads and writes as much as A) and adds memory.

### OC10. Per-instance flags, masks and custom data (Decided B for now, 2026-12-18)

- **What**: the bit allocation of `InstanceRefs.flags`, and which per-instance tools game developers get: render-layer (phasing) masks against view masks (MMO phasing, editor hide and isolate), shadow-caster and ray-tracing control, a per-instance custom-data slot.
- **Options**: A: 16 B refs; `flags` holds engine bits only; no layer mask, no custom data (games keep their own side tables and passes). B: 32 B refs: `geometry`, `materialBase`, `flags`, `deform`, `layerMask`, `customData[2]`, reserved. C: 16 B refs with `flags` split into 8 engine bits, 8-bit `rtMask` and a 16-bit layer mask; no custom data.

Flag bits (Proposal, B and C): bit 0 `visible`, 1 `castShadow`, 2 `uniformScale`, 3 `mirrored` (negative determinant, 4.2), 4 `escaped` (4.4), 5 `editorSelected` (outline), 6 `rtVisible`, 7 `rtOpaque`; default: every instance has layer bit 0 set unless the game sets another mask, and a view's default `includeMask` includes bit 0. Bits 8 to 15 `rtMask` (copied to the TLAS instance mask); bits 16 to 31 game-defined (B only; the engine never reads them). Layer test: an instance is drawn in view `v` iff `(layerMask & views[v].includeMask) != 0` and `(layerMask & views[v].excludeMask) == 0`. Phasing uses the include test; editor hide sets an editor-owned bit that editor views exclude. Shadow views have their own masks, so a game can give each phase its own shadows. Culling applies the test (part 2).

| | A | B | C |
|---|---|---|---|
| Refs bytes per instance / at 1M | 16 B / 16 MB | 32 B / 32 MB | 16 B / 16 MB |
| Culling reads per instance (with the 64 B transform) | 80 B | 96 B | 80 B |
| Phasing layers | none (game culls by its own pass) | 32 | 16 |
| Editor hide and isolate | engine special case | an editor-owned layer bit | an editor-owned layer bit |
| Shadow and ray-tracing control | engine bits | engine bits plus `rtMask` | engine bits plus `rtMask` |
| Game flag bits | none | 16 | none |
| Per-instance custom data | none | 8 B, read by materials through a built-in (W16.1 seam) and by game passes | none |

A variant that puts `layerMask` in the large-world record's reserved word costs nothing there, but the fixed-mode record has no spare word, so the layouts would differ by mode; rejected.

- **Recommendation**: B.
- **Why**: phasing, editor visibility, shadow and ray-tracing control and custom data are game-specific policy; B gives them as tools at 16 B per instance and one more refs line read in culling, instead of one engine policy. The 16 MB at 1M is the cost (calc); the culling cost is measured in W15.2.

### 14.11 Is this the best?

- **OC1**: yes. Unverified: cache-line sizes; the ALU counts (W15.2).
- **OC2**: yes. Unverified: the culling cost difference (W15.2).
- **OC3**: yes, as B'. Unverified: the block-cull gain at 1M instances; the starting class set; the fragmentation example is arithmetic on an assumed cell population, not an MMO measurement.
- **OC4**: yes. Unverified: the Nanite packing reference; that `PrimitiveId` restarts per instance; the cost of the extra resolve load (W15.3) and of the expansion pass (W15.2).
- **OC5**: yes for views that draw every scene update; the multi-cadence open point (section 6) is not solved here. Unverified: the `savePrevious` rule of `takeUploads` (decided at coalescing, flags OR, `discontinuity` wins) against pipelined frames and scene updates; test in W15.2.
- **OC6**: yes, with the clamp. Verified: `maxStorageBufferRange` 2^32-1 on RX 7600 and RTX 4070 Laptop. Unverified: RTX 4070 desktop limits; pulling cost on 52 B vertices; stalls under churn.
- **OC7**: yes, with the rename rule and the precise retire tag, and B as a measured fallback. Unverified: the update-after-bind pool cost on both vendors; the AMD cost of push data; NVIDIA descriptor sizes; RTX 4070 desktop limits.
- **OC8**: yes. Unverified: driver acceptance of `MeshShadingEXT` in a vertex-pipeline fragment shader; lowest Ada and lavapipe values; MDI throughput at 1M draws.
- **OC9**: best for stability; B wins only if W19.4 measures the per-frame instance write as significant, which the arithmetic does not suggest. Unverified: the bandwidth figure; build against refit cost (W19.4, W20.1).
- **OC10**: yes. Unverified: the culling cost of 96 B against 80 B per instance (W15.2); whether 32 layer bits cover MMO phasing (game-specific).

## 15. Builder's calls

- Names: `GpuSceneTables`, `InstanceTransform`, `InstancePrevious`, `InstanceStamps`, `InstanceRefs`, `EscapedInstances`, `DeformRef`, `GpuDrivenPush`, `BindlessSet`, `blasTable`, the settings `GpuSceneBudget`, `instanceBlockClasses`, `staticGridCellSize`, `bindlessCapacity`, `uploadBytesPerFrame`.
- `instanceBlockClasses` (32 to 256), `scatterRunBytes` (4 KiB), growth factor (1.5): starting values, measured in W15.2.
- The item-entry bit split (12 section bits, 20 chunk bits) and the expansion pass shape (part 2).
- The settle rule that clears `escaped`.
- On cell unload while an escaped instance lives: default, the block stays allocated until its escaped instances die (ids stay stable); alternative, respawn the instance into the dynamic pool with a new id and the discontinuity flag.
- Whether the legacy buffers gain storage usage in W15.2 or W15.3 (follows W15.4's fetch mode).
- The fallback descriptor per bindless class; the Dev check fault format (shared with B8's debug buffer).
- CPU or GPU conversion for `ViewLights` if light counts stay small (section 7 proposes GPU).
- The API for the game-requested respawn compaction of the dynamic pool, and for the teleport mark.

**Part 2**

- Names: `CullNode`, `NodeInstanceIds`, `CullClasses`, `GeometryCullClass`, `SlotBins`, `SlotIndex`, `DrawRecord`, the passes `cull::prepare`, `cull::nodes`, `cull::instances`, `cull::retest`, `cull::expandItems`, `cmd::scan`, `cmd::scatter` (or `cmd::seal`, `cmd::compact` with OC12 A or B), `hzb::build`; the settings `rasterBinBudget`, `cutOccluderMinSize`, `cutDistance`, `cutAngle`, `cameraRelativeMode`, `viewBudget`.
- Cull workgroup size (64) and `inlineItemLimit` (8): starting values, measured in W15.2.
- Where the legacy per-LOD screen-size thresholds live (18.6).
- The Dev bound check of 18.5, the Dev uniqueness check of 18.4 and the sentinel item id of 18.8.
- The `SlotIndex` hash (18.8); packing the pair entry to 16 B when the slot count allows it.
- The grow and shrink hysteresis of OC19's size rule; the defaults of `cutDistance` and `cutAngle` (18.7).

## 16. Open checks

- Vulkan, not verified: that `PrimitiveId` counts from zero per instance in a vertex pipeline and that `InstanceIndex` includes `firstInstance` (both closed 2026-12-19, spec, see Part 2 below); driver acceptance of the `MeshShadingEXT` capability in a vertex-pipeline fragment shader (both vendors, lavapipe).
- Device limits: RTX 4070 desktop limits (the RX 7600 and RTX 4070 Laptop reports are read: `maxStorageBufferRange` and UAB limits verified); descriptor sizes for the bindless memory estimate; whether `scalarBlockLayout` is in the ADR-0015 set.
- Hardware: cache-line sizes (64 B AMD, 128 B with 32 B sectors NVIDIA); RTX 4070 bandwidth (504 GB/s); MDI throughput at 1M draws; AMD cost of push-constant data beyond user-data registers; update-after-bind pool cost on both vendors.
- Nanite's `depth | item | triangle` packing (from memory).
- B3 and B8: how a BLAS is spelled as the pointee type of `blasTable` so that `address_of(blasTable[g])` gives the structure's address (B8 12.11 item 3 names the use, not the type).
- Whether the render graph carries buffer content on size-rule growth (section 4.1 assumes no).

**Part 2**

- Closed 2026-12-19 (spec, reference pages read 2026-12-19): `PrimitiveId` resets to zero between instances (`PrimitiveId`); `InstanceIndex` starts at the `firstInstance` member of the indirect command (`InstanceIndex`); cull mode and front face are core 1.3 dynamic state with no extra feature (`vkCmdSetCullMode`, VUID-vkCmdSetCullMode-None-08971; the pipeline lists the dynamic states).
- Vulkan, not verified: `samplerFilterMinmax` support and its format list on the class (72.74 % of all devices on gpuinfo; the RX 7600 and RTX 4070 rows not read); the minimum of 65535 for `maxComputeWorkGroupCount` (18.2); that core Vulkan guarantees only basic subgroup operations in compute, and the subgroup operation coverage of the RX 7600, Ada and lavapipe (OC21); `shaderMaximalReconvergence` support; that a DGC sequence without an execution set runs on the RX 9070 XT driver (18.14).
- *Status 2026-12-20 (W15.2 plan owner round, 18.15.0):*
  - `samplerFilterMinmax`: closed. vulkan.gpuinfo.org (read 2026-12-20) reports `samplerFilterMinmax`, `filterMinmaxSingleComponentFormats` and `filterMinmaxImageComponentMapping` true on G24407 (RX 7600, AMD Windows), G51900 (RX 7600, RADV), G33043 (RTX 4070 Laptop), G52754 (RTX 4070) and G38395 (RTX 4050 Laptop, Linux); Mesa's feature table lists lavapipe for `VK_EXT_sampler_filter_minmax`; the owner checked gpuinfo: supported on llvmpipe. ADR-0015 is amended (18.15.0). W15.16 (Two-phase HZB with the min/max build) confirms the core bit on the pinned CI build first; the guaranteed format list stays a check there.
  - Subgroup coverage and `shaderMaximalReconvergence`: not needed (OC21 = B, no subgroup user in W15.2).
  - DGC sequence on the RX 9070 XT driver: not needed (OC16 plain indirect); run (g) found that enabling the feature stops ordinary draws on driver 26.12.1, so the raster DGC measurement waits for W12.5.
  - Minimum of 65535 for `maxComputeWorkGroupCount`: W15.21 (Cull nodes and instances: the flat batch cull); the 2D rule of 18.2 holds either way.
  - CPU bounds containing GPU bounds (below): W15.14 (Views, the node list and block bounds). Per-mip storage views (below): W15.16. Hardware (below): see its status.
- SPD (OC13 B): the 12-mip, 4096x4096 limit is read (gpuopen.com); the hand-off (atomic counter, last workgroup) is read from the SPD repository README and the patent (read 2026-12-19); its memory-model needs (device-scope release and acquire, coherent level 5) are inference, and whether `ffx_spd.h` issues a device-scope barrier was not read. Patent US 11,915,337 B2: claims read on patents.google.com (first 100 K of 124 K characters) by us, not lawyers; that B appears to match the independent claims and D does not is our reading, not a legal opinion; no legal review, one web query, the foreign family and other vendors not searched; expiry from Google Patents status, not verified. Licence: the FidelityFX SDK's `docs/license.md` (read 2026-12-19) lists `ffx_spd.h` as MIT only under `Kits\Cauldron2\framework\shaders\fidelityfx\spd\` and the FSR3 frame generation and upscaler include paths; other files fall under AMD's default licence; the standalone GPUOpen-Effects/FidelityFX-SPD repository is MIT per the research note, not re-read; no patent grant in either. The release legal checklist carries one item for the whole HZB build (OC13). SPD's edge behaviour is from the SDK documentation read via a fork.
- Large world: that the CPU bounds of 7.3 contain the GPU-derived bounds of deformed instances, which OC19's coarse bound relies on (18.5).
- Render graph: per-mip storage views of a real image (only declaration-level tests).
- Hardware: all W15.8 numbers (18.14) on RDNA4; Ada and the RDNA3 floor re-measured in W15.2. *Status 2026-12-20: measurements run on the owner's RX 9070 XT only (W15.19, 1M-instance done-when and baseline re-measure); re-measures on other GPUs wait for a distributable measurement setup and gate nothing (18.15.0).*

## 17. Left for later and row changes (applied 2026-12-18)

Every dependency below names an existing W row or a new W id (one addressing scheme for work). The owner accepted the new work ids on 2026-12-18 (second round); each exists as a row in its series' `work.md` (linked below), and the dependency re-points of W15.2, W18.2 and W19.4 are applied there.

- **W15.2** (after W15.4 accepts; applied 2026-12-18): dependencies became `after W15.1, W15.4, W14.2, W07.2, W11.5 (B5, B6)`; B5 for the bindless set, no B8 (address-table fallback (b) of section 8 is a later option once W11.8 lands, not a W15.2 fallback). The visible-item list's `eSceneCount` size rule comes from a host upper bound: the sum of the reserved items of all live sections (exact upper bound, no readback, no Build readback needed); overflow cannot occur, and a Dev-only counter check stays. *Superseded by OC19 = D (18.15.0): the size is the per-view coarse bound; overflow is possible under a cap or a failed bound (text fix 2026-12-20, verification).* Scope gains: tables, size-class blocks, `scene::blockBounds` and the escaped list (4.4), the flags and masks of OC10, scatter upload with the previous copy (6, 12.2) on the graphics lane, interim dirty marks (12.1), imported read-only resource sets, the indexed indirect, indirect-count and fill commands, the features and limits of section 13 including the `maxStorageBufferRange` gate, with the ADR-0015 amendment if OC8 = A.
- **W15.3**: gains the storage usage of the legacy buffers (if not in W15.2), the fragment `PrimitiveId` gate of OC8, and the item-based resolve fetch.
- **W15.7, W15.8, W15.9** (accepted 2026-12-19, owner ruling S1 = A, rows in [work](work.md)): W15.4 split; W15.7 designs the dynamic-instance culling hierarchy (after W15.4, W15.8), W15.8 is the measurement spike (explore, after W15.1), W15.9 implements the hierarchy (after W15.2, W15.7). W15.4 keeps the cull-node contract and its owner round runs after W15.8.
- **New W15.6 GPU TLAS from the instance table** (execute; accepted 2026-12-18, row in [work](work.md)): BLAS builder for legacy meshes (section 10 policy), `blasTable`, `rt::instances` per OC9, graph-owned acceleration-structure allocation (ruling 14), the build-input, scratch and device-address usages of section 10; after W15.2, W12.3, W11.5 (B3), W11.8; before W19.4. W19.4 gains `after W15.6` (applied).
- **New W11.8 Implement B8 address tables** (execute, accel-lang series; accepted 2026-12-18, row in [accel-lang work](../accel-lang/work.md); W11.5's output rule allows a small execute chunk of its own): `addr_table` lowering, the typed host wrapper, Dev checks, the sink, reached sets and writer tables on W15.2's resource-set core; after W11.5 (B8), W15.2; before W18.10, W15.6, W12.5.
- **New W12.5 Device-generated commands** (execute; accepted 2026-12-18, row in [accel-lang work](../accel-lang/work.md); deferred by pipeline kinds ruling 18): the indirect-bindable content of 11.3; after W11.8 and W15.4's draw-generation decision.
- **New W02.21 Scene change stream design** (design; accepted 2026-12-18, row in [concurrency work](../concurrency-fibers/work.md); concurrency-fibers series, where the scene layer exploration started under W02.11): the contract of 12.1; W15.2 uses the interim dirty marks until it lands.
- **New W14.3 Implement host read (queue lanes C3)** (execute, render graph series; accepted 2026-12-18, row in [work](work.md)): `readback()` for the Dev counters (W15.2), picking (W44.3) and page feedback (W18.7).
- **Geometry pool chunks** (accepted 2026-12-18, rows in [micropolygon work](../micropolygon/work.md); the chunk tables of the geometry pool design carry the ids): G3 as new **W18.9** (page pool) and G4 as new **W18.10** (vertex-pulling addressing, after W11.8), both before W18.2's page reads (W18.2 gains `after W18.9, W18.10`, applied); G5 joins **W18.7**'s scope (its stated touch point); G6 as new **W18.11** (legacy retirement, after W18.6).
- **Queue-lane chunks**: C1 to C8 of queue-lanes-host-access-design.md have no W ids; only C3 gets W14.3 (the id is written next to the chunk there). Numbering the rest is an owner tracking clean-up (not blocking).
- **Editor picking**: W44.3 (design W44.2) consumes the picking readback.
- **Large world 7.3**: the sentence "W15.1 uploads it unchanged" becomes "the GPU derives it in the same representation" if OC2 = B.
- **Large world ruling 17**: amended for now by OC9 = A (2026-12-18); the amendment note sits beside ruling 17.
- **Render graph v2 N1**: amended by OC7 (11.2).
- **ADR-0015**: amended by OC8.
- **Downstream**: W16.1 owns the `MaterialSlots` record (4.5) and the custom-data built-in (OC10); W18.1 owns the cluster payload of `GeometryEntry` and the cluster item scheme (5); W36.1 owns the data behind `DeformRef` (4.7); W25.1 uses blocks for foliage instances, consecutive draw records for instanced draws (5) and the instanced BLAS row; W40.2 cell hydrate drives block allocation (4.4).

## 18. Part 2: culling and draw generation

Written in W15.4, draft 2026-12-19, revised the same day after an adversarial review (findings B1 to B3, S1 to S19, N1 to N16 applied). *Text fix 2026-12-20, verification: the owner rounds after W15.8, spike round b and the W15.2 plan ran on 2026-12-20; Part 2 is accepted with the review's text fixes (18.15.0).* Scope: the [W15.4 row](work.md) as narrowed on 2026-12-19 (owner ruling S1 = A). The dynamic-instance culling hierarchy is W15.7 (design) and W15.9 (execute); this part fixes only the cull-node contract it fills (18.4). Calls that depend on a number name their candidates, the number that decides and the W15.8 run that produces it (18.14); their recommendations are provisional, marked "pending W15.8". The owner round runs after W15.8 reports. Markers as in Part 1; "pending W15.8" = recommendation that a W15.8 number confirms or flips. Part 1 rulings (14.0), large-world section 17, B8 (accel-lang section 12), ADR-0015, the pipeline-kinds rulings and geometry pool 10.x are inputs and are not reopened.

### 18.0 Seams from W15.1 (where each went)

| Seam (Part 1, section 18 list of 2026-12-18) | Resolved in |
|---|---|
| Block cull, then instance cull over `InstanceBlocks`, `InstanceTransform`, `InstanceRefs`; `noBlockCull` on dynamic blocks; the `EscapedInstances` list; bounds per OC2; the layer test of OC10; two-phase HZB on `previous()` | 18.4, 18.5, 18.6, 18.7 |
| Dynamic-instance culling hierarchy (owner density goal 2026-12-18) | cull-node contract 18.4; the hierarchy itself W15.7 and W15.9 (re-pointed 2026-12-19, 14.0 item 3) |
| Draw records `{ instance, section, itemBase }`, consecutive records for instanced draws; item reservation, expansion pass, overflow rule | 18.8 |
| Vertex fetch mode on the legacy pool and its storage-range fallback | 18.11 |
| Commands of section 13; mesh-task indirect for the measured mesh option | 18.10 |
| `Views`, view groups, `GpuDrivenPush` fields `view`, `viewGroup`, `pass`, `drawBase` | 18.3 |
| Raster bins flip the front face for `mirrored` instances | 18.9 |
| Per-instance camera-relative option (ruling 21); deformation tiers' `boundGrow` | 18.12, 18.5 |

### 18.1 What exists (survey of `master` `5bb414f18`, 2026-12-19)

| Area | Today | Cite |
|---|---|---|
| Views | one `SceneView` per render target, each target its own graph; sun shadows: 4 cascades drawn by 4 `beginRendering` loops in one pass, CPU draw loop per cascade, cascade index as push constant; no local-light shadows, no picking; multiview exists in the graph (record-time `maxViews`), its only user is the IBL cube | `Engine.Graphics.Scene/View/SceneView.hpp:18`; `Light/Shadow.hpp:8`; `DirectionalShadowPass.cpp:38-62`; `PassBuilder.hpp:13` |
| Culling | none; `CameraFrustum` (6-plane sphere test) has no caller; no LOD selection | `Engine.Graphics/Camera/CameraFrustum.hpp` |
| HZB, depth prepass | none; depth is written only by the forward material pass (`LessEqual`, front faces culled, CCW); `predepth` shaders are a placeholder | `DepthBlock.cpp:53`; `ForwardMaterialBlock.cpp:94-97` |
| Vertex input | `vertex_t` 52 B (position f32x3 at 0, colour u8x3 at 12, uv f32x3 at 16, normal at 28, tangent at 40), one binding, stride 52, `u32` indices; buffers have no storage usage | `Engine.Graphics/Geometry/Vertex.hpp:24`; `GlobalResourcePool.cpp:35-52` |
| Raster state | per effect `RasterState { culling, winding, depthCompareOp }`, static in the pipeline; no masked, mirrored, two-sided or skinned scene path | `Accel.Effect/FixedState.hpp:49-51`; `VkPipelineCompiler.cpp:334-335` |
| Render graph | mip views, `previous()`, `repeat` with `PingPong`, `eIndirectRead`, `eSceneCount` size rules are built (declaration-level tests; per-mip storage views of a real image not verified at GPU level); queue hints recorded, every pass on the graphics queue | `NextGenFixtureTest.cpp:43`, `:99-136`; `GroupBuilder.hpp:13-37`; `Executor.cpp:578-636` |
| Timing | timestamps only in a disabled benchmark (`GraphBenchTest.cpp:441`); no engine timestamp facility | survey section 8 |

**Consequence (inference).** Everything in this part is new code; the render graph vocabulary it needs exists. W15.8 cannot use the engine (no indirect count, no culling), so it is a standalone harness (row W15.8).

### 18.2 Frame shape (Proposal)

Per graph (one render target), after `scene::scatter` and `scene::blockBounds` of Part 1. The draw-generation passes are shown for OC12 = C (18.8); with A or B, `cmd::scan` and `cmd::scatter` become `cmd::seal` and `cmd::compact`. *Redrawn 2026-12-20 for the ruled shape (18.15.0): OC11 = B (one `cull::nodes` pass per batch) and the main view mixed into the shadow batch (round b).*

```hg-diagram
flowchart LR
    PREP["cull::prepare<br/>fill counters"] --> N1["cull::nodes<br/>one pass per batch"]
    N1 --> I1["cull::instances<br/>phase 1, every batch view;<br/>previous HZB for two-phase views"]
    I1 --> C1["cmd::scan, cmd::scatter<br/>phase 1, every batch view"]
    C1 --> R1["raster bins<br/>phase 1"]
    R1 --> H1["hzb::build"]
    H1 --> I2["cull::retest<br/>phase 2, current HZB"]
    I2 --> C2["cmd::scan, cmd::scatter<br/>phase 2"]
    C2 --> R2["raster bins<br/>phase 2"]
    R2 --> H2["hzb::build<br/>history for next frame"]
    I2 --> X["cull::expandItems<br/>once, both phases"]
    C1 --> S["shadow and single-phase views<br/>raster bins, one phase"]
```

- Views with a visibility buffer (main views, editor viewports) run two phases. Shadow views run one phase without HZB (OC20).
- **Mixed batch (ruled shape, round b).** Shadow views and the main view share one batch (18.3). The shadow views' pairs come out of the batch's phase 1 cull, so their `cmd::scan` and `cmd::scatter` run with phase 1's, and their raster bins follow their scatter; nothing in phase 2 touches them. Phase 2 (`cull::retest`, its scan, scatter and raster, the second `hzb::build`) runs for the two-phase views only. Under OC20's ruling of 2026-12-20 (18.15.0) the production shadow passes stay on the legacy path until W19.2; W15.2 builds and tests this shape with synthetic shadow views.
- Every arrow is a resource version; the graph derives the barriers (render graph 4a). Indirect arguments are read with `eIndirectRead`.
- `cull::expandItems` runs once, after phase 2, over the big-section list both phases append to (resolve is its only reader). *Text fix 2026-12-20, verification:* "once" is once per view with a visibility buffer; the push names the view and the list capacity is per view, since the 12 B entry carries no view.
- Culling and HiZ are engine shape (layer 1, owner 2026-11-24): no material can add, remove or require them; a material changes only which bin its sections land in (18.9).
- **Indirect dispatch extent.** Every indirect dispatch whose group count comes from a GPU count writes 2D arguments (`x = min(n, 65535)`, `y = ceil(n / 65535)`), because `maxComputeWorkGroupCount` has a minimum of 65535 per dimension (from knowledge, not verified). The shader drops groups past `n`.
- **From a counter to the arguments (ruled shape, text fix 2026-12-20).** A list grows by `atomicAdd` on a cursor, which is not a `{ x, y, z }` triple. Mechanism (Proposal): the arguments are their own `u32[3]` beside the cursor; `cull::prepare` fills `x` and `y` with 0 and `z` with 1 (two `fillBuffer` ranges). An appending thread whose entry fits (`j < capacity`) and starts a new workgroup (`j % groupWidth == 0`, with `groupWidth` the consumer's entries per workgroup, 1 for `cull::instances` and `cull::expandItems`) computes `g = j / groupWidth + 1` and does `atomicMax(x, min(g, 65535))` and `atomicMax(y, ceil(g / 65535))` (ASL has `atomic_max`). Both terms grow with `g`, so the final pair is the 2D form of the largest fitting entry, and the arguments need no separate clamp. *Text fix 2026-12-20, verification:* the dispatch may still run surplus groups (for example `G = 65536` gives `(65535, 2, 1)`, 131070 groups) and surplus threads in the last group, so the consumer clamps itself. It reads the cursor (bound to the pass) and computes `n = min(cursor, capacity)`, with `capacity` a constant of the pass. Its linear group index is `i = gid.y * 65535 + gid.x` (also right for `y = 1`). A group returns when `i * groupWidth >= n`; a thread returns when its entry index is `>= n`. `groupWidth` per consumer: 1 for `cull::instances` and `cull::expandItems` (one workgroup per entry), the workgroup size for `cull::retest` (one thread per entry). No extra pass, so OC11 = B keeps its dispatch count. Used by the leaf list (`cull::instances`), the retest list (`cull::retest`) and the big-section list (`cull::expandItems`). `cmd::scatter`'s arguments are written by `cmd::scan`, which reads the cursor anyway (18.8). The recorded alternative is a one-thread argument pass after each producing pass. Not verified: the 65535 minimum (W15.21 checks it on the device).

### 18.3 Views, groups, shadow views and multi-view batching (Proposal; owner call OC11)

**Ruled shape (text fix 2026-12-20; rulings in 18.15.0).** Most of this section was written for OC11 = C with a phase-mode key. Where a passage below disagrees with this paragraph, this paragraph applies; the passage keeps its text and a marker.

- **OC11 = B (flat batch).** The roots are every host-segment leaf: static blocks, escaped-list nodes and dynamic-pool blocks, plus the GPU segment once W15.9 exists (deferred). There are no cell nodes, no `NodeChildren` and no cell-node dispatch in `scene::blockBounds`; `kInner` stays reserved (20.4). One `cull::nodes` pass per batch tests each root against each batch view and appends `{ node, mask }` to the batch's one leaf list. The leaf list's capacity is the host node count plus the GPU segment capacity. The level walk below needs no change for this: a root that is not `kInner` goes to the leaf list in the first pass.
- **Still applies under B.** The Morton-ordered block fill (below): under B the block test is the only node-level rejection, so compact blocks matter more. The host batching rule (below, rule 1 as amended here): it matters as soon as a graph has more than 32 views or a pair cap splits a batch. Whether the W15.8 harness filled its blocks spatially was not checked.
- **Mixed batch (round b).** A batch is keyed by view group only and may hold two-phase and single-phase views (the main view and the shadow views of its group, at most 32). Phase 1: single-phase views emit after the volume, distance, size and layer tests; two-phase views also run the HZB test of 18.7. An instance that passes every test of a two-phase view except the HZB test goes to the retest list with a mask that holds only those two-phase views. A single-phase bit is never in a retest mask, so a shadow view emits an instance at most once. Phase 2 (`cull::retest`, its scan, scatter and raster) touches only the partitions and slot counts of two-phase views. The shadow views' scan, scatter and raster follow phase 1 (18.2). The batch's pair list is the sum of all its partitions, shadow and main (18.8; corrected cost in the phase-mode bullet below).
- **Interim large-world feed (ruled 2026-12-20, 18.15.0).** Until W15.20 wires W07.2, the instance record and the cull node use the large-world layout, fed with today's float translation: instance and node `cell` are 0, every view's reference cell is 0, and every view is in one view group. The group conversion and the group rules run unchanged, so the switch to W07.2 changes data only.

**View record.** `Views[v]` (Part 1 section 6) gains the culling fields:

| Field | Use |
|---|---|
| `frustum[6]` planes, relative to the view's camera position (the frame the bound reaches after the group conversion and the view's `cameraOffset` subtraction); a cascade's orthographic box with its near plane moved toward the light to the casters' extent; a spot light's shadow frustum; one cube face per point-light view | volume test of nodes and instances (view volumes below) |
| `sphere` (centre relative to the view's camera position, radius) | range pre-test of local lights; radius infinite for camera views and cascades |
| `distanceOrigin` (relative to the view's camera position) | origin of the distance cull: zero for camera views; for shadow views the camera of the view they serve (Proposal: shadow distance is measured from the viewer) |
| `projScale`, `orthographic` flag, viewport extent | screen-size cull, LOD hook (18.6, 18.13) |
| `kind` (`ePrimary`, `eShadow`, `eReflection`, `eEditor`), `phaseMode` (two-phase, single-phase), `depthCompare` | which passes run; `castShadow` filter for shadow kinds; the HZB reduction direction (18.7) |
| `includeMask`, `excludeMask` | layer test (OC10) |
| `cullDistanceScale`, `minScreenSizeScale`, `lodScale` | per-view scale of the cull-class policy (OC17) |
| `historyValid` | HZB history usable (18.7) |
| `hzbSlot` | index of the view's HZB history in the cull pass's set-1 image array, or none (18.7) |

- **Size.** Part 1's current and previous view data are about 320 B, the layer masks included (Part 1's `Views`); the other fields above add about 172 B (calc; `includeMask` and `excludeMask` counted once, in Part 1), so the record is about 492 B, padded to 512 B (estimate, measured in W15.2). Part 1's 256 B estimate (4.1) is superseded.

**View groups** are the groups of ruling 20 (one reference cell for views within 1 km; join below 1 km, leave above 1.5 km). Culling converts an instance's bound to the group's reference cell once with the built-in (large world 7.1); each view of the group then subtracts its own `cameraOffset` (3 adds) and tests against its camera-relative planes. Shadow cascades and local-light shadow views take the reference cell of the view they serve, so they are always in its group.

**Multi-view batching and per-view eligibility (Proposal; owner call OC11).** Written for OC11's recommendation C; the other options are in OC11.

- **Cull batch.** *Superseded in part by 18.15.0 (round b): the batch has no phase-mode key; see the ruled shape above.* Up to 32 views of one view group with the same phase mode, contiguous in `Views` (`pass` carries the count). Each node and instance is read and converted once per batch and carries a 32-bit **view mask**: the batch views that may still see it. An instance tests only the views of its mask (a loop over the set bits) and emits into each passing view's outputs, which stay per view (OC12 C partitions, OC19 D bounds and caps).
- **Conservative tests.** A node or instance test may keep a box the view cannot see and never drops one it can. The box is converted to the group's reference cell once per batch; each view subtracts its `cameraOffset` (3 adds), as under "View groups".

| View kind | Volume tested | Box test per view (calc) |
|---|---|---|
| Primary, editor, reflection | frustum, 6 planes | centre-extent test, 6 planes x 2 dot products, about 50 operations |
| Cascade | orthographic box, near plane moved toward the light to the scene's caster extent (a caster between the light and the box shadows into it) | the same plane test |
| Spot light | range sphere, then the shadow frustum (the map's pyramid, which encloses the cone); a cone of 180° or more has no single enclosing frustum and needs a cube or a split into several views | box-sphere test, about 15 operations; planes only for boxes in range |
| Point light | one view per cube face: range sphere, then the face's 90° frustum | as spot |

A caster outside a light's range or cone cannot shadow a receiver the light reaches: the segment from the light to that receiver lies inside both (inference). An exact box-cone test would also trim the pyramid's corners outside the cone (at most 1 - π/4 of a cross-section, about 21 %, calc); it is not proposed unless run (a2) shows that the node stage matters. Node tests are cheap next to reads: a node is 48 B, one instance read is 96 B (`InstanceTransform` and `InstanceRefs` under OC10 B, calc).

- **Distance at node level (extends 18.4).** Before the volume test, each (node, view) compares the distance from the view's `distanceOrigin` to the closest point of the box with the node's f16 distance times `cullDistanceScale`: `maxDistance` for camera views, `shadowMaxDistance` for shadow views. `scene::blockBounds` takes `shadowMaxDistance` over the block's casters only and writes -1 when it has none, so every shadow view rejects a node without casters. Size cull stays per instance (a node mixes sizes).
- **Levels and mask narrowing (extends 18.4).** *Under OC11 = B (18.15.0) there is one level: the roots are the leaves (ruled shape above); cell nodes and W15.7's inner levels are not built.* The walk has fixed levels (pipeline-kinds ruling 13): one `cull::nodes` pass per level reads the previous level's work list of `{ node, viewMask }` entries (8 B) and appends the next level's. A thread tests its entry's own node against each view of the entry's mask (the roots arrive with the full batch mask). If the narrowed mask is not 0: a `kInner` node reserves its child count in the next level's list with one `atomicAdd` and appends `{ child, mask }` per child, and the children are tested in the next pass; any other node (a static block, an escaped-list node, a dynamic-pool block, a W15.7 leaf) appends `{ node, mask }` to the leaf list. A root that is not `kInner` therefore goes to the leaf list in the first pass.
  1. **Roots** start with the full batch mask: cell nodes (inner nodes over the static blocks of one W40 cell, `kInner`, 18.4), escaped-list nodes, dynamic-pool blocks (W15.2) and W15.7's roots.
  2. **Inner levels**: W15.7's, if it has them (its obligations, 18.4).
  3. **Leaves**: static blocks, escaped-list nodes, dynamic-pool blocks, W15.7's leaves. `cull::instances` runs per leaf entry.

  A child's mask is its parent's mask AND the views the child passes. An entry whose mask is 0 is not appended, so none of its children or instances is read. `noBlockCull` nodes pass their mask on untested. Per view, the nodes and instances tested are those of a walk for that view alone; across the batch, each node and instance is read once. In OC11's scene a local light's bit survives in 2 of 64 cells and 84 of 3 516 static blocks (estimate, measured in W15.8). In W15.2 the dynamic pool is `noBlockCull`, so every bit of the batch reaches every dynamic instance; W15.7's levels remove that.
- **Spatially compact blocks (Proposal, W15.2 host; refines the fill of 4.4, OC3 unchanged).** A hydrating cell fills its blocks in Morton order of the instance centres. Otherwise block bounds approach the cell's bound and rejection stops at the cell.
- **Batching rule (host, per frame).** The grouping is a hint: a bad one costs speed, never correctness, because every test runs on the GPU against GPU bounds.
  1. Keys: view group and phase mode (*superseded by 18.15.0, round b: key is the view group only*); at most 32 views; the summed pair bound under the per-project cap of 18.8.
  2. The views of one light stay in one batch (the cascades of one sun, the 6 faces of one point light).
  3. Other views fill batches in order of overlap. For OC19's size bound the host already intersects each view's volume with CPU block or cell bounds; two views overlap by their shared candidates. A view disjoint from the rest costs its batch its root tests, its pair-list partition and the reads of its own instances, as it would alone; it only gains nothing. When the cap splits a batch, the split falls between the least-overlapping views, where it repeats the fewest reads.

  The host's intersection does not seed GPU masks: correctness would then rest on CPU bounds containing GPU bounds, an open check (16).
- **Phase mode: the main view is mixed into the shadow batch (owner ruling 2026-12-20, for now; spike round b, [results](gpu-driven-spike-results.md#spike-round-b-2026-12-20)).** The text below is the first estimate and is superseded: mixed won 9 of 9 paired repeats beyond the spread on all 7 view sets (14.7 to 35.7 %, including 4M and a 100 m main far plane); the peak of visible pairs grows by 2.6 MB at 1M and 9.2 MB at 4M (measured; the main view's phase 1 survivors at 20 B); the data read falls by about 40 % at the default 558 m far plane and by 22.1 % at the 100 m far plane (measured). *Corrected 2026-12-20 (design review):* the 2.6 and 9.2 MB are the visible pair count, not the allocation. A partition is sized by the view's pair bound (18.8), so mixing adds the whole main partition to the batch's pair list: about 17 to 20 MB at 1M (calc: 17 MB in 18.8's example; 19.7 MB from run (i)'s bound of 987 476 main-view pairs at 20 B, [spike results](gpu-driven-spike-results.md)), about four times that at 4M (calc, scaled by instance count, not measured). The round-b harness had no raster between the phases and built the HZB once. The ruling is unchanged. Re-check once the real frame graph runs a separate shadow-culling lane (the critical-path cost is not measurable on one queue). The result is an upper bound, because the harness's dynamic pool is flat. The main view's far distance is much longer than most local-light shadow ranges; the measured sets include a 100 m main far plane next to the 558 m scene extent. First estimate, kept for the record: putting the main view's phase 1 into the shadow batch would save at most one read of its candidates: 424 K instances, 41 MB, about 0.06 ms at 640 GB/s (calc; bandwidth from knowledge, not verified). It would add every shadow partition to phase 1's pair-list peak (17 + 137 MB, 18.8) and tie shadow culling to phase 1's critical path, which blocks the Q14.1 shadow-culling lane (18.13).
- **Targets.** Views of one target batch inside one graph; split screen into one target is one graph. Batching across targets (editor viewports in separate graphs) needs a shared multi-view frame, which the engine does not have (survey); no work item is intended for it now (18.17).

**`GpuDrivenPush` fields** (Part 1, 11.3; the 32 B block is unchanged):

| Field | Cull passes | Raster passes | Expansion, scan and scatter |
|---|---|---|---|
| `view` | first view of the batch | the view drawn | the view |
| `viewGroup` | the batch's group | the view's group | the view's group |
| `pass` | phase (1, 2) in bits 0-1, batch view count in bits 8-13 | bin id in bits 0-15, phase in bits 16-17 | phase |
| `drawBase` | 0 | 0 on the vertex path (`firstInstance` carries the absolute draw record id) | first record of the range |
| `flags` | `historyValid`, debug bits | `mirrored` bin bit for Dev checks | none |
| `user[3]` | effect-defined | effect-defined | effect-defined |

*Text fix 2026-12-20, verification:* `historyValid` has one owner, `Views[v].historyValid` (view record above). The cull passes read it per view from the record, because a mixed batch can hold single-phase views and more than one two-phase view (split screen). The `historyValid` bit in the cull passes' push `flags` only mirrors the record; no pass decides on it.

The mesh-task path has no `firstInstance` and one push per call, so its record base cannot come from `drawBase` inside one multi-draw; W18.6 defines it (through `DrawIndex` or a task payload).

### 18.4 Static blocks, the escaped list and the cull-node contract (Proposal)

*Ruled shape (text fix 2026-12-20).* Under OC11 = B (18.15.0) the node list holds leaves only: static blocks, escaped-list nodes and dynamic-pool blocks in the host segment, and the GPU segment once W15.9 exists. Cell nodes, `NodeChildren` and the cell-node refresh rules below are not built; `kInner` stays reserved (20.4). Roots, list capacity and the single `cull::nodes` pass are in the ruled shape of 18.3.

**Cull node.** The culling consumes one flat list of leaf nodes. The record has the size of `InstanceBlocks` (4.1), with the fields ordered so that std430 needs no padding:

```cpp
struct CullNode {                     // 48 B under std430, = InstanceBlocks record
    math::ivec3 cell; u32 first;      // first slot, or first entry of the id list with kIndirect
    math::fvec3 min;  u32 count;      // bits 0-8: instances covered (<= 256); bits 16-31: f16 max cull distance
    math::fvec3 max;  u32 flags;      // bits 0-4: noBlockCull, kIndirect, kEscapedList, kStatic, kInner;
};                                    // bits 16-31: f16 max shadow cull distance
```

- **Inner nodes (extension of 2026-12-19 for OC11, Proposal).** *Not built under OC11 = B (18.15.0): no cell nodes, no `NodeChildren`, `kInner` reserved; see the ruled shape in 18.3. Kept for the case OC11 returns to C (20.4).* With `kInner` set, `first` is the first entry of `NodeChildren` (a `u32` list of child node ids) and `count` bits 0-15 is the child count; the bound and both distances cover all children. The host writes one inner **cell node** per loaded W40 cell with static blocks, its children the cell's static blocks, on hydrate and unload; `scene::blockBounds` writes its bound and distances after the blocks' (one more dispatch over the dirty cells, known size). A cell is dirty when any of its child blocks is dirty or its child list changes (hydrate, unload, a block added or removed). W15.7 writes its own inner nodes into the GPU segment. Nodes form a forest: every node has at most one parent, so a leaf is reached at most once per batch.

- **Segments.** The node list has a host segment (static blocks, cell nodes, escaped-list nodes and dynamic-pool blocks, count from the host) and a GPU segment (nodes written by a GPU pass, count in a GPU counter). The GPU segment's capacity is the dynamic-instance high-water mark, one leaf per instance in the worst case, because spatial leaves have no guaranteed minimum fill. A smaller capacity is allowed only if W15.7 guarantees a minimum leaf fill (W15.7 obligation). `cull::nodes` dispatches over the host count directly and over the GPU count by an indirect dispatch (pipeline kinds (b1)). *Text fix 2026-12-20, verification:* a block whose uploads have not all landed (12.2 "Budget") is not in the host segment; this is the "block flag" of 12.2, so `CullNode` needs no bit for it.
- **Direct nodes** (`kIndirect` clear) cover slots `[first, first + count)`. Static blocks are direct nodes with GPU-computed bounds (4.4). Dynamic-pool blocks are direct nodes with `noBlockCull` in W15.2 (the starting point of OC3).
- **Indirect nodes** (`kIndirect` set) cover `count` `u32` instance ids from `first` on. With `kEscapedList` the ids come from `EscapedInstances` (4.1); without it they come from `NodeInstanceIds`, the list W15.7's leaves write. The escaped list is one indirect node per 256 entries, with `noBlockCull`. W15.7's hierarchy writes indirect leaf nodes with real bounds into the GPU segment. Ids never change (OC3).
- **Node distance.** `scene::blockBounds` writes the largest `maxDistance` and the largest `shadowMaxDistance` of the cull classes in the block as f16 (class 0 writes infinity). The f32-to-f16 conversion rounds toward +infinity, and a distance above 65504 m writes infinity, so a stored distance is never below the class distance it covers; a cell node's maximum over its children inherits this.
- **Node refresh (Proposal; does not change OC17).** Node distances cache the cull classes, so a class change re-runs `scene::blockBounds` in the same frame, before `cull::nodes`: (a) a write to `CullClasses` or `GeometryCullClass` marks every static block and every cell node dirty for that frame (about 4 K blocks in the 18.15 scene, one known-size dispatch); (b) a `castShadow` flip, or any other change of an instance's flags, class or bound inputs, marks its block dirty; (c) a cell node is dirty when a child block is dirty or its child list changes. Dynamic-pool blocks are `noBlockCull` in W15.2 and need no refresh; W15.7's nodes follow the same rule (obligation (4)). `cull::nodes` rejects a node beyond its distance times the view's `cullDistanceScale` (camera distance for camera views, shadow distance for shadow views, from the view's `distanceOrigin`, 18.3); the instance test then applies each instance's own class (18.6). The shadow distance is taken over casters only, -1 for a node without casters (18.3). W15.7's leaves and inner nodes write the same fields.
- **At most once (contract).** Every live instance is covered by exactly one emitted node per frame: a direct static block (which skips its escaped instances), the escaped list, a dynamic-pool block, or a W15.7 leaf. The escaped list and W15.7's leaves are disjoint (escaped static instances are not dynamic-pool instances). When W15.7's leaves exist in a frame, every dynamic-pool instance is in exactly one leaf and every dynamic-pool block is skipped in that frame (all or nothing per frame). Per view, an instance emits at most one LOD (18.6), so at most one record per (instance, section).
- **Guards.** Every append checks `j < capacity`; on failure it adds to the Dev overflow counter and drops the draw, and never writes past its range. An append that also bumps a counter read later (OC12 C's `slotCount`) takes its list index first and bumps the counter only if the entry fits, so a dropped entry never counts (18.8). W15.2 adds two Dev checks: a uniqueness check (a per-view bit per instance set with `atomicOr`; a bit found already set counts a fault), and with OC12 = C a check in `cmd::scan` that a view's slot counts sum to the pairs written (`min(pairCursor, partition size)`; a mismatch counts a fault). *Text fix 2026-12-20, verification: the check per (view, phase) is `sum(slotCount[phase]) == phaseEnd - phaseStart - marked[view][phase]`, with `phaseStart` and `phaseEnd` of 18.8 "Emit guards" and `marked` a Dev counter per view and phase that the emit step bumps for each pair it writes with `slot = 0xFFFFFFFF`; the wording above faults in every phase 2 after a non-empty phase 1.* Build keeps only the capacity guard.
- **What the contract leaves to W15.7** (designed in [section 20](#20-part-4-dynamic-instance-culling-hierarchy-w157)). Inner levels, their build or refit, and the cadence. Under pipeline-kinds ruling 13 a GPU-built inner hierarchy has fixed levels, a level count that follows from known sizes, or a loop inside one workgroup (W15.7 row). The leaf format above is the only interface; a hierarchy that culls inner levels itself hands over only surviving leaves. **Batching obligations on W15.7 (OC11, Proposal):** (1) its inner levels are tested per batch, not per view: each level reads `{ node, viewMask }` entries, ANDs the mask with the views the child passes, and appends `{ child, viewMask }` only when the mask is not 0; its leaves come out as `{ leaf, viewMask }` in the same work list as the static leaves; (2) its node bounds are conservative for every view kind of 18.3 (frustum, ortho box, sphere), so the tests need nothing view-specific from W15.7; (3) its level count is known to the host before recording (ruling 13), or its inner walk is a loop inside one workgroup per root that writes leaf entries; (4) its inner nodes carry the distance fields, rounded up and refreshed as in "Node distance" and "Node refresh"; (5) it reports its inner nodes tested per batch view in Dev, for run (a2)'s metric on its own design.
- **Instance-level skips.** Within a direct static block, instances with the `escaped` flag are skipped (they are culled through the escaped list, 4.4). Holes (dead slots) fail the `visible` flag test.
- **Item culling on the legacy pool**: none below the section; a drawn section reserves all its items (section 5). Cluster culling is W18.1's, through the same node and instance stages with a cluster stage after them; the cluster stage takes the instance's surviving view mask from the instance test and tests each cluster against those views only, narrowing the mask again as the node levels do.

**Work shape.** `cull::nodes` runs once per level of the batch's walk (18.3), one thread per entry of the level's input list (the host root list for the first level), and per set bit of the entry's mask tests the entry's node (distance, then the view volume); a passing `kInner` node appends its children `{ child, viewMask }` (8 B) to the next level's list, any other passing node appends itself to the leaf list (18.3), each list with its indirect dispatch arguments (written as in 18.2, "From a counter to the arguments"). Each list's capacity is the batch's node count at that level (a host bound: one entry per node, since the mask holds all views). With W15.2's two levels (cell nodes, then leaves) the lists for 4 K leaves are 32 KB per batch (calc). *Under OC11 = B (18.15.0): one pass per batch and one leaf list with capacity host node count plus GPU segment capacity, about 31 KB for 4 K leaves (calc, as OC11's table).* `cull::instances` runs one workgroup per node work entry (workgroup size 64, looping over up to 256 instances; Builder's call on the size, W11.5 B10 makes it a specialisation constant).

### 18.5 Bounds, R4 and `boundGrow` (Proposal; owner call OC18)

- The instance bound is derived on the GPU (OC2): the geometry's local box through the basis (Arvo, 4.6), then widened in world metres by `DeformRef::boundGrow` for deformed instances, or replaced by an override bound written by the tier owner.
- **Bound contract per Q16.10 tier** (R4 of the [rendering core exploration](rendering-core-exploration.md), "culling correctness depends on it"):

| Tier | Bound | Written by |
|---|---|---|
| Static | local box | import |
| Bounded dynamic: vertex animation, displacement | declared maximum, author carries the risk; `boundGrow` | the material's declared bound, through W16.1's analysis |
| Bounded dynamic: skinning | derived per frame (pose bounds) or a declared maximum per skeleton | W36.1 (tier owner) |
| Detail-adding | the cluster bound includes the maximum displacement | S18 |
| Large | override bound written by the tier owner's compute pre-pass | tier owner |

- A Dev check (Builder's call) compares rasterised extents of deformed instances with their bound and reports instances that leave it; Build has no check.
- The CPU bounds of large world 7.3 apply the same `boundGrow`, so a CPU bound contains the GPU-derived bound. OC19's coarse size bound relies on this (open check, 16).
- **Ruled amendment (OC18, 2026-12-19):** where value-range analysis proves the range of a deformation (including graph-authored material inputs clamped with min/max), `boundGrow` is computed from that range and the author declares nothing; a declared maximum is required only where the range is unprovable because a runtime system can override it.

### 18.6 Instance tests, distance and size cull, the layer test, the LOD hook (Proposal; owner call OC17)

Order in `cull::instances` (cheapest reject first): `visible` flag (and `castShadow` for shadow views); layer test (`(layerMask & includeMask) != 0 && (layerMask & excludeMask) == 0`, OC10); derive the bound (OC2) and convert to the group reference; distance cull per view of the leaf's mask; volume test per view of the leaf's mask (18.3); screen-size cull; LOD hook; occlusion (18.7); emit per section (18.8).

- **Cull classes (OC17, recommendation D).** Distance and size cull are game policy. A per-world `CullClasses` table holds `{ maxDistance, minScreenSize, shadowMaxDistance, lodBias }` per class (up to 256). A device-wide side table `GeometryCullClass` (one `u8` per geometry id, written at load or by the game) names each mesh's class. Class 0 is "never distance-culled, never size-culled". A view scales the table by its `cullDistanceScale` and `minScreenSizeScale` (quality settings, split screen). `InstanceRefs` and OC10's reserved word are not touched.
- **Distance** is measured from the view's `distanceOrigin` (18.3) to the closest point of the converted bound, the same origin as the node test, so it is exact across cells (large world 7.1).
- **Screen size** uses the bounding sphere's projected radius (`projScale`). Orthographic shadow views use the radius in texels.
- **LOD hook (S18, W18.3).** A function `selectLod(geometry, projectedSize, view.lodScale, class.lodBias)` returns the one LOD index the emit step uses. For legacy meshes it picks from `GeometryEntry` `lodFirst`/`lodCount` by screen-size thresholds stored per LOD (Builder's call where they live, the section table has a `flags` word). W18.3 replaces the body for clusters (DAG cut); the hook's inputs and its place in the order are the contract. W18.3 needs no re-point (it reads this hook).
- **Material slot of a LOD section (Proposal).** Section `k` of every LOD uses material slot `materialBase + k` (4.5): `k` is the section's material index within the geometry, the same across LODs. The importer checks that a LOD has no more sections than LOD 0 and keeps the material order.
- **LOD cross-fade is excluded in W15.2 (Proposal).** A dithered LOD transition draws two LODs of one instance; the at-most-once rule (18.4) forbids it, so a legacy LOD switch pops. W18.3 owns the case. If W18.3 allows it, the rule becomes "at most two LODs per instance per view", and the pair bound of 18.8 counts the two largest LODs per instance.

### 18.7 Two-phase HZB and its build (Proposal; owner call OC13)

- **Phase 1** tests each instance that passed the frustum against the previous HZB: the current bound projected with the view's previous view-projection and previous reference cell (Part 1 section 6 holds both). Passing instances are emitted and drawn. Instances that fail only the HZB test go to the **retest list** (instance id, view mask; capacity: the instance high-water mark per batch, a host upper bound). The phase 1 test is a heuristic: it only defers, never drops. In a mixed batch (18.3, ruled shape) the retest mask holds only the two-phase views in which the instance failed only the HZB test, never the leaf's surviving mask, so `cull::retest` cannot emit a single-phase (shadow) view a second time.
- **Why the current bound** (Nanite tests with previous transforms, [research](research.md)): the current bound is already derived for the frustum test, so phase 1 needs no second derivation and no `InstancePrevious` read. A moving instance tested at its current position against last frame's depth may be deferred to phase 2 or drawn in phase 1 by mistake; either way phase 2 keeps the result correct (inference). The previous-transform test is the recorded alternative.
- **Phase 2** (`cull::retest`) tests the retest list with current bounds against the HZB built from phase 1's depth; passing instances are emitted and drawn. Correctness comes from phase 2: an instance rejected in phase 2 is occluded by depth drawn this frame (inference from the scheme in the [research](research.md), Haar and Aaltonen; Nanite 2021).
- **Disocclusion** is phase 2's job: an instance hidden last frame and visible now fails phase 1 and passes phase 2, in the same frame.
- **Invalid history** (`historyValid` false): first frame, a camera cut, an HZB extent change. A projection change or per-frame jitter does not invalidate history: phase 1 already reprojects with the previous view-projection, so TAA jitter and animated field of view keep phase 1. A cut is detected by an engine default (camera translation above `cutDistance` or rotation above `cutAngle` in one frame, per-world settings) and the game's `markCut` overrides it either way. With invalid history, phase 1 draws only instances whose projected size is above `cutOccluderMinSize` (per-world setting, game tool), and phase 2 tests the rest against the HZB those built. The defaults of `cutDistance`, `cutAngle` and `cutOccluderMinSize` are Builder's calls, measured in W15.2 (text fix 2026-12-20). With `historyValid` false the view binds no HZB history: phase 1 skips the HZB test and sends every instance below `cutOccluderMinSize` that passes the other tests to the retest list (Proposal). A reference-cell change does not invalidate history (previous view data converts it exactly, 7.4). The cost spike of a cut is bounded by the setting instead of drawing the whole frustum (estimate, measured in W15.2). Reprojecting the history across an extent change is a later refinement.
- **HZB format.** `R32_SFLOAT`, farthest depth per texel. "Farthest" follows the view's `depthCompare`: the maximum for `Less` and `LessEqual` (depth 0 near, today's convention), the minimum for `Greater` and `GreaterEqual`. No reversed-Z ruling exists; the build reads the direction from the view, so a later reversed-Z does not invert the reduction silently.
- **HZB sizing (Proposal: Vulkan mip sizes; the last texel absorbs an odd remainder).** Mip 0 is `ceil(w / 2) x ceil(h / 2)` of the depth extent, with depth reads past the edge clamped to the last texel. Levels 1 and up have Vulkan's sizes, `max(1, floor(size / 2))` per axis (spec, "Image Mip Level Sizing", read 2026-12-19): one image with a mip chain cannot hold ceil sizes. Texel `x` of level L+1 reduces texels `2x` and `2x + 1` of level L (the same in y); the last texel of an odd-sized level also reduces texel `2x + 2`, so its footprint is 3 wide (3 x 3 in a corner). An axis already at size 1 stays 1 and reads only texel 0. Every source texel lies in exactly one destination texel and no read leaves the level, so every level is conservative. Example at 1440p: level 4 is 80 x 45 and level 5 is 40 x 22, so the last row of level 5 reduces rows 42, 43 and 44 (calc). Levels: `floor(log2(max(w0, h0))) + 1` for mip 0 of `w0 x h0`, so 11 at 1440p and at 4K (calc). Size at 1440p: 1280 x 720 x 4 B x 4/3, about 4.9 MB per HZB; at 4K about 11.1 MB; two per view with history (calc). Every OC13 option uses this rule; SPD's own edge handling is not conservative for a farthest-depth HZB and is not reused: odd sizes drop the last row and column, and a texel made only of padding past the edge holds no real depth (zeros read past the edge do no harm inside a reduction that also has real texels: a max ignores them, and under a min with reversed Z they are conservative) (FidelityFX SDK SPD documentation, read via a fork, not verified in AMD's main repository). *Changed 2026-12-19 (OC13 rework): the draft used ceil sizes for every level, which a Vulkan mip chain cannot hold; its level formula was already the floor one.*
- **The occlusion test.**
  - Project the 8 corners of the converted bound to a screen rectangle in pixels of the depth target, and take the nearest depth of the corners.
  - A bound that crosses the near plane is visible.
  - Clamp the rectangle to `[0, extent - 1]` of the depth target first; this is conservative, because the part outside the target is not visible in this view. Then map with integer pixel coordinates: the texel of level L that holds pixel `p` is `min(max(p, 0) >> (L + 1), size(L) - 1)` per axis, where `size(L)` is the level's extent; the upper clamp is the absorb rule of the sizing bullet (calc). Without the lower clamp a bound crossing the left or top edge reads texel -1, which a robust read returns as 0 (the nearest depth), and the instance would be rejected by mistake. Normalised UVs drift at sizes that are not powers of two, so they are not used.
  - Choose the smallest L at which the rectangle covers at most 2 x 2 texels, and read those 4 texels (`texelFetch`, or one `textureGather`, both core).
  - **The read in today's ASL (ruled shape, text fix 2026-12-20).** ASL has neither `texelFetch` nor `textureGather` (`Builtin.hpp`: `sample_lod`, and `image_load` without a level argument). The ruled 4-tap test is therefore four `sample_lod` calls with a nearest sampler (clamp to edge, no reduction) at the texel centres `(t + 0.5) / size(L)` and level L, where `t` is the integer texel of the bullet above. All selection is integer texel math; the UV is formed last and only at a texel centre, so it names exactly one texel under nearest filtering and the drift the bullet above warns of does not arise (the warning stays for UVs computed from pixel positions). A texel-fetch builtin with a level argument (or a gather) is the language item the text above names; it is an ASL item, id assigned in the accel-lang work rows, first user `cull::instances` and `cull::retest` (W15.16). Until it exists the `sample_lod` form is the ruled read; with it the read becomes a fetch and the test is unchanged.
  - **Binding while texture arrays are missing (ruled shape).** Run (b) found that arrays of storage images do not compile (`ASL0057`, [spike results](gpu-driven-spike-results.md)); whether an array of sampled textures with a runtime per-view index compiles is not checked (it is B5 nonuniform indexing, W11.9). Until it compiles, the cull passes bind one HZB history per two-phase view of the batch as separate set-1 bindings, a small fixed count (Builder's call; one per graph today, since each render target is its own graph with one two-phase view, 18.1), and `hzbSlot` selects among them. The set-1 array of the "Binding" bullet below needs the ASL item of sampled-texture arrays with a runtime index, id assigned in the accel-lang work rows; first user `cull::instances` (W15.16).
  - The instance is occluded if its nearest depth is farther than all 4 texels.
  - The cull passes use the unjittered view-projection and dilate the rectangle by one pixel (Proposal), so TAA jitter cannot make the test wrong.
- **Ruled build (OC13 = A plus the C modifier on the build side, text fix 2026-12-20; rulings in 18.15.0).** The options below are kept as written; D, D-q, B, tile ownership and the storage views per dispatch of D and B no longer apply (B stays closed), and the edge sample counts of C stay. The pass `hzb::build`:
  - **Levels.** One compute dispatch per level (A), mip 0 from the depth attachment, then level L to L+1, sized by the sizing bullet; 11 dispatches at 1440p and 4K (calc).
  - **Views per dispatch.** A sampled view of the source (the depth attachment for mip 0, level L of the HZB otherwise) and a storage view of the destination level of the same image. Per-mip views of a real image are an open check (16), carried by W15.16.
  - **Sampler.** Linear filter, reduction mode `MAX` for `Less` and `LessEqual` views and `MIN` for `Greater` and `GreaterEqual` (the view's `depthCompare`, HZB format bullet), clamp to edge, no compare, sampled at level 0 of its view. The engine's sampler description gains a reduction mode (Builder's call where).
  - **Where it samples.** One sample per inner 2 x 2 block, exactly at the shared corner of the four texels (`2x + 1` in source texels, divided by the source size). The spec combines the texels "of the footprint with non-zero weights" (spec, VkSamplerReductionMode, read 2026-12-20), so a nearest filter or a texel-centre coordinate would reduce a single texel and the build would be silently not conservative. The 3-wide footprints at odd edges take the extra samples of C below (2 for a 3 x 2 or 3 x 1 footprint, 4 for a 3 x 3 corner, calc); mip 0's reads past the depth extent clamp to the last texel (sizing bullet). Every level is compared with a CPU reference at an odd extent, as in run (b).
  - **Barriers.** Each level is a resource version; the graph puts a barrier from the storage write of level L to the sampled read of level L in the next dispatch (render graph 4a), 10 at 1440p and 4K (calc).
  - **Device.** `samplerFilterMinmax` and the property `filterMinmaxSingleComponentFormats`; ADR-0015 amendment ruled 2026-12-20 (18.15.0), first user `hzb::build`, in section 13's list. A startup check reads the min/max filter format feature of `R32_SFLOAT` and of the sampled depth format. Run (b) and round b reduced `R32_SFLOAT` only (the device query reported `D32_SFLOAT` min/max-filterable too); the min/max read of the real depth format is first exercised in W15.16.
  - **Test side.** Stays 4-tap (the occlusion test bullet). C's "and in the occlusion test" below no longer applies.
- **Build options (OC13).** Every option reads the depth target, writes the levels of the sizing bullet and reduces with the view's farthest-depth operator.
  - A: one compute dispatch per level, a barrier chain whose round count follows from the known extent (pipeline-kinds (c2), allowed by ruling 13): 11 dispatches at 1440p and 4K (calc).
  - D (Proposal): a two-dispatch tiled build. Round 1: one workgroup of 128 invocations per 64 x 64 depth tile writes levels 0 to 5 of its tile, through workgroup memory and `barrier()`. Round 2: one workgroup of 128 invocations reads level 5 and writes the remaining levels. 128 is Vulkan's minimum for `maxComputeWorkGroupInvocations` and for `maxComputeWorkGroupSize[0]` (from knowledge, not verified), so D needs no new admission limit; a 256-invocation variant is measured in W15.8 (b) and needs an ADR-0015 amendment for both limits only if it is materially faster. **Level hand-off (Proposal).** ASL has no `coherent` access, so an invocation cannot read back image stores of other invocations in the same dispatch: inside a round each level passes to the next through workgroup memory, and image stores are write-only. Round 2 reads level 5 from the image, made visible by the dispatch boundary, and stages level 6 onward in workgroup memory: at most 60 x 33 x 4 B = 7.9 KB at 8K (calc). Staging level 5 itself at 8K would need 120 x 67 x 4 B = 32 KB, above the 16 KB minimum, so round 2 reduces level 5 straight from the image into level 6. The dispatch boundary between the rounds is a graph barrier; no workgroup waits for another and no atomic is used. Rounds: `ceil(levels / 6)`, a count from the known extent, so (c2) under ruling 13; 2 at 1440p, 4K and 8K (calc). Round 2 is also a loop inside one workgroup over a known level count, the other form ruling 13 allows.
  - D-q (Proposal): D with subgroup quad operations for the first reductions inside a workgroup. It needs `VK_SUBGROUP_FEATURE_QUAD_BIT` in `subgroupSupportedOperations` with compute in `subgroupSupportedStages`. OC21's admitted list (basic, vote, ballot, arithmetic) has no quad bit, so D-q extends the admission check (an ADR-0015 amendment and a new owner call, not a flip of OC21) and needs B6's quad operations in ASL. In compute a quad is four consecutive invocation indices, so the build maps invocations to 2 x 2 texel blocks (from knowledge, not verified). One code path (pipeline kinds section 3): the build ships LDS-only or quad-required, never query-and-branch.
  - B: a single-pass downsampler in the style of AMD FidelityFX SPD ("up to 12 mip levels (maximum source texture size is 4096x4096)"; gpuopen.com, read 2026-12-19): D's two rounds in one dispatch. Each workgroup increments an atomic counter after its tile; the last workgroup to arrive builds the remaining levels and resets the counter. The hand-off needs device-scope release before the counter increment, acquire after it, and coherent access to level 5 (W11.5 atomics memory-order item, pipeline-kinds ruling 5; ASL has no coherent access today, accel-lang 12.14 "no consumer"). This hand-off appears to match the independent claims of AMD patent US 11,915,337 B2 as we read them (not lawyers, not a legal opinion; OC13); B is neither shipped nor built without legal review.
  - C (a modifier on A or D, not a build of its own; ruled for the build only, the test side stays 4-tap, 18.15.0): the sampler reduction mode `MAX` or `MIN` (`samplerFilterMinmax`, core 1.2 feature, not required by 1.2 or 1.3: spec, Versions appendix): one sample per 2 x 2 in the build and in the occlusion test; the 3-wide footprints at odd edges need more samples: 2 for a 3 x 2 or 3 x 1 edge footprint, 4 for a 3 x 3 corner (calc). An ADR-0015 amendment, first user `hzb::build`. Its main saving is in the test, where `textureGather` is the core alternative.
  - Tile ownership (D, D-q, B; Proposal). Round 1 runs one workgroup per texel of level 5 (the round's last level; the last level if there are fewer than 6). A workgroup owns the footprint of its level-5 texel under the sizing bullet's rule: an inner workgroup owns exactly a 64 x 64 depth tile; the last workgroup of a row or column owns up to 126 depth texels on that axis (calc), because the absorb rule hands it the odd remainders of every level. So every footprint stays inside one workgroup, no texel has two writers, and the edges are as conservative as A's. 1440p: level 5 is 40 x 22, so round 1 runs 880 workgroups and the bottom row owns 96 depth rows; round 2 reads 40 x 22 and writes levels 6 to 10 (20 x 11, 10 x 5, 5 x 2, 2 x 1, 1 x 1) (calc). 4K: level 5 is 60 x 33, round 1 runs 1980 workgroups, the bottom row owns 112 depth rows; round 2 reads 60 x 33 and writes 30 x 16, 15 x 8, 7 x 4, 3 x 2, 1 x 1 (calc). Two rounds hold up to 12 levels, which is any depth extent below 8192 per axis (8K: 12 levels, round 2 reads 120 x 67) (calc). How an edge workgroup stages its larger footprint in workgroup memory is W15.2's choice.
  - Storage image views per dispatch: A 1; D at most 6; B 12 at 1440p (11 levels plus level 5 again as coherent). Vulkan's minimum `maxPerStageDescriptorStorageImages` is 4 (from knowledge, not verified); the class reports more (not verified), and the admission check gains the limit if it lacks it.
  - *Corrected 2026-12-20: arrays of storage images do not compile today (`ASL0057`, run (b)); the ruled build A needs none (one storage view per dispatch).* ASL today (`Builtin.hpp`, read 2026-12-19) has what A and D need: `workgroup` variables, `barrier()`, `image_store`, storage image arrays (B5) and `sample_lod`, which with a nearest sampler at texel centres reads one texel. It has no `texelFetch`, `textureGather` or subgroup builtin; D-q needs B6's quad operations, B needs the atomics memory-order item and coherent access.
- **Builds per frame.** Two per two-phase view (after phase 1 for phase 2; after phase 2 as next frame's history, so occluders drawn in phase 2 count next frame). One build is the cheaper option: the history then misses phase 2's occluders, which is conservative and only costs phase 2 work next frame. Decided by the build cost from W15.8 run (b). *Superseded by 18.15.0 (W15.2 plan owner round): two builds per frame, with a one-against-two measurement in W15.16.*
- **Binding (Proposal).** *Needs sampled-texture arrays with a runtime index in ASL; until then the binding of "The read in today's ASL" above applies.* The HZB histories of a batch's views are a set-1 array of up to 32 sampled images that the cull pass declares as graph reads; `hzbSlot` indexes it. Set-0 bindless slots were the alternative; they would bring OC7's rename and retire rules for images that change on every resize.
- **Per view kind.** Primary and editor views: two-phase. Shadow views (cascades, local lights): OC20. Reflection views: single phase until a consumer measures otherwise.

### 18.8 Draw records, draw granularity, item reservation and the expansion pass (Proposal; owner calls OC12, OC19)

**Record.** `DrawRecord { u32 instance; u32 section; u32 itemBase; }`, 12 B, array stride 12 under std430 (a struct of scalars, inference from the layout rules). `section` is the absolute index into `GeometrySection`. `itemBase` is `0xFFFFFFFF` in views without a visibility buffer (shadow views reserve no items).

**Command slots (options B and C).** A command slot is keyed `(bin, geometry section, front face)` per (view, phase). An instance's sections can land in different slots: the bin comes from its material slot `materialBase + k` (per instance, 4.5) and the front face from its `mirrored` flag. The host keeps `SlotIndex`, a GPU-readable hash map from `(section, bin)` to a pair of slot ids (normal, flipped), rebuilt when a material binding or the first mirrored instance creates a key (Proposal; the hash is a Builder's call). The slot count per (view, phase) is the number of live keys, known on the host. *Text fix 2026-12-20:* the `bin` of a key is the bin of the looking-up view's kind (`visBin` for primary, editor and reflection views, `shadowBin` for shadow views, 18.9), so the host creates the keys of both bin tables when a material is bound. A lookup miss is a host error: the draw is dropped and counted in the Dev overflow counter, as any failed guard (18.4) (Proposal).

**Granularity (OC12, pending W15.8 run (c)).** Three options:

- **A: one command per drawn (instance, section)**, `instanceCount = 1` (Part 1's default wording). Commands and records sit in per-(view, phase, bin) ranges sized by the per-bin host bound. An instance counts in a bin with the largest section count any of its LODs has in that bin, so no LOD multiplier.
- **B: host-laid-out slot ranges.** The host gives every slot key a record range sized by the number of live instances that can draw into it. The LOD is chosen on the GPU (18.6), so the host must count each instance under the sections of every LOD: the records are LOD-count times the pair bound (96 MB per view at 4 LODs, calc, 18.15). The host recounts on material bind, on a `mirrored` flip and on spawn or despawn. Emit writes `records[rangeBase_slot + j]` with `j = atomicAdd(slotCount[slot], 1)`; `cmd::seal` sets each phase 2 slot's `firstInstance = rangeBase_slot + phase1Count[slot]`; `cmd::compact` writes the non-empty slots of each bin densely.
- **C: count, scan, scatter (recommended).**
  - `cull::instances` and `cull::retest` append each visible (instance, section) to the **pair list** as `{ DrawRecord; u32 slot; u32 rank; }` (20 B). The pair list of a cull batch has one **partition per view** of the batch, laid out by the host and sized by that view's pair bound (OC19); the partition names the view, so a pair needs no view field (Proposal). A view field with one shared cursor needs the same size (the sum of the bounds) and makes the scatter filter by view.
  - **Two atomics per pair, in this order** (contract): first `p = atomicAdd(pairCursor[view], 1)`; only if `p` fits the view's partition, `rank = atomicAdd(slotCount[phase][slot], 1)` and the pair is written at `p`. A dropped pair never counts in a slot, so a slot's `instanceCount` never covers an unwritten record (guard, 18.4).
  - **Emit guards (ruled shape under OC12 = C, text fix 2026-12-20).** This replaces "two atomics" above and completes it:
    1. **Order.** First the pair cursor, `p = atomicAdd(pairCursor[view], 1)`. Only if `p` fits the partition: in views with a visibility buffer, the item reservation, `itemBase = atomicAdd(itemCounter[view], k_s)`, which fits if `itemBase + k_s` does not pass the visible-item list's capacity (section 5: "a draw whose range ends past the list capacity is not drawn"). Only if that fits too: `rank = atomicAdd(slotCount[phase][slot], 1)`, then the pair is written at `p`. Each step runs only if the previous one fit, so a record with an out-of-range `itemBase` never takes a rank.
       *Text fix 2026-12-20, verification (Proposal: the places of the `SlotIndex` lookup and of the big-section append).* The full order is four steps. (0) The `SlotIndex` lookup comes before the pair cursor; a miss takes no `p` and is dropped and counted as above. (1) The pair cursor. (2) The item reservation, in views with a visibility buffer. (3) Only for `k_s > inlineItemLimit`, after the item reservation fit: `b = atomicAdd(bigCursor[view], 1)`, which fits if `b` is below the big-section list's capacity (Expansion below); a failure is treated as a failed item reservation (step 2 of this list). (4) The rank. The inline item entries and the big-section entry at `b` are written only when every step fit. So no drawn section has unwritten item entries, and the big-section list holds only records whose `itemBase + k_s` lies inside the visible-item list. No pass and no atomic is added beyond the big-section append, which Expansion already has.
    2. **A fitting pair that fails later** (its item reservation does not fit) is still written at `p`, with `slot = 0xFFFFFFFF`; `cmd::scatter` skips it and the Dev overflow counter counts it (Proposal). *Text fix 2026-12-20, verification:* a failed big-section append is handled the same way. A marked pair writes no item entries and has no big-section entry, so `cull::expandItems` never sees it. So the range `cmd::scatter` reads has no unwritten entry, and the Dev check of 18.4 compares the slot counts with the written pairs that are not marked.
    3. **One pair cursor per view per frame.** It is not reset between phases (`cull::prepare` resets it once per frame, 18.10). The partition is sized by the view's pair bound, which already covers both phases (one emit per instance and section per view per frame, 18.4), so partition capacity equals record capacity. Phase 2 appends after phase 1's end in the same partition; one allocation serves both phases.
    4. **Scatter range.** `cmd::scan` of a phase records `phaseEnd = min(pairCursor[view], partitionSize)` and writes the scatter arguments over `[phaseStart, phaseEnd)`, with `phaseStart` 0 for phase 1 and phase 1's `phaseEnd` for phase 2. `cmd::scatter` never runs past `partitionSize`, so a view whose cursor passed its partition (an OC19 D cap, or a bound that did not hold) cannot read another view's pairs or write another view's records.
  - `cmd::scan` runs a prefix scan over the slots of the (view, phase). The slot count is known on the host, so the pass has a known size (ruling 13). It writes each slot's first record, the dense non-empty commands of each bin and each bin's counts (18.10). Phase 2's scan starts after phase 1's total, a GPU value it reads. *Text fix 2026-12-20:* the scan is more than one dispatch. ASL has no storage-buffer barrier inside a dispatch, so the spike split it at dispatch boundaries into three passes with shared data in workgroup memory (run (c), [spike results](gpu-driven-spike-results.md)). The dispatch count follows from the slot count, a host value, so ruling 13 holds; W15.15 (Draw generation) fixes and measures the count.
  - `cmd::scatter` writes `records[slotFirst[slot] + rank] = record`, one thread per pair, no atomics.
  - Memory: records sized by the pair bound with no LOD multiplier. No host-laid-out record ranges. The pair list is transient. Under OC11 B, C or D one cull dispatch emits into every view of its batch (for D, every view of one phase mode), so a batch needs the partitions of all its views at once: its pair list is the sum of the batch views' pair bounds. The graph aliases it across phases (phase 1's scatter consumes it before phase 2 culls) and across batches, not across the views of one batch. Example (calc, OC19 A assumptions): 17 MB for the main view's batch; 137 MB for a batch of 20 shadow views (4 cascades of 740 K pairs and 16 local lights of 243 K pairs). *Text fix 2026-12-20 (ruled shape):* phase 2 appends after phase 1's end in the same partition (emit guards above), so the partitions are not re-used between phases, and "aliases it across phases" above no longer applies (aliasing across batches stays) (text fix 2026-12-20, verification); with the main view mixed into the shadow batch (18.3) the batch's pair list is the sum of both, about 154 MB in this example (calc, 17 + 137 MB).
  - Pair-list mitigations (Proposal, measured in W15.8 (i)): 16 B pairs in views without a visibility buffer (no `itemBase`), 110 MB for that batch (calc); a per-project cap on a batch's summed pair bound that splits a shadow batch (cascades 59 MB, local lights 78 MB peak at 20 B, calc), at one more instance read per split; or a count-only cull followed by a second emitting cull, with no pair list, at one more cull pass.
  - Cost: one scan and one scatter pass per (view, phase).
  - **Measurement point (owner, 2026-12-20; OC12 stays C).** Run (c) measured C for one view (320 600 slots: scan 0.099 ms, slot structures 2.6 MB plus commands 6.4 MB). Live slot keys are a scene property, so every view scans all of them. At 21 views plus the main view's phase 2 that is 22 scans, about 2.2 ms per frame at the decision mix (calc, from run (c)), against about 0.14 ms for the whole 21-view mixed cull (measured, spike round b); slot counts, firsts and commands are about 36 B per key, about 11.5 MB per single-phase view and about 250 MB for 21 views (calc, from OC12's table). W15.15 (Draw generation) measures scan cost and slot-structure memory at 21 views with the decision mix before OC12 is re-confirmed; narrowing a view's slot set per view kind (shadow bins collapse variants, 18.9) is the first mitigation to measure there.
- In B and C, each bin is one `drawIndexedIndirectCount` over its non-empty slots, each slot an instanced draw over consecutive records: the W25.1 pattern Part 1 section 5 keeps ("every drawn instance has its own draw record"). B and C issue at most as many commands as A.
- `PrimitiveId` restarts at zero for each instance ("reset to zero between each instance drawn", spec, `PrimitiveId` reference page, read 2026-12-19), so the item mapping of section 5 holds per instance. `InstanceIndex` starts at the `firstInstance` member of the indirect command (spec, `InstanceIndex` reference page, read 2026-12-19), so it names the record.

**Pair bound.** Per view, the number of live (instance, section) pairs it can emit, counting each instance with its largest LOD (one LOD per view, 18.6). How the host computes it per view without readback is OC19.

**Item reservation.** Unchanged from section 5: one atomic add per emitted (instance, section) on the view's item counter, `k_s = ceil(indexCount / 3 / 128)` items; subgroup-aggregated if OC21 = A (*superseded by 18.15.0: OC21 = B, per-thread atomics*). Its place in the atomics order is the emit guard of C above (pair cursor, then items, then slot count).

**Expansion (Proposal; Part 1 Builder's call resolved).** The culling thread writes the `k_s` item entries itself when `k_s <= inlineItemLimit` (8, estimate, measured in W15.2). Larger sections append `{ record }` to a big-section list; `cull::expandItems` runs once after phase 2, one workgroup per entry (indirect dispatch), and writes `k_s` entries with 64 threads. So a 1M-triangle section (7813 items, section 5) is spread over a workgroup, and small sections cost no extra pass. The big-section list's capacity is a host bound: the number of the view's bound pairs whose `k_s` exceeds `inlineItemLimit` (computed with the pair bound, OC19). *Text fix 2026-12-20, verification:* the append and the inline writes sit in the emit-guard order of C above (after the item reservation, before the rank; written only when every step fit), and `cull::expandItems` runs once per view with a visibility buffer and clamps to `min(bigCursor, capacity)` as 18.2 states.

**Item entry bit split.** `ref = section index within the geometry (12 bits) | chunk (20 bits)` as Part 1 proposed: up to 4096 sections per geometry and 2^20 x 128 = 134 M triangles per section (calc). Kept (Builder's call confirmed).

**Visible-item list size and overflow.** Per view with a visibility buffer, a host upper bound per OC19 (today's accepted wording is the sum of `k_s` over all live pairs; OC19 asks whether a per-view coarse bound replaces it). *Superseded by OC19 = D (18.15.0): the size is the per-view coarse bound; overflow is possible under a cap or a failed bound (text fix 2026-12-20, verification).* Example: 1M instances, 2 sections each, 11 items per section (the W15.8 scene of 18.14, sections of 250 to 2 500 triangles): 22 M items, 176 MB per such view under today's wording (calc); with 4 items per section, 8 M items and 64 MB (calc). Over the 2^25 cap at S18 stage 3: dropped draw plus counter and log (OC4). **Sentinel alternative** (recorded for Part 2): a Dev setting draws an over-budget section with a reserved sentinel item id (`0x1FFFFFF`) that resolve shades in a debug colour; Build keeps the dropped draw. Proposal: both, the sentinel as a Dev tool only.

### 18.9 Raster bins (Proposal; owner call OC14)

- **Bin key.** `{ vertex variant, fragment variant, cull mode, front face }` where vertex variant = geometry-effect variant of Q15.2 (materials with tessellation, displacement or other geometry effects get a separate geometry variant before the visibility buffer is written) times Q16.10 tier variant (static, bounded dynamic, skinned, large reading pre-pass positions); fragment variant = opaque (no fragment work beyond the payload write) or masked (alpha test, reads the material's opacity, `discard`); cull mode = back or none (two-sided); front face = normal or flipped for `mirrored` instances (negative determinant, 4.2).
- **Front face and cull mode are dynamic state** (`vkCmdSetFrontFace`, `vkCmdSetCullMode` are "Provided by VK_VERSION_1_3"; with apiVersion 1.3 they need no extra feature, the pipeline lists `VK_DYNAMIC_STATE_CULL_MODE` and `VK_DYNAMIC_STATE_FRONT_FACE`: spec, `vkCmdSetCullMode` reference page, VUID-vkCmdSetCullMode-None-08971, read 2026-12-19). So `mirrored` and two-sided bins share the pipeline of their variant: they are separate count-draws, not separate pipelines.
- **Which bin.** A host table `SlotBins[materialSlot] = { visBin u16, shadowBin u16 }`, written when a material instance is bound. Shadow bins collapse every opaque variant whose vertex stage is position-only into one bin.
- **Order.** Opaque bins draw before masked bins in each phase, so masked fragments meet early depth from the opaque ones.
- **Bin count is a budget.** The budget unit is the **count-draw**: one pipeline has up to 4 (front face x cull mode). The host knows which count-draws have no live slot key in a view and does not record them, at no readback cost. Only count-draws that are live but invisible in a frame cost an empty `drawIndexedIndirectCount` (and a pipeline bind when the pipeline changes). A per-project `rasterBinBudget` in count-draws per view and phase (default from W15.8 run (d); estimate 64; *ruled 512, 18.15.0*) is checked when materials load; over budget, the editor reports which materials create bins, and the game's tools are: merge masked variants into an uber masked variant, merge tier variants by a tier switch in one vertex shader (W16.1's uber-shader analysis), or accept the cost. The engine does not merge on its own.
- **DGC** (OC16): plain indirect per bin unless W15.8 (g) shows otherwise. *Ruled 2026-12-20 (18.15.0): plain indirect; (g) could not measure raster DGC.*
- **Effect drawn until W15.3 (ruled 2026-12-20, 18.15.0).** Until W15.3 builds the visibility buffer and resolve, the raster bins draw today's forward effect.

### 18.10 Commands, the count split and the mesh-task chunk (Proposal)

- Per bin and phase: `drawIndexedIndirectCount(commands, binOffset, counts, countOffset, maxDrawCount = binSlotCapacity, stride 20)`.
- **Count split.** Above `maxDrawIndirectCount` (4294967295 on both reports read, gpu-minimum-spec 3.4) the translator records `n = ceil(binSlotCapacity / M)` calls with `M = maxDrawIndirectCount`. One count value cannot serve them all: call `i` needs `clamp(count - i * M, 0, M)`. So `cmd::scan` (or `cmd::compact` with A or B) writes one count per sub-range, and the translator points call `i` at count `i`. A test forces a small limit to exercise the split.
- **Range check.** The factory checks on the CPU that `offset + maxDrawCount * stride` and every count offset lie inside their buffers. The GPU-written `firstIndex`, `indexCount` and `vertexOffset` come from `GeometrySection`, validated at load against the index and vertex buffer sizes; a Dev check in `cull::instances` asserts `section < sectionCount`.
- **Fill.** `cull::prepare` resets the counters with `fillBuffer` (W15.2's command). The per-slot counts are their own `u32` arrays (one per phase), not the `instanceCount` fields inside the 20 B commands, so one fill zeroes them.
- **Mesh-task indirect.** `drawMeshTasksIndirect[Count]` is added by **W18.6**, the chunk that runs the mesh-shader against vertex-pulling measurement (micropolygon amendment 2026-12-10). W15.8 does not measure it, and W15.2 does not add it. W18.6 also defines the mesh path's record base (18.3).

### 18.11 Vertex fetch on the legacy pool (Proposal; owner call OC15)

- **Options.** A: fixed-function vertex input, as today (stride 52, one binding). B: vertex pulling from the legacy buffers as `u32[]` with a manual decode of `vertex_t` (no feature, no language item). C: pulling with `scalarBlockLayout` (required only from Vulkan 1.4, optional in 1.2 and 1.3: spec, Versions appendix), which needs a new ASL packing value (ASL offers `std140` and `std430` only, asl.md) and an ADR-0015 amendment.
- **Resolve decodes anyway.** W15.3's resolve fetches vertices by triangle (sections 5 and 8), and std430 cannot express `vertex_t` (section 8). So W15.3 needs the `u32[]` decode (or C) whatever OC15 picks. Proposal: W15.3 owns the decode as one shared helper; B's vertex shader would reuse it.
- Pulling on the page pool comes with G4 (W18.10) for clusters ([micropolygon research](../micropolygon/research.md), "vertex pulling first" for the hardware path); the legacy pool is transitional (geometry pool 10.4, retired in G6).
- **Consequence for storage usage** (Part 1 Builder's call resolved): with A, the legacy buffers gain storage usage in W15.3 (resolve fetches by triangle), not in W15.2.

### 18.12 Per-instance camera-relative switch point (ruling 21) (Proposal)

The culling already computes each drawn instance's origin relative to its group's reference cell. The per-instance option of ruling 21 writes it (12 B) beside the draw record so the vertex shader skips the per-vertex built-in. Ruling 21 describes the per-instance origin as rebuilt over frames; writing it each frame from the culling is a refinement of that option, and the default is unchanged. It is a per-project boot setting `cameraRelativeMode { perVertex, perInstance }` (one enum, like large world call 3), default `perVertex`. W15.2 measures both on one scene (vertices per drawn instance from 100 to 100 K, 1M instances); the switch point is the vertex count per instance above which `perInstance` wins (estimate, measured in W15.2). *Text fix 2026-12-20, verification: within the W15.2 split the measurement is chunk W15.19 (its measurement point 5), on the interim cell 0; a re-check with real cells after W15.20 may differ.* A runtime per-draw choice is not proposed: two vertex variants per bin double the bin count.

### 18.13 Subgroups (B6), async hints (Q14.1), feature gates (Proposal)

*Superseded in part by 18.15.0: OC21 = B (per-thread atomics, B6 unused in W15.2, no subgroup admission item), so the first three bullets describe an option not taken; OC13's C modifier is taken for the build, so `samplerFilterMinmax` is enabled in W15.2 (section 13); D-q is not taken. With the mixed batch (round b), shadow-view culling runs in the main view's phase 1 batch; the Q14.1 shadow-culling lane below is the point where round b's ruling is re-checked.*

- **B6 first user: `cull::instances`** (W15.2), if OC21 = A. Subgroup ballot and arithmetic aggregate the atomics of the emit step: one `atomicAdd` per (subgroup, slot), one per (subgroup, view) for OC12 C's pair cursor (taken first, 18.8) and one per (subgroup, view) for item reservation, with subgroup prefix sums giving each thread its offset; foliage (many instances of one section in one node) is the case that needs it.
- **One code path.** "No optional tiers (Q12.2): a feature is required or not used" (pipeline kinds section 3). Vulkan 1.1 guarantees only the basic subgroup operations in compute (from knowledge, not verified), so ballot and arithmetic are not guaranteed. The emit step therefore has exactly one form: subgroup-aggregated with the operations required in the admission check (OC21 = A, an ADR-0015 amendment and a new owner call, not a flip), or per-thread atomics with B6 unused (OC21 = B). A query-and-branch form is not proposed.
- **Required operations if OC21 = A** (stage: compute only): `VK_SUBGROUP_FEATURE_BASIC_BIT`, `_VOTE_BIT`, `_BALLOT_BIT`, `_ARITHMETIC_BIT` in `subgroupSupportedOperations`, and `VK_SHADER_STAGE_COMPUTE_BIT` in `subgroupSupportedStages`. `shaderMaximalReconvergence` (B6's row names maximal reconvergence) is enabled only if W11.5's B6 reconvergence rule needs it, with `cull::instances` as its first user; `subgroupSizeControl` is not needed.
- **Async hints.** No lanes exist (render graph 9.3; [queue lanes](queue-lanes-host-access-design.md) not built). The first `hzb::build` sits between phase 1 raster and phase 2 cull, on the critical path, so another queue would only add a hand-off. Only the history build (after phase 2) gets the compute-lane hint. Culling passes read scene tables and stay on the graphics lane until per-queue retire tags exist (Part 1 12.2 lane rule). Shadow-view culling of the next frame is the Q14.1 candidate after that.
- **Feature gates (pipeline-kinds ruling 24).** W15.2 enables nothing beyond Part 1's list unless an owner call here picks it: `samplerFilterMinmax` only with OC13's C modifier (first user `hzb::build`); the subgroup quad bit only with OC13 = D-q (first user `hzb::build`); `scalarBlockLayout` only with OC15 = C; the subgroup operations of OC21 = A (first user `cull::instances`).

### 18.14 Spike candidates for W15.8 (Proposal)

Harness: standalone Vulkan, optimized build only (never Debug), RX 9070 XT (RDNA4), timestamps around each pass, median of 200 frames after 50 warm-up frames. Synthetic scene: instances in static blocks of 256 plus a dynamic pool, 2 sections per geometry, 1 000 distinct geometries of 500 to 5 000 triangles, about 30 % of instances in the frustum and half of those occluded by a wall of large occluders. Not measurable here: RTX 4070 and Ada, the RDNA3 floor, DGC execution-set switches (ruling 18). Single-pipeline DGC sequences are measurable on the RX 9070 XT, since the extension is present and a sequence without an execution set needs no pipeline-binding stages (from knowledge, not verified; the harness checks it first). Every call decided on these numbers stays "for now" with the re-measure point W15.2 on the baseline GPU. Each run feeds one call (or W15.7, W15.5).

| Run | Candidates | Metric | Feeds | Parameters |
|---|---|---|---|---|
| (a) flat instance cull | per-instance cull over direct nodes, with `noBlockCull` dynamic blocks | ms per frame for `cull::nodes` plus `cull::instances` | W15.7 (need and shape of the hierarchy); OC3 starting point | 100 K and 1M instances; 0, 10 and 50 % moving share |
| (a2) multi-view batching | OC11 A (per-view chain), B (flat batch), C (hierarchical batch with mask narrowing and the overlap rule), D (flattened (node, view)) | ms of `cull::nodes` plus `cull::instances` per batch; per view: nodes tested and instances read (atomic counters in the harness); MB read; pair-list peak | OC11; W15.7 | the scene of OC11 (900 K static in blocks of 256 and 32, 64 cells, 100 K `noBlockCull` dynamic); view sets: 1 main; main plus 4 overlapping cascades; plus 16 disjoint spot lights (1024²), once at OC19's 2 % reach and once at 25 m range; plus 32 views; C also with random grouping and with the main view in the shadow batch |
| (b) HZB | OC13 A, D (LDS only, 128 invocations; a 256-invocation variant as a measured alternative), D-q (quad operations); the C modifier on the faster of A and D; one or two builds. B is not built (OC13) | ms per build and per round; D-q's speedup over D per build; for D, the gap between round 1's end and round 2's start timestamps (the bound on what B could save, inference); ms of phase 2 (`cull::retest` plus its raster); every level equal to a CPU reference (exact compare) | OC13 | 1440p and 4K depth; one odd extent (1917 x 1077) for the edge check |
| (c) granularity | OC12 A (`instanceCount = 1`), B (host slot ranges), C (count, scan, scatter) | ms of emit, seal/compact or scan/scatter and raster; command processor time with an empty fragment shader; memory per view | OC12 | 1M drawn instances; 1, 10 and 1 000 instances per section; the decision mix (10 % of instances on unique sections, 60 % on sections shared by 10, 30 % foliage at 1 000 per section) |
| (d) empty bins | N count-draws, mostly empty | ms per empty `drawIndexedIndirectCount` plus pipeline bind | OC14 `rasterBinBudget` default | N = 8, 32, 128, 512; 1 to 3 non-empty |
| (e) vertex fetch | OC15 A against B (C only if the owner keeps it) | ms of the visibility raster | OC15 | 52 B vertices, 10 M and 100 M drawn triangles |
| (f) optional | visibility-buffer overhead at low density | ms against a forward reference | W15.5 | 1440p, 2 to 50 triangles per mesh |
| (g) DGC and flattened dispatch | raster bins: plain `drawIndexedIndirectCount` against single-pipeline DGC sequences, each with and without explicit preprocess; shading bins: per-bin indirect dispatch against one flattened indirect dispatch (pipeline kinds (b2)) | ms per bin set; ms of preprocess and whether it overlaps | OC16 | run (c) decision mix; 8, 32 and 128 bins |
| (h) shadow views without occlusion | OC20 A without and with per-class `shadowMaxDistance`; B (previous-frame shadow HZB) if the run (b) code covers it | ms of shadow cull plus raster | OC20 | 1M instances; 4 cascades of 2048² and, reported separately, 16 local-light shadow views of 1024²; classes foliage 50 m, props 150 m, buildings unlimited |
| (i) size bound | OC19 A (coarse bound) against C (exact) and the actual visible count | bound divided by visible pairs and items; MB per view | OC19 | 1M instances, 10 % dynamic; 1, 6 and 21 views (main, 4 cascades, 1 or 16 local lights) |
| (j) emit aggregation | OC21 A (subgroup ballot and arithmetic) against B (per-thread atomics) | ms of the emit step | OC21 | 1M instances; 1 and 1 000 instances per section |

Decision rules (thresholds are estimates for the owner to confirm). *Superseded for new measurements by the measurement rule of 2026-12-20 (20.13.0 item 11, 20.10): no fixed percentage or ms bar; the bars below are kept as the former bars the W15.8 round applied (threshold audit, 18.15.0).*

- OC11 takes C if it is faster than A and B on the 21-view set and not slower than A by more than 10 % on any set; B replaces C if the cell level saves less than 0.1 ms on the 21-view set with blocks of 32. Otherwise OC11 takes the fastest of A, B and D on the 21-view set; D replaces C only if it is faster than C by more than 10 %. The phase-mode key stays unless mixing saves more than 0.1 ms.
- OC12 is decided on the decision mix: C unless A is faster by more than 10 % in emit plus compaction plus raster command time, and A's memory fits under OC19; B only if C's scatter costs more than 10 % and B's LOD-count memory fits under OC19.
- OC13 takes D unless A is as fast or faster; D-q only if it saves more than 0.1 ms per build at 4K over D (it needs an amendment); the C modifier only if it saves more than 0.1 ms per frame at 4K (builds plus tests). If D's gap between rounds exceeds 0.1 ms at 4K, the owner decides whether a legal review of B is worth it; otherwise B stays closed.
- OC14's default budget is the count-draw count whose empty cost stays under 0.1 ms per view and phase.
- OC15 stays A unless B is faster by more than 10 %.
- OC16 keeps plain indirect for raster bins unless single-pipeline DGC is faster by more than 10 % of the bin set's time; uses explicit preprocess only if it removes more than 0.1 ms from the critical path; flattens the shading dispatch if it is faster by more than 10 %.
- OC19's defaults: the cap values come from (i); A is confirmed if its bound stays within 3x the visible count for the main view.
- OC20: if A with classes costs more than 2 ms for 4 cascades, W19.1 must design B or C before CSM moves onto this culling. The same 2 ms rule applies to the 16 local-light views; above it, the shadow technique that owns local-light shadows (W19.1 or W19.3) must design B or C before they move onto this culling.
- OC21 takes A if aggregation saves more than 0.1 ms per view at 1 000 instances per section.

### 18.15 Owner calls (Part 2)

Each call: what, options, comparison, recommendation, why. Calls marked "pending W15.8" are provisional until the run named. Memory figures use one scene (calc): 1M instances, 2 sections each, 4 LODs with the same section count, 12 B records, 8 B item entries, 11 items per section.

#### 18.15.0 Rulings (2026-12-19)

Owner rulings, recorded in three rounds. "For now" means provisional: W15.8 or new need can reopen it. Call text below unchanged.

*Text fix 2026-12-20, verification:* there are five blocks below (2026-12-19, the W15.8 round, spike round b, the W15.2 plan round, the re-measurement round of 2026-12-26). The current state is the last block that names a call: OC11 = B (flat batch) with the main view mixed into the shadow batch; OC12 = C; OC13 = A plus the C modifier on the build; OC14 = A (512); OC15 = A; OC16 plain indirect; OC17 = D; OC18 = A; OC19 = D with A; OC20 = A; OC21 = B. The numbered list of 2026-12-19 is kept as the record of the first round.

1. **OC11 = C, for now (2026-12-19).** Hierarchical batch with per-level view-mask narrowing and the host overlap rule, as recommended; stays subject to its W15.8 run (a2).
2. **OC12 = C, for now (2026-12-19).** Count, scan, scatter, as recommended; stays subject to its W15.8 run (c).
3. **OC13 = D, for now (2026-12-19).** Two-dispatch tiled build, LDS only, two builds per frame, as recommended; stays subject to its W15.8 run (b). Owner input: (b) must measure D-q (D with subgroup quad operations) for its speedup over D; D-q's ADR-0015 amendment is decided on that number.
4. **OC14 = A (2026-12-19).** Exact bins; the default budget comes from W15.8 (d).
5. **OC15 = A (2026-12-19).** Owner input: legacy fixed-function fetch is a temporary bridge; the engine moves fully to page-pool vertex pulling (G4, W18.10) later (see 18.17).
6. **OC16 = A, for now (2026-12-19).** As recommended (B where W15.8 (g) shows the gain); stays subject to its W15.8 run (g). DGC added to the glossary.
7. **OC17 = D (2026-12-19).** Per-mesh `GeometryCullClass`, so each geometry has its own distance and size policy.
8. **OC18 = A (2026-12-19).** Owner input: the bound is computed where value-range analysis proves the range, including graph-authored material inputs clamped with min/max; an author declaration is required only where the range is unprovable (runtime overrides). See 18.5.
9. **OC19 = D, for now (2026-12-19).** Cap defaults from W15.8 (i). Owner note: per-view filtering of entities by bounds is needed for performance anyway; local lights have cones or limited range; revisit when many-light shadow systems and GI or secondary bounces arrive.
10. **OC20 = A (2026-12-19).** W15.2 policy; the W19.1 obligation stays pending W15.8 (h).
11. **OC21 = A, for now (2026-12-19).** As recommended; stays subject to its W15.8 run (j).

**W15.8 owner round (2026-12-20)**, on the [spike results](gpu-driven-spike-results.md); all "for now", re-measured on the baseline GPU in W15.2:

- OC11 = B (flat batch, leaves as roots), by the 18.14 rule.
- OC12 = C, the rule read on totals (B 2.2 % faster, under the 10 % bar); measure again once LODs exist.
- OC13 = A, without the minmax (C) modifier; B (SPD) stays closed. (C is taken for the build in the spike round b, below.)
- OC14 `rasterBinBudget` default = 512.
- OC15 stays A, by the rule (pulling at most 2 % faster).
- OC16: plain indirect for raster bins (DGC unmeasurable: enabling the DGC feature stops ordinary draws on driver 26.12.1, treated as a driver bug), per-bin shading dispatch (flattened 4 to 18 % slower; *replaced 2026-12-26: these times were invalid, see the re-measurement round below*). *Text fix 2026-12-20:* this is option A in its outcome, not D; the harness could not run single-pipeline sequences, which was D's condition, so the raster DGC measurement did not happen. Pipeline kinds 7.1 (flattened dispatch, answered by (g)'s shading bins) and 8.3 (explicit preprocess, not measured) are not re-pointed; the W12.5 row carries the note that the measurement waits for a driver that draws correctly with the feature enabled.
- OC19 = A confirmed (main view 2.04x the visible count); caps sized from run (i).
- OC20: by the rule, W19.1 designs B or C before CSM moves onto this culling. Re-check both cascades and local lights, with LODs and with B and C against A, once those exist.
- OC21 = B (per-thread atomics); no ADR-0015 amendment.
- Run (f) is W15.5 input only.

**Spike round b owner round (2026-12-20)**, on the [round b results](gpu-driven-spike-results.md#spike-round-b-2026-12-20); both "for now":

- **Phase-mode key (OC11, 18.3, 18.14).** The main view is mixed into the shadow batch: mixed won 9 of 9 repeats beyond the spread on all 7 view sets (14.7 to 35.7 %, including 4M and main far 100 m); pair-list peak +2.6 MB at 1M and +9.2 MB at 4M; data read about 40 % lower. *Corrected 2026-12-20 (design review):* the +2.6 and +9.2 MB are the peak of visible pairs (measured), not the allocation; the pair list grows by the whole main partition, about 17 to 20 MB at 1M and about four times that at 4M (calc, 18.3); the read falls by about 40 % at the 558 m far plane and by 22.1 % at 100 m (measured); the harness had no raster between the phases and built the HZB once. The ruling is unchanged. Re-check once the real frame graph runs a separate shadow-culling lane (critical-path cost not measurable on one queue). Upper bound, because the dynamic pool is flat in the harness. The OC11 = B ruling itself is not changed.
- **OC13 C modifier (min/max sampler).** Taken for the HZB build: faster in 26 of 27 repeats, about 15 to 17 % within matching clock states (0.007 to 0.016 ms per frame); the strict spread rule fails only because the GPU ran in two clock states (for example the 1440p usual build 0.061 against 0.079 ms), so this call compares runs within the same clock state (*replaced for the build 2026-12-26: confirmed by the strict rule, see the re-measurement round below*). The test side stays 4-tap (min/max test gained 1.1 % at 1440p and 0.8 % at 4K, not shown faster). Open check: the device needs `samplerFilterMinmax`; whether the ADR-0015 minimum spec guarantees it is not checked, so the ADR-0015 amendment is not claimed here. *Updated 2026-12-20: ADR-0015 does not guarantee it; the amendment is ruled in the W15.2 plan owner round below.* Evidence notes (design review): the per-clock-state values behind "15 to 17 %" are not tabulated (the results give one example), and the strict rule shows "-" in all three rows; round b's exactness check of the min/max read is trivial on a flat wall, and the build's exactness on varied depth and an odd extent comes from run (b).

**Threshold audit (2026-12-20).** A read-only audit of the 24 fixed-percentage or fixed-ms bars of 18.14 and 20.10 against the per-repeat raw data, by the new measurement rule (wins in all 3 repeats by more than the repeat spread, see 20.10). Items that would flip: (1) phase-mode key (OC11, 18.3): mixing the main view into the shadow batch saved 0.040 ms against a 0.1 ms bar; it needs a re-measure on B with two phases. (2) OC21 A (aggregation): stays B; the gain (0.078 ms on sorted input) does not survive into the frame total (*text fix 2026-12-20: at the decision mix; at 1 000 instances per section the total moves from 6.28 to 6.19 ms, run (c). B also follows from 18.14's (j) rule, 0.1 ms at 1 000 per section, which the results page says is missing*). (3) OC13 C modifier (min/max sampler at 4K): one repeat showed 2.1 %; re-measure with more repeats. (4) OC12 B: depends on how the bar is read (totals: B 2.2 % faster; scan plus scatter against compaction: B 31 % faster). The rulings are not flipped. A spike round re-measures (1) and (3). OC1 to OC10 were not audited. 3 repeats on one GPU (RX 9070 XT) are not statistically strong.

**Outcome of the re-measure (spike round b, 2026-12-20, 9 repeats, [results](gpu-driven-spike-results.md#spike-round-b-2026-12-20)).** Item 1 (phase-mode key): mixing wins 9 of 9 repeats beyond the spread on all 7 view sets (14.7 to 35.7 %); ruled below. Item 3 (OC13 C modifier): the build is faster in 26 of 27 paired repeats, about 15 to 17 % within matching clock states (0.007 to 0.016 ms per frame); the strict spread rule fails only because the GPU ran in two clock states, so the call compares within the same clock state; the test side gained 1.1 % at 1440p and 0.8 % at 4K and is not shown faster. Items 2 and 4 were not re-measured. Still 1 GPU (RX 9070 XT).

**W15.2 plan owner round (2026-12-20)**, on an independent review of Part 2 (9 major, 8 minor findings, no blocker) and the W15.2 plan's owner calls:

- **Part 2 accepted** with the text fixes of the independent review (marked "text fix 2026-12-20" or "ruled shape" in 18.2 to 18.15). No ruling changed. W15.4 is done.
- **OC12 stays C**, with a measurement point: W15.15 measures scan cost and slot-structure memory at 21 views with the decision mix (calc figures in 18.8). *(Text fix 2026-12-20, verification: the W15.15 row and its chunk plan carry it, at 1 and 21 views.)*
- **HZB builds per frame: two**, under OC13 = A plus C, with a one-against-two measurement in W15.16.
- **ADR-0015 is amended** with `samplerFilterMinmax` and `filterMinmaxSingleComponentFormats`. The ADR text changes with the chunk that builds `hzb::build` (W15.16, first user). The owner checked vulkan.gpuinfo.org: supported on llvmpipe; W15.16 confirms it on the pinned CI build first. Evidence in section 16, Part 2.
- **OC20.** Production shadow passes stay on the legacy path until W19.2. W15.2 builds, tests and measures shadow views and the mixed batch with synthetic shadow views.
- **Interim large world.** W15.2 starts on an interim: the large-world record layout fed today's float translation with cell 0 (18.3); the amendment of W07.2's step order is accepted. Only the large-world wiring chunk (W15.20) waits for W07.2.
- **Timing.** A Dev-only GPU timestamp query is taken from W26.4's scope into W15.2.
- **Admission.** The full ADR-0015 admission check gets its own work row.
- **Hardware.** Measurements run on the owner's RX 9070 XT only. Re-measures on other GPUs wait for a distributable measurement setup and gate nothing.
- **Raster bins** draw today's forward effect until W15.3.
- **Split.** W15.2 is split into chunks W11.9 and W15.10 to W15.22 (rows in [work](work.md)).
- **After the whole-design verification (owner, 2026-12-20).** `maxPerStageDescriptorStorageBuffers` and `maxDescriptorSetStorageBuffers` join the ADR-0015 list (section 13), first user W15.10; the required value is the largest set-1 storage-buffer count of any W15.2 pass, and the ADR text changes with W15.10. The admission check row W15.23 is an execute chunk after W15.0. The texel read with an explicit level stays a proposed W11.5 item (B11, chunk W11.10) that gates no chunk.

**Re-measurement owner round (2026-12-26)**, on the [re-measurement](gpu-driven-spike-results.md#re-measurement-with-optimized-shaders-2026-12-26) with optimized shaders, a pinned clock and 7 repeats (one GPU, RX 9070 XT):

- **OC13 = A plus the C modifier on the build: confirmed.** It beats every tiled D variant, rewritten ones included, in 7 of 7 repeats beyond the spread at 1917 x 1077, 1440p and 4K; the best D needs 9 to 32 % more time. The shader of 18.7 (one sample per inner 2 x 2 block, extra samples only at odd edges) is about 1 % faster than the spike's first A + C shader.
- **OC16, shading bins: one indirect dispatch per bin stays, for now.** Per-bin wins at 8 bins. At 32 and 128 bins a flattened dispatch with a ready group-to-bin table is faster, but through a fixed jump of about 16 microseconds per frame of unknown cause, and the cost of building the table was not measured. W15.3 times both again with the real shading pass, table build included. Raster bins are not touched (plain indirect).

#### OC11. Multi-view batching and per-view eligibility (pending W15.8 run (a2)) (Decided C, 2026-12-19)

*Current ruling: B (flat batch), for now, with the main view mixed into the shadow batch; see [18.15.0](#18150-rulings-2026-12-19) and the ruled shape in 18.3. The option text below is unchanged.*

- **What**: how the culling serves many views (main, cascades, local-light shadows, reflections) in one graph: which nodes and instances each view tests, where a view rejects a node before any instance is read, how views are grouped, and how this meets W15.7's levels (18.3, 18.4).
- **Options**: A: one chain per view: the walk of 18.3 (cell nodes, W15.7 levels, leaves, instances) run per view. B: flat batch: every leaf tested against every batch view, instances of leaves with a mask read once per batch; no level above the leaves. C: hierarchical batch: the walk of 18.3 per batch with mask narrowing at each level, batches formed by the host's overlap rule (18.3). D: A flattened: each level one dispatch over the (node, view) pairs of all views of one phase mode.

One scene for every row (calc): the 18.15 scene with 900 K static instances in 3 516 blocks of 256 in 64 loaded cells (55 blocks each) and 100 K dynamic instances in 391 `noBlockCull` blocks (W15.2). Views: main (two-phase, its own batch); 4 cascades and 16 spot lights of 1024² (one shadow batch of 20). Assumed reach (estimate, measured in W15.8 (a2)): main 26 cells, 36 % of blocks; a cascade 22 cells, 30 %, the 4 together 60 %; a spot light 2 cells, 84 blocks (OC19's 2 % plus block granularity), the lights disjoint from each other and inside the cascades' union. An instance read is 96 B; 640 GB/s (from knowledge, not verified).

| | A: per-view chain | B: flat batch | C: hierarchical batch | D: flattened (node, view) |
|---|---|---|---|---|
| Eligibility per view | own walk: cells, then blocks of passed cells | all leaves; no cell level | as A, mask narrowed per level | as A |
| Dynamic instances in W15.2 (all options) | every dynamic instance is eligible for every view of a batch (or every view, under A): the dynamic pool is `noBlockCull`, so there is no node-level rejection for it until W15.7's levels exist | as A | as A | as A |
| Nodes tested: main / cascade / spot (calc) | 1 494 / 1 274 / 174 | 3 516 each | as A | as A |
| Node tests per frame (calc) | 9.4 K | 74 K; 590 K with blocks of 32 | 9.4 K | 9.4 K |
| Instances read: main / cascade / spot (calc) | 424 K / 370 K / 122 K, each with all 100 K dynamic | per batch: main 424 K; all 20 shadow views 640 K | as B | as A |
| Instance reads per frame (calc) | 3.85 M, 370 MB, 0.58 ms of bandwidth; 1.94 M with W15.7 levels | 1.06 M, 102 MB, 0.16 ms; 0.96 M with W15.7 | as B | as A |
| Conversions (built-in) | per instance read | per batch read | as B | as A |
| Dispatches per frame (calc) | 63 (21 views x 3 levels) | 4 | 6, plus W15.7's levels per batch | 6 |
| A small view disjoint from the rest | its own small walk | 3 516 leaf tests; its own instances read in the batch | as A for tests; its own instances read in the batch | as A |
| Pair-list peak (18.8) | the largest view, 17 MB (views run one after another) | the batch sum, 137 MB for 20 shadow views; the cap of 18.8 splits | as B | as B |
| Node work lists, 8 B entries (calc) | 31 KB per view, aliased across views | 31 KB per batch | 32 KB per batch | 635 KB for the shadow batch |
| Meets W15.7 | its walk runs per view | its inner levels go unused, or it walks per view itself | its levels take and return `{ node, viewMask }` (obligations, 18.4) | its levels run over (node, view) pairs |
| Complexity | lowest | mask loop | mask loop, cell nodes, host overlap rule | pair decode per level |
| W15.8 (a2) measures | ms; nodes tested and instances read per view | as A | as A, plus the overlap rule against random grouping | as A |

- **Recommendation**: C, pending W15.8 (a2). It is the best I know for views of one graph.
- **Why**: C rejects per view at the cell and block levels before any instance is read: a spot light tests 174 nodes and its bit is dropped in 62 of 64 cells, so none of those cells' blocks or instances is touched for it; the main view and the cascades narrow the same way (calc, reach estimated). W15.7 meets the mask the same way: its inner levels take `{ node, viewMask }` and return narrowed leaves (obligations, 18.4), so dynamic instances gain the same per-view rejection once W15.7 lands; until then every dynamic instance is eligible for every view of its batch. Each view kind tests its own volume (frustum, ortho box, range sphere then frustum; table in 18.3), so the shared walk needs nothing view-specific. Second, reads: one read and one conversion per batch, 102 MB against A's 370 MB here (92 MB against 186 MB with W15.7, calc). B reads the same instances in this scene, but it tests every leaf for every view, which grows with leaves times views (590 K tests with blocks of 32, more with W15.7's fine leaves) and leaves W15.7's inner levels unused. A's real advantage is memory: its pair-list peak is one view's, not the batch's; the cap of 18.8 buys that back by splitting the batch at one more read of the overlap. Unverified: the reach fractions; how much of A's repeated reads the 64 MB last-level cache absorbs (from knowledge, not verified); the cost of 20 view tests per dynamic instance while the dynamic pool is `noBlockCull`.

#### OC12. Draw granularity (pending W15.8 run (c)) (Decided C, 2026-12-19)

*Current ruling: C, for now, after run (c), with a 21-view measurement point in W15.15; see [18.15.0](#18150-rulings-2026-12-19) and 18.8.*

- **What**: whether each drawn (instance, section) is its own indirect command or instances of one slot share a command, and how the records are laid out (18.8).
- **Options**: A: one command per drawn instance-section, `instanceCount = 1`, per-bin ranges. B: host-laid-out record ranges per slot key, `cmd::seal` and `cmd::compact`. C: count, scan, scatter: a pair list, `cmd::scan` over the known slot count, `cmd::scatter`.

One scene for every row (calc): one two-phase view of the 18.15 scene (2 M pairs, 4 LODs, exact bound) with the decision mix of 18.14 run (c) for how instances share sections (about 320 K distinct drawn sections).

| | A | B | C |
|---|---|---|---|
| Commands (calc) | about 2 M | about 320 K, non-empty slots only | about 320 K, non-empty slots only |
| Live slot keys per view (calc) | none | about 320 K for the drawn LOD, up to about 1.3 M with all 4 LODs (the GPU picks the LOD, so the host keys every LOD's sections); more where one section is in several bins (the bin follows each instance's material) | as B |
| Slot structures per two-phase view (calc) | none | counts and firsts 16 B per key, commands 2 x 20 B per key: 18 MB at 320 K keys, 72 MB at 1.3 M | as B |
| Records and commands per two-phase view (calc) | records once, 2 M x 12 B = 24 MB (phase 2 after phase 1's total, as C); commands per phase, because a count-draw's buffer offset is recorded on the host: 2 x 2 M x 20 B = 80 MB; 104 MB | records with the LOD multiplier: 4 x 2 M x 12 B = 96 MB | records 2 M x 12 B = 24 MB |
| Transient memory (calc) | none | none | pair list 2 M x 20 B = 40 MB per view of the batch, aliased across phases and batches, not across the views of a batch (18.8) (*not across phases under the ruled emit guards, 18.8; text fix 2026-12-20, verification*) |
| Host work | per-bin counts on change | per slot key and LOD: recount on material bind, `mirrored` flip, spawn, despawn; prefix sum | the live slot keys only |
| Fits OC19's coarse bound | needs per-bin bounds per view | needs per-slot bounds per view | one bound per view |
| Extra passes | none | `cmd::seal`, `cmd::compact` | `cmd::scan` (includes compaction), `cmd::scatter` |
| Atomics per emitted pair | one (bin counter) | one (slot counter) | two (pair cursor first, then slot counter; 18.8) |
| Failure mode of a wrong host count | dropped draw (guard) | dropped draw (guard); exact host bookkeeping needed | none on the layout (GPU-exact) |
| Record order | arbitrary | grouped per slot | grouped per slot |
| Worst case (all sections unique) | as now | command count of A | command count of A, plus scan and scatter |

- **Recommendation**: C, pending W15.8 (c) on the decision mix (rule in 18.14).
- **Why**: the argument for C is the command count: about 320 K commands against A's 2 M at the decision mix, and the count does not grow with instance density. C keeps B's command count at a quarter of B's record memory with 4 LODs and without B's host bookkeeping, whose errors drop draws. Its cost is one scan and one scatter per (view, phase), a measured number. Memory is not C's argument: per two-phase view C holds 42 to 96 MB persistent against A's 104 MB, and its one-view peak with the pair list is 82 to 136 MB (calc); with many views a batch adds the sum of its views' pair lists (18.8). Slot structures follow live keys, not visible sections; capping each bin's command capacity at the smaller of its keys and its pair bound (Proposal) is the first mitigation, and run (c) measures memory per view. A wins if 2 M commands cost less than C's extra passes on RDNA4.

#### OC13. HZB build (pending W15.8 run (b)) (Decided D, 2026-12-19)

*Current ruling: A (per-level chain) with the C modifier on the build only, two builds per frame, B closed, for now; see [18.15.0](#18150-rulings-2026-12-19) and the ruled build in 18.7.*

- **What**: how the HZB of a two-phase view is built (18.7, "Build options") and how often. Shadow views are OC20. Owner input (2026-12-19): AMD FidelityFX SPD as faster than a per-level chain. Every option uses 18.7's sizing and edge rule; no AMD code is copied in any option (the build is ASL, written by us).
- **Options**:
  - A: per-level chain (c2), one dispatch per level, no workgroup memory, no new feature.
  - D (Proposal): two-dispatch tiled build. Round 1 writes levels 0 to 5 per 64 x 64 depth tile through workgroup memory and `barrier()`; round 2, one workgroup, writes the rest. The dispatch boundary is the only cross-workgroup sync. Published builds that also avoid SPD's hand-off are multi-dispatch without a hand-off (Tavrin wgpu-depth-pyramid, 4 dispatches of at most 4 levels each; nepheline PR 59, 2 dispatches; both read 2026-12-19); neither uses D's 6 + 5 split.
  - D-q (Proposal): D with subgroup quad operations for the first reductions. Needs the quad bit in the admission check (an ADR-0015 amendment beyond OC21's list; shuffle and clustered operations are not admitted either) and B6's quad operations in ASL.
  - B: SPD-style single pass: D's two rounds in one dispatch, joined by an atomic counter and a last-workgroup hand-off. It appears to match the independent claims of AMD patent US 11,915,337 B2 as we read them (not lawyers; below); not built or shipped without legal review.
  - C, a modifier on A or D (not a build of its own): sampler reduction `MIN` or `MAX` for the build reads and the occlusion test; ADR-0015 amendment for `samplerFilterMinmax`.
  - Each build option with one or two builds per frame (18.7, "Builds per frame").

| | A | D | D-q | B (SPD style) |
|---|---|---|---|---|
| Dispatches per build, 1440p and 4K | 11 (calc) | 2 (calc) | 2 | 1 |
| Graph barriers inside a build | 10 | 1 | 1 | 0 |
| Memory traffic per build at 1440p, 4 B depth, caches not counted | about 19.7 MB read, 4.9 MB written (calc) | about 14.8 MB read, 4.9 MB written (calc) | as D | as D |
| Workgroup memory | none | 4 KB for an inner tile's level 0 (32 x 32 x 4 B); an edge workgroup owns up to 63 x 63 level-0 texels, 15.9 KB if staged at once (calc). Vulkan's minimum `maxComputeSharedMemorySize` is 16 KB (from knowledge, not verified), so the edge staging is W15.2's choice | as D | as D |
| Device feature or language item | none | none (ASL has `workgroup`, `barrier()`, `image_store`, storage image arrays) | quad bit in `subgroupSupportedOperations`, compute stage: ADR-0015 amendment; B6 quad operations in ASL | W11.5 atomics memory order (pipeline-kinds ruling 5); coherent access (Vulkan memory model, not in ASL: accel-lang 12.14); a counter buffer cleared once |
| Cross-workgroup memory model | dispatch boundary (graph barrier) | dispatch boundary | dispatch boundary | device-scope release before the counter increment, acquire after it, coherent reads of other workgroups' level 5 |
| Ruling 13 | (c2), round count from the known extent | (c2) with 2 rounds, `ceil(levels / 6)`; round 2 is a loop inside one workgroup | as D | no chain; the hand-off waits for nothing, so no forward-progress question (inference) |
| Conservative edges (18.7 rule) | per texel: clamp at mip 0, 3-wide footprint at odd edges | tile ownership: the last workgroup of a row or column owns the remainders | as D | as D; SPD's own edge code returns zero past the edge and drops odd rows (not conservative), so not reused |
| Patent screening (not a legal opinion) | textbook: the patent names one pass per level as the conventional approach | outside independent claims 1, 8 and 15 as read: no completion count, no last active thread group; round 2 is its own dispatch (whether a broad reading of "indication" covers a dispatch boundary is an open question) | as D (LDS and wavefront reductions appear only in dependent claims 7, 12 and 19) | US 11,915,337 B2 (AMD; priority 2020-03-13, granted 2024-02-27, adjusted expiry 2041-04-05: Google Patents status, not verified, depends on maintenance fees; the foreign family was not searched): appears to match the independent claims as we read them (not lawyers) |
| Licence screening | own code | own code | own code | own code; if SPD code were read or adapted: the FidelityFX SDK's `docs/license.md` (read 2026-12-19) lists `ffx_spd.h` as MIT only under `Kits\Cauldron2\framework\shaders\fidelityfx\spd\` and the FSR3 frame generation and upscaler include paths; every file not on the list falls under AMD's default licence (binary-only redistribution, no reverse engineering). A reference reading uses only those listed files or the older standalone GPUOpen-Effects/FidelityFX-SPD repository (MIT per the research note, not re-read). Neither licence grants patents |
| Build cost | W15.8 (b) | W15.8 (b) | W15.8 (b) | not measured; W15.8 (b) bounds its saving over D |
| Async | history build only (18.13) | as A | as A | as A |

C applies to A or D and has no column of its own; see 18.7 "Build options".

- **Only published numbers (not our GPU, not SPD code)**: Tavrin's wgpu-depth-pyramid (WGSL, RTX 4080 Laptop, Vulkan, clocks locked at 1500 MHz, synthetic `R32Float`, max reduction): a 4-dispatch fused build against one pass per level, 74 against 161 us at 1440p and 266 against 368 us at 4K (read 2026-12-19). About 0.1 ms saved per build at both sizes; the ratio rises from 0.46 to 0.72 with resolution. Nepheline PR 59 (RTX 3060 Ti, 4K Bistro): 2 dispatches instead of one per level took its second pyramid from 134 to 109 us; the first did not change, bound by the bandwidth of the first level (read 2026-12-19). Both compare a multi-dispatch build without a hand-off against one pass per level, not D's 6 + 5 split. No published number for B against a multi-dispatch build was found.
- **Recommendation**: D (LDS only) with two builds, pending W15.8 (b). A stays if D is not faster; D-q only if it saves more than the threshold of 18.14 and the owner accepts the amendment; C only on its own number. B is excluded: not shipped and not built, even in the spike, unless a legal review clears US 11,915,337 B2 and W15.8 (b) shows its saving bound above the threshold.
- **Why**:
  - D needs nothing new and is allowed by ruling 13 twice over (2 rounds from the known extent; the tail is a loop in one workgroup). It removes 9 of A's 10 graph barriers and most small low-occupancy dispatches, which is where the published gain comes from; the full-resolution reads stay (estimate, measured in W15.8).
  - B saves only what D spends at its one dispatch boundary: the last workgroup does the same tail work as D's round 2. W15.8 (b) measures that bound from D's timestamps, so the patented code is never needed to decide.
  - Licence and patent: B's last-workgroup hand-off appears to match the independent claims of AMD's US 11,915,337 B2 as we read them (not lawyers), whoever writes the code; MIT gives no express patent grant, and a spike build may itself count as use (not a legal opinion). D, D-q and A have no completion count and no last active thread group, so as we read them they are outside the independent claims. Not a legal opinion; one web query only, no freedom-to-operate search, the foreign family and other vendors' patents (NVIDIA, Intel, Apple, others) not searched.
  - Release: this screening is not enough to ship. The release legal checklist gets one item for the whole HZB build, whichever option ships (Proposal): a patent and licence review of `hzb::build` before the first release that contains it.
  - D-q is a second device feature for a gain AMD claims without numbers; under narrow gates it waits for its own number. One code path: the build ships LDS-only or quad-required, never both.
  - C's main saving is in the test, where `textureGather` is the core alternative; the build itself is bandwidth-bound at level 0 (nepheline), so one sample per 2 x 2 saves little there (inference).
  - Best known: D is the best build I know that carries no patent question and no new feature. B may be faster by at most one dispatch boundary per build (inference). Unverified: every cost on RDNA4 (both published numbers are NVIDIA, WGSL or GLSL, not SPD code); that D beats A on RDNA4; the patent reading (no legal review, one query); quad coverage on the class; the edge rule against a CPU reference at odd sizes (test in W15.2).

#### OC14. Raster bins and the bin budget (A now; default budget pending W15.8 run (d)) (Decided A, 2026-12-19)

- **What**: the bin key and how the count of count-draws is limited.
- **Options**: A: exact bins (18.9 key; front face and cull mode as dynamic state), count-draws without live slot keys not recorded, a per-project `rasterBinBudget` in count-draws reported at load, merges left to the game's tools. B: the engine merges automatically over budget (uber variants). C: no budget.

| | A | B | C |
|---|---|---|---|
| Empty-bin cost | only live, invisible count-draws; bounded by the budget the game sets | bounded | live count-draws, unbounded |
| Shader cost of merges | the game decides | always paid when over budget | none |
| Game control | full | none | none |

- **Recommendation**: A; default budget from W15.8 (d).
- **Why**: the bin count trades shader cost for command cost, which depends on the game's content; the engine reports, the game decides.

#### OC15. Vertex fetch on the legacy pool (A now; W15.8 run (e) is a check) (Decided A, 2026-12-19)

- **What**: how W15.2's vertex shaders read `vertex_t` (52 B) from the legacy pool.
- **Options**: A: fixed-function. B: `u32[]` pulling with a manual decode. C: `scalarBlockLayout` pulling, new ASL packing value, ADR-0015 amendment.

| | A | B | C |
|---|---|---|---|
| New feature, language item, amendment | none | none | all three |
| Storage usage on the legacy buffers | W15.3 | W15.2 | W15.2 |
| Resolve fetch (W15.3) | `u32[]` decode, owned by W15.3 | the same decode, shared with the vertex shader | scalar reads serve resolve too |
| Fit with S18 | pulling arrives with G4 on the page pool | pulling on a transitional pool | as B |
| Cost | measured baseline | W15.8 (e) | not measured |

- **Recommendation**: A. W15.8 (e) reopens it only if B is faster by more than 10 %.
- **Why**: A is today's path with no new code in the vertex stage, and the decode W15.3 needs is shared either way, so B saves no code; the choice is speed only, and B has to show it. C buys a language item and an amendment for a pool the engine deletes (G6).

#### OC16. DGC decision rule for raster and shading bins (pending W15.8 run (g)) (Decided A, 2026-12-19)

*Current ruling: plain indirect for raster bins, per-bin shading dispatch, no DGC; raster DGC not measurable on the driver; see [18.15.0](#18150-rulings-2026-12-19).*

- **What**: where DGC is used. Pipeline-kinds ruling 2 gives the call to W15.4 "after a measurement"; 7.1 says for the flattened (b2) dispatch "W15.8 measures, W15.4 decides"; 8.3 says explicit preprocess "waits for a measurement in W15.8, decided in W15.4". Ruling 18 defers DGC code and makes execution-set switches unmeasurable on the RX 9070 XT. W15.5 consumes the rule for its shading bins.
- **Options**:
  - A: plain indirect: one `drawIndexedIndirectCount` per raster count-draw, per-bin indirect dispatch or one flattened indirect dispatch for shading bins (whichever (g) finds faster). DGC is re-checked when both vendors report non-empty `supportedIndirectCommandsShaderStagesPipelineBinding` (the W12.5 row's start); preprocess is then implicit unless measured otherwise.
  - B: single-pipeline DGC sequences for the bins where (g) shows a gain above the rule of 18.14, and explicit preprocess where (g) shows it helps. DGC code still waits for W12.5 (ruling 18): W12.5's start gains "or W15.8 (g) shows a single-pipeline gain".
  - C: DGC execution sets for bins now on vendors that report the stages.
  - D: defer the ruling-2 measurement to W12.5: W15.4 rules A without a number, and pipeline-kinds 7.1 (:175) and 8.3 (:243) are re-pointed from W15.8 to W12.5.

| | A | B | C | D |
|---|---|---|---|---|
| Works on the owner's RX 9070 XT | yes | yes (single pipeline) | no (empty pipeline-binding stages, ruling 18) | yes |
| Render paths | one | one (DGC on every vendor, single-pipeline) | two (vendor-dependent) | one |
| Measured before the ruling (ruling 2) | yes, (g) | yes, (g) | no | no (re-point) |
| New code before W12.5 | none | none (adoption waits for W12.5) | DGC now, against ruling 18 | none |
| Future gain | kept by the trigger | taken when measured | now, one vendor | kept by the trigger |

- **Recommendation**: A, pending W15.8 (g): B where (g) shows the gain; the shading-bin form (per-bin or flattened) by (g), applied in W15.5. D only if the harness cannot run single-pipeline sequences on the driver. *(That condition occurred, but the ruling recorded in 18.15.0 is the plain-indirect outcome of A without a re-point; see the text fix there.)*
- **Why**: rulings 2, 7.1 and 8.3 ask for a number before the call, and (g) is measurable on the owner's GPU except execution sets. C is a second render path on one vendor (Q15.4, Q12.2).

#### OC17. Distance and size cull policy (now) (Decided D, 2026-12-19)

- **What**: how games set cull distance and minimum screen size.
- **Options**: A: one per-world distance and size. B: `cullClass` in the low 8 bits of `InstanceRefs`' reserved word into a per-world `CullClasses` table, scaled per view. This uses bits OC10 = B reserved, and it conflicts with the owner's note on OC10 that the record may be compacted later. C: a per-instance float distance, in 4 more bytes per instance or in the game-owned custom data (it takes game data). D: a device-wide `GeometryCullClass` side table, one `u8` per geometry, into the per-world `CullClasses` table, scaled per view (18.6); a per-instance override through the reserved word is a later extension, raised as its own call if a game needs it.

| | A | B | C | D |
|---|---|---|---|---|
| Granularity | world | instance, 256 classes | instance | mesh, 256 classes |
| Bytes per instance | 0 | 0 (reserved word) | 4, or custom data | 0 (1 B per geometry) |
| OC10's record and reserved word | untouched | uses reserved bits | untouched, or takes custom data | untouched |
| Reads per instance in culling | none | refs word (already read) | one float | one `u8` from the `GeometryCullClass` side table (one more read, 1 B per geometry, mostly cached) |
| Retuning many instances | n/a | one table write | rewrite every instance | one table write |
| Shadows, LOD bias per class | no | yes | no | yes |

- **Recommendation**: D.
- **Why**: game policy as a tool (grass, props, buildings get their own classes) with no instance memory and no use of OC10's reserved bits; the mesh is the natural unit for grass and props. B is better if games often need one mesh in two classes (game-specific); the override extension covers that later.

#### OC18. Bound contract per deformation tier (R4) (now) (Decided A, 2026-12-19)

- **What**: R4 of the rendering core exploration: must vertex animation and displacement declare a maximum, with the author carrying the risk?
- **Options**: A: as 18.5: declared maximum for vertex animation and displacement, derived bound for skinning, override for the large tier. B: engine-computed conservative bounds only (sample the deformation at cook time); no author input. C: no contract, a fixed inflation factor.

| | A | B | C |
|---|---|---|---|
| Correctness | holds when declarations are right; Dev check finds wrong ones | holds only for deformations the sampler covers | not guaranteed |
| Culling efficiency | tight | tight to loose | loose |
| Author work | one value per material | none | none |

- **Recommendation**: A (R4's recommendation).
- **Why**: culling correctness depends on bounds; only the author knows a runtime deformation's range, and the Dev check catches mistakes.

#### OC19. Per-view size rule for records, pairs and visible items (rule now; defaults pending W15.8 run (i)) (Decided D, 2026-12-19)

*Current ruling: D, with A confirmed by run (i) and caps sized from it, amended by OC26; see [18.15.0](#18150-rulings-2026-12-19).*

- **What**: how the host sizes each view's records, pair list and visible-item list without readback. Today's accepted wording (sections 5 and 17) is the exact bound over all live pairs, per view. It scales as views x all live pairs, which does not fit the owner's view counts. Changing the wording is this call, not a flip of OC4 (OC4 rules the ID contract, not the size rule).
- **Options**:
  - A: a coarse host bound per view: the sum of the pairs and items of the static blocks (or W40 cells) whose CPU bounds intersect the view's volume (frustum, cascade or light volume), plus all dynamic instances. CPU bounds exist under ruling 13 and contain the GPU bounds (18.5). The size rule grows at once and shrinks after a hysteresis (Builder's call), so it rarely re-plans. Cost: about 4 K blocks x 21 views = 84 K box tests per frame (calc), below 0.1 ms (estimate, measured in W15.2).
  - *Text fix 2026-12-20 (A's bound as an upper bound).* The bound of every view also counts all escaped static instances (or the escaped instances whose CPU bound intersects the view's volume, tested per instance on the host): an escaped instance keeps its slot in its home block but is culled through the escaped list against every batch view (18.4), so its home block's bound does not cover it. The host's block-against-volume test is the GPU's node test or weaker: the same conservative tests (plane test, box-sphere, closest-point distance, no size cull) with a numeric margin, never an exact frustum-box test, which is stricter than the GPU's 6-plane test and would under-count. With both, "overflow cannot occur" in the table below holds if CPU bounds contain GPU bounds (open check, 16).
  - B: a per-view-kind budget as a game setting (`viewBudget` for primary, cascade, local shadow, reflection). Overflow is a dropped draw, a Dev counter and a log line, as at the R64 cap.
  - C: the exact bound as now.
  - D: A as the size, plus B as an optional cap the game sets (default: no cap).
- Assumptions for A (estimates, measured in W15.8 (i)): 10 % dynamic; main view 30 % of static instances, a cascade 25 %, a local light 2 %; block granularity adds 20 %. Budgets for B (example values): primary 1 M pairs and 8 M items, cascade 1 M pairs, local shadow 256 K pairs. Only the main view has a visibility buffer. OC12 = C (no LOD multiplier). Every option counts C's pair list (18.8) the same way: 20 B per bound pair, summed over the views of a batch; the main view is its own batch (two-phase) and the shadow views form one batch (single phase, OC20); batches alias, so the peak is the larger batch (*superseded by 18.15.0, round b: the main view is mixed into the shadow batch, so the pair-list peak is the sum of the main and shadow partitions, see 18.3*). Each cell is persistent records and items + pair-list peak = total. Slot structures are the same for every option and below 1 MB with the 1 000 geometries of 18.14 (with many distinct meshes see OC12; at 21 views with the decision mix see the measurement point in 18.8).

| Memory at 1M instances (calc) | 1 view (main) | 6 views (main, 4 cascades, 1 local) | 21 views (main, 4 cascades, 16 local) | Overflow | Game tool |
|---|---|---|---|---|---|
| A: coarse host bound | 85 + 17 = 102 MB | 123 + 64 = 187 MB | 167 + 137 = 304 MB | cannot occur (if CPU bounds contain GPU bounds) | cull classes shrink it |
| B: per-view-kind budget | 76 + 20 = 96 MB | 127 + 85 = 212 MB | 173 + 162 = 335 MB | dropped draws, visible holes | the budget values |
| C: exact, as now | 200 + 40 = 240 MB | 320 + 200 = 520 MB | 680 + 800 = 1 480 MB | cannot occur | none |
| D: A plus optional cap | as A, less with a cap | as A, less with a cap | as A, less with a cap | none unless the game sets a cap | cap per view kind |

At 21 views the shadow batch's pair list is 45 % of A's total; 16 B shadow pairs or a batch cap (18.8) bring it to 110 MB or 78 MB (calc).

*Text fix 2026-12-20, verification:* with the mixed batch (18.15.0, round b) the pair-list peak adds the main partition: A at 21 views is 167 + 154 = 321 MB (calc; 154 MB from 18.8), and the 6-view cell grows by the same 17 MB (calc).

With OC12 = B, C's records grow by the LOD count: about 2 GB at 21 views (calc).

- **Recommendation**: D. The rule is decidable now; the cap defaults and the check that A stays within 3x the visible count come from W15.8 (i), re-measured on real content in W15.2.
- **Why**: A keeps "overflow cannot occur" without readback at about a fifth of C's peak memory at 21 views, pair lists counted (calc). The recommendation holds with the pair list: it grows with each option's bound, so the order of the options does not change. B alone trades memory for holes in the image, which a cinematic target should not pay by default. The optional cap is the tool for games with many local shadows or tight memory.

*Amended 2026-12-20 by OC26 (B, for now): the dynamic term of the size wording follows host cell occupancy; see [OC26](#oc26-oc19s-dynamic-term-from-host-cell-occupancy-amends-oc19-size-wording-decided-b-2026-12-20).*

#### OC20. Shadow-view occlusion at density (W15.2 policy now; W19.1 obligation pending W15.8 run (h)) (Decided A, 2026-12-19)

*Current ruling: A in W15.2; the W19.1 obligation is no longer pending (run (h) exceeded the rule for cascades); production shadow passes stay on the legacy path until W19.2; see [18.15.0](#18150-rulings-2026-12-19).*

- **What**: shadow views (4 cascades plus local lights) have no occlusion in W15.2. At 1M instances they may be the largest per-view cost.
- **Options**: A: single phase without HZB: frustum, distance (`shadowMaxDistance` per class), size in texels and layer. B: a previous-frame HZB per shadow view, reprojected (one per 2048² cascade: 1024 x 1024 x 4 B x 4/3 = 5.6 MB, calc). C: receiver-based caster culling: cull casters whose extrusion toward the light misses every visible receiver of the camera view.

| | A | B | C |
|---|---|---|---|
| Extra memory | none | 5.6 MB per 2048² cascade (calc) | a receiver mask per cascade |
| Extra passes | none | one HZB build per shadow view | one receiver pass per cascade |
| Correctness risk | none | reprojection under light motion | none if the receivers are conservative |
| Owner | W15.2 | W19.1 (CSM), W19.3 (VSM) | W19.1, W19.3 |
| Cost | W15.8 (h) | W15.8 (h) if covered | not measured |

- **Recommendation**: A in W15.2, now. If (h) shows A with classes above 2 ms for 4 cascades, W19.1 must design B or C before CSM moves onto this culling (recorded as a W19.1 dependency, 18.18).
- **Why**: shadow occlusion belongs to the shadow technique (W19.1, W19.3); W15.2 needs a correct baseline, and the per-class shadow distance is the game's tool meanwhile.

#### OC21. Subgroup operations in the admission check (B6) (pending W15.8 run (j)) (Decided A, 2026-12-19)

*Current ruling: B (per-thread atomics, B6 unused, no ADR-0015 amendment), for now; see [18.15.0](#18150-rulings-2026-12-19).*

- **What**: whether the emit step uses subgroup ballot and arithmetic. Not guaranteed by core Vulkan (from knowledge, not verified; 18.13), so using them needs an ADR-0015 amendment (a new owner call, not a flip).
- **Options**: A: require basic, vote, ballot and arithmetic in compute in the admission check; `cull::instances` is the first user; `shaderMaximalReconvergence` only if W11.5's B6 rule needs it. B: B6 unused in W15.2; per-thread atomics only. C: query and branch (two code paths; against "no optional tiers", pipeline kinds section 3).

| | A | B | C |
|---|---|---|---|
| Code paths | one | one | two |
| Atomics per subgroup at foliage density | one per slot and view | up to 64 | depends on the device |
| Admission | ADR-0015 amendment | none | none |
| Device coverage | the ADR-0015 class reports them (from knowledge, not verified) | all | all |

- **Recommendation**: A, pending W15.8 (j); B if aggregation saves 0.1 ms or less per view.
- **Why**: foliage puts many instances of one section into one workgroup, so per-thread atomics serialise on one slot counter; the amendment costs nothing on the target class if the coverage holds. C is rejected by the "no optional tiers" rule (Q12.2, pipeline kinds section 3). Pipeline-kinds ruling 24 allows optional enables (optimizations when available) as a separate deliberate choice; C would be such a choice, and it is not recommended because it doubles the emit path and its tests for a gain that A gives with one path.

**Decidable now and pending W15.8.**

- Decidable now (no W15.8 number needed): OC14 (A; only the default budget waits for (d)), OC15 (A; (e) can reopen it), OC17 (D), OC18 (A), OC19 (rule D; cap defaults wait for (i)), OC20 (A for W15.2; the W19.1 obligation waits for (h)).
- Pending W15.8: OC11 (a2), OC12 (c), OC13 (b), OC16 (g), OC21 (j).

### 18.16 Is this the best?

*Written before W15.8; superseded by the rulings of 18.15.0 where they differ (OC11 = B, OC13 = A plus C on the build, OC16 plain indirect, OC21 = B, the mixed batch). The "unverified" lists stay as the record of what W15.8 and the plan owner round closed (section 16, Part 2).*

- **OC11**: C is my best for views of one graph. Unverified: the reach fractions of each view kind, the batching gain against the last-level cache, the cost of mask loops on `noBlockCull` dynamic blocks before W15.7 (W15.8 a2); the caster-extent near plane of cascades (W19.1's).
- **OC12**: C is my best on command count: B's command count without B's record memory or host bookkeeping. Memory is not its argument: with many distinct meshes its slot structures and the batch pair list make its peak similar to A's. Unverified: the cost of C's scan and scatter against A's extra commands on RDNA4 and Ada; slot memory per view with many distinct meshes (W15.8 c, W15.2).
- **OC13**: D is the best build I know without a patent question or a new feature; B may save at most one dispatch boundary per build. Unverified: every cost on RDNA4 (the published numbers are NVIDIA and not SPD code; W15.8 b); quad coverage on the class; `samplerFilterMinmax` support on the class; the patent reading (ours, not lawyers; no legal review, one query, the foreign family and other vendors not searched; the release legal checklist item covers the HZB build); the licence paths of `ffx_spd.h` (only the MIT-listed paths of the SDK's `docs/license.md` or the standalone repository may be read); the 128-invocation workgroup against a 256 variant (W15.8 b); the edge rule and the 2 x 2 test against a CPU reference at odd sizes (test in W15.2).
- **OC14**: yes. Unverified: the empty count-draw cost (W15.8 d). Verified: front face and cull mode are core 1.3 dynamic state (spec).
- **OC15**: yes; the decode is shared with resolve. Unverified: B's speed (W15.8 e).
- **OC16**: yes, it follows rulings 2, 7.1 and 8.3. Unverified: that single-pipeline DGC sequences run on the RX 9070 XT driver; Ada's execution-set support.
- **OC17**: yes for meshes with one role. Unverified: how often games need one mesh in two classes (game-specific).
- **OC18**: yes. Unverified: the Dev check's cost.
- **OC19**: yes; it is the only option that drops nothing by default and fits 21 views (304 MB peak with OC12 C's pair list, calc; *321 MB with the mixed batch, see the note under OC19's table, text fix 2026-12-20, verification*). Unverified: the shadow batch's pair list (137 MB at 21 views) and its mitigations (W15.8 i); the coarse bound's ratio on real content; that CPU bounds always contain the GPU bounds for deformed instances.
- **OC20**: yes for W15.2. Unverified: the 4-cascade and 16 local-light cost at 1M instances (W15.8 h).
- **OC21**: yes if the gain holds. Unverified: the gain (W15.8 j); subgroup coverage on the RX 7600, Ada and lavapipe.
- Overall: every number on this part is an estimate until W15.8 runs on RDNA4; Ada and the RDNA3 floor are re-measured in W15.2.

### 18.17 Left for later (Part 2)

- The dynamic hierarchy: W15.7 and W15.9 (fills 18.4's GPU segment, under the at-most-once contract); W15.7 designed in [section 20](#20-part-4-dynamic-instance-culling-hierarchy-w157).
- Cross-target view batching (editor viewports in separate graphs): needs a shared multi-view frame; no work item is intended now (split screen into one target already batches).
- Shadow occlusion (shadow HZB, receiver-based caster culling): OC20; W19.1 and W19.3 decide on this culling.
- LOD cross-fade: W18.3 (18.6).
- Mesh-task path for clusters and its record base: W18.6. Cluster culling stage: W18.1.
- Async lanes for the history `hzb::build` and shadow culling: after queue lanes and per-queue retire tags.
- HZB history reprojection across an extent change (18.7).
- OC13 B (SPD-style single pass): closed unless a legal review clears US 11,915,337 B2 and W15.8 (b) shows D's round gap above the threshold; the patent expires about 2041-04 (adjusted, Google Patents status, not verified; depends on maintenance fees).
- OC15 bridge (ruled 2026-12-19): legacy fixed-function vertex fetch is temporary; the engine moves fully to page-pool vertex pulling with quantized, compressed cluster vertices (G4, W18.10).

### 18.18 Row changes Part 2 implies (applied 2026-12-20)

All use existing W ids; no new id is proposed. Applied only when the owner accepts Part 2. *Applied 2026-12-20 with Part 2's acceptance; the conditional W15.2 items (cell nodes, the subgroup admission item, "if OC11 = C" on the Morton fill and the batching rule, which apply under B too), W15.7 (a Result line instead of a goal rewrite), W19.1 (a firm input, run (h) decided it) and W12.5 (a note only, OC16 is not B) were adapted to the rulings of 18.15.0, and the rows in [work](work.md) carry the result. The list below is the proposal as written.*

- **W15.8**: the goal gains runs (a2), (g), (h), (i) and (j), option B and C and the decision mix in run (c), and "single-pipeline DGC sequences" next to the unmeasurable execution sets (the row lists (a) to (f) today).
- **W15.2**: scope gains the at-most-once guards and the Dev uniqueness check (18.4), cell nodes, Morton-ordered block fill and the host batching rule if OC11 = C (18.3, 18.4), OC19's size rule, the HZB test and sizing of 18.7, the 2D indirect dispatch rule (18.2), the count split with one count per sub-range (18.10), and the subgroup admission item if OC21 = A.
- **W15.3**: scope gains the `u32[]` decode of `vertex_t` as a shared helper (18.11).
- **W15.7**: the goal gains the leaf obligations of 18.4: leaves disjoint from the escaped list, every dynamic instance in exactly one leaf, the GPU segment capacity rule (or a guaranteed minimum fill), the node distance fields; and the batching obligations of 18.4 (OC11): `{ node, viewMask }` in and `{ leaf, viewMask }` out per level, bounds conservative for every view volume, a known level count or an in-workgroup walk, distances on inner nodes, a Dev count of inner nodes tested per view.
- **W18.6**: the goal gains the mesh-task measurement duty (`drawMeshTasksIndirect[Count]`) and the mesh path's record base (18.3, 18.10).
- **W18.3**: the goal gains the LOD cross-fade decision (18.6).
- **W19.1**: gains the OC20 dependency (shadow occlusion if W15.8 (h) exceeds the threshold).
- **W12.5**: its start gains "or W15.8 (g) shows a single-pipeline gain" if OC16 = B.
- **Pipeline kinds 7.1 and 8.3**: re-pointed from W15.8 to W12.5 only if OC16 = D; otherwise unchanged.
- **ADR-0015**: amended only by the calls that pick it (OC13 C modifier, OC13 D-q quad bit, OC15 C, OC21 A). *Result: only the OC13 C modifier was picked; the amendment (`samplerFilterMinmax`, `filterMinmaxSingleComponentFormats`) is ruled in 18.15.0 and lands with W15.16.*
- **Research gap** ([research](research.md), Gaps): the HZB build details of Haar and Aaltonen are still not read; this part used the SPD page and repository, AMD's patent, Tavrin's wgpu-depth-pyramid and nepheline PR 59 (read 2026-12-19). The gap stays open until W15.8.

## 19. Part 3: classification, resolve and light culling (W15.5)

Written in W15.5, done 2026-12-25, revised the same day after an adversarial review and a builder check, owner calls OC28 to OC35 ruled 2026-12-25 (OC28 for now, after spike run (k)). Scope: the [W15.5 row](work.md). Execute row: [W15.3](work.md); its plan is written after W16.1, so this part has no plan. Inputs not reopened: Q15.2 to Q15.4, Q14.8, Q14.9, Q16.1, Q16.6, Q16.8, 14.0, 18.15.0, 20.13.0. Markers as in Parts 1 and 2. Code read on `master` (`9c06847da`, 2026-12-25); files under `assets/` are not tracked by git, so those lines are from the working copy. Only light culling (19.8) was measured, in run (k) of the spike; every other cost is (calc), (estimate) or quoted from a named source.

### 19.0 Frame shape (Proposal)

```hg-diagram
flowchart LR
    V["visibility payload,<br/>depth"] --> CL["shade::count, reserve,<br/>scatter"]
    IT["visible-item list"] --> CL
    CL --> RS["resolve bins<br/>one indirect dispatch each"]
    CL --> GO["engine bins: geometry-only,<br/>background"]
    RS --> G["thin G-buffer, motion,<br/>emissive in scene colour"]
    GO --> G
    VL["ViewLights"] --> LC["lights::cull<br/>per view"]
    LC --> LG["lights::grid<br/>cell lists"]
    G --> SH["light::shade"]
    LG --> SH
    LG -.-> RS
    SH --> FO["forward: opaque exceptions,<br/>sky, transparents"]
    LG --> FO
    LG -.-> FOG["fog light injection<br/>(W21.1)"]
    RS -.-> FB["virtual-texture feedback<br/>(W17.2)"]
```

- **Which views.** Every view that draws through `visBin` (18.8: primary, editor and reflection views) has a payload, shading bins and a G-buffer (Q15.4, one path). 18.2 names only main views and editor viewports, and OC19's memory estimate assumes one such view; neither excludes reflection views. Those run without temporal history.
- **Grid before resolve.** The dotted edge from the light grid to the resolve is for W16.1's decals, which change the surface before it is stored.
- **Path split.** A material is **deferred-class** (resolve writes the G-buffer, `light::shade` lights it) or **forward-class** (19.6). The compiler's analysis picks it (Q16.6); the author never does.
- **Clear value.** The visibility target clears to item `0xFFFFFFFF`. The visible-item list capacity stays below it, so the value never names an item. Such pixels go to the background bin (19.1).

### 19.1 Classification and shading bins (Proposal)

- **Bin.** A shading bin is one resolve pipeline. The key comes from the material slot: `SlotShadeBin[slot]`, `u32`, written by the host when a material instance is bound, beside `SlotBins` (18.9). The GPU reads it, unlike `SlotBins`.
- **Pixel to bin.** `item` gives `{ instance, ref }` (section 5); `InstanceRefs.materialBase + section(ref)` gives the slot; the slot gives the bin. Three dependent reads after the payload, repeated by the scatter pass.
- **Engine bins.** Two bins belong to the engine. **Geometry-only** takes the pixels of forward-class materials (19.6). **Background** takes pixels with no item: it writes a "background" class id and the motion of the sky (camera rotation only). So every G-buffer texel is written each frame and nothing needs a clear. An item id past the list capacity (the Dev sentinel of 18.8) goes to a Dev debug bin and never indexes the list.
- **Deformed geometry.** One slot can be used by static and skinned instances, so the bin does not name the deformation. See 19.2.
- **Passes** (count, reserve, scatter; the shape Nanite presented at GDC 2024, [1]):
  1. `shade::count`: one workgroup per 8x8 pixels. Equal bins are merged in workgroup memory before the atomic add, because OC21 = B leaves no subgroup arithmetic.
  2. `shade::reserve`: one thread per bin. It takes the bin's first index and writes the indirect arguments in the 2D form of 18.2. The 2D form is needed: 4K has 129 600 groups of 64 pixels, above 65535 (calc).
  3. `shade::scatter`: writes the pixel entries. Pixels of one 8x8 block stay together; blocks land in any order. Nanite also places full blocks first to help image compression; that is left out until a measurement asks for it.
- **Entry**: `u32`, `x : 14 | y : 14 | mask : 4`. The mask is reserved (written as 1) so that quad entries or software variable-rate shading can come later without a new list format.
- **No overflow.** The list holds one entry per pixel, 14.7 MB at 1440p (calc), and every pixel enters exactly one bin.
- **Dispatch.** One indirect dispatch per bin (ruled: 18.15.0, run (g) found the flattened form 4 to 18 % slower). The host skips bins with no live slot. A live bin with no pixel costs an empty dispatch, about 0.2 us on PC in [1]; `shadeBinBudget` is 512 (estimate, measured in W15.3), so the worst case is about 0.1 ms per view (calc from [1]). Over budget, the editor reports the materials that create bins, as 18.9 does; the engine does not merge.
- **Not chosen**: per-tile material lists (Hable's variant, [2]). They need no per-pixel list, but a tile with several materials is dispatched once per material and rejects pixels in the shader. No measurement of the two on the same content was found.

### 19.2 Resolve: barycentrics and attribute fetch (Proposal)

- **Triangle.** Legacy items read three indices at `firstIndex + 3 * (128 * chunk + triangle)` (section 5), then only the vertex fields the material uses, through the `u32[]` decode helper of 18.11. Cluster items (S18) replace this one function.
- **Positions.** The three positions are brought into camera-relative space with the shared built-in (large world 7.1), then into clip space, exactly as the vertex shader does.
- **Deformation tiers** (Q16.10). One function returns the current and previous positions of a triangle and branches on `InstanceRefs::deform` (4.7). Static: the mesh. Skinned and large: the positions the tier owner's pre-pass wrote. Bounded dynamic: the material's own deformation function, compiled into its resolve pipeline. **W15.3 builds static only**; each other tier adds its branch with its owner.
- **Hardware tessellation has no resolve path.** `PrimitiveId` then names the patch, not the triangle (spec), so the payload cannot find it again. Q15.2 and 18.9 name tessellation as a geometry variant that runs before the visibility buffer, so what such a material does until S18 is OC35.
- **Facing.** The sign of the determinant of the same clip matrix, flipped for `mirrored` instances, says whether the back face is seen. Two-sided materials flip the normal then. Normals use the inverse transpose of the instance basis. Test: a mirrored, two-sided, non-uniformly scaled mesh.
- **Barycentrics** come from the homogeneous form (the inverse of the 3x3 matrix of clip `x, y, w`), which needs no clipping for triangles that cross the near plane (from knowledge, not verified). They are perspective-correct, and their screen derivatives follow from the same matrix. We write our own code from the maths; the licence of Hable's listing was not checked.
- **Motion.** The same barycentrics applied to the previous positions (section 6, `DeformRef::previous`) give the previous clip position. Output is the format post-processing asks for: `R16G16Sfloat`, UV delta, current to previous, unjittered. Barycentrics use the jittered projection the raster used; motion uses the unjittered ones.
- **Normal mapping.** Today's tangent frame comes from `dFdx` and `dFdy` of position and UV (`assets/shader/shared/lighting.brdf.asl:162`). The analytic derivatives give the same per-triangle frame, so the resolve can match the forward reference. Moving to vertex tangents is W16.1's choice.

### 19.3 Texture derivatives (Proposal; owner call OC30)

- **Rule.** Every texture sample in a resolve uses explicit gradients. Screen neighbours in a compute resolve may belong to another object, so differences between them pick wrong mips.
- **Source.** The gradient of the interpolated attributes comes from 19.2. Tiling, rotation and world projection follow by the chain rule. W15.3 supports attributes scaled and offset by values constant over the triangle; W16.1 decides how the material compiler carries the chain rule through a graph.
- **Materials without an analytic gradient** (a texture coordinate read from another texture, parallax, author code the compiler cannot differentiate): OC30.
- **Limits.** The gradient is exact for the pixel's own triangle. On triangles smaller than a pixel it ignores the neighbours; grazing triangles give very large gradients, which the sampler's anisotropy limit and a clamp bound.
- **Test** (from the tracking issue): filtering through analytic gradients matches hardware derivatives within a tolerance on the test pattern.

### 19.4 Thin G-buffer (Proposal; owner calls OC31, OC33)

The lighting-stage block owns it (Q14.8). Channels are declared logically (Q14.9); this is the physical mapping until automatic packing exists.

| Target | Format | Content | B per pixel |
|---|---|---|---|
| `gNormalRough` | `A2B10G10R10_UNORM` | octahedral normal 10:10, roughness 10, 2 bits spare | 4 |
| `gBase` | `R8G8B8A8_UNORM` | base colour with a manual sRGB curve, ambient occlusion | 4 |
| `gParams` | `R8G8B8A8_UNORM` | metalness, reflectance, class id and flags, 8 bits spare for W16.1 | 4 |
| `sceneVelocity` | `R16G16_SFLOAT` | motion (19.2) | 4 |
| `gLayer` (optional) | `R8G8B8A8_UNORM` | meaning set by the class id: clearcoat, sheen or subsurface values | 4 |

- **Size.** 16 B per pixel, 59.0 MB at 1440p; 20 B and 73.7 MB with `gLayer` (calc). `gLayer` exists only while a live material needs it (a graph switch).
- **Emissive** goes straight into `sceneColor` (`R16G16B16A16Sfloat`, exists) and lighting adds to it, so it needs no target.
- **Normal precision.** 20-bit octahedral has 0.084 degrees mean and 0.235 degrees maximum error ([3], measured for its signed encoding; assumed equal for ours).
- **Writes.** Whole texels, all channels, from compute. The targets carry no colour-attachment usage, because AMD advises against mixing it with storage usage [4]. Behaviour on NVIDIA was not found.
- **Exception**: `sceneColor` keeps both usages, because `light::shade` writes it from compute and the forward pass draws into it.
- **Subsurface** (in Q16.1's fixed set) needs the diffuse light in its own image for the blur. That is one optional output of `light::shade`, present only while a subsurface material is live; W16.1 picks its format (OC31).
- **Author outputs** (Q14.8, for example an exported mask) stay outside: extra graph resources written by the same dispatch.
- **Boundary to W16.1**: W16.1 fills the class ids, the spare bits and the content of `gLayer`. Beyond `gLayer` and the subsurface output it adds no target without a new owner call.

### 19.5 Lighting pass (Proposal)

- `light::shade` is one compute pass over all deferred-class pixels: directional lights with today's cascades, the cell's local lights (19.8), image-based lighting. It skips the "forward" and "background" class ids. It writes **scene-referred linear** colour, as post-processing expects.
- **Consequence.** Today `brdf.fs.asl:24` and `sky.fs.asl:13` tone-map and gamma-encode inline. W15.3 moves today's curve into one final pass, unless S23's tone map has landed first.
- Splitting the pass by class id (one dispatch per lighting model) waits until W16.1's models exist and a measurement shows a gain.

### 19.6 Forward-class materials and the forward seam (Proposal)

- **Who** (Q15.2, Q16.8, Q15.4): transparents, and opaque materials with an exotic model: one that reads lights itself, or one that needs a second normal (QSG.24). Ordinary materials never go here (OC30).
- **Opaque forward-class sections still draw into the visibility pass.** They write depth and payload like the rest, so culling, the HZB and picking see one scene. They are drawn a second time in the forward pass with depth test equal and no depth write.
- **Where the second draw comes from.** Each forward pipeline gets its own `visBin`: the bin key of 18.9 gains "forward pipeline, or none". The commands, counts and draw records of that bin already exist for both phases, so the forward pass replays them with the forward pipeline: one `drawIndexedIndirectCount` per phase and count-draw. No new culling, scan or scatter. Cost: such materials no longer share an opaque bin, each counts against `rasterBinBudget`, and the command buffers live until the forward pass.
- **Equal depth needs identical positions.** Both vertex shaders must use one position function marked `invariant`. ASL has no `invariant` marking today (19.11). The spec text that guarantees this across two pipelines was not found, so W15.3 tests it first. The alternative is `LessOrEqual` with a small bias.
- **Geometry-only bin.** Their pixels go to the engine bin that writes motion, the geometric normal and a "forward" class id. Temporal passes and ambient occlusion therefore see every opaque pixel, and the forward pass writes `sceneColor` only.
- **Shared data.** Forward passes read the same `ViewLights`, light grid, `BindlessSet`, `MaterialSlots` and surface function as the resolve. This is the seam W22.1 builds on; hair and water are owned elsewhere.
- **Masked materials** need nothing here: the visibility pass discards (18.9). Its cost is measured in W15.3, as the tracking issue asks.

### 19.7 Material table boundary to W16.1 (Proposal)

This part needs three things per material slot, and W16.1 owns the rest of the record: the shading bin (`SlotShadeBin`), the class id, and whether the material is forward-class.

- **Uber shader (R3).** How many materials share one resolve pipeline is W16.1's decision. This part only fixes that one pipeline is one bin, and that the bin count is a budget with a Dev counter.
- **Room for the open layer stack** (OC32; the list is a Proposal, W16.1 confirms it):
  - Lighting code gets a surface through one ASL function that returns a closure count and closure `i`. The fixed layers fill it today; no lighting code names a layer.
  - Only the resolve writer and that function know how `gParams` flags and `gLayer` are encoded. Other passes read normal, roughness and motion only.
  - One class id is reserved for "open stack", so a pixel can later point to larger storage without a new target layout.
  - `light::shade` may later run per class id with the same count, reserve and scatter passes as 19.1.
- **Decals.** A cell header (19.8) has a decal count beside the light count; decal ids follow the light ids in the pool. `lights::grid` writes 0 until W16.1 fills it. Decal projection and order are W16.1's.
- **Custom data** (OC10) is read by the material through W16.1's built-in, with the instance id from the item entry.

### 19.8 Light culling (QSG.7; owner calls OC28, OC34)

- **Light record.** `ViewLights` stays 64 B (section 7). The unused lanes of `GlslLight` take a `type` and the two cone cosines. Today a light has no type, a spot is guessed from its direction, and `SpotLightModel.cpp:34` uploads zeros. Without this, culling cannot treat spots.
- **`lights::cull`**, per view: tests every live `ViewLights` entry of the view's group against the frustum and appends survivors to `VisibleLights` (`u32` ids, capacity `maxVisibleLights`, a project setting, default and maximum 4096; lights beyond it are dropped and counted). Directional lights go to a separate short list that every pixel loops over.
- **`lights::grid`** (OC28 = A): cells of 64x64 pixels and 64 depth slices, 58 880 cells at 1440p and 130 560 at 4K (calc). One workgroup covers 4x4x4 cells: it first tests the visible lights against the whole block, then each thread tests its own cell against the survivors. Loops run over the visible lights, never up to the limit. A cell stores two `u32`, `first` and `lights (16) | decals (16)`, and its ids in one shared pool.
- **16-bit ids.** An id is an index into `VisibleLights`, so 16 bits are enough. Two ids share one `u32`; a cell allocates whole words, so two cells never write the same word. No device feature is needed.
- **Memory** per view (calc): cells x (8 bytes + 2 bytes x density). **Density** = average lights per cell the pool has room for, a project setting (owner: 8, 16, 32, 64 or 128, default 32). It is an average, not a limit per cell. The setting shows the memory each choice reserves per view at the current render resolution.

  | Density | 8 | 16 | 32 | 64 | 128 |
  |---|---|---|---|---|---|
  | 1440p | 1.4 MB | 2.4 MB | 4.2 MB | 8.0 MB | 15.5 MB |
  | 4K | 3.1 MB | 5.2 MB | 9.4 MB | 17.8 MB | 34.5 MB |

  Measured with 4096 lights at 1440p: about 8 at the start position, up to 19 on a camera drive through the spread lights. The default of 32 leaves about 1.6 times that.
- **No occlusion skip.** Cells behind the opaque surface are built too. Fog filters between slices and reuses last frame's volume, so an unlit cell behind a surface could show. Skipping them is a later optimisation.
- **Budget** (QSG.7): two per-view numbers, `maxVisibleLights` and the density, with Dev counters. Nothing is ever written out of bounds. The directional list holds 4 (estimate) and has its own counter.
- **When the pool runs full** (owner ruling 2026-12-25): what does not fit is dropped. A cell that finds no room gets an empty list, so it loses **all** its lights. The counter has then passed the end, so every cell built after it loses its lights too, even one that would still fit. Which cells lose depends on thread order, so the picture can flicker.
  - No protection is built. It would add cost and complexity for a case that the default density did not reach on run (k)'s two synthetic camera drives at 1440p. Real scenes are untested.
  - The counter keeps counting past the end, so Dev shows how much room was missing and warns the author. The remedy is a higher density.
  - A tested backup exists: W15.25 ([work](work.md), [results](gpu-driven-spike-results.md#pool-overflow)). It is taken up only if real scenes hit the limit.
- **Access.** Consumers use shared ASL functions that iterate the lights of a pixel and view depth. A later change of structure stays behind it.
- **Shadowed local lights** are S19. **Lights at ray hits outside the view** need a world-space grid; that is S20's.

### 19.9 Depth slices shared with fog (QSG.15; owner call OC29)

- One ASL function maps **view depth** (along the camera axis, not distance) to a slice: slice 0 covers everything nearer than `sliceNear`, the rest are spaced logarithmically up to `sliceFar`, and the last slice also takes everything beyond.
- The function is shared; the parameters are not. Lights cover the whole view, fog usually a shorter range, so slice borders do **not** line up in depth. A fog cell uses the light cell at its centre.
- The light cell's pixel size is a whole multiple of the fog cell's, so a fog cell never straddles two light cells in XY.
- Fog light injection (W21.1) reads the light grid at the cell's position. That answers which light list fog uses.

### 19.10 Remaining seams

- **Cell-aware shader functions** (large world 7.5, with W16.1). Triplanar, noise and wind need a repeating world position, not an absolute one. `wrapped_position(cell, local, periodMm)` returns the position modulo the period. `local` is the instance offset plus the rotated vertex, relative to the instance's cell, so it does not depend on the camera. The cell part is integer arithmetic in millimetres: `((cell mod P) * (size mod P)) mod P`, with a floor modulo for negative cells. It is exact for every whole-millimetre period up to 65.5 m, because the product then fits 32 bits (calc); a longer period must divide the cell size. Material validation enforces that. Gradients come from `local`. Noise takes integer lattice coordinates from the same split.
- **Virtual-texture feedback** (section 12.3). A fixed grid of one `u32` per 8x8 pixels, 57 600 entries or 230 KB at 1440p (calc). The grid is cleared each frame. In each block one pixel, moving every frame, writes its request if its material has a virtual texture; no atomic is needed in the resolve, because one thread owns each entry. A shipped terrain renderer uses a fixed grid of this kind [5]; the moving pixel is from knowledge. A material with several virtual textures picks one per frame. S17 owns the entry encoding. **Not measured in W15.5** as 12.3 said: the density needs real page traffic, so the measurement moves to W17.2. Forward writes also land there, since they need `fragmentStoresAndAtomics` and an atomic store.
- **Picking** (W44.3) copies one payload texel and its item entry; no change here.
- **`PrimitiveId` gate** (OC8): W15.3 declares `MeshShadingEXT` if both vendors and lavapipe accept it in a vertex-pipeline fragment shader, else `geometryShader` joins ADR-0015, as OC8 ruled.
- **Views that draw less often than the scene** (section 6 open point; Builder's call, named here as section 6 asked). When a view's `lastDrawnSerial` differs from the scene's previous drawn serial, that view draws the frame without temporal history. It is one host condition and affects editor viewports only. Consequence: a viewport drawn every other frame has no temporal smoothing while the scene keeps changing. Rejecting history per instance is the upgrade if the flicker disturbs.

### 19.11 What ASL and the renderer lack today

Checked in `src/Engine.Accel.Lang/Ir` on 2026-12-25. W15.3 cannot start without items 1 to 4. Bit casts, which the vertex decode needs, exist (`bitcast<T>`).

| # | Gap | Needed by | Proposed home |
|---|---|---|---|
| 1 | Integer textures and a texel read (all texture types are float; no fetch) | reading the visibility payload, depth and G-buffer | widen B11 (W11.10) to integer textures |
| 2 | `sample` with explicit gradients; plain `sample` in compute silently reads mip 0 | every resolve sample | new W11.5 item, with an error for plain `sample` in compute |
| 3 | Storage-image formats `rgb10_a2` and `rg16f` (the parser accepts `rgba8`, `rgba16f`, `r32f`, `r32ui`; the SPIR-V table also lacks `rgb10_a2`) | G-buffer writes | same item as 2 |
| 4 | Sparse sampling with explicit gradients (`sample_sparse` in compute also reads mip 0) | matching today's normal map, which samples a sparse image | same item as 2 |
| 5 | Fragment `primitive_id` (issue #497) | visibility pass | #497 |
| 6 | `invariant` position | forward opaque with depth equal | same item as 2, or the bias of 19.6 |

- The renderer also ignores `Material` today and binds the first material's three textures for every draw (`SceneView.cpp:318`). "Ten material permutations" in W15.3 needs the `MaterialSlots` path to be live first.
- **Where the ten permutations come from** (Builder's call): the material compiler (W16.2) is built after W15.3. So they are ten hand-written ASL surface functions, each compiled into a resolve and a forward pipeline, with class and bin set by hand.

### 19.12 Memory at 1440p (calc)

| Resource | Size |
|---|---|
| Visibility payload (existing) | 29.5 MB |
| Pixel lists | 14.7 MB |
| G-buffer and motion, without / with `gLayer` | 59.0 / 73.7 MB |
| Light grid (density 32) | 4.2 MB |
| Virtual-texture feedback | 0.23 MB |

Together about 108 MB **per view** without `gLayer` (calc), so several open editor viewports multiply it. All are transient except motion, if temporal passes keep it. The pixel lists are free after the resolve, so the graph can alias them.

### 19.13 Risks and what is not verified

- **The deferred path costs a fixed amount.** Run (f): 0.321 ms against 0.243 ms forward at 2 triangles per mesh on the RX 9070 XT, with trivial shading. Whether deferred wins on real materials is measured in W15.3. Q15.2 stands; S22 revisits.
- **Light culling is compared on one GPU only.** No published controlled comparison was found for 2021 to 2026, so run (k) is the only one (OC28).
- **Not verified**: storage-image compression on NVIDIA; the best write block size on RDNA (AMD's and Epic's slides disagree for wave32); storage support of the 19.4 formats on the target GPUs; homogeneous barycentrics at the near plane.
- **Patents** (search only, claims mostly not read, no legal conclusion):
  - AMD family US20130328873A1, US10803655B2, US12136165B2, listed as active: culling lights per screen tile, one member with depth cells. It may touch **every** option of OC28. Worth a legal look before release.
  - Shading from a visibility buffer: US20130271465A1, WO2025058866A1, EP4778033A1, US20150287240A1, US10430996B2, US6717576B1. Search hits; status and claims not read.
  - NVIDIA US20140176575A1 (tiled deferred shading): page did not load.
- **Licences**: Unreal, Unity and Hable code was used for technique only. Do not copy it.

### 19.14 Owner calls (Part 3)

#### 19.14.0 Rulings (owner, 2026-12-25)

The call texts below are unchanged except OC28.

- **OC28 = A, for now.** Cells of 64 x 64 pixels and 64 depth slices with 16-bit light ids, up to 4096 visible lights. To be re-measured on the baseline GPU in W15.24.
- **OC29 = yes.** One slice function, separate resolutions.
- **OC30 = C, for now.**
- **OC31 = A, as a start.**
- **OC32: Q16.1 stands, with a condition.** The open stack is planned, so design and implementation must not rule it out and must leave room to roll it out later. 19.7 lists what that asks of this part.
- **OC33 = A.** ADR-0015 is amended once W15.3 has confirmed the feature on both vendors and lavapipe.
- **OC34 = A.** New row W15.24.
- **OC35 = A.** Tessellated materials wait for S18.

#### OC28. Light culling structure (QSG.7)

- **What**: how a pixel, a transparent surface or a fog cell finds its local lights.

| | A: 3D cells with light lists | B: 2D tiles plus depth bins, bitmasks | C: both, take the shorter list |
|---|---|---|---|
| Serves resolve, transparents and fog | one structure | bins shared, but a second tile mask without depth rejection | cells for all, tiles for opaque |
| Memory at 1440p (calc) | about 4 MB, fixed pool | 16 px tiles: 1.8 MB at 1 K visible lights, 7.4 MB at 4 K, plus bins | sum of both |
| Reads per pixel | one header plus the lights found | one tile word and one bin word per 32 visible lights | both |
| Engine needs | nothing new | bit-scan built-ins; per-bin masks avoid a sort | as B |
| Weakness | a fixed pool: too many lights are dropped; distant cells get large and collect small lights | memory and read cost grow with visible lights; loose for transparents and fog | most code and two builds |
| Known use | Unreal; Unity HDRP (transparents) | Call of Duty 2017; Unity URP | Doom Eternal |

- **Recommendation** (2026-12-25, after [run (k)](gpu-driven-spike-results.md#run-k-light-culling-structures-oc28)): **A, with cells of 64 x 64 pixels and 64 depth slices** instead of 32, under a light budget.
- **Why** (measured, 10 setups, 7 repeats, RX 9070 XT): with 32-bit ids it is never more than 8 % behind the fastest option; with the ruled 16-bit ids up to 11 % (4096 clustered lights, 4K, clock not pinned). B is fastest in the clustered setups with smooth transparent layers, but up to 29 % behind elsewhere, and 48 % with random layers. B's search is what costs it: at 4096 spread lights that is 0.21 of the 0.22 ms it loses to 32 px cells on transparent layers.
- **Condition**: the budget is sized for up to 4096 visible lights (owner target, 2026-12-25); most scenes should stay well below. At 4096 lights the option is 3 to 6 % behind the fastest with smooth layers (measured, 1440p, 32-bit ids); at 4K the ranking against B is the same. Beyond a distance, lights fade, merge or move into cached radiance. How is not designed yet.
- **What would change it**: scenes that are mostly clustered lights, or a different result on the baseline GPU (W15.24).
- **Earlier drafts**: the first draft recommended A for simplicity and was withdrawn after the owner's objection, because the evidence then favoured B.
- **For B**: it separates lights by exact depth; memory in the bins is small; Call of Duty measured 5.2 ms against 5.7 ms for plain tiles on PS4 (no 3D cells in that test); Doom Eternal added tiles to its clusters because small distant lights ended up in single big cells.
- **For A**: one structure serves the resolve, transparents and fog; the read cost follows the lights found, not the visible count. Unreal uses it, after reworking its grid build (over 0.6 to under 0.2 ms in its demo).
- **Settled by**: a spike in the W15.8 harness, A against B, at 256, 1 K and 4 K visible lights, with clustered and spread lights, opaque and fog reads, build and read cost separately, under the measurement rule of 20.13.0. For 4 K, A's capacities are raised so that nothing is dropped.

#### OC29. One slice function for lights and fog (QSG.15)

- **What**: whether light grid and fog volume share their depth slicing.
- **Recommendation**: yes, function and near rule shared, resolutions separate (the page's default).
- **Why**: fog reads the light grid per cell; one function keeps the lookup simple. Under OC28 = B only the XY alignment remains.

#### OC30. Materials whose texture gradient cannot be derived

- **What**: how a resolve gets the mip level when, for example, a texture coordinate is read from another texture (flow maps, parallax).
- **Options**: A: such a material goes to the forward pass, where the hardware supplies derivatives. B: shade 2x2 pixel groups and take differences, as Nanite does. C: run only the coordinate part of the material three times, for the pixel and for its right and lower neighbour position **on the same triangle**, and take the difference.
- **Recommendation**: C.
- **Why**: ordinary materials stay on the one path you ruled (Q15.4 keeps forward for transparency and exotic lighting), and C needs no second draw, no helper pixels and no device feature. Cost: the coordinate part runs three times. A would conflict with Q15.4. B is what the evidence shows shipped; it is the upgrade if C is measured too slow. No source for C's cost was found.

#### OC31. G-buffer layout, no second normal (QSG.24)

- **What**: accept the 16 B layout of 19.4, plus 4 B only when a layered material is live, plus a separate diffuse-light image only when a subsurface material is live, and no slot for a second normal.
- **Options**: A: as in 19.4. B: always 20 B, simpler, 14.7 MB more at 1440p. C: A plus a second normal, 4 B more for every pixel.
- **Recommendation**: A (no second normal is the page's default).
- **Why**: the published layouts we found sit at about 12 to 20 B. Few materials need a second normal, and they can go forward.

#### OC32. Open closure stack now (Q16.9)

- **What**: you want authors to build their own lighting models (Q16.9). Your ruling Q16.1 says fixed layers now, open stack later. The two pull against each other. Should W16.1 open the stack already?
- **Options**: A: keep Q16.1; the class id, spare bits and `gLayer` are the seam for later. B: open now with a fixed store: what fits 16 or 20 B is deferred, larger is forward-class. C: open now with storage that grows per pixel, as Unreal's Substrate does (12 to 76 B in its published examples).
- **Recommendation**: A, your existing ruling. If you want it open now, B rather than C. The page has no default.
- **Why**: W15.3 waits for W16.1, so a bigger W16.1 delays the whole renderer. Under Q16.8 author models from closures run in the engine light loop, so B also needs a lighting dispatch per class or generated code in `light::shade`, and complex opaque materials are drawn twice. C adds a header, a per-tile complexity pass and a cost that grows with every layer. With A, an author can still write a model that reads lights itself; it goes forward (Q16.8).

#### OC33. ADR-0015 gains `shaderStorageImageExtendedFormats`

- **What**: compute may only write `A2B10G10R10` and `R16G16_SFLOAT` images where this feature is present.
- **Options**: A: require it. B: pack by hand into `R32_UINT`, which needs no feature. C: use `R16G16B16A16_SFLOAT` for both, which is always writable but adds 8 B per pixel.
- **Recommendation**: A, once W15.3 confirms it on both vendors and lavapipe.
- **Why**: normals and motion are sampled by later passes, and packed integers cannot be filtered. The feature covers both formats (spec). B is the fallback.

#### OC34. Light culling as its own chunk

- **What**: W15.3 owns light culling and waits for W16.1. Culling needs no material table.
- **Options**: A: split it out as W15.24 (spike of OC28, light record, `lights::cull`, `lights::grid`, used by today's forward shader), after W15.14, which builds `Views`. It reads today's light buffer in the `ViewLights` layout until W15.20 provides `ViewLights`. B: leave it in W15.3.
- **Recommendation**: A.
- **Why**: it can start earlier, lifts today's limit of 8 lights, fixes spot lights, and makes W15.3 smaller.

#### OC35. Tessellated materials until S18

- **What**: your ruling Q15.2 gives materials with tessellation or displacement a geometry variant that runs before the visibility buffer. If that variant uses the hardware tessellator, the resolve cannot find the triangle again (19.2). Q16.10 plans runtime cluster tessellation in S18.
- **Options**: A: no hardware tessellation in the visibility pass; such a material fails to load with a clear message until S18. B: a compute pass before the visibility pass writes the tessellated triangles into a buffer, which then draws and resolves like any mesh. C: such materials go forward.
- **Recommendation**: A.
- **Why**: S18 replaces B, so B would be built twice. C sends materials with ordinary lighting forward, against Q15.4. Displacement without new triangles still works through the deformation tiers of 19.2. If you need tessellated content before S18, choose B.

### 19.15 Is this the best?

The lean parts are deliberate: one list format, one light structure, one fallback path for everything unusual. The weakest point is that fallback. If many opaque materials end up forward-class, they are drawn twice and the deferred path loses its value. W15.3 should therefore count forward-class pixels in Dev; a high share reopens OC32. The alternative that avoids the second draw is to light such materials in compute straight from the visibility buffer. It stays on file, because Q15.2 rules exotic opaque materials forward and nothing is measured yet.

**Builder's calls**: names; workgroup sizes; the ten test permutations (19.11); static geometry only in W15.3 (19.2); the forward replay (19.6); the merge method in `shade::count`; `sliceNear` and `sliceFar`; block survivor limit in `lights::grid` (the spike had none: a shared bitmask with one bit per possible visible light); `invariant` or bias; the no-history rule of 19.10.

### 19.16 Row changes (Proposal, for the owner)

- **W15.3**: loses light culling (OC34 = A). Gains the G-buffer, shading bins, geometry-only bin, linear scene colour with a final tone-map pass, a live `MaterialSlots` path, the forward replay (18.9's bin key gains the forward pipeline), and the counters of 19.1 and 19.15. Depends on 19.11 items 1 to 5.
- **W15.24** (new, OC34 = A): execute, after W15.14.
- **W15.25** (new, deferred by the owner 2026-12-25): backup for a full light pool.
- **W11.5**: one new item (19.11 items 2, 3, 4, 6: gradients, sparse gradients, formats, `invariant`); B11 widens to integer textures.
- **W16.1**: inherits 19.7, the class ids, spare bits and `gLayer`, the chain rule in the material compiler (19.3), the wrap function (19.10), and the result of OC32.
- **W17.2**: measures the feedback density and adds forward writes.
- **W21.1**: reads the light grid and shares the slice function (OC29).

### 19.17 Sources

Read 2026-12-25 through research agents, in the parts cited; the Drobot timings of OC28 were checked against the slides.

1. Wihlidal, *Nanite GPU-Driven Materials*, GDC 2024. <https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Nanite+GPU+Driven+Materials.pdf>
2. Hable, *Visibility Buffer Rendering with Material Graphs*, 2021. <http://filmicworlds.com/blog/visibility-buffer-rendering-with-material-graphs/>
3. Cigolle et al., *A Survey of Efficient Representations for Independent Unit Vectors*, JCGT 2014. <https://jcgt.org/published/0003/02/01/paper.pdf>
4. AMD, *RDNA Performance Guide*. <https://gpuopen.com/learn/rdna-performance-guide/>
5. Etienne, *Large-Scale Terrain Rendering in Call of Duty*, SIGGRAPH Advances 2023. <https://advances.realtimerendering.com/s2023/Etienne(ATVI)-Large%20Scale%20Terrain%20Rendering%20with%20notes%20(Advances%202023).pdf>
6. Hillaire, de Rousiers, *Substrate*, SIGGRAPH Advances 2023. <https://advances.realtimerendering.com/s2023/2023%20Siggraph%20-%20Substrate.pdf>
7. Drobot, *Improved Culling for Tiled and Clustered Rendering*, SIGGRAPH Advances 2017. <https://advances.realtimerendering.com/s2017/2017_Sig_Improved_Culling_final.pdf>
8. Geffroy et al., *Rendering the Hellscape of Doom Eternal*, SIGGRAPH Advances 2020. <https://advances.realtimerendering.com/s2020/RenderingDoomEternal.pdf>
9. *MegaLights: Stochastic Direct Lighting*, SIGGRAPH Advances 2025 (Unreal light grid). <https://advances.realtimerendering.com/s2025/content/MegaLights_Stochastic_Direct_Lighting_2025.pdf>
10. G-buffer layouts: Lagarde, de Rousiers, *Moving Frostbite to PBR*, 2014 <https://seblagarde.files.wordpress.com/2015/07/course_notes_moving_frostbite_to_pbr_v32.pdf>; Valient, *Killzone 2*, 2007 <https://www.guerrilla-games.com/media/News/Files/Develop07_Valient_DeferredRenderingInKillzone2.pdf>.
11. Unity Graphics repository (URP Forward+, HDRP light lists; Unity Companion License, technique only). <https://github.com/Unity-Technologies/Graphics>

## 20. Part 4: dynamic-instance culling hierarchy (W15.7)

Written in W15.7, draft 2026-12-20. Scope: the [W15.7 row](work.md): a per-frame GPU-built culling hierarchy over dynamic (moving) instances for the owner's density goal (14.0 item 3), ids unchanged, filling the cull-node contract of 18.4, bounded by pipeline-kinds ruling 13; game policies for cell size and rebuild or refit cadence. Inputs not reopened: 14.0, 18.15.0 including the W15.8 owner round of 2026-12-20, large world 17, B8, ADR-0015, the pipeline-kinds rulings (13 in particular), geometry pool 10.x. Markers as in Parts 1 and 2. Numbers marked (measured) come from the [spike results](gpu-driven-spike-results.md) (RX 9070 XT, RDNA4); the baseline GPU of Q15.1 (RTX 4070) is not measured.

### 20.0 What the hierarchy is for

- **Today (W15.2).** Dynamic-pool blocks are `noBlockCull` (4.4, OC3): "a union of scattered movers rejects nothing", so every dynamic instance is read and tested once per cull batch, against every view of the batch.
- **Measured cost of that (run (a), one view).** 1M instances: 0.042 ms with 10 % moving, 0.060 ms with 50 % moving; the moving share costs through reads (+46 % reads, +43 % time), not through tests (measured). A hierarchy can save at most the reads of the dynamic instances that no view of a batch sees: about 0.02 ms at 1M and 50 % for one view (spike inference).
- **Multi-view (run (a2), OC11 = B for now).** The flat batch reads each instance once per batch and tests it against the batch's views; at this scale "reads decide and node tests are nearly free" (inference there). With the phase-mode key the owner's view sets are **two batches** per frame (main; all shadow views), more when the 18.8 cap splits the shadow batch.
- **So the hierarchy's case** (inference): it pays where (a) many batches or many views per batch read the whole dynamic pool, (b) the dynamic count is far above 1M, or (c) most movers are outside every view (large worlds). It does not pay by itself at 1M and one view. Section 20.10 measures the break-even before W15.9 builds anything.
- **Prior art (direction only).** Unreal Engine 5.4's release notes (read 2026-12-20 through a search summary; the page itself did not load) say hierarchical instance culling was enabled by default and its update optimised "mainly by separating static and dynamic primitives". A console variable `r.SceneCulling.TreatInstancedDynamicAsUnCullable` routes dynamic instanced primitives into an "uncullable" range with no cell; the only source read is an Epic forum bug report that sets it to 1 to reproduce a bug, so its default is probably 0 (not verified). How UE culls dynamic instances by default is therefore not known to us, and nothing here rests on it.

### 20.1 Candidates (owner call OC22)

| | A: flat (W15.2) | B: GPU dynamic block bounds | C: sorted leaves (recommended) | D: C plus a per-cell inner level | E: full per-frame BVH | F: host-kept loose grid |
|---|---|---|---|---|---|---|
| What | `noBlockCull` dynamic blocks | `scene::blockBounds` also over dynamic blocks, every frame | counting sort of dynamic ids by (caster, cell, Morton sub-cell); cut into leaves of up to 64 ids; bounds per leaf | C, plus one `kInner` node per (caster, cell) over its leaves | Morton sort plus a binary tree (LBVH: Karras 2012, Apetrei 2014; PLOC family up to H-PLOC 2024), its top cut into leaves | host bins each mover into fixed grid bins (id lists); bin bounds fixed, grown on the GPU |
| Rejects | nothing | only groups that move together (blocks are slot ranges, ids never move) | per leaf, about one sub-cell of nearby movers | per cell, then per leaf | per subtree | per bin |
| Fits OC11 = B (leaves are roots) | yes | yes | yes | its inner level goes unused | its inner levels go unused | yes |
| GPU dispatches per frame (20.2, 20.5) | none | one (known size) | about 8: refresh, fill, keys, three-dispatch bin scan plus group scan, scatter, leaves; all known size or indirect with a host bound | C plus one | sort (4 radix passes, each several dispatches) plus a tree pass per level or a bottom-up pass with cross-workgroup atomics | none |
| Build traffic per dynamic instance (calc, 20.6) | 0 | about 96 B | about 94 B with the bound cache plus about 130 B per slot written that frame; about 220 B without the cache | as C | about 200 B plus the tree | about 0 on the GPU; host work per bin crossing |
| ASL and Vulkan needs | none | none | workgroup memory, atomics (present) | as C | bottom-up builds need device-scope release and acquire and coherent access (ASL has neither, 18.7 B); persistent-thread variants need forward progress (not specified, research [7]) | none |
| Patents (20.11) | not searched | not searched | not searched; it builds no radix tree, so the Karras claim 1 we read does not apply as we read it | as C | the radix-tree construction appears to fall under Karras claim 1 as we read it (NVIDIA, active to about 2033); PLOC family not searched | not searched |
| Matches the row's "GPU-built per frame" | n/a | yes | yes | yes | yes | **no**: membership kept by the host |

- **Recommendation**: C, one level, rebuilt each frame (OC22, OC24); D is kept for the case that OC11 returns to C after the W15.2 re-measure; B is the measurement baseline of 20.10, not a shipped mode; E is out (its inner levels are unused under OC11 = B, ASL lacks its memory model, and its construction would need legal review first); F is the fallback if run (a3) shows C's build eating its saving, and it needs the owner, because it changes the row's goal wording (OC22).

### 20.2 Shape of C (Proposal)

- **Dynamic slot ordinals.** Dynamic-pool blocks all use the largest class, 256 slots (4.4). The host gives each dynamic-pool block a stable ordinal on allocation (lowest free first, freed with the block after its retire tag) and uploads `DynBlockFirst[ordinal]` (`u32`, the block's first slot). Dynamic slot `j = ordinal * 256 + lane` names instance `DynBlockFirst[j / 256] + j % 256`. `N = 256 x` the ordinal high-water mark, a host value; every per-slot pass dispatches over `N`.
- **Bound cache `DynCull`** (Proposal; 32 B per dynamic slot `j`; a `GpuSceneTables` table with 4.4's growth rule): `{ int3 cell; f32 radius; f32x3 centre; u32 bits }`. `centre` and `radius` are the derived instance bound (OC2 = B, Arvo, `boundGrow` of 18.5) as a sphere relative to `cell`, radius rounded up. `cell` is a copy of `InstanceTransform.cell` (large-world mode; fixed mode below). `bits` holds the cull class (u8, from `GeometryCullClass`), `castShadow`, `live` and `deformed` (the instance has a `deform` reference).
- **Who writes `DynCull`: `dyn::refresh`** (direct dispatch over a host list of dynamic slots, known size). The host lists every dynamic slot written in the scene update by any path: `scene::scatter` (moves), the bulk `UploadBufferRCmd` regions of 12.2 (spawns, hydrate, cold changes of flags, refs or masks), and despawns. `dyn::refresh` runs after all of the update's table writes, derives the bound from `InstanceTransform`, `InstanceRefs` and the geometry's box, and writes the whole entry (`live` clear on despawn). A write to `GeometryCullClass` (OC17, game or load) lists every live dynamic slot for that frame, because the cached class byte would otherwise go stale (18.4 node refresh (a)). A slot missing from the list is a bug the Dev check of 20.10 catches (coverage), not a silent case: with `live` clear the instance would be in no leaf.
- **Deformed instances.** Instances with `deformed` set are re-derived every frame by `dyn::keys`, which runs after the tier owners' bound pre-passes (18.5: pose bounds, override bounds), and written back to `DynCull`, so `dyn::leaves` reads the same bound. No other row writes the cache.
- **Dense cell index `DynCellIndex`** (host, GPU read-only, the `SlotIndex` pattern of 18.8): a hash map from the cell `int3` to a dense index `d`. The host knows the cell it uploads in each dynamic instance's `InstanceTransform` (the stateless split of large world 4.4; sticky cells are CPU-bound and view-only there), so it keeps a count per cell exactly as the GPU sees it. `d` is assigned when a cell gains its first dynamic instance, freed when it loses its last, and reused lowest first; `D` is the high-water mark of `d`, a host value. A lookup is a probe loop inside one thread, bounded by the table size.
- **Bin key.** `bin = ((caster ? 0 : 1) * D + d) * 8^b + morton_b(sub)`, where `sub` is the centre's sub-cell at `b` bits per axis (`dynamicSubcellBits`, 20.9): `floor((centre + size/2) * 2^b / size)` per axis, clamped to `[0, 2^b - 1]` because a bound's centre can lie outside its instance's cell (pivot offsets, large meshes) and the offset may be exactly `+size/2`. `size` is `worldCellSize` (256 m default, large world 4.4). Bins `B = 2 * D * 8^b`, known on the host. The order is: casters first, then cell, then Morton order of sub-cells inside the cell.
- **Group** = one (caster, cell) pair. Leaves are cut at group boundaries and every `L = dynamicLeafSize` ids inside a group, so every leaf lies in one cell and is either all casters or all non-casters.

**Placement.** Once per frame per scene, in the first graph that draws the scene after the update (the rule of 12.2 for uploads), on the graphics lane (12.2 lane rule): after `scene::scatter`, the upload copies, `scene::blockBounds` and the tier owners' bound pre-passes, before the first `cull::nodes`. `ids`, the GPU segment, its count and the overflow count are scene-owned and imported read-only by later graphs of the frame; one build serves every graph, batch and phase.

**Passes:**

0. `dyn::refresh` (above; skipped when the host list is empty).
1. Fill: `binCount` and the overflow counter to 0 (`fillBuffer`, as `cull::prepare`, 18.10).
2. `dyn::keys` (direct over `N`): a slot that is not live writes `bin = kNoBin`; re-derive and write back the bound of `deformed` instances; look up `d` (a miss appends the id to the overflow list, below, and writes `kNoBin`); compute `bin`; `rank = atomicAdd(binCount[bin], 1)` with a workgroup-memory pre-aggregation of equal bins (Builder's call; OC21 = B rules out subgroup arithmetic); write `{ bin, rank }`.
3. `dyn::scan`: OC12 C's scan over the `B` bins (known size; run (c)'s ASL scan is three dispatches, because ASL has no storage-buffer barrier inside a dispatch) gives `binFirst`; group `g`'s count is `binFirst` at its last bin plus that bin's count, minus `binFirst` at its first bin; one more dispatch scans the `2D` groups into `leafFirst[g]` (leaves of group `g` = `ceil(count_g / L)`) and writes the leaf total `F`, the overflow node count `ceil(o / 256)`, the GPU segment count and the indirect dispatch arguments (2D rule of 18.2).
4. `dyn::scatter` (direct over `N`): skip `kNoBin`; else `ids[binFirst[bin] + rank] = id`, no atomics. `ids` is `NodeInstanceIds` (18.4), `N` entries.
5. `dyn::leaves` (indirect, one workgroup of 64 per output node): for a leaf, find its group by a binary search over `leafFirst` (a loop of `log2(2D)` steps inside one thread); gather the members' `DynCull` entries by slot; reduce the union of their sphere boxes and the largest class distances in workgroup memory; write one `CullNode` into the GPU segment. The last `ceil(o / 256)` workgroups write the overflow nodes.

**Overflow list.** A map miss (the host map and the GPU disagree on a cell: a bug, or in fixed mode a rounding difference) takes `k = atomicAdd(overflowCount, 1)` and writes the id to `ids[N - 1 - k]` if `k < N` (the 18.4 guard; it cannot fire, because sorted and overflow ids together are at most the live dynamic count, so the two ends never meet). `dyn::leaves` writes them as indirect nodes of up to 256 ids from `ids[N - o]` on, `noBlockCull`, after the leaves in the GPU segment; Dev counts `o`. The instance is then in no leaf, so at-most-once holds; the frame stays correct, only slower.

**Fixed mode** (cells compiled out, large world call 1): `dyn::refresh` writes a virtual cell, `nearbyint(position / dynamicCellSize)`, into `DynCull.cell` and the centre relative to it; the host keys its map the same way in double. A rounding disagreement lands in the overflow list, not in a wrong leaf. Leaves in fixed mode write `cell = 0` and boxes in world coordinates (fixed-mode worlds have no cells to be relative to).

### 20.3 How C fills the cull-node contract (18.4)

| Contract item (18.4) | C |
|---|---|
| Leaf format | `CullNode` 48 B; `flags`: `kIndirect` set, `noBlockCull`, `kEscapedList`, `kStatic`, `kInner` clear (overflow nodes: `noBlockCull` set); `first` = first entry in `ids`; `count` bits 0-8 = members (`L <= 256`, 20.9); `cell` = the group's cell; `min`/`max` relative to that cell |
| Ids unchanged | yes: `ids` holds instance ids; no instance moves slot |
| GPU segment, count in a GPU counter, indirect dispatch | yes: `dyn::scan` writes the count; `cull::nodes` reads it (pipeline kinds (b1)). The leaf work list of `cull::nodes` counts the GPU segment's capacity in its host bound (18.4 work shape) |
| GPU segment capacity | `ceil(N / L) + 2D + 1`, a host bound: groups give at most `N/L + 2D` leaves (at most one partly filled leaf per group), overflow gives at most `o/256 + 1` nodes, and the sorted and overflow ids together are at most `N` with `L <= 256` (calc). This is the "guaranteed minimum fill" alternative the contract allows, instead of one leaf per instance |
| At most once | every live dynamic slot gets exactly one `{ bin, rank }` or one overflow entry, hence one position in `ids`, hence one node; dead and missed slots write `kNoBin` and are skipped by `dyn::scatter`; dynamic-pool blocks are not emitted as roots in a frame with leaves (all or nothing, set by the host per frame) |
| Disjoint from the escaped list | yes as written (OC27 asks whether escaped instances should join the sort) |
| Node distance (f16, rounded toward +infinity; shadow distance over casters only, -1 without casters) | `dyn::leaves` takes the largest `maxDistance` and `shadowMaxDistance` of its members' classes from `CullClasses`; non-caster leaves write -1, so every shadow view rejects them (18.3) |
| Node refresh | leaves are rebuilt every frame from `DynCull` and `CullClasses`, so a `CullClasses` write needs nothing; a `GeometryCullClass` write re-runs `dyn::refresh` over every live dynamic slot in that frame (20.2), the dynamic twin of 18.4 refresh (a); a `castShadow` or class change of one instance is a listed write (refresh (b)) |
| Obligation (1): per batch, `{ node, viewMask }` in and out | no inner levels; leaves enter the root list with the full batch mask, as OC11 = B treats every leaf |
| Obligation (2): bounds conservative for every view kind | the leaf box contains every member's derived bound (union of rounded-up spheres), so frustum, ortho box and sphere tests are conservative |
| Obligation (3): known level count or an in-workgroup walk | one level; every dispatch has a known size or a host-bounded indirect count (20.5) |
| Obligation (4): distances on inner nodes | no inner nodes in C; D's cell nodes take the maximum over their leaves |
| Obligation (5): Dev count | leaves tested per batch view, leaf fill histogram, overflow count `o`, and the ratio of leaf box volume to the members' box volume |

### 20.4 Views, shadows and HZB

- **Multi-view batching (OC11 = B, for now).** The leaves are roots of every batch: `cull::nodes` dispatches over the host segment directly and over the GPU segment count indirectly, tests each leaf against every batch view, and passes `{ leaf, mask }` to `cull::instances`. A dynamic instance is then read only in batches where some view passes its leaf, and tested only against the views of the surviving mask, instead of every view of the batch. One build serves all batches, both phases and every graph of the frame (20.2 placement).
- **If OC11 returns to C** (W15.2 re-measure): D adds one `kInner` node per group, children its leaves (contiguous leaf ids written into `NodeChildren`); two fixed levels; expansion with one workgroup per inner node, the C' shape that removed C's serial-expansion loss in (a2).
- **Shadow views (OC20 = A; W15.8 round: W19.1 designs B or C for the cascades).** The caster bit in the key keeps non-casters out of caster leaves, so the shadow batch rejects them at leaf level; caster leaves carry caster-only shadow distances. Leaf boxes are the natural unit for W19.1's receiver-based caster culling (C) and for a shadow HZB (B); neither is designed here. The owner's re-check of cascades and local lights with LODs, B and C against A (18.15.0 W15.8 round) includes the dynamic share once C exists.
- **Two-phase HZB (OC13 = A).** Unchanged. Leaves have no occlusion test (the contract's node test is distance and volume); phase 1 tests instances against the previous HZB with current bounds, failures go to the per-instance retest list, phase 2 needs no leaves. A node-level HZB test is a later option (it would need a node retest list) and is not proposed.
- **Critical path.** The build's dispatches (about 8, 20.1) sit between the scene writes and phase 1's `cull::nodes`, on the critical path; no queue lanes exist (18.13). A refit (OC24 B) shortens this to refresh plus one pass in the frames between rebuilds.

### 20.5 Bounded rounds (pipeline-kinds ruling 13)

Every dispatch of C has a size the host knows: `dyn::refresh` over the host's written-slot list, the fill, `dyn::keys` and `dyn::scatter` over `N`, `dyn::scan` over `B` bins and `2D` groups (scan rounds from those sizes, (c2)), `dyn::leaves` indirect over a GPU count with a host upper bound (`ceil(N / L) + 2D + 1`). The only data-dependent loops are inside one thread (the map probe, the leaf's binary search) or one workgroup (the member reduction). No chain depends on data, and no workgroup waits for another. E's bottom-up tree builds are excluded on this count too: their depth depends on the data unless the build is a radix tree or a fixed-level split.

### 20.6 Memory and traffic (calc)

At `N = 1M` dynamic slots, `L = 64`, `b = 2`, `D = 4 096` cells (a 16 x 16 km area of 256 m cells; an estimate):

| Buffer | Size | Life |
|---|---|---|
| `DynCull` | 32 B x 1M = 32 MB | persistent |
| `{ bin, rank }` | 8 B x 1M = 8 MB | transient, dead after `dyn::scatter` |
| `binCount`, `binFirst` (`B = 524 288`) | 4.2 MB | transient |
| `ids` (`NodeInstanceIds`) | 4 MB | frame (both phases, all batches, all graphs) |
| Nodes | `(15 625 + 8 192 + 1) x 48 B` = 1.1 MB, against the contract's default of one leaf per instance, 48 MB | frame |
| `DynCellIndex`, `DynBlockFirst` | under 0.2 MB | persistent, host-written |

About 50 MB at 1M dynamic, 12 MB of it aliasable. With `D = 64` (the spike scene) the bins shrink to 8 192. At `b = 3` and `D = 4 096` the bins are 4.2 M and their two arrays 34 MB.

**Traffic per frame** (calc; 640 GB/s and the 64 MB last-level cache are from knowledge, not measured):

- Per dynamic instance: `dyn::keys` reads 32 B and writes 8 B; `dyn::scatter` reads 8 B and writes 4 B; `dyn::leaves` reads 4 B plus a 32 B gather: about 88 B.
- Per bin: the fill writes 4 B, the scan reads and writes about 8 B: about 12 B x `B`. At the table's values 6.3 MB, about 6 B per instance, so about 94 B per dynamic instance. At `b = 3` and `D = 4 096`, 50 MB, about 50 B per instance at 1M and about 500 B at 100 K: the bin term grows with cells times `8^b`, not with movers, which is why `b` is capped at 3 (20.9).
- Per slot written that frame: `dyn::refresh` reads the transform (64 B), the refs (32 B) and the geometry box, and writes 32 B: about 130 B. Most of it was just written by `scene::scatter` and may still be in the last-level cache (inference), so this is an upper bound.

A flat batch reads 96 B per dynamic instance (OC11 table). So C's build costs between about 0.98 flat batch reads (nothing moves) and about 1.65 (50 % moving) or 2.3 (all moving) by bytes; it saves `96 B x` the share of dynamic instances rejected per batch, summed over the batches. **Break-even** (inference, calc): the rejected shares summed over the frame's batches must exceed the build's ratio. Main view at most 70 % rejected (28.5 % of instances lie in the main frustum, measured; leaves of 64 m sub-cells reject less than single instances) plus one shadow batch (about 40 %, OC11's assumed cascade reach of 60 %, an estimate) is at most 1.1: about even with nothing moving, and a loss by bytes at a high moving share unless the cache absorbs the refresh. More batches (cap splits), rejection-heavy large worlds or far higher densities move it in C's favour. Without the cache, `dyn::keys` and `dyn::leaves` read 96 B each and the build costs about 2.3 flat batch reads whatever moves (no refresh, calc). Bandwidth arithmetic overstates time on this GPU: (a) read 719 K instances (69 MB) in 0.058 ms, faster than 640 GB/s allows, so the last-level cache absorbs part of it (inference); it absorbs part of both flat and C, in proportions only (a3) can show.

### 20.7 Large world

- Leaves lie in one cell, so a leaf's box is in that cell's frame in f32 with no precision loss; the culling converts it to the group reference once per batch (18.3), as for static blocks.
- A view-group or reference-cell change does nothing to the hierarchy (cell space, large world ruling 24's spirit: keyed in integer cell space).
- Large movers (a ship, a large creature) widen their leaf's box and keep small neighbours from being rejected. Not handled in the key now; (a3) measures it with one large mover per cell, and a size bit joins the key only if it matters (OC23).

### 20.8 Escaped static instances

As written, the escaped list stays its own `noBlockCull` path (18.4 disjointness). Its economics are the same as the dynamic pool's: a destruction-heavy scene can escape many statics. OC27 asks whether they join the sort; that needs a bound source for them too (`DynCull` is per dynamic slot).

### 20.9 Game-facing policies (per world; OC25)

The row's "cell size" policy is `dynamicSubcellBits` in large-world mode (the cell is `worldCellSize`, a world setting already) and `dynamicCellSize` in fixed mode.

| Setting | Default | Range (validated at load) | Meaning |
|---|---|---|---|
| `dynamicCulling` | from run (a3) (OC25) | `flat`, `sortedLeaves` | `flat` (W15.2) or `sortedLeaves` (C) |
| `dynamicSubcellBits` `b` | 2 (estimate, measured in (a3)) | 0 to 3 | sub-cell edge = cell size / 2^b (64 m at the 256 m default); each step tightens leaves and multiplies the bins by 8 (20.6) |
| `dynamicLeafSize` `L` | 64 (estimate) | 1 to 256 (the 9 count bits of 18.4) | ids per leaf; smaller leaves reject more and cost more leaf tests per view |
| `dynamicCellSize` | the large world cell size | power of two | fixed mode only (20.2) |
| `dynamicRebuildInterval` | 1 (rebuild every frame) | 1 to 16 | exists only if OC24 = B; frames between rebuilds, refit in between |

Within these ranges the settings are speed only: a bad value never changes the visible set, because every instance test still runs on its own derived bound.

### 20.10 What must be measured: run (a3) (Proposal)

A follow-up run in the W15.8 harness (it has run (a)'s and (a2)'s cull shaders and OC12 C's count, scan and scatter in ASL), RX 9070 XT, same method (RelWithDebInfo, 200 frames after 50, 3 repeats, CPU reference of the visible set per view, Dev uniqueness check), plus a **coverage check**: every live dynamic id appears exactly once in `ids` (sorted or overflow), and every leaf box contains each member's bound. It decides OC22, OC23 and OC24 "for now", before W15.9 starts; W15.9 re-measures on the RTX 4070 (Q15.1 baseline) and, if available, the RX 7600 floor, and the default of OC25 is re-checked there.

| Parameter | Values |
|---|---|
| Dynamic slots | 100 K, 1M, 4M (static 900 K as in (a2)) |
| Cells | the spike's 64 cells; and 4 096 cells (spread world) at 1M, for the bin term of 20.6 |
| Moving share of the pool | 10, 50, 100 % |
| Distribution | uniform; crowds (groups of 200); streams along lines (traffic); one large mover per cell |
| Speed | walking (2 m/s), vehicles (30 m/s), projectiles (300 m/s), for OC24 B's decay |
| View sets (OC11 = B batches) | 1; 5; 21 (25 m and 2 % reach); 21 with the cap at 8 (several batches) |
| Options | A flat (baseline); B dynamic block bounds; C with and without `DynCull`; C with `b` = 1, 2, 3 and `L` = 32, 64, 128; OC24 B with rebuild every 4, 8, 16 frames |
| Metrics | ms per build dispatch (refresh separately); ms of `cull::nodes` plus `cull::instances` per batch; frame total against A; MB read; leaves tested and instances read per view; leaf fill; leaf box volume over members' volume; p95 of `dyn::keys` in the crowd case (atomic contention, cf. run (j)) |

Decision rules (thresholds are estimates for the owner to confirm):

- **Measurement rule (owner, 2026-12-20; repeats amended 2026-12-25).** An option counts as faster if it wins in all repeats (at least 7) by more than the repeat spread (largest minus smallest repeat value) at the configuration that matters; there is no fixed percentage. Memory, bandwidth, scalability and noise are weighed too, and every call states that the number of repeats, and that one GPU (RX 9070 XT) is not statistically strong evidence. The bars below were written before this rule; they stay visible as "former bar" and are no longer the test. Amended 2026-12-25: 7 repeats are the baseline, more depending on the test and setup; results measured before this used 3.
- **OC22 and OC25.** `sortedLeaves` becomes default if it is faster than flat by the measurement rule on the 21-view set, 1M, 50 % moving, and not slower on the 1-view set. Otherwise flat stays default, W15.9 deferred, and the trigger is recorded: the dynamic count or batch count where (a3)'s 4M or cap-8 rows turn. If C's saving in the cull passes is below its own build cost on every view set and size, F goes to the owner (OC22). Former bar: frame total (build plus batches) at least 10 % below flat on the 21-view set, and not slower than flat by more than 0.02 ms on the 1-view set.
- **Cache.** `DynCull` is kept if it is faster by the measurement rule against deriving bounds in the build, 1M 50 % moving. Former bar: saves more than 0.02 ms per frame.
- **OC24.** Refit is adopted if it is faster than rebuild-every-frame at 4M by the measurement rule, with leaf box volume growing less than 2x over the interval at vehicle speed. Former bar: saves more than 0.05 ms per frame.
- **OC23.** `b` and `L` defaults are the fastest on the 21-view set at 1M (64-cell and 4 096-cell scenes) by the measurement rule; a size bit joins the key if the large-mover case is slower by the measurement rule. Former bar: costs more than 10 %.

**Result (2026-12-20).** Run (a3) is measured, see the [run (a3) results](gpu-driven-spike-results.md#run-a3-dynamic-instance-hierarchy-w157). By the rules above flat stays the default and W15.9 is deferred, with no trigger inside the measured range (no row crosses the 10 % line, 4M and cap 8 included). `DynCull` would be kept (saves 0.197 ms at 1M, 50 % moving, 21 views). OC24: refit every 4 frames passes at vehicle speed (growth 1.95x); every 8 also stays under 2x by its median of repeats (1.987x; only repeat 3 reaches 2.001x); owner confirmed every 4 (2026-12-20). OC23: at 128 m cells b1 L32 was fastest; at 256 m cells (the design's size, re-run 2026-12-20, see the results page) b2 L64 (64 m sub-cells) is fastest (0.837 against 0.916 ms); no size bit. Flat still wins at 256 m cells. C's saving is below its build cost everywhere, so F is not designed now; the owner ruled it the first thing to try if dynamic culling ever shows as a cost (2026-12-20, see 20.13.0).

### 20.11 Sources, licences and patents

- Karras, "Maximizing Parallelism in the Construction of BVHs, Octrees, and k-d Trees", HPG 2012 (research.nvidia.com PDF; abstract and method summary read 2026-12-20, not the full text): Morton codes, sort, radix-tree hierarchy, bottom-up boxes with an atomic flag per node. Pre-2015, kept as the origin of LBVH.
- **Patents on it (NVIDIA, inventor Karras, priority 2012-03-09; Google Patents pages read 2026-12-20; status and dates are Google's assumptions).** US 9,965,821 B2 "Fully parallel in-place construction of 3D acceleration structures in a graphics processing unit": active, adjusted expiration 2033-09-17. Claim 1 as read (paraphrase): building a binary radix tree over sorted primitives with temporary storage linear in their number, a highest differing bit per range of primitive indices, a binary search for the range length, and "an internal node built in parallel with one or more of its ancestor nodes"; Morton codes in dependent claim 2 (from the earlier reading, not re-checked). US 9,396,512 B2 (k-d trees, octrees and quadtrees): active, adjusted expiration 2033-10-06, claims not read. US 9,721,320 B2 (BVH variant): active, adjusted expiration 2033-11-18, claims not read. Aila and Karras, "Agglomerative treelet restructuring for bounding volume hierarchies", US 9,817,919 B2 (priority 2013-06-10): active, adjusted expiration 2036-01-30, claims not read. **Reading (ours, not lawyers, not a legal opinion):** C builds no radix tree and no internal nodes (a counting sort by a bin key and fixed-size chunking), so it does not perform claim 1's construction as we read it. No search was made for patents on sort-and-chunk culling hierarchies; C, D and F are "not searched", not "clear". E would need legal review before it is built.
- Apetrei, "Fast and Simple Agglomerative LBVH Construction", CGVC 2014 (from knowledge, not verified): bottom-up build where the last thread to reach a node continues. Needs device-scope ordering; patent status not searched.
- PLOC (Meister and Bittner, IEEE TVCG 2018, from knowledge), PLOC++ (Benthin et al., PACMCGIT 5(3), 2022; listing read), H-PLOC (Benthin, Meister, Barczak, Mehalwal, Tsakok, Kensler, PACMCGIT 7(3), article 30, 2024, HPG 2024 best paper second place; ACM and GPUOpen listings read 2026-12-20; the paper PDF was fetched but not readable here): "similar BVH quality in just a single kernel launch", 1.1 to 3.6x faster whole builds than PLOC++ or ATRBVH (abstract). Ray-tracing quality is not what culling leaves need; how H-PLOC synchronises across workgroups is from knowledge, not verified. Patent status of the PLOC family: not searched.
- Refit against rebuild: Kopta et al., "Fast, Effective BVH Updates for Animated Scenes", I3D 2012 (from knowledge, not verified): refit quality decays with motion, periodic rebuild or local restructuring recovers it. Pre-2015; only the general point is used (OC24).
- Loose grids and octrees (Ulrich, Game Programming Gems 2000, from knowledge): the idea behind F. Patent status not searched.
- Unreal Engine 5.4 release notes (Epic documentation; read 2026-12-20 only through a search summary, the page did not load): hierarchical instance culling on by default (`r.SceneCulling`), its update optimised "mainly by separating static and dynamic primitives", explicit cell bounds, better with many local lights. Epic forum bug report (read via search, 2026-12-20): `r.SceneCulling.TreatInstancedDynamicAsUnCullable` set to 1 routes dynamic instanced primitives into an "uncullable" range outside every cell; default not stated (probably 0). A forum report names 64-instance chunks (not verified). No Unreal source was read; none is used (EULA).
- Haar and Aaltonen, SIGGRAPH 2015 (research [1]): a 2.3 ms culling table on Xbox One with 250 K moving objects (corrected reading, research.md); 2015 console hardware, direction only.
- Sorting: reduce-then-scan radix and counting sorts are textbook. Single-pass sorts with decoupled look-back (Merrill and Garland 2016; Onesweep, Adinets and Merrill 2022; from knowledge) need forward progress between workgroups, which Vulkan does not specify (research [7]); not used. AMD FidelityFX Parallel Sort is MIT-licensed (from knowledge, not verified); if read, only MIT-listed paths, as for SPD (18.16).
- Not found or not read: Activision's and Ubisoft's later talks on dynamic instances in GPU-driven pipelines (no specific source checked; nothing is cited from them).

### 20.12 Risks

1. **The case may not hold at the owner's view sets** (20.6: at best about even at 1M and two batches, a loss by bytes at a high moving share). Mitigation: run (a3) decides before W15.9 is built (OC25).
2. **Gathered instance reads.** Leaves are id lists, so `cull::instances` reads transforms by id, not as a block's contiguous slots; the escaped list already pays this. (a3) measures it against flat.
3. **Atomic contention in `dyn::keys`** for crowds in one sub-cell (run (j): a hot counter's p95 was 2.6x its median). Mitigation: workgroup pre-aggregation, smaller sub-cells.
4. **Critical-path latency** of about 8 dispatches before phase 1, with no async lane (18.13).
5. **Write-path coverage.** Every path that writes a dynamic instance must list its slot for `dyn::refresh` (20.2); a missed path hides the instance. Mitigation: one host function owns the list; the Dev coverage check (20.10) catches a miss.
6. **Host map consistency.** A disagreement is safe (overflow list) but slow; Dev counts it.
7. **Bin term at fine sub-cells** in spread worlds (20.6). Mitigation: `b <= 3`, (a3)'s 4 096-cell scene.
8. **Large movers** widen leaves (20.7).
9. **Non-deterministic order inside a bin** (atomic ranks): the visible set is exact, leaf membership and draw order vary between frames; debug captures should not compare leaf ids.
10. **Capacity guard.** The GPU segment holds `ceil(N / L) + 2D + 1` nodes; if a bug exceeds it, the 18.4 guard drops the node and counts it, which would drop draws. The bound is exact by construction (20.3); the Dev uniqueness and coverage checks catch violations.

### 20.13 Owner calls (Part 4)

#### 20.13.0 Rulings (2026-12-20)

Owner ruling 2026-12-20, all six "for now" (provisional: run (a3) or new need can reopen them). Call text below unchanged.

1. **OC22 = C, for now (2026-12-20).** Sorted leaves, pending run (a3); F (host-kept loose grid) is the fallback if (a3) shows C's build eating its saving.
2. **OC23 = A, for now (2026-12-20).** Key (caster, cell, Morton sub-cell) and leaf cut as recommended; `b` and `L` defaults from (a3).
3. **OC24 = A, for now (2026-12-20).** Rebuild every frame.
4. **OC25 = A, for now (2026-12-20).** Per-world settings; the default mode (and so the go or no-go of W15.9) from (a3)'s rule.
5. **OC26 = B, for now (2026-12-20).** Amends the size wording of OC19's dynamic term (host cell occupancy); not a flip of OC19 = D.
6. **OC27 = A, for now (2026-12-20).** The escaped list stays its own path.

Run (a3) rulings (owner, 2026-12-20, after the [run (a3) results](gpu-driven-spike-results.md#run-a3-dynamic-instance-hierarchy-w157)):

7. **OC22 and OC25 (2026-12-20).** Flat stays the default for dynamic instances; W15.9 is deferred.
8. **Option F (2026-12-20).** The host grid is not designed now. It is the first thing to try if dynamic culling ever shows as a cost.
9. **OC24 (2026-12-20).** If leaves are ever built: refit every 4 frames (confirmed by the owner 2026-12-20; every 8 also stays under 2x by its median of repeats, 1.987x, only repeat 3 reaches 2.001x).
10. **OC23 (2026-12-20, restated).** If leaves are ever built: 64 m sub-cells (`b = 2` at the design's 256 m cells), leaf size back to the default `L = 64`, no size bit. This replaces "`b = 1`, `L = 32`", which was set at 128 m cells; at 256 m cells `b = 2`, `L = 64` is faster (0.837 against 0.916 ms, 21 views). The `DynCull` cache would be kept (by the 20.10 rule).
11. **Measurement rule (owner, 2026-12-20; repeats amended 2026-12-25).** An option counts as faster if it wins in all repeats (at least 7) by more than the repeat spread at the configuration that matters, no fixed percentage; memory, bandwidth, scalability and noise are weighed too; every call states that the number of repeats, and that one GPU (RX 9070 XT) is not statistically strong evidence. See 20.10 (old fixed bars kept as "former bar") and the threshold audit in 18.15.0.

#### OC22. Shape of the dynamic-instance hierarchy (pending (a3)) (Decided C, 2026-12-20)

(a3) result: flat stays default, C is 65 % slower at 21 views and its saving is below its build cost everywhere, owner ruled 2026-12-20: flat stays the default, F is not designed now (first thing to try if dynamic culling ever shows as a cost), W15.9 deferred.

- **What**: how dynamic (moving) instances get culled per group instead of one by one, as today's `noBlockCull` pool does, within the cull-node contract of 18.4, OC11 = B (leaves are roots, no level above them) and pipeline-kinds ruling 13.
- **Options**:
  - A: keep flat. Dynamic blocks stay `noBlockCull` (W15.2 as built).
  - B: GPU bounds for dynamic blocks. Rejects only instances whose slots happen to move together; ids never move, so a block's movers are scattered.
  - C: sorted leaves. Each frame, sort the dynamic ids by (caster, cell, Morton sub-cell) with a counting sort, cut them into leaves of up to 64, write one 48 B indirect `CullNode` per leaf. One level, about 8 dispatches of known size (refresh of changed bounds, fill, keys, a three-dispatch scan plus a group scan, scatter, leaves).
  - D: C plus one inner node per (caster, cell). Only useful if OC11 goes back to C.
  - E: a full per-frame BVH (Morton sort plus LBVH, or the PLOC family up to H-PLOC 2024).
  - F: a host-kept loose grid. The host bins each mover into fixed grid bins; the GPU only grows the bin bounds.
- **Recommendation**: C, pending (a3). D stays on file for OC11 = C. B is only the measurement baseline. E is out. F is the fallback if (a3) shows C's build cost eating its saving.
- **Why**: C is the simplest shape that rejects movers per view: about one sub-cell of nearby movers per leaf, all known sizes, every instance in exactly one leaf by construction, and it reuses OC12 C's scan. Under OC11 = B any inner level goes unused, so a tree (E) buys nothing for culling. E also needs a memory model ASL lacks (device-scope release and acquire, coherent access), and its classic radix-tree construction appears to fall under an active NVIDIA patent claim until about 2033 as we read it (one claim read, not a legal opinion). C builds no such tree; no patent search was made for C's own shape. F moves the work to the host and contradicts the row's accepted goal "GPU-built per frame", so it needs your call, not mine. Honest caveat: by bytes C's build costs about one flat read of the dynamic pool when nothing moves and about 1.65 reads at 50 % moving (each moved instance's bound is re-derived), while the saving with two batches per frame is at most about 1.1 reads. C wins only with more batches, larger worlds or more than 1M movers, or if the cache absorbs the re-derive. Hence (a3) before W15.9.

#### OC23. Sort key and leaf cut (shape now, defaults pending (a3)) (Decided A, 2026-12-20)

(a3) result: at 128 m cells fastest at 1M, 21 views b1 L32 (64 cells 0.827, 4 096 cells 0.609), no size bit; at 256 m cells (the design size, re-run 2026-12-20) b2 L64 is faster (0.837 against 0.916). Owner restated 2026-12-20: if leaves are ever built, 64 m sub-cells (`b = 2` at 256 m cells), leaf size the default 64, no size bit.

- **What**: what decides which movers share a leaf, and how big a leaf is.
- **Options**:
  - A: (caster, cell, Morton sub-cell at `b` bits per axis), leaves cut at every (caster, cell) boundary and every `L` ids. Defaults `b = 2` (64 m sub-cells at the default 256 m cell; allowed 0 to 3), `L = 64` (allowed 1 to 256).
  - B: A plus a size bit, so large movers (ships, large creatures) get their own leaves and do not widen their neighbours'.
  - C: A without the caster bit (mixed leaves).
- **Recommendation**: A. B only if (a3)'s large-mover case costs more than 10 %.
- **Why**: one cell per leaf keeps the box in that cell's f32 frame with no precision loss (large world). The caster bit lets every shadow view reject non-caster leaves outright through the existing "-1 shadow distance" rule (18.3), which matters while cascades are over budget (OC20, W15.8 round). The cut gives a guaranteed minimum fill, so the GPU segment holds `ceil(N / 64)` plus two per cell plus one instead of one leaf per instance (1 MB against 48 MB at 1M, calc). `b` and `L` are speed knobs only and never change what is drawn; `b` stops at 3 because each step multiplies the per-cell bin counters by 8, which in a spread-out world costs more than the sort itself (draft 20.6).

#### OC24. Rebuild or refit cadence (pending (a3)) (Decided A, 2026-12-20)

(a3) result: refit every 4 frames passes at vehicle speed (growth 1.95x, saves about 0.41 ms at 4M); every 8 reaches 2.001x only in repeat 3 (median of repeats 1.987x, under 2x); owner confirmed 2026-12-20: if leaves are ever built, refit every 4 frames.

**Event-driven or partial rebuilds (owner question 2026-12-20).** GPU-decided indirect dispatch can skip the sort passes (keys, scan, scatter: about 0.60 ms of the 2.13 ms build at 4M) when no leaf grew past the bound, and a per-cell re-sort can limit it to cells that changed; refresh and leaf boxes (1.53 ms at 4M) are paid every frame whatever the cadence, so neither brings C below flat in (a3). Not measured.

- **What**: whether leaves are rebuilt every frame, or rebuilt every k frames with only their boxes refitted in between.
- **Options**:
  - A: rebuild every frame (about 8 dispatches).
  - B: rebuild every `dynamicRebuildInterval` frames; in between keep the membership and recompute each leaf's box from its members' current bounds (refresh plus one pass). Boxes stay correct, but they grow as members drift apart, so culling gets looser until the next rebuild. Spawned instances go to a fallback list until the next rebuild. A frame that reuses a slot freed since the last rebuild forces a rebuild, because otherwise the reused slot sits in its old leaf and in the fallback list at once and is drawn twice (a freed slot returns after its retire tag, the interval is up to 16).
  - C: adaptive: rebuild when a GPU counter of leaf-box growth passes a threshold. The host learns it through readback a frame or more late.
- **Recommendation**: A for now. B if (a3) shows it saves more than 0.05 ms at 4M dynamic with leaf boxes growing less than 2x over the interval at vehicle speed.
- **Why**: the sort is cheap relative to a frame (about 94 B of traffic per dynamic instance, moving or not, plus the re-derive of moved ones; calc), and rebuild-every-frame has no decay, no state across frames and no spawn, despawn or slot-reuse bookkeeping. Refit decay is well known in the BVH literature (Kopta et al. 2012, from knowledge, not verified). C needs a readback loop for a speed knob, which is not worth it yet.

#### OC25. Game-facing policies and the default mode (go or no-go of W15.9; pending (a3)) (Decided A, 2026-12-20)

(a3) result: flat stays the default, W15.9 deferred, no trigger inside the measured range; owner ruled 2026-12-20: flat stays the default, W15.9 deferred.

- **What**: which per-world settings exist, their defaults, and whether `sortedLeaves` or `flat` is the default for a new world.
- **Options**:
  - A: settings `dynamicCulling { flat, sortedLeaves }`, `dynamicSubcellBits` (0 to 3), `dynamicLeafSize` (1 to 256), `dynamicCellSize` (fixed mode only), plus `dynamicRebuildInterval` only if OC24 = B. Ranges are checked at load. The default mode comes from (a3)'s rule: `sortedLeaves` if it is at least 10 % faster than flat on the 21-view set at 1M with 50 % moving and not more than 0.02 ms slower on one view; otherwise `flat`, with W15.9 deferred and its trigger recorded (the dynamic or batch count where C crosses 10 %).
  - B: no setting; always `sortedLeaves` once W15.9 lands.
  - C: an automatic switch by the host on the dynamic count and the batch count.
- **Recommendation**: A.
- **Why**: games differ by orders of magnitude in moving density, and you asked for game-facing knobs (the row's "cell size" knob is `dynamicSubcellBits`, since the cell itself is the world's `worldCellSize`). A keeps them few and speed-only: within their ranges a bad value never changes what is drawn. The measured flat cost is small (0.06 ms at 1M with 50 % moving, one view), so building W15.9 on a calc that says "at best about even" would be premature. The rule makes the go or no-go explicit. C adds a heuristic before there is data for it.

#### OC26. OC19's dynamic term from host cell occupancy (amends OC19 size wording) (Decided B, 2026-12-20)

- **What**: OC19 is ruled D, whose size is option A (confirmed in the W15.8 round): each view's lists are sized by the static blocks its volume intersects "plus all dynamic instances". At 4M movers that dynamic term dominates every view, the 16 small local lights included.
- **Options**:
  - A: as ruled: all dynamic instances per view.
  - B: the host already keeps a mover count per cell (for C's cell map). Count only the movers of the cells whose box, grown by the largest dynamic bound, intersects the view. CPU positions contain GPU bounds under the same condition OC19 already relies on (open check, 16).
- **Recommendation**: B, applied with W15.9, or in W15.2 if its re-measure of run (i) shows the dynamic term above 30 % of a view's bound.
- **Why**: it keeps "overflow cannot occur" and makes the bound follow the view, as OC19 already does for static content. It costs one box test per occupied cell per view on the host, a few thousand at most. Run (i) gives no evidence either way yet: its variant that counted the dynamic pool separately came out equal to A and was not investigated. It changes the wording of OC19's dynamic term and not the rule D, which is why it is a call.

#### OC27. Escaped static instances in the sort (Decided A, 2026-12-20)

- **What**: static instances that start moving keep their id and go to the escaped list, which is culled per instance with `noBlockCull` (4.4). A destruction-heavy scene can escape many of them.
- **Options**:
  - A: as now. The escaped list stays its own path, disjoint from the dynamic leaves.
  - B: escaped instances join C's sort (they are movers), and the escaped list is emitted only in frames without leaves. 18.4's disjointness sentence changes to "the escaped list and W15.7's leaves are never emitted together".
- **Recommendation**: A now. B is a W15.9 option to take if (a3) or a game shows escaped counts above about 10 K.
- **Why**: A needs no contract change, and the escaped list is expected to be small (instances settle and return to their block). B is a moderate change once C exists: one more id source for `dyn::keys`, plus a bound cache for escaped instances (the cache covers dynamic-pool slots only). There is no need to decide it before a scene shows the need.

### 20.14 Is this the best?

- **OC22 C** is my best GPU-built shape under OC11 = B and ruling 13: one level, known sizes, at-most-once by construction, no patent question as we read the one claim read, and it reuses OC12 C's scan. Whether any GPU-built shape beats flat at the owner's view sets is unverified (calc says at best about even at 1M with two batches); F may be cheaper on the GPU and is recorded with its conflict.
- Unverified: every cost (run (a3)); the last-level cache effect on flat, on C's build and on `dyn::refresh`; the claim reading of the Karras family (one claim read, no legal review, foreign family, continuations and the other three patents' claims not read; sort-and-chunk patents not searched); H-PLOC's synchronisation; how UE culls dynamic instances by default; that every host write path lists its slot for `dyn::refresh` (a bug check, 20.10, not a design assumption).

### 20.15 Row changes (Proposal, for the owner)

- **W15.8**: gains run (a3) as a follow-up in the same harness (20.10), before W15.9.
- **W15.9**: "Done when" gains (a3)'s rule and the coverage check; the row is deferred with a recorded trigger if (a3) keeps flat as the default (OC25). Its plan is written after W15.7 is accepted. Its scope includes the host's written-slot list over every write path (12.2's scatter and bulk regions, spawn, despawn, `GeometryCullClass` writes), `DynBlockFirst` and `DynCellIndex`.
- **W15.2**: scope gains the per-cell dynamic counts on the host and `DynCellIndex` only if OC26 = B (they serve OC19 without C).
- **18.4**: the disjointness sentence changes only if OC27 = B. 18.4 and 18.17 gain a pointer to section 20.
- **W19.1**: input note: leaf boxes of C are available to receiver-based caster culling (20.4).

Applied 2026-12-20 (owner rulings of 20.13.0): W15.8, W15.9, W15.2 and W19.1 rows updated; 18.4's disjointness sentence unchanged (OC27 = A); the pointers in 18.4 and 18.17 are in place.
