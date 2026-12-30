# How scene change numbers work

**Status**: <span class="hg-status summary">explanation</span>. Describes the code at commit `0144a043a` (branch `scene-change-marks`, W02.21), not merged when written. Where this page and the code differ, the code wins.

Background: [Scene change stream](scene-change-stream-design.md) (the design) and [How scene changes are recorded](scene-change-options-exploration.md) (why this technique).

**Read this first.** The writing side and the reading call exist. No engine system calls the reading call yet: today only tests and a benchmark call `Registry::forEachChanged`. Where this page says "reader", it means a future system such as physics or render that keeps its own copy of the scene.

## The words

| Word | Meaning |
|------|---------|
| Component | Here always a `HierarchyComponent`: a thing with a transform, placed in a tree inside an actor. |
| Transform / render state | The two **kinds** of change. Transform is the local position, rotation and scale. Render state is anything a component reports with `markRender()` (geometry, light and camera values). |
| Change number | A number that says "when". Not a counter of changes. |
| Clock | `ChangeClock`: one per `Registry`. Holds the current change number. |
| Advance | Raising the clock by one. The number that was current is now **closed**. |
| Reader | Code that wants to know what changed since it last looked. |
| Domain | A group of actors in the registry (each actor handle names its domain). |
| Store | `NumberStore`: the change numbers of one domain. |
| Page | 8 KiB block of the store with 448 places. |
| Group | 32 neighbouring places of a page. |
| Place | The slot of one component: its two numbers, a pointer back to it, and some bits. |
| Run | The neighbouring places of one actor inside one group. |
| Sync point | A moment in the frame when no code writes. |

## The running example

Actor `Cart` has six components. Actor `Crate` has two. Both are in the same domain.

```hg-diagram
flowchart TD
  subgraph Cart
    Root --> Chassis
    Root --> Mast
    Chassis --> WheelL
    Chassis --> WheelR
    Mast --> Lamp
  end
  subgraph Crate
    Box --> Lid
  end
```

## 1. What a change number is

The clock is a 64-bit number. It starts at 1. A write does not raise it. A write **copies** the current number into the written component's place:

- "Chassis transform = 101" means: the last write of the Chassis transform happened while the clock showed 101.
- Each place has two numbers, one for transform and one for render state. A new write overwrites the old number.
- A place stores only the low 32 bits.

### Who raises the clock, and when

Only `ChangeClock::advance()` raises it. Two stages call it, at sync points.

| Stage | What it does with the clock |
|-------|-----------------------------|
| `SceneBroadcastStage`, before physics | advance, drop old teleports, then the scenes get the broadcast |
| `PhysicsReadbackStage` | write moved bodies, advance |
| `SceneBroadcastStage`, after physics | advance, drop old teleports, then broadcast |

So the readback writes under one number and everything written after it gets a higher one.

```hg-diagram
sequenceDiagram
  participant G as Writers
  participant C as Clock
  Note over C: clock = 100
  G->>C: gameplay ticks write, numbers say 100
  C->>C: broadcast before physics advances to 101
  Note over G: physics step, gameplay may not write
  G->>C: readback writes moved bodies, numbers say 101
  C->>C: readback advances to 102
  G->>C: ticks after physics write, numbers say 102
  C->>C: broadcast after physics advances to 103
```

The clock therefore moves up to three times per frame with a physics step. Whether the physics stages are skipped in a frame without a step was not checked.

### What a reader keeps

A reader keeps one 64-bit number, `seen`: the last **closed** number whose writes it has taken. A write is new for it if the stored number is higher than `seen`.

The reader must look after an advance, and then keep the number that advance closed (`advance()` returns it). If it kept the open number, a later write with that same number would be lost. The test model has one exception: physics keeps the open number after its own readback, because it is then the only writer of that number and wants to skip its own writes.

`forEachChanged` does not return or store this number. Keeping it is the reader's job.

### Why a late reader misses nothing

A place always holds the **latest** write. A newer write replaces the number with a higher one, never a lower one.

Example: Chassis is written at 101, 150 and 300. A reader with `seen = 100` that looks at 500 finds 300, and 300 is higher than 100. It learns "Chassis changed" and reads the current transform. It does not learn that there were three writes, or what the older values were.

### Why "newer" still works after the 32-bit wrap

