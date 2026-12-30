# Scene Change Stream (Design, W02.21)

**Status**: <span class="hg-status design">design</span> accepted 2026-12-27 (owner, for now, as a starting point; work chunk [W02.21](../concurrency-fibers/work.md)). Corrected 2026-12-28 after four rounds of independent review; the accepted decisions of section 2 did not change, the corrections await the owner's look. On the same day the storage of the numbers was replaced (decision 3, section 4) after measurements in the engine: [options and cost](scene-change-options-exploration.md).

Labels: **Accepted** is an owner decision of 2026-12-26 (all "for now", open to revision by measurement). **Builder's call** was made while writing and accepted with the document. **Read** means found by reading the code, not reproduced by a test.

## 1. Intent

Physics and render keep their own copies of scene objects. Today they visit every object on every update to find out what changed. After this work an object tells once that it changed, and each system visits only those.

> A model that did not change is neither visited nor written.

The owner's rule for every trade-off here: "why should every fast path or real time path suffer with it?" So:

- No bytes on every component for a rare case.
- The fast path pays only for what per-step and per-frame readers need.
- A slow reader pays for being slow.

| Goals | Not goals |
|---|---|
| Physics, render, later network and editor read the same marks | A central list of changes that every writer appends to |
| Last value wins, at most one write per changed model per read | Field-level differences |
| Components that load or unload together arrive and leave as one record | Interpolation and the fixed step themselves (rules only, section 8) |
| Teleports are marked | Attachment between actors (rules only, section 7) |

It is the **Stream** group of [deferred changes](../concurrency-fibers/deferred-apply-design.md) and does not use `ApplyQueue`.

## 2. Accepted decisions

| # | Question | Decision |
|---|---|---|
| 1 | How a transform change is recorded | The setter records it, readers pick it up after a sync point. Local transforms are the only truth. Nothing is stamped upwards; the topmost moved component covers everything below it |
| 2 | Mutable transform references | Gone. Read-only getter, whole-value setter, plus a bulk setter |
| 3 | Kind of mark | One change number per component; the numbers of a domain lie side by side in pages (**dense numbers**, owner, 2026-12-28). Replaces the numbered marks in component, actor slot and chunk ([why](scene-change-options-exploration.md)) |
| 4 | First combination | C-B of the [scene layer exploration](scene-layer-exploration.md): change marks for values, records for structure |
| 5 | Physics | Reads the stream from the start, as its own chunk |
| 6 | Teleports | `teleportTo` and a short list, no bytes per component |
| 7 | Several steps per frame | Render reads once per frame, after the last step |

## 3. Writing

```cpp
class HierarchyComponent {
public:
	[[nodiscard]] ref<const math::Transform> getLocalTransform() const noexcept;

	/** Moves the component. An equal value records nothing. */
	void setLocalTransform(ref<const math::Transform> next_);

	/** Moves the component without motion between the old and the new place. Always recorded. */
	void teleportTo(ref<const math::Transform> next_);
};
```

- Both take the **local** transform. Existing helpers such as `setRelativeLocationAndRotator`, and hydrate, go through the setter.
- The **bulk setter** takes components in memory order with one value each. With dense numbers it has no shortcut of its own: it calls the setter for each component.
- **Render state** (geometry, material, flags, masks, light and camera values) gets the same treatment. Lights need new setters: `_luminance` and `_direction` are written directly today (Read: `UniverseInit.cpp:193`, `SpawnLightActor.cpp:66`, `PropertyServiceInit.cpp:636-749`). `_distanceLimit` gets one with them; only hydrate writes it. Camera, geometry and material values have setters, which start to mark.
- **Extent and bounds** of collision shapes are not a kind of change. Changing them registers the model again.
- **Who may write when**: between the pre-physics broadcast and the end of the physics readback only the readback writes. The stage graph guarantees it: `PhysicsTick` declares that it reads `Registry`, so no stage that writes it may overlap. Contact callbacks record, they do not write.
- **While the number advances and scenes read, nobody writes.** Every such stage declares `Registry` as written, so the graph keeps all other writers away. Asserted write phases were built first and removed on 2026-12-29 (owner), because they repeated this guarantee.
- **Writes from outside the stages can be lost**, not only be late: a mark stored while the number advances may carry the number that was just closed. So every writer runs in a stage that declares `Registry` as written, or before the actor joins the scene. That holds for the editor today (Read): properties and camera run in the UI and input stages, spawn actions set the transform before `addActor`. W02.23 confirms it for every call site.
- **Teleports**: spawn, cell change, compaction and readback are not teleports. Velocity is kept. In the editor, typed values, undo, redo, paste and reset are teleports; dragging a gizmo is a move. A teleported camera is a cut; `markCut` stays for switching cameras.

