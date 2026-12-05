# Frame-Safe Resource Access (Design)

**Status**: design, draft 2026-12-04. Spec: engine issue 360. Agreed in the design conversation of 2026-12-04. Plan and ledger untracked in the engine worktree `frame-safety` (`.superpowers/frame-safety/`).

Markers: **Ruled** = owner ruling (issue 360 "Rulings so far", or this conversation). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

Render frames read engine GPU data (meshes, textures, materials) while other systems replace or free it. Today a frame copies raw Vulkan handles (`VkBuffer`, `VkImageView`) out of resources in `SceneViewSource::fill` and keeps them until the GPU is done, but nothing ties the lifetime of that data to the frames that read it. Readers hold an exclusive `UniqueResource` lock while they copy; PR 343 had to stop the frame from keeping guards across frames (shortcut at `SceneView.cpp:89`), and `_kept` smr references only delay destruction by a guessed two fills. Nothing frees GPU data at all yet (`Resource<T>` never deletes its value, issue 352), which hides every lifetime bug.

This design gives GPU data one rule: **a frame reads only what the start-of-tick extract published, and nothing a frame may read is destroyed before the timeline value of the newest frame that could have read it completes.** Writers never change published data in place; they build a new version and hand it to extract.

## 2. Goals

1. **Ruled (C)**: writers copy on write. A structural change (mesh reload, a texture's resident mip set, a material's texture parameter) builds new GPU data; the old version is retired.
2. **Ruled (B)**: one retire queue keyed by timeline value. An entry is destroyed once the timeline completes its tag. The retire wait covers CPU submission only: the GPU may still overlap frames, and the next frame may record while the previous one runs.
3. **Ruled (A)**: snapshot at frame start. Extract runs once per tick before any target records; it publishes staged versions and retires replaced ones. Granularity is per page or cluster, not per resource (section 7 for what that means for textures in this branch).
4. **Ruled (this conversation)**: `GraphRenderer::_deferred` merges into the retire queue. One mechanism, one model-checked tag rule.
5. GPU data is actually freed: resource values, mesh ranges, texture views, evicted texture pages, replaced persistent graph resources.
6. All three writers work end to end with at least two frames in flight (owner, this conversation): mesh reload, texture streaming, material parameter change.

## 3. Non-goals

- **Ruled**: the legacy render path (`RenderTarget::next/update/finish`, fence-based). Issue 298 deletes it; it gets no retire coverage.
- Proposal item 4 (parameters by update frequency) and item 5 (generational handles): no ruling; owner questions, not built.
- Material scalar/vector parameters on the GPU. They have no GPU representation today; that is the material work package (Pages `plan/work/materials-post.md`, W16.1/W16.2). This branch gives W16 the hook (section 6.3), not the buffer.
- Instance transforms (`StaticGeometryModel` writes `staticInstancePool` in place): per-frame data, item 4.
- Sun shadow cascades (issue 360 "Known case"): needs host-written transient buffers (Task 17).
- Async compute or transfer queues reading snapshot data (none exists). Section 4.3 says how the tag grows when one does.
- Multiple frame slots per target as engine behaviour (issue 306 slot part). Tests use two `FrameTarget.slot`s per key, which the renderer already supports.
- A texture streaming driver (who decides which pages to load). No runtime caller of `markLoadedAsUsed` exists; tests drive the stream ops directly.

## 4. Anti-goals

- No lock held by a frame beyond its CPU snapshot. **Ruled (rejected option)**: a frame holding a read lock until the GPU finishes.
- No per-draw reference counting or atomics. **Ruled (rejected option)**. Cost is one push per destruction.
- No tag lower than "newest reserved timeline value at extract". Lowering a tag to skip a failed value is mutation m1.
- No second deferred-free mechanism with its own tag rule.
- No CPU wait for the GPU on the render tick, except shutdown and teardown drains after device idle.

## 5. Timeline and tag

### 5.1 One timeline per queue (**Proposal**, agreed in conversation)

