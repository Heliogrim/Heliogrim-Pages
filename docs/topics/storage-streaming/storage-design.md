# Storage (Design)

**Status**: design, draft 2026-11-09. Section 1 is work chunk [W03.1](work.md) (issue [#85](https://github.com/Heliogrim/Heliogrim-Engine/issues/85), absorbs [#24](https://github.com/Heliogrim/Heliogrim-Engine/issues/24)). Section 2 is work chunk [W03.3](work.md) (same issue): the async request path and the IOCP backend. Section 3 is work chunk [W03.8](work.md) (issue [#234](https://github.com/Heliogrim/Heliogrim-Engine/issues/234)): crash-safe package commits, accepted by the owner 2026-11-26 (hardening 3.8a added on request). Builds on the [storage exploration](storage-exploration.md) and the [affine threads design](../concurrency-fibers/affine-thread-design.md) (sections 8, 10, 12, 14a). The implementation plans live untracked in the engine checkout (`docs/superpowers/plans/2026-11-09-resolved-stack-reuse.md`, `docs/superpowers/plans/2026-11-09-async-storage-iocp.md`).

Markers: **Decided** = owner decision (the [work page](work.md) Decisions table). **Proposal** = this document's call, open to correction. **Builder's call** = left to the implementer.

## 1. Resolved-stack reuse

### 1.1 What the code does today (checked 2026-11-09, branch `feat/affine-threads`)

The exploration says "the resolver stack is rebuilt on every call". The check splits that claim in two:

- **The type-level chain is already cached.** `StorageActionResolver::resolveQuery` and `resolveMutation` look up an `ActionResolutionFactory` in `ActionTypeResolutionCache`, keyed by `ActionTypeInfo` (target resource plus the storage type of each stage), and build one only on a miss. This part needs no work. Its `invalidateQuery` and `invalidateMutation` are `todo_panic` but nothing calls them, and nothing needs to: types do not change at runtime.
- **The runtime stage state is rebuilt on every call.** `StorageSystem::fetchQuery` builds a fresh `QueryDynamicGen`. `acquire` runs every stage's `acqFn` from the primary storage up: `LfsBlob` opens a new `std::fstream` (`LfsSyncBlob`), `BlobPack` re-parses the package header, linker and footer from that blob, `PackArchive` builds a `StorageReadonlyArchive` view at the linked offset. Each stage registers its object in `Context::objectStore` and its lock-holding `ExclusiveIoResource` in `Context::accessStore`, both keyed by the `IStorage`. `release` drops both again. Nothing survives the call.
- **Overlapping calls on one chain fail.** `StorageSystem` owns a single `Context` without a lock, and `ResourceAccessStore::add` asserts that the storage key is absent. Two queries that overlap in time on the same storage, or on two archives of the same package (both acquire the package stage), hit that assert. Today this does not show because all storage I/O runs synchronously, one call at a time.
- **The per-call `ExclusiveIoResource` locks never contend**, because each call creates its own. They protect nothing across calls.
- `Access/SharedReadIoResource.hpp` exists as an empty file, added in the working tree but not committed.

So "reuse the resolved stack" means: keep the stage objects (open blob, parsed package, archive view) alive across calls, share them between concurrent readers, and drop them when a commit makes them stale.

### 1.2 Stage key per resolver

**Decided** (Q03.1): cache per resolver stage, reuse the longest cached prefix, never a flat key. **Proposal** for the key: `StageKey { const IStorage* storage; type_id resource; }`.

- *The URL part a stage consumed* is the `IStorage` instance. The registry maps one URL to one storage (`file+editor://shader/x.asl` → `LocalFileStorage`, `package://<guid>` → `PackageStorage`, `archive://<guid>` → `ArchiveStorage`), so the storage's identity is the consumed URL part, already resolved.
- *The resolver type* is fixed by the storage type plus the resource type (`StageTypeInfo { storage, resource }`).
- *The action type* is folded into the resource type: a query yields `const LfsSyncBlob`, `const ReadonlyPackage`, `StorageReadonlyArchive`; a mutation yields the read-write types.

| Resolver (`Engine.Storage.Boot/Action`) | Query stage key | Cached object | Below it |
|---|---|---|---|
| `LfsBlob` | (`LocalFileStorage`, `const LfsSyncBlob`) | open `LfsSyncBlob` | nothing (primary) |
| `MemBlob` | (`MemoryStorage`, `const ByteSpanBlob`) | blob view over the memory | nothing (primary) |
| `BlobPack` | (`PackageStorage`, `const ReadonlyPackage`) | parsed package (header, linker, footer) | the blob stage of the backing file or memory |
| `PackArchive` | (`ArchiveStorage`, `StorageReadonlyArchive`) | archive view (offset, size, type) | the package stage |
| `BlobArchive` | (`ArchiveStorage`, `StorageReadonlyArchive`) | archive view over a whole blob | the blob stage |

**Proposal**: only query stages are cached. Mutation stages are rare, exclusive and short-lived; they keep being built per call. That keeps the read-write types out of the cache and keeps the change to the read path.

### 1.3 Structure

```hg-diagram
flowchart LR
    G["IoQueryGuard"] -->|Arci| A["ResolvedStage<br/>archive view"]
    A -->|Arci below| P["ResolvedStage<br/>parsed package"]
    P -->|Arci below| B["ResolvedStage<br/>open blob"]
    C["StackCache<br/>StageKey → Arci&lt;ResolvedStage&gt;"] -.-> A
    C -.-> P
    C -.-> B
```

- **`ResolvedStage`** (`Engine.Storage.Action/Store/ResolvedStage.hpp`): `{ StageKey key; Arci<IStorage> storage; meta::WithType<Rc<IoResourceAccessorBase>> access; Arci<ResolvedStage> below; }`. Immutable after creation, `Arci`-counted. It keeps the stage below it alive, so a chain stays whole for as long as anyone holds its top.
- **`StackCache`** (`Engine.Storage.Action/Store/StackCache.{hpp,cpp}`), owned by `StorageSystem` in place of `Context`'s two stores for queries: `find(StageKey) -> Opt<Arci<ResolvedStage>>`, `insert(Arci<ResolvedStage>)`, `invalidateFrom(const IStorage* primary)`. The map is a `DenseMap` (ankerl, per the pointer sets exploration) under a `concurrent::SpinMutex` taken through a `SpinLock` guard, held only for lookups and inserts, never across I/O.
- **Lookup with prefix reuse**: `QueryDynamicGen::acquire` walks the chain from the top. On a hit it stops. On a miss it recurses to the stage below, then runs only this stage's `acqFn` with the below stage's access as input and inserts the result. A request for archive `A` in package `P` after any earlier query of `P` resolves only the archive stage. Two fibers that miss the same key at once may both build it; the second `insert` returns the first entry and drops its own (**Builder's call** whether to dedupe more cleverly; correctness only needs "first insert wins").
- **Query `acqFn` and `relFn`**: the query `acqFn` of each resolver stops touching `Context::objectStore` and `accessStore` and returns its accessor. A query `relFn` no longer drops anything; releasing a guard drops its `Arci` to the top stage.

### 1.4 Locking and lifetime

- **Proposal**: one `FiberSharedMutex` per primary storage (the bottom of a chain), kept in the `StackCache` next to the entries. A query guard holds it shared from acquire to release. A mutation holds it exclusively from acquire through commit and invalidation. A commit therefore never runs while a reader is inside the chain, and a reader never sees a half-written package.
- **Invalidate after commit, under the write lock** (exploration section 3; decided in the work page code design). A mutation runs: lock exclusive → acquire read-write stages (uncached) → exec → release (the package or archive `relFn` commits) → `invalidateFrom(primary)` → unlock. A query that waits on the lock then misses and rebuilds from the committed bytes. A query can no longer re-cache pre-commit data, because it cannot run between the commit and the invalidation.
- **Invalidation rule, one for all resolvers**: a commit invalidates every cached stage whose chain bottoms out at the mutated primary storage. That is "the mutated stage and every stage above it" with the mutated stage taken as the lowest stage written. Per resolver: a blob mutation invalidates the blob stage and any package and archive stages parsed from it; a package mutation invalidates the package, its blob stage and all its archives (the linker may move every offset); an archive mutation commits through its package, so the same set. Rebuilding a blob stage costs one file open, which is cheaper than reasoning about which offsets moved.
- **Cached handles held by live guards** (exploration problem 3): invalidation only removes entries from the map. A guard that still holds the chain keeps its objects alive through `Arci`; the handle closes when the last holder lets go. With the shared lock this cannot happen across a commit anyway, so no epoch counter is needed.
- **Concurrent readers on one blob**: `LfsSyncBlob` reads through one `std::fstream` with a seek position, so two readers sharing a cached blob stage race on the position. **Proposal**: `LfsSyncBlob::read` holds a `FiberMutex` around its seek and read. W03.3 replaces the stream with positional overlapped reads, which need no lock; the mutex goes then.
- `SharedReadIoResource` (the empty stub) becomes the access resource of cached query stages: `acquireReadonly` hands out accessors without an exclusive lock, since the per-storage shared mutex already orders readers against writers. **Builder's call** whether to fill the stub or reuse `ExclusiveIoResource` with the lock skipped; the stub is the clearer name.

### 1.5 Size bound

Every cached blob stage of a local file holds an open file handle. The editor auto-indexes every asset file, so an unbounded cache would hold thousands of handles. **Proposal**: a count bound, `StackCache::kMaxEntries = 512`, evicting the least recently used entry that no guard holds (`Arci` use count of one, the cache's own). Entries held by a guard are never evicted. This is a stopgap: W03.3 and the residency manager (S03 code design) own real budgets.

`StorageSystem::removeStorage` calls `invalidateFrom` for the removed storage, so a removed file never keeps a cached handle.

### 1.6 Issue #24

The hard-coded path in #24 is gone: `read_shader_file` (`Engine.Graphics.Render.Subpass/Impl/__tmp_helper.hpp`) now looks up `shader/<name>` under the project and editor asset paths from the config. What is left is that shaders bypass storage: the helper opens a `std::ifstream` itself. **Proposal**: `read_shader_file` queries `file+project://shader/<name>`, then `file+editor://shader/<name>`, through `StorageSystem::requestStorage` and `query`, and returns the blob's bytes. Shaders then hit the stack cache like any asset, the same reader works for packaged builds once shaders move into archives, and a test pins it. The `R:\...` paths in `Engine.Graphics.RenderGraph/test.cpp` belong to a test that is not built; they stay out of scope.

### 1.7 Tests (`Engine.Storage.Test`)

| Test | Proves |
|---|---|
| `StackCacheFixture.RepeatedQueryResolvesOnce` | two queries of one archive build each stage once (count `acqFn` calls through a test resolver) |
| `StackCacheFixture.ArchiveReusesPackagePrefix` | a query of archive `B` after archive `A` in the same package builds only the archive stage |
| `StackCacheFixture.MutationInvalidatesAfterCommit` | after a package mutation, the next query sees the new archive and rebuilds the package stage |
| `StackCacheFixture.GuardKeepsInvalidatedChainAlive` | a chain taken out of the cache stays valid while its holder lives |
| `StackCacheFixture.OverlappingQueriesShareStages` | two guards on archives of one package at the same time; no assert, one package stage |
| `StackCacheFixture.EvictsOnlyUnheldEntries` | at the bound, an unheld entry goes, a held one stays |
| `StackCacheFixture.RemoveStorageDropsEntries` | `removeStorage` leaves no cached stage for that storage |
| `ShaderReadTest.ResolvesThroughStorage` | `read_shader_file` returns the bytes of a shader under the editor asset path via storage (closes #24) |

### 1.8 Left for later

- Async acquisition and batched reads (W03.3); the `FiberMutex` in `LfsSyncBlob` goes with it.
- Budgets by resource class instead of a count bound (residency manager).
- Caching mutation stages.
- Mutation compaction rules (exploration open question); unchanged by this section.

### 1.9 As built (W03.2, 2026-11-10)

Engine branch `feat/storage-stack-cache` (13 commits; reworked 2026-11-11 after the owner review and a branch review; merged into `feat/wip` by PR #169 on 2026-11-13). Where the build departs from 1.2 to 1.7:

- **Shared lock per call, not per guard.** `execQuery` holds the per-primary `FiberSharedMutex` shared for the duration of one call; a `fetchQuery` guard itself holds no lock. A storage call nested inside another storage call's callback on the same primary takes the lock again on the same fiber and deadlocks once a writer waits (a mutation nested in a query deadlocks at once). Marked `shortcut:` at `execQuery` and `execMutation`; no production caller nests today. Tracked as a bug in engine issue #166.
- **Locks are never freed.** `_locks` keeps one `FiberSharedMutex` per storage ever locked, because `lockOf` hands out a reference that a fiber locks after the map's spin lock is released. Shared-owned mutex handles would lift this if storages churn.
- **Removal completes before it returns.** `removeStorage` takes the primary's exclusive lock first, so running actions drain; then it re-checks that the URL still names the same storage (a concurrent removal yields `None`), unregisters, marks the storage retired (`IStorage::retire`, guarded by that lock) and invalidates its chains. A query or mutation that holds the storage's `Arci` from before and locks afterwards sees the retired flag and fails with `AccessError` without caching anything. When the call returns, nothing of that storage is cached and nothing can be cached again.
- **Mutations invalidate on every exit.** The invalidation runs from a scope guard declared after the exclusive lock, so a failed acquire or a throwing commit still drops the chain before the lock opens. Mutations on a primary only ever run under that primary's exclusive lock, so no stale entry can be cached between commit and invalidation. A query's release runs from a scope guard too, so its chain is dropped before the shared lock opens.
- **Cursor resources are not shared.** An archive keeps a per-reader read cursor, so a cached archive stage shared by concurrent queries moved each other's position (found by the bad-path tests: wrong bytes under concurrent reads). Stages of a cursor resource (statically: `seek`/`tell`; dynamically: the resource type is an `Archive`), and every stage above one, are built per query and never inserted. Blob and package stages stay shared; building an archive view over a cached package is cheap.
- **Keys use the exact accessor type** on the static path (`Rc<IoResourceAccessor<T>>`, so `T` and `const T` differ), and static and dynamic chains no longer share nodes. The dynamic path type-checks what it reuses; a `T` / `const T` collision there fails the query with `IllegalTypeError` instead of reinterpreting the node.
- **Cached local files stay open.** A cached `LfsSyncBlob` keeps its `fstream` open until eviction or invalidation: without `FILE_SHARE_DELETE`, an external atomic save of that file fails while the engine runs, and changes made outside the engine are not detected. Section 2's `IoFileBlob` on Win32 handles replaces it; file watching is out of scope. The blob clears its stream state on every call, so one short read does not poison the shared blob.
- **#24 uses absolute paths.** The registry does not resolve relative `file+editor` / `file+project` URLs: `EditorReadOnlyRepository` ignores its base path, and `ProjectFileSystemRepository` prefixes the project root (not the asset path) and only in the editor environment. `readTextViaStorage(system, scheme, absolutePath)` therefore takes an absolute path; `read_shader_file` builds the two candidates from `eLocalAssetPath` as before. Relative resolution is a separate repository change.
- **`LfsSyncBlob`** falls back to a read-only open when the file is not writable, so read-only shader and asset files still load; `write` and `trim` assert on such a blob.
- **Tests** count `StackCache` insert attempts instead of `acqFn` calls: a repeated query and a sibling archive both make 0 (blob and package hit, the archive is per query). The storage suite has 97 tests, writes files only under a per-process scratch root that is swept at start and exit, and covers the bad paths first: retired-storage rejection, removal waiting for in-flight queries, exactly one winner when two removals race, failed builds, mutation isolation between primaries, concurrent readers and readers against a writer, and missing, relative, directory, unknown-scheme and read-only files. `readTextViaStorage` rejects relative paths, directories and schemes without a repository, and shader `#include` names cannot leave the asset roots.
- Found on the way: `#pragma push` / `pop` in `Engine.Resource.Package/Linker/Indexed.hpp` leaked `pack(1)` into later headers, so struct layouts differed between translation units. Fixed in its own commit.

## 2. Async request path and IOCP backend

### 2.1 What the code does today (checked 2026-11-09, branch `feat/affine-threads`)

- All six `queryAsync` and `mutateAsync` overloads in `StorageSystem.hpp` are `todo_panic`, and nothing calls them.
- File I/O is `LfsSyncBlob`: one `std::fstream` per blob, opened in its constructor, read with seek plus read. A read blocks the worker that runs it.
- Parsers read in small pieces. `package::readHeader`, `readLinker` and the footer check do one `Blob::read` each. `StorageReadonlyArchive` reads every serialised value with its own `Blob::read` call at `_baseOffset + _cursor`. If every `Blob::read` became a request, walking an archive would park the fiber once per field.
- `Engine.IO.Dispatcher` holds the `IoThread` skeleton from W02.3. It creates a completion port with concurrency 1, its waker posts `wake_key`, the loop calls `GetQueuedCompletionStatusEx` for up to 64 entries, and it asserts on any other key. Nothing starts it yet. The old `Dispatcher` class next to it is a stub, and nothing references it.
- `Future<T, E>` and `Promise<T, E>` exist, and `await(Future)` returns `Result<T, Fail<E>>`. `await` parks a fiber on a worker and blocks a plain thread on an atomic wait. On an affine thread it asserts. Storage locks are fiber-aware: `ExclusiveIoResource` uses `FiberMutex`, and no `std::mutex` is left in `Engine.Storage.*`, `Engine.Resource.*` or `Engine.Assets.*`. That settles the check handed over in affine design section 12.
- Package layout: `docs/packages.pdf` (January 2023) matches the code's section order: header, index, meta, body, compression data, footer. Per **Decided** Q03.4, the code is the reference where the two differ. Archives sit at `sizeof(PackageHeader) + linked.data.offset`, and the footer is the last `sizeof(PackageFooter)` bytes.

### 2.2 Shape

```hg-diagram
flowchart LR
    F["Fiber<br/>queryAsync / Blob::read"] -->|submit batch| Q["IoQueue<br/>priority, FIFO batches"]
    Q -->|post| T["IoThread<br/>issue up to budget"]
    T -->|ReadFile / WriteFile overlapped| OS["Windows IOCP"]
    OS -->|completion packet| T
    T -->|resolve batch promise| F
```

The fiber does the CPU work: parsing, walking archives, building objects. The IO thread only moves byte ranges, and it never runs a callback (affine design section 12). The interface follows DirectStorage (**Decided** Q03.2): file ranges, batch submit, FIFO completion per queue, cancellation by tag, and a compression field.

| Type (`Engine.IO.Dispatcher`) | Contract |
|---|---|
| `IoFile` | An overlapped file handle associated with the port, `Arci`-counted, closed by its last holder. `IoSystem::open(path, IoOpenMode)` returns `Future<Arci<IoFile>, IoError>` and runs `CreateFileW` on the IO thread, since an open can block (network shares, antivirus). |
| `IoRequest` | `{ IoOp op (eRead, eWrite); Arci<IoFile> file; u64 offset; std::span<_::byte> buffer; IoCompression compression = eNone; u64 tag = 0; Arci<void> keepAlive = {}; }`. `buffer` must stay alive until the batch future resolves. A non-empty `keepAlive` is held by the batch until the request completes (**Decided** Q03.6, section 2.4). |
| `IoCompletion` | `{ IoStatus status (eDone, eShort, eCancelled, eFailed); u32 bytes; u32 osError; }`, one per request, in request order. |
| `IoQueue` | Created by `IoSystem::createQueue(IoPriority)`. `submit(Vector<IoRequest>) -> Future<Vector<IoCompletion>>` gives one future per batch. `cancel(u64 mask, u64 value)` cancels every request whose `tag & mask == value`. Batch futures of one queue resolve in submission order. |
| `IoSystem` | Owns the `IoThread`, the backend and the in-flight budget: `start()`, `stop()`, `open`, `createQueue`. |
| `IoBackend` | `issue(slot)`, `cancel(slot)`, `harvest(OVERLAPPED_ENTRY)`. `IocpBackend` issues overlapped `ReadFile` / `WriteFile`. `BlockingBackend` runs the same calls synchronously on the IO thread; it serves as the fallback, the test double and the throughput baseline. |

- **Priority belongs to the queue, not the request** (**Proposal**, deviating from the work page's `IoRequest` row). DirectStorage puts priority on the queue, and FIFO completion per queue only makes sense if one queue has one priority. The four levels stay **Decided**: `IoPriority { eLow, eNormal, eHigh, eRealtime }`.
- **Destination is host memory only** in this chunk. The GPU destination (W17, W18), a memory source and a cache-key source get added as variant alternatives later. A caller that builds a host request does not change when they arrive.
- **Compression**: only `eNone` is accepted. Any other value fails the request with `eFailed` until W03.5 picks a codec.

### 2.3 The IO thread loop

- `submit` posts the batch to the IO thread (`AffineThread::postDetached`) and returns the batch future. The fiber then decides whether to `await` it.
- On the IO thread, each queue keeps a FIFO of pending requests. While `inFlight < kMaxInFlight`, the thread issues the next request from the highest-priority non-empty queue. Within one priority level it takes queues round-robin. **Decided** (Q03.5): `kMaxInFlight = 64` as the starting value, measured and retuned in the W03.4 benchmark. **Superseded by W03.6** (2026-11-24): `IoLimits` with a 32-request cap and a 2 MiB in-flight byte budget, both settings ([storage exploration](storage-exploration.md) 6.4).

Why there is a cap, and why 64:

- **Priority only applies to requests that are still pending.** Once a request is issued to the OS it cannot be reordered or preempted. If the IO thread issued everything at once, a high-priority read submitted a moment later would queue behind every low-priority read already in the drive. The cap is the size of that non-preemptible window. A small cap keeps priorities responsive, and a large cap keeps the drive busy.
- **The drive needs some depth to reach its throughput.** NVMe drives reach full random-read throughput only with several requests outstanding. Small reads need tens, and large sequential reads need only a few. This document has not measured where the curve flattens on the target drives; 64 is the usual order of magnitude for one submitting thread.
- **64 matches the skeleton's harvest size.** `IoThread` collects up to 64 completions per `GetQueuedCompletionStatusEx` call, so with a cap of 64 one wake can harvest every outstanding request.
- **A higher cap costs no memory, only priority response.** Buffers belong to the caller, and a slot is one `OVERLAPPED` plus bookkeeping.
- **Decided** (Q03.5), **only if measurements show inversion**: reserve part of the budget for `eHigh` and `eRealtime`, for example low and normal together may hold at most 48 of the 64 slots. A high-priority read then always finds a free slot without waiting for a low-priority read to finish.
- Each issued request owns a slot that embeds its `OVERLAPPED`. The completion key is the slot's backend tag, and `wake_key` stays reserved. A harvested completion fills in the request's `IoCompletion`, frees the slot and issues the next pending request. When the last request of a batch finishes, the batch is marked done. The queue then resolves done batches from its front only, so batch futures resolve in FIFO order.
- `FILE_SKIP_COMPLETION_PORT_ON_SUCCESS` and handling a synchronous success inline: **Builder's call**.
- **Buffered overlapped I/O first** (**Proposal**). The work page asks for unbuffered, sector-aligned reads. But `FILE_FLAG_NO_BUFFERING` needs the offset, size and buffer address all aligned to the sector size, while package and archive ranges are arbitrary. Unbuffered I/O would therefore need bounce buffers or outward rounding. That code is only worth it once W03.5's numbers show a gain, so the open mode keeps a `eUnbuffered` flag that later work can turn on. **Done in W03.6** (2026-11-24): package files open unbuffered and `IoFileBlob` rounds misaligned reads out through a bounce buffer ([storage exploration](storage-exploration.md) 6.4).
- **Pressure**: the in-flight budget is the only bound. Like the inbox, a submit never blocks (affine design section 8). Pending depth goes into a counter for S04.

### 2.4 Cancellation

`cancel(mask, value)` posts to the IO thread. Matching requests that were never issued complete as `eCancelled` immediately. For matching requests already issued, the thread calls `CancelIoEx(file, &slot.overlapped)`, and their completion still arrives through the port: as `eCancelled` on `ERROR_OPERATION_ABORTED`, or as `eDone` if the read won the race.

**Contract**: once a batch future has resolved, the OS writes nothing more into that batch's buffers. "Cancellation observed" means the future resolved. That is the only point where the guarantee can hold, because an issued overlapped read writes until its completion packet arrives. **Dropping the future does not cancel the batch.** If a caller destroys the batch future without awaiting it, the requests keep running to completion and their results are discarded. The reasons:

- **Cancelling on drop cannot make the buffer safe at the moment of the drop.** `CancelIoEx` only asks the OS to stop. An issued read can still write into its buffer until its completion packet arrives, which is some time after the drop. For a drop to be safe, the future's destructor would have to wait for that packet. A destructor that waits would park the fiber invisibly in the middle of scope cleanup, and on an affine thread it would hit the `await` assert.
- **The buffer is what matters, not the future.** The real hazard is a caller that drops the future and then frees or reuses the buffer while the OS is still writing into it. With or without cancel-on-drop, the buffer must stay alive until the batch completes.
- **A drop is the wrong place to signal intent.** Cancellation has its own explicit call, `cancel(mask, value)`. Futures are also moved and dropped in ordinary code (for example a `then` chain that ignores the result), and a side effect hidden in the destructor would surprise there.

So the rule is: the caller keeps every `buffer` alive until the batch future resolves. To cancel, call `cancel` and then await the future. The batch holds its own references to its `IoFile`s, so the files stay open while the batch runs. The IO thread keeps each batch until it completes. In debug builds, `IoSystem::stop` asserts if a batch would be destroyed unresolved.

**Decided** (Q03.6): the plain rule above is a lifetime contract that the compiler cannot check, so a caller that breaks it corrupts memory. Therefore `IoRequest` carries an optional owner of its buffer (`Arci<void> keepAlive`), held by the batch until the request completes. A dropped future with an owned buffer is then always safe, at the cost of one reference count per request. `IoFileBlob` would not use it, because it awaits every read; prefetch and streaming clients would.

### 2.5 Blobs over the IO thread

- **`IoFileBlob : Blob`** (`Engine.Resource.Blob/File/IoFileBlob.{hpp,cpp}`) holds an `Arci<IoFile>` and a queue. `read` and `write` submit one request and `await` it. On a fiber that parks the fiber, not the worker. `trim` posts `SetFileInformationByHandle` to the IO thread. `size` is read once (`GetFileSizeEx`, on the IO thread) at construction, then kept current by writes past the end and by `trim`; `Blob::size` is `noexcept` and must not park. All existing parsers keep working unchanged: every `Blob::read` costs one park.
- **Package parse cost**: three parks (header, index, footer), paid once per cached package stage (section 1). **Proposal**: no speculative window in the first version. Affine design section 12 expected one, but W03.1 already makes the parse a one-time cost. Add it if the trace shows package opens on a hot path.
- **`WindowedBlob : Blob`** (`Engine.Resource.Blob/WindowedBlob.{hpp,cpp}`) wraps a source blob, a base offset, a size and a window size. It is created per guard. The first read fetches the window that contains the offset; reads inside that window are memory copies, and a miss fetches the next window (one park each). **Proposal**: `kArchiveWindow = 8 MiB`. Any archive up to that size is resident after one park, so walking it touches only memory (affine design section 12). A larger archive (cell and level archives) streams window by window. Bulk binary data (micropolygon pages, 8K textures) never goes through this path; W17 and W18 page it.
- **Where the residency lives**: the `PackArchive` and `BlobArchive` query stages build `StorageReadonlyArchive` over a `WindowedBlob`, one per accessor. The cached stage from section 1 keeps only the linked range (offset, size, type). Bytes are therefore never cached across queries (affine design section 12, "no cross-query cache in the first version"). Byte caching belongs to the residency manager.
- **Which blob a stage uses**: once `IoSystem` runs, the `LfsBlob` query and mutation stages build an `IoFileBlob`. `LfsSyncBlob` stays for tools and tests that run without the IO thread. The `FiberMutex` from W03.2 task 1 then guards only that sync path.
- **Writes take the same path** (affine design section 12): `IoFileBlob::write` submits an `eWrite` request, so a package commit parks its fiber instead of blocking a worker.
- **Affine threads never call storage.** `await` already asserts there. The platform thread, the IO thread and the audio device thread must post such work to a fiber. The editor import already runs outside the input tick (commit `8f5b27cc`).

### 2.6 `queryAsync` and `mutateAsync`

Each overload becomes `async([storage, fn] { guard = fetchQuery(storage); return guard(fn); })`. The whole body runs as a scheduler task, and its blob reads park that fiber. The overloads return `Future<Result<R, async_..._error>>` as they are declared today. The `todo_panic` calls are removed. The sync `query` and `mutate` use the same blobs: on a fiber they park, and on a plain thread (boot, tests) they block that thread. No separate async stage machinery is needed.

### 2.7 Ownership and shutdown

- `StorageModule` (`Engine.Storage`) owns the `IoSystem` (**Proposal**). Storage is the only client in this chunk, and the module already exists in both engines. The audio and transfer-queue clients (affine design section 11) can take a reference later.
- `IoSystem::start` runs in `StorageModule::setup`, before `boot::initStorage` indexes any asset. `GameEngine` never calls `_storage.setup` today (checked 2026-11-09), so the game runtime keeps the `LfsSyncBlob` path until it does; wiring storage into the game engine is not part of this chunk. `stopIo()` on a never-started `IoSystem` is a no-op. `EditorEngine::stop` and `GameEngine::stop` call `_storage.stopIo()` next to `_platform->tidy()`: after every module has been destroyed, and before `_resources->destroy()` and `_scheduler->destroy()`. The IO thread's final drain resolves promises, and that needs a live scheduler (affine design section 6).
- Stop order inside `IoSystem::stop`: cancel all requests → keep the loop running until every in-flight slot has completed → stop the affine thread. In-flight buffers therefore never outlive their batch.
- The `Dispatcher` stub (`Engine.IO.Dispatcher/Dispatcher.{hpp,cpp}`) is deleted.

### 2.8 Tests

| Test (`Engine.IO.Dispatcher.Test` unless noted) | Proves |
|---|---|
| `IoSystemTest.ReadBatchReturnsBytes` | a batch of 16 reads at mixed offsets fills each buffer with the file's pattern; completions come back in request order |
| `IoSystemTest.WriteThenReadRoundTrips` | an `eWrite` batch, then an `eRead`, returns the written bytes |
| `IoSystemTest.ShortReadAtEndOfFile` | a read past EOF gives `eShort` with the right `bytes` |
| `IoSystemTest.BatchesResolveFifoPerQueue` | three batches on one queue resolve in submission order, even when the first is the largest |
| `IoSystemTest.ThousandRequestsHonourPriority` | 1,000 requests over three queues (low, normal, high) submitted at once: the mean completion rank of high < normal < low; a probe fiber keeps running during the run (no worker blocked) |
| `IoSystemTest.CancelledBufferUntouchedAfterResolve` | 64 large reads into sentinel buffers, cancelled by tag: after the future resolves, the buffers of `eCancelled` requests still hold the sentinel 50 ms later |
| `IoSystemTest.StopDrainsInFlight` | `stop()` with requests in flight returns after all of them complete; no completion arrives afterwards |
| `IoSystemTest.BlockingBackendMatchesIocp` | the same batch on both backends gives identical bytes and statuses |
| `WindowedBlobTest.SmallRangeIsOnePark` (`Engine.Storage.Test`) | an archive range below the window size triggers exactly one source read |
| `WindowedBlobTest.LargeRangeStreamsWindows` | a 20 MiB range read end to end triggers three source reads |
| `AsyncStorageTest.QueryAsyncReadsArchive` (`Engine.Storage.Test`) | `queryAsync` of an archive in a file-backed package returns the archive's bytes; no `todo_panic` is reachable in `Engine.Storage.*` |
| `AsyncStorageTest.MutateAsyncCommits` | `mutateAsync` adds an archive; a following query sees it |

Measurement (in the PR, not in a test): IOCP versus `BlockingBackend` throughput on the developer NVMe for 64 KiB and 1 MiB random reads, with the hardware stated (issue #85 done-when).

### 2.9 Left for later

- Unbuffered aligned I/O (behind `eUnbuffered`), a speculative header window, coalescing of adjacent ranges. All three need W03.5's measurements first; the exploration says queue depth matters more than ordering on NVMe.
- Codecs, GPU destinations, DirectStorage, io_uring, the remote cache tier.
- Per-client in-flight budgets beyond the per-system `kMaxInFlight`; the residency manager owns those.
- Byte caching across queries (residency manager).

### 2.10 Revalidated against the merged stack cache (2026-11-13)

Checked on `feat/wip` at `f67477e6`, after PR #169. Still true as written in sections 2.1 to 2.7: the `IoThread` skeleton (asserts on any key but `wake_key`, harvests 64), the unused `Dispatcher` stub, the six `todo_panic` async overloads, `StorageModule` without an IO member, the stop order in both engines (`_platform->tidy()`, then `_resources->destroy()` and `_scheduler->destroy()`), `GameEngine` never calling `_storage.setup`, `hg::async` in `Engine.Async/Future/Async.hpp`, and `StorageReadonlyArchive` reading through a `cref<Blob>`. Changes this section makes to 2.5 and the plan:

- **Branch base is `feat/wip`**, where the stack cache landed; the PR targets `feat/wip`, as the W02 and W03.2 PRs did.
- **Archive stages are already built per query** (1.9, "Cursor resources are not shared"). The archive accessor owns its `WindowedBlob` next to its `StorageReadonlyArchive` (archive base offset 0, size = linked size); the window source is the cached package's blob. There is no cached archive stage left to strip down to "offset, size, type".
- **No `IoFile` on `LocalFileStorage`.** The cached blob stage owns its `IoFileBlob` and with it the `IoFile`, so one handle per cached file stays under the 512-entry bound, and invalidation or eviction closes it.
- **Open flags** (**Proposal**): `FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE`, so a cached handle no longer blocks an external atomic save that uses POSIX rename semantics (`FileRenameInfoEx` with `FILE_RENAME_FLAG_POSIX_SEMANTICS`). A legacy `MoveFileExW(MOVEFILE_REPLACE_EXISTING)` over the cached file still fails with `ERROR_ACCESS_DENIED` while the handle is open (found in W03.4; the cached handle stays, since dropping it defeats the stack cache) (1.9, "Cached local files stay open"); `eRead` opens with `OPEN_EXISTING`, so a query never creates a missing file on the IO path (one of the W03.2 issue drafts); `eReadWrite` opens with `OPEN_ALWAYS`.
- **Blobs derive `InheritMeta<X, Blob>`** like `LfsSyncBlob`.
- **The stages reach the `IoSystem` through `Context`** (which now also holds the `StackCache`) as `ptr<io::IoSystem> io`, null without the IO thread; `Engine.Storage.Action` links `Engine.IO.Dispatcher`.
- **#166 applies to the async overloads too**: awaiting `queryAsync` inside another storage callback on the same primary deadlocks like a nested sync call. This chunk adds no such caller.

### 2.11 As built (W03.4, 2026-11-13)

Engine branch `feat/async-storage` (8 commits, [PR #180](https://github.com/Heliogrim/Heliogrim-Engine/pull/180), merged into `feat/wip` 2026-11-16, head `eb5a2cb1`). Where the build departs from 2.2 to 2.10:

- **`keepAlive` is `Arci<IoKeepAlive>`**, not `Arci<void>`, because an intrusive `Arci<void>` cannot exist. Callers derive from `IoKeepAlive`. The batch releases it when the batch resolves, not when each request completes.
- **Aborted reads**: an `ERROR_OPERATION_ABORTED` that moved bytes reports `eShort` with the byte count. `eCancelled` always means zero bytes were written.
- **The local-file stages are typed `Blob`**, not `LfsSyncBlob`. Each call picks `IoFileBlob` when the IO system runs and `LfsSyncBlob` otherwise. One `eNormal` queue per cached `IoFileBlob`.
- **`stopIo()`** stops the IO thread, then clears the stack cache. A query that starts after the stop resolves sync stages. One already past the `running()` check can still cache an IO-backed stage after the clear, because `StackCache::clear` does not wait on the per-primary locks; its reads come back empty. This is accepted for now (ruling R29, a `shortcut:` in the code). `Context::io` is never nulled, because the IO system outlives the storage system and `running()` gates the choice.
- **IOCP slots** are registered in the slot map before `ReadFile`/`WriteFile` is called and erased again on a synchronous failure. A failed insert can therefore never free an `OVERLAPPED` that the kernel owns.
- **Archive ranges from the package linker** are checked for overflow and against the package size; a bad range fails the query with `AccessError`.
- **The async overloads return `Future<R, E>`**, because `hg::async` flattens the `Result`.
- **Tests run without a live drive measurement.** The Debug, page-cached sweep flattens at 16 in flight, but that is dispatch overhead. The cap stays 64 until W03.5 measures unbuffered reads.

## 3. Crash-safe package commits

Work chunk [W03.8](work.md) (issue [#234](https://github.com/Heliogrim/Heliogrim-Engine/issues/234)), written 2026-11-26 after the exploration ([storage exploration](storage-exploration.md) section 7) and the owner rulings Q03.11 to Q03.13. Stage 1 is copy and replace with no format change; it is executed as W03.9. Stage 2 is append and flip with a format bump; it is executed as W03.10, after W03.9 and after W01.2's versioned records (merged on `master` 2026-11-24, fixtures still open). Each execute chunk gets its own plan. Stage 1 is not a stopgap: it stays the compaction path of stage 2. The editor save flow and the cook's failure policy are deferred chunks (3.9).

### 3.1 Intent

- **Decided**: a commit is all-or-nothing for every package kind. After a failure, a kill or a power loss, the next open sees the old package or the new one, never a third state.
- **Decided** (owner, 2026-11-26): a failed save never closes or crashes the process. The failure goes back to whoever asked for the save, with a reason the user can act on (free disk space, close the locking process, disable the scanner, retry later, make a backup).
- **Decided** (owner, 2026-11-26): the edited objects in memory (editor assets, cook output) are the source of truth until a commit is durable. The storage change list is derived from them at save time, so a failed commit may drop its change list; the caller keeps its objects dirty and a retry rebuilds the change list. Storage never reports success before the new state is durable.
- **Decided** (Q03.13): no power-loss test. Power loss is taken to tear every write sequence in flight, so the design relies only on flush ordering: the old state stays valid until the single step that switches to the new one.
- **Non-goals**: protecting against filesystem damage itself; backups or version history (VCS owns those); block clone (noted as a compaction speed-up on ReFS, 7.6 of the exploration).
- **Anti-goals**: an in-place fallback when the safe path is unavailable; retrying a failed flush; any `assertrt` or `panic` on a path a disk, a lock or a scanner can reach.

### 3.2 Today (checked 2026-11-26, `master` `821780e01`)

- `releaseStaticPackMutation` (`Engine.Storage.Boot/Action/BlobPack.cpp`) calls `commit_package_changes` (`Engine.Storage.Package/Processor.cpp`) and asserts on its result. Stage release functions return `void`; `IoMutationGuard::error_type` holds `AccessError`, `IllegalArgumentError`, `IllegalTypeError`, `std::invalid_argument`, `std::bad_alloc` and `std::runtime_error`, none of which carries a commit failure back to the caller.
- `ExtendedStorageSystem::execMutation` holds the primary's stack lock from acquire until release has finished, and its `InvalidateOnExit` guard invalidates every cached stack over the primary after any mutation, failed ones included. Both the package and the file mutation stage reopen their objects per mutation and drop them afterwards.
- `resolveStaticPackBlob2PackMutation` creates a new package by writing header, linker and footer straight into the empty blob, each under `assertrt`.
- Memory-backed packages (`ByteSpanBlob` over a borrowed span) exist only in tests and boot wiring.
- `commit_archive_changes` reads the whole content region into one scratch buffer, moves the deltas out of the linker while it applies them, and rewrites the package from offset `sizeof(PackageHeader)`. `commit_package_changes` then writes index, header and tail, re-reads the whole file for the crc32 and writes footer and trim. Several steps `assertrt`.
- No blob flushes. `LfsSyncBlob` holds a `std::fstream`, which does not share delete; `IoSystem` opens with `FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE`. Mutations use `IoOpenMode::eReadWrite` (buffered) when the IO thread runs, `LfsSyncBlob` otherwise.
- Package diagnostics use codes `STO0001` to `STO0003` (`Engine.Storage.Package/Diagnostic/Codes.hpp`).

### 3.3 Commit failure as a value

- **Proposal**: `CommitError` in `Engine.Storage.Package` (or `Engine.Storage.Action` if the guard must name it; builder's call) carries:
    - `kind`: `eDiskFull`, `eLocked`, `eAccessDenied`, `eReadOnly`, `eUnsupportedVolume`, `eDamagedSource`, `eDeviceError`, `eFlushFailed`, `eUnknown`;
    - `scope()`: `eVolume` for `eDiskFull`, `eDeviceError`, `eFlushFailed`, `eUnsupportedVolume`; `eFile` for the rest. The cook threshold (3.9) and the editor toast both read it;
    - `path` of the package, the OS error code, `bytesNeeded` (for `eDiskFull`), the locking processes (pid and image name, best effort, see 3.5), and how long the rename was retried;
    - a diagnostic code: new `STO0004` `package-commit-failed` with the kind as a note, or one code per kind (builder's call; numbers are frozen once published).
- **Proposal**: stage release functions return `Result<void, CommitError>` (only the package mutation stage produces one today); `Mutation::release` returns the first error and still releases every stage below; `IoMutationGuard::error_type` gains `CommitError`, so `StorageSystem::mutate` on a package returns it. Callers that ignore it today must at least log it (builder lists them; the editor UI is W03.11). **Decided 2026-12-05** (owner): `CommitError` gains a kind `eRefused` for commits refused before any write (unknown archive type, Q01.4 extended; texture storage call 15); it carries the `SER 13` `save-refused` diagnostic, no second code.
- **Proposal**: on any commit error the `ReadWritePackage` object is dropped from the object store as today (`invalidate`), so the next mutation reopens the untouched file. The linker is never updated before the commit has succeeded.
- One log line per commit: package, old and new size, bytes written, ms, and the kind on failure.

### 3.4 Stage 1: copy and replace

Sequence for a file-backed package:

1. **Plan the layout in memory.** Compute the new offset of every live archive and the new index from the linker and its deltas, without changing the linker. Estimate the new size.
2. **Check space.** Free space on the volume below the new size plus a margin fails with `eDiskFull` and `bytesNeeded` before anything is written (`GetDiskFreeSpaceExW`). A disk-full error during the write maps to the same kind.
3. **Open a temp sibling.** `<package>.<random>.hgtmp` in the same directory, `CREATE_NEW`, sharing read and delete. A name clash retries with a new name. Stale temps from an earlier kill are removed when a package is opened for mutation (builder's call whether also at storage start).
4. **Stream the new package.** Header, then every live archive in order: unchanged ones copied from the old file in bounded windows (no whole-package buffer), changed ones serialized from their deltas; then index, tail and footer. The old file is read once in full; its crc32 is computed on the way and compared with the old footer, a mismatch fails with `eDamagedSource`. The new crc32 is computed over the bytes as they are written, so the re-read goes away. Every write result is checked.
5. **Flush the temp** (`FlushFileBuffers`). A failed flush fails with `eFlushFailed`; the temp is deleted, never flushed again (PostgreSQL's fsync lesson).
6. **Rename by handle** over the package: `SetFileInformationByHandle(FileRenameInfoEx)` with `FILE_RENAME_FLAG_REPLACE_IF_EXISTS | FILE_RENAME_FLAG_POSIX_SEMANTICS`. On a sharing violation or access denied: bounded retry (**proposal**: 5 tries over about 2 s; builder's call), then `eLocked` or `eAccessDenied`. Where POSIX semantics are not supported (FAT, exFAT, some network shares): close the temp and package handles, then `MoveFileExW(MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)` once, otherwise `eUnsupportedVolume` with the old file intact. Never in place.
7. **Flush the renamed file**, so the rename is durable. A failure here reports `eFlushFailed`, but the package on disk is already the new one; the caller must treat the save as failed and keep its objects dirty (a retry rewrites the same content).
8. **Close.** The temp handle is closed. The package and file mutation objects are dropped as today, so no handle adoption is needed; the next access reopens the package path, which now names the new file. A file blob is spent after the swap: it releases its old handle, and its reads, writes and further replaces fail.

Any failure in steps 2 to 6 deletes the temp and leaves the package untouched.

- **Blob shape (proposal)**: `Blob` gets `beginReplace() -> Result<Rc<Blob>, CommitError>` and `finishReplace(mref<Rc<Blob>>) -> Result<void, CommitError>`. `IoFileBlob` and `LfsSyncBlob` implement steps 3 and 5 to 8. **My call** for the memory blob: `beginReplace` returns an owned heap blob, `finishReplace` copies the finished image into the borrowed span in one write and trims (memory packages are not durable, so there is no crash meaning; they exist only in tests and boot). So there is one commit path and the in-place code in `Processor.cpp` is deleted. Builder's call if a separate interface fits the codebase better.
- **New packages (my call)**: creating a package goes through the same replace: the empty package image is written to a temp and renamed into place, so a kill during creation never leaves a file that is non-empty but unparsable. The three `assertrt` in `resolveStaticPackBlob2PackMutation` become `CommitError`s.
- **Readers during a commit (my call)**: `execMutation` keeps the primary's stack lock for the whole commit, flush and rename retries included. Queries on that package wait, as they already do for today's O(package) in-place commit, so stage 1 is no regression; stage 2 cuts the wait to O(change). Dropping the lock before flush and rename is not part of this design.
- **IO thread**: flush and rename are `IoSystem` operations, so a fiber parks instead of blocking a worker on a multi-second flush. The temp is opened read-write through `IoSystem`; writes may stay buffered (Q03.7 covers reads).
- **Handles share delete**: the file mutation stage below still holds its handle on the old package while the package stage renames over it, so every engine handle on a package must share delete. `LfsSyncBlob` drops `std::fstream` for a native handle that shares delete (Win32 guarded per STYLE.md; POSIX `rename` plus `fsync` of file and directory). Without this the rename always fails while the sync path holds the package.
- **Parallel commits**: commits on different packages share no lock (each holds only its primary's exclusive mutation), so save-all can run them in parallel. Peak disk use is the sum of the packages committing at once; `eDiskFull` reports the package's own need. The concurrency limit belongs to the caller (W03.11).

### 3.5 Lock owners

Design written 2026-12-03 for [W03.13](work.md) (issue [#85](https://github.com/Heliogrim/Heliogrim-Engine/issues/85)), in review, waiting for owner acceptance. Every real choice below is a numbered owner call (list at the end) with a default; nothing here is decided until the owner accepts.

History, kept as written:

> **Deferred** (owner, 2026-11-26): not part of W03.9; the error carries kind, path and OS error. Lock owners follow in a later chunk (a Win32 support module). The earlier proposal: on `eLocked` and `eAccessDenied`, ask the Windows Restart Manager (`RmStartSession`, `RmRegisterResources`, `RmGetList`, `RmEndSession`; link `rstrtmgr`) which processes hold the package or the temp, and put pid and image name into the error. Best effort: an empty list is valid. Not on the hot path, only after the retries are spent.

The earlier proposal is not a ruling; the design builds on it and lists each real choice in it as an owner call.

#### Today (checked 2026-12-03, `master` with the W03.9 merge)

- `io::CommitError` (`Engine.IO.Dispatcher/CommitError.hpp:24-52`) has `kind`, `path`, `osError`, `bytesNeeded`, `retriedMs`, `replaced` and `scope()`. No lock-owner field and no process id anywhere.
- `eLocked` and `eAccessDenied` come only from `commitKindOf` (`CommitError.cpp:14-45`, Windows only; `error_sharing_violation` 32 and `error_lock_violation` 33 give `eLocked`, `error_access_denied` 5 gives `eAccessDenied`; other platforms return `eUnknown` at :43). Its callers: the final rename failure in `runReplaceSteps` (`Engine.Resource.Blob/File/ReplaceSequence.cpp:129`), temp creation in `IoFileBlob::beginReplace` (`IoFileBlob.cpp:196`) and `LfsSyncBlob::beginReplace` (`LfsSyncBlob.cpp:217`), the space check (`ReplaceSequence.cpp:64`) and the package writer (`Engine.Storage.Package/Processor.cpp:141`). Only the rename is retried.
- The retry loop: `runReplaceSteps` (`ReplaceSequence.cpp:85-141`) retries a rename that fails with 32, 33 or 5 after 100, 200, 400, 600 and 700 ms (:101, about 2 s, `retriedMs`), stops at once on a read-only target (`eReadOnly`, :102-103, :114-115), and falls back to the by-name replace on 87 or 50 (:119-126, a failure there is `eUnsupportedVolume`, :122).
- Where it runs: `runReplaceSteps` runs on the caller of `finishReplace`. `backoff` (:20-29) sleeps on a plain thread and, on a fiber, yields until the deadline (a marked shortcut until the scheduler has a timed park). For `IoFileBlob` the steps are awaited `IoSystem` operations (`IoFileBlob.cpp:223-242`) that run on the IO thread (`IoSystem.cpp:169-228`, `postDetached`), so a fiber parks; for `LfsSyncBlob` the steps are direct calls on the caller (`LfsSyncBlob.cpp:238-257`). The caller chain is `releaseStaticPackMutation` (`Engine.Storage.Boot/Action/BlobPack.cpp:83`, :99) to `commit_package_changes` (`Processor.cpp:164-172`); whether that always runs on a fiber is not traced.
- The temp: `<filename>.<8 hex>.hgtmp` in the target's directory (`FileOps.hpp:11`, `FileOps.cpp:16-45`; the name is built from `target_.filename()`, `FileOps.cpp:18`, so the package's extension stays in it), `CREATE_NEW`, share read and delete (:26-34). The engine holds its handle until the blob drops it (`IoFileBlob.cpp:40-45`), so at the moment of a rename failure the temp exists and the own process holds it. `sweepStaleTemps` (`FileOps.cpp:88-106`) deletes leftovers on the next `beginReplace`.
- Platform code: `Support.Platform.Win32` (window and platform, links graphics and Vulkan), `Support.Input.Win32`, `Engine.Platform` (no Win32 code). No Win32 file code lives there; it sits in `Engine.IO.Dispatcher` (`FileOps.cpp`) and `Engine.Resource.Blob` (`ReplaceSequence.cpp`), guarded by `ENV_WIN`. `ARCHITECTURE.md` line 17 says "`Support.<Name>.<Platform>` platform-specific implementations" and lists `Engine.IO.Dispatcher` as foundation (line 25). No bundle links `rstrtmgr` today.
- Test today: `CommitIntegration.LockedPackageReturnsCommitError` (`Engine.Storage.Test/CommitIntegrationTest.cpp:140-161`) holds the package with `GENERIC_READ`, share read and write (no share-delete) and accepts `eLocked` or `eAccessDenied` (:154).

#### Restart Manager facts

Fetched 2026-12-03 from learn.microsoft.com. "Not documented" means the pages below do not say it; nothing in this design relies on such a point without an open check. Elsewhere in 3.5 a claim about Restart Manager behaviour names its source page or says "not verified".

- Functions, header and library: `RmStartSession`, `RmRegisterResources`, `RmGetList`, `RmEndSession` in `restartmanager.h`, "Library Rstrtmgr.lib", "DLL Rstrtmgr.dll", "Minimum supported client: Windows Vista [desktop apps only]" ([RmStartSession](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmstartsession)). "Restart Manager consists of a single DLL that applications can load to access the Restart Manager API." ([portal](https://learn.microsoft.com/en-us/windows/win32/rstmgr/restart-manager-portal)). The string parameters are wide (`LPCWSTR`, `WCHAR`).
- Session limit: "A maximum of 64 Restart Manager sessions per user session can be open on the system at the same time." Over it: "ERROR_MAX_SESSIONS_REACHED | 353" ([RmStartSession](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmstartsession), [Using Restart Manager](https://learn.microsoft.com/en-us/windows/win32/rstmgr/using-restart-manager)). Whether a session never ended still counts after its process exits: not documented.
- Blocking: timing is not documented. Every call can fail with `ERROR_SEM_TIMEOUT` (121): "A Restart Manager function could not obtain a Registry write mutex in the allotted time. A system restart is recommended because further use of the Restart Manager is likely to fail." So a call can wait on a registry mutex for an allotted time whose length is not documented. "Each call to the RmRegisterResources function performs relatively expensive write operations. Do not call this function once per file, instead group related files together into components and register these together." ([RmRegisterResources](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmregisterresources))
- Threads and COM: not documented.
- Failure codes: `RmRegisterResources` 121, 160 (bad arguments), 29 (write fault), 14 (out of memory), 6 (invalid handle); `RmGetList` adds 234 "if the rgAffectedApps buffer is too small to hold all application information in the list", 1223 (cancelled) and 5 "A path registered to the Restart Manager session is a directory." ([RmGetList](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist)). So a size query with zero entries answers 234 with the needed count whenever there is at least one holder: that is its normal path, not a failure (inference from this wording, not verified by a run). What happens when the list changes between the size query and the fill: not documented.
- What a list entry holds ([RM_PROCESS_INFO](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ns-restartmanager-rm_process_info), [RM_UNIQUE_PROCESS](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ns-restartmanager-rm_unique_process)): `dwProcessId` and `ProcessStartTime` ("The creation time of the process"); `strAppName`: "If the process is not a service, this parameter returns the user-friendly name for the application", so (inference from this wording; the page does not say it outright) not the image file name, except for an elevated critical process, where "this parameter returns the name of the executable file of the critical process"; `ApplicationType` (`RmService` 3, `RmCritical` 1000: "The current user may not have permission to shut down the process"); `TSSessionId` ("not used if the process is a service or a system critical process"). The value of `CCH_RM_MAX_APP_NAME`: not documented on these pages.
- Other users, sessions and elevation: "Note that shutdown across sessions is not supported." and "Restart Manager shuts down application or services only if the caller has permission to do so." ([About](https://learn.microsoft.com/en-us/windows/win32/rstmgr/about-restart-manager)). Whether a non-elevated caller sees elevated, system or other-session holders in the list: not documented. Reboot reasons include `RmRebootReasonDetectedSelf`: "A system restart is needed because the current process must be shut down." ([RM_REBOOT_REASON](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ne-restartmanager-rm_reboot_reason)); whether the own process appears in the list: not documented.
- Network shares: "rgsFileNames: An array of null-terminated strings of full filename paths." UNC paths and handles held on another machine: not documented.
- Session key: "The RmStartSession function returns an error if a session with the same session key already exists." `RmEndSession` "should be called by the primary installer that has previously started the session".

#### Shape

```hg-diagram
sequenceDiagram
    participant C as Commit caller (fiber or thread)
    participant R as runReplaceSteps
    participant Q as Lock owner query thread
    participant M as Restart Manager
    C->>R: finishReplace
    R->>R: rename, 5 retries, about 2 s
    R->>R: kind is eLocked or eAccessDenied
    R->>Q: start query (package, temp)
    Q->>M: one session per file, start, register, get list, end
    R-->>R: fiber yields, thread sleeps, until done or budget
    Q-->>R: owners (or nothing in time)
    R-->>C: CommitError with lockOwners, kind unchanged
```

- **Hook point** (call 11): only the final rename failure in `runReplaceSteps` (`ReplaceSequence.cpp:129`), when `commitKindOf` gives `eLocked` or `eAccessDenied`, after the retry loop. The kind, `osError` and `retriedMs` are set before the query and never change after it. Other producers of the two kinds (temp creation, writer) get no query; they have no retry and the temp is a fresh `CREATE_NEW` file.
- **Seam in the blob**: `ReplaceSteps` (`ReplaceSequence.hpp:14`) gains one step, `lockOwners`, that returns the list for the target and this commit's temp. `IoFileBlob` and `LfsSyncBlob` fill it (both know both paths); a blob without one (memory) leaves it empty and the list stays empty. `runReplaceSteps` stays free of Win32. The `ReplaceSteps` comment "every step returns 0 or an OS error" is wrong for the new step (it returns a list) and is updated with it (plan item).
- **The query** (call 1, call 2, call 15): one free function in the IO domain, Windows guarded, other platforms return an empty list:

```cpp
namespace hg::engine::io {
    enum class LockedFile : u8 { eTarget, eTemp };

    struct LockOwner {
        u32 pid = 0u;
        // UTF-8 base name of the executable image, e.g. "MsMpEng.exe"; empty when unknown.
        String image {};
        LockedFile file = LockedFile::eTarget;
    };

    constexpr u32 lockOwnerLimit = 8u;

    [[nodiscard]] Vector<LockOwner> findLockOwners(
        ref<const std::filesystem::path> target_,
        ref<const std::filesystem::path> temp_
    );
}
```

`CommitError` gains `Vector<LockOwner> lockOwners {}` (call 8). An empty list is the default and always valid; it means "not asked", "nobody found" or "the query failed", and consumers never tell these apart.
- **Per file** (call 5, call 6): one Restart Manager session per file, so each entry says which file it holds: start a session, register the one path (no applications, no services), get the list, end the session on every path after a successful start. Package first, then the temp. Duplicate pids within one file are dropped. The own process is kept for the package (an own handle without share-delete is an engine bug worth naming) and dropped for the temp, which the engine always holds itself at this point. The engine also keeps its own handle on the package during the rename (`IoFileBlob` resets `_file` only after `runReplaceSteps`; `LfsSyncBlob` keeps `_handle`), so with the default the engine may be named in every toast; whether Restart Manager lists the own process or share-delete handles at all is not documented (call 6, call 16, open checks).
- **The list buffer**: `RmGetList` with zero entries to learn the count; 234 (`ERROR_MORE_DATA`) with the needed count is the normal answer when holders exist, 0 means no holder (inference from the RmGetList wording, not verified by a run). Then once with that count plus slack; 234 on this second call (the list grew between the calls, not documented) gives an empty result for that file. The Restart Manager buffer is a local array of `RM_PROCESS_INFO`; it and the session handle never leave the `.cpp` (no `void*` in the interface).
- **Image name** (call 7): `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` and `QueryFullProcessImageNameW`, keep the base name only; if either fails (elevated, protected or exited process), fall back to `strAppName`; if that is empty, the entry keeps the pid with an empty name. UTF-16 to UTF-8 with `WideCharToMultiByte(CP_UTF8)`, the same encoding as `CommitError::path` (`pathText`, `ReplaceSequence.cpp`). The names are truncated to 255 bytes on a code point boundary (part of call 10; call 7 for the source).
- **Bound and allocation** (call 10): at most `lockOwnerLimit` (8) entries over both files, package entries first; the rest are dropped without a count; names are cut at 255 bytes on a code point boundary; duplicate pids within one file are dropped. The query allocates the list and the names on the heap, on the failure path only; the success path allocates nothing new and `CommitError` grows by one empty `Vector`.
- **Failures degrade**: any Restart Manager error (121, 160, 29, 14, 6, 1223, 5, 353 from any call; 234 only from the second `RmGetList` call, see the list buffer), a failed `OpenProcess`, a missing temp or package (whether that is an error or an empty list: not verified), or a deadline miss gives an empty list for that file and nothing else: no log line per Rm error, no retry, no assert, no change to the kind. Out of memory is not covered by this rule (open checks).

#### Thread, budget and worst case

- **Where it runs** (call 3, call 15): default of call 3, a one-shot detached thread per query; the other forms and their costs are in call 3. The caller hands the thread copies of both paths and a ref-counted shared state (result plus one atomic done flag, release on write, acquire on read). The caller then waits with the same rule as `backoff`: a fiber yields until done or the deadline, a plain thread sleeps in 10 ms steps (the step length is part of call 3). The fiber-yield wait cannot sit inside `findLockOwners`: `Engine.IO.Dispatcher` links only Common, Asserts, Logging and Async, not the Scheduler (call 15). On a miss the caller returns an empty list and leaves; the thread finishes on its own, owns everything it touches and drops the shared state; nothing joins it, so at engine stop or process exit it may still run and its session may never be ended (call 3). So no worker is blocked for the query, the IO thread keeps serving reads, and `LfsSyncBlob` (no IO thread) takes the same path. The done flag, the in-flight counter and the yield-or-sleep wait are a new hand-rolled concurrency primitive in `Engine.Resource.Blob`; the `verifying-concurrency` rule (TLA+ model beside the source, stress test) applies to whatever part of it the owner's answer to call 3 keeps.
- **Budget** (call 4): `lockQueryBudget = 500 ms` from the start of the query; `lockQueriesInFlight = 4` process-wide (an atomic counter; over it the list is empty at once), so abandoned queries cannot pile up toward the 64-session limit and parallel save-all stays bounded.
- **Worst case added time**: on a failed commit with `eLocked` or `eAccessDenied`, at most `lockQueryBudget` (500 ms) plus a thread start, on top of the existing about 2 s of retries; so the failure returns after about 2.5 s instead of 2 s. The success path and every other kind add nothing. The added time runs on the caller of `finishReplace` (a yielding fiber or a sleeping thread) and on the one-shot thread; the primary's stack lock is still held (3.4, "Readers during a commit"), so queries on that one package wait the same extra 500 ms (call 4 option (d) releases the lock first). The real query time is not documented and is measured before the budget is fixed (open checks).

#### Which processes show up

- **Package**: whoever holds a handle on it without share-delete blocks the rename: another editor or tool, a viewer, a backup or sync client, an antivirus scanner, the Windows search indexer, or the engine itself through a handle that does not share delete. All appear as their image name (for example `MsMpEng.exe`, `SearchProtocolHost.exe`) when the query can see them (which holders Restart Manager lists is not documented; not verified).
- **Temp**: a fresh file the engine wrote; scanners and indexers open new files, so a holder here is almost always one of them. The own process is dropped from this list.
- **Temp already gone**: if the temp was deleted between the failure and the query (a scanner quarantining it, a user), registering it gives either an error or an empty list; either way the temp contributes nothing and the package result still counts. Whether `RmRegisterResources` fails on a missing path is not documented; a test pins what happens.
- **Holders the query cannot see**: elevated, protected or other-session processes and handles held over a network share may be missing or nameless (not documented). The list is best effort and the toast must say "may be held by", not "is held by" (W03.11).

#### Consumers and privacy

- The list names other processes on the user's machine. **Default** (call 12): it lives only in the `CommitError` value handed back to whoever asked for the save; the editor toast (W03.11) shows it to the same local user. There is no commit log line today (`Engine.Storage.Package/Processor.cpp` has none, 3.3 asks for one); if a commit log line lands, it gets the count only, no names or pids. Diagnostics, crash reports and any telemetry get nothing. Anything beyond the error value is the owner's call.
- W03.11 seam only: `CommitError::lockOwners` is the whole interface; the toast formats it. Nothing in this chunk touches the editor.

#### POSIX (W03.14)

- `findLockOwners` exists on every platform; outside `ENV_WIN` it returns an empty `Vector` and links nothing. A POSIX rename does not fail on open handles, so `eLocked` there comes only from network shares, and `commitKindOf` does not produce it outside Windows today. W03.14 may fill it later (for example from `fcntl` lock queries); not designed here.

#### Tests (per "Done when")

All on Windows (`#if ENV_WIN`), no GPU, no input or focus use. A second process (a child the test starts) holds the file where the default of call 13 says so; the own-handle tests below only run if Restart Manager lists the own process (open checks). Each new test fails first. Every test that leaves a delayed query thread behind drains (waits until the in-flight count is 0, call 13) before it ends, so no query thread outlives the test process. The chunk's "Done when", quoted: "a test holding the package without share-delete gets `eLocked` with the test process among the lock owners; an empty owner list stays valid." What meets it is calls 16 and 17.

- `Heliogrim-Engine.IO.Dispatcher.Test`, `LockOwnersTest.cpp`:
    - `LockOwners_OwnHandleWithoutShareDeleteListsOwnProcess`: create a file, hold it with share read and write (no delete), query: the list holds `GetCurrentProcessId()` with `file == eTarget` and the test executable's base name.
    - `LockOwners_UnheldFileGivesEmptyList`, `LockOwners_MissingTempGivesTargetOnly` (deleted temp path), `LockOwners_OwnProcessDroppedForTemp`.
    - `LockOwners_InjectedRmFailureGivesEmptyList`: a test seam (call 13) makes the query report a Restart Manager error; the list is empty and the call returns normally.
    - `LockOwners_BudgetMissGivesEmptyList`: the seam delays the query thread past a short budget given through the budget overload of the query (call 13), so `lockQueryBudget` is not changed; the caller returns empty within budget plus slack; repeated 50 times for the shared state handoff, with a drain after each round (call 13), so every round reaches the hand-off and none hits the in-flight cap.
- `Heliogrim-Engine.Storage.Test`, `CommitIntegrationTest.cpp`:
    - `CommitIntegration_LockedPackageNamesTestProcess`: the "Done when" test. Hold the package as `LockedPackageReturnsCommitError` does (default, call 13: the holder is a child process the test starts, filtered by its pid; the in-process hold with an own-pid filter is the alternative), rewrite, expect `eLocked` with the holder (pid, `eTarget`) among `lockOwners`, package bytes untouched. Whether the child's pid meets "the test process" is call 16. If the rename reports `eAccessDenied` there (the existing test accepts both, :154), the plan stops after its probe (task 1) and the owner's answer to call 17 decides.
    - `CommitIntegration_LockedWithRmFailureKeepsKind`: same hold, the seam injects a Restart Manager failure: same kind, empty list.
    - The existing tests stay unchanged; a commit that does not fail with the two kinds has an empty list (`CommitIntegration_SuccessHasNoLockOwners`).
- `Heliogrim-Engine.Storage.Test`, `BlobReplaceTest.cpp`: `ReplaceSteps_LockOwnersAskedOnceAfterRetries` (steps fake a held rename; the `lockOwners` step is called once, after the last retry, and never on success, on `eReadOnly` or on `eUnsupportedVolume`).
- Not covered by tests: real antivirus and indexer holders, network shares, elevated holders (manual run, see 3.12 "Needs an editor or manual run").

#### Owner calls

Each has a default; the owner accepts or picks the other option.

1. **Placement.** (Where the wait lives is call 15.) (a) **Default**: `Engine.IO.Dispatcher/LockOwners.{hpp,cpp}` beside `FileOps`, Windows guarded; no new bundle. Default (a) departs from both owner texts: the deferral's "a Win32 support module" and `ARCHITECTURE.md` line 17 ("`Support.<Name>.<Platform>` platform-specific implementations"). The argument for (a) is the precedent: the IO domain owns file locks and already holds the Win32 file code (`FileOps.cpp`). (b) A new bundle `Support.FileLocks.Win32` that depends only on `Engine.Common`, imported by `Engine.IO.Dispatcher` on Windows: matches both texts, but costs a new bundle, a CMake target and an `Engine` bundle importing a `Support` bundle. (c) A function hook in `Engine.IO.Dispatcher` set at boot by a `Support` bundle: no upward import, but every test and tool must register it or gets an empty list.
2. **Linking `rstrtmgr`.** (a) **Default**: link `Rstrtmgr.lib` to `Engine.IO.Dispatcher` on Windows, as its own `build(...)` commit; the DLL ships with every Windows since Vista. (b) Load `Rstrtmgr.dll` at the first query (`LoadLibraryW`, `GetProcAddress`), a load failure is an empty list: no link change, about 30 more lines and function-pointer casts inside the `.cpp`.
3. **Thread and hand-over.** How the query runs beside the waiting caller and how its result comes back (this takes the former open check on the engine's thread type). (a) **Default** (kept from the draft): a detached `std::thread` per query, shared state plus atomic done flag, in-flight counter, caller waits with the `backoff` rule up to the budget. Cost: no join point at engine stop or process exit, so a query still running then is cut off and its Restart Manager session may never be ended (whether that session still counts toward the limit of 64: not documented); a failed thread start throws `std::system_error`, which nothing on this path catches (the only catch, `Engine.Storage.Boot/Action/BlobPack.cpp:98-103`, takes `std::bad_alloc`) inside a noexcept release, so the process terminates. (b) The engine thread type `scheduler::thread::Thread` (`Engine.Scheduler/Thread/Thread.hpp:23`): `start` (:52) returns `bool`, so the caller can turn a `false` into an empty list; but `start` returns `false` only on a second start and wraps `new std::thread` (`Thread.cpp:107-120`, :116), so a failed OS start still throws as in (a); the destructor deletes the `std::thread` without a join (`Thread.cpp:103-105`, `destroy` :131), so the owner must join before dropping it and an abandoned query again has no join point; `start` takes a `void*` argument (`std::function<void(void*)>`, `IN void* args_`), against the owner's no-`void*` rule (a cost; the rule is the owner's). (c) A long-lived query thread owned by `IoSystem` (`IoSystem.hpp:20`, which already has `stop()` :40 and its `IoThread` :67), joined at engine stop: every session is ended before exit and only one thread start happens, at engine start; cost: a new member and a request queue in `IoSystem` (queries run one after the other, each caller still bounded by its budget), a thread kept for a rare failure path, and `LfsSyncBlob` does not use `IoSystem` today (not traced further). (d) Hand-over through `Engine.Async` `Promise`/`Future` (`Engine.Async/Future/Promise.hpp:12`, `Future.hpp:76`; the waiter polls `isReady()`, :93, inside the `backoff` loop, since `await` has no deadline) instead of a new atomic done flag and shared state; combines with (a), (b) or (c); `Engine.Resource.Blob` already links `Engine.Async`; cost: the in-flight counter and the wait loop stay hand-rolled, and the behaviour when the waiter drops its `Future` before the thread resolves is not checked. (e) Inline on the caller: no thread, but a fiber's worker is blocked for an undocumented time (registry mutex waits). (f) A new `IoSystem` operation on the IO thread, awaited: the fiber parks, but every read in flight waits behind the query, and `LfsSyncBlob` has no IO thread. Verification cost per option: the done flag, the in-flight counter and the yield-or-sleep wait form a new hand-rolled primitive in `Engine.Resource.Blob`, so the `verifying-concurrency` rule (TLA+ model beside the source, stress test) applies: (a) and (b) keep all three; (c) keeps a queue and a hand-off of its own; (d) drops the flag and shared state but keeps the counter and the wait; (e) and (f) need none.
4. **Budget and in-flight cap.** (a) **Default**: `lockQueryBudget` 500 ms, `lockQueriesInFlight` 4, constants (not settings), fixed after the timing check; readers of the held package wait up to 500 ms more, because the stack lock is still held. (b) No budget: the failure returns when the query does, which is unbounded by the documentation. (c) A setting: one more setting for a failure path. (d) Release the stack lock before the query. 3.4 says: "`execMutation` keeps the primary's stack lock for the whole commit, flush and rename retries included." and "Dropping the lock before flush and rename is not part of this design." Here the rename has already failed and the package is untouched, so (d) is not the excluded drop before flush and rename, but it does narrow "for the whole commit"; the owner judges. Gain: readers wait nothing extra. Cost: the lock is taken above the blob (`ExtendedStorageSystem.cpp:80`, held across `mutation_.release` :97, from the builder check, not re-read here), so the query moves out of `runReplaceSteps` into the storage layer after the release returns; by then the temp is probably deleted (not verified), so only the package is asked (call 5), and a new mutation may already hold its own handles on the package.
5. **Files asked.** (a) **Default**: package and temp, one session each, entries tagged `eTarget` or `eTemp`; two sessions double the query time. (b) Both in one session (the "group related files" advice): half the cost, but no entry says which file it holds, and the own process always shows up through the temp (if Restart Manager lists it: not verified). (c) Package only: cheapest, misses scanners on the temp, the usual cause of a held new file.
6. **Own process.** (a) **Default**: keep it for the package, drop it for the temp. (b) Keep it everywhere: the temp list always names the engine, noise in every toast. (c) Drop it everywhere: hides engine bugs. Cost of (a): the engine keeps its own handle on the package during the rename, so (a) may name the engine in every toast, and a "Done when" test with an in-process hold could pass without detecting the test's hold (the engine's own entry would satisfy it). Whether Restart Manager lists share-delete handles or the own process is not documented. Consequence, not verified, needs a run: Restart Manager probably lists every process with an open handle on the file whatever the share mode; then the engine's own share-delete handles (`IoFileBlob::_file`, `LfsSyncBlob::_handle`, held through the rename) are listed for every package, default (a) names the editor in every toast, and an in-process test passes trivially. Test design is part of call 13; what the "Done when" test must show is calls 16 and 17.
7. **Image name source.** (a) **Default**: image base name through `QueryFullProcessImageNameW`, fallback `strAppName`. (b) `strAppName` only: no `OpenProcess`, but a friendly name ("Microsoft Word"), not the image name the chunk asks for. (c) Full image path: most precise, but the path may contain the user's name (privacy, call 12).
8. **Entry fields and where the list lives.** (a) **Default**: `LockOwner { pid, image, file }` in `io::CommitError::lockOwners`. (b) Add the process start time (Restart Manager gives it) so a reused pid can be told apart: 8 bytes per entry, no consumer needs it today. (c) A separate out value next to the error: no `CommitError` change, but every path that carries a `CommitError` (mutation guard, `mutate`, the editor) needs a second channel. (d) Add `strServiceShortName` ([RM_PROCESS_INFO](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ns-restartmanager-rm_process_info)) for service holders (`ApplicationType` `RmService`), such as an indexer running as a service: the toast can name the service, not only its host image; one more string per entry, filled only for services.
9. **String type and encoding.** (a) **Default**: `String`, UTF-8, like `CommitError::path`. (b) `std::wstring` as Windows gives it: no conversion, but the only wide string in `CommitError` and a conversion in every consumer. Part of the API with call 8 (the field type).
10. **List bound and storage.** (a) **Default**: `Vector<LockOwner>`, at most 8 entries, no "more" count. (b) `InlineAutoArray<LockOwner, 4>` (`Engine.Common`): no heap for the list (names still allocate), larger `CommitError` on every path. (c) Add a dropped-entries count so the toast can say "and 3 more": one more field. The 255-byte name cut (code point boundary) and the per-file pid dedup are part of the default in (a); the alternative is no cut, bounded only by `CCH_RM_MAX_APP_NAME`.
11. **When to ask.** (a) **Default**: only the final rename failure with `eLocked` or `eAccessDenied` (`ReplaceSequence.cpp:129`). (b) Every producer of the two kinds (temp creation, writer): more call sites and queries without retries before them, against "only after the retries are spent".
12. **Privacy destinations.** (a) **Default**: error value only; if a commit log line lands, it gets the count only (none exists today, `Processor.cpp`). (b) Names and pids also in such a log line: helps bug reports, but logs travel with them. (c) Also in diagnostics or crash reports: not proposed.
13. **Test seams.** Each seam is public API of its bundle, hence an owner call. (a) **Default**: in the query's own header `Engine.IO.Dispatcher/LockOwners.hpp`, two `inline std::atomic<u32>`: `forceLockQueryError` (non-zero: every Restart Manager call reports this code) and `lockQueryDelayMs` (sleep before the first Restart Manager call), in the same style as `forceByNameReplace` (`ReplaceSequence.hpp:22`), which stays where it is. Cost: `lockQueryDelayMs` puts a test-only sleep into the shipping query path (an atomic load and a branch when zero); both are mutable globals in a foundation bundle. (b) A replaceable function pointer for the whole query: more flexible, a public mutable function in a foundation bundle. For the budget test, `ReplaceSequence.hpp` (public header of `Engine.Resource.Blob`) also gets an overload of `queryLockOwners` that takes the budget, and `drainLockQueries()`, which waits until the in-flight count is 0, so the test shortens the budget without touching `lockQueryBudget` and drains after each round and before it ends; the alternative is no new API: the test runs at the real budget with a fixed pause between rounds (50 rounds take about a minute, and the pause only guesses the drain). Test design: **default** the holder is a second process (a child the test starts, which holds the file), because Restart Manager may not list the own process; the alternative is an in-process hold with an own-pid filter, cheaper, but it can pass on the engine's own handle (call 6, call 16).
14. **Scope against the issue.** (a) **Default**: as above; the toast stays W03.11, POSIX stays W03.14, no lock owners for the by-name fallback (its failure kind today is `eUnsupportedVolume`, see K1; this call does not rest on that kind). (b) Also query on a failed by-name replace: covers SMB and FAT volumes where the fallback runs, one more hook.
15. **Where the wait lives.** `Engine.IO.Dispatcher` links only Common, Asserts, Logging and Async (no Scheduler), so the fiber-yield wait (the `backoff` rule, call 3) cannot sit inside `findLockOwners` without a new dependency. (a) **Default**: `Engine.Resource.Blob` (the `lockOwners` step in `IoFileBlob` and `LfsSyncBlob` over `runReplaceSteps`, which already has `backoff`) owns the thread, the hand-over and the wait; `findLockOwners` is the blocking inner call that runs on the query thread. Cost: the hand-rolled primitive of call 3 lives in `Engine.Resource.Blob`, outside `Engine.Async` and `Engine.Scheduler`, and needs the `verifying-concurrency` work (TLA+ model, stress test) for the parts call 3 keeps; `findLockOwners` stays a plain blocking function (simple to test). (b) Add a Scheduler dependency to the module of call 1 so `findLockOwners` waits itself: one call for consumers, but a new bundle dependency (a layering change) in a foundation bundle, and the same verification moves there. Cross-ref call 1 (placement) and call 3 (thread and hand-over).
16. **"Done when": which process counts as "the test process".** The line: "a test holding the package without share-delete gets `eLocked` with the test process among the lock owners; an empty owner list stays valid." With the child holder (call 13 default) the listed pid is the child's, a second process of the same test executable. (a) **Default**: a process of the test executable meets it; the test checks the child's pid and image name; cost: reads "the test process" as the test executable, not the process that runs the test; does not depend on whether Restart Manager lists own handles. (b) The holder must be the test process itself (in-process hold): the literal reading; cost: if Restart Manager lists the engine's own share-delete handles (call 6, not verified), the test passes on the engine's own entry without detecting its hold, and Restart Manager cannot tell the two apart (it lists processes; `RM_PROCESS_INFO` has no handle field).
17. **"Done when": does `eAccessDenied` meet "gets `eLocked`".** A rename over a package held without share-delete may fail with 5 (`eAccessDenied`) rather than 32 (reviewer, from memory; not verified, plan task 1 measures it); the existing test accepts both (`CommitIntegrationTest.cpp:154`). (a) **Default**: yes; the test accepts either kind, as :154 does, and checks the lock owners in both; cost: reads the line more broadly than its words; no code change. (b) No; the test requires `eLocked`; if task 1 finds 5, the chunk needs a hold that gives 32 (which hold does is not verified) or a change of `commitKindOf` for every caller (outside this chunk); cost: unknown extra work, possibly a new chunk.

#### Conflicts with rulings

- No conflict against a ruling. One real conflict between design text and code (K1) and two tensions:
    - **K1** (real, doc against code). Section 3.12 (`storage-design.md`, hardening table) says: "By-name fallback while a query handle is open | blocked (`eLocked`), old file intact | `ByNameFallbackBlockedByQueryHandle`". The code says otherwise: `ReplaceSequence.cpp:122` returns `failure(target_, io::CommitError::Kind::eUnsupportedVolume, replaced, retriedMs)` when `replaceByName` fails, and `BlobReplaceTest.cpp:321` expects `EXPECT_EQ(done.error().kind, CommitError::Kind::eUnsupportedVolume)` with `osError` 32 or 5 (:322). So a held package on a by-name volume gives `eUnsupportedVolume`, not `eLocked`, and no lock owners are asked for it (call 11, call 14). Section 3.12 is not edited here. Issue draft, not filed: `.superpowers/sdd/2026-12-03-commit-lock-owners/issue-01-held-package-unsupported-volume.md`. Call 14 does not argue from `eUnsupportedVolume` as if it were settled.
    - Call 1 default (a) departs from both owner texts, the deferral's "a Win32 support module" and `ARCHITECTURE.md` line 17 ("`Support.<Name>.<Platform>` platform-specific implementations"); option (b) matches both.
    - 3.4 "Readers during a commit": "`execMutation` keeps the primary's stack lock for the whole commit, flush and rename retries included." The query runs inside that window, so readers of a locked package wait up to `lockQueryBudget` longer on a failed commit.

#### Open checks

- Whether Restart Manager lists the calling process, and handles opened with share-delete, as holders (not documented; call 6). If it does not, the in-process test cannot pass; the default of call 13 (a child process holds the file) does not depend on it.
- Whether the rename over a package held with share read and write, no delete, reports 32 (`eLocked`) or 5 (`eAccessDenied`); the existing test accepts both (`CommitIntegrationTest.cpp:154`), "Done when" says `eLocked`. Plan task 1 is a characterisation probe of the existing test before any failing test is written.
- Real query time (median and worst over 30 runs, RelWithDebInfo, owner machine, package on NTFS and ReFS, with and without Defender scanning); sets `lockQueryBudget`.
- Network shares, elevated, protected and other-session holders, and a session left open by an abandoned query or by a query thread still running at process exit (all not documented; call 3): manual run.
- `CCH_RM_MAX_APP_NAME` and the session key length: take them from `restartmanager.h` at build time.
- `RmRegisterResources` on a missing path (not documented): pinned by `LockOwners_MissingTempGivesTargetOnly`.
- Out of memory: the query has no path of its own for it, and none is promised. It behaves like the rest of the commit: on the caller of `finishReplace`, `std::bad_alloc` reaches the catch in `releaseStaticPackMutation` (`Engine.Storage.Boot/Action/BlobPack.cpp:98-103`, the 3.11 "Out of memory in the commit becomes `eDeviceError`", with `osError` 8), so the kind becomes `eDeviceError` as for any other allocation in the commit; on a separate query thread nothing catches it and the process terminates (call 3).
- Whether the commit caller always runs on a fiber (not traced past the storage action resolver). The thread type is call 3.
- Doc mismatch outside this chunk: see K1.

### 3.6 Readers and caches

- An open handle keeps reading the old file after the rename (POSIX semantics, exploration 7.4). Engine queries cannot hold one across a commit, because the stack lock serialises them with the mutation; a handle outside storage (another process, a tool) can.
- `execMutation`'s `InvalidateOnExit` already invalidates every cached stack over the primary after each mutation, so a later query opens the new file. No new invalidation code; stage 1 adds a test for it.

### 3.7 Stage 2: append and flip (format bump)

- **Decided** (Q03.11): planned work for every package written more than once, not trigger-based. **Decided** (Q03.12): the header slots and per-archive crcs land in this format bump, so no second migration follows.
- **Layout v2 (proposal)**: two 4 KiB header slots at offsets 0 and 4096; content starts at 8192. A slot holds the current header fields plus `sequence` (u64), `indexOffset`, `indexSize`, `indexCrc32`, `liveBytes`, `parentCrc32` (the crc of the previous slot) and its own crc32. Each index entry gains the crc32 of its archive. The whole-file footer crc goes away for v2; open checks the chosen slot and the index crc, and an archive's crc is checked when the archive is read (builder's call whether on every read or once per open stage). **Amended 2026-12-05** (owner, texture storage design calls 6 and 18): for a chunked archive the crc covers only the archive header, chunk table and per-chunk crc array, checked at open; the payload's per-chunk crcs are checked only by a verify pass (VCS sync, cook, on demand), never on reads.
- **Decided** (Q53.3, owner 2026-11-27): v2 reserves the signature block now, so package signing (W53.4) needs no further format bump. A slot gains `signatureOffset` and `signatureSize` (u64 each, both 0 = unsigned, covered by the slot crc). The block itself (a manifest of per-archive SHA-256 hashes plus its signature and certificate chain) lives in the content area, because a certificate chain can outgrow a 4 KiB slot. Editor commits always write 0/0; the cook writes the block after compaction. A dev build reads past an unsigned package; verification is W53.4's.
- **Open**: read both slots, take the valid one with the higher `sequence`; neither valid is `package-malformed`. With two slots there is no quorum (TigerBeetle keeps four copies and needs a read quorum against misdirected reads); a misdirected read that hides the newer slot falls back to the older state. Accepted.
- **Commit**: append changed archives and the new index at the end; meta and compression data stay where they are (nothing in the code changes them today; their offsets go into the slot), and only compaction rewrites them; flush, write the slot not in use with `sequence + 1`, flush. A torn slot write fails its own crc and the other slot still names the old state. Data appended before a failed slot write is dead space; the next compaction removes it. Same failure rules as stage 1 (3.3, 3.4 steps 5 and 7).
- **Compaction** is the stage 1 replace writing a fresh v2 file: automatic when dead space passes 50 % of `liveBytes`, and forced (**decided**, Q03.11) by cook, export and profiling builds through an explicit `compact` entry point, so shipped packages have no dead space.
- **Migration**: v1 packages stay readable; the first commit to a v1 package is a replace that writes v2. `PackageVersion` goes to 2; readers reject anything newer (`package-newer`). The bump goes through the W01 versioning rules where they apply to package headers (builder checks [serialization and reflection](../serialization-and-reflection/work.md) W01.2).
- **Decided** (owner 2026-11-27): 4 KiB slots stay, sized to the largest common physical sector so the two slots never share one (owner drives: three report 512 B, one HDD 4096 B; a package moves between drives, so the format takes the largest). About 7.5 KiB padding per package is accepted, also for a few thousand small files (2k packages ~ 16 MiB).
- Unbuffered reads (W03.6) and 4 KiB slots line up with the sector size; appended regions need no alignment unless a later chunk table asks for it.

Layout v2 (design, planned as W03.10):

```hg-diagram
flowchart TB
    subgraph FILE["package file v2"]
        direction TB
        SA["Slot A, offset 0, 4 KiB<br/>header fields, sequence<br/>indexOffset, indexSize, indexCrc32<br/>liveBytes, parentCrc32<br/>signatureOffset, signatureSize<br/>own crc32"]
        SB["Slot B, offset 4096, 4 KiB<br/>same fields"]
        subgraph CONTENT["content area, from offset 8192"]
            direction TB
            AR["archives"]
            IX["index, one crc32 per archive"]
            MT["meta"]
            CD["compression data"]
            AP["appended regions<br/>changed archives, newer indexes"]
            SG["signature block, optional<br/>manifest, signature, certificate chain"]
        end
        SA --- SB --- AR --- IX --- MT --- CD --- AP --- SG
    end
    SA -. "indexOffset, indexSize, indexCrc32" .-> IX
    SA -. "signatureOffset, signatureSize<br/>both 0 = unsigned" .-> SG
    SA -. "parentCrc32 = crc of the previous slot" .-> SB
```

Append-and-flip commit and open:

```hg-diagram
flowchart TD
    subgraph COMMIT["commit"]
        direction TB
        C1["append changed archives<br/>and the new index at the end"] --> C2["flush"]
        C2 --> C3["write the slot not in use<br/>with sequence + 1"]
        C3 --> C4["flush"]
    end
    subgraph OPEN["open"]
        direction TB
        O1["read slot A and slot B"] --> O2{"how many slots<br/>pass their crc32?"}
        O2 -->|"both"| O3["take the higher sequence"]
        O2 -->|"one"| O4["take that slot"]
        O2 -->|"none"| O5["package-malformed"]
    end
    C3 -. "torn write fails its own crc32,<br/>the other slot still names the old state" .-> O4
```

### 3.8 Tests

Stage 1, in `Engine.Storage.Package.Test` and `Engine.Storage.Test`, bad paths first:

- A fault hook in the IO layer (or a failing test blob) fails each step in turn: space check, temp open, every write, flush, rename, post-rename flush. After each, the package opens with its old content (or the new one after step 7), the temp is gone, and `mutate` returns the right `CommitError` kind. No assert fires.
- A handle without share-delete (or a second process) blocks the rename: `eLocked` after the retries, package untouched.
- A corrupted old package (one flipped byte after open) fails with `eDamagedSource`.
- A raw handle opened with share-delete before the commit (standing in for another process) still reads the old content; an engine query after the commit reads the new content.
- A kill-free failure while creating a new package leaves no file (or the temp only, swept on next open).
- Two packages committed in parallel both succeed.
- The memory blob commit gives the same result as the file commit for the same deltas.
- Every existing package commit test passes unchanged.

Stage 2: slot choice (newer valid, newer torn, both invalid), v1 read, v1 to v2 on first commit, bytes written per commit O(change) plus index, dead space accounting and the 50 % compaction, forced compaction, an archive crc mismatch reported on read.

### 3.8a Hardening

- **Decided** (owner, 2026-11-26): the commit path and the package open it relies on are hardened: no undefined behaviour and no AddressSanitizer or UndefinedBehaviorSanitizer reports, as long as it costs no measurable performance.
- **Untrusted input**: header, slot and index fields come from disk. Every offset and size is checked for overflow before it is added or multiplied (one checked-arithmetic helper, reused if `Engine.Common` has one), and every archive range is checked against the file size before it is read or copied, as the W03.4 query path already does. A failed check is `eDamagedSource` (commit) or `package-malformed` (open), never an assert.
- **No type punning**: bytes from disk or into a packed struct go through `std::memcpy` or `std::bit_cast` of whole values, never through a cast pointer. Today's footer write (`*std::bit_cast<ptr<u64>>(footer.crc32.data()) = ...` in `Processor.cpp`) is undefined (alignment and aliasing) and is replaced. No pointer or reference to a member of a `pack(1)` struct escapes.
- **Conversions**: `streamoff` (signed) to `size_t` and `u64` to `streamoff` conversions are checked where the value comes from disk; no silent wrap.
- **Buffers**: the copy uses bounded windows; no span is built past its buffer; Win32 calls get lengths that fit `DWORD`, split otherwise.
- **Verification**: the stage 1 and stage 2 tests (3.8) also pass in an AddressSanitizer plus UndefinedBehaviorSanitizer build (`-DSANITIZERS=Address;Undefined`, `cmake/Sanitizers.cmake`) with zero reports. A fuzz target in `Heliogrim.Fuzz` opens and commits mutated packages (a valid fixture with bytes flipped, sizes and offsets changed) and must end in an error value, never a crash or sanitizer report; run for a fixed budget in the sanitizer build. **Builder's call**: the fuzz budget and whether the target joins the existing structured fuzzer.
- **Cost**: the checks are O(1) per archive and per header field, against a commit that is O(package) or O(change) in IO, so no measurable cost is expected; the commit log line (3.3) shows it. Sanitizers run only in test builds.

### 3.9 Deferred chunks

- **W03.11 Editor save on crash-safe commits** (after W03.9, W43.13 notifications, W45.3 asset sessions): keep assets dirty on a failed commit, the error toast with kind, path, lock owners and bytes needed, save-all committing dirty packages in parallel with a limit by IO queue depth and free disk space.
- **W03.12 Commit failures in unattended runs** (after W03.10, W53.3 cook CLI): a failed package keeps its old state and is retried at the end of the run or by a second run; a `scope() == eVolume` error stops the run at once; file-scope errors stop it past a threshold (**proposal**: 3 in a row or 5 % of commits, a setting); any unrecovered failure ends the run as failed; cook, export and profiling builds force compaction.

### 3.10 Left to the builder

The exact type and file placement, the retry timing, the temp name, window sizes for the copy, how the fault hook is wired, and whether stale temps are also swept at storage start. Read deeper than queue depth 1 during the copy if measurement shows the read side dominates, as it did in the spike.

### 3.11 As built (W03.9, 2026-11-27)

Merged into `master` 2026-11-28 via [PR #268](https://github.com/Heliogrim/Heliogrim-Engine/pull/268) ([`7efe6d406`](https://github.com/Heliogrim/Heliogrim-Engine/commit/7efe6d40675ce23e24626a5c818d4bbce0f11f74), 11 commits): IO file ops (temp sibling, flush, rename by handle), `CommitError`, memory and file blob replace, the copy-and-replace package commit, the mutation store guard, `mutate` returning `CommitError`, editor save reporting, the commit bench, CRC-32 through zlib, and dropping CRCpp. System page: [package commits](../../systems/package-commits/index.md).

Differs from the proposal above (the code wins): the space check (3.4 step 2) uses `std::filesystem::space` with a margin of `max(1 MiB, size / 64)`, not `GetDiskFreeSpaceExW`; rename retries also cover lock violations (error 33), and a read-only target fails at once as `eReadOnly`; the by-name fallback also triggers on error 50 (not supported), not only 87; the v1 file order is header, archive content, index, tail (meta, compression data), footer.

Differences from the design above:
- Step 8: a file blob is spent after the swap (handle released, reads and writes fail with `error_invalid_handle`); it does not adopt the temp's handle. Callers reopen by path.
- 3.5 lock owners: deferred to W03.13.
- 3.6: a mutation drops the cached query stacks of its package right after the exclusive lock, so the by-name fallback is not blocked by a cached handle.
- Rename retries yield the fiber (shortcut until the scheduler has a timed park); plain threads sleep.
- Out of memory in the commit becomes `eDeviceError` instead of terminating the noexcept release.
- 3.8a: not met. No ASan/UBSan build of this tree with clang-cl 22.1.3; fuzz targets blocked by `Integral128.hpp` specializing std traits under MSVC STL 14.52. Owner decides (D35).

Tests: `Engine.IO.Dispatcher` 30, `Engine.Storage` 177, `Engine.Storage.Package` 59 (Debug); every commit builds and passes the suites it touches. Bench in 3.12.

### 3.12 Platforms, hardening and throughput

Written 2026-11-27 for the stage 1 branch (W03.9). Windows is implemented and tested. Linux and macOS are designed here, not implemented (W03.14, decision D32: no Linux or macOS toolchain, WSL or CI was available, and never-compiled fsync code would read as support); today their stubs fail closed with `eUnsupportedVolume`.

#### Support matrix

| Filesystem | Windows | Linux | macOS |
|---|---|---|---|
| NTFS | Supported | n/a | n/a |
| ReFS | Best suited | n/a | n/a |
| FAT32 | Supported with warning | Not supported | Not supported |
| exFAT | Supported with warning | Not supported | Not supported |
| ext4 | n/a | Supported | n/a |
| XFS | n/a | Best suited | n/a |
| btrfs | n/a | Best suited | n/a |
| ZFS | n/a | Supported with warning | n/a |
| APFS | n/a | n/a | Best suited |
| HFS+ | n/a | n/a | Supported |
| SMB | Supported with warning | Supported with warning | Supported with warning |
| NFS | n/a | Supported with warning | Supported with warning |

Legend: **Best suited** = atomic replace plus cheap reflink or clone for unchanged ranges (later compaction speed-up, not used by stage 1). **Supported** = atomic replace and a durable flush, no clone. **Supported with warning** = the commit runs, but durability or atomicity is weaker or unverified; the log line names the volume class. **Not supported** = fails closed with `eUnsupportedVolume`, old file intact. **n/a** = the pairing does not exist or is not a target.

- NTFS and ReFS on Windows: rename by handle with POSIX semantics. ReFS is "best suited" for block clone (`FSCTL_DUPLICATE_EXTENTS`), not used yet.
- FAT32 and exFAT on Windows: no POSIX-semantics rename, so the `MoveFileExW` fallback runs. It replaces the file but is not crash-safe (D35); hence a warning rather than "supported".
- FAT32 and exFAT on Linux and macOS: no atomic replace guarantee (macOS drivers have no `renamex_np`, `F_FULLFSYNC` may be unsupported); fail closed.
- ext4: dir fsync stays mandatory; `auto_da_alloc` only covers replace-via-rename and replace-via-truncate patterns, not our guarantee.
- XFS and btrfs: reflink (`FICLONERANGE`) exists; XFS needs `reflink=1`.
- ZFS: durability rests on the ZIL; reflink needs OpenZFS 2.2.1 or later, on by default since 2.3.0 (D36). Detect by feature probe, not by version.
- APFS: `clonefile` exists (whole file, destination must not exist); durability needs `F_FULLFSYNC`.
- HFS+: atomic rename, no clone.
- SMB: server-side rename; a handle without share-delete gives a sharing violation (`eLocked`), POSIX-semantics rename is not offered, so the by-name fallback may run. Flush durability is the server's.
- NFS: close-to-open consistency only; `ESTALE` for readers holding the replaced file; no `renameat2` flags.

#### Step sequence per OS

**Windows (as built)**:
1. Open a temp sibling in the same directory, write the new package.
2. `FlushFileBuffers(temp)`. A failure deletes the temp and is never retried.
3. `SetFileInformationByHandle(FileRenameInfoEx)` with `FILE_RENAME_FLAG_REPLACE_IF_EXISTS | FILE_RENAME_FLAG_POSIX_SEMANTICS`; bounded retry on sharing violation or access denied.
4. Flush the target handle, so the rename is durable.
5. Fallback where step 3 is unsupported: close both handles, `MoveFileExW(MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)` once, flush by name; otherwise `eUnsupportedVolume`.

**Linux (planned)**: `open(dir, O_DIRECTORY)`; `open(tmp, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC)` in the same directory (rename needs one mount); write; `fsync(tmp)`; `rename(tmp, target)`; `fsync(dirfd)`. The directory is always fsynced (D36). A failed `fsync` aborts the commit: temp deleted, never retried on the same fd (a failed fsync may leave pages marked clean). A failed directory fsync reports `eFlushFailed` with the new file already visible (`replaced = true`).

**macOS (planned)**: the same order with `fcntl(fd, F_FULLFSYNC)` on the file and plain `fsync(dirfd)` on the directory (D36). `F_FULLFSYNC` unsupported (network or FAT-like volumes) falls back to `fsync` and marks the commit weak.

#### Diagrams

```hg-diagram
sequenceDiagram
    participant C as Caller
    participant S as StorageSystem
    participant P as Processor
    participant B as Blob
    participant O as OS
    C->>S: mutate(package, changes)
    S->>P: commit_package_changes (stack lock held)
    P->>P: plan layout, linker untouched
    P->>B: beginReplace
    B->>O: space check, create temp sibling
    P->>B: write windows (crc on the way)
    P->>B: finishReplace
    B->>O: flush temp
    B->>O: rename over target (retry if locked)
    B->>O: flush target
    B-->>P: ok or CommitError
    P-->>S: result
    S-->>C: result, cached stacks invalidated
```

```hg-diagram
stateDiagram-v2
    [*] --> BeforeSwap
    BeforeSwap --> OldIntact: plan, space, write or temp flush fails
    BeforeSwap --> OldIntact: rename locked after retries (eLocked, eAccessDenied)
    BeforeSwap --> OldIntact: no rename support (eUnsupportedVolume)
    BeforeSwap --> Swapped: rename ok
    Swapped --> Durable: target flush ok
    Swapped --> NewVisible: target flush fails (eFlushFailed, replaced=true)
    OldIntact --> [*]: temp deleted, caller keeps objects dirty
    NewVisible --> [*]: caller treats save as failed, retry rewrites same content
    Durable --> [*]
```

Other kinds on the "before swap" arrow: `eDiskFull`, `eReadOnly`, `eDamagedSource`, `eDeviceError`, `eUnknown`.

```hg-diagram
flowchart TD
    A[Commit on volume] --> B{Platform implemented?}
    B -- Linux or macOS today --> X[eUnsupportedVolume, old file intact]
    B -- Windows --> C{Rename by handle with POSIX semantics supported?}
    C -- yes --> D[Replace by handle, retry on lock]
    C -- no --> E{Close handles, MoveFileExW by name works?}
    E -- yes --> F[Replace by name, warn: not crash-safe]
    E -- no --> X
    F -. query handle open .-> G[eLocked]
```

#### Hardening table

Test names are from the coverage review (`7ab9b048f..876ad4702`) plus the tests added since.

| Fault case | Behaviour | Test |
|---|---|---|
| Archive mutation over a file package (editor save path), package locked, then released | `CommitError` from the archive mutate; retry succeeds | `ArchiveMutateLockedThenSucceeds` |
| Many packages committed in parallel | all succeed; shared context stores are locked | `ManyPackagesInParallelStress` |
| Query on the same package during a commit | query sees old or new bytes, never a short read | `ConcurrentQueryDuringMutate` |
| Rename locked while the commit runs on a fiber | fiber yields and retries; success once released | `MutateAsyncRetriesLockOnFiber` |
| Runtime stopped with a commit in flight | package old or new, no hang | `StopDuringCommitLeavesOldOrNew` |
| Bad header, index or delta shape | `eDamagedSource`, bytes untouched | `PlanRejectsBadLayout` |
| New package routes resolve to the static mutation | no dynamic mutation over a package | `PackageRoutesResolveStatic` |
| Memory package grows past its span | `eDiskFull`, `path` = storage name | `MemoryPackageOutgrowingSpanFailsWithDiskFull` |
| Volume without rename by handle | by-name fallback swaps content | `ByNameFallbackSwapsContent` |
| By-name fallback while a query handle is open | blocked (`eLocked`), old file intact | `ByNameFallbackBlockedByQueryHandle` |
| Foreign or repeated replacement handed to `finishReplace` | rejected with an error | `FinishRejectsForeignAndRepeatedReplacement` |
| Rename fails once, then succeeds | commit succeeds after retry | `RetryThenSuccess` |
| Space check in a missing directory | OS error reported, not a crash | `SpaceCheckInMissingDirectoryReportsOsError` |
| Temp sibling in a missing directory | creation fails with an error | `CreateTempSiblingInMissingDirectoryFails` |
| Heap blob read or write out of range | bounds error | `HeapBlobBounds` |
| Async completion fails | the failure is reported | `FailedCompletionIsReported` |
| Short write into a real temp | target kept, no temp left | `ShortWriteIntoRealTempKeepsFileAndLeavesNoTemp` |
| Memory versus file commit of the same deltas | identical bytes (both blob kinds) | `MemoryAndIoFileGiveSameBytes` |
| CRC32 empty update mid-stream | running value kept (`crc32_z` with null resets it, guarded) | `Crc32` `EmptyUpdateKeepsRunningValue` |
| CRC32 large unaligned buffer | equals the bytewise reference | `Crc32` `LargeUnalignedBufferMatchesReference` |

Already covered before (see the coverage review): `EveryStepFailureKeepsOldPackage`, `LockedPackageReturnsCommitError`, `LockedAfterRetries`, `FlippedContentByteIsDamagedSource`, `FailedFileCommitLeavesNoTemp`, `ReaderHandleOldQueryNew`, `SpentAfterReplace`, `TwoPackagesInParallel`, `FlushFailureAfterSwapFollowsNewFile`.

**Needs an editor or manual run** (not unit-testable): editor level save, reload and restart (`SaveLevel`, `UniverseInit`); power-loss durability; real FAT, exFAT and SMB volumes and antivirus locks; engine shutdown with a save in flight; AddressSanitizer and UndefinedBehaviorSanitizer runs (the 3.8a line is unmet on Windows, D35); an unopenable package path at startup (aborts today, follow-up issue); Linux and macOS (W03.14).

#### Throughput

Commit of a 100 MiB package replacing one 64 KiB archive, ReFS on a SATA SSD (about 550 MB/s), Ryzen 9 5900X, 1 MiB windows. Phases before the CRC change (warm cache; harness replay plus the real bench):

| Phase | ms |
|---|---|
| Read old file | 15-22 |
| CRC32, two passes (old verify, new) | 345-365 |
| Write temp (page cache) | 20-30 |
| `FlushFileBuffers(temp)` | 215-260 (device bound, the one unavoidable wait for a full rewrite) |
| Flush target after rename | 0.5-5 |
| Unexplained (real run vs harness) | 80-200 |

The post-change split of the remaining time was not measured, so there is no breakdown chart for it.

Bottlenecks:

| Id | Where | Cost | Fix | Status |
|---|---|---|---|---|
| B1 | CRCpp single-slice table, two passes | ~350 of ~750 ms | zlib `crc32_z` in `Crc32::update` (same IEEE polynomial, no format change) | done |
| B2 | read, crc, write strictly serial per window | 80-120 ms warm; read time added when cold (~190 ms est.) | double-buffer the next window | follow-up; `Blob` has no async read |
| B3 | full flush after the complete write | 215-260 ms | none for a full rewrite | removed by stage 2 |
| B4 | whole-file rewrite for one 64 KiB change | everything scales with file size | append and flip | stage 2 (its motivation) |
| B5 | per-call lock and `GetFileSizeEx` in `LfsSyncBlob` | < 10 ms | skip | accepted, measured neutral |
| B6 | unexplained 80-200 ms gap | 10-25 % | in-process phase timers in `CommitStats`, remeasure | follow-up |

Window size (64 KiB to 8 MiB) and flushing in pieces were measured neutral and are not levers. An `IoFileBlob` read splits into 256 KiB requests and bounces unaligned reads (est. 10-30 ms warm); the bench only covered `LfsSyncBlob` (follow-up B7).

**Measured update** (D37, RelWithDebInfo bench, ReFS on SATA SSD, 15 rounds each): median ~816 ms (733-1402) before, ~505 ms (472-565) after moving the CRC to `crc32_z`. A 30 s loop (`PackageBench.DISABLED_CommitReplaceLoop`, RelWithDebInfo, 44 rounds, warm cache) gave median 536 ms, p90 629 ms (459-1012). CRC32C was rejected because the format stores CRC-32 IEEE.

**Stage 2 (append and flip)** removes B3 and B4 outright, and with them the per-file-size read, write and CRC cost of B1 and B2: a commit writes the changed archive, the index and a header slot, estimated under 20 ms (not measured). B1 still helps verification and compaction.

Sources (checked 2026-11-27): [fsync(2)](https://man7.org/linux/man-pages/man2/fsync.2.html), [ext4 admin guide](https://docs.kernel.org/admin-guide/ext4.html), [open(2) O_TMPFILE](https://man7.org/linux/man-pages/man2/open.2.html), [syncfs(2)](https://man7.org/linux/man-pages/man2/syncfs.2.html), [LWN: PostgreSQL's fsync() surprise](https://lwn.net/Articles/752063/), [LWN: errseq and block-layer error handling](https://lwn.net/Articles/724307/), [Rebello et al., USENIX ATC 2020](https://www.usenix.org/conference/atc20/presentation/rebello), [Pillai et al., OSDI 2014](https://www.usenix.org/conference/osdi14/technical-sessions/presentation/pillai), [LWN: ext4 and data loss](https://lwn.net/Articles/322823/), [SQLite forum on directory sync](https://sqlite.org/forum/info/903a8f2277bf773330b0cd30d624776d12f7c9e4787f3c772e1fae8bdbc1f466), [Apple fcntl(2) man page mirror](https://keith.github.io/xcode-man-pages/fcntl.2.html), [OpenZFS block cloning commit](https://github.com/openzfs/zfs/commit/479dca51c66a731e637bd2d4f9bba01a05f9ac9f).
