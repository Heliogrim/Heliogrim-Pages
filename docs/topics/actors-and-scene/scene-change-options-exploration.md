# How Scene Changes Are Recorded: Options and Cost (Exploration, W02.21)

**Status**: <span class="hg-status exploration">exploration</span> written 2026-12-28. The choice, dense change numbers, is accepted (owner, 2026-12-28). Its cost was investigated; fixes are on a feature branch, not on `master`; the further proposals are not built and wait for the owner (section 6).

This page explains why the other techniques were dropped and what the chosen one costs. What readers and writers may rely on is in the [scene change stream](scene-change-stream-design.md) design.

## 1. Decision

Each component gets a change number, and the numbers of all components of a domain lie side by side in pages of their own (**dense numbers**). A reader finds the changes by scanning these pages and does not have to open actors; opening them was the largest part of the reading cost before. Of the options measured, it was the fastest at 10 % changed that still lets any number of readers read at their own pace, and it costs more when actors are created, moved or destroyed, plus memory for actors with several components.

## 2. How it was measured

| | |
|---|---|
| Machine | one: Ryzen 9 5900X |
| Build | optimized |
| Scene | 100,000 actors, freshly created. One component each, or three. With three, the root changes, so all three have to be visited |
| Changed actors | chosen at random and written in memory order, unless a row says "neighbours" |
| Cold caches | 256 MiB of other memory are rewritten before each timed part, so every first access goes to main memory |
| Values | microseconds, medians |
| Actor kinds | *archetype*: stored in chunks. *Pooled*: allocated one by one, found through a handle |

What a row contains:

- **Write + n readers**: the time to write all changed transforms, plus the time for n readers, one after the other, to find the changes and read each transform. Both parts are timed separately and added.
- **Read everything**: a reader visits every component and does not know what changed. Reading here means adding up one value, which is the cheapest reader possible. Any real work per component makes this option worse, because the work is done for unchanged components too.
- **0 %**: nothing changed; this is what an idle scene costs.

**Rounds must not be mixed.** The same code gave different times in different rounds. Example: writing 10 % of the pooled actors with slots and blocks took 1304 in the round of section 3 and 996 in the round of section 4. Compare numbers inside one table only.

## 3. The options

| Option | Idea | What the numbers come from | Why it was not chosen |
|---|---|---|---|
| **Slots and blocks** (built first) | A number in the component, one per actor, one per chunk. A reader skips old chunks and old actors | engine | The writer walks from the component over actor and block to the slot; the reader opens each changed actor. At 10 % it loses to reading everything |
| Slots and blocks, prefetch only | The reader loads the next actors ahead of time | engine storage, trial reader | Reading gets 40 to 50 % cheaper at 10 %, writing not at all. The gain is gone at 75 % for archetypes |
| Slots and blocks, faster reader | Prefetch, and component numbers are not checked through the actor | engine write, mock reader | The better choice if the storage had to stay. Still about twice as slow as dense numbers at 10 % |
| **Dense numbers** (chosen) | See section 1 | engine write, **mock reader** here; the real one is in section 4 | - |
| Bit mask | One bit per component instead of a number | engine write, mock reader | At most 17 % faster than dense numbers at 10 %, but a late reader misses changes |
| Changed list | The first write to a component adds it to a list | engine write with one thread, mock reader | Same: at most 17 % faster at 10 %, but late readers are lost. Entries point to actors that may be gone |
| Shared list | One pass over the marks builds a list that all readers use | engine write, mock reader | Only pays with several readers, and is slower than dense numbers at 10 % even with three |
| Number in the component, full scan | No marks; the reader opens every component and compares its number | engine write, trial reader | An idle scene costs nearly as much as a busy one: 1.1 to 1.5 ms per reader |
| Read everything | No numbers; every reader handles every component | plain write, real loop | Cheapest at high rates, but every reader does its work for all objects, and it cannot tell what changed |

### Times

All rows come from one executable and one round: cold, **one component per actor**, archetype / pooled.

