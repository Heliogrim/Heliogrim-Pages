# Jolt Build Options and Job Bridge (Exploration)

**Status**: <span class="hg-status exploration">exploration</span>. Nothing here is decided except where an owner ruling is named. This page reports the spike W34.0 on the [work page](work.md) (written 2026-12-18): what `JPH_DOUBLE_PRECISION` and `CROSS_PLATFORM_DETERMINISTIC` cost, and whether Jolt's `JobSystem` can run on the engine's fiber scheduler. The deciding numbers come from the quiet window of the measurement machine (section 4), not from the whole run. Two ADR drafts (section 12) wait for the owner; the W34.1 design takes the findings in section 8.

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

**Question 3, job bridge.** Yes, the bridge runs a full `PhysicsSystem::Update` with the same state hash as the thread pool. It costs 6 to 8% idle. Short steps made of many small jobs are 2 to 2.4 times slower at p50 under background load (about 2.5 times at p95 and p99), and the cause is not found (section 7).

**Q34.1 recommendation by the 10% rule:** accept double, as an owner call (section 10, call 1). The owner decides; this page does not.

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
- Tests (8, all pass): barrier completion from a plain thread and from a fiber, barrier reuse, nested job creation, dependency order, a job already finished when added, destruction with jobs queued, and a full `PhysicsSystem::Update` on a fiber whose state hash equals the thread-pool result.
- Results are identical: the state hash after S1 and S2 is the same for the fiber bridge, Jolt's thread pool and the standalone bench.

### 7.2 Numbers

Source: `bridge3/summary.md` (16 cases, 6 paired repetitions; foreign CPU use median 0.4 cores, but 18 of the 96 rows had more than 1 foreign core and the peak was 5.4). `bridge/summary.md` is the earlier run with the same step-time picture. Both modes create an 8-worker scheduler. Thread-pool mode uses `JobSystemThreadPool` with 7 threads plus the caller. Fiber mode runs `Update` inside one frame-lane task. The load is 16 background-lane tasks that do a short piece of arithmetic and then call `checkpoint()`. `fiberwide` is the bridge on a 16-worker scheduler. B1 (absolute, median over repetitions):

| Scene | Load | Mode | Workers | p50 (ms) | p50 min..max | Background iterations/s | Own cores |
|---|---|---|---|---|---|---|---|
| S1 | idle | threadpool | 8 | 5.711 | 5.672..7.571 | 0 | 7.0 |
| S1 | idle | fiber | 8 | 6.107 | 6.062..6.298 | 0 | 6.2 |
| S1 | background | threadpool | 8 | 9.350 | 9.268..9.592 | 1.46e+08 | 14.1 |
| S1 | background | fiber | 8 | 7.835 | 7.778..8.066 | 6.39e+07 | 7.0 |
| S1 | background | fiberwide | 16 | 8.959 | 8.845..9.043 | 1.55e+08 | 14.9 |
| S2 | idle | threadpool | 8 | 0.910 | 0.898..0.927 | 0 | 6.7 |
| S2 | idle | fiber | 8 | 0.979 | 0.976..1.082 | 0 | 6.1 |
| S2 | background | threadpool | 8 | 1.285 | 1.268..1.295 | 1.46e+08 | 13.5 |
| S2 | background | fiber | 8 | 2.505 | 2.498..2.517 | 1.04e+08 | 6.9 |
| S2 | background | fiberwide | 16 | 3.029 | 2.981..3.062 | 2.52e+08 | 14.5 |

B2 (paired per repetition, mode against thread pool, median with min..max):

| Scene | Load | Mode | Step p50 | Background iterations/s |
|---|---|---|---|---|
| S1 | idle | fiber | +6.5% (-19.7..+11.0) | n/a |
| S1 | background | fiber | -15.9% (-18.9..-13.6) | -56.3% (-57.6..-55.6) |
| S1 | background | fiberwide | -4.7% (-5.7..-2.8) | +6.2% (+5.1..+6.6) |
| S2 | idle | fiber | +7.7% (+7.4..+18.3) | n/a |
| S2 | background | fiber | +94.8% (+93.4..+97.4) | -28.6% (-28.7..-28.0) |
| S2 | background | fiberwide | +135.9% (+133.7..+138.7) | +73.3% (+71.9..+74.6) |
| S2 | background-coarse | fiber | +94.6% (+91.2..+95.6) | -28.6% (-30.1..-28.3) |
| S2 | background-coarse | fiberwide | +129.4% (+116.8..+134.6) | +73.0% (+70.3..+74.2) |

