# Reactors

**Status**: <span class="hg-status design">experimental</span> (core only: registration, build pass, record path, barrier; no stage runner, no scheduler or task-graph mounting, no tick integration yet)
**Verified against**: engine commit [`54e630cc8`](https://github.com/Heliogrim/Heliogrim-Engine/commit/54e630cc82c9069f386b2c8d6b8faa049694b611) on `master` (PR [#350](https://github.com/Heliogrim/Heliogrim-Engine/pull/350), "feat(acs): reactor core"), 2026-12-03
**Modules**: `Engine.ACS` (`Reactor/`, `Archetype/LayoutInfo.hpp`); see the [module map](../../architecture/modules.md)
**Related**: [reactor design](../../topics/actors-and-scene/reactor-design.md), [reactor guide](guide.md), [actor system](../../topics/actors-and-scene/actor-system.md) 4.5, [actors](../actors/index.md), issues [#348](https://github.com/Heliogrim/Heliogrim-Engine/issues/348), [#349](https://github.com/Heliogrim/Heliogrim-Engine/issues/349)

Code links below are permalinks at the verified commit; reactor sources live in `src/Engine.ACS/Reactor/`.

## Purpose

Cross-actor writes without data races and without a per-instance order: code sends records, a barrier sorts and applies them, reactors are plain functions over component tuples. The core builds the data structures and the deterministic barrier. It does not run anything per frame: nothing mounts reactors into the scheduler yet, and ticks do not send through it.

## Where it sits

```hg-diagram
flowchart LR
    G[game code: registration] --> R[ReactorRegistry]
    R --> B[buildReactorTables]
    S[ShapeDesc per ActorClass] --> B
    B --> T[ReactorTables: flat]
    TS[Target.send / accumulate] --> SB[ShardBuffers: records per shard]
    SB --> BAR[barrier: drain, combine, bucket, sort]
    BAR --> AP[apply methods and fold accumulators]
    AP --> TC[touched callback]
    T -. later: stage runner .-> RUN[reactor steps]
    TC -. later .-> RUN
```

Dotted edges are not built. Tests drive the barrier directly (`Engine.ACS.Test`).

## How it works

### Tags

Identity of a component, message, flag or operation type is the address of a per-(role, type) anchor: [`TypeTag<Role_>`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Archetype/LayoutInfo.hpp) with the aliases `ComponentTag`, `MessageTag`, `FlagTag`, `OpTag`. A tag of one role does not convert to another. The anchors are writable `inline` variables on purpose: read-only constants may be folded by `/OPT:ICF` (with `/Gw`), which would merge two identities. `GateTag` ([`ReactorDecl.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ReactorDecl.hpp)) holds both a `ComponentTag` and a `FlagTag` for `require`/`exclude`, because the role is only known at build time (a runtime flag or a fixed component of the shape). `ReactorFn` wraps the function address and identifies a reactor.

### Registration

[`ReactorRegistry`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ReactorRegistry.hpp) only stores; all checks are in the build pass. A reactor is registered from a function pointer: parameters give the sets. `ParamKind` is `eComponent` (a component, writable or const), `eEach` (every instance of a repeated type), `eInbox` (`Inbox<M>`, a consumed message) or `eSelf` (`Target`). The builder adds `require`, `exclude`, `wakeOn`, `before`, emits (by type, or by member key resolved at build), `feedback()` and `maxDt`. [`ReactorSignature`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ReactorSignature.hpp) derives the sets and a type-erased `InvokeFn` thunk. Messages are registered in [`MessageTable`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/MessageTable.hpp): dense `MessageId` in registration order, process-local (not stable across builds). Registration is single-threaded because the id is a sort key.

### Build pass

[`buildReactorTables`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ReactorBuild.hpp) takes the registry and one `ShapeDesc` per actor class and returns `ReactorTables` or the errors of the first failing step. Steps: declaration checks (duplicate function, unknown reactor in `before` or an order pair, unknown message, feedback without emit); declared order and its transitive closure; resources (components, inboxes) in first-seen order; two writers of one resource with no order between them is an error; derived writer-before-reader edges; Kahn topological order giving `rows` (position and `level`, reactors of one level are unordered); order cycles reported in edge order; the flow graph with feedback marks, from which `microCycleBound` (longest path without feedback edges, plus 1) and `hasFeedback` follow; consumer and watcher lists per message and per component tag; `neverWoken` reactors (no inbox, no `wakeOn`, no `maxDt`) for the editor; then per shape the bindings, `ParamSlot`s and `offsetList` offsets, so a runner reads flat tables only. Shape matching is by exact component type; a reactor that matches no shape is listed, not an error. Errors are `ReactorBuildError` with a `Kind` and a `Variant<monostate, ComponentTag, MessageTag, ReactorFn> what` (which alternative is set is documented per kind), plus the `ActorClass` for an ambiguous shape. Reactors and ids are `u16`, `0xffff` stays free.

### Records

[`RecordHeader`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Record.hpp) is plain data, `static_assert`ed to 56 bytes: `Target subject`, `Target source` (the sender's full 16-byte key, owner ruling D7: it is resolvable for reply-to; tie-breaks use its uid), `u64 key` (leading game key, 0 if none), `u32 counter` (per source, per stage), `MessageId message`, `u16 component` (which of a repeated type), `u16 size`; six bytes of tail padding are zeroed by the buffer. The payload follows byte-wise, arguments each at their own alignment with the gaps zeroed; padding inside one argument struct is copied as it is, so payload tie-breaks are only total for padding-free argument structs. [`RecordBuffer`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/RecordBuffer.hpp) holds them.

### Sending

[`Target`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Target.hpp) is the bare 16-byte actor key (`kind()` answers `eActor`; no instance form yet). `target.send(&C::method, args...)` (implicit conversions only), `target.send(message)`, `target.accumulate<Op>(&C::field, value)` and `target.answers(&C::method, registry)` go through a thread-local `SendScope` ([`Send.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Send.hpp)) that owns the source, counter and key. A send without an open scope is counted (and asserted in development builds). `resolveTarget` finds the component by shape; a send to a dead subject or a shape without the component is dropped and counted (stale, unanswered).

### Barrier

[`ShardBuffers<T>`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ShardBuffers.hpp): one append-only buffer per shard index (not per thread: a fiber may resume elsewhere), one writer each, claimed with a move-only `ShardWriter`. `drain` runs at the barrier: it asserts no writer is live, blocks claims and hands every shard's items in shard order to the callback. The protocol is modelled in [`ShardBuffers.tla`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ShardBuffers.tla) with [`ShardBuffers.cfg`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ShardBuffers.cfg).

The reference barrier ([`Apply.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Apply.hpp), single-threaded): drain; combine accumulator records; fold accumulators; bucket; apply. [`Bucket`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Bucket.hpp) splits records into consumed (gathered per message into contiguous `M` arrays in subject order) and applied, sorted by (location, uid, key, source, counter, message, payload bytes). Domain ranges and chunks (`cutBySubject`, never splitting one subject) support later parallel apply. Sorting by location is for determinism only; no cache locality is claimed (W02.20.8 `HandleOrderWalk` would gate that). Accumulators ([`Accumulator.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Accumulator.hpp)) combine per shard as records arrive, then across shards: `Sum`, `Min`, `Max` ignore source and counter; `MaxBy`, `MinBy` keep the winning record. Combined entries sort by (location, uid, field, component) and fold into the field before applied methods run. A `touched(Target, ComponentTag)` callback is called once per applied record.

### Determinism and floats

The end state is the same for any shard count when payloads are integral (tests with 1 and N shards, `ReactorDeterminism.cpp`). Float `Sum`, `Min` and `Max` partials combine in shard order, so a float result may differ by shard count; this is warned in the doc comments, not enforced (owner ruling D8: take the noise, use deterministic float, rebased integers or fixed point for byte-identical results).

### DeferredSparseSet and SparseSet

[`SparseSet`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/SparseSet.hpp) is a paged sparse array with dense handles. [`DeferredSparseSet`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/DeferredSparseSet.hpp) collects membership changes per shard and merges at a barrier: sort by (location, uid, order), keep the last op per key, erase before insert. The caller supplies distinct order values per handle.

## Configuration

None yet. The micro-cycle cap and stage mounts are design-level (project settings per reactor stage); `ReactorRow::mounts` carries the stage bitmask (`ReactorStage`: pre-physics, physics events, post-physics) from the declaration.

## Debugging

Dropped messages are counted (stale subject, unanswered, scope missing) and asserted in development builds; the build pass returns every error of the failing step with the reactors involved and a `std::source_location` per declaration. Reactors matching no shape and `neverWoken` reactors are reported by the build, not errors. No trace tool exists.

## Limits and known issues

- No runner: no stage mounting, micro-cycle execution, wake sets or tick-send integration. A tick must not yield while a `SendScope` is open (thread-local, shortcut noted in code).
- One source with several concurrent send contexts in a stage collides on (uid, counter): the tick-integration plan must give each tick its own counter range (ruling D1). Padded payload structs then order by bytes.
- `Target` is actors only; no instance form (D6 open question: spare bits, 24-byte `Target` or a key per slot, before promotion work). Exact component match only (D3): a send through an inherited method resolves the base component and drops on a shape holding only the derived one.
- Message ids are process-local (D4); stable ids come with network and replay work. Per-field struct accumulators and game-written combines are not built (D2).
- Issue [#348](https://github.com/Heliogrim/Heliogrim-Engine/issues/348): `Registry::resolveComponent` misses a component without its own metaclass. Issue [#349](https://github.com/Heliogrim/Heliogrim-Engine/issues/349): `ShardBuffers::release` order versus the model, and `drain` leaving its flag set if the callback throws.
- Erased spots by design: `InvokeFn` args are `ptr<const ptr<void>>` (slot i holds the address of parameter i, confined to `ReactorSignature.hpp`); the component instance pointer (`ResolvedComponent::component`, apply/downcast thunks) is `ptr<void>` until test fixtures stop being message targets.
- Master API outside the branch: `SparseSetBenchmark` passes a fake address to `HandleTable::acquire(ptr<void>, Uid)`; fixing it means `ptr<Actor>` across `HandleTable` and `Registry` ([#351](https://github.com/Heliogrim/Heliogrim-Engine/issues/351)).
- Quadratic or cubic passes in the build (flow matrices, closure, reactor-by-shape scan) are fine for hundreds of reactors; marked `shortcut:` in `ReactorBuild.cpp`. Reactors are keyed by function address, which identical code folding can merge.

## Changing it

Tests: `Engine.ACS.Test` (`ReactorRegistry`, `ReactorSignature`, `ReactorBuildOrder`, `ReactorBuildFlow`, `ReactorBuildShapes`, `ReactorApply`, `ReactorDeterminism`, plus accumulator, sparse set and target tests), `Heliogrim.Test` (`ReactorBuildShapes`, `ReactorTestActor`, target send on real archetype actors) and the benchmarks in `Performance.Test` (`ReactorRecordBenchmark`, `SparseSetBenchmark`; measure on an optimized build). `ShardBuffers.tla` sits beside its source: change the protocol in the model first and re-run TLC. A new tag role, a changed record header or a changed sort key touches `Record.hpp`, `RecordBuffer`, `Bucket`, `Apply` and their tests together. Rulings: [actor system](../../topics/actors-and-scene/actor-system.md) 4.5; as-built notes in the [reactor design](../../topics/actors-and-scene/reactor-design.md).
