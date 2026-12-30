# Physics v2: Wrapper Layer with Jolt Behind It (Design)

**Status**: <span class="hg-status design">design</span>. W34.1 on the [work page](work.md), written 2026-12-19 with the owner present. Owner calls P1 to P8 were ruled on 2026-12-19 (section 10); P3 and P7 are ruled "for now". Inputs: the [W34.0 exploration](physics-exploration.md) (sections 2.1, 7, 8, 16), the [engine loop](../engine-loop/engine-loop-exploration.md) 5.2k and 5.2l, [task graph design](../concurrency-fibers/task-graph-design.md) 8.1 and 8.2, [large-world design](../render-graph-gpu-driven/large-world-design.md) section 8 and ruling 19, and [lanes](../../systems/scheduler/lanes.md). Code read at engine master `47c327dd5`.

## 1. Scope and inputs

This page designs the layer between the engine and Jolt: the seam types, the job system on the fiber scheduler, width and reserve, precision and the physics origin, the step in the engine loop, body tiers, the debug renderer per role, and verification. It does not implement anything. The plan (shapes and queries first, then characters, vehicles, ragdolls) is written from this page in a later session.

Binding, not reopened here: Q34.1 (double precision accepted at or below 10% cost; the wrapper is the seam for changing Jolt), Q07.2 and W07.1 option E (explicit physics origin, precision per project, FMA allowed by C8), Q34.2 (design level 3 body tiers, implement level 2, nothing blocks a tier switch), Q34.3 (debug renderer only in roles with a GPU), the engine-loop physics rulings (event queue, XPBD agent solver, contact streaming, handler dispatch), and the 2026-12-19 rulings (fiber job system with an engine-set physics width, precision ranges float about 5 km, double about 1,000 km, a physics origin per region beyond that, no broad-phase patch, the two prototype scheduler commits dropped, the spike code not carried over, worker stickiness a later scheduler topic). No conflict with a settled ruling was found. One conflict with the work page was found and ruled (P8: the tier-switch spike moves to W34.2).

## 2. Today

