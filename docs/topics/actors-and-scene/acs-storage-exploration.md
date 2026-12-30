# ACS Pool and Storage: a Handle and a Space for Every Actor (Exploration, W02.20)

**Status**: exploration, 2026-11-30, autonomous run; chunk split rewritten 2026-12-01 for owner rulings 44 to 54; ruling 55 added 2026-12-02. W02.20.1 to .3 are built on `refactor/acs-identity-core`. Rulings 44 to 55 are owner-ruled (actor system 4.5 holds the text that counts); the my-call marks are the builder's choices. Review, validation and the numbers of the handle-order benchmark are folded in.
**Built**: what is on `master` is described for use on the [Actors](../../systems/actors/index.md) system page.

**Origin**: work entry W02.20 in [concurrency, fibers, task graph](../concurrency-fibers/work.md). Ruling 42 of [actor system](actor-system.md) 4.5 gives every actor an `acs::Handle`, pooled ones too, and takes the guid out of runtime addressing. This page says what the pool and storage code does today, compares four ways to get there and recommends one.

**Fact base**: four reports of 2026-11-30 (code facts of the pool and the archetype side, a guid census, a handle-order microbenchmark, desk research on other engines). File and line references are from those reports; paths are relative to `src/Engine.ACS` unless named. Two facts were checked again in the code for this page: a pool page's move constructor only hands over its memory pointer (`Storage.hpp:89-93`), and `Registry::resolveComponent(Handle, ptrdiff_t, type_id)` returns `nullptr` for an actor without an archetype (`Registry.cpp:448-474`).

## 1. What exists

**Pools.** `Pool<Key, Pooled, InvalidKey>` is a process-wide static singleton per template instance, wrapping one `hybrid_storage` (`Pool.hpp:11-13, 68-122`). The registry keeps one pool per component type (`_pools`) and one per actor type (`_actorPools`), as heap-allocated wrappers in a `DenseMap<type_id, ...>` (`Registry.hpp:75, 105, 175, 191`). The pool key is the guid: `Pool<ActorGuid, T>` and `Pool<ComponentGuid, T>` (`Registry.hpp:51, 59`).

**`hybrid_storage`.** A `Vector` of pages plus an `std::unordered_set` from key to page and value index (`Storage.hpp:1365, 2259, 2305`). A page is one 32,786-byte block, values then keys (`Storage.hpp:77-78, 1223-1240`). Insert scans pages from the back for room, else appends a page (`Storage.hpp:2337-2352`). Erase destroys in place and leaves a hole; nothing is moved or swapped (`Storage.hpp:2127-2153`). Values never move, also when the page vector grows, because a page move only hands over `_mem` (`Storage.hpp:89-93`, checked). Pages are never given back: `consolidate()` is a stub (`Pool.hpp:43-50`).

**Archetype side.** A `Handle` is 64 bits: 12 space, 20 generation, 32 index (`Handle/Handle.hpp:21-25`). Each space has one `HandleTable` shared by all its cluster regions (`Registry.hpp:246-252`, `Registry.cpp:253`). A `ClusterRegion` exists per (space, class); chunks of 16 KiB, slot layout `[component block][actor]` (`ClusterRegion.hpp:13-20, 41`). `resolveComponent` validates an actor-relative byte offset against the class's offset table (`Registry.cpp:448-474`).

**Callers.** Outside `Engine.ACS` the pool APIs are barely touched: one editor call (`SpawnLightActor.cpp:91`, `getOrCreateActorPool<Actor>()->get(guid)` for undo) and tests. Everything else reaches the pool through `Actor`, `ActorInitializer` and the serialisation schemes. Runtime addressing by guid is about 12 sites: 11 in the ACS and the editor undo. Persistent identity (save, load, duplicate check, display) is about 10 sites; constructor plumbing of `ComponentGuid` and `CachedActorPointer` is 25 to 36 files and mechanical (the guid census counts about 25, the code facts 36; not reconciled).

**Pooled versus archetype actor today.**

| Capability | Pooled (`_archetype == nullptr`) | Archetype |
|---|---|---|
| Spawn | `CreateActor<T>()` or meta class into the type pool (`Registry.cpp:48`) | `SpawnActor(s)` into the level's space (`Actor.cpp:365-385`) |
| Destroy | immediate pool erase; component release deferred to housekeeping (`Registry.cpp:131-134`, `Housekeeping.cpp:21-59`) | `retire` the slot, reclaim at housekeeping (`Registry.cpp:420-428`) |
| Add or remove component | yes, per-type pools | no, sealed (`Actor.cpp:112-117`) |
| `forEachSpan` | not visible | yes, per chunk (`Registry.cpp:259-307`) |
| Handle, `ActorRef`, `ComponentRef` | none (`ActorRef::of` gives nothing) | yes |
| Space | none; `Level::addActor` skips the move (`Level.cpp:94-96`) | per level, `moveActor` on mount |
| Relocation | never moves | compaction and space moves; pointer valid between housekeeps |
| Lookup by guid | O(1) through the pool's hash set | linear scan of every slot (`Registry.cpp:145-163`) |

## 2. How a pooled actor gets a handle and a space

**Note 2026-12-01.** Sections 2, 7 and 8 describe the code and the first draft. Rulings 50 to 52 replace two things in them: a handle no longer changes at mount, unmount or a cell change (its domain is fixed at creation), and the generation gives way to a uid compare. Also replaced (owner, 2026-11-30 and 2026-12-01): loads create in their final domain only if nothing else can see the actors before the load unit is accepted, else they stage as volatile (amended 2026-12-25); a live actor that changes domain keeps its key, and stale refs self-heal through the uid-keyed move map of ruling 51; a domain is never freed with live actors (that is a bug, reported, asserted in debug, then force-destroyed), so a space release does not walk and destroy as below; serials replace the ordinal (52); `CachedActorPointer` is decommissioned (49). Section 11 and the build chunks hold the current form.

