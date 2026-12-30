# Observability (tracing)

**Status**: <span class="hg-status accepted">implemented</span> for spans, counters, the trace file, capture control, the `Heliogrim-Tool.Trace` converter and its worker view ([#461](https://github.com/Heliogrim/Heliogrim-Engine/issues/461), PR [#472](https://github.com/Heliogrim/Heliogrim-Engine/pull/472) merged). Task names on runs and park-site tags are not built.
**Verified against**: engine commit [`d985dace6`](https://github.com/Heliogrim/Heliogrim-Engine/commit/d985dace69345e45dd7760bf3256ebf5b2540689) (`master`), 2026-12-17. Snippets are taken from `Engine.Observability.Schedule` and the `Engine.Observability.Test` suites at that commit. The memory gauges ([#455](https://github.com/Heliogrim/Heliogrim-Engine/pull/455)) at [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60), 2026-12-26 (checked by reading the code; nothing was built or run).
**Modules**: `Engine.Observability`, `Engine.Observability.Schedule`, `Engine.Observability.Tool`, app `Tool.Trace.Main` (target `Heliogrim-Tool.Trace`); callers in `Engine.Core.Schedule`, `Editor.Main`.
**Related**: [observability design](../../topics/diagnostics-and-crash/observability-design.md) (the reasons), [exploration](../../topics/diagnostics-and-crash/observability-exploration.md), [ADR 0002](../../decisions/adr/0002-trace-profiler.md), [scheduler fibers and workers](../scheduler/fibers-and-workers.md), [memory](../memory/index.md) (publishes `mem.*` gauges).

## Overview

Spans mark scopes of code, counters and gauges mark values. While a capture runs, each thread writes them into its own ring. A background task drains the rings into one `.hgtrace` file once per frame. `Heliogrim-Tool.Trace` converts that file to Chrome trace JSON for [Perfetto](https://ui.perfetto.dev) or `chrome://tracing`. Use it to see where frame time goes, which fiber ran on which worker, and what a fiber waited for. Outside a capture a span costs one relaxed load.

```hg-diagram
flowchart LR
  Code["CoarseSpan / DetailSpan / Counter"] --> Ring["TraceRing per thread"]
  Sched["Scheduler switch hook"] --> Ring
  Ring -->|"drainFrame, Background lane"| File["trace.hgtrace"]
  File --> Reader["TraceReader (offline)"]
  Reader --> Tool["Heliogrim-Tool.Trace"]
  Tool --> Json["trace.json"] --> Perfetto
```

## Quick start

Capture 30 seconds of the editor, then convert and open it.

```powershell
Heliogrim-Editor.exe --trace=30
Heliogrim-Tool.Trace.exe convert logs/trace.hgtrace trace.json
Heliogrim-Tool.Trace.exe stats logs/trace.hgtrace
```

`stats` prints `intervals N  p50 .. ms  p95 .. ms  p99 .. ms  max .. ms` for the frame-to-frame times. Open `trace.json` at ui.perfetto.dev. The editor binary name and working directory depend on your build; the flag is parsed in `Editor.Main`.

Add a span to code:

```cpp
const obs::CoarseSpan<"Loop.TickTiming"> span {};
```

(from `TickTimingStage.cpp`; the span ends when the object leaves scope).

## Concepts

| Term | Meaning |
|---|---|
| Span | A scope with a name (`SpanSite`, one static per call site). Begin and End records go into the calling thread's ring. |
| Track | One fiber, or one thread without a fiber. A span stays on its fiber's track when the fiber migrates between workers. |
| Ring | One `TraceRing` per thread: single producer, overwrites the oldest record, never allocates. Slots are claimed on the first record and released when the thread exits. |
| Counter, gauge | `Counter<T>::add` (sum) and `Gauge<T>::set` (last value). Always on; sampled into the file once per `markFrame`. |
| Tier | Build-time: `Coarse` has `CoarseSpan` only. `Labeled` adds debugger labels (`LabeledSpan`). `Full` adds `DetailSpan`. |
| Frame marker | `markFrame(index)` updates the memory gauges, then writes a frame record and one counter record per metric; the frame driver calls it. It returns at once when no capture runs, so the [memory gauges](../memory/index.md#memory-in-a-trace) (`mem.render.*`, `mem.audio.*`) only move during a capture. |
| Run | One stretch a fiber ran on a worker: Resume until the next park, yield or done in that worker's ring. |

Tier defaults come from the build type (`HELIOGRIM_TRACE_TIER=Auto`): Release and MinSizeRel `Coarse`, RelWithDebInfo `Labeled`, everything else `Full`. Set `Coarse`, `Labeled` or `Full` to override.

### The two views

`convert` writes two processes into one JSON.

| Process | Tracks | Slices |
|---|---|---|
| pid 1 `Heliogrim` | One per fiber (`Fiber N`) | Spans, nested. `Suspended` slices while the fiber is parked. |
| pid 2 `Workers` | One per worker ring (`Worker N`) | One `Run` slice per fiber run (`args.fiber` names the fiber track). The fiber's spans are cut into the runs they overlap and nest under the `Run`. |

A span that crosses a park shows as one piece per worker it ran on. Zero-length runs are not drawn. Read the fiber view to follow one task over time, the worker view to see what each worker did and how busy it was.

## Recipes

### Capture a trace

From the command line: `--trace=<seconds>`. A zero, absent or malformed value records nothing (malformed is warned). The file is `trace.hgtrace` in a `logs` directory under the process working directory (`std::filesystem::current_path() / "logs"`, created if missing). An unattended capture records every frame.

In code, from `ObservabilityModule`:

```cpp
obs::startCapture({ .file = ::hg::move(file_), .duration = duration_, .sampleEveryFrames = 0u });
```

A positive `duration` ends the capture itself at the first `drainFrame` after the deadline. Otherwise call `stopCapture()`. Both return `Result<void, diag::Diagnostic>`; check it.

### Convert and open in Perfetto

`Heliogrim-Tool.Trace convert <in.hgtrace> <out.json>`, then load the JSON at ui.perfetto.dev or in `chrome://tracing`. Large traces are big: a 60 s Debug editor trace gave 77 MB of JSON and took 11 s.

### Read a trace in code with TraceReader

```cpp
const auto read = TraceReader::open(file.path);
ASSERT_TRUE(read.has_value());
EXPECT_EQ(read->frameMarksNs().size(), 1uz);
```

(from `FrameDrainTest.cpp`). Besides `frameMarksNs()` the reader gives `spans()`, `suspends()`, `runs()`, `counters()`, `frameTimesNs()`, `dropped()`, `ringlessThreads()`, `clock()` and `trackName()`. It is offline only (tool and tests), never on an engine path.

### Check a trace for import errors

Load the JSON in the Perfetto trace processor (Python package `perfetto`, `TraceProcessor(trace=...)`) and query:

```sql
select name, value from stats where value > 0 and severity in ('error','data_loss')
```

An empty result means Perfetto imported every slice. The same trace in the browser UI reports these as import errors.

## Reference

| Item | Does | Source |
|---|---|---|
| `CoarseSpan<"Name">`, `DetailSpan<"Name">` | Scoped span; `DetailSpan` is empty below `Full` | [Span.ccm](https://github.com/Heliogrim/Heliogrim-Engine/blob/d985dace69345e45dd7760bf3256ebf5b2540689/src/Engine.Observability/Span.ccm) |
| `LabeledSpan`, `LabelSink` | Coarse span plus debugger label on a sink | [Label.ccm](https://github.com/Heliogrim/Heliogrim-Engine/blob/d985dace69345e45dd7760bf3256ebf5b2540689/src/Engine.Observability/Label.ccm) |
| `Counter<T>`, `Gauge<T>` | Static metrics, intrusive list, registered on first use | [Counter.ccm](https://github.com/Heliogrim/Heliogrim-Engine/blob/d985dace69345e45dd7760bf3256ebf5b2540689/src/Engine.Observability/Counter.ccm) |
| `initObservability(workers, ringRecords = 16384)` | Allocates `workers + 64` rings; once per process, storage is kept | [Capture.ccm](https://github.com/Heliogrim/Heliogrim-Engine/blob/d985dace69345e45dd7760bf3256ebf5b2540689/src/Engine.Observability/Capture.ccm) |
| `startCapture(CaptureOptions)`, `stopCapture()` | Single controller thread; `file`, `duration`, `sampleEveryFrames` | same |
| `markFrame`, `submitFrameDrain`, `drainFrame` | Frame marker, background drain task, one drain pass | [Frame.ccm](https://github.com/Heliogrim/Heliogrim-Engine/blob/d985dace69345e45dd7760bf3256ebf5b2540689/src/Engine.Observability/Frame.ccm) |
| `TraceReader::open` | Reads a file, merges rings by time | [TraceReader.ccm](https://github.com/Heliogrim/Heliogrim-Engine/blob/d985dace69345e45dd7760bf3256ebf5b2540689/src/Engine.Observability/TraceReader.ccm) |
| `toChromeJson`, `frameStats` | Converter and percentiles | [Engine.Observability.Tool](https://github.com/Heliogrim/Heliogrim-Engine/tree/d985dace69345e45dd7760bf3256ebf5b2540689/src/Engine.Observability.Tool) |

`CaptureOptions`: `file` empty records into the rings only; `duration` zero runs until `stopCapture`; `sampleEveryFrames` N keeps the span gate closed except one frame in N (default 60 at `Labeled`, else 0). Diagnostic codes: `OBS0001` not initialised, `OBS0002` already capturing, `OBS0007` trace write failed (others: ring pool exhausted, name arena full, trace unreadable, trace newer than reader).

## How it works

- `traceBegin` and `traceEnd` write a 32-byte `Record` (`time`, `id`, `payload`, `track`, `kind`) into the thread's ring. The gate is one relaxed load of `captureEpoch`; zero means no capture.
- Record kinds: Begin, End, Suspend, Resume, Counter, Frame, Instant.
- The scheduler's `traceSwitchHook` calls `onSwitch` in `Capture.cpp`. It writes Resume (payload = ring index) and Suspend (payload 0 park, 1 yield, 2 done) into the ring of the switching thread.
- `TickTimingStage` calls `markFrame` then `submitFrameDrain` once per frame. The drain runs as a Background-lane task, so file I/O never stalls a frame. Only one drain runs at a time; a second one skips.
- `TraceWriter` appends chunks (`Sites`, `Tracks`, `Counters`, `Records`, `Dropped`, `End`), each flushed whole, so a killed process leaves a readable prefix. The `Records` chunk stores the ring index; the reader keeps it.
- `TraceReader` merges rings by time and builds spans with parents, parks (`suspends()`) and runs (`runs()`, `RunEvent { track, worker, beginNs, endNs }`, global begin order). Unmatched records at both ends of a capture are accepted.
- Clock skew across cores can order a Resume before its Suspend. Runs are keyed per ring, so runs on one worker never overlap. A done Suspend drops a park left pending by skew.
- `toChromeJson` cuts each fiber's spans at the run bounds to build the worker view.

## Debugging

- **Perfetto reports `slice_spill_overlapping_complete_event`.** Worker tid is ring + 1, not the ring index. Perfetto treats tid 0 as its idle (swapper) thread and merged such slices into another track. The track name still reads `Worker <ring>`. If you add a track, never use tid 0.
- **Empty or missing file.** `startCapture` returned `OBS0001` (no `initObservability`) or `OBS0002`. Check the result; the CLI path logs a warning.
- **`OBS0007` at stop.** The writer failed (disk, path). The error is sticky and only `stopCapture` (or the timed end in `drainFrame`, as a warning) reports it.
- **Missing spans.** A `DetailSpan` compiles out below `Full`. A thread that found no ring (all slots taken) loses its spans; `ringlessThreads()` counts them. Overwritten records show in `dropped()`.
- **Timed capture never ends.** It ends at the first `drainFrame` after the deadline, so it needs the frame driver.

Measured on a 60 s idle-editor trace, Debug build: 122 fiber tracks, 20 worker tracks, 313,071 runs (equal to the raw Resume count), 147,290 span pieces, 0 partial overlaps. Perfetto trace_processor v59.1 reported no error stats. Workers were about 7% busy each. Conversion took 11 s, the JSON is 77 MB.

## Limits and known issues

- A lost Suspend (ring overrun) keeps a run open until that worker's next Resume, so idle time can show as busy. A lost Resume followed by a done Suspend drops the park.
- Runs carry no task name, and parks carry no park-site tag. Both need new capture data; left for later in [#461](https://github.com/Heliogrim/Heliogrim-Engine/issues/461).
- Ring storage is allocated once per process and never freed, so a ring may be written briefly after `stopCapture`.
- `startCapture` and `stopCapture` are not safe to race each other.
- `--trace` is a stopgap until the CLI package exists.

## Changing

Start in `src/Engine.Observability` (capture and ring), `TraceWriter.cpp` and `TraceReader.cpp` (file format, version `traceFormatVersion = 1`), and `Engine.Observability.Tool/Convert.cpp` (views). Bump or skip chunk kinds carefully: readers skip unknown kinds. Tests are in `Engine.Observability.Test`: `Capture`, `Clock`, `Counter`, `FrameDrain`, `Label`, `MemoryCounters`, `Ring`, `Span`, `TraceFile`, `TraceTool` (the worker view is covered by `JsonCutsSpanAtParkAcrossWorkers`, `JsonWorkerEdgeCases`, `JsonCutsSpanAgainstNonMonotonicRunEnds`). Re-verify against a trace in Perfetto after changing the converter.
