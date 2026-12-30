# Pipeline Kinds (Design)

**Status**: accepted as the base for Plan 1 (W12.1, owner 2026-12-08); Plan 1 merged 2026-12-10 as engine PR #426. Work chunk [W12.1](work.md#work-chunks) (systems S12, S14). Code read on `master` `774ea199f`; every path and line cited here was read again at that commit in the second review of 2026-12-08 (after the refocus, ruling 18). Language side: [Accel Lang design](accel-lang-design.md) sections 7, 9 and 10. Cache: [pipeline cache design](pipeline-cache-design.md) section 13. Graph: [render graph v2 design](../render-graph-gpu-driven/render-graph-v2-design.md) sections 4, 7 and 12a. Hardware: [GPU minimum spec](../render-graph-gpu-driven/gpu-minimum-spec.md) (in review). Where this page refines another page, section 14 names it and says which text wins.

Markers: **Decided** = owner ruling, as listed in section 4. **Proposal** = this page's call. **(designer call)** = a call the designer made, open to the owner. **Design call** = a call the orchestrating agent made, open to the owner. **Builder's call** = left to the implementer. Vulkan facts read in the `VK_EXT_device_generated_commands` proposal (docs.vulkan.org, 2026-12-08) are marked *(DGC proposal)*. Vulkan facts checked in the review of 2026-12-08 against the Vulkan-Docs repository (`main` at `ec77e84a`, header version 370: `xml/vk.xml` and the chapter sources) are marked *(spec)*, with the valid-usage id where one exists. Every other Vulkan fact is marked *(from knowledge, not verified)*. **(reviewer call)** = a call a reviewing agent made on 2026-12-08, open to the owner. **Deferred** = kept as design, no code in Plan 1 or Plan 2 (ruling 18). What Plan 1 builds is listed in one place: section 16.1.

## 1. Intent and why

Today the engine builds one pipeline kind: graphics. `VkPassBuilder::build` always makes a `VkGraphicsPipeline` (`src/Engine.Accel.Compile/Pass/VkPassBuilder.cpp:23`). The backend always attaches a graphics pass specification (`src/Engine.Accel.Compile/Pass/VkPipelineBackend.cpp:212`). The compute, mesh and ray-tracing `linkVk` overloads return their input unchanged (`src/Engine.Accel.Compile/Pass/VkPipelineCompiler.cpp:63-69`, `:572-577`, `:583-588`). `VkComputePipeline` holds handles nobody creates (`src/Engine.Accel.Pipeline/VkComputePipeline.hpp:23`).

The roadmap needs more. The vector UI renderer needs compute. The micropolygon path needs mesh and task. *Amended 2026-12-10: it does not; micropolygon visibility is compute-first and mesh + task is not a prerequisite, see the Plan 1 note in section 5.2 and [the micropolygon frame architecture position](../micropolygon/research.md).* Shadows need ray query. GPU-driven work needs indirect dispatch and, later, device-generated commands (DGC; Deferred, ruling 18). This page says how each of these becomes a pipeline: its type in `Accel.Pipeline`, its creation path, what `Accel.Compile` produces, how the render graph declares and records it, and how it goes through the pipeline cache.

## 2. Goals, non-goals, anti-goals

**Goals**

- Compute and mesh (task optional) pipelines, created from a `PipelineArtifact`, cached like graphics.
- Ray query usable in any kind, with the acceleration-structure binding, resource kind and device features.
- A dispatch model that covers direct, indirect and multi-round work, mapped to Vulkan commands and graph pass shapes. The DGC cases are designed here but Deferred (ruling 18).
- Indirect-bindable pipelines and an indirect execution set object for DGC. Deferred (ruling 18): design only.
- A pipeline request that names kind, block stage template and material function set, with the material slot as a seam.
- Room for pipelines built from several modules (ray tracing in W12.4).

**Non-goals**

- The ray-tracing pipeline and its SBT (W12.4).
- Work-graph code. `eWorkGraph` is an enum value only.
- Where DGC is used in the scene renderer (W15.4).
- The GPU TLAS from the instance table and BLAS policy (W15.1, W18, Q16.10).
- Language items: atomics memory order, subgroups (B6), workgroup scratch reuse (B7). They stay in W11.5.
- Material analysis that picks the kind (W16.1).
- Async compute (Q14.1).

**Anti-goals** (failure even if it works)

- A pass author or material author who picks a pipeline kind by hand.
- A CPU-preset maximum round count that always runs full.
- A pass body or graph type that sees a Vulkan pipeline handle.
- A second creation path next to the cache for any kind.
- Persistent threads as the default for a multi-round algorithm.

## 3. Constraints

