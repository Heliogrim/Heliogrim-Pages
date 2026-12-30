# Research: reference sources for open rendering topics

**Status**: <span class="hg-status summary">sources</span>. Collected 2026-11-23 for the battle plan. Nothing here is a decision; topic pages link the entries that matter to them. Follow-up to the [SIGGRAPH 2019 to 2023 review](research-siggraph-2019-2023.md): it looks for reliable sources on the gaps, conflicts and QSG questions that review raised, and for credible alternatives to the sources the plan leans on.

**Method note**: Five research agents searched the web on 2026-11-23, one per domain. Accepted sources, in order of preference:

1. Peer-reviewed papers (ACM TOG and SIGGRAPH, HPG, EGSR, Eurographics and CGF, I3D, JCGT).
2. SIGGRAPH course notes ("Physically Based Shading", "Advances in Real-Time Rendering").
3. Official vendor and standards documents (Khronos, GPUOpen, NVIDIA, Microsoft, Epic, Frostbite, ASWF).
4. Talks by recognised engineers with slides published by the author or studio.
5. Author blogs only where the blog is the primary publication, marked secondary.

Forums, tutorials and marketing pages were rejected. Each source says `verified (fetched: ...)` when the agent read the primary document, or `listed` with the reason it was not read. Numbers are quoted only from fetched text, on the authors' hardware. "(inference)" marks an agent's reading. Code licences were read from the repository LICENSE file where stated; [Q48.1](../decisions/questions.md) (no licensed or paid software) rules out the NVIDIA RTX SDK family (RTXDI, RTXGI, SHaRC, NRC).

## What changes for the plan

Recommendations only; the owner decides. Each links the topic below.