The `HandleTable` entry stores a raw address, a generation and two state bits; it is not bound to a cluster region. So the cheapest form is: a pooled actor takes an entry in its space's table, and the entry's address is the actor's value inside the pool page.

- **Entry.** `acquire` pops the last freed index (LIFO) or takes the next fresh one (`HandleTable.cpp:55-76`). `release` bumps the generation and frees the index (`:90-98`). `rebind` rewrites only the address (`:83-88`).
- **Which space.** Pooled `createActor` takes no space today. It gets one. A load creates into the detached space 0 as a staging space, and `Level::addActor` moves the actor into the level's space like an archetype actor (my call 4; the staging question is resolved by ruling 54). Detached handles never resolve (`ActorRef.hpp:44-92`), which is right for an actor not yet published. Consequence: the handle taken in space 0 dies at the move, so no `ActorRef` or `Target` may escape the loader before `addActor` (component init and staged records included). The failure path matters too: `addActor` runs only if the whole level passed, so a failed hydrate must destroy the staged pooled actors, release their space-0 handles and remove their guid-table entries (done-when of W02.20.1 and .2).
- **Destroy.** Pool erase as today, plus `release` of the handle at the same point where an archetype actor's handle is released (immediately; the slot of an archetype actor waits for reclaim, a pool value does not need to).
- **Move between spaces.** For an archetype actor `moveActor` allocates a slot and a new handle in the target space and retires the old one (`Registry.cpp:400-418`). For a pooled actor the value stays where it is; only the handle changes: acquire in the target table, release in the old. Either way the handle changes at mount and unmount; W02.20.1 keeps exactly that. Whether an actor that changes space while live (a mobile actor crossing a streaming cell) gets a new handle or a redirect is not decided here: it stays open next to ruling 30 and goes to the owner (section 12, question 1).
- **Pool growth.** It does not move values (`Storage.hpp:89-93`), so no rebind is needed. A future `consolidate()` that moves values must `rebind` each moved handle at the barrier, like `debugMoveChunk` does (`ClusterRegion.cpp:147-168`).
- **Release of a space.** A space is meant to be freed as a whole (8.4). Pooled actors do not live in space memory, so `releaseSpace` walks the space's handle table and destroys every pooled actor it finds (my call 5). Their memory goes back to the pools, not to the space. `Level` also holds the actors it added; my call 5 says who destroys first, so there is no double destroy.

## 3. Handle index order versus memory order

Ruling 28 says a space's bucket is kept "in subject order (handle order, the memory order inside the space)". The code does not make these equal, and the benchmark says it does not need to.

**In code** (report r1). Handle index order equals slot order only for a fresh space with one class and no destroy. It breaks under:

1. destroy and reuse: indices come back LIFO, slots are taken lowest-free-bit first, and a retired slot is skipped until reclaim;
2. several classes in one space: one table, so indices interleave across regions whose memory is separate;
3. `moveActor`: a new index in the target table, a lowest free slot in the target region;
4. compaction: `rebind` keeps index and generation while the slot changes;
5. several chunks: chunk order is creation order, not address order.

Pooled actors add a sixth: their values sit in per-type pages with no relation to any space.

**Measured** (report r3; AMD Ryzen 9 5900X, clang-cl 22.1.3 `-O2`; **standalone microbenchmark with a flat 16-byte table, no paging and not the real `HandleTable`; not an engine RelWithDebInfo or Profiling build; machine not idle, cells noisy by about ±30 %, so differences under about 10 ns are not resolvable**). A walk that resolves a handle and writes 16 bytes into the slot, in handle order, over a fully random mapping against an identity mapping. Cells are from the r3 table; the N ≤ 10k row is from r3 `out.csv`.

| Working set | identity | random mapping | sorted by resolved address (sort share) |
|---|---|---|---|
| N ≤ 10k, any slot size (`out.csv`) | 2-5 ns | 2-5 ns | in `out.csv` |
| N = 100k, slot 128 B, all subjects | 1.9 ns | 2.1 ns | 46 ns (43) |
| N = 1M, slot 512 B, all subjects | 6.9 ns | 12.5 ns | 57 ns (50) |
| N = 4M, slot 512 B, all subjects | 7.6 ns | 24.8 ns | 66 ns (58) |
| N = 4M, slot 128 B, all subjects | 11.5 ns | 12.9 ns | 64 ns (57) |

