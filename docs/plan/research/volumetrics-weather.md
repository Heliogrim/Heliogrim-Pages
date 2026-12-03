# Research: Volumetric Sky, Clouds, Fog and Weather

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/volumetrics-weather.md) and [work packages](../work/volumetrics-weather.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W21.0 (cloud spike), W21.1 (sky, froxel, cloud design), W32.1 (weather design), and the execute chunks W21.2 to W21.4, W32.2, W32.3 only as background. Open questions: Q21.1 (froxel range), Q21.2 (cloud technique, ruled: spike decides, density-source seam, VDB import later, no in-editor sculpting), Q32.1 (weather regions, open, default authored volumes on a tile grid), Q32.2 (weather authority, open, default replication-ready structure with a local driver).

Reused, not refetched: Hillaire 2020 / 2016, Schneider 2015, Nubis3 2023, Wronski 2014, RDR2 2019 and the froxel-range recommendation are already read in [open topics](../sources/research-open-topics.md#sky-atmosphere) and [SIGGRAPH 2019 to 2023](../sources/research-siggraph-2019-2023.md#rdr2-atmosphere); evidence levels below follow those pages. Evidence for the weather half (S32) is thin in the literature: shipped talks are mostly wind and rain-occlusion tricks, nothing on replicated weather.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Sky and atmosphere | Hillaire 2020 LUTs + aerial-perspective volume | Bruneton 2008 precomputed | Raymarch mode for space views | Fixed skybox |
| Froxel fog | Short froxel range (about 150 to 200 m), exponential slices, handoff to aerial perspective | RDR2 far raymarch as high tier; 2 km froxels as spike arm only | Lumen-style froxel GI gather | 2 km froxels as default |
| Clouds, procedural | Horizon-style raymarch, quarter-res + reprojection; Wrenninge octaves | Frostbite single-slab | Wave noise for cloud detail | Full-res trace |
| Clouds, voxel / authored | Density-source seam (ruling) | Nubis3-style voxel grid | Gabor Fields; NanoVDB import (ruled: later) | In-editor sculpting (ruled) |
| Cloud shadows | Projected transmittance map | Feed same map to GI | | |
| Wind | Scalar state + noise + local vorticles, shared CPU/GPU function | Texture field cascade | Fluid-solved wind | Wind that routes around terrain |
| Precipitation and wetness | Top-down occlusion depth map, camera-local particles | Designer "dry" boxes | Drainage-flow puddles (needs S33 bake) | Per-particle ray collision |
| Weather state and regions | Small deterministic state, derive everything client-side | Region map as texture or volumes | Replication format (after S56) | Server-side fluid weather |

## Sky and atmosphere  (Serves: W21.1, W21.2)

- Hillaire 2020 replaces Bruneton's 4D LUT with small 2D/3D LUTs: 256x64 transmittance, 32x32 multiple scattering, 200x100 sky-view, 32^3 aerial perspective over 32 km. Measured 0.31 ms at 720p on a GTX 1080 (non-transferable to RDNA3/Ada, but the passes are tiny and fixed-size).
- Parameters can change per frame (time of day, atmosphere density), which is why it beats precomputed Bruneton for dynamic weather. Bruneton only wins when parameters never change and exact earth shadow matters (space views).
- The author's MIT-licensed D3D11 demo with a path-traced reference doubles as a LUT golden source.
- Epic ships the same technique as Sky Atmosphere with an exponential height fog layer on top; confirms the production pairing of atmosphere + analytic height fog + volumetric fog.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Hillaire, scalable sky and atmosphere | 2020, EGSR / CGF 39(4) | full (via [existing](../sources/research-open-topics.md#sky-atmosphere)) | **Should** | LUTs + aerial perspective, cheap, dynamic, MIT reference code |
| [2] Hillaire, Frostbite sky/atmosphere/cloud | 2016, SIGGRAPH PBS course | full (existing) | **Can** | Earlier unified framework; its cloud and froxel parts matter more than its sky |
| [3] Bruneton, Neyret, precomputed scattering | 2008, EGSR / CGF 27(4) | listed | **Can** | Only for fixed-parameter or space-view cases |
| [4] Epic, Sky Atmosphere / Exponential Height Fog docs | UE docs | abstract | **Can** | Shows the shipped layering of height fog under volumetric fog; no numbers |

## Froxel fog  (Serves: W21.1, W21.3, Q21.1)

- Frustum-aligned 3D texture, exponential depth, light and media injection, front-to-back integration, temporal reprojection. AC4: 160x90x64 or x128, range 50 to 128 m by art direction, about 1.1 ms total (console 2014, non-transferable).
- RDR2: froxels to 160 m, half-resolution raymarch beyond because froxels undersample and stay unstable at distance; filters media and shadow inputs over time but not the integrated light; roughly 2.6 ms across seven passes on base PS4.
- All shipped sources keep froxels short and hand distance to the aerial-perspective volume and height fog. The plan's 2 km far plane has no shipped source. See the existing recommendation in [froxel range](../sources/research-open-topics.md#froxel-range). The owner ruling keeps 2 km as default; W21.0 measures both.
- Froxel volume doubles as the lighting volume for particles, transparents and underwater; it can sample the GI probe layer directly ([GI for transparents and fog](../sources/research-open-topics.md#gi-transparents-fog)).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [5] Wronski, volumetric fog (AC4) | 2014, SIGGRAPH Advances | listed (slides are images; numbers via [existing](../sources/research-open-topics.md#froxel-slice-sharing)) | **Should** | Origin of the froxel method, exponential slices |
| [6] Bauer, atmospheric world of RDR2 | 2019, SIGGRAPH Advances | full (existing) | **Should** | Closest shipped match: near froxels + far raymarch + temporal policy |
| [7] Hillaire, volumetric fog tiles aligned to light tiles (Frostbite) | 2015, SIGGRAPH Advances | listed (via existing) | **Can** | Slice and tile sharing with local-light culling (QSG.7/15) |
| [8] Lumen volumetric final gather | 2022, SIGGRAPH Advances | full (existing) | **Revisit** | Only if volume probes are dropped |

## Clouds  (Serves: W21.0, W21.1, W21.4, Q21.2)

- Procedural arm: Horizon 2015 raymarch of Perlin-Worley (128^3 base, 32^3 detail, 128^2 curl), weather map for coverage/type/precipitation. Full trace about 20 ms; quarter-res update (1 of 16 pixels per 4x4 block) with reprojection about 10x faster, shipped under 2 ms on PS4. Frostbite 2016 reports 0.91 ms at 720p on Xbox One, with Wrenninge-style octave multiple scattering.
- Voxel arm: Nubis3 (2023) authored 128^3 4-channel volumes over 4 km, 4.19 MB, compressed SDF raymarch 2.2 to 4 ms (4 ms at 960x540 30 Hz; 2.1 ms near-cloud at 480x270); light volume amortised over 8 frames cuts render time 40%. Dense grid sampling was 30+ ms before the up-rez scheme.
- Nubis Evolved (2022) targets flying through clouds and fast-rotating superstorms at 1080p without temporal upscaling, with internal lightning flashes at near-zero cost. The landing page gives no ms figure; the slides were not read.
- UE's Volumetric Cloud is material-driven (layer altitude, height, volume material with phase/multiscatter inputs) and can read Sparse Volume Textures: shipped evidence that both procedural and authored density can sit behind one raymarcher, matching the ruled density-source seam.
- Wave noise (TOG 2025) fills a 256^3 3D texture in 2.6 ms vs 5.6 ms fractal Perlin and 15.15 ms Worley (RTX 3090, OpenGL compute). Offline/bake-time gain only unless noise is evaluated per sample; spike candidate.
- Gabor Fields (SIGGRAPH 2026) stores authored clouds in 1 to 2 MB with built-in LOD but traces slower than voxel grids ([existing entry](../sources/research-siggraph-2026.md#p3811369)).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [9] Schneider, Horizon Zero Dawn cloudscapes | 2015, SIGGRAPH Advances | full (existing) | **Should** | Cheapest shipped weather-driven clouds; likely W21.0 winner for procedural |
| [10] Schneider, Nubis3 | 2023, SIGGRAPH Advances | full (existing) | **Can** | Voxel-authored arm of the spike; 2 to 4 ms bar |
| [11] Schneider, Nubis Evolved | 2022, SIGGRAPH Advances | abstract ([page](https://www.guerrilla-games.com/read/nubis-evolved)) | **Revisit** | Relevant if flying through clouds is a feature; read slides then |
| [12] Wrenninge, Kulla, Lundqvist, Oz volumetric | 2013, SIGGRAPH Talks | listed (via Frostbite) | **Should** | Octave multiple-scattering approximation, cited by Hillaire 2016 |
| [13] Guehl et al., Multi-Dimensional Procedural Wave Noise | 2025, TOG 44(4) | full (existing) | **Revisit** | Trigger: W21.0 profile shows noise sampling dominates |
| [14] Gabor Fields | 2026, SIGGRAPH | abstract (existing) | **Revisit** | Compact authored clouds but slower trace |
| [15] Epic, Volumetric Cloud component | UE docs | abstract | **Can** | Shows material-driven cloud layer and SVT density path |

## Authored volumes: VDB import  (Serves: Q21.2 later chunk; ruled)

- NanoVDB is a pointer-free, single-block linearisation of OpenVDB, usable on GPU and CPU. FAQ lists Vulkan and GLSL among tested targets; CUDA is optional. Topology is static, voxel values mutable; extra per-node min/max metadata aids ray traversal.
- OpenVDB and NanoVDB are Apache-2.0 (LICENSE checked), which satisfies the permissive-licence rule. The FAQ describes no conversion workflow; conversion from OpenVDB is a separate tool (not verified here).
- Per ruling, import only; no in-editor sculpting. A baked dense or compressed 3D texture (Nubis style) is the likely runtime form; NanoVDB on the GPU is an alternative with irregular access cost unmeasured.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [16] NanoVDB FAQ, OpenVDB docs | docs v14 | full (FAQ) | **Can** | Import path for DCC volumes; Vulkan/GLSL supported, Apache-2.0 |
| [17] OpenVDB repository LICENSE | ASWF | full | **Should** (as licence fact) | Apache-2.0, vendorable |

## Wind  (Serves: W32.1, W32.2)

- Ghost of Tsushima (GDC 2021, Rockenbeck): no fluid simulation. A single authored or goal-directed vector, strength varied with time-varying Perlin noise, plus "vorticles" (small spheres of wind, position/orientation/radius/vector) summed by brute force over a small world-wide array, working to hundreds. Driven grass, cloth and particles with a small slice of PS4 compute. Determinism not discussed; wind does not route around terrain (particles use a height-map lookahead hack).
- This matches the plan's "pure function of position, time, state" shape: noise + analytic gusts are trivially evaluable on CPU and GPU. Cross-platform float agreement of the noise function is the real risk (see Gaps).
- RDR2 uses wind velocity as the motion vector for temporal volume filtering, a free consumer of the same field.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [18] Rockenbeck, Blowing from the West (Ghost of Tsushima) | 2021, GDC | abstract (via [write-up](https://www.gamedeveloper.com/design/using-vorticles-to-simulate-wind-in-i-ghost-of-tsushima-i-); GDC Vault page not opened) | **Should** | Shipped, cheap, state-driven; matches the pure-function design |
| [6] RDR2 (above) | 2019 | full | **Can** | Wind as temporal motion vector |

## Precipitation and wetness  (Serves: W32.3)

- Top-down depth map along the rain direction: emit splashes at the geometry hit, and test sheltering. Tatarchuk 2006 is the origin (and puddle depth masks); Square Enix 2016 reports the same approach plus a known flaw (characters dry instantly under a roof) fixed with designer-placed "non wet" boxes and smooth wetness decay; DONTNOD reports the same.
- Both modern-ish reports are pre-2018 and secondhand snippets (not opened): treat as pointers, mechanism is simple and well-established. The plan's layer/cave bounding (S29) is the Heliogrim-specific part with no source.
- Wetness material parameters: Lagarde 2012 blog series is the classic; unopened.
- Drainage-area from the erosion bake can serve as a puddle/flow map ([amplification](../sources/research-siggraph-2019-2023.md#p3658200)); depends on S33.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [19] Tatarchuk, artist-directable rain | 2006, SIGGRAPH Advances ch.3 | listed (search snippet only) | **Can** | Classic occlusion map + puddle masks; old but mechanism unchanged; modern successor not found |
| [20] Square Enix tech library, 2016 deck | 2016, in-house | listed (snippet only) | **Can** | Open-world case: top-down depth, dry boxes, wetness decay |
| [21] Terrain Amplification (erosion drainage) | 2024, TOG 43(4) | full (existing) | **Revisit** | Flow map for puddles once S33 bake exists |

## Weather state, regions, replication  (Serves: W32.1, Q32.1, Q32.2)

- No peer-reviewed or conference source was found on replicated deterministic weather for MMOs. The nearest evidence is structural: RDR2's data model is map-based (weather maps driving volumes) and Horizon's weather map drives cloud coverage/type/precipitation; both are state-to-render derivations, supporting the plan's "client derives everything from `{seed, state, transition, region}`".
- Q32.1 (tiles vs authored volumes): no source decides it. UE local fog volumes and RDR2 fog volumes show authored local volumes are the shipped way to express local media; region-per-tile is a cheaper lookup. Evidence is indirect.
- Q32.2: nothing in the literature; the default (replication-ready structure, local driver until S56) is consistent with the small-state design and costs nothing to keep open.

## Tension with rulings

- Q21.1 ruling keeps the 2 km froxel far plane; all shipped evidence found (RDR2 160 m, AC4 50 to 128 m, Hillaire/Unreal handoff to aerial perspective) points to a short froxel range. Ruling not flipped; W21.0 measures both arms, existing recommendation in [froxel range](../sources/research-open-topics.md#froxel-range).
- No evidence conflicts with the cloud ruling (density-source seam, VDB later, no sculpting); UE's SVT-backed cloud supports it.

## Gaps

- Hillaire 2020 and Nubis3 numbers are PS4/GTX 1080 era; nothing measured on RDNA3/Ada. W21.0 must measure on the baseline RTX 4070.
- Nubis Evolved slides, Ghost of Tsushima GDC Vault talk, Tatarchuk 2006 and Square Enix 2016 were not opened (listed/abstract only); open the PDFs before any is cited as a Should.
- CPU/GPU agreement of noise-based wind within tolerance (done-when at 1,000 points): no source; needs a spike (bit-exact hash/integer noise vs float Perlin).
- Replicated weather, cave/layer-bounded media and cloud shadows onto ocean: no source found. Hädrich 2020 (cloud simulation, listed only) is a possible later look for authored storm content, not runtime.
- NanoVDB conversion tooling and GPU cost of irregular traversal vs a baked 3D texture unverified.

## Sources

1. Hillaire. A Scalable and Production Ready Sky and Atmosphere Rendering Technique. EGSR / CGF 39(4), 2020. https://sebh.github.io/publications/egsr2020.pdf (code MIT: https://github.com/sebh/UnrealEngineSkyAtmosphere)
2. Hillaire. Physically Based Sky, Atmosphere and Cloud Rendering in Frostbite. SIGGRAPH 2016 PBS course. https://media.contentapi.ea.com/content/dam/eacom/frostbite/files/s2016-pbs-frostbite-sky-clouds-new.pdf
3. Bruneton, Neyret. Precomputed Atmospheric Scattering. CGF 27(4), EGSR 2008.
4. Epic Games. Exponential Height Fog in Unreal Engine (docs). https://dev.epicgames.com/documentation/unreal-engine/exponential-height-fog-in-unreal-engine
5. Wronski. Volumetric Fog: Unified Compute Shader Based Solution to Atmospheric Scattering. SIGGRAPH 2014 Advances. https://advances.realtimerendering.com/s2014/wronski/bwronski_volumetric_fog_siggraph2014.pdf
6. Bauer. Creating the Atmospheric World of Red Dead Redemption 2. SIGGRAPH 2019 Advances.
7. Hillaire. Physically Based and Unified Volumetric Rendering in Frostbite. SIGGRAPH 2015 Advances.
8. Epic Games. Lumen: Real-time Global Illumination in Unreal Engine 5. SIGGRAPH 2022 Advances.
9. Schneider, Vos. The Real-time Volumetric Cloudscapes of Horizon: Zero Dawn. SIGGRAPH 2015 Advances. https://advances.realtimerendering.com/s2015/index.html
10. Schneider. Nubis^3. SIGGRAPH 2023 Advances. https://advances.realtimerendering.com/s2023/index.html
11. Schneider. Nubis, Evolved. SIGGRAPH 2022 Advances. https://www.guerrilla-games.com/read/nubis-evolved (slides: https://d3d3g8mu99pzk9.cloudfront.net/AndrewSchneider/NubisEvolved/NubisEvolved-NoVideos.pdf)
12. Wrenninge, Kulla, Lundqvist. Oz: The Great and Volumetric. SIGGRAPH 2013 Talks.
13. Guehl et al. Multi-Dimensional Procedural Wave Noise. ACM TOG 44(4), 2025. https://doi.org/10.1145/3730928
14. Gabor Fields. SIGGRAPH 2026. https://doi.org/10.1145/3811369
15. Epic Games. Volumetric Cloud Component in Unreal Engine (docs). https://dev.epicgames.com/documentation/en-us/unreal-engine/volumetric-cloud-component-in-unreal-engine
16. NanoVDB FAQ, OpenVDB documentation. https://www.openvdb.org/documentation/doxygen/NanoVDB_FAQ.html (Apache-2.0)
17. OpenVDB LICENSE, Academy Software Foundation. https://github.com/AcademySoftwareFoundation/openvdb/blob/master/LICENSE (Apache-2.0)
18. Rockenbeck. Blowing from the West: Simulating Wind in Ghost of Tsushima. GDC 2021. https://gdcvault.com/play/1027124/Blowing-from-the-West-Simulating
19. Tatarchuk. Artist-Directable Real-Time Rain Rendering in City Environments. SIGGRAPH 2006 Advances ch.3. https://advances.realtimerendering.com/s2006/Chapter3-Artist-Directable_Real-Time_Rain_Rendering_in_City_Environments.pdf
20. Square Enix. Tech library slides (rain and wetness), 2016. https://www.jp.square-enix.com/tech/library/pdf/s16_final.pdf
21. Galin et al. Terrain Amplification using Multi-scale Erosion. ACM TOG 43(4), 2024. https://doi.org/10.1145/3658200
