# Research: Micropolygon and Virtualised Geometry

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](index.md) and [work packages](work.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W18.1 (stage 1 design, Q18.1 builder comparison table, Q18.3 page size), W18.3 (DAG and LOD selection), W18.5 (software raster) and W18.7 (streaming), plus Q18.1 and the owner's 2026-12-01 request for vendor comparison tables with licences before a meshlet library is picked.

Reused, not refetched (all in existing reports; evidence marked "full via report"): Nanite deep dive and owner thesis ([2019-2023](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)), cluster LOD builders, visibility buffer, software raster, forward progress, cluster ray tracing and mesh-shader practice ([open topics, S18 section](../../sources/research-open-topics.md#cluster-lod-builders)). Freshly opened for this page: the library repositories and the compressed-meshlet papers (section 1 and 5).

Skipped: Q18.2 (mesh shaders required, closed by ruling), Q18.3 (128 KiB page, ruled), SIGGRAPH 2026 micromesh work (stays `watch`, see topic page).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Meshlet and cluster library | meshoptimizer 1.3 (MIT) | METIS (Apache-2.0) as quality comparison arm; in-house builder only for a measured gap | nv_cluster_builder / nv_cluster_lod_builder as reading material | DirectXMesh (Windows-centric, no grouping/simplify); unlicensed or GPL partitioners |
| Cluster LOD structure | Monotonic group hierarchy, group-merged bounds ([Nanite](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive), `clusterlod.h`) | Local-to-group cuts per level (vk_lod_clusters layout) | Voxel clusters for foliage | CPU-walked DAG, Batched Multi-Triangulation |
| Meshlet size and mesh-shader path (*Amended 2026-12-10: for micropolygons visibility is compute-first, see [frame architecture position](#frame-architecture-position-2026-12-10)*) | 64 v / 124-128 t start point | Up to 128 v / 256 t (AMD ceiling) | none | Compute-only tier (ruled out by Q18.2) |
| Software raster | Per-cluster classification, shared 64-bit visibility target at stage 3 | Warp de-dup of atomics; CuRast staged rule | Persistent-thread queues | Per-triangle classification, full software pipelines |
| Compressed geometry | meshopt `encodeMeshlet` for disk/memory index data | Kuth et al. strip codec as research reference | DGF (AMD hardware format) | Mlakar et al. as input (listed only) |
| Streaming and ray tracing | Level-by-level indirect dispatch; fixed coarse cut for BLAS | CLAS builds from selected cut | `VK_NV_cluster_acceleration_structure` successor | Work graphs (D3D12 only) |

## 1. Meshlet and cluster library comparison (Serves: W18.1, Q18.1)

Owner asked for vendor tables including licences. Everything below was read from the project pages on 2026-12-01 (README, licence file, GitHub repo metadata) unless marked. No library was built or benchmarked here; quality numbers (fill rate, cull efficiency, build time) are therefore absent and remain the W18.1 spike's job.

- meshoptimizer is the only candidate that covers the whole toolchain (meshlet build, spatial and topological partitioning, attribute-aware simplification with border locking, per-meshlet codec, bounds) in one MIT C++ library with a C header, under active development (repo pushed 2026-11-30, 4,296 commits, v1.3).
- NVIDIA archived both nv_cluster_builder and nv_cluster_lod_builder on 2025-11-13 and points users to meshoptimizer's `meshopt_buildMeshletsSpatial` and `demo/clusterlod.h`. Consequence: they are Apache-2.0 reading material, not a maintained dependency.
- METIS is a graph partitioner only (no meshlet, no simplifier). Its role would be the stage-2 group-split step, where Nanite used it; it needs GKlib and a CMake step, is C, and optimises edge cut more exactly than `meshopt_partitionClusters`.
- DirectXMesh builds meshlets (`ComputeMeshlets`, defaults 128 v / 128 t, range 32-256) but takes `XMFLOAT3` (DirectXMath), uses STL containers and may throw, and its README targets Visual Studio / clang-cl / WSL. No grouping, no simplification, so it cannot serve stage 2.
- DGF SDK is a format plus encoder from AMD, not a builder replacement: fixed 128-byte blocks, typically 3-6 B/triangle, hardware decode promised only for "future AMD GPUs", otherwise shader decode.

### 1a. Feature and licence matrix

| Library | Licence (evidence) | Language / build | Meshlet build | Cluster grouping | Simplify with border lock | Cluster-LOD builder | Codec | Maintenance (2026-12-01) |
|---|---|---|---|---|---|---|---|---|
| [meshoptimizer 1.3](https://github.com/zeux/meshoptimizer) | MIT (API metadata + LICENSE) | C++ sources, C header; CMake or drop-in files; vcpkg/Conan | `buildMeshlets`, `Scan`, `Flex`, `Spatial` (SAH) | `partitionClusters` (partition up to target + target/3) | `simplifyWithAttributes`, `SimplifyLockBorder`, `SimplifySparse` | `demo/clusterlod.h` single header (monotonic error, group-merged spheres) | `encodeMeshlet` (5-7 bit/tri claim) | Active; pushed 2026-11-30; 7 open issues |
| [METIS](https://github.com/KarypisLab/METIS) (+GKlib) | Apache-2.0 (README + LICENSE; GKlib bundles some third-party-licensed files, per-file check needed) | C; needs separate GKlib, CMake; `i64=1` option | none | k-way and recursive graph partition | none | none | none | Active; pushed 2026-11-16; no release page |
| [nv_cluster_builder](https://github.com/nvpro-samples/nv_cluster_builder) | Apache-2.0 | C++20, C API; CMake; TBB optional | Spatial split (SAH-like, axis-aligned, optional adjacency ratio cut) | Spatial bisection | none | none | none | Archived 2025-11-13, "no longer maintained" |
| [nv_cluster_lod_builder](https://github.com/nvpro-samples/nv_cluster_lod_builder) | Apache-2.0 (meshoptimizer dep MIT) | C++20; submodules nv_cluster_builder + meshoptimizer | via nv_cluster_builder | min-cut grouping with locked-vertex weights | via meshoptimizer | Yes: cluster, group, decimate (halving per pass), cumulative spheres and error | none | Archived 2025-11-13; README: "quick placeholder or learning tool", no attribute carry, no seam preservation |
| [DirectXMesh](https://github.com/microsoft/DirectXMesh) | MIT | C++, Windows/UWP/GDK first; WSL GCC 12+; CMake 3.21+, vcpkg | `ComputeMeshlets` (32-256 v/t, default 128/128) | none | none | none | none | Active; pushed 2026-11-12 |
| [AMD DGF SDK](https://github.com/GPUOpen-LibrariesAndSDKs/DGF-SDK) | Own code: NOT stated on the repo page; API reports "Other/NOASSERTION"; shipped LICENSE.md is a third-party notices file (MIT mostly). Treat as unverified until the repo's licence is read by the owner | C++ (DGFLib single header/cpp pair, DGFBaker, HLSL decoder) | DGFBaker: SAH clustering or pre-clustered input (accepts meshoptimizer) | none | none | none | DGF 128-byte blocks, DGFS super-compression (up to 22% less disk vs raw DGF blocks) | Pushed 2026-05-07; few commits; code-drop pace |
| In-house builder | Ours | C++23 modules | to write | to write | to write | to write | n/a | Our maintenance cost |

### 1b. Fit against Heliogrim constraints

| Library | clang-cl / Windows | Linux later | Vendorable under policy (permissive only) | Needs mesh-shader-sized output (64 v / 124-128 t) | Fits stage 1 | Fits stage 2 | Risk |
|---|---|---|---|---|---|---|---|
| meshoptimizer | Builds with all major compilers per README | Yes | Yes (MIT) | Configurable limits (`max_vertices`, `min/max_triangles`) | Yes | Yes, with `clusterlod.h` as reference | Simplifier quality on attribute-heavy assets unmeasured; module wrapper needed (`import <Bundle>;` style) |
| METIS | Needs GKlib + CMake; C99; Windows build known to work but unverified here | Yes | Yes, GKlib per-file check | n/a | no | Optional split step | Extra dependency; determinism not documented on the page read; need to fix seed for reproducible builds |
| nv_cluster_builder | C++20, MSVC STL path for parallel exec | Via libstdc++ only | Yes (Apache-2.0) | Yes | Possible | Possible | Archived; parallel path ties to specific STL |
| nv_cluster_lod_builder | C++20 | Via TBB | Yes | Vertex count unconstrained; may exceed 256 | no | Reference only | Archived; no attributes, no seam handling |
| DirectXMesh | Intended target | WSL only | Yes (MIT) | 32-256 | Possible | no | DirectXMath types; exceptions; platform lock-in |
| DGF SDK | D3D12 default, Vulkan via flag | unknown | Own licence unverified | Fixed blocks, not meshlets | no | no | Hardware decode only on future AMD; no NVIDIA path |

### 1c. Sources for this section

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| meshoptimizer repo and README [1] | v1.3, 2026 | full (README first 100k chars, licence API) | Should | MIT, whole stage 1+2 toolchain, maintained, the route NVIDIA itself recommends |
| meshoptimizer `clusterlod.h` [2] | 2026 (via [report](../../sources/research-open-topics.md#cluster-lod-builders)) | full via report | Should | Reference for monotonic error and group-merged bounds |
| METIS [3] | repo 2026, Apache-2.0 | full (README), licence via report | Can | Exact edge-cut partitioner as comparison arm; not needed unless meshopt partition measures worse |
| nv_cluster_builder [4] | NVIDIA, archived 2025 | full (README) | Revisit | Spatial SAH builder idea already folded into meshoptimizer `Spatial` |
| nv_cluster_lod_builder [5] | NVIDIA, archived 2025 | full (README) | Revisit | Clear cluster/group/decimate recipe; read for design, do not vendor |
| DirectXMesh [6] | MIT, active | full (README, ComputeMeshlets page) | Ignore | Dominated by meshoptimizer; no stage 2 pieces; Windows-centric types |
| vk_lod_clusters [7] | NVIDIA sample, Apache-2.0 (via [report](../../sources/research-open-topics.md#cluster-lod-builders)) | full via report | Can | Shipped-quality example of meshopt cluster LOD + mesh-shader + optional software raster + streaming |

## 2. Cluster LOD structure and selection (Serves: W18.3, W18.4)

- Nanite: 128-triangle clusters, groups of clusters simplified with locked group boundaries, BVH keyed on parent error, selection local per cluster; error and bounds made monotonic at build ([Nanite deep dive](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)). Karis (HPG 2022) states that once the tree is monotonic, storage and runtime are the same as earlier explicit-dependency schemes; the difference is how it is built.
- `clusterlod.h` and vk_lod_clusters implement the same rule (draw a cluster when its own group's projected error is over threshold and its generating group's is at or under it); both force monotone error and use group-merged bounding spheres. nv_cluster_lod_builder's halving per pass gives an expected level count of about log2(triangles / cluster size).
- Open limits: attribute carry through decimation and seam handling are weak in the NVIDIA builder; meshoptimizer exposes attribute weights, but the scale normalisation is a W18.3 spike (see [report](../../sources/research-open-topics.md#cluster-lod-builders)).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Karis, Stubbe, Wihlidal. Nanite deep dive | SIGGRAPH 2021 | full via report | Should | The shipped design; 128 t clusters, group DAG, error-keyed hierarchy |
| Karis. Journey to Nanite | HPG 2022 | full via report | Should | Explains why monotonic hierarchy equals older explicit-dependency schemes |
| Cignoni et al. Batched Multi-Triangulation | IEEE Vis 2005 | listed | Ignore | CPU-side origin; superseded by GPU selection |
| Epic. Nanite Foliage / Nanite-enabled content | UE 5.9 docs, 2026 | full via report | Revisit | Voxel clusters, Assemblies (3.5 GB to 29 MB tree); experimental, trigger: foliage work (S25) |

## 3. Meshlet size and mesh-shader raster (Serves: W18.1, W18.2)

- Vendor guidance: NVIDIA 64 v / 126 prims; AMD up to 128 v / 256 t with 128 threads, amplification groups handling 32-64 meshlets, small payload. Nanite uses 128 t. Start point from the existing report: 64 v and 124-128 t; measure.
- Q18.2 ruling: mesh-shader path is the baseline. No tension; the topic page text is stale (already flagged in the source report).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Kubisch. Introduction to Turing Mesh Shaders | NVIDIA blog 2018 | full via report | Should | Origin of 64/126 rule and task-shader culling gains |
| Oberberger, Kuth, Meyer. Mesh shader optimization and best practices | AMD GPUOpen 2024 | full via report | Should | RDNA-side limits and group sizing; needed for RDNA3 min spec |
| Khronos `VK_EXT_mesh_shader` | 2022 | listed | Should | The required API; behaviour limits to be read in spike |

## 4. Software raster and visibility target (Serves: W18.5, W18.6)

- Per-cluster classification wins: Nanite switches at a measured edge-length threshold, not pixel size; the owner's per-triangle thesis on RX Vega 56 gave up to 150% gain on sub-pixel triangles but lost on natural meshes with mixed waves (non-transferable to Ada/RDNA3; re-measure).
- Shared 64-bit target: Wihlidal GDC 2024 writes depth plus triangle and visible-cluster id with 64-bit atomics from both paths, avoiding UAV barriers. `VK_EXT_shader_image_atomic_int64` guarantees `R64_UINT`; fallback is storage buffer atomics.
- CuRast (2026 preprint): 3-stage CUDA raster, 2-5x faster than Vulkan on unique dense meshes, still an order of magnitude slower for low-poly; CUDA numbers do not transfer.
- Vulkan has no inter-workgroup forward progress guarantee; level-by-level dispatch is the portable path.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Wihlidal. Nanite GPU-driven materials | GDC 2024 | full via report | Should | 64-bit shared target, raster bins, shading in compute (base pass 4.92 to 3.05 ms on Xbox Series X) |
| Schutz, Kerbl, Wimmer. Point clouds with compute shaders | EGSR/CGF 2021 | full via report | Can | Warp de-dup cuts atomics 32 to 1 |
| Schutz et al. CuRast | arXiv 2026 | abstract via report | Can | Staged split rule; large-triangle fallback to hardware |
| Owner thesis, hybrid rendering with Vulkan | 2024 | full via report | Can | Measured crossover method; per-triangle part skipped |
| Laine, Karras. HP software rasterization on GPUs | HPG 2011 | abstract via report | Ignore | Full software pipeline 2-8x behind hardware |
| Kenzel et al. Software graphics pipeline | SIGGRAPH 2018 | listed | Ignore | Same conclusion, general case loses |
| Sorensen et al. GPU workgroup progress models | OOPSLA 2021 | full via report | Revisit | Occupancy-bound persistent threads work on desktop vendors; revisit if Khronos ships a guarantee |
| Microsoft. D3D12 work graphs | spec | full via report | Ignore | D3D12 only |

## 5. Compressed meshlets and geometry formats (Serves: W18.1, W18.7)

- meshoptimizer `encodeMeshlet`: README states 5-7 bits per triangle for triangle data, per-meshlet, stable format since v1.1. NVIDIA's sample reports about 3x on triangle indices (via report).
- Kuth et al. (arXiv 2404.06359 v2, CC BY 4.0, body not read): strip codec solved as MILP, 16:1 index compression versus vertex pipeline, 15.5 M triangles decompress and render in 0.59 ms on RX 7900 XTX (abstract only). The "VMV best paper" claim stays unconfirmed.
- DGF (AMD, HPG 2024): fixed 128-byte blocks, typically 3-6 B/tri, hardware decode only on future AMD, shader decode elsewhere. Nanite quoted on-disk 5.6 B/tri (slides), so DGF is comparable, not clearly better on disk. Paper PDF could not be read as text here (binary).
- Mlakar et al. (CGF 43(1) 2024) not opened (403 on the publisher).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| meshoptimizer meshlet codec [1] | 2026 | full (README) | Should | Same MIT dependency; no new library |
| Kuth et al. Towards practical meshlet compression [8] | arXiv 2024 | abstract | Can | Strong index ratio and decode cost on RDNA3; encoder is MILP (build cost unknown) |
| AMD. Dense Geometry Format [9] | HPG 2024 | listed (PDF unreadable) | Revisit | Trigger: a shipping AMD GPU with hardware decode and a Vulkan extension; licence of SDK still unverified |
| Mlakar et al. [10] | CGF 2024 | listed | Ignore | Not opened; no evidence beyond a title |

## 6. Streaming and ray tracing (Serves: W18.7)

- Nanite streams at cluster-group granularity, groups may span consecutive pages, hierarchy metadata stays resident; pinned coarse LOD avoids pop-out ([Nanite deep dive](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)). Heliogrim page ruling is 128 KiB (Q18.3).
- vk_lod_clusters throttles streaming per frame and traverses on GPU without readbacks.
- Ray tracing: `VK_NV_cluster_acceleration_structure` is NVIDIA-only and not ratified; D3D12 preview (2026-10-28) is cross-vendor with up to 256 t / 256 v CLAS, but build scratch grew in the sample (1.83 to 526 MiB) and Microsoft warns against assuming the headline gains. Fixed coarse cut in a KHR BLAS is the baseline (Nanite's own fallback is a coarse mesh).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| NVIDIA vk_lod_clusters [7] | 2025-26 sample | full via report | Can | Open reference for GPU traversal and streaming |
| `VK_NV_cluster_acceleration_structure` proposal | Khronos | full via report | Revisit | Trigger: cross-vendor VK_EXT |
| Patel. CLAS preview | DirectX blog 2026 | full via report | Revisit | Cross-vendor in D3D12, tradeoffs documented |

## Frame architecture position (2026-12-10)

**Status**: owner-agreed position (2026-12-10). It narrows the rows above and the mesh-shader wording of Q18.2 for the micropolygon path. Items marked *not verified* were not checked against a source.

### Visibility is compute-first

- **Micropolygons** go through the compute software rasteriser. The hardware rasteriser shades in 2x2 quads (at least 4 invocations per 1-px triangle) and has a fixed per-triangle setup rate. Mesh shaders change only the front end, so they do not help micropolygons.
- The software rasteriser gives full control of precision: fixed-point edge functions, a chosen subpixel precision, exact coverage, and a direct 64-bit `{depth, id}` atomic max.
- **Hardware path** (large triangles; the cluster threshold is to be measured: Nanite about 32 px per edge, owner thesis 2-4 px per triangle) starts as indirect draws with a vertex shader that pulls its own vertices (cluster id and vertex id, read from the geometry pool by buffer device address; [pool design G4](../render-graph-gpu-driven/geometry-pool-addressing-design.md)).
- Mesh shaders on the hardware path are a measured option later: per-triangle culling and vertex reuse, compared against the vertex shader on RDNA3 and Ada.
- Claim, *not verified*: Nanite's PC hardware path originally used vertex shaders; mesh shaders came later as an option.
- **Mesh + task** (pipeline-kinds [plan 2](../accel-lang/pipeline-kinds-design.md#16-execution-split)) is off the micropolygon critical path. It stays a pipeline kind in the minimum spec for non-cluster consumers (procedural geometry, strands, particles) and as the measured hardware-path option.
- **#98 order**: culling, then the compute software raster, then the 64-bit visibility target, then a vertex-pulling hardware path. This needs only the compute kind, indirect draws and 64-bit buffer atomics.

### Culling and forward progress

- Culling is multi-pass per cluster-DAG level with indirect dispatch and ping-pong buffers, plus two-pass occlusion.
- No cross-workgroup persistent threads. Opt-in only, behind a vendor allow-list and a measured gain. Karis 2026-02: on PC, Nanite cluster culling no longer uses persistent threads; consoles still do. This supersedes the "Revisit" cell for persistent-thread queues in the table above.
- Neither the Vulkan nor the D3D12 specification guarantees forward progress across workgroups (Vulkan-Docs issue #2233; Karis 2026-02). It is guaranteed within a workgroup.

### Split-dice (W18.8)

- Compute-only; its output goes to the software rasteriser. Dicing is compute, rasterisation is always software.
- Iterative splitting runs inside one workgroup per patch, as a shared-memory queue with workgroup barriers. This is safe because forward progress is guaranteed within a workgroup. Only oversized patches use the global multi-pass split.
- Reference: Karis, ["Nanite + Reyes"](https://graphicrants.blogspot.com/2026/02/nanite-reyes.html), 2026-02-06. Screen rectangles are clamped to 64 px; Karis notes this "may force" adding hardware raster.

### Facts with dates

"SS" = search summary only, not read at the source.

| Fact | Date | Source quality |
|---|---|---|
| D3D12 work graphs retail: Agility SDK 1.613 (SM 6.8); AMD RDNA3+ and NVIDIA Ampere+; Intel unconfirmed | 2024-03-11 | SS |
| D3D12 mesh nodes: preview only (1.715 preview, 2024-07); the 1.716 preview changelog says mesh nodes are disabled. No later source checked | 2025-01 | SS |
| Vulkan: `VK_AMDX_shader_enqueue` is provisional, AMD experimental drivers only; no cross-vendor work-graph extension | mid-2026 | SS |
| `VK_EXT_device_generated_commands` ratified with mesh-draw tokens; a compute dispatch token is not verified | 2024-09 | not verified (dispatch token) |
| Epic GDC 2024 work-graph talk "Nanite GPU Driven Materials" covers material shading, not culling | 2024 | SS |
| An empty `ExecuteIndirect` costs about 0.2 us | n/a | SS |

### Open checks

- 64-bit image atomics (`VK_EXT_shader_image_atomic_int64`) on RDNA3 and Ada, via gpuinfo.
- The DGC compute dispatch token.
- D3D12 mesh-node retail status in 2025-26.
- A real patent search (Epic and AMD techniques).
- Measurements: the SW/HW threshold, and mesh against vertex shader on the hardware path.

### Quality and performance goals

The owner will add goals here. One line each: goal, how it is measured, status. Keep the list flat so it can grow.

| Goal | Measure | Status |
|---|---|---|
| Crack-free LOD transitions | The same LOD rule for every cluster; check seams in the harness | risk, tracked |
| 64-bit target depth/id bit split | Fix the split against scene limits (depth precision, cluster and triangle id range) | risk, tracked |
| Masked and alpha-tested materials | Need a programmable software raster path; design in W18.5 | risk, tracked |
| SW/HW crossover threshold | Measured per hardware class | open |
| Mesh against vertex shader on the hardware path | Measured on RDNA3 and Ada | open |

## Tension with rulings

- Q18.1 (vendored builder) and Q18.2 (mesh shaders required) are consistent with the evidence. The topic page "optional/compute fallback" wording and the questions-page default "Optional" for Q18.2 are stale (already recorded in the source report); not flipped here.
- Q18.1's pre-written default says "meshoptimizer (algorithm library, zlib licence)"; the licence is MIT, not zlib (repo API and LICENSE). Correct the wording.

## Gaps

- No measured numbers on this hardware: meshlet quality (fill, cone-cull rate), `partitionClusters` vs METIS edge cut, simplifier error on Heliogrim assets, build time per asset. The W18.1 spike must produce them; none of the sources compare these libraries head to head.
- DGF SDK own-code licence not verifiable from the pages read; read the repo LICENSE.md header directly before any use. DGF paper and Mlakar et al. bodies unread.
- METIS on Windows/clang-cl and its deterministic output (seed handling) not tested; GKlib bundled-file licences need a per-file check.
- Kuth et al. body (encoder cost, decode shader cost per meshlet on NVIDIA) not read.
- Page-size evidence (128 KiB) rests on Nanite's 128 KB pages; no study of RDNA3/Ada effects was found.

## Sources

1. Kapoulkine, A. meshoptimizer v1.3. 2026. https://github.com/zeux/meshoptimizer (MIT)
2. Kapoulkine, A. `demo/clusterlod.h`, same repo (MIT)
3. Karypis Lab. METIS and GKlib. https://github.com/KarypisLab/METIS (Apache-2.0)
4. Knowles, P., Vaidyanathan, K. (NVIDIA). nv_cluster_builder. https://github.com/nvpro-samples/nv_cluster_builder (Apache-2.0, archived 2025-11-13)
5. NVIDIA. nv_cluster_lod_builder. https://github.com/nvpro-samples/nv_cluster_lod_builder (Apache-2.0, archived 2025-11-13)
6. Microsoft. DirectXMesh and ComputeMeshlets wiki. https://github.com/microsoft/DirectXMesh (MIT)
7. NVIDIA. vk_lod_clusters. https://github.com/nvpro-samples/vk_lod_clusters (Apache-2.0)
8. Kuth, B. et al. Towards Practical Meshlet Compression. arXiv 2404.06359, 2024. https://arxiv.org/abs/2404.06359 (CC BY 4.0)
9. AMD. Dense Geometry Format, HPG 2024; DGF SDK https://github.com/GPUOpen-LibrariesAndSDKs/DGF-SDK (code licence unverified)
10. Mlakar, D. et al. Computer Graphics Forum 43(1), 2024, DOI 10.1111/cgf.15014 (listed)
11. Karis, B., Stubbe, R., Wihlidal, G. A Deep Dive into Nanite Virtualized Geometry. SIGGRAPH 2021 (via [report](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive))
12. Karis, B. Journey to Nanite. HPG 2022. https://www.highperformancegraphics.org/slides22/Journey_to_Nanite.pdf
13. Wihlidal, G. Nanite GPU-Driven Materials. GDC 2024.
14. Epic Games. Nanite Foliage; Working with Nanite-Enabled Content. UE 5.9 docs.
15. Kubisch, C. Introduction to Turing Mesh Shaders. NVIDIA, 2018.
16. Oberberger, M., Kuth, B., Meyer, Q. Mesh Shader Optimization and Best Practices. AMD GPUOpen, 2024.
17. Schutz, M., Kerbl, B., Wimmer, M. Rendering Point Clouds with Compute Shaders. EGSR/CGF 2021. DOI 10.1111/cgf.14345
18. Schutz, M. et al. CuRast. arXiv 2604.21749, 2026.
19. Sorensen, T. et al. Specifying and Testing GPU Workgroup Progress Models. OOPSLA 2021. DOI 10.1145/3485508
20. Khronos. VK_EXT_shader_image_atomic_int64; VK_NV_cluster_acceleration_structure proposal.
21. Patel, A. Clustered geometry preview. DirectX blog, 2026-10-28.
22. Owner. Hybrides Rendering mit Vulkan (MSc thesis), 2024.
23. Laine, S., Karras, T. High-Performance Software Rasterization on GPUs. HPG 2011.
24. Kenzel, M. et al. A High-Performance Software Graphics Pipeline Architecture for the GPU. SIGGRAPH 2018 (listed).
25. Cignoni, P. et al. Batched Multi Triangulation. IEEE Visualization 2005 (listed).
