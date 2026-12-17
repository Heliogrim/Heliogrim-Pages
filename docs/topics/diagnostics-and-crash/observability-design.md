# Observability: Spans, Trace Rings and Trace File (Design)

**Status**: design, written 2026-12-03, **accepted by the owner 2026-12-09**, rulings folded in (section 2) (work chunk [W04.1](work.md), issue [#86](https://github.com/Heliogrim/Heliogrim-Engine/issues/86)). Builds on the [observability exploration](observability-exploration.md) sections 2 to 4, the [scheduler waitables design](../concurrency-fibers/scheduler-waitable-design.md) section 7 (fiber control block) and the [research page](research.md). The implementation plan (W04.2) lives untracked in the engine checkout: `docs/superpowers/plans/2026-12-03-observability.md`. Measurement spike: branch `spike/observability-gate` (`bcb386ce3`, not for merge).

What is built, and how to use it: [observability system page](../../systems/observability/index.md).

Markers: **Decided** = owner ruling (quoted). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

The JSON trace profiler, the stopwatch and their macros are gone (ADR 0002) and nothing replaced them. Every battle-plan system states "done when" budgets in milliseconds, and none of them can be checked without spans, counters and a trace that CI can read. This design fixes the contract W04.2 builds: a macro-free span API whose inactive cost is one relaxed load and an untaken branch, per-worker rings that never block or allocate, a binary trace file with a Perfetto converter, frame-time percentiles in CI, and fiber-correct attribution when a task suspends on one worker and resumes on another.

**Goals**

- Spans that nest correctly across fiber switches and worker migration, attributed to one logical track per fiber.
- An inactive gate below a stated budget, measured on this machine (section 3).
- Typed counters registered once; frame markers that align tracks.
- A trace file that the converter turns into Perfetto-importable JSON and that a CI step reads for p50, p95 and p99 frame times.
- GPU stage names visible in RGP captures through `VK_EXT_debug_utils` labels.
- Three build tiers chosen at compile time.

**Non-goals** (this design): OTLP export and server metrics (W04.3, behind S58), crash log ring (W06.2 consumes the ring contract), memory reports (S08), metered runs (S59, ruled), GPU timestamp queries and calibrated GPU lanes, sampling profilers, the in-editor viewer (waits for S43, ruled).

**Anti-goals**: a macro in user code; an allocation, lock or string format on the span path; a `thread_local` read that can survive a fiber switch; a span that can end without its begin or begin without its end on the producer side; an `Engine.Observability` dependency on a graphics bundle.

## 2. Binding rulings

**Decided** (owner, [work page decisions 2026-11-08](work.md#decisions-2026-11-08), verbatim):

- **Q04.1**: "Own binary trace format plus a Perfetto converter; in-editor viewer waits for S43. The owner also profiles with Radeon Developer Panel (RGP) and AMD uProf, so spans should also be emitted as `VK_EXT_debug_utils` labels so RGP captures show the engine's stage names."
- **Q04.2**: "Overwrite oldest with a dropped-count counter."
- **Q04.3**: "Metered runs belong to S59, not S04. Scope as the owner states it: pre-determined, pre-coded or recorded runs with a deterministic time source, checkpointed, compared within tolerance bands rather than bit-perfect, for end-to-end visual and performance regression checks (for example repeating a fixed run after a shader or material change). S04 contributes the trace file and percentiles, S26 the image comparison, S61 the scene fixtures."

**Decided** (owner, 2026-12-09, on the section 14 calls):

- **Retail spans**: Retail keeps coarse spans (the issue's wording wins over the exploration's). The tier a span survives must be visible at the call site, "similar to `::assertrt(..)` vs `::assertd(...)`". Section 5.2 therefore has two named span types instead of a level parameter.
- **GPU labels**: "Always on debug, profile and playtest tiers. Probably not on release-tier, but we can argue." Labels ignore the capture gate in those tiers; Release emits none (section 5.5). Release labels stay open for a later argument.
- **Layering**: the `Engine.Observability` → `Engine.Scheduler` edge is accepted (section 4).
- **Module and namespace**: `Engine.Observability` is new, so it is a C++ named module from the start (no headers), and every profiling type and function lives in `hg::engine::obs`, never in the `::hg` root namespace (section 4).
- **Old profiler**: removed ahead of W04.2 as its own package (Q-008, ruled A); on `master` as `e94c6680e` (section 12).

Also binding: [ADR 0002](../../decisions/adr/0002-trace-profiler.md) (drop the old profiler, stopwatch and macros; S04 replaces them; this design plans the removal of the 15 users, section 12), [ADR 0007](../../decisions/adr/0007-diagnostics-at-boundaries.md) (diagnostics at boundaries: trace setup failures surface as a `Diagnostic` at `Observability` init, never on the span path), [ADR 0009](../../decisions/adr/0009-explicit-allocators.md) (rings and the name table come from one tagged allocation made at init), the bundle layering on the work page (`Engine.Diagnostics` at the bottom, `Engine.Logging` on it, `Engine.Observability` on both), no licensed or paid software, perf measured on optimized builds only.

## 3. Measurements

Hardware: AMD Ryzen 9 5900X (12 cores, 24 threads), 32 GB, Windows 11 Pro 26300. Compiler clang-cl 22.1.3, `/O2 /Zi /DNDEBUG` (the RelWithDebInfo optimisation level), no `-march`. Spike: `spike/observability-gate/GateBench.cpp`, 50 M iterations, 9 repetitions per row after a warm-up, thread priority highest. Each iteration calls one `noinline` function so the loop is not folded away; the baseline is that loop alone. The machine was shared with other build and index jobs (CPU load 82 % when sampled), so the numbers are upper bounds; the spread is over three full runs.

| Case (per span, begin plus end) | Median over baseline, ns | Spread of medians over 3 runs |
|---|---|---|
| Gate off, static site (NTTP name, the proposed form) | **0.0** | −0.06 to +0.03 |
| Gate off, name object built per call (`consteval` `SpanName` temporary) | 0.2 to 0.4 | 0.19 to 0.44 |
| Gate on, record write to a per-thread ring, `rdtsc` timestamps | **16.2** | 15.5 to 16.4 |
| Gate on, 4 threads at once, own rings | 21.7 absolute (about 20.5 over baseline) | per-thread medians 20.9 to 22.2 |
| One `__rdtsc` | 6.5 | single run |
| One `QueryPerformanceCounter` | 16.6 | single run |
| One `std::chrono::steady_clock::now` | 18.7 | single run |

Readings:

- The gate-off span with a static site is not measurable against the loop: the load and the untaken branch hide in the out-of-order window. The temporary-name form costs three stores per call because the address of the name escapes into the cold path; that is why the API takes a static site (section 5.1).
- An active span is two timestamps plus two 32-byte stores. `rdtsc` dominates; QPC would cost about 20 ns more per span.
- Across modules: a two-TU named-module check (`spike/observability-gate/module-check`) confirms that a span template on `"Render.Compile"` instantiated in two TUs that import the same module yields one site address, and different names yield different ones.

**Budgets** (Proposal; W04.2 records both in its PR from the same benchmark promoted into `Engine.Observability.Test`, RelWithDebInfo, test target compiled with `HELIOGRIM_TRACE_TIER=Profile`):

| Budget | Value | Measured |
|---|---|---|
| Inactive gate, per span, over baseline | ≤ 1 ns | 0.0 |
| Active span, begin plus end, single thread | ≤ 30 ns | 16.2 |

## 4. Bundles and layering

```hg-diagram
flowchart LR
  Common[Engine.Common] --> Diagnostics[Engine.Diagnostics]
  Diagnostics --> Logging[Engine.Logging]
  Scheduler[Engine.Scheduler] --> Observability[Engine.Observability]
  Logging --> Observability
  Observability --> GfxLabels["Engine.Graphics: CommandLabelSink"]
  Observability --> Tool["Heliogrim-TraceTool: convert, stats"]
```

- `Engine.Observability` (new, named module, L2 service): `SpanSite`, `CoarseSpan`, `DetailSpan`, `TraceTier`, `Counter`, `Gauge`, `markFrame`, `TraceRing`, `TraceWriter`, `TraceReader`, `LabelSink`, capture control. It depends on `Engine.Common`, `Engine.Diagnostics`, `Engine.Logging`, `Engine.Scheduler`, and on nothing in graphics. The `Engine.Scheduler` edge is new (**Decided**, owner 2026-12-09): the work page's layering names only `Engine.Diagnostics` and `Engine.Logging` below `Engine.Observability`. It is needed for `fiber::self::current()`, the `Fiber::traceTrack` field and the switch hook types (6.1, 6.3).
- **Module form and namespace** (**Decided**, owner 2026-12-09): `Engine.Observability` is a hand-written named module per STYLE.md: one `CxxModule.ixx` primary interface (`export module Engine.Observability;` plus `export import :…;`), one `.ccm` partition per area (`:Site`, `:Span`, `:Tier`, `:Record`, `:TraceRing`, `:Clock`, `:Capture`, `:Codes`, `:Counter`, `:Frame`, `:TraceFile`, `:TraceReader`, `:Label`), `.cpp` implementation units; no `.hpp` except a macro-only one if ever needed. Consumers `import Engine.Observability;`. Every exported name (`CoarseSpan`, `DetailSpan`, `SpanSite`, `FixedName`, `TraceTier`, `traceTier`, `registerSite`, `Counter`, `Gauge`, `markFrame`, `LabelSink`, `LabeledSpan`, `startCapture`, `stopCapture`, `CaptureOptions`, reader and writer) and every internal one (`captureEpoch`, `traceBegin`, `traceEnd`, rings, drainer) is in `namespace hg::engine::obs`; nothing is added to `::hg`. Bare names in this document mean that namespace. The scheduler-side pieces stay in the scheduler's namespace (`hg::engine::scheduler::traceSwitchHook`, `Fiber::traceTrack`), and `CommandLabelSink` in the graphics namespace.
- `Engine.Scheduler` gains one plain-data field in `Fiber` (section 6.1) and one switch hook (section 6.3). It does not import `Engine.Observability`; `Observability` installs the hook at capture start and clears it at stop.
- The graphics side owns the Vulkan label emitter: it implements `LabelSink` (section 5.5). The dependency points from graphics to observability, as required.
- `Heliogrim-TraceTool` (new executable in `tools/`, C++) links `Engine.Observability` for the reader and has two commands: `convert` (Perfetto JSON) and `stats` (frame-time percentiles).

## 5. API

### 5.1 Names and sites (Proposal)

```cpp
// Engine.Observability, exported, namespace hg::engine::obs
struct SpanSite {
    const char* name; // static storage, UTF-8, "Domain.Stage.Step"
};

template <FixedName Name> class CoarseSpan; // every tier:   CoarseSpan<"Loop.Update"> span {};
template <FixedName Name> class DetailSpan; // Profile only: DetailSpan<"Render.Graph.Compile"> span {};
```

- The name is a string literal passed as a class-type non-type template parameter. The template parameter object has static storage, so `&site` is a constant address and the gate-off path stores nothing. This fixes the exploration's compile problem (section 3 there: a constructor parameter is not a constant expression).
- The site identity is only used for interning. In a build with several DLLs the same name can have two sites; the writer interns by content, so duplicates are harmless.
- Source location is **not** recorded (Proposal). A call-site `std::source_location` cannot be made static without a per-site declaration, and a runtime copy defeats the gate-off measurement. Names are unique by convention; a search finds the literal. If locations become necessary, a `SpanSite` can gain `file` and `line` filled from a declared `static constexpr` site, at no gate cost.
- Runtime names (render-graph passes, asset names): `registerSite(string_view) -> ref<const SpanSite>` copies the name once into the observability name arena and returns a stable site; the span takes it by reference: `DetailSpan<> span { site }` (or `CoarseSpan<>`). Registration is a cold path (render-graph compile, asset load), never per frame.
- The name arena is part of the one init allocation (ADR 0009): default 64 KiB, set through `CaptureOptions`/`Engine.Config`. When it is full, `registerSite` logs one `OBS` diagnostic (once per run) and returns a shared fallback site named `<unregistered>`; spans keep working, only their names collapse. It never grows.

### 5.2 `CoarseSpan` and `DetailSpan` (Decided split, Proposal shape)

```cpp
// CoarseSpan: compiled in every tier, Retail included (like ::assertrt)
// DetailSpan: compiled in the Profile tier only (like ::assertd)
template <FixedName Name = FixedName { "" }>
class CoarseSpan {
public:
    CoarseSpan() noexcept;                              // static site from Name
    explicit CoarseSpan(ref<const SpanSite> site_) noexcept;    // registered site
    ~CoarseSpan() noexcept;
    // not copyable, not movable
private:
    u64 _token; // span id, 0 when this span did not begin
};
```

- Constructor: `if (captureEpoch.load(relaxed) != 0) [[unlikely]] _token = traceBegin(site);`. Destructor: `if (_token != 0) [[unlikely]] traceEnd(_token);`.
- `traceBegin` and `traceEnd` are out-of-line (`noinline`) functions in `Engine.Observability`. They read the current ring and fiber cursor inside the call, never in the caller, so no TLS address computed before a fiber switch is reused after it (the TLS caching bug class in the [fiber exploration](../concurrency-fibers/fiber-scheduler-exploration.md), [LLVM #47179](https://github.com/llvm/llvm-project/issues/47179)).
- **Token rule** (fixes the exploration's toggled-gate problem): the span ends only if it began. A capture that starts while a span is open produces no end for it; a capture that stops while a span is open still writes the end (the rings outlive the capture), and the reader drops ends whose begin it never saw and closes begins without an end at the capture's stop time, flagged `openAtStop`. No per-lane depth counter is needed.
- The tier a span survives is in its type name, not in a defaulted parameter (owner, 2026-12-09): `CoarseSpan` for frame, engine-loop stages and render-graph passes; `DetailSpan` for everything else. `DetailSpan` has the same members and is an empty type with trivial constructor and destructor outside the Profile tier, so it costs nothing there (section 10). **Builder's call**: both may share one internal template; only the two names are exported.
- Spans are scope-bound by construction: no manual begin and end calls exist in the public API.
- A span that also emits a GPU label is a separate type, `LabeledSpan` (section 5.5), so the span types keep their single member and its gate-off cost.

### 5.3 Counters and gauges (Proposal)

```cpp
constinit Counter<u64> drawCalls { "Render.DrawCalls" };   // registered on first add/set
drawCalls.add(n);                                           // relaxed fetch_add
constinit Gauge<u64> residentBytes { "Streaming.ResidentBytes" };
residentBytes.set(v);                                       // relaxed store
```

- Registration is lazy: the first `add` or `set` pushes the metric onto a `constinit` intrusive list with one lock-free compare-exchange (no allocation, no static-init order). Nodes are never removed, so the frame marker can walk the list during a capture; a metric that is never touched never appears in a trace, and one touched mid-capture appears from the next frame (the reader's "on first sight" model, section 8). (Changed during W04.2, 2026-12-09.) The value is one `std::atomic<T>`; `add` and `set` are relaxed and always on, in every tier (cheap enough to keep, and Retail keeps "atomic counters only" from the exploration).
- Counters are sampled, not streamed: at each frame marker, when a capture runs, the drainer writes one `Counter` record per registered counter. Per-event counter records would multiply ring traffic for no reader that needs them.
- Histograms are not a runtime type in this design: percentiles come from spans and frame markers in the reader. HDR histograms for OTLP belong to W04.3.
- Contention: a counter touched by many workers per frame contends on one line. **Builder's call**: if a W04.2 benchmark shows it, shard the counter per worker and sum at sampling time.

### 5.4 Frame markers

`markFrame(u64 frameIndex)` writes a `Frame` record into the calling ring and samples the counters. It is called once per engine-loop frame by the loop owner in `Engine.Core.Schedule` (above `Engine.Scheduler`; `Engine.Core` itself is below the scheduler and cannot import `Engine.Observability`), and by the render submission for GPU-side frames later. The reader aligns tracks on frame records; frame time is the delta between consecutive `Frame` records of the loop's track.

### 5.5 `VK_EXT_debug_utils` labels (Decided intent and tiers, Proposal shape)

Q04.1 asks for engine stage names in RGP captures. RGP shows command-buffer labels, so labels belong on command buffers, not on the CPU timeline.

```cpp
// Engine.Observability, exported, namespace hg::engine::obs
class LabelSink {
public:
    virtual void beginLabel(ref<const SpanSite> site_) noexcept = 0;
    virtual void endLabel() noexcept = 0;
};

// Engine.Graphics (implements it over one command buffer)
class CommandLabelSink final : public obs::LabelSink { ... }; // vkCmdBegin/EndDebugUtilsLabelEXT
```

- `LabeledSpan { ref<const SpanSite>, ref<LabelSink> }` holds a `CoarseSpan<>` and the sink reference; it calls `beginLabel` in its constructor and `endLabel` in its destructor. It emits the label regardless of the capture gate (**Decided**, owner 2026-12-09, in the Debug, Profile and Playtest tiers): an RGP capture is started outside the engine, so labels cannot wait for our capture. The CPU-side record still follows the gate.
- Graphics creates a `CommandLabelSink` only when the device enabled `VK_EXT_debug_utils`, which happens in the Playtest and Profile tiers; in Retail, and when the extension is missing, the render graph passes no sink and nothing is emitted. Release labels: "probably not ..., but we can argue" (owner); revisit only on a concrete RGP-on-Release need.
- First user: the render-graph pass executor wraps each pass in `LabeledSpan span { passSite, labels }` with the pass name registered at graph compile.
- The direction is graphics → observability; `Engine.Observability` never sees a Vulkan type.

## 6. Fiber context and tracks

### 6.1 Where the context lives (Proposal)

There is no `FiberContext` type on master: W02.1 put the context fields (`task`, `schedule`, `boost`, `parkNode`, `cancellation`, `sliceStart`) directly into the `Fiber` control block ([waitables design](../concurrency-fibers/scheduler-waitable-design.md) section 7). This design follows that and adds one plain-data member, owned by `Engine.Scheduler`:

```cpp
struct Fiber {
    // ... existing members ...
    /** Trace track id of this fiber, stamped once at fiber creation; Engine.Scheduler owns it. */
    u32 traceTrack = 0;
};
```

- The track id moves with the fiber on migration because it is part of the control block, which is the point of keeping it there instead of in TLS.
- Off a fiber (a worker's root fiber, the main thread, affine threads) `fiber::self::current()` returns null; `traceBegin` then uses the thread's track from a `thread_local`. Threads do not migrate, so `thread_local` is legal there.
- No parent is stored. Spans are scope-bound and a fiber runs one task at a time, so spans nest strictly per track: the reader rebuilds parents from the per-track order of `Begin` and `End` after merging rings by timestamp. The token is the span id alone (8 bytes in the span object). A "current span" slot for the crash ring (W06.2) can be added to `Fiber` then; nothing here needs it.

### 6.2 Tracks

- A track is a fiber, not a thread. Fibers are pooled and run many tasks one after another, so a fiber track reads like a thread track of serial work. Track ids: `FiberPool::acquireNew` stamps `traceTrack` from a relaxed `std::atomic<u32>` counter starting at 1 (the pool deletes and recreates fibers, so there is no stable slot index; a recreated fiber gets a new track, ids are never reused); `0x8000'0000 | threadIndex` for plain threads. The writer emits a `Tracks` entry the first time a track appears in a drained block, like sites, so the chunk holds only tracks seen in the capture. Track names are synthesised as `Fiber N` or `Thread N` when the track first appears (W04.2, 2026-12-09); named threads (`Main`, `IO`) are a later addition (builder's call).
- The issue's span field `lane` is called `track` here, because `Lane` already names the scheduler's priority queues (`eFrame`, `eInteractive`, `eBackground`).

### 6.3 Suspension and migration

Records go to the ring of the worker that is running when they are written. A span that begins on worker A, parks, and resumes on worker B has its begin in ring A and its end in ring B; both carry the same track and span id, and the reader merges all rings by timestamp.

The scheduler writes two more records while a capture runs, at the switch points it already has (`Worker` launch and resume, `fiber::park`, `yield`, task completion). It does this through one hook, `scheduler::traceSwitchHook` (a function pointer of type `void (*)(SwitchEvent, ptr<fiber::Fiber>)`, no worker parameter: the hook runs on the switching thread and reads that thread's ring and worker index inside the call; the spike did not measure the hook, only the gate and the record write; next to the existing `worker::debugPostSwitchHook`), null when no capture runs, checked with `[[unlikely]]`; `Observability` installs it. `fiber::park` and `self::yield` call it on the fiber, before they switch out, so the `Suspend` time is the real start of the park and its reason is known there; the worker calls it with `Resume` before switching in and with `Suspend { done }` when a task completes:

- `Resume { track, worker }` on the resuming worker's ring before switching into the fiber.
- `Suspend { track, reason }` on the current ring right before switching out (`park`, `yield`, `done`).

**Treatment of suspended time** (Proposal, the issue asks for it documented and tested): a span's duration is wall time, `end − begin`, including time the fiber was parked. The reader also derives `active = wall − Σ(suspended intervals of the track inside the span)` and reports both. The converter draws the span unbroken on its fiber track and draws each suspended interval as a `Suspended` slice nested inside it, so a viewer sees where the time went. Frame-time percentiles use wall time.

Timestamps from different cores are comparable because the TSC is invariant and synchronised on current x86 parts. `Observability` init checks the CPUID invariant-TSC bit; without it the clock falls back to QPC (about 20 ns more per span, section 3) and the file header says which clock was used.

## 7. Trace ring and overflow

- **Record**: 32 bytes, fixed layout, `static_assert`ed:

  | Field | Type | Meaning per kind |
  |---|---|---|
  | `time` | u64 | TSC (or QPC) at the event |
  | `id` | u64 | span id (`Begin`, `End`), counter id (`Counter`), frame index (`Frame`), site key (`Instant`) |
  | `payload` | u64 | `Begin`: site key; `Counter`: value bits; `Resume`: worker index; `Suspend`: reason (`park`, `yield`, `done`); otherwise 0 |
  | `track` | u32 | track id |
  | `kind` | u8 | `Begin`, `End`, `Suspend`, `Resume`, `Counter`, `Frame`, `Instant` |
  | padding | 3 bytes | zero |

  The site key is a handle: the site's address as an integer, mapped to its name through the `Sites` chunk; no pointer is dereferenced outside the process.
- Span ids: `(ringIndex << 48) | sequence`, unique across rings without a shared counter.
- **Ring**: one per worker, plus a fixed pool of rings for plain and affine threads registered on first use (64 slots, **Builder's call**). Capacity a power of two, default 16 384 records (512 KiB) per ring, configurable through `Engine.Config`. All rings come from one tagged allocation at `Observability` init (ADR 0009); none is allocated later.
- **Producer**: the only writer of its ring is the thread that owns it. It stores `claim = h+1` (relaxed), issues a release fence, writes the slot with relaxed atomic stores, then stores `head = h+1` (release). No compare-exchange, no lock, no wait. (Corrected during W04.2, 2026-12-09: the slot write is announced through `claim` so the drainer can discard it.)
- **Overflow** (Decided, Q04.2): overwrite oldest. The producer never checks the consumer.
- **Drainer**: a Background-lane task runs at each frame marker while a capture runs, and once at capture stop. Per ring: `h1 = head.load(acquire)`; copy `[max(tail, h1 − capacity), h1)` with relaxed atomic loads; acquire fence; `c = claim.load(relaxed)`; records with index `< c − capacity` may have been overwritten during the copy and are discarded. Everything lost (overrun before the copy plus discarded after) is added to the ring's `dropped` count, which the writer stores as a `Dropped` chunk and the reader reports (the dropped-count counter of Q04.2). `tail` = end of the copied range. (Corrected during W04.2, 2026-12-09: re-reading only `head` kept the slot the producer was writing.)
- **Builder's call**: drainer cadence beyond "every frame" if a 512 KiB ring overruns within a frame in Profile tier; the dropped count shows it.

## 8. Trace file format (Proposal)

Own binary format (Decided, Q04.1). Little-endian, chunked, written append-only by `TraceWriter` from the drainer; no engine serialiser, because the writer must stay allocation-free per record and needs no reflection.

| Part | Content |
|---|---|
| Header | magic `HGTR`, format version u16, clock kind (TSC or QPC), ticks per second (calibrated against QPC over 50 ms at capture start), clock value and UTC wall time at start, build tier, engine name string (`Heliogrim`; the engine has no build-version constant yet, W04.2 2026-12-09) |
| `Sites` chunk | site key (u64) → UTF-8 name; emitted the first time a site appears in a drained block |
| `Tracks` chunk | track id → kind (fiber, thread) and name |
| `Counters` chunk | counter id → name and value type |
| `Records` chunk | ring index, record count, raw 32-byte records |
| `Dropped` chunk | ring index, records lost since the last `Dropped` chunk |
| `End` chunk | stop time and the number of threads that ran without a ring (`OBS0004`); written on clean stop. A file without it is read up to the last complete chunk |

- Each chunk is `{ kind: u16, flags: u16, size: u32 }` plus payload, so a reader skips kinds it does not know. Version changes are forward only (a newer reader reads older files).
- Files go to `<user data>/traces/<UTC>-<tier>.hgtrace`. Absolute paths are not stored in the file (it may leave the machine, see W06.2 paths ruling).

## 9. Converter and CI percentiles

- `Heliogrim-TraceTool convert <in.hgtrace> <out.json>` writes Chrome JSON trace events that Perfetto imports: `M` events for process and track names, `X` complete slices per span on its fiber track (`tid` = track id), nested `Suspended` slices (section 6.3), `C` counter events at frame samples, `I` instants for frame markers and dropped counts. One synthetic track per fiber, never per OS thread, because per-thread nesting breaks under migration ([research page](research.md) section 5).
- `Heliogrim-TraceTool stats <in.hgtrace>` prints frame count, p50, p95, p99 and max frame time (nearest-rank), dropped records per ring, and open-at-stop spans, as text and as JSON (`--json`) for CI. The CI job that runs a scenario and stores the trace belongs to S62 (W62.x); this tool is its reader.
- A Perfetto protobuf exporter is out of scope (research verdict **Can**, not needed for the converter target).

## 10. Build tiers (Proposal)

`TraceTier` is a compile-time constant from CMake (`HELIOGRIM_TRACE_TIER`), defaulting by configuration:

| Tier | Default for | Spans compiled | Capture | Labels | Counters |
|---|---|---|---|---|---|
| Retail | `Release` | `CoarseSpan` | off at start; can be started by command | no (`debug_utils` off) | yes |
| Playtest | `RelWithDebInfo` | `CoarseSpan` | sampling: one frame in N (config, default 60), armed and disarmed by `markFrame` | yes | yes |
| Profile | `Profile`, `Debug` | `CoarseSpan`, `DetailSpan` | on demand, every frame | yes | yes |

- Sampling arms the gate for one frame at a frame boundary; the token rule (5.2) keeps spans balanced across the toggles.
- The issue says "Retail (coarse spans only)"; the exploration said "Retail: no tracing, atomic counters only". **Decided** (owner, 2026-12-09): the issue wins, with capture off by default, so a Retail build pays the gate-off cost (not measurable, section 3) on `CoarseSpan` only, and the call site shows which spans those are.
- The old `_PROFILING` define and the `Profile` configuration stay; `HELIOGRIM_TRACE_TIER` is independent of them.

## 11. Capture control

`obs::startCapture(CaptureOptions)` and `stopCapture()`: start calibrates the clock, writes header, sites seen so far, tracks and counters, then sets `captureEpoch` to a new non-zero value (release). Stop sets it to 0, runs a final drain and writes `End`. Errors (file cannot be opened, rings not initialised) return `Result<void, Diagnostic>` with codes in an `OBS` domain (ADR 0007, boundary). The editor exposes start and stop through a command; the CLI flag `--trace=<seconds>` captures from start-up.

## 12. Removal of the old profiler (ADR 0002)

**Done** on `master` as `e94c6680e` (`refactor(common): remove legacy profiler`), pulled out of W04.2 by the Q-008 ruling. What it removed: `SCOPED_STOPWATCH` already expanded to nothing (`Engine.Common/__macro.hpp`); the commit deleted `Engine.Common/Profiling/{Profiler,Stopwatch}.{hpp,cpp}`, the macro block in `__macro.hpp`, the `Engine.Common/CMakeLists.txt` entry, and every use in the 13 other files that still name it (checked 2026-12-03): `Editor.Main/Editor.Main.cpp`, `Engine.Audio/Audio.cpp`, `Engine.Audio/Importer/WavImporter.cpp`, `Engine.Graphics/Application/Application.cpp`, `Engine.Graphics/Device/Device.cpp`, `Engine.Graphics/Surface/Surface.cpp`, `Engine.Graphics/Texture/VkTextureFactory.cpp`, `Engine.Graphics.Core/Graphics.cpp`, `Engine.Graphics.Schedule/RenderTickStage.cpp`, `Engine.Network/Network.cpp`, `Engine.Reflow.Schedule/ReflowFlowStage.cpp`, `Engine.Resource/ResourceManager.cpp`, `Engine.Scheduler/CompScheduler.cpp`. No span replaces them one for one (no direct replacement, ADR 0002); coarse spans go where the engine loop and render graph need them (W04.2).

## 13. Tests that prove the issue's "done when"

| Issue criterion | Test (W04.2) |
|---|---|
| Correct nesting across fiber switches, visible in the viewer | Reader test: nested spans in a task that yields between them on a two-worker schedule; one track, correct parents. Manual: editor frame converted and opened in Perfetto |
| Span suspended on one worker, resumed on another: one logical track, suspended time documented and tested | Task begins a span, parks on a `Signal`, a second worker resumes it; reader yields one span on one track, `wall ≥ active`, the suspended interval equals the park interval within clock resolution, begin and end come from different rings |
| Gate number below budget, in the PR | `Engine.Observability.Test` benchmark (section 3 cases), RelWithDebInfo, budgets of section 3 asserted; the test target is compiled with `HELIOGRIM_TRACE_TIER=Profile` so detail spans exist in a RelWithDebInfo build |
| CI computes p50, p95, p99 | `TraceTool stats` on a synthetic trace with known frame times (golden values); the scenario run in CI is S62 |
| Balanced under toggling (exploration problem) | Toggle the gate from another thread while spans open and close in a loop; reader finds no orphan ends and no unclosed begins except `openAtStop` |
| Overflow | Tiny ring, more records than capacity: newest kept, `dropped` exact, no torn record read |

## 14. Calls made in this document

Proposals the owner should check while reading. **[contract]** marks a call that changes another bundle's contract or a shared registry.

| Call | Section |
|---|---|
| String-literal template-argument names, no source location | 5.1 |
| **Decided** 2026-12-09: named module `Engine.Observability`, everything in `hg::engine::obs`, nothing in `::hg` | 4 |
| **Decided** 2026-12-09: span tier in the type name, `CoarseSpan` (every tier) and `DetailSpan` (Profile only) | 5.2 |
| Token rule: a span ends only if it began; the reader drops orphan ends and closes open begins as `openAtStop` | 5.2 |
| Name arena 64 KiB, fallback site `<unregistered>` plus one diagnostic when full | 5.1 |
| `LabeledSpan` as its own type | 5.5 |
| **[contract]** Labels emitted regardless of the capture gate in Debug, Profile, Playtest; none in Release (graphics) — **Decided** 2026-12-09 | 5.5 |
| Counters sampled per frame; histograms left to W04.3 | 5.3 |
| **[contract]** `markFrame` called from `Engine.Core.Schedule` | 5.4 |
| **[contract]** `Fiber::traceTrack` stamped from a counter in `FiberPool::acquireNew` (Scheduler) | 6.1, 6.2 |
| **[contract]** `scheduler::traceSwitchHook`, called before switch-out in `park` and `yield` (Scheduler) | 6.3 |
| Parents rebuilt by the reader; no parent field | 6.1 |
| The issue's span field `lane` renamed `track`, because `Lane` already names scheduler queues | 6.2 |
| Wall time as span duration, derived active time, `Suspended` slices | 6.3 |
| TSC with QPC fallback | 6.3 |
| Ring 512 KiB per worker, 64 thread-ring slots | 7 |
| **[contract]** Trace file format: chunked `HGTR`, forward-only versions, no absolute paths | 8 |
| C++ `Heliogrim-TraceTool` with `convert` and `stats` | 9 |
| **[contract]** Tier defaults per build configuration, `HELIOGRIM_TRACE_TIER` (build) | 10 |
| Retail keeps coarse spans (issue wins over exploration) — **Decided** 2026-12-09 | 10 |
| `Engine.Observability` → `Engine.Scheduler` edge — **Decided** 2026-12-09 | 4 |
| **[contract]** `OBS` diagnostic domain (code registry) | 11 |
| Budgets: at most 1 ns with capture off, at most 30 ns with it on | 3 |
