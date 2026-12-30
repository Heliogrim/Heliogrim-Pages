# GPU Test Harness

**Status**: <span class="hg-status design">experimental</span>
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7), `master`, 2026-12-05: the fixture, headless setup, device gate, function tier, contracts, report API, the PBR tests and the run requirements were rechecked; the report text and YAML layout, readback details and the per-kernel behaviour were not rechecked line by line. Snippets are trimmed from `src/Engine.Graphics.Gpu.Test/Test/*.cpp` at that commit. First written against engine commit [`a7252c7f`](https://github.com/Heliogrim/Heliogrim-Engine/tree/a7252c7f1d4b86b25784025fa1cfabc633134350), the head of `feat/wip` after PR [#193](https://github.com/Heliogrim/Heliogrim-Engine/pull/193), 2026-11-16. On `master` since 2026-11-24.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Graphics.Gpu.Test` (the harness and its tests, folder [`src/Engine.Graphics.Gpu.Test`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test)), `Engine.Graphics.Core` (the headless setup in [`Graphics`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Core/Graphics.cpp#L266)), `Engine.Graphics` ([`Application`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics/Application/Application.cpp) and [`Device`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics/Device/Device.cpp)), with `Engine.Accel.*` and `Engine.Driver.Vulkan` as the code under test. Since the render graph v2 merge the bundle also holds the graph's device tests (executor, renderer, blocks, scene and editor shapes), which link `Engine.Graphics.RenderGraph*`, `Engine.Graphics.Render.Passes` and, for the temporary editor-scene test, the editor libraries.
**Related**: [GPU test harness design](../../topics/quality-and-process/gpu-test-harness-design.md) (W26.1), [quality and process work packages](../../topics/quality-and-process/work.md) (W26.2 done, W26.3 open), [Accel shader toolchain](../accel/index.md), issues [#191](https://github.com/Heliogrim/Heliogrim-Engine/issues/191) (compiler diagnostics in the report) and [#192](https://github.com/Heliogrim/Heliogrim-Engine/issues/192) (included bindings are not sliced).

## Overview

**Use it** to check a shading function against an independent CPU reference (the function tier, `runFunction`), and to test GPU code that needs a real device with validation as the judge: render graph passes and blocks, the executor, descriptor and upload arenas, the pipeline backend, readback. Every test gets a fresh device, and any validation or synchronization-validation message fails it, which makes the bundle the place to catch missing barriers and leaked Vulkan objects.

**Do not use it** for code that needs no device: graph declarations and compiles go into `Engine.Graphics.RenderGraph.Test`, contract and report logic into the CPU-only tests of this bundle (`ContractTest`, `ReportTest`). It is not an image-comparison or golden-image tool, it does not run compute shaders through `runFunction`, and it is not a performance tool (validation distorts timing; benches opt out, see [Performance](#performance)).

### Purpose

Shading functions such as GGX or Schlick Fresnel used to be checked by running the whole renderer and pushing intermediate values into the screen. The harness checks one function in isolation. A test writes a small ASL fragment shader that calls the function once per texel, the harness draws it into a float image on a real GPU, reads the floats back and compares them with values computed on the CPU. The result is a pass or fail per check plus a report that says where, by how much, and with which inputs the output missed.

Every test brings up its own Vulkan instance and device with the validation layer, and any validation warning or error fails the test. That makes the validation layer the leak check.

What it does not do today: compute shaders (the engine cannot build compute pipelines yet), whole-pipeline or image comparisons, probes inside a function, and Release builds. See [Limits](#limits-and-known-issues).

### Where it sits

```hg-diagram
flowchart LR
    T["gtest TEST_F<br/>(Test/*.cpp)"]
    F["GpuTest fixture<br/>HeadlessEngine + ValidationCapture"]
    G["Graphics::setupHeadless<br/>instance, device, factories"]
    RF["runFunction<br/>(FunctionTier)"]
    AC["Engine.Accel.Lang / Compile<br/>parse, compose, glslang, pipeline"]
    DRV["Engine.Driver.Vulkan<br/>VkRCmdTranslator"]
    TGT["FunctionTarget<br/>RGBA32F image, readback"]
    CON["Contract kernels<br/>(CPU)"]
    REP["Report<br/>text + gpu-results/*.yaml"]
    SH[("assets/shader/shared/*.asl")]
    T --> F --> G
    T --> RF
    SH -->|"#include"| RF
    RF --> AC
    RF --> DRV
    RF --> TGT
    TGT -->|"Raster"| CON
    CON --> REP
```

The harness reuses the production compile and draw path: the same `parseModule`, `EffectCompiler`, `VkAccelerationPassFactory`, `RenderCommandBuffer` and `VkRCmdTranslator` the renderer uses. Only instance and device setup have a headless branch, and every new parameter defaults to the old behaviour.

## Quick start

A fixture is an empty subclass of `GpuTest`; a function test is one `runFunction` call. This test draws the texel centre into the target with dynamic rendering and compares it with the expectation. From [`PipelineRenderingTest.cpp#L20`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Test/PipelineRenderingTest.cpp#L20) (trimmed):

```cpp
TEST_F(PipelineRendering, PipelineWithoutRenderPassDraws) {

	const auto report = runFunction(
		device(),
		FunctionTestDesc {
			.name = "PipelineRendering.PipelineWithoutRenderPassDraws",
			.fragmentAsl = R"(
@output (mode = forward, id = "color") f32vec4 color;

fn main() {
	color = f32vec4(frag_coord.x, frag_coord.y, 0.0, 1.0);
}
)",
			.extent = math::uivec2 { 16uL, 8uL },
			.expected = [](const u32 x_, const u32 y_) {
				return math::fvec4 { static_cast<f32>(x_) + 0.5F, static_cast<f32>(y_) + 0.5F, 0.F, 1.F };
			},
			.inputs = [](const u32 x_, const u32 y_) { return "x=" + std::to_string(x_) + " y=" + std::to_string(y_); },
			.dynamicRendering = true
		}
	);

	EXPECT_TRUE(report.passed()) << report.text();
}
```

Build and run it with the commands under [Running it](#running-it), for example `--gtest_filter=PipelineRendering.*`. The report lands in `gpu-results/PipelineRendering.PipelineWithoutRenderPassDraws.report.yaml` beside the executable.

## Concepts

| Idea | What to hold on to |
|---|---|
| **Device per test** | `GpuTest::SetUp` builds a `HeadlessEngine` with only a graphics module, a Vulkan instance with validation and synchronization validation, and one device; `TearDown` destroys both. Nothing GPU-side survives a test, so a leak shows at `vkDestroyDevice`. |
| **Validation is the judge** | Every warning or error message of the layer fails the test in `TearDown`, also when all checks passed. A test that provokes a message on purpose scopes it with `validation().expect(id)`. |
| **The engine is global** | Constructing `HeadlessEngine` sets `Engine::getEngine()`, and production code finds the device through it. One engine per test; do not keep `device()` in a static. |
| **Function tier** | `runFunction(device(), FunctionTestDesc)` draws one fragment per texel into an RGBA32F target cleared to `-4096`, reads the floats back and runs the contract. It returns a `Report`; it never asserts itself. |
| **Contract** | A list of `Kernel`s over the whole raster: `absEpsilon`, `relEpsilon`, `monotonic`, `slopeEpsilon`, or your own lambda returning a `CheckResult`. The same contract holds on every GPU. |
| **Report** | Checks, error summaries against the expectation and the last passing run, and the inputs at failing texels. Written as YAML on every run, the raster stored on pass. |
| **Validated or not** | `validated()` returns `true` by default. A benchmark fixture overrides it to `false`: no layer, no capture, and `validation()` must not be called. |

**Threading.** The fixture and `runFunction` run on the gtest thread and block on `waitIdle` or `submitWait`. Graph-level tests (`ExecutorGpu`) start a two-worker scheduler in `SetUp`, run the executor on a scheduler task and wait for it with a 5 s deadline, so a hang fails the test instead of blocking the run.

```hg-diagram
flowchart LR
    W["write the test<br/>desc or graph"] --> B["build the target<br/>Heliogrim-Engine.Graphics.Gpu.Test"]
    B --> R["run with --gtest_filter"]
    R -->|"FAIL check"| Y["read report.text()<br/>and gpu-results/*.report.yaml"]
    R -->|"FAIL in TearDown"| V["read the validation messages<br/>under the failed EXPECT"]
    R -->|"pass"| S["raster saved as last.f32<br/>for the next vs previous"]
```

## Recipes

### Write a GPU test for a shading function

Wrap the function in a fragment shader that derives its inputs from `frag_coord`, compute the expectation from an independent CPU implementation at the texel centre, and pick a contract by the function's range. From [`PbrTest.cpp#L95`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Test/PbrTest.cpp#L95):

```cpp
TEST_F(Pbr, NdfGgx) {

	const auto report = runFunction(
		device(),
		FunctionTestDesc {
			.name = "Pbr.NdfGgx",
			.fragmentAsl = withPbr(R"(
@output (mode = forward, id = "color") f32vec4 color;

fn main() {
	let rough = 0.05 + 0.95 * frag_coord.x / 64.0;
	let ndh = frag_coord.y / 64.0;
	color = f32vec4(ndfGgx(ndh, rough), 0.0, 0.0, 1.0);
}
)"),
			.extent = extent,
			.expected = [](const u32 x_, const u32 y_) { return scalar(ggx(centre(y_), roughAt(x_))); },
			.inputs = [](const u32 x_, const u32 y_) { return pair("rough", roughAt(x_), "ndh", centre(y_)); },
			.contract = Contract { { relEpsilon(1e-4F, 1), monotonic(Axis::eY, 0, Order::eIncreasing) } }
		}
	);

	EXPECT_TRUE(report.passed()) << report.text();
}
```

`withPbr` prepends `pbrPrelude`, a copy of the functions under test from `assets/shader/shared/{math,pbr}.asl` ([`PbrTest.cpp#L53`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Test/PbrTest.cpp#L53)), because `assets/` is not in the engine repository. `PbrPrelude.MatchesSharedShaders` compares the copy line by line with the shipped files and skips when the assets are absent.

- **Pitfall 1:** the shader's `64.0` must equal the C++ `side`; nothing checks it. A mismatch shows as an error that grows along one axis in `errorMap`.
- **Pitfall 2:** with the default `channels_ = 4`, the constant channels are compared too. Write constants the expectation repeats (as `scalar()` does) or pass `channels_ = 1`.
- **Pitfall 3:** a new kind of check needs a negative control that must fail, as `Pbr.ChangedFunctionFails` does with exponent 4 instead of 5.

### Test with dynamic rendering or multiview

Set `.dynamicRendering = true` to compile against attachment formats without a render pass. Add `.viewMask` (contiguous from bit 0) to render into array layers; every layer is checked against the same expectation and its results are named `<check>@layer<i>`. From [`PipelineRenderingTest.cpp#L44`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Test/PipelineRenderingTest.cpp#L44) (trimmed):

```cpp
.extent = math::uivec2 { 8uL, 8uL },
.expected = [](const u32, const u32) { return math::fvec4 { 0.25F, 0.5F, 0.75F, 1.F }; },
.inputs = [](const u32 x_, const u32 y_) { return "x=" + std::to_string(x_) + " y=" + std::to_string(y_); },
.dynamicRendering = true,
.viewMask = 0b11uL
```

- **Pitfall:** a `viewMask` without `dynamicRendering`, or with a gap (`0b101`), trips the assert at the top of `runFunction` ([`FunctionTier.cpp#L73`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/FunctionTier.cpp#L73)); in a build without asserts it draws the wrong layers.

### Expect a validation message on purpose

A test that checks that validation catches something scopes the expected message id; any other message still fails the test. From [`SyncValidationTest.cpp#L25`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Test/SyncValidationTest.cpp#L25) (trimmed):

```cpp
// Sync validation reports hazards inside one command buffer while recording, so expect them from here on
const auto expected = validation().expect("SYNC-HAZARD-READ-AFTER-WRITE");

// Fill, then copy from the filled buffer, without a barrier between the two
recording.cmd.begin();
recording.cmd.vkCommandBuffer().fillBuffer(source.buffer.buffer, 0uLL, VK_WHOLE_SIZE, 1uL);
recording.cmd.vkCommandBuffer().copyBuffer(source.buffer.buffer, target.buffer.buffer, vk::BufferCopy { 0uLL, 0uLL, bytes });
recording.cmd.end();

queue->submitWait(recording.cmd);
const auto errors = expected.messages();
```

- The scope ends with the `ExpectedValidation` object, also on an exception (`ValidationCapture.ScopeEndsOnUnwind`).
- **Pitfall:** a leak is reported at `vkDestroyDevice`, after the test body. To assert on it, call `teardownDevice()` in the body, read `validation().messages()` and then `validation().clear()`, as `GpuTest.LeakIsDetected` does ([`DeviceTest.cpp#L34`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Test/DeviceTest.cpp#L34)).

### Run a render graph on the device

`ExecutorGpu` ([`Harness/ExecutorGpu.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/ExecutorGpu.hpp#L52)) adds a scheduler, a `compile(Declaration)` helper that runs the compile steps without an interface source, `LambdaBody` and `runFrame`. A switch test, from [`ExecutorTest.cpp#L498`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Test/ExecutorTest.cpp#L498) (trimmed):

```cpp
Declaration decl {};
BlockBuilder builder { decl };
const auto desc = BufferDesc { .size = SizeRule { .mode = SizeRule::Mode::eFixed, .bytes = 256uLL } };
const auto left = builder.resource("left", desc, Lifetime::eTransient, Unwritten::eClear);
const auto right = builder.resource("right", desc, Lifetime::eTransient, Unwritten::eClear);
builder.switch_("quality", 2u)
       .branch(0u, [&](ref<GroupBuilder> group_) { group_.pass<NoBody>("left").kind(PassKind::eTransfer).writes(left, Access::eTransferDst); })
       .branch(1u, [&](ref<GroupBuilder> group_) { group_.pass<NoBody>("right").kind(PassKind::eTransfer).writes(right, Access::eTransferDst); });
auto compiled = compile(std::move(decl), true);

DeviceBlockSource source { device() };
ResourcePool pool { source };
FrameState state { device(), pool, compiled, [](StringView) { return 0uLL; }, target };
state.activate();

std::array<std::atomic<u32>, 2uz> hits {};
LambdaBody first { [&](ref<PassContext>) { ++hits[0]; } };
LambdaBody second { [&](ref<PassContext>) { ++hits[1]; } };
std::array<ptr<PassBody>, 2uz> bodies { &first, &second };
const std::array<u32, 1uz> selection { 1uL };

CommandPools pools { device() };
Executor executor { device(), *_scheduler, pools, nullptr, make_uptr<driver::vk::VkRCmdTranslator>() };
driver::vk::VkTimeline timeline { device()->vkDevice() };

ASSERT_TRUE(runFrame(executor, *compiled, state, timeline, selection, bodies).finished);
executor.retire(0uL, timeline);

timeline.shutdown();
EXPECT_TRUE(eventually(_finished, _spawned.load()));
device()->graphicsQueue()->vkQueue().waitIdle();
```

- Bodies are per position in the compiled order, not in declaration order.
- **Pitfall:** end every frame with `retire`, shut the timeline down and wait for the spawned tasks and the queue before the test returns. Otherwise `TearDown` destroys the device under work in flight, and the holder check (`Device still had N holder(s)`) or validation fails the test.
- For a whole renderer (`GraphRenderer`, blocks, shapes) start from `GraphRendererTest.cpp`, `IblBlockTest.cpp` or `SceneShapeTest.cpp`.

## Reference

Namespace `hg::test::gpu`; headers at `f4ed2f8db` under [`src/Engine.Graphics.Gpu.Test/Harness`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness).

| Type or function | What it does | Header |
|---|---|---|
| `GpuTest` | Fixture: `device()`, `validation()`, `teardownDevice()`, virtual `validated()` | [`GpuTest.hpp#L21`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/GpuTest.hpp#L21) |
| `validationLayerAvailable()` | Whether `VK_LAYER_KHRONOS_validation` is installed | [`GpuTest.hpp#L16`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/GpuTest.hpp#L16) |
| `ValidationCapture` | `messages()`, `clear()`, `expect(id)` returning `ExpectedValidation`, `release()` | [`ValidationCapture.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/ValidationCapture.hpp#L13) |
| `HeadlessEngine` | Engine with only a graphics module; `onInstance`, `beforeInstance`, `instanceNext` hooks | [`HeadlessEngine.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/HeadlessEngine.hpp#L15) |
| `FunctionTestDesc`, `runFunction` | The function tier; fields `name`, `fragmentAsl`, `extent`, `expected`, `inputs`, `contract`, `dynamicRendering`, `viewMask` | [`FunctionTier.hpp#L19`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/FunctionTier.hpp#L19) |
| `Contract`, `Kernel`, `CheckResult`, `check`, `absEpsilon`, `relEpsilon`, `monotonic`, `slopeEpsilon`, `Axis`, `Order`, `defaultAbsEpsilon`, `listCap` | Contracts and kernels | [`Contract.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/Contract.hpp#L11) |
| `Report`, `InputsAt`, `ErrorSummary`, `makeReport`, `store::resultDir`, `store::loadPrevious`, `store::savePassing`, `store::writeReport` | Report and its files | [`Report.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/Report.hpp#L22) |
| `FunctionTarget`, `sentinel`, `recordWithView` | Float target with clear and per-layer `read`; record a v2 command buffer against one view | [`FunctionTarget.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/FunctionTarget.hpp#L14) |
| `Raster` | Extent and row-major `fvec4` texels | [`Raster.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/Raster.hpp) |
| `ExecutorGpu`, `LambdaBody`, `compile`, `runFrame`, `eventually` | Graph-level fixture with a scheduler | [`ExecutorGpu.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/ExecutorGpu.hpp#L52) |
| `Graphics::setupHeadless`, `Graphics::destroyHeadless` (`hg::engine`) | Headless instance and device | [`Engine.Graphics.Core/Graphics.hpp#L92`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Core/Graphics.hpp#L92) |

Configuration:

| Setting | Where | Default |
|---|---|---|
| `HELIOGRIM_TEST_GPU` | environment, read by `selectHeadless` | unset: a discrete GPU wins, else the first that qualifies |
| `HG_TEST_SHADER_ROOT` | compile definition in the bundle's `CMakeLists.txt` | `${CMAKE_SOURCE_DIR}/assets/shader` |
| `HG_TEST_ASSET_ROOT` | compile definition, for the temporary editor-scene test | `<exe dir>/assets` |
| ctest label | `LABELS gpu` | excluded with `ctest -LE gpu` |

## Performance

Measured during W26.2 (Debug, RX 9070 XT, 2026-11-15; see [Fixture lifecycle](#fixture-lifecycle)): a device-only test about 100-130 ms, a function test 540-940 ms, the 33-test bundle about 6 s. Not re-measured at `f4ed2f8db`, where the bundle has grown to about 200 test cases (count of `TEST`/`TEST_F` lines) with the render graph's device tests; the design's target was 1 s per test and 30 s per bundle ([design](../../topics/quality-and-process/gpu-test-harness-design.md)). To get a current figure, run the whole bundle once on a Debug build and read gtest's per-test and total times.

- Device bring-up dominates a device-only test; do not share a device across tests to save it (it would hide leaks).
- Validation and synchronization validation slow every call. Shader or graph timing never comes from this bundle's validated tests; benches override `validated()` and run on an optimised build (`GraphBenchTest.cpp`, render graph [Performance](../render-graph/index.md#performance)).

## How it works

### Files

| File | What it holds |
|------|---------------|
| [`Harness/HeadlessEngine.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/HeadlessEngine.hpp) | an `Engine` with only a `Graphics` module; every other module getter returns `nullptr` |
| [`Harness/GpuTest.{hpp,cpp}`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/GpuTest.cpp) | the gtest fixture: device per test, validation check in `TearDown` |
| [`Harness/ValidationCapture.{hpp,cpp}`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/ValidationCapture.cpp) | a `VkDebugUtilsMessengerEXT` that stores warning and error messages |
| [`Harness/FunctionTarget.{hpp,cpp}`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/FunctionTarget.cpp) | the `R32G32B32A32_SFLOAT` target: clear, read back into a `Raster` |
| [`Harness/FunctionTier.{hpp,cpp}`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/FunctionTier.cpp) | `FunctionTestDesc` and `runFunction`: the one entry point a function test calls |
| [`Harness/Contract.{hpp,cpp}`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/Contract.cpp) | `Contract`, `Kernel`, `CheckResult` and the four built-in kernels |
| [`Harness/Report.{hpp,cpp}`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/Report.cpp) | `Report`, `makeReport`, and `store::` (YAML report, previous-run file) |
| [`Harness/Raster.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/Raster.hpp) | `Raster`: an extent and row-major `fvec4` texels, row 0 on top |
| [`Harness/ExecutorGpu.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Harness/ExecutorGpu.hpp) | `ExecutorGpu`: `GpuTest` plus a two-worker scheduler, `compile`, `LambdaBody`, `runFrame` for render graph tests |
| `Harness/HostBuffer`, `FlatImage`, `SceneGpu`, `SkyCube`, `IblHelpers`, `EditorSceneBoot` | helpers of the render graph tests: host-visible buffers, flat images, scene and sky fixtures, IBL references, the temporary editor-scene boot |
| `Test/*.cpp` | `DeviceTest` (device, leak, GPU selection), `ReadbackTest`, `ContractTest`, `ReportTest` (CPU only), `FunctionTierTest` (harness behaviour), `PbrTest` (the real checks); since the render graph v2 merge also `ValidationCaptureTest`, `SyncValidationTest`, `PipelineRenderingTest` (dynamic rendering, multiview), and the graph's device tests (`ExecutorTest`, `GraphRendererTest`, `IblBlockTest`, `SceneShapeTest`, `UiFragmentTest`, `EditorSceneTest`, arenas, pools, timeline, pipeline cache and backend, `GraphBenchTest`) |

### Headless setup in Engine.Graphics

`Graphics::setupHeadless(onInstance_, instanceNext_)` (in `Engine.Graphics.Core` at `f4ed2f8db`) creates only the instance, the device, its queues and the buffer and texture factories: no window, surface, swapchain, caches, pools, loaders or renderer.

1. `Application::setup(true, instanceNext_)` creates the instance with the same layer and extension lists as production. On failure it rethrows instead of calling `exit(-1)`. `instanceNext_` is chained into the instance create info; the fixture passes `vk::ValidationFeaturesEXT` with synchronization validation and the layer setting `syncval_shader_accesses_heuristic` (without it, sync validation ignores shader accesses).
2. `onInstance_` runs with the new instance. The fixture uses it to attach the validation messenger before the device exists.
3. `Device::setup()` takes the headless branch, `selectHeadless`. A physical device qualifies when it has the engine's device extensions (`VK_KHR_swapchain`, `VK_KHR_multiview`, `VK_KHR_separate_depth_stencil_layouts`), Vulkan 1.3 with `timelineSemaphore`, `synchronization2` and `dynamicRendering` (the render graph's requirement, `supportsGraphFeatures`, shared with the windowed path), the features `shaderInt8`, `separateDepthStencilLayouts` and `multiview`, and `R32G32B32A32_SFLOAT` with color-attachment and transfer-source support in optimal tiling. A discrete GPU wins; otherwise the first match is taken.
4. If `HELIOGRIM_TEST_GPU` is set, only devices whose name contains the value (case-insensitive) are considered. No match, or no qualifying device at all, throws `std::runtime_error("no GPU with these capabilities found")`.
5. The headless device is created without device layers (the loader warns about them, and the capture would count the warning). A failure after `vkCreateDevice` rolls back the queues, the allocator and the device before the exception leaves.

`Graphics::destroyHeadless(beforeInstance_)` waits on all three queues with the C `vkQueueWaitIdle` (the vk-hpp wrapper throws after a device loss and would skip teardown), destroys the factories and the device, calls `beforeInstance_`, destroys the instance, and finally throws `std::logic_error("Device still had N holder(s) after destroy.")` if anything else still held the `sptr<Device>`.

### Fixture lifecycle

```hg-diagram
sequenceDiagram
    participant GT as gtest
    participant F as GpuTest
    participant E as HeadlessEngine
    participant G as Graphics
    participant V as ValidationCapture
    GT->>F: SetUp()
    F->>F: validationLayerAvailable()? else SKIP "validation layer not installed"
    F->>E: make_uptr (becomes Engine::getEngine())
    F->>E: preInit, init, postInit
    E->>G: setupHeadless(onInstance)
    G->>V: onInstance: create messenger
    G->>G: select and create device
    GT->>F: test body (device(), runFunction, ...)
    GT->>F: TearDown()
    F->>E: shutdown, exit (teardownDevice)
    E->>G: destroyHeadless(beforeInstance)
    G->>G: wait queues, destroy device (leak messages arrive here)
    G->>V: beforeInstance: release messenger
    G->>G: destroy instance
    F->>F: EXPECT messages().empty(), print them
```

Points that matter when writing a test:

- **One device per test.** The validation layer reports leaked device objects at `vkDestroyDevice`, so a device that lives longer than a test would hide leaks. Measured during W26.2 (Debug, RX 9070 XT): a device-only test about 100-130 ms, a function test 540-940 ms, the bundle about 6 s.
- **The engine is global.** Constructing `HeadlessEngine` sets `Engine::getEngine()`. The accel compile and pass code finds the device through `Engine::getEngine()->getGraphics()->getCurrentDevice()`, which is why a test engine is needed at all.
- **Any warning fails.** The messenger captures severities warning and error, of types general, validation and performance. `TearDown` lists every message under the failed `EXPECT_TRUE`. Messages whose id is scoped with `validation().expect(id)` go to that scope instead; every other message still fails.
- **Missing layer, wrong build.** Without `VK_LAYER_KHRONOS_validation` installed, `SetUp` skips the test (`GTEST_SKIP`, "validation layer not installed"); `GpuTestEnv.ValidationLayerRequired` fails instead, so a machine without the layer still shows red once. With the layer installed but no `VK_EXT_debug_utils` (a Release build), the capture throws "validation layer not active" and `SetUp` fails. A fixture whose `validated()` returns `false` skips the layer check and the capture entirely.
- **`teardownDevice()`** can be called from the test body to force the leak report early; it is idempotent, and `validation()` still returns the captured messages afterwards. `GpuTest.LeakIsDetected` does this and then calls `validation().clear()` so the expected leak does not fail the test.
- A setup failure (`no GPU ...`, instance or device creation) is reported by `FAIL()` in `SetUp`; gtest then skips the body but still runs `TearDown`.

### The function tier

`runFunction(device, desc)` is the whole API for a function test. A `FunctionTestDesc` holds:

| Field | Meaning | Default |
|-------|---------|---------|
| `name` | report and previous-run file name, for example `"Pbr.NdfGgx"` | none |
| `fragmentAsl` | ASL fragment shader text | none |
| `extent` | raster size in texels | 32×32 |
| `expected` | `fvec4(u32 x, u32 y)`: the expected texel | none |
| `inputs` | `String(u32 x, u32 y)`: a description of the inputs at a texel, printed for failing or changed texels | none |
| `contract` | list of kernels | `absEpsilon(1e-5)` on all four channels |
| `dynamicRendering` | compile against the attachment format and draw inside `beginRendering`, with no render pass | `false` |
| `viewMask` | multiview with `dynamicRendering`: bit i renders array layer i, every layer is checked; contiguous from bit 0 | `0` |

What `runFunction` does, in order:

```hg-diagram
flowchart TD
    A["FunctionTarget(extent)<br/>clear to sentinel -4096"] --> B["expected raster from desc.expected<br/>loadPrevious(name)"]
    B --> C["parseStage: cover vertex shader + desc.fragmentAsl<br/>includes below HG_TEST_SHADER_ROOT"]
    C --> D["buildGraphicsPass(color in, color out)<br/>EffectCompiler::compile, no target symbols"]
    D -->|"pipeline == nullptr"| X["read target; single check 'compile' fails<br/>notes = parse diagnostics"]
    D --> E["draw: 3 vertices, one triangle<br/>RenderCommandBuffer -> VkRCmdTranslator -> submit, waitIdle"]
    E --> F["read target into Raster"]
    F --> G["checks = gpu-ran + contract kernels"]
    G --> H["makeReport; writeReport (always)<br/>savePassing (on pass)"]
    X --> H
```

- **Two draw paths.** The diagram shows the default render-pass path. With `dynamicRendering` no pass is built: the effect compiles against a `DynamicRenderingSpecification` (RGBA32F, the view mask), the draw records `beginRendering` with load and store, and `recordWithView` submits it through the v2 translation. With a view mask, each extra layer is read and checked under the names `<check>@layer<i>`.
- **One fragment per texel.** The harness supplies the vertex shader: a single triangle with corners (-1,-1), (3,-1), (-1,3), clipped to the target. The fragment shader reads its texel from the builtin `frag_coord`; `frag_coord.xy` is the texel centre, `(x + 0.5, y + 0.5)`, with row 0 on top.
- **Output contract.** The shader must declare `@output (mode = forward, id = "color") f32vec4 color;`. The pass is built with the target as both input and output, so the render pass loads the sentinel clear instead of clearing again.
- **Proof the GPU ran.** The target is cleared to `sentinel` (`-4096.0`) first. The `gpu-ran` check passes when at least one texel differs from the sentinel in any channel. It does not check that every texel was written; the contract does that.
- **Includes.** `#include <shared/pbr.asl>` resolves below `HG_TEST_SHADER_ROOT`, which CMake sets to `${CMAKE_SOURCE_DIR}/assets/shader`. An absolute path or one that leaves the root resolves to nothing and the parser reports `unknown include '<name>'`.
- **No target symbols.** The specification passes an empty target list, so nothing is sliced: every function and binding an include declares stays in the shader (see [#192](https://github.com/Heliogrim/Heliogrim-Engine/issues/192)).

### Worked example: `Pbr.NdfGgx`

From [`Test/PbrTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Gpu.Test/Test/PbrTest.cpp). The test checks `ndfGgx` (a copy of the one in `shared/pbr.asl`) over a 64×64 raster: roughness along x, N·H along y.

**1. Fixture.** A test suite is an empty subclass of `GpuTest`:

```cpp
class Pbr :
	public GpuTest {};

// Enough texels per axis to resolve the shape of each lobe; matches the 64-step input sweeps.
inline constexpr static u32 side = 64uL;
inline constexpr static math::uivec2 extent { side, side };

// Lowest swept roughness; keeps the GGX lobe resolvable on a 64-texel raster and the epsilon guard inactive.
inline constexpr static f64 minRough = 0.05;
```

**2. Input mapping on the CPU side.** The helpers compute the same input the shader computes from `frag_coord`, at the texel centre:

```cpp
[[nodiscard]] f64 centre(const u32 i_) {
	return (static_cast<f64>(i_) + 0.5) / static_cast<f64>(side);
}

[[nodiscard]] f64 roughAt(const u32 i_) {
	return minRough + (1.0 - minRough) * centre(i_);
}

[[nodiscard]] math::fvec4 scalar(const f64 value_) {
	return math::fvec4 { static_cast<f32>(value_), 0.F, 0.F, 1.F };
}
```

**3. An independent CPU reference.** It is written from the paper, not copied from the shader, and computed in `f64`:

```cpp
// Walter et al. 2007, eq. 33 with alpha = rough^2 (Burley 2012 remapping, as the shader states).
[[nodiscard]] f64 ggx(const f64 ndh_, const f64 rough_) {
	const auto alpha2 = std::pow(rough_, 4.0);
	const auto cos2 = ndh_ * ndh_;
	const auto tan2 = (1.0 - cos2) / cos2;
	const auto term = alpha2 + tan2;
	return ndh_ <= 0.0 ? 0.0 : alpha2 / (pi * cos2 * cos2 * term * term);
}
```

The shader uses the form `ap2 / (PI * ((ndh² (ap2 - 1) + 1)²))`; the reference uses the tangent form. Two different formulas that agree are the check.

**4. The test.** Wrapper shader, expectation, input description and contract in one call:

```cpp
TEST_F(Pbr, NdfGgx) {

	const auto report = runFunction(
		device(),
		FunctionTestDesc {
			.name = "Pbr.NdfGgx",
			.fragmentAsl = withPbr(R"(
@output (mode = forward, id = "color") f32vec4 color;

fn main() {
	let rough = 0.05 + 0.95 * frag_coord.x / 64.0;
	let ndh = frag_coord.y / 64.0;
	color = f32vec4(ndfGgx(ndh, rough), 0.0, 0.0, 1.0);
}
)"),
			.extent = extent,
			.expected = [](const u32 x_, const u32 y_) { return scalar(ggx(centre(y_), roughAt(x_))); },
			.inputs = [](const u32 x_, const u32 y_) { return pair("rough", roughAt(x_), "ndh", centre(y_)); },
			.contract = Contract { { relEpsilon(1e-4F, 1), monotonic(Axis::eY, 0, Order::eIncreasing) } }
		}
	);

	EXPECT_TRUE(report.passed()) << report.text();
}
```

Things to notice:

- Until 2026-12-04 the shader included `<shared/math.asl>` and `<shared/pbr.asl>` (`pbr.asl` needs `PI` from `math.asl`, so `math.asl` came first). Engine commit `615029e51` ("inline the pbr functions under test") replaced the includes with `withPbr`, which prepends `pbrPrelude`, a copy of `PI`, `EPSILON_F32` and the four functions, because `assets/` is not in the engine repository. `PbrPrelude.MatchesSharedShaders` checks the copy against the shipped files when they are present.
- The shader divides by the literal `64.0`. It must equal `side`; nothing checks that the two agree.
- The result goes into `.x`; the other channels are constants. The contract passes `channels_ = 1`, so only channel 0 is compared.
- GGX spans several orders of magnitude over the raster, so the contract is relative (`relEpsilon(1e-4)`), plus a shape check: the lobe must not decrease towards N·H = 1 (`monotonic` along y).
- The assertion prints `report.text()`, so a failure shows the checks, the error summary and the inputs at failing texels.

`Pbr.ChangedFunctionFails` is the negative control: a local Fresnel copy with exponent 4 instead of 5 must fail `absEpsilon` and list `(0, 0) ct=0.007812 f0=0.04 f90=1` among the inputs. A new kind of check deserves the same kind of control.

### Contracts and tolerances

A `Contract` is a list of `Kernel`s, each `std::function<CheckResult(actual, expected)>` over the whole raster. `check()` first compares extents and texel counts; a mismatch returns a single failed `extent` result and no kernel runs.

| Kernel | Fails a texel when | `measured` |
|--------|--------------------|------------|
| `absEpsilon(eps, channels = 4)` | `|a - e| > eps` in any of the first `channels`, or either value is not finite | max error |
| `relEpsilon(eps, channels = 4)` | `|a - e| / max(|e|, 1e-6) > eps`, or not finite | max relative error |
| `monotonic(axis, channel, order)` | the next texel along `axis` breaks the order, or either is not finite; uses `actual` only | failing count |
| `slopeEpsilon(axis, channel, eps)` | the step along `axis` differs from the expected step by more than `eps`, or not finite | max step error |
| your own lambda | whatever it returns | yours |

- `defaultAbsEpsilon` is `1e-5`. The W26.2 run measured 3.6e-6 relative error for GGX and about 6e-8 absolute for the other PBR terms, so the defaults leave head room on the reference GPU. The same contract is meant to hold on every implementation, lavapipe included; the harness never loosens it per device.
- Non-finite values always fail, but they do not raise `measured`. A NaN-only failure shows `failing > 0` with `measured 0`.
- Each result lists at most `listCap` (32) failing texels; `failing` is the full count. `monotonic` lists the second texel of a broken pair, `slopeEpsilon` the first.
- With the default `channels_ = 4`, the alpha and unused channels are compared too. Write constants into them that the expectation repeats, as `scalar()` does, or pass `channels_ = 1`.

### Readback

`FunctionTarget` builds a device-local `R32G32B32A32_SFLOAT` image with color-attachment, transfer-source and transfer-destination usage. It rests in `eColorAttachmentOptimal` between operations.

- `clear(value)` records a transfer clear and transitions back to the attachment layout.
- `read()` creates a host-visible, host-coherent staging buffer, copies the image with tightly packed rows, adds a transfer-to-host barrier, transitions the image back and copies the mapped memory into a `Raster`.
- Both submit one command buffer and block with `submitWait`. The staging buffer and the command buffer are released on every path, including throws.

The raster is exactly what the GPU wrote: no conversion, no gamma. `ReadbackTest` checks a clear round trip, including an odd 33×17 extent with a second target alive.

### Report

`makeReport` turns the checks into a `Report`:

1. `checks`: `gpu-ran` first, then the contract's results in order (or a single `compile` result).
2. `vsExpected`: max error, where, and mean, using the largest absolute error over all four channels of a texel; plus `errorMap`, the absolute error per channel.
3. `vsPrevious` and `changedTexels`: the same summary against the last **passing** run of this test name, and the number of texels that differ at all (bit-exact). Missing when no run is stored or the extent changed.
4. `inputs`: the `desc.inputs` text for each listed texel, failing texels from all checks first, then changed texels, at most 32.

`report.text()` prints `notes` (parse diagnostics), one `PASS`/`FAIL` line per check, both summaries and the input lines. The shape of the text for `Pbr.ChangedFunctionFails` (64×64, so `gpu-ran` measures 4096 written texels; other values elided):

```text
PASS gpu-ran: failing 0, measured 4096
FAIL absEpsilon: failing ..., measured ...
PASS monotonic: failing 0, measured 0
FAIL slopeEpsilon: failing ..., measured ...
vs expected: max ... at (0, 0), mean ...
vs previous: no stored run
(0, 0) ct=0.007812 f0=0.04 f90=1
...
```

Files in `gpu-results/`, next to the test executable (found through `GetModuleFileNameW` on Windows, the current directory elsewhere):

| File | Written | Content |
|------|---------|---------|
| `<name>.report.yaml` | every run | `test`, `passed`, `width`, `height`, `checks`, `vsExpected`, `vsPrevious` and `changedTexels` when present, `inputs`, `errorMap` (one row of max-channel errors per raster row) |
| `<name>.last.f32` | only on pass | two `u32` (width, height) then the raw `fvec4` texels |

Both are written to a `.tmp` file and renamed, so a failed write never leaves a truncated file. Neither is committed.

## Running it

Build and run (Debug only, see below):

```powershell
rtk cmake --build .\cmake-build-debug-visual-studio-clang --target Heliogrim-Engine.Graphics.Gpu.Test -j 7
rtk .\dist\Debug\amd64-windows\Heliogrim-Engine.Graphics.Gpu.Test.exe --gtest_color=no
rtk .\dist\Debug\amd64-windows\Heliogrim-Engine.Graphics.Gpu.Test.exe --gtest_color=no --gtest_filter=Pbr.*
```

- The bundle is built with `EXCLUDE_FROM_ALL_TESTS`: it is **not** part of `Heliogrim-AllTests`. Build its target by name.
- ctest gets the label `gpu`, and tests are discovered with `DISCOVERY_MODE PRE_TEST`, so building never runs the executable. A machine without a GPU skips the bundle with `ctest -LE gpu`.
- Set `HELIOGRIM_TEST_GPU=<part of the device name>` to pick a GPU on a machine with several.
- The executable reads shared shader files from `assets/shader/` of the source tree configured into it (`HG_TEST_SHADER_ROOT` is an absolute path). The assets are a separate checkout; without them every include fails. The PBR tests no longer include them (they carry a copy of the functions), and `PbrPrelude.MatchesSharedShaders` skips without them; the `IncludeOutsideRootFails` test and any new test that uses `#include` still need them.

Requirements:

- A Vulkan 1.3 device and driver with the features listed under [headless setup](#headless-setup-in-enginegraphics), including `VK_KHR_swapchain` (the extension list is shared with production, even though no swapchain is made).
- The Vulkan SDK's `VK_LAYER_KHRONOS_validation`, `VK_LAYER_KHRONOS_synchronization2` and `VK_LAYER_KHRONOS_shader_object`. `Application` requests all three in Debug without checking they exist, so a missing one fails instance creation (headless rethrows the error into `SetUp`).
- A **Debug** build. `Application` enables the validation layers and `VK_EXT_debug_utils` only under `_DEBUG`.

## Debugging

| Symptom | Cause and where to look |
|---------|-------------------------|
| `validation layer not active` from `SetUp` | this is a Release build (the layer may be installed but `VK_EXT_debug_utils` is not enabled, so the messenger cannot be created) |
| tests reported as skipped, "validation layer not installed" | the Vulkan SDK's validation layer is not installed; `GpuTestEnv.ValidationLayerRequired` fails on the same machine |
| `no GPU with these capabilities found` | no device passes `supportsHeadless`, or `HELIOGRIM_TEST_GPU` matches no device name |
| `FAIL compile` with `error[ASL....]` in the notes | a parse or typecheck error in `fragmentAsl` or an include |
| `FAIL compile` with only `effect compile failed; the composer logged its diagnostics` | the error came from composition (merge, contract, layout) or glslang; it is in the console log only ([#191](https://github.com/Heliogrim/Heliogrim-Engine/issues/191)) |
| `unknown include '<name>'` | the path is absolute, leaves `assets/shader`, or the file is missing |
| `FAIL gpu-ran` | nothing was drawn, or every texel holds exactly `-4096` |
| test passes its checks but fails in `TearDown` with validation messages | a validation warning or a leaked Vulkan object; the messages are printed under the failed expectation |
| `Device still had N holder(s) after destroy.` | something still holds the `sptr<Device>` at teardown, for example a `FunctionTarget` or a copy of `device()` kept in a fixture member or a static |
| abort inside `VkRCmdTranslator` before submit | most likely an included library declares `@input` bindings that have no descriptors ([#192](https://github.com/Heliogrim/Heliogrim-Engine/issues/192)) |
| `vs previous` shows unexpected changes | the stored run is the last *passing* run of that name; delete `gpu-results/<name>.last.f32` to reset |

| a `SYNC-HAZARD-*` message fails a graph or pass test | a missing or wrong barrier; in a render graph test the graph derives barriers, so look at the declared accesses (a read declared as the wrong `Access`, a write the graph does not know about) |
| `runFrame(...).finished` is `false` in an `ExecutorGpu` test | the frame did not finish within `testDeadline` (5 s): a hang in recording or a timeline value that is never signalled |

The YAML report is the place to read a failure in detail: `errorMap` shows the error over the whole raster, which makes a wrong axis or an off-by-half-texel input mapping obvious at a glance.

## Limits and known issues

- **Debug only** (checked before 2026-12-26; at `094d2f3bc` `Application` also enables the layer and `VK_EXT_debug_utils` in other build types when the caller requests validation, so this limit is likely out of date; not run). In Release the validation layers and `VK_EXT_debug_utils` are not enabled, so every validated fixture test fails in `SetUp` (benches with `validated()` returning `false` run). This is on purpose (no validation means no leak check), but there is no Release story yet.
- **Included `@input` bindings break the draw.** With no target symbols nothing is sliced, so a library such as `shared/lighting.brdf.asl` brings its bindings along without descriptors; the test aborts before submit. Today only `shared/math.asl` and `shared/pbr.asl` are safe ([#192](https://github.com/Heliogrim/Heliogrim-Engine/issues/192)).
- **Compiler-stage diagnostics are not in the report**, only in the log ([#191](https://github.com/Heliogrim/Heliogrim-Engine/issues/191)).
- **Fragment path only.** No compute tier (the engine has no compute pipeline creation), no pipeline tier, no image comparison, no probes inside a function.
- **No CI.** W26.3 (lavapipe in CI with the same contracts) is not done; the contracts are only proven on the owner's AMD RX 9070 XT.
- **The bundle depends on assets outside the repository** through an absolute include root fixed at configure time.
- **Test names are file names.** Two tests with the same `name` share a report and a previous run. `FunctionTier.IncludeOutsideRootFails` reuses one name inside a loop on purpose.
- **Leaks at instance destruction are not captured.** The messenger is released just before `vkDestroyInstance`, so only messages up to `vkDestroyDevice` count.
- **Writing exactly `-4096` everywhere looks like no write.** `FunctionTier.UnwrittenTargetFails` writes the sentinel for exactly this reason; its comment notes that using `discard` instead would need the demote-to-helper device feature.

## Changing it

- **A new function test**: copy the `PbrTest.cpp` pattern. Keep the wrapper shader in the test as text, compute the expectation from an independent CPU implementation at texel centres, pick an absolute or relative epsilon by the function's range, add a shape kernel where the shape matters, and pass `report.text()` to the assertion. Add a negative control for a new kind of check.
- **A new kernel**: add it to `Contract.{hpp,cpp}` next to the others, return a `CheckResult` with a unique `name`, fail on non-finite values, cap the listed texels with `listCap`, and cover it in `ContractTest` (CPU only, no device).
- **Report format**: `Report.hpp` and `store::writeReport`; `ReportTest` pins the text, the YAML and the previous-run file without a device. The YAML is meant to be read by programs and agents, so keep keys stable.
- **Headless setup**: the production path must stay unchanged. `Graphics::setupHeadless`/`destroyHeadless`, `Application::setup(bool)` and the `headless()` branches in `Device::setup()` are the only headless code. `DeviceTest` covers device bring-up, leak detection and the `HELIOGRIM_TEST_GPU` failure.
- **Device requirements**: `supportsHeadless` in `Device.cpp` is the gate. When a shader under test needs another device feature (the emitter reports them in `GlslRequirements`, for example `shaderFloat16`), check that the device creation enables it and add it to the gate, so a device without it fails with the clear message instead of a validation error.
- After adding a file to the bundle, reconfigure CMake: sources are globbed per directory.
- **A render graph device test**: derive from `ExecutorGpu` for executor-level tests, or follow `GraphRendererTest.cpp` for a whole renderer; the render graph page's [Changing it](../render-graph/index.md#changing-it) lists where block tests go.