| Write + 1 reader | 0 % | 1 % | 10 % | 50 % | 100 % |
|---|---|---|---|---|---|
| Slots and blocks | 126 / 14 | 525 / 717 | 2109 / 3365 | 5549 / 5892 | 4904 / 5198 |
| Prefetch only [1] | 70 / 18 | 377 / 511 | 1634 / 2324 | 5046 / 5345 | 5069 / 4770 |
| Faster reader | 71 / 22 | 318 / 377 | 1388 / 1793 | 4089 / 4089 | 4627 / 3392 |
| **Dense numbers, mock** | 24 / 24 | 173 / 184 | 753 / 775 | 2734 / 2285 | 5014 [2] / 2335 |
| Bit mask | 3 / 3 | 99 / 113 | 694 / 708 | 2520 / 2233 | 3990 / 2292 |
| Changed list | 1 / 1 | 84 / 94 | 626 / 649 | 2491 / 2178 | 3552 / 2280 |
| Full scan | 1513 / 1099 | 1607 / 1166 | 2043 / 1542 | 3299 / 2606 | 3322 / 2461 |
| Read everything | 945 / 600 | 971 / 630 | 1134 / 809 | 1822 / 1491 | 2469 / 1763 |

| Write + 3 readers | 0 % | 1 % | 10 % | 50 % | 100 % |
|---|---|---|---|---|---|
| Slots and blocks | 272 / 16 | 930 / 1114 | 3572 / 5763 | 10673 / 11248 | 9063 / 10266 |
| Faster reader | 117 / 26 | 502 / 524 | 2084 / 2601 | 6491 / 6154 | 8474 / 5860 |
| **Dense numbers, mock** | 30 / 29 | 232 / 234 | 1042 / 1079 | 4394 / 3748 | 7787 [2] / 4151 |
| Bit mask | 5 / 5 | 105 / 117 | 897 / 904 | 4168 / 3585 | 6242 / 4033 |
| Changed list | 1 / 1 | 95 / 106 | 918 / 972 | 4428 / 3631 | 6390 / 4028 |
| Shared list | 70 / 22 | 318 / 380 | 1486 / 1919 | 5625 / 5241 | 6709 / 5197 |
| Full scan | 3932 / 3339 | 3997 / 3305 | 4520 / 3608 | 6825 / 5050 | 6072 / 4794 |
| Read everything | 2716 / 1700 | 2741 / 1730 | 2904 / 1908 | 3593 / 2591 | 4240 / 2863 |

[1] Added up for this page from the same round. [2] Uncertain: an earlier build with the same write code took 2450 for the write alone instead of 3603, cause unknown.

**Where this comparison is not even:**

- The mock readers do less than an engine reader. They know neither kinds of change nor children nor removed actors. So their times are a lower bound, and the gap to *slots and blocks*, which used the real reader, is somewhat too large.
- The rows *slots and blocks* and *prefetch only* contain a check in the setter that the other rows leave out. It costs at most 15 at 10 %, but up to about 380 at 100 % (pooled).
- Bit mask and changed list were measured without the extra work a late reader would need.
- One executable file can be slow by chance: a later measurement found a copy in which one row took 3.3 instead of 1.5 ms without a change of the code. Section 4 therefore uses several copies; the tables here come from a single file.

With **warm** caches, 10 %, one reader, the order of the main options is similar (measured separately, not comparable with the table above): slots and blocks 524 / 650, dense mock 176 / 179, full scan 1141 / 860, read everything 349 / 302.

### What each option can and cannot do

| Option | Late readers (skip steps or frames) | Several readers | Parallel writers | Actor moves or dies |
|---|---|---|---|---|
| Slots and blocks | yes | yes, each pays the full reading cost | yes, with a locked instruction per slot | mark is copied |
| Prefetch, faster reader | yes | same | same | same; the faster reader also needs a component pointer to follow |
| **Dense numbers** | yes | yes, each scans | yes, every component has its own number | number and pointer must follow |
| Bit mask | **no**: somebody has to clear the bits | only if all read in the same window | locked instruction; several writers share one word | bits must follow |
| Changed list | **no**, unless old lists are kept | only for the same window | needs one list per worker, joined later (not built) | **entries dangle** |
| Shared list | only through the marks below it | yes, that is its purpose | the list is built by one thread | valid only until the next move |
| Full scan | yes | yes, each opens everything | yes | nothing to do |
| Read everything | yes, it always sees the current state, but not what changed | yes, each reads everything | yes | nothing to do |

