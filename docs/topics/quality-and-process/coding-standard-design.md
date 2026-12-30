# Coding Standard Design

**Status**: design, written 2026-12-03, waiting for owner acceptance. Issue [#143](https://github.com/Heliogrim/Heliogrim-Engine/issues/143), work chunk [W63.1](work.md) (system S63). Dependants: W63.2 (contract comments and project checks), W62.1/W62.2 (`tidy.yml` gate).

Outputs in the engine worktree `coding-standard`: `STANDARD.md` (the rules), `.clang-tidy` (extended), `.github/PULL_REQUEST_TEMPLATE.md` (review checklist). `STYLE.md` is unchanged and stays the authority for format and layout.

Markers: **Decided** = owner ruling. **Builder's call** = this design's choice inside a ruling, open to correction. **Proposal** = no ruling or `STYLE.md` line backs it; the owner decides. *Unverified* = not confirmed on the installed toolchain or a primary source.

## 1. Goals, non-goals, anti-goals

**Goals**

- One written standard beside `STYLE.md`: ownership, errors, threads, forbidden constructs, performance, determinism, naming.
- Every rule has an id and names its clang-tidy check, a planned project check, or "review only" (#143 Done-when).
- A `.clang-tidy` profile that actually runs, plus a baseline so existing findings do not block.
- A PR checklist that points at rule ids.

**Non-goals**

- MISRA compliance (Q63.1). Full CERT or Core Guidelines conformance.
- Fixing existing violations. They go to the baseline.
- Automated contract-comment generation (#143 "left for later").

**Anti-goals**

- Restating or overriding `STYLE.md`.
- Inventing rules: anything without a ruling, `STYLE.md` line or owner note is a proposal in section 7.
- NOLINT sweeps over existing code in W63.1. Whether W63.2 may suppress with a reason is Q-014 (7.7), open.
- A paid analyzer (Q62.3).

**Left for later**

- Contract blocks on every public type (#143 Done-when (b)). CC-1 and W63.2 cover `Engine.Common`, `Engine.Scheduler`, `Engine.Serialization*` and `Engine.Storage*` only. The remaining bundles are left for later.
- Hardened-bundle review (#143 Done-when (c)) of `Engine.Resource.Archive`, `Engine.Accel.Lang` and `Engine.Network`. Neither W63.1 nor W63.2 covers it. Proposed as a later chunk (not numbered; the owner has not made it).
- Full MISRA compliance and automated contract-comment generation (#143).

## 2. Rulings in force (verbatim)

| ID | Ruling |
|---|---|
| Q63.1 | MISRA C++:2023 is a reading list, not a compliance claim. |
| Q63.2 | Exceptions banned in `Engine.*`; allowed in `Editor.*` tooling and in tests. |
| Q62.3 | clang-tidy plus CodeQL; no paid analyzer. |
| Q64.1 | Doxygen is acceptable as a fallback to `clang-doc`, but only if it needs no additional annotations, macros or comment conventions in the source. The code stays as it is; the tool adapts. |
| Q10.1 | Superseded 2026-11-24: modules adopted by the phased route (W10.2, PR #233). Originally: not a goal; W10.2 closes it unless W10.1 halves the estimate. |
| Rule (Q18.3) | Magic numbers and constants are `inline constexpr static` with a one-line explanation of where the value comes from. Anything that is a setting rather than a constant gets a config entry instead. Applies to page sizes, chunk sizes, thresholds and budgets across all systems. |

Other sources used: ADR-0001, ADR-0005, ADR-0007, ADR-0009, Q59.1, the owner review notes listed in the rules table, and `CLAUDE.md` (C++23, named modules).

## 3. Rules

Tags in the Source column: **Decided** = an owner ruling, `STYLE.md`, issue #143, an ADR, `CLAUDE.md` or existing config, with the source named. **Owner note** = an owner review note in memory (named, with date or PR); no ruling or `STYLE.md` line backs the rule. **Proposal** = no source backs it. `STYLE.md` lines refer to the version in the `coding-standard` worktree.

| Id | Rule | Source | Enforcement | Rationale |
|---|---|---|---|---|
| OWN-1 | Raw pointer spelled `ptr<T>`, never owns | Decided (`STYLE.md`:36; #143) | Project check `ptr-discipline` (W63.2) | Borrowing visible in the type |
| OWN-2 | Ownership in an owning type (`Rc`, `Arci`, `make_*` results) | Decided (#143) | `cppcoreguidelines-owning-memory` + review | Owner visible in the type |
| OWN-3 | `ref<const T>` for structs and new signatures, not `cref<T>` | Decided (`STYLE.md`:38-39) | `performance-unnecessary-value-param` + review | No hidden copies |
| OWN-4 | Explicit const on the handled type, no propagation | Owner note `const-explicit-on-handled-type` (2026-10-31) | Review only | Type says what may change |
| OWN-5 | `Some(lvalue)` reference, `SomeVal` value, `SomeRef` explicit reference | Owner note `optional-some-semantics` (2026-10); `STYLE.md`:41 covers only `SomeVal<T>(args...)` | Review only | Intent at the call site |
| OWN-6 | No `void*` / `ptr<void>` in logic code; bytes stay `std::byte` | Owner note `strict-pointer-types` (2026-12-03) | Project check `no-void-pointer` (W63.2) | Type safety |
| OWN-7 | `FnRef` for borrowed callables, by value | Owner note `cpp-review-conventions` (PR #156) | Review only | No allocation, no dangling |
| ERR-1 | No `throw` / `try` in `Engine.*` | Decided (Q63.2). The `--experimental-custom-checks` note in `STANDARD.md` is a Proposal (6.0) | `custom-engine-no-exceptions` | Ruling |
| ERR-2 | `Result<T, Diagnostic>` at boundaries only, `propagate`, enums inside | Decided (ADR-0007) | Review only | Plain hot-path returns |
| ERR-3 | Never drop a returned `Result` or error code | Decided (existing `.clang-tidy` options) | `bugprone-unused-return-value` | Silent failures |
| ERR-4 | Unreturnable failure is a documented panic | Decided (#143) | Review only | Caller knows what stops the process |
| THR-1 | One thread context per shared-state function: fiber-callable, affine-only, any | Decided (#143; work page code design) | Review only | Callers know where a call may run |
| THR-2 | `SpinMutex` + `SpinLock` on fibers, no `std::mutex` | Owner note `cpp-review-conventions` (PR #156), including "avoid `UnfairSpinLock`" | Review only | Fibers migrate |
| THR-3 | No `thread_local` across a fiber suspension point | Decided (ADR-0009) | Project check `thread-local-suspension` (W63.2) | Fibers resume elsewhere |
| THR-4 | Concurrency primitive ships TLA+ model, Relacy, stress test | Decided (`CLAUDE.md` workflow) | Review only (tests lens T8) | Interleavings |
| FORB-1 | No raw `new` / `delete` | Decided (issue #143) | `cppcoreguidelines-owning-memory` | Leaks |
| FORB-2 | No unchecked casts | Decided (issue #143) | `cppcoreguidelines-pro-type-static-cast-downcast` + review | UB |
| FORB-3 | `DenseMap` / `DenseSet`, not `std::map` / `std::set` | Owner note `member-grouping-and-containers` (PR #293); ADR-0001 only keeps the library | Review only | Ruling |
| FORB-4 | No reserved identifiers | Decided (existing `.clang-tidy`) | `bugprone-reserved-identifier` | UB, toolchain clashes |
| PERF-1 | No allocation on the Critical lane | Decided (issue #143) | Review only | Frame budget |
| PERF-2 | Tagged allocators and arenas | Decided (ADR-0009) | Review only | Tracking |
| PERF-3 | `push_back` values, `emplace_back` only to construct in place | Owner note `member-grouping-and-containers` (PR #293) | Review only | Call says what happens |
| PERF-4 | No needless copies or conversions | Decided (#143 profile) | `performance-*` | Cheap wins |
| PERF-5 | Measure on optimized builds only | Owner note `perf-measure-optimized-builds` | Review only | Debug misleads |
| DET-1 | Action evaluation bit-identical across machines (same compiler) | Decided (Q59.1) | Review only | Ruling |
| DET-2 | No `std::sort` in deterministic code | Decided (issue #143) | Review only | Unstable order |
| DET-3 | No pointer or hash order in deterministic results | Proposal (derived from Q59.1, see 7.4) | `bugprone-nondeterministic-pointer-iteration-order` + review | Addresses differ per run |
| NAME-1 | Constants camelCase, no `k` prefix | Owner note `constants-camelcase-no-k` (2026-11-14) | Project check `no-k-prefix` (W63.2) | Codebase convention |
| NAME-2 | "Service" only off the engine loop | Owner note `service-name-reserved` (2026-11-29) | Review only | Says where it lives |
| NAME-3 | No identifier named `module` | Owner note `cpp-review-conventions` (PR #156) | Review only | Contextual keyword |
| NAME-4 | No `*_detail` namespaces | Owner note `no-detail-suffix-namespaces` (2026-11-21) | Review only | Depth already says internal |
| STRUCT-1 | Definition in `X.cpp` of the declaring `X.hpp` | Owner note `definition-in-declaring-header-tu` (2026-11-10) | Review only (style S6) | One place to look |
| STRUCT-2 | `using namespace`: most specific first, `hg` last | Owner note `cpp-review-conventions` (PR #156) | Review only | Closest scope first |
| STRUCT-3 | Constants per Q18.3 | Decided (Q18.3; `STYLE.md`:42) | Review only; order open (Q-013) | Ruling |
| STRUCT-4 | `#ifdef WIN32` blocks; Win32 tests guarded | Owner note `review-style-and-platform-guards` (PR #181) | Review only | Portability |
| STRUCT-5 | C++23 only, named modules, `import std;` | Decided (`CLAUDE.md`; `STYLE.md`:67-78; Q10.1 superseded) | `clang-diagnostic-*` + review | Toolchain, layout |
| STRUCT-6 | Pending owner call 7.8. Default wording: no new PCH; existing test PCHs stay | Owner note `no-pch-header-diet-decisions` (2026-11-08); conflicts with `STYLE.md`:26, owner call 7.8 | None (pending owner call) | Rejected |
| CC-1 | Contract comment: Purpose, Ownership, Thread context, Failure | Decided (#143; work page), pending Q-012 | Project check `contract-comment` (W63.2) | Contract without reading the body |
| MISRA-1 | Open owner call 7.9: record each deviation with a reason in hardened-bundle reviews. No default | Decided (#143 Done-when), pending owner call 7.9; Q63.1 | None (pending owner call) | Untrusted input |

## 4. `.clang-tidy`: extend, not replace

**Decision (builder's call)**: extend the existing file. It is a tuned list with wrapper-aware options (`hg::Vector`, `hg::Result`, `make_uptr`); replacing it would lose that tuning.

**Facts today**: the trailing `-*` (old line 8) comes after `clang-diagnostic-*` and `clang-analyzer-*`, so it disables both: no compiler warning and no analyzer finding is ever reported. clang-tidy is also off in CMake (`CMakeLists.txt:59`, `enable_clang_tidy(OFF)`) and runs in no CI job. The only live use is the `review-branch` gate.

**Changes** (each has a YAML comment in the file; check names verified against `clang-tidy --list-checks` 22.1.3):

1. `-*` moved first. Analyzer and compiler diagnostics are on.
2. Pruned `clang-analyzer-optin.performance.Padding` (struct padding is a layout choice).
3. `bugprone-*` as a family. Pruned: `easily-swappable-parameters` (noise), `narrowing-conversions` (duplicate of the tuned `cppcoreguidelines-narrowing-conversions`), `switch-missing-default-case` (a `default:` hides `-Wswitch`; `STYLE.md`:64), `unhandled-exception-at-new` (Q63.2, ADR-0009).
4. `cert-*` as a family. 22.1 cert checks are aliases; those whose primary is enabled are pruned so each finding has one name in the baseline. The alias pairs were probed on 22.1.3 with sample files. The earlier explicit `cert-dcl58-cpp`, `cert-err34-c`, `cert-flp30-c`, `cert-msc51-cpp`, `cert-str34-c` now report through their bugprone primaries; their options moved. Also pruned: `cert-dcl16-c`, `cert-err33-c`, `cert-msc30-c`.
5. `cppcoreguidelines-owning-memory` added (#143).
6. `performance-*` as a family; pruned `performance-enum-size`.
7. Removed `readability-avoid-const-params-in-decls`: contradicts `STYLE.md`:40.
8. Removed option `misc-throw-by-value-catch-by-reference.MaxSize: -1`: 22.1.3 rejects the value.
9. Added `custom-engine-no-exceptions` (ERR-1), see 6.0.
10. Not added: `readability-identifier-naming`. Nothing is unambiguous: see 4.1.

Kept: `HeaderFilterRegex` (`'.*[/\\]src[/\\].*'`, attributes header findings to `src/` paths as W62.1 expects), `WarningsAsErrors: ''` (the gate decides), file extensions. `.ixx` / `.ccm` stay out of `ImplementationFileExtensions`; the W62.1 gate tidies `.cpp` only.

### 4.1 Naming left out of the tool

`camelBack` accepts `kStopped`, so it cannot ban the `k` prefix. About 390 `constexpr` names are snake_case traits (`is_inline`, `has_tick_v`, `stream_size`) or PascalCase. These are ambiguous and need owner rulings before any tool rule:

- Case of `constexpr` trait constants (`is_x`, `has_x_v`) versus camelCase constants.
- Private data members: `_name` (83 hits in Engine.Common headers) versus `name_` (22).
- Parameter suffix `other_` (`STYLE.md`:119) and template parameters `Type_`.
- snake_case member aliases (`this_type`, `alloc_trait`, `STYLE.md`:109-110).
- Class and namespace case (lowercase wrapper aliases `ptr`, `ref`, `mref` exist).

## 5. Baseline

- **Path**: `ci/tidy-baseline.txt` (repository root), the file W62.1's `tools/ci/tidy_gate.py` reads. The gate exits 2 if it is missing, so `tidy.yml` merges after it.
- **Format**: one line per existing finding, `<path>|<check>|<message>`. No line numbers. A multiset: a key repeated N times tolerates N findings. Path repo-relative with `/`. Split on the first two `|` only (messages may contain `|`). An identical `path:line:col:check:message` printed by several TUs counts once.
- **Generation (plan task, W63.1 plan)**: whole tree, every `.cpp` under `src/` minus `vendor/`; configure Debug with `CMAKE_EXPORT_COMPILE_COMMANDS=ON`; build so module BMIs exist; run the pinned clang-tidy (22.1.3, matching `ci/toolchain.yaml`) with the root `.clang-tidy` and `--experimental-custom-checks`; normalise with a scratch converter (`tools/ci/tidy_gate.py` does not exist yet; W63.2 Task 0 makes the converter permanent). The file is generated data; this page gives no counts.
- **Into the baseline**: every existing finding, among them (of the 10 `thread_local` uses in `Engine.*` (THR-3), only 2 lines appear, see below) reserved identifiers such as `__currentAffine` and `__threadId` (FORB-4), and the current `throw`/`try` sites in `Engine.*` (ERR-1). None is fixed in W63.1, and no NOLINT sweep replaces the baseline.
- **Regeneration**: a clang-tidy version bump or a profile change regenerates the file in the same PR.
- **Dependency**: W62.1 spike S3 (clang-tidy with clang-cl modmap commands) must pass before generation.
- **W62.1 change needed**: `tidy.yml` must pass `--experimental-custom-checks`, or `custom-*` checks stay silent.
- **Exclusion**: `src/Heliogrim.Main/Heliogrim.Main.cpp` is excluded. It does not compile on master 54e630cc8 (line 30 `auto* const` from `nmpt<Engine>`; line 115 `EXIT_SUCCESS` / `EXIT_FAILURE` undeclared). An issue draft is with the owner. Regenerate the baseline once that file builds.
- **Counts** (generated 2026-12-03, clang-tidy 22.1.3, `.clang-tidy` of this branch, master `54e630cc8`): 5 555 baseline lines from 1 131 `.cpp` TUs under `src/` in 1 202 s wall time, 7 processes. Command per TU, run from the build dir: `clang-tidy --experimental-custom-checks -p . <file>`; findings normalised to `<path>|<check>|<message>` (paths resolved, so `..` segments do not split one header into several keys; paths inside messages are repo-relative with `:line:col` stripped; lines outside the repo (17, MSVC and Windows SDK) and under `vendor/` (4) are dropped), deduplicated on the full positional key, sorted, LF.
- Top checks: `modernize-use-designated-initializers` 1 053, `clang-diagnostic-unused-parameter` 506, `readability-convert-member-functions-to-static` 257, `bugprone-exception-escape` 249, `cppcoreguidelines-pro-type-member-init` 200, `cppcoreguidelines-pro-type-static-cast-downcast` 199, `clang-diagnostic-sign-conversion` 195, `google-explicit-constructor` 194, `clang-diagnostic-unsafe-buffer-usage` 174, `misc-no-recursion` 152, `cppcoreguidelines-owning-memory` 145, `modernize-use-default-member-init` 128. `custom-engine-no-exceptions` (Q63.2): 42.
- W63.2 bundles, non-test lines `Engine.Common` 144, `Engine.Scheduler` 94, `Engine.Serialization*` 177, `Engine.Storage*` 225 (640 in total).
- `thread_local` has no built-in check: the 10 uses (an 11th match is a comment) appear only where another check fires (`bugprone-throwing-static-initialization` on `__threadId`, `__threadIdx` in `Thread.cpp`). The project check (6.2) adds them when built.
- **Not covered** (Builder's call, owner call on the method): 264 TUs failed with `module ... not found`, all in `*.Test` bundles (their module files were not built in this run); their `clang-diagnostic-error` lines are dropped and their findings are missing. `Heliogrim.Main.cpp` is excluded (above). The file therefore covers test bundles partly (447 lines under `*.Test` bundles, 396 of them from test `.cpp` files; 264 test TUs missing); it is regenerated in full in W63.2 (after a build of all test targets) or by the first `tidy.yml` run, whichever comes first.
- **Gate consequence**: a tidy gate comparing against this file would report every finding in test code (the 264 test TUs) and in `Heliogrim.Main.cpp` as new. The first `tidy.yml` run must therefore regenerate the baseline with all module files built before the gate is switched on.
- **Per-check totals, whole file** (154 checks, 5 555 lines; the size of the existing debt): `modernize-use-designated-initializers` 1053, `clang-diagnostic-unused-parameter` 506, `readability-convert-member-functions-to-static` 257, `bugprone-exception-escape` 249, `cppcoreguidelines-pro-type-member-init` 200, `cppcoreguidelines-pro-type-static-cast-downcast` 199, `clang-diagnostic-sign-conversion` 195, `google-explicit-constructor` 194, `clang-diagnostic-unsafe-buffer-usage` 174, `misc-no-recursion` 152, `cppcoreguidelines-owning-memory` 145, `modernize-use-default-member-init` 128, `performance-unnecessary-value-param` 105, `cppcoreguidelines-narrowing-conversions` 104, `clang-diagnostic-missing-designated-field-initializers` 98, `clang-diagnostic-exit-time-destructors` 85, `modernize-use-using` 78, `clang-diagnostic-switch-enum` 72, `readability-const-return-type` 64, `clang-diagnostic-unused-variable` 58, `clang-diagnostic-shadow-header` 57, `bugprone-throwing-static-initialization` 56, `clang-diagnostic-unsafe-buffer-usage-in-libc-call` 55, `modernize-use-equals-default` 54, `modernize-use-nodiscard` 49, `clang-diagnostic-newline-eof` 45, `clang-diagnostic-unsafe-buffer-usage-in-container` 44, `custom-engine-no-exceptions` 42, `readability-static-definition-in-anonymous-namespace` 39, `clang-diagnostic-nrvo` 38, `clang-diagnostic-sign-compare` 35, `clang-analyzer-deadcode.DeadStores` 35, `clang-diagnostic-shorten-64-to-32` 34, `clang-diagnostic-shadow-uncaptured-local` 33, `modernize-use-integer-sign-comparison` 32, `bugprone-implicit-widening-of-multiplication-result` 26, `clang-diagnostic-missing-field-initializers` 25, `performance-no-int-to-ptr` 24, `google-default-arguments` 23, `clang-diagnostic-switch-default` 23, `readability-make-member-function-const` 22, `modernize-use-emplace` 21, `clang-diagnostic-double-promotion` 18, `clang-diagnostic-missing-prototypes` 17, `clang-diagnostic-implicit-int-conversion` 17, `clang-diagnostic-implicit-float-conversion` 17, `clang-diagnostic-deprecated-copy-with-dtor` 17, `clang-diagnostic-unused-private-field` 16, `clang-diagnostic-implicit-fallthrough` 16, `clang-diagnostic-c++20-extensions` 16, `bugprone-reserved-identifier` 16, `clang-diagnostic-old-style-cast` 15, `clang-diagnostic-covered-switch-default` 15, `bugprone-derived-method-shadowing-base-method` 15, `modernize-deprecated-headers` 14, `readability-use-anyofallof` 13, `readability-redundant-declaration` 13, `clang-diagnostic-missing-noreturn` 13, `clang-diagnostic-unused-result` 12, `clang-diagnostic-unreachable-code` 12, `performance-move-const-arg` 11, `bugprone-crtp-constructor-accessibility` 11, `readability-inconsistent-declaration-parameter-name` 10, `clang-diagnostic-deprecated-declarations` 9, `bugprone-casting-through-void` 9, `performance-trivially-destructible` 8, `modernize-use-auto` 8, `clang-diagnostic-unused-function` 8, `clang-diagnostic-unique-object-duplication` 8, `clang-diagnostic-shadow` 8, `performance-for-range-copy` 7, `modernize-loop-convert` 7, `modernize-concat-nested-namespaces` 7, `hicpp-exception-baseclass` 7, `clang-diagnostic-unsafe-buffer-usage-in-unique-ptr-array-access` 7, `bugprone-assignment-in-if-condition` 7, `modernize-redundant-void-arg` 6, `misc-misplaced-const` 6, `clang-diagnostic-overloaded-virtual` 6, `clang-diagnostic-deprecated-copy-with-user-provided-dtor` 6, `clang-analyzer-security.ArrayBound` 6, `clang-analyzer-cplusplus.NewDeleteLeaks` 6, `bugprone-unused-return-value` 6, `bugprone-macro-parentheses` 6, `bugprone-infinite-loop` 6, `bugprone-branch-clone` 6, `modernize-return-braced-init-list` 5, `clang-diagnostic-unused-lambda-capture` 5, `clang-diagnostic-unused-const-variable` 5, `clang-diagnostic-unreachable-code-return` 5, `clang-diagnostic-pessimizing-move` 5, `clang-diagnostic-missing-braces` 5, `clang-diagnostic-documentation` 5, `cert-dcl59-cpp` 5, `bugprone-bitwise-pointer-cast` 5, `misc-unconventional-assign-operator` 4, `clang-diagnostic-braced-scalar-init` 4, `bugprone-too-small-loop-variable` 4, `bugprone-suspicious-stringview-data-usage` 4, `bugprone-invalid-enum-default-initialization` 4, `performance-unnecessary-copy-initialization` 3, `clang-diagnostic-unused-macros` 3, `clang-diagnostic-unused-local-typedef` 3, `clang-diagnostic-unused-but-set-variable` 3, `clang-diagnostic-tautological-type-limit-compare` 3, `clang-diagnostic-range-loop-construct` 3, `clang-diagnostic-missing-variable-declarations` 3, `clang-diagnostic-microsoft-unqualified-friend` 3, `clang-diagnostic-implicit-int-float-conversion` 3, `clang-diagnostic-extern-initializer` 3, `clang-analyzer-cplusplus.PureVirtualCall` 3, `clang-analyzer-cplusplus.NewDelete` 3, `clang-analyzer-cplusplus.Move` 3, `cert-int09-c` 3, `bugprone-unused-local-non-trivial-variable` 3, `readability-static-accessed-through-instance` 2, `performance-no-automatic-move` 2, `modernize-use-override` 2, `clang-diagnostic-unused-value` 2, `clang-diagnostic-unreachable-code-loop-increment` 2, `clang-diagnostic-undef` 2, `clang-diagnostic-implicit-exception-spec-mismatch` 2, `clang-diagnostic-ignored-attributes` 2, `clang-diagnostic-ctad-maybe-unsupported` 2, `clang-diagnostic-class-conversion` 2, `clang-diagnostic-cast-align` 2, `bugprone-parent-virtual-call` 2, `bugprone-inc-dec-in-conditions` 2, `bugprone-empty-catch` 2, `readability-redundant-smartptr-get` 1, `readability-redundant-control-flow` 1, `modernize-use-nullptr` 1, `clang-diagnostic-unknown-attributes` 1, `clang-diagnostic-tautological-unsigned-zero-compare` 1, `clang-diagnostic-switch` 1, `clang-diagnostic-shadow-field` 1, `clang-diagnostic-range-loop-bind-reference` 1, `clang-diagnostic-pragma-once-outside-header` 1, `clang-diagnostic-macro-redefined` 1, `clang-diagnostic-constant-conversion` 1, `clang-diagnostic-abstract-final-class` 1, `clang-diagnostic-#pragma-messages` 1, `clang-analyzer-optin.cplusplus.VirtualCall` 1, `clang-analyzer-optin.core.EnumCastOutOfRange` 1, `clang-analyzer-core.uninitialized.UndefReturn` 1, `clang-analyzer-core.CallAndMessage` 1, `cert-dcl50-cpp` 1, `bugprone-unchecked-string-to-number-conversion` 1, `bugprone-tagged-union-member-count` 1, `bugprone-std-namespace-modification` 1, `bugprone-sizeof-expression` 1, `bugprone-raw-memory-call-on-non-trivial-type` 1, `bugprone-forwarding-reference-overload` 1, `bugprone-forward-declaration-namespace` 1.

## 6. Project checks

Mechanisms: **CustomChecks** (clang-query in `.clang-tidy`, experimental in 22.1.3, needs `--experimental-custom-checks`; the docs list "complex checks, performance, fix-its" as non-goals and say the query syntax may change). **Plugin** (out-of-tree check library via `--load`; whether the Windows release binary loads plugins is *unverified*). **Lens** (review-branch reviewer, judgment only).

### 6.0 `custom-engine-no-exceptions` (built in this chunk)

- Query: `stmt(anyOf(cxxThrowExpr(), cxxTryStmt()))` in files under `src/Engine.<x>/`, except `src/Engine.<x>.Test/`.
- Verified on 22.1.3 with scratch files: fires in `src/Engine.Foo/`, silent in `src/Engine.Foo.Test/` and `src/Editor.Foo/`. The query needs an explicit `.bind(...)`; the implicit `root` binding reported nothing.
- Config is per directory, but the gate runs only the root file; the path filter carries the Q63.2 scope.
- Misses: exceptions thrown by vendor or std code called from the engine. Counts `throw` from a macro expanded in an engine file.
- **Sources** (paraphrased, not quotes): the clang-tidy docs page https://clang.llvm.org/extra/clang-tidy/QueryBasedCustomChecks.html and its 22.1.0 copy https://releases.llvm.org/22.1.0/tools/clang/tools/extra/docs/clang-tidy/QueryBasedCustomChecks.html both say the feature is experimental and must be enabled with `--experimental-custom-checks`, and that the configuration structure may change. The 22.1.0 release notes https://releases.llvm.org/22.1.0/tools/clang/tools/extra/docs/ReleaseNotes.html list query-based custom checks as new in 22.
- **Risk**: an experimental flag can change or vanish in a later release. Fallback: make the tool part of ERR-1 review-only, or add a grep-style CI gate step for `throw` / `try` under `src/Engine.*`, excluding `*.Test`.
- **Measured** on clang-tidy 22.1.3, 2026-12-03: without the flag the custom check is silently skipped, with no warning. With the flag it fires. A green tidy run without the flag therefore does not mean "no exceptions".
- **Proposal for the owner** (not edited here): W62.1's `tidy.yml` and the `review-branch` deterministic gate must pass `--experimental-custom-checks`. `STANDARD.md` carries a short note beside ERR-1.

### 6.1 `ptr-discipline` (OWN-1)

- Mechanism: CustomChecks. Match field, parameter and return types written as a raw `T*` (`pointerTypeLoc`), excluding `auto*` locals and `vendor/`.
- Catches: spelling only.
- Cannot: tell borrowing from owning; see through macros. Ownership stays OWN-2 review.
- Cost: low. Matcher availability on 22.1.3 *unverified*.

### 6.2 `thread-local-suspension` (THR-3)

- Mechanism: (a) CustomChecks flags every `thread_local` declaration in `Engine.*` outside affine-thread files. (b) A plugin with a control-flow walk from a `thread_local` read to a call into a suspending scheduler API.
- Catches: (a) every new `thread_local`, conservatively. (b) the actual hazard.
- Cannot: (a) knows nothing about suspension; the affine allowlist is by path. (b) depends on a maintained list of suspending functions and on `--load` working on Windows.
- Cost: (a) low, existing 10 uses go to the baseline. (b) high; recommend (a) now and (b) only if (a) is too noisy.

### 6.3 `contract-comment` (CC-1)

- Mechanism: clang-query has no comment matcher, so CustomChecks cannot see comments. Options: a plugin using the AST's raw comments; or a script in `tools/ci` that prints tidy-format lines (`path:line:col: warning: ... [hg-contract-comment]`) into the gate's findings file; or the style lens.
- Catches: a missing block or a missing label on a public type in the W63.2 bundles.
- Cannot: judge whether the prose is true.
- Cost: script low to medium; plugin high and *unverified* on Windows. Subject to Q-012.

### 6.4 `no-void-pointer` (OWN-6)

- Mechanism: CustomChecks. Fields, parameters, variables and return types whose type is a pointer to `void` (canonical type, so `ptr<void>` is caught too).
- Cannot: tell logic code from type-erased plumbing (allocators, Vulkan `pNext`, byte copies). Needs a path allowlist; existing uses go to the baseline.
- Cost: low query cost; medium triage cost.

### 6.5 `no-k-prefix` (NAME-1)

- Mechanism: CustomChecks. `const` / `constexpr` variables and enumerators whose name matches `k[A-Z]...`.
- Catches: `kStopped`, `kMaxInFlight`.
- Cannot: catch other non-camelCase constants (section 4.1).
- Cost: low.

## 7. Owner calls

### 7.1 Q-012: contract comments versus Q64.1

Q64.1 (verbatim): "Doxygen is acceptable as a fallback to `clang-doc`, but only if it needs no additional annotations, macros or comment conventions in the source. The code stays as it is; the tool adapts."

- **Reading A**: Q64.1 limits the documentation tool only. The contract block is a code-review standard from #143, so CC-1 stands with its project check.
- **Reading B**: Q64.1 forbids new comment conventions in the source. CC-1 is dropped, or kept as review-only guidance with no check.
- The CC section in `STANDARD.md` and check 6.3 are separable; either reading changes nothing else. W63.2 waits for this answer.

### 7.2 Q-013: two `STYLE.md` conflicts

**(a) Specifier order.** **Decided** (owner, 2026-12-26): the binding order is `inline constexpr static`; the template only drops `inline`, so there is no conflict. The question as it was asked: `STYLE.md`:42 says "order is `inline constexpr static`", and Q18.3 says constants "are `inline constexpr static`". `STYLE.md`:112, its own template, shows `constexpr static TypeId myTypeId ...;`. Side 1: `STYLE.md`:42 and Q18.3 say `inline constexpr static`. Side 2: `STYLE.md`:112 shows `constexpr static TypeId myTypeId ...;`. Measured in `src/` (`.hpp`, `.cpp`, `.inl`; lines; exclusive spellings): `constexpr static` 396, `inline constexpr static` 86, `constexpr static inline` 30, `constexpr inline static` 1, `inline static constexpr` 119, `static constexpr` alone 57. Default: `STANDARD.md` cites Q18.3 and `STYLE.md`:42, records the drift, and no tool enforces the order.

**(b) Blank lines between members.** `STYLE.md`:56-57: "One blank line between consecutive declarations: struct members with comments, enum declarations, macro invocations, explicit instantiations." Owner note (PR #293, 2026-11-29): "Data members: group semantically with NO blank lines inside a group; a blank line is a semantic barrier between groups. Do not put a blank line between every member, even commented ones (STYLE.md l.56 "struct members with comments" was over-applied 2026-11-29 on PR #293)." Owner quote: "Blank lines are semantic barriers". The two conflict. Neither is enforced; `STANDARD.md` has no rule on it until the owner decides.

### 7.3 Builder's calls (correct if wrong)

- Extend `.clang-tidy` rather than replace it (section 4).
- Drop `readability-avoid-const-params-in-decls`: it contradicts `STYLE.md`:40.
- The 10 `thread_local` uses in `Engine.*` go to the baseline, not to fixes (today only 2 lines appear there; the rest join when the project check exists).
- The bugprone, cert and performance prunes in section 4.
- `custom-engine-no-exceptions` lives in `.clang-tidy` now (ruling-backed), while the five project checks wait for W63.2.
- `STANDARD.md` treats rules taken from issue #143's own text (raw `new`, unchecked casts, `std::sort` in deterministic bundles, no allocation in the Critical lane, documented panic, three thread contexts) as settled and cites them "issue #143", since #143 is the spec. Where #143 names a rule but not its scope, the scope is an owner call (7.5).

### 7.4 Proposals (no ruling backs them)

- DET-3 is derived from Q59.1's definition (bit-identical for identical inputs), not stated by it. Confirm or drop.
- Floating-point rules for the deterministic slice (no `-ffast-math`, no FMA contraction, fixed reduction order): not in the standard; needs a ruling.
- Cheap CustomChecks for review-only rules: `std::mutex` / `std::shared_mutex` in `Engine.*` (THR-2), identifiers named `module` (NAME-3), `*_detail` namespaces (NAME-4), `std::map` / `std::set` (FORB-3), `std::sort` in simulation bundles (DET-2, needs the bundle list).
- Treat NOLINT as needing a reason comment (`NOLINT(check): reason`).
- Contract-comment form: `//` lines as in the `STANDARD.md` example.

### 7.5 Owner calls: scope of #143's rules

- Which bundles are "deterministic" (DET-2, DET-3, and the `std::sort` check).
- What counts as an "unchecked cast" (FORB-2): which casts need a check, and whether `static_cast`, `reinterpret_cast`, `C-style` or only downcasts are in.

### 7.6 Builder's calls for W63.2 (correct if wrong)

- **Contract-comment mechanism.** clang-query matchers cannot see comments, so CustomChecks cannot implement CC-1. W63.2 starts with a spike: an out-of-tree clang-tidy plugin loaded with `--load` on the Windows clang-tidy. If it works, it meets #143's "when clang-tidy runs with the project check" literally. If not, use a `tools/ci` script that reads the AST dump or the header text, and report the deviation from #143's wording to the owner. The spike runs only after Q-012.
- **"Public type"** means a named class, struct, union or enum at namespace scope, declared in a bundle header (`.hpp`) or an exported module interface. Types in a plain `detail` namespace are excluded. Nested types are covered by the enclosing type's block. Aliases and concepts are excluded.
- **CC-1 granularity**: one block per type. Thread context may name per-method exceptions inside that block.
- **Allowlists**: the `thread_local` affine allowlist (THR-3) and the OWN-6 void-pointer allowlist are explicit path lists in the W63.2 plan, derived from the baseline. The owner approves them in plan review.
- **Bundle scope**: `Engine.Serialization` includes its sub-bundles (`.Layouts`, `.Structures`). `Engine.Storage.*` includes bare `Engine.Storage`. `*.Test` bundles are excluded.
- **Local runs**: W63.2 runs tidy locally with `--experimental-custom-checks`. It does not wait for W62.2's CI.

### 7.7 Owner only: what "clean" means for W63.2

W63.2 says "clang-tidy passes on those bundles without baseline entries". That means clearing every existing finding in the four hardened bundles. Is rewriting in scope (`throw` to `Result`, Scheduler TLS redesign), or is NOLINT with a reason allowed? The answer depends on the counts, which follow from the baseline (section 5).

### 7.8 STRUCT-6: precompiled headers

No default is decided. Sources, verbatim:

- Owner note `no-pch-header-diet-decisions` (2026-11-08): "Precompiled headers are not an option for Heliogrim." Also: "the user rejected PCH on 2026-11-08 because the cross-bundle include web would make per-target PCH management painful." And: "Don't propose PCH again." The note belongs to the header-diet work.
- `STYLE.md`:26: "With a PCH (tests): `#include "pch.h"`, blank line, `/**/`, blank line instead."
- 33 `pch.h` files are tracked under `src/`.

Question: does the owner's rejection cover the existing test PCHs, or only new ones? Default wording in `STANDARD.md` until answered: "no new PCH; existing test PCHs stay". Nothing is enforced.

### 7.9 MISRA-1: deviation record

No default is decided; nothing is enforced.

- Q63.1 question (verbatim): "Is MISRA C++:2023 a reading list only, or must the hardened bundles claim compliance with a deviation record?" Ruling: "MISRA C++:2023 is a reading list, not a compliance claim."
- #143 Done-when (verbatim): "Given the hardened bundles, when reviewed against the listed MISRA rules, then each deviation is recorded with a reason."
- **Reading A**: the record belongs to the reading-list review. MISRA-1 stands: a reviewer notes each departure from the listed topics with a reason.
- **Reading B**: Q63.1 paired the deviation record with the compliance option the owner rejected. MISRA-1 is dropped, and the #143 Done-when line is not met as written.

### 7.10 MISRA topics versus "applicable rules"

#143 (verbatim): "MISRA C++:2023 used as a reading list for the hardened bundles (`Engine.Serialization`, `Engine.Resource.Archive`, `Engine.Accel.Lang` front end, `Engine.Network`), with the applicable rules listed in `STANDARD.md`."

`STANDARD.md` lists six topics (section 9), unverified, from public summaries. Either the owner supplies rule numbers, or the owner accepts the narrowing from rules to topics. No MISRA text was obtained. No default.

### 7.11 Q63.2 scope: `src/Heliogrim/`

Q63.2 (verbatim): "Exceptions banned in `Engine.*`; allowed in `Editor.*` tooling and in tests." `custom-engine-no-exceptions` covers `src/Engine.*` only (6.0). `src/Heliogrim/` is the public API bundle. It is neither `Engine.*` nor `Editor.*` by name. Does the ruling cover it? No default.

## 8. Lens change proposals (lenses not edited)

- Style S3: drop "specifier order other than `inline constexpr static`" until Q-013 (a) is decided.
- Style S5: reword "one blank line between consecutive commented struct members" after Q-013 (b); until then do not report it.
- Style: new item for NAME-1 to NAME-4, OWN-6, OWN-7, THR-2, FORB-3, STRUCT-2, STRUCT-4 (owner rules with no lens item today).
- Style: CC-1 presence, if Q-012 keeps it review-only.
- Security: MISRA-1, deviation record per hardened bundle.
- Drift D5: NAME-2 ("Service") as a naming-drift example.
- Gate (`SKILL.md` section 1): pass `--experimental-custom-checks` to clang-tidy.

## 9. MISRA C++:2023 reading list

Q63.1 applies: a reading list, not a compliance claim. MISRA is paid; no rule text is quoted. The standard is based on C++17 and lists 179 rules and 4 directives (topic from public summary https://help.perforce.com/qac/enforcement/doc/MISRA_M2CPP.html). The topic summaries below come from search snippets and are *unverified* as full text.

| Topic | Hardened bundles it matters most for | Source |
|---|---|---|
| Casts | Serialization, Resource.Archive, Network | topic from public summary https://help.klocwork.com/current/en-us/concepts/misracpp2023mappedtoklocworkcheckers.htm |
| Unions | Serialization, Network | topic from public summary https://files.cppchecksolutions.com/misracpp2023.html |
| Exceptions (ERR-1 is stricter in `Engine.*`) | all four | topic from public summary https://help.klocwork.com/current/en-us/concepts/misracpp2023mappedtoklocworkcheckers.htm |
| Dynamic memory | Accel.Lang front end, Network | topic from public summary https://files.cppchecksolutions.com/misracpp2023.html |
| Preprocessor (section inferred from numbering, *unverified*) | all four | topic from public summary https://files.cppchecksolutions.com/misracpp2023.html |
| Constructors and destructors | Serialization, Resource.Archive | topic from public summary https://files.cppchecksolutions.com/misracpp2023.html |

Hardened bundles: `Engine.Serialization`, `Engine.Resource.Archive`, the `Engine.Accel.Lang` front end (lexer, parser, resolution), `Engine.Network`.
