# Deferred Changes

**Status**: <span class="hg-status accepted">implemented</span> for requests (`ApplyQueue`), merged 2026-12-25 with [PR #566](https://github.com/Heliogrim/Heliogrim-Engine/pull/566); the scene queue fix came with [PR #565](https://github.com/Heliogrim/Heliogrim-Engine/pull/565). The barrier for actor destroys is planned ([#274](https://github.com/Heliogrim/Heliogrim-Engine/issues/274)).
**Verified against**: engine commit `4fea01c2b` (`master`), 2026-12-25, by reading; the editor edits against `3cebe4190`, 2026-12-30. The first snippet is taken from `Engine.Common.Test/ApplyQueue.cpp`, the second from `Engine.Core/Engine.cpp`.
**Modules**: `Engine.Common` (`Concurrent/ApplyQueue.hpp`); users in `Engine.Core`, `Engine.Graphics.RenderGraph.Renderer`, `Engine.Reflow` and `Editor.Action`.
**Related**: [deferred changes design](../../topics/concurrency-fibers/deferred-apply-design.md) (the reasons and what is planned), [work page W02.22](../../topics/concurrency-fibers/work.md).

## Overview

A deferred change is recorded anywhere and takes effect at one named point. The system that owns the changed state owns that point. What the change waits for decides its group, and each group has its own mechanism. Before you add a list of pending things, find its group here and use that mechanism.

## Which group?

Take the first question answered with yes:

1. Is the thing already out of use, and only its memory or slot must go? **Retire.**
2. Does gameplay code create, destroy or message actors? **Barrier.**
3. Has the state already changed, and a copy must follow? **Stream.**
4. Should another system change its own state? **Request.**

| Group | The change waits for | Use |
|---|---|---|
| Request | the owner's turn in the step | `concurrent::ApplyQueue<T>` |
| Barrier | the end of the running user-code stage | reactor sends today; actor destroys take effect at once until [#274](https://github.com/Heliogrim/Heliogrim-Engine/issues/274) |
| Stream | the consumer's turn | `SceneComponentQueue` for scene components |
| Retire | the last reader | `RetireQueue` for GPU readers, `Housekeeping` for CPU readers |

Order, refusal and shutdown differ per group; the design compares them in [section 2](../../topics/concurrency-fibers/deferred-apply-design.md#2-the-model). Tickers, work for a thread and plain async work are [not deferred changes](../../topics/concurrency-fibers/deferred-apply-design.md#22-what-is-not-a-deferred-change).

## Quick start

```cpp
auto queue = ApplyQueue<int> {};
EXPECT_TRUE(queue.submit(1));
EXPECT_TRUE(queue.submit(2));
EXPECT_TRUE(queue.submit(3));

auto applied = std::vector<int> {};
queue.apply([&](mref<int> change_) { applied.push_back(change_); });
EXPECT_EQ(applied, (std::vector<int> { 1, 2, 3 }));
```

## Add a request to your system

1. Make the queue a private member of the system that owns the changed state. Use a small struct or key as the change type.
2. Apply it in exactly one stage, and declare write access there for everything the apply changes.
3. Close it once the pipeline has stopped, or discard it if the changes die with their owner.
4. Handle a refused `submit`. The change is still with the caller:

```cpp
void Engine::enqueueRemovedUniverse(mref<SharedPtr<core::Universe>> universe_) {
	if (not _removedUniverses.submit(std::move(universe_))) {
		Logger::warn("A universe was removed after the engine stopped its frames.");
		releaseRemovedUniverse(std::move(universe_));
	}
}
```

## Rules of `ApplyQueue`

| Call | Who | Behaviour |
|---|---|---|
| `submit` | any thread, also inside an apply | first in, first out; a change submitted during an apply lands in the next one; returns `false` once closed |
| `apply` | the one consumer | runs the batch outside the lock; not callable from inside its own callback |
| `close` | the one consumer | refuses further changes, then applies the rest |
| `discard` | any thread, also inside an apply | refuses further changes and drops the queued ones; a running batch goes on |
| `pending` | any thread | true until every accepted change is destroyed; `false` is final only after `close` or `discard` |

- **One consumer** is the caller's duty. Debug builds assert when another apply still holds a batch. That always catches a nested call, but can miss a second thread that arrives just as the first one finishes.
- **A throwing callback** ends the batch: the rest of it is released, not queued again, and the exception goes on to the caller.
- **Locks**: the queue's lock covers only the push and the swap. Callbacks and the destructors of applied or dropped changes run outside it, so they may submit again.
- **Never wait in a stage** for a request that is applied in a later stage or the next step. The frame would wait for itself.
- **Cost**: an apply with nothing queued is one atomic load. Not benchmarked. The queue is for rare changes, not for bulk data per actor or per frame.

## Where it is used

| Site | Group | Applied in | On `master` |
|---|---|---|---|
| Removed universes (`Engine`) | Request | `Teardown` | `ApplyQueue`; after the close a removal is logged and released at once |
| Level add and remove (`Universe`) | Request | `Teardown`, after the universes | `ApplyQueue` (PR [#525](https://github.com/Heliogrim/Heliogrim-Engine/pull/525)); a late refusal has no diagnostic yet |
| Editor edits (`ActionManager`) | Request | `EditStage`, only in the editor, after `Teardown` | `ApplyQueue` (PR [#665](https://github.com/Heliogrim/Heliogrim-Engine/pull/665)); actions call `editor::applyEdit` and wait for the result; after the close it returns an error |
| Cell pins (`CellStreaming`) | Request | `CellStreaming` | own locked list; to move to `ApplyQueue` |
| Render target release (`GraphFrameDriver`) | Request | `RenderTick`, per driven target | `ApplyQueue`; a failed release is submitted again for the next frame |
| UI posts (`UiQueue::post`) | Request | `Reflow` | `ApplyQueue` under the drain lock of `UiQueue`; tickers keep their own list |
| Input events (`Input`) | Request | `InputTick` | own queue; [input v2](../../topics/input/input-v2-design.md) owns it |
| Slot relocation (`RelocationBarrier`) | Barrier | `ActorHousekeeping` | own mechanism |
| Scene component add and remove (`SceneComponentQueue`) | Stream | both broadcasts | own queue; a remove withdraws a queued add of the same component |
| Due widget bindings (`BindingScheduler`) | Stream | `Reflow` | not on `master`, draft PR [#598](https://github.com/Heliogrim/Heliogrim-Engine/pull/598); own list: the data has already changed and the widget slot follows. An entry marks a binding as due, at most once per binding, and stays while the widget is hidden or edited. `ApplyQueue` applies every entry once and in order, and `SceneComponentQueue` holds only scene component records, so neither fits |
| Editor window geometry, geometry reload | Stream | shell tick; next request | keep only the latest value |
| Component release (`Housekeeping`) | Retire (CPU) | `ActorHousekeeping` | own mechanism |
| Replaced GPU resources | Retire (GPU) | extract | `RetireQueue` |
| Bindless slots (`BindlessSet`) | Retire (GPU) | `collect()`, which no production code calls yet | own list; [#556](https://github.com/Heliogrim/Heliogrim-Engine/issues/556) moves it to `RetireQueue` |

Actor destroys are not on this page yet. The design lists them as an [open site](../../topics/concurrency-fibers/deferred-apply-design.md#5-open-sites).

## Limits and known issues

- `UiQueue`: the destructor of a dropped post or of a ticker must not call `removeTicker` or `clear`; that can deadlock.
- `UiQueue::removeTicker` recognises a call from inside a drain by its thread id, so a ticker fiber that moves to another worker can deadlock ([#532](https://github.com/Heliogrim/Heliogrim-Engine/issues/532)).
- A component destroyed by a task outside the frame's stages, after the scene took over the queued adds but before it applied them, can still leave a model with a dead owner. This belongs to [#274](https://github.com/Heliogrim/Heliogrim-Engine/issues/274).

## Changing it

- Unit and stress tests: `ApplyQueue.*` in `Engine.Common.Test`. Users: `UniverseDrain.*` in `Engine.Core.Test`, `Edit.*` and `SpawnLight.*` in `Editor.Action.Test`, `UiQueue.*` in `Engine.Reflow.Test`, `SceneComponentQueue.*` in `Heliogrim.Test`, `GraphRendererGpu.*Release*` and `GraphRendererGpu.Drive*` in `Engine.Graphics.Gpu.Test` (these four passed on `0126b09c2`, 2026-12-25).
- The protocol has a TLA+ model beside the source, `ApplyQueue.tla`. Run it again after a change to the locking, the counter or the close.
