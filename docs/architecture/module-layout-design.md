# Module Layout (Design)

**Status**: implemented. Design draft 2026-11-21; the layered conversion followed it and merged 2026-11-24 (now on `master`) as PR [#233](https://github.com/Heliogrim/Heliogrim-Engine/pull/233) (`286b99d2`). It restructures bundles so the header-level include
graph is acyclic and every bundle can become a module. Phase 1 of the [C++ modules design](../topics/quality-and-process/cxx-modules-design.md)
needs that; phase 2 (hand-written named modules) needs it even more.

**Origin**: owner brainstorm of 2026-11-20/21 on `feat/cxx-modules` (head `16e54e04`). Decisions marked **(owner)**
were made there. **(proposed)** marks the author's calls, open to change on review. The cycle analysis is reproduced by
`tools/bundle-cycles.py` in the engine checkout (untracked), described
in [Checker](#checker).

## Why

After layers 1–6, 30 bundles are modules, and 86 are not. 37 of those 86 form one strongly connected component of
header includes, so none of them can become a module on its own. The knot sits in `Heliogrim`:

- `Heliogrim` links about 95 engine bundles, and none of them link it back.
- Even so, about 25 engine bundles include `Heliogrim/...` headers, 11 of them from headers:
  ACS, Serialization, Scene, Scene.Game, Scene.Preview, Scene.Support, Level, Reflow, Reflow.Attributes, Assets.Type,
  Storage.System.

The cause is structural. Actors and components are the engine's own data. The scene systems and the render and physics
models consume the bases and the prebuilt kinds (`StaticGeometryComponent`, `CameraComponent`, …) by name and own the
component-to-model mapping. Those types were filed under the facade, so the engine had to reach up for its own core
types. Two more knots, a data cycle (assets/resources/storage) and a graphics cycle (17 bundles), sit behind it.

## How game code uses the engine

- **(owner)** A game project links `Heliogrim::Heliogrim` and gets every engine system transitively. Startup goes
  through the main helpers' hooks. Gameplay is written against `::hg::` types. `Engine.Common` already exposes its
  vocabulary in `::hg::`.
- **(owner)** With modules, `import Heliogrim;` is the paved road. Finer imports (`import Engine.ACS;`,
  `import Heliogrim.Actors;`) are equally short and allowed. Imports no longer steer anyone towards the facade; depth
  of the names does.
- **(owner)** Internals stay reachable. A knowledgeable game dev may import deep modules, and the planned node-graph
  code generator ([scripting by native code generation](../topics/visual-scripting-hmr/scripting-native-codegen-exploration.md)) needs them to emit
  correct code. Nothing is hidden because it is "internal".
- **(owner)** Depth signals intent:

| Signal | Paved road | Engine depth |
|---|---|---|
| Module | `Heliogrim`, `Heliogrim.*` | `Engine.<Domain>[.<Sub>…]` |
| Namespace | `::hg::` | `::hg::engine::<domain>::…` |

## Goals, non-goals, anti-goals

- Goal: an acyclic header-level bundle graph, with every library bundle convertible to a phase-1 module.
- Goal: each type lives in the module of the domain that owns it, so phase 2 only removes exports and never moves
  files again.
- Goal: `Heliogrim` is the top of the stack and nothing in the engine depends on it (rule R1).
- Non-goal: hiding internals. Phase 2 removes exports only for what is private to an implementation (helpers in
  anonymous namespaces, code that today exists only in a `.cpp`).
- Non-goal: fewer bundles. **(owner)** Spread is fine as long as each module has a reason. Domains with dotted
  sub-domains (`Engine.Graphics.Render.Subpass`) are the existing structure and stay.
- Anti-goal: one giant module to absorb a cycle. Merging the 17-bundle graphics ring was rejected: about 100 MB of BMI,
  and every graphics edit would rebuild every importer.
- Anti-goal: forwarding headers left at old paths, and `*_detail` namespaces (R3).

## Rules

- **R1 (owner)**: no header or module interface of an `Engine.*`, `Support.*` or other library bundle includes or
  imports `Heliogrim` or `Heliogrim.*`. Only executables, the editor (`Editor.*`) and tests may. The checker enforces
  it (gate in [Checker](#checker)).
- **R2**: no declaration of an entity owned by another bundle. This covers forward declarations,
  `friend class ::ns::X;` where `X` lives elsewhere, and `class X;` stubs for foreign types. In a named module a
  declaration is attached to its own module, so such a stub names a different entity in phase 2. A type that needs
  another bundle's type imports that bundle, or the two types share a module. **(owner)** Timing: R2 is enforced in
  phase 2, not by this restructure. Phase-1 interfaces wrap their headers in `export extern "C++"`, so the declarations
  stay attached to the global module and stubs still match across modules. This restructure adds no new violations and
  fixes the ones it can fix by moving files (scheme stubs, `TypedAssetGuid`, asset handles). The big known one, the
  `Engine.Core/Engine.hpp` service locator (stubs for `Graphics`, `SerializationModule`, `Universe`, `Session`, …),
  is its own design topic before phase 2.
- **R3 (owner)**: no compound `<topic>_detail` namespaces. Internals go into the domain namespace that owns them
  (archetype inner works → `::hg::engine::acs::…`). A plain nested `detail` namespace is allowed where it stands on
  its own.
- **R4**: namespaces of moved types do not change, unless this design says so. Public types keep `::hg::`.
- **R5**: only header-level edges (`.hpp/.inl/.h`, later module interfaces) count. A `.cpp` may include or import
  anything, and its bundle must link what it uses (CMake `LIBRARIES`), keeping the link graph acyclic.
  **(owner)** A `.cpp` that uses a bundle *above* its own links that bundle's BMI provider `${PROJECT_NAME}::<X>.Module`
  privately, following the existing shortcut in `src/Engine.Core/CMakeLists.txt` (Engine.Async). Each such link gets a
  `shortcut:` comment naming the upward use. Known cases: about 40 `.cpp` files calling
  `getEngine()->getGraphics()…` from below the graphics front, `Actor.cpp` (into Level, Scene, Session, Universe), and
  the scene-model `.cpp` files using the prebuilt components. They are debt for the service-locator design, not
  blockers.

## Target layout

### `Heliogrim`: the game's handle on a running engine **(owner)**

What stays:

| Part | Content |
|---|---|
| Lifecycle | `Heliogrim.hpp`, `HeliogrimStatic.hpp` (start/stop, `useEngine`, `useSessionGetter`) |
| Running world | `Core/Session`, `Universe/Universe`, `Universe/Level`, `Universe/Scene` (alias) |
| Async verbs | `Async/*`: Task, Execute, Await, Sleep, Yield, Delay, Tick, Future, Waitable (`Async/Traits.hpp` moves, see below) |
| Time | `Timing.hpp` |
| `hg::` names for engine types | `Graphics/*`, `Physics/PhysicsMaterial`, `Audio/AudioFormat` (aliases and pimpl shells) |
| Umbrella | **(owner)** `export import` of the paved-road modules: `Engine.Common`, `Engine.ACS`, `Engine.Assets.Database`, the `Engine.*.Components` modules, `Heliogrim.Actors`. Phase 1 already re-exports what its headers include; phase 2 writes this list by hand. |

### `Heliogrim.Actors` **(owner)**

New bundle with the prefab actors `Actor/{Camera,Geometry,Light}/*` (CameraActor, StaticGeometryActor,
Box/SphereShapeGeometryActor, DirectionalLight/PointLightActor), namespace `hg::`. It is a separate module, because
prefabs combine components from several domains and so sit above all of them. Importable alone or through `Heliogrim`.

### `Engine.ACS`: actors, components, archetypes **(owner)**

The actor and component bases move into ACS ("actor component system" is their domain). The archetype machinery is
ACS working state and moves into `::hg::engine::acs::…` **(owner)**. Proposed folders:

```
Engine.ACS/
  Actor/          Actor, ActorGuid, ActorLabel, ActorRef, ComponentRange, ActorInitializer       hg::
  Actor/Class/    ActorClass, TypedActorClass, ArchetypeConcept (IsArchetype)                     hg::
  Archetype/      existing Layout, LayoutInfo, Overridable
                  + ArchetypeDefinition.inl, ArchetypeLayout.inl, ArchetypeStructured.inl,
                    ArchetypeOps, InheritArchetype                                                hg::engine::acs::…
  Component/      existing Component, ComponentGuid, ComponentLabel, ComponentTypeId
                  + LogicComponent, HierarchyComponent, SceneComponent, ModelComponent,
                    ComponentRef, CachedActorPointer                                              hg:: (bases)
  Serialization/  ArchetypeFnSet; FnSets, SerializationModule, ActorScheme, ComponentScheme
                  (from Engine.Serialization)
  Cluster/, Handle/, root files (Registry, Storage, Pool, View, Traits, Housekeeping)            unchanged
```

- **(owner)** `InheritArchetype` / `InheritMeta` stay in `hg::`: components derive from `InheritMeta`, so game
  devs writing a component use it. The rest of the archetype set (`ClassTables`, `info_of`, `entry_sequence`,
  `LayoutFixup`, `LayoutHeader`, `ArchetypeOps`, `ArchetypeInit`, `MakeArchetypeFnSet`) leaves `hg::` and
  `hg::archetype_detail` for `hg::engine::acs` (R3). A sub-namespace (`acs::archetype`) is the builder's call.
- `Actor.hpp` (598 lines) also carries serialization plumbing (`SerializedActor`, slot access). **(owner)** Split
  it along the existing `X.Structured.cpp` convention from `STYLE.md` if that is mechanical. Otherwise leave it for
  phase 2.
- The `SelectScheme` specializations for `Actor` and `LogicComponent` move with the schemes into
  `Engine.ACS/Serialization/`. `Engine.Serialization/Scheme/Selector.hpp` keeps only the primary template, and
  `Scheme/__fwd.hpp` loses its `hg::Actor` / `hg::LogicComponent` stubs (R2). Every TU that instantiates
  `access::Structure<SomeActor>` must see the specialization. A `static_assert` test pins that, because otherwise it
  silently falls back to `DefaultScheme` (ill-formed, no diagnostic required).
- Consequence: ACS sits above `Engine.Serialization`, `Serialization.Structures` and `Engine.Async`, and below
  `Engine.Scene`.

### Prebuilt components: owned by the consuming domain **(owner)**

| Module (new) | Content (from `Heliogrim/Component/Scene/…`) | Consumed by |
|---|---|---|
| `Engine.Graphics.Components` | `Camera/`, `Geometry/` (incl. Box/Sphere/Static/Skeletal/Skinned geometry), `Light/`, `Sky/`, with their `*.Layout.hpp` | `Engine.Graphics.Scene(.Model)`, `Engine.Render.Scene.Model` |
| `Engine.Physics.Components` | `Collision/` with `*.Layout.hpp` | `Engine.Physics.Scene(.Model)` |
| `Engine.Reflow.Components` | `UI/UIComponent` | `Engine.Reflow` scene model |

The component-to-model link stays inside one domain. A new system (audio) adds its own `.Components` module. The code
generator gets one module per domain. Namespace stays `hg::` (R4).

### Other homes

| Item | From | To | Reason |
|---|---|---|---|
| `TypedAssetGuid.hpp` | `Heliogrim/` | `Engine.Assets.Type/` | forward-declares `assets::Asset`, which lives there (R2) |
| asset handles: `Asset/*` (AssetHandle, TypedAssetHandle, the 4 handle families, Factory) + `AssetDatabase`, `AssetDatabaseResult` | `Heliogrim/` | new front bundle **`Engine.Assets.Database`** **(owner)** | the handles and the database are the frontend over `Engine.Assets.System` and its registry. Prebuilt components hold typed handles, so it sits below the `.Components` modules (L6), and the handles `friend` `AssetDatabase`, so all of them share one module (R2). `.Core` names stay reserved for the engine's centre bundles |
| `IComponentRegisterContext.hpp` | `Heliogrim/` | `Engine.Scene/` | scene registration plumbing, included by the scene bundles |
| `Math/BuildIn.hpp` (hg:: math aliases) | `Heliogrim/` | `Engine.Common/Math/` | `HierarchyComponent` needs it; pure aliases of Common types |
| `Async/Traits.hpp` (`sync_t`, `async_t` tags) | `Heliogrim/` | `Engine.Async/` | `Actor.hpp` needs it; `Actor.hpp`'s include of `Heliogrim/Async/Future.hpp` becomes `import Engine.Async;` |
| `GlyphCode.hpp`, `GlyphRanges.hpp` | `Engine.Reflow/Font/` | `Engine.Assets.Type/Font/` | font asset data |
| `Viewport.{hpp,cpp}` | `Engine.Reflow/Widget/` | `Editor.UI/Widget/Viewport/` | holds a `Universe`. **(owner)** temporary; to be reorganized later, within R1 |
| tree widgets `Widget/Tree/*` | `Engine.Reflow/` | `Engine.Reflow.Uikit/Organism/Tree/` | built from uikit buttons and scroll boxes |
| `Scene.hpp` | `Engine.Scene/` | stays | after the ACS move it includes `SceneComponent` from below; no move needed |
| `StorageSystem.hpp` include of `Heliogrim/Async/Future.hpp` | — | guarded `import Engine.Async;` | that header only imports Engine.Async |

### Data cycle

| Item | To |
|---|---|
| new **`Engine.Graphics.Types`** **(owner)**: `TextureFormat.{hpp,cpp}`, `Texture/TextureType.hpp` (from Engine.Graphics), `Accel/TransferDataType.hpp` (from Accel.Effect), `Material/ParameterIdentifier.hpp` (from Graphics.Material) | shared GPU vocabulary of assets, accel and render graph; namespaces unchanged |
| `Engine.Audio/AudioFormat.hpp` | `Engine.Assets.Type/Audio/` |
| `Engine.Resource/File.{hpp,cpp}` (already `hg::fs`) | `Engine.Filesystem/` |

### Graphics cycle

`Engine.Graphics` becomes a real base layer; contracts move down, implementers move up.

| Item | To |
|---|---|
| `Render.Command/NativeQueue.hpp`, `Driver.Vulkan/VkNativeQueue.hpp` | `Engine.Graphics/Command/` (`CommandQueue` derives from it) |
| `Graphics.Loader/Texture/TextureResource.hpp` | `Engine.Graphics/Texture/` |
| `Accel.Compile/Module/CompiledModule.hpp` | `Engine.Accel.Pipeline/Module/` |
| `Render.Subpass/{Mesh/MeshCaptureInterface,Light/LightCaptureInterface}.hpp` | `Engine.Graphics.Scene.Model/Capture/` |
| `Render.Subpass/SubPass.{hpp,cpp}` | `Engine.Graphics.RenderGraph/` |
| `Engine.Graphics/Framebuffer/*` | `Engine.Accel.Pass/Framebuffer/` |
| `Engine.Graphics/Scene/*` (Skybox/Skeletal/Landscape models) | `Engine.Graphics.Scene.Model/Scene/` |
| `Engine.Graphics/Cache/*` | `Engine.Graphics.Loader/Cache/` |
| `Engine.Graphics/RenderTarget.{hpp,cpp}` **(owner)** | `Engine.Graphics.Render/` |
| `Engine.Graphics/Graphics.{hpp,cpp}` **(owner)** | new front bundle **`Engine.Graphics.Core`** **(owner)**, above every graphics bundle |

Resulting graphics order (low → high): Graphics.Types < Graphics < RenderGraph < Accel.Lang < Accel.Effect <
Accel.Pass < Accel.Pipeline < Accel.Compile < Accel.Command < Render.Command < Driver.Vulkan < Render.Predefined <
Material < Loader < Render.Graph.Scene < Scene.Model < Render.Subpass < Render < Graphics.Core.

### Merges

- **(owner)** `Engine.Reflow.Attributes` and `Engine.Reflow.Theming` become `make_library_sub_project(… SUB_OF
  Engine.Reflow)`. Widget, attribute and theme code depend on each other in both directions, so this cycle is
  intrinsic. `${PROJECT_NAME}::Engine.Reflow.Attributes` references keep resolving through the alias.
- No other merges. Serialization + Structures, the Accel family and the Reflow/Uikit pair become acyclic through the
  moves above.

### Resulting layers

The simulation of all moves above (2026-11-21, header level) gives no cycle and these conversion layers:

| Layer | Bundles |
|---|---|
| L0 | Engine.Graphics.Types, Engine.Serialization, Engine.Input, Engine.Storage, Support.Platform.Win32, the 6 `*.Schedule` leaves |
| L1 | Engine.Filesystem, Engine.Serialization.Layouts, Engine.Serialization.Structures, Support.Input.Win32 |
| L2 | Engine.ACS, Engine.Resource.Blob, Engine.Storage.Registry |
| L3 | Engine.Assets, Engine.Scene, Engine.Scene.Support, Engine.Level, Engine.Physics.Components, Engine.Core.Game, Engine.Resource.Package, Engine.Storage.Action |
| L4 | Engine.Assets.Type, Engine.Physics.Scene, Engine.Render.Scene, Engine.Scene.Schedule, Engine.Storage.{System,Package,Boot}, Editor.Scene |
| L5 | Engine.Assets.System, Engine.Resource, Engine.Physics.Scene.Model, Engine.Render.Scene.Model, Engine.Scene.{Game,Preview}, Editor.Assets.Default |
| L6 | Engine.Graphics, Engine.Audio, Engine.Assets.Database |
| L7–L15 | graphics, accel and reflow in the order above, then Engine.Graphics.Components (L7), Engine.Reflow.Components and Heliogrim.Actors (L8), Engine.Graphics.Core (L14), Engine.Graphics.IO (L15); `Heliogrim` above all once it re-exports |

Executables and macro-only bundles (`Editor.Main`, `Heliogrim.Main`, `Engine.Utils`) stay textual.

## Checker

`python -I tools/bundle-cycles.py [moves…]` from the engine root.

- It scans every non-test bundle's headers for `#include <Bundle/…>` and resolved relative includes. Bundles already
  marked `MODULE` are treated as done.
- It prints the remaining bundle SCCs with their edges and include counts, the conversion layers, and the bundles no
  cycle blocks.
- Arguments simulate moves (`path=Bundle`, `dir/*=Bundle`), dropped includes (`!file>target`) and merges
  (`Sub~Root`).
- **(owner)** It gains an R1 check: any library-bundle header that names `Heliogrim/` fails. It moves to
  `tools/` once the plan executes. It is analysis, not an edit tool, so the no-Python-for-edits rule does not apply.

## Left to the builder

- **(owner)** Scope of the plan built from this design: the moves, in stages (Heliogrim knot, data cycle, graphics
  cycle), each stage followed by the phase-1 conversion of the bundles it frees. The conversion follows the existing
  layer procedure (`docs/superpowers/plans/2026-11-20-cxx-modules-layers-4-6.md`), one commit per layer.
- Order and size of commits. Pure `git mv` commits are kept separate from include fixes, so rename detection carries
  parallel edits across.
- **(owner)** `feat/robust-records` (W01.2) also edits the serialization schemes and is not waited for. Whichever branch
  lands second re-applies the moves.
- Exact sub-folders inside the new `.Components` modules, the archetype sub-namespace, and whether `Actor.hpp` splits
  now.
- CMake `LIBRARIES` and `<Name>.Module` references, per the layer procedure.

## Open questions

None. Q1 (front bundle name) resolved 2026-11-21: **`Engine.Graphics.Core`** **(owner)**; the BMI provider suffix
`<Name>.Module` stays.

## Follow-up topics (not in this design)

- Engine service locator: `Engine.Core/Engine.hpp` stubs and the upward `getEngine()->get…()` uses (R2, R5).
- Permanent home of `Viewport` (temporarily in `Editor.UI`).
