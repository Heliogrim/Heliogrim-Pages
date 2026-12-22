# Reactors: related work, genre matrix and scale estimate (exploration notes, 2026-11-28)

Notes from the W02.18 design conversation of 2026-11-28, kept so the reasoning behind [actor system](../topics/actors-and-scene/actor-system.md) 4.5 (rulings 9 to 13) is not lost. Rulings 14 to 25 of 2026-11-29 settled much of what is listed here as open or as a proposal; section 6 maps them. This is not a design. Rulings live in 4.5; what is listed here as a proposal or a finding is not ruled.

Labels: **[verified]** = read in the primary source by a search agent in this session. **[unverified]** = a secondary source or from memory. **[estimate]** = a calculation without a measurement. Game facts in section 3 are from memory and unverified, except Factorio and VRage (verified in 4.5).

## 1. Related work read in this session

### 1.1 State-effect pattern and bulk synchronous models

| Source | What it says | Bearing |
|---|---|---|
| White et al., "Scaling Games to Epic Proportions", SIGMOD 2007, [PDF](https://www.cs.cornell.edu/~wmwhite/papers/2007-SIGMOD-Games.pdf) [verified] | State "cannot be modified directly by an SGL script" (section 4). Effects combine by sum, min or max, "associative and commutative" (4.2), and are applied in a step after the tick. Range queries are aggregates with a box predicate over start-of-tick state (4.3), served by an index built per tick: layered range tree, kD-tree, sweepline; O(n²) to O(n log n) per tick (5, 6). 2 GHz Core Duo, about 10 aggregate queries per unit per tick, plot up to about 14,000 units | The read rule and the accumulator. A spatial query from a parallel tick reads state nobody writes in that phase (W02.18 point 3) |
| Sowell et al., "From Declarative Languages to Declarative Processing in Computer Games", CIDR 2009, [arXiv 0909.1770](https://arxiv.org/abs/0909.1770) [verified] | "A script cannot read any effects during a tick" (2.1). "Each state attribute is assigned to (or owned by) a single update component, such as the physics engine" (2.2). Commuting effects cannot express a trade: "all writes succeed -- even those that conflict" (3.1), named as the cause of duplication bugs. Proposed, no evidence it was built: an atomic transaction with constraints that the update engine accepts or aborts (3.1); `waitNextTick` for behaviour over several ticks (3.2) | One writer per kind of state. Trade needs a transaction that is its own subject. Effects cannot trigger effects inside a tick and no fixpoint or cap is described, so the micro-cycle cap has no precedent here |
| White et al., SGL demo, SIGMOD 2008, [PDF](https://www.cs.cornell.edu/~wmwhite/papers/2008-SIGMOD-Games-Demo.pdf) [verified] | Any aggregate defined on the type may combine effects (AVG, UNION) | |
| Malewicz et al., "Pregel", SIGMOD 2010, [PDF](https://kowshik.github.io/JPregel/pregel_paper.pdf) [verified] | A vertex reads the messages sent to it in the previous superstep, writes itself and sends (section 2). "There is no guaranteed order of messages in the iterator" (3.1). Combiners "should only be enabled for commutative and associative operations" (3.2); aggregators likewise (3.3). Topology mutations take effect in the next superstep: removals first (edges before vertices), then additions (vertices before edges), then compute; remaining conflicts go to user handlers (3.4). A vertex votes to halt and is skipped until a message wakes it (2) | One hop per cycle. Sums only: the sorted inbox for effects that do not commute is ours. Deferred topology change is the nearest precedent for destroy at the barrier. Vote to halt is the "skip an idle subject" rule |
| Ford, "Overwatch Gameplay Architecture and Netcode", GDC 2017 [abstract verified; detail unverified, from a third-party Chinese transcript] | Components hold state and no behaviour; systems hold behaviour and no state. Side effects are queued into singleton records (a contact array, `ModifyHealthQueue`) and one system applies them once per frame. Deferred creation cost a frame of delay and was changed to creation mid-frame. Ford wishes tuples were declared so that read-only access is known and systems can run in parallel | The reactor inbox, and pending records as data that ordered systems work on. Supports immediate creation (ruling 5) |
| Genova, "Multithreading the Entire Destiny Engine", GDC 2015 [abstract only, second attempt] | Nothing beyond the abstract was reachable | Unanswered |

Not reachable after a second attempt: the Sandbox 2008 SGL paper, Unreal Sequencer (the Epic pages returned a table of contents only), Unreal Mass access declarations and processor order (source is private), the Destiny talk.

### 1.2 Tags, toggles, filters and overrides in ECS libraries

| Engine | Finding | Label |
|---|---|---|
| EnTT ([entity.md](https://raw.githubusercontent.com/skypjack/entt/master/docs/md/entity.md)) | An empty type "is not instantiated by default... only the entities to which it is assigned are made available". Storage is a sparse set per type, so adding or removing a tag is an insert or a swap-and-pop in that pool and moves no other data. "Systems... are plain functions"; the library runs no scheduling. `entt::organizer` derives access from parameter types ("the constness of a type also dictates its access mode") and builds a graph it does not run. Filters: `view<...>(entt::exclude<...>)` | verified |
| flecs ([docs](https://github.com/SanderMertens/flecs/tree/master/docs)) | Archetype storage: a tag moves the entity to another table. `CanToggle`: "toggling relies on setting a bitset", no move, but adds "a small amount of overhead to query evaluation, even for entities that did not toggle their component". Prefab instances override a component's value; nothing overrides a system. `immediate` systems may write the world directly and "are always single threaded". Observers run at the operation, or at the flush when deferred | verified; "no system override" is absence of evidence |
| Unity Entities 1.3 ([enableable components](https://docs.unity3d.com/Packages/com.unity.entities@1.3/manual/components-enableable-use.html)) | Tags "store no data and take up no space". On enable or disable "the target entity doesn't change its archetype, ECS doesn't move any data"; a disabled component "matches queries as if it doesn't have component T at all"; toggling is allowed from worker jobs. Advice: enableable for "states that you expect to change often and unpredictably", add and remove for "low-frequency state changes". Cost: a job with write access can make main-thread queries block. Order: `UpdateBefore`, `UpdateAfter`, `UpdateInGroup`; no per-entity system override | verified; that the bits are stored per chunk, and that a tag change is a structural change, were not on the pages read |
| Bevy ([0.14](https://bevy.org/news/bevy-0-14/), [0.15](https://bevy.org/news/bevy-0-15/), [0.16](https://bevy.org/news/bevy-0-16/)) | Table storage is the default, sparse-set storage is "optimized for component insertion and removal". `Disabled` hides an entity from every query that does not name it; it is a real component. Observers run at once, or at the command flush. No per-entity system override | verified |
| Unreal Mass ([Mass Entity](https://dev.epicgames.com/documentation/unreal-engine/overview-of-mass-entity-in-unreal-engine), [Mass Gameplay](https://dev.epicgames.com/documentation/unreal-engine/overview-of-mass-gameplay-in-unreal-engine)) | "A Tag is a trivial Fragment that contains no data"; a composition change moves the entity between archetypes and is batched in the command buffer. A signal is "similar to an event without a payload" and wakes an entity. Simulation LOD gives "a variable frequency update" and "groups all entities into chunks that have the same LOD" | verified |

What the five add up to:

- A tag is cheap only where storage is per component type (EnTT). Every archetype engine pays a move and added a bit beside the data for state that flips (Unity, flecs). The bit is checked on every sweep.
- Access declared by the constness of a signature is shipped (`entt::organizer`).
- No engine in the set overrides a system for some entities. All order whole systems, and the general system's query excludes.
- Unreal Mass moves entities to group them by rate. The space gives that grouping without a move (ruling 13).

## 2. Scenario matrix for the reactor definition

Checked against "a reactor is a step over a component tuple". Status as of the end of the session.

| # | Scenario | Answer | Status |
|---|---|---|---|
| 1 | Has the tuple, wants the reactor | tuple match per archetype | proposal |
| 2 | Has the tuple, this actor type never wants it | a fixed tag in the reactor's tuple (opt in) | proposal |
| 3 | Has the tuple, not right now (dead, stunned, in a cutscene) | sparse handle set, later a bit | ruling 12 |
| 4 | Lacks the tuple, wants the effect for a while (a buff) | data in the stock effects reactor; adding a component stays possible and costs scale | proposal |
| 5 | Instance without a handle | collection actor is the subject, the index is an argument | proposal |
| 6 | Repeated component in one actor (four wheels) | open: step per component or per actor | open |
| 7 | Derived actor class or component type | matches, as in 8.5 | proposal |
| 8 | Dynamically composed actor in pools | same match, the runner gathers | proposal, cost unknown |
| 9 | Same logic, other numbers | data | |
| 10 | More depth (wounds on top of vitals) | extra component, extra reactor, steps add up | proposal |
| 11 | One message handled differently, and 12: two independent modifiers (armour and shield) | the message is consumed: ordered steps take `Inbox<...>` | ruling 11 |
| 13 | A whole step replaced for some subjects | the general reactor's tuple excludes; no override | proposal |
| 14 | Engine reactor extended by game code | ordered steps over the same records | follows from 11 |
| 15 | The whole reactor at a lower rate, 16: per subject, 17: idle | ruling 13 | ruling 13 |
| 18 | Subject streamed out for minutes | one step with a large dt, or a closed form | open, probably outside W02.18 |
| 19 | Two reactors write one component | ordered by declared sets, per type; the game declares what the sets do not imply | proposal |
| 20 | A cycle between reactors | one direction takes a hop | point 5 |
| 21 | A step needs data of another actor | carried in the record | 4.5 |
| 22 | The subject is predicted on a client | the step must replay | W56.0 |

Rejected on the way: "the shared component type is its own reactor" (owner: food regenerating health needs two effectors on one component, the contract must be an interface, and single-component and multi-component reactors would be two machineries); "claim, the most specific tuple wins" (armour and shield are equally specific, so a valid actor would be rejected); a hand-written pending list in the component (double write, storage in every subject, boilerplate); a per-subject rate counter (every reactor visits every subject each step, while most subjects of an open world are far).

**The forest case (owner).** Metabolism over vitals and nutrition is a dense reactor at a slow rate. Eating is request and grant at the food source. A nest is a claim that grants one. Hunting, fleeing and flocking are ticks, not reactors: each animal writes its own target and reads positions nobody writes in that phase. Ambient temperature is a field and not a component on every tree; a tree that starts to burn becomes an actor. An instanced thing has no handle, so its collection is the subject and the patch size sets the parallelism. A rabbit and the player share the reactor and the contract (`target.send(&Vitals::damage, n)` works on both); the player's extra depth is extra components and steps.

## 3. Genre matrix

| Genre | What dominates | Best-known representation | Where the model collides |
|---|---|---|---|
| Fierce battles, RTS | 10k to 1M similar units, area damage, deaths in bulk, status flips, lockstep | dense pools per unit type, summed damage, a grid rebuilt per step | record volume (F6), status flips (F4), overkill (F9) |
| Slow simulators | deep state at low rate, reservations, global sums, time acceleration | rate tiers, a fraction of agents per step, a reservation manager | job state as a tag (F4), hot global subjects, many steps per frame |
| Factory | 1M static machines, neighbour transfers under contention, sleeping machines, strict determinism | dense arrays per type, belts merged into lines, active lists | machines are not actors (F5), group upkeep on build |
| Mobile | few cores, heat, memory, small counts | one thread, no fixed costs | cost of empty machinery (F7, dropped by the owner) |
| Tower defence | target picking, hits, auras | query, then damage events | overkill (F9), auras as data (F3) |
| Classic MMO | abilities, up to 100 buffs per unit, loot, trade, raids, persistence, 1 to 20 Hz | per-unit event queue, effects in order, database transactions | fairness (F1), effects in data (F3), sends across servers |
| Space | nested frames, grids of 100k functional blocks that split and merge, streaming | grid as one object with indexed blocks and per-grid networks | blocks as subjects (F5), promotion (F8), links to streamed-out subjects |
| Competitive FPS | 10 to 128 players, shot order by time, rewind, prediction, 64 to 128 Hz | near-serial simulation ordered by input time | fairness (F1), chains in one step (F2) |
| Story and role games | hundreds of deep NPCs, thousands of ambient ones, quests, global flags, cutscenes | simulation tiers, a one-threaded script VM | most logic lands in the world tail, promotion (F8) |
| Puzzle | tiny counts, exact rules, cascades, undo | a one-threaded rule loop until quiet | chains in one step (F2) |
| Fighting, sports | frame-exact trades by priority, paired animation, ball possession | 2 to 22 actors, rollback | priority order (F1), pair subjects are the main path |
| Voxel sandbox | block updates one hop per tick by design, random ticks | the chunk as the unit | none; blocks are F5 |
| Tech demos | millions of static instances, one timeline | no gameplay cost | static instances must pay nothing (F4) |

Findings:

- **F1, order by handle is unfair.** The lower handle always wins a tie. Answered by ruling 10 (a leading key from the game).
- **F2, chains must settle inside one step.** Shot, damage, death, weapon drop and kill credit are four hops; at one hop per step that is about 30 ms at 128 Hz. Micro-cycles inside the reactor stage are a requirement, and the cap must exceed normal chain length (point 5, open).
- **F3, effects defined in data.** Thousands of designer-made buffs cannot be reactor types or tags: one stock effects reactor with an ordered modifier list per subject (proposal).
- **F4, four things called "tag".** Fixed for the type (part of the archetype, free); flips often on many subjects (a bit beside the slot, opt in); rare among very many (sparse set); one of several states (a plain value). Ruling 12 builds the sparse set first.
- **F5, subjects without a handle.** Collection plus index must be first class: in the send address, in the sort key, and across a collection that splits (open).
- **F6, record volume.** A million sends per step want typed columns per method and one record for an area effect with a target list.
- **F7, overhead in small scenes.** Dropped: the owner does not optimise for scenes of 50 objects.
- **F8, promotion.** Required by the owner. Section 4.
- **F9, overkill.** Ten towers that pick in parallel from the same state all shoot the creep with one hit left; a serial engine avoids that by accident. A planner or a claim, or the game accepts it.

Fits without change: slow simulators, voxel sandboxes, classic MMO combat, tower defence.

## 4. Scale estimate for the target

Target (owner): an open-world MMO without instancing or layering, with persistent change and millions of geometry instances. Assumed for the estimate: one server node with 16 workers, 30 steps per second (33 ms), 300k active actors, one million sends per step. **Every number is an estimate.**

| Step | Cost per record |
|---|---|
| Write the record into the worker's buffer | 5 to 10 ns |
| Bucket by subject | 10 to 20 ns |
| Sort inside one inbox | negligible, inboxes are short |
| Apply: touch the subject, call the method | 50 to 100 ns, the cache miss dominates |

About 100 to 150 ms of processor time, 8 to 10 ms on 16 workers, a quarter to a third of the step. Bucketing by space first lets one worker apply a space's records in memory order, which removes most misses; sums can be applied as a column sweep. A hot subject is not a problem: 2,000 records on a world boss are about 0.2 ms. A per-subject rate counter would cost about a millisecond per reactor per step in skipping.

| World element | Representation |
|---|---|
| Vegetation, rocks, far wildlife | instances without identity: no subject, no cost |
| A tree with 80 % health, a picked bush | an actor after promotion; a sparse entry per index inside the collection only if measurement asks for it (ruling 17 withdrew the patched tier) |
| A burning tree, a hunted deer, a built house | actor |
| Players, NPCs near players | actors at full rate |
| NPCs and wildlife far from players | lower rate, or demoted to counts per cell |
| Combat, buffs, loot | sends, the stock effects reactor, a leading key by input time |
| Trade, auction | a transaction subject; its commit is the durability point |
| Persistent change | the patch and the promoted actor are the diff against the procedural base (8.4) |

Gaps, by size:

1. **The serial tail was a cliff.** One exclusive behaviour on 100k NPCs stops the node. Answered by ruling 9 (scopes). Weaker than the world tail in three ways: no global systems, no neighbours across the border, and a pointer taken around the scope is a data race. A coloured variant (a space plus its neighbours, in waves) was not pursued.
2. **Promotion** (required, not designed). Proposal of session 2: three tiers (ruling 17 keeps two, instance and actor); `(collection, index)` stays the address and a redirect in the collection flips at the barrier, so sends and persisted links survive; promotion in bulk runs through the creation path that returns a promise and has a budget (5,000 promotions with scene and physics registration are tens of milliseconds); the instance leaves its batch in the frame the actor's model appears (point 7).
3. **Large groups.** A group subject is an island; a siege where 5,000 players are connected by pair records goes serial unless colouring applies. Groups stay small, large ones are planners that send.
4. **Server nodes** (outside W02.18, must not be closed off). Sends cross a node boundary with plain arguments, global handles and a registered method id; a read across nodes needs a replica written between phases; a group over two nodes needs one home.

The space is the unit of scale (ruling 13). Owner, 2026-11-28: the space is always the streaming cell, it holds the partition, pools and clusters; one space per level is only the first implementation.

## 5. The send path as agreed

1. **Send.** `target.send(&T::method, args)` or `target.send(T::Message { ... })` (ruling 20) writes a record (subject, method, packed arguments, optional leading key, source handle, counter) into the worker's buffer.
2. **Bucket** by subject, by space first, at the start of the reactor stage.
3. **Sort** an inbox that does not commute by leading key, source handle, counter. A sum is not sorted.
4. **Apply.** A method with a body is called on the subject's component. It does not send, and it marks the subject in the component's touched set (ruling 25).
5. **Step.** Reactor steps run over their tuples in their order; a consumed message reaches them as `Inbox<...>`.
6. **Emit.** Sends made in 5 feed the next micro-cycle of the same stage, up to the cap (ruling 24).

Settled by ruling 20: a consumed message is a struct derived from `Message<Component>`, because a member function that is declared and never defined cannot be relied on.

## 6. Status after the rulings of 2026-11-29

Where an item above is listed as open or as a proposal, [actor system](../topics/actors-and-scene/actor-system.md) 4.5 now says:

| Item here | Ruling in 4.5 |
|---|---|
| Scenarios 1, 2, 7, 8, 13 (match by tuple, opt in by a fixed tag, no override) | working assumption, to be tested along the way; the storage form only changes how a handle resolves to the tuple |
| Scenario 4 and finding F3 (effects defined in data) | 16: no stock effects reactor, a worked example in the guide |
| Scenario 5 and finding F5 (subject without a handle) | 17: `Target` as a virtual identity, sends uniform, reads through `asActor()` |
| Scenario 6 (repeated component) | 18: one step per actor, `Each<T>`, one inbox per actor and message |
| Scenario 19 (two reactors write one component) | 15: writer before reader derived, anything else declared, a missing order is a hard stop |
| Scenario 20 and finding F2 (cycles, chains in one step) | 21 and 24: a reactor stage after every user-code stage; cap as a project setting; message flow checked as a DAG, feedback marks for intended cycles; a trace in development builds |
| Promotion tiers (section 4, gap 2) | 17: two forms only, the collection declares the recipe and optional handlers; a budget per stage is a default, not ruled |
| Large groups (section 4, gap 3) | 23: flow, exchange and joint step; only the joint step holds several actors |
| Message mark (section 5) | 20: a struct derived from `Message<Component>` |
| How a reader learns of a change | 25: a touched set per watched component, `wakeOn` |
| Component added at runtime | 14: created at once, published at the barrier |
| Spatial queries (SGL, section 1.1) | 22: snapshot of the stage start; the readback streams into the spatial scene system |
| What a tick reads of another actor (section 7) | 26: `ActorView` with identity, stage-start transforms, shared components as const, `send` |
| Scene model and its component | 27: the model names its origin by handle, no pointer; the entry is dropped at the barrier before the free |
| A battle inside one streaming cell | 28: the space bucket is kept in subject order and cut by record count between subjects |
| Whether barrier-published creations enter the spatial scene system | 29: the barrier is its write point for what user code did; the readback update stays for simulated bodies |
| How a send and a read cross a server node (section 8) | 30: a note on formats only (handle without node, records as plain data, replica with the view contract); the cluster layout is open |
| Degrading under load | 31: rates per space, then step rate per node, then time dilation per node as an opt-in |
| Stock accumulator (finding F3, section 5) | 32: an engine part, `accumulate` with sum, `Max`, `Min`, `MaxBy`, `MinBy`; no combine written by the game |
| Promotion budget (section 4, gap 2) | 33: at the barrier under a budget per stage with bursts; records wait in order; demotion not ruled |
| Questions of the builder check | 34: reactor queries see the publish state, direct reads see earlier reactors; a message to an instance is one stage late; the list of exceptions to "applied in the stage it arrives in" |
| Runtime flags (scenario matrix, state kinds) | 35: a flag set in a reactor step is published at the end of its micro-cycle; the name spatial scene system |

Not settled after ruling 35: the cluster layout (section 8), demotion, the owner's view of its own pending change, replay. The design is [reactor design](../topics/actors-and-scene/reactor-design.md).

## 7. The read-only view of another actor (2026-11-29, ruling 26)

Alternatives weighed for what a parallel tick may read of another actor:

| | Shape | For | Against |
|---|---|---|---|
| A (taken) | a view type: identity and structure, stage-start transforms from the spatial scene system, shared components as const, `send` | the read rule holds by construction; the cut is in the type; the list is what a ghost on another node has to carry | one type and a "shared" concept; no enumeration; a scripted mover is seen one stage late |
| B | the whole actor as const | no new type | private components and the local transform are read while the owner writes them: a data race |
| C | A with live transforms read from the actor | fresh values for actors that do not move themselves | races for self-movers; a mark and a second read path; queries and views can disagree |
| D | sends only | simplest; crosses a node unchanged | a hop per read; transforms dominate the reads |
| E | snapshot of shared and transform state | anything readable, consistent | excluded by ruling 2; memory; everything a step old |
| F | B plus a runtime guard in development builds | free reads | the check rejected with W02.6; release builds race silently |

How others solve the read of object B from code running for object A (desk check through search agents, 2026-11-29; "verified" means read in the primary page, "snippet" means a search excerpt only):

| Way | Who | Source and status |
|---|---|---|
| Declared access per component type; a writer of T never runs beside a reader of T | Bevy: "Two systems cannot be executed in parallel if both access the same component type where at least one of the accesses is mutable"; conflicting queries in one system panic at initialisation; `Query::get(entity)` gives the read-only item; `EntityRef` (whole entity, read-only) conflicts with any mutable access | verified ([Query](https://docs.rs/bevy_ecs/latest/bevy_ecs/system/struct.Query.html), [EntityRef](https://docs.rs/bevy_ecs/latest/bevy_ecs/world/struct.EntityRef.html)) |
| | Unity: `[ReadOnly]` on a native container, "The safety system throws an exception ... when you schedule the second job"; "Always declare `ComponentLookup` objects as read-only unless you want to write to the components you access", "random access might lead to race conditions" | verified ([native container](https://docs.unity3d.com/Manual/job-system-native-container.html), [looking up data](https://docs.unity3d.com/Packages/com.unity.entities@1.3/manual/systems-looking-up-data.html)); whether the checks run in builds: not read |
| | Unreal Mass: query requirements None, ReadOnly, ReadWrite feed a dependency graph of processors; `EntityView` "provides a safe and optimized way of accessing data of other Entities"; `Defer()` for changes | community ([MassSample](https://github.com/Megafunk/MassSample)); only the `EntityView` sentence is from Epic's overview page |
| | EnTT `organizer`: "The constness of a type also dictates its access mode (RO/RW)", "The actual scheduling of the tasks is the responsibility of the user" | verified ([wiki](https://github.com/skypjack/entt/wiki/Entity-Component-System)) |
| A copy made at a scheduled point | Unreal animation: the thread safe update function runs on a worker; Property Access provides "gameplay data to your animation graphs in a thread-safe way" at named call sites | verified ([animation blueprints](https://dev.epicgames.com/documentation/en-us/unreal-engine/graphing-in-animation-blueprints-in-unreal-engine)); the proxy copy itself: snippet |
| | Blender: "evaluation only ever runs against a copy" (original and evaluated datablocks, ordered by the dependency graph); geometry is shared until written | snippet |
| Writes queued, reads live | flecs: "the same entity is always processed by the same thread, until the next sync point"; nothing stated on reading another entity's component while its thread writes it | verified ([systems](https://www.flecs.dev/flecs/Systems.html)) |
| | CRYENGINE physics: `SetParams` with `bThreadSafe = 0` may be queued, reads are immediate | snippet |
| Convention | EnTT: "users are completely responsible for synchronization" | verified (wiki above) |
| | Cinema 4D: threaded code "must not modify the scene at all" | verified ([threading manual](https://developers.maxon.net/docs/Cinema4DCPPSDK/page_manual_cinemathreads.html)) |
| | OpenUSD: "multiple readers or a single writer", serialised by the client | verified ([threading model](https://openusd.org/dev/api/_usd__page__multi_threading.html)) |

Nothing usable was found on Weta FX (the Loki paper, ACM TOG 41(4) 2022, was not readable; nothing on Koru). Houdini's read-only and read-write attribute handles: snippet only.

Bearing: A is the first row, expressed through stages instead of a scheduler. A shared component has no writer while ticks run; a private one has its owner's tick as a writer in the same stage, which Bevy and Unity would refuse to run in parallel and A refuses at compile time. Where arbitrary reads are wanted the tools copy (the second row), which ruling 2 excluded. The content tools order evaluation by dependency edges, the "run after" edge of ruling 1.

## 8. Server nodes and overheated density: first ideas (2026-11-29)

Nothing here is ruled. The cluster layout is open; ruling 30 only fixes what the handle and record formats must not rule out. Superseded by rulings 50 to 53 (2026-11-30, 2026-12-01) where the ideas below speak of handles that change on a space move or of ids on the wire: a handle names a domain and survives moves (stale references self-heal through a uid-keyed map, no forwarder in the table), and uids never leave the process. The ideas below come from the properties of the design, not from a survey; a comparison with shipped architectures (zone servers, load-balanced cells with ghosts, server meshing, time dilation, mailbox actors, logic inside a database) was given from memory and is not verified.

**The owner's picture.** Where nothing happens, the whole world can be spread over few nodes, and spatial density keeps the nodes balanced: a wide region with few actors causes little stress, so one node takes more space at once; a dense region such as a large city needs more shards. Questions the owner raised:

1. Can several nodes support each other for one node boundary or one cell (a cooperative node for a single shard)?
2. Is a node's spatial boundary shrunk dynamically down to a minimum, and if density is too high even for the minimum shard, does that shard enter time dilation?
3. How are transitions between spatial shards handled?
4. Where nodes A and B share an edge AB, should a third node hold a zone C that overlaps the edge? This also touches hysteresis.

**The property that answers 1.** A tick only reads (views of ruling 26, queries, its own private state) and produces records. Only the reactor and physics write shared state. So ticks can run on any machine that holds a replica of the space, while the space keeps one writer.

**A ladder for a space that overheats** (answers 1 and 2):

1. Rates drop by relevance inside the space (ruling 13).
2. Borders move: a node gives spaces away until it owns few, a quiet node takes many. The unit is the space, the driver is load, with hysteresis.
3. One node, one space: the smallest spatial shard.
4. Cooperative nodes for that space. A helper holds a replica of the space and runs the ticks of a subject range (the cut of ruling 28, across machines). It ships its records to the home node, which alone runs reactor and physics. There is no spatial border inside the cell, so a crowd on one spot is no special case.
5. Time dilation for that space, once reactor and physics on the home node alone exceed the budget.

Two forms of step 4. Loose: the helper's records are applied one step late; it fits "no inner lockstep across nodes" (ruling 30, line 4). Tight: home and helpers exchange inside the step and act as one machine; that is an inner lockstep limited to one space and one rack, noted as possible only. Limits: physics does not split by subject range and stays on the home node; a replica of the whole space per helper costs bandwidth per stage in proportion to the actors in it; the subjects ticked on a helper react one step later than the others, which game code can observe.

**Transitions** (answers 3). The neighbour holds a replica in the border region already. A handoff promotes that replica to the authority at a barrier: private components and pending records are shipped, and the old node keeps a redirect for records in flight, as promotion does (ruling 17). Hysteresis: an actor moves only once it is a margin deep in the other space or has stayed for a time. Open: whether an actor that changes space keeps its handle behind a redirect, or the space bits name where it was created.

**A third node over an edge** (answers 4). Take the effect, not the overlap. Two authorities over one area break the single writer. A hot edge is removed instead: the spaces on both sides are reassigned to one node, which may be a third node C. General rule proposed: borders are drawn through quiet spaces and move away from crowds; overlap exists only as replicas. Reassignment needs the same load hysteresis as step 2, or two nodes trade a space back and forth.

**Limiting the network** (owner, on sends across nodes). What crosses is limited and aggregated before it is shipped: sums are combined per subject on the sending node; a budget per node pair and a drop or delay policy by relevance are not designed.

**Scopes.** A scope of ruling 9 is local to one authority; a joint step gathers its members on one node first. The owner is not fully content with "world means the node's world"; it is tied to the layout and stays open.

**Other server architectures** (desk check through a search agent, 2026-11-29; "verified" means read in the fetched page, "snippet" means a search excerpt only). A second pass on the same day read SpatialOS, BigWorld and Orleans in primary sources; only the classic zone server has none. The rows with their bearing are in the related work table of [actor system](../topics/actors-and-scene/actor-system.md) 4.5.

| Architecture | What was found | Status |
|---|---|---|
| EVE Online, time dilation | Dilation is the response to overload: "it hit our limit of running the simulation at 10% of normal time". It is "a node-level thing, which causes solar systems potentially far away from the fight to be effected"; another post calls it "localized, often applying to just the problematic system" | verified ([how's that going](https://www.eveonline.com/article/time-dilation-hows-that-going/), [M-OEE8](https://www.eveonline.com/news/view/eve-onlines-growing-new-great-war-the-battle-of-m-oee8)); bears on ruling 31, which also takes the node as the unit |
| Star Citizen, server meshing | "Only one server node will be in control (has authority)", the others "will only see a client view"; an entity "will be able to travel across multiple server nodes"; a dynamic mesh "will constantly re-evaluate how best to distribute the simulation", no mechanism given; a crashed node is recovered from persistence | verified in a wiki copy of [Comm-Link 18397](https://star-citizen.wiki/Comm-Link:18397/en), not on the vendor site |
| SpacetimeDB | One reducer call is one transaction; clients receive updates in commit order and an initial snapshot "taken between two transactions"; a single database, so no node boundary | verified ([subscription semantics](https://spacetimedb.com/docs/clients/subscriptions/semantics/)); durability not read |
| SpatialOS | "Only one worker at any one time can have write access to a component ... the single writer principle"; authority changes on load balancing or when "the entity moves into another worker's authority region"; three authority states, `AuthorityLossImminent` deprecated in SDK 14.7; "Interest is read access"; a command is answered by "whichever worker has write access"; in an overlap region "it's valid for either server-worker instance to have write access authority" | verified in archive copies of 2021 (docs.improbable.io reference 13.6: understanding-access, commands; documentation.improbable.io: load-balancing, handing-over-write-access-authority); order between commands and events: not found |
| BigWorld | "It typically allocates one large cell to each CellApp"; "Cell boundaries are moved in order to adjust the proportion of the server load"; "A ghost is a copy of an entity from a nearby cell", created within the ghost distance of a border; "Each ghost knows its real cell, so that it can forward messages to its real version"; offload checked about once a second, "the boundary is artificially increased (by about 10 metres) to avoid hysteresis"; offloading "can cause some messages to be delivered slightly out-of-order"; "two thousand entities in a small area (a few hundred metres square) is handled well" | verified in a repository mirror of the vendor's PDFs (Server Overview and Server Programming Guide 1.9.1, 2008; Server Whitepaper 14.4.1); the tessellation scheme is "beyond the scope" of the overview, no split limit stated |
| Orleans | "the activation executes one turn at a time"; `[Reentrant]` lets requests interleave, still on one thread; delivery "at-most-once by default"; grains "always exist, virtually"; transactions opt-in, "distributed and decentralized", "serializable isolation" | verified (learn.microsoft.com: request-scheduling, messaging-delivery-guarantees, overview, transactions); order between two grains and a read of another grain's state other than by a call: not found; the papers were not read |
| Classic zone servers | static and instanced zones | not found beyond a wiki |

What the verified rows support: a single authority per entity with read-only copies elsewhere (Star Citizen) is the shape of ruling 30, lines 5 and 8; dilation instead of dropped work, at node level, is the shape of ruling 31. BigWorld adds the closest match to the transition idea above: a ghost in the border region, real and ghost swapping roles at the offload, a margin against flapping, borders that move with load. It accepts messages out of order at the offload, which the redirect here must not. Not supported by anything read: cooperative nodes for one cell (the overlap region of SpatialOS has two possible authorities but still one writer per component), and a rebalancing mechanism in any detail.

## Graph-driven shortcuts (owner ideas, 2026-11-30)

Owner ideas, NOT designed and NOT ruled. Related: rulings 24 (micro-cycles, flow DAG), 25 (build pass into flat tables), 32 (accumulators), 38 (touched marks).

1. **Observation.** Reactors amount to the systems of a classical ECS with implicit structural support plus an actor messaging model.
2. **Fold on send.** Setters, tags and emits are the only tracked outputs and the reactor graph is known at build time. An accumulator field that no reactor watches (no `wakeOn`, no inbox reads it) can be folded at send time instead of buffered (stock accumulators only).
3. **Chain fusion.** Where the graph shows a reactor's output consumed along a single unbranched, uninterrupted deterministic path, the chain of N reactors could process one record end to end in one dispatch instead of one micro-cycle per hop. This needs weighting of operation cost against cache locality: break the chain early when a reactor pulls in heavy processing, follow through when inlined operations are cheap.
4. **Composition.** Registration is dynamic, so fusion needs metaprogramming and/or a separate compilation unit that composes the streamlined reactor, so the compiler can inline across reactors and fuse operations (multiply in reactor L plus add in L+1 becomes an FMA).

Open questions: interaction with the cap and trace of ruling 24; determinism (same result as unfused); when a fused chain must split (a new watcher is registered).
