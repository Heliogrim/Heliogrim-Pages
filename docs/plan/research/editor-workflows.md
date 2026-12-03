# Research: Editor Workflows

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/editor-workflows.md) and [work packages](../work/editor-workflows.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W44.0 (bounds benchmark), W44.1/W44.2 (picking, selection, gizmo exploration and design), W45.1 (actions v2 design), W46.1 (asset search design), W54.1 (automation design). Implementation chunks (W44.3, W44.4, W45.2, W45.3, W46.2, W54.2) only inherit.

Reused, not redone: undo and test-automation summaries in [research-editor-quality](../sources/research-editor-quality.md) sections 3, 5, 6 (Unreal `FScopedTransaction`, Unity `Undo`, SSIM, SwiftShader) and Nanite / visibility buffer notes in [research-rendering](../sources/research-rendering.md) section 1. Shell and docking are in [research-editor-shell](../sources/research-editor-shell.md) and skipped.

Honest limit: gizmo design, ray-query picking and ID-buffer picking have **little primary literature**; most shipped editors document this only in manuals and source. Where a claim below is an engineering inference from Heliogrim's own renderer, it is marked *inference*. Open rulings respected: Q46.1 (in-house, no SQLite), Q44.1 to Q44.3 (mode-switched gizmo, geometry + light icons + handles day one), Q45.1 (per-document streams, compound cross-document transactions), Q54.1, UI Automation planned and low priority, plugins are source packages.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Picking and selection | Dynamic AABB tree behind the query interface (Catto); visibility-buffer ID readback as the pixel-exact path for opaque hits (*inference*, buffer already exists) | Vulkan ray query for per-triangle and through-transparent hit lists; flat SoA until W44.0 says otherwise | Embree-class CPU BVH for mesh-accurate editor picks; GPU-side selection masks | Hit proxies / colour-ID second pass (redundant with the vis buffer) |
| Gizmos | Analytic ray-vs-handle tests on CPU, drawn as overlay fragment (*inference*, ImGuizmo shows the pattern) | ImGuizmo as a behavioural reference (MIT, ImGui-bound) | Manipulation-technique survey for snapping, constraint and precision modes | Vendoring ImGuizmo (needs Dear ImGui) |
| Undo / redo | Command + keyed-delta transactions per document stream; origin-scoped stacks with time-window coalescing (Yjs UndoManager model) | Figma-style "undo rewrites redo" for cross-document compounds; snapshot barrier for structural ops | CRDT/OT multi-user (Figma-like server-authoritative LWW first); Eg-walker; tree-move CRDT | OT; whole-state memfile as the main mechanism |
| Search / indexing | In-memory trigram index with candidate-then-verify (Cox); fzf-style boundary-bonus scoring for ranking; typed tag registry (Unreal Asset Registry model) | Prefix index for 1 to 2 character queries; bm25 over tags and names | Levenshtein automata for typo tolerance | SQLite FTS5 (ruled out, Q46.1); Lucene-scale engines |
| Automation / testing | FLIP for GPU goldens (BSD-3); Skia Gold-style triage and baselines outside the repo; change-point detection for perf bands | Fixed-step action + input replay with state hashes; lavapipe baselines; Test Engine as a design reference | Windows UI Automation provider over the semantic tree | rr-style system record/replay; Dear ImGui Test Engine as a dependency |

## 1. Picking and selection  (Serves: W44.0, W44.1, W44.2; Q44.2)

- **CPU dynamic AABB tree** (Catto, GDC 2019, Blizzard): leaf insertion in three stages (best sibling, new parent, refit ancestors), sibling choice by the surface-area heuristic with branch-and-bound search, tree rotations to repair sorted-insertion degeneration. Shipped in Overwatch's editor and Box2D. The slides use a map with about 9000 collision objects; the extracted text contains no timing numbers, so no performance claim transfers. Fat boxes are not in the slides (the topic page names them; no evidence here either way).
- **Visibility-buffer ID readback** (*inference*): Heliogrim already writes triangle and instance IDs per pixel for opaque geometry ([Burns and Hunt 2013](#s9); Nanite uses the same storage, see research-rendering). Reading one pixel after the visibility pass yields pixel-exact opaque picks with no new geometry pass and no CPU geometry access. It cannot see through the front surface (no hit list), cannot hit meshless icons or gizmo handles (not in the vis buffer unless drawn into it), and cutouts/alpha-tested hits depend on how the vis pass resolves them. This reverses the topic page's "ID buffer is a later refinement" ordering only for opaque meshes; the open decision (timing) stays with the owner.
- **Ray query** ([VK_KHR_ray_query](#s8), ratified): available in graphics, compute and ray-tracing pipelines, no separate shader binding; needs `VK_KHR_acceleration_structure`. A compute shader can fire one ray and return a sorted hit list (cycling through translucent). Costs: an acceleration structure must exist for editor-visible geometry (including objects the game renderer would not build), and light icons and handles still need analytic tests. Min spec requires ray query, so availability is not the risk; TLAS maintenance for editor-only content is.
- **Layered result** (*inference*): one `PickResult` service whose backends are (a) analytic CPU shapes for icons, handles, proxies, (b) AABB tree for coarse object candidates, (c) vis-buffer readback or ray query for precise mesh hits. This matches Q44.2 (geometry, light icons, handles day one).
- Outline pass (#46) would consume the same IDs; no external evidence gathered.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [Catto, Dynamic BVH](#s10) | 2019, GDC | full (slides text) | Should | Insertion, SAH, rotations are the standard dynamic-tree recipe; shipped; no numbers to quote |
| [Burns, Hunt, Visibility Buffer](#s9) | 2013, JCGT | listed (fetch empty; abstract known via research-rendering) | Can | Defines the ID storage that makes pixel picks cheap; classic with modern successor Nanite (Karis et al., SIGGRAPH 2021, full in research-rendering) |
| [VK_KHR_ray_query](#s8) | Khronos spec | full (ref page) | Can | Fits hardware floor; hit-list picking without CPU mesh data; TLAS cost for editor-only content unmeasured |
| [Embree](#s23) | Intel, Apache-2.0 | listed (README did not load) | Revisit | CPU mesh-accurate picks, but a heavy dependency; revisit only if ray query proves insufficient headless |

## 2. Gizmos  (Serves: W44.1, W44.2; Q44.1, Q44.3)

- Evidence is thin. [ImGuizmo](#s11) (MIT) is the widely used reference: one widget edits a 4x4 matrix for translate, rotate, scale, plus bounds editing and a view-orientation cube. The README does not document snapping or local/world modes (they are in a separate doc not read). It is an immediate-mode ImGui overlay, so it cannot be vendored into an engine with its own vector UI; the value is behaviour to copy (matrix in, matrix out; hover, active and drag states; screen-constant handle size).
- Blender's gizmo manual and the 3D-manipulation survey ([Mendes et al., CGF 2019](#s13)) would be the right sources for snapping, constraint axes, precision modes and handle design; both could not be opened (HTTP 403 and a redirect), so they are `listed` only.
- Mode-switched gizmo with always-on outline (Q44.1) is the common DCC arrangement; no evidence found that contradicts it. Per-system toggles owned by the data owner is an architecture choice with no external evidence needed.
- *Inference*: handle picking should use analytic ray-vs-handle shapes in screen-constant scale, not the scene query, so gizmo input can capture before scene picking (Input work, gizmo capture context).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [ImGuizmo](#s11) | GitHub, MIT | abstract (README) | Can | Behavioural reference; not vendorable (Dear ImGui dependency) |
| [Mendes et al., 3D manipulation survey](#s13) | 2019, CGF | listed | Revisit | Right source for constraints and snapping; open it before W44.2 |
| [Blender gizmo manual](#s14) | docs | listed (403) | Revisit | Per-gizmo toggles and tool gizmos; open before W44.2 |

## 3. Undo and redo architectures  (Serves: W45.1; Q45.1)

- **Origin-scoped stacks with time-window coalescing** ([Yjs UndoManager](#s6)): each stack item records reverse operations of transactions whose origin is tracked; `captureTimeout` (default 500 ms) merges nearby edits; `stopCapturing()` forces a boundary; items carry user metadata (for example selection to restore). Undo is selective, so remote edits never enter the local stack. This maps directly onto per-document streams (Q45.1) and onto gizmo-drag coalescing; it is a library API, not a template for storage.
- **Shipped server-authoritative multi-user model** ([Figma, Wallace 2019](#s5), engineering blog by the author): document is `Map<ObjectID, Map<Property, Value>>`; conflicts resolve per property, last writer to the server wins; object IDs embed a client ID so offline creation never collides; reparenting is a property change, the server rejects cycles; sibling order is a fractional index stored with the parent link so both update atomically; deleted data lives only in the deleting client's undo buffer; undo rewrites redo history (and redo rewrites undo) so that undo, copy, redo returns to the present without clobbering other users. Figma explicitly chose against OT (hard to reason about, text-oriented). Fits Heliogrim's stable-ID, server-authoritative direction, with the caveat that it is a 2D design tool.
- **CRDT cost** ([Kleppmann et al., Local-first, 2019](#s1)): their Automerge-based apps hit performance and memory/disk problems because CRDTs retain all history, including character-level edits (read from the PDF text, section on lessons). Eg-walker ([Gentle, Kleppmann, EuroSys 2025](#s2)) reports an order of magnitude less steady-state memory than CRDTs, orders of magnitude faster load, and merges on par with CRDTs in the worst case, but the abstract gives no absolute numbers and targets text.
- **Scene-tree moves**: naive merges of subtree moves produce duplicates or cycles ([Da, Kleppmann, PaPoC 2024](#s3), abstract); [OpSets](#s4) specifies an atomic tree move (Isabelle/HOL proofs). Relevant only if concurrent editing ever reaches the hierarchy.
- **Whole-state snapshots** (Blender memfile, Unity serialised-object diffs, Unreal `Modify()` deltas) are covered in the existing report (unverified there). The Blender developer page returned HTTP 403 here, so it stays `listed`.
- Implications for the Q45.1 compound case (*inference*): a cross-document rename can be one compound entry referenced from both streams, undone atomically from either; Figma's "undo rewrites redo" is the closest evidence for keeping redo correct when the other stream moved on.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [Yjs UndoManager docs](#s6) | docs, MIT library | full | Should (as semantics) | Origin scoping, coalescing window, stack metadata are exactly the editor needs |
| [Figma multiplayer](#s5) | 2019, engineering blog | full | Should (as multi-user model to keep deltas compatible with) | Shipped; property-LWW + stable IDs + cycle rejection on a server |
| [Local-first software](#s1) | 2019, Onward! | abstract (excerpts of PDF) | Revisit | Frames CRDT history cost; no editor-scale numbers |
| [Eg-walker](#s2) | 2025, EuroSys | abstract | Revisit | Relevant only for text or if CRDT ever adopted |
| [Move op for JSON CRDTs](#s3) | 2024, PaPoC | abstract | Revisit | Reparent correctness if hierarchy is shared |
| [OpSets](#s4) | 2018, arXiv | abstract | Revisit | Spec reference for tree move |
| [Blender undo docs](#s7) | docs | listed (403) | Revisit | Memfile vs mode-specific steps; reopen at W45.1 |
| Operational transformation (Ellis, Gibbs 1989) | SIGMOD | listed in research-editor-quality | Ignore | Figma rejects it for non-text; Eg-walker targets text; complexity high |

## 4. Asset search and indexing  (Serves: W46.1; Q46.1 ruled in-house)

- **Trigram index** ([Cox, Code Search](#s17), by the original author): inverted index of 3-byte substrings, query reduced to AND/OR of trigrams, full match only on candidates; mmap'd index read from the OS cache. Measured on Linux 3.1.3 (420 MB source): index 77 MB (about 20%); `hello world` 25 candidates vs 36,972 files, 0.01 s vs 1.96 s (about 100x); case-insensitive 599 candidates, about 10x. Hardware not stated, corpus is source code, so numbers do not transfer to asset names, but the mechanism does. Limit: patterns under 3 characters match everything (no filtering); case-insensitive widens the query.
- **Fuzzy ranking** ([fzf `algo.go`](#s18)): V1 greedy O(n); V2 modified Smith-Waterman, O(nm), optimal alignment, no skipped pattern characters; bonuses for word boundaries (8, +2 after whitespace, +1 after path delimiters), camelCase and digit transitions (7), first-character multiplier 2, gap penalty -3 start and -1 extend, consecutive-run credit; `path` scheme adjusts boundary bonuses. A well-documented, cheap-to-port scoring recipe for names like `Tree_Birch_03_Albedo`. The page did not state the licence (repository is MIT as commonly known; confirm before porting code, the algorithm description needs no licence).
- **Typo tolerance** ([McCandless on Lucene 4.0](#s20), Lucene committer): FuzzyQuery went from brute-force edit distance on every term to intersecting a Levenshtein automaton (Schulz and Mihov) with the term dictionary, claimed 100x faster; only N=1 and N=2 are generated; no benchmark table or hardware given. At the ruled scale (tens of thousands of records) a bounded edit-distance scan over names is likely fast enough; automata matter for millions of terms.
- **Registry model** ([Unreal Asset Registry](#s21), docs): in-memory metadata for unloaded assets, async background scan with added/removed/renamed delegates and an "initial scan done" signal, tags from flagged properties plus an override hook, filters AND across components and OR within one, written into the asset header at save (old assets need a resave to gain tags). Matches the ruled layout (sidecar tags, derived cache) and the need for incremental updates; the header-embedded part does not apply to text sidecars.
- **SQLite FTS5** ([docs](#s19), public domain): trigram tokenizer gives indexed `LIKE`/`GLOB` substring queries, case-insensitive by default; substrings under 3 characters match no rows in full-text queries; `bm25` fixed k1 1.2, b 0.75, column weights. Ruled out by Q46.1; kept as the comparison point and as confirmation that short queries need a separate path.
- *Inference*: query language `type:` `ref:` `tag:` is a filter layer over the typed catalog (Unreal's `FARFilter` shape); free text goes to trigram candidates, then fzf-style scoring on the survivors; 1 to 2 character queries use a name-prefix scan.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [Cox, Trigram index](#s17) | 2012, author's article | full | Should | Mechanism and measured effect; candidate-then-verify fits in-memory names |
| [fzf algo.go](#s18) | repo, MIT (unconfirmed on page) | full (header comments) | Should (scoring) | Concrete, tunable, path-aware scoring |
| [Unreal Asset Registry](#s21) | docs | full | Should (as model) | Async scan, delegates, tag filters; shipped |
| [McCandless, Lucene FuzzyQuery](#s20) | 2011, blog by author | full | Revisit | Automata only at large dictionary size; Moman code MIT |
| [SQLite FTS5](#s19) | docs, public domain | abstract (first 100k chars) | Ignore (ruled) | Q46.1 decided in-house; reference for trigram limits |
| [Navarro, approximate string matching](#s24) | 2001, ACM CSUR | listed (403) | Revisit | Survey for bounded-distance verification step if needed |

## 5. Editor automation and testing  (Serves: W54.1; Q54.1)

- **GPU goldens** ([FLIP](#s12), NVIDIA, BSD-3-Clause, tinyexr BSD-3 and stb MIT bundled): LDR-FLIP and HDR-FLIP, C++ single header since v1.3 plus optional CUDA (not required) and a CLI taking PNG or EXR. The README makes no speed claims; the paper (HPG 2020 / PACMCGIT) could not be opened (403) so the perceptual claims are `listed`. SSIM is the older alternative (Wang et al. 2004, in research-editor-quality).
- **Golden workflow** ([Skia Gold](#s22), Google): baselines kept outside Git in lockstep with commits; over 500k images per commit across OS, CPU and backend; triage after landing by digest (positive or negative), largest difference first; short-lived ignores for rebaselining new configs. The page shows no fuzzy-match parameters. Transferable: per-config baselines and human triage rather than silent tolerance bumps.
- **Perf gates** ([Daly et al., MongoDB](#s15), ICPE 2020): E-Divisive means change-point detection on CI performance time series replaced thresholds and manual inspection; "dramatically dropped" false positives (no number in the abstract); results reviewed by a human before triage. Supports the topic page's "noise-aware bands".
- **Record and replay**: [rr](#s16) shows determinism needs OS and CPU cooperation (Linux, recent Intel; user space, low overhead on low-parallelism workloads). Not applicable to a Windows engine; the useful lesson is the hazard list (threads, nondeterministic syscalls), which Heliogrim avoids by replaying an application-level action and input log with a fixed step and state hashes (S59). No external source for hash-checkpoint replay was found beyond the existing report.
- **In-UI scripting**: [Dear ImGui Test Engine](#s25) injects input into ImGui IO, supports headless and "teleporting" speed, screenshots and a perf tool; custom licence (free for individuals, small business; paid for larger), and it only works on ImGui apps. Pattern worth copying: item references by path, human-speed versus fast mode, headless CI. Not a dependency for an in-house vector UI.
- **Windows UI Automation** ([Microsoft Learn](#s26), owner: planned, low priority): elements form a tree rooted at the desktop with control and content views; each element has a control type and optional control patterns; providers implement COM interfaces; events are subscription-based and clients filter; tests and screen readers share the same API. A provider over the planned semantic tree (S43) would make external tools and Windows accessibility work; revisit when S43 exists.
- Lavapipe/SwiftShader for headless GPU CI is in research-editor-quality (SwiftShader Apache-2.0, `full` there); the Mesa lavapipe page returned 404 here, so lavapipe stays `listed`.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [NVIDIA FLIP](#s12) | 2020 HPG paper; repo BSD-3 | full (README); paper listed | Should | Permissive, single header, LDR and HDR variants |
| [Skia Gold](#s22) | docs | full | Should (workflow) | Shipped at scale, human triage model |
| [Daly et al.](#s15) | 2020, ICPE | abstract | Should (method) | Replaces fixed thresholds on noisy CI hardware |
| [UI Automation](#s26) | Microsoft docs | full | Revisit | Needs semantic tree first; owner ruling low priority |
| [Dear ImGui Test Engine](#s25) | repo, custom licence | full (README) | Ignore (dependency) / Can (design reference) | Licence and ImGui-only |
| [rr](#s16) | 2017, arXiv | abstract | Ignore | Linux and Intel hardware assumptions |
| [Unreal Automation docs](#s27) | docs | listed (page empty) | Can | Reuse existing report summary; reopen for functional-test vocabulary |
| Lavapipe | Mesa docs | listed (404) | Revisit | Needs coverage check of required extensions (descriptor indexing, ray query, mesh shaders) before it can be a baseline |

## Gaps

- No measured picking comparison exists in the literature gathered: ID readback vs ray query vs tree on Heliogrim's hardware floor is a spike (extends W44.0). Open questions: latency of a one-pixel readback across frames in flight, TLAS cost for editor-only content, cutout handling in the vis pass.
- Gizmo design sources (Blender manual, manipulation survey, ImGuizmo docs on snapping and modes) were unreadable or unread; open them before W44.2.
- Undo: Blender and Unity pages, Unreal transaction docs were not opened (403 or empty). Memory per undo step on large scenes is unmeasured.
- Search: no source for ranked fuzzy over tags with measured latency at 100k records; Navarro survey and Schulz-Mihov paper `listed`. A 100k-record benchmark on the target machine is the only real evidence.
- FLIP paper and lavapipe docs unread; GPU determinism across drivers and across clang-cl vs MSVC (floating point) remains a measurement.
- No evidence found on selection-through-hit-list UX beyond DCC convention; no published study on cycling through overlapping objects.

## Sources

Evidence level in brackets. Count: full 12, abstract 8, listed 7.

1. <a id="s1"></a>Kleppmann, Wiggins, van Hardenberg, McGranaghan. Local-first software: You own your data, in spite of the cloud. Onward! 2019. https://martin.kleppmann.com/papers/local-first.pdf , DOI 10.1145/3359591.3359737. [abstract: PDF text searched, not read through]
2. <a id="s2"></a>Gentle, Kleppmann. Collaborative Text Editing with Eg-walker: Better, Faster, Smaller. EuroSys 2025. https://arxiv.org/abs/2409.14252 (CC BY 4.0). [abstract]
3. <a id="s3"></a>Da, Kleppmann. Extending JSON CRDTs with Move Operations. PaPoC 2024. https://arxiv.org/abs/2311.14007 . [abstract]
4. <a id="s4"></a>Kleppmann, Gomes, Mulligan, Beresford. OpSets: Sequential Specifications for Replicated Datatypes (Extended Version). arXiv 2018. https://arxiv.org/abs/1805.04263 . [abstract]
5. <a id="s5"></a>Wallace. How Figma's multiplayer technology works. Figma engineering blog, 2019. https://www.figma.com/blog/how-figmas-multiplayer-technology-works/ . [full]
6. <a id="s6"></a>Yjs documentation, Y.UndoManager. https://docs.yjs.dev/api/undo-manager (library MIT). [full]
7. <a id="s7"></a>Blender Developer Documentation, Undo System. https://developer.blender.org/docs/features/core/undo/ . [listed, 403]
8. <a id="s8"></a>Khronos. VK_KHR_ray_query. https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_ray_query.html . [full]
9. <a id="s9"></a>Burns, Hunt. The Visibility Buffer: A Cache-Friendly Approach to Deferred Shading. JCGT 2(2), 2013. https://jcgt.org/published/0002/02/04/ . [listed here; page empty]
10. <a id="s10"></a>Catto. Dynamic Bounding Volume Hierarchies. GDC 2019. https://box2d.org/files/ErinCatto_DynamicBVH_GDC2019.pdf (Box2D: MIT). [full, slide text]
11. <a id="s11"></a>Guillemet. ImGuizmo. https://github.com/CedricGuillemet/ImGuizmo (MIT). [abstract: README]
12. <a id="s12"></a>NVIDIA. FLIP: A Difference Evaluator for Alternating Images (Andersson et al., HPG 2020, PACMCGIT 3(2), DOI 10.1145/3406183) and reference implementation https://github.com/NVlabs/flip (BSD-3-Clause). [full: README; paper listed, 403]
13. <a id="s13"></a>Mendes, Caputo, Giachetti, Ferreira, Jorge. A Survey on 3D Virtual Object Manipulation: From the Desktop to Immersive Virtual Environments. Computer Graphics Forum 38(1), 2019. DOI 10.1111/cgf.13390. [listed; body not opened; bibliographic data confirmed via Crossref 2026-12-01, online 2018-04-14]
14. <a id="s14"></a>Blender Manual, 3D Viewport gizmos. https://docs.blender.org/manual/en/latest/editors/3dview/display/gizmo.html . [listed, 403]
15. <a id="s15"></a>Daly, Brown, Ingo, O'Leary, Bradford. Change Point Detection in Software Performance Testing. ICPE 2020. https://arxiv.org/abs/2003.00584 . [abstract]
16. <a id="s16"></a>O'Callahan et al. Engineering Record And Replay For Deployability: Extended Technical Report. arXiv 2017 (USENIX ATC 2017). https://arxiv.org/abs/1705.05937 (CC BY 4.0). [abstract]
17. <a id="s17"></a>Cox. Regular Expression Matching with a Trigram Index. 2012. https://swtch.com/~rsc/regexp/regexp4.html . [full]
18. <a id="s18"></a>Gunn (fzf). `src/algo/algo.go`. https://github.com/junegunn/fzf/blob/master/src/algo/algo.go . [full: header comments; licence not shown on page]
19. <a id="s19"></a>SQLite. FTS5 Extension. https://www.sqlite.org/fts5.html ; licence https://www.sqlite.org/copyright.html (public domain). [abstract: first 100k of 172k characters]
20. <a id="s20"></a>McCandless. Lucene's FuzzyQuery is 100 times faster in 4.0. 2011. https://blog.mikemccandless.com/2011/03/lucenes-fuzzyquery-is-100-times-faster.html . [full]
21. <a id="s21"></a>Epic Games. Asset Registry in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-registry-in-unreal-engine . [full]
22. <a id="s22"></a>Skia. Skia Gold. https://skia.org/docs/dev/testing/skiagold/ (BSD-3). [full]
23. <a id="s23"></a>Intel/RenderKit. Embree. https://github.com/RenderKit/embree (Apache-2.0). [listed: README did not load]
24. <a id="s24"></a>Navarro. A guided tour to approximate string matching. ACM Computing Surveys 33(1), 2001. DOI 10.1145/375360.375365. [listed, 403; classic, modern successor for large dictionaries is the automata approach in 20]
25. <a id="s25"></a>Ocornut. Dear ImGui Test Engine. https://github.com/ocornut/imgui_test_engine (custom licence; suite MIT). [full: README]
26. <a id="s26"></a>Microsoft. UI Automation Overview. https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-uiautomationoverview . [full]
27. <a id="s27"></a>Epic Games. Automation System in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-system-in-unreal-engine . [listed, page empty]
