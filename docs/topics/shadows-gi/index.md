# Shadows and Global Illumination

**Systems**: S19, S20 · **Track** B · **Milestone** M3
**Status**: <span class="hg-status summary">plan</span>. Research from [rendering](../../sources/research-rendering.md) sections 4 and 5 (existence of the radiance cascade papers seen on search results; everything else unverified). Lumen 2021, GIBS surfels and the radiance cascades paper read in full in the [2019 to 2023 review](../../sources/research-siggraph-2019-2023.md#global-illumination-and-lighting) (2026-11-23).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).
**Work**: [work packages and owner decisions](work.md).

## Target

- **Shadows**: precise and sharp. Stable cascaded shadow maps with contact shadows as the baseline; virtual shadow maps once the GPU-driven pipeline exists; optional ray-query shadows with denoising for area lights.
- **Global illumination**: multi-bounce diffuse GI and reflections that work in large streamed worlds without ray-tracing hardware, with a ray-traced tier where available; emissive surfaces contribute. Conflict: Q12.2 made ray query required on the minimum spec, so the "without ray-tracing hardware" wording is stale; see [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan).

## Current state (checked 2026-11-07)

- `ShadowDirPass` with `shadowDir.vs.asl` renders a single directional shadow map; no cascades, no filtering beyond the basic lookup in `lighting.brdf.asl`.
- IBL from prefiltered cube maps (`brdfIrrad`, `brdfPref`, `brdfLut`); no dynamic GI, no reflections beyond IBL.

## Research summary

- Shadows (unverified): virtual shadow maps (UE5) with 16k virtual resolution per light, page allocation driven by screen need, cached pages with invalidation; stable CSM with texel snapping and PCF or PCSS remains the baseline; ray-traced shadows at one sample per pixel with SVGF (Schied et al. HPG 2017) or NRD denoising; screen-space contact shadows fix near-contact leaks cheaply.
- GI candidates (unverified unless noted): Lumen final gather (SIGGRAPH 2021, [read in full](../../sources/research-siggraph-2019-2023.md#lumen-radiance-caching-2021): 3.74 ms on PS5 at ½ ray per pixel); Lumen (SIGGRAPH 2022, [read](../../sources/research-open-topics.md#lumen-2022)) with screen probes, a radiance cache and SDF or card tracing; DDGI (JCGT 2019, 2.6 ms indirect on an RTX 2080 Ti at 32×8×32 probes) irradiance probe grids with visibility, and its production form (JCGT 2021: camera-tracking window, cascaded volumes, probe states; [read](../../sources/research-open-topics.md#ddgi)); ReSTIR DI, GI and PT (2020 to 2022) need ray tracing; radiance cascades (Sannikov 2023, [full text read](../../sources/research-siggraph-2019-2023.md#radiance-cascades-sannikov): world-space cascade 0 costs about a scene voxelisation; GitHub README verified; Path of Exile 2 use is a repo claim) with 2D holographic cascades (arXiv 2505.02041, May 2025, abstract verified: 1.85 ms at 512² and 7.67 ms at 1024² on an RTX 3080 Laptop) and 3D sparse "split" cascades (arXiv 2607.20384, submitted 22 July 2026, revised October 2026, very new; full text read in [cascades follow-ups](../../sources/research-open-topics.md#cascades-follow-ups)); surfel GI (EA SEED 2021, [read](../../sources/research-siggraph-2019-2023.md#gibs-surfels-2021)); on-surface caches ([read](../../sources/research-siggraph-2019-2023.md#p3675382)); neural radiance caching (Müller 2021) needs tensor hardware.
- The report's reading: for large open worlds a world-space cache (probes, surfels or sparse cascades) scales better than screen space; probe GI has leaking and temporal lag to budget; split cascades have no independent implementation yet.
- SIGGRAPH 2026 ([source](../../sources/research-siggraph-2026.md#p3811072), full text read 2026-11-22): LightOpt bakes an artist's local lights into 20 to 53% fewer lights at similar irradiance (0.95 to 0.57 ms deferred pass, RTX 3090); it needs clustered or tiled local-light culling, which no topic page plans yet.
- SIGGRAPH 2025 ([source](../../sources/research-siggraph-2022-2025.md#p3721238-3730689)): the spherical harmonics Hessian gives an error estimate usable for probe placement at bake.

## Guidance

### S19 Shadows

1. Stable CSM (four cascades, texel snapping, PCF, optional PCSS) driven by the GPU culling pipeline so each cascade draws only visible clusters; contact shadows as a small compute pass. This replaces `ShadowDirPass`.
2. Virtual shadow maps once S15 is in: a page table per light, page requests from a screen-space need pass, cached pages invalidated by moving instances (the scene mirror reports movement), cluster rendering into pages, drawn through S18 as one multi-view cluster pass with page-mask culling ([Nanite](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)).
3. Ray-query shadows for area lights as an optional tier with a denoiser; the pipeline kinds come from S12. Sampling: projected solid angle plus LTC with clamped optimal MIS, 1.47 ms full frame at 1440² and 2 spp on an RTX 2080 Ti ([Peters 2021](../../sources/research-siggraph-2019-2023.md#p3450626-3459672)); LTC shading (Heitz 2016, ltc_code BSD) and the ratio estimator (Heitz 2018) are in [area lights](../../sources/research-open-topics.md#area-lights-ltc), and what the rays trace for S18 geometry in [cluster ray tracing](../../sources/research-open-topics.md#cluster-ray-tracing); needs an area-light type (QSG.11).
- Local lights: cube or dual-paraboloid maps in the VSM page pool; spot lights as single pages.

### S20 Global illumination

- Architecture: a world-space cache plus a screen-space gather, so streaming cells can carry baked or warmed cache data.
  - Diffuse: start with a DDGI-style probe volume per cell with visibility, updated by tracing against a coarse scene representation (a global SDF built from meshlet bounds or voxelised geometry, or ray queries where available); multi-bounce by feeding probe irradiance back into the next update. Evaluate split radiance cascades as a research spike in parallel; adopt only after an in-house measurement. W20.0 weighs this against a screen-probe gather with a camera-centred world cache ([Lumen](../../sources/research-siggraph-2019-2023.md#lumen-radiance-caching-2021), [GIBS](../../sources/research-siggraph-2019-2023.md#gibs-surfels-2021)); see QSG.10 on per-cell persistence.
  - Specular: screen-space reflections with a fallback to probe or cascade radiance; ray-traced reflections as the optional tier.
  - Emissive: the emissive surface list (S16) is injected into probe updates as light sources.
- Leaks: DDGI visibility (Chebyshev depth, backface test, self-shadow bias, probe relocation) and optional authored interior volumes are the sourced fixes ([leak mitigation](../../sources/research-open-topics.md#probe-leak-mitigation)).
- Budgets: probe updates spread over frames with a per-frame ray budget; the trace viewer shows it. GIBS's variance-driven per-surfel ray requests under a global budget are a worked design ([source](../../sources/research-siggraph-2019-2023.md#gibs-surfels-2021)).
- Stylised rendering: the same GI feeds a different material and post response; no separate renderer.

## Done when

- Shadows: the reference scene passes golden images for CSM and contact shadows; VSM shows pixel-sharp sun shadows at 1 km view distance within the page budget.
- GI: a Cornell-box-style test and the reference scene pass FLIP against a path-traced reference within a stated tolerance; a moving emissive object lights its surroundings; a streamed cell carries its probe data across unload and reload. Recommended rewording (QSG.10): see [per-cell persistence](../../sources/research-open-topics.md#per-cell-gi-persistence).

## Open decisions

- Scene representation for tracing (global SDF, voxels, ray queries).
- Probe grid versus sparse cascades after the spike.
- Ray-tracing tier on the minimum spec.
- Local-light culling (clustered or tiled) and a lights-per-pixel budget: no page owns it; see [gap 1](../../sources/research-siggraph-2026.md#gaps-in-the-plan-these-papers-expose). Filament's froxel clustered design (GPU and CPU assignment, per-froxel cap) is the reference candidate ([source](../../sources/research-siggraph-2019-2023.md#filament)); its forward-shading choice does not apply after Q15.2, the light lists do. Z-binning alternative and Olsson 2012 numbers: [local-light culling](../../sources/research-open-topics.md#local-light-culling).
- Sky and cloud occlusion of the probe sky term; RDR2 traces clouds into a 32×32 SH sky probe map for 0.22 ms on PS4 ([source](../../sources/research-siggraph-2019-2023.md#rdr2-atmosphere)).
