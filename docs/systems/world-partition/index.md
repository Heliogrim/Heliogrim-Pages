# World Partition Cells

**Status**: <span class="hg-status design">experimental</span>, first slice, merged 2026-12-26 with [PR #525](https://github.com/Heliogrim/Heliogrim-Engine/pull/525). The parts exist and have tests, but no engine or editor code gives a universe a cell manifest, a streaming source or a package backend yet. In a running editor or game nothing streams.
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, checked by reading the code; nothing was built or run. Snippets are copied from `Engine.Cell.Test` and `Engine.Cell.Package.Test`.
**Modules**: `Engine.Cell`, `Engine.Cell.Package`, `Engine.Cell.Schedule`; the panel is in `Editor.UI.Panel/Cell` (see the [module map](../../architecture/modules.md)).
**Related**: [world partition design](../../topics/storage-streaming/world-partition-design.md) (reasons, and everything planned), [work page W40.2](../../topics/storage-streaming/work.md), issue [#120](https://github.com/Heliogrim/Heliogrim-Engine/issues/120), [actors](../actors/index.md), [package commits](../package-commits/index.md), [deferred changes](../deferred-changes/index.md), [task graph](../scheduler/task-graph.md).

## Overview

A world is cut into square columns, called leaves, on the X/Z plane. A **cell** is one leaf on one height layer (surface, cave). It is the unit that is loaded, activated, owned and stored. Each `core::Universe` owns one `cell::CellStreaming`, which decides once per step which cells are resident and which cell owns which actor.

What you can rely on today:

| Part | State at this commit |
|---|---|
| Grid, manifest, quadtree index, height layers | built |
| State machine with priorities, budgets, hysteresis, pins | built |
| Stage in the frame, mounted by the editor and the game engine | built |
| Actor membership and moves across borders | built |
| Cell and manifest packages: write, read back through the IO queue | built, called only by tests |
| Creating the actors of a loaded cell | **missing**: `PackageCellBackend` publishes no group, so a cell read from a package turns active with no actors |
| Saving a cell from the editor | **missing** |
| Sources from the viewport or game code, a public `hg::` API | **missing** |

Use a plain `Level` for content today. Work with this system if you continue W40.2 or write a test against cells.

```hg-diagram
flowchart LR
    SRC["Streaming sources<br/>and pins"] --> STR["CellStreamer<br/>states, budgets"]
    MAN["CellManifest<br/>+ CellIndex"] --> STR
    STR -->|"beginLoad, activate, release"| BE["CellBackend<br/>PackageCellBackend"]
    BE --> IO["CellIo<br/>IO queue, decode tasks"]
    IO --> PKG[("cell packages")]
    STR -->|"cell state"| CS["CellStreaming<br/>members, ownership"]
    CS --> REG["Actor registry<br/>and scene"]
    CS -->|"snapshot"| UI["Cells panel"]
```

## Quick start

Give the universe a manifest and a backend, then pin a cell. Trimmed from `CellActivation.StageSkipsUniversesWithoutCellStreaming` ([`CellActivation.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Test/CellActivation.cpp#L115)); `live` is a universe that holds `level`, `backend` is the test's `FakeCellBackend`, `rowOf` and `keyOf` are test helpers:

```cpp
auto manifest = cell::CellManifest {};
manifest.upsert(rowOf(keyOf(0, 0), level->guid()));
live->getCellStreaming().setManifest(std::move(manifest));
live->getCellStreaming().setBackend(backend);
live->getCellStreaming().pin(keyOf(0, 0));
```

In an engine the `CellStreaming` stage then calls `step()` once per tick. A test calls `step()` itself.

## Concepts

### Cells, leaves and layers

- **`CellCoord { x, z }`** names a leaf. Leaves are centred: leaf `k` covers `k * leafSize` plus and minus half a leaf, so the world origin is the middle of leaf `(0, 0)`. `cellOf` and `cellOrigin` convert.
- **`CellKey { coord, layer }`** names a cell.
- **Leaf size** is a property of the manifest, 256 m by default. A valid size is a power-of-two multiple of 64 m (`validLeafSize`).
- **Layers**: at most 64 per manifest. `surfaceLayer` (0) always exists and covers every height. Each other layer has a height band, which `setBand` can override per cell. `addConnection` links two cells through a portal box.
- **`CellManifest`** holds the leaf size, the layers and one `ManifestRow` per non-empty cell: owning level, package locator, size, actor count and height range. A cell without a row is never requested by a source.
- **`CellIndex`** is a quadtree over the rows. It only speeds up queries; its inner nodes own nothing.

A cell belongs to exactly one level, named by its row. `CellStreaming::cellsOf(level)` lists a level's cells.

### States

```hg-diagram
stateDiagram-v2
    [*] --> Unloaded
    Unloaded --> Requested: wanted
    Requested --> Unloaded: no longer wanted
    Requested --> Loading: budgets allow
    Loading --> LoadedInactive: read and decoded
    Loading --> Unloading: cancelled or failed
    LoadedInactive --> Activating: in active radius
    LoadedInactive --> Unloading: out of range or evicted
    Activating --> Active: no group left
    Activating --> Deactivating: out of active range
    Active --> Deactivating: out of active range
    Deactivating --> Activating: back in active radius
    Deactivating --> Unloading: members destroyed
    Unloading --> Unloaded: backend released the slot
```

| State | Meaning |
|---|---|
| `eUnloaded` | no slot is held; the manifest row is all there is |
| `eRequested` | waits for a budget |
| `eLoading` | reads or decode tasks run, or a referenced asset is not ready |
| `eLoadedInactive` | loaded, but no actor exists |
| `eActivating` | groups of actors are published within the time budget |
| `eActive` | every group is published; the cell can own actors that walk in |
| `eDeactivating`, `eUnloading` | members go, then the slot is released |

Flags sit beside the state: `ePinned`, `eFailed` (the load failed, no retry) and `ePartial` (the backend rejected a group).

### Which thread calls what

| Call on `CellStreaming` | From |
|---|---|
| `pin`, `unpin` | any thread; applied at the start of the next `step()` |
| `snapshot`, `statsSnapshot`, `layersSnapshot`, `leafSizeSnapshot` | any thread; values are from the end of the last step or the last `setManifest` |
| everything else | the code that steps it, or a stage that writes `acs::Registry` and `SceneBase`; there is no lock |

Never read `state()` or `members()` from the UI thread. Use the snapshot.

### Who owns an actor

A cell member is owned by its cell, not by `Level::getActors()`. Its `getLevel()` still returns the level of the cell. `Level::destroyActor` finds cell members too, and refuses a member of another level.

## How streaming decides

`CellStreamer::step` runs these steps in order ([`CellStreamer.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/CellStreamer.cpp#L43)):

1. **Take finished loads** from the backend.
2. **Collect wants.** Each source picks its height layer and visits the cells in reach. Pins count as wanted at distance 0 with priority class 0.
3. **Move states** as in the diagram.
4. **Evict** when loaded bytes pass the budget. Only cells that no source wants any more go, the least important first.
5. **Request** new cells, the most important first, until a budget is reached.
6. **Activate** groups until the time budget is used. The last group may overshoot it.
7. **Destroy and release**, at least one destroy call per step.

**Distance** is measured from the source to the edge of the leaf, plus the height gap to the cell's band. **Priority** is the source's class first (0 player, 1 server interest, 2 editor, 3 prefetch), then the distance.

**Radii.** A cell loads within `loadRadius` and activates within `activeRadius`, if the source's target is `StreamTarget::eActive`. It deactivates only beyond `activeRadius` plus the margin, and unloads only beyond the larger radius plus the margin. Settled cells also wait `minResidentSteps`, so a source that moves back and forth over a border causes no reloads.

**Layers.** A source sees the cells of its current layer. The layer changes when the source leaves the band by more than 4 m or stands in a portal. Underground it also sees the surface cells of its own leaf and the eight around it, and cells at most two connections away.

**A failed load is not retried.** The cell stays unloaded with `eFailed` until `CellStreamer::resetFailure` or a new manifest clears it. A pin does not clear it.

### The stage

`CellStreamingStage` (`::Core::Cell::CellStreaming`) steps every current universe of the engine, one after another. It runs after `ActorTickPrePhysics` and before `SceneBroadcastPrePhysics`, so changes reach the scene in the same frame. It reads `Timing` and writes `Registry`, `SceneBase` and `CellResidency` ([`CellStreamingStage.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Schedule/CellStreamingStage.cpp#L63)).

`CellStreaming::step` does more than the streamer: it applies pins first, and afterwards destroys the members of cells that stopped being live, lands waiting editor moves, moves ownership across borders and publishes the snapshot.

## Recipes

### Pin a cell

A pin loads and activates a cell without any source, and keeps it active. From `CellMembership::activate` ([`CellMembership.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Test/CellMembership.cpp)):

```cpp
cellStreaming().pin(key_);
ASSERT_TRUE(stepUntil(key_, CellState::eActive));
```

`unpin(key)` drops it. Pins are a set, not a counter: two callers that pin the same cell share one pin, and the first `unpin` removes it. A pinned key without a manifest row becomes an empty active cell. A pin raises the priority but still waits for the budgets.

### Stream around a viewer

From `CellIoTest.StreamerLoadsCancelsAndReloadsThroughPackages` ([`CellIo.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Package.Test/CellIo.cpp#L631)), which drives a `CellStreamer` directly; `CellStreaming` has the same three calls:

```cpp
const auto id = streamer.addSource(StreamingSource { centre, 100.0, 0.0, StreamTarget::eLoaded, 0u });
```

The fields are position, load radius, active radius, target and priority class. Call `updateSource(id, position)` when the viewer moves and `removeSource(id)` when it goes. `eLoaded` stops at `eLoadedInactive`.

### Hear about a border crossing

Trimmed from `CellMembership.CrossingIntoActiveCellMovesOwnership`:

```cpp
const auto listener = [&](nmpt<Actor>, const CellKey from_, const CellKey to_) {
	changes.emplace_back(from_, to_);
};
cellStreaming().onOwnershipChange(listener);
```

`onOwnershipChange` keeps a reference to the callable, so the callable must outlive the universe's cell streaming. Listeners cannot be removed.

### Move an actor to another cell in an editor action

Trimmed from `CellMembership.EditorMoveIntoUnloadedPinsTarget`:

```cpp
auto* const actor = spawn(a, 0.F);
place(actor, 256.F);
EXPECT_EQ(cellStreaming().moveMemberForEditor(actor, b), EditorMove::ePending);
```

Set the new position first. The result is `eMoved`, `ePending` (the target is being loaded and the move lands once it is active) or `eRejected` (no cell member, or the root is more than 8 m outside the target). A move that lands marks both cells dirty. No editor action calls this yet.

### Write a cell and read it back

Trimmed from `CellPackage.CellRoundTrip` ([`CellPackage.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Package.Test/CellPackage.cpp#L173)); `store` is a test wrapper around the storage system:

```cpp
auto keep = Vector<uptr<BufferArchive>> {};
const auto path = _dir / "cell.hgpkg";
ASSERT_TRUE(store.mutate(path, [&](ReadWritePackage& rwp_) {
	const auto dirty = std::array { 0u, 1u, 2u };
	return writeCell(rwp_, testGuid, header, groups, dirty, keep, ArchiveType::eSerializedStructure).has_value();
}));
```

`keep` owns the written buffers and must live until the commit is done. The caller builds the header, including the group ids, archive guids and the hierarchy.

## Actors across borders

The position of the actor's root component counts; child components follow it. Once per step, for each member of an active cell:

1. Up to 8 m (`ownershipMargin`) outside its leaf, nothing changes.
2. Further out, and if the target cell is **active**, the member moves there. Its owner level becomes the level of the target cell, and listeners are called.
3. If the target is not active, the actor stays with its old cell and is destroyed when that cell deactivates.

The move changes ownership only. The actor keeps its address, uid and handle domain, so every `ActorRef` stays valid. A gameplay crossing does not mark a cell dirty.

An actor that must outlive its cell belongs in a level (`Level::addActor`), not in a cell.

## References when a cell unloads

When a cell stops being live, `CellStreaming` destroys its members. For an [`ActorRef`](../actors/index.md#keys-domains-and-references) this is an ordinary destroy: `get()` returns `None` from then on.

- **The ref stays `None` after a reload.** A reloaded actor is a new instance with a new uid, and uids are never reused. An old ref can therefore never point at the wrong actor.
- **To follow an actor across a reload, keep its guid** and ask `Registry::findHandle(guid)`. The `PersistentActorRef` of the [design](../../topics/storage-streaming/world-partition-design.md#54-actorref-into-an-unloaded-cell) does not exist yet.
- **Raw pointers dangle.** Do not keep the result of `addMember` or `members()` across a step.

Tests cover a ref to a destroyed actor (`Relocation.DestroyInvalidatesRefsBeforeHousekeep` in `Heliogrim.Test`). No test takes an `ActorRef` through a cell unload, and a reload that brings actors back cannot happen yet.

## How cells are stored

Each cell is one [package](../package-commits/index.md) with one header archive and one archive per group of actors. The manifest is an archive of its own.

| Archive | Content |
|---|---|
| Header (`CellHeader`) | key, group hierarchy with bounds, per group: actor count, render instance count, bytes and archive guid; referenced assets by class |
| Group | the serialized actor records |
| Manifest | leaf size, guid, layers, bands, connections, rows |

- **Guids are derived**, from the manifest guid, the cell key and the group id. The same content therefore writes the same bytes, and two cell sets never share an archive guid.
- **Groups** keep a dense cell from loading and activating in one piece. `splitGroups` halves the actors along the longest axis until each group is within the given actor and byte limits.
- **Writing**: `writeCell` puts the header and the groups listed as dirty into the package, and drops groups that no longer exist. It checks everything first and refuses with `cell-write-refused` before it changes anything. Only `ArchiveType::eSerializedStructure` is accepted.
- **Reading**: `CellIo` reads the package index, the header, then the groups, nearest to the source first. Reads are unbuffered requests of at most 256 KiB. Group archives are checked for structure and known actor types, not for their crc.
- **Locators** are paths relative to the cell set root. A path that leaves the root fails the load.

**Nothing saves cells today.** Only `moveMemberForEditor` marks cells dirty, and a dirty cell is then held active for the rest of the run so that the edit is not lost. Saving a level does not write its cell members.

## The Cells panel

The panel `editor.cells` is not in the default layout. Open it from the header bar menu, **Panels > Cells**. It shows one line per manifest row of the selected layer: coordinate, centre, state, flags, level and member count. Above that are the loaded bytes, bytes in flight, groups and time of the last step.

| Button | Effect |
|---|---|
| layer name | shows that layer |
| `Pin`, `Unpin` | pins the cell, the only change the panel can make |
| `Refresh` | reads the snapshot again; the panel does not update by itself, not even after a pin |
| `Inspect` | stored only; no viewport source exists that could use it |

In the running editor the list is empty, because nothing sets a manifest. The panel has not been checked in a running editor yet ([W40.5](../../topics/storage-streaming/work.md)).

## Budgets and defaults

`StreamingBudgets` ([`CellStreamer.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/CellStreamer.ccm#L15)). `CellStreaming` always uses these defaults and has no setter; only code that builds its own `CellStreamer` can pass others. Each universe has its own budgets.

| Field | Default | Limits |
|---|---|---|
| `cellBytesInFlight` | 1 MiB | no new load starts while this many bytes are being read |
| `maxCellRequests` | 16 | cells in `eLoading` |
| `maxResidentCells` | 3072 | cells past `eRequested` |
| `residentBytesBudget` | 256 MiB | bytes of loaded cells that are not active yet; active cells do not count |
| `activationBudget` | 1 ms | streamer time per step |
| `groupMaxActors` | 512 | actors destroyed per call |
| `groupMaxBytes` | 256 KiB | nothing yet; `splitGroups` takes its limits as arguments |
| `streamMargin` | 128 m | hysteresis distance; does not follow the leaf size |
| `minResidentSteps` | 60 | steps before a settled cell may leave |

`PackageCellBackend` takes a second byte limit in its constructor, which `CellIo` enforces per request. Pass the same value as `cellBytesInFlight`. A cell larger than the limit still loads, request by request.

The defaults are start values from the design. No measurement exists.

## Reference

| Type | Purpose |
|---|---|
| [`CellStreaming`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/CellStreaming.ccm#L63) | per universe: manifest, sources, pins, members, snapshot; from `Universe::getCellStreaming()`, valid until `teardown()` |
| [`CellStreamer`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/CellStreamer.ccm#L37) | the state machine, usable without a universe |
| [`CellBackend`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/CellBackend.ccm#L19) | what loads, activates and destroys a cell; `NullCellBackend` refuses every load and is the default |
| [`CellManifest`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/CellManifest.ccm#L36), [`CellIndex`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/CellIndex.ccm#L24) | the cells of a world and their quadtree |
| [`LayerPicker`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/Layers.ccm#L40) | height layer of a position, cells in reach |
| [`PackageCellBackend`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Package/PackageCellBackend.ccm#L16), [`CellIo`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Package/CellIo.ccm#L50) | loads cells from packages |
| [`writeCell`, `readCellHeader`, `writeManifest`, `readManifest`, `splitGroups`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Package/CellPackage.ccm#L72) | the package format |

`setManifest` panics while any cell is requested or resident. `setBackend` asserts that no cell with a manifest row is loaded. A backend that is destroyed first detaches itself.

## Debugging

- **Trace**: the span `Cell.CellStreaming` covers the stage. There are no gauges yet.
- **Nothing loads**: check that a manifest and a backend are set, that the cell has a row, and that `eFailed` is not set. `StreamStats::overBudget` means that loaded bytes are over the budget.
- **`addMember` returns `nullptr`**: the cell has no row, its level is not in the universe, or no handle domain is free (the last one is logged). A level added in the same step is not there yet, see below.

| Code | Key | Raised when |
|---|---|---|
| `CEL0001` | `cell-load-failed` | a package could not be opened or read |
| `CEL0002` | `cell-group-rejected` | the backend rejected a group; no backend does yet, except in tests |
| `CEL0003` | `cell-domain-exhausted` | defined, never raised |
| `CEL0004` | `cell-asset-unresolved` | a referenced asset could not be opened |
| `CEL0005` | `layer-rejected` | layer id above the limit or already used |
| `CEL0006` | `cell-write-refused` | a header does not hold together, a group cannot be written, or the encoding is not supported |

A malformed package gives the storage code `package-malformed`.

## Limits and known issues

- **No actors from packages.** `activateNextGroup` returns `eNone` ([`PackageCellBackend.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell.Package/PackageCellBackend.cpp#L130)) and the decoded bytes are dropped. The reference pass this step waited for ([#547](https://github.com/Heliogrim/Heliogrim-Engine/pull/547)) is on `master`, but hydrating into a homed actor still asserts in `Actor.Structured.cpp`.
- **No save, no partition of an existing level, no public streaming API.**
- **Asset readiness is a callback** passed in by the caller. The asset system cannot answer it yet, and a cell that waits for an asset has no timeout.
- **Levels are added and removed late.** `Universe::addLevel` and `removeLevel` queue the change in an `ApplyQueue`, applied in the `Teardown` stage of a later step, or of the same step if it has not run yet. An add after `teardown()` is dropped without a message.
- **Removing a level** destroys its cell members, but the rows stay in the manifest, so sources and pins still load those cells.
- **Members of a cell that unloads are destroyed in one go**, outside the time budget, and at once instead of at a barrier ([#274](https://github.com/Heliogrim/Heliogrim-Engine/issues/274)).
- **Actor positions are floats** here, widened to `WorldPosition`. Far from the origin the border check loses precision.
- **No server role.** No test runs cells with an interest source as a headless server, and render assets are always requested.

## Changing it

- `Engine.Cell.Test`: `CellGrid`, `CellIndex`, `CellLayers`, `CellStreamer` (state machine with a fake clock and backend), `CellMembership`, `CellUniverse`, `CellActivation` (stage order).
- `Engine.Cell.Package.Test`: `CellPackage` (format), `CellIoTest` (reads, budgets, cancel). `makeSyntheticCellSet` writes a 13 by 13 leaf world with a cave layer; its packages hold headers only, no actors.
- `Editor.UI.Test`: `CellViewModel`, `CellViewController`. `Engine.Scheduler.Test`: `TaskGraphTest.EngineFrameBuilds` lists the stage order.
- The next steps are in [section 15 of the design](../../topics/storage-streaming/world-partition-design.md#15-migration-order-for-w402). Missing pieces are marked `shortcut:` in the code, with the step that replaces them.
- A new backend implements `CellBackend`. `release` must return `true` only when nothing can still write to the slot.
- Codes in [`Codes.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Cell/Codes.ccm) are append-only.
