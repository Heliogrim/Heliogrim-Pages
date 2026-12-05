# Render Graph

**Status**: <span class="hg-status accepted">implemented</span> (v2 on `master`)
**Verified against**: engine commit [`03dfae6c3`](https://github.com/Heliogrim/Heliogrim-Engine/commit/03dfae6c3), `master`, 2026-12-04, after render graph v2 merged (PRs #364 and #343; split because GitHub's rebase-merge refuses more than 100 commits).
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Graphics.RenderGraph` (vocabulary, block builder, compile, compiled graph; no device), `Engine.Graphics.RenderGraph.Device` (executor, frame state, persistent store, pass context), `Engine.Graphics.RenderGraph.Renderer` (`GraphRenderer`, `GraphFrameDriver`, `CachedPipelineSource`), `Engine.Graphics.Render.Passes` (blocks, shapes, scene view source, Reflow fragment), `Engine.Graphics.Render.Command` (recorded commands), `Engine.Driver.Vulkan` (translation, descriptor and upload arenas, `VkTimeline`), `Engine.Accel.*` (interfaces, pipelines, cache).
**Related**: [render graph v2 design](../../topics/render-graph-gpu-driven/render-graph-v2-design.md) (rulings and reasons), [pipeline cache design](../../topics/accel-lang/pipeline-cache-design.md), [Accel compiler integration](../accel/compiler.md), [GPU test harness](../gpu-test-harness/index.md), [work packages](../../topics/render-graph-gpu-driven/work.md) (W14.0 to W14.2), issue [#94](https://github.com/Heliogrim/Heliogrim-Engine/issues/94). Frame-safe resource access is [#360](https://github.com/Heliogrim/Heliogrim-Engine/issues/360).

## Purpose

The render graph owns the frame. Engine developers declare a fixed **shape** (named slots) and **effect blocks** that fill it. The graph derives order, barriers, layouts and transient memory from what the passes declare, records the passes on scheduler tasks and submits them with one timeline semaphore per frame.

A pass declares what it reads and writes, mostly by naming the entries of its shader's interface. It never writes a barrier, a layout transition or an allocation, and it does not know which pass ran before it.

What it does not do yet: async compute (queue hints are recorded only), demand-driven shapes (the feature set is fixed per renderer), event-driven switches (every switch takes branch 0), host tasks (declared, ignored at runtime), parallel recording proven on a realistic worker count, and more than one frame slot per target. See [Limits](#limits-and-known-issues).

## Where it sits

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
    VK["VkRCmdTranslator, arenas,<br/>VkTimeline (Driver.Vulkan)"]
    TICK --> RT --> DRV --> GR
    SRC -->|"imports, host data"| DRV
    GR -->|"declare, compile"| CMP
    GR -->|"frame"| EX
    PC -->|"pipelines"| EX
    EX -->|"record"| CMD --> VK
```

The render tick drives every `RenderTarget`. A target that has a graph driver hands its frame to `GraphFrameDriver`, which fills the imports (swapchain image, scene inputs) and calls `GraphRenderer::frame`. The renderer compiles when the graph key changed, resolves pipelines through the pipeline cache and runs the executor. Pass bodies record into a `RenderCommandBuffer`; the Vulkan translator turns the list into commands.

## How it works

### Declare

A shape is a list of slots, for example the scene shape `depth, lighting, post, present` and the editor shape `ui, present`. A block is a C++ class derived from `EffectBlock`. Its `declare(BlockBuilder)` registers features it provides or requires, resources, passes and slot contributions. Nothing records commands in `declare`.

- **Resources.** `resource(name, desc, lifetime)` and `import(name, desc, identity)`. Lifetimes: imported, transient, persistent, history. Images and buffers carry full descriptions; an import's description is fixed at compile.
- **Passes.** `pass(name)` with `.effect(...)`, `.reads(view)`, `.writes(view)`, `.bind(id, handle)` to rename, `.provides(id)` for ids the body fills, `.in(slot)`, `.before(slot)`, `.after(slot)`, `.runs(policy)` (`eEveryFrame`, `eOnceUntilInvalidated`, `eOnChange(import)`), `.views(mask)` or `.views(ViewRange{maxViews})` for multiview, `.raster(state)`, `.queueHint(...)`.
- **Same name, one resource.** A second declaration of a name returns the existing handle if the descriptions match. Lifetime, `Unwritten` policy, resting state and clear presence must agree (RG0021). Blocks are declared in shape slot order, so the write versions of `sceneColor` run depth, sky, material, end. A use placed against that order is RG0022.
- **Control flow.** `repeat(n, ...)` unrolls at compile; `switch` picks exactly one branch per frame; `diverge` runs all branches in an unordered zone.
- **Registry.** `BlockRegistry` holds the blocks of one renderer. The feature set decides which blocks join.

Scene blocks as built: `DepthBlock` (in `depth`), `SkyBlock` (before `lighting`), `DirectionalShadowBlock` (before `lighting`), `BrdfIblBlock` (LUT, prefilter, irradiance; persistent), `ForwardMaterialBlock` (in `lighting`), `EndBlock` (present). The editor shape holds `ReflowFragment`, which draws the UI.

### Compile

`GraphCompiler` turns a `Declaration` and a feature set into an immutable `CompiledGraph`. A failed compile keeps the previous graph. Steps, in `Compile/`:

1. **Expand** the shape and the enabled blocks in slot order (`Expand.cpp`).
2. **Bind** each pass: read the effect's `InterfaceDesc`, match entries to resources by id, record the resolved binds on the pass, run the Accel contract check (`Bind.cpp`).
3. **Validate** (`Validate.cpp`): reads have writers, no unordered writers, descriptions fit, first use of a transient fully initialises it.
4. **Prune** passes whose outputs reach no slot sink, export or import.
5. **Order** by resource edges, ties by slot rank, then declaration order (`Order.cpp`).
6. **Optimise** (`Optimise.cpp`): reorder inside the dependency freedom to cut barriers and attachment switches; never returns a costlier order than its input.
7. **Lifetimes**, **switch ranges** and joins, **zones**, **load/store** derivation, **barriers** (synchronization2, one `vkCmdPipelineBarrier2` per barrier set).

The alias plan is not part of the compile. `FrameState` builds it per target extent, so a resize needs no recompile. Diagnostics are `RG0001` to `RG0022` (listed in the [design](../../topics/render-graph-gpu-driven/render-graph-v2-design.md#11-diagnostics)).

`CompileCache` maps a `GraphKey` (shape, sorted feature set, settings hash) to a compiled graph. A frame compares one key (0.1 to 0.2 µs). The key compares hashes only and the cache never evicts (#307).

### Execute

`GraphRenderer::frame` (per target):

1. Compare the graph key. A changed key starts a background compile; the old graph keeps rendering until the new one is ready.
2. Resolve pipelines once per frame through `PipelineSource`. A pass whose pipeline is not ready is skipped, never compiled on the render tick.
3. Resolve imports: each imported resource gets its device resource and a content identity. The executor checks every import against its declared description (format, extent, mips, layers, cube flag, usage) and throws on a mismatch.
4. `Executor::execute` runs on a fiber. Every active pass is recorded as its own scheduler task into its own primary command buffer, from pools kept per (slot, worker). Before-barriers and the pre-filled binds are emitted first, then the body.
5. Submission is in compiled order on the graphics queue with `vkQueueSubmit2`, under a queue lock. The frame signals one timeline value. There is no CPU fence wait per pass.
6. The next frame of that target first `retire`s the slot: it waits for the timeline value, resets pools and the descriptor and upload arenas, and frees deferred resources.

`SwitchState` selects the branch of each named switch. An unknown name is ignored; a branch index out of range falls back to branch 0 with a debug assert. A skipped pass (run policy, switch, missing pipeline) keeps its barriers (#316). `GraphCounters { compiles, pipelineCreations, allocations }` back the tests that a switch toggle causes no compile, no pipeline creation and no allocation.

**Timeline.** `VkTimeline` completes `Waitable`s for frame-slot reuse. A wait first reads the semaphore counter and returns at once if the value is reached. Only otherwise the fiber parks on the value's `Signal`, which one completer thread sets. The model is `VkTimeline.tla` beside the source. As built, each `GraphRenderer` owns one timeline and one completer thread (#306).

**Resources.**

| Lifetime | Owner | Scope |
|---|---|---|
| Imported | outside the graph | bound per frame; the graph adds barriers, never allocates |
| Transient | `FrameState`, aliased by lifetime | per target, per frame slot |
| Persistent | `PersistentStore` | per device, per target, or per trigger identity (`eOnChange` outputs; unused entries are freed after a delay) |
| History | `PersistentStore` | per target, ring of two |

Persistent entries have no lock of their own (#324). Cached results age per frame across all targets, so with two windows they are evicted early (#303).

### Binding model

A pass body records only through `cmd::RenderCommandBuffer`, with graph handles and no Vulkan handles. `PassContext` offers `valid(handle)`, `commands()`, `pipeline()`, `frame()` and a record-time pipeline request for `views(ViewRange)`.

- **Pre-fill.** `bind()` keeps what it resolves. The executor emits one `bindImage` or `bindBuffer` per resolved read or write after the before-barriers. The body binds only what it provides (`.provides(id)`), such as a view matrix, a sampler or a material view. A misspelt provided id is a compile diagnostic (RG0016).
- **Commands.** `bindImage(id, view)`, `bindBuffer`, `bindSampler(id, SamplerDesc)`, `bindUniformData(id, bytes)` (copied into the command arena, 4 KiB cap), `pushConstants`, `bindPipeline`, `bindMaterialImage` (external view, `eTexture` entries only, until W16.1), `copy`, `blit`, `scissor`, `beginRendering` with a `viewMask`.
- **Translation.** The command set is closed (`CommandSet` in `RenderCommand.hpp`); each command carries a `kind` tag and the translator dispatches by a switch inside its own translation unit. There is one virtual `record` call per pass. A translation failure is an exception on the executor's failure path, not a terminate.
- **Descriptors.** `VkDescriptorArena` (per slot and worker, no update-after-bind flag, reset on `retire`) allocates sets. `VkUploadArena` backs `bindUniformData`. `VkDescriptorWriter` writes raw handles. Sets are committed at draw or dispatch only when the bindings are dirty. A missing binding throws with the symbol name.
- **Samplers.** `graphics::Device` owns a sampler cache keyed by `SamplerDesc`. Bodies pass descriptions, never create samplers.
- **Views.** `VkGraphResolver` (implemented by the executor over `FrameState`) maps a `ResourceView` to a Vulkan view. A 6-layer view of one cube mip is an `e2DArray` view; a sampled cube view of a mip subset is not available (`shortcut:`).

`lambda` stays in the command set for the older translator path. v2 bodies must not use it (review rule).

### Pipelines

`CachedPipelineSource` adapts `PipelineCache` (`Engine.Accel.Storage`) to the graph: one pipeline per (effect, specialisation, rendering spec). The rendering spec (attachment formats, view mask, samples) comes from the pass declaration. Missing pipelines compile in the background and the pass is skipped until ready. The cache is per user (`%LOCALAPPDATA%`), saved when the frame driver is torn down. Details and operation: [pipeline cache design, section 13](../../topics/accel-lang/pipeline-cache-design.md#13-as-built-w132-2026-11-30).

Operating notes:

- The first run after a toolchain or format version bump recompiles everything once.
- Entries unused for N runs or D days are dropped on save; there is no size cap (T1a).
- A crash loses the session's new pipelines because the save point is teardown only (#308).
- The shader assets live in the assets repo. The tests that read `assets/shader/shared/math.asl` need its saturate fix from there (#313).

### Render commands

`RenderCommandBuffer` is the owner's backend-agnostic recording layer. Commands name graph handles, so a recorded list stays valid across alias, remap and replace. The Vulkan side is `VkRCmdTranslator` in `Engine.Driver.Vulkan`. The older translator path (`VkScopedResourceTable`, `NativeBatch`, `VkBindingWriter`) stays; the GPU tests still record through it. Its virtuals are still `noexcept`, so a failure there terminates (#311).

### Shapes and renderers

| Name | Factory | Shape | Used by |
|---|---|---|---|
| `Editor-Renderer` | `makeEditorRendererSpec` | editor: `ui`, `present` | the editor main window (UI through `ReflowFragment`) |
| `Editor-Viewport-Renderer` | `makeSceneViewRendererSpec` | scene: `depth`, `lighting`, `post`, `present` | the editor scene viewport |

`Editor.Boot` registers the v2 renderers through `makeGraphRenderers` in `RenderInit.cpp`, above `Engine.Graphics.Core`, because `Core` cannot link the renderer bundle without a module cycle through `Engine.Accel.Pipeline`. A non-editor runtime boot must call it too (none exists yet). `Scene-Renderer` exists only in the GPU tests.

The scene source is `SceneViewSource`, which fills the imports and host data from the render scene each frame. The sun's cascades are written into a persistent pool slot in place (see #360, "Known case"). All targets share one source state (#318); a scene view without a render scene system or pool fails frame validation (#319).

### Frame sync with the swapchain

The graph does not see the swapchain. `GraphFrameDriver::frame` adds the target's binary semaphores to the frame's submit (wait on image acquired, signal render finished). A renderer that samples another renderer's image waits on that viewport's image semaphore. Order between renderers is carried by these semaphores, not checked at compile. `UiInputs` appends the semaphores on every fill (#340), and linear RGBA16F colour is blitted to the swapchain without tone mapping (#341).

## Configuration

There is none beyond code. The renderer name is chosen by whoever creates the target: `Viewport::setViewportTarget("Editor-Viewport-Renderer", ...)` in the scene panel, `WindowManager::requestWindow(..., "Editor-Renderer", ...)` in `EditorInit`. The feature set is fixed per renderer spec (`features`). Switch branches come from the `SwitchState` the frame driver passes (empty today).

## Debugging

| Symptom | Where to look |
|---|---|
| Compile fails, previous graph keeps rendering | the `RG` diagnostics are logged with both locations; codes in the design |
| A pass draws nothing | pipeline not ready (skipped), the pass pruned (no sink reaches it), or it sits behind a switch branch other than 0 |
| `VK_ERROR_DEVICE_LOST` in a pass | a missing binding now throws with the symbol name; run with validation and synchronization validation |
| Throw "import does not match its declared description" | the owner of the import changed its shape without a recompile; bump the settings hash |
| Frame stalls once per frame | expected: the next frame of a target retires the previous one (one frame slot, #306) |
| Shadows lag a moving camera | sun cascades are rewritten in place while a frame may still sample them (#360) |

Tests: `Heliogrim-Engine.Graphics.RenderGraph.Test` (compile, no device), `Heliogrim-Engine.Graphics.Gpu.Test` (executor, renderer, IBL, scene and editor shapes, with validation and synchronization validation), the Accel suites. Measurements are in the [design, section 9.4](../../topics/render-graph-gpu-driven/render-graph-v2-design.md#94-as-built-measured-2026-11-29); take them on optimised builds only.

## Limits and known issues

Open issues, grouped. Delivery against #94: parallel recording was not shown, the image match against the hand-wired path was replaced by per-block checks, and demand-driven shapes and event-driven switches are built but not wired.

- **Linking.** `Editor.Main` links the four graph libraries (#342).
- **Not wired.** `Demand` and pre-warm (#305), host tasks and `Unwritten` actions (#304), switches that always take branch 0 (#304), queue hints (recorded only).
- **Frame and device.** One frame slot per target and one timeline per renderer (#306); queue lock on the graphics queue (#257); `~GraphRenderer` hangs if the scheduler drops tasks (#310) and waits idle without queue locks (#321); a throwing prologue blocks `retire` under the queue lock (#323); completer stops on any `SystemError` (#322); `VkTimeline` needs a memory-order review and stress test (#312, #325); a frame that throws after submit re-submits binary semaphores (#328); `CommandPools::reset` waits without a deadline (#334); a throwing compile is retried every frame (#336); the submit result of the `NativeBatch` path is only asserted (#337).
- **Compile.** `GraphKey` compares hashes and has no generation, retry or eviction (#307); RG12 runs before prune (#329); resolve-access, buffer granularity, GENERAL cross-check and switch walks are shortcuts (#330); a pass that reads and writes depth gets GENERAL layout (#300); vertex stride is fixed per type (#299); transient first use waits on `ALL_COMMANDS` instead of the previous occupant (#326); skipped passes keep barriers (#316); `Demand::observe` rebuilds a set per frame (#331); the descriptor flush and frame containers allocate (#327).
- **Scheduler.** Fan-out tasks inherit `eInteractive` and the reserve floor leaves one worker (#301); parallel recording on a realistic worker count is unproven (#302).
- **Targets and scene.** Cached results age across all targets (#303); `SceneViewSource` state is shared (#318); a scene view without a pool fails validation (#319); a reused target key can destroy a new target's state (#320); the first material only, material binds are `eTexture`-only (#314); a material without a texture binds view 0 (#338); no default sun (#339); blit copies one layer (#335); import identity is a handle counter, not a content serial (#315).
- **Resources and safety.** Frame-safe resource access (snapshot at frame start, retire queue, copy-on-write writers) is [#360](https://github.com/Heliogrim/Heliogrim-Engine/issues/360); rulings A, B and C are accepted. `UniqueResource::acquire` takes an exclusive lock for reads, so a frame must not hold a guard across frames; no GPU data is freed yet.
- **Pipeline cache.** Save on level unload (#308); dead SPIR-V kept, serialise under a spin lock, per-hop copy (#332); `bad_alloc` leaks modules and an unsupported sample count becomes 1x (#333); SPIR-V layout check (#288); sleep-based negatives (#291); teardown and seed hardening (#292).
- **Shader.** The BRDF LUT loses samples at low roughness; the saturate fix is in the assets repo (#313).
- **Tests.** Deferred graph tests (shadow pruning, UI semaphore wait, hardening) are #309.
- **Documentation.** A block guide and bench how-to are #317.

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
