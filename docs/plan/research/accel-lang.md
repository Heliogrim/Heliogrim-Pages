# Research: Accel Lang, Shader IR, Variants, Pipeline Cache

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/accel-lang.md) and [work packages](../work/accel-lang.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves the open and future chunks: W11.5 (language extensions B1-B9, IR shape), W11.6 (value-range analysis, IR side only), W11.7 (ISA measurement loop, `spirv-opt` recipe), W12.1 (pipeline kinds), W13.1/W13.2 follow-ups (variant policy, pipeline library gate Q13.1, async compile and swap), shader hot reload (touches S48), and issue [#288](https://github.com/Heliogrim/Heliogrim-Engine/issues/288) (verify a cached artifact's layout, push constants and interfaces against the SPIR-V decorations).

Skipped on purpose: the direct SPIR-V backend (W11.2/W11.3 done; references and licences already in [research-spirv-backend](../sources/research-spirv-backend.md): Tint writer, naga `spv-out`, Klimis POPL 2023, WGSL uniformity, Rosemann POPL 2021, Slang licence check); the pipeline cache design itself ([pipeline-cache-design](../../architecture/pipeline-cache-design.md), merged); JIT (S60 closed, Q60.1; LLVM ORCv2 verified in [research-tooling section 2](../sources/research-tooling.md)).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| IR shape | Keep SSA with block parameters and explicit structured merge operands (Slang IR, Tint IR agree) | Hoisted, deduplicated types/constants (Slang); capability set per IR stage (Tint); MLIR-style target-environment object for feature gating | Becoming an MLIR dialect | Adopting LLVM/MLIR/NIR as the IR; Slang or naga as a dependency (Q11.2) |
| Optimiser | `spirv-opt` performance recipe plus semantic passes (matches Q11.3) | Targeted pass lists (spec-constant fold, DCE, CCP) as a cheaper Build-tier recipe, gated by W11.7 | Loop passes (fusion, fission, LICM) | An in-house generic optimiser |
| Variants | Spec constants for value switches; link-time or IR-level specialisation to share front-end work; uber fallback while a variant compiles | Spec constants for control flow in hot shaders (measured 4.4% on a toy) | Uber-only (Dolphin style) as a tier | Preprocessor-style permutation of the front end |
| Pipeline precompile | App-side async compile with skip/fallback (UE PSO precaching shape); disk cache of driver blobs | `VK_EXT_graphics_pipeline_library` fast-link then optimise (VS/FS parts only in Valve's use); `VK_KHR_pipeline_binary` for app-owned cache | `VK_EXT_shader_object` (no RT; mixed with pipelines) | Pipeline derivatives; bundling a recorded PSO list as the only strategy |
| Hot reload | Content-hash staleness check, rebuild PSOs on a reload event | Module-level binary cache with up-to-date check (Slang) | Live patch of running pipelines in the render graph | Embedding shaders and expecting reload |
| Reflection | Reflect over validated SPIR-V to verify cached artifacts (#288) | SPIRV-Reflect (Apache-2.0, C) or an own walker over the same SPIR-V | SPIRV-Cross reflection for a larger tool need | Trusting stored layout without checking |

## IR design (Serves: W11.5, W11.6, W12.1; Q11.2 stays closed)

- Slang's IR (`docs/design/ir.md`) uses block parameters instead of phi, bans critical edges, keeps the CFG implicit (successors from terminator operands) and records structure by making the join point an operand of the branch, not a separate merge instruction. Loops store only the break target; continue code may be duplicated. Types, constants and "hoistable" instructions such as `Specialize` live at the outermost scope where their operands exist and are always deduplicated by the builder. Generics are ordinary instructions "that do computation at the type level"; specialisation runs after linking. The serialisation format is a stated goal, not a described design.
- Tint's IR (Chrome, shipped) takes the same line from the WGSL side: flattened expressions, blocks that end in terminators, no phi (values pass through terminators and block parameters), three control instructions (`If`, `Loop`, `Switch`) that own their blocks, a validator that runs after every transform in debug only, per-backend `raise/` transforms, and a capability set that makes a transform ICE on IR it does not expect. It rejected LLVM and NIR as IR because they change over time, are too low-level and lose the structure needed to emit high-level targets. Only SPIR-V is a near match for the lowered form.
- MLIR's SPIR-V dialect models `OpPhi` as block arguments and merge instructions as regions (`spirv.mlir.selection`, `spirv.mlir.loop` yielding values), attaches capabilities, extensions and resource limits through one `#spirv.target_env` attribute used to filter legal ops, and carries decorations as attributes and layout in types. Round-trip equivalence of serialisation is explicitly not guaranteed. The dialect is the lowering target of GPU/Arith conversions, not a shader language front end.
- Take-away for ASL: the three independent IRs converge on block parameters plus structured regions with explicit merge targets, which is what the existing Heliogrim IR plans already say ([design 7](../../architecture/accel-lang-design.md#7-spir-v-backend)). The portable lessons are the target-environment object (feature analysis gated against a device profile, matches `FeatureAnalysis`), builder-level deduplication of types and constants, and a validator that runs per pass in debug.
- Cost warning: MLIR as a dependency is a large LLVM build and a second toolchain; Tint documents exactly this as the reason it stayed in-house. No Heliogrim constraint (clang-cl, in-house shader toolchain) argues the other way.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Slang IR design doc | 2018+, Slang repo (Apache-2.0 WITH LLVM-exception; read for ideas only per Q11.2 note) | full | Should (as reading) | Block-param SSA, join as operand, hoisted/deduplicated global values map directly to ASL's needs |
| [2] Tint IR doc | 2023+, Dawn docs (BSD-3) | full | Should (as reading) | Production proof of an in-house structured SSA IR with per-transform validation |
| [3] MLIR SPIR-V dialect docs | LLVM docs (Apache-2.0 WITH LLVM-exception) | full (first 100k of 577k chars) | Can (as reading), Ignore as dependency | Target-env capability filtering is worth copying as an idea; the dependency is not |
| [4] Lattner et al., MLIR, CGO 2021 | arXiv 2002.11054 | abstract | Revisit | Only if ASL grows several abstraction levels or CPU back ends |
| [5] naga README (MIT OR Apache-2.0) | wgpu repo | abstract | Can | Second small readable SPIR-V emitter to compare; Rust, so read-only |

## Optimiser passes (Serves: W11.7; Q11.3 decided)

- SPIRV-Tools lists 67 passes; the relevant groups are spec-constant handling (set default, freeze, fold `OpSpecConstantOp`/composite, unify, DCE), code reduction (exhaustive inlining, local access-chain to insert/extract, load/store elimination, ADCE, dead-branch elimination, block merging, common uniform-load elimination, deduplication of capabilities/types/decorations), CCP, if-conversion, and loop fission/fusion/LICM/unroll. The README states that transforms "are not guaranteed to actually improve any given metric"; recipes are `-O` (performance) and `-Os` (size). Licence Apache-2.0.
- Already measured in this repo (work page W11.3): performance recipe 17151 to 10786 words in 953 ms on 21 shaders, Debug. No GPU timing exists yet; the page above shows why W11.7 must supply it.
- The spec-constant passes are exactly the "specialisation-constant folding into variants" of Q11.3, so a variant compile can call them instead of an in-house folder.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [6] SPIRV-Tools README (Apache-2.0) | Khronos, current | full (README) | Should | Spec-constant fold/freeze and DCE give variant specialisation for free; recipe choice is W11.7's measurement |

## Variant and permutation management (Serves: W13.1 follow-ups, W16.1 uber analysis)

- Three mechanisms, not exclusive: offline or runtime source permutation, specialisation constants, and an uber shader that branches on a runtime value. NVIDIA's guide says spec constants "may" reduce instructions and registers and can replace offline permutations (less shipped bytecode), and recommends starting with "more general pipelines" that compile fast and generating specialisations afterwards. That is the owner's ruling (uber fallback, then variant) stated by a vendor.
- Arm and the Khronos samples (derived from Arm's best-practice samples) treat spec constants as the default tool; the Khronos sample reports a 4.4% gain in a very simple sample and more for loop-heavy shaders (SSAO). One mobile-class sample: non-transferable to RDNA3/Ada numbers. Limit: constants cannot change the shader interface (vertex attributes, resource declarations); those still need a permutation.
- Every distinct constant set is still a pipeline compile in the driver; spec constants save shipped bytes and build time, not runtime compile work. Over-specialisation inflates the build matrix (single-author blog on RDNA4, pointer only).
- Slang's link-time specialisation compiles modules once to binary IR and supplies `extern`/`export` constants and types at link time, so parsing, checking and IR generation are shared across variants; the page says plainly that the number of variants does not shrink and backend work (link, optimise, codegen) repeats per combination. This maps to caching the merged ASL module once and making the specialisation set part of `VariantKey`, which is the existing design.
- Shipped evidence for uber + background specialisation: Dolphin's hybrid mode renders with a compiled ubershader immediately and compiles the specialised shader in the background (author blog, 2017, hardware-state interpreter on a GPU; page returned 403, so listed from the search summary only; its cost numbers could not be read). Unreal 5.x PSO precaching is the same shape without an uber: draw is skipped or a default material shown until the PSO is ready ([7]).
- Counter-evidence worth recording: Valve's GPL article cites DOOM 2016 and DOOM Eternal as keeping PSO counts small and advises "new engines should reconsider using large numbers of shader permutations". This is advice to cap permutations at the source; the owner ruling accepts runtime-unknown permutations, so the cap belongs in the S16 permutation hook (see Tension).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [7] Epic, PSO Precaching (UE docs) | 2023-26, Epic docs | full | Should | Shipped design: collect PSOs at load, compile async, skip draw or default material, "too late" counter; default 20 ms hitch threshold |
| [8] NVIDIA, Vulkan Dos and Don'ts | NVIDIA dev blog | full | Should | Vendor guidance: spec constants replace permutations, generic first then specialise, async creation |
| [9] Vulkan Samples, specialization constants | Khronos/Arm, 2019+ | abstract (via search summary) | Can | 4.4% on a toy sample, mobile; shows direction not size |
| [10] Slang user guide, link-time specialisation | shader-slang.org | full | Can | Front-end sharing across variants; does not reduce variant count |
| [11] Dolphin, Ubershaders | 2017, dolphin-emu.org | listed | Revisit | Hybrid uber+specialised proof, but fixed-function hardware state; read the body before using any number |
| [12] Valve Fossilize and Steam shader pre-caching | Phoronix and Valve GitHub issues | listed | Revisit | Crowd-sourced pre-caching is a distribution idea (Q13.5 seed cache); issues show 4.3 GB caches pruned by the NVIDIA driver and 22 GB RAM replay: pointers, not evidence |

## Pipeline precompile and caching (Serves: W13.1, Q13.1, W12.1)

- **Graphics pipeline library** (Valve, Source 2, author article on Khronos blog): four parts; vertex and fragment shader libraries compiled at material load need only SPIR-V plus a pipeline layout when dynamic state and dynamic rendering (core 1.3) are used; vertex-input and fragment-output interfaces carry no shader code and are created at draw time (fewer than 40 of each in one measured workload). Valve links without `LINK_TIME_OPTIMIZATION_BIT` first, then builds the optimised link on a background thread and swaps it, which needs `RETAIN_LINK_TIME_OPTIMIZATION_INFO_BIT` on the libraries. Fast-link is reported by "at least all the desktop vendors" (NVIDIA, AMD, Intel). No hitch numbers are published. Valve uses GPL for VS/FS only; tessellation or geometry pipelines fall back to full PSOs. Mesh/task and RT pipelines are not covered by the article; check the extension spec before a Should for mesh. Prior verification of the 50% fast-link penalty is in [research-tooling](../sources/research-tooling.md).
- Valve also notes full PSOs built ahead of time remain the only way to guarantee no hitch; GPL narrows, not closes, the gap. It needed `INDEPENDENT_SETS_BIT` and a shared "uber set" for set 0.
- **`VK_KHR_pipeline_binary`** (proposal document): app-owned per-pipeline binaries instead of an opaque `VkPipelineCache`: capture, extract key and blob, store, restore, build with `VkPipelineBinaryInfoKHR` (shader modules ignored; the create info must otherwise match). Keys are at most 32 bytes; a global key invalidates the store when device-creation state changes. An internal-cache lookup can answer `VK_PIPELINE_BINARY_MISSING_KHR` early, which lets an app avoid an I/O stall. It enables LRU bounds, dedup and building without SPIR-V. The proposal gives no vendor support status, and its example code has inconsistencies; adoption depends on driver coverage on RDNA3/Ada (unverified).
- **`VK_EXT_shader_object`**: per-stage `VkShaderEXT`, state fully dynamic, linking optional; conformance requires draws at most 150% of CPU time of fully static pipelines (120% of maximally dynamic) and compute no slower. No ray-tracing support at launch. Binary retrieval works without SPIR-V. It removes pipeline permutation explosion and could replace the whole T2 library tier, but costs per-draw state setting CPU time and has no RT answer; because a GPU-driven renderer issues few draws, the CPU cost matters less here. Mesh/task coverage and current driver parity on RDNA3/Ada not verified.
- **UE PSO precaching** limits are the useful design warnings: components such as landscape cannot delay proxy creation (pop-in or hitch unless the loading screen waits), compile threads contend with gameplay (default 75% of hardware threads, up to 2 GB per compiling thread), precached PSOs are dropped after compile to save memory and later driver-cache retrieval can take milliseconds on some IHVs, unpruned PSO memory can reach hundreds of MB or GBs. Compile from an empty driver cache: under a minute on medium CPUs (Epic's figure, UE content).
- Hitch gate evidence: the repo's design already gates GPL on measured time-to-correct-variant (Q13.4); none of the sources provide a transferable threshold except UE's 20 ms default hitch limit.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [13] Valve, Reducing draw-time hitching with GPL | 2022, Khronos blog | full | Can | Best shipped account; VS/FS only; no numbers; fits Q13.1 as a later tier |
| [14] VK_EXT_graphics_pipeline_library proposal | Khronos Vulkan docs | full (see research-tooling) | Can | Already verified; 50% fast-link penalty is the swap rationale |
| [15] VK_KHR_pipeline_binary proposal | Khronos Vulkan docs | full | Can | App-owned binaries fit a content-keyed `VariantKey` store better than an opaque cache; check driver support first |
| [16] VK_EXT_shader_object blog and spec | 2023, Khronos | full (blog), listed (spec) | Revisit | Kills permutations but no RT, mixed use allowed; trigger: measured GPL gain below threshold or driver parity confirmed |
| [7] UE PSO precaching | see above | full | Should | Skip/fallback design and the "too late" counter are directly reusable |

## Shader hot reload (Serves: S48 interplay, W13.2 invalidation)

- Evidence is thin; no peer-reviewed or conference source was found for shader reload specifically. Two practical points are established by primary documents.
- Slang: modules serialise to binary IR; `isBinaryModuleUpToDate` and a `UseUpToDateBinaryModule` option rebuild stale modules from source. Caveat: standalone binaries without source are accepted as up to date and version/option compatibility is not checked because the content hash is not compared. Lesson for ASL: the staleness test must compare a content hash of source plus compiler options plus toolchain version, which is what `VariantKey` and the cache version bump already do.
- Wicked Engine (engine author's documentation; read via search summary only, so listed): one shader folder, `ReloadShaders()` on demand, automatic background reload via checking registered shaders for staleness, custom shaders keep IDs across reloads but their PSOs are not rebuilt by the engine (the app rebuilds on a reload event), and embedded shaders cannot be reloaded. Lesson: reload is an event that invalidates pipelines by key; embedded or cooked shaders in Build tier opt out by design.
- Fits Heliogrim: the pipeline cache's content keys make reload equal to a key change, and the async-compile-and-swap path already serves the old pipeline while the new one compiles.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [10] Slang link-time specialisation page | shader-slang.org | full | Can | Binary-module staleness model, with a documented hole (hash not compared) |
| [17] Wicked Engine docs and PR #250 | turanszkij/WickedEngine | listed | Can | Same author ships the reload; use as pointer, read before citing |

## SPIR-V reflection (Serves: issue #288, W11.3 InterfaceDesc)

- #288: a pipeline-cache hit builds layouts, push-constant ranges and vertex input from the stored artifact and never compares them with the decorations in the stored SPIR-V; a stale or hostile entry reaches the driver (UB, device loss). `spirv-val` already runs on every hit. The needed check is: enumerate descriptor set/binding/type, push-constant block size and Location from the SPIR-V and compare with the artifact.
- SPIRV-Reflect: single C source plus header, Apache-2.0, Vulkan-enumerate-style C API with a C++ wrapper; descriptor bindings (also per entry point), push-constant block size and full layout, input/output variables, binding remap. It "assumes valid SPIR-V", so it must sit behind the existing `spirv-val`. Last NEWS entry July 2023; 36 open issues; README says nothing on specialisation constants, supported SPIR-V versions or multiple entry points: all unverified, needs a spike on Heliogrim's emitted modules (mesh, ray query, `PhysicalStorageBuffer`, runtime arrays with `NonUniform`).
- SPIRV-Cross: reflection is a core, advertised use case, Apache-2.0, actively maintained, but the C++ API is not ABI-stable and the library is a cross-compiler; far larger than needed for a verification check.
- An own walker: the engine already writes the decorations it checks, so the reverse direction is a small pass (OpDecorate, OpMemberDecorate, OpTypePointer storage classes, OpEntryPoint interface list). It stays within the repo's dependency discipline, can handle every extension the IR emits, and shares code with the emitter's tests. Cost: maintaining a second parser of the same module format.
- Either way the check belongs on the cache hit path; consider also running it as a unit-test property (emit, reflect, compare with `InterfaceDesc`) so the two descriptions cannot drift.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [18] SPIRV-Reflect (Apache-2.0) | Khronos GitHub, 2017+ | full (README) | Can | Smallest vendorable option; coverage of newer stage/extension features unverified |
| [19] SPIRV-Cross (Apache-2.0) | Khronos GitHub | full (README) | Ignore (for #288) | Reflection works but the dependency is far larger than the check |
| Own walker over validated SPIR-V | n/a | n/a | Should (default input) | Smallest surface, covers every extension the emitter writes; spike needed to size it |
| [6] SPIRV-Tools | see above | full | Can | Its reflection-related building blocks (module parsing and IR) are present if a walker is wanted without writing a parser |

## Tension with rulings

- **Q11.2 (Slang neither oracle nor backend)**: no conflict. Evidence here uses Slang only as reading (IR design, link-time specialisation); licence is Apache-2.0 WITH LLVM-exception, so reading is free and nothing is copied.
- **W13.1 owner ruling (permutations unknowable at cook time)** versus Valve's advice to keep permutation counts small (DOOM-style): not a conflict, but the cap has to live in the S16 permutation hook; recorded so the design does not assume cook-time enumeration is a viable fix.
- **Q13.1 (GPL after measurement)**: consistent. The evidence does not give a transferable hitch number, so the measurement stays necessary; shader objects are a competing candidate if GPL measures poorly and ray tracing is not required in the same path.
- **Q12.1 (work graphs only an enum value)**: unaffected; nothing found in this pass changes it.

## Gaps

- No transferable first-use hitch numbers (GPL, pipeline binaries, shader objects) on RDNA3/Ada; needs the W13.2 hitch counter on an optimised build, never Debug.
- Dolphin ubershader body, Epic's "Game Engines & Shader Stuttering" article, Godot Vulkanised 2024 slides and the Wicked Engine docs could not be read in full (403, empty body, binary PDF respectively); a later pass can fetch them through another route.
- Ray-tracing pipelines and mesh/task through GPL and shader objects: spec text not read in this pass.
- SPIRV-Reflect behaviour on spec constants, multiple entry points and mesh/RT modules: unknown; needs a spike on emitted modules.
- Hot reload has no strong engineering source beyond engine docs; a Slang or Unreal editor-side account may exist.
- No measurement of which `spirv-opt` passes matter on GPU time: W11.7 is the answer; a candidate pointer is the Arm/Khronos spec-constant results for loop-heavy shaders.

## Sources

1. Slang project. IR design. `docs/design/ir.md`, shader-slang/slang. https://github.com/shader-slang/slang/blob/master/docs/design/ir.md (Apache-2.0 WITH LLVM-exception)
2. Dawn/Tint team. Tint IR design. https://dawn.googlesource.com/dawn/+/refs/heads/main/docs/tint/ir.md (BSD-3)
3. LLVM project. SPIR-V dialect. MLIR docs. https://mlir.llvm.org/docs/Dialects/SPIR-V/ (Apache-2.0 WITH LLVM-exception)
4. Lattner et al. MLIR: A Compiler Infrastructure for the End of Moore's Law. arXiv:2002.11054, CGO 2021. https://arxiv.org/abs/2002.11054
5. gfx-rs. naga README. https://github.com/gfx-rs/wgpu/tree/trunk/naga (MIT OR Apache-2.0 as recorded in [research-spirv-backend](../sources/research-spirv-backend.md); licence not stated in the README)
6. Khronos. SPIRV-Tools README and optimiser pass list. https://github.com/KhronosGroup/SPIRV-Tools (Apache-2.0)
7. Epic Games. PSO Precaching for Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/pso-precaching-for-unreal-engine
8. NVIDIA. Tips and Tricks: Vulkan Dos and Don'ts. https://developer.nvidia.com/blog/vulkan-dos-donts/
9. Khronos Vulkan Samples. Utilizing Specialization Constants. https://docs.vulkan.org/samples/latest/samples/performance/specialization_constants/README.html (listed via search summary)
10. Slang project. User guide, link-time specialisation and module caching. https://shader-slang.org/slang/user-guide/link-time-specialization.html
11. Dolphin team. Ubershaders: A Ridiculous Solution to an Impossible Problem. 2017. https://dolphin-emu.org/blog/2017/07/30/ubershaders/ (listed)
12. Valve. Fossilize and Steam shader pre-caching: Phoronix report https://www.phoronix.com/news/Steam-Vulkan-Shader-Pre-Cache; Fossilize https://github.com/ValveSoftware/Fossilize (listed; issues are pointers only)
13. Valve (Source 2 team). Reducing draw time hitching with VK_EXT_graphics_pipeline_library. Khronos blog, 2022. https://www.khronos.org/blog/reducing-draw-time-hitching-with-vk-ext-graphics-pipeline-library
14. Khronos. VK_EXT_graphics_pipeline_library proposal. https://docs.vulkan.org/features/latest/features/proposals/VK_EXT_graphics_pipeline_library.html (verified in [research-tooling](../sources/research-tooling.md))
15. Khronos. VK_KHR_pipeline_binary proposal. https://docs.vulkan.org/features/latest/features/proposals/VK_KHR_pipeline_binary.html
16. Khronos. You Can Use Vulkan Without Pipelines Today (VK_EXT_shader_object). Blog, March 2023. https://www.khronos.org/blog/you-can-use-vulkan-without-pipelines-today; spec https://registry.khronos.org/vulkan/specs/latest/man/html/VK_EXT_shader_object.html (spec listed)
17. Turánszki. Wicked Engine documentation and PR #250 Unified Shader Compiler. https://github.com/turanszkij/WickedEngine (MIT; listed via search summary)
18. Khronos. SPIRV-Reflect. https://github.com/KhronosGroup/SPIRV-Reflect (Apache-2.0)
19. Khronos. SPIRV-Cross. https://github.com/KhronosGroup/SPIRV-Cross (Apache-2.0)
