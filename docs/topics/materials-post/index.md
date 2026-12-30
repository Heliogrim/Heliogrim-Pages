# Materials, Emissive, Transparency and Post-Processing

**Systems**: S16, S22, S23 · **Track** B · **Milestone** M2 to M3
**Status**: <span class="hg-status summary">plan</span>. Research from [rendering](../../sources/research-rendering.md) sections 6 to 8 (Khronos PBR Neutral verified; the rest unverified).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).
**Work**: [work packages and owner decisions](work.md).

## Pages

Explorations, designs and reviews for this topic. The [map](../../map.md) lists every page with its type.

| Page | Status | Scope |
|------|--------|-------|
| [Material system v2](material-v2-design.md) | <span class="hg-status design">design</span> accepted 2026-12-26, defaults for now | Layer model, material table and parameter blocks, G-buffer bits, compile path, requirements, import mapping, work split W16.2 to W16.9 |
| [Post-processing chain design](post-processing-design.md) | <span class="hg-status design">design</span>  | |

## Target

- **Materials v2**: layered physically based materials with a small fixed layer count, emissive as a first-class input that lights the scene through GI, the engine's own parameter names with OpenPBR as the reference (Q16.2), requirement back-propagation into pass enablement. Photoreal and stylised looks are material and post choices on one renderer.
- **Transparency**: order-independent transparency for glass, water and smoke; refraction; correct interaction with fog, shadows and GI.
- **Post-processing ("video effects")**: HDR output, tone mapping, colour grading, bloom, depth of field, motion blur, temporal anti-aliasing and upscaling, blending modes, all as graph fragments.

## Current state (checked 2026-11-07)

- `Engine.Graphics.Material`: `Material`, `MaterialPrototype`, `MaterialEffect`, `MaterialParameterStorageTable`, `MaterialFactory`. `EffectUsagePattern` was removed on 2026-12-27; prototype and instance assets and their compile path are described on the [Materials](../../systems/materials/index.md) page. The PBR shaders (`lighting.brdf.asl`, `pbr.asl`, `gbuffer.fs.asl`) implement a single-layer metal-roughness model with IBL.
- `PostProcessPass` and `tonemap.asl` exist; no grading, bloom, DoF or motion blur; no HDR swapchain; no motion vectors.
- Blend state exists per pipeline; no OIT.

## Research summary

