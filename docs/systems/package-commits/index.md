# Package commits

**Status**: implemented (Windows; merged 2026-11-28)
**Verified against**: engine commit [`7efe6d406`](https://github.com/Heliogrim/Heliogrim-Engine/commit/7efe6d40675ce23e24626a5c818d4bbce0f11f74) (`master`, [PR #268](https://github.com/Heliogrim/Heliogrim-Engine/pull/268)), 2026-11-28
**Modules**: `Engine.Storage.Package`, `Engine.Resource.Package`, `Engine.Resource.Blob`, `Engine.IO.Dispatcher`, `Engine.Storage.Boot`, `Engine.Storage.Action`, `Engine.Storage.System` (see the [module map](../../architecture/modules.md))
**Related**: [Storage](../storage/index.md), [storage design](../../topics/storage-streaming/storage-design.md) section 3 (3.7 is the planned format v2)

## Purpose

A package is one file that holds many archives. A commit writes pending archive changes (add, replace, drop) back to that file. The commit is all-or-nothing: after a failure, a kill or a power loss the next open sees the old package or the new one.

A failed commit never asserts. It returns a `CommitError` to whoever asked for the save. The commit does not protect against filesystem damage, keep backups, or write in place. It rewrites the whole file every time (see Limits).

## Where it sits

```hg-diagram
flowchart LR
    E["Editor save / cook<br/>owns the dirty objects"] -->|StorageSystem::mutate| S["ExtendedStorageSystem<br/>stack lock, cache invalidation"]
    S -->|release| B["BlobPack release<br/>Engine.Storage.Boot"]
    B -->|commit_package_changes| P["Processor<br/>Engine.Storage.Package"]
    P -->|beginReplace / finishReplace| K["Blob<br/>LfsSyncBlob, IoFileBlob, ByteSpanBlob"]
    K -->|temp, flush, rename| F["FileOps<br/>Engine.IO.Dispatcher"]
    F --> D[("package file")]
```

The caller keeps its edited objects as the source of truth until the commit returns success. The change list in the linker is derived from them at save time, so a failed commit can be dropped and rebuilt on retry.

## How it works

### Package file layout (format v1)

Types: [`PackageHeader`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Resource.Package/Header/PackageHeader.hpp), [`Indexed`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Resource.Package/Linker/Indexed.hpp), [`PackageFooter`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Resource.Package/Footer/PackageFooter.hpp). All three are `pack(1)`.

```hg-diagram
flowchart TB
    subgraph FILE["package file, offsets grow downwards"]
        direction TB
        H["Header, 0x64 bytes at offset 0<br/>magic, version, guid, compression<br/>packageSize, indexOffset/Size<br/>metaOffset/Size, compDataOffset/Size"]
        A["Archive data (content region)<br/>archive 1, archive 2, ...<br/>at 0x64 + data.offset"]
        I["Linker index at header.indexOffset<br/>one Indexed per archive, 32 bytes:<br/>data.offset, data.size, type, guid"]
        T["Tail, copied verbatim<br/>meta, compression data"]
        FT["Footer, 0x18 bytes<br/>crc32 (8 bytes), reserved, magic"]
        H --> A --> I --> T --> FT
    end
    I -. "offset, size" .-> A
    H -. "indexOffset, indexSize" .-> I
    H -. "metaOffset, compDataOffset" .-> T
    FT -. "crc32 covers header .. tail" .-> H
```

- `packageSize` is the byte count between the header and the footer. The footer starts at `sizeof(PackageHeader) + packageSize`.
- Archive offsets in the index are relative to the end of the header.
- The footer crc32 covers every byte before the footer. It is stored as the byte-swapped u32 widened to u64 (`readChecksum` in [`Load.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Storage.Package/Load.cpp)).
- Open reads header, linker and footer, then verifies the crc. A mismatch is `package-checksum`, a structural fault is `package-malformed`, a newer version is `package-newer` ([`PackageError.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Storage.Package/PackageError.cpp)).

### Commit sequence

[`commit_package_changes`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Storage.Package/Processor.cpp) runs when the linker has changes or the blob is empty (a new package). It has three phases:

1. **Plan.** Validate the old layout (index and footer inside the file, archive ranges inside the content region), compute every archive's new offset and size from its deltas, build the new index and the new header. Nothing is written and the linker is not touched. A violation is `eDamagedSource`.
2. **Stream.** `blob.beginReplace(newSize)`, then write header, each archive (unchanged ranges copied from the old file in windows of at most 1 MiB, changed ones serialized from their deltas), index, tail, footer. The new crc32 is computed while writing. The old crc32 is checked while copying when the copied ranges are in file order, otherwise by a separate read of the old file first. A mismatch is `eDamagedSource`.
3. **Swap and apply.** `blob.finishReplace(replacement)`. Only then are header, footer and linker updated and the deltas cleared. If the swap happened but the final flush failed (`replaced` is set), the state is applied too, because the new file is the package now.

```hg-diagram
sequenceDiagram
    participant C as Caller
    participant M as StorageSystem::mutate
    participant R as BlobPack release
    participant P as commit_package_changes
    participant B as Blob (file)
    participant S as runReplaceSteps
    participant FS as Filesystem

    C->>M: mutate package, apply changes to linker
    M->>M: drop cached query stacks, hold exclusive stack lock
    M->>R: release stages, first error wins
    R->>P: commit_package_changes
    P->>P: plan layout, validate old package
    P->>B: beginReplace(newSize)
    B->>FS: free space check, sweep stale temps
    B->>FS: create temp sibling (CREATE_NEW, share read and delete)
    B-->>P: temp blob
    P->>B: write header, archives, index, tail, footer to temp
    P->>B: finishReplace(temp)
    B->>S: runReplaceSteps
    S->>FS: flushTemp
    S->>FS: renameTemp over target (by handle, POSIX semantics)
    loop sharing violation, lock violation, access denied
        S->>S: back off 100, 200, 400, 600, 700 ms
        S->>FS: renameTemp again
    end
    alt rename not supported on this volume
        S->>FS: close handles, MoveFileExW by name
    end
    S->>FS: flushTarget (by handle, or reopen by name)
    S-->>B: ok, or CommitError
    B-->>P: result (file blob is spent after a swap)
    P-->>R: apply header, footer, linker on success
    R->>R: log one line, invalidate object store
    R-->>M: Result of CommitError
    M-->>C: Result of CommitError
```

Facts behind the diagram, with the source:

| Step | What it does | Source |
|------|--------------|--------|
| Space check | `std::filesystem::space` on the parent directory. Needs the new size plus `max(1 MiB, size / 64)`, else `eDiskFull` with `bytesNeeded`. | [`ReplaceSequence.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Resource.Blob/File/ReplaceSequence.cpp) |
| Temp file | `<package>.<8 hex>.hgtmp` next to the package, `CREATE_NEW`, share read and delete, opened with `DELETE` so the handle can rename itself. Up to 8 name tries. Stale temps of the same package are swept first (only an exclusive open deletes one). | [`FileOps.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.IO.Dispatcher/FileOps.cpp) |
| Rename | `SetFileInformationByHandle(FileRenameInfoEx)` with `REPLACE_IF_EXISTS` and `POSIX_SEMANTICS`. | `FileOps.cpp` |
| Retry | On error 32, 33 or 5 wait 100, 200, 400, 600, 700 ms (about 2 s) and rename again. A target with the read-only attribute fails at once as `eReadOnly`. | `ReplaceSequence.cpp` |
| Fallback | On error 87 or 50 the temp and target handles are closed and `MoveFileExW(REPLACE_EXISTING \| WRITE_THROUGH)` runs once. | `ReplaceSequence.cpp`, `FileOps.cpp` |
| Flush | The temp is flushed before the rename, the target after it. A failed flush is never retried. | `ReplaceSequence.cpp` |

`LfsSyncBlob` ([`LfsSyncBlob.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Resource.Blob/File/LfsSyncBlob.cpp)) and `IoFileBlob` ([`IoFileBlob.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Resource.Blob/File/IoFileBlob.cpp)) both fill a `ReplaceSteps` and call `runReplaceSteps`. `ByteSpanBlob` (memory packages, tests and boot) returns a heap blob from `beginReplace` and copies the finished image into its borrowed span in `finishReplace`; an image larger than the span is `eDiskFull`.

After a swap a file blob is spent: its handle is released and its reads, writes and further replaces fail. A caller reopens the package by path. `releaseStaticPackMutation` invalidates the object store right after the commit, so the next mutation does reopen it.

### Failure states

[`CommitError`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.IO.Dispatcher/CommitError.hpp) carries `kind`, `path`, `osError`, `bytesNeeded` (disk full), `retriedMs` and `replaced`. `scope()` is `eVolume` for `eDiskFull`, `eDeviceError`, `eFlushFailed` and `eUnsupportedVolume`, else `eFile`.

| Kind | Typical cause |
|------|---------------|
| `eDiskFull` | space check, or a write failed with error 112 or 39 |
| `eLocked` | rename still blocked (32, 33) after the retries |
| `eAccessDenied` | rename still denied (5) after the retries |
| `eReadOnly` | read-only attribute, write protect (19), or a blob opened read-only |
| `eUnsupportedVolume` | by-name fallback failed, error 50 on the temp, or any non-Windows build |
| `eDamagedSource` | old package fails validation or its crc, or a delta cannot be applied |
| `eDeviceError` | error 23 or 1117, a short write without OS error, or out of memory (osError 8) |
| `eFlushFailed` | flush of the temp or the target failed |
| `eUnknown` | anything else |

```hg-diagram
flowchart TD
    S["commit_package_changes"] --> PL{"plan, space check,<br/>temp create, writes, flush temp"}
    PL -->|fails| E1["CommitError, replaced = false<br/>temp removed on drop<br/>old package untouched, linker unchanged, retry allowed"]
    PL -->|ok| RN{"rename or by-name replace"}
    RN -->|fails| E1
    RN -->|ok| SW["swapped: the new file is the package"]
    SW --> FL{"flush target"}
    FL -->|ok| OK["success: header, footer, linker updated"]
    FL -->|fails| E2["eFlushFailed, replaced = true<br/>new package is in place, durability unknown<br/>state is applied, caller must treat the save as failed and keep its objects dirty"]
```

- Without `replaced`, the old package stays openable and the linker is unchanged, so the caller may retry.
- With `replaced`, a retry rewrites the same content.
- `Mutation::release` releases every stage even after a failure and returns the first error. `ExtendedStorageSystem` turns it into the `Unexpected` of `mutate`.
- Callers: the editor level save (`SaveLevel.cpp`, `UniverseInit.cpp`) logs `describeMutationFailure(error)` and returns without a level. There is no user-facing toast yet.

### Platform and volume decision

```hg-diagram
flowchart TD
    A["finishReplace"] --> W{"Windows build?"}
    W -->|no| X["eUnsupportedVolume<br/>beginReplace and finishReplace fail closed<br/>old file intact"]
    W -->|yes| R["rename by handle<br/>POSIX semantics"]
    R -->|ok| FH["flush by handle"]
    R -->|32, 33, 5| RT["retry up to about 2 s"]
    RT -->|still blocked| LK["eLocked or eAccessDenied"]
    RT -->|ok| FH
    R -->|87 or 50| MV["close handles,<br/>MoveFileExW by name, once"]
    MV -->|ok| FN["flush by reopening the target by name"]
    MV -->|fails| UV["eUnsupportedVolume, old file intact"]
    R -->|other error| OT["kind from the OS error"]
```

NTFS and ReFS take the by-handle path. FAT, exFAT and some network shares reject POSIX semantics and take the by-name path, which is not crash-safe in the same way. Only NTFS and ReFS are tested. The test switch `forceByNameReplace` ([`ReplaceSequence.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Resource.Blob/File/ReplaceSequence.hpp), false in production) makes the first rename report error 50, so the fallback runs on any volume.

## Configuration

There are no settings. The constants live in code:

| Value | Where |
|-------|-------|
| copy window 1 MiB | `Processor.cpp` |
| space margin `max(1 MiB, size / 64)` | `ReplaceSequence.cpp` |
| retry waits 100, 200, 400, 600, 700 ms | `ReplaceSequence.cpp` |
| temp name tries 8, suffix `.hgtmp` | `FileOps.cpp` |

## Debugging

- Each commit logs one line from `releaseStaticPackMutation` ([`BlobPack.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Storage.Boot/Action/BlobPack.cpp)): "Package commit NAME: old -> new bytes, written, ms." On failure it is an error line with the kind name (`disk-full`, `locked`, `access-denied`, `read-only`, `unsupported-volume`, `damaged-source`, `device-error`, `flush-failed`, `unknown`).
- A leftover `<package>.<8 hex>.hgtmp` file is a temp from a killed commit. The next commit on that package removes it.
- `locked` after about 2 s usually means another process holds the file without share-delete (scanner, indexer). The error does not name the process yet.
- `damaged-source` means the old package failed its crc or structure checks before the swap. The file is untouched.
- Open failures are diagnostics named `package-checksum`, `package-newer` and `package-malformed`.

## Limits and known issues

- **Whole-file rewrite.** Every commit writes the full package. RelWithDebInfo, 100 MiB package, one 64 KiB archive replaced, flushed: median 536 ms (p90 629 ms; 30 s loop, 44 rounds; ReFS on a SATA SSD, Ryzen 9 5900X). Format v2 makes the commit O(change): [storage design 3.7](../../topics/storage-streaming/storage-design.md) (work chunk W03.10, planned).
- **Windows only.** Linux and macOS stubs fail closed with `eUnsupportedVolume`; the POSIX implementation is W03.14.
- **No lock owners.** The error has no process list; that is W03.13 (design 3.5).
- **Lock retry.** About 2 s. A fiber yields in a loop until the deadline, since the scheduler has no timed park yet; a plain thread sleeps.
- **Stack lock.** The exclusive lock on the package is held for the whole commit, retries included. Queries on that package wait.
- **No sanitizer or fuzz evidence.** Design 3.8a is not met: [#266](https://github.com/Heliogrim/Heliogrim-Engine/issues/266) (`Integral128` specializes std traits, so the fuzz targets do not build under MSVC STL 14.52).
- **Unopenable path.** [#267](https://github.com/Heliogrim/Heliogrim-Engine/issues/267): `LfsSyncBlob` aborts on a path it cannot open.
- **By-name fallback** (FAT, exFAT, some SMB) is only tested on NTFS through `forceByNameReplace`. Not run: real FAT/SMB volumes, antivirus locks, real power loss, the editor save and reload.
- Not in this change: a user-facing save error in the editor, and the cook's failure policy (design 3.9).

## Changing it

- Start in `commitInto` (`Processor.cpp`) for layout and planning, and in `runReplaceSteps` (`ReplaceSequence.cpp`) for flush, rename and retry. Platform calls are in `FileOps.cpp`; a new error kind goes into `CommitError.hpp` and `commitKindOf`.
- A new blob type implements `beginReplace` and `finishReplace` and should reuse `runReplaceSteps`.
- Tests: [`CommitTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Storage.Package.Test/CommitTest.cpp) (package commit and failure injection), `BlobReplaceTest.cpp` and `CommitIntegrationTest.cpp` in `Engine.Storage.Test`.
- Bench, both disabled by default: `PackageBench.DISABLED_CommitReplaceOneArchive` and `PackageBench.DISABLED_CommitReplaceLoop` in `CommitTest.cpp`. Set `HG_COMMIT_BENCH_DIR` to a directory on the drive under test and `HG_COMMIT_BENCH_SECONDS` (default 30) for the loop. Run them on RelWithDebInfo, not Debug.
- Anything that changes the byte layout is a format bump: see storage design 3.7 and the `PackageVersion` rules.
