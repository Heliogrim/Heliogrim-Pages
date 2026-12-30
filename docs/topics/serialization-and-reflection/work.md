# Work: Serialisation, Reflection, VCS-Friendly Formats

**Systems** S01, S09, S41 · **Issues** [#83](https://github.com/Heliogrim/Heliogrim-Engine/issues/83), [#91](https://github.com/Heliogrim/Heliogrim-Engine/issues/91), [#121](https://github.com/Heliogrim/Heliogrim-Engine/issues/121); absorbed #3 to #9 · **Track** A, C · **Milestone** M1 to M2
**Status**: <span class="hg-status summary">plan</span>. Work breakdown for [Serialisation, reflection and VCS-friendly formats](index.md).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).

## Cross-reference

| Existing page | What it already settles | Still open or in tension |
|---|---|---|
| [Serialization evolution exploration](serialization-evolution-exploration.md) | Current encoding (1-byte tag + 8-byte size, constant-size tags unskippable, string keys, `@` symbols); package header and footer; rules to add (round trip, per-record checksum, every tag skippable, schema version per type, header version separate from schema version); MessagePack-style dense ideas; VCS strategy (manifest + LFS blobs, cooked out of Git) | Text form syntax; lazy vs eager upcast; GUID assignment on duplicate import; migration of existing `.pkg`; URL resolution order |
| [Actor archetypes design](../actors-and-scene/actor-archetypes-design.md) | Generated serialisation keyed by slot path with a layout hash; no-macro, no-self-registration reflection rule | Layout hash becomes one input of the schema version; reflection v2 must keep the explicit module-init rule |
| [Actor system exploration](../actors-and-scene/actor-system.md) | Causality and serialisation sections | Nothing blocking |
| [Scripting native codegen exploration](../visual-scripting-hmr/scripting-native-codegen-exploration.md) | Needs a reflection backend; C++26 reflection unavailable | S09 is that backend; no language reflection |
| [Storage exploration](../storage-streaming/storage-exploration.md) | Package index use | S41 content addressing changes the index to hash keys |

## Architecture

- **Bundles**: `Engine.Serialization` (+`.Structures`, `.Layouts`) extended in place: `SchemaVersion`, record headers, skip and preserve, upcaster tables, text writer and reader. `Engine.Reflect` extended: hashed type identity, attributes, functions, enums. `Engine.Crypto` gains SHA-256 (and BLAKE3 if measured). New `Engine.Resource.Package.Content` (content-addressed blob store, manifest).
- **Layer**: L2 services. Remove `Engine.Serialization` including `Heliogrim` (layer violation on the modules page).
- **Provides**: versioned records, skippable unknown records, per-record checksums, canonical text form, upcasters; stable `TypeId`, field attributes, function reflection; blob store and manifest with LFS pointers.
- **Consumes**: `Diagnostic` (S05) for corruption and version reports; hash function (`Engine.Crypto`).

## Code design