- Materials (unverified): Disney principled BRDF (Burley 2012) is the de-facto parameterisation; layering per Weidlich-Wilkie 2007 and Belcour 2018; OpenPBR (ASWF) and Autodesk Standard Surface as interchange specs; Unreal Substrate as a shipped layered system. Emissive as a GI source needs light sampling of emissive triangles or probe injection. OpenPBR v1.1.2 is since verified: fuzz (Zeltner 2022), coat, thin film, an EON diffuse base and an anisotropy mapping ([reference model](../../sources/research-open-topics.md#brdf-reference-model)).
- Transparency (unverified): weighted blended OIT (McGuire and Bavoil 2013) is cheap and approximate; moment-based OIT (Münstermann et al., PACMCGIT 1(1), I3D 2018) is better at fixed memory; per-pixel linked lists are exact but unbounded; visibility-buffer pipelines keep transparency forward.
- Tone mapping: Khronos PBR Neutral (verified) has no hue shift, an analytic inverse and sRGB output only; ACES has hue skew; AgX is neutral with desaturated highlights. HDR output on Windows is scRGB or HDR10 via `VK_EXT_swapchain_colorspace` (unverified). Temporal upscaling (FSR 2 and 3, DLSS, XeSS) all need jittered projection, motion vectors, depth and exposure; AMD's FSR 2 page (verified) states under 1.3 ms for Quality mode at 4K on an RX 6800 XT.
- SIGGRAPH 2026 ([source](../../sources/research-siggraph-2026.md#p3811194)): the multi-bounce Smith BRDF paper is offline only, but shows S16 lacks multiple-scattering energy compensation (Kulla and Conty 2017, Turquin 2019; cited there, verified in [open topics](../../sources/research-open-topics.md#brdf-energy-compensation)).
- SIGGRAPH 2025 ([source](../../sources/research-siggraph-2022-2025.md#gaps-in-the-plan-these-papers-expose)): no specular anti-aliasing or normal-map filtering (Toksvig, LEAN) is planned; the glint papers there are offline. [Texture carving](../../sources/research-siggraph-2022-2025.md#p3714408) cuts texture size at bake.
- Filament ([source](../../sources/research-siggraph-2019-2023.md#filament)): a complete realtime PBR reference (GGX, height-correlated Smith, Schlick, Lambert; Turquin-style energy compensation stored in the DFG LUT; clear coat, anisotropy, Charlie sheen cloth; photometric light units and an EV100 camera); proposed as the S16 base-layer baseline. Its subsurface and anti-aliasing chapters are TODO. Its Lambert diffuse and fast approximate visibility are mobile shortcuts; the path-traced reference bar below wins ([conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan)).
- Naughty Dog, TLOU Part II ([source](../../sources/research-siggraph-2019-2023.md#tlou2-tech-art)): surface blend layers with inheritance, decals as a virtual G-buffer layer, height in cm, separate specular and diffuse normals; one G-buffer shader per material.

## Guidance

### S16 Material system v2

- Material model: base layer (metal-roughness with specular control), optional clearcoat, optional sheen, optional subsurface approximation, emissive (colour and intensity in nits), transparency class (opaque, masked, blend, OIT), displacement for micropolygon and terrain. Layers compose at compile time in ASL (function inlining). Specialised variants have no runtime branches; the general shader and the lighting pass may branch on what a pixel stores ([design](material-v2-design.md)).
- Parameters: typed blocks per update frequency (per material, per instance) mapped to the GPU material table (S15); the names are the engine's own, OpenPBR is the reference for their meaning, and importers map glTF onto them ([Q16.2](work.md#decisions-2026-11-09)).
- Requirement back-propagation: each material effect exports requirements (lights, shadow maps, GI probes, refraction buffer); `MaterialPrototype` aggregates them; the render graph enables passes from the union (no translucent materials, no OIT passes; no emissive, no emissive light list).
- Emissive feeds GI (S20) through an emissive surface list built by the material classification pass.
- Material graphs in the editor (`Editor.Graphics.Graphs`) compile to ASL through the visual-scripting compiler (S47) once it exists; until then materials are ASL plus parameter sets.

### S22 Transparency

- Weighted blended OIT first (two targets and a composite pass), measured; moment-based OIT as the upgrade if glass quality demands it; per-object sorted forward for the few surfaces that need refraction, which samples a copy of the opaque colour buffer.
- Fog (S21) and GI (S20) are applied in the transparent forward pass from the shared froxel volume and probes; if S20's opaque path is not a world probe grid, transparents need their own probe clipmap ([GIBS](../../sources/research-siggraph-2019-2023.md#gibs-surfels-2021)). Sources found: froxels sample the world probe layer ([GI for transparents and fog](../../sources/research-open-topics.md#gi-transparents-fog)). Transparent motion vectors are written for TAA.

### S23 Post-processing

- Chain as graph fragments: exposure (histogram, in EV100 with physical light units, see [Filament](../../sources/research-siggraph-2019-2023.md#filament), Frostbite §4.1 and §5.1 and the Unreal units docs in [physical units](../../sources/research-open-topics.md#physical-light-units), and QSG.13), bloom, depth of field, motion blur, TAA or upscaler, tone map, colour grading (3D LUT in log space), output transform (sRGB, scRGB, HDR10 chosen by swapchain capability query), UI composite.
- Default tone map: PBR Neutral or AgX behind a stable effect interface; ACES available as an option.
- Produce jitter and motion vectors from the first version so an upscaler (FSR first, portable) can be integrated without pipeline changes.

## Done when

- A layered material with clearcoat and emissive renders in the GPU harness and matches a path-traced reference within a stated FLIP tolerance.
- A scene with glass, smoke and water renders without sorting artefacts under camera motion.
- The reference scene outputs correctly on an SDR and an HDR display; the post chain golden images pass.

## Open decisions

- OIT technique after the measurement.
- Upscaler vendor SDKs (licence and Vulkan support).
- Multiple-scattering energy compensation table for the base layer (Kulla and Conty or Turquin). Filament uses the Turquin form in the DFG LUT at negligible cost ([source](../../sources/research-siggraph-2019-2023.md#filament)). Primary sources verified 2026-11-23: Kulla and Conty, Turquin's note, and Fdez-Agüera JCGT 2019 for IBL ([energy compensation](../../sources/research-open-topics.md#brdf-energy-compensation)).
- Specular anti-aliasing and normal-map filtering for the base layer. Filament gives a per-material contract (variance 0.15, threshold 0.2) but no algorithm and no normal-map prefiltering ([source](../../sources/research-siggraph-2019-2023.md#filament)). Its source cites Kaplanyan 2016 and Tokuyoshi and Kaplanyan 2019; JCGT 2021 gives a drop-in kernel; normal-map prefiltering still needs a cook step ([specular AA](../../sources/research-open-topics.md#brdf-specular-aa)).
- Decals and surface blend layers (QSG.22, QSG.23; see [TLOU2](../../sources/research-siggraph-2019-2023.md#tlou2-tech-art)). Sources found: clustered decals per DOOM 2016 and RNM normal blending; recommended change to QSG.23: see [decals](../../sources/research-open-topics.md#decals) and [blend layers](../../sources/research-open-topics.md#blend-layers).
