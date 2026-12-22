# Geometry Pool Addressing (Design)

**Status**: design, draft 2026-12-09, owner-proxy review 2026-12-09 (accept with changes, folded in), all owner questions (10.1 to 10.5) ruled as recommended by the owner on 2026-12-09. Unblocks `maintenance4` (W11.5 B10, [pipeline kinds design, ruling 19](../accel-lang/pipeline-kinds-design.md)). Serves S15 (this topic) and S18 ([micropolygon](../micropolygon/index.md): W18.7 page streaming, W18.8 split and dice). Code read on `master` `9c7cb2a81`. Engine-internal; the primary factor is speed.

Markers: **Decided** = owner ruling, quoted. **Proposal** = this page's call. **Owner call** = section 10, with a recommendation. **Builder's call** = left to the implementer. **(spec)** = read in the Vulkan reference pages on 2026-12-09. **(report)** = a gpuinfo report, one driver on one machine. **(calc)** = arithmetic on this page, not measured. **(from knowledge)** = not checked against a source on this page. **(summary)** = from a search-engine or tool summary of the source, not read by hand.

Related: [GPU minimum spec](gpu-minimum-spec.md) (feature and limit matrix; this page adds limit rows to its evidence), [render graph v2](render-graph-v2-design.md) (transient buffers, section 9), [micropolygon work](../micropolygon/work.md) (Q18.3: 128 KiB page), [micropolygon research, section 6](../micropolygon/research.md#6-streaming-and-ray-tracing-serves-w187) (Nanite and vk_lod_clusters streaming). Where this page and an accepted design disagree, the accepted design wins and the conflict is listed in section 9.

## 1. Problem

`GlobalResourcePool::setup` (`src/Engine.Graphics/Pool/GlobalResourcePool.cpp:36-37`) reserves the vertex pool as 1 Gi vertices x 52 B = 52 GiB and the index pool as 1 Gi x `u32` = 4 GiB. Each is one `VkBuffer` with `eSparseBinding | eSparseResidency` (`SparseRangePooled::setup`, `src/Engine.Graphics/Pool/SparseRangePooled.hpp:41-73`). `SparseRangePooled::acquire` (`SparseRangePooled.hpp:215-272`) hands out ranges from a monotonic offset, binds pages as the offset grows with a synchronous `vkQueueBindSparse` plus a host fence wait on the graphics queue (`SparseBuffer::enqueueBindingSync`, `src/Engine.Graphics/Buffer/SparseBuffer.cpp:270-298`), never unbinds and never coalesces freed ranges (shortcut comment at `SparseRangePooled.hpp:214`).

**No exhaustion path.** `acquire` has no failure return. Its only bound check is `assert(_buffer->memorySize() > _monotonicOffset)` at `SparseRangePooled.hpp:243`; in a release build an exhausted pool would add and bind pages past the end of the buffer. `SparseBuffer::makeView` (`SparseBuffer.cpp:182-208`) always returns a new view, never null. So the fallback paths in `GlobalResourcePool::allocateIndexBuffer` (`GlobalResourcePool.cpp:105-202`) and `allocateVertexBuffer` (`:214` onward), which follow a null check and start with `::hg::breakpoint()`, are unreachable today. If reached, they would create one more sparse buffer sized by the request and bind every page of it at once.

**Valid usage (spec).** `VUID-VkBufferCreateInfo-size-06409`: "`size` **must** be less than or equal to VkPhysicalDeviceMaintenance4Properties::`maxBufferSize`". The statement has no exemption for sparse buffers. `maxBufferSize` "is the maximum size of a VkBuffer that can be created". Today the 52 GiB and 4 GiB buffers are created only because the driver tolerates them; with `maintenance4` enabled the validation layer reports them, and 20 GPU tests fail ([pipeline kinds design, ruling 19](../accel-lang/pipeline-kinds-design.md)).

*Amended 2026-12-10: G4 is vertex pulling for vertex, mesh or compute shaders; the first hardware path is a vertex shader on indirect draws, mesh shaders are a measured option ([micropolygon position](../micropolygon/research.md#frame-architecture-position-2026-12-10)). Where the text below says "mesh path" or "mesh shaders pull", read "vertex-pulling shader".*

Owner intent (verbatim, 2026-12-09): "micropoly geometry and runtime split-dice algorithms produce tons of primitives. Sparse buffers gave the advantage that each mesh is allocated after another and the bound memory is just streamed on use. A solid cap would force re-compacting mesh data into a global region. Multiple buffers cause more driver/kernel overhead (more buffers, more sparse residency tables)."

## 2. Device limits (evidence)

| Limit | RX 7600 (RDNA3), Win, AMD 2.0.283 [G24407] | RX 9070 XT (RDNA4), Win, AMD 25.8.1 / 2.0.353 [G40974] | RTX 4070 Laptop (Ada), Win, 560.94 [G33043] | Min-spec floor (lowest of the three) |
|---|---|---|---|---|
| `maxBufferSize` (maintenance4) | 2 GiB | 2 GiB | 1 TiB | **2 GiB** |
| `maxMemoryAllocationSize` | 2 GiB | 2 GiB | ~4 GiB (4292870144) | 2 GiB |
| `sparseAddressSpaceSize` | ~16 TiB | ~128 TiB | 1 TiB | 1 TiB |
| `maxStorageBufferRange` | 2^32 - 1 | 2^32 - 1 | 2^32 - 1 | 4 GiB - 1 (larger than `maxBufferSize` on AMD) |
| `maxDrawIndexedIndexValue` | 2^32 - 1 | 2^32 - 1 | 2^32 - 1 | 2^32 - 1 |
| `maxMemoryAllocationCount` | 4096 | 2^32 - 1 | 2^32 - 1 | 4096 |
| `maxMeshOutputVertices` / `Primitives` | 256 / 256 | 256 / 256 | 256 / 256 | 256 / 256 |
| `maxMeshWorkGroupTotalCount` | 4294966272 | 4294966272 | 4194304 (2^22) | 2^22 per draw |
| `maxDrawIndirectCount` | 2^32 - 1 | 2^32 - 1 | 2^32 - 1 | 2^32 - 1 |
| `bufferDeviceAddress`, `shaderInt64` | yes, yes | yes, yes | yes, yes | yes |
| `sparseResidencyBuffer`, `residencyNonResidentStrict` | yes, yes | yes, yes | yes, yes | yes |
| `minStorageBufferOffsetAlignment` | 4 | 4 | 16 | 16 |

Sources: [G24407](https://vulkan.gpuinfo.org/displayreport.php?id=24407), [G40974](https://vulkan.gpuinfo.org/displayreport.php?id=40974), [G33043](https://vulkan.gpuinfo.org/displayreport.php?id=33043); fetched 2026-12-09 (summary of the first 100,000 characters of each page). The owner's RX 9070 XT value of 2 GiB matches G40974. Ada desktop (RTX 4070) and RDNA4 Linux (RADV) were not read.

What the numbers mean for the engine:

- **2 GiB per buffer is the binding limit**, on both AMD generations. The sparse address space is not the limit: 1 TiB or more on every device.
- **Draw-time 32-bit limits do not bind first.** A 2 GiB buffer of 52 B vertices holds 41.3 M vertices (calc), so `vertexOffset` (`int32`) and `maxDrawIndexedIndexValue` (2^32 - 1) are never reached inside one buffer. A 2 GiB `u32` index buffer holds 536 M indices, which also fits `firstIndex` (`u32`).
- **Mesh shaders do not use the index or vertex binding at all.** A meshlet carries `u8` local indices and its own vertex base; the shader pulls vertices from a storage buffer or a buffer address. The fixed-function 2^32 limits and `vkCmdBindVertexBuffers` drop out of the cluster path. What remains is the reach of one storage-buffer descriptor (`maxStorageBufferRange`, about 4 GiB, but a buffer cannot exceed 2 GiB on AMD) or of a 64-bit buffer address (no limit below the device address space).
- **Per draw**, a mesh-task dispatch reaches at most 2^22 task workgroups on Ada (report). At 32 clusters per task group and 128 triangles per cluster that is 2^22 x 32 x 128 = 17.2 G triangles per indirect draw (calc); not a limit in practice.

## 3. Cost of sparse binding

- **Today's path stalls a queue.** Every growth step in `SparseRangePooled::acquire` calls `vkQueueBindSparse` on the graphics queue under the queue submit mutex and then blocks on a fence (`SparseBuffer.cpp:288-293`). The binding list is the whole page list, rebuilt each time (`updateBindingData`, `:210-216`, appends every page again), so the cost grows with the number of pages ever bound (code read; not measured).
- **Driver reports: variable, sometimes pathological (summary).** The NVIDIA developer forum thread "[Sparse texture binding is painfully slow](https://forums.developer.nvidia.com/t/sparse-texture-binding-is-painfully-slow/259105)" reports multi-second binds of about 1000 pages on the proprietary Linux driver 535, spikes of 100 ms to 1000 ms, and unbinds that slow down as more blocks are bound; other posters in the same thread report low, steady bind times (an RTX A6000 on 571.96, and AMD). The thread returned HTTP 403 to a direct fetch. Field numbers from [airos-works/haiku issue #132](https://github.com/airos-works/haiku/issues/132) (summary only): about 0.16 ms for a single-page bind on an RTX 5080 and about 0.10 ms on a Radeon iGPU. Both already reach the 0.1 ms threshold of M2 (section 8). Reading: the bind call has a fixed cost of the order of 0.1 ms in the good case and unbounded spikes in the bad case; batch it, never put it per frame on the render queue.
- **Granularity.** Sparse buffer pages are the buffer's `VkMemoryRequirements::alignment`, 64 KiB on AMD and NVIDIA (from knowledge; the engine reads it at runtime in `SparseRangePooled::setup`). A 128 KiB geometry page (Q18.3) is two sparse pages.
- **Kernel side (from knowledge).** On Windows a sparse bind is a GPU virtual-address mapping update through the kernel driver, queued on a paging context. A plain allocation is mapped once at creation. Neither has a per-draw cost; the sparse one has a per-bind cost.
- **Production practice.**
    - Unreal's Nanite keeps one fixed-size page pool buffer (128 KiB streaming pages, 32 KiB root pages, default streaming pool 512 MB, whole pool capped at 2 GB, the DX12 buffer limit). Since UE 5.5 the pool is a reserved (sparse) resource so it can be **resized** without holding two copies; a resize flushes the streaming pages (summary of [Epic forum, pool size at runtime](https://forums.unrealengine.com/t/is-changing-r-nanite-streaming-streamingpoolsize-at-runtime-production-safe/2836829) and [Epic forum, root page limit](https://forums.unrealengine.com/t/can-t-enable-nanite-for-more-than-12287-assets/251793)).
    - NVIDIA's `vk_lod_clusters` sample ([docs/streaming.md](https://github.com/nvpro-samples/vk_lod_clusters/blob/main/docs/streaming.md), read 2026-12-09; licence Apache-2.0 per the [micropolygon research](../micropolygon/research.md)) allocates **variable-size** storage per streamed cluster group, keeps a 64-bit device address per group, reuses freed memory, evicts by age and caps loads per frame. That is option D below. The document does not mention sparse buffers either way. Its compaction and persistent allocator are for cluster acceleration structures (CLAS), not for geometry.
    - Both stream at page or group granularity into a budget; neither re-compacts geometry.

## 4. Addressing without the per-buffer limit

A cluster page id (`u32`) is the only handle shaders keep. It splits into a slab index and an offset:

```
slab   = pageId >> kPagesPerSlabLog2
offset = (pageId & (kPagesPerSlab - 1)) << kPageSizeLog2     // kPageSizeLog2 = 17 (128 KiB)
addr   = slabBase[slab] + offset                              // slabBase: u64 device addresses
```

- `slabBase` is a small table (at most 64 entries, calc for 16 GiB of 256 MiB slabs) in a buffer every geometry shader binds once. For a cluster all lanes of a mesh workgroup share the page, so the table load and the 64-bit add are uniform, one per workgroup (from knowledge: AMD scalarises uniform address math into SGPRs; NVIDIA has a uniform datapath). Vertex loads become global loads off that base.
- The same split works with an array of storage-buffer descriptors (`slabs[slab]`) instead of addresses; the trade-off is owner call 10.2.
- Buffer count never reaches a draw: no `vkCmdBindVertexBuffers`, no descriptor rebinds per draw, no per-buffer state in indirect commands. Adding a slab writes one table entry.
- On min-spec hardware this removes the 2 GiB cap for the whole pool: the pool can grow to the VRAM budget in slabs of at most `maxBufferSize` each.
- That buffer count has no driver or kernel cost per frame is argued, not measured; M5 (section 8) measures it.

## 5. Options

All costs are per frame unless stated. "Driver/kernel" means work in the Vulkan driver and the OS kernel driver. The budgets depend on the vertex format and the page split (owner call 10.3): about 30 B per triangle with 52 B vertices (meshlet vertex reuse of about 0.55 vertices per triangle plus 3 B of `u8` indices), or about 11 B per triangle with a 16 B quantised vertex (calc, both).

| | A: clamp to `maxBufferSize` | B: several sparse buffers | C: fixed-size page pool on slabs + page table + vertex pulling | D: BDA-addressed variable-size chunk list |
|---|---|---|---|---|
| Shape | Today's two sparse buffers, each created at `min(request, maxBufferSize)` | A list of sparse buffers of `maxBufferSize` each, reached by buffer address; append and bind on use as today; a range never crosses a buffer | Plain (non-sparse) slab buffers of fixed size; geometry lives in 128 KiB pages (Q18.3); a page table maps clusters to page ids; shaders pull vertices (vertex, mesh or compute) | Each mesh or group gets its own variable-size sub-allocation in any slab; shaders hold a `u64` address per group (vk_lod_clusters) |
| CPU per frame | Same as today: a growth step binds synchronously and stalls the graphics queue | One bind call per stream event (batched at best) | Streaming only: pop a page from a free list, write the page-table entry, record a copy. O(1) per page; no bind call | Streaming only: general allocator (best fit or TLSF) per load and free |
| GPU per frame | Fixed-function vertex fetch as today | Same as C when reached by address; fixed-function rebinds if not | One uniform table load and one 64-bit add per cluster; vertex fetch through storage loads (the mesh path needs these anyway) | Same as C, the address lives per group |
| Driver/kernel | One bind call per growth, synchronous, on the render queue | A bind call per stream event at 64 KiB granularity; up to 26 vertex plus 2 index sparse buffers on AMD for today's reservation (calc), each with its own sparse table | One `vkAllocateMemory` plus `vkCreateBuffer` per slab growth, off the render thread; zero bind calls; at most 64 allocations (calc) | Same as C |
| Fragmentation, compaction | Freed ranges never coalesce (shortcut today); a full pool fails | Holes cost no memory once unbound; address space fragments but 1 TiB of it is free | No external fragmentation for clusters: every page is the same size. Internal: the tail of a group's last page. Shrinking is not free: a slab is released only when all its pages are free, which rarely happens on its own; shrinking needs page migration (128 KiB copy plus a page-table patch per page). Pages are allocated lowest-slab-first so high slabs drain | External fragmentation of variable sizes; vk_lod_clusters reuses freed memory and does not describe a geometry defragmenter, so the cost is unknown rather than proven high |
| Worst-case primitive budget | 2 GiB vertices: 41.3 M vertices, about 75 M triangles (calc). **Hard cap** | Up to `sparseAddressSpaceSize` (1 TiB) and VRAM; practically VRAM | VRAM budget: a 4 GiB pool holds about 143 M resident triangles at 30 B, 390 M at 11 B (calc); source size unbounded because pages stream | Same as C |
| Min-spec | Valid with `maintenance4` | Valid | Valid; needs `bufferDeviceAddress` or descriptor indexing (both required); mesh shaders only for a mesh variant | Same as C |
| Fixes B10 alone | Yes | Yes | Yes | Yes |
| Owner's concerns | As the only answer: a hard cap, so re-compaction or failure. As a bridge for the legacy pool: fine (G0) | Keeps "allocate after another, bind on use, holes are free" | No cap below VRAM; no compaction for clusters; few buffers; no sparse tables | No cap; few buffers; variable sizes |

**The owner's case for sparse (B, and sparse-backed C').** A few sparse buffers of `maxBufferSize`, reached through buffer addresses, keep everything the owner values: meshes append one after another, memory is bound only when a range is streamed in, and freed holes cost no memory because they are simply unbound. The per-buffer limit stops mattering once shaders use addresses.

**Why C still wins.** (1) B puts a bind call on every stream event, and the field numbers in section 3 put a single bind at 0.1 to 0.16 ms in the good case with unbounded spikes in the bad one; C's stream event is a free-list pop and a copy. (2) B binds at 64 KiB granularity, so a 128 KiB page is two binds or one batched call, and unbinding on eviction costs another call (reported slower than binds). (3) On AMD today's reservation becomes 26 vertex plus 2 index sparse buffers, each with its own sparse table. (4) The fixed page pool already bounds memory to its budget, so bind-on-use saves only the slack between budget and use, which C recovers by adding and dropping slabs. C' (slabs as sparse buffers, pages bound on stream-in) is rejected for the same reasons; the field numbers already reach the 0.1 ms threshold of M2.

## 6. Recommendation (Proposal)

**C for the cluster path, built beside the legacy pool: a fixed-size geometry page pool on plain slab buffers, addressed by page id through a slab base-address table, with vertex pulling (vertex, mesh or compute shaders); no new sparse geometry buffers. The legacy sparse pool is clamped to `maxBufferSize` (A, as G0) and kept until G6.**

- **Page**: 128 KiB (Decided, Q18.3: "Geometry page is 128 KiB, two storage chunks").
- **Group to page fit (owner call 10.3).** A 32-cluster group at 52 B per vertex is about 32 x (64 x 52 + 124 x 3) = 118 KiB with 64-vertex, 124-triangle meshlets, leaving almost no room for cluster records in a 128 KiB page, and about 32 x (128 x 52 + 128 x 3) = 220 KiB, about 225 KiB with records, with 128-vertex meshlets (calc). The larger case is more than one page. Either groups split across pages (the cluster record carries its own page id, Nanite-like), or vertices are quantised so a group fits one page. This must be decided before G3; the 30 B and 11 B per-triangle budgets of section 5 are the two ends of that choice.
- **Slab** (Proposal, owner call 10.1): 256 MiB = 2048 pages, a plain `VkBuffer` with its own allocation, usage `eStorageBuffer | eShaderDeviceAddress | eTransferDst`. Under `maxBufferSize` and `maxMemoryAllocationSize` on every device in section 2.
- **Growth and shrink**: the pool adds a slab when the free list is empty and the budget allows. A page id never moves on growth, so growth copies nothing (unlike Nanite's single-buffer resize, which flushes the pool). Pages are taken lowest-slab-first. Shrinking migrates the live pages of the highest slab (128 KiB copy and a page-table patch each, budgeted per frame like streaming) and then frees it.
- **Eviction**: LRU by frame of last use, written by the culling pass into a per-page last-used array, read back every few frames; pinned pages (coarse LOD, so nothing disappears, micropolygon index stage 4) never evict. The residency manager (S03, S17) serves requests.
- **Legacy meshes** (today's indexed draws, `VkRCmdTranslator.cpp:233-249` binds the view's buffer per draw) stay in the clamped legacy sparse pool (G0) until the mesh path replaces them (G6). No rendering change.
- **Split and dice output** (W18.8):
    - runtime dicing in task and mesh shaders (W18.8 candidate a) writes no geometry at all, only visibility; nothing to pool.
    - if a dice stage must materialise triangles within a frame (shadow views reusing a dice), the output is a **render-graph transient buffer** per frame, sized by a budget with an overflow counter and a coarser-dice fallback, at most `maxBufferSize`. At 1440p, one triangle per pixel is 3.7 M triangles per view, about 74 MiB at 20 B per triangle (calc).
    - dicing at streaming time (candidate b) writes ordinary pages into this pool.
    - a dice cache that persists across frames (static shadow views) is owner call 10.5.

Why C over D: the same addressing cost, but O(1) fixed-size allocation with no external fragmentation by construction, and it matches the ruled 128 KiB page (Q18.3) and the storage chunk it is tied to.

**Licences and patents.** The technique (fixed-size page pool, indirection table, LRU eviction) is classic virtual memory and virtual texturing, public in Nanite talks (SIGGRAPH 2021) and in the Apache-2.0 `vk_lod_clusters`. Nothing is copied from either. No patent search was run for this page; the micropolygon research gate (W18.1) screens cluster-DAG encodings, which are not part of this design.

## 7. Migration (work chunks, one plan each)

| Chunk | Goal | Touches | Done when |
|---|---|---|---|
| **G0 Clamp and exhaustion error** | `SparseRangePooled::setup` (`SparseRangePooled.hpp:41-73`) creates the buffer at `min(request, maxBufferSize)`. `acquire` (`:215-272`) gets a real failure: when `_monotonicOffset + requestSize_` exceeds the buffer it returns null (and restores the offset) instead of binding past the end; the release-build path no longer relies on the assert at `:243`. The fallback paths in `GlobalResourcePool.cpp` (`:105-202`, `:214` onward) are then reachable; they are replaced by a logged allocation error with the requested and remaining size, since a second sparse buffer per mesh is what this design avoids. No rendering change. Unblocks B10. | `SparseRangePooled`, `GlobalResourcePool`, `FrameSafetyTest` | `maintenance4` enabled in a test build: no `size-06409`; the 20 EditorSceneBoot/EditorSceneTeardown tests and `FrameSafetyTest` pass; a new test exhausts a small pool and gets the error, not a bind past the end |
| **G2 Instance pools** | `SparseInstancePooled` (`SparseInstancePooled.hpp:52`, `:131`; reserves 128 or 32 instances, `SceneResourcePool.cpp:24-50`) gets the same `maxBufferSize` clamp and exhaustion check. Small today; checked so B10 cannot regress later. | `SparseInstancePooled`, `SparseInstancePoolTest` | The 4 `SparseInstancePoolGpu` tests pass under `maintenance4` |
| **G3 (W18.9) Page pool** | 128 KiB page allocator on plain slabs, beside the legacy pool: free list (lowest slab first), page ids, slab base-address table, LRU array, pin flag, page migration for shrink. Needs owner call 10.3 first. | new `Engine.Graphics.Geometry.Cluster/GeometryPage` (placement per [micropolygon work](../micropolygon/work.md)) | Unit tests: allocate, free, pin, evict order, slab add, migrate-and-drop, no page id reuse while a frame in flight references it |
| **G4 (W18.10) Vertex-pulling addressing** | Vertex, mesh or compute shaders read vertices through page id and slab table; needs ASL buffer addresses (W11.5 B8), ruled 10.2 (owner, 2026-12-09) | ASL, W12.2 compute kind; W12.3 only for a mesh variant | Harness: a meshlet scene renders bit-equal through page addressing and through a direct buffer |
| **G5 (W18.7) Streaming hook** | Residency requests from culling feed the page pool; LRU eviction; budget from `VK_EXT_memory_budget` or a fixed setting | W18.7, S03/S17 residency manager | The W18.7 fly-through: no frame above budget, no `vkQueueBindSparse` for geometry in a capture |
| **G6 (W18.11) Legacy retirement** | When the legacy indexed path is gone, delete the legacy sparse pool | translator, `GlobalResourcePool`, `SparseRangePooled` | Legacy draw commands removed; tests green |

G0 and G2 are the B10 fix; G3 to G6 follow the S18 schedule. (There is no G1: the slab bridge of the first draft was dropped in review in favour of the clamp, owner call 10.4.)

## 8. Zero-regression test plan

- **Validation gate**: run the full `Engine.Graphics.Gpu.Test` suite with `maintenance4` enabled and the validation layer on; zero `VUID-VkBufferCreateInfo-size-06409`, zero new messages. Today's baseline is the 20 failures listed in ruling 19.
- **Existing behaviour**: `FrameSafetyTest` (16 tests, includes `ReleasedVertexRangeIsReused`, `ReleasedRangeBestFitSkipsTooSmall`, `SparseRangePooledConcurrentAcquireRelease`, `MeshReloadKeepsFramesValid`), `EditorSceneBoot` (`RendersDefaultScene`, `PoolIdentityChangesOnRealloc`) and `SparseInstancePoolGpu` stay green unchanged.
- **New for G0**: a pool set up larger than `maxBufferSize` is created at `maxBufferSize`; an acquire past the end returns the error and leaves the offset unchanged; concurrent acquires at the end of the pool (extend `SparseRangePooledConcurrentAcquireRelease`) never bind past the end; the default scene's golden image is unchanged.
- **Measurements** (numbers go into this page):
    - M1: CPU time of slab growth (`vkAllocateMemory` plus `vkCreateBuffer`, 256 MiB) on RX 9070 XT and an Ada card; target below 5 ms, off the render thread.
    - M2: `vkQueueBindSparse` of 2, 64 and 1024 pages of 64 KiB on the same devices and drivers; C' is reconsidered only if a batch stays below 0.1 ms on both vendors.
    - M3: frame time of the default scene before and after G0 (no regression above noise, 3 runs).
    - M4 (G4): GPU time of the cluster pass with page addressing versus a direct storage buffer, RGP and Nsight; target within 2 %.
    - M5: driver cost of buffer count. Submit CPU time and frame time with 1 versus 64 live 256 MiB slabs (all referenced by address, none bound per draw), on AMD and NVIDIA. Target: no difference above noise. If it fails, slabs grow to `maxBufferSize`.

## 9. Conflicts and open evidence

- The [GPU minimum spec](gpu-minimum-spec.md) page does not list `maxBufferSize` or `maxMemoryAllocationSize`; section 2 here is the first record. The spec page should carry the rows (not edited here).
- The [micropolygon index](../micropolygon/index.md) says stage 4 pages are "served by the residency manager"; this design agrees and adds the slab layer underneath.
- The 128 KiB page (Q18.3) may not fit a 32-cluster group with 52 B vertices; owner call 10.3.
- Not verified: Ada desktop limits, RDNA4 Linux limits, sparse page size (64 KiB from knowledge), shader cost of buffer addresses versus descriptor arrays on either vendor, the kernel path, the forum and issue timings (summary only), the driver cost of many buffers (M5).

## 10. Owner questions

### 10.1 Slab size

- **What**: size of one plain slab buffer of the page pool.
- **Recommendation**: 256 MiB (2048 pages of 128 KiB), a fixed `inline constexpr static`, asserted against `maxBufferSize`.
- **Why**: small enough that the pool grows in steps a 16 GiB card does not notice and that migration-based shrinking moves at most 256 MiB; large enough that 16 GiB is at most 64 allocations, well inside the 4096 allocation count of the RX 7600 report. 2 GiB slabs would commit memory in steps too coarse for small scenes. M5 checks that 64 buffers cost nothing measurable.
- **Ruled (owner, 2026-12-09)**: as recommended.

### 10.2 Buffer addresses or buffer arrays for the slab table

- **What**: shaders reach slabs through `u64` device addresses (ASL W11.5 B8) or an array of storage-buffer descriptors (B5); [accel-lang design, item 6](../accel-lang/accel-lang-design.md) leaves this open.
- **Recommendation**: buffer device addresses.
- **Why**: required by the minimum spec already (acceleration structures need them), adding a slab writes one table entry with no descriptor update, the address is uniform per cluster so the 64-bit add is cheap; descriptor arrays bring update-after-bind rules for no gain here. Measure with M4 before locking it.
- **Ruled (owner, 2026-12-09)**: as recommended.

### 10.3 Group to page fit

- **What**: a 32-cluster group at 52 B vertices is 118 KiB (64-vertex meshlets) to about 225 KiB (128-vertex meshlets), at or above one 128 KiB page (Q18.3). Split groups across pages (per-cluster or per-part page id) or quantise vertices so a group fits one page.
- **Recommendation**: split groups across pages with a page id per cluster, and quantise vertices as a separate, measured step.
- **Why**: a per-cluster page id costs 4 B per cluster and keeps Q18.3 and any vertex format; Nanite lets groups span pages for the same reason. Quantisation changes precision and the import path and should not gate the pool. Budget: about 30 B per triangle unquantised, about 11 B with 16 B vertices (section 5).
- **Ruled (owner, 2026-12-09)**: as recommended.

### 10.4 Clamp or slab bridge for the legacy pool

- **What**: fix B10 by clamping the legacy sparse pool to `maxBufferSize` (G0), or by moving legacy meshes onto plain slabs first.
- **Recommendation**: clamp.
- **Why**: one line plus a real exhaustion error, no rendering change, and the legacy pool is deleted in G6 anyway; a bridge would rewrite allocation and view code that the mesh path replaces. 2 GiB holds 41.3 M legacy vertices, far above today's scenes.
- **Ruled (owner, 2026-12-09)**: as recommended.

### 10.5 Persistent dice cache

- **What**: whether split-dice results should persist across frames (static shadow views, static distant geometry), beyond the per-frame transients of section 6.
- **Recommendation**: not now; per-frame transients only, and persistent results only through dicing at streaming time into ordinary pages. Revisit when W18.8 measures dice cost per view.
- **Why**: a cross-frame cache needs invalidation on dice-rate change and its own budget, and per-frame output in the persistent pool would make the page free list a per-frame hot path; W18.8 has no dice cost numbers yet to justify it.

- **Ruled (owner, 2026-12-09)**: as recommended.