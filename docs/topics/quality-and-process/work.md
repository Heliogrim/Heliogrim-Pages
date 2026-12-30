# Work: Quality and Process

**Systems** S10, S26, S61, S62, S63, S64 · **Issues** [#75](https://github.com/Heliogrim/Heliogrim-Engine/issues/75), [#106](https://github.com/Heliogrim/Heliogrim-Engine/issues/106), [#141](https://github.com/Heliogrim/Heliogrim-Engine/issues/141), [#142](https://github.com/Heliogrim/Heliogrim-Engine/issues/142), [#143](https://github.com/Heliogrim/Heliogrim-Engine/issues/143), [#144](https://github.com/Heliogrim/Heliogrim-Engine/issues/144), [#38](https://github.com/Heliogrim/Heliogrim-Engine/issues/38) · **Track** F · **Milestone** M1 onward
**Status**: <span class="hg-status summary">plan</span>. Work breakdown for [Quality and process](index.md).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).

## Cross-reference

| Existing page | What it already settles | Still open or in tension |
|---|---|---|
| [Code documentation exploration](../../architecture/code-documentation.md) | `clang-doc` spike proposed; no annotations in the engine | Spike not run (W64.1) |
| [Systems template](../../systems/template.md) | Shape of a system page with a verified commit | Each shipped system adds one (W64.3) |
| GPU harness design (approved October 2026, session notes; not on this site) | One device per test, validation layer as leak check | Needs a page before implementation (W26.1 writes it from the notes) |
| Test notes 2026-10 (engine checkout, untracked) | 25 logged production bugs; 12 fixed, 2 not bugs (ledger in W61.1, 2026-11-13) | 11 still open or partly open, none filed as issues yet (W61.1) |
| C++ modules analysis (session note 2026-11-07, not on this site) | Per-bundle modules estimated at 4 to 8 person-months; a 49-bundle header SCC blocks per-bundle modules; PCH untried | W10.1 starts with header diet and PCH, not modules; W10.2 records the analysis on this site |
| Compile-time trace 2026-11-07 (#75) | Parsing 94%; `vkinc.hpp`, `Path.hpp`, `<chrono>` top | Baseline for W10.1 |

## Architecture

- Not a runtime system. Artefacts: `STANDARD.md`, `.clang-tidy`, PR template, CI workflows, `Engine.Graphics.Test.Harness` (new test-support bundle), test scope tags, docs reference generation.
- **Provides**: gates every other work chunk relies on; the GPU harness is the acceptance tool for track B.
- **Consumes**: S58 null device and Linux target for TSan (later); S59 state hash for scene fixtures; S45 and S39 for workflow fixtures.

## Code design

| Artefact | Contract |
|---|---|
| `STANDARD.md` | Ownership (`ptr<T>`, `Rc`, `Arci`, `ref<const T>`), error model (`Result<T, Diagnostic>` at boundaries), threading model (fiber-callable, affine-only, any), forbidden constructs, determinism rules for simulation bundles, contract-comment block (Purpose, Ownership, Thread context, Failure). |
| `.clang-tidy` | `bugprone-*`, `cert-*`, `cppcoreguidelines-owning-memory`, `performance-*`; baseline file so existing violations do not block; a project check for `ptr<T>` discipline later. |
| `GpuTestFixture` | gtest fixture: creates a device (lavapipe in CI, real GPU locally), compiles an ASL effect through `Accel.Compile`, renders to a 64x64 target, reads back, compares with FLIP against `goldens/<implementation>/<test>.png`; validation layer messages fail the test. |
| Test scope tags | gtest name prefixes or labels `unit`, `module`, `scene`, `gpu`, `workflow`; CTest labels map to CI jobs. |
| `SceneFixture` | Headless world, fixed asset set, fixed step, state hash per tick (needs S59 hash function and S58 null device). |
| CI workflows | `build-test.yml` (clang-cl Debug + RelWithDebInfo, unit + module), `nightly.yml` (ASan+UBSan, libFuzzer per loader, gpu goldens on lavapipe, performance bands), `tidy.yml` (changed files against baseline), `docs.yml` (reference generation to Pages). |
| Performance bands | Percentile comparison against a same-machine baseline stored per runner class; band width from Q62.2. |

## Work chunks

### W63.1 Write `STANDARD.md` and `.clang-tidy` baseline · design+plan · in review (design and plan written 2026-12-03, waiting for owner acceptance)

- **Goal**: the written standard, the clang-tidy profile with a baseline, the PR template checklist.
- **Inputs**: `STYLE.md`, test notes, MISRA C++:2023 and Core Guidelines as reading lists, the ownership rules recorded in memory (explicit const on handled types, `Opt` semantics).
- **Output**: draft `STANDARD.md` and `.clang-tidy` in the engine checkout on a branch (text only, no code changes); a short decision page `architecture/coding-standard-design.md` listing the rules and their rationale.
- **Questions**: Q63.1, Q63.2.
- **Result**: [coding standard design](coding-standard-design.md); local branch `docs/coding-standard` (`STANDARD.md` with 39 rules, extended `.clang-tidy`, PR template, `ci/tidy-baseline.txt` with 5 555 findings; test bundles partly covered (447 lines), 264 test TUs missing); W63.2 plan untracked in the engine checkout (`docs/superpowers/plans/2026-12-03-coding-standard.md`). Open owner questions Q-012, Q-013, Q-014.

### W63.2 Contract comments on L1 and L2 public types · execute · after W63.1

- **Done when**: every public type in `Engine.Common`, `Engine.Scheduler`, `Engine.Serialization`, `Engine.Storage.*` has the contract block; clang-tidy passes on those bundles without baseline entries.
- **Left for later** (#143): contract blocks on every other public type (W63.2 covers four bundle groups only).
- **Proposed later chunk** (not numbered; the owner has not made it): hardened-bundle review of `Engine.Resource.Archive`, `Engine.Accel.Lang` and `Engine.Network` (#143 Done-when (c)). Neither W63.1 nor W63.2 covers it.

### W63.3 CLI foundation and tool layout · design+execute · done (PR [#562](https://github.com/Heliogrim/Heliogrim-Engine/pull/562), merged 2026-12-26; #428 is the issue)

- **Goal**: `Engine.Cli` (typed, bounded argument parsing), one CMake helper and layout for tool executables; the trace tool and the editor's `--trace` use it.
- **Result**: [CLI foundation design](cli-design.md).

### W63.4 Source linter · design+execute · in review ([design](source-linter-design.md) written 2026-12-26, waiting for owner acceptance; prototype in draft PR [#563](https://github.com/Heliogrim/Heliogrim-Engine/pull/563))

- **Goal**: a tool that checks our own source rules deterministically and exits with 1 on a violation. It covers what clang-tidy cannot see or express (comments, file layout, include and import order, module and bundle rules); syntax-tree rules stay with W63.1.
- **Inputs**: [CLI foundation](cli-design.md); `tools/check-branch.ps1`, `tools/format-includes.ps1`; the issue draft waits for the owner to submit it.
- **Output**: design first (rule list, handling of existing violations), then the tool.

### W62.1 CI design · design+plan · in review (design and plan written 2026-12-03, waiting for owner acceptance; #38 is the issue)

- **Goal**: job matrix, caching (sccache, asset cache), runner class, nightly layout, how bands are stored, the workstation evidence report format and its validation job (Q62.1).
- **Output**: `architecture/ci-design.md`; plan with the workflow files.
- **Questions**: Q62.1, Q62.2, Q62.3.
- **Result (2026-12-03)**: [CI design](ci-design.md). Runner classes as named labels (`hostedWin`, `hostedLinux`, `workstation`, reserved `selfHosted`); `build-test.yml` with one always-run `gate` job, `tidy.yml` building only the changed objects before clang-tidy against a line-free multiset baseline, `nightly.yml` (sanitize, fuzz, gpu on lavapipe, perf, msvc-check, codeql, clean build time), `docs.yml`, and a fifth `evidence.yml` that validates `hg-evidence` YAML blocks posted on issues. Performance: the same-machine baseline on hosted runners is an in-job interleaved A/B against a stored `baselineCommit`, with A/A calibration deciding per scenario whether it gates (`ci/perf/<runnerClass>.yaml`). Five spikes (toolchain, sccache on modules (since answered, see [compiler cache](../../guides/compiler-cache.md)), clang-tidy on modules, CodeQL, lavapipe). Open for the owner: Q-003 (#38 self-hosted servers), Q-A fuzz reproducer transport (no public upload meanwhile, ADR-0014), Q-B docs publishing (pull model, no secret), Q-C the A/B reading of the band rule. Plan untracked in the engine checkout: `docs/superpowers/plans/2026-12-03-ci.md`.

### W62.2 Implement build and test workflows · execute · after W62.1

- **Done when**: a PR builds editor and all tests on clang-cl and runs `unit` and `module`; tidy on changed files blocks on a violation.

### W62.3 Nightly sanitizers, fuzzing, performance bands · execute · after W62.2, W26.3 (for gpu job)

- **Done when**: nightly runs ASan+UBSan over all tests, libFuzzer over every loader for a fixed budget, and a performance scenario regresses and blocks with numbers in the log.

### W26.1 GPU harness design page · design · done (design and W26.2 plan accepted by the owner 2026-11-15)

- **Goal**: write the approved October design down (device per test, validation as leak check, FLIP comparison, per-implementation goldens, lavapipe in CI).
- **Result (2026-11-14)**: [GPU test harness design](gpu-test-harness-design.md), from an owner conversation. It replaces the October spec. The function tier comes first; one contract for every implementation (no baselines per implementation); epsilon or comparison kernels; a report independent of gtest; shared shader functions may be included; target 1 s per test and 30 s per bundle. Q26.1: per test, with a global default. W26.4 and the shared probe mechanism split out.
- **Result (2026-11-15)**: W26.2 plan, seven tasks (contracts, report with previous-run store, headless device and fixture, float target and readback, function tier entry point, `shared/pbr.asl` tests with the included-bindings check, timing). Untracked in the engine checkout: `docs/superpowers/plans/2026-11-15-gpu-function-harness.md`. Code checks for the design's open points: slicing drops unused `@input` bindings only when the spec names its target symbols, so the harness names `color` (`TmpBrdfLutPass` names none and keeps all); `shared/pbr.asl` declares no bindings; headless keeps the instance and device extension lists unchanged and only adds a selection branch that checks features and the float format, honours `HELIOGRIM_TEST_GPU`, and throws. The October triangle, depth and stencil checks are left out of W26.2.
- **Output**: `architecture/gpu-test-harness-design.md`; plan.
- **Questions**: Q26.1.

### W26.2 Implement the harness and the five baseline shader tests · execute · done (PR [#193](https://github.com/Heliogrim/Heliogrim-Engine/pull/193) merged 2026-11-16, on `master`; part of [#106](https://github.com/Heliogrim/Heliogrim-Engine/issues/106))

- **Done when** (rescoped 2026-11-14, see the design section 7): the function tier runs a first set of shading-function tests (a BRDF term at least) against contracts, and the report shows the result, both diffs and the failing inputs. The October triangle, depth and stencil checks are included if they fit.
- **Result (2026-11-15)**: plan executed off `feat/wip` (`bbad4781`) in ten signed commits (head `af48c2d9`) on `feat/gpu-function-harness` (worktree `Heliogrim-CLion-wt/gpu-function-harness`), after the owner accepted the design and plan. New bundle `Engine.Graphics.Gpu.Test` (excluded from `Heliogrim-AllTests`, ctest label `gpu`): contracts (epsilon, relative, monotonic, slope, custom kernels), a YAML report with the previous passing run, a headless device per test with the validation layer as leak check, an RGBA32F target with readback, and `runFunction`. `shared/pbr.asl` checks pass for `ndfGgx`, `geoSchlickSmith`, `fresnelSchlick` and `disneyDiffuse` against CPU references from the cited papers (max error 3.6e-6 relative for GGX, 6e-8 absolute for the rest), and a changed exponent fails with its texels and inputs listed. Production change: `Application::setup(bool headless_ = false)`, a headless branch in `Device::setup()` that checks features and the float format, honours `HELIOGRIM_TEST_GPU` and throws `no GPU with these capabilities found`, and `Graphics::setupHeadless`/`destroyHeadless`. Timing (Debug, RX 9070 XT): function tests 540-940 ms, bundle 5.8 s for 32 tests (33 after the review fixes). `/review-branch` ran; its fixes are one extra commit on top, not folded into the original commits.
- **Result (2026-11-16)**: a second fix wave (no throwing wait in teardown destructors, device rollback releases queues and allocator first, the extra device holders were its own queues and allocator) and a second `/review-branch`, whose accepted findings were fixed. All fixes are folded into their original commits: nine signed commits, head `c2c7ac87`, not pushed. Gpu.Test 33/33. Filed: [#192](https://github.com/Heliogrim/Heliogrim-Engine/issues/192) included `@input` bindings are not sliced (design 6.1), [#191](https://github.com/Heliogrim/Heliogrim-Engine/issues/191) compiler-stage diagnostics reach only the log.
- **PR (2026-11-16)**: rebased onto `feat/wip` `172c9dc9` (W05.4 lowercased the ASL messages; the include-guard test now matches `unknown include '<name>'`), nine signed commits, head `b219aaaa`, pushed as `feat/gpu-function-harness` and opened as [#193](https://github.com/Heliogrim/Heliogrim-Engine/pull/193). Gpu.Test 33/33, Graphics.Test 9/9. The owner's style and order wave (member and definition order, call-argument layout, guard blank lines, unused includes) is folded into the same nine commits, head `04b5b2d9`.
- **Merged (2026-11-16)**: #193 landed on `feat/wip` as a linear rebase, `2f5ed5c6..a7252c7f`.
- **System page**: [GPU test harness](../../systems/gpu-test-harness/index.md)
- **Open for the owner**: (1) the GPU tests need the validation layer and debug utils, which `Application` enables only in Debug, so the bundle fails in Release; (2) `Heliogrim-Editor` does not build on `feat/wip` (`EditorInit.cpp:40`, `initDefaultUi` undeclared); the owner runs the editor and fixes it centrally, until then the production device path is unchecked in the editor; (3) the deferred review items in the untracked `docs/superpowers/reviews/2026-11-1{5,6}-feat-gpu-function-harness.md` (in the worktree); (4) the design's 6.2 builder's calls; (5) follow-ups [#191](https://github.com/Heliogrim/Heliogrim-Engine/issues/191) and [#192](https://github.com/Heliogrim/Heliogrim-Engine/issues/192).

### W26.3 Harness in CI on lavapipe · execute · after W26.2, W62.2

- **Done when**: the five tests pass in CI with lavapipe goldens.

### W26.4 Shader performance analysis adapter · design+plan+execute · in review (design written 2026-12-03, waiting for owner acceptance; added 2026-11-14)

- **Goal**: measure and optimise shader implementations, for example new shading functions written for materials, on the dispatches the harness already describes. Mainly a tool for the editor, not a gtest check. It needs GPU timing queries, readback, and pipeline state and ISA statistics from the driver (owner, 2026-11-14, split out of W26.1 to keep that scope small).
- **Inputs**: the GPU harness design (W26.1): a test describes its dispatch, so timing can later wrap the same dispatch without rewriting the test. The Q11.3 measurement rule: own shader optimisations need numbers first.
- **Open**: which driver interfaces provide the statistics (for example `VK_KHR_pipeline_executable_properties`, vendor tools), where the editor shows results, and how measurements stay stable enough to compare. One way to make comparisons stable: timestamps between explicit full barriers, as in the [owner's thesis](../../sources/research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan) §10.1.
- **Result (2026-12-03)**: [shader performance adapter design](shader-perf-adapter-design.md), a page of its own because the accepted harness design lists W26.4 as a separate work package. The adapter takes the same `FunctionTestDesc` after its contract passed, splits `FunctionTier.cpp` into prepare and record steps, and records through `RenderCommandBuffer`: full barriers, timestamps around a render pass of `k` repeated draws, a null-shader baseline, median, MAD, min and p95 with the device, driver, build and commit identity stored. Pipeline statistics queries and `VK_KHR_pipeline_executable_properties` sit behind default-off headless parameters; results go to `<test>.perf.yaml` beside the report. Not a CI gate; lavapipe runs only the timing-free checks. Conflicts: the validation layer is on only in Debug while perf numbers come only from optimised builds; #106 lists performance capture as left for later; Q11.3 names RGP captures. Open for the owner: owner calls 1 to 21 (section 12, after fix round 1), 9 open checks. Plan: `docs/superpowers/plans/2026-12-03-shader-perf-adapter.md` in the engine checkout (untracked), 13 tasks (0 to 12).
- **Moved (2026-12-20)**: GPU timestamp pool and the reset and write commands moved to W15.10 (OC-P5, 2026-12-20); the adapter reuses them.
- **Note (owner, 2026-12-20)**: the Dev-only GPU timestamp query was taken from this row's scope into the W15.2 chunks (OC-P5 of the W15.2 plan): W15.10 builds it through `RenderCommandBuffer` as this adapter will use it, so this row reuses it and no second mechanism appears ([W15.10](../render-graph-gpu-driven/work.md)).

### W61.1 Logged bugs to issues and fixes · execute · in progress (12 of 25 fixed, 2 not bugs; no issues filed yet, checked 2026-11-13)

- **Goal**: convert the 25 logged bugs in the test notes into issues; fix the cheap ones as atomic commits with tests.
- **Done when**: every logged bug that is still open has an issue; fixed ones are closed by commits with tests.
- **Ledger** (checked against `master` `8a10aa05` on 2026-11-13; numbers are the test-note numbers; "unverified" means read, not compiled):

| # | Bug | State | Evidence |
|---|---|---|---|
| L1 | Murmur3 `x86_32` read blocks out of bounds | fixed | `670ea60b`, `Murmur3.x86_32CanonicalVectors` enabled |
| L2 | `Engine.Common/{Collection/,}RingBuffer.hpp` do not compile, included nowhere | open | delete both; the live ring buffer is `Engine.Async/Collection/RingBuffer.hpp` |
| L3 | `Integral128.hpp` specialises `std::is_integral` and `std::is_unsigned` (clang error), unused | open | delete or drop the `std` specialisations |
| L4 | `Subject<T&>::peek()` returns a reference to the stored pointer | open | `Editor.UI.Rx/Subject.hpp:49` |
| L5 | `SpinLock::unlock` keeps `_owns` set | fixed | `26801cbc` |
| L6 | `Pool::destroy` dangling instance; `Pool` members that do not compile when instantiated | destroy fixed (`07093ade`), compile part unverified | `Storage.hpp` now includes `<algorithm>` |
| L7 | `Rci` copy-assign does not compile | open | `RefCountedIntrusive.hpp:139` assigns an `mpt`, whose copy-assign is deleted |
| L8 | `Modules::removeSubModule` always false; cycle check only direct | removal fixed (`eb9fd996`); transitive cycle open | `DISABLED_TransitiveOrderCycleIsRejected` |
| L9 | Flex `padding.z`, single-child space-between, X grow uses `max` where Y uses `min` | padding and space-between fixed (`0dff2f56`); grow asymmetry open | `Engine.Reflow/Algorithm/Flex.hpp:224` vs `:238` |
| L10 | `AssetRegistry::getAssetByGuid` crashes on an unknown guid | not a bug | by contract; `findAssetByGuid` is the safe call |
| L11 | `Representation` copy asserts `mainEntry == nullptr`, deep copy TODO | symbol names fixed (`33120f62`); deep copy open | `Engine.Accel.Lang/Representation.cpp:15-27` |
| L12 | `ActionLog::reapply` can never yield | fixed | 2026-10-27 batch |
| L13 | `ActionManager::reapply` inverted null check | fixed | 2026-10-27 batch |
| L14 | `setRelativeLocationAndRotator` drops location for children | fixed | contract documented (universe-space pose) |
| L15 | `Guid` ordering dereferences bytes as a pointer | fixed | `91f5ced0` |
| L16 | `Bounding::intersectsAaBb(point)` unsatisfiable | fixed | 2026-10-27 batch |
| L17 | Bounding sphere tests use `r1²+r2²` | fixed | 2026-10-27 batch |
| L18 | `Bounding(center, extent)` leaves `extentLength` 0 | fixed | 2026-10-27 batch |
| L19 | `Rotator` roll, `inversed()`, quaternion round trip | fixed | 2026-10-27 batch |
| L20 | `InlineAutoArray::erase` does not compile, corrupts data | fixed | 2026-10-27 batch |
| L21 | `CompositePipeline::registerStage` appends before duplicate check | not a bug | dedup lives elsewhere |
| L22 | `TypedMetaClass::inherits` misses grand-bases | open | `DISABLED_ThreeLevelTransitiveInherit` |
| L23 | `StructSlot::hasRecordSlot("")` true on an empty struct | open | `DISABLED_EmptyStructRejectsEmptyIdentifier` |
| L24 | `InputVec<T>::prepare()` does not compile; `uikit::Text` crashes without a font | Text fixed (`1f573e48`); `InputVec` open | `make_sptr<InputFloat>()` has no default constructor (`InputVec.hpp:70`) |
| L25 | `Arci` concurrent copy and move-assign on one slot | fixed | split-count protocol `c7278feb` on `master`; #77 open for the weak-memory check |

- **Open bug issues in the tracker** (synced 2026-11-13; none of them came from the test notes), each owned by the work page of its system:

| Issue | Bug | System, page |
|---|---|---|
| [#24](https://github.com/Heliogrim/Heliogrim-Engine/issues/24) | Shader read fails on a local URL | S03, [storage](../storage-streaming/work.md); fixed in PR #169 (`929c763b`), closes when it lands |
| [#44](https://github.com/Heliogrim/Heliogrim-Engine/issues/44) | Missing style or re-render with a hover layer over the viewport | S42, [vector UI](../vector-ui-uikit/work.md) |
| [#148](https://github.com/Heliogrim/Heliogrim-Engine/issues/148) | GLSL emission: user names collide with keywords and generated identifiers | S11, [accel](../accel-lang/work.md) W11.0 |
| [#154](https://github.com/Heliogrim/Heliogrim-Engine/issues/154) | `Resource<T>` never releases its owned value (body empty) | S03, [storage](../storage-streaming/work.md) |
| [#158](https://github.com/Heliogrim/Heliogrim-Engine/issues/158), [#160](https://github.com/Heliogrim/Heliogrim-Engine/issues/160), [#161](https://github.com/Heliogrim/Heliogrim-Engine/issues/161), [#162](https://github.com/Heliogrim/Heliogrim-Engine/issues/162) | Editor stop ordering: universes torn down while the pipeline ticks; Input destroyed before the platform thread stops; stop waits silently on a file dialog; stop during drag start hangs | S02, [concurrency](../concurrency-fibers/work.md) (stop sequence proposal #150) |
| [#163](https://github.com/Heliogrim/Heliogrim-Engine/issues/163) | Editor exit hits a debug breakpoint after 36 shader modules are destroyed late | S12, [accel](../accel-lang/work.md) |
| [#166](https://github.com/Heliogrim/Heliogrim-Engine/issues/166) | Nested storage call on the same primary can deadlock | S03, [storage](../storage-streaming/work.md) |
| [#170](https://github.com/Heliogrim/Heliogrim-Engine/issues/170) | `CompileMap`/`CompileHashMap::find` reports missing keys as found above 56 entries | S09, [serialisation and reflection](../serialization-and-reflection/work.md) |
| [#171](https://github.com/Heliogrim/Heliogrim-Engine/issues/171) | `Path::name()` truncates wide characters, can produce separators | S03, [storage](../storage-streaming/work.md) |
| [#174](https://github.com/Heliogrim/Heliogrim-Engine/issues/174) | `Signal` destroy rule lets a waiter free it while another is inside `wait()` | S02, [concurrency](../concurrency-fibers/work.md) |

- **Next**: file issues for the open L rows (L2 and L3 can be one "delete dead headers" issue), then fix the cheap ones: L2, L3, L9 grow, L22, L23, L8 cycle.

### W61.2 Scope tags and scene fixtures · design+plan · after W59 hash, W58 null device (design can start now)

- **Output**: section in `ci-design.md`; plan for tagging the 28 test executables and the first scene fixture.

### W61.3 Loader fuzzing targets · execute · after W62.2

- **Done when**: libFuzzer targets exist for the package reader, archive reader, structure reader, ASL front end, image and audio importers.
- **Fuzzer choice** (desk study 2026-11-24, untested): W01.2 ships `LLVMFuzzerTestOneInput` targets in `Heliogrim.Fuzz`, run on Windows by an in-tree mutation driver under ASan without coverage guidance, because clang-cl's bundled libFuzzer needs `/MT` and the ASan build is `/MD`.
  - Windows now: libFuzzer through the `/MD` runtime that MSVC ships (`clang_rt.fuzzer_no_main_MD-x86_64.lib`, compile with `-fsanitize=fuzzer-no-link`). It reuses the targets as they are. A spike must confirm that clang 22 objects link against it and that coverage (`cov:`/`ft:`) grows. Fallback: Jackalope (TinyInst, CRT-independent).
  - Linux CI later: libFuzzer + ASan on the same targets (ClusterFuzzLite), AFL++ as a second engine. google/fuzztest only for typed property fuzzing; it is Linux-only and needs rewritten targets.
  - Licences: libFuzzer Apache-2.0 with LLVM exception; fuzztest Apache-2.0; Jackalope, WinAFL, LibAFL, honggfuzz permissive. AFL++ `afl-fuzz` is AGPL-3.0 (its target runtime is Apache-2.0); a dev tool only, never shipped.

### W64.1 Run the `clang-doc` spike · explore · in review

- **Goal**: generate a reference for two bundles with `clang-doc` on clang-cl 22; judge output quality, build time and site integration; compare with Doxygen plus a theme only if `clang-doc` fails.
- **Output**: results in `architecture/code-documentation.md`; recommendation.
- **Questions**: Q64.1.
- **Result**: `clang-doc` fails by the fail criteria fixed before the first run: `Engine.Event` passes via header inputs, `Engine.Common` fails F2 (2 of 5 sample types absent; its headers are not self-contained when parsed alone and 13 of 113 crash `clang-doc`; the method may cause the fail). Doxygen comparison triggered but not run (not installed). Recommendation as 14 owner calls, default: no symbol-level reference yet, a fair `clang-doc` retry first (call 6), Doxygen install not now; see [results](../../architecture/code-documentation.md#clang-doc-spike-results-2026-12-03).

### W64.2 Reference generation into Pages · execute · after W64.1, W62.2

- **Done when**: the reference section on the site is generated from the engine in CI.

### W64.3 System page per shipped system · execute · continuous

### W64.4 Glossary with hover terms on the Pages site · execute · page seeded 2026-11-09, hover terms open

- **Status**: `docs/glossary.md` exists with about 80 entries recovered from the question batches and is in the nav; the hover definitions, the dotted underline and the term links are still to do.

- **Goal**: a glossary page for engine and plan terms (the owner has asked for several in the question batches: fiber, affine thread, cell, froxel, cascade, tier, `d`, metered run, and the gap-analysis list); terms in page text link to it and show a short definition on hover, marked with a subtle coloured dotted underline rather than a loud highlight. Material for MkDocs ships this through the `abbr` extension plus an auto-appended abbreviations snippet, so the chunk checks that path first before any custom JavaScript.
- **Output**: `docs/glossary.md`, the abbreviation snippet, the underline style in `stylesheets/heliogrim.css`, nav entry.
- **Done when**: every term the owner asked about in batches 1 to 6 resolves on hover from at least one plan page.

- **Rule**: every execute chunk that ships a system ends with a system page from the template, verified against the commit.

### W10.1 Header diet and PCH · execute · code done 2026-11-10 (PR [#168](https://github.com/Heliogrim/Heliogrim-Engine/pull/168), merged 2026-11-11, on `master`), build-time number open

- **Goal**: `vkinc.hpp`, `Path.hpp`, `Asset.hpp` diet; precompiled headers per bundle group; record clean editor build time against the 2026-11-07 trace.
- **Done when**: clean editor build time drops and the number is in the system page; no behaviour change.
- **Scope change**: PCH is out, by owner decision 2026-11-08 (cross-bundle include web). `Path.hpp` keeps `<filesystem>` and `Timing.hpp` keeps `<chrono>`. The vkFwd firewall rounds 1 and 2 were already in history.
- **Result**: 12 signed commits on branch `refactor/header-diet` (PR #168), stacked on W10.3 (#167):
    - `Engine.Common/Algo` gains small constexpr function objects (`FindIf`, `CountOf`, `LowerBound`, `CopyTo`, `TransformTo`, `Merge`) in place of `<algorithm>`/`<ranges>` in widely included headers. Each is a plain loop over `begin()`/`end()` with no standard header beyond `<cstddef>`.
    - The compile-time reflect containers (`Sort.hpp`, `Map.hpp`, `HashMap.hpp`) and `Path.hpp` use them, `Math/Convertion.hpp` uses the existing `math::clamp`, and none of them include `<algorithm>`/`<ranges>`. This takes `<algorithm>` off the `TypedMetaClass` chain.
    - `Asserts.hpp` no longer includes `<stdexcept>`.
    - The ACS and level guid generators are defined in their header's own TU (`ACS/Traits.cpp`, `Level/LevelGuid.cpp`), so `<chrono>` and `<atomic>` leave `ACS/Traits.hpp` and `LevelGuid.hpp`.
    - `panic_stacktrace` is non-template and defined out of line, so `<stacktrace>` leaves `Panic.hpp`, which reaches about 635 TUs.
    - `FontAsset.hpp` no longer includes the resource loader.
    - `get_memory_type` moves from `vkinc.hpp` to its own `Memory/MemoryType.{hpp,cpp}`.
    - The Jolt profiler is off in Debug.
    - Logger formats through one `vformat` call.
    - `Widget.hpp` forward-declares `ReflowCommandBuffer`.

    Each commit fixes the files that had relied on the include it removed. Editor and all tests build, and 29 of 29 suites pass.
- **Open**: the clean build time is not measured yet. sccache makes a rebuild time meaningless. A replay of each own TU without the cache (12 in parallel) was stopped because the machine ran out of memory, so the number for the system page still has to be measured.

### W10.2 C++ modules decision · explore+execute · done 2026-11-24 (PR [#233](https://github.com/Heliogrim/Heliogrim-Engine/pull/233), on `master`)

- **Goal**: with the header SCC reduced by W10.1, re-estimate per-bundle modules; decide go or close.
- **Questions**: Q10.1.
- **Outcome**: go, by the phased route in [C++ modules](cxx-modules-design.md) instead of the direct rewrite the estimate assumed. The 49-bundle header SCC was broken by the [module layout](../../architecture/module-layout-design.md); every engine and editor bundle is a module. Phase-1 checkpoint, clean Debug editor build: frontend 2249 s -> 1341 s (-40 %), wall 373 s -> 274 s. Known compiler issue: [#232](https://github.com/Heliogrim/Heliogrim-Engine/issues/232).

- **No system page**: build-structure decision; the result is the [module layout](../../architecture/module-layout-design.md) and the [module map](../../architecture/modules.md).

### W10.3 Rename `Engine.PFX` to `Engine.Physics` and `Engine.GFX` to `Engine.Graphics` · execute · done 2026-11-10 (PR [#167](https://github.com/Heliogrim/Heliogrim-Engine/pull/167), merged 2026-11-11, on `master`)

- **Goal**: owner decision (Q24.2, 2026-11-09): spelled-out bundle names. Rename the directories, CMake targets, include paths and namespaces in one mechanical pass; new bundles follow the convention (`Engine.Particles`, `Engine.Foliage`, `Engine.Graphics.Render.Foliage`).
- **Done when**: the build and all tests pass with no `Engine.GFX` or `Engine.PFX` left in `src/`; `ARCHITECTURE.md` and the module map on this site use the new names. Until then the work pages keep the current names.
- **Result**: six signed commits on branch `refactor/spelled-out-bundle-names` (PR #167), stacked on `refactor/lock-types` (#165): `Engine.PFX` → `Engine.Physics`, `Engine.GFX*` → `Engine.Graphics*` (17 bundles), `Editor.GFX*` → `Editor.Graphics*` (4 bundles), namespaces `hg::engine::gfx` / `hg::editor::gfx` → `::graphics`, and `Engine.SFX` → `Engine.Audio` with `hg::engine::sfx` → `::audio` and `SfxMaterial` → `AudioMaterial`. Another commit spells out the remaining short forms: `GfxMaterial*` → `GraphicsMaterial*`, `PfxMaterial` → `PhysicsMaterial` (types, files, asset type ids), the `"::Gfx::RenderScenePipeline"` stage id, and parameter names. The owner chose this over keeping the stored ids (2026-11-10), while renaming still needs no migration path; any material already stored under an old type id does not load until it is re-saved. Editor and all tests build, and 29 of 29 suites pass with the same counts as the base. The [module map](../../architecture/modules.md) is regenerated at `b6887c17`; `ARCHITECTURE.md` is updated in the worktree, because it is still untracked in the engine. The render graph `ctid` ids change, but they are runtime-only. The other work pages and `ARCHITECTURE.md` switched to the new names on 2026-11-11, after the merge.

- **No system page**: mechanical rename; the [module map](../../architecture/modules.md) shows the new names.

## Decisions (2026-11-08)

| ID | Decision |
|---|---|
| Q63.1 | MISRA C++:2023 is a reading list, not a compliance claim. |
| Q63.2 | Exceptions banned in `Engine.*`; allowed in `Editor.*` tooling and in tests. |
| Q62.2 | Performance band p95 within 10%; first scenarios: transform update, IO 1,000-request, scheduler fan-out. |
| Q62.3 | clang-tidy plus CodeQL; no paid analyzer. |
| Q26.1 | FLIP threshold per test, with a global default. |
| Q64.1 | Doxygen is acceptable as a fallback to `clang-doc`, but only if it needs no additional annotations, macros or comment conventions in the source. The code stays as it is; the tool adapts. |
| Q10.1 | Superseded 2026-11-24: modules adopted by the phased route (W10.2, PR #233). Originally: not a goal; W10.2 closes it unless W10.1 halves the estimate. |
| Q62.1 | GitHub-hosted runners with lavapipe for unit and small automated tests, without stressing the runners. Evidence that needs a real GPU (performance, driver behaviour, image quality at scale) is produced on a developer workstation with the local fixture and benchmark tools and attached to the issue or ticket; W62.1 defines that evidence format and the CI job that validates an attached report. No self-hosted GPU runner for now. |
| Rule (Q18.3) | Magic numbers and constants are `inline constexpr static` with a one-line explanation of where the value comes from. Anything that is a setting rather than a constant gets a config entry instead. Applies to page sizes, chunk sizes, thresholds and budgets across all systems. |

## Questions for the owner

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q63.1 | Is MISRA C++:2023 a reading list only, or must the hardened bundles claim compliance with a deviation record? | W63.1 | Reading list; no compliance claim |
| Q63.2 | Exceptions: banned in engine code (status quo by convention?) or allowed in tooling bundles? | W63.1 | Banned in `Engine.*`, allowed in `Editor.*` tooling and tests |
| Q62.1 | Runners: GitHub-hosted Windows runners only, or a self-hosted machine with a GPU for the gpu job? | W62.1 | GitHub-hosted plus lavapipe; self-hosted GPU later |
| Q62.2 | Performance band width (e.g. p95 within 10% of baseline) and which scenarios count first? | W62.1 | p95 within 10%; scenarios: transform benchmark, 1,000-request IO test, scheduler fan-out |
| Q62.3 | Paid analyzer (PVS-Studio, Coverity) or clang-tidy plus CodeQL only? | W62.1 | clang-tidy plus CodeQL |
| Q26.1 | FLIP thresholds per test, or one global threshold? | W26.1 | Per test with a global default |
| Q64.1 | Is Doxygen acceptable as a fallback if `clang-doc` output is poor, given the no-annotation rule? | W64.1 | Yes, without annotations, as a fallback only |
| Q10.1 | Is a C++ modules migration still a goal after the 4 to 8 person-month estimate? | W10.2 | Superseded 2026-11-24: yes, phased route adopted (PR #233). Originally: no; close unless W10.1 changes the estimate by a factor of two |
