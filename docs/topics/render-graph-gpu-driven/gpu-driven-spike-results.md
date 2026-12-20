# GPU-Driven Spike Results (W15.8)

**Status**: <span class="hg-status summary">research</span>, all runs measured 2026-12-20 (run (a3) added; spike round b added, ruled for now), owner round open. Numbers for the runs of [GPU-driven design 18.14](gpu-driven-design.md#1814-spike-candidates-for-w158-proposal). They feed the "for now" calls OC11 to OC21 (18.15), and run (a3) feeds OC22 to OC25 (20.10) and the gate of W15.9. Every call decided on these numbers stays "for now", with its re-measure point in W15.2 on the baseline GPU.

Markers: **(measured)** = this harness, this machine, numbers below. **(calc)** = arithmetic on this page. **(inference)** = reasoning from the measured numbers, not measured itself.

## Setup

- **Machine.** AMD Radeon RX 9070 XT (RDNA4, 0x1002 / 0x7550), driver 26.12.1 (LLPC, Vulkan driver 2.0.424, API 1.4.367). Clocks only read, never set. Subgroup size 64, quad operations present, `maxComputeWorkGroupInvocations` 1024, shared memory 32 KB, `samplerFilterMinmax` present, `VK_EXT_device_generated_commands` present.
- **Harness.** A standalone Vulkan 1.3 program on a local spike branch (never merged): no engine bundles. Shaders are ASL, compiled by a small command-line wrapper around `Engine.Accel.Lang`; GLSL only where this page says so.
- **Build.** RelWithDebInfo (optimized). Never Debug.
- **Method.** Timestamps around each pass. 200 timed frames after 50 warm-up frames, one submit per frame, 3 repeats per configuration. Tables give the median of the 3 repeat medians, the spread of the repeat medians, and the worst p95. Nothing else ran during a measurement (no builds, no indexing).
- **Correctness.** Every measured configuration is checked against a CPU reference on one extra counted frame: the visible set and the node and read counters must be equal. All rows below were exact unless a row says otherwise.
- **Scene.** The synthetic scene of 18.14: 64 cells of 128 m, static blocks of 256 (or 32), a `noBlockCull` dynamic pool of 10 % (raised to the moving share), 1 000 geometries with 2 sections, cull classes (80 % unlimited, 16 % 300 m, 4 % 120 m), 5 % of instances on a layer the main view excludes. About 28.5 % of instances lie inside the main frustum (measured). The occluder wall belongs to run (b) and is not in run (a).

## Run (a): flat instance cull

`cull::nodes` (one thread per node: distance, then 6 planes) and `cull::instances` (one workgroup of 64 per passed node, up to 256 instances: flags, layer, bound, class distance, 6 planes, guarded append). One view. Moving instances get new transforms every frame by a staging copy; the copy is not timed.

| Instances | Moving | `cull::nodes` ms | `cull::instances` ms | Total ms (spread) | Worst p95 ms |
|---|---|---|---|---|---|
| 100 K | 0 % | 0.0022 | 0.0116 | 0.0138 (0.0138-0.0138) | 0.0140 |
| 100 K | 10 % | 0.0022 | 0.0116 | 0.0138 (0.0138-0.0138) | 0.0140 |
| 100 K | 50 % | 0.0016 | 0.0098 | 0.0114 (0.0114-0.0150) | 0.0152 |
| 1M | 0 % | 0.0017 | 0.0401 | 0.0418 (0.0416-0.0419) | 0.0427 |
| 1M | 10 % | 0.0017 | 0.0403 | 0.0420 (0.0406-0.0420) | 0.0428 |
| 1M | 50 % | 0.0020 | 0.0582 | 0.0602 (0.0597-0.0605) | 0.0622 |

(measured) At 1M with 10 % moving: 3 911 nodes tested, 1 931 passed, 494 K instances read, 242 K visible. With 50 % moving the `noBlockCull` pool holds half the instances and reads rise to 719 K.

- **What it says.** A flat cull of 1M instances over 256-instance blocks costs about 0.04 ms for one view; `cull::instances` is 96 % of it (measured). The moving share costs through reads, not through the test: at 50 % the `noBlockCull` pool is read whole, +46 % reads and +43 % time against 10 % moving (measured, calc).
- **For W15.7** (inference): at one view, a hierarchy over the dynamic pool can save at most the reads of its out-of-frustum instances, about 0.02 ms at 1M with 50 % moving. Its case rests on many views (run (a2)) and on densities above 1M, not on one view.
- **Not covered here.** The transform upload and any GPU update of moving instances, raster, more than one view.

## Run (a2): multi-view batching (OC11)

OC11's scene: 1M instances, 900 K static in 64 cells, 100 K `noBlockCull` dynamic, no moving share. One shader pair over `{ node, viewMask }` entries serves every option: A is batches of one view; B has the leaves as roots and no cell level; C has cell nodes (`kInner`) as roots, narrows the mask per level and forms batches with the host overlap rule; D runs one batch per phase mode with the roots replicated per view (one bit each). Every view's visible set and every per-view counter matched the CPU reference exactly in all configurations, with 0 overflow (measured).

View sets: 1 = main; 5 = main and 4 cascades (sun, splits 0.1 / 40 / 120 / 350 / 1000 m); 21 = plus 16 spot lights of 90°, either at 25 m range (disjoint, 0.03 % of instances each) or at about 2 % reach (R = 170.6 m at 100 K; the 16 spheres do not fit disjoint in the 1 km grid at that radius, so they overlap); 32 = plus 27 spot lights. Batches at the default cap of 32: main alone, all shadow views in one batch.

Total ms per frame, all batches (median of 3 repeats; the spread is in `results/a2/summary.txt` of the spike):

| View set | Blocks | A | B | C | D |
|---|---|---|---|---|---|
| 1 | 256 | 0.063 | **0.047** | 0.063 | 0.063 |
| 1 | 32 | 0.145 | **0.047** | 0.145 | 0.146 |
| 5 | 256 | 0.284 | **0.116** | 0.153 | 0.192 |
| 5 | 32 | 0.389 | **0.121** | 0.321 | 0.277 |
| 21, 25 m | 256 | 0.804 | **0.139** | 0.192 | 0.288 |
| 21, 25 m | 32 | 1.222 | **0.137** | 0.261 | 0.265 |
| 21, 2 % reach | 256 | 0.789 | **0.149** | 0.194 | 0.262 |
| 21, 2 % reach | 32 | 1.333 | **0.153** | 0.259 | 0.298 |
| 32, 25 m | 256 | 1.162 | **0.164** | 0.220 | 0.271 |
| 32, 25 m | 32 | 1.814 | **0.155** | 0.265 | 0.301 |
| 32, 2 % reach | 256 | 1.256 | **0.183** | 0.231 | 0.282 |
| 32, 2 % reach | 32 | 1.969 | **0.172** | 0.263 | 0.348 |

Memory traffic and pairs, 21 views, 25 m, blocks of 256 (measured counters): A reads 384 MB (4.0 M instance reads), B and C 110 MB (1.14 M), D 384 MB (D replicates the entries per view, so it reads per view like A). Pair-list peak: A 390 K pairs (7.8 MB at 20 B), B, C and D 719 K (14.4 MB); at 2 % reach 1.05 M (21 MB).

C variants (blocks of 256):

| View set | C, cap 32 | C, cap 8, overlap rule | C, cap 8, random | C, main in the shadow batch |
|---|---|---|---|---|
| 21, 25 m | 0.192 | 0.260 (136 MB) | 0.263 (143 MB) | 0.152 |
| 21, 2 % reach | 0.194 | 0.292 (172 MB) | 0.317 (209 MB) | 0.177 |
| 32, 25 m | 0.220 | 0.334 (158 MB) | 0.363 (185 MB) | 0.194 |
| 32, 2 % reach | 0.231 | 0.363 (208 MB) | 0.363 (247 MB) | 0.233 |

**Decision rule (18.14) applied.**

- C is not faster than B on the 21-view set (0.192 against 0.139 ms), so C does not take OC11 by the first clause.
- B replaces C: the cell level saves nothing on the 21-view set with blocks of 32; it costs 0.12 ms (C 0.261 against B 0.137 ms).
- B is the fastest of A, B and D on every set; D is never more than 10 % faster than C.
- The phase-mode key stays: mixing the main view into the shadow batch saves 0.04 ms (0.192 to 0.152), below 0.1 ms. (Superseded: [spike round b](#spike-round-b-2026-12-20) re-measured it and the owner ruled mixed.)
- The overlap rule beats random grouping when the cap splits the batch: 1 to 9 % time and 5 to 18 % fewer bytes (measured).
- **By the rule, OC11 moves from C to B for now.** The ruling stays C until the owner decides (owner round below).

**What the numbers say (inference).**

- At this scale, reads decide and node tests are nearly free: B tests every leaf for every view (31 views x 28 K leaves with blocks of 32) and is still the fastest. C's extra dispatch level costs more than the cell level saves.
- C's loss grows with blocks of 32 even at one view (0.145 against 0.063 ms with 256): one thread expands a whole cell, up to 440 children, in a serial loop. A workgroup per inner node would remove that; it is the harness's expansion shape, not mask narrowing itself. With W15.7's deeper levels the expansion shape is W15.7's design question.
**C' (C with one workgroup per cell entry).** To test whether C lost through the harness's serial cell expansion, C' expands each passing cell with a workgroup of 64 threads striding over its children; roots, batches, masks and counters are C's. Measured later in the same way, all exact; B and C were re-run in the same session as a drift check (ms):

| View set | Blocks | B | C | C' |
|---|---|---|---|---|
| 1 | 256 | 0.047 (earlier run) | 0.063 (earlier run) | 0.052 |
| 1 | 32 | 0.047 (earlier run) | 0.145 (earlier run) | 0.057 |
| 5 | 256 | 0.116 (earlier run) | 0.153 (earlier run) | 0.130 |
| 5 | 32 | 0.121 (earlier run) | 0.321 (earlier run) | 0.139 |
| 21, 25 m | 256 | **0.138** | 0.191 | 0.164 |
| 21, 25 m | 32 | **0.137** | 0.195 | 0.163 |
| 21, 2 % reach | 32 | 0.153 (earlier run) | 0.259 (earlier run) | 0.180 |
| 32, 25 m | 32 | 0.155 (earlier run) | 0.265 (earlier run) | 0.187 |

- The serial expansion was most of C's loss with blocks of 32 (1 view: 0.145 to 0.057 ms). C with blocks of 32 is noisy between sessions (0.195 here against 0.261 in the matrix, whose spread was 0.20 to 0.29).
- B is still the fastest: C' costs 0.026 ms more than B at 21 views with blocks of 32. The cell level saves nothing at this scale, so the rule's "B replaces C" clause holds with C' too.

- A's repeated reads cost 4 to 7 times B; per-view chains are out at 5 views or more.
- Not covered: W15.7's levels over the dynamic pool (its instances stay eligible for every view of a batch here), moving instances, raster, phases other than one.

## Run (b): HZB build (OC13)

A synthetic R32 depth target (sloped ground, a wall of large occluders, random boxes) is reduced to the HZB of 18.7: mip 0 at half size, Vulkan floor sizes above, odd edges with 3-wide footprints. Variants: A (one dispatch per level), D with 128 and with 256 invocations (round 1 writes levels 0 to 5 per tile through workgroup memory, round 2 one workgroup for the rest), D-q (D with quad operations, GLSL), and the C modifier (min/max sampler reduction) on A and on D. B (SPD-style single pass) was not built. Every level of every variant matched a CPU reference bitwise at 1917 x 1077, 1440p and 4K, and with the reversed reduction (MIN) at 1917 x 1077 (measured).

Two builds per frame, ms (median of 3 repeats):

| Size | A | A + C | D 128 | D 256 | D 128 + C | D-q |
|---|---|---|---|---|---|---|
| 1917 x 1077 | **0.049** | 0.053 | 0.109 | 0.118 | 0.135 | 0.187 |
| 2560 x 1440 | **0.062** | 0.064 | 0.161 | 0.106 | 0.151 | 0.136 |
| 3840 x 2160 | 0.094 | **0.078** | 0.191 | 0.183 | 0.130 | 0.209 |

One build at 4K: A 0.060 ms; D 128 0.098 ms, of which round 1 0.081 ms and round 2 0.017 ms; the gap between round 1's end and round 2's start is 0.0001 ms (measured).

**Decision rule (18.14) applied.**

- A is faster than D at every size, so OC13 takes A by the rule ("D unless A is as fast or faster").
- D-q is not faster than D at 4K: no ADR-0015 amendment for the quad bit.
- The C modifier saves 0.017 ms per frame at 4K on A, below 0.1 ms: not taken for the build. (Re-measured in [spike round b](#spike-round-b-2026-12-20); the owner took it for the build.) Its main saving is in the occlusion test, which this run does not have.
- D's gap between rounds is 0.0001 ms, far below 0.1 ms: B stays closed; its possible saving over D is nil here.
- **By the rule, OC13 moves from D to A for now.** The ruling stays D until the owner decides.

**What the numbers say (inference).** On RDNA4 the per-level chain is cheap: its small late dispatches cost little, and its full-resolution passes run at bandwidth. D's round 1 is a long tile program with 5 barriers and a per-thread level-0 reduce; a better tile program might close the gap, but it would have to win back 0.04 ms per build at 4K. The published NVIDIA numbers (18.15 OC13) do not carry over to this GPU.

**Not covered.** Phase 2 (`cull::retest` and its raster) and the occlusion test, so C's test-side saving is unmeasured.

**ASL gap.** Arrays of storage images do not compile (`ASL0057`, "type of binding does not fit its class"); the harness binds one image per level instead. Issue draft pending.

## Run (j): emit aggregation (OC21)

The emit step alone, 1 M instances with two sections each (2 M emitted pairs), one view. A aggregates the slot, pair-cursor and item atomics per subgroup with ballot and arithmetic operations (GLSL, the only GLSL variant allowed here); B does one atomic add per pair and counter (ASL). "Sorted" keeps the instances of one section adjacent in the input, as a cell's foliage would be; "shuffled" scatters them. Every run exact: written pairs unique, per-slot counts and ranks exact, item ranges disjoint and equal to the CPU sums. RelWithDebInfo, 200 frames after 50 warm-up, 3 repeats, median of the repeat medians and the worst p95 (ms):

| Instances per section | Order | A (subgroup) | B (per-thread) |
|---|---|---|---|
| 1 | sorted | 0.218 (p95 0.429) | **0.067** (p95 0.067) |
| 1 | shuffled | 0.261 (p95 0.454) | **0.199** (p95 0.204) |
| 1 000 | sorted | **0.079** (p95 0.107) | 0.157 (p95 0.411) |
| 1 000 | shuffled | 0.213 (p95 0.424) | **0.142** (p95 0.143) |

- A halves the cost only where a subgroup's lanes really share a slot: 1 000 instances per section, sorted (the foliage case 18.13 names). Everywhere else its ballot and scan work costs more than the atomics it saves, by 0.06 to 0.15 ms, and its p95 is about twice its median.
- B with 1 000 instances per section, sorted, has a p95 of 0.41 ms against a median of 0.16 ms: the contention on one slot counter is real but shows up only in the tail.
- 18.14 gives no decision rule for (j); OC21 is an owner call (A needs an ADR-0015 amendment, 18.13). Inference: whether A pays depends on how the emit input is ordered. `cull::instances` reads the instances of a node in node order, so foliage arrives sorted; mixed nodes arrive closer to "shuffled". The cost difference at 1 M is at most 0.15 ms either way.

## Run (i): size bound (OC19)

How large OC19's bounds make the per-view pair and item lists, compared with what is actually visible. 1 M instances, 10 % dynamic; views 1 (main), 6 (main, 4 cascades, 1 local light) and 21 (main, 4 cascades, 16 local lights). C is the exact worst case (every instance in every view, two sections each); A is the coarse bound (all instances of every block the view's cull passes); "actual" is the visible set, taken from run (a2)'s CPU reference, which matched the GPU in every run. Counts are deterministic: the 3 repeats agree exactly. Blocks of 256, spots 25 m from the camera:

| View | A pairs | Actual pairs | A / actual | C / actual | A MB | Actual MB |
|---|---|---|---|---|---|---|
| main | 987 476 | 485 018 | **2.04** (items 2.02) | 4.12 | 109.6 | 54.1 |
| cascade 0 | 312 500 | 12 070 | 25.9 | 166 | 10.0 | 0.39 |
| cascade 1 | 508 892 | 86 400 | 5.9 | 23 | 16.3 | 2.76 |
| cascade 2 | 1 099 978 | 548 928 | 2.0 | 3.6 | 35.2 | 17.6 |
| cascade 3 | 1 212 480 | 780 244 | 1.55 | 2.6 | 38.8 | 25.0 |
| local light (25 m) | 228 000 to 256 000 | 620 to 710 | 320 to 370 | about 3 000 | 7.3 to 8.2 | 0.02 |
| local light (2 % reach) | 233 000 to 284 000 | 19 000 to 32 000 | 8 to 12 | 63 to 103 | 7.5 to 9.1 | 0.6 to 1.0 |

Shadow batch, all shadow views together (pairs; MB at 20 B per pair):

| View set | C | A | Actual |
|---|---|---|---|
| 6, 25 m | 10 M (200 MB) | 3.39 M (67.8 MB) | 1.43 M (28.6 MB) |
| 21, 25 m | 40 M (800 MB) | 7.00 M (140.0 MB) | 1.44 M (28.8 MB) |
| 21, 2 % reach | 40 M (800 MB) | 8.38 M (167.7 MB) | 2.10 M (41.9 MB) |

Blocks of 32 change A by at most 5 % (main unchanged).

**Rule applied (18.14: A is confirmed if its bound stays within 3x the visible count for the main view).** Main view A / actual = 2.04 for pairs and 2.02 for items: **OC19 A is confirmed**. The cap values follow from the table: at 1 M instances, A needs about 110 MB for the main view and 68 to 168 MB for the shadow batch, against 800 MB for C at 21 views.

- A is loose for small views: the near cascade (26x) and local lights close to the camera (300x and more), because a 256-instance block is far larger than such a view's frustum. Their absolute sizes stay small (under 10 MB each).
- The variant A-d (A counted with the dynamic pool separately) came out equal to A on every view. Not investigated; it may mean the harness counts the dynamic pool the same way in both.

## Run (c): draw granularity (OC12)

1 M drawn instances with two sections each (2 M pairs, 320 600 slots), one view, one bin, 1440p. To measure command cost rather than triangle work, every geometry is 12 triangles (the "tiny" pool; the full pool at 1 M would draw 2.46 G triangles and is refused by the 50 M triangle guard). A writes one command per pair (`instanceCount = 1`); B compacts host-laid slot ranges; C counts, scans and scatters (three ASL scan passes, no atomics in the scan). "C agg" is C with run (j)'s subgroup-aggregated emit. "CP" is the same draws with the fragment shader removed and every vertex collapsed, which leaves the command-processor time. Every run exact: depth identical to a CPU-driven reference draw and identical across A, B, C and C agg. Medians of 3 repeats (ms):

| Option, mix | Emit | Compact / scan + scatter | Raster | CP alone | Total (p95) |
|---|---|---|---|---|---|
| A, decision | 0.696 | – | 28.24 | 28.14 | 28.94 (28.95) |
| B, decision | 0.090 | 0.117 | 8.29 | 4.60 | **8.50** (8.67) |
| C, decision | 0.082 | 0.099 + 0.070 | 8.44 | 4.69 | 8.69 (8.80) |
| C agg, decision | 0.083 | 0.097 + 0.068 | 8.43 | 4.69 | 8.68 (8.81) |
| A, 1 per section | 0.702 | – | 28.24 | 28.14 | 28.94 |
| B, 1 per section | 0.076 | 0.684 | 28.23 | 28.14 | 28.99 |
| C, 1 per section | 0.089 | 0.591 + 0.159 | 28.24 | 28.38 | 29.08 |
| B, 10 per section | 0.044 | 0.090 | 6.59 | 2.81 | 6.73 |
| C, 10 per section | 0.052 | 0.063 + 0.082 | 6.46 | 2.84 | 6.66 |
| B, 1 000 per section | 0.156 | 0.005 | 6.14 | 0.50 | 6.30 |
| C, 1 000 per section | 0.156 | 0.015 + 0.048 | 6.06 | 0.50 | 6.28 |
| C agg, 1 000 per section | 0.053 | 0.016 + 0.050 | 6.07 | 0.50 | **6.19** |

Memory per view at 1 M, decision mix: A 64.0 MB (records 24, commands 40); B 34.3 MB (106.3 MB with 4 LODs of slot ranges); C 73.0 MB (records 24, commands 6.4, slot structures 2.6, pair list 40). The static slot table and the triangle-count input are shared by all options and not counted.

**Rule applied (18.14: C unless A is faster by more than 10 % in emit, compaction and raster command time with its memory under OC19; B only if C's scatter costs more than 10 % and B's 4-LOD memory fits under OC19).** A is 3.3 times slower than C on the decision mix (28.9 against 8.7 ms): A is out. B's total is 2.2 % below C's (8.50 against 8.69 ms), and C's scan and scatter together cost 0.17 ms against B's compaction of 0.12 ms. Read as "C's total exceeds B's by more than 10 %", the rule gives **OC12 = C**. Read as "C's scan plus scatter exceeds B's compaction by more than 10 %", it holds (0.05 ms, 44 %), and B's 106 MB at 4 LODs is under A's 110 MB main-view bound from run (i), so it would give B. The owner round has to settle which reading is meant; the absolute difference is 0.19 ms per view at 1 M.

- One command per instance is the cost: 2 M commands take 28 ms of command processing alone (about 14 ns per draw on this GPU), and with one instance per section B and C cannot merge anything, so every option lands there.
- With merging (10 or 1 000 instances per section), command processing falls to 2.8 and 0.5 ms, and the remaining raster time (about 6 ms for 24 M triangles of 12-triangle boxes) is vertex and setup work, not commands.
- The aggregated emit pays only for foliage-like input: 0.053 against 0.156 ms at 1 000 per section, the same at 10 or decision, slower at 1 per section (0.223 against 0.089 ms), matching run (j).
- ASL gap: no storage-buffer memory barrier inside a dispatch, so C's scan keeps all shared data in workgroup memory and splits at dispatch boundaries.

## Run (d): empty bins (OC14)

N count-draws (`drawIndexedIndirectCount`, `maxDrawCount` 1 024) inside one rendering scope at 1440p, of which K are non-empty (64 draws of the tiny pool each) and the rest read a count of 0. "Distinct" binds a separate pipeline object per bin (same SPIR-V, so this is the cost of pipeline-object binds, not of different shaders); "shared" binds one; "quad" also changes cull mode and front face per bin. Time is the GPU span inside the rendering scope. Every run exact: ids and depth bitwise equal to the K non-empty bins drawn alone, no sentinel pixel. Medians of 3 repeats, 200 frames each (ms; p95 within 0.0003 of the median throughout):

| N | Base (N = K) | Distinct | Shared | Quad |
|---|---|---|---|---|
| 8 | 0.0017 / 0.0027 / 0.0039 | same as base | same | same |
| 32 | same | same as base | same | same |
| 128 | | 0.0076 / 0.0104 / 0.0106 | 0.0072 / 0.0098 / 0.0101 | 0.0076 / 0.0103 / 0.0106 |
| 512 | | 0.0456 / 0.0485 / 0.0487 | 0.0439 / 0.0466 / 0.0468 | 0.0456 / 0.0484 / 0.0487 |

(Values per cell are K = 1 / 2 / 3.)

**Rule applied (18.14: OC14's default budget is the count-draw count whose empty cost stays under 0.1 ms per view and phase).** 511 empty bins cost 0.044 ms with distinct pipelines (about 0.09 µs each), under the 0.1 ms bar at every N measured: **the budget is at least 512** on this GPU. Up to 32 bins the empty draws are hidden entirely (the span equals the base), so the command processor runs ahead of the non-empty work.

- Distinct pipelines cost 4 % more than one shared pipeline at 512 bins; changing cull state per bin costs nothing measurable beyond that.
- This is one GPU with a fast command processor; 18.14 already marks such calls "for now", to be re-measured on the baseline GPU (W15.2).

## Run (e): vertex fetch (OC15)

The visibility raster alone at 1440p, full geometry pool (52 B vertices, u32 indices), instances on a screen grid in layers drawn front to back. A uses fixed-function vertex input; B pulls vertices from the pool buffer and decodes them in the vertex shader. "pos" reads only the position (the visibility pass); "all" forwards every attribute to a fragment shader that hashes them, so the whole 52 B vertex is fetched. 100 M triangles are split into 10 submits of about 10 M (each kept under a third of the 50 ms watchdog); the time is the sum of the submit spans. Every run exact: A and B give bitwise-equal depth, ids and attribute hashes, and up to 1 M triangles both equal a CPU-driven reference draw. Medians of 3 repeats, 200 frames each (ms):

| Drawn triangles | Mean triangle area | Attributes | A (fixed function) | B (pulling) | B against A |
|---|---|---|---|---|---|
| 10 M | 2.4 px | pos | 0.667 | 0.671 | +0.6 % |
| 10 M | 2.4 px | all | 0.841 | 0.838 | −0.4 % |
| 100 M | 1.9 px | pos | 5.945 | 5.827 | −2.0 % |
| 100 M | 1.9 px | all | 6.555 | 6.530 | −0.4 % |

p95 is within 0.11 ms of the median everywhere.

**Rule applied (18.14: OC15 stays unless B is faster by more than 10 %).** B is at most 2.0 % faster (100 M, position only): **OC15 stays A**.

- The vertex fetch path makes no measurable difference on this GPU; the cost is triangle setup and rasterisation (about 60 ps per drawn triangle at 100 M, triangles near 2 px).
- Fetching all attributes adds 10 to 26 % over position only, about equal for A and B.

## Run (h): shadow views without occlusion (OC20)

Shadow cull (run (a2) option B, one batch), emit (run (c)'s arithmetic on the GPU visible list) and depth-only raster, one submit per view: 4 cascades at 2048² or 16 local-light views at 1024². Classes (a spike assumption, hashed per geometry): foliage 50 %, `shadowMaxDistance` 50 m; props 40 %, 150 m; buildings 10 %, unlimited. "Off" removes every `shadowMaxDistance`. The cull matched the CPU reference in every run, and at 10 K every view's depth equalled a CPU-driven reference draw bitwise. The full pool (500 to 5 000 triangles, one LOD) at 1 M instances would put up to 77 M triangles into one cascade and is refused by the 50 M triangle guard, so full-pool cascades run at 40 K and 300 K instances; the tiny pool (12 triangles) at 1 M measures cull and command cost. Medians of 3 repeats, 200 frames (ms):

| Set, pool, instances | Classes | Cull | Emit | Raster | Total (p95) | Triangles |
|---|---|---|---|---|---|---|
| 4 cascades, full, 40 K | off | 0.015 | 0.050 | 3.53 | 3.60 (3.61) | 81 M |
| 4 cascades, full, 40 K | on | 0.017 | 0.048 | 0.75 | **0.82** (0.94) | |
| 4 cascades, full, 300 K | on | 0.041 | 0.058 | 4.47 | **4.57** (4.62) | 98.6 M |
| 4 cascades, tiny, 1 M | off | 0.092 | 0.234 | 1.36 | 1.69 (1.69) | 9.9 M |
| 4 cascades, tiny, 1 M | on | 0.133 | 0.126 | 0.55 | 0.81 (0.92) | 1.5 M |
| 16 locals, full, 1 M | off | 0.066 | 0.319 | 1.60 | 1.98 (1.99) | 13.1 M |
| 16 locals, full, 1 M | on | 0.066 | 0.313 | 0.66 | **1.04** (1.04) | 4.9 M |
| 16 locals, tiny, 1 M | on | 0.054 | 0.302 | 0.21 | 0.56 (0.56) | |

OC20 B (previous-frame shadow HZB) is only partly covered: building the HZB over the shadow depths costs 0.109 ms for the 4 cascades and 0.292 ms for the 16 locals (1 M, tiny, classes on). The occlusion test against it was never built (run (b) phase 2), so B's saving is not measured.

**Rule applied (18.14: if A with classes costs more than 2 ms for the 4 cascades, W19.1 must design B or C before CSM moves onto this culling; the same 2 ms rule applies to the 16 local-light views).**
- **Cascades: over 2 ms.** With classes, 300 K instances already cost 4.57 ms (98.6 M triangles); 1 M is beyond the triangle guard. **W19.1 must design B or C for the cascades.**
- **Local lights: under 2 ms.** 1.04 ms with classes at 1 M (1.98 ms without). **A holds for the 16 local-light views.**

- The classes cut cascade cost by a factor of 2 to 4.4 (tiny 1 M: 1.69 to 0.81 ms; full 40 K: 3.60 to 0.82 ms).
- The scene has one LOD: far cascades draw full-detail geometry. With LOD selection in the shadow views the cascade numbers would fall, so the 2 ms verdict for cascades is a property of this scene and should be re-checked once LODs exist (W15.2 re-measure point).

## Run (g): DGC and flattened dispatch (OC16)

**Raster bins: not measurable on this driver.** `VK_EXT_device_generated_commands` is present (sequence count up to 16 M, 32 tokens, `deviceGeneratedCommandsMultiDrawIndirectCount` false, pipeline-binding stages 0, preprocess size 0), and creating the indirect commands layout and the preprocess buffer raises no validation message. But on a device created with the `deviceGeneratedCommands` feature enabled, ordinary graphics draws render no pixels: the plain count-draw and the CPU-driven reference draw both cover 0 pixels, with no validation message. The cause is isolated to the feature bit (the extension with maintenance5 and the feature off draws correctly; the feature on with maintenance5 off fails). With no correct plain draw on such a device, DGC and plain indirect cannot be compared, so the gate stopped the raster part. Not tried: pipelines created with the indirect-bindable flag, or a layout with an explicit pipeline layout; either might avoid it. The driver is 26.12.1 (LLPC).

**Shading bins.** N bins of synthetic work (1 K to 64 K items each, a 64-step integer hash per item), per-bin `vkCmdDispatchIndirect` against one flattened dispatch whose threads find their bin with a bounded binary search. Runs on a device without the DGC feature. Every run exact (output equal to a CPU table bitwise). Medians of 3 repeats, 200 frames (ms):

| Bins | Per-bin (p95) | Flattened (p95) |
|---|---|---|
| 8 | **0.0153** (0.0154) | 0.0160 (0.0161) |
| 32 | **0.0656** (0.0886) | 0.0668 (0.0670) |
| 128 | **0.1333** (0.2646) | 0.1578 (0.1590) |

**Rule applied (18.14: keep plain indirect for raster bins unless single-pipeline DGC is faster by more than 10 %; flatten the shading dispatch if it is faster by more than 10 %).**
- Raster bins: no measurement, so the rule's default holds: **plain indirect** (as OC16 A already rules).
- Shading bins: flattening is slower at every bin count (by 4 to 18 %): **per-bin dispatch stays**. Per-bin's p95 at 128 bins is twice its median, which flattening avoids; the median decides here.

## Run (f, optional): visibility-buffer overhead at low density (W15.5 input)

7 752 small meshes in 3 layers drawn far to near (mean overdraw 2.93), one indirect command per mesh, 1440p, culling off. Forward shades in the fragment shader; the visibility path writes (instance, triangle) ids and shades in a full-screen compute resolve. The visibility fragment shader is GLSL because ASL has no fragment-stage `primitive_id` (ASL gap), which also needs the `geometryShader` feature on this path. Correct in every run: ids equal the CPU expectation at every stable pixel, and the resolved colour is within 1/255 of forward on 100 % of covered pixels. Medians of 3 repeats, 200 frames (ms):

| Triangles per mesh | Forward | Visibility raster | Resolve | Visibility total (p95) |
|---|---|---|---|---|
| 2 | **0.243** | 0.240 | 0.081 | 0.321 (0.348) |
| 8 | **0.243** | 0.240 | 0.080 | 0.320 (0.322) |
| 50 | **0.247** | 0.241 | 0.082 | 0.322 (0.325) |

- At low density the visibility path costs a fixed 0.08 ms more at 1440p, the resolve; its raster is no cheaper than forward with this trivial shading. Both rasters are flat across 15 K to 388 K triangles, so they are bound by the 7 752 draws and the overdraw, not by triangles.
- 18.14 has no rule for (f); it is an input to W15.5. The forward reference shades trivially, so this is a lower bound on the visibility path's advantage, not a verdict.

## Run (a3): dynamic-instance hierarchy (W15.7)

**Method (measured).** The rules of [design 20.10](gpu-driven-design.md#2010-what-must-be-measured-run-a3-proposal). RX 9070 XT, RelWithDebInfo. 231 runs, all exit 0, all rows pass (exact per view, coverage, no duplicates). Spike commits 164a2c936 and 46572bb39.

**What every number is.** Unit: ms of GPU time per frame. Statistic: the median over 200 frames after 50 warm-up frames is taken per repeat, then the median over 3 repeats; "p95" is the same with the 95th percentile of the 200 frames instead of the median. Configuration unless a row says otherwise: 1M dynamic instances plus 900K static, 50 % moving, uniform spread, walking speed, 64 cells of 128 m, `b = 2`, `L = 64`, spot range 25 m.

**Terms.**
- **Flat (A)**: today's path, all dynamic instances culled one by one; it has no build.
- **Sorted leaves (C)**: the proposed hierarchy, with the `DynCull` bounds cache. **C without cache (Cn)**: C re-deriving bounds each frame. **Block bounds (B)**: GPU bounds per dynamic block, the measurement baseline.
- **Build**: the sum of the passes refresh, keys, scan, scatter, leaves (for B: its one bounds pass; A: 0).
- **Batches**: the sum of the cull::nodes and cull::instances passes over all view batches; given here as total minus build.
- **Total**: build + batches.
- **View sets**: "1" = one view; "5" = five views; "21 at 25 m" = 21 views with spot range 25 m; "21 at reach" = 21 views with spot range at full reach; "cap 8" = 21 views at 25 m with at most 8 views per batch, so 4 batches at 21 views (without cap all 21 views go in 2 batches).

**Table 1: total, median.** Column = option, cell = total (ms) of that option for the view set in the row.

| View set | A flat | B block bounds | C sorted leaves | Cn C without cache |
|---|---|---|---|---|
| 1 | 0.208 | 0.345 | 0.586 | 0.780 |
| 5 | 0.477 | 0.600 | 0.848 | 1.045 |
| 21 at 25 m | 0.525 | 0.656 | 0.868 | 1.065 |
| 21 at reach | 0.547 | 0.687 | 0.912 | 1.111 |
| 21 at 25 m, cap 8 | 0.780 | 0.892 | 0.911 | 1.139 |

**Table 2: total, p95.** Same layout as Table 1; the cell is the p95 of the total (ms).

| View set | A flat | B block bounds | C sorted leaves | Cn C without cache |
|---|---|---|---|---|
| 1 | 0.216 | 0.354 | 0.649 | 0.900 |
| 5 | 0.485 | 0.615 | 0.996 | 1.155 |
| 21 at 25 m | 0.538 | 0.671 | 1.089 | 1.172 |
| 21 at reach | 0.560 | 0.704 | 1.070 | 1.275 |
| 21 at 25 m, cap 8 | 0.792 | 0.915 | 1.071 | 1.242 |

**Table 3: C only, build and batches, median.** "C build" = median of the build (ms); "C batches" = C total minus C build (ms). The two columns add up to C's total in Table 1 (up to rounding).

| View set | C build | C batches |
|---|---|---|
| 1 | 0.384 | 0.202 |
| 5 | 0.380 | 0.468 |
| 21 at 25 m | 0.383 | 0.485 |
| 21 at reach | 0.383 | 0.529 |
| 21 at 25 m, cap 8 | 0.385 | 0.526 |

**Table 4: C only, passes of the build, 21 at 25 m.** Each row is one pass of C's build (ms); the "build" row is the whole build, which is not the sum of the p95 values.

| Pass | median | p95 |
|---|---|---|
| refresh | 0.061 | 0.092 |
| keys | 0.073 | 0.079 |
| scan | 0.061 | 0.061 |
| scatter | 0.044 | 0.045 |
| leaves | 0.143 | 0.384 |
| build (whole) | 0.383 | 0.640 |

**Where C's cull saving comes closest to its build.** Cases are listed with their deviation from the default configuration; "v21" = 21 views at 25 m, "cap 8" as above. Tables 5 and 6 list the same cases in the same order.

**Table 5: cull saving of C against A, median.** "A total" = flat total (A has no build, so this is all cull time); "C batches" = C total minus C build; "saving" = A total minus C batches. All ms.

| Case | A total | C batches | Saving |
|---|---|---|---|
| 1M, v21, cap 8 | 0.780 | 0.526 | 0.254 |
| 4M dynamic, v21 | 1.818 | 1.726 | 0.092 |
| 4M dynamic, v21, cap 8 | 2.769 | 1.861 | 0.908 |
| 4 096 cells, v21 (C at `b = 1`, `L = 32`) | 0.340 | 0.117 | 0.223 |
| crowd shape, v21 | 0.499 | 0.331 | 0.168 |
| 100K dynamic, v21, cap 8 | 0.193 | 0.167 | 0.026 |

**Note on the 4M v21 row.** 0.092 = A total (1.818) minus the sum of C's batch medians (the sum of the medians of the cull::nodes and cull::instances passes). C total minus C build gives 1.726 and a saving of 0.089 (1.818 - 1.729); the 0.003 ms difference is that a sum of medians is not the median of the sum. Either way the saving is far below the 2.134 ms build.

**Table 6: what C pays for that saving, median.** "Saving" is copied from Table 5; "C build" = median of C's build (ms) in the same case. The build is larger than the saving in every row.

| Case | Saving | C build |
|---|---|---|
| 1M, v21, cap 8 | 0.254 | 0.385 |
| 4M dynamic, v21 | 0.092 | 2.134 |
| 4M dynamic, v21, cap 8 | 0.908 | 2.150 |
| 4 096 cells, v21 (C at `b = 1`, `L = 32`) | 0.223 | 0.491 |
| crowd shape, v21 | 0.168 | 0.250 |
| 100K dynamic, v21, cap 8 | 0.026 | 0.100 |

**What it decides (rules of 20.10 applied).**
- **OC22 and OC25.** C is 65 % slower than flat at 21 views and 0.38 ms slower at 1 view, so flat stays the default and W15.9 is deferred. No row crosses the 10 % line (4M and cap 8 included), so no trigger count exists inside the measured range. C's cull saving is below its build cost on every view set and size, so F is not designed now.
- **Cache.** `DynCull` saves 0.197 ms at 1M, 50 % moving, 21 views (Cn 1.065 against C 0.868), above 0.02: kept if C is ever built.
- **OC24** (4M, 21 views; approximate amortised cost = (K-1) x refit-frame median + rebuild-frame p95, over K): vehicle rebuild 3.865; refit every 4 frames about 3.457 (saves about 0.41, growth 1.95x, under 2x: passes); every 8 about 3.403 (saves about 0.46; growth per repeat 1.969, 1.987, 2.001, median 1.987x, so only repeat 3 reaches 2.001x; the median of the repeats stays under 2x); every 16 growth 3.72x. Projectiles: growth 4.4x at every 4. Refit frames still cost 1.53 ms (refresh 0.40 plus leaves 1.13).
- **OC23.** At 128 m cells, fastest at 1M, 21 views: 64 cells b1 L32 (0.827; b2 L64 0.868), 4 096 cells b1 L32 (0.609); b1 at 128 m cells is 64 m sub-cells. Re-measured at 256 m cells (below): b2 L64 (64 m sub-cells) 0.837 beats b1 L32 0.916. Large movers against uniform C: 0.868 against 0.868, so no size bit.

**Caveats.**
- The leaves pass (0.14 ms at 1M, 1.13 ms at 4M) is a straightforward spike implementation. Even at cost 0 the build stays above the saving at 1M v21 (0.24 against 0.04) and at 4M cap 8 (0.99 against 0.91); halving the whole build would flip only 1M cap 8 and crowds.
- Refit rows mix frame types (refit frames and the periodic rebuild frame); the amortised figures assume median = refit frame and p95 = rebuild frame, so they are estimates.
- **Owner ruling (2026-12-20).** Flat stays the default, W15.9 is deferred, option F is not designed now (first thing to try if dynamic culling ever shows as a cost). If leaves are ever built: OC24 refit every 4 frames (confirmed 2026-12-20), OC23 64 m sub-cells (`b = 2` at the design's 256 m cells, leaf size back to the default 64), no size bit; `DynCull` is kept. See [design 20.13.0](gpu-driven-design.md#20130-rulings-2026-12-20).
- One GPU (RX 9070 XT); the RTX 4070 and RX 7600 re-measure of W15.9 is not done.

**Harness differs from the design.**
- Cells are 128 m, the design says 256 m (re-run at 256 m cells below, with one difference left). With 128 m cells, `b = 1` equals the design's 64 m sub-cells; the spike's default `b = 2` is 32 m sub-cells.
- Sub-cells are counted from the cell corner (corner origin).
- D (the number of cells the sort covers) = all grid cells, not only occupied or visible ones.
- Visible capacity = 1.5 x the frame-0 count + 4 096.
- The shapes crowd, stream and large (and their parameters) were chosen by the brief writer, not taken from the design.
- Refit rows mix frame types, so the amortised figures are estimates.

### Run (a3) at 256 m cells (2026-12-20)

**What changed against the section above.** The dynamic keys, the cell index, D and the segment capacity use 256 m cells (the design's size; spike option `--dyn-cell-m 256`, spike commit 81b20daa6). The same world is used. **Remaining difference:** the leaves' anchor cells (the node cells and the leaf shift) stay 128 m scene cells, so the leaf boxes are geometrically identical to the 128 m run; only the sort grouping changes. 84 runs, all exit 0, all 206 rows pass. A "C at 128 m" reference was measured in the same session, so the two cell sizes can be compared without session drift. Only the core configurations were re-run; the 4M, OC24 and crowd cases were not.

**What every number is.** Unit: ms of GPU time per frame. Statistic: median over 200 frames (50 warm-up) per repeat, then median over 3 repeats; "p95" is the same with the 95th percentile of the 200 frames; "spread" is the largest minus the smallest of the 3 repeat medians. Configuration unless a row says otherwise: 1M dynamic instances plus 900K static, 50 % moving, uniform, walking speed, 64 cells, `b = 2`, `L = 64`, spot range 25 m. A, B and Cn are at 256 m cells in their key and index use as far as they have any; "C at 256 m" and "C at 128 m" differ only in the cell size of the dynamic key. Terms as above. One GPU (RX 9070 XT) and 3 repeats are not statistically strong; differences under the spread are not shown.

**Table 7: total, median.** Column = option (and cell size), cell = total (ms) for the view set in the row.

| View set | A flat | B block bounds | C at 256 m | Cn at 256 m | C at 128 m (same session) |
|---|---|---|---|---|---|
| 1 | 0.207 | 0.347 | 0.551 | 0.766 | 0.568 |
| 5 | 0.473 | 0.597 | 0.821 | 1.034 | 0.827 |
| 21 at 25 m | 0.512 | 0.646 | 0.837 | 1.056 | 0.843 |
| 21 at reach | 0.529 | 0.691 | 0.881 | 1.099 | 0.889 |
| 21 at 25 m, cap 8 | 0.772 | 0.899 | 0.892 | 1.109 | 0.904 |

**Table 8: total, p95.** Same layout as Table 7; the cell is the p95 of the total (ms).

| View set | A flat | B block bounds | C at 256 m | Cn at 256 m | C at 128 m (same session) |
|---|---|---|---|---|---|
| 1 | 0.211 | 0.354 | 0.705 | 0.773 | 0.581 |
| 5 | 0.479 | 0.609 | 0.856 | 1.042 | 0.840 |
| 21 at 25 m | 0.519 | 0.657 | 0.870 | 1.066 | 0.907 |
| 21 at reach | 0.534 | 0.703 | 0.917 | 1.125 | 0.908 |
| 21 at 25 m, cap 8 | 0.785 | 0.922 | 1.021 | 1.133 | 0.926 |

**Table 9: C at 256 m, build and batches (median), and spread of the total.** "C build" = median of the build (ms); "C batches" = C total minus C build (ms); "spread, C at 256 m" and "spread, C at 128 m" = largest minus smallest of the 3 repeat medians of the total (ms), for the two cell sizes.

| View set | C build | C batches | spread, C at 256 m | spread, C at 128 m |
|---|---|---|---|---|
| 1 | 0.347 | 0.205 | 0.0003 | 0.0162 |
| 5 | 0.343 | 0.478 | 0.0009 | 0.0222 |
| 21 at 25 m | 0.346 | 0.491 | 0.0020 | 0.0163 |
| 21 at reach | 0.346 | 0.535 | 0.0022 | 0.0199 |
| 21 at 25 m, cap 8 | 0.349 | 0.543 | 0.0086 | 0.0327 |

**Table 10: passes of C's build, 21 at 25 m.** Each row is one pass (ms); "build (whole)" is the whole build, not the sum of the p95 values.

| Pass | median at 256 m | p95 at 256 m | median at 128 m | p95 at 128 m |
|---|---|---|---|---|
| refresh | 0.061 | 0.082 | 0.060 | 0.083 |
| keys | 0.070 | 0.074 | 0.069 | 0.074 |
| scan | 0.034 | 0.034 | 0.057 | 0.057 |
| scatter | 0.038 | 0.038 | 0.039 | 0.039 |
| leaves | 0.143 | 0.145 | 0.143 | 0.173 |
| build (whole) | 0.346 | 0.380 | 0.367 | 0.433 |

**Table 11: other C settings at 256 m cells, total (median), total (p95), build (median).** Each row is one configuration; ms.

| Configuration | total median | total p95 | build median |
|---|---|---|---|
| `b = 2`, `L = 64`, 1 view | 0.551 | 0.705 | 0.347 |
| `b = 1`, `L = 32`, 1 view | 0.616 | 0.638 | 0.388 |
| `b = 2`, `L = 64`, 21 at 25 m | 0.837 | 0.870 | 0.346 |
| `b = 1`, `L = 32`, 21 at 25 m | 0.916 | 0.954 | 0.389 |
| `b = 2`, `L = 64`, 4 096 cells, 21 at 25 m | 0.537 | 0.544 | 0.429 |

**What it shows.**
- **Flat still wins.** C at 256 m is above A on every view set (for example 0.837 against 0.512 at 21 at 25 m, 0.551 against 0.207 at 1 view); at cap 8 C is 0.892 against A 0.772. The verdict (flat default, W15.9 deferred) is unchanged. A at 4 096 cells was measured only in the (a3) session at 128 m cells (0.340, Table 5), so the 4 096-cell row has no same-session A.
- **256 m against 128 m.** C at 256 m is lower on all five view sets, by 0.006 to 0.016 ms. At 1 view the difference (0.0164) equals the spread at 128 m (0.0162); on the others it is below the spread at 128 m. Per-repeat wins were not checked here, so by the rule of 20.10 the 256 m cells are not shown to be faster. The visible change is the scan pass (0.034 against 0.057 ms): fewer cells to scan.
- **OC23.** At 256 m cells `b = 2`, `L = 64` (64 m sub-cells) beats `b = 1`, `L = 32` (0.837 against 0.916 at 21 at 25 m; 0.551 against 0.616 at 1 view), the reverse of the 128 m result. This is why the owner restated OC23 as "64 m sub-cells (`b = 2` at the design's 256 m cells)" with the leaf size back at the default 64 (2026-12-20).
- **Caveats.** 3 repeats, one GPU (RX 9070 XT); spreads of C at 256 m are small (0.0003 to 0.009 ms) but a single machine cannot show memory, bandwidth or scalability effects on other hardware. The leaves' anchor cells stay 128 m.

## Spike round b (2026-12-20)

Re-measure of two items of the threshold audit (design [18.15.0](gpu-driven-design.md#18150-rulings-2026-12-19)): item 1, the phase-mode key (OC11, 18.3), and item 2, the min/max sampler (C modifier) of OC13 (18.7). Same machine and build as the setup above (RX 9070 XT, RelWithDebInfo, 200 timed frames after 50 warm-up frames), but **9 repeats** per configuration instead of 3. Every row was exact against the CPU reference (all 216 runs exit 0). One GPU; 9 repeats are stronger than 3 but still one machine.

**Statistics used in both tables.** A repeat is one run of 200 timed frames; its value is the median of those frames. "Median" columns are the median of the 9 repeat medians. "Spread" is the largest minus the smallest of the 9 repeat medians. "Wins" counts the paired repeats (same repeat index) in which the second option was faster. "Faster" follows the measurement rule of the design (20.10): the option must win all 9 paired repeats and its median difference must exceed the larger of the two spreads; otherwise the cell shows "-".

### Item 1: phase-mode key against mixing the main view into the shadow batch (OC11 = B, two phases)

**Legend.**

| Column | What it is | Unit | Statistic | Configuration |
|---|---|---|---|---|
| View set | the views of the frame: 5 = main and 4 cascades; 21 = plus 16 spot lights; 32 = plus 27 spot lights; "25 m" = spot range 25 m (disjoint), "reach" = spot range about 2 % reach (overlapping) | views | - | main view far plane 558 m (scene extent) unless the row says "far 100 m" |
| Instances | instances in the scene | count | - | 1M rows: 900 K static in 64 cells, 100 K `noBlockCull` dynamic |
| Key total | GPU time of the whole cull for one frame with the phase-mode key: batch 1 = main phase 1, batch 2 = all shadow views, plus the retest step | ms per frame | median of 9 repeat medians | option B, two phases, cap 32 views, blocks of 256 |
| Mixed total | the same with the main view's phase 1 mixed into the shadow batch (one batch), plus the retest step | ms per frame | median of 9 repeat medians | as Key total |
| Spread key / mixed | spread of the 9 repeat medians of each column | ms | max minus min | as above |
| Wins mixed | paired repeats in which mixed was faster than key | of 9 | count | as above |
| Median diff | (key minus mixed) / key | % | median of the 9 paired repeats | as above |
| Faster | "mixed" if it wins all 9 and the median difference exceeds the larger spread | - | rule above | as above |

| View set | Instances | Key total | Mixed total | Spread key / mixed | Wins mixed | Median diff | Faster |
|---|---|---|---|---|---|---|---|
| 5 | 1M | 0.1487 | 0.1078 | 0.0024 / 0.0017 | 9 | 27.5 % | mixed |
| 21, 25 m | 1M | 0.1725 | 0.1342 | 0.0026 / 0.0017 | 9 | 22.2 % | mixed |
| 21, reach | 1M | 0.1834 | 0.1393 | 0.0030 / 0.0021 | 9 | 24.0 % | mixed |
| 32, 25 m | 1M | 0.1925 | 0.1568 | 0.0072 / 0.0017 | 9 | 18.5 % | mixed |
| 32, reach | 1M | 0.2124 | 0.1681 | 0.0012 / 0.0022 | 9 | 20.9 % | mixed |
| 21, 25 m | 4M | 0.8898 | 0.5725 | 0.0015 / 0.0028 | 9 | 35.7 % | mixed |
| 21, 25 m, main far 100 m | 1M | 0.1302 | 0.1111 | 0.0045 / 0.0042 | 9 | 14.7 % | mixed |

**Memory and bandwidth (repeat 1, counted frame).**

| Column | What it is | Unit | Configuration |
|---|---|---|---|
| Pair peak key / mixed | peak of the summed visible (instance, view) pairs alive in one step, at 20 B per pair | MB | same rows as above |
| Delta | mixed minus key | MB | - |
| Data read key / mixed | bytes the cull reads from the instance data in the frame | MB | - |
| Read change | (mixed minus key) / key | % | - |

| View set | Instances | Pair peak key / mixed | Delta | Data read key / mixed | Read change |
|---|---|---|---|---|---|
| 5 | 1M | 14.276 / 16.908 | +2.632 | 121.635 / 74.001 | -39.2 % |
| 21, 25 m | 1M | 14.380 / 17.012 | +2.632 | 121.635 / 74.001 | -39.2 % |
| 21, reach | 1M | 20.957 / 23.589 | +2.632 | 129.737 / 82.104 | -36.7 % |
| 32, 25 m | 1M | 14.450 / 17.082 | +2.632 | 122.985 / 75.352 | -38.7 % |
| 32, reach | 1M | 27.284 / 29.916 | +2.632 | 129.737 / 82.104 | -36.7 % |
| 21, 25 m | 4M | 57.540 / 66.747 | +9.207 | 493.423 / 302.885 | -38.6 % |
| 21, 25 m, main far 100 m | 1M | 14.380 / 14.466 | +0.086 | 81.040 / 63.115 | -22.1 % |

The occluded share of the main view's candidates (depth wall) was 45.7 % at 1M (242 509 candidates, 110 922 retest entries) and 52.5 % at 4M (969 288 candidates).

**Result.** Mixed won all 9 paired repeats beyond the spread on all 7 view sets, 14.7 to 35.7 %, including 4M and the 100 m main far plane. The pair-list peak grows by 2.6 MB at 1M and 9.2 MB at 4M; the data read falls by about 40 % at the default far plane. This replaces the first reading (0.040 ms saved against a 0.1 ms bar, 3 repeats, single phase). Not measurable here: the critical-path cost (Q8 below).

### Item 2: min/max sampler (OC13 C modifier)

**Legend.**

| Column | What it is | Unit | Statistic | Configuration |
|---|---|---|---|---|
| Size | depth target size | px | - | 2560 x 1440, 3840 x 2160, and the odd 1917 x 1077 |
| A | HZB build with 4 nearest samples per output texel (option A) | ms per frame | median of 9 repeat medians | two builds per frame, GPU time of both |
| A + C | the same build with one min/max-reduction sampler read per 2 x 2 | ms per frame | median of 9 repeat medians | as A |
| Spread A / A + C | spread of the 9 repeat medians of each column | ms | max minus min | as above |
| Wins A + C | paired repeats in which A + C was faster | of 9 | count | as above |
| Median diff | (A minus A + C) / A | % | median of the 9 paired repeats | as above |
| Faster | by the rule above | - | rule above | as above |

| Size | A | A + C | Spread A / A + C | Wins A + C | Median diff | Faster |
|---|---|---|---|---|---|---|
| 2560 x 1440 | 0.0616 | 0.0506 | 0.0180 / 0.0130 | 9 | 17.7 % | - |
| 3840 x 2160 | 0.0936 | 0.0774 | 0.0266 / 0.0209 | 9 | 17.3 % | - |
| 1917 x 1077 | 0.0488 | 0.0414 | 0.0152 / 0.0123 | 8 | 15.1 % | - |

**Clock-state note.** The GPU ran in two clock states in A and in A + C (clocks are only read, never set). The spreads above are that bimodality, not frame noise; for example the usual 1440p A build is 0.061 ms and the other state 0.079 ms. The strict spread rule therefore fails although A + C is faster in 26 of 27 paired repeats (8 of 9 at 1917 x 1077). Compared inside the same clock state, A + C is faster by about 15 to 17 % (0.007 to 0.016 ms per frame; 0.011 ms at 1440p, 0.016 ms at 4K). The owner's call compares runs within the same clock state, and this page says so; it is not the rule of 20.10 applied unchanged.

**Test side (occlusion test with C, item 1 harness).** Two-phase key, 21 views at 25 m, 1M instances; the test reads 4 nearest samples (4tap) or one min/max-reduction sample per 2 x 2 (minmax). Columns: total = all batches plus the retest step, ms per frame, median of 9 repeat medians; spread = max minus min of the repeat medians; wins = paired repeats where minmax was faster, of 9; median diff = (4tap minus minmax) / 4tap, median of the 9 paired repeats.

| Depth size | 4tap total | minmax total | Spread 4tap / minmax | Wins minmax | Median diff | Faster |
|---|---|---|---|---|---|---|
| 2560 x 1440 | 0.1728 | 0.1710 | 0.0017 / 0.0013 | 9 | 1.1 % | - |
| 3840 x 2160 | 0.1724 | 0.1710 | 0.0019 / 0.0032 | 8 | 0.8 % | - |

The gain on the test side is 0.002 ms and does not pass the rule.

### Where the round differs from the design (harness differences)

- **CPU depth wall.** The occluder wall is a CPU-generated depth image of the main view's extent (one full-width plane at the median view distance of the main view's candidates), not wall instances. Occluded share measured 45.7 % (1M) and 52.5 % (4M); the design assumes half.
- **No raster between the phases.** Both phases test the same HZB, built once before the loop and not timed; phase 2 reads every retest entry.
- **HZB size.** The test HZB is built from 2560 x 1440. The main view's own extent was not defined in run (a2).
- **Flat dynamic pool.** The 100 K dynamic instances are still `noBlockCull` (every one read once per batch), so mixing also saves the main view's re-read of them: the item 1 result is an upper bound for the dynamic share of the gain under OC22 = C leaves.
- **R32, not D32.** The build reads an `R32_SFLOAT` image, as run (b) did. The device query reports `R32_SFLOAT` and `D32_SFLOAT` both sampled, linear and min/max-filterable.
- **Host-sized retest dispatch.** The retest dispatch is sized from the host bound (the main view's candidate count); idle groups are timed, in key and mixed alike.
- **Flat wall makes the exactness of min/max trivial.** The wall depth is flat, so the min/max read and the 4-sample read agree by construction; the exactness check does not test the reduction on varied depth.
- **Main far plane.** The main view's default far plane is 558 m, the scene extent (earlier runs used 2000 m); one extra set uses 100 m, because the main view reaches much further than most local-light shadows.
- **Shadow lane not measured.** One queue, one submit per frame, passes in series: overlap with a separate shadow-culling lane and the critical path (Q8) cannot be seen.

### Owner rulings on the round (2026-12-20, for now)

- **Phase-mode key (OC11, 18.3, 18.14).** The main view is mixed into the shadow batch. Re-check once the real frame graph runs a separate shadow-culling lane. The result is an upper bound because the dynamic pool is flat.
- **OC13 C modifier.** Taken for the HZB build (compared within the same clock state, see the note). The test side stays 4-tap. Open check: the device needs `samplerFilterMinmax`; whether the ADR-0015 minimum spec guarantees it is not checked.

See [design 18.15.0](gpu-driven-design.md#18150-rulings-2026-12-19).
