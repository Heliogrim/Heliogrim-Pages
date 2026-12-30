# GPU Scene Tables

**Status**: <span class="hg-status design">experimental</span>. The tables were merged 2026-12-26 with [PR #583](https://github.com/Heliogrim/Heliogrim-Engine/pull/583) (chunk W15.12). The upload with the scene view was merged 2026-12-27 with [PR #612](https://github.com/Heliogrim/Heliogrim-Engine/pull/612) (chunk W15.13). Nothing draws from the tables yet (W15.14); the picture still comes from the legacy `staticInstancePool`.
**Verified against**: engine commit [`fe08aa9ae`](https://github.com/Heliogrim/Heliogrim-Engine/tree/fe08aa9ae00c6e2b6ee05ce491752f10a393408d) (branch `feat/gpu-scene-scatter`, PR #612), 2026-12-26. The changed parts were checked by reading the code; nothing was built or run for this page. Numbers from a pull request are marked as such.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Graphics.Scene.Gpu` (instance tables, block allocator, instance seam), `Engine.Graphics` (geometry tables, `TableMirror`, `TableBuffer`, `GlobalResourcePool`), `Engine.Graphics.Loader` (registers meshes), `Engine.Graphics.Render.Passes` (uploads with the scene view), `Engine.Render.Scene` (owns the scene tables), `Engine.Graphics.Scene.Model` (writes instances), `Engine.Accel.Lang` (`cameraRelative`)
**Related**: [GPU-driven design](../../topics/render-graph-gpu-driven/gpu-driven-design.md) (sections 4, 6, 12 and 18: what the tables are for), [large-world design](../../topics/render-graph-gpu-driven/large-world-design.md) (cells and offsets), [work packages](../../topics/render-graph-gpu-driven/work.md) (W15.12 and its followers), [render graph](../render-graph/index.md), [deferred changes](../deferred-changes/index.md) (the retire queue), [ASL](../accel/asl.md), [GPU test harness](../gpu-test-harness/index.md)

## Overview

The tables describe the scene as flat arrays that a shader can index: one row per instance, per mesh, per mesh section. A later compute pass reads them to cull and to build draws without the CPU touching each object.

There are two sets:

- **Scene tables** (`GpuSceneTables`): instances and their blocks. One set per `RenderSceneSystem`.
- **Geometry tables** (`GeometryTables`): meshes and their sections. One set per device, owned by `GlobalResourcePool`.

Each table has a CPU copy with one dirty bit per record. Writes go to the CPU copy. `takeUploads`, made to be called once per frame, hands out the dirty records and a device buffer that grows when needed; the caller records the upload.

```hg-diagram
flowchart LR
    L["StaticGeometryTransformer<br/>loads a mesh"] -->|"add"| G["GeometryTables<br/>CPU copy"]
    M["StaticGeometryModel<br/>create, update, destroy"] -->|"writeInstance"| S["GpuSceneTables<br/>CPU copy"]
    S -->|"takeUploads by SceneViewSource"| T["sceneTableCopy, sceneTableUpload,<br/>scene::scatter"]
    G -->|"takeUploads by SceneViewSource"| T
    T --> D["device buffers"]
    M -->|"legacy, drawn today"| P["staticInstancePool"]
```

| State at this commit | |
|---|---|
| Loaded meshes get a geometry id | yes, every mesh that the static geometry loader loads |
| Static geometry models write their instance | yes, on every update |
| Device buffers exist and are filled | yes, when a scene view is rendered with a device; a buffer is created by the first `takeUploads` |
| A pass draws from the tables | no; only `scene::scatter` touches them, to write transforms and stamps |
| Static groups, escaped instances, cull classes | built and tested, no production caller |

## Quick start

Register an instance, write it, remove it. From [`SceneInstanceSeam.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Test/SceneInstanceSeam.cpp#L67-L70) (`t.tables` is a `GpuSceneTables`):

```cpp
const auto id = *t.tables.allocateDynamic();
auto world = basis({ 1.F, 2.F, 3.F }, { 4.F, 5.F, 6.F }, { 7.F, 8.F, 10.F });
world[3] = math::fvec4 { 4.F, 5.F, 6.F, 1.F };
writeInstance(t.tables, id, { .world = world, .geometry = { 3u }, .materialBase = 7u, .layerMask = 6u });
```

`removeInstance(tables, id)` ends it. `allocateDynamic` returns `None` when the tables are at their maximum, so production code must check it. In the engine, get the tables with `RenderSceneSystem::getGpuSceneTables()`; it is null before `prepare` and after `cleanup`.

## Concepts

### What each table holds and who writes it

Scene tables, in the order of [`SceneTable`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Scene.Gpu/GpuSceneTables.ccm#L13):

| Table | One record | Written by |
|---|---|---|
| `eInstanceTransform` | 64 B per instance: three rows of the world matrix, with the offset in `w`, and the integer cell | `write`, normally through `writeInstance` |
| `eInstancePrevious` | the transform before the last accepted upload, same layout | `scene::scatter` on the GPU for moves; copy regions for long runs of new instances. No CPU copy |
| `eInstanceStamps` | one `u32` per instance: the serial of the upload that last wrote the transform | `scene::scatter` and copy regions. No CPU copy |
| `eInstanceRefs` | 32 B per instance: geometry id, first material slot, flags, deform, layer mask, two words of custom data | `write`; `free` clears it, `markEscaped` sets its flag |
| `eInstanceBlocks` | 48 B per block: cell, first slot, covered count, flags, bounds, distances | the tables themselves, after every change of a block. Bounds and distances stay zero until W15.14 |
| `eEscapedInstances` | the slot index of each escaped instance | `markEscaped` and `free` |
| `eSceneCounts` | one 64 B record: live counts and high-water marks | the tables themselves, after every change |
| `eCullClasses` | 256 rows of 16 B: distances, minimum screen size, LOD bias | `setCullClass`; no production caller |

Geometry tables, in the order of [`DeviceTable`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics/Geometry/GeometryTables.hpp#L45):

| Table | One record | Written by |
|---|---|---|
| `eEntries` | 64 B per mesh: local sphere and box, kind, section count, first section, vertex offset, LOD range | `add`, called when a static mesh is loaded |
| `eSections` | 16 B per section: first index, index count, vertex offset, flags | `add` |
| `eCullClasses` | one byte per mesh, four to a word, mesh 0 in the lowest byte | `add` resets it to class 0, `setCullClass` changes it; no production caller |
| `eMaterialSlots` | 16 B per slot, an interim record | **nothing**; it stays zero, and grows to the largest section count of any mesh. Real materials come with W16.1 |

The record layouts are in [`Records.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Scene.Gpu/Records.ccm) and [`GeometryRecords.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/094d2f3bcedff0f833aaed20c86b5c76648be9a7/src/Engine.Graphics/Geometry/GeometryRecords.hpp).

### Ids

- **`InstanceId`** is a slot index and a generation. The index is the row in every instance table. `free` raises the generation at once, so an old id never reaches the next owner of the slot. The generation lives on the CPU only: a shader sees just the index.
- **`GeometryId`** is an index without a generation. Do not keep one longer than the mesh it came from.
- **`GroupId`** names a group of instances that was allocated together.

### Blocks

Instance slots are handed out in blocks, so that a later pass can cull a block before it looks at its instances. A block has 32, 64, 128 or 256 slots and is one of two kinds:

- **Dynamic**: `allocateDynamic` takes one slot. It uses the lowest free slot of the lowest block that has room, and opens a new block of 256 when none has. Dynamic blocks carry `eNoBlockCull`, because their members are not near each other. All models use this today.
- **Group**: `allocateGroup` places many instances of one cell. It sorts them in Morton order (a curve that keeps near points together), fills blocks of 256, and puts the rest into the smallest block that fits it. A static group gets `eStatic`.

A block belongs to its size class for good: blocks are never split or merged, and a dynamic block never becomes a group block. `count` in the block record is one past the highest live slot, not the number of live instances. A reader has to skip slots without `eVisible`.

### When a freed slot is reused

`free` makes the id invalid at once, clears the instance's refs, and hands the slot to the [retire queue](../deferred-changes/index.md) of the graphics queue. The slot is given out again when every frame that was open at that moment has ended and the GPU has finished it, and not before the next `CommandQueue::extract()`. A frame in flight therefore never sees a new instance in an old slot.

What comes back depends on the kind:

- a **dynamic** slot comes back alone;
- a freed **group member** leaves a dead slot, and only `freeGroup` returns the blocks;
- a block with live **escaped** members stays after `freeGroup` until the last of them is freed.

A geometry id and its section range wait in the same way. A result that the GPU wrote earlier can still name an old slot: nothing records in which frame a slot was handed out, so a readback cannot tell. That check is part of W14.3.

### Flags

`InstanceFlag` in the refs record:

| Flag | Set by |
|---|---|
| `eVisible`, `eCastShadow` | the caller; both on by default in `InstanceWrite` |
| `eUniformScale`, `eMirrored` | `writeInstance`, from the matrix; the caller's value is ignored |
| `eEscaped` | `markEscaped`; `write` keeps it |
| `eEditorSelected`, `eRtVisible`, `eRtOpaque`, `eRtMask` (bits 8 to 15), `eGame` (bits 16 to 31) | the caller; nothing sets or reads them yet |

An **escaped** instance is a member of a group that moved away from its block. It keeps its slot and joins the escaped list, so that it can be tested alone. There is no call that takes the mark back; free the instance.

## Recipes

### Register and update an instance from a render model

`StaticGeometryModel` is the only model that writes the tables, and the pattern to copy: read the geometry id of the mesh, allocate once, write on every update. From [`StaticGeometryModel.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Scene.Model/StaticGeometryModel.cpp#L171-L205):

```cpp
// Also retries a refused allocation.
if (not _gpuInstance) {
	_gpuInstance = tables->allocateDynamic();
}

// Equal writes cost no upload, so every update writes.
if (_gpuInstance) {
	writeInstance(*tables, *_gpuInstance, { .world = _owner->getUniverseMatrix(), .geometry = geometry });
}
```

- `geometry` comes from `PolygonMesh::geometry()` under a read guard on the resource, so a mesh that is reloaded in place shows up after its publish.
- A mesh without a geometry id gets no instance. If the model had one, it is removed.
- A refused allocation is tried again on every update.
- `destroy` calls `removeInstance`. `RenderSceneSystem::cleanup` destroys the models before it drops the tables.
- Each update still writes the legacy `staticInstancePool` too. Keep both until the legacy path is removed.

### Give a mesh a geometry id

A mesh loaded by `StaticGeometryTransformer` has one already, with one section per source mesh. The call, for a new loader, from [`StaticGeometryTransformer.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/094d2f3bcedff0f833aaed20c86b5c76648be9a7/src/Engine.Graphics.Loader/Geometry/StaticGeometryTransformer.cpp#L356-L367):

```cpp
const auto bounds = computeBounds(vertices);
// An invalid id if there are no sections or a range lies outside the pools; the mesh still loads.
const auto geometry = pool_->geometryTables().add(
	{
		.localSphere = bounds.localSphere,
		.localMin = bounds.localMin,
		.localMax = bounds.localMax,
		.vertexOffset = static_cast<u32>(vertexBuffer->offset() / sizeof(vertex)),
		.sections = sections
	},
	pool_->poolLimits()
).value_or(GeometryId {});
```

Release it with `GlobalResourcePool::releaseOwnedGeometry(vertices, id)`, while the vertex view is still alive. Meshes built in code (`Cube.cpp`, `Plane.cpp`) do not register, so they have no id and no instance in the tables.

### Allocate a static group

From [`SceneGpuTables.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Test/SceneGpuTables.cpp#L106-L108):

```cpp
auto ids = Vector<InstanceId>(40uz);
const auto centres = Vector<math::fvec3>(40uz);
ASSERT_TRUE(t.tables.allocateGroup(math::ivec3 { 1, 2, 3 }, true, centres, ids).has_value());
```

`ids[i]` belongs to `centres[i]`; the slots follow the Morton order, not your order. The call gives you all slots or none. Keep the returned `GroupId` for `freeGroup`, and write every member afterwards. When a member moves out of its place, call `markEscaped(id)` and go on writing it.

### Upload the tables

The scene view does this: `SceneViewSource` in [`SceneView.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Render.Passes/Shape/SceneView.cpp), with the helpers of [`SceneTableUpload.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Render.Passes/Shape/SceneTableUpload.hpp).

1. **Take** with `takeSceneTables`: scene tables first, then the geometry tables. That way no uploaded instance names a mesh whose entry is missing. If the geometry upload is skipped, the scene upload waits too.
2. **Record** what `declareSceneTableUpload` declares: `sceneTableCopy` (copy from the old buffer and zero fill), `sceneTableUpload` (regions and scatter entries) and the compute pass `scene::scatter`. `importSceneTables` supplies the buffers.
3. **Answer** each take exactly once: `acceptSceneTables` when the frame was submitted, `requeueSceneTables` when it was dropped. A second take before the answer is an assertion. The next take after a requeue repeats the work. An accept of a batch with moves that `scene::scatter` did not write (its pipeline is missing) requeues too.

Import the buffer again whenever `generation(table)` changes: the table has grown into a new buffer.

### Use `cameraRelative` in a shader

`cameraRelative` turns a position in the world into a position relative to the camera, without losing precision far from the origin.

```
cameraRelative(s32vec3 cell, f32vec3 offset, s32vec3 camCell, f32vec3 camOffset, f32 cellSize) -> f32vec3
```

- **Takes** the cell and the offset inside it of the point, the same two of the camera, and the edge length of a cell.
- **Returns** `f32vec3(cell - camCell) * cellSize + (offset - camOffset)`, in the unit of the offsets. The cells are subtracted as integers first, so large coordinates cancel exactly.
- `cellSize` must be a power of two. The compiler does not check it.
- It works in every stage and needs no device feature. There is one overload: four arguments or other types are an error.

From [`IrSpirvGateTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/094d2f3bcedff0f833aaed20c86b5c76648be9a7/src/Engine.Accel.Compile.Test/IrSpirvGateTest.cpp#L84-L96):

```
@input (mode = bind, id = "block", class = push) block push { s32vec3 camCell; f32vec3 camOffset; };
@output (mode = forward, id = "color") f32vec4 color;
fn main() {
	let cell = s32vec3(s32(frag_coord.x));
	color = f32vec4(cameraRelative(cell, frag_coord.xyz, push.camCell, push.camOffset, 256.0), 1.0);
}
```

For an instance, `cell` is `InstanceTransform::cell` and `offset` is the `w` of the three rows. The result is the origin of the instance; rotation and scale are in the `xyz` of the rows. `hg::engine::graphics::scene::cameraRelative` does the same steps on the CPU ([`CameraRelative.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/094d2f3bcedff0f833aaed20c86b5c76648be9a7/src/Engine.Graphics.Scene.Gpu/CameraRelative.ccm)).

### Run the million-instance scene

`makeMillionScene` builds 1,000,000 instances of 1,000 meshes on 8 by 8 cells of 256 m, nine static for each dynamic one. The same seed gives the same scene. The test writes it into the tables, uploads it, and compares what comes back. It draws nothing.

Build the target `Heliogrim-Engine.Graphics.Gpu.Test` with optimisation, then run the disabled test by name:

```powershell
cmake --build .\cmake-build-relwithdebinfo-visual-studio-clang --target Heliogrim-Engine.Graphics.Gpu.Test
.\dist\RelWithDebInfo\amd64-windows\Heliogrim-Engine.Graphics.Gpu.Test.exe --gtest_also_run_disabled_tests --gtest_filter=MillionSceneRunner.DISABLED_Fills1M
```

It prints the time to fill, the time of `takeUploads` and the uploaded bytes. The other tests of [`SceneTablesBenchTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Gpu.Test/Test/SceneTablesBenchTest.cpp):

| Test | What it does |
|---|---|
| `MillionSceneRunner.Fills10K` | the same with 10,000 instances and 64 meshes; runs by default |
| `MillionScene.IsDeterministic` | checks the generated scene, needs no GPU |
| `SceneTablesBench.DISABLED_BlockClassCounts` | prints blocks and slots for each block size and growth factor, needs no GPU |

What the machine needs is on the [harness page](../gpu-test-harness/index.md#running-it).

## Reference

### `GpuSceneTables`

[`GpuSceneTables.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Scene.Gpu/GpuSceneTables.ccm). "Any" means any thread; "frame" means the one owner of the frame.

| Call | Does | Thread |
|---|---|---|
| `allocateDynamic() -> Opt<InstanceId>` | one slot; `None` and a logged error at the maximum | any |
| `allocateGroup(cell, isStatic, centres, ids) -> Opt<GroupId>` | many slots in blocks of their own; all or none | any |
| `free(id)`, `freeGroup(group)` | see [reuse](#when-a-freed-slot-is-reused) | any |
| `markEscaped(id)` | sets `eEscaped`, adds the slot to the escaped list | any |
| `write(id, transform, refs, motion)` | stores both records; `eDiscontinuous` marks a teleport; asserts on a dead id in Debug, ignores it otherwise | any |
| `setCullClass(index, class) -> bool` | index 1 to 255; class 0 is never culled and cannot be set | any |
| `takeUploads()`, `accept(uploads)`, `requeue(uploads)` | see [upload](#upload-the-tables) | frame |
| `withhold(uploads)` | turns the open batch into a skipped one; it still needs its answer | frame |
| `lastDrawnSerial()` | serial of the last accepted upload that wrote stamps | frame |
| `generation(table)`, `stats()` | buffer generation; live counts and high-water marks | any for `stats`; read `generation` on the frame |

`InstanceWrite` ([`InstanceSeam.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Scene.Gpu/InstanceSeam.ccm#L20)) has these defaults: identity `world`, `materialBase` 0, flags `eVisible` and `eCastShadow`, `layerMask` 1. `deform` and `customData` can only be set through `write`.

### `GeometryTables`

[`GeometryTables.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics/Geometry/GeometryTables.hpp), reached through `GlobalResourcePool::geometryTables()`.

| Call | Does | Thread |
|---|---|---|
| `add(desc, limits) -> Opt<GeometryId>` | `None` if there is no section or a range lies outside the vertex or index pool | any |
| `remove(id)` | id and sections are reused after the freeing frame has retired | any |
| `setCullClass(id, class) -> bool` | false above 255 or for an id that is not live | any |
| `takeUploads()`, `accept(uploads)`, `requeue(uploads)` | as for the scene tables | frame |

### Budget

[`GpuSceneBudget`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Scene.Gpu/GpuSceneTables.ccm#L26). `RenderSceneSystem` always uses the defaults; there is no project setting.

| Field | Default | Meaning |
|---|---|---|
| `initialInstances` | 16,384 | first size of the instance tables |
| `maximumInstances` | 2,097,152 | slots, counting unused ones inside blocks; beyond it an allocation is refused |
| `growthFactor` | 1.5 | next size when a table is full |
| `uploadBytesPerFrame` | 8 MiB | defers only instances the GPU cannot show yet, see [instances in one take](#instances-in-one-take) |
| `scatterRunBytes` | 4,096 | new instances in a run of this many transform bytes are copied, not scattered |

## Performance

Measured by the author of the pull request, not repeated here:

- `DISABLED_Fills1M`, one run, RelWithDebInfo, PR #583, before the scatter upload: 866 ms to allocate and write one million instances, 70 ms for the `takeUploads` after it, 96,187,792 bytes to upload. PR #612 has no measurements yet.
- Smallest fitting block against blocks of 256 only, on 4,096 uneven cells with 1,023,362 live instances: both use 6,066 blocks, but 1.18 slots per live instance instead of 1.52. This is why there are four sizes.
- The same scene needs up to 1,016,200 slots for one million instances, so a maximum of 1,048,576 would leave almost no room.

What to know when you write code against the tables:

- Writing equal bytes marks nothing, so it costs no upload. It still costs the lock and the comparison.
- One lock guards all scene tables, and each model takes the read guard of its mesh on every update. The cost per update has not been measured.
- A growth frame copies the whole old table on the GPU, on top of the changed records.

## How it works

### Dirty records

[`TableMirror`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics/Pool/TableMirror.hpp) keeps the CPU copy and one dirty bit per record. `takeRuns` joins neighbouring dirty records into regions and packs their bytes. If the frame is dropped, `requeueRegions` marks the same regions again; the bytes are then read fresh from the copy, so a newer write wins.

### Instances in one take

These rules came with PR #612. The scene change stream (W02.21, accepted 2026-12-27) keeps them ([design](../../topics/render-graph-gpu-driven/gpu-driven-design.md) sections 6 and 12.2).

- A moved instance becomes a 72 B scatter entry. `scene::scatter` copies the current transform to the previous table, then writes the new one and the stamp.
- A new or teleported instance is a discontinuity: the new transform goes to both tables, so it has no object motion.
- The serial of an upload comes from one process-wide counter. All stamps of the upload get it.
- The budget defers only instances the GPU cannot show yet. Moves, removals and all other tables always go out.

### How a table grows

[`TableBuffer`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics/Pool/TableBuffer.cpp) owns the device buffer. When a take needs more records than fit:

1. The new size is the old one times 1.5, or the needed size if that is larger, rounded up to the table's step and capped at the maximum. The instance tables step by 256 records: 16,384 becomes 24,576.
2. A new buffer is created. Its generation goes up by one.
3. The upload carries `copySize` bytes to copy from the old buffer and `fillSize` bytes to set to zero behind them.
4. `accept` gives the old buffer to the retire queue, so a frame in flight can go on reading it.

Several growths before one frame end in one copy from the last buffer that was accepted. Tables never shrink. The maximum is a soft limit with a logged error. If memory runs out while a table grows, the old buffer stays and that upload is skipped and kept for later; a failed first allocation still panics ([`TableBuffer.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics/Pool/TableBuffer.cpp#L124-L134)).

### Ownership and shutdown

- `RenderSceneSystem` creates the scene tables in `prepare` and drops them in `cleanup`, after `clear()` has destroyed the models. The object itself goes through the retire queue.
- `GlobalResourcePool` creates the geometry tables with the retire queue of the graphics queue, and drops them in `destroy`.
- Slots waiting in the retire queue share the allocator's state, so they may run after the tables are gone.

## Debugging

- **A model has no row**: check that its mesh has an id (`PolygonMesh::geometry()`), and look for the logged error about the maximum. A model tries again on every update.
- **Assertion in `write`, `free` or `remove`**: the id is stale. It was freed before, perhaps by `freeGroup`.
- **Old content in a buffer**: the import still uses the old buffer. Compare `generation(table)`.
- **Look at the bytes**: `TableReadback` in the harness copies every table back to the CPU; `recordAt<InstanceRefs>(words, index)` reads one record.

## Limits and known issues

- **Nothing is drawn from the tables** (W15.14). The upload is on `master` (PR #612).
- **Moves have no limit.** The worst case is 151 MB in one frame. That counts moves only; with changed refs it is about 218 MB.
- **A failed growth holds back moves and new instances** until a growth succeeds. Instances that were removed, or whose mesh or material changed, get empty refs at once, so an object with a changed mesh or material disappears for that time.
- **Table buffers never shrink.**
- **While the scatter pipeline is missing**, a target sends its first upload once and holds the next ones back. The full upload follows one frame after the pipeline is ready. A target without `DepthBlock` never gets an upload accepted.
- **Several targets of one scene**: `previous` is the state before the last accepted upload, not that target's own last draw.
- **No game call marks a teleport.** `InstanceWrite::teleported` exists, but until `teleportTo` (W02.24) and its reader in render (W15.26) exist, a real teleport uploads as a move.
- **Unchanged models still write** their record on every update, until W15.26.
- **A failed first allocation of a table still panics.**
- **The scatter shader is embedded in C++**, because `assets/` is not tracked.
- **Test gaps** (PR #612): the catch path and destructor of `SceneViewSource`, and an upload that needs a second dispatch. `MillionScene.cpp` has to keep `spawnBytes` equal to `deferrableBytes` by hand.
- **No large world yet.** `splitTranslation` always returns cell 0 and the whole translation as offset, until W07.2. The transforms of the million-instance scene also have cell 0. `cameraRelative` itself is ready.
- **No block bounds and distances** (W15.14) and **no materials** (W16.1): the fields exist and are zero.
- **Vertex and index ranges come back too early.** When a mesh goes away its geometry id waits for the GPU, but its ranges in the vertex and index pools are free at once. W15.18 releases them together.
- **Block sizes are fixed.** `BlockAllocatorDesc::blockClasses` exists, but `GpuSceneTables` passes only the maximum. When a new block of the right size does not fit, a free block of another size is not used.
- **Order inside the frame is not checked.** No `RetireQueue::extract` may run between filling an upload and the `begin()` of its frame, see the comment in [`SceneView.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/fe08aa9ae00c6e2b6ee05ce491752f10a393408d/src/Engine.Graphics.Render.Passes/Shape/SceneView.cpp#L130-L132). Nothing asserts it.
- **Mesh indices are not checked** on load ([#362](https://github.com/Heliogrim/Heliogrim-Engine/issues/362)).
- The harness gives its host buffers memory of their own, because the pooled allocator maps one memory block twice ([#580](https://github.com/Heliogrim/Heliogrim-Engine/issues/580)).

## Changing it

| You change | Run |
|---|---|
| Block allocator, Morton order | `Engine.Graphics.Test`: `SceneBlockAllocator.*`, `SceneMorton.*` |
| A record layout | `SceneRecords.*`, and the design section that lists the fields |
| Tables, mirror, growth | `GpuSceneTablesHost.*`, `SceneTableMirror.*`, `TableBufferGrowth.*`; on a GPU `GpuSceneTables.*` |
| Take, budget, upload passes | `SceneTableTake.*`, `SceneTableUpload.*`; on a GPU `GpuSceneTables.*`, `EditorSceneBootTables.*`; timings with `SceneUploadRunner.DISABLED_*` |
| Geometry tables, mesh loading | `SceneGeometryTables.*`; on a GPU `GeometryLoad.*` |
| Instance seam, static geometry model | `SceneInstanceSeam.*`; on a GPU `EditorSceneBootTables.*` |
| `cameraRelative` | `CameraRelativeHost.*`, `BuiltinTest.CameraRelative*`, `UniformityTest.CameraRelativeFollowsItsArguments`, `IrSpirvGateTest.CameraRelativeSample`; on a GPU `CameraRelative.*` |

- The GPU tests are in `Engine.Graphics.Gpu.Test`, a target of its own. The others need no device.
- `CameraRelative.MatchesDoubleReference` compares the shader with a `double` calculation, with cells up to 39,000 in each direction (about 10,000 km). `CameraRelative.MatchesCpuTwin` keeps the CPU function in step.
- Keep the lock order: tables, then allocator, then mirror.
- A new table record must be trivially copyable and a multiple of 4 bytes.
- The provisional calls D2 to D7 of PR #612 are noted in sections 6 and 12.2 of the design.
