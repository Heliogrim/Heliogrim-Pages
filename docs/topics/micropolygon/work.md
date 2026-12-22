# Work: Micropolygon and Virtualised Geometry

**Systems** S18 · **Issues** [#98](https://github.com/Heliogrim/Heliogrim-Engine/issues/98), [#82](https://github.com/Heliogrim/Heliogrim-Engine/issues/82) · **Track** B · **Milestone** M3
**Status**: <span class="hg-status summary">plan</span>. Work breakdown for [Micropolygon](index.md).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).

## Cross-reference

| Existing input | What it already settles | Still open or in tension |
|---|---|---|
| [Micropoly system page](../../systems/micropoly-renderer/index.md) | Placeholder | Filled after stage 1 ships |
| Region borrows spec (#82, see [Accel Lang work](../accel-lang/work.md) W11.1) | Scratchpad layout: per-lane workgroup slots split into index and vertex sub-sections, shared helpers | The software rasteriser (stage 3) is its consumer |
| [GPU-driven work](../render-graph-gpu-driven/work.md) | Visibility buffer, culling pipeline, bindless | Stage 1 is "meshlets through S15"; S18 adds DAG, software raster, streaming |
| [Storage work](../storage-streaming/work.md) | Residency manager, chunk size | Page size tied to the chunk size (Q18.3) |
| Engine vision note | Virtualised geometry needs compute and mesh stages, sparse and bindless resources, indirect dispatch | All covered by S11, S12, S15 prerequisites |

## Architecture

- **Bundles**: `Engine.Graphics.Geometry` grows into `Engine.Graphics.Geometry.Cluster` (meshlet and DAG formats, page layout, runtime selection) and `Editor.Graphics.Geometry.Build` (import-time meshlet build, DAG build on Background fibers, runs in the worker role). Rasterisers live in `Engine.Graphics.Render.Visibility` (hardware path) and a new `Engine.Graphics.Render.SoftwareRaster`.
- **Provides**: cluster geometry asset format, per-frame cluster selection, software rasteriser into the visibility buffer, page requests to residency.
- **Consumes**: culling and visibility (S15), virtual texture feedback plumbing (S17), residency (S03), ASL region borrows (S11), worker role (S58).

## Code design

| Type | Contract |
|---|---|
| `Meshlet` | About 128 triangles, local index buffer, bounds and cone; built at import by meshoptimizer (vendored algorithm) or an in-house builder per Q18.1. |
| `ClusterDag` | Nodes `{ meshlets, parent group, error, bounds }`; groups with locked boundary edges; built offline by simplification per level; serialised as pages. |
| `GeometryPage` | Fixed-size page (Q18.3) of clusters with a header; a pinned coarse page per asset; pages are the residency unit. Nanite streams at cluster-group granularity, lets groups span consecutive pages and keeps hierarchy metadata always resident ([source](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)). |
| `ClusterSelect` | Compute pass: traverses the DAG by projected error against the view; emits clusters into a hardware list or a software list by screen size. Conflict: Nanite walks a hierarchy over cluster groups keyed by parent error, not the DAG; owner confirms in W18.3, see [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan). Reference and recommended change: `clusterlod.h` in [cluster LOD builders](../../sources/research-open-topics.md#cluster-lod-builders). |
| `SoftwareRaster` | Compute rasteriser for pixel-sized clusters writing 64-bit `{ depth, id }` with atomics into the visibility buffer; scratchpad layout from #82. |
| `MeshShaderPath` | Optional mid-size path behind the S12 mesh pipeline and the minimum-spec flag. Conflict: Q12.2 and Q18.2 made mesh shaders required, so "optional" is stale; see [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan). |
| `PageFeedback` | Page requests emitted by `ClusterSelect` for missing children; served through `ResidencyManager`. |

Placement: `Engine.Graphics.Geometry.Cluster/{Meshlet,ClusterDag,GeometryPage,ClusterSelect}`, `Engine.Graphics.Render.SoftwareRaster/`, `Editor.Graphics.Geometry.Build/`. Tests: harness equality between software and hardware paths; DAG build determinism on fixtures; streaming fly-through as a scene fixture.

## Work chunks

### W18.1 Stage 1 design: meshlets and page format · design · after W15.1, W15.4

- **Goal**: comparison table of meshlet builder options (Q18.1); meshlet build at import, page format, hardware raster through S15's culling, measurement plan per stage on the baseline GPU. The comparison scores builders as the stage-2 split step too ([Nanite](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)).
- **Output**: `architecture/micropolygon-design.md` part 1; plan.
- **Questions**: Q18.1, Q18.3.
- **Owner input (2026-11-24)**: micropolygon rendering is one of the engine effect blocks that brings its own passes and declared resources into the graph; see [per system and work package](../render-graph-gpu-driven/rendering-composition-exploration.md#per-system-and-work-package).

### W18.2 Implement stage 1 · execute · after W18.1, W15.2, W18.9, W18.10

- **Done when**: 10k instances of a 1M-triangle asset render through meshlets with GPU culling in budget; system page written.

### W18.3 Stage 2 design: DAG and LOD selection · design · after W18.2 measured

- **Goal (from W15.4, accepted 2026-12-20)**: gains the LOD cross-fade decision: whether a dithered LOD transition may draw two LODs of one instance ([gpu-driven design 18.6](../render-graph-gpu-driven/gpu-driven-design.md#18-part-2-culling-and-draw-generation)). The at-most-once rule forbids it in W15.2.

- **Output**: design part 2; plan.

### W18.4 Implement DAG build and selection · execute · after W18.3, W58 worker role (builds can run in the editor meanwhile)

- **Done when**: crack-free LOD transitions in the golden video test; DAG build time per asset recorded.

### W18.5 Stage 3 design: software rasteriser · design · after W18.4, W11.1 (borrows), W11.5 (B7)

- **Inputs**: [owner's thesis](../../sources/research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan) (crossover, lock-free 64-bit atomics, wave-size workgroups, mixed-wave pitfall; reference code msc-vhr).
- **Output**: design part 3; plan.
- **Questions**: Q18.2, QSG.16 ([visibility buffer](../../sources/research-open-topics.md#visibility-buffer)), QSG.17 ([forward progress](../../sources/research-open-topics.md#forward-progress)).

### W18.6 Implement software rasteriser and the mesh-shader path (*Amended 2026-12-10: software raster first; the hardware path starts as vertex pulling, mesh shaders are a measured option*) · execute · after W18.5, W12.3, W11.5 (B2)

- **Goal (from W15.4, accepted 2026-12-20)**: gains the mesh-task measurement duty (`drawMeshTasksIndirect[Count]`) and the mesh path's record base ([gpu-driven design 18.3 and 18.10](../render-graph-gpu-driven/gpu-driven-design.md#18-part-2-culling-and-draw-generation)). W15.8 did not measure it and W15.2 does not add it.

- **Done when**: a 100M-source-triangle scene renders at pixel-sized clusters; the visibility resolve matches the hardware path in the harness.

### W18.7 Stage 4: page streaming · execute · after W18.6, W17.2, W03.4

- **Scope (from W15.1, accepted 2026-12-18)**: G5 of the [geometry pool addressing design](../render-graph-gpu-driven/geometry-pool-addressing-design.md#7-migration-work-chunks-one-plan-each), the streaming hook (residency requests from culling feed the page pool, LRU eviction, budget from `VK_EXT_memory_budget` or a fixed setting); the page-feedback readback uses W14.3.
- **Done when**: the same scene streams from a cold cache during a fly-through without a frame above budget.

### W18.8 Parametric surfaces: bound, split, dice · explore · after W18.6

- **Goal** (owner, 2026-12-08): an experiment, not a commitment. Can cage models with surface definitions (Bezier patches, NURBS via knot insertion to Bezier, subdivision surfaces) feed the micropolygon path as a geometry source at a much lower memory footprint than discrete meshes? Builds on the owner's bachelor thesis (parallel GPU approximation of REYES on Bezier surfaces).
- **Candidates**: (a) dice at runtime in task and mesh shaders into the same visibility buffer *(Amended 2026-12-10: superseded; dicing is compute and rasterisation is software, see below)*; (b) dice at streaming time into cluster pages, with patches as the on-disk and in-memory compressed form and clusters resident as usual (fits W18.7 and keeps one raster path).
- **Must answer**: memory per asset against the cluster DAG; dice cost per frame and per view (shadows, VSM); crack-free edges between patches with different dice rates; trimmed NURBS; displacement on the diced grid; ray tracing (BLAS from diced or cached geometry); collision proxies; DCC export path (USD subdivision schemes, NURBS support in importers). Licence and patent screen for subdivision and adaptive tessellation methods before any design.
- **Amended 2026-12-10 (owner)**: split-dice is compute-only and outputs to the software rasteriser. Iterative splitting runs inside one workgroup per patch, as a shared-memory queue with workgroup barriers (forward progress is guaranteed within a workgroup, not across workgroups). Only oversized patches use the global multi-pass split. Reference: Karis, ["Nanite + Reyes"](https://graphicrants.blogspot.com/2026/02/nanite-reyes.html), 2026-02-06; screen rectangles are clamped to 64 px, which "may force" hardware raster. See [research](research.md#frame-architecture-position-2026-12-10).
- **Output**: `parametric-surfaces-exploration.md` in this topic.
- **Related**: QSG.26 (geometry that never goes through import, in [questions](../../decisions/questions.md)).

## Frame architecture position (2026-12-10)

Owner-agreed; full text, facts and open checks in [research](research.md#frame-architecture-position-2026-12-10).

- **Chunk order (#98)**: culling, then the compute software raster (W18.5, W18.6), then the 64-bit visibility target, then a vertex-pulling hardware path. Needs only the compute kind, indirect draws and 64-bit buffer atomics. Mesh + task is not on this path.
- **Quality and performance goals**: the list lives in [research](research.md#quality-and-performance-goals); add new goals there.

## Decisions (2026-11-08)

| ID | Decision |
|---|---|
| Q18.1 | Start with a vendored meshlet builder. W18.1 first produces a comprehensive comparison of the options (meshoptimizer, DirectXMesh, METIS-based graph partitioning, an in-house builder) with pros, cons, licence and maintenance state for each, and picks from that table. |
| Q18.2 | Mesh shaders are a required feature (Q12.2), so the mesh-shader path is the baseline cluster raster path and the compute path is not a fallback tier. *Amended 2026-12-10: for micropolygon visibility the compute software raster is first and mesh shaders are not on the critical path; see the frame architecture position above.* |
| Q18.3 | Geometry page is 128 KiB, two storage chunks, as an explained `inline constexpr static` (see the constants rule on the quality page). |

## Questions for the owner

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q18.1 | meshoptimizer vendored (algorithm library, MIT licence) or in-house meshlet builder? | W18.1 | Vendor meshoptimizer for the builder; simplification in-house in stage 2 if its simplifier proves insufficient |
| Q18.2 | Mesh shaders: required, optional, or skipped for compute everywhere? | W18.5 | Optional; compute path is the baseline |
| Q18.3 | Page size: equal to the storage chunk (64 KiB) or a multiple (e.g. 128 KiB)? | W18.1 | 128 KiB, two storage chunks |

### W18.9 Implement the geometry page pool (geometry pool chunk G3) · execute · after W18.1

- **Goal** (accepted 2026-12-18, [geometry pool addressing section 7](../render-graph-gpu-driven/geometry-pool-addressing-design.md#7-migration-work-chunks-one-plan-each), owner calls 10.1 to 10.5 ruled): the 128 KiB page allocator on plain slabs beside the legacy pool: free list (lowest slab first), page ids, slab base-address table, LRU array, pin flag, page migration for shrink. Page contents follow the page format of W18.1.
- **Done when**: unit tests: allocate, free, pin, evict order, slab add, migrate-and-drop, no page id reuse while a frame in flight references it.

### W18.10 Implement vertex-pulling addressing (geometry pool chunk G4) · execute · after W18.9, W11.8, W12.2

- **Goal** (accepted 2026-12-18): vertex, mesh or compute shaders read vertices through page id and the slab table `addr_table<GeometryPage[2048], 64>` (B8, ruled 10.2). Needs B8's execute chunk W11.8 and the compute kind (W12.2); W12.3 only for a mesh variant. First consumer of B8 in the page pool; S15 does not wait for it (W15.2 draws from the legacy pool, OC6).
- **Done when**: harness: a meshlet scene renders bit-equal through page addressing and through a direct buffer.

### W18.11 Retire the legacy geometry pool (geometry pool chunk G6) · execute · after W18.6

- **Goal** (accepted 2026-12-18): when the legacy indexed path is gone, delete the legacy sparse pool: translator, `GlobalResourcePool`, `SparseRangePooled`; W15.2's legacy draw-generation branch, its range gate and the 52 B vertex decode go with it. The throw-away share of W15.2 (estimate: under 10 %, measured in this chunk) is recorded.
- **Done when**: legacy draw commands removed; tests green.