The place holds 32 bits. The clock and `seen` hold 64. `isNewer` compares **ages** (how many numbers ago) and not the numbers:

```text
age of the write  = (low 32 bits of now) - stored     (32-bit arithmetic, wraps)
age of the reader = now - seen                        (64-bit)
newer             = age of the write < age of the reader
```

Example across the wrap, with `now = 2^32 + 5`:

| seen | stored | age of write | age of reader | newer |
|------|--------|--------------|---------------|-------|
| 2^32 - 10 | 3 (written at 2^32 + 3) | 2 | 15 | yes |
| 2^32 + 1 | 0xFFFFFFF0 | 21 | 4 | no |

The age of a write is only correct modulo 2^32. A component that was not written for more than 2^32 advances can look young again. The result is one visit too many, never one too few. A reader that is more than 2^32 behind gets every live place.

### A new component is not "changed"

A component that gets a place without an older number receives `now + 2^31`. Its age is 2^31, so no reader that is less than 2^31 behind sees it as new. **Adding a component records no change.** Writes made before it had a place are not recorded either. A reader has to learn about new components some other way.

The same arithmetic means that a never-written place starts to look new after about 2^31 advances, if its page is scanned. That is again only an extra visit.

## 2. Memory

```hg-diagram
flowchart LR
  R["Registry"] --> D["Domain"]
  D --> S["NumberStore"]
  S -->|"_slabs: blocks of pages"| SL["slab"]
  S -->|"_pages: every page in use"| P["NumberPage 8 KiB"]
  SL --> P
  P --> GR["14 groups"]
  GR --> PL["32 places each"]
  A["Actor"] -->|"_numbers"| S
  C["component Chassis"] -->|"_numbers"| N["numbers of place 1"]
  PL -.- N
  K["components of place 1"] --> C
  P -->|"clock"| CL["ChangeClock"]
```

Pointers, both directions:

| From | Field | To |
|------|-------|----|
| Actor | `_numbers` | the store of its domain |
| Component | `_numbers` | the two numbers of its place (`nullptr` = no place) |
| Page | `components[place]` | the component |
| Page | `clock` | the registry's clock |
| Page | `index` | its position in `_pages` |

### The arrays of one page

| Field | Bytes | Offset | Content |
|-------|-------|--------|---------|
| `clock` | 8 | 0 | pointer to the clock |
| `newest` | 8 | 8 | 64-bit; no number on this page is newer, so a reader can skip the page |
| `live` | 56 | 16 | one 32-bit mask per group; bit set = place taken |
| `shared` | 56 | 72 | bit set = only the actor can tell what changed for this component |
| `last` | 56 | 128 | bit set = this place ends a run |
| `numbers` | 3584 | 192 | 448 times { transform 4 B, render 4 B } |
| `components` | 3584 | 3776 | 448 pointers |
| `parents` | 448 | 7360 | per place: how many places back the parent sits, 0 = none |
| `index` | 4 | 7808 | position in the store |
| padding | 380 | 7812 | |
| **total** | **8192** | | |

One group of numbers is 256 B (four cache lines). A page costs about 18 B per place, plus the 8 B pointer in the component.

Pages are allocated in slabs of 1, 3, 7, 15, 15, ... pages, so that small domains stay small. Each slab costs about one page more for the alignment.

### How a number finds its page

A page is 8192 B and starts at a multiple of 8192. Clear the low 13 bits of the address of a number and you have the page. The place is the distance to `numbers[0]`.

```text
_numbers of Chassis = 0x...A0C8
page                = 0x...A0C8 & ~0x1FFF = 0x...A000
place               = (0x0C8 - 192) / 8   = 1
```

So a component needs one pointer and no index.

### The example on page 0

`Cart` is placed parents first (sorted by depth), then `Crate` behind it.

| place | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|-------|---|---|---|---|---|---|---|---|
| component | Root | Chassis | Mast | WheelL | WheelR | Lamp | Box | Lid |
| depth | 0 | 1 | 1 | 2 | 2 | 2 | 0 | 1 |
| parents | 0 | 1 | 2 | 2 | 3 | 3 | 0 | 1 |
| live | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| last | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
| shared | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

As masks (place 0 is the lowest bit): `live = 0xFF`, `last = 0xA0`, `shared = 0x00`.