- **Conflict 6, froxel far plane (Q21.1)**: three independent lines of evidence keep froxels short. RDR2 used 160 m, Assassin's Creed IV 50 to 128 m, and Hillaire 2020 and Unreal hand distance to an aerial-perspective volume and height fog. Proposed default: froxels to about 150 to 200 m, aerial perspective and analytic height fog beyond, raymarch as the high tier. See [froxel range](#froxel-range) and [froxel slice sharing](#froxel-slice-sharing).
- **Conflict 3, `ClusterSelect`**: meshoptimizer v1.3 (MIT) ships `clusterlod.h`, a Nanite-style builder with forced monotonic error and group bounds. Q18.1's vendoring decision holds and the selection should test the group hierarchy, not walk the DAG. See [cluster LOD builders](#cluster-lod-builders).
- **Conflict 4 and QSG.16**: Nanite writes one 64-bit target from both raster paths (Wihlidal GDC 2024). Keep Q15.3's 2x32 target until S18 stage 3, then require `VK_EXT_shader_image_atomic_int64`. See [visibility buffer](#visibility-buffer).
- **Conflict 2 and QSG.10**: shipped per-cell GI (Far Cry 3, The Division, NFS Heat) is baked and relit; DDGI's production form is a camera window. Keep the warm-start default and reword the S20 done-when to "a streamed cell's baked GI payload loads and relights". See [per-cell persistence](#per-cell-gi-persistence).
- **Conflict 8 (Lambert)**: EON diffuse (JCGT 2025, CC BY 4.0), the OpenPBR diffuse, falls back to Lambert at zero roughness. See [diffuse model](#brdf-diffuse).
- **Q18.2 is inconsistent**: the questions row says "Optional", the micropolygon work page Decisions say required. One must be fixed. See [mesh shaders](#mesh-shaders).
- **QSG.7**: S15 owns local-light culling; W15.5 compares Filament froxels with 2D tiles plus Z-binning (Drobot 2017). See [local-light culling](#local-light-culling).
- **QSG.14**: take OpenPBR's anisotropy mapping. S16 aligns lobe semantics with OpenPBR v1.1.2 and lobe evaluation with Filament. See [reference model](#brdf-reference-model).
- **QSG.17**: Vulkan gives no inter-workgroup forward-progress guarantee and Khronos does not plan one for Roadmap 2026. Level-by-level dispatch first. See [forward progress](#forward-progress).
- **QSG.23 decals**: reword the default to clustered decals applied in the material resolve, sharing the QSG.7 light lists (DOOM 2016). See [decals](#decals).
- **Drainage gap and conflict 7**: Priority-Flood (Barnes 2014) after the erosion bake guarantees drainage; tiled Priority-Flood (Barnes 2016) fixes drainage across tiles but not erosion seams. Reimplement; RichDEM is GPL-3. See [terrain hydrology](#terrain-hydrology).
- **Licences**: Filament is Apache-2.0 (checked). LTC reference code is BSD-2-Clause. Capsaicin (GI-1.0) is MIT. Brixelizer GI is MIT only up to FidelityFX v1.1.4 and v2.0.0. Hillaire's sky code is MIT. OpenPBR's repository says Apache-2.0 but its README says CC BY-SA 4.0: check before reuse.

## Summary

| Topic | Open item | Best source | Recommendation |
|-------|-----------|-------------|----------------|
| [Reference model](#brdf-reference-model) | Q16.1, Q16.2, QSG.14, Filament licence | OpenPBR v1.1.2 spec; Filament repo (Apache-2.0) | OpenPBR semantics, Filament evaluation; anisotropy as base option per OpenPBR mapping; thin film and transmission recorded as gaps |
| [Energy compensation](#brdf-energy-compensation) | Kulla and Conty or Turquin | Turquin 2019; Kulla and Conty 2017; Fdez-Agüera JCGT 2019 | Turquin gain in raster, Fdez-Agüera for IBL; closes the open decision |
| [Diffuse](#brdf-diffuse) | Conflict 8 (Lambert) | Portsmouth, Kutz, Hill, EON, JCGT 2025 | EON, reducing to Lambert at zero roughness; cost spike |
| [Specular AA](#brdf-specular-aa) | 2022 to 2025 gap 7; Filament algorithm owed | Tokuyoshi and Kaplanyan JCGT 2021; Filament `normalFiltering` | Runtime geometric SAA plus cook-time Toksvig-style roughness prefilter |
| [Specular occlusion](#brdf-specular-occlusion) | 2019 to 2023 gap 4 | Jimenez et al. 2016 GTAO/GTSO; Lagarde 2014 | Multi-bounce AO, Lagarde SO default, GTSO with bent normals |
| [Subsurface](#brdf-subsurface) | 2019 to 2023 gap 3 | Burley 2015; Golubev 2018 | Burley normalised diffusion, Golubev screen-space; separable SSS low tier |
| [Sheen](#brdf-sheen) | Q16.1 sheen | Zeltner, Burley, Chiang 2022 | Zeltner LTC, Charlie fallback |
| [White furnace](#brdf-white-furnace) | 2019 to 2023 gap 5 | OpenPBR furnace list | Function-tier albedo tests per lobe plus pipeline-tier sphere grid |
| [Local-light culling](#local-light-culling) | QSG.7, 2026 gap 1 | Drobot 2017; Olsson 2012 | S15 owns it; spike froxels against tiles + Z-binning in W15.5, lean Z-binning; budget as global light limit |
| [Area lights](#area-lights-ltc) | QSG.11, LTC gap | Heitz 2016 + ltc_code (BSD); Heitz 2018 | Keep default; LTC in raster, ratio estimator for ray-query shadows |
| [Many-light sampling](#many-light-sampling) | many-light gap | Moreau 2019; Bitterli 2020 | Two-level light BVH at GI hits; ReSTIR DI spike later; no RTXDI (licence) |
| [Physical light units](#physical-light-units) | QSG.13, units gap | Lagarde 2014; Unreal docs | Keep default; candela internally; choose spot convention |
| [Froxel slice sharing](#froxel-slice-sharing) | QSG.15, conflict 6 | Hillaire 2015; Wronski 2014 | Keep default; align fog tiles to light tiles; short froxel range |
| [Cluster LOD builders](#cluster-lod-builders) | Q18.1, conflict 3, gaps 1-2, owed meshoptimizer/METIS/later Nanite | meshoptimizer v1.3 `clusterlod.h` (MIT) | Vendor meshoptimizer; `ClusterSelect` tests a monotonic group hierarchy; METIS (Apache-2.0) only as comparison |
| [Visibility buffer](#visibility-buffer) | Conflict 4, QSG.16, Q15.3, gap 3 | Wihlidal GDC 2024 | One `R64_UINT` target at stage 3, both paths atomic, payload = visible-cluster index; keep 2x32 until then |
| [Software raster](#software-raster) | Gap 3, thesis gaps 3-4, W18.5 | Schütz 2021 CGF; CuRast 2026 | Per-cluster split; near-plane and large triangles to hardware; test atomic de-duplication |
| [Forward progress](#forward-progress) | QSG.17, gap 4, owed Vulkan wording | Sorensen et al. OOPSLA 2021; Vulkan-Docs #2233 | Default holds: level-by-level; persistent threads only occupancy-bounded behind a flag |
| [Cluster ray tracing](#cluster-ray-tracing) | Gap 9 | DirectX CLAS/PTLAS preview 2026; VK_NV_cluster_acceleration_structure | BLAS = fixed coarse cut; CLAS as later tier |
| [Mesh shaders](#mesh-shaders) | Conflict 5, gap 10, Q18.2 | AMD GPUOpen 2024 | 64 v / ~128 t meshlets; fix stale wording |
| [Far-field proxies](#far-field-proxies) | QSG.18, gap 8 | Epic Nanite Foliage docs | Default holds; S18 far LOD in-DAG, impostors in S25, merged proxies in S40 |
| [DDGI](#ddgi) | Research owed; conflict 2; Q20.2 | Majercik et al. JCGT 2019 and 2021 | Keep DDGI baseline; use 2021 tracking window and cascaded volumes; RTXGI licence rules out the SDK |
| [GI-1.0 and Brixelizer GI](#gi-1-0-brixelizer) | Research owed; W20.0 | Boissé et al. 2023 (Capsaicin, MIT) | Read as the open screen-probe plus hash-cache candidate; pin FidelityFX v1.1.4 (MIT) |
| [Lumen 2022](#lumen-2022) | Research owed; conflict 1; QSG.12 | Wright, Narkowicz, Kelly, Advances 2022 | Q12.2 wins; adopt short-then-long ray against proxy BVH; SDF only as overlap or far-field fallback |
| [ReSTIR and path-traced caches](#restir-and-path-traced-caches) | W20.0; gap 5; Q20.3 | Ouyang et al. HPG 2021; Lin et al. TOG 2022 | Not baseline; hash-cache pattern is the open world-space alternative; SHaRC and NRC SDKs fail Q48.1 |
| [Cascades follow-ups](#cascades-follow-ups) | Research owed; W20.5; Q20.2 | Freeman, Sannikov, Pitt-Francis arXiv 2607.20384 | Keep as optional spike; 8.6 to 11.5 ms on laptop 3080, static only, not peer reviewed |
| [Surfels, SDFGI, studio talks](#surfels-sdfgi-studio) | Research owed (Stachowiak) | Stachowiak DD18; Godot SDFGI docs | Coverage-based spawning is the surfel reference; SDFGI supports QSG.12 "No" |
| [Leak mitigation](#probe-leak-mitigation) | Gap 4 | DDGI 2019 and 2021; Hooker 2016 | DDGI visibility stack plus optional authored interior volumes; add thin-wall test scene |
| [Per-cell persistence](#per-cell-gi-persistence) | QSG.10; conflict 2 | Far Cry 3 GDC 2012; Division GDC 2016; NFS Heat SIGGRAPH 2020 | Keep warm-start default; per-cell payload is baked transfer relit at runtime; reword S20 done-when |
| [Transparents and fog](#gi-transparents-fog) | Gap 3 | Lumen 2022 volumetric final gather | Froxels sample the world probe layer; Lumen-style froxel gather only if volume probes are dropped |
| [Sky and atmosphere](#sky-atmosphere) | S21 Hillaire 2020 unread, gap 4 earth shadow | Hillaire 2020 CGF (verified, MIT code) | Keep; mark verified; earth shadow covered; MIT demo as W21.2 reference |
| [Volumetric clouds](#volumetric-clouds) | W21.0, Q21.2, gaps 2 and 3 | Schneider 2015 and Nubis3 2023 Advances; Hillaire 2016 PBS | Spike both against published ms; Wrenninge octaves; cloud shadow map into GI |
| [Froxel fog range](#froxel-range) | Conflict 6, gap 1 | Hillaire 2020 §5.4; UE volumetric fog docs; RDR2 | Change Q21.1: froxels to about 150-200 m, aerial perspective and height fog beyond, raymarch as high tier |
| [Decals](#decals) | QSG.23, gap 5 | Sousa and Geffroy 2016 (DOOM) | Clustered decals in the resolve, sharing the QSG.7 list; reword QSG.23 |
| [Blend layers](#blend-layers) | QSG.22, gap 6 | Barré-Brisebois 2014 (RNM blend rule) | QSG.22 stands; blend inputs before lobes, RNM for normals |
| [Terrain hydrology](#terrain-hydrology) | QSG.19, terrain gaps 1-2, conflict 7 | Barnes 2014 and 2016; Peytavie 2019 | Priority-Flood+ mandatory after erosion; rivers from drainage threshold; tiled Priority-Flood for drainage only |
| [DEM import](#dem-import) | QSG.21, gap 5 | GDAL LICENSE.TXT; Copernicus GLO-30 licence | Default stands; licences pass Q48.1; attribution required |
| [Snow deformation](#snow-deformation) | Gap 7 | Barré-Brisebois GDC 2014 | Client-only sliding heightmap layer, outside the op log |

## BRDF and material model

Scope: S16 base layer and fixed layer set (Q16.1: base, clearcoat, sheen, subsurface; QSG.14 anisotropy as a base-layer option), Q16.2 naming. Sources fetched 2026-11-23. Local copies of the fetched PDFs and Filament shader files are in the scratchpad (`pdf_brdf/`, `dl_brdf/`); they are not for the repo.

### Reference model for the layer set and interchange { #brdf-reference-model }

- **Open item**: materials-post open decisions (base-layer baseline); Q16.1, Q16.2, QSG.14; 2019 to 2023 "Research still owed": Filament documentation and code licence.
- **Sources**:
    - ASWF. "OpenPBR Surface specification" v1.1.2, 2026-10-28. <https://academysoftwarefoundation.github.io/OpenPBR/>. Status: verified (fetched: full HTML spec; Model, Microfacet model, Glossy-diffuse, Fuzz, Layering, Flexibility of implementation, white furnace and bibliography sections). Licence/code: the spec page prints no licence; the GitHub repo LICENSE is Apache-2.0 (fetched; its README badge text says "CC BY-SA 4.0" but links to the Apache file, so the badge is inconsistent). Reference MaterialX graph `reference/open_pbr_surface.mtlx` ships in the repo.
      Gives: the slab stack top to bottom: fuzz, coat, thin film, base (metal with GGX and F82-tint Fresnel, Kutz 2021; dielectric with transmission, subsurface and glossy-diffuse), plus emission in photometric units. Specular and coat anisotropy with the mapping alpha_t^2 + alpha_b^2 = 2 alpha^2. Diffuse is EON. Fuzz is the Zeltner 2022 LTC sheen. Layering uses albedo scaling. Multiple scattering "should ideally" be compensated (cites Heitz 2016, Kulla 2017, Turquin 2019). The "Flexibility of implementation" section allows real-time LOD-style reductions down to one Lambert lobe, but says unsupported parameters must be folded in, not dropped (for example subsurface colour becomes diffuse albedo).
    - Google Filament. Shader source `shaders/src/*.fs` and repository `LICENSE`, branch main. <https://github.com/google/filament>. Status: verified (fetched: LICENSE; `surface_brdf.fs`, `surface_lighting.fs`, `surface_shading_lit.fs`, `surface_ambient_occlusion.fs`, `surface_shading_model_subsurface.fs`; repo tree). Licence/code: Apache-2.0 (LICENSE fetched, "Apache License Version 2.0, January 2004", copyright The Android Open Source Project). The Markdeep sources of the Core and Materials documents are in the same repo (`docs_src/src_markdeep/Filament.md.html`, `Materials.md.html`) and print no licence of their own; the repo-wide LICENSE therefore covers them as repository content (inference, not legal advice). Bundled assets under `third_party/` carry their own licences (README: textures and environments are CC0).
      Gives: the real-time evaluation of each lobe, with citations in code comments: Burley 2012 diffuse (off by default, Lambert default), Heitz 2014 height-correlated Smith, Kelemen 2001 coat visibility, Estevez and Kulla 2017 Charlie D, Neubelt and Pettineo 2013 cloth visibility; energy compensation cites Heitz et al. 2016.
    - Lagarde, de Rousiers. "Moving Frostbite to Physically Based Rendering 3.0". SIGGRAPH 2014 PBS course notes. <https://seblagarde.files.wordpress.com/2015/07/course_notes_moving_frostbite_to_pbr_v32.pdf>. Status: verified (fetched: PDF text; title page, §4.10.2 Specular occlusion with Listing 26 `computeSpecOcclusion`, the renormalised Disney diffuse with Listing 1 and Fig. 9 and 10). Licence: none printed in the extracted text; treat as all rights reserved.
      Gives: a shipped game-engine material model, the renormalised Burley diffuse, and the specular occlusion formula Filament uses.
    - Burley. "Physically-Based Shading at Disney" (SIGGRAPH 2012 PBS course) and Karis. "Real Shading in Unreal Engine 4" (SIGGRAPH 2013 PBS course). Status: listed (not fetched: canonical and cited by every source above; no open question depends on their exact text).
    - Autodesk Standard Surface, Dassault Enterprise PBR, MaterialX. Status: listed (not fetched: OpenPBR states it is a synthesis of Standard Surface and Adobe Standard Material; MaterialX repo LICENSE fetched: Apache-2.0). Enterprise PBR is not mentioned in the OpenPBR spec.
- **Alternatives**:
    - Filament's own parameter set (glTF-shaped, mobile-first): cheapest; wins when the target is mobile or glTF-only.
    - Standard Surface: superseded by OpenPBR for new work (OpenPBR spec, Historical background).
    - Enterprise PBR: the design-visualisation choice (car paint, flakes); not needed for games (inference).
    - Unreal Substrate style open stack: deferred by Q16.1.
- **Recommendation** (inference): keep Q16.2 as decided. Use OpenPBR as the semantic reference for the layer set and parameter meaning, and Filament as the real-time evaluation of each lobe. The fixed S16 set maps cleanly onto OpenPBR: base = base slab (metal plus glossy-diffuse dielectric), clearcoat = coat, sheen = fuzz, subsurface = the subsurface branch, anisotropy = `specular_roughness_anisotropy` plus a tangent (confirms QSG.14's default: a base-layer option, and use OpenPBR's alpha_t^2 + alpha_b^2 = 2 alpha^2 mapping). Thin film and transmission are the OpenPBR slabs S16 lacks; record them as known gaps behind the open-stack seam. Follow OpenPBR's rule that dropped parameters fold into the nearest supported one. Filament shader code may be adapted under Apache-2.0 with notice and change marking.

### Multiple-scattering energy compensation { #brdf-energy-compensation }

- **Open item**: materials-post open decision "Kulla and Conty or Turquin"; 2019 to 2023 "Research still owed": open and verify Kulla and Conty 2017 and the Turquin credit.
- **Sources**:
    - Kulla, Conty. "Revisiting Physically Based Shading at Imageworks". SIGGRAPH 2017 PBS course, slides v2. <https://blog.selfshadow.com/publications/s2017-shading-course/imageworks/s2017_pbs_imageworks_slides_v2.pdf>. Status: verified (fetched: PDF text, energy compensation and Fresnel sections). Licence: none printed.
      Gives: f_ms = (1 - E(mu_o))(1 - E(mu_i)) / (pi (1 - E_avg)), an azimuthally invariant (diffuse-shaped) extra lobe; "a 32^2 table is sufficient", plus a 1D E_avg table of 32 entries; coloured metals through F_avg with the geometric series F_avg E_avg / (1 - F_avg (1 - E_avg)); reciprocal.
    - Turquin. "Practical multiple scattering compensation for microfacet models". ILM technical note, 2019. <https://blog.selfshadow.com/publications/turquin/ms_comp_final.pdf>. Status: verified (fetched: full PDF text, 5 pages). Licence: none printed.
      Gives: Eq. 16, f = (1 + F0 (1 - E_ss(mu_o)) / E_ss(mu_o)) f_ss, a gain on the single-scattering lobe that depends only on the view direction; 32x32 E_ss tables (Fig. 5). Table 1: same lobe shape as single scattering, not reciprocal, simpler and faster than Kulla and Conty. Conclusion: either method suits production, chosen by how much reciprocity matters.
    - Fdez-Agüera. "A Multiple-Scattering Microfacet Model for Real-Time Image-based Lighting". JCGT 8(1), 2019, p. 45 onward. <https://jcgt.org/published/0008/01/03/>. Status: verified (fetched: PDF text, abstract and §2 to §3). Licence: CC BY-ND 3.0 (printed on the last page).
      Gives: the IBL version: the split-sum terms already stored in the DFG LUT give the multiple-scattering term, at "little overhead" over single scattering.
    - Lagarde, Golubev. "The road toward unified rendering with Unity's HDRP". Advances 2018. Status: listed (not fetched; Filament credits the Turquin form through it, but the primary Turquin note is now verified, so this is no longer needed).
- **Alternatives**: Kulla and Conty wins when a path tracer shares the BRDF (reciprocity matters, for example the S16 path-traced reference). Turquin wins for the raster path (one gain from the existing DFG LUT, no per-light change). Fdez-Agüera is the IBL-side equivalent of Turquin and fits the existing `brdfLut`.
- **Recommendation** (inference): close the open decision. Turquin form in the raster path (as Filament does: E_ss in the DFG LUT, one gain per pixel), Fdez-Agüera for the IBL term. Use Kulla and Conty in the path-traced reference only if the reference renderer needs reciprocity; otherwise use Turquin there too so the golden and the raster path agree.

### Diffuse model { #brdf-diffuse }

- **Open item**: 2019 to 2023 conflict 8 (Filament's Lambert loses to the S16 path-traced-reference bar).
- **Sources**:
    - Portsmouth, Kutz, Hill. "EON: A practical energy-preserving rough diffuse BRDF". JCGT 14(1), 116-139, 2025 (arXiv 2410.18026). <https://arxiv.org/abs/2410.18026>. Status: verified (fetched: arXiv landing page and abstract; not the full PDF). Licence: CC BY 4.0. Code: self-contained GLSL for evaluation and importance sampling (stated in the abstract; code licence not checked).
      Gives: Oren-Nayar (Fujii form) with analytic energy compensation; the diffuse lobe OpenPBR mandates. No real-time timing on the landing page.
    - Lagarde, de Rousiers 2014 (above). Status: verified. Gives the renormalised Burley diffuse (energy brought back below 1).
    - Filament `surface_brdf.fs`. Status: verified. Lambert default, Burley 2012 behind a define.
    - Chan. "Material Advances in Call of Duty: WWII". SIGGRAPH 2018 Advances. Status: listed (not fetched; Filament cites it in `surface_lighting.fs` for micro-shadowing from AO, not for diffuse).
- **Alternatives**: Lambert (cheapest, fine for smooth dielectrics); renormalised Burley (retro-reflection, still a hack on energy); EON (energy preserving, matches OpenPBR, needs `base_diffuse_roughness`).
- **Recommendation** (inference): EON as the S16 diffuse, with `diffuse_roughness = 0` reducing to Lambert so the cost is opt-in per material. This resolves conflict 8 in the plan's favour and keeps the OpenPBR reference consistent. Spike its cost in the GPU harness against Lambert before W16.2.

### Specular anti-aliasing and normal-map filtering { #brdf-specular-aa }

- **Open item**: 2022 to 2025 gap 7; 2019 to 2023 gap 6; 2019 to 2023 "Research still owed": the algorithm behind Filament's `specularAntiAliasing` and a normal-map prefiltering source.
- **Sources**:
    - Filament `shaders/src/surface_lighting.fs`, functions `computeKernelRoughness` and `normalFiltering`. Status: verified (fetched: source). Licence: Apache-2.0.
      Answers the owed check: comments cite Kaplanyan 2016 ("Stable specular highlights"), Tokuyoshi 2017 and Tokuyoshi and Kaplanyan 2019. It takes screen derivatives of the geometric (vertex) normal, variance = specularAntiAliasingVariance x (|dn/dx|^2 + |dn/dy|^2) x derivativesScale^2, kernel = min(2 variance, threshold), alpha^2 += kernel. It is the deferred-style isotropic kernel used in forward too, replacing an older Vlachos 2015 version. It filters base, clear coat and sheen roughness. Normal maps are not filtered here.
    - Tokuyoshi, Kaplanyan. "Improved Geometric Specular Antialiasing". I3D 2019. <https://doi.org/10.1145/3306131.3317026>, author PDF <https://www.jp.square-enix.com/tech/library/pdf/ImprovedGeometricSpecularAA.pdf>. Status: verified (fetched: PDF text, abstract, related work, §3). Licence: ACM copyright.
      Gives: the improved kernel bandwidth; a simpler deferred roughness calculation; kappa = 0.18 as the Kaplanyan 2016 clamp.
    - Tokuyoshi, Kaplanyan. "Stable Geometric Specular Antialiasing with Projected-Space NDF Filtering". JCGT 10(2), 2021, p. 31 onward. <https://www.jcgt.org/published/0010/02/02/paper.pdf>. Status: verified (fetched: PDF text, abstract, §3, Listings 1 to 3, Eq. 10). Licence: CC BY-ND 3.0.
      Gives: filtering in projected-normal space that removes rim artefacts at low roughness; drop-in HLSL (Listing 3) with SIGMA2 = 1/(2 pi) = 0.159 and KAPPA = 0.18. Earlier work used sigma^2 = 0.25. Filament's defaults (0.15, 0.2) are close to these but not the same.
    - Kaplanyan, Hill, Patney, Lefohn. "Filtering Distributions of Normals for Shading Antialiasing". HPG 2016. Status: listed (not fetched; the two papers above restate and supersede its kernel).
    - Toksvig. "Mipmapping Normal Maps". JGT 10(3), 2005; Olano, Baker. "LEAN Mapping". I3D 2010, 181-188; Dupuy et al. "LEADR Mapping" (SIGGRAPH Asia 2013). Status: listed (not fetched; references confirmed only as printed in Tokuyoshi and Kaplanyan 2019's bibliography). Filament's `roughness_prefilter` tool page (fetched) says only that it builds a prefiltered roughness map from a normal map; it names no method.
- **Alternatives**: geometric SAA (runtime, vertex-normal derivatives) handles silhouettes and curvature; normal-map prefiltering at cook time (Toksvig-style variance to roughness per mip) handles texture detail; LEAN or LEADR keep second moments in extra texture channels and handle anisotropic filtering properly, at more memory. TAA hides residue but is not a fix.
- **Recommendation** (inference): both, as two independent pieces. Runtime: JCGT 2021 Listing 3 (or Filament's simpler form) on base, coat and sheen roughness, per-material on/off plus variance and threshold as in Filament. Cook time: Toksvig-style variance-to-roughness per normal-map mip, stored in the roughness channel; a spike verifies it against a supersampled reference in the harness. LEAN or LEADR only if anisotropic normal detail fails the bar. Defaults: sigma^2 = 1/(2 pi), kappa = 0.18 from the JCGT paper unless the harness shows Filament's values look better.

### Specular occlusion and multi-bounce AO { #brdf-specular-occlusion }

- **Open item**: 2019 to 2023 gap 4 (specular occlusion and multi-bounce AO).
- **Sources**:
    - Jimenez, Wu, Pesce, Jarabo. "Practical Realtime Strategies for Accurate Indirect Occlusion". Activision Technical Memo ATVI-TR-16-01, 2016. <https://www.iryoku.com/downloads/Practical-Realtime-Strategies-for-Accurate-Indirect-Occlusion.pdf>. Status: verified (fetched: PDF text; abstract, §5 multibounce, §6 GTSO). Licence: Activision copyright. Code: Intel's XeGTAO implements it, MIT (README not fetched).
      Gives: GTAO at "0.5 ms on a PS4 at 1080p" (abstract); a cubic fit from AO and albedo to multi-bounce AO (Eq. 10: a = 2.0404 rho - 0.3324, b = 4.7951 rho - 0.6417, c = 2.7552 rho + 0.6903); GTSO, a cone-cone specular occlusion from the bent normal and the AO.
    - Lagarde, de Rousiers 2014 §4.10.2, Listing 26 (above). Status: verified. Specular occlusion from N.V, AO and roughness, for when no bent normal exists.
    - Filament `surface_ambient_occlusion.fs`. Status: verified. Ships both: `SpecularAO_Lagarde` and `SpecularAO_Cones` (Jimenez 2016, using a material bent normal or the screen-space AO bent normal), plus `gtaoMultiBounce`, and Chan 2018 micro-shadowing.
- **Alternatives**: Lagarde (no bent normal, cheapest); GTSO cones (needs bent normals, from bake or the AO pass); ray-traced AO and reflections where S20 provides them, which make specular occlusion a fallback only.
- **Recommendation** (inference): S16 takes multi-bounce AO (Jimenez Eq. 10) and Lagarde specular occlusion by default; GTSO cones when a bent normal is available (material input or AO pass). Add `bentNormal` as an optional base-layer input. The S20 owner decides whether the AO pass outputs a bent normal.

### Subsurface layer { #brdf-subsurface }

- **Open item**: 2019 to 2023 gap 3 and "Research still owed": a subsurface source for the S16 subsurface layer.
- **Sources**:
    - Burley. "Extending the Disney BRDF to a BSDF with Integrated Subsurface Scattering". SIGGRAPH 2015 PBS course notes. <https://blog.selfshadow.com/publications/s2015-shading-course/burley/s2015_pbs_disney_bsdf_notes.pdf>. Status: verified (fetched: PDF text, normalized diffusion section, Eq. 5 and 6). Licence: none printed.
      Gives: the profile R_d(r) = (e^(-r/d) + e^(-r/(3d))) / (8 pi d r), a sum of two exponentials (Eq. 5), normalised by construction (Eq. 6), so the diffuse colour is base colour times the blur, with `scatterDistance` per RGB; zero distance falls back to the diffuse BRDF.
    - Golubev. "Efficient Screen-Space Subsurface Scattering Using Burley's Normalized Diffusion in Real-Time". SIGGRAPH 2018 Advances. <https://advances.realtimerendering.com/s2018/Efficient%20screen%20space%20subsurface%20scattering%20Siggraph%202018.pdf>, DOI 10.1145/3214834.3264541. Status: verified (fetched: slide notes text). Licence: none printed.
      Gives: the real-time version: importance-sampled radial distances on a disk with Fibonacci angles, non-separable kernel in a compute pass; 21 samples per pixel on PS4, 1.16 ms for convolution plus diffuse and specular merge (notes, at the timing slide).
    - Jimenez et al. "Separable Subsurface Scattering". CGF 34(6), 188-197, 2015. <https://doi.org/10.1111/cgf.12529>. Status: verified (fetched: TU Wien publication page abstract only). Licence: Wiley/EG copyright.
      Gives: two 1D convolutions, seven samples per pixel, under 0.5 ms per frame; a post-process step.
    - Filament `surface_shading_model_subsurface.fs`. Status: verified. Only a wrap-style Lambert term with `subsurfaceColor` and `subsurfacePower`; no diffusion profile.
- **Alternatives**: separable SSS (cheapest, two passes, fine for skin at distance); Burley via Golubev (matches OpenPBR's and Disney's parameterisation, more samples); ray-traced or ReSTIR SSS (later, needs ray query, which Q12.2 makes baseline).
- **Recommendation** (inference): parameterise the S16 subsurface layer as Burley normalised diffusion (colour plus per-RGB scatter distance), which maps onto OpenPBR `subsurface_color` and `subsurface_radius`, and render it with Golubev's screen-space method. It needs a diffuse-lighting split in the G-buffer or forward path; that touches Q15.2's bit budget. Separable SSS is the low tier.

### Sheen and cloth { #brdf-sheen }

- **Open item**: Q16.1 sheen layer; Filament reference uses Charlie.
- **Sources**:
    - Estevez, Kulla. "Production Friendly Microfacet Sheen BRDF". SIGGRAPH 2017 PBS course supplement. <https://blog.selfshadow.com/publications/s2017-shading-course/imageworks/s2017_pbs_imageworks_sheen.pdf>. Status: verified (fetched: PDF text, abstract and §2). Licence: ACM-style permission notice.
      Gives: the "Charlie" NDF D(m) = (2 + 1/r) sin^(1/r)(theta) / (2 pi), cheap, single scattering; what Filament ships.
    - Zeltner, Burley, Chiang. "Practical Multiple-Scattering Sheen Using Linearly Transformed Cosines". SIGGRAPH 2022 Talks. <https://doi.org/10.1145/3532836.3536240>, author PDF <https://tizianzeltner.com/projects/Zeltner2022Practical/sheen.pdf>. Status: verified (fetched: PDF text, 2 pages). Licence: copyright held by the authors.
      Gives: a volumetric fuzz layer fitted as an LTC; all parameters fit "a single 32 x 32 three-channel texture"; low roughness gives fuzz, high gives dust; the authors note interest for real-time use with LTC area lights. It is OpenPBR's fuzz model.
- **Alternatives**: Charlie plus Neubelt visibility (Filament; cheapest, no extra table beyond a DFG channel); Zeltner LTC (one 32x32 RGB table, energy-correct layering, matches OpenPBR, and reuses LTC machinery if S19 adds LTC area lights per 2019 to 2023 GI gap 2).
- **Recommendation** (inference): Zeltner LTC as the S16 sheen, because it matches the OpenPBR semantics Q16.2 chose and the table is tiny. Keep Charlie as the fallback while the LTC table loader does not exist. Layer with albedo scaling as OpenPBR does.

### White furnace and energy test methodology { #brdf-white-furnace }

- **Open item**: 2019 to 2023 gap 5 (no energy-conservation golden); W16.1 "white furnace golden".
- **Sources**:
    - OpenPBR spec, white furnace section (above). Status: verified. Lists the configurations that must vanish under uniform white light: white metal (base and specular colour white), white dielectric diffuse, subsurface or translucent, any mix of these, and any of them under a white coat or white fuzz; must hold with thin film, any roughness or anisotropy, normal maps and any opacity.
    - Turquin 2019 Fig. 2 and Kulla and Conty 2017 "GGX Furnace Test" slides. Status: verified. Show single-scattering GGX losing about 60% at roughness 1 (Turquin §1) and the compensated result.
- **Alternatives**: furnace test on the analytic BRDF in the GPU harness function tier (directional albedo E(mu) integrated numerically per lobe, expected 1 within epsilon) versus a pipeline-tier render of a sphere under a uniform environment (expected: invisible sphere).
- **Recommendation** (inference): both tiers. Function tier: one test per lobe and per layer combination from the OpenPBR list, sweeping roughness 0 to 1 and view angle, pass if E is within a stated epsilon of 1 (and at most 1). Pipeline tier: sphere grid under a constant white IBL, FLIP against the background. Put the OpenPBR list into W16.1 as the golden matrix.

## Lights, units and culling

Checked 2026-11-23. "Fetched" means the primary document was downloaded and its text read (PDFs and the PPTX were text-extracted locally). Filament's froxel design is already read on the 2019 to 2023 page (`#filament`, Core §8.4) and is not repeated here.

### Local-light culling and a lights-per-pixel budget { #local-light-culling }

- **Open item**: QSG.7 (who owns local-light culling and the budget); 2026 gap 1 ("local-light culling (clustered or tiled) ... no page owns it"); shadows-gi Open decisions "Local-light culling (clustered or tiled)"; LightOpt's dependency on clustered or tiled culling.
- **Sources**:
    - Olsson, Billeter, Assarsson. "Clustered Deferred and Forward Shading". HPG 2012. <https://www.cse.chalmers.se/~uffe/clustered_shading_preprint.pdf>. Status: verified (fetched: preprint full text, §3.2 subdivision, Fig. 1, Fig. 10). Licence/code: none.
      The canonical clustered paper. Clusters are view-space cells with exponentially spaced depth divisions so cells stay near cubical (§3.2, 32×32 px tiles in the example). Fig. 1: about 2400 lights in 17 ms total (1.5 ms light assignment, 5.6 ms shading) against 26 ms for tiled shading (17.7 ms shading), NVIDIA GTX 480. Clusters can also cull lights by normal cone.
    - Persson. "Practical Clustered Shading". SIGGRAPH 2013 Advances in Real-Time Rendering (Avalanche, Just Cause 3); expanded as part 2 of Olsson, Persson, Billeter, "Real-time Many-light Management and Shadows with Clustered Shading", SIGGRAPH 2015 Courses, DOI 10.1145/2776880.2792712. <https://www.humus.name/Articles/PracticalClusteredShading.pdf>. Status: 2013 slides verified (fetched: full deck text); 2015 course listed (not fetched: course page found via search only).
      Production numbers: 64×64 px tiles, 16 depth slices, far limited to 500 m, a special near slice 0.1 to 5 m (slide list `[0.1, 5.0, 6.8, 9.2, ... 500]`), lookup by one `log2` per pixel into an R16_UINT-style light list. Without the near slice, plain exponential spacing puts half the slices under 3 m. Same lists also light transparents in forward passes.
    - Drobot. "Improved Culling for Tiled and Clustered Rendering". SIGGRAPH 2017 Advances in Real-Time Rendering (Call of Duty: Infinite Warfare). <https://advances.realtimerendering.com/s2017/2017_Sig_Improved_Culling_final.pdf>. Status: verified (fetched: full slide text). Licence/code: none.
      Z-binning: the CPU sorts lights by view Z, the depth range is split into uniform bins, each bin stores a 2×16-bit min/max light id; the GPU keeps 2D tiles (8×8 px) with a flat bitmask of light ids and masks the tile words by the pixel's Z-bin range. Memory scales with tiles plus one small 1D LUT, not tiles × slices. PS4 1080p: tiled 9.00 ms to tiled + Z-bin 7.65 ms (Hangar Fire); base tile 5.7 ms, tile + Z-bin 5.2 ms, scalarised tile 5.1 ms, scalarised tile + Z-bin 4.6 ms (Zombies). Also wave-scalarised light loops and conservative-raster light proxies for occlusion culling of lights.
    - Harada, McKee, Yang. "Forward+: Bringing Deferred Lighting to the Next Level". Eurographics 2012 short paper. Status: listed (not fetched: no stable primary URL tried within budget). Tiled light lists from a depth pre-pass; the baseline Drobot and Persson compare against.
- **Alternatives**:
    - 3D froxel or cluster lists (Olsson 2012, Persson 2013, Filament §8.4): one list per cell, works for any sample with a position, including fog voxels and transparents. Wins when many consumers have no depth buffer. Cost: memory and assignment scale with tiles × slices; a per-froxel cap (Filament: 16) is needed.
    - 2D tiles + Z-binning (Drobot 2017): wins for a visibility-buffer or deferred resolve where every pixel has depth, and with many lights and deep scenes. Lists are a bitmask, so there is no per-cell cap, only a global id limit (16-bit ids in the LUT). Works for transparents and fog too, since a Z-bin needs only view Z, but the 2D tile mask is conservative over the tile's full depth for those.
    - Doom Eternal hybrid binning (Geffroy, SIGGRAPH 2020 Advances) is cited as building on Drobot. Listed (not fetched).
- **Recommendation** (inference): S15 owns light culling as a compute pass after the visibility pass, shared by the material resolve, the transparent forward pass and S21. Spike in W15.5 between Filament froxels and tiles + Z-binning; lean to tiles + Z-binning because Q15.2's visibility buffer gives exact per-pixel depth and the memory does not grow with depth range (relevant to the long view distance and to QSG.15). The "budget" then becomes a global per-view light-count limit plus a measured per-tile shading cost, not a per-cell cap. Shadowed lights stay with S19 (VSM pages). This refines the QSG.7 default (Filament froxels as the reference) rather than overturning the owner choice; the owner confirms in W15.5.

### Area lights: LTC shading and ray-query shadows { #area-lights-ltc }

- **Open item**: QSG.11 (rect and convex polygon area lights for M3); 2019 to 2023 gap "No area-light type, no LTC shading, no light-sampling method"; research still owed "Heitz et al. 2016 LTC ... not read".
- **Sources**:
    - Heitz, Dupuy, Hill, Neubelt. "Real-Time Polygonal-Light Shading with Linearly Transformed Cosines". ACM TOG (SIGGRAPH) 2016. <https://eheitzresearch.wordpress.com/415-2/>. Status: verified (fetched: project page with abstract and downloads; PDF not opened). Licence/code: <https://github.com/selfshadow/ltc_code>, BSD 2-clause style plus a request to cite the 2016 paper (LICENSE read). Q48.1-compatible.
      Fits GGX per view angle and roughness as a 3×3 linear transform of a clamped cosine; the polygon integral becomes a closed-form form factor of the inverse-transformed polygon. Two small LUTs. The repo is the reference for four papers: polygonal (2016), the Hill and Heitz 2016 PBS course "Real-Time Area Lighting: a Journey From Research to Production", linear lights (Heitz and Hill 2017) and line and disk lights (2017), with WebGL demos for quad, line and disk. The repo notes its tables differ in parameterisation from the paper.
    - Heitz, Hill, McGuire. "Combining Analytic Direct Illumination and Stochastic Shadows". I3D 2018. <https://research.nvidia.com/publication/2018-05_combining-analytic-direct-illumination-and-stochastic-shadows>. Status: verified (fetched: abstract page; 69 MB PDF not opened).
      Ratio estimator: shadowed lighting = unshadowed analytic (LTC) × illumination-weighted shadow. Only the shadow ratio is ray-traced and denoised, so noise and blur stay in the shadow and textures and normal maps stay sharp.
    - Lagarde, de Rousiers. "Moving Frostbite to Physically Based Rendering 3.0". SIGGRAPH 2014 PBS course notes, §4.7 and appendix E. <https://seblagarde.files.wordpress.com/2015/07/course_notes_moving_frostbite_to_pbr_v32.pdf>. Status: verified (fetched: full notes text; §4.7 read only at heading and code level). The shipped alternative: sphere, disk, tube, rect lights by representative point and solid-angle form factors, validated against GPU importance sampling and a path tracer (Fig. 3).
- **Alternatives**: Frostbite representative-point lights (cheaper, less exact for rect and polygon, good for sphere and tube); Peters 2021 projected-solid-angle sampling (already in S19.3, pairs with LTC MIS for the ray-query tier); textured LTC lights (Heitz and Hill 2017) not verified.
- **Recommendation** (inference): keep QSG.11's default. Raster: LTC with the ltc_code tables for rect, convex polygon, line and disk. Ray-query tier (W19.4): Heitz 2018's ratio estimator around Peters 2021 sampling, so the denoiser sees only a shadow ratio. Sphere and tube lights may use Frostbite's representative point if line and disk LTC are not wanted. No QSG default changes.

### Many-light sampling at GI ray hits { #many-light-sampling }

- **Open item**: 2019 to 2023 gap "No many-light sampling at GI ray hits" (nothing owns lightcuts, light trees or reservoirs).
- **Sources**:
    - Bitterli, Wyman, Pharr, Shirley, Lefohn, Jarosz. "Spatiotemporal reservoir resampling for real-time ray tracing with dynamic direct lighting" (ReSTIR). ACM TOG (SIGGRAPH) 2020. <https://benedikt-bitterli.me/restir/>. Status: verified (fetched: project page abstract and numbers; PDF not opened; DOI 10.1145/3386569.3392481 from memory, not checked). Licence/code: none on the page.
      Resampled importance sampling with reuse across neighbours and frames, no light structure needed. Unbiased 6× to 60× faster at equal error than the Moreau 2019 BVH; up to 3.4 million dynamic emissive triangles at 1080p in under 50 ms; 11,000 in 15 ms.
    - Conty Estevez, Kulla. "Importance Sampling of Many Lights with Adaptive Tree Splitting". PACMCGIT 1(2), HPG 2018, DOI 10.1145/3233305. <https://www.highperformancegraphics.org/wp-content/uploads/2018/Papers-Session1/HPG2018_ImportanceSamplingManyLights.pdf>. Status: listed (not fetched: slides over the fetch size limit; citation details from the ACM and HPG listings via search). Offline (Sony Imageworks) light BVH with energy, bounds and orientation cone per node.
    - Moreau, Pharr, Clarberg. "Dynamic Many-Light Sampling for Real-Time Ray Tracing". HPG 2019. <https://research.nvidia.com/publication/2019-07_dynamic-many-light-sampling-real-time-ray-tracing>. Status: verified (fetched: abstract page). Two-level light BVH; lower levels refit, not rebuilt. Within 6% of a full rebuild per frame, about two orders of magnitude faster, under 1 ms per frame for thousands of moving lights, 16.1 ms full frame with filtering.
    - NVIDIA RTXDI SDK. <https://github.com/NVIDIA-RTX/RTXDI>. Status: verified licence only (fetched: LICENSE.txt). Licence: "NVIDIA RTX SDKs LICENSE" (proprietary, Jan 2025): no modification or redistribution except as allowed, no reverse engineering, notice required in derived source. Fails Q48.1; use the papers, not the SDK.
- **Alternatives**: a light tree (Moreau two-level, cheap to update, good at GI hits where no temporal reuse exists) against ReSTIR (best for screen-space direct light with reuse; at GI hits it needs ReSTIR GI or world-space reservoirs, not verified here). Simplest: at hit points inside the view, look up the S15 light lists; outside, sample a world-space grid or the light tree.
- **Recommendation** (inference): W20.0 adds a light-sampling row. Default: a GPU two-level light BVH (Moreau 2019) built from the S15 light table and the S16 emissive list, used at GI and reflection hits. ReSTIR DI is a later spike for shadowed many-light direct lighting with ray query (Q12.2 makes it possible). Do not vendor RTXDI.

### Physical light units and physical camera { #physical-light-units }

- **Open item**: QSG.13; 2019 to 2023 materials gap 1 "No light-unit convention or physical camera".
- **Sources**:
    - Lagarde, de Rousiers 2014 (as above). Status: verified (fetched: §4.1 light units, Tables 7 to 9, §5.1 camera). Table 8: area lights in lumen; punctual in candela (lumen input converted); photometric (IES) in candela; emissive in luminance (cd/m²) or EV; sun in lux; sky and image-based in cd/m². Eq. 12: EV at K = 12.5 to luminance is L = 2^(EV100 − 3). Spot luminous power is deliberately decoupled from the cone angle (Eq. 17; the reflector "absorbs" light, acting as a mask) so narrowing the cone does not brighten the light; the exact factor did not extract cleanly. §5.1: EV100 from aperture, shutter, ISO (Eq. 67), exposure compensation (Eq. 68), saturation-based sensitivity with factor 78 (Eq. 74, 75).
    - Epic Games. "Using Physical Lighting Units in Unreal Engine". Official docs. <https://dev.epicgames.com/documentation/en-us/unreal-engine/using-physical-lighting-units-in-unreal-engine>. Status: verified (fetched). Directional in lux; sky light and emissive in cd/m²; point, spot and rect selectable as candela, lumen, EV, nits or unitless (only with inverse-square falloff); project default candela; auto exposure in EV100.
    - Filament §5.1 and §8.1: already read on the 2019 to 2023 page.
- **Alternatives**: Filament spot in lumens coupled to cone angle (physically exact) against Frostbite's decoupled spot (artist-friendly); Unreal's per-light unit choice against one fixed unit per type.
- **Recommendation** (inference): keep the QSG.13 default; the three references agree on lux for the sun and cd/m² for sky, IBL and emissive. Add two small rules: store punctual intensity internally in candela whatever the editor shows (Frostbite, Unreal), and decide the spot convention explicitly (Frostbite's decoupled form is the artist-friendly one). Precision under physical units (pre-exposure, Filament) belongs in W23.1; not covered by these sources.

### Froxel slice function shared with volumetric fog { #froxel-slice-sharing }

- **Open item**: QSG.15; production gap "Froxel range against a far raymarch"; conflict 6 (froxel far plane).
- **Sources**:
    - Wronski. "Volumetric Fog: Unified compute shader based solution to atmospheric scattering". SIGGRAPH 2014 Advances (Assassin's Creed IV). <https://bartwronski.files.wordpress.com/2014/08/bwronski_volumetric_fog_siggraph2014.pdf>. Status: verified (fetched: slides with notes text). Frustum-aligned volume, exponential depth distribution concentrated near the camera; 160×90×64 or 160×90×128; range 50 to 128 m by art direction; about 1.1 ms total.
    - Hillaire. "Physically Based and Unified Volumetric Rendering in Frostbite". SIGGRAPH 2015 Advances. <https://advances.realtimerendering.com/s2015/index.html> (PPTX). Status: verified (fetched: PPTX slide and note text). Slide 12: volume tiles aligned on the 16×16 px light tiles and reusing the per-tile culled light lists; default 8×8 volume tiles, 64 depth slices (720p: 160×90×64). Slide 36, PS4 900p: 2.95 ms at 8×8 tiles, 0.83 ms at 16×16; local lights 1.1 ms of the scattering cost. Analytic in-slice integration fixes leaks for thick slices (notes 29, 30).
    - Persson 2013 (above): the near-slice rule.
- **Alternatives**: one shared froxel grid for lights and fog (Filament); fog volume aligned to the light tiles and reusing their lists (Hillaire 2015); with Z-binning, fog cells look up tile mask and Z-bin by view Z, so only the XY alignment needs sharing.
- **Recommendation** (inference): keep QSG.15's default (share the depth-slice function and near-slice rule, separate resolutions) and add "align fog XY tiles to a divisor of the light tile size", as Frostbite did. If QSG.7 picks Z-binning, sharing reduces to the XY alignment. The shipped ranges (Wronski 50 to 128 m, RDR2 160 m) support the conflict-6 lean to a short froxel range with a far raymarch.

## Micropolygon and virtualised geometry

Checked 2026-11-23. Scope: S18, Q18.1, Q18.2, Q15.3, conflicts 3 and 4, QSG.16, QSG.17, QSG.18, geometry gaps 1, 3, 4, 8, 9 and 10, and the research-still-owed lines on meshoptimizer, METIS, Vulkan forward progress and later Nanite talks. The 2021 Nanite deep dive is not repeated here.

### Cluster LOD builders, Nanite successors and licences { #cluster-lod-builders }

- **Open item**: Research still owed "Whether meshoptimizer's current releases include cluster partitioning or DAG-building helpers, and its licence for Q18.1" and "METIS licence for Q18.1"; Q18.1; conflict 3 ("`ClusterSelect` traverses the DAG"); geometry gaps 1 and 2; research still owed "Later Nanite talks (masked and WPO programmable raster, tessellation, foliage)".
- **Sources**:
    - Kapoulkine, A. "meshoptimizer" v1.3 (released 2026-09-25) README and `demo/clusterlod.h`. https://github.com/zeux/meshoptimizer . Status: verified (fetched: README, `clusterlod.h` source, LICENSE.md, GitHub release API). Licence/code: MIT (LICENSE.md, "Copyright (c) 2016-2026 Arseny Kapoulkine"; `clusterlod.h` header also MIT). Gives Heliogrim the whole stage 1 and 2 toolchain in one MIT dependency: `meshopt_buildMeshlets` (plus `Flex` and `Spatial` variants), `meshopt_partitionClusters` (README: feeds "hierarchical simplification schemes similar to Nanite"; partitions may reach `target + target / 3`), `meshopt_simplifyWithAttributes` (weighted normal, colour, UV error, vertex lock array), `meshopt_SimplifyLockBorder` and `meshopt_SimplifySparse` for group simplification, and `meshopt_computePositionExponent` for shared quantisation (README: in cluster LOD "all clusters at all levels of detail must share the exponent"). `clusterlod.h` is a single-header Nanite-style build: it forces error monotonicity (`max(previous_error * merge_previous, current_error) + current_error * merge_additive`), uses group-merged spheres because precise bounds "may violate monotonicity", states the render rule (draw a cluster when its own group's simplified error is over the threshold and its refined group is -1 or at or under it), and builds "a forest with one tree per DAG level" whose nodes carry worst-case error. It does not use METIS.
    - Karypis Lab. "METIS" and "GKlib". https://github.com/KarypisLab/METIS . Status: verified (fetched: LICENSE and GKlib LICENSE.txt). Licence/code: Apache-2.0, "Copyright 1995-2013, Regents of the University of Minnesota"; GKlib is Apache-2.0 but "bundles a few files derived from third parties that retain their original licenses". Compatible with Q48.1; GKlib's bundled files need a per-file check before vendoring.
    - NVIDIA. "vk_lod_clusters" sample (RTX Mega Geometry). https://github.com/nvpro-samples/vk_lod_clusters . Status: verified (fetched: README). Licence/code: Apache-2.0. An independent production-grade user of the same builder: "a lightly modified copy of meshoptimizer's single header clusterlod.h"; triangle indices packed with `meshopt_encodeMeshlet` ("around 3x"); GPU traversal emits a render-cluster list with no readbacks; mesh-shader raster plus an optional compute software raster for small clusters; streaming with per-frame throttling. Evidence that the meshoptimizer route covers raster and ray tracing.
    - Karis, B. "Journey to Nanite". HPG 2022 keynote. https://www.highperformancegraphics.org/slides22/Journey_to_Nanite.pdf . Status: verified (fetched: slide text and notes). Places Nanite in the explicit-dependency family of Quick-VDR (Yoon et al. 2004) and Batched Multi-Triangulation (Cignoni et al. 2005): "because of how dependent nodes are enforced ... by making the tree monotonic, there isn't actually a difference in how the data would be stored or how the run-time algorithm would work. ... The difference comes in how the data structure was built." Supports the reading that `ClusterSelect` should test a monotonic hierarchy, not walk the DAG.
    - Cignoni, P., Ganovelli, F., Gobbetti, E., Marton, F., Ponchio, F., Scopigno, R. "Batched Multi Triangulation". IEEE Visualization 2005, 207-214. DOI 10.1109/VISUAL.2005.1532797. Status: listed (not fetched: abstract read via search only). The academic origin of the DAG of patches with V-partitions; its abstract names DAG traversal cost as the problem it fixes.
    - Wihlidal, G. "Nanite GPU-Driven Materials". GDC 2024 (Epic). https://media.gdcvault.com/gdc2024/Slides/GDC+slide+presentations/Nanite+GPU+Driven+Materials.pdf . Status: verified (fetched: full slide text and notes, 168 slides). Programmable raster shipped in UE 5.1: visible clusters are sorted into "raster bins" (one per shader and state) in three passes, classify, reserve, scatter; a cluster may reference up to 64 materials, typically 1 or 2; masking is a dynamic branch that skips the 64-bit atomic; software raster computes barycentrics and analytic derivatives from its edge equations. Shading moved to compute in UE 5.4; base pass 4.92 ms to 3.05 ms on Xbox Series X at 70% of 4K. Empty indirect dispatches cost about 0.2 us on PC and about 1.2 us on the async queue; Epic runs shading bins through D3D12 work graphs on an AMD 7900 XT.
    - Epic Games. "Nanite Foliage" (UE 5.9 documentation) and "Working with Nanite-Enabled Content". https://dev.epicgames.com/documentation/unreal-engine/nanite-foliage , https://dev.epicgames.com/documentation/unreal-engine/working-with-naniteenabled-content . Status: verified (fetched: both pages). Foliage is Experimental. Assemblies hold up to 65k part instances encoded into the hierarchy without duplicating geometry, transforms computed during cluster culling (largest tree "3.5 gigabytes" to "29 megabytes"). Voxels: clusters of at most 128 4x4x4 bricks, chosen only where they give lower error than triangles, binned separately, a stored normal distribution sampled stochastically per pixel. Tessellation is Experimental "dynamic programmable displacement" that generates detail per pixel density; masked materials "are fairly expensive"; WPO must be clamped by a max-offset setting so cluster bounds stay valid.
- **Alternatives**:
    - METIS dual-graph partition (Nanite 2021) against `meshopt_partitionClusters`: METIS optimises edge cut more exactly; meshoptimizer keeps one MIT dependency and is what NVIDIA's sample ships. The W18.1 builder-fitness spike already measures this.
    - Batched Multi-Triangulation and Quick-VDR (CPU-side, 2004-2005) are the historical alternatives; they lose because traversal runs on the CPU.
    - Displaced micromesh (DJM, Micro-Mesh Construction) stays `watch`, as the plan already says.
- **Recommendation (inference)**: Q18.1 resolves to "vendor meshoptimizer v1.3 (MIT)", using `clusterlod.h` as the reference implementation for W18.3 and W18.4, not as a black box. Keep METIS (Apache-2.0) only as the W18.1 comparison arm. Conflict 3 resolves in Nanite's favour: `clusterlod.h` and Journey to Nanite both give monotonic error, group-merged bounds and a per-level tree; rewrite `ClusterSelect` as "tests the cluster-group hierarchy keyed by parent error". Gap 2 narrows: `meshopt_simplifyWithAttributes` provides attribute weights and `clusterlod.h` an error cap; scale normalisation is still the W18.3 spike. Gap 5 (quantisation) gets a concrete starting rule: one position exponent per asset across all LOD levels.

### Visibility buffer format and the shared 64-bit target { #visibility-buffer }

- **Open item**: Conflict 4 ("One 64-bit visibility target or a 2x32 merge"); QSG.16; Q15.3; geometry gap 3 (payload is "visible-cluster index, not instance id").
- **Sources**:
    - Burns, C. A., Hunt, W. A. "The Visibility Buffer: A Cache-Friendly Approach to Deferred Shading". JCGT 2(2) 2013, 55-69. https://jcgt.org/published/0002/02/04/ . Status: verified (fetched: paper PDF, abstract and §3). The original: a buffer that "only stores a triangle index and instance ID per sample, encoded in as few as four bytes" against g-buffers of "20+ bytes per visibility sample".
    - Schied, C., Dachsbacher, C. "Deferred Attribute Interpolation for Memory-Efficient Deferred Shading". HPG 2015, 43-49. DOI 10.1145/2790060.2790066. Status: listed (not fetched: abstract via search). Visibility buffer referencing a triangle buffer with analytic attribute derivatives; the basis for derivative reconstruction in the resolve.
    - Wihlidal, G. "Nanite GPU-Driven Materials". GDC 2024 (above). Status: verified. The deciding text for QSG.16: "We rasterize the geometry into a 64bit visibility buffer using atomic max (with 32bit depth in the high bits, and 32bit triangle and visible cluster ID in the low bits)" and "The hardware and software passes both write to the visibility buffer using 64-bit atomics, which means there is no need for any UAV barriers (even if they were to both run on the same queue)". Software bins run on async compute overlapped with hardware bins on the graphics queue.
    - Khronos. "VK_EXT_shader_image_atomic_int64" (rev 1, 2020-07-14, contributors include Epic's Wihlidal). https://docs.vulkan.org/refpages/latest/refpages/source/VK_EXT_shader_image_atomic_int64.html . Status: verified (fetched: refpage). Support is "guaranteed for optimally tiled images with the VK_FORMAT_R64_UINT and VK_FORMAT_R64_SINT formats"; rationale is that image access is "generally more efficient than equivalent buffer accesses" for rasterisation. Device coverage: listed (not fetched: gpuinfo shows about 49% of all reports via search snippet; Intel ANV only since Mesa 25.1). The fallback on devices without it is `shaderBufferInt64Atomics` on a storage buffer.
- **Alternatives**:
    - 2x32 hardware target (depth attachment plus 32-bit id) merged with a software 64-bit buffer: keeps early-Z for the hardware path, costs a merge pass and a barrier between paths. Wins only while S18 stage 3 does not exist (Q15.3's "until S18").
    - 32-bit id only with a separate depth buffer, as in Burns and Hunt: fine for a hardware-only renderer.
- **Recommendation (inference)**: QSG.16 default holds and conflict 4 resolves to the 64-bit target at stage 3: one `R64_UINT` storage image, depth high, `{visible cluster index, triangle index}` low, written by both paths with `atomicMax` (reversed Z) or `atomicMin`. Keep Q15.3's 2x32 for W15.1 and stage 1. Make `VK_EXT_shader_image_atomic_int64` a required feature on the S12 minimum spec at stage 3 (the baseline RTX 4070 and RDNA2+ expose it per gpuinfo, unverified per device), with a storage-buffer fallback written once in ASL. State the payload as the visible-cluster index (Nanite), which closes the payload half of gap 3.

### Software rasterisation on the GPU { #software-raster }

- **Open item**: Geometry gap 3 (SW/HW share); thesis gaps 3 and 4 (near-plane rule, crossover start); W18.5.
- **Sources**:
    - Laine, S., Karras, T. "High-Performance Software Rasterization on GPUs". HPG 2011. https://research.nvidia.com/publication/2011-08_high-performance-software-rasterization-gpus . Status: verified (fetched: NVIDIA publication page and abstract). Licence/code: cudaraster, open source (Google Code archive; licence not checked). A full ordered pipeline in CUDA "within a factor of 2-8x compared to the hardware graphics pipeline"; the baseline that shows full-pipeline software raster loses on normal triangles.
    - Kenzel, M., Kerbl, B., Schmalstieg, D., Steinberger, M. "A High-Performance Software Graphics Pipeline Architecture for the GPU". ACM TOG 37(4) (SIGGRAPH 2018), Art. 140. DOI 10.1145/3197517.3201374. Status: listed (not fetched: abstract via search). "Within one order of magnitude" of hardware on 100+ game scenes; again the general case loses.
    - Schütz, M., Kerbl, B., Wimmer, M. "Rendering Point Clouds with Compute Shaders and Vertex Order Optimization". CGF 40(4) (EGSR 2021). DOI 10.1111/cgf.14345. Status: verified (fetched: arXiv 2104.07526 PDF text, Listing 1). The minimal 64-bit pattern: `int64_t point = (depth << 24) | rgb; atomicMin(framebuffer[pixelID], point);`, plus warp-level de-duplication that cuts atomics "from 32 to just one" when neighbours hit the same pixel. "Up to an order of magnitude" faster than hardware points.
    - Schütz, M., Kerbl, B., Wimmer, M. "Software Rasterization of 2 Billion Points in Real Time". arXiv 2204.01287 (2022). Status: verified (fetched: arXiv abstract). Venue not confirmed on the page (believed HPG 2022 / CGF; unverified). Adaptive precision to "4" bytes per point with visibility buffers.
    - Schütz, M., Lipp, L., Kristmann, E., Wimmer, M. "CuRast: Cuda-Based Software Rasterization for Billions of Triangles". arXiv 2604.21749 (April 2026). Status: verified (fetched: arXiv abstract). A three-stage triangle software raster: small triangles via `atomicMin`, larger ones passed on; 2-5x faster than Vulkan on unique dense meshes, 12x instanced, but "Vulkan remains an order of magnitude faster for low-poly meshes"; future work names meshoptimizer cluster LODs. Preprint, not peer reviewed. Code at github.com/m-schuetz/CuRast (licence not found).
- **Alternatives**: full software pipeline (Laine and Karras, Kenzel) loses to hardware on large triangles; per-triangle classification (owner's thesis) suffers mixed waves; per-cluster classification (Nanite, CuRast's staged split) is the current best.
- **Recommendation (inference)**: W18.5 keeps per-cluster classification and adds the CuRast rule as the large-triangle fallback: any cluster with a triangle crossing the near plane or above the edge threshold goes to the hardware path (closes thesis gap 3). Add warp-level de-duplication of atomics from Schütz 2021 to the software path as a measured option.

### GPU forward progress and persistent threads { #forward-progress }

- **Open item**: QSG.17; geometry gap 4; research still owed "Vulkan and SPIR-V wording on workgroup forward progress, for gap 4".
- **Sources**:
    - Khronos. Vulkan specification, "Shader Execution" (latest, docs.vulkan.org/spec/latest/chapters/shaders.html). Status: verified (fetched: full chapter HTML, searched for "forward progress", "eventually", "relative execution"). The only wording is "The relative execution order of invocations of the same shader type is undefined". No forward-progress guarantee between workgroups appears in the chapter or the memory-model appendix (no hits for "forward progress" in either).
    - Khronos Vulkan-Docs issue #2233 "Forward Progress Guarantees for Compute Workgroups" (open, Roadmap Feedback). https://github.com/KhronosGroup/Vulkan-Docs/issues/2233 . Status: verified (fetched: issue thread). A Khronos member (2023-11-07) says the group is "working on something like this"; on 2025-05-22 the same member says it is not in Roadmap 2026 because "we can't yet specify exactly what we could reliably enable, and thus can't test or validate it". The filer names Nanite's queue as working reliably only on consoles.
    - Sorensen, T., Donaldson, A. F., Batty, M., Gopalakrishnan, G., Rakamaric, Z. "Portable Inter-workgroup Barrier Synchronisation for GPUs". OOPSLA 2016, 39-58. DOI 10.1145/2983990.2984032. Status: listed (not fetched: abstract via search). Occupancy discovery: launch only as many workgroups as can be co-resident, then a starvation-free barrier is safe.
    - Sorensen, T., Evrard, H., Donaldson, A. F. "GPU Schedulers: How Fair Is Fair Enough?". CONCUR 2018, LIPIcs 118, DOI 10.4230/LIPIcs.CONCUR.2018.23. Status: verified (fetched: PDF, abstract). Licence: CC-BY. Defines HSA, OpenCL and occupancy-bound (OBE) fairness and finds none "strong enough to provide the fairness properties required by" existing GPU applications.
    - Sorensen, T., Salvador, L. F., Raval, H., Evrard, H., Wickerson, J., Martonosi, M., Donaldson, A. F. "Specifying and Testing GPU Workgroup Progress Models". OOPSLA 2021, DOI 10.1145/3485508. Status: verified (fetched: PDF text §1). 483 litmus tests on 8 GPUs from 5 vendors via Vulkan, CUDA and Metal: "all current GPUs support the OBE progress model" and HSA, but Apple and ARM GPUs fail LOBE. So spinning on a workgroup that has started is observed safe; spinning on one that may not have started is not.
    - Microsoft. "D3D12 Work Graphs" spec. https://microsoft.github.io/DirectX-Specs/d3d/WorkGraphs.html . Status: verified (fetched: first 100k characters). The official answer: "the system will find a way to schedule all generated work"; calls persistent long-running cross-communicating threads "clever and fragile"; deadlock only if a producer waits on a consumer; mesh nodes were "not supported yet" in the text read. D3D12 only; Vulkan has only `VK_AMDX_shader_enqueue` (provisional, not checked).
- **Alternatives**: level-by-level indirect dispatch (portable, costs one dispatch and barrier per hierarchy level, about 0.2 us per empty dispatch per Wihlidal 2024); OBE-safe persistent threads sized by occupancy discovery (works on desktop vendors per OOPSLA 2021, not promised by Vulkan); work graphs (D3D12 only, off the table for a Vulkan-only engine).
- **Recommendation (inference)**: QSG.17 default holds. Level-by-level dispatch is the shipping path. A persistent-thread variant may exist only behind a capability flag, with grid size bounded by measured occupancy (Sorensen 2016) so it relies on OBE alone, and only on vendors tested. Record in S11 and S15 that Vulkan gives no inter-workgroup progress guarantee (spec "Shader Execution", issue #2233) and recheck when Khronos ships the planned feature.

### Ray tracing of cluster geometry { #cluster-ray-tracing }

- **Open item**: Geometry gap 9 ("no page says what the BLAS holds for DAG geometry"); Q12.2.
- **Sources**:
    - Khronos / NVIDIA. "VK_NV_cluster_acceleration_structure" proposal. https://docs.vulkan.org/features/latest/features/proposals/VK_NV_cluster_acceleration_structure.html . Status: verified (fetched: proposal). CLAS built from small clusters, cannot go in a TLAS directly; Cluster BLAS built from CLAS references; templates for instantiation; one multi-indirect command so builds are GPU-driven; LOD named as a motivating case. Registry lists it as extension 570, "Not ratified" (listed via search). NVIDIA-only.
    - Patel, A. (Microsoft). "[PREVIEW] Raytracing: Clustered Geometry, Partitioned TLAS, Indirect Acceleration Structure Builds". DirectX blog, 2026-10-28. https://devblogs.microsoft.com/directx/clas-ptlas-preview/ . Status: verified (fetched: post). Cross-vendor in D3D12: CLAS of "up to 256 triangles and 256 vertices", no refit "intentionally", SM 6.10 preview; RTX, RX 9000, Arc B-series, Qualcomm later; for LOD, apps "assemble different sets of existing CLAS rather than rebuild from triangles". Sample (RX 9070): AS memory 7,519 to 774 MiB, build 788 to 3.11 ms, but scratch 1.83 to 526 MiB, and "DO NOT ASSUME GAMES WILL SEE THIS MAGNITUDE OF WINS".
    - NVIDIA. vk_lod_clusters (above). Status: verified. Builds CLAS per resident cluster group and per-instance BLAS from the same LOD selection as raster; positions kept only transiently for CLAS builds.
    - Epic. "Working with Nanite-Enabled Content" and Nanite overview. Status: verified (fetched). UE's default is still a fallback mesh for ray tracing; native Nanite ray tracing is Experimental (`r.RayTracing.Nanite.Mode 1`).
- **Alternatives**: a separate coarse BLAS per asset (UE fallback mesh; works on every ray-query GPU, mismatched against raster); per-frame BLAS from selected clusters with standard KHR builds (too slow, per the DirectX sample); CLAS from the selected cut (best, but vendor-specific in Vulkan today).
- **Recommendation (inference)**: The S18 BLAS holds a fixed coarse LOD cut of the DAG, built once per asset with `VK_KHR_acceleration_structure`, matching Nanite's fallback. Track `VK_NV_cluster_acceleration_structure` and its cross-vendor successor (a VK_EXT is reported in an NVIDIA 2026 Linux driver note via search, not found in the registry, unverified) as a later tier. Add a line to S18 and S19 saying ray-query shadows trace the fallback cut, so shadow-raster mismatch is a known artefact.

### Mesh shader best practice { #mesh-shaders }

- **Open item**: Conflict 5 and geometry gap 10 (stale mesh-shader wording); Q18.2; meshlet sizing in W18.1.
- **Sources**:
    - Kubisch, C. "Introduction to Turing Mesh Shaders". NVIDIA developer blog, 2018-09-17. https://developer.nvidia.com/blog/introduction-turing-mesh-shaders/ . Status: verified (fetched). Secondary (vendor blog, primary publication of the API). "up to 64 vertices and 126 primitives"; best gains from culling in task shaders.
    - Oberberger, M., Kuth, B., Meyer, Q. "Mesh Shader Optimization and Best Practices". AMD GPUOpen, 2024-01-16. https://gpuopen.com/learn/mesh_shaders/mesh_shaders-optimization_and_best_practices/ . Status: verified (fetched). At most 128 vertices and 256 triangles per meshlet; 128 threads, one per vertex; amplification groups should handle at least 32 to 64 meshlets; payload minimal.
    - Khronos. `VK_EXT_mesh_shader` (2022). Status: listed (cited by the plan, not refetched).
- **Alternatives**: Nanite's 128-triangle clusters drawn by a hardware path that does not need mesh shaders (vertex fallback for pre-mesh-shader GPUs); `clusterlod.h` defaults (configurable max vertices, min and max triangles).
- **Recommendation (inference)**: W18.1 picks 64 vertices and 124 to 128 triangles as the starting meshlet (fits Kubisch's 126 rule and AMD's 128 ceiling and matches Nanite's 128). Fix the stale wording in micropolygon and render-graph-gpu-driven (Q12.2 and Q18.2 win). Note: `questions.md` Batch row for Q18.2 still shows default "Optional" while work/micropolygon's Decisions say required; flag for the owner.

### Far-field proxies and impostors { #far-field-proxies }

- **Open item**: QSG.18; geometry gap 8.
- **Sources**:
    - Epic Games. "Nanite Foliage" (above). Status: verified. Epic's own far-field answer for dense aggregates is now in-hierarchy voxel clusters (128 bricks of 4x4x4, used only where error is lower than triangles), not impostors; Assemblies remove part duplication.
    - Epic Games. "Hierarchical Level of Detail" (UE documentation). https://dev.epicgames.com/documentation/en-us/unreal-engine/hierarchical-level-of-detail-in-unreal-engine . Status: verified (fetched: overview only). Merged proxy mesh and material for groups of actors at distance; clustering, simplification and World Partition layers not on that page.
    - Brucks, R. "Octahedral Impostors". ShaderBits blog, 2018. https://shaderbits.com/blog/octahedral-impostors/ . Status: listed (not fetched: page body did not render; archive blocked). Secondary (author's primary publication; used in Fortnite, per the author's GDC 2018 post seen via search). Captures views on an octahedral or hemi-octahedral grid and blends the three nearest frames.
- **Alternatives**: per-mesh octahedral impostor (cheap, view-dependent lighting baked or normal-lit, breaks under TAA if frames pop); in-DAG voxel LOD (Nanite Foliage, Experimental, keeps one pipeline); merged HLOD proxy across actors (world streaming's job).
- **Recommendation (inference)**: QSG.18 default holds with a sharper split: S18 owns per-mesh far LOD inside the DAG (its coarsest levels, with a voxel-cluster level as a later spike for foliage), and S25 owns octahedral impostors for foliage; merged multi-actor proxies stay with S40. Do not add a second impostor system in S18 unless W18.4 measures tiny-instance cost above budget.

## Global illumination

Agent `gi2`, 2026-11-23. PDFs were fetched and extracted with `pdftotext -layout`. Slide decks give slide text and notes only. "Verified" means the named parts were read. Numbers are the authors' own, on their hardware.

### DDGI and its production follow-up { #ddgi }

- **Open item**: research still owed ("DDGI (Majercik et al. JCGT 2019) ... cited by OSC and Lumen but not read"); conflict 2 and QSG.10 (per-cell DDGI grid); W20.0 comparison; Q20.2 default "probe grid first".
- **Sources**:
  - Majercik, Guertin, Nowrouzezahrai, McGuire. "Dynamic Diffuse Global Illumination with Ray-Traced Irradiance Fields". JCGT 8(2) 2019. https://jcgt.org/published/0008/02/01/paper-lowres.pdf. Status: verified (fetched: abstract, §5 interpolant list, §6.2 Tables 1 and 2). Licence/code: paper only; reference GLSL is in the paper.
    Gives: the visibility-aware interpolant. It stacks a backface test, a Chebyshev (mean and variance of depth) visibility test as in variance shadow maps, a normal bias on the shading point, and down-weighting of irradiance below 5% of range. Cost: 32×8×32 probes, 64 rays per probe, 8×8 probes in RGB10A2 with RG16F depth. The indirect components total 2.6 ms on an RTX 2080 Ti, with every probe updated every frame (Table 2). Throughput is about 1.5 to 1.66 Grays/s (Table 1). Probe count matters more than probe resolution (§6.1).
  - Majercik, Marrs, Spjut, McGuire. "Scaling Probe-Based Real-Time Dynamic Global Illumination for Production". JCGT 10(2) 2021. https://jcgt.org/published/0010/02/01/paper-lowres.pdf (also arXiv 2009.10796). Status: verified (fetched: abstract, §2 overview, §4.1 to §4.3, §5 and §6 headings, §7.1, §7.3, §7.4, §8.1). Licence/code: paper only.
    Gives the production layer: a self-shadow bias (§4.1), heuristics that lower hysteresis to converge faster (§4.3), probe relocation out of geometry (§5), and a probe state machine with sleeping probes for 30 to 50% savings (§6, §7.1). For large worlds (§7.3) it uses a camera-tracking window: a 3D circular buffer where planes of probes leapfrog the camera. Multi-resolution volumes cascade out from the camera and blend densest-first (§7.4). §8.1 still reports ghosting from small bright moving lights, and notes that a per-frame ray budget is not implemented.
  - NVIDIA. RTXGI-DDGI SDK. https://github.com/NVIDIAGameWorks/RTXGI-DDGI (License.txt) and https://github.com/NVIDIA-RTX/RTXGI (License.md). Status: verified (fetched: both licence files). Licence/code: "NVIDIA RTX SDKs LICENSE", proprietary. Redistribution is in object code only, inside an application with "material additional functionality". Distributed modified source must carry an NVIDIA notice, and NVIDIA marks are required on the credits screen. The RTXGI-DDGI text also requires applications to be "fully interoperable" with NVIDIA GPUs. Not usable under Q48.1; read the papers instead.
- **Alternatives**: the screen-probe gather with a world cache (Lumen, GI-1.0) wins on contact detail, where DDGI shows no small-scale AO (Split RC §7: DDGI misses the banner-to-wall AO). On-surface caches and surfels win on thin walls. DDGI wins on simplicity, on its O(1) query "for locations anywhere in space" (2021 §1), which also serves fog and transparents, and on bounded cost.
- **Recommendation** (inference): keep DDGI as the probable diffuse baseline (Q20.2), and take the 2021 paper's camera-tracking window and multi-volume cascade as the large-world layout. That layout is camera-centred, not per cell. The conflict-2 wording "only the per-cell DDGI grid" keeps per-cell data should change: DDGI's own production form does not, so the per-cell DDGI grid is Heliogrim's design, not DDGI's. This supports QSG.10's default (warm start).

### AMD GI-1.0 and FidelityFX Brixelizer GI { #gi-1-0-brixelizer }

- **Open item**: research still owed ("AMD GI-1.0 (Boissé et al. 2023) ... GI-1.0 is OSC's baseline"); W20.0 comparison.
- **Sources**:
  - Boissé, Meunier, de Dinechin, Oliver, Bartels, Veselov, Eto, Harada. "GI-1.0: A Fast Scalable Two-Level Radiance Caching Scheme for Real-Time Global Illumination". AMD technical report, arXiv 2310.19855, 2023. https://arxiv.org/pdf/2310.19855. Status: verified (fetched: abstract, §2.1, §2.2.2, Table 1 text, §5 UE5 comparison, §6). Licence/code: Capsaicin framework https://github.com/GPUOpen-LibrariesAndSDKs/Capsaicin, MIT (LICENSE read).
    Gives: a screen cache of 8×8 octahedral screen probes, spawned on one pixel per 8×8 tile, plus a world cache in a two-level spatial hash with LRU decay. The hash descriptor carries extra terms to stop thin-wall leaks (§2.2.2). Table 1 total is 1.932 to 3.124 ms on an RX 6900 XT, with DXR 1.1. In the UE5 Archviz comparison, GI-1.0 hardware tracing took 2.4 ms against Lumen software tracing at 2.6 ms (Fig. 21). The stated limit (§6.1): multi-bounce through "temporal radiance feedback" works only when the reflector was visible in the previous frame, which hurts interiors.
  - AMD. FidelityFX Brixelizer and Brixelizer GI 1.0.1. FidelityFX SDK tag v1.1.4, `docs/techniques/brixelizer-gi.md` and `brixelizer.md`. https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/tree/v1.1.4. Status: verified (fetched: algorithm overview, resources, licence files at v1.1.4, v2.0.0 and main). Licence/code: v1.1.4 LICENSE.txt is MIT, and v2.0.0 docs/license.md is MIT. Current `main` (FSR SDK 2.x) has a binary-only licence that forbids reverse engineering, and the Brixelizer sources are no longer in its tree. Pin v1.1.4 if code is read.
    Gives: "a simplified implementation of AMD GI-1.0" that traces a sparse SDF brick structure (Brixelizer cascades, static and dynamic) instead of a BVH. It spawns 8×8 octahedral screen probes and keeps a world irradiance cache as SH2 per brick. Radiance comes from the previous frame's lit output, so it inherits GI-1.0's feedback limit. HLSL compute only (CS 6.6).
- **Alternatives**: Lumen (more features, closed design, documented in talks); OSC (already read; GI-1.0 is its baseline).
- **Recommendation** (inference): GI-1.0 is the closest open, MIT-licensed, hardware-ray-query design to "screen gather plus world hash cache". W20.0 should read it alongside OSC as the screen-probe candidate. Capsaicin is the code reference. Its feedback-only multi-bounce argues for an explicit world-space bounce path, for example probes or a hash cache that traces itself, if interiors matter.

### Lumen 2022: surface cache, software tracing, far field, Nanite proxies { #lumen-2022 }

- **Open item**: research still owed ("The SIGGRAPH 2022 Lumen talk ... Still unverified on shadows-gi"); conflict 1 and QSG.12; W20.0 interplay with virtual geometry.
- **Sources**:
  - Wright, Narkowicz, Kelly. "Lumen: Real-time Global Illumination in Unreal Engine 5". SIGGRAPH 2022 Advances in Real-Time Rendering course. https://advances.realtimerendering.com/s2022/SIGGRAPH2022-Advances-Lumen-Wright%20et%20al.pdf. Status: verified (fetched: full slide text and notes; perf tables partly garbled). Licence/code: slides only.
    What it gives Heliogrim:
    - The surface cache is axis-aligned "cards" per mesh, built at import in about 0.2 ms for a 1.5M-triangle mesh. Missing coverage loses energy instead of leaking. Card capture runs on a fixed budget of 512×512 texels per frame.
    - Software tracing uses per-mesh SDFs as narrow-band virtual volume textures, streamed by GPU feedback, and a global SDF of 4 sparse 256³ clipmaps around the camera. A half-voxel expand fixes thin-surface leaks but over-occludes, so reflections skip it.
    - Hardware tracing on "The Matrix Awakens" (PS5, 1080p) used Nanite fallback meshes in the BLAS. Self-intersection against the proxy is fixed by a short epsilon ray that ignores back faces, then a long ray. Near-field and far-field TLAS are traced in tiers. Notes: "high-quality Nanite support for ray tracing is still an active area of research."
    - The notes say "Hardware Ray Tracing is great and it is the future, but we need options to scale down". On kitbashed content ("Lumen in the Land of Nanite"), HWRT "is so expensive in this content that we could have never shipped with it".
    - Totals on PS5 at 1080p, software tracing with global SDF only: 2.77 ms High, 4.63 ms Epic.
- **Alternatives**: GI-1.0 (hardware rays, hash cache, no surface parametrisation). DDGI (no surface cache, volume probes).
- **Recommendation** (inference): this is the source for the W20.0 point about micropolygon interplay. Hardware ray query against a proxy BVH needs the short-then-long ray fix, or screen traces first, to hide proxy-to-cluster mismatch. Keep Q12.2 (conflict 1: the plan wins). Note one caveat for W20.1: heavily overlapping modular kits can make BVH traversal unshippable, and an SDF trace was Lumen's answer. That supports the Q20.1 default keeping a global SDF as a far-field or overlap fallback, not as a below-baseline tier. QSG.12 default ("No") stands.

### ReSTIR GI, ReSTIR PT, Area ReSTIR and path-traced caches (SHaRC, NRC) { #restir-and-path-traced-caches }

- **Open item**: W20.0 comparison ("ReSTIR-based GI"); gap 5 (many-light sampling at GI hits); Q20.3 (ray-traced GI tier).
- **Sources**:
  - Ouyang, Liu, Kettunen, Pharr, Pantaleoni. "ReSTIR GI: Path Resampling for Real-Time Path Tracing". CGF 40(8), HPG 2021. DOI 10.1111/cgf.14378, PDF https://pub-3d16d67d2c68402fa2fb05197bac91f9.r2.dev/RESTIR-GI.pdf (linked from the co-author's page). Status: verified (fetched: abstract, Fig. 1, Fig. 8 caption, §4.3 bias). Licence/code: paper only.
    Gives: MSE improvements of 9.3× to 166× at 1 spp. Path tracing took 8.0 ms against ReSTIR GI at 8.9 ms on an RTX 3090 (Fig. 1). At 1920×1050 on an RTX 3080: initial sampling 3.2 ms for one bounce, reuse 4.6 ms (Fig. 8). Bias from spatial reuse sits mainly in shadow areas (§4.3).
  - Lin, Kettunen, Bitterli, Pantaleoni, Yuksel, Wyman. "Generalized Resampled Importance Sampling: Foundations of ReSTIR" (ReSTIR PT). ACM TOG (SIGGRAPH) 2022. https://research.nvidia.com/publication/2022-07_generalized-resampled-importance-sampling-foundations-restir. Status: verified (fetched: NVIDIA publication page abstract only; the PDF link redirected). Licence/code: paper only.
    Gives: a framework for reuse over correlated samples, and ReSTIR PT, which handles many-bounce diffuse and specular "while shading just one path per pixel".
  - Zhang, Lin, Kettunen, Yuksel, Wyman. "Area ReSTIR: Resampling for Real-Time Defocus and Antialiasing". ACM TOG 43(4) Art. 98, SIGGRAPH 2024. https://research.nvidia.com/labs/rtr/publication/zhang2024area/zhang2024area.pdf. Status: verified (fetched: Fig. 1 and 2 captions, abstract). Licence/code: paper only.
    Gives: reuse that integrates over sub-pixel and lens coordinates, for foliage, hair and sub-pixel detail. Fig. 1: path tracing 4.2 ms, ReSTIR PT 9.5 ms, Area ReSTIR 14.0 ms. It is relevant to micropolygon content, but it is a full path-tracing tier.
  - NVIDIA. SHaRC (Spatially Hashed Radiance Cache). https://github.com/NVIDIA-RTX/SHARC (README, docs/Integration.md, License.md). Status: verified (fetched). Licence/code: NVIDIA RTX SDKs licence, proprietary, so not usable under Q48.1.
    Gives: Update, Resolve and Query passes over a world-space hash grid with logarithmic levels by camera distance. The suggested size is 2^22 entries, with 8-byte hash, 16-byte accumulation and 16-byte resolved entries.
  - Müller, Rousselle, Novák, Keller. "Real-time Neural Radiance Caching for Path Tracing". ACM TOG 40(4) Art. 36, 2021. https://arxiv.org/pdf/2106.12372. Status: verified (fetched: abstract, Fig. 1, §3 to §4 headings). Licence/code: paper; NVIDIA's NRC library ships in RTXGI 2 under the RTX SDKs licence.
    Gives: online-trained MLP radiance cache with about 2.6 ms overhead at 1080p on an RTX 3090. It needs a fully fused MLP implementation, which is not Vulkan-portable today (inference).
- **Alternatives**: probe and screen-cache GI (DDGI, GI-1.0, Lumen) at a third or less of the cost. Kajiya (below) shows ReSTIR GI plus a hash irradiance cache in a Vulkan renderer at about 2.3 ms indirect diffuse plus 0.55 ms cache on an RX 6800 XT.
- **Recommendation** (inference): keep ReSTIR and path-traced caches out of the baseline GI, which matches the Q20.3 default. Read ReSTIR GI for the reservoir idea only. The hash-cache pattern (SHaRC, GI-1.0, kajiya) is the clean open design for a world-space layer that needs no per-cell data. It is a credible alternative to the DDGI volume for W20.0.

### Radiance cascades follow-ups { #cascades-follow-ups }

- **Open item**: research still owed ("Split radiance cascades (arXiv 2607.20384) and holographic radiance cascades (arXiv 2505.02041): full text"); W20.5 cascade spike; Q20.2; owed check "memory per km² and the bilinear-fix cost".
- **Sources**:
  - Freeman, Sannikov, Pitt-Francis. "Split Radiance Cascades: Real-Time Global Illumination via Sparse Radiance Probes". arXiv 2607.20384 v1 22 Jul 2026, v2 11 Oct 2026, 13 pages. No journal reference. CC BY-SA 4.0. https://arxiv.org/pdf/2607.20384. Status: verified (fetched: full text: abstract, §2, §4, §5.2, §6, Table 2, §7, §8.1). Licence/code: no code release seen.
    Gives the first 3D world-space cascades design:
    - Storage is a per-cascade sparse hash map. The key packs probe position into 18 bits per axis plus a 10-bit LOD, rebuilt each frame from an indirection buffer. Probe LODs keep probes a constant size on screen.
    - "Ray splitting" traces 1 spp from visible surfaces and deposits each hit into all cascades. Settings: 4 cascades, 32 base directions.
    - Single-frame totals on an RTX 3080 Laptop (Table 2) are 8.6 ms for Sponza and 11.5 ms for San Miguel. Tracing (OptiX) is 1.3 and 4.5 ms of that. The code is unoptimised and stores radiance in fp32.
    - Limits (§7, §8.1): misses detail below the base probe spacing, leaks from interpolation during merging, overblurs hard shadows, and moving objects are future work. No memory per km² is reported.
    - The paper states that RC "has been demonstrated as a screenspace GI algorithm to great effect in Path of Exile 2" (a Grinding Gear Games co-author).
  - Freeman, Sannikov, Margel. "Holographic Radiance Cascades for 2D Global Illumination". arXiv 2505.02041 v1, 4 May 2025, no journal reference. https://arxiv.org/pdf/2505.02041. Status: verified (fetched: abstract, Fig. 1, §limitations headings). Licence/code: arXiv licence.
    Gives: 2D only; 7.67 ms at 1024² with lower RMSE than path tracing at 600 spp (Fig. 1). Split RC §2 says the same layout in 3D "would require (4) memory for a scene ... times the base cascade probe spacing in size" (garbled in extraction), meaning a cubic blow-up. So it is not a 3D path.
  - Peer-reviewed 3D cascades work: none found. A search for EGSR, HPG, CGF and I3D returned only arXiv preprints, theses, and a DiGRA 2026 comparison against Unity (a games-research venue). Status: listed (search only).
- **Alternatives**: DDGI (same probe idea, coarse, cheap). Hash radiance caches (SHaRC, GI-1.0), which Split RC itself names as its nearest design.
- **Recommendation** (inference): keep W20.5 as an optional spike after the probe path, as planned (Q20.2 stays). Split RC at 8.6 to 11.5 ms on a laptop 3080, with no moving objects, is outside a 60 fps GI budget today. W20.5 must measure memory per km² itself, because the paper does not report it. Peer review is still missing.

### Surfel spawning, Godot SDFGI and studio GI talks { #surfels-sdfgi-studio }

- **Open item**: research still owed ("Tomasz Stachowiak's surfel spawning talk, referenced by GIBS"); W20.0 candidates.
- **Sources**:
  - Stachowiak. "Stochastic all the things: raytracing in hybrid real-time rendering". Digital Dragons 2018, EA SEED. https://media.contentapi.ea.com/content/dam/ea/seed/presentations/dd18-seed-raytracing-in-hybrid-real-time-rendering.pdf. Status: verified (fetched: slide text, surfel section). Licence/code: slides only.
    Gives the original spawning rule:
    - Calculate surfel coverage per pixel and find the lowest coverage in each 16×16 tile.
    - Spawn a surfel on that pixel probabilistically, and continue while coverage is below a threshold.
    - Surfels are path traced, unidirectional with explicit light connections, and skinned with their mesh.
    GIBS (already read) is the scaled version.
  - Embark Studios. kajiya GI overview. https://github.com/EmbarkStudios/kajiya/blob/main/docs/gi-overview.md. Status: verified (fetched: doc, README, licence). Licence/code: MIT or Apache-2.0. The repository is archived and "no longer maintained". It is an author doc (secondary), and the current design is not surfels.
    Gives:
    - ReSTIR GI at half resolution, plus an irradiance cache of 12 camera-aligned sparse 32³ clipmaps with at most 65,536 entries. Indirect diffuse takes about 2.3 ms and the cache about 0.55 ms on an RX 6800 XT at 1080p.
    - Leak fixes: cache entries store the lowest bounce index that touched them, and the lookup is offset by the normal.
  - Godot Engine docs. "Signed distance field global illumination (SDFGI)". https://docs.godotengine.org/en/stable/tutorials/3d/global_illumination/using_sdfgi.html. Status: verified (fetched: page text). Licence/code: Godot is MIT (not re-read here).
    Gives: camera-following SDF cascades that double in cell size, with no ray-tracing hardware. Supports dynamic lights, "but not dynamic occluders or dynamic emissive surfaces". Light does not leak while walls are thicker than a voxel of the cascade. Updates happen as the camera crosses cascades. Convergence takes 25 frames by default. It is "one of the most demanding" GI modes in Godot.
  - O'Donnell. "Precomputed Global Illumination in Frostbite". GDC 2018. https://media.contentapi.ea.com/content/dam/eacom/frostbite/files/gdc2018-precomputedgiobalilluminationinfrostbite.pdf. Status: listed (not fetched: search summary only; baked lightmaps and probes with the Flux path tracer).
  - Remedy (Control, Alan Wake 2): no GI talk with published slides found. Status: listed (searched; the GDC 2024 Remedy talks found were on other topics).
- **Alternatives**: covered above.
- **Recommendation** (inference): SDFGI shows the cost of a pure software path that cannot handle dynamic occluders. That is further evidence for keeping QSG.12 at "No". Stachowiak's coverage rule is the reference if W20.0 picks surfels.

### Probe leak mitigation { #probe-leak-mitigation }

- **Open item**: gap 4 ("No leak-mitigation strategy ... S20 says only 'with visibility'").
- **Sources**:
  - DDGI 2019 §5 and DDGI 2021 §4.1, §5, §6 (above). Status: verified. Backface test, Chebyshev depth moments, normal bias and self-shadow bias, low-irradiance down-weighting, probe relocation out of walls, and probe states.
  - Hooker. "Volumetric Global Illumination at Treyarch". SIGGRAPH 2016 Advances course. https://www.activision.com/cdn/research/Volumetric_Global_Illumination_at_Treyarch.pdf. Status: verified (fetched: slide text). Licence/code: slides only.
    Gives: the common approach is adjusting trilinear weights on the normal [Silvennoinen 2015], but "our approach needs to be more reliable". They added artist-authored convex GI volumes (CSG of six-plane groups, add, subtract and override), culled per tile and attenuated per pixel, plus volume smoothing for seams. Result: "less than 2ms for reflections and GI" (Black Ops 3); the con is set-up time.
  - Silvennoinen, Lehtinen. "Real-time Global Illumination by Precomputed Local Reconstruction from Sparse Radiance Probes". ACM TOG 36(6) Art. 230, SIGGRAPH Asia 2017. DOI 10.1145/3130800.3130852. Status: verified (fetched: abstract on the Aalto research portal; the ACM PDF returned 403). Licence/code: paper.
    Gives: mutual visibility baked into a local reconstruction filter. Each receiver depends on a small constant number of nearby probes. Mostly static geometry.
  - Stefanov. "Global Illumination in Tom Clancy's The Division". GDC 2016. http://mrakobes.com/Nikolay.Stefanov.GDC.2016.pdf. Status: verified (fetched: slide text). An interior volume chosen by stencil, with clamped coordinates, "prevents light bleeding through walls".
  - GI-1.0 §2.2.2, kajiya, and Lumen's SDF expand (above) are the hash-cache and SDF answers.
- **Alternatives**: Chebyshev plus bias is automatic but fails on thin walls below probe spacing. Authored volumes (Treyarch, Division) are reliable but cost artist time. Surface-bound caches (OSC, GIBS, Lumen cards) avoid most volume leaks.
- **Recommendation** (inference): make S20 explicit. Use DDGI 2019 visibility and the 2021 self-shadow bias, probe relocation and states as the default. Add an optional authored "interior volume" mask (Division, Treyarch) for building interiors in streamed cells. W20.0 adds a thin-wall leak test scene to the FLIP set.

### Per-cell GI persistence in streamed open worlds { #per-cell-gi-persistence }

- **Open item**: QSG.10; conflict 2.
- **Sources**:
  - Gilabert, Stefanov. "Deferred Radiance Transfer Volumes: Global Illumination in Far Cry 3". GDC 2012. https://media.gdcvault.com/gdc2012/slides/Programming%20Track/Stefanov_Nikolay_DeferredRadianceTransfer.pdf. Status: verified (fetched: slide notes).
    Gives:
    - Baked radiance transfer per probe, 152 bytes each. Sectors are 64×64 m with about 70 probes, under 15 KB per sector, plus 210 KB per sector for dynamic lights on PC.
    - At most 51 sectors are loaded: about 760 KB on consoles and 11.5 MB on PC.
    - Relighting runs on CPU (SPU) into camera-following 96×96×16 volume maps that update by wrapping slices.
  - Stefanov. "Global Illumination in Tom Clancy's The Division". GDC 2016. URL above. Status: verified (fetched: slide text).
    Gives:
    - Probes sit in a 2D sector grid of 64 m cells with at most 1000 probes, usually 200 to 300, "streamed in and out as the player moves".
    - Each probe stores its visible surfels, shared per sector through a two-level hash grid. Manhattan: 3,932 sectors, 1,156,021 probes, 1.07 GB on disk.
    - Two sectors are relit per frame on the GPU (0.95 ms on Xbox One, not async). A 100×50×100 m irradiance volume around the camera feeds shading, and a 2D "sector probe" texture covers the far field.
  - Garcia, Lindqvist, Brinck. "'Hustle by Day, Risk it all at Night': The Lighting of Need for Speed Heat in Frostbite". SIGGRAPH 2020 Talks. https://history.siggraph.org/wp-content/uploads/2022/08/2020-Talk-Garcia_Hustle-by-Day-Risk-it-all-at-Night.pdf. Status: verified (fetched: full text).
    Gives:
    - The world is split into 0.5 km voxel cells, each with a streamable irradiance tree baked by Flux.
    - Probes are SH L1 in 128 bits (LogLuv) or 129 bits (DSC).
    - The tree level to stream is chosen by camera location and speed (cars exceed 400 km/h). Pieces decompress into a GPU volume atlas, with virtual probes for smooth interpolation across levels.
  - DDGI 2021 §7.3 (camera-tracking window), GI-1.0 and SHaRC (LRU hash caches) and kajiya (camera clipmaps) keep no per-cell state. Status: verified (above).
- **Alternatives**: no shipped title found that saves a runtime-computed GI cache per cell and reloads it. Every per-cell payload found is baked (transfer or irradiance) and relit or blended at runtime.
- **Recommendation** (inference): keep the QSG.10 default (warm start from a camera-centred cache). Define the optional per-cell payload as baked data in the Far Cry 3 and Division pattern: sky visibility plus transfer to surfel bricks, relit at runtime so day-night still works. Budget it against their figures (15 KB to about 270 KB per 64 m sector; 1.07 GB for Manhattan). Rewrite S20's done-when to read "a streamed cell's baked GI payload loads and relights", not "carries its probe data across unload". This resolves conflict 2 toward the default.

### GI for transparents and fog { #gi-transparents-fog }

- **Open item**: gap 3 ("No GI path for transparents and fog").
- **Sources**:
  - Lumen 2022 (above), "Translucency and Fog GI" section. Status: verified (fetched).
    Gives:
    - The "Volumetric Final Gather" covers the frustum with a froxel probe grid. It traces 3×3 or 4×4 octahedral probes and skips invisible ones by HZB test.
    - It filters spatially, accumulates temporally, pre-integrates to SH2 irradiance, and the forward translucency or fog pass interpolates the result.
    - Distant light comes from a separate translucency world radiance cache with 16×16 directions and "16 world rays : 1 froxel ray", overlapped with the opaque cache so it is "almost free".
    - The budget is about 1/8 of the opaque final gather.
  - The Division (above): average probe irradiance is stored in a dedicated volume map and sampled while raymarching volumetric lighting. Status: verified.
  - DDGI 2021 §1: the irradiance query works "for locations anywhere in space", so froxels and transparent pixels can sample probes directly. Status: verified.
  - Brixelizer GI: a world irradiance cache as SH2 per SDF brick, sampleable from any point. Status: verified (doc).
- **Alternatives**: if the opaque path stays DDGI, fog and transparents sample the same probes (Division, DDGI), at no extra tracing. If it becomes screen probes, surfels or OSC, a Lumen-style froxel gather plus a world radiance cache is needed.
- **Recommendation** (inference): W20.1 states that fog and transparents sample the world-space probe layer per froxel, and per pixel in the forward pass, as materials-post already assumes. Plan a Lumen-style froxel gather only if W20.0 drops volume probes. This closes gap 3 for the probe path.

## Atmosphere, surfaces and terrain

Fetched 2026-11-23. PDFs were downloaded and read with pdftotext; numbers below come from that text, with locators.

### Sky and atmosphere { #sky-atmosphere }

- **Open item**: S21 research summary "all unverified; the Hillaire 2020 PDF exceeded the fetch limit"; W21.0 "read Hillaire 2020 in full"; production-talks gap 4 (earth shadow and the terrain shadow term for volumetrics).
- **Sources**:
  - Hillaire, S. "A Scalable and Production Ready Sky and Atmosphere Rendering Technique". Computer Graphics Forum 39(4), EGSR 2020, pp. 13-22. https://doi.org/10.1111/cgf.14050 (author copy https://sebh.github.io/publications/egsr2020.pdf). Status: verified (fetched: full author PDF, Sections 5.3 to 7, Table 2). Licence/code: https://github.com/sebh/UnrealEngineSkyAtmosphere, MIT (LICENSE file via GitHub API), D3D11 demo with the Bruneton 2017 code and a path-traced reference.
    Gives: Table 2 LUT set on a GTX 1080: transmittance 256×64 (40 steps, 0.01 ms), sky-view 200×100 (30 steps, 0.05 ms), aerial perspective 32³ (30 steps, 0.04 ms), multi-scattering 32² (20 steps, 0.07 ms); total 0.31 ms at 1280×720 (Section 7). The aerial-perspective volume is 32×32 over the screen with 32 slices "over a depth range of 32 kilometers" (Section 5.4), which matches the Q21.1 32 km horizon. The sky-view LUT is rebuilt per frame for the current sun, and the march includes a planet-visibility term ("Vis being shadowing from the planet", Section 4), so earth shadow at sunset is kept, unlike Elek's 3D LUT (Section 2). Mountain shadows on the atmosphere need the per-pixel ray-march mode with cascaded shadow maps: 32 samples, 1.0 ms (Section 7, Fig. 14). Limit: isotropic scattering assumed after the second bounce; error grows with dense atmospheres (Fig. 12).
  - Hillaire, S. "Physically Based Sky, Atmosphere and Cloud Rendering in Frostbite". SIGGRAPH 2016 course: Physically Based Shading in Theory and Practice (course notes). https://media.contentapi.ea.com/content/dam/eacom/frostbite/files/s2016-pbs-frostbite-sky-clouds-new.pdf. Status: verified (fetched: full notes PDF). Licence/code: notes only; HLSL appendix.
    Gives: the predecessor that drops earth shadow on purpose: "we cannot represent the shadow of the earth in the scattering look-up table" (Section 4, assumptions list); a parameter change costs up to 3.5 ms of LUT update. Use it as the reason the plan follows the 2020 paper, not the 2016 one.
  - Bruneton, E. and Neyret, F. "Precomputed Atmospheric Scattering". CGF 27(4), EGSR 2008. Status: listed (not fetched: covered as the comparison baseline inside the fetched Hillaire 2020 paper and repo). Licence/code: Bruneton's 2017 reference is in the MIT repo above "copied with permission" (repo README); check its own header before reuse.
- **Alternatives**: Bruneton 4D LUT wins only when atmosphere parameters never change at runtime and exact earth shadow in the LUT matters (space or flight views); Hillaire 2020 itself switches to plain ray marching for space views (0.5 ms total, Section 7).
- **Recommendation** (inference): keep Hillaire 2020 as the S21 base and mark it verified. Port the MIT demo's `RenderSkyRayMarching.hlsl` LUT builders as the W21.2 reference and the path tracer as the LUT golden. Earth shadow is covered by the default mode; mountain shadow on the atmosphere is a quality tier using the shadow-map ray march. This closes "research still owed: read Hillaire 2020" and gap 4 for the atmosphere part; the terrain shadow term for froxel fog stays with W21.3.

### Volumetric clouds { #volumetric-clouds }

- **Open item**: W21.0 cloud technique spike (Horizon raymarch versus voxel-authored Nubis3); Q21.2; "uncited predecessors both decks rely on: Schneider 2017 (Nubis), Hillaire 2016"; budget gap 2.
- **Sources**:
  - Schneider, A. (with N. Vos). "The Real-time Volumetric Cloudscapes of Horizon: Zero Dawn". SIGGRAPH 2015 Advances in Real-Time Rendering. https://advances.realtimerendering.com/s2015/index.html (PDF linked there). Status: verified (fetched: 5 MB PDF with speaker notes). Licence/code: none.
    Gives: 128³ 4-channel Perlin-Worley base noise, 32³ Worley detail, 128² curl noise; weather map drives coverage, type and precipitation; Beer, Henyey-Greenstein and "powder" lighting; 64 to 128 view samples, 6 cone light samples. The full trace cost "around 20 milliseconds"; a quarter-res buffer updating 1 of 16 pixels per 4×4 block with reprojection made it "10x faster or more" (notes, near the end). Shipped target about 2 ms (notes, intro).
  - Schneider, A. "Nubis^3: Methods (and madness) to model and render immersive real-time voxel-based clouds". SIGGRAPH 2023 Advances. https://advances.realtimerendering.com/s2023/index.html (PDF "Nubis Cubed (Advances 2023).pdf"). Status: verified (fetched: 49 MB PDF text). Licence/code: Nubis Voxel Cloud Pack (NVDF, noise generator) announced by the author; licence not checked.
    Gives: authored voxel clouds over a 4 km area, 128³ 4-channel texture at 2 bytes per texel is 4.19 MB; compressed SDF ray marcher "Cost: 2.2 to 4 Milliseconds"; 4 ms at 960×540 for 30 Hz and 2.1 ms with near clouds at 480×270 for 40 and 60 Hz; a light volume "Amortized Cost: 0.1 to 0.2ms every 8 frames, Reduces render time by 40%". Dense grid sampling was "30+ms" before the up-rez scheme (10 ms at 960×540).
  - Schneider, A. "Nubis, Evolved". SIGGRAPH 2022 Advances. https://advances.realtimerendering.com/s2022/SIGGRAPH2022-Advances-NubisEvolved-NoVideos.pdf. Status: verified (fetched: PDF text; reprojection shader and PS4 versus PS5 scaling table present). Gives the procedural path's console scaling.
  - Hillaire 2016 PBS notes (above). Status: verified. Gives: clouds in one slab, single pass with temporal scattering integration; multi-scattering by Wrenninge et al. octaves ("very simple multi-scattering approximation proposed by Wrenninge et al. [WKL13]", Section 5.5); Xbox One cost 0.91 ms at 720p main view, 1.60 ms at 1080p (Table 4); cloud shadow map also feeds GI (Enlighten).
  - Wrenninge, M., Kulla, C., Lundqvist, V. "Oz: The Great and Volumetric". SIGGRAPH 2013 Talks. Status: listed (not fetched: known only through the Frostbite 2016 citation).
  - Schneider 2017 "Nubis: Authoring Real-Time Volumetric Cloudscapes with the Decima Engine" (Advances 2017) and Högfeldt 2016 (Frostbite clouds thesis): listed (not fetched: time budget; 2015, 2022 and 2023 decks bracket the 2017 one).
- **Alternatives**: procedural Horizon-style (2015 to 2022) wins for a cheap, weather-driven sky over large maps; voxel Nubis3 wins where players fly through clouds and art direction of specific shapes matters, at 2 to 4 ms; Frostbite single-slab with Wrenninge octaves is the cheapest multiple-scattering model and fits the plan's GI link (cloud shadow map into GI, gap 3).
- **Recommendation** (inference): W21.0 compares Horizon 2015/2022 procedural against Nubis3 voxel with the published numbers as the bar. Adopt Wrenninge octave multi-scattering and a projected cloud shadow map that S20 GI also samples (closes production-talks gap 3 on the cloud side). Record a per-pass budget from these: clouds 1 to 2 ms quarter-res is a shipped figure (Horizon, Frostbite), and gives W21.0 a number for gap 2. Q21.2 default stands.

### Froxel fog range and stability { #froxel-range }

- **Open item**: Conflict 6 (Q21.1 2 km froxel far plane against RDR2 160 m); production-talks gap 1 (nothing hands distant fog to a raymarch).
- **Sources**:
  - Wronski, B. "Volumetric Fog: Unified Compute Shader-Based Solution to Atmospheric Scattering". SIGGRAPH 2014 Advances. https://advances.realtimerendering.com/s2014/wronski/bwronski_volumetric_fog_siggraph2014.pdf. Status: listed (fetched but unreadable: the PDF is slide images, no extractable text). Origin of the froxel method; no numbers claimed here.
  - Hillaire, S. "Towards Unified and Physically-Based Volumetric Lighting in Frostbite". SIGGRAPH 2015 Advances. https://advances.realtimerendering.com/s2015/index.html. Status: listed (not fetched: only a 158 MB PPTX is published).
  - Epic Games. "Volumetric Fog" (Unreal Engine documentation). https://dev.epicgames.com/documentation/en-us/unreal-engine/volumetric-fog-in-unreal-engine. Status: verified (fetched: doc page). Gives: froxels are computed only over a "View Distance"; a larger distance "will result in under-sampling that can cause artifacts"; inside that range volumetric fog "replaces Fog Inscattering Color", beyond it the analytic exponential height fog remains; heavy temporal reprojection with per-frame sub-voxel jitter leaves "lighting trails" on fast lights. No default distance stated on the page.
  - Hillaire 2020 (above), Section 5.4: aerial perspective is a separate 32×32×32 froxel volume over 32 km, applied as a post pass on opaques and per vertex on transparents. Status: verified.
  - RDR2 (already in the repo, rdr2-atmosphere anchor): 160 m froxels plus half-res raymarch beyond.
- **Alternatives**: (a) one long froxel volume to 2 km: simple, one shared volume, but slice depth grows and the docs above warn of under-sampling and artifacts. (b) short froxel volume (100 to 200 m) for local lights, shadows and particles, plus a coarse 32 km aerial-perspective volume (Hillaire 2020) for distance: cheapest, used by UE. (c) short froxels plus a low-res raymarch beyond (RDR2): needed only when distant fog must show volumetric shadows and height variation the analytic path cannot.
- **Recommendation** (inference): resolve conflict 6 for the short range. Change the Q21.1 default to "froxel far plane about 150 to 200 m; beyond it the Hillaire 2020 aerial-perspective volume (32 slices to 32 km) plus analytic height fog; a low-res raymarch beyond the froxels is the high tier". Make the froxel contract state the handoff distance and require the two terms to match at the seam. W21.0 still measures; the 2 km value has no shipped source behind it.

### Decals { #decals }

- **Open item**: QSG.23 (G-buffer decals blending against the surface below, with a height channel); production-talks gap 5.
- **Sources**:
  - Sousa, T. and Geffroy, J. "The devil is in the details: idTech 666". SIGGRAPH 2016 Advances. https://advances.realtimerendering.com/s2016/index.html (Siggraph2016_idTech6.pdf). Status: verified, partly (fetched: 15 MB PDF; slides are mostly images, the extractable text shows a decal atlas sampled with `tex2Dgrad(decalsAtlas, ...)` and the shading loop "for each decal in cell { early out fragment check; Read textures; Blend results }" before "for each light in cell"). Licence/code: none.
    Gives: decals live in the same clustered (froxel) list as lights and are blended into the material inputs before lighting. Fits a visibility-buffer or thin-G-buffer resolve, since the resolve pass already walks the cluster light list (QSG.7).
  - Persson, E. "Volume Decals". GPU Pro 2, 2011. Status: listed (not fetched: book chapter). The box-projected deferred decal reference.
  - TLOU2 tech art talk (already in repo, tlou2-tech-art anchor): owner's existing source for decals and blend layers.
- **Alternatives**: deferred box decals writing the G-buffer (Persson; simple, but needs a G-buffer with blendable channels and breaks with the thin G-buffer of Q15.2); clustered decals read in the material resolve (DOOM; no extra G-buffer, works with a visibility buffer, costs per-pixel loop work and an atlas); mesh decals baked onto geometry (cheapest at runtime, static only).
- **Recommendation** (inference): change the QSG.23 default wording from "G-buffer decals" to "clustered decals in the material resolve, sharing the QSG.7 froxel list, with an atlas"; keep the height channel as a parallax or blend weight. Reason: the plan's visibility buffer and thin G-buffer favour the DOOM model. W16.1 confirms.

### Material blend layers { #blend-layers }

- **Open item**: QSG.22 (surface blend layers with inheritance from a material library, separate from the Q16.1 lobe set).
- **Sources**:
  - Barré-Brisebois, C. "Deformable Snow Rendering in Batman: Arkham Origins". GDC 2014. https://colinbarrebrisebois.com/wp-content/uploads/2022/06/gdc2014-deformable_snow_rendering.pdf. Status: verified (fetched: PDF). Gives a concrete two-layer blend rule: lerp diffuse and specular, blend normals with Reoriented Normal Mapping (Barré-Brisebois and Hill 2012), "Normals are not colors". Useful as the normal-blend rule for any layer stack.
  - Epic Games. "Material Layers" (Unreal Engine documentation). https://dev.epicgames.com/documentation/en-us/unreal-engine/material-layers-in-unreal-engine. Status: listed (fetched but empty: page body is rendered by script).
  - Brinck, W. and Maximov, A. "The Technical Art of Uncharted 4". SIGGRAPH 2016 Talks / GDC. Status: listed (not fetched: no stable author PDF found in the time budget).
- **Alternatives**: graph-level layer stacks compiled into one shader per material (UE material layers; flexible, shader permutations grow); a fixed small number of layers with per-vertex or mask blend weights (Naughty Dog style per the owner's TLOU2 source; cheap, predictable); runtime layered BSDF (OpenPBR-style) is a lobe model, not a blend-layer system, and stays with Q16.1.
- **Recommendation** (inference): QSG.22 default stands. Add one rule to W16.1: layers blend material inputs (albedo, roughness, metal, height) before lobe evaluation and blend normals with RNM, never a lerp. A source with numbers on layer count cost is still owed.

### Terrain hydrology: rivers, drainage and erosion tiling { #terrain-hydrology }

- **Open item**: QSG.19 (river networks); terrain gaps 1 and 2 (no river model, drainage not a requirement); conflict 7 (erosion tiling); "uncited predecessors: Peytavie et al. 2019".
- **Sources**:
  - Barnes, R., Lehman, C., Mulla, D. "Priority-Flood: An Optimal Depression-Filling and Watershed-Labeling Algorithm for Digital Elevation Models". Computers & Geosciences 62, 2014, pp. 117-127. https://doi.org/10.1016/j.cageo.2013.04.024 (arXiv 1511.04463). Status: verified (fetched: arXiv PDF). Licence/code: reference code in paper; RichDEM is GPL-3.0 (LICENSE via GitHub API), so reimplement from the 20-line pseudocode rather than link it (Q48.1).
    Gives: O(n) for integer and O(n log n) for float heights; output has "no depressions or digital dams: every cell is guaranteed to drain" (abstract). Priority-Flood+ (Algorithm 3, Section 7.1) raises filled cells by `NextAfter` so filled lakes are not flat and flow directions stay defined.
  - Barnes, R. "Parallel Priority-Flood Depression Filling For Trillion Cell Digital Elevation Models On Desktops Or Clusters". Computers & Geosciences 96, 2016, pp. 56-68. https://doi.org/10.1016/j.cageo.2016.07.001 (arXiv 1606.06204). Status: verified (fetched: arXiv PDF). Licence/code: https://github.com/r-barnes/Barnes2016-ParallelPriorityFlood has no LICENSE file at the root (API listing); treat as unlicensed, reimplement.
    Gives: tiles are solved independently; each sends its edge elevations and labels plus a local spillover graph; a global spillover graph is solved and fed back, a fixed number of communication events per tile (Sections 3.2 and 3.3, Figs. 4 to 6). Correctness tests check that the tiled result matches a whole-DEM Priority-Flood for many tile sizes (Section 6.7). This is exactly the tool for conflict 7.
  - Peytavie, A., Dupont, T., Guérin, E., Cortial, Y., Benes, B., Gain, J., Galin, E. "Procedural Riverscapes". CGF 38(7), Pacific Graphics 2019, pp. 35-46. https://doi.org/10.1111/cgf.13814 (HAL https://hal.science/hal-02281637). Status: verified (fetched: HAL PDF). Licence/code: none found.
    Gives: river graph from a bare heightfield or DEM: drainage area per cell (Freeman 1991), river cells above a threshold, graph built from them, Rosgen classification drives cross-section and trajectory (Sections 3 and 4). It pit-fills first with Barnes 2014 "to prevent disconnected river graphs" (Section 4). River and water construction trees build in about 15 ms for the small examples (Table 1).
  - Génevaux, J.-D., Galin, E., Guérin, E., Peytavie, A., Benes, B. "Terrain Generation Using Procedural Models Based on Hydrology". ACM TOG 32(4), SIGGRAPH 2013, Article 143. https://doi.org/10.1145/2461912.2461996 (HAL https://hal.science/hal-01339224). Status: verified (fetched: HAL PDF, abstract and Sections 1 to 3). Gives the inverse order: grow a river graph from a contour and sketches first, then build terrain from Voronoi cells of its nodes; drainage is correct by construction.
  - Cordonnier, G. et al. "Large Scale Terrain Generation from Tectonic Uplift and Fluvial Erosion". CGF (Eurographics) 2016. Status: listed (not fetched: the plan already cites its successors in research-siggraph-2019-2023).
- **Alternatives**: Génevaux 2013 (rivers first, terrain follows) wins if the owner wants authored river layouts and accepts a less simulated look; Peytavie 2019 (terrain first, rivers derived) fits the plan's erosion-bake order; stream-power uplift (Cordonnier 2016) gives drainage as a by-product but at coarse cells (gap 3).
- **Recommendation** (inference): make drainage a hard output of the erosion bake: run Priority-Flood+ after erosion and after amplification, then compute drainage area; seed `RiverNetwork` (QSG.19) from cells above a drainage threshold as in Peytavie 2019. This closes terrain gaps 1 and 2 as requirements. For conflict 7, keep the whole-terrain pass up to 8192² as the default, but tiled Priority-Flood (Barnes 2016) makes the drainage step tile-safe if the bake ever exceeds one pass; it fixes drainage only, not erosion seams.

### Real-world DEM import { #dem-import }

- **Open item**: QSG.21 (DEM import; default "No for the first release"); terrain gap 5.
- **Sources**:
  - GDAL/OGR LICENSE.TXT. https://github.com/OSGeo/gdal/blob/master/LICENSE.TXT. Status: verified (fetched: raw LICENSE.TXT). Licence: "In general GDAL/OGR is licensed under an MIT style license"; the same file lists per-file third-party notices (for example `port/cpl_float.cpp`, ILM), so a build must carry those too. Passes Q48.1.
  - ESA / Copernicus. "Licence for the use of the Copernicus WorldDEM-30" (COP-DEM-GLO-30-F). https://docs.sentinel-hub.com/api/latest/static/files/data/dem/resources/license/License-COPDEM-30.pdf. Status: verified (fetched: licence PDF). Article 4 grants reproduction, distribution, and "adaptation, modification and combination with other data"; Article 6 requires the attribution "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" and a no-liability notice for redistributors. The PDF does not use the word "commercial"; the free-of-charge worldwide grant has no non-commercial clause in the fetched text.
  - SRTM (NASA/USGS). Status: listed (not fetched: licence page not read; commonly stated public domain, unverified here).
- **Alternatives**: Copernicus GLO-30 (30 m, global, attribution and notice duties); SRTM (30 m, older, likely public domain); national LiDAR DEMs (1 m class, licences vary by country).
- **Recommendation** (inference): QSG.21 default can stay "No for first release", but the blocker is not licensing: GDAL (MIT-style) and Copernicus GLO-30 both pass Q48.1 for editor-side import. If adopted later, import goes through the same Priority-Flood plus amplification chain, since a 30 m DEM is coarser than the 1 m tiles (gap 3), and the attribution string must ship in credits.

### Snow and footprint deformation { #snow-deformation }

- **Open item**: production-talks gap 7 (cosmetic deformation: footprints, tracks, snow).
- **Sources**:
  - Barré-Brisebois, C. "Deformable Snow Rendering in Batman: Arkham Origins". GDC 2014. https://colinbarrebrisebois.com/wp-content/uploads/2022/06/gdc2014-deformable_snow_rendering.pdf. Status: verified (fetched: PDF text). Gives: per snow surface, render actors from below with an "ankle-high orthogonal frustum" into a mask, blur and accumulate into a heightmap (ping-pong), optionally subtract a little each frame so snow refills; heightmap resolution `Min(512, k × surface size)`; only 2 surfaces updated per frame with distance priority; memory reused from unstreamed surfaces. Cost: "Heightmaps update < 1.0ms GPU on PS3/360", 2 MB on consoles, 2 to 4 MB on PC. Shading blends untouched and flattened materials with relief mapping; DX11 tessellation adds macro displacement.
  - Michels, A. K. and Sikachev, P. "Deferred Snow Deformation in Rise of the Tomb Raider". GPU Pro 7, 2016. Status: listed (not fetched: book chapter).
  - GTC 2014 extended version, same author: https://colinbarrebrisebois.com/wp-content/uploads/2022/06/s4614-dx11-rendering-gameworks-batman-arkham-origins.pdf. Status: listed (not fetched).
- **Alternatives**: per-surface heightmaps (Arkham; cheap, bounded per surface); a camera-centred sliding deformation clipmap over terrain (Rise of the Tomb Raider per its title; suits open terrain, not fetched); authoritative S28 brush ops (craters, digging) for anything gameplay must see, under the Q33.1 rule.
- **Recommendation** (inference): add a cosmetic, client-only deformation layer to S27/S28: a camera-centred heightmap stamped by actors from below, decaying over time, read by terrain displacement and the snow, sand and mud material blend. It never enters the replicated op log. Spike cost against the Arkham < 1 ms figure.

## Still open

What no agent could find or read reliably.

**BRDF and material model**

- Toksvig 2005, LEAN 2010, LEADR 2013 and Kaplanyan et al. 2016 were not fetched; only their bibliographic entries were seen. A cook-time prefilter spike needs one of them read.
- EON real-time cost and its GLSL code licence: only the arXiv landing page was read.
- Lagarde and Golubev 2018 (HDRP) and Chan 2018 (Call of Duty WWII) not fetched.
- Burley 2012 and Karis 2013 not re-fetched (canonical, not load-bearing here).
- Autodesk Standard Surface and Dassault Enterprise PBR specs not fetched; MaterialX only its LICENSE.
- OpenPBR licence ambiguity: spec page prints none, repo LICENSE is Apache-2.0, README badge text says CC BY-SA 4.0.
- XeGTAO's MIT licence is from a search snippet, not its LICENSE file.
- Golubev's 1.16 ms covers convolution plus buffer merge on PS4 with 21 samples; no desktop figure.

**Lights, units and culling**

- Harada 2012 Forward+ and Geffroy 2020 Doom Eternal binning: not fetched.
- Persson and Olsson 2015 course notes, Conty Estevez and Kulla 2018 paper text: not fetched (size limit or search-only).
- LTC 2016, Heitz 2018 and ReSTIR full PDFs: only project pages read; no timings for LTC.
- Textured LTC lights (Heitz and Hill 2017): not found on the code page.
- GPU-driven light assignment specific to a visibility-buffer renderer: no primary source found; the recommendation is inference.
- Half-float precision with physical units (pre-exposure): not covered by the fetched sources.
- ReSTIR GI or world-space reservoirs at GI hit points: not verified.

**Micropolygon and virtualised geometry**

- No Epic engineering talk with slides on Nanite tessellation (2024) or Nanite Foliage (2025-2026) found; only docs and an artist talk at Unreal Fest 2024. SIGGRAPH 2025 Advances has no Nanite talk.
- Brucks' octahedral impostor post body could not be fetched (page renders empty, archive.org blocked).
- Per-vendor coverage of `VK_EXT_shader_image_atomic_int64` on the baseline RTX 4070 and on RDNA2+ Windows drivers: not fetched from gpuinfo.
- A cross-vendor Vulkan cluster acceleration structure extension: reported via search, not found in the registry.
- D3D12 work graphs tier and hardware requirements: beyond the fetched part of the spec. Vulkan `VK_AMDX_shader_enqueue` status not checked.
- Schütz 2022 venue; Kenzel 2018 and Sorensen 2016 full text; Schied and Dachsbacher 2015 full text; Wihlidal GDC 2016 (Frostbite PDF link returned 243 bytes), so its vertex-quantisation content is unverified.
- Bevy virtual geometry and Jad Khoury's meshlet DAG write-ups: not reviewed (secondary at best).
- CuRast code licence (no LICENSE at the repo root path tried); cudaraster licence.
- GKlib's bundled third-party files: per-file licences not checked.

**Global illumination**

- No peer-reviewed 3D radiance cascades paper exists that I could find. Split RC is an arXiv preprint (v2, October 2026). Path of Exile 2 use rests on that paper's own statement.
- Silvennoinen and Lehtinen 2017: abstract only. The ACM PDF returned 403, and no open copy was found.
- ReSTIR PT (GRIS): publication page abstract only; the PDF link did not resolve.
- Lumen 2022 PS5 tables for "Lumen in the Land of Nanite" (HWRT against global SDF) and Lyra are garbled in the extraction. Only the High and Epic totals (2.77 and 4.63 ms) were read cleanly.
- No Remedy (Control, Alan Wake 2) GI talk with published slides was found. Frostbite GDC 2018 and Ghost of Tsushima (Advances 2021, Patry) are listed, not read. No Horizon, Spider-Man or Assassin's Creed per-cell GI source was found.
- NRC portability to Vulkan without vendor MLP libraries is not checked.
- Memory per km² for any world-space GI cache in a 10 km² world: no source reports it. Only the per-sector figures from Far Cry 3 and The Division exist.

**Atmosphere, surfaces and terrain**

- Wronski 2014 and Hillaire 2015 froxel talks: no readable text (image-only PDF, 158 MB PPTX). No froxel resolution or far-plane numbers from either were read.
- A source on decals inside a visibility-buffer renderer (beyond DOOM's clustered forward), and Persson's Volume Decals chapter: not fetched.
- Layer-count cost numbers for material blend layers; UE Material Layers page and Uncharted 4 tech art talk could not be read.
- Rise of the Tomb Raider snow (GPU Pro 7), Wrenninge 2013, Schneider 2017, Högfeldt 2016, Cordonnier 2016, Bruneton 2008: listed only.
- SRTM licence page not read. Nubis Voxel Cloud Pack licence not checked.
- Licence of Bruneton's 2017 code inside the MIT sky repo: not checked file by file.
