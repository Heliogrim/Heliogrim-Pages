# Worker Policy (Design)

**Status**: design, draft 2026-11-13 (work chunk [W02.8](../plan/work/concurrency-fibers.md), issue [#84](https://github.com/Heliogrim/Heliogrim-Engine/issues/84)). Builds on the [task graph design](task-graph-design.md) (as built on `feat/task-graph`, PR #175, which lifted the one-worker override) and the [affine threads design](affine-thread-design.md) (as built, PR #164). Decision Q02.9 on the work page is the brief; the measurements in section 3 were taken in the brainstorm with the owner, and the owner chose the park policy of section 6 from them.

Markers: **Decided** = owner decision (work page Decisions table or this chunk's brainstorm). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

Since PR #175 the scheduler starts `hardware_concurrency() - 1` workers (23 on the owner's Ryzen 9 5900X) and every idle worker spins on `Schedule::pop` without pause (`Worker.cpp`, the `yield` is commented out). The owner's experience with the editor open: the whole machine stutters; power draw, heat and clock throttling rise; CPU latency for every other process gets worse; background services and the engine's own background work slow down. The cause is spinning that achieves nothing.

This chunk makes an idle engine look idle to the OS. Idle workers park in the kernel and are woken by work, the worker count leaves room for the rest of the system and comes from config, the unused IO worker split and the unenforced critical split go, and the threads that must react quickly (platform, IO) get OS priority instead of reserved cores.

## 2. State of the inputs (checked 2026-11-13 on `feat/task-graph` `e644ebe6`)

- `CompScheduler::setup(u32 workers_)`: `USE_WORKER_COUNT` (build-time) forces the count; `0` means auto, `max(hardware_concurrency() - 1, 1)`. Then `log2(n)` workers get mask `eCritical` (for `n > 4`) and `log8(n)` get `eIO` (for `n > 8`); the rest `eAll`. On 23 workers: 4 critical, 1 IO, 18 all.
- `Schedule::pop(mask, task)` starts at `maskToPriority(mask)` and walks every lower set; `FifoWorkSet::pop` ignores the mask. So a critical worker takes any task, and an `eIO` worker (`maskToPriority(eIO)` falls to the default, normal) takes every normal and lower task. Nothing pushes an `eIO` task; `TaskMask::eIO` is used only by `CompScheduler.cpp:83` and `TaskMaskValues`.
- `Worker::start` raises critical workers to `THREAD_PRIORITY_HIGHEST`; the others stay normal.
- The worker loop (`Worker::handle`): `pop`, run the fiber, re-push a yielded task or let `unpark` re-push a parked one; on an empty pop it loops again at once. Stop sets a `volatile bool` the loop polls.
- Every push goes through `Schedule::push`: `CompScheduler::exec`, `CompositeSlot::submit` (one push per task of a stage), the worker's re-push of a yielded task, `Park.cpp`'s unpark. `Schedule::tick()` moves tasks between sets via `ScheduleWorkSet::transfer`, which never makes work appear when every set was empty.
- Engine threads outside the workers: the editor's main thread sleeps on an `atomic_flag` from `start()` to shutdown (`Editor.Main.cpp`); the platform thread (`WinPlatform`, an `AffineThread`) blocks in its message wait; the IO thread (`IoThread`, an `AffineThread`) blocks on its completion port. Render submission runs on fibers. **No non-worker engine thread runs hot today**; the audio device thread will be the first (audio runtime design).
- `AffineThread` owns a `std::thread` and names it; it never sets a priority. `thread::Thread::setPriority` maps `eTimeCritical/eHigh/eNormal/eLow` to `THREAD_PRIORITY_TIME_CRITICAL/HIGHEST/NORMAL/LOWEST`.
- `Engine.Config`: keys are enums or strings, values `bool, u32, f32, StringView, String`; providers are filled programmatically at boot (`Editor.Boot/Boot/ConfigInit.cpp`). `EditorEngine::preInit` initialises config before `init()` calls `_scheduler->setup(Scheduler::auto_worker_count)`, so a config value can reach `setup`. No config file or command-line source exists.

## 3. Measurements (2026-11-13, Ryzen 9 5900X, 12 cores / 24 logical, two CCDs: logical 0 to 11 and 12 to 23, Windows 11, clang-cl `/O2`)

Throwaway benchmarks (W02.0 experiment 2 territory), one-way latency from the waker's store to the sleeper's first instruction, TSC-timed. Load = threads spinning on arithmetic at normal priority.

**Primitive versus load** (µs, p50 / p99):

| Primitive | Idle | 12 busy threads | 24 busy threads |
|---|---|---|---|
| spin (`_mm_pause`) | 0.05 / 0.2 | 0.07 / 6 | 0.2 / **4,500** |
| `SwitchToThread` | 0.15 / 1 | 0.2 / 24 | **3,700 / 24,000** |
| `WaitOnAddress` | 5–7 / 12–26 | 6–10 / 9–17 | 4–5 / 7–9 |
| Event (`SetEvent`) | 5–7 / 9–25 | 6–8 / 9–13 | 5 / 8–13 |

Notify with nobody waiting: `WakeByAddressSingle` 2.1 ns, `atomic::notify_one` 2.3 ns (the MSVC STL routes it to the same call), `SetEvent` 267 ns.

**Placement** (waker pinned to logical 0; µs, p50 / p99): spin 0.04 / 0.06 (SMT sibling), 0.06 / 0.07 (same CCD), 0.20 / 0.49 (other CCD); park 4.3 / 12, 4.7 / 24–34, 5.7 / 7.

**One push, K parked waiters** (µs, p50 of first / last woken, p99 of last): K = 2: 5 / 6.5 (12); K = 4: 5 / 9.4 (16–22); K = 11: 5 / 20 (27–34); K = 18: 5 / 30 (40–60). `WakeByAddressAll` is no faster than K single wakes: the kernel wakes serially, about 1.4 µs per extra waiter, on the waker's time.

**Gate counter** (a shared atomic each idle worker would update to claim a spinner slot): 15 to 40 ns per idle transition.

Reading:

1. Parking is affordable: about 5 to 10 µs to wake, p99 10 to 25 µs, against a frame of 0.5 to 11 ms (owner: 90 to 700 FPS today, 1,200 to 2,000 FPS expected once UI command and layout caching land).
2. Under oversubscription the kernel wait is the only primitive that stays bounded; spinning and yielding blow up to milliseconds because spinners are preempted. Parking plus a reserve is what removes the stutter.
3. `SwitchToThread` is unusable as an intermediate step.
4. Notifying with no waiter costs nothing, so a push may always notify; no "is anyone parked" bookkeeping is needed.
5. CCD placement is noise for parking (about 1 µs); worker placement stays topology-blind.
6. Waking many workers from one thread is a serial cost on that thread.

Not measured: wake latency under the engine's real load, and the cost of the first wake after a long idle on a laptop power plan. The latter is a builder check on the owner's machine only if section 10's numbers look off.

## 4. Goals

1. An idle editor's worker threads use near-zero CPU, apart from the one worker that runs the frame chain. The frame is never paced: `CompositePipeline` starts the next frame when the last node completes and the swapchain prefers mailbox, so one worker (and the GPU) runs frames back to back even when nothing changes. Pacing is not this chunk (**Decided**: its own work package with an exploration, W02.9). The target here is that the other workers stop costing anything.
2. Frame time while working is no worse than on `feat/task-graph` with spinning workers.
3. The default worker count leaves room for the rest of the system, is stated with its derivation, and can be set from config.
4. No `eIO` worker, no critical worker split.
5. Latency-critical affine threads (platform, IO; audio when it exists) run at raised OS priority.
6. The park/wake protocol is model-checked (repository rule for atomics in `Engine.Scheduler`).

## 5. Non-goals and anti-goals

Non-goals: a spinner budget (section 6.4); queue policy changes, work stealing, per-worker queues (Q02.2: measure first); ageing (Q02.8, measured after this chunk on parked workers); core pinning or CCD-aware placement (section 3, reading 5); MMCSS registration (belongs to the audio device thread, S38); a config file format; frame pacing (W02.9); the fibers that still wait by polling with `fiber::self::yield()` (`hg::await` in `Heliogrim/Async/Await.cpp`, `CompositePipeline::stop`, release `VkSwapchain::acquireNext`): each keeps one worker cycling while it waits, never parked. **Decided**: a W02.2 follow-up, its own work package (W02.10).

Anti-goals: the engine itself stutters because a parked worker is slow to return (a wake on the frame's critical path where today there is none); a push pays for waking every worker; a worker sleeps through `stop()`; a lost wake-up that leaves ready work queued with every worker parked.

## 6. Park and wake (**Decided** by the owner 2026-11-13: park immediately, cascade wakes, no spinner budget)

### 6.1 State

`Schedule` gains one `std::atomic<u32> _pushEpoch` on its own cache line. It is the parking word: workers park on it, pushes bump it. Nothing else is shared.

### 6.2 Worker side

In `Worker::handle`, replacing the empty-pop branch:

```text
loop:
    e = schedule.epoch()                 // acquire load, BEFORE the pop
    if schedule.pop(mask, task):         // pop decrements _queued
        if schedule.queued() > 0: schedule.wakeOne()   // cascade (6.3)
        run task as today
    else if not interrupt:
        WaitOnAddress(&_pushEpoch, &e)   // returns at once if the epoch moved since the load
```

Why no wake is lost: the load happens before the pop, and the pop and every push serialise on the work set's lock. If the push's insert is ordered before the pop, the pop finds the task. If it is ordered after, the worker's epoch load happened before the pusher's increment (lock release → acquire carries it), so the worker read the old epoch; `WaitOnAddress` compares against the current value atomically with registering the waiter and returns immediately, or the pusher's wake finds the registered waiter. A spurious return of `WaitOnAddress` only costs one loop iteration. The model in section 9 checks exactly this, with the lock abstracted to its order.

### 6.3 Push side and the cascade

`Schedule` keeps one more atomic, `_queued` (tasks in all sets), incremented by every insert and decremented by every successful pop (builder check, 2026-11-13: without it a worker cannot tell whether waking a peer is useful).

**Push from outside the workers** (`exec` from the platform or main thread, affine completions, a test thread): insert, `_queued` up (as built: `_queued` up **before** the insert, section 10), `_pushEpoch.fetch_add(1, release)`, `WakeByAddressSingle(&_pushEpoch)`. With nobody parked the wake is 2 ns.

**Push from a worker** (the frame runner's `dispatch` → `CompositeSlot::submit`, the worker loop's re-push of a yielded task, `unpark` called on a worker, `exec` from a task): insert, `_queued` up, epoch bump, **no wake**. Reason (builder check): the completing worker returns to its loop and pops next, usually the very task it pushed; a wake there finds an empty queue, parks again, and at hundreds to thousands of frames times seventeen stages that is thousands of wasted context switches per second. The test is the existing thread-or-fiber check (W02.2): a push made on a fiber is a worker push (**builder's call** on the exact predicate).

**The cascade**: a worker that pops a task successfully reads `_queued` after its pop; if it is non-zero it calls `wakeOne()` before running the task. This is the one rule that turns queued work into awake workers:

- A strict chain (the frame today, task graph design 8): the completing worker pushes the successor quietly, pops it, sees `_queued == 0`, wakes nobody. No kernel call per stage.
- A fan-out of N tasks from a worker: the worker pops one, sees N − 1 queued, wakes one; that one pops, sees N − 2, wakes the next; the chain stops when the queue is empty. Each wake is paid by a different worker, never N by one.
- A yielded task re-pushed by its own worker: popped again by that worker or another awake one; no wake unless other work is queued.
- At most one wasted wake per burst (the last woken worker can find the queue drained by an awake one).

Cost: two uncontended-to-moderately-contended RMWs per task (`_queued` up and down, section 3's counter measurement: 15 to 40 ns) and the epoch bump on push.

### 6.4 No spinner budget (**Decided**)

Keeping one or two workers spinning for 10 to 20 µs was proposed and dropped. The owner doubted the bookkeeping would pay; the measurements say the bookkeeping is cheap (15 to 40 ns) but the spinning is not: it saves one 5 µs wake per fan-out and burns a core for every idle gap, at frame rates where the gaps between frames are shorter than any useful spin. The owner's point stands for the general case: the more workers, the likelier a worker is already awake or about to finish when a task arrives. A spinner budget can be added later in `Worker::handle` only if a measurement shows fan-out stalls; nothing in this design blocks it.

### 6.5 Stop

Today the interrupt flag is a `volatile bool` on the worker thread's own stack, reached through `_interrupt_ptr`, and `Worker::stop()` sets it and joins; `CompScheduler::destroy` stops workers one at a time (its only caller). With parked workers that join would hang. **Proposal**: the flag becomes an `std::atomic<bool>` member of `Worker`; `Worker::stop()` splits into `requestStop()` (set the flag) and the existing `join()`; `CompScheduler::destroy` requests every stop, calls `Schedule::wakeAll()` (bump the epoch, `WakeByAddressAll`), then joins every worker. A worker re-checks the flag after every return from the wait.

### 6.6 Ageing transfers

`Schedule::tick()` runs after every slot completion and moves tasks one set upward (`transfer`), each set behind its own spin lock, while `pop` walks the sets from critical down. A worker can find set 0 empty, lose the race to a transfer that moves a task from set 1 into set 0, find sets 1 to 3 empty and park (builder check). Liveness survives (`tick`'s caller is a worker that pops again), but a parallel slot is lost. **Proposal**: `transfer` bumps the epoch when it moved at least one task (no wake): a worker that loaded the epoch before the transfer then returns from `WaitOnAddress` at once and pops again. `tick` itself is unchanged (Q02.8 is out of scope).

### 6.7 What stays

The fiber park path (`Park.cpp`'s unpark re-push) goes through `Schedule::push` and follows 6.3: from a worker it is quiet, from an affine thread it wakes. Affine completions reach workers the same way.

## 7. Worker count and masks

### 7.1 Count (**Decided** by the owner 2026-11-13: logical processors, a logarithmic system reserve, config)

```text
auto    = max(logical - reserve, 1)
reserve = floor(log2(logical)) + hot
```

`floor(log2(logical))` is the share left to the OS, the IDE and background services, which grows slowly with the machine (owner). `hot` is the number of engine threads outside the workers that run continuously, added on top, because the logarithmic share is for the rest of the system, not for the engine's own threads. Today `hot = 0`: the editor's main thread sleeps from `start()` to shutdown, and the platform and IO threads block in their waits (section 2). The audio device thread (S38) will be the first; its chunk raises `hot` by one where it starts the thread. **Proposal**: `hot` is a constant in `CompScheduler.cpp` (`0`) with that comment, not a config key.

| Logical | Reserve | Workers |
|---|---|---|
| 4 | 2 | 2 |
| 8 | 3 | 5 |
| 16 | 4 | 12 |
| 24 (5900X) | 4 | **20** |
| 32 | 5 | 27 |
| 64 | 6 | 58 |

`floor` rather than `round` (**Proposal**): on the 5900X `log2(24) = 4.58`, so `round` would give 19 workers; the difference is one thread and `floor` is `std::bit_width(logical) - 1`, no floating point.

Precedence (**Decided**): the config keys set the count and the reserve; build-time macros override both for tests and specific builds: `USE_WORKER_COUNT` (exists) forces the count, a new `USE_WORKER_RESERVE` forces the reserve. `1` stays the serial check (task graph `maxInFlight`, W02.6).

### 7.2 Masks

Every worker takes `eAll`. The critical and IO splits go: the critical split was never enforced (`FifoWorkSet::pop` ignores the mask) and its only effect was raised priority on four workers; the IO split had no `eIO` tasks. `TaskMask::eIO` is deleted with its `TaskMaskValues` entry. Lanes keep working as before: they choose the work set, and `Schedule::pop` walks sets from critical down for every worker.

### 7.3 Priority

Workers run at normal priority, all of them (today four run at `HIGHEST`). **Proposal**: `AffineThread::start` takes a `thread::priority` (default `eNormal`) and sets it on its own thread right after naming it. The platform thread starts at `eHigh` (input and window messages; it blocks most of the time, so a raised priority costs nothing when idle). The IO thread starts at `eHigh` (completions unpark fibers on the critical path of streaming). The audio device thread (S38) will use MMCSS, not this enum. The priority mapping moves from `Thread.cpp`'s file-local `set_priority` to a free function in `Engine.Scheduler/Thread/Thread.hpp` that takes a native handle, so `AffineThread` (in `Engine.Async`, which already links `Engine.Scheduler`) can call it on `std::thread::native_handle()`; **builder's call** whether to call it from inside the thread with `GetCurrentThread()` instead.

## 8. Config (**Decided**: the count comes from `Engine.Config`)

New `enum class SchedulerConfigProperty { eWorkerCount, eWorkerReserve }` in `Engine.Config/Enums.hpp`, both `u32`, `0` meaning auto. Initialised at boot by both engines' config init with `0` (the editor in `Editor.Boot/Boot/ConfigInit.cpp`). `CompScheduler::setup` changes from `setup(u32 workers_)` to `setup(u32 workers_, u32 reserve_)`; the engines read the two keys (`getOrDefault<u32>`) and pass them. `Scheduler::auto_worker_count` stays `0`. The auto formula lives in one function, `scheduler::autoWorkerCount(logical, reserve)`, pure and unit-tested; a `reserve` of `0` means the default of 7.1.

Override source (**Decided**): the config entries are the source; no config file exists yet, so until one does they hold `0` (auto) unless code sets them. The build-time macros of 7.1 are the override for tests and specific builds. No environment variables.

## 9. Model (**Decided**: the repository rule for atomics in `Engine.Scheduler`)

`Schedule.tla` + `.cfg` beside `Schedule.cpp`, PlusCal, following the `verifying-concurrency` skill: N workers each looping load epoch → pop (walking two sets, each set's lock modelled as an atomic insert or pop on that set) → park on epoch; one external pusher (insert, bump, wake) and worker pushes (insert, bump, no wake); the `_queued` counter and the cascade; one ager that transfers set 1 into set 0 and bumps the epoch; `WaitOnAddress` modelled as an atomic compare-and-enqueue, `WakeByAddressSingle` as dequeue-one, spurious returns allowed; `wakeAll` on stop. Two sets are enough to expose the transfer race of 6.6; four add states, not behaviours. Checks: no lost wake-up (if a task is queued and every non-stopped worker is parked, some wake is pending: expressed as "queued tasks are eventually popped" under weak fairness); stop terminates (every worker eventually exits after `wakeAll`); `CHECK_DEADLOCK TRUE` with "all workers exited" as the only terminal state. N = 3 workers, 3 tasks (as built: complete only at N = 2 workers, 2 tasks, and the transfer mutation passes; section 10). Mutations that must fail: load the epoch after the pop instead of before; drop the wake in `wakeAll`; drop the cascade (a fan-out from a worker then never reaches a parked worker: checked as "while two tasks are queued and a worker is parked, some worker eventually runs a second task in parallel" or, if that is not expressible cleanly, as the weaker "every queued task is eventually popped", **builder's call**); drop the epoch bump in `transfer`. Tier 2b (Relacy) stays pending like the skill's other rows.

## 10. Measuring the result

Before and after, on the owner's machine, editor started and left idle on the default scene for 30 s:

- **Idle CPU**: total CPU time of the worker threads over 30 s (thread times from the process, as W02.3 measured the platform thread; a small script or `Get-Process` thread times, **builder's call**). Today's expectation: about 23 cores busy (22 spinning plus the frame chain); target about one core, the frame chain (goal 1).
- **Frame time**: frames per 30 s while idle and while orbiting the viewport, from the frame counter the editor shows or by counting `TickEnd` completions (**builder's call**); no regression beyond noise.
- **Default count**: logged once at `setup` (`IM_CORE_LOG`: logical, reserve, workers, source).

**Result (2026-11-13, owner's 5900X, Debug editor, default scene, process CPU time over 30 s after a 10 s settle)**: before (`feat/task-graph` plus the owner's uncommitted tree) **22.14 busy cores**, 41 threads; after (`feat/worker-policy`) **0.93 busy cores**, 38 threads, log line `Scheduler starts 20 workers (24 logical threads, reserve 4, source: auto)`. Goal 1 met: what remains is the unpaced frame chain (W02.9). Frame rate not measured (owner chose CPU only). Process time rather than per-worker thread time: the difference is the whole spin, so the finer split was not needed.

**Builder findings against this design (execution, 2026-11-13)**:
- `_queued` goes up **before** the work-set insert, not after (6.3 says "insert, `_queued` up"): otherwise a racing pop can decrement first and wrap the `u64`, and the cascade fires spurious wakes. A failed insert undoes the increment.
- 6.6 holds only because `tick()` runs on the completing worker: `transfer` bumps the epoch after the set lock is released and wakes nobody, so a worker already parked is not woken. The worker that ticks pops the moved task itself (or cascades if more moved); a non-worker ager would need a `wakeOne`. Commented in `Schedule::transfer`. This is also why the "no transfer bump" mutation of section 9 does not fail.
- Model bound: `Schedule.tla` passes completely at N = 2 workers, 2 tasks (587,726 distinct states, stop racing queued work included); N = 3 full runs were stopped after 7 to 9 min with a growing queue, and an invariants-only N = 3 run found no violation in 139.4 M distinct states before its 15 min cap. Mutations: epoch after pop fails `NoLostWakeup`, no wake in `wakeAll` fails `StopTerminates`, no cascade fails `CascadeWakes`, no transfer bump passes (above).
- `Config::getOrDefault` could not be instantiated (it called a nonexistent `get<T>`); repaired, and the engines read both keys through it.

## 11. Placement and tests

- `Engine.Scheduler/Process/Schedule.{hpp,cpp}`: epoch, `_queued`, `push` (wakes only off-worker), `wakeOne`, `wakeAll`, `waitForWork(epoch)` (the `WaitOnAddress` call, so the Win32 include stays in one `.cpp`).
- `Engine.Scheduler/Worker/Worker.{hpp,cpp}`: loop change, atomic interrupt.
- `Engine.Scheduler/CompScheduler.{hpp,cpp}`: count, masks, stop order. `autoWorkerCount` in `CompScheduler.cpp` or beside it.
- `Engine.Scheduler/Task/TaskMask.hpp`: `eIO` gone.
- `Engine.Scheduler/Process/WorkSet/*`: nothing; `transfer`'s epoch bump sits in `Schedule::transfer`.
- `Engine.Async/Affine/AffineThread.{hpp,cpp}`, `Support.Platform.Win32/WinPlatform.cpp`, `Engine.IO.Dispatcher/IoThread.cpp`: priority.
- `Engine.Config/Enums.hpp`, `Editor.Boot/Boot/ConfigInit.cpp`, `Editor.Core/EditorEngine.cpp` (and `Heliogrim.Main`'s engine, which does not compile, task graph design 11: edit it alongside, unverified).
- Tests in `Engine.Scheduler.Test`: `autoWorkerCount` table (the rows of 7.1 plus 1 and 2 logical, which floor at 1 worker; reserve override); a worker parks (its thread's CPU time stops growing over 100 ms with an empty schedule, or a hook counts waits; **builder's call**) and wakes on `exec`; a burst of 64 tasks pushed from the test thread to 4 parked workers all complete; `stop` returns with every worker parked; the existing 68 stay green, including the runner tests on N workers. Stress: 10,000 short tasks pushed from 2 threads into 8 workers that park between bursts, all complete, repeated 50 times.

## 12. Left to the builder and open for the owner

- Answered by the owner 2026-11-13: idle target and pacing (goal 1, W02.9), yield-polling waits (W02.10), override source (8), reserve (7.1).
- Builder's call: the exact idle-CPU and frame-time method (section 10); where the priority mapping is applied (7.3); how a test detects a parked worker (11).
- Not this chunk: ageing (Q02.8), a spinner budget, the audio thread's MMCSS, a config file, the game executable.

## 13. Decisions made in this document (for review)

1. Idle workers park immediately on one epoch word with `WaitOnAddress`; no spinning, no yield step (6, owner).
2. A push always bumps the epoch; only pushes from outside the workers wake; a worker that pops while more work is queued wakes one peer (6.3).
3. Stop requests every worker's stop, wakes all, then joins (6.5).
4. An ageing transfer bumps the epoch (6.6).
5. Auto count `max(logical - (floor(log2(logical)) + hot), 1)`, `hot = 0` today; config keys, build-time macros override (7.1, owner).
6. Every worker takes every set; `eIO` deleted; workers at normal priority (7.2, 7.3).
7. Platform and IO affine threads start at `eHigh` (7.3).
8. Two `u32` config keys, `0` = auto; no environment variables (8, owner).
9. `Schedule.tla` checks the park/wake protocol (9).

## 14. Wake-up fan-out (W02.15, draft 2026-11-20)

Work chunk [W02.15](../plan/work/concurrency-fibers.md), owner rulings Q02.14 and Q02.17 in the [lane policy review](lane-policy-review.md). Inputs checked against `feat/wip` `c1b79c8d`. Markers as above. Replaces the wake rules of 6.3 where they differ.

### 14.1 Intent

A fan-out today reaches its helpers through a chain: the worker that pops wakes one peer, which pops and wakes one, so N helpers arrive after N hops of 5 to 10 µs (section 3). A task pushed from inside a running task wakes nobody until that task returns (Q02.17). The owner's rule (**Decided**, 2026-11-19): when the number k of runnable tasks is known, wake `min(k, parked)` directly; when it is not, wake two while tasks are still queued. Success is fan-out pickup latency (p99, widths 8 and 32, on 3 and 20 workers) at an idle cost the owner accepts.

### 14.2 Where the code wakes today

- `Schedule::push`: one `WakeByAddressSingle` when the pusher is not a worker, or on a Frame push with `wakeOnFramePush` (off by default).
- `Worker::handle`: after a pop, one wake if `queued() > 0` (the cascade). `queued()` sums all lanes, so while only lower work is queued that the reserve forbids, every pop wakes one peer that cannot take it (lane policy design 15.5).
- `rollFrame`: one wake when the reserve drops (`next < prev`) with lower work queued; `resetReserve`: one wake whenever lower work is queued. Stop: `wakeAll`.
- Fan-outs: `CompositeSlot::submit` pushes a stage's tasks one by one; it runs from `CompositePipeline::complete` → `dispatch`, which runs inside `onComplete` at the tail of the completing task (`Task.cpp`), so on a worker. `execOnStage` only enqueues into a slot and reaches the schedule through `submit`. The engines' module setup and shutdown loop `exec` from the main thread, which already wakes per push. The benchmark's fan-out (`LaneFloodBenchmark.cpp` `stageBody`) loops `exec` from a running stage and then waits on a `JoinCounter`, so its children wake nobody until the stage parks.

### 14.3 Where k is known: batch tasks and `parallelFor` (**Decided** by the owner 2026-11-20 in direction; shape **Proposal**)

State of `BatchTask` (checked on `feat/wip` `c1b79c8d`): `invoke()` is `_fnc(0)` with a `TODO`, `make_batch_task(fn, lane)` takes no size, nothing in the engine creates one; `CompositeSlot` counts it as one signal. A task holds exactly one fiber (`task->fiber()`), so one task object cannot run on several workers at once.

Owner's intent: a batch of size N runs its delegate N times, once per index `0..N-1`, in no guaranteed order, across as many workers as are free; worst case one worker runs all N. Completion is reported so the batch can be awaited later. Two forms:

- **Batch** (fire, await later): `auto batch = hg::batch(n, [](u32 index_) { ... }, lane);` returns an awaitable completion (`hg::await(batch)`), the same join the futures use. Ownership of the shared state is counted (`Arci`), so dropping the handle does not cancel or dangle.
- **`parallelFor(n, fn)`** (blocking the calling fiber): runs the batch and returns when all N indices are done. The caller takes part: it claims indices itself before it parks on the join, so the core that already has the data in cache does the work first, and a batch no one helps with costs no FIFO round trip (owner 2026-11-20, point 3). Outside a fiber the calling thread takes part the same way and waits on the batch's `Signal` (an `atomic::wait`), so a plain thread also gets helpers (plan's call, 2026-11-20).

**Revised by the owner 2026-11-24: part model.** The count is a `BatchCount` (`enum class BatchCount : u16 { eAuto = 0 }`, any other value is the count), and the callback gets the index and the resolved count, `fn(u16 index, u16 count)`. `eAuto` resolves to the worker count; the callback splits its data with `hg::sliceOf(range, index, count)` (Engine.Common `Algo/Slice.hpp`: an even split, a `std::span` for contiguous ranges, a `subrange` for other random-access ranges). A per-element callback cost one indirect call and one contended `fetch_add` per element; per part it costs one of each per part, and the inner loop is plain code. `u16` matches one compute-dispatch dimension (Vulkan's guaranteed `maxComputeWorkGroupCount` minimum, 65,535) and keeps the claim counter (`u32`, at most count plus shards) from wrapping. `parallelFor` borrows its callback as `FnRef` (it blocks until every part is done, and a shard that starts late only claims and stops without calling it); `batch` owns a `std::function` and points the state's `FnRef` at it. Consequence: `BatchCount { 0 }` is `eAuto`, so a count computed at runtime that is zero runs one part per worker; with `sliceOf` each gets an empty slice, but direct indexing would go out of bounds. The text below keeps the original element model for the record.

Mechanism: one shared batch state `{ fn, n, next: atomic<u32>, remaining: atomic<u32>, join }`; `k = min(n, workers)` shard tasks (for `parallelFor`, `min(n, workers) - 1` plus the caller) are pushed in the batch's lane, each loops `i = next.fetch_add(1)` while `i < n` and calls `fn(i)`; the one whose decrement takes `remaining` to zero signals the join. A shard that finds nothing left returns at once. Grain: one index per claim at first; a claim size is a later knob, decided by measurement. Nothing in the engine dispatches a `BatchTask`, so it leaves `DynamicStageDispatcher` and `CompositeSlot::disposeTask`; a stage that needs a fan-out calls `parallelFor` inside its task (plan's call, 2026-11-20). `BatchTask` and `make_batch_task` as they stand are replaced, not finished in place.

Wakes: the batch is the case where k is known exactly. The pushes of its k shards wake `min(k, parked)` (14.4 rule 1). `WakeByAddressSingle` only wakes a waiter that exists, so no parked count is needed; a call with nobody parked costs about 2 ns (section 3). A batch wake (`WakeByAddressAll`) is not faster than k single wakes (section 3).

Continuations (checked, owner asked): `Future::then` pushes the continuation as a task through `execBoostable` when its producer completes (`Engine.Async/Future/Schedule.hpp` `scheduleContinuation`); only the engine's own forwarder for a flattened future runs inline (`runInline`). The continuation push follows 14.4 rule 1. `hg::async` is `Future<void>::ready(lane).then(fn)`, so the same.

### 14.4 The rule (**Proposal**, implementing Q02.14 and Q02.17)

1. **Every push wakes one**, from any thread, in every lane, unless it is quiet.
2. **A push is quiet** when the pusher's own worker pops next, so it is itself the awake worker for that task:
    - the re-push of a yielded or already-woken task in `Worker::handle`;
    - the first push of the dispatch that a completing task runs (`CompositePipeline::complete`), once per `complete` call, not per slot, and only on a worker. A chain of single-task stages therefore stays without a kernel call per stage, which was the reason for 6.3's quiet worker pushes;
    Everything else wakes, in particular `exec`, `async` and continuation pushes from a running task, the unpark in `Park.cpp` when a signaller sets a `Signal` from a worker, and every `promote` re-push (**Proposal**, builder check: of its three callers only the first hop of `await`'s boost is followed by a park; `Future.hpp` boosts from a continuation that keeps running, the `BoostCell` walk promotes up to 1,024 tasks, and `pushBoostable` reaches `promote` from any thread; and `pop` serves a due floor turn before Frame. Boosts are rare, so they wake rather than carry a flag through the boost path).
3. **The cascade** wakes after a pop only while *takeable* work remains: Frame depth above zero, or lower depth above zero with either `lowerRunning < workers - effectiveReserve(now)` or that lane's floor due (`now - lastStart >= floor`, which ignores the cap). The floor clause keeps today's cover of floor-due work, which otherwise waits for the park timeout, rounded up to whole milliseconds (**Proposal**, builder check). This removes the futile wake per pop of lane policy design 15.5. Count per pop: two, the owner's rule for unknown k (but see 14.8).
4. `wakeOnFramePush` is subsumed by rule 1 (a Frame push from a worker wakes). It is measured once in the "before" runs, then deleted with its config key and benchmark knob unless the numbers argue for it (the chunk's question).
5. `rollFrame`, `resetReserve` and stop are unchanged.

Mechanism (**Builder's call** within this): a `wake` flag on `push` and `pushBoostable` defaulting to waking, passed `false` at the two quiet sites; `CompositeSlot::submit` takes the flag for its first push from `dispatch`. `submit` pushes every task quietly under its spin lock `_mtx` and issues its wakes (n, or n − 1 for the quiet dispatch) after releasing it, so no kernel call runs under the slot lock (**Proposal**, builder check).

### 14.5 Cost

- Frame chain: unchanged for single-task stages, one quiet push per stage completion. A stage with n tasks now wakes n − 1 peers at dispatch (about 1.4 µs each on the dispatching worker, after the slot lock is released) instead of reaching them through the chain.
- New wakes: every mid-task push from a worker while some worker is parked. Each costs the waker about 1.4 µs and the woken worker one park cycle; when the pusher returns and takes the task itself first, the wake is futile. Gate: idle editor busy cores before and after (section 10's method), and Background throughput in the benchmark.
- Over-wake at fan-outs: k pushes wake up to k; each pop that still sees takeable work wakes up to two more. With more parked workers than k those extra wakes find nothing, so a fan-out of k can cost up to about 2k futile wakes on a wide machine. Measured, not guessed (14.7).

### 14.6 Model

`Schedule.tla` follows the code: the push wakes unless quiet, the re-push in the worker loop is quiet, the cascade wakes up to two while takeable work remains (the takeable check reads the depths, `lowerRunning`, the reserve and `floorDue` in one step; today `WCasc` reads only the depth sum, so this is new modelling, abstracted like `WCasc`'s single read). New scenario: after pushing L, F holds its worker until L is done (a non-cooperating wait), so L can only run on a peer that parked before the push. Required: the committed configuration passes at N = 2 (N = 3 only if it finishes in about 15 minutes, Q02.22), and the mutation "no wake on a worker push" fails (`EveryTaskRuns` or the deadlock check: the peer stays parked, F never finishes). The existing mutations (a) to (h) are re-run; the cascade mutation (c) removes both cascade wakes. Once worker pushes wake, only quiet pushes need the cascade and N = 2 has one peer, so (c) may pass; if it does, it is recorded as latency, not liveness, as for (g), with no extra scenario built for it (**Proposal**).

### 14.7 Measurement

Two wake strategies for a fan-out, measured against each other (owner 2026-11-20: measure both):

- **Direct**: every non-quiet push wakes one (`min(k, parked)` for k pushes); the cascade wakes one while takeable work remains. The pusher pays every real wake, about 1.4 µs each, serially.
- **Tree**: a worker push wakes one only when it is the first of a burst (the lane was empty before it); the cascade wakes two while takeable work remains. The pusher pays one wake, the rest spread over the woken workers, in about log2 k hops.

And one fan-out shape against the FIFO: **caller participates** (`parallelFor`: the stage claims indices itself before it parks) against **push and wait** (today's benchmark: `exec` k children, then `JoinCounter::wait`).

Load matters (owner): idle machines over-represent wake and park costs, the real editor and game run a full pipeline with several views and scenes, and the hot path must stay simple under that load. So each configuration runs at three loads: idle (no flood), the cooperating flood and the non-cooperating flood, on 3 and 20 workers, fan-out widths 8 and 32 (`HG_BENCH_FANOUT`), three runs each, Debug plus one RelWithDebInfo pair if it builds. Reported: fan-out pickup and completion p99, frame p99, Background throughput, futile wakes where countable; and the idle editor's busy cores for the chosen strategy. "Before" is `feat/wip` with `wakeOnFramePush` off and on. **Done when** of the chunk: pickup p99 before and after with its idle cost, the model result, the owner's acceptance.

#### 14.7.1 Results (2026-11-20, spike `spike/wake-fanout` off `feat/wip` `c1b79c8d`, throwaway)

Spike: a `wakeMode` knob (0 = today's cascade, 1 = direct, 2 = tree), quiet pushes in the worker loop and in `CompositeSlot::submit` (wakes after the slot lock), the takeable cascade of 14.4 rule 3, and benchmark knobs `HG_BENCH_FANOUT`, `HG_BENCH_SHAPE` (0 = push and wait, 1 = caller takes part). Scheduler tests 134/134 in mode 0. Debug, 5900X, **under load from two other agent sessions** (builds), so "idle" is not idle and absolute numbers are high; the three modes of one point run back to back, so the comparison holds. Runs: 72 planned, 63 done (the run was stopped by the host on low memory; runs 1 and 2 are complete, run 3 misses nine 3-worker points). Medians over the runs, µs unless stated.

**20 workers, fan-out pickup p99** (today / direct / tree):

| Width, shape | idle | flood, cooperating | flood, non-cooperating |
|---|---|---|---|
| 8, push and wait | 148 / 153 / **80** | 169 / 232 / **87** | 239 / 224 / 229 |
| 8, caller takes part | 1,428 / 141 / **98** | 1,169 / 217 / **85** | 1,412 / **93** / 209 |
| 32, push and wait | 482 / 429 / **371** | 513 / 405 / 423 | 467 / 430 / **337** |
| 32, caller takes part | 6,397 / 454 / **374** | 1,539 / 442 / **296** | 4,776 / 433 / **293** |

**20 workers, frame p99** (ms, today / direct / tree): width 8 push and wait 5.96 / 6.01 / 5.47 idle, 6.50 / 6.25 / 7.19 non-cooperating; width 32 push and wait 9.36 / 9.13 / 7.91 idle; caller takes part, width 32: 52.6 / 8.74 / 7.91 idle, 32.0 / 8.32 / 7.40 non-cooperating.

**20 workers, futile wakes** (a pop that fails right after a park, per frame, today / direct / tree): width 8 push and wait 1 / 214 / 111 idle, 61 / 65 / 36 non-cooperating; width 32 push and wait 1 / 165 / 8 idle, 34 / 140 / 10 non-cooperating.

**Background throughput** (tasks/s, 20 workers, push and wait): within the run spread across modes (about 2,000 to 2,120 at width 8). With the caller taking part, today's mode drops to about 190 tasks/s (frames ten times longer); direct and tree 2,150 to 2,320.

**3 workers**: push and wait is capacity-bound and the three modes are equal (width 8 pickup about 618 idle, 1,218 non-cooperating; width 32 about 2,640 and 4,050). With the caller taking part, today's mode is 2.3 times slower than direct and tree at width 8 idle (1,414 against 610) and width 32 idle (6,320 against 2,600); direct and tree are equal.

Reading:

1. **Today's rule fails the caller-takes-part shape**: the helpers are pushed quietly from a running worker and wake nobody, so the caller runs every index alone (pickup ≈ width × 200 µs). This is Q02.17 measured; both new modes fix it.
2. **Tree is at least as good as direct** in pickup and frame time on 20 workers in 10 of 12 cells, and wastes far fewer wakes (width 32: 8 to 13 futile wakes per frame against 134 to 168). The pusher pays one wake, not one per task, which keeps the cost of a push constant under load.
3. **Under load the modes converge** (non-cooperating flood, width 8: 239 / 224 / 229): with few parked workers the wake rule matters little, as the owner expected. The differences live in the partly idle machine.
4. **Caller takes part costs nothing measurable** against push and wait under the new modes (tree, width 8: 98 against 80 idle, 85 against 87 cooperating; 3 workers equal). The benchmark spins and touches no data, so the cache benefit the owner expects is not measured here.
5. Wake calls with nobody parked are cheap (section 3) and not a cost signal; tree issues slightly more calls than direct and wakes fewer workers for nothing.

**Proposal**: the tree rule (mode 2): a worker push wakes one only when the lane was empty before it, a push from outside the workers always wakes one, the cascade wakes two while takeable work remains (Q02.14's "two while queued", Q02.23 answered by measurement), quiet re-pushes, `submit` wakes after its lock. `parallelFor` takes part in its own batch. `wakeOnFramePush` goes (subsumed). Not measured: RelWithDebInfo, a quiet machine, the idle editor's busy cores (gate before merge).

#### 14.7.2 Results (2026-11-23, feat/wake-fanout ef8dc894f vs feat/wip c1b79c8d, RelWithDebInfo)

72 runs, median of 3, the three variants interleaved per point. Cells: fan-out pickup p50 / p99 / frame time p99 in us, median of 3 runs; after adds wake calls per frame (sum over the frame's fan-out windows, can include unrelated wakes). Shape 0 = push and wait, 1 = caller takes part (pickup = start of the last claimed index). `(frames N)` = fewer than 2000 frames completed in the worst run.

| Width | Shape | Workers | Load | before wake=0 | before wake=1 | after (+ wake calls/frame) |
|---|---|---|---|---|---|---|
| 8 | 0 | 3 | idle | 410 / 611 / 8388 | 408 / 609 / 8424 | 408 / 611 / 8461 / 128 |
| 8 | 0 | 3 | flood-coop | 608 / 812 / 9790 | 608 / 812 / 9816 | 608 / 836 / 9831 / 134 |
| 8 | 0 | 3 | flood-noncoop | 608 / 1208 / 10403 | 608 / 1222 / 10430 | 608 / 1208 / 10400 / 132 |
| 8 | 0 | 20 | idle | 72 / 202 / 6008 | 93 / 209 / 6058 | 63 / 138 / 5743 / 128 |
| 8 | 0 | 20 | flood-coop | 87 / 266 / 6768 | 55 / 332 / 7748 | 43 / 338 / 6568 / 145 |
| 8 | 0 | 20 | flood-noncoop | 94 / 273 / 7498 | 52 / 254 / 7512 | 40 / 253 / 6563 / 132 |
| 8 | 1 | 3 | idle | 1401 / 1417 / 16130 | 407 / 609 / 8464 | 412 / 612 / 8483 / 112 |
| 8 | 1 | 3 | flood-coop | 806 / 1004 / 11711 | 607 / 652 / 9803 | 609 / 658 / 9810 / 128 |
| 8 | 1 | 3 | flood-noncoop | 1401 / 1417 / 15367 | 609 / 1401 / 10368 | 609 / 1401 / 10321 / 116 |
| 8 | 1 | 20 | idle | 1401 / 1409 / 16432 | 71 / 134 / 5642 | 56 / 91 / 5373 / 112 |
| 8 | 1 | 20 | flood-coop | 630 / 973 / 10256 | 38 / 114 / 5720 | 40 / 178 / 5683 / 125 |
| 8 | 1 | 20 | flood-noncoop | 1401 / 1405 / 15361 | 37 / 190 / 5700 | 40 / 208 / 5768 / 118 |
| 32 | 0 | 3 | idle | 2015 / 2622 / 21555 | 2014 / 2622 / 21671 | 2015 / 2626 / 21746 / 513 |
| 32 | 0 | 3 | flood-coop | 2214 / 2900 / 23086 | 2216 / 2896 / 23184 | 2213 / 2886 / 23212 / 530 |
| 32 | 0 | 3 | flood-noncoop | 3014 / 4016 / 27972 | 3012 / 4015 / 28033 | 3012 / 4015 / 27990 / 524 |
| 32 | 0 | 20 | idle | 302 / 509 / 8559 | 303 / 482 / 8308 | 253 / 453 / 8279 / 512 |
| 32 | 0 | 20 | flood-coop | 309 / 470 / 8448 | 387 / 771 / 9214 | 268 / 1485 / 34537 / 517 |
| 32 | 0 | 20 | flood-noncoop | 313 / 502 / 8968 | 389 / 787 / 9598 | 254 / 466 / 14945 / 514 |
| 32 | 1 | 3 | idle | 6204 / 6357 / 51987 (frames 1163) | 2009 / 2606 / 21518 | 2011 / 2607 / 21497 / 497 |
| 32 | 1 | 3 | flood-coop | 2416 / 3026 / 25027 | 2211 / 2882 / 23579 | 2212 / 2840 / 23059 / 512 |
| 32 | 1 | 3 | flood-noncoop | 4202 / 5403 / 41015 (frames 1633) | 3009 / 3185 / 28188 | 3007 / 4009 / 64137 / 507 |
| 32 | 1 | 20 | idle | 6204 / 6316 / 50783 (frames 1196) | 284 / 359 / 7316 | 243 / 269 / 6846 / 496 |
| 32 | 1 | 20 | flood-coop | 865 / 1534 / 12589 | 365 / 458 / 7988 | 246 / 271 / 6862 / 499 |
| 32 | 1 | 20 | flood-noncoop | 2880 / 4738 / 30980 | 369 / 492 / 8620 | 254 / 451 / 8244 / 497 |

Reading:

- At 20 workers after is at or below before in 8 of 12 pickup p99 cells; it misses in flood-coop at width 8 and 32 (shape 0) and against wake=1 in two width 8 shape 1 cells.
- Shape 1 before wake=0 shows the caller running alone (1409 us at width 8, 6316 us at width 32 idle); wake=1 and after both remove it.
- The frame-push wake alone closes most of the gap; after adds a little at idle and little under load.
- Wake calls per frame in the fan-out windows are about 4x width (can include unrelated wakes).

Re-measure (task-5c, shape 0, flood-coop, 20 workers, 7 runs per variant; one before-wake=1 width 8 run was lost to host memory pressure). Values from `task-5c-raw.log`; pickup p99 in us:

| Width | before wake=0 | before wake=1 | after |
|---|---|---|---|
| 32 | 543 median | 836 median | 453 median |
| 8 | ~257 (147-342) | ~283 (186-339) | ~383 (218-1030) |

Width 32 holds: the 5b miss came from outlier runs. Width 8 is worse after and varies a lot; this is the one open cell.

Frame time p99 tail (open, cause unknown, host noisy): it shows only in after, shape 0 push and wait under flood, and only in some runs.

- Width 8 coop: after 6.2 to 32.4 ms, before 5.8 to 9.6 ms (one before-wake=0 run at 12.5 ms).
- Width 32, 5b: 34.5 to 36.6 ms in 2 of 3 coop runs and 14.9 to 23.7 ms in 2 of 3 noncoop runs; before 10 ms or less.
- Width 32, 5c: clean in 7 of 7 runs (7.3 to 8.4 ms).
- Shape 1 is not fully clean (corrected 2026-11-24): width 32, 3 workers, flood-noncoop, after 64.1 ms against 28 to 41 ms before.
- Update 2026-11-24 ([reference measurements](../systems/scheduler/benchmarks.md#frame-time-spikes), issue [#224](https://github.com/Heliogrim/Heliogrim-Engine/issues/224)): the "after"-only build has spikes over 30 ms in every configuration, including one worker without a flood, and none at High priority class (0 of 32,000 frames, against 70 at Normal). The tail is most likely the host pre-empting the process while other sessions ran, and "after" ran last in every triple. Not settled until W02.16 re-measures on a quiet host.
- After ran last in every triple, so variant order is confounded with the memory pressure.

Decision recorded: the branch is kept as built (owner's tree rule, two cascade wakes). Merge waits for owner acceptance. Follow-up in W02.16.

### 14.8 Open for the owner

- Q02.23: with every non-quiet push waking (14.3), the cascade only matters for quiet pushes and lost races; at fan-outs its second wake mostly finds nothing (14.5). Keep two per pop as ruled, or one? **Suggested default**: build two as ruled, measure one as the alternative, decide on the numbers. Folded into 14.7 as the direct and tree strategies.
- Continuation demand (owner 2026-11-20): a system's fan-out (physics jobs, for example) goes to the end of the lane FIFO although it is the blocker of the system's next step, and switching to unrelated work costs cache. `parallelFor` with the caller taking part (14.3) covers the case where the caller waits for its own fan-out. Running an awaited, still-queued child on the waiting worker ("help first", the queue removal `promote` already does) is the general form; it is not proposed until the 14.7 numbers show the FIFO round trip matters under load.
