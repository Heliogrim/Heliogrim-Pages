# Work: Materials v2, Transparency, Post-Processing

**Systems** S16, S22, S23 · **Issues** [#96](https://github.com/Heliogrim/Heliogrim-Engine/issues/96), [#102](https://github.com/Heliogrim/Heliogrim-Engine/issues/102), [#103](https://github.com/Heliogrim/Heliogrim-Engine/issues/103) · **Track** B · **Milestone** M2 to M3
**Status**: <span class="hg-status summary">plan</span>. Work breakdown for [Materials, transparency and post](index.md).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).

## Cross-reference

| Existing input | What it already settles | Still open or in tension |
|---|---|---|
| Requirement back-propagation brainstorm (session notes) | Materials export requirements; the graph enables passes from the union | Not written on the site; W16.1 records it |
| `Engine.Graphics.Material` (`EffectUsagePattern` was removed by W16.9) | Instance inputs have a [parameter block layout](../../systems/materials/index.md#parameter-block) | Nothing writes the block yet (W16.2) |
| [Visual scripting work](../visual-scripting-hmr/work.md) | Material graphs compile to ASL through S47's compiler | Until then materials are ASL plus parameter sets |
| [GPU-driven work](../render-graph-gpu-driven/work.md) Q15.2 | Deferred versus forward-from-VB decides the shading entry point | Blocks W16.1 and W22.1 |

## Architecture

- **Bundles**: `Engine.Graphics.Material` extended (layer model, requirements, parameter blocks). New `Engine.Graphics.Transparency` (OIT targets, composite, refraction copy) and `Engine.Graphics.Post` (chain fragments, LUTs, exposure, output transform). All shaders in ASL under `assets/shader/material/*`, `transparency/*`, `post/*`.
- **Provides**: material model and parameter blocks mapped to the GPU material table; `Requirements` per prototype; OIT and refraction passes; a post chain with jitter and motion vectors from the first version.
- **Consumes**: visibility resolve (S15), pipeline cache (S13), froxel volume (S21), probes (S20), swapchain colour-space query (`Engine.Driver.Vulkan`).

## Code design

| Type | Contract |
|---|---|
| `MaterialModel` | Base layer (metal-roughness, specular control), optional `Clearcoat`, `Sheen`, `Subsurface`, `Emissive { colour, nits }`, `TransparencyClass { Opaque, Masked, Blend, Oit }`, `Displacement`. Layers compose at ASL compile time through `@when` features; specialised variants have no runtime branches. |
| `ParameterBlock` | Typed, per update frequency (`PerMaterial`, `PerInstance`); names are the engine's own (Q16.2); mapped to `MaterialEntry.paramOffset` in the GPU table. |
| `Requirements` | Bit set exported per `MaterialEffect`: `{ Lights, ShadowMaps, GiProbes, RefractionBuffer, EmissiveList, Froxel }`; `MaterialPrototype::requirements()` is the union; `GraphBuilder` reads the scene-wide union to enable passes. |
| `EmissiveSurfaceList` | Built by the host, off-screen emitters included ([design, 7](material-v2-design.md#7-requirements)); consumed by S20 probe updates. |
| `OitPass` | Weighted blended first (accumulation and revealage targets plus composite); `MomentOit` as the upgrade behind the same interface. |
| `RefractionPass` | Sorted forward pass sampling a copy of the opaque colour buffer; writes transparent motion vectors. |
| `PostChain` | Ordered fragments: `Exposure (histogram)`, `Bloom`, `DepthOfField`, `MotionBlur`, `Temporal (TAA or upscaler)`, `ToneMap`, `Grade (3D LUT, log space)`, `OutputTransform (sRGB, scRGB, HDR10)`, `UiComposite`. Each is a `PassDecl`; jitter and motion vectors exist from the first version. |
| `ToneMapOp` | `PbrNeutral`, `AgX`, `Aces` behind one effect interface; default from Q23.1. |

Placement: `Engine.Graphics.Material/{MaterialModel,ParameterBlock,Requirements}.hpp`, `Engine.Graphics.Transparency/`, `Engine.Graphics.Post/`. Tests: harness goldens against a path-traced reference for a layered material; glass, smoke and water scene under camera motion; SDR and HDR output goldens.

## Work chunks

### W16.1 Material system v2 design · design · done 2026-12-26 (accepted by the owner, page defaults for now; [design](material-v2-design.md))

- **Goal**: layer model with the open-stack seam (Q16.1), parameter blocks, requirement export and back-propagation, emissive list, importer mapping onto the engine's canonical parameters (Q16.2), geometry-effect variants, and the material merge and uber-shader analysis (Q15.2). Base-layer BRDF set from [Filament](../../sources/research-siggraph-2019-2023.md#filament) with a multiscatter LUT; white furnace golden per OpenPBR's list ([white furnace](../../sources/research-open-topics.md#brdf-white-furnace)); EON diffuse, Zeltner LTC sheen and Burley normalised-diffusion subsurface as candidates.
- **Output**: [material-v2-design.md](material-v2-design.md) (also records the back-propagation brainstorm); the W16.9 plan was kept in the engine checkout, the W16.2 plan follows once W15.3 has code.
- **Questions**: Q16.1, Q16.2.
- **Owner input (2026-12-25, OC32)**: Q16.1 stands, but the open stack is planned: design and implementation must not rule it out and must leave room for a later rollout. See [GPU-driven design 19.7](../render-graph-gpu-driven/gpu-driven-design.md).
- **Owner input (2026-11-24)**: shader code belongs to a `MaterialPrototype`, objects bind `MaterialInstance`s; node-editor materials state their needs through function nodes such as a lighting model node; similar prototypes may be unified when provable. See [materials](../render-graph-gpu-driven/rendering-composition-exploration.md#materials-proposal); follow-up questions Q16.3 to Q16.6 are [listed there](../render-graph-gpu-driven/rendering-composition-exploration.md#open-questions-for-the-owner).

### W16.2 Implement materials v2 · execute · after W16.1, W16.9, W15.3, W13.2

- **Scope (from W16.1, accepted 2026-12-26)**: see [the work split](material-v2-design.md#14-work-split-proposal). Assets and the compile path moved to W16.9 (2026-12-26); the other layers, subsurface, decals, value analysis, overrides and deformation are W16.3 to W16.8.
- **Done when**: a layered material with clearcoat and emissive renders in the harness and matches the reference within tolerance; pass enablement follows the requirement union.

### W16.3 Sheen, anisotropy and thin surfaces · execute · after W16.2

- **Status**: from [W16.1](material-v2-design.md#14-work-split-proposal), accepted 2026-12-26.
- **Done when**: each layer and each pair of layers passes the white furnace test and matches the reference images.

### W16.4 Subsurface scattering · execute · after W16.3

- **Status**: from W16.1. Separable blur (ruled 2026-12-26); Burley only after a legal check ([4.5](material-v2-design.md#45-subsurface)).
- **Done when**: skin and marble goldens pass, and the extra image exists only while a subsurface material is live.

### W16.5 Clustered decals in the resolve · execute · after W16.2, W15.24

- **Status**: from W16.1, accepted 2026-12-26.
- **Done when**: overlapping decals keep their order from frame to frame, and the cost per decal is measured.

### W16.6 Value analysis and prototype merging · execute · after W16.2

- **Status**: from W16.1. Starts with a measurement of general against specialised shaders and may end there.
- **Done when**: the measurement is recorded; if it shows a gain, folded and general shaders give the same picture.

### W16.7 Instance inheritance, runtime overrides, import mapping · execute · after W16.2

- **Status**: from W16.1, accepted 2026-12-26.
- **Done when**: a texture override on one of two objects that share slots changes only that object and compiles nothing; a glTF material imports as an instance of the standard prototype.

### W16.8 Material deformation · execute · after W16.2

- **Status**: from W16.1, accepted 2026-12-26.
- **Done when**: a wind-driven material has matching positions and motion vectors in the visibility pass and the resolve.

### W16.9 Material assets and compile path · execute · done 2026-12-27 (PR [#617](https://github.com/Heliogrim/Heliogrim-Engine/pull/617), on `master`)

- **Status**: split from W16.2 (owner, 2026-12-26), because it needs nothing from W15.3. Plan in the engine checkout: `docs/superpowers/plans/2026-12-26-material-assets-and-compile-path.md`.
- **Result**: stored prototypes and instances, the parameter block layout and the `surface` and `coverage` functions are on `master`. Nothing in production draws with them yet (W16.2). System page: [Materials](../../systems/materials/index.md).
- **Scope**: stored prototypes and instances (inputs, static sets, parent, overrides), the parameter block layout, `surface` and `coverage` compiled per prototype and static set, and the material in the pipeline cache identity. No change to a rendered picture.
- **Done when**: a prototype and an instance survive storing and loading; two static sets of one prototype give two shaders, and instances of the same set share one; `coverage` drops what opacity does not need.

### W22.1 Transparency design · design · after W16.1, W21.1 (froxel interface)

- **Goal**: OIT choice protocol (weighted blended first, measured), refraction path, fog and GI application, motion vectors.
- **Output**: `architecture/transparency-design.md`; plan.
- **Questions**: Q22.1.

### W22.2 Implement OIT and refraction · execute · after W22.1, W16.2

- **Done when**: glass, smoke and water render without sorting artefacts under camera motion.

### W23.1 Post chain design · design · in review (written 2026-12-03, waiting for owner acceptance; [design](post-processing-design.md), plan `docs/superpowers/plans/2026-12-03-post-chain.md`)

- **Goal**: fragments, exposure, LUT grading, output transform by swapchain capability, upscaler seam (FSR first), HDR swapchain on Windows.
- **Output**: `architecture/post-processing-design.md`; plan.
- **Questions**: Q23.1, Q23.2.
- **Result**: [post-processing design](post-processing-design.md) #103, in review. Post chain as render graph v2 blocks after the scene: Temporal (TAA, upscaler seam with FSR only per Q23.2), exposure, bloom, tone map with log-space LUT grade before the operator, output transform chosen by swapchain colour space; AgX game default and PBR Neutral for asset verification per Q23.1, ACES as an option; motion vectors from the forward pass; HDR query through SDL3, scRGB then HDR10; W23.2 plan in the engine checkout, W23.3 outlined. Owner calls 1 to 39 open.

### W23.2 Implement post chain v1 (exposure, bloom, TAA, tone map, grade, output) · execute · after W23.1, W14.2

- **Done when**: post goldens pass; SDR and HDR output verified on one display each.

### W23.3 Depth of field, motion blur, upscaler integration · execute · after W23.2

- **Done when**: FSR runs through the seam without pipeline changes; DoF and motion blur goldens pass.

## Decisions (2026-11-08)

| ID | Decision |
|---|---|
| Q23.2 | Plan the upscaler seam but do not focus on it: relying on an upscaler means something upstream went wrong. FSR is the only free option worth integrating; no other vendor SDK. |

## Decisions (2026-11-09)

| ID | Decision |
|---|---|
| Q16.2 | The engine defines its own canonical parameter set, derived from its layer model. Importers map glTF (and later other formats) onto it, and the editor curates the result; OpenPBR is the reference for parameter semantics and naming where the engine has no reason to differ. Neither external vocabulary is the engine's internal one. |
| Q22.1 | Moment-based OIT only if weighted blended fails the quality bar set in the design. |
| Q16.1 | Fixed layer set now; the open layer stack is a planned later feature, so the layer model and the material table keep a seam for it. |
| Q23.1 | AgX (filmic) as the game view default; Khronos PBR Neutral for asset verification. The asset preview can switch between the two. Changeable later. |

## Questions for the owner

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q16.1 | Fixed layer set (base, clearcoat, sheen, subsurface) or an open layer stack from the start (Substrate style)? | W16.1 | Fixed set; open stack is a later ASL feature |
| Q16.2 | Importer naming: glTF names as the canonical parameter names, OpenPBR names, or both with a mapping table? | W16.1 | glTF canonical, OpenPBR mapping table Superseded by the decision of 2026-11-09 above |
| Q22.1 | Is moment-based OIT a planned upgrade or only if weighted blended fails a stated quality bar? | W22.1 | Only on failure of the bar set in the design |
| Q23.1 | Default tone map: PBR Neutral or AgX? | W23.1 | PBR Neutral default, AgX and ACES options |
| Q23.2 | Vendor upscaler SDKs (DLSS, XeSS) acceptable as vendored integrations, or FSR only? | W23.1 | FSR only until a product asks |
| Q16.7 | Material graph scope (raised 2026-12-08 with Q16.6): does one surface graph cover deformation, displacement, surface closures and coverage properties, with skinning, cluster build, light loop, blending order and post outside it, and post, decal, volume, light function and UI as separate domains with fixed output nodes in the same editor? | W16.1, W47.1 | Yes to that split. **Accepted for now (owner, 2026-12-26)** |
| Q16.8 | Custom lighting models: own asset or part of the material graph? | W16.1, W47.1 | Both, one mechanism: a material function asset (graph compiled to an ASL module with an interface, usable as a node); an inline subgraph is an unsaved function, extract and inline convert. A model built from closures runs in the engine light loop (visibility buffer); a model that reads lights itself forces forward, detected by the analysis. **Accepted for now (owner, 2026-12-26)** |
| Q16.9 | Owner wants open, author-built lighting models (2026-12-08); decided Q16.1 says fixed layer set now, open stack later. Bring the open closure stack forward into W16.1? | W16.1, W15.5 | Owner call; if yes, W16.1 designs a closure budget per pixel for the thin G-buffer (adaptive closure storage or forward fallback above the budget). **Answered by OC32 (2026-12-25)**: fixed set now, room kept for the open stack |
| Q16.10 | Deformation and displacement tiers: derive from what the deformation function depends on? | W16.1, W18.1, W18.5 | Static: bake into the cluster DAG at cook. Bounded dynamic: evaluate in mesh shader or software raster, culling widened by a declared or derived bound. Detail-adding: runtime cluster tessellation, own design in S18. Large: compute pre-pass writing positions, bounds refit, BLAS refit. Every tier: a bound, evaluable for the previous frame (motion vectors), one function shared by depth, shadow, visibility and ray tracing. **Accepted for now (owner, 2026-12-26)** |
