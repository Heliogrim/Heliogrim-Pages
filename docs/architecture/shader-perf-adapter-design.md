# Shader performance adapter design

**Status**: <span class="hg-status summary">design</span>. W26.4 ([quality and process](../plan/work/quality-and-process.md)), issue [#106](https://github.com/Heliogrim/Heliogrim-Engine/issues/106). Written 2026-12-03 with the owner away. Every open point is a numbered owner call in section 12, each with a default. Nothing here is accepted yet.

**Why a page of its own**: the [GPU test harness design](gpu-test-harness-design.md) lists W26.4 as its own work package (section 7) and under "Left for later" (section 8: "**Performance analysis**: W26.4."). Its sections are about correctness (contracts, report, leak check), and it is accepted. A separate page keeps the accepted text unchanged and links back to it.

Markers: **Ruling** quotes a Decisions row verbatim. **Harness** quotes the accepted harness design. **Owner call N** points to section 12. **Proposal** is this design's answer, open for review.

Code references name the commit they were read at:

- **M** = `master` at `54e630cc8` (worktree `large-world`, which has the harness from PR #193). Paths are below `src/`.
- **V** = branch `feat/render-graph-v2` (PR #343, open, base `master`) at `e3db167a0`, read only for the pipeline cache (W13.2) and for the files it rewrites (section 2.8).

## 1. Intent and rulings

Goal (work page, verbatim): "measure and optimise shader implementations, for example new shading functions written for materials, on the dispatches the harness already describes. Mainly a tool for the editor, not a gtest check. It needs GPU timing queries, readback, and pipeline state and ISA statistics from the driver".

Rulings and accepted text this design relies on:

- **Ruling Q11.3** ([accel-lang](../plan/work/accel-lang.md), Decisions): "No general optimiser of our own. `spirv-opt` plus the driver cover the generic passes; the project writes only engine-semantic IR passes: specialisation-constant folding into variants, dead-resource elimination, uniform-to-push-constant promotion, variant deduplication, and the uniformity, borrow and interface checks. Measured with RGP captures. Refined 2026-11-14 (owner): the first step relies on `spirv-opt` and the semantic passes only. Own optimisations (for example shader generalisation) may follow later, because `spirv-opt` lacks the semantic intent the IR carries; each one needs a measurement first."
- **Ruling Q26.1**: "FLIP threshold per test, with a global default." The adapter does not touch contracts or thresholds.
- **Ruling Q62.1**: "GitHub-hosted runners with lavapipe for unit and small automated tests, without stressing the runners. Evidence that needs a real GPU (performance, driver behaviour, image quality at scale) is produced on a developer workstation with the local fixture and benchmark tools and attached to the issue or ticket; W62.1 defines that evidence format and the CI job that validates an attached report. No self-hosted GPU runner for now."
- **Ruling Q62.2**: "Performance band p95 within 10%; first scenarios: transform update, IO 1,000-request, scheduler fan-out." Bands are a CI matter; the adapter is not one of the named scenarios.
- **Ruling Q63.2**: "Exceptions banned in `Engine.*`; allowed in `Editor.*` tooling and in tests."
- **Ruling Q04.1** ([diagnostics](../plan/work/diagnostics-and-crash.md)): "Own binary trace format plus a Perfetto converter; in-editor viewer waits for S43. The owner also profiles with Radeon Developer Panel (RGP) and AMD uProf, so spans should also be emitted as `VK_EXT_debug_utils` labels so RGP captures show the engine's stage names."
- **Harness** section 6.1 (Decided): "**Production path unchanged**: every new headless parameter defaults to today's behaviour."
- **Harness** section 3: "**No leaks**: every Vulkan object and allocator section is released. The validation layer is the leak check; a run without the validation layer fails loudly."
- **Harness** section 3: "**No skip**: a machine without a suitable GPU or driver fails with a clear message. It never skips silently."

Binding rule for this page (brief): the adapter wraps the dispatch a test describes; it does not change how tests describe dispatches, and it does not bypass `RenderCommandBuffer`.

Not used as rulings: the Code design table of the work page, the "Done when" lines, and the issue text.

## 2. Today's facts (M unless marked)

### 2.1 How a harness test describes its dispatch

- A function test is data: `FunctionTestDesc` (`Engine.Graphics.Gpu.Test/Harness/FunctionTier.hpp:19-26`) holds `name`, `fragmentAsl`, `extent` (default 32x32), `expected`, `inputs` and `contract`.
- The test calls `runFunction(device, desc) -> Report` (`FunctionTier.hpp:31`). Example: `Test/FunctionTierTest.cpp:21-43` (`TEST_F(FunctionTier, TexelCoordinates)`) builds a desc inline in the test body and checks `report.passed()`.
- `runFunction` (`Harness/FunctionTier.cpp`) parses the ASL, compiles through `makeVkAccCompiler()->compile(...)` (`FunctionTier.cpp:204-225`), clears a `FunctionTarget` to the sentinel, calls the file-local `draw(...)`, reads back, checks the contract and writes the report.
- Neither the compile step nor `draw` is reachable from outside `FunctionTier.cpp`.

### 2.2 Recording and submission

- `draw` (`FunctionTier.cpp:228-270`) records through the agnostic layer: `render::cmd::RenderCommandBuffer` `begin`, `beginAccelPass`, `beginSubPass`, `bindGraphicsPipeline`, `drawDispatch(1, 0, coverVertexCount, 0)`, `endSubPass`, `endAccelPass`, `end` (`:254-262`). Then `driver::vk::VkRCmdTranslator` (`:264`) produces a `VkNativeBatch`, and `commitAndDispose()` (`:266`) submits it. Afterwards `graphicsQueue()->vkQueue().waitIdle()` (`:269`).
- `VkNativeBatch` creates a fence (`Engine.Driver.Vulkan/VkNativeBatch.cpp:76`), calls `vkQueueSubmit` (`:94`), waits (`:98`) and destroys the fence (`:99`).
- Clear and readback (`FunctionTarget.cpp:64-97`, `99-187`) do not use `RenderCommandBuffer`. They record into an `engine::graphics::CommandBuffer` from `queue->pool()->make()` with raw Vulkan calls (`clearColorImage` `:83`, `pipelineBarrier` `:154`, `:217`) and submit with `submitWait` (`FunctionTarget.cpp:222-237`; `Engine.Graphics/Command/CommandQueue.cpp:67-84`).
- The render graph is not used by the harness dispatch: `FunctionTier.cpp:17` imports `Engine.Graphics.RenderGraph`, but `draw` builds no graph.

### 2.3 Readback

- `FunctionTarget::read()` (`FunctionTarget.cpp:99-187`): a host-visible, coherent staging buffer (`:109-124`), image to buffer copy (`:143-148`), a transfer-to-host buffer barrier (`:150-164`), `map` and `memcpy` (`:183-184`). Image to host only. There is no buffer-to-host or query-result readback.

### 2.4 Timestamp and statistics support

- None in engine sources. `clice` symbol search for `QueryPool`, `writeTimestamp`, `timestampPeriod`, `timestampValidBits`, `PipelineStatistic`, `hostQueryReset`, `pipeline_executable` and `VkPipelineCache` hits only vendor headers. `Device.cpp` and `CommandBuffer.cpp` have no match for timestamp or query names.
- `RenderCommandBuffer` has no timestamp, query or barrier command (`RenderCommandBufferBase.hpp:46-175`). It has `lambda(std::function<void(AccelCommandBuffer&)>)` (`RenderCommandBuffer.hpp:209-211`, `.cpp:400`; translated at `VkRCmdTranslator.cpp:377-382`), which hands the callback a `graphics::CommandBuffer` with `vkCommandBuffer()` (`CommandBuffer.hpp:334`). Checked at `54e630cc8`.

### 2.5 Device creation

- Device extensions (`Engine.Graphics/Device/Device.cpp:24-35`, same list in `_DEBUG` and release): `VK_KHR_swapchain`, `VK_KHR_multiview`, `VK_KHR_separate_depth_stencil_layouts`. `VK_KHR_pipeline_executable_properties` is not in the list.
- Core features: `physicalDevice.getFeatures()` is passed unfiltered as `pEnabledFeatures` (`Device.cpp:230-235`). So `pipelineStatisticsQuery` is on wherever the device supports it.
- Feature chain (`Device.cpp:251-259`): Vulkan 1.2 features with `shaderInt8` and `separateDepthStencilLayouts`, plus multiview. `hostQueryReset` is not enabled.
- Headless create at `Device.cpp:263-271`; support check `supportsExtensions` at `:73-107` (requires API 1.2, `:92`).
- Queue families are picked by `queueFlags` only (`Device.cpp:184-225`, `getQueueFamilyIdx` `:438-446`); `timestampValidBits` and `timestampComputeAndGraphics` are never read.

### 2.6 Pipeline creation and cache

- Graphics pipelines: `VkPipelineCompiler::linkVk` calls `createGraphicsPipeline({}, gpci)` with a null cache and no create flags (`Engine.Accel.Compile/Pass/VkPipelineCompiler.cpp:757`, M).
- Compute pipelines are not created: `linkVk` for `ComputePassSpecification` returns the pass unchanged (`VkPipelineCompiler.cpp:298-303`, M). Compute timing waits for W12.2.
- On V the W13.2 cache is in: `createGraphicsPipeline(vk::PipelineCache { _cache }, gpci)` at `VkPipelineCompiler.cpp:526` (V), with `VkPipelineCreationFeedback` chained last (`:513-519`) and the driver cache hit read at `:528-533`.

### 2.7 Harness target and build types

- `src/Engine.Graphics.Gpu.Test/CMakeLists.txt:1-4`: `make_test_project(TEST_NAME Engine.Graphics.Gpu.Test EXCLUDE_FROM_ALL_TESTS LABELS gpu ...)`. The generated target is `Heliogrim-Engine.Graphics.Gpu.Test`; the name comes from `name_to_target` (`Tools.cmake:138-140`).
- `GpuTest::SetUp` (`Harness/GpuTest.cpp:17-34`) fails if `VK_LAYER_KHRONOS_validation` is not enumerated (`:19-21`).
- **Harness** 6.3: "The validation layer is enabled only under `_DEBUG` (`Engine.Graphics/Application/Application.cpp`; re-checked 2026-11-14)." W26.2 left it open for the owner: "the GPU tests need the validation layer and debug utils, which `Application` enables only in Debug, so the bundle fails in Release".
- No `src/` directory has "profil" in its name.
- Build types (`cmake/BuildType.cmake`): `Debug`, `Release`, `RelWithDebInfo` and `Profile`; `Profile` takes the `RelWithDebInfo` flags. The optimised types for perf numbers are `RelWithDebInfo` and `Profile`.
- `VK_EXT_debug_utils` is an instance extension added only under `#ifdef _DEBUG` (`Engine.Graphics/Application/Application.cpp:150-152`).

### 2.8 What PR #343 changes (V)

PR #343 (render graph v2, open, base `master`) rewrites most files this design touches: the harness (`FunctionTier.cpp`, `GpuTest.cpp`/`.hpp`, `HeadlessEngine.hpp`, `ValidationCapture`), the `RenderCommand` layer, `VkRCmdTranslator`, `VkPipelineCompiler.cpp`, `Device.cpp`, `Application.cpp` (orchestrator review list; the items below were checked at `e3db167a0`):

- `RenderCommandBufferBase.hpp:207` (V) adds `virtual void barrier(mref<BarrierInfo> barriers_) noexcept = 0;`. `BarrierInfo` (`Commands/Structs.hpp:43-50`, V) is "One `vkCmdPipelineBarrier2`" with `Vector<vk::ImageMemoryBarrier2> images` and `Vector<vk::BufferMemoryBarrier2> buffers`; it has no global memory barrier, and the translator passes zero memory barriers (`VkRCmdTranslator.cpp:491-503`, V). A full barrier as in section 4.3 does not fit it unchanged.
- `Commands/Lambda.cpp` is deleted (`git diff master...e3db167a0`); `Commands/Lambda.hpp` stays, and the `lambda` command stays in `RenderCommandBufferBase.hpp:210-212` (V). There is no `LambdaRCmd` `.cpp` to copy as a pattern on V.
- `Test/GraphBenchTest.cpp:441-659` (V) records timestamps: a two-entry `vk::QueryType::eTimestamp` pool (`:441`), `timestampPeriod` (`:442`), `resetQueryPool`, `writeTimestamp(eTopOfPipe)` and `writeTimestamp(eBottomOfPipe)` (`:643-647`) and `getQueryPoolResults` with `e64 | eWait` (`:659`). It records on a raw `vk::CommandBuffer` in the test, not through `RenderCommandBuffer`, and does not mask to `timestampValidBits`.
- The device requires Vulkan 1.3 with `synchronization2`, `dynamicRendering` and `timelineSemaphore` (`Device.cpp:85-97`, V; also on the headless path, `:100-104`) and enables `synchronization2` (`:280-281`, V).

## 3. Shape of the adapter (proposal)

The adapter takes the same `FunctionTestDesc` a test already passes to `runFunction`, reuses the harness compile and target, and records the same draw with a measured zone around it. The test text does not change.

```hg-diagram
flowchart LR
 D[FunctionTestDesc, unchanged] --> R[runFunction]
 R --> C[compile ASL, as today]
 C --> K[contract check, as today]
 K -->|passed and perf switch on| M[measureFunction]
 M --> W[warm-up batches]
 W --> S[sample batches: barrier, T0, k draws, barrier, T1]
 S --> Q[query results, 64-bit, wait]
 Q --> X[executable statistics, if enabled]
 X --> O[test.perf.yaml beside test.report.yaml]
```

- **Opt-in point**: owner call 7 (switch inside `runFunction` or separate perf tests).
- **Reuse**: `FunctionTier.cpp` splits into prepare (compile, pass, pipeline, target) and record steps that `runFunction` and the adapter both call. `runFunction`'s behaviour stays the same. Owner call 8.
- **Recording**: the measured batch is still a `RenderCommandBuffer` translated by `VkRCmdTranslator`. The timestamp, query, barrier and label commands it needs, and the route to them, are owner call 9.
- **Branch base**: PR #343 rewrites the harness, the command layer, the translator, the compiler and the device (section 2.8). Whether the work is planned on `master` now or on #343 after its merge is owner call 2.
- **Order**: the adapter measures only after the contract passed. Timing a wrong shader has no value.

## 4. Timing (coverage item 2)

### 4.1 What Vulkan gives

From the [queries chapter](https://docs.vulkan.org/spec/latest/chapters/queries.html):

- `timestampPeriod` is the "nanoseconds it takes for a timestamp value to be incremented by 1" (`VkPhysicalDeviceLimits`).
- Valid bits are "determined by the `VkQueueFamilyProperties`::`timestampValidBits` property of the queue on which the timestamp is written"; "Timestamps are supported on any queue which reports a non-zero value for `timestampValidBits`". With `timestampComputeAndGraphics`, "timestamps are supported by every queue family that supports either graphics or compute operations".
- `vkCmdWriteTimestamp2` (VUID-vkCmdWriteTimestamp2-synchronization2-03858: "The `synchronization2` feature **must** be enabled"; on M the engine does not enable it; owner call 11): "The synchronization scope is limited to operations on the pipeline stage specified by `stage`."; "Implementations may write the timestamp at any stage that is logically later than `stage`." and "`stage` **must** only include a single pipeline stage".
- `VK_QUERY_RESULT_64_BIT` "specifies the results will be written as an array of 64-bit unsigned integer values"; `VK_QUERY_RESULT_WAIT_BIT` "specifies that Vulkan will wait for each query's status to become available before retrieving its results".
- Host reset (`vkResetQueryPool`) needs the `hostQueryReset` feature (VUID-vkResetQueryPool-None-02665: "The `hostQueryReset` feature **must** be enabled"). The engine does not enable it (section 2.5). In-stream reset needs no feature. Owner call 10.
- [`VK_KHR_calibrated_timestamps`](https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_calibrated_timestamps.html) correlates GPU and host clocks. The adapter does not need it, because it measures GPU intervals only.

Proposal: the adapter reads `timestampValidBits` of the graphics family the device picked (`Device.cpp:186`) and `timestampPeriod`, computes each interval as `(T1 - T0) mod 2^timestampValidBits` (so a counter wrap inside the zone still gives the right interval), converts to nanoseconds as `f64`, and drops a sample whose interval cannot be trusted (counted as `droppedSamples`, not a failure). What happens when the valid bits are zero (report timing as absent, or fail as the harness rules demand) is owner call 12.

### 4.2 The thesis method (§10.1)

What the [source page](../plan/sources/research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan) says, verbatim (checked against the source page lines 828, 838, 858 and 860):

- "A native baseline: graphics pipeline, single queue, triple buffering, all per-frame resources preallocated, command buffers pre-recorded (§10.1, §10.2)."
- "All on an AMD RX Vega 56 (GCN, Vega ISA), measured with Vulkan timestamp queries placed between artificial full barriers."
- "The thesis compares ISA dumps from the Radeon GPU Profiler and times with timestamp queries between explicit full barriers, so the measured zone excludes swapchain and host effects (§10.1, §10.5)."
- "The thesis uses one queue for graphics, compute and transfer, to keep implicit API guarantees and comparable timing (§10.2)."

**Not found** on the source page: the barrier's stage and access masks, the timestamp stages, warm-up and repetition counts, the statistic reported, and any clock or thermal control. The thesis PDF was not read for this design.

### 4.3 Measured zone (proposal, owner call 13)

One sample is one batch on the graphics queue (the harness's single queue):

1. reset the two queries (owner call 10);
2. full barrier (all commands to all commands, memory write to read and write);
3. timestamp T0 at the top of the pipe;
4. render pass instance with `k` draws of the same full-target triangle (owner call 13);
5. full barrier;
6. timestamp T1 at the bottom of the pipe.

The barriers keep earlier work out of the zone, as in the thesis. The render pass load and store ops sit inside the zone. To separate them, the same zone is measured with a null shader (constant output, same target, same `k`), and the result reports raw, null and net time. Timestamps and barriers sit outside the render pass, so no subpass self-dependency is needed.

### 4.4 Warm-up, repetition, statistics (owner call 13)

- `warmUpBatches` batches are submitted and dropped (first-use costs: shader upload, caches, clock ramp-up).
- `sampleBatches` batches are measured; each batch waits on its fence, as `VkNativeBatch` does today.
- Reported per zone: median, minimum, p95 (the statistic of Q62.2), and median absolute deviation (MAD) as the spread, plus all samples.
- A result whose MAD over median exceeds `unstableSpreadRatio` is flagged `unstable` and is not compared.
- Thermal and frequency noise: Vulkan gives the application no clock control in the facts gathered for this page (open check 6). The adapter does not try. It reports spread. Whether A/B comparisons interleave samples (A, B, A, B ...) in one session, so both variants see the same clock and thermal drift, needs a two-desc entry in the API (section 6) and is part of owner call 13; vendor stable-clock modes are options there too.

### 4.5 What makes two runs comparable (owner call 13)

Two results are compared only when this identity matches; the adapter stores it with every result:

- device name, `vendorID`, `deviceID`, `driverVersion`, driver name and info (`VkPhysicalDeviceDriverProperties`, core 1.2), API version;
- build type (`RelWithDebInfo` or `Profile`; section 9), carried by a build define (owner call 15);
- engine commit (plus a dirty flag); this needs a build define or generated header (owner call 15);
- extent, `k`, sample and warm-up counts, `timestampPeriod`, valid bits;
- whether the validation layer was active (owner call 5);
- candidate fields, part of owner call 13: the shader toolchain or cache-format version, the capture flags in use (owner call 17), and the clock or power mode when one was set.

The shader is what differs between A and B, so its hash (SPIR-V or the compiled artefact hash) is stored but not part of the match.

## 5. Driver statistics (coverage item 3)

### 5.1 `VK_KHR_pipeline_executable_properties`

From the [extension page](https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_pipeline_executable_properties.html): it is "intended to be used by debugging and performance tools to allow them to provide more detailed information to the user." and "Certain compile time shader statistics provided through this extension may be useful to developers for debugging or performance analysis." Special use: "Developer tools". Feature struct `VkPhysicalDevicePipelineExecutablePropertiesFeaturesKHR`; functions `vkGetPipelineExecutablePropertiesKHR`, `vkGetPipelineExecutableStatisticsKHR`, `vkGetPipelineExecutableInternalRepresentationsKHR`; create flags `VK_PIPELINE_CREATE_CAPTURE_STATISTICS_BIT_KHR` and `VK_PIPELINE_CREATE_CAPTURE_INTERNAL_REPRESENTATIONS_BIT_KHR`.

The specification says of the capture flag that it "may disable pipeline caching or otherwise affect pipeline creation time". **Not found** in the gathered facts: the values of `VkPipelineExecutableStatisticFormatKHR`, a measured cost of capturing, and per-vendor statistic names. Coverage: [gpuinfo](https://vulkan.gpuinfo.org/listextensions.php?extension=VK_KHR_pipeline_executable_properties) shows 56.92% of reports, first seen 2019-08-13, all platforms; no per-vendor or Windows split was found. Mesa 22.1 notes "radv: export the pipeline hash via VK_KHR_pipeline_executable_properties" (search snippet only).

Proposal:

- Enable the extension and its feature only when supported and requested by a headless perf parameter that defaults off (harness 6.1). Owner call 16.
- Set `CAPTURE_STATISTICS` on pipelines compiled for a perf run only, through a compile option that defaults off. `CAPTURE_INTERNAL_REPRESENTATIONS` (driver IR or ISA text) is a second, separate option. Owner call 17.
- Store statistics as the driver reports them: executable name and stages, then each statistic's name, description and value as a bounded variant (`bool`, `i64`, `u64`, `f64`). The adapter does not map names across vendors.

### 5.2 What "ISA statistics" can mean per vendor

What an owner expects (registers, instruction count, spills, LDS or shared memory, occupancy) is what vendor tools show (section 5.4). Whether a given driver returns any of these through the extension is **unknown** for AMD proprietary, NVIDIA and Intel; only RADV's pipeline-hash export was found. The adapter reports whatever comes back, and "extension absent" or "no statistics" as an explicit state. Occupancy is not a Vulkan concept and is computed by no driver in the gathered facts.

### 5.3 Pipeline statistics queries

`VK_QUERY_TYPE_PIPELINE_STATISTICS` with `FRAGMENT_SHADER_INVOCATIONS` (0x80) and, for later compute tests, `COMPUTE_SHADER_INVOCATIONS` (0x400). It needs the `pipelineStatisticsQuery` feature ("specifies whether the pipeline statistics queries are supported"), which the engine already enables where supported (section 2.5). The fragment count gives a cheap check that the zone ran `k` times over the raster. The specification warns: "Various device architectures will count these values differently", so the count is a per-device figure, never an exact expectation. Owner call 9.

### 5.4 Vendor tools (options only)

| Tool | What it gives | Licence or cost | Status here |
|---|---|---|---|
| Radeon GPU Analyzer (RGA) | Offline GCN/RDNA ISA, resource usage (`-a`), live VGPR (`--livereg`) | AMD says open source; licence text not confirmed | W11.7 owns offline ISA |
| Radeon GPU Profiler (RGP) | Captures of real runs on AMD | not found | Q11.3 names it |
| Nsight Graphics shader profiler | Registers per shader, SASS counters | free with the NVIDIA developer program | option |
| Intel GPA | Profiler; "2025.1 is the final version" | free download; licence not found | not recommended (end of life) |

No vendor SDK is linked by this design. The adapter marks its zone with `VK_EXT_debug_utils` labels so an RGP or Nsight capture of a perf run finds it by name (owner call 19).

### 5.5 Pipeline cache (W13.2, V only)

On V, graphics pipelines are created through the shared `VkPipelineCache` (`VkPipelineCompiler.cpp:526`, V). The specification says the capture flag "may disable pipeline caching or otherwise affect pipeline creation time", so a cache hit and a captured pipeline do not go together reliably; whether a hit returns statistics is **unknown** (open check 4). Owner call 18.

## 6. Adapter API (coverage item 4, proposal)

Sketch, harness namespace, test-support code (exceptions are allowed in tests under Q63.2, but the adapter returns `Result` so that a later editor caller in `Editor.*` or an engine caller can use it unchanged):

```cpp
struct PerfOptions {
    u32 warmUpBatches { defaultWarmUpBatches };
    u32 sampleBatches { defaultSampleBatches };
    u32 drawsPerBatch { defaultDrawsPerBatch };
    bool nullShaderBaseline { true };
    bool pipelineStatistics { true };
    bool executableStatistics { false };
};

struct PerfIdentity { /* section 4.5 */ };

struct ZoneTiming {
    f64 medianNs; f64 minNs; f64 p95Ns; f64 madNs;
    Vector<f64> samplesNs;
    u32 droppedSamples;     // intervals not trusted (section 4.1), not failures
};

using StatisticValue = Variant<bool, i64, u64, f64>;

struct ExecutableStatistic { String executable; String name; String description; StatisticValue value; };

enum class Absence : u8 { eNone, eNoTimestampBits, eFeatureMissing, eExtensionMissing, eNotRequested };

struct PerfResult {
    PerfIdentity identity;
    Opt<ZoneTiming> raw;        // Absence says why when empty
    Opt<ZoneTiming> nullShader;
    Opt<u64> fragmentInvocations;
    Vector<ExecutableStatistic> statistics;
    Absence timingAbsence; Absence pipelineStatisticsAbsence; Absence executableAbsence;
    bool unstable;
};

enum class PerfError : u8 { eCompileFailed, eContractFailed, eSubmitFailed, eQueryFailed };

[[nodiscard]] Result<PerfResult, PerfError> measureFunction(
    ref<const sptr<engine::graphics::Device>> device_,
    ref<const FunctionTestDesc> desc_,
    ref<const PerfOptions> options_
);

// Only under owner call 13 (a): interleaved A/B in one session.
struct PerfComparison { PerfResult a; PerfResult b; };

[[nodiscard]] Result<PerfComparison, PerfError> compareFunctions(
    ref<const sptr<engine::graphics::Device>> device_,
    ref<const FunctionTestDesc> descA_,
    ref<const FunctionTestDesc> descB_,
    ref<const PerfOptions> options_
);
```

- Typed handles only: query pools sit behind an owning `TimestampQueryPool` and `StatisticsQueryPool` (RAII, released before the device for the leak check). No `void*`, no raw Vulkan handles in the API. Which bundle owns the pool types is part of owner call 9; how the translator reaches the native pool without a raw handle in the API is conflict 3.
- Errors: `PerfError` is an error enum returned in `Result`; no exceptions, so the code stays usable from `Engine.*` (Q63.2). Its values above are a sketch.
- Device opt-in: **Harness** 6.1: "**Production path unchanged**: every new headless parameter defaults to today's behaviour." The headless perf parameter therefore defaults off. The device reports what it enabled through `Device::executableStatisticsEnabled()`, a new public `Device` query (part of owner call 16).
- Fixture: the adapter's own tests use `GpuPerfTest`, a `GpuTest` variant that sets the headless perf parameter; existing tests keep `GpuTest` and their device (part of owner call 4, which places the adapter in the harness).
- `droppedSamples` counts intervals not trusted (section 4.1); they are excluded from the statistics and reported.
- Constants camelCase, `inline constexpr static` with their source (Rule Q18.3); their values are owner call 13.
- Results are stored as plain data beside the report; format and location are owner call 14.

## 7. Editor and headless use (coverage item 5)

- **Headless now**: the test executable, run with the perf switch (owner call 7) and a gtest filter, writes one result file per measured test. That is the command-line use; no extra tool.
- **Editor later**: the work page names the editor as the main user. Possible homes, from the unaccepted [editor tool screens](editor-tools-exploration.md) (seams only): the material editor drawer "with shader stats per pass" (screen B of the material section), the GPU capture screen ("pipeline state"; profiler section 12, screen B), or a separate shader bench panel. Owner call 20. The editor screen itself is out of scope.
- **Threading**: the adapter blocks its calling thread (harness section 9: "a blocking submit is fine"). How an editor caller runs it without blocking the engine loop, and on which device, is part of owner call 4. The observability span design (A-001) is a seam: the adapter emits labels (owner call 19), not trace spans.

## 8. Relations (coverage item 6)

- **Q11.3**: the ruling decides the optimiser question and says "Measured with RGP captures." and "each one needs a measurement first". It does not say how this adapter measures. What counts as that measurement, and which role adapter timing has beside it, is owner call 3. W11.7's "Timing comes from W26.4." (`accel-lang.md:112`) is a chunk line, not a ruling.
- **CI**: not a CI gate; no ruling makes it one. Q62.1 puts real-GPU performance evidence on a developer workstation ("Evidence that needs a real GPU (performance, driver behaviour, image quality at scale) is produced on a developer workstation with the local fixture and benchmark tools and attached to the issue or ticket"). The evidence format belongs to W62.1 (unaccepted; seam). CI wiring is out of scope.
- **Lavapipe (W26.3)**: lavapipe rasterises on the CPU, so a timestamp interval measures CPU time of its rasteriser, not GPU behaviour. Such numbers say nothing about GPU cost and are never compared with GPU results (the identity in 4.5 keeps them apart). Lavapipe can still run the checks of section 10 that need no stable timing. Whether lavapipe reports non-zero `timestampValidBits`, pipeline statistics or the executable properties extension is **not found** (open check 5). Owner call 21.
- **Issue #106**: it lists "performance capture inside the harness (S04 provides it)" under "Left for later". The W26.4 chunk text says the adapter works "on the dispatches the harness already describes" and is "Mainly a tool for the editor, not a gtest check"; it does not place the adapter in the harness bundle. Placing it there is the default of owner call 4. Owner call 1.

## 9. Build types and the validation layer

Perf numbers come only from `RelWithDebInfo` or `Profile` builds. The harness requires the validation layer, and today it is on only under `_DEBUG` (section 2.7). The two cannot both hold for a perf run as the code stands. Owner call 5; listed as conflict 1.

The adapter writes the build type into every result. What it does in a `Debug` build (refuse to write numbers, or write a file marked "Debug, not comparable" on a test-only path) is owner call 6; tests 7 and 8 of section 10 depend on it.

## 10. Tests (coverage item 7)

Target: `Heliogrim-Engine.Graphics.Gpu.Test` (`Tools.cmake:138-140`), new test file `Test/PerfAdapterTest.cpp`. The gtest checks assert only what holds without stable timing and without device-specific counts:

1. **Queries return**: one batch, both timestamps available with `WAIT`, intervals taken modulo the valid bits. On a queue with zero valid bits the outcome follows owner call 12.
2. **Monotonic**: intervals are taken modulo `2^timestampValidBits` (section 4.1), so a counter wrap inside the zone is not a failure; a pair whose interval cannot be trusted is a dropped sample, not a failure.
3. **Pipeline statistics state**: `eFeatureMissing` when the feature is absent; present otherwise (the count itself is not asserted, see below).
4. **Executable statistics**: when the extension is present and requested, at least one executable is listed; when absent, `eExtensionMissing` and the test passes with that state recorded. This is absence of an optional extension, not a skipped GPU (harness "No skip" still applies to the device).
5. **Identity filled**: every field of 4.5 is set.
6. **Unchanged harness**: with the switch off, the existing harness tests pass and no perf file is written; with it on, a failing contract writes no perf file.
7. **Result file**: written and read back to the same values; gated on the result format of owner call 14 and on owner call 6, because the leak check (test 8) runs only in Debug.
8. **No leaks**: query pools released before the device (validation layer, in Debug).

Not asserted in gtest, because they depend on timing or on the device's counting. They are owner-run report checks:

- net time >= 0 after the null-shader baseline;
- `k = 64` takes longer than `k = 1` (median; a ratio, not a value);
- fragment invocations >= extent x `k` (the specification: "Various device architectures will count these values differently").

Needs an owner run: real numbers on the owner's GPU in `RelWithDebInfo`; the three report checks above; an A/A run (the same shader twice) to see the spread before any default for `unstableSpreadRatio` is fixed; whether the driver returns useful executable statistics; one RGP capture to check the labels.

## 11. Conflicts

1. **Validation layer against optimised builds.** Harness section 3: "The validation layer is the leak check; a run without the validation layer fails loudly." Harness 6.3: "The validation layer is enabled only under `_DEBUG`". Brief rule: perf numbers only from optimised builds (`RelWithDebInfo` or `Profile`, section 2.7), never Debug. Owner call 5.
2. **Issue scope.** Issue #106 ("Left for later", read with `gh issue view 106`): "performance capture inside the harness (S04 provides it)". Work page W26.4 builds it now, on the harness. The issue text is not a ruling; owner call 1.

3. **Raw query pool handle against the API rule.** Section 6 says "no raw Vulkan handles in the API". The plan gives `TimestampQueryPool` and `StatisticsQueryPool` a public `[[nodiscard]] vk::QueryPool vkQueryPool() const noexcept;` accessor "for the translator only". Not settled here; it depends on owner call 9 (which type the commands take and which bundle owns the pool).

No conflict with Q26.1: contracts and thresholds are untouched.

## 12. Owner calls

No point is answered by a ruling alone. Each call has options compared on cost and a default. Costs are rough work and risk, not measured.

### Owner calls (21)

1. **Scope against #106.** (a) Build timing into the harness bundle now, as W26.4 says, and note in #106 that it moved forward from "left for later": one comment. (b) Leave it to S04 as the issue says: no harness work now, but W11.7 and Q11.3 have no numbers until S04 lands. **Default (a).**
2. **Branch base and order against PR #343.** PR #343 (open, base `master`) rewrites the harness, the `RenderCommand` layer (`Commands/Lambda.cpp` and the other command `.cpp` files are deleted), `VkRCmdTranslator`, `VkPipelineCompiler.cpp`, `Device.cpp` and `Application.cpp` (section 2.8, checked at `e3db167a0`). (a) Plan on `master` now and rebase onto #343 after it merges: work can start at once, but most files the adapter touches are rewritten under it, so the rebase is large, and calls 9, 11 and 18 are answered against code that will change. (b) Wait for #343 to merge and plan on it: no rebase, and it brings the `barrier` command, `synchronization2` and the pipeline cache that calls 9, 11 and 18 refer to; nothing starts before the merge, whose date is open. **Default (b).**
3. **What counts as the measurement Q11.3 asks for, and which role adapter timing has beside it.** **Ruling Q11.3** (`accel-lang.md:152`): "Measured with RGP captures." and "each one needs a measurement first." The ruling stays as written; this call asks how it applies. Facts: RGP is "a ground-breaking low-level optimization tool that provides detailed information on AMD Radeon GPUs" ([gpuopen.com/rgp](https://gpuopen.com/rgp/)). **Ruling Q15.1** (`render-graph-gpu-driven.md:108`): "Baseline GPU is the RTX 4070. Frame budget stays the proposed 16.6 ms at 1440p until the owner states otherwise." So on the baseline GPU RGP captures cannot be taken (inferred from AMD's wording; not verified beyond that page). W11.7 (`accel-lang.md:112`): "Timing comes from W26.4." is a chunk line, not a ruling. (a) RGP captures on AMD hardware are the Q11.3 measurement; adapter timing and statistics are recorded beside them on every GPU, the RTX 4070 included: two tools per measurement, and the baseline GPU has adapter numbers but no capture. (b) RGP captures only; adapter numbers are not recorded as Q11.3 evidence: closest to the ruling's words, but no evidence from the baseline GPU, and W11.7's per-vendor question stays unanswered for NVIDIA. Any reading in which adapter timing replaces RGP captures changes the ruling and is not offered here. **Default (a).**
4. **Where the adapter lives, how it runs, and the caller's thread.** (a) Inside `Engine.Graphics.Gpu.Test` (`Harness/PerfAdapter.*`), run through the test executable with a gtest filter; it blocks its thread on its own device, as the harness does: no new target, CMake reconfigure only, headless only; its own tests use a `GpuPerfTest` fixture (section 6). (b) A new executable target with its own command line, sharing the harness sources as a library: cleaner for the editor, but a CMake library split of the harness and a second target to keep building. (c) Run on the editor's device from a separate thread: needs queue access rules that do not exist. (d) A separate process per run for an editor caller: no shared state, slower start. The W26.4 chunk says the adapter works "on the dispatches the harness already describes" and is "Mainly a tool for the editor, not a gtest check"; it does not place it in the harness bundle. Defaults 4 (a) and 7 (a) deliver a gtest-driven tool: the editor use the chunk names waits for (b), (c) or (d) and call 20. **Default (a)**; (b), (c) or (d) are decided together with the editor surface (call 20).
5. **Validation layer in perf runs (conflict 1).** (a) A perf run in an optimised build runs without the validation layer, says so in its identity, and is never the leak check; leak checks stay in the Debug run of the same tests. Cost: it amends the harness rule ("a run without the validation layer fails loudly") for perf runs, and `GpuTest::SetUp` (`GpuTest.cpp:19-21`, `FAIL() << "validation layer not active"`) must stop failing without the layer in that case; today no owner run in an optimised build is possible. (b) Enable the validation layer in optimised builds for perf runs: keeps the rule, but its CPU cost and any GPU-assisted checks distort or slow the run, and `Application` changes outside Debug. **Default (a).**
6. **Debug builds: number refusal and the result-file round trip.** Section 9 refuses numbers in Debug, test 7 needs a written result file, and the leak check (test 8) runs only in Debug; the refusal was a default taken without a call. (a) Refuse to write numbers in Debug; test the round trip of test 7 only in an optimised build: no Debug number ever exists, but the round trip never runs under the leak check. (b) In Debug, write the file marked "Debug, not comparable" to a test-only path, never beside real results, and let comparisons refuse it by build type: round trip and leak check run in one build, but a Debug result file exists that a reader could misuse. (c) Refuse numbers in Debug and test the round trip on a synthetic `PerfResult` in a plain `TEST` without a GPU: no Debug numbers and no GPU needed for the format test; the GPU write path is covered only in optimised builds. **Default (c).**
7. **How a test opts in.** (a) A switch inside `runFunction` (environment variable `HELIOGRIM_GPU_PERF`, like `HELIOGRIM_TEST_GPU`): after a passed contract it measures the same desc; no test changes at all. (b) Separate perf tests that call `measureFunction(desc)`: explicit, but each measured desc must move out of its `TEST_F` body into a shared function, which edits tests. **Default (a)**; `measureFunction` exists in both for the editor.
8. **Split of `FunctionTier.cpp`.** (a) Split `runFunction` into prepare (compile, pass, pipeline, target) and record steps used by both callers, internal to the harness and not exported through `FunctionTier.hpp`; `runFunction`'s behaviour and signature stay. (b) Copy the compile path into the adapter: no harness edit, two compile paths to keep in step. `FunctionTier.cpp` is rewritten by #343 (call 2). **Default (a).**
9. **Timestamp, query, barrier and label commands in `RenderCommandBuffer`, including pipeline statistics.** On M the layer has none of them (section 2.4), and the owner's agnostic layer is not bypassed. (a) Add typed commands (write timestamp, reset query, begin and end query, full barrier, begin and end debug label) to `RenderCommandBuffer` and `VkRCmdTranslator`, with begin and end query so the pipeline statistics query (fragment invocations, later compute) is included. Costs: an API change to the agnostic layer; the label command is new (the layer has none, and call 19 needs it); the commands take a query-pool type, and under "a mechanism lives in the domain that owns the concern" that type is engine-side (for example `Engine.Graphics`), not harness code, and the translator must reach its native pool (conflict 3); a full-barrier command on the agnostic layer sets a precedent next to the render graph, which owns barrier placement; the statistics are a cheap check that the zone ran, but per-device counts. (b) The same typed commands without begin and end query: pipeline statistics left out, one query type and two commands less. (c) Use the existing `lambda` command and make the native Vulkan calls inside it on `vkCommandBuffer()`: no API change, but whether native calls inside a `lambda` still count as going through `RenderCommandBuffer` needs interpretation, and the native code sits in the test-support layer. (d) Build on #343's `barrier(mref<BarrierInfo>)` command (`RenderCommandBufferBase.hpp:207`, V) and its timestamp recording (`GraphBenchTest.cpp:441-659`, V) instead of a parallel `fullBarrier`, adding only the query and label commands: one barrier command, owned by the render graph's layer, but `BarrierInfo` holds only image and buffer barriers (`Commands/Structs.hpp:43-50`, V), so a full barrier needs a global `vk::MemoryBarrier2` list added to it or per-resource barriers on the target; the bench records on a raw `vk::CommandBuffer` outside `RenderCommandBuffer`, so only its pool setup, `e64 | eWait` readback and `timestampPeriod` use carry over, not its recording route; needs call 2 (b). **Default (d)** under call 2 (b); **(a)** under call 2 (a).
10. **Query reset.** (a) Reset in the recorded stream: no device feature, outside a render pass instance. Specification: in-stream reset is a command recorded outside the render pass, and `vkResetQueryPool` needs `hostQueryReset` (VUID-vkResetQueryPool-None-02665: "The `hostQueryReset` feature **must** be enabled"). (b) Enable `hostQueryReset` in the Vulkan 1.2 feature chain (`Device.cpp:251-259`): simpler host code, but a production device change, gated by the 6.1 rule to a headless parameter. **Default (a).**
11. **Timestamp command and `synchronization2`.** (a) `vkCmdWriteTimestamp` (core 1.0): no feature, stage given as a `VkPipelineStageFlagBits`. (b) `vkCmdWriteTimestamp2`: VUID-vkCmdWriteTimestamp2-synchronization2-03858, "The `synchronization2` feature **must** be enabled". On M the device requires API 1.2 (`Device.cpp:92`), where this is the `VK_KHR_synchronization2` device extension plus its feature ([extension page](https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_synchronization2.html): "Device extension"; "Vulkan APIs in this extension are included in core Vulkan 1.3, with the KHR suffix omitted."): a new device extension and feature, gated by the 6.1 rule. On V the device requires Vulkan 1.3 and enables `synchronization2` (section 2.8), so (b) costs nothing there and matches #343's `vkCmdPipelineBarrier2`; in return it has the single-stage wording quoted in 4.1. **Default (a)** under call 2 (a); **(b)** under call 2 (b).
12. **Zero `timestampValidBits`: absent or failed.** **Harness** section 3: "**No skip**: a machine without a suitable GPU or driver fails with a clear message. It never skips silently." and "a run without the validation layer fails loudly". Reporting zero valid bits as "absent (not failed)" relaxes that for the adapter's core function. (a) Report timing absent (`eNoTimestampBits`) and pass with that state recorded: runs on any queue, but the adapter's main output can be missing without a failure, an amendment of the harness rule for the adapter. (b) Fail with a clear message, as the harness rule says: the rule is kept; a queue without timestamps fails test 1, which on lavapipe (if it reports zero bits, open check 5) fails wherever call 21 lets the checks run. **Default (b).**
13. **Measurement stability.** One package; the options differ in zone, workload, counts, comparison and identity. (a) Full barriers, then timestamps around the whole render pass instance, with a null-shader baseline subtracted (section 4.3); `k` repeated draws at the test's own extent, so the inputs stay exactly the ones the test checks; `defaultWarmUpBatches = 10`, `defaultSampleBatches = 50`, `defaultDrawsPerBatch = 256`, median and MAD headline, min and p95 stored, `unstableSpreadRatio = 0.05` (proposed values, not measured, fixed after the owner's A/A run); the identity of section 4.5 stored with each result, comparisons refuse mismatches. Cost: one extra null measurement per test and fixed run time; and a 32x32 workload (about 1k fragments per draw, each draw re-covering the same pixels) with one fence wait per batch mostly measures per-draw and fixed overhead, lets the GPU drop clocks between batches, and may hide small shader differences (reviewer estimate, to be measured). (b) As (a), but at a larger extent that saturates the GPU (size to be measured): closer to real load, but tests whose ASL maps inputs from a fixed size see other inputs than the contract checked, and each sample takes longer. (c) Looser variants: timestamps between draws inside the render pass without barriers (finer, but neighbouring draws overlap and numbers are not comparable); adaptive sampling until the spread settles (fewer wasted runs, more code and less predictable run time); identity stored but cross-session comparison allowed (easier quick checks, but clocks and drivers drift between sessions). (d) A vendor stable-clock mode during the run: Radeon Developer Panel stable clocks (AMD) or `nvidia-smi --lock-gpu-clocks` (NVIDIA), both not verified here: steadier clocks, but each is a vendor tool and needs its own owner call naming version, licence and size; neither is proposed. A/B: (i) interleave A and B batches in one session through the two-desc `compareFunctions` (section 6): both see the same drift, one more entry point; (ii) no interleaving, compare separate runs: no extra API, but drift between runs enters every comparison. Identity: the candidate fields shader toolchain or cache-format version, capture flags in use, and clock or power mode make fewer results comparable but stop unlike runs from being compared. **Default (a)** with (i) and all three candidate fields; values revisited after the A/A run.
14. **Result format and location.** (a) `<test>.perf.yaml` in `gpu-results/` beside `<test>.report.yaml`, the previous result kept as `<test>.perf.last.yaml` for a "since last run" line, keys in snake_case (`median_ns`, `samples_ns`, `dropped`, `fragment_invocations`, ...) so a converter to (c) can map them, not committed (like report item 3). (b) A `performance` block inside the existing report file: one file, but the report then changes on every perf run. (c) The W62.1 evidence block format: ready for issues, but that design is not accepted. **Default (a).**
15. **Engine commit id and build type in results (build defines).** The identity of 4.5 stores the engine commit (plus a dirty flag) and the build type. The build type comes from a define `HG_BUILD_TYPE` set from `CMAKE_BUILD_TYPE` (`"Debug"` under `_DEBUG`); it cannot go stale within one build directory (stated choice, part of this call). For the commit: (a) a CMake define set at configure time: simple, but it goes stale after the next commit unless CMake reconfigures, and the dirty flag is wrong as soon as a file changes after configure. (b) A header generated at build time (a custom command writes commit id and dirty flag each build, rewriting the header only when they change): always current; one step on every build, and the including translation unit rebuilds on each commit. (c) No commit id: nothing to build, but results from different engine builds cannot be told apart. **Default (b)**, the header included only by the adapter's translation unit.
16. **Enabling `VK_KHR_pipeline_executable_properties`.** (a) Enabled only when supported and requested by a headless perf parameter (default off): production device unchanged; the device reports it through a new public `Device::executableStatisticsEnabled()` (an API addition on `Device`). (b) Not enabled; ISA statistics only from vendor tools (W11.7): no device change, no statistics in the adapter. **Default (a).**
17. **Capture flags through the compiler.** (a) A compile option in `Engine.Accel.Compile` (default off) that sets `CAPTURE_STATISTICS` on pipelines built for a perf run; `CAPTURE_INTERNAL_REPRESENTATIONS` as a second option, off. Cost: a new option and code path in the production compiler bundle that only perf runs use; the compiler is rewritten by #343 (call 2). (b) Always capture when the extension is on: simpler, but the specification says the flag "may disable pipeline caching or otherwise affect pipeline creation time", on every pipeline. **Default (a).**
18. **Pipeline cache in perf compiles.** (a) Perf compiles skip the shared cache: statistics never depend on a cache hit, as the specification says capture "may disable pipeline caching"; compile is slower. On M there is no cache (null cache, `VkPipelineCompiler.cpp:757`), so (a) is today's behaviour; once #343 merges, (a) needs a cache-bypass path in the compiler, so this call is gated on PR #343 (call 2). (b) Use the cache: faster, but whether a hit returns statistics is unknown (open check 4). **Default (a).**
19. **Vendor tools and debug labels.** (a) No vendor SDK; the zone is labelled with `VK_EXT_debug_utils` so RGP and Nsight captures find it (Q04.1 asks for such labels). Costs: debug utils outside Debug is an instance-extension change in `Application` (today under `#ifdef _DEBUG`, `Application.cpp:150-152`), and the labels need a command route (call 9). (b) No labels: nothing to enable, captures are harder to read. A vendor SDK or tool (RGA, RGP, Nsight) needs a separate call naming version, licence and size; none is proposed. **Default (a).**
20. **Editor surface.** (a) Material editor drawer "shader stats per pass". (b) GPU capture screen, pipeline state. (c) A separate shader bench panel. All read the same result file; the thread and process choice is call 4. **Default (a)**, decided with the screens (non-blocking: nothing in the adapter depends on it).
21. **Lavapipe and CI label.** (a) The functional perf checks (section 10) carry the existing `gpu` label and so run wherever the harness runs, including lavapipe (W26.3); no numbers are compared there. Cost: it widens what W26.3's CI runs (Q62.1: "without stressing the runners"), and test 1 fails there if lavapipe reports zero valid bits and call 12 is (b) (open check 5). (b) A separate label kept out of CI: CI unchanged, but the checks run only on workstations. **Default (b)** until open check 5 shows non-zero valid bits on lavapipe; then (a). Not a CI gate either way.

## 13. Open checks

Closed since the first draft: `RenderCommandBuffer` commands (section 2.4), the generated target name (section 2.7), whether `VkNativeBatch` exposes its command buffers (only the deleted hook option needed it), the capture flag text (section 5.1).

1. `timestampValidBits` and `timestampPeriod` on the owner's GPU and the RTX 4070 baseline: not found.
2. Per-vendor support and statistic names of `VK_KHR_pipeline_executable_properties` on Windows (AMD proprietary, NVIDIA, Intel): not found; capture cost not measured.
3. Whether the Vulkan pipeline statistics counts differ per vendor beyond the specification's warning: not found.
4. Whether a pipeline cache hit returns executable statistics with the capture flag: not found (the specification only says the flag may disable pipeline caching).
5. Lavapipe: timestamp valid bits, pipeline statistics, executable properties: not found (the Mesa lavapipe page returned 404; "lavapipe: add calibrated timestamp support" is a Mesa 21.1 search snippet only).
6. Any Vulkan or driver interface to fix GPU clocks for measurement: not found in the gathered facts. The vendor stable-clock modes named in owner call 13 (d) are not verified.
7. Debug utils and the validation layer outside `_DEBUG`: harness 6.3 checked it on 2026-11-14; not re-checked.
8. The thesis's barrier masks, timestamp stages, warm-up and statistics (§10.1): not on the source page; the thesis was not read.
9. Compute timing: blocked until compute pipelines exist (W12.2; `VkPipelineCompiler.cpp:298-303`, M).

## 14. Out of scope

Code, the editor screen, shader optimisations, CI wiring, vendor SDK integration.