WheelR is at place 4 with `parents = 3`, so its parent is at place 1: Chassis.

## 3. Life of a place

### When it is allocated

- **Actor gets its key in the registry** (at creation). `attachNumbers` places all its components at once. Components added inside a constructor are included.
- **Component added later** to a dynamic actor. `Actor::addComponent` calls `NumberStore::append`. Archetype actors reject runtime components.

The `volatileDomain` also gets places, but `forEachChanged` skips that domain.

### How a run is found

`claim(n)` looks for `n` neighbouring free places **inside one group** (first fit). `_firstFree[n-1]` remembers the first page that can still have such a gap, so full pages are not searched again. Within a group the search is a few bit operations on the `live` mask. If no page fits, a new page is taken.

A claim also raises the page's `newest` to the clock, because the place may receive an old number from somewhere else that a reader still has to see.

### Growing

`append` for a new component:

```hg-diagram
flowchart TD
  A["new component"] --> B{"parent with a place in the same actor?"}
  B -- no --> R["place the whole actor again"]
  B -- yes --> S{"parent place shared?"}
  S -- yes --> O["one single shared place"]
  S -- no --> T{"at most 32 components, and the place behind the run free and in the same group?"}
  T -- yes --> E["extend: take that place, move the run end"]
  T -- no --> R
```

"Place the whole actor again" copies all numbers, frees the old places and claims a new run. Numbers move with the components, so no change is lost.

### Removal

Removing a component removes it and everything below it. Their places are freed. Then, for the components that stay:

| Case | What happens |
|------|--------------|
| More than 32 stay, or they are shared | nothing |
| Removed plus staying were more than 32 | the actor is placed again (it now fits in one group) |
| Staying places have no gap | the last one becomes the new run end |
| Staying places have a gap | the actor is placed again, so no other actor can move into the gap |

A removed component has `_numbers = nullptr`. A late write through it records nothing and cannot hit the next owner of the place.

Destroying an actor frees all its places. A freed place keeps its old values, but `live` is cleared, so the scan ignores it. `newest` is not lowered. Pages stay until the domain is released.

### Moving to another domain

`moveActor` puts the actor into the store of the new domain. If the actor's components are exactly one run that is not shared, the run is copied as it is, with its parent distances. Otherwise it is placed again. Numbers move along in both cases.

### Moving in memory (rebind)

Archetype actors can be moved (compaction, or a move to another domain). The places stay; only the pointers must follow. `NumberStore::rebind` sets `components[place]` to the new address and zeroes `_numbers` in the old copy, so that late writes through the old address do nothing.

### More than 32 components, or a parent in another actor

A place is marked **shared** when the scan alone cannot work out what changed:

- **More than 32 components**: the actor cannot fit in one group. It is split into parts of up to 32, all shared.
- **A parent in another actor**: the parent is not in this run. The whole actor is shared.

In a shared run every place is its own run end, so nothing spreads through masks. Section 5 shows what the reader does instead.

### A timeline

| Step | Event | Page 0, places 0 to 15 | Numbers |
|------|-------|------------------------|---------|
| clock 90 | `Cart` created | `CCCCCC..........` | all "unchanged" (`90 + 2^31`) |
| clock 90 | `Crate` created | `CCCCCCBB........` | same |
| clock 101 | Chassis moves, Lamp marks render | unchanged | Chassis.transform = 101, Lamp.render = 101 |
| clock 110 | a `Flag` is added under `Mast` | `......BBCCCCCCC.` | copied; Flag is "unchanged" |

In the last step the place behind Lamp (6) belongs to `Crate`, so `Cart` cannot be extended. It needs 7 neighbouring places. Places 0 to 5 are only six, so it moves to places 8 to 14, and 0 to 5 become free.

The rest of this page uses the state **before** the Flag is added.

## 4. Write

### What a setter does

`setLocalTransform(next)`:

```hg-diagram
flowchart TD
  B{"next equals current value?"}
  B -- yes --> X["return, nothing recorded"]
  B -- no --> C["store the transform"]
  C --> D{"has a place?"}
  D -- no --> Y["done, nothing recorded"]
  D -- yes --> E["page = address of numbers, low 13 bits cleared"]
  E --> F["now = page clock"]
  F --> G["raise page newest to now, atomic"]
  G --> H["atomic store of low 32 bits of now into transform"]
```

