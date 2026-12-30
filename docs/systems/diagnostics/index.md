# Diagnostics

**Status**: <span class="hg-status design">experimental</span>. W05.3 (storage, import, serialisation) merged into `master` 2026-12-15 (PR [#421](https://github.com/Heliogrim/Heliogrim-Engine/pull/421), `57b36318c`).
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) (`master`), 2026-12-05: the API, the code tables and their counts, the users, the sinks, the tests, and every snippet that links `f4ed2f8db`. First written against [`a7252c7f`](https://github.com/Heliogrim/Heliogrim-Engine/tree/a7252c7f1d4b86b25784025fa1cfabc633134350) (the head of `feat/wip`, 2026-11-16, on `master` since 2026-11-24); links into `a7252c7f` stay where the text describes code that has not changed since. The LSP and render rules were rechecked against the tests only, not line by line against `Lsp.cpp` and `Render.cpp`.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Diagnostics` (type, codes, renderer, LSP JSON, sinks, `propagate`; C++ module `import Engine.Diagnostics;`), `Engine.Logging` (`LogSink`, `logDiagnostics`). Users at `f4ed2f8db`: `Engine.Accel.Lang` (`ASL`), `Engine.Accel.Compile`, `Engine.Storage.Package` (`STO`), `Engine.Serialization` (`SER`), `Engine.Graphics.RenderGraph` (`RG`) and `Editor.Action` (`EDT`), plus editor boot and scene actions that collect and log. Tests: `Engine.Diagnostics.Test`, `Engine.DiagnosticCodes.Test`, and the diagnostic tests in `Engine.Accel.Lang.Test`.
**Related**: [Diagnostics design](../../topics/diagnostics-and-crash/diagnostics-design.md) (accepted; section 5 has the wording rules), [work page](../../topics/diagnostics-and-crash/work.md) (W05.3 [chunk](../../topics/diagnostics-and-crash/work.md#w053-migrate-storage-importers-serialisation-execute-done-2026-12-15-pr-421-merged-on-master), W05.2 PR [#188](https://github.com/Heliogrim/Heliogrim-Engine/pull/188), W05.4 PR [#190](https://github.com/Heliogrim/Heliogrim-Engine/pull/190)), issue [#87](https://github.com/Heliogrim/Heliogrim-Engine/issues/87), caret defects [#189](https://github.com/Heliogrim/Heliogrim-Engine/issues/189), [Accel compiler integration](../accel/compiler.md).

## Purpose

A diagnostic is a failure report good enough to fix the problem from: a stable code that links to an explanation, every place involved, notes that explain why, and fixes an editor can apply. `Engine.Diagnostics` holds one `Diagnostic` type for every subsystem, so the log, the editor and a future language server show all of them the same way.

It is built for failure paths at system boundaries. A `Diagnostic` costs one pointer on the success path and one heap object when it is created. Inner code keeps its own small error enums and converts at the boundary.

What it does not do yet: the editor diagnostics panel, the fix button and code links (W05.5), and the production import service that calls the pipeline (W49.2). Import, storage and serialisation report diagnostics (see [Storage, import and serialisation](#storage-import-and-serialisation)). There is no language server; the LSP JSON is only produced, never sent.

### When to use it, and when not

| Use a `Diagnostic` when | Use something else when |
|---|---|
| a failure crosses a system boundary and a person must fix it: a shader, a package file, a level record, a render graph declaration | the failure is inner control flow that the caller handles itself: keep a small error enum and convert at the boundary |
| the report has a place (source span, byte range in a blob, asset record, actor) | the program state is broken (a bug the user cannot fix): assert, or use an `internal-*` code if a user can reach it |
| warnings must reach the log without failing the call: stream them through a `DiagnosticSink` | you only want a log line with no code, no place and no fix: `Logger` directly |
| an editor or tool should be able to show or apply a fix | the success path is hot: build a diagnostic only on the failure path (it allocates) |

## Where it sits

```hg-diagram
flowchart BT
    COM["Engine.Common<br/>Result, Unexpected, Variant"]
    ASR["Engine.Asserts"]
    DIA["Engine.Diagnostics<br/>Diagnostic, codes, render, LSP, CollectingSink, propagate"]
    LOG["Engine.Logging<br/>LogSink"]
    LANG["Engine.Accel.Lang<br/>ASL code table, ir::Diagnostic aliases"]
    COMP["Engine.Accel.Compile<br/>StageIr, StageComposer"]
    OTH["Storage.Package (STO), Serialization (SER),<br/>RenderGraph (RG), Editor.Action (EDT)"]
    ED["Editor boot and scene actions<br/>CollectingSink + logDiagnostics"]
    OTH --> DIA
    ED --> LOG
    DIA --> COM
    DIA --> ASR
    LOG --> DIA
    LANG --> DIA
    COMP --> DIA
    COMP --> LOG
```

`Engine.Diagnostics` links `Engine.Common` and `Engine.Asserts` only ([`CMakeLists.txt`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Diagnostics/CMakeLists.txt)). It has no sink that writes anywhere. `Engine.Logging` sits above it and owns `LogSink`, so the bottom bundle never pulls in spdlog.

A diagnostic travels like this:

```hg-diagram
flowchart LR
    SITE["emission site<br/>Diagnostic::error(codes::asl(key), msg).at(span)"]
    RES["Result / std::expected<br/>error = Diagnostic or Diagnostics"]
    WARN["Module::warnings<br/>(non-fatal)"]
    CTX["caller adds a context note<br/>propagate(...) or addNote"]
    SINK["LogSink::emit"]
    TXT["render()"]
    LOGR["Logger::error / warn / info"]
    LSP["toLspJson()<br/>(tests only today)"]
    SITE --> RES --> CTX --> SINK
    SITE --> WARN --> SINK
    SINK --> TXT --> LOGR
    RES -.-> LSP
```

## Quick start

Report a diagnostic, return it through a `Result`, and read it as text. Everything below is from [`DiagnosticTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics.Test/DiagnosticTest.cpp#L13-L31) and [`RenderTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics.Test/RenderTest.cpp#L17-L76) at `f4ed2f8db`, trimmed.

```cpp
import Engine.Common;
import Engine.Diagnostics;

using namespace hg::engine::diag;
using namespace hg;

// 1. a code table (a test table here; a bundle has its own, see "Add a code" below)
inline constexpr DiagnosticCodeInfo testTable[] = {
	{ { "TST", 1 }, "first-kind", "first" },
	{ { "TST", 2 }, "second-kind", "second" }
};

// 2. report: the builder converts straight into the Result
[[nodiscard]] Result<int, Diagnostic> fail() {
	return Diagnostic::error(findCode(testTable, "first-kind"), "direct").at(SourceSpan { "m", 1, 2, 1, 1 });
}

// 3. pass it up one level with a context note
[[nodiscard]] Result<int, Diagnostic> wrap(Result<int, Diagnostic> inner_) {
	if (not inner_) {
		return propagate(std::move(inner_), "while {}", "x");
	}
	return *inner_ + 1;
}
```

Reading it: `code()`, `severity()`, `message()`, `primary()`, `labels()`, `notes()` and `fixes()` are the accessors; `render(d)` gives the text. With a `SourceLookup` that knows the file, `render(d, &sources)` adds the source line and a caret:

```text
error[TST0001]: msg
  --> shader/forward.asl:12:9
   |
12 | abcdefg XYZ klm
   |         ^^^
  --> shader/forward.asl:12:14: overlapping argument
   |
12 | abcdefg XYZ klm
   |              ^
  = note: n
  = help: f
```

That is the expected text of `Render.WithSourceSnippet`, for a diagnostic built with `.at(...)`, one `.label(...)`, one `.note("n")` and a fix titled `f`. In engine code nobody renders by hand: a `LogSink` (or `logDiagnostics` for a list) renders and logs at the matching level.

## Recipes

### Emit a diagnostic with a source span (a compiler or parser)

Inside ASL a span comes from the token or node location: `ir::spanIn(mod, loc)` names the module or include the node came from, so an error in an included file points at that file. Two places in one report are `.at(...)` plus `.label(...)`. Trimmed from [`Typecheck.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Accel.Lang/Ir/Typecheck.cpp#L1121-L1132) at `f4ed2f8db`:

```cpp
_diags.emplace_back(
	ir::Diagnostic::error(
		codes::asl("borrow-conflict"),
		"'&mut' argument '" + ir::describePlace(_mod, *mine) + "' overlaps argument '" + ir::describePlace(_mod, other) +
		"' of call to '" + name_ + "'"
	)
	.at(spanIn(_mod, _mod.exprs[operands_[index_].index].loc))
	.label(spanIn(_mod, _mod.exprs[operands_[j].index].loc), "overlaps the '&mut' argument")
);
```

**Pitfall**: forgetting `.at(...)` compiles and renders without a `-->` line. Every golden in `IrDiagnosticGoldenTest.cpp` shows the place, so a missing one shows up as a golden diff; outside ASL nothing catches it.

### Emit a diagnostic at a byte range in a file (a loader)

Binary formats have no lines. `ByteOffset { blob, offset, length }` names the blob and the bytes. From [`PackageError.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Package/PackageError.cpp#L6-L30) at `f4ed2f8db`, trimmed to two cases:

```cpp
diag::Diagnostic toDiagnostic(ref<const PackageError> error_, mref<String> blob_) {

	auto at = diag::ByteOffset { ::hg::move(blob_), error_.offset, error_.length };

	switch (error_.kind) {
		case PackageError::Kind::eChecksum: {
			return diag::Diagnostic::error(
				codes::sto("package-checksum"),
				"package checksum does not match its content"
			).at(::hg::move(at));
		}
		default: {
			return diag::Diagnostic::error(
				codes::sto("package-malformed"),
				"package structure is invalid"
			).at(::hg::move(at));
		}
	}
}
```

It renders as `--> blob <blob> @ <offset>+<length>` (see `Render.EachLocationKind`). The package side is documented on [package commits](../package-commits/index.md). `Engine.Serialization` does the same with `ByteOffset` or `AssetPath` in `LoadContext.cpp`.

**Pitfall**: the inner error type (`PackageError`) stays the return type of the inner code; only the boundary converts. Do not thread `Diagnostic` through hot inner loops.

### Collect warnings from a long job and log them once

From [`LoadLevel.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Scene.Actions/LoadLevel.cpp#L29-L31) at `f4ed2f8db`:

```cpp
auto sink = engine::diag::CollectingSink {};
auto loaded = loadLevelFromAsset(*this->_levelAsset, sink);
engine::diag::logDiagnostics(sink.items());
```

The callee takes `ref<engine::diag::DiagnosticSink>` and emits warnings into it; the failure itself still comes back in the `Result<..., Diagnostics>`. **Pitfall**: `CollectingSink` has no lock. One sink per job; do not share it across tasks.

### Offer a fix an editor can apply

Attach a `Fix` with text edits. Use `eMachineApplicable` only when applying it blind is always right. From [`Typecheck.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Accel.Lang/Ir/Typecheck.cpp#L841-L852) at `f4ed2f8db`, trimmed:

```cpp
void deniedBorrow(ExprRef place_, String message_) {
	auto diagnostic = ir::Diagnostic::error(codes::asl("not-assignable"), std::move(message_)).at(spanIn(_mod, _loc));
	const auto* root = rootOf(place_);
	const auto* entry = root != nullptr && root->kind == ExprKind::eNameRef ? lookup(*root) : nullptr;
	if (entry != nullptr && entry->mode == Mode::eConstant && entry->keyword.length != 0uL) {
		std::move(diagnostic).fix(
			engine::diag::Fix {
				"declare '" + entry->name + "' with 'let'", { engine::diag::TextEdit { spanIn(_mod, entry->keyword), "let" } },
				engine::diag::Applicability::eMachineApplicable
			}
		);
	}
```

**Pitfall**: the builder methods are `&&`-qualified, so a named builder needs `std::move(diagnostic).fix(...)`. Without the move it does not compile. Test the fix by applying it and compiling again, as `IrDiagnostic.BorrowImmutableFixRecompiles` does.

### Pass a failure up with context

`return propagate(std::move(result), "while importing '{}'", path_);` in a function that returns `Result<T, Diagnostic>` or `Result<T, Diagnostics>` (see Quick start). **Pitfall**: `propagate` asserts on a success result and on an empty list; call it only in the `not result` branch. It does not take `std::expected`.

## Reference

Headers at `f4ed2f8db` are C++ module partitions (`.ccm`) of `Engine.Diagnostics`; the table under [How it works](#how-it-works) names the `.hpp` files of `a7252c7f`.

| API | What it does | Source at `f4ed2f8db` |
|---|---|---|
| `Severity` | `eHelp, eNote, eWarning, eError` | [`Severity.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Severity.ccm) |
| `DiagnosticCode`, `DiagnosticCodeInfo`, `findCode`, `formatCode`, `slugOf` | code, table row, compile-time lookup by key, `ASL0042`, `asl/0042` | [`Code.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Code.ccm) |
| `Location` and its kinds | `NoLocation`, `SourceSpan`, `AssetPath`, `ActorPath`, `ByteOffset` | [`Location.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Location.ccm) |
| `Fix`, `TextEdit`, `Applicability` | titled text edits with a safety level | [`Fix.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Fix.ccm) |
| `Diagnostic::error`, `warning`, `note`, `help` | factories returning a `DiagnosticBuilder` | [`Diagnostic.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Diagnostic.ccm#L77-L83) |
| `DiagnosticBuilder::at`, `label`, `note`, `fix` | fill the report; convert to `Diagnostic`, `Unexpected<Diagnostic>`, `Result<T, Diagnostic>` | [`Diagnostic.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Diagnostic.ccm#L90-L116) |
| `Diagnostic::addNote`, `setMessage`, `setPrimary`, `empty` and the accessors | change or read a built report | [`Diagnostic.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Diagnostic.ccm#L53-L74) |
| `Diagnostics` | `Vector<Diagnostic>` | [`Diagnostic.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Diagnostic.ccm#L86) |
| `propagate` | move a failure one level up, optional context note | [`Propagate.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Propagate.ccm) |
| `DiagnosticSink`, `CollectingSink` | streaming interface; in-memory sink with `hasErrors`, `items`, `take` | [`Sink.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Sink.ccm) |
| `render`, `SourceLookup`, `severityName` | plain text, with snippets when the lookup knows the file | [`Render.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Render.ccm) |
| `toLspJson`, `toLspCodeActionsJson`, `lspUriOf`, `codeDocsBase` | LSP 3.17 JSON | [`Lsp.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics/Lsp.ccm) |
| `LogSink`, `logDiagnostics` | render without source and log at the matching level | [`Engine.Logging/LogSink.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Logging/LogSink.ccm) |

Code tables at `f4ed2f8db`, one `consteval` accessor each:

| Domain | Accessor | Rows | Table |
|---|---|---|---|
| `ASL` | `accel::lang::codes::asl` | 76 (`ASL0063`, `ASL0064` retired) | [`Engine.Accel.Lang/Diagnostic/Codes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Accel.Lang/Diagnostic/Codes.hpp) |
| `STO` | `storage::package::codes::sto` | 4 | [`Engine.Storage.Package/Diagnostic/Codes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Package/Diagnostic/Codes.hpp) |
| `SER` | `serialization::codes::ser` | 17 | [`Engine.Serialization/Diagnostic/Codes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Serialization/Diagnostic/Codes.hpp) |
| `RG` | `render::graph::codes::rg` | 22 | [`Engine.Graphics.RenderGraph/Declare/Declaration.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.RenderGraph/Declare/Declaration.hpp#L19-L48) |
| `EDT` | `editor::codes::edt` | 2 | [`Editor.Action/Diagnostic/Codes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Action/Diagnostic/Codes.hpp) |

Later additions, not in the table: at `8b499b96d` `ASL` has 81 rows (in `Diagnostic/Codes.ccm`, `ASL0077` to `ASL0081` are for [descriptor arrays](../accel/asl.md)) and `RG` has 26; `CEL` (cells, 6 rows, `Engine.Cell`, [world partition](../world-partition/index.md)).

## Performance

There are no measured numbers on this page. The design's measurement (W05.1, clang-cl) is that the success path of a `Result<T, Diagnostic>` compiles to a compare, two stores and a return, with no call or allocation ([design 5.1](../../topics/diagnostics-and-crash/diagnostics-design.md#51-measured-the-success-path-is-a-plain-value-return)). `sizeof(Diagnostic) == sizeof(void*)` is pinned by a `static_assert` in [`DiagnosticTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Diagnostics.Test/DiagnosticTest.cpp#L49). Building one allocates the boxed data, and each label adds one allocation; both happen on the failure path only.

## How it works

Namespace `hg::engine::diag`, folder [`src/Engine.Diagnostics`](https://github.com/Heliogrim/Heliogrim-Engine/tree/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Diagnostics).

The file names in this table are those of `a7252c7f`. At `f4ed2f8db` the bundle is a C++ module and each `.hpp` became a partition `.ccm` of the same name (`Severity.ccm`, `Code.ccm`, ...); `LogSink` is in `Engine.Logging/LogSink.ccm`. The [Reference](#reference) links the current files.

| Type | File | What it is |
|------|------|------------|
| `Severity` | `Severity.hpp` | `eHelp, eNote, eWarning, eError`, ordered so `>= eWarning` reads naturally |
| `DiagnosticCode`, `DiagnosticCodeInfo` | `Code.hpp` | domain plus number (`ASL0042`); info adds the kebab-case key and a one-line summary |
| `Location` | `Location.hpp` | `Variant<NoLocation, SourceSpan, AssetPath, ActorPath, ByteOffset>` |
| `Fix`, `TextEdit`, `Applicability` | `Fix.hpp` | a titled list of text edits with a safety level |
| `Diagnostic`, `Label`, `DiagnosticBuilder` | `Diagnostic.hpp` | the report, its secondary places, and the only way to fill one |
| `DiagnosticSink`, `CollectingSink` | `Sink.hpp` | streaming interface and an in-memory sink |
| `render`, `SourceLookup` | `Render.hpp` | plain-text rendering, with source snippets when given the text |
| `toLspJson`, `toLspCodeActionsJson`, `lspUriOf` | `Lsp.hpp` | LSP 3.17 JSON |
| `propagate` | `Propagate.hpp` | moves a failure one level up, with an optional context note |
| `LogSink` | `Engine.Logging/LogSink.hpp` | renders and logs at the matching level |

### Codes, looked up by key at compile time

A code is a domain of three or four upper-case letters and a number from 1 to 9999, shown as `ASL0042`. Each reporting bundle owns one `constexpr` table and one `consteval` accessor. ASL's lives in [`Engine.Accel.Lang/Diagnostic/Codes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Lang/Diagnostic/Codes.hpp):

```cpp
inline constexpr diag::DiagnosticCodeInfo table[] = {
	{ { { { "ASL" } }, 1 }, "unexpected-character", "character starts no token" },
	// ...
	{ { { { "ASL" } }, 41 }, "borrow-conflict", "borrow overlaps a live borrow or another argument" },
	// ...
};

consteval ref<const diag::DiagnosticCodeInfo> asl(const StringView key_) {
	return diag::findCode(table, key_);
}
```

Call sites name the key, never the number: `codes::asl("borrow-conflict")`. [`findCode`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Diagnostics/Code.hpp) is `consteval`. On a miss it calls `unregisteredDiagnosticCode()`, which is declared but deliberately not `constexpr` (and never defined), so a misspelled or unregistered key fails to compile. There is no runtime fallback and no placeholder code. Because the accessor is `consteval`, the key must be a literal; you cannot look up a code from a runtime string.

`formatCode` gives `ASL0042`; `slugOf` derives the docs slug `asl/0042` from the code, so renaming a key never breaks a link. A `Diagnostic` stores a `ptr<const DiagnosticCodeInfo>` into the static table.

### Locations

```cpp
struct NoLocation {};
struct SourceSpan { String file; u32 begin, end; u32 line, column; }; // bytes [begin, end); line, column 1-based, of begin
struct AssetPath  { String url; String recordPath; };
struct ActorPath  { u64 actor; String componentPath; };
struct ByteOffset { String blob; u64 offset, length; };
using Location = Variant<NoLocation, SourceSpan, AssetPath, ActorPath, ByteOffset>;
```

Locations own their strings, because a diagnostic outlives the buffer it came from (it is logged later or shown after the job ended). A `SourceSpan` with `begin == end` is a point. The byte range is for fixes and LSP; line and column are for people. A column counts bytes, and a tab is one column. At `f4ed2f8db`, `SourceSpan` (ASL), `ByteOffset` (package storage and serialisation) and `AssetPath` (serialisation, `LoadContext.cpp`) have producers; `ActorPath` is rendered and tested but has none.

### Building a diagnostic

[`Diagnostic.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Diagnostics/Diagnostic.hpp) holds all content in one boxed `Data` (`UniquePtr<Data>`), so `sizeof(Diagnostic) == sizeof(void*)` (a `static_assert` in `DiagnosticTest.cpp` pins it). The four factories `error`, `warning`, `note` and `help` return a `DiagnosticBuilder`; `at`, `label`, `note` and `fix` chain on it:

```cpp
_diags.emplace_back(
	ir::Diagnostic::error(
		codes::asl("borrow-conflict"),
		"'&mut' argument '" + ir::describePlace(_mod, *mine) + "' overlaps argument '" + ir::describePlace(_mod, other) +
		"' of call to '" + name_ + "'"
	)
	.at(spanIn(_mod, _mod.exprs[operands_[index_].index].loc))
	.label(spanIn(_mod, _mod.exprs[operands_[j].index].loc), "overlaps the '&mut' argument")
);
```

(From [`Typecheck.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Lang/Ir/Typecheck.cpp), lightly reflowed.)

The builder converts to `Diagnostic`, to `Unexpected<Diagnostic>` and to `Result<T, Diagnostic>`, so `return Diagnostic::error(...).at(...);` works in a function returning `hg::Result<T, diag::Diagnostic>`. Every builder function and factory is out of line and `[[gnu::cold]]`.

Rules that bite:

- **Builder methods are `&&`-qualified.** A named builder must be moved before each call: `std::move(diagnostic).fix(...)` (see `deniedBorrow` in `Typecheck.cpp`).
- **Copy is deep, move is cheap.** Copying clones `Data`; ASL copies whole modules including their warnings, so this is needed. A moved-from or default-constructed `Diagnostic` is empty; every accessor (`code()`, `message()`, ...) and mutator (`addNote`, `setMessage`, `setPrimary`) asserts on an empty one. Check `empty()` first if you are not sure.
- **The primary defaults to `NoLocation`.** Forgetting `.at(...)` is not an error; the diagnostic just renders without a `-->` line.
- **The code must come from the table.** The factories take `ref<const DiagnosticCodeInfo>` and keep its address. A code info built on the stack would dangle; always go through the bundle's accessor.

### Fixes

```cpp
enum class Applicability : u8 { eMachineApplicable, eMaybeIncorrect, eHasPlaceholders };
struct TextEdit { SourceSpan range; String replacement; };
struct Fix { String title; Vector<TextEdit> edits; Applicability applicability; };
```

`Fix` has a second list, `Vector<RecordEdit> recordEdits` with `RecordEdit { AssetPath at; String value; }` (Q05.3); the LSP export emits text edits only and skips a code action when a fix has record edits and no text edits (a text-less suggestion keeps its title-only action). The only applier outside tests is `applyFix` for import records, below. At `f4ed2f8db` two ASL sites offer a fix: `declare '<name>' with 'let'` for "cannot borrow immutable", and ``write `f32(a)` `` for `implicit-conversion` (machine-applicable when the operand is a name, `eHasPlaceholders` otherwise). The first is applied by a helper inside `IrDiagnosticTest.cpp` (edits sorted back to front by `begin`) and the result recompiles clean, also when the `const` sits in an included module (`BorrowImmutableInIncludeFixesTheInclude`).

### Result at boundaries, and `propagate`

The convention is `hg::Result<T, diag::Diagnostic>` for a single failure and `hg::Result<T, diag::Diagnostics>` for compilers and validators that report several. `Diagnostics` is `Vector<Diagnostic>`. ASL keeps `std::expected<T, Diagnostics>` in its stage functions, and its checkers (`typecheck`, `checkContract`, `checkStageChain`) return a bare `Diagnostics` where empty means ok.

[`Propagate.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Diagnostics/Propagate.hpp) is the one propagation helper. There is no macro.

```cpp
auto mesh = loadMesh(path_);
if (not mesh) [[unlikely]] {
	return propagate(std::move(mesh), "while importing '{}'", path_);
}
use(*mesh);
```

`propagate(Result<U, E>&&)` returns `Unexpected<E>` for `E` in {`Diagnostic`, `Diagnostics`}. With a format string it appends a context note, formatted with `std::format`; for a list the note goes to the **last** diagnostic only. It asserts that the result holds an error and that the error is not empty. It does not accept `std::expected`; there `std::unexpected(std::move(r).error())` is already one line. No engine code calls `propagate` yet; only `DiagnosticTest.cpp` does.

### Sinks

```cpp
class DiagnosticSink {
public:
	virtual ~DiagnosticSink() = default;
	virtual void emit(mref<Diagnostic> diagnostic_) = 0;
};
```

Sinks are for streaming: warnings that do not fail a call, progress of a long job. The failure itself still travels in the `Result`.

- `CollectingSink` keeps diagnostics in order, tracks `hasErrors()`, and `take()` hands them out and resets. It has no lock. At `f4ed2f8db` the editor uses it (`AutoImportAction`, `AssetInit`, `UniverseInit`, `LoadLevel`).
- `logDiagnostics(list)` (in `Engine.Logging`) logs each entry of a list the way `LogSink::emit` does; the editor calls it on `CollectingSink::items()`.
- [`LogSink`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Logging/LogSink.cpp) renders the diagnostic **without** source text, strips the last newline and logs the whole multi-line text in one call: error to `Logger::error`, warning to `Logger::warn`, note and help to `Logger::info`. It is stateless, so callers create one on the stack where they need it.

### Text rendering

`String render(ref<const Diagnostic>, ptr<const SourceLookup> sources_ = nullptr)` in [`Render.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Diagnostics/Render.cpp). `SourceLookup` has one function, `Optional<StringView> find(StringView file_) const`. The order of lines is fixed: header, primary, labels with a location, labels without one (`  = <message>`), notes, fix titles as `help`.

The `borrow-conflict` golden from `IrDiagnosticGoldenTest.cpp`, rendered with source:

```text
error[ASL0041]: '&mut' argument 'x' overlaps argument 'x' of call to 'F'
  --> M:4:4
  |
4 | 	F(x, x);
  |    ^
  --> M:4:7: overlaps the '&mut' argument
  |
4 | 	F(x, x);
  |       ^
```

Without a `SourceLookup` the snippet lines disappear and only the `-->` lines stay. Other location kinds render as `--> asset <url>[#<record>]`, `--> actor <id>/<component>` and `--> blob <blob> @ <offset>+<length>`, without a snippet. The caret line starts at `column - 1` spaces and is as wide as the byte range (at least one, clipped to the line). If the file is not found or the line is past the end, the snippet is left out silently.

### LSP JSON

[`Lsp.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Diagnostics/Lsp.cpp) has its own small JSON writer, so the bottom bundle has no vendor dependency. Keys come in a fixed order, which makes the output golden-testable.

| `Diagnostic` | LSP 3.17 |
|---|---|
| primary `SourceSpan` | `range`: 0-based line, `character` in UTF-8 bytes; any other primary gives `0:0`-`0:0` |
| severity | `severity`: error 1, warning 2, note 3, help 4 |
| code | `code: "ASL0041"`, `codeDescription.href` = `codeDocsBase` + slug |
| domain | `source`: lower-case domain, `"asl"` |
| message and notes | `message`, notes appended on new lines |
| labels with a `SourceSpan` | `relatedInformation[]` (other labels are dropped) |
| fixes | `toLspCodeActionsJson`: one `quickfix` `CodeAction` per fix, `isPreferred` only for `eMachineApplicable`, edits grouped by file in first-seen order |

An LSP `Diagnostic` has no uri. `lspUriOf` gives the uri for the enclosing `PublishDiagnosticsParams`: the span's file, the asset url or the blob name, empty otherwise. `codeDocsBase` is `https://heliogrim.github.io/Heliogrim-Pages/reference/diagnostics/`.

## ASL and Accel.Compile

ASL was the first migration and is the largest user. [`Ir/Diagnostic.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Lang/Ir/Diagnostic.hpp) makes `ir::Diagnostic`, `ir::Diagnostics`, `ir::Severity` and `ir::SourceSpan` aliases of the engine types; there is no second type.

**Spans.** The lexer fills `ir::SourceLoc` with line, column, a byte `offset` and `length`, and a `source` index. `Module::sources` maps the index to a file name, and merge remaps it. `ir::spanIn(mod, loc)` turns a location into a `SourceSpan` whose `file` is the module or include name, so a diagnostic inside an included module names that module and its own byte range. `pointAt(file, loc)` does the same for a known file name; the parser uses it with its module name.

**Emission helpers.** Almost every site goes through a few helpers that take a code:

| Where | Helper |
|-------|--------|
| [`Parser.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Lang/Ir/Parser.cpp) | `Parser::diagnostic(code, token, message)`, `error(code, token, message[, note])` |
| [`Typecheck.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Lang/Ir/Typecheck.cpp) | `error(code, message[, note])` at the current location; `deniedBorrow` adds the fix |
| [`StageIr.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Compile/Stage/StageIr.cpp) | `fail(code, message)`: one error at `NoLocation`, for failures with nothing to point at |

The lexer, merge, resolve, regions, layout, contract, lower and the GLSL emitter build diagnostics directly with the builder.

**Logging in the compiler.** Nothing in `Engine.Accel.Lang` logs. `Engine.Accel.Compile` does, through `LogSink`, and adds a context note first:

- `resolveStageIr` logs each input module's `warnings` with `while checking module '<name>'` (merge drops warnings, so they are read from the inputs), and contract warnings with `while checking the stage contract`.
- `StageComposer::compose` logs every error of a failed `composePipelineIr` with `while composing effect '<name>'` and returns an empty result.

## The ASL code table

At `f4ed2f8db`: 76 codes, `ASL0001` to `ASL0076` (W05.2 shipped 67). `ASL0001` to `ASL0067` are numbered in compiler phase order; the codes added later are appended (`ASL0068` to `ASL0076`), and `ASL0063`, `ASL0064` (GLSL emission) are retired with the keys `retired-asl0063`, `retired-asl0064`. Each code is one failure kind, not one emission site. Numbers are frozen once published; keys may be renamed (call sites then fail to compile until updated).

| Numbers | Phase |
|---------|-------|
| 0001-0008 | lexer, directives, includes |
| 0009-0016 | grammar, nesting, reserved names, annotations |
| 0017-0022 | toggles and `@when` variant bodies |
| 0023-0028 | declarations |
| 0029-0037 | names, types, calls, ranges |
| 0038-0042 | mutability, borrows, constants |
| 0043-0048 | control flow, uniformity, stage features, regions |
| 0049-0055 | merge and layout conflicts |
| 0056-0062 | bind classes, contracts, stage chain, vertex offsets |
| 0063-0064 | retired (were GLSL emission); the numbers are never reused |
| 0065-0067 | `internal-*`: compiler bugs, summary starts with `compiler bug:` |
| 0068-0070 | literals, implicit conversion, `bitcast` (W11.3 language core) |
| 0071-0074 | SPIR-V: `internal-spirv-invalid`, `internal-spirv-emit`, `unsupported-feature`, `internal-spirv-optimize` (W11.3) |
| 0075-0076 | pass contract: `contract-class-mismatch`, `contract-type-mismatch` (W11.4) |

`internal-*` codes mark a state no shader source should reach (for example `StageIr`'s "stage has no shader code"). A user who sees one has found a compiler bug.

### Tests that guard the table and the wording

All in `Engine.Accel.Lang.Test`:

- `Codes.TableIsWellFormed` ([`CodesTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Lang.Test/CodesTest.cpp)): domain `ASL`, numbers 1, 2, 3, ... without gaps, keys unique and kebab-case, summaries non-empty, `internal-` key if and only if the summary starts with `compiler bug: `.
- `Codes.SummariesFollowWording`: summaries start lower-case, have no trailing period, and do not contain `lane`, `wave`, `derivat`, or the words `ir` and `lowering`.
- `IrDiagnosticGolden.EveryCode` ([`IrDiagnosticGoldenTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Lang.Test/IrDiagnosticGoldenTest.cpp)): one row per code with a source, a function that produces diagnostics, and the expected `render` output with source. It runs `expectWording` on the hit.
- `IrDiagnosticGolden.CoversEveryCode`: every code that is neither `internal-*` nor `retired-*` has exactly one golden row, those two kinds have none, and the table has 68 rows at `f4ed2f8db` ([source](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Accel.Lang.Test/IrDiagnosticGoldenTest.cpp#L927-L935)). Adding a code without a golden fails here.
- `expectWording` ([`IrWording.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Accel.Lang.Test/IrWording.hpp)): message and labels start lower-case (a leading `GLSL` or `Vulkan`, or a quote, is allowed), nothing ends in a period, and a note that starts with `while` continues with a space.
- `IrDiagnosticTest.cpp`: the two-span overlap, the fix that recompiles, and that errors and merged nodes in included modules name their own file.

## diagnostic-codes.json

`Engine.DiagnosticCodes.Test` ([`CodesExportTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.DiagnosticCodes.Test/CodesExportTest.cpp)) is the aggregate over every bundle's table. It holds a list of table spans (five at `f4ed2f8db`: ASL, package storage, serialisation, editor actions, render graph; [source](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.DiagnosticCodes.Test/CodesExportTest.cpp#L16-L22)) and runs two tests:

- `DomainsUnique`: no two tables share a domain (it compares each table's first entry).
- `ExportWritesEveryCode`: writes `diagnostic-codes.json` into the **current working directory** of the test run, sorted by code, and checks that it holds one object per code.

```json
[{"code":"ASL0001","key":"unexpected-character","summary":"character starts no token","slug":"asl/0001"}, ...]
```

The file is the input for the site's code list and explanation pages (S64). Nothing consumes it yet, and no `reference/diagnostics/` pages exist, so the `codeDescription.href` links in LSP output lead nowhere today.

## Walkthrough: add a code, emit it, word it, test it

**1. Pick or add the code.** Reuse a code if the failure is the same kind as an existing one; codes are per kind, not per site. Otherwise append a row to the bundle's table with the next number. Never reuse or renumber. The key is kebab-case and says what went wrong. The summary is one lower-case line without a period that describes the kind, not one instance. A compiler-bug code starts its key with `internal-` and its summary with `compiler bug: `. The row below is a made-up example:

```cpp
{ { { { "ASL" } }, 77 }, "missing-entry-point", "module has no 'main' function" },
```

A new bundle gets its own `<Bundle>/Diagnostic/Codes.hpp` with a table and a `consteval` accessor like `codes::asl` (the smallest real one is [`Engine.Storage.Package/Diagnostic/Codes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Package/Diagnostic/Codes.hpp#L8-L20) with `codes::sto`), and its table goes into the `tables` array in `CodesExportTest.cpp` (and its library into that test's `CMakeLists.txt`). A four-letter domain cannot be written as a string literal (`"STOR"` needs five chars with its terminator, `domain` holds four); spell it as characters.

**2. Emit it.** Use the bundle's helper if there is one; otherwise the builder:

```cpp
return Diagnostic::error(codes::asl("missing-entry-point"), "module '" + mod_.name + "' has no 'main' function")
	.at(spanIn(mod_, loc_))
	.note("every stage module needs exactly one 'main'");
```

A secondary place is a `.label(span, "first declared here")`. A fix is `.fix(Fix { "add an empty 'main'", { TextEdit { span, "fn main() {}\n" } }, Applicability::eMaybeIncorrect })`; use `eMachineApplicable` only when applying it blind is always right, because the editor will offer it as a one-click button.

**3. Word it** ([design section 5](../../topics/diagnostics-and-crash/diagnostics-design.md#5-result-convention)):

| Part | Rule | Example |
|------|------|---------|
| message | starts lower-case, no trailing period, one sentence, names things in single quotes, type names quoted | `cannot borrow immutable 'a' as mutable` |
| label | a short phrase about that place, not a sentence | `overlaps the '&mut' argument` |
| context note | `while` plus a gerund | `while composing effect 'pp'` |
| other note | a full clause that explains why; a second sentence of a message becomes a note | `GLSL has no 8-bit stage interface variables` |
| fix title | imperative, names the change | `declare 'a' with 'let'` |

No compiler jargon in user text: no `ir`, `lowering`, lanes, waves or derivats. Say "invocations", "compile step".

**4. Test it.** For ASL, add one row to the golden table in `IrDiagnosticGoldenTest.cpp`: the key, a minimal source, a producer (`parseD<...>`, `resolveD`, `mergeD`, ...) and the expected render. Run the test once with an empty expectation and copy the `ACTUAL[...]` text from the failure, after checking it by eye. `CoversEveryCode` checks the row count (`68uz` at `f4ed2f8db`), so raise it. For a new bundle, add a table test like `CodesTest.cpp` and render goldens of your own; the generic renderer and LSP tests live in `Engine.Diagnostics.Test`.

```text
rtk cmake --build .\cmake-build-debug-visual-studio-clang --target Heliogrim-Engine.Accel.Lang.Test -j 7
rtk .\dist\Debug\amd64-windows\Heliogrim-Engine.Accel.Lang.Test.exe --gtest_color=no --gtest_filter=Codes.*:IrDiagnostic*:IrWording.*
rtk cmake --build .\cmake-build-debug-visual-studio-clang --target Heliogrim-Engine.DiagnosticCodes.Test -j 7
rtk .\dist\Debug\amd64-windows\Heliogrim-Engine.DiagnosticCodes.Test.exe --gtest_color=no
```

## Debugging

| Symptom | Cause |
|---------|-------|
| compile error "call to consteval function ... is not a constant expression", pointing at `unregisteredDiagnosticCode` | the key passed to `codes::asl(...)` is misspelled or not in the table |
| assertion in `Diagnostic::message()` or another accessor | the diagnostic is empty: moved from, or default-constructed |
| assertion in `propagate` | called on a success result, or on an empty `Diagnostics` list |
| log shows the diagnostic but no source line and caret | expected: `LogSink` renders without a `SourceLookup` |
| a warning from a shader is logged once, then never again | module warnings are logged inside the variant cache's build function, so a cache hit does not log them |
| the same error is logged on every compose | expected: a failing variant is not cached and is reported again |
| `Failed to lay out ir stages: <message>` without a code | `StageComposer` logs `artifactOf` failures (at `a7252c7f`: `appendBindLayout` clashes) with `Logger::error` and the message only, not through `LogSink` |
| caret on the wrong token | span defect [#189](https://github.com/Heliogrim/Heliogrim-Engine/issues/189). `break`, `discard` and empty-range carets were fixed in `10d96933b` (the goldens at `f4ed2f8db` put them on `break`, `discard` and the range); compare against the golden before reporting a new one |
| caret looks shifted under tab-indented code | the snippet line keeps the tab, the caret line pads with spaces (a tab is one column); see `M:4:4` above |
| `codeDescription.href` 404s | no code pages are published yet (S64) |
| a module warning does not show up in a unit test | `Module::warnings` is not logged by `parseModule`; only `resolveStageIr` logs it (through `LogSink`). In a test, read `mod.warnings` directly |
| `Failed to key pipeline for effect '...'; it is not retried.` | the pipeline cache could not build the shader key; the compose diagnostics were logged just before it ([Accel compiler](../accel/compiler.md#debugging)) |

## Storage, import and serialisation

W05.3, merged 2026-12-15 (PR [#421](https://github.com/Heliogrim/Heliogrim-Engine/pull/421), 18 commits, `57b36318c`). Decisions: Q05.3 (record edits), Q05.4 (typed storage signatures), and Q05.5 to Q05.7 in the [work page](../../topics/diagnostics-and-crash/work.md#decisions-2026-11-08) (agent rulings, owner confirmed for now 2026-12-15).

**Code tables.** Append-only: add the next number, never reuse or renumber. `ASL` 1 to 76 (see above), `STO` 1 to 10 (7 access denied or locked, 8 io failed, 9 invalid request, 10 out of memory are new), `SER` 17, `IMP` 1 to 16 in `Editor.Import/Diagnostic/Codes.hpp` (`IMP0003 part-invalid`, `IMP0013 record-unreadable`, `IMP0014 record-read-only`, `IMP0015 material-missing`, `IMP0016 record-path-unknown` among them), `RG` 22, `EDT` 2.

**Storage boundary.** `StorageSystem` keeps its typed error signatures (Q05.4). `toDiagnostic(error, location)` in `Engine.Storage.System` converts at the sites that report; `CommitError` splits by kind: refused is the `SER` save-refused code, `eLocked` and `eAccessDenied` are `STO0007`, the rest `STO0008`. `readTextViaStorage(system, scheme, path)` returns `Result<Opt<String>, diag::Diagnostic>`: `Ok(None)` for an absent file (callers try the next candidate), an error diagnostic for a real failure. Boot and shader reads (`RenderInit`, `IrIntermediate`) log a candidate's storage error only when no candidate succeeds.

**Import.** Translators get a diagnostic sink. The glTF translator reports skipped primitives and texture slots as `IMP0003` warnings. `Validate` warns `IMP0015 material-missing` once per mesh (not per primitive) with an `AssetPath` location and, when the caller injects a default-material guid (`Opt<AssetGuid>` on `StepContext` and `ImportPipeline::run`), a `MachineApplicable` fix with one `RecordEdit` assigning it. A mesh whose record already has a `material` override is skipped. The editor-side caller is meant to pass `assets::materials::default_brdf_guid`; no production caller of `run` exists yet (W49.2).

**Record overrides and `applyFix`.** `applyFix(ImportRecord&, const Fix&)` in `Editor.Import/Record/ApplyFix.hpp` is all-or-nothing: every record path is validated before any write. Override keys are `material` (the per-mesh default for primitives naming no material) and `slot:<n>`; their values are typed as guids, parsed with the strict non-throwing guid decoder (now in `Engine.Common`, shared with `LevelAsset`); an unparsable guid is an error before any write; other keys stay strings. The record's source url is compared after the same UTF-8 normalisation on both sides, never throwing. A read-only record (`record_.readOnly`) refuses with `IMP0014`; an unknown path gives `IMP0016`; record state (`eSourceDeleted`, `eSourceMissing`) does not block a fix.

**Serialisation.** A truncated archive reports `SER` with `ByteOffset`, whose blob now names the archive (the url), with the field path in a note when non-empty; it falls back to the field path when the url is empty. Render goldens pin `STO` and `SER`.

The empty `Engine.Resource.Import` bundle is removed. The importers in use live in `Engine.Graphics` and `Engine.Audio`; the new [import pipeline](../import-pipeline/index.md) lives in `Editor.Import`.

**Not built yet.** Editor diagnostics panel, fix button and code links (W05.5). Production import service calling the pipeline, and `ResolveMaterials` plus the `AssetFactory` override path that make the stored override take effect (W49.2). The `IMP0015` fix therefore only edits the record today.

## Limits and known issues

- **Partly migrated.** Package storage, serialisation, the render graph, editor actions, storage guard errors, import and `SER` byte offsets report diagnostics (W05.3, `57b36318c`); the editor panel, fix button and code links wait for W05.5. `ActorPath` has no producer; `propagate` has no engine caller.
- **Not every compiler log is a diagnostic.** The layout clash in `StageComposer` and `"Ir stage skips profile '...' modules without ir"` in `StageIr` go to `Logger` directly.
- **Single-line LSP ranges.** `SourceSpan` has no end line, so the LSP range ends on the start line at `column + length` (a `shortcut:` in `Lsp.cpp`). Fix edits that span lines get the same treatment.
- **LSP uris are file names.** `SourceSpan::file` is the ASL module or include name (`M`, `shared/math.asl`), not a `file://` uri. A language server has to map it.
- **Text edits have no applier in the engine.** Only a test helper applies them; `applyFix` handles record edits on the import record only.
- **Parser annotation names are not all quoted** (`@spec`, `@when`, `@tess_ctrl`, ...), so some sibling messages disagree on quoting; left open after W05.4.
- **The misspelled-key compile failure is checked on clang-cl only**, not on MSVC `cl`.
- **`LogSink` has no capture hook.** `LogSinkTest` only checks that each severity path runs; it cannot assert what was logged.
- **`labels` is a `Vector<Label>`**, not the `InlineVector<Label, 2>` of the design, because `InlineVector` cannot be copied (a `shortcut:` in `Diagnostic.hpp`). One extra allocation per labelled diagnostic, on the failure path only.

## Changing it

- The bundle is small: `Code`, `Diagnostic`, `Render`, `Lsp` and `Sink` each have a `.hpp` and `.cpp`; `Severity`, `Location`, `Fix` and `Propagate` are header-only. Keep it on `Engine.Common` and `Engine.Asserts` only; anything that writes (log, editor, file) belongs in a sink in a higher bundle.
- A new location kind touches `Location.hpp`, `appendLocation` in `Render.cpp`, `lspUriOf` and the range code in `Lsp.cpp`, and their tests (`Render.EachLocationKind`, `Lsp.AssetPrimary`).
- Record edits (after S01) change `Fix::edits` into a variant; that touches `Fix.hpp`, the fix line in `render` and `toLspCodeActionsJson` only.
- A change to the render format changes every golden in `Engine.Diagnostics.Test/RenderTest.cpp` and all 68 rows in `IrDiagnosticGoldenTest.cpp` (at `f4ed2f8db`). A change to the JSON changes `LspTest.cpp`.
- Rewording an ASL message changes its golden row and any `.message()` comparison in the other `Ir*Test.cpp` files; `expectWording` runs in most of them.
- Tests: `Heliogrim-Engine.Diagnostics.Test` (code format, builder, copy and move, `propagate`, render goldens, LSP, sinks, `LogSink` smoke test), `Heliogrim-Engine.DiagnosticCodes.Test` (domains, JSON export), and in `Heliogrim-Engine.Accel.Lang.Test`: `CodesTest`, `IrDiagnosticGoldenTest`, `IrDiagnosticTest`, `IrWordingTest`.