- **Penalty of a random mapping.** Cache-resident sets show no difference. At N ≥ 1M with slots ≥ 128 B it is about +5 to 17 ns per subject: +17 ns at 4M and 512 B (arena, 7.6 to 24.8), +14 ns at 4M and 128 B (16 KiB chunks, 8.0 to 22.4). That is the target scale (ruling 13), so the penalty is real there, and it is not small compared with the 7.6 ns identity walk. It is arena and chunked alike.
- **Partial churn is not near identity at scale.** At 4M and 512 B, 30 % of entries permuted gives 23.5 ns against 7.6 (arena), and 10 % gives 17.2 against 7.9 (16 KiB chunks). It sits between identity and random.
- **Sparse subjects.** With 1 % of subjects visited, identity is scattered too (`out.csv`), so order hardly matters.
- **Sorting by resolved address does not pay.** The sort share alone is 33 to 63 ns per record in the table, above the whole unsorted random walk. In total it is 2.3 times slower at 4M and 512 B with 10 % of subjects (73 against 31.6 ns), 2.7 times at 100 % (66 against 24.8), about 5 times at 4M and 128 B (64 against 12.9), about 20 times at 100k and 128 B (46 against 2.1).
- **The sort itself** (`std::sort` of random u64 keys, ns per record): 4 at 100 keys, 8 at 1k, **32 at 10k, 42 at 100k, 50 at 1M, 56 at 4M**. This contradicts the estimate in ruling 28 (10 to 20 ns per record for the bucket sort) for buckets from 10k records up. Sorting `(space, handle index)` keys that arrive nearly ordered may be cheaper than random keys, and a radix pass may beat `std::sort`; r3 does not cover either, so the estimate is doubtful, not confirmed. The benchmark below settles it.

**Cost to make index order equal memory order.** Four ways; none is adopted:

- Allocate slots in index order: impossible with one table per space over several regions, unless every region gets its own index range, which splits the one table per space.
- Re-issue handles after compaction in slot order: every held handle and every `Target` in flight breaks; that is what handles exist to avoid.
- Sort records by resolved address instead of by handle: measured above, 2.3 times or more slower.
- **Place slots in handle-index order during compaction** (memory moves, handles stay): compaction already moves slots, so it could order them per region. Not considered in r1 to r4 and not costed; it is an option for the benchmark below. It does not help across regions (one index range, several regions) or pooled actors.

**Conclusion.** Handle order stays the deterministic order of the bucket, the same on every node (ruling 30). Ruling 28 stays as written; it is **not** reworded here, because it used memory order as a reason twice (the slot-aligned cut, and rejecting stealing because it "loses the memory order"), and that premise does not hold in code. What the page records: the facts above; no storage keeps index order equal to slot order today; sorting by address does not pay; the locality of the handle-order walk costs up to about +17 ns per subject at N ≥ 1M; and whether to keep, relax or re-rule the slot-aligned cut stays open until the benchmark (owner question 3).

**`HandleOrderWalk` benchmark** (W02.20.8): in `Performance.Test`, using the real paged `HandleTable` and `ClusterRegion`, churn histories built by create, destroy, move and compaction, and a pooled population (this also measures the gather of design A, section 5); bucket walk plus apply in handle order against identity; sort of `(space, index)` keys at engine bucket sizes; the option "slots in handle-index order during compaction"; on a RelWithDebInfo or Profiling build, never Debug. It confirms r3 inside the engine and adds the table's paging.

## 4. The old pool: stay, replace or wrap

The container replacement bar: a working container is replaced only for a clear win in the common case, and maintenance counts.

- **What works.** Stable addresses for life, O(1) insert and erase, no moves, so no relocation and no epoch refresh for pooled values. Exactly what a dynamically composed actor and its components need, because their pointers are held raw (`CachedActorPointer`, the component set).
- **What is weak.** A process-wide static singleton per type (tests share it; two registries share it); memory not per space; pages never returned; the guid hash set is a second index once the handle table exists (design A then keeps two guid indexes per pooled actor, see ruling 44); holes are never compacted.
- **Common case.** The common pooled case today is a small number of editor- or game-spawned dynamic actors. The hot mass path is the archetype cluster. Nothing measured says pooled storage is slow.

None of the weaknesses blocks ruling 42. The win from replacing the pool is unmeasured, the cost is high (section 5, design B). So the pool stays, and the handle table is put in front of it (design A). The guid key stays internal to the pool until a cleanup chunk shows it is worth removing (my call 3).

## 5. Four designs compared

- **A. Keep the pools, add a handle.** A pooled actor takes an entry in its space's table pointing at its pool value. Components stay in per-type pools. Guid-to-handle table in the registry.
- **B. Pools removed, everything in cluster storage.** Pooled actors become "dynamic" cluster regions per (space, class) with an actor-only slot; components go into per-(space, type) component regions; compaction moves all of them.
- **C. Hybrid.** Actor objects of pooled actors move into cluster regions (actor-only slot), components stay in per-type pools; both behind the one handle table.
- **D. A, then re-key the pools by handle.** As A, then the pool's guid hash set is replaced by a paged array indexed by handle index per space, so a pool lookup is direct and pool memory can be split per space.

| Row | A | B | C | D |
|---|---|---|---|---|
| Handle and space | entry → pool value; space in table only | entry → cluster slot; space owns memory | entry → cluster slot; components outside the space | as A; pool memory per space |
| `resolveComponent` | one branch: no archetype → gather through the component list | per-shape offset table for dynamic regions, rebuilt on every add or remove | gather through the component list | as A |
| Index = memory order | no | no | no | no |
| Guid indexes per pooled actor | two (registry map, pool set; invariant: equal keys) | one (registry map) | two | one (registry map) |
| Relocation | pooled never move; de-optimise rebinds once | everything moves; every raw pointer to a pooled component needs an epoch refresh | actor moves, components do not; `CachedActorPointer` needs refresh | as A |
| Load path | unchanged, plus guid table insert | creation path rewritten | actor creation rewritten | as A |
| Promotion support | create actor plus redirect; storage gives nothing new | same | same | same |
| Code to write (estimate; basis: files touched, A about 6 to 10 files in `Engine.ACS` and `Level`, B adds the creation path, regions and about 25 component files, C the actor creation path) | 500-900 lines | 3000-5000 lines plus about 25 component files | 1500-2500 lines | A plus 600-1000 lines |
| Maintenance | two storages, as today | one storage, but dynamic shapes add a layout per composition | two storages and a split actor | two storages, the pool simpler |
| Risk | low; no pointer model change | high; breaks pointer stability of dynamic actors | medium; split ownership, epoch refresh in component code | low after A |

