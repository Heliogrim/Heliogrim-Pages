# Research: Terrain, Multi-Level Layers, Deformation, Bounded Effects

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/terrain.md) and [work packages](../work/terrain.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W27.0 (clipmap versus CDLOD, open explore), W27.1 (v1 design: tile format, LOD, VT materials, height query, Jolt), W28.1 (v2 design: layer stack, voxel overlay, op log), W29.1 (bounded volumes), and Q27.1, Q27.2, Q28.1, Q28.2, Q29.1 (all ruled 2026-11-09, see [work decisions](../work/terrain.md)). Execute chunks (W27.2, W28.2, W28.3, W29.2) are not covered.

Skipped on purpose: erosion, hydrology, DEM import and cosmetic snow deformation, which are already researched ([amplification](../sources/research-siggraph-2019-2023.md#p3658200), [hydrology](../sources/research-open-topics.md#terrain-hydrology), [DEM](../sources/research-open-topics.md#dem-import), [snow](../sources/research-open-topics.md#snow-deformation)). The bibliographic entries in [research-world §4](../sources/research-world.md) (Losasso/Hoppe, Strugar, Ju, Lengyel, Barrett, Andersson) were abstract-verified there; this page adds body reads, licences and shipped-engine evidence.

The owner's "VSBVH" (dense-versus-sparse split, [Q40.1](../work/storage-streaming.md)) was searched and not found under that name; see Gaps. Terrain itself needs no BVH: tiles sit on a fixed integer grid.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| LOD (W27.0) | GPU-driven quadtree with per-vertex morph (CDLOD family, Far Cry 5 shape) | Geometry clipmaps (toroidal rings) | Nanite-style tessellated terrain | CPU-built chunk LOD with stitching strips; hardware tessellation |
| Tile and height storage (Q27.1, Q27.2) | 64 m tile, 16-bit heights with per-tile min/max, min/max in the quadtree node | Per-block quantisation as Jolt does | Compressed height (BC4) for GPU copy | 8-bit heights |
| Materials (W27.1) | Terrain virtual texture cache of layer-blended results | Procedural shader splatting for far/low tiers | Fully unique texel terrain | Unique mega-texture per world |
| Height query and physics | CPU authoritative tile, Jolt `HeightFieldShape` per tile | One shared sampler in HLSL and C++ | Bit-exact CPU/GPU hash of heights | Reading back GPU heights for authority |
| Multi-layer terrain (W28.1) | Layer stack as vertical solid intervals per sample | Quadtree RLE of stacks (QuadStack) for storage | Direct stack ray-casting / TIN rendering | Full-world voxel volume |
| Voxel overlay meshing (Q28.1) | Dual Contouring with QEF vertices and a topology guard | Surface Nets (cheap, non-manifold risk) | Manifold DC; SDF/ray-march rendering of overlay | Marching Cubes as primary |
| LOD seams of the overlay | Octree DC needs no crack patching | Transvoxel tables (MIT) as reference | Binary-octree temporal mesh extraction | Stitching by skirts only |
| Edit op log and determinism | Per-tile op log, integer or fixed-point replay, hash on authoritative CPU data | Server-authoritative snapshots plus delta ops | GPU-applied ops with CPU hash verify | Cross-compiler float replay |
| Bounded volumes (W29.1) | Authored volumes with priority and blend distance | Terrain-layer-derived volumes | Derivation from voxel caves | None |

## LOD: clipmap versus CDLOD (Serves: W27.0, W27.1)

- Geometry clipmaps cache terrain as nested regular grids centred on the viewer, updated incrementally; the paper reports a 40 GB US height map compressed about 100x to fit in memory at 60 fps (2004 hardware, not stated). The GPU Gems 2 follow-up moves the work to vertex textures. Fits a camera-centred world; the ring structure is independent of tile boundaries.
- CDLOD is a quadtree of regular grids drawn from the source heightmap with one distance-based LOD function (3D distance), per-vertex morphing and no stitching meshes; MIT licensed demo code. The author lists clipmap weaknesses (LOD distribution when the observer is high above the terrain, stitching strips); treat those as the author's claim, not a neutral comparison. No hardware-matched benchmark exists between the two for a visibility-buffer renderer, which is the W27.0 job.
- Far Cry 5 (GDC 2018, shipped) used a GPU quadtree over 64 m sectors with compute LOD, culling and stitching, about 2 ms GPU budget for full-screen terrain; the compute LOD pipeline is stated in the talk abstract, the detailed numbers (R16_UNORM 129x129 tiles, 160x160 sectors over 10 km, about 0.1 ms pipeline cost, tessellation dropped for displacement decals) come only from third-party slide notes found by search and are not verified. It matches Heliogrim's 64 m tile and per-tile min/max in quadtree nodes.
- Epic's Landscape (shipped) puts LOD per section in heightmap mips, one draw call per section, at most 1024 components recommended; heights are 16-bit with +-256 m at scale 100. This is the cost model of CPU-submitted terrain and contrasts with a GPU-driven path.
- Heliogrim's visibility buffer wants terrain as instances/meshlets (topic guidance); both techniques emit patches, so the difference is the selection and morph logic, not the raster path (inference).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Losasso, Hoppe, Geometry Clipmaps | 2004, SIGGRAPH | abstract | Can | Foundational; viewer-centred rings suit one camera but not per-tile streaming/editing |
| [2] Asirvatham, Hoppe, GPU Geometry Clipmaps | 2005, GPU Gems 2 | listed | Can | Vertex-texture form of [1]; the practical variant |
| [3] Strugar, CDLOD | 2010, JGT 14(4) / author PDF | abstract (body skimmed) | Should | Single LOD function, per-vertex morph, no stitching; MIT code |
| [4] Moore, Terrain Rendering in Far Cry 5 | 2018, GDC | abstract | Should | Shipped GPU-compute quadtree terrain at open-world scale; details unverified |
| [5] Epic, Landscape Technical Guide | UE5 docs | full | Can | Reference for tile/section sizes, 16-bit heights and draw-call cost |
| [6] Epic, Nanite tessellation and displacement | UE5 docs | full | Revisit | Experimental, scalar displacement only, not crack-free; trigger: stable Nanite-like tessellation in Heliogrim's pipeline |
| [7] Ulrich, Chunked LOD | 2002 | listed | Ignore | CPU chunk LOD with stitching; superseded by [3] (named as predecessor in [3]) |

## Tile and height storage (Serves: Q27.1, Q27.2, W27.1)

- 16-bit heights with per-tile (and per-node) min/max are the shipped norm: Landscape stores 16-bit with a Z scale, Far Cry 5 used R16_UNORM tiles. The ruling matches. Whether 16 bits at 1 m spacing hides terracing depends on relief; the ruled float32 fallback flag covers that.
- Jolt quantises per block (block size 2 to 8, 1 to 16 bits per sample, relative to each block's min/max) so real precision beats the nominal bit count; larger blocks save more memory than fewer bits. Sample count over block size must be at least 2; powers of two are best for storage and speed.
- Landscape duplicates edge vertices across neighbours; a 65x65 tile with shared edges is the same pattern and gives crack-free sampling.
- Epic's compressed height maps (BC4 or alpha) can show stair-stepping; only use for the GPU copy and keep R16 for authority (doc statement on displacement maps, applies by analogy).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [5] Landscape Technical Guide | UE5 docs | full | Should | Confirms 16-bit height range plus scale as production practice |
| [8] Jolt `HeightFieldShapeSettings` | docs, current | full | Should | Defines what the physics tile can store (see Tension) |
| [4] Far Cry 5 | 2018, GDC | abstract | Should | 64 m tiles with 16-bit heights in an atlas, per-node min/max |

## Materials and virtual texturing (Serves: W27.1, W17)

- Epic's runtime virtual texture caches blended landscape shading (base colour, normal, roughness, world height R16, displacement BC4); it is a cache, not refreshed every frame, so only static content should write to it; no Z-buffer, layering via sort priority. Page uploads are throttled (default 8 per frame in game).
- Sparse virtual textures (Barrett, Mittring 2008) are the origin of the indirection plus physical cache scheme; Far Cry 4/5 builds adaptive VT on it (listed through the Far Cry 5 abstract only).
- Procedural shader splatting (Frostbite 2007) blends layers per pixel from masks; it is the pre-VT alternative and relevant only as a low-tier path.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [9] Epic, Runtime Virtual Texturing | UE5 docs | full | Should | Shipped terrain VT: formats, pools, upload throttling, static-only rule |
| [10] Barrett, Sparse Virtual Textures | 2008, GDC | listed | Can | Origin of indirection plus tile cache; read only if W17 does not cover it |
| [11] Andersson, Terrain in Frostbite via Procedural Shader Splatting | 2007, SIGGRAPH course | listed | Can | Per-pixel splat as fallback tier; page 404 on fetch |

## Height query and physics (Serves: W27.1, W27.2)

- Jolt (MIT) supports a heightfield shape with up to 16 bits per sample, per-square `uint8` material index, and min/max compression bounds that leave headroom for later edits, plus `SetMaterials` capacity reservation. Its README claims deterministic simulation (limits in a separate section, not read).
- Tension to design around: Jolt's quantised block heights differ from the authoritative R16 or float32 tile, so `sampleHeight` and the physics surface agree only within quantisation error; the "identical to the shader" goal applies to the CPU/GPU pair, not CPU/Jolt (inference from [8]).
- Edits that exceed the declared min/max are ignored by Jolt's range clamp, so the shape must be rebuilt, not patched, in that case (doc statement: values outside the range are ignored).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [8] Jolt HeightFieldShapeSettings | docs | full | Should | Directly usable per-tile physics shape; MIT |
| [12] Jolt README and licence | repo | abstract | Should | MIT, determinism claim, C++17, clang 16+ |

## Multi-level layers (Serves: W28.1, Q28.2)

- The research vocabulary is "layered terrain", "material stacks" or "stack-based terrain", not "multi-layer height field". Benes and Forsbach (2001) and Peytavie et al. store vertical material intervals per cell; Löffler et al. (VMV 2011) render stack terrain with a LOD hierarchy by converting to triangles.
- QuadStack (TVCG 2021) run-length encodes vertical stacks and merges coherent neighbours in a quadtree: 4x to 54x less memory than voxels, 18 to 79 MRays/s on the GPU; it has no local edit algorithm (stated by [14]).
- Malyshau 2026 compares six renderers on the hand-made two-layer terrain of Vangers (height-field ray march, voxel-accelerated march, sliced proxies, bar rasterisation, compute scatter, fitted triangle mesh). The fitted TIN had the lowest mean frame time on every device tested, with 319 MiB GPU geometry and 535 MiB CPU triangulation; fitting cost depends on the overhang layer; at eye level, scatter loses coverage and an over-simplified mesh can miss a wall. WebGPU, so numbers do not transfer; abstract read only.
- Cave interiors are not terrain-like in scale: a stack per 1 m sample inside 64 m tiles is cheap, but a fully 3D cave system is where the voxel overlay takes over (ruling). No source gives the crossover.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [13] Graciano et al., QuadStack | 2021, TVCG 27(9) | listed (search summary) | Can | Compact stack storage with a GPU renderer; no edit path |
| [14] Malyshau, Six Ways to Draw Vangers | 2026, arXiv 2608.17390 (JCGT submission) | abstract | Revisit | Only comparative study of editable layered fields; trigger: peer-reviewed and a Vulkan measurement |
| [15] Löffler, Müller, Schumann, Stack-based Terrains | 2011, VMV | listed | Can | Mesh LOD for stacks; method fits the mesh-per-tile route |
| [16] Benes, Forsbach, layered data structure | 2001 | listed | Can | Origin of per-cell vertical intervals; classic, successor is [13] |

## Voxel overlay meshing (Serves: W28.1, Q28.1)

- Dual Contouring (Ju et al. 2002) contours a signed grid whose edges carry Hermite data (exact intersection point and normal), positions each vertex by minimising a quadratic error function, and simplifies on an octree with no restriction and no crack patching; it also gives a topology-safety test (manifold checks plus per-face equivalence) so simplification does not disconnect the mesh. The paper's example: real-time CSG edits of a temple; the octree CSG operation took about 30 ms (2002 hardware).
- Schaefer and Warren, "Secret Sauce": solves rank-deficient QEFs with mass points (the vertex falls back to the mass point of the crossings), stores a QEF in 10 floats, merging two takes about 10 operations versus about 150 in a QR form, and updates mesh data in constant time under CSG. The relevant risk for "self-intersection fix-up" (ruling): the QEF minimiser can leave its cell and make folded geometry; the mass-point bias and clamping are the documented mitigations, a post-pass is not described in what I read.
- Surface Nets: one vertex per cell at the centre of mass of crossings, no ambiguous cases, simple, about half the primitives of Marching Cubes in the author's JavaScript benchmark (274.6 versus 124.3 ms at frequency 10, a commenter suspects a counting bug; non-transferable), no sharp features, can be non-manifold. Aaltonen reports using a quick GPGPU surface-net pass for meshing dynamic SDF shapes in Claybook and calls it iffy (an X post, pointer only).
- Dual Contouring needs gradients; Hermite data from noise or interpolated fields needs numerical differentiation and a least-squares solve per vertex that can fail numerically ([17], the author's own view). Sharp carved edges for cave architecture are DC's differentiator.
- Manifold DC (Schaefer, Ju, Warren 2007) resolves non-manifold cells; I could not open it (404 on the Berkeley path), so it stays listed.
- No peer-reviewed GPU Dual Contouring with measured numbers was found; a student thesis and forum threads exist (pointers only). Real-time editing by octree DC and CPU meshing on Background fibers is the better-evidenced path.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [18] Ju, Losasso, Schaefer, Warren, Dual Contouring of Hermite Data | 2002, SIGGRAPH / TOG 21(3) | abstract (abstract, intro and topology section read) | Should | The ruled technique; classic with no modern replacement for sharp features |
| [19] Schaefer, Warren, Dual Contouring: The Secret Sauce | 2002 tech report | abstract (text extracted, partly read) | Should | QEF in 10 floats, mass-point fallback, constant-time edits |
| [20] Schaefer, Ju, Warren, Manifold Dual Contouring | 2007, TVCG | listed | Revisit | Fixes non-manifold; trigger: topology failures observed in the overhang tests |
| [17] Lysenko, Smooth Voxel Terrain Part 2 | 2012, 0fps.net blog | abstract | Can | Author's measured MC/SN/DC comparison; language and hardware not transferable |
| [21] Aaltonen, Claybook GPU clay and ray tracing | 2018, GDC | listed | Revisit | SDF world on GPU with sphere tracing; trigger: overlay needs fully GPU-side edits |

## LOD seams of the overlay (Serves: W28.1, Q28.1)

- Transvoxel (Lengyel, 2009/2010 thesis) inserts transition cells between full and half resolution blocks of Marching Cubes meshes; 9 sampled voxels give 512 cases that reduce to 73 classes; tables are look-up based; patent-free; the repository is MIT; it is for Marching Cubes cells and handles only a 2:1 ratio.
- Octree Dual Contouring needs no crack patching (Ju 2002), so the ruling's "Transvoxel-style seams" are a design choice rather than a requirement for an octree DC; they apply if the overlay uses a uniform-grid DC per block.
- Temporal popping when the camera moves is addressed by Ma et al. (SIGGRAPH Asia 2025) with a 4D binary-octree extraction; they target procedural camera trajectories, not edited worlds, so relevance is low for now.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [22] Lengyel, Transvoxel (site, tables repo) | 2010 thesis, repo MIT | abstract | Can | Seam reference with MIT tables; thesis PDF not opened |
| [23] Ma, Finkelstein, Deng, Spacetime octrees | 2025, SIGGRAPH Asia (arXiv 2509.13306) | abstract | Ignore | Procedural flythroughs; no edits; revisit only for pop-free LOD of the overlay |

## Edit op log, determinism and dirty tiles (Serves: W28.1, W28.2)

- The ruled design (op log per tile, server authority, hash verify) rests on bit-identical replay, which floating point does not guarantee across compilers, architectures or optimisation modes; Fiedler summarises what is safe: same binary on one architecture with locked FPU state and strict modes; unsafe: transcendentals, FMA contraction, reordering, parallelism. Gas Powered Games shipped lockstep with it.
- Jolt also advertises deterministic simulation but within its documented conditions (same build setup), which the README does not enumerate.
- Heliogrim implication (inference): hash on the authoritative CPU result per tile (server and client CPU are both x86-64, one toolchain) and treat GPU-applied results as a cache verified against it; brush kernels written in integer or fixed-point arithmetic remove the dependence on float rules.
- Voxel DC meshes derive from the edited Hermite data and need no hash of their own; hash the source data (inference).
- Real-time CSG edit cost on an octree is proportional to affected surface area, not volume ([19]).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [24] Fiedler, Floating Point Determinism | 2010, gafferongames.com | full | Should | Clear safe/unsafe list from shipped RTS experience; older, still valid for IEEE basics |
| [12] Jolt README | repo | abstract | Can | Deterministic simulation claim; conditions not read |

## Bounded effect volumes (Serves: W29.1, Q29.1)

- No terrain-specific literature binds weather, audio and GI to terrain layers. The nearest evidence is RDR2's alpha fog volumes that carve interiors (see [siggraph 2019-2023](../sources/research-siggraph-2019-2023.md), cloud entry) which handle "no exterior fog indoors" with volumes, not layers. That supports the ruling "authored volumes first".
- A volume query at a position is a small spatial lookup (priority, blend distance) over a bounded set per cell; it reuses the tile grid, so no new structure is evidenced as needed (inference).

## Tension with rulings

- **Q28.1 Transvoxel-style seams with Dual Contouring**: Transvoxel's published tables are for Marching Cubes cells ([22]); octree DC needs no crack patching ([18]). Not a conflict with the ruling, but the "Transvoxel-style" part is a custom derivation for DC, not a library drop-in.
- **Q27.2 and Jolt**: Jolt quantises per block and ignores values outside its declared range ([8]); a tile flagged float32 cannot be mirrored exactly in physics. The ruling stays; the design must state the tolerance.
- **Q27.1 65x65 samples versus Jolt**: Jolt advises power-of-two sample counts ([8]); 65 is 2^6+1, so a per-tile shape may need a test of the best block size.
- **Q27.1 1 m spacing versus shipped practice**: Far Cry 5's 129x129 per 64 m tile is about 0.5 m spacing (third-party notes). Not a conflict, but the displacement route for fine detail is the Revisit-level Nanite-style tessellation or displacement decals.

## Gaps

- **VSBVH**: no paper or system with this name was found (searched variable/voxel sparse BVH). Closest: Stich et al., Spatial Splits in BVHs (HPG 2009, SBVH, abstract only via search) for non-uniform primitive sizes, which is a ray-tracing structure rather than a world-partition one. Ask the owner for the intended reference before evidence is gathered for [Q40.1](../work/storage-streaming.md).
- **Clipmap versus CDLOD**: no measured comparison against a visibility buffer exists; W27.0 must measure. Far Cry 5 numbers need the slides themselves (GDC Vault page needs a pass; third-party notes only).
- **GPU Dual Contouring**: no peer-reviewed, measured GPU DC found; the self-intersection fix-up named in the ruling needs a spike.
- **Cave crossover**: when a layer stack must hand over to the voxel overlay is unmeasured.
- **Not opened**: Transvoxel thesis, Manifold DC, Barrett, Mittring, Asirvatham/Hoppe, QuadStack body, Löffler 2011, Benes 2001, Andersson 2007, Jolt determinism section, Nanite Landscape internals.
- **Pointers**: UE5 Landscape Nanite documentation (forum threads only found), Frostbite and Dunia terrain talks (listed), Adaptive Virtual Texture in Far Cry 4 (GDC 2015, not found).

## Sources

1. Losasso, Hoppe. Geometry Clipmaps: Terrain Rendering Using Nested Regular Grids. ACM TOG 23(3), SIGGRAPH 2004. https://hhoppe.com/proj/geomclipmap/ (patent notice not read)
2. Asirvatham, Hoppe. Terrain Rendering Using GPU-Based Geometry Clipmaps. GPU Gems 2, 2005. (listed via [1])
3. Strugar. Continuous Distance-Dependent Level of Detail for Rendering Heightmaps. JGT 14(4), 2009; author PDF 2010. https://github.com/fstrugar/CDLOD (MIT)
4. Moore. Terrain Rendering in 'Far Cry 5'. GDC 2018. https://gdcvault.com/play/1025480/Terrain-Rendering-in-Far-Cry
5. Epic Games. Landscape Technical Guide. https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine
6. Epic Games. Working with Nanite-Enabled Content (tessellation and displacement). https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-naniteenabled-content
7. Ulrich. Rendering Massive Terrains using Chunked Level of Detail Control. SIGGRAPH course 2002. (listed, cited by [3])
8. Jolt Physics. HeightFieldShapeSettings. https://jrouwe.github.io/JoltPhysics/class_height_field_shape_settings.html (MIT)
9. Epic Games. Runtime Virtual Texturing. https://dev.epicgames.com/documentation/en-us/unreal-engine/runtime-virtual-texturing-in-unreal-engine
10. Barrett. Sparse Virtual Textures. GDC 2008. (listed)
11. Andersson. Terrain Rendering in Frostbite Using Procedural Shader Splatting. SIGGRAPH 2007 course. https://www.ea.com/frostbite/news/terrain-rendering-in-frostbite-using-procedural-shader-splatting (listed, 404)
12. Rouwe. JoltPhysics README. https://github.com/jrouwe/JoltPhysics (MIT)
13. Graciano, Rueda, Pospisil, Bittner, Benes. QuadStack: An Efficient Representation and Direct Rendering of Layered Datasets. IEEE TVCG 27(9), 2021. https://dcgi.fel.cvut.cz/en/publications/2021/graciano-tvcg-quadstack/ (listed)
14. Malyshau. Six Ways to Draw Vangers with WebGPU: Real-Time Rendering of Editable Multi-Layer Height Fields. arXiv 2608.17390, 2026. https://arxiv.org/abs/2608.17390
15. Löffler, Müller, Schumann. Real-time Rendering of Stack-based Terrains. VMV 2011. (listed)
16. Benes, Forsbach. Layered Data Representation for Visual Simulation of Terrain Erosion. 2001. (listed)
17. Lysenko. Smooth Voxel Terrain (Part 2). 0fps.net, 2012. https://0fps.net/2012/07/12/smooth-voxel-terrain-part-2/
18. Ju, Losasso, Schaefer, Warren. Dual Contouring of Hermite Data. ACM TOG 21(3), SIGGRAPH 2002, doi:10.1145/566654.566586. https://www.cs.rice.edu/~jwarren/papers/dualcontour.pdf
19. Schaefer, Warren. Dual Contouring: The Secret Sauce. Rice tech report 2002. https://people.eecs.berkeley.edu/~jrs/meshpapers/SchaeferWarren2.pdf
20. Schaefer, Ju, Warren. Manifold Dual Contouring. IEEE TVCG 2007. (listed)
21. Aaltonen. GPU-Based Clay Simulation and Ray-Tracing Tech in Claybook. GDC 2018. https://media.gdcvault.com/gdc2018/presentations/Aaltonen_Sebastian_GPU_Based_Clay.pdf (listed; slides not opened)
22. Lengyel. Voxel-Based Terrain for Real-Time Virtual Simulations. PhD thesis, UC Davis, 2010; Transvoxel. https://transvoxel.org/ ; tables https://github.com/EricLengyel/Transvoxel (MIT)
23. Ma, Finkelstein, Deng. Temporally Smooth Mesh Extraction for Procedural Scenes with Long-Range Camera Trajectories using Spacetime Octrees. SIGGRAPH Asia 2025, arXiv 2509.13306. https://arxiv.org/abs/2509.13306 (code: princeton-vl/BinocMesher, licence not read)
24. Fiedler. Floating Point Determinism. gafferongames.com, 2010. https://gafferongames.com/post/floating_point_determinism/
