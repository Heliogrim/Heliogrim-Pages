# Rendering Composition (Exploration)

**Status**: exploration. Nothing here is decided. The sections marked "owner" restate what the owner said on 2026-11-24; the layering, the scope split and the question defaults are a proposal the owner has not confirmed. Accepted parts move to the [render graph v2 design](work.md) (W14.1), the material v2 design (W16.1) and the other designs named in the [table](#per-system-and-work-package).

**Origin**: owner brainstorm of 2026-11-24 during W14.1. The question was how a pass states what it consumes. The answer covered the whole rendering system, so it is recorded here per system before the W14.1 design continues.

## The owner's picture (2026-11-24)

**Passes state what they consume.** A pass says what it expects: whether it works on geometry, and whether that geometry is fixed by the engine or something the game developer can change. Stating a dependency must be easy.

**Several attack points feed one graph.** The system gives the graph a structure; the graph itself is resolved and built dynamically.

- The engine developer defines the shape and the required blocks. No game developer will ask for HiZ culling, so the engine must be able to pre-define it.
- The engine ships blocks for pre-defined effects. A lighting model needs several passes and shader sets; that has to be declared in one place and embedded into the graph.
- The game developer builds materials in the node editor without code. Nodes are texture slots, inputs and outputs, and pre-defined function nodes such as a lighting model node (for example a BRDF) that states which inputs it requires. This happens for a large number of materials.

**Prototype and instance.** Shader code belongs to a `MaterialPrototype`. Geometry and objects bind `MaterialInstance`s, which are instantiated from a prototype.

**The graph is driven by demand.** All scene information (lights, objects, statics, dynamics, volumetrics, skybox) is given to the render graph. The graph works out from the content and the current render demand what is needed to compose the scene: which objects, sources and materials are in the render scene and what follows from them. Example: a BRDF-IBL system exists, but no object or material uses it, so IBL generation and LUT generation are skipped.

**Resource dependencies are tracked.** When a pass provisions, transforms or consumes a texture, buffer or other resource, the graph tracks it. Where needed this results in a barrier handed to Vulkan.

**Intermediates belong to the system.** No game developer states that a set of textures is the intermediate between two shader passes of a deferred renderer. The system owns those representations.

**Shader analysis derives stages and pipelines.** If a material uses BRDF nodes for its output, the system works out which shader code and stages to emit. Plain BRDF with direct light may need only a normal graphics pipeline. Micropolygon rendering, global illumination, volumetrics, virtual shadow maps and radiance (cascade) caching need much more derived information, and each of them brings further passes with declared input, transform and output dependencies.

**Today.** A three-phase rotation: a graph is built with compile steps that depend on input data; iterate, resolve and execute visitors then walk it to capture dependencies between passes and resolve resources (symbol context, symbolized resources, observers). Barrier, anchor, switch, diverge and converge nodes express branching and traversal control. The result is an execution graph and command buffer recording for Vulkan.

**Next: an optimiser.** It reorders and compacts the graph inside the data-dependency boundaries. It may combine several pre-steps or shader requirements into one pass, because data is reused or because the same shader pass runs again with a different binding set.

**The graph allocates.** Buffers and textures are provided by hand today. The graph should resolve them itself: a stable allocation with hysteresis for dynamic resources, reuse inside one graph execution, and reuse of existing allocations across executions. The owner states this partly exists: symbolized resources and their allocations are preserved for a frame and dropped when the next frame does not use them. See the [reality check](#current-code-reality-check).

**Materials are unified where provable.** If several prototypes are similar enough, and the system can prove it, they may be unified into one prototype to cut the number of discrete dispatches per prototype. The owner ties this to the targeted use of AMDX shader enqueue (work graphs) to compile accelerator executions directly onto the GPU.

## Layers (proposal)

Three layers feed one graph. The names are working names.

| Layer | Author | Content | Example |
|---|---|---|---|
| 1. Shape | Engine developer | The fixed skeleton and its order: culling and HiZ, depth, visibility, lighting stages, transparency, post, present | `Culling`, `Visibility`, `Post` |
| 2. Effect blocks | Engine developer | A named unit that brings passes, shader sets and resources, and names the features it provides | BRDF-IBL, virtual shadow maps, GI, volumetrics, micropolygon |
| 3. Materials | Game developer | Prototypes from the node editor; instances bound by objects; nodes state what they need | A material with a BRDF lighting node and three texture slots |

```hg-diagram
flowchart TB
    SCN["Render scene<br/>objects, lights, volumes, sky"] --> INST["Material instances in view"]
    INST --> PROTO["Material prototypes in use"]
    PROTO --> FEAT["Required features<br/>union of node requirements"]
    DEM["Render demand<br/>target, view, settings"] --> FEAT
    FEAT --> BLK["Effect blocks enabled<br/>(layer 2)"]
    SHAPE["Engine shape<br/>(layer 1)"] --> BUILD
    BLK --> BUILD["Graph build<br/>passes + declared resources"]
    BUILD --> PRUNE["Prune unreached passes"]
    PRUNE --> OPT["Optimiser<br/>reorder, merge, swap binding sets"]
    OPT --> RES["Resources<br/>lifetimes, aliasing, barriers"]
    RES --> REC["Record and submit"]
```

## Demand flow (proposal)

1. The render scene lists the material instances that can contribute to the view.
2. Instances name their prototypes. Each prototype exports the features its nodes require (lighting model, shadow term, GI, refraction, froxel).
3. The render demand (target, view kind, settings) adds features that do not come from materials, for example the present step or an editor overlay.
4. Each feature is provided by one effect block. The union of features selects the blocks.
5. Blocks add their passes and declared resources to the shape. A block may require features of other blocks (GI needs the emissive list and a trace scene).
6. Passes whose outputs nobody reaches are pruned. In the owner's example the BRDF-IBL block is never selected, so its LUT, prefilter and irradiance passes never enter the graph.

This extends two existing plan items: the `Requirements` bit set and `MaterialPrototype::requirements()` on the [materials page](../materials-post/work.md), and "culling of unused passes" in `GraphBuilder` on the [render graph page](work.md). New here: blocks as the unit that is switched, features declared by blocks instead of a fixed bit list, and block-to-block requirements.

Cost note: the plan caches the compiled graph by hash. The enabled feature set becomes part of that hash, so a frame only compares hashes unless the set changed.

## Resources and intermediates (proposal)

- A pass declares what it provisions, transforms and consumes. The plan already takes inputs and outputs from the shader's `InterfaceDesc`; a block adds the resource descriptions (format, extent rule, lifetime class).
- The graph derives barriers and layout transitions from those declarations (already the W14.1 goal).
- Intermediates such as the thin G-buffer of Q15.2 are declared by the block that owns the lighting stage. A material never names a render target; it fills a surface interface the block defines.
- Transient resources are allocated by the graph, aliased by lifetime inside a frame, kept across frames while in use and released after a delay once unused (hysteresis), so a resource that flickers in and out of demand does not reallocate every frame.

## Optimiser (proposal)

A step between graph build and recording. It may only change what the declared dependencies allow.

- Reorder passes to cut barriers and render pass switches.
- Merge passes that share targets and state.
- Run one shader pass several times with a swapped binding set instead of separate passes.

W14.1 would define where this step sits and what it may change. Which transformations ship first is open (Q14.6).

## Materials (proposal)

- `MaterialPrototype` owns the shader code and the exported requirements. `MaterialInstance` owns parameter values and texture bindings and maps to a row in the GPU material table (`MaterialEntry` in the W15.1 code design).
- A lighting model node names an engine block. The block owns the stage templates; the material graph emits only the surface function that is slotted into them. Which stages and which pipeline kind a prototype needs then follows from the blocks it reaches, not from the material author.
- Unification: prototypes whose lowered code is equal up to constants become one prototype with the constants lifted into parameters. Anything wider is the merge and uber-shader analysis W16.1 already carries from Q15.2.

## Current code reality check

Checked on `master` `67dfe30b`, 2026-11-24. Background: [render graph system page](../../systems/render-graph/index.md).

Note (2026-11-30): this check describes the legacy graph. Render graph v2 now exists beside it (W14.2, [render graph v2 design](render-graph-v2-design.md)); the legacy graph lives on as `Engine.Graphics.RenderGraph.Legacy` until its deletion.

| Owner's statement | In the code | Verdict |
|---|---|---|
| Graph is built from compile steps, then walked by iterate, resolve and execute visitors | `CompileGraph` to `RuntimeGraph` per in-flight frame; `IterationPass`, `ResolvePass`, `ExecutionPass` | Matches |
| Visitors capture dependencies between passes | Passes look symbols up by name in one flat `SymbolContext`. `declareInputs`, `declareOutputs` and `declareTransforms` exist but `SubPass::setup` is not called by the graph, and `registerImportSymbol` and `registerExportSymbol` return `false` | Intent only; order in the list is the only dependency |
| Barrier, anchor, switch, diverge, converge express branching | The node types exist. Both renderers build a straight list. `SelectorNode` visits no child; a `ConvergeNode` behind a `DivergeNode` runs once per branch | Present, not working for branches |
| Symbolized resources and their allocations are preserved for a frame and dropped when unused in the next | Three separate things exist. (1) A pass keeps its own textures as members and re-exposes them as symbols every frame (`TmpBrdfLutPass` renders once). (2) `LocalResourceCache` (`Engine.Graphics.Loader/Cache`) is a two-generation cache: `fetch` promotes a hit from the previous generation, `shift` drops what was not fetched. It is exactly the described scheme, but it stores model batches, not symbolized resources. (3) `LocalPooledAllocator` (`Engine.Graphics/Memory`) pools device memory per render pass. `RenderPassState` holds (2) and (3), but `RenderPass::reset` (which shifts the cache) and `markAsTouched` have no caller in `src`, and no subpass reads `_gfxCache` or `_gfxAllocator`. `SymbolizedResource::transient` is marked unused. `RenderPass::alloc`, `realloc` and `free` return `true` with their bodies commented out | The mechanism exists and is unwired. Both the owner and the system page are right: the scheme is in the tree, the graph does not use it |
| Buffers and textures are provided by hand | Each pass creates its textures, framebuffers and semaphores | Matches |

For W14.1: the two-generation scheme is a candidate to keep as the hysteresis policy of the transient pool (Q14.7), keyed by resource description instead of a pointer.

## Per system and work package

Proposed ownership. Chunk ids are from the work pages as of 2026-11-24.

| Part of the picture | System | Owning chunk | Other chunks touched |
|---|---|---|---|
| Engine shape, composition fragments for editor and game | S14 | [W14.1](work.md) | W44.4 (editor overlay fragment) |
| Effect block format: passes, shader sets, resources, provided and required features | S14 | W14.1 | every block design below |
| Demand propagation: features to blocks to passes, pruning | S14 | W14.1 | W16.1 (requirement export) |
| Resource tracking, derived barriers | S14 | W14.1, built in W14.2 | |
| Graph-owned allocation, aliasing, hysteresis | S14 | W14.1, built in W14.2 | |
| Optimiser step | S14 | W14.1 (place and rules); no execute chunk cut yet | W12.1 (work-graph placeholder) |
| Migration of the existing BRDF-IBL, shadow, sky and material passes; BRDF-IBL as the first block | S14 | W14.2 | |
| Culling and HiZ, visibility buffer, classification, resolve, thin G-buffer | S15 | [W15.1, W15.4, W15.5](work.md) | W16.1 (material table layout) |
| `MaterialPrototype`, `MaterialInstance`, parameter blocks, requirements, lighting model node vocabulary | S16 | [W16.1](../materials-post/work.md), built in W16.2 | W15.3 |
| Unification and uber-shader analysis | S16 | W16.1 | W13.1 (variant deduplication, uber fallback) |
| Stage and pipeline kind derivation from materials | S16, S12 | W16.1 (surface interface), [W12.1](../accel-lang/work.md) (pipeline kinds) | W11.5 (B2 to B4 as consumers arrive) |
| Variant keys, runtime compile and swap | S13 | [W13.1](../accel-lang/work.md) | W16.1 |
| Work graphs (AMDX shader enqueue) | S12 | Q12.1: enum value only, revisit with an EXT or KHR extension | W11.5 "Not here" |
| Node editor for materials | S47 | [W47.1](../visual-scripting-hmr/work.md) (graph IR), W47.4 (ASL emitter) | W16.1 (node vocabulary) |
| Micropolygon block | S18 | [W18.1](../micropolygon/work.md), W18.5 | W15.1, W15.4 |
| Shadow block: cascades, virtual shadow maps | S19 | [W19.1](../shadows-gi/work.md), W19.3 | |
| GI block, radiance cascades | S20 | W20.0, [W20.1](../shadows-gi/work.md), W20.5 | W16.1 (emissive list) |
| Volumetrics block: sky, froxel, clouds | S21 | [W21.1](../volumetrics-weather/work.md) | |
| Transparency and post as blocks or shape stages | S22, S23 | W22.1, W23.1 | |

**Proposed scope split** (not confirmed): W14.1 owns the block format, demand propagation, resource tracking with lifetimes and aliasing, and the optimiser step. W16.1 owns prototype and instance, the link to the node editor and unification. Stage derivation sits between W16.1 and W12.1 with W11.5 supplying language items. Work graphs stay with Q12.1.

## Tensions with existing pages

- **Control nodes.** The owner describes diverge, converge and switch as the way branching is expressed. [What v2 keeps](render-graph-v2-design.md#appendix-a-what-v2-keeps-from-the-v1-system-page) lists them as open and leans towards pass culling and enable flags. Q14.5.
- **One path or several.** The owner says plain BRDF with direct light may need only a normal graphics pipeline. Q15.2 fixes the visibility buffer with a thin G-buffer as the path, and Q12.2 rules out optional tiers. Read literally, demand would choose between render paths, not only between blocks. Q15.4, decided by the owner 2026-11-24: the engine shape enforces the visibility buffer for every opaque path, since it is key to performance and to micropolygon rendering; there is no plain-forward shortcut.
- **Work graphs.** The owner calls AMDX shader enqueue a targeted approach. Q12.1 reserves an enum value and no code. Q12.3.
- **Requirements as a fixed bit set.** The materials code design lists six fixed bits. Blocks that declare their own features need an open set. Q16.3.
- **Unification evidence.** Q15.2 already records counter-evidence (one G-buffer shader per material in TLOU2). Unification beyond "equal up to constants" needs a measurement first. Q16.4.

## Open questions for the owner

Numbered after the highest existing question of each series (Q12.2, Q14.2, Q15.3, Q16.2, Q47.2). They are not yet in the work pages' question tables.

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q14.3 | How is an effect block declared: a C++ fragment registered by name, or a data format? | W14.1 | C++ fragment (pass declarations, resource descriptions, provided and required features), the same mechanism as the editor and game composition fragments; no data format in v2. **Decided (owner, 2026-11-24)**: declarative C++ (visual programming emits C++ for game code, engine blocks are hand-written). A block may also carry CPU-side data work and indirect or async dispatches |
| Q14.4 | When is demand evaluated: every frame, or when the set of prototypes or settings changes? | W14.1 | On change; the feature set is hashed into the compiled-graph key, a frame only compares hashes. A block stays enabled for `blockReleaseDelayFrames` after its last consumer left. **Accepted (owner, 2026-11-24)**: switched off but kept in the graph until the threshold, then removed by one recompile (hysteresis on graph shape). Also: quality and graphics setting changes are expected to recompile the whole graph (pass dependencies, shader specialisation) |
| Q14.5 | Do diverge, converge and selector nodes survive as authored nodes? | W14.1 | **Decided (owner, 2026-11-25)**: a switch picks exactly one branch; diverge branches form an unordered zone where shared reads need the same layout and any write conflicting with another access is invalid ([design 7](render-graph-v2-design.md#7-switches-and-control-flow)). **Owner position (2026-11-24)**: yes, kept for dynamic, data-dependent control flow, because pruning a path and rebuilding it later (resources, pipelines) is costly. Proposed: a switch is a cheap per-frame predicate over a compiled graph that keeps every branch; switched off is not evicted (Q14.7); structural removal only when demand changes for good; converge joins barriers; GPU-only decisions use zero-count indirect work. The existing selector and fan-in bugs are fixed, not designed around |
| Q14.6 | Which optimiser transformations ship with the first v2? | W14.1 | The step and its rules are designed; reordering to cut barriers ships first; pass merging and binding-set swaps follow a measurement. **Accepted (owner, 2026-11-24)** |
| Q14.7 | Release policy for graph-owned resources? | W14.1 | Keep the two-generation idea of `LocalResourceCache`, extended to `transientReleaseDelayFrames` unused frames before release; keyed by resource description. **Owner input (2026-11-24)**: branches flip on frequent game events (actor and component spawns, particle triggers, entering effect or fog volumes, day-night cycle, user shortcuts, physics events), so a switched-off branch keeps its pipelines and keeps its resources under the delay; eviction on memory pressure |
| Q14.8 | Who declares intermediates such as the G-buffer layout? | W14.1, W15.5 | The block that owns the lighting stage; materials fill a surface interface and never name targets. **Owner (2026-11-24)**: materials bind values to the interface of functional nodes (e.g. BRDF); how those inputs are consumed is the engine's domain. A material graph may also declare its own outputs (e.g. a mask exported for an effect); the engine must identify such setups and route them as graph resources, as an additional resource set, not embedded in the G-buffer |
| Q14.9 | Should the graph pack sparse channels of different logical resources into one physical texture (e.g. two 2-channel intermediates in one RGBA target) when lifetimes and formats allow? | W14.1, W11.5, W13.1 | **Owner idea (2026-11-24)**: yes, the graph should optimise for dense resource use. Suggested: resources are declared logically (channels with semantics and precision); compile maps them to physical textures. W14.1 designs the logical-to-physical split; automatic packing is an optimiser rule enabled after a measurement, like pass merging. Constraints: compatible encoding and precision, blending and MSAA, write masks for raster writers (compute image stores write whole texels), and shaders need the mapping at compile time, so the packing layout joins the variant key |
| Q15.4 | Does demand select between render paths (plain forward for simple content) or only between blocks on the one path of Q15.2? | W15.1, W15.4, W15.5 | **Decided (owner, 2026-11-24)**: one path. The engine shape enforces the visibility buffer (performance, micropolygon rendering); demand prunes blocks only. Forward stays for transparency and exotic BRDFs per Q15.2 |
| Q16.3 | Requirements: the fixed bit set or open feature ids declared by blocks? | W16.1, W14.1 | Open feature ids declared by blocks; the bit index is derived at graph build. **Accepted for now (owner, 2026-12-26)**, [design](../materials-post/material-v2-design.md) |
| Q16.4 | What proof allows automatic unification of prototypes? | W16.1 | Equal lowered code up to constants, constants lifted into parameters. Wider merges only through the uber-shader analysis and after a dispatch-count measurement. **Accepted for now (owner, 2026-12-26)**, [design](../materials-post/material-v2-design.md) |
| Q16.5 | May a `MaterialInstance` change feature switches, or only parameters and textures? | W16.1 | Parameters and textures only; a feature switch is another prototype variant, so demand follows from prototypes alone. **Accepted for now (owner, 2026-12-26)**, [design](../materials-post/material-v2-design.md) |
| Q16.6 | Who decides shader stages and pipeline kind for a material? | W16.1, W12.1 | The block named by the lighting model node owns the stage templates; the material emits a surface function. The material author never selects a stage. **Decided (owner, 2026-12-08)**: A plus analysis. The block owns the stage templates; the compiler's analysis of the material (closures, coverage, deformation tier) together with its domain, geometry source and the consuming passes picks the path (visibility buffer, forward) and the pipeline kinds; one material yields one pipeline per consuming pass. The author builds freely and never selects a stage or path. Follow-ups Q16.7 to Q16.10 on the [materials work page](../materials-post/work.md#questions-for-the-owner) |
| Q12.3 | Does "targeted" raise work graphs above Q12.1 (enum value, no code)? | W12.1, W14.1 | No change to Q12.1. The optimiser's merged dispatch lists are shaped so a work-graph backend can consume them later. **Decided (owner, 2026-12-08)**: the default, plus `VK_EXT_device_generated_commands` for pipeline selection on the GPU ([accel-lang decisions](../accel-lang/work.md#decisions-2026-11-09)) |
| Q47.3 | Does the material node editor move ahead of the general graph IR (W47.4 waits on W47.2 and W16.2)? | W16.1, W47.1 | Keep the order. W16.1 defines the node vocabulary as ASL module interfaces so the graph maps onto it one to one later |
