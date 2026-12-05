# Micropolygon and Virtualised Geometry

**Systems**: S18 (and #82 for the scratchpad borrows) · **Track** B · **Milestone** M3
**Status**: <span class="hg-status summary">plan</span>. Research from [rendering](../../sources/research-rendering.md) section 2 (existence of DGF, Kuth et al., Mlakar et al. seen on search results; details unverified). The [micropoly system page](../../systems/micropoly-renderer/index.md) is a placeholder.
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).
**Work**: [work packages and owner decisions](work.md).

## Target

Cluster-DAG geometry with error-driven LOD, page streaming, software rasterisation for pixel-sized triangles and hardware or mesh-shader rasterisation for larger ones, output into the visibility buffer. Scenes with hundreds of millions of source triangles stream and render at pixel-sized detail within the frame budget on the baseline GPU.

## Current state (checked 2026-11-07)

- `Engine.Graphics.Geometry`: 46 lines. `StaticGeometryStructure` asset exists. No meshlets, no DAG, no pages.
- #82 describes the micropolygon scratchpad in workgroup shared memory (per-lane index and vertex sub-sections written through shared helpers), which drives the region-borrow feature in ASL.
- Import goes through assimp into static geometry; no offline processing stage beyond that.

## Research summary

- Nanite (Karis, Stubbe, Wihlidal SIGGRAPH 2021; [source](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive), slides and notes read 2026-11-23): 128-triangle clusters, group-based DAG, BVH over ParentError, about 96% of clusters software rasterised, 128 KB pages, 5.6 B per triangle on disk. Earlier summary: about 128 triangles per cluster, hierarchical DAG with crack-free group boundaries, error metric per node, streamed pages, hardware raster for large and compute software raster for tiny triangles with 64-bit atomics, visibility buffer output. Quoted data rates about 9 B per triangle in memory and 5.6 B on disk (via the DGF paper summary; confirmed by the slides).
- Owner's MSc thesis ([entry](../../sources/research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan), 2024, RX Vega 56): a per-triangle Vulkan hybrid of compute and hardware raster with a 2x2 px area threshold, measured up to 150% faster on sub-pixel triangles but slower on natural meshes where macro and micro triangles share a wave. Supports per-cluster classification.
- Compressed meshlets: Kuth et al. (arXiv 2404.06359, abstract verified: 0.59 ms for 15.5M triangles on an RX 7900 XTX; the "VMV best paper" and 9.5 bits per triangle claims are not confirmed), DGF (AMD, HPG 2024) and Mlakar et al. (CGF 43(1) 2024) decompress in mesh shaders (listings seen, bodies not read).
- `VK_EXT_mesh_shader` (2022) on Turing+, RDNA2+, Arc; a compute fallback keeps portability. meshoptimizer is the reference meshlet builder.
- The report's recommendation: a first target of static meshlets plus GPU culling; defer DAG and streaming until measured; the streaming and page residency work is the largest engineering cost.
- SIGGRAPH 2026 ([source](../../sources/research-siggraph-2026.md), full text read 2026-11-22): nothing changes stages 1 to 4. [DJM](../../sources/research-siggraph-2026.md#p3811145) targets displaced micromesh bases, a format the plan does not use; its predecessor is [Micro-Mesh Construction](../../sources/research-siggraph-2019-2023.md#micro-mesh-construction), which DJM beats; [implicit surface compression](../../sources/research-siggraph-2026.md#p3811298) codes 8³ SDF bricks with block DCT, relevant to future SDF brick storage.

## Guidance

- **Stage 1, meshlets**: import-time meshlet build (meshoptimizer as a vendored algorithm library is within the vendor policy; otherwise an in-house builder) into a geometry page format; GPU culling and indirect draw through S15; hardware raster into the visibility buffer. This alone removes per-object CPU cost and gives cluster culling.
- **Stage 2, DAG and LOD**: offline cluster grouping and simplification into a DAG with a conservative error metric; the GPU selects clusters per frame by projected error; crack-free boundaries by locked group edges. Build runs on Background fibers in the worker role (S58) and the editor's import pipeline. Selection is local (parent error above, own error below) and needs monotonic error and bounds forced at build; see [Nanite](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive).
- **Stage 3, software raster**: a compute rasteriser for clusters whose triangles are pixel-sized, writing 64-bit `{ depth, id }` with atomics; the scratchpad layout from #82; a mesh-shader path for mid-size clusters where available. Nanite switches at a measured edge-length threshold (32 px), not at pixel size. Start the crossover measurement from the thesis threshold (2x2 px on GCN) and re-measure on the baseline ([thesis](../../sources/research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan)). Conflict: "where available" is stale, Q12.2 and Q18.2 made mesh shaders required; see [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan).
- **Stage 4, streaming**: pages requested by the culling pass (feedback), served by the residency manager (S03, S17); a pinned coarse LOD per asset so nothing disappears.
- Materials: resolved from the visibility buffer (S15); displacement and masked materials need a "programmable raster" path later (foliage, S25).
- GI interplay (W20.0): on-surface GI caches assume fixed triangles and a UV atlas, which conflicts with cluster LOD ([OSC](../../sources/research-siggraph-2019-2023.md#p3675382)); surfel GI over-spawns on dense geometry ([GIBS](../../sources/research-siggraph-2019-2023.md#gibs-surfels-2021)).
- Measure at every stage on the baseline GPU: cluster cull cost, software versus hardware raster crossover, page residency hit rate, DAG build time on the project's assets.

## Done when

- Stage 1: a scene of 10k instances of a 1M-triangle asset renders through meshlets with GPU culling in budget.
- Stage 3: a 100M-source-triangle scene renders at pixel-sized clusters with the software rasteriser; the visibility buffer resolve matches the hardware path in the harness.
- Stage 4: the same scene streams from a cold cache while the camera flies through it without a frame above budget.

## Open decisions

- meshoptimizer vendored or an in-house builder. meshoptimizer v1.3 (MIT) ships `meshopt_partitionClusters` and the Nanite-style `clusterlod.h`; METIS is Apache-2.0 ([cluster LOD builders](../../sources/research-open-topics.md#cluster-lod-builders)).
- Mesh shaders required, optional, or skipped in favour of compute everywhere. Conflict: Q12.2 and Q18.2 decided they are required; this entry is stale, see [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan).
- Page size and its relation to the storage chunk size (S03).
