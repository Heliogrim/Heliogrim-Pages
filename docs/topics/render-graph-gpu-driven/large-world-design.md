# Large-World Coordinates (Design)

**Status**: design, draft 2026-12-03, waiting for owner acceptance. Work chunk [W07.1](work.md) (issue [#89](https://github.com/Heliogrim/Heliogrim-Engine/issues/89), system S07). Implementation is W07.2. Code read on `master` `54e630cc8`; render graph v2 scene inputs read on `feat/render-graph-v2` (PR #343, not merged).

Markers: **Decided** = owner ruling (work page Decisions table, or a settled design named here). **Proposal** = this document's call, open to correction. **Owner call** = listed at the end with a default. **Builder's call** = left to the implementer.

## 1. Intent

World positions are `float` today. At 100 km a float step is 7.8 mm, so meshes jitter and physics drifts. This design makes positions `double` on the CPU and keeps the GPU in `float` by rendering relative to a render origin near the camera.

Binding rulings (verbatim):

- **Q07.1 (Decided)**: "Per-cell origin once S40 exists, fixed 1 km threshold until then. Large-world adoption is the primary focus, but small-scale games must run without the overhead: the design includes a fixed-origin project mode in which rebasing never triggers and the camera-relative path costs nothing beyond the double-precision storage."
- **Q07.2 (Decided)**: "Per-region offset first; the Jolt double-precision build is evaluated in W34.0."
- **#89**: "Coordinate conventions stay X right, Y up, Z forward." "Shaders never see doubles."
- **Serialisation (Decided)**: the binary format of the [serialisation design](../serialization-and-reflection/serialization-design.md) revision 3 is settled. A type's revision is the count of its registered migration steps; `@rev` is written only when above 0; there are no per-type version statics.
- **Render graph v2 (Decided)**: the [render graph v2 design](render-graph-v2-design.md) (accepted 2026-11-25) is settled. The camera-relative scene fits its scene inputs and does not change the graph API.

Covered now (#89): types, transform fold, render-scene rebasing, physics and audio consumers, serialisation.
Left for later (#89): int64-sector alternative (only if double is measured too slow), GPU double emulation (not planned; camera-relative avoids it).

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
| Build flags (`cmake/CompileOptions.cmake`) | no `/fp:`, no `-ffast-math`, no `/arch:` | |

Float step sizes: 0.06 mm below 1 km, 0.12 mm below 2 km, 1 mm below 16 km, 7.8 mm below 131 km. Double at 100 km: about 1.5e-11 m.

## 3. The math bundle and the split

**What W07 needs from a math bundle.** One bundle in layer L1 that holds the whole `Engine.Common/Math/` folder (27 files: `Vector`, `Matrix`, `Quaternion`, `Location`, `Rotator`, `Transform`, `Bounding`, `BuildIn.hpp` and the rest) and the new `WorldPosition.hpp`. It depends on `Engine.Common` only (types, `Wrapper.hpp`) plus the textual macro header `Engine.Serialization/Access/__fwd.hpp` that `Transform.hpp` already includes. About 29 modules import it (count from the [C++ modules design](../quality-and-process/cxx-modules-design.md), split proposal item 2). `Engine.Math.Test` already exists and tests the math headers.

**How it relates to the Common.Math proposal.** The [C++ modules design](../quality-and-process/cxx-modules-design.md) proposes `Engine.Common.Math` from the same folder (item 2: "No header of Reflect, Core, Event, Scheduler, Async, Serialization, Resource.Archive, Config or Filesystem names a math type"). The parked module-splits run (issue #75) has done it as two commits on its branch (`e4c938965` moves the folder, `a8f54997f` makes the module; `Math/Hash.hpp` becomes `Engine.Common/Hash/Combine.hpp` and stays in Common). That is the same move W07.2 needs. Only the name differs: the work page says `Engine.Math`, the proposal says `Engine.Common.Math`.

W07.2 is written so either order works: every W07.2 step names "the math bundle". Step 0 is either the split itself or nothing. Owner calls 1 and 2.

## 4. Types

### 4.1 `WorldPosition` (Proposal)

An absolute position in universe space, stored as `dvec3`. A distinct class, not an alias of `dvec3`, because:

- the compiler then rejects `position + position` and passing a world position where a float offset or a local translation is expected;
- every narrowing to float has one name and one place, so a review can find it;
- an alias would let `dvec3` arithmetic leak everywhere and hide the conversion points.

| Operation | Result | Allowed |
|---|---|---|
| `WorldPosition - WorldPosition` | `dvec3` (offset, double) | yes |
| `WorldPosition + dvec3`, `WorldPosition - dvec3` | `WorldPosition` | yes |
| `WorldPosition + fvec3` | `WorldPosition` (the float offset is widened first) | yes |
| `WorldPosition + WorldPosition` | none | no (deleted) |
| scalar `*`, `/` | none | no |
| `==`, `!=` | `bool` | yes |
| `relativeTo(ref<const WorldPosition> origin_) -> fvec3` | `float(this - origin_)`: the subtraction runs in double, then one rounding | yes, the only float exit |
| `explicit WorldPosition(dvec3)`, `asDouble() -> cref<dvec3>` | | yes, explicit only |

A position-minus-position result stays `dvec3`; the caller narrows it when it knows the offset is small. No implicit conversion to or from `Location`, `fvec3` or `dvec3`.

### 4.2 `Location` (Proposal, owner call 3)

`Location` keeps its meaning: the translation of a `Transform`, in the parent's space (for a root, in universe space). It widens to `dvec3`: `math_type = dvec3`, `into()` returns `cref<dvec3>`. The local translation of a child is usually small, but a child may sit far from its parent (a level root at 0 and actors 100 km away), so it needs double too.

`WorldPosition` and `Location` stay separate types: a `Location` is relative to a parent, a `WorldPosition` is absolute. The fold (section 6) is the only place that turns one into the other.

### 4.3 Conversion points to float

Every narrowing is `WorldPosition::relativeTo(origin)`, called in exactly these places:

| Where | Origin |
|---|---|
| render scene models writing instance data, lights, bounds | render origin (section 7) |
| `SceneViewEye` building the view matrix | render origin |
| physics collision models writing Jolt bodies | physics region origin (section 9) |
| audio models pushing emitter positions | listener position |
| navigation queries | navmesh region origin |
| editor picking and gizmos | render origin |

## 5. `Transform`

**Proposal**: `Transform { Location _location /* dvec3 */; Rotator _rotator /* float */; Vector3f32 _scale }`. Rotation and scale stay float, as they are today.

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
- `getUniverseMatrix()` is replaced by `getRelativeMatrix(ref<const WorldPosition> origin_) -> fmat4`: basis plus `location.relativeTo(origin_)`. All current callers are render or benchmark code and have an origin.
- `getUniverseLocation()` returns `WorldPosition`. `setRelativeLocationAndRotator` takes a `WorldPosition` for the outer location and computes `inverse(parent.m) * (outer - parent.t)` with the difference in double.

### 6.2 Where precision is lost today

1. `accumulate`: `acc.t` is `fvec3`, so every level rounds the running universe translation to float (7.8 mm at 100 km).
2. `asMatrix(acc)` and `getUniverseMatrix()`: the universe translation goes into a float matrix that is then uploaded as is.
3. `Location` itself: authored positions far out are stored rounded.
4. Consumers: `BoxShapeCollisionModel` builds `JPH::Vec3` from the float universe location; `SceneViewEye` builds `T(-eye)` in float.

### 6.3 Cost

Per level: 3 double adds and 9 double multiply-adds more than today; the trigonometry (one rotation matrix per level) is unchanged and dominates. `TransformBenchmark` (depth 1, 4, 8) measures it before and after on RelWithDebInfo (section 15). No number is claimed here.

## 7. Camera-relative render scene

### 7.1 Where the conversion sits (Proposal)

The UE5 large-world documentation (Epic, "Large World Coordinates Rendering in Unreal Engine 5", UE 5.4+, opened in full 2026-12-01, [research](research.md) source 14) recommends switching to camera-relative translated world space as early as possible, where plain float is safe. Here the earliest point is the scene mirror: the render scene models convert when they write render data. Everything after that point is float and relative to the render origin.

Terms:

- **Render origin** `O`: a `WorldPosition` owned by the render scene (`RenderSceneSystem`), the work page's `CameraOrigin`. It moves only on a rebase.
- **Render-relative**: `p.relativeTo(O)`, a float vector. The camera stays within about 1 km of `O` (section 8), where float steps are below 0.12 mm.

```hg-diagram
flowchart LR
    ACS["HierarchyComponent<br/>Transform (double translation)"] --> FOLD["getUniverseTransform<br/>fold in double"]
    FOLD --> MODEL["Scene models<br/>relativeTo(O)"]
    ORIGIN["Render origin O<br/>(RenderSceneSystem)"] --> MODEL
    ORIGIN --> EYE["SceneViewEye<br/>view = R * T(-(eye - O))"]
    MODEL --> INST["sceneInstances<br/>float model matrices"]
    MODEL --> SIDE["CPU side array<br/>WorldPosition per instance"]
    EYE --> INPUTS["SceneInputs<br/>view, projection"]
    INST --> GRAPH["Render graph v2<br/>(unchanged API)"]
    INPUTS --> GRAPH
```

### 7.2 What the render data holds

| Data | Today | After |
|---|---|---|
| `SceneInputs.view` | `R * T(-eye)`, float | `R * T(-eye.relativeTo(O))` |
| `SceneInputs.projection` | unchanged | unchanged |
| `SceneInputs.lightDirection` | direction | unchanged (a direction has no origin) |
| `sceneInstances` (`staticInstancePool`) | float universe model matrices | float model matrices with translation `relativeTo(O)` |
| `staticAabbPool` | universe AABBs | render-relative AABBs |
| point light positions (`PointLightModel`) | universe | render-relative |
| shadow cascades | built from the view | built from the relative view (follows) |
| sky | camera-centred | unchanged |
| new: per-instance `WorldPosition` side array in `RenderSceneSystem` | none | 24 bytes per instance, written with the instance; read only by a rebase |

**Render graph v2 fit.** `SceneInputs` keeps its fields and meanings ("view" is still the view the shaders use). A rebase swaps the `sceneInstances` buffer (7.3). Per the v2 design section 5.3 an import's description is fixed at compile and only a description change recompiles; a new handle with the same description is bound per frame through the import map, and `SceneViewSource` already bumps its per-import serial when a handle changes. So a rebase costs no recompile and no graph API change. The conversion sits in `Engine.Graphics.Scene(.Model)`, upstream of both the legacy renderer and v2, so it does not depend on PR #343 merging first.

### 7.3 Rebuild on a rebase (Proposal)

Patching float translations by a float delta would add a rounding per rebase and drift. A rebase therefore recomputes every translation from the double side array: `t_new = worldPos[i].relativeTo(O_new)`.

1. The policy proposes `O_new` (section 8). The render scene opens a rebase with epoch `e + 1`.
2. A second instance buffer is filled at `O_new`, spread over frames: at most `rebaseInstancesPerFrame` instances per frame (Builder's call, tuned to the budget). Rotation and scale columns are copied, translations recomputed.
3. While the rebase is open, a model update writes both buffers: the live one at `O`, the new one at `O_new`.
4. When the new buffer is complete, the swap happens at a frame boundary: `O = O_new`, the view, lights, AABBs and the `sceneInstances` handle all change in the same frame. No frame mixes two origins.
5. The old buffer is released after the frames in flight retire (v2's delayed release).

Memory: one extra instance buffer while a rebase is open (64 bytes per instance with today's `mat4`). Builder's call: it is allocated at the live buffer's capacity, so the import description is unchanged (render graph v2 design 5.3).

### 7.4 Seam to W15.1 (named, not designed)

W15.1's `GpuSceneTables` holds `Instance { cameraRelativeTransform: mat4x3f, ... }` (work page). The seam it consumes from W07:

- the render origin `O` and a rebase event `{ O_old, O_new, epoch }`;
- the per-instance `WorldPosition` side array as the double source of every relative transform;
- the rule that a rebase recomputes from double, never patches by a float delta.

How W15.1 uploads and spreads a rebase for a million instances (upload rings, dirty ranges, a translation-only column) is W15.1's design.

## 8. Rebasing policy

### 8.1 The origin policy seam (Proposal)

```cpp
// Engine.Core: which origin is right for a viewer. Asked once per frame by each consumer that owns an origin.
class OriginPolicy {
public:
    virtual ~OriginPolicy() = default;
    // none: keep the current origin.
    [[nodiscard]] virtual Opt<WorldPosition> propose(ref<const WorldPosition> current_, ref<const WorldPosition> viewer_) const noexcept = 0;
};
```

- It lives in `Engine.Core` (universe and world), not in graphics: S40 implements it from the world partition without depending on graphics, and the render scene only consumes it. The mechanism that owns the render origin and runs the rebase stays in the render scene (`RenderSceneSystem`).
- Implementations: `FixedOriginPolicy` (section 10), `DistanceOriginPolicy` (now), `CellOriginPolicy` (S40, later). The universe holds one policy, chosen at universe creation from the project setting.

### 8.2 Fixed 1 km threshold now (Decided, Q07.1)

`DistanceOriginPolicy` with `originThreshold = 1000 m` and `originSnap = 128 m` (Builder's call):

- propose when `|viewer - current| > originThreshold` (distance in double);
- the proposed origin is the viewer position snapped to the `originSnap` grid.

**Hysteresis.** After a rebase the viewer is within `originSnap * sqrt(3) / 2` (about 111 m) of the new origin. The next proposal needs at least about 889 m of travel, so a viewer that oscillates around the threshold cannot trigger repeated rebases.

**Teleport.** If the viewer is more than `teleportDistance` (Builder's call, 8 km proposed; float steps reach 1 mm at 16 km) from `O`, the spread rebuild of 7.3 would render several frames far from the origin. The rebuild then runs within one frame as a hitch, which is outside the "no spike" requirement (owner call 8).

### 8.3 Per-cell origin once S40 exists (Decided, Q07.1)

`CellOriginPolicy` proposes the origin of the cell that holds the viewer (cell size per Q40.1, default 256 m fixed cells, not yet decided by W40.1). It proposes only when the viewer has left the current origin's cell by more than a margin, which is the same hysteresis idea. It replaces `DistanceOriginPolicy` through the same seam; nothing in the render scene changes. W40.1 designs the cell grid.

### 8.4 What "no instance moves visibly and no spike above the budget" requires

| Requirement | How |
|---|---|
| No instance moves | All origin-relative data switches in the same frame (7.3 step 4); translations are recomputed from double, so the image before and after the swap differs only by float rounding below 0.12 mm |
| No partial frame | The frame that swaps reads only the new buffer; frames in flight keep the old one |
| No spike | The rebuild is spread over frames with a per-frame instance budget; the swap itself is a handle change and a few uniforms; no recompile (7.2) |
| Budget | 16.6 ms at 1440p on the RTX 4070 baseline (Q15.1) |
| Deferred work | Instance rebuild (spread); physics, audio and navigation are not touched by a render rebase, they own their own origins |

## 9. Consumers

| Consumer | Reads | Conversion sits in | Change | Owner package |
|---|---|---|---|---|
| Physics (Jolt, float build) | float relative to the physics region origin | `BoxShapeCollisionModel`, `SphereShapeCollisionModel` (`create`, `update`, `readback`) | per Q07.2 (Decided): "Per-region offset first; the Jolt double-precision build is evaluated in W34.0." `PhysicsSceneSystem` holds a region origin (`WorldPosition`); writes use `relativeTo(regionOrigin)`, readback adds it back | W07.2 (one region); W34.0 (Jolt double build evaluation), W34.1 (regions, moves) |
| Audio | listener-relative float | the audio scene models when they push to the command queue | positions are pushed as `emitter.relativeTo(listener)`; the audio thread never sees world positions. `Engine.Audio` has no emitter or listener yet, so W07.2 changes nothing in code and the audio runtime work adopts the rule | audio runtime (`AudioSceneSystem` proposal) |
| Navigation (recastnavigation, detail-mesh cache patch, W37.0) | float relative to a navmesh region origin | the engine wrapper around Detour queries and tile builds | tiles built relative to a region origin; query inputs `relativeTo(regionOrigin)`, results widened back | W37.1 |
| Picking | render-relative float | the editor viewport | rays are built from the relative view; a hit becomes `O + fvec3(hit)` | S44 (editor viewport) |
| Editor gizmos and viewport | render-relative float | the gizmo renderer and drag code | gizmos draw and drag in render-relative space; the resulting move is applied as a `WorldPosition` | S44; W07.2 changes `PropertyServiceInit.cpp` (location fields become double) and the `Editor.Scene.Actions` spawn actions (take `WorldPosition`) |
| Camera | `WorldPosition` | `SceneViewEye::updateView` | the eye keeps a `WorldPosition`; the view matrix is relative to `O`; `universeToView` and siblings take `WorldPosition` | W07.2 |
| Networking and replication quantisation | named only | | | W56.1 |
| Animation root motion | float local delta | where root motion is applied to the actor | `WorldPosition + fvec3(delta)`; deltas never accumulate in float world space | animation work (S30 area) |
| Editor fly camera (builder's call) | `WorldPosition` | `Viewport.cpp:172-173`, `:677-678`; `EditorSceneViewportPanel.cpp:101` | the float delta is widened, as for root motion; step 5 | W07.2 |
| Culling and bounds | render-relative float | render scene AABBs (`staticAabbPool`) | CPU render bounds become relative; local `Bounding` on `HierarchyComponent` is unchanged; CPU spatial queries for interest and picking store cell-relative or double bounds | W07.2 (render AABBs); W15.1 (GPU culling bounds); [bounding volumes](../actors-and-scene/bounding-volumes.md) work for CPU queries |

## 10. Fixed-origin project mode (Q07.1)

### 10.1 Selection (Proposal, owner call 4)

A project setting `worldOrigin = fixed | rebasing`, read once at universe creation and immutable for the session. `fixed` installs `FixedOriginPolicy`. Large-world adoption is the primary focus, so new projects default to `rebasing`; small-scale projects set `fixed`.

### 10.2 Proof sketch: rebasing never triggers

1. A rebase starts only from a proposal of the universe's `OriginPolicy` (8.1); there is no other entry, teleports included (8.2 runs through the same proposal).
2. `FixedOriginPolicy::propose` returns none for every input.
3. The policy is fixed for the session (10.1).

So `O` stays at the universe origin for the session and no rebase opens.

### 10.3 Proof sketch: nothing beyond double storage

With `O = 0` the relative path is:

- `relativeTo(O)`: a double subtraction of zero and one narrowing to float. The narrowing is needed anyway because the stored translation is double; the subtraction is one add per component.
- The per-instance `WorldPosition` side array exists only to serve rebases, so it is not allocated in fixed mode.
- The second instance buffer of 7.3 is never allocated.
- Per frame: one `propose` call that returns none.

What remains is the double storage itself (`Transform` 36 to 48 bytes) and the double fold (section 6), which the ruling accepts.

### 10.4 Measurement

On RelWithDebInfo, same machine, recorded with build type and machine:

- `TransformBenchmark` on `master` (float) versus W07.2 in fixed mode: the delta is the double fold only.
- A render-scene write microbenchmark (model `update` for N instances): fixed mode versus the `master` float path. Acceptance: the difference is within run-to-run noise beyond the fold.
- Frame time of the editor test scene in fixed mode versus `master`, within noise.

Fixed mode keeps float precision limits: content far from the origin jitters by design. A warning when content lies beyond a distance is left for later.

## 11. Serialisation

### 11.1 Which types change

- `math::Transform` is a value struct. Its structure writes `location` as three `f64` instead of `f32` (a new `Structure<math::dvec3>` next to `F32Vec3.cpp`). `rotator` and `scale` stay `f32`.
- The types that hold a `Transform` hold it through `HierarchyComponent`'s structure (`localTransform`), so every concrete component derived from `HierarchyComponent` is affected.
- No layout stream changes: no layout holds a `Transform` (section 5), and the archetype layout hash stays the same.

### 11.2 The step (Q-017, owner call 5, no default)

Issue #89 says "Serialisation of positions as doubles with a version bump (S01)". It predates revision 3 of the [serialisation design](../serialization-and-reflection/serialization-design.md). Its section 4.1 says the opposite for this case: under "Most changes need no version", the row "integer widened, `float` to `double` | accepted by R6". Its R6 row says "lossless integer and float widening is accepted". R6 widening of `eFloat` to `eDouble` is built (`StructureSlotBase::readFloat`). So an `r0` record with a float location loads into the double translation with no step.

A migration step here would change no bytes: it only re-tags a float as a double, which R6 already does on read. This design does not decide it. Options:

- **(a) No step**, relying on R6 widening. Every concrete type stays at revision 0.
- **(b) One registered step `0 -> 1`.** Per the value-struct rule ("Value structs never carry `@rev`. A change to one is a change of every type that holds it."), each concrete type that holds a `HierarchyComponent` registers it. All call one shared bytes function that rewrites `localTransform.location` from `f32` to `f64`. The registry check (contiguous `0..n-1`) holds. `@rev = 1` is written. New fixtures `r1.bin` are added beside `r0.bin`.

Costs of (a):

- Old files keep `f32` translations until they are re-saved.
- A re-save writes `f64`.
- Mixed `f32` and `f64` packages are valid.
- The layout path is unaffected: no `Layout<T>` holds a translation (`HierarchyComponent`'s field list is empty), so the layout hash and plan stay the same. Widening exists only on the structured path.

Finding: under (a) the revision stays 0 while the bytes change. `CurrentSavesByteIdentical` (`SchemaFixtures.cpp:445-459`) then fails for every `HierarchyComponent` holder. The fixtures cannot be regenerated without breaking section 11 of the serialisation design, because the generator never overwrites (`SchemaFixtures.cpp:402-412`). Option (b) keeps section 11 intact. The conflict is general: serialisation design 4.1 ("widening needs no version") and the byte-identical current-revision test conflict for any widening, not only this one. This design names the conflict and does not resolve it.

The plan keeps this choice in one task, so either option swaps in without touching the other tasks.

### 11.3 Fixtures and tests

- `Heliogrim.Test/fixtures/serialization/<Type>/r0.bin` stay and must load (either path).
- A fixture with a location at 100 km round-trips bit-exact in double.
- A float-era record at 100 km loads with the float value widened (no recovery of lost precision is claimed).
- The text form (W01.4, not accepted yet) gets the same field as a double; it is only named here.

## 12. Shaders

**Confirmed**: no shader under `assets/shader/**` uses `double`, `dvec`, `dmat` or `f64`, and W07.2 adds none ("Shaders never see doubles"). The fields that become render-relative:

| Shader input | Fields | Becomes |
|---|---|---|
| `view` uniform (`VertexCamera` in `spec/defined.static.asl`, `spec/defined.skeletal.asl`; `camera` in `brdf/brdf.vs.asl`, `skybox/sky.vs.asl`, `shared/lighting.brdf.asl`) | `mvp`, `view` | relative to `O` (`proj` unchanged) |
| `model` storage (`VertexInstance`, `model`) | `model[]` | translation relative to `O` |
| `lights` storage (`shared/lighting.brdf.asl`) | `GlslLight.position` | relative to `O` (`direction`, `luminance` unchanged) |
| `view` storage (`shadow/shadowDir.vs.asl`) | `cascadeViewProj[4]` | built from the relative view |
| varying `world-position` | | now render-relative (the name stays; a rename is Builder's call) |
| unchanged | `bones` (`VertexBones.list`, model-local), `cubeGen` `mvp[6]` (IBL generation), UI push constants, BRDF LUT generation | |

Future shader paths that need absolute world position (triplanar or world-space noise) must not read the relative position, because it shifts on a rebase. They are left for W16.1 (materials) and named in section 17.

## 13. Determinism

- The fold uses only `+` and `*` in double. With no contraction into FMA and the same operation order, results are bit-identical across compilers.
- Build today: no `/fp:` flag, so `cl` uses `/fp:precise`; no `/arch:` flag, so the x64 target has no FMA instructions and neither `cl` nor `clang-cl` can contract. No `-ffast-math`.
- Risks: adding `/arch:AVX2` or `-mfma` lets `clang-cl` contract (`-ffp-contract=on` is its default), and `cl` with `/fp:contract`. Trigonometry in `Rotator::asRotationMatrix` uses the C runtime and is not guaranteed identical across compilers.
- What W02.6 (deferred by the owner) would need, named only: pinned FP flags in `CompileOptions.cmake` (`/fp:precise` plus `-ffp-contract=off` for `clang-cl`), a review rule for `/arch` changes, own or fixed trigonometry, and a state hash that covers `WorldPosition` bits. Jolt's own rule applies too: cross-platform determinism needs the same precision setting everywhere (research source 15).

## 14. Layering and names

- `WorldPosition`, `Location`, `Transform`: the math bundle (L1).
- `OriginPolicy` and its fixed and distance implementations, the project setting: `Engine.Core`.
- Render origin, side array, rebase: `RenderSceneSystem` in `Engine.Graphics.Scene` (in loop, so "...SceneSystem"; nothing here is a Service).
- Physics region origin: `PhysicsSceneSystem` in `Engine.Physics.Scene`.
- No `void*`, no exceptions, no `*_detail` namespaces; constants camelCase (`originThreshold`, `originSnap`, `teleportDistance`, `rebaseInstancesPerFrame`).

## 15. Tests and measurements for W07.2

| #89 "Done when" | Test | Where | Needs the owner |
|---|---|---|---|
| 100 km world renders without jitter, matches the near-origin reference within tolerance | Render one scene at the origin and the same scene and camera at (100 km, 0, 100 km); compare images within tolerance. Then a camera path in 1 mm steps at 100 km: consecutive frames match the near-origin path frame for frame | `Engine.Graphics.Gpu.Test` (GPU test harness) | the golden video review |
| Jolt body at 100 km keeps the near-origin trajectory | Drop and slide a body at the origin and at 100 km with the region origin near it; positions match per step within tolerance. Control: region origin at 0 diverges, which documents the need | `Engine.Physics` test bundle (Builder's call which) | no |
| Rebase without visible move or spike | Scripted camera crossing the 1 km threshold over a scene of N instances; per-frame CPU and GPU time recorded, maximum below 16.6 ms; the frame before and after the swap match within tolerance | GPU test harness plus a frame-time capture | the editor run |
| `TransformBenchmark` before and after in the PR | `--gtest_also_run_disabled_tests --gtest_filter=TransformBenchmark.*`, before numbers on `master` (step 1), after numbers at the end | `Performance.Test`, RelWithDebInfo, machine named | no |

Unit tests: `WorldPosition` arithmetic and the rejected operations (requires-expression checks) in `Engine.Math.Test`; the fold at 100 km over three to eight levels, exact to 1e-9 m, in `Heliogrim.Test/HierarchyComponent.cpp`; fixed mode never rebases over a long camera path; the distance policy's hysteresis.

All numbers come from RelWithDebInfo or Profiling builds, with build type and machine. Values this design needs and does not have, each to be measured in W07.2 on RelWithDebInfo: the fold delta (`TransformBenchmark`), the rebase cost per instance (time to fill the second buffer for N instances, divided by N), and from that `rebaseInstancesPerFrame`.

## 16. Migration order for W07.2

Each step builds the editor and `Heliogrim-AllTests` green and is reviewable alone.

| Step | Content | Tests green |
|---|---|---|
| 0 | Math bundle: the split itself, or nothing if the module-splits run landed (owner call 1) | all |
| 1 | `TransformBenchmark` before numbers on RelWithDebInfo; `WorldPosition` in the math bundle with its tests | `Engine.Math.Test` |
| 2 | `Location` widens to `dvec3`; `Transform` 48 bytes with `static_assert`; callers that need float get explicit `relativeTo` with a zero origin, marked `shortcut:` until steps 4 and 5; `Structure<Transform>` location (`Transform.cpp:15`, `:32`) moves here (builder's call) | all |
| 3 | The fold in double; `UniverseTransform`, `getUniverseLocation`, `getRelativeMatrix`, `setRelativeLocationAndRotator`; tests at 100 km | `Heliogrim.Test` |
| 4 | `OriginPolicy` (fixed, distance) and the project setting; render origin, side array and rebase in `RenderSceneSystem`; `SceneViewEye` relative view; models, lights and AABBs relative; the 100 km and rebase harness tests | `Engine.Graphics.Gpu.Test` |
| 5 | Consumers: physics region origin and the Jolt 100 km test; editor property fields and spawn actions | physics tests, editor build |
| 6 | Serialisation: `Structure<math::dvec3>`, `Transform` writes `f64`, fixtures; with or without the step per Q-017 (owner call 5); the plan keeps this choice in one task | `Heliogrim.Test` fixtures |
| 7 | After numbers, fixed-mode measurements, removal of the `shortcut:` narrowings from step 2 | all |

## 17. Owner calls

1. **Math split order.** Default: W07.2 waits for the module-splits run (issue #75), which already has the folder move and module as commits, so the folder moves once. Alternatives: W07.2 does the split itself as step 0, and the module-splits run drops its math commits; or W07.2 starts with steps 1 to 3 inside `Engine.Common` and the split follows.
2. **Bundle name** (settled by ruling, open to owner objection: W07.2 Done-when "`Engine.Math` is its own bundle"). Default: `Engine.Math` (work page, L1). Alternative: `Engine.Common.Math` (C++ modules design proposal and the module-splits branch).
3. **Translation type in `Transform`.** Default: `Location` widens to `dvec3` and keeps "translation in the parent's space"; `WorldPosition` is only absolute. Alternatives: `Transform` holds a `WorldPosition` (work page code design table), which calls a child's parent-relative translation a world position; or a raw `dvec3`.
4. **Fixed-origin mode selection.** Q07.1 says "a fixed-origin project mode". That settles two things: the mode exists, and it is set per project. It leaves open how the mode is selected (a setting read at boot, or compile time) and whether it can change after content exists. Default: a project setting read at boot (immutable for the session, 10.1). Alternatives: a compile-time switch (removes even the per-frame call, but needs two engine builds); a run-time toggle (needs a full rebuild of render data on change).
5. **Serialisation step (Q-017, no default).** Issue #89 says "Serialisation of positions as doubles with a version bump (S01)" (it predates revision 3). Serialisation design 4.1 says widening needs no version (R6). Options: (a) no step, relying on R6 widening, which fails `CurrentSavesByteIdentical` and cannot be fixed without breaking section 11; (b) one registered step `0 -> 1` with new `r1` fixtures, which keeps section 11 intact. Details and costs in 11.2.
6. **Render origins per scene.** Default: one render origin per render scene, following the primary view; other views of the same scene render relative to it. Alternative: an origin per view (needs per-view instance data or per-view offsets; far-apart views, such as split-screen or a second editor viewport 100 km away, then stay precise).
7. **Rebase rebuild.** Default: spread into a second instance buffer, swap at a frame boundary (7.3). Alternative: rewrite all instances in one frame (no extra memory, a spike that grows with instance count).
8. **Teleport.** Default: beyond `teleportDistance` (8 km proposed) the rebuild runs in one frame, an accepted hitch outside the spike requirement. Alternative: always spread, rendering far from the origin for a few frames.
9. **Physics region in W07.2.** Default: one region per `PhysicsSceneSystem`, its origin set once at scene creation from the origin policy's first proposal; moving and multiple regions are W34.1. Alternative: the region follows the render origin's proposals, re-placing every body on a move.

## 18. Builder's calls

- Names: `OriginPolicy`, `FixedOriginPolicy`, `DistanceOriginPolicy`, `relativeTo`, `getRelativeMatrix`, and whether the `world-position` varying is renamed.
- `originSnap` (128 m proposed), `teleportDistance` (8 km proposed), `rebaseInstancesPerFrame` (from the measured rebase cost).
- Where `Structure<math::dvec3>` lives (beside `F32Vec3.cpp` proposed).
- The test bundle for the Jolt trajectory test and the image tolerances.
- How `Transform::asMatrix()` callers are rewritten after the audit (5).
- Builder's call: `Structure<Transform>`'s location (`Transform.cpp:15`, `:32`, `bit_cast` to `fvec3*`) moves into migration step 2 together with the `Location` widening, so the build stays green.
- Builder's call: the rebase swap buffer is allocated at the live buffer's capacity, so the import description is unchanged (render graph v2 design 5.3).
- Builder's call: the consumers table gains the editor fly camera (`Viewport.cpp:172-173`, `:677-678`) and `EditorSceneViewportPanel.cpp:101`, in step 5 with the root-motion rule (the float delta is widened).
- Builder's call: `SchemaFixtures.cpp:50` hard-codes `r0.bin`; W07.2 adds `r<N>` paths.

## Open checks

Not yet verified: the D:42 float step numbers, and the shader field list (section 12) against `assets/shader`.

## 19. Left for later

- int64-sector alternative, only if double is measured too slow (#89).
- GPU double emulation: not planned; camera-relative avoids it (#89).
- `CellOriginPolicy`: with S40 after W40.1.
- Jolt double-precision build: evaluated in W34.0; multiple and moving physics regions: W34.1.
- GPU table layout and rebase upload at scale: W15.1.
- Shader paths that need absolute world position (triplanar, world-space noise): W16.1.
- Rotation as a quaternion (`quatf`, work page code design table): rotation stays `Rotator` in W07; a change is its own work.
- Networking quantisation of `WorldPosition`: W56.1.
- Fixed-mode warning for content far from the origin.
- Text form of the double location: W01.4.
- Deterministic mode and state hash: W02.6 (deferred).
