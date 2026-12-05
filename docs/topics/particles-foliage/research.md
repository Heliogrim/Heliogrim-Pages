# Research: Particles and Foliage

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](index.md) and [work packages](work.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W24.1 to W24.4 (particles, Q24.1), W25.1 to W25.4 (foliage, Q25.1) and, per owner note 2026-12-01, volumetric/particle fluids, which depend hard on the particle system (neighbour grid, sort, pools, simulation stages). Bundle names follow the pending rename (W10.3): `Engine.Particles`, `Engine.Foliage`, render integration under `Engine.Graphics.Render.Foliage`.

Deliberately skipped: S18/S15 cluster culling and masked raster internals (see [far-field proxies](../../sources/research-open-topics.md#far-field-proxies) and [micropolygon research](../micropolygon/research.md)); froxel volume and wind field service internals (volumetrics topic); procedural scatter (S33). Q24.2 and Q25.1 are ruled (Decisions table); Q24.1 is ruled as a particle-specific compiler first.

Search effort note: many vendor pages (Niagara simulation stages, Unity GPU pages, ACM DL, GDC Vault talks) returned empty, 404 or blocked bodies; those are recorded `listed` or flagged in Gaps. Nothing below relies on search snippets as evidence.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Particle data model and authoring | Ordered module stack with declared reads/writes (Niagara model) | VFX Graph as second reference | Graph IR sharing with S47 once it exists | - |
| Pools, indirect, sort | Fixed-capacity SoA pools, dead lists, indirect dispatch (industry pattern, vendor-documented only partly); FidelityFX Parallel Sort (MIT) as sort baseline | Unsorted WBOIT for non-critical emitters | Onesweep-class single-pass sort | Latta 2004 million-particle (historic) |
| Particle lighting and collision | - | Froxel lighting (Hillaire 2015), depth and SDF data interfaces | Per-vendor measurement of depth collision under TAA | - |
| Foliage wind | Hierarchical main/detail bending (Sousa 2007) | Wind field texture instead of per-instance sources | - | - |
| Foliage instances and placement | - | Derived deterministic placement (Horizon), GPU-generated grass tiles (Ghost of Tsushima) | - | Stored per-instance data for non-overrides |
| Foliage LOD and alpha | Hashed alpha test / dithered cross-fade under TAA | Octahedral impostors; Nanite-style masked path as reference | Aggregate volumetric leaf LOD (Loubet and Neyret); Nanite voxel far LOD | - |
| Fluids (depends on particles) | - | PBF; DFSPH/IISPH as reference (SPlisHSPlasH, MIT); Unified Particle Physics; Niagara-Fluids-style local grids | FLIP/APIC grid hybrids; NanoVDB for volume rendering | NVIDIA FleX (no Vulkan, licence unread, dormant) |

## Particle data model and authoring  (Serves: W24.1, W24.3, Q24.1)

- Niagara's documented structure: systems contain emitters; each emitter is a stack of six groups (Emitter Spawn, Emitter Update, Particle Spawn, Particle Update, Event Handler, Render). Modules run in order top to bottom, each reads data and writes results back for later modules. Modules are HLSL-based, buildable as node graphs, with an inline CustomHLSL escape. Emitter Spawn/Update run on the CPU; the details panel shows whether an emitter runs CPU or GPU [1].
- Data interfaces (mesh, skeletal mesh, audio, ...) are the extension point for external data and are plugin-extensible [1]. This matches the `DataInterface` row in the work page. The page does not document how GPU simulation or simulation stages are compiled; that part of the topic page's Niagara description stays unverified.
- Unity VFX Graph: node graphs saved as assets, events from code, sub-graphs and nesting; the pages read do not document GPU capacity, compile model or GPU events [3].
- The two shipped systems agree on the shape the work page proposes (ordered modules with declared attributes). They do not show the compile-time attribute fusion; that is an in-house design choice, not backed by a source here.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [1] Epic, Niagara overview | 2026 docs (UE 5.x) | full | Should | Documented stack/module/data-interface model fits Q24.1 ruling; GPU details not covered |
| [3] Unity, VFX Graph manual 17.0 | 2026 docs | abstract | Can | Second shipped reference for graph-authored GPU effects; GPU internals not documented on pages read |

## Pools, indirect execution and sorting  (Serves: W24.1, W24.2)

- Fixed-capacity SoA pools with dead/alive lists, indirect dispatch and draw are consistently described in the earlier [world report](../../sources/research-world.md) (section 6) but remain vendor-level folklore there; no primary talk was opened in this pass (see Gaps).
- AMD FidelityFX Parallel Sort: compute radix sort, Vulkan and D3D12 samples, direct and indirect dispatch (indirect fits the pool counters), HLSL SM 6.0 wave ops, "RDNA+ optimized"; MIT licence; no benchmark in the README [7]. Needs a measurement on Ada before it is the sort of record.
- Onesweep: single-pass-prefix-sum LSD radix sort, ~2n global traffic per digit pass instead of ~3n; 29.4 GKey/s on 256M random 32-bit keys on an A100, about 1.5x CUB [6]. CUDA and a data-centre GPU: non-transferable numbers; the decoupled look-back it relies on assumes forward-progress behaviour that Vulkan does not guarantee (inference, not verified here). Paper is CC BY-NC-ND.
- Sort only for emitters declaring blending (work page) is consistent with weighted-blended OIT as the unsorted alternative [22] (listed only; already in [rendering research](../../sources/research-rendering.md)).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [7] AMD FidelityFX Parallel Sort | 2020-21, GPUOpen repo (MIT) | full | Should | Permissive, Vulkan, indirect dispatch; baseline to measure on Ada |
| [6] Adinets, Merrill, Onesweep | 2022, arXiv 2206.01784 | abstract | Revisit | Fastest published GPU radix sort but CUDA/A100; revisit if sort dominates the 1M-particle budget |
| [22] McGuire, Bavoil, Weighted Blended OIT | 2013, JCGT | listed | Can | Unsorted option for cheap emitters |
| [23] Latta, million-particle system | 2004, Gamasutra | listed | Ignore | Historic GPU-particle origin; superseded by compute |

## Particle lighting, collision and rendering  (Serves: W24.1, W24.4)

- Froxel lighting of particles builds on the Frostbite unified volumetrics work (Hillaire 2015); the volume is shared with fog (S21) [18]. Title confirmed earlier, body not read in this pass.
- Depth-buffer collision is screen-space and view-dependent; global SDF collision needs S20. Both are described in [world report section 6](../../sources/research-world.md) only as unverified claims. The topic's "determinism: cosmetic only" rule is compatible with every source read; none address server-authoritative games.
- Half-resolution rendering and soft particles are standard but no source was opened for numbers (Gaps).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [18] Hillaire, Unified Volumetric Rendering in Frostbite | 2015, SIGGRAPH Advances | listed | Can | Froxel lighting shared with S21; read at W24.4 |
| [1] Niagara data interfaces | docs | full | Should | Pluggable depth/SDF/skeletal providers as documented extension point |

## Fluids on the particle infrastructure  (Serves: owner note; world topic section 2)

- Owner ruling: fluids depend hard on particles. Mechanism (inference): particle fluids need a spatial neighbour grid (hash plus sort), per-step iteration over particles and neighbours (Niagara "simulation stages" concept, not documented on the page fetched [1]), and fixed pools; all of these are particle-system features, so they belong in the W24.1 design as extension points, not a separate system.
- Position Based Fluids: density constraints solved iteratively, GPU-friendly and unconditionally stable, incompressibility approximate [11] (abstract-level, via the earlier report; my PDF fetch was unreadable).
- SPH tutorial (Koschier, Bender, Solenthaler, Teschner): covers neighbour search and boundary handling; says large scenes with complex boundaries run on a single PC [13]. DFSPH/IISPH not named on the abstract page.
- SPlisHSPlasH (Bender, MIT): WCSPH, PCISPH, PBF, IISPH, DFSPH, PF solvers, viscosity, surface tension, rigid coupling; GPU only for neighbour search (CUDA cuNSearch); CPU AVX otherwise; bundled deps have separate licences [14]. A correctness reference, not a runtime.
- Unified Particle Physics (FleX paper): one particle solver for fluids, cloth, rigid and granular [12]. Shares infrastructure with the simulation topic's cloth.
- Niagara Fluids: "fire, smoke, gas"; 2D templates "optimised for games", 3D "for cinematics"; "fluids simulations can be heavy"; Epic's own workaround is baking to flipbooks; may crash GPU drivers on Windows [2]. Strong signal that bounded local volumes are the shippable scope, matching the world report.
- NVIDIA FleX repo: v1.2.0, backends CUDA/DX11/DX12 only, no Vulkan, 93 open issues, toolchain VS2013/2015 and CUDA 9; LICENSE.txt text not read [15].
- Grid methods: FLIP/APIC and Stable Fluids are classic, grid pressure solve; NanoVDB is GPU read-only storage/rendering, not a real-time solver [20][21].

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [11] Macklin, Mueller, Position Based Fluids | 2013, TOG 32(4) (SIGGRAPH) | abstract | Can | GPU-friendly, stable; approximate incompressibility; fits particle pools |
| [13] Koschier et al., SPH Techniques | 2019, Eurographics tutorial (arXiv 2009.06944) | abstract | Can | Neighbour search and boundaries reference; pick DFSPH vs PBF in an exploration |
| [14] SPlisHSPlasH (MIT) | repo, current | full | Can | Permissive CPU reference to validate a GPU solver; not vendorable as runtime |
| [12] Macklin et al., Unified Particle Physics | 2014, TOG 33(4) | abstract | Can | One particle backbone for fluid and cloth |
| [2] Epic, Niagara Fluids | docs | abstract | Can | Shows bounded-domain scope and the bake-to-flipbook fallback |
| [20] Zhu/Bridson 2005, Jiang APIC 2015, Stam 1999 | SIGGRAPH | abstract | Revisit | Grid hybrids only after PBF/SPH spike shows quality gap; trigger: smoke/explosion volumes needed |
| [21] Museth, VDB 2013 / NanoVDB 2021 | TOG / SIGGRAPH Talks | abstract | Revisit | Rendering sparse volumes, not simulating; relevant if volumetric smoke is baked |
| [15] NVIDIA FleX | repo | abstract | Ignore | No Vulkan, dormant, licence unverified; paper [12] is the useful part |

## Foliage wind and shading  (Serves: W25.1, W25.2)

- Sousa (Crysis): world-space wind per instance as the sum of nearby sources; main bending moves the plant along the wind with a height-scaled factor, renormalised to the original vertex distance ("spherical limited movement"); detail bending uses wind strength only, edge flutter along the normal and leaf bob along z, from four triangle waves (suggested frequencies 1.975, 0.793, 0.375, 0.193) with object, branch and vertex phases; artist vertex colours carry stiffness, phase and AO [4]. No timings or hardware stated: no cost numbers are transferable.
- Same chapter: translucency via per-vertex -N.L times E.L times a thickness texture; grass shaded per vertex because of fill rate; two-pass alpha judged not worth it [4]. 2007-era; the modern successor is the same bending sampling a shared wind field texture (topic design), which keeps per-vertex cost independent of the number of sources, as [4] argues.
- Hierarchical bending is stable across later shipped games (Horizon vegetation talk lists vertex programs for grass motion and "ground hugging") [17], listed only.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [4] Sousa, Vegetation in Crysis | 2007, GPU Gems 3 ch.16 | full | Should | Defines trunk/branch/leaf bending; still the baseline; replace per-instance sources with the wind field |
| [17] Sanders, Vegetation of Horizon Zero Dawn | 2018, GDC | listed | Can | Confirms vertex-program grass motion in a shipped open world; read the PDF later |

## Foliage instances, placement and grass  (Serves: W25.1, W25.2)

- Horizon's GPU run-time procedural placement (van Muijden, GDC 2017): compute shaders populate the world around the player from artist graphs; goals listed as deterministic and locally stable [17]. Matches the "derived, not stored" rule; listed evidence only.
- Ghost of Tsushima (Wohllaib, GDC 2021): individual grass blades generated on the GPU, each with procedural appearance and animation, "acres of grass" within memory and performance limits [16]. Blog summaries add: compute makes large tiles subdivided into small, vertex shader bends, one draw per loaded tile, replaced grass cards because cards overdrew; these are pointers only, not evidence.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [17] van Muijden, GPU Run-Time Procedural Placement | 2017, GDC | listed | Can | Deterministic derived placement; Vault page not read |
| [16] Wohllaib, Procedural Grass in Ghost of Tsushima | 2021, GDC Advanced Graphics | abstract | Can | Alternative to cards or meshes for ground cover; PS4/PS5 numbers not obtained |

## Foliage LOD, alpha and aggregates  (Serves: W25.1, W25.3, W25.4, Q25.1)

- Hashed alpha testing (Wyman and McGuire, I3D 2017): stochastic or hashed thresholds keep distant alpha-tested geometry from vanishing, with stable noise that adds no more temporal flicker than classic alpha test; also applies to alpha-to-coverage and screen-door transparency [5]. Directly relevant to masked leaves and dithered cross-fade under TAA.
- Nanite Foliage (UE docs, Experimental): in-hierarchy voxel clusters for the far field, programmable raster for masked and world-position-offset materials; Epic gave no engineering talk with slides (only docs and an artist talk) [8]. Nanite 2021 lists masked materials and aggregates as unsupported and overdraw-bound [9].
- Octahedral impostors (Brucks 2018): cheap per-mesh far LOD, listed only; body not fetched [19]. Combined with [8] the existing report concludes per-mesh impostors in S25 and in-DAG voxel LOD as a later spike.
- Aggregate leaf LOD (Loubet and Neyret, CGF 36(2) 2017): hybrid mesh/volume LoDs; later papers describe a mesh/volume classification per scale, microflake volumes for sub-resolution parts, and trilinear blending between adjacent scales to avoid popping [10]. Abstract not opened; research grade, fits W25.4 as a scheduled spike (Q25.1).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [5] Wyman, McGuire, Hashed Alpha Testing | 2017, I3D | abstract | Should | Peer-reviewed, solves alpha-test minification and TAA flicker for masked leaves |
| [8] Epic, Nanite Foliage | UE 5.x docs, Experimental | full (reused) | Revisit | Voxel far LOD is the seam to study at W25.4; Experimental, no talk |
| [9] Karis, Nanite deep dive | 2021, SIGGRAPH Advances | abstract (reused) | Can | Masked/overdraw limits inform the W25.3 measurement plan |
| [19] Brucks, Octahedral Impostors | 2018, blog | listed | Can | Standard far LOD; blog by tool author but body unread |
| [10] Loubet, Neyret, Hybrid mesh-volume LoDs | 2017, CGF 36(2) | listed | Revisit | Aggregate seam spike W25.4 after overdraw numbers |

## Tension with rulings

- No evidence contradicts the rulings. Notes: the work page Architecture text still says `Engine.VFX`/`Engine.World.Foliage` while the Decisions table (Q24.2) rules `Engine.Particles`/`Engine.Foliage`; the ruling holds, and the stale text will be fixed by the rename chunk. Q24.1 (particle-specific compiler first) is consistent with Niagara and VFX Graph both being product-specific module systems. Q25.1 (aggregate LOD scheduled, not first version) is consistent with [10] being research grade.
- Topic page states Niagara "simulation stages over grids and particles"; the simulation-stages doc page returned empty here, so that claim stays unverified.

## Gaps

- No fluids work chunk exists in the work page; the owner dependency (fluids on particles) needs a chunk or an explicit hook in W24.1 (neighbour grid, per-particle iteration stage).
- Not verified: Niagara GPU internals and simulation stages, GDC Niagara talk (Vault page fetched was a different session), VFX Graph GPU events and capacity, particle half-res and soft-particle numbers (GPU Gems 3 ch.23 URL 404), Frostbite particle lighting body, PBF full text (PDF unreadable), Loubet and Neyret body (host blocked), Horizon and Ghost of Tsushima slides.
- Needs measurement: sort cost at 1M particles on RTX 4070 (FidelityFX vs in-house), overdraw per foliage density tier, depth collision under TAA, impostor atlas memory.
- Pointers worth a later look: Epic Niagara Fluids reference guide, SPlisHSPlasH docs on DFSPH, GDC 2017 Horizon placement video.

## Sources

1. Epic Games. Overview of Niagara Effects for Unreal Engine. UE documentation, current. https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-niagara-effects-for-unreal-engine (proprietary docs; no code)
2. Epic Games. Niagara Fluids in Unreal Engine. UE documentation. https://dev.epicgames.com/documentation/en-us/unreal-engine/niagara-fluids-in-unreal-engine
3. Unity Technologies. Visual Effect Graph 17.0 manual. https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.0/manual/index.html and Context-Update.html
4. Sousa, T. Vegetation Procedural Animation and Shading in Crysis. GPU Gems 3, ch.16, 2007. https://developer.nvidia.com/gpugems/gpugems3/part-iii-rendering/chapter-16-vegetation-procedural-animation-and-shading-crysis
5. Wyman, C., McGuire, M. Hashed Alpha Testing. I3D 2017. https://research.nvidia.com/publication/2017-02_hashed-alpha-testing
6. Adinets, A., Merrill, D. Onesweep: A Faster Least Significant Digit Radix Sort for GPUs. arXiv 2206.01784, 2022. https://arxiv.org/abs/2206.01784 (paper CC BY-NC-ND 4.0)
7. AMD. FidelityFX Parallel Sort. GPUOpen, 2020-21. https://github.com/GPUOpen-Effects/FidelityFX-ParallelSort (MIT)
8. Epic Games. Nanite Foliage. UE documentation (reused from [far-field proxies](../../sources/research-open-topics.md#far-field-proxies)).
9. Karis, B. A Deep Dive into Nanite Virtualized Geometry. SIGGRAPH 2021 Advances (reused: [Nanite deep dive](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)).
10. Loubet, G., Neyret, F. Hybrid mesh-volume LoDs for all-scale pre-filtering of complex 3D assets. Computer Graphics Forum 36(2), 431-442, 2017. DOI 10.1111/cgf.13138
11. Macklin, M., Mueller, M. Position Based Fluids. ACM TOG 32(4), SIGGRAPH 2013. https://mmacklin.com/pbf_sig_preprint.pdf (see [world report](../../sources/research-world.md))
12. Macklin, M., Mueller, M., Chentanez, N., Kim, T.-Y. Unified Particle Physics for Real-Time Applications. ACM TOG 33(4), 2014. https://dl.acm.org/doi/10.1145/2601097.2601152 (see [simulation report](../../sources/research-simulation.md))
13. Koschier, D., Bender, J., Solenthaler, B., Teschner, M. Smoothed Particle Hydrodynamics Techniques for the Physics Based Simulation of Fluids and Solids. Eurographics Tutorial 2019; arXiv 2009.06944. https://arxiv.org/abs/2009.06944
14. Bender, J. et al. SPlisHSPlasH. https://github.com/InteractiveComputerGraphics/SPlisHSPlasH (MIT; bundled deps differ)
15. NVIDIA. FleX 1.2.0. https://github.com/NVIDIAGameWorks/FleX (licence text not read)
16. Wohllaib, E. Procedural Grass in Ghost of Tsushima. GDC 2021 Advanced Graphics Summit. https://gdcvault.com/play/1027033/Advanced-Graphics-Summit-Procedural-Grass
17. van Muijden, J. GPU-Based Run-Time Procedural Placement in Horizon Zero Dawn. GDC 2017, https://gdcvault.com/play/1024700/GPU-Based-Run-Time-Procedural ; Sanders, G. Between Tech and Art: The Vegetation of Horizon Zero Dawn. GDC 2018, https://media.gdcvault.com/gdc2018/presentations/gilbert_sanders_between_tech_and.pdf (PDF over 10 MB, not read)
18. Hillaire, S. Towards Unified and Physically-Based Volumetric Lighting in Frostbite. SIGGRAPH 2015 Advances (title confirmed in [world report](../../sources/research-world.md)).
19. Brucks, R. Octahedral Impostors. ShaderBits blog, 2018. https://shaderbits.com/blog/octahedral-impostors/
20. Zhu, Y., Bridson, R. Animating Sand as a Fluid. SIGGRAPH 2005; Jiang, C. et al. The Affine Particle-In-Cell Method. TOG 34(4), 2015; Stam, J. Stable Fluids. SIGGRAPH 1999 (all via [world report](../../sources/research-world.md) section 2).
21. Museth, K. VDB: High-resolution sparse volumes with dynamic topology. TOG 32(3), 2013; NanoVDB, SIGGRAPH 2021 Talks (via [world report](../../sources/research-world.md)).
22. McGuire, M., Bavoil, L. Weighted Blended Order-Independent Transparency. JCGT 2(2), 2013 (see [rendering report](../../sources/research-rendering.md)).
23. Latta, L. Building a Million-Particle System. Gamasutra, 2004.
