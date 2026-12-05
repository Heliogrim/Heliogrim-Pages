# Focus-Dependent Worker Priority (Design)

**Status**: <span class="hg-status design">design</span> Proposal, draft 2026-12-03, fix round 1 applied 2026-12-03, waiting for owner acceptance. Work chunk W02.19 in [concurrency and fibers](work.md), issue [#235](https://github.com/Heliogrim/Heliogrim-Engine/issues/235), evidence [#224](https://github.com/Heliogrim/Heliogrim-Engine/issues/224) and [reference measurements](../../systems/scheduler/benchmarks.md). Code read on `master` `54e630cc8` (`git show master:<path>`); every file:line below is from that commit.
**Related**: [worker policy design](worker-policy-design.md) (W02.8), [fibers and workers](../../systems/scheduler/fibers-and-workers.md), [affine threads](../../systems/scheduler/affine-threads.md).

Markers: **Ruling** = quoted owner decision. **Verified** = checked in code or a primary source. **Proposal** = this page, open to correction. **Owner call** = numbered in section 9 with its options and their cost; the default is a recommendation, not a decision. **Unverified** = listed in section 11. This page recommends; it decides nothing.

Rulings and goals this design rests on (verbatim):

- Chunk goal (not a ruling; owner text in the chunk, 2026-11-24): "Workers run above normal while the process has focus and normal otherwise; never High."
- Q02.9 (2026-11-12): "Worker policy, all five parts: park idle workers; count from cores against the hot non-worker threads; no IO workers, IO stays on the affine IO thread; OS priority for latency-critical affine threads instead of reserved cores; count from `Engine.Config`. Chunk W02.8."
- Q02.7 (2026-11-12): "Lift the one-worker override: auto worker count by default, `USE_WORKER_COUNT` to force. Done in W02.5."
- Q02.8 (2026-11-13): "Ageing is removed, not re-timed: three lanes by deadline, inheritance, wait boost, Frame-first allocation with caps under contention and a time floor; background falls behind under overload. [Lane policy exploration](lane-policy-exploration.md) (W02.13), implemented by W02.14." Nothing here changes lanes, ageing or the wait boost.

## 1. Today's facts (verified on master)

| Fact | Where |
|---|---|
| `enum priority: u8 { eTimeCritical = 127u, eHigh = 32u, eNormal = 8u, eLow = 0u }`; no above-normal step | `Engine.Scheduler/Thread/Thread.hpp:16-21` |
| `set_priority` maps eTimeCritical/eHigh/eNormal/eLow to `THREAD_PRIORITY_TIME_CRITICAL/HIGHEST/NORMAL/LOWEST` and calls `::SetThreadPriority` (`:68`); the enum's numbers are unused on Windows | `Thread.cpp:44-98` |
| No code compares `priority` values numerically: every reference passes a value through (clice `references` on the enum, 10 hits: `AffineThread.hpp:24`, `:120`, `AffineThread.cpp:22`, `IoThread.cpp:13`, `WinPlatform.cpp:32`, `Thread.hpp:106`, `:140`, the `AffineThread` test), and `set_priority` switches on it. The clice index is of a working tree, not master; the graph misses templates (Unverified for template code) | as cited |
| POSIX branch splits `[sched_get_priority_min, max]` of the current policy into quarters and calls `pthread_setschedprio`; under the default policy min = max, so every step lands on the same value (a no-op in effect, Unverified on a Linux build); `todo_panic()` at `:97` | `Thread.cpp:70-97` |
| `Thread::setPriority` (handle of another thread) exists and has no caller (clice `references`: 0, 2026-12-03); `self::setPriority` (current thread) is called only by `AffineThread` | `Thread.cpp:151-154`, `:193-199`; `Engine.Async/Affine/AffineThread.cpp:53` |
| `self::isWorker()` exists and reads a thread-local set by `markWorker` | `Thread.hpp:135`, `Thread.cpp:189-191` |
| Thread start argument is `void*`: `bool start(const std::function<void(void*)>& fnc_, IN void* args_)`; `Worker::start` passes `this`, `Worker::handle` casts back. Reported as a fact; this design does not extend it | `Thread.hpp:52`, `Worker.cpp:44`, `:81-86` |
| Workers never set a priority: they run at the OS default (normal) | `Worker.cpp:81-203` |
| `Worker` holds `thread::Thread _thread` privately and has no accessor to it | `Worker.hpp:171-172` |
| Affine threads: default `eNormal` (`AffineThread.hpp:24`); platform thread `eHigh` (`Support.Platform.Win32/WinPlatform.cpp:32`); IO thread `eHigh` (`Engine.IO.Dispatcher/IoThread.cpp:13`) | as cited |
| No audio affine thread and no render thread exist on master (the only `AffineThread` constructions outside tests are platform and IO); rendering runs as tasks on workers. The editor main thread sleeps on a flag after `start()` | `Editor.Main/Editor.Main.cpp:60` |
| `CompScheduler` owns the workers: `calloc` of `_workers` (`:77`), placement-new (`:82-84`), `start()` (`:89-95`); each `Worker` holds `thread::Thread _thread` (`Worker.hpp:172`), which owns the `std::thread*` and so the native handle (`Thread.cpp:116`) | `CompScheduler.cpp:42-98`, `CompScheduler.hpp:123-124` |
| `Schedule` lives only between `setup` and `destroy`: `_schedule = make_uptr<Schedule>()` at the start of `setup` (`:45`), `_schedule.reset()` at the end of `destroy` (`:161`) | `CompScheduler.cpp` |
| Park: `schedule->waitForWork(epoch, timeout)` (`Worker.cpp:201`) is `WaitOnAddress` on `_pushEpoch` (`Process/Schedule.cpp:103-110`); `wakeAll` (`:98-100`) | as cited |
| Destroy order in `CompScheduler::destroy`: wait ready, `requestStop` all, `wakeAll`, join, destruct, `free`, then `_workerCount = 0` (`:154`) | `CompScheduler.cpp:116-162` |
| `getWorkerCount()` returns the plain `_workerCount` with no lock (`:220-222`). Readers (clice `references`, working-tree index): `Task/Batch.cpp:113` and `:119` (`resolveCount`, `shardCount`, each `assertd(workers > 0)`), `LaneFloodBenchmark.cpp:486`, `:659`, `:719`, `TestSchedulerEngine.hpp:118`, `:122`. Which thread runs the `Batch.cpp` readers is Unverified; a batch is usually built inside a task, so on a worker (inference) | as cited |
| Engine stop: pipeline stop after module stops (`GameEngine.cpp:269`); shutdown: `_platform->tidy()` (`:326`), `_resources->destroy()` (`:329`), `_scheduler->destroy()` last (`:330`) | `Engine.Core.Game/GameEngine.cpp` |
| SDL events: the platform thread pumps (`WinPlatform.cpp:66-78`, `SDL_PollEvent` at `:77`); `SDL_AddEventWatch` (`:64`); `eventWatch` (`:199-224`) translates on the platform thread, hops a fixed list of types from other threads (`:207-221`) and drops the rest. `translateEvent` (`:226`) has no case for `SDL_EVENT_WINDOW_FOCUS_GAINED/LOST`: focus is dropped today | `Support.Platform.Win32/WinPlatform.cpp` |
| How platform events reach modules today: quit is emitted on the `GlobalEventEmitter` from a scheduled task (`scheduler::exec` + `getEmitter().emit(core::SignalShutdownEvent {})`, `:231-235`); resize, key and mouse go into `Input::get()->bufferEvent(...)` (resize at `:256-259`). Quit hops through `exec` because the platform thread "will deadlock itself (recursive) due to window ownership and close behavior" (`:229`) | `WinPlatform.cpp` |
| `GlobalEventEmitter` locks on every emit, stateless included: one shared `std::recursive_mutex _emitterMtx` (`GlobalEventEmitter.hpp:36`, `:117`) is handed to every per-type emitter (`:121-130`); `StatelessEventEmitterBase::emit` takes `EmitLockType_ lck { _mtx }` (default `std::unique_lock`) and runs the listeners under it (`EventEmitter.hpp:302-309`; stateful `:123-125`). So the quit path already blocks on an OS mutex on a worker | `Engine.Event/` |
| Window bookkeeping on the platform thread: the comment at `:166` says events emitted inside `SDL_CreateWindow` "precede registration and are dropped"; that holds for handlers that look the window up in `_windows`, which `makeNativeWindow` fills at `:168`; `destroyNativeWindow` (`:180-192`) erases the window from `_windows` and destroys it with no focus bookkeeping | `WinPlatform.cpp` |
| Work given to `exec` goes to the `Schedule`; the pipeline stop (`GameEngine.cpp:269`) does not drain it; workers leave on `_interrupt` with work still queued (`Worker.cpp:121`); `_platform->tidy()` schedules more (`GameEngine.cpp:325-326`) | as cited |
| `CompScheduler::setup` publishes `_workerCount` only after starting the workers (`CompScheduler.cpp:89-95`, `:97`); `destroy` reads `_workerCount` for wait-ready, stop, join and destruct (`:120-143`) | as cited |
| Spin lock types: `concurrent::SpinMutex` is `std::atomic_flag` (`SpinLock.hpp:11`); `concurrent::SpinLock` (`:15`) is a guard over a `SpinMutex&` with a non-atomic `_owns` flag; its `lock()` body (`:33-43`) is a bare `test_and_set` busy loop with no yield and throws if the same guard locks twice (`:35`). A lock member is a `SpinMutex`, taken through a local `SpinLock` guard; a shared `SpinLock` member would throw on contention | `Engine.Common/Concurrent/SpinLock.hpp` |
| `Scheduler::setup(u32, u32, ref<const LanePolicyConfig>)` is pure virtual (`Scheduler.hpp:57`); callers `TestSchedulerEngine.hpp:41`, `GameEngine.cpp:94-98`, `EditorEngine.cpp:131-135`; the engines hold `uptr<Scheduler>` (`GameEngine.hpp:62`); the only subtype is `CompScheduler` (clice type hierarchy), the test uses `TestCompScheduler` (`TestSchedulerEngine.hpp:35`) | as cited |
| Config keys the scheduler reads: `SchedulerConfigProperty { eWorkerCount, eWorkerReserve, eLaneSlice, eInteractiveFloor, eBackgroundFloor, eLaneReserve, eFrameWaitLimit }`. Keys are enum values (or strings: `IsConfigKey` accepts an enum, `StringView` or `CompileString`, `ConfigKey.ccm`); the scheduler keys are all enum values. Values are one of `std::monostate, bool, u32, f32, StringView, String` (`ConfigValue.ccm`): no enum value type. Defaults registered in `Editor.Boot/Boot/ConfigInit.cpp:102-113`; read by `GameEngine.cpp:94-98`, `Editor.Core/EditorEngine.cpp:131-135`, `LanePolicyConfig::fromConfig` (`Engine.Scheduler/LanePolicyConfig.cpp`) | `Engine.Config/Enums.ccm:28-37` |
| `LaneFloodBenchmark` is in `Heliogrim-Performance.Test` (`Performance.Test/LaneFloodBenchmark.cpp`), `DISABLED_Flood` at `:574`, workers from `HG_BENCH_WORKERS` (`:575`), "frames over 30 ms" reported at `:171`. It runs headless: `SchedulerModule::structuredRuntimeTest` (`Engine.Scheduler.Test/TestSchedulerEngine.hpp:105-140`) builds a `TestSchedulerEngine` (`:14-102`) with its own empty `Config` (`:70`), calls `setup(_workers, default_worker_reserve, _lanes)` (`:41`), runs the callback, then stop/shutdown/exit. No platform, no window | as cited |
| Build types: `Debug`, `Release`, `RelWithDebInfo`, `Profile`; `Profile` copies the `RelWithDebInfo` flags; the default type is `RelWithDebInfo` | `cmake/BuildType.cmake` |
| Existing exceptions in Engine.*: `Worker.cpp:95` and `Thread.cpp:161` throw `std::runtime_error`; `SpinLock::lock` throws at `SpinLock.hpp:35`. Not extended here | as cited |

## 2. The two priority forms

Base priorities from Microsoft Learn [Scheduling Priorities](https://learn.microsoft.com/en-us/windows/win32/procthread/scheduling-priorities): "The process priority class and thread priority level are combined to form the base priority of each thread." Relevant cells: Normal class: NORMAL 8, ABOVE_NORMAL 9, HIGHEST 10. Above-normal class: NORMAL 10, HIGHEST 12. High class: NORMAL 13, HIGHEST 15.

| Effect | A: thread `THREAD_PRIORITY_ABOVE_NORMAL` on workers | B: process `ABOVE_NORMAL_PRIORITY_CLASS` |
|---|---|---|
| Workers focused | 8 -> 9 (one level) | 8 -> 10 (two levels) |
| Distance to the #224 High reference (workers at base 13 in a High-class process) | 4 levels below | 3 levels below |
| Platform and IO threads (`eHigh` = HIGHEST) | stay 10, still above workers | 10 -> 12: the absolute level W02.8 gave them changes |
| Main thread | unchanged (it sleeps, `Editor.Main.cpp:60`) | 8 -> 10, no effect while it sleeps |
| Every other thread of the process (graphics driver, SDL, audio library, OLE threads; not enumerated) | unchanged at their own level | all lifted by two levels |
| Render | no render thread; render tasks run on workers | same |
| Child processes | unchanged | Verified: [CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw): "If none of the priority class flags is specified, the priority class defaults to **NORMAL\_PRIORITY\_CLASS** unless the priority class of the creating process is **IDLE\_PRIORITY\_CLASS** or **BELOW\_NORMAL\_PRIORITY\_CLASS**." Children start Normal either way |
| Foreground boost Windows already gives | kept: [Priority Boosts](https://learn.microsoft.com/en-us/windows/win32/procthread/priority-boosts): "When a process that uses NORMAL\_PRIORITY\_CLASS is brought to the foreground, the scheduler boosts the priority class of the process associated with the foreground window, so that it is greater than or equal to the priority class of any background processes." | the sentence names Normal-class processes only; whether an Above-normal-class process still gets it is Unverified |
| Calls per focus change | one `SetThreadPriority` per worker; needs worker handles (section 3) | one `SetPriorityClass(GetCurrentProcess(), ...)`; no handles, but the same store-and-apply lock as 3a (section 3: a flip against `setup` must not leave a stale value last) |
| Parked workers | a priority set on a waiting thread applies when it next runs | same |
| Access right | "The handle must have the **THREAD\_SET\_INFORMATION** or **THREAD\_SET\_LIMITED\_INFORMATION** access right." ([SetThreadPriority](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setthreadpriority)) | "The handle must have the **PROCESS\_SET\_INFORMATION** access right." ([SetPriorityClass](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setpriorityclass)) |

Levels against High: under form A the workers sit at 9 and the platform and IO threads at 10; under form B the workers sit at 10 and the platform and IO threads at 12. High-class threads start at 13 (NORMAL) and reach 15 (HIGHEST). Both forms stay inside the boostable range 0 to 15. Note for the benchmark: a console benchmark is never the foreground window owner (the terminal is), so it never gets the foreground boost; the #224 Normal numbers are without it (inference).

Expected effect: Unverified until measured. Threads of other processes and of this process can still pre-empt workers: Priority Boosts lists dynamic boosts for a window that "receives input" and for a thread whose "wait conditions ... are satisfied", and a boosted thread can pass base 9 or 10. So how many spikes go away is unknown before the owner run (section 6, owner call 27).

Not chosen, listed as a neighbour: [MMCSS](https://learn.microsoft.com/en-us/windows/win32/procthread/multimedia-class-scheduler-service) ("Each thread that is performing work related to a particular task calls the **AvSetMmMaxThreadCharacteristics** or **AvSetMmThreadCharacteristics** function"); its foreground category is 16-22, above High-class normal threads, which the chunk goal excludes ("never High").

Proposal (both forms): add `priority::eAboveNormal` mapped to `THREAD_PRIORITY_ABOVE_NORMAL` (owner call 2); the workers' "unfocused" value is `eNormal`, which is today's OS default, so an unfocused process is byte-for-byte today's priority.

## 3. How focus reaches the workers

Focus is a platform concern, the priority a scheduler concern; the platform emits, the scheduler reacts.

```hg-diagram
flowchart LR
    SDL[SDL focus gained or lost] --> Plat[WinPlatform translateEvent on the platform thread]
    Plat -->|focused-window set turns empty or non-empty| Sig[focus signal on the platform thread, owner call 6]
    Sig --> Root[engine composition root wiring]
    Root -->|setWorkerFocus, same thread, in order| Sched[CompScheduler under _priorityLock]
    Sched -->|form A: SetThreadPriority per worker| W[Workers]
    Sched -->|form B: SetPriorityClass once| P[Process]
```

**What "focused" means (owner call 15).** SDL window focus is keyboard focus of an SDL window, not "the process is in the foreground". Verified in SDL's source on its main branch ([SDL_windowsevents.c](https://github.com/libsdl-org/SDL/blob/main/src/video/windows/SDL_windowsevents.c), `WIN_UpdateFocus`): focus is lost when `GetForegroundWindow()` no longer returns the SDL window's HWND, checked on `WM_ACTIVATE`, `WM_NCACTIVATE`, `WM_KILLFOCUS` and `WM_ENTERIDLE`. A native file dialog or message box is its own top-level window and becomes the foreground window, so SDL reports focus lost while the process stays foreground. Whether the vendored SDL version has the same code is Unverified. Call 15 weighs SDL focus against a process-level signal.

**Platform side (Proposal).** `translateEvent` gains `SDL_EVENT_WINDOW_FOCUS_GAINED` and `_LOST` (SDL3 wiki: "Window has gained keyboard focus" / "Window has lost keyboard focus"). A focused-window set keyed by SDL window ID (`event_.window.windowID`) lives on the platform thread (no atomic): gained inserts, lost erases, `destroyNativeWindow` erases the window's ID before `SDL_DestroyWindow` (a focused window destroyed without a lost event cannot leave the set non-empty), and a duplicate gained or lost is a no-op. It signals only when the set turns empty or non-empty, so "focused means any engine window" (under call 15 (a)). A plain counter is not used: it drifts on duplicates and on a destroyed focused window. Whether the set and its edge signal are a separate unit that `WinPlatform` calls, and where its test lives, is owner call 26.

The signal is delivered synchronously on the platform thread, never through `scheduler::exec`. One thread produces every flip, so flips reach the scheduler in order and none can overtake a newer one. Copying the quit path would break both rules: two exec'd flips can run on two workers in either order, so the last writer under `_priorityLock` can be the stale one (workers above normal while unfocused), and the emitter's `std::recursive_mutex` would be taken on a worker. Quit needs `exec` for a window-close deadlock (`:229`); focus has no such reason. Which signal (event or hook) is owner call 6. Whether focus events also go on the `eventWatch` hop list (`:207-221`) is owner call 12; the windows are created and pumped on the platform thread, so the direct path applies (inference).

**Scheduler side: two options from the issue (owner call 3).**

- **3a, scheduler sets native handles from the signal path (default).** `CompScheduler::setWorkerFocus(bool)` (where it is declared: owner call 13; who may call it: owner call 19) runs on the platform thread. A `concurrent::SpinMutex _priorityLock` member, taken through a local `concurrent::SpinLock` guard, guards the desired state and the count of workers whose handles may be written (which count: owner call 14). The handle writes call `Thread::setPriority` (`Thread.cpp:151`, unused today) on each counted worker. No worker takes the lock (takers: the platform thread, and the main thread in `setup` and `destroy`); a spin mutex keeps the SpinMutex rule should a fiber ever call it.
  - `setup`: after starting the workers (`CompScheduler.cpp:89-95`), one critical section publishes the guarded count, reads the desired state and applies it. Otherwise a flip between start and the publish sees count 0, and `setup` later applies the state it read before that flip.
  - `destroy`: lock, copy the guarded count, clear it, unlock, before `requestStop`; then the stop, wake, join and destruct loops run as today. The lock is never held across `requestStop` or `join`: the guard's `lock()` is a bare busy loop (`SpinLock.hpp:33-43`), so any other taker would spin through the whole join, and a joined thread that needs the lock would deadlock. After the clear, no flip touches a handle, so no handle is used after `Thread::destroy`.
  - Lock hold (owner call 3, part 3.2). As written above, the main thread (base 8) holds a busy-wait lock across N `SetThreadPriority` calls in `setup`, while the platform thread (base 10) spins on the lock and raised workers (base 9) may occupy every core. Then the lock holder runs only when a core frees up or the OS boosts it; no bound is stated here (the OS anti-starvation boost is Unverified, no source fetched). Part 3.2 offers three ways to handle this.
  - Cost: one new lock and one state word in `CompScheduler`, N syscalls per focus change. The verifying-concurrency skill applies: TLA+ model `WorkerPriority.tla` + `.cfg` beside `CompScheduler.cpp`, neighbour `Process/Schedule.tla`, covering the ruled priority form; stress test of in-order flips from one thread against repeated setup and destroy.
- **3b, each worker re-applies at a checkpoint.** A `std::atomic<u8>` desired priority, a plain per-worker "applied" byte; each worker compares once per loop iteration (`Worker.cpp:121`) and calls `self::setPriority`. Cost: one relaxed load per task on the hot path, which the issue asks to avoid ("Pick the one that doesn't touch the hot path"); a busy worker reacts within one task, a parked one on wake. It is the only option that also works where a priority can only be set on the calling thread (macOS QoS, section 5). Home of the atomic: not in `Schedule`, which `setup` creates (`CompScheduler.cpp:45`) and `destroy` resets (`:161`): a flip before `setup` would be lost and a flip racing `_schedule.reset()` would write freed memory. The sound home is a `CompScheduler` member that lives as long as the scheduler, with each worker holding a pointer to it, or the desired state stored under `_priorityLock` and copied to the atomic in `setup`. Same verifying-concurrency duty for the atomic (TLA+ beside `CompScheduler.cpp`, neighbour `Process/Schedule.tla`, stress test; Relacy: owner call 21).

With form B (owner call 1) the scheduler side is one `SetPriorityClass` call per change and neither 3a nor 3b is needed, so call 3 part 3.1 is void; the lock is not: `setWorkerFocus` and `setup` still store and apply under `_priorityLock`, or a flip against `setup` can leave the stale value last. Part 3.2 still applies (one syscall instead of N). The model and stress test cover form B.

**When a priority write fails (owner call 17).** `set_priority` returns `::SetThreadPriority(...) == TRUE` (`Thread.cpp:68`) and `Thread::setPriority` passes that bool on; `SetPriorityClass` returns a `BOOL` too. A failure leaves the worker or process at its old level. The access right is Unverified (section 11), and a job object can pin the priority class (section 12). Call 17 picks the reaction.

**States (Proposal).**

- Start: focus unknown until the first event; workers start at `eNormal` (today). A window focused at creation may get its gained event inside `SDL_CreateWindow` (Unverified whether SDL sends it there). With the set keyed by SDL window ID, the handler needs no `_windows` lookup, so the event is not dropped by the `:166` rule if `translateEvent` sees it. Owner call 7 states both variants (accept the event by ID, or require the lookup) and the start query.
- Headless and server: no window, no event, workers stay `eNormal` unless the config pins a value (section 4).
- Minimise and alt-tab: both produce focus lost on the window (Unverified for minimise); alt-tab between two engine windows may give lost-then-gained, a non-empty -> empty -> non-empty flicker costing two rounds of N syscalls (owner call 8).
- Native dialogs: a file dialog or message box takes SDL focus (verified above), so workers drop to normal while it is open under call 15 (a).
- Shutdown: the scheduler stops last (`GameEngine.cpp:330`); the platform thread stops in `_platform->tidy()` (`:326`) first, so no focus signal arrives after it, and the signal never goes through `exec`, so no focus task sits in the `Schedule`. (Had it: an exec'd task may never run, since workers leave on `_interrupt` with work queued, `Worker.cpp:121`, or it races `destroy`; the lock and the cleared count make both safe.) No change to stop order.
- Races: a signal before `setup` is unreachable today: the platform thread starts in `_platform->setup()` (`GameEngine.cpp:91`) before `_scheduler->setup` (`:94`), but no window exists yet; if it happened, the state is stored with a guarded count of 0 and `setup` applies it in its critical section. Signal during `setup` or `destroy`: serialised by `_priorityLock` as above. Signal against park: the OS applies the priority to a waiting thread; no worker involvement. Out-of-order flips: none on the default path (one producing thread); only the hop list (owner call 12) could reorder them.

## 4. Config switch

Proposal: one new enum key `SchedulerConfigProperty::eWorkerPriority` (the scheduler keys are enum values), registered in `ConfigInit.cpp` beside the others (`:105`), handed to the scheduler as owner call 13 decides (a fourth `setup` argument or a setter before `setup`). Config values cannot be an enum type (`ConfigValue` holds `monostate, bool, u32, f32, StringView, String`), so a named mode enum is stored as `u32` and converted at the read. Values, value type (owner call 4), default (owner call 5) and where a bad value maps to the default (owner call 23) are owner calls. `TestSchedulerEngine` has its own empty `Config`, so the benchmark passes the value through a new `HG_BENCH_WORKER_PRIORITY` environment knob (owner call 10; plumbing owner call 24).

Tension for call 4 (quoted, the owner decides): the chunk goal says "Workers run above normal while the process has focus and normal otherwise; never High." A fixed above-normal value runs workers above normal while unfocused. Issue #235 asks for an "`Engine.Config` switch, so a dedicated server or a benchmark can pin a fixed priority." The issue is the spec, not a ruling; the chunk goal is not a ruling either.

## 5. Non-Windows

| Option | Linux | macOS |
|---|---|---|
| No-op (default) | today's POSIX branch already lands every step on one value under the default policy; nothing to add | same; no macOS build exists |
| Native equivalent | `setpriority(PRIO_PROCESS, tid, -1)` per thread: "under the current Linux/NPTL implementation of POSIX threads, the nice value is a per-thread attribute" ([setpriority(2)](https://man7.org/linux/man-pages/man2/setpriority.2.html)). Lowering nice needs a "suitable **RLIMIT\_NICE** soft limit" or `CAP_SYS_NICE`, else `EACCES`; and with autogroup "a thread's nice value has an effect for scheduling decisions only relative to other threads in the same task group" ([sched(7)](https://man7.org/linux/man-pages/man7/sched.7.html)), so it would not lift the game above other sessions | QoS: `userInteractive` "Used for work directly involved in providing an interactive UI" and `userInitiated` ([QualityOfService](https://developer.apple.com/documentation/foundation/qualityofservice)); setting it on another running thread is Unverified, so it needs option 3b |

Owner call 9 covers both. Either way the POSIX `set_priority` gets an `eAboveNormal` case that equals `eNormal` until a native equivalent is chosen, behind the existing `_WIN32` guard. No code design exists for the native option beyond this table.

## 6. Measurement protocol (later, owner-run)

- Build: `Heliogrim-Performance.Test` in an optimised build, `RelWithDebInfo` or `Profile` (`cmake/BuildType.cmake`; `Profile` uses the `RelWithDebInfo` flags), quiet host, the owner's machine (issue "Done when"); never Debug. Laptop: on AC power (section 12).
- Matrix: `LaneFloodBenchmark.DISABLED_Flood`, `HG_BENCH_WORKERS` 3 and 20, idle and flood (cooperating, as in the #224 A/B), focused-equivalent (`HG_BENCH_WORKER_PRIORITY` = fixed above normal) against unfocused (= fixed normal), alternating per run, 4 runs per cell, 8,000 frames per cell, so each cell is comparable with the #224 table.
- What the knob measures: "above normal against normal" in a console process. It never measures real focus or the foreground boost (the console process does not own the foreground window, section 2). The "focused" column is a stand-in.
- Report: frames over 30 ms and max per cell, next to the #224 High reference ("At High priority class, none of 32,000 frames went over 30 ms"), in [reference measurements](../../systems/scheduler/benchmarks.md). If focused cells still show spikes: owner call 27.
- Focus without touching the real window: the benchmark is headless, so the focused state comes from the config seam (owner call 10); no test injects input or moves focus.
- "No measurable cost to other processes" (owner call 11): 11a read back the base priority of every worker of an unfocused editor (must equal normal, today's value) plus idle CPU of that editor against an editor built from today's master; 11b a co-runner A/B: a fixed CPU-bound program timed beside an unfocused editor, with and without the change, 5 alternating runs. Both use an optimised editor build (`RelWithDebInfo` or `Profile`) for the change and for the master baseline. The owner moves focus by hand; no tool or injected input moves it.

## 7. Tests without timing

All in `Heliogrim-Engine.Scheduler.Test` unless named. A test that changes process-wide state (the test thread's priority, the process class) restores it in a scope guard that also runs when an `ASSERT_*` fails.

1. Mapping: `eAboveNormal` on the current thread, read back with `GetThreadPriority` = `THREAD_PRIORITY_ABOVE_NORMAL`; `eNormal` restores (`_WIN32` only).
2. Seam: `structuredRuntimeTest` with N workers, `setWorkerFocus(true)` then read back every worker through the readback accessor (owner call 16); `false` restores; a flip before `setup` is applied by `setup`'s critical section.
3. Config: `eWorkerPriority` = fixed normal ignores `setWorkerFocus(true)`; under call 4 (a) or (c) fixed above normal applies at start with no event; a bad value falls back to the default.
4. No window: `TestSchedulerEngine` start (no platform) leaves every worker at `THREAD_PRIORITY_NORMAL`.
5. Platform focus set (unit and target: owner call 26): gained/lost sequences for two windows signal only when the set turns empty or non-empty; duplicate gained or lost is a no-op; destroying the focused window empties the set and signals lost; fed by synthetic events, never real input.
6. Stress (verifying-concurrency): in-order focus flips from one thread (the platform thread's role) against repeated setup/destroy, for the ruled form; no use after free, no handle touched after destroy, final state matches the last flip. If owner call 12 adds the hop list, also reordered gained/lost pairs. Unverified: that one `CompScheduler` instance can run `setup`/`destroy` 200 times (`_fiberPool` persists across `destroy`); the plan checks this first.
7. Form A only, design choice: a characterisation test of the existing `Thread::setPriority` (`Thread.cpp:151-154`, no caller today) on a second thread, in its own test-only commit before any code calls it.

Restricted hosts: a job object can pin the priority class, so the readback tests 1, 2 and 3 can fail on a restricted runner (owner call 18).

## 8. Order of work

| Step | Gate |
|---|---|
| 0. Worktree `X:/Dev/C++/Heliogrim-CLion-wt/focus-worker-priority`, branch `feat/focus-worker-priority` off master, configure from PowerShell, `clice index -j 6` | design accepted |
| 1. `eAboveNormal` step + mapping test | owner call 2 |
| 2. Priority form: A characterisation test (test 7) or B process-class write | owner calls 1, 2, 17, 18 |
| 3. Scheduler API: `setWorkerFocus`, readback accessor | owner calls 1, 2, 13, 16, 19 |
| 4. Scheduler reaction under `_priorityLock` (3a or 3b, or form B) | owner calls 1, 2, 3, 14, 17, 19 |
| 5. TLA+ model and stress test | owner calls 1, 3, 14, 20, 21, 22 |
| 6. Config key, value type, default, mode into the scheduler | owner calls 4, 5, 13, 23 |
| 7. Benchmark knob | owner calls 4, 10, 24 |
| 8. Platform focus set and signal path, start state, flicker | owner calls 6, 7, 8, 13, 15, 25, 26 |
| 9. Focus events on the hop list (or not) | owner call 12 |
| 10. Non-Windows branch | owner calls 2, 9 |
| 11. `/review-branch` + verifying-concurrency | steps 1-10 done |
| 12. Owner measurement run, results in benchmarks.md | owner calls 10, 11, 27; owner's machine |
| 13. Push and PR | owner's go |

## 9. Owner calls

Every call: options, cost (effort, runtime cost, risk), recommended default. Calls 1-13 keep their numbers; 14-27 are new in fix round 1.

1. **Thread priority or process class?**

    | Option | Effort | Runtime cost | Risk |
    |---|---|---|---|
    | A: per-worker `THREAD_PRIORITY_ABOVE_NORMAL` | worker handles, section 3 protocol | N syscalls per change | workers one level up (9); other threads unchanged; keeps the foreground boost |
    | B: `ABOVE_NORMAL_PRIORITY_CLASS` | one free function, `bool scheduler::thread::setProcessAboveNormal(bool aboveNormal_) noexcept` in `Thread.hpp`/`Thread.cpp`, Windows-guarded; still `_priorityLock` and its model | one syscall per change | workers two levels up (10); platform and IO 12; every other thread (driver, SDL, audio library, OLE) lifted too; foreground-boost effect Unverified; conflicts with #235 (section 10) |

    Part 1.2: build only the ruled form (the other form's code and tests are not written), or build both behind a switch (twice the tests and model cases). Default A, only the ruled form built.
2. **New enum step.** (a) `eAboveNormal = 16u` between `eNormal` (8) and `eHigh` (32), Windows `THREAD_PRIORITY_ABOVE_NORMAL`, POSIX same as `eNormal`; no numeric comparison of `priority` values found (section 1). (b) No enum change: a worker-only member `bool Thread::setRaised(bool raised_) noexcept` mapping `true` to `THREAD_PRIORITY_ABOVE_NORMAL` and `false` to `THREAD_PRIORITY_NORMAL`, POSIX no-op. Cost: (a) one enum value and one switch case per platform, visible to every `priority` user; (b) one new member, no enum change, but a second priority path beside `set_priority`. Default (a).
3. **How focus reaches workers.**
    Part 3.1 (void under form B):

    | Option | Effort | Runtime cost | Risk |
    |---|---|---|---|
    | 3a: scheduler sets handles under `_priorityLock` from the platform thread | lock, setup/destroy critical sections, model | none on the hot path; N syscalls per change | priority inversion while the lock is held (part 3.2) |
    | 3b: worker checkpoint; atomic in `CompScheduler` (not `Schedule`, section 3) | atomic, per-worker byte, model, Relacy (call 21) | one relaxed load per task | the issue asks to avoid the hot path; needed for macOS QoS |

    Part 3.2, lock hold:

    | Option | Effort | Runtime cost | Risk |
    |---|---|---|---|
    | (i) apply inside the lock (section 3 as written) | least | lock held for N syscalls | unbounded spin of the platform thread while the main thread (8) waits behind raised workers (9) |
    | (ii) apply outside the lock: the lock guards state, count and a generation; each applier re-locks after applying and re-applies if the generation moved; `destroy` waits until no applier is in flight before `requestStop` | an in-flight counter and a re-check loop; a larger model | lock held O(1); a raced flip costs a second round of N syscalls | more states to model; `destroy` spins on in-flight appliers (bounded by one round of N syscalls by the platform thread, base 10) |
    | (iii) keep (i), spin with yield (`try_lock` plus `thread::self::yield()`) | a small loop, no new type | the spinner gives its core away | the holder can still wait behind base-9 workers; no bound |

   Default 3a with (ii).
4. **Config values and value type.** (a) `u32` 0 follow focus / 1 fixed normal / 2 fixed above normal. (b) `bool` "follow focus" only: cheaper, no fixed above normal, so the benchmark has no focused stand-in from config. (c) A named `enum class WorkerPriorityMode : u32 { eFollowFocus, eFixedNormal, eFixedAboveNormal }` in `Engine.Scheduler`, stored as `u32` in config (no enum value type exists) and cast at the read. Cost: (a) and (c) have three values; (c) adds one type and keeps magic numbers out of the code. Tension: a fixed above-normal value runs workers above normal while unfocused (section 4, quotes). Default (c).
5. **Default value.** Follow focus (the chunk goal for editor and game; servers have no window and stay normal anyway) or fixed normal (opt-in, zero behaviour change). Default follow focus.
6. **Focus signal path.** Both run on the platform thread, never through `exec` (section 3). 6A: a new `PlatformFocusEvent` emitted on the `GlobalEventEmitter` from the platform thread; the composition root (`GameEngine`/`EditorEngine` init) listens and calls the scheduler. Cost: one event type, the emitter stays the one signal path, but the emitter's shared `std::recursive_mutex` (`GlobalEventEmitter.hpp:36`, `:117`) is held while the listener runs N `SetThreadPriority` calls, and any worker that emits or subscribes a global event meanwhile blocks in an OS mutex. That is an exception to "no blocking OS wait on a worker" which the owner must accept; the quit path already takes this mutex on a worker (`WinPlatform.cpp:231-235`), 6A lengthens the hold. 6B: a focus hook on `Platform` (one callback slot, set by the composition root before `_platform->setup()` starts the platform thread, called on the platform thread); the platform owns focus tracking, the scheduler only reacts. Cost: one new `Platform` interface member and a second signal path beside the emitter; no OS mutex anywhere. Default 6B.
7. **Start state.** Part 7.1: normal until the first gained event, or query `SDL_GetWindowFlags` for input focus after `_windows.push_back` in `makeNativeWindow` (`WinPlatform.cpp:168`) (one more platform call, covers a missed initial event). Part 7.2, a gained event inside `SDL_CreateWindow`: (a) accept it by window ID (the set needs no `_windows` lookup; the window enters the set at creation if `translateEvent` sees the event); (b) require the `_windows` lookup like other handlers (the event is dropped per `:166`; the window stays out of the set until its next focus event, or until the 7.1 query). Cost: (a) no code beyond the set; an ID for a window whose creation then fails could stay in the set (Unverified whether SDL emits for it); (b) one lookup per event, start state depends on 7.1. Default 7.1 normal until the event, 7.2 (a).
8. **Alt-tab flicker.** Signal on every empty/non-empty change (two rounds of N syscalls per flicker); or debounce on the platform thread: a lost edge is held for an interval (proposal 100 ms) and checked on the next platform pump against a steady-clock stamp, no timer thread (more code, a state the tests must drive with a fake clock). Default no debounce.
9. **Linux and macOS.** No-op; or nice -1 on Linux (needs `RLIMIT_NICE` or `CAP_SYS_NICE`, limited by autogroup) and QoS on macOS (needs 3b). The native option has no code design; ruling it means a follow-up design first. Default no-op.
10. **Focused state in the measurement.** (a) Config seam (`HG_BENCH_WORKER_PRIORITY`, headless, repeatable; measures above normal against normal, never real focus or the foreground boost, section 6). (b) An owner run of the editor with a real window focused and unfocused by hand (real boost path, not repeatable, no 30 ms counter in the editor today). Default (a).
11. **"No cost to other processes".** 11a priority readback plus idle CPU against an optimised editor build of today's master (cheap, argues by equality with today; the readback tool for another process is named in the plan, Unverified). 11b co-runner A/B with a named CPU-bound program (direct, 5 more runs, needs the program on the owner's machine). Both: optimised build, focus moved by hand. Default 11a.
12. **Focus events on the `eventWatch` hop list.** Leave them off: a focus event raised on another thread is dropped like other unlisted types (none expected, the windows are pumped on the platform thread; Unverified), no reorder, no code. Or add both types: a hopped event is translated later through `postDetached` (`WinPlatform.cpp:218`), so it can overtake or trail a direct one and a gained/lost pair can arrive swapped; the platform then re-reads `SDL_GetWindowFlags` input focus per window instead of trusting the event (one SDL call per event, more code, test 6 grows). Default leave off.
13. **Scheduler API shape.** 13A: `virtual void setWorkerFocus(bool)` on `Scheduler` and the priority mode as a fourth `setup` argument: changes the pure virtual `Scheduler::setup` (`Scheduler.hpp:57`) and its three callers (`TestSchedulerEngine.hpp:41`, `GameEngine.cpp:94-98`, `EditorEngine.cpp:131-135`); `CompScheduler` is the only subtype; the composition root calls it through its `uptr<Scheduler>` with no cast; any holder of a `Scheduler` reference can call it (call 19). 13B: both only on `CompScheduler` (`setWorkerFocus(bool)` and a `setWorkerPriorityMode` setter called before `setup`): no interface or signature change, but the composition root must reach `CompScheduler` behind `uptr<Scheduler>`: 13B-i a `static_cast` at the root (one line per engine, unchecked if a second subtype appears), or 13B-ii a typed `ptr<CompScheduler>` member set where the scheduler is made (one member per engine). Default 13A.
14. **Which count does `_priorityLock` guard?** (a) `_workerCount` itself, made `std::atomic<u32>` because `getWorkerCount()` is read without the lock and likely on workers (`Batch.cpp:113`, `:119`; section 1); `destroy` then clears it before `requestStop`, so a task that builds a batch during the drain trips `assertd(workers > 0)` (`Batch.cpp:114`, `:120`). (b) A separate `u32 _priorityWorkers` guarded by the lock; `_workerCount` and `getWorkerCount()` stay as today. Cost: (a) no new member, behaviour change for `getWorkerCount`; (b) one member, no behaviour change. Default (b).
15. **What "focused" means.** (a) Any SDL window has keyboard focus (SDL events; a native dialog or message box of the process drops workers to normal while open, section 3). (b) A process-level signal: `WM_ACTIVATEAPP` through an SDL Windows message hook, or a foreground-window process-ID check (`GetForegroundWindow` plus `GetWindowThreadProcessId`) on each SDL focus event. Cost: (a) no Win32 code; dips during dialogs; (b) Win32 code in `Support.Platform.Win32`, one or two calls per event, matches the chunk goal's "the process has focus" (chunk text, not a ruling). Default (a).
16. **Readback accessor for tests.** (a) A public `[[nodiscard]] int CompScheduler::workerOsPriority(u32 index_) const` (native `GetThreadPriority` value, form A) or `processPriorityClass()` (form B), plus a const `Worker::thread()` accessor to its `thread::Thread` (new declaration in `Worker.hpp`) and a native-handle getter on `Thread` if none fits. (b) A test-only friend probe type declared friend in `CompScheduler` and `Worker`, no public member. Cost: (a) two or three public members used only by tests; (b) friend declarations in production headers. Under 13A the accessor sits on `CompScheduler` and the test casts its `TestCompScheduler`. Default (a).
17. **A priority write fails.** (a) Log once per failure kind and keep the stored desired state (the next flip retries). (b) `assertd` on failure (debug builds stop; restricted hosts fail every focus change). (c) Both. Cost: (a) a log line; (b) a debug stop on hosts that pin priority. Default (a).
18. **Readback tests on a restricted host** (job object pins the class, section 12). (a) The test fails, naming the failed write (no skip). (b) `GTEST_SKIP()` with a printed reason when the write returns false (a visible skip; the harness rule family is "no silent skip"). Cost: (a) a restricted runner stays red; (b) the check can pass without running. Default (a).
19. **Who may call `setWorkerFocus`, and how it is enforced.** Callers: the platform thread, and tests. (a) Contract in the declaration plus `::hg::assertd(not thread::self::isWorker())` at entry (`Thread.hpp:135`; fibers run on workers, so it covers them). (b) Contract only. Cost: (a) one assert, debug only; (b) nothing stops a worker from taking `_priorityLock`. Under 13B fewer types reach it. Default (a).
20. **Model invariants.** The verifying-concurrency skill asks for a wake-safety invariant; this protocol has no waiter and no park. (a) Mark wake-safety not applicable and check `NoHandleAfterDestroy`, `MutualExclusion` and the liveness `FinalMatchesLastFlip` instead. (b) Model the workers' park too (bigger model, no protocol step touches it). Default (a).
21. **Relacy under 3b.** Relacy is not vendored. (a) Vendor it (owner yes, a new dependency). (b) TLA+ and stress test only for the relaxed atomic. Void under 3a or form B. Default (a) if 3b is ruled.
22. **Where the queue-table row of the verifying-concurrency skill is updated.** The skill file is untracked in the main checkout and absent in worktrees. (a) Edit it in the main checkout after the model run, outside the branch's commits. (b) Leave the row to the branch that carries the skill files. Default (a).
23. **Where a bad config value maps to the default.** (a) In each engine's read (two copies). (b) A `fromConfig`-style helper beside `LanePolicyConfig::fromConfig` in `Engine.Scheduler` (one place, one test). (c) Inside `setup`. Default (b).
24. **Benchmark knob plumbing.** (a) A new `structuredRuntimeTest` parameter (every caller changes). (b) A `TestSchedulerEngine` member with today's behaviour as its default, set by the benchmark (no other caller changes). Either way `DISABLED_Flood` prints the value beside `fan-out width` (one line; drop it if not wanted). Default (b) with the print.
25. **Bundle of `PlatformFocusEvent`** (only under 6A). (a) `Engine.Platform`. (b) `Engine.Event`. Default (a). Void under 6B.
26. **Platform focus-set unit and its test target.** No `Support.Platform.Win32` or `Engine.Platform` test bundle exists on master (Unverified beyond the plan writer's check). (a) Extract a `FocusSet` type (focused window IDs plus the edge signal; no SDL calls; inputs: window ID with gained, lost or destroyed) into `Engine.Platform`, which `WinPlatform` calls, tested in a new bundle `Heliogrim-Engine.Platform.Test` (new CMake target). (b) Keep the set inside `WinPlatform` and test only through an editor run. Cost: (a) a new type, a new test target; (b) no unit test for test 5. Default (a).
27. **Focused runs still show spikes.** (a) Stop and report to the owner with the numbers. (b) Try the next level (form B, or `THREAD_PRIORITY_HIGHEST` for workers, base 10), never High class. Cost: (a) no code; (b) another run and possibly a design change. Default (a).

## 10. Conflicts

- Issue #235: "Leave affine threads (platform, IO, audio) at the priority W02.8 gave them." against form B: "class level also lifts the main/render thread" (issue) and, by the base-priority table, the platform and IO threads from 10 to 12. The issue is the spec, not a ruling; form B conflicts with it, form A does not.
- Issue #235 names an audio affine thread; master has none (section 1). Not a ruling conflict.
- Q02.9 ("OS priority for latency-critical affine threads instead of reserved cores") speaks only of affine threads; the chunk goal adds workers. No conflict found.
- Chunk goal against issue #235 on a fixed above-normal config value (section 4). Neither is a ruling; owner call 4.

## 11. Not verified

- Whether an `ABOVE_NORMAL_PRIORITY_CLASS` process still receives the foreground boost (Priority Boosts names Normal-class processes only).
- Foreground quantum boost and `Win32PrioritySeparation`: the [Context Switches](https://learn.microsoft.com/en-us/windows/win32/procthread/context-switches) page, fetched 2026-12-03, does not mention either; no source cited.
- That `std::thread::native_handle()` carries `THREAD_SET_INFORMATION` (expected from the CRT thread creation, not checked).
- That SDL sends focus lost on minimise; whether the gained event for a window focused at creation fires inside `SDL_CreateWindow`; which thread SDL focus events arrive on; that the vendored SDL matches the `WIN_UpdateFocus` code read on SDL's main branch.
- That the POSIX `set_priority` is a no-op under `SCHED_OTHER` on a real Linux build (no Linux build on master).
- macOS: whether QoS can be set on another running thread; `pthread_set_qos_class_self_np` signature (header not fetched).
- `sched(7)` autogroup quotes are short excerpts from the fetch, not full sentences.
- Which thread runs `Batch.cpp` `resolveCount`/`shardCount`; the clice index used for references is of a working tree, not master.
- The OS anti-starvation boost for a ready thread kept off the CPU (no source fetched), so no bound for call 3 part 3.2 (i).
- That one `CompScheduler` instance survives 200 `setup`/`destroy` rounds (`_fiberPool` persists).
- Whether a `Support.Platform.Win32` or `Engine.Platform` test bundle exists (taken from the plan writer, not re-checked).

## 12. Risks

- Power throttling and QoS. Microsoft Learn [Quality of Service](https://learn.microsoft.com/en-us/windows/win32/procthread/quality-of-service): "Processes which directly own a window (or are descendants of window owning processes) are assigned a QoS level according to their visibility and focus state": In Focus High, Visible Medium, "Minimized, or Fully Occluded" Low; Low "On battery, selects most efficient CPU frequency and schedules to efficient core." Also "Windows may lower the QoS policy of a foreground application to Medium QoS after a period of user inactivity" (on battery). So an unfocused or minimised editor, or a console benchmark whose terminal is unfocused, can run at a lower QoS on battery. That can skew the unfocused benchmark column and the 11a idle-CPU result. Mitigation: AC power, terminal focused for every cell. Whether the benchmark inherits its terminal's QoS is an inference from the quoted "descendants" sentence.
- Foreground boost as quantum: the claim that on Windows client editions the foreground boost is mostly a longer quantum, not a priority raise, is Unverified (Priority Boosts describes a priority class boost; no source on quanta fetched). Either way the call 10 knob does not capture it.
- Job objects: a job object can pin the priority class (Unverified, no source fetched); then `SetPriorityClass` and possibly `SetThreadPriority` fail on a restricted CI runner (owner calls 17, 18).
