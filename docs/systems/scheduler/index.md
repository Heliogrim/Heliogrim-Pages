# Fiber Scheduler

**Status**: <span class="hg-status accepted">implemented</span>
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) (`master`), 2026-12-05, for When to use it, Quick start, Concepts, Recipes, Reference, Debugging, the wake rule in the diagrams and the limits; the rest last verified at [`a7252c7f`](https://github.com/Heliogrim/Heliogrim-Engine/tree/a7252c7f1d4b86b25784025fa1cfabc633134350), the head of `feat/wip`, 2026-11-16, with the lane model (schedule, priorities, limits) re-checked at [`3317b186`](https://github.com/Heliogrim/Heliogrim-Engine/tree/3317b186a0eab16c84f3d1d8e73f47d862380d0e), 2026-11-19. On `master` since 2026-11-24.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Scheduler` (workers, fibers, the schedule, waitables, the frame runner), `Engine.Async` (fiber mutexes, lock types, promise and future), `Heliogrim/Async` (the public `hg::` surface).
**Related**: [fiber scheduler exploration](../../topics/concurrency-fibers/fiber-scheduler-exploration.md), [waitables design](../../topics/concurrency-fibers/scheduler-waitable-design.md), [promise and future design](../../topics/concurrency-fibers/promise-future-design.md), [worker policy design](../../topics/concurrency-fibers/worker-policy-design.md), [lane policy exploration](../../topics/concurrency-fibers/lane-policy-exploration.md), [lane policy design](../../topics/concurrency-fibers/lane-policy-design.md); PRs [#159](https://github.com/Heliogrim/Heliogrim-Engine/pull/159), [#165](https://github.com/Heliogrim/Heliogrim-Engine/pull/165), [#181](https://github.com/Heliogrim/Heliogrim-Engine/pull/181), [#185](https://github.com/Heliogrim/Heliogrim-Engine/pull/185).

This part has eight pages:

| Page | Read it when you want to |
|------|--------------------------|
| This overview | know what the scheduler is for and how the pieces fit |
| [Fibers and workers](fibers-and-workers.md) | submit a task, understand how a worker runs, parks and wakes, or change the worker count |
| [Lanes and priority](lanes.md) | choose a lane, make a long task cooperate with `checkpoint()`, understand the floor, the Frame reserve and the wait boost, or tune them |
| [Waitables and locks](waitables.md) | wait for something from a task without blocking a worker: `Signal`, `JoinCounter`, `FiberMutex`, `FiberSharedMutex`, the lock types |
| [Promise and future](futures.md) | hand a value from one task to another, chain work with `then`, or use `hg::async` / `hg::await` |
| [Affine threads](affine-threads.md) | run work that must stay on one OS thread (platform, IO) |
| [Task graph](task-graph.md) | declare a frame stage, or follow how the frame runner orders and dispatches stages |
| [Reference measurements](benchmarks.md) | compare a change against the recorded frame times (min, average, max, σ, p99 on 1, 3 and 20 workers) |

## Purpose

The engine runs almost all of its work as small tasks on a fixed set of worker threads. Every task runs on a fiber, so any function at any call depth can suspend itself (`hg::yield`, `hg::await`, a contended `FiberMutex`) without a coroutine signature, and the worker that ran it is free for other tasks at once.

The scheduler core provides:

- **Workers**: one OS thread per worker, converted to a fiber, each looping "pop a task, switch to its fiber, handle the result". Idle workers park in the kernel and use no CPU.
- **The schedule**: three global FIFO sets, one per lane (`Frame`, `Interactive`, `Background`), shared by every worker. Frame goes first; a floor per lower lane and a Frame reserve decide when lower work runs ([lanes](lanes.md)). No per-worker queues, no work stealing, no ageing.
- **Fibers**: a pool of Win32 fibers. A task keeps its fiber while it is suspended and gets it back when it is resumed, possibly on another worker thread.
- **Parking**: a waiter (fiber or plain thread) hangs its `ParkNode` on a waitable and stops; the completer puts it back into the schedule. No waiter is polled.
- **Waitables and locks**: `Signal`, `JoinCounter`, `FiberMutex`, `FiberSharedMutex`, built on parking, usable from fibers and plain threads alike.
- **Promise and future**: one shared state, continuations scheduled as tasks, failure in the type.

What it deliberately does not do: preempt a task, run a task on a chosen thread (that is an [affine thread](affine-threads.md)), time out a wait, or withdraw a parked waiter. A task that blocks the OS thread (a `std::mutex`, a blocking syscall) blocks its whole worker.

## When to use it

| Use the scheduler for | Use something else for |
|---|---|
| any engine or editor work that can run on any thread: a frame stage, a load step, an import, a fan-out over data | work that must stay on one OS thread (Win32 windows, OLE, the IO completion port): an [affine thread](affine-threads.md) |
| waiting for other work from inside a task: [waitables](waitables.md), [futures](futures.md), `hg::await` | a blocking third-party call that can take long: post it to an affine thread and await its future |
| splitting one job over the workers: `hg::parallelFor`, `hg::batch` ([fibers and workers](fibers-and-workers.md#recipes)) | a timed wait or a timeout: none exists; `delay` runs at once (see [limits](#limits-and-known-issues)) |
| code that runs every frame in a fixed order: a stage in the [task graph](task-graph.md) | work that may fall behind the frame: a lower [lane](lanes.md), outside the graph |

## Quick start

Split work over the workers and wait for it, from a task or a plain thread. `hg::parallelFor` runs one part on the caller and returns once every part has finished; `hg::batch` returns at once and is awaited later. From [`Engine.Async.Test/Batch.cpp` L41-L57](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Async.Test/Batch.cpp#L41-L57), trimmed (the test's gate and flags are left out):

```cpp
s_->exec(
	engine::scheduler::task::make_task(
		[state] {
			auto b = hg::batch(
				BatchCount { 32u },
				[state](const u16 index_, u16) {
					state->hits[index_].fetch_add(1uL);
				}
			);
			hg::await(b);   // parks this task's fiber, not the worker
		}
	)
);
```

Get one value back from a task, from [`Engine.Async.Test/Future.cpp` L483-L485](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Async.Test/Future.cpp#L483-L485), trimmed:

```cpp
auto f = async([] { return 7; });
EXPECT_EQ(await(std::move(f)).value(), 7);
```

Every call above needs a running engine with a scheduler: the free functions find it through the module slot `engine::Scheduler::get()`. In tests that is `SchedulerModule::structuredRuntimeTest(workers, fn)` from [`TestSchedulerEngine.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler.Test/TestSchedulerEngine.hpp#L106-L151).

## Where it sits

```hg-diagram
flowchart LR
    ENG["Editor / game engine<br/>(EditorEngine, GameEngine)"]
    CFG["Engine.Config<br/>SchedulerConfigProperty"]
    CODE["Engine and editor code<br/>exec, hg::async, await"]
    STG["Frame stages<br/>(*.Schedule bundles)"]
    AFF["Affine threads<br/>(platform, IO)"]
    subgraph SCHED ["Engine.Scheduler + Engine.Async"]
        CS["CompScheduler<br/>setup, exec, destroy"]
        SC["Schedule<br/>3 lane FIFOs, epoch"]
        WK["Workers<br/>N threads as fibers"]
        FP["FiberPool"]
        WT["Waitables, mutexes,<br/>FutureState"]
        CP["CompositePipeline<br/>(task graph runner)"]
    end
    CFG --> ENG --> CS
    CODE -->|"exec / make_task"| CS --> SC
    STG --> CP -->|"stage tasks"| SC
    AFF -->|"unpark, resolve"| WT
    SC --> WK
    FP --> WK
    WK -->|"park / unpark"| WT
    WT -->|"push resumed task"| SC
```

The engine creates a `CompScheduler` and calls `setup(workers, reserve, lanes)` during `init` with two config values and the `LanePolicyConfig` (`EditorEngine.cpp`, `GameEngine.cpp`), and later `finalize()`, which builds the frame runner's stage graph from the registered stages. From then on everything pushes into one `Schedule`: plain `exec` calls, the frame runner ([task graph](task-graph.md)) for each stage, `then` continuations of futures, and `unpark` for every waiter that is resumed. `destroy()` stops and joins the workers at shutdown.

## The big picture

```hg-diagram
flowchart TD
    PUSH["Schedule::push(task)<br/>queued +1, epoch +1,<br/>wake one if pusher is not a worker<br/>or the lane was empty"] --> SETS[("eFrame | eInteractive | eBackground")]
    SETS --> POP{"worker: pop<br/>floor turn, Frame,<br/>lower within the reserve"}
    POP -- "nothing takeable" --> PARK["WaitOnAddress(epoch),<br/>bounded by the next floor"]
    PARK --> POP
    POP -- "task" --> CAS["more takeable?<br/>wake two peers (cascade)"]
    CAS --> RUN["switch to the task's fiber"]
    RUN --> R{"fiber came back"}
    R -- "task finished" --> REL["fiber back to the pool"]
    R -- "plain yield" --> PUSH
    R -- "parked on a waitable" --> WAIT["fiber waits in a ParkQueue"]
    WAIT -- "unpark by completer" --> PUSH
```

Three rules carry the design:

1. **One global queue per lane.** Every worker takes every lane: Frame first, the lower lanes on their floor or within the workers the Frame reserve leaves. A resumed task goes back through the same `push` as a new one, in its own lane or a lane a boost raised it to. Nothing ages.
2. **A waiting task is not in the queue.** It sits in the waitable's `ParkQueue` until the completer unparks it. One atomic exchange on the `ParkNode` decides whether the completer or the worker re-queues it, so a wake can never be lost or doubled.
3. **Wakes are cheap and rare** (the tree rule of W02.15). A push from outside the workers wakes one worker. A push from a worker wakes one peer only when it fills an empty lane; otherwise the pusher pops next or a peer is already busy with that lane. A worker that pops and still sees work it or a peer could take wakes two peers, so a burst reaches every worker in logarithmically many steps. The worker's own re-push after a yield or park and the pushes of a stage dispatch are quiet; after releasing its lock the dispatch wakes one peer if it pushed more than one task from a worker, or one per task from any other thread (`Schedule::wakeAfterSubmit`).

## A first example

From [`Engine.Scheduler.Test/Waitable.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Scheduler.Test/Waitable.cpp), trimmed (the test's watchdog is left out): the test thread starts three tasks and waits for all of them with a join counter.

```cpp
engine::scheduler::JoinCounter counter { 3 };
std::atomic<u32> finished { 0 };

for (u32 i = 0; i < 3; ++i) {
	s_->exec(
		task::make_task(
			[&] {
				++finished;
				counter.done();
			}
		)
	);
}
counter.wait();
```

The same `counter.wait()` called from inside a task would park that task's fiber instead of blocking a thread; the caller does not need to know which case it is in. The future form of the same idea, from [`Engine.Async.Test/Future.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Async.Test/Future.cpp):

```cpp
auto f = async([] { return 7; });
EXPECT_EQ(await(std::move(f)).value(), 7);
```

## Concepts

**Who may call what.** The same call behaves differently on a worker's task fiber, on a plain thread (the main thread, a test thread) and on an [affine thread](affine-threads.md). Read at `f4ed2f8db` from `Signal::wait`, `fiber::self::*` and `Batch.cpp`:

| Call | Task fiber on a worker | Plain thread | Affine thread |
|---|---|---|---|
| `exec`, `hg::execute`, `hg::async`, `hg::batch` | queues; `eInherit` takes the task's [effective lane](lanes.md) | queues; `eInherit` becomes `eInteractive` | queues, as a plain thread |
| `await`, `Signal::wait`, `JoinCounter::wait`, `Batch::wait` | parks the fiber; the worker runs other tasks | blocks the thread (`atomic::wait`) | debug assert (`not thread::self::isAffine()`); deadlocks in release |
| `hg::parallelFor` | runs one shard itself, then parks | runs one shard itself, then blocks | asserts, as `await` |
| `FiberMutex::lock` (contended) | parks the fiber | blocks the thread | blocks the thread, no assert |
| `hg::yield()` | re-queues the task at the tail of its lane | assert `fiber != nullptr` | assert |
| `hg::checkpoint()` | yields once the slice is used, in a lower lane only | no-op | no-op |

**Lifetimes.** A task owns itself and is deleted after its body runs; never keep the pointer `make_task` returns after `exec` ([fibers and workers](fibers-and-workers.md#submitting-a-task)). Futures and batches hold their shared state by `Arci`, so a dropped handle neither cancels nor dangles. A `Signal` or `JoinCounter` on the stack must outlive every waiter ([waitables](waitables.md#signal)).

**Errors.** Futures carry failure in the type (`Result<T, Fail<E>>`), a dropped promise reports `Broken`. Tasks and batch callbacks have no error channel: a `batch` or `parallelFor` callback must not throw (the shard runner is `noexcept`, so a throw terminates); a task that can fail should return its failure through a future.

**No identity across a suspension.** After any park or yield the task may run on another OS thread ([pitfalls](fibers-and-workers.md#pitfalls)).

```hg-diagram
stateDiagram-v2
    [*] --> Queued: exec / push
    Queued --> Running: worker pops
    Running --> Queued: yield, checkpoint (quiet re-push)
    Running --> Parked: wait on a waitable
    Parked --> Queued: unpark by the completer
    Queued --> Queued: wait boost moves it to a higher lane
    Running --> [*]: body returns, task deleted, fiber back to the pool
```

## Recipes

Task-shaped recipes live on the page of the part they use:

| Task | Recipe |
|---|---|
| run work on another worker | [fibers and workers](fibers-and-workers.md#run-a-function-as-a-task) |
| split a loop over the workers | [fibers and workers](fibers-and-workers.md#split-a-loop-over-the-workers-parallelfor) |
| start parts now and wait later | [fibers and workers](fibers-and-workers.md#start-parts-now-wait-later-batch) |
| stop a task from outside | [fibers and workers](fibers-and-workers.md#cancel-a-task-cooperatively) |
| run work in a lower lane, keep a long task cooperative | [lanes](lanes.md#recipes) |
| wait for N tasks, guard shared state | [waitables](waitables.md#recipes) |
| return a value, chain work | [futures](futures.md#recipes) |
| post to the platform thread | [affine threads](affine-threads.md#recipes) |
| declare a frame stage, queue work into a stage | [task graph](task-graph.md#recipes) |

### Wait for several tasks without blocking a worker

`JoinCounter` is the fork-join primitive; the [first example](#a-first-example) above is the whole recipe: construct it with the child count, call `done()` once per child, call `wait()` once from the creator. From a task the creator parks; from a plain thread it blocks.

Pitfall: `wait()` is the creator's call and may run once (it drops the creator's guard). A second waiter asserts in debug. If a second party needs the result, give it a `Signal` or a future.

### Keep a fan-out short

Prefer one `parallelFor` over a loop of `exec` calls plus a `JoinCounter`. `parallelFor` pushes at most `workers - 1` shard tasks and the caller takes part, so a batch nobody helps with costs no queue round trip; a loop of `exec` pushes one task per item.

Pitfall: a count of 0 is `BatchCount::eAuto` (one part per worker), not an empty batch. Index data through `hg::sliceOf(range, index, count)` (`Engine.Common/Algo/Slice.hpp`), which gives an empty slice for empty data; direct indexing goes out of bounds.

## Reference

The public surface, with headers at `f4ed2f8db`. Lower-level and internal types are listed on each page.

| Function or type | What it does | Header |
|---|---|---|
| `hg::execute(fn)` | runs `fn` as a task, lane `eInherit` | [`Heliogrim/Async/Execute.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim/Async/Execute.hpp) |
| `hg::async(fn, lane)` | runs `fn` as a task, returns a `Future` of its result | [`Engine.Async/Future/Async.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Async/Future/Async.hpp) |
| `hg::await(future)` | waits for a future, returns `Result<T, Fail<E>>` | [`Engine.Async/Future/Future.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Async/Future/Future.hpp#L258) |
| `hg::await(Signal&)`, `await(JoinCounter&)`, `await(Batch&)` | waits on a waitable or a batch | [`Heliogrim/Async/Await.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim/Async/Await.hpp) |
| `hg::batch(count, fn, lane)`, `hg::parallelFor(count, fn, lane)` | runs `fn(index, count)` for every part | [`Heliogrim/Async/Batch.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim/Async/Batch.hpp) |
| `hg::yield()`, `hg::checkpoint()` | give the worker back now, or once the slice is used | [`Heliogrim/Async/Yield.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim/Async/Yield.hpp) |
| `hg::Signal`, `hg::JoinCounter`, `hg::Batch` | aliases of the scheduler types | [`Heliogrim/Async/Waitable.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Heliogrim/Async/Waitable.hpp) |
| `Promise<T, E>`, `Future<T, E>` | hand one value between tasks | [`Engine.Async/Future/Promise.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Async/Future/Promise.hpp), [`Future.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Async/Future/Future.hpp) |
| `engine::Scheduler::get()` | the scheduler module from its published slot | [`Engine.Scheduler/Scheduler.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Scheduler.hpp#L42-L44) |
| `scheduler::exec`, `execOnStage` | free functions over `Scheduler::get()` | [`Engine.Scheduler/Async.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Async.hpp) |
| `scheduler::Lane`, `resolveLane` | the lanes and the inheritance rule | [`Engine.Scheduler/Lane.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Lane.hpp) |
| `engine::async::AffineThread` | an OS thread with an inbox | [`Engine.Async/Affine/AffineThread.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Async/Affine/AffineThread.hpp) |

Configuration (`SchedulerConfigProperty`, read once at engine `init`): `eWorkerCount` and `eWorkerReserve` ([fibers and workers](fibers-and-workers.md#starting-the-workers)), `eLaneSlice`, `eInteractiveFloor`, `eBackgroundFloor`, `eLaneReserve`, `eFrameWaitLimit` ([lanes](lanes.md#configuration)). Build macros `USE_WORKER_COUNT` and `USE_WORKER_RESERVE` override the config.

## Performance

Measured numbers, all on the owner's AMD Ryzen 9 5900X (12 cores, 24 threads), Windows 11:

- **Idle cost**: an idle editor went from 22.14 busy cores to 0.93 when workers learned to park (W02.8, [worker policy design](../../topics/concurrency-fibers/worker-policy-design.md) section 10).
- **Scheduling overhead per frame**: about 0.2 ms on 20 workers for a 15-stage frame with 8 fan-outs (RelWithDebInfo, [reference measurements](benchmarks.md#reading-the-numbers)).
- **Frame-time tail**: spikes over 30 ms on that host were the OS pre-empting the process, not the scheduler ([frame-time spikes](benchmarks.md#frame-time-spikes)).

Not measured anywhere: fiber switch cost, fiber stack memory per parked task, `parallelFor` grain cost per part. W02.0 owns them ([concurrency and fibers](../../topics/concurrency-fibers/work.md)).

## Debugging

| Want to see | Where |
|---|---|
| how many workers started | log line `Scheduler starts N workers (L logical threads, reserve R, source: auto)` at `setup` |
| what is queued | `Scheduler::queued(Lane)`; on the `Schedule`, `queued()` and `queued(Lane)` |
| how often workers were woken | `Schedule::wakeCalls()` (counter for tests and benchmarks) |
| a task that never finishes | it is parked on a waitable nobody completes: [fibers and workers, debugging](fibers-and-workers.md#debugging) |
| lane starvation, missing checkpoints | [lanes, debugging](lanes.md#debugging) |
| a stage that never runs, a stop that hangs | [task graph, debugging](task-graph.md#debugging) |

## Verification

The scheduler's atomics are model-checked with TLA+; each model sits beside its source as `<Name>.tla` + `.cfg`:

| Model | Checks |
|-------|--------|
| `Engine.Scheduler/Process/Schedule.tla` | worker park and wake over a Frame and a lower lane: no lost wake-up, Frame first, one floor turn per period, the reserve cap holds, every task runs, the lower lane progresses under endless Frame work, the cascade wakes a parked peer, stop terminates (see [lanes](lanes.md#verification)) |
| `Engine.Scheduler/Process/BoostCell.tla` | a wait boost racing the producer's yield and re-push: a boosted producer is never left queued below the waiter's lane, and an unrelated task at a reused address is never promoted |
| `Engine.Scheduler/Waitable/Signal.tla` | `Signal` with the park handshake: no lost wake-up, when the object may be destroyed |
| `Engine.Scheduler/Waitable/JoinCounter.tla` | set exactly once, only after every child, creator returns |
| `Engine.Async/Primitive/FiberMutex.tla` | mutual exclusion, no lost wake-up |
| `Engine.Async/Primitive/FiberSharedMutex.tla` | exclusion, word and queue invariants, handoff, no lost wake-up |
| `Engine.Async/Future/FutureState.tla` | each continuation runs once and only after both value and `then`, chains complete |
| `Engine.Scheduler/Pipeline/CompositePipeline.tla` | the frame runner's stop protocol (see [task graph](task-graph.md)) |

Unit and stress tests live in `Heliogrim-Engine.Scheduler.Test` and `Heliogrim-Engine.Async.Test`; each page lists the ones that pin its part. Relacy and TSan runs are not set up.

## Limits and known issues

- **Windows only.** `fiber::self::current()` is `todo_panic` on POSIX and `Schedule::waitForWork` calls `WaitOnAddress` unguarded; the `ucontext` branches in `Fiber.cpp` and `Worker.cpp` do not make a working scheduler.
- **Lower lanes depend on cooperation.** No task is preempted. A lower-lane task gives its worker back only at `hg::checkpoint()`, and nothing in the engine calls it yet; until then the Frame reserve is the only protection, and one worker always stays open to lower work (the reserve is at most `workers - 1`). Details and the other lane limits on [lanes](lanes.md#limits-and-known-issues).
- **`delay` does not delay.** `CompScheduler::delay` ignores the tick count and runs the task now; `hg::delay` is `todo_panic`.
- **Unbounded fiber pool.** Parked fibers keep their stacks and the pool creates new fibers whenever reuse fails. A workload that parks tens of thousands of tasks grows memory without a diagnostic.
- **Engine global.** `scheduler::exec`, `hg::execute`, `hg::async`, `hg::batch` and every future continuation reach the scheduler through the published module slot `engine::Scheduler::get()`, which the engine fills when it adds the scheduler as a root module. Tests therefore boot a small test engine (`TestSchedulerEngine.hpp`).
- **No timeouts.** No wait has a deadline and nothing withdraws a parked waiter ([waitables](waitables.md#limits-and-known-issues)).

## Changing it

Start from the page of the part you change; each has a "Changing it" section with its tests and its TLA+ model. The models listed under [Verification](#verification) must be re-run for any change to the atomics they cover. Test targets: `Heliogrim-Engine.Scheduler.Test`, `Heliogrim-Engine.Async.Test`, `Heliogrim-Engine.IO.Dispatcher.Test`; the load benchmark is `LaneFloodBenchmark` in `Heliogrim-Performance.Test` ([lanes](lanes.md#debugging), [reference measurements](benchmarks.md#reproducing)).
