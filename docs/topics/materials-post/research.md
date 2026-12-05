# Research: Materials v2, Transparency and Post-Processing

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](index.md) and [work packages](work.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W16.1 (material model, Q16.1, Q16.2, geometry-effect variants, merge and uber-shader analysis from Q15.2), W22.1 (OIT, refraction, Q22.1), W23.1 and W23.3 (post chain, tone map, output transform, upscaler seam, Q23.1, Q23.2). Execute chunks W16.2, W22.2, W23.2 are not researched separately.

Owner rulings taken as binding: thin G-buffer with geometry-effect variants (Q15.2 and the [composition exploration](../render-graph-gpu-driven/rendering-composition-exploration.md)), uber-shader analysis only after a dispatch-count measurement (Q16.4), AgX game view with PBR Neutral for asset verification (Q23.1), fixed layer set with a seam (Q16.1), own canonical parameters (Q16.2), FSR only (Q23.2), moment OIT only on failure of a quality bar (Q22.1).

Reused from existing reports instead of refetching: BRDF set, energy compensation, diffuse, specular AA, specular occlusion, subsurface, sheen, white furnace, physical units, decals and blend layers ([open topics](../../sources/research-open-topics.md#brdf-and-material-model)), Filament, TLOU2, Nanite ([2019 to 2023](../../sources/research-siggraph-2019-2023.md)). Evidence levels for those are as recorded there (all "fetched" there, so `full` unless noted). New fetches this session cover OIT, AgX, HDR output, FSR, Substrate and post-chain talks.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Base-layer BRDF | Filament lobe set + GGX height-correlated Smith, Turquin multiscatter in DFG LUT, white furnace golden | EON diffuse (cost spike first); Kulla-Conty in the path-traced reference | Burley normalised-diffusion screen-space SSS cost on desktop | Lambert-only shortcuts as the final answer; Disney 2012 as spec |
| Layer model and interchange | OpenPBR as semantic reference, fixed layers behind a seam | Substrate-style open stack at the Q16.1 later date | Substrate production status (Beta in UE 5.9 docs) | Standard Surface, Enterprise PBR as engine vocabulary |
| Thin G-buffer, variants, uber | One resolve shader per material class + geometry-effect variants; measure dispatch count | Unify prototypes equal up to constants | Wider uber-shader merge | Fat deferred G-buffer (160 to 192 bit) |
| Specular AA, occlusion | Tokuyoshi-Kaplanyan JCGT 2021 kernel, Lagarde specular occlusion, multibounce AO | Cook-time Toksvig prefilter; GTSO cones | LEAN, LEADR | Doing none |
| OIT | Weighted blended OIT first, sorted forward for refractive glass | MBOIT as the Q22.1 fallback | Per-pixel lists | Depth peeling |
| Tone map and output | AgX (game view) and PBR Neutral (asset check) behind one interface; scRGB FP16 on Windows; display-referred SDR white scaling | HDR10 R10G10B10A2 as a bandwidth option | Display-adaptive HDR tone mapping | ACES as default |
| Post chain | TAA with jitter + motion vectors from day one; Jimenez CoD bloom, DoF, motion blur recipes | Karis-style history handling variants | Frame generation | DLSS, XeSS vendor SDKs (ruling) |
| Upscaler seam | Inputs contract (jitter, MV, depth, exposure, reactive mask) | FSR 2.2 / 3.1 via MIT SDK | FSR 4 (hardware-gated) | Other vendor SDKs |

## Base layer and layer model  (Serves: W16.1, Q16.1, Q16.2)

- Filament is the only complete, open real-time reference for the lobe set (GGX, height-correlated Smith, Schlick, Kelemen coat, Charlie sheen, Turquin compensation in the DFG LUT); Apache-2.0 code. Its Lambert diffuse and approximate visibility are mobile shortcuts ([evidence](../../sources/research-siggraph-2019-2023.md#filament)).
- OpenPBR v1.1.2 (ASWF, 2026-10-28) defines the slab stack fuzz, coat, thin film, base with EON diffuse and photometric emission; the fixed S16 set maps onto it one to one ([evidence](../../sources/research-open-topics.md#brdf-reference-model)). It matches Q16.2: semantic reference, not the engine's own vocabulary.
- Multiple scattering: Turquin gain from the existing E_ss table (32x32) is simplest for raster; Kulla-Conty is reciprocal and wins only where a path tracer shares the BRDF ([evidence](../../sources/research-open-topics.md#brdf-energy-compensation)). Both verified there.
- Unreal Substrate replaces fixed shading models by slab operators with a programmer-facing G-buffer format guide; the UE docs label it **Beta** ("use caution when shipping", UE 5.9 docs, read this session). That supports Q16.1: a fixed set now, a seam for later.
- EON diffuse is opt-in cost (roughness 0 reduces to Lambert); no real-time timing published, so spike before W16.2 ([evidence](../../sources/research-open-topics.md#brdf-diffuse)).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [Filament PBR guide and shaders](../../sources/research-siggraph-2019-2023.md#filament) | 2019+, Google, Apache-2.0 | full | Should | Complete real-time lobe set and units; baseline for W16.1 |
| [OpenPBR Surface v1.1.2](../../sources/research-open-topics.md#brdf-reference-model) | 2026, ASWF | full | Should | Semantic reference for layer set and naming |
| [Turquin, multiple scattering compensation](../../sources/research-open-topics.md#brdf-energy-compensation) | 2019, ILM note | full | Should | One gain from the DFG LUT, negligible cost |
| Kulla, Conty. Revisiting PBS at Imageworks | 2017, SIGGRAPH PBS course | full (reused) | Can | Reciprocal; only if the reference renderer needs it |
| Fdez-Agüera, multiple-scattering IBL | 2019, JCGT | full (reused) | Should | IBL equivalent of Turquin on the existing LUT |
| Portsmouth, Kutz, Hill. EON | 2025, JCGT | abstract (reused) | Can | Matches OpenPBR; cost unmeasured |
| [Burley 2015 BSDF with SSS; Golubev 2018](../../sources/research-open-topics.md#brdf-subsurface) | 2015, 2018 | full (reused) | Revisit | PS4 numbers only (1.16 ms); measure on RTX 4070 |
| [Unreal Substrate docs](https://dev.epicgames.com/documentation/en-us/unreal-engine/substrate-materials-in-unreal-engine) | 2026, Epic docs | abstract | Revisit | Beta label; trigger: open-stack milestone after Q16.1 |
| [Lagarde, de Rousiers. Frostbite PBR 3.0](../../sources/research-open-topics.md#brdf-specular-occlusion) | 2014, SIGGRAPH | full (reused) | Should | Shipped specular occlusion; still the cheap default |

## Thin G-buffer, geometry-effect variants, uber shader  (Serves: W16.1, Q15.2, Q16.4)

- No dedicated paper covers "thin G-buffer plus geometry-effect variants"; the evidence is shipped-engine practice. Nanite's material pass resolves from a 64-bit visibility buffer, bins pixels by material, and runs one shader per material bin, writing to a G-buffer (about 2 ms for the material pass, Nanite deep dive, console-class hardware; non-transferable) ([visibility buffer](../../sources/research-open-topics.md#visibility-buffer), [Nanite](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)).
- Nanite also supports programmable raster (pixel-programmable, vertex-deforming) as per-material raster variants, which is the closest published analogue to geometry-effect variants. Per that source these variants cost extra raster bins, so their number needs a budget.
- Filament avoids a G-buffer at default quality: 160 to 192 bits per pixel would be required, its stated reason for clustered forward ([evidence](../../sources/research-siggraph-2019-2023.md#filament)). That supports keeping Heliogrim's G-buffer thin and resolving from the visibility buffer.
- Uber-shader scale reference: Naughty Dog's TLOU2 uber shader is about 48,000 lines with layer stacks and a virtual G-buffer decal layer; decals blend against the surface below ([TLOU2](../../sources/research-siggraph-2019-2023.md#tlou2-tech-art)). It is evidence that an uber shader works and that its maintenance cost is real, not evidence for a dispatch-count win; that stays a measurement (Q16.4).
- Clustered decals sharing the froxel light list fit the resolve better than G-buffer decals under a thin G-buffer ([decals](../../sources/research-open-topics.md#decals)).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Wihlidal. Nanite GPU-Driven Materials | 2024, GDC | full (reused) | Should | Shipped per-material resolve from a visibility buffer |
| [Nanite deep dive](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive) | 2021, SIGGRAPH Advances | full (reused) | Should | Programmable raster variants; material pass cost |
| [TLOU2 tech art](../../sources/research-siggraph-2019-2023.md#tlou2-tech-art) | 2020, SIGGRAPH Advances | full (reused) | Can | Uber shader plus layer inheritance, at a stated maintenance cost |
| Burns, Hunt. The Visibility Buffer | 2013, JCGT | full (reused) | Should | Origin of the resolve path; modern successor is Nanite above |
| [Clustered decals (DOOM 2016) in material resolve](../../sources/research-open-topics.md#decals) | 2016, SIGGRAPH | full (reused) | Should | Decals without extra G-buffer channels |

## Specular anti-aliasing and filtering  (Serves: W16.1, open decisions)

- Runtime geometric specular AA: Tokuyoshi and Kaplanyan JCGT 2021 gives a drop-in HLSL kernel (SIGMA2 = 0.159, KAPPA = 0.18) that removes rim artefacts of the 2019 form; Filament's defaults (0.15, 0.2) are close ([evidence](../../sources/research-open-topics.md#brdf-specular-aa)).
- Cook-time normal-map prefiltering (Toksvig variance into roughness per mip) is a separate step; LEAN and LEADR are `listed` only there.
- Multi-bounce AO (Jimenez 2016, GTAO about 0.5 ms on PS4 at 1080p) and GTSO cones when a bent normal exists ([evidence](../../sources/research-open-topics.md#brdf-specular-occlusion)).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Tokuyoshi, Kaplanyan. Stable geometric specular AA | 2021, JCGT | full (reused), CC BY-ND | Should | Drop-in kernel; reimplement, do not copy listing |
| Tokuyoshi, Kaplanyan. Improved geometric specular AA | 2019, I3D | full (reused) | Can | Superseded by the 2021 form |
| Jimenez et al. Practical indirect occlusion | 2016, Activision TR | full (reused) | Should | Multibounce fit and GTSO |
| Toksvig; Olano and Baker (LEAN); Dupuy (LEADR) | 2005, 2010, 2013 | listed | Revisit | Trigger: cook-step design for normal-map filtering |

## Transparency  (Serves: W22.1, Q22.1)

- Weighted blended OIT (McGuire, Bavoil JCGT 2013): opaque pass, transparent pass in any order into accum RGBA16F (blend ONE/ONE) and revealage R8 (ZERO/ONE_MINUS_SRC_COLOR), then a composite. The author's own account lists limits: weak separation of layers close in depth, weight function must be tuned per depth range, no refraction and no coloured transmission (averaged), and NaN or Inf from 16-bit overflow can spread under bloom or DoF ([McGuire blog, full](https://casual-effects.blogspot.com/2015/03/implemented-weighted-blended-order.html)). The JCGT landing page returned empty; claims rest on the author's blog.
- Moment-based OIT (Münstermann et al., I3D 2018): two additive passes, 4, 6 or 8 power moments or up to 4 trigonometric moments per pixel, fixed memory, also covers participating media and transparent shadows. The landing page gives no timings or hardware; code zip ("documented shader code") is offered with no licence shown, so licence unknown (reimplement from the paper).
- Per-pixel linked lists are exact but unbounded memory and atomics ([rendering report](../../sources/research-rendering.md)); `listed` there.
- Transparent surfaces need GI and fog: froxels sample the world probe layer ([evidence](../../sources/research-open-topics.md#gi-transparents-fog)). Under a visibility buffer, transparency stays a forward pass using the shared light list.
- Q22.1 ruling consistent with evidence: WBOIT is two attachments and one composite; MBOIT is the known step up behind the same interface.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| McGuire, Bavoil. Weighted Blended OIT | 2013, JCGT 2(2) | listed (landing empty); author blog full | Should | Cheapest fixed-memory OIT; limits documented by the author |
| Münstermann, Krumpen, Klein, Peters. Moment-Based OIT | 2018, I3D / PACMCGIT | abstract | Can | Q22.1 fallback; licence of reference code unstated |
| Yang et al. Real-time concurrent linked lists | 2010, EGSR | listed | Revisit | Only if exact layers are needed; unbounded memory |
| [GI for transparents and fog](../../sources/research-open-topics.md#gi-transparents-fog) | various | full (reused) | Should | Froxel plus probe sampling solves the lighting side |

## Tone mapping and output transform  (Serves: W23.1, Q23.1)

- AgX: the author's repositories (sobotka/AgX, AgX-S2O3, read this session) describe an inset and rotation matrix stage plus a sigmoid contrast curve (original sigmoid by Jed Smith) with a log encoding; any broadly sigmoidal curve may replace the sigmoid. The author states that out-of-gamut handling is "unsolved". It is shipped in Blender (per the README list), Godot and others. No licence file is shown in either repo; the repositories are experimental in tone. This is a design description, not a peer-reviewed or measured result. Blender's own manual (403) and release notes (403) could not be opened.
- Khronos PBR Neutral: Ks = 0.76 compression start, desaturation Kd = 0.15, no hue shift, analytic inverse, sRGB output only; designed to preserve base colour for asset verification ([verified in rendering report](../../sources/research-rendering.md)). This matches the Q23.1 split: AgX for game view, Neutral to check that authored colours survive.
- Windows HDR (Microsoft Learn, full): scRGB FP16 (R16G16B16A16_FLOAT, linear, 1.0 = 80 nits) is the recommended general option and doubles bandwidth to 64 bpp; HDR10 R10G10B10A2 with ST.2084 is a 32 bpp option valid only for fullscreen-style use without alpha blending of the swapchain. In HDR mode, own composition must scale SDR content by SdrWhiteLevel/80 (typically about 200 nits desktop). DXGI exposes display colour volume for tone mapping.
- Vulkan: `VK_EXT_swapchain_colorspace` is an instance extension adding `EXTENDED_SRGB_LINEAR`, `HDR10_ST2084`, `DISPLAY_P3` and others; for non-sRGB spaces the shader must apply the transfer function (full, Vulkan refpage).
- AgX and Neutral are SDR-oriented designs; neither source describes a display-adaptive HDR path, so the HDR output stage is a separate transform after tone formation.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [sobotka. AgX and AgX-S2O3](https://github.com/sobotka/AgX-S2O3) | 2022+, GitHub (author) | full (README) | Should | Ruled game default; own implementation needed, no licence shown |
| [Khronos PBR Neutral](https://github.com/KhronosGroup/ToneMapping/tree/main/PBR_Neutral) | 2024, Khronos | full (reused) | Should | Ruled asset-check transform; analytic inverse |
| [Microsoft. Advanced Color / HDR](https://learn.microsoft.com/en-us/windows/win32/direct3darticles/high-dynamic-range) | 2022 (updated 2025), MS docs | full | Should | Defines scRGB path, SDR white scaling, display colour volume |
| [Vulkan VK_EXT_swapchain_colorspace](https://docs.vulkan.org/refpages/latest/refpages/source/VK_EXT_swapchain_colorspace.html) | ratified ext | full | Should | Capability query; shader applies the transfer |
| ACES RRT/ODT and fitted approximations (Narkowicz, Hill) | various | listed | Can | Hue skew; option only, per topic page |
| Display-adaptive HDR tone mapping (BT.2390 EETF) | MS docs mention | listed | Revisit | Trigger: HDR display verification in W23.2 |

## Post chain: exposure, bloom, DoF, motion blur, TAA  (Serves: W23.1, W23.2, W23.3)

- Jimenez (Sledgehammer), CoD Advanced Warfare, SIGGRAPH Advances 2014: pipeline for motion blur, bokeh DoF, "veil/bloom" and sampling for temporal stability; this is the standard shipped recipe set. The 426 MB PPTX was not opened; the course page listing was (abstract level).
- Karis (Epic), High Quality Temporal Supersampling, SIGGRAPH Advances 2014: UE4 TAA with no spatial edge finding; HDR, ghosting, translucency, edge and flicker fixes. Slides `listed`/page-level only. Its modern successors are UE TSR and the FSR 2 family below.
- A TAA survey (Yang, Liu, Marschner, CGF 2020) is the obvious academic anchor but could not be fetched this session; recorded under Gaps.
- Jitter and motion vectors from the first version (the topic page's rule) are exactly the inputs FSR requires, so TAA and the upscaler seam share one contract.
- Transparent motion vectors are needed for TAA and upscaling; FSR 3 documents reactive, transparency and composition masks as required for correct native-AA mode.
- Physical units and EV100 camera: Filament, Frostbite and Unreal docs ([evidence](../../sources/research-open-topics.md#physical-light-units)).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [Jimenez. Next Generation Post Processing in CoD:AW](https://advances.realtimerendering.com/s2014/index.html) | 2014, SIGGRAPH Advances | abstract | Should | Shipped bloom, DoF, motion blur recipes; still the common baseline |
| [Karis. High Quality Temporal Supersampling](https://advances.realtimerendering.com/s2014/index.html) | 2014, SIGGRAPH Advances | abstract | Should | Reference TAA; ghosting and flicker lessons |
| McGuire et al. Feature-aware motion blur filter | 2012, NVIDIA tech report | listed (URL 404) | Can | Alternative motion blur if CoD recipe is too heavy |
| [Physical units sources](../../sources/research-open-topics.md#physical-light-units) | 2014+ | full (reused) | Should | EV100 exposure and photometric units |

## Upscaler seam  (Serves: W23.1, W23.3, Q23.2)

- AMD FSR 2.2.2 (MIT): inputs depth, colour, velocity at render resolution; reactive mask and exposure optional; DX12 and Vulkan; Quality mode at 4K under 1.3 ms on RX 6800 XT (Ryzen 9 5900X, Win 11, DX12) ([rendering report](../../sources/research-rendering.md#8-post-processing-tone-mapping-hdr-upscaling), full). The page says FSR 3 and 4 supersede it.
- FSR 3 page (read this session): MIT, C++ and HLSL source, Vulkan since 3.1; frame generation optional, needs a stable base of at least 60 fps and mandatory UI handling; upscale-only equals FSR 2. FSR 4 is ML-based and the page ties frame generation to Radeon RX 9000; no formal hardware spec given.
- Heliogrim minimum spec is RDNA3 / Ada, so FSR 3.1 upscaling is within reach; FSR 4 is hardware-gated and outside the "free, portable" intent of Q23.2.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [AMD FSR 2](../../sources/research-rendering.md#8-post-processing-tone-mapping-hdr-upscaling) | 2022, GPUOpen, MIT | full (reused) | Should | Defines the seam's input contract; measured cost |
| [AMD FSR 3 / 3.1](https://gpuopen.com/fidelityfx-super-resolution-3/) | 2024+, GPUOpen, MIT | abstract | Can | Vulkan support; the only vendor path in the ruling |
| FSR 4 (ML) | 2025+, GPUOpen | abstract | Revisit | Hardware-gated; trigger: a target needing it |
| DLSS, XeSS | vendor | listed | Ignore | Excluded by Q23.2; licences are not permissive |
| Frame generation (FSR 3 FG) | 2024 | abstract | Revisit | Needs 60 fps base and UI handling; plan has none |

## Tension with rulings

- Q23.1 (AgX default): the only evidence for AgX is its author's repositories, with no licence, no measurement and an experimental tone; engine adoption (Blender, Godot) is claimed in the README, not independently opened. This does not conflict with the ruling but means an own implementation must be derived and verified against the asset preview; the topic page's "AgX is neutral" remains `unverified`.
- Q22.1 (MBOIT only on failure): consistent. McGuire's own limit list (no refraction, no coloured transmission) suggests the failure bar should name refractive glass, which the design already routes to sorted forward.
- Q15.2 thin G-buffer: consistent with Filament's bandwidth argument and Nanite; no source shows a thin G-buffer exceeding its channel budget with layered materials (clearcoat, sheen, subsurface), which is a risk for W16.1.

## Gaps

- No dedicated published evidence for geometry-effect variants beyond Nanite programmable raster; the dispatch-count benefit of an uber-shader merge needs a measurement in the harness (Q16.4).
- Layered-material G-buffer packing (what the thin G-buffer stores for clearcoat, sheen, subsurface) has no source read; Substrate's GBuffer format guide is the lead.
- TAA survey (Yang et al. CGF 2020), Karis PPTX and Jimenez PPTX bodies not opened; McGuire JCGT page empty; AgX Blender docs 403.
- MBOIT reference code licence unknown; any adoption is a reimplementation.
- Desktop timings for bloom, DoF, motion blur, SSS on RTX 4070 at 1440p do not exist in these sources; need a spike.

## Sources

1. Google. Filament PBR guide and shaders. Apache-2.0. https://github.com/google/filament (see [report](../../sources/research-siggraph-2019-2023.md#filament))
2. ASWF. OpenPBR Surface specification v1.1.2, 2026. https://academysoftwarefoundation.github.io/OpenPBR/
3. Turquin. Practical multiple scattering compensation for microfacet models. ILM, 2019. https://blog.selfshadow.com/publications/turquin/ms_comp_final.pdf
4. Kulla, Conty. Revisiting Physically Based Shading at Imageworks. SIGGRAPH 2017 course.
5. Fdez-Agüera. A Multiple-Scattering Microfacet Model for Real-time IBL. JCGT 8(1), 2019. https://jcgt.org/published/0008/01/03/
6. Portsmouth, Kutz, Hill. EON. JCGT 14(1), 2025. https://arxiv.org/abs/2410.18026 (CC BY 4.0)
7. Burley. Extending the Disney BRDF to a BSDF with integrated SSS. SIGGRAPH 2015 course; Golubev. Screen-space SSS with normalized diffusion. SIGGRAPH Advances 2018.
8. Epic Games. Substrate Materials in Unreal Engine (docs, UE 5.9). https://dev.epicgames.com/documentation/en-us/unreal-engine/substrate-materials-in-unreal-engine
9. Lagarde, de Rousiers. Moving Frostbite to PBR 3.0. SIGGRAPH 2014 course.
10. Wihlidal. Nanite GPU-Driven Materials. GDC 2024; Nanite deep dive, SIGGRAPH Advances 2021 ([report](../../sources/research-siggraph-2019-2023.md#nanite-deep-dive)).
11. Burns, Hunt. The Visibility Buffer. JCGT 2(2), 2013.
12. Naughty Dog. TLOU Part II tech art. SIGGRAPH Advances 2020 ([report](../../sources/research-siggraph-2019-2023.md#tlou2-tech-art)).
13. Tokuyoshi, Kaplanyan. Stable Geometric Specular Antialiasing with Projected-Space NDF Filtering. JCGT 10(2), 2021; Improved Geometric Specular Antialiasing. I3D 2019.
14. Jimenez, Wu, Pesce, Jarabo. Practical Realtime Strategies for Accurate Indirect Occlusion. Activision TR, 2016.
15. McGuire, Bavoil. Weighted Blended Order-Independent Transparency. JCGT 2(2), 2013. https://jcgt.org/published/0002/02/09/ ; McGuire. Implemented Weighted, Blended OIT (blog). https://casual-effects.blogspot.com/2015/03/implemented-weighted-blended-order.html
16. Münstermann, Krumpen, Klein, Peters. Moment-Based Order-Independent Transparency. I3D 2018 / PACMCGIT 1(1). https://momentsingraphics.de/I3D2018.html
17. Yang et al. Real-time Concurrent Linked List Construction on the GPU. EGSR 2010.
18. sobotka. AgX and AgX-S2O3. https://github.com/sobotka/AgX-S2O3 (no licence shown)
19. Khronos. PBR Neutral Tone Mapper. https://github.com/KhronosGroup/ToneMapping (licence per repository; check before vendoring)
20. Microsoft. Use DirectX with Advanced Color on high/standard dynamic range displays. https://learn.microsoft.com/en-us/windows/win32/direct3darticles/high-dynamic-range
21. Khronos. VK_EXT_swapchain_colorspace. https://docs.vulkan.org/refpages/latest/refpages/source/VK_EXT_swapchain_colorspace.html
22. Jimenez. Next Generation Post Processing in Call of Duty: Advanced Warfare. SIGGRAPH Advances 2014; Karis. High Quality Temporal Supersampling. SIGGRAPH Advances 2014. https://advances.realtimerendering.com/s2014/index.html
23. AMD GPUOpen. FidelityFX Super Resolution 2 and 3. https://gpuopen.com/fidelityfx-super-resolution-3/ (MIT)
24. Epic Games. Using Physical Lighting Units in Unreal Engine (docs), and Filament units ([report](../../sources/research-open-topics.md#physical-light-units)).
