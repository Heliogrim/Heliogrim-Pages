# Research: Visual Scripting to C++ and Hot Module Reload

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/visual-scripting-hmr.md) and [work packages](../work/visual-scripting-hmr.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W47.0 to W47.4 (graph IR, interpreter, C++ emitter), W48.0 to W48.3 (hot reload tiers) and the reactor/NPC graphs added by owner ruling (2026-12-01: reactors authored as graphs, NPC behaviour is engine scope; see [reactor design](../../architecture/reactor-design.md)). Questions Q47.1, Q47.2, Q48.1, Q48.2 are decided (no managed runtime; interpreter editor-only; in-house patcher; first-party modules only); this page does not reopen them. Live++, ORC JIT facts and cr.h/RuntimeCompiledC++ are reused from [research-tooling](../sources/research-tooling.md) (sections "Live++", "cr.h", "ORCv2"); the earlier [native codegen](../../architecture/scripting-native-codegen-exploration.md) and [runtime](../../architecture/scripting-runtime-exploration.md) explorations are not re-summarised. Skipped: ASL/material emitter details (belongs to materials research), particle and animation node programs.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Graph to C++ evidence | Treat emission as a build product with an editor interpreter on the same IR; keep graphs thin over high-level engine nodes | Source-mapped `#line` emission | Per-graph incremental emission cost (measure) | Blueprint-style whole-project nativisation as a late pass; reflection-interpreter runtimes (Unity VS) |
| Graph IR / dataflow | Exec (control) pins plus demand-evaluated data pins, lowered to a structured typed IR | Pure-dataflow IR with explicit effect annotation | Dataflow process-network scheduling for particle/anim programs | General visual-language research as a design source |
| Editor interpreter | Interpreter over the lowered IR, equality-tested against emitted C++ | Bytecode VM only if the tree-walker is too slow in editor | | Shipping the interpreter (ruled out) |
| C++ hot reload | Stable-handle API tables, engine-owned allocators, single state struct per module, explicit reload hooks | Same-allocator memcpy transfer for tier 1; reflection serialisation for tier 2; ORC/Clang-Repl for tiny snippets | Clang-Repl/ORC as patcher backend (Windows maturity unverified) | Live++ (paid), cr.h/RCC++ as vendored dependencies, vtable-patching tricks |
| NPC and reactor graphs | Behaviour trees and/or hierarchical state machines as graph forms; data-bound nodes | Utility scoring nodes inside a BT/HSM selector; StateTree-style on-demand selection | GOAP planner as one node type; large-scale utility (IAUS) | Hand-wired FSM-only authoring for NPCs |

## Graph to C++ evidence (Serves: W47.0, W47.1, W47.3; Q47.2)

- Unreal removed Blueprint nativisation in 5.0 (release notes: "Removed underlying framework and support for the Blueprint nativization feature and all related code modules"). Epic published no reason; community reports cite instability on complex graphs, maintenance cost and small gains. Treat the reasons as unverified; the removal itself is primary-source. 4.27 deprecation is secondary only (see [research-tooling](../sources/research-tooling.md)).
- The lesson that transfers is structural, not numeric: nativisation was a whole-project compile mode layered over a VM-first design, so every graph feature needed two backends that had to agree. Heliogrim's ruling (emit mandatory for shipping, interpreter editor-only) removes the dual-runtime shipping surface but keeps the dual-backend equality problem; the work page's fixture "emitted C++ equals interpreter" is the mitigation.
- Unity Visual Scripting (formerly Bolt 1) does not generate C#. Its "AOT step" only writes `AotStubs.cs` so code stripping keeps reflected Unity APIs; graphs run in a reflection-based runtime. The planned code-generation successor (Bolt 2) was cancelled (forum-level statement only). Forum benchmarks quote 5-10x slower than C# (one thread: 1000 objects, 39.75 ms avg versus 5.25 ms; other engine, non-transferable, pointer-grade). The counter-example is useful: reflection interpretation is what makes graph code slow, which supports compile-to-C++.
- Godot discontinued VisualScript for 4.0 (blog, 2022-08-23): 0.5% of 5,000+ poll respondents used it as main language; it lacked high-level components (unlike Unreal/GameMaker/Construct, which bundle gameplay features with the graph); poor docs; little feedback. Lesson: a graph that is a 1:1 visual transcription of a text language has no audience; value comes from high-level domain nodes (reactors, NPC behaviour, materials), which matches the owner's focus on domain graphs.
- No source found that measures generated-C++ build cost per graph change; that stays a Heliogrim measurement (the work page already schedules it).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| UE 5.0 release notes [1] | 2022, Epic docs | listed | Should (as caution) | Removal of nativisation is the only primary evidence; use it to justify single mandatory emit path |
| Godot discontinues VisualScript [2] | 2022, Godot blog | full | Should (as caution) | Domain-level nodes over 1:1 language mirrors |
| Unity Visual Scripting AOT docs [3] | 2023, Unity docs | full | Ignore | Reflection interpreter, no codegen; only shows what to avoid |
| Bolt 1.4 AOT manual [4] | Unity docs | listed | Ignore | Same, older |

## Graph IR and dataflow semantics (Serves: W47.1)

- Mainstream engine graphs mix two models: exec pins sequence side effects, data pins are pulled on demand (Blueprint style). The existing [editor-quality source](../sources/research-editor-quality.md) already records this split; the academic anchor is Johnston et al., CSUR 2004 (bibliographic only here, ACM 403).
- Evidence for specific IR choices is thin outside shipped-engine practice: no peer-reviewed paper compares Blueprint-style exec/data graphs for compile-to-C++. The reasonable reading is that the work page's design (typed IR, explicit effects, phase annotations, `#line` maps) is engineering judgement with no contrary evidence found, not an evidence-backed choice.
- Unreal StateTree documents a data-binding model (parameters, context data, evaluators, scoped bindings: tasks see data from earlier tasks in the current and parent states) that is a concrete example of scoped, typed data pins in a shipped graph-like asset [10].

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Johnston, Hanna, Millar, Advances in Dataflow Programming Languages [5] | 2004, ACM CSUR | listed | Revisit | Classic vocabulary; revisit for particle/animation node-program scheduling; age noted, no modern successor identified |
| UE StateTree overview [10] | 2023+, Epic docs | full | Can | Scoped data binding as a reference for typed pin visibility rules |

## Editor interpreter (Serves: W47.2; Q47.2)

- No independent evidence was found for interpreter-versus-emitted equality testing technique; the sources show only the cost of not doing it (Unity: one runtime, slow; Unreal: two runtimes that must agree).
- Clang-Repl (incremental compilation to LLVM IR executed by the LLVM JIT; grew out of Cling) shows an alternative to a bespoke interpreter: compile graph-emitted C++ snippets in-process [9]. The page states no maturity level and nothing about Windows; ORC details are in [research-tooling](../sources/research-tooling.md).
- Ruling keeps the interpreter editor-only, so any tree-walker over the lowered IR is acceptable; no evidence argues for a VM.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Clang-Repl docs [9] | LLVM docs | full | Revisit | Possible fast path for emitted snippets; trigger: W48.0 spike shows disk-based build latency is too high; Windows status unknown |
| LLVM ORCv2 docs [6] | LLVM docs | abstract (via research-tooling) | Revisit | JITDylib/ResourceTracker allow unloadable code; LLVM is Apache-2.0 with LLVM exceptions |

## C++ hot reload (Serves: W48.0 to W48.3; Q48.1, Q48.2)

- Niklas Gray (Our Machinery, 2017) is the clearest first-hand account of DLL reload in a shipped engine [7]: APIs as C structs of function pointers re-pointed on reload; data pointers are direct and not relocated; vtables are a problem (function pointers hidden, inlined functions unreplaceable, vtable memory owned by the unloaded DLL), so they avoided C++ virtuals in plugins; all static state lives in one struct whose contents are memcpy'd from old to new with both DLLs loaded and a shared allocator; layout changes are accepted breakage; PDB and DLL file locking need rename tricks; reload paths get less coverage than normal paths and cause bugs, so exercise them in tests. Later docs add heap-backed static variables preserved across reload [8].
- Reflection-based full serialisation is called "arguably the right way" but needs reflection plus handles; that is exactly Heliogrim's tier 2 (S09 plus S01).
- cr.h (MIT) tags state sections with `CR_STATE`, rolls back on crash, needs a shared dynamic CRT, and is designed for C; RuntimeCompiledC++ (zlib) offers in-memory serialisation and error protection but is a dev-time tool [11][12]. Both are patterns to copy; neither is a fit to vendor under the in-house/first-party rulings.
- Live++ (commercial) function patching requirements (`-fms-hotpatch`, `/FUNCTIONPADMIN`, no LTO, function sections) and limits (no new TLS, no dynamic initialisers for new Clang globals, no stack-object migration) are verified in [research-tooling](../sources/research-tooling.md) and double as the spec for an in-house patcher. Out by ruling Q48.1.
- Dynamic software updating literature (Kitsune OOPSLA 2012, Ksplice EuroSys 2009) is already classified in research-tooling; not refetched.
- clang-cl avoids PDB locking per a secondary report (not evidence); verify in W48.0.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Gray, DLL Hot Reloading in Theory and Practice [7] | 2017, Our Machinery blog (original author, shipped engine) | full | Should | Handle tables, single state struct, shared allocator, vtable hazards, reload in tests |
| The Machinery Book, Hot-reloading [8] | Our Machinery docs | listed | Can | Heap-backed static variables as a global-preservation idiom |
| cr.h [11] | MIT | abstract (via research-tooling, body read there) | Can | Pattern reference for state sections and rollback; do not vendor |
| RuntimeCompiledC++ [12] | zlib | abstract | Can | Reference for in-memory serialisation and error recovery |
| Live++ documentation [13] | Molecular Matters | full (via research-tooling) | Should (as spec only) | Flag set and limits define patcher requirements; product ignored by ruling |
| Clang-Repl / ORCv2 [9][6] | LLVM docs | full / abstract | Revisit | See interpreter section |
| Kitsune, Ksplice [14] | OOPSLA 2012, EuroSys 2009 | abstract (via research-tooling) | Ignore | Kernel/server DSU, not engine module reload |

## NPC and reactor graphs (Serves: W47.1 scope extension; see [reactor design](../../architecture/reactor-design.md))

- Behaviour trees: Colledanchise and Ögren's book (CRC Press 2018, arXiv 1709.00084) and Iovino et al. survey (arXiv 2005.05842, 2020) frame BTs as the modular, reactive successor to FSMs that scaled poorly in games, and give formal safety/robustness analysis [15][16]. Evidence is academic plus game-origin; no per-agent CPU figures were obtained.
- Isla (Halo 2, GDC 2005) is the classic game origin of BTs (bibliographic only; older than the 2018 preference, still the shipped reference; modern successor: the sources above) [17].
- GOAP: Orkin, F.E.A.R. (GDC 2006): three FSM states (Goto, Animate, UseSmartObject) with decision logic moved into an A* planner over STRIPS-like actions [18]. The PDF could not be text-extracted here, so only the secondary description is recorded (`listed`). Good for emergent combat behaviour with small action sets; planner cost and debuggability at MMO scale are unmeasured by this source.
- Utility AI: Dill and Mark (GDC 2010) response-curve utility; Lewis and Mark (GDC 2015, ArenaNet) describe a modular utility system plus influence maps for MMO-scale agent counts with designer tooling ("new behaviour packages in minutes rather than hours"; no CPU figures on the landing page) [19][20]. Best fit among the sources for the MMO constraint, but evidence is talk-level.
- Unreal StateTree: documented hierarchical state machine merging BT selector semantics with state/transition model; selection runs on demand through transitions, not re-evaluated every tick like BT; data via bindings; Mass integration exists as a plugin schema [10]. Performance claims in the doc are qualitative only; third-party articles claiming speedups are pointers only.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Colledanchise, Ögren, Behavior Trees in Robotics and AI [15] | 2018, CRC Press | abstract | Should | BT semantics and analysis for graph form |
| Iovino et al., BT survey [16] | 2020, arXiv | abstract | Can | Taxonomy and open problems for design discussion |
| Isla, Halo 2 AI [17] | 2005, GDC | listed | Can | Shipped BT reference; old |
| Orkin, Three States and a Plan [18] | 2006, GDC | listed | Can | GOAP as one planner node; scale unproven |
| Dill, Mark, utility theory [19] | 2010, GDC AI Summit | listed | Can | Response-curve scoring nodes |
| Lewis, Mark, Better Centaur [20] | 2015, GDC AI Summit | abstract | Revisit | MMO-scale utility plus influence maps; revisit at NPC design chunk |
| UE StateTree overview [10] | Epic docs | full | Should | Shipped on-demand-selection HSM with typed bindings; compare against BT-only |

## Tension with rulings

- None direct. Two notes: (1) the Godot lesson (graphs need high-level nodes) is consistent with domain graphs but argues against treating the general script graph as the main deliverable; (2) Gray's evidence favours C interfaces over C++ virtuals across the module boundary, while the work page's `ModuleDescriptor` is silent on vtables; the topic page's "no vtables held across reload except via re-resolvable handles" already covers it.

## Gaps

- No measured numbers for generated-C++ build cost per graph, in-house patch latency or clang-cl PDB behaviour; W48.0 must measure.
- Orkin PDF unreadable (FlateDecode); body unverified. Dill/Mark 2010 and Isla 2005 not opened.
- Epic's reasons for removing nativisation are unpublished; community reasons are pointers only.
- Clang-Repl/ORC on Windows with clang-cl and MSVC ABI is unverified.
- No evidence found for BT versus utility versus GOAP CPU cost at thousands of agents; needs a spike on the server role.

## Sources

1. Epic Games. Unreal Engine 5.0 Release Notes. https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5.0-release-notes (page body empty on fetch; quote via [research-tooling](../sources/research-tooling.md))
2. Linietsky. Godot 4.0 will discontinue VisualScript. Godot blog, 2022. https://godotengine.org/article/godot-4-will-discontinue-visual-scripting/
3. Unity. Visual Scripting 1.7 manual, AOT / Cloud Build. https://docs.unity.cn/Packages/com.unity.visualscripting@1.7/manual/vs-aot.html
4. Unity. Bolt 1.4 manual, Building for Mobile / Consoles. https://docs.unity3d.com/bolt/1.4/manual/bolt-aot.html
5. Johnston, Hanna, Millar. Advances in Dataflow Programming Languages. ACM Computing Surveys 36(1), 2004. https://dl.acm.org/doi/10.1145/1013208.1013209
6. LLVM. ORCv2. https://llvm.org/docs/ORCv2.html (Apache-2.0 with LLVM exceptions)
7. Gray. DLL Hot Reloading in Theory and Practice. Our Machinery, 2017 (archive). https://ruby0x1.github.io/machinery_blog_archive/post/dll-hot-reloading-in-theory-and-practice/index.html
8. Our Machinery. The Machinery Book, Hot-reloading. https://books.ourmachinery.com/extending_the_machinery/hot-reloading.html
9. LLVM. Clang-Repl. https://clang.llvm.org/docs/ClangRepl.html (Apache-2.0 with LLVM exceptions)
10. Epic Games. Overview of State Tree in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-state-tree-in-unreal-engine
11. Grein. cr.h. https://github.com/fungos/cr (MIT)
12. Jack, Binks. RuntimeCompiledC++. https://github.com/RuntimeCompiledCPlusPlus/RuntimeCompiledCPlusPlus (zlib)
13. Molecular Matters. Live++ documentation. https://liveplusplus.tech/docs/documentation.html (commercial, ignored by ruling)
14. Kitsune (OOPSLA 2012), Ksplice (EuroSys 2009); see [research-tooling](../sources/research-tooling.md).
15. Colledanchise, Ögren. Behavior Trees in Robotics and AI: An Introduction. CRC Press, 2018. https://arxiv.org/abs/1709.00084
16. Iovino, Scukins, Styrud, Ögren, Smith. A Survey of Behavior Trees in Robotics and AI. arXiv 2005.05842, 2020. https://arxiv.org/abs/2005.05842
17. Isla. Handling Complexity in the Halo 2 AI. GDC 2005 (bibliographic).
18. Orkin. Three States and a Plan: The A.I. of F.E.A.R. GDC 2006. https://www.gamedevs.org/uploads/three-states-plan-ai-of-fear.pdf
19. Dill, Mark. Improving AI Decision Modeling Through Utility Theory. GDC 2010. https://www.gdcvault.com/play/1012410/Improving-AI-Decision-Modeling-Through
20. Lewis, Mark. Building a Better Centaur: AI at Massive Scale. GDC 2015. https://www.gdcvault.com/play/1021848/Building-a-Better-Centaur-AI
