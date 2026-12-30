# Frame Pacing (Exploration)

**Status**: exploration, written 2026-12-03, waiting for owner review. Work chunk W02.9 in [concurrency and fibers](../concurrency-fibers/work.md), umbrella issue [#84](https://github.com/Heliogrim/Heliogrim-Engine/issues/84). Nothing here is decided. Every choice is a numbered owner call in section 8 with a recommended default; a default is a recommendation, not a decision.

**Scope**: how a frame is paced per role (editor, game, headless): present mode, a frame cap and where it waits, present-wait pacing, an idle throttle, an unfocused throttle, the headless tick rate, input latency and timer resolution. Out of scope: implementation, a plan, benchmarks, the render graph, W02.11 content.

Markers: **Ruling** = quoted owner decision, verbatim. **Run ruling** = made on the owner's behalf during the W02.14 run (lane policy review section 2). **Verified** = read in code on `master` `54e630cc8` or in a cited primary source. **Proposal** = this page. **Not verified** = no source.

## 1. Today (verified on `master` `54e630cc8`; PR #343 at `e3db167a0`)

Nothing paces a frame. The pipeline drives itself; there is no main loop thread.

| # | Fact | Where (master) | #343 |
|---|---|---|---|
| T1 | `start()` dispatches the static tasks, then calls `startFrame()` | `src/Engine.Scheduler/Pipeline/CompositePipeline.cpp:113-126` | unchanged |
| T2 | The last `complete()` of a frame calls `startFrame()` at once, unless stopping | `CompositePipeline.cpp:271-280` | unchanged |
| T3 | `startFrame()` rolls the schedule frame and dispatches the roots; no wait, no sleep | `CompositePipeline.cpp:302-322` | unchanged |
| T4 | `setMaxInFlight` accepts only 0 or 1 (`shortcut` comment) | `CompositePipeline.cpp:239-245` | unchanged |
| T5 | Present mode preference: Mailbox, then Immediate, then FIFO as fallback | `src/Engine.Graphics/Swapchain/VkSurfaceSwapchain.cpp:306-321` | unchanged |
| T6 | Image count `minImageCount` or 2, clamped to max; `assertd(length == 2uL)` | `VkSurfaceSwapchain.cpp:59-63` | unchanged |
| T7 | `acquireNextImageKHR` with timeout `UINT64_MAX` | `VkSurfaceSwapchain.cpp:175-189` | unchanged; #343 adds a `SpinLock` on the graphics queue's submit mutex around `presentKHR` in both `presentNext` overloads |
| T8 | `RenderTickStage` is a repetitive task that calls `tickTargets()` every frame | `src/Engine.Graphics.Schedule/RenderTickStage.cpp:33-42` | unchanged |
| T9 | `tickTargets()` renders every target from `selectInvokeTargets()`; the stats report is a TODO | `RenderTickStage.cpp:48-88` | unchanged |
| T10 | `selectInvokeTargets()` filters on `active() && ready()` only; no dirty check | `src/Engine.Graphics.Scene/RenderSceneManager.cpp:172-174` | unchanged (only a namespace in the header) |
| T11 | `RenderTarget::next()` waits on a fence with `UINT64_MAX`, then acquires | `src/Engine.Graphics.Render/RenderTarget.cpp:400-420` | legacy path unchanged; a driven target takes `drive()` instead, which calls `acquireNext` the same way |
| T12 | Sync defaults: `_enforceCpuGpuSync` and `_onTheFlight` true; one frame ahead | `RenderTarget.cpp:44-45`, `:261-268` | unchanged |
| T13 | `Viewport::shouldTick()` returns true; `render()` rebuilds the view only on `viewHasChanged()` and never skips the GPU render | `src/Editor.UI/Widget/Viewport/Viewport.cpp:74-76`, `:363-373` | mount picks a graph v2 driver if one exists (+6 lines); render path unchanged |
| T14 | `Timing::updateTimings()` stores the delta in seconds (`us / 1'000'000.f`) | `src/Engine.Core/Timing.cpp:16-25` | unchanged |
| T15 | `getDeltaTime(std::chrono::seconds)` returns that value divided by 1000 | `Timing.cpp:31-33` | unchanged |
| T16 | Physics calls the seconds overload and passes it to Jolt `Update` | `src/Engine.Physics.Schedule/PhysicsTickStage.cpp:34`, `:47` | unchanged |
| T17 | `RenderScenePipeline` is added only by `Graphics::setup()`; `setupHeadless()` adds no pipeline | `src/Engine.Graphics.Core/Graphics.cpp:197-198`, `:268-289` | `setupHeadless` gains an `instanceNext_` parameter; no pipeline |
| T18 | The only headless engine is the GPU test harness; its `start()` only sets the state | `src/Engine.Graphics.Gpu.Test/Harness/HeadlessEngine.hpp:15-56` | `start()` unchanged; the harness passes an instance `pNext` chain to `setupHeadless` |
| T19 | `hg::sleep` sleeps the thread in Debug and calls `todo_panic()` otherwise | `src/Heliogrim/Async/Sleep.cpp:6-17` | unchanged |
| T20 | Bounded park timeouts are whole milliseconds, at least 1 ms | `src/Engine.Scheduler/Process/Schedule.cpp:318-340` | unchanged |
| T21 | No fps, vsync, present mode or pacing key in `Engine.Config`; the only frame key is the scheduler's lane wait limit `eFrameWaitLimit` | `src/Engine.Config/Enums.ccm:28-37` | unchanged |

Open code points, checked for this page:

- **(a) Headless.** `Application::setup(headless_)` (`src/Engine.Graphics/Application/Application.hpp:35`, `_headless` at `:47`) only changes instance creation and the failure path (`Application.cpp:104`). #343 adds an instance `pNext` parameter for validation features; no pacing change. `Graphics::setupHeadless` is called only by the GPU test harness (T17, T18). No headless or server engine runs a `CompositePipeline` today. If one ran without `RenderTick`, T2 would start frames back to back on a worker: task graph design 11 says the same (section 2).
- **(b) Editor viewport.** An unchanged viewport renders every frame (T10, T13). #343 keeps this: `invokeRenderTarget` sends a driven target to `drive(nextFrame())` every tick.
- **(c) Delta units.** Raw delta is already seconds (T14). The seconds overload divides again (T15). Jolt documents `Update` as "The world steps for a total of inDeltaTime seconds" (`vendor/jolt/include/Jolt/Physics/PhysicsSystem.h:157`). Physics therefore steps at 1/1000 of real time. This is finding F1; the page does not design around it.
- **(d) Who waits.** `RenderTick` runs as a scheduler task. A worker converts its thread to a fiber (`src/Engine.Scheduler/Worker/Worker.cpp:92`), pops tasks (`:128`) and runs them on a pool fiber (`:134-140`). So the fence wait (T11) and the acquire (T7) are OS blocking waits on a worker fiber. With FIFO the acquire would block until a vblank frees an image (blocking behaviour per driver: not verified). That the acquire rarely blocks under Mailbox is not verified: with 2 images (T6) Mailbox has no spare image, so the acquire may block at vblank today, and F2 may already bite under Mailbox. This is finding F2.

## 2. Rulings this page builds on (verbatim)

- **Q02.9** (`docs/plan/work/concurrency-fibers.md:282`): "(2026-11-12) Worker policy, all five parts: park idle workers; count from cores against the hot non-worker threads; no IO workers, IO stays on the affine IO thread; OS priority for latency-critical affine threads instead of reserved cores; count from `Engine.Config`. Chunk W02.8."
- **Q02.8** (`concurrency-fibers.md:283`): "(2026-11-13) Ageing is removed, not re-timed: three lanes by deadline, inheritance, wait boost, Frame-first allocation with caps under contention and a time floor; background falls behind under overload. (...)" The cut tail links the lane policy exploration (W02.13), implemented by W02.14.
- **Q02.4** (`concurrency-fibers.md:285`): "No single submit thread. Multi-threaded submission was a reason for choosing Vulkan and stays a capability. Rule: each `VkQueue` has one owner at a time (external synchronisation per queue, never a global submit lock); distinct queues submit concurrently from different threads or fibers. Graphics and present submit from the frame's submit stage on whichever fiber runs it; the transfer queue for streaming uploads is owned by an `AffineThread` fed by storage completions. S14 may later split graphics submission across queues."
- **Q02.11 to Q02.22** (`docs/architecture/lane-policy-review.md:3`): "All questions Q02.11 to Q02.22 are decided (table below section 1); the open ones moved to W02.15 and W02.16." Rows that touch pacing (table "Owner decisions, 2026-11-19", from `:26`):
  - Q02.12 (`:31`), Frame wait: "250 µs for now". Design 15.7 (`lane-policy-design.md:433`): "default 250 µs for now."
  - Q02.18 (`:37`), stale reserve: "As suggested: a wait-trigger raise refreshes the staleness clock. A 250 ms frame is a stalled process".
  - Q02.19 (`:38`), timer resolution: "As suggested: documented, no `timeBeginPeriod`". Design 15.7 (`lane-policy-design.md:436`): "documented, no `timeBeginPeriod`. The bounded park waits in milliseconds; where the system rounds waits to its 15.6 ms tick, the 8 ms Interactive floor overshoots. Revisit when a machine shows it (a 5 ms floor was served after 5.2 to 5.8 ms on the owner's machine)."
  - Q02.21 (`:40`), boost into Frame: "As suggested and designed".
  - Still open: Q02.13 and Q02.16 (W02.16), Q02.14 and Q02.17 (W02.15), Q02.15 (editor run), per `concurrency-fibers.md:301`. Pacing touches Q02.13 only through the Frame reserve; see owner call 19.
- **Run rulings** (lane policy review section 2, made during the run): R1 (`lane-policy-review.md:57`), the Frame reserve "holds while frames run, sized by peak Frame demand over 8 frames"; R15 (`:71`), "A reserve older than `reserveStaleMillis = 250` counts as its minimum; a stopped pipeline resets the reserve". Q02.18 confirms the staleness rule.
- **Fixed step** (`docs/architecture/engine-loop-exploration.md:723`): "**Decided (owner, 2026-11-14)**: both, selectable per project with both time sources (5.1d); arguments in 5.1a, effect on the loop in 5.1b; motion-blur sub-frames deferred". Section 5.1d (`:265`): "The owner decided to support both step modes, combined with both time sources, selectable per project; a compile flag only where a setting would cost at runtime." The table there names "**Auto-pace** (wall clock; paced by W02.9)" (`:269`). This page does not reopen the step. Section 4.9 covers what auto-pace means for the gate.
- **Render cadence** (`engine-loop-exploration.md:722`): "**Owner direction 2026-11-14 (5.2a)**: no full copy; the scene's phase-flagged broadcasts feed differential patches into the render replica, and the graphics cycle runs on its own cadence across engine-loop stages."
- **Q15.1** (`docs/plan/work/render-graph-gpu-driven.md:108`): "Baseline GPU is the RTX 4070. Frame budget stays the proposed 16.6 ms at 1440p until the owner states otherwise."
- **Q12.2** (`render-graph-gpu-driven.md:109`): "Shared with S12: RDNA3 and Ada Lovelace class, mesh shaders and ray query required. W15.0 records the feature matrix against that class only."
- **Task graph design 11** (`docs/architecture/task-graph-design.md:374`): "Open for the owner: a headless role (S58) without Graphics drops `RenderTick`, which is the only stage that holds the frame against the GPU; nothing in this design paces a frame without it. Not a regression, but the first headless run will spin."
- **Worker policy goal 1** (`docs/architecture/worker-policy-design.md:58`): "An idle editor's worker threads use near-zero CPU, apart from the one worker that runs the frame chain. The frame is never paced: `CompositePipeline` starts the next frame when the last node completes and the swapchain prefers mailbox, so one worker (and the GPU) runs frames back to back even when nothing changes. Pacing is not this chunk (**Decided**: its own work package with an exploration, W02.9). The target here is that the other workers stop costing anything."

Line 284 of the engine loop page ("The server role uses fixed with auto-pace.") is not an owner ruling. It sits in the owner-marked section 5.1d, but in the "Constraints between them" paragraph after the proposed settings, not in the owner's sentence (`:265`) or the decision row (`:723`); it came in with the page's first commit (Pages `eda97b7`). Owner call 6 does not lean on it.

Two more rules the page builds on:

- **Scheduler stops last** (`docs/architecture/engine-stop-teardown-exploration.md:9`): "**The scheduler stops last, and this stays so**: module stops can spawn tasks and rely on frames (housekeeping)." The fix brief gives it as a binding owner rule: "the scheduler stops last; never move the pipeline stop ahead of the module stops."
- **Never block a worker** (`docs/systems/scheduler/fibers-and-workers.md:275`, a pitfall on a page that describes shipped code, not an owner ruling; links dropped): "**Never block a worker.** A `std::mutex`, `std::condition_variable`, `Sleep` or blocking IO inside a task takes the whole worker out. Use the waitables; put blocking third-party calls on an affine thread."

## 3. External facts

| Fact | Source |
|---|---|
| FIFO "waits for the next vertical blanking period"; MAILBOX replaces a queued request; IMMEDIATE "does not wait"; FIFO is "the only value of `presentMode` that is required to be supported" | [VkPresentModeKHR](https://docs.vulkan.org/refpages/latest/refpages/source/VkPresentModeKHR.html) |
| FIFO_LATEST_READY is "tear-free", "behaves much like" FIFO, and at each vblank dequeues "until the latest ready is found"; promoted to a KHR extension | [VK_EXT_present_mode_fifo_latest_ready](https://docs.vulkan.org/refpages/latest/refpages/source/VK_EXT_present_mode_fifo_latest_ready.html) |
| present_wait lets an app "wait for present operations to complete" and "control the pacing"; it requires VK_KHR_present_id | [VK_KHR_present_wait](https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_present_wait.html) |
| DXGI waitable object: rendering does not begin "while a frame is still being presented"; max latency 1 by default | [DXGI_SWAP_CHAIN_FLAG](https://learn.microsoft.com/en-us/windows/win32/api/dxgi/ne-dxgi-dxgi_swap_chain_flag), [SetMaximumFrameLatency](https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_3/nf-dxgi1_3-idxgiswapchain2-setmaximumframelatency) |
| A Vulkan equivalent of the waitable object | not verified |
| Independent flip lets DWM sleep; whether a Vulkan swapchain gets it | [flip model](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/for-best-performance--use-dxgi-flip-model); Vulkan part not verified |
| VK_NV_low_latency2 gives "timing suggestions on when to start the recording of new frames" via `vkLatencySleepNV` before input sampling | [VK_NV_low_latency2](https://docs.vulkan.org/refpages/latest/refpages/source/VK_NV_low_latency2.html), [Reflex](https://developer.nvidia.com/reflex) |
| AMD Anti-Lag 2 is called just before input is polled | [Anti-Lag 2](https://gpuopen.com/anti-lag-2/), [integration guide](https://gpuopen.com/learn/integrating-amd-radeon-anti-lag-2-sdk-in-your-game/); exact quotes not verified |
| `timeBeginPeriod` no longer affects global resolution since Windows 10 2004; Windows 11 may ignore it for occluded or minimised windows | [timeBeginPeriod](https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timebeginperiod), [SetProcessInformation](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setprocessinformation) |
| `CREATE_WAITABLE_TIMER_HIGH_RESOLUTION` exists for "short expiration delays on the order of a few milliseconds", Windows 10 1803 and later | [CreateWaitableTimerExW](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createwaitabletimerexw) |
| Whether `vkQueuePresentKHR` or acquire blocks the calling thread under FIFO on Windows drivers | not verified |
| A high-resolution waitable timer leaves the global timer resolution unchanged | not verified; the CreateWaitableTimerExW page above does not say it |
| Under FIFO with one frame ahead and no cap, the CPU blocks in acquire or the fence after input was sampled, and queued frames add latency | not verified |
| With 2 images, MAILBOX has no spare image, so acquire may block until vblank | not verified |
| With 2 images under FIFO, a frame slightly over the refresh interval waits for the next vblank, so the rate drops to half refresh | not verified |
| Fixed step with an accumulator and interpolation | [Fix Your Timestep!](https://gafferongames.com/post/fix_your_timestep/) |

## 4. Candidates

### 4.1 Present mode policy

| Mode | Effort | Runtime cost | Risk |
|---|---|---|---|
| FIFO | one line in `selectPresentMode`, per-role parameter | caps GPU at refresh; acquire may block (F2); with no cap and one frame ahead, the CPU blocks after input was sampled and queued frames add latency (not verified) | blocking wait on a worker fiber until F2 is fixed; low latency needs the gate cap (4.2) or present_wait (4.3); with 2 images a frame just over the refresh interval drops to half refresh (not verified) |
| MAILBOX (today) | none | renders at full speed and discards frames (not verified; with 2 images there is no spare image, so acquire may block at vblank) | idle editor burns GPU and one worker (goal 1); F2 may already bite |
| FIFO_LATEST_READY | device extension enable plus mode probe | like FIFO, lower queue latency | new extension; per-driver support |
| IMMEDIATE | none | tearing, lowest latency | tearing; not for the editor |

Per role, the mode is owner call 7. The extension is owner call 8.

### 4.2 Frame cap and where it waits

A cap delays `startFrame()` (T2) until a deadline. The wait must not be an OS blocking wait or a `std::mutex` on a worker fiber. The proposal puts the mechanism in the scheduler, which owns the frame start; the seam and the timer's thread are owner call 20.

| Where it waits | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. No cap; FIFO paces | none | GPU at refresh, CPU waits inside acquire | F2; nothing paces headless or minimised windows |
| B. Deferred `startFrame`, woken by the bounded park timeout | small; reuses T20 | no extra thread | millisecond resolution; Q02.19 documents that waits may round to the 15.6 ms tick, so a 60 Hz cap could miss by a tick; measured there: "a 5 ms floor was served after 5.2 to 5.8 ms on the owner's machine" |
| C. Deferred `startFrame`, woken by a high-resolution waitable timer on an affine thread | medium: one affine thread or a timer on an existing one | one wake per frame on that thread | Windows only; other platforms need their own timer (not checked) |
| D. Spin-wait tail on a worker | small | one core busy | contradicts goal 1 |

Sketch of the seam for B and C (proposal, C++23):

```cpp
namespace hg::engine::scheduler {
	enum class FrameStart : u8 { eNow, eAtDeadline, eOnWake };

	// owned by CompositePipeline; complete() asks it instead of calling startFrame() directly
	class FrameGate {
	public:
		[[nodiscard]] FrameStart onFrameEnd(std::chrono::steady_clock::time_point now_) noexcept;
		// any wake source (deadline timer, input, dirty mark) ends a deferred gap exactly once
		void wake() noexcept;
	};
}
```

```hg-diagram
flowchart LR
    C["complete(): last node"] --> G{"FrameGate::onFrameEnd"}
    G -->|eNow| S["startFrame()"]
    G -->|eAtDeadline| T["timer on affine thread"] --> W["wake()"] --> S
    G -->|eOnWake| E["input, dirty mark, focus"] --> W
```

### 4.3 present_wait pacing

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| None (today) | none | none | no feedback on when a frame became visible |
| present_id + present_wait | two device extensions, a wait per frame | one blocking wait per frame | the wait is OS blocking: it needs an affine thread (rule), not a worker |
| Seam only: record present ids, no wait | small; enables VK_KHR_present_id (device extension) | none | no pacing gain until used |

### 4.4 Idle throttle for the editor

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. Frame on wake only: no frame until input, a dirty mark or a timer | large: dirty tracking across scene, Reflow, viewport, play session | near zero while idle | a missed dirty source shows a stale image |
| B. Low idle rate: frames continue at an idle rate, render skipped when not dirty | medium | one short frame per idle period | still wakes; lower risk of stale UI |
| C. FIFO only | small | frames at refresh | goal 1 not met for the frame worker |

Wake sources (proposal): OS input to an engine window, a scene change mark, a Reflow layout or paint invalidation, an asset reload, a running play session or animation preview.

More sources to name. Each one missed shows a stale image:

- window resize, DPI change, swapchain out of date;
- streamed mips and async loads finishing;
- pipeline or shader compiles finishing;
- GPU readbacks (picking);
- UI timers (caret blink, tooltips, progress bars);
- live tool screens (profiler, audio meters);
- the log console;
- file watcher and hot reload;
- OS drag and drop.

`wake()` is called from the platform and IO threads. It must be safe from any thread.

The list is owner call 13.

### 4.5 Unfocused and minimised throttle

- Minimised: no surface to present to; acquire may return out of date (driver behaviour not verified).
- Unfocused: the window may still be visible.
- Occluded: Windows 11 may coarsen timers for the process (section 3), so a timed wake comes later than asked.
- A play session in an unfocused editor may need full rate (a second monitor). Owner call 14 covers it.
- W02.19 (unaccepted) proposes worker priority above normal while an engine window has focus. A pacing rate that follows focus would read the same focus signal. Whether both share one hook is not settled; owner call 14.

### 4.6 Headless tick rate

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. Frame per due step: gate waits until the next fixed step is due | small once 4.2 exists | one wake per step | needs the fixed-step loop (W02.11, not built) |
| B. Fixed tick rate setting | small | one wake per tick | duplicates the step rate |
| C. Run free | none | one core busy | the spin of task graph design 11 |

### 4.7 Input latency

- The engine loop page puts view sampling per frame and late (`engine-loop-exploration.md:257`). A cap that waits before input poll, not after, keeps that path short. Where the gate waits relative to `InputTick` is part of owner call 9.
- Reflex (VK_NV_low_latency2) and Anti-Lag 2 both sleep before input sampling (section 3). A gate wake point is the seam where such a sleep could go. Adopting either is a new extension or dependency; owner call 15.

### 4.8 Timer resolution

- Q02.19 rules "no `timeBeginPeriod`". This page does not reopen it.
- That a high-resolution waitable timer leaves the global resolution unchanged is not verified. The cited page only says the flag is for "short expiration delays on the order of a few milliseconds" (section 3).
- Owner call 10 option (a) rests on that unverified reading. Whether such a timer falls inside Q02.19 is owner call 10.
- Windows 11 may ignore resolution requests of an occluded or minimised process (section 3). An unfocused or minimised editor then wakes later than asked. That only lowers cost.

### 4.9 Fixed step against variable render (auto-pace)

The fixed-step rulings are quoted in section 2 and not reopened. The 5.1d table row (`engine-loop-exploration.md:269`): "**Auto-pace** (wall clock; paced by W02.9) | One step per frame, dt = frame delta. Today's behaviour; not deterministic; no interpolation | 0 to n steps per frame from the accumulator, step cap, dilation, interpolation".

Engine loop 5.1b (`:222`, exploration text, not a ruling): "Catch-up is bounded by a step cap and a maximum frame delta; past the cap the simulation clock slows (dilation) instead of skipping nodes."

Here auto-pace means: the gate (4.2) sets when a frame starts, and the accumulator sees the wall time between frame starts.

| Gate behaviour | Fixed step (accumulator) | Variable step | Owner call |
|---|---|---|---|
| A cap | 0 to n steps per frame at the cap rate | dt = cap interval | 24 |
| Idle throttle at 10 Hz during a play session | 100 ms per frame: 6 steps at 60 Hz, or the step cap and dilation | dt = 100 ms | 21 |
| Render skip (clean editor) while steps run | steps run; the interpolation fraction advances with no image | no image | 23 |
| Long gap (idle, minimised, stall, debugger) | max frame delta and step cap bound catch-up; the rest dilates | dt = the whole gap unless clamped | 22 |
| Game cap below the step rate (30 fps at 60 Hz) | 2 steps per frame; interpolation gains nothing; input waits up to a frame | dt = cap interval | 24 |

- Catch-up spiral: steps per frame times step cost exceeds the frame interval, so each frame falls further behind. The step cap bounds it (5.1b).
- Interpolation needs one render per frame. A skipped render shows a state up to one step old.

### 4.10 Lifecycle risks of a deferred gap

- **Stop.** `stop()` sets `_stopping` and waits on `_stopped` (`CompositePipeline.cpp:128-139`). The last `complete()` of a frame sees `_stopping` and sets the stopped bit (`:273-277`, `:289-292`). In a deferred gap no frame runs, so nothing reaches that check and stop may hang.
- **Late timer.** A pending timer may call `startFrame()` after stop. The gate must cancel its timer and complete the stop itself.
- **Stop order.** The pipeline stop stays last (section 2). The gate stop is a new lifecycle path inside it: owner call 25.
- **Thread of `startFrame()`.** With gate C, `startFrame()` and `rollFrame()` run on the timer's affine thread. A non-worker caller exists today: `start()` calls `startFrame()` on its caller's thread (`CompositePipeline.cpp:125`). A push from a non-worker wakes one worker (`Schedule.cpp:137`). `rollFrame()` is documented as "one caller at a time" (`Schedule.hpp:170-173`). A timer call concurrent with `stop()` or `setMaxInFlight` (`CompositePipeline.cpp:242`, "may only change while no frame runs"): not verified.
- **Minimised window.** The surface extent becomes 0x0 (not verified). #343's driven path has no resize path (`RenderTarget.cpp:134` at `e3db167a0`). An affine thread blocked in acquire with `UINT64_MAX` (T7) across a recreate or destroy hangs. Owner call 11 covers the cancel path.
- **Resize under FIFO** needs the same coordination as minimise.
- **Timer thread priority.** Q02.9 rules "OS priority for latency-critical affine threads instead of reserved cores". Which priority the timer thread gets is part of owner call 20.

## 5. Per role: idle target and mechanism (proposals)

| Role | Idle target (proposal) | Mechanism (proposal) | Owner calls |
|---|---|---|---|
| Editor | no GPU frame while nothing is dirty; the frame worker wakes at most at the idle rate; other workers near zero (goal 1); measurable target per call 1, to be measured on an optimised build, owner run | FIFO; gate with idle rate plus wake sources; render skipped when clean | 1, 2, 7, 9, 11, 13, 14, 20, 21, 23, 25 |
| Game | no frames above the cap; no CPU spin; GPU budget 16.6 ms per Q15.1 is a budget, not a cap | user-selectable present mode; optional cap via the gate | 3, 4, 7, 9, 11, 20, 22, 24, 25 |
| Headless | no busy core; one frame per due step | gate on a tick-rate deadline now (4.6 B), on the step deadline once the fixed-step loop exists (4.6 A); no present | 5, 6, 16, 20, 22, 25 |

## 6. Follow-up measurements (described only)

All on an optimised build (RelWithDebInfo or Profiling, never Debug), on a quiet machine, run by the owner. No test or measurement injects mouse or keyboard input or takes window focus.

- M1. Idle editor: CPU per thread and GPU busy time over 60 s with the window visible and untouched. Before and after each mechanism. Gives the numbers for call 1's target.
- M2. Cap accuracy: histogram of frame start minus deadline for gate B and gate C, at 60 and 144 Hz targets.
- M3. Headless: frame start jitter against the step deadline, and CPU per core, with no window.
- M4. Present mode cost: frame time and GPU busy per mode at the Q15.1 baseline (RTX 4070, 1440p).
- M5. Input latency (click to photon): an external sensor and physical clicks by the owner. Owner run only.
- M5b. Stale image check: count frames where a wake source fired but no render followed, from a log, no input injected.
- M6. Reserve behaviour across paced gaps (owner call 19): Frame wait and reserve size per frame, within W02.16 if accepted there.

## 7. Neighbours

- **W02.19** focus-dependent worker priority (design written 2026-12-03, unaccepted). Interaction: an unfocused throttle and a focus-driven priority read the same focus state. Not built on here.
- **W02.16** lane policy profiling (not started). Interaction: paced gaps change how often `rollFrame` runs, so the 8-frame reserve window (R1) spans more wall time at low rates; Q02.13 and Q02.16 are parked there.
- **W02.11** engine loop: the fixed-step loop (5.1b) does not exist yet; headless option 4.6 A depends on it.
- **#343** render graph v2: touches `RenderTarget`, `RenderTickStage`, `presentNext` and the `setupHeadless` signature, not the pipeline or `selectPresentMode`.

## 8. Owner calls

Each has options, cost and a recommended default. None is decided.

| # | Question | Options and cost | Recommended default |
|---|---|---|---|
| 1 | Editor idle target | (a) no GPU frame when clean, wake at idle rate; (b) render at idle rate always; (c) render at refresh. Measurable target, to be measured on an optimised build, owner run (M1), no assumed number: (i) frame-worker CPU ms per second while idle; (ii) GPU busy percent while idle; (iii) both | (a), idle rate 10 Hz; target (iii), numbers set after M1. Depends on calls 13 and 20 |
| 2 | Editor mechanism | idle throttle A (large, best), B (medium), C (small, misses goal 1) | B first, A later behind the same gate. Depends on calls 13 and 20 |
| 3 | Game idle target | (a) no frames above the cap and refresh; (b) unbounded | (a) |
| 4 | Game mechanism | (a) present mode per user setting, cap off by default (none; under FIFO the CPU blocks after input sampling and queued frames add latency, not verified); (b) cap on by default at refresh (the gate, call 20; low latency under FIFO needs it or present_wait) | (a); low latency under FIFO then needs the user to enable the cap |
| 5 | Headless idle target | (a) one frame per due step, no busy core; (b) free run | (a) |
| 6 | Headless mechanism | 4.6 A (needs W02.11 loop), B (setting), C (spin) | B now, A once the fixed-step loop exists |
| 7 | Present mode per role | editor FIFO or MAILBOX; game user choice; fallback order | editor FIFO; game FIFO with a user setting; fallback FIFO. Cost: FIFO with no cap adds queued-frame latency, and with 2 images a frame just over the refresh interval drops to half refresh (both not verified; see call 18). Depends on call 11 (a), the F2 fix and #343 (call 17) |
| 8 | Enable FIFO_LATEST_READY (device extension) | (a) yes, probe per surface; (b) no | (b) now; revisit after #343. Depends on #343 |
| 9 | Where the cap waits | 4.2 A, B, C, D; and before or after `InputTick` | C, waiting before input poll. Under FIFO this needs the cap or present_wait; else the acquire or fence wait after input defeats it. Depends on call 10 (a) and call 20's timer thread; if call 10 goes (b), option C falls |
| 10 | Does a high-resolution waitable timer fall under Q02.19 | (a) allowed, Q02.19 only covers `timeBeginPeriod` (no global effect, Windows only); (b) also ruled out, use B (no effort, a cap may miss by a tick) | (a), owner to confirm the reading. Option (a) rests on a fact that is not verified (4.8) |
| 11 | Move blocking GPU waits (F2) off worker fibers | (a) prerequisite for FIFO: fence and acquire waits on an affine thread that unparks the frame (medium, a new threading path, one hand-off per frame; needs a cancel path for minimise, recreate and destroy, 4.10); (b) acquire with timeout 0 and retry (small, a skipped frame on a miss; spins unless the gate paces the retry); (c) leave (none, a worker blocks under FIFO) | (a). It moves only the fence wait and the acquire; the present half of Q02.4 stays open (section 9) |
| 12 | present_wait | (a) none; (b) present_id + present_wait with an affine wait (two extensions, one blocking wait per frame off the workers); (c) seam only (small; enables VK_KHR_present_id with no consumer); (d) no extension until a consumer exists (none; the seam comes with its consumer) | (d) |
| 13 | Editor wake and dirty sources | list in 4.4; each source adds coupling (effort per source; a missed source shows a stale image, M5b); `wake()` safe from any thread | input, scene marks, Reflow invalidation, play session, resize, DPI and out of date; the other 4.4 sources each named in a design |
| 14 | Unfocused and minimised rates; one focus hook with W02.19 | (a) minimised: no render, idle rate; unfocused: idle rate (small once the gate exists, lowest cost); (b) no change (none, cost as focused); (c) as (a), but a running play session keeps its rate (small, covers a second monitor) | (c), shared hook only if W02.19 is accepted |
| 15 | Latency SDKs (Reflex, Anti-Lag 2) | (a) seam only (none beyond the gate); (b) adopt one (medium, a vendor extension or dependency, per-vendor test burden) | (a) |
| 16 | Config keys | new `Engine.Config` keys for present mode, cap fps, idle rate, unfocused rate, headless rate (small, read at start); or compile constants (none, a rebuild per change) | keys, next to the scheduler keys; names and the headless rate value in a design. Cost: the scheduler bundle does not link the config bundle, and both engines read the lane configuration through a duplicated block (`lane-policy-review.md:45`); each key adds to both copies or needs a link change |
| 17 | Order against #343 | gate (scheduler) before or after; present mode change before or after (before: a rebase on the swapchain and render target #343 rewrites) | gate any time; present mode and F2 after #343 merges |
| 18 | Swapchain image count and frames in flight | keep 2 images, 1 ahead (T6, T12) (none); or `minImageCount + 1` (small, one more image of memory and up to a frame more latency, lifts the `assertd`). With 2 images under FIFO a frame slightly over the refresh interval drops to half refresh (not verified); this interacts with call 7 | keep |
| 19 | Frame reserve across a paced gap (Q02.13 parked in W02.16) | (a) no change (no effort; at a 10 Hz idle rate the gap, 100 ms, is under `reserveStaleMillis = 250`, R15: "A reserve older than `reserveStaleMillis = 250` counts as its minimum"; so the Frame reserve keeps holding workers back from Background work (imports, streaming) while no Frame work runs; the 8-frame window spans more wall time); (b) reset the reserve at each gap as on stop (small, a scheduler behaviour change, the first frame after a gap starts unreserved) | (a), measure in W02.16 (M6) |
| 20 | Gate seam and timer thread | (a) `FrameGate` owned by `CompositePipeline` (4.2 sketch; small API change in the scheduler), timer on a new affine thread (one more thread, idle between wakes); (b) same gate, timer on the existing affine IO thread (no new thread, frame wakes queue behind IO); (c) pacing inside `RenderTick` (no scheduler change, nothing paces headless). Timer thread priority, per Q02.9 "OS priority for latency-critical affine threads instead of reserved cores": (i) above normal; (ii) normal | (a) with (i) |
| 21 | Play session in the editor under the idle throttle (4.9) | (a) a running play session suspends the idle throttle (small; full frame cost while playing); (b) throttle stays, steps catch up per wake under the step cap (none; choppy, dilation past the cap); (c) throttle stays, gate wakes at each step due (small; no interpolation frames) | (a) |
| 22 | Time across a long gap (4.9) | (a) feed it; max frame delta and step cap bound catch-up, the rest dilates (none; a burst of steps on wake); (b) drop gaps the gate made on purpose, the accumulator restarts at wake (small; the gate tells timing); (c) clamp every gap to one step (small; also hides real stalls) | (b), with (a) for gaps the gate did not make |
| 23 | Render skip while simulation steps run (4.9) | (a) a running simulation marks the frame dirty, no skip (none; full render cost while stepping); (b) skip allowed (none; the image lags up to a step) | (a) |
| 24 | Game cap below the step rate (4.9) | (a) allowed (none; 2 or more steps per frame, interpolation gains nothing, input waits up to a frame); (b) cap floor at the step rate (small; limits the user); (c) allowed with a warning in settings (small) | (a) |
| 25 | Stop during a deferred gap (4.10) | (a) `CompositePipeline::stop()` cancels the gate timer and completes the stop itself (small; a new lifecycle path; pipeline stop stays last); (b) stop wakes the gate and one last frame sees `_stopping` (no new path; one extra frame, and a minimised window may block that frame in acquire) | (a) |

## 9. Conflicts

- **Q02.4 against the rule on blocking waits.**
  - Q02.4 decision (`concurrency-fibers.md:285`): "Graphics and present submit from the frame's submit stage on whichever fiber runs it".
  - The Questions row for Q02.4 (`concurrency-fibers.md:294`) offered the default "Affine service for presentation and transfer queues; graphics submit stays on the frame stage until S14". The owner ruled instead: "No single submit thread. ..." (full quote in section 2).
  - The blocking rule's written source: `fibers-and-workers.md:275`, "**Never block a worker.**" (section 2). It is a pitfall on a shipped-code page, not an owner ruling.
  - If present blocks under FIFO (not verified), the ruled placement puts a blocking call on a worker fiber.
  - Any option that moves present off the fiber reopens Q02.4. It is not offered as a default here; it needs a new owner ruling.
  - Owner call 11 moves only the fence wait and the acquire. The present half stays open. It matters only if present blocks under FIFO (not verified).

No other conflict found between the quoted rulings. Q02.13 reads the same in the review (`lane-policy-review.md:32`) and design 15.7 (`lane-policy-design.md:442`).

## 10. Findings (to file as issues; not designed around)

- **F1. Physics runs at 1/1000 of real time.** `Timing.cpp:24` stores seconds; `getDeltaTime(std::chrono::seconds)` at `Timing.cpp:31-33` divides by 1000 again; `PhysicsTickStage.cpp:34` passes that to Jolt, which takes seconds. Unchanged in #343. Filed as [#601](https://github.com/Heliogrim/Heliogrim-Engine/issues/601).
- **F2. OS blocking waits on a worker fiber.** `RenderTarget.cpp:408` (`waitForFences`, `UINT64_MAX`) and `VkSurfaceSwapchain.cpp:182-184` (`acquireNextImageKHR`, `UINT64_MAX`) run inside the `RenderTick` task on a worker fiber. #343 keeps the acquire in `drive()`.
  - #343 (`e3db167a0`) has more `waitForFences(UINT64_MAX)` calls in `RenderTarget.cpp`: `:517` in `next()` (the legacy per-frame path, master `:408`); `:159` and `:165` in `tidy()` (teardown); `:266` in `transitionToTarget` and `:470` in `transitionImmediately()` (swapchain change).
  - Only `:517` runs per frame. Which thread runs the others: not verified.
- **F3. `hg::sleep` is unusable for pacing.** It sleeps the thread in Debug and panics otherwise (`src/Heliogrim/Async/Sleep.cpp:6-17`).
- **F4. The editor renders unchanged viewports every frame.** `RenderSceneManager.cpp:172-174` has no dirty filter (also in #343).
- **F5. #343 holds a spin lock across `presentKHR`.** If present blocks under FIFO (not verified), other submitters spin. Report to the #343 review.

## 11. Not checked

- The work page's Decisions table (`concurrency-fibers.md:274-285`) has no rows for Q02.11 to Q02.22, while `:301` says they are decided. Stale status for the owner; not edited.
- Which thread pumps OS window messages, and whether an input event can reach a wake hook.
- `vkQueuePresentKHR` and acquire blocking under FIFO on the owner's drivers.
- Independent flip for a windowed Vulkan swapchain.
- Non-Windows timers for gate C.
- The #343 `GraphRenderer` frame path beyond `RenderTarget::drive` (internal fences and waits).
- Minimised-window acquire results (out of date or blocking) and the 0x0 extent.
- A gate timer calling `startFrame()` concurrently with `stop()` (4.10).
- FIFO and MAILBOX latency and blocking with 2 images (section 3).
