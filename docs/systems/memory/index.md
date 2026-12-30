# Memory

**Status**: <span class="hg-status accepted">implemented</span> for render recording and reflow; PR [#438](https://github.com/Heliogrim/Heliogrim-Engine/pull/438), merged 2026-12-15 (24 commits, tip `5bc5d7b8a`).
**Verified against**: engine commit `5bc5d7b8a` (`master`), 2026-12-15, from the commit series and the AllocGate test. The pool tags and the trace gauges ([#455](https://github.com/Heliogrim/Heliogrim-Engine/pull/455)) at [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60), 2026-12-26 (checked by reading the code; nothing was built or run).
**Modules**: `Engine.Memory`, `Engine.Memory.Gate` (gate builds only); adopters `Engine.Graphics` (render), `Engine.Scheduler` (`Fiber` watch scope).
**Related**: [memory model design](../../topics/storage-streaming/memory-model-design.md) (the reasons), [work page W08.2](../../topics/storage-streaming/work.md), issue [#90](https://github.com/Heliogrim/Heliogrim-Engine/issues/90).

## Overview

`Engine.Memory` gives hot paths one allocation contract: a shared page pool, lifecycle arenas on top of it and bump allocators inside the arenas. Steady frames allocate from retained pages and never reach the system allocator. Use it for per-frame or per-recording data; do not use it for GPU memory (`Engine.Graphics/Memory` stays as is). Storage, cells, reactor and tasks have not adopted it yet.

```hg-diagram
flowchart LR
  Pool[PagePool 64 KiB pages] --> Arena["Arena&lt;Domain&gt;"]
  Arena --> Bump["Bump (RecordingBump)"]
  Bump --> Cmd[Render commands, ArenaVector]
  Gate[Engine.Memory.Gate] -. counts operator new .-> Cmd
```

## Concepts

| Type | Role |
|---|---|
| `PagePool` | Hands out 64 KiB pages. Retention follows an EMA of demand with a grace period and decay; per-tag stats and a snapshot. |
| `Arena<Domain>` | Lifecycle arena over pool pages; reset frees all at once. |
| `Bump` | Bump allocator in an arena; a request larger than a page becomes an arena-owned span. |
| `Allocator` concept, `Alloc` adapter | Typed allocator interface; `Alloc` adapts a bump or arena to it. |
| `ArenaVector` | Vector that draws from an arena. |
| `Tag::eRender`, `Tag::eAudio` | Pool tags for render and audio memory. Stats are kept per tag. Memory without a tag (`eUntagged`) is not published. |

Domains declare their aliases in their own bundle (`render::RenderAllocator`, `RecordingBump`); the library stays generic.

## Render and reflow

- `render::RenderAllocator` owns one frame arena per frame slot; `RecordingBump` serves command recording.
- Commands are allocated in the arena with no virtual call (38 direct calls in the linked RelWithDebInfo binary).
- Barrier and attachment arrays are stored as trailing bytes behind the command in the arena. `BarrierRCmd::make` and `BeginRenderingRCmd::make` size, allocate and fill them; a passkey constructor and deleted copy and move keep the commands from existing anywhere else.
- Per-slot scratch lives in the Executor; the descriptor writer is retained per recording worker; device limits are cached.
- The reflow command buffer keeps its capacity across reset; `UiInputs` rings are kept per target.

## Zero-allocation gate

`Engine.Memory.Gate` is a counting `operator new` hook, built only in a RelWithDebInfo gate tree: configure with `HELIOGRIM_ALLOC_GATE=ON`, output `dist/allocgate`. A watched scope marks the code that must not allocate. `Fiber::watchDepth` and `WatchScope` make the scope follow the fiber across workers.

The AllocGate 100-frame test passes with 0 watched allocations per frame for scene and UI. Before the fixes it counted 21 (scene) and 7 (UI). Steady frames make 0 upstream page requests.

## Memory in a trace

While a trace capture runs, the frame marker writes the stats of the two tags as gauges, once per frame: `mem.render.<field>` and `mem.audio.<field>` ([`MemoryCounters.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Observability/MemoryCounters.cpp), test `MemoryCounters.FrameMarkerPublishesTagStats`). Without a capture nothing is written; in code, `memory::snapshot(tag)` returns the same values at any time.

| Field | Counts |
|---|---|
| `usedBytes`, `inPageWasteBytes` | since the last `PagePool::endCycle` |
| `lastCycleUsedBytes` | the finished cycle; use this one for "how much does a frame need" |
| `heldBytes`, `pages`, `retainedBytes` | the current value (`retainedBytes`: as of the last cycle end or trim) |
| `upstreamAllocs`, `upstreamFrees`, `arenaResets` | the total since start; a rising `upstreamAllocs` in steady frames means the pool still grows |

How to take a capture: [observability](../observability/index.md#capture-a-trace).

## Limits and known issues

- The UI gate covers quads only; the gate test has no font registry, so the text path is open.
- Texture budgets, the editor idle report and the game-module ownership rule from #90 are later chunks.
- Gate exemptions are tracked in [#432](https://github.com/Heliogrim/Heliogrim-Engine/issues/432). clang-tidy has not been run on the module.

## Changing

Start in `Engine.Memory` for pool and arena behaviour, in the render allocator for frame slots. Run the AllocGate test in the gate tree after any change on a per-frame path. Covered issues: #374, #375, #376, #377, #327, #379.
