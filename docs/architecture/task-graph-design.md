# Task Graph (Design)

**Status**: design, draft 2026-11-11, independently reviewed 2026-11-12 (work chunk [W02.4](../plan/work/concurrency-fibers.md), issue [#84](https://github.com/Heliogrim/Heliogrim-Engine/issues/84)). Builds on the [scheduler waitables design](scheduler-waitable-design.md) (as built, PR #159) and the [affine threads design](affine-thread-design.md) (as built, PR #164). The implementation plan lives untracked in the engine checkout (`docs/superpowers/plans/2026-11-11-task-graph.md`); W02.5 executes it.

Markers: **Decided** = owner decision (work page Decisions table or the question batches). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

Every frame runs a fixed set of stages (timing, input, actor ticks, scene mirror, physics, UI layout, render, housekeeping). Today their order is spread over seven `StagePipeline` classes: each pipeline chains its own stages into a total order and names cross-pipeline requirements by string, and `CompositePipeline` turns that into one list with a hand-rolled readiness check marked `TODO` in four places. Nothing says *what* a stage touches, so nothing can tell whether two stages may overlap, and nothing reports a missing edge: a wrong order runs silently.

The task graph replaces that with declarations: a stage says what it reads, what it writes, which lane it runs in and which stages it must follow. The builder derives a frame graph once, checks it (unknown names, cycles, two stages that touch the same state with no order between them) and reports what it found. The runner fans out every stage whose predecessors finished. This is the explicit stage DAG the [actor archetypes design](actor-archetypes-design.md) asks for, and the hook the actor system's per-stage component dispatch plugs into.

## 2. State of the inputs (checked 2026-11-11)

| Input | Found in the engine |
|---|---|
| `CompositePipeline` (`Engine.Scheduler/Pipeline`) | Stages keyed by string, ref-counted when two pipelines register the same name. `resolve()` turns `StagePipeline::declareDependencies` (explicit cross-pipeline requirements) and `orderedStages` (one chain per pipeline) into one insertion order, then runs it with per-stage `generation` and `requiredGeneration` counters. `complete()` scans forward and dispatches every ready stage, so fan-out exists, but the frame restart (`++compIter == end`) is marked "fast forward quickfix", `optimizeDependencies()` is empty, and `pushTask()` (dynamic enqueue onto a stage) logs "Not Implemented" |
| `CompositeSlot` | One per stage. Static tasks are enqueued once at `prepareSlots()` (`staticDispatch`) and re-pushed every frame; dynamic tasks are enqueued by `dispatch()` each frame and deleted on completion. A batch task counts as one signal (`TODO`), an empty stage pushes a dummy task to guarantee progress. `submit()` counts every signal before it pushes the first task, so a fast task cannot complete the stage early; `onComplete` decrements with `release` only (`CompositeSlot.cpp:92`), which is enough on one worker and not on two |
| `StagePipeline` | `mount` registers stages, `declareDependencies` names requirements by string, `dismount` removes them; `isSkippable()` is implemented by every pipeline as `false` and read by nothing |
| `PipelineStage` | `staticDispatch` (repetitive tasks, one per universe context in the scene stages) and `dynamicDispatch` (empty or `TODO` everywhere) |
| Registration | `GameEngine::setupCorePipelines` and `EditorEngine::setupCorePipelines` add Core, Actor and Scene; `Graphics`, `Input` and `Physics` add their pipeline in their own `setup`. `Reflow` adds its pipeline from the `Reflow` submodule's `setup` (`Engine.Reflow/Reflow.cpp:53`), and that submodule is installed by the editor boot only (`Editor.Boot/Editor.cpp:33`); `Heliogrim.Main` (a library holding `main_impl()` for `GameEngine`; checked 2026-11-12: no executable target links it, no test constructs `GameEngine`, and the library itself does not compile, `Heliogrim.Main.cpp:32` initialises `auto*` from `nmpt<Engine>`; the game engine has never been run) installs no Reflow. So the editor mounts seven pipelines, 17 stages; the game engine mounts six, 16 stages, and its `RenderScenePipeline::declareDependencies` asserts on the missing `Reflow::Tick` (`RenderScenePipeline.cpp:33`, `assertrt(... reflowTick != None)`): the game frame cannot pass `CompositePipeline::setup()` as built. Read from source, not observed. `start()` and `stop()` are both called from an `exec`'d task (`GameEngine.cpp:168-170, 267-269`, `EditorEngine.cpp:220-222, 323-325`), so `stop()` parks a fiber on a worker, never a plain thread |
| Tick drive | `complete()` calls `_schedule->tick()` (priority ageing) after every stage, marked "change location" |
| `Schedule` | Four priority work sets (`eCritical`, `eHigher`, `eNormal`, `eLower`) behind the `ScheduleWorkSet` interface, `FifoWorkSet` the only implementation. `push` picks the set from the task's own immutable `mask()` (`Task.hpp:78`), and every stage task is created with the default `eNormal`. `pop(mask)` walks from the worker's own priority downward (`Schedule.cpp:73-83`), so a set is served only while every set above it is empty. `tick()` promotes every queued task one set upward (Lower → Normal → Higher → Critical, `Schedule.cpp:26-30`) and is called after every stage, so within one frame everything queued ends in the critical set. A task that yields, or parks and is woken, is re-pushed with its own `mask()` (`Worker.cpp:189-191`, `Park.cpp:46`): the set a task was pushed to is not remembered |
| Workers | `CompScheduler::setup` overrides its argument with `workers_ = 1uL` (`CompScheduler.cpp:41`) before either count branch runs: every engine and every test runs **one** `eAll` worker. The Critical/IO/All masks exist in the worker code but only one worker is ever built. "Two stages in flight" today means two fibers interleaved by parking on one thread |
| `BatchTask` | Carries one `function<void(u32)>`, `invoke()` runs it once with `0`, completion signals once (`Task.cpp:67-83, 182-185`); there is no part count. The slot's "count the batch size" `TODO` is a stub, not a half-built feature |
| Waitables | `Signal`, `JoinCounter`, `ParkQueue`, `FiberMutex`, `FiberSharedMutex`, cancellation token: as built on PR #159. `CompositePipeline::stop()` already waits on a `Signal` |
| `Scheduler::execOnStage` / `execOnStages` | Declared on the module interface, implemented by `CompScheduler`, called by nothing outside the scheduler |
| Fiber stacks | A stage task completes on its own fiber: `delegate()` calls `ctrl()->onComplete` (`Task.cpp:30-55`), which runs `CompositePipeline::complete` and the next dispatch on that fiber's stack. Stack commit is the open Q02.3 (4 KB today) |
| Tests | `Engine.Scheduler.Test/CompositePipeline.cpp` covers registration, ref counting and mount/dismount (10 tests) with a `TestPipeline` helper; no test runs a frame. The fenced tests W02.2 handed to this chunk are the `#if FALSE` blocks in `test.cpp`: the barrier runtime tests (lines 83-607) and `PriorityShifting` (658-720). Both use the removed `ScheduleStageBarriers` task arguments, not stages; `PrioritySorting` (609) is live and covers the sort across sets |
| Keys | `hg::type_id` (`Engine.Common/Meta/TypeId.hpp`) is the engine's type identity; `refl::ctid<T>()` (`Engine.Reflect/Compile/TypeId.hpp:9`) is `consteval` and yields it for any type, complete or not, and the archetype design will use it for component types. The scene stages act on `scene::SceneBase` (`Scene` is a template); the render stage touches `graphics::scene::RenderSceneManager`. Stage names are `static const inline string` members (`CorePipeline.hpp:16`), dynamically initialised, not `constexpr` |
| Diagnostics | No `Diagnostic` type yet (W05.1 is ready, not done). `Result<T, E>` (`Engine.Common/Expected.hpp`) is the engine's result type |
| Layering debt from W02.2 | `Engine.Async/Future/Schedule.hpp:15` reaches `Engine::getEngine()->getScheduler()->exec(...)` to hop a continuation; the waitables design (10a) assigns the seam fix to this chunk |

## 3. Goals

1. One declaration per stage: `{ name, reads, writes, lane, after }`. No more string lookups of other pipelines' stages spread over `declareDependencies`.
2. A builder that reports, at setup, every unknown name, every cycle and every pair of stages that may overlap while touching the same state. A wrong frame order is a startup error, not a race.
3. A runner that starts every stage whose predecessors finished, in the stage's lane, with an in-flight bound of one stage for the serial check that W02.5 and W02.6 need. Its counters are correct on any worker count, not only the one worker that exists today.
4. The actor archetype dispatch fits without a second mechanism: a stage's tasks are whatever its `PipelineStage` enqueues, and component types are valid access keys.
5. Every existing stage migrated with its sets written down (section 8), behaviour unchanged.

## 4. Non-goals

- Per-task dependencies inside a stage (that is `JoinCounter`, as built).
- Lane policies beyond FIFO (**Decided** Q02.2: FIFO until the full fiber feature set exists and is measured; W02.0 produces the numbers).
- Deterministic mode, state hash harness (W02.6), replay (S59).
- Work stealing or per-worker queues (W02.0, then W02.5 behind measurement).
- Making actor ticks do anything (actor system milestone 0).
- Stages that change while the frame runs; the graph is rebuilt between frames only.
- Ageing and lane policy changes (`Schedule::tick()` placement, which sets promote). This chunk keeps today's ageing verbatim; W02.5 "lanes" changes it behind a measurement (6.4, Q02.8).

## 5. Anti-goals

- No frame order that depends on module registration order. Two stages with no declared order and a shared write are an error, never "whichever was registered first".
- No stage declaration through strings for things that have a type. Access keys come from types, and only from the closed set of registered resources (6.1).
- No two keys for one piece of state. A key for a derived type (`GameScene`) next to its root (`SceneBase`) would hide the overlap from the conflict check, so it must not compile.
- No second task type, no new allocator, no new bundle (section 7.1).

## 6. Contract

### 6.1 Declaration (**Proposal**)

```cpp
namespace hg::engine::scheduler::graph {
	using StageName = string_view;        // the existing stage identifier constants

	template <typename Type_>
	struct access_resource : std::false_type {};   // explicit specialisations in AccessResources.hpp only

	template <typename Type_>
	concept AccessResource = access_resource<Type_>::value;

	class AccessKey final {                        // the identity of one registered resource
		constexpr explicit AccessKey(type_id);     // private
	public:
		AccessKey() = delete;
		template <AccessResource Type_>
		static consteval AccessKey of();           // the only way to make a key
		constexpr type_id id() const;
		constexpr bool operator==(ref<const AccessKey>) const = default;
	};

	enum class Lane : u8 { eCritical, eNormal, eBackground };

	struct StageDecl {
		StageName name;
		std::span<const AccessKey> reads;
		std::span<const AccessKey> writes;
		Lane lane = Lane::eNormal;
		std::span<const StageName> after;
		std::span<const StageName> before;
	};
}
```

- `reads` and `writes` name the state the stage's tasks touch; a key in `writes` need not be repeated in `reads`. A key stands for one whole piece of state: when a sub-part gets its own key (section 8: `PhysicsSceneSystem` inside `Scene`), every stage that touches the sub-part declares the sub-part's key and the stages that touch the whole keep the whole key; a stage that reaches the sub-part through the whole declares both. Otherwise the conflict check sees two keys and no overlap.
- **Access keys (Decided 2026-11-12, Q02.10)**: an `AccessKey` is made only by `AccessKey::of<T>()`, `consteval`, and only for a `T` in the closed set: an explicit `access_resource<T>` specialisation in `Engine.Scheduler/Graph/AccessResources.hpp`, which forward-declares the roots and so adds no dependency on their bundles. No empty key, no key from a raw `type_id` or number, no key made at runtime. Specialisations do not inherit, so `AccessKey::of<GameScene>()` does not compile and the stage names the root `SceneBase`; a type and one of its bases are never both registered. The registered roots today: `acs::Registry`, `core::Timing`, `Input`, `physics::PhysicsSceneSystem`, `graphics::scene::RenderSceneManager`, `reflow::WindowManager`, `scene::SceneBase`. Tests register their own tag types in their translation unit. Why not reflection: `InheritBase`/`InheritMeta` (`Engine.Reflect/Inherit`) carry a compile-time base list, but only for types built on them (`SceneBase`, `Scene<...>`); `Registry`, `Timing`, `RenderSceneManager`, `Input` and `WindowManager` are not, and nothing lists derived types, so reflection cannot map every key type to a root. What C++ cannot stop: a specialisation written outside that file, or a type registered next to its base; both are deliberate, greppable acts, caught in review. Not enforced either: that a stage touches only what it declares; the W02.6 serial-versus-parallel hash check is the backstop, debug-checked access through a stage context is deferred until the hash check shows misses.
- `after` lists stage names the stage must follow; `before` lists stage names that must follow it. A `before` edge is the same edge declared from the other end, so a pipeline that is not always mounted (Reflow is installed by the editor boot only, Graphics will be absent in a headless role, section 2) carries its own edges and takes them with it when it is absent. Without `before`, `RenderTick after Reflow::Tick` lives in the Graphics pipeline and the game engine fails at setup, as it does today. These edges are authoritative: the sets never add an edge, they only check for missing ones (6.2). Reason: deriving an order from sets needs a tie-break, and every tie-break is registration order, which anti-goal 1 forbids. This deviates from the wording of #84 and the topic page ("the builder derives edges from read and write sets"); the check is what those pages want from the derivation, without the tie-break.
- `lane` picks the `Schedule` work set the stage's tasks are pushed to (6.4).
- A `PipelineStage` provides its declaration through one new virtual, `decl() -> StageDecl`. The key spans point at `static constexpr` arrays (`AccessKey::of` is `consteval`); the name spans point at function-local `static const` arrays inside `decl()`, because the stage name constants are dynamically initialised `inline` strings in other translation units (section 2) and a namespace-scope array built from them would race static initialisation. `StagePipeline::declareDependencies` and `_orderedStages` are removed; `mount` and `dismount` stay as the registration unit.
- Two pipelines registering the same stage name (ref-counted today, tested by `DuplicateRegistrationSharesStage`) produce one node whose declaration is the union of their reads, writes, `after` and `before`; a lane mismatch is an error.

### 6.2 Builder (**Proposal**)

```cpp
struct GraphError {
	enum class Kind : u8 { eUnknownStage, eDuplicateStage, eLaneMismatch, eCycle, eConflict };
	Kind kind;
	Vector<string> stages;   // the cycle in order, the two conflicting stages, or the one offender
};

[[nodiscard]] Result<Graph, GraphError> build(std::span<const StageDecl> decls_);
```

Build steps, in order; the first error returns.

1. Index names; a repeated name is `eDuplicateStage` (the union of 6.1 happens before build, in `CompositePipeline`, so a duplicate here is a bug).
2. Resolve every `after` and `before` name; unknown is `eUnknownStage` on either side. A `before` entry `x before y` becomes the edge `x → y`, the same as `y after x`; from here on there is one edge set.
3. Topological sort (Kahn). Ties are broken by stage name so the order is the same whatever the registration order. Remaining nodes form a cycle: report it as `eCycle` with the nodes of one cycle in edge order.
4. Reachability: one bitset per node (`std::bitset<128>`; `registerStage` already asserts the slot index is at most 127). `reach[a]` holds every node after `a`, transitively.
5. Conflict check: for every unordered pair `(a, b)` with neither `reach[a][b]` nor `reach[b][a]`: if `writes(a) ∩ (reads(b) ∪ writes(b)) ≠ ∅` or the mirror, report `eConflict` with both names and the key. Read-read overlap is fine.
6. Transitive reduction on the edge set (drop `a → c` when some `b ∈ successors(a)`, `b ≠ c`, has `reach[b][c]`; `reach` is computed in step 4, before any edge is dropped). This is the empty `optimizeDependencies()` done; it only shrinks the per-frame counting work and never changes the order.
7. Emit `Graph { nodes: Vector<Node { name, lane, predecessors: u16, successors: Vector<u16> }>, order: Vector<u16> }`. The builder knows no slots; the runner maps a node to its slot through the registered stage (`registerStage` assigns slots, `CompositePipeline.cpp:100-112`). `predecessors` and `successors` are both counted on the reduced edge set of step 6; a count from the unreduced set would leave a node waiting for a decrement that never comes.

What the check proves, and what it does not: a pass means no two stages that may overlap touch the same declared state. It does not mean the declared order is the right one (`RenderTick before SceneUpdatePostPhysics` passes as readily as the reverse), and it does not mean the declarations are complete: a stage that touches state it did not declare passes. The order is the author's; the declarations are checked by the W02.6 state-hash harness, which is why every relaxation in W02.5 runs serial against parallel.

`GraphError` converts to a `Diagnostic` with one function once W05.1 lands; until then `CompositePipeline::setup()` logs it and asserts. Today the cross-pipeline lookups `assertrt` and the resolver throws `std::runtime_error("")` (`CompositePipeline.cpp:391, 584`); no caller catches it, so the throw goes.

### 6.3 Runner (**Proposal**)

`CompositePipeline` keeps its name and public surface (`setup`, `start`, `stop`, `destroy`, `addPipeline`, `removePipeline`, the `StageRegister` interface) and replaces its body:

- `setup()`: mount every pipeline, collect `decl()` from every `PipelineStage`, merge by name (6.1), `build`, keep the `Graph`; create one `CompositeSlot` per node as today.
- `start()`: `staticDispatch` once per stage into its slot, as today (`prepareSlots`). Behaviour unchanged: the scene stages create one repetitive task per universe context that exists at start, and a context added later gets none. That gap is older than this design and belongs to the universe and actor work; it is noted in section 11.
- Frame start: every node's `pending` counter is reset to its predecessor count, `remaining` is set to the node count, and every node with zero predecessors is dispatched. The reset runs on the worker that completed the last node of the previous frame, when no other node is in flight, so it needs no lock.
- Dispatch of a node: `dynamicDispatch` into its slot, then `submit()` pushes the slot's tasks, each stamped with the node's lane mask (6.4). A node with no tasks keeps pushing today's dummy task. Reason: completion runs on the completing task's fiber (section 2), so an inline completion would recurse `complete → dispatch → complete` through every consecutive empty node on a fiber stack whose commit is the open Q02.3, and a graph of only empty nodes would never return to the worker loop; the dummy is the yield point that keeps `complete` one level deep. One extra task per frame for `TickEnd` is the price.
- Completion of a slot (last task signal): for every successor, decrement `pending`; zero dispatches it. Decrement `remaining`; zero is the frame end: if stopping, set the stop signal, else start the next frame. Completion runs on whichever worker finished the last task, so `pending` and `remaining` are atomics and a successor is dispatched by exactly the decrement that reached zero; the frame restart happens on the one completion that reached zero `remaining`. Every completion decrement (`_signals`, `pending`, `remaining`) is `acq_rel`: the decrement that reaches zero runs the successor, which reads what every predecessor task wrote on other workers. Today's `release` (`CompositeSlot.cpp:92`) is a one-worker artefact and goes. The order inside `complete` is successors first, then `remaining`: a node's successors cannot complete before it, so `remaining` cannot reach zero early either way, but the successor-first order keeps the frame-end branch the last thing a frame does.
- Ageing: `_schedule->tick()` stays where it is, after every completion (non-goal; 6.4 says why).
- `stop()`: sets `_stopping`, waits on `_stopped` as today. The frame-end branch reads `_stopping` once; a `stop()` that lands after that read waits for one more frame. Both engines call `stop()` from an `exec`'d task (section 2), so the wait parks a fiber and the worker keeps running the frame.
- `maxInFlight` (**Proposal**): a runner setting, default unbounded, set to 1 by the W02.5 serial-versus-parallel check and by W02.6. With 1, dispatch pulls the next ready node in topological order instead of fanning out.
- Batch tasks keep counting as one signal: `BatchTask` has no part count (section 2), and adding one touches `Task`, `Worker` and the completion path, which is a separate, model-checked change. The slot's `TODO` comment goes; a batch is one task until the task model grows.
- `pushTask` (dynamic enqueue through `Scheduler::execOnStage`) enqueues into the slot's dynamic list under the slot's existing spin mutex, for the stage's next dispatch; `submit()` counts and pushes under the same mutex, so a task lands either in this dispatch or the next, never half-counted. If the stage is in flight the task runs next frame. No caller exists today; the behaviour is defined so the first one has a contract.

No new waitable is needed: the counters are plain atomics (`pending`, `remaining`, the slot's signal count), reset per frame, never waited on; `stop()` keeps its `Signal`.

**Workers (Proposal, for the owner)**: the `workers_ = 1uL` override in `CompScheduler::setup` means nothing has ever run on two workers. With one worker, fan-out is fiber interleaving and the W02.5 "parallel where the sets allow" check measures nothing. W02.5 lifts the override (auto count by default, the existing `USE_WORKER_COUNT` path to force a number, 1 for the serial check) as its own task with a reentrancy pass over `dispatch`, `complete`, `submit` and `stop`, and runs the editor on it. Until the owner says yes, the plan keeps that task last and the editor default at 1. Recorded as follow-up question Q02.7 on the work page. The runner above is written for N workers regardless, so lifting the override later changes no runner code, only the test engine's worker count. Q02.7 was answered yes and the override is gone. The auto count itself (`max(hardware_concurrency() - 1, 1)`, logical processors, plus a critical and an IO worker split whose masks `FifoWorkSet::pop` ignores) is replaced by the worker policy of Q02.9, chunk W02.8: idle workers park, the count follows physical cores minus the threads that really run hot, the `eIO` worker mask goes because IO belongs to the affine IO thread, latency-critical affine threads get OS priority instead of a reserved core, and the count comes from `Engine.Config`.

### 6.4 Lanes (**Proposal**)

| Lane | `Schedule` work set | Who |
|---|---|---|
| `eCritical` | `TaskMask::eCritical` | Frame stages on the critical path: timing, input, physics, render, housekeeping |
| `eNormal` | `TaskMask::eNormal` | Frame stages off the critical path, `exec`'d engine work |
| `eBackground` | `TaskMask::eLower` | Streaming decode, navmesh builds, imports; never a frame stage |

How a task reaches the set: `Schedule::push(task)` reads the task's mask, and stage tasks are all created `eNormal`. A push overload that takes the set as an argument does not work: a task that yields or parks is re-pushed with `task->mask()` (`Worker.cpp:189-191`, `Park.cpp:46`), so the lane would be lost at the first yield. **Proposal**: the lane is stamped on the task. `TaskDelegate::_mask` loses its `const` and gains a setter (the public `Heliogrim/Async/Task.hpp:87` already exposes `ref<TaskMask> mask()`); `CompositeSlot::staticEnqueue` and `dynamicEnqueue` set it to the node's lane mask, so every push of that task, first or re-push, lands in the lane's set. `Schedule::push` is unchanged. Tasks created elsewhere (`exec`) keep the mask they were made with. The mapping `Lane → TaskMask` lives in one function.

Ageing: `Schedule::tick()` promotes every set one step upward after every stage, so today a background task is critical after three stages and the lanes are labels that pick the starting set. **This chunk keeps that** (non-goal 7; Goal 5 says behaviour unchanged). The first draft of this page proposed `tick()` once per frame and no promotion of `eLower`. Checked against `Schedule::pop` (section 2) on the one worker that exists, that proposal does this: `complete` refills the critical set inline before the worker's next `pop`, so with a strict chain (section 8) the worker never sees an empty critical set between stages. An `eNormal` `exec`'d task (every editor action, asset load, and the engines' own `start()` and `stop()`) would then run only after two frame-start promotions, and an `eLower` task would never run until a stage task parks. That is not a label change; it is the editor's responsiveness. The change belongs to W02.5 "lanes" with a measurement and a second worker, recorded as Q02.8 on the work page; it is also in tension with Q02.2 (keep the global per-priority FIFO, measure before changing the queue policy).

The policy seam is the existing `ScheduleWorkSet` interface: a lag-aware policy for the background lane replaces `FifoWorkSet` for that one set and nothing else changes. `Lane` is the public word; `TaskMask` stays the internal one.

### 6.5 Archetype fit

The actor system wants component hooks scheduled per stage (actor-system section 3) and asks who declares read and write sets (its decision 3, open). This design supports both answers: an `ActorTickStage` declares `writes = { type_id<acs::Registry> }` today; when hooks register per component type, the stage's declaration can carry the union of the registered component types' keys (computed at mount, the spans then point at a `Vector` owned by the stage), and the conflict check (6.2 step 5) tells the two actor stages apart from the scene mirror at the component level. The relocation barrier (archetype section 9) is the `ActorHousekeeping` stage: it writes `Registry` and every scene system, so any stage that reads components and is unordered against it is reported.

## 7. Placement and tests

### 7.1 Placement (**Proposal**, deviates from the work page)

The work page places the builder in a new bundle `Engine.Scheduler.Graph`. That bundle would need `Engine.Scheduler` (tasks, `Schedule`, slots) and `CompScheduler` would need it back: a cycle. The builder goes in `Engine.Scheduler/Graph/{StageDecl.hpp, TaskGraph.{hpp,cpp}}` and the runner stays in `Engine.Scheduler/Pipeline/CompositePipeline.{hpp,cpp}`; `Composite/CompositeStage.hpp`, `CompositeDependency.hpp` and `StageDependency.hpp` are deleted. Tests go in `Engine.Scheduler.Test/TaskGraph.cpp` (builder, no engine) and the existing `CompositePipeline.cpp` (runner, through `TestSchedulerEngine`).

### 7.2 Tests

Builder (pure, no scheduler): unknown name in `after` and in `before`; duplicate; cycle of three reported in order; `x before y` builds the same graph as `y after x`; conflict on write-write and on read-write; no conflict on read-read; transitive reduction drops the redundant edge and `predecessors` matches `successors`; same `order` for two registration orders of the same declarations; 128 stages build; the seventeen rows of section 8 build, and the sixteen without Reflow build (the game engine's frame).

Runner (through `TestSchedulerEngine`, one worker, so "in flight" means interleaved fibers): a diamond `A → {B, C} → D` runs B and C with both in flight (B parks on a `Signal` that C sets, so the frame only completes if C was dispatched while B was parked); `maxInFlight = 1` runs the same graph in `order` (plain bodies: B waiting on C would deadlock in serial mode); two frames run back to back and each stage ran twice (the test thread calls `stop()` after D's second run; a body cannot, it would park its own fiber on the stop signal); `stop()` returns after the frame that was in flight and the test orders "stop requested" before "B released" through a flag the test polls (`isStopping()`), or the test is racy; `pushTask` during a stage's flight runs the task in the next frame (`Scheduler::execOnStage` reaches only the scheduler's own pipeline, `CompScheduler.cpp:192`, not a pipeline a test constructs); `tick()` still promotes every set (pins today's ageing, replaces the fenced `PriorityShifting`). Two runner checks are deterministic only without a worker and run on a bare `Schedule`, popped by hand (`CompScheduler::setup` starts an `eAll` worker that would steal the task): an empty stage queues exactly its dummy and does not complete inline (its successor is not queued until the dummy ran); a task enqueued into a stage declared `eBackground` carries `mask() == eLower` and is popped from the `eLower` set.

Fenced tests (W02.2 handed them here): the `#if FALSE` barrier runtime tests ordered tasks between named barriers; the runner tests above are their port, stage for barrier. `PriorityShifting` is replaced by the `tick()` test. Both blocks are deleted in the plan, each replacement named in the commit.

Engine: no test constructs `GameEngine` or `EditorEngine`, so this is a manual check the owner runs (editor starts, ticks, stays up, stops), as for W02.2 and W02.3; `Engine.Scheduler.Test` stays green (38 at PR #164, plus the above). The game engine cannot be checked by running: `Heliogrim.Main` is a library no executable links (section 2). Its sixteen-stage frame is pinned by the builder test (`GameFrameWithoutReflowBuilds`); that today's resolver asserts on it is read from `RenderScenePipeline.cpp:33`, not observed. A runnable game executable is the owner's call (section 11).

### 7.3 Model (**Decided**: the repository rule for atomics in `Engine.Scheduler`)

The runner's `pending` and `remaining` counters are a counting protocol across workers, so the `verifying-concurrency` skill applies: `CompositePipeline.tla` + `.cfg` beside `CompositePipeline.cpp`, PlusCal, one label per atomic step of `dispatch`, `complete` and the frame restart, N workers taking any ready node. Checks: no node dispatched twice in one frame, `remaining` reaches zero only after every node completed and is never below the count of unfinished nodes (a node marks itself done before its `remaining` decrement, so equality is false in that window and `>=` is the invariant), a frame that started completes or the pipeline stops (`~>` under weak fairness; the frame-end reset is its own label after the decrement, or `remaining = 0` is never a state and the property holds only through `stopped`), `CHECK_DEADLOCK TRUE` with the stopped state as the only terminal state; N = 3 workers on the diamond plus one empty node. Mutation: dispatching on a separate read of `pending` after the decrement (two workers both see zero) must fail the first invariant; resetting the counters before the last decrement must fail the second. Tier 2b (Relacy) stays pending like every other row of the skill's queue; the memory orders are marked unverified there. The stress test of tier 1 only exercises interleavings once the one-worker override is lifted, so it ships with that task.

## 8. Migration: every stage with its sets

Names are the existing constants. Lanes and edges keep today's order exactly; the "could relax" column names edges this design did not verify and leaves in place. Keys are `refl::ctid<T>()` of the named types; `scene::Scene` below means `scene::SceneBase`, `graphics::SceneManager` means `graphics::scene::RenderSceneManager`. Key rule (6.1): `Scene` covers the scene graph and every scene system; `PhysicsSceneSystem` is the one system with its own key because the physics stages mutate only it, and a stage that reaches it through the scene declares `Scene` as a read as well.

Sets of the live stages were read from their source (`TickTimingStage`, `InputTickStage`, the scene stages, the physics stages, `ReflowFlowStage`, `RenderTickStage`, `ActorHousekeepingStage`). The actor tick and physics-callback stages are stubs (`// TODO: Tick actor`, `[] static { return true; }`): their rows declare the sets the actor system's milestone 0 will need, so the order protects them from day one; nothing in them touches that state yet.

| Stage | Pipeline | Lane | Reads | Writes | Edges (today's, kept) | Could relax (unverified) |
|---|---|---|---|---|---|---|
| `::Core::TickBegin` (`TickTimingStage`) | Core | Critical | | `core::Timing` | | |
| `InputTick` (`InputTickStage`) | Input | Critical | | `input::Input` | after TickBegin | |
| `ActorTickPrePhysics` | Actor | Critical | `core::Timing`, `input::Input` | `acs::Registry` | after TickBegin, InputTick | |
| `SceneBroadcastPrePhysics` | Scene | Critical | `acs::Registry` | `scene::Scene` | after TickBegin, InputTick, ActorTickPrePhysics | |
| `SceneUpdatePrePhysics` | Scene | Critical | | `scene::Scene` | after SceneBroadcastPrePhysics | |
| `PhysicsTick` | Physics | Critical | `core::Timing`, `scene::Scene` | `physics::PhysicsSceneSystem` | after TickBegin, SceneUpdatePrePhysics | |
| `PhysicsReadback` | Physics | Critical | `scene::Scene`, `physics::PhysicsSceneSystem` | `acs::Registry` | after PhysicsTick | |
| `ActorPhysicsOverlap` | Actor | Normal | `physics::PhysicsSceneSystem` | `acs::Registry` | after PhysicsReadback, ActorTickPrePhysics | |
| `ActorPhysicsCollision` | Actor | Normal | `physics::PhysicsSceneSystem` | `acs::Registry` | after PhysicsReadback, ActorPhysicsOverlap | Overlap and Collision both write the registry; the chain stays until the actor system says the sets are disjoint |
| `ActorTickPostPhysics` | Actor | Critical | `core::Timing` | `acs::Registry` | after PhysicsReadback, ActorPhysicsCollision | |
| `SceneBroadcastPostPhysics` | Scene | Critical | `acs::Registry` | `scene::Scene` | after PhysicsTick, ActorTickPostPhysics, SceneUpdatePrePhysics | |
| `SceneUpdatePostPhysics` | Scene | Critical | | `scene::Scene` | after SceneBroadcastPostPhysics | |
| `::Reflow::Tick` (`ReflowFlowStage`) | Reflow | Critical | | `reflow::WindowManager` | after SceneUpdatePostPhysics; **before RenderTick** | Reflow reads no scene state and no timing that this chunk could find; W02.5 may drop the `after` edge after a check of the UI widgets that mirror scene data |
| `RenderTick` (`RenderTickStage`) | Graphics | Critical | `scene::Scene`, `reflow::WindowManager` | `graphics::SceneManager` | after SceneUpdatePostPhysics; **before ScenePostProcess** | |
| `ScenePostProcess` | Scene | Critical | | `scene::Scene` | after SceneUpdatePostPhysics | |
| `ActorHousekeeping` | Actor | Critical | | `acs::Registry`, `scene::Scene` | after ScenePostProcess, ActorTickPostPhysics | |
| `::Core::TickEnd` (`EmptyPipelineStage`) | Core | Critical | | | after ScenePostProcess, ActorHousekeeping | The "guarantee tick end is latest" hotfix is no longer load-bearing: the frame ends when every node completed (6.3) |

Two edges changed ends, not direction: `RenderTick after Reflow::Tick` became `Reflow::Tick before RenderTick`, and `ScenePostProcess after RenderTick` became `RenderTick before ScenePostProcess`, so the optional pipelines (Reflow, Graphics) own the edges that need them. The graph with all seven pipelines is identical to today's; with Reflow absent (the game engine, section 2) it builds, where today's resolver asserts. The Core pipeline's own `TickBegin → TickEnd` chain edge is implied transitively and not listed.

Observations from the table, for W02.5:

- With the kept edges the frame is a strict chain: every node has exactly one ready successor, so the engine frame never fans out and only the synthetic diamond test does. The conflict check is therefore vacuous on the migrated frame (no unordered pair exists) and earns its keep only when an edge is relaxed. Parallelism comes from relaxing edges the sets prove safe, one at a time, with the serial hash check. The first candidates: `Reflow::Tick after SceneUpdatePostPhysics` (Reflow touches no scene key, so it could run from `TickBegin` alongside the actor and physics chain) and `InputTick after TickBegin` (Input reads no timing).
- `Scene` is one key for all scene systems. Splitting it per system (`RenderSceneSystem`, `PhysicsSceneSystem`, later audio) is the first relaxation worth trying: broadcast and update already pass flags per phase. The key rule above applies to every split.
- `isSkippable()` is removed; nothing reads it.

### 8.1 Target stages from the engine loop (W02.11, **Proposal**, 2026-11-28)

The rows below add the stages decided in the engine loop exploration (5.1d, 5.2c, 5.2k, 5.2l) to the table above. They are declarations only: each lands with its system, and no row changes the migrated frame before then. "Graph" names the two subgraphs of 5.1: **step** runs once per simulation step (variable mode is one step), **frame** once per frame. The runner for two rates is not part of this design; it belongs to the loop chunk that follows W02.11.

New keys (placeholders until the types exist; each needs its `access_resource` specialisation in `AccessResources.hpp`). They are separate roots, not sub-parts of `PhysicsSceneSystem` or `acs::Registry`, so that drains and producers do not conflict with the physics tick or with every registry writer:

| Key | Holds | Decided in |
|---|---|---|
| `physics::PhysicsInput` | BodyID-keyed impulses, kinematic and motor targets for the next tick | 5.2k, 5.2l (input flush) |
| `physics::PhysicsEvents` | the sorted contact batch of the last step | 5.2k |
| `animation::PoseBuffers` | local and model-space poses, root motion deltas | 5.2i, 5.2l |
| `animation::AnimationEvents` | the sorted notify batch of the step | 5.2l |
| `character::AgentSolver` | agent capsules, drives, contact multipliers, frame membership | 5.2l |
| `graphics::RenderPatchQueue` | value patches into the render replica (transforms, bone palettes) | 5.2a, 5.2l |
| `network::ActionOutbox` | action events and T0 acks flushed inside the step | 5.2c |
| `network::NetworkReplica` | the quantised replica patched at the end of the step | 5.2c |

| Stage | Graph | Lane | Reads | Writes | Edges | Notes |
|---|---|---|---|---|---|---|
| `ActorTickPrePhysics` (changed) | step | Critical | `core::Timing`, `input::Input` | `acs::Registry`, `physics::PhysicsInput`, `network::ActionOutbox` | as today | input is the step's timestamped slice (5.1c); impulses go through the node API into the accumulator |
| `SceneBroadcastPrePhysics`, `SceneUpdatePrePhysics` | step | Critical | as today | as today | as today | broadcast seals the epoch (5.2d) |
| `AnimationEvaluate` (A1) | step | Critical | `core::Timing`, `acs::Registry`, `scene::Scene` | `animation::PoseBuffers`, `animation::AnimationEvents`, `physics::PhysicsInput` | after SceneUpdatePrePhysics | kinematic and motor targets into the accumulator |
| `CharacterMove` (C1) | step | Critical | `core::Timing`, `acs::Registry`, `scene::Scene`, `animation::PoseBuffers` | `character::AgentSolver`, `physics::PhysicsInput`, `physics::PhysicsSceneSystem` | after AnimationEvaluate | backend sweeps read the physics scene; inner bodies are written, so the whole physics key is a write |
| `PhysicsInputFlush` | step | Critical | | `physics::PhysicsInput`, `physics::PhysicsSceneSystem` | after CharacterMove | sums per body in (BodyID, writer) order, applies, clears |
| `PhysicsTick` (changed) | step | Critical | `core::Timing`, `scene::Scene` | `physics::PhysicsSceneSystem` | after PhysicsInputFlush (was after SceneUpdatePrePhysics) | |
| `PhysicsReadback` (changed) | step | Critical | `scene::Scene`, `physics::PhysicsSceneSystem`, `character::AgentSolver` | `acs::Registry`, `physics::PhysicsEvents` | after PhysicsTick | publishes body and character transforms through the node API and the sorted event batch |
| `AnimationOverride` (A2) | step | Critical | `physics::PhysicsSceneSystem`, `scene::Scene` | `animation::PoseBuffers` | after PhysicsReadback | ragdoll blend, then IK |
| `SocketSync` (A3) | step | Critical | `animation::PoseBuffers` | `acs::Registry` | after AnimationOverride; before ActorPhysicsOverlap | see note 1 |
| `ActorPhysicsOverlap`, `ActorPhysicsCollision` (changed) | step | Normal | `physics::PhysicsEvents` (was `physics::PhysicsSceneSystem`) | `acs::Registry`, `physics::PhysicsInput` | as today, plus after SocketSync | drain the batch; impulses for the next step |
| `ActorTickPostPhysics` (changed) | step | Critical | `core::Timing`, `physics::PhysicsEvents`, `animation::AnimationEvents` | `acs::Registry`, `physics::PhysicsInput`, `network::ActionOutbox` | as today | animation parameters set here take effect next step |
| `SceneBroadcastPostPhysics` (changed) | step | Critical | `acs::Registry`, `animation::PoseBuffers` | `scene::Scene`, `graphics::RenderPatchQueue` | as today | pose patches with transforms; skipped instances send nothing |
| `NetworkReplicaPatch` | step | Normal | `scene::Scene`, `network::ActionOutbox` | `network::NetworkReplica` | after SceneUpdatePostPhysics | marks are step numbers (5.2c); server and listen builds only |
| `RenderTick` (changed) | frame | Critical | `reflow::WindowManager`, `graphics::RenderPatchQueue` | `graphics::SceneManager` | as today | drains the patches of all steps since the last frame, interpolates with the frame's alpha |

Notes:

1. **SocketSync and the registry key.** 5.2l places A2 parallel to the event drain. With one `acs::Registry` key, A3 (writes socket-attached locals) and the drain stages (write the registry) conflict, so the builder needs an edge. A3 goes first, so overlap and collision handlers see this step's sockets, and that puts A2 in the chain before the drain. **Decided (owner, 2026-11-28)**: A3 before the drain, A2 in the chain until the split. The parallel slot returns when the registry key splits (for example a `scene::NodeLocals` sub-part written only through the node API), the same kind of split as the first relaxation above.
2. **C1 writes the physics key.** Inner bodies make C1 a writer of `physics::PhysicsSceneSystem`, so C1 and the input flush cannot overlap with anything else that touches physics. That is the intended order (5.2l) and costs nothing today.
3. **Server build.** `AnimationEvaluate` runs on the server pose only, `SceneBroadcastPostPhysics` writes no render patches without a render replica, and `RenderTick` does not exist (5.2l consequence 4). The declarations stay the same; the stages are not mounted.
4. **Audio push** drains `animation::AnimationEvents` and `physics::PhysicsEvents`; its row is added when W05.x defines the stage.

### 8.2 Relaxations (W02.11, **Proposal**, 2026-11-28)

Each row drops or moves one edge of 8 or 8.1, and the conflict check (6.2 step 5) must pass on the stages that become unordered. A pass proves only that the declared sets are disjoint (6.2, "what the check proves"). So every row also says what breaks if a stage touches more than it declares, and how that gets caught while the W02.6 hash harness is deferred.

**Event handler dispatch (owner direction, 2026-11-28).** Game developers will cause side effects in physics event handlers: they set values, move nodes, emit events, send messages, spawn. No rule can stop that, and deferring their writes into a command buffer gives "set, then read the old value" surprises. So no user code runs in an engine stage that runs alongside others:

1. **Records stay pair-keyed (5.2k).** Readback still merges the per-thread buffers and sorts by (kind, pair). The contact set (sleep, re-Added, tombstones) and the frame-rate consumers (audio, VFX, UI) need one record per contact, and Jolt reports pairs.
2. **Readback also builds a per-actor index** into the same batch: (actor handle, record index) entries, sorted by (actor, kind, pair), one range per actor. A contact between two actors has two entries; a body without an actor has none. It is part of the `physics::PhysicsEvents` key. The cost is one extra sort of up to 2N small entries, in the stage that already sorts (not measured).
3. **Handlers run at the start of `ActorTickPostPhysics`**, per actor: overlap handlers, then collision handlers, then the tick body, which keeps today's order. That stage already writes `acs::Registry`, `scene::NodeLocals`, `physics::PhysicsInput` and `network::ActionOutbox`, so handlers write immediately, under the same rules as any actor tick. Whether actors may write each other inside one parallel tick is the actor system's open question for every tick, not a new one.
4. **The stages `ActorPhysicsOverlap` and `ActorPhysicsCollision` are removed.** They are stubs today, so nothing moves. `SocketSync` changes from `before ActorPhysicsOverlap` to `before ActorTickPostPhysics`, so handlers see this step's sockets, as ruled in 8.1 note 1.
5. **Why the order is deterministic.** Across actors the order does not matter while actors do not write each other. Within one actor it does: with three hits in one step, the order of `onHit` calls decides "first hit wins", clamped health and the order of emitted events in the outbox. The server and a client bubble resimulation (5.2l) must replay the same order, or each correction triggers the next. Sorting by actor also keeps an actor's events together, so the handlers run with temporal locality on the actor's components.
6. **Not chosen**: a routing stage that writes per-actor inboxes (the same index, built by its own stage; useful only if the actor tick stops being per actor), and deferred command buffers for handler writes (read-your-writes surprise).

**Key split: `scene::NodeLocals`, a sub-part of `acs::Registry`.** It holds the parent links, local transforms and transform-group epoch marks of 5.2d and 5.2h. These live in the ACS chunks (`HierarchyComponent` in `Engine.ACS`), and the node API is their only writer (5.2h). Under the key rule (6.1):

- a stage that touches locals only through the node API declares `scene::NodeLocals` (getters read it, setters and `reparent` write it);
- a stage that touches component values other than locals declares `acs::Registry`;
- a stage that changes structure (spawn, destroy, relocation, component add or remove) moves the locals with the slot, so it declares both;
- after the split, a stage that declares `acs::Registry` alone may not call the node API. That is the condition that makes the two keys disjoint state. Type-level enforcement already exists for writes: the mutable `getLocalTransform()` goes (5.2h). Reads need the check in Q-R2.

After the handler move, no edge of 8.1 needs the split: nothing runs alongside A2 and A3 any more (row 1). The split stays the declared shape for the first stage that needs it; the key itself is deferred until then.

Declarations per stage (reads R, writes W; "-" means the stage touches neither key):

| Stage | `acs::Registry` | `scene::NodeLocals` | Why |
|---|---|---|---|
| `ActorTickPrePhysics` | W | W | gameplay sets components and moves nodes |
| `SceneBroadcastPrePhysics`, `SceneBroadcastPostPhysics` | R | R | scan every change group, transforms included |
| `AnimationEvaluate` (A1) | R | R | parameters, and the world transform for LOD |
| `CharacterMove` (C1) | R | R | drives, character positions and their frames |
| `PhysicsReadback` | - (was W) | W | publishes body and character transforms through the node API only |
| `AnimationOverride` (A2) | - | R | IK needs the character's world transform |
| `SocketSync` (A3) | - (was W) | W | writes the locals of socket-attached nodes |
| `ActorPhysicsOverlap`, `ActorPhysicsCollision` | removed | removed | handlers run in `ActorTickPostPhysics` (dispatch above) |
| `ActorTickPostPhysics` | W | W | gameplay tick plus the overlap and collision handlers |
| `NetworkReplicaPatch` | R | R | replicated gameplay state and locals (replaces its `scene::Scene` read for these) |
| `ActorHousekeeping` | W | W | relocation moves locals |
| `::Reflow::Tick`, `InputTick` | W | W | found in code, see rows 2 and 3 |
| `RenderTick` (8) | check | check | today's render reads the camera actor; 8.1's patch path removes the read |
| every other stage | - | - | |

| # | Edge | Sets of the stages that become unordered | Verdict | Check |
|---|---|---|---|---|
| 1 | `SocketSync before ActorPhysicsOverlap` becomes `SocketSync before ActorTickPostPhysics`; the drain stages are removed (dispatch above). Result: `PhysicsReadback → A2 → A3 → ActorTickPostPhysics` | Nothing is unordered: A2 and A3 are a chain and the handlers run in the post-physics tick. First draft (superseded): A2 and A3 alongside the drain, safe only if handlers never touched nodes, which cannot be guaranteed | **Resolved by moving the handlers, not by the key split.** A2's parallel slot from 5.2l is moot: no stage is left to run beside it. The parallelism sits inside A2 (IK per character) and inside the post-physics tick (per actor). Breaks if a user handler is registered somewhere else that runs beside A3 | Builder test: the 8.1 rows without the drain stages build. Handler order test: one actor, three contacts in one step, handler log equals the (kind, pair) order under 8 shuffle seeds and 2 registration orders |
| 2 | `::Reflow::Tick after SceneUpdatePostPhysics` dropped | Declared: W `WindowManager`. In code: `ReflowEngine::tick` calls `Widget::tick`, and `Viewport::tick` → `updateCameraWithCtrl` reads `core::Timing::getDeltaTime()` and writes the camera actor's local transform through the mutable `getLocalTransform()` (`Editor.UI/Widget/Viewport/Viewport.cpp`). `DataWatcher::tick` runs every bound `DataAttribute` query, which may read any state | **Not safe; keep the edge.** The declaration is incomplete. With the true set (R `Timing`, W `Registry`, `NodeLocals`), dropping the edge gives `eConflict` with the whole actor and physics chain, so the builder already refuses it. If the edge were dropped with today's declaration, the camera write would race readback and the actor ticks, and a binding query would read actor state mid-tick (a relocation in housekeeping is a use after move) | Fix the declaration first (Q-R3). The relaxation comes back when camera control goes through input and the actor tick, and bindings read the scene through a UI replica (patches, as 5.2a), not live state |
| 3 | `InputTick after TickBegin` dropped (both become roots) | TickBegin W `Timing`. `Input::tick` emits buffered events inline (`Engine.Input/Input.cpp:72`), so listeners run inside the stage: UI routing (W `WindowManager`), `Viewport::invokeOnMouseMove` (W the camera's locals), resize (swapchain rebuild). No listener reads `Timing`: the only `Timing::` use in `Editor.UI` and `Engine.Reflow*` is `updateCameraWithCtrl`, which runs in the Reflow tick, not in a handler | **Safe**, gain near zero (TickBegin is a clock read). Do it together with the declaration fix: InputTick W `Input`, `WindowManager`, `Registry`, `NodeLocals`. Breaks if a listener starts reading `Timing`: a delta from this frame or the last, which differs between runs | Builder test: InputTick and TickBegin unordered, no conflict. Shuffle test: scripted mouse moves, camera locals equal across seeds. A listener that reads `Timing` is caught in review (it shows up in the grep above) |
| 4 | `scene::Scene` split per scene system (`RenderSceneSystem`; `PhysicsSceneSystem` already has its own key) | After 8.1, `RenderTick` reads `RenderPatchQueue`, not `Scene`. Every `Scene` writer (broadcasts, updates, `ScenePostProcess`, `ActorHousekeeping`) sits on the chain, and the readers (A1, C1, physics, A2, network patch) are ordered against them | **Defer.** No edge of 8.1 opens with the split. Only pair it could open: `NetworkReplicaPatch` ∥ `ScenePostProcess`, if post-process writes only the render system | None until a row needs it |
| 5 | `ActorPhysicsOverlap → ActorPhysicsCollision` | Both stages are removed (dispatch above) | **Gone.** Overlap before collision is now the loop order inside each actor's post-physics tick | Covered by row 1's handler order test |
| 6 | Correction to 8.1: `NetworkReplicaPatch` gets `before ScenePostProcess` | It reads `Scene` and is ordered only `after SceneUpdatePostPhysics`. `ScenePostProcess` and `ActorHousekeeping` write `Scene` and are unordered against it, so 8.1 as written fails the build with `eConflict` | **Add the edge.** Housekeeping then follows it transitively | Builder test: the 8.1 rows build (they do not today) |

**Shuffled serial order (exploration 5.4).** The runner's `maxInFlight = 1` (6.3) runs ready nodes in topological order. A test-only `shuffleSeed` instead picks among the ready nodes in a seeded permutation. That reorders exactly the unordered pairs, which are the relaxed edges. Each row's scenario runs under several seeds and compares only the outputs that scenario owns (handler logs, node locals), not a whole-state hash. What it catches: a stage that reads state an unordered stage writes, whenever the scenario makes the value differ. What it misses: data races (runs are serial; the conflict check covers declared keys only), and undeclared access the scenario does not exercise. For `NodeLocals`, the node API assert (Q-R2) closes that gap without a scenario.

**Owner questions (W02.11, 2026-11-28).**

- **Q-R1: event handlers do not touch nodes.** **Answered (owner, 2026-11-28)**: cannot be guaranteed; game developers will cause side effects. Replaced by the handler dispatch above, documented as the current approach.
- **Q-R2: the node API checks the stage's declaration in debug builds.**
  - What: each stage task carries its `StageDecl`. The node API's getters assert that the stage declares `NodeLocals` as a read, and its setters as a write. Release builds skip the check.
  - Recommendation: yes, for this key only.
  - Why: W02.6 is deferred and 6.1 defers checked access until the hash check reports misses. The node API is already the one choke point (5.2h), so the check costs one thread-local compare. It is the safety net for user code that stashes a pointer and writes from a stage that did not declare the write, for example a handler registered outside the post-physics tick. Other keys stay unchecked.
- **Q-R3: fix the Reflow and Input declarations on master.**
  - What: `ReflowFlowStage::decl()` gets R `Timing` and W `Registry`, `NodeLocals`. `InputTickStage::decl()` gets W `WindowManager`, `Registry`, `NodeLocals`, plus a debt note on the camera's mutable `getLocalTransform()`.
  - Recommendation: file it as an issue now, as its own atomic change.
  - Why: the declarations live in code today (`decl()` landed) and understate what the stages touch, so any future relaxation near them is checked against wrong sets. The camera move into the actor path is the editor's call (W43).
- **Q-R4: an append access mode in the builder.** **Withdrawn (2026-11-28)**: its only use was row 5, which the handler move removed. Record it again if two accumulator writers ever need to run alongside each other.

**Review of the handler dispatch (fresh Fable agent, 2026-11-28; findings checked against code and pages where marked).** Not yet applied; the dispatch above stays the documented approach until the owner rules on Q-R5.

1. **Cross-actor writes in a parallel tick** (severe). A contact handler acts on the other side (`onHit(other)`). Run inside the per-actor post-physics tick, `A.onHit(B)` and `B.onHit(A)` can run on two workers while B's tick body runs. That is a data race the builder cannot see (one stage, one key). It also makes the dispatch depend on the open cross-actor question (actor-system 4.4, W02.18). The determinism of point 5 only holds "while actors do not write each other", and contact handlers are the case where they do.
2. **Spawn and destroy from handlers.** `docs/systems/actors.md`: "Not thread-safe ... Spawn, mount and destroy from one place at a time" [checked]. `ActorTickStagePostPhysics.cpp` iterates `level->getActors()` [checked]. A handler that destroys another actor (pickup, projectile) during the parallel tick runs code on a destroyed object, or changes the list being iterated.
3. **The sort key is not stable across machines.** Actor handles and BodyIDs differ between server and client, and a bubble holds a subset. Sorting by kind first also loses enter/exit causality when one pair has Removed and Added in one step. Handlers inside a bubble resimulation are undefined (repeated sends, spawns, sounds). `actor-system.md` 8.4 records "no ordering guarantee" for actor events [checked]; the within-actor order of point 5 contradicts it unless scoped.
4. **Shared sinks.** The `PhysicsInput` accumulator ("dense per-body array", 5.2k) and `network::ActionOutbox` are not safe for writers on several workers without per-thread records and a stable sort.
5. **Identity gaps.** Dynamic actors have no handle (`actors.md`: "`Universe::addActor` returns `None` for dynamic actors" [checked]), so they would get no events. Not yet defined: self-contacts of multi-body actors, per-component hooks, characters (C1 and agent-solver contacts are not Jolt contacts and 8.1 lets no character stage write `PhysicsEvents`), and listeners that are not actors (game mode, damage system, terrain hits).
6. **Stale or vacuous parts of 8.2.** Row 1's shuffle test reorders unordered stages, and none exist, so it must instead shuffle buffer merge order, worker count and actor iteration order. `ActorTickStagePostPhysics::decl()` has `after ActorPhysicsCollision` [checked], so removing the stages also changes that edge and `ActorPipeline::mount`. 5.2k step 3, the 5.2l A2 row and exploration section 6 still describe the drain. Point 3 names `scene::NodeLocals`, which this section defers.
7. **The per-actor index exists only because handlers moved into the tick.**

Alternative it proposes: one serial drain stage, `ActorPhysicsEvents`, after A3 and before `ActorTickPostPhysics`. It walks the pair-sorted batch and calls both sides' handlers, with immediate writes, read-your-writes and cross-actor access allowed, and spawn and destroy legal because the stage runs alone. The chain is the same as the dispatch above, and it needs no per-actor index. Parallel later by contact island (union-find over pairs keeps both sides on one worker). Precedent: Unity runs its physics callbacks inside the physics step, not interleaved with `Update` [verified by the agent, Unity execution-order manual].

My assessment: findings 1 and 2 are correct and outweigh the dispatch's gain. The owner's requirement (handlers may cause any side effect) is met better by a serial stage than by the parallel tick. Findings 3 to 6 apply to either placement.

- **Q-R5: serial drain stage instead of handlers in the tick.**
  - What: replace the dispatch above with one serial `ActorPhysicsEvents` stage after A3 and before the post-physics tick. Handlers write immediately and may touch other actors, spawn and destroy. Drop the per-actor index. Island-parallel only after measurement.
  - Recommendation: yes.
  - Why: same chain, less machinery, and no data race between handlers of the two sides of a contact. The cost is one serial stage; handlers are sparse.
- **Q-R6: determinism scope for handlers.**
  - What: promise the same order on one machine (sort by a replicated-stable id where one exists, else handle). Keep per-pair event order (coalesce Removed and Added per step at readback), not kind-major. Do not run handlers in a client bubble resimulation; it replays movement and contacts only.
  - Recommendation: yes.
  - Why: server and client cannot share handle order, and replaying side effects in a resimulation would duplicate them.

**What the serial drain still has to define (second Fable session, 2026-11-28).** Nothing here is applied; the dispatch above stays the documented approach until the owner rules. Stage declarations were re-read on master `7efe6d406`.

1. **Serial is what the owner's requirement means, not a third option.** The survey in actor-system 4.4 found that immediate cross-object writes exist only where one thread runs in one order, and that every parallel engine defers. Deferral is ruled out for handlers (Q-R1). So handlers need a place in the step with one thread and one order, and the drain stage is that place. It decides nothing for the actor ticks: 4.4 (W02.18) stays open. Today's tick stages are one task that walks `level->getActors()` in order, so the parallel tick is the intent, not the code.
2. **Island-parallel is opt-in, never the default.** A handler with arbitrary side effects may write outside its contact island: a score, the game mode, a spawner, a third actor. Islands protect only the two sides of a contact. A parallel drain is therefore only possible for handlers that declare "touches the two sides only"; all others stay serial. This corrects "parallel later by contact island" above. The serial cost is handlers per step times handler time, bounded by the record cap of 5.2k (a) 7, and is measured before anything is made parallel.
3. **Destroy needs a rule even when the stage runs alone.** An archetype actor is destroyed at once and its destructors run (`docs/systems/actors.md`, Destroy). Three cases:
    - a projectile destroys itself inside its own `onHit`, so `this` dies under the running handler;
    - A's handler destroys B before B's handler for the same record has run;
    - later records of the batch still name B. Only this case is covered today: the handle is invalid and the record is skipped (5.2k (a) 3).

    Proposal: inside the drain, destroy releases the handle and unmounts at once, and runs the destructors and retires the slot at the end of the stage. Then refs resolve to `None` right away (read-your-writes for "is it gone"), later records and B's side of the same record are skipped by the existing rule, and a running handler never loses its object. Two players that touch one pickup in the same step get one grant, without a check in user code. Unity defers the whole destroy, so both handlers still run there: "Actual object destruction is always delayed until after the current Update loop, but always happens before rendering" (`Object.Destroy`, scripting reference) [verified]. Unreal is closer to the proposal as far as remembered (`Destroy` ends play and removes the actor from the level at once, memory goes at garbage collection), but the lifecycle pages could not be fetched [not verified].
4. **Spawn needs no rule.** `SpawnActors` allocates in the level's space and queues the components; the post-physics broadcast of the same step commits them. A spawned actor is ticked in this step's post-physics tick and its body exists in physics from the next step.
5. **Declared set.** The drain runs the same user code as the tick, so both rows carry the same set: R `core::Timing`, `physics::PhysicsEvents`, `physics::PhysicsSceneSystem` (queries), `scene::Scene`; W `acs::Registry`, `physics::PhysicsInput`, `network::ActionOutbox`. Both sit on the chain, so the wide set costs nothing. The tick row of 8.1 lacks the two scene reads today.
6. **Animation notifies are the same case.** 5.2l consequence 3 lets gameplay drain `animation::AnimationEvents` in the post-physics tick. A notify handler is user code with the same side effects (an attack window damages another actor, a footstep spawns a decal), so in a parallel tick it has findings 1 and 2 as well. One serial stage should drain both batches: physics events first, then notifies (Q-R8).
7. **Identity (finding 5), proposals for the builder:**
    - The listener is the body that opted in (5.2k (c)), addressed as handle plus component offset (`ComponentRef`). The call goes to the component's hook, which forwards to the owning actor by default.
    - Dynamic actors have no handle and get no events. That is a stated limit until they have handles.
    - A record whose two bodies belong to one actor is delivered once, with both components.
    - Characters need no new edge: `PhysicsReadback` already reads `character::AgentSolver` and writes `physics::PhysicsEvents` (8.1), so it merges C1 sweep contacts and agent-solver contacts into the same batch as the same record. This corrects finding 5. Agent-against-agent contacts are opt-in like bodies, or a formation floods the batch.
    - Listeners that are not actors (game mode, damage system, terrain) can subscribe by filter and are called per record after the two sides, because the stage is serial. Deferred until the first consumer.
8. **Shared sinks (finding 4) leave the drain's scope.** The drain is one writer in batch order, so its part of the accumulator and the outbox is deterministic. The writer on several workers that remains is the tick, which is 4.4 with the key of 4.3 (source handle plus per-source counter).
9. **Q-R6, details.**
    - Users get no order promise across pairs; actor-system 8.4 stays as it is. The implementation walks the sorted batch, so the same input gives the same order on one machine. Tests may rely on that, game code may not.
    - Within one pair, records keep the order in which they happened: the key becomes (pair, collision sub-step, kind). Jolt fires the Removed callbacks once per collision step (`FinalizeContactCacheAndCallContactPointRemovedCallbacks`, one job per step), and "during every 'collision step' in a PhysicsSystem::Update, you will receive at most one OnContactAdded/Persisted/Removed call per body/sub shape pair" (`ContactListener.h`) [verified]. So one pair has at most one record per sub-step, and an `Update` with several collision steps can carry several. Whether a pair removed in one sub-step can be added again in the next was not traced [not found].
    - A bubble resimulation runs no handlers. After it, the contact set is compared with the set from before the correction, and only the difference is emitted, once, in the next regular step. Otherwise Added and Removed no longer pair up.
10. **Q-R2 as written has no key.** `scene::NodeLocals` is deferred, so the assert checks `acs::Registry` until the split: node API getters need the stage to declare it as read or write, setters as write. The "current stage" must travel with the task, not with the thread, if a stage task can resume on another worker, and fan-out subtasks must inherit it. On master the assert would fire at once in `::Reflow::Tick` (declares W `WindowManager` only) and `InputTick` (declares W `Input` only), so Q-R3 lands first.

- **Q-R7: destroy inside the drain.**
  - What: destroy called from a handler releases the handle and unmounts at once; destructors and slot retire run at the end of the stage (point 3).
  - Recommendation: yes, and the same rule for a destroy inside an actor tick.
  - Why: a handler that destroys its own actor or the other side is the common case (projectile, pickup). At-once destruction runs code on a dead object; a fully deferred destroy makes user code check a pending flag to avoid double effects.
- **Q-R8: animation notifies in the same serial stage.**
  - What: the stage is named `ActorEvents`, not `ActorPhysicsEvents`, and drains the physics batch, then the notify batch. The post-physics tick no longer reads either batch.
  - Recommendation: yes.
  - Why: notify handlers are the same kind of user code. Leaving them in the tick keeps the problem this section removes for physics.

**Revision after owner pushback (2026-11-28, same session).** The owner's objections: a serial drain wastes what the parallel, buffered collection set up (Q-R5); immediate destroy creates an order where none is designed (Q-R7); no order promise for game code is right (Q-R6). They hold. The block above answered "where does the stage sit" and in passing fixed a contract ("handlers may write anything, at once") that only a serial loop can ever implement. Withdrawn from the block above: points 1, 2, 3 and 6, the third bullet of point 9, point 10, Q-R7 and Q-R8. **Proposal**, nothing accepted:

1. **Position and contract are two decisions.** The position stays: one event stage after A3 and before the post-physics tick, alone among stages. Open is what handler code may do inside it, and that decides how the stage runs internally.
2. **Pick two of three**: writes anywhere at once, parallel execution, no data races. Unity and Unreal give up parallel. ECS engines give up "at once". The split below gives up "anywhere", and only for the uncommon reach:

    | Reach of a handler | Semantics | How it is safe |
    |---|---|---|
    | Own actor and the other side of the contact | immediate, read-your-writes | the dispatch runs both sides of a pair on one worker, and no other pair with either actor at the same time |
    | Engine sinks: impulses, action events, audio, VFX | the call returns at once; the effect lands at the sink's drain | per-worker records; the sum commutes (accumulator) or the records are sorted by source handle plus per-source counter (actor-system 4.3) |
    | Spawn | the spawner gets a real actor at once and configures it; others see it after the barrier | create into a per-worker detached region, mount at the barrier (the create, configure, mount shape exists) |
    | Destroy | marked at once and queryable; executed at the barrier | point 5 |
    | Third actors and global state | the rule of actor-system 4.4, the same as in a tick | no new rule here; a handler registered as *exclusive* runs in a serial tail of the stage with the whole world writable |

    "Handlers will have side effects" stays true for every row. What is not offered is an untracked write to a third actor from a handler that runs alongside others, which is the same limit a parallel tick has.
3. **Pair-exclusive dispatch.** The batch is a graph: actors are vertices, records are edges. Bodies that did not opt in (terrain, statics) are data in the record, not vertices, so the ground does not join everything. The contract of row 1 allows three implementations, and the engine may change between them:
    - serial in batch order (first implementation, zero machinery);
    - per connected component (islands) in parallel;
    - by greedy edge colouring over the sorted batch: pairs of one colour share no actor and run in parallel, colour after colour. A formation of 400 agents is one island but needs only about as many colours as the highest contact count of one agent, so this is the form that scales in the heavy case.

    Cost and gain are not measured. The serial form is the baseline to measure against.
4. **Order (Q-R6).** No order is promised to game code, across pairs or within an actor (actor-system 8.4 unchanged). That is what makes the three forms of point 3 interchangeable. One guarantee remains, and it is a state rule, not an order: for one pair, a contact begins before it ends, and the two alternate. Jolt gives at most one record per pair per collision sub-step, so the sub-step index in the record is enough. Reproducible order on one machine is a property of the implementation for tests and replays, not a promise.
5. **Destroy is deferred to the barrier of the phase** (owner's reason, and Unity's). The set of live actors is frozen while user code of one phase runs: every actor that was alive at the start receives its events, whichever handler runs first. Otherwise "does B's handler run" depends on an order nobody designed and that point 4 refuses to promise. A destroyed actor carries a pending flag that anyone may read. Who wins a pickup that two players touch in one step is game state, not existence: the pickup's own handler runs once per pair, never in parallel with itself (row 1), sets "consumed" on itself and sees it on the second call. A game that wants a designed winner (the closest) collects in the handler and decides in its tick. The barrier is the end of the event stage and the end of each tick stage, which is the single barrier of actor-system 4.3. It also keeps the registry's structural paths on one thread.
6. **Animation notifies** are timeline markers on a clip that fire when playback crosses them: footstep, open and close of an attack window, play a sound, spawn an effect. A1 collects them (5.2l consequence 3). A notify has one receiver, the animated actor, so it needs no pair exclusivity. It runs with the actor's own code at the start of its post-physics tick, under the reach table above without row 1's "other side". No shared stage with the physics events is needed.
7. **Resimulation.** "No handlers in a resimulation" was too narrow: a handler that changes simulation state (a bounce pad, a slow field) must replay, or the replay diverges from the server and each correction triggers the next. Handlers follow whatever the bubble resimulation does with ticks. Outward effects already pass through engine sinks (row 2), and the sink drops a record whose key (step, source, counter) it has emitted before. Spawn and destroy inside a replay are W56.0's question, with the rest of the replay scope.
8. **Q-R2 is withdrawn.** It is the access check at a choke point that the owner rejected with W02.6 on 2026-11-13 (misses systems that work on registered caches and callbacks). Nothing technical blocks W02.6; it was deferred as cost above value, and its deterministic mode moved to W59.1. The builder's conflict check on agreed sets stays the only check for relaxations. A debug guard for *user* code (current pair or actor, checked on mutable resolve) is part of the 4.4 decision, not of this section.
9. **Q-R3 is filed**: [#273](https://github.com/Heliogrim/Heliogrim-Engine/issues/273).
10. **Not solved here: reading a third actor.** A handler or tick that only reads another actor still races with that actor's own writer in the same phase. Records carry the contact data (point, normal, velocities at contact), which covers the other side. For third actors the 4.4 blend ("own slot immediate" plus "read-only views of others") has the same gap, and it has to close there.

- **Q-R9: the handler contract of point 2.**
  - What: handlers write themselves and the other side at once, reach everything else through sinks, the barrier or the 4.4 rule, and may be registered as exclusive. The engine picks the dispatch form (point 3), serial first.
  - Recommendation: yes, as the contract. It replaces Q-R5.
  - Why: a contract that allows writes anywhere fixes the stage to one thread for good. This one costs nothing while the dispatch is serial and leaves islands and colouring open without touching game code.
- **Q-R10: existence is frozen per phase.**
  - What: destroy takes effect at the end of the event stage or tick stage that called it; spawned actors become visible to others there. It replaces Q-R7.
  - Recommendation: yes.
  - Why: point 5. It removes the order dependence and the thread-safety problem of the registry with one rule.

## 9. Layering seam (handed over from W02.2, section 10a)

`Engine.Async/Future/Schedule.hpp` hops continuations through `Engine::getEngine()->getScheduler()->exec`. Checked here: the fiber control block carries `ptr<Schedule> schedule`, so a `then` called on a fiber could capture it. But completions also come from affine threads (platform, IO) and from plain threads in tests, where no fiber exists, so the engine fallback stays and with it the `Engine.Core` include. A handle on the state would move the lookup without cutting the layer. **Proposal**: deferred; the cut needs `Engine.Async` to receive a scheduler handle at construction, which is W10 (layering) work. The `Engine.Accel.Lang → Engine.Async` link (for `FiberSharedMutex`) stays for the same reason.

## 10. Done when

- `TaskGraph::build` tests pass for every error kind, for `before`, and for order stability.
- The seventeen stages of section 8 are declared through `decl()`; `declareDependencies`, `_orderedStages`, `isSkippable`, `CompositeStage`, `CompositeDependency` and `StageDependency` are gone; the `#if FALSE` blocks in `test.cpp` are gone with their replacements named.
- The editor runs the migrated frame; the sixteen-stage game frame builds (`GameFrameWithoutReflowBuilds`); `Engine.Scheduler.Test`, `Heliogrim.Test` and the editor action tests stay green.
- `CompositePipeline.tla` passes at N = 3 with both mutations failing, and the skill's queue table has its row (section 7.3).
- `maxInFlight = 1` reproduces today's serial order; the diamond test shows two stages in flight.
- A task enqueued into a background stage carries the `eLower` mask; `tick()` behaves as today.
- Every completion decrement is `acq_rel`; no runner code changes when the worker count changes.
- Owner's manual editor run on the migrated frame; with the worker override lifted only if Q02.7 is answered yes.

## 11. Left to the builder and known gaps

- Exact span storage for `decl()` within the rule of 6.1 (function-local statics for names; a `Vector` on the stage when the keys are computed at mount).
- Bitset width if the 128-stage assert is lifted (a `Vector<u64>` row per node).
- Log format of `GraphError` until `Diagnostic` exists.
- Not this chunk: ageing and lane policy (Q02.8, W02.5); scene stages only see universe contexts that exist at `start()` (section 6.3); a batch task has no part count (section 2); `RenderTickStage` keeps a function-local `static` ring buffer that the conflict check cannot see (fine while there is one render task); `start()` after `stop()` would enqueue the static tasks a second time (`prepareSlots` has no guard), as today.
- Open for the owner: a headless role (S58) without Graphics drops `RenderTick`, which is the only stage that holds the frame against the GPU; nothing in this design paces a frame without it. Not a regression, but the first headless run will spin.
- Open for the owner: no executable links `Heliogrim.Main`, nothing constructs `GameEngine`, and `Heliogrim.Main` does not compile (section 2), so "the game engine starts" cannot be a check of this chunk. Fixing the one line and adding a game executable target is a separate chunk.

## 12. Decisions made in this document (for review)

1. `after` edges are authoritative; sets only check (6.1). No order is ever derived from registration order.
2. Access keys are made only through `AccessKey::of<T>()` from a closed set of registered root types; one key per touched state type, `Scene` kept as one key for now (6.1, 8). Hardened 2026-11-12 (Q02.10): no empty, raw or derived-type key compiles.
3. Conflicts, cycles and unknown names are startup errors through `Result<Graph, GraphError>` (6.2).
4. Topological ties break by name (6.2 step 3).
5. The builder lives inside `Engine.Scheduler`, not a new bundle (7.1).
6. `maxInFlight` is the serial switch W02.5 and W02.6 use (6.3).
7. Lanes map onto the existing priority work sets by stamping the task's mask at slot enqueue, because re-push after yield or park reads `task->mask()`; ageing is unchanged in this chunk and goes to W02.5 behind Q02.8 (6.4).
8. Batch tasks stay one signal; no part count in this chunk (6.3).
9. Today's edges are kept verbatim in the migration; two change the declaring end (`before`) so optional pipelines own them; relaxations belong to W02.5 (8).
10. The `Future::then` scheduler seam is deferred to the layering work; a fallback would keep the include (9).
11. Lifting the one-worker override is a W02.5 task gated on Q02.7 (6.3).
12. `StageDecl` carries `before` as well as `after`; both resolve to one edge set, unknown names on either side are errors (6.1, 6.2).
13. The dummy task for an empty stage stays: completion runs on the completing fiber and must not recurse (6.3).
14. Every completion decrement is `acq_rel`; the runner is written for N workers from the start (6.3).
15. The runner's counters get a TLA+ model beside the source, mutation-checked, per the repository rule; Relacy stays pending as for every primitive; the stress test ships with the worker-override task (7.3).
16. The game engine is not a check of this chunk: `Heliogrim.Main` is an unlinked library that does not compile; the sixteen-stage frame is pinned by a builder test instead (2, 7.2).
17. The worker auto-count is not tuned here; the worker policy (parking, count, no IO workers, OS priority, config) is W02.8 behind Q02.9 (6.3).
