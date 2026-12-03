# Research: Storage, Streaming, Virtual Textures and World Partition

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/storage-streaming.md) and [work packages](../work/storage-streaming.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves the open chunks: **W17.1/W17.2** (virtual texturing, Q17.1), **W40.1/W40.2** (world partition, Q40.1 to Q40.3), **W03.7** (texture import format, positional sub-region reads), the DirectStorage/GDeflate question (Q03.2, Q03.3, Q03.8 follow-up) and the asset index / derived-data cache angle (touches S41, W03.x package layout). W08.x (memory model) is only touched where evidence came with the streaming sources.

Closed, one line each (not re-researched; see [storage design](../../architecture/storage-design.md) and [storage exploration](../../architecture/storage-exploration.md)):

- W03.1/W03.2 resolved-stack reuse: done (PR #169).
- W03.3/W03.4 async request path and IOCP backend: done 2026-11-16, IOCP first, DirectStorage kept in view (Q03.2, Q03.8).
- W03.5/W03.6 codec and IO tuning: LZ4HC 9 per 64 KiB chunk, cap 32, 2 MiB byte budget, unbuffered chunk reads (Q03.3, Q03.5, Q03.7, Q03.9).
- W03.8/W03.9 crash-safe commits: stage 1 (copy and replace) merged (PR #268); W03.10 to W03.14 are execution chunks.
- Earlier verified base (DirectStorage Xbox doc, IoRing header, io_uring, UE5 LWC, zstd/LZ4 table): [research-runtime](../sources/research-runtime.md) section 2; reused, not refetched. Nanite page streaming: [research-siggraph-2019-2023](../sources/research-siggraph-2019-2023.md#nanite-deep-dive). Per-cell GI persistence: [research-open-topics](../sources/research-open-topics.md#per-cell-gi-persistence). Interest management for cells: [research-runtime](../sources/research-runtime.md) section 3 (Boulanger et al.).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Virtual texturing mechanism (W17.1) | Feedback-driven pages with software page table; LRU/locked page lists; global LOD bias on oversubscription; 4-texel border; blend-in of coarse pages | Hardware sparse residency (64 KiB tiles) as an optional backend; stochastic trilinear (UE style) | Sparse binding cost on target GPUs; a texel-feedback equivalent in Vulkan | Mega-texture "unique texturing" authoring (id Tech 5 style) as the content model |
| Texture streaming alternative | Mip streaming stays for non-VT assets | Tile-granular streaming of mip tails via the same chunk index (W03.7) | | |
| Windows IO backends | IOCP unbuffered (ruled) | IoRing (Win 11 22000+) as an IOCP replacement later | DirectStorage CPU-only mode (queue API, built-in CPU decompress) | DirectStorage GPU decompression on a Vulkan-only renderer |
| GPU decompression | GDeflate-compatible chunk format kept possible (64 KiB tiles match our chunk size) | `VK_EXT_memory_decompression` once drivers expose it | When a Vulkan path exists on both RDNA3 and Ada | nvCOMP (not a permissive source dependency) |
| World partition cells (W40.1) | Fixed 2D grid cells keyed by integer coords; a single runtime grid; streaming sources with per-source priority and target state; per-cell package | Quadtree/hierarchy for priority and server interest (ruled Q40.1); distance plus velocity lookahead | HLOD generation per cell group as a cook step | One-file-per-actor as the cook format (editor concern, not runtime) |
| Prefetch / prediction | Load vs activate split (prefetch state); lookahead from speed times pipeline latency | Designer-extensible streaming strategies (Decima) | Learned/route prediction | |
| Asset index and package ordering | Whole-game dependency graph at cook time; graph-ordered pack with logical-to-physical block index; files kept open, in-memory directory; overlay patch index | Metadata-in-memory asset DB for tools | | Per-asset loose files at shipping |
| Derived-data cache | Content-keyed local cache with a shared/remote tier and pak fill for distribution | Zen-like server later | | Shipping builds using a DDC |
| Hashing / vendorable libs | LZ4, libdeflate (MIT), BLAKE3 (CC0/Apache-2.0) | xxHash-class fast hash for non-security keys | | GPL/proprietary codecs (Oodle, nvCOMP binaries) |

## Virtual texturing and texture streaming  (Serves: W17.1, W17.2, W03.7; Q17.1)

- id Tech 5 (Rage) is the shipped baseline: a 128k x 128k virtual texture is 1024 pages per side; the pipeline is feedback analysis, fetch page, unmap, transcode (DCT to DXT, typically 2 to 6 kB in, 40 kB out per page), map, with resident pages in a quadtree per virtual texture and free/LRU/locked lists. Virtual texturing cost about 8 ms of a 60 Hz frame on 2009 CPUs and consoles (non-transferable absolute number).
- Reported pitfalls with direct design consequences: a 4-texel border is needed for bilinear and anisotropic (max aniso 4); when the working set exceeds physical pages (example 1024 vs 64 pages) the feedback LOD bias is raised globally instead of thrashing; LOD snap under high latency is hidden by upsampling the coarse page immediately and blending finer data in as it arrives. The feedback pass is rendered into a small buffer and analysed breadth-first in quadtree order with priority.
- UE5 SVT (current shipping engine): feedback comes from the GPU, requests are reactive (pop-in possible), tiles are small and fixed, default tile border 4, stacks of up to 8 layers sharing UVs cost 3 to 4 fetches, each sample at least two texture fetches plus math, trilinear is approximated stochastically (noise, hidden by TAA). The page lists no sparse/software split and no tile size, so those stay open.
- Software versus hardware sparse: the AMD/id course contrasts software VT (own page table, own address translation, own filtering, works on any hardware) with partially resident textures (hardware page table, 64 KiB granularity, driver-dependent). Software costs a second read per sample; hardware wastes memory when a 64 KiB page is partly used (patent-text claim, secondary). Hardware binding cost is anecdotal: one 2023 NVIDIA forum measurement gave 0.25 ms for 1 page, 30 ms for 730 pages, 3.6 s for 9200 pages via `vkQueueBindSparse`, against under 10 us to "bind" 10k pages in a compute shader for a software table (single setup, pointer only). Heliogrim already uses `sparseResidency` for cube maps, so the driver path is known to exist; the question is update cost per frame at VT scale.
- D3D12 Sampler Feedback (MinMip and MipRegionUsed maps, 64 KB mip-region tiles, feedback maps typically 256 to 512 bytes, over 99% of updates may be discarded) is the vendor-spec design for hardware feedback; it is D3D12-only, so Vulkan needs a shader-written feedback buffer (what Rage and UE do). For Heliogrim that feedback pass is the visibility-buffer material resolve (S15).
- A 2025 HPG-track paper on texture streaming for GPU ray tracing is directly relevant to ray-query shadows/reflections hitting non-visible texels, but the page returned 403 (listed only).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| van Waveren, id Tech 5 Challenges [1] | 2009, SIGGRAPH Beyond Programmable Shading | full (VT slides; job-system half skimmed) | Should | Shipped pipeline; thrash, LOD snap and border findings transfer; age noted, successor is UE SVT [3] |
| Mittring, Advanced Virtual Texture Topics [2] | 2008, SIGGRAPH Advances | abstract | Can | Filtering, block compression, UV borders, LOD selection; body not read |
| Epic, Streaming Virtual Texturing docs [3] | 2026, UE docs | full (page) | Should | Current shipped practice: reactive feedback, border 4, stacks, stochastic trilinear |
| Obert, van Waveren, Sellers, Virtual Texturing in Software and Hardware [4] | 2012, SIGGRAPH course | abstract | Can | Frames software-versus-PRT choice; supports Q17.1 default; body not read |
| Microsoft, Sampler Feedback spec [5] | 2020+, D3D12 spec | full | Ignore | D3D12-only; keep as design reference for feedback-map layout and "discard 99%" tip |
| Barrett, Sparse Virtual Textures [6] | 2008, GDC | listed | Revisit | Original software-VT description; not opened |
| Texture Streaming Pipeline for Real-Time GPU Ray Tracing [7] | 2025, ACM (HPG short) | listed | Revisit | Trigger: when ray-query materials need streamed textures (S15/S20) |
| NVIDIA forum, sparse bind cost [8] | 2023, forum | pointer | Ignore as evidence | Single anecdote; spike to measure on RDNA3 and Ada instead |

## Windows IO backends, DirectStorage, GPU decompression  (Serves: Q03.2, Q03.3, Q03.8, W03.7)

- DirectStorage 1.1 GPU decompression targets D3D12 resources (buffer, texture region, subresources, tiles) only; requests into system memory always decompress on CPU. It needs D3D12 plus SM 6.0, runs on three queues (compute for decompress, two copy queues), and the app steers GPU load by request count. Microsoft's sample showed 5.65 GB loaded in 0.8 s (GPU) against 2.36 s (CPU, all cores at 100%, versus about 15% with GPU) on an undisclosed PC; Intel reported 21.67 GB/s on Arc A770 (Samsung 980 Pro, Win 11 22621; GDeflate on GPU against zlib on CPU). These are vendor numbers on non-matching setups. With a Vulkan-only renderer this path has no direct sink: interop with Vulkan buffers is unverified here.
- GDeflate: DEFLATE bitstream re-ordered for 32-way parallel decode, same ratio as DEFLATE bar end effects; data split into independent 64 KiB tiles (one thread group each on GPU, one thread each on CPU). That equals our 64 KiB chunk, so a GDeflate-capable chunk table is a re-cook, consistent with the Q03.3 ruling. The reference repo ships a CPU compressor/decompressor, HLSL decompressor and a modified libdeflate; DirectStorage is MIT, the bundled libdeflate is MIT, the GDeflate directory licence was not stated on the page (blog announced Apache-2.0; check the LICENSE file).
- Vulkan has a cross-vendor path: `VK_EXT_memory_decompression` (ratified, extension 551, NVIDIA authors plus LunarG, 2025-01-23) adds `vkCmdDecompressMemoryEXT` and an indirect-count form, a decompression pipeline stage, and 64 KB-block GDeflate 1.0 as the example method. Device support and which AMD/NVIDIA driver versions expose it is not verified (the reference page lists no vendor matrix). It matches the Q03.8 "kept in view" note.
- IoRing (Win32 `ioringapi.h`): submission/completion queue pair, `BuildIoRingReadFile`, registered buffers and file handles, cancel request, `SetIoRingCompletionEvent`; minimum Windows build 22000. A viable IOCP successor with fewer syscalls, but a measurement is needed before replacing the ruled IOCP path.
- Mitigation for the "requests in flight" question: DirectStorage advice (batch size tied to staging buffer, about 128 MiB to fully saturate the IO stack, tail effect on small batches) matches the Q03.9 burst-versus-latency discussion; treat it as one more data point, not a rule.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Microsoft, DirectStorage 1.1 Now Available [9] | 2022, DirectX blog | full | Revisit | Best GDeflate/queue description; trigger: a Vulkan-visible sink exists |
| Microsoft, DirectStorage repo and GDeflate sample [10] | 2022+, GitHub (MIT) | abstract | Can | Reference GDeflate codec and HLSL for a chunk-format experiment |
| Khronos, VK_EXT_memory_decompression [11] | 2025, Vulkan registry | full (page) | Revisit | Vulkan-native GDeflate; trigger: confirmed on RDNA3 and Ada drivers |
| Microsoft, ioringapi.h [12] | 2022, Learn | abstract | Can | IOCP alternative on Windows 11 builds; measure first |
| NVIDIA, nvCOMP [13] | archived 2026-07 | abstract | Ignore | CUDA/binary library, licence not confirmed permissive |
| Ebiggers, libdeflate [14] | MIT | abstract | Can | Fast CPU deflate for a CPU GDeflate path or fallback |

## World partition streaming  (Serves: W40.1, W40.2; Q40.1 to Q40.3)

- Shipped reference one (UE5 World Partition): one persistent level split into grid cells; the example runtime grid uses 256 m cells (editor spatial hash 51200 UU); a 2D runtime hash is the default and the docs warn that more than one grid can hurt; loading range example 768 m; streaming sources (player controllers by default) have shape, priority and target state (Loaded or Activated), overlapping cells take the highest priority and state; HLODs are generated per cell via a commandlet; data layers gate actors; one-file-per-actor serves editing. This matches the ruled Q40.1 start (256 m leaf, quadtree for priority and interest) and Q40.2 (2D columns plus height layers); UE has no height layers, so caves/tunnel layers remain Heliogrim design work.
- Shipped reference two (Decima, Horizon Zero Dawn): content is a graph of 300,000 files, 16 million objects, 20 million links (Horizon), converted offline into 189,000 core files (20 GiB) plus 30,000 stream files (15 GiB). Streaming is decoupled from content: streaming links mark subgraph roots; per-frame "streaming strategies" (AlwaysLoaded, TileBased, AreaBased with a loading hull and a separate activation hull, ProgramBased designer logic) queue load/unload. The tile strategy kept 9 high, 9 medium, 9 low tiles around the player plus 12 very-low always loaded: a four-tier LOD-by-distance ring. Files are reference counted so a subgraph load adds only missing files. This is the closest modern evidence for "load vs activate" as separate hulls and for designer-extensible policies.
- Prefetch and prediction: the only evidence found is Decima's prefetch files (the whole-game file hierarchy, generated at conversion, give depth-first ordered file lists per graph) and community-level rules (lookahead at least max speed times IO plus decompress plus activate latency) which are pointers only. No peer-reviewed measurement of predictive cell streaming was found; velocity or route prediction is therefore **Revisit**, not Should.
- Persistence at the leaf (Q40.1) and per-cell GI persistence line up with existing notes; the interest management literature already collected ([research-runtime](../sources/research-runtime.md) section 3) is the server-side half.
- HLOD: the UE page covers merged proxy mesh/material for actor groups; clustering and World Partition layering are not on that page. Our own split (S18 per-mesh far LOD, S25 impostors, S40 merged multi-actor proxies) is already recorded in [far-field proxies](../sources/research-open-topics.md#far-field-proxies).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Epic, World Partition docs [15] | 2026, UE docs | full (page) | Should | Shipped cell grid, sources with priority and target state; confirms 256 m example and single 2D grid |
| Epic, HLOD docs [16] | 2026, UE docs | full (overview only; via [existing report](../sources/research-open-topics.md#far-field-proxies)) | Revisit | HLOD as a cook step; trigger: W40.2 flythrough shows far-cell cost |
| Guerrilla, Streaming the World of Horizon Zero Dawn [17] | 2023 (talk on Horizon Zero Dawn 2017), Guerrilla site | full (slides, first 420 text lines) | Should | Best open evidence for strategies, load/activate hulls, ref-counted file graph, ring tiers |
| Marvel's Spider-Man technical postmortem (Ruskin) [18] | 2019, GDC | listed | Revisit | Fast traversal (over 20 m/s) streaming; GDC Vault not opened |
| Aokana: SVDAG open-world streaming [19] | 2025, arXiv | abstract | Ignore | Voxel renderer; out of scope for cell streaming (numbers: tens of billions of voxels, up to 4.8x faster, hardware not stated) |

## Asset index, package layout, derived-data cache  (Serves: W03.7, W03.10+, S41)

- Decima packaging (shipped, PS4): about 220,000 files exceeded platform package limits, so files are recombined into a few large pack files, kept open for the process life with an in-memory directory and positional reads only (no open/seek/close), ordered by depth-first content graph with files grouped by streaming-link subgraph; uncompressed files are written in 256 KiB blocks, blocks are compressed, and an index maps logical to physical offsets; the patch is an overlay on the base index (no delta compression; the 1.30 patch was about 98 MiB). Read throughput measured on PS4 HDD: about 90 MiB/s shipped packages versus about 50 MiB/s for the dev layout. Hardware and medium differ from ours (non-transferable numbers), but the design matches the chosen layout (64 KiB compression chunk, chunk table, logical to physical map) and the positional-read requirement of W03.7.
- Decima tools side (Forbidden West): asset database and content loading redesigned for millions of files; metadata for every asset held in memory; content streamed from one central server; no per-file reads needed to work. Slides are a PPT (not opened), so mechanisms stay unknown beyond the abstract.
- UE Derived Data Cache: layered local, shared (filesystem or Zen server on LAN) and cloud tiers; lookup is fastest tier first, copy into the fastest tier on a hit, generate on a miss; data is disposable and regenerable; distribution via a read-only pak (`.ddp`); cooked builds use no DDC; Zen is the default local store from 5.4. The page does not describe key construction or invalidation, so the cache key design has no shipped evidence here.
- Hash choice for content addressing (S41 consumes chunk boundaries): BLAKE3 is a Merkle tree internally (parallel, incremental, verified streaming), CC0 or Apache-2.0, C implementation with SIMD; vendor numbers are on a 2019 Cascade Lake-SP at 16 KiB inputs. A fit for chunk-level addressing; a simpler non-cryptographic hash may suffice for local keys (not researched).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Guerrilla, Streaming the World of Horizon Zero Dawn [17] | 2023, Guerrilla site | full (slides) | Should | PackFile layout, graph-ordered files, block index, overlay patches |
| Marcelis, Scaling Tools for Millions of Assets [20] | 2023, Guerrilla site | abstract | Can | In-memory asset metadata and central content server; body not read |
| Epic, Derived Data Cache docs [21] | 2026, UE docs | full (page) | Can | Tiered cache, pak fill; key scheme unknown |
| BLAKE3 repository [22] | CC0 / Apache-2.0 | abstract | Can | Chunk-level content addressing with incremental hash |

## Tension with rulings

- **Q03.8 "no DirectStorage backend now, kept in view"** holds, with a sharper reason from the evidence: the shipped GPU-decompress path writes into D3D12 resources, while Heliogrim is Vulkan-only. The Vulkan-side successor is `VK_EXT_memory_decompression`, and the 64 KiB chunk and "codec per chunk" rulings already keep a GDeflate re-cook open. No ruling is contradicted.
- **Q03.3 "candidates must include a codec DirectStorage can decompress on the GPU (GDeflate)"** is satisfied by libdeflate (MIT) plus the DirectStorage GDeflate reference; the DirectStorage runtime itself is not required to produce GDeflate chunks. The GDeflate directory's licence needs a LICENSE file check before vendoring.
- **Q40.2 "2D columns with height layers"**: UE World Partition is a 2D hash too, but has no authored height layers; no external evidence supports or contradicts the layer scheme.
- **Q17.1 default "software first"**: evidence supports it (Rage and UE ship software VT; sparse bind cost anecdotes are poor), no tension.

## Gaps

- No peer-reviewed or shipped measurement of predictive/route-based cell prefetch; the Spider-Man and Horizon Forbidden West packaging talks are listed only (GDC Vault, PPT).
- Sparse bind and update cost on RDNA3 and Ada under Vulkan (needs a spike); `VK_EXT_memory_decompression` vendor/driver availability; Vulkan interop with DirectStorage destinations.
- GDeflate licence file, nvCOMP licence, and whether Mittring (body), Barrett and the 2025 ray-tracing texture-streaming paper add anything beyond what is here.
- DDC key construction, content-hash scheme and invalidation rules (UE page is silent); HLOD clustering method for cell groups.

## Sources

1. van Waveren, J.M.P. id Tech 5 Challenges: From Texture Virtualization to Massive Parallelization. SIGGRAPH 2009, Beyond Programmable Shading. https://mrelusive.com/publications/presentations/2009_siggraph/05-JP_id_Tech_5_Challenges.pdf
2. Mittring, M. Advanced Virtual Texture Topics. SIGGRAPH 2008, Advances in Real-Time Rendering. https://advances.realtimerendering.com/s2008/SIGGRAPH%202008%20-%20Advanced%20virtual%20texture%20topics.pdf , DOI 10.1145/1404435.1404438
3. Epic Games. Streaming Virtual Texturing in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/streaming-virtual-texturing-in-unreal-engine
4. Obert, J., van Waveren, J.M.P., Sellers, G. Virtual Texturing in Software and Hardware. SIGGRAPH 2012 Courses. https://dl.acm.org/doi/10.1145/2343483.2343488
5. Microsoft. Sampler Feedback. DirectX-Specs. https://microsoft.github.io/DirectX-Specs/d3d/SamplerFeedback.html
6. Barrett, S. Sparse Virtual Textures. GDC 2008 (listed, not opened).
7. A Texture Streaming Pipeline for Real-Time GPU Ray Tracing. ACM, 2025. https://doi.org/10.1145/3721239.3734098 (403; listed)
8. NVIDIA Developer Forums. Sparse texture binding is painfully slow. https://forums.developer.nvidia.com/t/sparse-texture-binding-is-painfully-slow/259105 (pointer only)
9. Microsoft. DirectStorage 1.1 Now Available. DirectX Developer Blog, 2022-11. https://devblogs.microsoft.com/directx/directstorage-1-1-now-available/
10. Microsoft. DirectStorage (samples, GDeflate). https://github.com/microsoft/DirectStorage (MIT; libdeflate fork MIT)
11. Khronos. VK_EXT_memory_decompression. https://docs.vulkan.org/refpages/latest/refpages/source/VK_EXT_memory_decompression.html
12. Microsoft. ioringapi.h. https://learn.microsoft.com/en-us/windows/win32/api/ioringapi/
13. NVIDIA. nvCOMP. https://github.com/NVIDIA/nvcomp (archived 2026-07; licence unconfirmed)
14. Biggers, E. libdeflate. https://github.com/ebiggers/libdeflate (MIT)
15. Epic Games. World Partition in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine
16. Epic Games. Hierarchical Level of Detail. https://dev.epicgames.com/documentation/en-us/unreal-engine/hierarchical-level-of-detail-in-unreal-engine
17. Guerrilla Games. Streaming the World of Horizon Zero Dawn (slides). https://www.guerrilla-games.com/read/Streaming-the-World-of-Horizon-Zero-Dawn
18. Ruskin, E. Marvel's Spider-Man: A Technical Postmortem. GDC 2019 (listed).
19. Aokana: A GPU-Driven Voxel Rendering Framework for Open World Games. arXiv 2505.02017, 2025.
20. Marcelis, D. Scaling Tools for Millions of Assets for Horizon Forbidden West. Guerrilla Games, 2023. https://www.guerrilla-games.com/read/scaling-tools-for-millions-of-assets-for-horizon-forbidden-west
21. Epic Games. Using the Derived Data Cache in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/using-derived-data-cache-in-unreal-engine
22. BLAKE3 team. BLAKE3. https://github.com/BLAKE3-team/BLAKE3 (CC0 / Apache-2.0)
