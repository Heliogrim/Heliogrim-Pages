# Render Graph v2 (Design)

**Status**: **implemented, merged into `master` 2026-12-04 (PRs [#364](https://github.com/Heliogrim/Heliogrim-Engine/pull/364) and [#343](https://github.com/Heliogrim/Heliogrim-Engine/pull/343); split because GitHub's rebase-merge refuses more than 100 commits).** Open work is listed in the [system page](../../systems/render-graph/index.md#limits-and-known-issues). Design accepted by the owner 2026-11-25 (draft 2026-11-24, builder-checked), revised 2026-11-25 after a review of design and plan (sections 4a and 7), brought in line with the W14.2 implementation 2026-11-30 (owner rulings marked **Decided:**; elements that exist as code without a production caller marked **Built, not wired**). Work chunk [W14.1](work.md) (issue [#94](https://github.com/Heliogrim/Heliogrim-Engine/issues/94), system S14). Implementation is W14.2. Background: the [render graph system page](../../systems/render-graph/index.md) (the graph as it is, W14.0) and the [rendering composition exploration](rendering-composition-exploration.md) (the owner's picture of the whole rendering system, 2026-11-24).

Markers: **Decided** = owner decision (work page Decisions table, the exploration page, 2026-11-24, or a W14.2 ruling). **Built, not wired** = code and tests exist, nothing in the engine calls it yet. **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

Today a renderer is a hand-built linear list of passes. Each pass creates its own textures, chains binary semaphores by hand, writes its own layout transitions, submits and waits on a fence. Nothing checks that a reader runs after its writer.

v2 makes the graph own the frame. Engine developers declare a fixed **shape** and **effect blocks**; the scene and its materials decide which blocks are needed; the graph derives order, barriers, layouts and memory from what the passes declare, and records the passes in parallel. A pass author states what the pass consumes, transforms and produces, and nothing else.

**Goals**

- A pass declares its inputs and outputs once, mostly by reading the shader's `InterfaceDesc`; it never writes a barrier, a layout transition or an allocation.
- The graph is built from demand: blocks nobody needs are not in the graph.
- Frequent game events (spawns, particle triggers, entering a fog volume, day-night, user shortcuts, physics events) switch branches at the cost of a predicate, not a rebuild.
- The graph owns transient memory: aliased by lifetime inside a frame, kept stable across frames with hysteresis.
- Compiling is cached; a frame whose shape did not change compiles nothing.
- Recording runs on fibers, one primary command buffer per pass.
- Room for an optimiser that reorders, merges and packs, inside the declared dependencies.

**Non-goals**

- No node editor for the graph. Shape and blocks are C++ (Decided, Q14.3 and issue #94).
- No material system. Prototypes, instances, the node vocabulary and unification are W16.1; this design defines only the boundary (section 10).
- No async compute submission. Queue affinity is declared and barriers are derived for it, but everything submits on the graphics queue until a measurement says otherwise (Decided, Q14.1).
- No work graphs (Q12.1 unchanged).
- No GPU-driven scene, culling or visibility buffer. Those are W15.1, W15.4 and W15.5; this design must carry them.

**Anti-goals** (failure even if it works)

- A pass author who has to know which pass ran before theirs.
- A game event that causes a graph recompile or a pipeline compile on the frame it happens, when the branch had already been built.
- A second way of wiring passes next to the graph (no `lambda` barriers, no pass-owned render targets) once a pass is migrated.

## 2. What exists

See the [system page](../../systems/render-graph/index.md) and the [reality check](rendering-composition-exploration.md#current-code-reality-check). In short:

- `CompileGraph` to `RuntimeGraph` per in-flight frame; iterate, resolve and execute visitors; one flat `SymbolContext` keyed by symbol pointer.
- Node types `Anchor`, `Barrier`, `Diverge`, `Converge`, `Selector`, `Bin`; both renderers build a straight list; `Selector` visits nothing, fan-in runs twice.
- Declarations (`declareInputs` and friends) exist and are never called.
- `LocalResourceCache` is a two-generation keep-then-drop cache and `LocalPooledAllocator` pools device memory per render pass; neither is wired to the graph.
- `VkNativeBatch::commit` waits on a fence after every submit.
- Accel already exports `InterfaceDesc` per entry point (W11.3) and `StageContract { provides, requires_ }` for pass-side declarations (W11.4), with the diagnostics `ASL0075 contract-class-mismatch` and `ASL0076 contract-type-mismatch`.

What v2 keeps is listed in [appendix A](#appendix-a-what-v2-keeps-from-the-v1-system-page); this design follows that table, with one change: the control nodes stay (section 7).

## 3. Vocabulary

| Term | Meaning |
|---|---|
| **Shape** | The engine's fixed skeleton of stages, in order: for example culling, depth, visibility, lighting, transparency, post, present. A shape has named **slots** that blocks fill. Editor and game are two shapes built from shared **fragments** (UI embedding and colour correction are fragments). |
| **Effect block** | A named C++ unit that provides one or more **features** and brings passes, resource declarations, switches and CPU work. Example: `BrdfIbl` provides `feature::iblDiffuse` and `feature::iblSpecular` with a LUT, a prefilter and an irradiance pass. |
| **Feature** | An open, named id (`FeatureId`). Materials, the render demand and other blocks require features; blocks provide them. |
| **Pass** | One unit of GPU work with one pipeline kind (graphics, compute, transfer, present), declared by a block or the shape. |
| **Logical resource** | What a pass reads or writes: a name, a description (kind, format or channel set, extent rule, sample count, usage), a lifetime class. |
| **Physical resource** | The image or buffer the graph allocates. Several logical resources may share one physical resource (aliasing in time, packing in channels). |
| **Switch** | A branch point with a per-frame predicate. Every branch is compiled; only the selected branches run. |
| **Compiled graph** | The result of a compile: ordered passes, barrier sets, resource map, switch tables. Immutable, cached by key. |
| **Frame state** | Per in-flight frame: physical resources of that frame slot, command buffers, timeline values. As built every target uses one slot (9.1). |

## 4. Declaration API (Proposal)

Blocks are declarative C++ (Decided, Q14.3). A block registers itself by name and describes itself into a builder; it never records commands in the declaration. The example is illustrative: the built API names differ (imports carry a full image description and an identity, 5.3; see `BrdfIblBlock` in `Engine.Graphics.Render.Passes`).

```cpp
class BrdfIblBlock final : public graph::EffectBlock {
public:
	void declare(ref<graph::BlockBuilder> b_) const override {
		b_.provides(feature::iblDiffuse, feature::iblSpecular);
		b_.requires_(feature::sceneView);

		const auto lut = b_.resource("brdf::lut", graph::texture2d(Format::eR16G16Sfloat, Extent::fixed(512, 512)),
			graph::Lifetime::ePersistent);
		const auto env = b_.import(symbol::skyEnvironment);
		const auto pref = b_.resource("brdf::prefilter", graph::cube(Format::eR16G16B16A16Sfloat, Extent::fixed(256), mips::full),
			graph::Lifetime::ePersistent);

		b_.pass<BrdfLutPass>("brdf::lut")
			.effect(effects::brdfLut)          // InterfaceDesc gives the attachment and bindings
			.writes(lut)
			.runs(graph::When::eOnceUntilInvalidated);

		b_.pass<BrdfPrefilterPass>("brdf::prefilter")
			.effect(effects::brdfPrefilter)
			.reads(env).writes(pref)
			.runs(graph::When::eOnChange(env));

		b_.slot(shape::lighting).contributes(pref, lut);
	}
};
```

Rules:

- **Interface first.** `.effect(...)` binds the pass to an Accel effect. The graph reads every entry of its `InterfaceDesc` and matches it by string id to a logical resource the block or an upstream block declared. Hand-written `.reads` and `.writes` are only for what the shader does not name: indirect argument buffers, readbacks, copies, and imports (Proposal, from the work page code design: "inputs and outputs come from the interface, never from hand-written lists"). An entry id equals the logical resource name by default; `.bind("id", handle)` renames per pass for effects used more than once (per-cascade shadows, ping-pong blur, swapped binding sets), see 16.6.
- **Contracts.** A pass's declared resources become a `StageContract`; Accel's contract check reports mismatches with both locations (W11.4). No new matching code in the graph.
- **Run policy.** `eEveryFrame` (default), `eOnceUntilInvalidated` (the BRDF LUT), `eOnChange(resource)`; a pass that does not run this frame keeps its outputs valid. Its barriers stay in the frame, the same path as a pass skipped for a missing pipeline (16.4). **Decided:** K2, barrier elision is a later optimisation.
- **CPU work.** A block may declare host tasks (`b_.hostTask(...)`): data preparation, upload ring writes, readback consumers. They are scheduler tasks ordered before the recording of the passes that read their output (owner, 2026-11-24). **Built, not wired:** `hostTask` is declared and kept in the compiled graph; the executor does not run host tasks yet (J1).
- **Indirect and async.** A pass may declare indirect arguments produced by another pass, and a queue affinity hint (`.queueHint(Queue::eCompute)`); see section 9.
- **Pass body.** The recording body is a C++ class (as `SubPass` today) with one method, `record(ref<PassContext>)`. `PassContext` hands out the resolved physical resources by logical handle and a `RenderCommandBuffer`. The iterate and resolve phases become the block's host tasks and the pipeline cache (W13.1).

- **Same name, one resource.** A resource declared under a name an earlier block already declared returns the existing handle; descriptions must match exactly (RG0004), and lifetime, `Unwritten` policy, resting state and clear value must agree (RG0021). Blocks are declared in shape slot order, so the write versions of a shared resource (`sceneColor`: depth, sky, material, end) follow the shape, not the order features were enabled. A pass access placed later in the shape than the writer of the next version is RG0022. Shared targets (`sceneColor`, `sceneDepth`) take one description and resting state from the shape (`declareSceneTargets`). **Decided:** G0.
- **View masks.** A multiview pass declares its mask on the pass, `views(mask)`, or a record-time bound, `views(ViewRange{maxViews})`. The mask is part of the pass's rendering spec and pipeline key; a set bit at or above an attachment's layer count is RG0017. **Decided:** S2.
- **External material views.** Until W16.1, a pass body binds an externally owned texture view by interface id with one command. Only `eTexture` entries accept it; a full material-class check waits for `BindClass` on the bind element. **Decided:** OQ2.

Builder's call: exact names, whether `declare` is a member function or a free function registered with a macro, fluent or aggregate style.

## 4a. Vocabulary additions from the review (2026-11-25, Proposal)

A fresh review of design and plan found vocabulary that the next-generation cases need and that would break the API if added later:

- **Views.** `reads`, `writes` and `bind` take a `ResourceView { handle, mips, layers, aspect }`; a plain handle means the whole resource. Barriers carry the subresource range. Needed by HZB builds (read mip i, write mip i+1), the per-mip prefilter, shadow cascades, VSM pages and cascade atlases.
- **Write versions.** `writes(view)` returns a new version of the resource; readers bind a version. Order between several writers (scene colour written by sky, opaque, transparency, fog and post; two-pass HZB) comes from versions, not from declaration order. `previous(handle)` names last frame's final version of a history resource, so the current and previous HZB are both usable in one frame.
- **Resting state.** Persistent, history and imported resources declare a resting layout and access at frame end; the compiler returns them to it. They load by default (never `DONT_CARE`), and `PassContext` exposes whether a persistent resource is valid (written at least once since allocation or invalidation). Run policies other than `eEveryFrame` are only allowed on passes whose outputs are persistent.
- **Size rules for buffers.** Buffer sizes are rules resolved per frame state (fixed, per target pixel, or from a scene count with a capacity and growth policy), like `ExtentRule` for images, so a spawn grows a buffer without a recompile.
- **Resource sets.** An imported, externally owned set (all BLASes, a bindless table) with one access declaration for the whole set.
- **Aliasing and barriers.** The first use of every transient in a frame starts from `UNDEFINED` and must fully initialise it (clear or full write); validate rejects a first use that only reads or partially writes (RG0006). Barriers therefore do not depend on the alias plan, which lives in the frame state and follows the target extent. **Decided:** D3, D5, ruling 4. Cost: a transient filled over several passes or partially (atlases, tiled or sparse writes) needs a clear first.
- **Accel interface.** `InterfaceDesc` is per entry point, `BindClass` has no notion of material or graph ownership, and storage entries carry no access qualifier. Accel gains a storage access qualifier (read-only, write-only, read-write) and an acceleration-structure binding class; the graph binds per stage interface; material-owned binding ids come in as a list, as `checkContract` already takes them.

## 5. Demand and graph shape

### 5.1 Features select blocks (Proposal, follows the exploration)

1. The render scene lists the material instances that can contribute to the view; instances name prototypes; prototypes export required features (W16.1 provides this list; until W16.1 lands, the migrated passes declare their features directly).
2. The render demand (target kind, view kind, settings) adds features that do not come from materials (present, editor overlay, debug views).
3. Every feature names exactly one providing block; a block's `requires_` adds features transitively. A missing provider is a `Diagnostic` at compile.
4. The enabled feature set plus the settings hash plus the shape id is the **graph key**.
5. Passes whose outputs reach no slot and no export are pruned.

Features are open ids declared by blocks; the bit index used in the key is assigned at graph build (Proposal, matches Q16.3's default).

**Built, not wired:** no scene or material source produces the feature set yet; `GraphFrameDriver` passes a fixed set per renderer. Demand-driven shapes arrive with W16.1.

### 5.2 Hysteresis on shape (Decided, Q14.4)

When a feature loses its last consumer, its block stays in the compiled graph, switched off, until it has been unused for `blockReleaseDelayFrames`; only then does the graph drop it with one recompile. A feature that reappears before the threshold costs nothing. A switched-off block costs one predicate per switch per frame.

**Built, not wired:** `Demand` implements the hysteresis and is tested; no renderer calls it, so `blockReleaseDelayFrames` has no runtime effect until the feature set becomes dynamic (W16.1).

### 5.3 When the graph recompiles

| Trigger | Effect |
|---|---|
| Quality or graphics settings change | Full recompile, expected and allowed (Decided, owner 2026-11-24): pass dependencies and shader specialisation may change |
| A new feature appears that no compiled block provides (a spawned actor brings a new prototype) | Background recompile (below) |
| A block passes its release threshold | Background recompile |
| Swapchain or target extent change | No recompile: extents are resolved per frame state from extent rules; physical resources of that target are reallocated |
| Switch predicates change | No recompile (section 7) |
| An import's description changes (a sky of another size, mip count or format) | Recompile. An import's description is fixed at compile; its owner bumps the settings hash (`SceneViewSource` for the sky). The executor checks every bound import against its declared description as a backstop and throws on a mismatch. **Decided:** S1 |
| A shader is reloaded with a changed interface | Not covered: the key holds no effect generation, so the old compiled graph stays. Open |

**Background compile and swap (Proposal).** A recompile runs as a scheduler task on fibers, not on the render tick. Pipelines for new passes come from the variant cache (W13.1). Until the new compiled graph is ready the old one keeps rendering; objects whose prototype needs the missing feature render through the material class's generalised shader (owner ruling for W13.1, 2026-11-16) or are skipped for that frame (Builder's call while W13.1 is not built). The swap happens at a frame boundary; physical resources whose key is unchanged move over to the new graph.

**Pre-warm (Proposal).** When a level or cell loads, the features its content can reach are added to the demand ahead of use, so the first trigger in play does not hit a recompile. **Built, not wired:** `GraphRenderer::prewarm` exists; no level or cell load calls it. A key whose compile failed is not retried.

### 5.4 Compile cache

Compiled graphs are cached by graph key (in memory; not persisted in v2). A frame compares one key. The key compares 64-bit hashes of its parts (collision accepted at per-renderer scale, `shortcut:`). The cache has no eviction; with content-driven features it needs a bound. Measured CPU time for a cache hit goes into the W14.2 PR (issue #94 "Done when").

## 6. Compile

Steps, in order. Each step may fail with a `Diagnostic` naming the passes and resources involved; a failed compile keeps the previous compiled graph.

1. **Expand.** Instantiate the shape, then every enabled block into its slots.
2. **Bind.** For every pass, read the effect's `InterfaceDesc`, match entries to logical resources by id, build the `StageContract`, run Accel's contract check.
3. **Validate.** Every read has a writer earlier in some order, or an import, or a persistent resource; no two writers of a resource without an order between them; format and usage compatibility.
4. **Prune.** Drop passes whose outputs reach nothing.
5. **Order.** Topological order from resource edges; ties broken by shape slot order, then declaration order, so the result is deterministic.
6. **Optimise.** Rules applied inside the dependency boundaries (section 8).
7. **Lifetimes.** First and last use of every transient logical resource in the final order; for switch branches, see section 7.
8. **Map to physical.** Alias transient resources with disjoint lifetimes and compatible descriptions into pooled heaps. The alias plan is built by the frame state per target extent, not by the compile (D3). Channel packing is not built (section 8).
9. **Barriers.** Derive synchronization2 barriers and layout transitions per resource use: stage and access masks from the pass kind and the interface entry (`BindClass` plus `input`), layouts from the use. Merge barriers that land at the same point into one `vkCmdPipelineBarrier2`. Queue hints are recorded; no queue assignment and no ownership transfer is computed (9.3).
10. **Emit.** The immutable compiled graph: pass list, barrier sets, switch tables, `Unwritten` actions, resource map, declared host tasks.

Compile tests run without a device: fixtures declare blocks, the test asserts order, lifetimes, aliasing and barrier sets (code design: "graph compile tests without a device").

## 7. Switches and control flow

**Decided (owner, 2026-11-24)**: diverge, converge and switch stay, for dynamic and data-dependent control flow, because removing a path and rebuilding it later costs allocation and pipeline compiles.

**Decided (owner, 2026-11-25)**: a **switch picks exactly one branch** (one-of). Combinations are expressed by nesting switches. **Diverge** runs all its branches; between diverge and converge the branches form one **zone** without an order between them, and access to a resource inside a zone must stay valid under unordered access:

- Several branches may **read** the same resource (or overlapping views of it) in the zone if they use the **same layout** and read-only access. Different layouts for the same subresource in one zone are a compile error.
- A **write** (any mutating access: colour, depth, storage write, atomic, transfer destination, acceleration-structure build) to a subresource in one branch while another branch of the same zone reads or writes that subresource is a compile error. Mutation must be ordered by an explicit dependency (a write version, section 4a), which takes the passes out of the unordered zone.
- Disjoint views (other mips, layers or aspects, section 4a) do not conflict.

Consequences (Proposal, from the review of 2026-11-25):

- **Switch:** the predicate is evaluated on the CPU per frame before recording and selects one branch. Every branch is compiled, ordered and has its pipelines; only the selected branch is recorded.
- **Join state.** Every branch of a switch leaves each resource it touches in that resource's join state; the compiler inserts the closing barriers inside each branch. The join state is the first use after the switch, else the resting state. When that first use sits in a later switch, the strictest branch's first use wins: a use with any write beats a read-only use, ties go to the lowest branch. **Decided:** D5 (owner 2026-11-26). Barriers are therefore computed per branch, not per combination; there is no branch-mask table and no limit on branch count.
- **Aliasing:** resources used only inside different branches of one switch may share memory, because exactly one branch runs. Resources of different diverge branches never share memory.
- **Readers after a switch** of a resource written only in some branches follow the `Unwritten` policy (section 16.1). Only an in-frame writer or an import counts as a pre-switch version: a persistent or history resource read after a switch with no in-frame writer must declare `eKeepLast`. **Decided:** D5.
- **Who selects.** The frame caller passes a `SwitchState`. **Built, not wired:** the engine's frame driver passes an empty state, so every switch runs branch 0 and no engine block declares a switch yet (J1, J5). Host tasks that write the state from frame data are the follow-up.
- **Switched off is not evicted.** A branch that is not selected keeps its pipelines and, under the release delay, its memory (Q14.7, section 9.2).
- **GPU-only decisions** (known only after culling) are not switches: the branch always runs and the GPU skips work through zero-count indirect dispatches or draws.
- The fan-in bug and the empty selector mask go away: the compiled graph is a list with switch ranges, walked once.

Block-level switching (section 5.2) uses the same mechanism: a block whose features have no consumer sits behind a switch whose selected branch is empty. **Built, not wired:** follows `Demand` (5.2).

## 8. Optimiser

A compile step between ordering and resource mapping. Every rule must preserve the declared dependencies and the output.

| Rule | First v2 | Note |
|---|---|---|
| Reorder independent passes to cut barriers and render pass switches | **Ships** (Decided, Q14.6) | Within the topological order's freedom, across slot ranks; deterministic; never returns an order costlier than its input (D2) |
| Merge passes that share targets and state into one dynamic-rendering instance | Designed, off until measured (Q14.6) | |
| One shader pass run several times with swapped binding sets instead of separate passes | Designed, off until measured (Q14.6) | Ties to W16.1 unification and the dispatch lists a later work-graph backend could take (Q12.3 default) |
| Channel packing: several logical resources in the channels of one physical texture | Designed, off until measured (owner idea, Q14.9) | Below |

**Channel packing (Proposal, Q14.9).** Logical texture resources declare channels with meaning and precision (`channels { mask: r8unorm }`). Packing may place two logical resources into one physical texture when: encodings and precision match; neither is blended or multisampled; raster writers can use colour write masks; compute writers do not share a physical texture with another writer in a different pass (image stores write whole texels). The mapping becomes part of the pipeline variant key, because shaders need the swizzle at compile time (W13.1), and ASL must express the remap (W11.5 item, to be added when the rule is enabled). The resource description has no channel field yet; adding one is an additive change when the rule is enabled.

## 9. Execution and resources

### 9.1 Recording and submission (Decided, Q14.2)

- Host tasks of the frame run first, as scheduler tasks. **Built, not wired:** no host-task runtime yet (4).
- Every active pass is recorded as its own scheduler task into its own primary command buffer, from a per-frame command pool (Builder's call on pool granularity). Parallel recording is not yet shown: the bench ran on one worker (9.4).
- Submission is in compiled order, batched into as few `vkQueueSubmit2` calls as the barriers allow; all on the graphics queue (Q14.1).
- No CPU fence wait per pass. The frame signals one timeline semaphore value; frame-slot reuse waits on it through a `Waitable` (S02) instead of a fence; a wait first reads the counter (`vkGetSemaphoreCounterValue`) and returns at once if the value is reached; only otherwise does the fiber park on the value's `Signal`. Each timeline has one completer thread, which is only the slow path. As built the timeline belongs to the `GraphRenderer`, so each renderer owns one completer thread; one timeline per device is the target. It blocks in `vkWaitSemaphores` (wait-any over the timeline and a host-signalled wake semaphore for shutdown and new lower values) and sets every pending `Signal` whose value is reached. An internal 1 s timeout re-checks stop and pending state. On that timeout the completer try-locks and skips the round if the lock is contended. Callers never use timed waits. (W02.10 removed polling waits, so the scheduler cannot complete the waitable.) Cross-frame dependencies (previous frame's HZB, TAA history) wait on the producer frame's timeline value.
- **Frame slots as built.** Every target uses frame slot 0, and each frame first retires the previous frame of that target, so the CPU waits for the GPU once per frame. More slots per target need a history ring per slot first.
- `VkNativeBatch`'s fence wait is removed for graph passes.

### 9.2 Resources

| Lifetime class | Example | Owner and policy |
|---|---|---|
| **Imported** | Swapchain image, scene view, editor viewport target | Outside the graph; bound per frame through an import map that carries the resource, its identity and, for buffers, its size. The executor checks each against the declared description. The graph adds barriers but never allocates |
| **Transient** | G-buffer, intermediate post targets, material-declared extra outputs | Graph-owned, per frame slot, aliased by lifetime |
| **Persistent** | BRDF LUT, prefilter, irradiance | Graph-owned, kept across frames, valid until invalidated; scoped per device, per target, or per trigger identity (16.5); identity-scoped entries unused for the release delay are freed |
| **History** | Previous frame HZB, TAA history | Graph-owned, ring of two across frames; the reader gets frame N-1 |

**Pool and hysteresis (Proposal, Q14.7).** Physical resources come from a pool keyed by description (format, extent, usage, sample count), not by pointer. The two-generation scheme of `LocalResourceCache` is reused and extended: a physical resource not used for `transientReleaseDelayFrames` frames is released; one that is used again before that is reused as is. Under memory pressure (allocation failure or a budget from `VK_EXT_memory_budget`, Builder's call) resources of switched-off branches are evicted first, oldest first. Because branches flip on frequent game events (owner, 2026-11-24), the default delay is long enough to cover a typical toggle (Builder's call, suggested a few seconds of frames).

**Pipelines per graph, not per frame slot.** Pipelines and effects belong to the compiled graph and are shared by all frame slots; today each runtime graph compiles its own copy.

**Material-declared outputs (owner, 2026-11-24).** A material may export its own outputs (a mask for an effect). The material boundary names them (section 10); the block owning the stage that runs the material allocates them as an additional transient resource set, not as extra G-buffer channels, and other blocks consume them by name like any logical resource.

### 9.3 Queues

Every pass may carry a queue hint. The hint is vocabulary reserved for async compute: it is recorded, and nothing computes a queue assignment or ownership transfers. Every pass submits on the graphics queue (Q14.1). Enabling async compute needs an assignment step, a second submit path and command pools per queue family, and an alias plan that keeps memory from being shared across queues without a transfer. The work intended for async compute is listed in the Q14.1 decision.

### 9.4 As built (measured 2026-11-29)

These numbers come from RelWithDebInfo builds with validation off, on an AMD Radeon RX 9070 XT with the AMD proprietary driver 26.11.2 (LLPC). Each is the median over 3 process runs. Source: `GraphBenchTest.cpp` (DISABLED_ benches) and the Task 16 report.

| Measure | Result |
|---|---|
| AliasPlan peak against dedicated, scene shape | 0% saved at 1920x1080 and at 64x64, which is correct: `sceneDepth` and `shadowDir` overlap. The fixed 67.1 MB is the 2048² D32 × `cascadeCount` shadow array. |
| AliasPlan peak against dedicated, synthetic 8-pass chain (1024² RGBA8) | 8.4 MB against 33.6 MB, 75% saved (2 ping-pong blocks) |
| `keyOf` | 0.1–0.2 µs |
| `renderer.frame`, unchanged key (64x64) | 162–168 µs (p95 201–242 µs) |
| `renderer.frame`, key changing every frame | 302–315 µs (p95 371–420 µs), about +140 µs per compile started |
| Recording, 16 passes × 200 µs | 1 of 2 workers: execute 4.9–5.1 ms against a 3.2 ms serial sum. Fan-out tasks inherit `eInteractive` from the harness, and the auto reserve caps lower lanes at `workers − 1` = 1. |
| Dynamic rendering minus render pass/framebuffer, GPU (paired, 9 rounds) | median +0.80 µs (+0.64%), range −5.4 to +17.3 µs |
| Dynamic rendering minus render pass/framebuffer, CPU (paired, 9 rounds) | median −1.2 µs |

Q14.10: in its steady rounds, dynamic rendering is about 0.8 µs (0.6%) slower on the GPU. The variation from round to round is larger than that gap, so the result is within noise. The render-pass variant is two single-subpass render passes plus framebuffers, and it exists only in the harness (16.9).

### 9.5 Frame sync with the swapchain and other renderers

The graph does not see the swapchain or other renderers. `GraphFrameDriver::frame` adds the target's binary semaphores to the frame's one submit: it waits on the image-acquired semaphore and signals the render-finished semaphore. A renderer that samples another renderer's image (the editor UI drawing a viewport) waits on that viewport's image semaphore. Order between renderers is therefore carried by binary semaphores outside the graph; nothing checks it at compile.

## 10. Boundary to materials (W16.1)

This design needs exactly this from the material system; everything else is W16.1.

- A prototype exports a set of required `FeatureId`s; the render scene can list the prototypes in view.
- A lighting model node in a material names a feature (for example `feature::brdfDirect`) whose block owns the stage templates; the material supplies values for that block's surface interface (owner, 2026-11-24: how inputs are consumed is the engine's domain). Who generates stage code from it is Q16.6 (W16.1 and W12.1).
- A material may export named extra outputs (section 9.2).
- Q15.4 (Decided): the shape enforces the visibility buffer for all opaque work; demand prunes blocks only, never chooses a render path. Forward stays for transparency and exotic BRDFs (Q15.2).

## 11. Diagnostics

Compile errors are `Diagnostic`s (S05) with both locations where two declarations disagree, following W11.4: the pass declaration (`std::source_location` captured by the builder) and the shader entry. Codes in the `RG` range, as built (`diagnostic-codes.json`):

| Code | Meaning |
|---|---|
| RG0001 | an enabled or required feature has no providing block |
| RG0002 | a pass reads a resource version that nothing writes |
| RG0003 | two passes write one resource with no order between them |
| RG0004 | two resources of one name have incompatible descriptions |
| RG0005 | conflicting access to one resource inside a diverge zone |
| RG0006 | the first write of a transient does not fully initialise it |
| RG0007 | two registered blocks provide the same feature |
| RG0008 | `previous()` names a resource that is not a history resource |
| RG0009 | a pass that may skip frames writes a transient resource |
| RG0010 | a persistent, history or imported resource declares no resting state |
| RG0011 | a resource's `Unwritten` policy does not fit its lifetime |
| RG0012 | a pass outside a switch both depends on and feeds it |
| RG0013 | an image scale or a buffer growth is not a finite number in range |
| RG0014 | a pass that skips by policy writes no persistent resource, or an on-change pass writes a non-persistent one |
| RG0015 | an on-change pass has no trigger, or its trigger is not imported |
| RG0016 | a pass provides a bind id its effect interface does not have |
| RG0017 | a view mask bit is at or above an attachment's layer count |
| RG0018 | an attachment format has no engine `TextureFormat` |
| RG0019 | a pass's attachments differ in sample count |
| RG0020 | a blend list size differs from the colour attachment count |
| RG0021 | two declarations of one name differ in lifetime, `Unwritten` policy, resting state, or cube or clear presence |
| RG0022 | a pass's access of a version is placed later in the shape than the writer of the next version |

## 12. Bundles and placement (Proposal)

Layered from device-free to engine; each bundle imports only the ones above it.

- `Engine.Graphics.RenderGraph`: vocabulary, builder, registry, compiled graph, compile cache, `Demand`, `SwitchState`; the compile steps of section 6 live in its `Compile/` directory. No device.
- `Engine.Graphics.RenderGraph.Device`: executor, command pools, frame state, persistent store, resource pool, pass context, the `PipelineSource` interface.
- `Engine.Graphics.RenderGraph.Renderer`: `GraphRenderer` (shape, compile cache, background compile) and `GraphFrameDriver` (per-target frame, imports, swapchain sync), `CachedPipelineSource` over the pipeline cache. Renderers are registered from `Editor.Boot`, above `Engine.Graphics.Core`, which avoids a module cycle through `Engine.Accel.Pipeline` (A7).
- `Engine.Graphics.Render.Passes`: the engine blocks and pass bodies, the scene and editor shapes, the scene view source and the Reflow UI fragment. It links `Engine.Reflow` directly. Replaces `Engine.Graphics.Render.Subpass` with the legacy deletion.
- `Engine.Graphics.RenderGraph.Legacy`: the old graph under `legacy` names until the deletion (16.9). No translation unit imports both it and `Engine.Graphics.RenderGraph`.
- `Engine.Graphics.Render`: `RenderTarget` drives the frame driver; legacy renderers keep their path until deleted.
- `Engine.Driver.Vulkan`: synchronization2 barriers, timeline semaphores, `vkQueueSubmit2`. These are Vulkan 1.3 core, within the decided minimum spec (Q12.2).

New directories are new bundles and need a CMake reconfigure.

## 12a. Next-generation carry (owner, 2026-11-25)

The owner requires this design to carry the whole next-generation approach: compute, mesh, micropolygon and ray-tracing pipelines, and depth-peeling style iterative passes, chosen per goal and experiment. v2 implements only what the migrated passes need (graphics and compute), but its vocabulary must express the rest without an API change. **Proposal:**

| Need | What v2 provides | Built by |
|---|---|---|
| Compute passes, indirect dispatch | Pass kind `eCompute`; indirect argument buffers as logical buffer resources written by one pass and read with `IndirectCommandRead` access by another | W14.2 (kind and access), W12.2 (first sky LUT consumer) |
| Mesh and task shaders | Pass kind `eGraphics` with a mesh pipeline; the pass kind does not encode the stage set, the effect's entry kinds do. Indirect mesh draws use the same indirect resources | W12.3 |
| Micropolygon (software raster) | Compute passes writing a storage image or buffer with 64-bit atomics (visibility target of Q15.3); barrier derivation treats storage writes and atomics as read-write | W18.x |
| Ray tracing and ray query | Resource kind **acceleration structure** (BLAS, TLAS) next to image and buffer, with build and update passes (`eAccelBuild` access) and `AccelerationStructureRead` access for consumers; shader binding tables are buffers owned by the ray-tracing pass. Pass kind `eRayTracing` | W12.1 (pipeline kinds), W19.4 / W20.x consumers |
| Depth peeling and other iterative passes | A **repeat group**: a pass group run `n` times with ping-pong resources (`b_.repeat(n, [](ref<GroupBuilder>, u32 i) {...})`). `n` fixed per compile (a setting; changing it recompiles, as any setting) is unrolled at compile, so barriers, lifetimes and aliasing stay static. A data-dependent count uses a fixed upper bound and GPU early-out through zero-count indirect work (section 7) | W14.2 (unrolled repeat with a test), consumers later |
| Experiments | Shapes and blocks are C++ and selected per renderer name and settings; an experiment is another shape or block set, not a branch in the engine shape | W14.2 (registry) |

**Note (2026-12-08):** the repeat-group row is narrowed by owner rulings 4 and 13 of the [pipeline kinds design](../accel-lang/pipeline-kinds-design.md#72-multi-round-work) (proposed). In its first version a repeat group is used only where the round count follows from known sizes. Data-dependent depth uses a loop inside one workgroup; a fixed upper bound that always records every round is called a bad pattern there. The owner ruling wins over this proposal ([precedence](../../decisions/index.md#which-one-wins)). Acceleration structures are imported only in W12.1; graph-owned allocation is W15.1 (ruling 14, [section 9](../accel-lang/pipeline-kinds-design.md#9-acceleration-structure-resource-kind)).

Resource kinds in v2: image, buffer, acceleration structure (declared, not allocated until W12.1). Pass kinds: graphics, compute, transfer, present, ray tracing (declared; recording of ray-tracing passes is W12.1's).

## 13. Migration (W14.2)

0. Move the current graph and passes to `legacy` names (Q14.11, section 16.9).
1. Graph core and compile with device-free tests.
2. BRDF-IBL as the first block (LUT, prefilter, irradiance; persistent resources, `eOnceUntilInvalidated`).
3. The remaining test renderer passes: depth, sky, directional shadow, material pass, end pass; then the editor shape with the Reflow UI fragment.
4. Delete the `rep` symbol adapter; resource binding by interface string id (Accel Lang design 7.8, W14.2 work item).
5. Dynamic rendering versus render pass objects: measure, decide (Q14.10).
6. Switch the editor to v2, then delete the legacy bundles (old nodes, `SymbolContext`, the semaphore chain, the per-pass fence wait). Golden images from the legacy editor are captured before the deletion, because the legacy renderer is the only reference.

Every step builds the editor; the visual editor check runs once, at the end (ruling 6). Per-block checks pin each port to legacy math (CPU copies of the shaders, legacy constants, shared cascade math) instead of a full legacy image comparison, because the legacy passes cannot run headless. **Decided:** OQ1.

## 13a. Rulings and changes from the W14.2 run (merged 2026-12-04)

Owner rulings of the run, folded in. Sections above carry most of them inline; this list is the index and adds the ones that were missing. Source: the run's owner decisions and technical decisions.

- **N1, binding model: Decided (2026-11-27, variant b).** Bodies record only through `RenderCommandBuffer` with graph handles; no Vulkan handles. `bind()` keeps its resolved entries and the executor emits one bind per entry before the body; the body binds only ids it declares with `.provides(id)` (explicit, so a typo is a compile diagnostic, RG0016). New commands: `bindImage`, `bindBuffer`, `bindSampler`, `bindUniformData` (4 KiB cap, `shortcut:`), `pushConstants`, `bindPipeline`, `copy`, `blit`, `scissor`. Descriptors come from a per-slot, per-worker arena without the update-after-bind flag, reset on `retire`; samplers from a device-owned cache keyed by `SamplerDesc`. Multiview draws the six cube faces in one rendering with a view mask. `PassContext::image`, `view` and `buffer` no longer exist.
- **Translator dispatch: Decided.** The command set is closed, each command has a `kind` tag, the translator switches inside its own unit and has one virtual `record` per pass; backend selection stays at runtime (compile-time selection rejected: it would template the executor across modules). Translation may throw into the executor's failure path. `RenderCommandBuffer` is the owner's backend-agnostic layer, not legacy (ruling 2026-11-27); `lambda` stays for legacy only and v2 bodies do not use it.
- **L1: Decided.** `PipelineSource` in the Device bundle; the executor gets resolved pipelines once per frame; image views are cached by frame state and persistent store and reached through the resolver.
- **K1 to K4: Decided.** Task 14 split into runtime and passes; trigger-scoped persistent outputs; a skipped pass keeps its barriers (deviation from the earlier "adds no barriers", now #316); the LUT test compares against a CPU copy of the legacy shader; the new passes reference the legacy `.asl` files, never copy them.
- **J1 to J6: Decided.** The caller picks switch branches through `SwitchState` (core bundle); unknown names are ignored, out-of-range branches fall back to branch 0; the editor driver passes an empty state; `GraphCounters { compiles, pipelineCreations, allocations }`.
- **M1: Decided, fixed.** The BRDF LUT lost samples at low roughness (about 41 % low at roughness 0.007). Fix: clamp `ct` and use `max(0, 1 - ct*ct)` in `shared/math.asl`, strict test re-enabled. The fix lives in the assets repo, so other checkouts need it (#313).
- **V1: Decided.** A 6-layer view of one cube mip is an `e2DArray` view (portable multiview attachment form); a sampled cube view of a mip subset is not available (`shortcut:`).
- **S1: Decided** (see 5.3). Callers pass the sky image description; the executor checks every import field as the backstop; mip-streamed skies declare the full chain.
- **S2: Decided** (see 4). The pass declares the view mask, the pipeline key carries a full rendering spec (colour formats, depth and stencil format, view mask, samples), and a record-time mask is an ordinary cache miss.
- **Q-P1: Answered.** Production pipelines come from `CachedPipelineSource` over the pipeline cache ([pipeline cache design](../accel-lang/pipeline-cache-design.md), section 13).
- **G0: Decided** (see 4). Same name, one resource; blocks declared in slot order; conflicting redeclarations RG0021, writes against slot order RG0022; one shared `sceneColor` and `sceneDepth` description and resting state in `SceneInputs`.
- **OQ1, OQ2: Decided.** Per-block checks replace a legacy image comparison (the comparison code goes with the legacy deletion); material textures bind as external views for now.
- **D5, D7, D8, A2, A7, Q3, Q4: Decided** (see 7 and 9.1, 12). Names as built: renderers `Editor-Renderer` (UI) and `Editor-Viewport-Renderer` (scene plus editor overlays), bundle `Engine.Graphics.RenderGraph.Renderer`, registration in `Editor.Boot`. The nested-switch exit order and the history-read remap were approved fixes.
- **A1, A2: Decided, built.** Executor switches: a table is unreachable when its span lies in a deselected branch of an enclosing table (parent link on `SwitchRange`); exits of unreachable tables are skipped; nested exits apply inner-first; one pipeline barrier per BarrierSet; an exception joins outstanding recording before it propagates.
- **A5, A6: Decided, built.** Executor slots are keyed per (target, slot), so two targets never reset each other's pools. Target-relative persistent resources are scoped per target (the key holds the target id); only extent-independent ones are shared per device; a target never retires another target's slot. Per-target slots in general stay open (#306).
- **Q14.10: Decided** (9.4, 16.9): dynamic rendering kept.
- **B5 calls.** Task 18 (legacy deletion) is its own follow-up (#298), after golden images from the legacy editor. Built-but-unwired features stay and fail loudly once wired (#304, #305). Mid-change fixes got their own issues (#294 to #297). Vertex stride, depth GENERAL layout, fan-out lane inheritance and shadow pruning evidence are #299, #300, #301 and #309. Alias handoff on aliased transients: the first use waits on all commands and memory writes, which is safe and slower (#326); the scene shape aliases nothing, so an owner run cannot catch a mistake there.

**Superseded in place.** The "Built, not wired" notes in 5.1, 5.2, 5.3, 7 and 9.1 still hold. Section 2 describes the code before v2. The reorder across slot ranks (D2) stands.

**Frame-safe resource access.** Frames read engine resources that other systems may write, and no GPU data is ever freed. Snapshot at frame start (A), retire queue keyed by timeline value (B) and copy-on-write writers (C) are accepted, tracked in [#360](https://github.com/Heliogrim/Heliogrim-Engine/issues/360); `RetireQueue.tla` models B. The sun cascades are the known case.

## 14. Verification (from issue #94)

- Reference scene through declared passes: no synchronisation errors from the validation layer (synchronisation validation enabled) across the test suite; per-block checks against legacy math (OQ1) and the owner's editor run instead of a hand-wired image match.
- Peak GPU memory with aliasing versus dedicated allocations: a number in the PR.
- Cached compile reuse: measured CPU time of a frame with an unchanged key.
- Recording on fibers: a trace shows parallel recording with the same output. Not yet shown; the bench ran on one worker (9.4).
- New for this design: a switch toggled every frame causes no compile, no pipeline creation and no allocation (counter test).

Measurements on an optimised build, not Debug.

## 15. Left to the builder

Names and API style of the builder (section 4); command pool granularity; the eviction budget source; the exact diagnostic list; default delays; how host tasks are expressed with the scheduler's task graph (W02.5 API).

## 16. Builder check (2026-11-24)

A fresh reviewer read this design as the builder. Its questions, and how each is settled. Calls marked **Proposal** are this document's, open to owner correction.

### 16.1 Readers of a resource written only inside a branch (Proposal)

A logical resource written only inside switch branches declares what readers outside the branch see when no branch wrote it this frame: `Unwritten::eClear` (the first use clears to the resource's clear value), `Unwritten::eKeepLast` (persistent or history class only; last written content), or `Unwritten::eSkipReaders` (readers are switched off with the branch). Without a declaration such a read is a compile error (section 6 step 3: "a read has a writer" counts a declared `Unwritten` policy as a writer). A policy that does not fit the lifetime is RG0011. A persistent or history resource with no in-frame writer before the switch needs an explicit `eKeepLast` (D5). The compiler emits one `Unwritten` action per switch branch. **Built, not wired:** the executor does not apply them yet, which is latent while every switch runs branch 0 (section 7).

### 16.2 Slots (Proposal)

**Decided:** D2. A slot is both: a **placement and tie-break** (a block places passes `before`, `in` or `after` a slot; ties in section 6 step 5 use it; order between passes comes only from resource edges, and the optimiser may move a pass across slot ranks, so a pass relying on slot position without an edge is a bug) and a **resource sink** (a stage pass of the shape consumes what blocks contribute). Optional contributions reach the stage shader through feature-driven specialisation: the enabled features consumed by the stage are part of its pipeline variant key. Enabling a block therefore may compile a stage variant; this happens in the background compile of section 5.3 and is covered by pre-warm and the shape hysteresis, never on the frame of a switch toggle (switches do not change the feature set). Pruning (step 4) keeps passes that reach a slot sink, an export or an imported target.

### 16.3 Load, store and clear (Proposal)

The resource description carries an optional clear value. The graph derives load and store operations: the first writer in the frame clears (if a clear value exists) or does not care, a write whose resource has a later reader stores, the last use of a transient does not store. Whether this lands in render pass objects or dynamic rendering depends on 16.9.

### 16.4 Pipelines and interfaces before W13 (Proposal)

Graph compile runs the Accel front end and lowering (device-free) to get each effect's `InterfaceDesc` and runs the contract check there, so contract errors fail the graph compile and the previous graph stays (section 6). Pipeline creation is a separate background step of the compile (section 5.3): a pass whose pipeline is not ready is skipped, never compiled on the render tick. Pipelines come from the pipeline cache (W13.2, [pipeline cache design](../accel-lang/pipeline-cache-design.md)) through `CachedPipelineSource`. Per-material pipelines found at runtime (`MatTestPass` today) go through the same background path; their objects are skipped until ready.

### 16.5 Scope of persistent and history resources, pool and frame state (Proposal)

- The **physical memory pool** is per device.
- **Frame state** (transient mapping, command buffers, timeline values) is per `RenderTarget`, per frame slot.
- A **persistent** resource's scope: the outputs of an `eOnChange(trigger)` pass are scoped by the trigger's identity, a content serial of the imported resource (the prefilter of `skyEnvironment` is per sky). Other persistents are per device (the BRDF LUT) or per target. **Decided:** K1, a `shortcut:` for the general rule, the narrowest scope of all inputs.
- **History** resources are per `RenderTarget` (they belong to one view).
- On a graph swap, persistent and history resources move by key; transients are remapped.

### 16.6 Binding ids (Proposal)

Default: the shader entry id is the logical resource name. `.bind("id", handle)` renames per pass. Interface entries that are not graph resources are told apart by `BindClass`: material-class entries are filled by the material system (`materialBindings_` of the contract check; before W16.1 the pass body binds an external view by interface id, section 4, OQ2), per-draw entries by the pass body. Only graph-class entries must resolve to a logical resource.

### 16.7 Aliasing (Answered by issue #94)

Issue #94 asks for "alias transient memory by lifetime in a pooled heap": aliasing is memory-level. Transient `VkImage`s and `VkBuffer`s of disjoint lifetime are placed into shared device memory blocks. The hysteresis of section 9.2 applies to the memory blocks and to the image objects of a compiled graph's mapping (kept while the mapping is in use, released after the delay). The peak memory number in the PR compares this against one dedicated allocation per logical resource.

### 16.8 Device features (Builder's call)

synchronization2 and timeline semaphores must be enabled on the device; the instance already requests Vulkan 1.3.

### 16.9 Owner decisions (2026-11-24)

- **Q14.10 Dynamic rendering: Decided, conditional.** W14.2 moves to dynamic rendering if a measurement shows the same or better performance than render pass objects. Dynamic rendering drops the render pass and framebuffer objects (the graph's derived load/store ops, clear values and layouts go straight into `vkCmdBeginRendering`; pipelines are built against attachment formats only) and loses subpasses. On the immediate-mode desktop GPUs of the minimum spec (Q12.2) subpasses bring no gain; tile-based GPUs would need `VK_KHR_dynamic_rendering_local_read` (core in Vulkan 1.4). Pipeline compilation and permutation handling stay ours either way (W13). Measurement (revised 2026-11-25): a GPU harness benchmark records the same passes (the scene's material and post passes) once with dynamic rendering and once with render pass and framebuffer objects, optimised build, CPU record and submit time plus GPU time. The legacy graph is not a fair baseline because of its per-pass fence waits. v2 ships with dynamic rendering only; if the benchmark shows it slower beyond noise, the owner decides before the editor switches over. Measured 2026-11-29 (9.4): +0.80 µs (+0.64 %) on the GPU, within the round-to-round spread; ruled within noise, dynamic rendering kept (Task 16 gate). The render-pass variant exists only in the harness.
- **Q14.11 Migration: Decided, side by side with a legacy rename.** First one mechanical commit moves the current graph to `Engine.Graphics.RenderGraph.Legacy` and a `legacy` namespace (likewise the old `Render.Subpass` passes and the clashing `Renderer`, `RenderPass` types), no behaviour change. v2 then takes the final names in `Engine.Graphics.RenderGraph` without version suffixes. The editor switches to v2 at the end, then the legacy bundles are deleted after golden images are captured (per-block checks replace a harness comparison, OQ1).

## Appendix A. What v2 keeps (from the v1 system page)

Input for the v2 design (W14.1), not decisions. "Keep" means the idea survives; the code may still be rewritten. Moved here from the render graph system page on 2026-12-05, when that page was rewritten for v2; the v1 page is in git at `59f404f`.

| Today | v2 | Why |
|-------|----|-----|
| Compile graph built once per renderer, a runtime graph per in-flight frame | **Keep** the split: `GraphBuilder::compile(hash)` yields a cached `CompiledGraph`, frame state stays per frame | It already separates what is shape from what is frame data; v2 adds the cache and stops building every pipeline once per frame slot |
| Phases `iterate`, `resolve`, `execute` | **Keep** gather and record as separate steps; `resolve` (pipeline compile) moves behind the Accel variant cache (W13) | Gathering scene data before recording is what lets recording run in parallel on fibers |
| Named symbols with a `Description` (`TextureDescription` matching modes) | **Keep** the descriptions as resource declarations and checks; **replace** pointer keys and hand-written lookups with inputs and outputs read from `InterfaceDesc` | Pointer keys are the main pitfall today; the interface already names every binding |
| Predefined `scene::*` symbols, `RenderTarget::bindTarget` | **Keep** as imported (external) resources: swapchain image, scene view, persistent textures | These are the graph's real inputs and outputs |
| `RenderCommandBuffer` and the translator double dispatch | **Keep** as the recording layer; add compute and indirect dispatch (W12.2); barriers come from the graph instead of `lambda` | The GPU harness already records through it without a graph |
| `Renderer` registry by name, editor and game renderers | **Keep** the names; the graphs become composition fragments (W14.1 goal) | Editor and game share most passes |
| Pass bodies (BRDF, shadow, sky, `MatTestPass`, end pass, UI) | **Migrate** to declarations (issue #94 list) | The rendering work itself is sound; only the wiring changes |
| Linked nodes, `Builder::insertNode`, link visitors | **Replace** with a pass list and topological compile | Linear only, quadratic insert, no removal |
| `Diverge`, `Converge`, `Selector`, `Bin` nodes | **Open** for W14.1: issue #94 keeps them for data-dependent paths, but `Selector` visits nothing and fan-in runs twice today | Decide whether pass culling and enable flags cover the same need |
| Semaphore chain in `SymbolizedResource::barriers`, layouts by hand | **Replace** with derived synchronization2 barriers and timeline semaphores into waitables | Deriving them is the core of #94 |
| One submit plus a fence wait per pass (`VkNativeBatch`) | **Replace** with one primary command buffer per pass, recorded on fibers, submitted in order (Q14.2) | Nine CPU stalls per frame today |
| `rep` `SymbolId` binding adapter | **Delete** in W14.2; binding by interface string ids ([Accel Lang design 7.8](../accel-lang/accel-lang-design.md#78-what-is-removed)) | Marked as a shortcut since W11.3 |
| Textures, framebuffers and semaphores owned by each pass | **Replace** with transient resources aliased by lifetime | No aliasing today |
| Unused `SceneWalker` and `FrustumCullingFilter` | **Drop**; culling moves to the GPU (W15) | Never ran |
| Dead `declare*` and `register*Symbol` calls, `InjectGraphRegistry`, `RenderPass::alloc` stubs, empty `aggregate*` | **Drop** | Inert today |

