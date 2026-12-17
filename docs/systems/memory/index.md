# Memory

**Status**: <span class="hg-status accepted">implemented</span> for render recording and reflow; PR [#438](https://github.com/Heliogrim/Heliogrim-Engine/pull/438), merged 2026-12-15 (24 commits, tip `5bc5d7b8a`).
**Verified against**: engine commit `5bc5d7b8a` (`master`), 2026-12-15, from the commit series and the AllocGate test.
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
| `Tag::eRender` | Pool tag for render memory. |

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

## Limits and known issues

- The UI gate covers quads only; the gate test has no font registry, so the text path is open.
- Trace counters: `Engine.Observability` publishes `mem.<tag>.<field>` gauges while a capture runs, see [observability](../observability/index.md).
- Texture budgets, the editor idle report and the game-module ownership rule from #90 are later chunks.
- Gate exemptions are tracked in [#432](https://github.com/Heliogrim/Heliogrim-Engine/issues/432). clang-tidy has not been run on the module.

## Changing

Start in `Engine.Memory` for pool and arena behaviour, in the render allocator for frame slots. Run the AllocGate test in the gate tree after any change on a per-frame path. Covered issues: #374, #375, #376, #377, #327, #379.
