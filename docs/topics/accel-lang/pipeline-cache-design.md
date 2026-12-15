# Variant and Pipeline Cache (Design)

**Status**: design accepted by the owner 2026-11-27 (Q13.2-Q13.7 decided as recommended). Work chunk [W13.1](work.md) (system S13). Implemented as W13.2 (merged into the render graph v2 branch in #293, on `master` 2026-12-04 with PRs #364 and #343); section 13 records how it was built and the plan rulings. Sections 2 and 8 describe the code before W13.2. Consumers: [render graph v2](../render-graph-gpu-driven/render-graph-v2-design.md) (sections 5.3, 16.4, Q14.9) and the [rendering composition exploration](../render-graph-gpu-driven/rendering-composition-exploration.md) (materials, unification). Language side: [accel-lang design](accel-lang-design.md) (sections 2, 7.4, 7.5).

Markers: **Decided** = owner decision (work page Decisions table, exploration page or a named owner ruling). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

Shipped games compile variants at runtime. Which geometry, material and effect permutations a game needs cannot be known at cook time (Decided, owner 2026-11-16). The cache makes that cheap and invisible: a variant is compiled once per machine, from then on it comes from disk, and while it compiles the frame shows a generalised shader or skips the pass. The frame never waits for a compile.

**Goals**

- One content-based key from shader source to driver pipeline that is stable across runs and across engine builds that do not touch the shader toolchain.
- Three tiers: memory, disk (artifacts and driver blob), and later a pipeline library behind the same API (Q13.1).
- Async compile and swap: a request returns a handle at once; readiness is one atomic load per pass per frame.
- Fallback to the material class's uber shader (W16.1), otherwise the pass is skipped for the frame.
- A permutation hook through which S16 deduplicates, aliases or caps variants.
- Counters that turn a first-use hitch into a measured number.

**Non-goals**

- Descriptor binding, binding sets, translator devirtualisation (N1). This design only names what it hands N1 (section 8.3).
- Material prototypes, unification and uber-shader analysis (W16.1). The cache takes a fallback key and does not derive one.
- Offline cooking of variants. Pre-warm uses keys reachable from loaded content (render graph design 5.3), not a cook step.
- A synchronous compile API for legacy callers (`ForwardRenderCommandBuffer::createGraphicsPipelineImmediately`, `GlobalStorage`). Legacy keeps its own path until it is deleted.

**Anti-goals** (failure even if it works)

- A frame that waits on a compile, including through the lane wait boost.
- A consumer (render graph pass, pass body) that sees a Vulkan type.
- A disk hit that returns the wrong pipeline after a hash collision or a toolchain update.

## 2. What exists

| Piece | Where | State |
|---|---|---|
| `VariantKey { mod, toggles, outputs }`, `makeVariantKey`, `ContentHasher` (FNV-1a, length-prefixed strings) | `Engine.Accel.Lang/Ir/Variant.hpp` | Built (W11.3); content-based as Decided |
| `PipelineKey { stages, follows, tier }`, `VariantCache`, `PipelineLayoutCache` | same; owned by `StageComposer` | Built; device-free, memory only |
| `HashedState`, `GlobalStorage` pipeline storage | `Engine.Accel.Storage` | Address- and name-based; must not key variants (Decided) |
| `VkPipelineCompiler`, `Vk*Pipeline`, `GraphicsPassSpecification` (holds `vk::Format`, `vk::PipelineColorBlendAttachmentState`) | `Engine.Accel.Compile`, `Engine.Accel.Pipeline` | Creates pipelines with no `VkPipelineCache` |
| `AccelerationPipeline` + `BindLayout` (groups of `{Symbol*, BindType}`, push constants) | `Engine.Accel.Pipeline` | Backend-agnostic base the render graph already uses |
| `InterfaceSource`, `PipelineGate { ready, prepare }`, `PipelineSource { pipeline }` | `Engine.Graphics.RenderGraph(.Device)` | v2 consumer interfaces |
| `AccelInterfaceSource` | `Engine.Graphics.RenderGraph.Renderer` | Interim before W13.2: linear `Vector<Entry>` keyed by effect address + feature set, readiness only, pipeline always null. Replaced by `CachedPipelineSource` |
| `GraphCounters::pipelineCreations` | `GraphRenderer` | Counts `prepare` requests, not creations (`shortcut:`) |
| `Tier::eBuild` (spirv-opt performance recipe, minimal checks) | `Engine.Accel.Lang/Ir/Tier.hpp` | The runtime compile path (W11.2, Decided) |

## 3. Keys

### 3.1 What goes in (Proposal)

The existing `PipelineKey` covers the shader side. W13.1 adds one key above it:

```cpp
struct PipelineStateKey {
    ir::PipelineKey shaders;          // stage VariantKeys, follow mask, tier
    PipelineKind kind;                // graphics, compute, mesh, ray tracing (W12.1)
    FixedState state;                 // engine enums only, see below
    Opt<ChannelMapping> channels;     // Q14.9, present once packing is enabled
};
```

- **`FixedState`** uses engine types (`TextureFormat` from `Engine.Graphics.Types`; engine blend, depth, stencil, raster and topology enums; sample count; attachment formats for dynamic rendering; vertex input layout). `GraphicsPassSpecification` with its `vk::` members moves behind the Vulkan backend, which translates `FixedState`. This is the first structural change W13.2 makes.
- **Feature set.** The front end already folds the graph's `Specialisation` into `toggles` and `outputs`, so it is not keyed twice.
- **Not in the key**: the device (the minimum spec is enforced once at startup, accel-lang design 7.5), the effect address, the `EffectProfile` name, `SymbolId` values, and debug info (`SourceLoc` is already outside `contentHash`).

### 3.2 Stability and hashing (Proposal)

- **In memory**: `std::hash` and `hashCombine` stay (fast, per run).
- **On disk**: keys are hashed with `ContentHasher` over an explicit field walk. Enums are written at their declared width. Only little-endian x64 is targeted. `hashCombine` output is never written to disk.
- **The full key is stored in each disk entry and compared on load.** A 64-bit collision becomes a miss, never a wrong pipeline.
- **Across builds**: the disk header carries a toolchain fingerprint: an `AccelToolchainVersion` constant (bumped whenever emitter, layout pass or the Build-tier recipe changes output), the SPIRV-Tools version and the cache format version. A mismatch discards the whole file. Engine rebuilds that do not touch the toolchain keep the cache (Q13.6).

## 4. Tiers

| Tier | Holds | Keyed by | Backend | When |
|---|---|---|---|---|
| T0a memory, resolve | resolved variants and layouts (existing caches) | `VariantKey`, `PipelineKey` | agnostic | exists |
| T0b memory, device | device pipelines | `PipelineStateKey` | per backend | W13.2 |
| T1a artifact store | per `PipelineKey`: SPIR-V per stage, the layout record (string id to set, binding, kind; push constant ranges; spec constant ids by name), `InterfaceDesc` per entry point | `PipelineKey` | agnostic | W13.2 |
| T1b driver blob | serialised `VkPipelineCache` | per device | Vulkan backend | W13.2 |
| T2 pipeline library | `VK_EXT_graphics_pipeline_library` parts: vertex input, pre-rasterisation, fragment shader, fragment output | sub-keys of `PipelineStateKey` | Vulkan backend | after measurement (Q13.1, Decided) |

**Lookup order**: T0b; then T1a artifacts plus a T1b-assisted driver create; then the full compile (front end, `Tier::eBuild` emit, `spirv-opt`, driver create). A T1a hit skips resolve, slice, layout, emit and optimisation. Parsing ASL modules is still needed for `contentHash`, and costs little next to those steps.

### 4.1 Disk format (Proposal)

Two files in the user cache directory: `accel-artifacts.bin` (T1a) and `accel-driver-<vendorID>-<deviceID>.bin` (T1b).

- **Header**: magic, format version, toolchain fingerprint (3.2), entry count. T1b additionally relies on Vulkan's own blob header (`pipelineCacheUUID`, driver version) and is discarded when the driver rejects it.
- **Entry** (T1a): full key bytes, payload size, payload, 64-bit checksum. A failed checksum drops that entry only.
- **IO** goes through W03.4 async storage (`IoSystem`, `queryAsync`/`mutateAsync`) on the Background lane. The read happens at startup on a load task; the first graph compile waits for it there, never on the frame. Appends are batched and written at level unload and at shutdown through the draining `stop()`; a lost write is a cold miss, not corruption. Builder's call: append log with compaction versus whole-file rewrite.
- **Trust**: the cache directory is user-writable. Lengths and counts are validated against the file size before any allocation (the W03.4 review finding applies here too). In Dev tier, `spirv-val` runs on SPIR-V loaded from disk.

### 4.2 Pipeline library (design now, build after measurement)

- The Vulkan backend owns T2 entirely. `PipelineStateKey` splits into four sub-keys:
  - vertex input: vertex layout and topology;
  - pre-raster: vertex or mesh stage `VariantKey`s and raster state;
  - fragment: fragment `VariantKey` and depth/stencil;
  - output: formats, blend and samples.
- Parts are cached in T0b by sub-key and fast-linked. An optimised link is queued on the Background lane and swapped in the same way as a variant (section 5).
- The consumer API does not change. The library only shortens the time until a handle reports ready, and lets uber shader and variants share parts.
- T1b serialises library parts through the same `VkPipelineCache`.

## 5. Async compile and swap

### 5.1 Who compiles, where (Proposal)

- **`request`** is cheap and never compiles inline. It looks up T0b, admits the key through the policy (section 6), and on a miss queues one compile task per key. Requests are deduplicated: the first creates the entry, later ones share it.
- **The compile task** does a T1a lookup, then front end and `Tier::eBuild` emit, then the driver create with the shared `VkPipelineCache` (internally synchronised; no external-sync flag).
- **Lanes** ([lane policy](../concurrency-fibers/lane-policy-design.md)): `ePrewarm` requests run on `eBackground`. `eVisible` requests (an object on screen is being served its fallback) run on `eInteractive`. No compile ever runs on `eFrame`.
- **Driver creates cannot be sliced**, so a worker blocks for the whole create. At most `pipelineCompileInflight` creates run at once (default 2, Builder's call) so the frame keeps its workers (Q13.2).
- **The frame never waits.** `await(handle)` returns a W02.2 future for tests, load screens and the editor, and asserts that the caller is not on the Frame lane, so the wait boost can never lift a compile into the frame.

### 5.2 Readiness, fallback, swap (Proposal)

Each entry has a state: `eQueued`, `eCompiling`, `eReady` or `eFailed`. Publishing a pipeline is a release store; `resolve` is an acquire load.

Per frame, for each pass, `resolve(handle)` returns:

1. the variant if ready;
2. else the fallback named at request time (the material class uber shader from W16.1) if ready;
3. else null: the pass or object is skipped and counted in `FrameResult::skipped` (render graph 16.4).

- **The swap is implicit.** The renderer resolves once per frame before recording (as it does now), so a variant that becomes ready mid-frame is first used on the next frame. Variant and fallback are separate entries, so nothing is destroyed at the swap.
- **Failure**: `eFailed` logs one diagnostic naming the key and serves the fallback from then on. There is no retry until the inputs, and so the key, change.
- **Fallback contract** (to W16.1): the uber shader produces the same outputs and interface ids as its variants. Its `BindLayout` may differ, so binding (N1) follows the resolved pipeline, never the effect.
- **Engine passes** without a material class have no uber shader. They are pre-warmed when the graph compiles and skipped until ready (Q13.3).

**Note (2026-12-08):** for indirect-bindable entries the fallback's `BindLayout` may not differ, because every pipeline of an indirect execution set uses the one contract layout (owner rulings 12 and 15, [pipeline kinds design 10](pipeline-kinds-design.md#10-cache-integration), proposed). A swap inside an execution set is not implicit either: it is a queued set write ([pipeline kinds 8.2](pipeline-kinds-design.md#82-indirect-execution-set)). For direct use this section stands.

## 6. Permutation control hook for S16 (Proposal)

```cpp
class VariantPolicy {                       // implemented by S16 (W16.1 design, W16.2 build)
public:
    virtual ~VariantPolicy() = default;
    // once per new PipelineStateKey, before a compile is queued
    [[nodiscard]] virtual Admit admit(ref<const PipelineStateKey> key_, ref<const VariantStats> stats_) = 0;
};
// Admit: eCompile | eAlias(PipelineStateKey) | eFallbackOnly
```

- `eAlias` carries deduplication and unification: keys proven equal up to constants share one pipeline (Q16.4).
- `eFallbackOnly` lets S16 cap the variant count per material class.
- `VariantStats` exposes counts per effect and per fallback key, and the in-flight queue depth.
- Until S16 exists, the default policy compiles everything.
- The policy runs on the requesting task, must not block, and is asked once per key (the answer is stored in the entry).

## 7. Eviction (Proposal)

- **T0b**: entries are reference-counted by compiled graphs and by the handles passes hold. A switched-off branch keeps its pipelines (Q14.7, Decided). An entry is released only when no compiled graph references it and it has gone unused for `pipelineReleaseDelayFrames`, or under device memory pressure. Fallbacks of loaded material classes are never released while the class is loaded.
- **T0a**: kept for the run (small, device-free). Builder's call: clear it on level unload.
- **T1a**: a last-used run stamp per entry; an entry unused for N runs or D days is dropped on save, and T1b is rewritten from the live cache. No size cap yet. **Decided:** O4 (owner 2026-11-28: eviction deferred, retire required).
- **T1b**: discarded and rebuilt when it passes its cap, because the driver blob cannot be pruned per entry.

## 8. Consumer API and replacing `AccelInterfaceSource`

### 8.1 Backend-agnostic cache (Proposal, module `Engine.Accel.Storage`)

```cpp
struct PassPipelineDesc {                   // built by the graph compile per pass
    EffectRef effect;
    Specialisation specialisation;
    FixedState state;
    Opt<ChannelMapping> channels;
    Opt<PipelineStateKey> fallback;         // from W16.1; None for engine passes
};

class PipelineCache {
public:
    [[nodiscard]] PipelineHandle request(ref<const PassPipelineDesc> desc_, Urgency urgency_);      // never compiles inline
    [[nodiscard]] nmpt<const AccelerationPipeline> resolve(PipelineHandle handle_) const noexcept;  // variant, fallback or null
    [[nodiscard]] Future<nmpt<const AccelerationPipeline>> await(PipelineHandle handle_);          // never on the Frame lane
    [[nodiscard]] CacheCounters counters() const noexcept;
};

class PipelineBackend;   // driver create, T1b, T2; the Vulkan implementation sits next to VkPipelineCompiler
```

`PipelineCache` replaces the pipeline half of `GlobalStorage`. `HashedState` pipeline keys are deleted, not adapted (owner constraint: the structure does not bend to keep legacy alive).

### 8.2 Render graph side

`CachedPipelineSource` (same module, replaced `AccelInterfaceSource`) is a thin adapter over `PipelineCache`:

- `InterfaceSource::interfacesOf` comes from the front end, or from the T1a `InterfaceDesc` on a hit.
- `PipelineGate` changes from `ready(effect, spec)` / `prepare(effect, spec)` to `prepare(PassPipelineDesc) -> PipelineHandle`. It is still called from the graph compile task, and the compiled graph stores one handle per pass.
- `PipelineSource::pipeline(effect, spec)` becomes `resolve(handle)`. The per-frame linear scan and the per-pass `ready` rehash go away; a pass is skipped when `resolve(handle) == nullptr`.
- The graph compile produces `FixedState` per pass: attachment formats from the resolved physical resources, blend and depth from the pass declaration, and the channel map once Q14.9 packing is enabled. Today `Specialisation` carries features only; this is the one v2 change W13.2 needs.
- `GraphCounters::pipelineCreations` reads `CacheCounters::driverCreates`, which removes the `shortcut:`. The existing test asserting no creations on a recompile keeps its meaning.

### 8.3 What N1 receives

`resolve` returns `nmpt<const AccelerationPipeline>`. Through it N1 gets:

- `getBindingLayout()`: the `BindLayout` (groups, push constants);
- the per-pipeline layout record (string id to set, binding and kind; accel-lang design 7.5);
- the backend handles behind `BindGroup::drvAux` and the `Vk*Pipeline` subclasses, which only the translator touches.

The layout record round-trips through disk by string id; `BindElement::symbol` (a pointer) is rebound at load from the effect's symbols. N1 must bind per resolved pipeline, because a variant and its fallback can have different layouts.

## 9. Measurement of first-use hitches (optimised builds only)

Measured in `RelWithDebInfo` or `Release` on the minimum-spec class (RDNA3, Ada), never in Debug.

| Counter | Source |
|---|---|
| `driverCreates`, `driverCreateMicros` (p50, p95, max) | backend; `VkPipelineCreationFeedback` (core 1.3) for duration and "application cache hit" |
| `hitsT0`, `hitsT1a`, `hitsT1bDriver`, `misses` | cache |
| `frontEndMicros`, `emitOptMicros` per compile | compile task |
| `framesWithFallback`, `framesWithSkip`, `timeToVariantMicros` (request to ready) | renderer and cache |
| Frame time within ±2 frames of each publish, against the scene's p50 | renderer frame timer |

**Scenarios**:

- (a) cold cache, first run of a test scene;
- (b) the second run (W13.2 done-when: pipelines come from disk, first-run hitch time is a counter);
- (c) a mid-play spawn that brings a new prototype.

**Hitch**: a frame longer than 1.5x the scene's p50 that overlaps a publish or an in-flight driver create.

**Gate for T2**: with T0 and T1 in place, scenario (c) still shows hitches, or `timeToVariant` p95 is above the Q13.4 threshold.

## 10. Dependencies

| Needs | From | State |
|---|---|---|
| Build-tier compile path, `spirv-opt` recipe, `VariantKey`/`PipelineKey` | W11.2 / W11.3 | Done |
| Uber shader and fallback key per material class; `VariantPolicy` implementation | W16.1 (design), W16.2 | Not started; until then the fallback is None and objects are skipped |
| Futures, waitables, `FiberSharedMutex` | W02.2 | Done |
| Async file IO | W03.4 | Done |
| Lanes `eInteractive` / `eBackground` | W02.14 | Done |
| Pipeline kinds | W12.1 | The key carries `kind`; mesh and ray tracing join with W12.3 |
| Implementation | W13.2, after W13.1, W02.2, W03.4 | |

**Not needed from W14**: no new graph features. W13.2 touches the W14.2 code only for the adapter in 8.2 (per-pass `FixedState`, stored handles). Channel packing (Q14.9) and queue affinity are not prerequisites; the key has an optional slot for packing.

## 11. Risks

- **Key instability across runs** (symbol ids, interning, hash width). Mitigation: a W13.2 test hashes the same module in two processes; the full key is compared on disk.
- **Silent toolchain drift** (a `spirv-opt` bump without a fingerprint bump). Mitigation: the SPIRV-Tools version is in the fingerprint; CI fails when the emitter's golden output changes but `AccelToolchainVersion` does not.
- **Workers blocked by long driver creates.** Mitigation: the in-flight cap; measured by section 9 (Q13.2).
- **A slow uber shader.** Many objects on the fallback is a performance cliff rather than a hitch; `framesWithFallback` makes it visible. Its cost belongs to W16.1.
- **Variant explosion.** Mitigation: `VariantPolicy` caps; `VariantStats` exposes the counts.
- **Untrusted disk input.** Mitigation: length and checksum validation; SPIR-V validation in Dev tier (4.1).
- **Variant and fallback layouts diverge**, breaking binding if N1 caches per effect. Mitigation: the contract in 8.3.

## 12. Open questions for the owner

Numbered after Q13.1. All decided by the owner 2026-11-27 as recommended.

### Q13.2 Compile workers

- **What it is about**: driver creates block a worker for milliseconds and cannot be sliced. Run them on scheduler workers with an in-flight cap, or on a dedicated compile thread.
- **Recommendation**: scheduler workers on the Interactive and Background lanes, cap 2; revisit with the section 9 data.
- **Why**: it reuses lanes, futures and cancellation; the cap bounds the damage to the frame; a dedicated thread is idle most of the time and needs its own wait machinery.

### Q13.3 Load waits for fallbacks

- **What it is about**: may a level or cell finish loading only once the uber shaders of its material classes and its engine-pass pipelines are ready?
- **Recommendation**: yes, as part of pre-warm (render graph design 5.3).
- **Why**: skipping then happens only for content that is genuinely new at runtime. Without it, the first frames of every load skip whole passes, and the uber fallback loses its purpose.

### Q13.4 Thresholds for the pipeline library

- **What it is about**: the numbers that turn Q13.1's "measured first-use hitch" into a go for T2.
- **Recommendation**: build T2 when scenario (c) shows hitches, or `timeToVariant` p95 exceeds 500 ms on minimum-spec hardware, measured with T0 and T1 in place.
- **Why**: it makes the gate concrete and testable. Once compiles are async and fall back to the uber shader, the library's benefit is time-to-correct-variant rather than frame time, so both are gated.

### Q13.5 Ship a seed artifact cache

- **What it is about**: ship with the game a T1a file recorded from QA play sessions.
- **Recommendation**: yes for T1a, which is device-independent; never ship T1b.
- **Why**: it removes first-run front-end and emit work on every player machine at no correctness risk (full-key compare, fingerprint). Driver blobs are specific to the device and driver and are rejected or wasted elsewhere.

### Q13.6 Invalidation scope

- **What it is about**: should disk caches be invalidated on any engine build, or only when the toolchain fingerprint changes?
- **Recommendation**: only on a toolchain fingerprint change (`AccelToolchainVersion`, SPIRV-Tools version, format version).
- **Why**: engine patches that do not touch shaders should not cost players a cold cache. The full-key compare and the CI drift check cover correctness.

### Q13.7 Placement of the Vulkan backend

- **What it is about**: `Vk*Pipeline`, `VkPipelineCompiler` and the new `PipelineBackend` live in `Engine.Accel.Compile` and `Engine.Accel.Pipeline`. Should they move into `Engine.Driver.Vulkan`?
- **Recommendation**: leave them in place for W13.2, and move them together with N1's translator work.
- **Why**: moving now would collide with N1's devirtualisation. The consumer-facing API (`PipelineCache`, `AccelerationPipeline`, `BindLayout`) is backend-agnostic either way, so the move changes no consumer.

## Sources

- Work chunk and decisions: [accel-lang work page](work.md) (W13.1, W13.2, Q13.1); [questions](../../decisions/questions.md); [progress](../../plan/progress.md).
- [Accel-lang design](accel-lang-design.md): section 2 (content-based variant keys), section 6 (`HashedState`), 7.4 (validation tiers), 7.5 (interface numbers per pipeline, serialising belongs to the cache).
- [Render graph v2 design](../render-graph-gpu-driven/render-graph-v2-design.md): 5.3 (background compile and swap, pre-warm), section 8 (channel packing, Q14.9), 16.4 (interim pipeline map).
- [Rendering composition exploration](../render-graph-gpu-driven/rendering-composition-exploration.md) (unification, uber fallback, Q14.7, Q16.4).
- [Lane policy design](../concurrency-fibers/lane-policy-design.md) (lanes, wait boost).
- Code (`render-graph-v2` worktree):
  - `Engine.Accel.Lang/Ir/Variant.hpp`
  - `Engine.Accel.Storage/HashedState.hpp`
  - `Engine.Accel.Compile/Pass/VkPipelineCompiler.hpp`
  - `Engine.Accel.Compile/Spec/GraphicsPassSpecification.hpp`
  - `Engine.Accel.Pipeline/Bind/BindLayout.hpp`
  - `Engine.Graphics.RenderGraph/Compile/InterfaceSource.hpp`
  - `Engine.Graphics.RenderGraph.Device/PipelineSource.hpp`
  - `Engine.Graphics.RenderGraph.Renderer/CachedPipelineSource.*` (was `AccelInterfaceSource.*`)
  - `Engine.Accel.Storage/Cache/{PipelineCache,ArtifactStore,PipelineCacheFiles,PipelineStateKey}.*`
  - `Engine.Accel.Pipeline/{PipelineArtifact,PipelineBackend}.*`
  - `Engine.Graphics.RenderGraph.Renderer/GraphRenderer.cpp`

## Artifact-driven backend build (W13.2 Task 9 revision, 2026-11-28)

Review folded 2026-11-28 (option-c-review.md): I1-I6, N1-N5

Owner ruling: legacy support is set aside. `PipelineArtifact` is the **only** input the Vulkan backend builds a pipeline from, on a T1a hit and on a miss. This aligns with W14.2, which removes the legacy lowered `rep`.

- **Full compile**: source → resolve → layout → emit (spirv-opt at `Tier::eBuild` only; stored SPIR-V equals what is built) → `PipelineArtifact` → backend build.
- **T1a hit**: load `PipelineArtifact` → backend build.

The first hit-path attempt fed stored SPIR-V into the current builders and aborted in `MappedBindings::outboundLocation` (`VkModuleSource.hpp:68`): those builders read the lowered `rep`, which an artifact lacks. That lookup is a leftover. The emitter already writes every location into the SPIR-V, and `linkVk` reads the first `VkBindLocation` of a vertex input (the one `lowerToIntermediate` adds), so `MappedBindings` drops out.

### A. What the builders consume, and the artifact field for each

| Read today | From | Artifact field |
|---|---|---|
| SPIR-V words per stage | lowered `Intermediate` | `stages[i]` |
| Stage flag, stage order, tessellation present | `StageDerivat::getFlagBits` | `flags[i]` |
| Inbound/outbound locations (`MappedBindings`) | rep symbols | none: already in the SPIR-V |
| Descriptor set layouts (`resolveBindLayouts`) | `BindElement::symbol->var` | `layout[]`: uniform→`eUniformBuffer`, storage→`eStorageBuffer`, texture→`eTexture`, sampler→`eTextureSampler`, storageImage→`eStorageImage`; other classes (e.g. `eAccelerationStructure`) → `eUniformBuffer` as today (shortcut) |
| Descriptor stage flags | `eAll` | not stored: `eAll` (unchanged, do not narrow in commit 4) |
| Push constant ranges | `BindLayout::constants` | `constants` |
| Colour blend attachment count | rep of the last stage | `interfaces[last]` outputs except `depth` |
| Depth/stencil load/store | rep of the last stage | `interfaces[last]` ids `depth`/`stencil` |
| Vertex attributes (location, offset, format), stride | rep of the first stage (first `VkBindLocation`), `uivertex` workaround | **new** `vertexInput` |
| Raster, blend, depth ops, formats | `GraphicsPassSpecification` | not stored: `FixedState` / caller spec |
| Spec constants (baked in SPIR-V) | none | **new** `specConstants` |

The produced pass exposes `getBindingLayout()` (id, `SymbolId`, `BindType`, `drvAux`) from `layout[]` with `symbolId = SymbolId::from(id)` (same value as today), constants from `constants`, and the Vulkan handles. Stage derivats stay empty; modules are destroyed after create. `interfacesOf` and `EffectCompileResult::alias` stay derived from the effect.

Gaps closed here: the `linkVk` asserts (colour count, depth/stencil without a format, create results) and the `resolvePushConstants` non-empty stage mask assert become null returns, because the data may come from disk. Compute, mesh and raytracing stay stubs.

### B. New artifact fields (plain data)

```cpp
enum class VertexRate : u8 { eVertex, eInstance };
struct VertexAttributeRecord { String id; u32 location = 0uL; u32 offset = 0uL; u32 format = 0uL; /* VkFormat value */ };
struct VertexInputRecord { u32 stride = 0uL; VertexRate rate = VertexRate::eVertex; Vector<VertexAttributeRecord> attributes; /* binding 0 */ };
struct SpecConstantRecord { String id; u32 constantId = 0uL; };
/* PipelineArtifact gains: VertexInputRecord vertexInput; Vector<SpecConstantRecord> specConstants; (sorted by id, constantId == index) */
/* the tier (eDev/eBuild) is part of the T1a key, so a stored artifact never mixes optimized and unoptimized SPIR-V */
[[nodiscard]] constexpr bool isVertexAttribute(ref<const lang::ir::InterfaceEntry> e_) noexcept { return e_.mode == lang::ir::BindMode::eForward && e_.input; }
```

No stage-location field. `isVertexAttribute` includes implicit forward inputs, as legacy `linkVk` and `lowerToIntermediate` do (each gets a location and needs a vertex offset; verified 2026-11-28, commit-3 fixup). `BindElement` becomes `{ String id; lang::SymbolId symbolId; BindType type; }`, replacing the symbol pointer.

### C. Format version 2 and loader rules

`cacheFormatVersion = 2uL` at this revision (4 as built, section 13); older files are discarded whole. Payload appends `u32 stride, u8 rate, u32 count` + per attribute `string id, u32 location, u32 offset, u32 format` (min 16 B), then `u32 count` + per spec constant `string id, u32 constantId` (min 8 B). New limits: `maxDescriptorSets = 4uL`, `maxVertexAttributes = 32uL`, `maxVertexStride = 4096uL`, `spirvMagic = 0x07230203uL`. A failed rule drops that entry only.

- `stages[i]`: at least 5 words, `words[0] == spirvMagic`. `flags`: distinct.
- `interfaces.size() == stages.size()`; `interfaces[i].stage` matches `flags[i]`.
- `layout`: (set, binding) and id unique; set below `maxDescriptorSets` (checked first, before the id lookup); sets dense from 0 (the producer emits set 0 only) and set count <= `maxDescriptorSets`; per set bindings exactly 0..n-1; each id is a non-forward entry (input or output) of some interface, and its `BindType` equals `bindTypeOf(cls)` regardless of `input` (written storage buffers/images are `input == false`); an id whose entry class is `eNone`, `ePushConstant` or `eWorkgroup` is rejected.
- `constants`: offset and size multiples of 4, size > 0, `stages != 0` and within the union of `flags`.
- `vertexInput`: rate in range; count at most `maxVertexAttributes`, locations below it and unique; format non-zero; `stride <= maxVertexStride`, `stride > 0` and `offset < stride` with attributes; no attributes means `stride == 0` and the builder creates no binding description (same as legacy `linkVk`, which emits no binding without attributes); empty without a vertex stage; otherwise ids equal the `isVertexAttribute` entries.
- `specConstants`: ids strictly ascending, `constantId == index`, id set equals the union of `interfaces[*].specConstantIds`.

At build (needs the device or spec): vertex format supports `eVertexBuffer`; graphics shape (2 to 5 stages, vertex first, fragment last); colour count vs fixed state; depth/stencil vs formats. Any failure makes the hit unusable and falls back to a full compile.

Hostile-file tests: FormatVersion1Rejected, RoundTrip (new fields), HugeAttributeCountRejected, SpirvHeaderRejected, DuplicateStageFlagRejected, InterfaceCountMismatchRejected, InterfaceStageMismatchRejected, LayoutDuplicateSlotRejected, LayoutDuplicateIdRejected, LayoutBindingGapRejected, LayoutIdNotABindEntryRejected, LayoutTypeClassMismatchRejected, LayoutWrittenStorageBufferAccepted, LayoutSetBoundRejected, PushConstantEmptyStagesRejected, PushConstantAlignmentRejected, PushConstantForeignStageRejected, VertexRateEnumRejected, VertexLocationBoundRejected, VertexDuplicateLocationRejected, VertexOffsetBeyondStrideRejected, VertexStrideBoundRejected, VertexUndefinedFormatRejected, VertexAttributesWithoutVertexStageRejected, VertexAttributeSetMismatchRejected, SpecConstantUnsortedRejected, SpecConstantNotDenseRejected, SpecConstantInterfaceMismatchRejected.

### D. Producer

`artifactOf(ResolvedPipeline, flags) -> std::expected<PipelineArtifact, Diagnostics>` in `Stage/StageIr`, right after `composePipelineIr`: SPIR-V and interfaces from `lowered[i]`, layout as the sorted union of slots (replaces `appendBindLayout`), push merge, spec constants from the layouts, BindType via `bindTypeOf(cls)` regardless of `input` (fix `bindTypeOf` in commit 3), vertex input from the lowered stage-0 `rep` as `linkVk` does today: location and offset from the first `VkBindLocation`, format `vertexFormatOf(var.type.scalarType, override)`, plus the `uivertex` stride rule moved from `linkVk` (shortcut: reads the lowered rep, W14.2 replaces it with an ir-type version; `legacyType` stays file-local in Lower.cpp, `vertexOffsetsOf`/`inputLocations` re-derivation drops out). `StageComposer::compose` returns the artifact. `EffectCompiler::compile(request, hit, capture)`: build the pass, take `*hit` or compose, build; a failed hit composes and builds again; a miss copies to `*capture`. `compile(request)` is the same with no hit/capture, so every caller (legacy subpasses, ReflowPass, GPU harness) builds from an artifact.

### E. Builder interface

```cpp
[[nodiscard]] virtual smr<const AccelerationPipeline> compile(
	cref<smr<const EffectSpecification>> specifications_, mref<smr<AccelerationPipeline>> pass_, ref<const PipelineArtifact> artifact_
) const = 0; // PassCompiler; null when the artifact does not fit the spec or the device
```

`GraphicsPassSpecification` stays the state input (legacy callers pass render passes; `VkPipelineBackend` converts `FixedState`). A file-local `createModule(std::span<const u32>)` replaces `VkModuleSource`. Deleted in commits 4 (builder/compiler families, `appendBindLayout`) and 5 (rest), verified user list: `ModuleSource`, `VkModuleSource`, `MappedBindings`, `VkBindingLocation`, `ModuleBuilder`, `VkModuleBuilder`, `DxModuleBuilder`, `ModuleCompiler`, `VkModuleCompiler`, `DxModuleCompiler`, `VkCompiledModule`, `hydrateStages`, `hasDepthBinding`, `hasStencilBinding`, stage-based `linkStages`, `appendBindLayout`, `ModuleTargetStage` and `toModuleTargetStage` (StageIr.hpp/.cpp, no callers), `SpirvByteCode` (used only inside Module/), the module parameters of `EffectCompiler` and the factories in `VkEffectCompiler.cpp`/`DxEffectCompiler.cpp`. Kept: `CompiledModule`/`StageModule` (StageDerivat and RenderGraph.Legacy/test.cpp still build them; only `VkCompiledModule` goes), authored-stage `rep`/`Symbol`/annotations (effect enumeration, alias, material transformer), `VkBindLocationAnnotation` (vertex-offset authoring, variant key), `StageDerivat`, `VkVertexFormat.hpp`. The lowered stage-0 rep keeps one production reader (the producer's vertex input, shortcut); W14.2 deletes both.

### F. Commit split (each leaves build and suites green)

1. Cache plumbing (done, uncommitted; experiment edits in EffectCompiler, StageComposer, Variant, VkPipelineBackend hit path and VkPipelineBackendTest reverted).
2. Format v2: records, loader rules, tests in C (Storage only); tests use synthetic artifacts only (commit-1 captures lack `vertexInput`/`specConstants`).
3. Producer `artifactOf` + `bindTypeOf` fix; equivalence tests vs the legacy vertex rep and the layouts (the `appendBindLayout` comparison is rewritten or removed in commit 4) + loader round trip; capture uses it.
4. Build from artifact (miss path): `BindElement` `{id, symbolId, type}` with its readers (`VkScopedResourceTable`, translator, five subpasses), `PassCompiler::compile` signature in `VkPipelineCompiler` and `DxPassCompiler` (stub, signature only), `StageComposer`, `EffectCompiler`; deletes `ModuleBuilder`/`VkModuleBuilder`/`DxModuleBuilder`, the module compilers, the module parameters of `EffectCompiler`, the factories in `VkEffectCompiler.cpp`/`DxEffectCompiler.cpp`, `appendBindLayout` with its `StageComposerIrTest` uses and `StageComposer.cpp:97`; test migration; full GPU suite + `MissBuildsFromCapturedArtifact`.
5. Hit path + cleanup: fallback on null build, `layoutCacheSize()` test hook, remaining deletions (`ModuleSource`, `VkModuleSource`, `MappedBindings`, `VkBindingLocation`, `VkCompiledModule`, `hydrateStages`, `hasDepthBinding`, `hasStencilBinding`, `linkStages`, `ModuleTargetStage`, `SpirvByteCode`), hit/fallback GPU tests, end-to-end `hitsT1a == 1`.

Behaviour changes accepted in commit 4 (review 2026-11-28): the colour attachment count skips `stencil` and non-forward fragment outputs (legacy counted every last-stage output except `depth`), and each colour attachment uses its own blend state (legacy always used index 0). Descriptor set layouts and the pass's `BindLayout` are built in `linkVk` from `layout[]`/`constants` on every build, so a T1a hit needs no composer.
### G. Open questions

- **Q-A Vulkan format values in the artifact** — store VkFormat values for W13.2. No neutral vertex-format enum exists; another backend maps the value or treats the hit as unusable.
- **Q-B One vertex binding** — keep one; widen it when vertex layout moves into `FixedState`.
- **Q-C Store spec constant ids** — store and validate; S16 builds `VkSpecializationInfo` from them.
- **Q-D Dev-tier `spirv-val` on loaded SPIR-V** — add it in commit 5; the directory is user-writable and drivers do not validate.
- **Q-E Unusable stored artifact** — stays until Task 11b retire (pointer stability).
- **Q-F Legacy subpasses on the new path** — yes, one path.
- **Q-G `BindElement` drops the symbol pointer** — yes, in commit 4.
- **Q-I `interfacesOf`** — stays derived from the effect.
- Risk: depth/stencil detection still matches ids `depth`/`stencil` (unchanged behaviour).

## 13. As built (W13.2, 2026-11-30)

- **Where.** `PipelineCache`, `ArtifactStore`, the cache files and `PipelineStateKey` live in `Engine.Accel.Storage/Cache/`. `PipelineArtifact` and `PipelineBackend` live in `Engine.Accel.Pipeline`. `CachedPipelineSource` in `Engine.Graphics.RenderGraph.Renderer` adapts the cache to the render graph.
- **Directory.** Per user (`%LOCALAPPDATA%`, injectable, Win32 guard). Artifacts are shared across that user's GPUs; the driver blob is per GPU. No machine-wide cache. **Decided:** O3.
- **Key.** Graph features are in neither the memory key nor the disk key, as section 3.1 says. Features reach a pipeline only through the shader key (the composed source). Two feature sets with the same shader key share one entry. The backend request carries no specialisation yet, so hashing features would only make duplicate pipelines. This replaces the earlier memory-key-only build (O1); the test is `FeaturesShareEntryUntilTheShaderKeyDiffers`.
- **Versions.** `accelToolchainVersion = 2`, `cacheFormatVersion = 4`. Bump the toolchain version when the emitter, the layout pass or the Build-tier recipe changes output; bump the format version when the file layout changes. The first run after a bump recompiles everything once.
- **Save point.** Saved when the frame driver is torn down. **Decided:** O2 asked for level unload and the draining `stop()`; that is not built, so a crash loses the session's new pipelines.
- **Retire.** Per-entry run stamp as in section 7; T1a has no size cap, so the file grows until entries retire (O4).
- **Raster state.** A pass declares raster state; the defaults reproduce the previous depth state. **Decided:** O5.

- **Plan rulings (2026-11-28, folded in).** O1, O2 and O5 as recommended (O1 later became "features in neither key", above). O3: per user, not per machine. O4: eviction deferred, but a retire mechanism is required (run stamp per T1a entry, dropped after N runs or D days on save). The rendering spec (colour formats, depth and stencil format, view mask, samples) is part of the pipeline request key; the pass declares the mask (S2). Deviations kept for now: `GraphicsPassSpecification` stays for the legacy callers, `PassPipelineDesc` lives in `Engine.Graphics.RenderGraph`, backend types sit in `Engine.Accel.Pipeline`. The legacy shim is translation-only, no v2 type takes a legacy type, and it goes with the legacy deletion (#298). Q-P1 (who builds real pipelines) is answered by `CachedPipelineSource`.
- **Open.** Save on level unload and the draining stop (#308); cache shortcuts (#332, #333); SPIR-V layout check (#288); sleep-based test negatives (#291); teardown, temp-file and seed hardening (#292). The render graph side is in the [system page](../../systems/render-graph/index.md#pipelines). Frame-safe resource access, which will retire replaced GPU data, is #360.