Reading the tables:

- The row "background, fiber" (8 workers shared with the load) is not a like-for-like comparison. The thread-pool case uses about 14 cores (8 Jolt threads beside 8 scheduler workers); the bridge uses about 7.
- The like-for-like row is `fiberwide` (the same thread count): S1 is 4.7% faster with background throughput +6.2%, and S2 is 135.9% slower with background throughput +73.3%.
- The S1 idle row has a wide range (-19.7% to +11.0%); the S2 idle row is tighter (+7.4% to +18.3%).
- Open problem: S2 under background load. S2 is a short step (about 1 ms) made of many small jobs. Under background load the bridge's S2 step takes 2.5 ms (8 workers) to 3.0 ms (16 workers), against 0.98 ms idle; the thread pool goes from 0.91 ms to 1.285 ms.
- The first hypothesis, a checkpoint storm of the synthetic load, is refuted. The `background-coarse` load runs tasks of about 8 microseconds between checkpoints, against about 55 nanoseconds for `background`. Both values are derived from the measured iteration rates. The gap stays (+94.6% and +129.4%). Background iteration rates are comparable within one run only, because the load loop's code changed between runs.
- The barrier is unlikely to be the cause: Jolt waits once per `Update`. This is inferred from the code, not measured. The cause is not found.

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
- The bridge was reviewed twice (first version, then the committed version). The fixes from the second review were built and tested (8 tests, 20 repeats) but not reviewed a third time.
- Fiber stack depth for Jolt jobs, and contact listeners on fibers, are untested.
- Cross-platform determinism is unmeasured.

## 10. Open owner calls

**1. Jolt precision default (Q34.1)**

- What: build Jolt with `JPH_DOUBLE_PRECISION` by default, switchable per project (W07.1).
- Recommendation: accept double.
- Why: the median cost is at most +5.3% step time against a 10% limit (one single-thread S2 round reached +11.1%), memory grows by up to 14% peak working set, and float degrades from 10 km (p99 penetration 0.040 to 0.046 m against 0.023 m), is twelve times worse at 100 km and loses bodies at 1000 km. Float at the origin is the best case of rebasing (section 5.5), so the comparison favours float.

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

- What: which job system W34.1 wires in.
- Recommendation: W34.1 wires the fiber bridge behind the wrapper and keeps Jolt's `JobSystemThreadPool` selectable as the reference until the S2-under-load gap is explained.
- Why: the bridge is the only variant that adds no threads beside the scheduler and blocks no worker on an OS primitive. Idle it costs 6 to 8%. On the heavy scene at equal thread count it is about 5% faster under load. Short steps of many small jobs are 2 to 2.4 times slower under background load, which a frame with busy background lanes would hit. The thread pool is a reference switch only, because it breaks both engine rules (threads beside the scheduler, workers blocked on OS primitives). The engine steps physics single-threaded today; the gain of either choice over that is not measured in the bridge benchmark, which has no single-thread row. The gap decides whether the bridge can stay the default.

## 11. Next steps feeding W34.1

- Size the temp allocator from scene limits and make it, and the job system, persistent members of the tick (call 5).
- Wire `FiberJobSystem` behind the wrapper, with Jolt's thread pool as a selectable reference (call 7).
- Write down the lifetime and stop rule, and add the scheduler "stopped" query it needs (call 4).
- Give contact buffers one slot per worker, and test a `ContactListener` on fibers (call 6).
- Trace one S2 step under load with the worker trace view, and count the delay between a frame job being queued and a worker picking it up while background tasks occupy all workers (lane policy, W02.14).
- Repeat the deciding pair on the engine's shared-library build with `/Ob1`.
- Record the determinism flags per compiler for W34.4.

The same list is on the [work page](work.md) under W34.1.