State before PR [#502](https://github.com/Heliogrim/Heliogrim-Engine/pull/502) (2026-12-20). What is built now: [Physics](../../systems/physics/index.md).

- `Engine.Physics`: the `Physics` core module registers Jolt's allocator, factory and types, owns `JPH::PhysicsSystem` instances with their layer hooks (`acquireSystem`, limits hard-coded: 1,024 bodies, 65,536 pairs, 10,240 contacts) and mounts `PhysicsPipeline`. `ContactListener` and `BodyActivationListener` are TODOs.
- `Engine.Physics.Scene`: `PhysicsSceneSystem` is a `SceneSystem` that exposes `JPH::PhysicsSystem` and `JPH::BodyInterface` directly; `PhysicsSceneSystemModel` (create, update, readback, destroy) is implemented by `BoxShapeCollisionModel` and `SphereShapeCollisionModel`, which build Jolt shapes and static bodies themselves from universe transforms.
- `Engine.Physics.Schedule`: `PhysicsTickStage` creates a 10 MiB `TempAllocatorImpl` and a `JobSystemSingleThreaded` per tick and steps every universe's system; `PhysicsReadbackStage` calls `readback`. A 4,096-body pile needs a 108 MiB block, and Jolt aborts the process when the allocator is too small (exploration section 8).

Jolt types leak into the scene layer and into every model; the wrapper's job is to stop that.

## 3. The wrapper seam (P1)

**Ruled: engine-owned types at the seam, one backend chosen at compile time, no virtual backend interface.**

```hg-diagram
flowchart LR
    G["Game code, components,<br/>scene systems"] --> S["Engine.Physics<br/>(seam types)"]
    A["Agent solver (XPBD)<br/>backend-independent"] --> S
    S --> J["Engine.Physics.Jolt<br/>(only bundle with JPH::)"]
    J --> V["vendor/jolt"]
    J --> SCH["Engine.Scheduler<br/>(FiberJobSystem)"]
```

Bundles:

| Bundle | Holds | Sees Jolt |
|---|---|---|
| `Engine.Physics` | plain seam value types (handles, `BodyDesc`, event and query records), `Physics` module, settings | no |
| `Engine.Physics.Jolt` | `PhysicsWorld`, `ShapeFactory` and `PhysicsBackend` (declared here behind headers without `JPH::`, owner ruling O5), `FiberJobSystem`, `PhysicsTempAllocator`, layer hooks, contact and activation listeners, debug renderer bridge | yes; Jolt stays textual and precedes imports in these TUs only |
| `Engine.Physics.Scene` | `PhysicsSceneSystem`, models, `PhysicsQueryService` | no (after migration) |
| `Engine.Physics.Schedule` | stages | no |

Seam types (names are proposals for the plan; all in `hg::engine::physics`):

| Type | Contract |
|---|---|
| `PhysicsWorld` | One simulation: bodies, shapes, constraints, one origin (section 6), limits from `PhysicsWorldLimits`. One per cell group (server) or per loaded set (client). Bodies never cross worlds; handover is explicit (S57). Owned by `PhysicsSceneSystem`. |
| `BodyHandle` | Generational handle (index plus generation), stable across ACS compaction; maps 1:1 to the backend body id. The 5.2k accumulator and the event tombstones are keyed by it. Survives a tier switch (section 8). |
| `ShapeHandle` | Reference-counted, immutable shape; `ShapeFactory` creates it from asset data and caches by content hash. |
| `BodyDesc` | Shape, motion type, object layer, tier, `WorldPosition`, rotation, mass properties, flags (contact events opt-in per 5.2k, `allowTierSwitch`). |
| `PhysicsInput` | The 5.2k accumulator: per-body impulses and kinematic or motor targets, flushed once before the tick in (handle, writer) order. |
| `PhysicsEvents` | The sorted, sealed contact batch of the last step (5.2k): handles, kind, point, normal, step, sleep and destroyed flags. |
| `PhysicsQueryService` | `rayCast`, `shapeCast`, `overlap` over the active worlds with `WorldPosition` in and out; read-only outside the tick. Broad-phase query order is documented as non-deterministic. |
| `CharacterHandle` | The C1 controller (5.2l): backend sweeps for statics and terrain; character contacts go to the engine-owned agent solver, not to Jolt. |

What stays Jolt-shaped on purpose, because replacing it would cost more than it saves: motion types (static, kinematic, dynamic), 16-bit object layers and the layer-pair filter, sleep and activation, one step call per simulation step with a collision-step count, constraint settings as plain data, and contact modification callbacks (pure functions of physics data, per 5.2k). A replacement backend must offer these, which every surveyed engine does.

Rules at the seam: no `JPH::` type in any header outside `Engine.Physics.Jolt`; no `void*` (handles, not opaque pointers); positions cross the seam as `WorldPosition` only; backend failure that cannot be recovered (out of bodies, pool exhausted) calls `::hg::panic`.

## 4. Job system on the fiber scheduler (P2, P4)

Ruled 2026-12-19: Jolt runs on the engine's fiber job system. The engine version is written fresh for review; the spike (`explore/jolt-spike`) is a reference for numbers and tests only.

`FiberJobSystem final : JPH::JobSystem` in `Engine.Physics.Jolt` (not `JobSystemWithBarrier`, whose barrier blocks on a semaphore):

- **One scheduler task per Jolt job**, submitted with `Scheduler::exec`. The lane request is `Lane::eInherit`, resolved per job in the context that queues it, so a job queued from `PhysicsTick` (frame work) is frame work. Exploration call 3, adopted.
- **Width cap (P3, section 5).** At most `width` jobs are scheduler tasks at once; further jobs wait in the bridge's ready list and are submitted as running jobs finish. `GetMaxConcurrency` reports `width`.
- **Barrier.** One `JoinCounter` per barrier, re-armed after each wait; `AddJob` adds then publishes, and undoes the add if the job already finished; the fence pair from the spike review orders the add before the job's done. `WaitForJobs` parks the calling fiber; the waiter does not run jobs. On a plain thread it blocks that thread; on an affine thread it is a contract violation (asserted).
- **Lifetime (P4, ruled).** The job system is owned by the `Physics` module (one per process, shared by all worlds; worlds step one after another or as separate frame tasks, each `Update` waits once). It is created in `Physics::start` and destroyed in `Physics::stop`, which runs before the scheduler stops (scheduler stops last). The rule: no `Update` in flight at stop. A destructor with jobs alive, and `WaitForJobs` after the scheduler reports stopping, call `::hg::panic`. This needs a new read-only scheduler query (stopping or stopped); it is added in W34.2 with the bridge. It is a read of existing state, not a new primitive.
- **Fatal paths.** Exhausted job pool, exhausted barrier pool, and a pool size that is not a power of two call `::hg::panic` (Jolt's own pool retries; the bridge deviates on purpose, exploration 7.1).
- **Thread pool as reference (P2, ruled).** `JPH::JobSystemThreadPool` exists only in `Engine.Physics.Test`, as the state-hash reference.

`PhysicsTempAllocator final : JPH::TempAllocator` (P6, ruled): one per world, persistent, block size from `PhysicsWorldLimits` (bodies and pairs, calibrated from the W34.0 pile: 108 MiB for 4,096 dynamic bodies), with a malloc fallback when the block is exhausted, an overflow counter and one diagnostic per step that fell back. Jolt's `TempAllocatorImplWithMallocFallback` is `final` and silent, so it is not used.

Contact buffers (P5, ruled): the scheduler exposes a dense worker slot (0 to workers minus 1), set once per worker at start and readable from any task. `ContactListener` callbacks append copied records to `buffers[slot]`; a callback must not suspend (no `await`, no park, no lock that can park). Jolt jobs never yield, so a job stays on one worker. Calls from a non-worker thread (tests, the reference pool) use one extra slot guarded by a spin lock. No `thread_local` arenas.

## 5. Width and the frame reserve (P3)

Problem (exploration 7.4): the automatic reserve is the frame job peak of the last 8 frames, clamped to workers minus 1. When Jolt sees every worker, its fan-out queues 30 to 150 jobs at once, the frame peak reaches workers minus 1, and background gets one worker on every machine size. A cap on `GetMaxConcurrency` alone fixed 20 to 24 workers but not 8, because Jolt still queues more jobs than the width.

**Ruled for now (A): the bridge caps in-flight scheduler tasks at the width.** The frame peak caused by physics is then at most `width` (plus the stepping task), so the automatic reserve follows the width without any scheduler change. Owner: physics (W34.2). If other fan-outs show the same peak problem, the general fix (stages declare their fan-out width and the reserve reads it) goes to W02.14 with its `Schedule.tla` update; it is not part of W34.

Width source: a project setting `physicsWidth` (0 = automatic). Automatic is `clamp(workers / 2, 1, 8)`: Jolt gains little past 12 threads (exploration 7.3), width 8 on 24 workers showed no stalls in 1,800 steps, and width 4 on 8 workers was level with the pool. The width never equals the hardware thread count, where 6 to 40 ms stalls appeared (exploration 7.5). The value is re-checked under real scene load (ruled), and the 8-worker case is measured again with the in-flight cap, which W34.0 did not have.

## 6. Precision and the physics origin (P7)

- **Precision** is a per-project build option `HELIOGRIM_PHYSICS_DOUBLE_PRECISION` in the root `Options.cmake` (default ON, owner ruling O6, 2026-12-20), propagated to Jolt as `DOUBLE_PRECISION` (large-world ruling 19). Guidance in the option's doc string: float for close-range games (about 5 km from the physics origin), double to about 1,000 km, an origin per region beyond. `CROSS_PLATFORM_DETERMINISTIC` stays off and FMA stays on (C8) until W34.4.
- **Origin (ruled for now): one origin per world, set at creation, no in-place rebase.** `PhysicsWorld` takes `origin: WorldPosition` at creation (from the spawn point or first viewer, ruling 19). Positions cross the seam as `WorldPosition` and become origin-relative backend positions (`RVec3`) inside `Engine.Physics.Jolt` only.
- `OriginPolicy` enum, decided once at boot (large-world calls 3 and 4): `eFixed` (one world per region, its origin never moves; implemented first) and `ePerRegion` (worlds per region beyond the precision range, bodies handed over explicitly between worlds; reuses the per-cell-group worlds).
- **Room for dynamic origins.** The owner expects games that need a moving origin. The design keeps that open: the origin is a world property read through one call (`PhysicsWorld::origin()`), conversions happen only at the seam, nothing outside `Engine.Physics.Jolt` stores backend positions, and the accumulator, events and queries carry handles and `WorldPosition`. A later `eMoving` policy would shift a world at a step boundary (every body moved once; a jump beyond `teleportDistance` is one accepted hitch frame, large-world call 4). Not designed further now.

## 7. The step in the engine loop

Stage placement follows task graph design 8.1 (ruled); this design fills in what physics does in each:

| Stage | Physics work |
|---|---|
| `CharacterMove` (C1) | backend sweeps for statics and terrain through `PhysicsQueryService`; character contacts in the agent solver; pushes into `PhysicsInput` |
| `PhysicsInputFlush` | sums `PhysicsInput` per body in (handle, writer) order and applies; applies tier switches (section 8); creates and removes bodies queued since the last step |
| `PhysicsTick` | per world: `Update(dt, collisionSteps, tempAllocator, fiberJobSystem)` as frame work; contact and activation listeners fill per-slot buffers |
| `PhysicsReadback` | publishes body transforms through the node API; merges the slot buffers, applies the sleep rule (sleep does not end contacts), maps backend ids to handles with tombstones, sorts by (kind, pair), seals the batch with the readback epoch into `PhysicsEvents` |
| `ActorPhysicsEvents` | dispatches the batch (pair-exclusive, serial tail, create now, destroy at barrier; 8.2, ruled) |

Event rules carried from 5.2k: Added and Removed opt-in per body, no persisted stream, persisted callbacks return at once unless the pair is flagged, record cap per step with an overflow counter and diagnostic, batches in a bounded ring freed by the lowest consumer epoch. Destruction from handlers is deferred to the barrier, so no body is removed while a batch referencing it is dispatched. The agent solver does not fan out through `FiberJobSystem` (exploration section 8); it is backend-independent and uses the engine's own `parallelFor`.

## 8. Body tiers (Q34.2, P8)

Level 3 (design target): every body has a tier.

| Tier | Backend state | Used for |
|---|---|---|
| `eFull` | dynamic body | near players, during events (siege), vehicles, debris |
| `eProxy` | kinematic body driven from gameplay or animation | most actors on the server by default |
| `eFrozen` | removed from the broad phase; shape, last transform and handle kept | far away, not simulated |

- The `BodyHandle` survives every switch; gameplay code does not notice a switch (Q34.2).
- Switches are requested at any time and applied in `PhysicsInputFlush`, so the tick never sees a half-switched body and events of the previous step still resolve.
- Full to proxy keeps the velocity for the readback of that step; proxy to full takes the last kinematic velocity as its start velocity.
- Which body gets which tier is a game policy (owner principle 2026-12-17: tools and policies, not one engine policy). The engine offers a `TierPolicy` hook evaluated per step on the server, with distance to players and an event volume as built-in inputs.
- **Level 2 (first implementation):** tier fixed per archetype at creation; proxy by default, full opt-in (vehicles, debris, physics puzzles). To not block level 3, bodies of archetypes marked switchable are created with Jolt's `mAllowDynamicOrKinematic`, and `eFrozen` uses remove and re-add of the same body id.
- **Spike (P8, ruled):** the tier switch is spiked as the first task of W34.2: switch cost per body, contact events across a switch, and a 10k-body switch burst against the step budget.

## 9. Debug renderer per build role (Q34.3)

The Jolt debug renderer and the engine's bridge to it compile only into roles with a GPU (editor and client). The vendored Jolt build turns `DEBUG_RENDERER_IN_DEBUG_AND_RELEASE` on only for those roles; the server role builds without it. The bridge lives in `Engine.Physics.Jolt` behind a build guard and draws through the engine's debug draw path. The engine has no build-role option in CMake yet; the role switch is added with the first split build (W34.2 adds the physics side, the owning build chunk names the role option). Until then the debug renderer stays on as today.

## 10. Owner rulings (2026-12-19 and 2026-12-20)

| ID | Call | Ruling |
|---|---|---|
| P1 | Wrapper seam | Engine types at the seam, Jolt behind it at compile time in `Engine.Physics.Jolt`, no virtual backend |
| P2 | Jolt thread pool | Test reference only |
| P3 | Width and reserve | For now: the bridge caps in-flight tasks at the width; no scheduler change |
| P4 | Stop rule | Panic paths plus a read-only scheduler stopping or stopped query, in W34.2 |
| P5 | Contact buffer key | Dense worker slot exposed by the scheduler; callbacks must not suspend |
| P6 | Temp allocator | Own `TempAllocator` subclass: persistent, sized from limits, malloc fallback with diagnostic |
| P7 | Physics origin | For now: origin per world, no rebase; keep room for dynamic origins |
| P8 | Tier-switch spike | First task of W34.2 |
| O1 | `WorldPosition` missing on master (W07.2 not landed) | W34.2 adds the accepted W07.1 subset; W07.2 builds on it (2026-12-20) |
| O2 | Width cap verification | TLA+ model plus stress test (2026-12-20) |
| O5 | Where backend classes are declared | `Engine.Physics.Jolt`, headers without `JPH::` (2026-12-20) |
| O6 | Double precision default | ON (2026-12-20) |

## 11. Tests and verification

| What | How | Chunk |
|---|---|---|
| `FiberJobSystem` | unit tests ported in spirit from the spike (barrier from fiber and plain thread, reuse, nested jobs, dependencies, job already done when added, destruction with jobs queued), plus: in-flight count never exceeds the width, panic on stop with work pending | W34.2 |
| Result equality | full `PhysicsSystem::Update` on fibers gives the same state hash as `JobSystemThreadPool` | W34.2 |
| Contact listener on fibers | a pile with contacts: every slot buffer filled only by its worker, batch sorted and identical across runs | W34.2 |
| Temp allocator | fallback path taken and reported with an undersized block; no abort | W34.2 |
| Seam | no `JPH::` in headers outside `Engine.Physics.Jolt` (a check in the gate) | W34.2 |
| Large world | a body 100 km out simulates cleanly in the double build | W34.2 (done-when) |
| Tier switch | spike, then tests: handle survives, events resolve across a switch | W34.2 |
| Concurrency | the in-flight width cap (counter plus ready list) is a counting protocol: TLA+ model and stress test per `verifying-concurrency` (owner ruling O2, 2026-12-20); otherwise only `JoinCounter` and `Signal`. The scheduler worker slot and the stopping query are reads of existing state. If either changes park, wake or pop logic, the `verifying-concurrency` workflow applies (TLA+ beside the source, Relacy, stress test); as designed it does not | W34.2 |
| Real load | re-check under real scene load with the engine profiler or external profilers (ruled): job pickup delay per step in the worker trace view, background throughput at 8 and 24 workers with the in-flight cap, and whether the 6 to 40 ms stalls appear at the automatic width or only at width equal to the hardware threads | after W34.2 |
| Engine build | repeat the deciding double-against-float pair on the engine's shared-library build (`/Ob1`) on an optimized build | W34.2 |

`FiberPool.StressCrossWorkerRelease` is flaky and tracked as issue 477; it is not a W34 failure.

## 12. Open, not decided here

- Whether one world per large moving platform or frame-relative queries in a shared world (5.2l 3): read `CharacterSpaceShipTest` first; W34.3.
- C1 per character or batched (5.2l 4): fan-out size; W34.3 with the agent solver.
- Cause of the unloaded gap on 24 workers and of the stalls at full width (exploration 16.2, 16.3): measured under real load.
- Non-repeatable end state at 50,000 km in the double build (exploration 16.4): outside the ruled range; noted for W34.4.
- The build-role option in CMake (section 9).
- The general reserve fix (stages declare fan-out width) if other fan-outs need it: W02.14.
