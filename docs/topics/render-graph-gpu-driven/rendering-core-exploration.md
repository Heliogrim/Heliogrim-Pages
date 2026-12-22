# Rendering Core (Exploration)

**Status**: exploration, 2026-12-09. Nothing here is decided. Every recommendation is a proposal built on nine research reports of the same day; every cost figure comes from another engine and other hardware unless it says otherwise. Rulings named in the text stand as they are; where evidence points against one, it is listed under [tensions](#5-tensions-with-rulings) and not changed.

**Origin**: owner request of 2026-12-09: which stages and methods the rendering core should use, from materials to post, with sources, a plan and experiments. This page extends the [rendering composition exploration](rendering-composition-exploration.md) (engine shape, effect blocks, materials) with the content of each stage.

**How it was made**: nine research agents, one area each, wrote the reports in the table below. The controller wrote this page from the agents' closing summaries; the report bodies were not re-read by the controller, so a claim here is only as strong as the evidence level its report states (`full`, `abstract`, `listed`). Post-processing got no new research: the [post-processing design](../materials-post/post-processing-design.md) (W23.1, rev 2.1) is in review with its own licence and patent screen.

| Area | Report |
|---|---|
| Materials, slabs, forward or deferred | [materials](../../sources/research-rendering-core-materials.md) |
| Hybrid raster, visibility buffer, occlusion culling | [visibility](../../sources/research-rendering-core-visibility.md) |
| Light types, many lights, shadows | [lights and shadows](../../sources/research-rendering-core-lights-shadows.md) |
| GI systems, trace scene, far field | [GI architecture](../../sources/research-rendering-core-gi-architecture.md) |
| Probe storage, placement, leaks, guiding | [GI probes](../../sources/research-rendering-core-gi-probes.md) |
| Fog, god rays, clouds, VDB, particles | [volumetrics and particles](../../sources/research-rendering-core-volumetrics-particles.md) |
| Foliage | [foliage](../../sources/research-rendering-core-foliage.md) |
| Hair and fur | [hair and fur](../../sources/research-rendering-core-hair-fur.md) |
| Water, refraction, translucency | [water and translucency](../../sources/research-rendering-core-water-translucency.md) |

## 1. The frame, stage by stage (proposal)

| # | Stage | Method proposed | Owner topic |
|---|---|---|---|
| 1 | Cull | Two passes against the previous frame's depth pyramid: test all, draw, rebuild pyramid, retest the rejected set with current bounds | S15 |
| 2 | Raster (*Amended 2026-12-10: compute software raster first, vertex-pulling hardware path second; mesh shader is a measured option, see [position](../micropolygon/research.md#frame-architecture-position-2026-12-10)*) | Per cluster: mesh shader or compute rasteriser, both writing one 64-bit `{depth, id}` target with an atomic max | S15, S18 |
| 3 | Shade opaque | Compute shading binned per material class. One or two closures: material and light loop fused. More: a material buffer for those tiles only | S16 |
| 4 | Direct light | Sun and a few hero lights: virtual shadow maps plus a screen-space contact pass. All other local lights: stochastic sampling, screen trace then ray query on a coarse proxy, one denoiser | S19 |
| 5 | Indirect light | First bounce per pixel or screen probe (screen march, then ray query on the proxy). Further bounces from a camera-centred probe volume or hash cache. A coarse far-field set bounds the trace scene | S20 |
| 6 | Water | Own pass after opaque lighting, own depth, depth-based absorption and scattering | S22, S30 |
| 7 | Hair | Own pass: compute strand rasteriser into layered targets, composited as a blended layer | new |
| 8 | Media | Short froxel volume (about 160 m) for fog, local lights and medium particles; half-resolution sun march beyond; aerial perspective; clouds | S21 |
| 9 | Translucents | One refractive front layer (tiered refraction), then weighted blended for the rest | S22 |
| 10 | Post | As designed in W23.1 | S23 |

## 2. Per area

### 2.1 Materials and the lighting model

- The fixed layer set (base, clearcoat, sheen, subsurface) and an author-built slab system are one mechanism. OpenPBR is the same slab algebra as Unreal's Substrate (mix, layer, coverage) with a fixed tree.
- Cost grows almost linearly with the number of slabs (Epic's documentation). Substrate's fallback blends parameters into fewer closures, which changes the look.
- No published algorithm compiles a slab tree to a per-pixel closure budget. Substrate's procedure uses empirical rules and has no error metric. An own system is new work.
- Substrate stores 12 to about 76 bytes per pixel. Every shipped visibility-buffer renderer the report read still writes a G-buffer between material evaluation and lighting.
- **Proposal**: the slab algebra is the compiler's internal form, the fixed OpenPBR-like tree is the preset (keeps Q16.1). Tiles are classified by closure count; one or two closures run fused with the light loop, a complex tier gets a material buffer. No shipped example of the fused hybrid exists (experiment M1).
- Forward is forced by less than expected: Substrate keeps hair and eye on its deferred complex path. What remains is author code that reads lights itself.

### 2.2 Visibility and culling

- The owner's concern (previous-frame depth only works for stable silhouettes) holds for efficiency, not for correctness. A stale pyramid costs overdraw or a busier second pass. Correctness breaks only when a current-frame bound is too small (skinning, vertex animation, displacement).
- Drawing last frame's visible set first is the variant Epic rejects: level-of-detail selection and streaming change the set between frames.
- Nanite decides per cluster and sends clusters with triangle edges under about 32 px to software (about 96 percent of clusters in its demo). The owner's thesis found 2x2 to 4x4 px per triangle on a Vega 56. No crossover is published for RDNA3 or Ada (experiment V1).
- Material lookup at shading: visible cluster, then triangle, then material slot, then the instance's material.
- One indirect dispatch per material bin is costly in Vulkan because plain indirect dispatch cannot switch pipelines; most bins are empty each frame. `VK_EXT_device_generated_commands` (Q12.3) was not examined by the report.
- **Proposal**: every deformation tier of Q16.10 carries a bound contract: derived (skinning) or declared (vertex animation, displacement).

### 2.3 Lights and shadows

- Virtual shadow maps do not carry many local lights: Epic's many-light demo overflowed a 4 GB page pool, and Epic uses them mainly for the sun.
- Ray query cannot see micropolygon detail on the baseline: the cluster acceleration structure extension is NVIDIA-only and unratified. Local-light shadows come from a proxy; a contact pass covers the last pixels.
- Emissive surfaces: proposal of one mode per source (GI only, proxy area light, triangle light). This is an inference, not a shipped design.
- Light units, range window and IES handling follow the Frostbite 2014 course notes.
- Omnidirectional shadows stay open: no usable source for dual paraboloid, cube pages untested.

### 2.4 Global illumination

- Corrections to the owner's attributions: Frostbite uses surfels (now with octahedral probes as fallback). Lumen's screen probes are only the first bounce; a world radiance cache and a surface cache of cards carry the rest. Unity's adaptive probe volumes are baked. Godot ships SDFGI.
- Every 2024 to 2025 shipped system marches the screen first and then traces a coarse proxy. None traces clusters. A global signed distance field is only Lumen's software fallback.
- No shipped system evaluates the full material at a GI hit. **The material compiler must export a simplified surface for GI.**
- Far field: capping trace distance destroyed distant sky occlusion in Lumen; the fix was a separate coarse far-field set.
- Radiance cascades: constant size per cascade holds in 2D only. In 3D the finest cascade dominates (the report's own derivation). One 3D implementation has numbers, without moving objects or a memory figure.
- The owner's cosine and sine distance encoding was not found as a published probe scheme. Nearest: mean and mean-squared distance with a Chebyshev bound (the bound is the confidence weight), and four-moment distance.
- A gap narrower than a probe texel is averaged away and mostly missed by the probe's rays (inference). Only pixel-rate tracing restores that light; no probe-level fix for nets, gratings or foliage was found.
- Guiding from last frame's radiance is real-time capable but cannot find new light; it needs a uniform floor.
- Depth-peeled probe placement has no published precedent.
- Only figure on the baseline GPU: Assassin's Creed Shadows at 1440p, about 2.65 ms diffuse, 3.2 ms specular, 0.7 to 1.2 ms probe update (text-extracted table).

### 2.5 Volumetrics and particles

- One media model covers fog, haze, clouds, smoke and medium particles: scattering, absorption, one phase parameter, emission, added into one froxel volume.
- God rays are shadowed in-scattering in that volume. Sharpness is limited by froxel size, one shadow sample per froxel and temporal ghosting.
- Every shipped source uses a short froxel range, a ray march beyond and aerial perspective.
- VDB: read at import, bake to a brick format for runtime; a shader-side NanoVDB reader exists under Apache-2.0, cost unmeasured.
- Smoke, dust and mist are injected as media and never go through weighted blended transparency. Sparks and debris stay sprites.
- Emission written into the volume gives glow without a light. Particle lights are a budgeted per-emitter flag. No published runtime merge of many emitters into few lights.

### 2.6 Foliage

- Epic states real leaf geometry is faster than masked cards on a visibility-buffer renderer, without publishing numbers.
- The owner's cards-far, geometry-near idea is the classic direction; its weak half is the far field, where masked overdraw is worst. Nanite Foliage replaced far cards with voxels. Verdict: revisit after measurement (experiment F1).
- Skinned wind gives tight derived bounds; per-vertex noise forces worst-case bounds. Shadow page caching needs animation gated by distance.
- A thin-walled transmission lobe on a single surface stays the right leaf model (Habel 2007: diffusion range of a few millimetres). Giving leaves thickness adds silhouette only (inference).
- Ray tracing sees foliage as a static or opaque proxy. Opacity micromaps cannot be relied on.

### 2.7 Hair and fur

- No shipped system writes strands into the opaque visibility buffer. Hair is a separate blended pass.
- Closest fit to the existing rasteriser: MachineGames' layer stack (three atomic-min depth layers plus additive coverage), 1.6 to 2.4 ms for the whole hair system on consoles.
- Shading: single-lobe model per strand vertex. Shadowing: ray-marched density volume.
- Fur at scale: strands near, cards or shells mid, plain mesh far. Shipped games kept cards or shells for most animals.
- Long, thick, collision-deforming fur: no shipped example found. Own experiment (H2).
- Scales (dragon, wyvern) are a materials case: opaque geometry with optional subsurface or clearcoat.

### 2.8 Water and translucency

- Author control matches shipped practice: refraction is a per-material tier (none, normal offset, thickness, rough, ray-traced with a bounce cap). No frame cost is published for any tier.
- Water runs in its own pass after opaque lighting with a homogeneous medium.
- Underwater is keyed on an authored water volume. The owner's composition (correct underwater world, artificial distortion of the world above) has no precedent; it is experiment W2.
- Caustics baseline: a projected texture as a light function on the sun. Surface-derived caustics touch two NVIDIA patents.
- Render refraction is view-only; gameplay queries never see refracted positions.

### 2.9 Post

No change. Owner calls 41, 42, 43, 45 and 46 of the [post-processing design](../materials-post/post-processing-design.md) are open.

## 3. One equation, split by estimator (proposal)

The owner asked whether an own approximation of the light transport formula is appropriate. The proposal is not a new formula but a fixed split of the rendering equation, so each stage owns one term and no light is counted twice.

Outgoing radiance at a visible point `x` towards the eye `o`:

`L(x,o) = Le(x,o) + sum over closures k of w_k * integral f_k(x,i,o) * Li(x,i) * cos(i) di`

`Li` is split by where the light last left a surface or a source:

| Term | What it is | Estimator | Stage |
|---|---|---|---|
| `Le` | Own emission | Exact | 3 |
| Sun and hero lights | Direct, few sources | Analytic light times shadow map visibility times contact visibility | 4 |
| Local lights | Direct, many sources | One or a few sampled lights per pixel, visibility by screen trace then proxy ray, denoised | 4 |
| Near indirect | One bounce, short range | Screen march; hit colour from the previous frame | 5 |
| Far indirect | One bounce and more | Proxy ray; hit shaded from the simplified surface plus the cache | 5 |
| Cache | Bounces two and up | Probe or hash cache fed by its own result of the previous frame | 5 |
| Media | In-scattering and transmittance along the eye ray | Froxel integration, march beyond | 8 |

Rules that keep the split consistent:

1. Emissive surfaces enter exactly one of: local lights (as proxy or triangle light) or indirect (through hits). The mode is per source.
2. The slab compiler emits, per material, the closure list for stage 3, a simplified surface (albedo, emission, one roughness) for hits in stage 5, and a coverage class (opaque, masked, strand, medium).
3. Every closure states its directional albedo, so a white furnace test can be run per closure, per operator and per stack.

What is own here: the fused resolve for one or two closures, the per-source emissive mode and the compiler outputs. Each needs its experiment before it becomes design.

## 4. Experiments

All on the RTX 4070 at 1440p unless stated. Full specifications are in the reports.

| ID | Measure | Decides |
|---|---|---|
| V1 | Software or hardware crossover: cluster edge length 1 to 64 px, also on an RDNA3 card | The split constant; per cluster against per triangle |
| V2 | Cost of 100, 1000, 4000 empty indirect dispatches in Vulkan | Bins per material or per material class |
| V3 | Two-pass culling under fast motion, cuts and teleports; culling on against off | Culling cost; non-conservative bounds |
| M1 | Fused resolve with 1 to 4 closures against closure buffer plus tiled lighting, 128 lights | The closure cap; whether the hybrid is viable |
| M2 | Merge error at 3, 2, 1 closures against a path-traced layered reference | Whether merged results may ship |
| L1 | Shadow page pool and cost: sun plus 1, 8, 32 local lights on a 1 km² foliage scene | How many lights may use shadow maps |
| L2 | Stochastic direct light with 100 and 500 shadowed lights | Local-light path budget |
| L3 | Proxy-traced against full-detail shadows, with and without contact pass | Whether the mismatch is acceptable |
| G1 | Common GI spike: quarter-resolution rays plus probes, hash cache, sparse cascade; thin wall, corner and net scene | GI architecture (W20.0) |
| G2 | Thin-gap leak scene: slits 1 to 10 cm, net, grating; mean and mean-squared distance at 16 and 32 texels, four-moment distance, per-pixel rays | Probe storage; where pixel-rate rays are needed |
| G3 | One trace scene against near plus far-field set | Far-field design |
| A1 | Froxel 2 km against 160 m plus march plus aerial perspective | Q21.1 |
| A2 | 100k smoke particles as media against lit billboards; baked VDB bricks against shader NanoVDB | Particle and VDB paths |
| F1 | Cards against geometry against the owner's transition on 100k trees; depth layers, raster and shadow cost at 10 to 1000 m | Foliage representation |
| F2 | Shadow page invalidation: per-vertex noise, skinned wind, distance gates | Wind design |
| H1 | MachineGames layer stack on the engine's rasteriser, 64k strands, against a 16x MSAA reference | Hair pass |
| H2 | Thick long coat on a capsule collider: culling, motion vectors, upscaling | Deforming fur |
| W1 | Cost of each refraction tier | The tier ladder |
| W2 | The owner's underwater composition, waterline seams | Underwater design |

Suggested order: V1, V2 and M1 first (they fix the opaque path everything else reads), then L1 to L3 and G1 to G2.

## 5. Tensions with rulings

| Ruling | Evidence |
|---|---|
| Q15.2, Q15.4 (thin G-buffer, one opaque path) | An open stack above two or three closures is not thin without the fused hybrid. Hair conflicts only if it counts as an opaque surface |
| Q16.9 (open, author-built models) | No consumer at GI hits unless materials export a simplified surface; no published budget compiler |
| Q18.2 ("pixel-sized clusters" for the compute path) | Nanite's software share is far larger (edges under about 32 px) |
| Q19.1 (virtual shadow maps required) | Holds for the sun and hero lights; cannot carry many local lights; with foliage only with distance gates |
| Q20.1 default (global SDF) | Contradicted: shipped systems use screen march plus proxy ray query |
| Q21.1 (2 km froxel far plane) | No shipped source supports it; found again by this run |
| Q22.1 (weighted blended first) | Not for hair, not for medium particles; the failure bar should name refractive glass |
| Q12.2 (required hardware) | Opacity micromaps, cluster acceleration structures and the hardware strand primitive cannot be assumed |
| Per-cell probe payloads (S20) | No published precedent; baked validity masks conflict with nothing being baked |

## 6. Questions for the owner

| # | Question | Recommendation | Why |
|---|---|---|---|
| R1 | Do live patents on published algorithms count under the vendor policy (ReSTIR, guided probe rays, Fourier opacity mapping, rectified epipolar shadows, surface caustics)? | Yes: a claim-level read before adoption, as call 45 of the post design already proposes | Six reports raised it; all searches were web screens, not clearance |
| R2 | May the material compiler derive a simplified surface per material for GI hits? | Yes | Every shipped system does |
| R3 | Is a per-material-class uber shader acceptable for opaque shading bins? | Decide after V2 | Per-material bins are costly in Vulkan |
| R4 | Must vertex animation and displacement declare a maximum, with the author carrying the risk? | Yes, with skinned deformation deriving its bound | Culling correctness depends on it |
| R5 | Is a shadow mismatch between proxy-traced local lights and full-detail geometry acceptable? | Decide after L3 | No baseline path traces cluster detail |
| R6 | How many shadowed lights per pixel does the content need? | Owner input | Sets the local-light budget |
| R7 | May hair be a separate blended pass outside the opaque visibility buffer? | Yes | No shipped system does otherwise |
| R8 | Card or shell fallback for animals; how many strand-quality animals at once? | Fallback yes; count is owner input | Shipped games kept cards or shells |
| R9 | May a merged, approximate closure result ship without a fidelity metric? | Only after M2 defines one | No published metric |
| R10 | A bounded per-light author hook inside the deferred resolve? | Not before M1 | No outside evidence |
| R11 | God-ray crispness: a quality bar or is froxel softness acceptable? | Owner input | Decides A1's pass criterion |
| R12 | Animated VDB sequences required? Particle lights with shadows? | Owner input | Memory (30 to 50 MB per frame in Unreal's guide) and light budget |
| R13 | Default for glass: no refraction or normal offset? Where does the refraction cap live? Water body as an authored volume? | Normal offset; cap per volume; yes | Shipped practice |
| R14 | Rigid-part skinned wind, or leaf flutter as well? | Owner input | Flutter costs bounds and shadow caching |
| R15 | Source of the cosine and sine "hit distance and hit angle" probe encoding? | Owner input | Not found in the literature search |

## 7. Not verified

- The controller did not re-read the nine report bodies.
- Patents: web search only in every report; several patent pages could not be opened.
- Read at abstract level or not at all: the offline layered-material papers (Belcour 2018, Jakob 2014 and others), Epic's virtual shadow map documentation, later Nanite and Lumen version changes, the fog phase-function paper of 2023, the epipolar sampling papers, several hair and fur papers, several water talks.
- Whether Substrate is Beta or production-ready is unresolved between two sources.
- Thick translucent solids and omnidirectional shadows are only partly answered.
