# Research: SIGGRAPH 2019 to 2023, Filament, radiance cascades and the owner's thesis

**Status**: <span class="hg-status summary">sources</span>. Collected 2026-11-23 for the battle plan. Nothing here is a decision; topic pages link the entries that matter to them. Third page in the series after [SIGGRAPH 2026](research-siggraph-2026.md) and [SIGGRAPH 2022 to 2025](research-siggraph-2022-2025.md), in the same format; entries cross-link where one source is the predecessor or competitor of another.

**Method note**: The owner supplied 36 new sources on 2026-11-23:

- "siggraph 2019": one slide deck (Red Dead Redemption 2 atmosphere).
- "siggraph 2021": five papers, two talks as PDF (the Nanite deep dive, EA surfel GI) and two slide decks (Lumen radiance caching, TLOU Part II tech art).
- "siggraph 2022": only Grid-Free Monte Carlo for PDEs, already on the [2022 to 2025 page](research-siggraph-2022-2025.md#p3528223-3530134); not repeated here.
- "siggraph 2023": twenty papers. Terrain Amplification is in this folder but was published in TOG 43(4), 2024.
- Google Filament: the "Physically Based Rendering in Filament" document and the Materials Guide, saved as HTML.
- Radiance cascades: Sannikov's draft paper, the astrophysics application (arXiv 2408.14425) and Radiance Caching with On-Surface Caches (DOI 10.1145/3675382).
- The owner's MSc thesis, "Hybrides Rendering mit Vulkan" (2024).

PDF text was extracted with `pdftotext -layout`; slide decks as slide text plus speaker notes (no images, charts or video); the Filament pages as HTML text. Six review agents read them on 2026-11-23, one per domain, and each entry is `verified (full text)` for the parts its **Locators** line names. Numbers are the authors' own, on their hardware; "(inference)" marks a reviewer's reading. Where an extraction garbled a table or a chart, only readable values are quoted and the gap is listed under research still owed.

## Attribution and licences

Each entry cites authors or presenters, venue and DOI as printed and quotes the copyright block. Few of these sources are CC licensed.

- **CC BY 4.0**: On-Surface Caches.
- **CC BY-ND 3.0**: Sannikov's radiance cascades draft. No derivatives: cite and summarise, do not adapt figures.
- **ACM copyright, owner copyright or "all rights reserved"**: the rest of the papers and all talk decks. Cite and summarise them in our own words; do not copy figures or text.
- **No licence printed**: the Filament pages (the repository, which holds the Markdeep doc sources, is Apache-2.0, checked 2026-11-23 in [open topics](research-open-topics.md#brdf-reference-model)), HAL author copies, the arXiv paper. Treat them as all rights reserved.
- **Owner's own work**: the thesis. No licence printed; the reference code's licence is unchecked.

The licence covers the text, not the algorithm (inference, not legal advice). Code licences are listed per entry where printed; check each repository before vendoring. The graph-grammar paper prints "Patent Pending", which needs a check against [Q48.1](../decisions/questions.md) before any implementation.

Per source:

- Lumen radiance caching talk (Wright 2021): "© 2021 SIGGRAPH. ALL RIGHTS RESERVED.", no CC.
- Radiance Cascades (Sannikov, WIP draft): CC BY-ND 3.0.
- On-Surface Caches GI (Tatzgern et al. 2024): CC BY 4.0.
- GIBS surfels (Halen, Hayward et al. 2021): none printed in the extracted notes; all rights reserved.
- BRDF Importance Sampling for Polygonal Lights (Peters 2021): ACM copyright, author's version "Not for redistribution", no CC.
- Radiance Cascades for non-LTE RT (Osborne, Sannikov 2024, arXiv): "© 2024 The Authors", no licence printed; DexRT code Apache-2.0.
- Filament PBR document and Materials Guide: no licence printed (repository Apache-2.0, checked 2026-11-23); treat as all rights reserved.
- SpongeCake: no licence printed; all rights reserved.
- Microfacet theory for non-uniform heightfields: ACM copyright, no CC (author's version, not for redistribution).
- A Sparse Non-parametric BRDF Model: ACM copyright, no CC (HAL deposit).
- Monte Carlo Estimators for Differential Light Transport: ACM copyright, no CC (author's version, not for redistribution).
- A Generic Framework for Physical Light Transport: ACM copyright, no CC (author's version, not for redistribution).
- Nanite: A Deep Dive: none printed (course slides), all rights reserved.
- Micro-Mesh Construction: ACM copyright ("© 2023 Association for Computing Machinery."), no CC; pre-publication copy.
- Surface Simplification using Intrinsic Error Metrics: ACM (owner copyright, publication rights licensed to ACM), no CC.
- FlexiCubes: owner copyright, no CC.
- Winding Numbers on Discrete Surfaces: owner copyright, no CC.
- Shortest Path to Boundary: ACM (owner copyright, publication rights licensed to ACM), no CC.
- Mesh Density Adaptation: ACM (owner copyright, publication rights licensed to ACM), no CC.
- Regularized Geodesic Distances: owner copyright, no CC.
- Geometric Optimisation Via Spectral Shifting: ACM (owner copyright, publication rights licensed to ACM), no CC.
- Computing Minimal Surfaces with Differential Forms: owner copyright, no CC.
- LAS-Diffusion: ACM (owner copyright, publication rights licensed to ACM), no CC; author's version not for redistribution.
- ∇-Prox: ACM copyright ("© 2023 Association for Computing Machinery."), no CC.
- Kernel-Based Frame Interpolation: ACM (owner copyright, publication rights licensed to ACM), no CC.
- Terrain Amplification using Multi-scale Erosion: HAL author copy, no licence printed; all rights reserved.
- Large-scale terrain authoring through interactive erosion simulation: HAL author copy, no licence printed; all rights reserved.
- Authoring and Simulating Meandering Rivers: HAL author copy, no licence printed; all rights reserved.
- Fire in Paradise: "© 2021 Copyright held by the owner/author(s)."; no CC.
- Example-Based Procedural Modeling Using Graph Grammars: ACM copyright, no CC; patent pending.
- Rhizomorph: ACM copyright, no CC.
- High-Order IPC on curved meshes: ACM copyright, no CC.
- In-Timestep Remeshing: ACM copyright, no CC.
- RDR2 (Bauer, Rockstar, SIGGRAPH 2019 Advances): no licence printed; all rights reserved.
- TLOU Part II tech art (Brinck and Tang, Naughty Dog, Advances course): "© 2020 SIGGRAPH. ALL RIGHTS RESERVED."; no CC.
- Hybrides Rendering mit Vulkan (owner's MSc thesis): owner's own work; no licence printed. Reference code licence not checked.

## Summary

The Fit values are the same as on the [2026 page](research-siggraph-2026.md#summary).

| Source | Fit | Verdict | Systems |
|--------|-----|---------|---------|
| [Radiance Caching for Real-time GI (Lumen final gather)](#lumen-radiance-caching-2021) | runtime-with-budget | adopt-candidate (screen gather) | S20, S15 |
| [Filament PBR and Materials Guide](#filament) | runtime | adopt-candidate | S16, S23, S15/S19 (QSG.7), S21, S26 |
| [Nanite: A Deep Dive](#nanite-deep-dive) | runtime, bake | adopt-candidate | S18, S15, S19, S03, S25 |
| [Atmospheric World of RDR2](#rdr2-atmosphere) | runtime-with-budget | adopt-candidate | S21, S32, S20, S29 |
| [Hybrides Rendering mit Vulkan (owner's MSc thesis, 2024)](#msc-hybrid-raster-vulkan) | runtime-with-budget | adopt-candidate (measured background for W18.5); per-triangle and ordered-lock design skip | S18, S15, S11, S12, S14, W26.4 |
| [Radiance Cascades (Sannikov)](#radiance-cascades-sannikov) | runtime-with-budget (screen space), none (3D world space at scale) | spike (W20.5, already planned) | S20 |
| [Terrain Amplification using Multi-scale Erosion](#p3658200) | bake, editor/audit | spike | S33, S27, S32 |
| [On-Surface Caches GI](#p3675382) | runtime-with-budget | watch | S20, S18, S49 |
| [GIBS surfels](#gibs-surfels-2021) | runtime-with-budget (needs hardware RT) | watch (ray budget, radial depth, transparent clipmap probes as adopt-candidates) | S20, S15, S18, S25 |
| [BRDF Importance Sampling for Polygonal Lights](#p3450626-3459672) | runtime-with-budget | watch (adopt-candidate for W19.4 once area lights exist) | S19, S16, S20 |
| [SpongeCake](#spongecake) | runtime-with-budget (unmeasured), bake | watch | S16 |
| [Micro-Mesh Construction](#micro-mesh-construction) | bake | watch | S18 |
| [Large-scale terrain authoring through interactive erosion](#p3592787) | bake, editor/audit | watch | S33, S27 |
| [Authoring and Simulating Meandering Rivers](#p3618350) | editor/audit, bake | watch | S33, S28, S31, S25, S37 |
| [Fire in Paradise](#p3450626-3459954) | none at runtime | watch | S31, S32, S25 |
| [Example-Based Procedural Modeling Using Graph Grammars](#p3592119) | bake, editor/audit | watch (patent pending) | S33 |
| [Technical Art of TLOU Part II](#tlou2-tech-art) | runtime, editor/audit | watch | S16, S22, S13, S32 |
| [Radiance Cascades for non-LTE radiative transfer (DexRT)](#radiance-cascades-dexrt) | none | skip (reading reference for W20.5) | none |
| Microfacet theory for non-uniform heightfields, Sparse non-parametric BRDF, MC estimators for differential light transport, Generic framework for physical light transport | none or offline | skip | none |
| Intrinsic simplification, FlexiCubes, shortest path to boundary, kernel frame interpolation, winding numbers on surfaces, mesh density adaptation, regularised geodesics, spectral shifting, minimal surfaces, LAS-Diffusion, ∇-Prox | none or offline | skip | none |
| Rhizomorph, High-Order IPC on curved meshes, In-Timestep Remeshing | offline | skip | none |

Spikes, optional spikes and checks owed for all three pages are consolidated in [follow-ups](research-siggraph-2026.md#follow-ups-from-the-siggraph-reviews). Scope questions QSG.10 to QSG.26 are in [questions](../decisions/questions.md#siggraph-review-questions).

## Conflicts with the plan

Each is flagged, not decided. Sources found afterwards for each conflict, and recommended resolutions, are on [open rendering topics](research-open-topics.md#what-changes-for-the-plan). The owner confirms where the work chunk named settles it.

1. **S20 target against Q12.2.** [shadows-gi](../topics/shadows-gi/index.md) asks for GI "without ray-tracing hardware" and [systems](../plan/systems.md) calls the ray-traced tier optional, but Q12.2 made ray query required on the minimum spec. Q12.2 wins; the S20 wording is stale. Every hardware-RT GI source (DDGI, GI-1.0, ReSTIR GI, Split RC) assumes ray tracing; Lumen keeps SDF tracing for overlapping kits ([Lumen 2022](research-open-topics.md#lumen-2022)).
2. **Per-cell GI persistence.** S20's done-when wants a streamed cell to keep its probe data across unload and reload. None of Lumen, GIBS, on-surface caches or cascades keeps per-cell data; only the per-cell DDGI grid does. Open as QSG.10; W20.0 weighs it. DDGI's production form uses a camera-tracking window, not per-cell grids; shipped per-cell GI (Far Cry 3, The Division, NFS Heat) is baked and relit ([per-cell persistence](research-open-topics.md#per-cell-gi-persistence)).
3. **`ClusterSelect` "traverses the DAG".** Nanite never walks the DAG; it walks a hierarchy over cluster groups keyed by parent error, which needs monotonic error forced at build. Nanite's form should win (inference); the owner confirms in W18.3.
4. **One 64-bit visibility target or a 2x32 merge.** Q15.3 keeps a 2x32 hardware target. Nanite and the owner's thesis write the same 64-bit atomics from both raster paths. Open as QSG.16; W18.5 measures both.
5. **Stale mesh-shader wording.** [micropolygon](../topics/micropolygon/index.md) lists "mesh shaders required, optional, or skipped" as open and S15 guidance calls them optional. Q12.2 and Q18.2 decided they are required; those win.
6. **Froxel far plane.** Q21.1 defaults to a 2 km froxel far plane; RDR2 shipped froxels only to 160 m, with a raymarch beyond, because far froxels were unstable. W21.0 measures both; the shipped evidence argues for the short range (inference).
7. **Erosion tiling.** [procedural-generation](../topics/procedural-generation/index.md) runs erosion "over the whole terrain with border overlap"; the amplification paper shows drainage does not cross tile borders. Recommendation: one whole-terrain pass up to 8192², which covers the 10 km² target; W33.3 confirms.
8. **Soft, plan wins.** Filament chose clustered forward to save G-buffer bandwidth, against the thin G-buffer of Q15.2; only its froxel light lists carry over. Filament's mobile shortcuts (Lambert, approximate visibility) lose to S16's path-traced-reference bar. The thesis's raw-triangle input, ordered spin lock and vertex-only pipeline are superseded by W18.1, W18.3, the order-free visibility buffer and Q18.2.

## Gaps in the plan these sources expose

Each reviewer checked its claim by grepping `docs/plan` (and `docs/architecture` where named) on 2026-11-23. These are gaps in the battle plan, not things any single source closes.

**Global illumination**

1. **The S20 target contradicts the minimum spec.** [shadows-gi](../topics/shadows-gi/index.md) Target says GI must "work in large streamed worlds without ray-tracing hardware". Q12.2 (Batch 3, closed 2026-11-09, [questions.md](../decisions/questions.md)) makes ray query required. W20.0's goal already assumes it. The Q20.1 default ("ray queries as the tier") and S20 in [systems.md](../plan/systems.md) ("ray-traced tier optional") still read as if ray query were optional. Grepped `docs/plan` for "without ray-tracing hardware", "ray query" and "Q12.2".
2. **No area-light type, no LTC shading, no light-sampling method.** "Area light" appears only in shadows-gi Target and Guidance S19.3 (shadows only). "LTC", "polygonal light", "rect light" and "light types" appear nowhere outside sources. Grepped `docs/plan` for `area light|LTC|polygonal light|rect light|light types?`.
3. **No GI path for transparents and fog.** [materials-post](../topics/materials-post/index.md) says GI is applied in the transparent forward pass "from the shared froxel volume and probes". W20 only provides "shadow terms for ... the transparent pass" ([work/shadows-gi](../topics/shadows-gi/work.md)) and plans no world-space probe path for transparents or fog. That path is needed if the opaque path becomes screen probes, surfels or on-surface caches: Lumen uses "a separate technique", GIBS uses clipmap probes. Grepped shadows-gi topic and work pages for `transparen|fog|froxel`. Sources found: [GI for transparents and fog](research-open-topics.md#gi-transparents-fog).
4. **No leak-mitigation strategy.** All five GI sources treat leaking as a central design problem, with different fixes: plane weighting and hit-distance clamping (Lumen), radial Chebyshev depth (GIBS), on-surface placement (OSC), and the bilinear fix and penumbra condition (cascades). S20 says only "with visibility". Grepped `leak` in shadows-gi pages: only the research summary line. Sources found: [probe leak mitigation](research-open-topics.md#probe-leak-mitigation).
5. **No many-light sampling at GI ray hits.** QSG.7 covers local-light culling per pixel. GI hit points with many lights need sampling such as lightcuts or reservoirs (GIBS), and nothing owns it. Grepped `docs/plan` for `lightcut|many-light|light tree|ReSTIR`: only the research-rendering sources and the W20.0 comparison list.

**Materials**

1. **No light-unit convention or physical camera.** Grep for `lux`, `lumen`, `candela`, `photometric`, `EV100`, `physical camera`, `aperture` finds nothing in the plan (only "Lumen" the GI system and an audio page). Emissive is in nits (S16) and exposure is a histogram pass (W23.1), but punctual, directional and IBL intensities have no unit. Filament §5.1 and §8.1 give one. Linked from [materials-post](../topics/materials-post/index.md).
2. **Anisotropy is not in the S16 layer set.** Grep `anisotrop` hits only source pages; Q16.1 fixes base, clearcoat, sheen, subsurface. Brushed metal and hair-like highlights have no home. Filament §4.10 is the cheap answer.
3. **Subsurface layer has no source.** S16 lists "optional subsurface approximation"; Filament's subsurface sections are `[TODO]` and no other reviewed source covers it.
4. **Specular occlusion and multi-bounce AO.** Grep `specular occlusion`, `bent normal` finds nothing. Indirect specular leaks under AO are not addressed by S16 or S20.
5. **No energy-conservation golden.** Grep `furnace` finds nothing. The harness ([GPU test harness](../topics/quality-and-process/gpu-test-harness-design.md)) is built for BRDF checks, but no test proves energy preservation.
6. **Gap 7 of the 2022 to 2025 page narrows but stays open.** Filament supplies the specular AA material contract, not the algorithm and not normal-map prefiltering (Toksvig, LEAN). Grep `Toksvig` still hits only source and topic notes.

**Geometry**

1. **S18 LOD selection is written as DAG traversal.** `ClusterSelect` "traverses the DAG". Nanite's parallel selection needs monotonic error and bounds forced at build and a separate hierarchy keyed by ParentError. Grep `monoton`: no hit in S18 pages. Linked from [micropolygon](../topics/micropolygon/index.md).
2. **Simplifier error metric.** No rule for mixing position and attribute error or for scale normalisation. Q18.1's default assumes meshoptimizer's simplifier may suffice; Nanite reports about a man-year on this metric. Grep `attribute.*error|scale`: nothing in S18.
3. **SW/HW raster share and visibility-buffer format.** Stage 3 targets "pixel-sized" clusters; Nanite rasterises about 96% of clusters in software with a 32-pixel edge threshold. Q15.3 keeps a 2x32 render target for the hardware path, Nanite writes the same 64-bit atomics from both. The payload (visible-cluster index, not instance id) is also unstated. Grep `visible cluster`: none.
4. **GPU forward progress for persistent threads.** Grep `forward progress|persistent thread`: only the render-graph pass flag "persistent", which is unrelated. Neither S11 nor S15 states whether ASL or Vulkan may rely on it.
5. **Geometry memory and disk encodings.** Grep `quantiz`: no hit anywhere in topics or work. S18 has no vertex quantisation, no position grid for modular kits, no implicit tangents (grep `tangent`: none), no disk vs memory format, and no decision on where geometry transcoding runs given LZ4HC 64 KiB chunks.
6. **Streaming rules beyond page size.** Group-granularity activation, split groups across pages, always-resident hierarchy metadata, request priority and parent-before-child install are absent (grep `group.{0,20}granularit`: none).
7. **Multi-view cluster rendering for VSM.** VSM is required (Q19.1) and S18 `ClusterSelect` is single-view. Grep `multi-?view`: none.
8. **Tiny instances and far-field proxies for S18.** Impostors exist only for foliage (S25). Grep `impostor|HLOD|proxy`: only particles-foliage.
9. **Ray-query geometry for cluster meshes.** Ray query is a required feature (Q12.2) and ray-query shadows are a tier in S19, but no page says what the BLAS holds for DAG geometry (grep `BLAS`: none). Nanite gives BLAS at 3 to 7x its own format.
10. **Stale mesh-shader wording.** [micropolygon](../topics/micropolygon/index.md) still lists "Mesh shaders required, optional, or skipped" as open and Stage 3 says "where available"; [render-graph-gpu-driven](../topics/render-graph-gpu-driven/index.md) S15 guidance says mesh shaders are "optional with compute fallbacks". Q12.2 and Q18.2 decided they are required.

**Terrain and simulation**

1. **No river network data model or generator.** Q33.1 classifies rivers as authoritative. W31.3's done-when needs "a river's flow", and W31.5 wants rivers carved across cells. But no page defines how a river's path, width and depth are produced or stored; `RoadNetwork` is the only spline network. Grepped "river" in docs/plan outside the SIGGRAPH pages: only Q33.1, topics and work ocean-fluids, vision and research-world line 64 (shallow water).
2. **Drainage is not a requirement of the erosion bake.** S32 wetness reads "terrain flow maps (S33 can bake flow)", but no page defines the flow or drainage output or requires the terrain to drain without pits. Grepped "drainage|breach|hydrolog|sediment|flow map" in docs/plan and docs/architecture: only the S32 consumer lines in topics and work volumetrics-weather. The navigation page's "watershed" is Recast partitioning, not hydrology.
3. **No resolution chain from the erosion bake to the tile resolution.** Q27.1 defaults to 1 m height spacing; geotransport works at about 4 to 8 m cells and stream power at 80 to 600 m. No page says how coarse erosion output becomes 1 m tiles. Grepped "amplif" in docs/plan: no terrain hit.
4. **Fire that spreads through vegetation (wildfire).** The only fire is gas VFX (Q31.2, W31.4). Grepped "fire|burn|combustion|wildfire" in docs/plan and docs/architecture: no fire system, only the gas scope and unrelated uses of the word "fires".
5. **No real-world height (DEM) import.** Grepped "DEM|digital elevation|heightmap import|GeoTIFF" in docs: none. Inverse modelling (Schott 2023) and amplification of real DEMs (Fig. 15) both assume one.
6. **No vegetation asset authoring.** L-systems and space colonisation appear only as research bullets; S25 consumes "the tree asset" ([particles-foliage](../topics/particles-foliage/index.md)). Flag only; Rhizomorph and Stressful Tree Modeling do not change that.

**Production talks**

1. **Froxel range against a far raymarch.** Q21.1 sets a 2 km froxel far plane and nothing hands distant fog to the raymarch; RDR2 caps froxels at 160 m for stability. Grepped "froxel" in docs/plan: only the 2 km default and the shared-volume line.
2. **Volumetric budget per pass.** The S21 done-when says "budget recorded in the issue" (#101) and no page gives a number. Grepped "budget" in volumetrics-weather topic and work pages.
3. **Clouds and weather in GI.** S20 never mentions the sky term, cloud occlusion or weather. Grepped "sky|weather|cloud" in topics/shadows-gi.md and work/shadows-gi.md: only "froxel volume for cloud shadows" in the consumes line.
4. **Earth shadow and the terrain shadow term for volumetrics.** Grepped "earth shadow" in docs: none.
5. **Decals.** No decal system for meshes. Grepped "decal" in docs/plan: terrain virtual texturing and research-world only.
6. **Blend layers and material inheritance for meshes.** Grepped "layer stack|blend layer|material instance|inherit" in plan/topics and plan/work: only Q16.1's lobe layer stack and unrelated reflection inheritance.
7. **Cosmetic deformation (footprints, tracks, snow).** Grepped "snow|footprint|deformable|trail" in plan/topics and plan/work: none; QSG.2 covers only simulated granular media.
8. **Reflections of volumetrics on water.** Grepped "reflection|SSR|planar" in topics/ocean-fluids.md: none.

**Owner's thesis**

3. **Near-plane and clipping rule for the software rasteriser.** Grepped the micropolygon topic and work pages and the GPU-driven work page for `guard`, `clip`, `near plane`: none. Triangles that cross the near plane or are large in screen space must go to the hardware path; the classifier should state that.
4. **Crossover starting point and wave width.** The plan says "measure the crossover" but gives no initial threshold, and it does not note that GCN wave64 results (workgroup 64, the 2x2 px threshold) need re-measuring on the Ada baseline. Grepped `docs/plan` for `crossover`, `wave`, `subgroup size`: only "measure" lines.

The thesis review raised the same two gaps as geometry gaps 3 and 4 (how the raster paths share a target, and persistent-thread forward progress); they are listed once.


## Research still owed

Checks and unread sources from the six reviews. Spikes and optional spikes are in the consolidated [follow-ups](research-siggraph-2026.md#follow-ups-from-the-siggraph-reviews).

- The SIGGRAPH 2022 Lumen talk (Wright, Narkowicz, Kelly: surface cache, software tracing, reflections) and the 2022 Advances course page. Still unverified on shadows-gi. Answered: [Lumen 2022](research-open-topics.md#lumen-2022).
- DDGI (Majercik et al. JCGT 2019) and AMD GI-1.0 (Boissé et al. 2023) are cited by OSC and Lumen but not read. GI-1.0 is OSC's baseline, and it reportedly beats Lumen slightly (OSC §4.2). Answered: [DDGI](research-open-topics.md#ddgi), [GI-1.0](research-open-topics.md#gi-1-0-brixelizer).
- Tomasz Stachowiak's surfel spawning talk, referenced by GIBS. Answered: [surfels](research-open-topics.md#surfels-sdfgi-studio).
- Split radiance cascades (arXiv 2607.20384) and holographic radiance cascades (arXiv 2505.02041): full text, not abstracts. The W20.0 brief requires this. Answered for split cascades; holographic only partly: [cascades follow-ups](research-open-topics.md#cascades-follow-ups).
- Heitz et al. 2016 LTC (closed-form polygonal shading): cited by Peters, not read. Partly answered (project page and code licence, PDF not opened): [area lights](research-open-topics.md#area-lights-ltc).
- Checks:
    - the slide titles of the GIBS PDF (only notes were extracted) for any licence or performance table;
    - Table 1 of OSC from the original PDF, to assign Cache, Effect and Display columns;
    - the publication status and year of Sannikov's draft;
    - the Peters supplemental code licence.
- Open and verify the primary sources Filament cites for energy compensation: Kulla and Conty 2017, Lagarde and Golubev 2018 (Turquin credit). Filament is a secondary citation. Answered for Kulla and Conty and Turquin; Lagarde and Golubev still unread: [energy compensation](research-open-topics.md#brdf-energy-compensation).
- The specular AA algorithm behind Filament's `specularAntiAliasing` (the doc does not name it; check the Filament source and its citation) and a normal-map prefiltering source (Toksvig, LEAN) for cook time. Algorithm answered; Toksvig and LEAN still unread: [specular AA](research-open-topics.md#brdf-specular-aa).
- Filament's `roughness-prefilter` and `normal-blending` tool pages: listed in the saved navigation, text not extracted.
- Filament documentation and code licence: confirm Apache-2.0 from the repository before vendoring any shader code. Answered: Apache-2.0 ([reference model](research-open-topics.md#brdf-reference-model)).
- A subsurface approximation source for the S16 subsurface layer. Answered: [subsurface layer](research-open-topics.md#brdf-subsurface).
- SpongeCake and the sparse BRDF paper: confirm final venue and DOI (both print template placeholders).
- Whether meshoptimizer's current releases include cluster partitioning or DAG-building helpers, and its licence for Q18.1. Not checked here (unverified). Answered: [cluster LOD builders](research-open-topics.md#cluster-lod-builders).
- METIS licence for Q18.1 (unverified). Answered: Apache-2.0 ([cluster LOD builders](research-open-topics.md#cluster-lod-builders)).
- Vulkan and SPIR-V wording on workgroup forward progress, for gap 4 (unverified). Answered: [forward progress](research-open-topics.md#forward-progress).
- Micro-Mesh final venue and DOI; the extracted copy has placeholders. Same for ∇-Prox.
- Later Nanite talks (masked and WPO "programmable raster", tessellation, foliage) are cited by [particles-foliage](../topics/particles-foliage/index.md) as unverified and were not in this set. Answered: [far-field proxies](research-open-topics.md#far-field-proxies).
- Code licences: H-Schott/StreamPowerErosion, H-Schott/MultiScaleErosion, aparis69/Meandering-rivers, and PolyFEM's dependency on Pardiso (Q48.1).
- Patent status of Merrell's graph-grammar method ("Patent Pending", 2023).
- Amplification: the printed GPU "NVidia GTX 3080" (probably RTX 3080); the venue is 2024 (TOG 43(4)), not 2023 as the source folder says.
- Rhizomorph Table 3: per step or per run.
- Uncited predecessors: Peytavie et al. 2019 (procedural river networks, the rivers paper's input), Génevaux et al. 2013 (hydrology-based terrain), Cordonnier et al. 2016 (exact stream power), Hädrich et al. 2020 (cloud solver), Makowski et al. 2019 (ecosystem modules), Merrell 2007 (model synthesis, the root of WFC).
- Not read: supplementary videos, the appendices beyond the parameter tables, and the proofs and hierarchy algorithms of the graph-grammar paper (§4–5 headings only).
- Confirm the year and session of the Naughty Dog talk on the Advances course page (slide prints © 2020; the file is filed under 2021).
- Read the slide 57 chart in the original .pptx to confirm the label-to-value pairing of the RDR2 per-pass timings.
- Uncited predecessors both decks rely on: Schneider 2017 (Nubis), Hillaire 2016 sky (already listed in research-world, unread), Wrenninge 2013 multiple-scattering octaves, Drobot 2017 Z-binning, Brinck 2016 (Uncharted 4 tech art), El-Garawany 2016 (Uncharted 4 deferred lighting), Kovalovs 2020 (TLOU2 GPU-driven and volumetric effects), Doghramachi 2020 (TLOU2 lighting).
- Open <https://github.com/LtJulius/msc-vhr>: licence, state, and whether it matches the thesis variants.
- Fig. 3 (system spec) and all bar values (Fig. 1, 6, 7, 9 to 18) did not extract. Read them from the PDF if exact fps or ticks are needed. Clarify whether "150%" and "230%" mean 1.5x/2.3x or 2.5x/3.3x.
- The thesis cites Karis et al. 2021 for Nanite's software raster details. Research-rendering still lists the Nanite slides as not opened; the thesis does not replace that check.

## Global illumination and lighting

These six sources decide much of what [W20.0](../topics/shadows-gi/work.md) has to compare. Four of them are caches for diffuse GI: Lumen's screen probes with a world radiance cache, radiance cascades, GIBS surfels and on-surface caches. The other two are an astrophysics application of radiance cascades and a sampling paper for polygonal area lights.

**Where the plan stands (read 2026-11-23).** [shadows-gi](../topics/shadows-gi/index.md) S20 says: "a world-space cache plus a screen-space gather". It starts with "a DDGI-style probe volume per cell with visibility" and treats split radiance cascades as a spike (W20.5, `CascadeSpike`). Q20.2 (decided 2026-11-09) makes probes "the probable target", but leaves open how they are built (grid, cascades, hardware traced or hybrid) until W20.0 and W20.1. Q12.2 and Q15.1 made ray query a requirement on the minimum spec (RDNA3, Ada, RTX 4070 baseline). [questions.md](../decisions/questions.md) Batch 3 records this.

**How these sources bear on it (inference).**

- **Q20.2 holds in the broad sense.** All four GI methods store radiance at sample points and interpolate between them, so all four are probe methods.
- **They argue against the uniform world grid as the first build.** Lumen lists the problems of irradiance-field grids: leaking, over-occlusion, placement and slow update. Sannikov calls grid leaking "fundamental". GIBS and OSC put their caches on surfaces to avoid it.
- **Screen-space gather.** The plan names one but never defines it. Lumen's final gather is the only one here with production numbers, and it works with either a software (SDF) or a hardware tracer.
- **Radiance cascades.** Sannikov's own paper says world-space 3D cascades cost about as much memory as voxelising the whole scene. That supports keeping cascades as a measured spike, not the primary bet.
- **Per-cell persistence.** None of the four methods keeps cache data in the world across unloads. Lumen, GIBS and OSC keep a cache only near the camera or the surfaces in view, and cascades are rebuilt every frame. S20's "done when" requires a streamed cell to carry its probe data across unload and reload, which only the per-cell DDGI design does. See CONFLICT 2.

### Radiance Caching for Real-time Global Illumination (Lumen final gather) { #lumen-radiance-caching-2021 }

- **Citation**: Daniel Wright, Epic Games. "Radiance Caching for real-time Global Illumination". SIGGRAPH 2021, Advances in Real-Time Rendering in Games course (slide deck with speaker notes; course name from the folder, not printed on the slides).
- **License**: "© 2021 SIGGRAPH. ALL RIGHTS RESERVED." (none CC). No code URL. Lumen is in Unreal Engine, whose licence is not checked here.
- **What it does**: The opaque final gather of UE5 Lumen.
    - **Screen probes**: placed on the G-buffer every 16 pixels, refined adaptively to 8 and 4 pixels where interpolation fails. Each probe is an 8×8 octahedral map of radiance and hit distance.
    - **Ray guiding**: rays are importance-sampled from the product of the BRDF and the previous frame's probe radiance, using structured importance sampling on the octahedral mip quadtree.
    - **Filtering**: in probe space, 3² probes, which the deck compares to a 48² screen-space filter, with an angle-error weight. Neighbour hit distances are clamped to the probe's own to keep contact shadows.
    - **World radiance cache**: sparse 32×32 probes in camera-centred 3D clipmaps, used for lighting farther than about 2 m. A fixed trace budget sets the cost ceiling: cache-miss probes over the budget are traced at lower resolution, and lighting updates over it are skipped.
    - **Full-resolution pass**: SH3 diffuse integration, a screen-space bent normal for contact shadows, and a temporal filter with a fast-update mode for fast-moving objects. Rough specular reuses the screen probes.
    - **Tracers**: the same gather runs on software ray tracing (per-instance sparse SDF) or hardware ray tracing.
- **Numbers**:
    - PS5, 1080p internal, TSR to 4K, ½ ray per pixel: 3.74 ms in total. World radiance cache 0.53, place probes 0.13, generate rays 0.35, trace 1.07, probe filtering 0.24, interpolate and integrate 0.62, temporal 0.32, bent normal 0.39 ms (slide 102).
    - ⅛ ray per pixel with the caches at 1/32 and 1/128 resolution and no bent normal: 2.15 ms (slide 103).
    - 2 rays per pixel: 4.23 ms on an RTX 2080 Ti (slide 110).
    - Targets quoted: about 100 rays per pixel outdoors and 500+ indoors for good quality, against an affordable ½ (slides 11–14).
    - World probes are supersampled near the camera up to 64×64, "4096 traces" (slide 80).
- **Fit**: `runtime-with-budget`. 2–4 ms on 2020 console and PC hardware, tracer-agnostic.
- **Heliogrim**: S20 [shadows-gi](../topics/shadows-gi/index.md), W20.0, W20.1, W20.3.
    - **Screen-space gather**: this is the most complete published design for the plan's "screen-space gather", with a per-stage cost breakdown. Probe placement on the G-buffer maps onto the visibility-buffer resolve in [render-graph-gpu-driven](../topics/render-graph-gpu-driven/index.md) S15 (inference).
    - **Tracer**: it runs with either tracer, so Q20.1 (SDF, voxels or ray query) can be decided separately from the gather (inference).
    - **World cache**: the world radiance cache is a camera-centred clipmap, not a per-cell grid, so it does not serve the per-cell "probe payloads" in W20.2 (CONFLICT 2).
    - **Not covered**: transparency and fog are lit by "a separate technique" (slide 113), which S20 does not plan yet (gap 3).
    - **Topic page**: [shadows-gi](../topics/shadows-gi/index.md) lists "Lumen (SIGGRAPH 2022)" as unverified. This 2021 talk is the final gather part, now read in full. The SIGGRAPH 2022 Lumen talk on surface cache and tracing is still unread.
    - **Name clash**: the 2026 [Radiance Caching for Differentiable Path Tracing](research-siggraph-2026.md#p3811398) is unrelated. It is a learned hashgrid for inverse rendering.
- **Verdict**: `adopt-candidate` as the reference design for S20's screen-space gather (screen probes, guiding, probe-space filter, bent normal). The world-space layer behind it stays open in W20.0.
- **Locators**: slides 10–20 (problem, irradiance-field and denoiser critique), 22–41 (screen probes, placement, interpolation), 42–55 (importance sampling), 56–64 (filtering), 65–85 (world radiance cache), 86–100 (integration, bent normal, temporal), 101–110 (performance), 113–115 (scope, hybrid tracing, future work).

### Radiance Cascades: A Novel Approach to Calculating Global Illumination [WIP] { #radiance-cascades-sannikov }

- **Citation**: Alexander Sannikov, Grinding Gear Games. "Radiance Cascades: A Novel Approach to Calculating Global Illumination [WIP]". Draft in the JCGT template; volume, issue and year are placeholders ("Vol. vol, No. issue, year"). The file is dated 2024. [research-rendering](research-rendering.md) records it as never published in JCGT.
- **License**: "The Authors provide this document (the Work) under the Creative Commons CC BY-ND 3.0 license" (CC BY-ND 3.0, so quotes are allowed but no derivatives such as edited figures). No code URL.
- **What it does**:
    - **Idea**: splits the radiance field into distance ranges. Cascade *i* stores "radiance intervals" for range [t_i, t_i+1]. Each cascade up has half the probe density per axis and double the angular resolution. The rationale is the "penumbra condition": near a light you need fine spatial resolution, far from it fine angular resolution.
    - **Merging**: merging cascades yields 2^N times the rays of cascade 0, for under twice the cost of cascade 0 (§3, Eq. 21).
    - **Integration**: diffuse integrates by merging all cascades into cascade 0. Specular uses cone queries across cascades (§2.6).
    - **Variants described** (§4):
        - Path of Exile 2's screen-space ("flatland") cascades, traced by screen-space ray marching with 128-bit occlusion bitmasks.
        - A world-space 3D voxel testbed.
        - Precomputed surface cascades.
        - Screen probes that hold world-space intervals traced through an SDF.
- **Numbers**:
    - Radiant 2D: about 30 ms on a "GTX3060" (as printed). The same 12 ms for 2, 102 or 1002 particles, so cost is independent of the scene (§4.1, Fig. 13).
    - PoE2 screen-space GI: 3 ms on a GTX 1050 (Fig. 15).
    - Precomputed surface cascades: under 0.5 ms on an RTX 3060 (§4.4).
    - World-space intervals in screen probes over analytic SDFs: 30–50 ms per frame on an RTX 3060, with 0.1–0.5 s to converge per new view through temporal accumulation (§4.5, Fig. 22).
    - The screen-space PoE2 path is "1 to 2 orders of magnitude faster" than world-space intervals (§4.5).
- **Fit**:
    - Screen-space cascades: `runtime-with-budget`, a cheap near-field or low tier.
    - World-space 3D cascades: `none` at open-world scale as published. The author says storing cascade 0 "is practically equivalent to voxelizing the entire scene", "often a 'dealbreaker' for large-scale scenes" (§5).
- **Heliogrim**: S20, W20.0 and the W20.5 cascade spike.
    - **Supports the plan**: Sannikov says a 3D cascade hierarchy "should be basically a drop-in improvement for any implementation that uses a uniform grid of radiance probes" (§4.3). That matches the plan's single `IndirectDiffuse` interface.
    - **Refines the plan**:
        - The memory limit he names is the problem split cascades (arXiv 2607.20384, sparse hashmap probes) claim to solve, so W20.5 should measure memory per km² as well as ms (inference).
        - Hardware ray tracing of world-space intervals would scale the same but cost "an order of magnitude higher" than screen-space marching (§5). That cuts against relying only on ray query (Q12.2) for a cascade path.
        - Screen-space-only cascades miss off-screen light sources and hidden occluders (§5).
    - **Probe spacing (inference)**: the penumbra condition gives a reasoned rule for trading probe spacing against angular resolution. W20.1 could use it to size DDGI probe spacing and octahedral resolution per cell instead of tuning by hand.
- **Verdict**: `spike`, as W20.5 already plans. The paper confirms that cascades are not the primary bet for streamed open worlds. Screen-space cascades are worth listing as a cheap tier in W20.0.
- **Locators**: abstract; §1, §1.1 (critique of probes, Lumen and GI-1.0, ReSTIR); §2.1–2.6; §2.5.2–2.5.3 (memory scaling); §3; §4.1–4.5; Fig. 13, 15, 21, 22; §5; §6; licence block.

### Radiance Caching with On-Surface Caches for Real-Time Global Illumination { #p3675382 }

- **Citation**: Wolfgang Tatzgern, Alexander Weinrauch, Pascal Stadlbauer, Joerg H. Mueller, Martin Winter, Markus Steinberger. Proc. ACM Comput. Graph. Interact. Tech. 7, 3, Article 38 (July 2024), 17 pages. <https://doi.org/10.1145/3675382>
- **License**: "This work is licensed under a Creative Commons Attribution International 4.0 License." (CC BY 4.0). No code URL. It is built on NVIDIA Falcor.
- **What it does**: A two-level radiance cache stored in texture space ("on-surface caches", OSC), with no screen-space or world-space cache.
    - **Texture space**: each mesh gets pre-generated, non-overlapping UV "islands". 2×2 texel blocks are allocated on demand at a mip level, and a triangle-ID cache maps texels back to geometry.
    - **Primary cache**: one entry per visibility-buffer pixel's surface. It stores 8×8 incoming radiance and hit distance, converted to SH for diffuse or BRDF-sampled for glossy.
    - **Secondary cache**: fixed patches of about 20–30 cm at ray hits. It stores 8×8 outgoing radiance, and the entries sample each other, which gives multi-bounce GI.
    - **Updates and filters**: a quarter of the texels are refreshed per frame. The temporal filter needs no reprojection, and spatial filtering stays within an island. Direct light at hits uses ReSTIR.
    - **Sharing**: multiple viewers share the caches.
    - **Entry size**: 1134 B (primary) and 1076 B (secondary).
- **Numbers**: RTX 3090 Ti, 1920×1080, path-traced references from AMD Capsaicin (§4).
    - Totals against AMD GI-1.0 (Table 1, other columns garbled):

        | Scene | OSC | GI-1.0 |
        |---|---|---|
        | PicaPica | 1.45 ms | 1.78 ms |
        | Sponza | 2.18 ms | 2.23 ms |
        | FlyingWorld | 1.72 ms | 1.82 ms |
        | Bistro Exterior (slower) | 2.64 ms | 2.56 ms |

    - FLIP against the path tracer: 0.063–0.153 for OSC against 0.073–0.256 for GI-1.0 across the four scenes (Fig. 15).
    - Cache memory per viewer: Table 2's row labels are garbled; the cells range from 32 to 456 MB.
    - Converges within about 16–32 frames after a light switch (Fig. 8).
- **Fit**: `runtime-with-budget` with hardware ray tracing. It needs a unique-UV island bake at import.
- **Heliogrim**: S20, with dependencies on S49 (import) and S18 ([micropolygon](../topics/micropolygon/index.md)).
    - **What fits**: it removes probe leaking without heuristics and keeps state on surfaces, so it suits the visibility buffer of S15.
    - **Conflicts with S18 (inference)**:
        - It needs a UV-island atlas per mesh, which the plan's import has no step for.
        - Its triangle-ID cache assumes fixed triangles, while S18 cluster-DAG LOD switches triangles per view. Caches on a mesh whose LOD changes are not addressed.
        - The Bistro foliage slowdown (§4.2, §5) points the same way for S25 foliage.
    - **Multi-viewer sharing** has no consumer: the plan's servers run a null render device ([build-and-deploy](../topics/build-and-deploy/index.md)), and split-screen is not planned.
    - Its secondary cache is a cheaper alternative to GIBS surfels when there is a UV atlas, and a texture-space counterpart to Lumen's world cache (inference).
- **Verdict**: `watch`. The quality numbers are strong, but the UV-island requirement and the interaction with cluster LOD go against the micropolygon pipeline. Revisit if S18 keeps a fixed proxy mesh per instance for GI.
- **Locators**: abstract; §1; §3–3.6; Fig. 4–11; §4–4.4; Tables 1–2 (partly garbled); Fig. 15; §5; licence block.

### Global Illumination based on Surfels (GIBS) { #gibs-surfels-2021 }

- **Citation**: Henrik Halen (EA SEED), Kyle Hayward (Frostbite), with Andreas Brinck and Xiangshun Bei (EA Ripple Effect). "Global Illumination based on Surfels". SIGGRAPH 2021 (folder "siggraph 2021"; the extracted text is the speaker notes only). The base algorithm is by Tomasz Stachowiak (PICA PICA, 2018).
- **License**: None printed in the speaker-notes text (treat as all rights reserved). No code URL.
- **What it does**: Indirect diffuse GI that combines hardware ray tracing with surfels. It needs no precomputation, no special meshes and no UV sets.
    - **Spawning**: surfels spawn from the G-buffer in 16×16 tiles wherever coverage is low. They are sized to stay roughly constant in screen space, and recycled from a fixed GPU pool with a heuristic based on age, distance and live count.
    - **Moving geometry**: surfels follow geometry through a per-pixel transform ID and a global transform buffer. Skinned meshes use only the bone with the highest weight.
    - **Lookup**: a uniform grid near the camera plus trapezoidal grids along each axis farther out.
    - **Leaks**: a 4×4 radial depth function per surfel, tested with Chebyshev's inequality as in VSM and DDGI.
    - **Rays**:
        - Each surfel requests rays according to its variance and recency, and a global ray budget is split in proportion to the requests.
        - A 6×6 radiance map per surfel guides ray directions.
        - Rays are binned for coherence.
        - Neighbouring surfels share irradiance when variance is high.
    - **Many lights at hits**: stochastic lightcuts or reservoir sampling.
    - **Transparents**: SH probes in a camera-centred 3- to 4-level clipmap, with blue-noise dithered level selection.
- **Numbers**: PS5 at 4K output, screen-space passes at 1080p, measured from an empty surfel scene to convergence (worst case).
    - Plants vs Zombies town centre with sun only: "roughly 7ms total".
    - 1400-light stress test: still about 11 ms once convergence has started, with a 1M-ray budget.
    - Surfel filtering: about 0.2 ms.
    - Clipmap probe sampling at 900p: about 0.2 ms.
    - The talk calls the work in progress.
- **Fit**: `runtime-with-budget`. Needs hardware ray tracing, which Q12.2 now guarantees.
- **Heliogrim**: S20; S15 (visibility buffer instance IDs and the `GpuSceneTables` transforms give the transform-ID path; inference); S18 and S25 (over-spawn); QSG.7 (many lights).
    - **Matches the plan**: a world-space persistent cache on surfaces without bakes, and a "per-frame ray budget" like S20's. Its variance-driven allocation is a concrete design for that budget.
    - **Limits the talk names**:
        - Procedural geometry respawns surfels all the time.
        - High-detail geometry over-spawns. That matters for S18 micropolygon scenes and S25 foliage.
    - **Transparents**: its clipmap probes are a ready pattern for the transparent and fog path that S20 lacks (gap 3).
    - **Correction**: [research-rendering](research-rendering.md) lists the authors as "Halen, Wright et al.". Wright is not on this talk.
- **Verdict**: `watch`, as a W20.0 candidate for the world-space layer behind a screen gather. Three parts are adopt-candidates whatever cache wins: the variance-driven ray budget, the radial depth leak test and the clipmap probes for transparents.
- **Locators**: notes on spawning, transform IDs, recycling, acceleration structure, radial depth, integrator, ray budget, guiding, irradiance sharing, ray binning, many lights, transparency clipmaps, performance, future work (whole text read).

### BRDF Importance Sampling for Polygonal Lights { #p3450626-3459672 }

- **Citation**: Christoph Peters. ACM Trans. Graph. 40, 4, Article 140 (August 2021), 14 pages. <https://doi.org/10.1145/3450626.3459672>
- **License**: "© 2021 Copyright held by the owner/author(s). Publication rights licensed to ACM. This is the author's version of the work. It is posted here for your personal use. Not for redistribution." (ACM copyright, no CC). Code: "The supplemental includes the complete source code of our real-time renderer"; no URL in the text.
- **What it does**: GPU-friendly sampling of convex polygonal area lights.
    - **Diffuse**: projected-solid-angle sampling, by splitting the polygon into sectors and inverting the distribution with an iteration that needs 2 steps. It gives "almost no variance outside of penumbrae" for Lambertian emitters.
    - **Specular**: the same machinery samples the polygon in proportion to an LTC (linearly transformed cosine).
    - **Combining them**: a "clamped optimal MIS" weighting.
    - **Also new**: a faster, more stable solid-angle sampler, and a biased variant without iteration.
    - **Supported**: shadows, textured emission, IES profiles and portals.
    - **The author's renderer**: Vulkan, `VK_KHR_ray_query` shadow rays, a 32-bit visibility buffer and the Frostbite BRDF (§6.1).
- **Numbers**: RTX 2080 Ti (§6.6).
    - Full frame times at 1440², 2 samples per pixel (Fig. 1):
        - Solid angle plus BRDF sampling: 0.74 ms.
        - Projected solid angle plus BRDF sampling: 0.91 ms.
        - Projected solid angle plus LTC with clamped optimal MIS: 1.47 ms.
    - The text gives these comparisons; Table 1's columns are misaligned in the extraction and are not quoted:
        - The new solid-angle sampler is 20–55% faster than Arvo's for many samples.
        - The projected sampler is about 2× faster in the decentral case and about 4× in the central case.
        - The biased variant halves the cost per sample in the decentral case and is 2–4× slower than solid-angle sampling.
- **Fit**: `runtime-with-budget`, for the ray-query tier. The author's stack matches Heliogrim's: Vulkan, ray query and a visibility buffer.
- **Heliogrim**: S19 W19.4 ("ray-query shadows for area lights"), S16 lighting resolve, S20 (the paper's sampling for lights hit by GI rays is inference).
    - **Unplanned**: the plan names area-light shadows but no area-light type, LTC shading or light-sampling method (gap 2).
    - **Prerequisite**: W19.4 needs a polygonal or rect light type first.
    - **Raster tier (inference)**: closed-form LTC shading (Heitz 2016, cited here, not read) would serve the raster tier, with this paper's samplers for ray-query shadows.
- **Verdict**: `watch`. It becomes the adopt-candidate for W19.4 once area lights are a planned light type.
- **Locators**: abstract; §1; §2; §3.1, §3.7 (overview); §4.3; §5; §6.1–6.6; Fig. 1, 10, 12; Table 1 (garbled); §7; copyright block.

### Radiance Cascades: A Novel High-Resolution Formal Solution for Multidimensional Non-LTE Radiative Transfer { #radiance-cascades-dexrt }

- **Citation**: C. M. J. Osborne, A. Sannikov. RAS Techniques and Instruments (RASTI) preprint, 27 August 2024. arXiv:2408.14425v1 [astro-ph.SR].
- **License**: "© 2024 The Authors"; no licence statement printed (treat as all rights reserved). Code: DexRT, <https://github.com/Goobley/DexRT/>, "under the Apache-2.0 license" (§1.2).
- **What it does**:
    - **Theory**: restates radiance cascades and the penumbra criterion for solar radiative transfer.
    - **Ringing**: names a ringing artefact, energy errors where cascades meet, caused by parallax between probes of adjacent cascades (§2.5). It describes the "bilinear fix": each interval is traced to the four child probes' start points. That costs 4× the rays on every cascade except the last, and it also reduces leaking through thin occluders.
    - **Interpolation**: in 3D, each sample needs 8 samples from the next cascade, and a simplex layout might reduce that (§2.6).
    - **Extensions**: describes interval extension by merging.
    - **Implementation**: DexRT is a GPU implementation in C++ (§3).
- **Numbers**:
    - Worst-case ringing error: "slightly over 10%". Typically under a few per cent in realistic models (§2.5, Fig. 6).
    - GPU against CPU: the formal solution is 80× faster on an RTX 4070 than on an i7-13700, at 2× the power (§3.6).
    - Prominence model: 3072×2048 voxels, 6 cascades, 185 GPU hours on an RTX A6000, 18.5 GB of GPU memory (§4.5).
- **Fit**: `none` at runtime. At most `editor/audit` as a reference implementation and artefact catalogue for the cascade spike.
- **Heliogrim**: W20.5 only.
    - **Spike reference (inference)**: the bilinear fix and its 4× ray cost are the known fix for cascade ringing and leaking. A W20.5 spike should measure with and without it.
    - **Code**: DexRT's Apache-2.0 code can be read as a reference, but it is a 2.5D astrophysics solver, not a renderer.
- **Verdict**: `skip` for the engine. Keep it as a reading reference for W20.5.
- **Locators**: abstract; §1.2; §2.5–2.6; Fig. 6–8; §3.6; §4.5.

## Materials, shading and light transport

### Physically Based Rendering in Filament and the Filament Materials Guide { #filament }

- **Citation**: Romain Guy, Mathias Agopian. "Physically Based Rendering in Filament" (the Core document; revision table runs from 3 August 2018, first public version, to 20 February 2019, cloth shading) and "Filament Materials Guide" (no date printed). Google Filament project documentation, HTML as saved, "formatted by Markdeep 1.13". No DOI. Treated as one entry: the Core document gives the models and derivations, the Materials Guide gives the shipped parameter set and material flags.
- **License**: none printed. The only statement is "This document is part of the Filament project. To report errors in this document please use the project's issue tracker." The Filament repository is commonly listed as Apache-2.0, but that was not checked here and the saved pages carry no licence, so it is `unverified`. Treat the text, figures and listings as all rights reserved: summarise, do not copy the GLSL listings (inference, not legal advice). Code: the Filament engine itself; no URL in the saved text.
- **What it does**: A complete, written-down realtime PBR model with the reasons for each choice. The parts that matter here:
    - **Standard model** (Core §4.1 to §4.6): Cook-Torrance specular with GGX D, height-correlated Smith-GGX visibility V and Schlick F; Lambert diffuse. Burley diffuse is shown but rejected for cost, and the text notes it is not energy conserving (§4.5).
    - **Energy compensation** (Core §4.7.2, "Energy loss in specular reflectance"): explains the darkening of rough metals under single scattering and shows it with a white furnace (Fig. 13 to 16). It presents Kulla and Conty 2017, then adopts the simpler form from Lagarde and Golubev 2018, credited to Turquin: scale the single-scattering lobe by 1 + f0 (1/r − 1), where r is stored in the DFG lookup table that image-based lighting already uses. The text calls the cost negligible. §5.3.4.7 gives the matching multiscatter DFG LUT for the IBL path and says the analytic DFG approximations (Karis, Narkowicz) are not compatible with the compensation term.
    - **Layers** (Core §4.9 to §4.12): clear coat as a second isotropic dielectric GGX lobe with the cheaper Kelemen visibility and energy loss through the coat; anisotropy with GGX-anisotropic D and the Kulla 2017 roughness mapping; cloth with the Ashikhmin velvet NDF or the Estevez-Kulla "Charlie" sheen NDF, the Neubelt visibility term, no Fresnel, and a third DFG LUT channel for the cloth IBL (revision of 20 February 2019). The subsurface model sections are `[TODO]`.
    - **Shipped parameter set** (Materials Guide §3): lit, subsurface, cloth, unlit and legacy specular-glossiness models. Layer order from outside in is clear coat, sheen, second specular, specular, diffuse (§3.1). The lit model also has iridescence (thin film), retroreflection, diffuse transmission, refraction with absorption, thickness and dispersion, bent normals and a clear-coat normal (§3.2).
    - **Specular anti-aliasing** (Materials Guide §4.2.38 to §4.2.40): a per-material `specularAntiAliasing` flag with a screen-space variance (default 0.15) and a clamping threshold (default 0.2). The guide describes the effect, not the algorithm, and the Core document's anti-aliasing chapter (§7) is `[TODO]` ("geometric AA (normals and roughness)"). Normal mapping in Core §5.7 covers only detail-map blending (reoriented normal mapping, UDN), not normal-map filtering.
    - **Occlusion** (Core §5.6; Materials Guide §4.2.36, §4.2.37): Lagarde's specular occlusion from AO and roughness, pre-baked micro-occlusion below 2% reflectance, multi-bounce AO, and a `bentNormals` specular AO option.
    - **Light units and camera** (Core §5.1, §5.2.6, §8.1): photometric units per light type (directional in lux; point, spot and area in lumen; photometric IES in candela; IBL in cd/m², Table 10), validation with a light meter (§5.1.1), a physical camera reduced to EV100, saturation-based exposure normalisation, and pre-exposed lights so the shading path can run in half precision (§5.2.6).
    - **Light path** (Core §8.4 and annex §9.8): clustered forward shading over "froxels" with exponential depth slices and a special first slice to stop half the slices landing in the first few metres (Fig. 82, 83). Light assignment runs on the GPU as a compute pass (one workgroup per froxel, sphere and cone tests against froxel planes) or on the CPU by rasterising each light into froxels, which the text says culls tighter. Fragments find their froxel with a log2 depth slice and fetch a per-froxel light list.
    - **Validation** (Core §8.5): a false-colour "luminance stops" debug tone map in scene-referred space, and reference renderings against Mitsuba.
- **Numbers**: the document has few measurements and they are the authors'.
    - A deferred G-buffer for their default material would be 160 to 192 bits per pixel; this bandwidth is the stated reason for choosing clustered forward (§8.4).
    - The froxel shading listing caps lights at 16 per froxel (`MAX_LIGHT_COUNT 16`, Listing 44). The tile example is 80 × 80 px tiles on 1280 × 720 (Fig. 77), and the near-plane example puts 8 of 16 slices in the first 5 m (§8.4.1).
    - Mitsuba comparison at 2048 × 1440, 256 samples; the remaining differences are put down to the RGBM probes, Lambert diffuse, the split sum and the analytic DFG (§8.5.2).
    - Light intensities in real scenes range from about 800 lm for a household bulb to 120,000 lx for sun and sky (§5.1).
    - Materials Guide feature levels: 9 textures per material at levels 1 and 2, 12 at level 3 (Table 15).
- **Fit**: `runtime`. Every model is built for mobile GPUs, so it fits a desktop budget with room left over (inference).
- **Heliogrim**: S16 ([materials-post](../topics/materials-post/index.md), W16.1, W16.2), S23 (exposure), S15/S19 (light culling, QSG.7), S21 (froxels), S26 (harness). What it closes, section by section:
    - **Energy compensation, the open decision "Kulla and Conty or Turquin"** ([materials-post](../topics/materials-post/index.md) open decisions; [2026 gap 2](research-siggraph-2026.md#gaps-in-the-plan-these-papers-expose)): closed as a reference design by Core §4.7.2 and §5.3.4.7. Filament picks the Turquin form and stores it in the DFG LUT. Heliogrim already has a `brdfLut` in its IBL ([shadows-gi](../topics/shadows-gi/index.md) current state), so the change is a different LUT bake plus one scale per lobe (inference). The primary Kulla-Conty and Lagarde-Golubev sources are still unopened; Filament is a secondary citation of both.
    - **Specular anti-aliasing and normal-map filtering** ([2022 to 2025 gap 7](research-siggraph-2022-2025.md#gaps-in-the-plan-these-papers-expose)): only partly closed. Filament gives the material-level contract (on/off, variance, threshold, defaults; Materials Guide §4.2.38 to §4.2.40) but not the algorithm, and it says nothing about Toksvig- or LEAN-style normal-map prefiltering at cook time. The `roughness-prefilter` and `normal-blending` tool pages appear in the saved navigation but their text was not part of the extraction.
    - **Clear coat, anisotropy, cloth and sheen**: Core §4.9, §4.10, §4.12 give a cheap model for each. The plan's layer set (base, clearcoat, sheen, subsurface; Q16.1) has no anisotropy, and Filament's subsurface model is `[TODO]`, so the subsurface layer still has no source.
    - **Baseline BRDF set**: yes, S16 should adopt Filament's standard model plus the multiscatter LUT, clear coat and Charlie sheen as the base-layer baseline for W16.1 (inference). The plan already says the existing shaders are "a single-layer metal-roughness model with IBL", which is the same model family, and Filament gives the missing pieces in one consistent set. Two deliberate deviations to decide in W16.1: Lambert against a roughness-aware diffuse (Filament's choice is a mobile cost call, and its "energy gain in diffuse" section is `[TODO]`), and the fast visibility approximation, which the text itself calls "mathematically wrong" and fit for mobile (§4.4.2). Q16.2 makes OpenPBR the naming reference; Filament's parameter names follow its own and glTF-like conventions, so the importer mapping table needs a Filament column only if Filament materials are imported (inference).
    - **Light units, exposure, pre-exposure**: the plan sets emissive in nits and a histogram exposure pass (W23.1) but chooses no unit for lights and no camera model (checked by grep, see gaps). Filament's Table 10 and EV100 camera are a ready convention; pre-exposure matters if Heliogrim shades in fp16 (inference).
    - **Local-light culling** (QSG.7, [shadows-gi](../topics/shadows-gi/index.md) open decisions, [2026 gap 1](research-siggraph-2026.md#gaps-in-the-plan-these-papers-expose)): §8.4 and §9.8 are a full froxel clustered-culling design, GPU and CPU variants, with a per-froxel light cap that works as a lights-per-pixel budget. Filament uses it with forward shading because of G-buffer bandwidth. Heliogrim decided the opposite in Q15.2 (thin G-buffer from the visibility buffer; transparency forward). The plan wins: the per-froxel light list is independent of that choice and serves both the deferred resolve and the S22 forward pass (inference). S21 already plans a froxel volume with exponential slices and a 2 km far plane (Q21.1); a light grid and a fog grid can share the slice function but probably not the resolution (inference; see QSG.15). The glossary already lists light culling as an async-compute candidate (Q14.1).
    - **Validation**: the white furnace test (§4.7.2) and the luminance-stops view (§8.5.1) are cheap goldens for the [GPU test harness](../topics/quality-and-process/gpu-test-harness-design.md), whose stated purpose is getting BRDF functions right. "Furnace" appears nowhere in the plan (grep).
    - Not covered: area lights (§5.2.4) and static lighting (§5.4) are `[TODO]`; colour spaces are `[TODO]` (§8).
- **Verdict**: `adopt-candidate` as the reference design for the S16 base layer (standard model, multiscatter DFG compensation, clear coat, Charlie sheen, anisotropy), the light-unit and EV100 convention, and the froxel light-list design behind QSG.7. Not a source for subsurface, area lights or the specular AA algorithm.
- **Locators**: Core: About, Overview; §4.1 to §4.12 (Listings 1 to 10, 13, 17, 18; Fig. 12 to 16; eq. 23 to 31); §5.1, §5.1.1, §5.2.6 (Listings 24, 25); §5.3 DFG (Table 15 there, §5.3.4.7, Listings 29, 30); §5.6.2; §5.7; §7; §8.1.1 to §8.1.3; §8.4, §8.4.1, §8.4.2 (Listing 44); §8.5, §8.5.1, §8.5.2; §9.8; Revisions; Bibliography. Materials Guide: About, Overview, §3.1, §3.2 (Table 1), §4.2.2 (Table 15), §4.2.36 to §4.2.40. Not read: §5.3 IBL processing in detail, §6 fog, §8.2 to §8.3, §9.1 to §9.7, Materials Guide §4.3 onward.

### SpongeCake: A Layered Microflake Surface Appearance Model { #spongecake }

- **Citation**: Beibei Wang, Wenhua Jin, Milos Hasan, Ling-Qi Yan. Printed reference: "1, 1 (July 2022), 17 pages. https://doi.org/10.1145/nnnnnnn.nnnnnnn" (template placeholders; no journal or DOI printed). The owner's folder lists it as 2023; the final venue and DOI were not checked.
- **License**: none printed (no copyright or permission block in the extracted text). Treat as all rights reserved. No code URL.
- **What it does**: A layered BSDF where every layer is a volumetric medium of microflakes (SGGX or other phase functions) with no reflecting or refracting interfaces between layers, apart from an optional substrate. Without interfaces, single scattering has an exact analytic solution for any number of layers, for reflection and transmission. Multiple scattering is approximated by one extra single-scattering lobe with changed parameters plus a Lambertian lobe. A small MLP (three hidden layers of 128) predicts those parameters as a preprocess, not at render time, unless materials are procedural (§5, §7). Normal-map-like effects come from mapping flake orientations, which avoids the usual black artefacts of normal maps. It covers plastics, varnished wood, cloth and leaves.
- **Numbers**: Mitsuba on a 2.20 GHz Intel i7 (40 threads), 32 GB (§6).
    - Single scattering costs about the same as a microfacet BRDF; adding multiple scattering doubles it; each layer adds a lobe (§6).
    - Varnished wood, three layers: 15.76 s single only, 32.74 s with multiple scattering (MSE 7.88e-5); Guo et al. 2018 at equal time MSE 4.57e-4, and 10.06 min at 1024 spp (Fig. 19).
    - Network training on an RTX 2080 Ti: 4 h for one layer, 10 h for two (§5).
    - White furnace: single scattering passes; the approximated multiple scattering is "almost constant" (Fig. 21).
- **Fit**: `runtime-with-budget` in principle; evaluation is analytic and the authors say it ports to raster or GPU, but there are no realtime measurements (inference). The parameter-mapping network is `bake`.
- **Heliogrim**: S16 ([materials-post](../topics/materials-post/index.md)). It would cover what Filament leaves thin: cloth beyond a sheen lobe, thin translucent leaves (forward-scattered back-lighting that a Lambert transmission lobe cannot produce, Fig. 18), and coated wood. Volumetric layers cannot refract (§7), so glass coats still need a microfacet interface. The network is trained in PyTorch, which touches QSG.5 (C++ only); a baked parameter table per layer count would avoid a runtime network (inference). Compare the knit rendering entry on the [2022 to 2025 page](research-siggraph-2022-2025.md#p3731184) for cloth, and [microfacet theory for non-uniform heightfields](#p3588432-3591486), which cites SpongeCake as related work.
- **Verdict**: `watch`. Revisit if the Filament cloth and diffuse-transmission models fail the S16 quality bar for foliage or fabric.
- **Locators**: abstract; §1; §3.3; §4.1, §4.4; §5 (Fig. 5, 6); §6 (Fig. 7, 8, 18, 19, 21); §7.

### Microfacet theory for non-uniform heightfields { #p3588432-3591486 }

- **Citation**: Eugene d'Eon, Benedikt Bitterli, Andrea Weidlich, Tizian Zeltner. SIGGRAPH '23 Conference Proceedings, August 6-10, 2023, Los Angeles, 10 pages. <https://doi.org/10.1145/3588432.3591486>
- **License**: "© 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM. This is the author's version of the work. It is posted here for your personal use. Not for redistribution." (ACM copyright, no CC). No code URL; pseudocode in the supplemental.
- **What it does**: Extends Smith microfacet theory to surfaces whose roughness or material changes with height, such as eroded or damaged surfaces. It models the surface as layered Smith volumes and adds a symmetric NDF blend with importance sampling and a new asymmetric blend. Unlike a linear blend of two BSDFs, the asymmetric surface changes appearance at grazing angles and silhouettes: whichever roughness sits on top dominates there. Evaluation is a stochastic random walk, made bidirectional for variance.
- **Numbers**: Mitsuba; about 20% slower than a single-NDF BSDF with multiple scattering, comparable to a linear blend (§5). Accuracy is shown against surface traces for the first three scattering orders (Fig. 13). No hardware is stated.
- **Fit**: `none` at runtime (stochastic evaluation). At most `editor/audit`, as ground truth.
- **Heliogrim**: S16. Its useful result for a realtime engine is a negative one: when the smoother roughness is on top, a linear blend of two lobes looks "visually very similar" and differs only near grazing angles (§5). That supports a two-lobe specular like Filament's second-roughness lobe ([Filament](#filament)) for wear and damage, instead of anything new (inference). Same topic (multiple scattering in Smith microsurfaces) as the [2026 multi-bounce Smith entry](research-siggraph-2026.md#p3811194), which is also offline.
- **Verdict**: `skip` for the engine.
- **Locators**: abstract; Fig. 1, 7, 10 to 13; §1; §3.2; §5; §6 limitations.

### A Sparse Non-parametric BRDF Model { #p3533427 }

- **Citation**: Tanaboon Tongbuasirilai, Jonas Unger, Christine Guillemot, Ehsan Miandji. ACM Transactions on Graphics, 2022, pp. 1-18. 10.1145/3533427 (as printed on the HAL cover page, hal-03654734, submitted 28 April 2022; the inner ACM reference still has placeholder volume and DOI). <https://doi.org/10.1145/3533427>. The owner's folder lists it as SIGGRAPH 2023; not checked.
- **License**: ACM permission notice and "© 2022 Association for Computing Machinery." The HAL cover says "HAL Authorization". No CC statement (ACM copyright, no CC). No code URL.
- **What it does**: Represents measured, isotropic BRDFs (MERL, DTU, RGL-EPFL) as sparse coefficients over an ensemble of learned tensor dictionaries. The ensemble is trained once and then fits unseen materials. A model-selection step picks the dictionary and data transform per BRDF. BRDFs can be interpolated in coefficient space.
- **Numbers**:
    - About 9.75 dB higher rendering SNR on average than the previous state of the art (abstract). Per material at matched storage, against Bagher et al. 2016: gold-metallic-paint2 48.29 dB against 29.77 dB; red-metallic-paint 52.70 dB against 34.06 dB (Fig. 2). The Table 3 rows are misaligned in the extraction and are not quoted.
    - 262 coefficients per colour channel match the storage of Bagher's 362 (§4). The 32-dictionary ensemble needs 5.93 MB at 4 bytes per element (§3).
    - Training about 11 h on 40 cores at 2.4 GHz; model selection about 61 s per BRDF and a full 4,374,000-element reconstruction 17 s on 16 cores at 3.8 GHz (§4). A GPU version is left to future work (§5).
- **Fit**: `none`. Heliogrim's materials are parametric and artist-authored, and measured BRDFs are not in the plan.
- **Heliogrim**: S16 only if measured materials were ever wanted, which no page proposes. Isotropic only (§5).
- **Verdict**: `skip`.
- **Locators**: HAL cover; abstract; §1; §3 (storage line); §4; Fig. 2; §5; §6.

### Monte Carlo Estimators for Differential Light Transport { #p3450626-3459807 }

- **Citation**: Tizian Zeltner, Sébastien Speierer, Iliyan Georgiev, Wenzel Jakob. ACM Trans. Graph. 40, 4, Article 78 (August 2021), 16 pages. <https://doi.org/10.1145/3450626.3459807> (author's version, revision 2, 15 Sept 2021).
- **License**: "© 2021 Copyright held by the owner/author(s). Publication rights licensed to ACM. This is the author's version of the work. It is posted here for your personal use. Not for redistribution." (ACM copyright, no CC). No code URL in the text.
- **What it does**: A taxonomy of Monte Carlo estimators for derivatives in differentiable rendering: "detached" against "attached" sampling, how MIS weights combine with each, differential BSDF sampling strategies, and a reparameterised radiative-backpropagation method for directly visible discontinuities. The authors recommend attaching or detaching an estimator and its MIS weights together (§3.3.6).
- **Numbers**: Mitsuba 2 on an NVIDIA TITAN RTX with OptiX 7.2 (§6). The comparison of the 21 estimator combinations is in the supplement, which was not read.
- **Fit**: `none` at runtime. It informs `editor/audit` tooling only.
- **Heliogrim**: No system. It would matter only to a material-fitting or inverse-rendering tool in S49, the same niche as [Practical Inverse Rendering](research-siggraph-2022-2025.md#p3730855) (`watch` there), and QSG.5 currently keeps such tools out of the pipeline.
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §3.1 to §3.3.6; §6 (setup paragraph); §7.

### A Generic Framework for Physical Light Transport { #p3450626-3459791 }

- **Citation**: Shlomi Steinberg, Ling-Qi Yan. ACM Trans. Graph. 40, 4, Article 139 (August 2021), 20 pages. <https://doi.org/10.1145/3450626.3459791>
- **License**: "© 2021 Copyright held by the owner/author(s). Publication rights licensed to ACM. This is the author's version of the work. It is posted here for your personal use. Not for redistribution." (ACM copyright, no CC). No code URL.
- **What it does**: A global light transport theory for partially coherent light that stays consistent with Maxwell's equations and reduces to classical radiometric transport. Coherence changes with propagation, surface interaction and scattering in media, which decides whether diffraction from scratches or brushed metal is visible. A proof of concept uses a patched Mitsuba bidirectional path tracer.
- **Numbers**: Fig. 1 took about two days to render on "a modern personal computer" and still shows residual noise (§8.4). Paths must be traced from the light sources, because coherence depends on the source (§8.4).
- **Fit**: `none`.
- **Heliogrim**: No system. Wave effects in S16 stop at Filament-style thin-film iridescence ([Filament](#filament), Materials Guide §3.2.16).
- **Verdict**: `skip`; offline optics theory.
- **Locators**: abstract; Fig. 1; §1; §8.4; §9.

## Geometry, meshes and virtualised geometry

### A Deep Dive into Nanite Virtualized Geometry { #nanite-deep-dive }

- **Citation**: Brian Karis, Rune Stubbe, Graham Wihlidal (Epic Games). "Nanite: A Deep Dive". SIGGRAPH 2021 Advances in Real-Time Rendering in Games course. Slide deck with speaker notes and "Bonus" notes, 85 references. No DOI.
- **License**: none printed. The only rights line is an image credit ("© 2015, Yasutoshi Mori"). Treat as all rights reserved; summarise in our own words. Code: the notes say "The full source code is available in the UE5 early access release" (Unreal Engine EULA, not open source; not a vendoring option under [Q48.1](../decisions/questions.md), inference).
- **What it does**: The full design of UE5's virtualised geometry, from build to frame:
    - Build: leaf clusters of 128 triangles by graph partitioning of the mesh dual (minimise boundary edges, strict size cap coerced with slack and fallbacks); then per level, group adjacent clusters by partitioning the cluster graph (edge weight = shared edges, extra edges for nearby islands, METIS), merge, simplify the group to half with QEM edge collapse and locked group boundary, split back into 128-triangle clusters. Alternating group boundaries make the result a DAG and stop locked edges collecting dense cruft.
    - LOD: a cluster draws when its parent's projected error is above the threshold and its own is below. That test is local, so it runs in parallel, but only if error and bounds are forced monotonic (parent ≥ child) at build. All clusters of a group store the same error and sphere so they always decide alike. No geomorphing: the error target is below one pixel and TAA hides the switch.
    - Culling: a BVH8 over groups keyed by ParentError (not the DAG) walked in one dispatch by persistent threads with an MPMC queue; cluster culling shares the shader to fill idle lanes. Two-pass occlusion tests the clusters selected this frame against the previous HZB with previous transforms, then retests the occluded ones against the new HZB. Cone backface culling was found not worth it.
    - Raster: per cluster, software or hardware. The software rasteriser is one thread per vertex then one per triangle, a plain half-space loop (scanline variant when a row spans more than 4 pixels), writing 64-bit `InterlockedMax` of {30-bit depth, 27-bit visible cluster, 7-bit triangle}. The hardware path writes the same atomics to the same UAV with no depth target, and follows the API raster rules exactly so the two paths do not crack.
    - Materials: visibility buffer decoded per pixel; 2021 console path used a material-ID depth buffer with depth-equal quads over an 8x4 tile grid, and the notes say it will likely move to compute. Analytic UV derivatives are propagated through the material graph by the chain rule.
    - Streaming: the unit is a cluster group; fixed 128 KB pages filled at cluster granularity with groups split over consecutive pages; a root page always resident; the whole culling hierarchy (metadata) always resident so a new object requests all needed levels at once; requests with LOD-error priority come from the culling pass (shadow views at lower priority), are read back by the CPU, which adds missing DAG parents, evicts, installs parents before children and patches pointers.
    - Compression: a bit-packed memory format with a per-cluster vertex format and a separate LZ-friendly disk format, transcoded on the GPU. Positions are quantised to an object-space power-of-two grid (not normalised to bounds) so modular pieces share vertices. Tangents are implicit from UV gradients.
    - Also: virtual shadow maps through a multi-view Nanite pass, visibility-buffer impostors for tiny instances, and an explicit list of what 2021 Nanite does not do.
- **Numbers**: one demo frame and one dataset; hardware is not stated on the performance slide.
    - Frame: about 2496x1404 upsampled to 4K. Culling plus raster to a complete visibility buffer about 2.5 ms; material pass to G-buffer about 2 ms ("Performance" slide). Main pass ClusterCull 406 µs, Rasterize 1148 µs; post pass ClusterCull 102 µs, Rasterize 183 µs; BuildHZB 99 µs (other cells of that slide are garbled).
    - 25,041,711 triangles and 199,420 clusters rasterised, against "over a billion" for the UE4 path. Visible clusters: 184,828 software vs 6,686 hardware in the main pass, 7,370 vs 536 in the post pass ("Pipeline numbers"). That is about 96% software (our arithmetic).
    - Software raster about 3x faster than their fastest primitive-shader path on average; clusters with triangle edges under 32 pixels go to software ("Software Rasterization", "Scanline software rasterizer").
    - Persistent-thread culling: 10 to 60% saving, typically about 25%, over one dispatch per level.
    - Lumen in the Land of Nanite: 433M input triangles, 882M Nanite triangles; raw 25.90 GB, memory format 7.67 GB, LZ-compressed memory format 6.77 GB, disk format 4.61 GB; 5.6 B per Nanite triangle and 11.4 B per input triangle, about 10.9 MB per 1M input triangles on disk (Kraken level 5). Memory format works out to about 8.7 B per Nanite triangle (our arithmetic).
    - Index data about 17 bits per triangle in memory, about 5 bits on disk; about 30% of vertices coded as references to the same or parent pages; GPU transcode about 50 GB/s on PS5.
    - Page slack about 1 KB, about 1% of a 128 KB page. Groups are 8 to 32 clusters, clusters up to about 2 KB.
    - Fixing the scale normalisation of the error metric made triangle counts near constant across scenes; the statue room went from 2 to 3x the cave's cost to equal (Bonus notes, "Error metric").
    - Impostors: 12x12 directions of 12x12 px, 8:8 depth and triangle ID, 40.5 KB per mesh, always resident. Instance memory: 10M float4x3 transforms = 457 MB.
    - Multi-view: up to 100x faster than one Nanite call per shadow view in extreme cases. Shadow LOD bias defaults to 2 pixels.
    - Ray tracing note: hardware triangle formats plus BLAS are 3 to 7x the size of the Nanite memory format.
- **Fit**: `runtime` (selection, culling, raster, materials, streaming) and `bake` (clustering, DAG build, encoding).
- **Heliogrim**: S18 [micropolygon](../topics/micropolygon/index.md) and its [work page](../topics/micropolygon/work.md), with S15 [render-graph-gpu-driven](../topics/render-graph-gpu-driven/index.md), S19 [shadows-gi](../topics/shadows-gi/index.md), S03 [storage-streaming](../topics/storage-streaming/index.md), S25 [particles-foliage](../topics/particles-foliage/index.md). The plan's Nanite line is marked unverified and cites figures only through the DGF summary; this entry verifies it: 128-triangle clusters, crack-free grouping, page streaming, SW/HW split, 64-bit atomics and the 5.6 B per triangle disk figure are confirmed; "about 9 B per triangle in memory" matches 7.67 GB for 882M triangles. Point by point against the plan:

    | Nanite 2021 | S18 plan | Status |
    |---|---|---|
    | 128 tris, up to 256 verts per cluster (SW raster loops twice) | "About 128 triangles" (`Meshlet`) | Matches; vertex cap not stated. Must also fit mesh-shader output limits under Q18.2 (inference). |
    | Leaf clusters by graph partitioning that minimises boundary edges; the split step reuses it | meshoptimizer or other builder after the Q18.1 comparison | **Differs in goal**. Stage 1 picks a builder for culling; stage 2 reuses it as the split step, where boundary edges limit the simplifier. Q18.1's comparison should score both uses (inference). |
    | Groups of 8 to 32 clusters by METIS on the cluster graph | "offline cluster grouping" | **Silent** on method. METIS is already an option in Q18.1. |
    | QEM with attributes, locked group boundary, 50% per level, area-normalised scale; "a man year" on the error metric | "conservative error metric"; Q18.1 default: in-house simplifier only if meshoptimizer's is insufficient | **Silent** on attribute weighting and scale normalisation, the part Nanite calls hardest. |
    | Parent/child error test, monotonic error and bounds forced at build, group shares error and sphere | `ClusterSelect` "traverses the DAG by projected error" | **Differs**. Nanite does not traverse the DAG; it walks a BVH over groups keyed by ParentError. Nanite's form should win: the monotonic rule is what makes selection parallel (inference). |
    | Persistent threads, single dispatch, MPMC queue; relies on forward progress that the API does not promise | not mentioned | **Silent**. Nanite calls it an optimisation, not a requirement. Start with one dispatch per level and measure (inference). |
    | Two-pass occlusion on selected clusters with previous transforms; frustum and LOD only in pass 1; cones not worth it | S15 two-pass with previous HZB; `Meshlet` carries a cone | Consistent on two-pass. `GpuSceneTables.Instance` has no previous transform. Cone test: measure before keeping. |
    | SW raster for edges under 32 px, about 96% of clusters in the demo; HW path writes the same 64-bit atomics | Stage 3 SW raster for "pixel-sized" clusters; Q18.2 mesh shaders as the baseline HW path; Q15.3 2x32 VB for HW, 64-bit with S18 | **Differs**. SW share is far larger than "pixel-sized" suggests. If the HW path keeps a 2x32 render target while SW writes 64-bit atomics, two buffers must be merged; Nanite avoided that. Decide in W18.5. |
    | VB payload: depth, visible cluster index, triangle index; visible-cluster table maps to instance and cluster | `{ instance id, triangle id }` (S15) | **Silent** on the visible-cluster indirection and on 30-bit depth. |
    | Material resolve by classification; analytic derivatives under 2% overhead; per-cluster material table (3 ranges in 32 bits, up to 64) | Classification into tile lists, resolve per permutation, analytic derivatives (S15) | Consistent; the plan already has the compute form Nanite was moving to. Multi-material clusters: **silent**. |
    | Implicit tangents (0 bits) | not mentioned | **Silent**. |
    | Group-granularity streaming, 128 KB pages, split groups, root page, full hierarchy resident, LOD-error priority, parents before children | 128 KiB `GeometryPage` (Q18.3), pinned coarse page, `PageFeedback` | Page size and root page match. **Silent** on group activation, split groups, resident hierarchy and priority. |
    | Separate memory and disk formats, LZ-shaped disk data, GPU transcode | Storage ruled LZ4HC 9 per 64 KiB chunk, no DirectStorage ([W03.4](../topics/storage-streaming/work.md)) | **Silent** on geometry encodings and where transcode runs. Nanite's byte-alignment and type-ordering advice is for byte LZ, which LZ4 is (inference). |
    | Object-space power-of-two position grid for modular kits | not mentioned | **Silent**. |
    | VB impostors for tiny instances; merged proxies far away | Impostors only in S25 foliage | **Silent** for S18. |
    | Multi-view pass for VSM, page-mask culling, shadow LOD bias | S18 is single-view; VSM is required (Q19.1) | **Silent**. `ClusterSelect` should take a view array from the start (inference). |
    | No masked, translucent, deformed or aggregate geometry in 2021 | "programmable raster" later; foliage depends on it | Consistent. |
    | No geomorphing; relies on sub-pixel error plus TAA | TAA in the post chain; golden video test in W18.4 | Consistent; it makes TAA or an upscaler a dependency of S18. |

    The plan's staging (meshlets first, DAG and streaming later) is the report's own advice and does not conflict with Nanite. The 2026 [DJM](research-siggraph-2026.md#p3811145) entry does not change any row.
- **Verdict**: `adopt-candidate` as the reference design for W18.1 to W18.7. Each stage design should cite the slides it follows and say where it departs.
- **Locators**: every slide and speaker note from "The Dream" to "Future", including Bonus notes on error metric scale, persistent-thread scheduling, scanline raster, overdraw and HZB, material tiles, LZ and topology encoding; "Pipeline numbers" and "Performance" slides (partly garbled; only readable cells quoted); "Results: Lumen in the Land of Nanite"; reference list.

### Micro-Mesh Construction { #micro-mesh-construction }

- **Citation**: Andrea Maggiordomo, Henry Moreton, Marco Tarini. "Micro-Mesh Construction". The extracted copy prints "ACM Trans. Graph. 1, 1 (May 2023), 18 pages" and a placeholder DOI (`10.1145/nnnnnnn.nnnnnnn`), so it is a pre-publication version; the final venue and DOI are not printed.
- **License**: "© 2023 Association for Computing Machinery." with the standard ACM permission block (ACM copyright, no CC). Code: "Our reference implementation is publicly released as open-source software at the project page" (§10); no URL printed.
- **What it does**: Converts a dense triangle mesh into a displaced micro-mesh: a coarse base mesh, per-vertex displacement directions, and per-face scalar displacements on a regular 1-to-4 subdivision grid (11-bit values, adjacent faces differ by at most one level, watertight by construction). It finds displacement directions that keep every input point reachable, simplifies with a QEM variant that refuses collapses which would break that, picks per-face subdivision levels, shortens displacement vectors to tighten the bounding prismoids, and optionally builds UVs that account for displacement.
- **Numbers**:
    - 121 ThreeDScans models, mean 1.7M input triangles: 15:1 average compression and under five minutes per model, on "commodity hardware" with no model named (§10.1).
    - Table 1, models of 3.5M to 28M triangles: 317 to 1661 s each (e.g. Lucy, 28M in, 35K base faces, 317 s).
    - RTX 4090 with micro-mesh ray tracing: BVH size median 6x smaller, BVH build 4x faster, ray tracing a median 1.3x slower than the equivalent triangle mesh; prismoid optimisation gives a 3 to 4x render speed-up (§10.2).
    - Displacements take 85 to 90% of storage; 7 bits already look artefact-free, 11 used (§10.4). Memory falls to about 0.14 of an indexed mesh at reductions past 1/64 (§10.3).
- **Fit**: `bake` for construction; the runtime format needs vendor displacement hardware for its ray-tracing gains (inference).
- **Heliogrim**: S18 [micropolygon](../topics/micropolygon/index.md). The plan uses a Nanite-style cluster DAG, not displaced micro-meshes. This paper is the predecessor of the 2026 [DJM](research-siggraph-2026.md#p3811145), which compares against it directly and reports better accuracy for the same base-mesh size; DJM's own extraction names "[Maggiordomo et al. 2023]" as the state of the art it beats. So if a displaced format is ever added, start from DJM, not this paper. Nanite's notes explain why displacement alone cannot replace simplification (it cannot change genus and resamples hard-surface detail), which matches S18 keeping the DAG and treating displacement as a later "programmable raster" path, now shaped by the owner's Q15.2 rule that geometry-effect variants run before the visibility buffer. The minimum spec is RDNA3 and Ada (Q12.2), and hardware micro-mesh ray tracing is an NVIDIA feature (inference, extension availability not checked), so the BVH savings would not be portable.
- **Verdict**: `watch`. Superseded by DJM for base-mesh quality; relevant only if S18 grows a displacement path.
- **Locators**: abstract; §1, §1.1, §1.2; §10.1 to §10.8; Table 1; Fig. 16, 19, 21.

### Surface Simplification using Intrinsic Error Metrics { #p3592403 }

- **Citation**: Hsueh-Ti Derek Liu, Mark Gillespie, Benjamin Chislett, Nicholas Sharp, Alec Jacobson, Keenan Crane. ACM Trans. Graph. 42, 4 (August 2023), 16 pages. <https://doi.org/10.1145/3592403>
- **License**: "© 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM." (ACM, no CC). Code: <https://github.com/HTDerekLiu/intrinsic-simplification>.
- **What it does**: QEM-style greedy decimation that coarsens the intrinsic triangulation (edge lengths) instead of vertex positions, so a coarse mesh can stand in for the fine one when solving PDEs. It tracks curvature drift with tangent vectors and gives prolongation operators back to the fine mesh.
- **Numbers**: Intel i7-8750H, 16 GB (§8). Geodesic Voronoi on a 20K-vertex mesh: 7207.4 ms on the input against 3.2 ms coarse, 2252x (Fig. 25).
- **Fit**: `none` for rendering; it explicitly does not approximate appearance.
- **Heliogrim**: Not an S18 simplifier. Its introduction notes that QEM "remains the method of choice" and cites Karis et al. 2021 and meshoptimizer, which supports the Q18.1 shortlist. A use would need a surface PDE solver in the pipeline, which the plan has none of.
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §6 (Alg. 1); §8; Fig. 23, 25; §9.

### Flexible Isosurface Extraction for Gradient-Based Mesh Optimization (FlexiCubes) { #p3592430 }

- **Citation**: Tianchang Shen, Jacob Munkberg, Jon Hasselgren, Kangxue Yin, Zian Wang, Wenzheng Chen, Zan Gojcic, Sanja Fidler, Nicholas Sharp, Jun Gao. ACM Trans. Graph. 42, 4, Article 1 (August 2023), 16 pages. <https://doi.org/10.1145/3592430>
- **License**: "© 2023 Copyright held by the owner/author(s)." (owner copyright, no CC). No code URL printed.
- **What it does**: A Dual Marching Cubes isosurface extractor with extra per-cell weights so that gradient-based optimisation (inverse rendering, generative models) can move vertices to sharp features. Output is manifold but not guaranteed free of self-intersection (0.10% of triangles at 64³, §7.2).
- **Fit**: `bake`, and only inside a differentiable optimisation loop.
- **Heliogrim**: S28 [terrain](../topics/terrain/index.md) extracts its voxel overlay from a known field with Dual Contouring and a self-intersection fix-up (Q28.1); FlexiCubes adds nothing there because its weights only matter when optimised. Photogrammetry or generative cleanup would need a PyTorch worker, which [QSG.5](../decisions/questions.md) defaults to no.
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §7.1; §7.2.

### Shortest Path to Boundary for Self-Intersecting Meshes { #p3592136 }

- **Citation**: He Chen, Elie Diaz, Cem Yuksel. ACM Trans. Graph. 42, 4 (August 2023), 15 pages. <https://doi.org/10.1145/3592136>
- **License**: "© 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM." (ACM, no CC). No code URL printed.
- **What it does**: Exact shortest path from an interior point to the boundary of a tetrahedral mesh that may self-intersect, used as the penetration response for discrete collision detection in XPBD volumetric bodies.
- **Numbers**: AMD Ryzen 5950X, RTX 3080 Ti, CPU collision with Embree (§5). Table 1: 38K to 3.5M vertex scenes, frame times about 0.2 to 18 s at 60 fps steps; the method's own share is 2.7 to 18.4% of the time.
- **Fit**: `none` at game scale.
- **Heliogrim**: S34 and S35 ([physics-cloth](../topics/physics-cloth/index.md)) use Jolt; the plan has no tetrahedral soft bodies. Same group as [OGC](research-siggraph-2022-2025.md#p3731205).
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §4; §5.4; Table 1.

### Kernel-Based Frame Interpolation for Spatio-Temporally Adaptive Rendering { #p3588432-3591497 }

- **Citation**: Karlis Martins Briedis, Abdelaziz Djelouah, Raphaël Ortiz, Mark Meyer, Markus Gross, Christopher Schroers. SIGGRAPH '23 Conference Proceedings, 11 pages. <https://doi.org/10.1145/3588432.3591497>
- **License**: "© 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM." (ACM, no CC). No code URL printed.
- **What it does**: Offline film frame interpolation, not realtime frame generation. A network predicts per-pixel kernels over splatted keyframes using auxiliary buffers (albedo, depth, motion), so any render layer can be interpolated the same way, and a second network picks which 64x64 tiles to render rather than interpolate.
- **Numbers**: 0.76 ± 0.01 per 1920x804 frame on an RTX A6000 (§6, unit lost in extraction; seconds by context); 0.30 ± 0.01 to estimate the error map.
- **Fit**: `none`; seconds per frame.
- **Heliogrim**: The plan has no frame generation; the post chain plans only an upscaler seam, FSR only ([Q23.2](../topics/materials-post/work.md)). Nothing to land.
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §6 (runtime); Alg. 1.

### Other geometry papers (skip) { #geo-skip }

All `skip`, `none` or offline research tools with no Heliogrim consumer. Licences and code are listed for completeness.

- **Winding Numbers on Discrete Surfaces**. Nicole Feng, Mark Gillespie, Keenan Crane. TOG 42(4), Art. 1, 2023. <https://doi.org/10.1145/3592401>. "© 2023 Copyright held by the owner/author(s)." No code URL. Inside/outside labels for broken curves on surfaces via a Poisson solve or LP; seconds to minutes on an i9-9980XE with Gurobi (§5.2.2). Gurobi is licensed software (Q48.1).
- **Mesh Density Adaptation for Template-based Shape Reconstruction**. Yucheol Jung, Hyomin Kim, Gyeongha Hwang, Seung-Hwan Baek, Seungyong Lee. SIGGRAPH '23 Conference Proceedings. <https://doi.org/10.1145/3588432.3591498>. Owner copyright, publication rights licensed to ACM. Code: <https://github.com/ycjungSubhuman/density-adaptation>. Regulariser for template-deformation reconstruction.
- **A Convex Optimization Framework for Regularized Geodesic Distances**. Michal Edelstein, Nestor Guillen, Justin Solomon, Mirela Ben-Chen. SIGGRAPH '23 Conference Proceedings. <https://doi.org/10.1145/3588432.3591523>. "© 2023 Copyright held by the owner/author(s)." No code URL.
- **Geometric Optimisation Via Spectral Shifting**. Roman Poya, Rogelio Ortigosa, Theodore Kim. TOG 42(3), Art. 29, April 2023. <https://doi.org/10.1145/3585003>. Owner copyright, publication rights licensed to ACM. Fold-over-free maps (UV parametrisation) from folded starts; a bake-time tool if S49 ever repairs UVs.
- **Computing Minimal Surfaces with Differential Forms**. Stephanie Wang, Albert Chern. TOG 40(4), Art. 113, 2021. <https://doi.org/10.1145/3450626.3459781>. "© 2021 Copyright held by the owner/author(s)." Plateau problem as convex FFT-plus-shrinkage iterations.
- **Locally Attentional SDF Diffusion for Controllable 3D Shape Generation**. Xin-Yang Zheng, Hao Pan, Peng-Shuai Wang, Xin Tong, Yang Liu, Heung-Yeung Shum. TOG 42(4), 2023. <https://doi.org/10.1145/3592103>. Owner copyright, publication rights licensed to ACM; author's version "Not for redistribution". Code and weights: <https://zhengxinyang.github.io/projects/LAS-Diffusion.html>. Sketch-to-shape diffusion; QSG.5 (no Python worker).
- **∇-Prox: Differentiable Proximal Algorithm Modeling for Large-Scale Optimization**. Zeqiang Lai, Kaixuan Wei, Ying Fu, Philipp Härtel, Felix Heide. TOG 42(4), Art. 39, 2023; placeholder DOI printed. "© 2023 Association for Computing Machinery." Code: <https://github.com/princeton-computational-imaging/Delta-Prox>. A Python DSL for proximal solvers; not geometry.

## Terrain, procedural content and simulation

The three terrain papers come from the same Lyon group (Galin, Guérin, Paris, Schott) and were read from their HAL author copies. A HAL copy prints the "To cite this version" block but no ACM copyright block. Each entry cites the venue from that block, and also notes the template reference line printed inside the paper where it is wrong.

### Terrain Amplification using Multi-scale Erosion { #p3658200 }

- **Citation**: Hugo Schott, Eric Galin, Eric Guérin, Axel Paris, Adrien Peytavie. ACM Transactions on Graphics, 2024, 43 (4), pp. 1-12 (HAL "To cite" block, hal-04565030). <https://doi.org/10.1145/3658200>. The reference line inside the paper is a template ("ACM Trans. Graph. 1, 1 (May 2024)", placeholder DOI). The venue is 2024, not 2023.
- **License**: none printed in the HAL author copy (it has no copyright block). Treat as all rights reserved; the TOG version is likely ACM copyright (inference). Code: <https://github.com/H-Schott/MultiScaleErosion> (§6), code licence not checked.
- **What it does**: Turns a low-resolution terrain into a high-resolution one in several upsampling steps, ×2 or ×4 each, up to ×32 in total. Each step runs three GPU operators at the current resolution. Fluvial erosion is a modified stream power law, with a hardness map that controls intensity and breaks up grid artefacts. Thermal stabilisation uses a noisy angle of repose. Sediment deposition fills the flats. Because each process runs at several scales, the gullies are not all one cell wide, which single-scale erosion produces (Fig. 2, 23). Two CPU post-passes end the run. Multi-scale breaching carves with shrinking radii and finishes with a full breach, so every cell drains and no one-cell canyons appear (§5.1, Fig. 16). A diffusion-based retargeting step restores prescribed elevations (peaks, ridges, saddles) without erasing the erosion detail (§5.2).
- **Numbers**: C++ with GLSL compute shaders, "Intel Core i7, 4 GHz, 16 GB" and an "NVidia GTX 3080" as printed, probably an RTX 3080 (inference) (§6).
    - Per iteration (Table 2). At 4096²: fluvial erosion 5.07 ms, thermal 0.90 ms, deposition 10.7 ms. At 8192²: 19.2, 3.51 and 41.5 ms. At 1024²: 0.33, 0.06 and 0.69 ms. The authors put one erosion step below 11 ms (§6.4).
    - Iterations per scale (Table 1): 300 to 800 at 4096², 1,500 to 4,200 at 512². If all three operators run on every iteration, the 4096² stage takes about 5 to 14 s (inference).
    - Breaching and retargeting run on the CPU and take "a few seconds" at 4096² (§6.4).
    - Drainage quality is the average breaching volume still needed, ×10³ (Table 3). This method scores 0.02 to 4.8 before its own breaching and 0 after it. The other methods score 23 to 120 (StyleGAN), 1.7 to 41 (procedural noise) and 1.0 to 79 (sparse).
    - The largest grid tested is 8192² on one GPU. Larger maps need patches, and the paper names drainage across patch borders as an unsolved problem (§6.6).
- **Fit**: `bake`, and `editor/audit` for interactive tuning. The per-iteration costs suit a worker-role bake; nothing here runs per frame.
- **Heliogrim**: S33 erosion pass ([procedural-generation](../topics/procedural-generation/index.md), [W33.3](../topics/procedural-generation/work.md)), S27/S28 tiles ([terrain](../topics/terrain/index.md)), S32 wetness flow maps ([volumetrics-weather](../topics/volumetrics-weather/index.md)).
    - Against the 2026 adopt-candidate [stochastic geomorphological transport](research-siggraph-2026.md#p3811336), this paper is a complement more than a competitor (inference). Geotransport is a hydraulic transport simulation: it carries momentum and makes meanders, deltas and fans. It takes 41 to 204 s per 1024² tile at 16 to 64 km², so it works at about 4 to 8 m cells. Amplification is a cheaper, procedural-style erosion that adds detail from coarse to fine. It guarantees drainage through breaching, and the geotransport entry claims no such guarantee.
    - One plausible order (inference): an authored or noise macro shape, then geotransport for the hydraulic features at coarse cells, then amplification ×4 to ×8 down to the Q27.1 default of 1 m spacing, with breaching last.
    - Scale: a 10 km² terrain at 1 m spacing is about 3,200² samples, so it fits in one 4096² domain. That would make the W33.3 bake a single whole-terrain pass with no tiling (inference). The plan's "border overlap" ([procedural-generation](../topics/procedural-generation/index.md) Guidance) is needed only past about 8,192 m on a side. There, §6.6 warns that drainage does not cross patch borders. See TOPIC LINKS.
    - Breaching gives every cell a downhill path. That makes its drainage-area field a ready-made flow map for S32 wetness and puddles ("S33 can bake flow"), and a source for river extraction (inference).
    - Determinism: the "pure function of seed" contract needs the GPU operators pinned and the CPU breach to be order-stable. The operators use no RNG apart from the noisy angle of repose, which needs a seeded hash (inference).
- **Verdict**: `spike` as the second arm of the S33 erosion-bake spike, next to geotransport. Measure them alone and chained.
- **Locators**: abstract; §1; §4.2–4.4; §5.1–5.2; §6, §6.1, §6.4, §6.6; Tables 1–4; Fig. 2, 16, 23.

### Large-scale terrain authoring through interactive erosion simulation { #p3592787 }

- **Citation**: Hugo Schott, Axel Paris, Lucie Fournier, Eric Guérin, Eric Galin. ACM Transactions on Graphics, 42 (5), pp. 15, 2023 (HAL "To cite" block, hal-04049125). <https://doi.org/10.1145/3592787>. The reference line inside the paper is a template ("2010 ... ACM Trans. Graph. 9 (March 2023)").
- **License**: none printed in the HAL author copy. Treat as all rights reserved. Code: <https://github.com/H-Schott/StreamPowerErosion> (§7), code licence not checked.
- **What it does**: Lets the artist author the uplift field (tectonic rise) rather than the elevation. A GPU stream power erosion then carves mountain ranges and dendritic valleys until it reaches a steady state, and the result always drains. Drainage area comes from an iterative, parallel flow-routing approximation that runs inside the erosion loop (§4.1). That approximation needs more steps than graph-based exact drainage but runs on the GPU. Uplift is built from an "Uplift Tree", a vector construction tree of primitives and operators (§5). The tools work on that tree: copy and paste, blending and warping in uplift space, which keeps drainage intact where the same edits on elevation break it (Fig. 24, 25). Sketched ridge and river networks become low-uplift valley primitives (§6.2). Point and curve elevation constraints work through a feedback term (§6.4). Inverse modelling extracts ridge and river graphs from a real DEM and rebuilds a compact Uplift Tree (§7.1, Fig. 27).
- **Numbers**: C++ with GLSL compute, Intel Core i7 at 4 GHz, GTX 1080 Ti (§7).
    - Time to steady state under uniform uplift (Table 1): 256², 0.1 ms per step, 0.5 s in total. 1024², 0.8 ms, 9.1 s. 2048², 3.3 ms, 128 s. 4096², 12.5 ms, 1,036 s.
    - Two orders of magnitude faster than the exact graph method of Cordonnier et al. 2016 (§7.2). Real-time editing feedback at 1024² (§7.2).
    - Cell sizes run from 80 to 600 m (§7.5). Domains run from about 100 × 100 km to 1200 × 600 km. An Uplift Tree takes 41 to 2,800 KB (Table 2).
    - Hack's law exponents of 0.542 to 0.584 fall inside the published 0.45 to 0.7 range (Table 2, §7.3).
- **Fit**: `bake`, `editor/audit`. It works only at continental scale: one cell is 80 to 600 m, so the authors say a detail pass is needed afterwards (§7.5).
- **Heliogrim**: S33, S27. At the 10 km² test-world scale of the W33.3 done-when, a few dozen of these cells span the whole map, so it does not apply (inference). It becomes the macro-shape stage only if a project builds a continent-sized MMO world (vision: "open worlds up to a single-shard MMO"). Its output would then feed [amplification](#p3658200), which lists this paper as a supported input (Fig. 18D), and [geotransport](research-siggraph-2026.md#p3811336) (inference). Two ideas apply at any scale. Editing in uplift space keeps drainage intact. Inverse modelling from DEMs gives real-world reference terrain, and the plan has no DEM import (see GAPS). [Iskra](research-siggraph-2026.md#p3811371) also designs terrain inversely, against geodesic targets, in Python. This paper does it in C++ and GLSL.
- **Verdict**: `watch`. It matters only when a project needs terrain on the scale of 100 km or more.
- **Locators**: abstract; §1; §4–4.1; §5; §6.2, §6.4; §7, §7.1–7.5; Tables 1–2; Fig. 6, 24–28.

### Authoring and Simulating Meandering Rivers { #p3618350 }

- **Citation**: Axel Paris, Eric Guérin, Pauline Collon, Eric Galin. ACM Transactions on Graphics, 42 (6), pp. 14, 2023 (HAL "To cite" block, hal-04227965). ACM Trans. Graph. 42, 6, Article 241. <https://doi.org/10.1145/3618350>. The in-paper reference line carries a placeholder DOI and "(March 2023)"; 42(6) is the SIGGRAPH Asia 2023 issue (inference).
- **License**: none printed in the HAL author copy. Treat as all rights reserved. Code: <https://github.com/aparis69/Meandering-rivers> (§8), code licence not checked.
- **What it does**: A river network is a directed graph of channels. Each channel is a sampled centreline with a width and a depth. A curvature-based migration equation from geomorphology moves the centrelines over time and makes bends travel downstream. The authors add terms for slope (steep ground damps migration) and for user attraction and repulsion regions (§4). Cutoffs leave oxbow lakes. Avulsions reroute a channel at random with a probability the user sets (§5). Junctions use procedural templates, and collisions between channels are resolved in the graph (§6). The recorded history of the network then yields soil moisture and sediment fields, which give a vegetation density map. The riverbed and oxbow lakes are carved into the terrain (§7). The input is a terrain and a coarse network, sketched or computed (Peytavie et al. 2019). Pits are breached first (§3.2).
- **Numbers**: C++, Intel Core i7 at 4 GHz, GTX 1080 Ti (§8). The paper does not say whether the simulation is threaded.
    - Table 2: 2,521 samples, 7.6 ms per step, 2.7 s in total (16 × 25 km). 1,571 samples, 12.5 ms, 14.2 s (35 × 20 km). 9,807 samples with about 5,000 cutoffs, 36.2 ms, 51.6 s (35 × 35 km).
    - Real time up to about 5,000 samples. Cost grows linearly with the number of samples and cutoffs (§8.2).
    - Meander wavelength and sinuosity fall within the measured ranges for real rivers (Table 3).
- **Fit**: `editor/audit` for authoring, `bake` for the carve and the moisture, sediment and vegetation maps.
- **Heliogrim**: S33, S28, S31, S25, S37. The plan lists rivers as authoritative generated content (Q33.1 in [work/procedural-generation](../topics/procedural-generation/work.md)). [ocean-fluids](../topics/ocean-fluids/index.md) needs a river for the W31.3 done-when ("a river's flow drives a floating object"), and W31.5 lists "carving rivers and floods across cells". Yet no page says where a river's path, width and depth come from (see GAPS).
    - The paper's data model is the reusable part (inference): a channel graph with width and depth per sample, stored like the existing `RoadNetwork` spline type. From it come terrain carve deltas through the S28 op log, the placement and borders of `ShallowWaterInsert` and `FlowProxy` in [work/ocean-fluids](../topics/ocean-fluids/work.md), scatter density for S25, and navmesh inputs for S37.
    - The meander simulation is an editor tool on top of that model. Its avulsions are random, so the baked result must be stored, or seeded per the S33 contract (inference).
    - A coarse network could come from the drainage of the erosion bake ([amplification](#p3658200)) or from the geotransport water field, which the 2026 entry already flags as a possible river mask ([geotransport](research-siggraph-2026.md#p3811336)) (inference).
    - The artists the authors consulted asked for braided rivers and deltas, which this paper does not model (§8.1). Geotransport produces both.
- **Verdict**: `watch`. Adopt the channel-graph data model when a river generator is scoped (see QUESTIONS); the migration simulation is an optional editor tool.
- **Locators**: abstract; §1; §3.2; §4–7 (headings and key equations); §8, §8.1–8.2, §8.5; Tables 1–3; Fig. 26, 29.

### Fire in Paradise: Mesoscale Simulation of Wildfires { #p3450626-3459954 }

- **Citation**: Torsten Hädrich, Daniel T. Banuti, Wojtek Pałubicki, Sören Pirk, Dominik L. Michels. ACM Trans. Graph. 40, 4, Article 163 (August 2021), 15 pages. <https://doi.org/10.1145/3450626.3459954>
- **License**: No CC statement. "© 2021 Copyright held by the owner/author(s)." (owner/author copyright, no CC). No code URL. The cloud solver is Hädrich et al. 2020, which its authors supplied privately (§5.2).
- **What it does**: Splits wildfire into two coupled parts. Each tree is a set of branch modules taken from an ecosystem simulator (Makowski et al. 2019). Per module, the method tracks mass, water content, temperature, char insulation and radius during pyrolysis. A reaction rate rises with temperature between 150 and 450 °C and is boosted by wind (§4.2). A 3D Eulerian atmosphere grid carries velocity, temperature, smoke, water vapour and cloud water, with vorticity confinement. It uses the cloud solver of Hädrich 2020, so fire can build a flammagenitus cloud whose rain puts the fire out (§4.4–4.5, Fig. 18–19). Module mass and water are splatted to the grid each step, and heat moves between modules and air (§4.6). The number of modules per tree sets the level of detail (Fig. 7). One cylinder per tree spreads fire unrealistically fast (Fig. 9, 11). The demos show slope, wind, firebreaks, retardant and rain. Ground fire (grass, litter), leaves and flying sparks are not modelled (§1, §8).
- **Numbers**: C++/CUDA, GeForce GTX 1080, dt = 0.016 s per forward step (Table 1, §6).
    - Burning Yosemite: 160³ grid at 25 m, 68K trees, 75K modules, 82 ms per step.
    - Flammagenitus (Fig. 19): 160³ at 25 m, 120K trees, 120K modules, 95 ms per step.
    - Fire resistance, wind and forest-cover scenes: 160³ at 1.75 to 2 m, 19.6K trees, 25.7K modules, 75 ms per step.
    - Small scenes: 64² × 48 grid, 2 to 78 trees, 2 to 4 ms per step.
    - Rendering is OpenGL volume ray casting and runs in real time beside the simulation (§5.2).
- **Fit**: `none` at runtime as published. Near 80 to 95 ms per step for forest scale on a GTX 1080 is interactive for a tool but not a frame budget, and its grid would have to run on the server for authoritative spread (inference). At most `editor/audit`, as a reference for a cheaper model.
- **Heliogrim**: S31, S32, S25, S33. The plan's only fire is gas VFX: the local gas solver for "smoke, fire, dust" (Q31.2) and the W31.4 solver survey in [work/ocean-fluids](../topics/ocean-fluids/work.md). No page has fire that spreads through vegetation (see GAPS).
    - Under the Q33.1 rule ("classify the state, not the generator"), a spreading fire is authoritative: burned trees, an ash mask, firebreaks. The smoke and flames that read that state are cosmetic (inference).
    - The paper's split maps onto that rule (inference). A cheap per-module or per-tree combustion state, on a CPU or server tick, would be the authoritative layer. The atmosphere grid, smoke and pyrocumulus would be cosmetic and would belong to the W31 gas solver and S32 weather.
    - Rain putting out fire matches S32's precipitation state as an input.
    - Its atmosphere coupling (cloud water and vapour in the same grid as smoke) is the one cited source on fire and weather together. W31.5 already lists "volcano plumes and weather fronts as simulation".
- **Verdict**: `watch`. It is the reference design if the owner puts wildfire or fire spread in scope (see QUESTIONS).
- **Locators**: abstract; §1; §3; §4.2–4.6 (headings and rate equations); §5.1–5.2; §6, §6.1–6.3; §8; Table 1; Fig. 7, 9, 11, 18, 19.

### Example-Based Procedural Modeling Using Graph Grammars { #p3592119 }

- **Citation**: Paul Merrell. ACM Trans. Graph. 42, 4, Article 1 (August 2023), 15 pages. <https://doi.org/10.1145/3592119>. "Article 1" is as printed.
- **License**: No CC statement. "© 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM." (ACM copyright, no CC). No code URL. **The acknowledgements say "Patent Pending."**
- **What it does**: Takes one example polygon shape, 2D or 3D, and builds a graph grammar automatically. Every shape the grammar produces is locally similar to the example, but its large-scale structure can be new. The example is cut into the smallest primitives (half-edges with labels and turning angles). Gluing them builds a hierarchy of locally similar graphs, and production rules are read off matches in that hierarchy. The main claim is that it handles closed loops: earlier methods (Bokeloh et al. 2010, texture synthesis) either leave loops open or copy the input (§9.1, Fig. 10). Generation applies rules step by step, then draws the graph as a plane figure by rejection sampling, which is NP-hard in general (§6). A Metropolis-Hastings step can push the output towards a cost function, such as density or label frequency (§6.3, §9.3). There is no large-scale control, it needs exactly repeated edges, and 3D needs the hierarchy capped, which limits what the grammar can express (§8, §9.4).
- **Numbers**: Table 1. No hardware is printed.
    - Totals from 9.5 s (castle, 88 rules) to 93.7 s (docks, 3D). Building the grammar takes 0.04 to 2.4 s of that; the rest is sampling.
    - Example sizes: 9 to 45 input primitives, 2K to 20K iterations, 8 to 367 rules.
- **Fit**: `bake`, `editor/audit`: offline layout generation, tens of seconds per shape.
- **Heliogrim**: S33 W33.4 "roads and structures", and Q33.1's authoritative "cave and dungeon layouts" ([work/procedural-generation](../topics/procedural-generation/work.md)). The demos are castles, caves, villages, streets, docks and skylines. The plan's research summary has only wave function collapse and hand-written grammars (Parish and Müller) for this ([procedural-generation](../topics/procedural-generation/index.md)). This paper is the example-driven alternative, and it closes loops where WFC can fail to find a globally consistent result (inference). The author notes that tile sets with tight edge lengths suit tile-based model synthesis (Merrell 2007, which WFC builds on) better (§9.4). Determinism: generation is a seeded sampler, so it fits the generator contract if the RNG is a per-cell hash (inference). Large-scale constraints such as cell borders and seams are out of scope (§9.3), which is the hard part for cross-cell layouts. The pending patent conflicts with the no-licensed-software rule (Q48.1) unless it is cleared.
- **Verdict**: `watch`. Check the patent status before anyone implements it.
- **Locators**: abstract; §1; §2; §3.1–3.2; §6 (outline); §7; §8; §9.1–9.4; Table 1; Fig. 10; acknowledgements.

### Rhizomorph: The Coordinated Function of Shoots and Roots { #p3592145 }

- **Citation**: Bosheng Li, Jonathan Klein, Dominik L. Michels, Bedrich Benes, Sören Pirk, Wojtek Pałubicki. ACM Trans. Graph. 42, 4 (August 2023), 16 pages. <https://doi.org/10.1145/3592145>
- **License**: No CC statement. "© 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM." No code URL.
- **What it does**: Grows a whole tree, shoots and roots together. A voxel soil model carries water and nutrients by diffusion, plus gravity advection with a Lax-Wendroff scheme. Each soil type has its own capacity and permeability (§6–7). A developmental root model responds to those gradients, and long-distance signals between root and shoot coordinate growth. Root forms such as taproot, heart and sinker roots emerge, and obstacles and nutrient pockets change the shape (Fig. 15, 18, 19). Validated against oak root-to-shoot ratios and a split-root experiment (§8.2).
- **Numbers**: C++, OpenGL and Vulkan with OptiX rendering and CUDA numerics. RTX 3090, i9-10850K (§7).
    - Table 3, 10K to 60K nodes: daily steps 15.4 to 93.7 s, weekly steps 2.1 to 12.5 s, monthly steps 0.45 to 2.73 s. The table does not say whether a value is one step or a whole run. Its caption calls monthly steps "interactive" at every size.
- **Fit**: `bake` at most, for tree assets. `none` for runtime.
- **Heliogrim**: S25 foliage and the S33 vegetation bullet ([procedural-generation](../topics/procedural-generation/index.md)). The plan imports trees as assets and has no tree-growth tool (see GAPS). Exposed roots would matter only for cliffs, riverbanks or terrain v2 caves (S28) (inference). It is from the same group as the 2025 [Stressful Tree Modeling](research-siggraph-2022-2025.md#p3721238-3730745) (`watch`) and the 2026 [Woodstock](research-siggraph-2026.md#p3811376) (`skip`).
- **Verdict**: `skip`. It is an offline botanical model with no system to adopt it.
- **Locators**: abstract; §1; §7; §8.2–8.3; §9; Table 3.

### High-Order Incremental Potential Contact for Elastodynamic Simulation on Curved Meshes { #p3588432-3591488 }

- **Citation**: Zachary Ferguson, Pranav Jain, Denis Zorin, Teseo Schneider, Daniele Panozzo. SIGGRAPH '23 Conference Proceedings, August 06-10, 2023, Los Angeles. <https://doi.org/10.1145/3588432.3591488>
- **License**: No CC statement. "© 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM." Code: open source in PolyFEM, <https://polyfem.github.io> (§1), with the IPC Toolkit. The direct solver is Pardiso (§5).
- **What it does**: Brings high-order finite elements (curved meshes, quadratic and higher bases) to IPC contact. Within each IPC step, trajectories are linear even with nonlinear bases. So collision and contact run on a dense linear surface proxy, and displacements and forces are mapped between that proxy and the coarse curved simulation mesh. IPC's guarantees still hold. The proxy only approximates the curved surface. The mapping uses closest points, which the authors call not robust. Positivity is checked only at quadrature points (§5 Limitations).
- **Numbers**: two Xeon Platinum 8268 per node, 16 threads, Pardiso (§5).
    - Bouncing ball (Fig. 4): coarse linear mesh at 125 frames/s; with the dense collision proxy, 83.3 frames/s; curved P2, 38.4 frames/s; dense linear reference, 3.9 frames/s (§5.1).
    - Larger scenes take minutes to days. Armadillo rollers: 57 min against 2 d 13 h for the baseline. Mat twist: 2 min 47 s to 2 d 14 h depending on order and mesh (Table 2, Fig. 5).
- **Fit**: `none`. Offline FEM.
- **Heliogrim**: S35 ([physics-cloth](../topics/physics-cloth/index.md)). The plan's GPU path is VBD with OGC contact and Divide and Truncate ([OGC](research-siggraph-2022-2025.md#p3731205), [DAT](research-siggraph-2026.md#p3811143)), not IPC. Pardiso is not free software, so Q48.1 rules it out unless its terms allow use. Games already pair a coarse simulation mesh with a dense surface, as skinned render meshes over cloth or soft-body proxies do (inference). It comes from the same group and toolchain as [Geometric Contact Potential](research-siggraph-2022-2025.md#p3731142) (`skip`).
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §5, §5.1–5.2; Tables 1–2; Fig. 4, 5; Limitations.

### In-Timestep Remeshing for Contacting Elastodynamics { #p3592428 }

- **Citation**: Zachary Ferguson, Teseo Schneider, Danny M. Kaufman, Daniele Panozzo. ACM Trans. Graph. 42, 4, Article 145 (August 2023). <https://doi.org/10.1145/3592428>
- **License**: No CC statement. "© 2023 Copyright held by the owner/author(s). Publication rights licensed to ACM." Code: §1 says the implementation is released at polyfem.github.io. §4 says it "will be released as an open-source project".
- **What it does**: Refines and coarsens a tetrahedral mesh inside each implicit IPC time-step solve. Energy changes decide where to remesh, so refinement is driven by physics, not a sizing field. Every operation stays free of intersection and inversion.
- **Numbers**: Intel Cascade Lake Platinum 8268, 16 threads (§4). Average time per step, this method against uniform refinement (Table 1): ball on spikes 12,316.6 s against 20.1 to 40,648.1 s. Gorilla rollers 1,077.8 s against 15.2 to 23,372.5 s. Peak memory 2.0 to 7.7 GiB.
- **Fit**: `none`. Seconds to hours per step.
- **Heliogrim**: none. It is offline research on the IPC line, like the paper above. Adaptive remeshing has no consumer in S34 or S35.
- **Verdict**: `skip`.
- **Locators**: abstract; Fig. 1; §4 (implementation note); Tables 1–2; §5.1.

## Production talks

Both sources are slide decks from the SIGGRAPH "Advances in Real-Time Rendering" course. They were extracted from .pptx as slide text plus speaker notes; images, charts and videos were not extracted. Slide numbers below are the extraction's slide numbers; the speaker notes carry their own page numbers, which drift from slide 74 on in the RDR2 deck and from slide 100 on in the Naughty Dog deck.

### Creating the Atmospheric World of Red Dead Redemption 2 { #rdr2-atmosphere }

- **Citation**: Fabian Bauer (Sr. Graphics Programmer, Rockstar Games). "Creating the Atmospheric World of Red Dead Redemption 2: A Complete and Integrated Solution". Advances in Real-Time Rendering in 3D Graphics and Games, SIGGRAPH 2019 (slide 1 and footer of every slide). Slide deck, no DOI.
- **License**: none printed on any slide. Treat as all rights reserved; summarise in our own words, quote only short code fragments. Code: shader snippets on slides 18, 30 and 35 only; no code URL.
- **What it does**: One volumetric system for clouds, global and local fog, god rays, rain fog, rainbows and lightning, sharing one material model and one lighting model, inside and outside buildings, with dynamic time of day and weather (slides 2, 9).
    - **Data model**: a top-down cloud map (two layer densities) built each frame from mask and noise textures plus weather and time-of-day parameters; a 1×128 height LUT per cloud type copied from an atlas, so weather transitions blend LUTs; detail carved with one 3D Perlin-Worley sample displaced by two 2D displacement samples and wind (Schneider 2015 style). A separate top-down fog map stores fog start height, falloff and density; rain fog is derived from the cloud map. Artist fog volumes (sphere or box) are additive or alpha blended; alpha volumes carve interiors out of the exterior fog (slides 14 to 23, 45).
    - **Shading**: single scattering with wavelength-independent transmittance; multiple scattering approximated by two octaves of direct light (Wrenninge 2013); phase function built from two Henyey-Greenstein octaves with decreasing anisotropy, blended by artist weights and extinction, plus a back-scatter floor clamped towards the Lambertian 1/π (not physically based, by the author's own statement). Visibility from the shadow cascades, a cloud shadow map (exponential shadow map) and a raymarched terrain shadow map; one extra transmittance sample towards the sun or moon on cloud samples only. Ambient light from a reduced sky average for the raymarch and from the irradiance probe field for the froxels. Local lights come from the light cluster volume with one HG octave (slides 28 to 41).
    - **Near and far split**: a froxel volume (Wronski 2014, Hillaire 2015) covers up to 160 m; beyond it a raymarch takes over, because froxels undersample at distance and stay unstable even with temporal filtering. The raymarch drops fog volumes, irradiance probes and local lights (slides 27, 42, 49).
    - **Temporal policy**: the shadow volume and the scattering/absorption part of the material volume are temporally filtered, using wind velocity as the motion vector and a velocity-magnitude volume that damps reprojection inside alpha volumes so interiors do not leak. The scattered-light volume is deliberately not temporally blended (ghosting with moving lights, trailing in anisotropic fog); dithered lookups plus TAA stabilise it instead (slides 43, 46, 48).
    - **Raymarch**: half resolution, one ray per 2×2 tile per frame, reconstruction over 4 frames with a 3×3 colour-AABB history clamp that excludes depth-discontinuous neighbours; ray placement uses a checkerboard offset plus a depth-neighbourhood test so each tile covers both near and far depth; step refinement halves the step on entering cloud (Schneider 2015); dithered blue-noise upscale to full resolution with a depth-aware kernel (slides 50 to 56).
    - **Scene integration**: sky from Bruneton precomputed scattering with Hillaire 2016 improvements and earth shadow, time-sliced, cached in a frustum LUT volume; sky scattering applied once at the transmittance-weighted depth, modulated by accumulated shadowed length for god rays; a 2D cirrus layer at 8 km; a 32×32 sky irradiance probe map in third-order SH that traces the clouds so overcast skies darken and colour GI; a low-resolution camera cube map and a dedicated low-resolution water-reflection raymarch (SSR runs without volumetrics so in-scattering is not applied twice) (slides 61 to 72).
- **Numbers**: base PS4 (slides 57, 68, 70, 72), 30 fps frame budget (slide 2 notes). Fully compute-based with async compute and overlapping dispatches (slide 57).
    - Per-pass cost (slide 57; the chart is an image, labels and values are paired in text order): cloud/fog map 0.04 ms, cloud ESM 0.156 ms, shadow volume 0.204 ms, material volume 0.33 ms, scattering volume 0.34 ms, raymarch 1.31 ms, raymarch reconstruction 0.232 ms. Sum about 2.6 ms (inference). The author says cost depends heavily on cloud cover, fog composition and ray length; long rays are the worst case.
    - Extra consumers: sky irradiance probes 0.22 ms (slide 68), reflection cube map 0.15 ms (slide 70), water reflection raymarch at 512×256, 0.19 ms (slide 72). With slide 57 about 3.2 ms total (inference).
    - Resolutions and formats: cloud map 512×512 R16G16 over 32×32 km; height LUT 1×128 RGBA8; fog map 512×512 R11G11B10 over 8×8 km (slides 14, 16, 20). Terrain shadow map 128×128 RG16F; cloud ESM 768×768 R16F with 6 mips, 1 ray per 4×4 tile updated per frame (slides 34, 35, 57). Froxels 160×88×64 to at most 160 m: shadow R16F, material 2× RGBA8, velocity R8, scattered light RGBA16F; up to 32 fog volumes in a Z-binned cluster grid (Drobot 2017) (slides 42 to 47). Sky LUT volume 32×16×32 (slide 61). Sky probes 32×32 at 256×256 m each, 32 rays if visible and 16 if not (slides 66, 68).
    - Phase anisotropy examples: cloud g = 0.8, smoke 0.1, high- and low-density fog 0.9 (slide 31). Two HG octaves chosen for diminishing returns (slide 29).
    - Froxel memory at 160×88×64 is about 0.9 M cells: about 6.9 MiB each for the scattered-light and material volumes, before history copies (inference from the stated formats).
- **Fit**: `runtime-with-budget`. Shipped on PS4 at about 2.6 ms; the plan targets desktop GPUs (consoles are a non-goal in [vision](../plan/vision.md)), so the ms figures are an upper reference, not a target.
- **Heliogrim**: S21, S32 ([volumetrics-weather](../topics/volumetrics-weather/index.md), [work](../topics/volumetrics-weather/work.md)), S20, S19, S29, S30.
    - Confirms the plan's shape: Horizon-style raymarch with a weather map and height gradients per cloud type (W21.0 expected winner, Q21.2), shared froxel volume, a cloud shadow map separate from the froxels (`CloudShadowMap` in W21.1), reduced-resolution raymarch with temporal reprojection. RDR2's half resolution at one ray per 2×2 tile casts the same rays as the plan's quarter resolution (inference).
    - **Refines Q21.1**: the plan sets a 2 km froxel far plane; RDR2 stops froxels at 160 m and hands distance to the raymarch because froxels were unstable far out. See the conflict under TOPIC LINKS.
    - Refines the `FroxelVolume` contract in W21.1 ("temporal jitter and reprojection"): filter media and shadow inputs, not the integrated light, and damp reprojection inside interior volumes (inference that this transfers).
    - Alpha fog volumes that carve interiors are an authoring alternative or complement to S29 `LayerVolume` bounds; RDR2 solves "no exterior fog indoors" with volumes, not terrain layers (inference). Relevant to Q32.1 (weather regions as tiles or volumes): RDR2 uses world-covering top-down texture maps for clouds and fog.
    - The sky irradiance probe map couples clouds into GI. [shadows-gi](../topics/shadows-gi/index.md) S20 says nothing about sky or cloud occlusion of the probe sky term (grep "sky|weather|cloud" in shadows-gi.md: none).
    - Local lights in volumetrics come from the light cluster volume: evidence for [QSG.7](../decisions/questions.md) (who owns local-light culling).
    - Water reflections need a volumetrics-free SSR plus their own raymarch: input for S30 ocean shading, which has no reflection section (grep "reflection|SSR|planar" in ocean-fluids.md: none).
    - The cloud detail is Perlin-Worley; the [wave noise spike](research-siggraph-2022-2025.md#p3730928) would replace exactly the one 3D sample per step RDR2 takes (inference).
- **Verdict**: `adopt-candidate` as the reference architecture for W21.1 (near froxel plus far raymarch, map-based data model, temporal policy) and the per-pass budget template for #101.
- **Locators**: all 79 slides with speaker notes read; per-pass chart on slide 57 is an image (values paired by text order); videos (slide 3) and visual comparisons not seen. References slide 78.

### The Technical Art of The Last of Us Part II { #tlou2-tech-art }

- **Citation**: Waylon Brinck (Technical Art Director) and Qingzhou "Steven" Tang (Technical Artist), Naughty Dog. "The Technical Art of The Last of Us Part II". Advances in Real-Time Rendering in Games course, SIGGRAPH (slide 1). The slide prints "© 2020 SIGGRAPH"; the source file sits in the owner's "siggraph 2021" folder and is named "siggraph_2021_...". The year is unconfirmed; check the course page. Slide deck, no DOI.
- **License**: "© 2020 SIGGRAPH. ALL RIGHTS RESERVED." (slide 1). No CC statement; all rights reserved. Several code slides are marked by the authors themselves as hacks ("do not steal"); do not copy code. Code: shader snippets on slides 27, 39 to 40, 52 to 53, 61, 72, 81, 87; no code URL.
- **What it does**: A tour of shading features built by the tech-art team on a shared uber shader, plus process lessons.
    - **Uber shader and layer stack**: one shader drives nearly every surface except sky, water and particles. Materials are stacks of artist layers (concrete, wetness, dirt, moss, leaves), mostly inherited from a library of single-layer materials; blends by vertex colour, texture, slope, "Previous" (restrict to the layer below) and "Height Accumulated". "Shader packages" bundle multi-parameter features (fabric, skin, snow, character dirt). UV streams carry POM, distortion and Flow (two phase-shifted scrolling samples, usable by every sampler); UV animation writes correct motion vectors (slides 5 to 17).
    - **Decals as a virtual layer**: decals unpack the G-buffer as a virtual bottom layer, so every blend operation works against the surface below (slide 19).
    - **Heightmaps everywhere**: height in centimetres, ±10 cm range, 0.5 grey is neutral. A depth-plus-height buffer feeds SSAO and screen-space shadows; blood-pool decals read the height of the surface below (slides 23 to 25). Normals derived from height with screen derivatives, with the vertex-normal facet term subtracted, used only in blend regions where noise hides faceting (slides 26 to 27).
    - **Separate specular and diffuse normals**: a deferred permutation with two normals in the G-buffer; subsurface reads the diffuse normal, IBL the specular one. Used for water on skin, puddles, glass over blinds, cracked-glass cross-sections and eyes (slides 33, 42, 52, 69, 84).
    - **Wetness**: one scalar drives all BRDF parameters from damp to standing water (the Uncharted 4 system); artists author only a wetness mask; the specular normal is derived from the thresholded mask; animation is a static rivulet mask with a Flow-scrolled texture; a tuned caustic and refractive-shadow term (slides 30 to 42).
    - **Glass**: premultiplied alpha, screen refraction, blurry refraction (temporally jittered samples in a roughness cone), and deferred "fake interior" windows: interior mapping (van Dongen 2008) with cube maps captured from modelled rooms, projection driven by UVs, cube map written to the emissive channel and AO set to 0 where glass is broken out. A screen-space "Material Modification Buffer", written by projected particles after depth and before the G-buffer pass, marks bullet cracks. Rain on glass uses one RGBA droplet texture (streaks, lead drops, residue, ID), four stacked copies and a monotonic randomised time so drops never run backwards. Fake crack thickness with 4 texture samples. Thin-film interference as a post-specular step (slides 66 to 87).
    - **Eyes and teeth**: forward rendered but still writing the G-buffer so full-screen passes run; eyelid and lash screen-space shadows against an opaque-plus-alpha depth; IBL occlusion along the reflection vector; tuned iris caustics and limbus; tear line as a G-buffer decal (slides 48 to 56).
    - **Snow deformation**: each deformable snow mesh maps to a region of a particle render target; a ray from knee to just below the foot spawns footprint particles into it; the snow shader does POM with depth output in a custom depth pass before the G-buffer; normals from the render target; shadow casting off and a fake sun-only drop shadow; blood pools respect the deformed height; the same target reveals mud and lets blood melt snow (slides 93 to 99).
    - **Process**: match renders against reality with scanned actors and own photo shoots; tune each isolated phenomenon against reference so even a hack can be measured; avoid spatial and temporal discontinuities such as SSR to cube-map seams (slides 45, 46, 49, 103).
- **Numbers**: target hardware is not printed (inference: PS4, the game's platform).
    - Uber shader about 48,000 lines plus generated code; tech art maintains about 500,000 lines of script; about eight full-time tech artists plus a dozen part-time contributors (slides 5, 104).
    - The G-buffer pass has essentially one unique shader per material; depth and shadow passes are de-duplicated; artists pay the permutation cost in CPU and level memory (slide 17).
    - Whole eye shader under 1 ms GPU even in close-up (slide 50); limbus ambient term averaged over 8 hemisphere points (slide 53).
    - Heightmap range ±10 cm (slide 23). Thin film uses 700, 510 and 440 nm for R, G, B and a 1500 nm coherence length (slide 87). Fake thickness: 4 texture samples (slide 83).
- **Fit**: `runtime` for the shading features (cheap per-pixel work inside existing passes); `editor/audit` for the reference-matching process.
- **Heliogrim**: S16, S22, S13, S15, S32, S28 ([materials-post](../topics/materials-post/index.md), [work](../topics/materials-post/work.md), [render-graph-gpu-driven](../topics/render-graph-gpu-driven/work.md)).
    - Two meanings of "layer". The plan's fixed layer set (Q16.1: base, clearcoat, sheen, subsurface) is a lobe model. Naughty Dog's layers are surface blend layers (dirt over concrete) with inheritance from a material library. The plan has no blend-layer stack or material inheritance for meshes; only terrain blends layers, through virtual textures (inference from grep, see GAPS).
    - Q15.2 asks W16.1 to analyse material merging up to uber shaders per class. Naughty Dog is evidence for the other end: one uber source but one compiled G-buffer shader per material, with depth and shadow de-duplicated. That de-duplication is the cheap win for S13 regardless of the merge outcome (inference).
    - Q15.2 resolves the visibility buffer into a thin G-buffer, with exotic BRDFs forward. The eye pattern (forward, but still writes the G-buffer) fits that rule. Dual normals and decal blending against the G-buffer both cost G-buffer bits and assume a G-buffer exists after resolve; W16.1 has to decide whether to reserve them (inference).
    - Decals: the plan has no decal system outside terrain virtual texturing (grep "decal": terrain and research-world only).
    - Wetness: W32.3 `WetnessParams` and the topic's "wetness as material parameters and puddle masks" gain a concrete shape: one scalar mapped through all BRDF parameters, with a derived specular normal for puddles and drips.
    - Glass: S22 plans a sorted refraction pass sampling a copy of the opaque colour buffer; blurry refraction (roughness cone) and deferred fake interiors are cheaper alternatives for most windows (inference).
    - The Material Modification Buffer is a screen-space pass between depth and G-buffer that particles write into; under the plan's requirement back-propagation it would be one more optional requirement bit (inference).
    - Snow footprints are a cosmetic, render-only deformation, not the replicated S28 brush-op log and not the MPM region in [QSG.2](../decisions/questions.md). No plan page has a cosmetic trail or footprint layer (grep "snow|footprint|deformable": none in topics/work).
    - The reference-matching process matches the plan's "match a path-traced reference within FLIP tolerance" done-when for S16; Naughty Dog adds photo reference for phenomena a path tracer does not know (eyes, wet skin).
- **Verdict**: `watch`, with three design inputs for W16.1: decals as a virtual bottom layer, a height channel in centimetres for blending and decals, and a yes or no on separate specular and diffuse normals in the G-buffer.
- **Locators**: all 114 slides with speaker notes read; images and videos not seen, so screenshots, the material editor UI (slides 7 to 15) and before/after comparisons are described only from the notes. References slide 113.

## Owner's master thesis

Scope note: despite the title, the thesis is not about ray tracing. "Hybrid" means a compute-shader software rasteriser combined with the Vulkan hardware graphics pipeline, picked per triangle by projected area. A search of the full text (`grep -i "ray.?trac|global illumination|shadow|reflection|render graph"`) finds ray tracing only as background (§3.2, chapters 5 and 8). The thesis has no GI, shadows, reflections or render graph. It touches S18 (micropolygon), S15 (visibility buffer), S11/S12 (ASL, pipelines), S14 (queues) and W26.4 (measurement), and nothing in shadows-gi.

### Hybrides Rendering mit Vulkan (Hybrid Rendering with Vulkan) { #msc-hybrid-raster-vulkan }

- **Citation**: Julius Richter. "Hybrides Rendering mit Vulkan". Master's thesis, Berliner Hochschule für Technik, 29 February 2024. Supervisor: Prof. Dr. Henrik Tramberend. German, 63 pages. No DOI.
- **License**: The owner's own work; no licence printed. Code: reference implementation <https://github.com/LtJulius/msc-vhr/tree/main> (bibliography, "Richter Julius. Referenz implementierung", 2024). The URL was not opened.
- **What it does**: Builds a Vulkan rasteriser that draws a mix of micro- and macro-polygons with no preprocessing of the input. That means no clusters, no DAG and no tessellation, just arbitrary triangles as the standard pipeline accepts them (chapter 9). It keeps the API's guarantees: primitive order and depth sorting, which matches a reconstruction of the full pipeline in the style of Laine and Karras (CUDA-Raster) rather than Nanite. Steps:
    - A native baseline: graphics pipeline, single queue, triple buffering, all per-frame resources preallocated, command buffers pre-recorded (§10.1, §10.2).
    - A monolithic sort-last compute rasteriser, one thread per triangle like FreePipe (§10.4, "Virtual V1"). It uses a screen-space AABB clamped to the image as an "infinite guard band" with no clipping, perspective-corrected barycentrics, and interpolated depth.
    - Three variants (§10.5): V2 steps partial derivatives incrementally instead of evaluating barycentrics per pixel. V3 stages the three vertices and their attributes per thread in LDS (workgroup shared memory) behind a group barrier. V4 uses persistent threads that pull work through a global atomic counter, with the number of waves capped at theoretical occupancy.
    - The hybrid (§10.6, §10.7) has five parts:
        - A classifier compute pass transforms each triangle and marks it native or virtual by covered pixel area. The threshold is a 2x2 pixel area (Fig. 11 caption, §11).
        - Work items go into one buffer through two bump allocators, one growing from each end.
        - The native path runs through indirect draws. Its render pass has no framebuffer attachments: the fragment shader writes the same storage target as the compute path (§10.7).
        - Hybrid V2 removes the duplicated transform: the classifier writes camera-space vertices for the native path, because a Vulkan graphics pipeline cannot skip vertex processing, and screen-space vertices for the software path (§10.7.3).
        - Hybrid V3 moves the software rasteriser into the classifier itself, a persistent loop that branches per triangle (§10.7.4).
    - The shared target is a 64-bit word: depth in the upper 32 bits, primitive id in the lower 32, each cut by one bit. The freed least significant bit is a spin lock (`atomicOr` to take it, `atomicMin` to write, `atomicXor` to release; Alg. 2). It keeps fragment writes ordered across both paths. The thesis calls this "orthogonal to" the Nanite visibility buffer (§10.7.2).
- **Numbers**: All on an AMD RX Vega 56 (GCN, Vega ISA), measured with Vulkan timestamp queries placed between artificial full barriers. The rest of the system spec is a profiler screenshot (Fig. 3) and did not extract. Render target is 640x480 `R8G8B8A8_UNORM` with an FP32 depth target (§10.2, §10.5). Synthetic triangles cover 1/8, 1/4, 1/2 or 1 pixel (micro) or 2x2, 4x4 or 16x16 pixels (macro), plus a full-screen triangle for idle cost. The scenes are the Stanford Bunny, Happy Buddha and a scattered "cluster scene" (§10.3). Bar values in the figures did not extract; only numbers stated in the text are quoted.
    - Incremental derivatives (V2) give no consistent measurable change. The ISA cost model is 120·w·h cycles explicit against 40·w·h + 16·h + 36 iterative, a 28-cycle difference at w = h = 1. FP32 mul, add and mad all issue as one 4-cycle FMA on GCN (§10.5.1, Fig. 5, 6).
    - LDS staging (V3) shows no measurable difference on linear synthetic buffers. The author expects a gain only with indexed, incoherent input (§10.5.2, Fig. 7).
    - Workgroup size: 64 is best. Sizes below 64 do not scale further. 128, 256 and 512 lose a little and steadily, because above wave size the compiler inserts group barriers into the ISA (§10.5.2, Fig. 8, 9).
    - Hybrid on 0.5x0.5-pixel synthetic triangles: "up to 150%" faster than native. Against an implicitly atomically sorted target with Virtual V3: "up to 230%". The author reads this as support for Nanite's roughly 3x claim (§11, §11.2). Whether "150%" means 1.5x or 2.5x is not stated (inference: ambiguous).
    - The gap between Virtual V3 and Hybrid V3 is the cost of the spin lock. Synthetic overlapping ("interleaved") triangles drop sharply, because most lanes need a second atomic round (§11, Fig. 16, 17).
    - On natural meshes the hybrid "can lose drastically" against native. In the Bunny and Buddha scenes, macro and micro triangles share a wavefront, so lanes holding macro triangles idle through the software loop. The scattered scene, where triangle size is coherent per wave, does well (§11, Fig. 14).
    - The dedup step (Hybrid V1 to V2) cuts instructions but raises memory traffic, because full transformed vertices replace indices in the intermediate buffer (§11, Fig. 18). The buffer is sized to the source data, so memory grows with scene size (§10.7.2, §11.2).
    - MSAA, overdraw, dynamic dispatch (work graphs, `AMD_shader_enqueue`) and forward progress for persistent threads under Vulkan are left as future work (chapter 12).
- **Fit**: `runtime-with-budget` as design evidence for S18 stage 3. The Vulkan-only, no-vendor-extension constraint and the measurement method carry over. The per-triangle, order-preserving design does not; see Heliogrim.
- **Heliogrim**: All links are relative to `docs/plan/sources/`. The docs are later than the thesis and reflect later decisions, so each point says which side the docs take; none is decided here.
    - **Software plus hardware raster by screen size (agrees, docs refine).** [micropolygon](../topics/micropolygon/index.md) stage 3 and `ClusterSelect` in [W18](../topics/micropolygon/work.md) split work into a hardware or software list by screen size. That is the thesis's classifier, applied per cluster rather than per triangle. The docs win. The thesis's own main failure, macro and micro triangles mixed in one wavefront (§11, Fig. 14), is what per-cluster classification avoids (inference). The thesis is measured evidence for the docs' choice.
    - **No preprocessing (contradicts, docs win).** The thesis rules out clusters and DAGs so any input works (chapter 9, §11.1). The plan does the opposite: meshlets at import (W18.1), DAG with an error metric (W18.3). The thesis's "Fehlerkoeffizient" (error coefficient) is only the Nanite and REYES notion of sub-pixel error. The thesis itself renders without LOD, "without additional artificial error coefficient" (§11), so it gives no input to the stage 2 error metric. Flag: the docs reflect a later decision. Whether a no-preprocessing path stays useful for procedural or editor geometry that never goes through import is open (inference).
    - **64-bit `{depth, id}` with atomics (agrees, docs simplify).** Stage 3 and `SoftwareRaster` in W18 write 64-bit `{ depth, id }` with atomics. The thesis uses the same layout plus a lock bit, to keep primitive order across both paths. A visibility buffer needs no order, so plain `atomicMax`/`atomicMin` is enough. The thesis measures the lock as the main cost (the 230% to 150% gap, Fig. 16, 17). This supports the docs' lock-free form. The docs win.
    - **How the hardware and software paths share one target (gap).** The thesis makes the native fragment shader write the compute path's storage buffer with atomics, with no framebuffer attachments (§10.7). The plan says the hardware raster writes a 2x32 visibility buffer and that "the 64-bit atomic path arrives with the software rasteriser in S18" ([Q15.3](../topics/render-graph-gpu-driven/work.md)). It does not say whether the S18 hardware or mesh-shader path then switches to atomic writes into the 64-bit target, or whether the two targets are merged. See gap 1.
    - **Mesh shaders (contradicts, docs win).** The thesis uses only the classic vertex pipeline, by design. [Q18.2](../topics/micropolygon/work.md) and Q12.2 make mesh shaders the baseline cluster raster path. The thesis's dedup trick, writing camera-space vertices because vertex processing cannot be skipped, is not needed with mesh shaders (inference).
    - **Crossover threshold (refines).** Topic and research-rendering say "measure the software versus hardware raster crossover" with no starting value. The thesis measured a 2x2 pixel area threshold on GCN wave64. The baseline is an RTX 4070 (Ada, 32-wide warps; [Q15.1](../topics/render-graph-gpu-driven/work.md)), so both the threshold and the "64 is best" workgroup result need re-measuring on it (inference).
    - **LDS staging and #82 scratchpad (agrees).** V3's per-thread slot of three vertices plus attributes in workgroup memory is the pattern the #82 scratchpad and ASL region borrows ([W11.1](../topics/accel-lang/work.md), [accel-lang design](../topics/accel-lang/accel-lang-design.md)) are built for (inference: likely its origin). Its measured payoff is only with indexed input.
    - **Persistent threads (gap).** V4 and Hybrid V3 use persistent waves with an atomic work counter. Chapter 12 notes that Vulkan gives no forward-progress guarantee for this. The plan does not say whether `ClusterSelect` DAG traversal (W18.3) uses persistent threads or a fixed number of indirect passes. See gap 2.
    - **Guard band and clipping (gap, minor).** The thesis skips clipping with an infinite guard band (AABB clamp) and rejects w ≤ 0 (§3.5, §10.4). The S18 pages have no near-plane or clipping rule for the software rasteriser (grep, gap 3).
    - **Single queue (agrees).** The thesis uses one queue for graphics, compute and transfer, to keep implicit API guarantees and comparable timing (§10.2). [Q14.1](../topics/render-graph-gpu-driven/work.md) keeps everything on the graphics queue until a measurement says otherwise. Same choice.
    - **Work graphs (agrees).** The thesis names `AMD_shader_enqueue` and work graphs as the fix for its memory-growth problem (chapter 12). [Q12.1](../topics/accel-lang/work.md) reserves the pipeline kind without code until a cross-vendor extension exists. Same position.
    - **Measurement method (agrees, adds a detail).** The thesis compares ISA dumps from the Radeon GPU Profiler and times with timestamp queries between explicit full barriers, so the measured zone excludes swapchain and host effects (§10.1, §10.5). That matches the W11.7 ISA loop in the [accel-lang design](../topics/accel-lang/accel-lang-design.md) and the timing queries planned for [W26.4](../topics/quality-and-process/work.md). W26.4 lists "how measurements stay stable enough to compare" as open, and the thesis's bracketing barriers are one answer.
    - **Render graph, shadows, GI, ray tracing.** The thesis adds nothing for [render-graph-gpu-driven](../topics/render-graph-gpu-driven/index.md) beyond the queue and measurement points, and nothing for [shadows-gi](../topics/shadows-gi/index.md).
    - **Related entries.** [research-rendering](research-rendering.md) section 2 lists Nanite as unverified. The thesis restates Nanite's software raster (cluster per thread group, triangle per thread, 64-bit depth atomics with material id in low bits, analytic derivatives with finite-difference fallback, §7.2) from Karis et al. 2021. It is a secondary source, not a check of the slides. No SIGGRAPH 2022 to 2026 entry is a direct predecessor or competitor.
- **Verdict**: `adopt-candidate` as measured background for W18.5 (stage 3 design): crossover threshold, lock-free atomics, wave-size workgroups, and the mixed-wave pitfall. The per-triangle classifier, the ordered spin lock and the no-preprocessing premise are superseded by the plan and are `skip`.
- **Locators**: title page; abstract; chapters 1, 2; §3.1, §3.3, §3.5; §4.1, §4.2; chapters 5, 6, 7 (§7.1, §7.2), 8, 9; §10.1 to §10.7.4 (Alg. 1, 2; Fig. 1, 5 to 11 captions); chapter 11, §11.1, §11.2 (Fig. 12 to 18 captions); chapter 12; bibliography. The chapter 3 background on clipping algorithms (Cohen-Sutherland, Liang-Barsky, half-space) was skimmed.
