# GPU-Driven Renderer (Design)

**Status**: design, part 1 of 3 (W15.1, data contracts and binding) drafted 2026-12-18, revised the same day after an adversarial review (17 findings applied); all owner calls (section 14, OC1 to OC10) ruled 2026-12-18, several "for now" (section 14.0); the new work ids of section 17 (W11.8, W12.5, W02.21, W14.3, W18.9 to W18.11, W15.6) accepted 2026-12-18 and created as rows. Parts 2 (W15.4) and 3 (W15.5) are later sections of this page (sections 18 and 19). Work chunk [W15.1](work.md) (system S15). Split ruled by the owner on 2026-12-18. Code read on `master` (`5bb414f18`, 2026-12-18) through a survey; paths are relative to `src/` of the engine repository.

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
| `InstanceBlocks` | `{ int3 cell, float3 min, float3 max }`, `first u32`, `count u32`, `flags u32`, pad | 48 | blocks (4.4) | host on allocation; bounds of static blocks by `scene::blockBounds` (4.4) |
| `EscapedInstances` | `u32` instance id | 4 per entry | escaped static instances (4.4) | host |
| `Geometry` | header plus legacy or cluster payload (4.5) | 64 | meshes (device-wide) | host at load |
| `MaterialSlots` | boundary only: `u32` index in, W16.1 content out (4.5) | W16.1 | material instances | host |
| `WorldLights` | `int3 cell`, `float3 offset`, shape and radiometry (7) | 64 | lights | host delta |
| `ViewLights` | per view group, positions relative to the group's reference cell (7) | 64 | lights per group | GPU pass on change |
| `DeformRefs` | tier, current and previous data index, bound growth (4.7) | 16 | deformed instances | host and W36 passes |
| `Views` | per view, current and previous view data, layer masks, `lastDrawnSerial` (6, OC10) | 256 (estimate, measured in W15.2) | views | host per frame (upload arena) |
| `SceneCounts` | high-water marks and live counts of each table | 64 | 1 | host per frame |

The split is by access group (AoSoA by use, 4.3). Each table is one ordinary storage-buffer binding indexed by `u32`; there are fewer than 16 tables, so no buffer descriptor array and no B8 is needed for them (section 9).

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
- `cameraRelative(cell, offset, camCell, camOffset)` (large world 7.1) gives the instance origin; the vertex is `origin + basis * p`. The 3x4 row form is one `float4` dot per output component (9 FMA). At 64 B and a 64 B-aligned table the record is one 64 B line (line sizes from knowledge, not verified: 64 B on AMD, 128 B lines with 32 B sectors on NVIDIA).
- The rows are the layout of `VkTransformMatrixKHR` ("a 3x4 row-major affine transformation matrix", `float matrix[3][4]`; spec, `VkTransformMatrixKHR` reference page), so the TLAS instance pass (section 10) copies them after the reference-cell shift.
- Normals: `inverse-transpose(basis)` is computed in the shader as the adjugate (about 15 FMA, estimate, measured in W15.2) and normalised; no stored normal matrix. Uniform-scale instances (flag bit, OC10) skip it. A basis with negative determinant sets the `mirrored` flag so the raster bin flips the front face (part 2).
- **Stamp in its own table.** The scene update serial of the last write is `InstanceStamps[i]`, not a record member: with the stamp inside, the fixed-mode record would be 52 B and pad to a 64 B stride under 16 B alignment (calc). The vertex shader reads the stamp only in passes that write motion vectors.
- Fixed mode (large world 10.2): `cell` and `reserved` are compiled out and the record is 48 B, so no cell bytes are stored or uploaded (10.3 point 2 holds). At a 48 B stride half of the records straddle a 64 B line (calc); fixed-mode instance counts make this irrelevant (inference).
- Budget at 1M instances, large world (calc): transform 64 MB, previous 64 MB, stamps 4 MB, refs 16 or 32 MB (OC10): 148 to 164 MB device memory. Upload per moved instance: one 64 B record plus an 8 B scatter header (72 B); the previous record is a GPU copy (section 6).

### 4.3 SoA or AoS (Proposal)

Pure SoA (one buffer per field) costs the vertex shader several scattered loads per instance and the CPU several writes per change. Pure AoS makes culling read the whole instance (80 to 96 B with refs, OC10) when it needs only the transform and the flags, and makes every move dirty cold fields. The access groups are stable: culling reads transform plus refs; the vertex shader reads transform (and previous plus stamp for motion vectors); resolve reads refs and transform; block culling reads blocks only. One table per group (4.1) gives each pass whole cache lines it uses. Measured in W15.2: culling throughput at 1M instances against an AoS record (estimate: within 10 %, measured in W15.2).

