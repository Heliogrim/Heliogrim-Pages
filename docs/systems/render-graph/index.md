# Render Graph

**Status**: <span class="hg-status accepted">implemented</span> (v2 on `master`)
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/commit/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60), `master`, 2026-12-26. Checked by reading the code; nothing was built or run. The whole page was compared with that commit, snippets and links included. Two things were not repeated: the [Performance](#performance) numbers are the measurement of 2026-11-29, and in the [Limits](#limits-and-known-issues) list the issues on the scheduler, the pipeline cache and the tests were checked by their state on GitHub only.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Graphics.RenderGraph` (vocabulary, block builder, compile, compiled graph; no device), `Engine.Graphics.RenderGraph.Device` (executor, frame state, persistent store, pass context), `Engine.Graphics.RenderGraph.Renderer` (`GraphRenderer`, `GraphFrameDriver`, `CachedPipelineSource`), `Engine.Graphics.Render.Passes` (blocks, shapes, scene view source, Reflow fragment), `Engine.Graphics.Render.Command` (recorded commands), `Engine.Driver.Vulkan` (translation, descriptor and upload arenas), `Engine.Graphics` (`VkTimeline`, `RetireQueue`, `BindlessSet`), `Engine.Accel.*` (interfaces, pipelines, cache).
**Related**: [GPU resources and frames in flight](gpu-resources.md) (readback, indirect draws, the bindless set, replacing resources), [render graph v2 design](../../topics/render-graph-gpu-driven/render-graph-v2-design.md) (rulings and reasons), [pipeline cache design](../../topics/accel-lang/pipeline-cache-design.md), [Accel compiler integration](../accel/compiler.md), [GPU test harness](../gpu-test-harness/index.md), [frame-safe resource access design](../../topics/engine-loop/frame-safety-design.md), [work packages](../../topics/render-graph-gpu-driven/work.md) (W14.0 to W14.3, W15.10, W15.11), issue [#94](https://github.com/Heliogrim/Heliogrim-Engine/issues/94).

## Overview

**Use it** for any GPU work that belongs to a frame of a render target: a new effect, a new pass inside an existing effect, a resource that several passes share, or a whole new renderer (a shape plus its blocks). You state what a pass reads and writes; the graph orders it, places the barriers, picks load and store operations and allocates the transients.

**Do not use it** for GPU work outside a frame (asset uploads): that work submits through its own queue path. Do not use it to test one shading function either: the [GPU test harness](../gpu-test-harness/index.md) draws a function without a graph. Async compute, demand-driven shapes, event-driven switches and host tasks are declared but not wired ([Limits](#limits-and-known-issues)), so do not build features that rely on them yet.

**Go to [GPU resources and frames in flight](gpu-resources.md)** to read an image or buffer back, draw with a GPU-written count, reach a texture by index, or replace a resource that a running frame may still read.

**v2 is the only render graph.** The legacy graph (`Engine.Graphics.RenderGraph.Legacy` with its node, visitor and `SymbolContext` types), the legacy sub-passes (`Engine.Graphics.Render.Subpass`), the legacy scene walker (`Engine.Graphics.Render.Graph.Scene`) and the legacy Reflow pass (`Engine.Reflow.Render`) were deleted on `master` in the commits up to [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/commit/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) ("drop the legacy render graph"). The [v2 design](../../topics/render-graph-gpu-driven/render-graph-v2-design.md), sections 2 and 12, still names the legacy bundles as they were before the deletion; for the code as it is, this page wins.

### Purpose

The render graph owns the frame. Engine developers declare a fixed **shape** (named slots) and **effect blocks** that fill it. The graph derives order, barriers, layouts and transient memory from what the passes declare, records the passes on scheduler tasks and submits them with one timeline value per frame. Two frames per target can be in flight.

A pass declares what it reads and writes, mostly by naming the entries of its shader's interface. It never writes a barrier, a layout transition or an allocation, and it does not know which pass ran before it.

What it does not do yet: async compute (queue hints are recorded only), demand-driven shapes (the feature set is fixed per renderer), event-driven switches (every switch takes branch 0), host tasks (declared, ignored at runtime), and parallel recording proven on a realistic worker count. See [Limits](#limits-and-known-issues).

### Where it sits

```hg-diagram
flowchart LR
    TICK["RenderTickStage"]
    RT["RenderTarget<br/>(Render)"]
    DRV["GraphFrameDriver<br/>(RenderGraph.Renderer)"]
    GR["GraphRenderer<br/>compile cache, frame"]
    CMP["GraphCompiler<br/>(RenderGraph)"]
    EX["Executor<br/>(RenderGraph.Device)"]
    SRC["SceneViewSource, UiInputs<br/>(Render.Passes)"]
    PC["CachedPipelineSource<br/>PipelineCache (Accel.Storage)"]
    CMD["RenderCommandBuffer<br/>(Render.Command)"]
    VK["VkRCmdTranslator, arenas<br/>(Driver.Vulkan)"]
    TICK --> RT --> DRV --> GR
    SRC -->|"imports, host data"| DRV
    GR -->|"declare, compile"| CMP
    GR -->|"frame"| EX
    PC -->|"pipelines"| EX
    EX -->|"record"| CMD --> VK
```

The render tick drives every `RenderTarget`. A target that has a graph driver hands its frame to `GraphFrameDriver`, which fills the imports (swapchain image, scene inputs) and calls `GraphRenderer::frame`. The renderer compiles when the graph key changed, resolves pipelines through the pipeline cache and runs the executor. Pass bodies record into a `RenderCommandBuffer`; the Vulkan translator turns the list into commands.

## Quick start

A block that writes `sceneColor` and contributes it to the `lighting` slot, compiled without a device. The `InterfaceSource` (`FakeInterfaces` in the test) stands in for the Accel compiler and hands back the interface of the `consume` effect. Trimmed from [`CompileFrontTest.cpp#L206`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Test/CompileFrontTest.cpp#L206):

```cpp
class ConsumerBlock final :
	public EffectBlock {
public:
	[[nodiscard]] StringView name() const noexcept override { return "consumer"; }

	void declare(ref<BlockBuilder> builder_) const override {
		builder_.provides(feature("sceneView"));
		const auto color = builder_.resource("sceneColor", makeImage(), Lifetime::eTransient, Unwritten::eClear);
		builder_.pass<NoBody>("produce").writes(color, Access::eStorageWrite);
		builder_.pass<NoBody>("consume").effect(makeEffect("consume"));
		builder_.slot(slot("lighting")).contributes(color);
	}
};

auto registry = BlockRegistry {};
ASSERT_TRUE(registry.add(make_uptr<ConsumerBlock>()).has_value());
const auto shape = Shape { "forward", { slot("lighting") } };
auto source = FakeInterfaces {};
source.interfaces["consume"].entries.push_back(entry("sceneColor", ir::BindClass::eTexture));
auto compiler = GraphCompiler {};

const auto result = compiler.compile(shape, registry, FeatureSet { feature("sceneView") }, Settings {}, source);

ASSERT_TRUE(result.has_value());
```

`consume` never names `sceneColor` in C++: its effect's interface does, and `bind` turns that entry into a read with an edge from `produce`. The result is either an immutable `CompiledGraph` or the list of `RG` diagnostics. In the engine you do not call `GraphCompiler` yourself: you put the block into a renderer spec ([recipe](#register-a-block-in-a-renderer)) and `GraphRenderer` compiles in the background.

## Concepts

```hg-diagram
flowchart LR
    SH["Shape<br/>ordered slots"]
    REG["BlockRegistry<br/>frozen before the first compile"]
    FS["FeatureSet + Settings"]
    KEY["keyOf: GraphKey"]
    CC["CompileCache"]
    GC["GraphCompiler<br/>(scheduler task)"]
    CG["CompiledGraph<br/>immutable"]
    FR["GraphRenderer::frame<br/>per target"]
    EX["Executor<br/>one task per pass"]
    SH --> KEY
    FS --> KEY
    KEY -->|"miss"| GC
    REG --> GC
    KEY -->|"hit"| CC
    GC --> CC --> CG --> FR --> EX
```

| Idea | What to hold on to |
|---|---|
| **Shape** | A named list of slots in stage order (`Shape { "editor", { slot("ui"), slot("present") } }`). Blocks place passes `in`, `before` or `after` a slot; slot order breaks ties in the pass order. |
| **Block** | A class derived from `EffectBlock` with `name()` and `declare(BlockBuilder)`. `declare` only describes: features it provides or requires, resources, passes, slot contributions. It never records. `BlockRegistry::add` runs `declare` once as a probe to learn the features, and every compile runs it again, so `declare` must be repeatable and free of side effects. |
| **Feature** | A `FeatureId` made with `feature("name")`. A renderer enables a `FeatureSet`; a block joins when it provides an enabled or required feature. Two providers of one feature are rejected by `add` (RG0007); a missing provider is RG0001. |
| **Declaration** | What the builders fill: resources, passes, accesses with write versions, contributions, diagnostics. Builder mistakes are recorded in `Declaration::diagnostics` and reported by the compile. |
| **Pass** | `pass<Body>(name)` or `pass(name, factory)`. The body is a `PassBody` with one `record(PassContext)`; the factory form passes declaration-time values (handles, inputs) into the body. Reads and writes come from the effect's interface, plus explicit `reads`/`writes` for what the shader does not name (attachments, copies, imports). |
| **Write versions** | Each `writes` returns a `Written` (a new version); a later `reads` binds the latest version declared so far. Several writers of one resource are ordered by version, so a block declared in a later slot sees the earlier blocks' writes. |
| **Compile** | `GraphCompiler::compile(shape, registry, features, settings, source)` runs expand, bind, validate, prune, order, optimise, lifetimes, barriers, switch ranges, and stops at the first step that reports an error. The key is `keyOf(shape, features, settings)`; it has no registry component, which is why the registry must be frozen first. |
| **Lifetimes** | `eTransient` (per frame, aliased, starts undefined and must be fully written or `Unwritten::eClear`), `ePersistent` (kept across frames, may be written by a pass that skips frames), `eHistory` (ring of two, `previous(handle)` reads last frame), `eImported` (owned outside the graph, supplied per frame in an `ImportMap` with a content identity). `eReadback` exists for the target that [`readback()`](gpu-resources.md#read-an-image-or-buffer-back-to-the-cpu) declares; do not use it yourself (RG0024). |
| **Unwritten policy** | What a resource holds if nothing wrote it this frame: `eError` (default, a read without a writer is RG0002), `eClear`, `eKeepLast` (persistent or history only), `eSkipReaders`. |
| **Run policy** | `runs(RunPolicy::eEveryFrame)` (default), `eOnceUntilInvalidated`, or `eOnChange` with an imported trigger. A pass that may skip frames must write only persistent resources. `eWhenReadbackSlotFree` belongs to the copy pass of a readback. |

**Threading.**

| Code | Runs on | Rule |
|---|---|---|
| `EffectBlock::declare` | a scheduler worker, inside the background compile task | Read shared state atomically (`SkyBlock` loads its sky shape through `std::atomic_ref`); never touch the device. |
| `InterfaceSource` | scheduler workers during compiles | Must outlive the renderer. |
| `GraphRenderer::frame` | a fiber, driven by the render tick; one call per target key at a time (an overlap throws `std::logic_error`) | Never compiles a graph or a pipeline itself; it starts a task and keeps rendering the old graph. |
| `GraphFrameDriver::release` | any thread | Only queues the key; the next frame of the driver frees the target. |
| `Executor::execute` | a fiber | Parks while the passes record; each pass records on its own scheduler task into its own command buffer. |
| `PassBody::record` | a scheduler worker, possibly in parallel with other passes | Touch only what `PassContext` gives you and the data captured at declaration. |
| `~GraphRenderer` | off the scheduler workers | It waits for in-flight compiles and an idle device and can starve the workers it waits on. The scheduler must still run, otherwise it panics. |

**Errors.** A failed compile returns diagnostics and the target keeps its previous graph. A body that throws, or a failed translation, ends the frame through the executor's failure path. A missing import, or one that does not match its declaration, throws from `frame` before anything is recorded.

```hg-diagram
stateDiagram-v2
    [*] --> NoGraph
    NoGraph --> Compiling: frame() with a new key
    Compiling --> Active: compile succeeded, swap at the start of a later frame
    Compiling --> NoGraph: compile failed (diagnostics logged)
    Active --> Recompiling: key changed (features, settings hash, shape)
    Recompiling --> Active: new graph ready, swap
    Recompiling --> Active: compile failed, old graph keeps rendering
```

While a target has no graph, `FrameResult::rendered` is `false` and nothing is recorded.

## Recipes

### Add a block that writes a shared scene target

`DepthBlock` is the smallest real block: it shares `sceneDepth` with the other scene blocks and clears it inside the `depth` slot. The body opens an empty rendering scope; the load and clear come from the graph. From [`DepthBlock.cpp#L17`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Depth/DepthBlock.cpp#L17):

```cpp
class DepthClearBody final :
	public PassBody {
public:
	explicit DepthClearBody(const ResourceHandle depth_) :
		depth(depth_) {}

public:
	ResourceHandle depth;

public:
	void record(ref<PassContext> context_) override {
		auto info = engine::render::cmd::RenderingInfo {};
		info.depth = context_.attachment(whole(depth), vk::ImageLayout::eDepthAttachmentOptimal);
		const auto extent = context_.extent(depth);
		info.area = vk::Rect2D { { 0L, 0L }, { extent.x, extent.y } };

		context_.beginRendering(std::move(info));
		context_.commands().endRendering();
	}
};

void DepthBlock::declare(ref<BlockBuilder> builder_) const {
	builder_.provides(feature("sceneDepth"));

	const auto targets = declareSceneTargets(builder_, _colorFormat);

	builder_.pass("depth", [depth = targets.depth] { return makeBody<DepthClearBody>(depth); })
		.kind(PassKind::eGraphics)
		.writes(targets.depth, Access::eDepthWrite)
		.pass()
		.in(slot("depth"));
}
```

- `writes` returns the new version, not the builder; `.pass()` continues the chain.
- `context_.attachment(view, layout)` returns the attachment with the load, store and clear the compiler derived. `context_.beginRendering` checks the info against the declaration (view mask, colour attachment count).
- **Pitfall:** get `sceneColor` and `sceneDepth` only through `declareSceneTargets` ([`SceneInputs.hpp#L51`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Shape/SceneInputs.hpp#L51)). A second declaration of the same name with another description is RG0004, one with another lifetime, `Unwritten` policy, resting state or clear is RG0021.

### Read an imported texture through an effect

`SkyBlock` imports the sky cube, reads it and the depth, writes `sceneColor`, and provides the binding ids its shader names that the graph cannot fill. From [`SkyBlock.cpp#L62`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Sky/SkyBlock.cpp#L62):

```cpp
const auto sky = importSkyEnvironment(builder_, shape);

auto pass = builder_.pass(
	"sky",
	[color = targets.color, depth = targets.depth, inputs = _inputs] { return makeBody<SkyPass>(color, depth, inputs); }
);
pass.kind(PassKind::eGraphics).effect(_effect);
pass.reads(sky, Access::eSampled);
pass.reads(targets.depth, Access::eDepthRead);
pass.bind("mat-static-0", sky).provides("view").provides("mat-static-0-sampler");
pass.raster(accel::RasterState { .depthCompareOp = accel::DepthCompareOp::eLessEqual });
pass.writes(targets.color, Access::eColorWrite);
pass.before(slot("lighting"));
```

- `.bind("mat-static-0", sky)` renames: the shader entry `mat-static-0` is filled from the resource `sky`. Without it, entries match resources by the same name.
- `.provides(id)` lists the ids the body binds itself (a view matrix, a sampler). The executor binds everything else before the body runs.
- **Pitfall:** a provided id the effect's interface does not have is RG0016; an entry neither matched nor provided fails at draw with the symbol name. An import's description is fixed at compile and partly checked against the real resource each frame ([what is checked](#execute)); a skybox with a new shape must change the settings hash (`SkyBlock` returns without a pass while no sky exists, and a sky arriving changes the hash).

### Declare and read a transient texture

A transient lives inside one frame. Its first use must initialise it fully, so either a pass writes all of it first, or it is declared `Unwritten::eClear`. From [`CompileFrontTest.cpp#L410`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Test/CompileFrontTest.cpp#L410):

```cpp
TEST(CompileFront, ReadWithoutWriterIsRG0002) {
	auto decl = Declaration {};
	auto builder = BlockBuilder { decl };
	const auto ao = builder.resource("ao", makeImage(), Lifetime::eTransient);
	builder.pass<NoBody>("blur").reads(ao, Access::eSampled);

	const auto diags = validate(graphOf(decl));
	ASSERT_TRUE(hasCode(diags, "read-without-writer"));
	EXPECT_NE(diags[0].message().find("blur"), String::npos);
}

TEST(CompileFront, UnwrittenClearCountsAsWriter) {
	auto decl = Declaration {};
	auto builder = BlockBuilder { decl };
	const auto ao = builder.resource("ao", makeImage(), Lifetime::eTransient, Unwritten::eClear);
	builder.pass<NoBody>("blur").reads(ao, Access::eSampled);

	EXPECT_TRUE(validate(graphOf(decl)).empty());
}
```

The image description is an `ImageDesc`; `ExtentRule::Mode::eTargetRelative` with `scale = 1` follows the target, so a resize needs no recompile ([`CompileFrontTest.cpp#L20`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Test/CompileFrontTest.cpp#L20)).

- **Pitfall 1:** a pass whose outputs reach no slot contribution, export or import is pruned ([`UnreachedPassIsPruned`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Test/CompileFrontTest.cpp#L430)). Contribute the final result to a slot with `builder_.slot(slot("lighting")).contributes(handle)`, or have a pass read it.
- **Pitfall 2:** a transient cannot be the output of a pass that skips frames (`runs` other than `eEveryFrame`); see the next recipe.
- **Pitfall 3:** a transient written in parts over several passes (an atlas, tiles) still needs a full clear first (RG0006).

### Run a pass once, or only when an input changes

For results that survive frames (a BRDF LUT, a prefiltered environment), declare the output `ePersistent` and set a run policy. From [`DeclareTest.cpp#L258`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Test/DeclareTest.cpp#L258):

```cpp
const auto transient = builder.resource("t", makeImage(), Lifetime::eTransient);
const auto lut = builder.resource("lut", makeImage(), Lifetime::ePersistent);

builder.pass<NoBody>("bad").writes(transient, Access::eColorWrite).pass().runs(RunPolicy::eOnceUntilInvalidated);
EXPECT_EQ(decl.diagnostics.size(), 1uLL);

builder.pass<NoBody>("good").runs(RunPolicy::eOnceUntilInvalidated).writes(lut, Access::eColorWrite);
EXPECT_EQ(decl.diagnostics.size(), 1uLL);
```

- `eOnChange` needs a trigger: `runs(RunPolicy::eOnChange, importedHandle)`. A missing trigger, or one that is not imported, is RG0015 ([`DeclareTest.cpp#L241`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Test/DeclareTest.cpp#L241)).
- In the body, `context_.valid(handle)` tells whether a persistent resource was written since it was allocated.
- **Pitfall:** a skipped pass keeps its barriers (#316), so skipping saves recording and GPU work, not synchronisation.

### Repeat a pass with ping-pong resources

`repeat(n, ...)` unrolls at declaration: iteration `i` suffixes its names with `#i`, and `pingPong` alternates two handles so iteration `i` writes what `i + 1` reads. From [`DeclareTest.cpp#L98`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Test/DeclareTest.cpp#L98):

```cpp
builder.repeat(
	3,
	[](ref<GroupBuilder> group_, u32) {
		const auto depth = group_.pingPong("peel::depth", makeImage());
		group_.pass<NoBody>("peel").reads(depth.read, Access::eSampled).writes(depth.write, Access::eDepthWrite);
	}
);
```

- **Pitfall:** the count is fixed per compile. Changing it is a settings change and recompiles; a data-dependent count needs a fixed upper bound.

### Register a block in a renderer

A renderer is a `GraphRendererSpec`: a name, a shape, a callback that adds the blocks, the enabled features, an inputs function that fills imports and host data each frame, and callbacks for release, a failed frame and a rendered frame. The editor UI renderer, from [`EditorShape.cpp#L17`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Shape/EditorShape.cpp#L17) (trimmed):

```cpp
return GraphRendererSpec {
	.name = name_,
	.shape = makeEditorShape(),
	.blocks = [effect = makeUiEffect(reader_), inputs](ref<BlockRegistry> registry_) {
		if (not registry_.add(make_uptr<ReflowFragment>(effect, inputs.get())).has_value()) {
			throw std::logic_error("The editor registry rejected the reflow fragment.");
		}
	},
	.features = { feature("editorUi") },
	// the driver keeps the inputs function, so it owns the inputs the fragment points at
	.inputs = [inputs, capture](ref<FrameRequest> request_, ref<ImportMap>, ref<Settings>, ref<FrameSync> sync_) {
		/* fills `inputs` from the request's scene view */
	},
	.release = [capture](const RenderTargetKey targetKey_) { capture->release(targetKey_); }
};
```

`makeGraphRenderers(device, scheduler, specs)` turns specs into frame drivers that share one pipeline cache; `Editor.Boot` calls it in [`RenderInit.cpp#L34`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Boot/Boot/RenderInit.cpp#L34).

- A block joins only if one of its features is in `features` (or required by a block that joined). Forgetting the feature leaves the block out without a diagnostic.
- **Pitfall:** the registry freezes after the `blocks` callback and the graph key has no registry component, so a block added later is never compiled in. Data a block reads during `declare` that can change at runtime must feed the settings hash, or the cached graph is reused.
- If the inputs function takes something out of a queue (changed ranges of a pool, for example), give it back in `failed` and drop it in `rendered`. `makeSceneViewRendererSpec` does this for the instance and light uploads.

## Reference

Headers at `8b499b96d`. Namespace `hg::engine::render::graph` unless noted.

| Type or function | What it does | Header |
|---|---|---|
| `EffectBlock` | Base of a block: `name()`, `declare(ref<BlockBuilder>)` | [`Declare/EffectBlock.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Declare/EffectBlock.hpp#L13) |
| `BlockBuilder` | `provides`, `requires_`, `import(name, desc, resting)`, `previous(handle)`, `hostTask`, `slot(id).contributes(handle)`, `presentsTarget()` | [`Declare/BlockBuilder.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Declare/BlockBuilder.hpp#L34) |
| `GroupBuilder` | `resource(name, desc, lifetime, unwritten = eError, resting = None)`, `pingPong`, `pass<Body>(name)`, `pass(name, factory)`, `repeat`, `switch_`, `diverge`, `readback(view or handle)`, `hasPass(name)` | [`Declare/GroupBuilder.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Declare/GroupBuilder.hpp#L25) |
| `PassBuilder` | `kind`, `effect`, `reads(view or handle or version, access)`, `writes(..., access)` returning `Written`, `bind(id, view)`, `provides(id)`, `runs(policy, trigger)`, `queueHint`, `views(mask or ViewRange)`, `raster`, `in`, `before`, `after` | [`Declare/PassBuilder.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Declare/PassBuilder.hpp#L26) |
| `BlockRegistry` | `add(uptr<EffectBlock>)` (probes `declare`, rejects a second provider), `provider`, `blocks` | [`Declare/BlockRegistry.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Declare/BlockRegistry.hpp#L15) |
| `Shape` | Name and ordered slots | [`Declare/Shape.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Declare/Shape.hpp#L13) |
| `Lifetime`, `RunPolicy`, `Unwritten`, `Access` | Resource lifetime, pass run policy, unwritten policy, access flags | [`Vocabulary/Lifetime.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Vocabulary/Lifetime.hpp#L8), [`GraphPolicy.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Vocabulary/GraphPolicy.hpp#L8), [`Unwritten.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Vocabulary/Unwritten.hpp#L10), [`Access.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Vocabulary/Access.hpp#L8) |
| `ResourceDesc`, `ImageDesc`, `BufferDesc`, `ResourceView`, `whole(handle)`, `RestingState` | Descriptions and subresource views | [`Vocabulary/ResourceDesc.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Vocabulary/ResourceDesc.hpp#L41) |
| `GraphCompiler::compile`, `keyOf`, `Settings` | Compile a shape and registry for a feature set; the graph key | [`GraphCompiler.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/GraphCompiler.hpp#L15) |
| `CompiledGraph`, `CompileCache` | The immutable result; key to graph map | [`CompiledGraph.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/CompiledGraph.hpp#L48), [`CompileCache.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/CompileCache.hpp#L14) |
| `SwitchState` | Branch per named switch for one frame | [`SwitchState.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/SwitchState.hpp#L9) |
| `PassBody` | `record(ref<PassContext>)` | [`PassBody.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Device/PassBody.hpp#L7) |
| `PassContext` | `valid`, `commands`, `pipeline`, `pipelineFor(viewMask)`, `pipelineFor(effect)`, `beginRendering`, `attachment`, `extent`, `buffer(handle)` (device buffer and size, for indirect commands), `frame` | [`PassContext.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Device/PassContext.hpp#L14) |
| `Executor`, `FrameState`, `PersistentStore` | Recording and submission; per-target transients; persistent and history resources | [`Executor.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Device/Executor.hpp#L26), [`FrameState.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Device/FrameState.hpp#L19), [`PersistentStore.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Device/PersistentStore.hpp#L49) |
| `GraphRenderer` | `frame(target, features, settings, frame, switches, imports, sync)` returning `FrameResult`, `release`, `prewarm`, `ready`, `counters`, `vkTimeline` | [`GraphRenderer.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Renderer/GraphRenderer.hpp#L81) |
| `FrameTarget`, `ImportedResource`, `ImportMap`, `FrameResult`, `GraphCounters` | Per-frame inputs and outputs of `frame`. `FrameResult` is `rendered`, `key`, `value` (timeline), `extent`, `skipped`, `readbacks` | [`GraphRenderer.hpp#L18`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Renderer/GraphRenderer.hpp#L18) |
| `GraphRendererSpec`, `GraphFrameDriver`, `makeGraphRenderers`, `defaultGraphRendererSpecs` | Renderer description, the per-target driver, the factory | [`GraphFrameDriver.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Renderer/GraphFrameDriver.hpp#L19) |
| `RenderTargetKey`, `generate_render_target_key` (`hg::engine::render`) | The typed name of a target; never reused | [`RenderTargetKey.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render/RenderTargetKey.hpp) |
| `CachedPipelineSource` | Pipelines from the pipeline cache | [`CachedPipelineSource.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Renderer/CachedPipelineSource.hpp#L17) |
| `declareSceneTargets`, `importSceneInstances`, `declareSceneLightUpload`, `SceneInputs` | The shared scene images and per-frame scene data | [`Shape/SceneInputs.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Shape/SceneInputs.hpp#L21) |
| `makeEditorRendererSpec`, `makeSceneViewRendererSpec` | The two engine renderers | [`Shape/EditorShape.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Shape/EditorShape.hpp#L17), [`Shape/SceneView.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Shape/SceneView.hpp#L94) |
| `cmd::RenderCommandBuffer` (`hg::engine::render`) | What a body records into | [`RenderCommandBuffer.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Command/RenderCommandBuffer.hpp#L17) |

`GraphPolicy` has `blockReleaseDelayFrames` and `transientReleaseDelayFrames`, both 240 by default ([`GraphPolicy.hpp#L15`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Vocabulary/GraphPolicy.hpp#L15)). Other configuration: see [Configuration](#configuration).

## Performance

Measured once, on 2026-11-29, on the W14.2 branch before the merge, before two frames in flight, and not re-measured since: RelWithDebInfo, validation off, AMD Radeon RX 9070 XT, AMD driver 26.11.2, median of 3 process runs, from the `DISABLED_` benches in [`GraphBenchTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/GraphBenchTest.cpp). Full table and context: [design, section 9.4](../../topics/render-graph-gpu-driven/render-graph-v2-design.md#94-as-built-measured-2026-11-29).

| Measure | Result |
|---|---|
| `keyOf` | 0.1 to 0.2 µs |
| `renderer.frame`, unchanged key, 64x64 | 162 to 168 µs (p95 201 to 242 µs) |
| `renderer.frame`, key changing every frame | 302 to 315 µs, about +140 µs per compile started |
| Recording, 16 passes of 200 µs on 2 workers | 4.9 to 5.1 ms against a 3.2 ms serial sum (one worker used, #301) |
| Alias plan, scene shape | 0% saved (the shadow array and `sceneDepth` overlap) |
| Alias plan, synthetic 8-pass chain at 1024² RGBA8 | 8.4 MB instead of 33.6 MB |

What follows from it:

- A frame whose key does not change costs one key comparison; keep the key stable. Anything folded into `Settings::hash` that changes per frame starts a compile every frame.
- Parallel recording does not pay off yet: with the fan-out lane inheritance of #301 only one worker records.
- `bindData` copies into the command arena and is capped at 4 KiB per call (`assertrt`); put larger data into graph buffers.
- `GraphCounters` (`compiles`, `pipelineCreations`, `allocations`, `framesWithSkip`, `hitchFrames`, `hitchMicros`, `ringAllocations`, `compileFailures`) are cumulative. In a steady state `compiles`, `pipelineCreations`, `allocations` and `ringAllocations` do not rise.
- Steady frames of the scene and the UI make no watched CPU allocation. `AllocGate.*` checks this, but only in a build with `HELIOGRIM_ALLOC_GATE=ON`. Lambda commands and clear values are exempt (#432).
- Take numbers only on optimised builds with validation off; the GPU test fixture opts out of validation for benches through `validated()`.

## How it works

### Declare

A shape is a list of slots, for example the scene shape `depth, lighting, post, present` and the editor shape `ui, present`. A block is a C++ class derived from `EffectBlock`. Its `declare(BlockBuilder)` registers features it provides or requires, resources, passes and slot contributions. Nothing records commands in `declare`.

- **Resources.** `resource(name, desc, lifetime, unwritten, resting)` and `import(name, desc, resting)`; the import's content identity is not declared but supplied with the resource each frame (`ImportedResource::identity` in the `ImportMap`). Lifetimes: imported, transient, persistent, history. Images and buffers carry full descriptions; an import's description is fixed at compile.
- **Passes.** `pass<Body>(name)` or `pass(name, factory)` with `.effect(...)`, `.reads(view, access)`, `.writes(view, access)`, `.bind(id, handle)` to rename, `.provides(id)` for ids the body fills, `.in(slot)`, `.before(slot)`, `.after(slot)`, `.runs(policy, trigger)` (see [Concepts](#concepts)), `.views(mask)` or `.views(ViewRange{maxViews})` for multiview, `.raster(state)`, `.queueHint(...)`.
- **Same name, one resource.** A second declaration of a name returns the existing handle if the descriptions match. Lifetime, `Unwritten` policy, resting state and clear presence must agree (RG0021). Blocks are declared in shape slot order, so the write versions of `sceneColor` run depth, sky, material, end. A use placed against that order is RG0022.
- **Control flow.** `repeat(n, ...)` unrolls at compile; `switch` picks exactly one branch per frame; `diverge` runs all branches in an unordered zone.
- **Registry.** `BlockRegistry` holds the blocks of one renderer. The feature set decides which blocks join.

Scene blocks as built: `DepthBlock` (in `depth`), `SkyBlock` (before `lighting`), `DirectionalShadowBlock` (before `lighting`), `BrdfIblBlock` (LUT, prefilter, irradiance; persistent), `ForwardMaterialBlock` (in `lighting`), `EndBlock` (present). The editor shape holds `ReflowFragment`, which draws the UI. The first block that imports `sceneInstances` or `sceneLights` also declares the transfer pass that uploads the changed ranges, so the upload comes before every reader.

### Compile

`GraphCompiler` turns a `Declaration` and a feature set into an immutable `CompiledGraph`. A failed compile keeps the previous graph. Steps, in `Compile/`:

1. **Expand** the shape and the enabled blocks in slot order (`Expand.cpp`).
2. **Bind** each pass: read the effect's `InterfaceDesc`, match entries to resources by id, record the resolved binds on the pass, run the Accel contract check (`Bind.cpp`). Entries with a `bindless.*` id are not graph resources; the pass must read an image set for them (RG0026, [recipe](gpu-resources.md#reach-a-texture-through-the-bindless-set)).
3. **Validate** (`Validate.cpp`): reads have writers, no unordered writers, descriptions fit, first use of a transient fully initialises it.
4. **Prune** passes whose outputs reach no slot sink, export or import.
5. **Order** by resource edges, ties by slot rank, then declaration order (`Order.cpp`).
6. **Optimise** (`Optimise.cpp`): reorder inside the dependency freedom to cut barriers and attachment switches; never returns a costlier order than its input.
7. **Lifetimes**, **switch ranges** and joins, **zones**, **load/store** derivation, **barriers** (synchronization2, one `vkCmdPipelineBarrier2` per barrier set).

The alias plan is not part of the compile. `FrameState` builds it per target extent, so a resize needs no recompile. Diagnostics are `RG0001` to `RG0026`, listed in [`Declaration.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Declare/Declaration.hpp#L21) and up to the state of the design in the [design](../../topics/render-graph-gpu-driven/render-graph-v2-design.md#11-diagnostics). The newest are RG0023 to RG0025 (readback) and RG0026 (bindless id without a set read).

`CompileCache` maps a `GraphKey` (shape, sorted feature set, settings hash) to a compiled graph. A frame compares one key (0.1 to 0.2 µs). The key compares hashes only and the cache never evicts (#307).

### Execute

`GraphRenderer::frame` (per target):

1. Compare the graph key. A changed key starts a background compile; the old graph keeps rendering until the new one is ready.
2. Resolve pipelines once per frame through `PipelineSource`. A pass whose pipeline is not ready is skipped, never compiled on the render tick.
3. Resolve imports: each imported resource gets its device resource and a content identity. The renderer throws if an import is missing. It checks format, layers, mips and the cube flag of an image, but only if the import brings a `ViewCache`. A buffer must supply its size, and a buffer with a fixed declared size must be at least that large. **Extent and usage of an image are not checked.**
4. `Executor::execute` runs on a fiber. Every active pass is recorded as its own scheduler task into its own primary command buffer, from pools kept per (slot, worker). Before-barriers and the pre-filled binds are emitted first, then the body.
5. Submission is in compiled order on the graphics queue with `vkQueueSubmit2`, under the queue's `submitMutex()`. The frame signals one timeline value. If fresh images need their first layout, a small prologue submit goes first with its own value. There is no CPU fence wait per pass.
6. Before a frame records, it `retire`s its own slot: it waits for the timeline value of the slot's last frame, then resets the command pools, the descriptor and upload arenas and the slot's CPU arena (`RenderAllocator`). With two slots, a frame waits for the frame before the previous one, not for the previous one.

`SwitchState` selects the branch of each named switch. An unknown name is ignored; a branch index out of range falls back to branch 0 with a debug assert. A skipped pass (run policy, switch, missing pipeline) keeps its barriers (#316). The first three `GraphCounters` back the tests that a switch toggle causes no compile, no pipeline creation and no allocation.

**Timeline.** `VkTimeline` completes `Waitable`s for frame-slot reuse. A wait first reads the semaphore counter and returns at once if the value is reached. Only otherwise the fiber parks on the value's `Signal`, which one completer thread sets. The model is `VkTimeline.tla` beside the source. The graphics `CommandQueue` owns the timeline and its one completer thread; all renderers of the device share it.

**Resources.**

| Lifetime | Owner | Scope |
|---|---|---|
| Imported | outside the graph | bound per frame; the graph adds barriers, never allocates |
| Transient | `FrameState`, aliased by lifetime | per target, per frame slot |
| Readback target | `ReadbackRing` | per target key, three buffers shared by both slots |
| Persistent | `PersistentStore` | per device, per target, or per trigger identity (`eOnChange` outputs; unused entries are freed after a delay) |
| History | `PersistentStore` | per target, ring of two |

The store guards its entries with its own lock. A replaced entry is not freed at once: it goes through the [retire queue](gpu-resources.md#the-retire-queue), so frames of the other slot can finish. The block then returns to the `ResourcePool`, which takes releases from any thread. Cached results age per frame across all targets, so with two windows they are evicted early (#303).

### Host readback

`readback(resource)` on a builder adds a copy pass into a host buffer and a host barrier at the end of the frame. `FrameResult::readbacks` lists what was copied, with the timeline value to wait for. The recipe, the ring and its rules are on [GPU resources](gpu-resources.md#read-an-image-or-buffer-back-to-the-cpu).

### Binding model

A pass body records only through `cmd::RenderCommandBuffer`, with graph handles and no Vulkan handles. `PassContext` offers `valid(handle)`, `commands()`, `pipeline()`, `frame()`, `buffer(handle)`, `attachment(view, layout)` with the derived load, store and clear, `extent(handle)`, a checked `beginRendering(info)`, and record-time pipeline requests: `pipelineFor(viewMask)` for `views(ViewRange)` and `pipelineFor(effect)` for bodies that draw with several effects.

- **Pre-fill.** `bind()` keeps what it resolves. The executor emits one `bindImage` or `bindBuffer` per resolved read or write after the before-barriers. The body binds only what it provides (`.provides(id)`), such as a view matrix, a sampler or a material view. A misspelt provided id is a compile diagnostic (RG0016).
- **Commands.** Binds: `bindImage(id, view)`, `bindBuffer`, `bindSampler(id, SamplerDesc)`, `bindData(id, bytes)` (uniform or storage buffer, whichever the shader declares; at most 4 KiB), `pushConstants`, `bindPipeline`, `bindMaterialImage` and `bindMaterialImages` (external views, one or a whole array, `eTexture` entries only, until W16.1). Transfers: `copy` (image to buffer), `copyBuffer`, `uploadBuffer`, `fillBuffer`, `blit`. Draws: `drawDispatch`, `drawIndirect`, `drawIndexedIndirect`, `drawIndexedIndirectCount`, `dispatch`, `dispatchIndirect`. Also `scissor`, `beginRendering` with a `viewMask`, `resetTimestamps`, `writeTimestamp`.
- **Translation.** The command set is closed (`CommandSet` in `RenderCommand.hpp`); each command carries a `kind` tag and the translator dispatches by a switch inside its own translation unit. There is one virtual `record` call per pass. A translation failure is an exception on the executor's failure path, not a terminate.
- **Descriptors.** `VkDescriptorArena` (per slot and worker, no update-after-bind flag, reset on `retire`) allocates sets. `VkUploadArena` (per slot and worker) backs `bindData` and `uploadBuffer`. `VkDescriptorWriter` writes raw handles. Sets are committed at draw or dispatch only when the bindings are dirty. A missing binding throws with the symbol name. Set 0 of a pipeline with bindless ids is the device's [bindless set](gpu-resources.md#the-bindless-set) instead of an arena set.
- **Samplers.** `graphics::Device` owns a sampler cache keyed by `SamplerDesc`. Bodies pass descriptions, never create samplers.
- **Views.** `VkGraphResolver` (implemented by the executor over `FrameState`) maps a `ResourceView` to a Vulkan view. A 6-layer view of one cube mip is an `e2DArray` view; a sampled cube view of a mip subset is not available (`shortcut:`).

`lambda` stays in the command set for the older translator path. v2 bodies must not use it (review rule).

### Pipelines

`CachedPipelineSource` adapts `PipelineCache` (`Engine.Accel.Storage`) to the graph: one pipeline per (effect, specialisation, rendering spec). The rendering spec (attachment formats, view mask, samples) comes from the pass declaration. Missing pipelines compile in the background and the pass is skipped until ready. The cache is per user (`%LOCALAPPDATA%`), saved when the frame driver is torn down. Details and operation: [pipeline cache design, section 13](../../topics/accel-lang/pipeline-cache-design.md#13-as-built-w132-2026-11-30).

Operating notes:

- The first run after a toolchain or format version bump recompiles everything once.
- Entries unused for N runs or D days are dropped on save; there is no size cap (T1a).
- A crash loses the session's new pipelines because the save point is teardown only (#308).
- The shader assets live in the assets repo.

### Render commands

`RenderCommandBuffer` is the owner's backend-agnostic recording layer. Commands name graph handles, so a recorded list stays valid across alias, remap and replace. The Vulkan side is `VkRCmdTranslator` in `Engine.Driver.Vulkan`. The older translator path (`VkScopedResourceTable`, `NativeBatch`, `VkBindingWriter`) stays; the GPU tests still record through it. Its virtuals are still `noexcept`, so a failure there terminates (#311). Recorded commands live on a bump arena (`RecordingBump`) of the frame slot.

This path is not the legacy render graph, which is gone: commit `f4ed2f8db` moved the descriptor writer the legacy runtime nodes used into `Engine.Driver.Vulkan` as `VkBindingWriter` and deleted the rest. The GPU function tier draws through `VkRCmdTranslator` and `VkNativeBatch` on its render-pass path, and through `recordWithView` (the v2 translation) on its dynamic-rendering path.

### Shapes and renderers

| Name | Factory | Shape | Used by |
|---|---|---|---|
| `Editor-Renderer` | `makeEditorRendererSpec` | editor: `ui`, `present` | the editor main window (UI through `ReflowFragment`) |
| `Editor-Viewport-Renderer` | `makeSceneViewRendererSpec` | scene: `depth`, `lighting`, `post`, `present` | the editor scene viewport |

`Editor.Boot` registers the v2 renderers through `makeGraphRenderers` in `RenderInit.cpp`, above `Engine.Graphics.Core`, because `Core` cannot link the renderer bundle without a module cycle through `Engine.Accel.Pipeline`. A non-editor runtime boot must call it too (none exists yet). `Scene-Renderer` is defined only by `defaultGraphRendererSpecs` (a spec without blocks, beside an empty `Editor-Viewport-Renderer`), and only the GPU tests call it.

The scene source is `SceneViewSource`, which fills the imports and host data from the render scene each frame. The sun's cascades (`SceneInputs::sunShadow`) and the light count (`lightInfo`) are computed per frame and bound with `bindData`, so a frame in flight keeps its own values. It reads textures, meshes and materials with `peek()`, which returns what the last extract published. All targets share one source state (#318). A scene view without a render scene system or pool supplies no `sceneInstances` or `sceneLights`, so the frame throws (#319).

### Frame sync with the swapchain

The graph does not see the swapchain. `GraphFrameDriver::frame` adds the target's binary semaphores to the frame's submit (wait on image acquired, signal render finished). A renderer that samples another renderer's image waits on that viewport's image semaphore. Order between renderers is carried by these semaphores, not checked at compile. When a swapchain is recreated, the views of the old images go through the retire queue. `UiInputs` appends the semaphores on every fill (#340) and rounds UI scissors outward to whole pixels. Linear RGBA16F colour is blitted to the swapchain without tone mapping (#341).

## Configuration

There is none beyond code. The renderer name is chosen by whoever creates the target: `Viewport::setViewportTarget("Editor-Viewport-Renderer", ...)` in the scene panel, `WindowManager::requestWindow(..., "Editor-Renderer", ...)` in `EditorInit`. The feature set is fixed per renderer spec (`features`). Switch branches come from the `SwitchState` the frame driver passes (empty today).

## Debugging

| Symptom | Where to look |
|---|---|
| Compile fails, previous graph keeps rendering | the `RG` diagnostics are logged with both locations; codes in the design |
| A pass draws nothing | pipeline not ready (skipped), the pass pruned (no sink reaches it), or it sits behind a switch branch other than 0 |
| `VK_ERROR_DEVICE_LOST` in a pass | a missing binding now throws with the symbol name; run with validation and synchronization validation |
| Throw `Render graph import '<name>' does not match its declared <field>.` | the owner of the import changed its shape without a recompile; bump the settings hash |
| `frame` waits at its start | expected when the GPU is more than one frame behind: the slot's last frame must finish first |
| `std::logic_error` from `frame` or `release` | two `frame` calls ran at once for one target key, or `release` and `frame` overlapped |
| Nothing renders for a new target, no error | `FrameResult::rendered` is `false` until the first compile for the key finishes; with a failed compile it stays `false` |
| A block's passes are missing from the graph | its feature is not in the spec's `features` and no joined block requires it; or the block was added after the registry froze |
| Every frame costs a compile (`GraphCounters::compiles` rises each frame) | something folded into `Settings::hash` changes per frame |
| `framesWithSkip` keeps rising | a pass's pipeline is not ready; the pipeline cache compiles it in the background, check the log for an effect compile error |
| `RG0016` on a pass | `.provides(id)` names an id the effect interface does not have (often a typo) |
| `RG0026` on a pass | a shader names a `bindless.*` id but the pass reads no image set; see [GPU resources](gpu-resources.md#reach-a-texture-through-the-bindless-set) |
| `RG0021` or `RG0004` between two blocks | two blocks declare one name differently; use the shared declaration (`declareSceneTargets`) |

How to look:

- **Diagnostics without a device.** Reproduce a declaration problem in `Engine.Graphics.RenderGraph.Test`: build a `Declaration` with a `BlockBuilder` and call `validate`, `prune` or `GraphCompiler::compile` as `CompileFrontTest.cpp` does. Builder mistakes are already in `Declaration::diagnostics` before any compile step runs.
- **Counters.** `GraphRenderer::counters()` and `FrameResult::skipped` tell whether a frame compiled, created pipelines, allocated or skipped passes.
- **Synchronisation.** The GPU fixture enables synchronization validation (with the shader-access heuristic); a missing or wrong barrier shows as a `SYNC-HAZARD-*` message and fails the test ([GPU test harness](../gpu-test-harness/index.md#debugging)).
- **Captures.** RenderDoc or the vendor tools see one primary command buffer per pass, submitted in compiled order with one timeline value per frame.

Tests: `Heliogrim-Engine.Graphics.RenderGraph.Test` (compile, no device), `Heliogrim-Engine.Graphics.Gpu.Test` (executor, renderer, IBL, scene and editor shapes, with validation and synchronization validation), the Accel suites. Measurements are in the [design, section 9.4](../../topics/render-graph-gpu-driven/render-graph-v2-design.md#94-as-built-measured-2026-11-29); take them on optimised builds only.

## Limits and known issues

Open issues, grouped. Delivery against #94: parallel recording was not shown, the image match against the hand-wired path was replaced by per-block checks, and demand-driven shapes and event-driven switches are built but not wired.

- **Linking.** `Editor.Main` links the four graph libraries (#342).
- **Not wired.** `Demand` and pre-warm (#305), host tasks and `Unwritten` actions (#304), switches that always take branch 0 (#304), queue hints (recorded only).
- **Frame and device.** The completer stops on any `SystemError` (#322); `VkTimeline` needs a memory-order review (#312) and reads the counter under its spin lock (#325); a frame that throws after submit re-submits binary semaphores (#328); `CommandPools::reset` waits without a deadline (#334); a throwing compile is retried every frame (#336); the submit result of the `NativeBatch` path is only asserted (#337). `~GraphRenderer` now takes the graphics queue's submit lock before it waits idle, but no other queue's lock (#321).
- **Compile.** `GraphKey` compares hashes and has no generation, retry or eviction (#307); RG12 runs before prune (#329); resolve access, buffer granularity, GENERAL cross-check and switch walks are shortcuts (#330); transient first use waits on `ALL_COMMANDS` instead of the previous occupant (#326); skipped passes keep barriers (#316); `Demand::observe` rebuilds a set per frame (#331).
- **Scheduler.** Fan-out tasks inherit `eInteractive` and the reserve floor leaves one worker (#301); parallel recording on a realistic worker count is unproven (#302).
- **Targets and scene.** Cached results age across all targets (#303); `SceneViewSource` state is shared (#318); a scene view without a pool makes the frame throw (#319); every draw uses the textures of the first material, and external images bind to `eTexture` entries only (#314); blit copies one layer (#335); lambda commands and clear values still allocate (#432).
- **Resource sets.** Only imported, read-only sets work, and only the bindless set is bound (by the translator). The executor has no bind command for other sets or acceleration structures.
- **GPU resources.** Issues on pools, bindless, readback and device checks are listed on [GPU resources](gpu-resources.md#limits-and-known-issues).
- **Pipeline cache.** Save on level unload (#308); dead SPIR-V kept, serialise under a spin lock, per-hop copy (#332); `bad_alloc` leaks modules and an unsupported sample count becomes 1x (#333); SPIR-V layout check (#288); sleep-based negatives (#291); teardown and seed hardening (#292).
- **Tests.** Deferred graph tests (shadow pruning, UI semaphore wait, hardening) are #309.
- **Documentation.** #317 asks for a block guide, the binding model, pipeline cache operation and a bench how-to. This page has the first three; the bench how-to is missing.

## Changing it

### Add a block

1. Create `MyBlock.{hpp,cpp}` and a pass body in `Engine.Graphics.Render.Passes` (a new file needs a CMake reconfigure). Derive from `EffectBlock`.
2. In `declare`, add the resources, then the pass: `.effect(...)`, reads and writes, `.in(slot)` or `.before(slot)`. Use the shared names (`sceneColor`, `sceneDepth`) from `SceneInputs`; do not redeclare them with another description.
3. Provide what the shader names but the graph cannot know (`.provides("view-matrix")`). Record through the `PassContext` commands only.
4. Register the block in the renderer spec's `blocks` callback and add its feature to `features`.
5. Test it: a device-free compile test in `RenderGraph.Test`, a GPU test in `Graphics.Gpu.Test`.

### Add a feature to the compile

A compile step is a file in `Engine.Graphics.RenderGraph/Compile/`. Add its diagnostic code to `Declare/Declaration.hpp` and regenerate `diagnostic-codes.json` (the export test counts the table).

### Tests

See [Debugging](#debugging). The GPU harness is the place for pass-level tests.
