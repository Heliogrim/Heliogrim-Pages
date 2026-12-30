# Reactors

**Status**: <span class="hg-status design">experimental</span> (core only: registration, build pass, record path, barrier; no stage runner, no scheduler or task-graph mounting, no tick integration yet)
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) on `master`, 2026-12-05. Checked at this commit: Overview, Quick start, Concepts, Recipes, Reference, Debugging, Limits, and in How it works the send API, the barrier signature, the record header size and the registry builder. The rest of How it works (tags, build steps, sort keys, accumulator combine, sparse sets, the TLA+ model) was written against [`54e630cc8`](https://github.com/Heliogrim/Heliogrim-Engine/commit/54e630cc82c9069f386b2c8d6b8faa049694b611) (PR [#350](https://github.com/Heliogrim/Heliogrim-Engine/pull/350), "feat(acs): reactor core", 2026-12-03) and not rechecked line by line; between the two commits `src/Engine.ACS/Reactor/` changed only in `Accumulator`, `Apply`, `Bucket` and `Target` (moved subjects are re-keyed, see [Barrier](#barrier)). The metaclass rule ([#415](https://github.com/Heliogrim/Heliogrim-Engine/pull/415)) and the release order and exception safety of `ShardBuffers` ([#416](https://github.com/Heliogrim/Heliogrim-Engine/pull/416)) are from [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60), 2026-12-26 (checked by reading the code; nothing was built or run).
**Modules**: `Engine.ACS` (`Reactor/`, `Archetype/LayoutInfo.hpp`); see the [module map](../../architecture/modules.md)
**Related**: [reactor design](../../topics/actors-and-scene/reactor-design.md), [reactor guide](guide.md), [actor system](../../topics/actors-and-scene/actor-system.md) 4.5, [actors](../actors/index.md), issues [#348](https://github.com/Heliogrim/Heliogrim-Engine/issues/348), [#349](https://github.com/Heliogrim/Heliogrim-Engine/issues/349)

Code links in How it works are permalinks at `54e630cc8`, the commit they were written against; links in the other sections are permalinks at `f4ed2f8db`. Reactor sources live in `src/Engine.ACS/Reactor/`.

## Overview

Cross-actor writes without data races and without a per-instance order: code sends records, a barrier sorts and applies them, reactors are plain functions over component tuples. The core builds the data structures and the deterministic barrier. It does not run anything per frame: nothing mounts reactors into the scheduler yet, and ticks do not send through it.

**When to use it today**: to build and test reactor declarations against real actor classes (the build pass reports order errors and cycles), and to drive the send-and-barrier path from tests or tools, as `Engine.ACS.Test` and `Heliogrim.Test` do. **When not to**: game code cannot rely on it at runtime yet, because no stage calls the barrier and no tick opens a `SendScope`. For how game code is meant to use reactors once the runner exists, read the [reactor guide](guide.md); it is written against the design, and its "Status at the engine" note lists what of it is built.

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

## Quick start

Register what may be sent, open a send scope, send, run the barrier. Trimmed from the fixture of [`Heliogrim.Test/Target.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/Target.cpp#L33-L101) and its test `SendAppliedReachesComponent` ([L142-L149](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/Target.cpp#L142-L149)); `Vitals` is a component of the test archetype `ShieldedActor` in [`ReactorTestActor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ReactorTestActor.hpp#L16-L70):

```cpp
// members of the fixture
MessageTable _table;
ShardBuffers<std::byte> _buffers { 1u };
AccumulatorWriter _accumulator { _table };
SendCounters _counters {};

// SetUp: everything that is sent must be registered first
(void)_table.registerApplied<&Vitals::addHealth>();
(void)_table.registerConsumed<Vitals::Damage>();
(void)_table.registerAccumulator<&Vitals::incomingHeal, Sum>();

// a keyed actor in a level-like domain
auto* const actor = registry().createActors(&ShieldedActor::actorClass(), 1uz, _domain).front();

// send through a scope
{
	auto shard = SendShard { RecordWriter { _buffers.claim(0u) }, _accumulator };
	auto scope = SendScope { _table, shard, senderKey(1uLL), _counters };
	targetOf(registry(), *actor).send(&Vitals::addHealth, 5);
}

// barrier
const auto result = runApplyBarrier(
	_table,
	_buffers,
	std::span<AccumulatorWriter> { &_accumulator, 1uz },
	registry().moved(),
	[this](const Target subject_, ref<const MessageInfo> info_, const u16 component_) {
		return resolveTarget(registry(), subject_, info_, component_);
	},
	[](Target, ComponentTag) {}
);
EXPECT_EQ(result.counters.applied, 1uLL);
```

`senderKey` is a test helper that makes a `Target` from a number; in a tick it would be the sending actor's key.

## Concepts

| Idea | At `f4ed2f8db` |
|---|---|
| `Target` | a bare 16-byte actor key (`Handle`). `targetOf(registry, actor)` gives it; it is empty for a volatile actor. Pooled and archetype actors both work |
| Three send forms | applied method `send(&C::method, args...)`, consumed message `send(M { ... })`, accumulator `accumulate<Op>(&C::field, value)` |
| `MessageTable` | every method, message type and field that can be sent, registered up front; ids are dense and process-local |
| `SendScope` | thread-local: owns the source key, the counter and the leading key (`setKey`) of the sends made under it; one shard writer per scope |
| Barrier | drain shards, combine accumulators, fold them, re-key moved subjects, sort, apply methods; consumed messages stay in `BarrierResult::bucketed` |
| Reactor | a plain function; its parameters declare reads, writes and inboxes. Registered in a `ReactorRegistry`, checked and ordered by `buildReactorTables`; not executed by anything yet |

```hg-diagram
sequenceDiagram
    participant C as Caller (test or tool)
    participant S as SendScope (thread-local)
    participant B as ShardBuffers / AccumulatorWriter
    participant A as runApplyBarrier
    participant R as Registry
    C->>S: open scope (table, shard, source, counters)
    C->>S: target.send / accumulate
    S->>B: append record or partial value
    C->>S: close scope (destructor restores the previous one)
    C->>A: run barrier (table, buffers, accumulators, moved map)
    A->>R: resolveTarget per record (by shape, exact type)
    A-->>C: counters (applied, staleSubject, unanswered, folded) and consumed runs
```

**Threads.** One `SendScope` per thread at a time (scopes nest and restore the previous one); a scope used from another thread trips `checkThread` in debug builds. A tick must not yield while a scope is open. Each shard has one writer, claimed with `ShardBuffers::claim(index)`; `drain` asserts that no writer is live. Registration (`MessageTable`, `ReactorRegistry`) is single-threaded. The barrier is single-threaded and writes components, so run it where no one else touches the actors (the same rule as the [actor registry](../actors/index.md#threads-and-phases)).

## Recipes

### Register a message type and an applied method

What it does: makes a send resolvable. A consumed message is a trivially copyable struct with `component_type` (or derived from `Message<C>`); an applied method is registered as a template argument. From [`ReactorTestActor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ReactorTestActor.hpp#L16-L39) (trimmed) and [`Target.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/Target.cpp#L33-L36):

```cpp
struct Vitals : InheritMeta<Vitals, HierarchyComponent> {
	struct Damage {
		using component_type = Vitals;

		s32 amount;
	};

	s32 health = 10;
	s32 incomingHeal = 0;

	void addHealth(const s32 amount_) {
		health += amount_;
	}
};

(void)_table.registerApplied<&Vitals::addHealth>();
(void)_table.registerConsumed<Vitals::Damage>();
(void)_table.registerAccumulator<&Vitals::incomingHeal, Sum>();
```

Pitfall: a send of anything not registered is dropped and counted in `SendCounters::unregistered` (asserted in debug builds), and so is an `accumulate` with another operation than the one the field was registered with. The component needs its own meta class (`InheritMeta`); registering a member of one without it does not compile ([`MessageTable.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.ACS/Reactor/MessageTable.hpp#L77-L86)). Applied methods must not be virtual.

### Register reactors and get an order

What it does: declares reactors from function pointers and lets the build pass order them; two writers of one component need a stated order. From [`Engine.ACS.Test/ReactorBuildOrder.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS.Test/ReactorBuildOrder.cpp#L155-L175) (trimmed), with `void grantMana(ref<Mana>)` and `void drainMana(ref<Mana>)`:

```cpp
auto table = MessageTable {};
auto registry = ReactorRegistry { table };
registry.registerReactor(&grantMana);
registry.registerReactor(&drainMana).before(&grantMana);
const auto built = buildReactorTables(registry, {});
ASSERT_TRUE(built.has_value());
EXPECT_LT(positionOf(*built, id(1)), positionOf(*built, id(0)));
```

Without `.before`, the build fails with one `ReactorBuildError` of kind `eUnorderedWriters` naming both reactors and `ComponentTag::of<Mana>()` ([L139-L153](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS.Test/ReactorBuildOrder.cpp#L139-L153)). For reactors that do not know each other, `registry.order({ ReactorFn::of(&a), ReactorFn::of(&b) })` is one entry of the project ordering asset. Pitfall: reactors are keyed by function address, so identical code folding can merge two identical functions into one reactor.

### Declare emits, time budget and stage mount

What it does: stores what a reactor sends and when it may run; the tables carry it for a future runner. From [`ReactorBuildOrder.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS.Test/ReactorBuildOrder.cpp#L116-L119):

```cpp
const auto heal = *table.registerAccumulator<&Vitals::incomingHeal, Sum>();
auto registry = ReactorRegistry { table };
registry.registerReactor(&glow).emits(&Vitals::incomingHeal).maxDt(0.5F).mount(ReactorStage::ePrePhysics);
registry.registerReactor(&fizzle).emits<Vitals::Damage>().emits(&Vitals::incomingHeal);
```

Pitfall: a reactor with no inbox, no `wakeOn` and no `maxDt` is listed in `ReactorTables::neverWoken`, not rejected; check that list. A cycle in the emit flow fails the build unless one emit in it is followed by `.feedback()`.

### Build tables for real actor classes

What it does: `describeShape` turns an `ActorClass` into the `ShapeDesc` the build pass binds parameters against. From [`Heliogrim.Test/ReactorBuildShapes.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/ReactorBuildShapes.cpp#L15-L16):

```cpp
const auto& actorClass = ShieldedActor::actorClass();
const auto owned = describeShape(actorClass);
```

Pass `owned.view()` for each class in the `std::span<const ShapeDesc>` argument of `buildReactorTables`; keep `owned` alive while the view is used. Pitfall: shapes match by exact component type, so a reactor over a base component does not bind to a shape that holds only a derived one (D3).

### Send to an actor that moves before the barrier

What it does: nothing special is needed; the barrier re-keys subjects through the registry's move map. From the test `RecordSentBeforeMoveAppliesAfter` in [`Target.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim.Test/Target.cpp#L122-L134) (trimmed):

```cpp
send([&](auto&) {
	targetOf(registry(), *actor).send(&Vitals::addHealth, 5);
	targetOf(registry(), *actor).send(Vitals::Damage { 1 });
});
const auto other = registry().acquireDomain();
auto* const moved = registry().moveActor(actor, other);
const auto result = barrier();
EXPECT_EQ(vitalsOf(moved).health, before + 5);
EXPECT_EQ(result.counters.staleSubject, 0uLL);
```

Pitfall: pass `registry().moved()` to `runApplyBarrier`; with an empty map a moved subject is dropped as stale. A destroyed subject is always dropped and counted in `staleSubject`.

## Reference

Links are to headers at `f4ed2f8db`; namespace `hg::engine::acs`.

| Type or function | What it does | Header |
|---|---|---|
| `Target`, `targetOf(registry, actor)`, `rekeyed(target, moved)` | actor key as a send target | [`Target.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Target.hpp) |
| `Target::send(&C::m, args...)`, `send(message)`, `accumulate<Op>(&C::f, v)`, `answers(&C::m, registry)` | the three send forms and the shape question | [`Target.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Target.hpp#L30-L60), bodies in [`Send.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Send.hpp) |
| `SendScope`, `setKey`, `current`, `noScopeSends`; `SendCounters` | per-thread send context | [`Send.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Send.hpp#L17-L80) |
| `MessageTable::registerApplied<&C::m>()`, `registerConsumed<M>()`, `registerAccumulator<&C::f, Op>()`, `find` | what may be sent | [`MessageTable.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/MessageTable.hpp) |
| `Sum`, `Min`, `Max`, `MaxBy<&R::key>`, `MinBy<&R::key>` | accumulator operations | [`MessageTable.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/MessageTable.hpp#L32-L52) |
| `Message<C>`, `Inbox<M>`, `Each<T>` (declared only) | message base, inbox view, repeated-type marker | [`Inbox.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Inbox.hpp) |
| `ReactorRegistry::registerReactor(&fn)`, `flag<Tag>()`, `order(pair)` | declarations | [`ReactorRegistry.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/ReactorRegistry.hpp) |
| `ReactorBuilder::require<T>`, `exclude<T>`, `wakeOn<T>`, `before(&fn)`, `maxDt(s)`, `emits<M>()`, `emits(&C::m)`, `emits(&C::f)`, `feedback()`, `mount(stages)` | per-reactor settings | [`ReactorRegistry.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/ReactorRegistry.hpp#L15-L82) |
| `ReactorStage` (`ePrePhysics`, `ePhysicsEvents`, `ePostPhysics`, `eAll`) | stage mask | [`ReactorDecl.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/ReactorDecl.hpp) |
| `describeShape(actorClass)`, `buildReactorTables(registry, shapes)`, `ReactorBuildError` | build pass | [`ReactorBuild.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/ReactorBuild.hpp) |
| `ReactorTables`: `rows`, `emitList`, `microCycleBound`, `hasFeedback`, `neverWoken` | build output | [`ReactorTables.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/ReactorTables.hpp) |
| `ShardBuffers<T>::claim`, `drain`; `SendShard`, `RecordWriter`, `AccumulatorWriter` | record and accumulator buffers | [`ShardBuffers.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/ShardBuffers.hpp), [`Accumulator.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Accumulator.hpp) |
| `runApplyBarrier(table, records, accumulators, moved, resolve, touched)`, `BarrierResult`, `ApplyCounters` | reference barrier | [`Apply.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Apply.hpp#L25-L77) |
| `resolveTarget(registry, subject, info, component)` | registry-backed resolver, exact type | [`Target.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Target.hpp#L71-L77) |
| `SparseSet`, `DeferredSparseSet` | membership sets for a future runner | [`SparseSet.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/SparseSet.hpp), [`DeferredSparseSet.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/DeferredSparseSet.hpp) |

## Performance

No numbers for the record path are published. `ReactorRecordBenchmark` and `SparseSetBenchmark` in `Performance.Test` are disabled by default; run them on an optimized build with `--gtest_also_run_disabled_tests --gtest_filter=ReactorRecordBenchmark.*` (single thread, no contention measured). The one related figure on record is the handle-order sort: 32 to 56 ns per record from 10k keys, against the design estimate of 10 to 20 ns ([actor system](../../topics/actors-and-scene/actor-system.md) 4.5, from the `HandleOrderWalk` benchmark of the [storage exploration](../../topics/actors-and-scene/acs-storage-exploration.md); hardware stated there).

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

At `f4ed2f8db` the key inside a `Target` is the identity-plus-location key of rulings 50 to 52 (see [actors](../actors/index.md#keys-domains-and-references)), and pooled actors have one too, so `targetOf` works for both kinds once they are out of the volatile domain (test `SendReachesPooledActor`). A key whose slot was reused by another actor never reaches the new owner, because the uid differs (test `StaleKeyNeverHitsNewOwner`).

### Barrier

[`ShardBuffers<T>`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ShardBuffers.hpp): one append-only buffer per shard index (not per thread: a fiber may resume elsewhere), one writer each, claimed with a move-only `ShardWriter`. `drain` runs at the barrier: it asserts no writer is live, blocks claims and hands every shard's items in shard order to the callback. If the callback throws, the items are dropped, not replayed, and the buffers stay usable (test `ThrowingDrainLeavesBuffersUsable`). A writer releases its claim first and lowers the live count second, so a drain that sees no live writer cannot leave a stale claim behind ([`ShardBuffers.hpp` at `8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.ACS/Reactor/ShardBuffers.hpp#L73-L158)). The protocol is modelled in [`ShardBuffers.tla`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ShardBuffers.tla) with [`ShardBuffers.cfg`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/ShardBuffers.cfg).

The reference barrier ([`Apply.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Apply.hpp), single-threaded): drain; combine accumulator records; fold accumulators; bucket; apply. [`Bucket`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Bucket.hpp) splits records into consumed (gathered per message into contiguous `M` arrays in subject order) and applied, sorted by (location, uid, key, source, counter, message, payload bytes). Domain ranges and chunks (`cutBySubject`, never splitting one subject) support later parallel apply. Sorting by location is for determinism only; no cache locality is claimed (W02.20.8 `HandleOrderWalk` would gate that). Accumulators ([`Accumulator.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/Accumulator.hpp)) combine per shard as records arrive, then across shards: `Sum`, `Min`, `Max` ignore source and counter; `MaxBy`, `MinBy` keep the winning record. Combined entries sort by (location, uid, field, component) and fold into the field before applied methods run. A `touched(Target, ComponentTag)` callback is called once per applied record.

Since commit `80128ddcc` (on `master` before `f4ed2f8db`), `runApplyBarrier`, `bucket` and `combineShards` take the registry's move map (`ref<const MoveMap>`). Before sorting, each record's subject and each accumulator key is re-keyed with `rekeyed(target, moved)`: an actor that changed domain after the send is found at its current location, and the consumed runs carry the new key ([`Apply.hpp` at `f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.ACS/Reactor/Apply.hpp#L66-L77)).

### Determinism and floats

The end state is the same for any shard count when payloads are integral (tests with 1 and N shards, `ReactorDeterminism.cpp`). Float `Sum`, `Min` and `Max` partials combine in shard order, so a float result may differ by shard count; this is warned in the doc comments, not enforced (owner ruling D8: take the noise, use deterministic float, rebased integers or fixed point for byte-identical results).

### DeferredSparseSet and SparseSet

[`SparseSet`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/SparseSet.hpp) is a paged sparse array with dense handles. [`DeferredSparseSet`](https://github.com/Heliogrim/Heliogrim-Engine/blob/54e630cc82c9069f386b2c8d6b8faa049694b611/src/Engine.ACS/Reactor/DeferredSparseSet.hpp) collects membership changes per shard and merges at a barrier: sort by (location, uid, order), keep the last op per key, erase before insert. The caller supplies distinct order values per handle.

## Configuration

None yet. The micro-cycle cap and stage mounts are design-level (project settings per reactor stage); `ReactorRow::mounts` carries the stage bitmask (`ReactorStage`: pre-physics, physics events, post-physics) from the declaration.

## Debugging

Dropped messages are counted (stale subject, unanswered, scope missing) and asserted in development builds; the build pass returns every error of the failing step with the reactors involved and a `std::source_location` per declaration. Reactors matching no shape and `neverWoken` reactors are reported by the build, not errors. No trace tool exists.

Where to look: `BarrierResult::counters` (`applied`, `staleSubject`, `unanswered`, `folded`), `SendCounters::unregistered` for sends of unregistered members or a wrong accumulator operation, `SendScope::noScopeSends()` for the process-wide count of sends without a scope, and `Target::answers(&C::method, registry)` to ask before sending whether a shape holds the component. A send that counts as `unanswered` usually means the shape holds a derived type (exact match, D3); one that counts as `staleSubject` after a move means the barrier got an empty move map.

## Limits and known issues

- No runner: no stage mounting, micro-cycle execution, wake sets or tick-send integration. A tick must not yield while a `SendScope` is open (thread-local, shortcut noted in code).
- One source with several concurrent send contexts in a stage collides on (uid, counter): the tick-integration plan must give each tick its own counter range (ruling D1). Padded payload structs then order by bytes.
- `Target` is actors only; no instance form (D6 open question: spare bits, 24-byte `Target` or a key per slot, before promotion work). Exact component match only (D3): a send through an inherited method resolves the base component and drops on a shape holding only the derived one.
- Message ids are process-local (D4); stable ids come with network and replay work. Per-field struct accumulators and game-written combines are not built (D2).
- Erased spots by design: `InvokeFn` args are `ptr<const ptr<void>>` (slot i holds the address of parameter i, confined to `ReactorSignature.hpp`); the component instance pointer (`ResolvedComponent::component`, apply/downcast thunks) is `ptr<void>` until test fixtures stop being message targets.
- `HandleTable::acquire` takes `ptr<Actor>` at `f4ed2f8db` (the change of [#351](https://github.com/Heliogrim/Heliogrim-Engine/issues/351)); `SparseSetBenchmark` still passes a fake address, now through a `reinterpret_cast<ptr<Actor>>` marked "never dereferenced".
- Quadratic or cubic passes in the build (flow matrices, closure, reactor-by-shape scan) are fine for hundreds of reactors; marked `shortcut:` in `ReactorBuild.cpp`. Reactors are keyed by function address, which identical code folding can merge.
- Not built from the design: `Each<T>` is only declared; runtime flags (`Flag<T>`), `ActorView` / `asActor()`, shared-component marking, `self_` / `dt_` parameters and destroy requests from a step have no code. See the [reactor design](../../topics/actors-and-scene/reactor-design.md) and the [guide](guide.md).

## Changing it

Tests: `Engine.ACS.Test` (`ReactorRegistry`, `ReactorSignature`, `ReactorBuildOrder`, `ReactorBuildFlow`, `ReactorBuildShapes`, `ReactorApply`, `ReactorDeterminism`, plus accumulator, sparse set and target tests), `Heliogrim.Test` (`ReactorBuildShapes`, `ReactorTestActor`, target send on real archetype actors) and the benchmarks in `Performance.Test` (`ReactorRecordBenchmark`, `SparseSetBenchmark`; measure on an optimized build). `ShardBuffers.tla` sits beside its source: change the protocol in the model first and re-run TLC. A new tag role, a changed record header or a changed sort key touches `Record.hpp`, `RecordBuffer`, `Bucket`, `Apply` and their tests together. Rulings: [actor system](../../topics/actors-and-scene/actor-system.md) 4.5; as-built notes in the [reactor design](../../topics/actors-and-scene/reactor-design.md).
