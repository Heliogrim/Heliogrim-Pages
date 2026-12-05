# Code Documentation (Exploration)

**Status**: exploration. Nothing here is decided. Accepted parts move to an ADR in [`adr/`](../decisions/adr/README.md), processed in the engine project. Option C was spiked on 2026-12-03 (W64.1), in review: see [clang-doc spike results](#clang-doc-spike-results-2026-12-03).

**Date**: 2026-11-05.

## Constraint

The engine source stays free of documentation-tool annotations. Doxygen, and other tools including tree-sitter based ones, were tried on this code base and produced nothing usable (owner's report; the attempts are not reproduced here). The code itself is the primary reference; the site adds orientation, not a mirror of every file.

## What is needed

1. **Orientation**: which modules exist, how they relate, where a system starts.
2. **Searchable**: a reader can find a type or a concept from the site search.
3. **Consumable**: a short page per system, not a generated page per symbol.

## Options

| # | Option | Annotations | Accuracy on this code | Status |
|---|--------|-------------|-----------------------|--------|
| A | [Module map](modules.md) generated from the CMake targets | none | exact, it reads the build's own declarations | **done** |
| B | Hand-written [system pages](../systems/index.md) with permalinks to the verified commit | none | as good as the author, and dated | started, three stubs |
| C | Compiler-accurate symbol index from `compile_commands.json` (for example `clang-doc` from LLVM, or a script on the clang AST) | none | **unverified**: it parses like the compiler, which the heuristic tools do not, but template-heavy code and MSVC-only constructs may still fail | spike needed; spiked 2026-12-03 (W64.1): fails on `Engine.Common`, passes on `Engine.Event`, see [results](#clang-doc-spike-results-2026-12-03) |
| D | Rely on GitHub code navigation and search, link with permalinks | none | **unverified** for this code base | free to try |
| E | A self-hosted code search service | none | exact text search, no semantics | heavy, not proposed |

Options A and B cost nothing in the engine. C is the only route to a symbol-level reference.

## Proposed change

1. Keep A running: regenerate the module map in CI from a pinned engine commit (today it is run by hand with `tools/gen_modules.py`).
2. Write B for the systems readers ask about first, starting with the render graph.
3. Run a time-boxed spike on C against three modules of different style (for example `Engine.Common`, `Engine.ACS`, `Engine.Graphics.RenderGraph`). It passes only if the output names the right types, members and base classes for a fixed sample of symbols, with no change to the engine source. If it fails, the symbol level is dropped and the code stays the reference.

## Decisions needed

- Whether a symbol-level reference is wanted at all, or the module map plus system pages is enough.
- Where the pinned engine commit comes from for CI (a ref in this repository, or the engine's default branch).
- Whether publishing excerpts or generated output of the engine source is acceptable while the engine repository carries no `LICENSE` file.

## clang-doc spike results (2026-12-03)

**Status**: W64.1 spike done, in review. Nothing is adopted; every choice below is an owner call. Worktree `spike/clang-doc` at engine commit `54e630cc8`; spike output stayed untracked in the worktree (`spike-out/`) and is not published.

**Verdict**: by the fail criteria fixed before the first run, `clang-doc` **fails** on this code base. `Engine.Event` passes subject to call 7; concepts appear only in the JSON output. `Engine.Common` fails F2: two of five sample types are absent from every output (`hg::IsOpt`, the managed type), and `hg::Guid` has wrong members (section 5). The headers that crash are not self-contained when parsed alone, so the verdict may be caused by the spike's method; call 6 asks for a fair retry before the verdict is kept. The Doxygen comparison is triggered, but Doxygen is not installed: the comparison is described below and stops there (calls 1 and 2).

### 1. Tool facts

- **Version**: `clang-doc.exe` (30.8 MB) ships with the Visual Studio bundled LLVM in `C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin`, beside `clang-cl`. `clang-doc --version` reports LLVM 22.1.3; `clang-cl` is 22.1.3 (`e9846648fd61`). Versions match, so the run part was allowed. Nothing was installed.
- **Formats** in this build (`--help`): `yaml`, `md`, `html`, `json`. The [clang-doc documentation](https://clang.llvm.org/extra/clang-doc.html) lists only `yaml`, `md` and `html`; `json` is known only from the local `--help`.
- **Options used**: `-p <build path>`, `--public` ("Document only public declarations.", same text in `--help` and the documentation page), `--format`, `--output`, `--source-root`, `--extra-arg`, `--extra-arg-before`. The documentation says the tool "requires a compile command database for your project".
- **Compile database**: `-p <build-dir>` reads the `compile_commands.json` the CMake configure writes. Its entries are clang-cl (MSVC-style) command lines and carry `@...modmap` response files, so the bundle's module interfaces (BMIs) and those of its imports must be built before `clang-doc` can parse anything. For a file not in the database (a header), `clang-doc` uses an interpolated command from a sibling `.cpp`, modmap included.
- **System headers**: the engine source root arrives in the compile commands as `-imsvc <worktree>\src`, so engine headers arrive as system headers. `clang-doc` may skip declarations from system headers (not verified; not traced in its source). That may also explain why the interface-unit and umbrella routes map only `Engine.Asserts` (not verified). Adding `--extra-arg-before=/I<src>` did not change the umbrella result (8 infos). That retry did not test the hypothesis: clang may drop a user include directory that is also given as a system directory (reviewer's knowledge; not verified, no source). The untried test is to rewrite `-imsvc` to `/I` for `src` in the spike's own database (`spike-out/db`); see call 6 and the open checks.
- **Injected flag**: every run prints `warning: unknown argument ignored in clang-cl: '-fparse-all-comments' [-Wunknown-argument]`. `clang-doc` adds the GCC-style flag, and the clang-cl driver drops it. Passing `--extra-arg=/clang:-fparse-all-comments` is the clang-cl spelling; it changed nothing for the interface-unit run and was kept for the header runs.
- **HTML**: the `html` generator needs Mustache templates in `bin\..\share\clang-doc\`; the Visual Studio LLVM ships none (see failure 4).
- **Limits seen**: declarations in an `export module` purview, or imported from a BMI, are not mapped (cause not traced in the `clang-doc` source). A fatal parse error crashes the process and loses the whole run instead of skipping the file. Concepts and `requires` parse (JSON shows them); module names and `export` are not represented in any format.

### 2. The two bundles

- **Leaf: `Engine.Event`**: 13 headers, 2 `.cpp`, links only `Engine.Common` and `Engine.Asserts`; 97 `/**` blocks, 3 concepts. Why: ARCHITECTURE.md describes it as the event bus, and it links only `Engine.Common` and `Engine.Asserts`; real doc comments.
- **Templates and concepts: `Engine.Common`**: 113 headers, 16 `.cpp`, 13.9k lines, 23 concepts, 155 `requires`, 482 `template<`, 486 `/**` blocks. Why: ARCHITECTURE.md (line 22) lists it as the foundation (containers, `Managed`, `Opt`, math, ids), so the largest generic public surface, and this page's own first spike candidate.

Both are named modules generated by `cmake/MakeLibraryProject.cmake` (lines 29-33). Which bundles form the public surface of a real run is owner call 4.

### 3. Fail criteria (fixed before the first run)

"Fails" is not defined by a ruling; these criteria were written to the ledger before the first `clang-doc` run. They precede the first run by ledger order only: the ledger has no timestamps and is not versioned.

- **Fixed sample (10)**: `Engine.Event`: `hg::Event`, `hg::StatelessEvent`, `hg::StatefulEvent`, concept `hg::IsStatefulEvent`, template `hg::StatefulEventEmitterBase` (`EventEmitter.hpp:44`). `Engine.Common`: template `hg::Opt`, partial specialisation `hg::Opt<Ty_&>`, concept `hg::IsOpt`, struct `hg::Guid`, one managed type (`AtomicRefCountedIntrusive.hpp`, primary class).
- **Hard fail (mechanical)**:
    - F1: no output for a bundle with the shipped tool, the existing compile database and command-line adaptation only (`--extra-arg`, `-p`, file list), after a full build of the bundle's BMIs.
    - F2: a sample type is absent from the output, or its members or base classes are wrong (the pass test in "Proposed change" 3 above). The `Engine.Event` pass relies on `yaml` and `md` for the classes and on `json` for the concept `hg::IsStatefulEvent`; `yaml` and `md` emit no concept record.
    - F3: the `/**` contract comment on a sample type or member does not appear in its output (issue #144: "contract comment rendered").
    - F4: running `clang-doc` requires a source change.
- **Not a fail, an owner call**: output that passes F1-F4 but is poor (templates, concepts or `requires` shown badly, no module or `export` visibility, internals not filtered, broken cross-links, unusable for the site). Only F1-F4 trigger the Doxygen comparison.

### 4. Failures

The ledger records the options of each run; the command lines below are rebuilt from those options (cwd = build dir `cmake-build-debug-visual-studio-clang`, `-p .`, `--source-root=<worktree>`, output under `spike-out/`). Messages are verbatim from the `*.err.txt` files.

1. **Interface unit maps no `Engine.Event` declaration** (exit 0, 1.4 s, 408 MB): `clang-doc -p . --source-root=<worktree> --public --format=md --output=<worktree>/spike-out/event-md modules/Engine.Event.cppm`. Output: "Reducing 8 infos", only `Engine.Asserts` declarations (`hg::ErrorPanicFn`, `assert_compile_error`, `todo_runtime_error`, `hg::panic_details::PanicErrorSink`). Same 8 infos without `--public` and with `--extra-arg=/clang:-fparse-all-comments`. On `Event.cpp` and `GlobalEventEmitter.cpp` (which `import Engine.Event;`): 9 infos, 3 s, 420 MB.
2. **`Engine.Common` headers as one run crash** (exit -1073741819 = `0xC0000005`, after 0.4-0.5 s at file 2 of 113, 38 MB): `clang-doc -p . --source-root=<worktree> --public --extra-arg=/clang:-fparse-all-comments --format=yaml --output=<worktree>/spike-out/common-yaml <113 headers of src/Engine.Common>` (the same with `--format=md`). Message: `X:\...\src\Engine.Common\Algo\..\Memory/__fwd.hpp(6,51): error: use of undeclared identifier 'std'`. The header is not self-contained when parsed alone: it relies on the generated umbrella's `import std;`. That is an input condition of the spike's method, not a tool defect. The tool's own defect is the crash on errors: it does not skip the file and continue.
3. **Force-included prelude crashes** (exit `0xC0000005` after 1 s, 224 MB): the same command plus `--extra-arg=/FI<worktree>/spike-out/prelude.hpp`, the prelude being `import std;` outside the source tree. Message: `X:\...\spike-out\prelude.hpp(2,8): fatal error: module 'std' not found`. File 1 (`Algo/Copy.hpp`) was processed with the prelude; only file 2 (`Algo/FirstOf.hpp`) failed with this message (`spike-out/common-pre-yaml.err.txt`). A possible cause is the relative `-fmodule-file` paths in the modmap (the copy in `spike-out/db/Common.modmap` shows `std=CMakeFiles\@cmake_cxx_std@synth_0.dir\70b2301d7307.bmi`); not verified. So this result is not proof that a prelude cannot work.
4. **HTML has no templates** (exit 1): the `Engine.Event` header run with `--format=html`. Message: `clang-doc error: 'cannot open file C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\Llvm\x64\bin\..\share\clang-doc\namespace-template.mustache': no such file or directory`. Getting the templates is a download, so owner call 8.
5. **Per-header `Engine.Common` loop** (one process per header, `yaml`, `--public`; 80.6 s total, peak 439 MB). Command, **rebuilt** from the ledger, not copied from a log: for each of the 113 headers, `clang-doc -p . --source-root=<worktree> --public --format=yaml --output=<worktree>/spike-out/common-per/<header> <header>`; the output directory naming and the `-fparse-all-comments` spelling used in this loop were not recorded. Result: 100 exit 0 (36 of them with parse errors), 13 crash `0xC0000005`: 12 with `error: use of undeclared identifier 'std'`, 1 with `error: no template named 'remove_reference_t' in namespace 'std'`. Crashing headers include `Optional.hpp`, `Variant.hpp`, `Meta/Concept.hpp`, `Managed/Rc.hpp`, `Managed/AtomicRefCountedIntrusive.hpp`, `Managed/UniqueRef.hpp`. `Guid.hpp` exits 0 with 20 errors (the error limit). The loop wrote one output folder per header, so a type from a crashing header can still appear through an includer's run (`hg::Opt` does, through `UniqueValue.hpp`).
6. **Umbrella TU maps nothing from `Engine.Common`**: `spike-out/umbrella-common.cpp` is the generated `Engine.Common.cppm` without its module lines, run through an own database `spike-out/db` (the modmap minus `-x c++-module` and `-fmodule-output`). Command, **rebuilt** from the ledger, not copied from a log: `clang-doc -p <worktree>/spike-out/db --source-root=<worktree> --public --format=yaml --output=<worktree>/spike-out/umbrella-yaml <worktree>/spike-out/umbrella-common.cpp`; the output directory name is not recorded. Result: 8 infos (`Engine.Asserts` only), 1.9 s, 423 MB. With `--extra-arg-before=/I<worktree>\src`: still 8. That retry kept `-imsvc` for `src`, so it did not test the system-header hypothesis (section 1). Without the `extern "C++" {}` wrapper: still 8, 1.7 s, 428 MB. Cause unexplained (open check).
7. **Denied**: building an `Engine.Event` umbrella database needed a copy of the build's `Engine.Event.cppm.obj.modmap`; the Bash `grep` reading it from the main checkout's build directory was blocked: "grep from 'X:\Dev\C++\Heliogrim-CLion\cmake-build-debug-visual-studio-clang\...Engine.Event.cppm.obj.modmap' was blocked by a deny rule." Not retried; the `Engine.Event` umbrella was dropped.

**What worked**: passing the bundle's **headers** as inputs. `clang-doc` takes an interpolated command and parses each header textually (the headers guard `import std;` with `#if not defined(HG_MODULE_INTERFACE_UNIT)`). For `Engine.Event` (13 headers, `--public`, `--extra-arg=/clang:-fparse-all-comments`): 29 infos, 0 errors in `yaml`, `md` and `json`.

### 5. Output quality (`Engine.Event`, header route)

Sample check: all five `Engine.Event` sample types present, bases right (`StatefulEvent` inherits `Event`), `/**` comments carried as parsed comment trees (text plus `@author`, `@date`, `@returns` as block commands), with no new comment convention. `Engine.Common`, searched across all 113 per-header folders in `spike-out/common-per/`:

- `hg::Opt`: present, from the `UniqueValue.hpp` run (`common-per/UniqueValue.hpp/1C2E1CFE6948B740FE5B83BC40C2C27557CC3C61.yaml`: `TagType: Class`, `DefLocation` `Optional.hpp:17`, parent `tl::optional<Ty_>`). That run also exits with 20 errors. Its members were not compared with `Optional.hpp`.
- `hg::Opt<Ty_&>`: present, same run (`common-per/UniqueValue.hpp/FA9F83AA2B0964F3A759F7D97899AB89FE6D6BA4.yaml`: `DefLocation` `Optional.hpp:37`, parent `tl::optional<Ty_ &>`, `Specialization` of the primary with parameter `Ty_&`). Members not compared with the source.
- `hg::IsOpt`: absent from every output. The per-header loop wrote `yaml`, which emits no concept record, so this loop could not show it; no `Engine.Common` run in `json` mapped any `Engine.Common` declaration.
- The managed type (`AtomicRefCountedIntrusive`): absent; the name occurs in no `yaml` file.
- `hg::Guid`: present (`common-per/Guid.hpp/9AA64C1245B6F0E50EA571D04AB1814EC1E128FD.yaml`), run with 20 errors. Against `Guid.hpp`: the data members `pre`, `c0`, `c1`, `post` and their types (`u32`, `u16`, `u16`, `u64`) are right, and so are the five constructors and the comparison operators. Three signatures are wrong: `hostToNetwork(ref<u8[16]>)`, `networkToHost(cref<u8[16]>)` and `operator=` show `int` for every `ref<...>`/`cref<...>` parameter and return type. The second `operator=` (the move form) is missing. The errors come from `Memory/__fwd.hpp`, reached through `Wrapper.hpp`, which declares `ref` and `cref`. So `hg::Guid` fails F2 on its members.

Result: two of five `Engine.Common` samples are absent and one has wrong members. F2 still fails for `Engine.Common`. `Optional.hpp`'s own run produced nothing.

Against the issue's check "Given a public type, when the site builds, then its reference page exists with the contract comment rendered":

| Aspect | Result |
|--------|--------|
| Doc comments as written today | carried (`/**` with `@author`, `@date`, `@returns`) |
| Templates | parsed; no template parameters in the MD class heading |
| Concepts, `requires` | in JSON (`hg/index.json`, "Concepts" with constraint text); absent from MD; `bool` printed as `_Bool` |
| Overloads, special members | listed; constructors and destructors shown with a `void` return; `constexpr`, `noexcept`, `override` dropped |
| Namespaces | one file per namespace and record |
| Module names, `export` | not represented in any format |
| Private or internal surface | private dropped with `--public`; protected members still listed |
| Base classes | right; base `Event` tagged "Struct" although declared `class` |
| Cross-links | index links exist (`hg/index.md` 24, `GlobalNamespace` 2); no type-to-type links in MD |

**Good**: the contract comment is carried (`spike-out/event-md/hg/StatefulEvent.md`):

```text
### canceled

*public bool canceled()*

 Check if this event was canceled

**author** Julius

**date** 07.10.2021

**returns** True if it succeeds, false if it fails.
```

**Bad**: a destructor with a return type, from the same file:

```text
### ~StatefulEvent

*public void ~StatefulEvent()*
```

and `bool` spelled `_Bool` in the JSON concept (`spike-out/event-json/json/hg/index.json`):

```text
"ConstraintExpression": "IsEvent<EventType_> && requires (const EventType_ obj) { { obj.canceled() } -> std::same_as<_Bool>; } && ..."
```

**Missing**: the three concepts `IsEvent`, `IsStatefulEvent`, `IsStatelessEvent` appear in the JSON but on no MD page; for `Engine.Common`, `Optional.hpp`'s own run produced nothing (`hg::Opt` appears only through the `UniqueValue.hpp` run), and `hg::IsOpt` and `AtomicRefCountedIntrusive` appear in no output.

### 6. Cost

Measured on the developer workstation: Debug, clang-cl, sccache on (`HELIOGRIM_USE_COMPILER_CACHE`), `-j 7`, worktree at `54e630cc8`. Machine state: the `clice` index had finished before the runs; nothing else was measured (no other load recorded, sccache hit rate unknown).

| Step | Wall time | Peak memory |
|------|-----------|-------------|
| CMake configure | 226.9 s | not measured |
| BMI build `Heliogrim-Engine.Common`, then `Heliogrim-Engine.Event` (warm or incremental, sccache hit rate unknown) | 9.2 s, 1.2 s | not measured |
| `Engine.Event` 13 headers, one process (`yaml` / `md` / `json`) | 16.1 / 16.2 / 15.2 s | 429-430 MB |
| `Engine.Common` 113 headers, one process per header | 80.6 s | 439 MB |
| Interface-unit and umbrella runs | 1.4-3 s | 408-428 MB |

Debug build; these are tool run times, not engine performance.

**ESTIMATE, whole engine**: the worktree holds 1636 tracked headers (`git ls-files "src/*.hpp" | wc -l`). At the two measured rates, 0.71 s per header (`Engine.Common`, per process, includes headers that crashed early, so low) and 1.24 s per header (`Engine.Event`, one process), one serial pass takes about 1636 × 0.71-1.24 s ≈ 19-34 min at about 440 MB per process, plus configure and a build of every bundle's BMIs (not measured for the whole engine). The count covers `.hpp` only (`.inl` and `.h` are not counted). Whether per-header processes would run in parallel on a runner was not checked; the figure is serial. This assumes the other bundles parse like these two, which `Engine.Common` already contradicts.

**Seam to W62.2**: under Q62.1, "GitHub-hosted runners with lavapipe for unit and small automated tests, without stressing the runners. Evidence that needs a real GPU (performance, driver behaviour, image quality at scale) is produced on a developer workstation with the local fixture and benchmark tools and attached to the issue or ticket; W62.1 defines that evidence format and the CI job that validates an attached report. No self-hosted GPU runner for now.", a reference job would need the configure, the BMI build and the 19-34 min estimate on a hosted runner. Whether and where it runs is W62.2's design and owner call 12; nothing is designed here.

### 7. Site integration

From `mkdocs.yml`: theme `material` (mkdocs-material 9.5.50), plugins only `search`, `md_in_html` among the Markdown extensions, an explicit `nav`. **No local render was done**; the notes below are not checked against a built site.

| Option | What enters the site | New plugin or tool | Cost and risk |
|--------|---------------------|--------------------|---------------|
| MD direct | `clang-doc --format=md` pages under a `reference/` folder | none; pages outside `nav` need a nav entry or a nav-generating plugin (owner call 10) | cheapest; carries the defects above: no links, no template parameters, no concepts |
| JSON plus own renderer | a script turns `json` into MD pages (concepts included), `md_in_html` for layout | own script, maintained by the project | fixes concepts, links and headings in one place; the script is code to own |
| HTML | `clang-doc --format=html` copied as static files | Mustache templates download (owner call 8) | its own look beside the Material theme; not tried |
| YAML plus own renderer | as JSON | own script | no gain over JSON |

### 8. Doxygen comparison (triggered, not run)

Doxygen is not on `PATH`, so not installed; installing it is owner call 2. The comparison would need:

- **Tool**: Doxygen from [doxygen.nl](https://www.doxygen.nl/download.html), latest 1.18.0 (13 August 2026), Windows x64 as `doxygen-1.18.0-setup.exe` or `doxygen-1.18.0.windows.x64.bin.zip`. Licence: GNU General Public License, Version 2, June 1991; [doxygen.nl/license.html](https://www.doxygen.nl/license.html) says "under the terms of the GNU General Public License is hereby granted" and "Documents produced by doxygen are derivative works derived from the input used in their production", which "are not affected by this license". The page names no size, so size: **not verified**. Whether generated output may be published is tied to the open licence decision above (the engine repository carries no `LICENSE` file).
- **Configuration only, no source change** (Q64.1, verbatim: "Doxygen is acceptable as a fallback to `clang-doc`, but only if it needs no additional annotations, macros or comment conventions in the source. The code stays as it is; the tool adapts."): a `Doxyfile` outside the engine source with `INPUT` on the same two bundles' headers, `EXTRACT_PRIVATE` left at its default `NO`, and, for template-heavy code, `CLANG_ASSISTED_PARSING = YES` with `CLANG_DATABASE_PATH` on the build directory ([config manual](https://www.doxygen.nl/manual/config.html): "Doxygen will use the clang parser for more accurate parsing at the cost of reduced performance"; it needs a Doxygen built with libclang, which the Windows binaries may or may not be: **not verified**).
- **The same checks**: the ten-type sample, F1-F4, the three excerpts, wall time and memory.
- **Theme**: a Doxygen theme for the site look is a further download and owner call 3.

Stopped here.

### 9. Owner calls

Every call lists its options with cost and a default. New tools and downloads name source, version, licence and size, or say "not verified".

1. **Recommendation: what to do with a symbol-level reference now?** (a) Neither yet: keep options A and B (module map, system pages); no new tool, no symbol-level reference for now. (b) `clang-doc` header route for the bundles that parse, `json` plus an own renderer; cost a script plus partial coverage, `Engine.Common` missing. (c) Run the Doxygen comparison now (needs call 2); cost an install and one spike run, with the risk named in this page's Constraint section: Doxygen "and other tools including tree-sitter based ones, were tried on this code base and produced nothing usable (owner's report; the attempts are not reproduced here)". **Default: (a).** Recommendation: keep (a) until the fair retry of call 6 has run, then choose between (b) and (c) on its result.
2. **Install Doxygen for the comparison?** Q64.1, verbatim: "Doxygen is acceptable as a fallback to `clang-doc`, but only if it needs no additional annotations, macros or comment conventions in the source. The code stays as it is; the tool adapts." It allows Doxygen as a fallback; it does not require an install. The install needs the owner's yes. (a) Yes now, the 1.18.0 zip archive in a tool folder outside the repository, no system installer; cost one download and a spike run of about the same size as this one, against the owner's report that Doxygen "produced nothing usable" on this code base. (b) Not now: wait for the result of call 6's fair retry; cost a delay of the comparison. (c) No; cost the symbol level stays dropped per "Proposed change" 3. **Default: (b).**

    Tension for the owner, not resolved here: "Proposed change" 3 says "If it fails, the symbol level is dropped and the code stays the reference". The W64.1 chunk says "compare with Doxygen plus a theme only if `clang-doc` fails". Both trigger on the same failure and point in different directions.

3. **Add a Doxygen theme for the site look?** Only relevant after call 2. (a) No theme: Doxygen's default HTML, or its XML/Markdown output through an own renderer; cost nil. (b) A third-party Doxygen theme; cost a further download and a look beside the Material theme. No theme is named, so source, version, licence and size are all not verified. **Default: (a)**, decided after the Doxygen run shows what its output needs.
4. **Which bundles form the public surface of a real run?** (a) `Engine.Event` and `Engine.Common`, as in this spike; cheapest, comparable. (b) This page's three, `Engine.Common`, `Engine.ACS`, `Engine.Graphics.RenderGraph`; wider style coverage, more runs. (c) All bundles; the 19-34 min estimate. **Default: (a)** for the Doxygen run, (b) for any adopted tool.
5. **Which output format feeds the site?** (a) MD direct; no tool, carries the defects in section 5. (b) `json` plus an own renderer; a script to maintain, fixes concepts and links. (c) HTML; needs the Mustache templates (call 8) and sits beside the theme. **Default: (b)**, only if call 1 adopts a tool.
6. **`Engine.Common` fails F2 at an unfixed time-box: keep the verdict, or run a fair retry first?** (a) Fair retry before any verdict is kept: for each header, a generated TU outside `src` that carries the umbrella's import block followed by the header's `#include`; an own database with `-imsvc` for `src` rewritten to `/I`; absolute `-fmodule-file` paths; one process per TU, so a crash does not lose the run; outputs merged before the sample check. No source change, so inside F4. Cost: a small generator script (effort not measured; estimate under one working day); run time from the measured per-header rates, 113 × 0.71-1.24 s ≈ 80-140 s for `Engine.Common` plus about 16 s for `Engine.Event`, serial; and build-directory reads. `spike-out/db/Common.modmap` already holds `Engine.Common`'s modmap, but any other bundle's modmap is a read in the build directory, which a deny rule currently blocks (failure 7). The owner must allow that read. (b) Accept the fail; cost a verdict that may be caused by the method (headers parsed alone, `src` as a system directory, relative module paths), not by the tool. **Default: (a).**
7. **How is the `Engine.Event` pass classified?** The pass hides a judgment: the destructor is shown with a `void` return type and the base `Event` is tagged "Struct" although declared `class`, which can be read as wrong members or bases (F2) rather than poor output. (a) Poor, not wrong: the pass stands under F1-F4 and the defects are listed (section 5: `void` on destructors, base tagged "Struct", `constexpr`/`noexcept`/`override` dropped, protected members listed under `--public`, `bool` printed as `_Bool`, no template parameters in the MD heading, concepts absent from MD, no links between types, no module or `export` information); cost nil. (b) Wrong: `clang-doc` then fails on both bundles; cost nil, no extra run, and the verdict becomes unconditional. **Default: (a).**
8. **Download the Mustache templates for the `html` format?** (a) No; HTML stays untried. (b) Yes: the `share/clang-doc/*.mustache` files that match the installed 22.1.3 from the LLVM project, source and licence (the LLVM project licence, Apache-2.0 with LLVM exceptions) not verified, size not verified; cost one download and one HTML run. **Default: (a)**, since call 5 defaults to JSON.
9. **Try a newer `clang-doc`?** (a) No; the installed 22.1.3 matches the compiler. (b) Yes, a newer LLVM release from the LLVM project, outside the repository; version not verified (no newer release was looked up), licence not verified, size not verified (the installed `clang-doc.exe` alone is 30.8 MB); cost a download and a rerun of the Event and Common runs, and a version that differs from the compiler. **Default: (a)** until call 1 shows interest in `clang-doc`.
10. **A nav-generating MkDocs plugin for generated pages?** (a) No plugin: the pages get nav entries written by a small own script into the `nav` of `mkdocs.yml`; cost a script. (b) A plugin that builds the nav from a folder; cost a new dependency to maintain; no plugin is named, so source, version, licence and size are not verified. **Default: (a)**, and only if call 1 adopts a tool.
11. **Where do generated pages live, committed or built?** (a) Built into the site at deploy time, never committed; no repository growth, needs a build machine. (b) Committed under `docs/reference/`; reviewable diffs, large churn per engine commit. **Default: (a).**
12. **CI cost (seam to W62.2, under Q62.1)?** (a) No reference job until call 1 adopts a tool. (b) A hosted-runner job: configure, full BMI build and the estimated 19-34 min parse. (c) Generated on a workstation and attached, like the GPU evidence under Q62.1. **Default: (a)**; W62.2 designs the job if one is adopted.
13. **Report the crash on a parse error upstream to LLVM?** (a) No. (b) Yes, as a minimal reproducer with no engine code; it goes to an outside service. **Default: (a)** until the owner decides.
14. **Is partial coverage enough for issue #144's check?** (a) No: every public type of a chosen bundle must get a page. (b) Yes: bundles that parse get pages, the rest are listed as not covered. **Default: (a)**, since the check reads "Given a public type".

Count: 14.

### 10. Open checks

- Why declarations in an `export module` purview, imported from BMIs, or in the umbrella TU are not mapped (not traced in the `clang-doc` source).
- Whether the `-imsvc` system-include spelling is what drops them. The `/I` retry kept `-imsvc` and did not test it; rewriting `-imsvc` to `/I` for `src` in `spike-out/db` is the untried test (owner call 6).
- A per-header TU matching the umbrella's imports, with absolute `-fmodule-file` paths (not tried; owner call 6).
- A newer `clang-doc` (download, owner call 9).
- The HTML generator with the Mustache templates (download, owner call 8).
- The `Engine.Event` umbrella (the modmap read was denied).
- A local MkDocs render of a few generated pages (not done).
- Doxygen archive size and libclang support (not verified). The licence is GPL-2.0 per [doxygen.nl/license.html](https://www.doxygen.nl/license.html); its link to the missing engine `LICENSE` is the open decision above.

### 11. What W64.2 needs from the owner

- Calls 1 and 2 (and 3 if Doxygen runs): whether a tool is adopted at all, and whether the Doxygen comparison runs first.
- Calls 4, 5 and 11, plus 10 if pages are generated: the bundles, the format fed to the site, where the pages live, and how they enter the nav.
- Calls 6, 7, 8 and 9: how the `clang-doc` verdict is read and whether more `clang-doc` runs happen first.
- Call 12 and W62.2: whether and where the job runs, under Q62.1.
- The open decision above on publishing generated output while the engine repository carries no `LICENSE` file.

### 12. #144 status

Issue #144 asks for "The `clang-doc` spike from the code documentation exploration run to completion; a reference section on the docs site generated from the engine's public surface in CI." Its check reads "Given a public type, when the site builds, then its reference page exists with the contract comment rendered."

- **Covered by this spike**: the `clang-doc` spike ran on two bundles, with a verdict by fixed criteria, costs, site options and owner calls. Whether it ran "to completion" depends on call 6.
- **Still lacking**: no generated reference exists on the site. The public-type contract-comment check is unmet for `Engine.Common`. There is no CI generation; that is W64.2's "Done when" ("the reference section on the site is generated from the engine in CI"). System pages ("A system page from the template for every shipped system") and the glossary ("A glossary of engine terms (fiber, archetype, lane, cell, waitable, guard)") are untouched.
