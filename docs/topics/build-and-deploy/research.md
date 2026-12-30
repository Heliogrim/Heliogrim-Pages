# Research: Build System, Packaging and Headless Roles

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](index.md) and [work packages](work.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W53.1 (build system design: cook, package, sign, patch), W53.3 and W53.4 (cook and package CLI, signing, patch packages), W58.1 (roles, orchestration contract), W58.4 (Linux server build) and the build-throughput questions behind the CI jobs. Questions Q53.1 to Q53.3 and Q58.1, Q58.2 are decided (see Decisions in the work page); this page only checks them against evidence.

Reused instead of refetched: Godot export model, CMake `install(EXPORT)`, `/Brepro` status and Artifact Signing basics are in [research-tooling](../../sources/research-tooling.md) section 4 and its verification pass; Agones docs index, zstd benchmark table and Godot `--headless` are in [research-runtime](../../sources/research-runtime.md). C++ modules adoption (clang-cl, Ninja, PCH rejected) is settled in [cxx-modules-design](../quality-and-process/cxx-modules-design.md) and [module-layout-design](../../architecture/module-layout-design.md); only throughput evidence is added here.

Skipped: package format and codec choice (closed in the storage work, see [storage-streaming](../storage-streaming/research.md)); crash symbol upload ([diagnostics-and-crash](../diagnostics-and-crash/research.md)).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Modules build throughput | Ninja plus compiler-driven P1689 scanning; reduced BMIs; one import std/Core partition per bundle (no repeated GMF headers) | Per-bundle `-Wdecls-in-multiple-modules` audit in CI | Header units; `-fmodules-driver`; batch scanning in CMake | Using "10 to 30x faster" blog claims as a planning number |
| Compile caching | sccache (Apache-2.0) with `/Z7` or CMP0141 Embedded, local plus S3-compatible backend | bazel-remote (Apache-2.0) as a shared cache if a REAPI client wrapper is written | sccache module caching for clang-cl; sccache-dist | ccache (GPL-3.0 per upstream, unverified here; clang-cl is only "Level B"); Incredibuild and other paid tools; Unreal UBA (engine-bound, not a standalone product) |
| Cook pipeline | Content-hash keyed incremental cook with a shared content-addressed store (Zen model) | Cook on the fly for editor iteration only | Per-asset-type cook snapshots shared across CI machines | Pak-only "recook everything" model |
| Package layout and patching | Per-asset compression, 1 MiB-aligned, append-only chunk groups (Steam model); zstd `--patch-from` for non-Steam data patches | desync/casync-style chunk store (BSD-3) for own CDN delivery; FastCDC chunker | bsdiff on executables only | bsdiff for large packs (17n memory) |
| Headless server and containers | Linux build of server role, one OCI image per role, plain probes plus graceful drain | StatefulSet `OnDelete` or `partition` rollout for shards | Windows containers | Servers needing a GPU runner (owner ruling) |
| Kubernetes orchestration | Plain StatefulSet plus probes now (matches Q58.1) | Agones adapter (Apache-2.0, CNCF sandbox) for session-style roles | Agones Counters/Lists beta features | Agones as a hard dependency for the single shard |
| Windows signing | Local certificate plus timestamping, pluggable signer; sign every release with one stable identity | Artifact Signing as one signer plug-in (paid, so never required) | Smart App Control behaviour on unsigned dev builds | EV certificate purchase to bypass SmartScreen |

## Modules build throughput  (Serves: W53.1, W62.1, existing modules design)

- CMake 3.28 added module support; scanning is done by the compiler during the build (P1689R5 `.ddi` files), a per-target collate step produces `.modmap` and dynamic dependency files. Ninja or Ninja Multi-Config needs `ninja` 1.11 or newer. `clang-cl` scanning is listed from CMake 4.4 and not with the Visual Studio `ClangCl` toolset; `import std` from CMake 4.5 (Ninja only). Header units are not supported. Check the local CMake version against these before relying on them.
- CMake itself says module builds are no longer embarrassingly parallel (some BMIs must precede importers) and lists future work: batch scanning, skipping importer recompiles when the BMI is unchanged, separate BMI generation for Clang.
- Clang documents two-phase compilation as potentially faster through parallelism, and one-phase as simpler but serialising. Reduced BMI is the default as of Clang 22 and makes "non-cascading changes" stronger (Clang 19+): editing a function body no longer changes importers' BMIs. Mixing `#include` of standard headers with `import std;` is "much slower" than pure import; the docs example shows 1.245 s (headers) against 0.171 s (module map to `import std`) for a hello-world TU, one machine, not representative of a real engine.
- Real-codebase measurement is sober: the deal.II conversion (about 800k lines, Clang 20, CMake, Ninja) reports the library itself builds faster, downstream projects show "no clear trend"; per-TU extremes were 9x time and 11x memory for one converted file. A header-heavy test suite (Boost.Mp11, about 200 TUs, clang-19) went from 2 min 10 s to 39 s; Asio examples were slower at 1 to 3 TUs. Treat gains as large only where many TUs share the same heavy headers or the standard library, and incremental rebuilds (about 45% in the Boost prototype); instantiation and codegen costs do not move.
- Practical implication for Heliogrim: the win comes from `import std;` plus one wrapper partition per bundle for shared third-party headers (Clang's own advice), not from conversion alone. Memory per module TU needs a spike measurement on the CI machine.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| CMake, cmake-cxxmodules(7) | CMake docs, current | full | Should | Defines scanning, generator limits, version gates; ground truth for the build design |
| Clang, Standard C++ Modules | LLVM docs, current | full (first 100k of 113k chars) | Should | Reduced BMI, non-cascading changes, GMF duplication guidance, `-Wdecls-in-multiple-modules` |
| Bangerth, deal.II to modules | arXiv 2506.21654, 2025 | abstract | Should | Only large real-codebase result found; sets expectations (library faster, downstream unclear) |
| Anarthal, C++20 modules and Boost | blog by Boost author, 2024 | listed (search summary) | Can | Own measurements incl. losses at small TU counts; numbers other-library, non-transferable |
| LLVM Discourse, modules increased build times | 2023 | listed | Ignore | Forum thread, pointer only |
| Header units / `-fmodules-driver` | Clang docs | full | Revisit | Experimental; revisit when CMake supports header units |

## Distributed and cached builds  (Serves: W53.2, W62.1; CI cost)

What the engine build uses today (a patched sccache with clang-cl) is in the [compiler cache guide](../../guides/compiler-cache.md).

- sccache is Apache-2.0, supports MSVC `cl` (including response files) and lists clang, but clang-cl appears only in its C++20 modules section: `-fmodule-file` and `-x c++-module` with `-fmodule-output` work, "but not through `-Xclang` or `-clang:`". Clang `-fmodules` and prebuilt-module-path flags skip the cache. Backends: local disk, S3, R2, Redis, GCS, Azure, GitHub Actions cache, WebDAV; multi-level with backfill. For MSVC-style debug info use `/Z7`, or with CMake 3.25+ `CMAKE_MSVC_DEBUG_INFORMATION_FORMAT` Embedded with CMP0141 NEW (otherwise `/Zi` PDBs defeat caching). Hits need identical absolute paths unless `SCCACHE_BASEDIRS` is set; worktree builds therefore need that variable.
- sccache-dist (icecream-style): Windows clients allowed, but builders must be 64-bit Linux or FreeBSD, Windows clients must ship a cross-compilation toolchain by hand, and clang-cl is not covered. Not a fit for a Windows-first clang-cl pipeline without a spike.
- ccache: clang-cl is "Level B" (known to work in many scenarios, not tested before releases); its platform page does not mention modules. Licence not stated on the page; upstream is GPL-3.0-or-later (from memory, not opened), which fails the permissive rule for vendoring and is awkward as a tool dependency.
- bazel-remote (Apache-2.0) is an HTTP/gRPC remote cache for REAPI clients (CAS plus action cache, zstd, S3/GCS/Azure proxy); it states "serving TBs of cache artifacts per day since April 2018". CMake and clang-cl are not REAPI clients, so it only helps if wrapped. Its Windows story is not documented (Linux/macOS scripts, Docker images).
- Unreal's UBA (local and distributed compile plus cache, in Horde) is the shipped reference for a distributed, cached engine build, but sources disagree on Linux host support by version, and it is tied to UBT. Used as design reference only (search summaries, not opened).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| sccache README (Mozilla), Apache-2.0 | GitHub, current | full | Should | Permissive, cl-compatible, S3-style backends, clear `/Z7` rules |
| sccache distributed quickstart | GitHub docs | full | Revisit | Linux-only builders, manual toolchain on Windows; revisit if a Linux cross build of the engine exists |
| ccache platform and compiler support | ccache.dev | full | Ignore | clang-cl Level B, no module statement, GPL |
| bazel-remote README, Apache-2.0 | GitHub, current | full | Can | Good shared cache server if a REAPI wrapper exists; no Windows statement |
| Unreal Build Accelerator / Horde | Epic docs and roadmap | listed (search summaries) | Revisit | Evidence a distributed-plus-cache design works at engine scale; not usable standalone |

## Content cooking pipelines  (Serves: W53.1, W53.3; Q49.1 runtime representation)

- Unreal's pipeline (per search summaries of its docs, official pages did not render): Editor, CookCommandlet, stage, then pak, IoStore or Zen container. Cook by the book is the default for final builds; cook on the fly serves content over the network from a cook server for iteration; Project Launcher has "Iterative Cooking: only cook content modified from previous cook". Zen Server serves as shared DDC and as a cooked output store; `-cookincremental` is listed from UE 5.5. The reported 5.5 to 5.7 gains (shared DDC production-ready, incremental-cook false recooks mostly fixed) come from a third-party tutorial and are not evidence.
- Unity Addressables and Godot export are the lighter alternatives: Addressables ships "only the changed content" through a content update build plus catalog (the details pages were not readable); Godot uses a PCK that pairs with any compatible executable (already verified in research-tooling).
- The shared point across engines: cook output is keyed by a hash of source asset, importer version and settings, stored content-addressed, and shared between machines; the cook is a separate role from the editor. This matches the work page's `CookStep` and the worker role.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Unreal Packaging / Build Operations / UCookOnTheFlyServer docs | Epic docs | listed (search summaries) | Can | Reference for incremental cook plus shared store; Epic pages unreadable here |
| Unity Addressables content update builds | Unity docs 2.3 | abstract | Can | Reference for catalog-based delta distribution |
| Godot export docs | reused, research-tooling | full | Should | Smallest model: prebuilt runtime plus data package |
| Unreal Zen shared DDC (third-party tutorial) | 2025 | listed | Ignore | Third-party claims, no numbers worth using |

## Package layout and patching  (Serves: W53.4 data-only patch package)

- Steam depots (Valve docs, authoritative for that platform): files are split into about 1 MB chunks, compressed and encrypted per chunk; unchanged chunks are matched against the previous build; each depot version gets a 64-bit manifest ID. Valve warns that pack files with absolute offsets in a TOC make "a few small edits" force clients to download "over half the entire file", that a changed 8-byte offset yields a new 1 MB chunk, and that the client rebuilds a 25 GB pack even for a 10-byte change. Guidance: keep changes local, do not reorder assets, group by level or feature, add new pack files for updates, no embedded filenames or timestamps, per-asset compression, pack files of "one or two gigabytes", and 1 MiB padding alignment (Unreal: `-patchpaddingalign=1048576 -blocksize=1048576`). The page does not say whether the chunking is content-defined; the alignment advice suggests fixed blocks (inference).
- zstd `--patch-from`: the old file is a dictionary for the new one; long-range matching turns on automatically; dictionary limit raised from 32 MB to 2 GB; at level 19 patch size is similar to bsdiff, ">200x" (level 1) and ">100x" (level 3) faster, and much less memory. Measured on source tarballs (zstd, WordPress, LLVM, Linux kernel), hardware not stated, exact numbers only in charts: not a measurement of game packs.
- bsdiff: needs max(17n, 9n+m) bytes to diff, n+m to patch, bzip2 output, patches typically 50 to 80% smaller than Xdelta on executables (author's claim, 2003 hardware). Fine for executables, unsuitable for multi-GB packs.
- Content-defined chunking: FastCDC is about 10x faster than Rabin CDC and 3x faster than Gear/AE CDC with nearly the same dedup ratio (paper claim). desync (BSD-3, casync-compatible) shows the model end to end: chunks named by hash on any static host (S3, web server, OCI registry), index files, server never computes deltas, zstd chunks; on six Debian images a client one year behind downloaded 167.8 MB of a 292.2 MB full pull (about 43% less). Compressed or encrypted data deduplicates poorly, which is the same lesson as Valve's per-asset compression rule.
- Implication: the package format wants stable, append-only, aligned chunk groups, and per-asset (not per-archive) compression, so every delivery mechanism (Steam, own CDN with a chunk store, zstd patches) works. The signed per-archive SHA-256 manifest (Q53.3) is compatible: manifests hash archives, chunk stores hash chunks.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Valve, Uploading to Steam (SteamPipe) | Steamworks docs | full | Should | Concrete, shipped layout rules for patch-friendly packs |
| Facebook, Zstandard as a patching engine | zstd wiki, 2020 | full | Should | Cheap patch tool in a codec we already ship; memory and speed beat bsdiff |
| Xia et al., FastCDC | USENIX ATC 2016 | abstract | Can | Fast CDC if an own chunk store is built; still current reference |
| folbricht, desync (BSD-3) | GitHub | full | Can | Working casync-format chunk store; usable as a design model or tool for own delivery |
| Percival, bsdiff | 2003 | full | Revisit | Executables only; superseded for large data by zstd patch-from |

## Headless server builds and Kubernetes orchestration  (Serves: W58.1, W58.4; Q58.1)

- Kubernetes StatefulSet (docs read to the Limitations section): sticky per-pod identity (`name-0`, `name-1`), stable storage via `volumeClaimTemplates`, headless Service required. For shards: scale-down always removes the highest ordinal, so an empty shard cannot be chosen; a default rolling update restarts every shard including live ones, so use `partition` or `OnDelete`; `minReadySeconds` (stable since 1.25) gates availability; `terminationGracePeriodSeconds` plus a preStop or SIGTERM handler is where player drain lives; volumes are not deleted on scale-down (`persistentVolumeClaimRetentionPolicy`). `OrderedReady` rollouts can reach a state needing manual repair. This supports the Q58.1 ruling and names the operational gaps the orchestration contract must cover (drain, readiness separate from health).
- Agones: Apache-2.0, 2017 start by Google with Ubisoft, moved to the CNCF at Sandbox level (post dated 2026-03-23), 250+ contributors, CRDs GameServer, Fleet, FleetAutoscaler and GameServerAllocation, C++ SDK. Feature stages: Counters and Lists, SidecarContainers and ScheduledAutoscaler are still beta, "recommended for only non-business-critical uses" per its own definition. Evidence at scale is thin: Ubisoft says it uses Agones "in some production games" (hedged wording), the adopters list names about 18 studios, a 2023 PlayStation talk said none of its game servers ran on Agones yet; no public player or server counts. The only official numbers found are an old load test (4000-replica fleet, 523,204 allocations, 6,841 failures, about 1.3%) and a 2018-era issue (0 to 1000 servers in 19.4 minutes with cluster autoscaling off); both are stale and the load-test text was a search snippet. An SDK-driven counter or label change takes about a second to reach the allocator. Agones is designed for session servers; a long-lived sharded MMO world is not its target pattern, which is consistent with Q58.1.
- Windows game servers: Agones has a Windows guide (not read), but Heliogrim's first server target is Linux (Q58.2).
- Container images: no authoritative source on minimal engine server images was opened; Unreal and Godot headless modes (reused from research-runtime) are compositions of the same binary with null renderer.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Kubernetes docs, StatefulSets | k8s.io, current | full (about 80% of page) | Should | Identity, storage and rollout semantics for shard pods; pins the drain and rollout requirements |
| Agones README and Apache-2.0 licence | GitHub | full | Can | Adapter target for session roles; licence fits |
| Agones feature stages | agones.dev | full | Can | Defines which features are stable; tells what the adapter may rely on |
| CNCF, Agones moves to CNCF | CNCF blog, 2026 | full | Can | Governance and adoption statements, no scale numbers |
| Agones load-testing results (pkg.go.dev, GitHub issue) | about 2018 to 2022 | listed | Ignore | Stale, snippet-level, not evidence for MMO scale |
| agones-lite PRs | 2025/26 | listed | Ignore | Unofficial clone, not Kubernetes |
| Agones reused docs index and C++ SDK | research-runtime | full | Can | See [research-runtime](../../sources/research-runtime.md) |

## Windows code signing  (Serves: W53.4; Q53.2, Q53.3)

- CA/Browser Forum Code Signing Baseline Requirements v3.11.0: private keys must live in a hardware crypto module since 2023-06-01 (so a public-CA certificate is a hardware token or a managed HSM service, not a file); certificates issued on or after 2026-03-01 may be valid at most 460 days (effective with ballot CSC-31, 2025-11-07); RSA-3072 minimum; SHA-1 banned; timestamp tokens are covered, which keeps signatures valid after the certificate expires. The 460-day limit means renewal and re-signing is yearly, so a CI signing flow cannot assume a three-year certificate.
- Microsoft SmartScreen doc (May 2026): reputation is publisher plus file-hash based; a valid OV or EV certificate still shows a warning at first download, "EV certificates no longer bypass SmartScreen"; a self-signed certificate behaves like no signature; reputation builds over weeks and hundreds of clean installs; changing the signing identity resets the publisher signal; on Windows 11 Smart App Control may block unsigned executables without positive reputation. This favours the ruled flow: consistent identity, sign every release, guide the developer, do not tell them EV is required.
- Artifact Signing (renamed Trusted Signing): managed, HSM-backed (FIPS 140-3 level 3), digest-only signing, supports public trust, private trust, VBS enclave and test signing; from 9.99 USD per month per the SmartScreen page; needs identity validation. It is paid, so it is only a plug-in, never a requirement (owner rule on paid software applies to Heliogrim itself, not to the game developer's choice of signer).
- Local certificate path (ruled default): a self-signed or own-CA certificate gives integrity and a stable identity inside a studio, but SmartScreen treats it as unsigned; the guided flow must say so plainly. Timestamping must be part of the default so signatures outlive certificates.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| CA/B Forum, Code Signing Baseline Requirements 3.11.0 | CA/B Forum, 2026 | full (first 100k of 302k chars; section 6 text partly cut) | Should | Authoritative key-storage, validity and timestamp rules the guided flow must explain |
| Microsoft, SmartScreen reputation for Windows app developers | Microsoft Learn, 2026-05 | full | Should | Authoritative on what signing does and does not buy |
| Microsoft, What is Artifact Signing | Microsoft Learn, 2026 | abstract (overview page) | Can | One pluggable signer; HSM-backed and CI-friendly; paid |
| Artifact Signing basics, `/Brepro` | reused, research-tooling | full | Can | `/Brepro` undocumented officially; community only |

## Tension with rulings

- Q58.1 (plain probes now, Agones later): no conflict. The evidence even strengthens it: Agones' beta/alpha status for counters and lists, thin public scale evidence, and the session-server design.
- Q53.1 (static game code in shipping, DLL path for runtimes and third-party libs): no source here contradicts it; modules evidence says nothing about static versus DLL linking, and BMIs are build-time only.
- Work page `Done when` "a second build with no changes is byte-identical": modules add BMI and path-dependent state (clang embeds paths; sccache hits need identical absolute paths or `SCCACHE_BASEDIRS`), so reproducibility needs an explicit `/pathmap`-style check in the modules build. `/Brepro` itself has no official Microsoft page (see research-tooling).
- Topic page expects "a data-only package for patches": consistent with Valve's "add new pack files for updates" guidance and zstd patch-from; no conflict.

## Gaps

- clang-cl plus CMake modules scanning is listed from CMake 4.4 and `import std` from 4.5; the owner workstation runs CMake 4.5.0 (checked 2026-12-01), so both gates are met there. Needs a spike: clean and incremental build time, peak RSS per TU, on the CI machine, with and without sccache (modules caching on clang-cl is partial).
- No measured build-time data for a game engine converted to modules was found; deal.II and Boost are the nearest, numbers non-transferable.
- Agones: no official scale or allocation latency numbers newer than about 2022; Windows game-server guide not read. A single-shard MMO needs a StatefulSet drain and rollout design spike, not more reading.
- Unreal cook, Zen and UBA official pages did not render; only search summaries (`listed`). Re-read when needed for the cook design (W53.1).
- Unity Addressables update workflow subpages not read.
- Container image practice (distroless, base image size, Linux sanitizer builds) and Windows containers: not researched.
- Steam chunking algorithm (fixed versus content-defined) is not stated by Valve; do not assume CDC.
- ccache licence not opened; sccache `clang-cl` support beyond modules flags unverified.

## Sources

1. CMake. cmake-cxxmodules(7). https://cmake.org/cmake/help/latest/manual/cmake-cxxmodules.7.html (BSD-3-Clause, not opened)
2. LLVM. Standard C++ Modules. https://clang.llvm.org/docs/StandardCPlusPlusModules.html (Apache-2.0 with LLVM exception, not opened)
3. W. Bangerth. Experience converting a large mathematical software package written in C++ to C++20 modules. arXiv:2506.21654, 2025 (v2 2026). https://arxiv.org/abs/2506.21654
4. Anarthal (Boost author). C++20 modules and Boost: an analysis / a prototype. https://anarthal.github.io/cppblog/modules (listed)
5. Mozilla. sccache. https://github.com/mozilla/sccache (Apache-2.0)
6. Mozilla. sccache distributed quickstart. https://github.com/mozilla/sccache/blob/main/docs/Distributed.md
7. ccache. Platform, compiler and language support. https://ccache.dev/platform-compiler-language-support.html (licence GPL-3.0-or-later, unverified)
8. buchgr. bazel-remote. https://github.com/buchgr/bazel-remote (Apache-2.0)
9. Epic Games. Unreal Build Accelerator / Horde remote compilation; Build Configuration. https://dev.epicgames.com/documentation/unreal-engine/horde-unreal-build-accelerator-and-remote-compilation-tutorial-for-unreal-engine (listed; Unreal EULA, not vendorable)
10. Epic Games. Packaging Your Project; Build Operations; UCookOnTheFlyServer. https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project (listed)
11. Unity. Addressables content update builds. https://docs.unity3d.com/Packages/com.unity.addressables@2.3/manual/ContentUpdateWorkflow.html (abstract)
12. Valve. Uploading to Steam (SteamPipe). https://partner.steamgames.com/doc/sdk/uploading
13. Facebook. Zstandard as a patching engine. https://github.com/facebook/zstd/wiki/Zstandard-as-a-patching-engine (BSD-3-Clause or GPL-2.0 dual; use BSD)
14. C. Percival. Naive differences of executable code (bsdiff). 2003. https://www.daemonology.net/bsdiff/ (licence not stated on page)
15. W. Xia et al. FastCDC. USENIX ATC 2016. https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia
16. folbricht. desync. https://github.com/folbricht/desync (BSD-3-Clause)
17. Kubernetes. StatefulSets. https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/ (Apache-2.0 project)
18. Agones. README and licence. https://github.com/googleforgames/agones (Apache-2.0)
19. Agones. Feature stages. https://agones.dev/site/docs/guides/feature-stages/
20. CNCF. Agones moves to the CNCF. https://www.cncf.io/blog/2026/03/23/agones-moves-to-the-cncf-a-new-era-for-open-source-multiplayer-game-infrastructure/
21. Agones. Load testing (pkg.go.dev grpc command; GitHub issue "Load testing framework"). https://pkg.go.dev/agones.dev/agones/test/load/allocation/grpc (listed)
22. CA/Browser Forum. Code Signing Baseline Requirements 3.11.0. https://cabforum.org/working-groups/code-signing/requirements/
23. Microsoft. SmartScreen reputation for Windows app developers. https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation
24. Microsoft. What is Artifact Signing. https://learn.microsoft.com/en-us/azure/artifact-signing/overview
25. Reused: [research-tooling](../../sources/research-tooling.md) section 4 (Godot export, CMake `install(EXPORT)`, `/Brepro`); [research-runtime](../../sources/research-runtime.md) (Agones docs, zstd benchmark table, Godot `--headless`).
