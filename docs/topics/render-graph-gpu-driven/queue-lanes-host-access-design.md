# Queue Lanes, Async Graphs and Host Access (Design)

**Status**: design exploration, draft 2026-12-09, revised 2026-12-09 after an owner-proxy review (accepted with changes), all owner questions ruled 2026-12-09 (section 9); owner rulings of 2026-12-09 recorded in section 9. Direction (a) to (c) and the zero-cost constraint are owner-approved (2026-12-09); everything else is a **Proposal**. Code checked at engine `master` 9c7cb2a81, plus branch `feat/compute-pipeline-kind` where named.

**Origin**: owner request of 2026-12-09: how passes run on more than one queue, how non-render GPU work (physics, AI, audio) runs as small compute graphs that exchange buffers with the frame graph, and how the CPU writes inputs and reads results without `waitIdle`. Hard rule from the owner: **a feature that is not used costs nothing at runtime**.

**Relation to other pages.** This page refines the queue part of the [render graph v2 design](render-graph-v2-design.md) (sections 9.1 and 9.3) and the open decision "async compute from day one or hint-only later" on the [topic page](index.md). It does not overturn Q14.1 ([work page](work.md)): with the proposed default (QL3) every pass still submits on the graphics queue until a measurement enables the compute lane, and the declaration API stays as Q14.1 promised ("no API change"). The timeline-per-queue and retire-tag rules come from the [frame safety design](../engine-loop/frame-safety-design.md) (sections 5.1 and 5.3); this page uses them and does not restate them. Queue ownership per thread follows [ADR-0005](../../decisions/adr/0005-queue-ownership.md). Compute pass kinds and multi-round work are the [pipeline kinds design](../accel-lang/pipeline-kinds-design.md)'s. Device requirements are in the [GPU minimum spec](gpu-minimum-spec.md): synchronization2 and timeline semaphores are already required; nothing here adds a device requirement.

Markers: **Owner** = approved direction of 2026-12-09. **Proposal** = this page's call. **Builder's call** = left to the implementer. *(spec, ...)* = checked against the Vulkan specification at docs.vulkan.org on 2026-12-09. *(not verified)* = from knowledge.

## 1. Goals and non-goals

**Goals**

- A pass is tagged with a **lane**: graphics or async compute (**Owner**, a). The graph inserts timeline-semaphore waits and queue-family release and acquire barriers at cross-lane edges. Pass authors never write either.
- Non-render GPU work runs as **small graphs on the compute queue** and exchanges buffers with the frame graph as imported resources that carry a declared "ready after timeline value N" (**Owner**, b).
- **Host access is an access kind** (**Owner**, c): host write from a per-frame upload ring before the first device use; host read after the last device use. The graph emits the device-to-host visibility barrier; the CPU awaits that frame's timeline value on a fiber or by polling. Results arrive N frames later, never in the same frame.
- **Zero cost when unused** (**Owner**, hard): a graph with no compute-lane pass and no host access records, submits and retires exactly as today: no extra submit, semaphore, barrier, allocation, per-frame bookkeeping, or branch in a per-pass loop. Every decision is taken at graph compile and stored in the immutable compiled graph.
- No virtual dispatch and no allocation in per-pass hot paths.
- GPU tests read results the way the engine does, with frames overlapping in flight, instead of `waitIdle`.

**Non-goals**

- No transfer lane. Streaming uploads on a dedicated transfer queue belong to the affine-thread owner of [ADR-0005](../../decisions/adr/0005-queue-ownership.md) and need their own design (QL8).
- No automatic lane assignment. The author tags; the compiler only demotes (section 3.2). An optimiser that moves passes between lanes waits for measurements (Q14.1).
- No more than one queue per lane, and no second graphics queue.
- No change to how passes declare resources, versions, switches or run policies ([render graph v2](render-graph-v2-design.md), sections 4 to 7).
- No CPU-side physics, AI or audio design. Section 5 only defines how their GPU part plugs into the graph.

**Anti-goals** (failure even if it works)

- A per-frame `if (asyncCompute)` inside the pass recording loop.
- A semaphore, pool or ring that exists because the feature *could* be used.
- A readback that the CPU waits for in the frame that produced it.

## 2. Current state (checked 2026-12-09)