All code estimates are estimates, with no check beyond the file counts. The resolve cost of A for a pooled component (a gather, about one miss per tuple member) is an **assumption of actor system 4.5, unmeasured**, and the main unmeasured cost of A; the `HandleOrderWalk` benchmark with a pooled population settles it, on an optimized build. B's iteration gain for dynamic actors would need a span benchmark over dynamic regions against per-type pools, which W02.17's benchmark matrix already covers in its "de-optimize into pools" column.

```hg-diagram
flowchart LR
  T[Target or ActorRef: handle] --> E[HandleTable entry of the space]
  E -->|sealed| S[cluster slot: actor plus component block]
  E -->|pooled| P[pool value of the actor type]
  S --> O[component by offset table]
  P --> G[component by gather through the component list]
```

## 6. Recommendation

**Design A now, D only if measured (a first step toward the rework the owner asked for, see ruling 44).** It gives ruling 42 everything it asks for (a handle per actor, a space per actor, a guid-to-handle table) at the smallest change, keeps the reactor plan's one plug point, and changes no pointer model.

Rejected:

- **B**: the largest change, and it removes the one property dynamic actors rely on (stable addresses), for an iteration gain nobody measured. If W02.17's benchmark shows that shape clusters for dynamic compositions pay, that is shape promotion (8.1), a separate path that still lands on handles, not a reason to delete the pools.
- **C**: half of B's cost for none of B's iteration gain, since components stay in pools; and it moves the actor object away from stable addresses for nothing.
- **D now**: the pool's guid index works and costs one hash per insert or erase, not per resolve. Kept as the later step. Its triggers are named in ruling 44 (a spawn-heavy profile showing pool hash cost in W02.17's matrix, a second registry in one process, a space leaving for another node).

## 7. Promotion from instances (reactor design step 10)

Promotion turns a collection index into an actor (rulings 17, 33). What storage must give:

- **Redirect.** The collection holds index → handle. That table belongs to the collection, not to ACS storage. Storage only needs batch creation into a space (`createActors` exists for archetypes; design A adds a space to pooled creation). A promoted instance is a sealed archetype in the common case, since the recipe is a shape; promotion into a pooled actor, if a recipe ever needs it, works by the same redirect and the same batch creation, and is not designed here.
- **Waiting records.** They wait per `Target` (collection plus index) in the reactor's buffers, not in storage. A reserved handle (as Bevy's `SceneEntityMapper` or flecs `make_alive` allow) is not needed: records keep the instance form until the promotion has run, and the redirect is set at the barrier (my call 7).
- **Demotion.** Not ruled (ruling 33). Storage side, when it comes: destroy the actor, release its handle, remove the redirect. A `Target` held in actor form then names a dead handle and its records drop and count, unless a back-link from the handle to (collection, index) is kept. Open.
- **De-optimising** (8.1: a sealed actor that gains a component) is the one storage move that must keep the handle. With A: the actor object and its components move from the cluster slot into the pools by move constructor, the handle is `rebind`ed to the pool value, and the slot is retired. Index and generation stay, so pending records survive, as the working assumptions of 4.5 require.

## 8. Relocation