## 4. Marks

**The number.** The actor `Registry` holds one `u64` change number (a type of its own). It advances only at sync points where no writer runs:

| Sync point | Order |
|---|---|
| Pre-physics broadcast, post-physics broadcast | advance, then the scenes read |
| Frame read (render, section 8) | advance, empty the record queue, then render reads. Runs in every frame, also without a step |
| Physics readback | write the moved bodies, **then** advance; physics sets `lastSeen` to the number just closed |

Without the advance after the readback, gameplay writes after physics would share its number and physics would miss them.

| Place | Stores | Size |
|---|---|---|
| Page of numbers, several per domain | places for 448 components in groups of 32. Per place: the numbers of the last change, one per kind (transform, render state), and a pointer to the component. Per page: the `newest` of all its numbers | 8 KiB |
| Component | pointer to its numbers | 8 B |
| Actor | pointer to the store of its domain | 8 B |

Pooled and archetype actors are stored the same way. What this costs in time and memory is in [options and cost, section 5](scene-change-options-exploration.md).

**A setter** compares, stores the value, raises the page's `newest` and stores the number at the component's place. It takes no lock. `newest` is only ever raised, so a late writer cannot lower it; readers only run after a sync point. A component without a place (its actor is under construction) records nothing: the structural record of its actor carries the whole state.

**The components of one actor lie next to each other**, parents before children, and each place knows how far back its parent is. So a reader sees from the page alone which component is the topmost one that changed. Two cases do not fit and are marked as shared: actors with more than 32 components, and a component whose parent belongs to another actor. For them the reader opens the actor, which is slower.

**Component numbers are 32 bit** and compared by age: `now - changed < now - seen`, the left side modulo 2^32, the right side in 64 bit. A wrap can cause a rare extra visit, never a miss. A new component starts with a number that is not newer for any reader.

**Life cycle of a place**

| Event | Numbers |
|---|---|
| Actor is created | its components get neighbouring places |
| Component is added | it gets the place behind its actor's others if that is free, otherwise the whole actor gets new places. The numbers move along |
| Compaction | the places stay, their pointers follow the actor |
| Move to another domain | new places in the target domain, the numbers move along, `newest` there is raised; the old address loses its pointer, so a late write records nothing |
| Component or actor is destroyed | the places are free again, the pointer becomes null |

- **While components are added to or removed from an actor, no other thread may set a value on that actor**, because the numbers of all its components may move. Different actors of one domain may do it in parallel.
- Pages are freed only with their domain.

**A joined actor can move in memory, also to another domain** (owner, 2026-12-28; [rulings 50 and 51](actor-system.md)). This replaces an earlier builder's call that a registered actor keeps its domain, and the assert W02.24 has for it: from W02.25 on, joined actors move by request.

- Nothing that outlives a frame may name an actor by its place. The index of section 6 uses the uid, which never changes.
- **A move is a request**, applied at the housekeeping point, where no reader or writer runs. The direct `moveActor` stays for actors that no level or cell holds yet, and asserts exactly that. Today it moves the actor and tells nobody (Read: `Registry::moveActor`).
- **Order.** Chunk moves are applied first, each with its table as today, then the domain moves with tables of their own, one per slot size. An actor that does both in one housekeeping is then followed step by step; one merged table would leave holders at the place in between. Each actor has at most one waiting domain move, the last request wins. When a request is applied it is checked again: the actor still lives, and the target domain still exists and is empty or belongs to the same scene. **Domains that became empty are freed only after every holder was told.** Today a move frees its old domain at once (Read: `Registry::moveActor`, `freeIfEmpty`); the next actor could then move to a freed address, and the tables would send its holders to the wrong place.
- **Everyone who holds an address is told**: the scene systems, as today, and also the owners. A level's actor set, the member sets of the cells and their waiting editor moves hold addresses and are not told today, not even for a move inside a domain (Read: `Level.ccm`, `CellStreaming.ccm`). Today's callback also visits only the current universe of each context, so a level that was removed but is still held keeps dead addresses (Read: `ActorHousekeepingStage.cpp`). Level, cell set and scene are therefore found through the moved actor itself, which stores its level and universe. They are collected at each move, while the new address is valid: an actor can move twice in one housekeeping, and the chunk in between is freed at once (Read: `ClusterRegion::release`). Then every holder gets all tables in order. Nothing in production requests a move yet, so this has not failed.
- The editor's selection, hierarchy and property panels keep raw actor addresses too. They must hold references before any trigger for moves is switched on.
- A pooled actor keeps its address and only gets a new handle.
- The numbers travel with the actor (table above).
- No automatic trigger is built here (ruling 51).