Bit masks and lists could serve late readers by keeping several steps or by falling back to numbers. Then the numbers have to be written as well.

### Earlier comparisons: not comparable

| What was compared | Numbers | Why they are not in the tables above |
|---|---|---|
| Spike: numbered marks (slots and blocks) against visiting everything, [design section 11](scene-change-stream-design.md) | 10 %: 4.1 ms each | Prototype outside the engine, caches not cleared, busy machine, larger numbers, reading only. Its full read copied **two poses** per actor and was about four times as expensive as the engine's. This made the marks look level with a full read at 10 %; in the engine they lost |
| Spike: a simulated loop with three readers | ahead up to about 50 % changed | same, and the loop is simulated |
| Spike: lists of changed chunks; one flag byte per actor and chunk; one flag byte per handle | none given | The code still exists on a local branch, but no written result was found for this page |
| [Scene layer exploration](scene-layer-exploration.md): central change log, change numbers, copies per system, observers | never measured | Compared by reasoning only. A central list that every writer appends to is ruled out in the design |

## 4. Results in the engine

The real implementation, including kinds of change, children, moves and removal. It is on feature branches, not on `master`. One round, cold, median of 3 runs. Cells show **slots and blocks / dense numbers**. *Read everything* is the reading alone for one reader, without any writing, so it is slightly favoured.

**One component per actor**

| | 0 % | 1 % | 5 % | 10 % | 50 % | 100 % |
|---|---|---|---|---|---|---|
| Archetype, write + 1 reader | 119 / 11 | 447 / 206 | 1163 / 483 | 1795 / 757 | 5164 / 2648 | 5080 / 3277 |
| Archetype, write + 3 readers | 257 / 17 | 910 / 379 | 2289 / 879 | 3524 / 1319 | 10149 / 4620 | 9921 / 6411 |
| Archetype, read everything | 979 | 974 | 954 | 964 | 956 | 955 |
| Pooled, write + 1 reader | 12 / 15 | 583 / 223 | 1809 / 493 | 2895 / 749 | 5466 / 2388 | 4688 / 2440 |
| Pooled, write + 3 readers | 14 / 20 | 1068 / 401 | 3550 / 896 | 5947 / 1321 | 10550 / 4026 | 9203 / 4376 |
| Pooled, read everything | 696 | 652 | 610 | 616 | 663 | 658 |

**Three components per actor, root changed** (300,000 components)

| | 0 % | 1 % | 5 % | 10 % | 50 % | 100 % |
|---|---|---|---|---|---|---|
| Archetype, write + 1 reader | 326 / 25 | 787 / 506 | 2217 / 1118 | 3750 / 1731 | 9619 / 4816 | 9698 / 6723 |
| Archetype, write + 3 readers | 760 / 41 | 1717 / 1156 | 4906 / 2676 | 8156 / 3985 | 21933 / 10616 | 22347 / 14518 |
| Archetype, read everything | 2910 | 2881 | 2838 | 2823 | 2872 | 2802 |
| Pooled, write + 1 reader | 13 / 38 | 684 / 511 | 2446 / 1200 | 4290 / 1758 | 9651 / 4416 | 8112 / 5908 |
| Pooled, write + 3 readers | 15 / 56 | 1318 / 1182 | 5346 / 2754 | 9951 / 3954 | 22528 / 9719 | 18478 / 12083 |
| Pooled, read everything | 1769 | 1731 | 1726 | 1716 | 1744 | 1674 |

- **From 5 % on, dense numbers take between about a fifth and three quarters of the time** of slots and blocks.
- **At 1 % the gain is small for pooled actors with three components**: 1182 instead of 1318 with three readers. With changes spread at random, nearly every page has one.
- **An idle scene of pooled actors is slightly slower**: 56 instead of 15 in the worst case. Idle archetypes are 10 to 19 times faster.
- **Changes in neighbouring actors are cheap.** 1 %, write + 1 reader: archetype 174 / 49, pooled 78 / 42; with three components 439 / 102 and 119 / 98.

