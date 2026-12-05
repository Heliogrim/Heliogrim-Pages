# CI Design

**Status**: design written 2026-12-03, waiting for owner acceptance. Work chunk [W62.1](../plan/work/quality-and-process.md) (system S62), issues [#142](https://github.com/Heliogrim/Heliogrim-Engine/issues/142) (the spec) and [#38](https://github.com/Heliogrim/Heliogrim-Engine/issues/38) (migration to GitHub). Dependants: W62.2, W62.3, W26.3, W61.3, W64.2. Research: [quality and process evidence](../plan/research/quality-and-process.md).

Markers: **Decided** = owner ruling (work page Decisions table, an ADR or the [work and release guide](../guides/work-and-release.md)). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer. **Spike** = must be proven on a hosted runner before the dependent job is built. Facts about GitHub, sccache, clang-tidy, CodeQL and Mesa were checked against their docs on 2026-12-03; anything not confirmed there is marked *unverified*.

## 1. Intent

The engine has no CI on GitHub. The old `.gitlab-ci.yml` built Debug only (Windows MSVC and clang-cl, Linux gcc and clang), on self-hosted GitLab runners that GitHub no longer reaches through the mirror. Every quality chunk (coding standard, GPU harness, fuzzing, performance bands, reference docs) needs one place where it runs and fails a pull request. This design says which jobs run where, on what, with which caches, and how a failed gate reports its numbers, so W62.2 and W62.3 can write the workflow files without coming back with questions.

## 2. Rulings in force

| Source | Ruling (verbatim where quoted) |
|---|---|
| Q62.1 | "GitHub-hosted runners with lavapipe for unit and small automated tests, without stressing the runners. Evidence that needs a real GPU (performance, driver behaviour, image quality at scale) is produced on a developer workstation with the local fixture and benchmark tools and attached to the issue or ticket; W62.1 defines that evidence format and the CI job that validates an attached report. No self-hosted GPU runner for now." |
| Q62.2 | "Performance band p95 within 10%; first scenarios: transform update, IO 1,000-request, scheduler fan-out." |
| Q62.3 | "clang-tidy plus CodeQL; no paid analyzer." |
| Q48.1 | No licensed or paid software. |
| ADR-0012 | Trunk-based, linear history; `master` is the only long-lived branch; PRs land as rebase (locally, signed) or squash. |
| ADR-0013 | Versioned, forward-only releases; the release workflow runs from a signed `v*` tag (owned by S53, not this design). |
| ADR-0014 | Security policy: private vulnerability reporting, fixes through private advisories. |
| Toolchain | Windows, clang-cl, Ninja, C++23 named modules (clang-cl only); MSVC `cl` is a secondary check build. No PCH. |
| Work page | Workflow shape: `build-test.yml` (clang-cl Debug + RelWithDebInfo, unit + module), `nightly.yml` (ASan+UBSan, libFuzzer per loader, gpu goldens on lavapipe, performance bands), `tidy.yml` (changed files against baseline), `docs.yml` (reference generation to Pages). Bands: "percentile comparison against a same-machine baseline stored per runner class". |
| Owner rule | Performance is measured only on optimized builds. |
| Q-003 (owner, 2026-12-04, Q-003) | #38 self-hosted servers versus Q62.1: option A, "Drop the bullet for now; hosted runners only", with the owner's text: "We currently have no server available to build this. Plus the pipeline should be able to run on each pr to validate. The design should be flexible and robust enought so support different profiles of test suites to span everything. So we only start with standard hosted runners and may extend in the future. We also already talked about that. As of now every dev has to check the discrete GPU side on his workstation." |
| Q-007 (owner, 2026-12-04, Q-007) | Perf gate: option B and other: "I would like to have perf-reports/gates, but right now this is not realistic. And duplicating runner time is not in budget right now. So we rely on reviewers making the required perf-check and also the PR creator should provide an initial A:B perf report when touching systems." Option A (in-job A/B) is not chosen. |

## 3. Goals, non-goals, anti-goals

**Goals**

- Every PR, whatever its base branch: configure, build editor and all tests with clang-cl in Debug and RelWithDebInfo, run the `unit` and `module` scopes, clang-tidy on changed files against a baseline. A failure blocks the merge and prints its numbers. The pipeline runs on each PR to validate (owner, 2026-12-04, Q-003).
- Nightly on `master`: ASan+UBSan over all tests, fuzz targets for a fixed budget, the `gpu` scope on lavapipe, the performance scenarios if a CI perf job remains (CI-4, owner, 2026-12-04, Q-007), the MSVC `cl` check build, CodeQL, the clean build time.
- A written evidence format for results that need a real GPU, and a job that validates such a report when it is posted.
- Caches that keep a warm PR run well under the cold time.

**Non-goals** (#142 "left for later" and the brief): paid analyzers, release and packaging pipelines (S53), sharding across machines, a Linux job before S58 links, repository settings and secrets (the owner sets them; section 12 lists what to set).

**Anti-goals**

- A gate that fails on noise. A performance gate that cannot tell a 10% regression from runner jitter is worse than none (section 8; no CI perf gate runs now, owner, 2026-12-04, Q-007).
- A gate that stays pending. No required workflow uses a workflow-level `paths` filter, because GitHub then leaves the required check pending and blocks the PR (docs.github.com, workflow syntax).
- Absolute numbers compared across machines (research [9], ignored).
- Disclosing a vulnerability through CI output (section 10).

## 4. Runner classes

A runner class is a name for a kind of runner, and it is the key the performance baselines are stored under (section 8). The image name is written in `runs-on` in each job, because GitHub cannot read it from `env`; `ci/toolchain.yaml` and the composite action hold everything else. Bumping the image is a search-and-replace over the workflows in one commit.

| Class | Runs on | Used for | State |
|---|---|---|---|
| `hostedWin` | GitHub-hosted `windows-2025`: 4 CPU, 16 GB RAM, 14 GB SSD; free and unlimited for public repositories | all build, test, tidy, fuzz and gpu (lavapipe) jobs; the only runner class to start with (owner, 2026-12-04, Q-003) | **Decided** (Q62.1) |
| `hostedLinux` | GitHub-hosted `ubuntu-24.04` | evidence validation, docs publishing glue; later the Linux clang and TSan job once S58 links | **Proposal** |
| `workstation` | a developer machine; not a CI runner | evidence that needs a real GPU (section 9); each developer checks the discrete GPU side on their workstation (owner, 2026-12-04, Q-003) | **Decided** (Q62.1) |
| `selfHosted` | reserved, not used | nothing | **Decided** (owner, 2026-12-04, Q-003): "So we only start with standard hosted runners and may extend in the future." The #38 self-hosted bullet is superseded. |

Limits that shape the jobs: 6 h per job, 20 concurrent jobs on the Free plan, 14 GB SSD per runner (docs.github.com, checked 2026-12-03). **Spike S1** measures whether a Debug and a RelWithDebInfo tree of editor plus all tests fit in the disk; if not, the job builds on the runner's second drive *(unverified that one exists)* or drops `/Z7` debug info in CI.

## 5. Toolchain on the hosted runner

The `windows-2025` image ships Visual Studio 2022 (17.14), standalone LLVM 20.1.8, Ninja 1.13.2 and CMake 3.31.6; sccache is not on the image (runner-images readme, image 20261124). The engine needs clang-cl 22 for named modules and the MSVC toolset the owner builds with (`HELIOGRIM_MSVC_TOOLSET_DIR`, 14.52 from Visual Studio 18).

- **Proposal**: a composite action `.github/actions/toolchain` installs pinned versions of LLVM (official release), sccache, and in jobs that need it the Vulkan validation layer and lavapipe. Every download is pinned by version and SHA-256 and cached under a `toolchain-<hash of the pin file>` key. Pins live in one file, `ci/toolchain.yaml`, so a bump is one reviewed line.
- **Spike S1** (first task of W62.2): on `windows-2025`, does LLVM 22 clang-cl build `import std;` against the image's MSVC STL, or must the Visual Studio 2026 build tools be installed? The runner docs link the label to a VS 2026 readme while the image readme lists VS 2022 *(unresolved)*. The spike prints `clang-cl --version`, the STL version and the time each install costs.
- **Builder's call**: CI uses the MSVC toolset on the image unless Spike S1 shows `import std;` fails with it; then it installs the Visual Studio 2026 build tools (14.52, matching `HELIOGRIM_MSVC_TOOLSET_DIR` locally). `msvc-check` uses the same toolset as the clang-cl jobs. A toolset different from the owner's can find or miss STL-version issues; the toolset in use is printed in every job summary.
- `HELIOGRIM_USE_COMPILER_CACHE` is ON by default and switches debug info to embedded `/Z7` once sccache is on `PATH`; S1 measures disk use with that setting, as CI will run it.
- **Engine CMake changes needed by CI** belong to the chunk that needs them, each as its own atomic commit (**Proposal**): W62.2 the C++ launcher option (7.1) and the asset pin (Q-006); W62.3 a `Sanitizers.cmake` change that takes the ASan runtime from the compiler's own resource directory (`clang-cl --print-resource-dir`) instead of `$ENV{VCToolsInstallDir}/../../Llvm` (`cmake/Sanitizers.cmake:59-64`), which does not hold a separately installed clang-cl 22. Test labels stay W61.2's.
- Configure uses the same flags as the local build (CLAUDE.md), `-DHELIOGRIM_ASSETS_FORCE_HTTPS=ON`, and `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` for `vendor/ogg`.

## 6. Workflows and jobs

```hg-diagram
flowchart LR
  PR[pull request] --> BT[build-test.yml]
  PR --> TD[tidy.yml]
  M[push to master] --> BT
  M --> DC[docs.yml]
  N[schedule 02:00 UTC] --> NI[nightly.yml]
  IC[issue or PR comment] --> EV[evidence.yml]
  BT --> G1{{gate: build + unit + module}}
  TD --> G2{{gate: new tidy findings}}
  NI --> R[nightly report and issues]
  EV --> L[label evidence valid or invalid]
```

| Workflow | Trigger | Jobs (runner class) | Gate |
|---|---|---|---|
| `build-test.yml` | `pull_request` against any base branch (stacked PRs target feature branches), `push` to `master`, `workflow_dispatch` | `build (Debug)`, `build (RelWithDebInfo)` (`hostedWin`, matrix); each configures, builds `Heliogrim-Editor` and `Heliogrim-AllTests`, runs the scope selection below; `gate` (always runs, needs the others) | required: `gate` |
| `tidy.yml` | `pull_request` | `tidy` (`hostedWin`): configure Debug, build only the objects of the changed `.cpp` files (Ninja then builds the module interfaces they import), run clang-tidy on those files, compare with the baseline (section 7) | required: `tidy` |
| `nightly.yml` | `schedule` daily, `workflow_dispatch` | `sanitize`, `fuzz`, `gpu`, `perf` (pending CI-4, owner, 2026-12-04, Q-007), `msvc-check`, `codeql`, `clean-build-time` (all `hostedWin`), `report` (`hostedLinux`) | not a PR gate; failures open or update issues (section 10) |
| `docs.yml` | `push` to `master`, `workflow_dispatch` | `reference` (`hostedWin`): generate the reference per W64.1, upload as artifact | none; publishing model open (Q-005, section 13) |
| `evidence.yml` | `issue_comment` (created, edited) | `validate` (`hostedLinux`) | none; labels and replies (section 9) |

`evidence.yml` is a fifth file beyond the work page's four. Q62.1 asks for "the CI job that validates an attached report", and that job's trigger is a comment, not a PR or a schedule, so it cannot share a file with the others (**Proposal**).

**Scope labels**: today only `Engine.Graphics.Gpu.Test` carries a CTest label (`gpu`; `cmake/MakeTestProject.cmake:138`), so `-L "unit|module"` would select nothing, and ctest exits 0 when no test matches. Until W61.2 tags the tests, the PR jobs run `ctest -LE gpu --no-tests=error` (every registered test except the GPU bundle, which is still registered though left out of `Heliogrim-AllTests`); benchmarks stay out because they are `DISABLED_`. W62.2 switches to `-L "unit|module" --no-tests=error` in the same PR that W61.2's labels land in, or right after. `--no-tests=error` stays in every ctest call so an empty selection fails the gate. The design stays flexible and robust enough to support different profiles of test suites that span everything (owner, 2026-12-04, Q-003). How the profiles are named is CI-3; nothing here builds on a naming.

**Concurrency**: PR runs use `concurrency: { group: <workflow>-<PR number>, cancel-in-progress: true }`; `master` and nightly runs never cancel each other.

**Not in the matrix yet**: the template project against the SDK (S53), the Linux clang job with TSan (S58), the `scene` and `workflow` scopes (S59, S54). Each is a new job in the existing files when its system exists.

**Intermediate commits** (D9): CI builds the PR head. Every commit building is checked at landing with `git rebase --exec` (work and release guide); CI does not build each commit (**Proposal**, revisit once warm builds are cheap).

## 7. Caching and static analysis

### 7.1 Caches

GitHub cache: 10 GB per repository, entries unused for 7 days are evicted, a PR run reads caches of its own ref and of `master`, and only trusted events (push, schedule, dispatch) write the `master` scope (docs.github.com, 2026-12-03). So `master` pushes and the nightly warm the caches, and PRs only read them.

| Cache | Key | Content | Notes |
|---|---|---|---|
| Toolchain | `toolchain-<hash ci/toolchain.yaml>` | LLVM, sccache, validation layer, lavapipe | about 1-2 GB *(unverified)* |
| Vendor build | `vendor-<config>-<hash of vendor/**/CMakeLists.txt and pins>` | `vendor/*/bin`, `vendor/*/compile`, `vendor/*/include`, `vendor/*/.signature`, as the GitLab jobs did | third-party code changes rarely |
| Test assets | `assets-<commit of vendor/assets>` | the fetched asset checkout | content-addressed by the asset repository commit (#142 "content-addressed test asset cache") |
| Objects | sccache GHA backend (`SCCACHE_GHA_ENABLED=true`) | C objects today; C++ objects if Spike S2 passes | shares the 10 GB |
| Fuzz corpora | `corpus-<target>-<run id>`, restored by prefix | minimised corpus per target | nightly only; from W61.3 on, since the in-tree mutation driver keeps no corpus folder |

**Object cache for C++.** Today `HELIOGRIM_USE_COMPILER_CACHE` launches only the C compiler through sccache, because sccache inlined the `@*.modmap` response files into one command line beyond the Windows limit (os error 206; `cmake/CompileOptions.cmake`). sccache 0.20.0 passes long command lines through a response file again, which fixes os error 206 (release notes, #3026), and the README lists partial support for C++20 named modules with Clang (`-fmodule-file=`, `-fmodule-output=`). Whether that covers clang-cl's driver mode is *unverified*. **Spike S2**: with sccache ≥ 0.20, set the C++ launcher on one bundle and check that hits occur and that an edited module interface invalidates its importers. If it passes, W62.2 adds a separate option for the C++ launcher, so the local default stays as it is until the owner switches it. If it fails, C++ objects are not cached. Restoring a Ninja tree with fake timestamps is rejected: it rebuilds wrongly or not at all when the cache and checkout disagree. ccache is no alternative (its manual: no C++20 module support).

### 7.2 clang-tidy gate (`tidy.yml`)

- clang-tidy reads `compile_commands.json`, whose entries refer to `@*.modmap` files and BMIs that exist only after the build. So the job builds the objects of the changed files first (forum and CMake discourse reports; no dedicated module support in clang-tidy). Whether clang-tidy accepts clang-cl driver commands with modmap files is **Spike S3**.
- Profile and checks: the repository-root `.clang-tidy`. One already exists (about 14 KB, a tuned check list); W63.1 decides whether it is replaced or extended toward the work page's profile (`bugprone-*`, `cert-*`, `cppcoreguidelines-owning-memory`, `performance-*`), and the baseline is generated from whatever W63.1 leaves there.
- **Baseline**: clang-tidy has no baseline mechanism of its own. `ci/tidy-baseline.txt` (written by W63.1) holds one line per existing finding: `<path>|<check>|<message>`, without line numbers so edits above a finding do not invalidate it, kept as a multiset. The gate runs on whole changed files and fails on every finding whose key is not covered by the baseline count, printing `path:line:col: check: message` (#142: "fails naming the line"). A fix that removes a finding must also remove its baseline line; the job warns when the baseline has stale entries for changed files (**Proposal**).
- The baseline is pinned to the clang-tidy version in `ci/toolchain.yaml`; a version bump regenerates it in the same PR.

### 7.3 CodeQL

Q62.3 decides CodeQL. GitHub offers `build-mode: none` for C/C++ (public preview since 2025-06), with lower accuracy when it guesses dependencies; support for named modules and `import std;` is *unverified*, and so is how it behaves with clang-cl under a traced build. **Proposal**: a `codeql` job in `nightly.yml`, not a PR gate, starting with `build-mode: none`. **Spike S4** compares its alert count and parse errors with a traced Debug build of three bundles. It becomes a PR gate only after the owner sees a clean week.

## 8. Performance bands

**Ruling (owner, 2026-12-04, Q-007)**, option B and other: "I would like to have perf-reports/gates, but right now this is not realistic. And duplicating runner time is not in budget right now. So we rely on reviewers making the required perf-check and also the PR creator should provide an initial A:B perf report when touching systems." Option A (in-job A/B, perf job builds twice) is not chosen. Option B's row reads "Store baseline numbers per runner class ... Needs a fixed machine (workstation or self-hosted, see Q-003)"; its consequence line reads "If you pick B: the perf gate moves to the workstation evidence path."

So reviewers make the required perf check, and the PR author provides an initial A:B perf report when the PR touches systems (owner, 2026-12-04, Q-007). Q62.2's band (p95 within 10%) stays a ruling in force. The report content, the systems, the way the check is required, any CI perf job and where the per-runner-class baseline numbers are kept are open: CI-1 to CI-6 (section 13). Section 8.1 is kept as written and waits on CI-4.

### 8.1 Scenarios

Q62.2 names transform update, IO 1,000-request and scheduler fan-out. Existing code: `Performance.Test/TransformBenchmark.cpp` (gtest, `DISABLED_`, prints `ns/op`), `Engine.IO.Dispatcher.Test` `IoSystemBench.DISABLED_*` (throughput and burst), `Performance.Test/LaneFloodBenchmark.cpp` (lane flood, closest to a fan-out). W62.3 turns each into a scenario with a stable id (`transform.update`, `io.request1000`, `scheduler.fanOut`) that writes its samples as YAML through one helper. A scenario runs only in RelWithDebInfo (owner rule: optimized builds only).

### 8.2 Removed

The interleaved in-job A/B, the stored `baselineCommit`, the A/A calibration and the nightly comparison of `master` head against a stored commit are removed from this design (owner, 2026-12-04, Q-007). Stored baseline numbers per runner class stay, as option B reads: "Store baseline numbers per runner class ... Needs a fixed machine (workstation or self-hosted, see Q-003)". Where they are kept and who updates them is CI-6. The evidence format (section 9) is unchanged.

## 9. Workstation evidence report

Q62.1: what needs a real GPU (performance on the GPU, driver behaviour, image quality at scale) is measured on a developer workstation and attached to the issue or PR. Each developer checks the discrete GPU side on their workstation (owner, 2026-12-04, Q-003). Whether the PR author's initial A:B perf report uses this format is CI-1 (owner, 2026-12-04, Q-007).

### 9.1 Format

A comment that contains one fenced block with the info string `hg-evidence`, holding YAML (ADR-0004 text form). Keys are fixed; unknown keys are rejected so no personal data slips in.

```yaml
schema: hg-evidence/1
kind: performance            # performance | driver | imageQuality
engine:
  commit: <40-hex sha>       # candidate
  baselineCommit: <40-hex>   # same machine, same session; required for performance
  buildType: RelWithDebInfo  # performance: RelWithDebInfo | Profile | Release only
  toolchain: clang-cl 22.x
machine:
  id: <sha256 of cpu, gpu, board model strings>   # no host or user names
  cpu: AMD Ryzen 9 5900X
  cores: 24
  ramGiB: 64
  gpu: AMD Radeon RX 9070 XT
  driver: <vendor version>
  os: Windows 11 Pro 10.0.26300
scenarios:
  - id: transform.update
    unit: ns/op
    repetitions: 10
    order: interleaved
    baseline:  { p50: 0, p95: 0, p99: 0, samples: [ ... ] }   # samples optional
    candidate: { p50: 0, p95: 0, p99: 0, samples: [ ... ] }
band: { metric: p95, maxRegression: 0.10 }
harnessReports: [ <test>.report.yaml contents, for imageQuality and driver kinds ]
verdict: pass                # producer's claim; the validator recomputes it
```

`imageQuality` and `driver` reports embed the GPU harness report (`<test>.report.yaml`, [GPU test harness design](gpu-test-harness-design.md) section 5) instead of scenarios. A producer tool that runs the A/B and prints the block belongs to W62.3 (**Proposal**); a block written by hand is valid too.

### 9.2 Validation job (`evidence.yml`)

Runs on `issue_comment` (created, edited) on `hostedLinux` when the comment contains an `hg-evidence` block. It checks out only the default branch's `tools/ci/` scripts, never code from the comment or a PR, and has `permissions: { contents: read, issues: write, pull-requests: write }`.

Checks, each reported by name:

1. The YAML parses with a safe loader, `schema` is known, and there are no unknown keys.
2. `engine.commit` and `engine.baselineCommit` exist in the repository, and the baseline is an ancestor of the candidate.
3. `kind: performance` requires an optimized `buildType` and a `baselineCommit`, and every scenario has `repetitions ≥ 5` and `order: interleaved` (**Proposal** thresholds).
4. When samples are present, the validator recomputes p50, p95 and p99 and rejects a mismatch over 0.5%.
5. It recomputes the band verdict, which must equal `verdict`.
6. Harness reports parse and name the commit.

Result: the label `evidence: valid` or `evidence: invalid` on the issue or PR, plus one reply comment with the recomputed table. Editing the comment re-runs it. The validator is a stdlib Python script plus PyYAML pinned by hash (`tools/ci/evidence.py`), with a self-test over good and bad fixtures in `tools/ci/fixtures/`.

## 10. Nightly layout

| Job | Build | Runs | Budget | On failure |
|---|---|---|---|---|
| `sanitize` | RelWithDebInfo, `SANITIZERS=Address;Undefined` (existing `cmake/Sanitizers.cmake`, `/MD` dynamic ASan runtime) | all tests except `gpu` | 120 min | issue per failing test, signature only (below) |
| `fuzz` | `HG_FUZZ=ON`, ASan; existing targets `Heliogrim.LayoutFuzz`, `Heliogrim.StructuredFuzz`, the loader targets W61.3 adds | each target for `fuzzBudgetSeconds` (default 600), on the in-tree mutation driver on Windows until the `/MD` libFuzzer link works (W61.3) | targets × budget | issue per new crash signature (below) |
| `gpu` | Debug (validation layer is Debug-only today, W26.2 open item 1) | `Engine.Graphics.Gpu.Test` on lavapipe, `VK_DRIVER_FILES` pointing at the pinned `lvp_icd.x86_64.json` | 30 min | issue |
| `perf` | pending CI-4; no two-commit build (owner, 2026-12-04, Q-007) | section 8 | 90 min | issue with the table |
| `msvc-check` | MSVC `cl`, Debug | build only | 120 min | issue, non-gating |
| `codeql` | section 7.3 | | 120 min | alerts in code scanning |
| `clean-build-time` | clean Debug editor, no object cache | records wall time and `ninja -d stats` (S10) | | trend only |
| `report` | | collects every job's summary into one run summary and one YAML artifact | | |

Lavapipe comes from a pinned `pal1000/mesa-dist-win` release, checked by SHA-256 (its packaging licence is *unverified*; Mesa itself is MIT; the check is part of Spike S5). The validation layer comes from a pinned Khronos `Vulkan-ValidationLayers` release or the LunarG SDK. **Spike S5**: `vulkaninfo` on `windows-2025` shows lavapipe as the only device, with the float target format the harness needs. The loader ignores `VK_DRIVER_FILES` in elevated processes, and whether hosted runners run elevated is *unverified*; if they do, the job registers the ICD under `HKLM\SOFTWARE\Khronos\Vulkan\Drivers` instead. Two runs of the same test compare equal, or the contracts' epsilons absorb the difference (Mesa documents no determinism guarantee).

**Nightly issues**: the `report` job opens or updates one issue per failure signature (job, test or crash hash), labelled `ci-nightly`, and closes it when the signature passes three nights in a row (**Proposal**). The issue body holds the numbers, the commit and a link to the run's artifacts; GitHub's API cannot attach files to issues.

**Fuzz crash reproducers**: #142 asks for "an issue opened with the reproducer attached". In a public repository a loader crash may be a vulnerability, and ADR-0014 (binding) routes those through private reporting. Neither artifacts nor caches are private places: downloading an artifact needs only "read access to the repository", which every user has on a public repository (whether anonymous users can download is *unverified*), and "anyone who can open a pull request against your repository can read the contents of caches in the base branch" (docs.github.com, section 16). **Provisional default** until the owner answers Q-004: the public issue carries only the crash signature, the target name and the corpus and seed hash, labelled `security-triage`; the reproducer is uploaded nowhere public, and the crash input never goes into the corpus cache. The sanitizer report and stack stay out of the public run log too (written to a file that is not uploaded; the log prints only the signature), because run logs of a public repository are public as well. How the reproducer reaches a developer (a private advisory created with a token, or reproduction on a workstation from the seed and corpus hash) waits on the owner.

**Sanitizer findings** are treated exactly like fuzz crashes (**provisional**, Q-004 now covers them too): an ASan or UBSan report can describe an exploitable bug. The public issue carries the signature, the test name and the commit only, labelled `security-triage`. No stack goes into the issue, an artifact or the public log: the full test output is written to a file that is not uploaded, and `junit.xml` is not uploaded either.

Scheduled workflows run on the default branch only and are switched off after 60 days without repository activity in a public repository (docs.github.com), so `report` warns in its summary when the last push to `master` is 45 days old.

## 11. Time budget

The owner's clean Debug editor build after the module phase took 274 s wall on a 24-thread workstation (W10.2). A 4-CPU runner is roughly 6× fewer threads. **Proposal**, to be measured and then written into this page by W62.2:

| Run | Target | Hard timeout |
|---|---|---|
| PR, warm caches (vendor and assets hit, objects as far as Spike S2 allows) | ≤ 30 min to `gate` | 60 min per job |
| PR, cold | ≤ 50 min | 90 min per job |
| `tidy`, typical PR | ≤ 20 min | 45 min |
| Nightly, all jobs | ≤ 4 h wall, jobs in parallel | per job (section 10) |

#142's "per-PR set finishes within the stated time" is checked against the warm target; W62.2 records the first ten runs.

## 12. Security and repository settings

- Workflows use `pull_request`, never `pull_request_target`; the default `GITHUB_TOKEN` permission is `contents: read`, and jobs widen it only where they write (nightly issues, evidence labels).
- Third-party actions are pinned by commit SHA; tools are downloaded by pinned version and SHA-256 rather than through actions that fetch "latest" (one lavapipe install action was reported to do so).
- No secrets are needed for build-test, tidy, nightly or evidence. docs.yml publishing is Q-005.
- **For the owner to set after W62.2 lands** (out of scope here): required checks `build-test / gate` and `tidy / tidy` on `master`; labels `ci-nightly`, `security-triage`, `evidence: valid`, `evidence: invalid`; GitLab runners and the mirror retired (#38 last bullet) once the first green week is in. The `perf` label is dropped with `perf-ab` (owner, 2026-12-04, Q-007).

## 12a. Calls for owner confirmation

These are this design's calls where it goes beyond the rulings. Accepting the design accepts them.

- **PR trigger: any base branch.** `build-test.yml` and `tidy.yml` run on every PR, not only PRs into `master` (builder's call: stacked PRs target feature branches). Against Q62.1's "without stressing the runners": hosted runners are free for public repositories and limited to 20 concurrent jobs, and the concurrency groups (section 6) cancel superseded runs, so the cost is queue time, not money.
- **`evidence.yml` is a fifth workflow.** The work page's Code design row names four (`build-test.yml`, `nightly.yml`, `tidy.yml`, `docs.yml`). Q62.1 needs a comment-triggered validation job, which cannot share a file with them (section 6). Acceptance of this design covers it.

## 13. Open for the owner

Provisional IDs; the orchestrator assigns global Q numbers.

| ID | Question | Provisional default in this design |
|---|---|---|
| Q-004 | Fuzz crash reproducers and sanitizer findings: public issue with reproducer (#142 text), or reproducer transport through a private draft security advisory (needs a token secret) or through workstation reproduction from seed and corpus hash? | Public issue with signature, target, corpus and seed hash only, `security-triage` label; reproducer uploaded nowhere public; transport waits on this answer. Covers sanitizer findings too (section 10): signature, test name and commit only, no stack anywhere public |
| Q-005 | docs.yml: push the reference into the Pages repository (needs a cross-repository secret), or the Pages workflow pulls the engine artifact (no secret, *unverified* that its token may read it)? | Pull model, proven by a spike in the plan's appendix (W64.2 notes); fallback (deploy key on the Pages repository) only with the owner's go; no secret created |
| Q-006 | Test assets: `vendor/assets/CMakeLists.txt:21` fetches from the self-hosted GitLab host that #38 retires, at the moving `develop` branch. Is that host reachable from GitHub-hosted runners without credentials, does the asset repository move to GitHub, and may the engine pin an asset commit? | S1 checks reachability; W62.2 pins the asset commit (so the cache key stays stable; the perf A/B is removed, owner, 2026-12-04, Q-007); a move is the owner's |
| CI-1 | What must the PR author's initial A:B perf report contain (owner, 2026-12-04, Q-007)? (a) the `hg-evidence` performance block of section 9: effort low (format exists; the producer tool is W62.3 work), runtime none, risk low. (b) A free-form table in the PR description with baseline and candidate p50, p95, p99, machine and build type: effort none, runtime none, risk unequal reports. (c) (a) plus `evidence.yml` as a required check: effort medium, runtime one small `hostedLinux` job per comment, risk a gate on a report made elsewhere. | (a), not required as a check |
| CI-2 | Which systems count as "touching systems" (owner, 2026-12-04, Q-007)? (a) The three Q62.2 systems: transform update, IO dispatcher, scheduler: effort low, runtime none, risk other hot paths are missed. (b) A tracked path-to-system list: effort medium, runtime one changed-files step, risk the list goes stale. (c) The reviewer decides, no list: effort none, runtime none, risk uneven calls. | (c) |
| CI-3 | How are the test-suite profiles named (owner, 2026-12-04, Q-003)? (a) The CTest scope labels W61.2 adds (`unit`, `module`, `scene`, `gpu`, `workflow`) are the profile names: effort none, runtime none, risk a label names a kind of test, not a kind of run. (b) A tracked `ci/profiles.yaml` mapping a profile name to labels and jobs: effort medium, runtime none, risk a second naming layer beside the labels. (c) One workflow per profile: effort high, runtime more queue time, risk duplicated setup. | (a) |
| CI-4 | Does any CI perf job remain (owner, 2026-12-04, Q-007)? (a) None; reviewers and PR reports only: effort none (the perf work leaves W62.3), runtime none, risk regressions outside reported areas go unseen. (b) A nightly report-only job, one build on `hostedWin`, no gate: effort medium, runtime one RelWithDebInfo build and run per night, risk hosted-runner noise misleads trend readers. (c) A manual `workflow_dispatch` job: effort low, runtime only when started, risk nobody starts it. | (a) |
| CI-5 | How is the reviewers' perf check made "required" (owner, 2026-12-04, Q-007)? (a) A checklist line in the PR template: effort low, runtime none, risk it is ticked without a look. (b) A label set by the reviewer and checked by `gate`: effort medium, runtime one small step, risk the label is set without a look. (c) A code-owner review for the systems of CI-2: effort medium, runtime none, risk blocks small PRs and needs a list. | (a) |
| CI-6 | Where, and in which form, are the per-runner-class baseline numbers of option B kept on the workstation evidence path, and who updates them (owner, 2026-12-04, Q-007, option B: "Store baseline numbers per runner class ... Needs a fixed machine (workstation or self-hosted, see Q-003)")? (a) A tracked file per workstation machine id, updated by the PR author in the PR that changes a measured system and reviewed there: effort medium, runtime none, risk numbers go stale when hardware or driver changes. (b) One pinned issue per runner class holding the latest `hg-evidence` performance block, updated by the reviewer who accepts a report: effort low, runtime none, risk numbers are hard to find and not versioned with the code. (c) A file in the Pages repository per machine id, updated by the owner by hand: effort low, runtime none, risk updates lag behind the code. | (a) |

CI-1 to CI-6 are new. Q-003 and Q-007 left these details open (owner, 2026-12-04, Q-003; owner, 2026-12-04, Q-007). Effort, runtime cost and risk are compared in each row. Nothing in this design builds on a default.

**Resolved, no longer open.** Q-003 (#38 self-hosted servers) went to section 4 (rows `hostedWin`, `workstation`, `selfHosted`) and to the profile sentence in section 6: option A, "Drop the bullet for now; hosted runners only"; the #38 bullet is superseded (owner, 2026-12-04, Q-003). Q-007 (perf gate as an in-job A/B) went to section 8: option B and other, reviewers make the required perf check and the PR creator provides an initial A:B perf report when touching systems (owner, 2026-12-04, Q-007). The gap once listed under Q-007 (a slowing PR could merge unflagged) is answered by that ruling; its open details are CI-1 to CI-6.

## 14. Spikes and what they unblock

| Spike | Question | Unblocks |
|---|---|---|
| S1 | LLVM 22 + MSVC STL on `windows-2025`, install time, disk fit | every `hostedWin` job |
| S2 | sccache ≥ 0.20 on clang-cl named-module compiles: hits and invalidation | C++ object cache |
| S3 | clang-tidy on clang-cl commands with `@modmap` after building only the changed objects | `tidy.yml` |
| S4 | CodeQL `build-mode: none` against a traced build | `codeql` job, later gate |
| S5 | lavapipe on `windows-2025`: device list, float target, elevation, repeatability | `gpu` job (W26.3) |

## 15. Work packages

| Chunk | Takes from this design |
|---|---|
| W62.2 | Spikes S1-S3, composite toolchain action, `build-test.yml`, `tidy.yml` with the baseline compare script, caches, the time-budget measurement |
| W63.1 | `.clang-tidy`, `ci/tidy-baseline.txt` |
| W62.3 | `nightly.yml`: sanitize, fuzz, perf (pending CI-4: scenario helper; pending CI-6: where the per-runner-class numbers are kept; A/B runner, `baselineCommit` and calibration removed, owner, 2026-12-04, Q-007), msvc-check, codeql (S4), clean-build-time, report and issue handling; `evidence.yml` and `tools/ci/evidence.py`; the evidence producer tool |
| W26.3 | Spike S5, the `gpu` job |
| W61.3 | Loader fuzz targets, run by the existing `fuzz` job |
| W61.2 | CTest labels `unit`, `module`, `scene`, `gpu`, `workflow` |
| W64.2 | `docs.yml` after W64.1 and Q-005 |

W26.3 and W64.2 are not tasks of the plan: it carries notes for them in an appendix ("Notes for W26.3 and W64.2 (not tasks of this plan)"). The implementation plan with the workflow files is untracked in the engine checkout: `docs/superpowers/plans/2026-12-03-ci.md`.

## 16. Sources (checked 2026-12-03)

- GitHub-hosted runners, limits, dependency caching, events that trigger workflows, protected branches, REST issues: docs.github.com.
- `windows-2025` image readme, image 20261124: github.com/actions/runner-images.
- sccache README (C++20 modules caveat) and v0.20.0 release notes (#3026, #3053): github.com/mozilla/sccache.
- ccache manual (no C++20 module support): ccache.dev.
- clang-tidy docs (suppression only, `clang-tidy-diff.py`, `run-clang-tidy.py`): clang.llvm.org/extra/clang-tidy.
- CodeQL for compiled languages, `build-mode: none`: docs.github.com; GitHub changelog 2025-06-03.
- Vulkan loader driver interface (`VK_DRIVER_FILES`, elevation): github.com/KhronosGroup/Vulkan-Loader `docs/LoaderDriverInterface.md`.
- Mesa 26.3.0 release notes (lavapipe Vulkan 1.4 API), Mesa environment variables (`LP_NUM_THREADS`): docs.mesa3d.org.
- Artifact and cache access: docs.github.com "Downloading workflow artifacts" (read access required), "Caching dependencies" (base-branch caches readable by anyone who can open a PR), "GITHUB_TOKEN" ("permissions are limited to the repository that contains your workflow"; whether it can download another public repository's artifacts is *unverified*, Q-005 spike).
- Mesa Windows builds: github.com/pal1000/mesa-dist-win releases (26.3.1).