| Type | Contract |
|---|---|
| `SchemaVersion` | Superseded 2026-11-20: no per-type static; a type's revision is the count of its registered migration steps, `@rev` written only when > 0 ([design](serialization-design.md) §4.2). |
| `RecordHeader` | Dropped by owner review 2026-11-20: no typed-record header, no per-record checksum; identity stays `@type`, revision is `@rev` only when a migration exists ([design](serialization-design.md) §4). |
| `OpaqueRecord` | Dropped 2026-11-20: unknown data is not preserved, its save is refused (Q01.4, design §5). |
| `Upcaster<T>` | Now `Migration { type_id, from, fn }` in per-bundle tables, bytes steps by default, native steps last (design §4.2). |
| `TextWriter` / `TextReader` | Canonical YAML subset emitted and parsed through the vendored `ryml` (decision Q01.3): block style only, sorted keys, scalars typed by the schema and never guessed, numbers formatted by the engine with `std::to_chars` and passed as plain scalars, binary as base64 or a blob hash, `@` symbols as `@name`, unknown keys not kept (superseded by owner review 2026-11-20: unknown data is not preserved, its save is refused, Q01.4, [design](serialization-design.md) §5; owner, 2026-12-04, Q-015a); byte-identical on re-save. W01.4 first verifies that the `ryml` emitter is deterministic under these rules; if not, fall back to an own grammar. |
| `DenseEncoding` | Behind a format flag; MessagePack-style fix forms, interned keys per archive, native-layout `Layout` payloads; adopted only after W01.3 measures size and speed. |
| `TypeId` | Content hash of the fully qualified name plus the field layout; equal across processes and DLL reloads; `TypedMetaClass` keeps its address for fast paths but identity compares by hash. |
| `FieldMeta` | `{ name, type id, offset, attributes: span<Attribute> }`; `Attribute` is a small tagged value (editor display, replication policy, serialisation policy). |
| `FunctionMeta` | `{ name, signature type ids, invoker: fn(void* self, span<Arg>) -> Result<Value, Diagnostic> }` for visual scripting (S47) and the test driver (S54). |
| `EnumMeta` | Names and values with attributes. |
| `BlobStore` | `put(bytes) -> Hash`, `get(Hash)`, sharded path; `Manifest` maps asset GUID to blob hashes and record metadata in the canonical text form; `LfsPointer` emission for blobs under version control. |

Placement (W01.1 rev 3 supersedes the schema part, see design and plan): `Engine.Serialization/Schema/Migration.hpp`, `Engine.Serialization/Load/{LoadContext,Validate}`, `Engine.Serialization/Text/{Writer,Reader}.{hpp,cpp}`, `Engine.Reflect/{TypeId,FieldMeta,FunctionMeta,EnumMeta}.hpp`, `Engine.Resource.Package.Content/{BlobStore,Manifest,LfsPointer}`. Fixtures: `Engine.Serialization.Test/fixtures/v<N>/` one file per serialised type.

## Work chunks

### W01.1 Schema versioning and record format design · design · done 2026-11-24 (revision 3, owner rulings Q01.5 to Q01.7 in; executed as W01.2)

