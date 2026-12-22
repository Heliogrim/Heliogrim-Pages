# Post-processing chain design

**Status**: <span class="hg-status summary">design</span>. Revision 2.1, 2026-12-05. W23.1 ([materials, transparency, post](work.md)), issue [#103](https://github.com/Heliogrim/Heliogrim-Engine/issues/103). Rev 1 written 2026-12-03 with the owner away; rev 2 applies the owner rulings R1-R7 of 2026-12-05 (section 1); rev 2.1 applies the owner's round-2 rulings of 2026-12-05 (RW, C8, C9, C10, section 1). Every open point is a numbered owner call in section 19, each with a default or a marked recommendation (some have neither, as stated), or an open design gap in section 22. Nothing here is accepted yet.

Markers: **Ruling** quotes a Decisions row or an owner ruling. **Owner call N** points to section 19. **Proposal** is this design's answer, open for review. **Recommendation** marks a research lean, not a default.

### Revision 2.1 changelog

- Working space (round-2 ruling RW): call 40 **resolved** as a per-project setting, Rec.709 or Rec.2020, default Rec.2020; not a runtime switch. Realisation, ACEScg/AP1 as interchange only, and an engine survey (UE, CryEngine, Godot 4, Unity HDRP) in section 4.6; sections 1.1, 4.2, 13, 14, 16 and gap 3 follow.
- AgX (ruling C8): call 3 **rewritten**: a clean-room AgX from the published method, own matrices, range and curve, validated against own targets; fallback ACES 2.0 or PBR Neutral (both Apache-2.0). Sobotka, EaryChow and Godot data are prior art only, not used (section 6.1). The log range in 6.3 is no longer Sobotka's. Conflict 8 resolved; gap 2 closed. Ruling Q23.1 unchanged.
- FFT (ruling C9): call 44 **resolved**: own ASL compute FFT, Stockham radix formulation; VkFFT rejected. Conflict 9 resolved.
- Bloom (ruling C10): PSF source {physical, artistic} is orthogonal to realisation {FFT, fitted pyramid}; physical = aperture diffraction term plus lens scatter term; artistic parameters override for games; a mode switch recompiles (section 5.2). Conflict 10 resolved. Rev-2 fixes kept: scatter term only, before exposure; absent until W12.2, no stopgap.
- W12.2 (ASL compute pipelines, blocked): new owner call 46 proposes pulling it forward as a dependency of bloom, histogram exposure and the FFT (section 16).
- Tests (section 13): AgX validation targets, FFT against a CPU reference, both working-space settings. Licence table (section 23) updated. Calls 21 and 30 restated for the bloom modes; calls 1, 6, 8 and 41 annotated. No call is renumbered.
- Survey input `research-workspace-survey.md` lies beside the other research files (engine checkout, `.superpowers/sdd/2026-12-05-post-chain-rev2/`); its VERIFIED/UNVERIFIED marks are kept as given.

### Revision 2 changelog

- New: two paths, realtime first and cinematic as a tracked second path (section 1.1, R4).
- New: insertion seams instead of user slots (section 4.5, R5).
- New: working colour space and out-of-gamut display (section 4.6, R1); new owner calls 40 and 41.
- New: physical camera and physical light units (section 5.3, R2); new owner calls 42 and 43.
- Replaced: bloom. The rev-1 dual-chain blur (5.2) is rejected as the target (R3). New: one PSF builder, a physical FFT path and a realtime fit to the same PSF (section 5.2); new owner call 44; call 21 restated; bloom parts of call 30 restated.
- New: licence and patent screen for the new items (section 23); new owner call 45 (patent search).
- Code references (R7): the legacy renderer, `PostProcessPass`, `__Test__Renderer` and the legacy render graph are deleted (PR #369); render graph v2 is merged. Rewritten sections cite master `f4ed2f8db` (marker **F**). Other references keep **V** and are "read at rev 1 (`e3db167a0`)", not re-checked.
- Owner calls changed: call 1 gains option (c) ACES 2.0 and a new default; call 3 gains the Blender/EaryChow variant as traced; call 8 option (b) lists traced HDR forms; call 16 answered by R6 (seam only, deferred); call 21 restated for the PSF bloom; call 29 **retired (rev 2)**; call 30 bloom parts restated; call 31 option (b) facts refreshed; call 34 now realised through the physical camera (call 43); call 39 notes R5. No call is renumbered; 40 to 45 are new.
- Conflicts added: 8 (AgX licence vs Q23.1), 9 (FFT backend vs house rules), 10 (research-camera bloom lean vs R3).
- Review fixes (2026-12-05): bloom outputs only the scatter term, before exposure (5.2, 6.4); bloom is absent until W12.2, no stopgap (5.2, from R3); one working space for both paths, AP1 only as interchange (4.6, call 40); call 1 (c) wording, costs and licence revision; F line refresh in 2.2, 8.1, 8.2, 15, call 38.
- Research inputs `research-gamut.md`, `research-camera.md` and `research-bloom.md` lie in the engine checkout under `.superpowers/sdd/2026-12-05-post-chain-rev2/` (not in Pages); their tags are kept as given.

Code references name the commit they were read at:

- **F** = `master` at `f4ed2f8db` (rev 2 re-check, render graph v2 merged). Paths are below `src/`.
- **V** = branch `feat/render-graph-v2` at `e3db167a0`, read at rev 1. That branch is merged into master; a V line may have moved on F. Shader paths are below `assets/shader/`; `assets/` is not tracked in git (`.gitignore:46` ignores `[Aa]ssets/`, F), so shader lines come from the main checkout's files: owner call 27.
- **M** = `master` at `54e630cc8`, read at rev 1.

## 1. Intent and rulings

The engine has no post chain. Two shaders tone map inline, and the frame ends in a blit. #103 asks for a chain of render-graph fragments, HDR output, and jitter and motion vectors from the first version.

Binding rulings, verbatim from the work page Decisions tables:

- **Ruling Q23.1** (2026-11-09): "AgX (filmic) as the game view default; Khronos PBR Neutral for asset verification. The asset preview can switch between the two. Changeable later."
- **Ruling Q23.2** (2026-11-08): "Plan the upscaler seam but do not focus on it: relying on an upscaler means something upstream went wrong. FSR is the only free option worth integrating; no other vendor SDK."
- Owner rulings 2026-12-05 (binding, wording as given to this revision):
    - **R1 Working colour space**: "we need to find the optimal setup for high-end games, but we also still need to support for high-end cinematics to render correctly." Investigate how to correctly display or approximate saturated lights between Rec.709 and Rec.2020/ACEScg. Section 4.6.
    - **R2 Physical camera**: investigate an efficient physical camera model for cinematics and ultra-high-end rendering, plus a corresponding adoption for high-quality realtime. Section 5.3.
    - **R3 Bloom**: "we want the correct physical bloom", possibly a second bloom that stays high quality but runs in realtime. The cheap dual-chain blur (rev 1 section 5.2) is rejected as the target. Section 5.2.
    - **R4 Realtime first**: the chain becomes production ready for realtime first. Cinematic is a second tracked path; it may need a changed graph, and that change must stay possible. Section 1.1.
    - **R5 Order**: fixed, physically correct order; no user re-ordering. Insertion slots: nothing to insert now; whether v1 needs them is answered in section 4.5.
    - **R6 Upscaling**: FSR acknowledged, not wanted now; seam only. Sections 10.2, 11.
    - **R7 Code references** refreshed: legacy renderer, `PostProcessPass`, `__Test__Renderer` and the legacy render graph deleted (PR #369, master `f4ed2f8db`); render graph v2 merged.
- Owner rulings round 2, 2026-12-05 (binding, wording as given to this revision):
    - **RW Working space**: a project setting, Rec.709 or Rec.2020, per project, not runtime; default Rec.2020; no reimport on a switch. Section 4.6, call 40.
    - **C8 AgX**: "clean-room implementation from the published method (log encode, inset, sigmoid, outset); no Sobotka/EaryChow constants or LUT data; own derived matrix/range/curve validated against own targets. If not achievable, fall back to the next-best permissively licensed operator (ACES 2.0 Apache-2.0 / PBR Neutral Apache-2.0)." Section 6.1, call 3.
    - **C9 FFT**: "own ASL compute FFT (Stockham radix), no VkFFT." Section 5.2, call 44.
    - **C10 Bloom**: artistic control required: a dual setup, physical PSF (diffraction term from the aperture plus scatter term from lens parameters) or an artistic game PSF that overrides it; "PSF source {physical, artistic} is orthogonal to realisation {FFT, fitted pyramid}"; a mode switch recompiles, a cache hit after. Section 5.2.
- The other rows (Q16.1, Q16.2, Q22.1) bind the materials and transparency half. They touch this design only through transparent motion vectors (section 8) and the OIT composite, which W22.1 designs.

Issue text (#103 opened 2026-11-07, last edited 2026-11-09; Q23.1 is dated 2026-11-09): "Default tone map PBR Neutral or AgX behind a stable effect interface; ACES as an option." The design follows Q23.1 for the defaults. Whether ACES stays is **owner call 1**.

Scope from #103. Covered now: "the chain, tone mapping, grading, HDR output, motion vectors and jitter, TAA, measurement." Left for later: "vendor upscalers (DLSS, XeSS), lens effects, film grain, screen-space effects beyond the chain." Out of scope here as well: materials and transparency, and the visibility buffer (W15.x).

### 1.1 Two paths (R4)

**Realtime production chain** (this design, W23.2 and W23.3): the chain of section 4 at frame rate. It is built first.

**Cinematic path** (second tracked path, not designed here): an accumulation driver around the same compiled graph. Per output frame it runs M sub-frames. Each sub-frame samples a shutter time inside the open interval, a lens offset on the aperture polygon and a subpixel jitter, then accumulates `postColor` into a float sum. The accumulation is the antialiasing, depth of field and motion blur, so the cinematic graph has no Temporal, DoF or motion blur stage. Exposure is manual EV100. Bloom and tone map run once on the accumulated linear buffer (bloom is linear, so the result equals per-sub-frame bloom at 1/M of the cost; research-camera, derivation). The output is scene-referred linear EXR; tone map and grade are optional there. The classic references are Cook, Porter, Carpenter 1984 and Haeberli, Akeley 1990 (**unverified**, not fetched). Sub-frame counts of 64 to 512 are a rule of thumb (**unverified**).

What must hold now, so the cinematic graph stays possible:

- Every stage is its own block with its own feature (section 4.3). The cinematic spec drops Temporal, DoF and motion blur by settings, like any disabled stage.
- The frame inputs are the only per-frame camera source. Rev 1 adds `jitter`, `previousViewProjection` and `historyReset` (call 38). The cinematic driver adds `lensOffset` and `shutterTime` the same way; the projection is sheared so the focus plane stays fixed. No block may derive jitter on its own.
- `historyReset` fires before sub-frame 0. History stages never assume consecutive frames are output frames.
- Exposure has a manual mode that measures nothing (section 5.3).
- Bloom reads a PSF from the PSF builder, not tuned weights (section 5.2): in physical mode camera-derived, so both paths bloom the same lens; artistic mode is a per-view renderer setting, a switch recompiles (C10).
- The working space is the project's chosen space (section 4.6, call 40 resolved by RW), one space for both paths of that project. The default Rec.2020 is wide enough for cinematic lights; a project set to Rec.709 clamps out-of-709 lights in both paths.
- An accumulate pass and an EXR writer are new blocks after the last scene-referred stage. They need a scene-referred tap, which the seam of section 4.5 names: S3, `postColor` before ExposureMeasure and Bloom (bloom then runs once on the accumulated buffer, as above).

The cinematic path also gives the realtime path a reference: an accumulated frame is the ground truth that DoF, motion blur and TAA goldens can be measured against (research-camera section 4).

## 2. Today's facts

### 2.1 Tone mapping

There is no tone map pass in the engine graph. Two shaders tone map inline:

- `skybox/sky.fs.asl:13-14` (main checkout, rev 2): `src = tonemapAces(src);` then `color = f32vec4(pow(src, f32vec3(1.0 / 2.2)), 1.0);`.
- `brdf/brdf.fs.asl:24-25` (main checkout, rev 2): `let mapped = tonemapAces(lit);` then the same `pow(..., 1.0 / 2.2)`. This is the forward material shader (`Engine.Graphics.Render.Passes/Material/ForwardMaterialPass.cpp:23`, F).
- The operator is the Narkowicz ACES fit: `shared/tonemap.asl:13-21` (V). The same file holds `tonemapUncharted2` at `:2-11`.
- The encode is `pow(x, 1/2.2)`, not the piecewise sRGB curve.
- Both shaders write into `sceneColor`, which is `R16G16B16A16Sfloat` (`viewportColorFormat`, `Engine.Graphics.Render.Passes/Shape/SceneView.cpp:36`, F). So an HDR-format target holds display-referred, gamma-encoded values.

The legacy tone map pass is gone. `PostProcessPass` and `__Test__Renderer` are deleted with the legacy renderer (PR #369); at F neither file exists, and no C++ under `src/` references `pp.fs.asl` or `tonemapUncharted2`. The shader files `postprocessing/pp.vs.asl` and `pp.fs.asl` still lie in the untracked `assets/shader/` of the main checkout, with no user. Rev-1 owner call 29 is retired.

### 2.2 Graph model

Read at rev 1 (`e3db167a0`) unless marked F. One rev-2 fact: the scene view spec at F lists the same six blocks at `SceneView.cpp:308-321` (F; the array declaration is `:307`), not `:248-257`.

- The composable unit is an `EffectBlock`: "A declarative render feature: describes its resources and passes into a builder, never records commands." (`Engine.Graphics.RenderGraph/Declare/EffectBlock.hpp:10-11`, V). There is no `Fragment` type. "Fragment" in this design means one `EffectBlock`.
- A pass declaration is `DeclaredPass` (`Declare/Declaration.hpp:155`, V). There is no `PassDecl`. A pass reads and writes `DeclaredAccess` entries with a version (`Declaration.hpp:121`): "Version `n == 0` is the content at frame start: last frame's final version for history resources."
- Lifetimes: `eImported`, `eTransient`, `ePersistent`, `eHistory` (`Vocabulary/Lifetime.hpp:7-13`, V).
- A block reads last frame's history through `BlockBuilder::previous` (`Declare/BlockBuilder.hpp:69`, V). The only history user is a test: `Engine.Graphics.Gpu.Test/Test/ExecutorTest.cpp:650-660` (V) declares a `taa` history image with `Unwritten::eKeepLast` and reads `previous(taa)`.
- `PassContext::valid` reports "A persistent resource whose contents a frame wrote since its allocation" (`Engine.Graphics.RenderGraph.Device/PassContext.hpp:52-53`, V).
- Extents: `ExtentRule` has `eFixed` and `eTargetRelative` with a `scale` (`Vocabulary/ResourceDesc.hpp:71-80`, V). A render-resolution scale is therefore already expressible.
- Resize: a changed description creates a new store entry. Evidence is only the test `ResourcePoolTest.cpp:339-341` (V): "resizing one target replaces only its own entry". No graph rule names history resize.
- Run policies: `eEveryFrame`, `eOnceUntilInvalidated`, `eOnChange` (`Vocabulary/GraphPolicy.hpp:8-11`, V).
- The scene shape has an empty `post` slot: `Shape { "scene", { slot("depth"), slot("lighting"), slot("post"), slot("present") } }` (`Engine.Graphics.Render.Passes/Shape/SceneShape.cpp:7`, V). No block uses it.
- The editor viewport spec lists six blocks: Depth, Sky, BrdfIbl, DirectionalShadow, ForwardMaterial, End (`SceneView.cpp:308-321`, F).
- The graph key is shape, feature set and a settings hash. `Settings` is a placeholder: "the caller folds the graph-relevant settings into one hash" (`Engine.Graphics.RenderGraph/GraphCompiler.hpp:13-18`, V).
- Settings changes recompile, which is decided: "Quality or graphics settings change | Full recompile, expected and allowed" ([render graph v2 design](../render-graph-gpu-driven/render-graph-v2-design.md) 5.3).
- Switches exist but nothing selects them: "the engine's frame driver passes an empty state, so every switch runs branch 0" (render graph v2 design 7).
- Commands go through `RenderCommandBuffer`, which already has `bindComputePipeline` and `dispatch` (`Engine.Graphics.Render.Command/RenderCommandBuffer.hpp:69, 216`, V). `PassKind::eCompute` exists (`Vocabulary/PassKind.hpp:10`, V). Compute passes already run on V: the executor tests schedule and execute them (`Engine.Graphics.Gpu.Test/Test/ExecutorTest.cpp:186-196` and `:1540-1550`, V), but their shaders are hand-built SPIR-V (`fillSpirv`, declared at `:35`, for `:186-196`; `sampleSpirv`, declared at `:1259`, for `:1540-1550`), not ASL. ASL compute is W12.2: "Pipeline creation for compute stays W12.2", and `VkModuleBuilder` maps only vertex and fragment today ([accel-lang-design](../accel-lang/accel-lang-design.md) line 170). An ASL compute post pass therefore waits for W12.2.
- A block sees the feature set only through `provides`, `requires_` and `presentsTarget` (`Declare/BlockBuilder.hpp:47-58`, V). There is no query "is feature X provided by another block".

### 2.3 Present and UI

- The frame ends in `EndBlock`. With a target it imports `target` and blits `sceneColor` into it (`Engine.Graphics.Render.Passes/Present/EndBlock.cpp:53-71`, V). The viewport target is `B8G8R8A8Unorm`, resting shader-read-only (`SceneView.cpp:321`, F).
- `EndBlock` already branches on a present layout: `ePresentSrcKHR ? Access::ePresent : Access::eSampled` (`EndBlock.cpp:52`, V).
- The editor UI is a separate renderer: `Shape { "editor", { slot("ui"), slot("present") } }` (`Shape/EditorShape.cpp:14`, V), with `ReflowFragment` drawing into a `B8G8R8A8Unorm` target by default (`Ui/ReflowFragment.hpp:26`, V). The editor viewport reaches the screen as a texture inside the UI.
- `Editor.Boot/Boot/RenderInit.cpp:33-34` (V) registers only `Editor-Renderer` and `Editor-Viewport-Renderer`. No game renderer spec presents a scene shape at V.

### 2.4 Swapchain and colour space

- The swapchain lives in `Engine.Graphics/Swapchain/`, not in `Engine.Driver.Vulkan`. The work page says otherwise (section 18, conflict 2).
- Format choice accepts one pair only: `entry.format == vk::Format::eB8G8R8A8Unorm && entry.colorSpace == vk::ColorSpaceKHR::eSrgbNonlinear` (`Engine.Graphics/Surface/Surface.cpp:84`, M). The fallback is an assert (`Surface.cpp:91`, M).
- The create info hard-codes `vk::ColorSpaceKHR::eSrgbNonlinear` (`Engine.Graphics/Swapchain/VkSurfaceSwapchain.cpp:70`, M).
- Instance extensions are surface, properties2, the platform surface and debug ones (`Engine.Graphics/Application/Application.cpp:133-152`, M). `VK_EXT_swapchain_colorspace` and `VK_EXT_hdr_metadata` are not enabled anywhere in engine code.
- `NativeWindow` has no display, monitor or colour member (`Engine.Platform/NativeWindow.hpp:29-53`, M). The only platform event is `PlatformResizeEvent`. No graphics, display or paper-white key exists in `Engine.Config`.
- SDL3 is the window layer on master: `SDL_CreateWindow` (`Support.Platform.Win32/WinPlatform.cpp:149`, M) and `SDL_Vulkan_CreateSurface` (`Engine.Graphics/Surface/Surface.cpp:119`, M). The vendored SDL is 3.2.22 (`vendor/sdl/include/sdl/SDL3/SDL_version.h:47-65`). Its `SDL_video.h:1428-1439` documents `SDL_PROP_WINDOW_HDR_ENABLED_BOOLEAN` ("true if the window has HDR headroom above the SDR white point"), `SDL_PROP_WINDOW_SDR_WHITE_LEVEL_FLOAT` ("On Windows this corresponds to the SDR white level in scRGB colorspace") and `SDL_PROP_WINDOW_HDR_HEADROOM_FLOAT`, each of which "can change dynamically when SDL_EVENT_WINDOW_HDR_STATE_CHANGED is sent". `SDL_events.h:163` declares that event ("Window HDR properties have changed"), `:153` declares `SDL_EVENT_WINDOW_DISPLAY_CHANGED`. The engine reads none of them today.
- An out-of-date swapchain is not recreated: "shortcut: an out-of-date or suboptimal swapchain only returns false, driven targets have no resize path yet" (`Engine.Graphics.Render/RenderTarget.cpp:134`, V).

### 2.5 Jitter and motion vectors

None exist. The scene view sets only `frame.inputs.view`, `frame.inputs.projection` and `instanceCount` (`SceneView.cpp:85-87`, F; `:68-70` at V). The previous frame appears only as kept GPU resources (`_kept`, `:90`, F). There is no velocity target, no projection jitter, no previous matrices and no G-buffer.

No depth prepass draws geometry. The depth pass only clears `sceneDepth` (`D32Sfloat`, `eTransient`, `Shape/SceneInputs.cpp:29-39`, V): `DepthClearBody` begins and ends rendering with no draw (`Depth/DepthBlock.cpp:29-37`, V), under the shortcut "no depth pre-draw yet, add one when the visibility buffer lands (Q15.4)" (`DepthBlock.cpp:53`, V). The forward pass is the only geometry pass; it writes colour and depth (`Material/ForwardMaterialBlock.cpp:98-99`, V). `sceneDepth` is transient, so last frame's depth is not kept.

Depth convention: not reversed. `sceneDepth` clears to 1.0 (`Shape/SceneInputs.cpp:37`, V), the forward pass tests `eLessEqual` (`ForwardMaterialBlock.cpp:93`, V), and the sky pass only reads depth (`Sky/SkyBlock.cpp:62`, V), so sky pixels keep the 1.0 clear. Nearest depth is the minimum.

### 2.6 GPU test harness

`Engine.Graphics.Gpu.Test` (build target `Heliogrim-Engine.Graphics.Gpu.Test`) is headless and excluded from `Heliogrim-AllTests` (`Engine.Graphics.Gpu.Test/CMakeLists.txt:3-8`, V). Tests check values against CPU mirrors, for example the sky mirror at `Test/SceneShapeTest.cpp:89-92` with `EXPECT_NEAR(..., 1e-2F)` at `:131`. There are no golden files. The harness design forbids repo assets other than shared shader functions ([GPU test harness design](../quality-and-process/gpu-test-harness-design.md) section 3, "No repo assets"). CI on lavapipe is W26.3, not built.

## 3. Bundle placement

Where the post blocks live is **owner call 25**. The work page's code design names a new `Engine.Graphics.Post`; that table is plan input, not a ruling.

Facts:

- ARCHITECTURE.md line 42 (engine checkout): "Render graph v2, layered device-free to engine: `Engine.Graphics.RenderGraph` ... -> `.RenderGraph.Device` ... -> `.RenderGraph.Renderer` ... -> `Engine.Graphics.Render.Passes` (engine blocks, scene and editor shapes, scene view source, Reflow UI fragment; links `Engine.Reflow`)." Scene shapes and their blocks belong to `Render.Passes`.
- Every scene block names `sceneColor` and `sceneDepth` through `declareSceneTargets` (`Shape/SceneInputs.cpp:12-42`, V). Post blocks need the same descriptions plus `sceneVelocity`.

Options (costs in call 25):

- (a) A new bundle `Engine.Graphics.Post` below `Render.Passes` (`Engine.Graphics.RenderGraph -> .RenderGraph.Device -> Engine.Graphics.Post -> Engine.Graphics.Render.Passes`), linking `Engine.Graphics.RenderGraph`, `.RenderGraph.Device`, `Engine.Graphics.Render.Command` and `Engine.Accel.Effect`. Post cannot reach `declareSceneTargets` in `Render.Passes` above it. Either the function moves down into Post, and Depth, Sky and Forward then import their own targets from Post, against the owner rule "a mechanism lives in the domain that owns the concern"; or Post repeats the three descriptions. ARCHITECTURE.md line 42 needs an update.
- (b) The post blocks under `Engine.Graphics.Render.Passes/Post/`: no new bundle, no move, no layering change; they call `declareSceneTargets` like every scene block. ARCHITECTURE.md line 42 stays.

In both, the post code holds the post blocks, their pass bodies, the tone map operator enum, jitter sequences and the output transform encodes, and the specs (`SceneView.cpp`, `EditorShape.cpp`) compose them. Shaders live in `assets/shader/post/*.asl`; how shader edits are isolated is owner call 27. Device-free tests need a new test bundle under either option (`Engine.Graphics.Post.Test` under (a); under (b) a `Render.Passes` test bundle, none is tracked at V), with a CMake reconfigure in step 1. Below, "the post bundle" means the place call 25 picks.

The capability query is placed differently from the work page: see owner call 9. Where the output selection (`selectOutput`, `OutputKind`, section 7.1) lives is part 2 of owner call 9, not settled by this section.

## 4. The chain

### 4.1 Order

```hg-diagram
flowchart LR
  L[lighting: sceneColor linear, sceneDepth, sceneVelocity] --> T[Temporal: TAA / upscaler / none]
  T --> D[DepthOfField W23.3]
  D --> MB[MotionBlur W23.3]
  MB --> E[ExposureMeasure]
  E --> B[Bloom]
  B --> TM[ToneMap: bloom add, exposure, log grade, operator]
  TM --> O[OutputTransform: sRGB / scRGB / HDR10]
  O --> U[UiComposite]
  U --> P[present]
```

The issue lists the chain as "exposure (histogram), bloom, depth of field, motion blur, TAA or upscaler, tone map, colour grading (3D LUT in log space), output transform ..., UI composite". The work page's code design lists `Exposure, Bloom, DepthOfField, MotionBlur, Temporal, ToneMap, Grade, OutputTransform, UiComposite`. Neither is a ruling. This design moves Temporal first, because TAA and an upscaler need the raw, jittered colour, and every later stage then runs once on a stable image at output resolution (owner call 39). Grade merges into the tone map pass (owner call 4). The issue's list ends with "UI composite, blending modes": blending modes are not designed here (owner call 36).

Resolution rule after Temporal: colour is at output resolution; `sceneDepth` and `sceneVelocity` stay at render resolution. DoF and motion blur (W23.3) read them by normalised UV with no upsample pass: velocity bilinear, depth with the nearest-depth texel of the 2x2 footprint. With TAA the render scale is 1, so the rule is an identity in W23.2.

Exposure is applied in the tone map pass with the value measured last frame (owner call 37). That breaks the cycle between measuring and applying. Temporal receives last frame's exposure too, which is what FSR expects as an input.

### 4.2 Edges

| Edge | Resource | Format | Space |
|---|---|---|---|
| lighting -> Temporal | `sceneColor` | `R16G16B16A16Sfloat` (existing) | scene-referred linear, project working space (call 40: Rec.709 or Rec.2020, default Rec.2020; Rec.709 today) |
| lighting -> Temporal | `sceneDepth` | `D32Sfloat` (existing) | device depth |
| lighting -> Temporal | `sceneVelocity` (new) | `R16G16Sfloat` | UV delta, current to previous, unjittered |
| Temporal -> next | `postColor` | `R16G16B16A16Sfloat` | scene-referred linear, output resolution |
| Temporal history | `taaHistory` | `R16G16B16A16Sfloat`, `eHistory` | scene-referred linear |
| Temporal depth history | `taaDepthHistory` (owner call 19) | `R32Sfloat`, `eHistory`, written by Temporal | linear view depth |
| ExposureMeasure | `exposure` | 1x1 `R32Sfloat`, `eHistory` | linear multiplier (from EV100) |
| Bloom | realtime: `bloomPyramid`, mips; physical: FFT spectra (section 5.2) | `R16G16B16A16Sfloat`; `B10G11R11UfloatPack32` only per section 4.6 | scene-referred linear, working space |
| Bloom kernel | `bloomPsf` (realtime: fitted weights; physical: cached kernel spectrum) | per section 5.2 | unit energy per channel |
| Grade input | `gradeLut` | per owner call 5: under (a) a 3D `R16G16B16A16Sfloat` image; under (c) a 2D strip texture, format not stated (section 6.3) | log in, linear out |
| ToneMap -> Output | `displayLinear` | `R16G16B16A16Sfloat` | display-referred linear, operator output primaries (Rec.709 in v1, section 4.6), 1.0 = paper white |
| Output -> present | target | swapchain or viewport format | sRGB, scRGB or HDR10 encoded |

Rules:

- Everything before ToneMap is scene-referred linear. Only ToneMap leaves that space.
- The log encoding exists only inside the tone map pass, as the LUT's input coordinate (section 6).
- `displayLinear` is linear so that UI composite blends in one space for SDR and HDR (section 7.4).
- `B10G11R11UfloatPack32` for bloom halves its bandwidth, but it has no sign bit (**unverified**, standard Vulkan fact, not re-fetched). Under a Rec.709 working space it clamps out-of-709 colour; under Rec.2020 real saturated lights inside 2020 stay positive (section 4.6). The format follows the project's working space (call 40, resolved): a per-space choice, then measurement in W23.2.

### 4.3 Optional stages and toggling

- Each stage is one block that `provides` one feature (`BlockBuilder.hpp:47`, V): `postTemporal`, `postExposure`, `postBloom`, `postToneMap`, `postOutput`, `postUi`.
- Stage enables and the tone map operator are renderer settings, folded into the settings hash. A change recompiles, which is the decided rule (render graph v2 design 5.3). The compile cache keys by the hash, so toggling back is a cache hit. Which stages are on at first run is owner call 22.
- Switches are not used for toggles in v1 because nothing selects a branch yet (section 2.2). Once a frame-driven `SwitchState` lands, a debug toggle can become a switch without a block change.
- A disabled stage is absent. A stage reads the latest version of its colour input (`PassBuilder.hpp:44`, V: "Reads the version before this pass's own writes, else the latest declared so far.").
- Colour input rule: the colour stages before ToneMap are Temporal and, in W23.3, DoF and motion blur. The first enabled one reads `sceneColor` and writes `postColor`; later ones read and write `postColor`. ExposureMeasure, Bloom and ToneMap read `postColor` if any of those stages is enabled, else `sceneColor`. No copy pass.
- How a block learns which stages are enabled is owner call 18. A block today sees only `provides`, `requires_` and `presentsTarget` (section 2.2). Default: the spec passes the enabled-stage set to each post block's constructor, from the same settings that went into the hash. No graph API change.
- Every subset of optional stages must compile to a valid graph. Step 1's first test is the empty chain (ToneMap and OutputTransform only).
- ToneMap and OutputTransform are never optional in a presenting shape. Without them the output would be scene-referred.
- Jitter is on only when Temporal is on. The scene view source reads the same setting.

### 4.4 History across resize

- `taaHistory`, `taaDepthHistory` (owner call 19) and `exposure` are `eHistory` with `Unwritten::eKeepLast`.
- A target resize gives a target-relative history a new store entry: "The resolved size joins the key, so a target-relative resource is reallocated on resize." (`Engine.Graphics.RenderGraph.Device/PersistentStore.cpp:194`, V). `PassContext::valid` then returns false for that frame. Confirmed: a history without a valid read joins `undefinedHistory` (`Engine.Graphics.RenderGraph.Renderer/GraphRenderer.cpp:402-406`, V), `valid` returns false for it (`:514-516`), a read is valid only once written (`PersistentStore.cpp:177`), and `GraphRendererTest.cpp:870-889` (V) expects `validSeen[2] == (false, false)` after a resize.
- `exposure` is 1x1 `eFixed`. Its resolved extent does not change on resize, so by code reading it keeps its entry, stays valid and adaptation continues across a resize. That holds only if the target key (`target_.key`, `GraphRenderer.cpp:402`) is unchanged by a resize: **not checked**, a gate on step 5.
- **Proposal** (owner call 14): on `valid == false` Temporal writes the current colour without blending, and ExposureMeasure starts from the target exposure without adaptation. This is a reset. It costs one branch in each pass body and needs no new graph mechanism.
- Camera cuts reset through a `historyReset` flag in the frame inputs (owner call 38). What raises it is owner call 35. FSR asks the same: set `reset` "to `true` for the first frame of the discontinuous camera transformation" (FSR2 README, `GPUOpen-Effects/FidelityFX-FSR2` at `1680d1ed`, "Camera jump cuts", fetched 2026-12-03).

### 4.5 Insertion seams (R5)

The order of section 4.1 is fixed; users cannot re-order it (R5). v1 builds no insertion-slot mechanism: the owner knows of nothing to insert, and every stage is already one block that reads the latest version of its colour input (section 4.3). A later stage is one more block in the spec. What v1 documents instead is a contract per seam, so an insertion never needs a new mechanism:

| Seam | Between | Colour resource | Space |
|---|---|---|---|
| S1 pre-temporal | lighting and Temporal | `sceneColor`, render resolution, jittered | scene-referred linear, working space |
| S2 post-temporal | Temporal and DoF | `postColor`, output resolution | scene-referred linear, working space |
| S3 pre-exposure | MotionBlur and ExposureMeasure | `postColor` | scene-referred linear, working space; also the cinematic accumulate tap (section 1.1) |
| S4 pre-tonemap | Bloom and ToneMap | `postColor` plus the bloom scatter term | scene-referred linear, working space |
| S5 display | ToneMap and OutputTransform | `displayLinear` | display-referred linear, 1.0 = paper white |

A stage inserted at a seam reads and writes that seam's resource in that space. Whether a named seam becomes a real slot type is decided when the first insertion exists (section 20).

### 4.6 Working colour space (R1)

This is renderer-wide, not post-only. It changes the lighting shaders (`brdf/brdf.fs.asl`, `skybox/sky.fs.asl`), so it touches the scene-look work as well as this chain. Research: `research-gamut.md` (rev-2 brief; tags V verified, D derived, U unverified, kept below).

**Today**: the design (rev 1) treats `sceneColor` as scene-referred linear Rec.709. A light outside Rec.709 then needs a negative component. AgX's first step in the Sobotka config is `RangeTransform {min_in_value: 0}` (section 6.1), so such a light is clamped before the tone mapper: hue and saturation are lost at the first step, not mapped (D). (Prior art only; the engine's clean-room AgX, call 3, takes the gamut-mapped input of call 41.) PBR Neutral takes "non-negative linear input color, in the Rec. 709 gamut" and "does not apply any gamut mapping" (V); fed a negative, its offset term yields a distorted, not hue-stable result (D, read from `pbrNeutral.glsl`).

**Ruling RW** (round 2, 2026-12-05; call 40 resolved): the working space is a **per-project setting**, linear Rec.709 or linear Rec.2020 (D65), **default Rec.2020**. It is not a runtime switch. ACEScg (AP1) is not a working-space option; it stays an interchange transform only (below).

**Options as weighed before the ruling** (rev 2; kept for the evidence; (a) and (b) are now the two values of the setting, (c) is interchange only):

| Item | (a) Linear Rec.709 | (b) Linear Rec.2020 (D65) | (c) ACEScg (AP1, D60) |
|---|---|---|---|
| Saturated light | needs negatives | positive up to 2020 | positive up to AP1 |
| sRGB textures, albedo | none | 3x3 at read or import; stays non-negative (U) | 3x3 with D65-to-D60 adaptation |
| HDR10 output | 709-to-2020 matrix | no matrix | AP1-to-2020 matrix |
| ACES 2.0 / RGC input | matrix to AP1 | matrix to AP1 | native (AP1 is ACES 2.0's reach gamut, V) |
| Precedent | Blender default (`scene_linear: Linear Rec.709`, V) | UE setting (preset list V; version UNVERIFIED, survey below) | UE setting (preset list V; version UNVERIFIED); VFX interchange norm (U) |

**Evidence on accuracy, and its gaps**:

- The only measured primaries comparison found is a practitioner test, Langlands, "Render Color Spaces" (not peer reviewed, V): Arnold, diffuse ColorChecker, D65 area light, against a spectral reference. RMSE on a Rec.709 display: 709 0.01382, Rec.2020 0.00705, AP0 0.01538. AP1 was not measured; he reads it as close to 2020 (his inference). Scope: diffuse only, one light spectrum, one scene.
- Peer-reviewed work (Meng et al., EGSR 2015; Ward and Eydelberg-Vileshin, EGWR 2002; V abstracts only) shows any three-primary basis is inexact against spectral transport, and that sharper primaries, not merely wider ones, reduce error. Their primaries-against-primaries numbers were not read (PDFs not fetched).
- No paper measured ACEScg/AP1 against spectral. Accuracy is a weak reason; gamut capacity (no negatives for real saturated lights) is the stronger one.

**Effects of the wider setting (Rec.2020)**:

- Textures: albedo stays sRGB8 (bounded to 709 by definition) and is moved into the working space by a 3x3 at read, or at load for material constants (never at import, ruling RW). sRGB-encoded BC7 cannot be pre-multiplied without re-encoding (D). Cost of a per-fetch 3x3: not measured (U).
- Light colours, sky, fog, emissive, particles, material constants: every authored colour needs a declared colour space. UE's lesson (secondary, U): material-graph constants were not converted automatically, which oversaturates images silently.
- Luminance weights: exposure metering, the TAA YCoCg clamp and the bloom fit must use the working space's Y row, never hard-coded 709 weights. The per-space matrix set of the realisation below holds them.
- Formats: `R16G16B16A16Sfloat` stays. `B10G11R11UfloatPack32` has no sign; it is safe for scene colour only under the Rec.2020 setting, and only for real lights inside that gamut (section 4.2).
- Linear stages (blur, bloom, TAA blend, exposure) commute with a 3x3, so the chain's structure does not change (U, not measured).

**Tone map input and the clamp-before-AgX problem**: the tone map pass converts from the working space into each operator's input space, then removes what lies outside it by a gamut step, not by a bare clamp (owner call 41). Under the Rec.709 setting that step cannot recover hue, because the light was already negative in the working space.

**Display of out-of-gamut saturated lights** (research section 2, vendor claims, not measured by us):

- **ACES 2.0 output transform** (released 2025-04-04, V): JMh space, tonescale on J, chroma compression and gamut compression per hue with hue held fixed by construction, an explicit gain fix so bright saturated colour burns to white smoothly; input limit is AP1. SDR and HDR targets (Rec.2020 500 to 4000 nits) exist in OCIO 2.4.2+ (V). OCIO calls it "substantially slower than ACES 1 on CPU and somewhat slower on GPU" (V via search). Realtime form: bake to a 3D LUT per display target.
- **ACES 1.3 reference gamut compression (RGC)** (V via search summary): per-channel distance compression of AP1 values with negative components, analytically invertible, ColorChecker unchanged. A cheap, hue-preserving pre-step into a gamut; not a tone map.
- **AgX inset on Rec.2020** (prior art, **not used**, ruling C8; EaryChow/AgX, merged into Blender 4.0; V README): AgX Log built on Rec.2020 primaries with an inset matrix, log2 over -10 to +15 stops; out-of-709 colour is desaturated smoothly instead of clamped. Blender ships it as 3D LUT `.cube` files per display (`AgX_Base_sRGB.cube`, `AgX_Base_Rec2020.cube`) and HDR 1000-nit views (V, `config.ocio`). Licence: none found (section 23). It shows the property the clean-room AgX targets (section 6.1), not data we take.
- **Per-display 3D LUT bake**: one LUT per display target holding gamut map, operator and grade (Blender precedent above; Frostbite "grade once, output many", V abstract only). ACES docs warn a 3D LUT of the RGC cannot be inverted accurately; display-only use needs no inverse.

**Decision** (ruling RW; rev 2 recommended Rec.2020 engine-wide, the ruling makes it the default of a project setting): **one working space per project for both paths**, the project's setting. The cinematic path renders in it too; saturated cinematic lights need the default Rec.2020. ACEScg (AP1) is only an interchange transform: one 3x3 (with D65-to-D60 adaptation) in front of ACES 2.0 when used and at the EXR/ACES export, AP0 only for EXR storage. Research-gamut section 3 names ACEScg in its cinematic list but concludes that one space serves both when it is Rec.2020 or AP1, because they are one 3x3 apart; no second working space exists. PBR Neutral receives 709-converted, gamut-mapped input under either setting, so its asset-verification role is unchanged. Not AP0 as a working space (worst in Langlands' test).

**Realisation of the setting** (proposal accepted with RW; derived, not measured):

- The setting is a shader specialisation constant: the working space joins the renderer settings hash (section 4.3), so a project switch recompiles the shaders once; afterwards the pipeline cache hits. No per-frame branch.
- Per space, a compile-time matrix triple: input 3x3 (sRGB/Rec.709 sources to working), output 3x3s (working to each operator's input space and to the display primaries), and the working space's luminance row for exposure, TAA and the bloom fit (above).
- Per space, LUT handling without a rewritten asset: engine-baked LUTs (ACES 2.0 per display, call 41 (c)) are baked per working space at build or load; a user grade LUT declares the space it was authored in and the tone map pass converts into that space before the lookup and back after (two 3x3), so a switch rewrites no LUT asset.
- Textures and authored colours keep their declared source space on disk and are converted at load or at sample (3x3 at read; material constants at load), never re-serialized: a switch needs no reimport. Where each kind converts is gap 3 (section 22).
- Under the Rec.709 setting the input 3x3 is the identity and saturated lights clamp as described above; the chain's structure is the same for both settings.

**Engine survey** (`research-workspace-survey.md`, 2026-12-05; marks and URLs kept as given):

| Engine | Working-space setting | Textures on a switch | Status |
|---|---|---|---|
| Unreal Engine | Project Settings > Rendering > Working Color Space, per project: sRGB/Rec709 (default), Rec2020, ACES AP0, ACES AP1/ACEScg, P3DCI, P3D65, Custom | texture "Color Space" None (default) = no conversion; if set, converted to the working space at serialization; on a working-space change textures are auto re-serialized | options, textures, path VERIFIED; version (5.1 per a course-page snippet) UNVERIFIED; restart or shader recompile on a switch UNVERIFIED. https://dev.epicgames.com/documentation/en-us/unreal-engine/working-color-space-in-unreal-engine ; https://dev.epicgames.com/documentation/unreal-engine/rendering-settings-in-the-unreal-engine-project-settings ; https://dev.epicgames.com/community/learning/courses/qEl/unreal-engine-technical-guide-to-linear-content-creation-pipeline-development/KJZk/unreal-engine-color-pipeline-opencolorio |
| CRYENGINE 5.x | none found (`r_UseSRGB`; grading LUT 8-bit sRGB, HDR 10-bit) | n/a | no primary evidence for a configurable working space; fetches truncated, absence not proven. https://docs.cryengine.com/display/CEMANUAL/Tutorial+-+Environment+Editor+Part+5+-+Color+Grading ; https://docs.cryengine.com/display/CEMANUAL/Tutorial+-+Environment+Editor+Part+4+-+HDR+and+Filters |
| Godot 4 | none; effectively linear Rec.709/sRGB; tonemappers Linear, Reinhard, Filmic, ACES, AgX | n/a | tonemappers + AgX in 4.4 (PR #87260, merged 2025-01-08) VERIFIED; Rec.709-only rests on a proposal snippet, UNVERIFIED-leaning; HDR output in 4.7 VERIFIED. https://docs.godotengine.org/en/stable/tutorials/3d/environment_and_post_processing.html ; https://godotengine.org/releases/4.4/ ; https://github.com/godotengine/godot/pull/87260 ; https://godotengine.org/article/hdr-output-arrives-in-godot-4-7/ ; https://github.com/godotengine/godot-proposals/issues/12783 |
| Unity HDRP | Tonemapping mode ACES (the survey names no working-space setting): "all the grading operations will be done in the ACES color spaces" | n/a | VERIFIED for grading only (HDRP 17.0); lighting space UNVERIFIED. https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/Post-Processing-Tonemapping.html |

Of the engines surveyed, only UE shows a comparable per-project setting (CryEngine: absence not proven; Godot: Rec.709-only UNVERIFIED-leaning; O3DE not checked). Our choice differs from UE in one point: UE re-serializes textures on a working-space change; Heliogrim converts at load or sample, so a switch needs no reimport (cost: a 3x3 per fetch or per load, not measured). UE's caveat carries over: a texture whose source space is not declared is not converted (survey notes), so every texture and authored colour needs a declared space (gap 3).

## 5. Exposure, bloom and physical camera

### 5.1 Exposure

- **Proposal**: a luminance histogram in a compute pass, then a 1x1 reduce pass that writes the new exposure. Log2 luminance bins over a fixed EV range. The mean is taken over a percentile window, so a few very bright or dark pixels do not drive it.
- Units: EV100, as the topic page says ("in EV100 with physical light units"). Manual exposure and an exposure compensation are per-view parameters. Whether W23.2 builds them is owner call 34; rev 2 derives both from the physical camera (section 5.3, call 43). Auto exposure target: EV100 = log2(L_avg * S / K), K = 12.5; Frostbite notes mean-log is unstable under flickering lights and uses a histogram (Lagarde and de Rousiers 2014, eq 69, V).
- Adaptation: exponential towards the target, with separate speeds up and down, using the frame delta time. The EV range, percentile window, speeds, delta-time source and the EV100-to-multiplier formula are owner call 30.
- Output: `exposure` as a linear multiplier in 1x1 `R32Sfloat`. FSR wants exactly this: "A 1x1 texture containing the exposure value computed for the current frame." (FSR upscaler documentation; see section 11.)
- Compute is the risk. Compute passes run on V, but only with hand-built SPIR-V; ASL compute pipeline creation is W12.2 (section 2.2). All shaders are ASL, so a histogram pass waits for W12.2. Owner call 6 decides the fallback; owner call 46 proposes pulling W12.2 forward.
- Fragment fallback: a downsample chain of log luminance to 1x1, then the same adaptation. It has no percentile window. It is a mean.

### 5.2 Bloom (rev 2, R3)

Rev 1 proposed a dual-chain blur (13-tap downsample, tent upsample, Jimenez 2014 style). R3 rejects it as the target, and no interim cheap blur is built. Rev 2: one point spread function (PSF) builder, two realisations. Rev 2.1 (ruling C10): the PSF has two sources, and source and realisation are orthogonal (2x2):

| PSF source \ realisation | FFT convolution (cinematic, high-end) | Fitted pyramid (realtime default) |
|---|---|---|
| **Physical** (cinematic, "pure") | exact PSF of the camera | fit to the camera PSF |
| **Artistic** (games) | exact artistic PSF | fit to the artistic PSF |

- **Physical** = aperture diffraction term (pupil from aperture shape, blade count and f-number of the physical camera, section 5.3) plus lens scatter term (veiling tail from lens parameters).
- **Artistic** = the same two terms built from artistic PSF parameters that override the camera- and lens-derived ones per view (proposal in call 21; strength is the scatter fraction `w`, outside the PSF). Still a unit-energy PSF through the same builder, so the contract below and the regression test hold for both sources.
- Source and realisation are renderer settings, folded into the settings hash: a mode switch recompiles, a pipeline cache hit afterwards (section 4.3). Parameters within a mode are per-view values (call 10 (a)); a change rebuilds the PSF, not the graph.

Research: `research-bloom.md` (tags V, S search snippet, K textbook, E estimate).

**Physics** (K unless marked): bloom here is the camera's PSF. Diffraction in the far field is the squared magnitude of the Fourier transform of the pupil (Fraunhofer); Kakimoto et al. 2005 build glare exactly so from aperture images, with wavelength dependence (V abstract). Polygonal blades give the starburst. PSF scale is proportional to wavelength, so red spreads wider than blue. Lens scatter adds a wide, low, roughly power-law veiling tail. An Airy core at 550 nm and f/8 is about one pixel of a 5 um sensor, so visible bloom is dominated by scatter and aperture structure (E).

**Contract** (both realisations):

- Input: `postColor` (or `sceneColor`, section 4.3), scene-referred linear in the working space (section 4.6), **before exposure**, the same values every stage before ToneMap reads (exposure is applied only in the tone map pass, section 4.1). No threshold.
- PSF normalised to unit energy per channel: it only redistributes. Output: **only the scatter term** `w * (in * PSF - in)`, the PSF minus its unscattered delta, with `w` the physical scatter fraction (about 1 to 10 %, E; value: call 30). Its sum over the image is zero, so it is energy-conserving: it moves energy, it adds none. Linear, so impulse goldens stay valid.
- The tone map pass combines: `in + scatter = in * (1 - w) + (in * PSF) * w`, then multiplies the sum by `exposure` (section 6.4). The unscattered image is counted once.

**PSF builder** (`BloomPsf`, shared by both sources): physical inputs from the physical camera (section 5.3); in artistic mode the parameters of call 21 override them: blade count, rotation, curvature, f-number, focal length and sensor (field of view maps PSF width to pixels), anamorphic squeeze, per-channel wavelength scale, optional dust/scratch mask and veiling-tail parameters. Steps: pupil image at diameter f/N, FFT, `|.|^2`, multiply by the veiling tail, normalise, crop and scale to screen pixels. Rebuilt only when aperture, field of view or resolution changes. It is a small CPU-side FFT and can ship before compute exists (research-bloom section 4). The veiling-tail model is not specified: Spencer 1995 and Ritschel 2009 terms were not read (section 22, gap 4).

**Physical path** (cinematic and high-end): FFT convolution of the frame with the cached PSF spectrum, per channel (two channels packed into one complex FFT, V for a Unity port), padded against wrap-around to a power-of-two or radix-friendly size. Precedent: Unreal "Convolution Bloom" (UE 4.16), which Epic positions "for cinematics or high-end hardware" (V); no profiled ms found, and user reports show a large cliff at non-power-of-two sizes (S). Cost estimate, bandwidth only, not measured (E): about 1 ms at half of 4K padded to 2048x1152; 2 to 6 ms at 4096^2. Backend (ruling C9, call 44 resolved): an own FFT in ASL compute, Stockham radix formulation (autosort, no bit-reversal pass), recorded through `RenderCommandBuffer`; padding sizes are products of the radices it supports. VkFFT is rejected (section 23). The builder's CPU FFT is own code too (the test bundle's reference DFT/FFT), no third-party library.

**Realtime high-quality path** (the game default): fitted to the same PSF, never hand-tuned.

1. Radial fit: the azimuthal average of the normalised PSF fitted in log radius by a weighted sum of Gaussians (or exponential terms for the tail), weights summing to 1. Six to eight terms for four to five decades of radius (E). A single Gaussian fits only the Airy core (S) and fails on the tail (S).
2. Evaluation on a downsample pyramid (`bloomPyramid`) with per-level Gaussians whose sigmas and final weights come from the fit. Estimate 0.3 to 0.8 ms at 1080p (E).
3. Streaks: the blade starburst cannot be represented by the isotropic fit. Directional 1D filters per spike angle at half or quarter resolution, weights from the PSF's angular profile. A bounded direct convolution with a small kernel on bright pixels is an alternative, but it reintroduces a brightness threshold, so it is not the default.
4. Regression test: an impulse through both paths; per-channel relative L1 error of the radial profile in log radius and the total energy ratio. The tolerance is ours to set (no published figure; research example: under 5 % over four decades; value: call 30). It runs in the GPU test harness, which already has the impulse case (section 13).

**Dependency**: the FFT path, the pyramid fit evaluation in compute and the streak passes need ASL compute (W12.2), like the exposure histogram (section 5.1). Whether W12.2 has landed at `f4ed2f8db` is **not re-checked** in rev 2; the round-2 brief calls it blocked. Owner call 46 proposes pulling it forward (section 16).

**Rule (derived from R3)**: bloom ships only as a builder PSF (physical or artistic source) in both realisations, and both wait for ASL compute (W12.2). Until W12.2 has landed, the Bloom stage is **absent**: the chain runs without bloom (a disabled stage is absent, section 4.3), not with an approximation. A fragment-only pyramid without streaks is an incomplete PSF, a de facto interim bloom, which R3 rejects; it is not built. The CPU-side PSF builder and its tests may land before W12.2; they produce no image.

Bloom reads `postColor` before exposure. It is linear and has no threshold, so exposure commutes with it: the tone map pass applies one exposure to image plus scatter (section 6.4), and no exposure value enters the bloom pass.

Later PSF sources, same contract: eye glare with dynamic pupil (Ritschel et al., Temporal Glare, EG 2009, V abstract; patent note in section 23) and lens-flare ghosts (Hullin et al. 2011, a different phenomenon). Section 20.

### 5.3 Physical camera (R2)

Research: `research-camera.md` (tags V, U kept). One `PhysicalCamera` parameter set per view is the single source for exposure, DoF, motion blur and the bloom PSF, in both paths.

| Parameter | Drives |
|---|---|
| f-number N | exposure, aperture diameter f/N, CoC, PSF |
| blade count, curvature, rotation | aperture polygon: bokeh, PSF starburst |
| shutter time t, or shutter angle theta at frame rate R: t = (theta / 360) / R | exposure, motion blur length |
| ISO S | exposure only (no noise model) |
| exposure compensation EC | exposure offset |
| focal length f, sensor w x h | field of view, CoC scale, PSF pixel scale |
| focus distance d_f | CoC zero point |
| anamorphic squeeze s | horizontal field of view, elliptical CoC and PSF |

Derived quantities, per frame:

- EV100 = log2(N^2 / t * 100 / S), minus EC (Lagarde and de Rousiers, "Moving Frostbite to PBR", SIGGRAPH 2014 course notes v3.2, eq 67-68, V).
- Exposure multiplier = 1 / L_max, L_max = 1.2 * 2^EV100 (eq 70 onward, q = 0.65, saturation-based sensitivity, V). The 1x1 `exposure` resource holds it unchanged.
- CoC diameter c(d) = f^2 / (N (d_f - f)) * |d - d_f| / d, in pixels by c / sensor width * image width (thin lens, U).
- Motion blur scale k = theta / 360 applied to the per-frame velocity (U, textbook).
- Aperture polygon (n, curvature, squeeze, rotation) for bokeh and the PSF builder.

**Realtime realisation**: manual EV100, or auto exposure with EC (ExposureMeasure only in auto); DoF as gather/scatter bokeh with the polygon kernel, equal-area circle as the cheap tier (UE Cinematic DoF does the same fallback, V docs); motion blur as McGuire-style tile reconstruction (I3D 2012, abstract only) scaled by k; bloom from the PSF (section 5.2). Published costs are thin: McGuire-style tile pass 1.43-1.48 ms plus composite 0.82-0.85 ms on an RTX 2080 Ti at an inferred 1080p (Biette and Bhojan 2022, V); UE "A life of a bokeh" 1.59 ms on a GTX 1080 (**unverified**, second-hand, resolution unknown). No 4K numbers; measure on RelWithDebInfo.

**Cinematic realisation**: the same parameters become sampling distributions in the accumulation driver (section 1.1): shutter interval for time, aperture polygon for lens offset. No DoF or motion blur stage.

**Where they diverge** (realtime limits): no partial occlusion behind silhouettes, no DoF on transparent surfaces, motion blur linear per pixel (no rotation or acceleration within the shutter), CoC clamped by a maximum radius, TAA interacts with both blurs (Biette and Bhojan 2022 show the post-process DoF and MB failures, V). Rolling shutter only in the cinematic path.

**Physical light units contract** (owner call 42): EV100 exposure is meaningful only if scene radiance is in physical units (Lagarde and de Rousiers, V). Punctual lights in lumen (point intensity cd = lm / 4 pi), directional and sun in lux, sky and emissive in nits (cd/m^2). Typical anchors (U): sun about 100,000 lux, interior 100 to 500 lux. This binds lights, sky/atmosphere and emissive materials, so it reaches the scene-look work and the lighting shaders, like section 4.6.

**Cost verdict** (research, not measured): the parameter set is a few scalars and two scales on existing stages; the real cost is the unit discipline, the DoF/MB quality (W23.3) and the accumulation driver (later chunk). Scope: owner call 43.

## 6. Tone map and grading

### 6.1 Operators

One effect, `post/tonemap.fs.asl`, with the operator chosen by a constant from the settings hash. Operators:

- **AgX** (ruling C8, call 3): a **clean-room implementation from the published method**: log2 encode, inset matrix, sigmoid curve, outset matrix. Every constant is our own: the inset and outset matrices, the log2 range and the curve are derived by us and validated against our own targets; no Sobotka, EaryChow or other third-party constants, matrices, curve samples or LUT data are used, copied or fitted to. Steps, on gamut-mapped input in the operator's input space (call 41), which is one fixed space independent of the working-space setting (proposal: linear Rec.2020; fixed in step 2): (1) inset 3x3 that pulls the primaries towards white by an own chosen amount per primary, so saturated colour desaturates before it saturates the curve; (2) log2 encode over an own range around middle grey 0.18; (3) an own analytic sigmoid on each channel (form and parameters ours, chosen to meet the targets; no LUT); (4) outset 3x3, our own (partial) inverse of the inset, restoring saturation in the mid range; output display-referred linear in [0, 1]. Validation targets (section 13), all ours:
    - hue preservation: on saturated ramps of each primary and secondary in the operator's input space, the output hue (in a perceptual space, for example JzAzBz or ICtCp, test-only use; choice in step 2) stays within a tolerance up to the point of desaturation;
    - smooth desaturation to white: chroma over exposure falls monotonically to zero at the top of the range, with no clip edge or hue skew (no notch in the derivative);
    - curve: strictly monotonic, continuous first derivative, middle grey 0.18 maps to an own chosen display value, black maps to 0 and the top end reaches 1 only asymptotically or at the range end;
    - round trip in the CPU mirror: inset then outset returns the input within tolerance where the design says it should; log encode and decode round-trip; GPU output equals the mirror within tolerance;
    - neutral axis: equal-RGB input gives equal-RGB output.
    If these targets cannot be met with own constants, every view that defaults to AgX (game view, call 2, the asset-preview switch) falls back to the next-best permissively licensed operator (ruling C8): ACES 2.0 (Apache-2.0) or Khronos PBR Neutral (Apache-2.0); which one is part of call 3. Ruling Q23.1 (AgX as the game view default) stands.

    **Prior art, cited, not used** (ruling C8): `sobotka/AgX` at commit `a66ad4b1e` (2025-03-26), `config.ocio`, fetched 2026-12-03. The colour space "AgX Log (Kraken)" (`config.ocio:71-84`) is, in order: `RangeTransform {min_in_value: 0, min_out_value: 0}` (negatives clamp to 0); an inset `MatrixTransform` (`:83`) and an lg2 `AllocationTransform` (`:84`); values deliberately not reproduced here (clean-room, ruling C8). Implementers of the clean-room AgX work from the method and the targets above only; they do not open the cited configs or LUTs. "AgX Base" then applies the 1D LUT `AgX_Default_Contrast.spi1d` (`:150-152`; 4096 entries over 0 to 1). The sigmoid is that LUT, not a formula. Its output is display-encoded: the config derives the BT.1886 view with `{src: 2.2 EOTF Encoding, dst: 2.4 EOTF Encoding}` (`:165`), and "2.2 EOTF Encoding" is `ExponentTransform {value: 2.2, direction: inverse}` (`:95`). So the engine linearises with `pow(x, 2.2)` to reach display-referred linear. The config has no outset matrix. Licence: the GitHub API reports `"license": null`, and the tree holds only `LUTs/`, `README.md` and `config.ocio`: no licence is granted. The polynomial approximations in public ports are **unverified** and have no traced origin. Blender's variant (rev 2, from the EaryChow/AgX README, V): AgX Log on Rec.2020 primaries with an inset matrix and a log2 range (values not reproduced here, ruling C8); Blender ships it as per-display 3D LUTs and an HDR 1000-nit view (section 4.6). EaryChow/AgX has no licence file either (section 23). Godot 4.4's AgX (PR #87260, VERIFIED in 4.4) credits, per the part of the PR text read, code from begla (iolite engine "minimal AgX implementation", MIT); the maintainer calls it closer to Sobotka's version but not identical (`research-workspace-survey.md`). None of these constants, matrices, curves or LUTs ship in Heliogrim; they are listed only as prior art for the method, and the Godot/iolite MIT code does not change the clean-room ruling.
- **Khronos PBR Neutral**. README, verified 2026-12-03: input is a "non-negative linear input color, in the Rec. 709 gamut"; "This mapping is 1:1 and analytically invertible."; "there are no hue shifts"; "Currently this tone mapper only supports output to sRGB (two flavors), but the goal is to expand that in the future." Reference constants from `pbrNeutral.glsl`: start compression `0.8 - 0.04`, desaturation `0.15`. Licence (rev 2): Apache-2.0 and CC-BY-4.0 in the Khronos repo (section 23). It "does not apply any gamut mapping" (V): input must be gamut-mapped to Rec.709 first (section 4.6).
- **ACES (Narkowicz fit)**, only if owner call 1 keeps it. It already exists as `tonemapAces` (`shared/tonemap.asl:13-21`, V). Licence of the blog curve: **unverified**. It has no gamut mapping.
- **ACES 2.0 output transform**, rev 2 option (c) of call 1: Apache-2.0 reference code (a revision at or after the 2025-09-26 relicence commit, section 23); gamut-aware, input limit AP1; realtime form a baked 3D LUT per display (section 4.6), which needs a bake tool and a 3D LUT path (call 1).

The stable effect interface: every operator is an ASL function `fn <name>(linear: f32vec3) -> f32vec3` in `shared/tonemap.asl`, taking exposed scene-referred linear in the operator's own input space (the tone map pass converts from the working space and gamut-maps first, section 4.6, call 41) and returning display-referred linear in [0, 1]. A LUT-baked operator (ACES 2.0) is a sample instead of a function, behind the same enum. Each operator has a CPU mirror in the test bundle. Adding an operator adds a function, an enum value and a mirror. Nothing else changes.

### 6.2 Defaults per view kind

| View kind | Default | Source |
|---|---|---|
| Game view | AgX | **Ruling Q23.1**: "AgX (filmic) as the game view default" |
| Asset verification | PBR Neutral | **Ruling Q23.1**: "Khronos PBR Neutral for asset verification" |
| Asset preview | switch between AgX and PBR Neutral | **Ruling Q23.1**: "The asset preview can switch between the two." |
| Editor scene viewport | not named by the ruling | owner call 2 |

The ruling names "asset verification" and "the asset preview" separately. Whether the asset preview is the asset-verification view (so it opens on PBR Neutral) or a third view kind is an interpretation of the ruling: owner call 24.

The view kind enters the renderer settings, so each view compiles its own graph. The asset preview switch is a settings change: one recompile the first time, a cache hit afterwards.

### 6.3 Grading

- **Proposal** (owner call 4): the 3D LUT is applied inside the tone map pass, before the operator, in a log2 encoding of exposed scene-referred linear. Output of the LUT is linear again, then the operator runs.
- Log: the engine's own log2 range around middle grey 0.18 (rev 2.1: the clean-room AgX range of section 6.1, not a third-party range, ruling C8; value fixed in step 2). One log for all operators, so a LUT authored once works with AgX, PBR Neutral and ACES, and for SDR and HDR outputs.
- Form, size and format depend on owner call 5 (asset form, and whether W23.2 builds a LUT asset at all). Under (a): a 32^3 `R16G16B16A16Sfloat` 3D image, sampled trilinear; 32^3 is the usual size (research-rendering section 8 names 32^3 or 64^3, **unverified**). Under (c): a 2D strip (for example 1024x32, 32 slices of 32x32 side by side) through the existing texture asset path, one extra sample and a lerp between slices.
- Under (c) this design leaves unstated: the strip's pixel format and layout; how a view's LUT asset reaches the graph as an import (call 10 (a) puts the reference in the frame inputs); whether the texture importer keeps the strip linear. Each is a gate on step 4 (section 16).
- No LUT set: the stage samples nothing. An identity is a compile-time branch, not an identity texture.

Why before the operator: after the operator the signal is display-referred and differs between SDR and HDR. A LUT there would need one LUT per output. The issue text lists "tone map, colour grading (3D LUT in log space)" in that order. Grading "in log space" after a display transform has no single log to use. That is the conflict owner call 4 resolves.

### 6.4 The pass

One fullscreen fragment pass. In order: add the bloom scatter term (section 5.2), multiply the sum by `exposure`, log2 encode, sample the LUT, decode, convert from the working space to the operator's input space and gamut-map (call 41), apply the operator, write `displayLinear` (1.0 = paper white, section 4.2). This pass multiplies by no paper-white value; the one paper-white scale is described in section 7.3. One pass keeps the bandwidth to one read and one write at output resolution.

## 7. Output transform and UI

### 7.1 Capability query

At swapchain creation the engine reads `getSurfaceFormatsKHR` (already called at `Surface.cpp:74`, M) and keeps the full `vk::SurfaceFormatKHR` list, not only the format. Selection, in order (owner call 7):

1. HDR enabled in settings (default: owner call 23), the window is on an HDR display (section 9), and `{R16G16B16A16Sfloat, eExtendedSrgbLinearEXT}` is listed: **scRGB**.
2. Same, and `{A2B10G10R10UnormPack32, eHdr10St2084EXT}` is listed: **HDR10**.
3. Otherwise `{B8G8R8A8Unorm or B8G8R8A8Srgb, eSrgbNonlinear}`: **sRGB**. This is the automatic SDR fallback.
4. Nothing matches: a diagnostic and a clean error result, not the assert at `Surface.cpp:91`.

The selection is a pure function from (format list, display state, settings) to an output kind. It is tested without a device.

Whether Windows Vulkan drivers list these pairs is **unverified**. Only DXGI's pairs are documented by Microsoft (section 7.3).

### 7.2 Encodings

The Vulkan rule, verified 2026-12-03 on `VkColorSpaceKHR`: "Applications should ensure that the appropriate transfer function has been applied." Only sRGB pixel formats encode implicitly. So the output transform always encodes in the shader:

- **sRGB**: piecewise sRGB OETF into a `Unorm` target. Into an `Srgb` target the hardware does it and the shader writes linear.
- **scRGB**: `eExtendedSrgbLinearEXT` is "encoded using a linear transfer function". The shader writes linear Rec.709 where 1.0 = 80 nits: nits from the paper-white scale (section 7.3), divided by 80.
- **HDR10**: operator output primaries (Rec.709 in v1) to Rec.2020 matrix, then nits from the paper-white scale (section 7.3), then the ST 2084 PQ encode.

The output transform is one fragment pass writing the present target. It replaces the `EndBlock` blit (`EndBlock.cpp:68-71`, V) when the chain is on. Without the chain, `EndBlock` stays as it is.

### 7.3 Paper white

- Microsoft, verified 2026-12-03: "Windows defines the nominal, or default, reference white level at 80 nits." and "On desktop HDR monitors, SDR reference white levels are typically set to around 200 nits." A desktop app reads it with `DISPLAYCONFIG_SDR_WHITE_LEVEL` and `QueryDisplayConfig`. SDL3 exposes the same value as `SDL_PROP_WINDOW_SDR_WHITE_LEVEL_FLOAT`, in scRGB units (section 2.4), so nits = value * 80.
- Paper-white default: owner call 26. Proposal: the OS SDR white level of the window's display, unless the user set an override. Where the override lives: owner call 10.
- The tone map output 1.0 maps to paper white. In SDR, paper white is the display's white, so the scale is 1.
- Where it is applied (stated here only): the tone map pass (section 6.4) defines its output in paper-white units by the `displayLinear` contract (section 4.2) and multiplies by nothing. UiComposite (section 7.4) blends in the same units. The one multiply by `paperWhiteNits` is in the output transform (section 7.2): scRGB writes `displayLinear * paperWhiteNits / 80`, HDR10 PQ-encodes `displayLinear * paperWhiteNits` after the gamut matrix, sRGB uses scale 1. Section 6.4 names the unit, section 7.2 applies the scale; they are not two scales.
- HDR highlights: AgX and PBR Neutral end in [0, 1]. PBR Neutral says so outright. So v1 shows SDR-range images at paper white on an HDR display, without highlight headroom. An HDR variant of the operator is owner call 8.

### 7.4 UI composite

- UI is SDR content. It is drawn as today into its own `B8G8R8A8Unorm` layer (`ReflowFragment.hpp:26`, V).
- `UiComposite` decodes the layer from sRGB to linear, places its white at paper white (`displayLinear` 1.0; the nits scale is the output transform's, section 7.3), and blends it over `displayLinear` before the output transform encodes. Paper-white scaling follows Microsoft's rule for one-surface composition: "you're responsible for performing the SDR reference white level adjustment yourself."
- Blending in linear changes antialiased UI edges slightly compared with today's gamma-space blend. The UI goldens (`UiFragmentTest.cpp`, V) are checked again in W23.2.
- In SDR the composite and the encode merge into one pass (decode, blend, encode).
- Source of the UI layer: the UI is a separate renderer and shape (`Shape/EditorShape.cpp:14`, V), not part of the scene shape. A presenting scene shape would have to import a UI layer that another renderer draws. Owner call 20: (a) import it now, or (b) keep `UiComposite` a seam and build it in the HDR-window step (step 9, with owner call 15).

### 7.5 Which window shows HDR first

The editor puts the viewport inside the UI as an 8-bit texture (section 2.3). HDR in the editor window means an FP16 viewport texture and a linear-light UI pass. A scene shape that presents directly only needs the `EndBlock` present path, which exists. No such renderer is registered at V. Owner call 15.

## 8. Jitter and motion vectors

### 8.1 Jitter

- Produced by `SceneViewSource::fill` (`SceneView.cpp:78`, projection at `:86`, F), which already writes the projection. It adds a sub-pixel offset to the projection when Temporal is on.
- Sequence: Halton(2,3). FSR documentation, verified 2026-12-03: "Internally, these function implement a Halton[2,3] sequence". Phase count: FSR's rule `ceil(8 * n^2)`, with n the scaling factor per dimension, output size over render size: "Custom | [1..n]x (per dimension) | `ceil(8 * n^2)`", and Quality "1.5x (per dimension)" gives 18 (FSR2 README, `GPUOpen-Effects/FidelityFX-FSR2` at `1680d1ed`, fetched 2026-12-03). Native TAA is n = 1, so 8 phases; whether 8 suffices for TAA alone is **to be measured** (owner call 30). Projection offset `2 * jx / renderWidth`, `-2 * jy / renderHeight` (same page). The sequence never returns (0, 0).
- The frame inputs gain `jitter`, `previousViewProjection` (unjittered) and `historyReset`. The scene view keeps last frame's unjittered view-projection per target key, next to the existing `_kept` map (`SceneView.cpp:90`, F). This contract is owner call 38.

### 8.2 Motion vectors

- Target: `sceneVelocity`, `R16G16Sfloat`, UV delta from current to previous position, unjittered. FSR's rule, verified: "Motion vectors should not have jitter applied". FSR rescales other ranges with `motionVectorScale`, so UV units fit.
- Producer for opaque geometry (owner call 11). There is no geometry prepass to extend: the depth pass only clears (section 2.5). The forward pass is the only pass that draws opaque geometry. Options: (a) `ForwardMaterialBlock` gains a second colour attachment `sceneVelocity` (`ForwardMaterialBlock.cpp:98`, V), written from current and previous clip positions: one extra `R16G16` write per shaded fragment, overdraw included, and no new pass; (b) a new depth and velocity pre-draw replaces the clear-only depth pass, which retires the Q15.4 shortcut (`DepthBlock.cpp:53`, V) before the visibility buffer: a second geometry pass (vertex cost doubles), but early depth then removes forward overdraw. Default (a). Both need a previous model matrix per instance. **Ruling Q15.4** (2026-11-24, Decisions row of the [rendering composition exploration](../render-graph-gpu-driven/rendering-composition-exploration.md)): "**Decided (owner, 2026-11-24)**: one path. The engine shape enforces the visibility buffer (performance, micropolygon rendering); demand prunes blocks only. Forward stays for transparency and exotic BRDFs per Q15.2". So a velocity writer on the opaque forward pass is replaced when the visibility buffer lands (call 11).
- Where the previous model matrix lives is owner call 31. Facts: the instance matrices are one shared `SparseInstancePooled<math::mat4> staticInstancePool` (`Engine.Graphics/Pool/SceneResourcePool.hpp:48`, F). Rev 1 noted that legacy passes bind it too; at F its only users are `SceneView.cpp:224`, `StaticGeometryModel.cpp:59, 134, 156` and `SceneResourcePool.cpp` (F, `git grep`), so no legacy code is left to touch. `StaticGeometryModel.cpp:131-141` (V) writes the matrix only when `isDirty`, so a previous matrix kept beside it goes stale for an object that stops moving. Instance count comes from `frame.inputs.instanceCount` (`SceneView.cpp:87, 170`, F).
- Static objects need no previous matrix: their velocity is camera motion only. The velocity pass can reconstruct it from depth and `previousViewProjection`. **Proposal**: write it in the producing pass for all objects anyway. One path, one test.
- Sky: velocity from rotation only (camera translation does not move it). Written by the sky pass, or by a clear to "camera-only" plus reconstruction in Temporal for pixels at far depth. **Proposal**: reconstruct in Temporal for depth == 1 (depth convention in section 2.5: sky pixels keep the 1.0 clear). No change to the sky pass.

### 8.3 Seams

- **Skinned**: the v2 forward pass draws static meshes. When skinning reaches v2, the skinning pass keeps last frame's skinned positions (or bone matrices) and the velocity shader reads them. The seam is the vertex input `previousPosition`, filled with the current position for non-skinned meshes. W23.2 only reserves the name `previousPosition`; it does not change the vertex layout.
- **Transparent**: W22.1 owns it. The work page code design gives `RefractionPass` "writes transparent motion vectors". The seam here: `sceneVelocity` is a normal graph resource, so a later transparent pass writes a later version of it, and Temporal reads the latest version. The OIT composite feeds a reactive mask (`R8Unorm`) for TAA and FSR.
- **Large world** (seam with the large-world design, A-007, not accepted): velocity and jitter are computed from camera-relative positions (current and previous model-view in camera space), never from absolute world positions, so their precision does not fall with distance from the origin. The previous matrices follow the same rule when the origin rebases.
- Cost method: compare frame time with and without the velocity attachment in the producing pass, on an optimised build (section 12). No number here.

## 9. HDR swapchain on Windows

### 9.1 Vulkan

- Enable `VK_EXT_swapchain_colorspace` in `Application::getExtensions` (`Application.cpp:133-152`, M) when the instance offers it. Refpage, verified 2026-12-03 in the input notes: instance extension 105, requires `VK_KHR_surface`. It is optional: without it the list holds only sRGB pairs and selection falls back.
- `VK_EXT_hdr_metadata` (`vkSetHdrMetadataEXT`) sets SMPTE 2086 mastering metadata on the swapchain. v1 does not need it for scRGB. Its exact semantics on Windows are **unverified**. Left for later (section 20).
- The create info takes the selected colour space instead of the constant at `VkSurfaceSwapchain.cpp:70` (M).

### 9.2 Platform layer

`Engine.Platform` must provide, per window (owner call 9):

- the display under the window centre, its HDR state and its SDR white level in nits;
- an event when any of those change.

**Proposal**, option (a) of owner call 9: SDL3 is already the window layer (section 2.4), so the platform reads the vendored SDL 3.2.22 properties per window: `SDL_PROP_WINDOW_HDR_ENABLED_BOOLEAN`, `SDL_PROP_WINDOW_SDR_WHITE_LEVEL_FLOAT` and `SDL_PROP_WINDOW_HDR_HEADROOM_FLOAT` (`SDL_video.h:1428-1439`). It re-reads them on `SDL_EVENT_WINDOW_HDR_STATE_CHANGED` and `SDL_EVENT_WINDOW_DISPLAY_CHANGED` (`SDL_events.h:153, 163`) and raises one `Engine.Platform` event. No Win32 code and no new dependency. Whether SDL raises the event when HDR is toggled in Windows settings is **unverified**; an owner run checks it (section 13).

Option (b): Win32 directly. Microsoft's guide (verified 2026-12-03): "Win32 desktop apps don't have a native mechanism to respond to Advanced Color capability changes." The guide's DXGI method is `IDXGIFactory1::IsCurrent` per frame plus `WM_SIZE`, "which indicates that your app might have moved between different displays". Heliogrim does not use DXGI. So: on `WM_SIZE`, `WM_MOVE` end and `WM_DISPLAYCHANGE`, re-read `QueryDisplayConfig` for the window's monitor and compare white level and advanced-colour state, with a poll if HDR toggles raise no message (**unverified**; an interval such as once per second is an example to be measured, not a default). More code, Windows only, and it bypasses the SDL window layer.

The input v2 design (in review, not accepted) proposes SDL 3.4. The three properties and the event already exist in 3.2.22, so option (a) does not depend on that design.

### 9.3 Display change and moving windows

- Event from the platform: the render target re-selects the output kind (section 7.1) with a fresh format list.
- Same kind: only paper white changes. That is a per-frame parameter. No recompile.
- Kind changed (SDR to HDR or back): recreate the swapchain with the new format and colour space. The present target's description changes, so the graph recompiles (render graph v2 design 5.3, "An import's description changes ... Recompile").
- Prerequisite: there is no recreate path today (`RenderTarget.cpp:134`, V). The resize and recreate path must exist first. That is its own issue (section 17, finding 4), drafted, not filed: `.superpowers/sdd/2026-12-03-post-chain/issue-draft-swapchain-recreate.md` in the engine checkout.
- A window straddling two displays: Microsoft says the OS reports "the main display (main being defined as the display containing the center of the window)", and DWM clips content on the SDR part. The engine follows the centre display. No special case.

## 10. Temporal: TAA and the upscaler seam

### 10.1 TAA v1

- Inputs: `sceneColor`, `sceneDepth`, `sceneVelocity`, `previous(taaHistory)`, `previous(taaDepthHistory)`, `previous(exposure)`. `sceneDepth` is transient (section 2.5), so last frame's depth exists only if Temporal keeps it: owner call 19.
- Method: reproject history with the velocity of the nearest-depth (minimum depth, section 2.5) pixel in a 3x3 window, clamp history to the neighbourhood colour box in YCoCg, blend with a small current weight (owner call 30). History is sampled with a Catmull-Rom filter. This follows Karis, "High Quality Temporal Supersampling", SIGGRAPH 2014 (**unverified**, not re-read).
- Colour is tonemapped reversibly inside the TAA pass before the clamp and blend (`c / (1 + luma)`) and inverted after. The pass first multiplies by `previous(exposure)`, so the luma weight works on exposure-scaled colour, as the display will see it; it divides the exposure out again before writing, so `postColor` and `taaHistory` stay scene-referred. This limits fireflies and does not touch the chain's colour spaces.
- Disocclusion: velocity pointing outside the screen, or a depth mismatch with last frame (owner call 19), drops history weight.
- One fragment pass. Writes `postColor`, `taaHistory` and, per owner call 19, `taaDepthHistory`.

### 10.2 The upscaler seam (Ruling Q23.2)

R6: upscalers are acknowledged, not wanted now. W23.2 keeps the seam only; no upscaler is built. The seam is the Temporal stage itself:

- One feature, `postTemporal`, has one provider at a time: TAA, an upscaler, or none. "every feature has at most one provider" (`Declare/BlockRegistry.hpp:12-13`, V).
- Inputs at render resolution: colour, depth, velocity, `exposure`, optional reactive mask. Output: `postColor` at output resolution.
- Render resolution: scene targets use `ExtentRule::eTargetRelative` with `scale` below 1 (`ResourceDesc.hpp:71-80`, V). TAA uses scale 1. Post stages after Temporal use scale 1.
- The provider tells the scene view its jitter phase count and render scale through the settings.

What FSR would need at the seam (verified 2026-12-03 on the FSR upscaler page): colour and depth at render resolution, motion vectors "2x FLOAT", exposure 1x1 `R32_FLOAT`, reactive and T&C masks `R8_UNORM` (masks from W22). All but the masks exist after W23.2.

## 11. FSR as a dependency (deferred, R6)

Deferred. Kept from rev 1 as facts for a later call, fetched 2026-12-03: `GPUOpen-LibrariesAndSDKs/FidelityFX-SDK`, "AMD FSR™ SDK 2.4.0", upscaler 3.1.6, samples MIT (`Kits` licence **unverified**); Vulkan 1.x backend with its own HLSL or GLSL shaders and its own command recording on a raw `VkCommandBuffer`. That bypasses ASL and `RenderCommandBuffer` (section 18, conflict 5). Source size, shipped binaries and FSR 4 on Vulkan: **unverified**.

## 12. Performance method

No numbers in this design. Method for W23.2:

- Build: RelWithDebInfo or Profiling, never Debug.
- Scene: the reference scene, fixed camera, fixed time: owner call 32.
- Run: `dist\RelWithDebInfo\amd64-windows\Heliogrim-Engine.Graphics.Gpu.Test.exe` (follows the Debug layout; **not checked**).
- Resolution: owner call 17.
- Timing: GPU timestamp queries around each post pass. Only `GraphBenchTest.cpp` (`Engine.Graphics.Gpu.Test`, V) measures today; W26.4 (being designed) is the seam that would own timestamps later (call 32). Warm-up and recorded frame counts are to be measured (call 30); record the median and the 95th percentile. Record GPU, driver and resolution with the numbers.
- Per stage and the whole chain. One run with each stage off, to check the sum.
- Cross-check one run in a vendor profiler (RGP or Nsight) by hand. Captures are not checked in.
- Results go into the W23.2 PR, as for W14.2.
- Display moves between an SDR and an HDR display are not covered by any automated run.

## 13. Tests per "Done when"

#103 "Done when" and W23.2 "Done when" ("post goldens pass; SDR and HDR output verified on one display each"):

**Per stage and in combination** (#103: "when each post stage is toggled, then golden images pass per stage and in combination").

- Each stage gets a GPU test in `Engine.Graphics.Gpu.Test` on a small raster with controlled inputs and a CPU mirror, as the harness does today. Exposure: a known luminance field gives a known EV. Bloom: an impulse through the realtime path matches the PSF within the fit tolerance (section 5.2), and energy is preserved; once the FFT path exists, both paths are compared on the same impulse. Physical camera: EV100 and CoC functions against their formulas (section 5.3). ToneMap: each operator against its mirror over a ramp. Grade: an identity LUT is a no-op; a known LUT gives known outputs. OutputTransform: sRGB, scRGB and PQ encodes of a nits ramp against mirrors.
- Combination: the full chain on a small synthetic scene, mirror = composition of the stage mirrors. Run with each subset of optional stages. Every subset must compile (graph validity, section 4.3) and match its mirror.
- AgX (rev 2.1, call 3): the clean-room validation targets of section 6.1 as CPU mirror tests (hue preservation and smooth desaturation on saturated ramps, monotonic curve with continuous derivative, neutral axis, inset/outset and log round trips), then the GPU operator against the mirror. Reference values are computed by the mirror in code, so no data file is needed (harness rule, call 13). A failed target is a stop point for the fallback of call 3, not a tolerance to widen.
- FFT (rev 2.1, call 44): the ASL Stockham FFT against a CPU reference DFT in the test bundle: forward and inverse on random, impulse and constant inputs per supported size and radix; round trip `ifft(fft(x)) = x`; convolution of an impulse returns the PSF; Parseval energy check. Tolerances per test (call 30).
- Bloom sources (rev 2.1): physical and artistic PSFs both pass the unit-energy, zero-sum scatter and realtime-vs-FFT impulse tests.
- Working space (rev 2.1, call 40): every mirror and GPU test that involves colour runs under both settings, Rec.709 and Rec.2020: the matrix triples round-trip; an sRGB texture converted at sample equals the same texture converted on the CPU; a neutral grey and a Rec.709 ColorChecker patch fed straight into the chain (no lighting, whose products differ per basis) give the same display output under both settings (within tolerance; holds because every operator's input space is fixed, section 6.1, and the grade LUT is converted, not re-authored, section 4.6); a saturated out-of-709 light stays positive under Rec.2020. A device-free check that the setting changes the settings hash (switch = recompile) and that no texture asset is rewritten on a switch.
- Reference-scene image goldens: owner call 13.
- **CI** (seam with the CI design, A-002, not accepted): goldens and mirror tests run headless in `Heliogrim-Engine.Graphics.Gpu.Test` under the `gpu` label, so CI can run or skip them once lavapipe CI (W26.3) exists. Golden tolerances are per test, because lavapipe and desktop GPUs differ in the last bits.

**HDR test pattern** (#103: "a calibrated test pattern measures correctly").

- Automated, headless: the output transform's encodes against mirrors (above); the output-kind selection function against fake format lists and display states, including "SDR display selects sRGB" (#103: "the sRGB path is selected automatically").
- Owner run, one HDR and one SDR display: a pattern mode renders patches at known nits (examples, not defaults: 80, 203, 400, 1000) through the real output transform. The owner checks with a colorimeter or the display's own readout. The pattern is enabled by a launch option or config key, never by injected input, and the run never takes focus from another window. The owner run sets the HDR config key (off by default under call 23 option b). If it passes, the owner rules call 23 again to flip the default; no task flips it.

**Ghosting** (#103: "a moving skinned character and a transparent surface ... no ghosting beyond tolerance ... in the golden video").

- v1, headless: a scripted object moves across a textured background over N frames. TAA output is compared against a reference made by averaging many jittered samples of the same frame. The metric is the error inside the region the object just left, against a tolerance. Velocity is checked on its own: rendered velocity against analytic velocity of the scripted motion.
- Skinned and transparent cases need skinning in v2 and W22.2. Owner call 12.

**Cost**: section 12.

Test targets: `Heliogrim-Engine.Graphics.Gpu.Test` for GPU tests (`Engine.Graphics.Gpu.Test/CMakeLists.txt:5`, V). Pure functions (output selection, jitter sequence, EV maths) and device-free graph checks (every subset of stages compiles) go into the new test bundle of section 3 (call 25), which needs a CMake reconfigure in step 1.

## 14. W23.2 and W23.3

**W23.2** builds:

- the post bundle (call 25), the chain order (call 39), `postColor` and the toggles;
- jitter, previous matrices (call 31), `sceneVelocity` for opaque static and moving meshes, the frame-input contract (call 38);
- TAA with history reset (the camera-cut source per call 35);
- the working-space project setting (call 40, resolved: Rec.709 or Rec.2020, default Rec.2020, specialisation constant, matrix triples, per-space LUT bake, conversion at load or sample) and the gamut step before the operators (call 41);
- the `PhysicalCamera` set and the light-unit contract per calls 42 and 43;
- exposure (histogram or fallback per owner call 6), manual exposure and compensation per owner calls 34 and 43, and the PSF builder (physical and artistic sources) plus the realtime fitted bloom (section 5.2; the Bloom stage is absent until W12.2 has landed, no stopgap; call 46);
- tone map with the clean-room AgX (or its call 3 fallback) and PBR Neutral (and ACES per call 1; under (c) a bake tool and a 3D LUT path), the asset-preview switch per owner call 33, log-space grading with the LUT source of owner call 5;
- output transform for sRGB, scRGB and HDR10, the capability query, SDR fallback, paper white;
- the platform display query and change event, and swapchain recreate on kind change (after the recreate prerequisite);
- UI composite in linear light (or, per owner call 20, its seam only);
- the migration (section 15), the tests (section 13), the cost record (section 12);
- blending modes only if owner call 36 keeps them.

**W23.3** builds:

- depth of field and motion blur blocks between Temporal and ExposureMeasure, reading `sceneDepth` and `sceneVelocity`;
- the FFT bloom realisation (physical and artistic sources) on the own ASL Stockham FFT (call 44, resolved by C9) and its CPU-reference tests;
- W23.3 "Done when" (work page): "FSR runs through the seam without pipeline changes; DoF and motion blur goldens pass." Under R6 the FSR part is deferred; the work page is not edited here.

**Later chunk** (not numbered here): the cinematic accumulation driver (section 1.1).

## 15. Migration from the inline ACES

1. Add the post blocks (call 25) and new shader files under `assets/shader/post/*`. Nothing uses them yet.
2. The switch-over is one state change in which exactly one tone map runs: remove `tonemapAces` and `pow(..., 1/2.2)` from `brdf/brdf.fs.asl:24-25` and `skybox/sky.fs.asl:13-14`; add ToneMap and OutputTransform to `makeSceneViewRendererSpec` (block list `SceneView.cpp:308-321`, F); update the CPU mirrors in `SceneShapeTest.cpp:89-92` to expect linear scene colour. While `assets/` is an untracked junction shared by all checkouts, the shader edits cannot land in the same commit as the C++ change: how they land together is owner call 27, and the step stops before the first edit of an existing shader until it is ruled. Whether `EndBlock` leaves `makeSceneViewRendererSpec` (both it and OutputTransform import `target`, `EndBlock.cpp:54`; `EndBlock` provides `present`, `:44`, V) is owner call 28. Impact on the untracked `Engine.Graphics.Gpu.Test/Test/EditorSceneTest.cpp` in the main checkout: **not checked**.
3. `shared/tonemap.asl` keeps `tonemapAces` if owner call 1 keeps the fit. `tonemapUncharted2` is used only by `postprocessing/pp.fs.asl`, which has no C++ user since PR #369 (section 2.1); removing both is a shader edit under call 27.
4. The viewport output changes look: AgX (or the call 2 default) instead of ACES, and the sRGB curve instead of `pow(1/2.2)`. This is expected. The owner sees it in the editor run.
5. `EndBlock` keeps its blit for shapes without a chain.

## 16. Order of work and gates

Every row carries the gate **design accepted**. The rev-1 gate "PR #343 merged" is met (render graph v2 on master, R7). Shader files per step follow owner call 27.

**Proposal (rev 2.1, owner call 46): pull W12.2 forward.** W12.2 (ASL compute pipelines; blocked per the round-2 brief) gates the histogram exposure (step 5, call 6 (a)), both bloom realisations (step 5 pyramid and streaks, W23.3 FFT) and the own FFT (call 44). Without it step 5 ships a mean exposure and no bloom. Proposal: schedule W12.2 as a prerequisite step before step 5, in parallel with steps 0 to 4 (none of which needs compute); its own blockers are not analysed here (section 21).

| Step | Work | Shader files | Extra gates |
|---|---|---|---|
| 0 | Swapchain recreate path (finding 4), own issue (draft `issue-draft-swapchain-recreate.md`) | none | none |
| 1 | Post bundle and test bundle (call 25), CMake reconfigure, `postColor`, colour input rule, toggles, the `ViewKind` set and default post settings. First failing test: "the graph is valid with an empty chain" (ToneMap and OutputTransform only), then every subset | none | calls 1, 2, 10, 18, 22, 24, 25, 36, 39; the working-space setting key (call 40 resolved) |
| 2 | Tone map pass with operators, gamut step, mirrors | creates `post/tonemap.fs.asl` and a fullscreen vertex shader; operators into `shared/tonemap.asl` (existing file, call 27) | calls 1, 2, 3 (clean-room AgX targets met, else its fallback), 10, 24, 27, 33, 41; call 40 resolved (both settings built); under call 1 (c): the ACES 2.0 bake tool (OCIO 2.4.2+ or the reference code) and a 3D LUT path (call 5 (a), or a strip of matching size) named |
| 3 | Output transform sRGB, migration (section 15); working-space conversion (both settings, call 40 resolved) in the lighting shaders and at texture load or sample | creates `post/output.fs.asl`; edits `brdf/brdf.fs.asl:24-25`, `skybox/sky.fs.asl:13-14` | calls 2, 10, 27, 28; gap 3 (declared colour spaces) |
| 4 | Grade LUT in log space, LUT source | edits `post/tonemap.fs.asl` | calls 4, 5, 10; under call 5 (c): strip format and layout, the view LUT's path into the graph, and the importer keeping the strip linear stated (section 6.3) |
| 5 | Physical camera, exposure, PSF builder and realtime fitted bloom | creates the exposure and bloom shaders under `post/` | calls 6, 10, 14, 21, 22, 30, 34, 37, 42, 43, 46; with call 6 (a): W12.2 (ASL compute) landed; bloom passes only with W12.2 landed, otherwise step 5 ships without the Bloom stage (section 5.2 rule, R3), never with a fragment-only fit; target key unchanged by resize checked (section 4.4); veiling-tail model specified (section 22, gap 4) |
| 6 | Jitter, previous matrices, `sceneVelocity` | edits the forward material shaders (`brdf/brdf.fs.asl` and its vertex shader; file name not checked) | calls 10, 11, 22, 25, 27, 31, 38 |
| 7 | TAA with history reset and depth history, ghosting test | creates `post/taa.fs.asl` | calls 10, 12, 14, 19, 22, 30, 35 |
| 8 | Capability query, platform display state, scRGB and HDR10, paper white | edits `post/output.fs.asl` | calls 7, 8, 9 (both parts), 10, 23, 26; step 0 |
| 9 | UI composite in linear light; HDR window | creates `post/ui-composite.fs.asl` | calls 15, 20; step 8 done; under call 15 (a): the game-window boot issue (draft `issue-draft-game-window-boot.md`) resolved |
| 10 | Goldens and cost record | none | calls 13, 17, 30, 32 |
| W23.3 | DoF, motion blur, FFT bloom realisation on the own ASL Stockham FFT | not planned | calls 43, 45, 46; W12.2 landed; W23.2 done. FSR deferred (R6, call 16) |

Every owner call and the steps it gates:

| Call | Steps | Call | Steps | Call | Steps |
|---|---|---|---|---|---|
| 1 | 1, 2 | 16 | deferred (R6) | 31 | 6 |
| 2 | 1, 2, 3 | 17 | 10 | 32 | 10 |
| 3 | 2 (rewritten, C8) | 18 | 1 | 33 | 2 |
| 4 | 4 | 19 | 7 | 34 | 5 |
| 5 | 4 | 20 | 9 | 35 | 7 |
| 6 | 5 | 21 | 5 | 36 | 1 |
| 7 | 8 | 22 | 1, 5, 6, 7 | 37 | 5 |
| 8 | 8 | 23 | 8 | 38 | 6 |
| 9 | 8 | 24 | 1, 2 | 39 | 1 |
| 10 | 1 to 8 | 25 | 1, 6 | 40 | resolved (RW); built in 1, 2, 3 |
| 11 | 6 | 26 | 8 | 41 | 2 |
| 12 | 7 | 27 | 2, 3, 6 | 42 | 5 |
| 13 | 10 | 28 | 3 | 43 | 5, W23.3 |
| 14 | 5, 7 | 29 | retired (rev 2) | 44 | resolved (C9); built in W23.3 |
| 15 | 9 | 30 | 5, 7, 10 | 45 | W23.3 |
|  |  |  |  | 46 | 5, W23.3 |

## 17. Findings

1. Rev 1: a legacy tone map pass existed (`PostProcessPass.cpp:337-340`, M, V). Rev 2: deleted with the legacy renderer (PR #369); at F no tone map pass exists anywhere, and `pp.fs.asl` is an orphan shader file (section 2.1).
2. The forward material shader tone maps too: `brdf/brdf.fs.asl:24-25` (V). So all v2 scene colour is display-referred, not only the sky.
3. Both v2 shaders encode with `pow(1/2.2)`, not the sRGB curve, and write into an `R16G16B16A16Sfloat` target.
4. No swapchain recreate path (`RenderTarget.cpp:134`, V). HDR switching and display moves need it. It should become its own issue, fixed before the HDR tasks: drafted, not filed, `.superpowers/sdd/2026-12-03-post-chain/issue-draft-swapchain-recreate.md` in the engine checkout.
5. Surface format selection has an assert as its only fallback (`Surface.cpp:91`, M).
6. Compute passes run on V only with hand-built SPIR-V (`fillSpirv` at `ExecutorTest.cpp:186-196`, `sampleSpirv` at `:1540-1550`, V); ASL compute is W12.2.
7. No pass draws geometry before the forward pass: the depth pass only clears, under the Q15.4 shortcut (`DepthBlock.cpp:53`, V). `sceneDepth` is transient.
8. SDL3 (vendored 3.2.22) is already the window layer and exposes the HDR state and white level per window (section 2.4); the engine reads none of it.
9. Switch selection is not wired, so post toggles use settings recompiles in v1.
10. The v2 tree does not track `assets/` in git at `e3db167a0` (`.gitignore:46`), and its `assets` is a junction to the main checkout's: shader edits are neither per worktree nor committed (owner call 27). Shader citations are worktree files.

## 18. Conflicts

1. **ACES.** Issue: "ACES as an option". Q23.1 names only AgX and PBR Neutral. Owner call 1.
2. **Query placement.** Work page: "swapchain colour-space query (`Engine.Driver.Vulkan`)". Code: the swapchain and surface live in `Engine.Graphics` (section 2.4). Owner call 9.
3. **Golden images.** Issue: "golden images pass". Harness design section 3 (owner, 2026-11-14): "Whole effects are never included, and neither are binary or generated assets." Owner call 13.
4. **Ghosting scope.** Issue: "a moving skinned character and a transparent surface". V has no skinned path in the graph, and transparency is W22.2. Owner call 12.
5. **FSR and house rules.** Q23.2 names FSR as the one upscaler. FSR's Vulkan backend brings its own GLSL or HLSL shaders and records its own commands. #103: "FSR as the first portable upscaler integration once its SDK fits the vendor policy." House rules (standing owner rules, W23.1 brief, 2026-12-03): "all shaders in ASL"; "the owner's agnostic RenderCommandBuffer layer is not legacy and is not removed or bypassed". No decision here: owner call 16, answered by R6 (seam only, deferred).
6. **Grade order.** Issue order: "tone map, colour grading (3D LUT in log space)". A log-space LUT after a display transform has no single log. Owner call 4.
7. **HDR and the operators.** PBR Neutral: "only supports output to sRGB". The issue asks for HDR10 and scRGB output. Owner call 8.
8. **AgX licence vs Ruling Q23.1.** Q23.1 names AgX as the game view default. Neither `sobotka/AgX` (`"license": null`, no licence file) nor `EaryChow/AgX` (no licence file, no SPDX) grants a licence; the Blender config refers to an `ocio-license.txt` that was not found (research-gamut section 4, V). Shipping AgX constants, curve or LUT data needs a written grant or an independently derived operator with the same properties. The ruling stands; this design does not change the default. **Resolved 2026-12-05 by ruling C8**: a clean-room AgX with own constants, no third-party data; fallback ACES 2.0 or PBR Neutral (Apache-2.0) if the own targets are not met (section 6.1, call 3).
9. **FFT backend vs house rules.** VkFFT (MIT) compiles GLSL kernels at runtime through glslang and appends them to the user's command buffer (V). House rules: "all shaders in ASL"; `RenderCommandBuffer` is not bypassed. Same shape as conflict 5. **Resolved 2026-12-05 by ruling C9**: own ASL compute FFT (Stockham radix) through `RenderCommandBuffer`; VkFFT rejected (call 44).
10. **Research vs R3 on bloom and aperture.** research-camera recommends "Bloom: unchanged, independent of aperture" and "let bokeh own the aperture shape". R3 asks for the correct physical bloom, whose PSF follows the aperture (research-bloom). This design follows R3 (section 5.2); the research lean is recorded, not applied. **Resolved 2026-12-05 by ruling C10**: the physical PSF source takes the diffraction term from the aperture and the scatter term from lens parameters; an artistic source overrides them for games; source and realisation are orthogonal (section 5.2).

## 19. Owner calls

Each has a default, except calls 27, 31, 41 and 46, which carry only a marked recommendation or proposal, and part 2 of call 9 and call 45, which carry neither. Call 29 is retired; call 16 is answered by R6. Calls 40 and 44 are resolved and call 3 is rewritten by the round-2 rulings of 2026-12-05 (RW, C9, C8). Costs are rough work and risk, not measured.

1. **Keep ACES as an option.** (a) Keep the Narkowicz fit: the function exists (`tonemap.asl:13-21`); cost is one enum value, one mirror, one test; no gamut mapping, Rec.709 only. (b) Drop: one operator less to maintain; the issue line is not met. (c) Rev 2: ACES 2.0 output transform from the Apache-2.0 reference code (a revision at or after the 2025-09-26 relicence commit, section 23), baked to a 3D LUT per display target: gamut-aware with hue held fixed, SDR and HDR targets (section 4.6). Costs: a bake tool (OCIO 2.4.2+ or the reference code), which no step builds yet; a 3D LUT per output kind (33^3 or 65^3) and a 3D LUT import path, which call 5's default (c), a 2D strip, does not give; the trademark check on the name "ACES" (section 23). The same per-display LUT form is call 41 (c), and its HDR targets are one form of call 8 (b). **Default: (c), ship ACES 2.0 as an optional operator; no view defaults to it unless call 3's fallback applies** (rev 1: (a)). This design's reason: the Narkowicz fit is gamut-blind, so it cannot take the wide working space of call 40.
2. **Tone map default for the editor scene viewport.** (a) AgX, like the game view: what the editor shows is what the game shows. (b) PBR Neutral, like asset verification: colours of materials are easier to judge. Cost is equal. **Default (a)**; the asset preview opens on PBR Neutral with the switch.
3. **AgX form** (rewritten rev 2.1 by ruling C8, 2026-12-05). **Ruling C8**: AgX is a clean-room implementation from the published method (log2 encode, inset matrix, sigmoid, outset matrix); no Sobotka or EaryChow constants, matrices or LUT data; own derived matrices, range and curve, validated against own targets (section 6.1, tests in section 13). If not achievable, fall back to the next-best permissively licensed operator: ACES 2.0 (Apache-2.0) or Khronos PBR Neutral (Apache-2.0). Ruling Q23.1 (AgX as the game view default) stays. The rev-2 options (a) Sobotka analytic fit, (b) spi1d table and (c) Blender/EaryChow variant are **withdrawn**: each took third-party data. Godot's AgX (credited to begla/iolite under MIT per the PR text; "close to Sobotka's") is prior art only and does not change the ruling. Left to decide: the sigmoid form (analytic, no LUT, is this design's proposal), and which fallback applies if the targets fail. **Default: analytic clean-room AgX in ASL with a CPU mirror; fallback ACES 2.0** (gamut-aware with an HDR form; only if call 1 is (c), with its bake tool and 3D LUT path; otherwise the fallback is PBR Neutral, which then also serves the game view). The fallback choice is the owner's: C8 names both operators. Conflict 8: resolved.
4. **Grade position.** (a) In log space before the operator, inside the tone map pass: one LUT for all operators and outputs. (b) After the tone map, as the issue orders: one LUT per output kind. **Default (a).**
5. **LUT asset form, and whether W23.2 builds one.** (a) A new 3D texture asset type (32^3, `R16G16B16A16Sfloat`) imported from `.cube`: no design exists; it needs the asset type's fields, the `.cube` parsing rules (size, domain, 1D or 3D), storage layout and versioning, the loader path and the editor import entry, written before step 4. (b) Read `.cube` text at runtime: no asset type, but a parser in the runtime and no packaging. (c) A 2D strip LUT (for example 1024x32, 32 slices side by side) through the existing texture asset path: no new asset type or importer; one extra sample and a lerp between slices; whether the texture importer keeps a strip linear is **not checked**. (d) Defer the LUT asset out of W23.2: the grade stage exists, tests build their LUT in code, nobody can author a grade yet. **Default (c).**
6. **Exposure v1 method.** (a) Histogram in compute as the issue says; needs compute pipelines on V, which W12.2 owns. (b) Fragment downsample to a mean now, histogram later: no dependency, less robust to outliers. **Default (a) if W12.2 (ASL compute) has landed at task start, else (b) with the histogram as a follow-up.** Compute already runs on V with hand-built SPIR-V, which the ASL rule excludes for engine shaders. Bloom has no such fallback: without W12.2 the Bloom stage is absent and step 5 ships exposure, camera and the CPU PSF builder without bloom (section 5.2 rule, from R3). Rev 2.1: call 46 proposes pulling W12.2 forward so that (a) applies.
7. **HDR format preference.** (a) scRGB first: Microsoft's general recommendation ("the only option that works for all types of Advanced Color displays"), allows blending, 64 bits per pixel. (b) HDR10 first: 32 bits per pixel, PQ encode in shader, Microsoft limits it to D3D in its guide. **Default (a)**, HDR10 when scRGB is not listed.
8. **HDR tone mapping.** (a) v1 maps the SDR operator output to paper white: no cost beyond the scale. Plainly: HDR output in v1 then gives scene content no highlight gain; only the test pattern uses the headroom. (b) An HDR variant now (operator peak at display peak over paper white): highlights use the headroom; needs a traced HDR form and display peak data. Rev 2: traced HDR forms exist: Blender's "AgX - HDR 1000 nits" view (licence unclear; rev 2.1: not usable as data under ruling C8, an HDR clean-room AgX would be our own) and ACES 2.0 Rec.2020 HDR 500 to 4000 nits (Apache-2.0), both as LUTs (section 4.6). **Default (a).**
9. **Capability query placement and display source.** Surface formats go to `Engine.Graphics/Surface` in both options, where the swapchain code is; the work page's `Engine.Driver.Vulkan` holds no swapchain code, so placing it there would move code down for no gain. Display HDR state, white level and change event live in `Engine.Platform`, read either way: (a) from SDL3 (vendored 3.2.22) window properties and `SDL_EVENT_WINDOW_HDR_STATE_CHANGED`: a few calls, no new code path, portable; relies on SDL's Windows implementation. (b) From Win32 `QueryDisplayConfig` on `WM_SIZE`, `WM_MOVE` and `WM_DISPLAYCHANGE` plus a poll: more code, Windows only, bypasses the window layer; full control over the query. **Default (a).**
   Part 2, **location of `selectOutput` and `OutputKind`** (section 7.1). Section 3 listed "the output transform selection" in the post code, while part 1 puts the surface formats in `Engine.Graphics/Surface`, and the swapchain there consumes the choice (colour space at `VkSurfaceSwapchain.cpp:70`, M), below `Render.Passes`. Measured against the standing owner rule "a mechanism lives in the domain that owns the concern": (i) `Engine.Graphics`, beside the surface: the selection sits with the format list it reads and the swapchain that applies it; the post code imports `OutputKind` from below to pick its encode branch. Costs: the enum and one pure function in `Engine.Graphics`; its device-free test needs a test bundle there (whether one exists: **not checked**) instead of the `Render.Passes` test bundle. (ii) `Render.Passes/Post/`, beside the encodes: the selection sits with the shader branches that depend on the kind; the swapchain below cannot import it, so the chosen format and colour space must be handed down by a caller (render target or boot) as Vulkan values. Costs: a hand-down path and two places that must agree on the pairs; the selection is away from the format list. **No default.** Step 8 stops until part 2 is ruled.
10. **Where post and display settings live.** (a) Stage enables and the operator in renderer settings (hash); post parameters (exposure compensation, bloom strength, LUT) per view in the scene view frame inputs; paper white from the OS with a user override as a new `Engine.Config` key. (b) Everything in one engine graphics settings object: simpler to find, but every slider change recompiles. **Default (a).**
11. **Motion vector producer.** No geometry prepass exists (section 2.5). In both options the render scene keeps a previous model matrix per instance. (a) `ForwardMaterialBlock` writes `sceneVelocity` as a second colour attachment: no new pass, the Q15.4 shortcut stays; costs one `R16G16` write per shaded fragment including overdraw. (b) A new depth and velocity pre-draw replaces the clear-only depth pass: retires the Q15.4 shortcut ahead of the visibility buffer; costs a second geometry pass (vertex work doubles) and a new pass to maintain, and saves forward overdraw through early depth. Ruling Q15.4 (2026-11-24, quoted in section 8.2) keeps forward only "for transparency and exotic BRDFs": the opaque velocity writer of either option is replaced when the visibility buffer lands, (a) throwing away one attachment and a shader output, (b) a whole pass. **Default (a).**
12. **Ghosting test scope.** (a) v1 tests a moving opaque mesh; the skinned and transparent cases are added when skinning reaches v2 and W22.2 lands. (b) Hold W23.2 until both exist. **Default (a).**
13. **Image goldens.** Harness rule, GPU test harness design section 3, "Rules and anti-goals (owner)": "**No repo assets, except shared shader functions**: a test's own wrapper shader is `constexpr` text in the test. It may `#include` the engine's shared function libraries (`shared/*.asl`, for example `shared/pbr.asl`), so the test checks the real function being tuned, not a copy (owner, 2026-11-14). Whole effects are never included, and neither are binary or generated assets." (b) Mirrors only, no files: keeps the rule; "golden images" and "golden video" are met as mirror contracts. (a) A requested exception the owner would have to grant: reference-scene and TAA frame-sequence goldens as raw files (`R16G16B16A16` with a small text header, no new dependency); costs files in the repo, a regeneration tool and an approval per change. First production and approval, either option: a golden generated by the code under test only confirms itself. So it is produced only after every stage's mirror test passes, shown to the owner in an owner run beside the mirror-composed image, and the approval is recorded in the PR; each later change needs the same approval. A golden guards against regressions; correctness comes from the mirrors. **Default (b).**
14. **History on resize.** (a) Reset (section 4.4): uses `PassContext::valid`, no new code path; one frame without accumulation. (b) Resample old history to the new size: smoother, needs a resample pass and the old resource alive. **Default (a).**
15. **First HDR window.** (a) A scene-shape renderer that presents directly (game-style window): uses the existing `EndBlock` present path; needs a presenting spec and a boot path. (b) The editor window: needs an FP16 viewport texture and a linear-light UI pass. **Default (a)**; the editor stays SDR in v1. Under (a) the window opens without taking focus; its boot path is its own issue (draft `issue-draft-game-window-boot.md`), a gate on step 9.
16. **FSR form (W23.3).** **Answered (rev 2, R6)**: seam only, FSR not wanted now; the form question is deferred until the owner reopens it. Rev-1 text kept for traceability: (a) Vendor FSR 3.1.6 (SDK 2.4.0, MIT) with its Vulkan backend: least work, but its shaders are not ASL and it records past `RenderCommandBuffer`. (b) Port the upscaler shaders to ASL and record through `RenderCommandBuffer`: keeps the rules, large port, tracks upstream by hand. Hard pre-gate before this call is put: the source size of the upscaler component and Vulkan backend, the `Kits` licence and whether binaries ship are verified (section 21); the dependency rule needs the size. **Default for W23.2: seam only, no FSR code and no vendoring. The form is decided at W23.3** (superseded by R6: deferred).
17. **Cost record resolution.** (a) 1920x1080 and 3840x2160. (b) One resolution only, the owner's display. **Default (a).**
18. **Colour input source per stage.** The colour input rule (section 4.3) needs each block to know which colour stages are enabled. (a) A new `BlockBuilder` query, for example "is feature X provided": an API change to the v2 graph, one function and its tests; the block decides alone. (b) The spec passes the enabled-stage set to each post block's constructor, from the same settings hashed into the key: no graph API change; spec and settings must agree, checked by the subset test in step 1. **Default (b).**
19. **TAA depth history.** `sceneDepth` is transient. (a) Temporal writes `taaDepthHistory` (`R32Sfloat` linear depth, `eHistory`) and uses a depth mismatch for disocclusion: one full-resolution 4-byte write per frame and one image. (b) Drop the depth criterion; disocclusion only from off-screen velocity and the neighbourhood clamp: no cost, more ghosting where objects uncover background. **Default (a).**
20. **UI layer in a presenting scene shape.** The UI is a separate renderer (`EditorShape.cpp:14`, V). (a) The scene shape imports a UI layer drawn by the UI renderer: needs a cross-renderer import and frame ordering, built in W23.2. (b) `UiComposite` stays a seam in v1 and is built with the HDR window (step 9, call 15): no cross-renderer work now; a game window has no UI over the scene until then. **Default (b).**
21. **Bloom threshold default and artistic PSF parameters** (restated rev 2 for the PSF bloom, rev 2.1 for the two PSF sources of ruling C10, section 5.2). (a) No threshold: the unit-energy PSF with scatter fraction `w`; linear, golden-friendly, every bright source scatters as a real lens does. (b) An optional soft threshold as an art control on top: non-physical, non-linear, breaks the realtime-vs-FFT regression test, so it would need its own case. The bounded direct-convolution streak alternative (section 5.2) falls under (b). **Default (a)**, in both sources. Rev 2.1: artistic control comes from the artistic PSF source (C10), not from a threshold. Its parameter list (proposal: diffraction core width, scatter tail weight and falloff, streak count, angle and length, and the scatter fraction `w` as the strength; a tint would break unit energy per channel and is not proposed) is part of this call; each artistic parameter overrides the matching physical term and keeps the PSF unit-energy.
22. **Stage enables at first run.** (a) TAA, bloom (once W12.2 has landed, section 5.2) and exposure adaptation on: the intended look; costs their GPU time from the first frame and makes TAA artefacts visible at once. (b) All three off, tone map and output only: cheapest, a raw look; each must be switched on to be seen. **Default (a).**
23. **HDR output default.** (a) On: an HDR display gets scRGB or HDR10 at first start; a wrong paper white or driver pair shows at once. (b) Off until the user enables it: SDR everywhere until opted in; HDR paths see less use. **Default (b)** until the owner HDR run (section 13) passes, then (a).
24. **Asset preview view kind.** Q23.1 names "asset verification" and "the asset preview" in separate sentences. (a) The asset preview is the asset-verification view: opens on PBR Neutral, switch to AgX; one view kind less. (b) The asset preview is its own view kind and opens on AgX like the game; verification is a separate mode: one more view kind and setting. **Default (a).**
25. **Post bundle placement** (section 3). (a) A new bundle `Engine.Graphics.Post` below `Render.Passes`, as the work page's code design (plan input) names: a bundle, a test bundle and an ARCHITECTURE.md line 42 update. `declareSceneTargets` (`Shape/SceneInputs.cpp:12-42`, V) is out of reach from below, so either it moves into Post and Depth, Sky and Forward import their own targets from Post, against the standing owner rule "a mechanism lives in the domain that owns the concern" (W23.1 brief, 2026-12-03), since ARCHITECTURE.md line 42 puts scene shapes and their blocks in `Render.Passes`; or Post repeats the three descriptions, two copies that must agree. (b) The post blocks under `Engine.Graphics.Render.Passes/Post/`: no new bundle, no move, no layering change, one source of the descriptions; `Render.Passes` grows, and a test bundle is still new. **Default (b).**
26. **Paper-white default.** (a) Read from the OS (SDL `SDL_PROP_WINDOW_SDR_WHITE_LEVEL_FLOAT`) with a user override: matches the desktop, follows display changes; depends on the OS value being right. (b) A fixed engine default (203 nits is an example, not a default) with a user setting: predictable across machines; ignores the user's Windows setting. **Default (a).**
27. **Shader isolation.** Facts: in the v2 worktree `assets` is a junction to the main checkout's `assets`, and `.gitignore:46` ignores `[Aa]ssets/`, so shader edits are neither isolated per worktree nor committed on a task branch. Editing `brdf/brdf.fs.asl:24-25` and `skybox/sky.fs.asl:13-14` changes at once what the main checkout's render graph v2 run uses, and its `SceneShapeTest` (mirror at `SceneShapeTest.cpp:89-92`) still expects the inline tone map. The untracked `EditorSceneTest.cpp` there may depend on the brdf output: **not checked**. (a) A real `assets/shader` copy per worktree, the shader diff kept as a tracked patch on the task branch: isolation now; costs a copy per worktree, a hand-applied patch at merge and drift between copies. (b) Track a shader directory in git: shader and C++ land in one commit; costs a repo-wide change inside the open asset location and distribution question (GPU test harness design section 3) and touches every checkout. (c) Only new files under `post/` until one owner-coordinated step applies all edits to existing shaders (`brdf`, `sky`, `shared/tonemap.asl`, step 6's forward shaders) at merge: no infrastructure; costs a non-atomic switch-over the owner times by hand, and the chain stays out of the viewport spec until then. Hard stop: no task edits an existing shader before this call is ruled. Open points that belong to this call and no option states: (1) where step 2's operators go: section 16 row 2 puts them into the existing `shared/tonemap.asl`, which is an edit to an existing shader, so under (c) it waits for the coordinated step, and whether step 2 meanwhile places them elsewhere (for example a new file under `post/`) or waits is not stated; (2) how the new `post/*.asl` files are versioned: they lie under the same ignored `assets/` (`.gitignore:46`), so under (c) no commit carries them either, and (a) and (b) cover them only if the per-worktree copy or the tracked directory includes `post/`. **No default. Recommendation: (c).**
28. **`EndBlock` in the chained scene spec.** (a) `EndBlock` leaves `makeSceneViewRendererSpec` when the chain is on; OutputTransform imports `target` and provides `present`: one spec change, `EndBlock` unchanged for chainless shapes. (b) `EndBlock` stays and blits from an intermediate OutputTransform writes in the target format: one more full-resolution copy and image per frame. (c) `EndBlock` absorbs the output transform: one block, but a post concern and its shader move into the present block. **Default (a).**
29. **Legacy `PostProcessPass`** — **retired (rev 2)**: the pass and the legacy renderer are deleted (PR #369, F); nothing is left to decide. Rev-1 text: (`PostProcessPass.cpp:337-340`, Uncharted2, exposure 4.5). (a) Untouched in W23.2 and deleted with the legacy renderer: no cost now; the legacy path keeps another look. (b) Port it to the new operators: one look; costs legacy shader and C++ edits. **Default (a)**, recorded as an owner deferral.
30. **Tuning values.** The EV100-to-multiplier formula, histogram EV range, percentile window, adaptation speeds, delta-time source (where the engine frame delta is read: not checked), bloom (rev 2: scatter fraction `w`, number of fitted terms, pyramid depth, streak count and resolution, the realtime-vs-FFT fit tolerance with research's "under 5 % over four decades" only an example, FFT padding size; rev 2.1: lens scatter-tail parameters of the physical source, default values of the artistic source (call 21), the FFT radices and CPU-reference tolerances), TAA current weight and phase count at n = 1, warm-up and recorded frame counts, test tolerances. (a) Each "to be measured" in its step, method in the step, numbers in the PR for owner review: no research now; values move in review. (b) Each fixed now from a traced published source, measurement only confirms: research before acceptance; sources may assume other units. A value with neither is a stop point in its step. **Default (a).**
31. **Previous model matrix** (facts in section 8.2). (a) A second `SparseInstancePooled<math::mat4>` for previous matrices, written for every instance that moved this frame or last: legacy untouched; costs a buffer, a copy per moving instance and a second dirty state that runs one frame past the stop. (b) Pool element becomes current plus previous: one buffer; changes the stride every user binds. Rev 2: the legacy passes are gone, so the rev-1 objection "against legacy not touched" no longer applies; users at F are `SceneView.cpp:224` and `StaticGeometryModel.cpp` (section 8.2). (c) v2 only: the scene view source keeps last frame's matrices on the CPU and uploads them beside `sceneInstances` (`importSceneInstances` starts at `SceneInputs.cpp:45`, `sizeof(math::mat4)` at `:48`, V): no `Scene.Model` change; costs a CPU copy and upload per instance per frame. **No default. Recommendation: (a).**
32. **Reference scene and timestamps.** (a) A synthetic scene built in code in `Engine.Graphics.Gpu.Test` (no repo assets), fixed camera and time; timestamps through a small helper beside `GraphBenchTest.cpp`, named as the seam W26.4 replaces: no assets, no wait; not the shipped content, and W26.4 may rewrite the helper. (b) An asset-based scene with W26.4 timing: representative; waits for W26.4 and needs a harness exception (call 13). **Default (a).**
33. **Asset-preview switch in W23.2.** Q23.1: "The asset preview can switch between the two." No v2 asset-preview renderer is registered (`Editor.Boot/Boot/RenderInit.cpp:33-34`, V). (a) Build it: an asset-preview spec on v2 plus an editor control, work outside the chain. (b) Defer out of W23.2: the operator is a per-view setting already, so the switch is a settings change once an asset preview reaches v2. **Default (b).**
34. **Manual exposure and compensation in W23.2.** (a) Build: two per-view parameters, one branch, one test. (b) Defer out of W23.2: auto exposure only. **Default (a).** Rev 2: under (a) the values come from the `PhysicalCamera` (EV100 from N, t, S; EC), section 5.3 and call 43.
35. **Camera-cut source for `historyReset`.** (a) An explicit call on the scene view (new API): exact, as FSR asks; costs the API and its callers. (b) A view-matrix change threshold: no API; misses and false resets, threshold to measure. (c) Defer out of W23.2: the flag exists, only resize and first frame reset; a cut ghosts for a few frames. **Default (c).**
36. **Blending modes.** #103 lists "blending modes" in the chain without saying what blends. (a) Define and build them in W23.2: needs the owner's meaning, then a design. (b) Leave them out of W23.2 (section 20): no cost now; the issue line stays open. **Default (b).**
37. **Exposure timing.** (a) Last frame's exposure everywhere (section 4.1): no cycle, FSR's input as is; one frame of lag. (b) This frame's value in ToneMap, which runs after ExposureMeasure: no lag there; Temporal still uses last frame's (Bloom uses none, section 5.2), so two values per frame. **Default (a).**
38. **Frame-input contract.** `jitter`, `previousViewProjection` and `historyReset` (section 8.1). (a) Added to the frame inputs filled in `SceneViewSource::fill` (`SceneView.cpp:78-90`, F): one struct, every block sees them. (b) A separate post input struct: the shared struct stays; a second fill path to keep in step. **Default (a).**
39. **Chain order.** Issue: "exposure (histogram), bloom, depth of field, motion blur, TAA or upscaler, tone map". (a) Temporal first (section 4.1): later stages run once on a stable image at output resolution; DoF and motion blur need the resolution rule. (b) Issue order: no resolution rule; exposure and bloom run on jittered render-resolution colour, and the upscaler gets a bloomed, flickering input. **Default (a).** Rev 2: R5 fixes the order and forbids user re-ordering; whether R5 confirms (a) as the physically correct order is for the owner to state. Insertion: section 4.5.
40. **Working colour space** (section 4.6, R1). **Resolved 2026-12-05 by ruling RW**: a per-project setting, linear Rec.709 or linear Rec.2020 (D65), **default Rec.2020**; not a runtime switch. Realisation (section 4.6): shader specialisation constant in the settings hash, input and output 3x3 matrices and a luminance row per space, per-space LUT bake, textures and authored colours converted at load or sample, so a switch needs no reimport and costs one shader recompile (pipeline cache hit after). ACEScg (AP1) is not a setting value; it stays an interchange and export transform only. Rev-2 options kept for traceability: (a) Rec.709 and (b) Rec.2020 are now the two setting values; (c) ACEScg as working space is not taken.
41. **Out-of-gamut handling before the operator** (section 4.6). (a) Matrix to the operator's input space, then `max(0)`: cheapest; hue of out-of-gamut lights shifts. (b) RGC-style compression into the operator's input gamut (ACES 1.3 RGC form, per-channel, invertible): hue-preserving, a few ALU per pixel; the RGC reference repo licence is unclear (section 23), so derive from the spec. (c) A per-display 3D LUT that bakes gamut map, operator and grade (Blender and ACES 2.0 precedent): best path to white, one LUT per output kind and per working-space setting (call 40), ties to calls 1 (c) and 5. **No default. Recommendation: (b) in v1, (c) when an HDR operator (call 8) arrives.** Under the Rec.709 setting of call 40 every option acts on already-clamped data.
42. **Physical light units contract** (section 5.3, R2). (a) Photometric units for all lights (lumen, lux), sky and emissive in nits, enforced at authoring: EV100 means what it says; touches lights, sky, emissive materials and their editors outside this chain. (b) One declared "scene unit to nit" scale, lights stay relative: no authoring change now; physical camera exposure is only relative. **Default (a)**; the scene-look work must agree (cross-topic).
43. **Physical camera scope.** (a) `PhysicalCamera` set, derived EV100 and exposure, and the light-unit contract in W23.2 (step 5); DoF and motion blur consume it in W23.3; the cinematic accumulation driver as a later chunk. (b) Struct deferred to W23.3; W23.2 keeps the two exposure parameters of call 34. **Default (a).** Where the struct lives (scene view frame inputs or a camera component) follows call 10 (a).
44. **Bloom FFT backend** (W23.3). **Resolved 2026-12-05 by ruling C9**: own FFT in ASL compute, Stockham radix formulation, recorded through `RenderCommandBuffer`; needs W12.2 (call 46). Tested against a CPU reference DFT (section 13). Rejected: VkFFT (MIT), because it compiles GLSL kernels at runtime through glslang and records into a raw command buffer, against the house rules (conflict 9, resolved), also not as a benchmark baseline in the engine.
45. **Patent search before adoption.** All screens in section 23 are web screens, not legal clearance. (a) A claim-level search (Google Patents by assignee: Activision, Epic, NVIDIA, EA; "depth of field", "motion blur", "tile max", FFT bloom) before W23.3 adopts a DoF, motion blur or FFT bloom method, and before any eye-model glare (US 8,746,885). (b) Web screen only, implement from papers, copy no code. **No default.**
46. **Pull W12.2 (ASL compute pipelines) forward** (new rev 2.1, proposal from the round-2 brief). W12.2 is blocked and gates the histogram exposure (call 6 (a)), both bloom realisations (section 5.2) and the own FFT (call 44). (a) Pull W12.2 forward as a prerequisite of step 5, worked in parallel with steps 0 to 4: exposure ships as a histogram and bloom ships in W23.2; costs W12.2's own work and unblocking, not analysed here. (b) Keep W12.2 where it is: step 5 ships a mean exposure (call 6 (b)) and no bloom (section 5.2 rule) until it lands; the FFT waits with W23.3. **No default. Proposal: (a).**

## 20. Left for later

- DLSS, XeSS, lens effects, film grain, screen-space effects beyond the chain (#103).
- HDR highlight headroom in the operators (owner call 8, option b).
- `VK_EXT_hdr_metadata` and mastering metadata.
- Wide-gamut grading and Display P3 outputs.
- Frame generation.
- Post toggles as switches once `SwitchState` is selected per frame.
- Skinned and transparent motion vectors (seams in section 8.3).
- Blending modes from #103's chain list, unless owner call 36 keeps them.
- Rev 2: upscalers and FSR (R6, seam only); the cinematic accumulation driver, `lensOffset`/`shutterTime` inputs, accumulate pass and EXR writer (section 1.1); rolling shutter; spectral or hero-wavelength rendering for the cinematic path (Meng 2015, Mallett and Yuksel 2019, Tódová 2022); eye glare with dynamic pupil (Ritschel 2009, patent note); lens-flare ghosts (Hullin 2011); a real insertion-slot type (section 4.5); laser-like lights beyond Rec.2020 (a pre-clip step, untested).
- Rev 2.1: more working-space values than Rec.709 and Rec.2020 (UE also offers P3 and custom primaries; not asked); an HDR form of the clean-room AgX (call 8 (b)).

## 21. Not verified

Rev 2 additions: AP1 against spectral (never measured; only Langlands' practitioner test, diffuse, one scene); Meng and Ward primaries-vs-primaries numbers (PDFs not read); per-pixel cost of ACES 2.0 and of a per-fetch 3x3 (not measured); Unity HDRP lighting space (grading in ACES spaces VERIFIED, survey) and Frostbite working space; the Blender `ocio-license.txt`; the RGC repo LICENSE text; every FFT and bloom ms figure in section 5.2 (estimates or snippets); DoF and motion blur costs at 4K, Jimenez 2014 and Abadie 2018 slides (not fetched); the Abadie 1.59 ms figure; McGuire 2012 full paper; Unity HDRP physical camera docs (404); the veiling-tail terms of Spencer 1995 and Ritschel 2009; the claims of US 8,746,885; whether W12.2 (ASL compute) has landed at F (round-2 brief: blocked) and what blocks it (call 46); whether the clean-room AgX targets are reachable with own constants (call 3); UE's version for Working Color Space and whether a switch restarts or recompiles there (survey UNVERIFIED); `R11G11B10` sign behaviour (standard fact, not re-fetched). From rev 1, still open (rev 2.1: the AgX curve-fit error item is dropped, no fit to third-party data, ruling C8): the ACES-fit licence; the FSR `Kits` licence, source size, shipped binaries and FSR 4 on Vulkan; which HDR pairs Windows Vulkan drivers list; whether HDR toggles raise `WM_DISPLAYCHANGE` or `SDL_EVENT_WINDOW_HDR_STATE_CHANGED` on Windows; `vkSetHdrMetadataEXT` behaviour; the Karis TAA reference (not re-read); whether a resize keeps the target key (exposure history, section 4.4); the `EditorSceneTest.cpp` impact; the RelWithDebInfo dist path; the 32^3 LUT size; whether the texture importer keeps a strip LUT linear. Confirmed since the draft: `PassContext::valid` is false for a fresh `eHistory` entry after resize (section 4.4); the AgX inset matrix, log range and curve source (section 6.1; prior art only since rev 2.1). Confirmed in rev 2: the legacy `PostProcessPass` is deleted and `staticInstancePool` has no legacy user (F); PBR Neutral's licence (Apache-2.0, CC-BY-4.0); Blender's AgX variant from the EaryChow README. Dropped: the Jimenez bloom reference (rev-1 bloom replaced).

## 22. Open design gaps

Not owner calls: points this design leaves without an answer. Each stops the step named.

1. **Swapchain recreate mechanism** (finding 4, section 9.3). The design gives no mechanism for the recreate step; it points to the issue draft `.superpowers/sdd/2026-12-03-post-chain/issue-draft-swapchain-recreate.md` in the engine checkout, not filed. Stops step 0's implementation until the issue and its "Done when" exist, and through step 0 the kind-change recreate of step 8.
2. ~~Home of the AgX reference values in the test bundle~~ **Closed (rev 2.1, ruling C8)**: no third-party reference values are used; the clean-room AgX is validated against its own targets, computed by the CPU mirror in code (section 13), which the harness rule allows.
3. **Declared colour space of authored colours** (section 4.6). Under the working-space setting (call 40, resolved; a switch must need no reimport), every texture, light colour, material constant, sky, fog and emissive value needs a declared source space and a conversion point (load or sample, never a re-serialization). Where the project setting itself is stored (project config or renderer settings) is also open. No asset or component field carries one today (not checked in code). Stops step 3's lighting-shader conversion.
4. **Bloom veiling-tail model** (section 5.2). The PSF builder needs a scatter tail form and parameters; Spencer 1995 and Ritschel 2009 were not read. Stops step 5's PSF builder beyond the pure diffraction PSF.
5. **Cinematic graph hooks** (section 1.1). The `lensOffset` and `shutterTime` frame inputs, the sheared projection, the accumulate pass and the EXR writer are named, not designed. Stops the cinematic chunk only; W23.2 must not break the conditions listed in section 1.1.

## 23. Licence and patent screen (rev 2, updated rev 2.1)

Web screen, not legal clearance (call 45). Sources: research-gamut section 4, research-bloom section 5, research-camera section 5, research-workspace-survey.md.

| Item | Finding | Status |
|---|---|---|
| ACES 2.0 code (`ampas/aces-dev`, ASWF) | Apache-2.0 since commit 2025-09-26 (V); Apache section 3 patent grant (standard text, U) | usable, subject to review; use a revision at or after the 2025-09-26 commit (the 2.0 release of 2025-04-04 predates it); rev 2.1: also the AgX fallback (C8) |
| ACES 1.x / pre-2025-09-26 releases | legacy AMPAS-type licence, no patent grant (U, secondary) | avoid |
| ACES 1.3 RGC repo | GitHub "Other", LICENSE not read | unclear: derive from the spec |
| "ACES" name and logos | Academy trademark (secondary) | check before labelling output "ACES" |
| OpenColorIO, OpenColorIO-Config-ACES | BSD-3-Clause (V) | usable |
| Khronos PBR Neutral | Apache-2.0 and CC-BY-4.0 (V); no per-file header in `pbrNeutral.glsl` | usable with attribution; rev 2.1: also the AgX fallback (C8) |
| AgX, Heliogrim clean-room (rev 2.1, ruling C8) | own implementation of the published method; own matrices, range and curve; no third-party constants, curve or LUT data | own work; patent-wise unverified (no search) |
| AgX (`sobotka/AgX`, `EaryChow/AgX`) | no licence in either repo (V) | not used: prior art only (C8; conflict 8 resolved) |
| AgX in Godot 4.4 (PR #87260) | PR merged and in 4.4 (survey, VERIFIED); PR text credits begla/iolite "minimal AgX implementation" under MIT (survey notes; PR read in part); close to Sobotka's (maintainer) | not used: prior art only (C8) |
| Blender colour-management config | SPDX NOASSERTION; `ocio-license.txt` not found | unclear: copy no `.cube` or inset data |
| VkFFT | MIT (V); runtime glslang and GLSL kernels in a raw command buffer | **rejected** (ruling C9; conflict 9 resolved): own ASL FFT instead, also for the CPU PSF builder |
| Own ASL Stockham FFT (C9), Fraunhofer PSF, sum-of-Gaussians fit | textbook mathematics; no patent search | usable, patent-wise unverified |
| Streak kernels (directional Kawase/Gaussian blur) | generic filtering; no patent search done | unverified |
| Third-party kernel packs (UE marketplace, ReShade shaders) | licences restrict use | do not adopt; generate our own PSF |
| Unreal Convolution Bloom, UE DoF shaders | Unreal EULA | do not read or copy code |
| US 8,746,885 (cataract detection) | claims build on the Ritschel eye model (S, claims not read) | unclear: read claims before eye-model glare |
| Hullin et al. lens flare | family ceased, abandoned or withdrawn (V, Google Patents listing) | low risk; not adopted |
| DoF (Jimenez 2014, Abadie 2018) | no Activision or Epic patent found in a shallow search; US 11449968 unrelated in scope, not read | unclear: call 45 |
| Motion blur (McGuire 2012) | shallow search found none; GameWorks sample licence not read | unclear: implement from the paper, call 45 |
| Accumulation (Cook 1984, Haeberli-Akeley 1990) | decades old (U, not searched) | low risk |
| EV100 and exposure formulas | photographic standards, published equations (U) | low risk |
| Hellwig 2022 CAM, ICtCp, JzAzBz, PQ | no patent statement found | U: flag if used |