- **Components move by move constructor** (8.2, decided; PR #271 and #279 as cited in actor system 8.2, not rechecked here); only the actor object is byte-copied with its label re-seated. A byte path per type waits for the hot-spot measurement of issue #283 (open, actor system 8.2) on an optimized build; nothing here changes that.
- **Pooled values never move** under A. Relocation stays a cluster-side event: compaction, space moves, de-optimise.
- **Handle rebind.** Compaction and de-optimise keep index and generation; a space move at mount changes the handle today; for a live actor changing space see owner question 1.
- **Ruling 27** (models name their origin by handle) works as written under A: a scene model resolves its pooled origin through the same table, and the pool value does not move, so the pointer it resolves is stable longer than the rule requires.
- **`ComponentRef`** today is (actor handle, byte offset from the actor). For a pooled actor that offset means nothing: components live in other pages. After de-optimise an old offset points into freed slot memory and is only caught by the offset-table check because the actor has no archetype any more. Ruling 45 makes its identity (actor handle, exact component type, ordinal), with the byte offset kept as a cache for sealed actors, and states how the ordinal stays stable on pooled actors.
- **`CachedActorPointer`** (guid plus cached pointer, in every component) does not survive relocation. Its guid is never read back (report r2). The proposal is the owner's handle plus cached pointer, refreshed by epoch like `ActorRef`; it is an owner question (12, question 4) because the type has a Team statement in 8.2 and a changing handle would stale every component.

## 9. Load path and serialisation

**What must keep working.** `Level::hydrate` → `getActorScheme` → the R12 duplicate check (`registry.contains(guid)`, `Level.Structured.cpp:77-89, 102-113`) → `deserialize` → staged `VolatileActor` → `addActor` only if the whole level passed (`:120-137`). Pooled schemes call `createActor<T>(guid)` (`ActorScheme.hpp:118`); archetype schemes call `CreateActor(class, SerializedActor)` and the hydrate overwrites `_guid` (`Actor.cpp:290-297`).

**Guid-to-handle table** (my call 2). One `DenseMap<ActorGuid, Handle>` per registry, for both actor kinds. An entry is written when the guid is final (after hydrate) and updated on a space move. It replaces the linear scan of `contains(ActorGuid)`, serves R12, the editor undo (`SpawnLightActor`, which moves to `ActorRef` like `SpawnGeometryActor`, my call 6) and later network identity. Component guids get no table: no runtime path needs them once pools are reached through the actor; the R12 component check keeps its load-local `seenComponents` plus the pooled index while it exists.

**Handles in saved data.** The structured form holds guids only (actor and component guids, the parent as an index into the component sequence, `ActorScheme.hpp:97-109`). The binary layout dump does not: `LayoutFixup { u32 slot; u32 field; Handle handle; s64 componentOffset; }` (`ArchetypeLayout.inl.hpp:79-84`) is filled from live refs (`:407-409`) and restored verbatim (`:543-548`). The code says so itself: such refs "only survive a load within the same registry session and build config" (`:440-444`). This contradicts [serialisation design](../serialization-and-reflection/serialization-design.md) L5: the file holds guids and a resolve pass after the copy makes handles. A handle has no meaning across sessions (space ids come from `acquireSpace`, index and generation from the live table). Ruling 46 closes it: fixups name the target by `ActorGuid`, resolved through the guid table after the whole load exists; how a fixup names the component is the layout serializer's format, not decided here. Until then a layout dump is valid in the session that wrote it and a load from another session is refused or gives empty refs; never refused for a different build config, which L8 allows. Layout streams are also a save format (ruling 47).

## 10. What changes for the reactor plan

- **`resolveComponent` takes the component key** (Task 11 of the reactor plan, `docs/superpowers/plans/2026-11-30-reactors-core.md` in the reactors worktree). It stays the one place, but its input is the 16-byte component key of ruling 52: actor uid64, owner domain plus slot, serial32. It loads the slot, compares the uid, then finds the serial in the owner's component list: a sealed actor tries the archetype offset first as a cache and checks the serial there, a pooled actor gathers through its list. A miss (uid mismatch or free slot) looks up the uid in the move map (ruling 51) and self-heals, or fails. The tag-plus-ordinal signature of Task 11 changes, so the plan needs that edit before a build. The `(Handle, ptrdiff_t, type_id)` overload goes; the offset lives on only as the cache inside a cached `ComponentRef`. `targetOf(actor)` returns a real key for a pooled actor.
- **Records carry the bare 16-byte key** (ruling 52), as do wake lists, due lists and link lists. It fits ruling 42's 16-byte `Target`. The microloop resolves a target once per sequence and keeps the live pointer on the stack until the next sequence; a record holds no cache. Only member-stored references (`ActorRef`, `ComponentRef`) carry a cached pointer and epoch.
- **Handle order** (Task 6 and Task 10 of the reactor plan; rulings 28, 48). Taken for now: buckets sort by location (domain, slot, ...) as planned. Location order is not memory order in code (section 3), so the stage plan must not count on locality from it. `HandleOrderWalk` (W02.20.8) on an optimized build is the gate before ruling 28's slot-aligned cut or the locality claim is re-ruled. The false-sharing risk at cut edges is small (two cut edges per chunk) only if slots are cache-line aligned; otherwise any two subjects in different chunks can be slot neighbours.
- **Step 10 of the design (promotion)** needs from W02.20 a domain for pooled creation (W02.20.2), the guid table (W02.20.5) and identity kept across de-optimise and promote (W02.20.7); the redirect lives in the collection (section 7). Serials remove the ordinal-gap problem the first draft had: a serial is given once per actor and never reused, so a promoted or de-optimised actor keeps every serial, gaps left by removed components need no renumbering, and resolve goes by serial with the byte offset only a cache.

## 11. Decisions

All rulings 44 to 55 are owner-ruled; actor system 4.5 holds the text that counts. 44 to 46 were proposed here and confirmed by the owner on 2026-11-30. 47 to 49 answer owner questions 2 to 4, 50 and 51 answer question 1, and 52 and 53 (2026-12-01) replace the ordinal of ruling 45 and the generation in the handle. The texts of 44 to 46 below keep their review form; a note marks where ruling 52 supersedes them.

### Ruling 44 (owner-ruled 2026-11-30): pooled actors get a handle table entry in front of their pools, as the first step · OWNER

- **What**: every pooled actor takes an entry in its space's handle table whose address is the actor's value in its type pool. Components stay in per-type pools. Pooled creation takes a space (visible in the public creation API; shown here so the owner sees it).
- **First step, not the end state.** Ruling 13 says the space holds "the partition, pools and clusters", and the owner wants a fundamental rework of the pool code. Design A reworks nothing inside the pool: pool memory stays process-wide and static per type, not per space. The later step is design D, pools per space and keyed by handle index (chunk D below). It waits on a measured reason, and three known triggers count as one: a profile in which the pool's guid hash insert and erase are a visible share of a spawn-heavy frame in W02.17's benchmark matrix (the share is the owner's to name); a second registry in one process (the static singleton is shared); a space leaving for another node (its pooled actors would have to move with it). These are known debt of A.
- **Alternatives**: B (pools removed, dynamic cluster regions), C (actor in cluster, components in pools), D (A plus pools keyed by handle, memory per space).
- **Pros and cons**: A is the smallest change, keeps stable pointers and the one plug point; it keeps two storages and the pool's static singleton. B unifies storage but breaks pointer stability for dynamic actors and is about 5 times the code (estimate: 3000-5000 against 500-900 lines, see section 5). C splits ownership for no iteration gain. D is cleaner but has no measured win.
- **Recommendation**: A now; D when one of the triggers shows.
- **Why**: ruling 42 needs a handle and a space, not new storage; the replacement bar asks for a measured common-case win, and none exists.
- **Cost**: 500-900 lines (estimate, section 5); one table entry per pooled actor; **two guid indexes per pooled actor** (the registry's `DenseMap<ActorGuid, Handle>` and the pool's own guid set; invariant: pool key equals map key, both written by the registry's create, destroy and move paths and nowhere else); pool memory stays outside space memory, so a space release walks its table.

### Ruling 45 (owner-ruled 2026-11-30; ordinal superseded by ruling 52): `ComponentRef` names actor, type and ordinal · OWNER

- **Superseded in part by ruling 52.** The ordinal becomes a 32-bit serial per actor, stored in the component and never reused, so the stability precondition below holds by construction and a stale ref can never hit a new component.
- **What**: a `ComponentRef`'s identity is (actor handle, exact component type, ordinal), the same address a record uses (rulings 18, 42). "Type" is the exact type id; derived types are not matched. The byte offset stays as a cache for sealed actors.
- **Precondition, ordinal stability.** The ordinal is the n-th component of that exact type in a fixed order: entry order for a sealed actor, and for a pooled actor a number given at add time and never reused while the actor lives. The pooled component list may reorder or compact on erase, so the ordinal is stored with the entry, not derived from its position; removing one component leaves the other ordinals unchanged, and a removed ordinal resolves to empty. De-optimise keeps ordinal n for the old entry n and starts the counter after the last. W02.20.3 must build this; if it cannot, the ruling is blocked. L5 of the serialisation design ("the component offset is range-checked") needs an amendment; the fixup format itself belongs to the layout serializer (ruling 46).
- **Alternatives**: keep (handle, offset) and refuse refs to pooled components; a handle per component.
- **Pros and cons**: the first leaves pooled components without a ref and breaks refs on de-optimise. A handle per component spends table entries and contradicts "a component is not a `Target`". The proposed form grows the ref by a type id (about 8 bytes, estimate; the type id width was not checked) and costs a gather on pooled actors.
- **Recommendation**: actor, type, ordinal, with the precondition.
- **Why**: one address form for records and refs; refs survive de-optimise.
- **Cost**: `ComponentRef` grows; `ArchetypeLayout` fixups change with it (ruling 46); the pooled component list stores an ordinal per entry.

### Ruling 46 (owner-ruled 2026-11-30; with ruling 47 it covers cooked layout bundles): saved data holds guids, never handles · OWNER

- **Since ruling 52 (owner).** uids, domains and serials are runtime data only, invalid across sessions and nodes; components always get new serials at load. The fixup format (entry index, offsets and the like) belongs to the layout serializer and may change with its revisions; ACS and reactors do not decide it. With ruling 47 the layout stream is also a save format: cooked bundles are rebuilt when layouts change and never hold a handle, uid or location.
- **What**: layout fixups name the target by its `ActorGuid` instead of `Handle` plus byte offset, and are resolved through the guid table after the whole load exists, as serialisation design L5 says. An unresolved guid is an `unresolved-reference` warning and an empty ref (L5). Order: after ruling 45, since the fixup format depends on it. It does not block ruling 42.
- **Until built**: a layout dump with handle fixups is valid inside the registry session that wrote it. A load from another session is refused (or loads with empty refs and the `unresolved-reference` warning, L5's outcome). It is **never refused for a different build config**: L8 (owner, 2026-11-24) says a layout dumped in one build config loads in every other, and fixups name their ref field by ordinal, not offset.
- **Alternatives**: keep verbatim handles and declare layout dumps a session cache only; remap handles through a saved handle-to-guid table in the file.
- **Pros and cons**: the cache-only form is free but leaves layout streams unusable for bulk transfer of a space between nodes (the real driver). A saved remap table works but stores two identities per ref. Guids in the fixup is what L5 already says; L7 (layout data is derived, rebuilt from the structured source) is not contradicted, because layout bundles are rebuilt by cooking (ruling 47).
- **Recommendation**: guids in fixups.
- **Why**: a handle has no meaning across sessions; the code's own comment marks the verbatim restore as a shortcut (`ArchetypeLayout.inl.hpp:440-444`).
- **Cost**: the fixup grows from 24 to 32 bytes (estimate, assuming a 16-byte guid, not checked); one resolve pass per load. A ref to an actor in a space that is not loaded resolves to empty for good under L5: fine for a cache, lossy for streaming cells (open below).

### Owner-settled with rulings 50 to 52 (2026-12-01)

- **Moves between domains**: no automatic trigger is wired now; the design allows one later (pressure and budget). The old slot is freed at once; stale refs self-heal through the uid-keyed move map (ruling 51).
- **Teardown**: the universe or level despawns its actors before freeing its domains. A domain freed with live actors is a bug: reported with a debug assert, then the actors are force-destroyed so resources release. Compaction never destroys; it moves live actors first.
- **Loads**: A load creates actors in their final domain only if nothing else can see them before the load unit is accepted. Otherwise it stages them as volatile and homes them once the unit is accepted. (Amended 2026-12-25, owner.)
- **Location split**: 12 domain bits, 20 slot bits (about 4,096 domains of about 1M actors per process); not tight, because domains are process-local. The 32 spare bits of the actor key stay reserved.
- **Actors without a domain** (`VolatileActor`, homeless actors): answered by ruling 54.

### My calls

Numbers are kept so references stay valid; calls the owner settled are struck.

1. `resolveComponent` stays the one plug point and takes the component key; the pooled branch is a gather through the component list, the sealed branch tries the offset cache first.
2. One `DenseMap<ActorGuid, actor key>` per registry, both kinds, written when the guid is final; `contains(ActorGuid)` uses it. Invariant with call 3 as in ruling 44.
3. The pool keeps its guid key internally; resolve never uses it.
4. Pooled creation takes a domain (loads: per ruling 51 as amended 2026-12-25). A failed hydrate destroys the staged actors, their entries and their guid-table entries. Staged actors are volatile and hold no references until homed: ruling 54 (call 4 resolved).
5. Struck: owner-settled as teardown above. W02.20.2 still checks it against `Level`'s destructor, which was not read for this page.
6. `SpawnLightActor` undo moves to `ActorRef`.
7. No reserved handles for promotion; the redirect is set at the barrier.
8. Pool growth needs no rebind; a future `consolidate()` must rebind.
9. Struck: the location split is owner-settled (ruling 52, above).
10. Struck: the uid-keyed map is ruling 51.
11. Struck: owner-settled as moves between domains above.
12. Components reach their owner through a bare actor key, or a cached `ActorRef` where they store it as a member; this replaces `CachedActorPointer` (ruling 49).
13. Struck: the fixup format belongs to the layout serializer (ruling 46); fresh serials at load are ruling 46.

## 12. Summary

**Rulings (owner)**: 44 pooled actors get a handle table entry in front of their pools, as the first step; 45 `ComponentRef` is actor, type and ordinal (ordinal replaced by a serial, 52); 46 saved data holds guids, never handles; 47 layout serialization is also a save format (cooked bundles); 48 handle order taken for now, `HandleOrderWalk` on an optimized build is the gate; 49 `CachedActorPointer` decommissioned; 50 a handle domain is fixed at creation, detached from streaming cells, the cell is data; 51 a move frees the old slot at once, a sparse uid-keyed map holds the location of moved instances only, stale refs self-heal through it, no forwarder in the table, a domain is freed once its live entries moved out (corrected 2026-12-01: forwarders in the table replaced by the uid-keyed map); 52 references are identity (uid64, never reused, per process) plus location (12 domain + 20 slot bits), a serial32 per component, bare key in internal lists, cached ref only for member-stored refs, serial exhaustion fails the add with an engine error and a debug assert; 53 uids never leave the process, links translate (network work package); 54 volatile actors (`VolatileActor`, no home universe or level yet) have no stable identity: owning pointer, no `ActorRef::of`/`ComponentRef::of`, homing keeps the uid without a move-map entry; the 12 + 20 split of 52 is confirmed (owner, 2026-12-01), re-open if one domain needs more than 2^20-1 live actors (candidate 48 + 16 + 32 (+32)); 55 no detach after mount (actors and components are destroyed, `destroyActor`; component transfer is a later helper with a new identity), the registry owns domain lifetime (free when empty, one spare, level keeps a placement hint), strict teardown.

**My calls**: 1 to 4, 6 to 8 and 12 in section 11; 5, 9, 10, 11 and 13 are struck as owner-settled.

**Owner questions**:

1. **Space change of a live actor.** *Answered by rulings 50 and 51.* Redirect, a new handle, or a handle that keeps its origin space with the current space as table data? Ruling 30 lists it as open with the cluster layout; ruling 13 makes the space a streaming cell, so a mobile actor (player, vehicle, NPC) changes space continuously and mid-combat; the BigWorld note in the related-work table requires that the redirect for records in flight keeps the sort key of rulings 6 and 10. A new handle also stales everything keyed by handle (scene mappings 27, flag sparse sets 12, due lists 13, link lists and group members 23, `Target`s inside records) and burns a generation in two tables per crossing. Requirement either way: no record in flight is lost and the sort key is kept.
2. **Layout stream: cache or save format?** **Answered by ruling 47 (2026-11-30, owner): also a save format, by use case.** The open item of actor system 5. It decides how much ruling 46 and W02.20.6 are worth, and whether layout data may be lossy for unloaded spaces.
3. **Locality and the `HandleOrderWalk` gate.** **Answered by ruling 48 (2026-11-30, owner): handle order taken for now.** Ruling 28 stays as written. Its premise (handle order is the memory order inside the space) does not hold in code, and section 3 gives the measured cost. Should the owner re-rule 28's slot-aligned cut and the locality claim after the benchmark, which options does it cover (section 3), and what penalty at the target scale is acceptable?
4. **`CachedActorPointer` to the owner's handle (was my call 6).** **Answered by ruling 49 (2026-11-30, owner): decommissioned.** About 25 to 36 files, a type with a Team statement in 8.2, and every component of an actor would be rewritten on each space move if question 1 ends in a new handle. Removal is part of W02.20.5.

**Still open**:

- Budget and pressure trigger, with hysteresis, for an automatic move between domains (none wired now; the design allows one later; ruling 51).
- Actors without a domain (`VolatileActor`, homeless actors): answered by ruling 54.
- Link-table details (ruling 53): network work package, not W02.20.
- Re-identification on serial exhaustion: documented in ruling 52, deferred until a real workload nears it.
- Demotion of an actor back to an instance (ruling 33): back-link from handle to (collection, index) or not.
- The pool's process-wide singleton: per-space pool memory (design D) waits on the triggers of ruling 44.
- No duplicate check for archetype component guids at load (none exists today).
- False sharing at hot-space cut edges: "two cut edges per chunk" holds only if slots are cache-line aligned (section 3).
- A guid ref into an unloaded space resolves to empty for good (ruling 46).
- Promotion into a pooled actor (section 7): works by the same redirect, not designed here.
- W02.17's in-slot layout and shape-cluster promotion, which decide whether dynamic compositions ever leave the pools.

**Build chunks** (no build plan; rewritten 2026-12-01 for rulings 44 to 54). The reactor plan is `docs/superpowers/plans/2026-11-30-reactors-core.md` in the reactors worktree (`Heliogrim-CLion-wt/reactors`, uncommitted there); task numbers below are its headings.

| Chunk | What | Inputs, rulings | Depends on | Done when |
|---|---|---|---|---|
| W02.20.1 | Key types: per-process uid64 counter (rises, never reused); actor key {uid64, location 32, 32 spare}; component key {actor uid64, owner location 32, serial32}; table entry holds the uid instead of the generation; bare key and cached ref | rulings 42, 52 (12 + 20 bit split), 53 | none | both keys are 16 bytes, a reused slot never matches an old key, and no serializer writes a uid |
| W02.20.2 | Handle domains: a table per domain, domain fixed at creation, current cell as data; pooled actors get entries in front of their pools; pooled creation takes a domain; mount and `moveActor` rebind, never re-key; destroy releases the slot at once | rulings 44, 50, 52; teardown and loads (section 11); my calls 3, 4, 8 | .1 | a key survives mount, unmount and a cell change; an old key fails after destroy; a failed hydrate leaves no entry; freeing a domain with live actors reports, asserts in debug and force-destroys them; `Heliogrim.Test` Relocation, LoadBoundary and PooledComponentRelease pass |
| W02.20.3 | Component serials and `resolveComponent` by serial: sealed branch with the archetype offset as cache, pooled gather branch, `targetOf` for pooled; serial exhaustion is an engine error plus debug assert, never a wrap; `ComponentRef` migrates to the component key; reactor plan Task 11 edited | rulings 45, 52; my call 1; reactor plan Task 11 | .1, .2 | Task 11 tests pass for sealed and pooled actors; removing one of two same-type components leaves the other's serial; the add past the last serial fails |
| W02.20.4 | Uid-keyed move map: move an entry between domains and free the old slot at once; the map holds uid → current location for moved instances only, the entry is removed when the instance is destroyed; a miss at the slot (uid mismatch or free slot) looks up the map and cached refs self-heal; records in flight re-keyed at bucketing; a domain is freed once its live entries moved out; no forwarder or sentinel in the table; no automatic move trigger wired | ruling 51 | .2, .3 | a ref taken before two moves resolves through the map and rewrites itself; a record sent before a move is applied after it; keys into a freed domain resolve through the map; the map is empty again after the moved instances are destroyed |
| W02.20.5 | Guid table (`contains` O(1), R12 on it), `SpawnLightActor` undo on `ActorRef`, `CachedActorPointer` removed over 25 to 36 files | rulings 42, 44, 49; my calls 2, 6, 12 | .2 | no linear scan and no `CachedActorPointer` left; pool key equals map key under create, destroy and move; load tests pass |
| W02.20.6 | Layout fixups by guid (format owned by the layout serializer), L5 amendment; layout as a save format for cooked bundles | rulings 46, 47 | .3, .5 | a layout dump loads into a fresh process with refs intact; an unloaded target gives `unresolved-reference`; the file holds no uid, location or serial |
| W02.20.7 | De-optimise and promote keep identity: slot to pools by move constructor and back, entry rebind, uid and serials kept, offsets become the cache again | rulings 44, 52; reactor design step 10; actor system 8.1 | .3 | a record and a `ComponentRef` taken before a de-optimise and a promotion resolve after both; a removed component's serial resolves to empty |
| W02.20.8 | `HandleOrderWalk` benchmark on an optimized build, with a pooled population, churn and the options of section 3 | ruling 48 (gate for ruling 28) | .2 (real table form) | numbers in section 3 and the Open list of actor system 4.5; ruling 28's sort estimate and slot-aligned cut confirmed or put to the owner |
| W02.20.D | Later step of ruling 44: pools per space, keyed by location | ruling 44; a trigger of ruling 44 shown | .2 | not planned |

```hg-diagram
flowchart LR
  K[W02.20.1 key types] --> D[W02.20.2 handle domains]
  D --> S[W02.20.3 serials and resolve]
  S --> F[W02.20.4 uid-keyed move map]
  D --> G[W02.20.5 guid table]
  S --> L[W02.20.6 layout fixups]
  G --> L
  S --> P[W02.20.7 de-optimise and promote]
  D --> B[W02.20.8 HandleOrderWalk]
```

## 13. Related

- [Actor system](actor-system.md) 4.5 (rulings 12, 13, 17, 18, 27, 28, 30, 33, 40, 42, 43, 44 to 55), 5, 8.1 to 8.5.
- [Reactor design](reactor-design.md) 4.3, 4.4, 7, 8. Reactor plan: `docs/superpowers/plans/2026-11-30-reactors-core.md` in the reactors worktree (Task 6, Task 10, Task 11, "Later plans", "Not checked").
- [Serialisation design](../serialization-and-reflection/serialization-design.md) L1, L2, L5, L7, L8.
- Other engines (desk research, r4): Bitsquid and Bevy keep a location table separate from dense storage; nobody keeps memory in index order; moves rewrite the location, not the handle; runtime handles are never persisted, a persistent id is remapped on load (EnTT continuous loader, Bevy `EntityMapper`).
