# Source Linter Design

**Status**: design, written 2026-12-26; all owner calls in section 7 decided 2026-12-26. Work chunk [W63.4](work.md). A working prototype is in draft PR [#563](https://github.com/Heliogrim/Heliogrim-Engine/pull/563), built on the [CLI foundation](cli-design.md).

Markers: **Decided** = owner ruling. **Builder's call** = this design's choice, open to correction. **Owner call** = section 7. Counts were measured on 2026-12-26 at `924f59fcd` unless a line says otherwise.

## 1. Intent

Our house rules live in `STYLE.md`, in review notes and in agent prompts. A rule in a prompt is no guarantee; an exit code is. The linter checks the rules that can be decided from the source text, the same way every time and without a build.

**Goals**

- Every finding names file, line, rule and what is wrong.
- Fast enough to run before every push: 3.3 s for all of `src/` in a Debug build.
- New violations stand out although the old ones still exist.
- Fixes change layout only, never the meaning of the code.

**Non-goals**: rules that need types or data flow, a full formatter, taste.

## 2. How it works

`Heliogrim-Tool.Linter` splits each file into tokens with its own small lexer. It does not parse C++, so it needs no compile commands and no built modules. The price: it cannot see through macros, aliases or templates.

| Command | Does | Exit code |
|---|---|---|
| `check` | Lists findings as text or JSON | 0 none, 1 findings or an unreadable input, 2 bad usage |
| `rules` | Lists the rules | 0 |
| `format` | Shows the fixes; `--write` applies them | 0 done or nothing to do, 1 changes shown or an input failed, 2 bad usage |

`--files-from=-` takes a file list from a pipe, for example from `git diff --name-only --diff-filter=d`. `--baseline` accepts known findings, told apart by file, rule and the text of the line, so only new ones fail. `tools/lint-changes.ps1` generates this baseline and runs the check (7.2).

## 3. Rules

"Fix" means `format` can repair it.

| Rule | Reports | Fix | In `src/` today |
|---|---|---|---|
| `space-indentation` | Indentation with spaces | | 6,136 |
| `cref` | `cref<T>` instead of `ref<const T>` | | 2,938 |
| `guard-blank-line` | No blank line after a guard block | yes | 727 |
| `else-blank-line` | No blank line before `} else` | yes | 409 |
| `void-pointer` | `void*` | | 372 |
| `raw-pointer` | `T*` instead of `ptr<T>` | | 314 |
| `specifier-order` | Order other than `inline constexpr static` | yes | 245 |
| `include-order` | Includes and imports not sorted and grouped by the style guide | yes | 130 |
| `ordered-container` | `std::map`, `std::set` and relatives | | 118 |
| `final-newline` | File ends without a newline | yes | 57 |
| `cassert` | `<cassert>` instead of the engine asserts | | 56 |
| `trailing-whitespace` | Blanks before the line end | yes | 47 |
| `module-identifier` | Variable or parameter named `module` | | 19 |
| `constant-prefix` | Constant with a `k` prefix | | 12 |
| `detail-namespace` | Namespace with a `_detail` suffix | | 2 |
| `partition-order` | Partition exports not alphabetical | | 2 |
| `anonymous-namespace-line` | Nested and anonymous namespace opened on one line | | 0 |
| `alias-after-using` | Namespace alias above a `using namespace` | | 0 |
| **Total, default rules** | | | **11,584** |
| `const-parameter` | By-value parameter without `const` (only with `--all`) | | 4,424 |

**How often it is right.** An agent judged 275 random findings on 2026-12-24: 234 right, 28 debatable, 13 false alarms. The two rules behind the false alarms were changed afterwards. For `const-parameter`, 55 of 60 were right.

**How much it finds.** Of 150 places from the style review of the CLI foundation, it finds 122 with `--all` and 80 with the default rules. The review stays necessary for the rest.

`include-order` replaces `tools/format-includes.ps1`, which #563 deletes (**Decided**, 7.8). On all of `src/` both give the same 134 changed files, byte for byte. One difference is on purpose (**Builder's call**): the rule leaves includes inside braces or parentheses alone, because their order can change the program. The script sorted them.

## 4. Formatter

- `format` applies only the six rules marked "Fix". Before writing, it checks that the tokens are the same as before, apart from the order of the specifiers and of the includes within one block.
- It writes a temporary file and then replaces the original. Links and files with several hard links are refused.
- On a copy of `src/` it changed 610 files; a second run changed nothing.
- **Sorting the includes breaks five files**, and the old script would break the same ones. `ForwardMaterialPass.cpp`, `DirectionalShadowPass.cpp`, `ReflowFragment.cpp` and `V2Image.cpp` need standard headers before their own header, which imports modules. `WriteAtomic.hpp` relies on an `import std;` that `Memory/__fwd.hpp` is missing. The fix is a `/**/` line in the four sources and a guarded `import std;` in `Memory/__fwd.hpp`. It is a commit of its own in #563.
- With that fix the copy builds with clang, editor included. 5 of 4,866 tests failed: three known ones, and two that passed when repeated. The formatted copy was not built with MSVC.

## 5. Limits

- Known rule gaps: raw pointers as return type, in constructors and in data members; guards followed by a comment; `if consteval`.
- `include-order` leaves some blocks alone without a finding: a comment or directive that runs into the next line, duplicates that differ in their text, and includes after a conditional whose branches open a different number of braces.
- `--write-baseline` on part of the tree replaces the whole baseline file.
- `format --write` loses the hidden attribute and explicit access rights of a file.
- **Decided** (owner, 2026-12-26): paths over 260 characters must work. The tools now declare themselves long-path aware, and a test checks and formats a file behind such a path. Windows also needs its `LongPathsEnabled` switch.
- Given a file and a link to it in one call, `format --write` refuses the link and leaves the file unformatted (exit 1).
- Built and run on Windows only.

## 6. Builder's calls

- C++ on `Engine.Cli` instead of a script: one argument parser in the repository.
- The logic is the library `Tool.Lint`; the program is `Heliogrim-Tool.Linter`, because the shorter name collides with the library target.
- "Alphabetical" for partitions accepts both case-sensitive and case-insensitive order.
- A file list in which no path exists fails, so a hook started in the wrong folder cannot pass by accident.

## 7. Owner calls

### 7.1 Merge the prototype before anything enforces it?

**Decided** (owner, 2026-12-26): yes. Until 7.4 is done it only runs when someone calls it, so a wrong finding blocks nobody. The alternative is to keep the draft open until enforcement is ready, which means more rebases.

### 7.2 What happens to the existing findings?

- **A. Baseline**: commit the known counts; only new findings fail. No source changes, no conflicts with open branches.
- **B. Fix first**: apply the mechanical fixes (1,483 findings), then a baseline for the rest. Cleaner, but it touches 512 files and conflicts with open branches.

**Decided** (owner, 2026-12-26): a baseline, but generated for each check and not committed. This replaces the first ruling of the same day, a committed `ci/lint-baseline.txt` with counts: a count cannot say which finding is new, and a committed file conflicts on every rebase. B can follow as a commit of its own when few branches are open.

`tools/lint-changes.ps1` takes the files that differ from the merge base with `origin/master`, untracked files included, writes a baseline from their old versions and checks the working tree against it. An entry holds the count, the rule, the path and the text of the line without its indentation. So a line that moves within its file, gets another indentation or whose file is renamed stays known.

What it reports as new although the violation is old:

- a known violation on an edited line; accepted by the owner, since the editor touched the line and did not fix it
- a line moved to another file, and every line of a copied file
- lines of the base while a merge is not committed yet
- all copies of a line when there are more of them than before; the message names both numbers

What it does not report:

- a new include in the wrong place of a block that was already unsorted, because `include-order` reports the block at its first line
- a violating line that is deleted and added again with the same text in the same file; this counts as a move

Measured on 40 commits of master (174 changed source files, about 2 s in a Debug build): 41 findings, all on lines these commits added. 35 are new violations and 6 are old ones on edited lines.

### 7.3 Which tool owns a rule that both could check?

Six rules overlap with checks that the [coding standard](coding-standard-design.md) plans or proposes for clang-tidy: `raw-pointer`, `void-pointer`, `constant-prefix`, `module-identifier`, `detail-namespace`, `ordered-container`.

**Decided** (owner, 2026-12-26): the linter owns all six, and W63.2 drops them. One rule reported by two tools needs two baselines. The linter needs seconds and no build; the clang-tidy baseline run took 1,202 s. The cost: clang-tidy knows types, so it would also find pointers hidden behind an alias. Rules that need types stay with clang-tidy.

### 7.4 Where does it run?

1. By hand and in the `/review-branch` gate, on the changed files.
2. In `tools/check-branch.ps1` before a push, as a note that does not block. It replaces the script's own whitespace check.
3. In CI as a required check with the same script, once CI exists (W62.2).

**Decided** (owner, 2026-12-26): steps 1 and 2 now, step 3 with W62.2.

### 7.5 How do we record a deliberate violation?

Some findings are correct and still intended, for example `void*` in an allocator. A baseline cannot tell them from old debt.

- **A. No reasons**: as in the prototype.
- **B. A comment at the line**: `// NOLINT(void-pointer): the allocator interface is untyped`. It is exact, it moves with the code, and a reviewer sees it in the diff. It is the form clang-tidy already reads.
- **C. A reason in the baseline file**, per file and rule. The source stays clean, but the reason covers a count and not a place: a new violation can take the place of an intended one, and a renamed file loses its reasons.

**Decided** (owner, 2026-12-26): B, with two checks: a comment without a reason is a finding, and so is one that suppresses nothing. What stays without a comment is debt that is meant to shrink. The cost is a comment at each intended place. Q-014 asks the same for clang-tidy and is still open; the same answer would fit there. Built on 2026-12-26 in #563, because the owner wants it in place before other sessions use the linter.

**Builder's call**: the comment belongs on the line which the finding names, or alone directly above it (owner, 2026-12-26: a leading comment works too); for `include-order` any line of the block counts. Names which are not rules of this linter are ignored, so clang-tidy comments stay valid.

### 7.6 Is `inline constexpr static` the binding order?

**Decided** (owner, 2026-12-26): yes. `constexpr static` in the class template of `STYLE.md` is the same order with `inline` dropped, not a second one, so `STYLE.md` stays as it is. This answers Q-013 (a).

### 7.7 The two rules that are off by default

**Decided** (owner, 2026-12-26): `const-parameter` stays off and is used in reviews. `test-sleep` is removed.

### 7.8 How far should `format` go?

**Decided** (owner, 2026-12-26): only the mechanical fixes of section 4, but "the formatter should at least replace the pwsh script that we have for formatting now". `STYLE.md` names the CLion formatter as the owner of the general layout.

## 8. Work after the merge

| Step | Needs |
|---|---|
| Move the shared code to its owners: file replacement into `hg::writeAtomic`, one JSON escaper instead of four, output helpers into `Engine.Cli`, one test helper for process runs | Nothing; an issue of its own |
| Call `tools/lint-changes.ps1` from the review gate and `check-branch.ps1` | 7.2, 7.3, 7.4 |
| Required check in CI | W62.2 |
| More rules that tokens can decide: raw pointers in data members, blank line before a scope block, class layout | Owner picks |
