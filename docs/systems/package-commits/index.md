# Package commits

**Status**: implemented (Windows; merged 2026-11-28)
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) (`master`), 2026-12-05, for Overview, Quick start, Recipes, Reference and Performance (snippets from `CommitIntegrationTest.cpp`, `AsyncStorageTest.cpp`, `ActionPackageIntegration.cpp`, `SaveLevel.cpp`). How it works was written at [`7efe6d406`](https://github.com/Heliogrim/Heliogrim-Engine/commit/7efe6d40675ce23e24626a5c818d4bbce0f11f74) (`master`, [PR #268](https://github.com/Heliogrim/Heliogrim-Engine/pull/268)), 2026-11-28, and its links point there; between the two commits `Processor.cpp`, `ReplaceSequence.cpp`, `FileOps.cpp`, `CommitError.hpp`, `IoFileBlob.cpp` and `BlobPack.cpp` are unchanged, and `LfsSyncBlob.cpp` changed only in its constructor (see Limits).
**Modules**: `Engine.Storage.Package`, `Engine.Resource.Package`, `Engine.Resource.Blob`, `Engine.IO.Dispatcher`, `Engine.Storage.Boot`, `Engine.Storage.Action`, `Engine.Storage.System` (see the [module map](../../architecture/modules.md))
**Related**: [Storage](../storage/index.md), [storage design](../../topics/storage-streaming/storage-design.md) section 3 (3.7 is the planned format v2)

## Overview

**Use it** whenever a package file must change: adding, replacing or dropping archives through `StorageSystem::mutate` on a `PackageStorage` or an `ArchiveStorage`. You never call the commit yourself in engine code; the release of the package stage runs it and hands its `CommitError` back through `mutate`.

**Do not use it** for small, frequent writes (every commit rewrites the whole file, see [Performance](#performance)), for files that are not packages (write those with your own temp-and-rename, or put them in a package), or on Linux and macOS (every commit fails with `eUnsupportedVolume` today).

## Quick start

Create a package on a file and add one archive. Trimmed from [`CommitIntegrationTest.cpp` L67-92](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/CommitIntegrationTest.cpp#L67-L92) (`packageAt`, `bufferOf`, `link`):

```cpp
auto guid = Guid {};
GuidGenerate(guid);
auto file = _registry.insert(FileStorageDescriptor { FileUrl { "file+cache"sv, hg::fs::Path { path_ } } });
auto pack = _registry.insert(PackageStorageDescriptor { PackageUrl { clone(guid) }, ::hg::move(file) }).into<PackageStorage>();

auto buffer = BufferArchive {};
buffer.reserve(data_.size());
buffer.serializeBytes(const_cast<ptr<char>>(data_.data()), data_.size(), ArchiveStreamMode::eStore);
buffer.setType(ArchiveType::eRaw);

const auto result = _system.mutate(
	clone(pack),
	[&](_Inout_ ref<ReadWritePackage> rwp_) -> bool {
		auto& linked = rwp_.getLinker().add({ .type = ArchiveType::eUndefined, .guid = guid_ });
		linked.changes.emplace_back(resource::package::ArchiveDeltaAdd { .where = streamoff {}, .sizedData = buffer });
		return true;
	}
);
// result.has_value(): the package file now holds the archive; otherwise result.error().is<io::CommitError>()
```

The same test file runs every case twice, synchronously and over the IO thread (`INSTANTIATE_TEST_SUITE_P` with `Sync` / `Io`), so the snippet works on both paths. In the editor, take the system from `StorageModule::get()->getSystem()` and the package from `requestPackage` or `findArchive` instead of `registry.insert` ([Storage, recipes](../storage/index.md#recipes)).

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

## Concepts

- **Staged changes.** Inside the `mutate` callback you add `ArchiveDeltaAdd`, `ArchiveDeltaReplace` or `ArchiveDeltaDrop` entries to linked archives ([`ArchiveDelta.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Package/Linker/ArchiveDelta.hpp#L13-L24)). Nothing touches the file until the package stage is released after the callback returns. An archive mutation (`mutate` on an `ArchiveStorage`) stages the same way through its package.
- **One commit per `mutate`.** Release commits when the linker has changes or the blob is empty ([`BlobPack.cpp` L93](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Boot/Action/BlobPack.cpp#L93)). The callback's return value does not stop it.
- **Outcome.** Success, or a `CommitError` in the `mutate` error variant. Without `replaced` the old file is untouched and a retry is safe; with `replaced` (`eFlushFailed` after the swap) the new file is in place but not confirmed durable.
- **Ownership.** The caller keeps its dirty objects until success; the linker's change list is rebuilt from them on retry.
- **Locking and threading.** The package's primary file is held under the exclusive stack lock for the whole commit. On a fiber with the IO thread running, writes, flush and rename run on the IO thread and the fiber parks; the lock retry yields the fiber for up to about 2 s (`AsyncStorageTest.MutateAsyncRetriesLockOnFiber`). Without the IO thread the same steps block the calling thread.

```hg-diagram
stateDiagram-v2
    [*] --> Staged: mutate callback adds deltas
    Staged --> Committed: release, commit ok
    Staged --> Failed: CommitError, replaced = false
    Staged --> Swapped: eFlushFailed, replaced = true
    Failed --> Staged: rebuild deltas from dirty objects, retry
    Swapped --> Staged: next save rewrites the same content
    Committed --> [*]
```

## Recipes

### Replace an archive's bytes

A same-size replace stages an `ArchiveDeltaReplace` over the whole linked range. From [`CommitIntegrationTest.cpp` L94-106](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/CommitIntegrationTest.cpp#L94-L106):

```cpp
[[nodiscard]] auto rewrite(ref<const Arci<PackageStorage>> pack_, ref<const ArchiveGuid> guid_, StringView data_) {
	auto buffer = bufferOf(data_);
	return _system.mutate(
		clone(pack_),
		[&](_Inout_ ref<ReadWritePackage> rwp_) -> bool {
			auto linked = rwp_.getLinker()[guid_];
			linked->changes.emplace_back(
				resource::package::ArchiveDeltaReplace { .where = streamoff {}, .byteCount = linked->data.size, .withSizedData = buffer }
			);
			return true;
		}
	);
}
```

**Pitfall**: `buffer` is referenced by the delta until the commit has run, which is after the callback returns but before `mutate` returns; keep it alive for the whole call, as here, and never stage a delta over a temporary.

### Write an archive through its `ArchiveStorage`

The level save writes a whole archive with a serializer and logs the reason when the commit fails. From [`SaveLevel.cpp` L82-97](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Scene.Actions/SaveLevel.cpp#L82-L97):

```cpp
auto saved = ssys->mutate(
	std::move(dataArchive).value(),
	[&level_, serial](auto& archive_) {
		archive_.setType(engine::resource::ArchiveType::eSerializedStructure);
		auto structured = engine::serialization::StructuredArchive { archive_ };
		serial->serialize(level_, structured);
	}
);
if (not saved.has_value()) {
	IM_CORE_ERRORF(
		"Failed to save `{}`: {}.",
		levelAsset->getAssetName(),
		engine::storage::package::describeMutationFailure(saved.error())
	);
	return nullptr;
}
```

**Pitfall**: this caller only logs; the user sees no error yet (Limits). A caller that keeps state must leave its objects dirty on failure and retry later.

### Handle a locked package and retry

A file held open without share-delete by another process blocks the rename. After about 2 s of retries the commit returns `eLocked` (or `eAccessDenied`), the old bytes stay, and the next attempt succeeds once the lock is gone. From `CommitIntegration.LockedPackageReturnsCommitError` ([`CommitIntegrationTest.cpp` L146-160](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/CommitIntegrationTest.cpp#L146-L160)):

```cpp
const auto lock = ::CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
ASSERT_NE(lock, INVALID_HANDLE_VALUE);
auto failed = rewrite(pack, _guid, "new"sv);
::CloseHandle(lock);

ASSERT_FALSE(failed.has_value());
ASSERT_TRUE(failed.error().is<io::CommitError>());
const auto& error = failed.error().as<io::CommitError>();
EXPECT_TRUE(error.kind == io::CommitError::Kind::eLocked || error.kind == io::CommitError::Kind::eAccessDenied);
EXPECT_FALSE(error.path.empty());
EXPECT_EQ(fileBytes(path), before);
EXPECT_EQ(read(pack, _guid), "old");

ASSERT_TRUE(rewrite(pack, _guid, "new"sv).has_value());
```

**Pitfall**: decide on `error.scope()`. `eFile` kinds (locked, access denied, read-only, damaged source) can succeed later or elsewhere; `eVolume` kinds (disk full, device error, flush failed, unsupported volume) will not get better by retrying the same file at once. Retry with a new `mutate` that rebuilds its deltas; the failed one left the linker unchanged.

### Commit on a fiber without blocking a worker

`mutateAsync` runs the same mutation as a scheduler task; a lock retry yields the fiber instead of sleeping. From `AsyncStorageTest.MutateAsyncRetriesLockOnFiber` ([`AsyncStorageTest.cpp` L423-430](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/AsyncStorageTest.cpp#L423-L430)), where a second thread releases the lock after 150 ms:

```cpp
const auto start = std::chrono::steady_clock::now();
const auto result = await(rewriteAsync(_system, _pack, _guidA, buffer));
const auto elapsed = std::chrono::steady_clock::now() - start;
releaser.join();

ASSERT_TRUE(result.has_value());
EXPECT_GE(elapsed, std::chrono::milliseconds { 100 });
EXPECT_EQ(readArchive(_guidA), newBytes);
```

**Pitfall**: readers of the same package wait for the whole commit, retries included. Do not commit large packages from a path that other fibers read on a deadline.

### Build a package in memory

Tests, boot and tools can commit straight into a memory blob without the storage system's package stage: open a `ReadWritePackage` over the blob and call `commit_package_changes`. From `MutationIntegrationFixture.RequestPackageRecoversSealedPackage` ([`ActionPackageIntegration.cpp` L386-398](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/ActionPackageIntegration.cpp#L386-L398)):

```cpp
const auto written = _system.mutate(
	clone(memory),
	[&archiveGuid](_In_ ref<Blob> blob_) {
		auto package = ::hg::engine::storage::package::make_read_write_package(blob_);
		auto data = BufferArchive {};
		auto payload = StringView { "recover me" };
		data.serializeBytes(const_cast<char*>(payload.data()), payload.size(), ArchiveStreamMode::eStore);
		data.setType(ArchiveType::eRaw);
		auto& linked = package.getLinker().add({ .type = ArchiveType::eUndefined, .guid = archiveGuid });
		linked.changes.emplace_back(::hg::engine::resource::package::ArchiveDeltaAdd { .where = streamoff {}, .sizedData = data });
		return ::hg::engine::storage::package::commit_package_changes(package).has_value();
	}
);
```

**Pitfall**: a memory blob has a fixed span; an image larger than it fails with `eDiskFull` (`MemoryPackageOutgrowingSpanFailsWithDiskFull`). In engine code, commit file packages through `mutate`; the package stage reopens and invalidates what a swap spends.

## Reference

| API | What it does | Source at `f4ed2f8db` |
|-----|--------------|------------------------|
| `StorageSystem::mutate(Arci<PackageStorage>, fn)` | stage deltas on a `ReadWritePackage`, commit on release | [`StorageSystem.hpp` L337](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L337) |
| `StorageSystem::mutate(Arci<ArchiveStorage>, fn)` | write one archive through an `Archive`, commit on release | [L368](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L368) |
| `StorageSystem::mutateAsync(...)` | the same on a scheduler task | [L347](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L347), [L378](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L378) |
| `ArchiveDeltaAdd`, `ArchiveDeltaDrop`, `ArchiveDeltaReplace` | the staged changes | [`ArchiveDelta.hpp` L13-24](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Package/Linker/ArchiveDelta.hpp#L13-L24) |
| `package::commit_package_changes(package, stats)` | the commit itself; `CommitStats` gives old size, new size, bytes written | [`Processor.hpp` L14-35](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Package/Processor.hpp#L14-L35) |
| `package::make_read_write_package(blob)` | a `ReadWritePackage` over a blob, for direct commits | [`Factory.hpp` L24](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Package/Factory.hpp#L24) |
| `io::CommitError` (`kind`, `path`, `osError`, `bytesNeeded`, `retriedMs`, `replaced`, `scope()`), `io::kindName` | the failure | [`CommitError.hpp` L24-56](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.IO.Dispatcher/CommitError.hpp#L24-L56) |
| `package::describe(error)`, `package::describeMutationFailure(error)`, `package::toDiagnostic(error, blob)` | log text and the `STO0004`-style diagnostic | [`PackageError.hpp` L26-41](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Package/PackageError.hpp#L26-L41) |
| `resource::forceByNameReplace` | test switch for the by-name fallback | [`ReplaceSequence.hpp` L22](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/File/ReplaceSequence.hpp#L22) |

Constants are under [Configuration](#configuration).

## Performance

Every commit writes the whole package. Measured with `PackageBench.DISABLED_CommitReplaceLoop` (see Changing it for how to run it): RelWithDebInfo, 100 MiB package, one 64 KiB archive replaced, flushed: median 536 ms, p90 629 ms (30 s loop, 44 rounds; ReFS on a SATA SSD, Ryzen 9 5900X). That is the same number as under Limits; no other commit timings exist.

```hg-diagram
flowchart LR
    C["commit cost"] --> W["write new size bytes<br/>(copy unchanged, 1 MiB windows)"]
    C --> R["read old bytes to copy<br/>and check the old crc"]
    C --> FL["two flushes<br/>temp, then target"]
```

- Cost grows with the package size, not the change size. Batch all changes to one package into one `mutate`, and keep frequently saved data in small packages.
- To measure a new case, set `HG_COMMIT_BENCH_DIR` to a directory on the drive under test and run the two `PackageBench` tests on RelWithDebInfo. Not measured: NVMe, NTFS, packages above 100 MiB, commits under reader load. Format v2 (W03.10) is meant to make the cost O(change).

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
- **Unopenable path.** [#267](https://github.com/Heliogrim/Heliogrim-Engine/issues/267): `LfsSyncBlob` aborted on a path it cannot open at `7efe6d406`. Fixed in code by `3d6939f8e` (on `master` at `f4ed2f8db`): the blob reports `size() == -1` and error 6 on every call, and the file stage fails with `AccessError` (`LfsSyncBlobOpen.UnopenablePathReportsInsteadOfAborting`). Whether #267 is closed was not checked.
- **By-name fallback** (FAT, exFAT, some SMB) is only tested on NTFS through `forceByNameReplace`. Not run: real FAT/SMB volumes, antivirus locks, real power loss, the editor save and reload.
- Not in this change: a user-facing save error in the editor, and the cook's failure policy (design 3.9).

## As built (W03.10)

Package format v2, PR [#394](https://github.com/Heliogrim/Heliogrim-Engine/pull/394) (merged as b0a63de74), issue [#269](https://github.com/Heliogrim/Heliogrim-Engine/issues/269). Design: [storage design 3.7](../../topics/storage-streaming/storage-design.md).

**Layout**

- Slot A at 0, slot B at 4096, content base at 8192.
- Each slot is a `PackageHeader`, then `sequence`, `liveBytes`, `indexCrc32`, `parentCrc32`, `signatureOffset` and `signatureSize` (written 0/0), and the slot's own `crc32` last.
- `IndexedV2` entries are 48 B, with a per-archive crc, offset and size.
- `header.indexOffset` is absolute. Archive offsets are relative to 8192.

**Commit**

- Append the changed archives and the new index at the end of the file, flush, write the inactive slot, flush.
- A commit with no changes writes nothing.

**Compaction**

- A full replace runs when `dead * 2 > live` after the commit.
- `compact_package` forces it. Its cook, export and profiling callers are deferred to W53.3.

**Open and verify**

- Open takes the newest slot whose crc is valid. If its index is bad (index crc or ranges), it falls back to the older valid slot and warns `STO0006`.
- The verify pass uses the same slot selection (`selectActiveSlot`).
- Crc checks run at open (slots and index), in `verify_package_archives`, during compaction and replace copies, and over the old ranges an append copies. Ordinary reads do no crc check.
- The index is capped at 256 MiB on load. The cap applies to v1 as well.

**Versions and unknown types**

- v1 still opens, and the first commit writes v2. A version above 2 is reported as `package-newer`.
- An unknown archive type: the package opens, that asset is unavailable (`STO0005`), and every commit is refused with `CommitError::eRefused` (`SER0013`).

**Known limits**

- A blob of unknown size makes every acquire fail with "out of range". This is safe, but the message is misleading.
- Meta and compression bytes carry no crc.
- The index is parsed twice at open.

**Bench** (RelWithDebInfo, Ryzen 9 5900X, WD SATA SSD, ReFS): a small change to a 2 GB package appends in 4.73 ms and writes 67 KB. Forced compaction takes 11.38 s and writes 2.08 GB.

**Fuzzing**: a gtest fallback, `PackageFuzz.OpenCommitVerifyMutations` (200k iterations). The standalone target crashes clang-cl 22.1.3. There is no sanitizer evidence yet ([#266](https://github.com/Heliogrim/Heliogrim-Engine/issues/266)).

## Changing it

- Start in `commitInto` (`Processor.cpp`) for layout and planning, and in `runReplaceSteps` (`ReplaceSequence.cpp`) for flush, rename and retry. Platform calls are in `FileOps.cpp`; a new error kind goes into `CommitError.hpp` and `commitKindOf`.
- A new blob type implements `beginReplace` and `finishReplace` and should reuse `runReplaceSteps`.
- Tests: [`CommitTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/7efe6d40675ce23e24626a5c818d4bbce0f11f74/src/Engine.Storage.Package.Test/CommitTest.cpp) (package commit and failure injection), `BlobReplaceTest.cpp` and `CommitIntegrationTest.cpp` in `Engine.Storage.Test`.
- Bench, both disabled by default: `PackageBench.DISABLED_CommitReplaceOneArchive` and `PackageBench.DISABLED_CommitReplaceLoop` in `CommitTest.cpp`. Set `HG_COMMIT_BENCH_DIR` to a directory on the drive under test and `HG_COMMIT_BENCH_SECONDS` (default 30) for the loop. Run them on RelWithDebInfo, not Debug.
- Anything that changes the byte layout is a format bump: see storage design 3.7 and the `PackageVersion` rules.
