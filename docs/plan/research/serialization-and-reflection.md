# Research: Serialisation, Reflection and VCS-Friendly Formats

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/serialization-and-reflection.md) and [work packages](../work/serialization-and-reflection.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W09.1 (reflection v2 design, Q09.2), W01.4/W01.5 (canonical text form, Q01.3), W41.1 (manifest and content packages, only the merge/diff side), W01.3 (dense encoding comparison) and the test strategy for W01.2 follow-ups (fuzzing).

Skipped on purpose, already settled:

- Record header, skip, checksums, revision-from-migration-steps: closed by [serialization-design.md](../../architecture/serialization-design.md) rev 3 and merged as W01.2 (PRs #227 to #231). Only used here as the yardstick the other engines are compared against.
- Encoding choices (tags, key interning, length encoding): [serialization-evolution-exploration](../../architecture/serialization-evolution-exploration.md) holds the current format and the MessagePack-style ideas; this page adds only FlatBuffers/Cap'n Proto/bitsery as comparison.
- Hashing and LFS pointers (Git LFS pointer spec verified): [research-tooling](../sources/research-tooling.md) section 7.
- Hot-reload state migration (Live++ verified): [research-tooling](../sources/research-tooling.md) section on hot reload.
- Overload/template reflection: ruled out by Q09.1; no evidence gathered for it.
- C++26 reflection is Revisit only (language level is C++23).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Compile-time reflection, C++23 | Explicit per-type descriptors (hand or generated) as the registry format; aggregate probing only as a convenience for plain value structs | Boost.PFR (BSL-1.0) for field iteration of plain aggregates; magic_enum-style enum names with a closed range | P2996 / `std::meta` (C++26) once clang-cl ships it; P3394 annotations | reflect-cpp and Glaze as dependencies (C++20/23 only, 128-member cap, YAML via yaml-cpp, no clang-cl statement) |
| Codegen reflection | Generated descriptor tables from a build-time tool; UHT-style "own tool, own manifest, own generated TU" shape | Clang LibTooling as the parser for that tool; IDL-driven generation (Thrift model) for network/message types | Parsing with LibTooling for attributes on ordinary C++ headers (maintenance cost vs. explicit descriptors) | Macro-per-field self-registration (violates #80 rule); regex/Flex-Bison header parsers |
| Text form and merge | Sorted-key block YAML emitted from schema (Q01.3), one record per file, stable ids for list items | Custom git merge driver with array-as-set rules (UnityYAMLMerge model); Mergiraf as a generic fallback driver | Tree-based 3-way merge as an editor-side feature (conflict UI) | Plain `diff3` as the only merge story for ordered scene data; Unity-style fileID anchors without sorting |
| Schema evolution in shipped engines | Version number per system plus type identity, load-time branch on version (Unreal custom versions); refuse newer-than-binary data | GUID-per-system version domains to avoid merge collisions on a single global enum | Storage/tools/runtime schema split (Frostbite DDF) when editor-only meta fields appear | Single global version enum shared by all teams |
| Binary formats (comparison) | Keep own record format; borrow FlatBuffers' explicit-id rule and `--conform` style evolution check as a test | Cap'n Proto ordinal rules as a review checklist; bitsery as reference for compile-time-checked, no-metadata layout | FlatBuffers/Cap'n Proto as wire format for server messages only if a cross-language client appears | FlatBuffers/Cap'n Proto/bitsery as the asset format (schema compiler or manual field lists duplicate the reflection model) |
| Fuzzing serialisers | libFuzzer targets per reader with a `FUZZING_BUILD_MODE` checksum bypass; structure-aware mutator that parses, mutates, re-serialises; round-trip property | libprotobuf-mutator-style grammar model for the text form | Centipede (libFuzzer successor) when Windows support is clear | Byte-flip-only fuzzing with checksums enabled |

## Compile-time reflection without P2996  (Serves: W09.1, Q09.2)

- All pre-C++26 libraries get names and counts from two tricks: aggregate probing with structured bindings (counts and indexes fields) and parsing the compiler-generated function name (`__PRETTY_FUNCTION__`/`__FUNCSIG__`) for names. Both cap what they can see: Glaze documents a 128-member cap, aggregates only, private members need a friend plus `glz::meta`, enums need registration (S9). magic_enum-class enum scanning defaults to a small numeric range (about [-128, 127]); sparse or large enums yield empty names (search-level, see Gaps).
- Boost.PFR (BSL-1.0) needs only C++14, header-only, aggregates only; field names need C++20. Boost.Describe (BSL-1.0, C++14, macro-based, non-intrusive for structs, private members via an intrusive class macro, lists capped at 52 entries, supports overload disambiguation by function type) is the closest thing to an explicit descriptor table that stays portable.
- Measured cost (Kachalenko 2026, GCC 16.2, front end only, 16 scalar fields / 200 structs per TU): PFR about 0.56 s per 200-struct TU, native P2996 inline enumeration 0.59 s, reflect-cpp and Glaze 3.9 to 4.1 s because their visitors also compute names. Conclusion of the paper: the library outweighs the mechanism. GCC numbers; not transferable to clang-cl, but the ranking (name computation is the expensive part) is likely to hold.
- Heliogrim's rule from #80 (no macros, no self-registration, explicit module init) fits an explicit descriptor table per type (as `Layout<T>::fields` member-pointer lists already do for the layout path, Q01.7). Probing libraries then act only as a helper for flat value structs, not as the registry.
- reflect-cpp and Glaze are full serialisation stacks with their own formats; adopting them would duplicate `access::Structure<T>`. Their value for us is as a design reference for names and enum handling.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [8] Boost.PFR | 2016 to 2026, Boost docs, BSL-1.0 | full | Can | Field iteration for plain aggregates; no names before C++20; aggregates only |
| [9] Boost.Describe | 2020 to 2021, Boost docs, BSL-1.0 | full | Can | Macro descriptors, 52-entry cap, per-type `BOOST_DESCRIBE_STRUCT` is exactly an explicit table |
| [10] reflect-cpp | 2023 to 2026, MIT (bundles yyjson MIT, enchantum MIT, ctre Apache-2.0+LLVM) | full | Ignore | C++20, clang-cl not stated, YAML via yaml-cpp; duplicates our serialiser |
| [11] Glaze | 2022 to 2026, MIT | full | Ignore | C++23 and fast, but 128-member cap, tracks `main`, no clang-cl statement, own format stack |
| [12] Kachalenko, What Field Enumeration Costs to Compile in C++26 | 2026, arXiv 2611.30250 | abstract | Can | Only measured comparison of PFR-class machinery vs native reflection; GCC only |
| [13] P2996R13 Reflection for C++26 | 2025, WG21 | abstract | Revisit | Wording review stage; not in language level; trigger: clang-cl ships it and default build adopts C++26 |

## Codegen reflection  (Serves: W09.1)

- Unreal Header Tool: UBT scans headers for UHT keywords, builds a manifest, runs UHT to generate code, then compiles; UHT is a custom parser, not Clang. Adding new keywords or property types "requires a large number of changes to the engine"; hot reload runs UHT with `-FailIfGeneratedCodeChanges`. This is the lesson: a custom parser is a long-term product to maintain.
- Clang LibTooling is the supported way to parse real C++ standalone, fed by `compile_commands.json`; the page says nothing on AST API stability or clang-cl (S14). Our build already exports a compilation database for clice, so the infrastructure exists.
- Meta's fbthrift generates reflection metadata from IDL (`--gen cpp2:reflection`, split into several headers for compile time) and is moving from the Fatal template library to members generated into each struct (search-level). The model "IDL in, descriptor tables out" avoids parsing C++ entirely, at the price of a second language.
- A small in-house variant (Simon Tech blog, 2019, sizeof/offsetof macros plus Flex/Bison generator, hash of the defining file to detect layout change) shows the layout-hash idea we already use; it is a blog and only a pointer.
- Gap: no public EA material was found (search returned nothing); Frostbite's DDF is covered under evolution.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [14] Unreal Header Tool docs | UE 5.x docs | full | Should (shape only) | Proven build-integrated tool-plus-manifest pipeline; do not copy its macro surface |
| [15] Clang LibTooling docs, Apache-2.0 with LLVM exception | LLVM docs | full | Can | Parser for a future attribute-driven generator; AST churn is the cost |
| [16] fbthrift reflection | Meta, repo | listed | Can | Evidence that IDL-driven reflection scales at large codebases; not opened in depth |
| [17] Simon's Tech Blog, Reflection and Serialization | 2019, blog | listed | Ignore | Pointer only per research rules |

## Text form, VCS-friendly assets and 3-way merge  (Serves: W01.4, W01.5, Q01.3)

- ryml (MIT, C++11) claims YAML 1.2 conformance, about 200 MB/s parse and 600 MB/s emit on Linux release builds (CPU not stated), flat index tree, non-recursive parser, CI with ASan/UBSan/LSan, "extremely tested and fuzzed" without naming campaigns. The README makes no determinism guarantee for emission and the sample shows insertion order, so sorted keys and number formatting must come from our writer (consistent with W01.4's plan to verify first). Container keys are not representable.
- UnityYAMLMerge is the only shipped engine merge tool found: it merges `.unity`, `.prefab`, `.meta` semantically (others only with `--force`), with per-path rules for arrays as `set` (keyed by e.g. `fileID`) or `plain`, exclusions, and float tolerance; exit code 3 means a type-rule conflict (required component) that stays unresolved. Without a fallback it writes no conflict markers, so exit codes must be checked. Lesson: merge correctness needs schema knowledge (which arrays are sets), supplied as rules.
- Mergiraf (tree-sitter + GumTree + PCS triples, modelled on Spork; line merge first, structure only on conflicts; commutative parents resolve add/add as set union; falls back to lines when a revision fails to parse) is a generic merge driver for Git. Supported-language list and licence were not verified (Gaps), so YAML coverage is unconfirmed.
- Diff3 theory (Khanna, Kunal, Pierce 2007): diff3 is the baseline for list-structured data, is not idempotent, and "well-separated edits never conflict" is delicate. Text diff3 on a sorted-key, one-field-per-line YAML works because the canonical form turns structured edits into well-separated line edits; ordered arrays (scene children) remain the risk.
- Godot's TSCN and Unreal's experimental text asset (`FArchive::IsTextFormat`, structured archive, JSON `.utxt`) are the in-engine precedents; the Unreal API page was found by search only, and the unverifiable claims about VCS usefulness are discarded.
- Bitsquid's SJSON (comments, optional commas, compiled to binary resources at build) is the classic "text source, binary runtime" split we already adopt (listed; blog by the original authors, not opened).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [18] rapidyaml README, MIT | 2026, repo | full | Should | Ruled; vendored; add deterministic-emit test as W01.4 gate |
| [19] UnityYAMLMerge docs | Unity docs, current | full | Should | Template for a merge driver with array-as-set rules; sets exit-code discipline |
| [20] Mergiraf docs | 2025 to 2026, Codeberg | abstract | Can | Generic structured merge fallback; licence and YAML support unverified |
| [21] Khanna, Kunal, Pierce, A Formal Investigation of Diff3 | 2007, FSTTCS | listed | Can | Still the only formal account of what line merge guarantees; PDF not readable by our fetcher |
| [22] Bitsquid blog (SJSON, entity system part 5) | 2009 to 2012, blog by authors | listed | Can | Text source plus compiled binary is the shipped precedent |

## Schema evolution in shipped engines  (Serves: W01.2 follow-ups, Q01.1 to Q01.7)

- Unreal has three systems: engine version (only increases, branch name display-only), serialisation version (global enum plus per-system custom versions: GUID + int, registered globally, `Ar.UsingCustomVersion(GUID)`, then branch on `Ar.CustomVer(GUID)`, -1 if absent), and a build ID. Loading a package with a higher version than the binary fails; removed fields are ignored, new fields take defaults.
- The documented failure mode: unloadable newer assets show as null references, and saving the referencing asset writes the null with no warning. This is direct evidence for our ruling "a record the reader did not fully understand loads, its save is refused" (Q01.4).
- The documented branch problem: a single global enum edited by several teams can corrupt assets on merge; hence per-system GUID versions. Our revision-from-registered-migration-steps (Q01.5) has the same property as a merge hazard if two branches add a step with the same `from`; a unique-step test on the table is the cheap guard (inference).
- Frostbite (Chabant, GDC 2018): three schemas (storage, tools, runtime) and "meta" fields that exist only in tools; live edit must not assume storage schema equals runtime schema. Only the GameDev.net write-up (403 here, seen via search) was reached.
- Bitsquid: JSON source, compiled `.pak`, runtime cannot edit; no versioning content found.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [23] Versioning of Assets and Packages | UE 5 docs | full | Should | Shipped, documented failure modes; confirms refuse-save and per-system versions |
| [24] FCustomVersionRegistration / FArchive API | UE API docs | listed | Can | GUID-per-system pattern; read via search summary |
| [25] Chabant, A Tale of Three Data Schemas | 2018, GDC | listed | Revisit | Matters when editor-only meta fields enter reflection (attributes); trigger W09.2 property panel |
| [26] FArchive::IsTextFormat | UE API docs | listed | Ignore | Only proves an API exists; no merge evidence |

## Binary formats as comparison  (Serves: W01.3)

- FlatBuffers (Apache-2.0): add fields only at the end, never delete (mark `deprecated`), type change only same-width, default change unsafe; union variants appended; `flatc --conform` checks a new schema against an old one. Two developers each adding a field can auto-merge into incompatible order, so explicit `id`s turn that into a merge conflict.
- Cap'n Proto (MIT): ordinals sequential and unskippable, added members need higher numbers, type ids derive from name and scope unless explicit, renames safe only with stable ids; moving fields in or out of unions is unsafe.
- bitsery (MIT, header-only, C++11): no IDL, hand-written `serialize(S&, T&)` with explicit sizes, compile-time cross-platform checks, extensions for forward/backward compatibility, optional runtime error checking. Its README table (smallest output and fastest times against cereal, flatbuffers, msgpack, protobuf, yas) is from GCC 10.3 on Ubuntu with the author's own benchmark repo: non-transferable.
- Common finding: every format enforces evolution rules by ordering/ids, and the VCS merge hazard is on the schema, not the data. Our `@type` + `@rev` text form carries names, so the merge hazard moves to migration-step ordering (see above).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] FlatBuffers evolution docs | flatbuffers.dev | full | Can | Rules and `--conform` idea reusable as a fixture-driven evolution test |
| [2] Cap'n Proto language, evolution | capnproto.org | full | Can | Concise safe/unsafe change list for review checklists |
| [3] bitsery README | 2026, repo | full | Can | Reference for explicit-field serialise functions; benchmarks non-transferable |

## Fuzzing serialisers  (Serves: W01.2 hardening, loader panics #210 to #223)

- libFuzzer: target `LLVMFuzzerTestOneInput`, deterministic, one target per format; Windows needs ASan (clang 9+), not `/MD`, not `/INCREMENTAL`; now maintenance-only, successor Centipede. Checksums (PNG CRC) hinder fuzzing: guard with `FUZZING_BUILD_MODE_UNSAFE_FOR_PRODUCTION` to skip them.
- Structure-aware: a custom mutator parses, mutates, re-serialises so every input reaches deep code; the PNG example beat plain fuzzing with an empty corpus against a seeded one; libprotobuf-mutator generates grammar-valid inputs through a proto model (the SQLite example); traces for stateful APIs. Costs "substantial manual work" per format.
- Round-trip testing (parse then write then parse equal) is not covered by these docs; it is a property we get for free from the byte-identical re-save requirement of W01.5 (inference).
- Our design (per-package CRC, no per-record checksum) means the package CRC must be bypassed in fuzz builds, or the fuzzer only exercises the CRC check.
- Existing evidence: libFuzzer entry in [research-editor-quality](../sources/research-editor-quality.md) (verified there); this page re-opened it for Windows constraints.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [4] Structure-aware fuzzing guide | Google fuzzing repo | full | Should | Defines the mutator shape for both the binary record format and the text form |
| [5] libFuzzer docs | LLVM docs | full | Should | Windows constraints, checksum-bypass macro, maintenance status |
| [6] ryml README fuzz and sanitizer claims | repo | abstract | Can | Parser is non-recursive and sanitiser-tested; no campaign details |

## Tension with rulings

- Q01.3 (ryml, deterministic emitter): the ryml README gives no determinism guarantee and shows insertion-order output; no conflict with the ruling, but the "own grammar if not deterministic" fallback in the work page is the likely path for number formatting at least. Not flipped.
- Q09.1 (no overload reflection): Boost.Describe supports overload disambiguation by function type; supports the ruling's premise (cost sits in the descriptor), no tension.
- Q01.4 (refuse save on unknown data): Unreal's documented silent null-on-save corroborates the ruling; no tension.
- Revision-from-migration-steps (Q01.5): see merge-hazard note under evolution; a test, not a flip.

## Gaps

- Mergiraf: supported-language list (YAML/JSON?) and software licence not seen; needs the "Supported languages" chapter and the Codeberg repo.
- magic_enum range limits and Glaze/PFR name extraction come from a search summary plus the Glaze README; magic_enum README itself not opened. Enum range matters for W09.1 enum metadata; spike needed on clang-cl 14.52 toolset with the real enum set.
- No clang-cl evidence for reflect-cpp, Glaze or PFR name extraction; a 1-day spike (compile 200 structs, measure) is the only way, ideally reusing Kachalenko's artifact scripts.
- EA/Frostbite: only the GDC DDF talk (listed); no versioning detail. Bitsquid versioning not found. Meta evidence is repo-level only.
- Diff3 paper PDF unreadable by the fetcher; abstract via search only. Unreal text-asset status in UE 5.x unverified.
- No 3-way merge evidence for ordered arrays in canonical YAML; a spike on real scene files with `git merge-file` versus a rules-driven driver would settle whether a custom driver is needed at all.

## Sources

1. FlatBuffers. Evolving a schema. flatbuffers.dev, current. https://flatbuffers.dev/evolution/ (Apache-2.0)
2. Cap'n Proto. Schema language, schema evolution. https://capnproto.org/language.html (MIT)
3. F. Fraillt. bitsery README. https://github.com/fraillt/bitsery (MIT)
4. Google. Structure-aware fuzzing with libFuzzer. https://github.com/google/fuzzing/blob/master/docs/structure-aware-fuzzing.md
5. LLVM. libFuzzer documentation. https://llvm.org/docs/LibFuzzer.html (Apache-2.0 with LLVM exception)
6. rapidyaml README fuzz/sanitiser claims: same document as 18.
7. libFuzzer structure-aware guide, second use: same document as 4.
8. A. Polukhin. Boost.PFR 2.4. https://www.boost.org/doc/libs/release/doc/html/boost_pfr.html (BSL-1.0)
9. P. Dimov. Boost.Describe. https://www.boost.org/libs/describe/ (BSL-1.0)
10. getML. reflect-cpp README. https://github.com/getml/reflect-cpp (MIT)
11. S. Berry. Glaze README. https://github.com/stephenberry/glaze (MIT)
12. D. Kachalenko. What Field Enumeration Costs to Compile in C++26. arXiv 2611.30250, 2026. https://arxiv.org/abs/2611.30250 (CC BY 4.0; artifacts on Zenodo/GitHub)
13. WG21. P2996R13 Reflection for C++26. WG21, 2025-06-20. https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2025/p2996r13.html
14. Epic Games. Unreal Header Tool. https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine
15. LLVM. LibTooling. https://clang.llvm.org/docs/LibTooling.html
16. Meta. fbthrift C++ reflection and Fatal. https://github.com/facebook/fbthrift (Apache-2.0), listed via search
17. Simon's Tech Blog. Reflection and Serialization. 2019. http://simonstechblog.blogspot.com/2019/ (pointer only)
18. biojppm. rapidyaml. https://github.com/biojppm/rapidyaml (MIT)
19. Unity. UnityYAMLMerge (Smart Merge). https://docs.unity.com/en-us/engine/current/manual/get-started/project-configuration/version-control/smart-merge
20. Mergiraf. Introduction and architecture. https://mergiraf.org/ and https://mergiraf.org/architecture.html (licence unverified)
21. S. Khanna, K. Kunal, B. Pierce. A Formal Investigation of Diff3. FSTTCS 2007, LNCS 4855. https://link.springer.com/chapter/10.1007/978-3-540-77050-3_40
22. Bitsquid. Simplified JSON notation (2009) and Building a Data-Oriented Entity System part 5. http://bitsquid.blogspot.com/2009/10/simplified-json-notation.html
23. Epic Games. Versioning of Assets and Packages in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine
24. Epic Games. FCustomVersionRegistration, FArchive API. https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/FArchive
25. L. Chabant. A Tale of Three Data Schemas. GDC 2018. https://www.gamedev.net/industry/game-developers-conference/2018/a-tale-of-three-data-schemas-r67 (page returned 403)
26. Epic Games. FArchive::IsTextFormat. https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/FArchive/IsTextFormat
