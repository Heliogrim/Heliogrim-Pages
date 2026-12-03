# Research: Quality and Process

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/quality-and-process.md) and [work packages](../work/quality-and-process.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W62.1 to W62.3 (CI design, build/test workflows, nightly sanitizers, fuzzing, performance bands), W26.3 and W26.4 (harness in CI, shader performance adapter), W61.2 and W61.3 (scope tags, scene fixtures, loader fuzzing), W63.1 (`STANDARD.md`, `.clang-tidy`), and the open questions Q62.1 to Q62.3, Q63.1, Q63.2, Q26.1.

Skipped on purpose:

- W26.1 and W26.2 are closed: see [GPU test harness design](../../architecture/gpu-test-harness-design.md). The function tier compares against one contract per implementation; this page only covers what that design leaves open (image tier, metrics).
- W64 (documentation), W10 (build speed, modules) and W61.1 (bug ledger) are not research topics.
- Existing unverified claims from [research-editor-quality.md section 8](../sources/research-editor-quality.md) are reused and upgraded only where re-opened below. FLIP/SSIM papers, MISRA C++:2023 and lavapipe stay `listed` there.

Evidence key: `full` body read, `abstract` landing page or doc summary read, `listed` could not open. Docs pages were read through a summarising fetcher, so `full` is claimed only for the two small pages where the whole text came back.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Image comparison | FLIP (BSD-3) for image tier, threshold per test | SSIM as cheap secondary metric; mean plus max-error pairing | HDR-FLIP once HDR output is tested | Bit-exact pixel diff across GPUs |
| Performance regression | Median plus MAD/percentile bands with repeat runs (Q62.2 p95 10%); Mann-Whitney U for A/B | Change-point detection (E-Divisive) over nightly history | Hosted-runner noise calibration | Fixed absolute thresholds; single-run comparisons |
| Fuzzing | libFuzzer targets (`LLVMFuzzerTestOneInput`) as the portable lowest common denominator | FuzzTest typed domains on Linux; AFL++ as second engine; custom mutators for ASL/archive grammars | Centipede-in-FuzzTest on Windows; Jackalope | Waiting for libFuzzer features; AFL++ binary in shipped artefacts (AGPL) |
| Sanitizers | ASan on clang-cl (nightly, `/MD` or `/MT`); UBSan on clang-cl | UBSan trap mode in a Release job; TSan on a Linux job | LSan on Windows; MSan | TSan on Windows; MSVC `cl` as sanitizer vehicle for UBSan |
| Static analysis | clang-tidy (bugprone, cert, cppcoreguidelines, performance) with baseline | clang Static Analyzer via `clang-analyzer-*`; MSVC `/analyze` with Core Guidelines checker as second opinion | CodeQL C++ (licence and module support to confirm) | Paid analyzers (PVS-Studio, Coverity as product) |
| Coding standards | C++ Core Guidelines + CERT via clang-tidy | MISRA C++:2023 as reading list (Q63.1) | MISRA compliance claim, only if a hardened bundle is certified | AUTOSAR C++14 as a target; JSF AV |
| Test pyramid | Many fast unit/module tests, few scene, fewer GPU/workflow; scope tags per tier | Property-based tests on codecs next to fuzz targets | Determinism-hash tier (needs S59) | Pixel-golden end-to-end as the main safety net |

## Rendering regression testing (Serves: W26.3, W26.4, W61.2, Q26.1, Q62.1)

- FLIP is a perceptual difference evaluator for alternating images built for rendering; reference code is BSD 3-Clause (NVIDIA), with bundled tinyexr (BSD-3) and stb_image (MIT). It ships a single-header C++ implementation (`FLIP.h`, since v1.3) with a pure C++ backend and an optional CUDA backend, plus a Python tool; LDR and HDR variants. This fits "permissive only" and needs no GPU, so it runs on a hosted runner.
- The repository page says nothing about thresholds or aggregate values; those are the project's choice. That matches Q26.1 (threshold per test, global default): the metric gives an error map and a scalar, the test owns the tolerance.
- SSIM (Wang et al., IEEE TIP 2004) is a structural similarity index on luminance windows; it is cheap and ubiquitous but was designed for compression artefacts, not for rendered-image differences such as sparkle or edge shifts. `listed` here (IEEE page returned empty); treat as secondary.
- Cross-implementation reality: the harness design already ruled one contract per implementation, with epsilon and comparison kernels, instead of per-implementation goldens. That is the function tier. For an image tier (full frames), a perceptual metric with a per-test tolerance is the only practical option; bit-perfect only holds on one driver and one GPU (confirmed in the Heliogrim harness work by the owner, not re-measured here).
- Shipped-engine practice: Unity ships a Graphics Test Framework package with reference images per platform/API; its documentation pages that I could open (9.0 index) carried no comparison details, so metric and threshold handling stay `listed`. No GDC/SIGGRAPH Frostbite or Unreal talk on automated graphics tests could be opened; do not cite specifics.
- Owner ruling Q62.1 puts real-GPU image evidence on developer workstations attached to issues; only lavapipe-sized checks run in CI. That keeps FLIP use small: tiny framebuffers (64x64) in CI, large frames in the attached report.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [1] NVlabs/flip repository | 2020 to 2025, code, BSD-3 | abstract | Should | Permissive, header-only C++ path, CPU backend for runners |
| [2] Andersson et al., FLIP | 2020, PACMCGIT 3(2), HPG | listed (via [existing report](../sources/research-editor-quality.md)) | Should | Metric designed for rendered images; read the body before pinning thresholds |
| [3] Wang et al., SSIM | 2004, IEEE TIP 13(4) | listed | Can | Cheap second metric; weaker for rendering artefacts |
| [4] Unity Graphics Test Framework | package docs, 9.0 | listed | Revisit | Pattern (per-platform references) known, details not read; opening its manual is cheap |
| [5] Bit-exact comparison across drivers | n/a | not applicable | Ignore | Contradicts the harness design's single-contract ruling |

## Performance regression detection (Serves: W62.1, W62.3, W26.4, Q62.2)

- Noise handling first: repeat runs, report median and spread, never one sample. Google Benchmark's `compare.py` uses a Mann-Whitney U test (nonparametric, no normality assumption) and states it needs no fewer than 9 repetitions to be meaningful; it also warns that significance is not proof of a real change. Aggregates available: mean, median, stddev, cv. MIT/Apache-2.0 tooling (Google Benchmark is Apache-2.0).
- MongoDB's performance-CI team replaced threshold detectors and manual graph inspection with E-Divisive means change-point detection over the result history, then human triage; the abstract reports a dramatic drop in false positives but gives no numbers. Setup: their server benchmarks on dedicated, controlled hardware; transferable as a method, not as a number.
- Owner ruling Q62.2 is p95 within 10% of baseline, with three first scenarios. The evidence supports banding on a robust statistic from repeated runs; it does not say 10% is right. On GitHub-hosted runners (shared VMs, Q62.1) run-to-run noise is typically larger than on a dedicated box; this needs a one-off calibration, not a citation.
- Metered GPU and scheduler runs are S59 and use tolerance bands, not bit-equality (owner ruling above); consistent with the method here.
- Do not measure on Debug (owner rule in memory: RelWithDebInfo or Profiling builds).
- Shader timing (W26.4): the stable-comparison trick (timestamps between explicit full barriers) is already cited in the work page from the owner's thesis; no new external source was needed.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [6] Google Benchmark `compare.py` docs | tool docs, Apache-2.0 | full (tools.md) | Should | Standard A/B test, repetition guidance, aggregates |
| [7] Daly et al., Change Point Detection in Software Performance Testing | 2020, ICPE (arXiv 2003.00584) | abstract | Can | Fits nightly history; adds tooling cost over a plain band |
| [8] Percentile band against same-machine baseline (Q62.2) | ruling | n/a | Should | Matches evidence; calibrate width on the real runner |
| [9] Fixed absolute thresholds | n/a | n/a | Ignore | Machine-dependent; fail the 2020 MongoDB experience |

Pointers not opened (do not treat as evidence): Mytkowicz et al., "Producing wrong data without doing anything obviously wrong" (ASPLOS 2009, ACM 403); Kalibera and Jones, "Rigorous benchmarking in reasonable time" (ISMM 2013); DataStax Hunter (change-point tool built on the MongoDB approach).

## Fuzzing in C++ (Serves: W61.3, W62.3, W01.2 targets)

- libFuzzer is in-process, coverage-guided, Apache-2.0 with LLVM exception. The LLVM page states its original authors moved to Centipede; bug fixes continue but no major features. That is the "maintenance mode" note. Windows is supported but the page lists as unsupported: running without ASan, `/MD`, and `/INCREMENTAL` or `/DEBUG` links. `-fsanitize=fuzzer-no-link` plus `LLVMFuzzerRunDriver` lets code under test own `main`. Custom mutators are supported; structure-aware fuzzing is delegated to the Google guide (`listed`).
- Microsoft's ASan page recommends fuzzing "building with the libFuzzer wrapper" (Azure OneFuzz or local), and says `/fsanitize=address` works with `/MD`, `/MDd`, `/MT`, `/MTd`. The LLVM page's `/MD` restriction and the work page's note (`clang_rt.fuzzer_no_main_MD` exists in the MSVC runtime) are in tension; only a spike settles it (Gaps).
- Centipede: the standalone repository is archived (2023) and was merged into FuzzTest. FuzzTest is Apache-2.0 (rune files Lucent permissive, ANTLR files BSD-3), C++ only, Bazel or CMake, integrates with GoogleTest, offers typed "domains" for structure-aware inputs. It presents itself as the successor to libFuzzer-style targets; Windows support is not stated on the page.
- AFL++ (Fioraldi et al., WOOT 2020): community fuzzer integrating research; custom mutator API; the paper reports that each technique helps on some targets and hurts on others, so a second engine adds diversity. Licence (from the work page): `afl-fuzz` AGPL-3.0; use as a dev tool only.
- Evaluation caution (Klees et al., CCS 2018): in 32 fuzzing papers every evaluation had problems; do not trust "fuzzer X is better" claims, compare on your own loaders by coverage and found bugs over repeated runs.
- Structure-aware: for ASL and archive/structure readers, byte-level mutation spends most effort failing the header check. Cheap mitigations that need no new engine: a seed corpus of valid files, dictionaries for tokens, and a custom mutator that fixes checksums/lengths. Typed grammar domains (FuzzTest) cost target rewrites (W61.3 already notes this).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [10] LLVM libFuzzer docs | current, Apache-2.0 + LLVM exc. | abstract | Should | Targets portable to every other engine; maintenance mode is acceptable for stable loaders |
| [11] Microsoft ASan docs (fuzzing workflow) | 2026-07 | full | Should | Confirms ASan+libFuzzer is a supported MSVC workflow |
| [12] google/fuzztest | active, Apache-2.0 | abstract | Can | Typed domains; Windows status unconfirmed |
| [13] google/centipede | archived 2023 | abstract | Revisit | Consolidated into FuzzTest; revisit when Windows support is documented |
| [14] Fioraldi et al., AFL++ | 2020, WOOT | abstract | Can | Second engine on Linux; AGPL fuzzer binary, dev only |
| [15] Klees et al., Evaluating Fuzz Testing | 2018, CCS | abstract | Should | Method guard for any fuzzer comparison |
| [16] Jackalope, WinAFL, LibAFL, honggfuzz | n/a | listed (work page) | Revisit | Fallback if the `/MD` libFuzzer link fails |

## Sanitizers on clang-cl and Windows (Serves: W62.3, Q63.2)

- ASan: clang docs list Windows 8.1+ as supported, "functional and used by Chrome and Firefox" but "not as well supported as the other ports"; leak detection is Linux by default, macOS opt-in, "not yet supported on other platforms". Microsoft's page: x86 and x64 on Windows 10+, works with static and dynamic CRT, incompatible with edit-and-continue, incremental linking and `/RTC`; no PGO. Crash dumps via `ASAN_SAVE_DUMPS`. Microsoft lists thread, leak, memory, undefined and hwaddress as future asks, so these do not exist in `cl`.
- UBSan: the clang page lists Windows among supported OSes with no Windows-specific caveats. `-fsanitize-trap=all` removes the runtime dependency, and a minimal runtime exists for production-style builds (no vptr). Nuance: the `undefined` group excludes unsigned overflow, implicit conversions and `local-bounds`; those must be added by name.
- TSan: the clang page's platform list is Android, Darwin, FreeBSD, Linux, NetBSD; Windows is absent. Typical cost 5-15x time, 5-10x memory; all code (including libraries) must be instrumented. A fiber scheduler needs annotation (fiber switch support) or TSan will report false races; the page did not cover fibers, so that is open.
- Practical result: the Windows job runs ASan+UBSan; TSan only on a Linux job once a headless target links (S58), as the topic page already says. Hand-written Relacy and the TLA+ models cover the primitives (see verifying-concurrency in the workflow), TSan is the bridge for integration tests.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [17] clang AddressSanitizer docs | current | abstract | Should | Windows supported with caveats; no LSan off Linux |
| [11] Microsoft ASan docs | 2026-07 | full | Should | `/MD` and `/MT` both work; build flag incompatibilities listed |
| [18] clang UBSan docs | current | abstract | Should | Windows listed; trap mode usable in Release |
| [19] clang ThreadSanitizer docs | current | abstract | Can | Linux only; add a Linux job; fiber annotation unverified |
| [20] Serebryany et al., AddressSanitizer | 2012, USENIX ATC | listed (cited by [11]) | Ignore | Background only |

## Static analysis (Serves: W62.2, W63.1, Q62.3)

- clang-tidy groups relevant to Heliogrim: `bugprone-`, `cert-`, `cppcoreguidelines-` (for example `owning-memory`, `pro-type-reinterpret-cast`), `performance-`. There is no `misra-*` module in the documented list. clang-tidy also runs Static Analyzer checks as `clang-analyzer-*`. `run-clang-tidy` parallelises over `compile_commands.json`; `clang-tidy-diff.py` limits reports to changed lines but still analyses whole files. `HeaderFilterRegex` controls which headers report.
- MSVC `/analyze` finds buffer overruns, uninitialised memory, null derefs, leaks and can run the C++ Core Guidelines checker; works with any build system including CMake; SAL annotations improve accuracy. The page is generic (last modified 2025); it does not say how well it handles C++23 modules or clang-cl projects. Treat as a second opinion on the MSVC-cl alternative build only.
- CodeQL C/C++ is in GitHub code scanning; queries are open source. The page opened gave no pricing or licence terms; whether it is free for this repository depends on repository visibility and GitHub terms (not verified here, general knowledge only). Owner ruling Q62.3 already lists it, so confirm terms in W62.1 before relying on it.
- Open practical issue: clang-tidy on a tree built as C++ named modules (clang-cl, per project CLAUDE.md). Behaviour with module BMIs depends on the clang version and the compile database; not covered by any page opened. Needs a spike.
- Baselines: a gate that blocks on all pre-existing findings is unusable; the topic page already plans changed-file runs. `clang-tidy-diff` or a stored baseline are the two ways; no external study opened on which works better.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [21] clang-tidy documentation | current | abstract | Should | Check families map to ruling Q62.3 and S63 text |
| [22] Microsoft C++ code analysis overview | 2025 | full | Can | `/analyze` plus Core Guidelines checker, second opinion |
| [23] GitHub CodeQL docs | current | abstract | Revisit | Licence and C++ build mode unverified; trigger: W62.1 CI design |
| PVS-Studio, Coverity as products | n/a | listed | Ignore | Paid; owner rule and Q62.3 |

## Coding standards evidence (Serves: W63.1, Q63.1, Q63.2)

- MISRA C++:2023 (Oct 2023, 179 guidelines, C++17 basis, merge of MISRA C++:2008 and AUTOSAR C++14) is paid documentation; the MISRA page returned 404 and the existing report holds it as `[S]`, so `listed`. It targets C++17, not C++23: compliance claims would be partial on this code base.
- No clang-tidy `misra-*` checks exist in the documented list, so enforcement needs a commercial tool (paid, ruled out by owner) or manual review. That alone argues for the reading-list ruling (Q63.1).
- CERT C++ is security-focused and partly encoded in `cert-*` checks; the C++ Core Guidelines are the modern, tool-supported set (`cppcoreguidelines-*`, GSL). Both are free and checkable on every PR.
- Blanket MISRA/AUTOSAR bans (exceptions, dynamic memory, recursion) conflict with an engine with Q63.2 allowing exceptions only in editor tooling; the useful parts are ownership, cast discipline, bounded arithmetic and checked access at trust boundaries, which are the same hardened bundles listed in S63.
- AUTOSAR C++14 is superseded by the MISRA C++:2023 merge and lacks C++17+ features; JSF AV is C++03 era (Lockheed Martin 2005).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [24] MISRA C++:2023 | 2023, MISRA Consortium | listed | Can | Reading list for hardened bundles (Q63.1) |
| [25] C++ Core Guidelines | Stroustrup, Sutter; modified 2026-06 | abstract (existing report) | Should | Free, tool-supported, modern |
| [26] SEI CERT C++ | CMU SEI | listed | Should | Via `cert-*` checks, security-relevant subset |
| AUTOSAR C++14 | 2019 | listed | Ignore | Superseded by MISRA 2023 |
| JSF AV C++ | 2005 | listed | Ignore | C++03 era |

## Test pyramid for engines (Serves: W61.2, W62.2, W26.3)

- Evidence is thin: no peer-reviewed engine-specific study was opened, and no talk transcripts (GDC, Unreal, Unity) could be read. The pattern below follows from the tooling facts above, not from a cited study.
- Tiers that the evidence above supports: unit and module (milliseconds, per commit); function-tier GPU (about 1 s per test, 30 s per bundle per the harness design, headless lavapipe); image tier (FLIP, small frames in CI); scene fixtures with state hash (needs S59); workflow fixtures (editor via action log); fuzz and sanitizer jobs nightly.
- Scope tags `unit`, `module`, `scene`, `gpu`, `workflow` in the topic page match this; CI cost per tier drives where each runs (hosted runner: unit, module, small gpu; workstation evidence: large gpu, performance).
- Existing facts: 28 test executables, about 600 tests, 25 logged production bugs (work page); the cheapest quality gain is still the bug ledger (W61.1), not a new tier.
- The existing research on test automation for engines is in [research-editor-quality.md section 5](../sources/research-editor-quality.md); not repeated.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [27] Existing section 5 and 8 reports | 2026-11 | abstract | Can | Reuse; unverified claims flagged there |
| Test pyramid as a pattern | n/a | listed | Can | Common practice, no engine-specific measurement found |
| E2E pixel golden as main net | n/a | n/a | Ignore | Slow, driver-dependent, hard to triage |

## Tension with rulings

- Q62.1 (no GPU runner) with a nightly perf and sanitizer set: consistent, because performance evidence is workstation-produced and attached. The risk is that "performance regresses and blocks with numbers in the log" (W62.3 done-when) cannot gate on hosted-runner numbers unless noise is calibrated first. Not a flip, a sequencing note.
- Q62.3 lists CodeQL: licence terms for this repository were not verifiable from the opened page. Owner's "no licensed/paid software" rule applies; confirm in W62.1.
- W61.3's desk study (libFuzzer via the `/MD` runtime) conflicts with the LLVM docs line that `/MD` is unsupported; the Microsoft page says ASan works with `/MD`. Unresolved without the spike.

## Gaps

- No spike has verified libFuzzer under clang-cl `/MD` with a growing `cov:`/`ft:`; the MSVC and LLVM docs disagree on the supported configuration.
- clang-tidy and clang-analyzer behaviour on named-module sources (clang-cl) is unverified; needs a trial on one bundle.
- Noise level of GitHub-hosted runners for the three scenarios (transform update, 1,000-request IO, scheduler fan-out): measure before fixing any band; the p95 10% in Q62.2 is a starting point.
- Body of FLIP paper, SSIM paper, MISRA C++:2023 and Unity's comparison docs not read; Frostbite/Unreal graphics-test talks not found. Next candidates: HPG 2020 FLIP PDF, Unity's graphics test manual.
- TSan with fibers (stack switching) not covered by any page opened; needs a Linux spike or fibre annotations.
- Hunter (DataStax) paper and Mytkowicz/Kalibera papers are pointers only.

## Sources

1. NVIDIA. FLIP (LDR-FLIP, HDR-FLIP). GitHub repository, 2020 to 2025. https://github.com/NVlabs/flip (BSD 3-Clause; tinyexr BSD-3, stb_image MIT)
2. Andersson, Nilsson, Akenine-Moller, Oskarsson, Astrom, Fairchild. FLIP: A Difference Evaluator for Alternating Images. PACMCGIT 3(2), HPG 2020. DOI 10.1145/3406183
3. Wang, Bovik, Sheikh, Simoncelli. Image Quality Assessment: From Error Visibility to Structural Similarity. IEEE TIP 13(4), 2004. https://ieeexplore.ieee.org/document/1284395
4. Unity. Graphics Test Framework package docs. https://docs.unity3d.com/Packages/com.unity.testframework.graphics@9.0/index.html
5. (number not used)
6. Google. Benchmark tools: compare.py. https://github.com/google/benchmark (Apache-2.0)
7. Daly, Brown, Ingo, O'Leary, Bradford. Change Point Detection in Software Performance Testing. ICPE 2020. https://arxiv.org/abs/2003.00584
8. Owner ruling Q62.2 (work page).
9. (number not used)
10. LLVM Project. libFuzzer. https://llvm.org/docs/LibFuzzer.html (Apache-2.0 with LLVM exception)
11. Microsoft. AddressSanitizer (MSVC). https://learn.microsoft.com/en-us/cpp/sanitizers/asan?view=msvc-170
12. Google. FuzzTest. https://github.com/google/fuzztest (Apache-2.0)
13. Google. Centipede (archived 2023, merged into FuzzTest). https://github.com/google/centipede
14. Fioraldi, Maier, Eissfeldt, Heuse. AFL++: Combining Incremental Steps of Fuzzing Research. WOOT 2020. https://www.usenix.org/conference/woot20/presentation/fioraldi (afl-fuzz AGPL-3.0 per work page)
15. Klees, Ruef, Cooper, Wei, Hicks. Evaluating Fuzz Testing. CCS 2018. https://arxiv.org/abs/1808.09700
16. Jackalope, WinAFL, LibAFL, honggfuzz: named in the work page, not opened.
17. LLVM. AddressSanitizer. https://clang.llvm.org/docs/AddressSanitizer.html
18. LLVM. UndefinedBehaviorSanitizer. https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html
19. LLVM. ThreadSanitizer. https://clang.llvm.org/docs/ThreadSanitizer.html
20. Serebryany, Bruening, Potapenko, Vyukov. AddressSanitizer: A Fast Address Sanity Checker. USENIX ATC 2012 (cited by [11]).
21. LLVM. clang-tidy. https://clang.llvm.org/extra/clang-tidy/
22. Microsoft. Code analysis for C/C++ overview. https://learn.microsoft.com/en-us/cpp/code-quality/code-analysis-for-c-cpp-overview?view=msvc-170
23. GitHub. About code scanning with CodeQL. https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql
24. MISRA Consortium. MISRA C++:2023. https://misra.org.uk/ (paid)
25. Stroustrup, Sutter (eds). C++ Core Guidelines. https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines
26. SEI CERT C++ Coding Standard. Carnegie Mellon SEI.
27. [Research: UI, editor, tooling, quality, sections 5 and 8](../sources/research-editor-quality.md)
