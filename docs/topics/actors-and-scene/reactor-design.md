# Cross-Actor Mutation: Tick Rule, Sends and Reactors (Design, W02.18)

**Status**: design, written 2026-11-29 from the owner's rulings 1 to 42 in [actor system](actor-system.md) 4.5 (work chunk W02.18). The rulings are the source of truth; this page groups them by topic so a builder can plan from it. Rejected alternatives and how the rulings came about are in 4.5 and in the [reactor exploration notes](../../sources/reactor-exploration-notes.md). Game code starts with the [reactor guide](../../systems/reactors/guide.md), which has the worked examples.

**As built (2026-12-03)**: build steps 1 to 4 of section 8 (sparse set, record buffer, sort and apply, `Target` for actors, registration builder and build pass) and the consumed-message part of step 7 (`Inbox<M>`, `Each<T>`) are on `master` since merge commit `54e630cc8` ([PR #350](https://github.com/Heliogrim/Heliogrim-Engine/pull/350)); status of the code: experimental, no stage runner or tick integration. System page: [reactors](../../systems/reactors/index.md). Deltas from this design: the record source is the sender's full 16-byte key, so the header is 56 bytes, not 48 (owner, D7: reply-to needs it; tie-break by uid); tags are role-typed (`ComponentTag`, `MessageTag`, `FlagTag`, `OpTag`) on writable anchors, with `GateTag` for require/exclude whose role is only known at build; reactor identity is a `ReactorFn`; build errors are a `Variant` payload; `Target` is the bare actor key, with no instance form yet (D6); exact component match only (D3); message ids are process-local (D4); float `Sum`/`Min`/`Max` are warned, not enforced (D8). Issues [#348](https://github.com/Heliogrim/Heliogrim-Engine/issues/348) and [#349](https://github.com/Heliogrim/Heliogrim-Engine/issues/349) are fixed (2026-12-08 and 2026-12-07).

Markers: a number in brackets, such as [17], cites a ruling of 4.5. **My call** marks a choice made on this page that no ruling covers. **Builder** marks what the rulings leave to the implementer or to measurement.

## 1. Intent

Gameplay code in parallel ticks must affect other actors without data races, without a per-instance order between ticks [1], and without a snapshot [2]. The answer: a tick writes only its own private state and reads only what nobody writes in its phase; every write to another actor's shared state is a record that a reactor applies at the end of the stage.

The owner's principle governs every part. The engine emphasises one path, the one that scales, and makes it the easy one. Other paths stay open: a game developer who takes them pays in scale, not in correctness. A hard cut is made only where a path breaks the design (here: one, the read-only type of section 4.1). Boilerplate counts against a solution.

| What the code does | How it runs | Cost to the author |
|---|---|---|
| Writes its own actor's private state | parallel, immediate, read-your-writes | none |
| Reads another actor's simulated or shared state | parallel, through `ActorView`, no copy | none |
| Affects another actor | parallel; a send whose record lands in the subject's step | `target.send(...)`, or a call node in a graph |
| Writes another actor directly | exclusive tick in the serial tail | one mark; pays in scale |

## 2. Goals, non-goals, anti-goals

**Goals**

- Ticks of all actors run in parallel; cross-actor effects are sends applied in the same step by default on one node [21, 34e].
- Same input, same result, for any worker count: sorted inboxes where effects do not commute, unsorted sums where they do [6, 10, 32].
- One description of a reactor, from C++ or from a graph [19, 20], checked once at registration [15, 24].
- The record format and the handle can later cross a server node unchanged [30].
- Load degrades rates and step rate before anything is dropped [31].

**Non-goals**

- A stock effects reactor (buffs in data). It is a worked example in the guide [16].
- Mixed components (shared and private fields in one type). They wait for reflection [7].
- A design for several server nodes. Only format constraints are fixed [30].
- Demotion back to an instance [33].
- The node editor and the graph compiler (assumed to be their own chunk [19]).

**Anti-goals**

- A "run after" edge between ticks, per class or per instance [1].
- A snapshot or second copy of readable state [2].
- A runtime switch of the exclusive mark [8].
- Implicit order between reactor types, by registration or otherwise [15].
- A combine function written by the game for accumulators [32; marked as a call, not ruled].

## 3. Constraints

- C++23, clang-cl, no reflection. C++26 reflection is named by the owner as the later tool for glue beyond `send`; its clang-cl support is not checked (Open list of 4.5).
- No runtime access checks of the kind rejected with W02.6. The only check is the development-build emit check of [24]: each send made inside a reactor stage is compared against the running reactor's declared emits. Release builds do not check.
- Builder metadata is paid in a build pass, not in the execution pass [25]. Registration compiles into flat tables that the runner only reads (as [task graph](../concurrency-fibers/task-graph-design.md) 6.2 and 6.3 split builder and runner); the pass reruns only when reactors, mounts or shapes change.
- Overhead in very small scenes is no concern. The target is the single-shard open-world MMO; batch promotion from instance to actor is required for it (4.5, owner requirement).

## 4. The model

### 4.1 State kinds and visibility

A component type is either **shared** or **private**, by one mark on the type [7]. State falls into three kinds by writer: simulated (the engine writes it between phases: readback, character move, animation, sockets), shared (written only in a reactor step), and private (written by the owner's tick). The fields of a shared component are what others may read; its non-const methods are what others may ask for. A private component may carry messages and applied methods as well [39]: private means unreadable for others, not unaddressable. Its fields stay invisible, it cannot be watched with `wakeOn`, and a record applied to it marks no touched set, so a sync of private state to one party uses the change marks of engine loop exploration 5.2d.

| Where the code runs | Own actor | Another actor |
|---|---|---|
| Parallel tick | private mutable; shared const plus send | `ActorView`: simulated and shared const, send |
| Reactor step (declared components held exclusively [34d]) | everything mutable, private included | `ActorView` read-only, shared fields only (owner 2026-12-02); sends (outbound records) |
| Exclusive tick or handler | everything mutable | everything mutable |

A parallel tick that asks a `Target` for its actor gets an `ActorView` (working name), not a const actor [26]. It exposes four things, each frozen while ticks run:

- identity and structure: handle, shape, `has<T>()`, parent and children as views (frozen until the barrier [5, 14]);
- simulated state from the spatial scene system: world transform, bounds and velocity as of the stage start; never the owner's local transform;
- shared components: `view.get<T>()` gives `ref<const T>` or nothing; a type not marked shared is a compile error;
- `send`.

No private components, no walk over the component list, no pointer to the actor or a component. An actor that moves itself in a tick is seen by others at its stage-start transform; its own `getUniverseTransform()` stays fresh [3, 26]. Code that runs while no tick and no reactor runs (the UI data watcher after the update ticks, an exclusive tick) reads without restriction [26]. `const` stays shallow: shared components hold plain values and `Target`s, enforced by review, not by a type check.

### 4.2 Three send forms

| Form | C++ | Sorted | Logic |
|---|---|---|---|
| Applied method | `target.send(&Vitals::addHealth, 5.F)` | yes [6] | the method body, run when the inbox is applied; sees only its own component; does not send |
| Consumed message | `target.send(Vitals::Damage { 12.F })` | yes | none in the message; steps take it as `Inbox<Vitals::Damage>` |
| Accumulator | `target.accumulate(&Vitals::incomingHeal, 5.F)` | never | none; the combined value is folded into the field |

A method is applied or consumed, never both [11]. A consumed message is a small struct of plain values nested in its component and derived from `Message<Component>` [20]:

```cpp
struct Vitals : SharedComponent {             // the form of the shared mark is not ruled [7]
	f32 health;
	i32 incomingHeal;                          // accumulated, integer on purpose
	struct Damage : Message<Vitals> { f32 amount; };
	void addHealth(f32 amount_) { health += amount_; }  // applied method
};
```

The two send forms differ on purpose: switching between applied and consumed changes semantics, so call sites must be touched [20]. A consumed message stays in the sorted bucket; a step takes the inbox mutable to rewrite records (shield, armour) or const to read them [11].

The **accumulator** [32] targets a field: sum by default, `accumulate<Max>` or `<Min>` for extremes. One operation per field, fixed at registration; two operations on one field are a hard stop. The engine combines records per subject and field on each worker before bucketing (and before a node crossing [30]). The field is a plain arithmetic or vector type. Folding marks the subject as touched (4.6); a clamp or a death check is a reactor with `wakeOn`.

`MaxBy` and `MinBy` keep one whole record by key and carry its other fields along. The engine appends source handle and counter to the key, so the order is total and the fold stays commutative and associative. The key comes from the sender (the leading key of [10]); without a meaningful key, "last" is a fixed, arbitrary winner. A struct whose members each have their own operation is one accumulator and one record per subject.

```cpp
struct LastHit { u64 time; Target source; i32 amount; };
target.accumulate<MaxBy<&LastHit::time>>(&Vitals::lastHit, LastHit { now, self, 12 });
```

**Float pitfall** [32]: a float sum depends on combining order in its last bits, and combining order depends on worker count. A sum that must be exact for any worker count uses integers or fixed point, the recommended type for accumulated gameplay values. Floats are not sorted to repair this. An accumulated value has lost its sources; "who dealt the last damage" uses `MaxBy` or a sorted form; a sum with a condition per record (heal only if not poisoned) is not an accumulator; anything where the whole sequence matters (armour that wears per hit) is a sorted inbox.

### 4.3 Target and promotion

`Target` is a virtual identity [17]: an actor, or a collection plus an index for an instance without identity. It survives promotion and demotion through a redirect in the collection. Sends are uniform on both forms; reads are not: `target.asActor()` gives an `ActorView` or nothing. There are two forms only; a tier between them is not an engine part. Every actor has a handle, a pooled one too, with an entry in the table of its handle domain [42, 44, 50]. A reference is identity plus location [52]: a 64-bit uid that is never reused and a domain plus slot that is reused at once, with no generation. The bare key is 16 bytes: actor = {uid, domain+slot}, component = {actor uid, owner domain+slot, 32-bit serial}. A component is addressed as actor, type and, for a repeated type, which one [18], never by its guid; its serial is never reused, so a stale reference cannot hit a new component [52]. The guid stays for saving, loading and network identity, with a guid-to-handle table.

A collection type declares the recipe its instances promote to and may declare handlers that answer a message without promotion. When records are bucketed, a message to an instance resolves in this order: a declared handler runs; else, if the recipe's shape has the component, the instance is promoted and the message delivered; else it is dropped and counted. `send` does not check. `target.answers(&T::method)` is the explicit query; its answer may be one barrier old. A collection handler runs when the inbox is applied, sees its collection's data for that index and does not send (my call [34]). `accumulate` on an instance promotes by the field's component (my call [34]).

Promotion [33] runs at the barrier, in the publish step with the other creations, under a budget per stage that also covers mass inserts into the spatial scene system. The budget is fine-grained and allows bursts (a space changing node, a level streaming in). What does not fit waits, in order of first request; its records wait with it per `Target`, in order, and are delivered in the reactor stage after the promotion, sorted as usual; accumulator records keep combining while they wait. Above a threshold of waiting records, or by relevance, an instance is promoted ahead of its turn. Handler-answered messages are not budgeted. Promotion is gap-free with serials: the promoted actor's components take fresh, never-reused serials [52], and the target resolves once per sequence after it.

A message to an instance therefore arrives one stage later than a message to an actor: the check that triggers the promotion happens at bucketing, the promotion at the next barrier's publish [17, 33, 34c]. This is a documented limit; a solution is looked for when it causes a problem (owner). A development build reports a backlog that outlives a set number of steps; release counts. Budget, backlog and waiting records need metrics from the start. While waiting, `answers()` is true and `asActor()` gives nothing.

### 4.4 The send path

| Step | What happens | Rulings |
|---|---|---|
| Send | The caller writes a record into its worker's buffer: subject `Target` (the bare 16-byte key, ruling 52), registered message id, plain-value arguments, optional leading key, source handle, per-source counter. Accumulator records are combined per worker. | 10, 30, 32 |
| Bucket | At the start of a reactor stage, by space first, then in subject order (handle order, the memory order inside the space; taken for now, ruling 48, `HandleOrderWalk` is the gate). Records are sorted by location. Instance targets are resolved (4.3). The microloop resolves a target once per sequence of records for one subject and keeps the live pointer on the stack until the next sequence; there is no cache [52]. | 17, 28, 48, 52 |
| Hot-space cut | A bucket above a threshold is cut into chunks of about equal record count, between subjects, aligned to the cluster slot. The same cut applies to due lists and touched sets. A quiet space stays one item; the space scope is not divided. | 28 |
| Sort | An inbox that does not commute is sorted by leading key, then source handle, then counter. Sums are never sorted. | 6, 10 |
| Apply | Applied methods run on the subject's component, accumulators are folded; both mark the touched set. Nothing sends here. | 24, 25, 32 |
| Steps | Reactor steps run per subject in their derived and declared order; consumed messages arrive as `Inbox<M>`. | 11, 15 |
| Emit | Sends made in steps feed the next micro-cycle of the same stage. | 21, 24 |

**Micro-cycles and cap** [24]. The cap is a project setting per reactor stage (first default 8, an estimate above the three hops of an escrow). At the cap nothing is dropped: remaining records carry over into the next reactor stage in order, keep their keys and sort with the fresh records of their inbox (my call [34]); development builds report an error, release counts.

**Flow check** [24]. At registration: reactor A emits M, reactors B and C consume M. The flow must be a DAG; its longest path bounds the micro-cycles a stage needs. A cycle is a hard stop unless one emit in it is marked as **feedback** (request and grant needs this). Marked cycles are the only place the cap can be hit. A tick's sends need no declaration.

**Trace** [24]. In development builds each record carries its cause (emitting reactor, the record being handled, micro-cycle number), so a report walks back to the tick or handler that started the chain. A stage can list records queued per reactor and micro-cycle, which reactor types ran serially and why, and what carried over. Release builds keep counters only.

**Emit check** [24]. Development builds check each send inside a reactor stage against the running reactor's emits. The same check holds an applied method to "does not send", because no reactor is running while the inbox is applied.

### 4.5 Reactor definition and registration

A reactor is a plain function over a tuple of components, separate from the component, which stays the contract [11, 20]. The signature gives the tuple and the declared sets: `T&` is a write, `const T&` a read, `Each<T>` a range for a type the shape holds several times [18], `Inbox<M>&` or `const Inbox<M>&` a consumed message; a reactor may take several inboxes (my call [34]). `Inbox<M>` is a view over a contiguous, sorted range of one subject's records; it owns nothing, so a test builds one from a plain range and calls the reactor directly [41]. A plain `T&` on a shape with several `T` is a hard stop for that shape.

```cpp
void applyShield(Inbox<Vitals::Damage>& hits_, Shield& shield_);
void checkDeath(const Vitals& vitals_, Life& life_);

registry.registerReactor(&applyShield)
	.before(&applyArmour);
registry.registerReactor(&checkDeath)
	.wakeOn<Vitals>()
	.emits<Life::Died>();
registry.registerReactor(&bleed)
	.require<Bleeding>()
	.maxDt(0.25F);
```

Settings: `.require<Tag>()` (opt-in tag), `.exclude<Tag>()` (its mirror [40]: a fixed tag is resolved per shape in the build pass, a runtime flag is one sparse-set lookup per stepped subject; a record for an excluded subject is dropped and counted apart, my call), `.before(&other)` (order against a named reactor), `.maxDt()` (largest tolerated dt for timed work [13]), `.emits<M>()` (stated emits; `.feedback()` on one emit to allow a cycle, spelling **my call**), `.wakeOn<T>()`, and the stage mounts of 4.7. An `Emit<T>&` parameter was rejected [24]. `requires` is a C++20 keyword and cannot name a member function, so the setting is spelled `.require<Tag>()` here, in the sample and in code [34].

A repeated component arrives as `Each<T>` (a range of references on a pooled actor, not a contiguous span). A message to one of them is sent through the component (`wheels[2].send(&Wheel::hit)`); the record carries which one. There is one inbox per actor and message, sorted across all components of that type; `hit.component()` names the component [18].

**Graph form** [19]. A reactor graph compiles to the same description: input nodes (any number of component types, single or `Each<T>`, explicit mutability, a `wakeOn` toggle [25]), event nodes (one message inbox, mutable or const), the chamber with the logic, output nodes (write an inbox item, write a mutable input, emit a record), and a required-tag setting on the asset. A write to a const input is a graph error. An inbox may be taken without its component; the component then counts for the match, not for access. Emits are derived from the nodes [24], as is the exclusive mark of a graph-defined tick [8].

**Order between reactor types** [15, 19]. Types whose sets do not overlap run in parallel. A writer runs before its readers in the same stage, derived from the sets. Exclusive means per declared component [34d]: two reactor types with disjoint sets may step one subject at the same time, there is no lock per subject, and the work item is reactor type times chunk. A component or actor read in a step shows what earlier reactors wrote, in reactor order, so a declared order works like a store with release semantics for the later reactor [34a]. Two writers of one thing, and any cycle, need a declared order; a missing one is a hard stop at registration. The order is per type, never per subject. "X before Y" is one constraint set fed from two places: the reactor's own `.before`, and one ordering asset per project. The editor lists every unordered pair with its two candidates.

**Matching** (working assumption, not ruled): a reactor works on every actor whose shape has its tuple, resolved per shape; the storage form changes only how a handle resolves to the tuple (fixed offsets in a sealed archetype, an offset table per shape cluster, a gather for a pooled actor). A component is resolved by its serial in the owner's component list; the byte offset of a sealed actor is only a cache [52]. De-optimising keeps the handle, so pending records survive; a record for a removed component is dropped. A miss at the slot (uid mismatch or free slot) looks up the uid in the move map of moved instances and self-heals, or fails [51, 52].

### 4.6 What wakes a reactor

A reactor steps a subject for one of three reasons [25]: consumed records for it, due time [13], or a watched component that was touched. A const input alone does not wake it.

All three use one structure [12]: a **sparse set** of handles (paged sparse array plus dense array of handles; inserts collected per worker, merged at the barrier). It serves:

- runtime state that decides whether a reactor works on a subject now (dead, stunned, burning), and rare tags. Such a flag is shared state, changed only in a reactor stage [12]. A reactor step sets or clears it on its subject directly; a tick sends, and the applied method of that send changes the membership (my call [34]). A change is published at the end of the micro-cycle it was made in: reactors of the next micro-cycle see the new membership, so damage, apply, health change and death form one chain and others react to the death in the same stage [35]. Adding or removing a component stays possible and costs scale.
- the wake list of subjects with records;
- due lists: inside a near space, one per rate and per reactor, so a rate change moves a handle, never the actor [13];
- touched sets: one per watched shared component type per micro-cycle. Applying a record, folding an accumulator, a step that takes the component mutable, or a mutable reference handed out by a scope (4.9; so an exclusive tick that writes a shared component wakes `wakeOn` reactors in the reactor stage that follows) marks the subject [34b]. A `wakeOn<T>` reactor steps over the marked handles after that micro-cycle's writers, at most once per subject; then the set is cleared. Values are not compared [25]. A mark never crosses a micro-cycle [38]: a `wakeOn<T>` reactor that writes `T` (a clamp) does not wake itself, the reactors ordered after it read its result in the same micro-cycle, and a reactor ordered before a writer is not woken for that write. A reaction that has to go back is a message, under the flow check of 4.4.

Rates [13]: by default on one node a record is applied in the stage it arrives in [34e]; rate applies to timed work only. The default does not hold for a record that crosses a node (at least one step [30]), for a consumed record whose reactor is not mounted in that stage [21], for a record waiting on a promotion [33], and for records carried over at the cap [24]. Relevance is one factor shared with actor sync, distance first. Coarse: one tier per space, skipped with one check. Fine: due lists inside a near space. The space (the streaming cell) is the unit of scale for rates, record buckets and the space scope; a game with one space pays in scale.

Example (estimate from [25]): 20,000 actors alive, 800 hit: 800 records, 800 marks, 800 death-check steps.

### 4.7 Stage placement and the barrier

Every user-code stage (`ActorTickPrePhysics`, `ActorPhysicsEvents`, `ActorTickPostPhysics`) ends the same way [21]. By default on one node, sends of a stage are applied at its end and the next stage sees the result (exceptions in 4.6 [34e]). A reactor is mounted in all three by default and may be limited to some; its consumed records then wait for its next mounted stage. Applied methods are applied at every stage. Timed work runs once per step, in the reactor stage after the pre-physics tick, or in the reactor's first mounted stage.

Barrier order, per user-code stage:

| # | Step | Rulings |
|---|---|---|
| 1 | Publish creations: component lists, spans, reactor and due lists, scene systems, the move out of a sealed cluster; promotions within budget; spatial scene system inserts with the transform and bounds the creator set (a point if bounds are unknown); spatial scene system updates for transforms written by ticks, from the hierarchy change list | 14, 29, 33 |
| 2 | Reactor micro-cycles (4.4), up to the cap | 21, 24 |
| 3 | Execute destroys: every scene system drops its entry and detaches the model, then the component is freed; one write to the spatial scene system at the end of the barrier: the moves written by reactor steps and the removal of destroyed actors | 21, 27, 29, 34a |

Reactor queries see the publish state of step 1 in every micro-cycle; direct reads see earlier reactors' writes in reactor order [34a]. After the pre-physics reactor stage the end-of-barrier write may fold into the update after readback, if nothing between the two reads the spatial scene system. Checked against the declared sets of task graph 8.1 (2026-11-29): no stage from `SceneBroadcastPrePhysics` to `SocketSync` declares a read of `scene::SpatialSceneSystem`, so the fold is allowed as the table stands; the character sweeps of C1 read the physics scene. It cannot wait for the next barrier's publish, because the ticks in between would query stale positions [34a]. A destroy requested by a reactor step runs in step 3 of the same barrier (my call [34]).

A component or actor created in a tick exists at once and its creator may use it and send to it; everyone else learns of it at step 1 [5, 14]. Because the first barrier runs before physics, actors spawned in the pre-physics tick are simulated and drawn in the same frame. An actor created by a reactor step is published at the next barrier, so micro-cycles never publish in the middle [29, default not contested].

```hg-diagram
flowchart LR
  T1[ActorTickPrePhysics] --> R1[ActorReactPrePhysics]
  R1 --> SB1[SceneBroadcastPrePhysics]
  SB1 --> P[animation, character, physics, readback, A2, A3]
  P --> S[SpatialSceneSystemUpdate]
  S --> T2[ActorPhysicsEvents]
  T2 --> R2[ActorReactPhysicsEvents]
  R2 --> T3[ActorTickPostPhysics]
  T3 --> R3[ActorReactPostPhysics]
  R3 --> B[SceneBroadcastPostPhysics]
```

### 4.8 Spatial queries

A query from a tick answers from the spatial scene system, not from the actors, and sees the state of the stage start: the same answer for every tick of that stage in any worker order [22]. It returns `Target`s in a fixed order. Write points are two: the barrier (4.7, step 1 for creations and ticks' transforms, the end write for reactor moves and destroys [34a]) for what user code did, and the update after readback and socket sync for simulated bodies [22, 29]. So queries in `ActorPhysicsEvents` and `ActorTickPostPhysics` see the moved, simulated scene; queries in `ActorTickPrePhysics` see what the last step left; a reactor step that queries sees the state step 1 left, in every micro-cycle, not the moves of earlier reactors [34a]. A projectile spawned before physics is found in the event stage and the post-physics tick of the same step. Overkill from parallel picks is a claim or a planner, not the query's concern. A batched query answered at the barrier may be added later.

### 4.9 Exclusivity ladder and scopes

The exclusive mark is static: one per tick function of a component type, known to the task graph before the stage runs, with one serial tail per tick stage [8]. Behaviour that needs wide reach only sometimes lives in a separate component, present only then.

The mark names a scope [9]; a mutable reference comes only through the scope:

| Scope | Reach | Runs |
|---|---|---|
| self (default) | own actor | parallel |
| pair or group | listed members | pair-exclusive dispatch (serial first) |
| space | the handle's space (a stock group, no upkeep); global systems and actors across the border are reached by sends | per space |
| world | everything | serial tail; the only scope where a pointer kept across the scope is harmless |

### 4.10 Couplings between actors

Three tiers [23]:

- **Flow** (leech, tether, boost, aura): a link list on one endpoint; that endpoint's timed step walks it and sends. Sums go through accumulators; a target-dependent amount is request and grant, answered one micro-cycle later. A pulling tether is a constraint or an impulse into the physics input.
- **Exchange** (trade, market, party pool, claim): a subject of its own. A trade is an escrow actor (offers, reserve by request and grant, commit or release; about three micro-cycles); a market is one actor with an order book and a sorted inbox; a pool lives on the party actor.
- **Joint step** (paired animation, two-character IK, cutscene): a group actor lists members as `Target`s; a group-scoped reactor gets their components mutable; two groups sharing a member do not step at once. Small, local, bound to one node. Instance members must be promoted first.

Flow and exchange keep every subject single, so they run in parallel and can cross nodes. Known limits: a transfer by sends is not atomic; a stale link entry sends into nothing (dropped and counted); a hot hub is one worker by nature and is split by game design. Estimates (unmeasured): 125,000 links give 250,000 records per link step, 2 to 3 ms on 16 workers; 1,100 pair trades per step, 2 to 3 ms of processor time.

Spending shared state follows the same rule (4.5 Proposal, not contested): a tick sends a request, the step grants in inbox order and emits granted or refused, the owner acts on the grant later in the frame.

### 4.11 Scene models name their origin by handle

A scene model holds a handle to its origin, no pointer [27]. A pointer resolved from the handle lives inside one `create` or `update` call. A scene system's mapping is keyed by handle. At the destroy barrier every scene system drops its entry and detaches the model before the component is freed; the model may outlive the component, and `destroy` never reads the origin. A detached model, or one whose handle resolves to nothing, is skipped. Getters a render pass calls return state copied in `update` (today `DirectionalLightModel::getLightDirection` and `UISceneModel::getWindow` read the component). The way back from a model (picking, a physics body to its `Target`) goes through the handle; a change is a `send`. This replaces the relocation functions and mass pointer rebuild of actor-system 8.2 for models.

### 4.12 Degrading under load

Three steps, the first two automatic [31]:

1. Per space: rate tiers drop for a space over budget, never beyond a reactor's `maxDt`. Records are still applied in their stage by default [34e]; nothing is dropped or queued without bound.
2. Per node: the step rate drops with real time kept (larger dt), bounded by physics and declared tolerances.
3. Per node, last, opt-in (default off): time dilation. dt stays fixed, the node runs fewer steps per second, and exposes a time scale that clients and neighbours read.

A controller per node measures cost per space against the budget with hysteresis and reports each change in the development trace. Rule for the guide: timed state keeps a remaining duration or reads its node's clock, never a world clock.

### 4.13 Format constraints from crossing a server node

Not a multi-node design; these formats must not rule it out [30]:

- The handle carries no node. It is identity plus location, `{uid64, domain+slot}`, with no generation [52]; it names a handle domain, not a place, and stays valid when an entry moves between domains: the old slot is freed at once and a stale reference self-heals through a uid-keyed map of moved instances, with no forwarder in the table [50, 51]; one table maps a domain to its node. The uid never crosses the wire: each link translates through short link ids [53].
- A record is plain data: subject `Target`, registered message id (an applied method by its id, never a pointer), plain-value arguments, leading key, source handle, counter. No closures; a reply-to is a `Target` plus a message id.
- A cross-node send is the same call; bucketing routes it to an outbound buffer shipped at the barrier, with sums combined first.
- Micro-cycles do not span nodes; a hop across costs at least one step.
- A cross-node read is a local replica with the `ActorView` contract, shipped after the owner's reactor stages using the touched sets as the change list. Replicated data must be serialisable and recoverable.
- Scopes are local to one authority.

## 5. Task graph rows

New rows for [task graph](../concurrency-fibers/task-graph-design.md) 8.1, added there as well. Stage names are **my call**. Each reactor stage hosts the whole barrier of 4.7 (publish, micro-cycles, destroys, then one write of reactor moves and removals to `scene::SpatialSceneSystem` [34a]) as one task graph node (**my call**; [21] only says the three stages are three more `acs::Registry` writers in an already serial chain). New key `scene::SpatialSceneSystem` (placeholder, needs its `access_resource` specialisation).

| Stage | Graph | Lane | Reads | Writes | Edges |
|---|---|---|---|---|---|
| `ActorReactPrePhysics` | step | Critical | `core::Timing`, `scene::SpatialSceneSystem` | `acs::Registry`, `scene::Scene`, `scene::SpatialSceneSystem`, `physics::PhysicsInput`, `network::ActionOutbox` | after ActorTickPrePhysics; before SceneBroadcastPrePhysics |
| `SpatialSceneSystemUpdate` | step | Critical | `physics::PhysicsSceneSystem`, `acs::Registry` | `scene::SpatialSceneSystem` | after SocketSync; before ActorPhysicsEvents |
| `ActorReactPhysicsEvents` | step | Critical | `core::Timing`, `scene::SpatialSceneSystem`, `physics::PhysicsSceneSystem` | as `ActorReactPrePhysics` | after ActorPhysicsEvents; before ActorTickPostPhysics |
| `ActorReactPostPhysics` | step | Critical | `core::Timing`, `scene::SpatialSceneSystem`, `physics::PhysicsSceneSystem` | as `ActorReactPrePhysics` | after ActorTickPostPhysics; before SceneBroadcastPostPhysics |

Notes:

- `scene::Scene` is written because the barrier publishes to and detaches from scene systems [14, 27]. `physics::PhysicsInput` and `network::ActionOutbox` are written because steps run user code like ticks do (**my call**, mirroring the tick rows).
- The two reactor stages after physics read `physics::PhysicsSceneSystem`, as their tick stages do, so a step there can raycast or sweep [36]. The pre-physics one does not, as its tick does not. A reactor step that runs on another machine would need the physics scene; that belongs to the cluster layout.
- No reactor stage reads `physics::PhysicsEvents` or `animation::AnimationEvents` [37]. The handler or tick that receives an event sends a record with the data the reactor needs; that glue is game code for now. A stock forwarder is expected later and waits for a proper design of physics, character physics, animation and IK.
- The three user-code stages gain a read of `scene::SpatialSceneSystem` (queries and `ActorView` [22, 26]).
- Under the `scene::NodeLocals` split of 8.2, reactor stages declare W for both registry keys (steps hold their declared components exclusively and may move nodes [34d]); `SpatialSceneSystemUpdate` reads `scene::NodeLocals` only, since socket-synced and read-back transforms go through the node API.
- `SpatialSceneSystemUpdate` on a server build runs as on a client.

## 6. Left to the builder

- Tier count, rates and hysteresis of relevance tiers [13].
- Hot-space cut threshold [28].
- Promotion budget classes and numbers, the early-promotion threshold of waiting records, the backlog report after a set number of steps [33].
- Load controller numbers and hysteresis [31].
- Whether the end-of-barrier write folds into the update after readback. The declared sets of 8.1 allow it (4.7); what remains is a measurement [34a].
- Spatial scene system write form [29]: direct index update, overlay (immutable index between rebuilds, pending list that queries also test; a threshold flushes it into the affected subtrees or forces their rebuild; a full rebuild when imbalance or density costs performance), or a flat transform column with loose bounds. Game code cannot tell them apart.
- A bit beside the slot for runtime flags, only if a measurement asks for it [12]. The owner requires sparse-set lookups for `.require` and `.exclude` to stay within a budget of a few nanoseconds; the number is set by measurement [40].
- Storage-form resolve of a handle to the reactor tuple (working assumption after [25]).
- A per-component view of an inbox for repeated components, only if it proves common [18].
- A state-per-index tier inside a collection, only if measurement asks [17].
- Pair-exclusive implementation (serial, per component, colouring) for group scopes [9, 23].
- The node editor and the graph compiler, as their own chunk [19].
- Where the sends of a step go when a test calls a reactor directly, and a test harness that runs a reactor stage on a small registry [41].

## 7. Not decided, not checked

From the Open list of 4.5:

- Whether the owner's tick may see its own change to reactor-owned state before the step. Default: the owner sends like everyone else.
- The cluster layout behind [30] and [31].
- A stock forwarder from physics and animation events to messages [37].
- Raw addresses inside one micro-cycle (owner's idea of 2026-12-29, for later). A reactor could hold component addresses instead of resolving a handle per access, if code, task graph or reactor system proves that the work neither outlives nor overlaps a barrier. The barrier order of 4.7 points that way: creations are published in step 1 and destroys run in step 3, so nothing is published or freed during the micro-cycles of step 2. Open: whether a component created by a reactor step can move existing ones in storage, how a step is kept from storing such an address beyond its micro-cycle, and what the handle lookup costs today (not measured).
- Demotion of an actor back to an instance, and what is kept as the diff against the procedural base [33].
- Glue for C++ beyond `send`: deferred to the archetype declaration (actor-system 8.7); C++26 reflection support in clang-cl not checked.
- Replay in a resimulation (W56.0); unread related work; the comparison with other server architectures was given from memory and is not verified.

Not checked or unmeasured in the rulings (every number is an estimate):

- No cost of rates, tiers or the reactor stages is measured [13, 21].
- Sorting the bucket by subject: 10 to 20 ns per record more in a hot space [28].
- Spatial scene system: 100 to 300 ns per changed actor for a direct update, 5 to 20 ns for an append or column write [29].
- Gather for a pooled actor: about one miss per tuple member (working assumption).
- Coupling estimates of 4.10 [23].
- Bytes per promoted actor, cost per promotion, modified instances per loaded space [17].
- `RenderSceneSystem::remove` is a quadratic match today and needs an index by handle before mass destroys [27].
- Whether the fixed step of the engine loop (W02.11) allows a time scale per node [31].
- The stock accumulator's operations and composition only, no game-written combine: a prior call in [32], not ruled.

Checked in the code on 2026-11-29 through lookup agents (the files were not read by the author of this page). Superseded in part by rulings 44 and 52 (2026-11-30, 2026-12-01): the generation is replaced by a uid, pooled actors get a handle table entry, and `CachedActorPointer` is decommissioned (49). The finding below is the state of the code then.

- Handles carry a space [30]: `acs::Handle` is 64 bits, 12 bits space, 20 bits generation, 32 bits index (`Engine.ACS/Handle/Handle.hpp`); `Registry::Space` holds the handle table and the cluster regions. Only archetype actors have a `Handle`. Pooled actors and components are keyed by `ActorGuid` and `ComponentGuid` (128 bits, no space), so `Target`, the bucket by space and the sort key need one form for both. Ruled as [42]: pooled actors get a handle and a space; this lands with the rework of the ACS pool and storage code.
- Physics scene system models [27]: `PhysicsSceneSystemModel` stores `nmpt<SceneComponent> _owner` and reads it in `create`, `update` and `readback`; no `destroy` reads it (box and sphere collision models). `PhysicsSceneSystem::remove` is a linear scan that compares owner addresses; a model is erased in `postprocess` once its owner is null, and no code that clears the owner was found. The physics side needs the same change to handles as the render side. Owner (2026-11-29): the erase in `postprocess` is a real problem, but the physics scene system is a naive glue version that was never implemented properly and is nothing to rely on yet; the finding is not tracked on its own and goes away with a proper implementation.
- Physics scenes [31]: one `JPH::PhysicsSystem` per `PhysicsSceneSystem`, one `PhysicsSceneSystem` per `GameScene`. How a universe owns its scene was not followed.

## 8. Suggested build order (my proposal, not the owner's)

Each chunk builds and tests on its own.

1. Sparse set (paged sparse array, dense handles, per-worker inserts merged at a barrier) with tests.
2. Record buffer per worker, bucket by space and subject, sort by key, apply of applied methods and accumulators (sum, min, max, then `MaxBy` and `MinBy`). Determinism test: same end state for 1 and N workers, integer sums.
3. `Target` for actors only (no promotion); `send` and `accumulate`; drop and count for missing targets.
4. Reactor registration builder and the build pass: sets, order derivation, hard stops, flow DAG with feedback marks, flat tables.
5. Stage mounting: the three reactor stages and the barrier order in the task graph; micro-cycles and cap with carry-over.
6. Wake sets: record wake list, touched sets with `wakeOn`, due lists with `maxDt`.
7. Consumed messages: `Message<Component>`, `Inbox<M>`, `Each<T>` and per-component records.
8. Shared and private marks and `ActorView`.
9. Spatial scene system write points: barrier inserts, moves and removes, `SpatialSceneSystemUpdate`, scene model detach by handle.
10. Promotion from instances: collection recipes and handlers, budget, waiting records, metrics.
11. Exclusivity scopes beyond world: group, pair, space.
12. Development trace and emit check.
13. Load controller and rate degradation, once 6 and 9 exist and can be measured.
