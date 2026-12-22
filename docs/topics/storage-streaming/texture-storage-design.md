# Texture Storage and Sub-Region Reads (Design)

**Status**: W03.7, written 2026-12-03, **accepted 2026-12-05** with the owner rulings in section 14 (the ruling table there wins over any default in this page). Work chunk [W03.7](work.md) (issue [#85](https://github.com/Heliogrim/Heliogrim-Engine/issues/85), system S03). Code read on `master` `54e630cc8` (worktree `large-world`, read-only) with `clice` and targeted reads.

**Why a page of its own, not an append to [storage design](storage-design.md)**: that page holds three sections the owner accepted (1 to 3) and uses CRLF line endings; this design was written before its acceptance, and mixing it in would have blurred which parts were settled. It also spans two domains (the package chunk table in storage, the tile layout in graphics), and W17.1 (virtual textures) will link to it as its storage contract. The page is LF. The nav entry sits in `mkdocs.yml` beside the storage design.

Markers: **Decided** = owner ruling (work page Decisions table, or a settled design named here). **Proposal** = this document's call, open to correction. **Owner call** = numbered in section 14 with a fair comparison and a default. **Builder's call** = minor settlement, section 15.

## 1. Intent

A texture is authored once and read many times, mostly in parts: a mip streams in, a virtual texture asks for one page, an editor viewport zooms into a corner. Today the stream chain reads those parts by computing byte offsets in an uncompressed, linear KTX file that lives outside the package. Per-chunk compression (Q03.3) and a new lossless default (Q03.10) break that arithmetic. This design replaces it with a **positional index**: a texture is stored as tiles, each tile compressed alone into one package chunk, and a sub-region read asks the index which chunks hold the wanted tiles, reads only those, and decodes them whole.

## 2. Goals, non-goals, anti-goals

**Goals**

- A lossless authoring format, chosen as owner call 1 (Q03.10), stored where owner call 17 places it (ruled (a): the asset's package).
- An index from (mip, layer, tile) to one chunk, so a sub-region read decodes only whole wanted chunks.
- One chunk table format that records the codec per chunk (Q03.3), reusable by other bulk data (geometry pages, audio), with texture knowledge kept out of it.
- Reads that fit the settled IO path: unbuffered (Q03.7), coalesced to about 256 KiB with no over-read (Q03.9), host memory only (storage design 2.2).
- A per-format interface, so the loader never assumes a layout.
- Every failure is a diagnostic and a value, never an assert reachable from file data (serialization design section 1).
- A method and corpus for the later codec re-check (section 11).

**Non-goals** (brief, out of scope)

- Implementation; the residency manager; virtual texturing itself (W17.1); the cook pipeline and BCn encoding beyond the seam (section 13.3); DirectStorage (Q03.8); package format v2 beyond a named need (section 9).
- 3D textures in the tiled format (owner call 10).

**Anti-goals**

- Byte offsets computed from texel arithmetic anywhere outside the format that owns the layout.
- A chunk that holds parts of two tiles, or a tile split over two chunks (the small-mip tail is the one packed exception, section 6.4).
- Reading bytes nobody asked for to make a request bigger (Q03.9).
- A second, texture-specific container format: wherever the texels live (owner call 17), they are stored as a chunked archive (section 7.1).

## 3. Constraints (rulings, quoted verbatim)

- **Q03.10** (2026-11-18): "Texture import default changes; lossless while authoring in the editor. The image loader and stream chain need a positional reconstruction per format for sub-region reads (W03.7)."
- **Q03.3** (2026-11-18): "**LZ4HC 9 per 64 KiB chunk**, not the zstd proposal: about one core at full drive speed (ratio 1.29) and fast reads. The chunk table records the codec per chunk, so a later switch is a re-cook. DirectStorage, if it comes, needs GDeflate anyway. The codec for cook and shipping builds is searched later (W03.7 corpus). [Storage exploration] 6.2."
- **Q03.7** (2026-11-18): "Package chunks are read unbuffered; buffered reads stay for metadata and editor files. Decided on the measurement (cold buffered reads 3.8 times slower)."
- **Q03.8** (2026-11-18): "No DirectStorage backend now; kept in view (GDeflate, `VK_EXT_memory_decompression`)."
- **Q03.9** (2026-11-18): "Adjacent wanted chunks coalesce into requests of about 256 KiB. Never read more than was requested to make a request bigger: a 64 KiB request stays 64 KiB. A byte budget in flight (1 to 2 MiB proposed for this drive) next to the 32-request backstop. Owner caveat: higher latency is not automatically bad. In a burst (engine start, level load, cooking), 32 × 256 KiB finishes in about the same time as a shallow window (8 MiB at 3,311 against 3,272 MiB/s, about 0.03 ms apart), and a deep queue absorbs refill stalls on our side. So the budget is not fixed at the knee before W03.6 measures burst makespan against the latency of a high-priority request that arrives during the burst."
- **Q03.1**: "key = (storage instance, resource type). Not a flat key. Cache per resolver stage so a hit always yields a valid result [...]" (storage design 1.2). The chunked texture archive is reached through the same resolver stages; this design adds no cache key.
- **Q03.2**: "IOCP first. The design and layout keep a DirectStorage backend in view, since it is part of the target architecture."
- **Q03.5** (2026-11-18): "Default cap lowered from 64 to **32** and made a setting (W03.6)."
- **Q03.6**: "A dropped batch future never cancels. `IoRequest` carries an optional `Arci<void> keepAlive` [...]". A tile read that the requester drops still completes into its own staging; the decode then discards it.
- **Q03.11** (2026-11-26): stage 2 is "planned work for every package written more than once, not trigger-based"; **Q03.12**: "the header slots and per-archive crcs land in this format bump, so no second migration follows" (storage design 3.7). **Q03.13** (failure rules of the commit) binds every write this design adds: a texture import commit is a package commit.
- Storage design sections 1 to 3 and serialization design sections 1 to 13 are settled. Serialization **Decided**: "no checksum per asset or record; the package already has one" (section 6), with the owner ruling beside it, **Q01.4**: "no per-asset checksum (package CRC suffices)" (serialization design, binding rulings); "A type that never changed incompatibly carries **no version metadata**" (section 1).
- Storage design 3.7 (accepted): "an archive's crc is checked when the archive is read (builder's call whether on every read or once per open stage)." **Amended 2026-12-05** (call 18 (b)): for a chunked archive that crc covers only the archive header, chunk table and crc array, checked at open.
- Storage design 2.5 (accepted): "Bulk binary data (micropolygon pages, 8K textures) never goes through this path [`WindowedBlob`]; W17 and W18 page it."
- Standing rules: no `void*` in logic code, no exceptions, no `*_detail` namespaces, camelCase constants with no `k` prefix, a mechanism lives in its owning domain, definitions in the `.cpp` of the declaring header, `DenseMap`/`DenseSet` as house containers, no new dependency without an owner call, performance numbers only from optimised builds.

## 4. Today on master (brief item 1)

All cites are on `master` `54e630cc8`, re-checked for this page. "Exists" means built; "decided" means ruled but not built.

### 4.1 Import

- Only KTX and KTX2 have an importer: `register_importer` registers `KtxImporter` for `.ktx` and `.ktx2` (`Engine.Graphics.IO/Io.cpp:115-116`). The editor hook for `GraphicRegisterImporterEvent` is empty (`Editor.Graphics.IO/Module/EditorGraphicsIo.cpp:90-92`). `ImageFileTypes.cpp` names EXR, HDR, JPEG, PNG too, but no importer for them was found at these two registration sites.
- `KtxImporter::canImport` accepts only `.ktx`/`.ktx2` (`Engine.Graphics/Importer/KtxImporter.cpp:96-98`); `descriptor()` returns `nullptr` (118-120).
- **The import copies no texels.** The `ImageAsset` keeps a `file` URL to the original source (`KtxImporter.cpp:168-175`, with the comment "TODO: Remap the source file url."). The `TextureAsset` takes extent, Vulkan format, level count and type from the KTX2 header (203-226): `faceCount <= 1` is 2D, `== 6` cube, `> 1` array (203-209). The header's `layerCount` is read (39-40) but not used, so a KTX2 array texture (`faceCount` 1, `layerCount` > 1) imports as 2D. An unknown identifier calls `::hg::panic()` (268-270). Block-compressed or supercompressed KTX/KTX2 sources are imported like any other (only header fields are read); at load the partial path returns empty buffers for both and the full path refuses supercompression (section 4.2). Owner call 20 settles what the new importer does with them.
- The editor auto-import stores only the two asset records into a `.imp` package next to the source (`Editor.Action/Action/Import/AutoImportAction.cpp:449-461`; `autoStoreImage` at 622 writes a structured record of type `eSerializedStructure`).
- So the **default import format today** is "keep the source KTX/KTX2 file, reference it by path". There is no texture container written by the engine, no KTX writer, and no conversion of PNG/JPEG/EXR to KTX.
- The editor has load-time transformers for BMP, EXR, HDR, JPEG, PNG, TGA (TIFF is `todo_panic`, `Tiff.cpp:57,65`) in `Editor.Graphics.Loader/Texture/Transformer/`. They decode a whole source file each load, assert a single layer and at most one mip (`Png.cpp:133-134`, `Tga.cpp:129-130`), assert that lazy (streamed) loading is off (`Png.cpp:74`, `Tga.cpp:69`), and produce `eR8G8B8A8Srgb` (`Png.cpp:131`, `Tga.cpp:127`) or, for EXR, a 32-bit float format by channel count.

### 4.2 Loader and stream chain

- `TextureLoader` chains cache, feedback, `TextureTransformer` and a source loader (`Engine.Graphics.Loader/Texture/TextureLoader.cpp:14-24`). `TextureTransformer::transpose` allocates a sparse texture with one layer (`TextureTransformer.cpp`, the `allocateSparseTexture` call, `.layers = 1`) and calls `convertKtx`; `partialTranspose` calls `convertKtxPartial`.
- Full load: `readData` (`Transformer/Ktx.cpp:2003-2046`) reads one whole KTX level at `level.byteOff` (2038-2041); it refuses supercompression (2017-2020), a destination smaller than the level (2024-2027), and any level whose compressed and uncompressed sizes differ (2029-2034).
- **Partial load, where offsets are computed** (`convertKtx20Partial`, `Ktx.cpp:1151`):
  - the request is snapped to the sparse page granularity: `pageExt = granularity()` (1239), `off = reqOffset / pageExt`, `ext = reqExtent / pageExt`, then re-expanded (1243-1260);
  - block-compressed formats return an empty buffer (1467-1473), and so does any KTX2 supercompression (1515-1521);
  - the byte offset is pure arithmetic on a linear, uncompressed layout: `rowSize = levelExtent.x * formatSize`, `planeSize`, `sliceSize`, `layerSize = faceSize * faceCount` (1544-1548), `globalOffset = ktxLevel.byteOff + layer * layerSize` (1550-1554);
  - then **one `blob_.read` per texel row** at `globalOffset + sliceOff + planeOff + seqRowOff` (1575-1588). A 128×128 RGBA8 tile is 128 reads of 512 B. The read result is discarded with `std::ignore` (1582), so a short read uploads garbage.
  - the face loop is commented out (1574, 1590); the remaining-extent computation uses `.y` for the z component (1177); a hard-coded skip assumes 8k textures (1196-1200). These are defects found mid-change: each has an issue draft (not filed) and its fix is an atomic commit gated on its issue (section 17).
  - every partial request re-reads the KTX header through a new `query` (1406-1413).
- The source blob is the plain source file (the `file` URL), which W03.6 left buffered ("plain file queries and every mutation stay buffered", work page W03.6 Result).

### 4.3 Sparse upload

- `SparseTexture::assureTiledPages` cuts each mip into pages of `_granularity` with edge pages clipped (`Engine.Graphics/Texture/SparseTexture.cpp:263-304`, re-checked 2026-12-03). The granularity comes from `imageGranularity` of the sparse format properties (`VkTextureFactory.cpp:551-553`).
- The mip tail is one opaque page per layer at `_mipTailOffset + _mipTailStride * layer` of size `_mipTailSize` (`SparseTexture.cpp:204-208`). Binding goes through `vkQueueBindSparse` (`SparseTexture.cpp:607`).
- The partial path builds one `BufferImageCopy` region for the whole request (`Ktx.cpp:1611-1638`) on the transfer queue.

### 4.4 Package chunks, chunk table, LZ4HC

- `PackageHeader` is `0x64` bytes, packed (`Engine.Resource.Package/Header/PackageHeader.hpp:45`), with one whole-package `PackageCompression compression` field (26). `PackageCompression` is `{ eNone, eZLib }` (`Attribute/PackageCompression.hpp:8-11`); new packages write `eNone` (`Engine.Storage.Package/Factory.cpp:41`) and the writer asserts it (`Store.cpp:51`). No code path compresses.
- An index entry is a 32-byte `Indexed` (`Linker/Indexed.hpp:9-15`): a `LinkedDataSpan` (8 + 8 bytes) followed by a `PackageArchiveHeader` (1 + 15 bytes), written at `Store.cpp:55-56`. `ArchiveType` is `{ eUndefined, eSerializedStructure = 0x2, eSerializedLayout = 0x3, eRaw = 0xFF }` (`Engine.Resource.Archive/ArchiveType.hpp:8-15`).
- Open reads the whole package for its CRC32 before use (`Load.cpp:236-243`) and rejects `version > 1` (`Load.cpp:89`).
- IO (W03.6, PR #238, **merged into `master` 2026-11-24**): `IoOpenMode::eUnbuffered` (`Engine.IO.Dispatcher/IoTypes.hpp:34-38`), `IoLimits { maxInFlight = 32, maxInFlightBytes = 2 MiB }` (63-66), `IoFileBlob::max_read_request = 256 KiB` (`Engine.Resource.Blob/File/IoFileBlob.hpp:22`), misaligned ranges bounce through one aligned buffer (`IoFileBlob.cpp:117-128`). `IoCompression` has only `eNone` (`IoTypes.hpp:15-17`).
- **LZ4HC: decided, not built.** `git log --all -S LZ4_compress_HC -- src` finds no commit on any branch; `vendor/` has no `lz4` (nor `zstd`, `libktx`). Of image and compression libraries it holds `gli`, `spng`, `stb`, `tinyexr` and `zlib`; `dr_libs` is there too (audio decoders). PR #238 touched only IO files. **No chunk table exists** in code or in any accepted design; W03.6 moved coalescing of small reads "to the package chunk work (W03.7, S41)" because "Merging adjacent small reads needs a chunk table, which does not exist yet" (work page W03.6 Deviation). The only LZ4 code that exists is the W03.5 spike tool (untracked, LZ4 1.10.0).

## 5. Authoring format (brief item 2)

The question is what the package stores while the asset is authored. Source files (PNG, EXR, KTX, ...) are read once at import by a source reader; they are not the storage format.

### 5.1 Candidates

Facts traced to: KTX 2.0 specification ([registry.khronos.org/KTX/specs/2.0/ktxspec.v2.html](https://registry.khronos.org/KTX/specs/2.0/ktxspec.v2.html), sections 3.2, 3.5, 3.6, 3.8, 3.9.7, 3.10.1, 3.13); QOI specification 1.0 ([qoiformat.org/qoi-specification.pdf](https://qoiformat.org/qoi-specification.pdf)); WebP lossless bitstream specification ([developers.google.com/speed/webp/docs/webp_lossless_bitstream_specification](https://developers.google.com/speed/webp/docs/webp_lossless_bitstream_specification)); libjxl repository README ([github.com/libjxl/libjxl](https://github.com/libjxl/libjxl)). PNG integer bit depths (1 to 16), OpenEXR pixel types (half, float, uint32), multi-part files and tiles with mip and rip levels accessed in any order, and the LZ4 library licence (BSD 2-clause) were confirmed against the specifications and repositories by the builder check; the other facts marked *(not fetched)* were not fetched (four-fetch limit). Ratios and speeds marked "W03.5" are the owner's measurement (storage exploration 6.2, 64 KiB chunks, 5900X, clang-cl `/O2`).

| | A. Raw tiles under package LZ4HC 9 | B. PNG per tile | C. QOI per tile | D. WebP lossless | E. JPEG XL lossless | F. OpenEXR (tiled, lossless) |
|---|---|---|---|---|---|---|
| Bit depths | any Vulkan uncompressed format: 8, 16, 32 bit int; 16, 32 bit float | 1 to 16 bit int | 8 bit only ("channels 3 = RGB, 4 = RGBA") | 8 bit only ("each color component [...] is represented using an 8-bit byte") | high bit depth and float: README names EXR/PFM I/O but states no limits; **unverified** | half, float, uint32 |
| HDR / float | yes | no | no | no | likely; unverified | yes |
| Channels | 1 to 4 (3-channel expanded, owner call 10) | 1 to 4 | 3 or 4 | 4 (ARGB) | any, plus extra channels (unverified) | any named channels |
| sRGB flag | in the Vulkan format | `sRGB` chunk *(not fetched)* | informative byte: "0 = sRGB with linear alpha, 1 = all channels linear" | none | ICC/colour encoding (unverified) | linear only |
| Cube / array | layer index in the tile key | no (one image) | no | no | frames, not texture layers | multi-part |
| Mips | stored, one tile grid per mip | no | no | no | no texture mips | mip and rip levels in tiled files |
| Random access to a sub-region | per tile, by construction | per tile only if each tile is its own stream | same | max 16384×16384 per image ("14-bit integers"); per tile only as separate streams | not verified | native tiles in tiled files, accessed in any order |
| Decode speed | 4,036 MiB/s per thread (W03.5 LZ4HC 9) | inflate measured at 303 MiB/s (W03.5 zlib 9) and 448 MiB/s (W03.5 libdeflate 6), plus unfilter | not measured; no primary number | not measured | not measured | lossless ZIP, PIZ or ZSTD per tile; not measured |
| Ratio on this corpus | 1.29 (W03.5, raw RGBA8/16F/32F) | not measured; predictive filters should beat plain LZ (claim, to measure) | not measured | not measured | not measured | not measured |
| Licence | LZ4 `lib/` BSD 2-Clause; `programs`, `tests`, `examples` GPL-2.0-or-later (repository `LICENSE`, fetched; call 12) | libspng BSD 2-clause, zlib licence *(not fetched)* | reference code MIT *(not fetched)* | libwebp BSD 3-clause *(not fetched)* | BSD 3-clause plus patent grant (README) | tinyexr BSD 3-clause *(not fetched)* |
| New dependency | LZ4 is ruled by Q03.3 but **not vendored** (owner call 12) | no: `vendor/spng`, `vendor/zlib` exist | yes (single header) | yes | yes, large (its build pulls further third-party libraries; not verified which) | no: `vendor/tinyexr` exists |

Two lossy options are out by definition: **BasisLZ and UASTC are not lossless.** KTX2 describes BasisLZ as "a universal block-compressed texture format and Rate-distortion Optimization" (3.8); UASTC is a block format too. The supercompression layer (Zstd, ZLIB) is lossless, but the block encoding under it is not. They belong to cook, if anywhere.

### 5.2 Comparison

- **A is the only candidate that covers every texture class the corpus holds** (RGBA8 sRGB, R16F, RGBA16F, RGBA32F; storage exploration 6.2) with one path, has random access per tile by construction, and decodes at about one core at drive speed. It costs disk space: ratio 1.29, so a 16k RGBA8 texture with mips (1.33 GiB raw, section 6.2) is about 1.03 GiB in the package. The editor pays that, not the shipped game (cook re-encodes, section 13.3).
- **B, C and D** are 8-bit (B up to 16-bit) and integer only; float textures would need a second format (F), so the loader keeps two reconstruction paths. Their ratio is likely better than A on photographic RGBA8 (their predictors exploit 2D correlation that LZ4 cannot see), but nobody has measured it on this corpus. Per-tile streams lose some of that gain (each 64 KiB tile restarts the model). B costs 9 to 13 times A's decode CPU (libdeflate 448 and zlib 303 against 4,036 MiB/s, inflate alone).
- **E** has the best expected ratio and covers float (unverified), but it is a large new dependency, slow to decode compared with LZ4 (not measured here), and offers no tile structure that matches the GPU pages.
- **F** fits float and half textures well and is vendored (`vendor/tinyexr`; whether it writes tiles is unverified). The format has native tiles, mip and rip levels and lossless ZIP, PIZ and ZSTD compression, so a tiled lossless EXR is a near-candidate for the float classes. It is linear-only: the 8-bit sRGB colour classes need another format, which means two reconstruction paths.

**Default for owner call 1: A**, raw tiles in the texture's Vulkan format under per-chunk LZ4HC 9 (Q03.3), with the per-chunk codec field leaving room for a cook codec.

## 6. Positional index (brief item 3)

### 6.1 Tile shape against the 64 KiB chunk

**Proposal** (owner call 3): a tile is one Vulkan *standard sparse image block shape* for 2D single-sample images, which is exactly 64 KiB for every texel size. Shapes from the Vulkan specification, sparse resources chapter, "Table 1. Standard Sparse Image Block Shapes (Single Sample)" ([docs.vulkan.org/spec/latest/chapters/sparsemem.html](https://docs.vulkan.org/spec/latest/chapters/sparsemem.html), fetched 2026-12-03): 2D shapes 8-bit 256 × 256, 16-bit 256 × 128, 32-bit 128 × 128, 64-bit 128 × 64, 128-bit 64 × 64, "All of these standard shapes are 64 KB in size"; for block-compressed formats "the texel size is the size of the compressed texel block (e.g. 128-bit for `BC5`)" and the dimensions "apply in terms of compressed texel blocks". The BCn rows below multiply by the 4 × 4 block (the block edge is not stated on that page).

| Texel size | Example formats | Tile (texels) | Bytes per tile |
|---|---|---|---|
| 1 B | R8 | 256 × 256 | 65,536 |
| 2 B | R16F, RG8 | 256 × 128 | 65,536 |
| 4 B | RGBA8 (sRGB), R32F, RG16F | 128 × 128 | 65,536 |
| 8 B | RGBA16F, RG32F | 128 × 64 | 65,536 |
| 16 B | RGBA32F | 64 × 64 | 65,536 |
| 8 B per 4×4 block | BC1, BC4 (cook) | 512 × 256 (128 × 64 blocks) | 65,536 |
| 16 B per 4×4 block | BC5, BC6H, BC7 (cook) | 256 × 256 (64 × 64 blocks) | 65,536 |

- 3-byte (RGB8) and 12-byte (RGB32F) texels fit no power-of-two tile in 64 KiB and are rarely sparse-capable; owner call 10 expands them to 4 channels at import (the BMP transformer asserts 3 or 4 channels at `Bmp.cpp:116` and stages through an `eR8G8B8A8Srgb` buffer, `Bmp.cpp:292-296`).
- When the device reports `residencyStandard2DBlockShape`, the stored tile equals the sparse page 1:1, so one decoded chunk becomes one bind and one copy region. When it does not, the loader maps tile rects to pages (both are rects; section 7.3).
- Every shape is a multiple of 4 texels on each side, so a BCn block never straddles a tile (section 13.3).

### 6.2 Arithmetic: 16k × 16k RGBA8 with a full mip chain

- Levels 0 to 14 (16384 down to 1): 15 levels. Raw size: 16384² × 4 B × 4/3 ≈ 1,431,655,765 B ≈ **1.33 GiB**.
- Tiles of 128 × 128 per level: 16,384 (mip 0), 4,096, 1,024, 256, 64, 16, 4, 1 (mip 7, 128 × 128) = **21,845 tiles**.
- Mips 8 to 14 (64² down to 1²) are smaller than one tile: 16,384 + 4,096 + 1,024 + 256 + 64 + 16 + 4 = **21,844 B**, packed into one tail chunk (6.4).
- **21,846 chunks** in total.
- The index is implicit in position: the tile count per (mip, layer) follows from extent and tile shape, so the archive stores a small base table `firstChunk[mip][layer]` (15 × 1 × 4 B = 60 B), one **chunk table entry** per chunk and, after the table, a **crc32 array** parallel to it (one u32 per chunk). Entry size options (owner call 7; the second row is ruled):

| Entry | Contents | Size for 21,846 chunks | Share of 1.33 GiB |
|---|---|---|---|
| 16 B | u64 offset, u32 stored size, u16 codec, u16 flags | 349,536 B ≈ 341 KiB | 0.024 % |
| 8 B + 4 B (**ruled**) | u64 packed entry: 40-bit offset relative to the archive payload, 17-bit stored size, 4-bit codec, 3-bit flags; plus a separate u32 crc32 array that only the verify pass reads (call 6 (i)) | 174,768 B table + 87,384 B crc array = 262,152 B ≈ 256 KiB | 0.018 % |
| 4 B | 17-bit size, 4-bit codec, flags; offsets by prefix sum at open | 87,384 B ≈ 85 KiB | 0.006 % |

  Arithmetic for the ruled form: 21,846 × 8 B = 174,768 B of entries, 21,846 × 4 B = 87,384 B of crc array, 262,152 B together: the same 12 B per chunk on disk as the former packed entry with an inline crc. The runtime keeps only the 8 B entries in memory (174,768 B while the texture is open; a 6-face 16k cube six times that, 1,048,608 B ≈ 1.0 MiB). Open reads the archive header and the entries (174,768 B plus the header: one request under the coalescing rule); from W03.10 on it also reads the crc array, because the per-archive crc covers header, table and crc array (call 18 (b)), which makes 262,152 B plus the header, just over 256 KiB: two requests. The crc array is not kept after that check; only the verify pass reads it again. The 4 B form saves memory but must be read whole and summed before the first tile can be located; it also hides a corrupt size until the prefix sum runs.
- After cook (BC7, 256 × 256 tiles): 4,096 + 1,024 + 256 + 64 + 16 + 4 + 1 = 5,461 tiles plus one tail (mips 7 to 14 of BC7: 21,872 B, about 21.4 KiB), so 5,462 entries: 43,696 B of 8 B entries plus 21,848 B of crc array = 65,544 B ≈ 64 KiB.

### 6.3 Tile versus compressed chunk size

- One tile is one chunk; uncompressed it is exactly 64 KiB.
- **Compresses to less**: the chunk stores the compressed bytes; chunks are variable-sized and packed back to back in tile order (alignment: owner call 4).
- **Compresses to more** (LZ4's worst case is slightly above the input): the chunk is stored raw with codec `none`, still exactly 64 KiB, so a stored chunk is never over 65,536 B (the bound the open check of section 10 uses). The chunk reader gets the expected decoded size of each ordinal from the layout (`TilePlacement::decodedSize`), because a tail chunk is shorter than a tile. Q03.3's "chunk table records the codec per chunk" makes this free. W03.5 notes LZ4HC rarely needs it ("LZ4HC does not have this problem", storage exploration 6.2).
- Edge tiles of a mip whose extent is not a multiple of the tile are stored at full tile size with the outside zero-filled (**Proposal**: keeps every chunk exactly one tile and every copy region uniform; zeros cost almost nothing under LZ4). The loader copies only the valid rect.

### 6.4 Small mips packed together

- The **tail** is every mip level whose extent is below the tile shape in **both** dimensions (a 16384 × 64 R8 strip keeps its 64-row levels as ordinary edge tiles; an "either dimension" rule would pack a megabyte of strip into the tail). Per layer, its levels are packed into one chunk, rows tightly packed (1-byte row alignment, as KTX2 does, 3.13).
- For power-of-two extents and the standard shapes the tail fits one chunk: the levels below a one-tile level sum to at most a third of a tile (64 KiB × (1/4 + 1/16 + ...) < 21.4 KiB for square tiles). That bound does not hold for other extents (a 255 × 255 R8 level followed by its mips is 86,368 B, about 84 KiB), so the writer computes the tail size and, when it exceeds one chunk, spreads it over **consecutive chunks** (the base table records the count per layer). The one-chunk case stays the common one.
- **A level never straddles two chunks** (owner call 19, default (a)): with tight packing over consecutive chunks a level, or one of its rows, could cross a chunk boundary, and a `TilePlacement` (one chunk, an offset, a row length) cannot express that. Under the default the writer closes a tail chunk at a level boundary and starts the next level in the next chunk; every tail level fits one chunk, since a level below the tile in both dimensions holds fewer bytes than a tile. The alternative (b) decodes the whole tail run into one contiguous buffer and gives placements an offset into that buffer.
- **Level start alignment** (owner call 19): each tail level starts at a multiple of 4 bytes and of the texel size inside its chunk, so a level decoded in place in the staging buffer is a legal `bufferOffset`. Vulkan requires `bufferOffset` to be a multiple of the texel block size, and on a queue family without graphics or compute support (a transfer-only queue) a multiple of 4 (`vkCmdCopyBufferToImage` valid usage; recalled, the fetch of the reference page failed: **unverified, check in the W03.7 execute task**). Without the padding an R8 or R16 tail level can sit at an odd offset, and the loader would need one more copy per level. The padding costs at most a few bytes per level.
- A cube or array has one tail chunk per layer (layer = array layer × 6 + face, the Vulkan layer index). The device mip tail (`imageMipTailFirstLod`) can start at a coarser level than the stored tail; the loader then fills the device tail from stored tiles plus the stored tail (both are positional).
- **Order** (owner call 5): the archive stores layers' tails first, then mips from coarse to fine, as KTX2 orders levels "from the level with the smallest size images [...] to that with the largest" (3.13). The pinned low-mip fallback that W17.1 will want is then one short read at the start of the payload.

### 6.5 Sub-region read to chunk requests

```hg-diagram
flowchart LR
    R["Region<br/>(mip, layer, texel rect)"] --> P["Format plan<br/>(graphics)"]
    P -->|chunk ordinals + placements| C["Chunk reader<br/>(storage)"]
    C -->|coalesce runs to ~256 KiB,<br/>sector-round, no gap reads| IO["IoQueue<br/>unbuffered reads"]
    IO --> C
    C -->|whole chunks| D["Decode on fiber<br/>(Background lane)"]
    D -->|tile bytes into mapped staging| U["Copy regions<br/>+ sparse bind"]
```

1. The format turns the texel rect into tiles (clamped to the mip extent), each into a chunk ordinal via `firstChunk[mip][layer] + tileIndex`.
2. The storage chunk reader sorts the ordinals, merges ordinals whose chunks are adjacent in the file into runs, and splits runs at about 256 KiB (Q03.9). Two chunks that are not adjacent are never joined by reading the gap ("never read more than was requested").
3. Each run becomes one `IoRequest` on the package's unbuffered file (Q03.7), issued through the base stage blob (item 5). An unaligned run start or end is rounded outward to the sector (`IoFile::alignment`) by the chunk reader into its own aligned buffer, and the decoder reads chunks out of that buffer; no `IoFileBlob` bounce copy is involved. This design reads the rulings so that the rounding is required by Q03.7 and is not done "to make a request bigger" (Q03.9); that is this design's reading of Q03.9 and Q03.7, not a ruling (storage design 3.7 does not rule on it), and owner call 4 confirmed it on 2026-12-05 (section 14, readings of the rulings). The existing outward rounding in `IoFileBlob::read` (`IoFileBlob.cpp:117-128`, on `master` since W03.6) is the precedent.
4. Example, 16k RGBA8, a 4 × 4 tile region at mip 0: 16 tiles, 1 MiB raw, about 794 KiB at ratio 1.29 (about 50 KiB per chunk). Row-major order: 4 runs of 4 adjacent chunks (about 198 KiB each), so 4 requests. Morton order: 1 run if the region is aligned to a 4 × 4 Morton block (split into 4 requests of about 200 KiB by the 256 KiB rule), up to 10 runs if it is not (checked by enumerating every offset in a 64 × 64 tile window: the maximum is 10, at offset (1, 1)). A single-tile request (the common virtual texture case) is one ~50 KiB request either way, and stays that size (Q03.9).
5. Bulk reads do not go through `WindowedBlob` (storage design 2.5). **Ruled (call 21 (d))**: the chunk reader reads through the package chain's **base stage blob**. That stage is shared across resolver stacks: `StackCache` keys it by `StageKey { storage, resource }` (`Engine.Storage.Action/Store/StackCache.hpp`, `ResolvedStage.hpp:12-34`). Since W03.6 the package chain opens it unbuffered (`resolveStaticLfsVoid2LfsBlobPackQuery`, `Engine.Storage.Boot/Action/LfsBlob.cpp:86-91`, `IoOpenMode::eUnbuffered`) as an `IoFileBlob` that owns its file and one `eNormal` queue (`openBlob`, `LfsBlob.cpp:105-135`). A narrow **optional** interface, implemented only by `IoFileBlob` and not added to `Blob`, takes the caller's `IoQueue` (so the request priority stays with the reader, 13.1) and a caller-owned, sector-aligned buffer (`DirectReadBlob`, section 7.2); the blob's file stays private (`IoFileBlob.hpp:35`). The memory blobs (`HeapBlob`, `ByteSpanBlob`) and `LfsSyncBlob` (what `openBlob` returns when no io system runs) do not implement it; the reader then falls back to plain `Blob::read` per run. Open check, the first step of the execute task: `IoSystem` accepts a request for a file on a queue other than the one the blob created (an `IoRequest` carries its own `Arci<IoFile>`, `Engine.IO.Dispatcher/IoTypes.hpp:51-60`, which suggests it does; **unverified** until tested). Real-time streaming later goes through the storage pipeline builder (W03.15, not designed).
6. **Blob and table come from one stage.** The chunk table and the base stage blob a reader uses are taken from the same resolved stage and are dropped together when a commit invalidates it (`StackCache::invalidateFrom`); a reader never pairs a cached table with a blob reopened later by path (a re-import would make the offsets wrong). The commit replaces the package with `MoveFileExW(..., MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)` (`Engine.IO.Dispatcher/FileOps.cpp:85`) while readers open with `FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE` (`IoSystem.cpp:94`). Whether Windows then fails the replace or lets it succeed while the old handle keeps reading the old file is **unverified**; either is safe under this rule (a failed replace is a rejected commit under Q03.13, the old file stays readable until the handle drops), and the execute task tests re-import during a read.

### 6.6 Who decodes, where

- The IO thread only moves bytes and never runs a callback (storage design 2.2). Decoding runs on the fiber that awaited the batch.
- **Proposal**: decode tasks run on the Background lane (storage exploration 6.2 proposal "Decode on the Background lane"; the plan's `VirtualTexture` row "transcode task on the Background lane"). The lane is a lane-policy concern; this design names it and decides nothing beyond it.
- LZ4 decodes straight into the tile's slot in the mapped staging buffer (one copy fewer than today's row gather). At 4,036 MiB/s per thread, one 64 KiB tile takes about 16 µs; the 1 MiB example above about 0.25 ms of one core. No crc runs on this path (call 6 (i)): the per-chunk crc32 is checked only by the verify pass, and a corrupt chunk that no verify pass caught fails the bounds-safe decode (`LZ4_decompress_safe`) or its size check and is reported (section 10). The crc CPU (estimates in call 6) is paid by the verify pass, off the streaming path.
- Upload: one `BufferImageCopy` per tile (or per tail level) in one `copyBufferToImage`, then the sparse bind; the transfer queue path stays as today (`Ktx.cpp:1649-1651`).

## 7. Per-format reconstruction (brief item 4)

### 7.1 Two layers, two owners

The brief asks where "the interface a format implements" lives. It splits along owning domains:

- **Chunked archive (storage domain)**: a package archive made of a header, a chunk table and chunk payloads; reading a set of chunk ordinals, coalescing, decoding the codec, and a verify pass over the per-chunk crcs. It knows nothing about texels. Geometry pages (W18) and audio can use it. **Proposal**: the on-disk structs in `Engine.Resource.Package` (next to `Indexed`, `PackageHeader`), the reader in `Engine.Storage.Package` (next to `Load.cpp`), the codec next to `IoCompression` users. Codec dispatch is a switch over a closed `ChunkCodec` enum (`eNone`, `eLz4Hc`), not an interface.
- **Texture layout (graphics domain)**: maps (mip, layer, texel rect) to chunk ordinals and to placements in the staging buffer. It knows texel formats and tile shapes. **Proposal**: `Engine.Graphics.Loader/Texture/Layout/` beside `Transformer/Ktx.cpp`, which it replaces in the chain. The importer writes it through the same layout code, so the writer and reader share one definition of the tile grid.

Owner call 8 settles the bundles. The alternatives: everything in `Engine.Graphics.Loader` (the storage reader would then be texture-shaped and W18 would copy it), or everything in `Engine.Storage.Package` (storage would learn texel formats, against the owning-domain rule).

### 7.2 Interface sketch

```cpp
// Engine.Graphics.Loader, namespace hg::engine::graphics::loader
enum class TextureLayoutKind : u8 { eTiled };

struct TexelRegion {
	u32 mip;
	u32 layer;
	math::uivec3 offset;
	math::uivec3 extent;
};

struct TilePlacement {
	u32 chunk;              // ordinal in the archive's chunk table; a rect never spans two chunks (owner call 19 (a))
	u32 decodedSize;        // expected decoded bytes of this chunk (tail chunks are shorter than a tile)
	u32 mip;
	u32 layer;
	math::uivec3 texelOffset; // valid rect inside the mip
	math::uivec3 texelExtent;
	u32 srcOffset;            // byte offset of the rect inside the decoded chunk
	u32 srcRowLength;         // texels per row inside the decoded chunk
};

// One implementation per layout kind; no layout assumption leaks out of it.
class TextureLayout {
public:
	virtual ~TextureLayout() = default;
	[[nodiscard]] virtual TextureLayoutKind kind() const noexcept = 0;
	[[nodiscard]] virtual Result<void, TextureReadError> plan(
		ref<const TexelRegion> region_,
		ref<Vector<TilePlacement>> out_
	) const = 0;
};
```

- `plan` is pure: no IO, so it is tested without files or a GPU.
- **`TiledLayout`** reads its parameters (Vulkan format, extent, mip count, layer count, tile shape, tail first level, `firstChunk` table) from the chunked archive header; the chunk ordinals go to the storage chunk reader.
- A chunk's crc covers its stored bytes and is checked only by the verify pass (call 6 (i)).
- Selection: the source loader resolves the `ImageAsset` source URL. A package archive whose type is the chunked type and whose header kind is "texture tiled" gives `TiledLayout`; anything else is `texture-format-unknown` (section 10). The layout object is built once per open texture and cached with the resolved stage, not per request (today's per-request header read, `Ktx.cpp:1406-1413`, goes away).
- The interface is virtual because the set is open towards cook formats (BCn tiled is a third kind with the same `TiledLayout` code and other tile shapes, so it may not even need a class). Builder's call whether a closed `variant` serves better.

Storage side (calls 21 (d) and 6 (i)):

```cpp
// Engine.Resource.Blob, namespace hg::engine::resource
struct DirectRead {
	u64 offset;                // sector-aligned file offset
	std::span<_::byte> buffer; // caller-owned, sector-aligned, size a multiple of the sector
};

// Optional: IoFileBlob implements it, Blob does not. How the reader finds it on a Blob is a builder's call.
class DirectReadBlob {
public:
	virtual ~DirectReadBlob() = default;
	[[nodiscard]] virtual u32 alignment() const noexcept = 0;
	// One IoRequest per read on the caller's queue; keepAlive_ holds the buffers until the last completion (Q03.6).
	[[nodiscard]] virtual Future<Vector<io::IoCompletion>> readDirect(
		ref<io::IoQueue> queue_,
		mref<Vector<DirectRead>> reads_,
		mref<Arci<io::IoKeepAlive>> keepAlive_
	) const = 0;
};

// Engine.Storage.Package, namespace hg::engine::storage::package
struct ChunkVerifyFailure {
	u32 chunk;
	u32 storedCrc;
	u32 actualCrc;
};

// Verify pass: reads every chunk's stored bytes and checks them against the crc array; reports each bad chunk.
// Runs after VCS sync or LFS pull, before cook, and on demand; never on the read path.
[[nodiscard]] Result<Vector<ChunkVerifyFailure>, ChunkError> verifyChunkedArchive(
	ref<const resource::Blob> blob_,
	const u64 archiveOffset_,
	ref<const ChunkTable> table_,
	std::span<const u32> crcs_
);
```

- An empty failure list means every chunk matched; an error means the archive could not be read. Each failure becomes `STO chunk-checksum` (section 10). The verify pass reads with plain `Blob::read` in runs; it is not latency bound.

### 7.3 How the existing formats migrate in code

- `convertKtx20Partial` and `convertKtx20` stop computing offsets; they call `layout.plan`, hand the placements to the chunk reader, and build copy regions from placements.
- The editor transformers (PNG, JPEG, ...) become **source readers for the importer**: they decode a source file to texels once, at import. They stop being load-time transformers for assets imported after this change.
- `SparseTexture` is unchanged. When the device page shape equals the tile, one placement is one page; when not, the loader intersects placement rects with page rects (both are axis-aligned rects).
- `TextureTransformer::transpose` allocates the sparse texture with `.layers = 1` today (section 4.2). The tiled path sizes layers from the layout so cubes and arrays (layer = array layer × 6 + face) work; the plan covers this.

## 8. Versioning and migration (brief item 5)

- **Asset records do not change shape.** The `ImageAsset` already carries `Vector<fs::Url>` sources (`KtxImporter.cpp:174`). A new import points that source at the texture's archive in its package (owner call 17, ruled (a) for imported textures) instead of the source file. Placement for re-importable assets whose content streams from an external container (glTF, FBX) is checked in W49.1. The layout kind and the layer count live in the archive header, not in the asset record: `TextureAsset` holds extent, format, mip count and type, and no layer count (`Engine.Assets.Type/Texture/TextureAsset.hpp:42-81`). Under serialization design 4.1 nothing needs a revision.
- **The package format does not change** for the default (owner call 2, option A): a new `ArchiveType` value (for example `eChunked = 0x4`) and its own header carry everything. **Ruled (call 15 (c))**: Q01.4 extends to archive types. A build that does not know an archive type still opens the package; the asset holding that archive is unavailable with a diagnostic (for a texture, `texture-format-unknown` at the layout step), and any commit to that package is refused (`save-refused`). No byte preservation: an unknown archive is never copied unread. Today the commit copies every archive's type as is (`Engine.Storage.Package/Processor.cpp:234`), so the refusal is new code in this work; builds before it still copy unknown archives. Whether storage rejects unknown `ArchiveType` values anywhere on the read path stays an open check for the execute task (section 17).
- The chunked archive header carries its own `u16` version, so its later changes need no package bump. This does not cross the serialization rule "A type that never changed incompatibly carries **no version metadata**": that rule is about serialisable types ("no static version members, no metadata table that every serialisable type must fill"), while this header is a binary file-format header, like the `PackageHeader` version that open already checks (`Load.cpp:89`).
- **Old assets** (KTX/KTX2 referenced by `file` URL): owner call 11. Options:
  - (a) **ruled, superseded below**;
  - (b) convert on first editor open and save into the package (silent package writes, and every open of an old project writes gigabytes);
  - (c) refuse legacy assets and require a re-import (smallest code, breaks every existing project until re-imported).
- **Superseded 2026-12-06 (owner)**: call 11 (a) no longer applies. The existing assets are closed source, unreleased and unused, so there is no legacy read path (`KtxLinearLayout`), no batch re-import and no old-form handling; old assets are imported fresh through the new path.
- Q03.13's commit rules apply to an import: it is an ordinary package commit through the stage 1 replace.

## 9. Package format v2: the named need

The texture design needs nothing from v2 beyond what Q03.12 already puts there, **with one interaction**, now ruled. v2's per-archive crc32 is checked "when the archive is read" (storage design 3.7), and a sub-region read of a 1 GiB texture archive cannot check a whole-archive crc. **Ruled 2026-12-05** (calls 6 (i) and 18 (b)): for a chunked archive the per-archive crc covers the archive header, chunk table and crc array and is checked at open; the payload is covered by the per-chunk crcs, which only the verify pass checks, never a read. Storage design 3.7 carries the amendment; W03.10 builds it. Until W03.10, v1's whole-package crc at open (`Load.cpp:236-243`) covers the same bytes. Q53.3 has the same shape: the signature block holds "a manifest of per-archive SHA-256 hashes" (storage design 3.7), which a sub-region read cannot verify either; recorded for W53.4, no change now (C3, section 16).

## 10. Failure paths and diagnostics (brief item 6)

Codes follow the diagnostics design: storage codes in table `STO` (`Engine.Storage.Package`); the texture codes go where owner call 22 puts them (default: a new `TEX` table in `Engine.Graphics.Loader`; no graphics table exists today). How often a chunk failure is reported is owner call 23 (default: per request, no state shared between fibers). All are values (`Result`), never asserts; none is reachable as a crash from file data.

| Case | Detected by | Code | Effect |
|---|---|---|---|
| Archive header or chunk table malformed (sizes, counts, overflowing offsets, entry outside the payload, stored size over 65,536) | chunk reader at open, before any allocation sized by it | `STO chunk-table-malformed` (error, `ByteOffset`) | texture does not open; asset marked |
| Archive crc mismatch over header, chunk table and crc array (call 18 (b); from W03.10, until then v1's whole-package crc, `STO package-checksum`) | open | `STO chunk-table-checksum` (added with W03.10) | as above |
| Short or failed read | chunk reader (the `IoCompletion` status; today's `std::ignore` goes away) | `STO chunk-read-failed` (with `osError`) | the tiles of that run stay unresident; the request completes with a partial result |
| Chunk crc mismatch (crc covers the stored bytes; call 6 (i)) | verify pass only, never the read path | `STO chunk-checksum` (warning per bad chunk; the pass reports every bad chunk) | reported to the pass's caller (VCS sync, cook, on-demand command); reads are unaffected |
| Unknown codec value | chunk reader | `STO chunk-codec-unknown` | tile stays unresident; reported per request (owner call 23) |
| Decode fails (bounds-safe `LZ4_decompress_safe`; a corrupt chunk no verify pass caught ends here) or decoded size differs from the size the layout gave for that ordinal | decode task | `STO chunk-decode-failed` (warning per chunk, error once per request with failures; owner call 23) | tile stays unresident |
| Layout header disagrees with the `TextureAsset` (format, extent, mip count) or with its own chunk table (tile count against chunk count); the layer count has no asset field to compare with (section 8) | layout construction | `texture-index-mismatch` (error) | texture does not open; every placement would be suspect |
| Region outside the mip extent | `plan` | `texture-region-out-of-range` (warning) | request clipped; empty if nothing remains |
| Archive type unknown to this build (call 15 (c)) | layout selection; commit | `texture-format-unknown` for the asset; `save-refused` for the commit | package opens; the asset is unavailable; any commit to the package is refused |
| Source neither a known archive kind nor a KTX identifier | layout selection | `texture-format-unknown` (error) | texture does not open (today: `panic`, `KtxImporter.cpp:268-270`) |

An unresident tile means the sampler keeps the coarser data already resident (the tail and coarse mips load first, section 6.4). Retrying a failed chunk is the residency manager's call (out of scope).

## 11. Codec re-check on the new corpus (brief item 7)

A later measurement task, gated on design acceptance and on the tiled writer (plan task T6). **No benchmark runs in this package.**

- **Scope**: the editor codec is fixed (Q03.3: "**LZ4HC 9 per 64 KiB chunk**"); this re-check searches only the codec for cook and shipping builds ("The codec for cook and shipping builds is searched later (W03.7 corpus)"). Corpus R is the reference (LZ4HC 9 ratio and decode per class) and the raw-data starting point; it does not reopen the editor codec.
- **Corpus R (raw tiles)**: every texture in `assets/**` (owner-run, since agents may not read it) converted by the new importer into the tiled layout, mips included, cut into the exact chunks the package would hold (tiles plus tails). Reported per class: RGBA8 sRGB colour, RGBA8 linear (normals, masks), R16F, RGBA16F, RGBA32F.
- **Corpus B (cooked)**: the same textures BCn-encoded by the cook chunk (BC7, BC5, BC4, BC6H, BC1 by class), tiled at the BCn shapes of section 6.1. It needs the cook encoder, so it runs after that chunk.
- **Codecs**: the W03.5 set for comparability (none, LZ4, LZ4HC 9 and 12, zstd 1/3/9/19, libdeflate 6/12, GDeflate 6/12 on the CPU), measured on corpus B for the cook and shipping choice and on corpus R as the reference.
- **Metrics**: ratio per class and total; compress MiB/s per thread (import and cook cost); decode MiB/s on 1 and 12 threads; cores to decode at the drive ceiling (storage exploration 6.2 definition); share of chunks stored raw; for corpus R also the sub-region path end to end: cold unbuffered read plus decode for a single tile and a 4 × 4 region, p50 and p99, and bytes read against bytes wanted (sector rounding).
- **Method**: the W03.5 `codecbench` with a tile-cutting front end that reads the chunked archives, so it measures exactly the stored chunks; round trip verified per chunk; release build (clang-cl `/O2`, or RelWithDebInfo), never Debug; same machine and drive as W03.5 (5900X, Samsung 970); best of N with N recorded; library versions recorded.
- **Output**: a section in the storage exploration and an owner question. A codec change is a re-cook (Q03.3), not a format change.

## 12. Tests and order of work (brief item 8)

The design was accepted 2026-12-05 and every owner call is ruled (section 14); the calls each task relies on are listed with it. Call 18 blocks no task here; W03.10 carries it. Each task builds and passes its named target alone. Pure logic is tested without files or a GPU first.

| # | Task | Relies on owner calls | Test target and what it shows |
|---|---|---|---|
| T1 | Vendor LZ4 and wire it into the storage bundles | 12 | `Heliogrim-Engine.Storage.Package.Test`: LZ4HC 9 round trip of a 64 KiB chunk, incompressible input stored raw |
| T2 | Chunked archive structs (header, chunk table entry, `firstChunk` table) and their bounded reader with `STO` codes | 2, 6, 7, 13, 15, 17 | `Heliogrim-Engine.Storage.Package.Test`: write and read back; one malformed-input test per check in section 10 (no ASan build of this tree exists; the checks run before any allocation sized by file data) |
| T3 | Chunk reader: ordinals to coalesced runs, sector rounding, reads through the base stage blob, bounds-safe decode into caller slots; verify pass over the crc array | 4, 6, 17, 21 | `Heliogrim-Engine.Storage.Package.Test` (planner as pure function: adjacency, 256 KiB split, no gap reads) and `Heliogrim-Engine.Storage.Test` (cross-queue request first, unbuffered reads through `IoSystem`, short read, cancelled batch; the verify pass reports each bad chunk) |
| T4 | `TiledLayout::plan` and the tile grid (tile shapes, edge tiles, tail, order) | 3, 5, 10, 19, 20, 22 | new `Heliogrim-Engine.Graphics.Loader.Test` (needs a CMake reconfigure): 16k RGBA8 gives 21,846 chunks; region-to-ordinal cases at edges, tail, cube layers; out-of-range clipping |
| T6 | Importer: source readers, mip generation, format normalisation, tiled writer into the package through a normal commit | 1, 9, 10, 16, 17, 19, 20 | `Heliogrim-Engine.Graphics.Loader.Test`: import a generated in-memory image, read every tile back bit-exact (lossless) |
| T7 | Loader chain switches to layouts and the chunk reader; per-tile copy regions | 8, 11, 17, 19, 21 | `Heliogrim-Engine.Graphics.Gpu.Test`: import a generated texture, stream a sub-region, read the image back, compare with the source |
| T8 | Failure diagnostics end to end (undecodable chunk, index mismatch, unknown format); re-import of a package during a read (6.5 item 6) | 6, 21, 22, 23 | `Heliogrim-Engine.Graphics.Gpu.Test` and `Heliogrim-Engine.Storage.Package.Test`: each case yields its code and leaves coarser data resident; a read racing a re-import never mixes the old table with the new file |
| T9 | Codec re-check, corpus R (owner runs it on `assets/**`) | 14 | measurement in an optimised build; result in the storage exploration |

Order: T1, then T2 and T4 in parallel, T3 after T2, T5 after T4, T6 after T3 and T4, T7 after T5 and T6, T8 after T7, T9 after T6. Each task ends with `/review-branch`.

## 13. Seams

### 13.1 Virtual textures (W17.1, not designed)

What W17.1 will need from the index, stated, not decided:

- O(1) tile lookup (`firstChunk[mip][layer] + tileIndex`), with the tile as the page payload unit.
- A pinned low-mip fallback that is cheap to load: tails and coarse mips first in the payload (6.4).
- **Borders**: software virtual texturing needs a texel border around each page for filtering (4 texels for bilinear and anisotropic 4 in the id Tech 5 report, plan research storage-streaming). Tiles here have no border. W17.1 either reads neighbour tiles (up to 9 per page, through the same chunk reader) or asks cook for a bordered layout (for example 120 + 2 × 4); that is a fourth layout kind, not a change here.
- Priority per request: the chunk reader takes the queue priority it is given (storage design 2.2, priority on the queue).
- Q17.1 (software indirection first or `sparseResidency`) is unaffected: placements are rects either way.

### 13.2 World partition (A-010) and large world (A-007)

- Textures are global assets, not cell content; a cell header lists asset references (world-partition design 7.2), so cells only change which textures get requested.
- Terrain material-weight pages in a virtual texture "serialised in the cell package" (terrain work page) would be a chunked archive inside a cell package; the chunked archive is per archive, so this works without a package-level table.
- Large world: no seam; textures carry no world coordinates.

### 13.3 Cook and BCn

- Cook **reads** the lossless tiled archive (all tiles and tails, or whole mips assembled from tiles) and **writes** a new chunked archive of kind "texture tiled" with a BCn Vulkan format and the BCn tile shape (BC7: 256 × 256 texels = 64 KiB). Mips are taken from the lossless levels, not re-derived from BCn.
- Block size meets tile size cleanly: every standard tile edge is a multiple of 4, so blocks never straddle tiles, and one BC7 tile covers 2 × 2 raw RGBA8 tiles (256² against 128²). The index is per stored format, so a cooked archive simply has its own grid.
- The codec per chunk for cooked archives comes from the re-check (section 11). No cook design here.

### 13.4 DirectStorage and GDeflate (kept in view, Q03.8)

- The 64 KiB chunk is GDeflate's tile and the per-region limit of `VK_EXT_memory_decompression` (storage exploration 6.1). A GDeflate codec value in the chunk table and a GPU destination in `IoRequest` (storage design 2.2, "added as variant alternatives later") are the only additions a GPU path needs.
- One chunk is one tile, so GPU decompression could write a tile straight into the copy source with no CPU step.

## 14. Owner calls

**Ruled 2026-12-05 (owner).** All 23 calls are decided. Where a ruling differs from the default below, the ruling wins:

| Call | Ruling |
|---|---|
| 1, 3, 4, 5, 8, 9, 10, 12, 13, 14, 16, 19, 22, 23 | Default as written (4 also confirms reading C2; 14: two runs) |
| 2 | (A) per archive; chunk offsets are relative to the archive, so compaction moves an archive without touching its table. The table changes only when the stored bytes of a tile change (reimport, re-encode). |
| 6 | **New (i), boundary verify.** A crc32 per chunk is stored but never checked on the read path. A verify pass checks it: after VCS sync or LFS pull, before cook, and on demand. At open only the archive header, chunk table and crc array are checked (call 18); runtime decode is bounds-safe LZ4 and reports through `TEX`/`STO` codes. Owner rule: no repeated crc checks on reads; corruption happens at rest, not while the process runs. |
| 7 | **New**: 8 B packed entries (40-bit offset, 17-bit stored size, 4-bit codec, 3-bit flags) plus a separate crc32 array that only the verify pass reads. Same 12 B per chunk on disk. |
| 11 | (a); superseded 2026-12-06 (owner): no legacy path. |
| 15 | **New (c)**: Q01.4 extended to archive types. A package with an unknown archive type opens, the asset holding it is unavailable with a diagnostic, and any commit to the package is refused (`save-refused`). No byte preservation. |
| 17 | (a) for imported textures. Placement for re-importable assets whose content streams from an external container (glTF, FBX) is checked in W49.1; settled by the [import pipeline design](../dcc-plugins-vcs/import-pipeline-design.md) call 2: every re-importable asset keeps its processed content in its package. |
| 18 | (b): for chunked archives the per-archive crc covers header, chunk table and crc array, checked at open; storage design 3.7 amended. The Q53.3 per-archive SHA-256 manifest has the same streaming conflict; recorded for W53.4, no change now. |
| 20 | (a) for now: plain BCn kept as BCn tiles, supercompressed sources refused. |
| 21 | **New (d)**: the chunk reader reads through the package chain's base stage blob, which is shared across stacks and already opened unbuffered since W03.6 (`LfsBlob.cpp`, `resolveStaticLfsVoid2LfsBlobPackQuery`). A narrow optional interface that only `IoFileBlob` implements takes the caller's queue (so priority stays with the reader) and an aligned buffer; memory and sync blobs fall back to plain `read`. The execute task first checks that `IoSystem` accepts a request for a file on a queue other than the one it was opened with. Real-time streaming goes through the storage pipeline builder (W03.15). |

Each call names its options, costs and the default this design was written against.

1. **Ruled: default (A).** **Authoring storage format.** **A**: raw tiles in the texture's Vulkan format under the package's per-chunk LZ4HC 9 (Q03.3). Costs: ratio 1.29 (a 16k RGBA8 texture with mips, 1.33 GiB raw, about 1.03 GiB stored), LZ4 must be vendored (call 12). Gains: every texture class (8, 16, 32 bit integer, half, float) on one reconstruction path, per-tile access by construction, decode 4,036 MiB/s per thread. **Per-tile image codecs** instead: **B** PNG per tile (integer 1 to 16 bit; libspng and zlib vendored; decode 303 MiB/s with zlib, 448 with libdeflate, so 9 to 13 times A's CPU; ratio likely better on photographic data, unmeasured; float needs a second format); **C** QOI per tile (8 bit, single-header dependency, speed unmeasured); **D** WebP lossless (8 bit, new dependency); **E** JPEG XL lossless (best expected ratio, large dependency, float support unverified); **F** tiled lossless OpenEXR for the float and half classes (native tiles, mip levels, ZIP, PIZ or ZSTD; `vendor/tinyexr` exists, tile writing there is unverified; covers float classes only, so it pairs with one of B to E for 8-bit colour and the loader keeps two reconstruction paths). Each per-tile codec restarts its model at every 64 KiB tile, which lowers its gain. **Default: A.**
2. **Ruled: (A), offsets relative to the archive (table above).** **Chunk table placement.** (A) Per archive, in a new `ArchiveType` value with its own header (no package header change, v1-compatible structure, older builds fail at the asset, not at open). (B) Package-level chunk table in the v2 header slot (one table for all archives, but it must land in the Q03.12 bump, W03.10, which is not built, and grows every commit). **Default: (A).**
3. **Ruled: (a).** **Tile shape.** (a) Vulkan standard sparse block shapes, 64 KiB per tile for every texel size: one tile is one chunk (Q03.3's 64 KiB), and the tile equals the hardware page 1:1 where `residencyStandard2DBlockShape` holds. (b) 128 × 128 texels for every format (simple, but 16 B texels give 256 KiB tiles over the 64 KiB chunk, and 1 B texels give 16 KiB chunks). (c) Device-reported granularity at import (not portable: a package moves between drives and GPUs). **Default: (a).**
4. **Ruled: (a); reading C2 confirmed.** **Chunk alignment on disk.** (a) Packed tightly: the chunk reader rounds each run outward to the sector into its own aligned buffer (up to two sectors of neighbour bytes per run; conforms under this design's reading of Q03.9 and Q03.7, C2 in readings of the rulings, which this call confirms or overrides). (b) Each chunk padded to 4 KiB: runs start and end on sectors, but a coalesced run still reads the padding between its chunks (about 2 KiB per ~50 KiB chunk, about 4 % disk); it is not stricter than (a) under Q03.9. (c) Each coalescing run start padded (fewer pads, but runs depend on access patterns, which differ). Storage design 3.7: "appended regions need no alignment unless a later chunk table asks for it"; this table does not. **Default: (a).**
5. **Ruled: default (coarse first, row-major).** **Order in the payload.** Tails and coarse mips first (as KTX2), then per mip either row-major (always 4 runs for a 4 × 4 region) or Morton (1 run when aligned, up to 10 when not; better for large aligned regions). **Default: coarse first, row-major** (simplest; single-tile requests dominate under virtual texturing).
6. **Ruled: new (i), boundary verify (table above).** **Integrity.** (a) crc32 per chunk in the chunk table over the stored bytes, checked on each read: +4 B per chunk on disk; CPU about 25 to 45 µs per 64 KiB at slice-by-8 speeds (estimate, to be measured on an optimised build), at or above the 16 µs LZ4 decode of the same tile, so per-tile CPU roughly doubles or triples unless a carry-less-multiply crc32 is used (several times faster, estimate). (a') as (a), but checked only on the first read of a chunk per open stage (same disk cost, CPU paid once; a chunk corrupted on disk after that read goes unseen until reopen). (b) Only the v2 per-archive crc (cannot be checked on a sub-region read without reading the whole archive). (c) None beyond v1's whole-file crc at open (no per-read CPU, but reads the whole package at every open, `Load.cpp:236-243`). **Default: (a)**: corruption is caught at the tile that carries it, and the CPU cost stays below the drive time of the same 64 KiB at 3.3 GB/s (about 20 µs) only with a fast crc, so the execute task measures both. Touches the serialization **Decided** row "no checksum per asset or record; the package already has one" and **Q01.4** "no per-asset checksum (package CRC suffices)" (a per-chunk crc is per chunk, not per asset, but it is a checksum level below the package), conflict C3, call 18 and the Q53.3 manifest.
7. **Ruled: new, 8 B entry plus separate crc32 array (table above).** **Chunk table entry.** 16 B explicit, 12 B packed with crc, 4 B sizes with prefix sum (table in 6.2). **Default: 12 B.**
8. **Ruled: split.** **Bundle placement.** Split: chunked archive structs in `Engine.Resource.Package`, reader in `Engine.Storage.Package`, texture layout in `Engine.Graphics.Loader` (default). All in `Engine.Graphics.Loader` (no reuse for W18). All in `Engine.Storage.Package` (storage learns texel formats). **Default: split.**
9. **Ruled: default.** **Import scope and mips.** Which source formats get importers in this work: KTX/KTX2 (today), plus PNG, JPEG, EXR, HDR, TGA, BMP (their decoders exist as editor transformers), TIFF later. Mips generated at import and stored (+33 % disk, streamable) or generated at load (no extra disk, no streaming of a mip that does not exist yet). Filter: box in linear space for sRGB. **Default: all formats with existing decoders; mips generated at import with a linear-space box filter.**
10. **Ruled: default.** **Format normalisation and 3D.** RGB8 and RGB32F expanded to 4 channels at import (default; +33 % for RGB) or stored as is (no tile shape fits). 3D textures: not tiled in this work (default) or tile with the Vulkan 3D block shapes now (more layout code, no current consumer).
11. **Ruled: (a); superseded 2026-12-06 (owner): no legacy path, old assets are imported fresh.** **Old imported textures.** (a) Legacy read-only path plus a batch re-import command (default); old assets with PNG, JPEG, EXR, HDR, TGA or BMP `file` sources keep today's editor load-time transformers until re-imported (section 8). (b) Convert on first open. (c) Require re-import. Costs in section 8.
12. **Ruled: (a).** **LZ4 dependency.** Q03.3 rules the codec; the vendoring is open. The LZ4 repository's top-level `LICENSE` (github.com/lz4/lz4, fetched 2026-12-03): "all files in the `lib` directory use a BSD 2-Clause license"; "all other files, in `programs`, `tests` or `examples`" use "a GPL-2.0-or-later license, unless explicitly stated otherwise"; `lib/LICENSE` is the BSD 2-Clause text ("LZ4 Library / Copyright (c) 2011-2020, Yann Collet"). So only `lib/` may be built into the engine. (a) vendor LZ4 1.10.0 under `vendor/lz4` the way `vendor/spng` and `vendor/tinyexr` are wired, building and installing only `lib/lz4.c`, `lib/lz4hc.c`, `lz4.h`, `lz4hc.h` and `lib/LICENSE`; nothing from `programs/`, `tests/` or `examples/` is compiled (default; same version the W03.5 spike measured). "Vendor" here means what `vendor/spng` does: `vendor/lz4/CMakeLists.txt` fetches the release tag at configure time through `CachedFetchContent_Declare` (`vendor/spng/CMakeLists.txt:24`); no LZ4 source is committed to the repository. No existing vendor script installs a licence file, so this one copies `lib/LICENSE` beside the installed headers (`${vendor_inc_path}/lz4/LICENSE`), the first vendor script to do so. (b) the same, pinned to a later release when one exists (newer fixes, but the W03.5 numbers no longer describe the exact code). Size: two `.c` and two `.h` files; the byte count was not recorded (the W03.5 spike sources are gone): **unverified, check in the W03.7 execute task** and state it in the vendoring commit. A package manager entry is dropped: the repository wires every third-party library through `vendor/`. **Default: (a).**
13. **Ruled: generic chunked archive in W03.7.** **Chunk table scope.** W03.7 specifies the generic chunked archive (header, table, codec, reader) that W18 and audio reuse (default; W03.6 moved the chunk table "to the package chunk work (W03.7, S41)"), or only the texture needs, leaving the generic table to S41 (textures would then wait for S41).
14. **Ruled: two runs (default).** **Codec re-check timing.** Both corpora serve only the cook and shipping codec (the editor codec is fixed by Q03.3). Corpus R after the tiled writer lands and corpus B after cook (default), or both after cook only (one run, one later answer).
15. **Ruled: new (c), commit refused (table above).** **Unknown archive type on commit by an older build.** A package holding a chunked archive (type `eChunked`) opened and committed by a build that does not know the type: (a) copy the archive byte for byte, unread (default; no data loss, needs the read path to tolerate unknown types, open check; serialization design section 5, Q01.4 govern unknown data); (b) refuse to open or commit (`package-newer`), which needs the Q03.12 format bump (`PackageVersion` 2, W03.10) before textures can be imported, or old builds lose every texture package.
16. **Ruled: (c) with (a)'s budget recorded.** **Interim cost before W03.10.** Only for in-package storage (call 17 (a)): until append and flip lands, each import commit is a whole-package rewrite (stage 1 replace) and every v1 open reads the whole package for its crc (`Load.cpp:236-243`). The replace figure: 4 GiB in about 9.6 s, flushed, from the W03.8 **standalone `/O2` spike** (work page W03.8 Result; storage exploration 7.2: Ryzen 9 5900X, C: Samsung 970 NVMe with NTFS, the drive the work page's "on NVMe" result names), not engine code. The engine's own commit measured 3 to 4 times slower than the spike at 100 MiB (storage exploration 7, engine cross-check: 447 to 454 ms against 121 ms), so 9.6 s per 4 GiB is a **lower bound** for the engine. Today's auto-import already writes one `.imp` package per source file (`AutoImportAction.cpp:455-460`), so a texture package holds one texture and the rewrite is bounded by that texture (a 16k RGBA8 with mips, about 1.03 GiB stored, is about 2.5 s or more at the spike rate). (a) Accept it and document a size budget per texture package until W03.10, measured on the first real import. Cost: packages may then hold several textures, so each import rewrites all of them (a 4 GiB package: 9.6 s or more per import), and the budget needs import-time code that measures the package and reports when it is exceeded. (b) Gate the tiled import on W03.10: no interim cost, but this work waits for an unbuilt package format. (c) Keep today's one package per imported source file until W03.10 (no new code; bounds the rewrite to one texture, 2.5 s or more for the largest 16k case against 9.6 s or more for a 4 GiB package under (a); the multi-texture packages Q03.11 has in view wait for W03.10). **Default: (c) with (a)'s budget recorded** (as a documented number, no enforcement code): it costs no code, bounds the rewrite per import to one texture, and is today's behaviour; (a) costs budget code and an unbounded rewrite; (b) stalls the work on W03.10.
17. **Ruled: (a) for imported textures; glTF/FBX placement in W49.1.** **Where texel data lives.** Q03.10 rules "lossless while authoring in the editor", not where the texels are stored. Q03.11 (work page Decisions) rules commit mechanics: "Are multi-GB packages edited incrementally in the editor (embedded binaries, re-imports), or only written whole? **Ruled 2026-11-26: yes**: terrain and micropolygon mesh data, fast saves of open edits, incremental updates of cooked packages; cook, export and profiling builds force a compaction." It says packages are edited incrementally and append and flip follows the replace; it does not place texel data. Options: (a) **the asset's package**, as its own chunked archive: one file per asset, the commit rules of Q03.13 cover texels and records together, the chunk reader opens the package unbuffered (Q03.7); costs before W03.10: the whole-file crc at every v1 open (`Load.cpp:236-243`) and the whole-package rewrite per import (call 16), both of which exist only for in-package storage. (b) **a sibling bulk file** next to the package (for example `<name>.imp` plus `<name>.bulk`), holding the same chunked archive: no package rewrite or package crc read for texel data, but two files per asset whose commit must stay consistent (stage 1 replace covers one file; a second file needs its own crash-safe rule), a new file kind for the resolver stages, and moving or renaming an asset touches two files. (c) **the source file** (today's behaviour: `file` URL to the KTX): no copy, but PNG, JPEG and EXR sources have no tile index, so a positional reconstruction per format means re-decoding the whole source per request, and a moved or edited source silently changes the asset. **Default: (a).**
18. **Ruled: (b), crc array included (table above).** **Per-archive crc for chunked archives (storage design 3.7).** Accepted text: "an archive's crc is checked when the archive is read (builder's call whether on every read or once per open stage)." (a) Keep 3.7 as written: with the builder choosing "once per open stage", a chunked archive is read whole at its first open (about 0.3 s for 1 GiB at 3.3 GB/s, plus crc CPU), which defeats sub-region streaming at open. (b) For chunked archives, the per-archive crc covers the archive header and the chunk table only; the payload is covered by the per-chunk crcs (call 6 (a)); this changes the 3.7 text. (c) For chunked archives, the per-archive crc covers the whole archive but is checked only at compaction and cook, never on an editor or game read; also changes the 3.7 text. The same choice applies to the Q53.3 per-archive SHA-256 manifest, which W53.4 verifies. **Default: (b)**; carried by W03.10.
19. **Ruled: (a).** **Tail chunk packing.** (a) A tail level never straddles two chunks: the writer closes a tail chunk at a level boundary; each tail level starts at a multiple of 4 bytes and of the texel size inside its chunk (section 6.4). Cost: a few slack bytes per chunk and level, sometimes one more tail chunk. (b) Tight 1-byte packing across consecutive tail chunks, the whole tail run decoded into one contiguous buffer: no slack, but placements gain a chunk count and an offset into the run, any tail level read decodes every tail chunk of the layer, and an R8 or R16 level can start at an offset that is not a legal `bufferOffset` on a transfer-only queue (one extra copy). **Default: (a).**
20. **Ruled: (a) for now.** **KTX/KTX2 sources that are already block-compressed or supercompressed.** Call 9 lists KTX/KTX2 as import sources, but the tiled format (section 6.1 texel rows) covers only uncompressed data. (a) Store plain BCn sources as BCn tiles at the BCn block shapes (section 6.1): no quality loss beyond the source's own, little code (the tiled layout already handles BCn shapes for cook); supercompressed sources (BasisLZ, UASTC, Zstd, ZLIB) are refused with a diagnostic, since Zstd and Basis transcoders are not vendored. (b) Decode everything to raw texels and store as A: one stored format, but a BCn decoder and, for supercompression, zstd and a Basis transcoder become new dependencies (call 12 style owner calls each), and the raw store is 4 to 8 times larger than the BCn source. (c) Refuse every compressed KTX source at import with a diagnostic (no code; such sources stay unusable, as they are for the partial load path today). **Default: (a).**
21. **Ruled: new (d), base stage blob (table above).** **Chunk reader file handle.** The chunk reader needs an unbuffered `IoFile` on the package (Q03.7). Today none exists to share: the stage's package blob is an `IoFileBlob` opened in the stage's mode with its own queue (`Engine.Storage.Boot/Action/LfsBlob.cpp:120-131`) and keeps its file private (`Engine.Resource.Blob/File/IoFileBlob.hpp:35`); W03.6 keeps plain file queries and every mutation buffered. Options: (a) **one unbuffered handle per resolved package stage**, opened on the first chunk read, owned by the stage beside its blob and reached through one new stage accessor that returns a `ChunkSource` (file, queue, archive offset); its lifetime is the Q03.1 stage cache entry, so the commit that invalidates the stage drops it with the chunk table (section 6.5 item 6). Cost: one stage API addition and a second OS handle per package with streaming textures (one per texture while call 16 (c) holds). (b) **one handle per open texture**, opened by the reader on the package path: no stage API change, but the handle lives outside the Q03.1 cache, so it needs its own invalidation hook on commit, and N textures of one package hold N handles. (c) **reuse the stage's blob file**: one handle per package, but the stage opens it buffered or unbuffered as a whole, so either chunk reads go buffered (against Q03.7) or metadata reads go unbuffered (against Q03.7's "buffered reads stay for metadata"), and `IoFileBlob` must expose its file. OS handle count: every option keeps at most one handle per open texture; thousands of handles, each bound to the IOCP, are far below Windows limits (not measured). **Default: (a).**
22. **Ruled: (a).** **Diagnostic table for texture codes.** No graphics table exists; the export test lists four tables (`Engine.DiagnosticCodes.Test/CodesExportTest.cpp:17-22`) and already links `Editor.Action`, which links `Engine.Graphics` (`Editor.Action/CMakeLists.txt`). (a) A new `TEX` table in `Engine.Graphics.Loader` (`Diagnostic/Codes.hpp`), and the export test links `Engine.Graphics.Loader`: one more link on a test that already pulls `Engine.Graphics`, and transitive anyway once the import task links `Editor.Action` to `Engine.Graphics.Loader`; one more table whose numbers freeze on publication. (b) Append the three texture codes to `STO`: no new table or link, but storage owns texture-layout codes (against the owning-domain rule) and those numbers freeze in the storage table. (c) A new `TEX` table in a codes-only bundle (one header, for example `Engine.Graphics.Diagnostic`) that `Engine.Graphics.Loader` and the test both link: the lightest link, but a new bundle (CMake, module, reconfigure) for three codes. **Default: (a).**
23. **Ruled: (a).** **How often a chunk failure is reported.** "Error once per archive" needs state shared by every fiber that streams from the archive. (a) **Per request, no shared state**: the fiber that awaited a batch emits one warning per failed chunk and one error per batch that had failures; nothing outlives the batch. Cost: a corrupt chunk asked for again reports again (retry is the residency manager's, out of scope). (b) **Once per archive** through a one-shot `std::atomic_flag` (`test_and_set`) held by the open texture's layout object (owner: the resource that keeps the layout, section 7.2) and dropped with it. Cost: shared state on the failure path; a standard atomic, not a new primitive, so the concurrency rule asks no TLA+ model, but a stress test that N fibers failing on one archive yield exactly one error. (c) Once per archive through a reported set under a lock: `SpinMutex` (fibers must not block on an OS mutex), heavier than (b) for one bit, with the same stress test. **Default: (a).**

### Readings of the rulings

- **C2. Q03.9 against Q03.7 on packed chunks** (confirmed with owner call 4, 2026-12-05). Q03.9: "Adjacent wanted chunks coalesce into requests of about 256 KiB. Never read more than was requested to make a request bigger: a 64 KiB request stays 64 KiB." Q03.7: "Package chunks are read unbuffered; buffered reads stay for metadata and editor files." This design's reading: the Q03.9 clause forbids reading extra bytes *to make a request bigger*; sector rounding is required by Q03.7's unbuffered reads and does not enlarge a request for its own sake, so tightly packed chunks with outward sector rounding conform. This is a reading, not a ruling: storage design 3.7 ("appended regions need no alignment unless a later chunk table asks for it") does not rule on it. Precedent on `master`: `IoFileBlob::read` already rounds misaligned ranges outward to the sector through one aligned buffer (`IoFileBlob.cpp:117-128`). Padding (owner call 4 (b)) would not be stricter, since a coalesced run reads the padding too. Section 6.5 follows this reading.
- The former entry "Where texel data lives" is owner call 17 again: Q03.11 rules commit mechanics, not placement.

## 15. Builder's calls

- Names of types, files and diagnostic codes in this page.
- Virtual `TextureLayout` or a closed `variant` of layouts (7.2).
- Edge tiles zero-filled at full size (6.3).
- Whether the decoded staging slot is per tile or per run.
- Writer buffering during import (whole mip in memory or tile by tile), within the commit rules.
- Chunk table sizes and counts as computed in 6.2 (21,846 chunks; 174,768 B of 8 B entries plus 87,384 B of crc array plus header; 5,462 entries and a 21,872 B BC7 tail after cook).
- Small-mip rule: a level goes to the tail when it is below the tile in both dimensions; a tail over one chunk spans consecutive chunks, split at level boundaries under owner call 19 (6.4).
- Incompressible tiles are stored raw, so stored size is at most 65,536 B; the layout supplies the expected decoded size per ordinal (6.3).
- crc over stored bytes, checked only by the verify pass (7.2).
- The chunk reader rounds runs to the sector into its own aligned buffer, with no `IoFileBlob` bounce (6.5).
- Fairness fixes in 5.1: libdeflate decode speed beside zlib, and EXR native tiles, mips and lossless ZIP, PIZ, ZSTD.

## 16. Conflicts

- **C1. Issue #85 against Q03.10 and Q03.3.** Issue #85, "What should the system provide": "Content-addressed chunks in 64 KiB multiples with the compression unit equal to the chunk." and "Left for later: [...] codec choice (zstd, LZ4, GDeflate measured on project assets)". Q03.10: "The image loader and stream chain need a positional reconstruction per format for sub-region reads (W03.7)." Q03.3: "**LZ4HC 9 per 64 KiB chunk**". Designed on the rulings: chunks are found by position, not by content hash; the codec is LZ4HC 9. Content addressing (deduplication) can sit on top later (S41) by hashing chunk payloads; the issue text is not a ruling. The tail chunk is under 64 KiB, which fits "compression unit equal to the chunk".
- **C2** moved to section 14, readings of the rulings: this design's reading of Q03.9 and Q03.7, confirmed or overridden with owner call 4.
- **C3. Storage design 3.7 against sub-region reads.** Storage design 3.7 (accepted): "Each index entry gains the crc32 of its archive. [...] an archive's crc is checked when the archive is read (builder's call whether on every read or once per open stage)." Q03.10 requires reading parts of an archive; a gigabyte archive cannot be checked whole per tile, though "once per open stage" is possible but reads the whole archive. Serialization design section 6 (**Decided**): "no checksum per asset or record; the package already has one." A per-chunk crc is neither per asset nor per record, but it is an extra checksum level. **Q53.3** (storage design 3.7, **Decided**): the signature block holds "a manifest of per-archive SHA-256 hashes", which has the same problem for sub-region reads. **Resolved 2026-12-05** by calls 6 (i) and 18 (b): per-chunk crcs are checked only by the verify pass, the per-archive crc is narrowed to header, chunk table and crc array and checked at open (storage design 3.7 amended); the Q53.3 manifest conflict is recorded for W53.4. W03.10 and W53.4 carry the outcome.
- **C4. Fact mismatch about W03.6.** The brief says W03.6 "went to PR #238 into feat/wip"; the work page says "open into `master`"; GitHub reports PR #238 merged into `master` on 2026-11-24. This page uses the GitHub state. No design impact.

## 17. Open checks

- Vulkan standard sparse block shapes (6.1): checked against the specification 2026-12-03; still check `residencyStandard2DBlockShape` on the owner's GPUs.
- Vulkan `bufferOffset` rule for copies on a transfer-only queue (multiple of 4, and of the texel block size; 6.4, call 19): recalled, the reference page fetch failed; **unverified, check in the W03.7 execute task**.
- LZ4 `lib/` vendored size (call 12): not recorded; **unverified, check in the W03.7 execute task**.
- `KtxImporter` ignores the KTX2 `layerCount` (`KtxImporter.cpp:39-40`, 203-209), so KTX2 arrays import as 2D: file as an issue with the `Ktx.cpp` defects.
- Facts still marked *(not fetched)* in 5.1 (licences of libspng, QOI, libwebp, tinyexr; whether tinyexr writes tiles), and JPEG XL float and region decode support.
- Whether any other site registers importers for PNG/JPEG/EXR (only `Io.cpp:115-120` and `EditorGraphicsIo.cpp:90-92` were checked).
- Defects seen in `Ktx.cpp` (1177 `.y` for z; 1196-1200 8k-only skip; 1574 face loop commented out; 1582 read result ignored): one issue draft each beside the W03.7 ledger (not filed); each fix is an atomic commit gated on its filed issue.
- Whether storage rejects unknown `ArchiveType` values anywhere on the read path (section 8; under call 15 (c) the package must still open).
- `IoSystem` accepts a request for a file on a queue other than the one the base stage blob created (call 21 (d), 6.5 item 5): **unverified**, first step of the execute task.
- What Windows does when the commit's `MoveFileExW` replace meets an open reader handle (replace fails, or old handle keeps the old file; 6.5 item 6): **unverified**, tested in the execute task.
- v1's whole-file crc at open (`Load.cpp:236-243`) on a package holding a 1 GiB texture: cost not measured; it disappears with v2.

## 18. Not checked

- `Engine.Graphics.Gpu.Test` contents for texture streaming tests; the game engine's storage setup path for textures.
- The full gli format switch (`KtxImporter.cpp:290` onward) and gli's KTX2 support.
- The PNG/TGA/HDR transformers beyond the asserts cited; BMP/JPEG bit depth paths.
- Any measurement: ratios for B to F on this corpus, decode speeds beyond W03.5, crc cost.
- The lane policy's actual rules for the Background lane.
- tinyexr tile writing and JPEG XL float support.