## 12. ADR drafts (unnumbered)

Both are drafts. The number is given on owner acceptance; the file then goes to `docs/decisions/adr/` as [Writing an ADR](../../guides/writing-adrs.md) says. Neither is registered yet.

### 12.1 Jolt precision build

```markdown
# ADR-NNNN: Jolt builds with double precision, deterministic option off, FMA on

**Date**: YYYY-MM-DD (owner acceptance)
**Status**: proposed
**Source**: W34.0 on the physics work page, Jolt build options and job bridge exploration (this page), Q34.1

## Context

Jolt is vendored as a shared library with `CROSS_PLATFORM_DETERMINISTIC` off. The MMO world target needs positions far from the origin. Q34.1 accepts double precision at or below 10% cost. The spike measured the cost on four scenes (section 5). W07.1 ruling C8 allows FMA contraction.

## Decision

We build Jolt with `JPH_DOUBLE_PRECISION` by default, switchable per project (W07.1 option E with a physics origin parameter). `CROSS_PLATFORM_DETERMINISTIC` stays off, and FMA stays on. The deterministic build profile is revisited in W34.4 with a second platform.

## Alternatives Considered

### Float with rebasing

- **Pros**: smaller bodies and memory (128 against 160 bytes per body).
- **Cons**: rebasing logic in the engine; bodies away from the origin still degrade; float at 10 km already shows a larger p99 penetration (0.040 to 0.046 m against 0.023 m).
- **Why not**: the measured cost of double is within the 10% rule, and it removes the rebasing work from physics.

### Deterministic option on

- **Pros**: the only route to cross-platform replay.
- **Cons**: forces FMA off (about 1% on the pile); on clang-cl it changes no result against FMA off and adds no contraction control by itself; determinism claim untested here.
- **Why not**: no measured benefit now. It is revisited in W34.4.

## Consequences

### Positive

- One precision for all roles; no per-region physics rebasing.
- Far-world bodies keep p99 penetration at the origin value.

### Negative

- `sizeof(Body)` 160 bytes (128 float); peak working set up to +14% (S2).
- Step time +1.4% to +5.3% on the pile (median).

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

**Date**: YYYY-MM-DD (owner acceptance)
**Status**: proposed
**Source**: W34.0 on the physics work page, Jolt build options and job bridge exploration (this page), W02.14 lane policy

## Context

The engine steps Jolt on `JobSystemSingleThreaded`. Jolt takes any `JPH::JobSystem`. The scheduler runs fibers on workers with lanes (Frame, Interactive, Background). The spike prototyped `FiberJobSystem` and measured it against Jolt's `JobSystemThreadPool`.

## Decision

We implement `FiberJobSystem` on the fiber scheduler and wire it behind the physics wrapper. Every Jolt job is one scheduler task. The lane request is `eInherit`, resolved per job. A barrier is a `JoinCounter`; `WaitForJobs` parks the fiber. Exhausted pools and an invalid pool size go to `::hg::panic`. The job system must be destroyed before the scheduler stops, with no `Update` in flight at stop. Jolt's `JobSystemThreadPool` stays selectable as the reference until the S2-under-load gap is explained.

## Alternatives Considered

### Jolt's `JobSystemThreadPool`

- **Pros**: measured faster idle by 6 to 8%; the bridge is 2 to 2.4 times slower on short steps under background load.
- **Cons**: threads beside the scheduler (about 14 cores in use under load, against 7 for the bridge on 8 workers and about 14.5 for the bridge on 16); workers block on OS primitives; callbacks come from foreign threads.
- **Why not**: it stays as the reference, not the default, until the gap is explained.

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

### Negative

- 6 to 8% slower idle than the thread pool.
- S2-type steps are 2 to 2.4 times slower under background load; the cause is not found.

### Risks

- A job system that outlives the scheduler, or an `Update` in flight at stop, hangs silently today; the panic rule needs a scheduler "stopped" query.
- A caller on an affine thread asserts in `Signal::wait`.
- Fiber stack depth for Jolt jobs and contact listeners on fibers are untested.

## Open questions

- Cause of the S2-under-load gap; decides whether the bridge becomes the default.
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