| Area | As built | Where |
|---|---|---|
| Queue families | The device requests graphics and compute (`requestedQueueType = eCompute \| eGraphics`). It creates one graphics queue and a compute queue only if the compute family differs. The transfer branch is dead (its flag is never requested), so `transferFamily` falls back to the graphics family | `src/Engine.Graphics/Device/Device.cpp:197-241` (transfer branch `:227-241`); both queues use priority 0.0 (`:195`) |
| Queue objects | One `CommandQueue` per distinct family. Compute and transfer alias the graphics queue when the families match. `getQueueFamilyIdx` prefers a dedicated compute family | `Device.cpp:360-381`, `:505` |
| Frame submit | The executor takes the graphics queue's `submitMutex`, reserves one timeline value, and submits the frame on the graphics queue only. Fresh persistent images get an extra prologue submit with no timeline value | `src/Engine.Graphics.RenderGraph.Device/Executor.cpp:510-547` |
| Timeline | `VkTimeline` (`signal`, `reserved`, `completed`, `waitable`) is owned by the graphics `CommandQueue` with one `RetireQueue`, as the frame safety design proposed. Nothing else owns a timeline | `src/Engine.Graphics/Command/VkTimeline.hpp:81-103`, `CommandQueue.hpp:118-146` |
| Queue hint | `QueueHint { eGraphics, eCompute, eTransfer }` is stored on `DeclaredPass::queue` and read by nothing in `Compile/` | `src/Engine.Graphics.RenderGraph/Declare/Declaration.hpp:74`, `:168`; `PassBuilder.cpp:114` |
| Ownership transfers | None. `ImageBarrier` and `BufferBarrier` carry no queue family fields | `src/Engine.Graphics.RenderGraph/Compile/Barriers.hpp:15-32` |
| Frames in flight | One frame slot per target (`slot = 0uL`, `shortcut:`). Every frame first retires its slot: `Executor::retire` then `CommandPools::reset` waits on the slot's last timeline value. In effect the CPU waits for the target's previous frame before it records the next one | `src/Engine.Graphics.RenderGraph.Renderer/GraphFrameDriver.cpp:170-172`; `GraphRenderer.cpp:203-204`; `Executor.cpp:558-588`; `CommandPools.cpp:37-41` |
| Upload in the frame | A per-(slot, worker) `VkUploadArena` (bump allocator over persistently mapped host-visible, host-coherent 64 KiB chunks) backs `bindUniformData` (4 KiB cap). It is rewound at retire | `src/Engine.Driver.Vulkan/VkUploadArena.hpp:18-22`; `Executor.hpp:71`; `Executor.cpp:148`, `:585` |
| Upload outside the frame | Loaders and pools submit a one-off command buffer and block on a new fence (`CommandQueue::submitWait`, a fence per call). Examples: KTX `Ktx.cpp:878`, geometry `StaticGeometryTransformer.cpp:321`, pool growth `SparseInstancePooled.hpp:221`. With the transfer branch dead, all of this lands on the graphics queue | `src/Engine.Graphics/Command/CommandQueue.cpp:108-128` |
| Imports | `ImportedResource { DeviceResource, u64 identity }`. The import declaration carries one `RestingState { layout, access }`, which is both the frame-start state and the frame-end state; there is no queue family and no readiness | `RenderGraph.Renderer/GraphRenderer.hpp:28`; `Vocabulary/ResourceDesc.hpp:62-65`; `Barriers.hpp` (`initialStates`, `frameEnd`) |
| Buffer access in a pass | `PassContext::buffer(handle)` resolves graph-owned buffers only (branch `feat/compute-pipeline-kind`) | `PassContext.hpp:88` on that branch |
| Host tasks | `b_.hostTask(...)` is declared and kept in the compiled graph; the executor runs nothing (**Built, not wired**, J1) | [render graph v2, 4 and 9.1](render-graph-v2-design.md#91-recording-and-submission-decided-q142) |
| GPU test readback | An imported host buffer, a transfer pass that copies into it, then `vkDeviceWaitIdle`. `Engine.Graphics.Gpu.Test` has 108 `waitIdle` calls | `Harness/IblHelpers.hpp:60-91`; `Harness/SceneGpu.hpp:348-372` (wait at `:356`) |

## 3. The model

### 3.1 Vocabulary

| Term | Meaning |
|---|---|
| **Lane** | The queue a pass submits on: `Lane::eGraphics` or `Lane::eCompute`. It is declared on the pass and replaces `QueueHint` (`eTransfer` is dropped until a transfer lane exists). |
| **Lane topology** | A device fact handed to the compiler: whether a distinct compute queue exists and the two family indices. It is a device constant, fixed on the compiler and compile cache instance when the renderer is built (the renderer already holds its device), so it is not part of the per-frame `GraphKey` hash and a graph compiled for one topology is never executed on another. |
| **Segment** | A maximal run of consecutive passes in compiled order on one lane. It becomes one `vkQueueSubmit2` batch. |
| **Cross-lane edge** | A resource version that is written (or last read) on one lane and next accessed on the other. |
| **Ready value** | A `(lane, timeline value)` pair: the content of an imported resource is valid once that lane's timeline reaches the value. |
| **Host access** | Two new access kinds: `Access::eHostWrite` (the CPU fills it before the first device use) and `Access::eHostRead` (the CPU reads it after the last device use). |

### 3.2 Lanes (Owner a, Proposal for the details)

```cpp
b_.pass<ClusterCullPass>("cull::clusters")
	.kind(PassKind::eCompute)
	.lane(Lane::eCompute)           // replaces queueHint(QueueHint::eCompute)
	.reads(instances).writes(visibleClusters);
```

The compile step **Lanes** runs after **Optimise** (step 6) and before **Lifetimes** (step 7) of [render graph v2, section 6](render-graph-v2-design.md#6-compile):

1. **Demote.** A pass gets the compute lane only if all of these hold: the pass requests the async-compute lane (the lane exists only when at least one pass does, and the optional runtime end-user setting is on, QL3); the topology has a distinct compute queue; the pass kind is `eCompute` or `eTransfer`; it has no attachment and no `ePresent` access. Otherwise it gets the graphics lane. If no pass is left on the compute lane, the step returns at once: the compiled graph is a single graphics segment, the same as today.
2. **Segment.** Cut the ordered pass list where the lane changes. The optimiser's reorder rule gains one cost term: a lane change costs as much as a barrier, so independent compute passes cluster (Builder's call on the weight; chunk C2b).
3. **Edges.** Walk every resource's version chain in compiled order. When consecutive accesses sit on different lanes, record the edge `(producer segment, consumer segment, resource view)`. Several edges between the same two segments collapse into one wait. Write-after-read edges count as well: a compute pass that overwrites what graphics read earlier must wait for that graphics segment.
4. **Ownership.** For each edge, decide whether a queue family ownership transfer (QFOT) is needed:
	- **No QFOT** if both lanes use the same family. Then the barrier operates as if both indices were `VK_QUEUE_FAMILY_IGNORED` *(spec, [Queue Family Ownership Transfer](https://docs.vulkan.org/spec/latest/chapters/synchronization.html#synchronization-queue-transfers))*.
	- **No QFOT** if the consumer does not need the content: a transient's first use from `UNDEFINED` (already enforced by RG0006), or a write-only overwrite of the **whole** resource (whole buffer, or every subresource of the image with `oldLayout = UNDEFINED`). A partial write needs the transfer: without it the untouched part is poison. The spec says an application that does not need the content "should" skip the transfer, and that a family can take ownership of an exclusive resource without a transfer, at the cost of poisoned content *(spec, same section; [Resource Sharing Mode](https://docs.vulkan.org/spec/latest/chapters/resources.html#resources-sharing))*.
	- **No QFOT** if the resource was created `VK_SHARING_MODE_CONCURRENT` (QL1).
	- Otherwise a **release** barrier goes into the after-set of the producer segment's last pass, and an **acquire** barrier goes into the before-set of the consumer's first pass. Both have the same `srcQueueFamilyIndex`, `dstQueueFamilyIndex`, range and layouts. For a release, the destination access mask is ignored; for an acquire, the source access mask is ignored; both are set to 0. A layout transition given in both happens once *(spec, same section)*. The acquire must match a previously submitted release that happens before it, and the resource must not change in between (`VUID-vkQueueSubmit2-commandBuffer-03879`, `-10910`). With exclusive sharing and different indices, both indices must be valid families (`VUID-VkBufferMemoryBarrier2-buffer-09095`, `-09096`).
5. **Waits.** Every consumer segment gets one timeline wait per producer lane, for the producer segment's value. Without `VK_DEPENDENCY_QUEUE_FAMILY_OWNERSHIP_TRANSFER_USE_ALL_STAGES_BIT_KHR` (`VK_KHR_maintenance8`, *spec, `vk.xml`*), an informative note in the same section says `VK_PIPELINE_STAGE_ALL_COMMANDS_BIT` is the only valid stage to wait on or wait for release and acquire operations (a note, not a VUID). So a wait that guards an acquire uses `eAllCommands`. A wait with no acquire uses the consumer's first-use stage, which must be supported by the waiting queue's family (`VUID-vkQueueSubmit2-stageMask-03870`). The signal of a segment that releases uses `eAllCommands`, which the executor already does.
6. **Carry across frames.** An acquire must run on the receiving family's queue, so returning a compute-last resource to a graphics resting lane at frame end would force a trailing graphics segment that serialises the frame. Instead the frame end only **releases**, inside the last segment of the lane that last used the resource; the **acquire is deferred to the next first use**:
	- *Persistent and history resources.* Each compiled graph has a static carry contract per resource: it leaves the resource released from its last-use family towards its first-use family (only when they differ and the content is kept), and its first use acquires it behind a wait on the previous frame's value of the releasing lane (a compiled per-segment list, empty in single-lane graphs). In steady state the same compiled graph meets its own contract. When the renderer adopts a compiled graph with a different contract, one reconcile submit completes the pending transfer, the same mechanism as today's prologue submit for fresh persistents (`Executor.cpp:462-536`).
	- *Imports.* `ImportSync::lane` (3.5) is the import's resting lane. A graph whose last use is on the other lane releases towards it in that lane's segment; the owner acquires at its own next first use.
	- With concurrent sharing (QL1) none of this exists.

**Switches and lanes.** In the first version a switch range must not contain a segment boundary (new diagnostic, below). An unselected branch then never removes a signal that another segment waits on. A compute segment whose passes all sit in unselected branches still submits with zero command buffers and its signal (`vkQueueSubmit2` accepts an empty batch). Only lane graphics pay for this.

**Aliasing.** Pass indices do not order passes on different lanes in time, so the alias plan must not share memory between lanes. **Proposal:** `Lifetimes` gains the lane per transient, and `AliasPlan` only aliases within one lane. Cross-lane transients get their own memory. A QFOT also poisons any memory that aliases the transferred range *(spec, same section)*, which is a second reason.

**Diagnostics (new, numbers at implementation).** A compute-lane pass with an attachment or present access is demoted with a warning, not an error, because the same graph must compile on single-queue devices. A switch range crossing a segment boundary is an error. An import with a ready value read on a lane that cannot acquire it is an error.

### 3.3 Cross-lane submission (Proposal)

The compiled graph holds, per segment: `{ lane, first pass, pass count, waits: span<{ producer segment }>, signals: bool }`. All of it is built at compile.

Per frame, the executor walks the segments in order. For each segment it takes that lane's queue `submitMutex`, reserves the lane timeline's next value, and submits the segment's command buffers with the waits resolved to the producer segments' values from earlier in this walk. Producers are always earlier in compiled order, so their value is already known. Timeline semaphores allow wait-before-signal, but this design never needs it. Signal values rise per timeline because each lane reserves under its own lock (`VUID-VkSubmitInfo2-semaphore-03882`). The difference to outstanding values stays far below `maxTimelineSemaphoreValueDifference` (`-03883`, `-03884`) because a frame reserves at most one value per segment.

- **Timelines.** One per queue, as in [frame safety 5.1](../engine-loop/frame-safety-design.md#51-one-timeline-per-queue-proposal-agreed-in-conversation). The compute queue's `VkTimeline` (and its completer thread) is created when the renderer **adopts** a compiled graph that has a compute segment (compile-cache miss, the same point where pipelines are resolved), never at device setup and never by a per-frame check.
- **Frame value.** `FrameResult::value` stays the graphics value. The compiled graph carries its **lane list** (`{ eGraphics }` for every single-lane graph). Retire loops over the lane list of the graph the slot last ran, so a single-lane graph waits on one value exactly as today, with no compare for an absent lane. Multi-lane graphs add their other lanes' values in a side span of `FrameResult`. The retire tag becomes the per-queue tuple that [frame safety 5.3](../engine-loop/frame-safety-design.md#53-more-reading-queues-later-proposal-not-built) already describes, again only for lanes in the list.
- **Command pools.** Pools are per queue family. `CommandPools` gains the family in its key. Compute-family pools are created at adoption, like the timeline.
- **Swapchain semaphores.** The binary image-acquired wait goes on the first graphics segment and the render-finished signal on the last. Today both sit on the one submit (render graph v2, 9.5).

### 3.4 Host access (Owner c, Proposal for the details)

`Access` is a `u16` with `0x4000` and `0x8000` free, so `eHostWrite` and `eHostRead` fit without changing the type.

**Host write.**

```cpp
const auto params = b_.upload("fog::params", BufferDesc { .size = fixedBytes(sizeof(FogParams)) });  // host-written each frame
b_.hostTask("fog::fill", [](ref<HostContext> c_) { c_.write(params, currentFogParams()); }).writes(params);
b_.pass<FogPass>("fog").reads(params, Access::eStorageRead);
```

- The resource lives in a **per-frame-slot upload ring**: the same `VkUploadArena` mechanism as today, one arena per (slot, worker), rewound at retire. Host tasks run before recording (render graph v2, 9.1), so the write happens-before the frame's submit.
- **No barrier is emitted.** A queue submission makes host writes that are available to the host domain visible to all device accesses of that submission and later ones *(spec, [Host Write Ordering Guarantees](https://docs.vulkan.org/spec/latest/chapters/synchronization.html#synchronization-submission-host-writes))*. The arena's memory is host-coherent, so writes are available without a flush *(spec, [host access types](https://docs.vulkan.org/spec/latest/chapters/synchronization.html#synchronization-host-access-types))*.
- **Direct or staged** (QL9). Direct: the pass reads the ring memory. Staged: compile inserts one copy pass into a graph-owned device-local buffer before the first use, on the lane of that use.
- The ring slot of a frame is reused only after retire, so a host task never overwrites memory a frame in flight still reads.

**Host read.**

```cpp
const auto lum = b_.resource("exposure::avg", BufferDesc { .size = fixedBytes(4) }, Lifetime::eTransient);
b_.pass<AvgLuminancePass>("exposure::avg").writes(lum);
const auto result = b_.readback(lum);        // ReadbackHandle, valid for the renderer's lifetime
```

- At compile, `readback` adds a copy at the resource's last use into a **readback ring** slot (host-visible, preferably host-cached memory), on the lane of the last use. It also adds a buffer barrier from the copy (`eCopy`, `eTransferWrite`) to `eHost`, `eHostRead` in that segment's tail set.
- The barrier is required: a semaphore or fence signal has an empty second access scope and covers device access only, so waiting on the host does not make device writes visible to the host *(spec, [Semaphore Signaling](https://docs.vulkan.org/spec/latest/chapters/synchronization.html#synchronization-semaphores-signaling), [Signaling Fences](https://docs.vulkan.org/spec/latest/chapters/synchronization.html#synchronization-fences-signaling))*.
- A host-stage barrier must use equal source and destination families (`VUID-VkBufferMemoryBarrier2-srcStageMask-03851`). That is why the copy and its barrier sit on the lane of the last use, after any acquire.
- If the ring memory is not host-coherent, the reader calls `vkInvalidateMappedMemoryRanges` before reading *(spec, host access types)*. The ring records which case it has at allocation, not per read.
- **CPU side.** `FrameResult` gains a span of `{ ReadbackHandle, lane, value, ring slot }`, one entry per declared readback. It is empty for graphs without readbacks. A consumer either parks a fiber on `timeline.waitable(value)` (the existing `Signal` path, which reads the counter first) or polls `completed() >= value` from its own tick. It then reads the slot and returns it to the ring. With one frame slot per target the value of frame f is complete before frame f+1 records, so the data is one frame old at the earliest. With K slots it is up to K frames old.
- **Ring depth** = frame slots + 1 by default, per readback. The ring is allocated at adoption of the compiled graph. The overflow policy is QL4: the copy is a pass with a **run policy** `eWhenReadbackSlotFree`. The predicate is evaluated per frame before recording, like `eOnChange`, but only in graphs that declare a readback. A pass that does not run keeps its barriers (K2), so the compiled command layout does not change.
- **Image readback** (`SceneGpu::readImage`'s case). The copy is `vkCmdCopyImageToBuffer2` from the view the readback names (default: mip 0, all layers, one aspect; as built, one layer; depth and stencil need one copy each). The derived barrier brings the source to `TRANSFER_SRC_OPTIMAL` (`Access::eTransferSrc`, `layoutOf`). The ring slot is sized at compile from the image description: tightly packed rows (`bufferRowLength = 0`), extent times texel block size per mip and layer, each region offset aligned to the texel block size and to 4 bytes for depth and stencil *(copy alignment rules: not verified against the VUIDs)*. Target-relative extents size the slot at adoption per target extent, like the alias plan.

**Imported host buffers.** An import may declare `eHostRead` or `eHostWrite` in its resting state. The graph then emits the host barrier at frame end (read), or relies on the submit guarantee (write). This is the path GPU tests use (section 7).

### 3.5 Imports, exports and ready values (Owner b, Proposal for the details)

The import declaration grows two compile-time facts, and the per-frame map grows one value:

```cpp
// declaration (compile time): where the content comes from
const auto contacts = b_.import("physics::contacts", BufferDesc { ..., .sharing = Sharing::eConcurrent },
	RestingState { vk::ImageLayout::eUndefined, Access::eStorageRead },
	ImportSync { .lane = Lane::eCompute, .ready = Ready::eTimeline });    // default: { eGraphics, eNone }

// per frame (run time): imports as today, ready values in a side span ordered like the compiled readyImports
renderer.frame(target, imports, ReadyValues { exported.value });     // default: empty span
```

- `ImportSync::lane` is the import's **owning lane at frame start**. With a different family it compiles into an acquire on first use and a release back at frame end (section 3.2 step 6), unless QL1 makes the buffer concurrent.
- `Ready::eTimeline` puts the import on the compiled list `readyImports`. The caller passes one value per listed import in a side span; `ImportedResource` does not grow. The executor folds these values into the first consuming segment's wait list. If the value is not newer than the last one this queue waited for on that timeline, the wait is dropped (Builder's call; the check costs one compare per listed import).
- **Default `{ eGraphics, eNone }`** gives today's behaviour. `readyImports` is empty and the side span is empty.
- **Sharing is declared, not derived.** `VK_SHARING_MODE_CONCURRENT` is fixed at creation, so it is part of the resource description (`BufferDesc::sharing`, default exclusive): it is in the pool key and the persistent store identity, and imports declare it so the executor's import check (S1) rejects a mismatch. The compiler never changes it. A persistent resource shared by graph variants with the compute lane present and absent therefore keeps one identity, and switching the runtime setting does not recreate it. Sharing mode is never derived from that setting. On a device with one family the pool creates a declared-concurrent buffer as exclusive, because concurrent sharing needs more than one distinct family; that is a device constant.

**Exports.** A graph names a resource it hands out: `b_.exports(handle, Lane::eGraphics)`. Compile adds the frame-end release towards the consumer lane's family (when one is needed), and `FrameResult` lists `{ name, lane, value }`. The resource must be persistent or imported; a transient cannot be exported (new diagnostic).

**Async graphs.** A physics, AI or audio GPU step is a `GraphRenderer` whose shape has only compute passes, with the compute lane requested, driven by its own `ComputeGraphDriver` on that system's tick. Its passes all land in one compute segment, so it submits once per step. Exchange buffers form a ring of R entries owned by the producing system. **Rule: R = K + 2**, where K is the number of frame slots that can still read an entry: one entry being written, one latest completed, and K read by frames in flight. Today K = 1, so R = 3. With R = 2 the producer must wait for the reader before every write, so "latest completed" silently becomes "latest submitted". The driver rejects R < K + 2 for imports declared latest-completed.

1. The producer writes entry `i` in step s and exports `(eCompute, value_s)`.
2. The frame graph imports entry `i` with `ready = value_s`, reads it, and releases it at frame end. The frame returns its graphics value `g_f` for that entry.
3. Before reusing entry `i`, the producer's step waits on the **last reader's** graphics value: with a fixed-tick producer one entry may be read by several frames, so the driver keeps `max(g_f)` per entry (QL11) (write-after-read). The producer declares this with `ImportSync { .lane = eGraphics, .ready = eTimeline }` on its own import of the entry, which is the same mechanism in the other direction.

Which export the frame consumes (the latest submitted with a GPU wait, or the latest completed with no wait) is QL7.

**Synchronisation classes (Ruled, owner, 2026-12-09; QL13).** Synchronisation is decided case by case per workload, by the workload's author or by the engine. There are three classes, each mapped to a mechanism above:

1. **Compute that produces images or buffers shared with the frame graph.** Ordered by cross-lane edges: cross-queue barriers (queue-family ownership transfer) and timeline-semaphore waits on the producer segment's value (3.3).
2. **Time-critical simulation** (e.g. physics within a time budget). GPU-to-host synchronisation: the host waits on a timeline-semaphore value, or the frame imports the export as latest submitted with a ready value (QL7).
3. **True async compute** (parallelism, special instructions). No hard barriers against graphics or other compute submissions, because they would stall frame-critical execution. It uses the latest-completed exchange (no wait, one more tick) and the exchange ring with R = K + 2.

## 4. Compile time and run time

| Work | When | Cost when the feature is unused |
|---|---|---|
| Lane demotion, segmentation, cross-lane edges, QFOT decisions, wait lists | Compile (new step between 6 and 7) | Step returns after one scan of the pass list that finds no compute lane. Output: one segment, no waits, no QFOT |
| Release and acquire barriers | Compile, merged into the existing `beforePass` and after-sets | None: no entries are added |
| Readback copy passes and host barriers | Compile (expanded like any pass) | None: no passes, no barriers |
| Upload staging copies | Compile | None |
| Sharing mode of cross-lane resources | Compile marks resources; the resource pool creates them once | None: no resource is marked |
| Compute timeline, completer thread, compute-family pools, readback and upload rings | Adoption of a compiled graph that needs them (compile-cache miss) | Never created; no per-frame check |
| Segment walk and submit | Per frame | One segment: the same single submit as today |
| Resolving wait values of segments and ready imports | Per frame, per segment and per listed import | Zero iterations: empty spans; `ImportedResource` unchanged in size |
| Retire | Per frame, per lane in the compiled lane list | One lane, one wait: today's code path |
| Readback copy run policy | Per frame, per readback pass | No readback pass exists |
| Readback result list | Per frame | Empty span in `FrameResult` |
| Pass recording (`recordPass`) | Per pass | Unchanged: lane barriers are already inside the per-pass barrier sets |

## 5. Zero-cost argument per feature

- **Compute lane.** The lane exists on demand: only when at least one pass requests it and the device has a usable compute family (topology fixed on the compiler instance). The optional runtime setting for end users selects a different graph variant by recompiling or adopting another compiled graph, never by a per-frame branch. Without a requesting pass, without a compute family, or with the setting off, the Lanes step demotes every pass, and the compiled graph is the one built today: one segment, the same barrier sets, the same single `vkQueueSubmit2` with one timeline signal. The compute queue's timeline, completer thread and pools are never created. The per-pass loop in `Executor.cpp:339-397` gets no new code, because release and acquire barriers ride in barrier sets it already emits. What remains per frame is a segment loop that runs once, plus empty-span loops for waits. That is a constant handful of instructions per frame, with no branch per pass. A test pins this (section 7): a graph declared with compute-lane hints and compiled with the lane absent (setting off) produces a compiled graph whose pass list, barrier sets and segment list are equal to the same graph declared without hints.
- **Async graphs and ready imports.** These cost nothing unless an import declares `Ready::eTimeline`: `readyImports` and the side span are empty, and no import entry grows. A system that has no GPU step creates no `ComputeGraphDriver`.
- **Host write.** Without an `upload` declaration there are no host tasks to run, no ring resource and no copy pass. The existing uniform-data arena is unchanged.
- **Host read.** Without a `readback` declaration there are no copy passes and no host barriers, no ring is allocated, and the `FrameResult` span is empty.
- **Single-queue devices.** The topology says "no distinct compute queue", so the Lanes step demotes everything at compile, which gives the same graph as with the lane absent. No per-frame test of the device exists.

Allocations: the segment list, wait spans and readback list live in the compiled graph, allocated once per compile. Per frame, the executor resolves values into a fixed-capacity array sized from the compiled graph (at most one value per segment). No virtual calls are added. The lane and its queue are resolved per segment, not per pass.

## 6. Failure modes

| Case | Behaviour |
|---|---|
| **Single-queue device** (no distinct compute family) | All passes on the graphics lane at compile, no semaphores, no QFOT. Vulkan guarantees that an implementation with a graphics family has at least one family with both graphics and compute *(spec, [Queue Family Properties](https://docs.vulkan.org/spec/latest/chapters/devsandqueues.html#devsandqueues-queueprops))*, so compute passes always have a home. Async graphs then submit on the graphics queue, under its `submitMutex` and timeline. Their ready values are graphics values, and the frame's wait on them is dropped by the same-queue rule (submission order already orders them). Both minimum-spec vendors expose a separate compute family *(not verified)*, so this is the fallback path, not the common one. |
| **Same family, two queues** | No QFOT; semaphores only. Covered by the same compile path (topology says "distinct queue, same family"). |
| **Device lost** | `vkWaitSemaphores` returns `VK_SUCCESS` or `VK_ERROR_DEVICE_LOST` in finite time after device loss *(spec, `vkWaitSemaphores`; [Lost Device](https://docs.vulkan.org/spec/latest/chapters/devsandqueues.html#devsandqueues-lost-device))*, and resources then count as no longer in use. **Proposal:** the completer of each timeline turns `VK_ERROR_DEVICE_LOST` into a device-lost state that sets every pending `Signal` and marks it failed. Readbacks then resolve as `eLost`, and retire stops waiting. The `shortcut:` at `CommandPools.cpp:39` (no deadline on a hang without device lost) stays as is. A lost device is reported once per device, not per frame. |
| **Readback consumer slower than frames** | The ring has no free slot when a frame wants to copy. Policy QL4: the copy pass's run policy skips it for this frame, and the consumer sees the frame number of the data it gets (latest wins). The frame never waits for a CPU consumer. The skip check runs only in graphs that declared readbacks. |
| **Async graph slower than frames** | Under QL7's proposal the frame consumes the latest *completed* export and never waits, so a slow physics step adds latency, not frame time. With R = K + 2 entries (3 today) the producer never waits on a frame in steady state; it waits on the write-after-read value only if frames stall for longer than one entry's lifetime, so a slow frame can slow the producer, never the reverse. |
| **Submit throws after reserving a value** | Unchanged rule (`Executor.cpp:540`): the next signal on that timeline passes the unsignalled value. With two lanes, a graphics segment waiting on a compute value whose submit threw would wait forever. **Proposal:** segments submit in order, and a throw stops the walk before any later segment submits. Consumers of the lost value are therefore never submitted, and the frame fails as a whole. |
| **Compile for one topology, run on another** | Impossible: the topology is fixed on the compiler instance of the device. |
| **Compute lane overrun** | Frame f's compute segment still runs when frame f+1 submits. The compute queue executes in order, so f+1's compute work queues behind it, and f+1's graphics segments wait only on f+1's own compute values. Same-frame edges never read stale data. With K = 1 the retire of the slot also waits on f's compute value before f+1 records. The cost shows as frame time; QL13. |

## 7. Testing

**Render graph unit tests (device-free, `Engine.Graphics.RenderGraph.Test`, new `LaneTest.cpp`).** Each test uses a fixed fake topology and asserts the compiled segments, waits and barrier sets:

- Compute writes, graphics reads, families differ: two segments, one wait with stage `eAllCommands`, a release in the producer's after-set and an acquire in the consumer's before-set with identical ranges and indices, and dst or src access masks set to 0.
- The same graph with one shared family: two segments, one wait, no QFOT.
- The consumer overwrites without reading: no QFOT.
- A write-after-read edge from graphics to compute: a wait on the graphics segment.
- **Zero cost:** with no pass requesting the lane, the runtime setting off, or on a single-queue topology, the compiled graph equals the hint-free graph (pass list, `FrameBarriers`, one segment, no waits).
- `readback` adds one copy and a frame-tail barrier to `eHost` and `eHostRead` with equal families. A graph without readback has no host-stage barrier anywhere.
- Aliasing: two transients on different lanes with disjoint pass-index lifetimes are not aliased.
- Diagnostics: a switch range across a segment boundary; exporting a transient.
- Persistent and imported resources with a resting lane return to it at frame end.

**GPU tests (`Engine.Graphics.Gpu.Test`).**

- A `ReadbackProbe` harness helper replaces "import a host buffer, render, `waitIdle`". It declares `readback`, renders frames, and awaits each frame's value through the timeline. With today's one slot (`GraphFrameDriver.cpp:170-172`) and the retire wait (`CommandPools.cpp:38-40`), frame f+1 cannot submit while f is pending, so the probe asserts only "no `waitIdle`, the data is read after awaiting f's value". The overlap assertion (f's data read while f+1 is in flight) belongs to the frame-slot work for K > 1 (QL5). `SceneGpu::readImage` and `IblHelpers`' `LutReadbackBlock` move to it first; the other `waitIdle` sites follow (chunk C7). `waitIdle` stays only in teardown, where the device must be idle.
- Async compute: a compute-lane pass writes a buffer and a graphics pass reads it, checked through readback. The test runs with validation and synchronisation validation on (`SyncValidationTest` already sets that up). On a device without a distinct compute family the same test asserts that the graph compiled to one segment. There is no skip helper in the harness yet (pipeline kinds, ruling 24), so the test asserts the topology instead of skipping.
- Zero-cost proof without per-frame counters. `GraphCounters` (`GraphRenderer.hpp:55-64`) is always built and counts events (compiles, pipeline creations, allocations, skipped frames), never every frame; a per-frame `submits` counter would break the owner rule. So the proof reads compiled facts: the scene shape's compiled graph has one segment, an empty lane wait list, no ownership-transfer barriers and no readback or upload passes. `ringAllocations` and lane-object creations are adoption events and may be counted in `GraphCounters` like `allocations`; the scene-shape test asserts 0.
- An async graph test: a compute-only graph exports into a 3-entry ring, the frame graph imports it with a ready value, and the result is checked over 8 frames.

## 8. Migration (one plan per chunk)

| Chunk | Content | Depends on | Done when |
|---|---|---|---|
| **C1 Topology** | `LaneTopology` from `Device` (distinct compute queue, families), fixed on the compiler and cache instance; delete the dead transfer branch at `Device.cpp:227-241` as ruled in QL8; `Lane` replaces `QueueHint`; lane-on-demand rule (a pass requests the lane; optional runtime setting selects the graph variant) | none | Existing tests pass unchanged; a renderer built for each fake topology compiles |
| **C2a Segments and waits** | Lanes step: demote, segment, cross-lane edges (including write-after-read), wait lists, compiled lane list; diagnostics for switch ranges; `LaneTest.cpp` with a same-family topology | C1 | Device-free tests for segments, waits and zero-cost equality |
| **C2b Ownership and carry** | QFOT decisions (whole-resource overwrite rule), release and acquire barriers, carry contract and reconcile data (3.2 step 6), `Sharing` in resource descriptions, lane-aware lifetimes and alias plan, optimiser lane weight | C2a | Device-free tests for QFOT barriers, carry contracts and per-lane aliasing |
| **C3 (W14.3) Host read** | `Access::eHostRead`, `readback()` for buffers and images, readback ring at adoption, `eWhenReadbackSlotFree` run policy, `FrameResult` readback list, host barrier; `ReadbackProbe`; move `SceneGpu::readImage` and `IblHelpers` to it | none (single lane is enough) | Those tests read back by awaiting the frame's timeline value, with no `waitIdle` |
| **C4 Multi-lane executor** | Segment walk, compute timeline and per-family pools at adoption, lane-list retire, side span of lane values, frame safety 5.3 tag tuple, swapchain semaphores on the first and last graphics segment, reconcile submit | C2b | Async compute GPU test passes under synchronisation validation; the scene shape compiles to one segment |
| **C5a Host-task runtime** | Run declared host tasks before recording as scheduler tasks (render graph v2 J1), ordered before the passes that read their writes | none | A host task's output is visible to the pass that reads it in the same frame |
| **C5b Host write** | `upload()`, `Access::eHostWrite`, direct or staged per QL9 | C5a | A host-filled parameter buffer drives a pass for 8 frames with values that change each frame |
| **C6a Ready imports and exports** | `ImportSync`, ready-value side span, `readyImports`, `exports()`, import sharing check | C4 | A frame graph waits on a ready value from a hand-submitted compute command buffer |
| **C6b Async graph driver** | `ComputeGraphDriver`, exchange ring with R = K + 2, last-reader write-after-read value, latest-completed or latest-submitted per import (QL7), single-queue policy (QL12) | C6a | The async graph test with a 3-entry ring over 8 frames |
| **C7 Test migration** | Remaining `waitIdle` calls in `Engine.Graphics.Gpu.Test` (108). The plan classifies them in two columns: readback waits (move to `ReadbackProbe` or timeline waits) and teardown or destruction waits (kept, the device must be idle). A rough scan finds at least 4 in destructors or `TearDown`; the split is not yet counted | C3 | Every readback wait is gone; teardown waits are listed and kept |
| **C8 Device lost** | Completer device-lost state, failed signals, `Readback::eLost` | C3, C4 | A fault-injection test (fake timeline) resolves all waits as lost |

C3 and C5a have no dependency and can ship first; C3 unblocks C7.

## 9. Questions for the owner

| # | Title | What | Recommendation | Why |
|---|---|---|---|---|
| QL1 | Sharing mode of cross-lane resources | Exclusive with release and acquire pairs, or `VK_SHARING_MODE_CONCURRENT` | Declared per resource (3.5): concurrent for cross-lane **buffers** and exchange rings, exclusive with QFOT for **images** | The spec warns that concurrent "may result in lower performance" *(spec, resources-sharing)*; the usual reason is image compression, which buffers do not have *(not verified per vendor)*. Concurrent buffers drop half the QFOT pairs, the `eAllCommands` waits and the carry contracts. Declared, not derived, so the QL3 A/B never recreates resources **Ruled (owner, 2026-12-09): as recommended.** |
| QL2 | maintenance8 for finer QFOT stages | Use `VK_DEPENDENCY_QUEUE_FAMILY_OWNERSHIP_TRANSFER_USE_ALL_STAGES_BIT_KHR` (`VK_KHR_maintenance8`) when present | Not in the first version; measure first | It adds an optional-feature path and a second barrier shape. The `eAllCommands` wait only stalls the consumer segment's start **Ruled (owner, 2026-12-09): as recommended.** |
| QL3 | Who switches the compute lane on | Lane tags are honoured always, or only with a renderer setting `asyncCompute` | On demand, no compile-key switch (see ruling) | Original recommendation, superseded: a setting in the compile key, default off until the Q14.1 measurement **Overridden (owner, 2026-12-09): no build-time or compile-key switch. The compute lane exists on demand, only when at least one pass requests the async-compute lane and the device has a usable compute family. Optionally the game developer exposes a runtime setting (e.g. async compute on/off) to end users; changing it recompiles or adopts a different graph variant, so there is no per-frame branch.** **Extended (owner, 2026-12-09): the end-user setting is only the game developer's authoritative choice. Whether a workload runs on the compute lane, the graphics lane or not at all depends on how the workload actually uses compute: particles, physics, audio, other simulations (e.g. a wildlife or ecosystem simulation where predators and prey migrate depending on food, terrain and predator density). Graphics versus compute is decided per workload, to be worked out as workloads arrive.** |
| QL4 | Readback overflow | When the ring is full: skip this frame's copy, overwrite the oldest unread slot, or stall the frame | Skip, through the copy pass's run policy; the consumer sees the frame number it got | A frame never waits for a CPU consumer; overwriting a slot being read is a data race **Ruled (owner, 2026-12-09): as recommended, for now.** |
| QL5 | Frame slots before or after this | Readback latency, ring depth and the overlap test follow the slot count K; today K = 1 | K >= 2 is the target (ring = K + 1, exchange ring = K + 2); the overlap assertion moves to the slot work | Only constants change with K **Ruled (owner, 2026-12-09): frames in flight are required, recording frame f+1 while f executes. One slot today is a gap against earlier design intent (GitHub issue #306 "One frame slot per target"), which is the prerequisite for the overlap checks. The per-resource policy must be decided: shadowed per frame in flight (per-slot allocation arenas, as the owner prototyped with two local allocation arenas) versus shared across frames with queued, synchronised updates (e.g. sparse binding and residency updates and buffer updates scheduled on a queue after the previous frame's sync point and before the current frame executes; recording does not depend on the data, only execution does, ordered by the sync primitives and submission order).** **Per-resource policy ruled (owner, 2026-12-15, #306, right tool per job):** small buffers fully rewritten each frame use the per-(slot, worker) upload arena (shadowed, as uniforms today); persistent buffers with range updates (instance data first, default for new kinds) keep one device-local copy, and frame f records the changed ranges from the slot's arena with `vkCmdCopyBuffer2` as a graph transfer pass declaring `eTransferWrite`, so the derived read-after-write barrier blocks only the passes that read that buffer (copy scheduled just before its first reader; the write-after-read side against f-1 is stage-scoped); structural changes stay copy-on-write plus retire (frame-safety design). Event-based narrowing of the write-after-read wait: not verified, builder check. |
| QL6 | One compute timeline for frame and async graphs | Shared per queue, or one per graph | One per queue, shared | Frame safety 5.1: a resource read by several submitters carries one tag **Ruled (owner, 2026-12-09): as recommended.** |
| QL7 | Which async export the frame consumes | Latest submitted (GPU wait, less latency) or latest completed (no wait, one more tick) | Per import; default latest completed (needs R = K + 2); physics-to-render may opt into latest submitted | The frame must not inherit another system's spikes by default **Ruled (owner, 2026-12-09): as recommended.** |
| QL8 | Transfer lane | A third lane for a dedicated transfer queue now, or leave streaming to the ADR-0005 affine thread | Leave it out; delete the dead transfer branch in C1 | No pass needs it; the dead branch makes the transfer queue look real **Ruled (owner, 2026-12-09): drop the transfer lane now and delete the dead branch. The transfer queue stays intended for streaming: engine-internal first, no public interface until a user has a hard request. Its sync points depend on the streaming infrastructure and streamed content; streaming plus compression, and DMA as an alternative for more kernel-side streaming, belong to the storage/streaming topic, out of scope here (DirectStorage is already ruled out for v1: DirectX only, weak Vulkan adoption).** |
| QL9 | Host write: direct or staged | Passes read the upload ring directly, or a copy into device-local memory comes first | Declared per upload: `direct` for small per-frame constants, `staged` (default) otherwise | Static choice, no runtime cost; large reads over host-visible memory can be slower *(not verified)* **Ruled (owner, 2026-12-09): as recommended, for now.** |
| QL10 | Compute lane backing queue | Dedicated compute family only, or also a second graphics-family queue | Dedicated family, otherwise one lane | One code path; same-family overlap is not verified on either vendor **Ruled (owner, 2026-12-09): as recommended.** |
| QL11 | Tick rate against frame rate | A fixed-tick producer (physics at 60 Hz, frames at 144 Hz) has one entry read by several frames | The driver keeps the last reader's graphics value per entry (`max`) as the write-after-read value; frames between ticks re-read the latest completed entry | Correct reuse needs the last reader, not the first; reading the same entry again costs nothing **Ruled (owner, 2026-12-09): as recommended.** |
| QL12 | Async graphs on single-queue devices | They run on the graphics queue under its `submitMutex`: unthrottled, budgeted, or skipped | Budgeted: at most one step per frame, submitted before the frame; extra ticks are coalesced by the system | Unthrottled steps can starve frames on the shared queue; skipping breaks gameplay systems that depend on the GPU step **Ruled (owner, 2026-12-09): on a combined graphics+compute queue, decide per system which workloads must run on compute and which can fall back to the CPU (e.g. Jolt physics can run on the CPU or partially on GPU compute); a considered, case-by-case choice per system. The one-step-per-frame budget stays the default for what remains on the shared queue.** |
| QL13 | Compute lane overrun | Frame f's compute segment still runs when f+1 submits | Accept in-order queueing; no stale reads; watch it with timestamp queries in the Q14.1 measurement | Same-frame correctness must not depend on timing; overrun is a budget problem **Ruled (owner, 2026-12-09): synchronisation is decided case by case per workload, by the author or the engine, in the three classes of 3.5 (shared images and buffers: cross-lane edges; time-critical simulation: timeline-semaphore wait on a value; true async compute: no hard barriers). Accepting in-order queueing with no stale reads stays the default for the frame graph. A compute segment only blocks the graphics lane where a cross-lane edge exists (same-frame consumer, or an import with latest submitted or a ready value); with latest completed the frame never waits, so overrun only queues further compute work.** |
| QL14 | Queue priorities | Both queues are created with priority 0.0 (`Device.cpp:195`) | Graphics 1.0, compute 0.5, then measure; nothing may depend on it for correctness | Priorities are scheduling hints only *(not verified per vendor)*; the frame lane should win ties **Ruled (owner, 2026-12-09): as recommended, with owner caveat: compute may later carry frame-synchronised work (e.g. physics) where a low compute priority would hurt; revisit priorities per workload as users arrive.** |

## 10. Not verified

- That RDNA3 and Ada both expose a distinct compute-only queue family, and their queue counts (from knowledge).
- The performance of concurrent compared with exclusive buffers on these GPUs (QL1), and of host-visible device-local reads (QL9).
- Whether a second queue in the graphics family runs concurrently with the first on either vendor (QL10).
- All Vulkan rules cited above were read in the current specification at docs.vulkan.org on 2026-12-09. The VUID numbers are copied from it.