## 5. Reading

1. The broadcast stage advances the number **once**, before any scene reads. The call returns the number that was just closed.
2. Each reader keeps `lastSeen`. It scans the pages with `newest > lastSeen` and visits the components with a newer number, without opening their actors.
3. It finds the model through the index of section 6 and copies the value. Components below a changed one are visited too, parents first.
4. It stores the closed number as its new `lastSeen`, never the open one.

Nobody clears a mark. A reader may skip steps or frames.

- **Only its own universe.** The registry holds the actors of all universes. A domain carries the scene its joined actors belong to, and a reader skips the domains of other scenes. So a server with many universes does not visit every change once per universe.
- **A domain can end up with actors of two scenes.** A level that lost its last actor remembers its domain, the registry hands that domain to a level of another universe, and the first level moves back in (Read: `Registry::freeIfEmpty`, `Registry::acquireDomain`, `Level::domain`; cells do the same). Or a level leaves for another universe while one of its actors sits in the domain of a second level. When an actor of a second scene joins, the domain is marked as shared until it is empty, and every reader visits it. A change whose component is not in the reader's index is ignored. Sharing costs time, never a change.
- **Copy in broadcast, work in update.** Values are copied in the broadcast stage. The update stage works on the copies and does not touch the registry.
- **Several universes** (Builder's call). The stages run one task per universe side by side (Read: `SceneBroadcastStage.cpp`). The advance therefore belongs to the stage, not to a scene: one task advances and then fans out over the scenes.
- **Declared access.** Stages that advance the number declare `Registry` as written. Until its models work on copies only, `SceneUpdateStage` declares the registry read that is missing today (Read).

**Slow readers.** A reader that is further behind than the teleport window treats everything it visits as a jump. A reader with its own pace that missed structural records rebuilds its copy from the scene. No such reader exists yet, so no chunk builds the rebuild.

**Teleport list.** One entry `{ number, component }` per teleport, kept for a window of numbers. The window is a setting: at least three numbers per step times the most steps a frame may run, plus the two a frame adds (section 8) and a margin. A frame without a step adds numbers too, so at 1000 fps physics falls behind by 17 frames between two steps. The list only holds teleports, so a generous window costs little: 256 numbers. Everything below a teleported component counts as teleported. An object that merely moved must not pay for the list: an empty list is one check, and a reader collects the teleported components once per read, without a lock. Render is the first reader (W15.26) and builds that.

## 6. Structural records

- Adds and removes arrive as records with **component keys** (actor uid, location, serial), not pointers, parents before children. They are applied before value changes. An address is looked up when the record is handed over, so an actor may move while its record waits.
- **One record is what one call registers or unregisters**: one actor, one level, one activation group of a cell, or the actors of one cell in one batch of destroys. A batch that covers several cells makes one record per cell. An unloading cell can stop part-way, so it may need several.
- **Order.** Records are applied in the order they were queued. The queue never merges, splits or withdraws one. An add followed by a remove builds a model and removes it again; if the actor is already gone, its key finds nothing and no model is built. Today's queue sorts removes before adds and withdraws queued adds one component at a time, which whole records cannot do.
- **Cell tag** (owner, [call 24](../storage-streaming/world-partition-design.md), 2026-12-20). A cell becomes active group by group over several frames. Each group's record carries the `CellKey` and the cell's total render-instance count from the cell header. *Builder's call, 2026-12-28:* only actors from the cell package are in that total, so an actor or component added to the cell in another way goes without a tag, into the dynamic pool. A removal carries the tag if the member set knows the total. Render allocates the cell's GPU blocks at the first group and fills them group by group. The key stays valid when a cell that is being unloaded becomes active again. The count is only in the cell package today (Read: `CellPackage.ccm`), so whoever adds a group passes it in and the cell's member set keeps it. Removal finds the GPU block through the model, not through the tag: an actor that changed its cell keeps its old block. The scene layer cannot name `CellKey` today, because the cell code depends on it; `CellKey`, `CellCoord` and `LayerId` move to `Engine.Scene`.
- **Threads.** Any worker may queue a record. Creating, homing, moving and destroying actors, and looking up keys, need a stage that declares `Registry` as written: the registry's maps have no lock. There is no runtime check for it; the owner rejected those with W02.6. Two places in the editor break this today, whatever the stream does: the menu items that spawn a cube, sphere or light run in a plain task, and boot creates its actors while frames already run (Read: `SceneHierarchyView.cpp`, `ActionManager.cpp`, `Editor.cpp`). [Deferred changes 3.6](../concurrency-fibers/deferred-apply-design.md) already decides the answer, editor edits applied one by one in the `Teardown` stage. That part has no chunk yet and must be built before W02.25. It does not need [#274](https://github.com/Heliogrim/Heliogrim-Engine/issues/274): until then an edit destroys at once.
- **Everyone gets them at once** (Builder's call): at each broadcast the queue is emptied and handed to all scene systems in one call, as today. So physics and render cannot miss a record, and no log is kept, although render reads *values* only once per frame.
- **Component to model index** (owner, 2026-12-28, for now). Each scene system finds its model by actor uid and component serial in a hash map. An array by handle slot may replace it if measurement asks for it; it must then follow moves between domains too. Today's `remove` compares every model of the component's type with the whole batch, in render and physics (Read: `RenderSceneSystem.cpp`, "naive implementation"). `clear` empties the index and lists every model for clean-up.

Measured on stand-in code: unloading 16 cells took 0.21 ms with group records and an index, 209 ms with the search. That index was a number stored in the component. The hash map is not measured yet.

## 7. Physics

- **Read**: before the step, only bodies whose component changed get `setTransform`. Today every body gets it, before and after the step (Read). Jolt ignores a pose that is close enough to its own, so this mostly costs time, not wakefulness.
- **Readback**: writes only bodies that moved: the active ones after the step, and those that fell asleep in it. This part is on `master` since 2026-12-27 (Read: `PhysicsSceneSystem::readback`, `PhysicsWorld::movedBodies`). It keeps a list of bodies that have a moving body above them; W34.5 decides whether the descent below replaces that list.
- **No echo**: the readback writes under its own number and physics then sets `lastSeen` to it. Physics skips the number that would report the components below a moved body, so it descends itself, parents first, from **every component the readback wrote**, which includes characters that have no moved body of their own: static and kinematic bodies below it are queued for the next step, and a dynamic body below it gets its local transform rewritten, also when it sleeps (Builder's call; keeps today's behaviour).
- **Suspected on `master`, not tested**: the way of a pose from Jolt's double through the component's float and back may exceed that tolerance and keep some resting bodies awake. The physics chunk tests it before and after.

**Attachment between actors** is not built: a component's parent is only set at creation. Rules for when it is: the parent keeps a list of attached children; readers start at the topmost moved component and descend; reparenting marks the child's root and the link is read together with the local transform; relocation keeps an outside parent; destroying a parent detaches or destroys its children first. Until then an assert rejects a parent from another actor.

## 8. Render

- **Reads once per frame**, after the last step, in a frame stage of its own that runs after the work done once per frame (camera, effects, editor and UI writes) and before drawing. It also runs in a frame without a step, so edits show while the simulation is paused. It is a sync point (section 4) and hands waiting records to all scene systems. Today render updates twice, before and after physics.
- **Changed model**: one write to the tables. `InstanceWrite`'s discontinuity comes from the teleport list.

**Things no setter reports** (Builder's call). Today each static model is asked every update, and four things are only noticed that way (Read: `StaticGeometryModel::update` and `writeGpuInstance`):

| Case | Answer |
|---|---|
| The mesh is still loading | the model stands on a waiting list and is visited every frame until its mesh is there |
| The tables were full and refused the instance (retried since W15.13) | same list. While a table cannot grow, W15.13's tables keep removed instances and changed meshes or materials themselves, so those need no entry |
| A material was changed while the old one was still loading; `update` skips it until then | same list |
| A loaded mesh is reloaded in place | one counter of in-place reloads; when it changed, all static models are visited once |

The list is empty in a settled scene, so the goal of section 1 holds.

### Several steps per frame

The fixed step and blending do not exist yet: today one step runs per frame. The first version only reads once per frame. These rules bind the fixed-step work of [W02.11](../concurrency-fibers/work.md):

1. The older pose is the one from render's **last read**, not the step before the newest. Render stores the step number of its last two reads and blends with `(shown time - older step) / (newest step - older step)`. The two poses shift only when the step number changed since the last read, so a frame without a step keeps both and never divides by zero.
2. Older poses exist only in a list of moving objects. An object that stopped gets one last write and leaves the list.
3. **Only what a step wrote is blended.** The number advances once more right before the first step of a frame. Render keeps that number and the one closed after the last step until the next frame that runs a step. A component whose number lies between them was written by a step and blends. An older one was written by input before the steps (editor mouse look runs there, Read: `Viewport.cpp`), a newer one after them (editor, camera, effects); neither blends, in frames with and without a step alike.
   - Such a component uses its newest **local** transform on the **shown** pose of its parent. Otherwise a camera or a turret on a moving body would sit on the body's newest pose while the body is drawn at the blended one.
   - A component that a step wrote below such a parent blends its pose relative to that parent. Otherwise a weapon animated by the step would trail a camera turned by input.
   - One component is written either by steps or by per-frame code, not by both; it would jump between the blended and the newest pose. The per-frame part goes on a child.
   - A model created since the last read has no older pose and shows its newest one.
4. While paused or single-stepping, the newest state is shown.
5. World poses are blended, not local ones, so reparenting does not distort the path.
6. Motion vectors compare with what was last drawn, which is neither of the two poses. W15.13's stamp per upload gives that with one target per scene. With several targets of one scene, the previous transform is the state before the last accepted upload; the comparison with each target's own last draw comes with W15.14.
7. A teleport in any of the merged steps shows the object at its target without blending. It also overwrites the older pose, or the next frame without a step would blend across the jump.

**Why one read.** Reading also before the last step (option B) was compared by calculation and by an independent review. Neither option jumps. They are identical while a frame runs at most one step. With more steps per frame, one read draws a less exact path:

| Largest distance from the true path | One read (A) | Two reads (B) |
|---|---|---|
| Bounce at 5 m/s, 60 fps and above | 39 mm | 39 mm |
| Same bounce, 24 fps with a 60 Hz step | 108 mm | 40 mm |
| Sudden stop at 5 m/s, after a 100 ms hitch | 67 mm | 0 mm |

- A game locked to 30 fps, or a 24 fps movie, sets its simulation step to the same rate (owner), so it runs one step per frame and loses nothing.
- B only helps on machines that cannot keep up with the step rate. It can be added later as a second call of the same read.
- **Later, only if such frame rates become common** (owner): switch between both by frame time, especially in scenes with much movement. B adds its read in exactly the frames that are already late, so this needs measuring.

## 9. What changes elsewhere

| Where | Change |
|---|---|
| [Engine loop 5.2d](../engine-loop/engine-loop-exploration.md) point 3 | plus: physics queues the kinematic children itself |
| Engine loop 5.2d point 4 | no number per chunk: one per page of component numbers (section 4) |
| Engine loop 5.1b | render blends from its last read; no step id per patch; a frame without a step still reads |
| [Task graph 8.1](../concurrency-fibers/task-graph-design.md) | no `RenderPatchQueue` per step: the post-physics broadcast no longer feeds render, the frame read of section 8 does |
| Engine loop 5.1a | a movie or a locked game sets the step to its frame rate (owner, 2026-12-26), instead of keeping 60 Hz |
| Engine loop 5.2e point 1 | no number is stamped upwards |
| Editor | 20 writes through the mutable reference in 7 files, 12 of them in `PropertyServiceInit.cpp`; no production write outside the editor, 27 in tests. They run in the UI and input stages or before `addActor` (section 3), so the setters do not wait for [#274](https://github.com/Heliogrim/Heliogrim-Engine/issues/274). Spawning and destroying from a plain task is the other matter: section 6, Threads. A later undo of a transform must go through the queue of [deferred changes 3.6](../concurrency-fibers/deferred-apply-design.md) |
| Network (W56) | a kind of change of its own gets its own mark array then |

**W15.13** (PR [#612](https://github.com/Heliogrim/Heliogrim-Engine/pull/612)) was merged as it was. These parts change in W15.26:

1. `RenderSceneSystem::update` no longer visits every model.
2. The retry of refused instances and the waits for a mesh or a material move to the waiting list.
3. The discontinuity flag gets its source, the teleport list.
4. Call D2 (one serial per upload, no per-scene update count) stays and becomes final. D3, D4, D6 and D7 do not depend on this design. D5 is fulfilled by `teleportTo`.

## 10. Work chunks

| Chunk | Builds | After | Done when |
|---|---|---|---|
| **W02.23** Transform and render state setters | read-only getter, `setLocalTransform`, bulk form, setters for lights; all call sites moved | - | no mutable access to a transform or render value is left; a table names the stage of every editor call site; tests pass; behaviour unchanged |
| **W02.24** Change numbers in actor storage | number, pages of numbers, life cycle, `teleportTo` with its list, the visit; editor typed values, paste and reset call `teleportTo` | W02.23 | the oracle test passes on the real storage and each rule of the list below is caught when switched off; 8 parallel writers lose nothing; costs of section 11 re-measured on an optimized build |
| **W02.25** Structural records | component keys, records in queue order, `CellKey` and instance count on cell records, component to model index, moves of joined actors between domains, one scene per domain | W02.24, W02.26 | an activation group and one cell's part of a destroy batch are one record each; removal does not search; every group of a cell carries its key and total count; a scene visits only the changes in its own and in shared domains; a joined actor moves to another domain, keeps its models, and its level or cell can still destroy it |
| **W15.26** Render reads the stream | section 8, first version | W15.13, W02.25 | **a model that did not change is neither visited nor written**, counted in a test; a mesh that loads late and one reloaded in place both appear; a teleport leaves no motion |
| **W34.5** Physics reads the stream | section 7 | W02.25 | **a body whose component did not change is neither visited nor written**, counted in a test; resting spheres fall asleep; step time before and after |

W15.26 and W34.5 are independent of each other. W34.5's first step, reading back only moved bodies, is merged (2026-12-27).

**Rules the W02.24 test switches off one by one**

| Group | Rules |
|---|---|
| Real storage | numbers move along; page `newest` raised; component number compared; compared by age; advance before the visit; advance after the readback; only the readback writes during physics; old pointer cleared; a slow reader treats visits as jumps |
| Physics stand-in | physics handles the children below moved bodies |
| Attachment stand-in, test only | descend into attached actors; skip what lies below a moved one; reparent marks the child's root |

## 11. Evidence

**Measurements in the engine, all options and the cost of the chosen one: [options and cost](scene-change-options-exploration.md).** They replace the times below, which come from a prototype of the older storage (marks in component, slot and chunk) and made it look better than it was.

Prototype `SceneChangeMarks.cpp` on the real `ClusterRegion` and `HandleTable` (branch `perf/scene-change-bench`, local). 100,000 actors, one thread, machine fully loaded, measured before component numbers shrank to 4 B:

| Changed | Marks | Visit everything |
|---|---|---|
| 0 % | 0.06 ms | 4.0 ms |
| 1 % | 0.54 ms | 4.7 ms |
| 10 % | 4.1 ms | 4.1 ms |
| 100 % | 8.9 ms | 5.6 ms |

The visit does almost no work here, so marks lose early. In a simulated loop with three readers they were ahead up to about 50 % changed and about 10 % slower at 100 %. Pooled actors at 100 % are worse: about 25 ms against 6 ms.

Correctness: 40 seeds with 400 rounds each against an oracle, including moves, compaction, attachment, teleports and slow readers. Each of 13 rules switched off alone was caught in 10 of 10 runs.

**Not tested**: real render models, a real physics world, the real stage graph, the full rebuild of a slow reader, costs with 4 B numbers, how visible the path errors of section 8 are.

## 12. Left to the builder

- Names of the internal types.
- Size of the teleport window's margin, chosen by measurement.
- Whether a reader switches to visiting everything above some share of changes. Only with a measured gain on real models.