To compare dense numbers with *read everything* evenly, only the reading counts. Dense numbers, one reader, the write subtracted:

| Reading only: dense / everything | 1 % | 5 % | 10 % | 50 % | 100 % |
|---|---|---|---|---|---|
| Archetype, one component | 160 / 974 | 283 / 954 | 358 / 964 | 1160 / 956 | 1677 / 955 |
| Pooled, one component | 165 / 652 | 281 / 610 | 360 / 616 | 980 / 663 | 1084 / 658 |
| Archetype, three | 439 / 2881 | 890 / 2838 | 1289 / 2823 | 3075 / 2872 | 4264 / 2802 |
| Pooled, three | 442 / 1731 | 923 / 1726 | 1282 / 1716 | 2747 / 1744 | 3364 / 1674 |

A second run on the same build, with 3 rounds at 0, 1 and 10 %, confirmed the picture. Its write times for dense numbers at 10 % were higher, 452 and 478 instead of 399 and 389 for one component.

## 5. What it costs

### Create, move, destroy

Microseconds per **10,000 actors**, median (lowest to highest).

- *Slots and blocks*: the older storage. *Dense numbers*: the implementation of section 4. *With fixes*: dense numbers with the fixes of section 6, on a feature branch.
- *Change*: with fixes against slots and blocks. "Overlap" means the ranges overlap, so no difference is proven.
- *Create*, *destroy*: of whole actors. *Move*: to another domain, for example another cell. Changing a transform is a write, not a move.
- Pooled rows come from one round (21 runs per cell). Archetype rows come from an earlier round (three copies of the executable, up to three rounds). Compare inside a row only.

| | Slots and blocks | Dense numbers | With fixes | Change |
|---|---|---|---|---|
| **Create** archetype, one component | 2817 (2768-2979) | 2871 (2801-3154) | 2796 (2735-3116) | overlap |
| Create pooled, one | 8326 (7812-9787) | 8320 (7871-10422) | 8244 (7908-9570) | overlap |
| Create archetype, three | 4963 (4778-5124) | 5505 (5254-5821) | 5410 (5267-5846) | **+447, +9 %** |
| Create pooled, three | 16701 (16048-20170) | 18304 (17619-23078) | 18667 (17370-21146) | overlap (median +12 %) |
| **Move** archetype, one | 2709 (2463-2827) | 3253 (2919-3916) | 2982 (2771-3463) | overlap (median +10 %) |
| Move pooled, one | 1080 (984-1238) | 1296 (1185-1787) | 1236 (1161-1444) | overlap (median +14 %) |
| Move archetype, three | 6295 (5986-6641) | 7324 (6923-7474) | 6970 (6736-7100) | **+675, +11 %** |
| Move pooled, three | 1130 (987-1341) | 2122 (1927-3076) | 1813 (1588-2233) | **+683, +60 %** |
| **Destroy** archetype, one | 1898 (1807-2054) | 2122 (2090-2285) | 2112 (2057-2334) | **+214, +11 %**; the ranges almost touch |
| Destroy pooled, one | 3921 (3638-4373) | 4266 (3934-5121) | 4223 (3844-4699) | overlap (median +8 %) |
| Destroy archetype, three | 3313 (3160-3583) | 3320 (3087-4041) | 3247 (3122-3670) | overlap |
| Destroy pooled, three | 3915 (3615-4498) | 4577 (4169-5583) | 4593 (4121-5239) | overlap (median +17 %) |

What is known about the causes:

- **Move**: before, one mark per actor was copied. Now every component gives up its place in one store and takes one in another.
- **Move, archetype with three components**: pages are allocated several at once, because that nearly halves the memory in large domains. In a side experiment before the fixes this raised the move from about 5.1 to between 6.5 and 7.0 ms. Why is not known. It is one constant in the code.

### The price against no marks at all

