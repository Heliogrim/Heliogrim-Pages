# Storage

**Status**: <span class="hg-status accepted">implemented</span> for synchronous reads and writes, and since PR [#180](https://github.com/Heliogrim/Heliogrim-Engine/pull/180) (merged into `feat/wip` 2026-11-16, `eb5a2cb1`) for async reads and writes on an IOCP thread (Windows). Overview, Quick start, Concepts, Recipes, Reference, Performance, Pitfalls and Limits cover both paths at `f4ed2f8db`; the async design and its as-built notes are in [storage design](../../topics/storage-streaming/storage-design.md) 2.11.
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) (`master`), 2026-12-05: the public API in `StorageSystem.hpp`, `StorageModule`, `ReadText`, `LfsBlob.cpp`, `LfsSyncBlob.cpp`, `ExtendedStorageSystem.cpp`, `StorageSystem.cpp`, the registry lookups, `AssetInit.cpp`, the shader reader, and every snippet in the new sections (taken from `AsyncStorageTest.cpp`, `CommitIntegrationTest.cpp`, `ShaderReadTest.cpp`, `AssetInit.cpp`, `StorageModule.cpp`). The How it works walkthrough was written at [`a7252c7f`](https://github.com/Heliogrim/Heliogrim-Engine/tree/a7252c7f1d4b86b25784025fa1cfabc633134350) (2026-11-16); its links still point there, and the lines found wrong at `f4ed2f8db` are corrected in place.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Storage` (module, owns the `IoSystem`), `Engine.Storage.Registry` (URLs, storages, repositories, providers), `Engine.Storage.System` (`StorageSystem`, request and query API), `Engine.Storage.Action` (actions, guards, stack cache), `Engine.Storage.Boot` (the resolvers that open blobs, packages and archives), `Engine.Storage.Package` (package read, write and commit), `Engine.IO.Dispatcher` (`IoSystem`, the IO thread, IOCP and blocking backends), with `Engine.Resource.Blob`, `Engine.Resource.Package` and `Engine.Resource.Archive` as the data types.
**Related**: [storage design](../../topics/storage-streaming/storage-design.md) (sections 1.9 and 2.11 are the as-built notes), [storage exploration](../../topics/storage-streaming/storage-exploration.md), [storage work page](../../topics/storage-streaming/work.md), PRs [#169](https://github.com/Heliogrim/Heliogrim-Engine/pull/169) (stack cache, merged) and [#180](https://github.com/Heliogrim/Heliogrim-Engine/pull/180) (async IOCP path, merged), issues [#24](https://github.com/Heliogrim/Heliogrim-Engine/issues/24) and [#166](https://github.com/Heliogrim/Heliogrim-Engine/issues/166).

## Overview

**Use it** for every engine read or write of a file, a memory block, a package or an archive: asset indexing, resource loaders, shader text, level load and save, cooking. It gives you one addressing scheme (URLs), shared opened state (a stack cache), reader/writer ordering per file, reads that park a fiber instead of blocking a worker, and crash-safe package commits.

**Do not use it** for:

- bulk GPU-bound data that should be paged (micropolygon pages, large textures): that is the residency and streaming work ([storage design](../../topics/storage-streaming/storage-design.md) 2.5, "Bulk binary data never goes through this path");
- files outside the configured roots that the engine never registers (logs, crash dumps, tool output): plain `std::filesystem` is fine there;
- calls from an affine thread (platform, IO, audio): post the work to a fiber instead (see [Concepts](#threading-and-what-parks));
- the game runtime today: `GameEngine` never calls `StorageModule::setup` (see [Limits](#limits-and-known-issues)).

```hg-diagram
flowchart LR
    C["Caller<br/>fiber or plain thread"] -->|"request*, query, mutate,<br/>queryAsync, mutateAsync"| S["StorageSystem"]
    S --> K[("StackCache<br/>cached blob + package stages")]
    K -->|IO running| IB["IoFileBlob<br/>one park per read or write"]
    K -->|IO stopped or absent| LB["LfsSyncBlob<br/>blocks the caller"]
    K -->|mem| MB["ByteSpanBlob"]
    IB --> IO["IoSystem<br/>IO thread, IOCP"]
    IO --> F[("files")]
    LB --> F
    S -->|package mutation release| PC["Package commit<br/>temp, flush, rename"]
    PC --> F
```

## Purpose

Every byte the engine reads from or writes to a file, a memory block, a package or an archive goes through one system. A caller names a location as a URL, gets an `IStorage` object for it, and then runs a callback against the typed resource behind it: a `Blob`, a `ReadonlyPackage`, a `StorageReadonlyArchive` and so on. The system opens what is needed underneath (file, then package, then archive), keeps the parts that are safe to share in a cache, and orders readers against writers per underlying file or memory block.

What it does not do at `f4ed2f8db`: byte caching across queries, memory budgets, file watching, or streaming. Reads and writes on a local file run on the IO thread while it runs, and park the calling fiber; `queryAsync` and `mutateAsync` run the call as a scheduler task and return a `Future`. See [Limits](#limits-and-known-issues).

## Where it sits

```hg-diagram
flowchart LR
    BOOT["Editor.Boot<br/>initStorage: repositories per config path"]
    ASSET["Asset indexing<br/>(Editor.Boot/AssetInit)"]
    LOAD["Resource loaders<br/>(SourceLoader, transformers)"]
    SHADER["read_shader_file<br/>(Render.Subpass)"]
    LEVEL["Level load / save<br/>(Editor.Scene.Actions)"]
    SYS["StorageSystem<br/>request*, query, mutate"]
    REG["StorageRegistry<br/>URL to IStorage"]
    RES["StorageActionResolver<br/>type chain to action factory"]
    CACHE[("StackCache<br/>resolved stages + per-primary locks")]
    DATA["Blob / Package / Archive<br/>(Engine.Resource.*)"]
    BOOT --> REG
    ASSET --> SYS
    LOAD --> SYS
    SHADER --> SYS
    LEVEL --> SYS
    SYS --> REG
    SYS --> RES
    SYS --> CACHE
    CACHE --> DATA
```

`StorageModule` ([`Engine.Storage/StorageModule.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage/StorageModule.cpp)) owns the registry, the resolver, the system and (since #180) the `IoSystem`. `setup` registers the memory and package providers, installs the resolvers, applies the IO limits from the config, starts the IO thread and hands it to the system with `setIo` ([`StorageModule.cpp` L24-42 at `f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage/StorageModule.cpp#L24-L42)). File repositories are not part of `setup`: the editor adds them in `editor::boot::initStorage` ([`Editor.Boot/Boot/StorageInit.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Editor.Boot/Boot/StorageInit.cpp)) from the config paths. `GameEngine` constructs the module but never calls `setup`, so the game runtime has no working storage today.

## Quick start

Set up a registry, a resolver and a system over one cache repository with the IO thread running, then read a file. Trimmed and joined, with the three lower-case `//` comments added, from the `AsyncStorageTest` fixture ([`AsyncStorageTest.cpp` L41-52](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/AsyncStorageTest.cpp#L41-L52), [L71-73](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/AsyncStorageTest.cpp#L71-L73) and [L238-249](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/AsyncStorageTest.cpp#L238-L249)). In the editor, `StorageModule::setup` and `editor::boot::initStorage` do the setup half for you; take the system from `StorageModule::get()->getSystem()`.

```cpp
// Note: Destroyed in reverse: the system releases its cached files and queues before the io system and the scratch go.
ScratchDir _scratch {};
io::IoSystem _io {};
StorageRegistry _registry {};
StorageActionResolver _resolver {};
StorageSystem _system { _registry, _resolver };

// constructor
Config cfg {};
_registry.setup(cfg);
initActionResolver(_system, _resolver);
_io.start();
_system.setIo(&_io);

auto lfsOwned = make_uptr<LocalFileSystemProvider>();
_lfs = lfsOwned.get();
_registry.addProvider(::hg::move(lfsOwned));
_registry.addRepository(_lfs->makeCacheRepository(hg::fs::Path { _scratch.path }));

// a file storage under the cache scheme
auto store = _registry.insert(FileStorageDescriptor { FileUrl { "file+cache"sv, hg::fs::Path { path_ } } });

// read it whole
auto bytes = std::string {};
const auto result = _system.query(
	clone(store),
	[&](_In_ ref<const Blob> blob_) {
		bytes.resize(static_cast<size_t>(blob_.size()));
		std::ignore = blob_.read(streamoff {}, std::span { reinterpret_cast<ptr<_::byte>>(bytes.data()), bytes.size() });
	}
);
EXPECT_TRUE(result.has_value());
```

Outside tests, prefer `StorageSystem::requestStorage({ .fileUrl = ... })` to `registry.insert`: it returns the storage that already exists for the URL. For text files, [`readTextViaStorage`](#read-a-text-file) does all of the above in one call.

## Concepts

### URLs, storages and chains

A **URL** names a location; a **storage** (`IStorage`) is the object the registry keeps for it; a **chain** is a storage plus its backing storages down to a primary (file or memory). You ask for a storage once (`requestStorage`, `requestPackage`, `requestArchive`, `findArchive`) and keep the `Arci` handle; every `query` or `mutate` resolves the chain behind it.

```hg-diagram
flowchart TB
    A["ArchiveStorage<br/>archive://guid"] -->|getBacking| P["PackageStorage<br/>package://guid"]
    P -->|getBacking| F["LocalFileStorage<br/>file+project:///abs/path.imp<br/>(primary)"]
    P2["PackageStorage"] -->|getBacking| M["MemoryStorage<br/>mem://guid<br/>(primary)"]
```

The callback's parameter type is what you get from that chain: a `Blob` for a file or memory storage, a `ReadonlyPackage` / `ReadWritePackage` for a package, a `StorageReadonlyArchive` / `Archive` for an archive (full table in [Run a query or a mutation](#2-run-a-query-or-a-mutation)).

### Lifetimes

| Thing | Lives until | Note |
|-------|-------------|------|
| `Arci<IStorage>` handle | you drop it | The registry also holds the storage until `removeStorage`. A handle to a removed storage fails with `AccessError` on the next call. |
| The resource reference in your callback | the callback returns | Copy what you need out; never keep the reference. |
| Cached blob and package stages (open file handle, parsed header and linker) | eviction (512 entries, LRU), a mutation on the same primary, removal, or `detachIo` | One open handle per cached file. |
| Archive stages and their `WindowedBlob` | the end of the query | Per query: each reader has its own cursor. |
| `IoSystem` | must outlive the `StorageSystem` | `StorageModule` declares `_io` first so it is destroyed last ([`StorageModule.hpp` L59-63](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage/StorageModule.hpp#L59-L63)). |
| Captures of a `queryAsync` / `mutateAsync` callback | the returned `Future` resolves | The callback is moved into a scheduler task; anything it references must outlive the `await`. |

### Threading and what parks

Which blob a local-file stage uses is decided when the stage is opened ([`LfsBlob.cpp` L105-136](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Boot/Action/LfsBlob.cpp#L105-L136)): `IoFileBlob` while the IO system runs, `LfsSyncBlob` when it is absent or stopped. Memory storages always use `ByteSpanBlob` and never wait on IO.

```hg-diagram
stateDiagram-v2
    [*] --> NoIo: StorageSystem constructed
    NoIo --> Running: setIo + IoSystem start (StorageModule setup)
    Running --> Stopped: stopIo = IoSystem stop, then detachIo
    NoIo: sync, LfsSyncBlob blocks the caller
    Running: IoFileBlob, every read or write parks the fiber
    Stopped: sync again, cache cleared
```

| Caller | IO running | IO absent or stopped |
|--------|-----------|----------------------|
| Fiber (scheduler task) | Opening a stage, `size`, and every `Blob::read` / `write` submit to the IO thread and `await`: the fiber parks, the worker runs other tasks | Blocks the worker for the length of the OS call |
| Plain thread (boot, tests) | `await` blocks the thread | Blocks the thread |
| Affine thread (platform, IO, audio) | Not allowed: debug builds assert in `openBlob` (`AffineThread::current() == nullptr`, [`LfsBlob.cpp` L117-118](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Boot/Action/LfsBlob.cpp#L117-L118); test `AsyncStorageTest.AffineCallAsserts`) | Not checked, but it stalls that thread's loop; post to a fiber instead |

Calls that can wait:

| Call | Waits on |
|------|----------|
| `requestStorage`, `findArchive`, `findPackage`, `hasStorage` | nothing; no file is opened |
| `requestPackage({ .storage = ... })` | a blob query of the backing storage (reads the header, linker and footer) |
| `enumArchivesFromPackage` | nothing; it reads the registry, not the file |
| `query`, `mutate`, `readTextViaStorage` | the primary's `FiberSharedMutex` (shared for queries, exclusive for mutations), then stage opens and reads |
| `queryAsync`, `mutateAsync` | nothing at the call; `await` on the returned `Future` waits for the whole action |
| a package mutation's release (the commit) | the exclusive lock for the whole commit, including up to about 2 s of rename retries on a locked file ([Package commits](../package-commits/index.md)) |

### Errors

- A failed action returns the `Result` error variant: `AccessError` (missing or unopenable file, removed storage, unknown archive, archive range outside its package), `std::invalid_argument` (null storage, a blob that is not a valid package), and from a package mutation an `io::CommitError` (test with `error().is<io::CommitError>()`).
- Programming errors assert instead: a chain with no registered resolver, a failed `prepare`, a blob mutation on a non-memory storage, removing a file that backs a package ([Pitfalls](#pitfalls)).

## Vocabulary

| Type | What it is |
|------|------------|
| `IStorage` | One addressable unit: a file, a memory block, a package or an archive. Primary storages (`LocalFileStorage`, `MemoryStorage`) hold bytes; secondary storages (`PackageStorage`, `ArchiveStorage`, both `ISecondaryStorage`) name a backing storage through `getBacking()`. |
| `StorageUrl` | A variant of `FileUrl` (scheme + normalised path), `ArchiveUrl` (archive guid), `PackageUrl` (guid), `MemoryUrl` (guid) and `RfclUrl` (scheme + free text). |
| `IStorageRepository` | Owns the storages of one or more URL schemes and creates them from a `StorageDescriptor`. |
| `IStorageProvider` | Owns repositories of one kind (local files, memory, packages). The registry owns the providers. |
| `StorageRegistry` | Maps a URL to its `IStorage` by asking the repositories registered for the URL's scheme. |
| `StorageActionResolver` | Maps a chain of storage types and a target resource type to a factory that builds a `Query` or `Mutation`. |
| `Query`, `Mutation` | One action over one chain: `prepare` (walk the backing storages), `acquire` (open the stages), `exec` (run the callback), `release`, `cleanup`. |
| `IoQueryGuard`, `IoMutationGuard` | What `query` and `mutate` call through: they wrap the callback and hand the action to `ExtendedStorageSystem::execQuery` / `execMutation`. |
| `ResolvedStage` | One opened stage of a chain (open blob, parsed package, archive view), `Arci`-counted, pointing at the stage below it. |
| `StackCache` | Resolved stages keyed by `(storage, accessor type)`, plus one `FiberSharedMutex` per primary storage. |

## URLs and schemes

The schemes are string constants in [`Url/Scheme.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage.Registry/Url/Scheme.hpp). Which repository answers them:

| Scheme | URL type | Repository | Registered by |
|--------|----------|------------|---------------|
| `file+project` | `FileUrl` | `ProjectFileSystemRepository` (also answers `file`) | editor `initStorage`, base = project base path |
| `file+editor` | `FileUrl` | `EditorReadOnlyRepository` (also answers `file`) | editor `initStorage`, base = editor path |
| `file+cache` | `FileUrl` | `CacheFileSystemRepository` (only `file+cache`) | editor `initStorage`, twice: project and editor cache path |
| `file+runtime` | `FileUrl` | `RuntimeFileSystemRepository` (also answers `file`) | `initRuntimeStorage`, not called by the editor boot |
| `mem` | `MemoryUrl` | `MemoryRepository` | `StorageRegistry::setup` |
| `package` | `PackageUrl` | `PackageSystemRepository` | `StorageRegistry::setup` |
| `archive` | `ArchiveUrl` | `ArchiveSystemRepository` | `StorageRegistry::setup` |

A file URL carries an absolute path. The repositories key their storages by that path; the "base path" they are created with is not used to resolve relative paths (only the project repository looks at it, see below). `FileUrl::encode()` prints `<scheme>://<path>`, `ArchiveUrl::encode()` prints `archive://<guid>`.

Lookups walk the repositories in registration order. The editor registers, in this order: memory, archive, package (from `setup`), then project cache, project, editor cache, editor. The first repository that lists the scheme and returns a storage wins.

## Recipes

Each recipe is copied from a test or a call site at `f4ed2f8db`. The older [walkthroughs](#reading-files-walkthroughs) below show the same paths in the editor code.

### Read a text file

`readTextViaStorage(system, scheme, absolutePath)` ([`ReadText.hpp` L21](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/ReadText.hpp#L21)) checks the path, requests the storage, queries the blob and returns `Opt<String>`. From [`ShaderReadTest.cpp` L31-35](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/ShaderReadTest.cpp#L31-L35):

```cpp
const auto probe = fs::Path { root / "shader" / "probe.asl" };
EXPECT_EQ(readTextViaStorage(_system, FileEditorScheme, probe).value_or(""), "probe");
// Note: A second read of the same url returns the same text.
EXPECT_EQ(readTextViaStorage(_system, FileEditorScheme, probe).value_or(""), "probe");
EXPECT_FALSE(readTextViaStorage(_system, FileEditorScheme, fs::Path { root / "shader" / "missing.asl" }).has_value());
```

**Pitfall**: the path must be absolute and name a regular file, and a repository must answer the scheme; otherwise you get `None`, not an error. An existing empty file gives `Some("")` (`ShaderReadBadPathTest.EmptyFileYieldsEmptyText`). On a fiber the read parks; on an affine thread it asserts.

### Read an archive asynchronously

`queryAsync` takes the same callback as `query`, runs the whole call as a scheduler task and returns a `Future`. Await it from a fiber. From `AsyncStorageTest.QueryAsyncReadsArchive` ([`AsyncStorageTest.cpp` L270-281](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/AsyncStorageTest.cpp#L270-L281)):

```cpp
auto bytes = std::string {};
auto future = _system.queryAsync(
	archive(_guidA),
	[&](_In_ ref<StorageReadonlyArchive> arch_) {
		bytes.resize(static_cast<size_t>(arch_.totalSize()));
		arch_.seek(0);
		arch_.serializeBytes(bytes.data(), bytes.size(), ArchiveStreamMode::eLoad);
	}
);
const auto result = await(::hg::move(future));
ASSERT_TRUE(result.has_value());
EXPECT_EQ(bytes, pattern(kSizeA, 'a'));
```

```hg-diagram
sequenceDiagram
    participant F as Caller fiber
    participant T as Scheduler task (hg::async)
    participant S as StorageSystem::query
    participant B as IoFileBlob / WindowedBlob
    participant IO as IO thread (IOCP)
    F->>T: queryAsync(storage, fn)
    F->>F: await(future), parks
    T->>S: query(storage, fn)
    S->>S: shared lock on the primary, resolve chain
    S->>B: fn reads the archive
    B->>IO: submit read, task fiber parks
    IO-->>B: completion, fiber resumes
    S-->>T: Result
    T-->>F: future resolves, caller resumes
```

**Pitfall**: the callback captures `bytes` by reference, so `bytes` must outlive the `await`; never let the future outlive the frame that owns the captures. Awaiting a `queryAsync` from inside another storage callback on the same primary deadlocks like a nested sync call ([#166](https://github.com/Heliogrim/Heliogrim-Engine/issues/166)). A plain sync `query` on a fiber already parks instead of blocking the worker; use `queryAsync` when you want to start several reads and await them together, as `AsyncStorageTest.ConcurrentQueryAsync` does with 100 futures.

### Read the archives of a package on disk

The editor's asset indexing checks that a file is a package before it asks for the package storage, then reads each archive on a scheduler task. From [`AssetInit.cpp` L234-263](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Boot/Boot/AssetInit.cpp#L234-L263) and [L539-553](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Boot/Boot/AssetInit.cpp#L539-L553), trimmed:

```cpp
const auto blobIsPack = storeSys->query(
	clone(maybeMetaFile.value()).into<storage::IStorage>(),
	[](_In_ ref<const resource::Blob> blob_) {
		return storage::package::isPackageBlob(blob_);
	}
);
// ... return on failure
auto maybePackStore = storeSys->requestPackage({ .storage = ::hg::move(maybeMetaFile).value() });
// ... return on failure
return Some(::hg::async([storePack = std::move(maybePackStore).value()]() mutable {
	package_discover_assets(std::move(storePack));
}));

// package_discover_assets:
auto maybeEnumArchives = storeSys->enumArchivesFromPackage(::hg::move(packStore_));
// ...
for (auto&& archive : maybeEnumArchives.value()) {
	const auto storageUrl = storage::ArchiveUrl { archive->getArchiveGuid() };
	storeSys->query(::hg::move(archive), [&storageUrl, &sink](_In_ ref<resource::StorageReadonlyArchive> archive_) {
		if (archive_.type() != resource::ArchiveType::eSerializedStructure) {
			return;
		}
		// ...
	});
}
```

**Pitfall**: `requestPackage({ .storage = ... })` registers the package and one `ArchiveStorage` per linked archive; a blob that is not a valid package returns `std::invalid_argument` with the rendered diagnostic and registers nothing (`MutationIntegrationFixture.RequestPackageRejectsCorruptBlob`). `requestPackage({ .fileUrl = ... })` never reads the file, so a file URL that holds an existing package gets a fresh random guid and no archives: open existing packages through `.storage`. The first archive query parses the package once (three reads: header, index, footer); later archive queries of the same package reuse it.

### Write and commit a package

A package mutation stages archive changes on the linker; the release of the package stage commits them crash-safely (temp file, flush, rename) and returns a `CommitError` on failure. From [`CommitIntegrationTest.cpp` L94-106](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/CommitIntegrationTest.cpp#L94-L106) (`rewrite`, same-size replace) and, trimmed, [L148-160](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/CommitIntegrationTest.cpp#L148-L160) (error handling):

```cpp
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

// caller
auto failed = rewrite(pack, _guid, "new"sv);
ASSERT_FALSE(failed.has_value());
ASSERT_TRUE(failed.error().is<io::CommitError>());
const auto& error = failed.error().as<io::CommitError>();
EXPECT_TRUE(error.kind == io::CommitError::Kind::eLocked || error.kind == io::CommitError::Kind::eAccessDenied);
```

**Pitfall**: the callback's return value does not cancel the commit; staged changes are committed whatever it returns. Keep the edited objects dirty until `mutate` returns success; with `replaced` set the new file is in place but its durability is unknown. More recipes, the file layout and every failure kind: [Package commits](../package-commits/index.md).

### Commit without holding a worker

`mutateAsync` is `mutate` on a scheduler task. A commit that meets a locked file retries for up to about 2 s, yielding its fiber. From `AsyncStorageTest.MutateAsyncCommits` ([`AsyncStorageTest.cpp` L299-307](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Test/AsyncStorageTest.cpp#L299-L307)):

```cpp
auto added = _system.mutateAsync(
	clone(_pack),
	[&](_Inout_ ref<ReadWritePackage> rwp_) -> bool {
		auto& linked = rwp_.getLinker().add({ .type = ArchiveType::eUndefined, .guid = guidC });
		linked.changes.emplace_back(package::ArchiveDeltaAdd { .where = streamoff {}, .sizedData = buffer });
		return true;
	}
);
ASSERT_TRUE(await(::hg::move(added)).has_value());
```

**Pitfall**: the package's exclusive lock is held for the whole commit, so every query of that package waits behind it (`AsyncStorageTest.ConcurrentQueryDuringMutate` checks readers see old or new bytes, never torn ones). `buffer` is captured by reference and must outlive the `await`.

### Shut down the IO thread

`StorageModule::stopIo` stops the IO thread first, then clears the stack cache, so later calls fall back to synchronous `LfsSyncBlob` stages. From [`StorageModule.cpp` L44-49](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage/StorageModule.cpp#L44-L49):

```cpp
void StorageModule::stopIo() {
	// Note: Stop first, so queries starting after the stop resolve sync stages.
	// shortcut: a query already past `running()` may still cache an io-backed stage after the clear (its reads then come back empty), make `StackCache::clear` wait on the per-primary locks if storage is used across shutdown.
	_io.stop();
	_system->detachIo();
}
```

**Pitfall**: keep the order. `EditorEngine` and `GameEngine` call it during stop; a hand-built system (tests, tools) must call `IoSystem::stop` and then `StorageSystem::detachIo` the same way (`AsyncStorageTest.QueryAfterStopIoIsSync`). A commit racing the stop leaves the old or the new package, never a torn one (`AsyncStorageTest.StopDuringCommitLeavesOldOrNew`).

## Reference

Permalinks at `f4ed2f8db`. `StorageSystem` lives in [`Engine.Storage.System/StorageSystem.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp); only the members with a body are listed (the declared-only ones are under [Pitfalls](#pitfalls)).

| API | What it does | Source |
|-----|--------------|--------|
| `StorageModule::setup(config)` | registry setup, resolvers, IO limits, starts the IO thread, `setIo` | [`StorageModule.hpp` L53](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage/StorageModule.hpp#L53) |
| `StorageModule::stopIo()` | stops the IO thread, then `detachIo` | [L56](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage/StorageModule.hpp#L56) |
| `StorageModule::get()->getSystem()`, `getRegistry()`, `io()` | the module's system, registry and `IoSystem` | [L48, L66-70](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage/StorageModule.hpp#L48-L70) |
| `StorageSystem::setIo(io)`, `detachIo()` | route file stages over an `IoSystem`; drop cached stages after it stopped | [`StorageSystem.hpp` L63-70](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L63-L70) |
| `requestStorage({ .fileUrl })` | known or new `LocalFileStorage`; opens nothing | [L126](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L126) |
| `requestPackage({ .storage })` | known package of a blob storage, or reads the blob: empty gives a new package, a valid package is registered with its archives, anything else is `std::invalid_argument` | [L143](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L143) |
| `requestPackage({ .fileUrl })` | known package of the file, or a new one with a random guid (never reads the file) | [L154](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L154) |
| `requestArchive(archiveUrl, { .package })` | known or new archive in the package of that file URL | [L200](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L200) |
| `findPackage`, `hasPackage`, `findArchive`, `hasArchive`, `hasStorage` | registry lookups | [L89-121](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L89-L121) |
| `removeStorage(FileUrl)`, `removeStorage(MemoryUrl)` | drain, unregister, retire, invalidate | [L101-103](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L101-L103) |
| `query(storage, fn)` | blob, package or archive read under the shared lock; returns `Result<R, error>` | [L213](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L213), [L244](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L244), [L275](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L275) |
| `queryAsync(storage, fn)` | `query` as a scheduler task; returns `Future<R, error>` | [L223](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L223), [L254](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L254), [L285](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L285) |
| `mutate(storage, fn)` | memory blob, package or archive write under the exclusive lock; a package or archive mutation commits on release | [L306](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L306), [L337](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L337), [L368](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L368) |
| `mutateAsync(storage, fn)` | `mutate` as a scheduler task | [L316](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L316), [L347](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L347), [L378](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L378) |
| `addArchiveToPackage(package, archive)` | adds a linker entry with a random guid, commits, registers the `ArchiveStorage` | [L420](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L420) |
| `enumArchivesFromPackage(package)` | registered `ArchiveStorage`s of a package (registry only) | [L477](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L477) |
| `readTextViaStorage(system, scheme, absolutePath)` | whole file as `Opt<String>` | [`ReadText.hpp` L21](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/ReadText.hpp#L21) |
| `io::IoSystem` (`setLimits`, `start`, `stop`, `running`, `requestsIssued`) | the IO thread | [`IoSystem.hpp` L20-45](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.IO.Dispatcher/IoSystem.hpp#L20-L45) |
| `IoFileBlob`, `LfsSyncBlob`, `WindowedBlob`, `ByteSpanBlob` | the blobs under file, archive and memory stages | [`IoFileBlob.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/File/IoFileBlob.hpp#L18), [`LfsSyncBlob.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/File/LfsSyncBlob.hpp#L14), [`WindowedBlob.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/WindowedBlob.hpp#L15), [`ByteSpanBlob.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/Memory/ByteSpanBlob.hpp#L15) |
| `io::CommitError`, `package::describeMutationFailure` | commit failure and its log text | [`CommitError.hpp` L24](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.IO.Dispatcher/CommitError.hpp#L24), [`PackageError.hpp` L36](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Package/PackageError.hpp#L36) |

Settings and constants:

| Name | Default | Where |
|------|---------|-------|
| `cfg::StorageConfigProperty::eIoMaxInFlight` | 32 requests; a missing, mistyped or zero entry keeps the default | read in [`StorageModule.cpp` L28-39](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage/StorageModule.cpp#L28-L39), default in [`IoTypes.hpp` L63-66](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.IO.Dispatcher/IoTypes.hpp#L63-L66) |
| `cfg::StorageConfigProperty::eIoMaxInFlightBytes` | 2 MiB | same |
| `StackCache::max_entries` | 512 | [`StackCache.hpp` L13](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Action/Store/StackCache.hpp#L13) |
| `WindowedBlob::default_archive_window` | 8 MiB | [`WindowedBlob.hpp` L18](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/WindowedBlob.hpp#L18) |
| `IoFileBlob::max_read_request` | 256 KiB per request | [`IoFileBlob.hpp` L22](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/File/IoFileBlob.hpp#L22) |
| Package file stages | opened `IoOpenMode::eUnbuffered` (Q03.7); plain file queries and every mutation stay buffered | [`LfsBlob.cpp` L79-91](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Boot/Action/LfsBlob.cpp#L79-L91) |

## Performance

Measured numbers that exist, with their setup. Nothing below measures the storage system's own overhead (chain resolution, locks, cache lookups); see the last row for what to run.

| What | Number | Setup and source |
|------|--------|------------------|
| Engine read path, 64 KiB random reads, defaults (cap 32, 2 MiB budget) | 2,753 MiB/s | `IoSystem` on IOCP, unbuffered, RelWithDebInfo, Samsung 970 NVMe, Ryzen 9 5900X; bench `IoSystemBench.DISABLED_UnbufferedThroughput` ([storage exploration](../../topics/storage-streaming/storage-exploration.md) 6.4) |
| Same, 256 KiB reads | 3,314 MiB/s (drive ceiling about 3.3 GiB/s) | same |
| High-priority 64 KiB read during a 2 GiB low-priority burst, 2 MiB budget | p50 0.58 ms, p99 0.73 to 1.05 ms (idle: 0.11 ms) | bench `IoSystemBench.DISABLED_Burst`, same machine |
| IOCP against blocking backend, page-cached, Debug | 64 KiB: 3,855 vs 4,299 MiB/s; 1 MiB: 5,695 vs 5,158 MiB/s | W03.4 result on the [storage work page](../../topics/storage-streaming/work.md); dispatch overhead, not the drive |
| Package commit, 100 MiB package, one 64 KiB archive replaced | median 536 ms | [Package commits](../package-commits/index.md#performance) |

Request counts that tests pin (not timings): a 10 MiB archive read end to end takes 42 IO requests, two 8 MiB windows split into 256 KiB requests plus one sector-rounding request per window (`AsyncStorageTest.LargeArchiveWalks`); a repeated query of the same archive makes no new cache inserts (`StackCacheIntegration.RepeatedQueryResolvesOnce`).

What is expensive and how to avoid it:

- **Opening a package**: three reads (header, index, footer), paid once per cached package stage. Keep the `PackageStorage` and reuse it; a mutation of that package or an eviction makes the next query pay again.
- **Archives larger than 8 MiB** stream window by window, one park per window. Read them sequentially; random seeks across windows refetch.
- **Commits rewrite the whole package** ([Package commits](../package-commits/index.md)); batch archive changes into one `mutate`.
- **Not measured yet**: per-query overhead of a cache hit against a cold chain. To measure it, time `StackCacheIntegration`-style repeated queries over a memory storage (no IO) in RelWithDebInfo; there is no bench for it.

## How it works

This walkthrough was written at `a7252c7f` and its code links point there. It was re-read against `f4ed2f8db` on 2026-12-05 for the request, lock, cache and blob paths; lines that changed are corrected and say so, the rest still holds.

### 1. Get a storage

`StorageSystem` hands out storages through `requestStorage`, `requestPackage` and `requestArchive` ([`StorageSystem.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage.System/StorageSystem.cpp)):

- `requestStorage({ .fileUrl = url })` returns the known `LocalFileStorage` for the URL, or inserts a new one through the registry. Creating the storage opens nothing.
- `requestPackage({ .storage = fileOrMemoryStorage })` returns the package that already refers to that blob storage. Otherwise it queries the blob: an empty blob becomes a new package with a random guid; a non-empty blob is opened with `package::open_readonly_package`, and on success the package guid plus one `ArchiveStorage` per linked archive are registered from its header and linker. At `f4ed2f8db` a blob that fails to open (not a package, bad checksum, newer version) returns `std::invalid_argument` with the rendered diagnostic and registers nothing; it no longer asserts ([`StorageSystem.cpp` L249-290](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.cpp#L249-L290)).
- `requestPackage({ .fileUrl = url })` does the same from a file URL but never reads the file: a file without a known package gets a new package storage with a random guid.
- `requestArchive(archiveUrl, { .package = ... })` returns or registers the archive in that package.

`findPackage`, `findArchive`, `hasStorage`, `enumArchivesFromPackage` and the two `removeStorage` overloads for file and memory URLs complete the set that is implemented.

At `f4ed2f8db` `hasPackage` and `hasArchive` have bodies too. `setIo(io)` and `detachIo()` connect the system to an `IoSystem` ([`StorageSystem.hpp` L62-70](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L62-L70)).

### 2. Run a query or a mutation

```cpp
auto query(_In_ mref<Arci<IStorage>> storage_, auto&& fn_) const noexcept -> Result<
	std::invoke_result_t<decltype(fn_), ref<const resource::Blob>>, query_blob_error
> {
	query_blob_guard guard = fetchQuery(::hg::move(storage_));
	return std::invoke(guard, std::forward<decltype(fn_)>(fn_));
}
```

There are three `query` and three `mutate` overloads, one per storage kind. The callback parameter decides what you get:

| Call | Storage | Callback receives |
|------|---------|-------------------|
| `query` | `Arci<IStorage>` (file or memory) | `ref<const resource::Blob>` |
| `query` | `Arci<PackageStorage>` | `ref<const resource::ReadonlyPackage>` |
| `query` | `Arci<ArchiveStorage>` | `ref<resource::StorageReadonlyArchive>` (not `const`: it has a read cursor) |
| `mutate` | `Arci<IStorage>` (memory only) | `ref<resource::Blob>` |
| `mutate` | `Arci<PackageStorage>` | `ref<resource::ReadWritePackage>` |
| `mutate` | `Arci<ArchiveStorage>` | `ref<resource::Archive>` |

The result is `Result<R, error>` where `R` is whatever the callback returns. The error is a variant of `std::invalid_argument`, `std::out_of_range`, `std::runtime_error`, `AccessError`, `IllegalArgumentError` and `IllegalTypeError`.

### 3. Resolve the chain type

`fetchQuery` builds an `ActionTypeInfo`: the target resource type and the storage type of each stage, from the requested storage down its `getBacking()` chain. An archive in a package in a file gives `(ArchiveStorage, PackageStorage, LocalFileStorage)`.

`StorageActionResolver::resolveQuery` looks that signature up in `ActionTypeResolutionCache`. `initActionResolver` ([`Engine.Storage.Boot/Action/ActionResolverInit.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage.Boot/Action/ActionResolverInit.cpp)) registers every chain the engine uses as a static action (`QueryStaticGen<Stages...>`, `MutationStaticGen<Stages...>`):

| Target | Chain (top to bottom) | Resolvers |
|--------|-----------------------|-----------|
| blob | file | `LfsBlob` |
| blob | memory | `MemBlob` |
| package | package, file / package, memory | `BlobPack` over `LfsBlob` / `MemBlob` |
| archive | archive, package, file / archive, package, memory | `PackArchive` over `BlobPack` over the blob |
| archive (query) | archive, memory | `BlobArchive` over `MemBlob` |

A signature with no registered chain falls back to `buildQuery` / `buildMutation`, which composes a dynamic action (`QueryDynamicGen`, `MutationDynamicGen`) from registered stage factories. No production path relies on that today. If neither works, `fetchQuery` fails `assertrt(factory.has_value())`: an unsupported chain crashes, it does not return an error.

### 4. Lock, acquire, run, release

`execQuery` ([`Details/ExtendedStorageSystem.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage.System/Details/ExtendedStorageSystem.cpp)) runs the whole action under the shared lock of the chain's primary storage:

```cpp
const auto stackLock = concurrent::SharedLock { context.stacks.lockOf(query_.primary()) };
if (query_.primary()->isRetired()) {
	return Unexpected { IoQueryGuard<void>::error_type { retiredError() } };
}

auto acqResult = query_.acquire(context);
if (not acqResult.has_value()) {
	return Unexpected { IoQueryGuard<void>::error_type { ::hg::move(acqResult).error() } };
}
const auto release = ReleaseOnExit { .action = query_, .context = context };

auto execResult = query_.exec(::hg::move(queryFn_));
```

`execMutation` takes the same lock exclusively and declares an `InvalidateOnExit` guard after it. Whatever happens in acquire, exec or the commit, the primary's cached chains are dropped before the lock opens.

At `f4ed2f8db` `execMutation` also drops the primary's cached chains once right after taking the lock, before acquire, because a cached query chain keeps the target file open and that blocks the by-name replace fallback of a commit ([`ExtendedStorageSystem.cpp` L87-90](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/Details/ExtendedStorageSystem.cpp#L87-L90)).

```hg-diagram
sequenceDiagram
    participant C as Caller
    participant S as StorageSystem
    participant R as StorageActionResolver
    participant X as ExtendedStorageSystem
    participant K as StackCache
    participant B as Resolvers (Boot)
    C->>S: query(archiveStorage, fn)
    S->>R: resolveQuery(ActionTypeInfo)
    R-->>S: factory (QueryStaticGen)
    S->>S: prepare: walk getBacking() to the primary
    S->>X: execQuery(query, fn)
    X->>K: lockOf(primary), shared lock
    X->>K: find stage keys, top down
    loop each missing stage, bottom up
        X->>B: acqFn(ctx, storage, below.access)
        B-->>X: accessor
        X->>K: insert (shared stages only)
    end
    X->>C: fn(resource)
    X->>X: release: drop the chain top
    X->>K: unlock
```

### 5. The stack cache

`acquire` in `QueryStaticGen` ([`Action/QueryStaticGen.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage.Action/Action/QueryStaticGen.hpp)) scans the chain from the top for the highest cached stage. Everything below a hit is reused. The stages above it are built bottom-up, each from the accessor of the stage below, and each new stage is inserted unless it is per query:

```cpp
node->primary = below_ != nullptr ? below_->primary : stage.storage.get();
node->shared = not CursorResource<stage_resource_type<Idx_>> && (below_ == nullptr || below_->shared);
node->below = ::hg::move(below_);

// Note: First insert wins; a concurrent reader may have resolved the same stage.
below_ = node->shared ? ctx_.stacks.insert(::hg::move(node)) : ::hg::move(node);
```

Rules that follow from the code ([`Store/StackCache.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage.Action/Store/StackCache.cpp), [`Store/ResolvedStage.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage.Action/Store/ResolvedStage.hpp)):

- **Key** = `StageKey { const IStorage* storage; type_id resource; }`. On the static path `resource` is the id of `Rc<IoResourceAccessor<T>>`, so `T` and `const T` never share a node. The dynamic path keys by the resource's own type id, so static and dynamic chains never share nodes either.
- **Shared**: blob and package stages. **Per query**: an archive stage (any resource with `seek`/`tell`, see `CursorResource`) and anything above it. Concurrent readers of one archive each get their own cursor over the shared package.
- **First insert wins.** Two fibers that miss the same key both build it; the second `insert` returns the first node and its own is dropped.
- **Bound**: `max_entries = 512`. At the bound, `insert` evicts the least recently used entry that nobody else holds (`ref_count() == 1`). Held entries are never evicted, so the map can exceed 512 while guards hold chains.
- **Invalidation**: `invalidateFrom(primary)` drops every entry whose chain bottoms out at `primary`. A guard that still holds a dropped chain keeps it alive through `Arci`.
- **Locks**: `lockOf(primary)` creates one `FiberSharedMutex` per primary on first use and never frees it.
- Mutation stages are never cached. Mutation resolvers still use `Context::objectStore` and `Context::accessStore`, which assert if one storage is acquired twice at once; the exclusive lock prevents that for one primary.

So, for `archive A` in a package in a file: the first query opens the file (one `IoFileBlob` while the IO thread runs, one `LfsSyncBlob` otherwise), parses the package (header, linker, footer) and builds the archive view, and caches the first two. A second query of `A`, or any query of archive `B` in the same package, builds only the archive view. A package mutation then drops both cached stages, and the next query reopens the file.

`StackCacheIntegration.RepeatedQueryResolvesOnce` pins this: the second query makes zero insert attempts and the cache holds two entries.

### 6. Removal

`removeStorage(FileUrl)` and `removeStorage(MemoryUrl)` take the primary's exclusive lock (running actions drain), re-check that the URL still names the same storage, unregister it, mark it retired and invalidate its chains. A query or mutation that holds the old `Arci` and locks afterwards gets `AccessError { "Storage was removed from the storage system." }`. Removal asserts that no package or archive refers to the storage (`assertrt(collector.empty())`): removing a file that backs a registered package crashes.

### 7. Blobs and packages underneath

- `LfsSyncBlob` ([`Engine.Resource.Blob/File/LfsSyncBlob.cpp` at `f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/File/LfsSyncBlob.cpp#L55-L78)) is the path without the IO thread. On Windows it wraps one Win32 file handle opened with share read, write and delete; `read`, `write` and `trim` take a `FiberMutex` and use positioned reads and writes, so there is no stream state to clear. It opens read-write, falls back to read-only (then `write` and `trim` assert), and **creates the file and its parent directories if the path does not exist**. A path it cannot open at all (a directory, say) gives a closed blob with `size() == -1` instead of an abort since `3d6939f8e`; the file stage then fails with `AccessError`. On other platforms it is a stub: `size()` is -1 and every call fails.
- `IoFileBlob` ([`IoFileBlob.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Resource.Blob/File/IoFileBlob.hpp#L12-L18)) is the path with the IO thread: every `read` or `write` submits one batch to the `IoSystem` and awaits it; reads are split into requests of at most 256 KiB. A read-only stage opens `OPEN_EXISTING`, so a query never creates a missing file on this path.
- `ByteSpanBlob` serves memory storages. Its `size()` is the touched byte count, not the capacity.
- `BlobPack` parses a `ReadonlyPackage` from the blob below it (`reconstruct_readonly_package`), or makes an empty one if the blob is empty. The mutation side builds a `ReadWritePackage`; its release stage commits staged linker changes with `package::commit_package_changes`.
- `PackArchive` builds a `StorageReadonlyArchive` at `sizeof(PackageHeader) + linked.data.offset` with the linked size and type. An archive guid the package does not link fails the query with `AccessError { "Requested archive does not exist within package." }`.
- At `f4ed2f8db` `PackArchive` reads through a per-query `WindowedBlob` (8 MiB windows) over the cached package blob, and checks the linked range against the package size first: a range outside it fails with `AccessError { "Archive range exceeds its package." }` ([`PackArchive.cpp` L140-149](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.Boot/Action/PackArchive.cpp#L140-L149)).
- How a package is laid out and how a commit replaces the file (temp, flush, rename, `CommitError`): [Package commits](../package-commits/index.md).

## Reading files: walkthroughs

### Read a whole file

`readTextViaStorage` ([`Engine.Storage.System/ReadText.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Storage.System/ReadText.cpp)) is the shortest complete example:

```cpp
// Note: Only absolute paths to regular files resolve in storage repositories.
if (not native.is_absolute() || not std::filesystem::is_regular_file(native)) {
	return None;
}

auto url = FileUrl { scheme_, fs::Path { absolutePath_ } };
auto requested = system_.requestStorage({ .fileUrl = ::hg::move(url) });
// Note: An unknown scheme yields a null storage instead of an error.
if (not requested.has_value() || requested.value() == nullptr) {
	return None;
}

auto store = ::hg::move(requested).value().into<IStorage>();
const auto queried = system_.query(
	::hg::move(store),
	[&text](_In_ ref<const resource::Blob> blob_) {
		auto bytes = String(static_cast<size_t>(blob_.size()), '\0');
		const auto got = blob_.read(0, std::span { reinterpret_cast<ptr<_::byte>>(bytes.data()), bytes.size() });
		bytes.resize(got.size());
		text = Some(::hg::move(bytes));
	}
);
```

(Abridged: the real function also returns early on a negative size.) The three checks are each there for a reason: the existence check stops `LfsSyncBlob` from creating an empty file; the absolute check is needed because repositories do not resolve relative paths; the null check covers a scheme that no repository answers.

### Read archives in a package

The editor's asset indexing ([`Editor.Boot/Boot/AssetInit.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Editor.Boot/Boot/AssetInit.cpp)) shows the package path: `requestStorage` for a `file+project` URL, a blob `query` with `package::isPackageBlob`, `requestPackage({ .storage = ... })`, then on a scheduler task `enumArchivesFromPackage` and one archive `query` each:

```cpp
storeSys->query(::hg::move(archive), [&storageUrl](_In_ ref<resource::StorageReadonlyArchive> archive_) {
	if (archive_.type() != resource::ArchiveType::eSerializedStructure) {
		return;
	}
	auto structured = serialization::StructuredArchive { archive_ };
	// ...
});
```

### Write an archive into a package

`addArchiveToPackage(package, archive)` mutates the package: it adds a linker entry with a random `ArchiveGuid` and stages an `ArchiveDeltaAdd`; the package stage's release commits it, and the new `ArchiveStorage` is registered. To replace content, mutate the package and stage an `ArchiveDeltaReplace` on the linked entry, as `StackCacheIntegration::rewriteArchive` does.

### How resources load

Graphics loaders get their bytes through `SourceLoader` ([`Engine.Resource/Loader/SourceLoader/SourceLoader.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/a7252c7f1d4b86b25784025fa1cfabc633134350/src/Engine.Resource/Loader/SourceLoader/SourceLoader.cpp)). For texture, static geometry and font assets it takes the asset's first `file` source URL, checks the file exists, and returns a pair `(StorageSystem&, Arci<IStorage>)` from `registry->getStorageByUrl`. Transformers (`StaticGeometryTransformer`, the `Ktx`, `Png`, `Jpeg`, ... texture transformers) then call `src.first.query(src.second, ...)` and copy the blob into memory. A missing file gives a null storage and a logged error; the transformers still pass that null storage to `query`, which does not check for it.

### How shaders are read

Render passes load `.asl` files with `makeIrIntermediate` (at `a7252c7f` in `Engine.Graphics.Render.Subpass/Impl/__tmp_helper.hpp`, at `f4ed2f8db` in [`Engine.Graphics.Render.Predefined/Effects/IrIntermediate.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Render.Predefined/Effects/IrIntermediate.hpp#L17-L49) since `9ea7ed5ee`; see [Accel compiler integration](../accel/compiler.md#step-1-load-the-shader)). Its `read_shader_file` builds two candidates, `<project asset path>/shader/<name>` under `file+project` and `<editor asset path>/shader/<name>` under `file+editor`, and reads the first that `readTextViaStorage` returns:

```cpp
for (const auto& [scheme, base] : checks) {
	// Note: Includes are module-controlled input; never resolve outside the shader base.
	const auto candidate = (base / name_).lexically_normal();
	const auto relative = candidate.lexically_relative(base);
	if (name_.is_absolute() || relative.empty() || *relative.begin() == "..") {
		continue;
	}

	auto text = storage::readTextViaStorage(system, scheme, fs::Path { candidate });
	if (text.has_value()) {
		return ::hg::move(text).value();
	}
}

::hg::breakpoint();
return {};
```

`#include` names go through the same function, so an include cannot escape the shader roots. Every shader file therefore becomes a cached blob stage with an open handle. A shader found in neither root hits `breakpoint()` and returns an empty string, which `makeIrIntermediate` turns into a parse failure (`assert(parsed.has_value())`).

`Editor.Boot` has a second reader, `readShader`, with the same two candidates and the same `..` guard ([`RenderInit.cpp` L44-78](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.Boot/Boot/RenderInit.cpp#L44-L78)); it returns `None` instead of hitting a breakpoint.

## Adding a storage kind

There is no plug-in point; a new kind touches every layer. In order:

1. **Storage class** in `Engine.Storage.Registry/Storage`: derive `InheritMeta<X, IStorage>` for a primary, or `InheritMeta<X, ISecondaryStorage>` with `getBacking()` for a layer over another storage.
2. **URL and scheme**: a scheme constant in `Url/Scheme.hpp`, a URL class, and the URL as a `StorageUrl` alternative; a descriptor in `Options/` and as a `StorageDescriptor` alternative.
3. **Repository and provider**: implement `IStorageRepository` (put the new scheme **first** in `getUrlScheme()`, see pitfalls) and register it with `addProvider` / `addRepository`.
4. **Resolvers** in `Engine.Storage.Boot/Action`: a query `acqFn` that returns its accessor through `acquireSharedReadonly` and keeps nothing in `Context`, and a mutation `acqFn`/`relFn` pair (the existing ones use `ExclusiveIoResource` plus `Context::objectStore`/`accessStore`). If the resource has a read cursor, give it `seek`/`tell` so the cache treats it as per query.
5. **Chains**: register every chain the kind appears in, in `initActionResolver`, with an `ActionTypeInfo` whose stages list storage, resource and input types top to bottom. Register queries with `QueryStaticGen` and mutations with `MutationStaticGen`.
6. **Entry point**: `fetchQuery(Arci<IStorage>)` only builds signatures for `MemoryStorage` and `LocalFileStorage` (`switchType`), and `fetchMutation(Arci<IStorage>)` assumes `MemoryStorage`. A new primary needs a case there; a new secondary needs its own `fetchQuery`/`fetchMutation` and `query`/`mutate` overloads in `StorageSystem`.
7. **Tests** in `Engine.Storage.Test`: copy `MutationIntegrationFixture` (it sets up a registry, a resolver and a system over a scratch directory) and add a type-resolution test next to `QueryTypeResolution.cpp`.

## Pitfalls

- **Never call storage from inside a storage callback on the same primary.** The callback runs under the primary's `FiberSharedMutex`. A nested query re-takes it on the same fiber and deadlocks once a writer waits; a mutation nested in a query deadlocks at once ([#166](https://github.com/Heliogrim/Heliogrim-Engine/issues/166), `shortcut:` in `execQuery`). Copy what you need out of the callback, return, then make the next call.
- **`queryAsync` and `mutateAsync` capture by move.** They aborted (`::hg::todo_panic()`) until #180; at `f4ed2f8db` each runs `query` or `mutate` inside `hg::async` and returns a `Future` ([`StorageSystem.hpp` L223-234](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Storage.System/StorageSystem.hpp#L223-L234)). The callback is moved into the task; whatever it captures by reference must outlive the `await`. Wrapping a sync `query` in `hg::async` yourself, as `AssetInit` does, is equivalent.
- **Querying a missing file creates it on the sync path.** Without a running IO thread, `LfsSyncBlob`'s constructor creates the file and its directories. With the IO thread, a query of a missing file fails with `AccessError` and creates nothing (`AsyncStorageTest.MissingFileIsAccessError`); a mutation opens `OPEN_ALWAYS` and creates missing parent directories (`IoSystemTest.OpenReadWriteCreatesMissingDirectories`). Check existence first either way, like `readTextViaStorage` and `SourceLoader`.
- **Relative file URLs do not resolve.** Repositories key by the exact normalised path. Build absolute paths from the config (`eLocalAssetPath`, `eLocalBasePath`).
- **`hasStorage` and `insert` only see a repository's first scheme.** Both loops `break` after the first entry of `getUrlScheme()`. `hasStorage(FileUrl{ FileScheme, ... })` is always false, and `requestStorage` with a plain `file` URL returns a null storage unless a repository's `getStorageByUrl` creates it. `findStorageByUrl` and `getStorageByUrl` check every scheme.
- **One file, two storages.** A file requested as `file+project` and as `file+editor` becomes two `LocalFileStorage` objects in two repositories, so two cached chains and two open handles, and they do not order against each other.
- **Plain `file` URLs land in the project repository in the editor.** `ProjectFileSystemRepository::getStorageByUrl` creates a storage for any existing path in editor builds, through a `const_cast` the code itself flags as unsafe under concurrency. `registry->getStorageByUrl` panics when nothing matches.
- **The mutation callback's return value does not stop the commit.** Staged linker changes are committed whatever the callback returns (`MutationCallbackReturningFalseInvalidatesAndKeepsData`). Only stage changes you mean to keep.
- **Blob mutation is memory only.** `fetchMutation(Arci<IStorage>)` asserts `MemoryStorage` in debug and builds a memory signature regardless. Files are written through package mutations.
- **Unsupported chains crash.** `fetchQuery`/`fetchMutation` `assertrt` on a missing factory and on a failed `prepare`, although `query` is declared `noexcept` and returns a `Result`.
- **Cached files stay open.** A cached file stage keeps its handle until eviction or invalidation. Both blobs open with share delete at `f4ed2f8db`, so an external tool that saves by POSIX-semantics rename succeeds, but a legacy `MoveFileExW(MOVEFILE_REPLACE_EXISTING)` over the cached file fails with access denied (`AsyncStorageTest.CachedFileAllowsPosixReplace`). An in-place rewrite of the same file is read fresh, because each read goes to the live handle (`RewrittenFileIsReadFresh`); after a rename-replace the cached handle still reads the old file, and a package parsed from it stays stale until a mutation or removal invalidates it.
- **Declared but not defined.** `addStorage`, `addPackage`, `removePackage`, `addArchive`, `removeArchive`, `removeStorage` for archive and package URLs, `replaceArchiveInPackage`, `removeArchiveFromPackage`, the memory `requestStorage` overloads, the located `requestPackage` overloads, all `requestArchive` overloads except `(ArchiveUrl, RequestArchivePackageUrlOptions)`, and `addArchiveToPackage(package, Arci<ArchiveStorage>)` have no body. Calling one is a link error.

## Debugging

The storage bundles log almost nothing; failures are asserts or `Result` errors.

| Symptom | Where to look |
|---------|---------------|
| `assertrt(factory.has_value())` in `fetchQuery` / `fetchMutation` | the chain is not registered in `initActionResolver`, or the storage's backing chain is not what you think (print `getBacking()` down to the primary) |
| `IllegalTypeError "Encountered primary storage while populating query stack."` | a dynamic action found a primary storage before the end of the expected chain |
| `AccessError "Storage was removed from the storage system."` | the storage was removed while you held its `Arci`; request it again |
| `AccessError "Requested archive does not exist within package."` | the `ArchiveStorage` names a guid the package linker does not have (stale registration, or the package file was replaced) |
| Assert in `ResourceAccessStore::add` | two mutation stages for one storage at once; mutations should only run under the primary's exclusive lock |
| Hang in a query or mutation | a nested storage call on the same primary (#166), or a removal waiting for a long-running callback |
| Shader load hits `breakpoint()` | the file is under neither `<project asset path>/shader` nor `<editor asset path>/shader`, or the name contains `..` or is absolute |
| `requestStorage` succeeds with a null storage | no repository answers the scheme, or the scheme is not the repository's first one |
| `AccessError "Failed to open file for query."` / `"... for mutation."` | the file is missing (IO path), cannot be opened (a directory, no rights), or the IO thread stopped during the open |
| `AccessError "Archive range exceeds its package."` | the package linker names a range outside the file: a damaged or truncated package |
| `std::invalid_argument` from `requestPackage({ .storage })` | the blob is not a readable package; the message is the rendered package diagnostic (`package-checksum`, `package-newer`, `package-malformed`) |
| Debug assert in `openBlob` (`AffineThread::current() == nullptr`) | a storage call from the platform, IO or audio thread; post it to a fiber |
| A file read returns 0 bytes after shutdown | a query raced `stopIo` and cached an IO-backed stage (`shortcut:` in `StorageModule::stopIo`) |

To look into the cache from a test, `StackCacheIntegration.cpp` reads `StorageSystem::_context` through a derived struct and counts `StackCache::insertAttempts()`: a hit makes no insert attempts.

To see whether reads go through the IO thread, compare `IoSystem::requestsIssued()` before and after the call, as `AsyncStorageTest.SyncQueryOverIoThread` and `QueryAfterStopIoIsSync` do. Package commits log one line each (see [Package commits, Debugging](../package-commits/index.md#debugging)).

## Limits and known issues

- **Async path** (verified at `f4ed2f8db`). Since [PR #180](https://github.com/Heliogrim/Heliogrim-Engine/pull/180) (`eb5a2cb1`), `StorageModule` owns an `IoSystem` (`Engine.IO.Dispatcher`) on the IO thread: local-file stages use `IoFileBlob` (one fiber park per read or write) while it runs and `LfsSyncBlob` after `stopIo()`; large archive ranges stream through `WindowedBlob` (8 MiB); `queryAsync`/`mutateAsync` run the call as a scheduler task. A query racing `stopIo` can still cache an IO-backed stage whose reads come back empty (`shortcut:` in `StorageModule::stopIo`).
- **No game runtime storage.** `GameEngine` never calls `StorageModule::setup`.
- **Windows only for files.** `LfsSyncBlob` and the IO backends are Win32; on other platforms `LfsSyncBlob` is a stub (size -1, every call fails), so file queries fail with `AccessError`. The POSIX work is W03.14 on the [storage work page](../../topics/storage-streaming/work.md).
- **No byte cache across queries.** Each archive query refetches its window; byte residency belongs to the residency manager ([storage design](../../topics/storage-streaming/storage-design.md) 2.9).
- **Shader reads go through storage but are untested in the editor.** `ShaderReadTest` covers `readTextViaStorage`; the editor shader-load check for [#24](https://github.com/Heliogrim/Heliogrim-Engine/issues/24) was still open when #169 merged.
- **Count bound, not a budget.** 512 entries, LRU over unheld entries, `O(n)` scan on eviction (`shortcut:` in `StackCache::insert`).
- **Per-primary mutexes leak** (one per storage ever locked, `shortcut:` in `lockOf`).
- **Stacked removal is missing.** Removing a file or memory storage that backs a package asserts.
- **`StorageActionResolver::invalidateQuery` / `invalidateMutation`** were `todo_panic` at `a7252c7f`; at `f4ed2f8db` they no longer exist. Type chains do not change at runtime.
- **The archive-over-memory "mutation" chain is registered as a query.** `initActionResolver` registers `staticArchMem2ArchMut` with `QueryStaticGen`, so it lands in the query table with target `StorageReadWriteArchive`; `mutate(ArchiveStorage)` over a bare memory storage has no static chain.
- **No mutation compaction.** Each mutation commits its own staged deltas; there is no merge or ordering of concurrent intents beyond the exclusive lock.

## Changing it

- **Start at** `StorageSystem.hpp` for the API, `Details/ExtendedStorageSystem.cpp` for locking and invalidation, `Action/QueryStaticGen.hpp` and `Store/StackCache.cpp` for the cache, `Engine.Storage.Boot/Action/*` for what each stage opens.
- **Tests**: `Heliogrim-Engine.Storage.Test` (97 tests at #169; at `f4ed2f8db` also `AsyncStorageTest`, `WindowedBlobTest`, `BlobReplaceTest`, `CommitIntegrationTest` (run once sync and once over the IO thread) and `StorageNameTest`; `StackCacheTest` unit tests, `StackCacheIntegration` for prefix reuse, invalidation, removal races and concurrent readers, `ShaderReadTest`, `LfsSyncBlobTest`, `RegistryNegativePaths`, type resolution) and `Heliogrim-Engine.Storage.Package.Test`. Test files live under a per-process scratch root that is swept at start and exit.
- **Keep** invalidation inside the exclusive lock and after the commit; a query must never cache pre-commit bytes. Keep cursor resources out of the cache. Keep every new scope-guard declared after the lock it depends on, so it runs before the lock opens.
- **Concurrency changes** to `StackCache` or the per-primary locks follow the `verifying-concurrency` workflow in the engine repository.
