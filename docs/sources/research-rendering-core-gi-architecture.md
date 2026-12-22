# Research: rendering core, GI system architecture (W20.0 evidence base)

**Status**: research report, 2026-12-09, not a decision. Area `gi-architecture`. Serves W20.0, Q20.1, Q20.2, Q20.3. Probe placement, storage bases, leaking and guiding belong to a second agent; here they appear only where they decide architecture.

Evidence levels: `full` = read this session (PDF text or official page), `abstract` = summary or abstract only, `listed` = known to exist, not read. Items marked "existing page" were read in the 2026-11-23/12-01 pass and are cited, not re-derived: [GI research verdicts](../topics/shadows-gi/research.md), [GI web sources](research-open-topics.md#global-illumination), [2019-2023 GI section](research-siggraph-2019-2023.md#global-illumination-and-lighting).

## Questions asked

1. What does each shipped system do for first bounce, further bounces and far field; correct the owner's attributions.
2. How does each get multi-bounce, and how does that cache fail.
3. What do hit points trace against and how are they lit with virtualised geometry plus required ray query; how is TLAS size bounded in open worlds (Q20.1, Q20.3).
4. What is actually shown for radiance cascades in 3D; is the owner's "constant size per cascade" summary right.
5. Which published system is closest to the owner's proposal (screen-placed probes on visible surfaces, world cache for off-screen/far, flat-surface skipping); is depth peeling used.
6. Published GPU costs near RTX 4070 at 1440p.
7. Patents and licences.

## Findings

### Q1. Per-system description, and the owner's attributions

**Owner attributions, corrected.**

- "Frostbite uses surfels": correct, and now shipped. GIBS (Global Illumination Based on Surfels) is Frostbite plus EA SEED; it shipped in College Football 25 (July 2024); Skate is in production ([Apers 2024](https://advances.realtimerendering.com/s2024/content/EA-GIBS2/Apers_Advances-s2024_Shipping-Dynamic-GI.pdf), full). Frostbite also keeps Flux (baked), Enlighten and GiGrid as other GI options per game. Note: GIBS is not surfels alone. Since 2021 it also has a clipmap probe volume (for transparents and non-deferred draws), and in 2024 the probes became DDGI-like octahedral probes that also serve as surfel ray fallback and coverage fallback.
- "Lumen uses screen probes": correct for the opaque first bounce only. Lumen is three layers: screen probes (first bounce), a world radiance cache of sparse probes in camera clipmaps (distant lighting, also used by screen probe rays), and the surface cache of cards (what a ray hit is shaded from, and where bounces 2+ live) ([Wright 2021](research-siggraph-2019-2023.md#lumen-radiance-caching-2021) existing page; [Wright, Narkowicz, Kelly 2022](https://advances.realtimerendering.com/s2022/SIGGRAPH2022-Advances-Lumen-Wright%20et%20al.pdf), full this session).
- "Unity uses scene probes adjusted so they do not get stuck in walls": correct, but it is a baked system. Adaptive Probe Volumes (APV) are baked light probes placed automatically in 4x4x4 bricks (64 probes per brick) with spacing 1, 3, 9 or 27 m by geometry density; "Virtual Offset" moves a probe's capture point out of colliders, "Dilation" fills probes that stay invalid from valid neighbours, probes whose rays hit backfaces are marked invalid; runtime leak reduction uses normal/view bias, up to 4 rendering-layer masks, and Probe Adjustment Volumes; sky occlusion lets the baked probes follow sky changes at runtime; Lighting Scenarios blend baked sets; streaming exists ([Unity 6 APV concept](https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting/probevolumes/concept), [validity](https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting/probevolumes/fixissues/light-probe-validity), [light leaks](https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting/probevolumes/fixissues/troubleshoot-light-leaks); all full as official docs). Unity ships no runtime-traced dynamic GI in this path. Unity's screen-space GI and HDRP RTGI were not read (`listed`).
- "Is there anything in Godot?": yes, three, none ray-traced. VoxelGI (baked voxels), SDFGI (shipping, runtime, camera-following SDF cascades with probes; no dynamic occluders or emissives, convergence about 25 frames; [docs](research-open-topics.md#surfels-sdfgi-studio) existing page), and HDDAGI. HDDAGI is not shipped: reduz's PR #86267 (replaces SDFGI's jump-flood SDF with HDDA voxel traversal, local cascade updates, no scrolling; 0.93 ms against SDFGI 2.43 ms on a GTX 1650; only static objects contribute, dynamic objects only receive; no screen-space pass in the PR) was marked draft on 2024-12-12, locked, and moved to milestone 4.x; a 2026 revival PR #119869 exists and its dynamic-object item is unticked ([PR #86267](https://github.com/godotengine/godot/pull/86267) full for the visible part of a long thread; the 2026 PR status is from a search summary only, `abstract`). Treat Godot as: SDFGI is the shipped runtime GI, HDDAGI is a proposal.

**Lumen (UE 5.x).** All from the 2021 and 2022 decks unless stated.

- First bounce: screen probes on the G-buffer, every 16 px, refined to 8 and 4 px where interpolation fails; 8x8 octahedral radiance + hit distance; rays importance-sampled from BRDF times previous-frame probe radiance; probe-space filtering; SH3 integration plus screen-space bent normal (existing page, 2021 deck).
- Ray order: screen trace first, then SDF (software) or BVH (hardware), then radiance cache for the far part of the ray ([UE docs](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine), full: "screen traces first, then a more reliable method").
- Hit shading: not full material evaluation. A ray hit samples the surface cache (cards: axis-aligned captures of albedo, normal, emissive, depth per mesh, generated at import; 12 per mesh by default; virtual atlas with GPU-feedback residency; BC compressed; direct light + indirect light re-lit on a fixed per-frame page budget). Missing coverage loses energy rather than leaking (2022 deck; UE docs).
- Further bounces: surface-space "final gather" for the cards, 4x4 hemispherical probe per 4x4 texel tile, 4-frame temporal jitter and accumulation; direct light of the current frame plus indirect of the previous frame, so bounces 3+ are feedback-based; below 1/16 of Lumen's budget (2022 deck, "N+2 bounces through feedback").
- Hit lighting (hardware only): optional mode that re-traces after sorting and evaluates materials and lights at the hit; exposed for reflections only; on The Matrix Awakens (PS5, 1080p) it was too slow with the demo's materials (dozens of virtual-texture fetches), and gave little visual benefit because sky light dominated; the UE docs list it as "Hit Lighting for Reflections" ([2022 deck](https://advances.realtimerendering.com/s2022/SIGGRAPH2022-Advances-Lumen-Wright%20et%20al.pdf); UE docs).
- Far field: 200 m Lumen scene by default (software to 800 m); hardware far field to 10 km via World Partition HLOD (HLOD1 must be built), `r.LumenScene.FarField=1`; beyond Lumen scene distance only screen traces contribute to GI in the software path (UE docs). In 5.6 Epic reports a far-field occlusion-only mode (about 30 percent faster on console, about 50 percent with occlusion-only, `abstract`: Tom Looman's summary of the release notes, official notes page not retrievable here) and says HWRT now matches the software budget (`abstract`). UE 5.7: Nanite Foliage and Assemblies experimental (`abstract`). Per-version Lumen changes 5.4 to 5.7 beyond these are `listed`; the official release-note pages did not load.
- Triangles for hardware tracing: Nanite meshes are traced through their fallback mesh or a generated ray tracing proxy (UE docs, 2022 deck).

**GIBS (Frostbite/SEED).** [Halen et al. 2021](research-siggraph-2019-2023.md#gibs-surfels-2021) (existing page) plus [Apers 2024](https://advances.realtimerendering.com/s2024/content/EA-GIBS2/Apers_Advances-s2024_Shipping-Dynamic-GI.pdf) (full).

- Cache: surfels spawned from the G-buffer where coverage is low (Stachowiak's 2018 rule), recycled from a fixed pool; hardware ray traced; surfels decouple trace rate from shading rate. 2024 changes: vertex-interpolated normal exported to the G-buffer to stop over-spawning on trees; per-surfel numerical error stored for the ray offset (leaks in a garage); probes now give the initial estimate where surfel coverage is missing.
- Shading rate: surfels applied to screen at quarter rate with spatial upscale. A ReSTIR-style per-pixel surfel selection was tried and dropped (naive is faster).
- Hit shading: only opaque, non-alpha-tested geometry in the TLAS; simplified diffuse albedo per mesh-material subset instead of the material graph (vegetation missing from the ray view); manual workflow, automation planned. Direct light at hits by reservoir sampling of N lights and one shadow ray, or a shadow-map tap when the light has one.
- Far field: primary ray length capped (1000 m, optionally about 20 m) with a fallback to the clipmap probe irradiance at the ray end: 60 percent less surfel time and much lower variance.
- Multi-bounce: surfel rays hit surfaces that are lit with surfel/probe indirect from the cache (feedback); the 2024 talk does not spell the bounce count out (`full`, not stated).
- Probes: 3 clipmaps, about 100k max probes, about 1 KB per probe, 14x14 variance depth plus 6x6 irradiance octahedral maps, 100 MB, 6k probes traced per frame, prioritised by movement and nearby geometry.

**Unity.** See above. APV is baked probes; Unity 6 adds sky occlusion and C# baking API (`abstract`).

**AMD GI-1.0 and Brixelizer GI.** Existing page [GI-1.0](research-open-topics.md#gi-1-0-brixelizer) (Boisse et al., arXiv 2310.19855, full in the earlier pass). Screen cache of 8x8 octahedral probes (one per 8x8 tile) plus a spatial-hash world cache with LRU decay; DXR 1.1; 1.9 to 3.1 ms on RX 6900 XT. Bounce through temporal radiance feedback of the previous frame's lit result, which fails when the reflector was not visible last frame. Brixelizer GI is the SDF-brick, no-BVH variant (MIT at SDK tag v1.1.4; main branch is binary-only).

**NVIDIA DDGI, SHaRC, ReSTIR.** [DDGI 2019 and 2021](research-open-topics.md#ddgi) and [ReSTIR GI, ReSTIR PT, SHaRC, NRC](research-open-topics.md#restir-and-path-traced-caches) (existing page, full). Summary for architecture: DDGI is camera-following probe volumes with ray-traced irradiance, bounce by feeding the volume back; SHaRC is a world-space hash grid (2^22 entries, 8+16+16 bytes per entry) updated by short path-traced walks that terminate in the cache; ReSTIR GI resamples one-bounce indirect paths spatially and temporally (9.3x to 166x MSE gain at 1 spp; 3.2 + 4.6 ms on RTX 3080 at 1920x1050).

**idTech 8 (DOOM The Dark Ages).** Existing page [GI research](../topics/shadows-gi/research.md): 6 cascades of 16^3 irradiance volumes, one cascade updated per frame, ray hits shaded in a spatially hashed world radiance cache, volumes feed multi-bounce, RT used as a visibility tool; stores nothing on disk.

**Ubisoft Anvil, Assassin's Creed Shadows (SIGGRAPH 2025).** [Leblanc and Conte](https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf) (full, text extracted).

- First bounce: per-pixel ray at quarter resolution (full-res supported, 4x cost not worth it); screen-space march first, then BVH, with the last valid screen position as ray start; denoised, then upscaled.
- Hit lighting: at the BVH hit, direct light (cascade shadow map, else secondary shadow) plus indirect from the 8 nearest irradiance probes; material is a baked average per material (albedo, roughness, metalness, translucency) with bindless albedo/alpha textures and a season LUT; alpha-tested materials get an opacity from rasterising triangles into the alpha texture.
- Further bounces: probe volume of 5 cascades of 16x16x8 (10k probes, 73 MB; 55 MB of that is a per-probe G-buffer, 20x20 texels at 14 B), each probe traced into its own G-buffer then relit; probe lighting reads the previous frame's probe irradiance (recursive multi-bounce); filtered radiance probes serve as fallback on ray miss. Only 512 to 1024 probes updated per frame, about 16 percent re-traced, rest relit; each probe fully re-traced roughly every 2 s and relit about 3 times per second.
- RT world: coarse low LODs, no skinning or vertex animation, small vegetation and clutter culled by distance and solid angle (time-sliced), TLAS rebuilt every frame on async queue; 2k BLAS, 30k instances, 300 MB BLAS + 20 MB TLAS on Series X for an urban scene.
- Stated limits (verbatim in meaning): probe interpolation always leaks, no leak-proof solution found; BVH and raster geometry disagree, offsetting does not fix it (worst case 50 cm); uniform probes do not scale; they removed indoor volumes from basements; future work is importance sampling and "generating probes on surfaces and sparse cascades". The same slide table shows a baked GI path (468 GB to about 1.9 TB at 256 km2 depending on key frames) as the reason runtime GI was needed.

**Ubisoft Massive Snowdrop (Avatar: Frontiers of Pandora, Star Wars Outlaws).** [Kuenlin GDC 2024](https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Kuenlib_Quentin_Raytracing_In_Snowdrop.pdf) (full, text extracted). Same family as AC Shadows: screen-space trace, then world trace, then light-cache fallback; per-pixel at quarter/half/full resolution; RT world uses LOD1 or coarser; 4 camera cascades of 32x32x8 probes (2 m, 8 m, 64 m, 1024 m spacing, the last covering 32x32x8 km), 400 rays per probe, 1024 probes per frame (about 15 percent re-traced, rest relit from a probe G-buffer), a coarser 11x11 "light cache" volume as the trace fallback. Stated limits: walls must be thick enough, interiors not too big (vertical axis), corridors aligned to the probe grid, spaces cannot be smaller than the probe spacing.

**Activision.** Iwanicki, "Neural Light Grid" (SIGGRAPH 2024) is a baked irradiance volume with an ML leak fix for Warzone/MW3, aimed at low-end hardware ([course page](https://advances.realtimerendering.com/s2024/index.html), `abstract`); Roughton's talk is on hemispherical lighting/lightmaps. No Activision runtime ray-traced GI talk was found for 2022 to 2025 (searched the 2024 and 2025 Advances pages; Call of Duty GI is baked/volume).

**Kajiya.** Existing page [surfels-sdfgi-studio](research-open-topics.md#surfels-sdfgi-studio): ReSTIR GI at half resolution + 12 sparse camera clipmaps (hash cache), 2.3 + 0.55 ms on an RX 6800 XT at 1080p. Archived; pointer only.

### Q2. Secondary bounce and cache failure modes

| System | Bounce 2+ mechanism | What lights a hit | Failure modes (as stated) |
|---|---|---|---|
| Lumen | Surface-cache feedback: gather in surface space, last frame's indirect + this frame's direct; first two bounces per frame then feedback | Surface cache cards (not the material) | Lower quality than the first bounce; 4-frame accumulation limit to avoid ghosting; voxel (global SDF) lighting "too coarse"; no animation support on cards; meshes with too many layers lose energy; thin walls under 10 cm leak; fast camera pop-in; kitbash overlap makes HWRT too expensive |
| GIBS | Surfel and probe irradiance feeds the lighting of the next ray hits (feedback) | Simplified albedo + light sampled by reservoir | Procedural geometry respawns surfels; dense detail over-spawns; coverage gaps on camera moves (probes now fill in); convergence time; 60 Hz budget forced a frozen cache in CFB25 |
| GI-1.0 | Previous frame's lit output (temporal feedback) | Hash cache entries | Weak when the reflector was off screen last frame; interiors |
| SHaRC / hash cache | Cache terminates the walk; cache entries are filled from earlier updates | Hash entry | Hash collisions, lag; paper-only for us |
| DDGI / AC Shadows / Snowdrop / idTech 8 | Probe-to-probe: hit points sample the probes' previous-frame irradiance | Probe G-buffer (AC, Snowdrop), or hash cache (idTech 8) | Interpolation always leaks (Ubisoft); ghosting from small bright moving lights (DDGI 2021); latency of seconds per probe full retrace; uniform grid memory (73 MB for 10k probes with per-probe G-buffer) |
| ReSTIR GI | Path resampling carries multi-bounce only through the sampled path; one bounce at 1 spp | Material at the hit (full) | Bias in shadow areas, cost at path-tracing level |
| Unity APV | Baked, so bounces are baked; only sky occlusion and scenarios change at runtime | n/a | Dynamic geometry not lit by moving occluders; leaks at walls thinner than brick spacing; bake time |
| Godot SDFGI | Probe feedback | SDF + voxel light | No dynamic occluders/emissives |

Memory per km2: only baked/volume figures exist. AC Shadows reports a baked volume of 468 GB to 1.9 TB over 256 km2 (about 1.8 to 7.4 GB per km2) as the problem and 73 MB of runtime probe memory for the camera-centred volume (an area measure per km2 does not apply, the cache is camera-bound). Runtime caches here are all camera-bound, so "memory per km2" is the wrong measure; the right ones are memory per cache and update cost per frame. The existing [per-cell persistence](research-open-topics.md#per-cell-gi-persistence) page already notes that no shipped runtime cache is persisted.

### Q3. Trace scene, hit lighting and TLAS size with virtualised geometry

What shipped systems trace, in order:

1. Screen-space march first (AC Shadows, Snowdrop, Lumen). It restores detail the coarse BVH lacks and avoids self-intersection with the proxy.
2. A coarse proxy BVH: Lumen traces Nanite fallback meshes (or generated RT proxies); AC and Snowdrop use LOD1 or coarser plus culling of small objects; GIBS drops alpha-tested and vegetation; idTech 8 treats RT as a visibility tool and recovers detail with a ray-marched occlusion pass. Nobody traces Nanite clusters natively for GI. Lumen docs state Nanite RT remains the fallback-mesh path; the existing page records the Vulkan cluster-BLAS extension as NVIDIA-only (`VK_NV_cluster_acceleration_structure`, [existing page](../topics/shadows-gi/research.md)).
3. Proxy/raster mismatch is the recurring failure: Lumen's fix is a short back-face-ignoring epsilon ray then a long ray, and screen traces; Ubisoft reports 50 cm worst-case disagreement that offsetting cannot fix and asks for constraints on the simplified geometry.
4. Hit lighting is never the full material in the GI path: Lumen uses cards (hit lighting is optional and reflection-only), GIBS a per-mesh albedo, Ubisoft a baked average material per mesh, idTech 8 a hash cache. Lumen's own experiment found partial dynamic evaluation as expensive as full.

TLAS bounds in open worlds:

- Lumen: 100k instance limit in early experiments against 500k to 1M active instances in Matrix Awakens; fixed by (a) matching trace distance to RT culling distance (200 m was needed, which destroyed distant sky occlusion), then (b) World Partition HLOD as a "far-field" ray-mask set, near field first then far field re-trace. Overlaying both representations in one TLAS cost a 44 percent penalty to near-field traversal; a global translation trick recovered much of it; the authors say multiple TLASes would be the proper fix ([2022 deck](https://advances.realtimerendering.com/s2022/SIGGRAPH2022-Advances-Lumen-Wright%20et%20al.pdf), full). The UE docs then give far field as hardware-only, default 10 km max trace, requiring HLOD1.
- AC Shadows: per-frame TLAS rebuild, add/remove instances by streaming, solid-angle culling with a distance floor, time-sliced; terrain as patches with its own atlases. Numbers above.
- GIBS: ray length cap plus probe fallback instead of a far field; mesh pipeline merges small and splits large meshes and rebraids to improve BLAS quality (offline BLAS: 15 percent traversal gain, rebraiding +5 percent).
- idTech 8: world-space light grid and cascades bound everything by camera distance.

Bearing on Q20.1: the evidence supports ray query on a coarse proxy BVH (streamed cell contributes proxy BLAS instances; per-cell instances culled by distance and solid angle) plus a far-field HLOD set, with screen traces first. An SDF is used only as a fallback by Lumen (software mode); no 2023 to 2026 talk adopts an SDF for the main trace on RT-capable hardware. Bearing on Q20.3: the per-pixel one-ray-per-quarter-pixel RT GI of AC Shadows and Avatar is the published ray-traced tier on current consoles (Q20.3 evidence in Q6 below).

### Q4. Radiance cascades in 3D

What the sources show (all full, existing pages plus Split RC re-read this session):

- Sannikov (draft, CC BY-ND 3.0): the penumbra condition drives the rule; cascades above 0 have lower spatial and higher angular resolution; merging all cascades costs under twice cascade 0 for 2^N times the rays; 3D world-space cascade 0 is "practically equivalent to voxelizing the entire scene" and a "dealbreaker" for large scenes; hardware-traced world intervals cost an order of magnitude more than screen marching ([existing page](research-siggraph-2019-2023.md#radiance-cascades-sannikov)). The shipped result is screen-space (Path of Exile 2, about 3 ms on a GTX 1050) with its known off-screen and hidden-occluder misses.
- Osborne and Sannikov (arXiv 2408.14425): ringing from parallax between adjacent cascades (worst case just over 10 percent, usually a few percent), "bilinear fix" at 4x rays on every cascade but the last, which also reduces leaks through thin occluders; in 3D each sample needs 8 samples of the next cascade ([existing page](research-siggraph-2019-2023.md#radiance-cascades-dexrt)).
- Split RC (Freeman, Sannikov, Pitt-Francis, arXiv 2607.20384 v2, CC BY-SA 4.0, not peer reviewed): sparse hashed world-space probes; rays are spawned from visible surfaces ("ray splitting") and deposited into all cascades; length scaling 4, branching 4, 4 cascades; 8.6 ms Sponza and 11.5 ms San Miguel on an RTX 3080 Laptop with unoptimised fp32 radiance; no moving objects; no memory figure; limits are loss of detail below base probe spacing, leaks when merging, over-blurred hard shadows, brightened shadows ([paper](https://arxiv.org/pdf/2607.20384), full). The paper also notes up to a 4x ray count difference between near and far probes of the same LOD and calls fixed per-probe budgets future work. It names Max Coppen's Surfel Radiance Cascades (github, 2025), Mathis (2024) and Deepspace (Ruan 2026, a game using 3D RC) as the other 3D efforts (`listed` via the paper's reference list, none read).
- Further 2025 to 2026 items found by search and not read: RCPG (real-time product path guiding using radiance cascades, ACM 2026, doi 10.1145/3840291, `listed`; ACM page blocked), a Chalmers thesis on screen-space probes with world-space intervals (SPWI) as a cheaper-memory option for off-screen light (`listed`), a DiVA MSc thesis (2025) on 3D RC with hardware ray tracing (`listed`), and a thesis citing Kung's evaluation in the game Romestead (`listed`).

The owner's summary, "angular versus spatial resolution trade gives constant size per cascade", is right in 2D only. In 2D, spacing doubles (4x fewer probes) while directions grow 4x, so each cascade holds the same number of values. In 3D, doubling spacing is 8x fewer probes, and doubling the angular resolution on the sphere is 4x more directions, so storage per cascade shrinks by 2x per level, not constant (my derivation, not stated in a paper); Split RC chooses length scale 4 and branching 4 and keeps the total ray count constant. The cost that does not go away is cascade 0 density: probe count in 3D scales with scene surface or volume at base spacing. That is Sannikov's own "voxelise the scene" objection and Split RC's reason for hashing near surfaces only (the holographic RC paper mentions the cubic blow-up in 3D, existing page).

Unsolved in 3D (from the sources): memory per km2 at base spacing; a fixed per-probe ray budget with even direction coverage; moving objects; the real cost on a 4070-class card with ray query instead of OptiX; leaks and ringing at cascade boundaries on thin geometry (bilinear fix is 4x rays); no independent implementation with measured numbers and no peer-reviewed 3D result. The only shipped RC is the screen-space PoE2 variant, which is a single-bounce-ish near-field effect.

### Q5. Closest published system to the owner's proposal

The proposal: probes on visible surfaces (screen placement), ray-traced from those surface points, flat surfaces skipped, a world-space cache for off-screen and far lighting.

- Closest: Lumen screen probes plus world radiance cache (placement on G-buffer, adaptive refinement, world cache for far lighting) and AMD GI-1.0 (same two-level layout, hash world cache, ray-query friendly, MIT code). Lumen's flat-surface handling: uniform 16 px placement refined to 8 and 4 px only where depth/normal interpolation fails, which is exactly adaptive skipping on planar regions (existing page, 2021 deck, full in the earlier pass). GI-1.0 spawns one probe per 8x8 tile (existing page).
- ReSTIR GI plus SHaRC-like hash cache is the per-pixel branch (no probes), kajiya shows it in 2.3 + 0.55 ms on an RX 6800 XT at 1080p (archived, MIT/Apache). AC Shadows and Avatar are the per-pixel branch with world probes as the cache.
- Split RC is the cascades analogue: it places probes on visible surfaces (hash, constant screen size by probe LOD) and traces from them, which is closest to the owner's "place on visible surfaces then trace" wording, but with 8.6 to 11.5 ms.
- Surface-bound world cache alternatives: GIBS surfels (spawned where screen coverage is low) and OSC.
- Depth peeling for GI probe placement: none found in shipped systems. Academic precedent is layered depth for screen-space GI (Deep G-Buffer, Mara et al., NVIDIA TR 2014, `abstract`: two or three layers; poor second layers in some scenes), plus a thesis that credits enlarged-FOV peeled layers for off-screen geometry (`abstract`). Shipped systems answer the off-screen/hidden case with the world cache instead. Lumen 2021 and GI-1.0 use only the first visible layer. A 2025 paper on dynamic 3D Gaussian scenes copies the Lumen screen-probe plus hash-cache layout ([arXiv 2503.17897](https://arxiv.org/pdf/2503.17897), `abstract`).
- Published adaptive placement and density evidence: Lumen's 16/8/4 px refinement (full), GIBS coverage-based spawning (full), Unity APV's geometry-density bricks (full, but baked), Wang et al. I3D 2019 "Fast non-uniform radiance probe placement and tracing" (`listed`, appears in references of 2009.10796 per search), Ubisoft's stated future work "generating probes on surfaces and sparse cascades" (full).

Owner's stated failure modes match the sources: corners and thin geometry (Ubisoft: interpolation always leaks; Epic: walls under 10 cm; Avatar: walls must be thick); fine see-through geometry (GIBS drops alpha-tested geometry from the TLAS; AC Shadows approximates it with an opacity scalar or a rescaled mesh; Lumen foliage needs Nanite or "Affect Distance Field Lighting").

### Q6. Published budgets (RTX 4070 class at 1440p where available)

| System | Hardware, resolution, assumptions | Cost | Source |
|---|---|---|---|
| AC Shadows diffuse RTGI | RTX 4070, 1440p internal, quarter-res rays | about 2.65 ms total (1.90 async/no-async variants in the table), plus probe update 0.66 to 1.24 ms (512 probes per frame on PC) | [AC Shadows](https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf), full; column parsing of a text-extracted table, treat last digit as uncertain |
| AC Shadows specular | RTX 4070, 1440p, half-res | about 3.2 ms | same |
| AC diffuse on Series X | 1440p | about 3.75 to 4.98 ms | same |
| GIBS | Series X, 1440p no upscale, 200k rays per frame, 100k surfels, 25k probes | 2.5 ms average after optimisations (3.2 ms before), never above 3 ms | [Apers 2024](https://advances.realtimerendering.com/s2024/content/EA-GIBS2/Apers_Advances-s2024_Shipping-Dynamic-GI.pdf), full |
| Snowdrop probes | RTX 4080 / Series X / Series S | 0.258 / 0.715 / 1.868 ms probe update | [Kuenlin 2024](https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Kuenlib_Quentin_Raytracing_In_Snowdrop.pdf), full (table text extracted) |
| Snowdrop GI + reflections, Series X, 1440p | diffuse + specular, optimised | 15 ms baseline down to 7 ms total | same |
| Lumen final gather | PS5, 1080p internal, TSR to 4K, 1/2 ray per pixel | 3.74 ms; 2 rays per pixel 4.23 ms on RTX 2080 Ti | [existing page](research-siggraph-2019-2023.md#lumen-radiance-caching-2021) |
| Lumen total | consoles | docs state Epic quality about 8 ms for GI + reflections at 1080p internal | [UE docs](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine) |
| Lumen software tracing | PS5 1080p, global SDF only | 2.77 ms High, 4.63 ms Epic | existing page |
| GI-1.0 | RX 6900 XT | 1.9 to 3.1 ms | existing page |
| ReSTIR GI | RTX 3080, 1920x1050 | 3.2 + 4.6 ms | existing page |
| Split RC | RTX 3080 Laptop | 8.6 ms Sponza, 11.5 ms San Miguel | existing page, re-confirmed in the paper |
| idTech 8 | Series X, 1440p | about 1.4 to 1.9 ms | existing page |
| Godot HDDAGI | GTX 1650 | 0.93 ms light update + probe trace (vs SDFGI 2.43 ms) | PR #86267, full for the quoted comment |

The only 4070 measurement is AC Shadows. Costs assume a quarter-res ray per pixel plus a denoiser (AC: denoise is about half the pass) and temporal upscaling. All of these exclude shadow maps, VSM, clouds and fog; the baseline frame is 16.6 ms. Nothing measured here transfers without running the same pass on our own pipeline with a visibility buffer.

### Q7. Patents and licences

- NVIDIA US 11,315,310 B2, "Reservoir-based spatiotemporal importance resampling utilizing a global illumination data structure" (Wyman, McGuire, Shirley, Lefohn; priority 2020-03-12; granted 2022-04-26; Google Patents shows it active with anticipated expiry 2041-01-19; continuations US 17/693,162 and US 19/043,176). The description covers ReSTIR gathering over a global illumination data structure (RTXGI probes, light maps, caches) treating all surfaces as light candidates. Claim text was not retrievable; scope unverified ([Google Patents](https://patents.google.com/patent/US11315310B2/en), `abstract`). Risk: "ReSTIR over a GI cache" is exactly the AMD/NVIDIA hash-cache plus ReSTIR combination.
- NVIDIA US 2021/0012562 A1, "Probe-based dynamic global illumination" (McGuire, Majercik, Luebke; priority 2019-07-11), covers irradiance probes with mean and variance of distance (the DDGI visibility representation). Google Patents shows status "abandoned" (assumption, not legal conclusion); I found no granted counterpart ([Google Patents](https://patents.google.com/patent/US20210012562A1/en), `abstract`).
- Other NVIDIA ReSTIR patents listed by Wyman's page (11,948,246; 11,663,773; 12,361,633; 12,361,635; 12,437,371; 12,299,801) are `listed` only; none read.
- Epic/Lumen: no patent found (searched: Google Patents-style queries on "Epic Games", "Daniel Wright", "surface cache", "radiance cache", "signed distance field global illumination"; the search engine did not index patent databases for these queries, so this is "none found" with weak coverage). EA surfel GI: none found (same caveat). AMD GI-1.0: none checked. Treat all "none found" as not cleared.
- Licences: DDGI/SHaRC/RTXGI SDKs proprietary NVIDIA RTX SDK licence (excluded, [existing page](research-open-topics.md#ddgi)); GI-1.0 and Capsaicin MIT; Brixelizer MIT only at FidelityFX SDK v1.1.4; kajiya MIT or Apache; DexRT Apache-2.0; Split RC paper CC BY-SA 4.0 with no code; Sannikov draft CC BY-ND 3.0; Lumen, GIBS, AC and Snowdrop decks are slides only.
- Can the papers be implemented freely: copyright does not stop implementing a published algorithm; patents can. Concrete flag: the ReSTIR-over-GI-structure patent. This is a legal question, not answered here; I am not a lawyer and no counsel was consulted.

## Candidate methods

| Method | What it needs | Cost (hardware) | Limits and failure cases | Patent / licence | Verdict |
|---|---|---|---|---|---|
| Screen probes + world radiance cache + surface cache (Lumen) | G-buffer or visibility buffer, ray tracer, card capture and virtual atlas | 3.7 ms PS5 1080p gather; docs about 8 ms total on consoles | Cards need import-time capture, no animation, thin walls leak, overlap makes HWRT too costly | Slides only; none found | Should (screen gather and cache split); Can (cards, fits the cluster pipeline only through a proxy) |
| Per-pixel quarter-res RT GI + camera cascade probe volume with probe G-buffer (AC Shadows, Snowdrop) | Coarse proxy BVH, screen march, DDGI-style probes | 2.65 ms + 0.7 to 1.2 ms probes, RTX 4070, 1440p | Probes always leak; proxy mismatch up to 50 cm; probes cannot be denser; noise with upscalers | DDGI patent application abandoned; ReSTIR patent not used | Should as the 4070-measured baseline |
| Surfel GI (GIBS) | Hardware RT, G-buffer, surfel pool and grid | 2.5 ms Series X 1440p | Respawn on procedural geometry, vegetation excluded, slow convergence, no seen persistent cache | Slides only; none found for EA | Revisit |
| Hash radiance cache + screen cache (GI-1.0, SHaRC pattern, idTech 8 hash cache) | Ray query, hash grid, LRU decay | 1.9 to 3.1 ms RX 6900 XT | Feedback bounce weak off-screen | GI-1.0 MIT; SHaRC proprietary | Can |
| ReSTIR GI | Reservoir buffers, ray query | 7.8 ms RTX 3080 | Path-tracing-class budget; patent US 11,315,310 | Patent active to 2041 | Revisit (Q20.3) |
| Radiance cascades, screen-space | Depth buffer, march | about 3 ms GTX 1050 (PoE2) | No off-screen light | CC BY-ND draft | Can as near-field |
| Radiance cascades, 3D world-space (Split RC) | Hash, ray tracing | 8.6 to 11.5 ms RTX 3080 Laptop, unoptimised | No moving objects, memory unreported, unreviewed | CC BY-SA 4.0, no code | Revisit |
| Baked probe bricks (Unity APV) | Offline bake | runtime cheap | Not dynamic; per-cell bakes conflict with MMO streaming | docs only | Ignore for runtime; keep virtual offset and validity ideas |
| Godot SDFGI / HDDAGI | Voxel SDF, no RT | 0.93 ms HDDAGI GTX 1650 | No dynamic occluders; HDDAGI unshipped | MIT engine | Ignore |
| Depth-peeled screen probes | Extra G-buffer layer | not published | No shipped use; poor second layer | none | Revisit as an experiment |

## Tension with rulings

- Q20.1 default in the topic page (global SDF) is contradicted by the evidence for RT-required hardware: every 2024 to 2025 shipped system traces a coarse proxy BVH with screen traces first; the SDF is only Lumen's software fallback. Already noted in the [existing research page](../topics/shadows-gi/research.md); consistent with Q12.2.
- Q20.2 (probes as the target) fits, but the evidence says the shipped probe volumes are camera-centred caches, not per-cell payloads (AC, Snowdrop, GIBS, idTech 8, DDGI 2021). S20's "streamed cell carries probe data" is not a published pattern (existing page already flags this).
- Q15.2/Q16.9: hit lighting that evaluates the material graph is rejected by Epic and every other studio; the author-built lighting model (Q16.9) therefore has no consumer in GI hits unless each material also exports a simplified or baked surface-cache representation. A compiler-derived average-material export is the published pattern (AC Shadows, GIBS) and is a design requirement for the material compiler, not a rendering choice.
- Q18 micropolygon: no shipped system traces clusters. A GI trace scene needs a proxy-BLAS path (cluster-DAG coarse cut or fallback mesh per object) built from the same asset, which the ruling set does not yet include.

## Gaps and proposed experiments

1. Common spike scene on RTX 4070 at 1440p with the visibility buffer: (a) per-pixel quarter-res ray + screen march + camera probe cascades, (b) screen-probe gather + hash world cache (GI-1.0 pattern), (c) Split RC-style sparse cascades. Measure ms, memory, leak score on a thin-wall/corner/net scene, convergence after a light toggle; decides Q20.2 how and Q20.3.
2. Proxy-mismatch test: trace a coarse-cut proxy BLAS against the cluster raster, measure disagreement distance and leak rate with and without the short-then-long ray and screen march; decides the proxy rule for Q20.1.
3. TLAS stress: streamed-cell instances plus HLOD far-field in one TLAS versus two; measure the Lumen 44 percent near-field penalty on Vulkan ray query and AMD RDNA3.
4. Memory per km2 for 3D RC and for the per-cell probe payload on a 1 km2 dense scene, with moving objects.
5. Depth-peeled second layer for probe placement: compare to world-cache-only on the net/grating scene.
6. Legal: have the claims of US 11,315,310 and its continuations read before shipping any ReSTIR-over-cache path.

Not verified: UE 5.4 to 5.7 per-version Lumen release notes (official pages did not load); Unity SSGI and HDRP RTGI; claims of the NVIDIA patents; Lumen or EA patents (search engine coverage weak); RCPG, Coppen, Mathis, Ruan and the two theses; the AC Shadows probe timing table was text-extracted and its columns may be misaligned.

## Sources

- Apers. Shipping Dynamic Global Illumination in Frostbite. SIGGRAPH 2024 Advances. https://advances.realtimerendering.com/s2024/content/EA-GIBS2/Apers_Advances-s2024_Shipping-Dynamic-GI.pdf (full)
- Leblanc, Conte. Ray Tracing the World of Assassin's Creed Shadows. SIGGRAPH 2025 Advances. https://advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin's%20Creed%20Shadows.pdf (full)
- Kuenlin. Raytracing in Snowdrop. GDC 2024. https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Kuenlib_Quentin_Raytracing_In_Snowdrop.pdf (full)
- Wright, Narkowicz, Kelly. Lumen. SIGGRAPH 2022 Advances. https://advances.realtimerendering.com/s2022/SIGGRAPH2022-Advances-Lumen-Wright%20et%20al.pdf (full)
- Epic. Lumen Technical Details (UE docs). https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine (full; page labelled 5.9)
- Freeman, Sannikov, Pitt-Francis. Split Radiance Cascades. arXiv 2607.20384. https://arxiv.org/pdf/2607.20384 (full)
- Unity 6 APV docs: https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting/probevolumes/concept ; .../fixissues/light-probe-validity ; .../fixissues/troubleshoot-light-leaks (full)
- Godot HDDAGI PR #86267. https://github.com/godotengine/godot/pull/86267 (full for visible part); PR #119869 (`abstract`, search summary)
- SIGGRAPH 2024 and 2025 Advances course pages: https://advances.realtimerendering.com/s2024/index.html , https://advances.realtimerendering.com/s2025/index.html (full)
- Google Patents US11315310B2 and US20210012562A1 (`abstract`): https://patents.google.com/patent/US11315310B2/en , https://patents.google.com/patent/US20210012562A1/en
- Mara et al., Deep G-Buffer. NVIDIA TR NVR-2014-001. http://casual-effects.com/research/Mara2014DeepGBuffer/Mara2014DeepGBuffer-small.pdf (`abstract`, via search)
- Real-time GI for Dynamic 3D Gaussian Scenes. arXiv 2503.17897 (`abstract`)
- Existing pages cited: [shadows-gi research](../topics/shadows-gi/research.md), [shadows-gi work](../topics/shadows-gi/work.md), [2019-2023 sources](research-siggraph-2019-2023.md), [open topics](research-open-topics.md)