For Chassis at clock 101: page 0 `newest` becomes 101, `numbers[1].transform` becomes 101. Nothing is written to the children, the actor or any list.

Other entry points:

| Call | Difference |
|------|------------|
| `setLocalTransforms` | a loop over `setLocalTransform` |
| `setRelativeLocationAndRotator` | computes the local value, then calls the setter |
| `markRender` | no equality check; stores the render number |
| `teleportTo` | no equality check; also enters the teleport list (section 6) |

`setLocalTransform(x)` followed by setting the old value again still counts as changed.

### Cost

One transform comparison, a mask on an address, two relaxed loads, one 4-byte store. The first write to a page under a new number also does one compare-and-swap on `newest`; later writes only read it. No lock and no allocation.

### Threads

Actors of one domain may write in parallel. Different components write different places, and `newest` is atomic. The code does not protect the **transform value** itself: two threads writing the same component is an ordinary data race, and nothing here detects it.

The structural calls (create, add, remove, move) are allowed from any thread, but only one at a time per actor, and no other thread may write that actor meanwhile.

### Who may write when

No runtime check guards the writes; the stage graph does. Every stage declares what it reads and writes, and the graph refuses to build if two stages that touch the same thing, one of them writing, have no order between them.

| Stage | Declares | Effect |
|-------|----------|--------|
| `SceneBroadcastStage`, `PhysicsReadbackStage` | `Registry` written | no other stage that declares `Registry` runs while the number advances |
| `PhysicsTick` | `Registry` read | no stage that writes components runs beside the physics step |

The graph sees stages only. A plain task that writes a component of an actor in a universe is not caught. If it writes at the same moment as an advance, the value can be stored with the closed number, and a reader that already took that number misses it. Such writes belong in a stage. An earlier version also asserted a write phase in development builds; it was removed because it repeated the guarantee of the graph and met writes from plain tasks only by chance.

## 5. Read

`Registry::forEachChanged(seen, callback)` calls the callback once for every component changed after `seen`, parents before children inside an actor. It must run at a sync point, and the callback must not create, move or destroy actors.

```hg-diagram
flowchart TD
  A["each domain except volatile"] --> B["each page"]
  B --> C{"page newest higher than seen?"}
  C -- no --> B
  C -- yes --> D["each group"]
  D --> E{"any live place?"}
  E -- no --> D
  E -- yes --> F["compare 32 places at once: masks for transform and render"]
  F --> G["keep live places only"]
  G --> H["spread transform bits to children in the same run"]
  H --> I["for each set bit, lowest first"]
  I --> J{"shared?"}
  J -- no --> K["callback with component and kinds"]
  J -- yes --> L["first changed component of the actor: walk the whole actor"]
```

The comparison uses SSE2 and handles four places per instruction. It computes the same as `isNewer`.

What is skipped, from cheap to fine: whole pages (`newest`), whole groups (no live place), and places with no bit set. The scan reads `numbers` and masks; it touches a component only for a hit.

### Worked example

The reader has `seen = 100`. During number 101, Chassis was moved and Lamp called `markRender`. A stage advanced the clock to 102. The reader looks: its age is `102 - 100 = 2`, so a write is new if its age is at most 1.

| place | component | transform (age) | render (age) | transform bit | render bit |
|-------|-----------|-----------------|--------------|---------------|------------|
| 0 | Root | unchanged (2^31 + 12) | unchanged | 0 | 0 |
| 1 | Chassis | 101 (1) | unchanged | **1** | 0 |
| 2 | Mast | unchanged | unchanged | 0 | 0 |
| 3 | WheelL | unchanged | unchanged | 0 | 0 |
| 4 | WheelR | unchanged | unchanged | 0 | 0 |
| 5 | Lamp | unchanged | 101 (1) | 0 | **1** |
| 6 | Box | unchanged | unchanged | 0 | 0 |
| 7 | Lid | unchanged | unchanged | 0 | 0 |

The masks are `transform = 0x02` and `render = 0x20`.

**Spreading to children.** A moved parent moves its children, although their local values did not change. The scan takes each changed place that does not end its run, and walks to the run end. A place gets the bit if the place `parents[at]` back has it. Parents sit before children, so one pass is enough.

