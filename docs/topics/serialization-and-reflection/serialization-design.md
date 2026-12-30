# Serialisation: Schema Evolution and Robust Records (Design)

**Status**: design, draft 2026-11-20, revision 3. Revision 2 followed the owner review of the same day; revision 3 follows an independent review against the code (Fable 5.2), which found 6 blockers and 8 majors, all folded in. Work chunk [W01.1](work.md) (issue [#83](https://github.com/Heliogrim/Heliogrim-Engine/issues/83), system S01). Implementation is W01.2. The dense encoding (W01.3) and the canonical text form (W01.4) extend this page later.

Markers: **Decided** = owner decision (work page Decisions table, or owner review 2026-11-20). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Intent

The engine has two serialisers with different jobs, and this design gives each its own contract.

- **Structured** (`StructuredArchive`, key-value slots) carries assets, levels and actors as authored data. It must:
  - load data that older builds wrote;
  - report damaged or hostile input as diagnostics;
  - never corrupt memory.

  **Decided**: it may be slower for the sake of robustness, maintainability, flexibility and future-proof migration.
- **Layout** (`access::Layout<T>`, archetype layout streams) carries runtime state as long, flat copies. **Decided**:
  - it must be proven free of undefined behaviour;
  - it streams at raw speed, measured against `memcpy`/`memmove`;
  - schema work happens once per stream, never per element.

**Decided** (owner review 2026-11-20): every load ends in exactly one of two outcomes:
- it **succeeds**, possibly with warnings, or
- it is **rejected** with diagnostics and leaves nothing half-built.

There is no undefined behaviour, no unhandled case, no out-of-bounds read or write, no allocation sized by unchecked input, and no assert reachable from file data.

**Goals**

- A type that never changed incompatibly carries **no version metadata** (**Decided**): no static version members, no metadata table that every serialisable type must fill.
- A breaking change is migrated by migration steps registered only for the types that changed.
- Data a reader does not understand is never silently lost or misread. Q01.4 **Decided**: a save of such data is refused.
- Damage is caught by the package checksum.
- Hostile input is caught by the bounded package reader, the bounded slot reader and the layout validation.
- Each layout stream is checked once, then copied as a fixed sequence of `memcpy` runs. It is proven UB-free by sanitiser and fuzz runs, and benchmarked against `memcpy`.
- Every serialised type has a fixture that a test loads.

**Non-goals**: dense encoding (W01.3), text form (W01.4), lazy migration, replication schemas, content-addressed packages and per-blob hashes (W41.1), SoA layout containers (no SoA target exists, section 8).

**Anti-goals**:
- schema checks inside the layout copy loop;
- per-type boilerplate for types that never break;
- byte-for-byte preservation machinery (section 5);
- a per-package type table (Decided, Q01.1).

## 2. What exists (checked 2026-11-20, `feat/cxx-modules` a843b652; same code as `feat/wip` d1bd944e)

**Encoding and identity**

- **Slots**: each slot is a 1-byte `StructureSlotType` tag. The constant-size tags (`0x01`..`0x0B`: bool, integers, float, double) carry no size; every other tag is followed by an `s64` byte size.
- **Unknown tags**: `const_size` returns `-1` for any tag it does not know, so an unknown tag reads as "size follows" and is skipped.
- **Missing keys**:
  - the archetype path skips them (`ArchetypeStructured.inl.hpp:69`);
  - everywhere else, `StructSlot::getRecord` returns `nullptr` (`StructSlot.cpp:178`) and every `into*`/`as*` dereferences it (`RecordScopedSlot.cpp:21-45`). A level without `bounding` or an asset without `name` crashes.
- **Type identity**:
  - `typeId { "Name"_typeId }` (64-bit FNV-1a) is written as `@type` by assets, actors and components;
  - an unknown id hits `assertrt` (`Level.Structured.cpp:49,65,68`, `ActorScheme.hpp:77,83,94`), and so does an `@parent` index out of range.

**Structured reader trusts its input**

- `StringSlot::operator>>` resizes to the stored `s64` size.
- `SeqSlot::getRecordCount` returns the stored count unchecked, and `ActorScheme` resizes a vector to it.
- `findRecord` adds stored sizes without checking sign or bounds, and reads any tag as a key string (`StructSlot.cpp:75-79`).
- A fixed-extent slice target only asserts `size >= storedCount`, then writes past its end in release builds (`SliceSlot.hpp:143,174`).
- A read past the end sets the archive's sticky error, and no slot checks it.
- Nothing in the reader recurses on data today. The validation pass in section 3 will, so it needs a depth limit.

**Archives**

- `MemoryReadonlyArchive::serializeBytes` compares a negative `_pos` against an unsigned size, so `_pos = -8, size = 8` reads out of bounds. It also ignores `_limit` (`MemoryReadonlyArchive.cpp:42`).
- `StorageReadonlyArchive` ignores `_size` (`:28`).
- `WindowedBlob` checks its offset with `assertrt` (`WindowedBlob.cpp:39`).

**Package container**

- **The header and index are trusted**:
  - `index.resize(indexSize / 32)` uses the stored size (`Load.cpp:71-79`);
  - a duplicate archive guid hits `assertrt` (`Load.cpp:93`);
  - `preload` resizes to the stored archive size and asserts (`PackageReadWriteArchive.cpp:76,82`); only the read-only path checks that the archive fits in its window;
  - the tail is resized to the stored size (`Processor.cpp:299`);
  - a short file trips an `assertrt` (`Factory.cpp:77-103`);
  - the magic bytes are checked only by the pattern matcher, not on open.
- `PackageHeader::version` is written as 1 and never checked.
- The CRC32 is written, byteswapped, through a `u64*` (`Processor.cpp:356-357`), and **never verified**. The test checks the pointer, not the value. `Crc32` restarts when its running value is 0.

**Identity on load**

- `Registry::createActor` inserts into the pool and then `get`s by guid (`Registry.hpp:204-206`). As far as traced, a duplicate guid returns the live actor, which would then be hydrated again and added to the level twice.

**Layout path**

- Validation is once per stream: header, exact total size, fixup table. It commits only after that and writes nothing on failure.
- **The `memcpy` branch never runs for real slots.** `byte_copyable` is tested against slot types (`ArchetypeLayout.inl.hpp:196,213`), and those are components with a virtual destructor, so they are never trivially copyable. Every entry goes through `Layout<T>::load`, which is defined out of line. `StaticGeometryComponent.Layout.cpp:43,53` even resolves assets per element and drops a bad count silently.
- `Layout<T>::version` is a per-type static (u64, all 1), hashed into the layout hash (`ArchetypeDefinition.inl.hpp:112`).
- **Reference fixups confuse types**:
  - `ActorRef::get` uses a `static_cast` with no class check (`ActorRef.hpp:82`);
  - `ComponentRef::get` uses a `reinterpret_cast`, after `resolveComponent` has only checked that the offset belongs to *some* component (`Registry.cpp:327`);
  - `offset_ + actorOffset` can overflow.
  - (Finding as of the review; the offset-based resolve is replaced by serial resolve, rulings 45 and 52.)

**Diagnostics** (W05.2)

- `Result<T, Diagnostic(s)>` is used at boundaries only.
- Inner code keeps small error enums.
- Codes live in per-bundle tables (`STO` is reserved for storage).
- The locations `AssetPath { url, recordPath }` and `ByteOffset { blob, offset, length }` exist, and so does `DiagnosticSink`.
- `Engine.Serialization` and `Engine.Storage.Package` do not link `Engine.Diagnostics` yet.

## 3. Structured path: the bounded reader (Proposal)

Every byte is read through a cursor that knows where its enclosing slot ends. The input is validated once, then hydrated. The first error latches and rejects the load.

### 3.1 Rules

| # | Rule | On violation |
|---|---|---|
| R1 | Every read goes through a `SlotCursor { begin, end }` bound to the enclosing slot; a read that would cross `end` does not happen and leaves the target untouched | `truncated` |
| R2 | stored size `0 <= size <= end - here` (excludes negative sizes, overflow, oversized children) | `malformed-slot` |
| R3 | tag `0x00` and the placeholder `eRecord` (`0xA0`) are invalid in stored data; `0x01`..`0x0B` have their fixed size; every other tag carries a size, unknown ones are skipped | `malformed-slot` |
| R4 | nesting depth at most 64 | `nesting-too-deep` |
| R5 | no allocation is sized from a stored number before it is bounded by bytes left (string length `<= size`, count `* min element size <= size`); per-load allocation budget `max(4 × archive size, 64 MiB)`, charged for every string and container allocation the reader makes | `malformed-slot` / `limit-exceeded` |
| R6 | a typed read checks the stored tag against the requested type before touching the value; lossless integer and float widening is accepted | `type-mismatch` |
| R7 | `bool` is 0 or 1; integer-to-enum conversion goes through `readEnum<E>(slot, validValues)`; indices into data the load built (`@parent`) are range-checked | `invalid-value` |
| R8 | a struct key is an `eString` slot and appears once per struct | `malformed-slot` / `duplicate-key` |
| R9 | the archive's sticky error is checked after every archive read | `truncated` |
| R10 | a missing key yields an empty slot; reading it leaves the default (optional fields); keys a type declares required (`@type`, guid, `@count`) are checked by the scheme | `missing-field` |
| R11 | a fixed-extent target (`std::array`, span) accepts only `storedCount == extent` | `malformed-slot` |
| R12 | an identity (actor guid, component guid) appears once per load and is not already live in the registry; checked before instantiation | `duplicate-identity` |

The archives under the cursor are fixed too, as defence in depth:
- `MemoryReadonlyArchive` gets a signed bounds check and honours `_limit`;
- `StorageReadonlyArchive` honours `_size`;
- `WindowedBlob` returns an error instead of asserting.

### 3.2 Validate, then hydrate

Before any `hydrate`, `validate(root)` walks the slot tree once against this grammar and checks R1 to R5 and R8:

- A value is a fixed-size scalar, or a sized slot whose kind is one of string, slice, map, map entry, struct or seq.
- A struct is a list of `key (eString), value` pairs.
- A seq of size 0 is empty. Otherwise it starts with a `u64` count, followed by that many values.
- Slices and maps carry a count, bounded per R5.
- Unknown sized tags are skipped.

The pass recurses, so it is depth-limited (R4).

### 3.3 Errors from inside hydrate

`hydrate` and the `FnSets` keep their signatures. Errors still reach the boundary:

- A boundary-owned `LoadContext` is reachable from every slot through `RootStructureSlotState`.
- `LoadContext::fail(ReadError)` **latches the first error**; later failures add notes.
- After a failure, a scoped read leaves its target untouched.
- After each staged object, the boundary checks the latch. A latched error rejects the whole load.
- The semantic checks that are `assertrt` today (unknown `@type` at the root, `@parent` range, a null actor from a scheme) become `fail` calls with their code.

### 3.4 All or nothing

- A boundary load (load level, load asset, universe init) builds objects into a staging list.
- On a latched error it destroys the staged objects and returns the rejection.
- On success it commits.
- R12 guarantees that a staged object never aliases a live one, so the rollback never destroys foreign state.

### 3.5 Writing

The writer only writes sizes it computed itself. Patching a size seeks back inside the range it already wrote, and that is asserted. A failed write (archive error) is `write-failed`, and the target is left unchanged, because the storage mutation commits only on success.

## 4. Schema evolution without per-type metadata

**Decided** (owner review 2026-11-20): no static version members in types, and no metadata for every type that may be serialised.

### 4.1 Most changes need no version

| Change | Reader behaviour |
|---|---|
| field added | old records lack the key; R10 keeps the default |
| field removed | new readers see an unread key: `unknown-field` warning, the object is marked (section 5) |
| integer widened, `float` to `double` | accepted by R6 |

### 4.2 Breaking changes get a migration

A rename, a change of meaning or a change of type registers a **migration step** in the owning bundle's table: a plain `constexpr` array next to the type, not a member of it.

```cpp
struct Migration {
    type_id type;   // existing "Name"_typeId
    u16 from;       // upgrades `from` to `from + 1`
    MigrateFn fn;   // nullptr = native step
};
using MigrateFn = Result<void, MigrateError> (*)(ref<const StructScopedSlot> old_, ref<StructScopedSlot> new_);
// MigrateError is a small inner enum + message; the boundary turns it into `migration-failed` with code and location.
```

- **Revision** of a type is the number of registered steps. A type with none is revision 0.
- **Registry checks** run when the registry is built at boot, and an `assertrt` there is acceptable because these are programming errors, not input:
  - steps for a type form the contiguous range `0..n-1`;
  - native steps come last (a bytes step never follows a native one).
- **In data**: a struct with `@type` (and an archetype component entry) carries `@rev` (`u16`) only when its type's revision is above 0. A missing `@rev` means 0. Every byte on disk today is valid revision-0 data, so the container format does not change.
- **Registration**: bundles add their tables in their existing module init, following the explicit-init rule from #80.
- **Running the chain** (Q01.2 Decided: bytes by default, native by choice):
  - each bytes step writes the next revision into a scratch memory archive, and `forwardEntries` copies the entries it does not touch;
  - at the first native step the chain stops;
  - `hydrate` reads `slot.revision()`, a read-only accessor on `StructScopedSlot` (the signature is unchanged), and branches on it.
- **Stored revision above current**: the record has a meaning this build does not know. Hydrating it with old semantics would misread it silently. So it is **skipped like an unknown type**: a `revision-newer` warning, and the parent is marked. At the root, the load is rejected with that code as an error.
- **Base classes**: base fields live in the derived type's struct. A base-field change therefore registers one step per concrete type, all calling one shared function.
- **Value structs** never carry `@rev`. A change to one is a change of every type that holds it.

**Q01.5** (deviation from Q01.1, owner to confirm): this writes the revision only for types with a breaking change, at zero bytes otherwise. Type identity stays the existing `@type`.

## 5. Unknown data: refuse, do not preserve

**Decided** (Q01.4): a save of data the reader did not understand is refused. With that rule, keeping unknown bytes buys nothing, so preservation is dropped (**Proposal**).

- **Unknown field**:
  - `LoadContext` records the keys read **per struct offset**, not per slot object, because `asStruct()` creates new aliases for the same struct;
  - keys are stored as `String`, never as views into storage archives;
  - the scheme evaluates the record after the object's whole hydrate, including base and scheme reads. Unread keys raise `unknown-field` and mark the object.
- **Unknown type** of an actor or component: skipped by size, an `unknown-type` warning, and the parent is marked. An unknown component skips its whole actor, because later `@parent` indices refer to its position.
- **Newer revision**: see 4.2.
- **The mark** is one bit per `Asset`, `Actor` and `Level` (builder's call where it lives).
- **Save** of a tree that holds a marked object fails with `save-refused`, naming each marked object and its reason. Loading for viewing and play stays allowed.

**Issue #83 "Done when" edited 2026-11-24** (owner): "unknown fields survive a load-edit-save round trip byte for byte" becomes "a record with unknown fields loads with a warning and its save is refused with a diagnostic naming them".

## 6. Package: bounded open and verified checksum

**Decided** (owner review 2026-11-20): no checksum per asset or record; the package already has one.

**Proposal**: opening a package validates everything before anything is allocated or read:

- the blob size is at least header plus footer;
- magic bytes, magic version and endianness;
- `version <= 2` (higher: `package-newer`; changed from `<= 1` by W03.10);
- every `{offset, size}` pair in the header lies inside the blob, and their sums do not overflow;
- `indexSize % 32 == 0`;
- every index entry lies inside the content range;
- archive guids are unique (today an `assertrt`);
- `preload` and the tail resize only to validated sizes.

Any violation is `package-malformed`, with `ByteOffset`. The CRC is then verified (`package-checksum`).

- **Superseded (W03.10)**: the whole-package crc described here is replaced by per-archive crcs plus slot and index crcs in format v2 ([package commits](../../systems/package-commits/index.md#as-built-w0310)). The notes below describe v1.
- `Crc32` is fixed (zero restart, const span).
- The stored CRC position and byte order stay as `Processor.cpp:356-357` writes them today: a byteswapped `u32` in the first 4 bytes of the footer slot, read the same way. So existing packages verify.
- **Cost**: one sequential pass over the package at open. W41.1's per-blob hashes can replace this check for streamed blobs.
- The CRC catches accidental damage only. Security comes from the bounds checks above and from sections 3 and 7.

These codes belong to the storage bundle: table `STO` in `Engine.Storage.Package` (diagnostics design §4.2).

## 7. Layout path: one check per stream, then a fixed `memcpy` plan

**Decided**: raw streaming speed, proven UB-free, compared against `memcpy`/`memmove`. **Proposal**:

| # | Rule |
|---|---|
| L1 | Raw-copyable leaf types form an allow-list: non-`bool` integers, `float`, `double`, and arrays of these. `bool`, enums, pointers and handles are never raw-copyable. `std::has_unique_object_representations_v` is **not** used; it is true for `bool`, enums and pointers. |
| L2 | `access::Layout<T>` declares its persisted fields as a `fields` list of member pointers, next to the existing `refs`. A compile-time **copy plan** turns it into runs: adjacent raw-copyable fields merge into one `memcpy` of constant size. Fields that are not raw-copyable become a **checked field** (`bool` stored as `u8`, an enum as its underlying type with a valid-value set) or a **reference** (asset guid, actor or component ref). |
| L3 | Validation runs once per stream, before any write: header hash, count and stream slot size; total size checked with overflow-safe arithmetic against the bytes available; the fixup table; and every checked field's values, which costs nothing for layouts without checked fields. A failure is `layout-mismatch` or `invalid-value` (`ByteOffset`), and nothing is written. |
| L4 | The copy loop after L3 has no branch: per element, the plan's constant-size `memcpy` runs plus checked-field stores that cannot fail. The plan is generated inline in the header. No out-of-line call per element. |
| L5 | References are not resolved in the copy loop. A resolve pass after the copy turns guids into handles. An unresolved guid is an `unresolved-reference` warning, and the field holds an empty handle. Fixup handles resolve only through checked lookups: `ActorRef`/`ComponentRef` verify the resolved class and the entry type against `ClassTables::types`, and the component offset is range-checked against the slot size in L3, with no signed overflow. Amended 2026-12-01: the offset check is replaced by a serial check (ruling 52): a component fixup names the target actor by guid and resolves through the guid table after the load (ruling 46); serials are runtime data, given fresh at load, and never stored; how a fixup names the component (entry index or other) is this serializer's format and may change with its revisions; the byte offset is only a cache for sealed actors and never part of the check. Saved data and layout dumps hold guids, never handles. |
| L6 | The input buffer is never reinterpreted as `T`. Bytes reach aligned target storage only through `memcpy` or checked stores. Dump writes only field bytes (no padding), so output is deterministic and leaks no memory. |
| L7 | Layout data is derived, never migrated (amended by ruling 47, 2026-11-30: a layout stream is also a save format by use case, for a predefined world that does not mutate at runtime; such bundles are rebuilt by cooking when layouts change, and structured serialization stays the save format for runtime data across versions). On mismatch the caller rebuilds from the structured source. `load_layout` returns a small `LayoutError` enum; `ArchetypeOps::loadLayout` and its boundary turn it into the diagnostic. |
| L8 | `Layout<T>::version` is removed. The layout hash covers the `fields` list (name, kind, size and mask of each field), so a field change changes the hash with no manual counter (requirement: no per-type version statics). Revised 2026-11-24 (owner): the hash and the stream carry nothing from the in-memory layout (no offsets, `sizeof` or stride; the header holds the stream slot size, a fixup names its ref field by ordinal, that is the field's position in the layout, not the component ordinal of ruling 45, which ruling 52 replaced by a serial), so a layout dumped in one build config loads in every other. A whole-slot `memcpy` fast path for one build is W01.6. |

**Proof obligations** (W01.2):

- a unit test per L-rule rejection;
- fuzz targets: `load_layout` for the archetype test actor, and package open plus `validate` plus hydrate for real types, both in `Heliogrim.Test` (it links the real types), built with clang-cl `-fsanitize=fuzzer,address` and seeded with the fixtures;
- the serialisation suites under ASan;
- UBSan where clang-cl 22 links it (the builder checks which checks are available).

**Benchmark**: the archetype test actor gets numeric-only and mixed `fields` plans. Inputs are 1, 16 and 256 MiB of layout load, against `memcpy` of the same bytes into the same slots, with `memmove` for in-place. **Q01.6** gate: numeric-only plans within 10% of `memcpy` at 16 MiB and above.

## 8. Root kinds: record, AoS, SoA

**Decided**: AoS and SoA are allowed as root entries.

| Root | Structured form | Layout form |
|---|---|---|
| record | one struct with `@type` (and `@rev` when > 0) | n/a |
| AoS | a seq of records, types may be mixed | `LayoutHeader { hash, count, slotSize }` + slots (exists) |
| SoA | one struct with `@type`, `@rev`, `@count: u64` and one slice per field, keyed by field name, each with exactly `@count` values (else `malformed-slot`); a missing column means defaults; an unknown column is `unknown-field` | header with a column table; **specified, not built**: no SoA storage exists in the engine to stream into, so it is built with the first SoA container |

A struct root with `@count` is SoA. A seq root is AoS. Any other struct root is a record.

## 9. Tags and the compact encoding

**Decided**: the constant-size tags are a closed set (`0x01`..`0x0B`) that never grows and carries no size.

**Rejected** (owner review): fixing all other lengths to `s64` for good. This design depends only on two things: every tag outside the closed set carries a length, and R2 checks it. W01.3 decides the length encoding:

| Length encoding | For | Against |
|---|---|---|
| fixed `s64` (today) | patch in place after writing the body; trivial skip | 8 bytes per slot; signed, so R2 needs the sign check |
| width-graded `u8/u16/u32` (MessagePack `str8/16/32`) | 1 to 4 bytes; unsigned | width is not known before the body is written (reserve the maximum and move, or write to scratch first) |
| LEB128 varint | 1 to 10 bytes; unsigned | same write-before-size problem; the decode loop needs its own bound |
| fix forms for leaves (fixint, fixstr) | 1 byte for small values and keys | more tags; key interning (exploration 1b) may matter more |
| counts instead of sizes on containers | smaller | skipping walks the container; a hybrid keeps sizes on containers |

## 10. Diagnostics

Aligned with the [diagnostics design](../diagnostics-and-crash/diagnostics-design.md):

- **Boundaries** (`Result<T, diag::Diagnostics>`, taking `ref<diag::DiagnosticSink>` for warnings on success):
  - load level, save level (`LoadLevel.cpp`, `SaveLevel.cpp`);
  - universe init load and save (`UniverseInit.cpp:189-228`);
  - asset load (`AssetInit.cpp`);
  - asset store (`AutoImportAction.cpp`);
  - package open.
- **Inner code** returns small enums only: `ReadError`, `MigrateError`, `LayoutError`, `PackageError`. Each carries a kind, an offset and length, and at most a short message. The boundary converts each one once, with code, location and the record path.
- **Collecting**: `LoadContext` (boundary-owned) holds the first-error latch, the warnings, the record-path stack, the depth counter, the budget, and the read keys per struct offset.
- **Location**:
  - `AssetPath { url, recordPath }` while hydrating, for example `Level / @components[3] (CameraActor) / camera / fov`;
  - `ByteOffset { blob, offset, length }` for byte-level findings.
- **Wording** follows diagnostics design §5. Examples:
  - message `stored size 2147483648 exceeds the 412 bytes left in 'camera'`;
  - context note `while loading level 'Sandbox'`.
- **Linking**: `Engine.Serialization` and `Engine.Storage.Package` link `Engine.Diagnostics`. Both tables are registered in `Engine.DiagnosticCodes.Test`.

**`SER`** (`Engine.Serialization/Diagnostic/Codes.hpp`):

| # | Key | Severity | When |
|---|---|---|---|
| 1 | `malformed-slot` | error | size, tag, key or count violates R2, R3, R5, R8 or R11 |
| 2 | `truncated` | error | data ends inside a slot, or the archive reported a read error |
| 3 | `nesting-too-deep` | error | depth above 64 |
| 4 | `limit-exceeded` | error | the load's allocation budget is used up |
| 5 | `type-mismatch` | error | stored tag cannot convert to the requested type |
| 6 | `invalid-value` | error | bool not 0 or 1, enum or index out of range |
| 7 | `duplicate-key` | error | a key appears twice in one struct |
| 8 | `missing-field` | error | a required key is absent |
| 9 | `duplicate-identity` | error | a guid appears twice or is already live |
| 10 | `unknown-type` | warning | `@type` not registered; the record is skipped (error at the root) |
| 11 | `unknown-field` | warning | a key the type did not read |
| 12 | `revision-newer` | warning | stored `@rev` above the type's revision; the record is skipped (error at the root) |
| 13 | `save-refused` | error | the tree holds objects with unknown data |
| 14 | `migration-failed` | error | a migration step failed |
| 15 | `layout-mismatch` | error | layout header, size or fixups do not match the target |
| 16 | `unresolved-reference` | warning | a layout or structured reference names no live object |
| 17 | `write-failed` | error | the archive reported an error while saving |

**`STO`** (`Engine.Storage.Package/Diagnostic/Codes.hpp`; numbers continue any existing `STO` entries, builder checks):

| Key | Severity | When |
|---|---|---|
| `package-malformed` | error | header, sizes, index or guids fail the open checks |
| `package-checksum` | error | package CRC32 differs |
| `package-newer` | error | package header version above the reader's |

## 11. Fixtures and tests

- **Location**: `Heliogrim.Test/fixtures/serialization/<Type>/r<N>.bin`. Today every type is at `r0`. The fixtures sit in `Heliogrim.Test` because the serialised types live in bundles that `Engine.Serialization.Test` must not link.
- **Generation**: `HG_WRITE_FIXTURES=1` writes missing fixtures from deterministic samples. It never overwrites.
- **Per type**: every fixture loads with no error, the current revision saves byte-identical, and the type list fails when a type has no fixture for its current revision.
- **Scope**: 22 concrete types (7 assets, `Level` with and without actors, 4 actors, 10 components), plus the archetype test actor's layout stream and its pinned layout hash.
- **Issue #83 cases** (with "Done when" edited per section 5):
  - a test type at revision 1 loads an `r0` fixture through a bytes step;
  - an extra key loads with `unknown-field` and its save is refused;
  - a flipped package byte fails `package-checksum`;
  - every R-rule, L-rule and package check has a malformed-input test that fails with its code, ASan clean.

## 12. Left to the builder

- Internal shape of `SlotCursor` and `LoadContext`.
- Where the unknown-data bit lives.
- The copy-plan generator's code.
- Fuzz run length (at least 10 minutes per target in the PR evidence).
- Commit order, as long as each commit builds and passes.

## 13. Questions

| ID | Question | Default used here |
|---|---|---|
| Q01.4 | May an older editor save data written by a newer schema? | **Decided** 2026-11-20: refuse (`save-refused`); load for viewing stays allowed |
| Q01.5 | Replace Q01.1's `u16` on every reflected record with "revision only for types with a breaking change, derived from registered migration steps, zero bytes otherwise"? | Yes (4.2) |
| Q01.6 | Layout benchmark gate: numeric-only copy plans within 10% of `memcpy` at 16 MiB and above? | Yes |
| Q01.7 | `Layout<T>` gains a `fields` member-pointer list (needed for a real `memcpy` plan and to replace `Layout<T>::version`). It applies only to the 5 types with a `Layout` specialisation, and they already declare `refs`. Acceptable under the no-per-type-metadata rule? | Yes (7, L2 and L8) |

## 14. Canonical text form (W01.4)

**Status**: Proposal, draft 2026-12-03, waiting for owner acceptance. Work chunk [W01.4](work.md) (issue [#83](https://github.com/Heliogrim/Heliogrim-Engine/issues/83), "Left for later: the canonical text form (W01.4/W01.5)"). W01.5 executes it. Its "Done when": "an asset saved twice is byte-identical and diffs line by line in Git".

The text form is a second encoding of the same records. It changes no byte of the binary format, `@type`, `@rev`, the migrations (section 4) or the layout rules L1 to L8.

### 14.1 Rulings this section builds on

Quoted verbatim. They are binding.

- **Q01.3** (Decided): "Canonical YAML subset through the vendored `ryml`, schema-typed scalars, deterministic emitter rules (see code design). Own grammar only if the emitter cannot be made deterministic."
- **Code design, `TextWriter` / `TextReader`**: "Canonical YAML subset emitted and parsed through the vendored `ryml` (decision Q01.3): block style only, sorted keys, scalars typed by the schema and never guessed, numbers formatted by the engine with `std::to_chars` and passed as plain scalars, binary as base64 or a blob hash, `@` symbols as `@name`, unknown keys kept as opaque subtrees for round trip; byte-identical on re-save. W01.4 first verifies that the `ryml` emitter is deterministic under these rules; if not, fall back to an own grammar."
- **Q01.4** (Decided): "Decided 2026-11-20 (owner review): a record the reader did not fully understand loads, its save is refused (`save-refused`). Owner review also decided: no per-type version statics or metadata; no per-asset checksum (package CRC suffices); AoS and SoA roots allowed; constant-size tag set closed, length encoding left to W01.3; structured path favours robustness, layout path raw speed proven UB-free against `memcpy`."
- **Code design, `OpaqueRecord`**: "Dropped 2026-11-20: unknown data is not preserved, its save is refused (Q01.4, design §5)."
- **Code design, `SchemaVersion`**: "Superseded 2026-11-20: no per-type static; a type's revision is the count of its registered migration steps, `@rev` written only when > 0 (design §4.2)." **`RecordHeader`**: "Dropped by owner review 2026-11-20: no typed-record header, no per-record checksum; identity stays `@type`, revision is `@rev` only when a migration exists (design §4)."
- **Q-015** (owner, 2026-12-04): "a [X] later [ ] older   b [ ] later [ ] older   c [ ] 1 [ ] 2   d [ ] 1 [X] 2 [ ] 3   other: Why b later?". a = later: unknown data is not preserved, the save is refused, `OpaqueRecord` dropped (Q01.4); this supersedes "unknown keys kept as opaque subtrees for round trip" in the `TextWriter` row above. d = 2: "omit empty containers (empty and absent become the same)". b and c are not ruled.
- **Layer rule** (work page, Architecture): "**Layer**: L2 services. Remove `Engine.Serialization` including `Heliogrim` (layer violation on the modules page)." **Placement** (work page, Code design): "Placement (W01.1 rev 3 supersedes the schema part, see design and plan): `Engine.Serialization/Schema/Migration.hpp`, `Engine.Serialization/Load/{LoadContext,Validate}`, `Engine.Serialization/Text/{Writer,Reader}.{hpp,cpp}`, ..."

**Conflicts (owner question Q-015).** a and d are ruled (owner, 2026-12-04, Q-015a, Q-015d). b and c are open: this section designs on the later rulings and keeps each affected part in one place, so the other answer is a local change.

| Q-015 | One side | Other side | Designed on | Where it lives |
|---|---|---|---|---|
| a | `TextWriter` row: "unknown keys kept as opaque subtrees for round trip" | Q01.4 and `OpaqueRecord`: "unknown data is not preserved, its save is refused" | ruled: Q01.4, refuse (14.11; owner, 2026-12-04, Q-015a) | the save boundary's mark check; the writer never sees unknown data |
| b | Q01.1: "text `schema: hg/Actor@3`" | revision 3 (section 4): identity is `@type`, revision is `@rev` only when > 0 | revision 3: `"@type": <u64>`, `"@rev"` only when > 0 (14.6) | `writeIdentity` in the writer |
| c | `TextWriter` row: "`@` symbols as `@name`" | YAML 1.2 does not allow `@` to start a plain scalar | `@` keys double-quoted: `"@type"` (14.6) | `keyStyle(key)` |
| d | `TextWriter` row: "block style only" | `ryml` always writes an empty container as `{}` or `[]` | ruled: empty containers are omitted, empty and absent become the same (14.3; owner, 2026-12-04, Q-015d) | the writer's empty-container branch; the reader's flow check |

### 14.2 Spike: the `ryml` emitter is deterministic

Spike on branch `spike/text-form-ryml` (commits `b0b8eadf6` and `19ea9dad8`, never merged). `ryml` is v0.9.0, vendored through `CachedFetchContent` with `GIT_TAG v0.9.0` (`vendor/ryml/CMakeLists.txt`). Built with clang-cl and MSVC cl 14.52, `/O2 /MD`. Each case was emitted, parsed and emitted again; "stable" means the two emits are byte-identical, "kept" means the parsed tree equals the built tree.

**Verdict: deterministic. No own grammar is needed.** The "mixed" style rules below were stable and kept for all 82 cases, and clang-cl and cl wrote the same bytes.

| Node | Style flag (`ryml` names) |
|---|---|
| map, seq | `set_container_style(id, BLOCK)` |
| key matching `[A-Za-z_][A-Za-z0-9_]*`, except `null Null NULL true True TRUE false False FALSE` (T3) | `KEY_PLAIN` |
| any other key, `@` keys and those nine words included | `KEY_DQUO` |
| integer, float, bool, non-finite token | `VAL_PLAIN`, text from `std::to_chars` or the token table |
| string | `VAL_DQUO` |

Default `EmitOptions{}`; its only options are `json_error_flags` and `max_depth = 64`.

What the spike found, and what follows from it:

| Finding | Consequence |
|---|---|
| With no style flag, `ryml` picks a style from the content: `!x` turns into a tag and is lost; a value with `\r` cannot be parsed back | every scalar gets an explicit style; strings are always `VAL_DQUO` |
| `VAL_PLAIN` on arbitrary strings: 53 unstable, 17 errors. `VAL_SQUO` and `VAL_LITERAL` are unstable for `\r` and trailing spaces | strings are never plain, single-quoted or block scalars |
| `ryml` keeps insertion order | the writer sorts keys before it inserts them (14.4) |
| An empty container is always `{}` or `[]`; `emit.def.hpp` hard-codes it under every style flag | the writer never inserts an empty container, so `ryml` never emits `{}` or `[]` (14.3; owner, 2026-12-04, Q-015d); where nothing can be omitted see TF-3 |
| The emitter writes LF only. The parser accepts CRLF and drops the CR | output is LF; CRLF input is normalised (14.9) |
| MSVC `std::to_chars` writes a negative NaN as `-nan(ind)` | non-finite values use the engine's own tokens (14.5) |
| `@type` with `KEY_PLAIN` round-trips in `ryml`, but YAML 1.2 reserves `@` | Q-015c |
| The parser rejects nothing: anchors, aliases, tags, flow style and document markers end up in the tree. Duplicate keys are kept, both of them. Parse errors go to an error callback that must not return. The callbacks belong to the tree or handler that raises, not only to the global `set_callbacks`: `Tree(Callbacks const&)` at `tree.hpp:208`, `EventHandlerTree(Callbacks const&)` at `event_handler_tree.hpp:66`, `_report_err` at `common.hpp:622`. So per-load callbacks with `user_data` are possible. Quote style survives parsing (`event_handler_tree.hpp:367-442`) | the reader walks the tree and rejects (14.8) |
| Comments are parsed and dropped | 14.8, owner call 10 |
| Not tested: control characters other than `\t \n \r`, invalid UTF-8 | such strings never reach `ryml` as text (14.5) |

**Version pin.** This holds for `ryml` v0.9.0. W01.5 adds a golden-bytes test that fails if a vendored upgrade changes any emitted byte (14.13).

**What the spike did not cover.** It is evidence for the emitter rules, not for the vendored build:

- Debug builds. The spike built `/O2 /MD /DNDEBUG` from its own flags (`build.ps1`). The W01.5 golden tests run in Debug.
- The vendored target's options. `vendor/ryml/CMakeLists.txt` sets `RYML_WITH_TAB_TOKENS OFF` and `RYML_DEFAULT_CALLBACKS ON`; the spike used `ryml`'s defaults, not that target.
- The per-tree callback claim. It comes from reading the headers (`tree.hpp:208`, `event_handler_tree.hpp:66`, `common.hpp:622`). No probe ran it.
- T3's combined rule for reserved-word keys (`null`, `True`, `FALSE` and so on, written `KEY_DQUO`) and an integer `@type` value of 19 digits. Each was probed alone or not at all.
- Strings with `x85`, U+2028 or U+2029. They are inside the text-safe set (14.5) and were not probed. If the probe shows an unstable round trip, the text-safe set drops them, and such strings go to `"@base64"`.
- Both toolchains share the MSVC STL, so the agreement of clang-cl and cl on `std::to_chars` output is one library, not two.

The W01.5 plan therefore starts with a step that re-runs the probe set against the vendored target in Debug (plan Task 0, step 4).

### 14.3 Syntax: the subset

The writer emits exactly this. The reader accepts this, plus the lenient cases in 14.8.

| # | Rule |
|---|---|
| T1 | One document. The root is a map (record or SoA root) or a seq (AoS root), as in section 8. No `---`, no `...`, no `%` directives. |
| T2 | Maps and seqs are block style, indented as `ryml` v0.9.0 writes them (2 spaces per level). No flow style. An empty map or seq is not written: its key is omitted, so empty and absent are the same (owner, 2026-12-04, Q-015d). Where no key can be omitted is TF-3. |
| T3 | A key is plain if it matches `[A-Za-z_][A-Za-z0-9_]*` and is not one of `null Null NULL true True TRUE false False FALSE`. Every other key is double-quoted (Q-015c covers `@` keys). The key style depends on the key text only. |
| T4 | Keys in a map are unique and sorted (14.4). |
| T5 | A scalar value is either plain or double-quoted. Plain means number, `true`, `false` or a non-finite token (14.5). Double-quoted means string. |
| T6 | Binary data is a map with exactly one key: `"@base64"` with a double-quoted value, or `"@blob"` (reserved for W41.1, 14.7). |
| T7 | No anchors, aliases, tags, comments, single-quoted scalars or block scalars (`\|`, `>`). |
| T8 | UTF-8 without BOM. Lines end in LF. The file ends in exactly one LF. |

Each scalar sits on its own line, and strings never span lines (`\n` is escaped). So an edit to one value changes one line. A container that becomes non-empty adds its key line and the lines below it; one that becomes empty removes them (Q-015d).

Example (illustrative values; an empty `tags` seq has no line, Q-015d):

```yaml
"@guid":
  "@base64": "Ej5FZ+ibEtOkVkJmFBdAAA=="
"@type": 1530712402591683163
camera:
  far: 10000
  fov: 90
  near: 0.1
name: "Main camera"
```

### 14.4 Key order

**Proposal.** The writer sorts the keys of every map byte-wise on their UTF-8 bytes, before it inserts them into the `ryml` tree, because `ryml` keeps insertion order. The comparison is `std::ranges::lexicographical_compare` over the key bytes as `unsigned char`, which is what `std::string_view::compare` does. A key that is a prefix of another sorts first. So `@` keys come first (`@` is `0x40`, before `A` at `0x41`), then upper case, `_`, lower case.

- **Struct keys** (`eStruct`): sorted.
- **Map entries** (`eMap`): written as a YAML map. The key is the entry key's text (14.5), and entries are sorted by that text with the same comparison. Only scalar map keys are written. A map with non-scalar keys fails with `text-unrepresentable` (only `Engine.Serialization.Test` uses maps today, with string keys).
- **Seqs and slices** keep their element order. An AoS root and a seq of records stay in the order the writer was given.
- Two keys with the same text in one map fail the write with `text-unrepresentable`. The binary R8 makes this a bug, not input.

### 14.5 Scalars, typed by the schema

There is no per-type metadata (Q01.4). The schema is therefore the type the code asks for: the writer takes it from the binary slot tag, and the reader from the typed read in `hydrate` or a migration step. Text never decides a type by itself.

**Writer, per slot tag:**

| Slot tag | Text | Example |
|---|---|---|
| `eBool` | plain `true` or `false` | `true` |
| `eU8` .. `eU64`, `eS8` .. `eS64` | plain, `std::to_chars` base 10 | `-12`, `18446744073709551615` |
| `eFloat` | plain, `std::to_chars(float)` shortest round trip; non-finite as a token | `0.1`, `3.4028235e+38`, `-0` |
| `eDouble` | plain, `std::to_chars(double)` shortest round trip; non-finite as a token | `1e+300`, `5e-324` |
| `eString`, text-safe | double-quoted | `"Main camera"` |
| `eString`, not text-safe | `"@base64"` map (14.7) | a guid's 16 raw bytes |
| `eSlice` of 1 or more `eU8` elements | `"@base64"` map | |
| `eSlice`, `eSeq` | block seq | |
| `eStruct` | block map, sorted | |
| `eMap` | block map keyed by entry key text, sorted | |
| enum | stored as its integer today (R7), so written as the integer | `2` |

- **Text-safe** means: valid UTF-8, and every code point is in YAML 1.2's printable set (`x09`, `x0A`, `x0D`, `x20`-`x7E`, `x85`, `xA0`-`xD7FF`, `xE000`-`xFFFD`, `x10000`-`x10FFFF`). This keeps NUL, other control characters and invalid UTF-8 away from `ryml`, which the spike did not test. Whether a string is text-safe depends on its own bytes only.
- **Keys** must be text-safe. Otherwise the write fails with `text-unrepresentable`.
- **Empty containers** (`eSlice`, `eSeq`, `eStruct`, `eMap` with no elements or entries, a `u8` slice of 0 elements included) are not written; their key is omitted (owner, 2026-12-04, Q-015d). Reading the absent key is TF-1 and TF-2; an empty container with no key to omit is TF-3.
- **Enum names** need `EnumMeta` (W09.2). Until then an enum is its integer. Left for later.

**Non-finite tokens** (**Proposal**, builder's call 6): `.nan`, `.inf`, `-.inf`. These are the YAML 1.2 core schema spellings, so other YAML tools read them as floats. They cannot be confused with `std::to_chars` output, and they avoid MSVC's `-nan(ind)`. The writer maps every non-finite value to one of them and never passes a non-finite value to `std::to_chars`. The reader accepts only these three tokens for non-finite values. `nan`, `inf`, `infinity` and `-nan` are rejected with `type-mismatch`, even though `std::from_chars` would accept them.

**Negative zero** is written as `-0` (what `std::to_chars` writes) and reads back as negative zero.

**NaN**: every NaN is written as `.nan` and reads back as `std::numeric_limits<T>::quiet_NaN()`. Its sign and payload are lost. The binary form keeps them, because it stores the raw 4 or 8 bytes. Owner call 7.

**Float width.** `eFloat` is formatted as `float`, so `0.1f` is written `0.1`, not `0.10000000149011612`. A field widened from `float` to `double` (accepted by R6) reads the decimal text as `double`. Its value is then the nearest `double` to the decimal, not the widened `float`. The two can differ in the low bits. A binary load of the same asset gives the exactly widened `float`, so the two encodings of one asset load to different values after this type change (owner call 11).

**Reader, per requested type** (text-origin rules, 14.10):

| Requested | Accepted text | Fails with |
|---|---|---|
| `bool` | plain `true` or `false` | other plain text: `invalid-value`; double-quoted: `type-mismatch` |
| integer of width W | plain text that `std::from_chars` base 10 consumes completely | not fully consumed (`1.5`, `0x10`, `+1`) or double-quoted: `type-mismatch`; out of range for W or negative for unsigned: `invalid-value` |
| `float`, `double` | plain text that `std::from_chars` (general format) consumes completely and that is finite, or one of the three tokens | other text: `type-mismatch` |
| string | double-quoted, or a `"@base64"` map | plain: `type-mismatch` |
| slice of `u8` | `"@base64"` map, or a seq | |
| enum | integer, then `readEnum` (R7) | `invalid-value` |
| any scalar type | a plain empty value (`k:`, which `ryml` marks `VALNIL`) or `null` is not a value of the requested type | `type-mismatch` |

**Round-trip proof obligations** (W01.5 tests, 14.13):

- **P1** value -> text -> value is bit-identical for every finite value, both zeros and both infinities, in `f32` and `f64`. This rests on the standard: `std::to_chars` shortest form round-trips through `std::from_chars` of the same type. NaN reads back as the canonical quiet NaN.
- **P2** canonical text -> value -> text is byte-identical. It follows from P1, because `std::to_chars` is a function of the value.
- Non-canonical input, such as `1.50` or `1E5`, loads and is written back canonical (`1.5`, `100000`).

### 14.6 Symbols: `@type`, `@rev` and other `@` keys

- `@type` stays the `u64` it is in binary: `nameId`, the `"Name"_typeId` of the reflection design (§5.1, "`nameId` = `@type`"). In text it is a plain integer: `"@type": 1530712402591683163`. The code writes it through `insertSlot<u64>(Symbols::Type)`, so the generic writer needs no special case.
- `@rev` is written only when the type's revision is above 0 (section 4.2). In text: `"@rev": 1`.
- `@guid`, `@parent`, `@components`, `@count` are written like any other key of their slot type. `@guid` is a 16-byte string that is not text-safe, so it becomes a `"@base64"` map.
- **Key form** (**Proposal**, Q-015c, owner call 3): every key that starts with `@` is double-quoted, `"@type"`, because YAML 1.2 reserves `@` at the start of a plain scalar. `ryml` writes and reads it the same way (spike). The choice lives in `keyStyle(key)` only.
- **Identity form** (Q-015b, owner call 2): `writeIdentity` is the single place that writes `@type` and `@rev`. A name-based form such as Q01.1's `schema: hg/Actor@3` would need a name lookup from `nameId`, which is in the reflection design and not accepted yet.

### 14.7 Binary data

- **Inline** (**Proposal**): a one-key map, `"@base64": "<text>"`. Alphabet and padding per RFC 4648 section 4, on one line with no wrapping, so a change shows as one changed line.
- **Blob hash**: `"@blob": "<hash>"` is the seam to W41.1 (content-addressed packages). W41.1 defines the hash text and the store. Until W41.2 lands, the reader rejects `"@blob"` with `text-outside-subset`, and the writer writes every blob inline.
- **Threshold** (owner call 8): data above `binaryInlineMax = 4 KiB` (decoded size) goes to the blob store once W41.2 exists. At 4 KiB a line is about 5.5 KB of base64. Larger payloads belong in the blob store, not in a diffed text file.
- `"@base64"` and `"@blob"` are reserved keys. No type may use them as field names.

### 14.8 Reader: subset checks

**Proposal.** The reader parses with `ryml` and then walks the tree once, iteratively or with a depth check before each descent. It rejects by the tree predicates the spike lists. Each rejection is a `Diagnostic` with a `SourceSpan` (diagnostics design §4.3), taken from `ryml`'s locations (`ParserOptions::locations(true)`). `ReadError` carries only an offset and a length today, so W01.5 adds `line` and `column` to `ReadError`. That is a change to an existing type (plan Task 1).

| Input | Check (spike API names) | Code |
|---|---|---|
| BOM, invalid UTF-8, a NUL byte | byte scan before parsing | `text-encoding` |
| `ryml` parse error | the per-load error callback (14.9); it must not return, so how it leaves is owner call 15 | `text-syntax` |
| document marker `---` | root `is_stream` | `text-outside-subset` |
| anchor | `has_anchor` (key and value) | `text-outside-subset` |
| alias | `is_key_ref`, `is_val_ref` | `text-outside-subset` |
| tag | `has_key_tag`, `has_val_tag` | `text-outside-subset` |
| flow container, empty ones (`{}`, `[]`) included (T2; owner, 2026-12-04, Q-015d) | `is_flow` | `text-outside-subset` |
| single-quoted or block scalar | `VAL_SQUO`, `VAL_LITERAL`, `VAL_FOLDED` in the `VAL_STYLE` mask | `text-outside-subset` |
| scalar root | root is neither map nor seq | `text-outside-subset` |
| `"@blob"` before W41.2 | key text | `text-outside-subset` |
| `"@base64"` map with other keys, or bad base64 | map shape, RFC 4648 decode | `text-outside-subset` |
| a key twice in one map | the reader's own check (`ryml` keeps both) | `duplicate-key` (SER 7) |
| depth, size, node or key limits | 14.9 | `nesting-too-deep` (SER 3), `limit-exceeded` (SER 4) |

**Accepted, and made canonical by the next save** (owner call 10):

- keys in any order, plain or double-quoted;
- number spellings that `std::from_chars` reads in full (`1.50`, `1E5`, `007`);
- CRLF line ends (the parser drops the CR), and tab indentation, which `ryml` accepts;
- a trailing `...`, which `ryml` drops;
- comments. `ryml` drops them, so the next save removes them. User-visible consequence: a comment written by hand in a `.hg.yaml` file is lost silently on the next save, with no warning. This follows from call 10.

### 14.9 Limits and untrusted input

**Proposal.** Text files come from version control and are untrusted, like packages. The bounds are named constants in `Text/Reader.hpp` (owner call 9):

| Constant | Default | Checked |
|---|---|---|
| `textMaxBytes` | 64 MiB | file size, before parsing |
| `textMaxDepth` | 64 | nesting during the walk; equal to R4, so text can nest exactly as deep as binary; a `"@base64"` map does not count as a level |
| `textMaxNodes` | 4 Mi (4 194 304) | node count during the walk; bounds the scratch record, not parse memory |
| `textMaxMapKeys` | 65 536 | keys per map during the walk; bounds the scratch record, not parse memory |

- **Parse memory.** `ryml` builds the whole tree before the walk sees it, so `textMaxNodes` and `textMaxMapKeys` are checked after `ryml` has allocated every node. They do not bound parse memory. Two things do: `textMaxBytes` (input size), and the allocation budget below. "Archive size" in R5 means, for text, the text file size in bytes (the input span), because the scratch size is not known before the parse. So `ryml`'s allocations go through per-tree callbacks charged against the load budget (R5, with the text file size: `max(4 × file size, 64 MiB)`). An exhausted budget is `limit-exceeded`. Global callbacks would race between parallel loads. They are not needed: the tree and the event handler take their own `Callbacks` (`tree.hpp:208`, `event_handler_tree.hpp:66`), and `_report_err` (`common.hpp:622`) reports through them, so each load passes its own `user_data` (budget, error slot).
- **The writer** sets `EmitOptions::max_depth` explicitly, to `textMaxDepth + 1` (a `"@base64"` map adds a level). Deeper data fails with `nesting-too-deep`. An emit error such as `max_depth` goes through the same error callback as a parse error, so the callback exit (owner call 15) applies to the writer file too.
- **Error callback exit.** `ryml` requires that the error callback does not return. Q63.2 reads "Exceptions banned in `Engine.*`; allowed in `Editor.*` tooling and in tests." Throwing out of the callback inside `Engine.Serialization` would conflict with it, so this is owner call 15 and nothing here relies on a throw until the owner rules. The one `void*` cast the callbacks need is owner call 16.
- **No recursion without a limit.** The walk, the text-to-bytes conversion and the writer's transcode are iterative, or check the depth before each descent.
- **Fuzz seam**: `Reader` takes `std::span<const _::byte>` plus a `LoadContext` and returns a result. That is the fuzz entry point for W61.3.

**Proposed codes** (`SER`, numbered after 17; added to `diagnostic-codes.json` by the W01.5 plan, not by this design):

| Key | Severity | When |
|---|---|---|
| `text-syntax` | error | `ryml` cannot parse the input |
| `text-encoding` | error | BOM, invalid UTF-8 or NUL byte |
| `text-outside-subset` | error | a construct outside 14.3: anchor, alias, tag, flow style (`{}` and `[]` included), document marker, quote style, scalar root, malformed or reserved `@` map |
| `text-unrepresentable` | error (write) | a key that is not text-safe, a map with non-scalar keys, two equal key texts, a scratch-only tag reaching the writer |

The other failures reuse codes 3 to 7.

### 14.10 Load path and migrations

**Proposal** (owner call 11). A text record takes the same path as a binary one: text -> record bytes -> migrate -> hydrate. There is no second migration mechanism.

```hg-diagram
flowchart LR
    F["text file bytes"] --> C["Reader: encoding and size checks"]
    C --> P["ryml parse<br/>budgeted allocations"]
    P --> W["subset walk<br/>limits, rejections, duplicate keys"]
    W --> B["scratch record bytes<br/>text scalars kept as tokens"]
    B --> V["validate (3.2)"]
    V --> M["migrateToCurrent (4.2)<br/>same table"]
    M --> H["hydrate<br/>typed reads parse tokens"]
    H --> S["stage, commit (3.4)"]
```

**Text to record bytes.** The text holds no widths, and there is no per-type metadata to supply them. So the conversion does not guess:

- map -> `eStruct` with `eString` keys, in file order;
- seq -> `eSeq`;
- an omitted empty container (Q-015d) -> no entry, read as a missing key under R10 (TF-1, TF-2);
- double-quoted scalar -> `eString` with its UTF-8 bytes;
- `"@base64"` map -> `eString` with the decoded bytes;
- plain scalar -> a **scratch-only text-scalar slot**: a sized tag outside the closed set that holds the token's bytes. **Proposal, amends a settled binary rule:** R3 gains a reject entry for this tag in stored data, as it has for `eRecord`, so it never reaches a package; `validate` (3.2) exempts text-origin scratch (owner call 14). Section 3 is not amended until the owner rules. The builder picks the value.

**Text-origin reads.** The scratch root carries a text-origin flag. Only for such roots, the typed reads accept:

| Requested | Text-origin stored slot | Rule |
|---|---|---|
| `bool`, integer, `float`, `double` | text scalar | parsed per 14.5; narrower widths are range-checked, not refused as R6 does for binary; the wider cases are listed below and in owner call 11 |
| string | `eString` | as binary |
| slice | `eSeq` (same body: count, then slots) | element reads as above |
| slice of `u8` | `eString` (from `"@base64"`) | bytes copied |
| map | `eStruct` | key text parsed as the map's key type, per 14.5 |
| struct, seq | as binary | |

Binary reads do not change. R6 still accepts only lossless widening for binary data.

**Where text reads differ from R6** (owner call 11, "narrowing divergence from R6"):

- `float` reading text that was written as `double`: it rounds to the nearest `float`.
- `float` reading an integer token: it converts, and rounds above 2^24.
- The container substitutions in the table above are R6 exemptions for text-origin reads too: a slice from `eSeq`, a `u8` slice from `eString`, and a map from `eStruct`. Binary reads refuse each of them.

Neither float case can be refused in a type-free text. The text carries no type, and `std::to_chars` writes an integral float as an integer token (`far: 10000` and `fov: 90` in 14.3). So refusing "float from an integer token" would fail P1 on canonical output. "Float from text written as `double`" cannot be told apart from a `float` token without a strict canonical check (`to_chars(float(x)) == token`), which contradicts the number-spelling leniency of call 10.

**Text and binary can load differently after a type change.** After `float` -> `double`, a text load gives the nearest `double` to the decimal and a binary load gives the exactly widened `float`. After `int` -> `float`, a text asset loads and its binary twin fails R6. So the text form is a second encoding of the same records only for unchanged types, and the text <-> binary test (14.13) covers unchanged types only. This is an owner point under call 11.

**Migrations.** `migrateToCurrent` runs unchanged on the scratch bytes. `slot.revision()` reads `@rev` through the typed read, so it parses the token. A bytes step reads `old_` through typed reads and writes `new_` as typed binary slots. `forwardEntries` copies untouched entries byte for byte, text scalars included. A native step's `hydrate` branches on `slot.revision()` as before. An empty container that text omitted reaches a step as an absent entry, where binary has a count-0 slot (TF-4). Loading migrates in memory only. The file on disk changes at the next save, which writes the current revision.

**Unknown data.** `unknown-field`, `unknown-type` and `revision-newer` work on the scratch bytes exactly as in section 5, so a text record with unknown data loads, is marked, and its save is refused (Q01.4; owner, 2026-12-04, Q-015a). Unknown keys are not kept.

**Locations.** Errors found before hydrate carry a `SourceSpan`. Errors found during hydrate carry the `AssetPath` record path (section 10). Mapping these back to a line is the builder's call.

### 14.11 Save path

```hg-diagram
flowchart LR
    O["objects"] --> R{"marked?<br/>(section 5)"}
    R -->|yes| X["save-refused<br/>nothing written, assets stay dirty"]
    R -->|no| S["serialize to a memory archive<br/>(existing code)"]
    S --> T["Writer: transcode by slot tag<br/>sort keys, set styles"]
    T --> E["ryml emit to a buffer"]
    E --> A["crash-safe replace<br/>(storage design 3.4)"]
```

- **Linking**: `Engine.Serialization` links the already vendored `ryml` target privately. No new vendored dependency, but `ryml` becomes a link dependency of a runtime bundle. Today the only CMake user is the test target `src/Engine.Graphics.Gpu.Test/CMakeLists.txt` (line 28, `External-ryml`).
- **The writer** is a pure function of the record bytes. It reads the slot tags, so it has the types without a schema. It builds the whole text in memory before anything touches the disk. The same record bytes always give the same text. It does not insert an empty container (Q-015d); whether a slot is empty is read from its count, so this stays a function of the record bytes. A second save of an unchanged object gives the same record bytes, as section 11 already requires for binary, so it gives the same text. A save after a text load gives the same text only if an omitted key loads back as the empty value it stood for (TF-1). A type that writes a seq from an unordered container is already non-deterministic in binary; the re-save test in 14.13 finds it.
- **Text or binary** (**Proposal**, owner calls 12 and 13): the save boundary chooses by the target url. A url with the text extension gets the text writer; a package url gets the binary path. This choice lives in the editor's save boundary, not in `Engine.Serialization`. W01.5 wires it into `SaveLevel.cpp` first. `AutoImportAction.cpp` writes only `.imp` packages and has no per-asset file url, so asset text waits for owner call 13. The `Writer` only returns bytes, so `Engine.Serialization` takes on no storage or `Heliogrim` dependency.
- **Atomic replace**: the bytes go to disk through the merged crash-safe replace of the [storage design](../storage-streaming/storage-design.md) section 3.4 (W03.9, PR #268). A text file is a file blob, so it uses steps 3 and 5 to 8 (temp sibling, flush, rename by handle, flush) through `beginReplace` and `finishReplace`. It does not use the package plan in steps 1, 2 and 4. A failed commit keeps the assets dirty, as W03.11 specifies. This section does not change that design.
- **`save-refused`**: checked before serializing, as section 5 specifies. No bytes are produced, no temp file is created, the file on disk is untouched, and the diagnostic names each marked object and its reason.

### 14.12 Which data is text

**Proposal** (owner calls 12 and 13):

| Data | Form |
|---|---|
| Structured roots that the editor saves into the source project (record, AoS and SoA roots). W01.5 starts with level data, which has a file url. Imported assets wait for owner call 13 | text |
| Packages (`.imp`) and cooked output | binary |
| Layout streams (section 7) | binary always; derived data (L7) |
| Bulk payloads (pixels, vertex data) | binary; with W41.1 they become blobs, and text refers to them by `"@blob"` |

- **Extension**: `.hg.yaml` (owner call 12), so editors and Git tools recognise YAML. One root per file.
- **Load side**: the load boundary that opens the url chooses text or binary by the same extension check, mirroring the save side (14.11). The choice lives in the editor's load boundary (`LoadLevel.cpp`), not in `Engine.Serialization`; the `Reader` only takes bytes. `Engine.Level` gains `loadLevelText`, which takes bytes and never looks at an extension, because the level load body lives there. So the plan and this section agree: the extension check is the editor's, the bytes-to-level step is `Engine.Level`'s.
- **Telling them apart**: by extension. As a cross-check, the text reader refuses a file that starts with the package magic bytes (`text-encoding`), and the package open already checks its magic (section 6).
- **Encoding**: UTF-8 without BOM, LF line ends.
- **`.gitattributes`** (a note for the project template, not part of W01.5's code): `*.hg.yaml text eol=lf`. Even if a checkout turns LF into CRLF, the reader still loads the file: the writer never puts a raw line break inside a quoted scalar, so every line break is structural.

### 14.13 Tests for W01.5

Fixtures sit where section 11 puts them: `Heliogrim.Test/fixtures/serialization/<Type>/r<N>.bin`. There are 22 concrete types, plus `Level` with actors and the `TestTankLayout` stream. `TestTankLayout` is a layout stream and stays binary, so it is excluded from every text test below. `Heliogrim.Test` is the target that links the real types. Today all are `r0`.

| Test | Where | Property |
|---|---|---|
| Golden emitter bytes | `Engine.Serialization.Test` | The spike's style matrix (keys, every scalar kind, empty containers written as no line (Q-015d), nesting, `@` keys, non-finite tokens, multi-line and non-ASCII strings) is emitted and compared byte for byte with checked-in output. It fails if a `ryml` upgrade changes any byte. |
| Float round trip | `Engine.Serialization.Test` | P1 and P2 on edge values (both zeros, denormals, min and max, `0.1`, the three tokens) and on random `f64`. All `2^32` `f32` values in an optimised-build run, not in the Debug suite. |
| Empty containers | `Engine.Serialization.Test` | A record with an empty seq, map, struct and `u8` slice writes no line for any of them (Q-015d). The cases of TF-3 wait for that call. |
| Reader rejections | `Engine.Serialization.Test` | One malformed input per row of 14.8 (`{}` and `[]` included) and per limit in 14.9, each failing with its code. ASan clean where the toolchain links it. |
| Text-origin reads | `Engine.Serialization.Test` | Every row of the 14.5 reader table and the 14.10 table, including range failures. |
| Byte-identical re-save | `Heliogrim.Test` | For every fixture type: binary fixture -> load -> save as text -> load -> save as text. Both texts are equal. For a type with an empty container this holds only under TF-1's answer. |
| Text <-> binary | `Heliogrim.Test` | For every fixture type: binary -> load -> text -> load -> binary equals the fixture bytes. The fixtures hold no NaN with a payload, because text drops it (owner call 7); the test states that. It covers unchanged types only: after a type change the two loads can differ (14.10, owner call 11). For a fixture with an empty container it holds only under TF-1's answer (Q-015d). |
| Golden text | `Heliogrim.Test` | `r<N>.hg.yaml` beside each `r<N>.bin`, written by `HG_WRITE_FIXTURES=1` (never overwritten), compared byte for byte. |
| Git line diff | `Heliogrim.Test` | Change one scalar field of a fixture object and save. The text differs in exactly one line. |
| Migration from text | `Engine.Serialization.Test` | The types of `MigrationTest` (revision 1 there) load an `r0` text record through their bytes step. No revision-1 type exists in `Heliogrim.Test`. |
| Unknown data | `Heliogrim.Test` | An extra key in text loads with `unknown-field`, and its save is refused (Q-015a). |
| Fuzz seam | named only | `Reader` entry over bytes (14.9); targets come with W61.3. |

**Measured numbers**: none. The spike compared bytes, not time. Any later timing is taken on an optimised build only, never Debug, and states the build type and machine.

### 14.14 Choice points

Each owner choice sits in one place, so the other answer is a local change.

| Choice | Single place |
|---|---|
| `@` key quoting (Q-015c) | `keyStyle(key)` in the writer; the reader accepts both styles anyway |
| empty containers (ruled: omitted; owner, 2026-12-04, Q-015d) | the writer's empty-container branch; the reader's flow check, which rejects `{}` and `[]` |
| identity form (Q-015b) | `writeIdentity` in the writer, and its reader counterpart |
| key order | the writer's comparison function |
| non-finite tokens | one token table, shared by the writer and the reader |
| binary threshold | `binaryInlineMax` |
| reader limits | the four constants in 14.9 |
| extension and text-or-binary choice | the editor save boundary's url check |

### 14.15 Owner calls

1. **Unknown data in text (Q-015a). Ruled** (owner, 2026-12-04, Q-015a): later ruling. Unknown data is not preserved; the record loads, is marked, and its save is refused (Q01.4); `OpaqueRecord` dropped. The `TextWriter` row on the work page is edited to match.
2. **Identity keys (Q-015b).** Settled by rev 3 / Q01.5 (`@type` unchanged); owner closes the Q-015b wording. Default: `"@type": <u64 nameId>`, plus `"@rev"` only when > 0 (revision 3). Alternative: Q01.1's `schema: hg/Actor@3`, which needs a name lookup.
3. **`@` key quoting (Q-015c).** Default: double-quoted `"@type"`, valid YAML 1.2. Alternative: plain `@type:`, which only `ryml` reads.
4. **Empty containers (Q-015d). Ruled** (owner, 2026-12-04, Q-015d): option 2, "omit empty containers (empty and absent become the same)". No flow style is written or read (T2, 14.8). Its open consequences are TF-1 to TF-4 below.
5. **Key order.** Builder's call: "sorted keys" in the ruling excludes declaration order, so byte-wise is the remaining stable choice. Default: byte-wise on the UTF-8 key bytes, sorted by the writer; sequences keep their order. Alternatives: declaration order, which needs a schema the engine does not keep; locale collation, which is not stable.
6. **Non-finite tokens.** Builder's call. Default: `.nan .inf -.inf` (YAML core schema), and the reader accepts only these. Alternative: `nan inf -inf`.
7. **NaN payload (owner call; data loss).** Default: text drops NaN sign and payload, while binary keeps them. Alternative: encode the payload with a non-standard token.
8. **Binary threshold.** Builder's call: blobs stay inline until W41.2. Default: inline base64 up to 4 KiB decoded, the blob hash above that once W41.2 exists, and always inline until then. Alternatives: 64 KiB, or always inline.
9. **Reader limits.** Builder's call: `textMaxDepth` equals R4. Default: `textMaxBytes = 64 MiB`, `textMaxDepth = 64`, `textMaxNodes = 4 Mi`, `textMaxMapKeys = 65 536`, plus `ryml` allocations charged to the R5 budget. Alternative: other values.
10. **Reader leniency.** Default: reject anchors, aliases, tags, flow style (`{}` and `[]` included, Q-015d), document markers, duplicate keys, single-quoted and block scalars; accept unsorted keys, other number spellings, CRLF, tabs and comments, and drop the comments on the next save. A hand-written comment is lost silently at that save. Alternatives: a strict reader that accepts only canonical bytes; or a looser one that accepts every quote style.
11. **Text to record bytes.** Default: plain scalars become a scratch-only text-scalar slot, and text-origin roots get the read rules of 14.10, which differ from binary R6 in these ways: narrowing is range-checked; `float` reads text written as `double` (it rounds) and an integer token (it converts); a slice reads from `eSeq`, a `u8` slice from `eString`, a map from `eStruct`. Open as "narrowing divergence from R6". Both float cases are inherent to a type-free text, so removing them is not a local change. The real alternative is strict canonical float tokens (`to_chars(float(x)) == token`), which also removes the number-spelling leniency of call 10 for floats. Second owner point: after a type change (`float` -> `double`, `int` -> `float`) a text load and a binary load of the same asset differ (14.10). Other alternative: a text-backed slot implementation that `hydrate` reads directly. Bytes migration steps could not run on it without a second mechanism.
12. **Extension.** Default: `.hg.yaml`. Alternative: an own extension such as `.hgt`.
13. **Which data is text.** Default: every structured root the editor saves into the source project; packages, cooked output and layout streams stay binary. W01.5 starts with level data. Imported assets are written by `AutoImportAction.cpp` into `.imp` packages and have no file url, so asset text waits for this call. Alternative: a per-asset or per-project setting.
14. **Scratch tag in R3 (open; amends a settled binary rule).** Default: R3 gains a reject entry for the scratch-only text-scalar tag, and `validate` exempts text-origin scratch. Alternative: keep R3 unchanged and give the text path its own validate.
15. **Error callback exit (open; conflicts with Q63.2).** `ryml` requires that the callback does not return, in the parser and in the emitter: emit errors such as `max_depth` use the same callback (14.9). Any exemption therefore names `Text/Reader.cpp`, `Text/Writer.cpp` and `Text/RymlBoundary.cpp`. Q63.2 as recorded: "Exceptions banned in `Engine.*`; allowed in `Editor.*` tooling and in tests." Options:
    - abort, which is unacceptable for untrusted input;
    - `longjmp`. MSVC and clang-cl unwind destructors on `longjmp`, so the cost is not skipped destructors there. The cost is that the standard makes it undefined behaviour across frames with non-trivial destructors, and it is not portable;
    - a pre-validation pass so the callback never fires on bad input. It needs a second check that must agree with `ryml`;
    - an exception confined to the boundary files with a documented exemption from Q63.2;
    - the text code lives in an `Editor.*` bundle instead, since text is source-project data only (14.12). Cost: it departs from the work page placement `Engine.Serialization/Text/{Writer,Reader}.{hpp,cpp}` (14.1). The words of Q63.2 allow exceptions in `Editor.*` tooling; whether a text reader and writer count as tooling is the owner's reading.

    Cost of every exception option: the exception unwinds through `ryml` frames, so `ryml` must be built with exception handling. Check: no CMake file in the tree sets `/EH...` or `-fno-exceptions` (`cmake/CompileOptions.cmake` has neither, and `vendor/ryml/CMakeLists.txt` sets only `RYML_*` options). So the `ryml` target gets the toolchain defaults, which CMake builds with `/EHsc` for MSVC-like compilers. That is not checked in a build log. The Debug probe step (plan Task 0) checks it.

    Default: the confined exception, thrown by the callback and caught in the same `Reader` or `Writer` function that called `ryml`, never crossing their API, with the tree and budget dropped. It needs the owner's exemption.
16. **One `void*` cast (owner call; standing rule "no void* in logic code").** `ryml` passes `user_data` to its callbacks as `void *` (`common.hpp:360`, the `pfn_error` signature; `common.hpp:377`, `Callbacks::m_user_data`). Per-load callbacks need one `void*` -> typed pointer cast in each callback, and one typed -> `void*` assignment where the `Callbacks` are built. Default: both stay in `Text/RymlBoundary.cpp`, forced by the vendor signature, and no `.hpp` and no logic code holds a `void*`. Alternative: a thread-local pointer to the current load, which has no cast but adds hidden state.

**Open consequences of Q-015d** (provisional IDs TF-1 to TF-4; nothing in this section is built on their defaults):

- **TF-1. An omitted container on a text load.** R10: a missing key leaves the field's default. A field whose default is non-empty, saved empty, therefore loads as its default from text, while binary loads it empty. For such a type the re-save and text <-> binary tests (14.13) fail. Options: 1 for text-origin roots, a typed read of an absent key whose requested type is a slice, seq or map gives an empty container, not the default; cost: a container field added in a later revision without a migration step reads empty from text and its default from binary. 2 keep R10; types whose container fields default to non-empty are listed, and their empty value does not survive text. Default: 1. A struct needs neither: an absent struct and an empty one both leave every field at its default.
- **TF-2. A required key whose value is an empty container.** R10: keys a type declares required are checked by the scheme (`missing-field`). An omitted empty container fails that check. R10 names `@type`, guid and `@count`, none a container; whether a scheme requires a container key (for example `@components` of a level without actors) is not checked. Options: 1 for text-origin roots, the required check treats an absent container key as present and empty (the rule of TF-1 option 1); 2 a container key is never required, and a scheme that needs one declares it optional. Default: 1.
- **TF-3. An empty container with no key to omit.** Omitting removes a key from a map. Three cases have none: a seq element that is an empty container (a seq of seqs, a seq of structs with no fields, an SoA column of container values); an `eMap` entry whose value is empty, where omitting removes the entry and the map loses a key; an empty root (an AoS root with no records), whose document would be empty, which the reader rejects. Options: 1 the write fails with `text-unrepresentable`, nothing is written and the save fails; 2 a plain empty value (`k:` or `-`, `ryml` `VALNIL`) stands for an empty container where the requested type is a container; the reader table in 14.5 rejects it only for scalar types; 3 a reserved one-key map such as `"@empty": true`. Default: 1. Whether any of the 23 fixture cases hits it is not checked.
- **TF-4. Migration steps and empty containers.** A bytes step on text-origin scratch sees an omitted empty container as an absent entry; on binary it sees a count-0 slot. A step that treats absent and empty differently migrates the two encodings of one asset differently. Options: 1 a rule for step authors (section 4): an absent container entry and an empty one are treated alike; 2 accept the difference and list it beside owner call 11. Default: 1.

The SoA `@count` needs no call: `@count` is a `u64`, not a container, so it is always written. With `@count: 0` every column is empty and omitted, and section 8 already reads a missing column as defaults, which for zero rows is nothing.

### 14.16 Left to the builder

- The exact `ryml` calls for per-tree callbacks and the budgeted allocator in v0.9.0 (from `vendor/ryml/include` only), and how the error callback leaves without returning (owner calls 15 and 16).
- The scratch-only tag value, where the text-origin flag lives (scratch root state or `LoadContext`), and how the typed reads branch on it.
- The UTF-8 check and the base64 codec: reuse one from `Engine.Common` if it exists, otherwise a small one in `Text/`.
- Mapping hydrate-time diagnostics back to a `SourceSpan`.
- Iterative walk or depth-checked recursion.
- Where the exhaustive `f32` run lives (an optimised-build test target or a tool).
- Commit order, as long as each commit builds and passes.

### 14.17 Left for later

- Enum names in text (`EnumMeta`, W09.2).
- A name-based `@type` (Q-015b, reflection).
- A readable guid form. It needs the writer to know a string is a guid, which today's `eString` does not say.
- The blob store and `"@blob"` (W41.1, W41.2), and the manifest's text form, which W41.1 consumes.
- Keeping comments across a save.
- A bulk re-save tool that writes migrated text assets back at their current revision.
- Fuzz targets for the reader (W61.3).
- `std::to_chars` output on a non-MSVC standard library (Linux and macOS, see the platform note in storage design 3.12). Today both toolchains use the MSVC STL. The golden tests would show a difference.
- Merge drivers for text assets.

## 15. Post-materialize reference resolution (W01.7)

**Accepted by the owner 2026-12-22 ("for now": provisional).** Written 2026-12-03, reviewed 2026-12-22. **Status: implemented** (W01.8, on `master` since 2026-12-25, [#547](https://github.com/Heliogrim/Heliogrim-Engine/pull/547); [actors system page](../../systems/actors/index.md#references-in-a-level-load)). **Refreshed 2026-12-21 against master `a45afed7e`**: identity part 2 is merged and Q-016 is ruled, so call 10 and conflict K3 are closed; world partition call 27 (accepted for now) fixes the load unit for cells; new calls 20 and 21 (15.16 lists every change). Issue [#246](https://github.com/Heliogrim/Heliogrim-Engine/issues/246). This section adds one resolve step after a load unit is built, and the matching generic write on save. It does not change sections 1 to 13. It does not build on section 14 (not accepted, A-006); the text form needs no hook of its own, because it hydrates through the same `Structure<T>::hydrate` (seam only).

Code facts below were read on master `54e630cc8`. On 2026-12-21 the diff to `a45afed7e` was read for `Engine.ACS`, `Engine.Serialization/Load`, `Engine.Level` and `Universe`: `Engine.Level` and `Universe` are unchanged; the facts that moved are corrected in place (15.16). Other line numbers may be off by a few lines. Paths are under `src/`.

### 15.1 Binding inputs

- **Owner constraint** (2026-11-24): "a no-op for strict archetypes that need no post-step, decided at compile time (no `refs`, no resolve hook means no code in the pass)."
- **L5**: "References are not resolved in the copy loop. A resolve pass after the copy turns guids into handles. An unresolved guid is an `unresolved-reference` warning, and the field holds an empty handle." The 2026-12-01 amendment: "a component fixup names the target actor by guid and resolves through the guid table after the load (ruling 46)".
- **Ruling 46**: "References in saved data are resolved through the guid table after the load (serialisation design L5); unresolved gives an empty ref and a warning."
- **Ruling 52**: the 64-bit uid "only rises and is never reused".
- **Ruling 54**: a volatile actor "hands out no references: `ActorRef::of` and `ComponentRef::of` return None". Homing "keeps its uid and gets its first stable reference there". Part 2's identity rulings (quoted in the world-partition ledger) add: no guid entry before homing.
- **Section 5 and table 10**: an unresolved reference is `unresolved-reference` (SER 16, warning); a marked object refuses its save with `save-refused`.
- **Q-016** (owner, 2026-12-04): "N-1 accepted: volatile actors are not guid-checkable until homed into a domain; no production change."
- **World partition call 27** (owner, 2026-12-20, accepted for now, [world partition design](../storage-streaming/world-partition-design.md)): "the load unit is the group; cross-group references are resolved again when the cell's last group publishes (call 4); cross-cell references never mark unknown data." W40.2 step 8b waits on this section (G-W01.7).
- **Seams only**: world partition call 19 (`PersistentActorRef`), actor-archetypes sections marked Proposal, reflection v2 (A-003).

### 15.2 What exists today

**Actor load order** (`Engine.ACS/Serialization/ActorScheme.hpp`):

1. Pre-pass over the components: `@type`, scheme, `@parent` range (`:92-114`).
2. Instantiate in the volatile domain (`:117`, via `instantiate` `:23-33`, `acs::volatileDomain` at `:29`).
3. Hydrate the actor (`:125`).
4. Per component: migrate (`:139`), deserialize (`:176`), which runs the component's typed `hydrate` inside `ComponentScheme::deserialize` (`ComponentScheme.hpp:52`), then attach with `addComponent` (`:205`). Only `HierarchyComponent` attaches; any other type sets `unknown` (`:220-223`). The component gets its serial in `addComponent` (`Engine.ACS/Actor/Actor.cpp:147`), so its serial is unknown while its `hydrate` runs, and the typed `hydrate` call does not know the component's record index.
5. Mark unknown data if keys were unread, a component dropped, or the warning count changed during the load (`:229-231`).

So the actor's `hydrate` runs before any of its components exist. #236 came from this.

**Save order.** There is no `ActorScheme::serialize`. A level save walks its actors (`Level.Structured.cpp:14-29`) and calls the actor's `ActorFnSet::serialize`, which calls the hand-written `Structure<T>::serialize` (`Engine.ACS/Serialization/FnSets.hpp:56-62`); components go through `ComponentFnSet::serialize` the same way (`FnSets.hpp:94-99`). Archetype entries are written by `serialize_entry` (`Engine.ACS/Archetype/ArchetypeStructured.inl.hpp:52-60`), which calls only `Structure<type>::serialize`. Nothing generic runs around these calls.

**Root actor records.** No production code deserializes a root `ActorScheme` (`isRoot`, `ActorScheme.hpp:83`). The references are `Level.Structured.cpp:69` (scheme lookup for level records, which are not roots), `RootKind.cpp:78` (classify only) and tests.

**Level load** (`Engine.Level/Level.Structured.cpp:33-143`):

- One loop over the actor records (`:61`). R12 duplicate check per actor guid (`:78`) and per component guid (`:103`), both against a local list and `Registry::contains`.
- A record without a scheme is skipped (`:70-74`), and so is a record whose `deserialize` returns `nullptr` (`:120-124`). So a record index is not the staged index.
- `fnSet->deserialize` builds each actor (`:120`); the result is staged (`:127`).
- All or nothing: on rejection or a latched failure the staged actors are dropped (`:130-134`).
- Commit: `target_.addActor` per staged actor (`:136-138`); the returned `ptr<Actor>` is dropped today. `Level::addActor` moves the actor from the volatile domain into the level's domain (`Engine.Level/Level.cpp:100`) and registers components only when the level already has a universe (`Level.cpp:111-114`). When no domain is left, `addActor` logs, destroys the actor with its parameter and returns `nullptr` (`Level.cpp:94-103`); the commit loop ignores that, so the level loses the actor without a mark or a diagnostic (finding F7).
- The context comes from the archive root and may be null (`:50-51`); a contextless load keeps its own `rejected` flag (`:58-59`).
- `Level::_actors` is a `DenseSet<owner_ptr<Actor>>` (`Level.hpp:79`), and `getActors()` returns its values (`Level.cpp:118-120`). The order of `getActors()` is not a promise; tests find actors by guid.
- Boundary: `engine::core::loadLevel` (`Level.cpp:180-212`) creates the `LoadContext`, validates, hydrates (`:195`) and converts the context into diagnostics (`:202-208`).

**Publish today.** `Universe::commitLevel` (`Engine.Core/Universe.cpp:37-45`) sets the level's owner universe and registers the components of every actor of the level with the scene.

**Who calls `loadLevel`** (settles open point (a)). Two production callers, both synchronous:

- `editor::boot::initPrimaryUniverse` (`Editor.Boot/Boot/UniverseInit.cpp:90`, through `experimentalLoadLevel` `:394-404`), called from `Editor::start` (`Editor.Boot/Editor.cpp:49`). The level then enters the universe with `universe->commitLevel` (`UniverseInit.cpp:113`).
- The editor action `LoadLevel` (`Editor.Scene.Actions/LoadLevel.cpp:23-30`), through `loadLevelFromAsset` (`:41-94`).
- In both, `loadLevel` runs inside the storage query callback (`LoadLevel.cpp:77-83`), which is synchronous: `queried` is checked right after the call.
- The public `hg::LoadLevel` (`Heliogrim/Universe/Level.cpp:51-56`) is `todo_panic`.
- Which thread runs `Module::start` and editor actions: **not verified**. No fiber or scheduler hop exists between the boundary and the actor loop.

**Layout resolve.** `ArchetypeOps::resolveLayout` is declared at `Engine.ACS/Archetype/ArchetypeOps.hpp:59-65`. `ActorClass::make` always sets it (`ArchetypeDefinition.inl.hpp:254-262`), even for a type with no assets and no refs. `resolve_layout` (`ArchetypeLayout.inl.hpp:552-576`) validates the whole stream again (`:562`), then calls `resolve_payload` per entry. `resolve_payload` (`:301-328`) is empty for a type without assets (`:308-309`); otherwise it resolves **asset guids only** and warns `eUnresolvedReference` (`:317-321`).

**Production callers of `resolveLayout` and `loadLayout`** (settles (b)): none. `resolveLayout` is used only by the tests `Heliogrim.Test/ArchetypeSerialization.cpp:834` and `:856`. `loadLayout` (`ArchetypeOps.hpp:56`) is set in `ActorClass::make` (`ArchetypeDefinition.inl.hpp:250`) and used only by tests in the same file (`:464`, `:573`, `:590` and on).

**Refs on the layout path.** `refs_of<T>` reads `Layout<T>::refs` through a `requires` check (`ArchetypeLayout.inl.hpp:204-212`). The dump writes one `LayoutFixup {slot, field}` per ref field, marks only (`:80-84`). `field` is a `u32` ordinal that counts across the whole slot in `visit_refs` order (`:374-378`), not per holder type. Refs load empty; the file comment says "W02.20.6 resolves them by guid" (`:12-13`). Ref members are private; `RefAccess` (`:47`) is the raw accessor the layout code uses. `field_hash<T>` (`:216-238`) mixes the field list, the asset count and the ref count.

**Refs on the structured path.** No `ActorRef` or `ComponentRef` field is read or written by any structured scheme today: none in `ActorScheme.hpp`, `Level.Structured.cpp` or the component `*.Structured.cpp` files listed below. No production type has a structured ref field. Structured `hydrate` and `serialize` are written by hand per type (`X.Structured.cpp`), not generated. The two ref types re-resolve by handle and epoch: `ActorRef::get` (`Engine.ACS/Actor/ActorRef.hpp:75`) through `Registry::resolve(handle, type)`, which checks the class (`Engine.ACS/Registry.cpp:600-603`); `ComponentRef::get` (`Engine.ACS/Component/ComponentRef.hpp:50`) through `Registry::resolveComponent` (`Registry.cpp:605`), which checks the serial and the type. Both return None for the volatile domain. `ActorRef(Handle)` is private (`ActorRef.hpp:44`).

**`access::Structure` cannot carry a `refs` list.** `Structure<T>` is a primary class template whose `serialize`, `hydrate` and `deserialize` members are specialised one at a time per type (`Engine.Serialization/Access/Structure.hpp:98-100`); a static data member cannot be added for one type without a full class specialisation.

**Runtime class names.** `ActorClass` exposes `metaClass()` (`Engine.ACS/Actor/Class/ActorClass.hpp:92`), and `MetaClass` holds only a `type_id` (`Engine.Reflect/Meta/MetaClass.hpp:22-27`). A type name exists only at compile time (`refl::TypeName<T>`, `Engine.Reflect/TypeName.hpp:35`). No runtime class name exists.

**What #241 changed** (settles (e)). PR #241 "fix(heliogrim): make the camera and light actors archetypes" was merged into master on 2026-11-24 as `605f49796` (rebase merge). On master it is `75a5b4420`. It deleted the hand-written `CameraActor.Structured.cpp`, `DirectionalLightActor.Structured.cpp` and `PointLightActor.Structured.cpp`. Their `hydrate` read a named component guid and scanned the actor's (still empty) component list. The three actors now declare `ActorLayout` slots, so a component is addressed by its slot.

**Which `hydrate` still resolves by guid** (settles (f)). All non-test `hydrate` overloads were walked (`clice query symbol-search hydrate --limit 200`):

- **Actor or component references by guid: none.**
- Own guid reads only: `Engine.ACS/Actor/Actor.Structured.cpp:89`, `Engine.ACS/Component/LogicComponent.Structured.cpp:31`.
- Asset guids, resolved inline with `ResolveAssetHandle` (`Engine.Assets.Database/AssetResolve.hpp:15-28`): `BoxShapeGeometryComponent.Structured.cpp:41`, `SphereShapeGeometryComponent.Structured.cpp:42`, `StaticGeometryComponent.Structured.cpp:45` and `:87`, `SkyboxComponent.Structured.cpp:41` and `:49` (all under `Engine.Graphics.Components/`).
- The archetype entry path `hydrate_entry` (`Engine.ACS/Archetype/ArchetypeStructured.inl.hpp:64`) calls these same component `hydrate`s.
- Test-only overloads (`Heliogrim.Test`, `Engine.Serialization.Test`, `Performance.Test`) were not read.

**Guid lookup.** Identity part 2 is on master. `Registry::_guids` (`Registry.hpp:410`, `DenseMap<ActorGuid, Handle>`) maps every homed actor's guid to its handle; an entry is written at homing or direct creation in a level domain, updated on a move, and erased on destroy. `Registry::contains(ActorGuid)` is a hash lookup in it (`Registry.cpp:178`) and does not see volatile actors. The table is private and no public call returns the handle. `contains(ComponentGuid)` still looks at the pools only (`Registry.cpp:182`).

**Refs heal and cache.** `ActorRef::get` and `ComponentRef::get` cache the resolved pointer, or `nullptr`, per epoch, and refresh the stored location after a domain move. So a `get()` on a still empty ref caches None for the rest of the epoch (15.5, `bind`).

**Entry lookup.** An archetype entry's key is built at compile time from its index (`append_entry_key`, `entry_key`, `ArchetypeStructured.inl.hpp:27-48`). No runtime lookup from an entry key to an entry index exists.

**Diagnostic plumbing** (settles (c) and (d)):

- `ReadError::Kind::eUnresolvedReference` is the 15th enumerator, index 14 (`Engine.Serialization/Load/ReadError.hpp:25`). That index is internal.
- `mapKind` in `Engine.Serialization/Load/LoadContext.cpp:164` maps it to `codes::ser("unresolved-reference")`, and `Engine.Serialization/Diagnostic/Codes.hpp:26` holds it as SER **16**, as table 10 says. Warnings get an `AssetPath` location (`toDiagnostic`, `LoadContext.cpp:169-182`).
- `LoadContext::warn(ReadError)` stores the current record-path stack with the warning (`LoadContext.cpp:48-49`). A `ReadError` carries no notes; only a latched failure collects later ones as notes.
- `LoadContext` lives in `Engine.Serialization`, below ACS: `Engine.ACS` links `Engine.Serialization` (`Engine.ACS/CMakeLists.txt:13`). So `LoadContext` cannot name an ACS type.
- `diagnostic-codes.json` (repository root) has no `SER` key at all: see finding F1.
- `checkSaveAllowed(ref<const Level>)` (`Engine.Level/Level.cpp:145-177`) refuses with `save-refused` when the level or any actor is marked. Production callers: `Editor.Boot/Boot/UniverseInit.cpp:408` and `Editor.Scene.Actions/SaveLevel.cpp:29`. Tests: `LoadBoundaryTest.cpp`, `SchemaFixtures.cpp:563`, `UnknownDataTest.cpp:195-221`.

### 15.3 The load unit

A **load unit** is the set of objects one boundary load stages (3.4). It is "fully built" when every object of the unit is instantiated, hydrated, has its components attached, and the boundary has passed its rejection check. Nothing of the unit is visible to other code yet.

| Unit | Boundary | Staging today | Pass runs |
|---|---|---|---|
| Level | `loadLevel` (`Level.cpp:180`) | `staged` (`Level.Structured.cpp:55`) | once, after the commit loop homes the actors (15.4) |
| Actor (root record) | a root `ActorScheme::deserialize` (`isRoot`, `ActorScheme.hpp:83`) | the actor itself | **seam**: no production caller (15.2); no task (owner call 12) |
| Layout span | one `loadLayout` call on a cluster span | the span | inside the unit that loaded the span |

A layout span is never a unit of its own. It is part of the level or package load that streamed it, and its references go into that unit's list. No production code calls `loadLayout` or `resolveLayout` yet (F4). Until one does, the caller (today a test) acts as the boundary: it owns the pending list and the homed actor pointers of the span (the slot actors, already in their final domain), and runs the pass after `resolveLayout`.

Open points from the chunk:

- **Level versus package.** A package load that brings several levels runs one pass per level unit. A unit is what one boundary stages; no new unit kind is needed. Package boundaries are a **seam** (W03.x owns package loads).
- **Streaming.** A world-partition cell or group is a unit when it publishes. For a cell the unit is the group (world partition call 27). Entries whose target actor is not live yet are resolved again when the cell's last group publishes, and a cross-cell miss never marks. The pass therefore only resolves and **returns** what it could not resolve; warning and marking are a separate call the boundary makes (15.5, owner call 20). The level makes both calls in a row; the cell keeps the returned entries. W40.2 builds the cell side (step 8b). The cell hydrates into an actor that is already homed (world partition 5.2), so its pass runs after hydrate and the guid re-index; the pass itself does not care which.
- **Fibers and async storage (W03.4).** The pass runs on the boundary's own thread after the staging loop has finished. Today hydrate runs in one synchronous loop (15.2), so nothing else is needed. If W03.4 ever spreads hydrate over fibers, each fiber fills its own list; the boundary joins them, then appends the lists and runs one pass. The pass never runs per fiber. Named as a **seam**: no fiber code is designed here.
- **References across units.** A saved guid resolves through the guid table (ruling 46). A target that is already live in another unit therefore resolves. A target that is not loaded yet is a miss and warns. Resolving it later (another level, a package, `PersistentActorRef` of world partition call 19) is **left for later**; groups of one cell are covered above.
- **Loads without a context.** A level load whose archive root has no `LoadContext` (`Level.Structured.cpp:50-51`) has nowhere to put a warning, and scheme code reaches the list only through the context (15.5). Such a load still owns its list, pushes nothing, and marks every actor that has a saved reference, so its save is refused instead of dropping the reference (owner call 19).

### 15.4 Phase order

The issue asks for "instantiate, hydrate, attach, materialize unit, resolve, mount". Ruling 54 does not allow that order: a volatile actor hands out no references and has no guid entry before homing. A handle made before mount would name the volatile domain, and `ActorRef::get` returns None for it (`ActorRef.hpp:75`). The design therefore splits mount into **home** and **publish**, and resolves between them (conflict K1, owner call 2):

```hg-diagram
flowchart LR
  I[instantiate] --> H[hydrate] --> A[attach] --> M[materialize unit]
  M --> Ho[home] --> R[resolve] --> P[publish]
```

| Phase | Runs where | A type may touch | Code today |
|---|---|---|---|
| instantiate | boundary thread, per object | its constructor only | `ActorScheme.hpp:117` |
| hydrate | same, per object | its own fields and asset handles; it never looks up an actor or component; refs are read and pushed by generic scheme code right after it (15.5) | `ActorScheme.hpp:125`, `ComponentScheme.hpp:52`; archetype `ops.hydrate` |
| attach | same, per actor | nothing; the scheme attaches components and rebinds the holders of their entries to serials (15.5) | `ActorScheme.hpp:205` |
| materialize unit | boundary, once | nothing; the latch is checked, a rejection drops the unit | `Level.Structured.cpp:130-134` |
| home | boundary, per actor | nothing; actors move into their final domain and get stable keys | `Level.Structured.cpp:136-138` via `Level::addActor`; new `Level::homeActor` |
| resolve | boundary, once per unit | nothing; the pass writes ref fields only; no user code runs | new |
| publish | boundary when the level has a universe; else `Universe::commitLevel` later | components register with the scene | new `Universe::publishActors`; `Universe::commitLevel` (`Universe.cpp:37-45`, called at `UniverseInit.cpp:113`) |

Resolve cannot fail the load. It only warns and marks, so homing before it does not weaken the all-or-nothing rule of 3.4. A rejected unit never reaches home, so it never resolves (as `resolve_layout` already guards, `ArchetypeLayout.inl.hpp:561-564`).

**Home and publish split** (owner call 2). The concern of registering with the scene belongs to the universe, which already does it for a whole level in `commitLevel`. So:

- `Level::homeActor(mref<VolatileActor<>>) -> ptr<Actor>` (private, reached by the level load through `ACCESS_STRUCTURE`, since on its own it leaves an actor in the level but not in the scene; declared in `Level.hpp`, defined in `Level.cpp`) is today's `addActor` without the registration at `Level.cpp:111-114`.
- `Level::addActor` stays for other callers and becomes `homeActor` plus the registration, so their behaviour does not change.
- `Universe::publishActors(std::span<const ptr<Actor>>)` (declared in `Universe.hpp`, defined in `Universe.cpp`) registers the components of the given actors with the scene; `commitLevel` calls it over `getActors()`, so one loop serves both.
- The level load (`Level.Structured.cpp`) calls `homeActor` per staged actor, keeps the returned pointers, runs the pass, then calls `publishActors` on `target_.getUniverse()` when it has one. When it has none (both production callers, 15.2), `commitLevel` publishes later and needs no change.

**When home fails** (owner call 16). `homeActor` returns `nullptr` when no domain is left or the domain is full (`Level.cpp:94-103`); the actor is destroyed. The load keeps the `nullptr` in its homed list so staged indices stay aligned, then: the pass skips every entry whose owner is that actor; a ref from another actor to it misses and warns (15.7); the level is marked as carrying unknown data, so its save is refused. Today the same case drops the actor silently (F7); the mark is F7's fix and lands as its own commit (15.11).

Ruling 51 (amended 2026-12-25) lets a load create actors in their final domain only if nothing else can see them before the unit is accepted. A level load is accepted or rejected as a whole, and the registry has no "created, not published" state, so it stages volatile actors and homes them. For a unit that creates in place (a cell group), home is empty and the order still holds.

### 15.5 Hook shape: one mechanism for both paths

**The two starting points from the issue, compared:**

| | (A) per-type `resolve` hook, walked per object | (B) per-unit pending list filled during hydrate |
|---|---|---|
| Where the saved guid waits | in the object (a guid beside every ref field, for the object's whole life) or in the record (kept alive until the pass) | in the list entry, freed after the pass |
| Cost per object without refs | an indirect call or a null check per object, unless the walk is generated per type; non-archetype actors are type-erased (`FnSet`), so it is per object | no push and no visit. The type-erased boundary code still runs per record: the level loop sets the owner cursor and reads the list size before each record and truncates on a failed record; `ActorScheme` reads the list size before each component and rebinds or truncates after it. These are a few integer operations per record and per component, not a call into the type |
| Cost per object with refs | one call, plus the guid storage above | one push per ref field during hydrate (about 40 bytes, transient) |
| Cost per unit | a walk over **all** objects of the unit | a walk over the **entries** only; empty list = no pass |
| Compile-time no-op | yes for the hook body, not for the walk | yes: only generated code for a type with refs can push |
| Relocation (archetype slots move on home) | the walk runs after home, addresses are fresh | entries must not hold addresses (see below) |

**Choice: (B), filled by code that (A)'s compile-time detection generates.** A type declares its ref fields at compile time. Generic scheme code for such a type pushes one entry per ref field on load and writes each ref on save. A type without declared refs generates no push and no write code, and the pass never sees it. The walk is over entries, so its cost is proportional to the references of the unit, not to its objects.

**Declaring refs** (owner call 3):

- Archetype slot types already declare `access::Layout<T>::refs` (`ArchetypeLayout.inl.hpp:204-212`), a tuple of member pointers. That list stays the source for the layout path.
- Structured `hydrate` and `serialize` are hand-written per type, and a member pointer has no name, but the record key (owner call 4) and the warning location (15.7) both need one. `access::Structure<T>` cannot gain a `refs` member (15.2). So structured types declare a new trait, `access::StructureRefs<T>` (primary template declared and not defined in `Engine.Serialization/Access/__fwd.hpp`), whose `refs` is a tuple of `{name, member}` pairs. `structure_refs_of<Access_>()` reads `Access_::refs` when the access type has one, which a test access type may declare directly, and for `access::Structure<T>` reads `StructureRefs<T>::refs`; both through the same `requires` idiom as `refs_of`.
- A slot type used on both paths declares both lists; a `static_assert` in `ActorClass::make` checks that they name the same members in the same order.

**Compile-time detection, per type and per archetype.**

- `needs_resolve_v<T>` is true when `Layout<T>::refs` or `StructureRefs<T>::refs` exists and is non-empty. It guards every generated piece for a component or a non-archetype actor.
- An archetype actor's own type declares no refs; its refs sit in its slot types. So `needs_resolve_v<Archetype>` is false for every archetype actor and says nothing about it. `archetype_needs_resolve_v<Archetype>` is true when any slot type of the archetype has `needs_resolve_v`. It guards `ops.resolveLayout`, the archetype's dangling-ref check (owner call 13) and the compile-time test.

**Reading and writing the saved form** (owner calls 3, 4, 13):

- **Read.** Generic scheme code reads each declared ref's record by `name` right after the type's `hydrate` returns (`ActorScheme.hpp:125`, inside `ComponentScheme::deserialize` after `ComponentScheme.hpp:52`, and in `hydrate_entry` after `Structure<type>::hydrate`) and pushes an entry. `hydrate` itself stays as written and never sees refs.
- **Write.** Generic scheme code writes each declared ref under its `name` right **before** it calls the type's `serialize` (which takes the slot by `mref`, so the slot is not used afterwards): in the `ActorFnSet::serialize` and `ComponentFnSet::serialize` lambdas (`FnSets.hpp:56-62`, `:94-99`) and in `serialize_entry` (`ArchetypeStructured.inl.hpp:52-60`). The handle or key becomes the target actor's guid plus, for a `ComponentRef`, the component locator (15.6). An empty ref writes nothing, which reads back as "no reference" (owner call 18).
- **A ref whose target is gone.** A non-empty ref whose `get()` no longer resolves has no guid to write. Writing nothing would turn it into "no reference" on the next load with no trace. Default (owner call 13): the save is refused before anything is written. Each class with refs gets one generated check, `findDanglingRef`, reached through its `ActorFnSet` (empty for a class without refs, so `archetype_needs_resolve_v` or `needs_resolve_v` false means no code; an archetype actor is registered with `MakeArchetypeFnSet(&T::actorClass())`, not `addActorScheme<T>`, so its check is a new entry in `ArchetypeOps` that `MakeArchetypeFnSet` copies into the fn set); `ComponentFnSet` gets the same entry, because a plain `Actor` saves its pooled components through it and cannot know their refs. `checkSaveAllowed` (`Level.cpp:145-177`) calls it per actor, and per component of a non-archetype actor, and refuses with `save-refused`, with a note naming the actor guid and the field. The layout dump caller runs the same check before `dumpLayout`.
- The alternative to generic read and write, a helper that each hand-written `hydrate` and `serialize` calls, is named in owner call 3.

**The pending list** (`engine::acs::PendingRefs`, in `Engine.ACS/Serialization/PendingRefs.hpp` and `.cpp`; the refs are ACS types and the guid table is ACS, so the mechanism lives in ACS):

- One `Vector<PendingRef>` per unit, owned by the boundary next to its staging list, always, with or without a context. The scheme code reaches it through the `LoadContext` (see "Reaching the list" below).
- A **current-owner cursor** on the list, set by the boundary: the level loop sets it to `staged.size()` right before `fnSet->deserialize` (before `Level.Structured.cpp:120`). Because skipped records shift `staged` (`:70-74`, `:120-124`), the record index cannot be used. The loop remembers the list size before the call and truncates back to it when `deserialize` returns `nullptr`.
- **Holders of component entries: mark, rebind, truncate.** The typed `hydrate` of a component runs in `ComponentScheme::deserialize` (`ComponentScheme.hpp:52`), which knows neither the component's record index nor its serial. So the component push stores the sentinel `unboundHolder`. `ActorScheme` reads the list size (the mark) right before each component's `fnSet->deserialize` (`ActorScheme.hpp:176`). After `addComponent` (`:205`) it calls `rebindHolder(mark, serial)`, which sets the holder of every entry from the mark on to `instanced[idx]->serial()`. When the component is not attached (`:220-223`) or any `continue` leaves the component behind after the mark, it calls `truncate(mark)`. Serials then survive homing (rulings 52 and 54).
- A `PendingRef` holds no address, since archetype slots relocate on home:
  - `owner`: the staged index of the owning actor (`u32`), from the cursor;
  - `holder` (`u32`): `actorHolder` (`~0u`) for the actor itself or its archetype slot, `unboundHolder` (`~0u - 1u`) until rebind, then the component's serial;
  - `ordinal` (`u32`): for an archetype actor the holder is the actor slot and the ordinal is the slot-wide `visit_refs` ordinal (`ArchetypeLayout.inl.hpp:374-378`), the value a `LayoutFixup` stores as `field`; for a pooled component or a non-archetype actor it is the index in the holder type's `refs` list;
  - `target`: the saved actor guid, plus the saved component locator for a `ComponentRef` (15.6);
  - `bind`: a pointer to a function generated per holder type, `BindResult(*)(ref<Actor> owner, u32 holder, u32 ordinal, ref<const ResolvedTarget>)` with `eBound`, `eSkipped` and `eMistyped`. No `void*`;
  - `field` (`StringView`, the literal from `StructureRefs<T>::refs`, empty on the layout path) and `expected` (`type_id` of the ref's target type), both for the warning (15.7).
- `ResolvedTarget` (in `PendingRefs.hpp`) is `{ acs::Handle actor; ComponentKey component; type_id actual }`: the target actor's handle, the 16-byte component key (empty for an `ActorRef`), and the target's actual class or component type for the note in 15.7.
- `bind` returns `eSkipped` when the holder is gone or the field is no longer empty, so a second pass never overwrites a value user code has set. Otherwise it finds the field by ordinal, checks the target with `Registry::resolve(handle, type)` or `resolveComponent`, and on success writes the handle or key through `RefAccess` (`ArchetypeLayout.inl.hpp:47`) **and resets the ref's epoch** (`RefAccess::epoch(ref) = ~0uLL`). Without the reset, a `get()` made before the pass in the same epoch keeps answering None, which is the normal case when a cell resolves a group a second time after user code has run. `ActorRef(Handle)` stays private (`ActorRef.hpp:44`).
- The boundary keeps the pointer each `homeActor` returns, so after home the pass maps `owner` to the homed actor. That holds for the level, whose pass follows home directly. A cell keeps `Handle`s between its passes and resolves them to pointers right before each one, since an actor may be moved or destroyed in between; a miss becomes `nullptr` and is skipped.
- **Base classes.** `StructureRefs<T>` is read for the exact type. A derived type lists its base's refs too (`std::tuple_cat`), and a `static_assert` rejects a derived type that leaves them out; the implementer picks how to name the base (`InheritMeta`).

**Reaching the list** (owner call 3, decided 2026-12-21). `LoadContext` is in `Engine.Serialization`, below ACS (15.2), and `void*` is banned. `LoadContext.hpp` forward-declares `namespace hg::engine::acs { class PendingRefs; }` and `LoadContext` holds an `nmpt<acs::PendingRefs>` set by the boundary (`setPendingRefs`, `pendingRefs`). It only passes the pointer on; ACS code sees the full type. No base class and no cast. This works across the two bundles because every generated module interface wraps its own headers in `export extern "C++" { ... }` (`cmake/MakeModuleInterface.cmake:223`), which attaches the declarations to the global module, so the forward declaration and the definition name one entity. Checked 2026-12-21 with clang-cl 22.1.3 on a two-module test of this shape: it compiles, links and runs; with a plain `export` instead of the wrapper it fails ("declaration of 'PendingRefs' in module Acs follows declaration in module Ser"). Not yet built with the engine's own bundles.

**The pass** is two functions, both defined in `PendingRefs.cpp` (owner call 20): `engine::acs::resolvePending(span<const ptr<Actor>> homed, span<const PendingRef>) -> Vector<UnresolvedRef>` binds what it can, and `engine::acs::reportUnresolved(span<const ptr<Actor>> homed, span<const UnresolvedRef>, ref<LoadContext>)` warns and marks (15.7). `UnresolvedRef` is `{ PendingRef entry; UnresolvedReason reason; type_id actual; }` with the reasons `eNoActor`, `eNoComponent` and `eMistyped`; only `eNoActor` is worth a second try. The level calls one after the other:

1. An empty list skips the pass: one size check per unit.
2. For each entry: a `nullptr` owner (home failed, owner call 16) skips the entry. An invalid target guid never reaches the list (owner call 18).
3. Look up the target actor's handle by guid (15.6). A miss is returned as `eNoActor`.
4. For a `ComponentRef`: find the component in the target by its locator (15.6) and build the 16-byte key {uid, location, serial} (ruling 52). A missing component is returned as `eNoComponent`.
5. Call `bind`. `eSkipped` drops the entry. A class or type mismatch is returned as `eMistyped`; the field stays empty.
6. `reportUnresolved` raises one warning per returned entry and marks its owner.

**Structured path.** After the `hydrate` of a type with `StructureRefs<T>::refs`, the scheme reads each ref's saved form (owner call 4) and pushes an entry. Nothing is written into the ref field: it keeps its empty default until the pass. The archetype entry path (`hydrate_entry`) does the same for slot types with `StructureRefs<T>::refs`. On save the scheme writes the same form before `serialize`. `hydrate` and `serialize` signatures stay as 3.3 settles.

**Layout path: `resolveLayout` becomes the layout case of the same pass.**

- The fixup table entry gains the saved target (actor guid and component locator) beside `{slot, field}` (owner calls 5 and 14). This ends the interim of ruling 46 ("a layout dump saves {slot, field} only; refs load empty").
- **Slot identity (owner call 22).** After the fixups the stream holds one `ActorGuid` per slot. `loadLayout` rejects an invalid guid and, once everything is validated, restores each guid on the actor and in the owner copy its components hold (`CachedActorPointer::guid`). The slots must not be homed yet, and the caller checks for duplicates before homing (R12). A copy step (new guids, fixups remapped when their target is in the same dump, other targets kept) is left to its first user; until then a dump loaded twice into one process is a duplicate.
- `resolveLayout` keeps resolving asset guids as today. For ref fixups it pushes `PendingRef` entries into the unit's list instead of resolving them: `owner` is the cursor plus the slot, `holder` the actor slot, `ordinal` the fixup's `field`. So asset guids resolve per span, actor and component refs resolve once per unit, and both use the one warning.
- `ActorClass::make` sets `ops.resolveLayout` only when the archetype has assets or `archetype_needs_resolve_v` (`if constexpr`); otherwise it stays `nullptr` (owner call 6). The caller tests the pointer at run time, **once per span, not per object**; for a strict archetype that test is the only code the layout path keeps, and the pass never runs. Today the op is always set and validates the stream a second time (finding F3).
- `resolve_layout` drops its second `validate_layout`; its precondition is that `loadLayout` returned success, and the caller guards the call with that result (owner call 6).

**Compile-time check** (the issue's "Done when"): `static_assert(not engine::acs::archetype_needs_resolve_v<CameraActor>)`, the same for `DirectionalLightActor` and `PointLightActor`, `static_assert(not engine::acs::needs_resolve_v<T>)` for their slot types, and a positive control, `static_assert(engine::acs::archetype_needs_resolve_v<RefLinkActor>)` for the test archetype with refs (15.10). At run time, `CameraActor::actorClass().ops().resolveLayout == nullptr`. A type without refs has no push code, no write code and no op.

### 15.6 Reference kinds and lookups

| Kind | Saved form (owner calls 4, 5, 14) | Resolve |
|---|---|---|
| Another actor (`ActorRef<T>`) | target actor guid | guid table, then class check `is(T)` |
| A component of another actor (`ComponentRef<T>`) | target actor guid, component locator | guid table, then component by locator, type check |
| An actor's own components, non-archetype | own actor guid, component locator | same as above; the owner is in the unit |
| An archetype actor's own components | none needed: slots (#241) | no entry |
| Components outside the slot hierarchy | as for another actor's component | same |
| Forward reference within a level | as above | the pass runs after the whole unit is homed, so order of records does not matter |

- **Component locator.** Serials are runtime data and never stored (L5 amendment, ruling 46). A pooled target is named by its `ComponentGuid` (`LogicComponent.Structured.cpp:31`) on both paths. An archetype target is named by its entry key on the structured path (`append_entry_key` and `entry_key`, `ArchetypeStructured.inl.hpp:27-48`) and by its entry index on the layout path, as L5 allows ("entry index or other"). The layout fixup carries a locator kind so both target kinds fit (owner call 14). After home, the pass looks the component up in the target actor and reads its serial: a `ComponentGuid` by walking the target's components; an entry key through `ActorClass::findEntry` (owner call 15); an entry index directly (a sealed serial is the entry index).
- **Why the entry key for archetype slots.** Slot components do carry a `ComponentGuid`: `generate_component_guid` at construction (`ArchetypeDefinition.inl.hpp:44`), overwritten by structured hydrate (`HierarchyComponent.Structured.cpp:25` into `LogicComponent.Structured.cpp:31`). But R12 does not check them: it scans only a component seq (`Level.Structured.cpp:91-93`), and `contains(ComponentGuid)` looks at the pools only (`Registry.cpp:206`). A slot guid is therefore not known to be unique; the entry key is.
- **Entry key to entry index** (owner call 15). No runtime lookup exists (15.2). New: `ArchetypeOps::findEntry`, a `u32 (*)(StringView key)` generated in `ActorClass::make` from `entry_key<Info_>` (returns `~0u` when not found), and `ActorClass::findEntry(StringView) -> Opt<u32>` over it, declared in `ActorClass.hpp` and defined in `ActorClass.cpp`.
- **Guid table.** The pass calls one new ACS function, `Registry::findHandle(ref<const ActorGuid>) const noexcept -> Opt<acs::Handle>`, declared in `Registry.hpp` and defined in `Registry.cpp`: one lookup in `_guids`. Volatile actors are not in the table, so they miss, as ruling 54 asks. World partition 5.4 needs the same public lookup for `PersistentActorRef`; whichever package lands first adds it, the other uses it.
- **What `ActorRef` already does.** It re-resolves by handle and epoch on `get` (`ActorRef.hpp:75`). The pass only turns a saved guid into a handle or key once; no new caching.
- **Empty saved guid** (owner call 18). A missing key or an invalid guid means "no reference": nothing is pushed, there is no warning and no mark. It is how an empty ref is saved (15.5).
- **Uids.** Ruling 52 says a uid is never reused, so a key built at resolve time can never alias a later actor. Homing keeps the uid (ruling 54), so a key built right after home stays valid.
- **Q-016.** The pass runs after home, so it reads actors in their final domain. The Q-016 ruling changes nothing here.

### 15.7 Diagnostics and failure

For an unresolved target (miss), a missing component, or a mistyped target (class or component type does not match):

1. **Warning.** A new `LoadContext::warnAt(ReadError, String path, Vector<String> notes)` (owner call 7). `warn` cannot be used: it records the current path stack (`LoadContext.cpp:48-49`), which is gone at resolve time, and a `ReadError` has no notes. The kind stays `eUnresolvedReference`, so it becomes SER 16 `unresolved-reference` through `mapKind` (`LoadContext.cpp:164`); the notes become the diagnostic's notes. No new code.
2. **Field.** The ref stays empty (its default from hydrate).
3. **Mark.** `reportUnresolved` calls `markUnknownData()` on the owning actor (`Engine.ACS/Actor/Actor.cpp:93`) itself. The warning-count check in `ActorScheme.hpp:229` and in archetype `ops.hydrate` (`ArchetypeDefinition.inl.hpp:238`) has already run by then, so it does not catch a resolve warning (F6).
4. **Save.** `checkSaveAllowed` already refuses a level with a marked actor (`Level.cpp:151-158`). No change for this case.

A cell does not call `reportUnresolved` for a cross-cell miss, so nothing is marked and the cell can be saved (world partition call 27). The empty field would then be written as "no reference" and the saved guid would be lost: conflict K4, owner call 21.

Further cases:

- **Home failed** (owner call 16): the owner's entries are skipped, refs into that actor miss and warn as above, and the level is marked (15.4).
- **No context** (owner call 19): no warning can be raised; the generic read marks the owning actor when it finds a saved reference it cannot push.
- **Empty or invalid guid** (owner call 18): no warning, no mark.
- **Save of a dangling ref** (owner call 13): `checkSaveAllowed` refuses with `save-refused`; a note names the actor guid and the field.

**Location.** The entry does not keep a path. The pass builds the `path` of `warnAt` from the owner's guid, the holder (component guid or entry key) and the ref field's name from `StructureRefs<T>::refs`, for example `actor 1f2e… / camera / target` (owner call 7). The path has no level prefix; the diagnostic carries the level file url instead. For an archetype slot ref the entry only holds the slot-wide ordinal, so `ArchetypeOps::refEntryKey` turns the ordinal into the entry key that names the slot. A layout ref has no name (`Layout<T>::refs` holds member pointers only); its path ends in the entry key and `ref #<ordinal>`.

**Where two records disagree** (a mistyped target): the warning is placed at the referencing field (above). A note names the target record: its guid and the type it actually has. No runtime class name exists (15.2), so by default the note gives both types as type-id hex, for example `target actor 9a0b… has type 0x5c1e…, expected 0x77a0…` (owner call 17). A miss gets the note `no live actor has guid 9a0b…`.

### 15.8 Migration of today's by-guid lookups

- **Actor and component lookups by guid in `hydrate`: none left** (15.2). #241 removed the last three. No migration step is needed for them.
- **Asset guids** stay resolved inline in `hydrate` through `ResolveAssetHandle` (owner call 9). Assets are not part of the unit: the asset registry holds them before the load starts. They already warn SER 16 on a miss, and the warning-count check marks the actor.
- **Layout refs** move from "load empty" (`ArchetypeLayout.inl.hpp:12-13`) to the pass (15.5).
- **Old layout dumps** of every type are rejected by the changed layout hash (owner calls 5 and 22); there is no migration, as L7 says for layout data.
- **New code with refs** (game types, the world partition seams) declares `refs` and gets the read, the write and the pass for free. A `hydrate` must not look up actors or components; the review lens checks this (owner call 8 covers the rule's wording).

### 15.9 What the design uses from ACS identity

Parts 1 and 2 are both on master, so no identity gate is left.

| Need | On master |
|---|---|
| Uid never reused; component serial in the key | `ComponentRef.hpp`, key {uid, location, serial} |
| Homing keeps the uid and writes the guid entry (ruling 54) | `Registry::moveActor`, `indexGuid` |
| Guid-to-handle lookup | `_guids` is there; the public `findHandle` is new (task 1) |
| A ref bound before a later domain move stays valid (ruling 51) | the move map, and the healing in `get()` |

### 15.10 Tests per "Done when"

No production type has a structured ref field (15.2). Task 3 adds a test actor and a test component with `StructureRefs<T>::refs` in `Heliogrim.Test`; the layout cases use a test archetype, `RefLinkActor`, whose slot type declares refs on both paths. Tests find actors by guid, never by position in `getActors()` (15.2).

| "Done when" item | Test (in `Heliogrim.Test`, which links the real types) |
|---|---|
| A reference to an actor later in the same level resolves | `PostResolve.ForwardActorRefResolves`: a level with test actor A (record 0) holding an `ActorRef` to actor B (record 1). After `loadLevel`, `A.ref.get()` is B, both found by guid. Same case for the layout path through the test archetype. A second case for a `ComponentRef` to B's component, one for a non-archetype actor's ref to its own component, and one with a skipped record before A (the owner cursor). |
| A missing or wrong-type target warns and refuses the save | `PostResolve.MissingTargetWarnsAndRefuses`: the sink holds one SER 16 warning at the field's path; the ref is empty; `checkSaveAllowed` fails with `save-refused`. `PostResolve.MistypedTargetWarnsAndRefuses`: an `ActorRef<CameraActor>` whose saved guid names a `PointLightActor`; same, plus the note naming both types (owner call 17). `PostResolve.MissingComponentWarnsAndRefuses`: a `ComponentRef` to a component the target does not have. |
| A strict archetype without refs runs no resolve code | compile time: `static_assert(not archetype_needs_resolve_v<T>)` for `CameraActor`, `DirectionalLightActor`, `PointLightActor`, `static_assert(not needs_resolve_v<T>)` for their slot types, and the positive control `static_assert(archetype_needs_resolve_v<RefLinkActor>)`; runtime: `ops().resolveLayout == nullptr`; a level of only such actors leaves the pending list empty. |
| (rollback, 3.4) | `PostResolve.RejectedLevelDoesNotResolve`: a level with a duplicate guid is rejected and no entry is bound (extends `ArchetypeSerialization.cpp:834`). |
| (empty guid, owner call 18) | `PostResolve.EmptyGuidIsNoReference`: no warning, no mark. |
| (save and load, owner call 13) | `PostResolve.SaveLoadRoundTripKeepsRefs`: load, save, load again; every ref resolves to the same target guid. `PostResolve.DanglingRefRefusesSave`: a target destroyed after load makes `checkSaveAllowed` refuse. |
| (home fails, owner call 16) | `LevelHome.HomeFailureMarksLevel`: no domain left; the level is marked, refs into the lost actor warn. |
| (no context, owner call 19) | `PostResolve.ContextlessLoadMarksRefHolders`. |

### 15.11 Order of work and gates

Every task is gated on acceptance of this section (**hard**), and on the owner calls and issues its gate rows name. Owner calls 8, 9, 11 and 12 are **rule only, no task**: they confirm a rule or a scope line and change no code here. Two pre-existing problems are fixed on the way (F3, F7); each fix is its own task and atomic commit, gated on its own human-verified issue, so it can be split into its own PR by rebase.

1. `Registry::findHandle(ActorGuid)` over the guid table, with a unit test.
2. `PendingRefs` (list, owner cursor, mark, rebind, truncate), the `LoadContext` slot for it (a forward-declared `acs::PendingRefs`), `ResolvedTarget`, `needs_resolve_v`, `archetype_needs_resolve_v`, `resolvePending`, `reportUnresolved`, and `LoadContext::warnAt`, with diagnostics and marking (15.5, 15.7).
3. `StructureRefs<T>`, `structure_refs_of`, the structured saved form of `ActorRef`/`ComponentRef`, the generic read and push after `hydrate` in `ActorScheme`, `ComponentScheme` and `hydrate_entry`, the generic write before `serialize` in the `FnSets` lambdas and `serialize_entry`, the holder rebind after `addComponent`, `findEntry`, and the generated `findDanglingRef`. Adds the test types to `Heliogrim.Test`.
4. F7 fix: the level load marks the level when `addActor` returns `nullptr` (own commit).
5. Level unit: `Level::homeActor` and `Universe::publishActors`; in `Level.Structured.cpp`, always own the list, set the owner cursor, truncate on a failed record, home, keep the homed pointers, run the pass, publish when the level has a universe; `checkSaveAllowed` calls `findDanglingRef`.
6. F3 fix: `ops.resolveLayout` is set only for archetypes with assets, and `resolve_layout` validates once (own commit).
7. Layout case: slot guids in the stream (call 22), fixup payload with the saved target and locator kind, the layout hash policy, `resolveLayout` pushes entries, `ops.resolveLayout` also set for `archetype_needs_resolve_v`. The test owns the list and the homed pointers (15.3).
8. The tests of 15.10 that span tasks; each task adds the tests it makes pass.

| Gate | Kind | Tasks |
|---|---|---|
| G-W01.7: this section accepted (open since 2026-12-22) | hard | all |
| Owner call 1: W01.7 owns the pass and the layout fixup format | hard | 2, 7 |
| Owner call 2: home and publish split | hard | 5 |
| Owner call 3: `StructureRefs<T>`, generic read and write, closed sink | hard | 2, 3 |
| Owner call 4: structured saved form | hard | 3 |
| Owner call 5: layout fixup with target, hash policy, no migration | hard | 7 |
| Owner call 22: slot guids in the stream (decided) | hard | 7 |
| Owner call 6: `resolveLayout` only when needed, validated once | hard | 6, 7 |
| Owner call 7: `warnAt`, path and notes | hard | 2 |
| Owner call 13: generic write, dangling ref refuses the save | hard | 3, 5, 7 |
| Owner call 14: layout locator for pooled targets | hard | 7 |
| Owner call 15: `findEntry` API | hard | 3 |
| Owner call 16: home failure marks the level | hard | 4, 5 |
| Owner call 17: mistype note with type-id hex | hard | 2 |
| Owner call 18: empty or invalid guid is no reference, silent | hard | 2, 3, 7 |
| Owner call 19: contextless load marks ref holders | hard | 3, 5 |
| Owner call 20: resolve and report split | hard | 2, 5 |
| Issue F7 filed and human-verified | hard | 4 |
| Issue F3 filed and human-verified | hard | 6 |
| `feat/world-partition` (W40.2, not pushed) | soft (rebase) | 5 |

The root actor unit has no task (owner call 12).

Owner call 21 has no task here; it gates W40.2's cell save.

**Rebase note.** `feat/world-partition` edits `Level.hpp`, `Level.cpp` (outside `addActor` and `checkSaveAllowed`) and `Universe.hpp`, `Universe.cpp` (constructor, teardown, `addLevel`, `removeLevel`, not `commitLevel`). It does not touch `Level.Structured.cpp`, `Engine.ACS` or `Engine.Serialization`. Whichever lands second rebases over a small diff.

### 15.12 Findings

Issue drafts for F1, F2, F3, F6 and F7 sit beside the W01.7 ledger (`.superpowers/sdd/2026-12-03-post-materialize-resolve/issue-draft-F<n>.md`, not filed).

- **F1** (doc/tooling). `diagnostic-codes.json` at the repository root has no `SER` key at all, `unresolved-reference` included. The code and table 10 agree: SER 16 (`Codes.hpp:26`). The brief's "code 16 versus index 14" is not a mismatch: index 14 is the internal `ReadError` enumerator, mapped once in `LoadContext.cpp:164`. Not decided here.
- **F2** (code/doc mismatch). `unresolved-reference` is raised as an **error** in two places: `loadLevelFromAsset` for a missing level-data archive (`Editor.Scene.Actions/LoadLevel.cpp:62-67`) and `experimentalLoadLevel` for a missing level asset (`Editor.Boot/Boot/UniverseInit.cpp:398`). Table 10 lists SER 16 as a **warning** "a layout or structured reference names no live object".
- **F3** (code vs owner constraint). `ops.resolveLayout` is set for every archetype (`ArchetypeDefinition.inl.hpp:254-262`), and `resolve_layout` validates the stream a second time (`ArchetypeLayout.inl.hpp:562`). For a type without assets or refs this is a full validation with no effect. Harmless today, because nothing calls it in production. Fixed by task 6, gated on its issue.
- **F4** (code). Neither `resolveLayout` nor `loadLayout` has a production caller (15.2), so layout streams load and asset guids in them resolve only in tests.
- **F5** (code). The public `hg::LoadLevel` is `todo_panic` (`Heliogrim/Universe/Level.cpp:51-56`); only the editor loads levels.
- **F6** (code). A warning raised after hydrate does not mark its actor through the existing warning-count checks (`ActorScheme.hpp:229`, `ArchetypeDefinition.inl.hpp:238`). No such warning exists today; the new pass marks explicitly (15.7), inside task 2.
- **F7** (code). The level load drops the `nullptr` that `Level::addActor` returns when no domain is left (`Level.Structured.cpp:136-138`, `Level.cpp:94-103`): the actor is destroyed, and the level is neither marked nor warned, so a later save writes the level without it. Fixed by task 4, gated on its issue (owner call 16).

### 15.13 Conflicts

- **K1. Phase order.** Issue #246: "the phase order (instantiate, hydrate, attach, materialize unit, resolve, mount)". Ruling 54: a volatile actor "hands out no references: `ActorRef::of` and `ComponentRef::of` return None". Designed on the ruling: home, resolve, publish (15.4). Owner call 2.
- **K2. Who resolves refs and owns the fixup format.** `ArchetypeLayout.inl.hpp:12-13` and ruling 46: "Interim until W02.20.6 (owner, 2026-12-01): a layout dump saves {slot, field} only; refs load empty." The W02.20 chunk table (`acs-storage-exploration.md:268`) defines W02.20.6 as "Layout fixups by guid (format owned by the layout serializer), L5 amendment; layout as a save format for cooked bundles", done when "a layout dump loads into a fresh process with refs intact". The W01.7 chunk: "one resolve step ... on the structured and the layout path alike". Designed: W01.7 owns the pass and implements the fixup by guid (owner call 5), which is W02.20.6's main deliverable; the guid table is part 2's (W02.20.5). Owner call 1.
- **K3. "Through the guid table".** Closed 2026-12-21: the table is on master.
- **K4. A reference into another cell, on save.** Owner call 13 says a reference never vanishes without a trace. World partition call 27 says a cross-cell miss never marks, so the cell saves. An ordinary `ActorRef` field whose target cell is not loaded is empty after the pass, and the generic write leaves an empty ref out: saving the border cell deletes the reference silently. `PersistentActorRef` fields keep their guid and are not affected. Owner call 21.

### 15.14 Owner calls

| # | Call | Default | Alternative and cost | Why the default |
|---|---|---|---|---|
| 1 | **Decided 2026-12-21 (owner): default.** Ownership between W01.7 and W02.20 (K2). W02.20.6 is defined as "Layout fixups by guid (format owned by the layout serializer), L5 amendment; layout as a save format for cooked bundles", done when "a layout dump loads into a fresh process with refs intact" (`acs-storage-exploration.md:268`). Owner call 5 and task 7 implement the fixups by guid, so **W01.7 takes W02.20.6's main deliverable** | W01.7 owns the pass, the hook and the layout fixup format; the guid table stays part 2's (W02.20.5). What remains of W02.20.6: layout as a save format for cooked bundles (a production `dumpLayout`/`loadLayout`/`resolveLayout` caller, ruling 47) and its done-when test in a fresh process, run against W01.7's format | W01.7 resolves structured refs only and layout refs keep loading empty until W02.20.6 writes the format and calls the same pass. Cost: no layout work here (task 7 drops), but two packages touch `ArchetypeLayout.inl.hpp` and the pass, and the issue's "structured and layout path alike" is not met by W01.7 | a mechanism lives where the concern lives: the load owns "after the load" and the serializer owns its fixup format (ruling 46), ACS owns identity |
| 2 | **Decided 2026-12-21 (owner): default**, with the soft-reference requirement in 15.15. Phase order and API: split mount into home and publish, resolve between (K1); new `Level::homeActor` (home only, `addActor` keeps its behaviour) and `Universe::publishActors(span<const ptr<Actor>>)`, which `commitLevel` reuses, called by the level load after the pass when the level has a universe | yes | keep `addActor` (home and register in one) and resolve after the whole commit loop. Cost: no new API; but for a level that already has a universe, components register with the scene while their refs are still empty, and a scene system that reads a ref at registration sees None | ruling 54 forbids references to volatile actors; scene registration is the universe's concern, as `commitLevel` already shows |
| 3 | **Decided 2026-12-21 (owner): trait as proposed; the list is reached through a forward declaration instead of the proposed sink interface.** API: structured types declare refs through a new trait `access::StructureRefs<T>` as `{name, member}` pairs (`Structure<T>` cannot hold them, 15.2); generic scheme code reads and pushes after `hydrate` and writes before `serialize`; `LoadContext` carries the list as an `nmpt<acs::PendingRefs>` to a type forward-declared in `Engine.Serialization` | yes | (a) each hand-written `hydrate` and `serialize` calls a push or write helper. Cost: no trait, but every type repeats the call and can forget it, and a forgotten write loses data silently. (b) a closed interface `PendingRefSink` in `Engine.Serialization` with one cast site. Cost: a base class and a review rule for the cast, and no gain, since the forward declaration builds (15.5) | `hydrate` stays hand-written and signature-stable (3.3); the name gives the record key and the location; `LoadContext` sits below ACS and `void*` is banned |
| 4 | **Decided 2026-12-21 (owner): default**, "structured saves are for robustness". Format: structured `ActorRef` saved as the target actor guid; `ComponentRef` as actor guid plus `ComponentGuid` (pooled) or entry key (archetype slot); record key = the `name` of call 3 | yes | the entry index instead of the entry key for slots. Cost: shorter records, but an index moves when the archetype's slots change, so old saves bind the wrong component without a warning | guids only in saved data (ruling 46); both names already exist in records; slot guids are not checked unique (15.6) |
| 5 | **Decided 2026-12-21 (owner): default** (the "types without refs keep their hash" part is replaced by call 22: every layout hash changes once); "currently we can break layout as we want". Format: a layout fixup carries the target actor guid and a component locator (owner call 14). The layout hash of a type **with** refs changes (`field_hash` mixes a fixup-format revision only when the ref count is non-zero), so old dumps of ref-bearing types are rejected and not migrated; a type without refs keeps its hash and its dumps. Acceptable because no production code dumps or loads layouts (F4), L5's amendment says "how a fixup names the component (entry index or other) is this serializer's format and may change with its revisions", ruling 46 says "The fixup format (entry index, offsets and the like) belongs to the layout serializer and may change with its revisions", L7 says "Layout data is derived, never migrated ... On mismatch the caller rebuilds from the structured source", and L8 says "a fixup names its ref field by ordinal" (kept) | yes | change every layout hash (mix the fixup size unconditionally). Cost: simpler rule, but every existing layout fixture moves, including types that gain nothing (`TestTankLayout`) | ends the interim of ruling 46; a dump that cannot hold the target guid cannot be resolved |
| 6 | **Decided 2026-12-21 (owner): default.** API: `ops.resolveLayout` is `nullptr` unless the archetype has assets or `archetype_needs_resolve_v`; it pushes ref entries; it no longer validates, and its precondition is a successful `loadLayout`, guarded by the caller; the `nullptr` test is a run-time check once per span | yes | keep the op always set and add a `bool loaded_` parameter that skips the second validation. Cost: no caller-side `nullptr` test, but every archetype keeps a resolve entry point and a call per span, against the owner constraint | owner constraint (compile-time no-op); removes F3 |
| 7 | **Decided 2026-12-21 (owner): default.** API and diagnostic: new `LoadContext::warnAt(ReadError, String path, Vector<String> notes)`; resolve-time path built from owner guid, holder and field name (`ref #<ordinal>` on the layout path); a note names the target guid and type | yes | store the record-path stack in each entry and reuse `warn`. Cost: no new API, but one path copy per ref for the life of the unit, and still no notes | the hydrate path stack is gone at resolve time; storing it per entry costs memory; `warn` has no notes |
| 8 | **Decided 2026-12-21 (owner): default**, "never guarantee lookups during hydrate". Rule: a `hydrate` never looks up an actor or component; checked in review | yes | allow lookups of targets already loaded. Cost: none to write, but order-dependent loads come back (#236) | #236 came from such a lookup |
| 9 | **Decided 2026-12-22 (owner): default.** Scope: asset guids stay resolved inline in structured `hydrate` | yes | move them into the pass. Cost: every asset-bearing type changes and gets entries, for no gain: assets are loaded before the unit | assets are not part of the unit and are loaded before it |
| 10 | **Closed 2026-12-21**: was the interim scan of `Registry::findHandle` | none needed | | the guid table is merged; `findHandle` is one hash lookup |
| 11 | **Decided 2026-12-22 (owner): default, for now.** Scope: a target outside the unit that is live resolves; one not yet loaded warns and refuses the save | yes | defer cross-unit misses without a warning. Cost: needs a list that outlives the unit (world partition call 4), not built | ruling 46 as worded; late targets are left for later (calls 4 and 19 seams) |
| 12 | **Decided 2026-12-22 (owner): default.** Scope: the root actor unit is a seam with no task until a production caller deserializes a root `ActorScheme` | yes | build the root unit now. Cost: one more boundary and tests with no caller | no production caller exists today (15.2); undo restore (15.15) would be the first |
| 13 | **Decided 2026-12-22 (owner): default.** Format and diagnostic: generic write of refs on save, next to every generic read (actor and component `FnSets` serialize, `serialize_entry`); a ref whose target is gone refuses the save through a generated `findDanglingRef` per class, called by `checkSaveAllowed` and by the layout dump caller (G7) | refuse | write "no reference" for a gone target, as `get()` already returns None. Cost: no check, no new op, but a dangling ref disappears from the file with no warning | a load that reads refs and a save that drops them lose data silently; a refused save keeps the decision with the user |
| 14 | **Decided 2026-12-22 (owner): default, for now.** Format: the layout fixup names a pooled component target by its `ComponentGuid` and an archetype target by entry index, with a locator kind: `{u32 slot; u32 field; Guid actor; u32 kind; u32 entry; Guid component}`, 48 bytes (G4) | locator | refuse: `dumpLayout` returns an error for a slot that refs a pooled component. Cost: 24-byte fixups and no pooled locator, but `dumpLayout` changes its signature and such a world cannot be cooked | no silent invalid-guid write; pooled targets exist in the same levels |
| 15 | **Decided 2026-12-22 (owner): default.** API: new `ArchetypeOps::findEntry` (`u32 (*)(StringView)`, `~0u` when not found) and `ActorClass::findEntry(StringView) -> Opt<u32>`, generated from `entry_key` (G3) | yes | resolve by walking the target's components and comparing a key built per component. Cost: no new API, but `entry_key` is compile-time only, so each compare needs a runtime key builder, which is the same new code without a name | the entry key is the structured locator (call 4) and needs one lookup |
| 16 | **Decided 2026-12-22 (owner): default**, "even though it might cause more problems due to missing ref resolving and coupling. But we can go more conservative at any time". Diagnostic: when `homeActor` returns `nullptr`, the owner's entries are skipped, refs into it miss and warn, and the level is marked (G9, F7) | yes | reject the whole level. Cost: all-or-nothing extends to home, but actors already homed must be destroyed again, and a full domain then loses the whole level instead of one actor | the actor is already destroyed; marking keeps the rest loaded and blocks a lossy save |
| 17 | **Decided 2026-12-22 (owner): default.** Diagnostic: the mistype note gives the actual and expected type as type-id hex (G5) | hex | a runtime class name: `MetaClass` gains a name from `refl::TypeName<T>`. Cost: readable notes, but a new member on every meta class in `Engine.Reflect`, outside this package | no runtime name exists (15.2); the hex is enough to find the type |
| 18 | **Decided 2026-12-22 (owner): default.** Diagnostic: an empty or invalid saved guid (or a missing key) means "no reference", with no warning and no mark | yes | warn when a key is present but its guid is invalid. Cost: catches a corrupt guid, but an empty ref must then be saved by omitting the key, and the read needs a second case | it is how an empty ref saves; a corrupt archive fails elsewhere (unknown keys, validation) |
| 19 | **Decided 2026-12-22 (owner): default.** Diagnostic: a load without a `LoadContext` pushes nothing and marks every actor that has a saved reference, so its save is refused | yes | the level creates a local `LoadContext` when none is given. Cost: refs resolve, but warnings are thrown away and the load keeps resolving silently | a contextless load cannot warn; marking keeps the reference from vanishing on the next save |
| 20 | **Decided 2026-12-22 (owner): default.** API: the pass is split. `resolvePending` binds and returns the unresolved entries; `reportUnresolved` warns and marks | yes | one function that also warns and marks. Cost: one name fewer, but a cell group would warn and mark for targets that arrive with a later group, against world partition call 27, so W40.2 would have to split it anyway | the level needs both in a row, the cell needs only the first until its last group |
| 21 | **Decided 2026-12-22 (owner): default, for now**; revisit in W40.4. Data loss (K4): what a cell save does with an ordinary `ActorRef` whose target cell is not loaded. Built in W40.2, not here | the cell keeps the returned entries while it is resident, and its save writes their saved target back for a field that is still empty | (a) refuse the save: nothing is lost, but every border cell with such a field is locked, which call 27 rejected. (b) allow cross-cell links only in `PersistentActorRef` fields and refuse the save that first creates another one: no kept list, but moving an actor over a border can make a valid level unsavable. Limit of the default: a field the user cleared on purpose, while its target was not loaded, comes back on the next load | keeps calls 13 and 27 both true |
| 22 | **Decided 2026-12-22 (owner): default, for now.** Layout identity: the guid is a member of `Actor`, but a dump streams only the component fields listed in `access::Layout<T>`, and `ops.construct` gives every slot a new guid. A fixup's target guid then finds nothing after a load in a fresh process. Built in task 7; the copy step comes with its first user | the dump stores each slot's actor guid and the load restores it (actor, and the owner guid its components hold). A copy step gives new guids and remaps fixups whose target is in the same dump; other targets stay. Cost: 16 bytes per slot, and every layout hash changes, which replaces the "types without refs keep their hash" part of call 5 | the caller keeps the guids beside the dump. Same remap and same bytes, but a caller can lose them or pair them wrongly | a copy needs the old guids for the remap either way, so leaving them out saves nothing; no production code reads or writes dumps yet |
| 23 | **Decided 2026-12-22 (owner): default, for now.** Data loss, extends call 21; built in W40.2: an `ActorRef` that was bound and whose target's cell then unloads. Call 13 would refuse the save, against world partition call 27 | when a cell unloads, resident cells record the target guid of their refs into it, and the cell save writes it back | (a) keep the saved target of every outward ref from the load. Cost: misses links made since the load. (b) refuse the save: call 27 rejected it | covers loaded and new links |

### 15.15 Left for later

- Editor: offer to clear the references to an actor when it is deleted, since a dangling reference refuses the save (call 13).
- **Soft references** (owner, 2026-12-21, with call 2): "we probably need "Soft" or "Virtual" references for objects that are in other domains/cells/parts of the universe and are not currently loaded", and it has to be checked how a game developer can force-load or force-request the target of such a reference. Its own design chunk, W40.4 ([storage-streaming work](../storage-streaming/work.md)). For W01.7: `StructureRefs` may later list a soft reference too; its guid is saved and loaded as it is, and it never enters the pending list or warns. The nearest existing piece is `PersistentActorRef` in the [world partition design](../storage-streaming/world-partition-design.md) 5.4.
- References across units that load later: other levels and packages, and the cell side of world partition calls 4, 19 and 27 (W40.2).
- The root actor unit (owner call 12).
- Layout as a save format for cooked bundles (what remains of W02.20.6, owner call 1).
- Editor undo and re-load. Ruling 55 says undo "relinks it by guid on restore (ruling 46)". That restore is a one-actor unit and can call the same pass; not designed here.
- Spreading hydrate over fibers (W03.4); the join point is named in 15.3.
- The text form (section 14); it reaches the pass through the same `hydrate`.
- Not verified: which thread runs `Module::start` and editor actions; test-only `hydrate` overloads; whether the forward declaration of call 3 builds with the engine's own bundles (a two-module test does, 15.5).

### 15.16 Refresh of 2026-12-21

Read against master `a45afed7e`; nothing was built or run.

- Identity part 2 is merged: guid lookup and 15.9 rewritten, call 10 and K3 closed, no scan and no gate on it.
- World partition call 27: the pass is split (call 20); K4 and call 21 are new.
- Found while refreshing: `bind` must reset the ref's epoch cache; `findDanglingRef` for archetypes has to go through `ArchetypeOps`, because no production archetype uses `addActorScheme<T>`; there is only a per-type `asset_count<T>()`, so task 6 folds it over the slot types.
- Checked: the camera, directional light, point light and hierarchy layouts declare no assets, so the `nullptr` expectation of 15.10 holds.
- Issue drafts, checked 2026-12-22: F2 filed as [#536](https://github.com/Heliogrim/Heliogrim-Engine/issues/536), F3 as [#535](https://github.com/Heliogrim/Heliogrim-Engine/issues/535), F7 combined into [#344](https://github.com/Heliogrim/Heliogrim-Engine/issues/344). F1 is fixed (the code list is generated and holds the SER codes). F6 is not a bug: no existing code warns after hydrate, and the pass marks explicitly (15.7).

**Review of 2026-12-22** (two independent reviewers, findings checked in the code, nothing built). Changed: the dangling check covers pooled components; `bind` never overwrites a set field; refs of a base class; `publishActors` skips `nullptr`; call 19 applies whenever no pending list is reachable, with or without a context; an archetype fixup carries the target class's `layoutHash()` in the unused component field, and a mismatch is `eNoComponent`; `findEntry` compares keys that are built at run time. New: calls 22 and 23.
