# Research: Vector UI Rendering and Uikit

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/vector-ui-uikit.md) and [work packages](../work/vector-ui-uikit.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W42.1 (canvas design), W42.3 (text service), W42.4 (tiled compute backend and comparison), W43.1 (uikit design), W43.4 (semantic tree and UI Automation), and the open questions Q42.1 (text vendors, ruled), Q42.2 (primitive scope, ruled), Q43.1 (semantic tree first, ruled). Open decisions from the topic page: Slug licence status, compute path shipped or research, ICU size.

Skipped, because closed or covered: W43.0 widget review (done, [uikit-exploration](../../architecture/uikit-exploration.md)), W43.5 to W43.12 (shell, routing, authoring core, merged or accepted designs; the reflow runtime core is merged). The existing [editor-quality report](../sources/research-editor-quality.md) (sections 1 and 2) is reused: its Slug/Vello/MSDF/AccessKit entries were `[V-full]` or `[S]`; this page re-opens only those that back a verdict (Slug patent and shaders, Vello status, AccessKit, msdf-atlas-gen).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Baseline shape renderer | SDF instanced quads for boxes, rounded boxes, circles, lines (analytic coverage in the fragment shader) | Slug-style analytic path coverage for paths and text | Tiled compute backend (Vello/piet-gpu lineage) | Loop-Blinn-only path fill (no robust overlap/stroke story); Pathfinder (inactive) |
| Glyph rendering | MSDF/MTSDF atlas (msdf-atlas-gen, MIT) for large, animated and in-world text | Slug algorithm (patent dedicated, MIT reference shaders) as outline-direct path for scalable text | Hinted bitmap atlas for 9 to 12 px editor text (measure first) | Slug Library (proprietary, paid); plain single-channel SDF |
| Text shaping and layout | HarfBuzz (Old MIT) behind one text service | ICU trimmed to break/bidi data (Unicode-3.0) vs lighter UAX libs | Hand-rolled UAX #14/#9 | Platform-only shapers (DirectWrite) as the sole path (Linux later) |
| UI architecture | Retained tree with scoped invalidation and phase-split state reads (Flutter/Compose model) | Immediate-mode authoring layer for editor-internal debug tools only | Clay-style single-pass declare/layout API as a front end | Pure immediate mode for the main editor and in-game UI (no bidi, shaping, accessibility) |
| Layout algorithm | Constraints-down sizes-up single pass (Flutter/Compose) already in Reflow | Taffy/Yoga/Clay as reference or test oracle for flex/grid semantics | Vendoring Yoga (MIT, C++20) if flex/grid conformance becomes a cost | Taffy as a dependency (Rust; C bindings WIP) |
| Accessibility | Semantic tree as single source (ruled) | Hand-written UIA server-side provider (fragment root on HWND) | AccessKit via accesskit-c once a Rust toolchain is acceptable | Raw-HWND proxy only |
| Damage and partial redraw | Per-layer/retained-region invalidation at widget level; present-regions as a cheap hint | Scissored redraw of dirty rects | Full dirty-rect compositing | Whole-frame repaint as the only mode (fine for in-game, wasteful for editor) |

## 1. GPU vector rendering and the backend choice (Serves: W42.1, W42.4)

- Two renderer families exist in the evidence. Hardware-raster plus analytic coverage in the fragment shader (instanced quads, SDF shapes, Slug glyphs) is portable and cheap per primitive. Compute-tiling renderers (piet-gpu, now Vello compute) do flatten, bin, coarse-raster and fine-raster entirely on GPU and scale with element count rather than overdraw.
- Levien's piet-gpu write-up measured the sort-middle design on a GTX 1060 and an Intel HD 630 (2048x1536, 2020): paper-1 (dense vector text) rendered in 7.6 ms on the HD 630, which is about 5x slower than the 1060; coarse rasterisation dominated cost; gains on Intel were much smaller than on NVIDIA. Numbers are 2020 hardware and Rust code; not transferable to RDNA3/Ada, but the structure is. He lists limits: paths only, needs compute, high memory on complex scenes, stroke styles still on CPU.
- Vello's current state (README read): the original compute renderer is demoted to `research/` and described as experimental; `vello_cpu` is "most mature"; `vello_gpu` is a hybrid "sparse strips" renderer (CPU path preprocessing, GPU raster/composite) intended as the future primary GPU renderer. Licence Apache-2.0 or MIT, Rust 1.89+. So the lineage the topic page wants to mimic has itself moved away from all-compute; that is relevant evidence for W42.4's "ship or keep as research".
- Pathfinder 3: README still says "under heavy development"; D3D11 compute mode vs D3D9-class hardware-raster mode; analytic trapezoid coverage; Apache-2.0/MIT. Treat as design reference only.
- Slug (Lengyel): glyph quad, pixel shader evaluates winding coverage from quadratic Bezier outlines in two textures (curves, bands); no atlas of rasterised glyphs. 2026 update: patent US 10,373,352 permanently dedicated to the public domain (2026-03-17); reference HLSL vertex and pixel shaders in the EricLengyel/Slug repo under Apache-2.0 or MIT with a mandatory credit clause when distributed. Newer shaders add dynamic dilation (half-pixel expansion in the vertex shader), halve band data (two 16-bit components), drop supersampling. The Slug **Library** remains proprietary ($1,500 single engineer). Hinting is ignored. This closes the topic page's open "Slug licence status": the algorithm is implementable and the reference shaders are vendorable with attribution; the library is not.
- Loop-Blinn (SIGGRAPH 2005): classic for quadratic/cubic fill through per-triangle implicit tests; still the ancestor of cheap GPU curve rendering but needs triangulation and has no clean answer for overlaps, strokes, or tiny features; Slug is its modern successor for glyphs. Evidence `listed` only.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [1] Lengyel, Slug blog | 2026, author blog (own shipped work) | full | Should (as the licence evidence) | Patent dedicated, MIT/Apache reference shaders, shipped in the commercial library |
| [2] EricLengyel/Slug repo | 2026, GitHub | full | Can | Free to implement; credit clause; HLSL needs porting to GLSL/SPIR-V |
| [3] sluglibrary.com | vendor page | full | Ignore | Proprietary, paid; owner rule excludes it |
| [4] Lengyel, GPU-Centered Font Rendering Directly from Glyph Outlines | 2017, JCGT 6(2) | listed (landing page returned empty) | Can | Primary algorithm reference; body not read here |
| [5] Levien, Fast 2D rendering on GPU | 2020, author blog (own work) | full | Revisit | Best description of the compute pipeline; 2020 GPUs; compute-only |
| [6] Levien, Sort-middle architecture | 2020, author blog | full | Revisit | Pipeline detail (bin, coarse, fine); shows coarse stage dominates |
| [7] linebender/vello | 2022 to 2026, GitHub | full | Revisit | Compute path demoted to research; hybrid sparse strips is where the project invests |
| [8] servo/pathfinder | GitHub | full | Ignore | Still marked incomplete; superseded by Vello ideas |
| [9] Loop, Blinn, Resolution Independent Curve Rendering | 2005, SIGGRAPH | listed | Ignore | Old; no robust overlap, stroke, or small-feature story |

## 2. Glyphs: MSDF, outline-direct, bitmap (Serves: W42.3)

- msdf-atlas-gen (MIT, library or CLI): six atlas types; MSDF preserves sharp corners but not soft effects (glow, rounded outline, soft shadow); MTSDF adds a true SDF in alpha at the cost of a fourth channel. Colour channels must be treated as linear. Variable fonts supported via `-varfont`. A `DynamicAtlas` class adds glyphs at runtime; the README warns `ImmediateAtlasGenerator` may spawn threads per call and recommends a custom generator. This fits the topic page's MSDF and glow/shadow primitives (MTSDF) and runtime user fonts.
- Slug costs more ALU per pixel but no atlas and no per-size memory; it ignores hinting, so 9 to 12 px body text will look softer than a hinted bitmap. No measurement against MSDF exists in the sources read; that is the spike the topic already names ("frame cost of MSDF vs bitmap at editor sizes").
- Chlumsky's thesis (MSDF origin, MIT code) already summarised in the editor-quality report; unchanged.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [10] Chlumsky, msdf-atlas-gen | GitHub, MIT | full | Should | Ready atlas builder, MTSDF, dynamic atlas, variable fonts |
| [11] Chlumsky, Shape Decomposition for Multi-channel Distance Fields | 2015, CTU thesis | listed (via editor-quality report) | Should | Algorithm basis of [10]; overlap artefacts need contour preprocessing |
| [1],[2] Slug | see above | full | Can | Alternative for outline-direct big and in-world text |

## 3. Text shaping, bidi, line breaking (Serves: W42.3, Q42.1 ruled)

- HarfBuzz manual (v15.2.0 docs): shaping for OpenType, Graphite, AAT; colour and variable fonts; FreeType, DirectWrite, ICU integration; single-file build `harfbuzz-world.cc`; it also now ships glyph drawing and GPU rasterisation helpers. Licence "Old MIT" (COPYING read) with per-subdirectory exceptions and Unicode data under COPYING.unicode.
- ICU: licence is Unicode License V3 (permissive; some bundled dictionaries are BSD-style with additional notices; autotools helpers under GPL with Autoconf exception, ICU4C build files only, not shipped). Size evidence is ICU 64 era: full data 27 MiB uncompressed (11 MiB gz); break-iteration dictionaries about 2.8 MiB and rules 522 KiB; collation 2.8 MiB; the data build tool supports locale, file and resource filters (include only Burmese dictionary, drop CJK rules). For a break/bidi-only build the topic's "ICU with trimmed data" is consistent with the vendor docs; the post-ICU-64 sizes were not measured here.
- FreeType licence (FTL or GPLv2) and UAX libraries (SheenBidi, libunibreak) were not re-fetched; see the editor-quality report entries (`[U]`).
- The owner ruling Q42.1 already accepts HarfBuzz, FreeType and ICU; this page only adds licence and size facts for the W42.1 record.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [12] HarfBuzz manual and COPYING | 2026, project docs | full | Should | Old MIT, standard shaper, single-file build option |
| [13] ICU data build tool guide | project docs (ICU 64 numbers) | full | Can | Trimming works; re-measure size on current ICU |
| [14] ICU LICENSE | GitHub | full | Can | Unicode-3.0 permissive; bundled dictionary notices to carry |
| [15] FreeType docs | project | listed | Should | Needed for outlines; FTL attribution clause to record |

## 4. Retained vs immediate mode, layout algorithms (Serves: W43.1, W43.2)

- Flutter's architecture page (Flutter 3.50): immutable widget configuration, persistent element tree, RenderObject tree for layout and paint; rebuild touches only changed subtrees; layout is one depth-first constraints-down sizes-up walk, O(n). The page says nothing about repaint boundaries or dirty-region paint.
- Compose phases page: composition, layout (measure and place), draw; state reads are tracked per phase, so a read in layout re-runs only layout and draw, a read in draw re-runs only draw. Documented example: moving a parallax offset to a layout-phase lambda avoids recomposition per scroll event. A single pass visits each node once (linear). Directly relevant to Reflow's invalidation protocol (#39, #43) and animation values (W42.5).
- Dear ImGui README: immediate mode reduces duplicated state and sync; explicitly no RTL, bidi, text shaping or accessibility support; aimed at tools and debug UIs; MIT. Immediate mode fails the topic's own Done-when items (Arabic and Devanagari shaping, screen reader), so it can only serve editor-internal debug.
- Clay (zlib, single C header, C99 and C++20): flexbox-style sizing (FIT, GROW, FIXED, PERCENT), floating elements, scroll containers, built-in transitions, render-command output list; microsecond layout claim and 3.5 MB for 8,192 elements, no benchmarks in README. Limits stated: layout only, hover uses previous frame's boxes, not thread-safe across instances, auto IDs unstable across frames for retained-style use, text measurement on the hot path. Good reference for a declare-then-layout single pass; not a full UI.
- Taffy (MIT, Rust): block, flexbox, CSS Grid; own benchmark on M1 Pro: 100k nodes 164 ms vs Yoga 2.35 s on deep auto-sized trees, near equal on wide, Yoga slightly faster on deep random-sized trees; C bindings WIP. Non-transferable numbers (Apple silicon, Rust, vendor-run). Rust makes it unfit as a dependency; useful as semantics oracle.
- Yoga (MIT, C++20, flexbox only, tests generated from Chrome-rendered fixtures; vcpkg port exists): the only mature C++ layout library of the three that matches the toolchain; no benchmark numbers on the page.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [16] Flutter architectural overview | 2026, vendor docs | full | Should | Persistent retained tree plus pure config, linear layout |
| [17] Compose phases | vendor docs | full | Should | Phase-scoped state tracking is the evidence for cheap invalidation |
| [18] Dear ImGui | GitHub, MIT | full | Can (debug tools) / Ignore (main UI) | Stated gaps in bidi, shaping, a11y |
| [19] Clay | GitHub, zlib | full | Revisit | API style reference; layout only |
| [20] Taffy | GitHub, MIT | full | Can (oracle) / Ignore (dep) | Rust; bindings WIP |
| [21] Yoga | GitHub, MIT | full | Can | C++ flexbox; vendor candidate if Reflow needs conformance |

## 5. Accessibility trees (Serves: W43.1, W43.4, Q43.1 ruled)

- UIA provider docs: custom controls need server-side providers; elements form a tree with raw, control and content views; a framework with its own rendering and hit-testing (as a canvas-drawn UI) exposes a fragment whose root is hosted in an HWND. Matches the semantic-tree-first ruling: the tree must be shaped like a fragment (parent, siblings, first and last child navigation) so a provider can be added later.
- AccessKit (Apache-2.0 or MIT; Rust core, C bindings in a separate `accesskit-c` repo generated with cbindgen; Windows adapter targets UIA, plus macOS, Unix AT-SPI, Android, iOS): "rough feature parity", no rich text or hypertext, documentation still lacking, adopters not listed on the page. Needs a Rust toolchain in the build, which conflicts with "no managed runtime" only loosely (Rust is native) but adds a second toolchain; owner call.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [22] Microsoft, UIA Providers Overview | 2025, Microsoft Learn | full | Should | Defines fragment/host model for custom-drawn UI |
| [23] AccessKit | GitHub | full | Revisit | Cross-platform schema; trigger: Linux port or a Rust toolchain decision |

## 6. Damage tracking and partial redraw (Serves: W43.2, W42.5)

- VK_KHR_incremental_present (Khronos refpage): app passes changed rectangles per present via `VkPresentRegionsKHR`; the presentation engine may use it as a hint, never required to. Derived from EGL swap-buffers-with-damage. Costs one extension; useful only when most of the swapchain image is unchanged (editor idle).
- Chromium RenderingNG page: no damage-tracking details, but shows the layer model: compositor-thread scroll and animation skip layout and paint; display lists invalidated by property-tree changes. Evidence for "animate transform/opacity without re-encoding" (W42.5), no numbers.
- Compose evidence above covers the CPU-side half: work scoped by tracked reads.
- No measured cost of partial vs full redraw at 1440p on RDNA3/Ada is in the sources; the canvas at 16.6 ms budget likely makes full redraw cheap, so partial redraw is probably a power and latency feature for the idle editor, not a frame-time need. Unverified.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [24] Khronos VK_KHR_incremental_present | refpage | full | Can | Hint-only; low cost |
| [25] Chromium RenderingNG architecture | 2021+, Chrome docs | full | Revisit | Layer model reference; no damage numbers |
| [17] Compose phases | see above | full | Should | Scoped invalidation |
| [26] Flutter Impeller docs | 2026, vendor docs | full | Can | Offline shader and PSO build ("predictable performance"); the page never says "jank" |

## Tension with rulings

- Q42.2 (full primitive list, paths last) and the topic's Vello-style tiled backend: Vello itself now treats all-compute as experimental and invests in a CPU-preprocessed hybrid. Not a conflict with a ruling; it informs W42.4's acceptance comparison and the open "ship or keep research" decision.
- Topic text "Slug library proprietary" stays correct; the open "Slug licence status" item can now cite the reference shaders (Apache-2.0/MIT, credit required) and patent dedication.

## Gaps

- Slug JCGT paper body not read (landing page empty); no sourced MSDF vs Slug vs bitmap frame cost on RDNA3/Ada. Spike needed.
- ICU data sizes are ICU 64; current trimmed break/bidi size unmeasured. FreeType, SheenBidi, libunibreak not re-fetched.
- No measured damage-tracking benefit; UIA provider effort estimate and AccessKit C API fit in a clang-cl build are untested.
- Vello ARCHITECTURE.md (404 at the guessed path) and the sparse-strips rationale not read; worth a later look before W42.4 design.

## Sources

1. Lengyel. A Decade of Slug. terathon.com blog, 2026. https://terathon.com/blog/decade-slug.html
2. Lengyel. Slug reference shaders. GitHub, 2026. https://github.com/EricLengyel/Slug (Apache-2.0 or MIT, credit required)
3. Terathon. Slug Library. https://sluglibrary.com/ (proprietary, paid)
4. Lengyel. GPU-Centered Font Rendering Directly from Glyph Outlines. JCGT 6(2), 2017. https://jcgt.org/published/0006/02/02/
5. Levien. Fast 2D rendering on GPU. 2020. https://raphlinus.github.io/rust/graphics/gpu/2020/06/13/fast-2d-rendering.html
6. Levien. piet-gpu sort-middle architecture. 2020. https://raphlinus.github.io/rust/graphics/gpu/2020/06/12/sort-middle.html
7. Linebender. Vello. https://github.com/linebender/vello (Apache-2.0 or MIT)
8. Servo. Pathfinder 3. https://github.com/servo/pathfinder (Apache-2.0 or MIT)
9. Loop, Blinn. Resolution independent curve rendering using programmable graphics hardware. SIGGRAPH 2005. (listed)
10. Chlumsky. msdf-atlas-gen. https://github.com/Chlumsky/msdf-atlas-gen (MIT)
11. Chlumsky. Shape Decomposition for Multi-channel Distance Fields. MSc thesis, CTU Prague, 2015. https://github.com/Chlumsky/msdfgen (MIT) (listed)
12. HarfBuzz manual. https://harfbuzz.github.io/ ; COPYING https://github.com/harfbuzz/harfbuzz/blob/main/COPYING (Old MIT)
13. ICU. Data Build Tool (trimming). https://unicode-org.github.io/icu/userguide/icu_data/buildtool.html
14. ICU LICENSE. https://github.com/unicode-org/icu/blob/main/LICENSE (Unicode-3.0)
15. FreeType docs. https://freetype.org/freetype2/docs/ (FTL or GPLv2; listed)
16. Flutter architectural overview. https://docs.flutter.dev/resources/architectural-overview
17. Android. Jetpack Compose phases. https://developer.android.com/develop/ui/compose/phases
18. Dear ImGui. https://github.com/ocornut/imgui (MIT)
19. Clay. https://github.com/nicbarker/clay (zlib)
20. Taffy. https://github.com/DioxusLabs/taffy (MIT)
21. Yoga. https://github.com/facebook/yoga (MIT)
22. Microsoft. UI Automation Providers Overview. https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-providersoverview
23. AccessKit. https://github.com/AccessKit/accesskit (Apache-2.0 or MIT)
24. Khronos. VK_KHR_incremental_present. https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_incremental_present.html
25. Chrome. RenderingNG architecture. https://developer.chrome.com/docs/chromium/renderingng-architecture
26. Flutter. Impeller. https://docs.flutter.dev/perf/impeller