The table above compares with slots and blocks, which had a price of their own. It was measured in a round of its own, against an engine without any marks (16 domains of 1024 actors, one component each), so the percentages must not be added to those above.

- Medians rose by 10 % (create, archetype), 5 % (create, pooled), 11 % (move, archetype), 25 % (move, pooled) and 1 % (destroy, both). The ranges overlap in every case.
- **Writing** 10,000 transforms, in the round of section 3: 189 / 209 without marks, 510 / 527 with the dense mock, 928 / 1304 with slots and blocks. So a recorded write is still about 2.5 to 2.7 times as expensive as a plain one. The real dense write has not been measured in the same round as a plain one.

### Memory

The dense numbers were **counted**: memory of the process (private bytes and physical memory), 500,000 actors, each case in a fresh process, three runs (spread below 3 bytes).

Bytes per actor:

- *Components x actors*: components per actor, and actors per domain.
- *Pages in use*: the pages of numbers that hold something.
- *Allocated*, *physical*: what the process allocated for the numbers, and what of it is in physical memory. Both **without** the pointers.
- *Total*: allocated plus the pointers, 8 bytes in each component and 8 bytes in the actor. Added up for this page.

| Components x actors | Pages in use | Allocated | Physical | Total |
|---|---|---|---|---|
| 1 x 100 | 81.9 | 166.8 | 153.0 | 182.8 |
| 1 x 1000 | 24.6 | 48.7 | 46.7 | 64.7 |
| 1 x 10,000 | 18.8 | 24.1 | 24.7 | 40.1 |
| 3 x 100 | 81.9 | 165.5 | 152.8 | 197.5 |
| 3 x 1000 | 65.5 | 113.2 | 111.6 | 145.2 |
| 3 x 10,000 | 59.0 | 75.4 | 77.1 | 107.4 |

- The counted totals for domains of 1000 (64.7 and 145.2) agree with the earlier calculation (65.2 and 146.7).
- Slots and blocks was not counted. Calculated from the type sizes, without heap overhead, it needs 33.6 / 41.0 bytes (archetype / pooled) with one component and 49.6 / 57.0 with three. These are not comparable with the counted values.
- **Small domains pay more.** Each block of pages pays one page for alignment, and the last block is partly unused.
- Pages are freed only with their domain. After a peak the memory stays.

### Rules for threads

| Rule | New? |
|---|---|
| Nobody writes while the number advances and scenes read. A write in between can be lost | no, but it matters more: the component's number is now stored without a check for a newer one |
| One component is written by one thread at a time. Different components may be written in parallel, setters take no lock | no |
| **While components are added to or removed from an actor, no other thread may set a value on that actor**, because the numbers of all its components move | **yes** |
| Components of different actors of one domain may be added and removed in parallel; the store has a short lock for it | the lock is new |
| Creating, moving and destroying actors still needs a stage that declares `Registry` as written | no |

### Not measured

- Actors after a long time of creating and destroying. Places are reused, so their order drifts from the order in memory, and gaps remain. All read times here are for fresh actors, the best case.
- Actors with more than 32 components, or with a parent in another actor. They use a slower path that opens the actor.
- Real scenes: how many actors have several components, and how many change per frame.

## 6. Reducing the cost

**None of the ideas and proposals is built.** The fixes under "What the investigation found" are built, on a feature branch, not on `master`.

The owner's view: reading changes is the hot path, since it runs in every step and every frame. Creation and destruction are critical, but not on the hot path, so a limited extra cost there may be acceptable. The ideas below **hide the cost only partly**. The cost itself has to be fixed too, so that it scales.

| Idea | Helps | Limits |
|---|---|---|
| (a) **Disable first, destroy later.** Actors and components are marked as disabled and leave the scene at once. They are destroyed later in batches, under a time budget per frame | destroy, only against spikes | The work is spread out, not saved. Memory is held longer. Derived times in proposal 3 |
| (b) **Create in batches.** Creation also touches the pages of numbers. A batch would touch them once for many actors | create, little | At most 4 to 6 % of a pooled create (proposal 2). Creation mostly has to be immediate |
| (c) **Move**: one page list, a call that moves many actors, or relocating archetypes chunk by chunk | move | Proposals 1, 2 and 4 |

