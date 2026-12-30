# Physics

**Status**: <span class="hg-status accepted">implemented</span> for boxes and spheres, queries, contact records and body tiers; merged 2026-12-20 with [PR #502](https://github.com/Heliogrim/Heliogrim-Engine/pull/502). Removed colliders are handled since [PR #454](https://github.com/Heliogrim/Heliogrim-Engine/pull/454) (2026-12-16). In the running engine physics advances at 1/1000 of real time, see [Limits](#limits-and-known-issues).
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/commit/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, checked by reading the code; nothing was built or run. Not rechecked: the root `Options.cmake` and the vendored Jolt build. Snippets are copied from `Engine.Physics.Test` and the editor.
**Modules**: `Engine.Physics`, `Engine.Physics.Jolt`, `Engine.Physics.Scene`, `Engine.Physics.Scene.Model`, `Engine.Physics.Components`, `Engine.Physics.Schedule`, `Engine.Physics.Test` (see the [module map](../../architecture/modules.md#enginephysics)).
**Related**: [physics v2 design](../../topics/physics-cloth/physics-v2-design.md) (reasons and rulings), [Jolt exploration](../../topics/physics-cloth/physics-exploration.md) (measurements), [work page](../../topics/physics-cloth/work.md), issue [#114](https://github.com/Heliogrim/Heliogrim-Engine/issues/114).

## Overview

The physics layer simulates rigid bodies with Jolt behind engine types. A collision component on an actor becomes a body in the physics world of its scene. The world steps once per frame, and the result is written back to the component.

```hg-diagram
flowchart LR
    C["Box and sphere<br/>collision components"] --> S["PhysicsSceneSystem<br/>and its models"]
    Q["PhysicsQueryService"] --> S
    S --> W["PhysicsWorld"]
    W --> J["Jolt"]
    W --> F["FiberJobSystem"]
    F --> SCH["Fiber scheduler"]
    S -->|"readback"| C
```

### Which layer to use

| You want to | Use | From |
|---|---|---|
| give an actor a collider | `BoxShapeCollisionComponent`, `SphereShapeCollisionComponent` | `Engine.Physics.Components` |
| ask what a ray or shape hits | `PhysicsQueryService` | `Engine.Physics.Scene` |
| read contacts | `PhysicsSceneSystem::events()` | `Engine.Physics.Scene` |
| create bodies without a component, or run a world of your own | `PhysicsWorld`, `ShapeFactory`, `PhysicsBackend` | `Engine.Physics.Jolt` |
| name handles, descriptions, hits and records | `BodyHandle`, `ShapeHandle`, `BodyDesc`, `ShapeDesc`, `RayHit`, `ContactRecord` | `Engine.Physics` |

### What never leaks from Jolt

- Only `Engine.Physics.Jolt` and the physics tests name `JPH::` or include a Jolt header. The headers of `PhysicsBackend`, `PhysicsWorld` and `ShapeFactory` are free of Jolt types, although they live in that bundle. Its Jolt-facing headers are excluded from the module.
- Positions cross the layer as `math::WorldPosition`. Origin-relative Jolt positions stay inside the bundle.
- Bodies and shapes are handles, never pointers.

There is no virtual backend interface: Jolt is chosen at compile time ([ruling P1](../../topics/physics-cloth/physics-v2-design.md#10-owner-rulings-2026-12-19-and-2026-12-20)).

## Quick start

Add a collider to an actor. This is the editor's own action, from `Editor.UI.Panel/Scene/Hierarchy/SceneHierarchyView.cpp`:

```cpp
auto root = actor_->getRootComponent();
actor_->addComponent<SphereShapeCollisionComponent>({ .autoRegister = true, .parent = root });
```

The body appears at the next scene broadcast. What you get depends only on the component type:

| Component | Size field (default) | Body |
|---|---|---|
| `BoxShapeCollisionComponent` | `extent`, the full edge lengths (1, 1, 1) | static, layer `eStatic`, never moves by itself |
| `SphereShapeCollisionComponent` | `radius` (1) | dynamic, layer `eMoving`, tier `eFull`, falls under gravity |

!!! warning "`isStatic` and `isTrigger` do nothing yet"
    Both flags are stored and serialized, and the editor shows them for the box, but no model reads them. A sphere is simulated even though its `isStatic` defaults to `true`.

## Concepts

**Backend, world, scene.** The `Physics` core module owns one `PhysicsBackend`. A second registered backend in the process panics. The backend makes worlds and owns the shape cache. Each `PhysicsSceneSystem` creates one `PhysicsWorld` in `prepare()` and drops it in `cleanup()`; without `prepare()`, colliders create no body. `GameScene` has a physics system, `PreviewScene` does not.

**Handles.** A `BodyHandle` holds Jolt's body id: an index and a sequence number. It belongs to one world. A handle of a destroyed body stays dead when its index is reused; test it with `alive()`.

**Shapes.** `ShapeFactory::acquire` returns the same handle for equal descriptions and counts references. Every `acquire` needs one `release`. The factory is shared by all worlds and is not synchronized.

**Motion, tier and layer.** `MotionType` is what the body may be at most. `BodyTier` is how it is simulated now:

| Tier | A dynamic body is | Use |
|---|---|---|
| `eFull` | dynamic | full simulation |
| `eProxy` (default of `BodyDesc`) | kinematic | moved from outside, no gravity |
| `eFrozen` | outside the broad phase | not simulated, invisible to queries and contacts |

A static or kinematic body keeps its motion type in every tier. There are two object layers: `eStatic` collides only with `eMoving`, and `eMoving` collides with both.

**Precision.** `math::WorldPosition` always holds doubles. A world has one origin, fixed at creation, and Jolt sees positions relative to it. The [precision option](#configuration) decides whether Jolt stores them as double or float. Scene worlds use the origin (0, 0, 0). Components still store float, so a scene body loses precision on every write to and from its component until W07.2 lands.

**Errors.** Misuse panics in every build: a stale shape handle, a cast with zero length, too many bodies, or a contact limit that is too small. A query that hits nothing returns `None`.

### Who may call what, and when

| Call | Rule |
|---|---|
| `createBody`, `destroyBody`, `requestTier`, `setTransform`, `transform`, `drainEvents` | the creation context, between steps, never during `step` |
| `rayCast`, `shapeCast`, `overlap` | from several threads at once, also beside creation, destruction and `setTransform`, but never during `step` |
| `shapeCast`, `overlap` | also not while a shape is acquired or released |
| `step` | one caller, on a fiber or a plain thread; asserts on an affine thread |

A frame stage gets this order by declaring `PhysicsSceneSystem` in its reads or writes ([declaring a stage](../scheduler/task-graph.md#declaring-a-stage)).

## Recipes

### Cast a ray into a scene

`PhysicsQueryService` is a small value over a scene system. Create it where you need it; it is not registered on the scene. From `Engine.Physics.Test/Query.cpp`:

```cpp
const auto service = PhysicsQueryService { _system };
const auto from = math::WorldPosition { math::dvec3 { 0.0, 0.0, -10.0 } };
const auto delta = math::fvec3 { 0.F, 0.F, 20.F };
```

```cpp
const auto hit = service.rayCast(from, delta);
ASSERT_TRUE(hit.has_value());
EXPECT_TRUE(_system.world()->alive(hit->body));
EXPECT_NEAR(hit->point.asDouble().z, -1.0, 1e-3);
```

In a stage, get the system with `universe->getScene()->getSceneSystem<PhysicsSceneSystem>()`, as `PhysicsTickStage.cpp` does.

- `delta` is the whole path, not a direction. `fraction` is the share of it travelled.
- `overlap` clears its output first and returns each body once, in no stable order. Sort it if order matters.
- A shape cast that starts overlapped and moves outward reports no hit.
- A hit gives you a `BodyHandle`. There is no way yet to get from it to the component or actor.

### Run a world without a scene

From `dropBox` in `Engine.Physics.Test/World.cpp`, shortened: the floor body is left out.

```cpp
auto backend = PhysicsBackend {};
backend.setup();
backend.start(4u);

const auto boxShape = backend.shapes().acquire(ShapeDesc {});
```

```cpp
auto world = backend.makeWorld(PhysicsWorldDesc { .origin = origin_ });
```

```cpp
const auto box = world->createBody(
	BodyDesc {
		.shape = boxShape,
		.motion = MotionType::eDynamic,
		.layer = ObjectLayer::eMoving,
		.tier = BodyTier::eFull,
		.position = origin_ + math::dvec3 { 0.0, 5.0, 0.0 }
	}
);

for (auto step = 0; step < 120; ++step) {
	world->step(1.F / 60.F, 1u);
}

end = world->transform(box).first - origin_;
```

- Set `.tier = BodyTier::eFull`, or the body does not fall: the default tier is `eProxy`.
- `start` needs a running scheduler.
- Drop the world, release the shapes, then destroy the backend. `destroy()` asserts on live worlds and shapes.
- Inside the engine, use `Physics::get()->backend()` instead of a new backend.

### Read contacts

Contacts are recorded only for pairs in which at least one body was created with `.contactEvents = true`. With your own world, drain after every step (`Engine.Physics.Test/Events.cpp`):

```cpp
world->step(dt, 1u);
auto events = PhysicsEvents {};
world->drainEvents(events);
```

For a scene, `PhysicsReadback` drains the world and `PhysicsSceneSystem::events()` returns the batch until the next readback. Do not drain a scene's world yourself. The box and sphere models do not opt in, so today a scene batch holds only contacts of bodies you created on its world yourself.

| Rule | Consequence |
|---|---|
| A batch is sorted by kind, bodies, point and normal, with `a < b` | `eAdded` records come before `eRemoved` |
| Jolt reports per sub-shape pair | one body pair can give several records |
| Sleep does not end a contact | no `eRemoved`; waking reports `eAdded` again, so handle it idempotently |
| Destroying a body may give no `eRemoved` | treat the destruction as the end of all its contacts |
| `eRemoved` has no point or normal | do not read them |
| Records over the cap are dropped | check `overflowCount`; a warning is logged |

### Switch the tier of a body

Create the body with `.allowTierSwitch = true`, then request the tier between steps:

```cpp
world_.requestTier(body, BodyTier::eFrozen);
```

The switch happens at the start of the next `step`; the last request wins and the handle stays valid. A switch from proxy to full keeps the velocity. Switch bodies while they are awake: freezing a sleeping body may lose its `eRemoved`. Component bodies are not created with `allowTierSwitch`, so a request on one panics.

## Reference

Links go to the header at the verified commit.

| Type | Purpose |
|---|---|
| [`Physics`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics/Physics.hpp) | core module; `backend()` |
| [`PhysicsBackend`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Jolt/PhysicsBackend.hpp) | `setup`, `start(width)`, `stop`, `destroy`, `makeWorld`, `shapes`, `width`, `doublePrecision` |
| [`PhysicsWorld`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Jolt/PhysicsWorld.hpp) | bodies, tiers, step, events, queries |
| [`ShapeFactory`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Jolt/ShapeFactory.hpp) | `acquire`, `release`, `liveShapes` |
| [`BodyDesc`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics/BodyDesc.hpp) | creation parameters; a `mass` of 0 is computed from the shape |
| [`ShapeDesc`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics/ShapeDesc.hpp) | box half extent or sphere radius, at least 0.05 |
| [`RayHit`, `ShapeCastHit`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics/QueryHit.hpp) | body, point, normal, fraction |
| [`PhysicsEvents`, `ContactRecord`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics/PhysicsEvents.hpp) | contact batch of one step |
| [`PhysicsWorldDesc`, `PhysicsWorldLimits`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics/PhysicsWorldLimits.hpp) | origin and capacity of a world |
| [`PhysicsSceneSystem`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Scene/PhysicsSceneSystem.hpp) | `world()`, `events()`, scene hooks |
| [`PhysicsQueryService`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Scene/PhysicsQueryService.hpp) | `rayCast`, `shapeCast`, `overlap` on a scene |
| [`WorldPosition`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Common/Math/WorldPosition.hpp) | double position; `asDouble`, `relativeTo` |

### Configuration

| Setting | Default | Effect |
|---|---|---|
| `HELIOGRIM_PHYSICS_DOUBLE_PRECISION` (CMake, root `Options.cmake`) | ON, according to PR #502 and ruling O6; the file was not rechecked | sets Jolt's `DOUBLE_PRECISION`. The test `PhysicsBackend.PrecisionFollowsOption` compares both sides |
| `PhysicsConfigProperty::eWidth` | 0 = automatic | how many Jolt jobs run at once. Automatic is half the workers, from 1 to 8. A set value is limited to the worker count; if it equals the hardware thread count, a warning is logged and it is lowered by one |

`PhysicsWorldLimits`, per world:

| Field | Default | When it is exceeded |
|---|---|---|
| `maxBodies` | 1,024 | `createBody` panics |
| `maxBodyPairs` | 65,536 | `step` panics and names the limit |
| `maxContactConstraints` | 10,240 | `step` panics and names the limit |
| `maxContactEventsPerStep` | 65,536 | records are dropped and counted |
| `maxBodyMutexes` | 0 | passed to Jolt unchanged |

Scene worlds always use the defaults; there is no setting for them.

## Performance

There are no numbers for the merged code on this site. The [exploration](../../topics/physics-cloth/physics-exploration.md#5-results) measured the earlier spike: there double precision cost 1.2 to 5.3 % median step time on the pile scene, within the accepted 10 %.

- Memory: a world keeps its temp block for its whole life, 10 MiB at the default limits. The size is 880 B per contact constraint plus 64 B per body plus 1 MiB, in whole MiB, and at least 10 MiB. Raise `maxContactConstraints` with care.
- Bodies that leave `eFrozen` in one step are added as one batch. A code comment gives the reason: adding them one by one cost 64 ms more on the next step at 10,000 bodies.
- `FiberJobSystemTest.DISABLED_PileStepTime` and `DISABLED_TierSwitchSpike` print timings when they are enabled.

## How it works

### One frame

```hg-diagram
flowchart LR
    B1["SceneBroadcastPrePhysics<br/>add and remove bodies"] --> U1["SceneUpdatePrePhysics<br/>component to body"]
    U1 --> T["PhysicsTick<br/>step"]
    T --> R["PhysicsReadback<br/>drain events,<br/>body to component"]
    R --> B2["SceneBroadcastPostPhysics<br/>add and remove bodies"]
    B2 --> U2["SceneUpdatePostPhysics<br/>component to body"]
    U2 --> P["ScenePostProcess<br/>erase dead models"]
```

1. A registered component waits in the scene's queue. Either broadcast hands it to `PhysicsSceneSystem::add`, which creates the matching model from `Engine.Physics.Scene.Model`. The model acquires the shape and creates the body.
2. `update` copies the universe location and rotation of every component to its body. It ignores the phase flag, so it runs twice per frame. Scale is not used.
3. [`PhysicsTickStage`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Schedule/PhysicsTickStage.cpp) steps the world of each current universe, one after another, with the frame delta and one collision step. There is no fixed time step.
4. [`PhysicsReadbackStage`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Schedule/PhysicsReadbackStage.cpp) drains the contacts and writes each body's pose to its component, also for static boxes.
5. On removal the model destroys its body, releases its shape once and clears its owner. `update`, `clear` and `cleanup` skip such a model, and `ScenePostProcess` erases it. This is the fix of [#187](https://github.com/Heliogrim/Heliogrim-Engine/issues/187).

### Threads

Jolt runs on the fiber scheduler, not on its own thread pool. The pool exists only in the tests, as the reference for `FiberJobSystemTest.StepMatchesThreadPool`.

- [`FiberJobSystem`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Jolt/FiberJobSystem.cpp) turns each Jolt job into one scheduler task in the lane of the code that queued it. At most `width` jobs are in flight. The rest wait in a first-in, first-out list.
- `step` parks the calling fiber until the jobs are done. The caller does not run jobs itself.
- Contact and activation callbacks only copy a record into the buffer of their worker. They touch no component and must never suspend. Callbacks on other threads share one extra buffer behind a spin lock.

**Stop rule.** No step may be running when physics stops. The engine first stops the sub-modules, removes the universes and waits until they are destroyed, then stops the core modules, and the scheduler goes last. A violation panics in one of three places: a step on a stopped backend, a wait after the scheduler began stopping, or destroying the job system with unfinished jobs.

### Temp allocator

Each world owns a [`PhysicsTempAllocator`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Jolt/PhysicsTempAllocator.cpp): one persistent block, used as a stack. When the block is full, it takes memory from the heap instead of aborting, and logs one warning for that step.

## Debugging

| Sign | Meaning |
|---|---|
| A sphere hangs in the air in the editor or game | the time step is 1000 times too small, see below |
| Your own dynamic body does not fall | it has the default tier `eProxy` |
| "authored radius ... is below the minimum" | the size was raised to 0.05 (box half extent or radius) |
| "Physics temp block (...) was full" | the step fell back to the heap |
| "Physics events: ... records were dropped" | raise `maxContactEventsPerStep` |
| Panic "exceeds PhysicsWorldLimits::maxBodies" | more than 1,024 colliders in one scene |
| Assert in `PhysicsBackend::destroy` | a world or shape is still alive |

## Limits and known issues

- **Physics runs at 1/1000 of real time in the engine.** `Timing` stores seconds, `getDeltaTime(std::chrono::seconds)` divides by 1000 again, and `PhysicsTickStage` passes that value on ([`Timing.cpp#L31`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Core/Timing.cpp#L31), [`PhysicsTickStage.cpp#L27`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Schedule/PhysicsTickStage.cpp#L27)). It is finding F1 of the [frame pacing exploration](../../topics/engine-loop/frame-pacing-exploration.md#10-findings-to-file-as-issues-not-designed-around). The physics tests pass their own time step, so they do not show it. Filed as [#601](https://github.com/Heliogrim/Heliogrim-Engine/issues/601).
- Shapes are boxes and spheres only. There are no convex, mesh, heightfield or compound shapes, and no constraints, characters, vehicles or ragdolls (W34.3).
- The layer has no calls for velocity, impulses, gravity, friction or restitution.
- Components cannot choose motion, tier, mass or contact events.
- Queries take no filter: no layer mask and no ignored body. They return the closest hit only.
- Nothing outside the tests uses the query service, the tiers or the events. The two actor stages after the readback are empty; dispatch to handlers is [#275](https://github.com/Heliogrim/Heliogrim-Engine/issues/275).
- `OriginPolicy::ePerRegion` is reserved and panics.
- The input flush stage, the tier policy hook and the debug renderer bridge of the [design](../../topics/physics-cloth/physics-v2-design.md#7-the-step-in-the-engine-loop) are not built.
- The deterministic profile is not built (W34.4).

## Changing it

- **A new shape**: extend `ShapeKind` and `ShapeDesc` (with `operator==` and `contentHash`), then `createShape` in `ShapeFactory.cpp`.
- **A new collider component**: add the component, a model derived from `PhysicsSceneSystemModel`, and a line in `registerTypeMappings` in `PhysicsSceneSystem.cpp`.
- **The width cap**: `FiberJobSystemCap.tla` models it. Run it again after a change to `tryAdmit`, `runJob`, `bodyDone` or the destructor.
- **A Jolt update**: a `static_assert` in `PhysicsTempAllocator.cpp` fails if the contact constraint size changed. Then derive `tempBlockBytes()` again.

Tests in [`Engine.Physics.Test`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Physics.Test):

| File | Covers |
|---|---|
| `World.cpp` | backend lifecycle, shapes, handles, limits |
| `Scene.cpp`, `SceneHarness.hpp` | components, models, update and readback |
| `Query.cpp` | the three queries and the service |
| `Events.cpp` | order, sleep, destroyed bodies, overflow |
| `TierSwitch.cpp` | tiers, up to the body limit |
| `FiberJobSystem.cpp` | barriers, width cap, stop rule, same result as the thread pool |
| `TempAllocator.cpp` | heap fallback and block size |
| `LargeWorld.cpp` | boxes 100 km from the origin |

Not covered: `ScenePostProcess` erasing dead models, `update` after a removal, and the two frame stages with a live universe. A test harness for the scene system was asked for in [#469](https://github.com/Heliogrim/Heliogrim-Engine/issues/469); `SceneHarness.hpp` provides most of it.
