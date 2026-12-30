# Deferred Changes (Design, W02.22)

**Status**: <span class="hg-status design">design</span> accepted 2026-12-25 (work chunk [W02.22](work.md)). Steps 1 to 3 of section 7 are on `master` ([PR #565](https://github.com/Heliogrim/Heliogrim-Engine/pull/565), [PR #566](https://github.com/Heliogrim/Heliogrim-Engine/pull/566)). How to use it: [Deferred Changes](../../systems/deferred-changes/index.md).

Labels: **Ruled** is an owner decision, quoted or linked. **Proposal** is new here. **Read** means found by reading the code, not reproduced by a test.

## 1. Intent

Owner, 2026-12-23: "What I dislike is that we over and over introduce the same "deferred action" / "scheduled apply" mechanism in different nuances instead of having really a central solution for it that we can use for all the use-cases we have to cover"

Owner, 2026-12-25: "we need semantic and intentional groups with different behaviour. I would like to have a central idea of how things are supposed to work and which model they follow. [...] They all service distinct purposes. So we need to distill the information and give a framework without impacting performance."

So the result is not one queue. It is one model with four groups, one mechanism per group, and a rule that tells which group a new case belongs to.

## 2. The model

> A deferred change is recorded anywhere and takes effect at one named point. The system that owns the changed state owns that point. **What the change waits for decides its group.**

| Group | The change waits for | Purpose | Mechanism |
|---|---|---|---|
| **Request** | the owner's turn in the step | ask a system to change its own state | `ApplyQueue<T>` (new, section 4) |
| **Barrier** | the end of the running user-code stage | change the world's structure from gameplay code | actor barrier (Ruled, task graph 8.2; [#274](https://github.com/Heliogrim/Heliogrim-Engine/issues/274)) and reactor sends |
| **Stream** | the consumer's turn | tell a copy of the state (scene systems, render replica) what changed | `SceneComponentQueue` today, the scene change stream (W02.21) later |
| **Retire** | the last reader | free something others may still read | `RetireQueue` for GPU readers, `Housekeeping` for CPU readers |

The behaviour follows from the purpose:

| | Request | Barrier | Stream | Retire |
|---|---|---|---|---|
| Order | first in, first out per owner | sorted by a key that does not depend on worker timing | folded per object to the net result | by reader progress, not by request |
| Caller sees | the old state until applied | creations at once; a destroyed actor stays readable with a pending flag (Ruled) | nothing, it has already changed its own state | nothing, it must not touch the item again |
| Can be refused | yes, by the owner | yes, at the call | no | no |
| At shutdown | applied, or dropped with its owner (3.4) | executed by the last barrier | dropped with the consumer | always run |

### 2.1 Which group?

The questions to ask are on the [system page](../../systems/deferred-changes/index.md#which-group).

### 2.2 What is not a deferred change

- **Tickers** (`UiQueue::addTicker`) are subscriptions: they run every step until removed. [#532](https://github.com/Heliogrim/Heliogrim-Engine/issues/532) stays its own fix.
- **Work for a thread** goes to that thread's `AffineThread::post`. It waits for a thread, not for a point in the step.
- **Plain async work** (editor actions, pipeline compiles, IO completions) uses tasks and futures.
- **`runBetweenFrames`** stops the frame for a caller that waits. It is for engine and module stop only, never a substitute for a request.
- **`execOnStage`** runs independent tasks in a stage. They run in parallel with each other, so it must not carry changes that need an order.

## 3. Rules

### 3.1 One owner, one point
Every queue is a member of the system whose state it changes and is applied in exactly one stage. That stage declares writes for everything the apply changes, so the graph builder's existing conflict check covers it. The queue itself is thread-safe and needs no access key of its own. Once the pipeline has stopped, the owner may apply directly, as the engine does today for its last universes. No new stage is added: the frame is a chain today, and each extra stage lengthens it.

### 3.2 A destroy passes the groups in order
**Mark, detach, free, reuse.** This is not new. It is actor-system [ruling 27](../actors-and-scene/actor-system.md) and step 3 of the barrier in the [reactor design](../actors-and-scene/reactor-design.md) (4.7): "at the barrier every scene system drops its entry and detaches the model, then the component is freed."

| Step | What happens | Where | Group |
|---|---|---|---|
| Mark | the destroy call sets the pending flag; the actor stays readable | the call | Barrier (record) |
| Detach | every scene system drops its entry and detaches the model | barrier, step 3 | Stream, applied inside the barrier |
| Free | destructors run, the handle is released, the slot is retired | barrier, directly after the detach | Barrier |
| Release | the model gives back pool slots and GPU resources; it never reads its origin | scene post-process, `RetireQueue` | Retire |
| Reuse | the retired slot can be claimed again | `ActorHousekeeping` | Retire |

The detach is a direct call in the barrier, not a queued record. A queued remove would reach the scene only after the destructors ran.

**Rejected: running the destructors in `ActorHousekeeping`.** An earlier draft proposed it for archetype actors. It contradicts ruling 27 and #274, and it is not sound with the current storage (**Read**):

- `Registry::destroyArchetypeActor` ends with `freeIfEmpty`, which can release the whole domain in the same call. The waiting slot's memory would be gone before its destructors ran.
- `ClusterRegion::debugMoveChunk` and `releaseAll` free chunks without looking at retired slots. The components would never be destructed and their asset references would leak.
- The actor is destructed before its components, and they point back to it. Deferring only the components leaves them with a dangling owner.

The first point also limits a promise of the [actors page](../../systems/actors/index.md): a retired slot stays mapped until housekeeping only while its domain lives. So the detach must come before the free, and no raw pointer may be used after a destroy.

**Today** (**Read**, not reproduced): the detach is a queued remove that the scene applies at its next broadcast, after the component is already freed or destructed. Three cases follow.

1. *Added and destroyed between two broadcasts*: the queue applies removes before adds, so the remove finds nothing and the add creates a model for a dead component. The [scene layer exploration](../actors-and-scene/scene-layer-exploration.md) 1.4 listed this window as not traced. It is now [#564](https://github.com/Heliogrim/Heliogrim-Engine/issues/564); [#277](https://github.com/Heliogrim/Heliogrim-Engine/issues/277) is a neighbour, a remove that read its owner, and that read is gone from `master`.
2. *Destroyed after the last broadcast*: `RenderTick` can still read the origin through `UISceneModel::getWindow`, `DirectionalLightModel::getLightDirection` and possibly `StaticGeometryModel::capture` (its callers were not traced). Ruling 27 already names the first two.
3. *Changed outside any stage*: editor actions run in a plain task (`editor::applyDeferred`) and may overlap a running frame. `Registry` takes no lock, so this is a data race whatever the order of the steps. It covers spawning as much as destroying (3.6).

**Fix for case 1 now (#564)**: `SceneComponentQueue::remove` withdraws a queued add of the same component and still queues the remove. Removes stay before adds, because a reused address must drop its old model first. Adds and removes match by address only and never read the component. This is an interim step; the mapping by handle and the detach at the barrier (ruling 27) replace it.

**Case 2** follows ruling 27: render getters return state copied in `update`. A copied pointer is not enough for the window, because the component owns it; the model needs a counted reference, or must be skipped once detached.

**Requirement on #274**: its text runs the destructors at the barrier but does not name the detach. The detach must come first.

### 3.3 Refusal
What can be checked at the call is refused by the return value. What only shows at the apply point is reported there by the owner as a diagnostic that names the object. A caller that needs the outcome puts a promise into its own request type; the queue does not know about it. A stage must never wait for a request that is applied in a later stage or the next step: the frame would wait for itself.

### 3.4 Shutdown
A request may be dropped only if its owner dies with it. Dropping a level add when the universe is torn down is correct. Dropping a universe removal is not, because the engine outlives the universe. After its last apply a queue is closed, and a later submit is refused to the caller, not lost. `removeUniverse` returns nothing, so there the engine itself reports a removal after the close and releases the universe at once; no stage runs any more that could read it (my call).

### 3.5 Reading
A getter returns applied state. An owner may expose a separate query for "a change is pending"; it never mixes the two.

### 3.6 Editor edits from outside the stages (Q02.28, accepted for the editor)
**Status**: done for spawns and their undo, PR [#665](https://github.com/Heliogrim/Heliogrim-Engine/pull/665) (2026-12-30). After review the owner moved the queue from the engine into the editor, because only editor actions use it. Names: *universe* is what exists (levels, actors, their lifetime), *world* is space and physics, so this is an "edit", not a "world edit".

**Scope (owner, 2026-12-25)**: this path is for the editor, where an action acts for the user and waits for its result. Gameplay does not use it: it spawns, edits and destroys inside the stages, and the barriers of the [reactor design](../actors-and-scene/reactor-design.md) publish the result. Running editor actions while the main frame is blocked, as Unity and Godot do, is not wanted; it conflicts with how the engine loop runs code and gains nothing. The action parks its fiber, no worker is blocked. The frame does carry the time of the edit itself.

A background task started by game code is outside the stages too. It may compute and load, but it hands its result to a stage and does not touch the world itself. This is a rule for the guide, not a new mechanism.

**A task outside every stage changes the world only by handing the whole edit to one point of the frame. Inside that point the usual rules hold.** It does not queue single destroys.

**Before W02.26** (**Read**, not reproduced):

- The menu items that spawn a cube, sphere or light run in a plain task. `CreateActor` inserts into the actor pools and binds a handle, and `Level::addActor` moves the actor and registers its components. All of it can overlap a stage that declares `acs::Registry` as written.
- The claims of `ActionManager` order actions against each other, not against the frame.
- The reverse, `revoke` of a failed spawn, destroys on the same path. `ActionManager::undo` does too, but no editor UI calls it yet. So the case that can be reached today is the spawn, and [#125](https://github.com/Heliogrim/Heliogrim-Engine/issues/125) will add undo.
- "Remove" in the scene hierarchy calls `destroyActor` directly from the menu callback, not through an action.

**Options**

| Option | Verdict |
|---|---|
| Queue only the destroy for the next barrier (the earlier recommendation) | Rejected. Spawns, component writes and lookups of the same action still race. "Destroy, then spawn again" would see a half-applied world. The barriers belong to the simulation step, and a frame may run zero steps, so the destroy could wait without limit |
| Lock the `Registry` | Rejected. Stages iterate spans and hold raw pointers for their whole run, so the lock would have to cover whole stages, and gameplay would pay for a rare editor case |
| Stop the frames for each edit (`runBetweenFrames`) | Rejected. Sound, but it drains the whole pipeline for each edit; it stays for start and stop |
| Post a task to an existing stage (`execOnStage`) | Not enough. Tasks posted to `Teardown` run in parallel with each other, so two edits could race on the `Registry` |
| **Hand over the whole edit as a Request, applied one at a time at one point per frame** | **Recommended** |

**How it works**

1. The action submits its edit, a closure, with `editor::applyEdit` to an `ApplyQueue` owned by the `ActionManager`, and parks its fiber until the edit is done.
2. The serial task of the `EditStage` drains the queue. Only the editor adds this stage, after `Teardown` and before `InputTick`. It declares `acs::Registry` and `scene::SceneBase` as written, and it runs once per frame, also when no simulation step runs.
3. With #274, each edit counts as user code with its own barrier behind it (until then an edit destroys at once): publish creations, then detach and free what the edit destroyed. Reactors do not run there; their records wait for the next mounted stage.
4. The action wakes with the result. The world is complete at that moment, so the undo log never records a half-applied state.

**Fit with the rulings**

| Ruling | Fit |
|---|---|
| 14, creation | The edit uses its new actor at once; everyone else learns of it at the publish |
| 21 and #274, destroy at the end of user code | Holds without an exception. "Keeps working at once" in #274 becomes "at the end of the edit". At once stays for teardown and tests while no frame runs |
| 27, detach before free | Same order, same code as the other barriers |
| 55, no detach after mount | Undo of a delete recreates the actor from its serialized form and relinks it by guid. Godot's way, taking the node out and keeping it alive for undo, does not fit this ruling |
| World partition: a stage makes every state change | Same rule; cells keep their own queue in `CellStreaming` |

**Limits**

- An edit never waits: not for another edit, not for IO. The action loads and decodes before it submits.
- A large edit makes one long frame, so a level load is not one edit (next paragraph).
- An edit takes effect up to one frame later. The caller waits, a stage never does (3.3).
- At shutdown `ActionManager::stop` closes the queue, which still runs the waiting edits. A refused edit wakes the action with an error, because `ActionManager::destroy` waits for actions in flight (3.4).
- An actor pointer captured before the edit may be dead when it runs. Edits name actors by handle or guid and resolve them inside.

**Level loading.** [Ruling 51](../actors-and-scene/actor-system.md) (amended 2026-12-25) already gives the model: a load stages its actors as volatile, or creates them in their final domain if nothing else can see them, and publishes them once the unit is accepted. Until then no reference, guid lookup or span walk finds them (**Read**: `Registry::forEachSpan` skips `volatileDomain`, the guid table does too). Consumers may lag behind the publish; that is fine.

Unpublished is not the same as separate memory. Volatile actors come from the same pools and the same `_domains` map as live ones, and none of them takes a lock (**Read**). So reading and decoding may run anywhere, but creating the actors needs a stage that declares `acs::Registry` as written. World partition does exactly that: groups are created inside `CellStreaming`, within a budget per step. A runtime level load uses that path. Creating actors on other workers would need storage of their own for the volatile domain; that is not proposed here.

Two callers today: the `LoadLevel` action is never created by any code, so it is no live case. The editor's boot (`initPrimaryUniverse`) builds its level after the frames have started (`EditorEngine::start`), so it can race with them. It builds its scene between two frames (`runBetweenFrames`), because it reads files and an edit must not wait for them. The owner accepted this on 2026-12-28 as temporary only; [startup and new levels](../editor-workflows/level-startup-design.md) removes the generated scene.

**Other engines** (documentation unless marked)

| Engine | Change from outside the update | Editor |
|---|---|---|
| [Unreal](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle) | hand the call to the game thread; the actor is marked, garbage collection frees it later | same thread, outside the world tick (from memory) |
| [Unity](https://docs.unity.com/en-us/engine/current/script-reference/unityengine/object/destroyimmediate) | main thread only; `Destroy` waits for the end of the update loop | `DestroyImmediate`; refused in physics and rendering callbacks |
| [Unity Entities](https://docs.unity3d.com/Packages/com.unity.entities@1.3/manual/systems-entity-command-buffers.html) | record a command buffer, played back on the main thread | not checked |
| [Godot](https://raw.githubusercontent.com/godotengine/godot-docs/master/tutorials/performance/thread_safe_apis.rst) | `call_deferred`; `remove_child` refuses calls from other threads (source) | removes the node at once on the main thread and keeps it for undo (source) |
| [Bevy](https://docs.rs/bevy/latest/bevy/ecs/world/struct.CommandQueue.html) | the task returns a complete `CommandQueue`, and a system applies it with exclusive access | no separate path found |
| [flecs](https://www.flecs.dev/flecs/Systems.html), [EnTT](https://raw.githubusercontent.com/skypjack/entt/master/docs/md/entity.md) | flecs: a private stage per thread, merged explicitly; EnTT: left to the user | none |

The common pattern is to hand over the whole operation. Editors elsewhere destroy "immediately" because they already run on the thread that owns the world. Our editor tasks do not, so that precedent does not carry over.

## 4. `ApplyQueue<T>`

The Request group is the only one without a shared mechanism, so it is the only new type.

```cpp
template <typename Change_>
class ApplyQueue final {
public:
	/** Any thread. @returns false if the queue is closed; the change is then left with the caller. */
	[[nodiscard]] bool submit(mref<Change_> change_);

	/**
	 * The owner's apply point only. Hands over everything queued so far, in order, outside the lock.
	 * A change submitted while applying lands in the next apply.
	 */
	template <typename Fn_>
	void apply(Fn_&& each_);

	/** The owner's end: refuses new changes, then applies the rest. */
	template <typename Fn_>
	void close(Fn_&& each_);

	/** The owner dies with its requests: refuses new changes and drops the rest. */
	void discard();

	/** True while a change is queued or being applied; false again when the batch ends, also by an exception. */
	[[nodiscard]] bool pending() const noexcept;
};
```

- **Typed.** `Change_` is a small struct or variant that the owner defines (`LevelChange`, `PinRequest`). Only UI posts keep a closure.
- **Place**: `Engine.Common`, beside `SpinLock`. All users can import it, and it has no scheduler dependency (`Engine.Async` links the scheduler).
- **A throwing callback** ends the batch: the rest of it is released, not requeued, and the exception goes on to the stage. This is what the universe drain does and tests today.
- **It never waits** for a running apply and knows no thread ids. A caller that must wait, like the universe removal, polls `pending()` through the stage as it does now.
- **`UiQueue` keeps its drain lock.** Its `clear()` waits for a running drain, which a test pins, and its tickers need that lock anyway. Only the list of posts moves. #532 is therefore not solved by this.

### 4.1 Cost

| Moment | Cost |
|---|---|
| Apply with nothing queued (nearly every step) | one atomic load, no lock |
| Submit | one spin lock and one move into a vector |
| Apply with changes | one lock to swap two vectors, then a direct loop |
| Memory | two vectors that keep their capacity; no allocation in steady state |

All five sites lock today even when nothing is queued (**Read**): universes, levels, cell pins and UI posts on every step, render target release on every driven target. After a drain, the next submit allocates again. The new type should therefore cost no more than what it replaces. This is reasoned, not measured. `UiQueue` as a whole gains less, because its ticker locks stay. The other three groups keep their mechanisms, so their hot paths do not change. `ApplyQueue` is for rare changes; anything recorded per actor or per frame in bulk belongs to Barrier or Stream, which record per worker or in batches.

## 5. Open sites

The sites on `master` are listed on the [system page](../../systems/deferred-changes/index.md#where-it-is-used). Still open:

| Site | Group | Applied in | Change |
|---|---|---|---|
| Level add and remove (`Universe`, PR #525) | Request | `Teardown`, after the universes | moved to `ApplyQueue` with the merge of #525 (2026-12-26); still open: a diagnostic for late refusals |
| Cell pins (`CellStreaming`, PR #525) | Request | `CellStreaming` | move to `ApplyQueue` |
| Actor destroy (`Level::destroyActor`) | Barrier | end of each user-code stage | #274, already ruled; the scene detach comes before the destructors (3.2); edits from outside the stages: next row |
| Editor "Remove", collision items | Barrier | the stage that runs the menu callback | #274; spawns and their undo are done (3.6) |
| Editor cell moves (`CellStreaming`) | Barrier | cell streaming step | none; it waits for a cell to load, inside its owner |

`RetireQueue` stays the only GPU mechanism. Ruled in [frame safety](../engine-loop/frame-safety-design.md): "No second deferred-free mechanism with its own tag rule." CPU and GPU retirement stay separate, because their readers advance on different clocks.

## 6. Goals, non-goals, anti-goals

- **Goals**: each case has one obvious home; the five request sites share one tested type; refusals and shutdown follow one rule.
- **Non-goals**: undo or replay; one global command buffer; a priority or an order between owners.
- **Anti-goals**: deferring what gameplay code writes. That was rejected in task graph 8.2, because it gives "set, then read the old value" surprises. No runtime access checks either; those were rejected with W02.6.

## 7. Order of work (**Proposal**)

1. Done (PR #565): bug fix of 3.2, test first. Independent of the rest.
2. Done (PR #566): `ApplyQueue` with unit tests, a TLA+ model and a stress test, plus the removed universes as first user. No Relacy test (owner, 2026-12-25).
3. Done (PR #566): render target release and UI posts.
4. Level changes and cell pins, after PR #525 is merged.
5. Done (W02.26, PR [#665](https://github.com/Heliogrim/Heliogrim-Engine/pull/665)): editor edits from outside the stages (3.6); the level built at editor boot is built between two frames for now. Until the barrier of #274 exists, an edit destroys at once.
6. Done: the questions of 2.1 are on the [system page](../../systems/deferred-changes/index.md), and the review lens for reuse asks: "a new pending list: which group, and why not its mechanism?"

#556, #274 and W02.21 keep their own chunks.

## 8. Tests

- Order is kept per submitting thread; a change submitted while applying lands in the next apply.
- No change is lost or applied twice with several submitting threads and one applying thread.
- `close` against a racing `submit`: each change is either applied or refused.
- A throwing apply callback releases the rest of the batch and does not leave `pending()` stuck.
- Scene fix: add then destroy before one broadcast; add then destroy after the last broadcast; destroy, then reuse of the address.
- Editor edits: two edits submitted at once run one after the other; an edit that destroys and spawns leaves both applied when the caller wakes; an edit runs while no simulation step runs; an edit submitted after `close` wakes its caller with an error.

## 9. Prior art

- Unity's `EntityCommandBuffer` records in parallel, plays back on one thread at a named point, and orders by a sort key that must not depend on scheduling ([manual](https://docs.unity3d.com/Packages/com.unity.entities@1.0/manual/systems-entity-command-buffer-playback.html)). This matches the Barrier group.
- Jolt splits a bulk add into a prepare step on any thread and a short finalize step ([`BodyInterface.h`](https://github.com/jrouwe/JoltPhysics/blob/master/Jolt/Physics/Body/BodyInterface.h)). Useful if a request ever becomes expensive to apply: prepare first, submit the finished result.
- Bevy reports a failed command when it is applied, through a handler ([0.16 notes](https://bevy.org/news/bevy-0-16/)). This matches 3.3.

Nothing is copied from these projects. No patent was found in a short search; that is not a clearance. The engines compared in 3.6 were checked against their documentation or source where marked; Unreal and Unity source were not read.

## 10. Owner calls

All five are accepted (owner, 2026-12-25), Q02.28 for the editor only (3.6). Two earlier forms of Q02.28 are withdrawn: moving destructors to housekeeping (3.2) and queueing only the destroy (3.6).

| ID | Question | Recommendation |
|---|---|---|
| Q02.24 | Are the four groups and the rule "what does it wait for" the model? | Yes |
| Q02.25 | Is a shared type for the Request group enough, with the other groups keeping their mechanisms? | Yes; one type for all would mix four different order and shutdown rules |
| Q02.26 | A request refused at the apply point: diagnostic by default, promise only where a caller needs it? | Yes; no cost for callers that do not ask |
| Q02.27 | File the scene bug of 3.2 now and fix it before this work? | Yes; it is a small change in one file and removes a possible use after free |
| Q02.28 | How may an editor action (spawn, delete, undo) change actors while frames run? | It hands over the whole edit; a stage applies edits one at a time (since 2026-12-30 the `EditStage` of the editor, before that planned in `Teardown`), each with its own barrier; the caller waits for the result |
