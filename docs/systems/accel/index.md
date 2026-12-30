# Accel Shader Toolchain

**Status**: <span class="hg-status design">experimental</span>
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, checked by reading the code; nothing was built or run. Rechecked: the use table, the quick start C++, both diagrams, the shader users, the limits and the file names under "Changing it". Not rechecked: the shader files, which are in the separate asset checkout and were read on 2026-12-05 against [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7). First written against [`d0c66b4a`](https://github.com/Heliogrim/Heliogrim-Engine/tree/d0c66b4a10d9f2e1395b4f134044fa228f330ea4), the head of PR [#156](https://github.com/Heliogrim/Heliogrim-Engine/pull/156), 2026-11-08.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Accel.Lang` (ASL front-end, IR, passes, SPIR-V emitter; the GLSL emitter until W11.3), `Engine.Accel.Compile` (stage composition, layout, pipeline artifact, Vulkan pipeline creation), `Engine.Accel.Storage` (the pipeline cache, W13.2), with `Engine.Accel.Pipeline`, `Engine.Accel.Effect` and `Engine.Accel.Pass` as consumers. `Lang` and `Storage` are hand-written C++ modules since [#508](https://github.com/Heliogrim/Heliogrim-Engine/pull/508) (`import Engine.Accel.Lang;`).
**Related**: [Accel Lang topic](../../topics/accel-lang/index.md) (battle plan S11/S12), [Accel Lang work packages](../../topics/accel-lang/work.md), [pipeline kinds design](../../topics/accel-lang/pipeline-kinds-design.md), issues [#78](https://github.com/Heliogrim/Heliogrim-Engine/issues/78) (migration, all stages) and [#82](https://github.com/Heliogrim/Heliogrim-Engine/issues/82) (region borrows).

This part has four pages:

| Page | Read it when you want to |
|------|--------------------------|
| This overview | know what the toolchain is for and how the pieces fit |
| [ASL language](asl.md) | write or read a `.asl` shader |
| [IR and passes](ir.md) | understand or change what happens between parse and emit |
| [Compiler integration](compiler.md) | follow a shader from an effect to a Vulkan pipeline, or debug a failed compose |

## Overview

Use the toolchain for every engine shader: write the stage in ASL, wrap the files in an effect, and let the render graph's pipeline cache compile it. A shader states its own interface by string ids, and the toolchain derives every set, binding, location and `constant_id`, so the C++ side names resources by the same ids and never by number.

| Use it for | Not (yet) for |
|---|---|
| vertex, fragment, geometry and tessellation stages of graphics pipelines | mesh, task, ray-tracing stages (no entry kind) |
| compute shaders, dispatched directly or indirectly ([write one](asl.md#write-a-compute-shader), [compile and dispatch it](compiler.md#compile-and-dispatch-a-compute-shader)) | mixing compute with other stages in one effect |
| arrays of textures, samplers and storage images, indexed with `nonuniform` ([recipe](asl.md#index-a-descriptor-array-with-nonuniform)) | buffer device addresses (W11.8) |
| shader variants by toggle, fixed per profile | variants from pass or material values (not fed yet) |
| shaders compiled on the player's machine, cached on disk per user | offline cooking of shader binaries (not a goal, see the [pipeline cache design](../../topics/accel-lang/pipeline-cache-design.md#1-intent)) |

## Quick start

A pass needs an ASL file pair and an effect. The sky pass is the smallest complete case at `8b499b96d`. The fragment stage, `skybox/sky.fs.asl` in the asset checkout:

```c
#include <shared/math.asl>
#include <shared/tonemap.asl>

@input (mode = forward, id = "uv") f32vec3 forward_uvw;

@input (mode = bind, id = "mat-static-0", class = texture) texturecube skybox;
@input (mode = bind, id = "mat-static-0-sampler", class = sampler) sampler skybox_sampler;

@output (mode = forward, id = "color") f32vec4 color;

fn main() {
	let src = sample(skybox, skybox_sampler, forward_uvw).rgb;
	src = tonemapAces(src);
	color = f32vec4(pow(src, f32vec3(1.0 / 2.2)), 1.0);
}
```

Its vertex stage `skybox/sky.vs.asl` writes `position` and the `"uv"` output and reads a uniform block with id `"view"`. The C++ side parses both files into one effect and names it on a render graph pass, from [`SkyPass.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Sky/SkyPass.cpp#L15-L17) and [`SkyBlock.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Sky/SkyBlock.cpp#L68-L71), trimmed:

```cpp
EffectRef hg::engine::render::graph::makeSkyEffect(const ShaderReaderRef reader_) {
	return makeStageEffect(reader_, "sky", "skybox/sky.vs.asl", "skybox/sky.fs.asl");
}

// SkyBlock::declare
pass.kind(PassKind::eGraphics).effect(_effect);
pass.reads(sky, Access::eSampled);
pass.reads(targets.depth, Access::eDepthRead);
pass.bind("mat-static-0", sky).provides("view").provides("mat-static-0-sampler");
```

The pass binds by the shader's ids: `"mat-static-0"` is bound to the sky image by the graph, `"view"` and `"mat-static-0-sampler"` are provided by the body ([`SkyPass.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Sky/SkyPass.cpp#L55-L58): `bindData("view"sv, ...)`, `bindSampler("mat-static-0-sampler"sv, sampler)`). The pipeline cache compiles the effect in the background; until it is ready the pass is skipped. To compile a stage without the render graph, in a test, see the [compiler quick start](compiler.md#quick-start).

## Purpose

Before this work, one shader was described five times: the GLSL text, hand-built `lang::Variable` annotations in C++ (for example in `DepthPrePass.cpp`), the composed material, the render-graph subpass and the bound resources. Set and binding numbers lived in people's heads, and a single forgotten annotation turned into a GPU crash at runtime.

The Accel toolchain makes the shader source the single place that states a shader's interface:

- **ASL** (Accel Shading Language, `.asl`) is the only shader source. Inputs, outputs and bindings carry string ids; nobody writes a set, binding, location or `constant_id` number.
- **The IR** (`hg::engine::accel::lang::ir::Module`) holds the parsed module: types, bindings, constants, toggles and function bodies as a small AST.
- **Passes** over the IR merge profile modules into the shader, pick one toggle combination, cut away code the pass does not need, compute the interface, lay out descriptors and check contracts. All of this runs on the CPU and is covered by unit tests, so interface mistakes fail in `Heliogrim-Engine.Accel.Lang.Test`, not on a GPU.
- **The SPIR-V emitter** (since W11.3) writes SPIR-V for Vulkan 1.3 straight from the reference-lowered IR; the Build tier runs the `spirv-opt` performance recipe, the Dev tier keeps names and line info and runs `spirv-val`. Until W11.3, a GLSL emitter wrote Vulkan GLSL 460 and glslang compiled it.
- **The pipeline cache** (since W13.2) keeps the composed result per content key in memory and on disk, and creates driver pipelines off the frame lane.

What it deliberately does not do yet: build mesh or ray-tracing pipelines on the Vulkan side, optimise beyond `spirv-opt` and the IR's own passes, or feed material requirements back into the render graph. See [Limits](#limits-and-known-issues).

## Where it sits

```hg-diagram
flowchart LR
    ASL["assets/shader/**/*.asl"]
    PASS["Render passes and effects<br/>(Engine.Graphics.Render.*)"]
    PROF["EffectProfile<br/>(profile modules, toggles)"]
    SPEC["EffectSpecification<br/>(target symbols)"]
    LANG["Engine.Accel.Lang<br/>parse, IR passes, emit SPIR-V"]
    COMP["Engine.Accel.Compile<br/>compose, layout, artifact"]
    CACHE["Engine.Accel.Storage<br/>PipelineCache (memory, disk)"]
    PIPE["Engine.Accel.Pipeline<br/>VkGraphicsPipeline, VkComputePipeline,<br/>BindLayout"]
    GPU["Vulkan driver"]
    ASL --> PASS
    PASS -->|"makeStageEffect, makeIrIntermediate"| LANG
    PROF --> COMP
    SPEC --> COMP
    LANG --> COMP
    PASS -->|"request, resolve"| CACHE
    CACHE --> COMP
    COMP --> PIPE
    PIPE --> GPU
```

Render passes load their `.asl` files at setup (a helper `makeIrIntermediate` parses the file and stores the IR module in a `lang::Intermediate`). An `EffectCompileRequest` (effect, profile, specification) then goes through `EffectCompiler::compile`, which uses `StageComposer` to resolve and lay out all stages together, and finally builds SPIR-V modules and the Vulkan pipeline.

Render graph passes load with `makeStageEffect` (`Engine.Graphics.Render.Passes`); `makeIrIntermediate` is left for the editor's default effects. The render graph does not call `EffectCompiler` itself: its `CachedPipelineSource` asks the `PipelineCache`, whose Vulkan backend calls `EffectCompiler::compile`. The composer returns a `PipelineArtifact` (pipeline kind, SPIR-V per stage, layout record, interfaces, vertex input), and `VkPipelineCompiler` builds the pipeline from it. The artifact is stored on disk, so the next run skips the compose ([compiler page](compiler.md#pipeline-cache-w132)).

## The pipeline in one picture

Every arrow below is a function in `Engine.Accel.Lang/Ir` or `Engine.Accel.Compile/Stage`. The [IR page](ir.md) walks through each step with an example.

```hg-diagram
flowchart TD
    SRC[".asl text"] --> P["parseModule<br/>lexer, parser, #include, typecheck"]
    PM["profile modules (.asl)"] --> M
    P --> M["merge<br/>profile modules first, shader last"]
    M --> FT["fixToggles<br/>pass > profile > material > default"]
    FT --> RT["resolveToggles<br/>drop inactive @when code"]
    RT --> SL["slice<br/>keep what required outputs need"]
    SL --> IF["computeInterface"]
    IF --> CC["checkContract, checkStageChain"]
    CC --> LY["assignPipelineLayout<br/>set, binding, location, push, spec ids"]
    LY --> RG["lowerReferences<br/>references and regions become places"]
    RG --> EM["spirv::emit<br/>SPIR-V, Vulkan 1.3"]
    EM --> GL["Build tier: spirv-opt<br/>Dev tier: spirv-val"]
    GL --> AR["artifactOf<br/>PipelineArtifact"]
    AR --> VK["VkPipelineCompiler<br/>VkGraphicsPipeline or VkComputePipeline"]
    VC[("VariantCache")] -.-> FT
    PC[("PipelineLayoutCache")] -.-> LY
    T1[("ArtifactStore (disk)")] -.-> VK
```

Two caches keep the hot path cheap. A resolved stage is cached by a content hash of (module, toggle values, required outputs); a laid-out pipeline is cached by the ordered keys of its stages. A cache hit computes one key and does one hash lookup: no parsing, merging or text assembly at runtime.

The pipeline key also holds the follow mask and the tier, and two more tiers sit above these: `PipelineCache` keeps one device pipeline per (shader key, pipeline kind, fixed state), and the `ArtifactStore` keeps each artifact on disk, so a second run builds pipelines without composing. The `d0c66b4a` steps `lowerRegions`, `GlslEmitter::emit` and glslang are gone.

## A first example

The post-processing fragment shader, as it ships in `assets/shader/postprocessing/pp.fs.asl`:

```c
#include <shared/math.asl>
#include <shared/tonemap.asl>

const EXPOSURE: f32 = 4.5;

@input (mode = forward, id = "local-uv") f32vec2 local_uv;

@input (mode = bind, id = "color-tex-0", class = texture) texture2d color_image;
@input (mode = bind, id = "color-tex-0-sampler", class = sampler) sampler color_sampler;

@output (mode = forward, id = "color") f32vec4 color;

fn main() {
	let src = sample(color_image, color_sampler, local_uv).rgb;

	// HDR tonemapping
	src = tonemapUncharted2(src * EXPOSURE);
	src = src * (1.0 / tonemapUncharted2(f32vec3(11.2)));

	// Gamma correction
	src = pow(src, f32vec3(1.0 / 2.2));

	color = f32vec4(src, 1.0);
}
```

Nothing in the file says "set 0, binding 1" or "location 0". The layout pass derives them: the texture gets set 0 binding 0, the sampler binding 1 (classes are ordered uniform, storage, texture, sampler, then by id), `local-uv` gets input location 0 and `color` output location 0. The pass that uses the shader never repeats any of it; it refers to `"color-tex-0"` by id.

## Shader inventory

All 34 shader files under `assets/shader` are `.asl`; the legacy GLSL shaders and `shared/__macros__.glsl` were deleted. The assets live in a separate checkout, so no engine test reads them any more (the asset-reading tests were dropped in `d0c66b4a`).

Tests read them again, from `assets/shader` below the engine checkout: `IrSpirvGateTest.EngineShaders` and `SpirvOptBuild.EngineShadersOptimizedAreValid` compile every engine shader, and the GPU harness loads the scene shaders through a `ShaderReader`. The "Used by" column below is the `d0c66b4a` state; the legacy subpasses were deleted (`75ab03fd2`). The users at `8b499b96d` (no engine pass uses a compute shader; the compute sources are inside the tests):

| Folder | Used by at `8b499b96d` |
|--------|-------------------------|
| `brdf/` | `ForwardMaterialPass` (`brdf.vs`, `brdf.fs`), `BrdfLutPass` (`brdfLut.gen.*`), `BrdfCubePass` (`cubeGen.vs` with `brdfPref.gen.fs` or `brdfIrrad.gen.fs`), the editor's `makeBrdfBaseEffect`; `gbuffer.*` has no user |
| `shadow/` | `DirectionalShadowPass` |
| `skybox/` | `SkyPass`, the editor's `makeSkyboxEffect` |
| `ui/` | `ReflowFragment`, the editor's `UIBase` |
| `depth/`, `postprocessing/`, `visualize/`, `test/` | no pass loads them; the engine-shader tests compile them |
| `shared/`, `spec/`, `template/` | as below |

| Folder | Files | Used by |
|--------|-------|---------|
| `brdf/` | forward BRDF, G-buffer pair, irradiance, prefilter, LUT generators, cube generator | `BrdfBase`, `TmpBrdf*Pass` |
| `depth/` | pre-depth pair | `DepthPrePass` |
| `shadow/` | directional shadow pair | `TmpDirectionalShadowPass` |
| `postprocessing/` | full-screen pair | `PostProcessPass` |
| `skybox/`, `ui/`, `visualize/`, `test/` | one pair each | `Skybox`, `UIBase`, `Visualize`, `TriTestPass` and `__Test__Renderer` |
| `shared/` | `math`, `pbr`, `lighting.brdf`, `tonemap` libraries | included by the above |
| `spec/`, `template/` | mesh-type contracts and authoring templates | valid modules with tests, not loaded by any pass |

## Limits and known issues

- **GPU coverage is by test, not by comparison with the old renderer.** The [GPU test harness](../gpu-test-harness/index.md) renders through the toolchain: `FunctionTier.*`, `BindlessSet.*`, `ComputeKindGpu.*` and the scene tests in `EditorSceneTest.cpp`. Nothing compares the output with the deleted GLSL shaders.
- **Graphics and compute pipelines only.** Geometry and tessellation stages go through the graphics path. Mesh, task, ray-tracing and work-graph stages do not exist in the IR; `PipelineKind` has their names, but the Vulkan backend creates nothing for them (W12.3, [#78](https://github.com/Heliogrim/Heliogrim-Engine/issues/78)). More on the [compiler page](compiler.md#limits).
- **Storage image arrays compile but cannot be bound.** A graph image binding is one view, so an `image2d<...>[N]` with N above 1 has no binding call yet.
- **A fragment shader cannot read `primitive_id`** ([#497](https://github.com/Heliogrim/Heliogrim-Engine/issues/497)).
- **SPIR-V is the only backend** (since W11.3; until then GLSL was, with no optimiser and no `OpLine`). `spirv-opt` runs at the Build tier, `OpLine` and names are emitted from the Dev tier on. Generated names contain `$`, so they cannot collide with user names; the GLSL collisions of [#148](https://github.com/Heliogrim/Heliogrim-Engine/issues/148) are gone with GLSL. No DXIL.
- **Contracts are half wired.** `resolveStageIr` checks a specification's `stageContract()` (none declares one) and otherwise treats every bind input as provided; the render graph's bind step checks each pass's bound resources against the interface. Material bindings are not checked yet.
- **One descriptor set, plus the bindless one.** The IR has no update-frequency annotation, so every binding starts in set 0, grouped by class (a `shortcut:` in `Layout.ccm`). With a `bindless.*` id, set 0 is the device table and the rest starts at set 1.
- **Legacy bridge, reduced.** The lowered `rep` adapter is gone (`84d4a21ae`); the pipeline is built from the artifact. Loaders still mirror the declared interface into the authored stage's `rep` so effect-level symbol enumeration works, and `EffectCompileResult::alias` is still derived from it.
- **Cache hits share a lock.** `VariantCache` and `PipelineLayoutCache` take a shared `FiberSharedMutex` for a lookup and the exclusive lock only to insert.
- **Disk cache saved at teardown only.** A crash loses the session's new pipelines ([#308](https://github.com/Heliogrim/Heliogrim-Engine/issues/308)); T0b entries are never evicted.

## Changing it

- Language change (syntax, type, builtin): start at `Ir/Lexer.cpp`, `Ir/Parser.cpp`, `Ir/Parser.Body.cpp`, `Ir/Typecheck.cpp`, `Ir/Uniformity.cpp`, `Ir/Builtin.ccm`, then the emitter. Every new IR field must go into `contentHash` (`Ir/Variant.cpp`) and the arena remaps in `Ir/Merge.cpp` and `Ir/Compact.cpp`; every new statement kind must be walked by `Analysis`, `Slice`, `Compact`, `Resolve` and the emitter.
- Tests: `Heliogrim-Engine.Accel.Lang.Test` (parser, typecheck, merge, resolve, slice, layout, regions, uniformity, variants, lowering, references, conversions, SPIR-V writer and emitter, diagnostic goldens) and `Heliogrim-Engine.Accel.Compile.Test` (stage composition, caches, layout across stages, vertex formats, the artifact store, the pipeline cache and its files, keys, fixed state, and `IrSpirvGateTest`, which runs composed modules and every engine shader through `spirv-val`; at `d0c66b4a` it ran emitted GLSL through glslang).
- The emitter is `Ir/Spirv/*` and reference lowering is `Ir/References.cpp`; a new statement kind must be handled there too. Any change to emitted output bumps `accelToolchainVersion` in `Ir/Toolchain.ccm`, or the disk cache keeps serving the old SPIR-V.
- Parser and typecheck never assert or throw on bad input; they return located diagnostics. Keep it that way.
