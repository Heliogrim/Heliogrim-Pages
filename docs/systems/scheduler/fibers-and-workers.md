# Fibers and Workers

**Status**: <span class="hg-status accepted">implemented</span>
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7), 2026-12-05, for Recipes, Reference, task types and batches, submission, the worker loop, park and wake (the tree wake rule of W02.15), limits and tests; fibers and cancellation last verified at [`a7252c7f`](https://github.com/Heliogrim/Heliogrim-Engine/tree/a7252c7f1d4b86b25784025fa1cfabc633134350), 2026-11-16; worker setup and lanes at [`3317b186`](https://github.com/Heliogrim/Heliogrim-Engine/tree/3317b186a0eab16c84f3d1d8e73f47d862380d0e), 2026-11-19 (the setup call and `autoWorkerCount` are unchanged at `f4ed2f8db`); the fiber pool and the worker loop at [`18ae70934`](https://github.com/Heliogrim/Heliogrim-Engine/tree/18ae70934292f6757defe0e082d09edaec2d5b98), 2026-12-17 (PRs [#459](https://github.com/Heliogrim/Heliogrim-Engine/pull/459), [#464](https://github.com/Heliogrim/Heliogrim-Engine/pull/464)), and the pool, its idle trim and its stress test again at [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60), 2026-12-26, unchanged apart from the test ([#549](https://github.com/Heliogrim/Heliogrim-Engine/pull/549)) (checked by reading the code; nothing was built or run)
**Modules**: `Engine.Scheduler` ([`CompScheduler`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Scheduler/CompScheduler.cpp), [`Process/Schedule`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Scheduler/Process/Schedule.cpp), [`Worker/Worker`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Scheduler/Worker/Worker.cpp), [`Fiber/Fiber`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Scheduler/Fiber/Fiber.cpp), [`Fiber/FiberPool`](https://github.com/Heliogrim/Heliogrim-Engine/blob/18ae70934292f6757defe0e082d09edaec2d5b98/src/Engine.Scheduler/Fiber/FiberPool.cpp), [`Fiber/Park`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Scheduler/Fiber/Park.cpp), [`Task/Task`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Scheduler/Task/Task.hpp))
**Related**: [worker policy design](../../topics/concurrency-fibers/worker-policy-design.md) (PR [#181](https://github.com/Heliogrim/Heliogrim-Engine/pull/181)), [waitables design](../../topics/concurrency-fibers/scheduler-waitable-design.md) section 6.2 (the park handshake), [lane policy design](../../topics/concurrency-fibers/lane-policy-design.md) (PR [#208](https://github.com/Heliogrim/Heliogrim-Engine/pull/208)), [lanes and priority](lanes.md), [fiber scheduler exploration](../../topics/concurrency-fibers/fiber-scheduler-exploration.md)

How a task gets from `exec` onto a worker, what the worker does with the fiber afterwards, and how idle workers park and wake. Part of the [fiber scheduler](index.md); waiting on things is on the [waitables page](waitables.md), the frame stages on the [task graph page](task-graph.md).

## Vocabulary

| Type | What it is |
|------|------------|
| `CompScheduler` | the engine's `Scheduler` module: owns the workers, the fiber pool, the `Schedule` and the `CompositePipeline` |
| `Schedule` | three FIFO work sets, one per lane, plus the park word (`_pushEpoch`), a queued depth per lane (`_depth`) and the lane policy state (floors, reserve, running counts; see [lanes](lanes.md)) |
| `FifoWorkSet` | one set: a `Deque` of task pointers behind an `UnfairSpinLock`; besides `push` and `pop` it can `erase` one entry for the wait boost |
| `Worker` | one OS thread converted to a fiber, running `Worker::handle` |
| `TaskDelegate` | the base of every task: type, `Lane`, the attached fiber, an optional `TaskCtrl`, an optional `CancellationToken`, plus `queuedAt` (Frame wait metric) and `boostCell` (written by `pushBoostable`) |
| `Task`, `RepetitiveTask` | `void()` and `bool()` (repeat while it returns true) bodies in a `std::function`; `BatchTask` was removed by W02.15 |
| `Batch`, `BatchState`, `BatchCount` | an indexed batch: `fn(index, count)` for every part, run by up to one shard task per worker; `BatchCount::eAuto` (0) is one part per worker ([`Task/Batch.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Task/Batch.hpp)) |
| `Lane` | `eFrame`, `eInteractive`, `eBackground`, highest first; `eInherit` is a request resolved at creation and never queued ([lanes](lanes.md)) |
| `Fiber` | control block: Win32 fiber handle, parent (the worker fiber to return to), task, schedule, bound `BoostCell` (`boost`), `ParkNode`, cancellation token, `sliceStart` |
| `FiberPool`, `FiberPool::Local` | idle fibers: one owner-only free list per worker (`Local`) in front of one bounded global overflow pool behind a `SpinMutex` |
| `ParkNode` | the fiber's (or plain thread's) entry in a wait queue; its `state` decides who re-queues a parked task |

## Recipes

### Run a function as a task

From [`Editor.Core/EditorEngine.cpp` L211-L221](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Core/EditorEngine.cpp#L211-L221): the main thread starts the frame runner on a worker (so `start()` runs on a fiber) and waits for it.

```cpp
scheduler::Signal schedulerStartedSignal;
scheduler::exec(
	[this, &schedulerStartedSignal] {
		_scheduler->getCompositePipeline()->start();

		schedulerStartedSignal.set();
	}
);

/**/
schedulerStartedSignal.wait();
```

`scheduler::exec(fn)` wraps `fn` in `make_task(fn)` with lane `eInherit`; the public equivalent is `hg::execute(fn)`. Pass a lane through `make_task(fn, Lane::eBackground)` when the work may fall behind ([lanes](lanes.md#recipes)).

Pitfall: everything the lambda captures by reference must outlive the task. Here the stack `Signal` is safe only because the creator waits on it before returning; a fire-and-forget task must capture by value or hold an `Arci`.

### Split a loop over the workers (`parallelFor`)

From [`Engine.Scheduler.Test/Batch.cpp` L188-L198](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler.Test/Batch.cpp#L188-L198), trimmed (the test's counters are left out): one part per worker, each part takes its slice of the data.

```cpp
parallelFor(
	*s_,
	BatchCount::eAuto,
	[&](const u16 index_, const u16 count_) {
		for (auto& hit : sliceOf(hits, index_, count_)) {
			hit.fetch_add(1uL);
		}
	}
);
```

From engine code the call is `hg::parallelFor(BatchCount::eAuto, fn)` (`Heliogrim/Async/Batch.hpp`), which finds the scheduler itself. The caller runs one shard, so a batch nobody else picks up still finishes; nested `parallelFor` on one worker completes (`AsyncBatch.NestedParallelForOneWorker`).

Pitfall: `parallelFor` borrows `fn` (a `FnRef`), which is safe because it returns only when every part has finished. It parks a fiber caller and blocks a plain thread; on an affine thread it asserts. `fn` must not throw.

### Start parts now, wait later (`batch`)

From [`Engine.Scheduler.Test/Batch.cpp` L235-L245](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler.Test/Batch.cpp#L235-L245), trimmed:

```cpp
auto handle = batch(
	*s,
	BatchCount { 32u },
	[&](u16, u16) {
		// one part
	}
);
handle.wait();
```

`batch` owns `fn` (a `std::function` in the shared state), returns a `Batch` handle at once and runs the parts in the caller's lane (`Batch.ShardsInheritTheLane`). Wait with `handle.wait()` or `hg::await(handle)`; poll with `isDone()`. Dropping the handle does not cancel: the parts still run (`Batch.DroppedHandleStillCompletes`).

Pitfall: a moved-from `Batch` must not be waited on or queried. The count is a `u16`; `BatchCount { 0 }` means one part per worker.

### Cancel a task cooperatively

From [`Engine.Scheduler.Test/Cancellation.cpp` L29-L43](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler.Test/Cancellation.cpp#L29-L43), trimmed:

```cpp
auto source = Arci<fiber::CancellationSource>::create();
fiber::CancellationToken token { source };

s_->exec(
	task::make_task(
		[state] {
			// ...
			state->second = fiber::self::cancellationRequested();
		}
	),
	token
);
// later, from any thread:
source->cancel();
```

Pitfall: cancellation is a flag the task polls. It does not wake a parked task and does not stop a running one ([cancellation](#cancellation)).

## Reference

| Function or type | What it does | Header at `f4ed2f8db` |
|---|---|---|
| `Scheduler::exec(task)`, `exec(task, token)`, `execResolved`, `execBoostable` | queue a task (resolving its lane, or as is, or under a boost cell) | [`Scheduler.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Scheduler.hpp#L83-L103) |
| `Scheduler::getWorkerCount()`, `queued(lane)` | worker count; tasks queued in a lane | [`Scheduler.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Scheduler.hpp#L129-L134) |
| `task::make_task(fn, lane)`, `make_repetitive_task(fn, lane)` | heap-allocate a self-deleting task | [`Task/Task.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Task/Task.hpp#L215-L275) |
| `scheduler::exec`, `delay`, `execOnStage`, `execOnStages` | free functions over `Scheduler::get()` | [`Async.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Async.hpp) |
| `scheduler::batch`, `parallelFor`, `Batch::wait`, `isDone`, `size` | indexed batches | [`Task/Batch.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Task/Batch.hpp) |
| `hg::sliceOf(range, index, count)` | part `index` of `count` even parts of a range | [`Engine.Common/Algo/Slice.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Common/Algo/Slice.hpp) |
| `fiber::self::current()`, `yield()`, `checkpoint()`, `cancellationRequested()`, `effectiveLane()` | the running task's fiber and its controls | [`Fiber/Fiber.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Fiber/Fiber.hpp#L102-L140) |
| `fiber::CancellationSource`, `CancellationToken` | the cancel flag and its shared handle | [`Fiber/Cancellation.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Fiber/Cancellation.hpp) |
| `scheduler::autoWorkerCount(logical, reserve)` | the default worker count | [`CompScheduler.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/CompScheduler.cpp#L33-L40) |

## Starting the workers

`CompScheduler::setup(workers_, reserve_, lanes_)` creates the `Schedule` and the `CompositePipeline`, computes the worker count, sets the schedule up with the count and the lane policy, constructs every worker over the shared schedule and starts its thread. Workers have no mask; every worker takes every lane. The engines pass two config values, both `0` (auto) unless code sets them, and the lane policy read by `LanePolicyConfig::fromConfig` ([lanes](lanes.md#configuration)):

```cpp
// Editor.Core/EditorEngine.cpp
_scheduler->setup(
	_config.getOrDefault<u32>(engine::cfg::SchedulerConfigProperty::eWorkerCount, 0u).value_or(0u),
	_config.getOrDefault<u32>(engine::cfg::SchedulerConfigProperty::eWorkerReserve, 0u).value_or(0u),
	engine::scheduler::LanePolicyConfig::fromConfig(_config)
);
```

`eWorkerReserve` is the share of the machine left to other threads; it is not the Frame reserve of the lane policy (`eLaneReserve`).

The auto count leaves a logarithmic share of the machine to everything else:

```cpp
static u32 effectiveReserve(const u32 logical_, const u32 reserve_) noexcept {
	return reserve_ != 0uL ? reserve_ : static_cast<u32>(std::bit_width(logical_) - 1) + hot_thread_count;
}

u32 scheduler::autoWorkerCount(const u32 logical_, const u32 reserve_) noexcept {
	const auto reserve = effectiveReserve(logical_, reserve_);
	return logical_ > reserve ? logical_ - reserve : 1uL;
}
```

| Logical threads | Reserve | Workers |
|---|---|---|
| 4 | 2 | 2 |
| 8 | 3 | 5 |
| 16 | 4 | 12 |
| 24 | 4 | 20 |
| 64 | 6 | 58 |

`hot_thread_count` is `0`: no engine thread outside the workers runs continuously yet. Precedence: a non-zero `workers_` wins over auto; the build macros `USE_WORKER_COUNT` and `USE_WORKER_RESERVE` override both. `setup` logs the result once, for example `Scheduler starts 20 workers (24 logical threads, reserve 4, source: auto)`. All workers run at normal OS priority.

## Submitting a task

Ways in, from lowest to highest level:

| Call | Where | Notes |
|------|-------|-------|
| `Scheduler::exec(task)` | `Scheduler.hpp` | resolves the task's lane (`resolveLane`), then pushes it into the `Schedule` |
| `Scheduler::execResolved(task)` | `Scheduler.hpp` | pushes with the lane the task already has |
| `Scheduler::execBoostable(task, cell)` | `Scheduler.hpp` | pushes in the higher of the task's and the cell's lane; used by future continuations ([lanes](lanes.md#wait-boost)) |
| `Scheduler::exec(task, token)` | `Scheduler.hpp` | stores a `CancellationToken` on the task first |
| `scheduler::exec(fn)` / `exec(task)` | `Engine.Scheduler/Async.hpp` | free functions over `engine::Scheduler::get()`, the scheduler's published module slot |
| `scheduler::batch(scheduler, count, fn, lane)`, `parallelFor(...)` | `Engine.Scheduler/Task/Batch.hpp` | push up to `min(count, workers)` shard tasks; `parallelFor` pushes one fewer and runs a shard on the caller |
| `hg::batch(count, fn, lane)`, `hg::parallelFor(count, fn, lane)` | `Heliogrim/Async/Batch.hpp` | public surface of the two above, over `Scheduler::get()` |
| `scheduler::execOnStage(fn, stage)` | `Engine.Scheduler/Async.hpp` | queues the task on a frame stage's slot; it runs when that stage is next dispatched ([task graph](task-graph.md)) |
| `hg::execute(fn)` | `Heliogrim/Async/Execute.hpp` | public surface; always `eInherit` |
| `hg::async(fn, lane)` | `Engine.Async/Future/Async.hpp` | returns a future, see [futures](futures.md) |

A task is made with `task::make_task(fn, lane)` (default `eInherit`) or `make_repetitive_task`, and is heap-allocated. `exec` resolves `eInherit` to the caller's lane: a child inherits its parent's lane and may go lower, never higher; a plain thread gets `eInteractive` ([lanes](lanes.md#using-it)). The handle you get is a raw `non_owning_rptr<const TaskDelegate>`. **The task owns itself**: after its body runs, `TaskDelegate::delegate()` deletes it (or hands it to its `TaskCtrl`, which is how the frame runner keeps stage tasks). Never touch a task pointer after `exec`.

```cpp
s_->exec(
	task::make_task(
		[&] {
			++finished;
			counter.done();
		}
	)
);
```

Body types as built:

- `Task`: runs once, then deleted.
- `RepetitiveTask`: runs, and if the body returns `true` it is pushed again through `engine::Scheduler::get()->exec(this)` (or its `TaskCtrl`); on `false` it is deleted.
- Batches are not a task type any more: `batch` and `parallelFor` push plain `Task`s (shards) over one shared `BatchState`. Each shard claims the next index with a `fetch_add` until none is left; the shard whose decrement finishes the last index sets the batch's `Signal`. A shard that starts late finds nothing and returns at once ([`Task/Batch.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Task/Batch.cpp#L88-L106)).

## Lanes

`Schedule::push` files a task in the work set of its lane (the enum value is the index; `eInherit` asserts). `Schedule::pop(now, task, lane)` takes a floor turn of a lower lane if one is due, else Frame, else a lower lane if the Frame reserve leaves a worker for it, and returns the lane it counted. Every worker takes every lane. Nothing ages: a queued task stays in its lane until it runs or a wait boost moves it. The policy (floors, reserve, slices, boost) is on its own page, [lanes and priority](lanes.md).

Every frame stage is Frame. `StageDecl` has no lane; the slot stamps `eFrame` on every task it enqueues:

```cpp
// CompositeSlot::dynamicEnqueue
// every stage is Frame, so the slot stamps it over whatever the stage asked for
const_cast<ptr<task::TaskDelegate>>(task_)->lane() = Lane::eFrame;
```

## The worker loop

`Worker::handle` ([`Worker.cpp` L81-L230](https://github.com/Heliogrim/Heliogrim-Engine/blob/18ae70934292f6757defe0e082d09edaec2d5b98/src/Engine.Scheduler/Worker/Worker.cpp#L81-L230)) is the whole worker. Trimmed to the essentials (asserts and the debug hook removed):

```cpp
fiber::FiberPool::Local fibers { *worker->_fiberPool }; // owner-only; spills into the shared pool when handle returns

while (not worker->_interrupt.load(std::memory_order::acquire)) [[likely]] {
	// Load the epoch before the pop, so a push ordered after the pop moves it and the wait returns
	const auto epoch { schedule->epoch() };
	task = nullptr;

	if (schedule->pop(std::chrono::steady_clock::now(), task, lane)) {
		// Cascade: wake two peers while more work is takeable
		schedule->cascade(std::chrono::steady_clock::now());

		launcher.self = task->fiber();
		if (launcher.self == nullptr) {
			launcher.self = fibers.acquire();
			launcher.self->task = task;
			launcher.self->boost = nullptr;
			launcher.self->schedule = schedule;
			launcher.self->cancellation = fiber::CancellationToken { task->cancellation() };
			const_cast<ptr<task::TaskDelegate>>(task)->fiber() = launcher.self;
		}

		launcher.self->parent = fiber;
		const auto launchedAt = std::chrono::steady_clock::now();
		launcher.self->sliceStart = launchedAt;
		launcher();                         // SwitchToFiber; returns when the fiber yields
		schedule->leave(lane);              // the lane pop counted, not the task's current one
		if (lane != Lane::eFrame) {
			const auto ran = std::chrono::steady_clock::now() - launchedAt;
			schedule->noteRun(lane, static_cast<u64>(std::chrono::duration_cast<std::chrono::microseconds>(ran).count()));
		}

		if (launcher.self->task != nullptr) {
			// Plain yield reschedules; a parked fiber is requeued by unpark, or here if unpark already ran
			auto& st = launcher.self->parkNode.state;
			if (st.load(std::memory_order::relaxed) == ParkNode::State::eIdle) {
				// quiet: this worker pops next
				(void)schedule->pushBoostable(task, launcher.self->boost, false);
			} else if (st.exchange(ParkNode::State::eParked, std::memory_order::acq_rel) == ParkNode::State::eWoken) {
				// quiet: this worker pops next
				(void)schedule->pushBoostable(task, launcher.self->boost, false);
			}
		} else {
			launcher.self->cancellation.reset();
			launcher.self->boost = nullptr;
			fibers.release(std::move(launcher.self));
		}

	} else {
		if (worker->_interrupt.load(std::memory_order::acquire)) {
			break;
		}
		// hand surplus fibers to workers that start more tasks than they finish
		fibers.idle();
		// bounded while lower work is queued (a floor only falls due for a worker that pops); skipped while a Frame push is in flight
		schedule->waitForWork(epoch, schedule->parkTimeoutMillis(std::chrono::steady_clock::now()));
	}
}
```

After the switch returns there are three cases:

| Fiber state after the switch | Meaning | Worker action |
|---|---|---|
| `task == nullptr` | the body finished (the launch pad clears `task` and yields) | release the fiber into this worker's free list |
| `task != nullptr`, node `eIdle` | plain `yield()` or a `checkpoint()` yield | push the task back |
| `task != nullptr`, node armed | the fiber parked on a waitable | exchange the node to `eParked`; if the completer already set `eWoken`, push the task back now, otherwise leave it to `unpark` |

The last row is the park handshake. The completer side lives in `scheduler::unpark` (`Fiber/Park.cpp`); both sides use one atomic exchange on the same word, so exactly one of them re-queues the task. Details on the [waitables page](waitables.md#parking).

Both re-queue paths (here and in `unpark`) use `pushBoostable(task, fiber->boost)`: the task goes back in the higher of its own lane and the lane of the `BoostCell` bound to its fiber, so a producer that was boosted while it ran or was parked comes back in the raised lane ([wait boost](lanes.md#wait-boost)).

## Fibers

- **Creation**: `FiberPool::Local::acquire` pops the newest fiber from the worker's free list. An empty list first refills a batch of 32 from the global pool under one lock; only when both are empty does `acquireNew` create a fiber: `new Fiber` with `CreateFiber(default_fiber_stack_size(), &FiberLaunchPad::launch, fiber)`. `default_fiber_stack_size()` is 4096 bytes on MSVC; Win32 takes that as the initial commit, the reserve is the executable default.
- **Running**: `FiberLaunchPad::launch` loops: run `task->delegate()`, set `task = nullptr`, `yield()` back to the parent. When the fiber is reused for the next task, the loop runs again.
- **Suspended**: a task that yields or parks keeps its fiber (`TaskDelegate::fiber()`); the next pop of that task switches to the same fiber, on whichever worker popped it. **A fiber can resume on a different OS thread.**
- **Release**: `FiberPool::Local::release` pushes the fiber onto the free list of the worker that finished it (not necessarily the one that created it), without a lock or atomic. A full list (64) first spills its oldest half to the global pool in one locked batch; what the global cap (default native threads * 64) cannot keep is destroyed outside the lock. When `Worker::handle` returns, its `Local` spills everything; `CompScheduler::destroy` joins all workers before the pool destroys its fibers. A worker that finds no work calls `Local::idle` before it waits: it keeps its newest 8 fibers (`reserve`) and spills the rest to the global pool, so workers that start more tasks than they finish refill there instead of creating fibers (parked tasks mostly resume on another worker, so fibers drift one way). The global list itself is never trimmed: at most the global cap plus 64 per worker stay alive. A fiber bound to a task still parked at shutdown is not destroyed.
- **Who am I**: `fiber::self::current()` returns the running task's `Fiber`, or `nullptr` on a plain thread and on a worker's own root fiber (it was converted with `ConvertThreadToFiber(nullptr)`). The waitables use this to choose the fiber or the thread path.

## Park and wake

Idle workers park in the kernel on `Schedule::_pushEpoch` with `WaitOnAddress`. The rules from the worker policy design (section 14 for the wake rule), as built in [`Schedule.cpp` L113-L141](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Process/Schedule.cpp#L113-L141):

```cpp
bool Schedule::push(const non_owning_rptr<const task::TaskDelegate> task_, const bool wake_) {

	const auto lane = task_->lane();
	::hg::assertd(lane != Lane::eInherit);
	const u64 laneIdx = static_cast<u64>(lane);

	if (lane == Lane::eFrame) {
		task_->queuedAt = std::chrono::steady_clock::now();
	}

	// Count first: a worker may pop right after the insert, and its fetch_sub must not wrap below zero.
	// seq_cst: rollFrame reads the lower depth after its reserve store; see pop's lower step.
	const auto depth = _depth[laneIdx].fetch_add(1uLL, std::memory_order::seq_cst) + 1uLL;
	if (lane == Lane::eFrame) {
		raiseTo(_framePeak, static_cast<u32>(depth) + _frameRunning.load(std::memory_order::relaxed));
	}

	if (not _workSets[laneIdx]->push(task_)) {
		_depth[laneIdx].fetch_sub(1uLL, std::memory_order::acq_rel);
		return false;
	}

	_pushEpoch.fetch_add(1uL, std::memory_order::release);
	// tree rule: a worker push wakes one peer only when it fills an empty lane, the cascade spreads the rest
	if (wake_ && (not thread::self::isWorker() || depth == 1uLL)) {
		wakeOne();
	}
	return true;
}
```

```hg-diagram
flowchart TD
    P["push(task, wake_)"] --> Q{"wake_?"}
    Q -- "false (quiet: worker re-push,<br/>stage dispatch)" --> N["no wake"]
    Q -- "true" --> W{"pusher is a worker?"}
    W -- "no" --> ONE["wake one"]
    W -- "yes" --> E{"lane was empty<br/>(depth == 1)?"}
    E -- "yes" --> ONE
    E -- "no" --> N
    POP["worker pops a task"] --> T{"takeable(now)?<br/>Frame queued, or lower queued with<br/>a floor due or a reserve slot free"}
    T -- "yes" --> TWO["wake two (cascade)"]
    T -- "no" --> N2["no wake"]
```

- **Every push bumps the epoch.** A worker loads the epoch **before** its pop and waits only while the epoch is unchanged, so a push that lands between the pop and the wait makes the wait return at once.
- **Who wakes on push** (`WakeByAddressSingle`, the tree rule of W02.15, [concurrency and fibers](../../topics/concurrency-fibers/work.md)). A push from a non-worker thread wakes one. A push from a worker (`exec` from a task, an `unpark` on a worker, a boost's re-push) wakes one only when its lane was empty before it; otherwise a peer is already on that lane or the cascade reaches one. Quiet pushes (`wake_ = false`) never wake: the worker's re-push after a yield or park, whose worker pops next, and the pushes of `CompositeSlot::submit`, which then calls `wakeAfterSubmit(n)`: one wake per task off a worker, at most one from a worker. The `wakeOnFramePush` switch of the lane policy is gone.
- **The cascade.** A worker that pops calls `cascade(now)`: if `takeable(now)` holds (Frame work queued, or lower work queued with a floor due or a reserve slot free), it wakes two peers before running its task. A fan-out therefore spreads as a tree, in logarithmically many hops, and a worker held back only by the reserve is no longer woken for work it may not take.
- **Bounded park.** A worker whose pop failed while lower-lane work is queued (held back by the Frame reserve) parks only until the next floor of such a lane is due, at least 1 ms; with no lower work queued it parks without a timeout ([lanes](lanes.md#parking-with-a-floor-due)). While a Frame push is in flight (Frame depth above zero after a failed pop) the timeout is 0: `waitForWork` yields the thread and the worker pops again instead of parking. This closes a lost wake-up the tree rule opened (a worker push at Frame depth 2 does not wake); `Schedule.tla` mutation (j) shows it.
- **Reserve drop.** When `rollFrame` or `resetReserve` lowers the Frame reserve while lower work is queued, they bump the epoch and wake one worker; the cascade wakes the rest.
- **Stop**: `CompScheduler::destroy` waits until every worker is `ready()`, calls `requestStop()` on all of them, then `Schedule::wakeAll()` (epoch bump plus `WakeByAddressAll`), then joins.

Measured effect (worker policy design, section 10): an idle editor went from 22.14 busy cores to 0.93 on a 24-thread machine; what remains is the unpaced frame chain.

## Cancellation

`Scheduler::exec(task, token)` attaches a `CancellationToken` (`Arci<const CancellationSource>`). The worker copies it into the fiber on first launch; inside the task, `fiber::self::cancellationRequested()` reads it. Cancellation is poll-only: nothing interrupts a running or parked task, and the task decides where to check.

## Debugging

| Symptom | Where to look |
|---------|---------------|
| `Failed to push task.` and a breakpoint (debug) | `CompScheduler::exec`: a work-set push failed; `FifoWorkSet::push` cannot fail today, so a custom work set is the suspect |
| A task never runs, every worker idle | the task is parked and its waitable was never completed (a promise kept alive, a `JoinCounter` short of a `done()`); check the waitable, not the worker |
| `Can not release spin lock, which belongs to other thread.` | an `UnfairSpinLock` was held across a yield or park and the fiber resumed on another worker |
| Assert `fiber != nullptr` in `self::yield` | `hg::yield()` called on a plain thread |
| CPU busy while idle | a fiber that waits by looping on `yield()` keeps one worker cycling; use a waitable |

`worker::debugPostSwitchHook` (debug builds, `Fiber/Park.hpp`) is called by every worker right after a fiber switches back; tests use it to force the park races.

## Limits and known issues

- **No preemption.** A lower-lane task gives its worker back only at `hg::checkpoint()`, and nothing in the engine calls it yet; the other lane limits are on [lanes](lanes.md#limits-and-known-issues).
- **No per-worker queues, no stealing.** All workers contend on the three spin locks of the global lane sets; the wait boost's `promote` holds a lower lane's lock for a linear search.
- **`delay` ignores its ticks** (`CompScheduler::delay` calls `exec`). `hg::delay` is `todo_panic`; `hg::sleep` sleeps the OS thread in debug and is `todo_panic` in release.
- **`execOnStages(begin, end)` ignores `end`** and queues on `begin` (a `TODO`).
- **Batch grain is one index per claim.** Each part costs one `fetch_add` on a shared counter and one indirect call; split data into parts with `hg::sliceOf` rather than one part per element. A claim size is a later knob (worker policy design 14.3). `BatchState` has no concurrency model (W02.16 notes).
- **`parallelFor` and `batch` must not throw**, and an allocation failure while pushing shards unwinds the caller while already pushed shards run (W02.16 notes).
- **`CompScheduler::wait()`** joins the worker threads; it returns only after the workers were stopped.
- **POSIX**: the `ucontext` branches compile in places, but `fiber::self::current()` is `todo_panic` and `WaitOnAddress` is called unguarded.

## Changing it

Tests (`Heliogrim-Engine.Scheduler.Test`):

- `WorkerPolicy.cpp`: `AutoWorkerCountTable`, idle workers stop using CPU, `exec` wakes a parked worker, bursts from a plain thread, fan-out from a worker reaches parked peers, `unpark` from a plain thread, destroy with parked workers, and a stress run of bursts with parking.
- `WorkerPolicy.cpp`, tree wake rule: `WorkerPushWakesParkedPeer`, `SingleTaskChainIssuesNoWakePerStage`, `CascadeSkipsReserveBlockedLowerWork`; `LanePolicy.cpp`: `TakeableSeesFrameWorkReserveAndFloor`, `WakeAfterSubmitWakesPerTaskOffWorkerAndOnceOnWorker`, `ParkTimeoutIsZeroWhileFramePushInFlight`.
- `Batch.cpp`: every index once, count 0 is auto, a dropped handle still completes, await from a fiber, shards use several workers, the `parallelFor` caller takes part, `parallelFor` from a plain thread, auto count with `sliceOf`, one worker runs all, shards inherit the lane. `Engine.Async.Test/Batch.cpp`: `hg::await(batch)` later, nested `parallelFor` on one worker.
- `Schedule.cpp`: pop order Frame, Interactive, Background, FIFO inside a lane, nothing promoted by time, `queued()` counts every lane, push bumps epoch and queued, `waitForWork` returns on push and on a moved epoch, `wakeAll` releases every waiter.
- `Park.cpp`: `fiber::self::current()` on threads and in tasks, the two orders of the park handshake (`UnparkBeforeWorkerParkedRunsOnce`, `UnparkAfterWorkerParkedRunsOnce`), plain yield still reschedules.
- `FiberPool.cpp`: one fiber reused by a local list, spill and refill in batches, the global cap destroys the excess, an 8-thread cross-worker release stress run (its global cap is as large as the number of acquires, so no fiber is destroyed and the count at the end is exact), and a scheduler run that creates at most two fibers per worker for 2000 non-yielding tasks, an idle spill that stops a pure consumer from creating fibers, and an idle list at or below the reserve that keeps everything.
- Model: [`Fiber/FiberPool.tla`](https://github.com/Heliogrim/Heliogrim-Engine/blob/18ae70934292f6757defe0e082d09edaec2d5b98/src/Engine.Scheduler/Fiber/FiberPool.tla) (`FiberPool.cfg`: 3 workers) covers cross-worker release, spill and refill, a worker leaving its loop with tasks parked, the drain, the idle trim and `tidy`. Invariants: every fiber in exactly one place, both bounds, every idle fiber destroyed at shutdown. Its header lists five mutations (no drain, spill keeps all, refill copies, tidy without join, idle trim keeps the spilled fibers), each caught.
- `Cancellation.cpp`, `test.cpp` (`RuntimeTest.PrioritySorting`: Interactive before Background with one worker).
- Lane policy tests (`LanePolicy.cpp`, `LaneResolution.cpp`, `LaneSlice.cpp`, `LaneBoost.cpp`) are listed on [lanes](lanes.md#verification).
- Model: [`Process/Schedule.tla`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Scheduler/Process/Schedule.tla) with three configurations (`Schedule.cfg`, `ScheduleNoHold.cfg`, `ScheduleCascade.cfg`) covers push with the tree wake rule, pop with floor, Frame and reserve claim, leave, roll, epoch, bounded park with the Frame-push guard, the two-wake cascade and stop, with a Frame and one lower lane. `Schedule.cfg` (2 workers, a task that holds its worker) passes completely; the other two finished only their safety runs within 15 minutes. Any change to the order "load epoch, pop, wait" or to who wakes on push must be re-checked there. Its header lists the mutations and the configuration each needs: (i) no wake on a worker push and (j) park ignoring an in-flight Frame push must deadlock, (c) no cascade must deadlock under the cascade bounds, (e) and (h) must break `OneFloorTurn` and `ReserveHeld`; (k) wake on every push passes by design, and (a), (b), (d), (f), (g) belong to the earlier model and were not re-run.

Tests boot a minimal engine (`TestSchedulerEngine.hpp`, `structuredRuntimeTest`) because the free `exec` functions, batches and futures go through the module slot `engine::Scheduler::get()`, which only an engine that registered the scheduler fills.

### Pitfalls

- **No thread identity across a suspension.** After `yield`, `await`, a contended `FiberMutex` or any park, the task may continue on another OS thread. `thread_local` values read before and after differ, `thread::self::getId()` changes, and `UnfairSpinLock` (owned by thread id) throws on release. Hold only ownerless locks (`SpinMutex`) and never across a suspension point.
- **Never block a worker.** A `std::mutex`, `std::condition_variable`, `Sleep` or blocking IO inside a task takes the whole worker out. Use the [waitables](waitables.md); put blocking third-party calls on an [affine thread](affine-threads.md).
- **Do not spin-wait on another task.** If every worker spins on a flag that a queued task would set, nothing runs that task. Parking is the only safe wait.
- **Task pointers are dead after `exec`.** The task deletes itself when it finishes, which can happen before `exec` returns.
- **Lanes do not isolate.** Every worker takes every lane; a lane is a priority, not a worker group. The Frame reserve limits how many workers are inside lower-lane work, it does not pin workers to Frame.
- **Wake rules depend on `isWorker()`.** Code that pushes from a new kind of thread gets a wake automatically; code that pushes from a worker wakes a peer only when it fills an empty lane and otherwise relies on the cascade and on that worker popping next. A new quiet push (`wake_ = false`) is only correct where the pushing worker pops next or a wake follows (`wakeAfterSubmit`). Code that changes what a parked worker may take without a push (as `rollFrame` lowering the reserve does) must bump the epoch and wake one itself.
- **Small fiber stacks.** The commit is 4 KiB; deep recursion or large stack arrays in a task touch guard pages and grow the stack on the fly, and the reserve is fixed per fiber.