Both graph renderers (`Scene-Renderer`, `Editor-Viewport-Renderer`, `makeGraphRenderers`) submit on the one graphics queue under its `submitMutex`, but each owns its own `VkTimeline` (`GraphRenderer.hpp:166`). A texture both read can carry only one tag, so the timeline moves to the queue: the graphics `CommandQueue` owns one timeline, and both renderers reserve values from it inside the submit lock they already take (`Executor.cpp:513-514`; the frame `submit2` that may throw after reserving is at :541, the prologue submit at :532 has no value; the model's comment is corrected when it moves). A device-wide timeline across queues is rejected: timeline values must rise, so it would force a global order on independent queues.

Layering: `Engine.Driver.Vulkan` links `Engine.Graphics`, so `CommandQueue` (in `Engine.Graphics`) cannot hold a `driver::vk::VkTimeline`. `VkTimeline` only needs Vulkan, `Engine.Scheduler` and `Engine.Logging`. **Proposal**: move `VkTimeline.{hpp,cpp,tla,cfg}` into `Engine.Graphics/Command/` (namespace stays a builder's call; the TLA+ model moves with it unchanged). This is the timeline half of issue 306, one atomic commit.

`GraphRenderer::timeline()` (test hook) returns the queue's semaphore. Tests that create several renderers then share one timeline, which is the point.

### 5.2 Tag rule (**Ruled**, model-checked)

`tag = newest reserved value of the graphics queue timeline, read at extract`. `VkTimeline` gets a read of its reservation counter (today `_next`, private). Reading it outside the submit lock is safe: a value reserved after the read belongs to a frame that records after the extract, which cannot see the retired version.

Failed frames (issue 360 "Rule for failed frames") need nothing extra: a reserved, never-signalled value is passed by the next signal; with no further submit the entry waits until the teardown drain.

### 5.3 More reading queues later (**Proposal**, not built)

When a second queue reads snapshot data, the tag becomes a per-queue tuple (newest reserved per reading queue at extract) and an entry is ripe when every component completed. Each component is monotonic, so `Sorted` and head-only popping carry over per component. Code gets a `shortcut:` comment at the tag read naming this upgrade.

## 6. Mechanism

### 6.1 Retire queue (**Proposal**)

One `RetireQueue` per graphics queue, owned beside its timeline (`Engine.Graphics/Command/`). Entries are move-only callables (`std::move_only_function<void()>` or a small owning type; builder's call, no `void*`) that free one item.

- `defer(item)`: any thread, any time. Appends to a pending list under a spin lock. No tag yet.
- `extract()` step (tick thread, section 6.2): stamps every pending item with `tag = reserved()` and appends it to the sorted queue; then pops and runs every head whose `tag <= completed`. Items run outside the lock.
- `drain()`: after device idle only (renderer destructor, `Graphics::destroy`); runs everything without tag checks (model action `Drain`).

Stamping later than `defer` time is never lower than a stamp at `defer` time, so a destroyer on any thread (scene update, loader, asset unload) is safe without knowing about frames. `Sorted` holds because stamps are taken in order from a monotonic counter.

**Frames recording concurrently (Proposal, builder check).** The tick drives targets serially, but GPU tests drive renderers from several threads, and a renderer defers a replaced persistent from inside a frame (`GraphRenderer.cpp:428-430`). A stamp taken while another thread's frame is between its snapshot and its reservation would be too low. So the queue keeps today's `_deferred` guard, generalised: frames register `begin()` (returns a monotonic id) and `end(id)` (submitted or failed, from the `Recording` RAII). A pending item remembers the newest id begun at its `defer`; it is stamped only once every frame with an id up to that one has ended, with `tag = reserved()` at that moment. Under the tick the guard is always already met at extract (the model's `PrevDone` is its special case), so tick cost is unchanged. The TLA+ model gains this: frames of the next tick may run while a stamp happens, and mutation m2 becomes "stamp without waiting for earlier-begun frames".

"Completed" is the timeline's counter (`waitable(tag)->isSet()` or a counter read; builder's call, but no new completer thread and no wait).

### 6.2 Extract (**Ruled** placement, **Proposal** shape)

Extract runs at the start of `RenderTickStage::tickTargets`, before the first `invokeRenderTarget`. `tickTargets` drives every target of a tick synchronously, so every frame of the previous tick has submitted or failed by then: the model's `PrevDone` barrier holds by construction. Mutation m2 (extract does not wait for the previous tick) corresponds to running extract anywhere that can overlap a `drive()`.

Extract does, in order:
1. Publish staged versions (section 6.3).
2. Stamp pending retire items, then pop ripe ones (section 6.1).

A renderer used without the tick stage (GPU tests, `SceneGpu` harness) calls the same extract entry point between frames; the test harness owns that call.

### 6.3 Versioned values (**Proposal**)

A resource keeps its identity (models, caches and materials hold `smr` to it); its value is the published version.

- `stage(next)`: a writer hands a fully built value (GPU work complete, see 6.5) to the resource. Any thread. A second `stage` before the next extract replaces the staged one, which goes straight to `defer` (it was never published).
- Extract publishes: the value becomes the staged one, the old value goes to `defer`.
- Readers on the tick thread after extract (`SceneViewSource::fill`) read the published value **without a guard**. Only extract changes it, on the same thread, before any frame records.
- Off-tick readers (editor UI, loaders, tools) keep `acquire`; the guard now protects only against a concurrent `stage`, which is short.

**Placement (Ruled Q-6, 2026-12-05, option (b)).** The slot is the existing stub `CopyOnWriteResource<T>` in `Engine.Resource/Manage/`, implemented minimally. `Engine.Resource` sits below `Engine.Graphics` and must not import it, so the retire hand-off is injected:
- `stage()` from any thread; `publish()` only from extract, with `try_lock` (a held off-tick guard leaves the value staged until the next extract; the tick never stalls).
- `Resource<T>` gains a guard-free `peek()` and a protected `exchangeValue()`.
- Ownership is per instance: a free function (null = borrowed, never freed). Replaced and dying values go to a `RetireSink` interface declared in `Engine.Resource` and implemented by the graphics `RetireQueue`.
- `UniqueResource<T>` is untouched. Only the texture, mesh and material creation sites switch to `CopyOnWriteResource`. Resources without GPU data are untouched.

**Resource destruction (issue 352).** Not in this branch. `Resource<T>` keeps its semantics; only `CopyOnWriteResource` owns (through its free function) and defers. 352 and the wider handle revision are issue 371.

### 6.4 Frame snapshot (**Ruled** A)

`SceneViewSource::fill` reads published values only, takes no resource guard, and drops `_kept` and its shortcut (Done when, first bullet). What it copies into the frame (vertex/index buffer views, texture view handles) stays valid until the frame's value completes because nothing published is destroyed before that.

`SceneViewSource::serial` keys import identity on handle values; with real destruction a recycled handle can collide. **Proposal**: key it on the published version's serial (a counter bumped by publish), which removes that shortcut too.

### 6.5 Writers

**Mesh reload.** `StaticGeometryCache` gets an invalidate/reload for a guid: the transformer builds a new geometry value (new ranges from the pool, upload complete via its existing `submitWait`), then `stage`s it on the cached resource. Every model holding that resource sees the new geometry from the next extract on. The old value (its `SparseBufferView`s) is deferred; its destruction releases the ranges to the pool. `StaticGeometryModel::update`'s guid swap already replaces the resource pointer; dropping the old resource now defers through 6.3 instead of relying on `_kept`.

**Texture streaming.** Section 7.

**Material parameter change.** A writer copies the `Material` value, changes a parameter, and `stage`s the copy on the `MaterialResource`. Texture parameters (the only ones on the GPU today) then reach frames from the next extract. The test changes a texture parameter. W16's parameter blocks use the same hook: a GPU parameter buffer is part of the material value, so a change builds a new buffer (or a new range) and the old one is deferred. Material::setParam on the published value is removed or made writer-only (builder's call); there is no runtime caller today.

### 6.6 Real destruction paths (**Proposal**)

| Item | Today | After |
|---|---|---|
| Resource values | never deleted (352) | `CopyOnWriteResource` values (texture, mesh, material) freed by their free function through `defer`; other types unchanged (371) |
| Mesh ranges | `SparseRangePooled::release` uncalled, no lock | `GlobalResourcePool::release{Vertex,Index}` forwarders; `SparseRangePooled` gets a lock on acquire/release; called from the deferred destruction of a `SparseBufferView` |
| Texture views | nobody owns them: the view `uptr` is released into a non-owning `mpt` (TextureTransformer.cpp:44-46), so the destructor of 6611b71f9 never runs | `CopyOnWriteResource` takes ownership through the texture free function (deletes the view, then the `mpt` cell); runs when its deferred item runs |
| Texture pages | unloaded in place by `partialTranspose` | evicted pages unbound and freed by a deferred item (section 7) |
| Atlas (per-texture `SparseTexture`) | freed only at pool destruction | `GlobalResourcePool` releases it when its texture resource dies (deferred) |
| Persistent graph resources | `GraphRenderer::_deferred` | `defer` (Ruled, goal 4) |

Not in scope: coalescing released ranges, unbinding pooled buffer pages, `SparseRangePooled::grow` (replaces `_buffer` under live views; not called today). Each gets a `shortcut:` comment where it bites.

**Teardown order (Proposal, builder check).** Today `Graphics::destroy` waits the queues idle (Graphics.cpp:225-235), destroys the queues (:241-243), then clears renderers (:248-258), then destroys factories and the pool (:266-271). The queue now owns the timeline and the retire queue, so the order becomes: idle wait, clear renderers, drain the retire queue, destroy the queues, factories, pool, device. Renderers then never outlive their queue's timeline, and deferred range and atlas releases still find their pool.

**A renderer dying mid-run (Proposal).** An editor viewport can close while the other renderer and loaders keep deferring. Entries carry an optional owner key; `~GraphRenderer` (already waits device idle, `GraphRenderer.cpp:59-63`, and refuses while its own frames record) runs `drain(owner)`: its own entries, tag ignored, safe because the device is idle and none of its frames records. Other owners' entries stay queued under the normal rule. A full `drain()` happens only in `Graphics::destroy`.

## 7. Texture streaming granularity (**Ruled** Q-1, 2026-12-04: resident mip range)

What frames sample today: one `VkImageView` per texture over all mips (`materialTexture`, `viewOf`), no residency information in shaders, no page table. A streamed page upload transitions its whole mip/layer from `UNDEFINED` to `TRANSFER_DST` and back (`Ktx.cpp:1654-1700`), on the transfer queue, while frames on the graphics queue may sample that mip. That is a layout hazard and discards the mip's other pages (separate bug, section 10).

Ruling A asks for publish per page or cluster. With no shader-side residency today, the smallest version that keeps frames correct:

- **Publish unit**: the texture's resident mip range, as a view (`baseMipLevel` = finest fully resident mip). Pages stream and retire one by one; a mip becomes visible at the first extract after all its pages are resident, by `stage`-ing a new view over the wider range. Frames never sample a mip that is being written, so the layout transitions only touch subresources no published view covers.
- **Evict**: stage a narrower view first; the evicted mip's pages are deferred at the same extract, so they are unbound and freed after the last frame that could sample them.
- **Fallback**: the coarsest mips (mip tail) stay resident, as the Feedback section requires.

A per-page residency map sampled by shaders (virtual-texture style) is the full "per page" publish; it needs material shader changes and belongs with W16 or a virtual texturing package. Owner question Q-1 asks which this branch builds.

Sparse binds (`enqueueBindingSync`) and the copy (`submitWait`) stay CPU-synchronous in this branch: a writer `stage`s only after both returned, so published data is complete. Turning them into transfer-timeline waits is the per-queue upgrade of 5.3.

## 8. Verification

Per the `verifying-concurrency` skill:
- **TLA+**: `RetireQueue.tla` + `.cfg` beside the retire queue source (`Engine.Graphics/Command/`, next to the moved `VkTimeline.tla`; the issue said "beside `Executor.cpp`", which was written before the queue had a home). Updated to the code: one queue timeline shared by two renderers (Targets already models several frames per tick), defer from any thread stamped at extract, persistent graph resources as retired versions. Runs: base config clean (Safe, Sorted, NoLeak, no deadlock); m1 (tag = completed value) and m2 (no tick barrier) still violate Safe.
- **Relacy**: not required (lock only; Ruled Q-4, 2026-12-05). `RetireQueue` and `CopyOnWriteResource` use only `SpinMutex`/`FiberMutex`, no hand-ordered atomics.
- **Stress**: N threads `defer`ing and `stage`ing while a tick thread runs extract against a fake timeline; every item destroyed exactly once, none before its tag.
- **GPU tests** (two slots per target, ≥2 frames in flight, validation layers on): mesh reload, page stream in and evict, material texture parameter swap. Each asserts no validation error and that the old data is destroyed only after its value completed (counter hook).
- **Leak test**: everything replaced is destroyed, including at teardown (NoLeak in code).
- **Measurement**: per-frame cost on a Profiling build against the interim fix (master before this branch): extract time and fill time, editor default scene.

## 9. Owner questions (open)

- **Q-1 Texture publish granularity: RULED 2026-12-04** resident mip range in this branch. Deferred: high-res streaming needs residency per tile, not per mip, so only the needed tiles of high-res mips are resident and memory stays bounded (owner). That is the per-page residency map, with W16 or a virtual texturing package.
- **Q-2 Proposal item 4, parameters by update frequency**: no ruling. Not built; listed so it is not forgotten.
- **Q-3 Proposal item 5, generational handles**: no ruling. Not built.

## 10. Separate fixes this design needs (own issues, own atomic commits)

- Issue 306, timeline half: the graphics queue owns the timeline (section 5.1).
- New issue (to file, human-verified): a partial texture upload transitions the whole mip/layer from `UNDEFINED`, which discards already streamed pages of that mip (`Ktx.cpp:1654-1660`). The old layout should be the mip's current one.

Related open issues not needed by this design: 352 and 371 (handle revision), 318, 320, 321, 323, 324, 339.

## 11. Left to the builder

Names of the retire queue and versioned slot types; the item type; how `Engine.Resource` reaches the publish list (injection vs a graphics-side slot), within section 6.3's layering rule; the namespace of the moved timeline; test harness placement of the extract call.
