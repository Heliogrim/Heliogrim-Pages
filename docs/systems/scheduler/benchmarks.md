# Scheduler Reference Measurements

**Status**: <span class="hg-status accepted">reference</span>
**Measured on**: `feat/wake-fanout` at `01b3ce35` (W02.15 tree wake rule, not pushed yet), RelWithDebInfo, clang-cl, 2026-11-24. Host: AMD Ryzen 9 5900X (12 cores, 24 threads), 32 GB, Windows 11 Pro 10.0.26300. The host was **not quiet** (other sessions building and running); see [Reading the numbers](#reading-the-numbers).
**Code state** (checked 2026-12-05): the tree wake rule and the batch API measured here were merged as PR [#225](https://github.com/Heliogrim/Heliogrim-Engine/pull/225) and are on `master` at [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7); `LaneFloodBenchmark` there still has the `HG_BENCH_FANOUT`, `HG_BENCH_SHAPE`, `HG_BENCH_WORKERS` and `HG_BENCH_FRAMES` knobs used below. The numbers were not re-taken on `master`.
**Related**: [lanes and priority](lanes.md) (the benchmark and its knobs), [worker policy design](../../topics/concurrency-fibers/worker-policy-design.md) section 14 (the wake rule these numbers belong to), work chunks W02.15 and W02.16 in [concurrency and fibers](../../topics/concurrency-fibers/work.md), issue [#224](https://github.com/Heliogrim/Heliogrim-Engine/issues/224) (frame-time spikes).

Reference values for the frame loop under the scheduler, so a later change can be compared against a known state. Re-measure on the same host and build type before comparing; never compare Debug numbers with these.

## Workload

`Performance.Test` `LaneFloodBenchmark.DISABLED_Flood` (details on [lanes](lanes.md#debugging)): a chained `CompositePipeline` of 15 stages of 200 µs each; the first 8 stages fan out *width* children of 200 µs each. One frame is therefore 3 ms of serial stage work plus 8 × *width* × 200 µs of fan-out work (15.8 ms on one worker at width 8, 54.2 ms at width 32). Each run does 2,000 frames per load (60 s budget):

| Load | Meaning |
|---|---|
| idle | only the frame and an Interactive probe task (2 ms, every 50 ms) |
| flood-coop | plus a Background flood of 5 ms tasks, four per worker, that call `hg::checkpoint()` every 100 µs |
| flood-noncoop | the same flood without checkpoints |

| Knob | Values |
|---|---|
| Fan-out width (`HG_BENCH_FANOUT`) | 8, 32 |
| Shape (`HG_BENCH_SHAPE`) | 0 = push the children and wait on a `JoinCounter`; 1 = `parallelFor` shape, the stage takes part |
| Workers (`HG_BENCH_WORKERS`) | 1 (single core), 3 (low core count), 20 (high core count) |

## Results

5 runs per row, the 12 width × shape × worker combinations in shuffled order per run. Times in ms unless noted.

- **Min, Avg, Max, σ**: over every frame of every run (pooled; σ is the standard deviation of single frames).
- **p99**: mean of the per-run p99 frame times; **σ(p99)**: standard deviation of the per-run p99 across the runs (run-to-run spread).
- **> 30 ms**: frames over 30 ms, of all frames of the row.
- **Pickup p99**: fan-out pickup latency (push of the first child to start of the last), mean of the per-run p99, in µs.

| Width | Shape | Load | Workers | Runs | Frames/run | Min | Avg | Max | σ | p99 | σ(p99) | > 30 ms | Pickup p99 (µs) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 | 0 | idle | 1 | 5 | 2000 | 15.82 | 16.64 | 44.98 | 1.19 | 19.57 | 3.32 | 4 of 10000 | 3411 |
| 8 | 0 | idle | 3 | 5 | 2000 | 7.87 | 8.28 | 61.17 | 1.73 | 13.53 | 7.40 | 14 of 10000 | 891 |
| 8 | 0 | idle | 20 | 5 | 2000 | 4.95 | 5.19 | 14.49 | 0.38 | 6.03 | 1.18 | 0 of 10000 | 176 |
| 8 | 0 | flood-coop | 1 | 5 | 2000 | 15.82 | 16.84 | 103.04 | 2.05 | 21.89 | 6.54 | 23 of 10000 | 3432 |
| 8 | 0 | flood-coop | 3 | 5 | 2000 | 8.87 | 9.77 | 106.41 | 2.03 | 13.87 | 8.69 | 19 of 10000 | 964 |
| 8 | 0 | flood-coop | 20 | 5 | 2000 | 4.84 | 5.17 | 22.42 | 0.64 | 6.69 | 0.78 | 0 of 10000 | 251 |
| 8 | 0 | flood-noncoop | 1 | 5 | 2000 | 15.82 | 17.54 | 45.21 | 2.59 | 24.09 | 2.48 | 13 of 10000 | 8408 |
| 8 | 0 | flood-noncoop | 3 | 5 | 2000 | 9.26 | 10.09 | 130.77 | 3.05 | 15.50 | 11.40 | 29 of 10000 | 1330 |
| 8 | 0 | flood-noncoop | 20 | 5 | 2000 | 4.83 | 5.05 | 23.17 | 0.49 | 6.15 | 0.69 | 0 of 10000 | 193 |
| 8 | 1 | idle | 1 | 5 | 2000 | 15.82 | 17.01 | 115.77 | 3.25 | 24.98 | 11.24 | 86 of 10000 | 2140 |
| 8 | 1 | idle | 3 | 5 | 2000 | 7.88 | 8.10 | 22.30 | 0.37 | 8.95 | 1.14 | 0 of 10000 | 689 |
| 8 | 1 | idle | 20 | 5 | 2000 | 5.02 | 5.31 | 22.41 | 0.41 | 6.11 | 0.64 | 0 of 10000 | 174 |
| 8 | 1 | flood-coop | 1 | 5 | 2000 | 15.82 | 17.31 | 188.04 | 4.94 | 31.30 | 17.61 | 130 of 10000 | 2208 |
| 8 | 1 | flood-coop | 3 | 5 | 2000 | 8.87 | 9.58 | 33.86 | 0.91 | 11.96 | 4.31 | 3 of 10000 | 765 |
| 8 | 1 | flood-coop | 20 | 5 | 2000 | 4.90 | 5.40 | 43.62 | 1.26 | 8.64 | 5.80 | 6 of 10000 | 239 |
| 8 | 1 | flood-noncoop | 1 | 5 | 2000 | 15.82 | 17.70 | 99.63 | 3.05 | 26.80 | 6.18 | 58 of 10000 | 1943 |
| 8 | 1 | flood-noncoop | 3 | 5 | 2000 | 9.25 | 9.73 | 74.57 | 1.51 | 13.14 | 2.53 | 8 of 10000 | 1402 |
| 8 | 1 | flood-noncoop | 20 | 5 | 2000 | 4.88 | 5.54 | 95.93 | 2.20 | 10.69 | 9.30 | 13 of 10000 | 310 |
| 32 | 0 | idle | 1 | 5 | 1016 ¹ | 56.27 | 57.30 | 186.50 | 4.70 | 70.28 | 20.42 | all ¹ | 8808 |
| 32 | 0 | idle | 3 | 5 | 2000 | 20.70 | 21.75 | 149.53 | 4.15 | 33.47 | 19.56 | 202 of 10000 | 3159 |
| 32 | 0 | idle | 20 | 5 | 2000 | 6.52 | 7.52 | 60.17 | 2.18 | 14.21 | 7.14 | 14 of 10000 | 700 |
| 32 | 0 | flood-coop | 1 | 5 | 1034 ¹ | 54.71 | 57.57 | 226.61 | 3.85 | 65.41 | 9.11 | all ¹ | 9245 |
| 32 | 0 | flood-coop | 3 | 5 | 2000 | 21.86 | 23.13 | 130.43 | 3.66 | 34.47 | 11.85 | 188 of 10000 | 3224 |
| 32 | 0 | flood-coop | 20 | 5 | 2000 | 6.57 | 7.63 | 105.85 | 2.67 | 15.72 | 8.74 | 27 of 10000 | 891 |
| 32 | 0 | flood-noncoop | 1 | 5 | 966 ¹ | 56.27 | 60.82 | 156.23 | 6.31 | 81.92 | 20.35 | all ¹ | 13632 |
| 32 | 0 | flood-noncoop | 3 | 5 | 2000 | 25.91 | 27.66 | 165.58 | 5.24 | 40.85 | 24.90 | 303 of 10000 | 4397 |
| 32 | 0 | flood-noncoop | 20 | 5 | 2000 | 6.55 | 7.81 | 99.57 | 3.45 | 18.81 | 13.33 | 55 of 10000 | 758 |
| 32 | 1 | idle | 1 | 5 | 1027 ¹ | 54.44 | 57.10 | 123.44 | 2.53 | 64.41 | 9.89 | all ¹ | 7270 |
| 32 | 1 | idle | 3 | 5 | 2000 | 20.70 | 21.85 | 219.95 | 5.26 | 39.14 | 17.11 | 227 of 10000 | 3251 |
| 32 | 1 | idle | 20 | 5 | 2000 | 6.54 | 7.45 | 86.00 | 2.92 | 15.88 | 11.34 | 32 of 10000 | 706 |
| 32 | 1 | flood-coop | 1 | 5 | 1009 ¹ | 54.55 | 58.02 | 466.38 | 8.16 | 74.97 | 20.56 | all ¹ | 8224 |
| 32 | 1 | flood-coop | 3 | 5 | 2000 | 21.88 | 23.51 | 120.63 | 4.49 | 32.89 | 19.14 | 416 of 10000 | 3271 |
| 32 | 1 | flood-coop | 20 | 5 | 2000 | 6.59 | 8.18 | 110.53 | 4.88 | 23.46 | 20.61 | 88 of 10000 | 879 |
| 32 | 1 | flood-noncoop | 1 | 5 | 984 ¹ | 56.26 | 60.18 | 405.20 | 6.53 | 69.61 | 8.36 | all ¹ | 7276 |
| 32 | 1 | flood-noncoop | 3 | 5 | 1602 ² | 25.88 | 28.67 | 197.71 | 7.58 | 45.32 | 36.27 | 1134 of 9602 | 4082 |
| 32 | 1 | flood-noncoop | 20 | 5 | 2000 | 6.57 | 8.09 | 178.32 | 5.55 | 21.14 | 26.05 | 88 of 10000 | 814 |

¹ Width 32 on one worker needs about 55 ms per frame, so the 60 s budget ends the run after about 1,000 frames, and every frame is over 30 ms by construction; the count says nothing there. Run with `HG_BENCH_FRAMES` to get 2,000.
² One of the five runs finished 1,602 frames before the budget ran out; the others finished 2,000.

## Reading the numbers

- **Minimum is the work, not the scheduler.** On one worker the minimum equals the serial work (15.8 ms at width 8). At 20 workers width 8 gets to 4.8 ms against a critical path of 3 ms of stages plus 8 fan-outs of one 200 µs child each (4.6 ms), so the scheduling overhead per frame is about 0.2 ms.
- **The average is stable; the spread is in the tail.** σ of single frames is 0.4 to 8 ms, while p99 moves between runs by up to σ(p99) = 36 ms. A row's p99 therefore needs at least five runs before two builds can be compared, and a single run says little.
- **Frame-time spikes over 30 ms happen in every configuration**, including one worker without a flood (4 of 10,000 frames, max 45 ms). On one worker the scheduler has no wake decisions to get wrong (one worker, nothing to wake), so at least some of the tail is the host taking the CPU away. Spikes come in clusters: 45 % of the spikes follow another within two frames. See [Frame-time spikes](#frame-time-spikes).
- **Host noise.** The host ran other workloads; the same 20-worker width-32 idle row measured 8.3 ms at p99 in a single quieter run on 2026-11-23 against 14.2 ms here. Treat the table as an upper reference until it is re-taken on a quiet host.

## Frame-time spikes

Measured 2026-11-24 on the same build and host, after the table above (raw logs with the W02.15 run records, `task-7-*`, `task-8-*`).

**Process priority A/B.** The same benchmark, alternating priority class Normal and High per run, four runs each, cooperating flood:

| Config | Priority | Frames | > 30 ms | Mean | p99 per run | σ | Max |
|---|---|---|---|---|---|---|---|
| width 8, 1 worker, idle | Normal | 8000 | 45 | 16.73 | 18.0 / 37.0 / 18.0 / 18.0 | 1.78 | 72.4 |
| width 8, 1 worker, idle | High | 8000 | 0 | 16.52 | 18.1 / 18.0 / 18.0 / 18.0 | 0.94 | 18.5 |
| width 8, 1 worker, flood-coop | Normal | 8000 | 11 | 16.72 | 18.9 / 22.4 / 18.9 / 18.9 | 1.71 | 110.7 |
| width 8, 1 worker, flood-coop | High | 8000 | 0 | 16.65 | 18.9 / 18.9 / 18.9 / 18.9 | 1.12 | 19.4 |
| width 32, 20 workers, idle | Normal | 8000 | 14 | 6.91 | 7.2 / 27.0 / 7.8 / 7.6 | 1.09 | 61.9 |
| width 32, 20 workers, idle | High | 8000 | 0 | 6.69 | 7.2 / 6.9 / 7.0 / 6.9 | 0.10 | 7.7 |
| width 32, 20 workers, flood-coop | Normal | 8000 | 0 | 6.76 | 8.1 / 6.8 / 7.8 / 7.6 | 0.20 | 10.5 |
| width 32, 20 workers, flood-coop | High | 8000 | 0 | 6.75 | 7.2 / 7.2 / 7.1 / 7.0 | 0.14 | 18.3 |

At High priority no frame went over 30 ms (0 of 32,000), at Normal 70 did, and the one-worker case, where the scheduler wakes nobody, spikes as much as the 20-worker one. Spikes come in bursts that hit one run and spare the next (the p99 per run is 18 ms three times and 37 ms once), and the bursts line up with the other work on the host. **Reading: the spikes over 30 ms on this host are the OS pre-empting the benchmark threads for other processes, not the scheduler.** That also explains the W02.15 "after-only" tail (worker policy design 14.7.2): after ran last in every triple, when the other sessions were busiest. What this does not rule out: a smaller scheduler tail hidden under the host noise; W02.16 re-measures on a quiet host.

**Long runs.** 60,000 frames per load (width 8, 20 workers, Normal priority, about 5 minutes per load):

| Load | Frames | > 30 ms | Mean | p99 | σ | Max |
|---|---|---|---|---|---|---|
| idle | 60000 | 38 | 5.13 | 5.93 | 1.24 | 137.3 |
| flood-noncoop | 60000 | 36 | 5.05 | 6.63 | 1.27 | 102.2 |
| idle (second run) | 60000 | 0 | 5.08 | 5.43 | 0.11 | 7.2 |
| flood-coop (second run) | 60000 | 30 | 5.06 | 6.47 | 1.11 | 117.7 |

Spikes do not accumulate over time: the rate (0 to 0.06 %) matches the short runs, the mean does not drift over 5 minutes, and the spikes sit in a few bursts (for example 16 spikes between second 8 and 19 of the first idle run, then none listed). The second idle run had no spike at all in 60,000 frames. Memory over the second run (sampled every 9 s, 68 samples): private bytes 13.4 MB at start and 15.5 to 15.7 MB from the second minute to the end, working set 17.9 to 19.2 MB, handles 81 to 82, threads 24 to 27 (20 workers plus the flood, probe and watchdog threads). Nothing grows, so a longer run with more memory is not expected to fail; the fiber pool's unbounded growth ([limits](index.md#limits-and-known-issues)) is not reached by this workload, because it parks no fibers for long.

**For the engine:** the editor and game run at Normal priority beside other programs, so a player sees these spikes too. Raising the process or the frame-critical threads (worker policy design: OS priority for latency-critical affine threads, Q02.9) is the lever; whether workers should run above Normal is open in issue [#224](https://github.com/Heliogrim/Heliogrim-Engine/issues/224).

## Reproducing

From the engine checkout, RelWithDebInfo build (`cmake-build-relwithdebinfo-visual-studio-clang`, target `Heliogrim-Performance.Test`):

```sh
HG_BENCH_FANOUT=8 HG_BENCH_SHAPE=0 HG_BENCH_WORKERS=20 \
  ./dist/RelWithDebInfo/amd64-windows/Heliogrim-Performance.Test.exe \
  --gtest_also_run_disabled_tests --gtest_filter=LaneFloodBenchmark.DISABLED_Flood --gtest_color=no
```

Each load prints `frame time` min, mean, stddev, p50, p99 and max, `frames over 30 ms` with up to 16 spike frames and their time since start, fan-out pickup and completion, probe latency, Frame wait, reserve and wake calls. `HG_BENCH_FRAMES` sets the frame count (the budget is 60 s per 2,000 frames), `HG_BENCH_FLOOD_COOPERATES` limits the loads. The matrix driver and the table script used here are kept with the W02.15 run records (`task-6-driver.sh`, `task-6-summarize.py`); update this page with the same columns when the numbers are re-taken.