- **Goal**: record header, skip and preserve, checksums, upcaster table, where a type's version lives, relation to package header version, migration of existing packages.
- **Inputs**: exploration sections 1a, 2, 3; `Engine.Serialization/Structure`, `Processor.cpp` CRC code, archetype generated serialisation (PR #81).
- **Output**: [`architecture/serialization-design.md`](serialization-design.md) (revision 3, 2026-11-20); plan untracked at engine `docs/superpowers/plans/2026-11-20-schema-versioned-records.md` (9 tasks, branch `feat/robust-records`).
- **Questions**: Q01.1, Q01.2.

### W01.2 Implement versioned records, skip, checksums, upcasters, fixtures · execute · in progress, PRs [#227](https://github.com/Heliogrim/Heliogrim-Engine/pull/227) to [#231](https://github.com/Heliogrim/Heliogrim-Engine/pull/231) merged 2026-11-24, on `master`; three actor fixtures wait on [#236](https://github.com/Heliogrim/Heliogrim-Engine/issues/236)

- **Done when** (edited 2026-11-24, owner ruling on #83): version-N record loads at N+1; a record with unknown fields loads with a warning and its save is refused; a flipped byte in a package is rejected with a diagnostic naming the package (checksums per package, not per record; revisit if recovering data from damaged packaged archives comes into scope); version-N fixtures exist for every serialised type. Text form moved to W01.4/W01.5.
- **Q01.6 result** (owner, 2026-11-24): the layout copy plan measures about 10 to 15% below `memcpy` at 16 MiB and above; accepted, not blocking W01.2. Tuning toward about 5% goes to W01.6.
- **Result (merged, 2026-11-24)**: load-panic fixes #227 (#210 to #219), #228 (#221), #229 (#222), #230 (#223), then `feat/robust-records` as #231 (closes #220; 35 signed commits, head `99bb73398`) merged into `feat/wip`. Layout hash and stream are build-config independent. Open for #83: revision 0 fixtures for CameraActor, DirectionalLightActor, PointLightActor (actor `hydrate` runs before components attach, #236).

### W01.6 Layout serializer throughput · explore+execute · after W01.2

- **Goal**: close the layout copy plan to about 5% of `memcpy` at 16 MiB and above, measured on an optimised build (W01.2 Task 8 recipe: pinned core, at least 10 processes, interleaved reps).
- **Research first**: `memmove` as the baseline and as the copy primitive inside the layout passes (overlap rules, in-place loads); W01.2 measured layout/`memmove` at 0.43 to 0.71.
- **Native fast path** (owner, 2026-11-24): mass `memcpy`/`memmove` of whole slots into allocated regions. The portable stream (L8) stays the format of record; a native section beside it is keyed by a native hash (offsets, `sizeof`, stride, build config), holds slots as they lie in memory, and loads with one copy of `count × stride` plus the ref and pointer patch pass. Only relocatable slot types (`relocatable_v`) qualify. A native hash mismatch falls back to the portable stream without error. Fits cooked packages built for one config; editor data stays portable. Open: where the native section lives (package archive or derived cache), and how padding bytes are cleared so the dump stays deterministic.

### W01.7 Post-materialize reference resolution · design+plan · done 2026-12-22 (accepted by the owner for now; implemented by W01.8; [#246](https://github.com/Heliogrim/Heliogrim-Engine/issues/246))

- **Goal**: one resolve step after a load unit (actor, level) is fully built: instantiate, hydrate, attach, then resolve references in one pass, on the structured and the layout path alike (`resolveLayout`, L5, becomes its layout case).
- **Constraint** (owner, 2026-11-24): a no-op for strict archetypes that need no post-step, decided at compile time (no `refs`, no resolve hook means no code in the pass).
- **Found by**: #236. The camera and light prefabs resolved their components by guid inside `hydrate`, before the components were attached; [#241](https://github.com/Heliogrim/Heliogrim-Engine/pull/241) makes them archetypes, so they no longer need it. References to other actors, a plain actor's references to its own components, and forward references within a level still have no place to resolve.
- **Output**: section next to L5 in [`architecture/serialization-design.md`](serialization-design.md) (load unit, phase order, hook shape, diagnostics); plan.
- **Open**: unit boundaries (level vs package, streaming), order with fibers and async storage (W03.4), references across units.
- **Result (2026-12-03)**: [serialization design §15](serialization-design.md#15-post-materialize-reference-resolution-w017); plan `docs/superpowers/plans/2026-12-03-post-materialize-resolve.md` in the engine checkout. One pending-reference list per load unit (level; actor root unit left as a seam), filled after `hydrate` from compile-time `Structure<T>::refs` / `Layout<T>::refs`; no refs means no code and a `nullptr` resolve op. Order: instantiate, hydrate, attach, home, resolve, publish (`Universe::publishActors`). Checked lookups through the guid table (scan on identity part 1), `unresolved-reference` at the field with `warnAt`, unknown-data mark, save refused. `resolveLayout` becomes the layout case. Cross-unit references, streaming, editor undo and re-load stay seams.
- **Refresh (2026-12-21)**: design and plan checked against master `a45afed7e` ([§15.16](serialization-design.md)). Identity part 2 is merged, so the guid lookup is one hash lookup and call 10 is closed. World partition call 27 splits the pass into resolve and report (call 20). New conflict K4: saving a cell can silently drop a reference into an unloaded cell (call 21, gates W40.2's cell save). Calls 1 to 8 decided 2026-12-21 (call 3 with a forward declaration instead of the sink interface). Calls 9 and 11 to 21 decided 2026-12-22 (call 10 closed). Two independent reviews on 2026-12-22 led to corrections in both and to two new calls: 22 (guids of layout slots: stored in the dump) and 23 (bound references into a cell that unloads, for W40.2), both decided 2026-12-22 for now. The owner accepted the design for now on 2026-12-22. W01.8 builds it; W40.2 steps from 8b on need its code.

### W01.8 Implement post-materialize reference resolution · execute · done 2026-12-25 (on `master`, [#547](https://github.com/Heliogrim/Heliogrim-Engine/pull/547); [#246](https://github.com/Heliogrim/Heliogrim-Engine/issues/246), [#344](https://github.com/Heliogrim/Heliogrim-Engine/issues/344), [#535](https://github.com/Heliogrim/Heliogrim-Engine/issues/535))

- **Goal**: build W01.7: saved actor and component references resolve in one pass after a level load, on the structured and the layout path, and are written back on save.
- **Inputs**: [serialization design §15](serialization-design.md#15-post-materialize-reference-resolution-w017); plan `docs/superpowers/plans/2026-12-03-post-materialize-resolve.md` in the engine checkout (8 tasks; task 4 fixes the level load part of #344, task 6 fixes #535).
- **Note**: overlaps with [PR #525](https://github.com/Heliogrim/Heliogrim-Engine/pull/525) in `Engine.Level` and `Engine.Core/Universe`. W40.2 steps from 8b on need this code.
- **Done when**: all 8 tasks are on `master`, the `PostResolve` suite passes and the system page is updated.
- **Result (2026-12-25)**: on `master` ([#547](https://github.com/Heliogrim/Heliogrim-Engine/pull/547)). It closed #246 and #535 and fixed the level load part of #344; the editor callers of #344 stay open. How it works: [actors, references in a level load](../../systems/actors/index.md#references-in-a-level-load).

### W01.3 Dense encoding benchmark · explore · after W01.2

- **Goal**: measure MessagePack-style fix forms, key interning and native-layout payloads against the 9-byte-per-key form on real packages.
- **Output**: results section in the exploration; adopt or close.

### W01.4 Canonical text form · design+plan · in review (design and plan written 2026-12-03, waiting for owner acceptance)

- **Goal**: syntax, float formatting, symbol writing, text for VCS assets and binary for packages, editor save path.
- **Output**: section in `serialization-design.md`; plan.
- **Questions**: Q01.3.
- **Result**: [serialization design §14](serialization-design.md); spike on local branch `spike/text-form-ryml` shows the vendored `ryml` v0.9.0 emitter is deterministic with per-node styles (block containers, plain identifier keys, double-quoted strings and `@` keys, plain engine-formatted numbers), byte-identical under clang-cl and cl; W01.5 plan untracked in the engine checkout (`docs/superpowers/plans/2026-12-03-text-form.md`). Open owner questions: Q-015, §14 owner calls.

### W01.5 Implement text form · execute · after W01.4, W01.2

- **Done when**: an asset saved twice is byte-identical and diffs line by line in Git.

### W09.1 Reflection v2 design · design · in review (design and plan written 2026-12-03, waiting for owner acceptance)

- **Goal**: hashed `TypeId`, field attributes, functions, enums, module-init registration, fix and test the transitive `inherits` query. Function reflection covers non-overloaded functions only (Q09.1); the design states how console commands with varying parameter sets are expressed.
- **Inputs**: `Engine.Reflect` (`TypedMetaClass`, `InheritMeta`), #80 registration rule, scripting native codegen exploration (reflection backend needs), replication needs (S56).
- **Output**: `architecture/reflection-design.md`; plan.
- **Questions**: Q09.1, Q09.2.
- **Result (2026-12-03)**: [`architecture/reflection-design.md`](reflection-design.md). Identity pair `nameId` (the unchanged `@type`) plus `shapeHash` (L8-style field tuple, transitive over by-value fields), everything keyed by `nameId`; explicit `registerTypes` per bundle into an engine-owned registry with units; closed attribute variant; bounded `Value`, `ref<ClassMetaBase>` roots and `FieldPath`; non-overloaded functions with defaulted or `span<const Value>` parameters for console commands. The disabled transitive test likely queries with `ctid` against static `typeId`s. Plan untracked at engine `docs/superpowers/plans/2026-12-03-reflection-v2.md`. Owner points Q-009, Q-011.

### W09.2 Implement reflection v2 · execute · after W09.1

- **Done when**: a type's identity is equal in two processes and after a DLL reload in a test; property panel reads attributes; `inherits` transitivity test passes.

### W41.1 Content-addressed packages and manifest design · design · after W01.4, W03.5 (chunk size)

- **Goal**: blob store, manifest, LFS pointers, cooked packages out of Git, hash choice, migration path.
- **Output**: `architecture/content-packages-design.md`; plan.
- **Questions**: Q41.1, Q41.2.

### W41.2 Implement blob store, manifest, LFS pointers · execute · after W41.1, W01.5

- **Done when**: an asset's blob is an LFS pointer in a test repository; a package is rebuilt from manifest plus blob store.

## Decisions (2026-11-08)

| ID | Decision |
|---|---|
| Q01.2 | Upcasters per type by choice; record bytes by default, native structs where a type opts in. |
| Q01.3 | Canonical YAML subset through the vendored `ryml`, schema-typed scalars, deterministic emitter rules (see code design). Own grammar only if the emitter cannot be made deterministic. |
| Q09.2 | Closed attribute set first, safe and strict in-engine types. Plugin compatibility is kept in mind for later, not built now. |
| Q01.4 | Decided 2026-11-20 (owner review): a record the reader did not fully understand loads, its save is refused (`save-refused`). Owner review also decided: no per-type version statics or metadata; no per-asset checksum (package CRC suffices); AoS and SoA roots allowed; constant-size tag set closed, length encoding left to W01.3; structured path favours robustness, layout path raw speed proven UB-free against `memcpy`. |
| Q01.1 | Required for evolution: type identity plus schema version, as Kubernetes' `apiVersion` and `kind` do. Top-level records (asset, actor) carry both: binary `u64` type hash plus `u16` version, text `schema: hg/Actor@3`. Nested reflected types (components, material layers) carry only a `u16` version inside their struct slot, the type being implied by the parent's field schema; plain value structs (vectors, colours, transforms) carry nothing. Length and checksum are separate concerns and exist only on top-level records: length for skipping unknown records and round-trip preservation, checksum for corruption reports with a record path. No per-package type table. Cost: about 16 bytes per top-level record, 2 bytes per nested reflected instance. |
| Q09.1 | No overload or template reflection. Visual scripting nodes are an instruction set, each node binds one reflected function. Native C++ in the same binary uses overloads as a language feature and does not need reflection for it. Console commands with varying parameter sets are reflected as one function with defaulted or `span<Value>` arguments, or as separately named commands; the reflection table never resolves overloads. |

Batch 1 closed for this page. [ADR placeholders](../../decisions/adr/README.md): record schema versioning, text form.

## Questions for the owner

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q01.1 | Where does a type's schema version live: in every record header, or once per type in the package meta section with records carrying only the type id? | W01.1 | Per record header (self-describing records survive copy-paste between packages) |
| Q01.5 | Replace Q01.1 per-record `u16` with a revision derived from registered migration steps, written only when > 0? | W01.2 | Yes |
| Q01.6 | Layout benchmark gate: numeric-only copy plans within 10% of `memcpy` at 16 MiB and above? | W01.2 | Yes |
| Q01.7 | `Layout<T>` gains a `fields` member-pointer list (copy plan, replaces `Layout<T>::version`) for the 5 layout types? | W01.2 | Yes |
| Q01.2 | Upcasters operate on record bytes, on native structs, or per type by choice? | W01.1 | Per type by choice, default record bytes |
| Q01.3 | Text form syntax: the project's own key-value syntax, JSON or YAML? | W01.4 | Project key-value with a strict grammar (deterministic, comments allowed) |
| Q09.1 | Does function reflection need to cover overloads and templates in v2, or free functions and non-overloaded members only? | W09.1 | Non-overloaded members and free functions |
| Q09.2 | Attributes as a closed enum set or an open string-keyed map? | W09.1 | Closed set with an extension slot for plugins |
| Q41.1 | Hash: SHA-256 only (LFS compatible) or BLAKE3 internally with SHA-256 for pointers? | W41.1 | SHA-256 only until a measurement shows hashing on the critical path |
| Q41.2 | GUID assignment on duplicate import of the same source: new GUID, same GUID with a diagnostic, or user choice? | W41.1 | Same GUID keyed by source path hash, diagnostic on collision |
