# Rendering core research: volumetrics and particles

**Status**: research report, 2026-12-09, not a decision. Area `volumetrics-particles` of the rendering core run. Delta to the 2026-12-01 pass: [volumetrics research](../topics/volumetrics-weather/research.md), [volumetrics work](../topics/volumetrics-weather/work.md), [particles research](../topics/particles-foliage/research.md), [open topics: sky, clouds, froxel range](research-open-topics.md#froxel-range), [RDR2 atmosphere](research-siggraph-2019-2023.md#rdr2-atmosphere). Those are cited, not repeated. Local-light direct lighting (MegaLights-style) is covered by the sibling [lights and shadows report](research-rendering-core-lights-shadows.md) and not redone here.

Evidence levels: `full` = read the source text, `abstract` = abstract, project page or search summary only, `listed` = known, not read. "Unreal docs" are the UE 5.9 documentation pages fetched on 2026-12-09 (all marked Experimental where noted). No benchmark here was measured on the Heliogrim baseline (RTX 4070); every ms figure is another engine on other hardware.

## Questions asked

1. One participating-media model for fog, haze, clouds, smoke, VDB: quantities, phase functions, how shipped systems unify sources.
2. God rays: origin in a froxel volume, sharpness limits, alternatives, fit with virtual shadow maps and the 2 km froxel far plane.
3. VDB and sparse volumes at runtime: NanoVDB, Unreal SVT and Heterogeneous Volumes, NeuralVDB, Nubis3, cook-time OpenVDB, shadowing, many lights.
4. Particles and volumes sharing a base; lit translucent particles; sorting and OIT.
5. Emissive particles as lights from the particle side.
6. Patents and licences.

## Findings

### 1. One participating-media model

**Quantities to carry.** Hillaire 2015 (Frostbite) defines the media record that every later system reuses: absorption sigma_a and scattering sigma_s in 1/m, extinction sigma_t = sigma_a + sigma_s, albedo = sigma_s / sigma_t, a single phase asymmetry g, and an emissive term sigma_e (irradiance per metre). Artists author either {absorption, scattering} or {albedo, extinction}. Every media source (depth fog, height fog, local fog volumes with or without density textures, particles) is voxelised into one V-Buffer of two RGBA16F targets: scattering RGB plus extinction, and emissive RGB plus g. Contributions are added; g is averaged (no multi-lobe); extinction is wavelength independent "for now". Source: Hillaire 2015, SIGGRAPH Advances, SlideShare transcription of the deck (evidence: full text of the transcription, not the PPTX; slide numbers not verified). Unreal's Volume material domain exposes the same triple: Albedo (0..1), Emissive, Extinction at a world point (Unreal docs, Volumetric Fog, full). Unreal local fog volumes add a phase G (default 0.2), albedo and emissive (Unreal docs, Local Fog Volumes, full).

**Integration rule that matters.** Hillaire 2015 rejects a single transmittance sample per froxel as not energy conserving and integrates the scattered light S over the froxel depth D analytically as (S - S * exp(-sigma_t * D)) / sigma_t. This also reduces light leaking with volumetric shadows. The result is stored like pre-multiplied colour and alpha, applied per pixel on opaques and per vertex on transparents (same source). Aerial perspective in Hillaire 2020 is applied the same way ([existing](research-open-topics.md#sky-atmosphere)).

**Phase functions.**

| Phase | Use | Source and evidence |
|---|---|---|
| Henyey-Greenstein, one lobe | Frostbite froxels (one g per froxel, averaged); Unreal local fog (G); RDR2 local lights use one octave | Hillaire 2015 full; Unreal docs full; RDR2 [existing](research-siggraph-2019-2023.md#rdr2-atmosphere) |
| Two HG octaves with decreasing anisotropy, artist-weighted, back-scatter floor | RDR2 clouds and fog; g examples cloud 0.8, smoke 0.1, fog 0.9 | RDR2 slides 29 to 31, full (existing) |
| Cornette-Shanks | HG variant with better large-angle behaviour; also used for sky Mie | listed (not read this pass) |
| HG + Draine blend, one input (droplet diameter) | Fog and cloud water droplets; fitted to match 95% of Mie over a wide size range; analytic evaluation and analytic CDF inversion; ships as HLSL | Jendersie and d'Eon, SIGGRAPH 2023 Talks, DOI 10.1145/3587421.3595409. Evidence: abstract (NVIDIA project page). I did not read the paper, so the fit coefficients are not recorded here. Code licence not stated on the page; check the file header before reuse |

Consequence for the engine record: store per source {sigma_s (RGB), sigma_a or albedo, g or droplet diameter, sigma_e}. A single g is what Frostbite shipped; a two-lobe or droplet-size phase is a per-source option that costs a second parameter and a defined blend rule when sources overlap (Frostbite averages g; the correct rule is scattering-weighted, inference). Droplet diameter is a cheaper author control for fog and clouds than free g1/g2/weight, but Jendersie 2023 is a talk, not an engine report: no shipped use found (searched: SIGGRAPH Advances 2023 to 2025 titles via search, no hit).

**How shipped systems unify sources.**
- Frostbite 2015: froxel V-Buffer fed by fog, local volumes and particle voxelisation; one lighting pass per froxel over sun (cascades), tile-culled local lights and one SH probe (full, above).
- Wronski 2014 (AC4): origin of the froxel method (listed; slides are images, see [existing](research-open-topics.md#froxel-range)).
- RDR2 2019: one material model and one lighting model for clouds, fog, rain fog, god rays; near froxels to 160 m, far half-resolution raymarch (full, existing).
- Unreal: Volumetric Fog consumes Volume-domain materials on meshes and particles, any number of point/spot/rect lights (shadowed only with "Cast Volumetric Shadow", about 3x cost), one directional light (CSM or VSM), one sky light, particle lights if Volumetric Scattering Intensity above 0, MegaLights lights; local fog volumes are analytic (no shadows, no light functions) unless voxelised into volumetric fog, where they become overlapping media, with density clamped (default 0.01) to limit reprojection leaks; max 32 per view; composition order is aerial perspective, height fog, local fog volumes, volumetric fog (Unreal docs, full). Self-shadowing of the fog is listed as unsupported.
- Hillaire 2020: sky and aerial perspective as separate small LUTs, existing verdict Should.

**Fog, haze, light fog, clouds, one medium.** They differ only in the parameter set and in which integrator can afford them: haze and light fog are low sigma_t with strong forward g, and they are the case where god rays show against a dark background; fog is the same with larger sigma_t; clouds and smoke are high sigma_t with high albedo, so multiple scattering matters and the single-scatter froxel model is wrong without an approximation (RDR2 and Frostbite 2016 use Wrenninge octaves, [existing](research-open-topics.md#volumetric-clouds)). Unreal states the same split: its docs advise a low global density plus a high directional-light scattering (g near 0.9) or locally raised density by Volume particles for stronger shafts. The Unreal local fog page says shafts need Volumetric Fog and a scattering distribution closer to zero; the two pages disagree on the g direction, so treat Unreal g guidance as art advice, not physics (evidence: both full).

### 2. God rays

**Mechanism.** Light shafts are the visibility term in the in-scattering integral. In a froxel volume, each froxel evaluates sun radiance times shadow-map visibility times phase times sigma_s, then the front-to-back integration accumulates it; shafts appear where visibility alternates along the ray. Frostbite 2015 says its old system used screen-space light shafts and that in the new system shafts come from sun scattering with cascaded shadow maps inside the froxel volume (full). Unreal says the same, with "Volumetric Scattering Intensity" and phase g as the authoring controls (Unreal docs, full). Hillaire 2020 gets mountain shadows on the atmosphere only in a per-pixel ray-march mode with CSM, 32 samples, 1.0 ms on a GTX 1080 ([existing](research-open-topics.md#sky-atmosphere)).

**What limits sharpness.**
- Froxel resolution: Frostbite default is 8x8 pixel tiles and 64 slices; at 1440p that is 320 x 180 cells, so one shaft edge is resolved to 8 pixels in screen space and to slice depth along the ray (full). RDR2 uses 160 x 88 x 64 to 160 m (existing).
- One shadow sample per froxel per frame: Frostbite names under-sampling aliasing under camera motion and fixes it with Halton jitter plus a 5% blend into reprojected history (full). Volumetric shadow maps from local lights are described as soft with no sharp details, with flicker for moving lights under high extinction (full).
- Temporal ghosting: Frostbite notes trails from animated media and moving lights. Unreal documents lighting trails on fast lights (muzzle flashes) and the workaround of scattering intensity 0. RDR2 deliberately does not temporally blend the scattered-light volume (only media and shadow inputs), using dithered lookups plus TAA instead (existing, full).
- Shadow-map resolution matters only after the above are fixed: the sun is sampled per froxel centre, so a 4k cascade is wasted if froxels are 8 px.

**Alternatives for crisp shafts.**

| Method | Idea | Evidence and numbers |
|---|---|---|
| Epipolar sampling, Engelhardt and Dachsbacher | Place expensive ray-march samples along epipolar lines and at depth discontinuities, interpolate elsewhere | I3D 2010, DOI 10.1145/1730804.1730823; abstract only |
| Yusov 2013 (Intel) | Epipolar sampling plus 1D min/max binary trees over shadow-map slices, per cascade; sample and README are BSD-labelled (GitHub shows Apache-2.0 on the licence file; the repo's own text says BSD), media assets excluded; no ms figures given on the README (evidence: README read, GPU Pro 5 chapter listed) |
| Chen, Baran, Durand, Jarosz 2011 | Epipolar-rectified shadow map, 1D min-max mipmap per row, camera rays become 1D height-field queries; I3D 2011 best presentation | DOI 10.1145/1944745.1944752; abstract (search summaries of project page). Disney patent, see section 6 |
| Per-pixel ray march with shadow map | Fixed 16 to 32 steps, blue-noise jitter, TAA; what Hillaire 2020 does for mountain shadow, what RDR2 does beyond 160 m at half resolution | existing, full |
| Analytic integration | Closed-form in-scattering for homogeneous media along a segment, visibility from a few shadow lookups; only for uniform fog bands | not found as a shipped game technique this pass (searched: SIGGRAPH Advances titles); listed as a possibility only |

All the epipolar variants assume a single directional or point light, homogeneous or exponential media and single scattering; they do not handle density-textured local volumes, particles or VDB. Their value for Heliogrim is the sun shaft through ground-level haze, the one place where froxel resolution is visibly insufficient.

**Meeting virtual shadow maps and the 2 km range.**
- Unreal supports VSM for the directional light in volumetric fog (Unreal docs, full): VSM is sampled per froxel, same as CSM. Nothing found on sharper shafts from VSM; the page range, froxel size and temporal filter, not the shadow source, set the limit (inference).
- A 2 km far plane at 64 slices with exponential distribution puts the first slice at a few metres and the last slices at tens to hundreds of metres in depth (inference, depends on the distribution constant); Unreal's own page warns that larger View Distance gives "under-sampling that can cause artifacts" (full); RDR2 stops at 160 m for stability (full). No shipped source found for 2 km, unchanged from the existing verdict.
- The structure that matches all shipped evidence is three layers: short froxel volume for local lights, particles and local fog volumes; a per-pixel or half-resolution raymarch (sun visibility from VSM or CSM, height fog, no local lights) from the froxel end to the horizon; Hillaire 2020 aerial perspective to 32 km. This is RDR2 plus Hillaire 2020, not an invention. What is unmeasured: the cost of a VSM lookup per ray-march step at 1440p on Ada (VSM page-table lookups per step are heavier than CSM; no figure found), and the seam match between froxel and ray march.

### 3. VDB and sparse volumes at runtime

**NanoVDB.** Pointer-less, single contiguous buffer, same tree as OpenVDB with extra min/max and bounding-box metadata for ray traversal; values mutable, topology not. The OpenVDB FAQ states it was tested with CUDA, OpenCL, OpenGL, DirectX 12, OptiX, Vulkan, HLSL and GLSL, and that CUDA is optional (FAQ, full; no memory figures given). `PNanoVDB.h` is the portable C99/GLSL/HLSL port: GLSL and HLSL default to 32-bit addressing, the buffer is read as 32-bit words, 8 and 16-bit reads mask and shift; layout bytes: grid header 672, tree 64, root base 28, upper node base 8224, lower node base 1056, leaf base 80 (first 100 kB of the header read; layout from the header, evidence: partial full). Writes are no-ops in GLSL. Consequence: a Vulkan/GLSL reader exists in-tree, Apache-2.0, no CUDA needed; cook-time conversion needs the C++ library. NanoVDB's own quantisation is described by the NeuralVDB paper as seldom above about 6x when low noise is required (abstract level). GPU traversal cost versus a baked brick/3D texture is unmeasured anywhere I found; the FAQ gives no number.

**Unreal Sparse Volume Textures (SVT) and Heterogeneous Volumes (HV)** (Unreal docs 5.9, full; both Experimental; the Epic roadmap lists HV as Beta, search summary).
- SVT format: page table (indirection) plus up to two physical tile textures A and B, each RGBA, up to 8 channels, formats 8-bit unorm, 16-bit float, 32-bit float; 2 or 3 lookups per sample; page table cap 2 GB; max virtual resolution 32k x 32k x 16k; unused channels cost no memory; VDB grids (float, double, half, 1 to 4 components) map to channels at import, doubles are converted to 8/16/32 bit.
- Animation: numbered VDB sequences import as one animated SVT; 24 fps default; streams with prefetch (3 frames default); falls back to coarser mips when streaming is slow; performance "tends to suffer" above roughly 30 to 50 MB per frame at 24 fps; stochastic mip filtering halves sample count; example scene streams at 2 GB/s instead of about 25 GB/s with the bandwidth limiter and screen-size scaling.
- HV real-time path: ray marching in the deferred model with an internal dense lighting cache (cap 1024 x 1024 x 512 voxels), defaults DownsampleFactor 1.0, MaxStepCount 512, shadow resolution 512; volume resolution automatic; self-shadow and indirect lighting opt-in; overlapping volumes can look blocky; shadow casting onto the environment is a project setting; the path tracer has "more complete support". Translucency compositing has a Beer shadow map (default) and an adaptive volumetric shadow map (Cinematic). It also renders SVT in volumetric fog and volumetric clouds via the same material path.
- Independent measurement: a survey on Unreal 5.4 HV (arXiv 2504.07485, abstract level via search summary; the PDF exceeded the fetch limit) reports an RTX 3500 Ada laptop at 20 fps for a large sparse dataset after patching int32 overflows. Not transferable.
- Reading: Epic's own path to authored volumes is VDB to SVT with a separate march per actor, and a lighter path (material sampled in volumetric fog or clouds) at fog resolution. Epic does not use NanoVDB for this.

**NeuralVDB** (Kim, Lee, Museth, NVIDIA; ACM TOG 2024, DOI 10.1145/3641817; arXiv 2208.04448; evidence: abstract plus search summaries). Hierarchical neural networks replace the lower VDB nodes; 10x to over 100x from already compressed VDB; one animated example 22.7 GB to 1.2 GB; needs training and a neural decode at sample time. The arXiv page names no code repository and no software licence; the repository status is therefore unknown. Verdict: Ignore for the runtime (decode cost, unknown licence, not a vendor-free route); possibly a cook-time curiosity.

**Nubis3** (Schneider, SIGGRAPH 2023, full per [existing](research-open-topics.md#volumetric-clouds)): 128^3 4-channel at 2 bytes = 4.19 MB over 4 km, compressed SDF march 2.2 to 4 ms, light volume amortised 0.1 to 0.2 ms every 8 frames. This is the practical template for authored clouds and sets the cost bar for imported volumes: a small baked dense grid plus SDF, not a general sparse tree walk.

**OpenVDB at cook time only.** Reading VDB with OpenVDB (C++, large dependency tree) at cook time and baking to runtime-friendly bricks or an SVT-like page table is what Unreal does at import. Runtime NanoVDB buys topology-free access to the original tree but irregular memory traffic. Recommendation direction (inference): runtime format is Heliogrim's own brick or page-table volume; NanoVDB only if a spike shows brick baking loses needed detail.

**Shadowing of and by volumes.**
- Frostbite 2015: extinction volumes in a 3-level frustum clip-map for off-view casters; per-light 3D transmittance maps (volumetric shadow maps, 32^3, march cost on PS4: spot 0.04 ms, point 0.14 ms); shared with opaques and particles; sun on particles by Fourier opacity maps (full).
- Unreal: translucency self-shadowing by Fourier opacity maps, "severe ringing" on opaque surfaces (Unreal docs, lit translucency, full); HV uses Beer or adaptive volumetric shadow maps (full).
- Deep shadow maps (Lokovic and Veach 2000, listed), opacity maps and half-angle slicing are the older family; the Jansen and Bavoil patent background compares to them (patent page read).
- Many local lights: Frostbite reuses the tiled light list (8x8 tiles 1.1 ms for 14 lights on PS4, light scattering total 2.0 ms; 16x16 tiles 0.5 ms), skipped where no scattering (full). That is the froxel-side cost model; the stochastic one-denoiser path is the sibling report's.

### 4. Particles and volumes sharing a base

**Shared base.** Both want the same froxel V-Buffer and the same per-light visibility. The published sharing is already complete in Frostbite 2015: particles are voxelised into an extinction cascade (uint volume, extinction 1.0 maps to 2048u, InterlockedAdd, convert to float16), per-emitter selectable method (default point, 2x2x2 cube or trilinear; high quality sphere); the extinction must be conservative: sigma_t' = sigma_t / (voxel count x voxel volume), otherwise large cascades overshadow; cost on PS4, 1k particles: 0.03 ms default, 0.25 ms high quality (full). Unreal implements the same idea as Volume-domain materials on particles: a particle contributes a sphere of density, "fully 3D with no billboards", GPU cost depends on 3D overdraw and instruction count (Unreal docs, full).

**Class split (recommendation, evidence-backed where noted).**

| Particle class | Representation | Why |
|---|---|---|
| Smoke, dust, mist, steam, fog wisps, fire smoke volume | Medium: inject sigma_s, sigma_a, sigma_e into the froxel V-Buffer, or local volume for large dense bodies | Frostbite 2015 and Unreal do it; lighting and shadowing from the same system as fog; no sort needed |
| Dense smoke near camera, explosions needing close detail | Local volume (baked flipbook or VDB sequence, HV-style march) | Froxel resolution too coarse up close; Unreal Niagara Fluids shows bounded 3D volume as scope ([existing](../topics/particles-foliage/research.md)) |
| Sparks, embers, debris, rain, leaves | Surface or billboard, additive or lit, no medium | Sub-froxel size, high contrast |
| Soft clouds of small sprites that must be lit | Billboard with lighting from the volume (light grid / froxel read) | Cheap, avoids per-particle voxel cost |
| Gaussian splats | not a particle class here; no source evaluated | outside this pass |

Volumetric billboards (Decaudin and Neyret, CGF 28(8), 2009, DOI 10.1111/j.1467-8659.2009.01354.x; abstract only) are an image-based approach for complex semi-transparent objects with parallax and no sorting; no shipped use found; Revisit only if an author asks for very large cloud-like particle fields.

**Lighting of lit translucent particles.**
- Unreal's translucency lighting volume: cascaded volume textures around the frustum, default dim 64 (doubling costs about 8x), inner distance 1500 and outer 5000 (cm), injects shadowed direct light from all movable lights and diffuse GI from the indirect lighting cache with one sample at the object centre; per-vertex vs per-pixel lighting modes (Unreal docs, full). Lit translucent surfaces lack direct specular; shadows by Fourier opacity maps; per-object shadows require fixed bounds.
- idTech 8 (SIGGRAPH 2025): per-vertex lit particles broke clustered binning for off-frustum vertices (search summary of the slide text, abstract level; Scribd copy, not opened).
- Frostbite: particles are lit from the same froxel light data and share the volumetric shadow system (full).
- Heliogrim implication (inference): since the froxel volume already holds sun, local lights and the GI probe layer per [existing](../topics/volumetrics-weather/research.md), lit sprites reading the froxel at their position (one lookup, plus a directional term from SH or the sun) is the cheapest shared base; per-pixel lighting only for surface-like sprites.

**Shadowing particles.** Fourier opacity mapping (Jansen and Bavoil, I3D 2010; NVIDIA 2011 white paper for opacity-mapped particles; abstract and white-paper title level) is the shipped method in Frostbite for sun on particles and in Unreal for lit translucency; it rings on opaque layers. NVIDIA holds a patent on it, see section 6.

**Sorting and OIT.** The ruled Q22.1 is weighted blended OIT first. Interaction: media particles injected into the froxel need no sort (they are summed); only the sprite remainder needs WBOIT, and WBOIT must not double count medium particles already in the froxel (rule: an emitter chooses one representation). Also Unreal's translucency receives fog per vertex by default and offers per-pixel compute; fog on transparents is applied per vertex in Frostbite (full), which interacts with WBOIT (the fog result is added per fragment before accumulation, inference).

### 5. Emissive particles as lights

What the sources say:
- Unreal: particle lights are opt-in per emitter and contribute to volumetric fog when Volumetric Scattering Intensity is above 0 (Unreal docs, full); the forum fix is a per-particle `LightVolumetricScattering` attribute (forum, pointer only). No cap, per-light cost or shadow support found on the docs (searched: Niagara Light Renderer reference, not found in this pass). A community article advises limiting count, radius and shadow casting (Chinese blog, pointer only).
- Frostbite 2015: sigma_e (emissive) is a first-class channel of the media V-Buffer, so an emissive particle can light nothing but still shine in fog without being a light (full). Emission in a froxel does not light other surfaces.
- Yuksel and Yuksel, "Lighting Grid Hierarchy for Self-illuminating Explosions", ACM TOG 36(4), SIGGRAPH 2017 (full for the first pages read): converts volumetric emission into many animated point lights, grids of successively lower resolution where each vertex is a light approximating the lights around it, continuous formulation to avoid flicker, pre-filtered volumetric shadows; offline (path-traced comparison 13 h vs 20 min). It is the published way to merge many small emitters without temporal flicker, but not a real-time engine result; the grid-of-lights idea transfers (inference), the shadow precomputation does not.
- MegaLights (SIGGRAPH 2025, via the sibling report): the "treat emissives as GI instead of lights" route is judged limited in quality for hidden emissive meshes (search summary, abstract level; I did not open the PDF).
- No published system found that clusters or merges emissive particles into a capped light set at runtime (searched: SIGGRAPH Advances and GDC, "particle lights clustered merged", "emissive particles Lumen", no hit). This is a gap; the design below is inference.

Design direction (inference, needs an experiment): emission as media always (free, sigma_e into the froxel); optional per-emitter "light" flag turns a bounded number of particles into point lights through a per-frame budget (top-N by intensity over distance squared, or a grid merge as in the 2017 paper); sparks and embers never lights; GI cache injection of emission only for emitters that last longer than a threshold (flicker avoidance), otherwise temporal instability of probes. Questions for the owner are listed in the report handback.

### 6. Patents and licences

| Item | Licence or patent | Evidence |
|---|---|---|
| OpenVDB and NanoVDB | Apache-2.0 since OpenVDB 12.0.0 (2024-10-31), previously MPL-2.0 (NanoVDB MPL-2.0 from first public commit 2020-08-20 per a third-party issue); `PNanoVDB.h` header is Apache-2.0; Apache-2.0 includes a patent grant | release notes page (search summary), PNanoVDB.h header read, NVIDIA Warp issue 2089 (pointer only). Check the exact version vendored |
| NeuralVDB | Paper on arXiv under the arXiv non-exclusive licence; no software licence or repo found | arXiv page read; patents: none found (searched: arXiv abstract page, general web search, no patent search done) |
| Nubis3 (Schneider) | Technique in slides; the author announced a Voxel Cloud Pack with licence not checked ([existing](research-open-topics.md#volumetric-clouds)); no patent found (searched: web search, title and author) | partial |
| Epipolar sampling, Engelhardt and Dachsbacher 2010 | no patent by the authors found (searched: web search by title and authors); US9280848B1 cites it as prior art | abstract |
| Yusov (Intel) sample | repo labelled Apache-2.0 on GitHub with a readme saying BSD; media assets excluded; archived 2021; no patent found (searched: web search "Intel epipolar patent", "Yusov patent") | README read |
| Chen, Baran, Durand, Jarosz 2011 (rectified shadow map, 1D min-max mipmap) | US 9,280,848 B1, assignee Disney Enterprises, priority 2011-10-24 (page inconsistently also shows 2011-06-10), granted 2016-03-08, adjusted expiry 2034-01-15, Google lists status "Active" (not a legal conclusion). Claim 1 requires an epipolar-rectified shadow map, a static acceleration structure per row, traversal per camera ray, and prefix sums for a texture term | Google Patents page read (only the first 100 kB of 138 kB). Reading of the claims is mine, not legal advice. A min/max tree over epipolar rows (Yusov) may fall inside or near claim 1; unresolved |
| Fourier opacity mapping, Jansen and Bavoil | US 8,723,865 B1, assignee NVIDIA, priority 2010-08-06, adjusted expiry 2031-07-11, Google lists "Active" with maintenance fees paid through the 12th year (2025-10-23). Claim 1 covers a per-primitive absorption function in one basis summed per light ray, transmittance from the aggregate; a dependent claim names a Fourier basis | Google Patents page read. Direct hit on FOM, in force for about 5 more years. Not legal advice |
| Weighted blended OIT, Hillaire 2015, Wronski 2014, Hillaire 2020 | Hillaire 2020 code MIT (existing). No patent found for the froxel method in this pass (searched: no dedicated patent search done) | partial |
| Jendersie and d'Eon phase function | No patent mentioned on the project page; code licence not stated | abstract |
| Unreal Engine docs and slides | Reading is fine; code and Epic slides are all rights reserved: use the methods, not the code | n/a |

Under the vendor policy (permissive licences only), FOM and the rectified-shadow-map epipolar method are the two risks. Alternatives that avoid both: Beer-law or transmittance volumes (Frostbite volumetric shadow maps; Unreal's HV Beer shadow map) for particles, and plain per-pixel ray march with TAA for shafts. Neither has a patent found (searched: no patent search done for these, only absence of mention in sources read).

## Candidate methods

| Method | What it needs | Cost figures (hardware) | Limits and failure cases | Patent or licence | Verdict |
|---|---|---|---|---|---|
| Froxel V-Buffer media (Hillaire 2015) with analytic per-froxel integration | Frustum 3D textures, light list, CSM or VSM | 0.83 ms (16x16 tiles) to 2.95 ms (8x8 tiles) PS4 900p, 64 slices, 14 lights | Soft shafts, ghosting under motion, under-sampling at range | none found | **Should** (short range) |
| RDR2-style far raymarch beyond froxels | Half-resolution rays, temporal reconstruction | 1.31 ms + 0.23 ms reconstruction, base PS4 | Drops local lights, local fog volumes, probes | none found | **Should** (default beyond froxels, replacing 2 km froxels) |
| 2 km froxel far plane (Q21.1) | Same volume with exponential slices | no source | Unreal docs warn of artifacts; RDR2 unstable far out | none | **Can** (as W21.0 spike arm only) |
| Hillaire 2020 aerial perspective to 32 km | 32^3 LUT | 0.04 ms (GTX 1080) | No local media | MIT demo | **Should** (existing) |
| Per-pixel sun shaft march with VSM/CSM | Shadow lookups per step | Hillaire 2020 32 samples 1.0 ms GTX 1080 (sky mode); VSM step cost unmeasured | Cost with page-table lookups; noise needs TAA | none found | **Can** |
| Epipolar sampling + 1D min/max (Yusov, Chen) | Epipolar warp, light slices | no ms figures read | Single light, simple media; Disney patent risk for the rectified variant | US9280848B1 (to 2034) for rectified shadow map; Yusov sample BSD/Apache | **Ignore** unless a spike shows froxel plus ray march fails |
| Particle injection into froxels (Hillaire 2015) | Cascaded extinction volume, atomics | 0.03 ms to 0.25 ms per 1k particles, PS4 | Needs conservative extinction rule; froxel-resolution detail | none found | **Should** |
| Volume-domain particle materials (Unreal) | Material domain, 3D overdraw | cost varies with overdraw; no figure | Graph cost per particle | n/a | **Can** (shape reference) |
| Heterogeneous volumes as local volume (SVT + march) | Brick or page-table volume, march, lighting cache | UE: no ms figures in docs; budget caps listed | Experimental in UE; memory 30 to 50 MB per frame at 24 fps limit | none | **Can** (second step) |
| NanoVDB runtime reading in Vulkan | PNanoVDB.h GLSL | none found | irregular access; static topology | Apache-2.0 | **Revisit** (cook-time bricks first) |
| NeuralVDB | training, neural decode | 10x to 100x smaller (not ms) | unknown licence, decode cost | unknown | **Ignore** |
| Nubis3 voxel clouds | 128^3 4-ch bricks + SDF | 2.2 to 4 ms console | content-bound | author pack licence unchecked | **Can** (existing) |
| Fourier opacity maps | 2 to 4 coefficient textures per light | Unreal uses them; no ms read | Ringing on opaque; ringing artefacts | NVIDIA US8723865 (to 2031) | **Ignore** (use transmittance volumes) |
| Frostbite-style 3D volumetric shadow maps / Beer shadow maps | 3D transmittance per light | 0.04 ms spot, 0.14 ms point at 32^3 PS4 | soft, flicker when moving | none found | **Should** |
| Weighted blended OIT for sprite remainder | accumulation + revealage targets | ruled Q22.1 | no ordering correctness | none found in this pass | **Should** (ruled) |
| Lighting-grid-hierarchy merging of emitters | grid of lights, filtered shadows | offline (20 min vs 13 h path tracing) | not real-time | none found | **Revisit** |
| Emission as sigma_e only | froxel channel | free (one channel) | does not light surfaces | none | **Should** |
| Particle lights with a hard budget | light-list slot per light | no engine figure | cap and priority rules unpublished | none | **Can** |

## Tension with rulings

- Q21.1 (2 km froxel far plane): all shipped evidence read here again (RDR2 160 m, Unreal "under-sampling" warning, Frostbite 64 slices) supports a short froxel range plus ray march plus aerial perspective. No new source supports 2 km. Not a change to the ruling; reinforces the existing W21.0 two-arm measurement.
- Q21.2 (VDB via NanoVDB later): Apache-2.0 and Vulkan/GLSL support hold, but Epic's shipped path is SVT bricks, not NanoVDB, and NanoVDB runtime cost is unmeasured. The ruling stands; this report suggests that "NanoVDB reader" at import and a brick runtime format are separable decisions.
- Q22.1 (WBOIT first): compatible; the rule is that medium particles never enter the OIT accumulation.
- Vendor policy: Fourier opacity maps and the rectified-shadow-map epipolar method sit under live patents (NVIDIA to 2031, Disney to 2034). These are patents, not licences, and the vendor policy names licences; flagged for the owner, not decided here.
- Q20.2 (probes for diffuse GI): the froxel volume reading the probe layer is consistent with RDR2 and Frostbite 2015; emissive particles injected into probes are unpublished.

## Gaps and proposed experiments

1. Froxel range, on the RTX 4070 at 1440p: arm A = 2 km froxels, 64 and 128 slices; arm B = 160 m froxels plus half-resolution ray march (sun visibility from VSM) plus aerial perspective. Scene: a mountain valley with a low sun and a dust-haze layer. Measure total ms, shaft edge sharpness against a 64-sample per-pixel reference (SSIM or visual), seam visibility, ghosting under 90 deg/s yaw. Result decides Q21.1.
2. VSM versus CSM visibility cost in a ray-march step: time one 32-step march at 1440p half-res with VSM lookups and with CSM. Decides whether the far march can use VSM or needs a cascade of its own.
3. Shaft sharpness without epipolar: at 8x8 froxel tiles vs 4x4 tiles vs a per-pixel march. If 4x4 plus TAA passes the authored-quality bar, no epipolar method and no patent exposure.
4. Particle injection: voxelise 100k smoke particles with the conservative extinction rule into a 160 x 90 x 64 volume (Frostbite uses 1k per 0.03 ms on PS4 at its default); measure ms on the 4070, compare to billboards with a froxel lookup for lighting.
5. VDB: bake one real VDB cloud (say 256^3) into a brick or page-table volume and compare march cost and memory with PNanoVDB GLSL traversal on the 4070; plus the Unreal rule of thumb (30 to 50 MB per frame at 24 fps) for an animated sequence. Decides NanoVDB runtime versus bricks.
6. Particle lights: budgeted point lights from emitters with N = 8, 32, 128 against emission-as-sigma_e only; measure ms through the stochastic light path (sibling report) and flicker as frame-to-frame luminance variance. Decides the cap and merge rule.
7. Check patents with a lawyer or the owner's policy before using FOM or rectified epipolar shadow maps; neither is needed by the first-step design.
8. Not read in full: the Jendersie paper and fit coefficients; Hillaire 2015 PPTX itself (only a transcription read); Wronski 2014 slides; Chen 2011 PDF; Engelhardt 2010 PDF; Yusov GPU Pro chapter; the Unreal HV arXiv survey; NeuralVDB full text; Jansen and Bavoil FOM paper; idTech 8 particles slide. Open questions: numbers for god-ray cost under VSM, any shipped runtime merging of emissive particles into lights, a licence statement for NeuralVDB code.

## Sources

1. Hillaire, S. Physically Based and Unified Volumetric Rendering in Frostbite. SIGGRAPH 2015, Advances in Real-Time Rendering. Read via transcription at https://www.slideshare.net/slideshow/physically-based-and-unified-volumetric-rendering-in-frostbite/51840934 (full text of transcription; slide numbers not verified). DOI of the course talk 10.1145/2776880.2787702 (from a third-party note, pointer only).
2. Hillaire, S. A Scalable and Production Ready Sky and Atmosphere Rendering Technique. EGSR 2020. https://sebh.github.io/publications/egsr2020.pdf (existing, full).
3. Bauer, F. Creating the Atmospheric World of Red Dead Redemption 2. SIGGRAPH 2019 Advances (existing, full: [entry](research-siggraph-2019-2023.md#rdr2-atmosphere)).
4. Wronski, B. Volumetric Fog. SIGGRAPH 2014 Advances. https://advances.realtimerendering.com/s2014/wronski/bwronski_volumetric_fog_siggraph2014.pdf (listed).
5. Jendersie, J., d'Eon, E. An Approximate Mie Scattering Function for Fog and Cloud Rendering. SIGGRAPH 2023 Talks. https://doi.org/10.1145/3587421.3595409 (abstract; project page https://research.nvidia.com/labs/rtr/approximate-mie/).
6. Epic Games. Volumetric Fog, Local Fog Volumes, Heterogeneous Volumes, Sparse Volume Textures, Lit Translucency in Unreal Engine (UE 5.9 docs, all read 2026-12-09, full): https://dev.epicgames.com/documentation/en-us/unreal-engine/volumetric-fog-in-unreal-engine , .../local-fog-volumes-in-unreal-engine , .../heterogeneous-volumes-in-unreal-engine , .../sparse-volume-textures-in-unreal-engine , .../lit-translucency-in-unreal-engine
7. Engelhardt, T., Dachsbacher, C. Epipolar Sampling for Shadows and Crepuscular Rays in Participating Media with Single Scattering. I3D 2010. https://doi.org/10.1145/1730804.1730823 (abstract).
8. Yusov, E. High Performance Outdoor Light Scattering Using Epipolar Sampling. GPU Pro 5, 2014. Sample: https://github.com/GameTechDev/OutdoorLightScattering (README read; chapter listed).
9. Chen, J., Baran, I., Durand, F., Jarosz, W. Real-Time Volumetric Shadows using 1D Min-Max Mipmaps. I3D 2011. https://doi.org/10.1145/1944745.1944752 , https://cs.dartmouth.edu/~wjarosz/publications/chen11realtime.pdf (abstract).
10. US 9,280,848 B1, Disney Enterprises. https://patents.google.com/patent/US9280848B1/en (read, first 100 kB).
11. Jansen, J., Bavoil, L. Fourier Opacity Mapping. I3D 2010 (listed); US 8,723,865 B1, NVIDIA. https://patents.google.com/patent/US8723865 (read). NVIDIA white paper Fast rendering of opacity-mapped particles using DirectX 11, 2011: https://developer.download.nvidia.com/assets/gamedev/files/sdk/11/OpacityMappingSDKWhitePaper.pdf (listed).
12. OpenVDB / NanoVDB FAQ. https://www.openvdb.org/documentation/doxygen/NanoVDB_FAQ.html (read). PNanoVDB.h https://github.com/AcademySoftwareFoundation/openvdb/blob/master/nanovdb/nanovdb/PNanoVDB.h (first 100 kB read). Licence change: https://www.openvdb.org/documentation/doxygen/changes.html , https://github.com/NVIDIA/warp/issues/2089 (pointer).
13. Kim, D., Lee, M., Museth, K. NeuralVDB. ACM TOG 2024, https://doi.org/10.1145/3641817 ; https://arxiv.org/abs/2208.04448 (abstract).
14. Schneider, A. Nubis3. SIGGRAPH 2023 Advances (existing, full).
15. Decaudin, P., Neyret, F. Volumetric Billboards. CGF 28(8), 2009. https://doi.org/10.1111/j.1467-8659.2009.01354.x (abstract).
16. Yuksel, C., Yuksel, C. Lighting Grid Hierarchy for Self-illuminating Explosions. ACM TOG 36(4), 2017. https://doi.org/10.1145/3072959.3073604 (first pages and outline read).
17. Epic Games. MegaLights: Stochastic Direct Lighting in Unreal Engine 5. SIGGRAPH 2025 Advances. https://advances.realtimerendering.com/s2025/content/MegaLights_Stochastic_Direct_Lighting_2025.pdf (via sibling report and search summary only).
18. Rendering Large Volume Datasets in Unreal Engine 5: A Survey. arXiv 2504.07485 (search summary only; authors not verified, described by the summary as a GEOMAR survey).
19. Pointers only, not evidence: Epic forum thread on Niagara light renderer and volumetric fog, https://forums.unrealengine.com/t/niagara-light-renderer-and-volumetric-fog/252298 ; Epic public roadmap Heterogeneous Volumes, https://portal.productboard.com/epicgames/1-unreal-engine-public-roadmap/c/1710-heterogeneous-volumes-beta