| at | parents | parent place | parent bit | result |
|----|---------|--------------|------------|--------|
| 2 Mast | 2 | 0 Root | 0 | - |
| 3 WheelL | 2 | 1 Chassis | 1 | set |
| 4 WheelR | 3 | 1 Chassis | 1 | set |
| 5 Lamp | 3 | 2 Mast | 0 | - |

Now `transform = 0x1A`, and `hits = transform | render = 0x3A`. The callback gets:

| order | component | transform | render |
|-------|-----------|-----------|--------|
| 1 | Chassis | yes | no |
| 2 | WheelL | yes | no |
| 3 | WheelR | yes | no |
| 4 | Lamp | no | yes |

Root, Mast, Box and Lid are not touched. Render changes never spread to children. The reader now keeps `seen = 101`. If nothing is written, its next look skips page 0, because `newest = 101` is not higher than 101.

### Shared actors

Suppose a `Rider` actor whose root is attached under `Cart`'s Chassis. All places of `Rider` are shared.

- The scan reports a shared place only if the place's **own** numbers are new.
- For the first such component of an actor, the reader walks the whole actor (`visitChanged`). For each component it checks its own render number, and the transform numbers of itself and **all** parents, including parents in other actors. For a dynamic actor it sorts the hits by depth; an archetype actor already lists parents first.

Limits of this:

- If only `Cart`'s Chassis moves and nothing in `Rider` was written, **`Rider` is not visited**.
- A child in another actor may be reported before its parent.

### A reader should know

- The order "parents first" holds within one actor, not between actors.
- Actors of all scenes are reported. A callback has to recognise its own components before it reads values.
- Removed components are not reported: their places are gone.

## 6. Teleports

A teleport is a move without motion between old and new position, so a reader must not blend across it. The numbers cannot say that, so `TeleportList` holds it separately.

- `teleportTo(next)` stores the value, stamps the transform number like a normal write, and records `{actor uid, component serial, number}`. A second teleport of the same component replaces the entry. Without a place, only the value is stored.
- `teleportedSince(component, seen, now)` answers yes if the component **or any parent** (also in another actor) teleported after `seen`.
- The window is 256 numbers. The broadcast stages drop older entries. A reader more than 256 numbers behind always gets yes.

Example: `Cart.Root.teleportTo(...)` at clock 101. The reader with `seen = 100` asks about WheelL: the walk goes WheelL, Chassis, Root, finds Root's entry with `101 > 100`, answer yes.

`forEachChanged` does not report teleports. The reader asks per component.

## 7. Locks and lock-free parts

| Data | Protection | Why that is safe |
|------|------------|------------------|
| `live`, `shared`, `last` | store lock `_lck` | several actors share one 32-bit mask word |
| `_pages`, `_slabs`, `_spare`, `_firstFree` | `_lck` | store-wide. Slab memory is allocated outside the lock, then checked again |
| `newest` | atomic maximum | many writers of one page |
| `numbers` (setters) | atomic store, relaxed | each component has its own place; equal writes under one number |
| `numbers`, `components`, `parents` (claim, move, free) | none | they belong to the places of one actor, and only one thread changes an actor at a time |
| the scan (`collect`) | none | only at sync points: no writer runs |
| teleport list | own lock; an atomic count lets `teleportedSince` skip the lock when the list is empty | |

The clock and the stored numbers use relaxed memory order. The numbers carry no ordering of their own: that a reader sees the writes comes from the stages running one after another.

The writer and claim protocol also has a TLA+ model, `src/Engine.ACS/Change/NumberStore.tla`. It was not run for this page.

Left open by the code: `collect` reads `_pages` and the masks without the lock, and relies on "sync point" for that. The order of the stages guarantees it (section 4); no call checks it.

## 8. Limits and what it does not do

- No reader in the engine yet.
- Only "changed since", per component and kind. No count, no old value, no list of fields.
- Adding and removing components is not reported.
- A change in a parent in another actor alone does not visit the child.
- Writes without a place, and writes of an equal value through `setLocalTransform`, record nothing.
- The reader keeps its own `seen`; nothing checks it.
- A page is scanned in full once anything on it is new.
- Very old places can cause extra visits (section 1).
- Pages are not given back until the domain is released (marked `shortcut` in the code).
- Teleports are only remembered for 256 numbers.

## 9. Measured: numbers against a change stream

