# Large-World Coordinates (Design)

**Status**: design, accepted by the owner 2026-12-17 ("roll with it for now": provisional, revisit with measurements). Drafted 2026-12-03, rewritten for the owner rulings of 2026-12-16 (render approach E, calls 1 to 15 below). Work chunk [W07.1](work.md) (issue [#89](https://github.com/Heliogrim/Heliogrim-Engine/issues/89), system S07). Implementation is W07.2. Code read on `master` `54e630cc8`; the scene GPU harness is on `master` (commit `d82ba00ee`, "add the scene inputs and the scene shape harness"), so nothing here waits for PR #343.

Markers: **Decided** = owner ruling (work page Decisions table, the rulings of 2026-12-16 in section 17, or a settled design named here). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

World positions are `float` today. At 100 km a float step is 7.8 mm, so meshes jitter and physics drifts. This design makes positions `double` on the CPU. The GPU stores each instance position as an integer cell plus a float offset inside the cell, and computes the camera-relative position every frame. There is no render origin, no rebase and no second instance buffer.

Binding rulings (verbatim):

- **Q07.1 (Decided)**: "Per-cell origin once S40 exists, fixed 1 km threshold until then. Large-world adoption is the primary focus, but small-scale games must run without the overhead: the design includes a fixed-origin project mode in which rebasing never triggers and the camera-relative path costs nothing beyond the double-precision storage." Refined by ruling 1 (2026-12-16): rendering does not rebase at all, so the 1 km threshold and the per-cell origin apply only to physics-region moves in W34.1 (section 8). The fixed-origin mode survives as the compiled-out cell part (section 10).
- **Q07.2 (Decided)**: "Per-region offset first; the Jolt double-precision build is evaluated in W34.0."
- **#89**: "Coordinate conventions stay X right, Y up, Z forward." "Shaders never see doubles."
- **Serialisation (Decided)**: the binary format of the [serialisation design](../serialization-and-reflection/serialization-design.md) revision 3 is settled. A type's revision is the count of its registered migration steps; `@rev` is written only when above 0; there are no per-type version statics.
- **Render graph v2 (Decided)**: the [render graph v2 design](render-graph-v2-design.md) (accepted 2026-11-25) is settled. The graph API does not change; `SceneInputs` is scene data and gains the view's reference cell and the camera offset to it (section 7.2).

Covered now (#89): types, transform fold, render-scene cell and offset data, physics and audio consumers, serialisation.
Left for later (#89): int64-sector alternative (only if double is measured too slow), GPU double emulation (not planned; the cell split avoids it).

## 2. What exists (checked on `54e630cc8`)

| Place | Today | Precision at 100 km |
|---|---|---|
| `Engine.Common/Math/Vector.hpp` | `dvec3 = vec3_t<double>` already exists; no SIMD intrinsics in the math headers | n/a |
| `math::Location` (`Location.hpp`) | wraps `fvec3` (protected base), `into()` returns `cref<fvec3>` | 7.8 mm |
| `math::Transform` (`Transform.hpp`) | `Location _location; Rotator _rotator; Vector3f32 _scale`: 36 bytes, align 4 | 7.8 mm |
| `HierarchyComponent::accumulate` (`HierarchyComponent.cpp`) | folds root to leaf; `AccumulatedTransform { Matrix3 m; fvec3 t; Matrix3 r }`, `t += apply(m, local.location())` all in float | 7.8 mm, plus one rounding per level |
| `HierarchyComponent::UniverseTransform` | `{ Location location; Rotator rotator; fmat4 matrix }` | the matrix translation is float |
| `getUniverseTransform` callers (clice) | `BoxShapeCollisionModel` and `SphereShapeCollisionModel` (`create`, `update`), three `Heliogrim.Test` cases | |
| `getUniverseMatrix` callers | `StaticGeometryModel` (`create`, `update`, `capture`), `SkeletalGeometryModel`, `TransformBenchmark` | |
| `getUniverseLocation` / `Rotator` callers | `PointLightModel`, `Editor.UI.Service/Property/PropertyServiceInit.cpp`, tests, benchmark | |
| `SceneViewEye::updateView` (`Engine.Graphics.Scene`) | view matrix `R * T(-eye)` in float; caller `CameraModel` | 7.8 mm in the view |
| `StaticGeometryModel::create/update` | `memcpy` of the float universe matrix into `staticInstancePool`; AABBs in `staticAabbPool` | |
| `SceneInputs` (rg v2, `Engine.Graphics.Render.Passes/Shape`) | `{ mat4 view; mat4 projection; fvec3 lightDirection; draws; instanceCount }`, plus the `sceneInstances` import of model matrices | |
| Structured serialisation | `Structure<math::Transform>` writes `location`, `rotator`, `scale` as `fvec3` (`f32`); R6 widening `eFloat` to `eDouble` is built (`StructureSlotBase::readFloat`) | |
| Layout stream | `HierarchyComponent.Layout.hpp`: "Transform and bounds are not part of the layout stream"; `fields {}` is empty | |
| Shaders (`assets/shader/**`) | no `double`, `dvec`, `dmat` or `f64` anywhere | |
| ASL built-ins | `src/Engine.Accel.Lang/Ir/Builtin.hpp` (`BuiltinFunction`, `BuiltinFamily`), lowered in `Ir/Spirv/SpirvFunctions.cpp` | |
| Build flags | `cmake/CompileOptions.cmake` has no `/fp:`, no `-ffast-math`, no `/arch:`. Jolt's `Jolt/Jolt.cmake` (vendor `jolt/compile/Jolt/Jolt.cmake:619-681`) adds `-mfma` PUBLIC (`USE_FMADD`, `CROSS_PLATFORM_DETERMINISTIC` off) and `/arch:AVX2` PUBLIC for MSVC; both reach every target through `DEFAULT_LIBRARIES` (`cmake/CompileOptions.cmake:78`), so `HierarchyComponent.cpp` compiles with FMA available; `clang-cl` contracts by default (`-ffp-contract=on`), `cl` does not without `/fp:contract` | |
| `RenderSceneSystem` | `Engine.Render.Scene` | |

Float step sizes: 0.06 mm below 1 km, 0.12 mm below 2 km, 1 mm below 16 km, 7.8 mm below 131 km. Double at 100 km: about 1.5e-11 m.

## 3. The math bundle

**What W07 needs from a math bundle.** One bundle in layer L1 that holds the whole `Engine.Common/Math/` folder (27 files: `Vector`, `Matrix`, `Quaternion`, `Location`, `Rotator`, `Transform`, `Bounding`, `BuildIn.hpp` and the rest) and the new `WorldPosition.hpp`. It depends on `Engine.Common` only (types, `Wrapper.hpp`) plus the textual macro header `Engine.Serialization/Access/__fwd.hpp` that `Transform.hpp` already includes. About 29 modules import it (count from the [C++ modules design](../quality-and-process/cxx-modules-design.md), split proposal item 2). `Engine.Math.Test` already exists and tests the math headers.

**Ruled (calls 10 and 11).** W07.2 starts inside `Engine.Common` and adds its files to `Engine.Common/Math/`. The split follows in the parked module-splits run (issue #75; it has the folder move `e4c938965` and the module `a8f54997f` as commits, on a stale base). The bundle is `Engine.Math`, its own domain and module, not a sub-module of Common. The [C++ modules design](../quality-and-process/cxx-modules-design.md) proposes `Common.Math`; that name is renamed when the split happens. W07.2 does nothing for the rename or the split.

## 4. Types

### 4.1 `WorldPosition` (Proposal)

An absolute position in universe space, stored as `dvec3`. A distinct class, not an alias of `dvec3`, because:

- the compiler then rejects `position + position` and passing a world position where a float offset or a local translation is expected;
- every narrowing to float has a name and a place, so a review can find it;
- an alias would let `dvec3` arithmetic leak everywhere and hide the conversion points.

| Operation | Result | Allowed |
|---|---|---|
| `WorldPosition - WorldPosition` | `dvec3` (offset, double) | yes |
| `WorldPosition + dvec3`, `WorldPosition - dvec3` | `WorldPosition` | yes |
| `WorldPosition + fvec3` | `WorldPosition` (the float offset is widened first) | yes |
| `WorldPosition + WorldPosition` | none | no (deleted) |
| scalar `*`, `/` | none | no |
| `==`, `!=` | `bool` | yes |
| `relativeTo(ref<const WorldPosition> origin_) -> fvec3` | `float(this - origin_)`: the subtraction runs in double, then one rounding | yes, the float exit for physics, audio and navigation |
| `toCell() -> CellPosition` | `{ int3 cell, float3 offset }`, see 4.4 | yes, the exit for the GPU |
| `explicit WorldPosition(dvec3)`, `asDouble() -> cref<dvec3>` | | yes, explicit only |

A position-minus-position result stays `dvec3`; the caller narrows it when it knows the offset is small. No implicit conversion to or from `Location`, `fvec3` or `dvec3`.

### 4.2 `Location` (Decided, call 5)

`Location` keeps its meaning: the translation of a `Transform`, in the parent's space (for a root, in universe space). It widens to `dvec3`: `math_type = dvec3`, `into()` returns `cref<dvec3>`. The local translation of a child is usually small, but a child may sit far from its parent (a level root at 0 and actors 100 km away), so it needs double too.

`WorldPosition` and `Location` stay separate types: a `Location` is relative to a parent, a `WorldPosition` is absolute. The fold (section 6) is the only place that turns one into the other.

### 4.3 Conversion points to float

| Where | Conversion |
|---|---|
| render scene models writing instance data, lights, bounds (section 7) | `toCell()`: `{ int3 cell, float3 offset }`; the GPU computes the camera-relative position (7.1) |
| `SceneViewEye` and `CameraModel` | the view's sticky reference cell and the camera's float offset to it, per view (7.4) |
| physics collision models writing Jolt bodies | `relativeTo(regionOrigin)` (section 9) |
| audio models pushing emitter positions | `relativeTo(listener)` |
| navigation queries | `relativeTo(navmesh region origin)` |
| editor picking and gizmos | camera-relative float from the same built-in as the GPU, on the CPU twin (7.5) |

### 4.4 `CellPosition` and the cell size (Decided, calls 1 and 13)

```cpp
struct CellPosition { math::ivec3 cell; math::fvec3 offset; };
```

- `toCell()` uses centred cells (one convention for this design and the world partition design): cell `k` is centred on `k * worldCellSize`. `cell = nearbyint(p * invCellSize)` (ties to even; never `std::round`, which compiles to about 5 extra instructions) and `offset = p - cell * worldCellSize` in double, then narrows the offset to float. A fused multiply-add gives the same bits, since `cell * worldCellSize` is exact. The offset lies in `[-worldCellSize/2, worldCellSize/2]`; narrowing may give exactly `+-worldCellSize/2`, which is in range, so no fix-up is needed. `worldCellSize` is a power of two, so the division and the product `cell * worldCellSize` are exact, and the subtraction of the stateless split is exact for every `p` (Sterbenz: for `cell != 0` the operands lie within a factor of two of each other, for `cell == 0` the offset is `p`). The claim covers the stateless split only: a sticky cell off by one with `p` in (120, 128) m has one harmless rounding of about 2^-46 m. A `[0, worldCellSize)` convention is rejected: for cell -1 and `-128 < p < 0` the subtraction rounds, and `p = -1e-20` yields an offset of 256.0, out of range.
- **Why centred (2026-12-17).** Spawned and pooled objects at the origin sit in the middle of cell 0, so a tiny negative value (for example -1e-7 from physics) does not flip the cell. The split is exact and the narrowing needs no fix-up. Measured asm (clang-cl 22.1.3, `/O2 /arch:AVX2`, `-ffp-contract=fast`; a scratch compile, not the project flags; without SSE4.1 `nearbyint` becomes a CRT call, and the project baseline is AVX2 through Jolt): the scalar split is 5 instructions with no branch (a floor convention: 5 plus a compare, a branch and a fix-up); the AVX2 batch is 5 vector ops per 4 doubles (floor: 11). Both vectorise. `-0.0` maps to cell 0 either way.
- **Sticky cell (2026-12-17).** Sticky cells are kept for CPU bounds and for each view's reference cell (7.4) only. A sticky cell keeps its cell and updates only the offset until `|offset| > worldCellSize/2 + cellMargin`, then it re-splits. This stops a subject near a cell edge from flipping every frame. The instance split for rendering is stateless (`toCell()` of the fresh position); rendering is continuous across a cell change anyway. Network and interest keys also use the stateless split, because a sticky cell depends on the path the subject took. Ownership keeps its own `ownershipMargin` (8 m, world partition design 6.1). `cellMargin` is proposed at 8 m (estimate): offsets up to 136 m keep a float step of at most 2^-16 m. W07.2 measures it: the count of re-splits per second at a cell edge, for a subject that oscillates across the edge and for a walking actor. The batch form is branchless (blend); the scalar form is a rarely taken branch.
- **One value per world.** `worldCellSize` is one value per world (a world setting, not a compile-time constant), must be a power of two, defaults to 256 m, and `leafSize == worldCellSize` of the [world partition design](../storage-streaming/world-partition-design.md) (W40, section 2.2, Q40.1): same value, one source. The GPU receives it per world; a product by any power of two stays exact. Changing it is a re-partition.
- A centred float offset has magnitude at most 128 m, so the offset step is 2^-17 m (about 0.008 mm) below 128 m and 2^-18 m below 64 m, independent of how far the cell is from the origin.
- `int3` cells cover far more than any world: the world partition design computes about ±5.5e8 km for `s32` cells at 256 m.
- Why a power of two: `cellDelta * worldCellSize` is then exact in float for any realistic delta, and shifting the integer cell of scene and camera by the same whole number of cells, after `toCell()`, leaves every input of the GPU function unchanged except the integer delta, so the result is bit-identical (test 2 in 15). The claim needs that precondition: shifting a double position by whole cells before the split rounds (12.3456789 + 25600 gives offset 12.345678900001076), so bit-identity there holds only for dyadic test coordinates.

## 5. `Transform`

**Proposal**: `Transform { Location _location /* dvec3 */; Rotator _rotator /* float */; Vector3f32 _scale }`. Rotation and scale stay float, as they are today (call 14: rotation stays `Rotator`).

| | Before | After |
|---|---|---|
| members | 12 + 12 + 12 bytes | 24 + 12 + 12 bytes |
| `sizeof` | 36 | 48 |
| `alignof` | 4 | 8 |

To be confirmed with `static_assert` in W07.2 step 2.

**What this changes:**

- `HierarchyComponent` (and every component derived from it) grows by 12 bytes plus up to 4 bytes of padding; its alignment becomes 8. ACS archetype slot sizes, strides and component offsets are computed at compile time, so they follow with no code change.
- **Archetype layout hash**: unchanged. `field_hash<T>()` covers only `Layout<T>::fields`, and `HierarchyComponent`'s list is empty ("Transform and bounds are not part of the layout stream"). No layout stream holds a `Transform`.
- **Serialised layouts**: only the structured form holds a `Transform` (section 11).
- **SIMD**: the math headers use no intrinsics, so nothing breaks. The fold is scalar code; the double translation adds 3 double adds per level, plus 9 double multiply-adds if the shift runs in double (6.1). Auto-vectorisation under `/O2` may change. The cost is measured in W07.2 (section 15), not estimated.
- `Transform::asMatrix()` returns `fmat4` with a float translation. It stays for local matrices; W07.2 step 2 audits its callers and the two `operator*` overloads, and none may use it for a root's universe matrix.

## 6. `HierarchyComponent::getUniverseTransform`

### 6.1 The fold in double (Proposal)

```cpp
struct AccumulatedTransform {
    Matrix3 m;        // rotation * scale, float
    math::dvec3 t;    // universe translation, double
    Matrix3 r;        // rotation, float
};
// per level, root to leaf:
//   shift = applyDouble(acc.m, local.location().into())   // m promoted to double for this product
//   acc.t += shift
//   acc.m  = multiply(acc.m, scaled(rotation, local.scale()))
//   acc.r  = multiply(acc.r, rotation)
```

- The root's translation enters as double without rounding.
- The shift is computed in double (the float matrix promoted per element), so a large local translation is not rounded to float. Rotation and scale products stay float.
- `UniverseTransform` becomes `{ WorldPosition location; Rotator rotator; Matrix3 basis }`. The float `fmat4` with a universe translation is removed.
- `getUniverseMatrix()` is replaced by `getUniverseBasis() -> Matrix3` together with `getUniverseLocation() -> WorldPosition`. Render models write `basis` and `location.toCell()`; physics models write `location.relativeTo(regionOrigin)`. Benchmarks use `getRelativeMatrix(ref<const WorldPosition> origin_) -> fmat4` (basis plus `relativeTo`), kept as the float reference path.
- `setRelativeLocationAndRotator` takes a `WorldPosition` for the outer location and computes `inverse(parent.m) * (outer - parent.t)` with the difference in double.

### 6.2 Where precision is lost today

1. `accumulate`: `acc.t` is `fvec3`, so every level rounds the running universe translation to float (7.8 mm at 100 km).
2. `asMatrix(acc)` and `getUniverseMatrix()`: the universe translation goes into a float matrix that is then uploaded as is.
3. `Location` itself: authored positions far out are stored rounded.
4. Consumers: `BoxShapeCollisionModel` builds `JPH::Vec3` from the float universe location; `SceneViewEye` builds `T(-eye)` in float.

### 6.3 Cost

Per level: 3 double adds and 9 double multiply-adds more than today; the trigonometry (one rotation matrix per level) is unchanged and is expected to dominate (estimate, not a measurement). `TransformBenchmark` (depth 1, 4, 8) measures it before and after on RelWithDebInfo (section 15). No number is claimed here.

## 7. Cell and offset render scene (Decided, call 1 = E)

### 7.1 Where the conversion sits

The earliest safe point is the scene mirror: the render scene models split the double fold result into `{ int3 cell, float3 offset }` when they write render data (`toCell()`). The GPU subtracts the camera every frame:

```
relative = float3(p.cell - camera.cell) * worldCellSize + (p.offset - camera.offset)
```

- It is one ASL built-in function, `f32vec3 cameraRelative(s32vec3 cell, f32vec3 offset, s32vec3 camCell, f32vec3 camOffset)` (four parameters; the cell size is the fifth parameter or a specialisation constant, the Builder's call; the name is the Builder's call too), with a new `BuiltinLowering` entry in `Ir/Spirv/SpirvFunctions.cpp`. It is defined once. W07.2 vertex code calls it per vertex per view; W15.2 culling may call it per instance. Lights do not call it (7.2). A built-in type is not possible today: `BuiltinSigType` covers scalars, vectors and matrices only (`Ir/Builtin.hpp:447`); a type would need a `BuiltinSigType` extension, which is not part of W07.2. The cook-time variant (cell part compiled out, call 6) is selected with an ASL `toggle` (see `assets/shader/brdf/gbuffer.vs.asl`). A CPU twin (same arithmetic in `float`) serves picking, gizmos and tests.
- The integer difference is exact. The multiplication by a power of two is exact. The offset difference and the final sum round once. The error bound is 2^-15 m + 2^-24 |r| for a view-relative result `r`: the camera offset is sticky up to 256 m (`viewCellMargin` 128 m), so the cell-delta difference reaches about 384 m. Two offset narrowings (2^-18 m each, offsets below 128 m, together 2^-17 m) and the offset difference (up to 2^-16 m) sum to 2^-17 + 2^-18 + 2^-16, which stays within the 2^-15 m term, and the final sum adds one rounding of relative size 2^-24. A grouped view (leave above 1.5 km) has a step of about 0.12 mm, not 0.06 mm, because its results exceed 1 km. It does not depend on the distance from the world origin. Test 1 states this bound.
- Estimate (unverified, measured in W07.2 and W15.2): about 12 ALU operations per call. W07.2 has no culling pass, so vertex shaders call the built-in per vertex per view, shadow views included. A per-instance camera-relative buffer is a W15.2 option to measure against it (7.4).
- No render origin, no rebase event, no second instance buffer, no swap, no epoch, no per-instance `WorldPosition` side array. The CPU keeps doubles; the GPU stores cell and offset.

```hg-diagram
flowchart LR
    ACS["HierarchyComponent<br/>Transform (double translation)"] --> FOLD["getUniverseTransform<br/>fold in double"]
    FOLD --> MODEL["Scene models<br/>toCell()"]
    MODEL --> INST["sceneInstances<br/>basis + int3 cell + float3 offset"]
    FOLD --> EYE["SceneViewEye<br/>reference cell + camera offset per view"]
    EYE --> INPUTS["SceneInputs<br/>rotation view, projection,<br/>reference cell + camera offset"]
    INST --> GRAPH["Render graph v2<br/>(unchanged API)"]
    INPUTS --> GRAPH
    GRAPH --> ASL["ASL built-in function<br/>cameraRelative(p, camera)"]
```

### 7.2 What the render data holds

| Data | Today | After |
|---|---|---|
| `SceneInputs.view` | `R * T(-eye)`, float | rotation part only; the translation moves to the camera cell and offset |
| new: `SceneInputs.referenceCell`, `cameraOffset` | none | per view (call 2: each view has its own): the view's sticky reference cell and the camera's float offset to it (7.4); `SceneInputs` is scene data, the graph API does not change |
| `SceneInputs.projection` | unchanged | unchanged |
| `SceneInputs.lightDirection` | direction | unchanged (a direction has no position) |
| `sceneInstances` (`staticInstancePool`) | float universe model matrices | basis (rotation and scale, float) plus `{ int3 cell, float3 offset }`; the cell adds 12 bytes per instance over today's translation (layout is W15.1's and the Builder's call) |
| `staticAabbPool` | universe AABBs | `{ int3 cell, float3 min, float3 max }`, same representation as the GPU (call 13) |
| point light positions (`PointLightModel`) | universe | the model holds `{ int3 cell, float3 offset }`. The light buffer stores each light relative to the view's reference cell (Q3 = A, ruling 22): `GlslLight.position` is a float offset to that cell. The shader subtracts the view's `cameraOffset` per light. A light is rewritten only when it changes or the view's reference cell changes, not every frame. The built-in is never called per fragment per light (`lightPoint`, `shared/lighting.brdf.asl:60`) |
| shadow cascades | built from the view | built from the rotation view and camera-relative positions, snapped in cell-anchored space so they do not shimmer (9.1) |
| sky | camera-centred | unchanged |

**Render graph v2 fit.** `SceneInputs` keeps its meanings and gains two fields. Per the v2 design section 5.3 an import's description is fixed at compile; the instance buffer keeps its description and its handle, so nothing recompiles and no handle changes. The conversion sits in `Engine.Graphics.Scene(.Model)`, upstream of both the legacy renderer and v2.

### 7.3 Bounds on the CPU (Decided, call 13)

CPU spatial bounds for interest and picking are `{ int3 cell, float3 min, float3 max }`, with `min` and `max` relative to the cell. A box that reaches into a neighbour cell has `min` or `max` outside `[-worldCellSize/2, worldCellSize/2]`; that is valid. The representation is the same as the GPU culling bounds, so W15.1 uploads it unchanged. Local `Bounding` on `HierarchyComponent` is unchanged. The [bounding volumes](../actors-and-scene/bounding-volumes.md) work names the CPU query API; the representation is fixed here.

### 7.4 Seam to W15.1 (named, not designed)

The work page's `GpuSceneTables` `Instance` already holds `{ int3 cell, float3 offset, materialIndex, geometryIndex, flags }`. It lacks the basis (rotation and scale), which W15.1 adds (7.2). W15.1 consumes from W07:

- the per-instance layout `{ basis, int3 cell, float3 offset }` and the cell bounds layout of 7.3;
- the ASL built-in function (7.1), the only place that computes a camera-relative position;
- the reference cell and the camera offset per view (below);
- the previous-frame record for motion vectors, TAA and the HZB, named explicitly: either the previous instance cell and offset (the built-in then runs with the previous frame's reference cell and camera offset), or the previous view-relative transform of the instance. W15.1 picks one. A motion vector across a cell change uses the built-in on both frames, each with its own view data; the result is not a difference of two float positions.

Lights and skeletal instances use the same layout. W15.1 designs upload rings, dirty ranges and table layout.

**View reference cells (Decided, ruling 17 of section 17, 2026-12-17).**

- Each view has a sticky reference cell (the sticky rule of 4.4 with `viewCellMargin`).
- Views whose reference cells lie within about 1 km share one conversion (Q1 = A, ruling 20; it replaces the 4 km estimate of ruling 17).
- An instance's camera-relative transform changes only when the instance moves or its view's reference cell changes.
- The camera's offset to its reference cell is a per-view float uniform.
- Benefit: ray-tracing TLAS instances update only for moved instances or on a reference-cell change, not every frame.

In W07.2 there is no culling pass, so vertex shaders convert per vertex per view with the reference cell and the camera offset. A per-instance camera-relative buffer (plus the previous frame) is a W15.2 option; W15.2 measures it against the per-vertex conversion.

**Reference-cell change cost (Decided, Q2 = A, ruling 21).**

- Per-vertex conversion is the default. It has no rebuild and no spike when a view's reference cell changes.
- A per-instance camera-relative buffer is used only if W15.2 measures it faster. Then the rebuild after a reference-cell change is spread over several frames while the old reference cell is still precise.
- Distance budget (computed): a view's reference cell has size 256 m and `viewCellMargin` is 128 m, so the reference cell changes when the camera is more than 128 m + 128 m = 256 m from the old cell's centre. The camera offset then below 256 m the step is at most 2^-16 m. Up to 512 m from the old centre the float step is at most 2^-15 m. The old reference cell therefore stays within about 2^-15 m for 256 m of further travel (several hundred metres), which is enough time to spread the rebuild.
- `viewCellMargin` is 128 m (estimate, measured in W15.2). It is the Builder's `cellMargin` argument for view reference cells (the 8 m `cellMargin` of 4.4 stays for CPU bounds). Builder's calls pass it as an extra argument.
- View group hysteresis: a view joins a shared conversion when its reference cell is less than 1 km from the group's, and leaves it when more than 1.5 km (ruling 20).
- TLAS: in dynamic scenes the TLAS is rebuilt or refitted every frame anyway, so the reference-cell rule saves only the instance transform writes in static scenes (estimate, measured in W19.4 and W20.1).

### 7.5 Other spaces (named, not designed)

The ASL built-in is the single hook for spaces that are not flat. Each case changes the built-in or the data it reads, not the consumers:

| Space | Mechanism |
|---|---|
| curvature | vertex displacement applied to the camera-relative float positions |
| portals | a per-view camera transform |
| wrap-around | the integer cell delta taken modulo the world size |
| pocket spaces | a space id per instance |

CPU physics, audio and navigation use the same space model. None of these is built in W07.2.

Shaders that need an absolute world position (triplanar, world-space noise, wind) need cell-aware variants that take `(cell, local position)`, for example noise wrapped per cell (Proposal, 2026-12-17). Named only; owned by W15.5 and the materials work (W16.1).

## 8. Origins and transitions

Under E rendering has no origin, so there is nothing for an `OriginPolicy` to move. The seam is deferred, not dropped.

- **`OriginPolicy` (old design section 8) leaves W07.2.** W34.1 adds it with moving physics regions. The rules of calls 3 and 4 carry over to it: the mode is an enum decided once at boot, with no virtual call and no `std::function` (call 3); a jump beyond `teleportDistance` (8 km, tuned by measurement) is one accepted hitch frame (call 4).
- **Q07.1 now applies only to physics-region moves.** The 1 km threshold and the per-cell origin choice are for W34.1, not for rendering. Rendering needs neither.
- **One physics region in W07.2** (call 7). Consequence: a game that travels to 100 km gets no physics precision gain from W07.2 until W34.1; it keeps the region where it was created.
- **`prepareTransition(target)` stays in W07.2.** A plain call with a `WorldPosition` target, no callback. It feeds the streaming prefetch of the [world partition design](../storage-streaming/world-partition-design.md) 4.7 (priority class 3). The direction-and-speed overload in 4.7 is W40's. In W07.2 the call records the hint where W40 will read it; with no streaming consumer yet it has no other effect.

## 9. Consumers

| Consumer | Reads | Conversion sits in | Change | Owner package |
|---|---|---|---|---|
| Rendering (instances, lights, skeletal) | `{ int3 cell, float3 offset }` | the scene models (`StaticGeometryModel`, `SkeletalGeometryModel`, `PointLightModel`) | write `location.toCell()` and the basis; the GPU computes camera-relative positions (7.1) | W07.2 |
| Physics (Jolt, float build) | float relative to the physics region origin | `BoxShapeCollisionModel`, `SphereShapeCollisionModel` (`create`, `update`, `readback`) | per Q07.2 (Decided): "Per-region offset first; the Jolt double-precision build is evaluated in W34.0." `PhysicsSceneSystem` holds one region origin (`WorldPosition`), set once at scene creation, before any body exists, from an explicit scene-creation parameter (default: the centre of the first loaded content's bounds; ruling 23; not only by tests); writes use `relativeTo(regionOrigin)`, readback adds it back. W34.0 (Jolt float against double-precision build, MEASURED) runs before W34.1 (moving regions), and the W34.1 region work may become unnecessary. Jolt double precision is compile-time (`JPH_DOUBLE_PRECISION`), so it is a per-project build option (engine build options live in `cmake/Options.cmake`), aligned with the world mode setting of call 6. The choice is game-by-game: an MMO may use double precision; close-room shooters, platformers and other small games can shrink down. Moving and multiple regions: W34.1 (section 8) | W07.2 (one region); W34.0 (Jolt double build evaluation), W34.1 (regions, moves) |
| Audio | listener-relative float | the audio scene models when they push to the command queue | positions are pushed as `emitter.relativeTo(listener)`; the audio thread never sees world positions. `Engine.Audio` has no emitter or listener yet, so W07.2 changes nothing in code and the audio runtime work adopts the rule | audio runtime (`AudioSceneSystem` proposal) |
| Navigation (recastnavigation, detail-mesh cache patch, W37.0) | float relative to a navmesh region origin | the engine wrapper around Detour queries and tile builds | tiles built relative to a region origin; query inputs `relativeTo(regionOrigin)`, results widened back | W37.1 |
| Picking | camera-relative float (CPU twin of the built-in) | the editor viewport | rays are built from the rotation view and the camera cell and offset; a hit becomes a `WorldPosition` through the cell | S44 (editor viewport) |
| Editor gizmos and viewport | camera-relative float | the gizmo renderer and drag code | gizmos draw and drag camera-relative; the resulting move is applied as a `WorldPosition` | S44; W07.2 changes `PropertyServiceInit.cpp` (location fields become a double input, call 15) and the `Editor.Scene.Actions` spawn actions (take `WorldPosition`) |
| Camera | `WorldPosition` | `SceneViewEye::updateView` | the eye keeps a `WorldPosition`; each view holds its own camera cell and offset; `universeToView` and siblings take `WorldPosition` | W07.2 |
| Networking and replication quantisation | named only | | | W56.1 |
| Animation root motion | float local delta | where root motion is applied to the actor | `WorldPosition + fvec3(delta)`; deltas never accumulate in float world space | animation work (S30 area) |
| Editor fly camera (builder's call) | `WorldPosition` | `Viewport.cpp:172-173`, `:677-678`; `EditorSceneViewportPanel.cpp:101` | the float delta is widened, as for root motion | W07.2 |
| Culling and bounds | `{ int3 cell, float3 min, float3 max }` | render scene AABBs (`staticAabbPool`); CPU spatial queries | same representation on CPU and GPU (7.3); local `Bounding` on `HierarchyComponent` is unchanged | W07.2 (render AABBs); W15.4 (GPU culling); [bounding volumes](../actors-and-scene/bounding-volumes.md) for CPU queries |

### 9.1 Consumers at 100 km (Proposal, 2026-12-17)

Status: covered = this design fixes it; named = this design states the rule, the owner builds it.

| Consumer | Rule | Status | Owner |
|---|---|---|---|
| Rendering instances, lights | `{ cell, offset }` split, built-in, view reference cell (7.1 to 7.4) | covered | W07.2 |
| Physics queries and character controller | queries and the controller work in the region's float space: `relativeTo(regionOrigin)` in, `regionOrigin + fvec3` out | named | W07.2 (one region), W34.0 and W34.1 |
| Shadow cascades | built in cell-anchored space and snapped there, so they do not shimmer when the camera moves | named | W19.1 (design), W19.2 (build) |
| Ray-tracing TLAS update | instances update only when moved or when the view's reference cell changes (7.4); the TLAS is rebuilt or refitted every frame in dynamic scenes anyway | named | W19.4, W20.1 |
| GPU particles and GPU-written positions | store `{ cell, offset }` or reference-cell-relative floats; the GPU never writes doubles | named | W24.1 |
| Decals | project in view-relative space from the built-in's result | named | W15.3 |
| Terrain addressing | heightfield and tile lookups take `(cell, local position)`, not a camera-relative position | named | W27.1 |
| Fog and ocean | camera-centred or `(cell, local position)` for world-space noise; no camera-relative input | named | W21.1 (fog), W30.1 (ocean) |
| Debug draw and world-space UI | CPU twin of the built-in, camera-relative floats per frame | named | W44.2 |
| Materials (triplanar, noise, wind) | cell-aware variants (7.5) | named | W16.1 (wind: W25.2) |
| Navigation | `relativeTo(navmesh region origin)` | named | W37.1 |
| Audio | `relativeTo(listener)` | named | W38.3 |
| Networking and interest keys | stateless split, not sticky cells (4.4) | named | W56.1 |
| Picking | CPU twin of the built-in | named | W44.2 |
| World-anchored GPU caches (ray tracing, ray marching, radiance caching, virtual shadow maps, probes) | keys in integer cell space (9.2) | named | see 9.2 |

Every row above is `named` or `covered` for the data it reads; the caches that outlive a frame have their own rule in 9.2.

### 9.2 World-anchored GPU caches (Proposal, 2026-12-17)

Some GPU structures live longer than a frame and are shared by views: acceleration structures, SDF volumes, clipmaps, radiance caches, shadow pages, probes. BLAS, SDF volumes, clipmaps, radiance caches, shadow pages and probes must not depend on a view's reference cell; the TLAS is a per-frame, per-view-group structure and is exempt from rules 1 and 2. This section is the rule for all of them (Q5 = A, ruling 24).

**Rule.**

1. A world-anchored cache is keyed in integer cell space: `cell` plus a quantised offset inside the cell. Never in a view-relative float.
2. A view reference-cell change never invalidates a cache. Only the per-frame conversion of the view changes.
3. Caches load and unload with the W40 cell lifecycle ([world partition design](../storage-streaming/world-partition-design.md) 2.2, 7). A cache for a cell exists while the cell is hydrated, and streams with it.
4. Reads at shading time convert with the built-in (7.1): `cameraRelative(cell, offset, ...)`.

The quantised offset is a fixed-point integer of the cell-relative offset, for example 16 bits per axis over 256 m is 2^-8 m steps (estimate, tuned per cache). Keys never need a double.

| Technique | Anchor | Precision | Invalidation and update | Streaming | Owner package |
|---|---|---|---|---|---|
| Ray tracing: BLAS | per mesh, in mesh-local space; untouched by this design | mesh-local float | rebuilt only when the mesh changes | with the mesh asset | no package yet |
| Ray tracing: TLAS | per-frame, per-view-group structure: instance transforms relative to the group's reference cell (exempt from rules 1 and 2) | float, 2^-15 m + 2^-24 \|r\| (7.1) | rebuilt or refitted every frame in dynamic scenes anyway (estimate, measured in W19.4 and W20.1); static instances rewritten only on a reference-cell change | instances enter and leave with their cell | W19.4, W20.1, W20.2 |
| Ray tracing: ray origins and long rays | origins view-relative; a long ray is traced in the reference-cell space | float, 2^-24 \|r\| | none; rays are per frame | none | W19.4, W20.1 |
| Ray marching: SDF volumes | volume grid defined in cell space (one volume per cell, or a clipmap level aligned to the cell grid) | float local to the cell, quantised distance | updated when the cell's geometry changes; a reference-cell change touches nothing | with the W40 cell | W20.1, W20.2 |
| Ray marching: volumetric fog and cloud clipmaps | clipmap rings aligned to the cell grid; ring origin is (cell, integer texel) | float local to the ring; offsets below 128 m | a ring scrolls by texels (no recompute of untouched texels); camera motion within a cell changes only the lookup offset | rings fill from the weather and layer data of the W40 cells | W21.1 (fog), W21.4 (clouds) |
| Radiance caching | world-space hash grid; key = `(cell, quantised offset, LOD level)` of the probe or surfel | integer key, no float in the key | an entry is updated by the ray budget, not by view moves; evicted when its cell unloads | entries evict and fill with W40 cells | W20.1 (design), W20.2, W20.5 (cascade spike) |
| Virtual shadow maps | page coordinates in cell space; clipmap origin snapped to a cell-aligned grid, so pages do not shimmer | integer page index plus cell | a page is invalid when its caster or light moves, never when the camera moves; clipmap snap moves in whole page steps | pages allocate and free with the visible cells | W19.3 |
| Probes: SH, irradiance volumes, RT probes | grid defined in cell space (a fixed probe count per cell), serialised with the cell | float offset local to the cell; probe index is integer | update spread over frames by a ray budget; a cell's probes re-trace when its geometry or lights change | update and stream per W40 cell, with the cell package | W20.2 (probe cache), W20.1 (design) |

Streaming and update path for all rows: a W40 cell hydrate allocates its cache slots and queues first updates (priority below the view's own needs); an unload frees the slots and drops the keys. A reference-cell change only rewrites the per-view conversion. Budgets for update rates per frame are the owner package's (estimate, measured there).

Open for the owners: whether the BLAS builder is its own package (none exists in `work-packages.md`), and the quantisation per cache.

## 10. Fixed mode: the cell part compiled out (Decided, calls 3 and 6)

### 10.1 Selection

One project setting drives both the boot enum (`WorldCoordinateMode { eFixed, eLargeWorld }`, name is the Builder's call) and the variant of the ASL built-in at cook. It is read once at boot; the enum has no virtual call and no `std::function` (call 3). Changing it needs a shader re-cook (call 6). New projects default to large-world; small or territorial games set `eFixed`.

### 10.2 What the variants are

- **Large-world:** instances hold `{ int3 cell, float3 offset }`; `cameraRelative` is the function of 7.1.
- **Fixed:** instances hold `float3 offset` only and the `toggle` variant of `cameraRelative` is a subtraction (or the identity for the camera-centred cases). The cell part is compiled out of the shader and the instance layout. The CPU writes the float position; content far from the world origin jitters by design.

### 10.3 Proof sketch: nothing is computed that fixed mode does not need

1. The built-in is chosen at cook, so a fixed-mode shader contains no integer cell arithmetic and no cell fields.
2. The instance and view layouts of the fixed variant have no cell fields, so no cell bytes are stored or uploaded.
3. The boot enum is read once; no per-frame policy call exists in either mode.

What remains is the double storage (`Transform` 36 to 48 bytes) and the double fold (section 6). The fold is computation, which Q07.1's wording ("nothing beyond the double-precision storage") does not name. It is accepted under call 3 and measured: `TransformBenchmark` on an optimised build, before and after. A zero-cost variant would need a second, float fold selected by the mode; it is not planned and only considered if the measured delta is above run-to-run noise.

### 10.4 Measurement

On RelWithDebInfo, same machine, recorded with build type and machine:

- `TransformBenchmark` on `master` (float) versus W07.2: the delta is the double fold only.
- A render-scene write microbenchmark (model `update` for N instances): fixed mode versus the `master` float path.
- Frame time of the editor test scene in fixed mode versus `master`, within noise.
- Large-world versus fixed in the same run (test 5, section 15): the ratio is recorded, not gated.

## 11. Serialisation

### 11.1 Which types change

- `math::Transform` is a value struct. Its structure writes `location` as three `f64` instead of `f32` (a new `Structure<math::dvec3>` next to `F32Vec3.cpp`). `rotator` and `scale` stay `f32`.
- The types that hold a `Transform` hold it through `HierarchyComponent`'s structure (`localTransform`), so every concrete component derived from `HierarchyComponent` is affected.
- No layout stream changes: no layout holds a `Transform` (section 5), and the archetype layout hash stays the same.
- Cell packages of the [world partition design](../storage-streaming/world-partition-design.md) keep absolute `f64` positions (ruling 18 of section 17). The split into `{ cell, offset }` happens at hydrate, after the fold: 5 vector ops per 4 doubles, negligible next to IO. Relocatable or duplicable cells would be their own feature (named only).

### 11.2 The step (Q-017, ruled B on 2026-12-16)

Issue #89 says "Serialisation of positions as doubles with a version bump (S01)". It predates revision 3 of the [serialisation design](../serialization-and-reflection/serialization-design.md). Its section 4.1 lists, under "Most changes need no version", the row "integer widened, `float` to `double` | accepted by R6". R6 widening of `eFloat` to `eDouble` is built (`StructureSlotBase::readFloat`), so an `r0` record with a float location loads into the double translation with no step. The step would change no bytes: it only re-tags. The two options were:

- **(a) No step**, relying on R6. Every concrete type stays at revision 0, which then has two byte forms (`f32` and `f64` locations). The fixture harness gains an alternate file (`r0.f64.bin`) and a rule for `CurrentSavesByteIdentical` (`SchemaFixtures.cpp:445-459`); nothing is overwritten (the generator never overwrites, `SchemaFixtures.cpp:402-412`). The same rule would apply to every later widening.
- **(b) One registered step `0 -> 1`** per concrete type that holds a `HierarchyComponent`, per the value-struct rule ("Value structs never carry `@rev`. A change to one is a change of every type that holds it."). It forwards every entry unchanged (re-tag only, no byte change). `@rev = 1` is written. New fixtures `r1.bin` are added beside `r0.bin`; the fixture harness is keyed by revision. A revision then means one byte form. The step itself does nothing, and serialisation design 4.1 gains a caveat.

Both options change the fixture harness at similar cost. **Ruled: (b)** (call 9). One step per concrete type; the registry check (contiguous `0..n-1`) holds.

### 11.3 Fixtures and tests

- `Heliogrim.Test/fixtures/serialization/<Type>/r0.bin` stay and must load through the step.
- New `r1.bin` fixtures are generated with `HG_WRITE_FIXTURES=1`; an existing file is never overwritten.
- A fixture with a location at 100 km round-trips bit-exact in double.
- A float-era record at 100 km loads with the float value widened (no recovery of lost precision is claimed).
- The text form (W01.4, not accepted yet) gets the same field as a double; it is only named here.

## 12. Shaders

The ASL built-in of 7.1 is new shader surface, and the instance and view layouts change. No `double` is added ("Shaders never see doubles"); **confirmed**: no shader under `assets/shader/**` uses `double`, `dvec`, `dmat` or `f64` today. The fields that change:

| Shader input | Fields | Becomes |
|---|---|---|
| `view` uniform (`VertexCamera` in `spec/defined.static.asl`, `spec/defined.skeletal.asl`; `camera` in `brdf/brdf.vs.asl`, `skybox/sky.vs.asl`, `shared/lighting.brdf.asl`) | `mvp`, `view` | rotation part only, plus the view's reference cell and the camera offset to it (`proj` unchanged) |
| `model` storage (`VertexInstance`, `model`) | `model[]` | basis plus `{ cell, offset }` |
| `lights` storage (`shared/lighting.brdf.asl`) | `GlslLight.position` | a float relative to the view's reference cell, rewritten only when the light or the reference cell changes; the shader subtracts `cameraOffset` (7.2); `direction`, `luminance` unchanged |
| `view` storage (`shadow/shadowDir.vs.asl`) | `cascadeViewProj[4]` | built from the rotation view and camera-relative positions |
| varying `world-position` | | now camera-relative (the name stays; a rename is Builder's call) |
| unchanged | `bones` (`VertexBones.list`, model-local), `cubeGen` `mvp[6]` (IBL generation), UI push constants, BRDF LUT generation | |

Shader paths that need an absolute position (triplanar, world-space noise, wind) must not read the camera-relative position, because it changes with the camera. They read `(cell, local position)` through cell-aware variants (7.5). They are left for W16.1 (materials) and named in section 19.

## 13. Determinism and contraction (Decided, call 8 = C)

Facts (checked on `54e630cc8`):

- `HierarchyComponent.cpp` compiles with `-mfma`: Jolt's `Jolt/Jolt.cmake` adds the FMA flags PUBLIC (`USE_FMADD`, `CROSS_PLATFORM_DETERMINISTIC` off) and they reach every target through `DEFAULT_LIBRARIES` (`cmake/CompileOptions.cmake:78`). For MSVC, Jolt adds `/arch:AVX2` PUBLIC, so the `cl` build has an FMA-capable target. `clang-cl` contracts multiply-add by default (`-ffp-contract=on`), so the fold may already use FMA. `cl` contracts only with `/fp:contract` and a target with FMA. `CompileOptions.cmake` has no `/fp:`, `/arch:` or `-ffast-math`.
- Trigonometry in `Rotator::asRotationMatrix` uses the C runtime and is not guaranteed identical across compilers.

Ruling (owner overrode the recommendation to pin contraction off): fused multiply-add is allowed deliberately, for speed.

- Contraction is enabled on both compilers: `clang-cl` with `-mfma` already contracts; W07.2 adds `/fp:contract` for `cl` in `cmake/CompileOptions.cmake`; the `cl` build already has an FMA-capable target (`/arch:AVX2` from Jolt), so the flag takes effect.
- The CPU fold is **not bit-identical across compilers**. This is documented where the fold is defined.
- Revisit only when determinism together with bit-perfect replication is required (W02.6, deferred). W02.6 would then need pinned FP flags, own or fixed trigonometry, and a state hash that covers `WorldPosition` bits. Jolt's own rule applies as well: cross-platform determinism needs the same precision setting everywhere (research source 15).
- The GPU path stays exact for whole-cell math because the cell size is a power of two (4.4).

## 14. Layering and names

- `WorldPosition`, `CellPosition`, `Location`, `Transform`, `worldCellSize`: the math bundle (L1; `Engine.Common/Math/` until the split).
- The ASL built-in function: `Engine.Accel.Lang` (`Ir/Builtin.hpp`, `BuiltinLowering` entry in `Ir/Spirv/SpirvFunctions.cpp`); the variant is an ASL `toggle`.
- The world mode setting and enum: `Engine.Config` and boot; `prepareTransition`: `Engine.Core`.
- Camera cell and offset per view: `SceneViewEye` in `Engine.Graphics.Scene`; instance, light and bounds writes: the scene models. `RenderSceneSystem` is in `Engine.Render.Scene`; it holds no origin under E.
- Physics region origin: `PhysicsSceneSystem` in `Engine.Physics.Scene`.
- No `void*`, no exceptions, no `*_detail` namespaces; constants camelCase (`worldCellSize`, `teleportDistance`).

## 15. Tests and measurements for W07.2

The golden video and the rebase spike of #89 are replaced (call 12). The tests store no reference data. Diff images are written only on failure.

| #89 "Done when" | Test | Where |
|---|---|---|
| 100 km world renders without jitter | 1. Function-tier GPU test of the ASL built-in against a CPU double reference: random positions up to about 10,000 km, error bound stated in the test. 2. `LargeWorld.WholeCellShiftIsBitIdentical`: shift the integer cell of both scene and camera by N after `toCell()` (cell += N, offset unchanged): frames are bit-identical. Precondition: the shift is applied to the integer cell after the split, or the test coordinates are dyadic; shifting a double position before the split rounds. 3. Shift by 100 km plus a fraction of a cell: per-pixel (or depth) difference within a tolerance. 4. Jitter: a 60-frame smooth camera path at 100 km against the same path at the origin; the second difference of projected marker positions stays below a pixel threshold | `Engine.Graphics.Gpu.Test` (function tier and the scene harness on `master`, commit `d82ba00ee`) |
| Cost of the cell part | 5. RelWithDebInfo, large-world against the cell part compiled out, in the same run; the ratio is recorded (W26.4 timestamps, W11.7 stats), not gated | GPU test harness, machine named |
| Jolt body at 100 km keeps the near-origin trajectory | Drop and roll a sphere at the origin and at 100 km with the region origin near it; positions match per step within tolerance. Control: region origin at 0 diverges, which documents the need | new `Engine.Physics.Test` bundle |
| `TransformBenchmark` before and after in the PR | `--gtest_also_run_disabled_tests --gtest_filter=TransformBenchmark.*`, before numbers on `master` (step 1), after numbers at the end | `Performance.Test`, RelWithDebInfo, machine named |

Unit tests: `WorldPosition` arithmetic and the rejected operations (requires-expression checks) in `Engine.Math.Test`; `toCell()` exactness for every `p` (including negative and tiny values; centred range) and whole-cell shifts of the integer cell; the fold at 100 km over three to eight levels, exact to 1e-9 m, in `Heliogrim.Test/HierarchyComponent.cpp`; fixed mode instance layout has no cell fields; `prepareTransition` takes no callback.

All numbers come from RelWithDebInfo or Profiling builds, with build type and machine. Values this design needs and does not have, each to be measured in W07.2: the fold delta (`TransformBenchmark`), the cost of the built-in per vertex per view (W07.2) and per instance in culling (W15.2), the offset error bound of test 1, and the tolerances of tests 3 and 4.

## 16. Migration order for W07.2

Each step builds the editor and `Heliogrim-AllTests` green and is reviewable alone.

| Step | Content | Tests green |
|---|---|---|
| 0 | Baseline build; the math files stay in `Engine.Common/Math/` (calls 10 and 11) | all |
| 1 | `TransformBenchmark` before numbers on RelWithDebInfo; `WorldPosition`, `CellPosition`, `worldCellSize` in the math folder with tests | `Engine.Math.Test` |
| 2 | `Location` widens to `dvec3`; `Transform` 48 bytes with `static_assert`; callers that need float get an explicit narrowing marked `shortcut:` until steps 5 to 7; `Structure<Transform>` location (`Transform.cpp:15`, `:32`) moves here (Builder's call) | all |
| 3 | The fold in double; `UniverseTransform`, `getUniverseLocation`, `getUniverseBasis`, `getRelativeMatrix`, `setRelativeLocationAndRotator`; tests at 100 km | `Heliogrim.Test` |
| 4 | Contraction flags (call 8): `/fp:contract` for `cl`, the fact documented at the fold | all |
| 5 | World mode setting and enum (calls 3, 6); `prepareTransition` (call 4) | `Engine.Core.Test` |
| 6 | The ASL built-in function in both variants, with the function-tier GPU test (test 1) | `Engine.Graphics.Gpu.Test`, `Engine.Accel.Lang.Test` |
| 7 | Render scene: instance `{ cell, offset }`, camera cell and offset per view, lights, cell bounds (call 13); shader layouts; tests 2 to 5 | `Engine.Graphics.Test`, `Engine.Graphics.Gpu.Test` |
| 8 | Physics: one region origin and the sphere test | `Engine.Physics.Test` |
| 9 | Editor: double input widget (call 15), property fields, spawn actions, fly camera | editor build, `Editor.Action.Test` |
| 10 | Serialisation: `Structure<math::dvec3>`, `Transform` writes `f64`, the step `0 -> 1` per type, `r1.bin` fixtures (call 9) | `Heliogrim.Test` fixtures |
| 11 | After numbers, fixed-mode measurements, removal of the `shortcut:` narrowings from step 2 | all |

Amended for now 2026-12-20 by the owner (OC-P2 = B of the W15.2 plan, [work rows W15.10 to W15.20](work.md)), until W07.2 lands: step 6 is split; its large-world variant of the built-in, with test 1, moves to W15.12 and runs before steps 1 to 5. Step 7 targets the GPU tables and the W15.12 seam instead of `staticInstancePool`. Until step 7 swaps its input, the render-model write is fed with today's float translation and cell 0, no mode setting exists, and the built-in exists in its large-world variant only; rulings 5 and 6 do not cover this interim state, and the owner accepted it explicitly.

## 17. Rulings (2026-12-16, 2026-12-17)

Owner rulings, recorded; not open. Call numbers are those of the owner review.

1. **Call 1 = E.** GPU stores `int3` cell plus `float3` offset per instance; the camera-relative position is computed per frame on the GPU through an ASL built-in (type/function; function in W07.2); no render rebase machinery. Cell size is a power of two. The cell part is compiled out for small or territorial games. Estimate, unverified: about 12 ALU operations per instance per view.
2. **Call 2 = A.** One origin per scene; moot under E, each view has its own camera cell and offset.
3. **Call 3 = B.** The mode is decided once at boot as an enum; no virtual call, no `std::function`.
4. **Call 4 = A.** A jump beyond `teleportDistance` (8 km, tuned by measurement) is one accepted hitch frame; `prepareTransition(target)` is a plain call that also feeds streaming prefetch.
5. **Call 5 = A.** `Location` widens to `dvec3`; `WorldPosition` is absolute only; only the fold converts; the CPU to GPU handoff is `WorldPosition` to `{ int3 cell, float3 offset }`.
6. **Call 6 = A.** One project setting drives the boot enum and the ASL built-in variant at cook; new projects default to large-world.
7. **Call 7 = A, deferred.** One physics region per `PhysicsSceneSystem`; moving and multiple regions are W34.1; no physics precision gain for long travel until then. `OriginPolicy` leaves W07.2; Q07.1's threshold applies only to W34.1 region moves.
8. **Call 8 = C.** Fused multiply-add allowed; contraction on both compilers; the CPU fold is not bit-identical across compilers; revisit with W02.6.
9. **Call 9 = B.** One registered step `0 -> 1` per concrete type, re-tag only; `r1.bin` fixtures; `@rev = 1`.
10. **Call 10 = C.** W07.2 starts inside `Engine.Common`; the split follows later (#75).
11. **Call 11.** The bundle is `Engine.Math`; the proposal's `Common.Math` is renamed at the split.
12. **Call 12 = A.** No stored video; five differential tests (section 15).
13. **Call 13 = A.** CPU bounds are `{ int3 cell, float3 min/max }`; cell size and the W40 leaf are one power-of-two constant.
14. **Call 14 = A.** Rotation stays `Rotator`.
15. **Call 15 = A.** W07.2 adds a minimal double input in the property editor (`PropertyServiceInit.cpp`).
16. **Cell convention, 2026-12-17.** Centred cells for both designs (`cell = nearbyint(p * invCellSize)`, offset in `[-size/2, size/2]`); stored cells are sticky until `|offset| > size/2 + cellMargin` (proposed 8 m); ownership keeps `ownershipMargin` (8 m).
17. **View reference cells (R1 = A, 2026-12-17).** Each view has a sticky reference cell (sticky rule of 4.4; ruling 21 sets its margin to `viewCellMargin`). Views whose reference cells lie within about 4 km (estimate) share one conversion (ruling 20 lowers this to 1 km). An instance's camera-relative transform changes only when the instance moves or its view's reference cell changes. The camera's offset to its reference cell is a per-view float uniform. Ray-tracing TLAS instances update only for moved instances or on a reference-cell change. This replaces the proposal "one conversion per frame relative to the main camera".

    Amended for now 2026-12-18 by [GPU-driven design OC9](gpu-driven-design.md#oc9-tlas-instance-buffer-b8-4-against-large-world-ruling-17-decided-a-for-now-2026-12-18): TLAS instance buffer rebuilt in full each frame (B8-4 kept).
18. **Cell packages keep absolute positions (R2 = A, 2026-12-17).** Cell packages keep absolute `f64` positions; the split happens at hydrate after the fold. The world partition design 7.1 no longer cooks positions relative to the cell. Relocatable or duplicable cells would be their own feature (named only).
19. **Physics region origin and Jolt precision (R3 = A, 2026-12-17).** The physics region origin is set at scene creation from the spawn point or the first viewer, not only by tests. W34.0 (Jolt float against double-precision build, measured) runs before W34.1 (moving regions); the W34.1 region work may become unnecessary. Owner: "measure; this is game-by-game": an MMO may use Jolt double precision, close-room shooters, platformers and other small games can shrink down. Jolt double is compile-time (`JPH_DOUBLE_PRECISION`), so it is a per-project build option in `cmake/Options.cmake`, aligned with the world mode setting of call 6.
20. **View sharing cap (Q1 = A, 2026-12-17).** Views whose reference cells lie within about 1 km share one conversion (ruling 17 said about 4 km; this replaces the figure). Hysteresis: a view joins a group below 1 km and leaves it above 1.5 km.
21. **Reference-cell change cost (Q2 = A, 2026-12-17).** Per-vertex conversion is the default: no rebuild, no spike. A per-instance camera-relative buffer only if W15.2 measures it faster; then the rebuild after a reference-cell change is spread over frames while the old reference cell is still precise (7.4: with `viewCellMargin` 128 m and cell size 256 m, the old cell stays within about 2^-15 m for 256 m of further travel). The TLAS is rebuilt or refitted every frame in dynamic scenes anyway (estimate, measured in W19.4 and W20.1).
22. **Lights (Q3 = A, 2026-12-17).** Lights are stored relative to the view's reference cell; the shader subtracts `cameraOffset`. A light is rewritten only when it changes or the reference cell changes.
23. **Physics region origin (Q4 = A, 2026-12-17).** The origin is an explicit scene-creation parameter. Default: the centre of the first loaded content's bounds. It is set before any body exists. This refines ruling 19: the spawn point or first viewer is the usual explicit value.
24. **World-anchored GPU caches (Q5 = A, 2026-12-17).** Caches are keyed in integer cell space (cell plus quantised offset); a view reference-cell change never invalidates a cache; caches load and unload with the W40 cell lifecycle. Per technique in 9.2: ray tracing, ray marching, radiance caching, virtual shadow maps, probes. Owner: "measure"; precision is game-by-game.

## 18. Builder's calls

- Names: `CellPosition`, `toCell`, `relativeTo`, `WorldCoordinateMode`, the ASL built-in names, `getUniverseBasis`, `getRelativeMatrix`, and whether the `world-position` varying is renamed.
- How `worldCellSize` reaches the shader (a per-world uniform; offsets are centred, 4.4).
- `cellMargin` (proposed 8 m, estimate; 4.4) and where the sticky re-split runs (CPU bounds and the view reference cell). `viewCellMargin` (128 m, ruling 21) is passed to the Builder's calls for view reference cells; the view group hysteresis is join below 1 km, leave above 1.5 km.
- `teleportDistance` (8 km, ruled; tuned by measurement) and where it is read: W34.1.
- Where `Structure<math::dvec3>` lives (beside `F32Vec3.cpp` proposed).
- The tolerances and pixel thresholds of tests 1, 3 and 4.
- How `Transform::asMatrix()` callers are rewritten after the audit (5).
- `Structure<Transform>`'s location (`Transform.cpp:15`, `:32`, `bit_cast` to `fvec3*`) moves into step 2 together with the `Location` widening, so the build stays green.
- The consumers table gains the editor fly camera (`Viewport.cpp:172-173`, `:677-678`) and `EditorSceneViewportPanel.cpp:101`, in step 9 with the root-motion rule (the float delta is widened).
- `SchemaFixtures.cpp:50` hard-codes `r0.bin`; W07.2 adds `r<N>` paths keyed by revision.

## Open checks

Not yet verified: the float step numbers and the shader field list (section 12) against `assets/shader`. Closed: ASL cannot express a built-in type (`BuiltinSigType` covers scalars, vectors and matrices, `Ir/Builtin.hpp:447`), but a built-in function with four parameters (`cameraRelative`) plus a `BuiltinLowering` entry in `SpirvFunctions.cpp` fits, and the cook-time variant is an ASL `toggle`.

## 19. Left for later

- int64-sector alternative, only if double is measured too slow (#89).
- GPU double emulation: not planned; the cell split avoids it (#89).
- `OriginPolicy`, moving and multiple physics regions: W34.1. Jolt double-precision build: measured in W34.0, which runs before W34.1; W34.1 may become unnecessary; Q34.1 (double precision if the cost is at most 10%) is answered by the W34.0 numbers; the choice is a per-project build option (ruling 19).
- GPU table layout at scale: W15.1.
- Shader paths that need an absolute position (triplanar, world-space noise, wind): cell-aware variants, W15.5 and W16.1 (7.5).
- Distorted spaces (curvature, portals, wrap-around, pocket spaces): named in 7.5, not built.
- Rotation as a quaternion (`quatf`, work page code design table): rotation stays `Rotator`; a change is its own work.
- Networking quantisation of `WorldPosition`: W56.1.
- Text form of the double location: W01.4.
- Deterministic mode and state hash: W02.6 (deferred).
- The math bundle split and the `Common.Math` rename: module-splits run (#75).
