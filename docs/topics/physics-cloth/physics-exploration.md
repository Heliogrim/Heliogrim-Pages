# Jolt Build Options and Job Bridge (Exploration)

**Status**: <span class="hg-status exploration">exploration</span>. Nothing here is decided except where an owner ruling is named. This page reports the spike W34.0 on the [work page](work.md) (written 2026-12-18, updated 2026-12-19 with round 2): what `JPH_DOUBLE_PRECISION` and `CROSS_PLATFORM_DETERMINISTIC` cost, and whether Jolt's `JobSystem` can run on the engine's fiber scheduler. Round 1 numbers come from the quiet window of the measurement machine (section 4). Round 2 corrected the job bridge numbers (section 7: the round 1 bridge benchmark was wrong) and added scaling over body counts and distances (section 14). The owner ruled on precision ranges and on the job system on 2026-12-19 (section 2.1). Two ADR drafts (section 12) carry those rulings; the W34.1 design takes the findings in section 8, and section 16 lists the open items.

**Origin**: the spike ran on the engine branch `explore/jolt-spike`. Raw results are in the engine working tree under `.superpowers/research/2026-12-17-jolt-spike/`; this site holds the tables that carry each claim, and the result folder is named where rows are left out.

## 1. The question

W34.0 decides two Jolt build options before the W34.1 wrapper is written, and prototypes the job bridge:

1. What does `JPH_DOUBLE_PRECISION` cost against the float build (step time, query cost, memory)?
2. What does `CROSS_PLATFORM_DETERMINISTIC` cost, and how does it interact with FMA contraction, which W07.1 ruling C8 allows on purpose?
3. Can Jolt's `JobSystem` run on the engine's fiber scheduler (`FiberJobSystem`) instead of Jolt's own `JobSystemThreadPool`, and what does that cost?

## 2. Settled rulings the work stayed inside

