# Material system v2 (W16.1)

**Status**: accepted by the owner 2026-12-26; the items marked **Default** are accepted for now. Revised before that after a builder check and two independent reviews. **Issue**: [#96](https://github.com/Heliogrim/Heliogrim-Engine/issues/96). **Row**: [W16.1](work.md).
**Builds on**: [GPU-driven design](../render-graph-gpu-driven/gpu-driven-design.md) (short: GD), [materials proposal](../render-graph-gpu-driven/rendering-composition-exploration.md#materials-proposal), [pipeline cache](../accel-lang/pipeline-cache-design.md), [pipeline kinds](../accel-lang/pipeline-kinds-design.md).

Markers: **Ruled** = owner decision. **Default** = a page's suggested default, accepted for now (owner, 2026-12-26). **Proposal** = this design's call, accepted with the design. (calc) = calculated, (estimate) = guess to be measured. Nothing in this design was measured on a GPU.

## 1. Intent

- A material looks right with several layers (clearcoat, sheen, subsurface, anisotropy) on the one render path, and costs only what the live materials use.
- An author builds a prototype freely. The compiler, not the author, decides path, stages and shader count.
- A thousand instances of one prototype are a thousand table rows, not a thousand shaders.

**Not goals**: the open layer stack (planned later, section 4.4 keeps the seam), transparency (W22.1), the node editor (W47.1), blending whole surfaces (section 11), tessellation (S18).

**It has failed if** changing an instance value causes a visible hitch, if a second material still shows the first one's textures, or if common materials end up in the forward pass.

## 2. What W15.3 needs

### 2.1 Material table (Proposal)

```cpp
struct MaterialSlot {        // 16 B, index space materialBase + section (W15.1, unchanged)
    u32 params;              // first 16 B unit of the parameter block in MaterialParams
    u32 classWord;           // class : 3 | layers : 5 | profile : 8 | masked : 1 | twoSided : 1 | reserved : 14
    u32 reserved[2];         // written 0; open stack, virtual textures
};
```

- It replaces the interim `{ classId, texture[3] }` record of W15.2 (PR #583). The table identity `MaterialSlots` stays.
- **Slots are shared.** A slot range belongs to a list of material instances, one per section, **and a deformation tier**, because the visibility bin of a slot depends on the tier (GD 18.9). Objects with the same list and tier use the same `materialBase`.
- `SlotShadeBin` and `SlotBins` stay separate tables with the same index (GD 18.9).
- **`MaterialParams`** is one `u32` buffer of blocks aligned to 16 B. A block starts with the 16 B summary of 2.6; the prototype's inputs follow, at offsets the compiler returns with the shader. All slots of one instance share its block.
- **`TextureRef`** is a `u32`: `TextureSlots` index 24 | sampler 8; `0xFFFFFFFF` means none. The kind of texture (2D, array, cube, 3D) is the declared type of the input. One ASL function resolves it, so a change to direct bindless indices touches one function.
- **`TextureSlots`** is the `u32` table of GD 11.1. A streamed texture that moves to a new bindless slot costs one write.
- Blocks, slot ranges, texture slots and profiles need a range allocator that frees through the retire queue. The one of the scene tables hands out instance ids only, and slots are sized per geometry there. *(Corrected 2026-12-26 after the code survey.)* W15.3 builds it (owner, 2026-12-26).

### 2.2 Classes and layers (Proposal)

The class byte in `gParams` is the low 8 bits of `classWord`.

| Class | Meaning | Lighting |
|---|---|---|
| 0 | background | skipped |
| 1 | forward | skipped |
| 2 | surface: base plus the flagged layers | yes |
| 3 | thin: surface with light passing through (leaves) | yes |
| 4 to 6 | free | |
| 7 | open stack, reserved (OC32) | later |

Layer flags, in this order: `coat`, `coatBaseNormal`, `sheen`, `subsurface`, `anisotropy`.

**The flags come from the prototype and its static set, never from instance values.** Each layer of a prototype is a static switch. So are the path, the need for `gLayer`, and the requirements of section 7. `coatBaseNormal` needs `coat`. The resolve may clear a flag in a pixel whose layer weight is 0; the fields are then packed without it. Clearing `coat` also clears `coatBaseNormal`, and `gNormalRough` then holds the base normal and roughness.

### 2.3 G-buffer bit budget (Proposal)

The owner allowed a wider G-buffer where the use case needs it (M3, M4).

| Target | Content | B |
|---|---|---|
| `gNormalRough` | normal, octahedral 10:10, and roughness 10; of the coat if there is one, else of the base; 2 bits spare | 4 |
| `gBase` | base colour with sRGB curve, ambient occlusion | 4 |
| `gParams` | metalness 8, reflectance 8, class byte 8, lighting profile 8 | 4 |
| `sceneVelocity` | motion | 4 |
| `gLayer` | layer fields 1 (RG) and 2 (BA) | 4, optional |
| `gLayer2` | layer fields 3 (RG) and 4 (BA) | 4, optional |

Fields are 16 bits, packed in flag order without gaps. The low byte is in the first channel.

| Layer | Fields | Bits |
|---|---|---|
| thin (first) | 1 | transmission colour times weight, 5:6:5 |
| `coat` | 1 | weight 8, base roughness 8 |
| `coatBaseNormal` | 1 | normal under the coat, octahedral 8:8 |
| `sheen` | 2 | colour times weight 5:6:5; roughness 8, 8 spare |
| `subsurface` | 1 | mask 8, thickness 8 |
| `anisotropy` | 1 | strength 7, angle 9 |

| Fields used by live materials | Bytes per pixel | At 1440p (calc) |
|---|---|---|
| 0 | 16 | 59.0 MB |
| 1 or 2 | 20 | 73.7 MB |
| 3 or 4 | 24 | 88.5 MB |
| any with subsurface: extra light image `B10G11R11_UFLOAT` | + 4 | + 14.7 MB |

- The optional targets exist only while a live material needs them.
- Sheen colour is in the pixel, not in the profile. So its place never depends on instance data, and any number of dyed fabrics works.
- **Coat base normal** is a second normal, for this one layer. **Ruled 2026-12-26**: yes, for this layer only (relaxes OC31). A coat without this layer uses the base normal for both.
- Bit order: in every packed field and word, the part named first takes the lowest bits.
- 8:8 octahedral is up to 0.94 degrees off ([JCGT 2014](https://jcgt.org/published/0003/02/01/paper.pdf)), so the smooth coat gets the finer target.

**Conventions**

- Normals are in world space. Roughness is perceptual; alpha is its square. Dielectric F0 is `0.16 * reflectance^2`.
- The anisotropy angle covers 0 to 180 degrees. It is measured against a tangent built from the **decoded base** normal by the same ASL function in writer and reader.

### 2.4 Lighting profile (Proposal)

```cpp
struct LightingProfile {     // 16 B, table LightingProfiles, 256 entries, one per device
    u32 scatterDistance;     // RGB9E5, millimetres
    f32 diffuseRoughness;
    u32 reserved[2];
};
```

- It has only values that are constant over a material and rarely differ. Entry 0 is all zero.
- Equal entries are shared. **An entry is never edited**: a change takes a new entry and rewrites `classWord` in every slot that uses the instance, private ones included.
- If all 255 are used, the material gets the nearest entry, and an error names it.

### 2.5 Which materials go forward

| Material | Path |
|---|---|
| Transparent or refractive | forward |
| Author lighting model that reads lights itself (Q16.8) | forward |
| More than four fields, no subsurface | forward (this design's choice; a fifth field would need another target) |
| More than four fields with subsurface | refused, naming the layers: the forward pass has no subsurface blur |
| Thin with subsurface | refused: both describe the light passing through |
| Hardware tessellation | refused until S18 (OC35) |
| Everything else, including masked and two-sided | deferred |

Of the 24 layer combinations of a surface, 20 are deferred, 3 are refused, and 1 is forward: coat with its own base normal, sheen and anisotropy (calc). Dev counts forward opaque pixels, as GD 19.15 asks.

### 2.6 Summary record: fallback and ray hits (Proposal)

The first 16 B of every parameter block:

| Word | Content |
|---|---|
| 0 | average base colour (sRGB, 24), metalness 8 |
| 1 | average emission, RGB9E5, in the unit of `sceneColor` |
| 2 | roughness 8, reflectance 8, opacity cutoff 8, opacity channel 2, UV set 1, spare 5 |
| 3 | `TextureRef` of the opacity texture, or none |

- **Fallback.** While a shader compiles, one engine shader draws the material from this record, with the same outputs. It always writes class 2, no layer flags and profile 0, whatever `classWord` says.
- **All passes switch together.** The host keeps a slot range on the fallback bins until `PipelineGate` reports every pipeline of its materials ready **and** the running graph of every view has the features they need (section 7). Then it writes the real bins. Otherwise a tree would be drawn with wind and shaded without it, or a coat would be written before `gLayer` exists.
- It covers opaque and masked materials. Transparent ones are not drawn until they are ready.
- Word 3 is set only if opacity is one channel of one texture with untransformed UVs. Otherwise the fallback draws the surface solid.
- **Ray hits** read the same record. Running full materials at hits is left to S20.
- The host takes the averages from the smallest mip and the constant inputs. If it cannot (computed colour, render target), the prototype's declared preview value is used.

### 2.7 Border between W15.3 and W16.2 (Proposal)

| | W15.3 | W16.2 |
|---|---|---|
| Tables | slots, blocks, `TextureSlots`, the summary | the writer that fills them from assets |
| Surfaces | ten hand-written ones, base layer only | compiled from prototypes; coat and emission |
| G-buffer | the four fixed targets; class byte complete | `gLayer`, `gLayer2` |
| Lighting | **today's BRDF and units**, so the images can be compared with the forward reference | the BRDF of 4.3; goldens renewed |

W15.3 starts after PR #583 is merged (done 2026-12-26).

## 3. Prototype, instance, runtime

Owner direction (2026-12-26): a prototype defines functions, inputs and static values; an instance overrides textures and input values; some inputs, textures included, may change at runtime if declared so.

| Kind | Set on | Changes | Effect on shaders |
|---|---|---|---|
| **Static** | prototype | by choosing another static set in the editor or importer | part of the shader key |
| **Instance** (default) | instance | in the editor, or by code for all users of the instance | none; table data |
| **Instance, `overridable`** | instance or object | also per object at runtime, textures included | none; never folded |
| **Object data** | object | now and then (team colour, damage), two `u32` (OC10) | none; never folded |

- **Default (Q16.5)**: an instance cannot change a static value. It names a static set of its prototype.
- **Runtime override.** The object gets its own slot range and its own parameter blocks, and its `materialBase` changes. Other objects are untouched.
- The host keeps the object's list of overrides. When the shared instance or a parent changes, the private slots are built again from that list: block with summary, `classWord` and bins. A private range counts as a user of the instance, for profile lifetime and for the fallback switch.
- Setting an input that is not `overridable` on an object is an error that names the input.
- Object data is in a table that is written rarely and may arrive some frames late (GD 12.2). It is not for values that change every frame.
- **Inheritance** (M6): an instance may have another instance as parent. The asset stores only its own overrides. The host flattens the chain on load and when a parent changes. Cycles are refused on save and on load.

**One change, one upload.** A material change is one group: every table entry it makes reachable, which can include the block, `classWord`, bins, the `SlotIndex` key, `TextureSlots`, `LightingProfiles` and `materialBase`. The group lands in the same frame or not at all; the upload budget may delay it, never split it. Old ranges are retired only after it has landed.

**Writing a prototype before the node editor exists.** The asset names an ASL module with the functions of 4.1, and holds the input list as data: label, type, default, kind, `overridable`. The compiler generates the ASL accessors from the list. A static on/off input becomes an existing `toggle`, a static number a plain constant. Both are fixed when the module is built, because `classWord` is derived from the same static set: a render profile must not change them. *(Was `toggle` and `@spec`; changed after the plan review, accepted by the owner, 2026-12-26.)* The node editor later writes the same two parts, so no new syntax is needed.

**Host types** (`Engine.Graphics.Material`): `MaterialPrototype` and `MaterialInstance` (today's `Material`, renamed). `MaterialEffect` and `EffectUsagePattern` go: nothing reads the pattern today. Identity uses strong id types.

**Asset format.** Today neither material asset stores more than the common header. The new instance asset stores prototype GUID, parent GUID, static set, and overrides keyed by **slot label**. Labels are persistent ids; a rename needs a migration. If the loader finds data it does not know, saving is refused (Q01.4).

## 4. Surface function and lighting

### 4.1 What a prototype compiles to

The block that owns a stage has the template (Q16.6). The prototype supplies up to three functions, joined at ASL level through a forward declaration and `@redefine`:

| Function | Used by |
|---|---|
| `surface` | resolve, forward |
| `coverage` (opacity test only) | visibility pass, shadows |
| `deform` (current and previous frame, with a bound) | every pass that needs positions |

- The compiler cuts `coverage` out of `surface`, so shadow and depth passes do not evaluate colour.
- `MaterialFunctionSetRef` refers to the finished module of one prototype, static set and function. Its identity is the content hash of that module and joins the variant key. Prototypes with equal code share a shader. *(Accepted by the owner, 2026-12-26.)*

**The interface** *(added after the plan review; accepted by the owner, 2026-12-26)*. One shared ASL module, `material/surface.asl`, is included by templates and prototypes. It declares:

```
struct SurfaceInput {
	f32vec2 uv; f32vec2 uvDx; f32vec2 uvDy;
	f32vec3 position; f32vec3 positionDx; f32vec3 positionDy;
	f32vec3 normal;
	f32vec4 tangent;
};
struct Surface {
	f32vec3 baseColour; f32vec3 normal; f32vec3 emission;
	f32 occlusion; f32 metallic; f32 reflectance; f32 roughness; f32 opacity;
};
fn materialWord(index: u32) -> u32;
fn sampleMaterial2D(map: u32, uv: f32vec2, dx: f32vec2, dy: f32vec2) -> f32vec4;
fn sampleMaterial2DArray(map: u32, uv: f32vec2, layer: u32, dx: f32vec2, dy: f32vec2) -> f32vec4;
fn sampleMaterialCube(map: u32, direction: f32vec3, dx: f32vec3, dy: f32vec3) -> f32vec4;
fn sampleMaterial3D(map: u32, at: f32vec3, dx: f32vec3, dy: f32vec3) -> f32vec4;
const NO_TEXTURE: u32 = 0xFFFFFFFFu;
@redefine (allow = true) fn surfaceDefaults() -> Surface { ... }
```

- **Values.** `position` is camera relative. `normal` is in world space, in `SurfaceInput` turned to the viewer. `tangent` has its sign in `w` and is 0 until W16.2 brings tangents. `emission` is already scaled. `materialWord` reads word `index` of the block of the current material. `map` is a `TextureRef`.
- **No texture**: every channel is 1, so factor times texture works without a branch. An input whose neutral value is not 1, such as a normal map, must compare with `NO_TEXTURE` itself.
- **Who declares what.** The two functions of a prototype are not in the shared module, because the merge refuses any declared function without a body. A template declares the one it calls: `fn surface(p: SurfaceInput) -> Surface;` or `fn coverage(p: SurfaceInput) -> f32;`. A default body in a template must not stand under `@when`.
- **Bodies.** For the same reason every template must supply the five functions without a body above, used or not. W15.3 writes one common include for that. They write nothing; the cut of `coverage` relies on it.
- **Defaults.** A prototype starts with `let s: Surface = surfaceDefaults();` and then writes what it needs. So a member that a later layer adds does not break existing prototypes. The defaults: `baseColour`, `occlusion`, `roughness` and `opacity` 1, `reflectance` 0.5, the rest 0. `normal` has no useful default and must always be written. The function is redefinable only so that several modules of one stage can include it.
- `coverage` returns opacity only. The template compares it with the cutoff of the summary record (2.6), so a prototype cannot apply it twice. In `coverage`, `normal` and `tangent` are 0, so opacity must not depend on them; building the function set fails if it does.
- Both sides exchange structs, so a layer or a second UV set adds members and leaves the signatures alone. Layer members come with their chunks, object data with W16.7.
- A prototype module declares no bindings and no `main`. Its helper functions get private names, so it may include the same function library as the template.
- **Mixed-stage effects** (pipeline kinds ruling 25): there is no mixed pipeline. One material yields one pipeline **per consuming pass**, each of a single kind. The set is keyed by the pass.

### 4.2 Closures, not channels

`surface` returns layer parameters. It never names a target. Two ASL functions know the encoding: `packSurface` in the resolve and `loadSurface` in lighting. Lighting sees only a closure count and closure `i` (GD 19.7).

### 4.3 Shading model (Proposal, built from W16.2 on)

| Part | Choice | Source |
|---|---|---|
| Base specular | GGX, height-correlated Smith, Schlick; energy compensation from the split-sum table | Filament (Apache-2.0), Turquin 2019 |
| Base diffuse | Lambert; EON only if diffuse roughness is above 0 | [EON](https://arxiv.org/abs/2410.18026) (CC BY 4.0) |
| Anisotropy | two roughness values from strength, OpenPBR's mapping; base layer only | OpenPBR |
| Coat | GGX, refraction index fixed at 1.5 (glTF; OpenPBR's default is 1.6), darkens the base | OpenPBR |
| Sheen | LTC sheen with its 32x32 table | [Zeltner 2022](https://github.com/tizian/ltc-sheen) (Apache-2.0) |
| Thin | Lambert lobe on the far side | glTF diffuse transmission |
| Specular aliasing | roughness widened in the resolve from the change of the vertex normal in the triangle | Tokuyoshi, Kaplanyan 2021 |

- Layer order, top to bottom: sheen, coat, base. Each layer takes its share by its directional albedo; the rest reaches the layer below.
- Emission is written by the resolve into `sceneColor`, dimmed by coat and sheen.
- **Units.** Lights use physical units, emission uses nits (**Default**, QSG.13). `sceneColor` holds nits times one engine-wide constant, so that bright emitters fit its 16-bit floats. Until W23.2 brings exposure, the final curve pass applies one fixed exposure per scene.
- **Normal maps** use the vertex tangents the importer computes (MikkTSpace). Today they never reach the renderer: runtime geometry is read from the source file through Assimp, and its vertex has no handedness sign. W16.2 must bring both across. *(Corrected 2026-12-26 after the code survey.)* Meshes without tangents use the frame from the triangle's derivatives.
- **Not known**: GPU times for EON, sheen and coat; a published real-time recipe for environment light on LTC sheen; error figures for environment light on anisotropic GGX. W16.3 starts by comparing its approximations with the reference of section 13.

### 4.4 Room for the open stack (OC32)

Class 7, two reserved words per slot, lighting that only sees closures, and a surface function that returns layers. A class 7 pixel can use `gLayer` as a 32-bit pointer to its layers. Whether that is enough is for the open-stack design to show.

Other readers of the G-buffer:

- A pass that needs one normal and roughness (reflections, denoising) calls one ASL function. It returns the coat if its weight is at least 0.5, else the base. This avoids a full mirror from a nearly invisible coat; the step at 0.5 is judged on images.
- The subsurface blur also reads `gBase`, the profile and the mask.

### 4.5 Subsurface

- Materials store the base colour, a mask, a thickness and a scatter distance per channel. Both methods below can be fed from that, so the method is one pass that can be exchanged.
- Lighting writes the diffuse light of subsurface pixels, already dimmed by coat and sheen, into the extra image without the base colour. The blur pass filters it, multiplies by the base colour and adds it to `sceneColor`.
- **Ruled 2026-12-26 (M2)**: separable first, Burley after a legal check. Evidence (Xie et al. 2020, NVIDIA P4000, 1366x1024, subsurface part of the image only; close skin patch / ear / front view):

| | PSNR in dB | ms |
|---|---|---|
| Separable blur | 37.46 / 40.28 / 42.95 | 4.13 / 4.00 / 0.95 |
| Burley, 64 samples | 39.67 / 45.99 / 44.54 | 11.92 / 11.44 / 2.65 |
| Burley, adaptive samples | 37.58 / 45.70 / 44.28 | 2.78 / 4.03 / 1.15 |

- The comparison image is a high-sample Burley image, not a path tracer, so it favours Burley.
- Adaptive Burley costs a third less on the close patch, the same on the ear and a fifth more from the front. It is clearly better on the ear and slightly better from the front; the close patch is a tie. Separable shows cross-shaped artefacts at large distances. Burley needs temporal smoothing.
- **Patent**: US9659404B2 (Disney) covers normalised diffusion profiles and is listed active until 2035-03-24. One search found none for separable; that is not a clearance.
- The reason for the ruling is the patent alone; on quality the evidence favours Burley.

## 5. Shader count and value analysis

### 5.1 Rule (Proposal)

One shader per prototype and static set. Instances differ by table data. This is the answer for almost every material, and the only one until W16.6.

### 5.2 When a group of instances gets its own shader (W16.6)

- **Candidates**: instance inputs that are not `overridable`, and whose value 0, value 1 or default texture removes a texture sample or a whole layer.
- **Key**: a candidate enters the key only as `zero`, `one`, `defaultTexture` or `generic`. Exact values never do.
- **Benefit**: the compiler folds the class in a trial run and counts the samples and layers removed.
- **Decision**: a host pass weighs the benefit against the pixels covered, from time to time, under a cap. `VariantPolicy::admit` is asked only once per key, so it enforces the cap and nothing more.
- **Leaving a class**: the instance moves back to the general shader's bin, as one upload (section 3). The general shader stays loaded while a folded one lives.
- A texture counts as default by identity only, never by looking at its pixels. Folding must reproduce what the general shader computes, which needs a test: a default normal texture does not store exactly (0, 0, 1). It never changes the enabled render blocks.

**Evidence**: folding gave mostly 0.6 to 5 % per frame, 10 to 15 % in some games, up to 25 %, and sometimes a loss (Crawford 2022, GTX 970). These are upper bounds: found offline, without the cost of switching shaders. A study of 1 to 60 lighting variants found partial specialisation fastest (Selos 2019). Nothing was found for a compute resolve. So W16.6 starts with a measurement, and may end there.

### 5.3 Merging prototypes (**Default**, Q16.4)

Prototypes merge automatically only when their lowered code is equal up to constants, which then become inputs. For the comparison, inputs are numbered by first use in the lowered code, so names and declaration order do not matter. Each prototype keeps its own map from label to offset. Belongs to W16.6.

## 6. Texture gradients

- The compiler passes gradients through operations that are linear in the texture coordinate: scale, offset, rotation, swizzle, world projection.
- Everything else uses OC30 = C: the coordinate part runs three times on the same triangle. The function cut that produces `coverage` also produces the coordinate part.
- The compiler reports which inputs took the second way, so authors see the cost.
- Triplanar, noise and wind use `wrapped_position` (GD 19.10). Validation refuses a period that is not a whole number of millimetres, or one above 65.5 m that does not divide the cell size.

## 7. Requirements

- **Default (Q16.3)**: a prototype with its static set exports open feature ids, the same `FeatureId` that render blocks provide.
- The scene builds the union over live materials only when that set changes. It calls `Demand::observe` with the union **every frame**: `Demand` drops features it has not seen for its release delay.
- `Demand` has no production caller today; this is its first.
- **Emissive list.** The host keeps the objects whose material can emit. The work page lets the classification pass build it, but that pass sees only visible pixels, while global illumination also needs emitters off screen. Built with its first reader, the GI chunk.

## 8. Decals (owner left the call to this design, M5)

- The resolve reads decal ids from the light grid cell, after the light ids, and applies them to the layer parameters **before** packing.
- Order is the index in a table the host sorts by priority, then id. The grid is filled in parallel, so **the ids of a cell must be sorted**; W15.24 gets this as a requirement.
- If the grid runs full, whole cells are dropped (GD 19.8), and decals there can flicker. Dev counts it.
- A decal changes only layers its receiver has. A mask says which layers and objects it affects.
- Decal normals are blended by reoriented normal mapping. Height is a blend weight against the surface. Gradients come from the triangle, projected into the decal.
- Forward materials run the same function.
- **Why**: the G-buffer is packed and written by compute, so blending into it is not possible.
- **Cost** per decal is not known.

## 9. Inputs of the standard surface prototype

Import maps every source format onto this prototype. The labels are the engine's own (Q16.2). The importer turns on only the static layers the source uses, so a plain metal-rough crate has no layers and costs 16 B. It turns on `coatBaseNormal` when coat and base have different normals, for example a smooth coat over a normal-mapped base.

| Layer (static) | Input | Textured | Stored in |
|---|---|---|---|
| base | `baseColour`, `occlusion` | yes | `gBase` |
| base | `metallic`, `reflectance` | yes | `gParams` |
| base | `roughness`, `normal` | yes | `gNormalRough`; under a coat, roughness goes to the coat field |
| base | `emission`, `emissionScale` | yes, no | `sceneColor` |
| base | `diffuseRoughness` | no | profile |
| masked | `opacity`, `opacityCutoff` | yes, no | not stored |
| coat | `coatWeight`, `coatRoughness` | yes | field, `gNormalRough` |
| coat base normal | `coatNormal` | yes | `gNormalRough`; `normal` then goes to its field |
| sheen | `sheenColour`, `sheenRoughness` | yes | fields |
| subsurface | `subsurfaceWeight`, `thickness` | yes | field |
| subsurface | `scatterDistance` | no | profile |
| thin | `transmissionColour`, `transmissionWeight` | yes | field |
| anisotropy | `anisotropy`, `anisotropyAngle` | yes | field |

Inputs that are not textured are constant and not `overridable`. A source that has a texture there gives an import warning, and its average is used.

Known losses against glTF, each reported as a warning: another roughness mapping for anisotropy; another sheen model; specular colour on dielectrics becomes one reflectance value; coat refraction index is fixed; emission has no unit, so the importer has a scale field. A separate subsurface colour is mixed into the base colour.

## 10. Deformation (**Default**, Q16.10)

| What the deformation depends on | Done |
|---|---|
| Nothing that changes | at cook time |
| Time and wind, with a bound | in the visibility pass; the resolve calls the same function |
| Large movement | compute pass before the visibility pass |
| Adds detail | S18 |

- A prototype with `deform` must declare a bound or let the compiler derive one. Without a bound it is refused.
- The function also runs with the previous frame's time and wind, for motion.
- It cannot read object data yet: that table has no previous value. W16.8 decides on a table with both.

## 11. Later features that keep a place

- **Blend layers** (dirt over concrete; **Default**, QSG.22): several `surface` results mixed before `packSurface`. No storage changes.
- **Function assets** (**Default**, Q16.8): a saved subgraph with an interface, compiled to an ASL module. An inline subgraph is an unsaved one.
- **Material outputs** (owner input to Q14.8; line added after the acceptance): a prototype may export its own result, for example a mask for an effect. It becomes an extra graph resource, never part of the G-buffer. No chunk builds it yet.
- **Graph domains** (**Default**, Q16.7): surface, post, decal, volume, light function and UI are separate, each with a fixed output node.

## 12. What ASL must gain

Each is a W11.5 item, built just before the chunk that first uses it.

| Item | First use |
|---|---|
| Explicit-gradient sampling, `rgb10_a2` and `rg16f` storage (already listed, GD 19.11) | W15.3 |
| Cutting a function down to one of its results | W16.9 (`coverage`), W16.2 (coordinate part) |
| Passing gradients through linear operations | W16.2 |
| `r11f_g11f_b10f` storage | W16.4 |
| Counting what a fold removes | W16.6 |

No generics or interfaces are needed. Packing uses shifts and `bitcast`, which exist. A function that returns a struct looks supported, but no test was found, so W16.9 or W15.3 starts with one, whichever comes first.

## 13. Tests

- **Reference images.** No page names a renderer for them. Proposal: a small CPU integrator in the test bundle: one object, analytic lights and an environment, the same closures, brute-force samples, no light between objects. Its images are checked in. The FLIP tolerance is set from the first runs and written down.
- **White furnace** (CPU): metal, dielectric, each layer and each pair of layers return the light they receive, within a tolerance.
- **Packing**: every legal set of flags survives `packSurface` then `loadSurface`; on a CPU copy of the layout, plus one GPU test.
- **Goldens**: coat with base normal, sheen, anisotropy, leaf, and coat with emission.
- **Two materials, one prototype**: each shows its own textures; one shader is compiled.
- **Runtime texture override** on one of two objects that share slots changes only that object, compiles nothing, and survives a later change of the shared instance, including one that takes a new profile entry.
- **Fallback**: a masked material with a late resolve shader never mixes fallback and real passes. The first coat material in a scene, with its shaders already cached, stays on the fallback until the graph has `gLayer`.
- **Demand**: a layered material that was live for longer than the release delay does not drop `gLayer` in the frame it leaves.

## 14. Work split (Proposal)

| Chunk | Content |
|---|---|
| W16.9 (new, split from W16.2 on 2026-12-26) | asset format, parameter block layout, compile path (`surface`, `coverage`), material in the pipeline cache identity |
| W16.2 | table writer with the check of override labels and types, preview values, renamed host types, fallback, requirements; standard prototype with base, coat, coat base normal, emission; new BRDF; lighting profile; physical units and the fixed exposure; tangent sign; gradients, `wrapped_position` and its validation; reference integrator |
| W16.3 (new) | sheen, anisotropy, thin, specular aliasing; their import mapping |
| W16.4 (new) | subsurface (separable blur) and its import mapping |
| W16.5 (new) | decals, after W15.24 |
| W16.6 (new) | value analysis and prototype merging; starts with the measurement |
| W16.7 (new) | inheritance with flattening and cycle checks, runtime overrides, object data; importer mapping of base, coat and emission onto the standard prototype |
| W16.8 (new) | `deform` |

## 15. Open and unverified

- **Before Burley is built**: a legal check of US9659404B2.
- **To measure**, on the RX 9070 XT: `TextureSlots` against direct indices; general against specialised shaders; cost of each layer; cost per decal.
- **To judge on images**: 8:8 base normal, 5:6:5 sheen and transmission colour, 8-bit base roughness, the coat step at 0.5.
- **Patents**: single searches only, no legal conclusion. Apart from US9659404B2 nothing was read.
- **Licences**: Unreal and Unity code served as technique only and must not be copied.

**With the owner**: ADR-0003 says "unknown records preserved", which contradicts Q01.4; the owner checks it separately.

## 16. Sources

Research notes: the engine checkout, `.superpowers/sdd/2026-12-25-material-v2-design/`. Main sources beyond those linked above: El Garawany, *Deferred Lighting in Uncharted 4*, SIGGRAPH 2016 (optional third target whose meaning depends on the material); Hillaire, de Rousiers, *Substrate*, SIGGRAPH 2023; Wihlidal, *Nanite GPU-Driven Materials*, GDC 2024; Lazarek, Hammer, *DOOM: The Dark Ages*, GPC 2025; Xie et al. 2020 (adaptive sampling for Burley subsurface); OpenPBR 1.x specification (Apache-2.0); Crawford, PhD thesis, Edinburgh 2022; Seitz et al., *Selos*, SIGGRAPH Asia 2019.
