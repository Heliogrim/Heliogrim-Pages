# Accel Compiler Integration

**Status**: <span class="hg-status design">experimental</span>
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, checked by reading the code; nothing was built or run. Rechecked: quick start, vocabulary, steps 1 to 4, the pipeline cache, all recipes, the reference table, the logged messages and the limits. Not rechecked: the performance numbers (recorded with W11.3) and [History](#history-the-glsl-path-at-d0c66b4a), which describes [`d0c66b4a`](https://github.com/Heliogrim/Heliogrim-Engine/tree/d0c66b4a10d9f2e1395b4f134044fa228f330ea4) (2026-11-08).
**Modules**: `Engine.Accel.Compile` ([`Stage/StageIr`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageIr.hpp), [`Stage/StageComposer`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageComposer.cpp), [`EffectCompiler`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/EffectCompiler.cpp), [`Pass/VkPipelineCompiler`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Pass/VkPipelineCompiler.cpp), [`Pass/VkPipelineBackend`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Pass/VkPipelineBackend.cpp), [`Cache/CacheFile`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Cache/CacheFile.hpp)), `Engine.Accel.Effect` ([`PipelineKind`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Effect/PipelineKind.hpp)), `Engine.Accel.Lang` ([`Ir/Lower`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Lower.ccm), [`Ir/Spirv/SpirvEmitter`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Spirv/SpirvEmitter.ccm)), `Engine.Accel.Pipeline` ([`PipelineArtifact`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Pipeline/PipelineArtifact.hpp), [`PipelineBackend`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Pipeline/PipelineBackend.hpp)), `Engine.Accel.Storage` ([`Cache/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Storage/Cache): `PipelineCache`, `ArtifactStore`, `PipelineCacheFiles`, `PipelineStateKey`, `VariantPolicy`). `Lang` and `Storage` are hand-written C++ modules since [#508](https://github.com/Heliogrim/Heliogrim-Engine/pull/508): `import Engine.Accel.Lang;`, there is no header to include.
**Related**: [pipeline cache design](../../topics/accel-lang/pipeline-cache-design.md) (section 13 is the as-built record of W13.2), [pipeline kinds design](../../topics/accel-lang/pipeline-kinds-design.md) (compute, mesh, work graphs), [ASL design section 7](../../topics/accel-lang/accel-lang-design.md#7-spir-v-backend) (SPIR-V backend), [render graph pipelines](../render-graph/index.md#pipelines) (the consumer), [diagnostics](../diagnostics/index.md).

How an `.asl` file becomes a Vulkan pipeline: who calls what, which caches are hit, and where to look when it fails. Part of the [Accel shader toolchain](index.md); the passes themselves are on the [IR page](ir.md).

## Overview

Most code never calls the compiler. A render graph pass names an effect (`.effect(...)` on the pass builder), and `CachedPipelineSource` asks the `PipelineCache` for a pipeline, which compiles off the frame lane and serves it once ready. Call the pieces on this page directly when you:

- write a test that composes ASL stages and checks the result (`composePipelineIr`, `resolveStageIr`);
- need a pipeline outside the render graph, as the GPU test harness and the legacy callers do (`EffectCompiler::compile`);
- change the compile path, the artifact or the cache.

Do not compile on the frame lane or the render tick: `EffectCompiler::compile` blocks for the whole driver create. Go through `PipelineCache::request` and `resolve` instead.

```hg-diagram
flowchart LR
    PASS["render graph pass<br/>.effect(EffectRef)"] --> CPS["CachedPipelineSource"]
    CPS --> PC["PipelineCache<br/>T0b memory"]
    PC --> AS[("ArtifactStore<br/>T1a disk")]
    PC --> BE["VkPipelineBackend<br/>T1b VkPipelineCache"]
    BE --> EC["EffectCompiler"]
    EC -->|"miss"| SC["StageComposer<br/>composePipelineIr, artifactOf"]
    EC -->|"hit or composed artifact"| VK["VkPipelineCompiler"]
    VK --> PIPE["VkGraphicsPipeline<br/>or VkComputePipeline"]
```

## Quick start

Compose one fragment stage from source and check that it produced valid SPIR-V. The helpers are from [`StageComposerIrTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/StageComposerIrTest.cpp#L28-L159) at `8b499b96d`, trimmed (`stageSource` and the profile module are the two ASL blocks of the [ASL quick start](asl.md#quick-start); `TestSpecification` is the test's `EffectSpecification` with a list of target symbols):

```cpp
[[nodiscard]] Intermediate intermediateOf(StringView source_, EntryKind entry_) {
	auto parsed = parseModule(
		"M",
		source_,
		entry_,
		ModuleResolver { [](StringView) -> Opt<String> { return None; } }
	);

	auto result = Intermediate {};
	if (parsed.has_value()) {
		result.ir = make_smr<const Module>(new Module { std::move(parsed).value() });
	}
	return result;
}

[[nodiscard]] EffectProfile profileOf(StringView source_ = profileSource) {
	auto profile = EffectProfile {};
	profile._name = "Test";
	profile._modules.emplace_back(intermediateOf(source_, EntryKind::eFragment));
	return profile;
}

/* a single stage is its own pipeline; a fresh layout cache unless one is given */
[[nodiscard]] Result<smr<StageDerivat>, Diagnostics> composeStageIr(
	ref<const Intermediate> stage_,
	ref<const EffectProfile> profile_,
	ref<const EffectSpecification> spec_,
	const StageFlagBits flags_,
	ref<VariantCache> cache_,
	smr<const ResolvedPipeline>* pipeline_ = nullptr
) {
	auto layouts = PipelineLayoutCache {};
	const std::array<const Intermediate*, 1> stages { &stage_ };
	const std::array<StageFlagBits, 1> flags { flags_ };
	auto composed = composePipelineIr(stages, flags, profile_, spec_, cache_, layouts, pipeline_);

	if (not composed.has_value()) {
		return Unexpected { std::move(composed).error() };
	}
	return composed->front();
}

TEST(StageIrTest, UsesProfileModuleBodiesInsteadOfTextConcat) {
	auto cache = VariantCache {};
	const auto stage = intermediateOf(stageSource, EntryKind::eFragment);

	auto derivat = composeStageIr(stage, profileOf(), TestSpecification { {} }, StageFlagBits::eFragment, cache);
	ASSERT_TRUE(derivat.has_value()) << derivat.error().front().message();

	EXPECT_TRUE(spirvValid(*(*derivat)->getIntermediate()));
	// ...
}
```

`(*derivat)->getIntermediate()->spirv` holds the words; `spirvValid` (from [`IrSpirvGate.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/IrSpirvGate.hpp#L166-L181)) runs `spirv-val` on them. `composePipelineIr` defaults to `Tier::eDev` (validated, named); the cache builds at `Tier::eBuild`. `Result` is `hg::Result`, the engine's value-or-error type; it replaced `std::expected` in [#439](https://github.com/Heliogrim/Heliogrim-Engine/pull/439), and an error is returned with `Unexpected { ... }`.

## Vocabulary

| Type | What it is |
|------|------------|
| `AccelerationEffect` | an ordered list of `Stage`s (vertex, fragment, ..., or one compute stage) with a name and guid |
| `PipelineKind` | `eGraphics`, `eCompute`, `eMesh`, `eRaytracing`, `eWorkGraph`. Never set by hand for a pass: `pipelineKindOf(effect)` derives it from the stages (one compute stage alone is `eCompute`, no compute stage is `eGraphics`, a mix has no kind) |
| `Stage` | one shader stage; holds a `lang::Intermediate` whose `ir` member is the parsed `.asl` module |
| `EffectProfile` | pass-wide context: profile modules injected into every stage, and the toggle values the profile fixes |
| `EffectSpecification` | the pass kind and fixed-function state, plus `targetSymbols()`: the output ids the pass needs |
| `EffectCompileRequest` | effect + profile + specification |
| `StageDerivat` | one compiled stage: the resolved intermediate and, later, its SPIR-V module |
| `BindLayout` | descriptor sets and push ranges of the pipeline, built from the IR layout |
| `EffectCompileRequest::tier` | `Tier::eDev` in `_DEBUG` builds, `Tier::eBuild` otherwise ([`EffectCompileRequest.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/EffectCompileRequest.hpp#L13-L22)); the pipeline cache always asks for `eBuild` |
| `EffectSpecification::stageContract()` | optional pass declaration (`StageContract`): what the pass provides and requires, by id |
| `PipelineArtifact` | everything needed to build the pipeline without composing: `PipelineKind`, SPIR-V per stage, stage flags, layout record (id to set, binding, type and descriptor count, 0 for a runtime array), push ranges, `InterfaceDesc` per stage, vertex input, spec constants |
| `PipelineCache`, `PipelineHandle` | asynchronous, deduplicating cache in `Engine.Accel.Storage`; `request` returns a handle, `resolve` returns the pipeline or null |
| `PipelineBackend`, `VkPipelineBackend` | the creation seam under the cache; the Vulkan one owns the driver `VkPipelineCache` and an `EffectCompiler` |

## Step 1: load the shader

A pass builds its effect at setup. There are two loaders, and both build vertex plus fragment effects. Render graph passes use `makeStageEffect` in `Engine.Graphics.Render.Passes` (below). The editor's default effects (`makeBrdfBaseEffect`, `makeSkyboxEffect`, `UIBase`) use `makeIrIntermediate` in [`Effects/IrIntermediate.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Predefined/Effects/IrIntermediate.ccm#L110). No engine helper builds a compute effect; the [compute recipe](#compile-and-dispatch-a-compute-shader) shows the few lines.

`makeIrIntermediate` reads one file below `assets/shader/`, resolves `#include`s the same way and stores the parsed module. This snippet is the `d0c66b4a` form, from a post-process pass that was deleted with the legacy subpasses (`75ab03fd2`):

```cpp
auto vertexStage = make_smr<Stage>(StageFlagBits::eVertex);
auto fragmentStage = make_smr<Stage>(StageFlagBits::eFragment);

vertexStage->setIntermediate(
	makeIrIntermediate(R"(postprocessing/pp.vs.asl)", lang::ir::EntryKind::eVertex));
fragmentStage->setIntermediate(
	makeIrIntermediate(R"(postprocessing/pp.fs.asl)", lang::ir::EntryKind::eFragment));

return make_smr<AccelerationEffect>(
	std::move(guid), "test-pp-effect",
	std::vector { std::move(vertexStage), std::move(fragmentStage) });
```

The render graph form, from [`BrdfLutPass.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Ibl/BrdfLutPass.cpp#L31-L51). `reader_` is a `ShaderReaderRef` (`FnRef<Opt<String>(StringView)>`) that returns the text of a file below `shader/`; it reads the stages and resolves their includes:

```cpp
EffectRef hg::engine::render::graph::makeStageEffect(
	const ShaderReaderRef reader_,
	const StringView name_,
	const StringView vs_,
	const StringView fs_,
	const std::span<const VertexInput> vertexInputs_
) {
	auto vertex = parseStage(reader_, vs_, accel::StageFlagBits::eVertex, accel::lang::ir::EntryKind::eVertex, vertexInputs_);
	auto fragment = parseStage(reader_, fs_, accel::StageFlagBits::eFragment, accel::lang::ir::EntryKind::eFragment);
	if (vertex == nullptr || fragment == nullptr) {
		return {};
	}

	auto guid = Guid {};
	GuidGenerate(guid);
	return make_smr<const accel::AccelerationEffect>(
		new accel::AccelerationEffect {
			std::move(guid), String { name_ }, Vector<smr<accel::Stage>> { std::move(vertex), std::move(fragment) }
		}
	);
}
```

Vertex buffer layout is C++ data, not shader data, so a vertex stage may pass `vertexOffsets_` (id to byte offset) and `vertexFormats_` (id to `vk::Format`, for example 8-bit normalised data read as `f32vec4`). They travel as `VkBindLocation` annotations on the intermediate and win over the shader's type.

With `makeStageEffect` the same data is one `VertexInput { id, location, offset, format = -1 }` per attribute (`-1` derives the format from the shader type). They end up in the artifact's `vertexInput` record; a forward vertex input without an offset fails lowering with `missing-vertex-offset` (`ASL0062`).

## Step 2: compile the effect

The render graph path goes through the pipeline cache; `EffectCompiler::compile` either builds from a stored artifact or composes one. The `d0c66b4a` sequence (module builder, glslang) is under [History](#history-the-glsl-path-at-d0c66b4a).

```hg-diagram
sequenceDiagram
    participant RG as CachedPipelineSource
    participant PC as PipelineCache
    participant BE as VkPipelineBackend
    participant EC as EffectCompiler
    participant SC as StageComposer
    participant IR as StageIr / ir passes
    participant VK as VkPipelineCompiler
    RG->>PC: request(PassPipelineDesc, urgency)
    PC->>BE: shaderKeyOf (on a compile task)
    PC->>PC: ArtifactStore.find(shader key)
    PC->>BE: create(BackendRequest: hit, capture, feedback)
    BE->>EC: compile(request, hit, capture, feedback)
    alt usable stored artifact
        EC->>VK: compile(spec, pass, *hit)
    else miss, or the hit fails validation or the build
        EC->>SC: compose(profile, spec, pass, tier)
        SC->>IR: composePipelineIr(stages)
        IR-->>SC: ResolvedPipeline
        SC->>SC: artifactOf(pipeline, flags)
        SC-->>EC: PipelineArtifact
        EC->>VK: compile(spec, pass, artifact)
        EC-->>PC: capture = artifact
    end
    VK-->>PC: AccelerationPipeline
    RG->>PC: resolve(handle), once per frame
```

`StageComposer::compose` refuses an effect if any stage has no `ir` ("legacy text stages are not supported"). An empty result from `compose` makes `EffectCompiler::compile` return `eFailed`; the diagnostics are already logged.

A stored artifact is used only if `isValidArtifact` accepts it and `spirv-val` accepts every stage, at every tier, because the cache directory is user-writable ([`EffectCompiler.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/EffectCompiler.cpp#L84-L103)). Otherwise it logs `Stored pipeline artifact could not be built; composing in full.` and composes.

## Step 3: inside composePipelineIr

For each stage, `resolveStageIr` builds or fetches a `Resolved` variant:

1. Collect the profile modules that carry `ir` (text-only profile modules are skipped with a warning) and the stage module.
2. `merge` them, profile modules first.
3. `checkStageValidity`: no builtin the stage does not have.
4. `fixToggles` with the profile's toggle values, then `resolveToggles`.
5. Check that every target symbol is an output of the stage (otherwise slicing would silently keep nothing), then `slice`. Target symbols apply to the **last** stage only (the export stage); earlier stages keep all outputs because the next stage may read them.
6. `computeInterface` and `checkContract`.

The variant key is computed from the input before any of this, so a cache hit skips all six steps.

Step 5 also keeps every output the specification's `stageContract()` requires, and step 6 checks against that contract when there is one; bindings it does not name count as provided by the stage ([`StageIr.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageIr.cpp#L108-L149)). The contract's ids, classes and type names are part of the variant key; its source locations are not.

Then, for the pipeline as a whole (cached in `PipelineLayoutCache` by the stages' variant keys):

1. `checkStageChain` over adjacent IR stages.
2. `assignPipelineLayout`: one slot per id across all stages; a `bindless.*` id goes to set 0 and every other binding then starts at set 1. `assignPipelineSpecConstants`: one `constant_id` numbering.
3. Inputs of a stage directly behind another take the producer's output locations.
4. `lowerToIntermediate` per stage: `lowerReferences`, `spirv::emit` at the requested tier, and `describeInterface` (at `d0c66b4a`: `lowerRegions`, `GlslEmitter::emit` and a fresh legacy `Representation` with one variable per interface entry).

The pipeline key is a `PipelineKey`: the stages' variant keys, a follow mask (which stage directly follows its predecessor) and the `Tier`. `pipelineKeyOf` computes it from the inputs alone, so a pipeline hit resolves no stage (`PipelineHitResolvesNoStage`).

Finally `artifactOf` turns the resolved pipeline into a `PipelineArtifact`: SPIR-V and interface per stage, the layout as the sorted union of the stages' slots with a bind type per class, merged push ranges, spec constants, the vertex input record and the kind ([`StageIr.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageIr.hpp#L78-L87)). A compute stage next to any other stage fails here with `a compute stage cannot be mixed with other stages`. At `d0c66b4a`, `appendBindLayout` did this step and produced a `BindLayout` directly. `VkPipelineCompiler` builds the descriptor set layouts and the pass's `BindLayout` from the artifact on every build. Bindings must be dense per set (0 to n-1), so a gap inside a set is an error. The exception is a bindless set 0: its bindings are the fixed numbers of the device table, and the set layout is borrowed from the device's `BindlessSet`.

## Step 4: SPIR-V and the pipeline artifact

`spirv::emit` writes one SPIR-V module per stage straight from the reference-lowered IR; there is no GLSL text and no glslang since W11.3. All numbers come from the layout. The tier decides the rest:

| Tier | What `spirv::emit` does | Who uses it |
|---|---|---|
| `eBuild` | bare module, then the `spirv-opt` performance recipe; an optimiser failure ships the unoptimised module with an `internal-spirv-optimize` warning | the pipeline cache; non-Debug `EffectCompileRequest`s |
| `eDev` | keeps names and `OpLine` debug lines, no optimisation, runs `spirv-val` (a failure is `internal-spirv-invalid`) | Debug `EffectCompileRequest`s, `composePipelineIr` by default, the tests |
| `eDeep` | emits as `eDev` | reserved for the deep checks |

Capabilities and extensions follow from what the module uses (for example `StorageBuffer16BitAccess` for a 16-bit storage member). `VkPipelineCompiler::compile(spec, pass, artifact, feedback)` picks the path by pipeline kind. Graphics needs 2 to 5 stages, vertex first, fragment last (geometry and tessellation stages are part of this path); compute needs exactly one compute stage. It then creates the shader modules, the layouts and the pipeline with the backend's `VkPipelineCache`, and reports `VkPipelineCreationFeedback` through `feedback` when the driver gives it.

`IrSpirvGateTest` (in `Heliogrim-Engine.Accel.Compile.Test`) is the guard on the emitter: it composes representative modules (vertex sampling, depth-only fragment, light loops, toggle variants per mesh type and pass context, compute reductions and regions, geometry and tessellation, a fragment stage with descriptor arrays and `nonuniform`) and every engine shader under `assets/shader`, and requires `spirv-val` to accept them. `SpirvOptBuild.EngineShadersOptimizedAreValid` does the same for the Build tier.

## Material functions (W16.9)

Checked at [`ad9cc5081`](https://github.com/Heliogrim/Heliogrim-Engine/tree/ad9cc5081d3c2863d9bbad6bd165947ddceade6a), 2026-12-27; the rest of this page was not rechecked.

`EffectCompileRequest`, `BackendRequest` and `PassPipelineDesc` carry an optional `material` ([`MaterialFunctionSetRef`](https://github.com/Heliogrim/Heliogrim-Engine/blob/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Accel.Effect/MaterialFunctionSet.hpp)); how one is built is on the [Materials](../materials/index.md) page. `StageComposer::compose` and `keyOf` pass it on to each stage. A stage merges the material module, after the profile modules and before the stage module, only if it declares a function the module has a body for and no body for it is fixed ([`StageIr.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Accel.Compile/Stage/StageIr.cpp)). The module's content hash is then part of that stage's variant key, and so of the pipeline key. The `PipelineCache` also compares the material hash when it looks up a request. No engine pass sets a material yet.

## Caches and their keys

```hg-diagram
flowchart LR
    REQ["compose request"] --> K1["VariantKey per stage<br/>(content hash, toggles, outputs)"]
    K1 --> VC{"VariantCache hit?"}
    VC -- "no" --> R["merge, resolve, slice, contract"] --> VC2["store Resolved"]
    VC -- "yes" --> K2["pipeline key = stage keys in order"]
    VC2 --> K2
    K2 --> PCH{"PipelineLayoutCache hit?"}
    PCH -- "no" --> L["layout, regions, emit, lower"] --> PC2["store ResolvedPipeline"]
    PCH -- "yes" --> OUT["copy lowered intermediates into StageDerivats"]
    PC2 --> OUT
```

Both caches live in the `StageComposer`, so every effect compiled through one composer shares them. `StageComposerIrTest.SecondComposeHitsCache`, `SecondPipelineComposeHitsLayoutCache` and `PipelineHitResolvesNoStage` pin this behaviour. Since W13.2 the SPIR-V is also cached on disk, per pipeline key, in the artifact store of the pipeline cache below (at `d0c66b4a` it was not cached at all).

These two are the in-memory tier T0a of the [pipeline cache design](../../topics/accel-lang/pipeline-cache-design.md#4-tiers). They are device-free and live as long as the composer.

## Pipeline cache (W13.2)

`PipelineCache` (`Engine.Accel.Storage/Cache`) sits above the compiler and is what the render graph uses. One instance, with one `VkPipelineBackend`, one `ArtifactStore` and one `PipelineCacheFiles`, is shared by every renderer a `makeGraphRenderers` call makes ([`GraphFrameDriver.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph.Renderer/GraphFrameDriver.cpp#L18-L73)).

| Tier | Holds | Key | Where |
|---|---|---|---|
| T0a | resolved variants, laid-out and lowered pipelines | `VariantKey`, `PipelineKey` | `StageComposer` (above), memory |
| T0b | device pipelines, one entry per key | `PipelineStateKey`: shader `PipelineKey`, `PipelineKind`, `FixedState` | `PipelineCache`, memory, never evicted (`shortcut:`) |
| T1a | `PipelineArtifact` per shader key, with a run and day stamp | the disk bytes of the `PipelineKey` (full key compared on load) | `accel-artifacts.bin` via `ArtifactStore` and `PipelineCacheFiles` |
| T1b | the driver's `VkPipelineCache` blob | per GPU | `VkPipelineBackend`, file named by `driverFileName()` |

```hg-diagram
stateDiagram-v2
    [*] --> Queued: request (miss)
    Queued --> Compiling: a compile slot is free (at most inflight, default 2)
    Compiling --> Ready: backend.create returned a pipeline
    Compiling --> Failed: null or exception
    Ready --> [*]
    Failed --> [*]: resolve serves the fallback or null, never retried
```

How to use it correctly:

- **`request(desc, urgency)` never compiles inline.** It returns a `PipelineHandle` at once; equal descriptions share one entry. `Urgency::eVisible` compiles on the interactive lane, `ePrewarm` on the background lane (`QueuedVisibleRunsOnInteractiveAfterPrewarm`).
- **`resolve(handle)` is the per-frame call.** It takes a short spin lock to find the entry and then reads its atomic state; it returns the pipeline, else the `fallback` handle's pipeline if that is ready, else null. A null means: skip the pass this frame.
- **`await(handle)`** returns a future for tests, load screens and the editor; it must not run on the frame lane.
- **`attachLoad(future)`** must come before the first `request`: compile tasks wait for the disk load, the frame never does. A failed load starts cold.
- **The kind is in the key.** The render graph derives it from the effect. An effect that mixes compute with other stages has no kind: the prewarm logs `Effect '...' mixes compute with other stages; no pipeline.` and the pass gets null. A work graph request fails at once: `Pipeline kind work graph has no creation path; effect '...' is not retried.`
- **`outstanding()`** counts queued entries plus driver creates running now; a load screen can wait for it to reach 0.
- **Graph features are not in the key.** Two feature sets with the same shaders share one entry (`FeaturesShareEntryUntilTheShaderKeyDiffers`).
- **A failure is final** for that key in this run: `Failed to create pipeline for effect '...' (key 0x...); it is not retried.` A description that cannot be keyed fails the same way (`Failed to key pipeline for effect '...'`).
- **An optional `VariantPolicy`** decides once per new key: compile, alias another key's pipeline, or fallback only. No engine policy exists yet; the tests use a fixed one.

On disk: the directory is `%LOCALAPPDATA%\Heliogrim\Cache\Pipelines` (`defaultPipelineCacheDir()`, empty and persistence off where there is none). Each file starts with a fingerprint of `accelToolchainVersion` (2), a hash of the SPIRV-Tools version and `cacheFormatVersion` (7) ([`CacheFile.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Cache/CacheFile.hpp#L10-L21)); a mismatch discards the whole file. Files above 256 MiB (artifacts) or 64 MiB (driver blob) load as missing. Entries unused for 16 runs or 30 days are dropped on save (`RetirePolicy`). The load runs on a background task when the shared pipelines are created; the save runs once, when they are torn down, so a crash loses the session's new pipelines (#308).

## Recipes

### Give a render graph pass a shader

Make the effect once (it parses the `.asl` files), hand it to the block, and name it on the pass. From [`SkyBlock.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Sky/SkyBlock.cpp#L64-L75) and [`SkyPass.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Sky/SkyPass.cpp#L15-L17) at `8b499b96d`, trimmed:

```cpp
EffectRef hg::engine::render::graph::makeSkyEffect(const ShaderReaderRef reader_) {
	return makeStageEffect(reader_, "sky", "skybox/sky.vs.asl", "skybox/sky.fs.asl");
}

// in SkyBlock::declare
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

The ids in `.bind` and `.provides` are the `id`s of the shader's `@input`s (`"mat-static-0"`, `"view"`, `"mat-static-0-sampler"` in `sky.vs.asl` and `sky.fs.asl`). The body gets the pipeline from `context_.pipeline()` and binds the provided ids by name. **Pitfalls**: `makeStageEffect` returns an empty effect when a file is missing or does not parse, and logs nothing; check for null where you build it (`SkyBlock` throws on a null effect). An id the body provides that the interface does not have is `RG0016` at graph compile. Until the pipeline is ready the pass is skipped, so a body must not assume it ran.

### Compile and dispatch a compute shader

The shader is the [ASL compute recipe](asl.md#write-a-compute-shader). No engine pass dispatches compute yet, so the callers to copy are the GPU tests of [#426](https://github.com/Heliogrim/Heliogrim-Engine/pull/426).

1. **Build a one-stage effect.** Parse with `EntryKind::eCompute`, then make one `eCompute` stage. From [`ComputeEffect.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Harness/ComputeEffect.cpp#L13-L29) at `8b499b96d`; `parseStage` is the harness helper around `parseModule` ([`ParseStage.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Harness/ParseStage.cpp#L45-L72)):

    ```cpp
    auto parsed = parseStage(name_, source_, ir::EntryKind::eCompute);
    if (parsed.intermediate == nullptr) {
    	return {};
    }

    auto stage = make_smr<accel::Stage>(accel::StageFlagBits::eCompute);
    stage->setIntermediate(std::move(parsed.intermediate));

    auto guid = Guid {};
    GuidGenerate(guid);
    return make_smr<const accel::AccelerationEffect>(
    	new accel::AccelerationEffect { std::move(guid), String { name_ }, Vector<smr<accel::Stage>> { std::move(stage) } }
    );
    ```

2. **Dispatch it from a render graph pass.** The graph derives `PipelineKind::eCompute` from the effect, compiles through the pipeline cache and places the barriers from the declared accesses. From [`ComputeKindTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/ComputeKindTest.cpp#L64-L93) at `8b499b96d` (`src` and `dst` are buffers imported in the same `declare`):

    ```cpp
    builder_.pass(
    	"smoke", [src, dst] {
    		return makeBody<LambdaBody>(
    			[=](ref<PassContext> c_) {
    				const auto pipeline = c_.pipeline();
    				if (pipeline == nullptr) {
    					return;
    				}

    				auto& cmd = c_.commands();
    				const auto n = count;
    				cmd.bindPipeline(pipeline);
    				cmd.bindBuffer(StringView { "src" }, src, 0uLL, srcBytes);
    				cmd.bindBuffer(StringView { "dst" }, dst, 0uLL, dstBytes);
    				cmd.pushConstants(0u, std::as_bytes(std::span { &n, 1uz }));
    				cmd.dispatch((n + 63uL) / 64uL, 1uL, 1uL);
    			}
    		);
    	}
    )
    .effect(effect)
    .kind(PassKind::eCompute)
    .reads(src, Access::eStorageRead)
    .writes(dst, Access::eStorageWrite);
    ```

3. **Or dispatch with a count written by the GPU.** Declare the argument buffer as an indirect read and build a view on it. From the same file, [lines 209 to 226](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/ComputeKindTest.cpp#L209-L226):

    ```cpp
    const auto argsBuffer = c_.buffer(args);
    const auto argsView = engine::graphics::IndirectBufferView::forDispatch(
    	argsBuffer.buffer,
    	argsBuffer.size,
    	0uLL
    );
    cmd.dispatchIndirect(argsView);
    // on the pass: .reads(args, Access::eIndirectRead)
    ```

To check only that the shader compiles, without a device, compose it and look at the artifact. From `StageIrTest.ComputeEffectComposesToAComputeArtifact` in [`StageComposerIrTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/StageComposerIrTest.cpp#L596-L631):

```cpp
const std::array<StageFlagBits, 1> computeFlags { StageFlagBits::eCompute };
const auto artifact = artifactOf(*pipeline, computeFlags);
ASSERT_TRUE(artifact.has_value());
EXPECT_EQ(artifact->kind, PipelineKind::eCompute);
```

**Pitfalls**: `dispatch` takes group counts, so divide by the shader's `local_size` and round up. Test the pipeline for null: the pass runs before the compile is ready. Do not add a compute stage to a graphics effect; such an effect has no pipeline kind. When a shader id and a graph resource have different names, map them with `.bind("id", resource)`. `PassContext::buffer` does not resolve imported buffers, so the argument buffer must be a graph resource.

### Compile a shader with descriptor arrays

Nothing changes in the compile path: the count travels in the layout record of the artifact and becomes the `descriptorCount` of the set layout. From [`VkPipelineBackendTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/VkPipelineBackendTest.cpp#L494-L524) (`DescriptorArrayLayoutHasItsCount`), trimmed, for a `texture2d[4]` binding:

```cpp
const auto& elements = result->getBindingLayout().groups.front().elements;
const auto textures = std::ranges::find_if(elements, [](const auto& e_) { return e_.id == "textures"; });
EXPECT_EQ(textures->count, 4uL);
```

`count` is 0 for `T[]`; `boundCount()` gives the number to bind (4 for a runtime array). **Pitfalls**: the counts of a stage are checked against the device limits at pipeline creation (`exceeds the descriptor count limits of the device`), not at shader compile. A pipeline with a bindless set may push 64 bytes at most; more fails with `Pipeline artifact pushes N bytes, a bindless layout holds 64.` The shader side is the [ASL descriptor array recipe](asl.md#index-a-descriptor-array-with-nonuniform).

### Supply the vertex layout of a vertex stage

From [`ForwardMaterialPass.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Material/ForwardMaterialPass.cpp#L17-L24) at `8b499b96d`:

```cpp
EffectRef hg::engine::render::graph::makeBrdfMaterialEffect(const ShaderReaderRef reader_) {
	const auto vertexInputs = std::array {
		VertexInput { "vertex-position", 0u, static_cast<u32>(offsetof(graphics::vertex, position)) },
		VertexInput { "vertex-uv", 1u, static_cast<u32>(offsetof(graphics::vertex, uvm)) },
		VertexInput { "vertex-normal", 2u, static_cast<u32>(offsetof(graphics::vertex, normal)) }
	};
	return makeStageEffect(reader_, "brdf", "brdf/brdf.vs.asl", "brdf/brdf.fs.asl", vertexInputs);
}
```

**Pitfall**: every forward input of the vertex stage needs an entry, implicit ones included, or lowering fails with `vertex input '...' has no vertex offset`. The ids must match the shader's `@input` ids exactly.

### Declare what a pass provides and requires

A `SimpleEffectSpecification` carries an optional `StageContract`; `declared(...)` records the C++ source line, so a mismatch points at the shader and at the declaration. From [`StageComposerIrTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/StageComposerIrTest.cpp#L522-L529) at `8b499b96d`:

```cpp
auto symbol = make_smr<Symbol>(new Symbol {});
symbol->symbolName = "color";
Vector<smr<const Symbol>> targets {};
targets.emplace_back(std::move(symbol).into<const Symbol>());
auto spec = SimpleEffectSpecification { std::move(targets) };
spec.setStageContract(StageContract { .provides = {}, .requires_ = { declared("normal") } });

const auto composed = composePipelineIr(stages, flags, EffectProfile {}, spec, cache, layouts);
```

The target symbol `color` slices the export stage, and the required `normal` survives the slice. **Pitfalls**: requirements apply to the export (last) stage only; a provided class that differs from the shader's is `contract-class-mismatch` (`ASL0075`), a required type that differs is `contract-type-mismatch` (`ASL0076`). No engine specification declares a contract yet; render graph passes are checked in the graph's bind step instead.

### Serve something while a variant compiles

Pass a ready handle as `fallback` in the description. From [`PipelineCacheTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/PipelineCacheTest.cpp#L390-L401) at `8b499b96d` (`descOf` and `effectOf` are test helpers that build a `PassPipelineDesc` and an effect):

```cpp
const auto base = cache.request(descOf(effectOf("base")), Urgency::eVisible);
waitFor([&] { return cache.resolve(base) != nullptr; });
const auto basePipeline = cache.resolve(base);

backend.gate = false;
auto desc = descOf(effectOf("variant"));
desc.fallback = base;
const auto variant = cache.request(desc, Urgency::eVisible);
EXPECT_EQ(cache.resolve(variant), basePipeline);

backend.gate = true;
waitFor([&] { return cache.resolve(variant) != basePipeline; });
```

**Pitfall**: the fallback can have a different binding layout from the variant. Bind per resolved pipeline, never per effect. Engine passes have no fallback (no uber shaders yet), so they are skipped until ready.

## Reference

| API | What it does | Source at `8b499b96d` |
|---|---|---|
| `resolveStageIr(stage, profile, spec, flags, cache, exportStage)` | one stage: merge, toggles, slice, contract; cached by `VariantKey` | [`Stage/StageIr.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageIr.hpp#L16-L39) |
| `pipelineKeyOf(stages, flags, profile, spec, exportLast, follows, tier)` | the pipeline content key, hashing inputs only | [`Stage/StageIr.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageIr.hpp#L41-L54) |
| `composePipelineIr(stages, flags, profile, spec, cache, layouts, pipeline, exportLast, follows, tier)` | all stages: resolve, chain check, layout, lower, emit; cached by `PipelineKey` | [`Stage/StageIr.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageIr.hpp#L56-L76) |
| `artifactOf(pipeline, flags)` | the `PipelineArtifact` of a composed pipeline, `kind` included | [`Stage/StageIr.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageIr.hpp#L78-L87) |
| `StageComposer::compose(profile, spec, pass, tier)`, `keyOf` | compose an effect's stages into an artifact (logs failures); its key | [`Stage/StageComposer.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Stage/StageComposer.hpp) |
| `EffectCompiler::compile(request)`, `compile(request, hit, capture, feedback)` | build a pipeline, from a stored artifact or by composing | [`EffectCompiler.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/EffectCompiler.hpp) |
| `EffectCompileRequest` | effect, profile, spec, tier | [`EffectCompileRequest.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/EffectCompileRequest.hpp) |
| `EffectSpecification::targetSymbols`, `stageContract`; `SimpleEffectSpecification::setStageContract` | what the pass exports and declares | [`Spec/EffectSpecification.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Spec/EffectSpecification.hpp), [`Spec/SimpleEffectSpecification.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Spec/SimpleEffectSpecification.hpp) |
| `PipelineArtifact`, `isValidArtifact` | the stored build input and its loader rules | [`Engine.Accel.Pipeline/PipelineArtifact.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Pipeline/PipelineArtifact.hpp#L95-L111) |
| `pipelineKindOf(effect)`, `pipelineKindOf(flags)` | the kind of an effect, `None` for a mix with compute | [`Engine.Accel.Effect/PipelineKind.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Effect/PipelineKind.hpp#L14-L28) |
| `BindLayout`, `BindElement::boundCount`, `runtimeArrayBound`, `gpuDrivenPushSize` | the bind layout of a built pipeline, descriptor counts and the bindless push limit | [`Engine.Accel.Pipeline/Bind/BindLayout.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Pipeline/Bind/BindLayout.hpp#L18-L39) |
| `PipelineBackend`, `BackendRequest`, `CreationFeedback` | the creation seam under the cache | [`Engine.Accel.Pipeline/PipelineBackend.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Pipeline/PipelineBackend.hpp) |
| `PipelineCache::request`, `resolve`, `await`, `attachLoad`, `counters`, `inflight`, `outstanding` | the asynchronous cache | [`Engine.Accel.Storage/Cache/PipelineCache.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Storage/Cache/PipelineCache.ccm#L120-L143) |
| `CacheCounters` | `driverCreates`, create micros (max, p50, p95 over the last 256), `hitsT0`, `hitsT1a`, `fullCompiles`, `hitsT1bDriver`, `misses`, `failures`, time to variant | [`CacheCounters.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Storage/Cache/CacheCounters.ccm) |
| `PipelineStateKey`, `writeKeyBytes`, `diskHashOf` | memory key and the explicit disk bytes | [`PipelineStateKey.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Storage/Cache/PipelineStateKey.ccm) |
| `ArtifactStore`, `RetirePolicy` | T1a store and retirement (16 runs, 30 days) | [`ArtifactStore.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Storage/Cache/ArtifactStore.ccm) |
| `PipelineCacheFiles`, `defaultPipelineCacheDir` | file load and save, caps 256 MiB and 64 MiB | [`PipelineCacheFiles.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Storage/Cache/PipelineCacheFiles.ccm) |
| `VariantPolicy`, `Admission`, `Admit` | per-key compile, alias or fallback-only decision | [`VariantPolicy.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Storage/Cache/VariantPolicy.ccm) |
| `accelToolchainVersion`, `cacheFormatVersion`, `currentFingerprint` | disk compatibility (2 and 7 at `8b499b96d`) | [`Ir/Toolchain.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Toolchain.ccm#L10), [`Cache/CacheFile.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile/Cache/CacheFile.hpp) |

## Performance

Measured by the W11.3 branch, recorded on the [work page](../../topics/accel-lang/work.md) (Debug build, the 21 engine shaders, sum of the minimum of five runs; hardware not recorded):

| Path | Compose | Back end | Module size |
|---|---|---|---|
| GLSL (before W11.3) | 143 ms | 8549 ms glslang | 22374 words |
| SPIR-V (W11.3) | 252 ms, emit included | 90 ms `spirv-val` (Dev tier only) | 21082 words |
| SPIR-V, Build tier with `spirv-opt` | | performance recipe 953 ms; size recipe 753 ms | 17151 to 10786 words (performance); 10681 (size) |

What follows from the code, not from a measurement:

- A `VariantCache` or `PipelineLayoutCache` hit is one key computation and one lookup under a shared lock; nothing is merged, resolved or emitted again.
- A T1a hit skips resolve, slice, layout, emit and `spirv-opt`, but still parses the `.asl` files (the content key needs the parsed module) and runs `spirv-val` on every stored stage.
- A driver create blocks a worker for its whole duration; at most two run at once by default (`PipelineCache` `inflight_`).
- `CacheCounters` (above) and the renderer's hitch counters are where first-use cost shows up. No numbers from them are recorded yet; the [design section 9](../../topics/accel-lang/pipeline-cache-design.md#9-measurement-of-first-use-hitches-optimised-builds-only) says what to measure and on which build.

## Debugging

| Symptom | Where to look |
|---------|---------------|
| `Failed to compose ir stage: <message> (<line>:<col>)` in the log | the diagnostic names the module and the toggle combination; reproduce it in a `Lang.Test` with the same source |
| `Failed to lay out ir stages: ...` | `appendBindLayout`: a set with a gap, or the same id with another class or type in two stages |
| `target symbol 'x' is not an output of the stage` | the pass's `EffectSpecification::targetSymbols()` names an id the last stage does not output for that toggle combination |
| `... has no ir intermediate` | a stage was set up with GLSL text; load it with `makeIrIntermediate` |
| glslang error at SPIR-V compile | an emitter bug: add the construct to `IrSpirvGateTest` |
| Warnings about implicit derivatives | expected in `brdf/gbuffer.fs.asl` and the shadow PCF loops; see [uniformity](asl.md#control-flow) |

The first two rows and the glslang row describe `d0c66b4a`. At `8b499b96d`:

| Symptom | Where to look |
|---------|---------------|
| an `error[ASL....]` block in the log ending in `= note: while composing effect '<name>'` | `StageComposer::compose` logs every compose error through `LogSink` with that note; the code names the failure kind, the `-->` line the module and position |
| `Failed to lay out ir stages: <message>` (no code) | `artifactOf` rejected the composed pipeline: a stage flag that disagrees with its interface, a slot with no or conflicting classes, a vertex input without location or format |
| `error[ASL0077]` to `error[ASL0081]` | descriptor arrays, `nonuniform` or a texture used as a value: [the ASL page has each fix](asl.md#asl0077-to-asl0081-descriptor-arrays-and-opaque-values) |
| `a compute stage cannot be mixed with other stages`, `Effect '...' mixes compute with other stages; no pipeline.` | an effect holds a compute stage and another stage; split it into two effects and two passes |
| `Pipeline artifact is not a compute pipeline.` | the artifact does not hold exactly one compute stage. From a stored artifact it is followed by a full compile |
| `... the array binding has N of M views.` thrown at record | fewer views bound than the descriptor array has elements; `bindMaterialImages` needs all of them |
| `error[ASL0071]: ...` (`internal-spirv-invalid`) | `spirv-val` rejected the emitter's output: an emitter bug; reproduce with `IrSpirvGate` and add the construct to `IrSpirvGateTest` |
| `Stored pipeline artifact could not be built; composing in full.` or `... is unusable; compiled in full.` | the T1a entry failed validation or the build; it is replaced by the new capture. Harmless once; every run means the producer and the loader disagree |
| `Failed to key pipeline for effect '...'; it is not retried.` | `shaderKeyOf` failed: the pass could not be built or a stage has no `ir`. The pass stays skipped for the run |
| `Failed to create pipeline for effect '...' (key 0x...); it is not retried.` | the compose or the driver create failed; the compose diagnostics were logged just before |
| a pass never draws, no error | the pipeline is still compiling or failed; read `PipelineCache::counters()` (`misses`, `failures`, `driverCreates`) or `await` the handle in a test |
| the first frames after a toolchain update hitch | expected: a fingerprint change discards the disk cache and everything compiles once |
| need to see the SPIR-V | compose at `Tier::eDev` and disassemble `getIntermediate()->spirv` with SPIRV-Tools, as `disassembly()` in `StageComposerIrTest.cpp` does ([IR debugging](ir.md#debugging)) |

Module warnings (from parse and typecheck) never fail a compose; they are logged from the input modules because `merge` drops them.

## Limits

- **Only profile toggles are fed.** `resolveStageIr` passes empty pass and material toggle sources; the precedence rules are implemented in `fixToggles` but nothing supplies those values yet.
- **Inert pass contract.** A specification can declare a contract through `EffectSpecification::stageContract()` and `resolveStageIr` checks it (`ASL0075`, `ASL0076`), but no engine specification declares one. Render graph passes are checked at graph compile instead: the bind step ([`Bind.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.RenderGraph/Compile/Bind.cpp)) builds a `StageContract` from the resources each pass binds and runs `checkContract` on the effect's interface.
- **Graphics and compute only.** Mesh and ray tracing have a `PipelineKind` but no specification and no creation: `VkPipelineBackend` returns null for them, and no effect resolves to them. A work graph request fails in the cache. Mesh and ray query are W12.3.
- **No engine compute pass.** Compute is exercised by the GPU tests; there is no effect helper for it next to `makeStageEffect`.
- **A stored artifact's layout is trusted.** Its counts are range-checked, but not compared with the SPIR-V decorations, so a damaged file with a wrong set, binding or count can pass ([#515](https://github.com/Heliogrim/Heliogrim-Engine/issues/515)).
- **Dynamic indexing is not checked on the device.** A shader with a non-constant index into a descriptor array needs `shaderSampledImageArrayDynamicIndexing` or `shaderStorageImageArrayDynamicIndexing`; the device setup checks the non-uniform features only ([#514](https://github.com/Heliogrim/Heliogrim-Engine/issues/514)).
- **Legacy loader.** `makeIrIntermediate` reads files directly; `Engine.Accel.Loader` (`EffectLoader`, `EffectCache`) does not know about `.asl` yet.
- **Leftover TODOs** in `EffectCompiler::compile` describe the old design (text composition, symbol aliasing as a "temporary solution"); they predate the IR and are not a plan.
- **Pipeline cache shortcuts** (W13.2): no eviction of T0b entries; the disk files go through `std` streams, not `IoSystem`; saved only at teardown (#308); `VkPipelineBackend::seed` and `release` are not synchronised with a running compile. Open items are listed in [design section 13](../../topics/accel-lang/pipeline-cache-design.md#13-as-built-w132-2026-11-30).

## History: the GLSL path at `d0c66b4a`

Removed in W11.3 (SPIR-V emitter) and W13.2 (artifact-driven build). Kept because other pages and old reviews refer to it. The files that no longer exist are [`Module/SpirvCompiler`](https://github.com/Heliogrim/Heliogrim-Engine/blob/d0c66b4a10d9f2e1395b4f134044fa228f330ea4/src/Engine.Accel.Compile/Module/SpirvCompiler.cpp) and [`Emitter/GlslEmitter`](https://github.com/Heliogrim/Heliogrim-Engine/blob/d0c66b4a10d9f2e1395b4f134044fa228f330ea4/src/Engine.Accel.Lang/Emitter/GlslEmitter.hpp).

The `d0c66b4a` sequence of step 2:

```hg-diagram
sequenceDiagram
    participant Pass as Render pass
    participant EC as EffectCompiler
    participant SC as StageComposer
    participant IR as StageIr / ir passes
    participant MB as VkModuleBuilder
    participant SP as SpirvCompiler (glslang)
    participant PC as VkPipelineCompiler
    Pass->>EC: compile(effect, profile, spec)
    EC->>EC: PassBuilder builds the pass object
    EC->>SC: compose(profile, spec, pass)
    SC->>IR: composePipelineIr(stages)
    IR->>IR: per stage: VariantCache.getOrCreate (merge, toggles, slice, contract)
    IR->>IR: PipelineLayoutCache.getOrCreate (layout, regions, emit GLSL, lower)
    IR-->>SC: StageDerivat per stage
    SC->>SC: appendBindLayout, pass.setBindingLayout
    SC-->>EC: StageDerivats
    loop each stage
        EC->>MB: build ModuleSource (GLSL text blocks)
        EC->>SP: compile to SPIR-V
    end
    EC->>PC: compile(spec, pass, stages, modules)
    PC-->>Pass: VkGraphicsPipeline
```

Its step 3 ended like this:

4. `lowerToIntermediate` per stage: `lowerRegions`, `GlslEmitter::emit`, and a fresh legacy `Representation` (one variable per interface entry with `SymbolId`, linkage and location annotations).

Finally `appendBindLayout` turns the layout into a `BindLayout`: one group per descriptor set, slots sorted by binding, push ranges carrying the flags of the stages that use them. The pipeline compiler numbers bindings by position, so a gap inside a set is an error.

## Step 4: GLSL and SPIR-V

`GlslEmitter::emit` writes one text block of Vulkan GLSL 460 per stage. All numbers come from the layout. This is the actual output for `postprocessing/pp.fs.asl` (checked 2026-11-08), abridged only where marked:

```glsl
#version 460

layout(std430) buffer;

layout(location = 0) out vec4 color;
layout(set = 0, binding = 0) uniform texture2D color_image;
layout(set = 0, binding = 1) uniform sampler color_sampler;
layout(location = 0) in vec2 local_uv;

const float PI = 3.1415926535897932384626433832795;
const float EXPOSURE = 4.5;

float saturate(const in float x);
vec3 saturate(const in vec3 x);
// ... prototypes of every other function from shared/math.asl and shared/tonemap.asl

// ... their bodies (saturate, random, hammersley, importanceSample, tonemapAces)

vec3 tonemapUncharted2(const in vec3 src)
{
	const float A = 0.15;
	const float B = 0.50;
	const float C = 0.10;
	const float D = 0.20;
	const float E = 0.02;
	const float F = 0.30;
	return ((((src * ((A * src) + (C * B))) + (D * E)) / ((src * ((A * src) + B)) + (D * F))) - (E / F));
}

void main()
{
	vec3 src = texture(sampler2D(color_image, color_sampler), local_uv).rgb;
	src = tonemapUncharted2((src * EXPOSURE));
	src = (src * (1.0 / tonemapUncharted2(vec3(11.2))));
	src = pow(src, vec3((1.0 / 2.2)));
	color = vec4(src, 1.0);
}
```

Things to notice: interface declarations are emitted sorted by id (`color`, `color-tex-0`, `color-tex-0-sampler`, `local-uv`), not in source order. Every function is written as a prototype first. `sample(t, s, uv)` becomes `texture(sampler2D(t, s), uv)`. Every binary operation gets parentheses. The unused library functions are still emitted, because this pass has no target symbols and an empty list does not slice. They are dead code for glslang to remove.

Besides the text, the emitter returns `GlslRequirements`: the `#extension` lines it enabled and the Vulkan features the stage needs (`shaderInt8`, `shaderFloat16`, 8/16-bit storage access, ...). Only types that actually occur trigger them.

`VkModuleBuilder` copies the text blocks into a `ModuleSource`; `SpirvCompiler` hands them to glslang (`TShader`, `TProgram`, target SPIR-V for Vulkan) and returns `SpirvByteCode`. `VkPipelineCompiler` creates the `VkShaderModule`s and the graphics pipeline.

`IrSpirvGateTest` (in `Heliogrim-Engine.Accel.Compile.Test`) is the guard on the emitter: it emits representative modules (vertex sampling, depth-only fragment, light loops with aliases, toggle variants per mesh type and pass context) and requires glslang to accept them.

At `d0c66b4a` SPIR-V compilation was not cached here yet.
