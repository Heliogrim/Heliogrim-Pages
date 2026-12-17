# World Partition (Design)

**Status**: Proposal, draft 2026-12-03, waiting for owner acceptance. Work chunk [W40.1](work.md) (issue [#120](https://github.com/Heliogrim/Heliogrim-Engine/issues/120), system S40, continues [#80](https://github.com/Heliogrim/Heliogrim-Engine/issues/80)). Implementation is W40.2 (section 15). Code read on `master` `54e630cc8` (W02.20 part 1 merged); W02.20 part 2 read as its plan and branch, not merged.

Markers: **Decided** = owner ruling (work page Decisions table, actor-system 4.5, or a settled design named here). **Verified** = traced to a primary source in the [storage-streaming research page](research.md) or checked in code. **Proposal** = this document's call, open to correction. **Owner call** = listed in section 17 with a default. **Builder's call** = left to the implementer.

## 1. Intent

Today `core::Level` holds actors and the universe holds a set of levels; nothing streams. This design splits the world into fixed leaf cells on a 2D grid with authored height layers, streams them by distance to viewers and server interest, activates their actors at the engine's existing barrier, and stores each non-empty cell as its own package. `Level` stays as a named set of cells.

### 1.1 Binding rulings (verbatim)

- **Q40.1 (Decided)**: "Recommendation accepted as the starting point: fixed leaf cells (256 m to start; forest and cave interiors decide the final size) under a quadtree used for streaming priority and server interest, with persistence and ownership at the leaf only. Empty leaves hold no package. The design must get the split right between extreme actor and asset density and wide open, loosely populated regions; the owner points at a VSBVH as the kind of structure that shines there."
- **Q40.2 (input)**: "World scope stated by the owner for the partition design: massive terrains; multi-layered terrain-scale tunnel systems; gigantic caves holding whole kingdoms; giant forests with villages inside trees; wide grasslands, swamps, volcanoes, mountain ranges and borders; wide oceans. The 2D versus 3D cell question (and the cell-size question Q40.1) is decided against this scope; pros and cons are in the conversation record of 2026-11-09."
- **Q40.2 (Decided)**: "2D columns with explicit, authored height layers (surface, cave levels), each with its own height band and packages; terrain and ocean stay on the 2D grid; streaming picks layers by player height and known connections. 3D cubes rejected for now."
- **Q40.3 (Decided)**: "`Level` survives as a named cell set in the public API."
- **ACS identity (Decided)**, binding list verbatim from the W02.20 part 2 plan (Global Constraints):
  - "Ruling 50: a handle names a handle domain, not a place; the domain is fixed at creation for the lifetime of the domain."
  - "Ruling 51: moving an entry between domains frees the old slot at once; one sparse map keyed by uid holds the current location, entries only for moved instances; no forwarders (and no sentinel) in the table."
  - "Ruling 52: references are identity plus location: 64-bit never-reused uid + domain+slot, no generation."
  - "Ruling 46: saved data holds guids, never handles; the guid table maps guid to handle. No uid, location or serial is written by a serializer."
  - "Ruling 48: handle (location) order is taken for now; ruling 28 stands until `HandleOrderWalk`."
  - "Ruling 54: volatile actors have no stable identity: homing out of `volatileDomain` keeps the uid and makes no move-map entry and no guid entry before homing. Ruling 55: no detach after mount; the registry owns domain lifetime (free when empty, one spare), strict teardown."
  - "The registry is not thread-safe. `_moved` and `_guids` change only in registry calls (create, move, destroy, release); never while an apply barrier runs. Readers during a barrier (`resolve`, `bucket`) only read."
- **Actor-system 4.5 rulings, lead lines verbatim** (full text at actor-system 4.5):
  - 28. "**A hot space is cut by record count** (2026-11-29; accepted for now). A space's record bucket is kept in subject order (handle order, the memory order inside the space). A bucket above a threshold is cut into chunks of about equal record count; a cut falls between two subjects, never inside one subject's inbox"
  - 44. "**Pooled actors get a handle table entry in front of their pools, as the first step** (2026-11-30; proposed in an autonomous run, confirmed by the owner). Every pooled actor takes an entry in its space's handle table whose address is its value in its type pool; components stay in per-type pools; pooled creation takes a space." Bears on 5.2: pooled cell actors are created with the cell's hint domain.
  - 45. "**`ComponentRef` is actor, exact type and ordinal** (2026-11-30; proposed in an autonomous run, confirmed by the owner)." (serial instead of ordinal since ruling 52)
  - 46. "**Saved data holds guids, never handles** (2026-11-30 [...]). uids, domains and serials are runtime data only, invalid across sessions and nodes; components always get new serials at load. References in saved data are resolved through the guid table after the load (serialisation design L5); unresolved gives an empty ref and a warning."
  - 47. "**Layout serialization is also a save format, by use case** (2026-11-30, owner). A game with a predefined world that does not mutate at runtime rebuilds/cooks its layout-streamed assets and ships them as a bundle, likewise structural and meta data." Bears on 7.2: a cooked game may ship cell groups as layout streams; W40.2 writes structured records only (my call), the layout form of a group is the cook's later work.
  - 48. "**Locality: handle order taken for now** (2026-11-30, owner, \"taken for now\"). Memory order means the order of allocated data in pages or clusters, and the same applies to the per-type pools. Ruling 28 stands until a full stack exists and real benchmarks are made." Bears on 5.2: a group's actors are created in record order, so handle order follows save order; no reordering is designed here.
  - 49. "**`CachedActorPointer` is decommissioned** (2026-11-30, owner)."
  - 50. **A handle names a handle domain, not a place** (2026-11-30, owner). Option (c) of the W02.20 space-change question: the space bits of `acs::Handle` name the table that holds the entry (a handle domain), fixed at creation for the actor's or component's whole lifetime; domains are process-local work units detached from spatial constraints (bucketing, ruling 28, already splits by record count). The streaming cell an actor is in is data (spatial scene system, ruling 29). A handle never changes until the instance is destroyed: references and subscribed lifecycles rely on it, and there is no tracking of where handles are stored, so no patching and no stop-the-world mark-and-sweep. Domains must not be kept alive by single live entries (fragmentation defeats the point of handles): domains are refilled and compacted. Therefore single entries must be relocatable between domains, which node transfer also needs; it is not cheap, runs rarely and under budget. How: ruling 51. Revises the withdrawn proposal "new handle on a space change"; ruling 30's open item "an actor that changes space" is answered in direction. Unmount (owner, 2026-12-01): an unmounted actor stays in its domain; only level/cell data is cleared; its key survives. Levels do not own domains.
  - 51. **Moving an entry between handle domains: a uid-keyed move map** (2026-11-30, owner; corrected 2026-12-01: forwarders in the table replaced by the uid-keyed map). When an entry moves to another domain (compaction, refill, node transfer; ruling 50), the old slot is freed at once. One sparse map keyed by uid holds the current location, with entries only for moved instances; an entry is removed when the instance is destroyed. A stale reference misses at the slot (uid mismatch or free slot), looks up its uid in the map and self-heals: `ActorRef` and `ComponentRef` rewrite their own location (no reference tracking). There are no forwarder or sentinel entries in the handle table. Records in flight are re-keyed at bucketing and keep source and counter. Saved data never sees a location (ruling 46). A domain is freed once its live entries have moved out; this is what lets domains be freed and moved between nodes. Cost, accepted (owner): the map lives as long as moved instances do, a few bytes per moved entry; moves are rare and budgeted. Moves: no automatic trigger is wired now; the design allows one later (pressure and budget, with hysteresis). Teardown (accepted, owner 2026-12-01): the universe or level despawns its actors before freeing its domains; a domain freed with live actors is a bug, reported with a debug assert, then the actors are force-destroyed so resources release; compaction never destroys, it moves live actors first. Loads create actors in their final domain when it is known. Volatile actors: see ruling 54.
  - 52. **References are identity plus location** (2026-12-01, owner). Identity and location are split so references never run out. Identity: a 64-bit uid from one per-process counter that only rises and is never reused (about 580 years at 1e9 creations per second). Location: domain plus slot, reused freely and at once (no generation, no retirement). A component gets a 32-bit serial within its actor, never reused (4 billion swaps per actor), stored in the component. Keys: actor = {uid64, domain+slot}, component = {actor uid64, owner domain+slot 32, serial32}, 16 bytes each (fits ruling 42). Resolve: load the slot, compare the uid (same cache line), for a component find the serial in the owner's component list; a miss (uid mismatch or free slot) looks up the uid in the move map of ruling 51 and self-heals, or fails. Two forms: the bare key (16 bytes) in engine-internal lists (wake lists, due lists, link lists, record targets): records are sorted by location, the microloop resolves a target once per sequence and keeps the live pointer on the stack until the next sequence, no cache; and the cached reference (`ActorRef`/`ComponentRef` with cached pointer and epoch) only for member-stored, longer-lived references whose scope the engine does not control (a convenience and performance aid). Sort keys use location (ruling 28 unchanged). Supersedes the ordinal of ruling 45 (serial instead; a stale ref can never hit a new component) and the generation in `acs::Handle`. Rejected: generation per slot (wears out per slot, retirement or aliasing), retire + sweep-and-patch (needs tracking every stored reference, sweep pauses, untracked game-code references go stale), slot reference counts (atomic traffic per copy). Cost (estimate): +8 bytes per bare list entry against today's 8-byte handle, about +4 bytes per table entry, +4 bytes per component. Location (owner, 2026-12-01): 12 domain bits plus 20 slot bits, about 4,096 domains of about 1M actors per process; not tight, because domains are process-local. The spare 32 bits of the actor key stay reserved. Serial exhaustion (owner, 2026-12-01): built now is detection only: the add that would exceed the serial range fails with an engine error and asserts in debug, never wraps (estimate: 2^32 adds on one actor take about 2.3 years at one per frame, about 72 minutes at a one-core ceiling of 1M/s). Documented fix, deferred until a real workload nears it: the actor is re-identified: it gets a new uid, its live components get fresh serials from 0, and a cold remap entry keeps old uid -> new uid plus old serial -> new serial for the live components only; references with the old uid resolve through that entry (cold lookup, then self-heal), any other old serial resolves to gone, so restarted serials never alias. The guid is unchanged. Split confirmed (owner, 2026-12-01): uid 64 + domain 12 + slot 20 (+ serial 32 in the component key); it also keeps the bit operations per resolve few. If one domain ever needs more than 2^20-1 live actors, re-open the split (candidate 48 + 16 + 32 (+32)).
  - 53. **Uids never leave the process; links translate** (2026-12-01, owner). The uid is node-local and never sent on the wire, so nodes can restart or be replaced at runtime and their counter starts over. Each link (node to node, server to client) keeps a translation table of short dense link ids (2-4 bytes or varint). The first time an instance crosses a link, the sender announces its link id once with its guid, or a reference into cooked content for static data; afterwards only the link id travels. Both sides map link id to their local location and uid. A link id is reused only after the peer acknowledges its release (no generation on the wire). Migration: the receiver assigns a new local uid and keeps the link id, the source routes records in flight to the receiver (no forwarder in the table, ruling 51), other peers get a remap delta. A restarted node rebuilds its link tables from fresh announcements. Saved data keeps guids (ruling 46). Prior art from memory, unverified: Tribes ghost ids, Unreal NetGUID cache. Details belong to the network work package (Engine.Network is a stub).
  - 54. **Volatile actors have no stable identity yet** (2026-12-01, owner). An actor in a volatile (ephemeral) domain, one without a home universe or level yet, is held by a plain owning pointer (`VolatileActor` holds a `UniquePtr`) and hands out no references: `ActorRef::of` and `ComponentRef::of` return None, and it is never a record target. Homing moves it into its final domain without a move-map entry (ruling 51): it keeps its uid and gets its first stable reference there, so no stale reference can exist. A reference that slipped through anyway resolves to gone (slot uid mismatch, no map entry). Today's detached space already behaves this way for `ComponentRef::get`.
  - 55. **No detach after mount; the registry owns domain lifetime** (2026-12-02, owner). Once an actor is mounted into a level or universe it is never detached back to volatile: `Level::destroyActor` and `Universe::destroyActor` destroy it (the name says destroy, not remove or drop). A component is never detached either: `Actor::removeComponents` is gone; moving a component to another actor is a later explicit helper that gives it a new identity (new uid key and serial), never a silent detach. Disabling an actor is a flag plus a per-actor state stream, deferred until its first user (pooling). Editor undo of a delete serializes the actor and relinks it by guid on restore (ruling 46). `VolatileActor` is only for actors that were never homed (ruling 54). Moving between levels or universes goes through a re-parent or travel capability; things that must outlive a level live in the session, universe, universe context or a persistent level. Domain lifetime belongs to the registry, not to the level (supersedes the teardown order in ruling 51): the registry frees a domain when its last live entry leaves and keeps one empty spare domain against churn; a level keeps only a placement hint and its destructor does not touch domains. Teardown stays strict: a domain or registry released with live actors is a bug, reported, asserted on in debug builds, then the actors are force-destroyed. Serial and slot rules of ruling 52 are unchanged. Built on `refactor/acs-identity-core` (W02.20.1 to .3).

### 1.2 Known tension: hierarchical cells

#120, "Left for later": "cross-cell authority and handover (S57), hierarchical cells (large and small), cell-level LOD of actors." Q40.1 (later): "fixed leaf cells [...] under a quadtree used for streaming priority and server interest, with persistence and ownership at the leaf only."

This design follows Q40.1. The line is drawn as follows; owner call 3 confirms it, because the in-leaf groups below are sub-leaf units of IO, activation and visibility:

- The **quadtree is an index**: its inner nodes hold aggregates computed from leaves (section 2.3). No inner node has a package, an actor, an owner or a state of its own.
- **Persistence and ownership exist only at the leaf** (per layer, section 3). A leaf's size is the one world constant.
- The **in-leaf groups** of section 2.4 are chunks of the leaf's single package and activation slices. They own nothing, are never saved apart from their leaf, and are not addressable from outside the leaf. They are not "small cells".
- Variable-size or nested persistent cells, and cell-level LOD actors, stay out (#120 left for later).

### 1.3 Covered now / left for later (#120)

Covered now: cell grid, archetype regions per cell, streaming with priorities, activation barrier, persistence, level as cell set, editor view. Left for later: S57 authority and handover, hierarchical cells, cell-level LOD of actors. #120 also says: "Cell size is decided with the terrain and navmesh tile sizes" (section 13).

## 2. Cell grid

### 2.1 Coordinates (Proposal)

Axes follow #89: "X right, Y up, Z forward". The grid is over X and Z; Y is height and belongs to layers (section 3).

All world partition types live in `hg::engine::world` (bundle `Engine.Level`), and the task-graph key is `world::CellResidency` (my call). `core::Level` and `core::Universe` stay in `core`.

```cpp
enum class LayerId : u8 {};
inline constexpr LayerId surfaceLayer { 0u };

struct CellCoord { s32 x; s32 z; };                 // leaf column
struct CellKey { CellCoord coord; LayerId layer; }; // the unit of package, ownership and state

[[nodiscard]] CellCoord cellOf(ref<const dvec3> position_, f64 leafSize_) noexcept; // nearbyint, centred cells
[[nodiscard]] dvec3 cellOrigin(CellCoord coord_, f64 leafSize_) noexcept;            // cell centre, Y = 0
```

- Positions are double. The grid takes `dvec3` (exists in `Engine.Common`) until W07.1's `WorldPosition` lands; then the signatures switch type (section 9). Cells are centred (owner ruling 2026-12-17, one convention with the [large-world design](../render-graph-gpu-driven/large-world-design.md) 4.4): leaf `k` is centred on `k * leafSize`, `cellOf` is `nearbyint(p / leafSize)` (ties to even, never `std::round`), and `cellOrigin` returns the cell centre (the name stays; 2.1, 9 and 3.3 use it). `-0.5 m` is leaf `0`, so objects spawned at the origin do not flip leaves on tiny negative values. Cells stored for CPU bounds and each view's reference cell are sticky (they re-split only past half a leaf plus `cellMargin`, large-world 4.4); ownership keeps `ownershipMargin` (6.1).
- `s32` at 256 m covers about ±5.5e8 km; no wider type is needed.
- "Leaf" means the 2D column; "cell" means one leaf and one layer, `CellKey`. A leaf with only a surface layer has one cell.

### 2.2 Leaf size: one constant per world (Proposal, owner call 1)

- `leafSize` is a setting of the world (stored in the world manifest, section 7.2), default **256 m** (Q40.1). Code never hard-codes 256; tests run with 64 m and 256 m.
- `leafSize == worldCellSize` of the [large-world design](../render-graph-gpu-driven/large-world-design.md) (W07.1 option E, owner call 13): one value per world, one source, a power of two, default 256 m. The GPU receives it per world; a product by a power of two stays exact whatever the value. The 64 m test applies to both.
- Changing it after content exists is a re-partition: every actor is re-bucketed and every cell package rewritten. That is an editor tool, not a runtime switch. W40.2 builds only the setting and the fixed-at-creation rule.
- What decides the final size (Q40.1: "forest and cave interiors decide the final size") is measured in W40.2 on two synthetic scenes, a dense forest with tree villages and a cave hall (section 14.3): actors and bytes per leaf, groups per leaf, activation time per group at p50/p99/max, IO requests per leaf, and resident bytes at the load radius. The constraint from section 13 (terrain and navmesh tiles divide the leaf) stays.

### 2.3 The quadtree index (Proposal)

The quadtree is implicit in the integer coordinates: node `(level, x >> level, z >> level)`, level 0 = leaf (parent = index >> 1). It works on integer cell indices; with centred cells the node bounds in metres gain a `-leafSize/2` term. Engine-internal. It is sparse: only nodes with content exist.

```cpp
struct CellAggregate {
    u32 cellCount;          // non-empty cells below (all layers)
    u64 packageBytes;       // sum of cell package sizes
    u32 actorCount;
    u32 residentCount;      // cells in LoadedInactive or later
    u64 layerMask;          // bit per LayerId present below (LayerId < 64, owner call 10)
    f32 yMin; f32 yMax;     // content height range below
};

class CellIndex {
public:
    [[nodiscard]] Opt<ref<const CellAggregate>> node(u8 level_, CellCoord coord_) const noexcept;
    void forEachInRadius(ref<const dvec3> centre_, f64 radius_, FnRef<void(CellKey, f64 distance_)> fn_) const;
    void forEachInBox(CellCoord anchor_, fvec3 min_, fvec3 max_, FnRef<void(CellKey)> fn_) const;  // S56 seam, box relative to anchor
private:
    Vector<DenseMap<CellCoord, CellAggregate>> _levels;   // one map per level, built from the manifest
};
```

- Built at world open from the manifest (section 7.2), which lists every non-empty cell. Updated on editor save and on residency changes (`residentCount` only).
- Queries: the residency pass (section 4.3) walks from the top, skips nodes whose box is outside every source's load radius and nodes absent from the map, and reaches leaves; S56 interest (section 13) uses the same walk with its own shapes. Nothing else queries it.
- Wide empty regions cost nothing: an empty leaf has no package ("Empty leaves hold no package", Q40.1), no manifest row and no node; an empty 1 km² block is one absent key at level 2.

### 2.4 The density split inside a leaf

Q40.1 asks for the split between "extreme actor and asset density and wide open, loosely populated regions" and points at a VSBVH.

**Verified**: nothing about VSBVH. The terrain research page records: "**VSBVH**: no paper or system with this name was found (searched variable/voxel sparse BVH). Closest: Stich et al., Spatial Splits in BVHs (HPG 2009, SBVH, abstract only via search) for non-uniform primitive sizes, which is a ray-tracing structure rather than a world-partition one. Ask the owner for the intended reference". The storage-streaming page has no evidence on cell size against density. What follows is this document's proposal, taking the owner's pointer as the direction (a bounding hierarchy that adapts to where content is, and has no nodes where it is not). Owner call 3.

**Proposal: activation groups.** A cell's actors are split at save time into groups, each a separate archive in the cell package and the unit of hydration and activation.

- A cell within `groupMaxActors` and `groupMaxBytes` is one group. Most open-land cells are one small group.
- Otherwise the actor set is split recursively at the median of the longest axis of its bounds (X, Z or Y, so a village stacked in a tree splits vertically), until every group is within both bounds. The result is a binary bounding hierarchy over groups, stored in the cell header: per node an AABB and two children, per leaf a group id. Empty space produces no nodes.
- An actor goes to the group of its root position; its bounds widen that group's AABB.
- `groupMaxBytes` starts at 256 KiB, the coalesced request size of Q03.9 ("Adjacent wanted chunks coalesce into requests of about 256 KiB"), so one group is about one read. `groupMaxActors` starts as a placeholder and is set in W40.2 so that one group's activation stays within `activationBudget` on the measured per-actor cost (section 4.4).
- At runtime the hierarchy orders groups inside a resident cell by distance to the nearest source, so the part of a dense kingdom near the player activates first.
- Groups are deterministic from positions (same input, same split), so two saves of unchanged content give the same archives. A save re-splits only a group that left its bounds (over a maximum, or below a quarter of it after deletions), which keeps an edit local (section 7).

What this buys: no single huge package read (a dense cell is many 256 KiB archives in one package, read in priority order), no activation spike (activation is per group, spread over steps), and a sparse region is one archive per cell. What it does not do: it does not make inner quadtree nodes own anything (section 1.2).

## 3. Height layers (Q40.2)

### 3.1 Authoring and identity (Proposal, owner call 10)

```cpp
struct LayerDesc {
    LayerId id;
    String name;           // "surface", "caves-upper", "kingdom-hall", "canopy"
    f32 bandMin; f32 bandMax;   // default height band (Y, metres)
};

struct ColumnBand { CellKey cell; f32 bandMin; f32 bandMax; };  // per-cell override, sparse
```

- The world manifest holds one layer table (`LayerDesc`, at most 64 layers per world). `surfaceLayer` (0) always exists.
- A layer's band can be overridden per cell (a cave level runs at different heights under a mountain and under a plain). Bands of different layers may overlap; the overlap is resolved by stickiness (3.3).
- Each non-empty cell (leaf × layer) has its own package. A leaf with surface content and two cave levels has three packages; a leaf with only cave content has no surface package.

### 3.2 Terrain and ocean

Terrain tiles and ocean stay on the 2D grid (Q40.2). They are archives of the **surface cell** (`{coord, surfaceLayer}`), loaded with it, independent of caves below. A cave layer holds no terrain; its walls are its own content. Where a tunnel opens to the surface, the opening is a connection (3.3), not a terrain hole policy; terrain holes are S27's design.

### 3.3 Connections and layer picking (Proposal)

A connection is authored data in the manifest, not in a cell package, so streaming knows it before either cell is loaded:

```cpp
struct LayerConnection {
    CellKey a; CellKey b;           // may be different leaves (a tunnel that dips under a border)
    fvec3 portalMin; fvec3 portalMax;   // relative to cellOrigin(a.coord): float stays exact within a few leaves
};
```

Portal boxes are leaf-relative floats (my call), because `math::Bounding` is float and loses precision at world scale; after W07.2 they may become `WorldPosition` boxes (G-W07). `CellIndex::forEachInBox` takes its box the same way, relative to a given leaf.

Picking, per streaming source (4.2), in the residency pass:

1. **Current layer.** The layer whose band (with overrides) contains the source's Y at its leaf. With several candidates the current layer is kept (sticky); it changes only when the source passes through a connection portal of the current layer, or leaves the current band by `layerMargin` (proposed 4 m).
2. **Same layer around**: every cell of the current layer within the source's radii.
3. **Connected layers**: cells reachable from the source's cell through at most `connectionHops` connections (proposed 2), each within the radius. A cave mouth 100 m away loads the first cave cell behind it; a cave three shafts down does not.
4. **Surface while underground**: when the current layer is not the surface, surface cells load within `surfaceRadiusUnderground` (proposed: one ring of leaves). Owner call 9.
5. Distance for priority (4.3) adds the vertical distance from the source to the cell's band, so a cave 300 m straight down ranks behind a surface leaf 100 m away.

Server sources (interest, section 10) pick the same way; an interest source without a height (a region) selects all layers in its box.

## 4. Cell lifecycle

GPU caches that are anchored in the world (acceleration structures, SDF volumes, radiance caches, shadow pages, probes) load and unload with this lifecycle; see the [world-anchored GPU caches](../render-graph-gpu-driven/large-world-design.md#92-world-anchored-gpu-caches-proposal-2026-12-17) rule in the large-world design.

### 4.1 States

```hg-diagram
stateDiagram-v2
    [*] --> Unloaded
    Unloaded --> Requested: in load radius
    Requested --> Unloaded: out of radius (dropped)
    Requested --> Loading: IO budget free
    Loading --> Unloaded: out of radius (IO cancelled)
    Loading --> LoadedInactive: all groups read and validated
    Loading --> Unloaded: read or validation failed (diagnostic)
    LoadedInactive --> Activating: in active radius
    Activating --> Active: last group published
    Activating --> Deactivating: beyond active radius plus streamMargin
    Active --> Deactivating: beyond active radius plus streamMargin
    Deactivating --> Activating: back in active radius
    Deactivating --> Unloading: last member destroyed at a barrier
    LoadedInactive --> Unloading: beyond load radius plus streamMargin
    Unloading --> Unloaded: buffers freed
```

| State | Holds | Actors exist | Visible to systems |
|---|---|---|---|
| Unloaded | manifest row only | no | no |
| Requested | queue entry with priority | no | no |
| Loading | IO in flight, then validation on a worker | no | no |
| LoadedInactive | validated group bytes in memory | no | no |
| Activating | bytes of unpublished groups; published groups' bytes dropped (4.6) | published groups only | published groups only |
| Active | all groups published | yes | yes |
| Deactivating | destroy requests pending | until their barrier | until their barrier |
| Unloading | buffers being released | no | no |

`Activating` is the brief's list plus one transient state: activation is spread over steps (4.4), so a cell is partly active for a few steps.

Declaration (my call; the plan uses the same):

```cpp
namespace hg::engine::world {
    enum class CellState : u8 { eUnloaded, eRequested, eLoading, eLoadedInactive, eActivating, eActive, eDeactivating, eUnloading };
    enum class CellFlag : u8 { eNone = 0, ePartial = 1, eFailed = 2, ePinned = 4 };   // bit set, kept beside the state
}
```

`CellState` is exactly the diagram. The flags are not states: `ePartial` is the rejected-group flag below, `eFailed` the failed-load flag below, `ePinned` an editor pin (11).

- **Asset dependencies (owner call 15).** No step above requests the assets the cell header references (meshes, physics assets, materials; 7.2) before hydration. Proposed: after validation the stage requests the header's asset references by class (render class skipped on a node without render capability, section 10) and the cell reaches LoadedInactive only when they are resident; an asset that fails to load sets `eFailed` with one diagnostic naming the asset. No new state: the wait is part of Loading.
- **Failed load (owner call 17).** A read or validation failure takes the cell to Unloaded with one diagnostic and sets `eFailed`. A failed cell is not requested again while the process runs unless its package is saved again (the same reset as `ePartial`), so a missing or corrupt package does not cost one IO batch per step.
- **Rejected group (owner call 17).** A group refused by the duplicate check (5.2) or failing hydration is marked `eRejected` and the cell gets the flag `partial`. The streamer goes on with the other groups; the cell reaches Active with `partial` set and a diagnostic naming cell and group. A rejected group is never retried while the process runs unless the cell's package is saved again (a new package version resets the flag). A `partial` cell refuses saving (`save-refused`), like unknown data, because a save would drop the rejected group.
- **Deactivating back to Activating (my call).** The streamer stops issuing destroys; groups whose members are all destroyed are re-read (4.6; the whole package until W03.10) and hydrated again with new uids (ruling 52: uids are never reused), so an `ActorRef` taken before the bounce resolves to None afterwards, as after a reload (5.4).
- **Deactivating ends in Unloading (my call).** Published groups have no bytes left (4.6), so a cell cannot fall back to LoadedInactive; if it is still in the load radius the next residency pass requests it again from Unloaded.

### 4.2 Owners and threads (Proposal)

- **One writer.** Every transition is taken by the `CellStreaming` stage (4.5) on the step graph. No IO callback, worker or editor action changes a cell's state; they post results that the stage consumes. One gameplay path contradicts this for the member sets (6.1): `hg::Universe::destroyActor` -> `Level::destroyActor` -> `World::destroyMember` erases from a cell set at once from tick code. Proposed (owner call 14): a destroy of a cell member from outside the stage is queued (a `SpinMutex`-guarded list in `World`) and executed by `CellStreaming` in its next run (erase, unregister, destroy); the actor stays live until then. Actor-system 4.4 is ruled for physics handlers only, so this is a tick rule the owner decides, not an extension of 4.4.
- **Assets**: the stage requests the header's asset references after validation and waits for them inside Loading (4.1, owner call 15); the asset system does the IO, the stage only consumes completions.
- **IO**: the stage submits a batch per cell to its own `IoQueue` (storage design 2.2: "`submit(Vector<IoRequest>) -> Future<Vector<IoCompletion>>` gives one future per batch. `cancel(u64 mask, u64 value)` cancels every request whose `tag & mask == value`"). `CellKey` is 72 bits and the tag is `u64`, so the tag is `cellIoSubsystem << 48 | residentSlot` (my call): `residentSlot` is a dense `u32` index into the streamer's resident table, `cellIoSubsystem` a 16-bit constant separating cell reads from other users of the queue. Leaving the radius cancels exactly that cell with `cancel(~0uLL, tag)`; all cell reads go with `cancel(0xFFFFuLL << 48, cellIoSubsystem << 48)`. A resident slot is reused only after its cell is Unloaded and its last batch future has resolved. Reads are unbuffered package chunks (Q03.7).
- **Validation and decode**: a scheduler task per completed batch checks the package (serialisation design 6: "Any violation is `package-malformed` [...]. The CRC is then verified"), splits the header and the group archives, and posts the result to a completion list guarded by a `SpinMutex` (fiber-safe). It does not touch the registry ("The registry is not thread-safe", W02.20 constraints).
- **Whole-package reads until W03.10 (my call; buffer bound owner call 13).** The package CRC covers the whole file (`verifyChecksum(blob, header, footer)`, `Engine.Storage.Package/Load.hpp`), so one group's archive cannot be validated on its own. Until W03.10 a cell read reads and validates the whole package, in requests of at most 256 KiB (Q03.9), then splits it; a group re-read (4.6) does the same and keeps only that group's bytes. Reading one group's archive alone needs a per-archive check, which W03.10's stage 2 format is the place for; it is a follow-up at G-W03.10 (section 15), not part of W40.2.
- **Hydration, homing, registration, destroy requests**: inside the stage, under its `acs::Registry` write declaration.
- **Universe lifecycle is core**: the per-universe `CellStreaming` state (the residency table, sources, budgets) is owned by `core::Universe` through `World` (section 8). Scene systems only react through component registration and unregistration; they never drive cell state.

Name: the in-loop part is the universe's `CellStreamer`. It is not a scene system (it is not per scene and holds no scene models), and nothing in this design is a Service ("Service" only for parts detached from the engine loop). Builder's call on the final type name.

### 4.3 Priorities, radii and hysteresis (Proposal)

```cpp
enum class StreamTarget : u8 { eLoaded, eActive };

struct StreamingSource {
    dvec3 position;          // WorldPosition after W07.1
    f64 loadRadius;          // LoadedInactive inside
    f64 activeRadius;        // Active inside, <= loadRadius
    StreamTarget target;     // editor preview may stop at eLoaded
    u8 priorityClass;        // 0 = player viewer, 1 = server interest, 2 = editor, 3 = prefetch
};
```

- Sources: each local viewer (camera of a player or the editor viewport), each server interest region (S56, section 10), each editor pin. The separate load and activation hulls follow verified practice: Horizon's AreaBased strategy has "a loading hull and a separate activation hull"; UE streaming sources carry "target state (Loaded or Activated)" (research page, both traced).
- Priority of a cell = (priorityClass, distance from the nearest source to the cell's X/Z rectangle plus the vertical band distance of 3.3). Lower is sooner. Recomputed in the residency pass each step from the quadtree walk, which costs only for nodes near sources.
- Hysteresis: a cell leaves Active only beyond `activeRadius + streamMargin`, and is unloaded only beyond `loadRadius + streamMargin` (proposed `streamMargin` = half a leaf), and not before `minResidentSteps` (proposed: one second of steps). A source oscillating across a border does not thrash.
- Cancellation: Requested is dropped; Loading cancels its tag and discards partial buffers; Activating finishes the group in progress, then goes to Deactivating for the published groups. A cell never stops in the middle of a group.

### 4.4 Budgets (Proposal; numbers are W40.2 measurements)

| Budget | Bounds | Start value | Source |
|---|---|---|---|
| `cellBytesInFlight` | bytes of cell read requests in flight, counted per request (each at most 256 KiB, Q03.9), never per package: a package larger than the budget is read as a sequence of requests, so a dense cell above the budget still starts | a share of the `IoLimits` 2 MiB budget; start value owner call 20 | storage design 2.3: "`IoLimits` with a 32-request cap and a 2 MiB in-flight byte budget, both settings" |
| requests | count | inside the 32-request cap, never above it | Q03.5 |
| `activationBudget` | time of the stage per step (hydrate + home + register + destroy requests) | 1 ms placeholder, replaced by the measured value | section 14 |
| `groupMaxActors`, `groupMaxBytes` | one group | measured, 256 KiB | 2.4 |
| `maxResidentCells` | cells in LoadedInactive or later | below the process-wide domain limit (5.1); start value owner call 20 | ruling 52 |
| `residentBytesBudget` | validated header and group bytes kept after the split, for LoadedInactive cells and unpublished groups of Activating cells (4.6); proposed (owner call 13): also the transient whole-package buffer of a read (4.2), from its allocation until its validation task splits it, so that buffer is bounded | placeholder until W08.1 (G-W08); a residency class "actor cells" of S03 | topic page (`plan/topics/storage-streaming.md`): "budgets per class (textures, geometry pages, audio, navmesh tiles, actor cells)" |

- The stage takes whole groups while the step's elapsed stage time is below `activationBudget`; the overshoot is at most one group, which `groupMaxActors` bounds.
- Cost of activating N actors: N × (decode + instantiate + register) per actor, plus one publish per group at the barrier. Archetype actors of one class in one group are created by one batch call (`Registry::createActors(class, count, domain)`; actor archetypes design: "Batch spawning N actors of one archetype is the core path"), so per-actor cost is dominated by decode and scene registration. W40.2 measures both per actor on RelWithDebInfo (section 14.3).
- Above the IO budget, Requested cells wait in priority order; above `residentBytesBudget`, the lowest-priority LoadedInactive cells unload first; above `maxResidentCells` or with no free domain (5.1), Requested cells wait.
- Until W03.10 a read takes the whole package (4.2), so the transient buffer is the package size; without owner call 13 it sits outside every budget.

### 4.5 Where the stage sits (Proposal, owner call 11)

```hg-diagram
flowchart LR
    T[ActorTickPrePhysics] --> C[CellStreaming]
    C --> R[ActorReactPrePhysics barrier]
    R --> B[SceneBroadcastPrePhysics]
    B --> P[physics stages]
    IO[IoQueue and validation tasks] -.results.-> C
```

- `CellStreaming` is a new step-graph stage (Critical lane), after `ActorTickPrePhysics` and before `ActorReactPrePhysics`. It reads `core::Timing` and the sources; it writes `acs::Registry`, `scene::Scene` and a new key `world::CellResidency`. A step-graph stage runs on the server loop too ("The headless and server role is the same loop without the frame subgraph", engine loop 5.1) and is never thinned ("nodes of the simulation subgraph are never skipped; the frame subgraph thins first", engine loop 5.1). The task-graph 8.1 table needs this row and key ("New keys [...] each needs its `access_resource` specialisation"); task-graph 8.1 is itself a Proposal, so adding a row is part of that design's acceptance.
- On today's `master` the pipeline has `ActorTickPrePhysics` and no reactor barrier stage in the schedule tables (`ActorPipeline.hpp`: `ActorTickPrePhysics`, `ActorTickPostPhysics`, `ActorPhysicsOverlap`, `ActorPhysicsCollision`, `ActorHousekeeping`). W40.2 registers `CellStreaming` after `ActorTickPrePhysics` and before the scene broadcast; the barrier behaviour of 5.3 is then done inside the stage (gate G-274, section 15).
- **How the stage orders itself (my call).** Order is declared, as other stages do: the stage's `decl()` names `after = { ActorPipeline::ActorTickPrePhysics }` and `before = { ScenePipeline::SceneBroadcastPrePhysics }` (`Engine.Scene.Schedule/ScenePipeline.hpp`). `ActorReactPrePhysics` does not exist on `master` (clice: no symbol); when #274 adds it (G-274), the stage adds `before = { ActorReactPrePhysics }` in the same follow-up commit, and the barrier stage itself stays before `SceneBroadcastPrePhysics`.
- **Bundle (owner call 11).** The stage and its pipeline (`WorldPipeline`, `CellStreamingStage`) live in a new bundle `Engine.Level.Schedule`, not in `Engine.Level`: `Engine.ACS.Schedule` links `Engine.Level` (its `CMakeLists.txt`), so `Engine.Level` cannot import `ActorPipeline` for the `after` list without a cycle. `Engine.Level.Schedule` links `Engine.Level`, `Engine.ACS.Schedule`, `Engine.Scene.Schedule` and `Engine.Scheduler`, the same shape as `Engine.ACS.Schedule` and `Engine.Scene.Schedule` beside their bundles (ARCHITECTURE.md lists the schedule bundles beside their bundles; the line naming `Engine.Level` gains `Engine.Level.Schedule`). Neither of those two imports it, so no cycle is added. The engines mount `WorldPipeline` after the actor pipeline and before the scene pipeline. The new bundle and the `ARCHITECTURE.md` edit are part of owner call 11. Existing coupling it sits beside: `Engine.ACS.Schedule/CMakeLists.txt:11` already carries "`# shortcut: ActorHousekeepingStage.cpp imports Engine.Scene.Schedule (ScenePipeline as stage-ordering anchor) and Engine.Scene.Schedule links ACS.Schedule, drop when pipeline ordering no longer names the other pipelines`"; `Engine.Level.Schedule` names both pipelines the same way and is removed or merged by the same cleanup.

### 4.6 Bytes after activation (my call)

- A group's validated bytes are dropped as soon as the group is published; the cell header (group hierarchy, asset references) stays while the cell is resident.
- `residentBytesBudget` counts only bytes of LoadedInactive cells and of unpublished groups of Activating cells. Active cells cost their actors, not their bytes.
- Re-read path (my call): a group that must hydrate again (Deactivating back to Activating, 4.1) is one IO batch under the cell's tag. Until W03.10 the batch reads the whole package, validates it as in 4.2 and keeps only that group's bytes; after G-W03.10 it reads that group's archive alone. Then the group is hydrated. A cell back from Unloaded reads normally.
- Why: keeping bytes doubles the memory of every active cell for a case (fast return to a cell being deactivated) that one package read covers (one 256 KiB group read after W03.10).

### 4.7 Fast travel and overflight (Proposal, owner calls 22 and 23)

Owner ruling (2026-12-16): fast-travel and overflight scenarios belong in this design. W07.1 settled two things this section relies on and does not change: the GPU stores per instance an int3 cell and a float3 offset and computes the camera-relative position per frame (C1 = E, no render-origin rebase); a jump beyond `teleportDistance` (8 km, tuned by measurement) may cost one accepted hitch frame, and a plain call `prepareTransition(target)` (no callback) hints a teleport (C4). The CPU keeps doubles (section 9).

**Speed classes (estimates).**

| Class | Speed | Example |
|---|---|---|
| walk | about 5 m/s | player on foot |
| vehicle | about 40 m/s | ground vehicle |
| flight | about 150 m/s | flying vehicle |
| fast travel | about 1,000 m/s | fast-travel flight over the world |

Distance-radius streaming (4.3) reacts to where the viewer is. It starts a cell only after the cell enters `loadRadius`. That works while the IO and the stage keep up with the cells that enter per second; at flight speed they do not.

**Cells-per-second budget (estimates; W40.2 measures them).** A viewer moving straight across a disc of `loadRadius` R sees a front of 2R / `leafSize` leaf columns and passes v / `leafSize` rows per second. New cells per second is about (2R / `leafSize`) × (v / `leafSize`). With `leafSize` 256 m and an assumed R of 1,024 m (front of 8 cells):

| Class | Rows per second | New cells per second |
|---|---|---|
| walk | 0.02 | 0.2 |
| vehicle | 0.16 | 1.3 |
| flight | 0.59 | 4.7 |
| fast travel | 3.9 | 31 |

Against 4.4: `cellBytesInFlight` (1 MiB start value, owner call 20) and the 32-request cap bound reads per second by IO latency, and `activationBudget` (1 ms per step placeholder) bounds hydrate per second. At 31 cells per second and one package of roughly 256 KiB to 1 MiB each, the read volume is 8 to 31 MiB/s and the stage must publish a cell every other step. W40.2 measures bytes per cell, read latency and hydrate time per cell; until then these are estimates only. Walk and vehicle fit the budgets as designed; flight is the open case; fast travel does not fit without 4.7 below.

**Prefetch plans (owner ruling 2026-12-17, call 23).** The engine gives tools, not one policy: the game or project picks and tunes the plan that fits each situation. A plan is data, not a callback, so the streaming stage stays a plain step (C4): `prepareTransition(plan)`, where `prepareTransition(target)` is the `Teleport` plan. A plan holds one or more shapes (Proposal):

| Shape | Inputs | Use |
|---|---|---|
| `Teleport` | target position | jump with fade; the engine reports when the arrival cells are resident |
| `Corridor` | origin, direction (e.g. `direction(from, to)`), speed, `lookahead` (seconds; length = `lookahead` × speed), `width`, `turnAngle` | free flight, vehicles |
| `Path` | a spline or polyline with a speed profile (time per point), `width` | cinematics, scripted and controlled overflights |
| `Volumes` | a list of boxes or spheres, each with a time and a priority | anything the built-in shapes miss |

Example: `prepareTransition(Corridor { .direction = direction(from, to), .speed = speed(player), .lookahead = 10s, .width = 512_m, .turnAngle = 20_deg })`, or `Corridor::defaults(direction, speed)` for the start values of section 18. Every shape feeds a `StreamingSource` of `priorityClass` 3 (prefetch, 4.3). Cells it covers go to LoadedInactive only (`target` eLoaded), never Active. `Path` and `Volumes` request cells in time order, so loading runs ahead of the camera along the curve. Cancel rules: a `Corridor` is removed when the direction changes by more than `turnAngle` or the caller does not renew it within `lookahead`; a `Path` or `Volumes` plan is removed when the caller ends it, when its last time has passed, or when the viewer leaves a `Path` by more than `width`. On removal 4.3 cancels the plan's Requested and Loading cells; cells already loaded follow normal hysteresis. Prefetch ranks below the player viewer (class 0), so it never delays the near radius. With no plan, 4.3 applies unchanged.

**Far field: HLOD or impostor representation (owner ruling 2026-12-17, call 23; named "far-field proxy").** When a cell is shown as a proxy is a per-project `FarFieldPolicy` (Proposal): a speed threshold `farFieldSpeed`, an altitude threshold, or never (always hydrate). A cell that the policy selects is shown by a merged proxy (HLOD or impostor) of its actors and is not hydrated. Only cells inside `activeRadius` are fully hydrated and activated. The proxy is a render and bounds-only artifact; it carries no actors, physics or gameplay state, so it has no ownership or border rule (section 6). Its data is a cell-level artifact next to the package (7.1); a cell without a proxy falls back to the fallback below. Generating proxies is not designed here: it stays in section 19 (merged multi-actor proxies) and its own work item, with the existing research trigger "a W40.2 flythrough showing far-cell cost".

**Moving physics region (seam to W34.1).** At speed the Jolt physics region (Q07.2, per-region origins) must follow the viewer or the vehicle, or the actor leaves its region. Regions and their moves are owned by W34.1. This design names only the seam: the streaming source's `position` and `velocity` (from the hint) are readable by the region owner, and a cell becomes Active before the region that contains the vehicle needs its colliders. Region creation, move rules and handover are W34.1.

**When the budget is exceeded (owner ruling 2026-12-17, call 22).** If the prefetch cannot keep up, the stage never drops below 4.3's rules; the viewer outruns the cells. Options, the game developer and the project choose and combine them; the engine chooses none:

1. Speed clamp: the game limits viewer speed to what the measured budget sustains (a gameplay choice, the engine publishes the sustainable speed).
2. Fade or load screen: a fast-travel jump uses `prepareTransition` and a fade; the engine reports when the arrival cells are resident.
3. Lower-detail arrival: the viewer arrives with far-field proxies and the near cells hydrate behind it, nearest first, accepting pop-in.

## 5. Activation barrier, handles and identity

### 5.1 Which domain a cell's actors live in (Proposal, owner call 2)

- Each resident cell keeps a **placement hint**, a `DomainId`, exactly like `core::Level::_domain` today (`Level.hpp:77`, acquired lazily through `Registry::acquireDomain()`). Ruling 55: "a level keeps only a placement hint and its destructor does not touch domains"; ruling 50: "Levels do not own domains." A cell owns no domain either.
- A cell's groups hydrate directly into the hint domain: ruling 51, "Loads create actors in their final domain when it is known." Archetype regions are per archetype per domain (`Registry::Domain::regions`), so a cell with its own hint has its own archetype regions: #120 "archetype regions per cell" falls out of the hint, with no new ACS concept.
- When a cell unloads, its members are destroyed; if no migrant from elsewhere lives in that domain, the registry frees it and keeps one spare (ruling 55), so the next cell reuses it.
- Limit: 12 domain bits, "about 4,096 domains of about 1M actors per process" (ruling 52). The limit is per process, not per `World`: `Location::domainBits = 12u` (`Handle.hpp:28,33-34`), and `acs::acquireDomain` (`HandleTable.cpp:17-25`) scans one process-wide bitset from id 1 (0 is `volatileDomain`), so 4,095 ids are usable and shared by every registry and universe in the process (editor universe plus play-in-editor, level hints, cell hints, domains held alive by migrants, D-2). On exhaustion `acquireDomain` silently returns `volatileDomain` (`HandleTable.cpp:25`) and `Registry::acquireDomain` passes it on; cell actors hydrated there would hand out no references (ruling 54).
- Exhaustion rule (Proposal): the streamer reads a process-wide count of acquired domains (a read-only query beside `acquireDomain`, added in W40.2) and admits a cell to Loading only while a domain is free; otherwise the cell stays Requested and one diagnostic per episode names the count. If `acquireDomain` still returns `volatileDomain` (a race with another universe), the cell does not hydrate, goes back to Requested and raises the same diagnostic. Test: with the free domains used up, a requested cell stays Requested, the diagnostic is raised once, and no actor is created in `volatileDomain`.
- `maxResidentCells` stays below the process-wide limit minus the domains the other universes hold; its start value (3,072 in the plan) is owner call 20. A 768 m radius with three layers is well under 200 cells; a server holding a whole 100 km continent is not one process (S57/S58). The 20 slot bits allow about 1M actors per cell domain, far above the group-split densities.
- Membership is data, not the domain (ruling 50: "The streaming cell an actor is in is data (spatial scene system, ruling 29)"). An actor that moves to another cell stays in its domain (section 6).

### 5.2 Hydrating a group (Proposal)

For each group the stage takes within budget:

1. **Check before instantiation** (serialisation R12: "an identity (actor guid, component guid) appears once per load and is not already live in the registry; checked before instantiation"): every actor guid of the group against the group's own list and `Registry::contains(ActorGuid)`. A duplicate rejects the group with `duplicate-identity`; the cell stays partly active and the diagnostic names the cell and group. What `contains` sees depends on W02.20 part 2 (section 5.6).
2. **Instantiate** in the hint domain: archetype actors per class by batch, pooled actors one by one, then hydrate their records (actor archetypes design: `ArchetypeOps` "`serialize` / `hydrate`", "One indirect call per span, never per actor"). Unknown types mark the cell's unknown data (`markUnknownData`, as `Level.Structured.cpp:69-74` does for levels) and refuse a later save of that cell (Q01.4).
3. **Register** components with the scene systems through the scene registration context (today `Actor::registerComponents`, as `Universe::commitLevel` does).
4. **Publish** at the barrier (5.3).

A failure inside step 2 destroys the group's already created actors before anything is published (ruling 55: destroy, never detach). Today's `loadLevel` stages volatile actors and homes them after the whole load; the cell path instantiates in the final domain instead (ruling 51), with the all-or-nothing rule per group.

### 5.3 The barrier (Decided seam, Proposal placement)

What this relies on (quoted):

- Task-graph 8.1, `ActorReactPrePhysics`: "the barrier of the tick: publish creations, reactor micro-cycles, execute destroys".
- Task-graph 8.2, point 5: "What starts at the barrier is only membership: the new actor receives ticks and events from the next phase on"; Confirmed paragraph: "immediate creation gives the final handle, a resolvable ref and full configuration at once".
- Actor-system 4.4, decided for physics event handlers: "Creation is immediate, destroy waits for the barrier of the phase". That ruling is written for handlers ("This fixes nothing for ticks yet, but it sets the shape a tick rule has to fit"); cells use the same shape, they do not extend the ruling.
- Reactor design 4.7, barrier table step 3: "Execute destroys: every scene system drops its entry and detaches the model, then the component is freed".

How cells use it:

- **Atomic group (my call)**: a group is created, registered and (before G-274) published inside one run of `CellStreaming`, a serial stage that declares write on `acs::Registry`, so no tick and no `forEachRegion` walk runs beside it and no partial group is ever visible. After G-274 the group is created and registered in one run and published at the next barrier; no user code runs between the two.
- **Activation**: created in `CellStreaming` (create now), published at the following `ActorReactPrePhysics` (step 1). No user tick of the phase that created them sees them, because `CellStreaming` runs after `ActorTickPrePhysics`. They tick from the next phase on and are simulated by physics in the same step, since the barrier is before physics.
- **Deactivation**: `CellStreaming` requests destroy for each member of a deactivating cell within budget; the barrier executes them (step 3), scene systems drop their entries first. Task-graph 8.2 point 6: "The set of live actors is frozen while user code of one phase runs".
- **Render** sees the change one frame later through the patch queue ("drains the patches of all steps since the last frame", 8.1 `RenderTick`); correctness does not depend on render.
- **Order guarantees**: all actors of one group publish at one barrier; groups of one cell publish in hierarchy order (nearest first); nothing is promised across cells. A reference across groups or cells is a guid reference (5.4) and resolves to None until its target is published.
- **Cross-group references inside a cell (owner call 4).** Groups are cut at save time by position (2.4), so authors do not choose which references cross a group. An ordinary `ActorRef` field in group 1 that points into group 2 resolves to None when group 1 hydrates, and ruling 46's single resolve "after the load" would leave it None for good. Proposed: the cell keeps the unresolved guid references of its published groups and resolves them once more through the guid table (part 1: the scan of 5.4) when its last group publishes, reading serialisation L5's "after the load" as "after the cell's last group"; until then such a field is None for user code. References into other cells are not re-resolved (`PersistentActorRef`, 5.4).

### 5.4 `ActorRef` into an unloaded cell

On `master` an `ActorRef` holds an `acs::Handle` = {uid, location} (`ActorRef.hpp`, `Handle.hpp`: "12 bit domain | 20 bit slot", `Uid` 64 bit). After unload:

- The slot is free or holds another uid. Resolve compares the uid, misses, finds no move-map entry (part 2) and returns **None**. On part 1 (no move map) the uid compare alone already gives None. #120 and W40.2: "resolves to `None` while unloaded" holds with no new code.
- After reload the hydrated actor is a new instance with a **new uid** ("never reused", ruling 52), possibly in the same slot. The old `ActorRef` stays None; it can never alias the new occupant. This is what "generation bump tested" becomes under ruling 52, which "Supersedes [...] the generation in `acs::Handle`": W40.2 tests that the old ref resolves to None after reload and that the reloaded actor has a different uid.
- **Slot reuse is not asserted (my call).** On `master` a released slot goes onto the handle table's free list (`HandleTable::release`, LIFO in `acquire`), and the registry keeps one empty domain as spare (`Registry::freeIfEmpty`, `acquireDomain`), so a lone actor in a lone cell often lands in its old slot. Nothing guarantees it: another empty domain may already be the spare (the cell's domain is then released and a reload gets a fresh table), and any allocation in between takes the slot. The rulings guarantee only the uid; the test asserts what they guarantee.
- **Conflict note (reading of #120)**: #120's Done when reads "the handle resolves to `None` while unloaded and to the hydrated actor afterwards (generation bump tested)". It predates rulings 46 and 52. Under ruling 52 a handle cannot resolve to a new instance, and under ruling 46 the stable identity across load is the guid. This design satisfies "to the hydrated actor afterwards" with a guid-keyed reference, not with `ActorRef`. Owner call 5.

```cpp
template <typename Type_ = Actor>
struct PersistentActorRef {                       // name Builder's call
    ActorGuid guid;
    mutable Opt<ActorRef<Type_>> cached;
    [[nodiscard]] Opt<ref<Type_>> get() const noexcept;   // cached ref, else guid table, else None
};
```

`PersistentActorRef` is a new public reference type (owner call 19). `get` tries the cached `ActorRef`; on None it looks up the guid table (part 2 Task 4: "`DenseMap<ActorGuid, Handle> _guids` for actors in a non-volatile domain") and caches the new ref. On part 1 (before G-P2) `get` falls back to a scan in `World` (O(resident actors)), marked `shortcut: O(n) guid scan, replace by the guid table when part 2 lands`. Proposed scope of that scan (owner call 19): the members of resident cells and the level-persistent sets (6.2) of the universe's loaded levels, so a `PersistentActorRef` to a level-persistent actor resolves again once its cached ref is stale. If the owner reads #120 as this design does (owner call 5), the #120 item closes in W40.2 on part 1 and only gets faster at G-P2; another reading of call 5 reopens it. It is what saved cross-cell references hydrate into (ruling 46: "unresolved gives an empty ref and a warning"; for a cross-cell field the warning is dropped, an unresolved target in an unloaded cell is the normal case). Cost: one hash lookup per miss.

### 5.5 Volatile actors in a cell

- An actor spawned at runtime without a home is volatile, has no cell and hands out no refs (ruling 54). Spawning into the world homes it into the cell of its spawn position (`SpawnActor` takes a level today, actor archetypes design: "`SpawnActor` and batch spawn take a level (default: root level)"; that passage is marked **Proposal** in the archetypes design; with cells the default target proposed here is the cell of the root position when that cell is Active, else the level-persistent set, 8.2). This changes the archetypes design's Proposal and the game API, and with owner call 7 such runtime-spawned actors vanish when their cell unloads: owner call 18.
- A cell never holds volatile actors: hydration instantiates in the hint domain (5.2), and a volatile actor is never a member.
- A cell's runtime spawns are lost on unload in W40.2 (owner call 7).

### 5.6 Cross-cell links and handle table effects

- Saved cross-cell references are guids (ruling 46). In-process references are `PersistentActorRef` (5.4) where they must survive unload, `ActorRef` otherwise.
- Network links translate (ruling 53): a cell unload on the server ends the link ids of its actors through the link's release protocol; that is S56's work, named only.
- Unload effect on the table: members destroyed (slots freed at once, ruling 52), their move-map entries erased (part 2: "an entry is removed when the instance is destroyed"), guid entries erased (part 2 Task 4 `unindexGuid`), the domain freed when empty (ruling 55). Archetype regions of that domain go with it, "so unloading a level frees whole chunks and its handle pages" (actor archetypes design 8) now holds per cell domain.
- `Epoch::bump()` happens only if a relocation runs, as today; cell unload does not move anything.

## 6. Ownership and border crossing

### 6.1 Rule at the leaf (Proposal, owner call 6)

- A cell owns an actor when the actor's **attachment root** position lies in the cell's leaf (X/Z) and its layer is the root's current layer (3.3 stickiness). Children follow their root. This matches the direction recorded for S57: "authority follows the root of an attachment tree; a handover moves the whole tree" (engine loop 5.2f).
- **Who owns a cell actor (my call)**: `World` holds, per resident cell, `DenseSet<owner_ptr<Actor>> members`, the same shape as `core::Level::_actors` today; the registry's region or pool holds the storage as it does now. A border crossing moves the `owner_ptr` from one cell's set to the other; the domain and handle do not change. The reverse `DenseMap<Uid, CellKey>` gives an actor's cell. Both change only in `CellStreaming` and in editor actions run outside the step; a gameplay destroy from tick code is queued for the stage (4.2, owner call 14).
- **Destroy path (ruling 55)**: the public `hg::Universe::destroyActor` (`Heliogrim/Universe/Universe.cpp:68`) forwards to `actor->getLevel()->destroyActor` as today; `Level::destroyActor` looks the actor up in `World`: a cell member is erased from its cell set, its components are unregistered, and it is destroyed with `VolatileActor<>::destroy` exactly as `Level::destroyActor` does for the persistent set (`Level.cpp:122-137`). Deactivation uses the same call per member. Called from tick code this erases from a cell set outside the stage, against the one-writer rule of 4.2; proposed: the call queues the destroy and `CellStreaming` executes it in its next run (owner call 14).
- Final home of membership data is the spatial scene system (ruling 50: "The streaming cell an actor is in is data"). When `scene::SpatialSceneSystem` exists, the `Uid -> CellKey` map moves there; ownership (`owner_ptr`) stays in `World` (gate G-spatial).
- Ownership changes in `CellStreaming` when the root has left its owner leaf by `ownershipMargin` (proposed 8 m) and the target cell is **Active**. The handle and domain do not change (ruling 50). The editor marks both cells dirty when it moves an actor across a border (section 7.4); a target cell that is not resident is loaded and pinned first (7.3).
- Target not Active: the actor stays a member of its old cell. If the old cell deactivates, the actor is destroyed with it. Gameplay that must keep an actor alive outside streamed cells puts it into the level-persistent set (6.2).

### 6.2 Actors in no cell

Ruling 55: "things that must outlive a level live in the session, universe, universe context or a persistent level." Players, game mode, managers and anything without spatial meaning live in a **level-persistent set**: the actors a `Level` holds directly today (`_actors`), saved in the level's own package, resident while the level is loaded. The root-like level (`isRootLike()`) is the always-loaded persistent level of a universe and holds no cells.

### 6.3 What S57 will need (named only)

The membership map's change event (actor, old cell, new cell), the attachment root rule, cells in the receiving node Active before the sending node releases (W57.0 measures "the duplicate window"), and link-id migration (ruling 53). Nothing here implements handover.

## 7. Persistence

### 7.1 A cell is a package (requirement on S41)

W41.1 (packages design) is not started. Requirements this design puts on it, stated as requirements only:

- R-S41.1: a cell is one package, addressable from the world manifest by (world, `CellKey`).
- R-S41.2: a package holds named archives addressable by a stable id (cell header, one per group, terrain and navmesh archives of section 13).
- R-S41.3: an edit is a delta on archives: add, drop, replace, applied as one all-or-nothing commit.
- R-S41.4: the world manifest (7.2) is itself versioned content.
- R-S41.5: archives carry a class tag (actors, render assets, physics, navigation) so a server skips render-only archives (section 10).
- Cell package content (owner ruling 2026-12-17): cell packages keep absolute `f64` positions (large-world design section 11). The split into cell and offset happens at hydrate, after the fold: 5 vector ops per 4 doubles, negligible next to IO. Relocatable or duplicable cells would be their own feature (named only).
- R-S41.6: a package can be removed (unregistered and its file deleted) as a crash-safe step after the manifest commit that drops its row (7.3 step 3). On `master` both removal overloads that would serve it are declared without a definition: `removeStorage(mref<ArchiveUrl>)` (`StorageSystem.hpp:99`) and `removeStorage(mref<PackageUrl>)` (`StorageSystem.hpp:105`).

### 7.2 What W40.2 builds on today's package code (Proposal)

Checked on `master`:

- `ReadWritePackageLinker` (`Engine.Resource.Package/Linker`) holds archives by `ArchiveGuid`: `add(PackageArchiveHeader)`, `drop(ArchiveGuid)`, `get(ArchiveGuid)`, `contains(Guid)`.
- `ArchiveDelta` = `Variant<ArchiveDeltaAdd, ArchiveDeltaDrop, ArchiveDeltaReplace>` with `{where, byteCount, data}`; its one reference is `ReadWriteLinkedArchive::changes` (`Vector<ArchiveDelta>`). Package tests cover add and drop (`PackageLinker_ArchiveDeltaAdd`, `PackageLinker_ArchiveDeltaDrop`).
- #73 ("Ordered Merge-Stream Processor for Archive Deltas", open) asks for one streaming merge of "all available archive delta variations (add, replace, drop) with less complexity than the current solution". It is a rewrite of the processor, not a format. The serialisation design has no delta passage (checked: no `#73`, "delta" or "merge stream").
- The commit is crash-safe: storage design 3.1, "a commit is all-or-nothing for every package kind"; stage 1 (W03.9, merged) copies and replaces the whole file; stage 2 (W03.10, not started) appends and flips, "a commit writes the changed archive, the index and a header slot".

The minimum W40.2 builds:

- **Cell package v0**: archive `header` (group hierarchy, group ids, per-group actor count and bytes, unknown-data flag, asset references by class) and one archive per group (structured records of its actors, serialisation revision 3). Terrain and navmesh archives are added by S27 and S37 later.
- **World manifest v0 (owner call 16: one per universe, not one per level)**: an archive in the package of the root-like level: `leafSize`, layer table, band overrides, connections, and one row per non-empty cell (`CellKey`, owning `LevelGuid`, package locator, bytes, actor count, yMin/yMax). `Level::_cells` is not stored in the level's package; it is the set of manifest rows with that level's guid, rebuilt at world open. A level's own package holds only its persistent set (6.2). Why: layers, connections and the leaf size are world-wide, and connections cross level borders.
- **Delta before S41**: a cell save is a set of archive-level deltas on that one cell package, one `ArchiveDeltaReplace` (or `Add`/`Drop`) per dirty group plus the header, committed through the existing package mutation path and its crash-safe replace. No other package is opened for writing. The manifest row is updated in the same save as a second commit (7.3).
- Until W03.10 the bytes written are the whole cell package (stage 1 rewrites the file). "Only the cell's package delta is written" is therefore tested at archive level in W40.2: other packages untouched, inside the cell only the dirty archives changed. The O(change) byte count is a W03.10 test. Owner call 8.

### 7.3 When one actor in one cell changes

1. The editor action marks `{cell, group}` dirty (actor moved inside its group bounds: one group; across a group: two groups; across a leaf border: both cells, 6.1). A move across a border into a cell that is not resident first requests and pins the target cell (an editor pin, 4.3) and waits until it is Active; only then does it move the actor and mark both cells dirty, so the save never writes a target cell whose other actors were not loaded. A target cell with no manifest row is created empty and pinned.
2. Save: for each dirty cell, `checkSaveAllowed` on the cell (refused with `save-refused` if the cell carries unknown data, as levels do today); serialise the dirty groups (re-split only a group out of bounds, 2.4); header; one commit on that package.
3. Manifest: if the cell's row changed (bytes, counts, a new or now-empty cell), one commit on the world package. A cell emptied by the edit loses its manifest row in that commit; its package is removed only after it, so a crash in between leaves an orphan file, never a manifest row pointing at nothing.
   - **No package removal on `master` (my call).** No storage call removes a package today: `StorageSystem::removeStorage(mref<PackageUrl>)` is declared (`StorageSystem.hpp:105`) but has no definition, and `removeStorage(mref<FileUrl>)` (`StorageSystem.cpp:47`) only unregisters and retires a file storage, asserts that no package or archive storage stacks on it ("missing functionality to handle stacked storages"), and deletes no file. Removal is therefore R-S41.6. W40.2's minimum: the manifest commit drops the row, the package file stays on disk as an orphan, and nothing reads it (no row, no request). Deleting orphans is a cleanup step left for later (section 19).
4. Crash between two cells' commits (an actor moved from A to B): B committed, A not, so both packages hold the actor's guid. The next load rejects the later group with `duplicate-identity` (5.2), if the registry check sees the first copy. See D-3 (section 16).

### 7.4 Editor save path

`Editor.Scene.Actions/SaveLevel.cpp` (`save_level_in_asset`) and `Editor.Boot/Boot/UniverseInit.cpp:234-290` today write the whole level through `StructuredArchive` and the storage system. W40.2 adds a cell save beside it: the level save iterates its dirty cells (7.3) and its level-persistent set. The editor pins every dirty cell (it is not deactivated before save or discard), and pins and loads a non-resident target cell before an editor move marks it dirty (7.3 step 1).

## 8. `Level` as a named cell set (Q40.3)

### 8.1 Today (clice, `master`)

- `hg::engine::core::Level` (`Engine.Level`): `_guid`, `_bounding`, `_universe`, `_unknownData`, `_domain` (placement hint), `DenseSet<owner_ptr<Actor>> _actors`; `addActor`, `destroyActor`, `getActors`, `isRootLike` (by bounding), `make_root_like_level`, `checkSaveAllowed`, `loadLevel(Archive, url, sink, into)`. 116 references (Engine.Core 17, Editor.Scene.Actions 12, Editor.Boot 11, Heliogrim.Test 11, Engine.ACS 9, Editor.UI.Panel 7, others).
- `core::Universe` owns `DenseSet<Arci<Level>>` and a root level; `commitLevel`/`uncommitLevel` register and unregister components.
- `hg::Level` (public, `Heliogrim/Universe/Level.hpp`) wraps `Arci<core::Level>`; `CreateLevel`, `GetLevels`, `GetLevelsAt` work; `LoadLevel`, `SaveLevel`, `Destroy` are stubs (`todo_panic`). `GetLevelsAt` ignores its universe argument and calls `GetUniverse()` (`Level.cpp:80`).
- `Actor::_level` is `Opt<ref<Level>>` (`Actor.hpp:143`).

### 8.2 Shape (Proposal, owner call 12)

```cpp
namespace hg::engine::world {
    class World {                                   // one per universe, owned by core::Universe
    public:
        [[nodiscard]] f64 leafSize() const noexcept;
        [[nodiscard]] ref<const CellIndex> index() const noexcept;
        [[nodiscard]] CellState state(CellKey key_) const noexcept;
        SourceId addSource(mref<StreamingSource> source_);   // owner call 21
        void updateSource(SourceId id_, ref<const dvec3> position_);
        void removeSource(SourceId id_);
        void pin(CellKey key_); void unpin(CellKey key_);     // editor
    };
}

namespace hg::engine::core {

    class Level : public ArcFromThis<Level> {
    public:
        // kept: guid, assetGuid, isRootLike, getUniverse, unknown-data gate, persistent set
        [[nodiscard]] ref<const DenseSet<CellKey>> cells() const noexcept;   // rebuilt from manifest rows (7.2)
        [[nodiscard]] bool containsCell(CellKey key_) const noexcept;
    private:
        DenseSet<CellKey> _cells;                   // exclusive membership: a cell belongs to one level
        DenseSet<owner_ptr<Actor>> _actors;         // level-persistent set (6.2)
    };
}
```

- Who calls `World::addSource` / `updateSource` (Proposal, owner call 21): the editor viewport adds its source when it shows a universe and updates it from its camera each frame; game code adds one per local player view through a public API `hg::AddStreamingSource(universe, desc) -> SourceId`, `hg::UpdateStreamingSource(universe, id, position)`, `hg::RemoveStreamingSource(universe, id)` beside `CreateLevel` in `Heliogrim/Universe`; S56 adds server interest sources (named only). An owner updates its source before `CellStreaming` runs in the step; a stale position only delays streaming by one step. No source is added automatically.
- A cell belongs to exactly one level (owner call 12), recorded in its manifest row. Moving a cell to another level rewrites that row only. A loaded level adds its cells to streaming; an unloaded level removes them (its cells deactivate and unload).
- `Level` keeps the persistent set and its placement hint for it. Cell actors are not in `_actors`.
- `Actor::_level` stays the level of the actor (persistent set or the level of its cell); the cell is the membership data of 6.1.
- `hg::Level` (public): `CreateLevel`, `GetLevels` unchanged; `GetLevelsAt(universe, position)` returns the level owning the cell at the position (all layers), and uses its universe argument (fixes the bug); `LoadLevel`/`SaveLevel` get their bodies (load the manifest and persistent set, register cells; save dirty cells and the persistent set). `Destroy` destroys the persistent set and drops the cells from streaming.
- `World` lives in `Engine.Level` (no new bundle for it; the `Engine.Core` and `Engine.Level` coupling is already documented as a shortcut in both CMake files). `Universe` owns it. Only the stage and its pipeline go into the new `Engine.Level.Schedule` (4.5).

### 8.3 Migration of existing level data and #80 leftovers

- An existing level loads unchanged: no manifest means a level with only a persistent set, exactly today's behaviour. `loadLevel` keeps its signature for the persistent set.
- An editor action "Partition level" moves spatial actors of the persistent set into cells by root position (6.1) and writes manifest and cell packages; actors without a position or marked global stay. It runs once per level and is undoable by the editor's undo (ruling 55: undo of a delete "serializes the actor and relinks it by guid").
- #80 "Left for later" items this design closes or touches: "a streaming cell replacing `Level` as the handle space" is answered by 5.1 (the cell is a placement hint, not a handle space; ruling 50 made the space a domain). "spatial scene system (span-based scene registration)" is the final home of membership (6.1), not built here. "compaction policy" (ruling 51 move map) is what returns domains kept alive by migrants (section 16, D-2). The open #80 checkboxes (geometry actors migrated, slot-name strings in release) are outside this design.
- The actor archetypes design 8 says "**Space = `core::Level` for now** (**Decided**) [...] A streaming cell may replace `Level` as the space later." Rulings 50 and 55 already moved the space to the domain; this design changes nothing in the archetypes design and needs no amendment from it.

## 9. Coordinates and origin (seam to W07.1)

The [large-world design](../render-graph-gpu-driven/large-world-design.md) (W07.1, in review) fixes the seam:

- **One cell size.** `leafSize == worldCellSize`: one power-of-two value per world, one source (2.2). Code never hard-codes 256; every function takes the size as a parameter.
- **Centred cells.** Cell `k` is centred on `k * leafSize`; `cellOf` is `nearbyint(p / leafSize)` (2.1). The grid and the large-world split agree on every position.
- **CPU positions are doubles.** The grid takes `dvec3` until W07.2 lands `WorldPosition`; then the signatures switch type (gate G-W07, section 15). Named only:

```cpp
[[nodiscard]] dvec3 cellOrigin(CellCoord coord_, f64 leafSize_) noexcept;   // 2.1, the cell centre
[[nodiscard]] CellCoord cellOf(ref<const dvec3> position_, f64 leafSize_) noexcept;
```

- **No origin policy here.** Rendering has no origin (cell plus offset on the GPU). `OriginPolicy` is deferred to W34.1 with moving physics regions; this design does not define one.
- **`prepareTransition(target)`** is W07.2's plain call with a `WorldPosition` target. It is the `Teleport` plan of 4.7; the other plans (`Corridor`, `Path`, `Volumes`) arrive with W40.2. The stage reads the plan as a priority class 3 source.

## 10. Server role (S58)

- The server runs the step graph without the frame subgraph (task-graph 8.1 note 3: "`RenderTick` does not exist"). `CellStreaming` is a step stage, so cells stream and activate the same way.
- Sources on a server are interest regions (one per client's interest, S56) with target `eActive`, plus server-side gameplay sources.
- Render-only parts are skipped at two points:
  1. **Assets**: the cell header lists asset references by class (7.2). A node without the render capability never requests render-class assets (meshes beyond collision, textures, materials). The capability query is W58.1's ("role selection, capability flags"); named only.
  2. **Registration**: render components register into the render scene system; on a server none is mounted, so registration adds nothing. Physics, navigation and gameplay components register as on a client.
- Terrain on the server: the heightfield archive (physics) loads, render tiles do not (S27).
- W40.2 tests this headless without a GPU (14.2); the full server loop is W58.2 (gate G-S58).

## 11. Editor cell view

- Owner package: `Editor.UI.Panel` (it already hosts `Scene/Hierarchy`), a new dockable panel. Shell seams, named only: a dock-tree panel of W43.13 ("dockable panels with tabs and splits and a persisted layout"), routing and focus from W43.6, a viewport overlay layer from the layer stack of W43.5. No UI design beyond this sketch.
- Shows: the grid over X/Z for one selected layer (layer selector), each cell's state by colour, level membership, dirty flag, bytes resident and in flight against `cellBytesInFlight`, groups activated per step and the stage time against `activationBudget`, the streaming sources and their radii. Actions: pin and unpin a cell, save a cell, partition a level (8.3).
- The editor viewport source has target `eActive` by default; an "inspect" mode sets `eLoaded` to look at bytes without activating.

## 12. Observability (seam to W04.1)

W04.1 is in review; names may change on acceptance. What cells emit, by the W04.1 vocabulary:

- A scoped span around the `CellStreaming` stage (coarse) and one per group activated or deactivated (detail). Observability design 5.2: "Spans are scope-bound by construction: no manual begin and end calls exist in the public API."
- Gauges set in the stage: cells per state, resident bytes, bytes in flight, groups activated this step. 5.3: "Counters are sampled, not streamed: at each frame marker".
- Transitions: a detail span per transition named by state pair, if W04.1 has no instant event.
- Cell code never calls `markFrame` (5.4: it "is called by the loop owner").

#120 "residency is visible in the trace" is met by the gauges and spans; the trace viewer step is gated on W04.1 (section 15).

## 13. Consumers

| Consumer | Needs from the grid | Rule |
|---|---|---|
| Terrain tiles (S27; W27.1 "Jolt heightfield per tile, streaming per cell, editor painting through actions") | the surface cell's lifecycle; heightfield created at activation through physics registration (step graph) | terrain tile size = `leafSize / 2^k`, so a tile never spans leaves |
| Navmesh tiles (S37, recastnavigation with the detail-mesh cache patch, which "halves tile builds and leaves the output byte-identical") | per cell (leaf × layer, caves need their own nav), tiles as archives built offline; runtime rebuilds on a worker, swapped in at the barrier, never built inside it | navmesh tile edge divides `leafSize` (256 m = 4 × 64 m). UE chunks its navmesh on World Partition cells (navigation research, traced) |
| Replication interest (S56) | `CellIndex::forEachInBox` and the residency state; "T4 Outside interest [...] Not replicated" (agent-sync 4) | the same index feeds streaming and interest (#120) |
| Authority handover (S57) | membership change events, attachment root rule (6.3) | named only |
| Origin policy (W07.1) | `cellOf`, `cellOrigin` (9) | named only |

"Cell size is decided with the terrain and navmesh tile sizes" (#120): the leaf size is a power-of-two multiple of both tile sizes. 256 m fits 64 m nav tiles and 256 m or 128 m terrain tiles. W27.1 and W37.1 choose tile sizes against this constraint; a tile size that does not divide 256 m reopens Q40.1's size.

## 14. Tests and measurements for W40.2

Numbers come only from RelWithDebInfo or Profiling builds (`cmake-build-relwithdebinfo-visual-studio-clang`), with build type and machine stated. Debug runs are smoke checks; their timings are never quoted.

### 14.1 #120 "Done when"

| #120 item | Test or measurement | Where | Headless | Owner |
|---|---|---|---|---|
| 10 km² grid, camera fly-over, cells load and unload within budget, no frame above the stated time; residency visible in the trace | (a) Generator writes a synthetic world: 13 × 13 leaves of 256 m (3.33 km square, about 11.1 km²), surface plus one cave layer on a quarter of the leaves, mixed density. A scripted source flies a fixed path at 20 m/s and 100 m/s. Asserts: every cell on the path reaches Active before the source is within `activeRadius / 2`; no cell thrashes (no Active → Unloaded → Active within `minResidentSteps`); the stage time per step stays below `activationBudget` plus one group. (b) Same world in the editor on an optimised build: frame times recorded, maximum stated. (c) Trace capture shows the gauges and spans | (a) `Heliogrim.Test` (logic, Debug smoke) and `Performance.Test` (numbers, RelWithDebInfo); (b) editor; (c) trace viewer | (a) yes | (b), (c): editor run; (c) gated on W04.1 |
| `ActorRef` into a cell: `None` while unloaded, hydrated actor afterwards, generation bump tested | Cell with actor X; take `ActorRef` and `PersistentActorRef`; unload: both None; reload: `ActorRef` still None, the new X has a different uid (the slot is not asserted, 5.4); `PersistentActorRef` resolves to the new X, same guid | `Heliogrim.Test` | yes | no |
| Cell edit in the editor, saved: only the cell's package delta written | Two cells A and B saved; edit one actor in A; save. Assert: B's package bytes and the manifest bytes unchanged, A's index differs only in the dirty group and header archives; a storage spy records exactly one package commit. Editor: owner edits and saves, file timestamps checked | `Heliogrim.Test`; archive-level index diff in `Engine.Storage.Package.Test/CommitTest.cpp`, reopen check in `PackageOpenTest.cpp`; editor | yes | editor run |
| Server role: cells activate without a GPU when interest moves | Engine booted without graphics; an interest source moves across the grid; cells reach Active; no render-class asset request is issued (spy on the asset request path) | `Heliogrim.Test` without graphics module | yes | no; the real server loop with W58.2 |

### 14.2 W40.2 chunk "Done when"

| W40.2 item | Covered by |
|---|---|
| "camera fly-over of a 10 km² grid loads and unloads cells within budget" | 14.1 row 1 (a) and (b) |
| "`ActorRef` resolves to `None` while unloaded" | 14.1 row 2 (first half) |
| "a cell edit writes only its delta" | 14.1 row 3, at archive level until W03.10 (7.2, owner call 8) |
| "server role activates cells without a GPU (S58 for the last item)" | 14.1 row 4; the server loop part waits for S58 |

### 14.3 Unit tests and measurements

- Unit: `cellOf` with negative coordinates and on borders; quadtree aggregates after add, remove and residency changes; radius walk returns exactly the cells a brute force returns; layer picking (band, stickiness, portal pass, hops, surface ring); hysteresis and `minResidentSteps`; cancellation in each state (no leaked buffer, `IoQueue` tag cancel); group split deterministic and within bounds; ownership change only into an Active cell; duplicate guid across two cells rejected (gated, D-3).
- Measurements (RelWithDebInfo): per-actor cost of decode, instantiate, register, publish and destroy (sets `groupMaxActors` and `activationBudget`); the dense forest and cave scenes of 2.2 (sets the evidence for the final leaf size); bytes in flight against the `IoLimits` budget during the fly-over.

## 15. Migration order for W40.2

Each step builds the editor and `Heliogrim-AllTests` green and is reviewable alone. Gates name the steps they block.

Gate column (my call): a gate before "soft:" blocks the step (it does not start before the gate is open). A gate after "soft:" does not hold the step: the step runs with a placeholder, a `shortcut:` or a disabled test, and the gate adds a follow-up commit.

| Step | Content | Tests | Gate |
|---|---|---|---|
| 1 | `CellCoord`, `CellKey`, `LayerId`, `cellOf`, `cellOrigin`, `leafSize` setting in `hg::engine::world` | unit | G-W40.1 (call 1); soft: G-W07 |
| 2 | World manifest v0 in memory (with level column) and `CellIndex` with aggregates and walks | unit | G-W40.1 (calls 12, 16) |
| 3 | Layer table, band overrides, connections (leaf-relative portals), layer picking | unit | G-W40.1 (calls 9, 10) |
| 4 | `StreamingSource`, priorities, the state machine with a fake loader, hysteresis, cancellation, rejected-group state | unit | G-W40.1 (calls 17, 20) |
| 5 | `World` in `core::Universe`; `Level::_cells` rebuilt from manifest rows; `World` member sets and the destroy path of 6.1 | universe and level tests | G-W40.1 (calls 14, 21); soft: G-P2r |
| 6 | Cell package v0 and manifest v0 on disk: writer, reader, group split | round trip, determinism | G-W40.1 (calls 3, 16), G-W01.2 |
| 7 | IO path: `IoQueue` batches per cell, resident-slot tags and cancel (bytes counted per request, 4.4), validation task, `SpinMutex` completion list, group re-read (whole-package reads, 4.2), asset requests of the header (4.1) | IO tests with a temp world | G-W40.1 (calls 13, 15, 20), G-W01.2; soft: G-W03.10 |
| 8a | `CellStreaming` stage and `WorldPipeline` in the new bundle `Engine.Level.Schedule` (4.5), mounted by the engines, `ARCHITECTURE.md` line; the stage steps `World` with no package backend | schedule order test | G-W40.1 (call 11); soft: G-274 |
| 8b | Hydrate a group into the hint domain, register and publish in one stage run; duplicate check per group; cross-group re-resolve at the last group (5.3); domain exhaustion keeps the cell Requested (5.1) | activation tests | G-W40.1 (calls 2, 4, 15), G-W01.2; soft: G-P2, G-Q016, G-274 |
| 9 | Deactivation and unload; domains freed through the registry; bytes dropped after publish | unload tests, domain count back to one spare | G-W40.1 (call 14), G-W01.2; soft: G-W08, G-274, G-P2r |
| 10 | `ActorRef` None test; `PersistentActorRef` with the O(n) scan of cell members and level-persistent sets | 14.1 row 2 | G-W40.1 (calls 5, 19), G-W01.2; soft: G-P2 |
| 11 | Membership map, ownership changes, border crossing; editor move pins and loads a non-resident target (7.3) | unit, editor move | G-W40.1 (call 6); soft: G-spatial |
| 12 | Fix `hg::GetLevelsAt` ignoring its universe argument (separate bug, own commit) | a two-universe test | G-W40.1 |
| 13 | `Level` as cell set in the public API: `hg::Level` load, save and destroy bodies, `GetLevelsAt` by cell; streaming-source API (8.2) | level tests, `LoadBoundaryTest` | G-W40.1 (calls 12, 21), G-W01.2; soft: G-P2r |
| 14 | Cell save path, dirty tracking, archive-level delta test; an emptied cell drops its manifest row and leaves an orphan file (7.3) | 14.1 row 3 | G-W40.1 (calls 8, 16, 17), G-W01.2; soft: G-Q016, G-W03.10 |
| 15 | Editor action "Partition level" (8.3) | editor action test | G-W40.1, G-W01.2 |
| 16 | Gauges and spans; fly-over and density measurements on RelWithDebInfo; owner editor run | 14.1 row 1, 14.3 | G-W40.1, G-W01.2, G-W04; soft: G-W08 |
| 17 | Editor cell view panel | editor build | G-W40.1, G-W43 |
| 18 | Server headless test | 14.1 row 4 | G-W40.1, G-W01.2; soft: G-S58 |

Gates (the Gate column above is built from this table):

| Gate | Item and state | Blocks |
|---|---|---|
| G-W40.1 | this design accepted, with the owner-call answers of section 17 | hard: every step; the Gate column names the calls each step depends on most |
| G-P2 | W02.20 part 2 (move map, re-key, guid table): branch `refactor/acs-identity-part2`, parked on Q-016 | soft, blocks no step: steps 8b and 10 run on part 1 (O(n) `contains` and member scan) and switch to the guid table in one follow-up commit; compaction of migrant-held domains (D-2) waits for it |
| G-Q016 | Q-016 (owner, open): duplicate guid against volatile actors (N-1) and the load-test intent | soft, blocks no step: the cross-cell duplicate tests of steps 8b and 14 stay disabled, expected outcome open, until Q-016 is answered (one follow-up commit) |
| G-W01.2 | W01.2 versioned records (in progress, PRs #227-#231) | hard: every step that writes or reads packages (6, 7, 8b, 9, 10, 13 to 16, 18) |
| G-P2r | W02.20 part 2 rebase: steps 5, 9 and 13 edit `Level.cpp` and `Universe.cpp`, which part 2 also changes | soft, blocks no step: they start on part 1; when part 2 merges, the branch is rebased onto it before the next step starts, and a conflict goes to the owner |
| G-W03.4 | W03.4 async storage: on `master` (checked: `IoQueue`, `IoLimits`, `queryAsync` present) | none |
| G-W41 | W41.1 packages design (not started) | nothing in W40.2; a later migration of cell packages to S41's format |
| G-W07 | W07.1/W07.2 `WorldPosition` (in review) | soft, blocks no step: `dvec3` and leaf-relative boxes become `WorldPosition` after W07.2 (one follow-up commit) |
| G-W08 | W08.1 memory design (not started) | soft, blocks no step: `residentBytesBudget` is a placeholder until then; steps 9 and 16 use the placeholder and replace it in one follow-up commit |
| G-W04 | W04.1 observability (in review) | hard: step 16 (gauges, spans, the trace part of the fly-over) |
| G-W43 | W43.13 dock panels, W43.6 routing (W43.13 not built) | hard: step 17 |
| G-S58 | W58.1/W58.2 roles and server loop | soft, blocks no step: step 18's headless test runs before; its server-loop part is W58.2's work, not a step here |
| G-274 | #274 destroy at barrier and the `ActorReactPrePhysics` stage (task-graph 8.1, Proposal) | soft, blocks no step: publish and destroy move from inside `CellStreaming` to the barrier (one follow-up commit after steps 8b and 9) |
| G-spatial | `scene::SpatialSceneSystem` (reactor design 5, not built) | soft, blocks no step: the `Uid -> CellKey` map moves into it after step 11 |
| G-W03.10 | stage 2 append and flip (not started) | soft, blocks no step: steps 7 and 14 run on whole-package reads (4.2); follow-ups are group reads and re-reads of one archive (4.2, 4.6) and the O(change) byte test of 14.2 row 3 |

## 16. Dependencies on W02.20 part 2 / Q-016

Not decided here. Every point where this design depends on them:

- **D-1, guid table** (part 2 Task 4, uncommitted, blocked on Q-016): `PersistentActorRef::get` (5.4; O(n) member scan until then), resolution of saved cross-cell references after load (5.6), `Registry::contains(ActorGuid)` in O(1) for the per-group duplicate check (5.2). On part 1 `contains` scans pools and slots; it works, at a cost per group linear in live actors.
- **D-2, move map** (part 2 Task 1, committed on the part 2 branch, unmerged): not needed for "None while unloaded" (the uid compare suffices on part 1). Needed for compaction, which frees a domain kept alive by actors that migrated to another cell (ruling 51: "A domain is freed once its live entries have moved out"). Until then such a domain lives as long as its migrants; bounded by `maxResidentCells` accounting (the domain counts against the limit).
- **D-3, N-1 / Q-016** (open): the level-load duplicate check at `Level.Structured.cpp:78` (`registry.contains(guid)`) no longer sees volatile actors once the guid table replaces the scan, because "volatile actors have no guid entry" (ruling 54). For cells: (a) a cell group whose guid equals a live volatile actor's guid (spawned, not yet homed) is not rejected at load; (b) the crash case of 7.3 step 4 is caught only because the first copy is homed (guid table) when the second group loads; whether part 2's `indexGuid` duplicate handling ("keep the first", assert) or a load rejection applies is Q-016's answer. The cell loader calls the same check and inherits whatever Q-016 decides.
- **D-4, re-key at bucketing** (part 2 Task 3): records in flight to a member of a deactivating cell are dropped at destroy as today (no move); re-keying matters only once compaction moves cell actors (D-2).
- **D-5, load tests** (part 2 commit `9edc678ec`, "Q-016 provisional"): the cell load tests of steps 8b and 14 copy the expectation of the `LoadBoundary` tests once Q-016 settles it.

## 17. Owner calls

1. **Leaf size as a per-world constant.** What: how 256 m stays changeable. Recommendation: a world setting fixed at creation, default 256 m; changing it is an editor re-partition tool, not runtime. Why: one size per world keeps ownership and persistence at a single leaf (Q40.1) and tests can run other sizes.
2. **One placement-hint domain per resident cell.** What: which domain a cell's actors are created in. Recommendation: one hint per resident cell, freed by the registry when empty; `maxResidentCells` stays below the process-wide limit of 4,095 usable domains, shared by all universes, and a cell waits in Requested when none is free (5.1). Why: gives per-cell archetype regions (#120) and whole-domain release on unload without the cell owning a domain (rulings 50, 55).
3. **Activation groups as the density split (VSBVH pointer).** What: how a dense leaf avoids one huge package and one activation spike. Recommendation: a save-time median-split bounding hierarchy into groups of at most 256 KiB and `groupMaxActors`, each an archive and an activation slice, never a persistent cell. Why: it adapts to content with no cost for empty space; no VSBVH source was found, so please name the reference you meant and this proposal is checked against it.
4. **Group-wise publish.** What: whether a cell activates all at once or per group. Recommendation: per group, nearest first, with guid references resolving None until the target group is published; references between groups of one cell are resolved once more when the cell's last group publishes (5.3), so an `ActorRef` field into a later group is None only until then. Why: an atomic cell brings back the spike the split removes, and the save-time split must not cut authored links for good.
5. **Reading of #120 "resolves to the hydrated actor afterwards (generation bump tested)".** What: ruling 52 removed generations and never reuses uids, so an `ActorRef` cannot follow a reload. Recommendation: `ActorRef` stays None after reload (tested with a new uid; slot reuse is likely but not guaranteed, so not asserted, 5.4); following across reload is a guid-keyed `PersistentActorRef`. Why: it keeps rulings 46 and 52 intact and still meets the test's intent.
6. **Border crossing into a cell that is not Active.** What: ownership when an actor walks into an unloaded or inactive cell. Recommendation: it stays with its old cell and is destroyed with it; actors that must persist go to the level-persistent set. Why: no actor is created in a cell nobody simulates, and no hidden streaming source per NPC.
7. **Runtime state on unload.** What: whether gameplay changes in a cell are saved when it unloads. Recommendation: not in W40.2; runtime changes are lost on unload until a save-game or persistent-world design. Why: runtime deltas need S41 and a save-game owner; W40.2's delta test is the editor save.
8. **"Only its delta" before W03.10.** What: stage 1 rewrites the whole cell file. Recommendation: accept archive-level deltas in one cell package as W40.2's meaning; the O(change) byte test moves to W03.10. Why: the format and crash safety are settled; only the byte count waits for stage 2.
9. **Surface while underground.** What: how much surface stays resident when the viewer is in a cave. Recommendation: one ring of surface leaves around the viewer's column, plus surface cells reached through connections. Why: openings and gameplay above need the near surface; full radius wastes the budget deep below.
10. **Layer table limits.** What: how layers are identified. Recommendation: a per-world table of at most 64 layers (`LayerId` u8, bit mask in the index), named, with a default band and sparse per-cell band overrides. Why: covers surface, several cave levels, kingdom halls and canopy villages with a cheap mask.
11. **`CellStreaming` stage and `world::CellResidency` key.** What: where activation runs. Recommendation: a step-graph Critical stage after `ActorTickPrePhysics` and before `ActorReactPrePhysics`, added to task-graph 8.1, in a new bundle `Engine.Level.Schedule` with its line in `ARCHITECTURE.md` (4.5), beside the existing coupling `shortcut:` at `Engine.ACS.Schedule/CMakeLists.txt:11`. Why: creations publish at the existing barrier, run on the server loop, and are never thinned; `Engine.Level` cannot name `ActorPipeline` without a cycle.
12. **Exclusive cell membership in levels.** What: whether a cell can belong to several levels. Recommendation: exactly one level per cell; a level also keeps its level-persistent set. Why: one owner per package keeps the save path and unload rule simple; ruling 55 asks for a persistent level for things that outlive cells.
13. **Whole-package read buffer.** What: until W03.10 a read holds the whole package in memory before the split (4.2), outside every budget. Recommendation: count it against `residentBytesBudget` from allocation until the split (4.4). Why: one budget bounds it without a new setting.
14. **Gameplay destroy of a cell member.** What: `hg::Universe::destroyActor` -> `Level::destroyActor` -> `World::destroyMember` erases from a cell set from tick code, against the one-writer rule (4.2, 6.1). Recommendation: queue the destroy and let `CellStreaming` execute it in its next run; the actor lives until then. Why: member sets keep one writer without a lock, and actor-system 4.4 is ruled for physics handlers only.
15. **Asset dependencies before hydration.** What: no step requested the meshes and physics assets the cell header references (4.1). Recommendation: request them after validation, by class (render skipped without render capability), and reach LoadedInactive only when they are resident; a failed asset sets `eFailed`. Why: hydration must not run against missing assets, and no new state is needed.
16. **World manifest location.** What: where layers, connections, leaf size and cell rows live (7.2). Recommendation: one manifest per universe, an archive in the root-like level's package. Why: these are world-wide and connections cross level borders.
17. **Failed and partial cells.** What: retry policy (4.1). Recommendation: a failed load or a rejected group is not retried in the process until the cell's package is saved again; a partial cell refuses saving (`save-refused`). Why: a broken package costs one IO batch, not one per step, and a save never drops a rejected group.
18. **`SpawnActor` default target.** What: where a runtime spawn goes (5.5). Recommendation: the cell of the root position when that cell is Active, else the level-persistent set; with owner call 7 such actors vanish when their cell unloads. Why: spatial actors belong to their cell; it changes the archetypes design's Proposal and the game API, so it is the owner's.
19. **`PersistentActorRef` as a public reference type.** What: a guid-keyed reference that follows reloads (5.4). Recommendation: add it, and on part 1 let its fallback scan cover resident cell members and the level-persistent sets of loaded levels. Why: under rulings 46 and 52 it is the only way to follow an actor across a reload (call 5), and level-persistent targets must resolve again too.
20. **Start values `maxResidentCells` and `cellBytesInFlight`.** What: two limits the plan fixed (4.4, 5.1). Recommendation: `maxResidentCells` 3,072 (leaves about 1,000 of the 4,095 process-wide domains to other universes and level hints); `cellBytesInFlight` 1 MiB, counted per request (half of the 2 MiB `IoLimits` budget). Why: both leave room for the other users of the domain ids and of the IO budget.
21. **Streaming-source API and callers.** What: who calls `World::addSource` / `updateSource` (8.2). Recommendation: the editor viewport for its camera, game code through `hg::AddStreamingSource` / `UpdateStreamingSource` / `RemoveStreamingSource`, S56 for interest; no automatic source. Why: the engine does not know which camera or player matters; the owner of a view does.
22. **Behaviour when the viewer outruns the budget (4.7).** What: at flight or fast-travel speed the new cells per second exceed the IO and hydrate budgets (4.4). Recommendation: speed clamp by the game for flight, fade or load screen for fast travel (`prepareTransition` then fade), lower-detail arrival with far-field proxies as the engine default when proxies exist; the engine reports whether the arrival cells are resident. Why: the budgets stay hard (rulings 50, 52), and the choice depends on the game's design, so the engine gives mechanisms and not one policy. **Ruled 2026-12-17: as recommended.** The engine offers all three mechanisms; the game developer and the project decide which apply.
23. **Velocity-aware prefetch and far-field proxy (4.7).** What: whether `prepareTransition` carries direction and speed, and whether a far-field proxy replaces hydration of cells that are only flown over. Recommendation: yes to both: a plain-call hint feeding a `priorityClass` 3 corridor source (loaded, never active), and a proxy per cell with generation left to its own work item. Why: distance radius alone cannot keep up beyond vehicle speed; prefetch is cheap to cancel, and proxies avoid the cost of hydrating cells nobody reaches. **Ruled 2026-12-17: yes to both, as policies.** The engine provides prefetch plans (`Teleport`, `Corridor` with `Corridor::defaults()`, `Path` for splines and cinematics, `Volumes`) and a `FarFieldPolicy`; the game picks or builds the one that fits (4.7).

## 18. Builder's calls

- Names: `CellStreamer` (or another non-Service name), `PersistentActorRef`, `CellIndex`, `World`, the stage identifier string.
- Start values: `layerMargin` (4 m), `connectionHops` (2), `streamMargin` (half a leaf), `minResidentSteps` (one second), `ownershipMargin` (8 m), `Corridor::defaults()` (`lookahead` 10 seconds, `width` one `activeRadius` each side of the heading, so two times, `turnAngle` 20 degrees), the default `FarFieldPolicy` (`farFieldSpeed` 100 m/s), all measured in W40.2 (4.7). (The cell share of the `IoLimits` byte budget and `maxResidentCells` are owner call 20.)
- Where the generator for the synthetic 10 km² world lives (test helper in `Heliogrim.Test`, proposed).
- The spy used to count package commits and asset requests in 14.1.

## 19. Left for later

- Cross-cell authority and handover (S57); hierarchical cells; cell-level LOD of actors (#120).
- Engine-side route prediction (guessing a route without a caller plan; caller plans are in 4.7): research verdict "Revisit" ("No peer-reviewed measurement of predictive cell streaming").
- Merged multi-actor proxies (HLOD) for far cells: research verdict "Revisit", trigger "a W40.2 flythrough showing far-cell cost".
- Runtime and save-game deltas (owner call 7); content-addressed cell packages (S41).
- Re-partition tool for a changed `leafSize` (owner call 1).
- Compaction of migrant-held domains (needs D-2).
- Deleting orphaned cell package files left by emptied cells (7.3 step 3; needs R-S41.6).
- Group reads and re-reads of one archive (4.2, 4.6; needs W03.10).

## References

- Issue [#120](https://github.com/Heliogrim/Heliogrim-Engine/issues/120) (spec), [#80](https://github.com/Heliogrim/Heliogrim-Engine/issues/80) (leftovers), [#73](https://github.com/Heliogrim/Heliogrim-Engine/issues/73) (merge stream), #274 (destroy at barrier).
- Work page: [storage and streaming](work.md) (W40.1, W40.2, Q40.1 to Q40.3, Q03.5, Q03.7, Q03.9).
- Research: [storage-streaming](research.md) (UE World Partition, Horizon Zero Dawn streaming, traced), [terrain](../terrain/research.md) (VSBVH gap), [navigation](../navigation/research.md) (UE partitioned navmesh, traced).
- Settled designs used: [actor archetypes](../actors-and-scene/actor-archetypes-design.md), [storage](storage-design.md) (2.2, 2.3, 3), [serialisation](../serialization-and-reflection/serialization-design.md) revision 3 (R12, section 6, L5), [actor system](../actors-and-scene/actor-system.md) 4.4 and 4.5 (rulings 28, 44 to 55).
- Seams (unaccepted, names only): [large world](../render-graph-gpu-driven/large-world-design.md) (W07.1), [observability](../diagnostics-and-crash/observability-design.md) (W04.1), [uikit shell](../vector-ui-uikit/uikit-design.md) (W43.5, W43.13), [task graph](../concurrency-fibers/task-graph-design.md) 8.1 and 8.2, [reactor](../actors-and-scene/reactor-design.md) 4.7, [engine loop](../engine-loop/engine-loop-exploration.md) 5.1, 5.2f, [agent sync](../networking-mmo/agent-sync-exploration.md) 4, [navigation exploration](../navigation/navigation-exploration.md) 10.7.
- Code (`master` `54e630cc8`): `Engine.Level/Level.{hpp,cpp}`, `Level.Structured.cpp`, `Engine.Core/Universe.cpp`, `Heliogrim/Universe/Level.cpp`, `Engine.ACS/Actor/ActorRef.hpp`, `Engine.ACS/Handle/Handle.hpp`, `Engine.ACS/Registry.hpp`, `Engine.Resource.Package/Linker/ArchiveDelta.hpp`, `ReadWritePackageLinker.hpp`, `Engine.IO.Dispatcher/IoQueue.hpp`, `IoTypes.hpp`, `Engine.ACS.Schedule/ActorPipeline.hpp`.
- W02.20 part 2: plan `2026-12-03-acs-identity-part2.md` (engine repo, untracked), branch `refactor/acs-identity-part2`.