Measured on 2026-12-29 in an optimized build (RelWithDebInfo). The benchmark runs its own models of the techniques, not the engine code described above. **No technique is chosen yet** (see the end of this section).

### What was measured

| Name | What it is |
|------|------------|
| store | Numbers without masks, the technique of this page. |
| masks16 | Numbers of 16 bits, plus masks so that a reader only gets what it wants. |
| history | A change stream: a write adds a record to a list. Records of the same value in one step are folded into one. At most 256 steps are kept, and fewer as soon as the records outnumber the components. So far that limit always came first, see below. |

- **Scene:** 100,000 actors of about 10 actor types.
- **Kinds:** 60 component kinds with real fields. A second set of runs used 16.
- **Readers:** 7. Physics, render, bounds, audio and animation run every step, network every 3rd, navigation every 4th. Each copies the fields it needs.
- **Rate:** the share of components changed per step (1, 5, 30, 70, 100 %), written by 4 writers. **x4** means each changed value is written 4 times.
- **burst:** 1 %, but every 50th step 100 %. **pressure:** 5 % while 4 other threads stream through 64 MB buffers.
- **Repeats:** 7 runs of each case, one process each. Every figure is the median of the 7 runs.
- **Time of a step:** writing, collecting and all readers, added up as if they ran one after the other. In milliseconds.
- **Typical:** the median over the means of 12-step cycles. 12 steps hold every combination of the readers.
- **P99:** 99 % of the single steps were at most this slow.

Two more candidates were measured and are not shown: a second stream variant (folded) and a reader that reads everything (only 2 repeats). Neither decides anything.

### Results with 60 kinds

One write per change:

| rate | store typical | store P99 | masks16 typical | masks16 P99 | history typical | history P99 |
|------|---------------|-----------|-----------------|-------------|-----------------|-------------|
| 1 % | 2.630 | 4.234 | 1.611 | 2.448 | 0.779 | 1.297 |
| 5 % | 7.337 | 11.676 | 4.456 | 6.677 | 2.930 | 4.786 |
| 30 % | 28.382 | 40.380 | 15.451 | 21.536 | 12.189 | 19.152 |
| 70 % | 47.595 | 61.937 | 26.977 | 34.522 | 22.220 | 30.814 |
| 100 % | 54.925 | 69.255 | 32.293 | 40.083 | 28.277 | 36.911 |

Special cases:

| case | store typical | store P99 | masks16 typical | masks16 P99 | history typical | history P99 |
|------|---------------|-----------|-----------------|-------------|-----------------|-------------|
| 1 %, x4 | 2.716 | 4.249 | 1.715 | 2.609 | 0.965 | 1.498 |
| 30 %, x4 | 29.435 | 41.385 | 17.041 | 23.182 | 17.490 | 24.735 |
| 100 %, x4 | 63.996 | 78.622 | 41.092 | 49.500 | 45.904 | 54.969 |
| burst | 2.638 | 58.414 | 1.604 | 33.235 | 0.855 | 31.156 |
| pressure | 43.328 | 66.529 | 21.607 | 33.409 | 13.661 | 27.918 |

The burst steps alone (the 100 % steps, median) took 58.414 (store), 33.235 (masks16) and 31.156 (history).

With 16 kinds, the typical step of these three differs from 60 kinds by at most about 3 %.

### The rule fixed before the measurement

- Only masks16 and history compete.
- The ratio history / masks16 is taken at 1, 5 and 30 %. Their geometric mean counts, for typical and for P99.
- A winner must be at least 10 % faster in both.
- It must not be more than 10 % slower at any of these: 70 %, 100 %, pressure (typical and P99) and burst. For burst the value is the mean of the burst step and the 11 steps after it. This was changed before the measurement, so that a reader that falls behind after a burst is counted.

Result by this rule: history passes.

| ratio history / masks16 | 1 % | 5 % | 30 % | geometric mean |
|-------------------------|-----|-----|------|----------------|
| typical | 0.484 | 0.658 | 0.789 | 0.631 |
| P99 | 0.530 | 0.717 | 0.889 | 0.696 |

At the veto points history was nowhere slower. The closest was P99 at 100 % (0.921). Burst was 0.862.

### What speaks against the stream

