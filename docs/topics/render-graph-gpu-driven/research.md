# Research: Render Graph v2, GPU-Driven Renderer, Large-World Coordinates

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](index.md) and [work packages](work.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves the open chunks: W07.1 (large-world design, Q07.1, Q07.2), W15.0 (GPU spec, Q12.2, Q15.1), W15.1, W15.4 and W15.5 (GPU-driven renderer design: tables, bindless, culling, visibility buffer, resolve, light culling; Q15.2, Q15.3) and the execute chunks W07.2, W15.2, W15.3 that follow them.

Deliberately skipped: W14.0 (done) and W14.1 (render graph v2 design, accepted 2026-11-25; evidence lives in [render-graph-v2-design](render-graph-v2-design.md) and [rendering-composition-exploration](rendering-composition-exploration.md)). Only the point where this page touches it is one line: the frame-graph literature (O'Donnell GDC 2017, Unreal RDG) was `listed` in the topic page and is not re-opened here. Meshlet/cluster LOD builders, software raster, VSM and GI are other topics; their existing evidence is linked, not repeated.

Much of the visibility-buffer, Nanite and light-culling evidence was already read in full by earlier agents; those entries are reused from the source reports and marked `full (reused)`.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| GPU culling pipeline (W15.4) | Instance frustum + HZB, cluster/meshlet culling, indirect args; two-pass occlusion with previous HZB | Cone backface culling per meshlet (Nanite found it not worth it); CPU pre-cull by quadtree | Persistent-thread culling (no Vulkan forward-progress promise) | Work graphs (D3D12 only); CPU-side per-draw culling |
| Draw submission | `vkCmdDrawIndexedIndirectCount` per pipeline bucket, per-draw data in storage buffers | Mesh-shader path with task-shader culling (required on min spec anyway) | Pure GPU pipeline switching | Pre-recorded command buffers |
| Bindless (W15.1) | One big descriptor-indexing set (runtime arrays, `nonuniformEXT`) | `VK_EXT_descriptor_buffer` later | Descriptor heap extension | Slot-based or per-material sets |
| Visibility buffer (Q15.2, Q15.3) | VB with material-classified compute resolve; analytic derivatives; 2x32 now, 64-bit atomic target with S18 | Resolve straight to lighting (forward from VB) for simple scenes | Uber-shader merging per material class (W16.1 measures) | Classic fat G-buffer as the default |
| Local-light culling (QSG.7) | 2D tiles + Z-binning (Drobot 2017) over exact VB depth | Clustered froxel lists (Filament, Persson) | Hybrid binning (Doom Eternal) | Plain Forward+ tiles without depth binning |
| Large-world coordinates (W07.1, Q07.1, Q07.2) | Double on CPU, camera-relative float on GPU, converted as early as possible | Per-region base offset for physics; Jolt double build (5 to 10 % cost) | Emulated DoubleFloat in shaders (only where unavoidable) | UE tile+offset (FLWC) scheme; double in GPU hot paths |
| Render graph v2 (closed) | Design accepted; see linked design | n/a | Async compute after measurement (Q14.1) | n/a |

## GPU culling and indirect draw  (Serves: W15.4, W15.2, Q15.1)

- Haar and Aaltonen (Ubisoft, PS4-class hardware; slide text only, extracted locally, PDF landing noted): CPU quadtree coarse cull, batch by drawcall hash, then GPU instance cull (frustum and occlusion), cluster-chunk expansion, cluster culling (64-triangle clusters), one multi-draw indirect. Static triangle backface culling per cluster removed 10 to 30 percent of triangles; backface plus cluster bounds 20 to 40 percent; shadows 30 to 80 percent. They report about 75 percent of the previous AC pipeline cost with roughly 10x the objects, and measured speedups of up to 3.5x on the culling-heavy parts. Numbers are PS4 and 2015; direction transfers, magnitudes do not.
- Two-phase occlusion: draw what was visible last frame (or the best occluders), build the depth pyramid, test the rest, draw newly visible. Their slides give a culling pass total of 2.3 ms. Correction (2026-12-09, [visibility report](../../sources/research-rendering-core-visibility.md)): the +2 percent and the 3.03 to 2.06 ms figures quoted here earlier belong to vertex-animation branching and the 8xMSAA trick in the same deck, not to two-phase culling; that report reads the 2.3 ms table as Xbox One with 250k moving objects, and names the scheme as test against the previous pyramid, draw, rebuild, retest (not "draw last frame's visible set first"). Nanite 2021 (full, reused) uses the same two-pass scheme on selected clusters with previous transforms and found cone backface culling not worth it (see [Nanite deep dive](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)). Consequence for the plan: `GpuSceneTables.Instance` needs a previous-frame transform.
- Kapoulkine's Vulkan renderer article (author's own shipped renderer guidance, no measurements given): indirect draws need CPU-side bucketing by pipeline because the GPU cannot switch pipeline objects; per-draw constants via `gl_DrawID` plus storage buffers; pre-recorded command buffers force inefficient culling. His open-source `niagara` (MIT) is a worked Vulkan reference with cluster cone culling, task-shader culling, compute cluster culling and meshlet occlusion culling, but the README gives no numbers.
- Persistent-thread culling (Nanite: 10 to 60 percent, typically 25 percent, saving) depends on workgroup forward progress, which Vulkan does not specify; see [forward progress](../../sources/research-open-topics.md#forward-progress). Level-by-level indirect dispatch is the portable path; an empty indirect dispatch costs about 0.2 us on PC (Wihlidal 2024, reused).
- Mesh shader sizing is already settled by [mesh shader best practice](../../sources/research-open-topics.md#mesh-shaders) (64 vertices, 124 to 128 triangles).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [1] Haar, Aaltonen. GPU-Driven Rendering Pipelines | 2015, SIGGRAPH Advances | full (slide text) | Should | Origin of instance, cluster, multi-draw pipeline and two-phase HZB; numbers are PS4-only |
| [2] Karis, Stubbe, Wihlidal. Nanite deep dive | 2021, SIGGRAPH Advances | full (reused) | Should | Modern shipped two-pass culling, HZB build 99 us, cones dropped |
| [3] Kapoulkine. Writing an efficient Vulkan renderer | 2020, GPU Zen 2 / author blog | full | Should | Concrete Vulkan indirect and bindless recipe by an author of shipped work; no measurements |
| [4] Kapoulkine. niagara | 2018 to 2026, GitHub (MIT) | abstract (README) | Can | Reference code for cluster, task-shader and HZB culling; streamed hobby renderer |
| [5] Wihlidal. Optimizing the Graphics Pipeline with Compute | 2016, GDC | listed | Can | Cited by The Forge for triangle filtering; slides not opened (404 on tried mirror) |
| [6] Wihlidal. Nanite GPU-Driven Materials | 2024, GDC | full (reused) | Should | Level-by-level indirect cost, raster bins, shading in compute |
| [7] Vulkan spec "Shader Execution", issue #2233 | 2023 to 2025 | full (reused) | Ignore for persistent threads now | No forward-progress guarantee between workgroups |

## Bindless and descriptors  (Serves: W15.1, Q12.2)

- Kapoulkine [3]: bindless layout is one large texture array that materials index, material and transform data in storage buffers, `DrawData { material, transform offset, vertex offset }`, vertices in one shared buffer with manual fetch, one index buffer. Extension `VK_EXT_descriptor_indexing` (core 1.2) allows updating without rebinding. The spec minimum for per-stage sampled images is 16, so bindless is a hardware assumption; on the RDNA3 / Ada minimum spec this is not a concern. Caveats: storage buffers can cost more than UBOs on some hardware, and material lookups add one indirection.
- Khronos sample doc [8]: `VK_EXT_descriptor_buffer` removes pools, allocate/update/bind calls; descriptors are written into buffers via `vkGetDescriptorEXT`. Layouts stay. The sample page says nothing about driver coverage or its relation to descriptor indexing, so it is a later option, not a baseline.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [3] Kapoulkine | 2020 | full | Should | Descriptor-indexing single set is the base for visibility-buffer resolve |
| [8] Khronos. descriptor_buffer_basic sample | 2023+, docs.vulkan.org | full (sample page) | Revisit | Trigger: measured CPU cost of descriptor updates in the upload/mirror path, or driver coverage confirmed on both vendors |
| [9] Khronos Vulkan Guide, descriptor chapters | n/a | listed | Revisit | Chapter pages not opened; read before W15.1 writes the bindless contract |

## Visibility buffer, resolve and materials  (Serves: W15.1, W15.5, W15.3, Q15.2, Q15.3)

- Burns and Hunt 2013 (full, reused): 4-byte triangle plus instance id per sample against 20+ byte G-buffers. Still holds because bandwidth, not ALU, dominates; the modern successors are Nanite (64-bit atomic target, reused) and The Forge TVB 2.0.
- Hable (Filmic Worlds, RTX 3070, 1080p, PIX, toy engine with Perlin-blended material): VB-generated G-buffer beat deferred at about 10 px triangles (3.85 to 2.96 ms) and about 1 px triangles (6.43 to 4.34 ms); at 2 triangles per mesh VB lost (2.19 versus 1.81 ms) because of about 0.32 ms of classification overhead. Quad utilisation is the main driver: 1 px triangles run material code about 4x per pixel in classic raster. Analytic derivatives with `SampleGrad` are viable; only about 5 to 10 percent of nodes lead to derivative sinks; parallax occlusion and refractive eye shaders are hard cases. Supports Q15.2 (VB into a thin G-buffer). It is a toy engine, so magnitudes do not transfer; the fixed overhead is a point against the low-poly case, which interacts with the baseline GPU.
- The Forge (Apache-2.0, Engel): Triangle Visibility Buffer 2.0 drops draw calls for the VB fill and uses two compute invocations to filter triangles; release notes drop CPU cluster culling and later run triangle culling through work graphs where supported. Listed from the README only; useful as a code reference, not as evidence of numbers.
- Nanite (reused): shading moved to compute in UE 5.4, base pass 4.92 to 3.05 ms on Xbox Series X at 70 percent of 4K; materials binned per shader; empty dispatches cheap; 64-bit atomic VB shared by both raster paths. The counter-example [TLOU2](../../sources/research-siggraph-2019-2023.md#tlou2-tech-art) kept per-material G-buffer shaders; relevant to the W16.1 uber-shader analysis.
- Format question (Q15.3, QSG.16) is closed by [visibility buffer](../../sources/research-open-topics.md#visibility-buffer): 2x32 now, `R64_UINT` atomic target at S18 stage 3, with `VK_EXT_shader_image_atomic_int64` or a storage-buffer fallback.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [10] Burns, Hunt. The Visibility Buffer | 2013, JCGT | full (reused) | Should | Founding bandwidth argument; successors listed above |
| [11] Hable. Visibility Buffer Rendering with Material Graphs | 2021 (edited 2022), Filmic Worlds | full | Should | Measured on RTX 3070; analytic derivatives and per-material indirect dispatch; toy engine |
| [6] Wihlidal. Nanite GPU-Driven Materials | 2024, GDC | full (reused) | Should | Production compute material pass and classification |
| [12] Confetti. The Forge TVB 2.0 | 2021 to 2026, GitHub (Apache-2.0) | abstract (README) | Can | Permissive code reference for triangle filtering and VB; Engel's I3D 2021 slides not opened |
| [13] Schied, Dachsbacher. Deferred Attribute Interpolation | 2015, HPG | listed (reused) | Can | Analytic derivative basis; not reopened |

## Local-light culling  (Serves: W15.5, QSG.7)

Fully covered by the [local-light culling entry](../../sources/research-open-topics.md#local-light-culling): Olsson 2012 (clusters, GTX 480), Persson 2013 (64 px tiles, 16 slices, near slice), Drobot 2017 (Z-binning, PS4: tiled 9.00 to 7.65 ms). Read in full by that agent. Verdict inputs here: **Should** Drobot tiles + Z-bin (exact per-pixel depth from the VB), **Can** Olsson/Persson froxels (also serve fog and transparents), **Revisit** Geffroy's Doom Eternal hybrid (listed). Not re-fetched.

## Large-world coordinates  (Serves: W07.1, W07.2, Q07.1, Q07.2)

- UE5 doc [14] (opened in full, 2026-12-01): tile+offset (tile 256k) loses precision at tile edges and oscillated before 5.4; DoubleFloat (two floats, high and low) has constant precision but "many of the math functions ... have a substantial performance cost"; the recommendation is to switch to camera-relative translated world space as early as possible, where plain float is safe. Conversions between types cost performance and precision. This is the evidence behind the plan's "double on CPU, camera-relative float on GPU".
- Jolt docs [15] (author's own page, opened): float build is accurate within about 5 km of the origin; `JPH_DOUBLE_PRECISION` stores positions as double, keeps velocities, rotations and the broadphase in float, and is measured 5 to 10 percent slower than float (a naive all-double port more than 2x slower). Queries need a base offset so results stay near it; at 10000 km broadphase resolution drops to 1 m, causing extra narrow-phase tests; cooked data and builds are not compatible across precisions, and cross-platform determinism requires the same setting everywhere (relevant to server-authoritative play). Measured by the author on their own benchmarks; machine not stated here. Informs Q07.2: both options (per-region offset, Jolt double build) are credible.
- Godot docs [16] (vendor docs, qualitative): step sizes of single precision (about 0.0002 at 2048 to 4096, 0.0039 at 32768 to 65536, over 0.03 beyond 262144); suggests about 2 km for first-person and about 65 km as the ceiling for any 3D game before double is needed; shaders stay float and use emulation; triplanar mapping, world-space reconstruction from view space and local-coordinate-less GPU particles jitter far from the origin, 2D is excluded; origin shifting named as the low-end alternative. Useful as a checklist of shader paths that break, and for the fixed-origin mode (Q07.1): no cost figures given.
- Note for the existing remark that jitter is overstated at 10 km (about 1 mm ulp): Godot's table agrees (about 0.0005 at 4096 to 8192), the failures show as seams, accumulated error and shader reconstruction rather than vertex jitter alone.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [14] Epic. LWC Rendering in UE5 | UE 5.4+ docs | full | Should | Camera-relative float on GPU, double on CPU; avoids emulated doubles in hot paths |
| [15] Rouwe. Jolt Physics, big worlds | docs, current | full (section) | Should (as evidence for Q07.2) | Measured 5 to 10 percent cost; float rotation/velocity; MIT licence |
| [16] Godot. Large world coordinates | docs, 4.x | full | Can | Precision table and failure-mode checklist; no measurements |
| DoubleFloat in shaders | UE5 | full (via [14]) | Revisit | Only if a shader path cannot take camera-relative inputs; cost substantial |
| Tile+offset (FLWC) | UE5 | full (via [14]) | Ignore | Documented precision oscillation; Epic prefers DoubleFloat |

## Render graph v2  (closed; Serves: W14.1, W14.2)

Closed by the accepted [design](render-graph-v2-design.md). One-line summary of what evidence it relies on: frame graph declare/compile/execute (O'Donnell GDC 2017, Unreal RDG) as `listed` in the topic; synchronization2 for barrier derivation. Open items here are only measurements (async compute, Q14.1) and are not research gaps. Verdict: n/a, kept out of the table above.

## Tension with rulings

- Q15.3 (2x32 until S18) versus Nanite and the NVIDIA samples that use one 64-bit atomic target from both paths: already recorded as QSG.16 and [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan); evidence here does not change it.
- Q15.2 (thin G-buffer resolve) is supported by Hable and Nanite; the only counter-evidence is the low-density loss in Hable (VB overhead 0.32 ms) and TLOU2's per-material shaders. No flip proposed.
- Topic page text still says mesh shaders and ray query are optional; Q12.2 overrides (already flagged in the topic page).
- Q07.2 (per-region offset first, Jolt double evaluated in W34.0): Jolt's 5 to 10 percent cost and its base-offset requirement fit both, but note the determinism rule that every platform must use the same precision.

## Gaps

- Haar/Aaltonen text extracted only from slide fragments; per-pass timings were not read in order. Wihlidal GDC 2016 and Engel's I3D 2021 / GDC 2023 talks not opened (mirror 404/403). The HZB build part of this gap is closed (2026-12-20): the build is our own and measured, see [run (b)](gpu-driven-spike-results.md#run-b-hzb-build-oc13) and [spike round b](gpu-driven-spike-results.md#spike-round-b-2026-12-20).
- No measurement of the Heliogrim target: culling cost for 1M instances on RTX 4070, visibility-buffer overhead at low triangle density, HZB build cost. Needs the W15.8 spike (culling, HZB), the W15.5 design (visibility-buffer overhead) or the GPU harness. W15.8 numbers on the RX 9070 XT (not the RTX 4070): [GPU-driven spike results](gpu-driven-spike-results.md), all runs measured; owner round open.
- Bindless: Vulkan Guide descriptor chapters and `VK_EXT_descriptor_buffer` driver coverage not verified; `nonuniformEXT` cost on RDNA3 versus Ada unmeasured.
- Rebasing threshold (Q07.1): no source gives a measured threshold for streaming cells; needs a 100 km test in W07.2. Jolt double precision needs measurement in W34.0 on the project's workload.
- Hi-Z two-phase details from a peer-reviewed source (e.g. Hill and Collin, GPU Pro 2011) not opened.

## Sources

1. Haar, Aaltonen. GPU-Driven Rendering Pipelines. SIGGRAPH 2015 Advances in Real-Time Rendering. https://advances.realtimerendering.com/s2015/ (slides, no licence)
2. Karis, Stubbe, Wihlidal. A Deep Dive into Nanite Virtualized Geometry. SIGGRAPH 2021. https://advances.realtimerendering.com/s2021/
3. Kapoulkine. Writing an efficient Vulkan renderer. 2020. https://zeux.io/2020/02/27/writing-an-efficient-vulkan-renderer/
4. Kapoulkine. niagara. https://github.com/zeux/niagara (MIT)
5. Wihlidal. Optimizing the Graphics Pipeline with Compute. GDC 2016 (listed).
6. Wihlidal. Nanite GPU-Driven Materials. GDC 2024. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Nanite+GPU+Driven+Materials.pdf
7. Khronos. Vulkan specification, Shader Execution; Vulkan-Docs issue #2233. https://docs.vulkan.org/spec/latest/chapters/shaders.html
8. Khronos. descriptor_buffer_basic sample. https://docs.vulkan.org/samples/latest/samples/extensions/descriptor_buffer_basic/README.html
9. Khronos. Vulkan Guide, descriptor chapters (listed). https://docs.vulkan.org/guide/latest/
10. Burns, Hunt. The Visibility Buffer: A Cache-Friendly Approach to Deferred Shading. JCGT 2(2), 2013. https://jcgt.org/published/0002/02/04/
11. Hable. Visibility Buffer Rendering with Material Graphs. Filmic Worlds, 2021. https://www.filmicworlds.com/blog/visibility-buffer-rendering-with-material-graphs/
12. Confetti. The Forge. https://github.com/ConfettiFX/The-Forge (Apache-2.0; console platforms need a separate licence)
13. Schied, Dachsbacher. Deferred Attribute Interpolation for Memory-Efficient Deferred Shading. HPG 2015 (listed).
14. Epic Games. Large World Coordinates Rendering in Unreal Engine 5. https://dev.epicgames.com/documentation/en-us/unreal-engine/large-world-coordinates-rendering-in-unreal-engine-5
15. Rouwe. Jolt Physics documentation, Big Worlds. https://jrouwe.github.io/JoltPhysics/index.html (MIT)
16. Godot Engine. Large world coordinates. https://docs.godotengine.org/en/stable/tutorials/physics/large_world_coordinates.html (MIT)
17. Olsson, Billeter, Assarsson. Clustered Deferred and Forward Shading. HPG 2012 (reused, full). See [local-light culling](../../sources/research-open-topics.md#local-light-culling).
18. Drobot. Improved Culling for Tiled and Clustered Rendering. SIGGRAPH 2017 Advances (reused, full).
19. Persson. Practical Clustered Shading. SIGGRAPH 2013 Advances (reused, full).
