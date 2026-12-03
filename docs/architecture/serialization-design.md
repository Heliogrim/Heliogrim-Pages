# Serialisation: Schema Evolution and Robust Records (Design)

**Status**: design, draft 2026-11-20, revision 3. Revision 2 followed the owner review of the same day; revision 3 follows an independent review against the code (Fable 5.2), which found 6 blockers and 8 majors, all folded in. Work chunk [W01.1](../plan/work/serialization-and-reflection.md) (issue [#83](https://github.com/Heliogrim/Heliogrim-Engine/issues/83), system S01). Implementation is W01.2. The dense encoding (W01.3) and the canonical text form (W01.4) extend this page later.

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
- `version <= 1` (higher: `package-newer`);
- every `{offset, size}` pair in the header lies inside the blob, and their sums do not overflow;
- `indexSize % 32 == 0`;
- every index entry lies inside the content range;
- archive guids are unique (today an `assertrt`);
- `preload` and the tail resize only to validated sizes.

Any violation is `package-malformed`, with `ByteOffset`. The CRC is then verified (`package-checksum`).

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

Aligned with the [diagnostics design](diagnostics-design.md):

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
