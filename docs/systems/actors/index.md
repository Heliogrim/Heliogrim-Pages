# Actors and Components

**Status**: <span class="hg-status design">experimental</span>
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) on `master`, 2026-12-05. [References in a level load](#references-in-a-level-load) and the limits on references describe W01.8 at engine commit [`962076f1c`](https://github.com/Heliogrim/Heliogrim-Engine/commit/962076f1c) on `master`, 2026-12-25 ([#547](https://github.com/Heliogrim/Heliogrim-Engine/pull/547)). Three points are from engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60), 2026-12-26 (checked by reading the code; nothing was built or run): a component needs its own metaclass ([#415](https://github.com/Heliogrim/Heliogrim-Engine/pull/415)), a live guid is rejected ([#454](https://github.com/Heliogrim/Heliogrim-Engine/pull/454)) and the cost of a level load ([#573](https://github.com/Heliogrim/Heliogrim-Engine/pull/573)). Checked against the code: Overview, Quick start, Concepts, Recipes, Reference, the Walkthrough, Pitfalls, Debugging, Limits and the How-it-works sections on declaring, defining and registering an archetype, slot memory, handles and references, lifecycle and housekeeping order. Not rechecked at this commit: the `SceneComponentQueue` filtering details, the byte-copy details of `ops.relocate`, the CMake globbing note and the scene systems' `remove`-by-address fix (text kept from the `a7252c7f` check of 2026-11-16). Snippets are copied from `Heliogrim.Test`, `Heliogrim.Actors` and `Editor.*` at the commit.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.ACS` (public API: [`Actor/Actor`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp), [`Actor/ActorRef`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/ActorRef.hpp), [`Archetype/*`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Archetype), [`Component/HierarchyComponent`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Component/HierarchyComponent.hpp), [`Component/ComponentRef`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Component/ComponentRef.hpp); [`Registry`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Registry.hpp), `Cluster/`, `Handle/`, `Housekeeping`), `Heliogrim.Actors` (the shipped archetypes: geometry, camera, lights), `Engine.ACS.Schedule` (actor stages), `Engine.Level` ([`Level`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Level/Level.hpp)), `Engine.Core` (`Universe`), `Heliogrim` ([`hg::Universe`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim/Universe/Universe.hpp)), `Engine.Scene.Game` (`SceneComponentQueue`). Up to `a7252c7f` the actor API lived in `Heliogrim/Actor/`; it moved to `Engine.ACS/Actor/` and `Heliogrim.Actors/`.
**Related**: [Sealed actor archetypes (design)](../../topics/actors-and-scene/actor-archetypes-design.md), [Actor system (exploration)](../../topics/actors-and-scene/actor-system.md), PR [#81](https://github.com/Heliogrim/Heliogrim-Engine/pull/81) (archetypes), PRs [#176](https://github.com/Heliogrim/Heliogrim-Engine/pull/176) and [#177](https://github.com/Heliogrim/Heliogrim-Engine/pull/177) (scene removal fixes), PR [#76](https://github.com/Heliogrim/Heliogrim-Engine/pull/76) (`Arci<T>`).
**Identity model**: [ACS pool and storage (exploration, W02.20)](../../topics/actors-and-scene/acs-storage-exploration.md) and rulings 44 to 55 in [actor system](../../topics/actors-and-scene/actor-system.md) 4.5 (the rulings win where pages disagree). Cross-actor writes: [reactors](../reactors/index.md).

## Overview

Use this system for anything that lives in a level: a mesh, a light, a camera, a game object with state. Declare a sealed archetype whenever the set of components is known at compile time; that is the fast path, and every shipped actor in `Heliogrim.Actors` is one. Use a pooled actor (`CreateActor()` plus `addComponent`) only when components must be added at runtime, for example in editor tooling or tests.

Do not use it for many small objects that need no identity of their own (instances of a forest): there is no instance form yet. Do not use it to write another actor's state from a tick in parallel: nothing makes that safe today, the [reactor](../reactors/index.md) core that will is not wired to ticks. Do not hold raw actor or component pointers across frames: use `ActorRef` / `ComponentRef`.

An actor is a thing in the world: a guid, a label and a tree of components. Components are `HierarchyComponent`s; the ones that derive from `SceneComponent` are mirrored into scene systems (render, physics).

There are two kinds of actor:

- **Archetype actors** (sealed). The C++ class declares a fixed component tree as a template layout. Actor and components live in one slot of a cluster region; slots of the same archetype are packed in 16 KiB chunks. Components are reached by name at compile time (`get<"geometry">()`). References survive relocation through keys of a never-reused uid plus a location, healed through a move map (rulings 51, 52). `StaticGeometryActor`, `BoxShapeGeometryActor`, `SphereShapeGeometryActor`, `CameraActor`, `DirectionalLightActor` and `PointLightActor` are archetypes.
- **Dynamic actors**. The older path: the actor lives in a per-type `Pool`, every component in its own per-type pool, and the actor holds a `CompactSet` of component pointers. Components are added at runtime with `addComponent`. Every `CreateActor()` actor (and `CreateActor(MetaClass)`, `CreateActor<T>()` for a non-archetype `T`) is dynamic. Since ruling 44 a dynamic actor has a key in a handle table as well, so `ActorRef` and `ComponentRef` work for it once it is mounted.

What the system does not do yet: run actor ticks, compact regions, move a sealed actor out of its cluster when it needs an extra component, or clone actors. See [Limits](#limits-and-known-issues).

## Where it sits

```hg-diagram
flowchart LR
    USER["Game / editor code<br/>CreateActor, SpawnActor(s)"]
    REG["Engine.ACS Registry<br/>pools, cluster regions, handles"]
    LVL["core::Level<br/>owns actors, one domain"]
    UNI["core::Universe<br/>levels + scene"]
    Q["SceneComponentQueue<br/>(GameScene register context)"]
    SYS["Scene systems<br/>render, physics"]
    HK["ActorHousekeeping stage<br/>releases, reclaim, relocation barrier"]
    USER -->|"create"| REG
    USER -->|"addActor"| LVL
    LVL -->|"moveActor into level domain"| REG
    UNI -->|"commitLevel"| LVL
    LVL -->|"registerComponents"| Q
    Q -->|"commit on broadcast"| SYS
    HK --> REG
    HK -->|"relocate(table)"| SYS
```

The `Registry` (reached through `engine::ActorModule::get()->getRegistry()`) allocates and frees. A `Level` owns the actors that are mounted in it. A `Universe` owns levels (as [`Arci<Level>`](https://github.com/Heliogrim/Heliogrim-Engine/pull/76), the intrusive refcount; `Level` derives from `ArcFromThis<Level>`) and one scene. Components reach the scene through the scene's register context, a queue that is applied when the scene broadcasts.

## Quick start

Declare the class in a header. Copied from [`Heliogrim.Actors/Geometry/StaticGeometryActor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Actors/Geometry/StaticGeometryActor.hpp#L9-L22) (namespace trimmed):

```cpp
class StaticGeometryActor :
	public InheritArchetype<StaticGeometryActor, Actor> {
public:
	using this_type = StaticGeometryActor;
	constexpr static type_id typeId { "StaticGeometryActor"_typeId };

	using layout = engine::acs::ActorLayout<engine::acs::Slot<"geometry", StaticGeometryComponent>>;

public:
	explicit StaticGeometryActor(cref<ActorInitializer> initializer_);

public:
	[[nodiscard]] nmpt<StaticGeometryComponent> getStaticGeometryComponent() noexcept;
};
```

Define it in exactly one `.cpp`, which ends with the explicit instantiation (the whole [`StaticGeometryActor.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Actors/Geometry/StaticGeometryActor.cpp#L1-L17) is in [Defining an archetype](#defining-an-archetype-one-cpp)). Then create it detached, configure it and mount it. Trimmed from the test `Spawn.CameraActorRefResolvesAfterMount` in [`Heliogrim.Test/ArchetypeSpawn.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ArchetypeSpawn.cpp#L507-L521), where `_universe` is an `hg::Universe`:

```cpp
auto created = CreateActor<CameraActor>();
auto* const before = created.get();

const auto added = _universe.addActor(::hg::move(created));
ASSERT_TRUE(added.has_value());
auto resolved = added.value().get();
ASSERT_TRUE(resolved.has_value());
auto& camera = resolved.value();

// Archetype actors relocate on mount.
EXPECT_NE(&camera, before);
EXPECT_EQ(camera.getCameraComponent(), &camera.get<"camera">());
```

`addActor` returns an `ActorRef<CameraActor>`; keep that, not `before`, which points at the retired volatile slot after the mount.

## Concepts

### Two kinds of actor

| | Archetype (sealed) actor | Pooled (dynamic) actor |
|---|---|---|
| Declared by | `InheritArchetype<T, Base>` plus `using layout = ActorLayout<...>` | any `Actor` subclass with a meta class |
| Created by | `CreateActor<T>()`, `CreateActor(&T::actorClass())`, `SpawnActor(s)` | `CreateActor()`, `CreateActor(metaClass)`, `CreateActor<T>()` |
| Storage | actor and components in one slot of a `ClusterRegion` chunk | actor in a per-type `Pool`, each component in its own pool |
| Component access | `get<"path">()`, compiled to a constant offset | `getComponents()`, `selectComponents(pred)` |
| Add or remove components at runtime | no, panics (`rejectSealed`) | `addComponent`, `destroyComponent` |
| Moves in memory | on mount, and on a barrier move | never; only its key moves |
| Key and refs | yes | yes (ruling 44) |
| `getArchetype()` | its `ActorClass` | `nullptr` |

### Keys, domains and references

Every actor has a 16-byte key, `engine::acs::Handle`: a 64-bit `Uid` from one per-process counter that is never reused, a 32-bit `Location` (12 bit domain, 20 bit slot) and 32 spare bits ([`Handle.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Handle/Handle.hpp#L67-L109)). A domain is one handle table. Domain `0` is the volatile domain: actors that are created but not mounted. A level acquires its own domain on first use (`Level::domain()`); a mounted actor's location changes when it moves, its uid never does. The registry records `uid -> location` for actors that changed domain (the move map), so an old key still resolves ([ruling 51](../../topics/actors-and-scene/actor-system.md)).

`ActorRef<T>` holds a key and a cached pointer; `get()` re-resolves only when the global `Epoch` has changed. `ComponentRef<T>` holds a `ComponentKey`: the owner's uid and location plus the component's serial. A serial is never reused within its actor; for a sealed actor it is the entry index. Both refs return `None` for an actor still in the volatile domain (ruling 54) and for a destroyed one.

### Lifetime

```hg-diagram
stateDiagram-v2
    [*] --> Volatile: CreateActor (volatile domain 0)
    [*] --> Mounted: SpawnActor / SpawnActors (level domain)
    Volatile --> Mounted: Level::addActor / hg::Universe::addActor
    Volatile --> [*]: drop VolatileActor / Destroy()
    Mounted --> [*]: Level::destroyActor / hg::Universe::destroyActor / level destroyed
```

There is no way back from mounted to volatile (ruling 55): a mounted actor is destroyed, never detached. A `VolatileActor<T>` owns a volatile actor and destroys it when dropped. A mounted actor is owned by its level; the actors of a streamed cell belong to `CellStreaming` and are not in the level's list ([world partition](../world-partition/index.md)). A destroyed archetype slot is retired, not freed, until the next housekeeping, so a raw pointer taken earlier in the frame never aliases a new occupant.

### Threads and phases

| Operation | Thread safety at `f4ed2f8db` | When |
|---|---|---|
| Create, spawn, mount, destroy, `moveActor`, `housekeep` | none: `Registry`, `ClusterRegion` and `HandleTable` take no lock | from one place at a time, never during the `ActorHousekeeping` stage |
| `ActorRef::get`, `ComponentRef::get` | none: `get()` writes the cache and heals the location | one fiber at a time per ref |
| Scene registration (`registerComponents`, `unregisterComponents`) | the `SceneComponentQueue` is locked (`SpinMutex`) | queued, applied on `GameScene::broadcast` |
| Release of pooled components | the pending-release list is locked | applied by `Housekeeping::commit` |
| `Epoch::current`, `Epoch::bump` | atomic | any time |
| Housekeeping (`Registry::housekeep`) | the stage declares writes to `Registry` and `SceneBase` | after `ScenePostProcess` and `ActorTickPostPhysics` |

Actor ticks do not run (see [Limits](#limits-and-known-issues)), so no engine phase mutates actors in parallel today.

## Vocabulary

| Type | What it is |
|------|------------|
| `Actor` | base class of every actor; guid, label, root component, owning level and universe |
| `InheritArchetype<Derived, Base>` | base for an archetype actor: `InheritMeta` plus `actorClass()` and `get<"path">()` |
| `ActorLayout`, `Slot`, `Count`, `Children` | the compile-time component tree of an archetype ([`Archetype/Layout.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.ACS/Archetype/Layout.hpp)) |
| `Extend`, `At`, `Override`, `Overridable` | derive a layout from a base layout |
| `ActorClass` / `TypedActorClass<T>` | everything captured from the templates: meta class, slot shape (`ClusterDesc`), offsets, `ArchetypeOps`, layout hash |
| `ArchetypeOps` | type-erased function pointers over spans of slots: `construct`, `destroy`, `relocate`, `tick`, `serialize`, `hydrate`, `dumpLayout`, `loadLayout` |
| `ClusterRegion` | slots of one archetype in one space, in chunks |
| `Handle` | 16-byte key: 64-bit `Uid` (never reused) plus `Location` (12 bit domain, 20 bit slot) plus 32 spare bits; built at `f4ed2f8db` as ruling 52 asked ([actor system](../../topics/actors-and-scene/actor-system.md) 4.5) |
| `DomainId`, `volatileDomain` | a handle table; `0` holds the actors that are not mounted, each level acquires one |
| `ComponentKey`, `ComponentSerial` | owner uid, owner location and a per-actor serial that is never reused; what a `ComponentRef` stores |
| `ActorRef<T>`, `ComponentRef<T>` | handle plus cached pointer, re-resolved once per epoch |
| `VolatileActor<T>` | owning pointer to an actor that is not mounted; destroys the actor when dropped |

The layout link above points at `a7252c7f`; the file is [unchanged in place](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Archetype/Layout.hpp) at `f4ed2f8db`. A "space" in the older text of this page is what the code now calls a handle domain.

## Recipes

### Define an actor class with a component tree

What it does: an archetype with a root, an array of four children that each have a child, and a sibling. From [`Heliogrim.Test/TestArchetypes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/TestArchetypes.hpp#L53-L70) (trimmed):

```cpp
class TestBody :
	public InheritArchetype<TestBody, Actor> {
public:
	using this_type = TestBody;
	constexpr static type_id typeId { "TestBody"_typeId };

	using layout = ActorLayout<
		Slot<"body", BodyStub, Children<
			Slot<"wheels", WheelComponentStub, Count<4>, Children<
				Slot<"hub", HubStub>>>,
			Slot<"camera", CameraStub>>>>;

public:
	explicit TestBody(cref<ActorInitializer> initializer_);

	// Plain (non-template) body in the .cpp; stays correct for derived archetypes with append-only layouts.
	void touchCamera();
};
```

and in its one source file, [`TestArchetypes.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/TestArchetypes.cpp#L7-L46) (trimmed):

```cpp
#include <Engine.ACS/Archetype/ArchetypeDefinition.inl.hpp>

TestBody::TestBody(cref<ActorInitializer> initializer_) :
	InheritArchetype(initializer_) {}

void TestBody::touchCamera() {
	++get<"camera">().ticks;
}

template class hg::InheritArchetype<TestBody, Actor>;
```

Pitfall: every slot type that is not trivially copyable needs an `access::Layout<T>` specialisation visible in that source file, or the explicit instantiation fails to compile; a test-only component with no payload declares an empty one (see `CountedStub` in [`ArchetypeSpawn.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ArchetypeSpawn.cpp#L70-L89)). Forgetting the `template class` line is a link error.

### Spawn many actors into a level

What it does: allocates all slots in the level's domain, constructs them per contiguous run, calls `init` per actor before it is mounted, and returns refs in batch order. From [`ArchetypeSpawn.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ArchetypeSpawn.cpp#L572-L574), with a level that is not the root level:

```cpp
auto internal = Arci<engine::core::Level>::create(generate_level_guid());

auto actors = hg::await(SpawnActors(&actorClass, count, noInit, _universe, Some(*internal))).value();
```

Pitfall: `init_`, and every actor and component constructor, must not throw (stated on `SpawnActors`). The returned vector is empty when the level cannot get a domain (all 4095 ids taken); check its size.

### Keep a reference across frames

What it does: `ActorRef` comes from `addActor` or `SpawnActor(s)`; `ComponentRef::of` works on any component of a mounted actor. From the test `ComponentKeys.PooledComponentRefResolves` in [`Heliogrim.Test/ComponentKeys.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ComponentKeys.cpp#L83-L91), on a pooled actor:

```cpp
auto actor = CreateActor();
auto* const root = &actor->addComponent<HierarchyComponent>().value();
auto* const child = &actor->addComponent<HierarchyComponent>({ .parent = Some(*root) }).value();
const auto domain = registry.acquireDomain();
ASSERT_EQ(registry.moveActor(actor.get(), domain), actor.get());

const auto ref = ComponentRef<HierarchyComponent>::of(child).value();
EXPECT_EQ(ref.key().serial, engine::acs::ComponentSerial { 1u });
EXPECT_EQ(&ref.get().value(), child);
```

Pitfall: `of` returns `None` while the owner is still volatile, so take refs after mounting. Compare refs by `handle().uid()` (or `key().actor`), not by whole handles: the location part is healed lazily, so two copies of one ref can differ.

### Iterate all components of one type

What it does: visits every live component of a type (or derived from it) in every mounted archetype region, as strided spans. From [`ArchetypeSpawn.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ArchetypeSpawn.cpp#L720-L730):

```cpp
size_t wheels = 0uLL;
registry().forEachSpan<WheelComponentStub>(
	[&](const engine::acs::ComponentSpan<WheelComponentStub> span_) {
		EXPECT_EQ(span_.stride, stride);
		for (u32 index = 0u; index < span_.count; ++index) {
			EXPECT_NE(span_[index].getOwner(), nullptr);
		}
		wheels += span_.count;
	}
);
```

Pitfall: pooled actors and volatile archetype actors are not visited. Derived types only match when the queried type has its own meta class; a type without one matches exactly (a `shortcut:` on `Registry::forEachSpan`). Do not create, mount or destroy actors inside the callback.

### Iterate the components of one actor

What it does: `getComponents()` returns a `ComponentRange`, parents before children for an archetype. From [`ArchetypeSpawn.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ArchetypeSpawn.cpp#L414-L416):

```cpp
for (auto* const component : actor->getComponents()) {
	EXPECT_TRUE(_context->live.contains(component));
}
```

Pitfall: the elements are `HierarchyComponent*`; to reach a typed component of an archetype, use `get<"path">()` instead of casting.

### Destroy an actor

What it does: unregisters the components from the scene, removes the actor from its level and destroys it; its key dies with it. The editor's undo of a spawn, from [`Editor.Scene.Actions/SpawnGeometryActor.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Scene.Actions/SpawnGeometryActor.cpp#L94-L98):

```cpp
auto actor = actorRef_.get();
if (actor == None) {
	return;
}
universe.destroyActor(std::addressof(actor.value()));
```

`Level::destroyActor(actor)` does the same for one level and returns `false` if the actor is not in it ([`ArchetypeSpawn.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ArchetypeSpawn.cpp#L675-L677)). Pitfall: there is no remove-and-keep (ruling 55); to move an actor between levels, create a new one. A volatile actor is destroyed by dropping its `VolatileActor` or with `Destroy(mref<VolatileActor<>>)`.

### Make an archetype loadable from a level file

What it does: `RegisterActorClass` feeds `FindActorClass(type_id)`; the actor scheme lets the level loader build the class. From [`Editor.Boot/Boot/SerializationInit.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Boot/Boot/SerializationInit.cpp#L19-L25) (trimmed):

```cpp
module_.addActorScheme<Actor>();
module_.addActorScheme(CameraActor::typeId, ::hg::engine::acs::MakeArchetypeFnSet(&CameraActor::actorClass()));
module_.addActorScheme(StaticGeometryActor::typeId, ::hg::engine::acs::MakeArchetypeFnSet(&StaticGeometryActor::actorClass()));
```

Pitfall: the two tables are separate; an archetype in `ActorInit.cpp` but missing here is skipped on level load, and the level is marked as carrying unknown data, which refuses saving (`checkSaveAllowed`).

## Walkthrough: define and spawn an actor

1. Header: derive from `InheritArchetype<MyActor, Actor>`, declare `typeId`, `using layout = ActorLayout<...>` and a constructor taking `cref<ActorInitializer>`. The shipped headers import `Engine.ACS` and the component modules (`Engine.Graphics.Components`, `Engine.Physics.Components`) and include nothing else.
2. Source: include `<Engine.ACS/Archetype/ArchetypeDefinition.inl.hpp>`, make the components' `access::Layout<T>` specialisations visible (the shipped archetypes import the component module), define the constructor (forward to `InheritArchetype(initializer_)`), and end with `template class hg::InheritArchetype<MyActor, Actor>;`.
3. Reconfigure CMake if the files are new (bundles are globbed).
4. If the actor is loaded from data or found by type id, call `RegisterActorClass<MyActor>()` and add an actor scheme at boot.
5. Spawn. The editor's geometry spawn, from [`Editor.Scene.Actions/SpawnGeometryActor.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Scene.Actions/SpawnGeometryActor.cpp#L57-L73), creates detached, configures, then mounts:

```cpp
auto volatileActor = CreateActor<StaticGeometryActor>();
auto* const component = &volatileActor->get<"geometry">();

/* Configure components */

const auto meshQuery = Heliogrim::assets().find<StaticGeometryAssetHandle>(assetGuid_);
::hg::assertrt(meshQuery.flags & AssetDatabaseResultType::eSuccess);
component->setStaticGeometry(meshQuery.value);
// ... material

volatileActor->getRootComponent()->getLocalTransform().location() = location_;
auto actorRef = universe.addActor(VolatileActor<> { ::hg::move(volatileActor) });
```

For many actors, spawn straight into the level and configure in the callback (from [`Heliogrim.Test/ArchetypeSpawn.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ArchetypeSpawn.cpp#L385-L394)):

```cpp
auto actors = hg::await(
	SpawnActors(
		&Body::actorClass(),
		count,
		[](ref<Actor> actor_, const size_t index_) {
			static_cast<ref<Body>>(actor_).get<"body">().mass = index_;
		},
		_universe
	)
).value();
```

Keep the returned `ActorRef`s, not pointers. To despawn, resolve the ref and pass the pointer to `universe.destroyActor(...)`.

## Pitfalls

- **Pointers die at mount.** `addActor` moves a detached archetype actor. The `VolatileActor`, and every component pointer taken before the call, point at a retired slot afterwards. Use the returned pointer or `ActorRef`.
- **Refs to detached actors never resolve.** `ActorRef::get()` returns `None` for a detached-space handle by design, and the handle changes on mount. Take the ref after mounting.
- **`Universe::addActor` returns a ref for pooled actors too.** Since ruling 44 a pooled actor gets a key when it is homed into the level's domain (test `Spawn.LegacyActorAddsWithoutRef`, which despite its name expects a ref). The doc comment on `hg::Universe::addActor` still says `None`; the code wins. It returns `None` when the level cannot get a domain.
- **No runtime component changes on archetypes.** `addComponent` and `destroyComponent` panic on a sealed actor in every build type (`rejectSealed`), until de-optimisation exists.
- **Raw pointers are valid for one frame phase.** Housekeeping may reclaim, and a barrier move may relocate, any slot. Cache an `ActorRef` / `ComponentRef` across frames. There is no debug check that catches a stale raw pointer.
- **Self-pointers break relocation.** `relocatable_v<T>` is true for every type unless specialised to `std::false_type`. A component that stores its own address, or registers it elsewhere, must opt out, or it is memcpy'd.
- **Scene removals are by address.** The queue may apply a removal after the slot was retired, or after its chunk was freed by housekeeping. A scene system's `remove` must match by address and never dereference the component or its owner (the fix in [#176](https://github.com/Heliogrim/Heliogrim-Engine/pull/176)).
- **Single inheritance only.** Construction and type-erased offsets assume the `HierarchyComponent` subobject sits at offset 0 of each component and `Actor` at offset 0 of the archetype (`shortcut:` in `ArchetypeDefinition.inl.hpp`, checked by `assertd`).
- **Not thread-safe.** `ClusterRegion`, `HandleTable` and the registry's archetype paths take no lock. Only the scene queue and the dynamic-component release list are locked. Spawn, mount and destroy from one place at a time, outside the housekeeping stage.
- **Teardown order.** A component release that arrives while `Housekeeping::commit` runs trips a debug assert ("teardown overlaps the housekeeping stage"). The scheduler must stop after the modules that own actors.
- **Example of an opt-out.** `StaticGeometryComponent` is not `relocatable_v` (its material vector holds a debug proxy), so it is move-constructed on relocation; the test `Spawn.DetachedThenAddKeepsGeometryMaterials` guards it.
- **A full domain fails quietly.** `Level::addActor` returns `nullptr` and destroys the actor when no domain is left; `CreateActor(&class)` returns an empty `VolatileActor` when the volatile domain is full (20-bit slot index, about one million live entries per domain).

## Reference

All links are to headers at `f4ed2f8db`. Namespace `hg` unless noted.

| Function or type | What it does | Header |
|---|---|---|
| `CreateActor<T>()` | archetype: one slot in the volatile domain; non-archetype: pooled actor with a pool created on first use | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L456-L467) |
| `CreateActor()`, `CreateActor(ptr<const MetaClass>)`, `CreateActor(ptr<const ActorClass>)` | pooled default actor, pooled actor of a meta class, archetype by class | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L417-L454) |
| `CreateActor(class, SerializedActor)` | validates the record (`@type`, `@guid`, `label`, `components`, type id), then creates and hydrates | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L482-L485) |
| `SpawnActor(class, universe)`, `SpawnActor(class, serialized, universe)` | create and mount on the root level; `Future<Opt<ActorRef<>>>` | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L516-L539) |
| `SpawnActors(class, count, init, universe, level = None)` | batch create in the level's domain, `init(actor, index)` before mount; `Future<Vector<ActorRef<>>>` | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L541-L561) |
| `Destroy(mref<VolatileActor<>>)` | destroys a volatile actor | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L563-L570) |
| `RegisterActorClass<T>()`, `RegisterActorClass(class)`, `FindActorClass(type_id)` | runtime class lookup; idempotent, `false` on `nullptr` or a taken type id | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L367-L405) |
| `CloneActorInto(actor, universe)` | declared, `todo_panic` | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L500-L503) |
| `Actor::guid`, `label`, `setLabel`, `getUniverse`, `getLevel`, `getRootComponent`, `getArchetype`, `getComponents`, `selectComponents` | queries on one actor | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L128-L280) |
| `Actor::addComponent<C>(...)`, `destroyComponent(c)` | pooled actors only; panic on an archetype | [`Actor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Actor.hpp#L194-L313) |
| `InheritArchetype<D, Base>::actorClass()`, `get<"path">()` | class of an archetype, component access by path | [`InheritArchetype.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Archetype/InheritArchetype.hpp#L210-L245) |
| `ActorLayout`, `Slot`, `Count`, `Children`, `Extend`, `At`, `Override`, `Overridable` | layout templates | [`Layout.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Archetype/Layout.hpp), [`Overridable.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Archetype/Overridable.hpp) |
| `ActorClass`: `metaClass`, `layoutHash`, `desc`, `ops`, `componentOffsets`, `entries`, `entryTypes` | everything generated for an archetype | [`ActorClass.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/Class/ActorClass.hpp) |
| `ActorRef<T>::of(actor)`, `get()`, `handle()` | stable actor reference | [`ActorRef.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Actor/ActorRef.hpp) |
| `ComponentRef<T>::of(component)`, `get()`, `key()` | stable component reference | [`ComponentRef.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Component/ComponentRef.hpp) |
| `engine::core::Level::addActor`, `destroyActor`, `getActors`, `domain` | mount, destroy, list; domain acquired on first use | [`Level.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Level/Level.hpp#L75-L101) |
| `hg::Universe::addActor`, `destroyActor` | the same on the root level; `addActor` returns `Opt<ActorRef<T>>` | [`Universe.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim/Universe/Universe.hpp#L95-L122) |
| `engine::acs::Registry`: `handleOf`, `resolve`, `resolveComponent`, `moveActor`, `forEachSpan<T>`, `region`, `acquireDomain`, `releaseDomain`, `housekeep`, `moved`, `debug*` | storage, keys and lookups | [`Registry.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Registry.hpp) |
| `engine::acs::Handle`, `Uid`, `Location`, `DomainId`, `ComponentKey` | keys | [`Handle.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Handle/Handle.hpp) |
| `engine::acs::Epoch::current`, `bump` | global structural epoch | [`Epoch.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Handle/Epoch.hpp) |
| `relocatable<T>`, `relocatable_v<T>` | opt a component out of byte-copy relocation | [`Relocatable.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Common/Meta/Relocatable.hpp) |

Configuration: none. Chunk size (16 KiB, `ClusterRegion::chunkBytes`), page size (4096 entries) and the domain count (4095) are constants.

## Performance

No measurement of the actor paths is published for this commit. Benchmarks that exist: `ComponentRangeBench` in `Heliogrim.Test` (traverse and `contains` of `ComponentRange` against `CompactSet`, printed as `[bench]` lines), `Spawn.Batch10k` (a functional test, not timed), and `HandleOrderWalkBenchmark` and `SparseSetBenchmark` in `Performance.Test` (optimized build only). The one figure on record is from the handle-order benchmark: sorting keys cost 32 to 56 ns per record from 10k keys, see [actor system](../../topics/actors-and-scene/actor-system.md) 4.5 and the [storage exploration](../../topics/actors-and-scene/acs-storage-exploration.md); hardware and build are stated there, not here.

What is cheap and what is not, from the code: `get<"path">()` is a constant offset; `getComponents()` on an archetype walks a shared offset table; `resolve` is a table lookup plus, on a miss, a move-map lookup; scene registration is one queue entry per component, also in a batch spawn; finding a free chunk scans the region.

## How it works

### Declaring an archetype

The layout nests slots; the nesting is the parent hierarchy, and the single top-level slot is the root component. From [`BoxShapeGeometryActor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Actors/Geometry/BoxShapeGeometryActor.hpp#L10-L27):

```cpp
class BoxShapeGeometryActor :
	public InheritArchetype<BoxShapeGeometryActor, Actor> {
public:
	using this_type = BoxShapeGeometryActor;
	constexpr static type_id typeId { "BoxShapeGeometryActor"_typeId };

	using layout = engine::acs::ActorLayout<
		engine::acs::Slot<"collision", BoxShapeCollisionComponent, engine::acs::Children<
			engine::acs::Slot<"geometry", BoxShapeGeometryComponent>>>>;
	// ...
};
```

Rules the templates enforce with `static_assert`:

- `ActorLayout` takes exactly one root slot, and the root cannot be an array.
- Slot options are `Count<N>` (1 to 65535, default 1) and `Children<Slot...>`, at most one of each, in any order. Names are non-empty and contain no `/`.
- Every slot type must derive from `HierarchyComponent` and be constructible from `(ComponentGuid, CachedActorPointer, ptr<HierarchyComponent> parent)`.
- Every slot type must declare its own metaclass with `InheritMeta<Self, Base>` ([`HasOwnMetaClass`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflect/Inherit/Concept.ccm#L49-L51)). Without it the component reports itself as its base and typed lookups miss it. `addComponent` on a pooled actor and `ComponentScheme` have the same requirement, so the mistake is a compile error on all three paths.
- A name may appear twice in different branches; `get<"x">()` then fails as ambiguous and you write the path (`get<"body/camera">()`). Two slots with the same full path fail to compile.

`get<"name">()` returns `Type&` for a single slot and a fixed-size view for a `Count<N>` slot. A slot inside an array is reached through its element: `get<"wheels">()[i].get<"hub">()`. Each access compiles to "actor address minus a constant".

Derived archetypes are always a separate archetype. From the test archetypes in [`Heliogrim.Test/TestArchetypes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/TestArchetypes.hpp#L72-L85):

```cpp
class TestTank :
	public InheritArchetype<TestTank, TestBody> {
public:
	using this_type = TestTank;
	constexpr static type_id typeId { "TestTank"_typeId };

	using layout = Extend<TestBody::layout, Slot<"turret", TurretStub>>;
	// ...
};
```

`Extend` places added slots in front of the base block (`[added slots][base block][actor]`), so every base slot keeps its distance to the actor and a plain, non-template function of the base (such as `TestBody::touchCamera`) stays correct for the derived class. `Override<"path", NewType>` replaces a slot's type with a derived type. If that moves any base slot, `Extend` fails with "Override changes a base slot's actor-relative offset: the base must provide deducing-this bodies (Overridable)". The base then wraps its layout in `Overridable<...>` and writes its logic as `void tick(this auto& self)` in an `.inl.hpp` (see `TestOverridable` / `TestOverrider`).

### Defining an archetype: one `.cpp`

All heavy template work happens in exactly one translation unit per archetype. It includes `ArchetypeDefinition.inl.hpp` and explicitly instantiates the base. From [`StaticGeometryActor.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Actors/Geometry/StaticGeometryActor.cpp#L1-L17):

```cpp
#include "StaticGeometryActor.hpp"

#include <Engine.ACS/Archetype/ArchetypeDefinition.inl.hpp>

import Engine.ACS;
import Engine.Graphics.Components;

using namespace hg;

StaticGeometryActor::StaticGeometryActor(cref<ActorInitializer> initializer_) :
	InheritArchetype(initializer_) {}

nmpt<StaticGeometryComponent> StaticGeometryActor::getStaticGeometryComponent() noexcept {
	return &get<"geometry">();
}

template class hg::InheritArchetype<StaticGeometryActor, Actor>;
```

The explicit instantiation defines `actorClass()`, a `constinit` function-local static built by `ActorClass::make<T>()`. A missing instantiation line or a missing include is a link error, not a runtime one. The `access::Layout<T>` specialisations of the components must be visible here because `make` also generates the layout dump: every slot type that is not trivially copyable needs one. The shipped archetypes get them by importing the component module (`import Engine.Graphics.Components;`); up to `a7252c7f` they included the component `.Layout.hpp` files.

### Registration

`RegisterActorClass` adds a class to the runtime lookup used by `FindActorClass(type_id)`. It is idempotent and returns `false` for `nullptr` or when another class already holds the type id. Template paths (`CreateActor<T>()`, `T::actorClass()`) do not need it. The editor registers its archetypes at boot in [`Editor.Boot/Boot/ActorInit.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Boot/Boot/ActorInit.cpp#L9-L16):

```cpp
void editor::boot::initActorClasses(_In_ [[maybe_unused]] ref<engine::ActorModule> module_) {
	std::ignore = RegisterActorClass<StaticGeometryActor>();
	std::ignore = RegisterActorClass<BoxShapeGeometryActor>();
	std::ignore = RegisterActorClass<SphereShapeGeometryActor>();
	std::ignore = RegisterActorClass<CameraActor>();
	std::ignore = RegisterActorClass<DirectionalLightActor>();
	std::ignore = RegisterActorClass<PointLightActor>();
}
```

Loading a level file uses a separate table: the serialization module's actor schemes. An archetype that should load from a level also needs `module_.addActorScheme(T::typeId, MakeArchetypeFnSet(&T::actorClass()))` (see `Editor.Boot/Boot/SerializationInit.cpp`). `Engine.Level` cannot resolve actor classes itself, so the scheme carries the class pointer.

### Slot memory

```hg-diagram
flowchart LR
    subgraph SLOT["one slot (stride bytes)"]
        direction LR
        PAD["front padding"] --> TUR["turret<br/>(added by Extend)"] --> BASE["base block:<br/>body, wheels[4] + hubs, camera"] --> ACT["actor object<br/>at actorOffset"]
    end
```

`LayoutInfo<Layout, Actor>` computes everything at compile time: entry offsets (parents before children, in tree order), `actor_offset` (the end of the component block), `slot_stride`, the minimum component alignment and a start bitmap. Alignment padding goes in front, so an entry's distance to the actor depends only on the layout.

A `ClusterRegion` hands out raw slots; it never constructs anything. Chunks are `max(16 KiB, stride rounded up to 4 KiB)`, aligned to at least a cache line, with a live mask, a retired mask, one handle per slot and counters (`live`, `capacity`, `holes`, `churn`) that no policy reads yet. There is one region per archetype per handle domain. A `Level` acquires its domain on first use (`Level::domain()`); the volatile domain `0` holds every actor that is not mounted. The registry owns domain lifetime (ruling 55): an emptied domain is freed, except one that is kept as the spare for the next `acquireDomain`.

`ArchetypeOps::construct` builds components in entry order with a new `ComponentGuid`, an owner pointer and the parent pointer, then the actor with an `ActorInitializer` whose `_archetype` is set. `Actor`'s constructor uses that to find its root component (entry 0) in front of itself. `destroy` runs the actor destructor first, then components children-first.

`Actor::getComponents()` returns a `ComponentRange`. For an archetype actor it walks the class's shared offset table from the slot base; `contains(ptr)` is a range check plus one bitmap test. For a dynamic actor it walks the `CompactSet`.

### Handles, references and the epoch

```cpp
// Key as built at f4ed2f8db (rulings 50 to 52): 64 bit uid (never reused) | 32 bit location (12 bit domain | 20 bit slot) | 32 bit spare.
```

Each domain has a paged `HandleTable` (4096 entries per page) whose entries hold an actor address and its uid. A key resolves only while its slot holds the same uid, so a stale key resolves to `nullptr`, never to another actor; a released slot is free at once, because uids are never reused. A miss falls back to the move map: `uid -> location` for actors that changed domain, written by `moveActor` (not when leaving the volatile domain) and erased on destroy. Pooled actors take a key in the volatile domain at creation and a new location when mounted. Mounted actors are also indexed by guid (`Registry::contains(ActorGuid)`, rulings 46 and 54).

`ActorRef<T>::of(actor)` reads the actor's key and returns `None` for `nullptr` or a volatile actor; `get()` returns `Opt<ref<T>>` and re-resolves through the registry only when the global `Epoch` changed since the last call, checking the class against `T` and healing the location in its stored key. `ComponentRef<T>::of(component)` stores the owner's uid and location plus the component's serial; `get()` resolves the owner, then the serial (the entry index for a sealed actor, a search of the component set for a pooled one) and checks the type. Both work for pooled actors since ruling 44. The offset-as-cache idea of rulings 42, 44 and 52 is built: a sealed serial is the entry index into the offset table.

The epoch is bumped by every move between domains (`moveActor`), every archetype or pooled destroy, `destroyComponent`, every `releaseDomain`, and by housekeeping when slots were reclaimed or moved.

### Lifecycle

```hg-diagram
sequenceDiagram
    participant U as Caller
    participant R as Registry
    participant L as Level
    participant Q as SceneComponentQueue
    participant S as Scene systems
    participant H as ActorHousekeeping
    U->>R: CreateActor<T>() (volatile domain 0)
    U->>U: configure via get<"...">()
    U->>L: addActor(VolatileActor)
    L->>R: moveActor(actor, level.domain())
    R-->>L: new address (old slot retired, epoch bumped)
    L->>Q: registerComponents (add per component)
    Note over Q,S: GameScene::broadcast commits the queue
    Q->>S: add(meta, batch)
    U->>L: destroyActor(actor)
    L->>Q: unregisterComponents (remove per component)
    L->>R: VolatileActor::destroy: destroy now, retire slot
    H->>R: housekeep: barrier moves, commit releases, reclaim slots
    H->>S: relocate(table) per moved chunk
```

**Create.** `CreateActor<T>()` on an archetype allocates one slot in the volatile domain and runs `construct`. It does not touch any scene. `CreateActor(class_, SerializedActor)` first checks that the record has the type, guid, label and components keys and the right type id, then creates and hydrates; a rejected record never holds a slot.

**A guid can only live once.** `Registry::createActor<T>(domain, guid, initializer)` returns `nullptr` when a pooled actor of type `T` with that guid is alive, and leaves the first actor untouched (a debug assert comes first; test `GuidTableDeathTest.CreateActorWithLiveGuidKeepsFirst`). The check is per type: if an actor of another type holds the guid, the new actor is created, but the guid table keeps the first one and logs "Duplicate actor guid ..." (also a debug assert). A level load checks all guids before it homes anything and rejects the whole load.

**Mount.** `Level::addActor` relocates an archetype actor from another space into the level's region (`ops.relocate`, then `retire` on the old slot), inserts it into the level's actor set, sets its level and, if the level is committed to a universe, registers its components. It returns the new address. `hg::Universe::addActor` does the same on the root level and returns `ActorRef::of(...)`.

A pooled actor is not moved on mount: it only takes a new key in the level's domain, keeping its uid. If no domain is left, or the domain is full, `addActor` returns `nullptr` and the actor is destroyed with the `VolatileActor` it was passed in.

**Spawn.** `SpawnActors(class_, count, init, universe, level = None)` allocates directly in the level's space, so mounting needs no move. Construction is batched per contiguous run of slots; `init(actor, index)` runs per actor before it is mounted; scene registration stays per component. `SpawnActor(class_, universe)` is `SpawnActors` with one actor on the root level.

**Register.** Components are not added to scene systems directly. `Actor::registerComponents` calls `IComponentRegisterContext::add` per component (archetype entries are already ordered parent before child). For a `GameScene` the context is its `SceneComponentQueue`, which keeps only `SceneComponent`s, groups them by meta class under a `SpinMutex`, and applies removals then additions in `commitChanges`, called from `GameScene::broadcast` and the queue's destructor. `Universe::commitLevel` registers all actors of a level added later.

**Destroy from a level.** `Level::destroyActor` unregisters the components (queued), drops the actor from the level and destroys it through `VolatileActor<>::destroy`; it returns `false` for an actor that is not in the level. `hg::Universe::destroyActor` finds the actor's level and does the same. There is no unmount back to the volatile domain (ruling 55); `Level::removeActor` and `hg::Universe::dropActor` of `a7252c7f` are gone.

**Destroy.** Dropping a `VolatileActor` calls `VolatileActor<Actor>::destroy`, which asserts (debug only) that the actor is not in a universe. An archetype actor is destroyed at once: destructors run, the handle is released and the slot is *retired*, not freed, so a raw pointer taken earlier in the frame never aliases a new occupant. A dynamic actor hands each component to `Housekeeping` for deferred release and erases the actor from its pool at once.

**Housekeeping.** `ActorHousekeepingStage` runs after `ScenePostProcess` and `ActorTickPostPhysics`, writing `Registry` and `SceneBase`; its task is made with the default lane (`Lane::eInherit`). It calls `Registry::housekeep`:

1. `RelocationBarrier::apply()`: queued chunk moves, highest chunk first per region; returns one `RelocationTable` per move.
2. `Housekeeping::commit()`: releases pending dynamic components from their pools, then `reclaimSlots()` makes retired slots claimable and frees chunks left empty.
3. Each table goes to every scene system of every live universe via `SceneSystemBase::relocate(table)`. The render and physics systems remap their models' owner pointers with `RelocationTable::lookup`.
4. The epoch is bumped if anything was reclaimed or moved.

**Shutdown.** `core::Universe::~Universe` uncommits every level (queues component removals). `Level::~Level` destroys every actor it still owns; the emptied domain stays with the registry, which keeps it as the spare or frees it (test `Spawn.LevelDeathLeavesDomainToRegistry`). `Registry::~Registry` commits housekeeping one last time, then releases every domain it still holds; live actors in one are reported, asserted on in debug builds and destroyed.

### Relocation

Only one producer exists: `Registry::debugMoveRequest(domain, class, chunk)` builds a `MoveRequest` that empties one chunk into the region's other chunks; `registry.relocation().enqueue(request)` queues it for the next housekeeping. `ops.relocate` memcpy's the slot when every slot type is `relocatable_v` (the default for every type), else move-constructs the non-relocatable components. It then move-constructs the actor's label and component set over their byte copies, and re-stamps every component's owner and parent pointer from the layout instead of offsetting them.

Mount moves (`moveActor`) do not go through the barrier and produce no table: they happen while the actor is not registered with any scene. A move out of a level domain writes a move-map entry instead.

### References in a level load

An `ActorRef` or `ComponentRef` field saved in a level is bound once every actor of that load exists, so it may point to an actor later in the file. Reasons and owner calls: [serialization design §15](../../topics/serialization-and-reflection/serialization-design.md#15-post-materialize-reference-resolution-w017).

**Declaring.** A type lists its ref fields. Structured load and save use `access::StructureRefs<T>::refs` (`{name, member}` pairs). The layout path uses `access::Layout<T>::refs`. An archetype actor declares refs in its slot types, not on the actor, and a slot type with both lists must name the same members in the same order. A derived type lists its base's refs too. Static asserts check these rules. A type without refs gets no resolve code.

**Saved form.** Under the field name: an `ActorRef` is the target actor guid. A `ComponentRef` is `actor` plus `entry` (entry key, for an archetype slot) or `component` (component guid). An empty ref writes nothing. Generic scheme code writes the refs before it calls the type's `serialize`.

**Load order** (`Engine.Level/Level.Structured.cpp`):

1. **Read.** Each actor record is deserialized. After each `hydrate`, one entry per saved ref goes into the load's `acs::PendingRefs` list; the field stays empty. An entry holds no address: owner index, holder, ordinal, target, bind function, field name and expected type. A failed actor or component record drops its entries. A rejected load stops here.
2. **Home.** Every staged actor gets its home in the level. If one gets none, the level is marked and its entries are skipped.
3. **Resolve.** `resolvePending` finds each target by guid (`Registry::findHandle`), then the component, checks the type and writes the handle or key. A field that code already filled is left alone.
4. **Report.** `reportUnresolved` warns once per failed entry and marks the owning actor.
5. **Publish.** `Universe::publishActors` registers the components with the scene.

**Cost.** Load time grows linearly with the number of actors: the record sequence continues from the last record it read ([`SeqSlot::getRecord`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Serialization/Structure/SeqSlot.cpp#L98-L147)), and the duplicate checks use hash sets. Read a sequence front to back; going back to an earlier index starts again at the first record. PR [#573](https://github.com/Heliogrim/Heliogrim-Engine/pull/573) measured 16,000 actors in RelWithDebInfo at about 0.22 s, from 4.2 s before.

**Layout path.** `ops.resolveLayout` pushes the same entries for a layout dump; its caller owns the list and calls the two pass functions. The op is `nullptr` for an archetype with neither asset refs nor refs. Call it only after `loadLayout` succeeded on the same input. Today only tests call it.

**Warnings and save.** A missing actor, a missing component or a wrong type gives `unresolved-reference` (SER 16) at `actor <guid> / <holder> / <field>`, with a note about the target. The holder is the entry key, `actor` or the component guid; a layout ref has the field `ref #<ordinal>`. `checkSaveAllowed` then refuses the save (`save-refused`) because the actor is marked. It also refuses when a non-empty ref's target is gone, with a note naming the actor and the field. A load without a pending list marks an actor that has saved refs.

## Debugging

- `registry.handleOf(actor)` gives the key; `handle.domain()` tells volatile (`volatileDomain`, `0`) from mounted, `handle.uid()` is the identity. `registry.resolve(handle)` and `resolveComponent(componentKey, typeId)` show whether a ref should resolve.
- `actor.getArchetype()` is `nullptr` for a dynamic actor.
- `registry.region(domain, class)->stats(chunk)` and `chunkCount()` show live slots, holes and churn per chunk; `forEachChunk` walks the live masks.
- `registry.forEachSpan<T>(fn)` visits every live component of type `T` (or derived, when `T` has its own meta class) as strided `ComponentSpan`s across all levels, detached actors excluded.
- A `layout_hash` mismatch makes `loadLayout` return a `LayoutError` of kind `eMismatch` and leaves the slots untouched; a missing key makes `CreateActor(class, serialized)` return a null actor instead of crashing, and the reason is reported on the record slot.
- "Tried to register actor components in a mismatching scene." is logged when an actor already bound to one universe is registered with another.
- `registry.debugLiveEntries(domain)`, `hasDomain(domain)`, `moved()` and `debugMovedCount()` show how many keys a domain holds and which actors were rehomed.
- Logged errors: "Level cannot mount an actor: no handle domain is left.", "Cannot spawn actors: no handle domain is left for the level.", "Releasing domain ... that still holds ... live actors; destroying them." and "Duplicate actor guid ... in a homed actor" (a debug assert follows each of the last two).
- An `ActorRef` that keeps resolving to `None` after mount was usually taken before the mount (`of` on a volatile actor returns `None`), or names a different class than its `T`.

## Limits and known issues

- **References (W01.8)**: they are bound only by a level load. A target that is not mounted at that moment (another level or cell that loads later) warns and there is no retry. Editor undo and re-load are not covered. `resolve_layout` has no bounds check of its own. No test covers a load where only some actors get a home.
- **Ticks do not run.** `ops.tick` is generated when the archetype (or a base) has `tick()`, but `ActorTickStage` only reads `getComponents()` (`// TODO: Tick actor`); nothing calls it.
- **No compaction.** The barrier and tables work end to end, but the only move producer is `debugMoveRequest`, used by tests.
- **`CloneActorInto` is `todo_panic`.** `removeComponents` no longer exists at `f4ed2f8db`; `destroyComponent` removes one component of a pooled actor.
- **Chunks come from the global heap** (`operator new`), not a page allocator, so freed chunks do not return to the OS. A `shortcut:` notes this.
- **Linear scans.** Finding a free chunk scans the region (a `shortcut:` for a few hundred chunks). `locate` no longer scans spaces: it reads the actor's key and binary-searches the region's chunks by address.
- **Domain limits.** 4095 domains per process and about one million live entries per domain (20-bit slot); a level that cannot get a domain cannot mount or spawn. Uids are 64 bit and never reused, so the earlier index retirement is gone.
- **Components still hold `CachedActorPointer`**, a guid plus raw pointer, re-stamped on relocation; it was not replaced by `ActorRef`. Ruling 49 decommissions it.
- **Scene registration is per component**, not per span, even for batch spawns.
- **Dynamic actors** keep the old pools, guid lookup and component-by-component release.
- **Cross-actor sends are not wired to ticks.** The reactor core (record path, barrier, build pass; [PR #350](https://github.com/Heliogrim/Heliogrim-Engine/pull/350)) is on `master`, but no tick or stage runner uses it yet; see [reactors](../reactors/index.md).
- **Rulings not built yet**: uids are not translated on links (ruling 53, needs networking); de-optimising a sealed actor that needs an extra component ("spec 11" in `rejectSealed`) and instances with promotion to an actor (ruling 17, `TargetKind::eInstance` is reserved) have no code. See [actor system](../../topics/actors-and-scene/actor-system.md) 4.5 and the [storage exploration](../../topics/actors-and-scene/acs-storage-exploration.md) for the chunk plan.
- **Stale doc comments in the code**: `hg::Universe::addActor` says pooled actors get `None` (they get a ref), and `ArchetypeOps::tick` says it is null unless the archetype itself declares `tick` (an inherited `tick` counts, test `TestTickerChild`).

## Changing it

- Layout rules: `Engine.ACS/Archetype/Layout.hpp` (user templates) and `LayoutInfo.hpp` (offsets, paths, `Extend` / `Override` checks). Name lookup for `get`: `Engine.ACS/Archetype/InheritArchetype.hpp`.
- Generated operations: `ActorClass::make` in `ArchetypeDefinition.inl.hpp`; serialization in `ArchetypeStructured.inl.hpp` (records keyed by slot path such as `body/wheels/2/hub`) and `ArchetypeLayout.inl.hpp` (binary dump with `ActorRef` / `ComponentRef` fixups). A new field that affects layout must go into `layout_hash`.
- Storage and references: `Engine.ACS/Cluster/*`, `Engine.ACS/Handle/*`, and the archetype section of `Registry.cpp`. Mount, destroy and spawn: `Engine.Level/Level.cpp` and the free functions at the end of `Engine.ACS/Actor/Actor.cpp`. Shipped archetypes: `Heliogrim.Actors/`.
- A new scene system that stores component or owner pointers must override `SceneSystemBase::relocate(table)`.
- Tests: `Heliogrim-Engine.ACS.Test` (layout offsets, `Extend`, cluster region, handle table, pool) and `Heliogrim-Heliogrim.Test` (archetype access, spawn and batch spawn, relocation through the barrier, structured and layout serialization, `ComponentRange` and its benchmark against `CompactSet`, the `SceneComponentQueue` stress test).
- More tests at `f4ed2f8db` in `Heliogrim.Test`: `GuidTable.cpp` (guid index), `ComponentKeys.cpp` (serials and `ComponentRef`), `PooledComponentRelease.cpp`, `Target.cpp` and `ReactorBuildShapes.cpp` (reactor sends on real archetype actors), and the `DomainLifecycle` suite in `ArchetypeSpawn.cpp`.