**Related, and older than the change numbers:** destroying the components of a large actor one by one is quadratic ([issue 648](https://github.com/Heliogrim/Heliogrim-Engine/issues/648)). For each destroyed component all components of the actor are searched for children. With the fixes, a component with everything below it is destroyed in one pass. Destroying many single components one by one still searches the whole actor in each call.

### What the investigation found

The fixes are on a feature branch, not on `master`. Sections 3 and 4 were measured without them.

**What was quadratic.** The dense numbers placed the whole actor again on every added and removed component, so building or taking apart a large actor grew with the square of its component count. Destroying a root was quadratic already before: for each destroyed component all components were searched. The fixes add and remove without moving the other components, and destroy a component with everything below it in one pass.

Microseconds per **actor**, median of three copies of the executable, one round. *Components*: for create, components of the actor; for destroy, components directly below the destroyed root. *Before*: slots and blocks. *With numbers*: dense numbers. *With fixes*: dense numbers and the fixes.

| Operation | Components | Before | With numbers | With fixes |
|---|---|---|---|---|
| Create | 1,000 | 101 | 5,910 | 115 |
| Create | 10,000 | 1,332 | 644,577 | 1,470 |
| Destroy the root | 1,000 | 681 | 6,686 | 25 |
| Destroy the root | 10,000 | 59,366 | 819,711 | 345 |
| Destroy one leaf | 10,000 | 15.7 | 161 | 16 |

- *Before* and *with numbers* contain a fix for an older bug: destroying a component destroyed only one of its direct children. The others stayed, pointing to a freed parent.
- One leaf costs time in proportion to the size of the actor. So destroying many single components one by one still searches the whole actor per call.
- Still slower than before: removing a leaf at 33 components (0.37 against 0.08), because the actor is placed again when it drops to 32; destroying a root with 3 components (0.14 against 0.10).
- Reading did not get slower in the cases measured (compared with dense numbers without fixes only, not every case).

**Ordinary actors now.** Microseconds per **actor**, with fixes, in brackets slots and blocks. Taken from the table in section 5, with its two rounds.

| Actor | Create | Move | Destroy |
|---|---|---|---|
| Pooled, 1 component | 0.82 (0.83) | 0.12 (0.11) | 0.42 (0.39) |
| Pooled, 3 components | 1.87 (1.67) | 0.18 (0.11) | 0.46 (0.39) |
| Archetype, 1 component | 0.28 (0.28) | 0.30 (0.27) | 0.21 (0.19) |
| Archetype, 3 components | 0.54 (0.50) | 0.70 (0.63) | 0.32 (0.33) |

**Where a pooled move spends its time** (3 components, per actor). In the round used for this, the move took 0.16 with the numbers and 0.07 with them switched off. The parts below come from time stamps inside the move, which inflate the total, so read them as shares.

- Growing the new store (allocate, zero, first touch): about 0.04, the largest located part.
- Locks, search, copying and clearing the old place: together about 0.008.
- Freeing the old store: about 0.01. Slower registry maps: about 0.01.
- **Not located:** about 0.02 to 0.03. Delayed cache misses on the components are a guess.
- The benchmark always moves into a **new** domain. A move into an existing domain with room does not pay for the growth, so it is cheaper.

**Where an archetype move spends its time** (3 components, per actor, with time stamps, 0.75 in total): finding the region, placing, relocating and retiring 0.32; freeing old chunks 0.06; registry maps 0.04; numbers 0.04; **not located** about 0.3.

### Proposals

None is built. Each is a decision of the owner.

**1. One page list for all stores**, mainly for memory. Tried as an experiment only.

Allocated bytes per actor, without the pointers, counted as in section 5:

| Components x actors | 1 x 100 | 1 x 1000 | 1 x 10,000 | 3 x 100 | 3 x 1000 | 3 x 10,000 |
|---|---|---|---|---|---|---|
| Now | 166.8 | 48.7 | 24.1 | 165.5 | 113.2 | 75.4 |
| One page list | 90.9 | 26.3 | 20.3 | 90.1 | 70.5 | 63.4 |

Move, microseconds per **10,000** actors, median (lowest to highest), one round of its own:

| Actor | Now (with fixes) | One page list | Difference |
|---|---|---|---|
| Pooled, 3 components | 1620 (1578-1756) | 1458 (1436-1677) | -10 %, ranges overlap |
| Archetype, 1 component | 2781 (2711-2873) | 2448 (2405-2490) | -12 %, clear |
| Archetype, 3 components | 6542 (5969-6691) | 6275 (5869-6537) | -4 %, ranges overlap |

Create and destroy do not change outside the ranges. Risks: one lock shared by all domains; pages return to the list but never to the system; not tested with several threads.

**2. Batch functions**, for example a public call that moves many actors. Worth it only if such moves are common.

Measured on the number store alone, without registry, cold caches, microseconds per **actor**. *One by one*: the store work per actor today. *One range*: all actors at once. *Share*: the saving as part of the whole pooled operation.

| Operation | One by one | One range | Saved | Share |
|---|---|---|---|---|
| Create, 1 component | 0.048 | 0.015 | 0.033 | 4 % |
| Create, 3 components | 0.156 | 0.042 | 0.114 | 6 % |
| Move, 1 component | 0.070 | 0.023 | 0.047 | 38 % |
| Move, 3 components | 0.128 | 0.065 | 0.063 | 35 % |
| Destroy, 1 component | 0.037 | 0.011 | 0.026 | 6 % |
| Destroy, 3 components | 0.071 | 0.033 | 0.038 | 8 % |

The savings are an **upper bound**, not a forecast. A real batch must still build the list of components, and it needs a fixed lock order.

**3. Disable first, destroy later.** Only against spikes: it saves no work, it spreads it. **Derived**, not measured end to end. Microseconds per **actor**. *At once*: taking the actor out of the scan. *Later*: the rest of the destroy.

| Actor | At once | Later |
|---|---|---|
| Pooled, 1 component | 0.037 | 0.39 |
| Pooled, 3 components | 0.071 | 0.39 |
| Archetype, 1 component | 0.037 | 0.17 |
| Archetype, 3 components | 0.071 | 0.25 |

Bringing an actor back costs a new place: 0.05 (1 component) and 0.16 (3 components). It must then count as fully changed. Rendering, physics and the registry would have to respect the disabled state; that cost is not included.

**4. Move archetypes chunk by chunk** instead of actor by actor. An idea, not tried. It aims at the 0.32 of finding, placing, relocating and retiring.

**Not worth it:**

| Idea | Reason |
|---|---|
| 4-byte index instead of the pointer in the component | Saves nothing: the 4 bytes saved would become padding |
| Smaller first page | Needs a second page size, but the setter finds the page through one fixed mask. The page list removes the alignment cost without it |
| One store for all domains | Saves at most 0.055 to 0.13 per moved actor. Each reader then also scans the other scenes: per other scene of 10,000 actors with 3 components about 4 to 6 µs if idle and 50 to 58 µs if busy. Against one busy scene and one reader it pays only above about 600 moved pooled actors per frame |
| Fewer locks | Can only win from the 0.008 of locks, search and copying |
| Set up pages on first use, alone | Saves up to 22 % of physical memory, no allocated memory and no time. The page list includes it |

## 7. When to look again

- **High rates of change.** Reading everything wins there. By the reading alone (section 4), the point lies between 10 and 50 % for one reader. With the writes included, one component and the mock reader (section 3), it lies between 10 and 20 % for archetypes and just above 10 % for pooled actors; with three readers between 30 and 50 %, and between 20 and 30 %.
- These points hold only while handling a component is as cheap as in the benchmark. The more work a reader does per component, the further they move up. Measure again with the real render and physics readers.
- A reader could switch to reading everything above some rate. This was calculated, not built. It does not help at 10 %.
- **Many small domains**, for example small cells: every domain has at least one page of numbers, and memory per actor rises.
- **Many moves between domains**, for example when cells stream with many pooled actors.
