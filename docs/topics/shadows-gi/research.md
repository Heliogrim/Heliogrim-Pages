# Research: Shadows and Global Illumination

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](index.md) and [work packages](work.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

- Serves W19.1 to W19.4 (shadows: CSM, contact shadows, VSM, ray-query tier), W20.0 (the GI discussion brief, widened by the owner to ray query, virtual geometry edges and radiance cascades), W20.1 to W20.5 and Q19.1, Q20.1 to Q20.3.
- Most GI evidence already sits in the source reports and is **reused by link, not refetched**: [GI section 2019 to 2023](../../sources/research-siggraph-2019-2023.md#global-illumination-and-lighting), [GI web sources](../../sources/research-open-topics.md#global-illumination), [local-light culling](../../sources/research-open-topics.md#local-light-culling), [area lights](../../sources/research-open-topics.md#area-lights-ltc), [many-light sampling](../../sources/research-open-topics.md#many-light-sampling), [cluster ray tracing](../../sources/research-open-topics.md#cluster-ray-tracing). Evidence levels below are those stated there.
- Fresh this session: Epic VSM and MegaLights docs, idTech 8 GI (SIGGRAPH 2025, read in full), NRD, FidelityFX Denoiser, SVGF abstract, Bend screen-space shadows page.
- Skipped: Q19.1 is closed (VSM required, CSM is the first step); W19.1 is a design chunk, so CSM basics (texel snapping, PCF) are only cited as classics. Frostbite/Treyarch/Division probe history is reused as a leak-mitigation reference only.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Directional and local shadows | VSM (page table, 128² pages, static/dynamic split, clip levels); stable CSM as the first step | PCF vs SMRT-style ray-marched soft filter in VSM | Per-light resolution control; many-local-light shadow cost (MegaLights-style) | Distance-field shadows; PCSS as final answer |
| Contact and fine shadows | Screen-space contact shadows (Bend-style compute) | Short screen trace before ray query | none | none |
| Ray-query shadows and denoising | LTC plus ratio estimator, Peters sampling, ray query on the coarse cut | SIGMA/FidelityFX-style in-house shadow denoiser; SVGF-like | MegaLights-style stochastic many-light direct | NRD/RTXDI as dependency (proprietary) |
| Diffuse GI, structure | World-space irradiance/probe layer with per-frame ray budget (DDGI 2021, idTech 8) | Hash radiance cache (GI-1.0, idTech 8, SHaRC pattern); screen-probe gather (Lumen) | Surfels (GIBS); on-surface caches | NRC, SDFGI as primary |
| Probe leaks and large worlds | DDGI visibility plus camera-tracking cascades; authored interior volumes | Per-cell baked payload (Far Cry 3 / Division pattern) | Runtime-saved per-cell cache | none |
| Radiance cascades | none | Screen-space cascades as cheap near-field tier | Split RC / 3D world-space cascades (W20.5 spike) | Holographic RC (2D only) |
| ReSTIR family | ReSTIR for direct light at later stage only as idea | ReSTIR DI spike with ray query | ReSTIR GI/PT as GI tier (Q20.3) | RTXDI SDK |
| Virtual geometry interplay | Trace a fixed coarse BLAS cut plus screen-space/directional-occlusion detail recovery | SDF far field for overlapping kits | CLAS (VK_NV, D3D12 preview) | Per-frame BLAS rebuild from clusters |
| Transparents and fog | Sample the world probe layer per froxel and per pixel | Lumen-style froxel gather | none | none |

## Shadows: VSM and CSM  (Serves: W19.1, W19.2, W19.3, Q19.1)

- Epic's VSM mechanism, from the official docs (UE 5.9): 16k x 16k virtual map per light, 128 x 128 pages, pages allocated from depth-buffer analysis, one physical page pool for all lights. Directional lights use clipmap levels 6 to 22 (17 levels, about 0.64 m to 40 km, each covering twice the previous radius); empty levels are nearly free. Spot light = one 16k map with mips, point light = six faces.
- Caching is the performance key: pages persist; a moving light invalidates all its pages, a moving or added caster invalidates pages overlapping its light-space bounds. Static and dynamic casters keep separate depth copies so dynamic movement does not redraw static pages. WPO, PDO and skeletal deformation invalidate every frame; foliage is the named worst case. The page gives no millisecond numbers.
- Coarse pages are needed for consumers that sample at arbitrary positions (volumetric fog, forward translucency): local lights mark the root mip, directional lights several low clipmap levels. This ties directly to the plan's transparent pass and froxel volume.
- Epic says VSMs are "designed for Nanite and likely a poor fit without it": non-Nanite casters multiply into up to 48 culling instances per point light (8 mips x 6 faces) and 17 per directional light. For Heliogrim this matches the topic page's multi-view cluster pass; see [Nanite deep dive](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive) and the multi-view gap noted there.
- Soft shadows in VSM use ray-marched sampling (SMRT: 8 rays, 4 to 8 samples per ray at Epic scalability); projection cost scales with lights per pixel x rays x samples, independent of pages.
- Contact shadows: Bend Studio's screen-space shadow compute shipped for sun shadows in Days Gone (PS4, 2019) and later Sony titles; code is publicly downloadable but the page states no licence or timings, so check before reuse.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Epic, Virtual Shadow Maps docs | 2026, vendor docs (UE 5.9) | full | **Should** | Only shipped VSM with a described page, cache and clipmap design; no timings |
| [2] Karis et al., Nanite deep dive (reused) | 2021, SIGGRAPH Advances | full (see [source](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)) | **Should** | VSM through multi-view cluster pass with page-mask culling |
| [3] Aldridge (Bend), Inside Bend Screen Space Shadows | 2023, Sony Creators Conf / SIGGRAPH page | abstract (page only; slides/code not opened) | **Should** | Small compute pass fixing near-contact and distant detail, shipped since 2019 |
| [4] Dimitrov, Cascaded Shadow Maps | 2007, NVIDIA white paper (reused, unverified) | listed | **Can** | Classic still the basis of stable CSM; no modern successor is needed for the first step |

## Shadows: ray-query tier, area lights, denoising  (Serves: W19.4)

- Peters 2021 (reused, full): projected-solid-angle plus LTC with clamped optimal MIS, 1.47 ms full frame at 1440², 2 spp on an RTX 2080 Ti, in a Vulkan ray-query plus visibility-buffer renderer; the stack matches Heliogrim. Heitz 2018 ratio estimator keeps noise inside the shadow term ([area lights](../../sources/research-open-topics.md#area-lights-ltc)). Prerequisite: an area-light type (QSG.11).
- Denoising options: SVGF reports about 10 ms (±15 %) at 1920x1080 for full path-traced GI at 1 path per pixel on unspecified "modern hardware" (abstract only); it is a GI denoiser and far more than shadows need. NRD (REBLUR, RELAX, SIGMA shadow-only) is Vulkan-capable but sits under the NVIDIA RTX SDKs licence (proprietary, object-code redistribution only, NVIDIA marks, "fully interoperable with NVIDIA GPUs"), so it cannot be vendored. FidelityFX Denoiser 1.3 (shadows and reflections, SDK v1.1.4) documents a compact shadow denoiser design: 8x4 tile bitmask input, tile classification, 17x17 neighbourhood split into two passes, three-pass edge-avoiding a-trous; the doc page states no timings or licence (SDK v1.1.4 is MIT per [GI-1.0 notes](../../sources/research-open-topics.md#gi-1-0-brixelizer)).
- MegaLights (Epic docs): stochastic importance sampling of lights with a fixed rays-per-pixel budget; shadows by a short screen trace then HWRT against the simplified Nanite-fallback BVH; cost roughly constant with light count; directional lights off by default (keep suns on VSM); needs HWRT; blur and ghosting as light overlap rises. Direction of travel for many shadowed local lights; no timings published on the page.
- Mismatch artefact: ray shadows trace the coarse fallback cut while raster shadows use full cluster detail; MegaLights docs state quality depends on the simplified BVH.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [5] Peters, BRDF Importance Sampling for Polygonal Lights | 2021, ACM TOG | full (reused) | **Should** | Same stack (Vulkan ray query, vis buffer), 1.47 ms at 1440², 2080 Ti |
| [6] Heitz, Hill, McGuire, Analytic Direct Illumination and Stochastic Shadows | 2018, I3D | abstract (reused) | **Should** | Ratio estimator isolates noise into the shadow term |
| [7] Heitz et al., LTC polygonal-light shading | 2016, SIGGRAPH (ltc_code BSD) | abstract (reused) | **Should** | Closed-form raster area lighting; permissive licence; 2016 but still the standard |
| [8] Schied et al., SVGF | 2017, HPG | abstract | **Can** | Reference temporal+variance filter; about 10 ms at 1080p is for full GI, over budget for shadows |
| [9] NVIDIA NRD (SIGMA, REBLUR, RELAX) | 2025, repo docs | abstract (README, LICENSE read) | **Ignore** (vendoring) | Proprietary NVIDIA RTX SDKs licence; read design only |
| [10] AMD FidelityFX Denoiser 1.3 | SDK v1.1.4 docs | abstract (design page) | **Can** | Documented shadow-denoiser structure to reimplement; MIT at that tag |
| [11] Epic, MegaLights docs | 2026, vendor docs | full | **Revisit** | Trigger: area-light count in scenes exceeds a few shadowed lights per pixel |
| [12] Bitterli et al., ReSTIR DI (reused) | 2020, SIGGRAPH | abstract | **Revisit** | Many-light direct lighting; spike with ray query once lights exceed the S15 list budget |

## GI: scene representation and virtual geometry edges  (Serves: W20.0, Q20.1)

- idTech 8 (Sousa, SIGGRAPH 2025, full text): hardware RT treated as a "visibility tool"; only a limited ray count is affordable on lowest spec (Series S); level scale 5000 km² total drove the move away from baked lightmaps (DOOM Eternal level about 500 MB compressed, 4h to 10h bakes, which would scale to 27 to 68 days turnaround). The shipped design needs no disk data.
- Same talk, relevant to sharp edges: BLASes lack the upper-LOD detail, so compositing adds a ray-marched directional-occlusion pass (average unoccluded direction, denoised) to bring back high-frequency detail the traced scene misses. This is evidence for "trace the coarse cut, recover edges with screen-space occlusion".
- Lumen 2022 (reused): hardware tracing on Nanite fallback meshes with a short back-face-ignoring epsilon ray then a long ray to hide proxy-to-cluster mismatch; on kitbashed content HWRT "could have never shipped", so SDF tracing remained the answer there; "high-quality Nanite ray tracing is an active area of research" ([source](../../sources/research-open-topics.md#lumen-2022)).
- Cluster BLAS: `VK_NV_cluster_acceleration_structure` is NVIDIA-only and unratified; the D3D12 CLAS preview (Oct 2026) shows large memory wins (7,519 to 774 MiB on one sample) with caveats, but there is no cross-vendor Vulkan path in the registry ([source](../../sources/research-open-topics.md#cluster-ray-tracing)). Epic's own Nanite RT is still experimental.
- Global SDFs (Lumen clipmaps, Brixelizer, Godot SDFGI) lose thin and sharp geometry by construction (half-voxel expand over-occludes) and Godot's SDFGI cannot handle dynamic occluders or emissives ([source](../../sources/research-open-topics.md#surfels-sdfgi-studio)).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [13] Sousa, idTech 8 GI ("Fast as Hell") | 2025, SIGGRAPH Advances | full (pdftotext of slides and notes) | **Should** | Only shipped 60 Hz, console-class probe plus hash-cache GI with RT as visibility and BLAS detail loss addressed |
| [14] Wright, Narkowicz, Kelly, Lumen | 2022, SIGGRAPH Advances | full (reused) | **Should** | Fallback-mesh HWRT, epsilon-ray fix, SDF far-field rationale |
| [15] NVIDIA/Khronos, VK_NV_cluster_acceleration_structure + Microsoft CLAS preview | 2025 to 2026, proposal and blog | full (reused) | **Revisit** | Trigger: a cross-vendor VK_EXT reaches the registry |
| [16] Epic, Nanite RT notes (reused) | 2026, docs | full | **Ignore** for now | Native Nanite RT still experimental |

## GI: diffuse cache architectures  (Serves: W20.0, W20.1, W20.2, Q20.2)

- Probe grids with budget. DDGI 2019: 32x8x32 probes, 64 rays per probe, 2.6 ms indirect on an RTX 2080 Ti with all probes updated every frame; DDGI 2021 adds camera-tracking windows, multi-resolution cascades, relocation and probe sleeping (30 to 50 % savings), but ghosting from small bright moving lights remains and no per-frame ray budget ([source](../../sources/research-open-topics.md#ddgi)).
- idTech 8 is the shipped, budgeted version: 6 cascades of 16³ irradiance volumes (12³ on lower specs) plus hand-placed 10³ local volumes, one cascade and one volume updated per frame at 64/32/16 rays per probe by platform, visibility only first; ray hits stored as 128-bit packed data, shaded in a spatially hashed world radiance cache (about 20k entries updated per frame, previous-frame volumes feed multi-bounce); irradiance volumes are the final fallback. Final lookup chain: screen-space, hash radiance cache, volumes.
- idTech 8 numbers (SIGGRAPH 2025 talk, shipped DOOM The Dark Ages, hotspot scene): totals about 2.11 ms serial and about 1.71 ms async on Series S at 900p, about 1.9 ms and 1.4 ms on Series X at 1440p (denoise 0.18 to 0.21 ms, upscale 0.59 to 0.65 ms included); async saved about 0.4 to 0.5 ms. Console numbers do not transfer to an RTX 4070 directly, but a PC column was measured on an RTX 4080 at 4K with the same passes. Individual per-pass cells in the slide table were garbled by extraction and are not quoted.
- Hash radiance cache + screen cache: GI-1.0 reports 1.9 to 3.1 ms on an RX 6900 XT, MIT code (Capsaicin); its multi-bounce relies on previous-frame visibility, weak in interiors ([source](../../sources/research-open-topics.md#gi-1-0-brixelizer)). kajiya shows ReSTIR GI plus a camera-clipmap hash cache at about 2.3 + 0.55 ms on an RX 6800 XT, 1080p (archived repo, MIT/Apache).
- Screen-probe gather: Lumen final gather 3.74 ms at ½ ray per pixel on PS5, 1080p internal; tracer-agnostic ([source](../../sources/research-siggraph-2019-2023.md#lumen-radiance-caching-2021)).
- Surfels (GIBS) and on-surface caches (OSC) avoid volume leaks but need pools/spawning or UV islands; OSC conflicts with cluster LOD ([source](../../sources/research-siggraph-2019-2023.md#p3675382)).
- Per-cell persistence: every shipped per-cell payload found is baked (Far Cry 3 15 KB to about 270 KB per 64 m sector; Division 1.07 GB for Manhattan; NFS Heat 0.5 km voxel trees), none saves a runtime cache ([source](../../sources/research-open-topics.md#per-cell-gi-persistence)). idTech 8 stores nothing on disk and calls out iteration speed, which argues against a bake requirement for MMO streaming.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [13] Sousa, idTech 8 GI | 2025, SIGGRAPH Advances | full | **Should** | Shipped cascaded probes plus hash cache, per-frame ray and entry budgets |
| [17] Majercik et al., DDGI | 2019, JCGT 8(2) | full (reused) | **Should** | Visibility-aware interpolant; O(1) query useful for fog and transparents; paper only, no licence issue |
| [18] Majercik et al., Scaling DDGI for Production | 2021, JCGT 10(2) | full (reused) | **Should** | Camera-tracking cascades, relocation, sleeping probes; admits no ray budget |
| [19] Boissé et al., GI-1.0 | 2023, AMD tech report (arXiv 2310.19855) | full (reused) | **Can** | Closest open (MIT Capsaicin) hash-cache GI; feedback-only bounce limit |
| [20] Wright, Radiance Caching (Lumen final gather) | 2021, SIGGRAPH Advances | full (reused) | **Can** | Best-documented screen gather; world cache is camera-centred clipmap |
| [21] Halen et al., GIBS surfels | 2021, SIGGRAPH | full (notes, reused) | **Revisit** | Trigger: thin-wall leaks that probes cannot fix; surfel pool complexity |
| [22] Tatzgern et al., On-surface caches | 2024, PACMCGIT | full (reused) | **Revisit** | Quality strong; UV islands and cluster LOD conflict |
| [23] Stefanov, GI in The Division; Gilabert and Stefanov, Far Cry 3 | 2016 / 2012, GDC | full (reused) | **Can** | Baked per-sector payload pattern for per-cell persistence; older but only worked example |
| [24] Müller et al., Neural Radiance Caching | 2021, ACM TOG | full (reused) | **Ignore** | Fused MLP not Vulkan-portable; NVIDIA library proprietary |
| [25] Godot SDFGI docs | docs | full (reused) | **Ignore** | No dynamic occluders or emissives; software path only |

## GI: radiance cascades  (Serves: W20.0, W20.5, Q20.2)

- Sannikov (draft, 2023, CC BY-ND): cascade merging costs under twice cascade 0 for 2^N times the rays; world-space 3D cascade 0 "practically equivalent to voxelising the entire scene", a "dealbreaker" for large scenes; the screen-space variant (Path of Exile 2) ran about 3 ms on a GTX 1050 but misses off-screen light and hidden occluders; hardware-traced world intervals cost an order of magnitude more than screen marching ([source](../../sources/research-siggraph-2019-2023.md#radiance-cascades-sannikov)).
- Split Radiance Cascades (arXiv 2607.20384, Jul 2026, v2 Oct 2026, not peer reviewed): sparse hash per cascade, ray splitting, 4 cascades and 32 base directions; 8.6 ms Sponza and 11.5 ms San Miguel on an RTX 3080 Laptop (unoptimised, fp32, tracing 1.3 and 4.5 ms of that); no moving objects; no memory per km² reported; no code seen. Holographic RC is 2D only ([source](../../sources/research-open-topics.md#cascades-follow-ups)).
- Note the cascade idea already appears in shipped form as camera-centred nested volumes (idTech 8 6 cascades, DDGI 2021 multi-volume, Godot SDFGI); what is new in RC is the angular/spatial trade rule, not nesting.
- No independent implementation and no peer-reviewed 3D world-space result was found.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [26] Sannikov, Radiance Cascades | 2023, GitHub draft | full (reused) | **Can** | Screen-space cascades as a cheap near-field tier; penumbra rule sizes probe spacing |
| [27] Freeman, Sannikov, Pitt-Francis, Split RC | 2026, arXiv | full (reused) | **Revisit** | Trigger: independent implementation or memory and moving-object results |
| [28] Freeman, Sannikov, Margel, Holographic RC | 2025, arXiv | abstract (reused) | **Ignore** | 2D only; 3D blow-up per Split RC |

## GI: ReSTIR and ray-traced tiers  (Serves: W20.0, Q20.3)

- ReSTIR GI: 9.3x to 166x MSE gain at 1 spp; path tracing 8.0 ms vs ReSTIR GI 8.9 ms on an RTX 3090; at 1920x1050 on an RTX 3080 initial sampling 3.2 ms plus reuse 4.6 ms ([source](../../sources/research-open-topics.md#restir-and-path-traced-caches)). That is a full path-tracing-class budget, above a 16.6 ms frame with VSM and everything else, and idTech 8 explicitly chose against dense ray counts on RT-capable low spec.
- Hash-cache patterns (SHaRC, GI-1.0, idTech 8 world cache) give most of the benefit at a third of the cost; SHaRC code is proprietary (NVIDIA RTX SDKs licence), pattern only.
- Light sampling at hit points: two-level light BVH (Moreau 2019, under 1 ms for thousands of moving lights, abstract) is the default per the existing report; RTXDI excluded (proprietary).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [29] Ouyang et al., ReSTIR GI | 2021, HPG/CGF | abstract (reused) | **Revisit** | Trigger: Q20.3 asks for a ray-traced GI tier |
| [30] Lin et al., Generalized RIS / ReSTIR PT | 2022, SIGGRAPH | abstract (reused) | **Ignore** | Path-tracing tier, outside baseline budget |
| [31] Moreau, Pharr, Clarberg, Dynamic Many-Light Sampling | 2019, HPG | abstract (reused) | **Can** | Cheap light BVH for GI and reflection hits |
| [32] NVIDIA SHaRC, RTXGI, RTXDI | 2025, repos | licence read (reused) | **Ignore** | Proprietary; read papers instead |

## Leaks, transparents and fog  (Serves: W20.1)

- DDGI visibility (backface test, Chebyshev depth, normal and self-shadow bias, relocation) is the default fix; authored convex interior volumes (Treyarch 2016, Division 2016) are the reliable fallback at artist cost ([source](../../sources/research-open-topics.md#probe-leak-mitigation)). GI-1.0 hash descriptors and idTech 8's visibility-first sampling are the other shipped answers.
- Transparents and fog: world probes sample at any point, so froxels (idTech 8 builds a transparents froxel irradiance volume, fed into volumetric fog) and forward pixels can read the same layer; Lumen needs a separate volumetric gather at about 1/8 the opaque cost ([source](../../sources/research-open-topics.md#gi-transparents-fog)).
- Local-light culling (open decision): idTech 8 uses a world-space cascaded light grid (16³ x 8 cascades, about 0.2 ms on consoles, 0.1 ms PC), a non-view-dependent variant of cluster binning with more overdraw at distance; the screen-space alternatives (Olsson, Persson, Drobot Z-binning) are in the [reused report](../../sources/research-open-topics.md#local-light-culling).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [13] idTech 8 (cascaded light grid, froxel irradiance) | 2025, SIGGRAPH | full | **Can** | World-space light grid is an alternative to view-space binning; one more option for the culling spike |
| [33] Hooker, Treyarch GI volumes; Stefanov 2016 (reused) | 2016, SIGGRAPH / GDC | full | **Can** | Authored interior volumes as optional leak fix |
| [34] Drobot, Improved Culling for Tiled and Clustered (reused) | 2017, SIGGRAPH Advances | full | **Should** | Z-binning suited to a visibility-buffer resolve (S15 owns it) |

## Tension with rulings

- Topic page and Q20.1 default say "global SDF as the scene representation"; evidence (Lumen on kitbash content, Godot SDFGI limits, idTech 8 with hardware RT as a visibility tool) says ray query on a coarse BLAS is the shipped default on RT-required hardware, with the SDF as far-field fallback. W20.0 owns this; the ruling (Q12.2 ray query required) already points the same way, so no flip is proposed.
- Q19.1 (VSM required) is consistent with the evidence; the one friction is that Epic ties VSM efficiency to Nanite-class casters, which makes S18 multi-view cluster rendering a hard dependency for W19.3 rather than "helps, not required" in the work page. Record for W19.1.
- S20 "done when" (streamed cell carries its probe data) conflicts with the evidence that nothing shipped saves runtime caches; see [per-cell GI persistence](../../sources/research-open-topics.md#per-cell-gi-persistence). Already flagged there (QSG.10).

## Gaps

- No timings exist in Epic's VSM or MegaLights docs; page-pool memory per 1 km² of sun shadow at 1440p must be measured in W19.3.
- idTech 8 per-pass cells are garbled in extraction; a repeat on the slide images is needed before quoting per-pass costs. The Assassin's Creed Shadows 2025 talk (probe volume with multi-bounce, 10x10 radiance and 5x5 irradiance cache octahedral maps, per search summary) and the Bend slides and code were not opened (`listed`); the AC Shadows PDF exceeded the fetch size limit.
- No RTX 4070 or RDNA3 measurement exists for any GI candidate; every number above is on other hardware (consoles, 2080 Ti, 3080, 6900 XT). A common spike scene is needed.
- Moving emissive or small bright lights ghost in DDGI (2021 §8.1); idTech 8 behaviour for them was not extracted.
- NRC, Split RC and CLAS are 2021 to 2026 and may move; recheck before W20.1.

## Sources

1. Epic Games. Virtual Shadow Maps (UE 5.9 documentation). https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine (documentation)
2. Karis, Stubbe, Wihlidal. A Deep Dive into Nanite Virtualized Geometry. SIGGRAPH 2021. See [source entry](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive).
3. Aldridge (Bend Studio). Inside Bend: Screen Space Shadows. https://www.bendstudio.com/blog/inside-bend-screen-space-shadows/ (code: downloadable, licence not stated on page)
4. Dimitrov. Cascaded Shadow Maps. NVIDIA white paper, 2007 (listed in [rendering](../../sources/research-rendering.md)).
5. Peters. BRDF Importance Sampling for Polygonal Lights. ACM TOG 40(4), 2021. https://doi.org/10.1145/3450626.3459672
6. Heitz, Hill, McGuire. Combining Analytic Direct Illumination and Stochastic Shadows. I3D 2018. https://research.nvidia.com/publication/2018-05_combining-analytic-direct-illumination-and-stochastic-shadows
7. Heitz, Dupuy, Hill, Neubelt. Real-Time Polygonal-Light Shading with Linearly Transformed Cosines. SIGGRAPH 2016. https://eheitzresearch.wordpress.com/415-2/ (ltc_code: BSD-style)
8. Schied et al. Spatiotemporal Variance-Guided Filtering. HPG 2017. https://research.nvidia.com/publication/2017-07_spatiotemporal-variance-guided-filtering-real-time-reconstruction-path-traced
9. NVIDIA. NRD v4.18.1. https://github.com/NVIDIA-RTX/NRD (NVIDIA RTX SDKs License, proprietary)
10. AMD. FidelityFX Denoiser 1.3, SDK v1.1.4 docs. https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/blob/v1.1.4/docs/techniques/denoiser.md (SDK v1.1.4 MIT)
11. Epic Games. MegaLights (documentation). https://dev.epicgames.com/documentation/en-us/unreal-engine/megalights-in-unreal-engine
12. Bitterli et al. Spatiotemporal reservoir resampling (ReSTIR). SIGGRAPH 2020. https://benedikt-bitterli.me/restir/
13. Sousa. Fast as Hell: idTech 8 Global Illumination. SIGGRAPH 2025 Advances in Real-Time Rendering. https://advances.realtimerendering.com/s2025/content/SOUSA_SIGGRAPH_2025_Final.pdf (slides)
14. Wright, Narkowicz, Kelly. Lumen: Real-time GI in Unreal Engine 5. SIGGRAPH 2022 Advances. https://advances.realtimerendering.com/s2022/SIGGRAPH2022-Advances-Lumen-Wright%20et%20al.pdf
15. Khronos/NVIDIA VK_NV_cluster_acceleration_structure proposal; Patel (Microsoft), CLAS/PTLAS preview, 2026-10-28. https://devblogs.microsoft.com/directx/clas-ptlas-preview/
16. Epic Games. Working with Nanite-Enabled Content (ray tracing notes). See [cluster ray tracing](../../sources/research-open-topics.md#cluster-ray-tracing).
17. Majercik et al. Dynamic Diffuse Global Illumination with Ray-Traced Irradiance Fields. JCGT 8(2), 2019. https://jcgt.org/published/0008/02/01/paper-lowres.pdf
18. Majercik, Marrs, Spjut, McGuire. Scaling Probe-Based Real-Time Dynamic GI for Production. JCGT 10(2), 2021. https://jcgt.org/published/0010/02/01/paper-lowres.pdf
19. Boissé et al. GI-1.0. AMD, arXiv 2310.19855, 2023. https://arxiv.org/abs/2310.19855 (Capsaicin, MIT)
20. Wright. Radiance Caching for Real-time GI. SIGGRAPH 2021 Advances. See [source entry](../../sources/research-siggraph-2019-2023.md#lumen-radiance-caching-2021).
21. Halen, Hayward, Brinck, Bei. Global Illumination based on Surfels. SIGGRAPH 2021. See [source entry](../../sources/research-siggraph-2019-2023.md#gibs-surfels-2021).
22. Tatzgern et al. Radiance Caching with On-Surface Caches. PACMCGIT 7(3), 2024. https://doi.org/10.1145/3675382
23. Stefanov. Global Illumination in Tom Clancy's The Division. GDC 2016; Gilabert, Stefanov. Deferred Radiance Transfer Volumes. GDC 2012. See [per-cell persistence](../../sources/research-open-topics.md#per-cell-gi-persistence).
24. Müller, Rousselle, Novák, Keller. Real-time Neural Radiance Caching. ACM TOG 40(4), 2021. https://arxiv.org/pdf/2106.12372
25. Godot docs, SDFGI. https://docs.godotengine.org/en/stable/tutorials/3d/global_illumination/using_sdfgi.html (MIT)
26. Sannikov. Radiance Cascades [WIP]. 2023. https://github.com/Raikiri/RadianceCascadesPaper (CC BY-ND 3.0)
27. Freeman, Sannikov, Pitt-Francis. Split Radiance Cascades. arXiv 2607.20384, 2026. https://arxiv.org/pdf/2607.20384
28. Freeman, Sannikov, Margel. Holographic Radiance Cascades. arXiv 2505.02041, 2025. https://arxiv.org/pdf/2505.02041
29. Ouyang et al. ReSTIR GI. CGF 40(8), HPG 2021. DOI 10.1111/cgf.14378
30. Lin et al. Generalized Resampled Importance Sampling. ACM TOG, SIGGRAPH 2022. https://research.nvidia.com/publication/2022-07_generalized-resampled-importance-sampling-foundations-restir
31. Moreau, Pharr, Clarberg. Dynamic Many-Light Sampling for Real-Time Ray Tracing. HPG 2019. https://research.nvidia.com/publication/2019-07_dynamic-many-light-sampling-real-time-ray-tracing
32. NVIDIA SHaRC, RTXGI, RTXDI repositories (NVIDIA RTX SDKs License, proprietary).
33. Hooker. Volumetric Global Illumination at Treyarch. SIGGRAPH 2016 Advances. https://www.activision.com/cdn/research/Volumetric_Global_Illumination_at_Treyarch.pdf
34. Drobot. Improved Culling for Tiled and Clustered Rendering. SIGGRAPH 2017 Advances. https://advances.realtimerendering.com/s2017/2017_Sig_Improved_Culling_final.pdf
