# CLI Foundation Design

**Status**: implemented (PR [#562](https://github.com/Heliogrim/Heliogrim-Engine/pull/562), merged 2026-12-26). Design accepted 2026-12-24 with the recommendations of all four owner calls (section 11). Issue [#428](https://github.com/Heliogrim/Heliogrim-Engine/issues/428), work chunk [W63.3](work.md). First users: the trace tool and the editor's `--trace`; next: the source linter (W63.4) and the cook CLI ([W53.3](../build-and-deploy/work.md)).

Markers: **Decided** = owner ruling. **Builder's call** = this design's choice, open to correction. **Owner call** = section 11.

Added during implementation, confirmed by the owner 2026-12-26 ("design works for now"):

- A number too large for the type is `out-of-range`. The accepted plan had `invalid-value` for `1e999`. (section 4)
- A `bool` can only be a plain flag option. (section 4)
- A `count` with `min > 0` makes the parameter required. (section 5)
- A clamped parameter takes the nearest limit, with a warning, also for a number too large for the type. (section 5)
- `maxLength` counts UTF-8 bytes. (section 5)
- `-1` for an unsigned type is `invalid-value`, also when clamped (already in the implementation plan). (section 5)
- A floating point number too small for the type becomes 0 and then meets the normal limits. (section 5)
- More declarations do not compile: a limit that accepts nothing, `requiredIf` on an unlisted enum value, an empty help text. (section 5)
- Also rejected, taken from the implementation plan: an enum without names, a `Vector` without `count`, an option named `help`. (section 5)
- A command takes at most 64 parameters. (section 5)
- A flag must not default to true, and the default of a required parameter is not checked. (section 5)
- An enum default outside its own list of choices fails an assert at run time, not at compile time. (section 5)
- A parameter may have both `requiredIf` and `conflicts`. If the two contradict each other, this only shows at run time. (section 5)
- `-` is ordinary text for a `Utf8String`. (section 6)
- No token prints the command list and exits 2 (taken from the implementation plan). (section 6)
- An unknown first token is an unknown option if it starts with `-`, else an unknown command. (section 6)
- Duplicate or empty command names and wrong handler signatures do not compile. (section 6)
- Positional names are free printable ASCII without spaces. (section 6)
- If help cannot be written, the exit code is 1. (section 6)
- Help shows every limit, condition and default, a conflict on both parameters, and `...` for a repeated option. (section 6)
- Error messages echo arguments in full. (section 6)
- A default stream counts as a user of that stream. (section 7)
- `make_tool_project` also links `Engine.Common`, `Engine.Diagnostics` and `Engine.Asserts` (taken from the implementation plan). (section 9)
- An executable with one command declares it with an empty name. (section 9)
- `stats` text output ends in LF instead of CRLF on Windows. The implementation plan had it byte-identical. (section 10)
- `convert` refuses to write onto its own input. (section 10)
- The fuzz target checks values against the tokens and first runs fixed command lines at the limits. (section 12)

## 1. Intent

Every executable parses `argv` by hand today. We will add more tools, partly for agents and for validation, because a rule in an agent prompt is no guarantee and a tool's exit code is. They need one parser that is typed, bounded and hard to misuse, and one way to build a tool.

**Goals**

- One declaration per command yields parsing, limits, conditions and help.
- Malformed input always ends in a diagnostic, never in undefined behaviour, a silent default or a half-filled result.
- Parsed arguments are fixed input: handlers cannot change them.
- A tool starts without booting any engine system.
- Tools compose in a pipe and have stable exit codes.

**Non-goals**: shell completion, prompts, colours, response files, abbreviated options, short options other than `-h`, `.env` files, nested subcommands, localised help.

**Anti-goals**: a second parser beside this one; a parser that knows engine settings; a framework that owns `main` in a way a tool cannot step out of.

## 2. Facts (checked 2026-12-24, `master` at `e1551cade`)

| Fact | Evidence |
|---|---|
| The trace tool cannot open a path outside the ANSI code page | `Heliogrim-Tool.Trace stats trace_日本.hgtrace` reports that the file cannot be opened; an ASCII name opens |
| An `activeCodePage` UTF-8 manifest fixes that | Spike, clang-cl with lld-link on Windows 11: the same `main(int, char**)` receives `??` without the manifest, and valid UTF-8 plus an opened file with it |
| Contradictory declarations can fail at compile time | Spike: a `consteval` builder rejects "A requires B, B requires C, A conflicts with C" and names the reason. Compiled as a plain translation unit, not yet as a module |
| Process start is cheap | Trace tool without arguments: 14 ms median, `whoami` 14 ms, 40 runs each. Debug build, so an indication only |
| `--trace=abc` in the editor logs a warning and the editor starts | `ObservabilityModule::captureFromArguments` |
| W58.1 (in review) plans a `CommandLineProvider` for `--key=value` | [Process roles design](../build-and-deploy/process-roles-design.md) 3.2 |

Libraries: CLI11 2.7.2 is the best external fit (ranges, needs/excludes, subcommands, UTF-8, fuzzed, BSD-3-Clause), but it reports errors by throwing and Q63.2 rules out `throw` / `try` in `Engine.*`. cxxopts and argparse are built around exceptions too. **Decided** (2026-12-24): our own module.

## 3. Module

`Engine.Cli`, namespace `hg::engine::cli`, a named module in the foundation layer. It depends on `Engine.Common`, `Engine.Diagnostics` and `Engine.Asserts` only. Not `Engine.Logging`, not `Engine.Config`: a tool must not pay for either.

| Partition | Content |
|---|---|
| `:Codes` | Diagnostic domain `CLI` |
| `:Command` | `command`, `positional`, `option`, the rules of section 5; `consteval` validation |
| `:Parse` | `parse`: pure function from strings to `Result<Parsed<Args>, Diagnostic>`; `Parsed` gives read-only access to the arguments and to the warnings (clamped values) |
| `:Help` | Help and usage text from the declaration |
| `:Stream` | `Input`, `Output` (section 7) |
| `:Run` | Subcommand dispatch and exit codes |
| `:Text` | Internal: escaping of echoed text, the nearest-name hint |

The parser takes `std::span<const StringView>` and touches no global state, file or environment. That makes it directly testable and fuzzable.

## 4. Declaration

A command's arguments are a plain struct. Its member initialisers are the defaults.

```cpp
struct StatsArgs {
	std::filesystem::path in;
	cli::Format format = cli::Format::eText;
};

constexpr auto stats = cli::command<StatsArgs>(
	"stats", "Prints the frame time percentiles of a capture.",
	cli::positional<&StatsArgs::in>("in.hgtrace", "Capture to read."),
	cli::option<&StatsArgs::format>("format", "Output format.", cli::formats)
);

int main(int argc_, char** argv_) {
	return cli::run(argc_, argv_, "Heliogrim-Tool.Trace", cli::on<convert, runConvert>, cli::on<stats, runStats>);
}
```

A handler is `Result<cli::Outcome, diag::Diagnostic> (ref<const Args>, ref<const cli::Streams>)`. `parse` builds the struct locally and returns it only when every check passed. `run` prints the warnings to stderr and passes the arguments on as `ref<const Args>`, so no handler sees a mutable or partial value. The parser copies text into the struct, so nothing dangles if `argv` does.

The snippet is shortened from the trace tool (`convert` and the handlers are left out). The contract is: fields are named by member pointer, conditions too, and the declaration is a compile-time constant.

**Field types**

| Type | Accepts |
|---|---|
| `bool` | Flag: present is true. `--flag=x` is an error |
| Integers | Whole token, base 10, `std::from_chars` with the field's own type; a number too large for the type is `out-of-range` (**Builder's call**, added after acceptance). The accepted plan had `invalid-value` for `1e999`; that row changed |
| `f32`, `f64` | Whole token, finite only |
| Enum | Closed list of names given in the declaration |
| `Utf8String` | Valid UTF-8 |
| `std::filesystem::path` | Valid UTF-8, not empty. Existence is not checked here: the handler opens it, so there is no gap between check and use |
| `cli::InputPath`, `cli::OutputPath` | A path as above, or `-` for stdin or stdout (section 7). The type is what marks a parameter as usable in a pipe |
| `Optional<T>` | Absent stays empty |
| `Vector<T>` | Repeated option or trailing positionals, with a mandatory maximum count |

A field without a declaration entry keeps its default. A type outside this table does not compile. A `bool` is only a plain flag option: not positional, not `Optional<bool>`, not `Vector<bool>`. (**Builder's call**, added after acceptance)

## 5. Rules

**Presence.** Positionals are required unless the field is `Optional<T>` or `Vector<T>`. Options are optional unless marked `cli::required`. A `count` with `min > 0` also makes a parameter required (see below). (**Builder's call**, added after acceptance)

**Limits**

- `cli::range(min, max)`: outside is an error. This is the normal case.
- `cli::clamped(min, max)`: outside is set to the nearest bound and a warning names the given and the used value. A number too large for the field's type is clamped the same way (**Builder's call**, added after acceptance). Opt-in per parameter, because a silent clamp hides typos.
- `cli::maxLength(n)` for text, in UTF-8 bytes (**Builder's call**, added after acceptance); `cli::count(min, max)` for repeated values. `count` with `min > 0` makes the parameter required, `count(0, n)` is the optional form. (**Builder's call**, added after acceptance)
- A malformed number is always an error, also for a clamped parameter.
- `-1` for an unsigned type is `invalid-value`, also when clamped (**Builder's call**, added after acceptance).
- A floating point number too small for the type (`1e-999`) becomes 0 and then goes through the normal limits, without a message of its own (**Builder's call**, added after acceptance).

**Conditions**

- `cli::needs<&A::x>`: this option requires `x`.
- `cli::conflicts<&A::x>`: not together with `x`. Symmetric.
- `cli::requiredIf<&A::format>(Format::eJson)`: required when that field has that value, defaults included.

`needs` and `conflicts` look at what the user gave, not at defaults. Chains follow from evaluating every rule: if A needs B and B needs C, giving A alone reports B, giving A and B reports C.

**Rejected at compile time**: duplicate or malformed names, one field declared twice, a condition on an undeclared field, a rule that contradicts itself through a chain, a required positional after an optional one, anything after a repeated positional, `min > max`, a limit that accepts nothing (`maxLength(0)`, a maximum count of 0) (**Builder's call**, added after acceptance), a rule that does not fit the field type, an enum without a list of names (**Builder's call**, added after acceptance), a `Vector` without `count` (**Builder's call**, added after acceptance), `requiredIf` on an enum value that is not in the list (**Builder's call**, added after acceptance), an empty help text (**Builder's call**, added after acceptance), a positional name that is not printable ASCII without spaces, an option named `help` (**Builder's call**, added after acceptance). A command takes at most 64 parameters (**Builder's call**, added after acceptance).

**Defaults** must satisfy their own limits. A required parameter has no default to check (**Builder's call**, added after acceptance). A flag must not default to true, because it could never be switched off. (**Builder's call**, added after acceptance) Both are programmer errors, checked with `assertrt` in `parse`, since structs with a path cannot be compile-time constants.

## 6. Grammar

- `--name=value` or `--name value`. In the second form a value may start with `-` only if it is `-` itself or a digit or `.` follows (negative numbers); use `=` for anything else. So `--name -h` is a request for help, not a value.
- `--` ends options. Options and positionals may mix before it.
- `-` alone is a value. It means a standard stream for `InputPath` and `OutputPath` only, and is ordinary text for a `Utf8String`. (**Builder's call**, added after acceptance) For a plain path it is an error that suggests `./-`. Any other token with a single `-` is an unknown option.
- The first token selects the subcommand. An executable with one command, like the editor, has none.
- With subcommands: no token at all prints the command list to stderr and exits 2. (**Builder's call**, added after acceptance) An unknown first token that starts with `-` is an unknown option, any other one an unknown command. (**Builder's call**, added after acceptance)
- Duplicate or empty command names and a handler with the wrong signature do not compile. (**Builder's call**, added after acceptance)
- Command, option and enum value names are lower-case kebab-case and match exactly. Positional names are free printable ASCII without spaces, such as `in.hgtrace`. (**Builder's call**, added after acceptance) An unknown name gets the nearest known one as a hint.
- A non-repeated option given twice is an error, also with equal values.
- `--help` or `-h` before `--` prints help to stdout and exits 0, even when other arguments are wrong. If the help cannot be written, the exit code is 1. (**Builder's call**, added after acceptance)
- Help shows every limit, condition and default. A conflict is shown on both parameters. A repeated option reads `[--tag <text>]...` in the usage line. (**Builder's call**, added after acceptance)
- The first error in argument order is reported; condition errors come after all token errors. Arguments are echoed in full (**Builder's call**, added after acceptance) with control characters escaped, so hostile input cannot drive the terminal.

## 7. Streams and exit codes

- `cli::Input` opens an `InputPath`, `cli::Output` an `OutputPath`; `-` means stdin or stdout. A file really called `-` is `./-`. `parse` rejects a second user of the same direction, a default stream included (**Builder's call**, added after acceptance), so that is bad usage (code 2) before any handler runs.
- Both streams are binary, so Windows does not rewrite line endings or stop at `0x1A`.
- `Input::readAll(maxBytes)` needs an explicit limit and fails above it.
- Results go to stdout, diagnostics to stderr. Nothing else is printed to stdout.
- `Output` checks every write and the final flush. A closed pipe ends the tool with code 1 and no message; on POSIX `SIGPIPE` is ignored for that.
- `cli::Format` (`text`, `json`) is a ready-made option type. With `json` the handler writes one JSON document to stdout. Usage errors and failures are always text on stderr, whatever the format. A failed command promises no complete document on stdout, so a caller checks the exit code and then parses.

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | The command failed, or a checking tool has findings |
| 2 | Bad usage: nothing was read or written |

`Outcome` is `eOk` or `eFindings`. Both "findings" and "failed" exit with 1; they differ in the output: findings come with a complete result on stdout, a failure with a diagnostic on stderr.

## 8. Environment variables and `.env`

**Recommendation: no `.env`, and no environment input in this chunk.** (Owner call 1.)

- `.env` is a convention for deploying services. For us it would be hidden input that depends on the working directory: the same command would behave differently in two worktrees. For a validation tool that is the opposite of what we want.
- Persistent settings already have a home in `Engine.Config`; per-run input belongs on the command line, where a log shows it.
- W58.1 already chose "no environment variable" for the process role.
- No tool needs it today. The existing `HG_*` and `HELIOGRIM_TEST_GPU` variables are switches for tests, benchmarks and fuzzing. They stay as they are.

One real case is ahead: secrets, such as a signing credential in W53.4. They must not be on the command line, where other processes and CI logs can see them. The rule for that day: an option opts in by naming its variable (`cli::env("HG_SIGN_TOKEN")`); the command line wins; the value goes through the same parsing and limits; help shows the name; diagnostics name the variable and never print the value. It is built with its first user, not before.

## 9. Building a tool

- `make_tool_project(TOOL_NAME Trace LIBRARIES ...)` in `cmake/MakeToolProject.cmake`, a thin wrapper over `make_app_project`. It sets the names (`Tool.<Name>`, source in `src/Tool.<Name>.Main`) and the IDE folder, links `Engine.Cli`, `Engine.Common`, `Engine.Diagnostics` and `Engine.Asserts` (**Builder's call**, added after acceptance), and on Windows embeds the UTF-8 manifest (`cmake/tool.manifest`). Output directory and executable name `Heliogrim-Tool.<Name>` stay as today.
- `Tool.<Name>.Main` holds the declarations, the handlers and `main`. Logic worth unit tests lives in a bundle, as `Engine.Observability.Tool` does.
- A tool creates no engine, scheduler or logger unless its job needs one.
- The page documenting the layout is part of the chunk (#428 Done-when).

### Adding a tool

1. Create `src/Tool.<Name>.Main/` with a `CMakeLists.txt` and the source file, `Tool.<Name>.Main.cpp`. The build picks the folder up by itself.
2. In the `CMakeLists.txt` call `make_tool_project(TOOL_NAME <Name>)`; add `LIBRARIES ...` for more than the four above.
3. Declare each command with `cli::command`, write one handler per command and let `main` return `cli::run(...)`. Pass one `cli::on<command, handler>` per command; the first argument then selects it. `run` parses, prints help, errors and warnings, and calls the handler.

Exit codes: a handler returns `cli::Outcome::eOk` (0), `cli::Outcome::eFindings` (1) or a diagnostic for a failure (1). `run` returns 2 for bad usage itself (section 7).

An executable without subcommands cannot use `run`. It declares its command with an empty name and calls `cli::parseCommandLine`, as `Editor.Main` does. (**Builder's call**, added after acceptance)

```cpp
import Engine.Cli;
import Engine.Common;
import Engine.Diagnostics;
using namespace hg;
using namespace hg::engine;
struct HelloArgs { Utf8String name; };
constexpr auto hello = cli::command<HelloArgs>("hello", "Checks a name.", cli::option<&HelloArgs::name>("name", "Name to check.", cli::required));
Result<cli::Outcome, diag::Diagnostic> runHello(ref<const HelloArgs>, ref<const cli::Streams>) { return cli::Outcome::eOk; }
int main(int argc_, char** argv_) { return cli::run(argc_, argv_, "Heliogrim-Tool.Hello", cli::on<hello, runHello>); }
```

### Start time

Measured 2026-12-24 on the development PC (Windows 11, clang-cl, RelWithDebInfo, commit `55052fa36`): wall time from process start to exit, 40 alternating runs each after 3 warm-up runs, taken twice.

| Program | Median | p95 |
|---|---|---|
| `Heliogrim-Tool.Trace --help` | 23.2 ms, 20.9 ms | 25.8 ms, 25.5 ms |
| empty `main` (`/O2 /MD`) | 19.9 ms, 18.3 ms | 22.2 ms, 21.6 ms |

The tool costs about 3 ms more than an empty program. Where these 3 ms go was not measured.

## 10. Migration

**Trace tool.** `convert <in> <out>` and `stats <in>` keep their form. `convert` accepts `-` as output; `stats` gains `--format`. Its text output keeps its wording, but on Windows the line now ends in LF instead of CRLF, because tool output is binary; a script that expects CRLF has to change. (**Builder's call**, added after acceptance) A capture from stdin is left for later: `TraceReader::open` takes a path.

**Editor.** `Editor.Main` parses before the engine is instantiated and passes the typed duration on. `captureFromArguments` is removed; its body after parsing (directory, `requestCapture`, warnings) stays in the module as a function that takes seconds. `--trace` gets the range 0 to 3600; 0 still means no capture. The upper limit is new: today any 32-bit number of seconds is accepted. Malformed or unknown arguments now exit with 2 instead of starting (owner call 2). The editor does not get the manifest: it would change every narrow conversion in the process, and `--trace` is ASCII.

**W58.2.** When it lands, its entries declare `--role` and the other keys through this module and `CommandLineProvider` is filled from the parsed struct. The provider does no parsing. The process roles design (3.2, 3.3) then changes in four places: unknown keys are an error instead of a log line, a malformed role exits with 2 instead of 1, the provider holds declared keys only, and `bootComposition` takes the parsed struct instead of `argv` (owner call 3).

**Left for later** (#428): other existing executables.

## 11. Owner calls (all accepted as recommended, 2026-12-24)

1. **Environment variables.** Recommendation: none now, no `.env` ever, per-option opt-in when signing needs it (section 8). Why: hidden input makes runs irreproducible.
2. **Editor rejects bad arguments.** Recommendation: exit with 2 before boot, for malformed or unknown arguments and for `--trace` above 3600. Why: a typo in `--trace` otherwise costs a full session without a capture. Cost: a launcher that passes unknown arguments stops working.
3. **W58.1 uses this parser.** Recommendation: amend the design in the four places named in section 10. Why: otherwise there are two parsers with different rules. Cost: a deployment that passes a key the binary does not know fails at start instead of running with a log line.
4. **Work ids.** Recommendation: W63.3 for this chunk and W63.4 for the source linter, under S63. Why: the linter enforces the coding standard and needs this first.

## 12. Tests and acceptance

`Engine.Cli.Test`:

- Every field type: valid, empty, trailing garbage, overflow, both bounds and one past each, NaN and infinity.
- Every grammar rule of section 6 and every condition, including a three-step chain and defaults with `requiredIf`.
- Compile-fail targets for the list in section 5, following `Engine.Diagnostics.MisspelledKey`.
- Help text of a sample command against an expected string.
- Pipe parameters: `-` for a plain path, and twice for one direction, are usage errors.
- Streams: `0x1A` and `\r\n` survive stdin and stdout; the read limit holds; a closed pipe gives code 1.

`Heliogrim.Fuzz` gains `CliFuzz`: bytes split at NUL into arguments, parsed against a command that uses every feature. Every input must end in a value within its limits or a diagnostic; each parsed value is also checked against the tokens. Fixed command lines at the limits run once first, because on Windows the target has no coverage guidance and random input never reached a successful `--limit`. (**Builder's call**, added after acceptance) This is strong evidence, not a proof of absence of bugs.

End-to-end (CTest on the real executable): exit codes 0, 1 and 2, `convert <in> -` through a pipe, and a non-ANSI file name.

**Done when**

- The tests above pass with clang-cl and MSVC cl (the whole tree builds with `cl` since PR #508, 2026-12-24), and the fuzz target runs clean for a fixed iteration count under ASan.
- The trace tool and the editor contain no hand-written argument parsing.
- `Heliogrim-Tool.Trace --help` in RelWithDebInfo is measured against a minimal executable from the same build and the numbers are recorded. No fixed bar; a visible gap is explained.
- The tool layout is documented.

## 13. Left to the builder

Exact spelling of the declaration API, diagnostic numbers, help layout, the edit distance behind hints, how the compile-time checks are split into functions, and whether subcommand dispatch is a fold or a table.

**Risks**: heavy templates in a module interface can slow builds or hit compiler bugs; the first task should be the declaration core as a module on both compilers. If `consteval` validation fails on MSVC cl, the checks move to a unit test over the declaration, with the same rules.