- **Writing costs more.** At 30 % the write part took 2.325 ms against 0.948 ms, at 100 % 6.330 ms against 3.315 ms.
- **4 writes per change** make it slower than masks16 at 30 % and 100 % (table above).
- **Memory.** history had 29.2 to 58.8 MiB in use and a peak of 48.0 to 73.3 MiB. masks16 had 5.6 MiB. The figure for the stream can be a few pages too high.
- **Late readers.** Navigation runs every 4th step. Its run took 5.747 ms against 5.052 ms at 30 %, 8.943 against 6.093 at 70 % and 8.761 against 6.242 at 100 %.
- **Full reads.** A reader that is behind the kept steps must read everything. history did this 616 times in a run at 70 % and 100 %, and 28 times in burst. masks16 never did.

- **It does not keep 256 steps.** Old steps are dropped while there are more records than components. That leaves about 100 steps at 1 %, 20 at 5 %, 3 at 30 % and 1 from 70 % on (computed, not measured). masks16 covers 256 steps at every rate. A stream that really keeps 256 steps would need about 60 MiB at 1 %, 270 MiB at 5 % and 1.6 GiB at 30 %. The times above are not affected at 1 to 30 %: no timed reader is more than 4 steps late.

### Where the comparison is unfair

- **Against masks16:** when a root moves, the stream writes the new parent transform into the rows of all children from one record. masks16 opens every child again. For the bounds reader at 30 % that is about 75,700 components against 47,600 records (computed). The next measurement gives both the same way.
- **For the stream:** the writers write in the order of the reader rows. A real engine writes in a mixed order.
- **Against the stream:** a full read does not fetch memory ahead, although it could.

### The control check

Every step also ran a fixed piece of work, the same for all techniques. It should take the same time everywhere. At 1 % and in burst it did not: 0.109 ms in the history runs, 0.135 ms in the masks16 runs. So the machine was faster while history ran there. **The cause is unknown.** At the other rates and in pressure the two were about equal.

| ratio history / masks16 | typical (mean) | P99 (mean) | burst |
|-------------------------|----------------|------------|-------|
| as measured | 0.631 | 0.696 | 0.862 |
| corrected step by step | 0.662 | 0.738 | 0.948 |
| corrected run by run | 0.674 | 0.742 | 1.065 |

The verdict holds with both corrections. The burst case becomes a draw.

A harsher check takes the whole speed difference off history at **every** point. Then P99 at 70 % (1.106) and at 100 % (1.141) veto, and the result is undecided. The control work does not support this: at those rates it ran equally fast for both.

### State

The owner has **not** decided the technique. Both masks16 and history are still to be improved and measured again.

## 10. Where each part lives

All paths under `src/`.

| Part | File |
|------|------|
| Change number, `isNewer`, `unchangedAt` | `Engine.ACS/Change/ChangeNumber.{hpp,cpp}` |
| Clock | `Engine.ACS/Change/ChangeClock.{hpp,cpp}` |
| The two numbers, the kinds, the hit | `Engine.ACS/Change/ChangeNumbers.hpp`, `ChangeKinds.hpp`, `NumberHit.hpp` |
| Page layout, page lookup, `newest` | `Engine.ACS/Change/NumberPage.{hpp,cpp}` |
| Claim (also adds pages), move, free, rebind, scan, spreading | `Engine.ACS/Change/NumberStore.{hpp,cpp}` |
| Teleport list | `Engine.ACS/Change/TeleportList.{hpp,cpp}` |
| Setters, stamp | `Engine.ACS/Component/HierarchyComponent.{hpp,cpp}` |
| Add and remove components | `Engine.ACS/Actor/Actor.cpp` |
| `forEachChanged`, shared actors, attach, move actor | `Engine.ACS/Registry.{hpp,cpp}` |
| Compaction rebind | `Engine.ACS/Cluster/RelocationBarrier.cpp` |
| Advancing | `Engine.Scene.Schedule/SceneBroadcastStage.cpp`, `Engine.Physics.Schedule/PhysicsReadbackStage.cpp` |
| Tests as examples | `Engine.ACS.Test/ChangeNumbers.cpp`, `NumberStore.cpp`; `Engine.Physics.Test/ChangeNumberStages.cpp`; `Heliogrim.Test/SceneChangeNumbers.cpp`, `SceneChangeOracle.cpp` |