### 4.4 Stable IDs, allocation, live counts, compaction (Proposal; owner call OC3)

- **Instance id** = slot index, `u32`, `0xFFFFFFFF` invalid. The CPU holds `{ index, generation }` in the render model; the GPU sees only the index. Generations are host-only; a Dev side buffer keyed by index mirrors them for checks, as B8 12.9 does for tables.
- **Blocks and size classes** (OC3 recommendation). Slots are allocated in blocks of a size class: 32, 64, 128 or 256 slots (per-world setting `instanceBlockClasses`; a world may set a single class; defaults estimate, measured in W15.2). A block belongs to one owner group: the static content of one W40 cell, or the dynamic pool. A hydrating cell takes the smallest class that holds its instances (several blocks above 256) and fills them in one bulk upload; unloading frees whole blocks. Dynamic-pool blocks use the largest class.
- **Block bounds.** Static blocks: the GPU pass `scene::blockBounds` computes the union of the derived instance bounds (4.6) for blocks marked dirty (hydrate, add, remove, a cold change), excluding escaped instances; one source of truth with OC2, no CPU bound upload. Dynamic blocks carry the flag `noBlockCull`: a union of scattered movers rejects nothing, so their instances go straight to per-instance culling.
- **Escaped static instances.** A static instance that starts moving (physics wake, scripted move) keeps its id and its slot: an id change would break previous-frame data and readbacks. The host sets the flag `escaped` (OC10), appends the id to `EscapedInstances`, and marks the block dirty, so its bound no longer covers the instance; culling tests the escaped list per instance. When the instance settles, the host may clear the flag and re-bound the block (Builder's call: settle rule). Block-level per-instance culling skips instances with the `escaped` flag; they are drawn only via the escaped list.
- **Games without cells.** All instances live in the dynamic pool, so culling is per instance over the high-water mark, which is what small counts need. A game with much static content and no cells can bucket it by a coarse grid (`staticGridCellSize`, a per-world tool, off by default), which makes the buckets owner groups with static blocks.
- **Free and reuse.** A freed slot (or block) is quarantined until the `RetireQueue` tag of the frame that freed it completes plus `idQuarantineFrames` (default: readback ring depth, queue lanes 3.4; estimate 3, measured in W15.2), so a readback that returns an instance id (picking, feedback) never names a reused slot. Reuse is lowest-block-first and lowest-slot-first inside the dynamic pool, so holes fill and the high-water mark stays low. A reused slot gets the discontinuity flag on its first write (section 6).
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
| Instance id | `u32` | per render scene; stable while the instance lives; quarantined after free (4.4) |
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
- **Overflow.** The list is a size rule (`eSceneCount`, growth re-plan, render graph 5.3). A draw whose range ends past the list capacity is not drawn in that frame and is counted (Dev overflow counter, 12.3). The visible-item list's `eSceneCount` size rule takes its capacity from a host upper bound: the sum of the reserved items of all live sections (exact upper bound, no readback), so overflow cannot occur; the Dev counter stays as a check. The 2^25 cap applies only to the R64 packing (S18 stage 3); there the dropped draw plus the counter and a log line is the policy, and the game's budget settings (LOD bias, distance cut) are the tool. Alternative recorded for part 2: draw over-budget draws with a sentinel item shaded in a debug colour.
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

Why not the previous view-relative transform: it is per view group, so it must be rewritten for every visible instance every frame or kept per group, and it exists only with the per-instance camera-relative buffer that ruling 21 makes an option measured in W15.2. The pick works with per-vertex conversion (the default) and with that option.

**Open point (multi-cadence targets).** `InstancePrevious` is per scene, so it holds the transform at the scene's last draw. A view that draws less often (an editor viewport drawing every other frame) has an older `lastDrawnSerial`; for an instance that moved in both intervals it gets the motion of the last interval only, which under-estimates the motion. Its TAA history is not invalid for static content; only moved instances are affected. Options for part 3: the view's TAA rejects history for instances whose stamp is newer than the scene's previous drawn serial, or such views draw without TAA. Builder's call, part 3 names it.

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

- Each table keeps the existing proven parts of `SparseInstancePooled`: a CPU mirror, one dirty bit per slot, any-thread writes under its lock, `takeUploads` and `requeue` for failed frames (`Engine.Graphics/Pool/SparseInstancePooled.hpp:373`, `:403`, `:464`). It drops the sparse buffer and the panic. Memory: mirrors of `InstanceTransform` and `InstanceRefs` plus the host stamps, 84 to 100 MB at 1M instances (calc, OC10); `InstancePrevious` has no mirror (section 6). Per-world settings bound it.
- **Moved instances always go through `scene::scatter`.** A scatter entry is `{ u32 dst; u32 flags (savePrevious, discontinuity); payload }` in the slot's upload arena. One dispatch per table applies the list, does the previous copy of section 6 and writes the stamps; for each entry the cur-to-prev copy and the new write happen in the same thread, with at most one entry per slot per dispatch. Random single-instance moves at MMO scale cost one dispatch, not thousands of copy regions.
- **Bulk writes.** Hydrate of a cell and cold changes (material, flags, masks) with dirty runs of at least `scatterRunBytes` (Builder's call, 4 KiB estimate, measured in W15.2) become `UploadBufferRCmd` regions. Hydrated instances are spawns (discontinuity): the run is written to `InstanceTransform` and `InstancePrevious` both.
- **Budget**: `uploadBytesPerFrame` (per-world setting). Transform writes of moved instances are never deferred; bulk hydrate and cold changes spread over frames, and a block becomes visible (block flag) only when its last upload landed.
- **Order**: the upload runs once per scene update, in the first graph that draws the scene after the update; later graphs in the same frame import the table at its resting state. The barrier at the end of the first graph covers later submissions on the same queue (from knowledge, as today's path relies on it).
- **Lane rule.** `scene::scatter`, the upload copies, `scene::blockBounds` and `lights::toView` run on the graphics lane only. Q14.1 async hints do not apply to them until the per-queue retire tags of frame safety 5.3 (Proposal, not built) exist; B8 12.9 rejects table use on non-graphics lanes for the same reason.

### 12.3 Readback declarations

| Readback | Producer | Consumer | Size | Chunk |
|---|---|---|---|---|
| Item and draw overflow counters | culling (part 2) | budget tuning, Dev overlay | 64 B per view | W15.2 (Dev only) |
| Geometry page last-used | culling | G5 residency (geometry pool 6) | 4 B per page | W18.7 (G5, proposed in its scope) |
| Virtual-texture feedback | resolve and forward (part 3) | S17 | per-target size rule, 1 entry per 8x8 pixels (estimate, measured in W15.5) | W15.3, W17.2 |
| Picking (instance id at a pixel) | visibility buffer and visible-item list | editor | 16 B | W44.3 (design W44.2) |

All use the queue lanes `readback()` (C3, not built; proposed row W14.3, section 17). W15.2 needs it only for the Dev overflow counters; if W14.3 is not ready, the counters stay GPU-side and the Dev overlay reads them through a draw.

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
| Host write and readback | not built | overflow counters (Dev) | W14.3 (queue lanes C3) |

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

- Features: `drawIndirectCount` (not enabled today); the descriptor-indexing set of 11.1 (five features, binding 5's deferred); `multiDrawIndirect` and `drawIndirectFirstInstance` (on today only through the all-core-1.0 struct, unchecked; W15.2 makes them explicit).
- Limits checked: `maxDrawIndirectCount`, at least 2^16 - 1 when `multiDrawIndirect` is supported (spec, Limits), 4294967295 on both reports read (gpu-minimum-spec 3.4); `maxStorageBufferRange` against the legacy pool size (section 8); `maxPerStageDescriptorStorageBuffers` and `maxDescriptorSetStorageBuffers` (a culling pass binds about 10 or more storage buffers at set 1; spec minimums 4 and 24, Limits, Required Limits table, verified); the bindless bounds (11.1).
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
| Overflow | none | none by construction (size rule from the host upper bound of reserved items; Dev counter check); 2^25 cap at stage 3 only, dropped draw plus counter | none |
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
- `instanceBlockClasses` (32 to 256), `idQuarantineFrames` (3), `scatterRunBytes` (4 KiB), growth factor (1.5): starting values, measured in W15.2.
- The item-entry bit split (12 section bits, 20 chunk bits) and the expansion pass shape (part 2).
- The settle rule that clears `escaped`.
- On cell unload while an escaped instance lives: default, the block stays allocated until its escaped instances die (ids stay stable); alternative, respawn the instance into the dynamic pool with a new id and the discontinuity flag.
- Whether the legacy buffers gain storage usage in W15.2 or W15.3 (follows W15.4's fetch mode).
- The fallback descriptor per bindless class; the Dev check fault format (shared with B8's debug buffer).
- CPU or GPU conversion for `ViewLights` if light counts stay small (section 7 proposes GPU).
- The API for the game-requested respawn compaction of the dynamic pool, and for the teleport mark.

## 16. Open checks

- Vulkan, not verified: that `PrimitiveId` counts from zero per instance in a vertex pipeline; that `InstanceIndex` includes `firstInstance`; driver acceptance of the `MeshShadingEXT` capability in a vertex-pipeline fragment shader (both vendors, lavapipe).
- Device limits: RTX 4070 desktop limits (the RX 7600 and RTX 4070 Laptop reports are read: `maxStorageBufferRange` and UAB limits verified); descriptor sizes for the bindless memory estimate; whether `scalarBlockLayout` is in the ADR-0015 set.
- Hardware: cache-line sizes (64 B AMD, 128 B with 32 B sectors NVIDIA); RTX 4070 bandwidth (504 GB/s); MDI throughput at 1M draws; AMD cost of push-constant data beyond user-data registers; update-after-bind pool cost on both vendors.
- Nanite's `depth | item | triangle` packing (from memory).
- B3 and B8: how a BLAS is spelled as the pointee type of `blasTable` so that `address_of(blasTable[g])` gives the structure's address (B8 12.11 item 3 names the use, not the type).
- Whether the render graph carries buffer content on size-rule growth (section 4.1 assumes no).

## 17. Left for later and row changes (applied 2026-12-18)

Every dependency below names an existing W row or a new W id (one addressing scheme for work). The owner accepted the new work ids on 2026-12-18 (second round); each exists as a row in its series' `work.md` (linked below), and the dependency re-points of W15.2, W18.2 and W19.4 are applied there.

- **W15.2** (after W15.4 accepts; applied 2026-12-18): dependencies became `after W15.1, W15.4, W14.2, W07.2, W11.5 (B5, B6)`; B5 for the bindless set, no B8 (address-table fallback (b) of section 8 is a later option once W11.8 lands, not a W15.2 fallback). The visible-item list's `eSceneCount` size rule comes from a host upper bound: the sum of the reserved items of all live sections (exact upper bound, no readback, no Build readback needed); overflow cannot occur, and a Dev-only counter check stays. Scope gains: tables, size-class blocks, `scene::blockBounds` and the escaped list (4.4), the flags and masks of OC10, scatter upload with the previous copy (6, 12.2) on the graphics lane, interim dirty marks (12.1), imported read-only resource sets, the indexed indirect, indirect-count and fill commands, the features and limits of section 13 including the `maxStorageBufferRange` gate, with the ADR-0015 amendment if OC8 = A.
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

Written in W15.4. Seams W15.1 hands it:

- Block cull then instance cull over `InstanceBlocks`, `InstanceTransform`, `InstanceRefs`; static blocks only (`noBlockCull` on dynamic blocks, the starting point only); the `EscapedInstances` list culled per instance; bounds derived per OC2; the layer test of OC10; two-phase HZB on the `previous()` history.
- **Dynamic-instance culling hierarchy, owner density goal 2026-12-18** (Proposal): the owner expects a massive density of static and moving entities, so `noBlockCull` on dynamic blocks is only the W15.2 starting point (OC3 ruling). W15.4 fixes the cull-node contract; W15.7 designs the per-frame GPU-built hierarchy over dynamic instances (spatial binning or a refit hierarchy, ids unchanged) and W15.9 implements it; the cheapest step is GPU-recomputed dynamic block bounds. W15.2 measures culling cost with a high moving-instance share (estimate, measured in W15.2).
- Draw records `{ instance, section, itemBase }`, one per drawn instance, passed by `firstInstance`; consecutive records for instanced draws; item reservation, the expansion pass and the overflow rule (section 5).
- The vertex fetch mode (fixed-function or vertex pulling) on the legacy pool, and its storage-range fallback (section 8).
- The commands of section 13 (indexed indirect with range check, indirect count split at `maxDrawIndirectCount`, fill); mesh-task indirect for the measured mesh option.
- `Views` with current and previous view data, layer masks and `lastDrawnSerial`; view groups; `GpuDrivenPush` fields `view`, `viewGroup`, `pass`, `drawBase`.
- Raster bins flip the front face for `mirrored` instances.
- Per-instance camera-relative option (ruling 21) measured in W15.2 against the per-vertex default; deformation tiers' `boundGrow`.

## 19. Part 3: classification, resolve and light culling

Written in W15.5. Seams W15.1 hands it:

- Visibility payload `{ item, triangle }` (2x32 now, R64 packing at S18 stage 3), item entry `{ instance, ref }` from the visible-item list, legacy triangle fetch from `GeometrySection` (section 5).
- `MaterialSlots` index space and the interim record; `BindlessSet` classes and the fallback descriptors (section 11); the custom-data built-in (OC10, with W16.1).
- `ViewLights` per view group for light culling (section 7).
- The virtual-texture feedback readback slot and the picking readback (section 12.3).
- Fragment `PrimitiveId` gate (section 5, OC8).
- TAA history handling for views that draw less often than the scene (section 6 open point).
