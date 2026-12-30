# GPU Resources and Frames in Flight

**Status**: <span class="hg-status accepted">implemented</span> on `master`. The GPU scene tables that will use the indirect draws and the bindless set are not merged ([#583](https://github.com/Heliogrim/Heliogrim-Engine/pull/583)).
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/commit/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60), `master`, 2026-12-26. The whole page was checked by reading the code; nothing was built or run. Numbers from pull requests are marked as such.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Graphics` (`RetireQueue`, `VkTimeline`, `BindlessSet`, `IndirectBufferView`, `TimestampPool`, pools, device requirements), `Engine.Graphics.RenderGraph.Device` (`ReadbackRing`, `Executor`, `PersistentStore`), `Engine.Graphics.RenderGraph.Renderer` (`GraphRenderer`, `GraphFrameDriver`), `Engine.Resource` (`CopyOnWriteResource`), `Engine.Driver.Vulkan` (translation, `VkUploadArena`).
**Related**: [render graph](index.md) (the parent page: blocks, passes, compile), [deferred changes](../deferred-changes/index.md) (retire is one of its four groups), [frame-safe resource access design](../../topics/engine-loop/frame-safety-design.md), [queue lanes and host access design](../../topics/render-graph-gpu-driven/queue-lanes-host-access-design.md), [GPU-driven design](../../topics/render-graph-gpu-driven/gpu-driven-design.md) (sections 11 to 13), [ADR-0015](../../decisions/adr/0015-gpu-minimum-spec.md), [work packages](../../topics/render-graph-gpu-driven/work.md) W14.3, W15.10, W15.11.

## Overview

The CPU records frame `f + 1` while the GPU still runs frame `f`. Everything on this page follows from that: when you may read a result, when you may free or overwrite memory, and how a shader reaches a texture whose slot can change.

| You want to | Use |
|---|---|
| Read a GPU result on the CPU | [`readback()`](#read-an-image-or-buffer-back-to-the-cpu) in a block |
| Let the GPU decide how many draws run | [`drawIndexedIndirectCount`](#record-an-indirect-draw-with-a-count) |
| Pick a texture by index in a shader | [the bindless set](#reach-a-texture-through-the-bindless-set) |
| Replace or free something a frame may still read | [the retire queue or a copy-on-write resource](#replace-a-resource-while-frames-are-in-flight) |
| Change bytes in a buffer that every frame reads | a graph upload pass or `bindData`, see [the same recipe](#replace-a-resource-while-frames-are-in-flight) |
| Measure GPU time | [`TimestampPool`](#measure-gpu-time) |

## Recipes

### Read an image or buffer back to the CPU

**1. Declare it.** In the block, call `readback` on a buffer, an image or a view of one. The compile adds the copy pass and the host barrier. Trimmed from [`HostReadTest.cpp#L218`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/HostReadTest.cpp#L218):

```cpp
const auto buffer = builder_.resource(
	"counters",
	BufferDesc { .size = SizeRule { .mode = SizeRule::Mode::eFixed, .bytes = wordBytes } },
	Lifetime::eTransient,
	Unwritten::eClear
);
builder_.pass("upload", BodyFactory { [buffer] { return makeBody<UploadBody>(buffer); } })
	.kind(PassKind::eTransfer)
	.writes(buffer, Access::eTransferDst);
static_cast<void>(builder_.readback(buffer));
```

**2. Wait for the frame, read, release.** `frame` returns one entry per copy that ran. From [`ReadbackProbe.hpp#L93`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Harness/ReadbackProbe.hpp#L93) (trimmed; `Drain` only releases the rest when a read throws):

```cpp
const auto result = _renderer.frame(target_, features_, settings_, frame_, SwitchState {}, imports_);

for (; drain.next < result.readbacks.size(); ++drain.next) {
	const auto& entry = result.readbacks[drain.next];
	_renderer.vkTimeline().waitable(entry.value)->wait();
	if (not _name.empty() && entry.name == _name) {
		const auto bytes = entry.ring->read(entry.slot);
		_latest = SomeVal<ReadbackData>(ReadbackData { .data = wordsOf(bytes), .frame = entry.frame });
		delivered = true;
	}

	entry.ring->release(entry.slot);
}
```

- `wait()` parks the fiber until the GPU is done with that frame. If you do not want to wait, keep a copy of the entry and check `vkTimeline().completed() >= entry.value` in a later frame. Copy the entries: the span in `FrameResult` is only valid until the next `frame` call for the same target and slot, or until `release` of the key. A copied entry holds the ring alive, also across a resize.
- An image comes back tightly packed: one layer of the first mip of the view, depth only for a depth-stencil format. The byte count is rounded up to a multiple of 4.
- **Always release.** A ring has 3 slots. If all are held, the copy is skipped and the frame has no entry. It never blocks, and it works again after a release (`FullRingSkipsTheCopyAndResumesAfterRelease`).
- **No entry is a normal result**: no graph compiled yet, the readback sits in a branch that is not selected, the ring is full, the buffer has zero bytes, or the other frame slot has another size right now. Do not wait for one frame's entry without a limit.
- **Check `entry.frame` when the result holds ids.** It is the frame number passed to `frame` for the copy. If a slot can be freed and reused before you read the result, an old id then names a new object.
- **In an engine renderer**, take the entries in the `rendered` hook of `GraphFrameDriver`: it receives the `FrameResult` after every rendered frame. Copy the entries inside the hook and wait for them later on a fiber, not in the hook. Release each slot once, after its `value` is reached, and drop a key's open entries in the `release` hook. No production renderer reads back yet.

### Record an indirect draw with a count

One buffer holds the draw records, another the number of draws. A GPU pass normally writes both. Declare the read with `Access::eIndirectRead`; the graph adds the barrier. From [`IndirectCountTest.cpp#L266`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/IndirectCountTest.cpp#L266):

```cpp
builder.pass<NoBody>("draw").kind(rg::PassKind::eGraphics).reads(counts, rg::Access::eIndirectRead)
	.writes(color, rg::Access::eColorWrite).pass().writes(depth, rg::Access::eDepthWrite);
```

In the body, between `beginRendering` and `endRendering`, from [`IndirectCountTest.cpp#L320`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/IndirectCountTest.cpp#L320) (the test passes a smaller limit to force the split, trimmed here to the normal case):

```cpp
const auto deviceMax = device()->limits().maxDrawIndirectCount;
c_.commands().drawIndexedIndirectCount(
	IndirectCountView::forDrawIndexedCount(
		records.buffer.buffer, recordCount * recordStride, 0uLL, recordCount, recordStride,
		countsBuffer, countBytes, 0uLL, deviceMax, deviceMax
	)
);
```

- The arguments are: record buffer, its size, offset, maximum draw count, stride (20 bytes for a packed `VkDrawIndexedIndirectCommand`), count buffer, its size, count offset, and the device limit twice.
- For buffers the graph owns, get the handle and size in the body with `context_.buffer(handle)`. It returns a `DeviceResource` with `.buffer` and `.size` ([`ComputeKindTest.cpp#L212`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/ComputeKindTest.cpp#L212) does this for `dispatchIndirect`). Graph buffers are created with indirect usage.
- Reset the count each frame before the pass that writes it, with `fillBuffer(handle, offset, size, 0u)` in a transfer or compute pass. Offset and size are multiples of 4, and it must be recorded outside rendering.
- **Above the device limit** the draw is split: `view.subRanges()` draws, and range `i` reads its own count at `countOffset + 4 * i`. The writer must then fill one count per range, each at most `maxDrawIndirectCount`. Only a test writes split counts today.
- **Pitfall:** the factories panic when a rule is broken (alignment, range, stride). They check what the CPU knows, not the count the GPU writes.
- If the CPU knows the count, use `drawIndexedIndirect(IndirectBufferView::forDrawIndexed(...))`.

### Reach a texture through the bindless set

The device owns one descriptor set with large texture arrays. It sits at set 0 of every pipeline whose shader names one of its ids. Four steps, all from [`BindlessSetTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/BindlessSetTest.cpp).

**1. Put the view and a sampler into the set** ([`#L95`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/BindlessSetTest.cpp#L95)). You get slot numbers:

```cpp
push[k] = device->bindless().add(BindlessClass::eTexture2D, std::bit_cast<VkImageView>(images.back().view()));
// ...
push[4] = device->bindless().add(device->sampler(SamplerDesc {}));
```

**2. Name the arrays in the shader** ([`#L51`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/BindlessSetTest.cpp#L51)). The ids are fixed; `nonuniform` marks an index that differs inside one draw:

```text
@input (mode = bind, id = "bindless.texture2d", class = texture) texture2d[] textures;
@input (mode = bind, id = "bindless.sampler", class = sampler) sampler[] samplers;
@input (mode = bind, id = "block", class = push) block slots { u32[5] values; };
@output (mode = forward, id = "color") f32vec4 color;

fn main() {
	let k = (u32(frag_coord.x) ^ u32(frag_coord.y)) & 3u;
	color = sample_lod(textures[nonuniform(slots.values[k])], samplers[slots.values[4u]], f32vec2(0.5, 0.5), 0.0);
}
```

**3. Declare the set and read it in the pass** ([`#L166`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/BindlessSetTest.cpp#L166)). Without this the compile reports RG0026:

```cpp
const auto set = builder.import(
	"bindless",
	SetDesc { .name = "bindless", .elements = ResourceKind::eImage },
	RestingState { vk::ImageLayout::eUndefined, Access::eSampled }
);
// ...
drawPass.kind(PassKind::eGraphics).reads(set, Access::eSampled).writes(colour, Access::eColorWrite);
```

**4. Pass the slots and draw** ([`#L315`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/BindlessSetTest.cpp#L315)). You never bind set 0 yourself:

```cpp
c_.commands().bindGraphicsPipeline(clone(pipeline).into<GraphicsPipeline>());
c_.commands().pushConstants(0uL, std::as_bytes(std::span { textures.push }));
draw(c_, colour_, 0uL, frameSide, vk::AttachmentLoadOp::eClear);
```

- **Changing a texture**: never rewrite a slot. Add the new view, hand out the new slot number, then free the old slot with the value of the last frame that could read it ([`#L529`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/BindlessSetTest.cpp#L529)):

    ```cpp
    renamed = set.add(BindlessClass::eTexture2D, std::bit_cast<VkImageView>(green.view()));
    // ... record the next frame with `renamed` ...
    set.free(BindlessClass::eTexture2D, slot, RetireTag { &timeline, valueA_ });
    ```

    For frames of a `GraphRenderer` the tag is `{ &renderer.vkTimeline(), result.value }`. The slot returns to the free list in the first `collect()` after that value is reached.

- **The graph does not track the textures in the set.** The read of the set gives no barrier (`SetReadYieldsNoBarrier`). Every image in it must already be in shader-read layout and stay alive until its slot is recycled.
- **Pitfall: nobody calls `collect()` in the engine yet.** No production code adds or frees slots at this commit. The first user must also call `collect()` once per frame, or freed slots never come back.
- **Pitfall:** a pipeline with bindless ids has one push range of 64 bytes, for all stages. A shader that pushes more gets no pipeline (an error is logged).
- With a `GraphRenderer` the import still needs an entry named like the set in the `ImportMap`, or `frame` throws "is not supplied". Its content is not checked. The tests above drive the `Executor` directly, so no test shows that path.

### Replace a resource while frames are in flight

First find out what you replace:

| What changes | What to do | Freed or visible |
|---|---|---|
| A texture, mesh or material (a `CopyOnWriteResource`) | `stage(next)` from any thread | visible at the next extract; the old value is freed after the last frame that could read it |
| A GPU object you own | swap your pointer, then `defer` the old object | same |
| Bytes in a buffer that all frames read | record an `uploadBuffer` in a transfer pass, or `write` into a `SparseInstancePooled` | ordered on the GPU by the graph's barriers |
| A small block of constants per frame | `bindData(id, bytes)` in the body, at most 4 KiB | copied into the frame slot's upload arena, so nothing is overwritten |
| A persistent or history resource of the graph | nothing; a resize or a new description replaces it | the renderer defers the old one |
| A slot of the bindless set | add, swap, free ([above](#reach-a-texture-through-the-bindless-set)) | after `collect()` |

**Your own object.** Swap first, then defer. From [`SparseInstancePooled.hpp#L255`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Pool/SparseInstancePooled.hpp#L255) (the grow path, trimmed):

```cpp
auto old = withLock(
	_lock,
	[&] {
		auto prev = std::exchange(_buffer, std::move(buffer));
		// ...
		return prev;
	}
);

// An in-flight frame may still read the old buffer; the retire queue frees it once that frame completed.
_device->graphicsQueue()->retire()->defer([old = std::move(old)]() mutable { old.reset(); });
```

**An asset-like resource.** From [`FrameSafetyTest.cpp#L167`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/FrameSafetyTest.cpp#L167) (`countFree` is the function that frees a value):

```cpp
auto* const cow = new resource::CopyOnWriteResource<int> { queue->retire(), first, &countFree };

cow->stage(next);
EXPECT_EQ(cow->peek(), first);

queue->extract();
EXPECT_EQ(cow->peek(), next);
```

- `defer` works from any thread. The item runs later on the thread that runs the extract, so keep it short and do not take locks that thread may hold.
- Render code reads the current value with `peek()`. It needs no lock, because values only change in the extract at the start of the render tick.
- `stage` hands over ownership. Staging twice before an extract frees the first value without ever showing it.
- **An import must change its identity when its content changes.** `ImportedResource::identity` is a serial, never a pointer and never 0. A publish draws a new serial for you. Passes with `RunPolicy::eOnChange` rerun only when it changes.
- **Pitfall:** `defer` protects frames that began before the call. Defer after the swap, never before it: otherwise a frame that begins in between still sees the old object.
- **Pitfall:** writing into mapped memory that an earlier frame reads is not safe, even when each frame writes the same place. That was the bug behind [#445](https://github.com/Heliogrim/Heliogrim-Engine/issues/445).

### Measure GPU time

From [`TimestampTest.cpp#L51`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/TimestampTest.cpp#L51):

```cpp
c_.commands().resetTimestamps(timestamps, 0uL, 2uL);
c_.commands().writeTimestamp(timestamps, 0uL, vk::PipelineStageFlagBits2::eTopOfPipe);
c_.commands().fillBuffer(outHandle, 0uLL, bytes, 0xA5A5A5A5uL);
c_.commands().writeTimestamp(timestamps, 1uL, vk::PipelineStageFlagBits2::eBottomOfPipe);
```

After the frame's timeline value is reached, `timestamps.read()` returns the ticks and `timestampIntervalNs(t0, t1, validBits(), period())` the time between two of them. `read()` waits on every query of the pool, so write all of them. The pool must outlive the frames that write into it. No production code records timestamps.

## How it works

### Two frames per target

`frameSlots` is 2 ([`GraphRenderer.hpp#L59`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Renderer/GraphRenderer.hpp#L59)). `GraphFrameDriver` counts frames per target key and uses the count modulo 2 as the slot. A slot owns its command pools, descriptor arenas, upload arenas, CPU arena and transients. Before a slot is used again, the renderer waits for the timeline value of its last frame, so the third frame waits for the first (`ThirdFrameWaitsForSlotOfFirst`).

All renderers of a device share one timeline. The graphics `CommandQueue` owns it (`timeline()`). Persistent resources, imports and the pools are shared by both slots, which is why their replacements go through the retire queue.

Targets are named by `RenderTargetKey`. Only `generate_render_target_key()` makes one and a value is never reused, so a new target cannot pick up the state of a deleted one.

### The retire queue

```hg-diagram
flowchart LR
    DEF["defer(item)<br/>any thread"]
    PEN["pending<br/>notes the newest frame begun"]
    RIPE["ripe<br/>tagged with a timeline value"]
    RUN["item runs"]
    DEF --> PEN
    PEN -->|"extract: those frames have ended recording"| RIPE
    RIPE -->|"extract: the GPU reached the tag"| RUN
```

`RenderTickStage::tickTargets` calls `graphicsQueue()->extract()` before it drives any target. The extract publishes staged copy-on-write values, tags what is ready and runs what the GPU has passed. `GraphRenderer::frame` marks the time in which it reads shared state with `begin()` and `end()`. The reasons are in the [frame safety design, sections 5 and 6](../../topics/engine-loop/frame-safety-design.md#5-timeline-and-tag); the protocol is modelled in `RetireQueue.tla` and `RetireQueueDrain.tla` beside the source.

`drain()` runs everything and needs an idle device. `drain(owner)` runs only the entries of one owner; `~GraphRenderer` uses it. After `close()`, an item runs at once in `defer` and debug builds assert.

One gap is known and commented in the code: the inputs function of a driver runs before the renderer opens its window. This is safe only because the extract and all frames run one after another on the tick. Do not call `extract()` anywhere else in engine code.

### Host readback

`readback(x)` adds a resource with `Lifetime::eReadback` and a transfer pass `<x>::readback` with `RunPolicy::eWhenReadbackSlotFree`. The target rests in `Access::eHostRead`, so the compile adds a transfer-to-host barrier at the end of the frame. Graphs without a readback get none of this.

- **Ring.** One `ReadbackRing` per target key and readback, with `frameSlots + 1` = 3 buffers, shared by both frame slots. The memory is host-visible and coherent, cached if possible. A device without such memory panics at startup.
- **Size.** Derived from the slot's extent and scene counts each frame. The ring is rebuilt only when a slot's own size changes; the old one goes through the retire queue. While the two slots differ in size, only one of them delivers.
- **Failure.** If the frame throws, its claimed slots are returned.
- **Once per source.** A second `readback` of the same source returns the first handle. A different view or branch is RG0025. Acceleration structures and sets are RG0023.

An imported buffer that rests in `Access::eHostRead` gets the same host barrier. Tests that own their buffer use that. Why it is built this way: [host access design, section 3.4](../../topics/render-graph-gpu-driven/queue-lanes-host-access-design.md#34-host-access-owner-c-proposal-for-the-details). Host writes (`upload()`, `eHostWrite`) from that design are not built.

### The bindless set

| Binding | Id in the shader | Class | Slots |
|---|---|---|---|
| 0 | `bindless.texture2d` | `BindlessClass::eTexture2D` | 65536 |
| 1 | `bindless.texture2darray` | `eTexture2DArray` | 4096 |
| 2 | `bindless.texturecube` | `eTextureCube` | 4096 |
| 3 | `bindless.texture3d` | `eTexture3D` | 4096 |
| 4 | `bindless.sampler` | `eSampler` | 256 |

- The counts are defaults in code, clamped to the device's update-after-bind limits; the 2D class gives way first. When a clamp is needed, 1024 images and 16 samplers stay free for the other sets. A device that leaves no 2D slot or no sampler panics. `bindless().bounds()` returns the real numbers.
- A slot is written when it is handed out and again when it is recycled, then with a 1x1 fallback. A stale index therefore samples the fallback (zero) instead of a dead view. In between the slot is never written, because that is illegal while a frame uses it ([design 11.1](../../topics/render-graph-gpu-driven/gpu-driven-design.md#111-set-content-b5-88-items-1-to-5-7)).
- Adding to a full class panics. So does freeing a slot twice.
- The translator binds set 0 at the first draw or dispatch that needs it, per bind point, and binds it again after a pipeline with another set 0 layout pushed or bound something, or after a `lambda`. Older pipelines such as the shadow pass with its `u32 cascade` push keep their own layout and can share a pass (`RebindsAfterLegacyLayout`).

Storage images are not in the set.

### Pools

| Pool | Holds | Growth | When full |
|---|---|---|---|
| `SparseInstancePooled<T>` in `SceneResourcePool` | model matrices (`staticInstancePool`), lights (`lightSourcePool`) | a new, larger buffer; the whole CPU copy is uploaded again; the old buffer is deferred | panics past `maxBufferSize` |
| `SparseRangePooled` in `GlobalResourcePool` | vertices and `u32` indices of static meshes | binds only the new pages of one reserved buffer | `acquire` returns null, the pool logs requested and remaining bytes |

**Instance pool.** `write(index, value)` goes into a CPU copy from any thread and marks the slot dirty. `SceneViewSource` takes the changed ranges with `takeUploads()` once per fill and the graph uploads them in the passes `sceneInstancesUpload` and `sceneLightsUpload`. If the frame fails, `requeue()` gives them back. `release(index)` zeroes the slot, so a removed light goes dark. Debug builds panic when a slot is released or acquired twice. `liveCount` never shrinks.

**Range pool.** One buffer per pool is reserved at setup: the smallest of the request (1 Gi vertices, 1 Gi indices), `maxBufferSize`, `maxStorageBufferRange` and 2 GiB, cut to whole elements and whole pages. On an RX 9070 XT that gave 41,296,502 vertices and 536,870,912 indices ([PR #542](https://github.com/Heliogrim/Heliogrim-Engine/pull/542)). Released ranges are reused, smallest fit first.

The sun's cascades and the light count are not in a pool. `SceneInputs::sunShadow` and `lightInfo` are filled per frame and bound with `bindData`, so each frame keeps its own.

Sparse binds go through the queue's submit lock, and a failed bind panics with the `VkResult` in every build. The KTX 2.0 loader checks every size and offset of the header before it reads and fails the load on bad files.

### What the device must support

The device setup panics with the name of the missing feature or limit ([`Device.cpp#L53`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Device/Device.cpp#L53) and [`#L345`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Device/Device.cpp#L345)):

| Checked | First user |
|---|---|
| `drawIndirectCount`, `multiDrawIndirect`, `drawIndirectFirstInstance` | indirect draws |
| `maxDrawIndirectCount` at least 65535 | indirect draws |
| `maxPerStageDescriptorStorageBuffers`, `maxDescriptorSetStorageBuffers` at least 20 | planned culling passes |
| `descriptorBindingPartiallyBound`, `descriptorBindingSampledImageUpdateAfterBind`, `descriptorBindingUpdateUnusedWhilePending` | bindless set |
| `shaderSampledImageArrayNonUniformIndexing`, `shaderStorageImageArrayNonUniformIndexing`, `runtimeDescriptorArray` | `nonuniform` in the shader language |

This is not the full check of [ADR-0015](../../decisions/adr/0015-gpu-minimum-spec.md). All Vulkan 1.0 features the device offers are switched on without a check; the full admission check is W15.23. `device->limits()` and `device->maxBufferSize()` return the values read at setup.

## Reference

Links point at `8b499b96d`.

| Type or function | What it does | Header |
|---|---|---|
| `GroupBuilder::readback` | Declares a copy of a buffer or image for the CPU | [`GroupBuilder.hpp#L121`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Declare/GroupBuilder.hpp#L121) |
| `ReadbackRing`, `ReadbackResult` | `read(slot)`, `release(slot)`, `frame(slot)`, `bytes()`, `depth()`; one delivered entry | [`ReadbackRing.hpp#L27`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Device/ReadbackRing.hpp#L27) |
| `IndirectBufferView` | `forDraw`, `forDrawIndexed`, `forDispatch` | [`IndirectBufferView.hpp#L49`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Buffer/IndirectBufferView.hpp#L49) |
| `IndirectCountView` | `forDrawIndexedCount`, `subRanges()` | [`IndirectBufferView.hpp#L102`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Buffer/IndirectBufferView.hpp#L102) |
| `drawIndexedIndirect`, `drawIndexedIndirectCount`, `fillBuffer`, `copyBuffer`, `uploadBuffer`, `bindData`, `resetTimestamps`, `writeTimestamp` | Commands of a pass body | [`RenderCommandBuffer.hpp#L221`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Command/RenderCommandBuffer.hpp#L221) |
| `BindlessSet`, `BindlessClass`, `RetireTag` | `add`, `free`, `collect`, `bounds` | [`BindlessSet.hpp#L67`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Bindless/BindlessSet.hpp#L67) |
| `RetireQueue` | `defer`, `drain`, `close`; counters `deferred()`, `ran()` | [`RetireQueue.hpp#L22`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Command/RetireQueue.hpp#L22) |
| `CommandQueue` | `retire()`, `timeline()`, `extract()`, `submitMutex()` | [`CommandQueue.hpp#L38`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Command/CommandQueue.hpp#L38) |
| `VkTimeline` | `waitable(value)`, `completed()`, `reserved()` | [`VkTimeline.hpp#L37`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Command/VkTimeline.hpp#L37) |
| `CopyOnWriteResource<T>` | `stage`, `peek`, `version`, `detach` | [`CopyOnWriteResource.ccm#L17`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Resource/Manage/CopyOnWriteResource.ccm#L17) |
| `SparseInstancePooled<T>`, `SparseRangePooled` | The pools above | [`SparseInstancePooled.hpp#L22`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Pool/SparseInstancePooled.hpp#L22), [`SparseRangePooled.hpp#L38`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Pool/SparseRangePooled.hpp#L38) |
| `TimestampPool`, `timestampIntervalNs` | GPU timestamps, graphics queue only | [`TimestampPool.hpp#L19`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Query/TimestampPool.hpp#L19) |
| `checkDeviceRequirements` | The startup check as a pure function | [`Device.hpp#L40`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Device/Device.hpp#L40) |

## Debugging

| Symptom | Where to look |
|---|---|
| A readback works a few times, then never again | entries are not released; the ring is full |
| Warning "Readback rings dropped for a slot on a different graph" | the two frame slots run different graphs for a moment; normal after a settings change |
| Warning "Readback '...' skipped: its imported buffer is smaller" | the import is smaller than the size the declaration asks for |
| RG0026 `bindless-without-set` | the pass does not read an image `SetDesc` with `Access::eSampled` |
| Panic "BindlessSet: ... is full" | slots are freed but `collect()` is not called, or the class is too small |
| A bindless texture is black | the index is stale and reads the fallback |
| Panic "the GPU lacks the Vulkan ... feature ..." at startup | the [device table](#what-the-device-must-support) |
| Memory grows, nothing is freed | `retire()->deferred()` rises but `ran()` does not: no extract runs, or a frame window never ended |
| Validation reports an object in use at destruction | it was freed directly instead of through `defer` |

## Limits and known issues

- The indirect draws, the bindless set, readbacks and timestamps have no production user yet.
- `BindlessSet` keeps its own list of freed slots; moving it to the retire queue is [#556](https://github.com/Heliogrim/Heliogrim-Engine/issues/556). A tag names one timeline only.
- `SparseInstancePooled` checks `maxBufferSize` but not `maxStorageBufferRange`, the range it is bound with ([#551](https://github.com/Heliogrim/Heliogrim-Engine/issues/551)).
- The dynamic-indexing features for sampled and storage image arrays are never checked at startup ([#514](https://github.com/Heliogrim/Heliogrim-Engine/issues/514)).
- The legacy pools need sparse binding, which ADR-0015 does not require ([#529](https://github.com/Heliogrim/Heliogrim-Engine/issues/529)). Mesa 24.1.0 lavapipe does not have it, so the pools cannot be created there.
- The size of an image copy is not checked against the target buffer ([#520](https://github.com/Heliogrim/Heliogrim-Engine/issues/520)), and some formats have no data size ([#519](https://github.com/Heliogrim/Heliogrim-Engine/issues/519)).
- KTX conversion into a texture has no GPU test ([#407](https://github.com/Heliogrim/Heliogrim-Engine/issues/407)).
- `HeldFrameKeepsDestroyedPoolBuffer` failed once in a full test run; the cause is unknown ([#554](https://github.com/Heliogrim/Heliogrim-Engine/issues/554)).

## Changing it

- **A new command** is a type in `Engine.Graphics.Render.Command/Commands`, an entry in the closed `CommandSet` and a `translate` overload in `VkRCmdTranslator`.
- **A new required feature** goes into `checkDeviceRequirements` together with its first user and a test in `DeviceRequirements.cpp`, and into ADR-0015.
- **A change to `RetireQueue` or `VkTimeline`** starts with the TLA+ model beside the source.

| Tests | Cover |
|---|---|
| `HostReadGpu.*`, `ReadbackRing.*` (Gpu), `CompileReadback.*`, `Declare.Readback*` (no device) | readback |
| `IndirectCount.*`, `CommandGpu.FillBuffer*` (Gpu), `IndirectBufferView.*`, `IndirectCountView.*` | indirect draws |
| `BindlessSet.*` (Gpu), `BindlessContract.*`, `BindlessBounds.*` | bindless set |
| `RetireQueue.*`, `EditorSceneBoot.CowResourcesPublishAtExtract`, `TwoSlotScene.*`, `GraphRendererGpu.*` | frames in flight |
| `SparseInstancePoolGpu.*`, `SparseRangePoolGpu.*`, `LegacyPoolClamp.*`, `SparseBufferBinding.*`, `KtxHeader.*` | pools and loading |
| `DeviceRequirements.*`, `TimestampGpu.*`, `TimestampInterval.*` | device check, timestamps |

To test a race between frames, hold a frame on the GPU with `HostGate` ([`ExecutorGpu.hpp#L63`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Harness/ExecutorGpu.hpp#L63)), do the replacement, then release it. `RenameAcrossTwoFramesInFlight` is a short example.