- Vulkan 1.3, fixed profile. A device below the minimum spec is rejected once at startup, but only after W15.0 is accepted; until then the feature gate of section 11 applies ([accel-lang design 7.5](accel-lang-design.md#75-emitter)).
- One SPIR-V module per entry point; pipelines that combine entry points combine modules at pipeline level ([accel-lang design 7.5](accel-lang-design.md#75-emitter)).
- Interface numbers are per pipeline: the layout record, not the module, holds set, binding and spec ids.
- Every pipeline comes through `PipelineCache` from a `PipelineArtifact`; a frame never waits for a compile ([pipeline cache 1, 13](pipeline-cache-design.md#13-as-built-w132-2026-11-30)).
- A pass declares resources; the graph derives barriers ([render graph 4](../render-graph-gpu-driven/render-graph-v2-design.md#4-declaration-api-proposal)). Everything submits on the graphics queue (Q14.1).
- No optional tiers (Q12.2): a feature is required or not used. Until W15.0 is accepted, a missing feature skips its tests instead (section 11).

## 4. Rulings (Decided, owner 2026-12-08 unless dated otherwise)

1. **Scope.** W12.1 covers compute, mesh and task, ray query and the work-graph enum value. The ray-tracing pipeline and SBT are W12.4, after W11.5 B4. W12.1 leaves room for pipelines that combine several modules.
2. **Q12.1, Q12.3.** Work graphs stay an enum value with no code until a cross-vendor extension exists. `VK_EXT_device_generated_commands` is adopted and required (minimum spec). W12.1 designs indirect-bindable pipelines (shared pipeline layout, fixed bindless set and push-constant block) and an indirect execution set object in `Accel.Pipeline` and `Driver.Vulkan`. Where DGC is used is W15.4's call after a measurement. DGC is not a work-graph replacement.
3. **Q16.6.** A pass requests `(pipeline kind, block stage template, material function set)`; `Accel.Compile` links them; one material yields one pipeline per consuming pass. The kind follows from domain, closure and coverage analysis, deformation tier, geometry source and consuming pass; the author never picks it. The first consumers are engine-authored without materials, so the material slot is a seam only (W16.1 fills it).
4. **Dispatch model.** (a) Single forward execution with known order and sizes: direct dispatch. (b) GPU-driven, any mix of: dynamic group counts (indirect dispatch sized by an earlier shader); dynamic dispatch count (no core dispatch-indirect-count; DGC sequence count with a recorded cap); dynamic sub-routing (DGC execution sets pick the pipeline per sequence, for example UI shape types after binning). (c) Multi-round dependent work, the algorithm picks: a loop inside one workgroup (the owner's REYES: one workgroup per Bezier patch, stack-based depth-first, N+k memory); a barrier chain of dispatches with ping-pong buffer pairs as a graph resource; persistent threads allowed as opt-in but not preferred (no forward-progress guarantee in Vulkan; the owner crashed GPUs with them). A CPU-preset maximum round count that always runs full is a bad pattern.
5. **Language items stay in W11.5**: atomics memory order (new item; ASL atomics have none today), subgroups (B6), workgroup scratch reuse (B7).
6. **Ray query and acceleration structures, option D.** W12.1 owns the `acceleration_structure` resource kind in the render graph (build and read access, derived barriers), the binding class from B3, the device features (`VK_KHR_acceleration_structure`, `VK_KHR_ray_query`, deferred host operations, `rayQuery`, `bufferDeviceAddress`), and a minimal static BLAS and TLAS builder used only by the GPU harness. W15.1 owns the real TLAS built on the GPU from the instance table. BLAS policy per geometry source: W15.1 meshes, W18 clusters, Q16.10 deformation. Ray query is a feature usable in any kind, not a kind.
7. **Q12.2.** Minimum spec RDNA3 and Ada; mesh shaders and ray query required; no optional tiers.
8. **First consumers**: the vector/SDF UI renderer (reference case for compute, indirect and DGC routing), particles, a mesh and task triangle test, a ray-query shadow test.
9. **Tests**: GPU harness on a capable GPU (compute: synthetic smoke test, an indirect chain, a DGC sub-routing case (deferred, ruling 18); mesh: task and mesh triangle; ray query: shadow against a test TLAS). lavapipe skips per missing feature with a recorded reason.

10. **Feature gate (owner, 2026-12-08).** Until W15.0 (minimum spec) is accepted, device selection enables mesh shader, ray query, acceleration structure, DGC and maintenance5 when present and rejects nothing; each harness test skips with a recorded reason when its feature is missing (lavapipe included). The hard startup requirement switches on with W15.0's acceptance (section 11).
    *Narrowed by ruling 24.*
11. **Plan split (owner, 2026-12-08).** Two plans: plan 1 is W12.2 widened, plan 2 is W12.3 (section 16).
12. **Shared layout (owner, 2026-12-08).** W12.2 defines the layout of indirect-bindable pipelines as a named contract, filled with a test-only layout for now; W15.1 replaces the content with `BindlessSet` plus the push-constant block (8.1).
13. **Round count (owner, 2026-12-08).** Data-dependent barrier chains are not ruled out (they depend on use case and system) but are not supported in the first version. First version: chains only where the round count follows from known sizes; data-dependent depth uses a loop inside one workgroup. The adaptive-maximum chain is recorded as a later option in 7.2 and not designed now.
14. **Acceleration structures (owner, 2026-12-08).** W12.1 imports only; W15.1 adds graph-owned allocation (section 9).
15. **Indirect-bindable (owner, 2026-12-08).** A cache key bit, not always on (section 10).
16. **Workgroup size (owner, 2026-12-08).** A new W11.5 item B10 adds `local_size` from a specialisation constant; first consumer is the UI renderer. The owner adds a workgroup-size policy (7.4). The policy is designed in W11.5 with W11.7; W12.1 only carries the chosen size as a specialisation value in the variant key.
17. **Dynamic rendering (designer call).** Compute DGC sequences record outside any rendering scope, like every dispatch; DGC mesh-task draws record inside one. Dynamic rendering stays; no legacy render pass objects (8.5).

18. **Refocus (Decided (owner, 2026-12-08)).** Solid pipeline kinds first, not DGC; GPU-driven work later. DGC is out of Plan 1: no DGC code. Sections 7.1 (b2, b3 rows), 7.3 (DGC steps), 8, the DGC rows of 11 and the DGC tests of 12 stay as the design, marked "Deferred (owner, 2026-12-08)". Evidence: on the owner's AMD RX 9070 XT (RDNA4), driver 2.0.416, `VK_EXT_device_generated_commands` is present, but `supportedIndirectCommandsShaderStagesPipelineBinding` and `...ShaderBinding` are both empty, so there are no execution-set pipeline switches on that device; Ada is not checked. Rulings 2 and 12 are not reversed, only deferred; whether the requirement becomes "extension plus compute bit" (section 14) is not decided now.
19. **maintenance4 (Decided (owner, 2026-12-08)).** `maintenance4` is enabled; it is true on the owner's GPU. It also serves `LocalSizeId` (7.4).
    *Amended 2026-12-09: dropped from Plan 1. Enabling it makes validation enforce maxBufferSize (2 GiB on the RX 9070 XT), and existing engine code creates 52 GiB and 4 GiB buffers, so 20 EditorSceneBoot/EditorSceneTeardown GPU tests fail (VUID-VkBufferCreateInfo-size-06409). It ships with B10, after the oversized buffers are fixed.*
20. **Sky LUT dropped (Decided (owner, 2026-12-08)).** The sky LUT is dropped everywhere (it came from the battle-plan W12.1 consumer list, not from an owner call). A synthetic compute smoke test replaces it: a known input, the output compared with CPU-computed values.
21. **GPU tests (Decided (owner, 2026-12-08)).** GPU tests run on the owner's machine first; lavapipe or discrete-GPU runs come later.
22. **Naming (Decided (owner, 2026-12-08)).** The "effect" naming stays (Acceleration Effects, Effect Systems); no rename.
23. **Reviewer calls accepted (Decided (owner, 2026-12-08)).** The barrier-bit table of 8.4 and the test-only layout record of 8.1 are accepted.

24. **Feature gates stay narrow (Decided (owner, 2026-12-08)).** A feature or extension is enabled only in the change that adds its first user and test. Hard requirements (which narrow device adoption) and optional enables (for example optimizations when available) are separate, deliberate choices, each made on its own. Reason: unused enables may cost overhead and cause side effects. Plan 1's gate is `maintenance4` (core 1.3, required) and a one-field feature record. The mesh, acceleration structure and ray query enables and the per-test skip helper move to Plan 2 (W12.3) with their tests. This narrows ruling 10. *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).*
25. **Mixed-stage effects (Decided (owner, 2026-12-08)).** A mixed-stage effect (compute plus other stages) is not supported in Plan 1. The per-frame `PassContext` sites return null without logging until W16.1 defines mixed effects.

The "dynamic workgroup size" design call (selecting among variants with different specialisation-constant local sizes through an execution set, section 7.4) is now covered by ruling 16. The execution-set part is Deferred with DGC (ruling 18).

**How the earlier rulings read after ruling 18 (reviewer call; the ruling texts above are unchanged, the owner confirms or corrects; see the conflicts in section 14).**

- Ruling 8 names the UI renderer as the reference case for DGC routing. The owner input on [vector UI W42.4](../vector-ui-uikit/work.md) (2026-12-08) makes it a compute uber-shader that needs no DGC. So the UI renderer is the reference case for compute and indirect dispatch only.
- Ruling 10 lists DGC and maintenance5 among the features enabled when present. With no DGC code in Plan 1, the Plan 1 gate does not enable them; they join the gate with the later DGC plan. Ruling 24 narrows the gate further.
- Rulings 12 and 15 and owner call 5 of section 15 say "W12.2". After the refocus W12.2 has no DGC part, so "W12.2" reads "the later DGC plan" there.
- Ruling 19 enables `maintenance4` without the enabled-if-present rule of ruling 10. That is safe: every Vulkan 1.3 implementation must support it (section 11).

## 5. Kinds

`PipelineKind` today is `{ eGraphics, eCompute, eMesh, eRaytracing }` (`src/Engine.Accel.Storage/Cache/PipelineStateKey.hpp:10-15`). **Proposal:** add `eWorkGraph` as the last value, with no class, no creation path and a request that always fails with a diagnostic. Plan 1 adds the value and the failing request, because Plan 1 moves the enum anyway (16.1) **(reviewer call)**. `eRaytracing` keeps its value; W12.4 fills it. The render graph's `PassKind` (`src/Engine.Graphics.RenderGraph/Vocabulary/PassKind.hpp:8-14`) stays as it is: a mesh pipeline runs in an `eGraphics` pass ([render graph 12a](../render-graph-gpu-driven/render-graph-v2-design.md#12a-next-generation-carry-owner-2026-11-25)).

### 5.1 Compute

| Layer | What |
|---|---|
| `Accel.Pipeline` | `ComputePipeline` and `VkComputePipeline` exist (`ComputePipeline.hpp`, `VkComputePipeline.hpp`). `VkComputePipeline` gains a device and a destructor like `VkGraphicsPipeline`, which removes the `shortcut:` at `:23`. It already derives through `InheritMeta` (`:12-13`), so the compiler's type switch and the translator's `Cast` see it. Its constructor takes only the effect today (`:18`). It keeps `getBindingLayout()` from `AccelerationPipeline` (`AccelerationPipeline.hpp:37-42`). |
| `Driver.Vulkan` creation | `linkVk(ComputePassSpecification, VkComputePipeline, artifact, feedback)`: one `VkComputePipelineCreateInfo`, one stage, the shared `VkPipelineCache` and creation feedback as the graphics path does. The artifact check is: one stage, flag `eCompute`. Descriptor set and pipeline layouts come from `layout[]` and `constants` exactly as in graphics `linkVk` (`VkPipelineCompiler.cpp:74-566`; layout from `:368`, modules from `:410`, creation and feedback at `:531-536`). The helpers already know the compute stage (`shaderStageOf` at `:622`, push-constant stages at `:632`). The stage must be `VK_SHADER_STAGE_COMPUTE_BIT` *(spec, VUID-VkComputePipelineCreateInfo-stage-00701)*, and a chained `VkPipelineCreationFeedbackCreateInfo` has a stage feedback count of 0 or 1 *(spec, VUID-VkComputePipelineCreateInfo-pipelineStageCreationFeedbackCount-06566)*. `ComputePassSpecification` stays empty; compute has no fixed state. Today the compute overload takes only the specification and the pass (`VkPipelineCompiler.hpp:62-65`), so it gains the artifact and feedback parameters, and the `compile` switch passes them on (`VkPipelineCompiler.cpp:42-59`). |
| `Accel.Compile` output | A `PipelineArtifact` with one stage, `InterfaceDesc.workgroupSize`, the layout record and spec constants. `VkPassBuilder::build` picks the class from the requested kind, and `makeSpec` in `VkPipelineBackend.cpp:210-214` attaches the pass specification of that kind. The kind reaches both through a new `BackendRequest::kind` (section 10); today the request has no kind (`src/Engine.Accel.Pipeline/PipelineBackend.hpp:22-32`) and the cache writes `PipelineKind::eGraphics` in both places that build a key (`src/Engine.Accel.Storage/Cache/PipelineCache.cpp:137`, `:171`). |
| Render graph | Pass kind `eCompute` (exists). The body records `DispatchRCmd` or `DispatchIndirectRCmd` (`src/Engine.Graphics.Render.Command/Commands/Dynamic.hpp:11-35`) through `RenderCommandBuffer::dispatch` and `dispatchIndirect` (`RenderCommandBuffer.hpp:216`, `:218`); the translator already binds a `ComputePipeline` and records `vkCmdDispatch` and `vkCmdDispatchIndirect` (`src/Engine.Driver.Vulkan/VkRCmdTranslator.cpp:203-209`, `:418-430`, `:432-444`). Storage reads and writes come from the interface; indirect argument buffers are hand-declared with `Access::eIndirectRead`. `AccelCommandBuffer::bindPipeline(ComputePipeline)` already binds at the compute bind point and asserts non-null handles (`src/Engine.Accel.Command/CommandBuffer.cpp:90-98`). **Gap (reviewer call):** `DispatchIndirectRCmd` takes a `vk::Buffer`, but `PassContext` gives a body no buffer of a declared resource (`src/Engine.Graphics.RenderGraph.Device/PassContext.hpp:52-87`); `FrameState::resource(handle)` has it (`FrameState.hpp:80`, `DeviceSizeQuery.hpp:68-75`). Plan 1 adds one accessor on `PassContext` that returns the buffer and size of a buffer the pass declared. The argument buffer needs the indirect-buffer usage and an offset that is a multiple of 4 *(spec, VUID-vkCmdDispatchIndirect-buffer-02709, -offset-02710)*, and offset plus `sizeof(VkDispatchIndirectCommand)` must fit the buffer *(spec, VUID-vkCmdDispatchIndirect-offset-00407)*. The existing GPU tests cover the graph, barrier and translator side with hand-made Vulkan compute pipelines (`src/Engine.Graphics.Gpu.Test/Test/ExecutorTest.cpp:192-292`, `CommandTest.cpp:299-320`); the part that is missing is the pipeline from the cache. |

### 5.2 Mesh (task optional)

*Amended 2026-12-10 (owner): mesh + task is not a micropolygon prerequisite. It stays a pipeline kind in the minimum spec for non-cluster consumers (procedural geometry, strands, particles) and as the measured hardware-path option against a vertex shader (RDNA3, Ada). See [micropolygon position](../micropolygon/research.md#frame-architecture-position-2026-12-10).*

| Layer | What |
|---|---|
| `Accel.Pipeline` | `MeshPipeline` and `VkMeshPipeline` exist as stubs (`MeshPipeline.hpp`, `VkMeshPipeline.hpp`). They get the same members as the graphics pair. `VkMeshPipeline` must derive through `InheritMeta` like the other `Vk*` classes, or the translator's type switch cannot see it (`VkMeshPipeline.hpp:12-13` derives `MeshPipeline` directly). |
| `Driver.Vulkan` creation | A `VkGraphicsPipelineCreateInfo` with task (optional), mesh and fragment stages, no vertex input and no input assembly state: `pVertexInputState` and `pInputAssemblyState` are "ignored if the pipeline includes a mesh shader stage" *(spec, pipelines chapter)*. Raster, depth, blend and rendering formats come from `FixedState` as for graphics. The artifact check: two or three stages, `[eTask,] eMesh, eFragment`. The device limits of [accel-lang 9.8](accel-lang-design.md#98-interface-and-stage-contracts) (output counts, workgroup sizes, payload size, output memory) are checked at creation; a failure is a diagnostic and a null pipeline. |
| `Accel.Compile` output | An artifact with `flags = [eTask,] eMesh, eFragment`, `InterfaceDesc.meshOutput` and `payloadSize` (B2), no `vertexInput`. The stage chain check of B2 runs before. |
| Render graph | Pass kind `eGraphics`. New render commands `DrawMeshTasksRCmd`, `DrawMeshTasksIndirectRCmd` and `DrawMeshTasksIndirectCountRCmd` map to `vkCmdDrawMeshTasksEXT`, `...IndirectEXT` and `...IndirectCountEXT` *(spec: all three are in `vk.xml`, allowed only inside a render pass instance)*. **Gap:** barrier derivation gives a graphics pass only vertex and fragment shader stages (`src/Engine.Graphics.RenderGraph/Compile/Barriers.cpp:107-109`). A storage read in a task or mesh shader would get no wait. W12.3 adds `eTaskShaderEXT` and `eMeshShaderEXT` when the pass's pipeline kind is mesh. |

The pipeline library split of [cache 4.2](pipeline-cache-design.md#42-pipeline-library-design-now-build-after-measurement) applies: task and mesh form the pre-raster part, with no vertex-input part *(from knowledge, not verified)*.

### 5.3 Ray query (a feature, not a kind)

Ray query runs inside compute, graphics and mesh pipelines ([accel-lang 10.8](accel-lang-design.md#108-seam-to-w123-and-w194)).

| Layer | What |
|---|---|
| `Accel.Pipeline` | `BindType` gains `eAccelerationStructure` (`src/Engine.Accel.Pipeline/Bind/BindLayout.hpp:10-16`). |
| `Driver.Vulkan` creation | The descriptor set layout writes `VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR` for that type. The descriptor writer writes it through a `VkWriteDescriptorSetAccelerationStructureKHR` in the `pNext` chain of the write *(spec, descriptor sets chapter)*. |
| `Accel.Compile` output | `bindTypeOfClass` (`src/Engine.Accel.Pipeline/PipelineArtifact.hpp:79-87`) maps `BindClass::eAccelerationStructure` to the new type instead of falling back to a uniform buffer. Accel-lang 10.8 item 1 names it `bindTypeOf` in `Stage/StageIr.cpp`; W13.2 moved and renamed it. The artifact loader accepts the new type and drops the `shortcut` row of [cache A](pipeline-cache-design.md#a-what-the-builders-consume-and-the-artifact-field-for-each); `cacheFormatVersion` (5 today, `src/Engine.Accel.Compile/Cache/CacheFile.hpp:10`) and `accelToolchainVersion` are bumped. |
| Render graph | A pass reads the TLAS with `Access::eAccelRead`. Section 9 covers the resource kind. |

### 5.4 Multi-module room

`PipelineArtifact` already holds `stages[]`, `flags[]` and `interfaces[]` per stage, one module each. **Proposal:** add `PipelineKind kind` to the artifact, checked by the loader against the stage flags. W12.4 adds a shader-group record for ray tracing beside `stages[]`. Nothing in W12.1 assumes one module per pipeline. Work graphs, when they come, take the same shape with a node record.

## 6. Pipeline request contract and material seam

Today the graph builds `PassPipelineDesc { effect, specialisation, state, fallback }` (`src/Engine.Graphics.RenderGraph/Compile/PipelineDesc.hpp:24-31`). **Proposal:**

```cpp
struct PassPipelineDesc {
	EffectRef effect;                   // the block stage template; name kept (ruling 22)
	Specialisation specialisation;
	accel::FixedState state;            // empty for compute
	Opt<PipelineHandle> fallback = None;
	accel::PipelineKind kind = accel::PipelineKind::eGraphics;   // derived, never authored
	Opt<MaterialFunctionSetRef> material = None;   // seam: filled by W16.9, see the note below
	// Deferred (ruling 18): bool indirectBindable, set by a pass that executes through DGC
};
```

The new fields come after the existing four **(reviewer call)**: the three places that build the struct use positional initialisers (`src/Engine.Graphics.RenderGraph.Renderer/GraphRenderer.cpp:105-108`, `src/Engine.Graphics.RenderGraph.Device/PassContext.cpp:55`, `:63`), and the field keeps the name `effect` because ruling 22 keeps the effect naming.

- **Who sets `kind`.** For engine passes, the graph compile derives it from the entry kinds of the block's effect: a compute entry gives `eCompute`; task or mesh plus fragment gives `eMesh`; vertex through fragment gives `eGraphics`. Any other mix is a diagnostic. `EntryKind` and `StageFlagBits` have no task or mesh value today (`src/Engine.Accel.Lang/Ir/Module.hpp:11-18`, `src/Engine.Accel.Effect/Stage/StageFlags.hpp:8-17`); W11.5 B2 adds them. So plan 1 derives only `eCompute` and `eGraphics`, and plan 2 adds the `eMesh` rule **(reviewer call)**. The stage flags are readable without a compile: `AccelerationEffect::getStages()` and `Stage::getFlagBits()` (`src/Engine.Accel.Effect/AccelerationEffect.hpp:45`, `Stage/Stage.hpp:32`). So one function next to the enum in `Accel.Effect` derives the kind, and all three build sites call it **(reviewer call)**. For materials, W16.1's analysis derives it from domain, closures and coverage, deformation tier, geometry source and the consuming pass (ruling 3). A block builder has no method to set the kind.
- **Linking.** `Accel.Compile` merges the block template with the material function set when one is present. Without one, it compiles the block as today. The composed source is what `VariantKey` hashes, so one material in several passes yields one key and one pipeline per pass.
- **Who reads the new fields (reviewer call, from the code).** `PipelineCache::request` (`PipelineCache.cpp:82`) copies `kind` into the `PipelineStateKey` (both places, `:137` and `:171`) and into every `BackendRequest` it builds (`:153` from the request; `:402` and `:501` from `entry_.key.kind`). `indirectBindable` takes the same path later (Deferred). The cache's `PreKey` holds effect and state only (`:86`); it needs no kind in Plan 1 because the kind follows from the effect, and gains it when W16.1 lets one effect yield two kinds. `EffectRef` stays `smr<const accel::AccelerationEffect>` (`src/Engine.Graphics.RenderGraph/Declare/Declaration.hpp:72`). The field is not renamed (ruling 22).
- **Seam.** `MaterialFunctionSetRef` is declared as an empty type in `Accel.Effect` with no producer. It is not part of the key or the `PreKey` until W16.1 gives it content. W16.1 gives it content. Engine passes never set it. *(2026-12-27: W16.9 gave the type content, and it is now part of the shader key and the `PreKey`; engine passes still do not set it. See [material functions](../../systems/accel/compiler.md#material-functions-w169).)*

## 7. Dispatch model

### 7.1 Mapping

| Case | Vulkan command | Graph pass shape | Barrier between producer and consumer |
|---|---|---|---|
| (a) known order and sizes | `vkCmdDispatch` | one `eCompute` pass; sizes from the body | storage write to storage read, compute to compute |
| (b1) dynamic group counts | `vkCmdDispatchIndirect`; mesh: `vkCmdDrawMeshTasksIndirectEXT` | producer pass writes `VkDispatchIndirectCommand` into a buffer; consumer declares `.reads(args, eIndirectRead)` | shader write to `DRAW_INDIRECT` stage, `INDIRECT_COMMAND_READ` access (`Barriers.cpp:141-143`, `:192-194`); `INDIRECT_COMMAND_READ` is "read access to command data read from indirect buffers as part of an indirect drawing or dispatch command" and "occurs in the `VK_PIPELINE_STAGE_2_DRAW_INDIRECT_BIT` pipeline stage" *(spec, synchronization chapter)* |
| (b2) dynamic dispatch count. **Deferred (owner, 2026-12-08)** | DGC execute with a `DISPATCH` token and `sequenceCountAddress`; mesh: `vkCmdDrawMeshTasksIndirectCountEXT` | producer writes sequences and a count; consumer executes with a recorded cap | as (b1) plus the preprocess bits for the sequence and count buffers (8.4) |
| (b3) dynamic sub-routing. **Deferred (owner, 2026-12-08)** | DGC execute with `EXECUTION_SET`, `PUSH_CONSTANT`, `DISPATCH` tokens | binning pass writes one sequence per (pipeline, work list); consumer executes over an execution set | as (b2) |
| (c1) loop in one workgroup | `vkCmdDispatch` or indirect | one pass; the loop and its stack live in workgroup memory | none inside; `barrier()` inside the shader |
| (c2) barrier chain, round count from known sizes | one dispatch per round: direct when the CPU knows the round's size, indirect when the previous round writes it **(reviewer call)** | a repeat group of passes over a ping-pong buffer pair | graph barrier per round |
| (c3) persistent threads. Not in Plan 1 or 2; waits for a consumer (section 16) | one `vkCmdDispatch` with at most the resident group count | one pass, flagged `.persistent()` | none inside; atomics on a work queue |

Plan 1 builds rows (a), (b1) for compute, (c1) and (c2); the mesh commands of (b1) and (b2) are Plan 2 and later. *Amended 2026-12-10: the micropolygon hardware path starts as indirect draws with a vertex shader, so it needs only compute and indirect draws.*

The DGC facts used here (Deferred with (b2) and (b3)): the sequence count is `min(maxSequenceCount, *sequenceCountAddress)` when the address is set; `maxSequenceCount` is the exact count otherwise *(DGC proposal)*. That is the "recorded cap" of ruling 4: the CPU records a bound, the GPU decides how many run, and sequences past the count do not run. `maxSequenceCount` must not be zero and must not exceed `maxIndirectSequenceCount` or the count the preprocess size was queried with *(spec, VUID-VkGeneratedCommandsInfoEXT-maxSequenceCount-10246, -11067)*.

There is no `vkCmdDispatchIndirectCount`, core or extension *(spec: `vk.xml` has no such command)* (ruling 4). A (b2) case that runs one pipeline can also be one indirect dispatch over a flattened group range, where the shader maps its group id to a work item. W15.8 measures, W15.4 decides, where both apply.

### 7.2 Multi-round work

- **DGC cannot chain dependent rounds** (kept as the reason DGC is no shortcut here; DGC itself is Deferred). The token types are execution set, push constant, sequence index, index and vertex buffer, draws, mesh draws, their count forms, `DISPATCH` and `TRACE_RAYS2`; `vk.xml` adds `PUSH_DATA` and `PUSH_DATA_SEQUENCE_INDEX` for descriptor heaps *(spec)*. None is a barrier, and the proposal says "No additional state changes are permitted" *(DGC proposal, issue 5.2)*. With `UNORDERED_SEQUENCES`, sequences "may be processed in any order" *(DGC proposal)*. Each dependent round is therefore its own execute or dispatch, with a graph barrier between rounds.
- **(c1) is the default** for recursive subdivision with bounded local state (REYES patches): no inter-round barrier, no round count on the CPU. Workgroup scratch reuse across phases is W11.5 B7.
- **(c2)** fits algorithms whose round count follows from sizes the CPU knows: scans, sorts, mip chains (`log2` of a known extent). The ping-pong pair is two buffer resources with write versions ([render graph 4a](../render-graph-gpu-driven/render-graph-v2-design.md#4a-vocabulary-additions-from-the-review-2026-11-25-proposal)); round `i` reads version `i` and writes the other buffer. The built API is `GroupBuilder::repeat(count, fn)` with `pingPong` resources (`src/Engine.Graphics.RenderGraph/Declare/GroupBuilder.hpp:95`, `:116`); `repeat` unrolls when it is declared, so the count is fixed per declaration. The existing tests use it with images only (`src/Engine.Graphics.RenderGraph.Test/DeclareTest.cpp:91-94`); Plan 1 adds the buffer case with compute passes (section 12). A round whose size the CPU knows dispatches direct. A round that reads its group count from the previous round's output dispatches indirect, and an empty round then costs one zero-size dispatch and one barrier. In the first version (c2) is allowed only where the round count follows from known sizes (ruling 13). Data-dependent depth uses (c1).
- **Later option, not designed now (ruling 13):** an adaptive-maximum chain. The CPU records a cap sized from read-back of earlier frames; the tail rounds have zero size; work that overflows the cap goes to the next frame. Data-dependent chains are not ruled out; the owner says it depends on use case and system.
- **(c3)** is opt-in per pass. Vulkan gives no forward-progress guarantee between workgroups *(from knowledge, not verified)*, so a spin-wait on another workgroup can hang the GPU. **Proposal:** `.persistent()` on the pass is required; the group count is at most the resident count the builder measures per vendor; every work-queue loop in the shader has an iteration bound; the harness runs the pass on both minimum-spec vendors before it ships.

### 7.3 Vector UI as the reference case

**Deferred (owner, 2026-12-08, ruling 18), and superseded as the UI plan.** The owner input on [vector UI W42.4](../vector-ui-uikit/work.md) (2026-12-08) makes the UI compute backend one uber-shader fed by binned tiles, sorted by shape type and instance group; it needs no DGC. The routing below stays as a deferred option. Of the three steps, only the bin pass (a) and the indirect dispatch of step 3 use what Plan 1 builds.

The UI renderer's tiled backend (`Engine.Canvas.Render.Tiled`, [vector UI work](../vector-ui-uikit/work.md)) was the first consumer thought to need (b1) and (b3) together:

1. **Bin** (a): one dispatch over the shape list writes, per shape type, a tile list and a `VkDispatchIndirectCommand`, and one DGC sequence per non-empty shape type.
2. **Fine raster** (b3): one DGC execute over an execution set holding one pipeline per shape type (fill, stroke, SDF text, gradient, image). The push constant carries the tile list offset.
3. **Without DGC** (the W15.8 comparison): one `vkCmdDispatchIndirect` per shape type, each with a zero count when that type has no tiles.

The UI target is not multiview. The proposal says "the view mask of an active rendering pass must be zero" for a DGC execute *(DGC proposal)*; the specification narrows it to executes that use an execution set *(spec, VUID-vkCmdExecuteGeneratedCommandsEXT-None-11062)*. A compute execute records outside any rendering scope (8.5), so the rule only matters for later DGC draws.

All pipelines of one set must have the same shader stages and identical static and dynamic state *(spec, VUID-vkUpdateIndirectExecutionSetPipelineEXT-initialPipeline-11152, -None-11040)*. Five compute pipelines meet that.

### 7.4 Workgroup size (owner, 2026-12-08)

A shader whose best local size depends on data or device gets several variants. Each variant sets `local_size` from a specialisation constant, so each has its own `VariantKey`. An execution set can hold the variants, and the producer pass picks the slot per sequence (Deferred with DGC, ruling 18; without it the pass picks a variant on the CPU). This needs `local_size` from a specialisation constant in ASL (`LocalSizeId` in SPIR-V). Vulkan accepts `LocalSizeId` only when the `maintenance4` feature is enabled *(spec, VUID-RuntimeSpirv-LocalSizeId-06434)*. The engine does not enable it today: device creation sets only `synchronization2` and `dynamicRendering` of the 1.3 features (`src/Engine.Graphics/Device/Device.cpp:275-277`). Plan 1 enables `maintenance4` (ruling 19; section 11). A `WorkgroupSize`-decorated specialisation constant is the other form the specification accepts *(spec, VUID-StandaloneSpirv-None-10685)*; B10 picks the form. It is W11.5 item B10; the first consumer is the UI renderer (ruling 16).

**Size policy (owner).** Either the author fixes the size because the work needs it, or the engine computes it from:

- device properties (subgroup size, limits);
- system signals;
- the measured occupancy of the compiled shader (VGPR and SGPR pressure, shared memory).

The owner's measured experience: a workgroup larger than the occupancy allows forces extra synchronisation in the ISA. Shrinking the workgroup to what fits lets the driver drop those barriers.

**(designer call)** A workgroup always runs on one CU or WGP. The barrier in question is the inter-wave barrier (`s_barrier`) between the waves of one workgroup. It is dropped when the workgroup fits in one wave. The second effect is occupancy granularity: how many workgroups fit per CU given registers and LDS *(from knowledge, not verified)*.

**(designer call)** The occupancy input comes from the W11.7 ISA measurement loop or from `VK_KHR_pipeline_executable_properties` statistics. The extension and `VkPipelineExecutableStatisticKHR` exist *(spec, `vk.xml`)*; which statistics a driver reports is not specified *(from knowledge, not verified)*.

The policy is designed in W11.5 with W11.7. W12.1 only carries the chosen size as a specialisation value in the variant key. Plan 1 writes no code for this section beyond the `maintenance4` enable: until B10 exists, `local_size` is a literal in the source (`InterfaceDesc.workgroupSize`, `src/Engine.Accel.Lang/Ir/Interface.hpp:59`) and is part of the module the key already hashes. *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).*

## 8. Device-generated commands

**Deferred (owner, 2026-12-08, ruling 18).** This whole section is kept as the design for a later plan; Plan 1 writes no DGC code. Evidence: AMD RX 9070 XT, driver 2.0.416, reports the extension but empty `supportedIndirectCommandsShaderStagesPipelineBinding` and `...ShaderBinding`; Ada not checked. Where this section says "W12.2" or "W12.1" builds something, read "the later DGC plan"; where it says "the section 12 tests", read the two Deferred DGC tests.

### 8.1 Indirect-bindable pipelines

- **Flag.** A pipeline in an execution set must be created with `VK_PIPELINE_CREATE_2_INDIRECT_BINDABLE_BIT_EXT` *(DGC proposal; spec, VUID-VkIndirectExecutionSetPipelineInfoEXT-initialPipeline-11153, VUID-VkWriteIndirectExecutionSetPipelineEXT-pipeline-11027)*. `BackendRequest` gains `bool indirectBindable`; `linkVk` chains `VkPipelineCreateFlags2CreateInfoKHR` when it is set. That structure comes with `VK_KHR_maintenance5` (also Vulkan 1.4 and `VK_KHR_extended_flags`) *(spec, `vk.xml`)*. A set may also hold shader objects (`VK_EXT_shader_object`, `VK_SHADER_CREATE_INDIRECT_BINDABLE_BIT_EXT`) *(DGC proposal)*; the engine uses pipelines only (ruling 2).
- **Layout.** The layout of every pipeline written into a set must be compatible with the initial pipeline's layout *(spec, VUID-vkUpdateIndirectExecutionSetPipelineEXT-None-11039)*, and "No pipeline state may be changed" across sequences *(DGC proposal, issue 5.3)*. The initial pipeline must not use dynamic uniform or storage buffer descriptors *(spec, VUID-VkIndirectExecutionSetPipelineInfoEXT-initialPipeline-11019)*, so the contract layout has none. **Decided (owner, 2026-12-08):** W12.2 defines the shared layout of indirect-bindable pipelines as a named contract and fills it with a test-only layout for now. W15.1 replaces the content with the bindless set (`BindlessSet`) plus one push-constant block of fixed size. The layout pass rejects an indirect-bindable request whose interface needs any other binding, with a diagnostic naming the binding. All pipelines in one set then share the layout by construction.
- **Test-only content (reviewer call).** The contract is one constant in `Accel.Pipeline` that lists the allowed bindings and the push-constant block. Until W15.1 it holds what the section 12 tests need: one storage buffer in set 0 and one 16-byte push-constant block for the compute stage. The name and the exact fields are the builder's.
- **Stages.** `supportedIndirectCommandsShaderStagesPipelineBinding` gives the stages usable in pipeline execution sets *(DGC proposal)*. Every stage of a pipeline in a set must be in that mask; a compute pipeline needs the compute bit, a graphics or mesh pipeline needs the fragment bit plus its own stages *(spec, VUID-VkWriteIndirectExecutionSetPipelineEXT-pipeline-11030, VUID-VkIndirectExecutionSetPipelineInfoEXT-supportedIndirectCommandsShaderStagesPipelineBinding-11015, -11016)*. The extension alone guarantees no bit. The Windows reports on vulkan.gpuinfo.org (read 2026-12-08 through an automated summary; vendor per value not read) show the values 0 (83 reports), 32 = compute only (12), 63 (1), 255 = with task and mesh (131) and 0x7FFFFFFF (54). So the gate checks the compute bit, not only the extension: the DGC tests skip without it now, and the startup check requires it after W15.0 **(reviewer call; see the owner note in section 14)**. Whether both minimum-spec vendors report compute, mesh and task there is not verified; until it is, DGC routing of mesh pipelines is not designed in.

### 8.2 Indirect execution set

**Proposal:** `IndirectExecutionSet` in `Accel.Pipeline` (neutral: a slot table of `PipelineHandle`s plus a generation counter) and `VkIndirectExecutionSet` in `Driver.Vulkan` (the `VkIndirectExecutionSetEXT` and its commands layout).

- **Owner.** A compiled graph owns one set per DGC pass. The pass declares its slots in order (`.executionSet({ handleA, handleB, ... })`); the order is the slot index the producer shader writes.
- **Create.** A set is created with an initial pipeline, which takes slot 0. Later pipelines are validated against it, and its state is used "even if it is removed from the set" *(DGC proposal)*. `maxPipelineCount` is the declared slot count and must lie between 1 and `maxIndirectPipelineCount` *(spec, VUID-VkIndirectExecutionSetPipelineInfoEXT-maxPipelineCount-11018)*. An execute with an execution-set token needs "the initial shader state" of the set bound on the command buffer *(spec, VUID-vkCmdExecuteGeneratedCommandsEXT-indirectCommandsLayout-11053)*. So the translator binds the initial pipeline before the execute, and the set keeps a reference to it for its whole life, also after slot 0 is swapped **(reviewer call)**. The set is created when slot 0 resolves to a ready pipeline; until then the pass is skipped and counted, as for any pass without a pipeline (Q13.3).
- **Unready slots.** A slot whose variant is not ready holds its fallback (the uber shader, W16.1) when the fallback is ready. A slot with no ready pipeline at all keeps the pass skipped, because the GPU may select any slot and an empty slot is undefined *(from knowledge, not verified)*.
- **Update on swap.** When `resolve(handle)` of a slot returns a different pipeline than the set holds (uber to specialised variant, cache 5.2), the set queues a write. `vkUpdateIndirectExecutionSetPipelineEXT` may update a set in flight only for slot indices not in use *(DGC proposal)*: the index "must not be referenced by submitted command buffers" *(spec, VUID-VkWriteIndirectExecutionSetPipelineEXT-index-11029)*. **Proposal:** the set records the timeline value of the last submit that used it; queued writes are applied before recording once that value is reached. With one frame slot per target (render graph 9.1) that is the next frame. The old pipeline stays alive until the write is applied, which the cache's reference counting already ensures (cache 7).
- **Destroy.** With the compiled graph, after the timeline value of its last use.

### 8.3 Preprocess buffer

- The size comes from `vkGetGeneratedCommandsMemoryRequirementsEXT` for (execution set, commands layout, `maxSequenceCount`, `maxDrawCount`). "If the size returned is zero, the preprocessing step can be skipped for this layout"; with a non-zero size the preprocess address must be set *(spec, VUID-VkGeneratedCommandsInfoEXT-preprocessAddress-11063)*.
- After any set update the requirement must be queried again for commands that use the changed state *(DGC proposal)*. **Proposal:** the requirement is cached per set generation; a change re-queries it on the host before recording.
- **Proposal:** the preprocess buffer is a transient graph buffer whose size rule reads the cached requirement. The content is opaque and must not be copied or reused across executes without barriers *(DGC proposal)*. One execute needs its own buffer: its contents "must not have been previously used to record another `vkCmdExecuteGeneratedCommandsEXT`" *(spec, VUID-vkCmdExecuteGeneratedCommandsEXT-preprocessAddress-11142)*. The buffer needs `VK_BUFFER_USAGE_2_PREPROCESS_BUFFER_BIT_EXT` *(spec, -preprocessAddress-11069)*, a `VkBufferUsageFlags2` bit, and is passed by device address. The sequence and count buffers need the indirect-buffer usage and are passed by device address too *(spec, -indirectAddress-12407, -sequenceCountAddress-11072)*. So graph buffers used here need device-address usage and `bufferDeviceAddress` enabled (section 11).
- **No explicit preprocess in W12.1.** Without a separate preprocess step, synchronisation is automatic *(DGC proposal)*. An explicit `vkCmdPreprocessGeneratedCommandsEXT` needs the new `COMMAND_PREPROCESS` stage and access bits *(DGC proposal)* and identical bound state in a state command buffer. It waits for a measurement in W15.8, decided in W15.4.

### 8.4 Graph declaration

```cpp
b_.pass<UiFineRaster>("ui::fine")
	.kind(PassKind::eCompute)
	.executionSet({ fill, stroke, sdfText, gradient, image })
	.reads(sequences, Access::eIndirectRead)
	.reads(sequenceCount, Access::eIndirectRead)
	.generatedCommands(maxSequences);        // recorded cap, a size rule like buffer sizes
```

The executor adds the preprocess buffer. The body records `ExecuteGeneratedCommandsRCmd`. **Barrier bits (reviewer call, from the specification).** The specification defines `COMMAND_PREPROCESS_READ` only for "buffer inputs to `vkCmdPreprocessGeneratedCommandsEXT`", in the `COMMAND_PREPROCESS` stage, and says the `DRAW_INDIRECT` stage "also includes reading commands written by `vkCmdPreprocessGeneratedCommandsEXT`" *(spec, synchronization chapter)*. It does not name the access of an execute that preprocesses implicitly. So the graph uses the superset:

| Buffer | Stage | Access |
|---|---|---|
| sequences, sequence count | `DRAW_INDIRECT` and `COMMAND_PREPROCESS` | `INDIRECT_COMMAND_READ` and `COMMAND_PREPROCESS_READ` |
| preprocess buffer | `COMMAND_PREPROCESS` | `COMMAND_PREPROCESS_READ` and `COMMAND_PREPROCESS_WRITE` *(DGC proposal: recycled memory "must be synchronized using barriers" with these bits)* |

The preprocess bits are valid only with DGC enabled, so they are not added to every `eIndirectRead`. A pass that calls `.generatedCommands(...)` widens `eIndirectRead` on its declared buffers; the preprocess buffer gets its bits from the executor. `Access` is a `u16` with two free bits (`Vocabulary/Access.hpp:8-23`), so a new access value is possible but not needed.

### 8.5 Rendering scope (designer call)

A dispatch "must be called outside of a render pass instance" *(spec, dispatch common valid usage, VUID -None-10672; the only exception is the per-tile execution model of `VK_QCOM_tile_shading`, which is why `vk.xml` lists `renderpass="both"`)*. Dynamic rendering starts a render pass instance, so the rule holds there too. A DGC execute without a draw token "must not be called inside a render pass instance", and one with a draw token must be inside *(spec, VUID-vkCmdExecuteGeneratedCommandsEXT-indirectCommandsLayout-12202, -10769)*. So compute DGC sequences record outside any rendering scope, like every dispatch, and go through the existing compute translator path. DGC mesh-task draws record inside a rendering scope like other draws. Dynamic rendering stays; no legacy render pass objects.

## 9. Acceleration-structure resource kind

Plan 2 (W12.3). Nothing here is built in Plan 1.

The vocabulary exists: `ResourceKind::eAccelerationStructure` and `AccelDesc { topLevel, maxInstances }` (`src/Engine.Graphics.RenderGraph/Vocabulary/ResourceDesc.hpp:11-16`, `:120-125`), and `Access::eAccelBuild`, `eAccelRead`, `eAccelBuildInput` (`Vocabulary/Access.hpp:19-22`). Barrier derivation already maps them: build and build input to the acceleration-structure build stage, read to the shader stage of the pass, build writes to `ACCELERATION_STRUCTURE_WRITE`, and build input of a structure to `ACCELERATION_STRUCTURE_READ` (`Compile/Barriers.cpp:145-147`, `:196-206`, `:337-341`). Tests exist (`BarrierTest.cpp:263`, `NextGenFixtureTest.cpp:237`).

These bits match the specification: source and destination structures are synchronised in the `ACCELERATION_STRUCTURE_BUILD` stage with `ACCELERATION_STRUCTURE_READ` or `_WRITE`, other build input buffers with `SHADER_READ` in that stage, and a structure read with a shader stage is valid when `rayQuery` is enabled *(spec, acceleration structures chapter; access-mask valid usage)*. One gap: scratch buffers need `ACCELERATION_STRUCTURE_READ | ACCELERATION_STRUCTURE_WRITE` in the build stage *(spec)*, and `eAccelBuild` gives only the write bit (`Barriers.cpp:201-203`). Plan 2 fixes that for buffers declared with `eAccelBuild` **(reviewer call)**.

W12.1 adds:

- **Import.** An imported acceleration structure is bound per frame through the import map, like an imported buffer, with its identity and device address. The executor checks it against `AccelDesc.topLevel`.
- **Build access in a pass.** A pass with `.writes(as, eAccelBuild)` records `vkCmdBuildAccelerationStructuresKHR` through a new render command. The command is allowed only outside a render pass instance *(spec, `vk.xml`)*, so the pass is not a graphics pass. The scratch buffer is a transient graph buffer with storage and device-address usage *(from knowledge, not verified)*.
- **Read access.** `eAccelRead` makes the TLAS a descriptor of type acceleration structure for the pass's pipeline (5.3).
- **Static builder for the harness.** One BLAS per triangle list or AABB list, one TLAS over them, built once on the host's command buffer before the test, no update, no compaction. It lives in the GPU test bundle, not in an engine bundle, so no engine code depends on it.

**Decided (owner, 2026-12-08):** W12.1 imports only. W15.1 adds graph-owned allocation.

## 10. Cache integration

- **Key, Plan 1.** `kind` is already a key field, already hashed and already written to the key bytes (`src/Engine.Accel.Storage/Cache/PipelineStateKey.hpp:22`, `PipelineStateKey.cpp:13-17`, `:31-33`). What is wrong today is its value: the cache writes `eGraphics` at `PipelineCache.cpp:137` and `:171`. Plan 1 writes the requested kind there, and `kind` gains `eWorkGraph`. The key bytes keep their layout. The enum itself must move: it is declared in `Accel.Storage` (`PipelineStateKey.hpp:10-15`), but `BackendRequest` and `PipelineArtifact` are in `Accel.Pipeline` and `PassPipelineDesc` is in `Graphics.RenderGraph`, and `Accel.Storage` depends on both (`src/Engine.Accel.Storage/CMakeLists.txt`). It moves to `Accel.Effect`, next to `FixedState` (`src/Engine.Accel.Effect/FixedState.hpp:65`), which all three already import **(reviewer call)**.
- **Key, Deferred (ruling 18).** `PipelineStateKey` gains `bool indirectBindable` next to `kind`. It is a key bit, not always on (ruling 15). It enters `writeKeyBytes` at its declared width and `PipelineStateKeyHash`; `cacheFormatVersion` is bumped then. An indirect-bindable pipeline is a different driver object, so it is a different T0b and T1b entry *(from knowledge, not verified that the flag changes the driver blob)*.
- **Artifact.** `PipelineArtifact` gains `kind` (5.4); this changes the stored artifact, so Plan 1 bumps `cacheFormatVersion` from 5 (`src/Engine.Accel.Compile/Cache/CacheFile.hpp:10`); `accelToolchainVersion` (`src/Engine.Accel.Lang/Ir/Toolchain.hpp:9`) stays, because no compile output changes. For compute: no `vertexInput`, one stage. `isValidArtifact` already lets an empty `vertexInput` pass and checks attributes only against a vertex stage (`src/Engine.Accel.Pipeline/PipelineArtifact.cpp:120-140`); Plan 1 adds the rule that `kind` agrees with the flags (compute: exactly one stage, flag `eCompute`). For mesh: no `vertexInput`, `meshOutput` and `payloadSize` from the interface. The loader rules of [cache C](pipeline-cache-design.md#c-format-version-2-and-loader-rules) gain the stage shape per kind.
- **Backend.** `BackendRequest` gains `PipelineKind kind` (Plan 1) and `bool indirectBindable` (Deferred). `VkPipelineBackend::create` and `shaderKeyOf` both go through `makeSpec` and `VkPassBuilder::build` (`VkPipelineBackend.cpp:72-104`), so both pick the specification and the pipeline class from `request_.kind`, not from a guess. The signature of `shaderKeyOf` is unchanged. `VkPipelineBackend.cpp` includes only the graphics specification today (`:10`). The test backend of `PipelineCacheTest.cpp` (`:32`) records the kind it is asked for. How the kind reaches `VkPassBuilder::build` (a parameter, or the pass specification type) is the builder's.
- **Swap.** Unchanged for direct use: `resolve(handle)` per frame. For DGC: section 8.2 (Deferred).
- **Fallback layout (Deferred, ruling 18).** Cache 5.2 lets a fallback's `BindLayout` differ from its variant's. For indirect-bindable entries it cannot differ, because the fixed layout of 8.1 applies to both.

## 11. Device features

**Decided (owner, 2026-12-08, ruling 10, narrowed by ruling 24).** Feature gates stay narrow: a feature or extension is enabled only in the change that adds its first user and test; hard requirements and optional enables are separate, deliberate choices. The hard startup requirement (ruling 6 for the ray-query set; Q12.3 for DGC; Q12.2 for mesh) switches on with W15.0's acceptance. Today `Device.cpp` enables only swapchain, multiview and separate depth-stencil layouts (`src/Engine.Graphics/Device/Device.cpp:21-31`).

**Plan 1 gate (ruling 24).** Plan 1 enables `maintenance4` (core 1.3, required, no presence check) and keeps a one-field feature record on `Device`. It enables no optional extension and has no per-test skip helper. Mesh shader, acceleration structure with deferred host operations, ray query and the skip helper move to Plan 2 (W12.3) with their tests; DGC and maintenance5 stay Deferred (ruling 18). The rows below describe the later optional enables and are the Plan 2 design. What the builder meets in `Device.cpp`: *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).*

- `deviceExtensions` (`:21-31`) is a list of required extensions: `supportsExtensions` rejects a device that lacks one (`:70-80`). The optional extensions need a second list that is filtered by what the device reports and appended at creation (`:257-260`).
- The 1.2 and 1.3 feature structs are filled with fixed values and chained by hand (`:267-281`), and all supported 1.0 features are passed as they are (`:246`, `:251`). The optional feature structs join that chain only when their extension is enabled.
- `maintenance4` is set next to `synchronization2` and `dynamicRendering` (`:275-277`) without a presence check, and joins `supportsGraphFeatures` (`:83-95`): it is a required feature of Vulkan 1.3 *(spec, `vk.xml`: `maintenance4` is in the feature list of `VK_VERSION_1_3`)*, and the engine already rejects devices below 1.3 (`:85`).
- The record lives on `Device` so the harness can read it (Plan 1: one field, `maintenance4`). From Plan 2 a test skips with `GTEST_SKIP() << reason`, as `Harness/GpuTest.cpp:33` already does for a missing validation layer.

The rows below are enabled by the change that first uses them (ruling 24); only `maintenance4` is Plan 1. *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).*

| Extension | Features | For |
|---|---|---|
| `VK_EXT_mesh_shader` | `taskShader`, `meshShader` | mesh kind; depends on SPIR-V 1.4 or Vulkan 1.2 *(spec, `vk.xml`)* |
| `VK_KHR_acceleration_structure` | `accelerationStructure` | AS resource kind, harness builder |
| `VK_KHR_deferred_host_operations` | none | dependency of the above, with descriptor indexing and buffer device address *(spec, `vk.xml` `depends`)* |
| `VK_KHR_ray_query` | `rayQuery` | ray query in any kind; depends on `VK_KHR_acceleration_structure` and SPIR-V 1.4 or Vulkan 1.2 *(spec, `vk.xml`)* |
| core 1.2 | `bufferDeviceAddress`, `descriptorIndexing` | AS build inputs, DGC addresses (Deferred). A device that supports `VK_KHR_acceleration_structure` must support both *(spec, `vk.xml`, feature requirements of the extension)*; the gate enables them together with it **(reviewer call)** |
| core 1.2 | `drawIndirectCount` | `vkCmdDrawMeshTasksIndirectCountEXT`: the command needs Vulkan 1.2 or `VK_KHR_draw_indirect_count` *(spec, `vk.xml` `require depends`)*; that the feature bit must also be on is *(from knowledge, not verified)*. Plan 2 |
| `VK_EXT_device_generated_commands` | `deviceGeneratedCommands` | **Deferred (owner, 2026-12-08)**. DGC; `dynamicGeneratedPipelineLayout` is not needed with a fixed layout |
| `VK_KHR_maintenance5` | `maintenance5` | **Deferred (owner, 2026-12-08)**. `VkPipelineCreateFlags2` for the indirect-bindable flag and `VkBufferUsageFlags2` for the preprocess buffer. DGC depends on buffer device address plus `VK_KHR_maintenance5` or `VK_KHR_extended_flags` *(spec; `vk.xml` `depends="((VK_KHR_buffer_device_address,VK_VERSION_1_2)+(VK_KHR_extended_flags,VK_KHR_maintenance5)),VK_VERSION_1_3"`)* |
| core 1.3 | `maintenance4` | `LocalSizeId` for W11.5 B10 (7.4); **Decided (owner, 2026-12-08, ruling 19)**: enabled in Plan 1 (true on the owner's GPU), superseding the reviewer call that B10 enables it. Required of every Vulkan 1.3 implementation *(spec, `vk.xml`)*, so it is enabled without a presence check *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).* |

Limits read at startup and checked where used: `maxIndirectSequenceCount`, `maxIndirectPipelineCount`, `supportedIndirectCommandsShaderStages` and `...PipelineBinding` *(DGC proposal)* (Deferred); the mesh limits of accel-lang 9.8 (Plan 2). Plan 1 checks an indirect dispatch against nothing on the CPU: the counts are written by a shader, and each must stay within `maxComputeWorkGroupCount` *(spec, VUID-VkDispatchIndirectCommand-x-00417, -y-00418, -z-00419)*, which is the producer shader's duty. The [minimum spec page](../render-graph-gpu-driven/gpu-minimum-spec.md#33-other-plan-needs) records maintenance5 missing on the 2023 Windows RX 7600 driver (G24407); that page gives 25.8.1 as the first AMD Windows driver with DGC and marks it not verified. The driver floor is that page's OC2.

**What the gate checks (reviewer call; Plan 2 and later, Plan 1 has the one-field record).** One function in device selection fills a record of what is enabled: per extension its feature bits, and later, with DGC (Deferred), the compute bit of `supportedIndirectCommandsShaderStagesPipelineBinding` (8.1). Each feature is enabled only when its extension, its dependencies and its feature bit are all present. Tests (and later the DGC objects) read that record; nothing else queries the device.

## 12. Tests

**Device-free** (`Engine.Accel.Compile.Test`, `Engine.Graphics.RenderGraph.Test`):

- Plan 1: artifact round trip for graphics and compute; the loader rejects a compute artifact with two stages and a `kind` that disagrees with the flags.
- Plan 1: `kind` changes the key bytes (`PipelineStateKeyTest.cpp`); a compute request reaches the backend with `kind == eCompute` in `shaderKeyOf` and in `create`, on the prewarm and on the visible path (`PipelineCacheTest.cpp`, the two paths of `PipelineCache.cpp:137` and `:171`) **(reviewer call)**; an `eWorkGraph` request fails with its diagnostic.
- Plan 1: kind derivation from the stage flags; a mixed effect is a diagnostic.
- Plan 1: a repeat group of compute passes over a ping-pong buffer pair gets one barrier per round, storage write to storage read, compute to compute **(reviewer call)**.
- Plan 2: artifact round trip for mesh; the loader rejects a mesh artifact with a vertex stage. Barriers: task and mesh stages appear for a mesh pass reading a storage buffer.
- Deferred (owner, 2026-12-08): `indirectBindable` changes the key bytes; an indirect-bindable request with a binding outside the fixed layout is a diagnostic; a DGC pass waits on its sequence and count buffers.

**GPU** (`Engine.Graphics.Gpu.Test`; on the owner's machine first, ruling 21):

| Test | Plan | Checks |
|---|---|---|
| Synthetic compute smoke test (ruling 20) | 1 | compute through the graph and the cache; known input, output compared with CPU-computed values. The test brings its own ASL compute effect; no engine shader is a compute shader today. Content **(reviewer call)**: a storage buffer of `u32` in, a second one out, `out[i] = in[i] * 3 + i`, with an element count that is not a multiple of the local size, so the bounds check of the last group is covered. The pipeline comes from `PassContext::pipeline()`, not from a hand-made Vulkan pipeline; a second frame creates no new driver pipeline |
| Indirect chain | 1 | pass A writes `(3, 1, 1)` into an argument buffer; pass B dispatches indirect and writes its group ids; readback shows exactly three groups. Both pipelines come from the cache |
| Known-size barrier chain **(reviewer call)** | 1 | `repeat(4, ...)` of one compute pass over a ping-pong buffer pair; each round doubles every element; readback shows the input times 16, which fails if a round is skipped, runs twice or reads the wrong buffer |
| Feature gate **(reviewer call)** | 1 | the record matches what the device reports (`maintenance4`); device creation with it on raises no validation error. The optional-feature rows join in Plan 2 (ruling 24) *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).* |
| DGC sub-routing (Deferred, owner, 2026-12-08) | later | a bin pass writes sequences for two of three pipelines in a set; each pipeline writes its slot index into its tiles; readback shows the right index per tile and the untouched tiles keep the clear value |
| DGC swap (Deferred, owner, 2026-12-08) | later | slot 1 starts on a fallback pipeline and is swapped to a variant; the next frame shows the variant's value |
| Mesh triangle | 2 | the B2 test of [accel-lang 9.10](accel-lang-design.md#910-tests) |
| Ray-query shadow | 2 | the B3 test of [accel-lang 10.9](accel-lang-design.md#109-tests) against the harness TLAS |

**Missing features (ruling 10)**: until W15.0 is accepted, each test checks its features at start and skips with a recorded reason naming the missing extension or feature, on any device (ruling 9). The Plan 1 tests need no optional feature and never skip. The DGC tests (Deferred) also skip when the compute bit is missing in `supportedIndirectCommandsShaderStagesPipelineBinding` (8.1). After W15.0 a missing feature on a supported device is a startup rejection, and the skip stays for lavapipe if it is admitted. This is not a silent skip, so it fits the harness rule "never skips silently" ([harness design 3](../quality-and-process/gpu-test-harness-design.md#3-rules-and-anti-goals-owner)). Whether lavapipe is admitted at all is the minimum spec page's OC5 and OC9.

## 13. Left to the builder

- Names of the new render commands and builder methods.
- Whether `VkComputePipeline` and `VkMeshPipeline` share a base with `VkGraphicsPipeline` for the device and layout members.
- How `linkVk` overloads are split per kind, and the order of the plan tasks.
- The resident group count measurement for persistent passes (7.2).
- Whether the harness AS builder uses host or device builds.
- Where the kind derivation is called for engine passes (the three build sites of section 6, or one place in front of them).
- The name and shape of the `PassContext` buffer accessor (5.1) and of the feature record (11).

## 14. Relation to other pages

- **[Render graph v2 12a](../render-graph-gpu-driven/render-graph-v2-design.md#12a-next-generation-carry-owner-2026-11-25)** says a data-dependent repeat count "uses a fixed upper bound and GPU early-out through zero-count indirect work". Ruling 4 calls a CPU-preset maximum that always runs full a bad pattern. The repeat group's early-out skips the work but still records every round's dispatch and barrier. This page narrows the repeat group to (c2) cases with a size-derived count (ruling 13); data-dependent depth uses a loop inside one workgroup, and the adaptive-maximum chain is a later option. The existing note of render graph 12a stays as it is. The owner ruling wins over the render graph proposal.
- **[Accel-lang 10.8 item 5](accel-lang-design.md#108-seam-to-w123-and-w194)** proposed that W15.0 enables the ray-query features. Ruling 6 gives them to W12.1. The ruling wins.
- **[Pipeline cache 5.2](pipeline-cache-design.md#52-readiness-fallback-swap-proposal)** lets a fallback's layout differ. Section 10 narrows that for indirect-bindable entries. This page refines; the cache page stays right for direct use.
- **[Accel-lang 9.9](accel-lang-design.md#99-seam-to-w121w123-and-w186)** gives the mesh-shader enable to the W15.0 startup check. Ruling 24 moves the enable to Plan 2 (W12.3), with its first test; W15.0 adds only the rejection.
- **[GPU minimum spec](../render-graph-gpu-driven/gpu-minimum-spec.md#33-other-plan-needs)** says maintenance5 has no need in the plan and lists `VK_EXT_device_generated_commands` without its properties. Section 11 needs maintenance5 (or `VK_KHR_extended_flags`) and the compute bit of the pipeline-binding property only with DGC, which is Deferred (ruling 18); `maintenance4` is enabled by Plan 1 (ruling 19) and used by W11.5 B10. *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).*
- **[Vector UI W42.4](../vector-ui-uikit/work.md)** records the owner input that the UI compute backend is an uber-shader without DGC. It wins over section 7.3 and over the "DGC routing" words of ruling 8 as far as the UI plan goes.
- The pages above carry a dated note that points here (added 2026-12-08). Those notes say "W12.2 enables" for mesh shader and the ray-query set; ruling 24 moves those enables to Plan 2 (W12.3). The cache 5.2 note covers indirect-bindable entries, which are Deferred.

**Conflicts for the owner (second review, 2026-12-08).** No ruling is changed here; each line says how this page reads it until the owner answers.

1. Ruling 2 (DGC "adopted and required", minimum spec) against ruling 18 and its evidence. Read as: adopted, Deferred, requirement not decided. The minimum spec page still lists the extension as needed; W15.0 has to say what "required" means when one of the two vendors reports no pipeline-binding stage.
2. Ruling 8 (UI renderer as the reference case for DGC routing) against the W42.4 owner input. Read as: reference case for compute and indirect only.
3. Ruling 10 (the gate enables DGC and maintenance5 when present) against ruling 18 (no DGC code in Plan 1). Resolved by ruling 24: the Plan 1 gate is `maintenance4` only.
4. Rulings 12, 15 and owner call 5 ("W12.2 defines" the shared layout and the key bit) against the refocused W12.2. Read as: the later DGC plan.

**For the owner (first review, 2026-12-08; closed as Deferred by ruling 18).** Ruling 2 requires the extension. The extension does not guarantee pipeline execution sets for compute (8.1): some Windows reports show no stage at all in the pipeline-binding property. The ruling text is unchanged; whether the requirement becomes "extension plus compute bit" is the owner's call.

## 15. Owner calls (all answered, 2026-12-08)

### 1. Round count of data-dependent barrier chains

**Decided (owner, 2026-12-08)**: data-dependent barrier chains are not ruled out (depends on use case and system) but are not supported in the first version. Chains only where the round count follows from known sizes; data-dependent depth uses a loop inside one workgroup. The adaptive-maximum chain (CPU records a cap sized from read-back of earlier frames, zero-size tail, overflow to the next frame) is a later option, not designed now. Ruling 13, section 7.2.

### 2. Who allocates graph-owned acceleration structures

**Decided (owner, 2026-12-08)**: W12.1 imports only; W15.1 adds graph-owned allocation. Ruling 14, section 9.

### 3. Indirect-bindable as a key bit or always on

**Decided (owner, 2026-12-08)**: a cache key bit, not always on. Ruling 15, section 10.

### 4. `local_size` from specialisation constants

**Decided (owner, 2026-12-08)**: a new W11.5 item (B10), first consumer the UI renderer, with the workgroup-size policy of 7.4. Ruling 16.

### 5. Shared layout of indirect-bindable pipelines

**Decided (owner, 2026-12-08)**: W12.2 defines it as a named contract with a test-only layout; W15.1 replaces the content with `BindlessSet` plus the push-constant block. Ruling 12, section 8.1. Deferred with DGC (ruling 18); "W12.2" reads "the later DGC plan".

## 16. Execution split

**Decided (owner, 2026-12-08, ruling 11), refocused (owner, 2026-12-08, ruling 18).** Two plans, DGC later.

| Plan | Chunk | Content | Sections |
|---|---|---|---|
| 1 | W12.2 | The compute pipeline kind end to end: `Accel.Pipeline` type, `Driver.Vulkan` creation, kind in the cache key and in `BackendRequest` (including the hard-coded `PipelineKind::eGraphics` at `PipelineCache.cpp:137` and `:171`), compute `linkVk` parity with graphics, render-graph compute passes with direct and indirect dispatch, barrier chains with known sizes, `maintenance4` with a one-field feature record (ruling 24), the synthetic compute smoke test, the `PassPipelineDesc` change | 5 (`eWorkGraph` value), 5.1, 5.4, 6, 7.1 (a, b1, c1, c2), 10 (kind, artifact, backend), 11 (`maintenance4`, feature record), 12 (rows marked 1), 16.1. From 7.2 only (c1) and (c2); `.persistent()` (c3) waits for a consumer. From 7.4 only the specialisation value in the key; B10 itself is W11.5 **(reviewer call)** *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).* |
| 2 | W12.3 | mesh and task, ray query, the acceleration-structure resource kind and the static test builder; starts after W11.5 B2 and B3 are accepted and implemented | 5.2, 5.3, 9, 11 (the mesh, acceleration-structure and ray-query enables, the per-test skip helper, first skips), 12 (rows marked 2) |
| later | not scheduled | **Deferred (owner, 2026-12-08)**: DGC objects (indirect-bindable pipelines, execution set, preprocess buffer, execute command), DGC tests, the `indirectBindable` key bit, maintenance5 for DGC | 7.1 (b2, b3), 7.3, 7.4 (variant choice through an execution set), 8, 10 (`indirectBindable`, fallback layout), 11 (DGC and maintenance5 rows), 12 (DGC tests) |

Plan 1 enables only `maintenance4` (ruling 24); the other features of section 11 are enabled and used by plan 2, with their tests. Plan 1 needs neither DGC nor W15.0 nor a sky LUT: its tests run on any Vulkan 1.3 device the engine already accepts. *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).*

### 16.1 Plan 1 build list (reviewer call, from the code at `774ea199f`)

One row per change. The order is a suggestion; each row names the section that argues it.

| # | Where | Change | Section |
|---|---|---|---|
| 1 | `Engine.Accel.Effect` (new header next to `FixedState.hpp`); `Engine.Accel.Storage/Cache/PipelineStateKey.hpp:10-15` | Move `PipelineKind` down, add `eWorkGraph` as the last value, add the function that derives the kind from an effect's stage flags, declare the empty `MaterialFunctionSetRef` | 5, 6, 10 |
| 2 | `Engine.Accel.Pipeline/PipelineBackend.hpp:22-32` | `BackendRequest::kind`, default `eGraphics` | 10 |
| 3 | `Engine.Accel.Pipeline/PipelineArtifact.hpp:95-105`, `PipelineArtifact.cpp:16`; the artifact store in `Engine.Accel.Storage/Cache/ArtifactStore.cpp`; `Engine.Accel.Compile/Cache/CacheFile.hpp:10` | `PipelineArtifact::kind`, written and read by the store, checked against the flags by `isValidArtifact`; `cacheFormatVersion` 5 to 6 | 5.4, 10 |
| 4 | `Engine.Graphics.RenderGraph/Compile/PipelineDesc.hpp:24-31`; `GraphRenderer.cpp:105-108`; `PassContext.cpp:55`, `:63` | `PassPipelineDesc::kind` and `material`, appended; the three build sites set the derived kind | 6 |
| 5 | `Engine.Accel.Storage/Cache/PipelineCache.cpp:137`, `:153`, `:171`, `:402`, `:501` | The requested kind in both keys and in all three `BackendRequest`s; an `eWorkGraph` request fails with a diagnostic and is not retried | 6, 10 |
| 6 | `Engine.Accel.Pipeline/VkComputePipeline.hpp` (plus a `.cpp` like `VkGraphicsPipeline.cpp`) | Device member, destructor that destroys pipeline, layout and set layouts; the `shortcut:` at `:23` goes | 5.1 |
| 7 | `Engine.Accel.Compile/Pass/VkPassBuilder.cpp:17-26`, `VkPipelineBackend.cpp:210-214` | Class and pass specification by kind; unknown kinds return null | 5.1, 10 |
| 8 | `Engine.Accel.Compile/Pass/VkPipelineCompiler.hpp:62-65`, `VkPipelineCompiler.cpp:42-45`, `:63-68` | Compute `linkVk` with artifact and feedback: check, set layouts, pipeline layout, module, `VkComputePipelineCreateInfo` through the shared `VkPipelineCache`, feedback, `BindLayout` on the pipeline | 5.1 |
| 9 | `Engine.Graphics.RenderGraph.Device/PassContext.hpp` | Buffer accessor for a declared buffer (for `dispatchIndirect`) | 5.1 |
| 10 | `Engine.Graphics/Device/Device.cpp` | One-field feature record, `maintenance4` (ruling 24) | 11 *Amended 2026-12-09: not in Plan 1; ships with B10 (see ruling 19).* |
| 11 | `Engine.Accel.Compile.Test`, `Engine.Graphics.RenderGraph.Test`, `Engine.Graphics.Gpu.Test` | The tests of section 12 marked Plan 1 | 12 |

Nothing changes in the render graph's declaration, compile or barrier code, in the translator or in `RenderCommandBuffer`: pass kind `eCompute`, `eIndirectRead`, `repeat` with `pingPong`, `DispatchRCmd` and `DispatchIndirectRCmd` exist and are tested with hand-made pipelines (5.1, 7.2). If a Plan 1 test shows a gap there, it is a bug to fix in the plan, not a design change.

**Check first (reviewer call).** Two things were not proven by reading and decide whether rows 7 and 8 are enough:

- Whether the stage composer keeps a compute stage whole. `StageComposer::compose` slices the last stage of an effect to the effect's exports (`src/Engine.Accel.Compile/Stage/StageComposer.cpp:57-70`, `Stage/StageIr.cpp:185-187`), and a compute effect has no exports, only storage writes. ASL compute modules do compile to SPIR-V on their own (`src/Engine.Accel.Compile.Test/IrSpirvGateTest.cpp:318-356`). The first Plan 1 task composes a one-stage compute effect and checks that the storage write survives; if it does not, the slice rule for a stage without exports is part of Plan 1.
- Whether the executor binds the descriptors of a compute pass from the cached pipeline's `BindLayout` the same way it does for a graphics pass. The smoke test answers it.

## Sources

- Vulkan specification sources, KhronosGroup/Vulkan-Docs `main` at `ec77e84a` (2026-12-04, header version 370), read 2026-12-08: `xml/vk.xml` (extension dependencies, token list, command render pass scope), `chapters/device_generated_commands/generatedcommands.adoc` (valid usage of execution sets, execute and memory requirements), `chapters/synchronization.adoc`, `chapters/commonvalidity/dispatch_common.adoc` and `access_mask_2_common.adoc`, `chapters/accelstructures.adoc`, `chapters/pipelines.adoc`, `appendices/spirvenv.adoc`. Second review, same commit, read 2026-12-08: `chapters/dispatch.adoc`, `chapters/commonvalidity/draw_dispatch_indirect_common.adoc`, `chapters/drawing.adoc`, and the feature lists of `VK_VERSION_1_3`, `VK_KHR_acceleration_structure`, `VK_KHR_ray_query` and `VK_EXT_mesh_shader` in `xml/vk.xml`.
- vulkan.gpuinfo.org, extension property listing for `supportedIndirectCommandsShaderStagesPipelineBinding` (Windows), read 2026-12-08 through an automated summary.
- `VK_EXT_device_generated_commands` proposal, docs.vulkan.org (`features/latest/features/proposals/VK_EXT_device_generated_commands.html`), read 2026-12-08: token list, issue 5.2, execution set rules, preprocess and sequence count.
- Engine code on `master` `774ea199f`: `src/Engine.Accel.Pipeline/{AccelerationPipeline,ComputePipeline,VkComputePipeline,MeshPipeline,VkMeshPipeline,VkGraphicsPipeline,PipelineBackend}.hpp`, `Bind/BindLayout.hpp`; `src/Engine.Accel.Compile/Pass/{VkPassBuilder,VkPipelineBackend,VkPipelineCompiler}.cpp`, `Spec/ComputePassSpecification.hpp`; `src/Engine.Accel.Storage/Cache/PipelineStateKey.hpp`; `src/Engine.Graphics.RenderGraph/{Vocabulary/Access,Vocabulary/PassKind,Vocabulary/ResourceDesc,Compile/Barriers,Compile/PipelineDesc}`; `src/Engine.Driver.Vulkan/VkRCmdTranslator.cpp`; `src/Engine.Graphics/Device/Device.cpp`. Second review, same commit: also `src/Engine.Accel.Pipeline/PipelineArtifact.{hpp,cpp}`; `src/Engine.Accel.Storage/Cache/{PipelineCache,PipelineStateKey}.cpp`; `src/Engine.Accel.Effect/{FixedState,AccelerationEffect}.hpp`, `Stage/{Stage,StageFlags}.hpp`; `src/Engine.Accel.Command/CommandBuffer.cpp`; `src/Engine.Accel.Compile/{EffectCompiler.cpp,Stage/StageComposer.cpp,Stage/StageIr.cpp,Cache/CacheFile.hpp}`; `src/Engine.Graphics.Render.Command/{Commands/Dynamic.hpp,RenderCommandBuffer.hpp}`; `src/Engine.Graphics.RenderGraph/Declare/GroupBuilder.hpp`; `src/Engine.Graphics.RenderGraph.Device/{PassContext,FrameState,DeviceSizeQuery}.hpp`, `PassContext.cpp`; `src/Engine.Graphics.RenderGraph.Renderer/{GraphRenderer,CachedPipelineSource}.cpp`; the tests named in the text.
