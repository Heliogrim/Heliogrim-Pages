# GPU-Driven Spike Results (W15.8)

**Status**: <span class="hg-status summary">research</span>, measurements in progress, 2026-12-19. Numbers for the runs of [GPU-driven design 18.14](gpu-driven-design.md#1814-spike-candidates-for-w158-proposal). They feed the "for now" calls OC11 to OC21 (18.15) and W15.7. Every call decided on these numbers stays "for now", with its re-measure point in W15.2 on the baseline GPU.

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
- The phase-mode key stays: mixing the main view into the shadow batch saves 0.04 ms (0.192 to 0.152), below 0.1 ms.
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
- The C modifier saves 0.017 ms per frame at 4K on A, below 0.1 ms: not taken for the build. Its main saving is in the occlusion test, which this run does not have.
- D's gap between rounds is 0.0001 ms, far below 0.1 ms: B stays closed; its possible saving over D is nil here.
- **By the rule, OC13 moves from D to A for now.** The ruling stays D until the owner decides.

**What the numbers say (inference).** On RDNA4 the per-level chain is cheap: its small late dispatches cost little, and its full-resolution passes run at bandwidth. D's round 1 is a long tile program with 5 barriers and a per-thread level-0 reduce; a better tile program might close the gap, but it would have to win back 0.04 ms per build at 4K. The published NVIDIA numbers (18.15 OC13) do not carry over to this GPU.

**Not covered.** Phase 2 (`cull::retest` and its raster) and the occlusion test, so C's test-side saving is unmeasured.

**ASL gap.** Arrays of storage images do not compile (`ASL0057`, "type of binding does not fit its class"); the harness binds one image per level instead. Issue draft pending.