- Q34.1 default: accept double precision at or below 10% measured cost ([work decisions](work.md#decisions-2026-11-09)).
- Q07.2 and W07.1 option E: a physics origin parameter and per-project Jolt precision ([large-world work](../render-graph-gpu-driven/work.md), [large-world design](../render-graph-gpu-driven/large-world-design.md)).
- W07.1 ruling C8: fused multiply-add is allowed deliberately ([large-world design 13](../render-graph-gpu-driven/large-world-design.md#13-determinism-and-contraction-decided-call-8-c)).
- Q34.2: adaptive body tiers; nothing here blocks a tier switch.
- Q34.3: split builds per role.
- Engine-loop physics rulings 5.2k ([engine loop exploration](../engine-loop/engine-loop-exploration.md#52k-physics-events-proposal-and-research-2026-11-16)).

No conflict with a settled ruling was found.

### 2.1 Owner rulings of 2026-12-19

Both rulings were given after the round 2 numbers (sections 7 and 14) were shown to the owner.

1. **Job system.** Jolt runs on the engine's fiber job system, not on Jolt's own thread pool, with a physics width (the maximum concurrency reported to Jolt) set by the engine. Once the bridge is embedded in the real engine loop, it is re-checked under real scene load with the engine profiler or external profilers.
2. **Precision ranges.** Float is good for close-range games, up to about 5 km from the physics origin. That figure is Jolt's documentation; our own measurement was correct at 10 km and broken at 100 km. Double is good up to about 1,000 km. Beyond that, a physics origin per region is required. The double limit is not a limit of double precision: Jolt's broad phase stays in float in double builds, so false pairs and cost grow with distance. That is a cost slope; correctness is unaffected. Jolt's broad phase is not patched.

Q34.1 ("accept `JPH_DOUBLE_PRECISION` if measured cost at or below 10%") is met at scale (section 14). Precision remains a per-project choice (large-world ruling W07.1).

A later scheduler topic, not part of the bridge: worker stickiness for cache locality (NUMA and cache domains).

## 3. Method

- A standalone bench `spike/jolt-bench/` on `explore/jolt-spike` builds the vendored Jolt 5.5.0 once per variant as a static library with Jolt's own CMake options, plus one bench executable per variant.
- Six variants: `f-fma`, `f-nofma`, `f-det`, `d-fma`, `d-nofma`, `d-det` (`f` is float, `d` is double positions). "Deterministic with FMA" cannot be built: Jolt's CMake adds `-mfma` and `JPH_USE_FMADD` only when `CROSS_PLATFORM_DETERMINISTIC` is off.
- Flags, identical for all variants: RelWithDebInfo, `/O2 /Ob2 /Zi /DNDEBUG /fp:except- -mavx2 /GR-`, no LTO, profiler and debug renderer off. The only differences are `-DJPH_DOUBLE_PRECISION` (`d-*`), `-mfma -DJPH_USE_FMADD` (`*-fma`) and `-DJPH_CROSS_PLATFORM_DETERMINISTIC` (`*-det`). Raw compile lines: `matrix/flags-<variant>.txt`.
- The engine's own Jolt build differs: it links Jolt as a shared library, and its vendor target uses `/Ob1` in RelWithDebInfo. FP and ISA flags and the `JPH_*` defines match `f-fma`. DLL call cost and `/Ob1` are not in these numbers.
- Scenes, fixed seed 1234, 60 Hz, one collision step, 120 warm-up steps, 600 measured steps:
    - **S1 pile**: 4096 dynamic bodies (boxes, spheres, capsules, convex hulls) fall into a walled pit.
    - **S2 static-heavy**: 50,000 static and 2,000 dynamic bodies; per step 10,000 raycasts and 1,000 shape casts, run serially on the calling thread and timed separately.
    - **S3**: S1 translated to 10 km, 100 km and 1000 km from the origin, with correctness measures.
    - **S4**: 500 `CharacterVirtual` on a static scene, updated serially on the calling thread. The physics step of this scene is nearly empty; only the per-character time counts.
- Scene identity: the scene builders compile with FP contraction off and hash their input positions and rotations. That hash is identical across all six variants in every cell, so every variant simulates the same scene.
- Threads: 8 (7 pool threads and the caller) for the matrix, the same for every variant. The deciding pair also ran at 1 and 12 threads.
- Per run: step time p50, p95, p99 and mean (wall clock), process CPU time per measured step, query and character timings, live heap after build, peak live heap, peak working set, a state hash of all body transforms after the last step, and how many cores other processes used.
- Comparison: all variants of a cell run back to back in one round, and the order rotates per round. Cost is the per-round ratio `variant / baseline - 1`; the table shows the median over rounds and the full range (min..max). At 5 rounds the full range is the 94% interval for the median (88% at 4 rounds). A range of the second lowest to the second highest round covers only 62.5% at 5 rounds, so this page does not use it.
- Decision metric, fixed before the numbers were read: the deciding pair `d-fma` against `f-fma`. The 10% rule must hold on step p50 of S1 at the origin and of S2. Ray, shape cast and character cost are reported per metric. Double at 10, 100 and 1000 km against float at the origin must also stay within 10%. Memory is reported and is not part of the rule.

## 4. Machine and conditions

- AMD Ryzen 9 5900X (12 cores, 24 threads), 64 GB RAM, Windows 11, clang-cl 22.1.3, Ninja, power plan "high performance".
- The machine was shared. Until about 02:00 a second, unrelated job used between 1 and 18 cores (typically about 8). The first matrix (`matrix-v1/`) was discarded for timing. Countermeasures: the bench ran at high priority class, each run read the foreign CPU use, ratios are paired per round, and more rounds were taken. From about 02:00 the machine was quiet (foreign use 0.2 to 0.7 cores).
- The quiet 8-thread matrix (`matrix2/`, 5 rounds, one seed) had a foreign CPU use median of 0.33 cores (max 1.8). The 1-thread and 12-thread pairs ran with a foreign median of 0.4 to 0.7 and 0.2 to 0.7 cores.
- Single runs with about one foreign core active were up to 25% slow, and CPU time per step turned out no more robust than wall-clock time.
- Unpaired "vs base" columns in the generated `summary.md` files mix load regimes; only the paired ratios count, and this page uses only those for comparisons.
- Round 2 ran on a machine that was not quiet at any time. Its conditions are in section 15.

## 5. Results

### 5.1 Results that do not depend on timing

Source: `matrix2/summary.md` T7 (the same values hold in `matrix-v1/` and `matrix-pair/`).

- Run-to-run determinism: every variant produced one state hash per cell over all rounds at 8 threads.
- `*-nofma` and `*-det` produce the same state hash in every cell, and `*-fma` differs from both:

| Cell (S1, origin) | `f-fma` | `f-nofma` | `f-det` | `d-fma` | `d-nofma` | `d-det` |
|---|---|---|---|---|---|---|
| state hash | `145eceacdba211e4` | `0496f503d381f7d1` | `0496f503d381f7d1` | `88b93a0221a65cc7` | `019898219a8ab344` | `019898219a8ab344` |

- On this compiler and CPU the deterministic option changes no simulation result against FMA off. FMA contraction does.
- Why: under clang-cl the deterministic option adds neither `-ffp-contract=off` nor `/fp:precise`. Jolt's CMake sets those in its non-MSVC and cl-only branches, and `Core.h:600-603` makes `JPH_PRECISE_MATH_ON` a no-op when the deterministic define is set. So `*-det` differs from `*-nofma` by the define only.
- Cross-platform determinism itself was not checked. It needs a second platform or compiler (W34.4).

### 5.2 Q34.1: cost of double precision

Deciding pair `d-fma` against `f-fma`, step p50, ratio per round, median over rounds, full range in brackets. Sources: `verdict-all.md` (8 threads, quiet), `verdict-pair-t1.md`, `verdict-pair-t12.md`, `verdict-seeds.md`, `verdict-pair-t8.md`.

| Run | Rounds | S1 step, origin | S2 step | Raycast p50 | Shape cast p50 | Character p50 |
|---|---|---|---|---|---|---|
| 8 threads, quiet, seed 1234 | 5 | +1.4% (-0.4..+2.0) | -0.0% (-1.6..+1.3) | +1.6% (-3.0..+3.9) | +0.2% (-13.3..+31.3) | +0.8% (-1.5..+1.3) |
| 1 thread | 5 | +5.3% (+1.6..+9.5) | +0.5% (-5.7..+11.1) | +2.3% (-3.8..+9.1) | +0.9% (-4.2..+7.9) | -0.3% (-31.3..+0.9) |
| 12 threads | 4 | +1.2% (+0.3..+3.1) | +2.7% (+0.4..+9.2) | +1.3% (-0.7..+2.4) | +0.6% (-0.1..+4.2) | +1.3% (-0.2..+1.9) |
| 8 threads, seeds 2 to 4 | 9 | +0.6% (-3.4..+5.7) | -0.6% (-2.5..+0.7) | +0.3% (-1.8..+1.4) | -0.3% (-21.7..+0.3) | +0.8% (-5.8..+2.4) |
| 8 threads, loaded | 20 | -1.8% (-43.4..+86.8) | +0.3% (-29.4..+9.4) | +0.7% (-28.0..+4.0) | -0.1% (-28.7..+15.9) | +1.2% (-25.8..+47.6) |

Reading the table:

- Origin step p50 (absolute, 8 threads, quiet): S1 5.3553 ms for `d-fma` against 5.2936 ms for `f-fma`; S2 0.9701 ms against 0.9679 ms (`matrix2/summary.md` T1).
- The loaded 8-thread rounds (`verdict-pair-t8.md`, 20 rounds, a foreign median of 6.1 to 8.1 cores) have per-round noise of tens of percent. They do not contradict the quiet rounds and are reported as noise, not as evidence.
- The seed check runs the deciding pair on seeds 2 to 4 at 8 threads, 9 rounds. Its S1 and S2 medians stay within 1% of float.
- One quiet round exceeded 10% on a rule metric: S2 at 1 thread, +11.1% (3.904 against 3.514 ms). The highest single-thread S1 round is +9.5%. The medians are far below the limit.
- The weakest point of this table is the single-thread row (5 rounds, one seed). The follow-up in section 13 repeats it on three more seeds: S1 +1.4%, S2 -1.0%, no round above 10%.

### 5.3 Determinism option and FMA

Deterministic option against FMA off, same simulation results, step p50, 8 threads, 5 rounds (`verdict-det-f.md`, `verdict-det-d.md`):

| Pair | S1, origin | S2 |
|---|---|---|
| `f-det` against `f-nofma` | -0.2% (-2.7..+4.0) | -0.8% (-1.2..+2.0) |
| `d-det` against `d-nofma` | +0.2% (-1.1..+4.1) | +0.4% (-0.2..+0.8) |

Variants without FMA against `f-fma`, step p50, 8 threads, 5 rounds (`verdict-all.md`):

| Variant against `f-fma` | S1, origin | S2 |
|---|---|---|
| `f-nofma` | +1.5% (-0.7..+4.3) | +0.7% (-1.8..+1.6) |
| `f-det` | +1.3% (-0.3..+5.4) | +0.6% (-2.1..+2.7) |
| `d-nofma` | +2.2% (+0.4..+3.0) | +0.3% (-1.4..+1.0) |
| `d-det` | +2.4% (+0.1..+5.6) | +1.0% (-1.4..+1.7) |

- The option has no measurable cost beyond FMA off.
- FMA off costs about 1% on the pile (float +1.5%, range -0.7 to +4.3; double +0.8%). That is at the 5-round noise floor (the float A/A spread is 2.2%) and cannot be separated from the changed trajectory. On S2 it costs under 1%.
- The deterministic option forces FMA off. Against the engine's current build (FMA on) it therefore costs that 1% and changes results.
- Against W07.1 ruling C8 (FMA contraction allowed on purpose) there is no conflict. The finding to carry forward: FMA changes Jolt's results, so a build with FMA is deterministic run to run on one binary and one CPU class, and not across FMA and non-FMA builds. Whether results match across platforms is unmeasured.
- Risk: on clang-cl the deterministic option does not switch contraction off by itself. If cross-platform determinism is ever required, the engine's own flags must be checked on every compiler (W34.4), not assumed from the Jolt option.

### 5.4 Memory

Source: `matrix2/summary.md` T5 (MiB, median over runs).

| Scene | Variant | `sizeof(Body)` | `sizeof(RVec3)` | Live after build | Peak live | Peak working set | Working set vs `f-fma` |
|---|---|---|---|---|---|---|---|
| S1 | `f-fma` | 128 | 16 | 67.7 | 68.1 | 30.9 | +0.0% |
| S1 | `d-fma` | 160 | 32 | 68.0 | 68.5 | 31.8 | +2.9% |
| S2 | `f-fma` | 128 | 16 | 82.9 | 83.7 | 36.7 | +0.0% |
| S2 | `d-fma` | 160 | 32 | 86.1 | 86.9 | 41.9 | +14.1% |
| S4 | `f-fma` | 128 | 16 | 67.7 | 91.8 | 28.4 | +0.0% |
| S4 | `d-fma` | 160 | 32 | 67.8 | 91.8 | 28.4 | +0.0% |

- `sizeof(Body)` grows from 128 to 160 bytes and `RVec3` from 16 to 32 bytes.
- Peak live heap for S2 is +3.9%.
- About 68 MiB of the live heap is Jolt's pre-allocation for the configured 65,536 body slots, most of it untouched.
- The determinism and FMA variants do not change memory.

### 5.5 Large-world correctness and cost

**What the baseline is.** S1 at the origin stands in for a rebased float world, because a rebased float world always simulates near its origin. This is the best case of rebasing. Not included: the cost of rebasing itself, and bodies that sit up to a cell radius away from the origin. Rebasing was not implemented. The data show that un-rebased float fails; they do not show that rebasing works.

Correctness, S1 pile, last 300 measured steps, median over runs (`matrix2/summary.md` T6):

| Distance | Variant | Max penetration (m) | p99 penetration (m) | Bodies fell through | NaN |
|---|---|---|---|---|---|
| 0 km | `f-fma` | 0.2616 | 0.0232 | 0 | 0 |
| 0 km | `d-fma` | 0.2599 | 0.0232 | 0 | 0 |
| 10 km | `f-fma` | 0.2650 | 0.0401 | 0 | 0 |
| 10 km | `d-fma` | 0.2785 | 0.0228 | 0 | 0 |
| 100 km | `f-fma` | 0.8477 | 0.2701 | 0 | 0 |
| 100 km | `d-fma` | 0.4451 | 0.0234 | 0 | 0 |
| 1000 km | `f-fma` | 1.1658 | 0.8192 | 3 | 0 |
| 1000 km | `d-fma` | 0.2544 | 0.0237 | 0 | 0 |

- Float degrades already at 10 km: p99 penetration 0.040 to 0.046 m against 0.023 m at the origin, and step time +4.6% (8 threads) or +10.0% (1 thread) against float at the origin.
- At 100 km float has a p99 penetration of 0.27 m (about twelve times the origin value). At 1000 km the p99 value 0.8192 m is the histogram ceiling of the bench: read it as at least 0.82 m. Float drift numbers at 1000 km are quantised to 0.0625 m, the float spacing at that distance.
- The `f-fma` run lost 3 bodies through the floor at 1000 km on seed 1234. Over the seed check, `f-fma` at 1000 km lost bodies on seed 1234 (3), seed 2 (7) and seed 4 (8), and none on seed 3. `d-fma` lost none on any seed. No NaN anywhere.
- Double is not perfect off the origin. Its maximum penetration is 0.44 to 0.54 m in 4 of 12 off-origin cells, against 0.27 m or less at the origin. The p99 value is unchanged at 0.023 to 0.025 m.

Step time against `f-fma` at the origin, same round, S1, 8 threads, 5 rounds (`matrix2/summary.md` T0):

| Distance | `f-fma` | `d-fma` |
|---|---|---|
| 10 km | +4.6% (+3.8..+5.4) | -0.5% (-4.2..+2.5) |
| 100 km | +109.5% (+104.3..+115.4) | -2.7% (-3.0..-1.0) |
| 1000 km | +63.9% (+62.2..+64.6) | +1.8% (+0.5..+3.1) |

Absolute S1 step p50 (ms), 8 threads, quiet (`matrix2/summary.md` T1): `f-fma` 5.2936 at 0 km, 5.5198 at 10 km, 11.0028 at 100 km, 8.6617 at 1000 km; `d-fma` 5.3553 at 0 km, 5.2628 at 10 km, 5.1574 at 100 km, 5.3953 at 1000 km. Float gets slower far from the origin because its jitter keeps contacts alive.

Origin step p50 of all six variants (`matrix2/summary.md` T1, p50 over runs in ms, range over runs in brackets; the ratio is the paired median against `f-fma` from `verdict-all.md`):

| Scene | Variant | p50 (ms) | Paired vs `f-fma` |
|---|---|---|---|
| S1 | `f-fma` | 5.2936 (5.2521..5.3651) | base |
| S1 | `f-nofma` | 5.3975 (5.3207..5.5238) | +1.5% |
| S1 | `f-det` | 5.3737 (5.3279..5.5345) | +1.3% |
| S1 | `d-fma` | 5.3553 (5.3425..5.3992) | +1.4% |
| S1 | `d-nofma` | 5.3934 (5.3824..5.4512) | +2.2% |
| S1 | `d-det` | 5.3979 (5.3701..5.6179) | +2.4% |
| S2 | `f-fma` | 0.9679 (0.9609..0.9855) | base |
| S2 | `f-nofma` | 0.9752 (0.9680..0.9826) | +0.7% |
| S2 | `f-det` | 0.9728 (0.9635..0.9919) | +0.6% |
| S2 | `d-fma` | 0.9701 (0.9677..0.9822) | -0.0% |
| S2 | `d-nofma` | 0.9720 (0.9706..0.9735) | +0.3% |
| S2 | `d-det` | 0.9743 (0.9707..0.9816) | +1.0% |

Double far from the origin against float at the origin, by thread count:

- 8 threads: within 3% (-0.5%, -2.7% and +1.8% at 10, 100 and 1000 km). This is the table above.
- 1 thread: +0.6%, +0.2% and +8.2%. The 1000 km rounds range from +5.7% to +12.9%, which is inconclusive under the rule fixed before the run. The follow-up in section 13 (12 rounds, three more seeds) gives +3.7% at 1000 km and closes this point inside the limit.
- 12 threads: not established. The values are +10.7%, +9.5% and +9.8%. Six of the twelve off-origin double rows there ran about 20% slow with an identical state hash while about one foreign core was active. This stays an open point, not a pass.

## 6. Verdict per question

**Question 1, `JPH_DOUBLE_PRECISION` (Q34.1).** By the 10% rule: accept. Rule metrics (step p50, S1 at the origin and S2): +1.4% and -0.0% at 8 threads, +5.3% and +0.5% at 1 thread, +1.2% and +2.7% at 12 threads. Queries and characters stay within 3% on the medians. Memory is +0% to +14% peak working set. The rule has a caveat: one quiet round exceeded 10% (section 5.2), the 12-thread off-origin point is open, and the first single-thread run rests on 5 rounds of one seed. The follow-up on three more seeds (section 13) gives +1.4% and -1.0% at 1 thread with no round above 10%. The verdict is a spike result for this hardware, clang-cl, AVX2, a static library, Jolt 5.5.0 and four scenes.

**Question 2, `CROSS_PLATFORM_DETERMINISTIC` and FMA.** The option costs nothing measurable beyond turning FMA off (about 1% on the pile, at the noise floor), and on clang-cl it changes no result against FMA off. Its determinism claim was not tested on a second platform. No conflict with C8.

**Question 3, job bridge.** Yes, the bridge runs a full `PhysicsSystem::Update` with the same state hash as the thread pool. The round 1 reading (6 to 8% slower idle, 2 to 2.4 times slower on short steps under background load, cause not found) was wrong: the benchmark ran the bridge on the scheduler's interactive lane (section 7.2). On the frame lane the bridge is level with the thread pool at equal thread budgets and at matched background splits, and faster than a thread pool under real oversaturation. It is slower unloaded on 24 workers (+3 to 30%, cause not found), the automatic frame reserve leaves background work one worker on small worker counts, and steps stall for 6 to 40 ms when the physics width equals the hardware thread count (section 7). The owner ruled for the fiber job system on 2026-12-19 (section 2.1).

**Q34.1 by the 10% rule:** accept double where a project needs the range. The owner ruled on 2026-12-19 that Q34.1 is met at scale and that precision stays a per-project choice, with float to about 5 km, double to about 1,000 km and a physics origin per region beyond that (sections 2.1 and 14).

## 7. Job bridge: design sketch and numbers

Code: `src/Engine.Physics/FiberJobSystem.{hpp,cpp}`, tests `src/Engine.Physics.Test/FiberJobSystem.cpp`, benchmark `src/Engine.Physics.Test/FiberJobSystemBenchmark.cpp` (commit "feat(physics): prototype fiber job system for jolt" on `explore/jolt-spike`). It is not wired into `PhysicsTickStage`; that is W34.1.

### 7.1 Design

- `FiberJobSystem final : JPH::JobSystem`. Every Jolt job is one scheduler task (`task::make_task` and `Scheduler::exec`).
- **Lane.** The constructor takes a lane request and stores it unresolved. `Scheduler::exec` resolves it per job, in the context that queues the job. With `Lane::eInherit` a frame stage that steps the world gets frame work, and any other caller gets its own lane. Reason: only the pipeline and boosts may create frame work ([lanes](../../systems/scheduler/lanes.md)). A system constructed on a plain thread at engine init would otherwise keep the interactive lane for good. The first version fixed the lane at construction and was changed after validation.
- **Barrier.** One `JoinCounter` per barrier, re-armed after each wait. `AddJob` adds to the counter, then calls Jolt's `SetBarrier`, and undoes the add if the job had already finished. `WaitForJobs` parks the calling fiber on the counter. The waiter does not run jobs itself, and no worker blocks on an OS primitive. On a plain (non-fiber) thread the wait blocks that thread.
- Jolt 5.5.0 adds the jobs of all collision steps of an `Update` to one barrier and waits once per `Update`, so the park and wake cost is paid once per step call.
- **Lifetime.** A second `JoinCounter` counts the jobs alive, and the destructor waits for it. The system must be destroyed before the scheduler stops. Workers exit on the interrupt flag without draining their queues, so a system that outlives the scheduler waits forever.
- **Fatal paths.** An exhausted job pool, an exhausted barrier pool, and a job pool size that is not a power of two (a `FixedSizeFreeList` requirement of Jolt) all go to `::hg::panic`. Jolt's own pool waits and retries on exhaustion; the bridge deviates on purpose.
- **Caller contract.** Call `Update` and `WaitForJobs` from a fiber or a plain thread, never from an affine thread (`Signal::wait` asserts that). After `WaitForJobs` the caller may resume on another worker. This is safe while Jolt's profiler is compiled out, because the profiler keeps thread-local state.
- No new synchronisation primitive was added (`JoinCounter` and `Signal` only), so the `verifying-concurrency` workflow was not triggered. One memory-ordering fix came from review: Jolt publishes the barrier pointer with relaxed ordering, so a fence pair orders the counter add before the job's done. It matters on ARM64 and generates no code on x86.
- Tests (8 in round 1, 9 after round 2 with `MaxConcurrencyFollowsCap`; all pass): barrier completion from a plain thread and from a fiber, barrier reuse, nested job creation, dependency order, a job already finished when added, destruction with jobs queued, and a full `PhysicsSystem::Update` on a fiber whose state hash equals the thread-pool result.
- Results are identical: the state hash after S1 and S2 is the same for the fiber bridge, Jolt's thread pool and the standalone bench.
- **Width (round 2).** The constructor takes an optional `maxConcurrency_` (default 0, no cap; commit `c4d179d07`). `GetMaxConcurrency` reports that cap to Jolt instead of the worker count, and Jolt sizes its job fan-out from it (section 7.4).

### 7.2 Correction: the round 1 bridge numbers were taken on the wrong lane

Round 1 of this page reported the bridge as 6 to 8% slower idle and 2 to 2.4 times slower on short steps under background load, and named a "scheduler wake defect, cause not found". Both readings were wrong, and the numbers that carried them are removed from this page.

- **What was wrong.** The benchmark submitted its step loop from a plain gtest thread as a frame-lane task. `resolveLane` (`src/Engine.Scheduler/Lane.cpp`) demotes a frame or inherit request made from a plain thread to the interactive lane, because only the pipeline and boosts may create frame work. So the step loop and every Jolt job (the lane is inherited) ran on the interactive lane: a lower lane, capped at workers minus the frame reserve, queued behind frame work and sharing its cap with the background load. All fiber-bridge numbers of round 1 describe physics on the interactive lane.
- **Evidence.** In the interactive-lane run (`bridge-m-interactive/`) a reserve of 7 gave a parallelism of 0.99 and a step of 3.86 ms even with no load, with the wake fix on or off. Each step had 34 wakes and 34 empty wakes: woken workers were capped off the lower lanes and found nothing to do.
- **There is no scheduler pickup defect.** The wake path works as designed. The first frame-lane samples (one run each, a machine with about 10 foreign cores) put the bridge at a parallelism of 6.3 under load and level with the thread pool.
- **The bridge itself was fine.** In the engine, physics runs inside a pipeline stage, which is real frame work, and `eInherit` resolves to the frame lane there.
- **Fix.** The benchmark submits the step loop with `Scheduler::execResolved`, as `CompositeSlot.cpp` does (commit `1ebfead64` on `explore/jolt-spike`). All numbers below are frame-lane numbers.

Definitions used in the tables below, from the report headers: one run is one process with 120 warm-up steps and 600 measured steps, and the table value is the p50 of the run's measured steps, taken as the median over repetitions. `start wait` is the time from a job being queued to a thread starting it, summed over the jobs of one step. `Parallelism` is the summed job run time divided by the time the stepping thread waited for the jobs. `Background` is the throughput of the synthetic background load in millions of load iterations per second. The load is 64 background-lane tasks that do a short piece of arithmetic and call `checkpoint()`. "Pool" is Jolt's `JobSystemThreadPool`; "workers + threads" is scheduler workers plus Jolt pool threads. In pool mode the stepping task is a frame task on one of the scheduler workers, and that worker is Jolt's calling thread (confirmed in section 7.7).

### 7.3 Thread-budget matrix

**Comparison rule (owner, 2026-12-19).** A fiber against thread-pool comparison needs equal thread budgets and real oversaturation, for example 20 workers and 8 Jolt threads on 24 hardware threads. 8 workers and 8 Jolt threads on 24 hardware threads has spare capacity and proves nothing, because the thread pool can always run on cores that nobody else wants. The first matrix (`bridge-f`, 8 workers + 8 threads against 8 workers) was stopped for this reason; its partial rows are side data and are not used.

Configurations of `bridge-b` (3 repetitions per cell, 64 load tasks, S1 pile and S2 static-heavy, idle and loaded, host with 24 hardware threads). Step p50 in ms, median over repetitions; ratio is fiber divided by pool; background in M/s (pool / fiber):

| Config | Pool workers + threads | Fiber workers | Budget | S1 idle | S1 loaded | S2 idle | S2 loaded | S1 background |
|---|---|---|---|---|---|---|---|---|
| `t16` | 8 + 8 | 16 | spare capacity | 5.776 / 7.186 (1.24) | 9.219 / 7.199 (0.78) | 0.924 / 0.970 (1.05) | 1.297 / 1.002 (0.77) | 145.4 / 9.7 |
| `t24` | 16 + 8 | 24 | machine full | 5.778 / 7.274 (1.26) | 9.414 / 7.114 (0.76) | 0.929 / 0.961 (1.03) | 1.354 / 0.957 (0.71) | 293.7 / 10.0 |
| `t28` | 20 + 8 | 24 | oversaturated | 5.787 / 7.255 (1.25) | 12.846 / 7.268 (0.57) | 0.923 / 0.958 (1.04) | 1.418 / 0.974 (0.69) | 353.2 / 9.7 |
| `t28-eq` | 20 + 8 | 28 | oversaturated, equal threads | 5.843 / 8.173 (1.40) | 12.400 / 8.273 (0.67) | 0.920 / 1.001 (1.09) | 1.424 / 1.013 (0.71) | 353.2 / 9.6 |

What each configuration shows:

- `t16` has spare capacity and proves nothing (ruling 4). `t24` fills the machine without oversaturating it. `t28` and `t28-eq` are the valid oversaturated rows: the thread pool degrades under load (S1 5.8 to 12.4 ms and more), and the fiber step does not move.
- **Do not read the loaded fiber rows as a win.** The fiber side did not move because its background work got about one worker (background 9.6 to 21 M/s against 145 to 353 on the pool side, a ratio of 0.03 to 0.15). The step time is faster partly because the load was starved (section 7.4).
- Idle, the fiber side with 16 or more workers is 3 to 9% slower on S2 and 24 to 40% slower on S1 than the pool with 8 threads. Part of that is the unloaded gap (section 7.6).
- Without load the step time of the fiber side grows with the worker count (S1: 7.19 ms at 16, 7.27 at 24, 8.17 at 28 workers) because Jolt's job count follows the worker count (50 jobs at 8, 90 at 16, 130 at 24, 150 at 28; the pool case always has 50).
- The frame roll (`t24-noroll`: the benchmark does not roll frames, the engine does) made no difference. The guess that the reserve stayed high because frames were never rolled was wrong.

**Equal thread count, no load** (`bridge-c`, pool threads equal to fiber workers; step p50 in ms, pool / fiber): 8 threads S1 7.963 / 8.213 and S2 1.053 / 1.116; 12 threads 7.140 / 7.541 and 0.870 / 0.951; 16 threads 6.762 / 7.117 and 0.791 / 0.901; 24 threads 6.748 / 7.249 and 0.774 / 0.925. The bridge costs 3 to 7% on S1 and 6 to 20% on S2, rising with the thread count. Jolt gains little past 12 threads. The pool baseline drifted during this block (section 15), so cross-block comparisons of pool S1 rows are unreliable.

**Two prototype scheduler commits earned nothing.** The wake fix (`fd2b21b1c`) and the early end of a background slice (`8b7ba9a01`) were tested on the frame lane in `bridge-b` (`t24-wake0`, `t24-yield50`). With the wake fix off, the start wait sum rose from 150 to 680..1050 us per step and wakes from push fell from 120 to 16 per step, but the step p50 was not worse (S2 0.90 against 0.96 ms, S1 7.16 against 7.27 ms). An early slice end of 50 us gave no step gain and changed background throughput (S2 26.2 against 20.4 M/s, S1 8.3 against 10.0). Both commits are recommended for removal; the owner has not ruled.

### 7.4 Physics width, automatic reserve and the cap

- **Why the cap exists.** The automatic frame reserve is the highest frame-job peak of its window, clamped to workers minus 1 (`targetReserve`, `Process/Schedule.cpp`). Lower lanes are capped at workers minus the reserve, at least 1. The bridge reported the worker count to Jolt, so Jolt fanned out to every worker, the frame peak reached workers minus 1, and background work got one worker whatever the worker count (background about 21 M/s on S2 and 10 on S1 at 8, 16, 24 and 28 workers; the pool side got 145 at 8, 292 at 16 and 353 at 20 workers). The reserve is read from the scheduler code; the arithmetic matches the measured throughput.
- **The cap.** `FiberJobSystem(..., maxConcurrency_)` (commit `c4d179d07`) limits what `GetMaxConcurrency` reports. The benchmark switch is `HG_BRIDGE_FIBER_WIDTH` (commit `095a0bc3e`). Width 4 gives 30 jobs per step, width 8 gives 50 (the same as the pool), width 12 gives 70.
- **Fixed reserve, fiber rows only** (`bridge-c`, 24 workers; the benchmark variable `HG_BRIDGE_RESERVE` also capped the background lane of the pool case, so the pool rows of those runs are not comparable and are not used). A fixed reserve of 8 lifted fiber background from about one worker to 9 to 14 workers' worth (S2 1.262 ms at 255.1 M/s, S1 8.079 ms at 159.1 M/s); physics then took a parallelism of 14.7 (S1) and 9.0 (S2) of 24. A reserve of 12 gave S2 1.142 ms at 214.9 and S1 7.531 ms at 115.5.
- **Result with the cap, 24 workers, width 8** (`bridge-d` `w8-auto`, 3 repetitions, most rows flagged as disturbed; pool 16 + 8, automatic reserve; ms, pool / fiber): S2 idle 0.936 / 1.214, loaded 1.387 / 1.388, background 290.6 / 259.4; S1 idle 6.040 / 7.854, loaded 9.674 / 9.838, background 295.1 / 260.5; no spikes in 1800 steps on either side. Level under load at an equal split, 11% less background, and the unloaded gap (section 7.6).
- **Oversaturated with the cap** (`bridge-d` `w8-auto-t28`, pool 20 + 8, fiber 24 workers width 8; 19 of 24 rows, the machine crashed during the run, two quiet repetitions): S1 loaded 13.659 / 9.872 ms (the fiber pile step is 28% faster) with background 354.4 / 260.1 (27% less); S2 loaded 1.442 / 1.373 ms with background 319.0 / 260.8; S1 idle 6.947 / 7.920; S2 idle about 1.06 / 1.205.
- **Other worker counts with the cap** (`bridge-e`, 5 repetitions, pool / fiber, ms and M/s):

| Config | Pool workers + threads | Fiber workers, width | S1 idle | S1 loaded | S1 background | S2 idle | S2 loaded | S2 background |
|---|---|---|---|---|---|---|---|---|
| `w8-auto-20` | 16 + 8 | 20, 8 | 6.135 / 8.113 | 10.638 / 9.310 | 297 / 187 | 0.925 / 1.211 | 1.387 / 1.344 | 292 / 185 |
| `w12-auto` | 12 + 12 | 24, 12 | 7.406 / 7.935 | 8.848 / 8.707 | 212 / 167 | 0.917 / 1.088 | 1.075 / 1.147 | 206 / 163 |

- **Small worker counts.** With 8 workers and width 4, the automatic reserve still leaves background one worker (about 21 M/s against 61 on the pool side, `bridge-g` `free8-auto`), because the frame job peak clamps to workers minus 1 = 7. On 20 to 24 workers the cap makes the split work. On 8 workers the reserve has to be set from the width. This is an open item: couple physics width and reserve in the lane policy (section 16).

### 7.5 Stalls of 6 to 40 ms

- The fiber side shows sporadic steps of 6 to 40 ms, idle and loaded alike, only when the physics width equals the hardware thread count of 24. `bridge-b`: at 24 and 28 workers 0.2 to 0.9% of steps (S2 median 0.96 ms, worst steps 6 to 24 ms), no repeatable step index; none at 16 workers. `bridge-c`: none at 20 and 22 workers, one small step (2.7 ms) at 23, present at 24 (worst 14 to 40 ms, 3 to 11 of 1800 steps in idle rows; one of 1800 under load with a fixed reserve). Jolt's own pool with 24 threads showed none (worst 0.93 ms on S2 and 8.1 ms on S1).
- With width 8 on 24 workers (`bridge-d` `w8-auto`) there were no spikes in 1800 steps. `bridge-e` `w12-auto` showed up to 8 spikes in 3000 steps on the S2 loaded row (worst 7.9 ms; the pool side 3, worst 3.1 ms); that row was not analysed further.
- The per-step series show three forms: one job runs about as long as the stall longer (job run sum +12 to 23 ms), one job waits about the stall in the queue (start wait max 14 to 21 ms), or neither (the stepping task itself stalled).
- **Guess, not measured:** all three forms fit one worker thread losing its CPU for about one OS quantum. The cause is not determined. The stall is specific to scheduler workers, not to Jolt's own thread pool.

### 7.6 Unloaded gap on 24 workers

- Without load the fiber side with a wide worker set is slower than the pool: +3 to 7% on S1 and +6 to 20% on S2 at equal thread counts (section 7.3), and +30% on both scenes at width 8 on 24 workers (`bridge-d` `w8-auto`; `bridge-e` `w8-auto-20`: S1 +32%, S2 +31%; `w12-auto`: +7% and +19%). Summary: +3 to 30%.
- **Cause not found.** Guess, untested: jobs of one step run on 6 to 8 different workers, while Jolt's pool keeps its threads fixed, so cache locality differs. The owner noted that worker stickiness for cache locality (NUMA, cache domains) is a possible later scheduler topic and not part of the bridge.
- The gap is not present at 8 unpinned workers with width 4, where the fiber side was faster (section 7.7).

### 7.7 Eight threads, unpinned (`bridge-g`)

The valid 8-thread rows. Unpinned, 5 repetitions, 2.4 to 3.7 foreign cores, no disturbed rows. Pool: 4 scheduler workers + 4 Jolt threads (the caller counts as one). Fiber: 8 workers, width 4. Step p50 in ms, background in M/s, job run sum per step in ms:

| Case | S2 idle | S1 idle | S2 loaded | S1 loaded | Background | Job run sum S1 |
|---|---|---|---|---|---|---|
| pool | 1.628 | 9.238 (8.85..11.37) | 1.600 | 9.067 | 61 | 32.95 |
| fiber, automatic reserve | 1.497 | 8.676 (8.55..9.03) | 1.583 | 9.067 | 20 | 33.67 |
| fiber, reserve 6 | | | 1.588 | 10.592 (9.00..11.19) | 41 | 36.36 |
| fiber, reserve 5 | | | 1.632 | 9.241 (8.96..10.82) | 62 | 34.40 |
| fiber, reserve 4 | | | 1.690 | 12.382 (9.53..14.19) | 82 | 47.37 |

- **Matched split.** In pool mode the stepping task occupies one of the 4 workers and that worker is Jolt's calling thread, so the pool side runs 3 background workers' worth (61 M/s). Reserve 5 (background 62 M/s) is the like-for-like fiber configuration. There the fiber side is level with the pool: +2% on both scenes. Unloaded it is 6 to 8% faster (S1 -6%, S2 -8%).
- **Four background workers.** A pool with 5 workers + 4 Jolt threads (4 background + 4 physics, background 82 to 84 M/s, which confirms the caller reading) gives S2 1.840 ms and S1 13.445 ms. The fiber side with reserve 4 gives S2 1.690 and 1.748 ms and S1 12.382 and 10.779 ms (two runs). Per-run p50 values are bimodal on both sides: pool [13.45, 9.18, 13.75, 13.74, 9.15], fiber [14.19, 9.53, 14.13, 9.73, 12.38] and [10.78, 10.24, 14.34, 10.62, 14.10]. At 4 background workers the host runs 8 busy threads plus about 3 foreign cores on 12 physical cores, and the jump belongs to that load, not to the fiber side. Guess, not measured: placement on SMT siblings.
- **Result.** At 8 unpinned threads the fiber side is level with the pool at both matched splits (3 background workers: +2%; 4 background workers: equal or better) and 6 to 8% faster unloaded. The one real finding against the fiber side at small worker counts is the automatic reserve (section 7.4).
- A cell of `bridge-c` (`e8`: 8 workers against a pool of 8 + 8, spare capacity, unpinned) shows the fiber side 3% (S1) and 6% (S2) slower idle; its pool rows sit in the slow phase of the baseline drift (section 15), and by ruling 4 it proves nothing.

### 7.8 Pinned rows are an artifact

Rows that pin the process to 8 CPUs of the 24-thread host (`pin8` in `bridge-b`, `pin8-w4` in `bridge-e`, `pin8-w4-r4`, `-r5`, `-r6` in `bridge-f2`) were meant to model a small machine. They do not: foreign load (2.5 to 3.7 cores) is not pinned and can sit on the SMT siblings of the pinned CPUs, and cache, memory bandwidth and clock are those of the 12-core host. They are kept in the result folders and are not evidence on this page. The unpinned repeat (section 7.7) removed the penalty they showed:

| Fiber case, loaded | S1 pinned (artifact) | S1 unpinned | S2 pinned (artifact) | S2 unpinned |
|---|---|---|---|---|
| automatic reserve | 9.527 | 9.067 | 1.364 | 1.583 |
| reserve 6 | 11.097 | 10.592 | 1.618 | 1.588 |
| reserve 5 | 11.719 | 9.241 | 1.734 | 1.632 |
| reserve 4 | 12.026 | 12.382 | 1.784 | 1.690 |

The pinned runs showed jobs running 23 to 43% longer with each added background worker and a penalty of 31% at matched background. The first reading (a CPU shortage) was corrected by the second (only 6 of 8 CPUs busy), and the unpinned run removed the effect. What the pinned rows still show correctly is scheduler arithmetic: the automatic reserve left background one worker.

### 7.9 Ruling

The owner ruled on 2026-12-19 that Jolt runs on the engine's fiber job system, not on Jolt's own thread pool, with a physics width set by the engine (section 2.1). This is not a sign-off of every number: the open checks are in section 16, and the bridge is re-checked under real scene load once it is embedded in the engine loop.


## 8. Findings for W34.1 beyond the three questions

- **Temp allocator.** S1 (4096 bodies) needs one 113,246,208-byte block from Jolt's `TempAllocatorImpl`. Jolt aborts the process (fast-fail, no `::hg::panic`) when the allocator is too small. The engine's `PhysicsTickStage.cpp` creates a 10 MiB allocator per tick and steps with `JobSystemSingleThreaded`. A scene of this size would abort.
- **Persistence.** `PhysicsTickStage` creates the allocator and the job system per tick. Both should become persistent members.
- **Fiber stacks.** Fibers commit 4096 bytes and reserve the executable's default. Job stack depth on fibers was not measured beyond "the eight tests and both benchmark scenes run".
- **Contact listeners on fibers.** Ruling 5.2k needs per-thread contact buffers in the tick. The bridge exposes no worker-slot index, and no bridge test has a `ContactListener`.
- The agent solver (the XPBD layer) must not fan out through this class; it is backend-independent.
- The engine's shared-library build with `/Ob1` differs from the bench (section 3). W34.1 should repeat the deciding pair on the engine build.

## 9. Risks and what was not measured

- Timing was taken on a shared machine. The deciding numbers come from the quiet window and from paired ratios, but the loaded 8-thread rounds carry up to 40% noise per round (the full range in section 5.2 is wider), and single runs with about one foreign core were up to 25% slow.
- One seed for the matrix; three more seeds for the deciding pair only, at 8 threads. The first 1-thread run has one seed and 5 rounds; the follow-up (section 13) adds three seeds, 12 rounds, for the deciding pair only.
- At 12 threads the off-origin double rows are not established (section 5.5).
- Four scenes. Not measured: soft bodies, vehicles, constraint-heavy scenes, the engine's shared-library build, other CPUs, a second platform or compiler, rebasing itself.
- The bridge was reviewed twice (first version, then the committed version). The fixes from the second review were built and tested (8 tests, 20 repeats) but not reviewed a third time. The round 2 additions (width cap, benchmark switches, the two scheduler prototype commits) had no review pass and no concurrency verification. The scheduler commits touch park and wake logic, so the `verifying-concurrency` workflow would apply to them if they were kept.
- The round 1 bridge numbers were taken on the wrong lane and were removed (section 7.2). Round 2 bridge numbers come from a machine with 1 to 4 foreign cores (section 15).
- Fiber stack depth for Jolt jobs, and contact listeners on fibers, are untested.
- Cross-platform determinism is unmeasured.

## 10. Open owner calls

**1. Jolt precision default (Q34.1)**

- **Ruled by the owner on 2026-12-19:** precision is a per-project choice (W07.1). Float for close-range games (about 5 km), double to about 1,000 km, a physics origin per region beyond that; Jolt's broad phase is not patched. Q34.1 is met at scale (sections 2.1 and 14).
- Round 1 recommendation, now superseded: build Jolt with `JPH_DOUBLE_PRECISION` by default.
- Round 1 evidence: the median cost is at most +5.3% step time against a 10% limit (one single-thread S2 round reached +11.1%), memory grows by up to 14% peak working set, and float degrades from 10 km (p99 penetration 0.040 to 0.046 m against 0.023 m), is twelve times worse at 100 km and loses bodies at 1000 km. Float at the origin is the best case of rebasing (section 5.5), so the comparison favours float.

**2. Deterministic option**

- What: whether to build with `CROSS_PLATFORM_DETERMINISTIC`.
- Recommendation: leave it off now and keep FMA on (C8); revisit in W34.4 with a second platform.
- Why: on clang-cl the option changes no result against FMA off, its determinism claim is untested here, and it forces FMA off (about 1% on the pile).

**3. Lane request of the bridge**

- What: a fixed frame lane, or an unresolved `eInherit` resolved per job.
- Recommendation: `eInherit`.
- Why: it avoids the constructor-context trap and matches "only the pipeline stamps frame work".

**4. Scheduler stop with physics work pending**

- What: today a job system that outlives the scheduler, or an `Update` in flight at stop, hangs silently.
- Recommendation: `::hg::panic` in the destructor and in `WaitForJobs` when the scheduler has stopped with work pending, and state the rule "no `Update` in flight at stop".
- Why: unrecoverable errors go to `::hg::panic`. This needs a scheduler "stopped" query that was not found.

**5. Physics temp memory overflow**

- What: Jolt aborts when its temp allocator runs out.
- Recommendation: a persistent allocator sized from scene limits, with a malloc fallback and a diagnostic.
- Why: ruling 5.2k already chose a cap plus a diagnostic for contact storms, and an abort inside Jolt bypasses the engine's panic path.

**6. What a "thread" is for contact buffers on fibers (5.2k step 1)**

- What: the key of the per-thread contact buffers when jobs run on fibers.
- Recommendation: a scheduler worker-slot index, with contact callbacks forbidden to suspend.
- Why: Jolt jobs never yield, so a job stays on one worker. Only the `Update` caller migrates.

**7. Bridge or thread pool**

- **Ruled by the owner on 2026-12-19:** Jolt runs on the engine's fiber job system, not on Jolt's own thread pool, with a physics width set by the engine. Once embedded in the real engine loop it is re-checked under real scene load with the engine profiler or external profilers (section 2.1).
- Round 1 recommendation, now superseded: wire the fiber bridge and keep Jolt's thread pool selectable until the S2-under-load gap is explained. That gap was a benchmark error (section 7.2). Whether the thread pool stays as a test reference is not ruled.
- Why the bridge: it is the only variant that adds no threads beside the scheduler and blocks no worker on an OS primitive. Round 2 measured it level with the thread pool at matched splits and faster under real oversaturation (section 7). The engine steps physics single-threaded today; the gain of either choice over that is not measured in the bridge benchmark, which has no single-thread row.

## 11. Next steps feeding W34.1

- Size the temp allocator from scene limits and make it, and the job system, persistent members of the tick (call 5).
- Wire `FiberJobSystem` behind the wrapper with a physics width set by the engine (ruled, call 7), and re-check it under real scene load with the engine profiler or external profilers once it runs in the engine loop.
- Couple the physics width and the frame reserve in the lane policy (W02.14), so that small worker counts keep background workers (section 7.4).
- Write down the lifetime and stop rule, and add the scheduler "stopped" query it needs (call 4).
- Give contact buffers one slot per worker, and test a `ContactListener` on fibers (call 6).
- Repeat the deciding pair on the engine's shared-library build with `/Ob1`.
- Record the determinism flags per compiler for W34.4.

The same list is on the [work page](work.md) under W34.1.

## 12. ADR drafts (unnumbered)

Both are drafts. The number is given on owner acceptance; the file then goes to `docs/decisions/adr/` as [Writing an ADR](../../guides/writing-adrs.md) says. Neither is registered yet. The owner ruled on the precision ranges and on the job system on 2026-12-19 (section 2.1); the drafts below carry those rulings and mark which parts are ruled.

### 12.1 Jolt precision build

```markdown
# ADR-NNNN: Jolt precision is a per-project choice, deterministic option off, FMA on

**Date**: 2026-12-19 (owner ruling on precision); YYYY-MM-DD (owner acceptance of the rest)
**Status**: precision ruled by the owner on 2026-12-19; deterministic option and FMA proposed
**Source**: W34.0 on the physics work page, Jolt build options and job bridge exploration (this page), Q34.1

## Context

Jolt is vendored as a shared library with `CROSS_PLATFORM_DETERMINISTIC` off. The MMO world target needs positions far from the origin. Q34.1 accepts double precision at or below 10% cost. The spike measured the cost on four scenes (section 5) and over body counts and distances (section 14). W07.1 ruling C8 allows FMA contraction.

## Decision

Ruled by the owner on 2026-12-19: precision is a per-project choice (W07.1 option E with a physics origin parameter). Float is good for close-range games, up to about 5 km from the physics origin. Double is good up to about 1,000 km. Beyond that a physics origin per region is required. The double limit is a cost slope of Jolt's float broad phase, not a limit of double precision, and the broad phase is not patched. Q34.1 is met at scale.

Proposed, not ruled: `CROSS_PLATFORM_DETERMINISTIC` stays off, and FMA stays on. The deterministic build profile is revisited in W34.4 with a second platform.

## Alternatives Considered

### Float with a physics origin per region

- **Pros**: smaller bodies and memory (128 against 160 bytes per body).
- **Cons**: origin handling in the engine; float is broken at 100 km (p99 penetration 0.27 m) and loses bodies at 1000 km; float at 10 km already shows a larger p99 penetration (0.040 m against 0.023 m).
- **Why not as the only option**: it is the choice for close-range projects. Projects that need the mid and long range take double.

### Deterministic option on

- **Pros**: the only route to cross-platform replay.
- **Cons**: forces FMA off (about 1% on the pile); on clang-cl it changes no result against FMA off and adds no contraction control by itself; determinism claim untested here.
- **Why not**: no measured benefit now. It is revisited in W34.4.

## Consequences

### Positive

- Each project picks the precision its world range needs; double is correct to the far range tested (0 bodies fell through, p99 penetration 0.023 to 0.026 m up to 50,000 km).
- Double costs within the 10% rule at the origin and at scale (section 14).

### Negative

- `sizeof(Body)` 160 bytes (128 float); peak working set up to +14% (S2), +20% at 500,000 statics.
- Step time +1.4% to +5.3% on the pile (median).
- Beyond about 1,000 km double gets slower (the float broad phase makes false pairs): about +10% at 10,000 km and about 4 times at 50,000 km. A physics origin per region is required there.

### Risks

- One quiet single-thread S2 round exceeded 10% (+11.1%); the first 1-thread run is one seed and 5 rounds, the follow-up on three more seeds shows no round above 10% (section 13).
- 12-thread off-origin double rows are not established.
- Soft bodies, vehicles and constraint-heavy scenes are not measured; the engine's shared-library `/Ob1` build is not measured.

## Open questions

- Cross-platform determinism (second platform or compiler; W34.4).
- Determinism flags per compiler: the Jolt option adds no contraction control on clang-cl.
```

### 12.2 Jolt job bridge on the engine scheduler

```markdown
# ADR-NNNN: Jolt job bridge on the engine scheduler

**Date**: 2026-12-19 (owner ruling on the job system); YYYY-MM-DD (owner acceptance of the rest)
**Status**: job system ruled by the owner on 2026-12-19; design details proposed
**Source**: W34.0 on the physics work page, Jolt build options and job bridge exploration (this page), W02.14 lane policy

## Context

The engine steps Jolt on `JobSystemSingleThreaded`. Jolt takes any `JPH::JobSystem`. The scheduler runs fibers on workers with lanes (Frame, Interactive, Background). The spike prototyped `FiberJobSystem` and measured it against Jolt's `JobSystemThreadPool` (section 7).

## Decision

Ruled by the owner on 2026-12-19: Jolt runs on the engine's fiber job system, not on Jolt's own thread pool, with a physics width (the maximum concurrency reported to Jolt) set by the engine. Once embedded in the real engine loop, it is re-checked under real scene load with the engine profiler or external profilers.

Proposed, not ruled: we implement `FiberJobSystem` on the fiber scheduler and wire it behind the physics wrapper. Every Jolt job is one scheduler task. The lane request is `eInherit`, resolved per job. A barrier is a `JoinCounter`; `WaitForJobs` parks the fiber. Exhausted pools and an invalid pool size go to `::hg::panic`. The job system must be destroyed before the scheduler stops, with no `Update` in flight at stop. The frame reserve follows the physics width (open, section 16).

## Alternatives Considered

### Jolt's `JobSystemThreadPool`

- **Pros**: measured faster than the bridge on 24 workers unloaded (+3 to 30%); no stalls of 6 to 40 ms at 24 threads.
- **Cons**: threads beside the scheduler; workers block on OS primitives; callbacks come from foreign threads; under real oversaturation (20 workers + 8 threads on 24 hardware threads) the pile step takes 12.4 to 13.7 ms against 7.3 to 9.9 ms for the bridge (with the width cap it gets 27% less background work) (sections 7.3 and 7.4).
- **Why not**: ruled out by the owner on 2026-12-19. Whether it stays as a test reference is not ruled.

### `JobSystemSingleThreaded` (today)

- **Pros**: no threading questions.
- **Cons**: does not use the other cores; the temp allocator and stage already need rework for large scenes (section 8).
- **Why not**: the target scenes need the fan-out.

### Fixed frame lane at construction

- **Pros**: simple.
- **Cons**: a system built on a plain thread at engine init stores the wrong lane for good.
- **Why not**: only the pipeline and boosts may create frame work; `eInherit` follows that rule.

## Consequences

### Positive

- No extra threads beside the scheduler and no worker blocked on an OS primitive.
- The fan-out is visible in the scheduler trace.
- Same state hash as the thread pool on S1 and S2.
- Level with the thread pool at matched background splits on 8 unpinned threads (+2%), 6 to 8% faster unloaded there, and faster under real oversaturation.

### Negative

- Slower than the thread pool unloaded on 24 workers (+3 to 30%); the cause is not found.
- The automatic frame reserve leaves background work one worker on 8 workers; the reserve has to follow the physics width.
- Steps stall for 6 to 40 ms when the physics width equals the hardware thread count; the cause is not found.

### Risks

- A job system that outlives the scheduler, or an `Update` in flight at stop, hangs silently today; the panic rule needs a scheduler "stopped" query.
- A caller on an affine thread asserts in `Signal::wait`.
- Fiber stack depth for Jolt jobs and contact listeners on fibers are untested.

## Open questions

- Coupling of physics width and frame reserve in the lane policy; cause of the unloaded gap and of the stalls (section 16).
- Re-check under real scene load once embedded in the engine loop (ruled).
- Worker-slot index for contact buffers (ruling 5.2k).
- Scheduler "stopped" query for the stop rule.
```

## 13. Follow-up: single thread on more seeds

Run after the validation named the single-thread result as the weakest point. Deciding pair `d-fma` against `f-fma`, 1 thread, seeds 2 to 4, 4 rounds per seed (12 rounds), retries on for rows with more than 0.5 foreign cores. 144 rows, no errors; 8 rows stayed above the foreign-load limit after 3 attempts and are kept (foreign use at most 1.69 cores). Results in `matrix-pair-t1-seeds/`, table in `verdict-pair-t1-seeds.md`.

Step p50, ratio per round, median over the 12 rounds, full range in brackets:

| Metric | `d-fma` against `f-fma` |
|---|---|
| S1 step, origin | +1.4% (-1.6..+4.8) |
| S2 step | -1.0% (-7.4..+5.1) |
| Raycast p50 | +1.1% (+0.3..+2.9) |
| Shape cast p50 | -0.1% (-0.8..+0.9) |
| Character p50 | +0.6% (-0.3..+1.2) |

Double far from the origin against float at the origin (the open point of section 5.5):

| Distance | Median | Range | Rounds above 10% |
|---|---|---|---|
| 10 km | +2.3% | -0.6..+4.5 | 0 of 12 |
| 100 km | +1.8% | +0.2..+4.2 | 0 of 12 |
| 1000 km | +3.7% | +1.5..+13.0 | 1 of 12 |

Reading the tables:

- No round exceeded 10% on S1 at the origin or S2. The single-thread S1 median of the first run (+5.3%, 5 rounds, one seed) is not repeated on three other seeds (+1.4%).
- On seeds 2 to 4 the 1000 km point at 1 thread is inside the limit: the median is +3.7%, and the second lowest and second highest of the 12 rounds are +1.6% and +8.4%. With 12 rounds that pair is a 99% interval for the median, if the rounds are treated as independent. The one round above 10% has a disturbed double row (1.64 foreign cores) against a clean float row. Without the two rounds that have a disturbed row it is +3.2% (+1.5..+8.4, 10 rounds, none above 10%).
- Seed 1234 (first run, +8.2%, +5.7..+12.9, 5 rounds, no disturbed rows) was not repeated. All 17 rounds pooled give +5.4%, with 2 rounds above 10%. The point is inside the limit on the evidence so far, with less margin than the origin metrics.
- Float at 1000 km against float at the origin is +98.3% (+94.4..+125.2) in the same rounds.
- The 12-thread off-origin point of section 5.5 was not repeated and stays open.

## 14. Round 2: float against double over size and distance

Round 2 repeated the deciding pair `d-fma` against `f-fma` over body counts and distances, at 8 threads and seed 1234, with per-step recording, and then ran all six variants over sizes. Sources: `scale-pair3/report.md` (sections A to E) and `scale-all/report.md`.

### 14.1 Scenes and runs in plain words

- **Pile** (S1): N dynamic bodies (boxes, spheres, capsules, convex hulls) fall into a walled pit of 5 static bodies. The cell name gives the grid edge, and the body count is its cube: grid4 = 64 bodies, grid8 = 512, grid16 = 4,096 (the S1 of the earlier sections), grid32 = 32,768, grid48 = 110,592.
- **Static-heavy** (S2): a few dynamic bodies among many static bodies, with raycasts and shape casts timed separately on the calling thread. Three sizes: 205 dynamic bodies with 5,000 statics, 2,048 with 50,000 and 20,480 with 500,000 (the report counts one more static body each).
- **Offset scene** (S3): the 4,096-body pile translated to a distance from the physics origin: 10 km, 100 km, 1,000 km, 10,000 km and 50,000 km. Correctness is measured in the last 300 measured steps (penetration, bodies fallen through the floor, NaN).
- **Characters** (S4): 512 or 4,096 `CharacterVirtual` on a static scene, updated serially. The physics step is nearly empty (about 3 us), so only the per-character time counts.
- **One run** is one process: 120 warm-up steps and 600 measured steps. The run value is the p50 of its 600 measured steps. **One round** runs both variants of a cell back to back. The **paired difference** of a round is `d-fma` divided by `f-fma` minus 1, in percent; tables give n (rounds), min, max, mean, median and sd of the paired differences, and the number of rounds above +10%. The sweep had 166 rows, no errors and 1 row flagged as disturbed. There were 6 rounds per cell, 3 for grid32 and 2 for grid48.
- **Why paired differences.** The machine was noisy (section 15): the sd of the run p50 values of one cell is up to 15%, so single runs of a cell differ by up to 15% and absolute values of two cells cannot be compared. The paired difference within one round is the measure.

### 14.2 Body counts

Paired difference of `d-fma` against `f-fma` in percent (`scale-pair3/report.md`, section B); the absolute columns are the median of the run p50 values in ms (`f-fma` / `d-fma`, section A):

| Cell | Dynamic bodies | Metric | f / d (ms) | n | min | max | mean | median | sd | Rounds above +10% |
|---|---|---|---|---|---|---|---|---|---|---|
| grid4 | 64 | step p50 | 0.238 / 0.229 | 6 | -10.6 | -2.8 | -5.3 | -4.7 | 2.8 | 0 |
| grid8 | 512 | step p50 | 1.065 / 0.910 | 6 | -34.7 | +4.6 | -7.8 | -4.2 | 13.6 | 0 |
| grid16 | 4,096 | step p50 | 7.406 / 7.808 | 6 | -2.6 | +19.8 | +4.1 | +2.2 | 8.3 | 1 |
| grid32 | 32,768 | step p50 | 114.248 / 114.649 | 3 | -0.2 | +0.8 | +0.2 | +0.1 | 0.5 | 0 |
| grid48 | 110,592 | step p50 | 578.504 / 594.313 | 2 | +2.6 | +2.9 | +2.7 | +2.7 | 0.2 | 0 |
| statics 5,000 | 205 | step p50 | 0.179 / 0.180 | 6 | -3.2 | +17.5 | +3.3 | +1.2 | 7.4 | 1 |
| statics 5,000 | 205 | raycast p50 | | 6 | +0.1 | +6.7 | +2.1 | +1.4 | 2.4 | 0 |
| statics 5,000 | 205 | shape cast p50 | | 6 | -0.1 | +7.2 | +2.9 | +1.9 | 3.1 | 0 |
| statics 50,000 | 2,048 | step p50 | 1.097 / 1.149 | 6 | -1.5 | +17.0 | +2.2 | -0.7 | 7.3 | 1 |
| statics 50,000 | 2,048 | raycast p50 | | 6 | -1.3 | +7.2 | +1.2 | -0.2 | 3.3 | 0 |
| statics 50,000 | 2,048 | shape cast p50 | | 6 | -2.8 | +5.9 | +1.0 | +0.5 | 3.2 | 0 |
| statics 500,000 | 20,480 | step p50 | 10.518 / 10.989 | 6 | -0.2 | +9.8 | +4.9 | +4.5 | 3.4 | 0 |
| statics 500,000 | 20,480 | step p99 | | 6 | +1.5 | +13.1 | +8.4 | +10.2 | 4.9 | 3 |
| statics 500,000 | 20,480 | raycast p50 | | 6 | -3.1 | +4.8 | +2.2 | +3.3 | 3.0 | 0 |
| statics 500,000 | 20,480 | shape cast p50 | | 6 | -1.4 | +5.3 | +2.7 | +2.9 | 2.5 | 0 |
| characters 512 | 512 | character p50 | | 6 | -2.8 | +2.5 | -1.1 | -1.7 | 2.0 | 0 |
| characters 4,096 | 4,096 | character p50 | | 6 | -1.0 | +1.3 | +0.1 | -0.0 | 0.7 | 0 |

- The median step p50 stays within +5% at every size from 64 to 110,592 pile bodies and from 5,000 to 500,000 statics. The rounds above +10% (1 each at grid16, 5,000 statics and 50,000 statics) have max values of +17.0 to +19.8% against ranges that reach -3%; with an sd of 7 to 8 points they belong to the noise, not to a trend. Grid32 and grid48 had 3 and 2 rounds and are the quietest cells.
- At 500,000 statics the step p50 median is +4.5% and no round is above 10%, but the p99 median is +10.2% with 3 of 6 rounds above +10%. That is on the 10% line. The rule metric of Q34.1 is the p50.
- Query costs stay within +3.3% (median) at all three static sizes. Character p50 is within 2% of float at both sizes. The step time of the character scenes (about 3 us) is noise: the paired step p50 there ranges from -14.7% to +15.4% at 4,096 characters.
- Memory (median peak working set, MiB, `f-fma` / `d-fma`): 500,000 statics 240.7 / 289.7 (+20%); 50,000 statics 36.8 / 42.0; 5,000 statics 16.2 / 17.2; grid32 178.0 / 182.1; grid48 615.7 / 631.2 (+2.5%); characters 4,096 123.7 / 123.7.
- Every cell has one state hash over all rounds, so both variants are repeatable run to run at every size up to 50,000 km except the case in section 14.3.
- Q34.1 holds at scale at the origin, as the owner ruled (section 2.1).

### 14.3 Distances from 10 km to 50,000 km

Pile of 4,096 bodies, 8 threads. Absolute median of the run p50 values (section A), correctness and memory as medians over runs (section B). `f` is `f-fma`, `d` is `d-fma`:

| Distance | Step p50 f / d (ms) | p99 penetration f / d (m) | Max penetration f / d (m) | Bodies fell through f / d | Peak working set f / d (MiB) | Distinct state hashes f / d |
|---|---|---|---|---|---|---|
| 0 km | 7.406 / 7.808 | 0.0232 / 0.0232 | 0.262 / 0.260 | 0 / 0 | 31.1 / 32.1 | 1 / 1 |
| 10 km | 7.979 / 7.141 | 0.0401 / 0.0228 | 0.265 / 0.278 | 0 / 0 | 31.3 / 31.6 | 1 / 1 |
| 100 km | 13.378 / 6.245 | 0.2701 / 0.0234 | 0.848 / 0.445 | 0 / 0 | 39.5 / 31.8 | 1 / 1 |
| 1,000 km | 9.736 / 7.213 | 0.8192 / 0.0237 | 1.166 / 0.254 | 3 / 0 | 33.9 / 32.4 | 1 / 1 |
| 10,000 km | 3.931 / 8.616 | 0.8192 / 0.0233 | 2.009 / 0.274 | 35 / 0 | 24.5 / 39.5 | 1 / 1 |
| 50,000 km | 10.004 / 30.935 | 0.8192 / 0.0255 | 6.767 / 0.981 | 13 / 0 | 52.5 / 88.2 | 1 / 6 |

Paired difference of `d-fma` against `f-fma` in the same round (step p50, median with min..max, n = 6): 10 km -7.1% (-13.6..-5.7), 100 km -51.6% (-56.9..-42.9), 1,000 km -29.0% (-34.0..-15.9), 10,000 km +109.9% (+105.5..+155.0), 50,000 km +213.6% (+201.2..+218.4). The last two have 6 of 6 rounds above +10%.

- **Float.** The p99 value 0.8192 m is the ceiling of the bench's histogram: read it as at least 0.82 m. Float is correct at 10 km in the sense that no body fell through (p99 penetration 0.040 m against 0.023 m at the origin), and broken at 100 km (p99 penetration 0.27 m) and beyond (bodies fall through at 1,000 km and more). Its step times at 10,000 km and 50,000 km are the times of a broken simulation and are not comparable: at 10,000 km float is faster than at the origin because 35 bodies fell through the floor. The 5 km figure is Jolt's; no float cell at 5 km was measured.
- **Double.** Correct everywhere: no body fell through, p99 penetration 0.023 to 0.026 m. Cost rises with distance: at 1,000 km the step p50 (7.213 ms) is inside the noise of the origin value (7.808 ms); at 10,000 km it is 8.616 ms (+10% against the origin value, 7.808 ms); at 50,000 km it is 30.935 ms (about 4 times), with a peak working set of 88.2 MiB against 32.1. The round 1 matrix (section 5.5, quiet machine) found double within 3% of float at the origin at 10, 100 and 1,000 km; the round 2 absolute values differ (for example float at 100 km 13.378 ms here against 11.003 ms there) because round 2 ran on a noisy machine.
- **Non-repeatable end state.** Six runs of the double build at 50,000 km gave six different state hashes. Every other cell gave one. The double build is not the deterministic build, but its other cells repeat. Cause not checked. Untested guess: pair-buffer order or overflow.
- **Why double gets slower, from Jolt's documentation.** The Jolt documentation (`Docs/Architecture.md`, section "Big Worlds") says:

    > By default the library compiles using floats. This means that the simulation gets less accurate the further you go from the origin. If all simulation takes place within roughly 5 km from the origin, floating point precision is accurate enough.

    > The effectiveness of the broad phase (which works in floats) will become less at large distances from the origin, e.g. at 10000 km from the origin, the resolution of the broad phase is reduced to 1 m which means that everything that's closer than 1 m will be considered colliding. This will not impact the quality of the simulation but it will result in extra collision tests in the narrow phase so will hurt performance.

    > Because of the minimal use of doubles, the simulation runs 5-10% slower in double precision mode compared to float precision mode.

- **Float spacing, own arithmetic from the float format (not measured).** Positions in float are spaced 6.25 cm apart at 1,000 km, 0.5 m at 4,194 to 8,389 km, 1 m at 8,389 to 16,777 km (about 10,000 km) and 4 m at 33,554 to 67,109 km (so at 50,000 km). The extra broad-phase tests matter at 1,000 km only for centimetre-scale bodies. At 50,000 km every broad-phase box is rounded out to a 4 m grid, so nearly all bodies of the pile overlap in the broad phase. The pair count rising would explain the measured 4 times step time and 2.8 times memory, and the 1 m figure matches the +10% at 10,000 km. Pair counts were not measured.
- **Reading, and the ruling.** The double limit of about 1,000 km is the cost slope of the float broad phase, not a limit of double precision (section 2.1). Beyond it a physics origin per region is required. The broad phase is not patched.
- **Not measured.** A small-body scene at distance (the extra broad-phase tests matter most for small bodies); a float cell at 5 km; whether Jolt's 5 km figure and our float failure between 10 and 100 km differ by scene.

### 14.4 Six variants over sizes

`scale-all/` ran the six variants of section 3 over grid8, grid16, grid32 (3 rounds), 50,000 statics, 500,000 statics and 4,096 characters (5 rounds each otherwise): 168 rows, no errors, 9 rows flagged as disturbed. Paired step p50 against `f-fma`, median over rounds in percent:

| Cell | `f-nofma` | `f-det` | `d-fma` | `d-nofma` | `d-det` |
|---|---|---|---|---|---|
| grid8 (512 bodies) | -1.5 | -0.7 | -0.3 | -3.2 | -4.4 |
| grid16 (4,096 bodies) | -14.5 | -16.4 | -13.3 | -3.4 | -14.9 |
| grid32 (3 rounds) | +1.8 | -0.8 | -0.7 | +0.9 | +1.1 |
| statics 50,000 | -0.3 | -0.9 | +0.1 | -0.7 | -1.5 |
| statics 500,000 | -0.1 | -0.4 | +3.1 | +6.8 | +3.8 |
| characters 4,096 | -13.8 | -10.0 | -10.3 | -11.6 | -6.7 |

- FMA off (`*-nofma`) and the deterministic build (`*-det`) cost nothing measurable at any size, inside +-2% wherever the rounds are quiet. Only double shows a consistent small cost, at 500,000 statics (+3 to +7%). It cannot be separated more finely on this machine.
- **Cells that cannot be used.** grid16: all variants are 3 to 16% faster than `f-fma`, because the `f-fma` baseline ran slow in that cell (the known baseline drift, section 15), not because of a variant. Characters 4,096: the step is about 3 us, the paired differences have sd 12 to 27 points, and all medians are negative; this is noise. `d-nofma` at 500,000 statics (+6.8%, sd 20.7, 2 of 5 rounds above +10%, one round at +46.1%) is too noisy to read.
- Correctness: one state hash per cell and variant, 0 bodies fell through, 0 NaN. `*-nofma` and `*-det` give identical penetration figures per precision, as in section 5.1 (same arithmetic).

### 14.5 Per-step data and spikes

- **What was recorded.** The sweep ran with `--dump-steps`: the time of every step, warm-up and measured, and the active body count per step. Section C of the report pools all measured steps of all runs of a cell (percentiles and the share of steps by ratio to the pooled median); section E gives the median over runs per block of 60 steps (blocks 0 and 1 are warm-up).
- **Spike definition.** A spike is a measured step above twice the run's own median. A step index that spikes in at least half of the runs is repeatable and therefore caused by the simulation (the scene state at that index is the same in every run); a spike seen in one run only is caused by the machine.
- **Finding.** No step index spikes repeatably. The pile and static-heavy cells have a median of 0 spike steps per run. The one exception is `f-fma` with 512 characters (step index 230), where the whole step is at most 0.066 ms. The character cells have 5 to 10 spike steps per run because their steps are about 1 to 3 us. The sporadic spikes (all runs, worst step) are: grid4 `d-fma` 4 (2.382 ms), grid8 `d-fma` 4 (3.121 ms), 5,000 statics 3 and 3 (0.628 and 2.180 ms), 50,000 statics 1 and 1 (2.445 and 2.809 ms), and `f-fma` at 1,000 km 7 (20.486 ms). All other cells have none.
- **Worst steps.** Worst single step against the cell's pooled median: grid48 `f-fma` 939.256 ms (578.224 ms median), grid48 `d-fma` 684.382 ms (594.548 ms); grid32 158.545 and 151.770 ms (114 ms); 500,000 statics 16.234 and 18.770 ms (10.564 and 11.034 ms); `d-fma` at 50,000 km 53.688 ms (31.080 ms); `f-fma` at 1,000 km 20.486 ms (9.713 ms).
- **Shape of the distribution.** At 500,000 statics, 13.14% of the `d-fma` steps lie between 1.25 and 2 times the pooled median against 3.97% for `f-fma`, and the p99 is 16.729 against 14.010 ms. At 50,000 km the `d-fma` steps are tight (96.64% within 0.8 to 1.25 times the median).
- **Timeline.** The pile reaches its steady step time in block 2 (the first 120 steps are warm-up, and the active body count is the full body count from block 0 on). `f-fma` at 100 km and 1,000 km climbs during the measured phase (9.68 ms at block 2 to 13.81 at block 11 at 100 km; 7.86 ms at block 2 to 10.52 at block 11 at 1,000 km), as a jittering float pile keeps contacts alive. `d-fma` at 50,000 km climbs to about 32 ms and stays there.

## 15. Conditions and limits of the round 2 evidence

- **Machine.** Same host as section 4 (24 hardware threads). It was never quiet in round 2: other jobs and sessions used between 1 and 4 foreign cores most of the time (bridge matrices 1.3 to 1.8 cores in `bridge-b` and `bridge-c`; 1 to 3.7 in `bridge-e`; 2.7 to 3.5 in `bridge-f2`; 2.4 to 3.7 in `bridge-g`), and 12 to 19 foreign cores for a stretch during the night. The owner said on 2026-12-19 that the machine would not go quiet for a while and asked to work with noisy samples.
- **Gate settings.** Every run waited for a quiet machine before it started and the row was flagged as disturbed otherwise. Until the machine got busy the gate was `--quiet-below 1.8 --quiet-wait 2400 --max-other 1.6 --retries 1` (the `bridge-b` and `bridge-c` matrices). On 2026-12-19 it was loosened to `--quiet-below 6 --quiet-wait 300 --max-other 6 --retries 1`, with more repetitions instead; results are read as paired ratios, with min and lower quartile, and rows are flagged by foreign cores. The `bridge-e` and `bridge-g` rows are unflagged in the reports; `bridge-d` `w8-auto` has most rows flagged as disturbed (the tables in sections 7.3 and 7.4 give the repetitions per cell and mark that row). In `bridge-b` the disturbed rows are mostly on the pool side under load (for example `t16` S1 pool loaded: 3 of 3 runs; `t24` S1 pool idle and loaded: 2 of 3 each); the fiber rows of `t16`, `t28` and `t28-eq` are mostly clean. In `scale-pair3`, 1 of 166 rows is flagged; in `scale-all`, 9 of 168.
- **Thread-pool baseline drift.** The pool with 8 threads on S1 idle was 5.71 to 5.93 ms in all `bridge-b` blocks and in `t24-r8`, then 7.92 to 8.18 ms in `t24-r8-yield50`, `e8` and `w20` (about 21:50 to 22:35), then mixed 5.96 to 7.92 in `w22` and `w23`; S2 0.92 against 1.05 ms. The foreign-load readings were equal in all blocks (1.3 to 1.8 cores). Pinned 8 gave the slow value (7.64 ms), and the fiber side with 24 workers was unaffected (7.1 to 7.3 ms throughout). The cause is open. Cross-block comparisons of pool S1 rows are unreliable; the `e8` and `w20` pool rows sit in the slow phase. The slow `f-fma` baseline of `grid16` in `scale-all` is the same kind of drift (section 14.4).
- **The machine crash.** The machine crashed during the night of 2026-12-18 to 2026-12-19. The background job died at 04:26 inside `bridge-d` `w8-auto-t28` (19 of 24 rows done; repetition 3 had waited 2,400 s per run for a quiet machine that never came, with 12 to 19 foreign cores). `bridge-d` therefore has no report; the numbers in section 7.4 come from the run log. `scale-pair2/` stayed empty, and the sweep was rerun as `scale-pair3`. `w8-auto-20` and `w12-auto` were rerun as `bridge-e` (5 repetitions).
- **Scope.** One seed (1234) and 8 threads in round 2; `scale-pair3` compares `f-fma` and `d-fma` only; the six-variant sweep has 5 rounds (3 at grid32). The bridge matrices have 3 repetitions (`bridge-b`, `bridge-c`, `bridge-d`) or 5 (`bridge-e`, `bridge-f2`, `bridge-g`) and the benchmark load is 64 synthetic background tasks, not a real scene.
- **Not measured.** Real scene load, the engine's shared-library build, a single-thread bridge row, small-machine behaviour without pinning below 8 threads, worker stickiness.

## 16. Open items

1. **Automatic reserve against physics width.** The frame reserve follows the frame job peak and clamps to workers minus 1. With the cap the split works on 20 to 24 workers; on 8 workers the automatic reserve still leaves background one worker, and the reserve has to be set from the width. Couple physics width and reserve in the lane policy (W02.14).
2. **Stalls at width equal to the hardware thread count.** Steps of 6 to 40 ms at 24 and 28 workers; none at 20 to 22 workers. Cause not determined (section 7.5).
3. **Unloaded gap on 24 workers.** +3 to 30% against the pool, cause not found; not present at 8 unpinned workers (section 7.6).
4. **Non-repeatable end state at 50,000 km in the double build.** Six runs gave six end states; cause unknown (section 14.3).
5. **Pool baseline drift.** Cause unknown (section 15).
6. **`FiberPool.StressCrossWorkerRelease` fails sporadically.** 5 of 40 single runs (and 26 of 100 in-process repeats on a quiet machine); not checked on master. The owner files it; nothing was filed.
7. **No 5 km float cell** and **no small-body scene at distance** (section 14.3).
8. **The prototype branch is spike code.** `explore/jolt-spike` has 11 local commits with no review pass for the round 2 changes and no concurrency verification. It is not pushed.
9. **Two prototype scheduler commits, `fd2b21b1c` and `8b7ba9a01`,** showed no step-time gain on the frame lane (section 7.3) and are recommended for removal. The owner has not ruled.
10. **Real-load re-check.** Once the bridge runs in the engine loop, re-check it with the engine profiler or external profilers (ruled, section 2.1).
11. **Worker stickiness** (NUMA, cache domains) as a possible later scheduler topic, not part of the bridge.
