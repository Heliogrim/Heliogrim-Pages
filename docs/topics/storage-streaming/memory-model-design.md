# Memory Model: Engine.Memory (Design)

**Status**: design, written 2026-12-10, **accepted by the owner 2026-12-10** (plan rulings in section 13) (work chunk [W08.1](work.md), issue [#90](https://github.com/Heliogrim/Heliogrim-Engine/issues/90)). Hot-path issues it serves: [#374](https://github.com/Heliogrim/Heliogrim-Engine/issues/374) to [#379](https://github.com/Heliogrim/Heliogrim-Engine/issues/379), [#327](https://github.com/Heliogrim/Heliogrim-Engine/issues/327). The implementation plan (W08.2) will live untracked in the engine checkout under `docs/superpowers/plans/`.

Markers: **Decided** = owner ruling. **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

Memory has not been a capacity problem. It is an allocation-structure problem: hot paths call the system allocator every frame, vectors regrow from empty, pages are freed and re-requested one frame later, and scattered data defeats cache lines and the hardware prefetcher. The Vulkan side solved the same problem years ago with big pages and a split tree; the CPU side has nothing comparable. This design fixes the contract for a central `Engine.Memory` library: one allocator interface, a small set of building blocks (page pool, arenas, bump allocators) that compose into domain-specific stacks, fiber-correct concurrency, a retention policy for pages, and the counters that show held, used and fragmented memory per domain.

**Goals**

- One allocator interface that every building block and every domain allocator satisfies, usable as the allocator parameter of `Vector`, `DenseSet`, `DenseMap` and friends.
- Building blocks with inlinable fast paths: a page pool, frame or cycle arenas, single-owner bump allocators, a shared (synchronised) bump allocator.
- Domain stacks visible in the type, for example `RenderAllocator` → `FrameArena` → `RecordingBump`.
- Pages recycled across frames and cycles instead of returned to the system allocator, with a retention policy that still gives memory back after bursts.
- Per-tag counters (held, used, peak, upstream calls, fragmentation) read by `Engine.Observability` and headless telemetry.
- First adoption (W08.2) on render recording and reflow, meeting the #379 gate: zero heap allocations over 100 frames after warm-up.

**Non-goals** (this design): budgets with enforcement (only the counters and hooks they will need; budgets follow from real benchmarks, section 2), replacing the ACS pools or their hash, changing the reactor's record ordering model, cache-line or prefetch efficiency metrics inside the engine (external profilers such as AMD uProf measure those), GPU memory (`Engine.Graphics/Memory` stays as is), fixed-size object pools for tasks and refcounted objects (later adoption, section 11).

**Anti-goals**: a `thread_local` arena or tag that can survive a fiber switch; a virtual call on a bump fast path; a container whose arena is invisible in its type inside a domain; a hot-path fix that only works because mimalloc or snmalloc sits underneath; a global `operator new` override in Playtest or Release tiers.

## 2. Binding rulings

- **ADR 0009** ([explicit allocators](../../decisions/adr/0009-explicit-allocators.md), Q08.1): explicit tagged allocators and arenas are the tracking mechanism; a global `operator new` hook exists in debug builds only and never ships in Playtest or Release.
- **#379 policy** (owner, 2026-12-05): mimalloc or snmalloc are allowed in shipped builds only as the layer underneath; allocation stays the engine's job; no allocation issue closes by swapping the allocator. Acceptance: 100 frames after warm-up, zero heap allocations.

**Decided** (owner, 2026-12-10, this brainstorm):

- **Allocation structure first, budgets later.** Budgets are set only when a real or realistic benchmark exists, or deliberately high where a limit must exist; expected and measured behaviour differ too often on modern memory hierarchies (the ankerl `DenseSet` experiment is the reference: SIMD brute force only won for 2 to 4 elements).
- **Shipped backing.** Editor and game ship with mimalloc or snmalloc underneath; the engine must not depend on the platform's system malloc for performance. If hot paths still show a significant difference between allocators, the engine's own handling is at fault.
- **Typed allocators**, not `std::pmr`: the allocator is part of the container type so a container shows which domain and lifecycle it belongs to; domain-typed containers stay inside their domain; the public interface hands out plain containers or views.
- **Naming encodes the stack**: a domain allocator (`RenderAllocator`), a lifecycle arena (`FrameArena`), a sub-cycle bump (`RecordingBump`); all three satisfy the same interface. The names are a convention and adapt where a case does not fit.
- **Central library**: a new C++ named module `Engine.Memory` with predefined allocators, arenas, bump and monotonic allocators and pools that pages flow back into, fiber- and concurrency-correct, built for inlining.
- **Concurrency is decided per domain**: tree-shaped work (render recording: primary plus secondary recordings on other fibers) gets one bump region per branch, unsynchronised; the merge step may later copy branches together or keep them apart. Globally written streams (reactor records) need synchronised, dense, possibly per-subject ordered streams. The broader the scope, the more synchronisation.
- **Retention is lazy with decay**: keep pages after a burst for the frames or steps in flight, then decay towards a smoothed baseline; slow loads raise the baseline; planned changes may signal ahead; memory must go back eventually because the OS needs it for file cache and streaming (section 8).
- **First adoption is render and reflow only**; other domains follow once the library has proven itself there.
- **The zero-allocation gate is per domain, not process-wide.** "Zero heap allocations" is not realistic for the whole process; the gate checks that the expected use cases of the adopted domains make no calls to the system allocator. It runs in a build tier without iterator debugging, because MSVC's `_ITERATOR_DEBUG_LEVEL=2` allocates hidden container proxies.
- **`LambdaRCmd` stays exempt.** Render graph v2 discourages it (it bypasses the graph's resource tracking), and the command interface should offer enough prebuilt commands that nothing needs it. A developer who records lambdas for later execution is responsible for knowing how captures and arenas behave. A long-lived tracking issue ([#432](https://github.com/Heliogrim/Heliogrim-Engine/issues/432)) records the `std::function` heap allocation; it is not a W08.2 item.

## 3. Current state (checked 2026-12-10, `master` 9c7cb2a81)

- **No CPU allocator layer.** `Engine.Common/Memory` holds pointer wrappers only. Collections take an allocator parameter but default to `std::allocator` (`Vector` inherits the `std::vector` constructors); `DenseMap` is ankerl `unordered_dense` v5.3, allocator-aware. No global `operator new` hook. `std::pmr` users: render commands, and storage's `MemoryProvider` (`unsynchronized_pool_resource`, `StorageRegistry.cpp:43`).
- **Render commands** (#375). `RenderCommandBuffer` inherits `RenderCommandAllocator` as `protected` (`Engine.Graphics.Render.Command/RenderCommandAllocator.cpp`): in effect one `monotonic_buffer_resource(1024, get_default_resource())` per command buffer, growing geometrically on `new_delete` (the "add a resource when allocate returns null" branch never runs). `Executor::execute` (`Executor.cpp:179`) creates a fresh `RenderCommandBuffer` per pass per frame (lines 342, 449, 495); `release()` frees everything. No recycling. `LambdaRCmd` carries a `std::function`; outside the GPU test bundles nothing records one (`RenderCommandBuffer::lambda` has no production caller).
- **Reflow** (#374). `ReflowCapture::fill` (`Engine.Graphics.Render.Passes/Ui/UiInputs.cpp:80`) builds a local `ReflowCommandBuffer` per frame. Geometry growth calls `reserve(size + 4)` and `reserve(size + 6)` per quad (`ReflowCommandBuffer.cpp:370, 373, 550, 551`); if the standard library reserves exactly (MSVC does), every glyph quad reallocates and copies. Not measured.
- **Observability is not on `master` yet**: `Engine.Observability` lives on `feat/observability` (PR #424, open). Trace counters in W08.2 depend on its merge; the stats registry and the gate do not.
- **Executor and translator** (#376, #377, #327). About twelve function-local vectors in `Executor::execute` (lines 216 to 523), including `Vector<Vector<...>>`; `VkRCmdTranslator` creates `make_uptr` batch, `AccelCommandBuffer`, `VkResourceTable` per translate and descriptor-set vectors per bind.
- **Elsewhere** (out of the first pass): `ClusterRegion` takes 16 KiB chunks with `::operator new` and frees them at once ("no engine page allocator"); reactor shard buffers reuse capacity via `clear()`; `make_task` does `new Task` holding a `std::function`; fibers are pooled; `Arci` allocates with plain `new`.
- **Pattern to reuse**: `Engine.Graphics/Memory` (`GlobalPooledAllocator`, `LocalPooledAllocator`, `MemoryPool`) is a page pool with buddy split and merge. Weak spots not to copy: one heap allocation per node's metadata, a sorted-vector search instead of per-order free lists, a hard-coded size policy.
- **Locks**: `SpinMutex` (`std::atomic_flag`), `UnfairSpinLock` and the `CACHE_LINE_SIZE` macro live in `Engine.Common` (the macro goes into the module's global module fragment).
- **Name clash**: `hg::engine::graphics::memory` already exists (GPU memory, with a class `Allocator`). Code inside `hg::engine::graphics` must spell the CPU library `engine::memory::` (section 4).

## 4. Module and layering

**Proposal**: `Engine.Memory` is a C++ named module (no headers), namespace `hg::engine::memory`, depending only on `Engine.Common`. It sits under `Engine.Observability` and `Engine.Scheduler`, so both can use it (observability already takes its rings from one tagged allocation, ADR 0009; tasks are a later adopter). Memory never calls observability: it keeps its counters as plain atomics in a stats registry, and observability reads them at the frame marker and emits them as counters (section 9). Domain allocators (`RenderAllocator`, later `AcsAllocator`) live in their domain bundles and are built from `Engine.Memory` parts. The library's arena and bump types are generic (`memory::Arena<Domain_>`, `memory::Bump<Domain_>`, parameterised by a domain tag type); each domain declares its named aliases (`render::FrameArena`, `render::RecordingBump`) in its own bundle, so container types show both domain and lifecycle. Because `hg::engine::graphics::memory` exists, render code inside `hg::engine::graphics` qualifies the library as `engine::memory::`.

The debug hook (section 9) cannot live in `Engine.Memory`, which knows no fibers. It lives in a bundle above `Engine.Scheduler` (**Proposal**: a small test-support bundle linked only into gate builds), and the watched-scope marker is a new field on `Fiber` (`Engine.Scheduler/Fiber/Fiber.hpp`), owned by `Engine.Scheduler`, the same way the observability design adds its member.

## 5. The allocator interface

**Proposal**. One concept for raw allocation and one adapter for containers:

```cpp
template <typename Type_>
concept Allocator = requires(Type_& alloc_, std::size_t size_, std::size_t align_, void* mem_) {
    { alloc_.allocate(size_, align_) } -> std::same_as<void*>;
    { alloc_.deallocate(mem_, size_, align_) } noexcept;
};

// Container adapter: stateful, one pointer, no virtual dispatch.
template <typename Value_, Allocator Source_>
class Alloc { ptr<Source_> _source; /* std allocator requirements, rebind */ };

template <typename Value_, Allocator Source_>
using ArenaVector = Vector<Value_, Alloc<Value_, Source_>>;
```

- `allocate` never returns null on the fast path; exhaustion of the upstream is a `::hg::panic` (unrecoverable) unless a caller-visible fallible variant is needed (**Builder's call**, none known).
- `deallocate` on a bump allocator is a no-op, except that freeing the most recent allocation may roll the pointer back (**Builder's call**).
- **Adapter contract**: converting rebind constructor; `is_always_equal = false`; `operator==` compares `_source`; a factory (`memory::alloc<T>(bump)`) or the explicit type, since `Alloc { bump }` cannot deduce `Value_`.
- **Propagation**: `propagate_on_container_copy_assignment` false; `propagate_on_container_move_assignment` and `_swap` true, so moves inside a domain stay pointer swaps. Hazard: a container can then adopt a shorter-lived source of the same type (two `RecordingBump`s); debug builds assert on move-assign or swap between different sources' lifetimes where the source can tell (**Builder's call**), and the lifetime rule in section 7 forbids it. `select_on_container_copy_construction` keeps the source allocator; leaving the domain is an explicit copy into a plain `Vector` (a named helper, for example `toPlain(span)`), never a silent switch to malloc.
- **Boundaries**: read-only APIs take `std::span<const T>`, which accepts any allocator and keeps templates from spreading. A domain's public interface returns plain containers or views; domain-typed containers appear only on internal or tightly coupled touch points.
- `std::pmr` stays possible only where something must be swapped at runtime (for example a plugin boundary, W48); none is planned.

## 6. Building blocks

All sizes are starting values and runtime settings unless noted.

| Block | Role | Synchronisation | Gets memory from |
|---|---|---|---|
| `PagePool` | Owns pages of one page class; keeps a free list; applies retention (section 8); counts per tag | lock on the free list (pages move rarely) | upstream (mimalloc, snmalloc or the OS) |
| `Arena` (for example `FrameArena`, `CycleArena`) | Lifecycle scope: hands pages to bump allocators, takes them back, returns all pages to the pool on `reset()` | lock or atomic per page handout, not per allocation | `PagePool` |
| `Bump` (for example `RecordingBump`) | Single owner, pointer bump inside a page, next page from its arena when full | none; owned by one object (a recording), never by a thread | `Arena` |
| `SharedBump` | Many writers into one dense stream, atomic `fetch_add` on the cursor, page change under a lock | atomic per allocation | `Arena` or `PagePool` |
| Large allocation | A request above one page gets a dedicated span of whole pages, tagged, returned on free or reset | as its owner | `PagePool` (multi-page) or upstream |

- **Page size**: 64 KiB (the Windows allocation granularity) as the default class; a larger class may follow when measured (**Proposal**). Pages are aligned to their size so the owning page of a pointer is a mask away (**Builder's call** whether that is needed).
- **Metadata** lives inside the page header or in a fixed array in the pool, never in a separate heap node per page (the weak spot of the Vulkan pool).
- **Reset of trivial state**: arenas and bumps never run destructors. A type placed in them is trivially destructible, or its owner destroys it before reset (the render command list does this today with `destroy_at`). **Builder's call**: a `static_assert` helper for the trivial case.
- **Domain allocator**: a thin type in the domain (for example `RenderAllocator`) that owns the tag, holds the domain's `PagePool` view and creates the domain's arenas. It satisfies `Allocator` itself (allocations with the domain's lifetime).

## 7. Concurrency rules

- No `thread_local` state in any block. Ownership is per object: a bump belongs to a recording, an arena to a frame slot or cycle, never to a worker. A fiber that yields and resumes on another worker keeps using the same object.
- Single-owner blocks are not shared between fibers that run at the same time. Handing a bump to another fiber is a transfer, not sharing (**Proposal**: debug builds assert the owner).
- **Tree-shaped work (render)**: each recording branch (primary or secondary) owns one `RecordingBump`. Pages come from the frame arena, which synchronises per page only. Fragmentation is bounded by the number of concurrent recordings in a stage; long command chains amortise it. Merging branches for translation decides per case whether to copy or keep separate regions (**Builder's call**, measured in W08.2).
- **Global streams (reactor, later)**: `SharedBump` gives a dense stream with one atomic per allocation. Whether reactor records move to it, or keep per-shard writers on pool pages, is a reactor decision outside W08.1; the library offers both.
- Locks are `Engine.Common` spin primitives, held only for page handout or return, never across a suspension point.

## 8. Retention

**Proposal**, following the owner's lazy-with-decay direction:

- Each pool tracks **held** (pages owned), **used** (peak in the current cycle) and a **baseline B**: a smoothed peak (moving maximum over a window, or a weighted average; **Builder's call** which, measured). A cycle is the pool's lifecycle: a frame for render pools.
- **Grace**: after a peak, keep everything for N cycles, N = frames or steps in flight. A single-frame spike costs nothing.
- **Decay**: after the grace period, return a fraction of `held - B` per cycle (default 25 %, setting, rounded up to at least one whole page, never below B), so memory goes back gradually instead of oscillating between free and re-allocate. Only empty pages go back; arenas always produce empty pages on reset. Pools of long-lived objects can only return what their domain's compaction frees.
- **Slow loads** raise B through the smoothing, so a level load spread over many cycles is not treated as a burst.
- **Hints**: `expectBurst(tag)` suspends decay and may pre-reserve; `settled(tag)` resumes decay and may trim to B at once. Used by planned scene changes and level loads.
- **System pressure**: on Windows, a low-memory notification (`CreateMemoryResourceNotification`) trims every pool to its baseline. Other platforms follow with their equivalent.
- Upstream allocators keep their own short purge delays (mimalloc's is milliseconds); this policy is much slower and sits on top. On Windows the pool may decommit a returned page and keep the address range reserved (**Builder's call**).

## 9. Tags and measurement

- A **tag** is a small value (`enum class` registered per domain, or an interned id; **Builder's call**) carried by every pool and arena, not by each allocation.
- **Counters per tag**: held bytes (pages owned), used bytes (bytes handed out by bumps and arenas), peak used in the cycle, page count, upstream allocate and free calls, arena resets. Two waste figures instead of one "fragmentation" number: **retained** = free pages kept by retention (held minus pages in use), and **in-page waste** = unused tails of bump pages and partial per-branch pages. Plain relaxed atomics in the stats registry.
- **Reporting**: `Engine.Observability` reads the registry at the frame marker and emits counters in traces; headless telemetry reads the same registry. Retail keeps the atomics (cheap), consistent with observability's counter rule.
- **Debug hook (ADR 0009)**: in Debug builds a global `operator new`/`delete` replacement counts allocations (count and bytes, per thread and global). It finds untagged allocations and drives the #379 zero-allocation test. Never compiled into Playtest or Release. The gate counts only while a watched scope is open (render recording, translation, reflow capture); the scope marker lives on the fiber's control block (`Fiber`), not in a `thread_local`, so it follows migration. Off-fiber code (where `fiber::self::current()` is null) falls back to a `thread_local` marker, which is safe there because nothing migrates. Secondary recordings on other fibers do not inherit the marker; each branch opens its own scope. **Gate** = zero hook counts inside watched scopes **and** zero upstream allocate calls for the domain's tag during the 100 frames (the hook does not see a pool that calls VirtualAlloc or mimalloc directly). Allocations outside watched scopes (tasks, `Arci`, reactor) are counted and reported, never failed. The gate build disables iterator debugging (`_ITERATOR_DEBUG_LEVEL=0`). The level must match in every TU, vendored static library and module BMI (MSVC STL link-time mismatch check), so this is a separate build tree or preset, not a per-target flag (**Builder's call** which).
- **Cache and prefetch efficiency** are measured externally (AMD uProf, sampling); the engine provides the scopes through spans.

## 10. Example stack (render)

```cpp
// Engine.Graphics: the domain allocator, one per renderer.
render::RenderAllocator renderAlloc { pagePool, Tag::eRender };

// Per frame-in-flight slot, reset when the GPU retires the slot.
render::FrameArena& frame = renderAlloc.frame(slot);   // = engine::memory::Arena<render::Domain>

// Per recording branch, released after translation; pages go back to `frame`.
auto bump = render::RecordingBump { frame };            // = engine::memory::Bump<render::Domain>
auto barriers = engine::memory::ArenaVector<Barrier, render::RecordingBump> { engine::memory::alloc<Barrier>(bump) };
```

`RenderCommandBuffer` takes a `RecordingBump` instead of creating `pmr` resources; executor scratch (`before`, `after`, `order` and the rest) becomes either retained members cleared per frame or `ArenaVector`s on the frame arena; reflow keeps its command buffer as a member and resets it, with geometric growth instead of `reserve(size + k)`.

## 11. Adoption

**W08.2** (first pass, **Decided** scope): `Engine.Memory` library with tests; render command recording on `RecordingBump` and `FrameArena` (#375); reflow buffer retained and growth fixed (#374); executor and translator scratch (#376, #377, #327); the debug hook and a per-domain zero-allocation test for 100 frames after warm-up (#379; `LambdaRCmd` exempt); render counters visible in a trace (this part only after PR #424 merges; everything else does not depend on it).

**Later chunks** (proposed W08.3 and on, after W08.2 has proven the library): ACS `ClusterRegion` chunks on a page pool, reactor shard buffers on pool pages (with any ordering change decided in the reactor domain), task and refcounted-object pools, storage and streaming buffers. Each one checks whether the building blocks fit, and adds a block only if they do not.

## 12. Tests

- Unit: each block's allocate, reset, page reuse, alignment, large allocations; propagation traits (move keeps the arena, copy-out yields a plain container).
- Retention: a scripted demand curve (steady, spike, plateau, drop) checks grace, decay, baseline rise, hints and the pressure trim.
- Concurrency: `SharedBump` and the arena page handout under a multi-fiber stress test; a model per the `verifying-concurrency` skill if the page handout is lock-free.
- Integration: the #379 zero-allocation test in the render test bundle (Debug hook), and a before/after trace of render counters on an optimized build (RelWithDebInfo).

## 13. Calls after the builder check (2026-12-10)

**Decided** (owner, 2026-12-10, plan review): gate in a separate RelWithDebInfo verification tree (ADR 0009 amended; hook cost only there); `SharedBump` deferred to W08.3; one central `Tag` enum for now; `BeginAccelerationPassStruct::clearValues` exempt from the gate and tracked in [#432](https://github.com/Heliogrim/Heliogrim-Engine/issues/432).


All **Proposal**, open to correction:

- **Modules from header bundles**: follow the `Engine.Observability` precedent (PR #424): `Engine.Memory` is a named module, and header-based consumers such as `Engine.Graphics` import it the same way they import `Engine.Observability`. No header copy of the templates.
- **One `PagePool` per domain**: the domain allocator owns its pool, so cycle, baseline B, decay and counters are per pool and per domain; all pools share one upstream. The `pagePool` argument in section 10 is the render domain's own pool. Tag = domain; sub-tags inside a domain are a later addition if needed.
- **Command memory after translation**: anything the translator keeps beyond the recording's release (cached batches, resource tables, re-submitted buffers) lives in the frame arena or is copied out; nothing may point into a released `RecordingBump`. The plan's first task verifies what the translator keeps today.
- **Gate harness**: the GPU test harness (S26) renders a fixture scene with a text-heavy UI. Warm-up ends when held pages have not grown for N frames (N = frames in flight plus a margin); then 100 frames are checked. It runs on developer workstations (no GPU in CI; lavapipe later, W26.3).
- **Counter reads**: relaxed reads at the frame marker; held, used and peak may be slightly inconsistent with each other. Good enough for reporting; no seqlock.
- **ankerl with a stateful allocator**: ankerl `unordered_dense` takes an allocator; whether it accepts one that is not default-constructible is the plan's first check. If not, `DenseMap` scratch in the first pass stays a retained member cleared per frame.

## 14. Left to the builder

Exact page header layout and alignment, smoothing function for B, debug owner asserts, decommit versus release on Windows, tag representation, the copy-out helper's name, and whether bump deallocate rolls back the last allocation. Each choice is stated in the plan.
