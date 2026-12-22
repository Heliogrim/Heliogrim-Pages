# Legal register: licences, patents, formats, data, trademarks

**This is a web screen, not legal advice, not legal clearance and not a freedom-to-operate opinion.** Dated 2026-12-04. It merges four earlier screens (animation core, deformation and facial, audio tools and DSP, editor tools; about 78 lookups, kept in the engine repo under `.superpowers/brainstorm/editor-tools-2026-12-01/notes/license-patent-*.md`) with a light screen of the rest of the plan (19 further lookups, mostly search snippets) and a read of the `vendor/` licence files. Google Patents status and expiry fields are not legal conclusions. "None found" means a web search surfaced nothing, which is weak evidence. Claims were mostly not read.

Rules this register applies:

- Writing our own code is **never** a safe path by itself. A patent binds the method whoever writes the code; format licences, research-only data and model weights, trademarks and clean-room contamination bind our own code too.
- For a patented method the only safe paths are: the patent has expired, a named design-around, or a licence. A design-around is a candidate for the attorney to confirm, not a clearance.
- The product is commercial and distributed. Non-commercial, research-only, evaluation-only and ShareAlike material is out unless a row says otherwise.

Columns: item | where used | kind | licence | patent status | own impl. still restricted? | risk | safe path / decision | status. Status values: **clear** (licence read, no restriction beyond notices, no patent surfaced), **screened** (looked at, residual risk named), **unscreened** (not looked at; never guess), **lawyer** (goes to the lawyer batch). "S1" to "S4" in a cell means the row came from the animation, deformation, audio or editor screen; "S5" means this pass.

## Register

### A. Vendored libraries (`vendor/`, already shipped)

Licence text read from the top of each `vendor/<name>/compile/` licence file on 2026-12-04. Third-party sub-components inside a library were not audited.

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| ankerl (unordered_dense) | vendor/ankerl, containers | library | MIT | none found | n/a | low | keep notice | clear |
| assimp | vendor/assimp, mesh import | library | BSD-3 (assimp team); bundled `contrib/` libs carry their own licences, not audited | none found | n/a | low-med | ship the licence plus contrib notices; audit contrib before shipping importers beyond the editor. FBX reading is separate (section F) | screened |
| dr_libs | vendor/dr_libs, audio decode | library | choice of public domain (Unlicense) or MIT-0 | none found for the libs; MP3 and FLAC decoders: see section C | n/a | low | use as public domain | clear |
| expected (tl::expected) | vendor/expected | library | CC0 | none found | n/a | none | none needed | clear |
| freetype2 | vendor/freetype2, UI text | library | FreeType Licence (FTL) or GPLv2, user's choice | none found; hinting patents long expired, not re-searched | n/a | low | take FTL with its credit line; never the GPL branch | clear |
| gli | vendor/gli, texture container loading | library | no licence file within 3 levels of `vendor/gli`; upstream believed MIT, not verified | not searched | unknown | unknown | read `vendor/gli/compile` header, confirm | unscreened |
| glm | vendor/glm, maths | library | MIT / "Happy Bunny" modified MIT | none found | n/a | none | keep notice | clear |
| gtest | vendor/gtest, tests only | library | BSD-3 | none | n/a | none | not shipped | clear |
| jolt (Jolt Physics) | vendor/jolt, S34/S35 | library | MIT (Jorrit Rouwe) | none found for Jolt; solver patents: see section D (XPBD) | n/a | low | keep notice; its Assets dir has its own LICENSE and is not shipped | clear |
| libuuid | vendor/libuuid (CMake only) | library | no source or licence in tree; util-linux libuuid is BSD-3, not verified | none | unknown | low | confirm origin and Windows path | unscreened |
| nontype_fn | vendor/nontype_fn (FnRef) | library | BSD-2 | none | n/a | none | keep notice | clear |
| ogg | vendor/ogg | library | BSD-3 (Xiph) | none found | n/a | none | keep notice | clear |
| optional | vendor/optional | library | CC0 | none | n/a | none | none needed | clear |
| ryml (rapidyaml) | vendor/ryml, YAML | library | MIT | none found | n/a | none | keep notice | clear |
| sdl (SDL3) | vendor/sdl, window and input S39 | library | zlib licence | none found | n/a | low | credit in docs | clear |
| spdlog | vendor/spdlog | library | MIT | none | n/a | none | keep notice | clear |
| spirv-headers | vendor/spirv-headers, S11 | library | Khronos MIT-style (some files Apache) | none found | n/a | none | keep notice | clear |
| spirv-tools | vendor/spirv-tools, validator | library | Apache-2.0 | Apache patent grant | n/a | none | keep NOTICE | clear |
| spng | vendor/spng, PNG | library | BSD-2 | none | n/a | none | keep notice | clear |
| stb | vendor/stb | library | public domain or MIT (choice) | none | n/a | none | use as public domain | clear |
| tinyexr | vendor/tinyexr, EXR | library | no licence file within 3 levels; upstream believed BSD-3 with bundled miniz, not verified | see OpenEXR row (section F) | unknown | low | confirm licence header and bundled miniz | unscreened |
| vorbis | vendor/vorbis | library | BSD-3 (Xiph) | treated as free, not searched (S3) | n/a | low | keep notice | screened |
| vulkan-headers | vendor/vulkan-headers | library | Apache-2.0 / MIT (per file, LICENSES dir) | none | n/a | none | keep notice | clear |
| vulkan-loader | vendor/vulkan-loader | library | Apache-2.0 (a few per-file exceptions, not audited) | none | n/a | none | ship loader licence text | clear |
| zlib | vendor/zlib | library | zlib licence | none | n/a | none | keep notice | clear |

### B. Foundation: serialisation, storage, compression, concurrency, diagnostics, build

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| LZ4 / LZ4HC | S03, W03.5 cook compression (LZ4HC 9 ruled) | library | BSD-2 (library) | none found (S4) | no | low | keep notices; do not vendor the GPL command-line tool | clear |
| zstd | S03 candidate (Q03.3) | library | believed dual BSD-3 / GPLv2, not confirmed this pass | not searched | no | low | take BSD branch; confirm LICENSE when vendored | unscreened |
| libdeflate, GDeflate, nvCOMP | W03.5 benchmark, GPU decompress backend | library | libdeflate MIT (believed); GDeflate via DirectStorage/NVIDIA terms; nvCOMP binaries proprietary | not searched | yes (nvCOMP binary terms) | med | benchmark only; plan already excludes nvCOMP binaries | unscreened |
| Oodle / Kraken, Bink | storage, audio | library | RAD commercial licence, per-title fee | not searched | yes | med | plan rule: commercial codecs out | screened |
| ACL (Animation Compression Library) | S36 clip codec | library | MIT (core repo); UE-bundled copy is under the Epic licence | none found (S1) | not for the MIT repo; do not copy Epic's integrated version | low | vendor the MIT core or write own from Frechette's blog | screened |
| MessagePack-style encoding | S01 DenseEncoding (W01.3) | format | spec open; reference libs BSD-style | not searched | no | low | own encoder; no library code without notice | unscreened |
| YAML / JSON text forms | S01 | format | open specs; ryml MIT (section A) | none | no | none | none | clear |
| Git LFS spec, locking API | S41, S51 | format | spec public; LFS MIT (S3, unverified) | none | no | low | shell out to `git` and git-lfs, no linking | screened |
| Git (executable) | S51 | tool | GPLv2 | none | linking libgit2-style code (GPLv2 with linking exception) not checked | low | call the executable only | screened |
| Perforce (P4), Plastic SCM | S51 provider | vendor SDK | Helix Core API EULA; Plastic: Unity terms. Neither read | not searched | yes (SDK EULA) | unknown | shell out to `p4` CLI only; read EULA before any API link | unscreened |
| 3-way tree merge, id-keyed, move detection | S51 | method | own code | none found, claim text not read (S3) | yes if a patent exists | low-med | Google Patents search "three-way merge tree structured" before shipping; do not copy UnityYAMLMerge rules | lawyer |
| Crashpad / MiniDumpWriteDump | S06 crash handling | library | Crashpad believed Apache-2.0, not confirmed | not searched | no | low | vendor under platform-integration rule or own handler; confirm LICENSE | unscreened |
| Sentry, Backtrace, other crash-upload SaaS | S06 | service | per-vendor ToS | n/a | yes (ToS, data location) | unknown | none adopted; self-hosted endpoint only | unscreened |
| OpenTelemetry (metrics, logs, spans) | S04 | format | Apache-2.0 | Apache grant | no | none | keep NOTICE | clear |
| Tracy client | S04 profiler | library | BSD-3 (S3) | none found | no | low | keep licence in docs and binaries | screened |
| Perfetto trace format / UI | S04 export | format | Apache-2.0, docs CC BY 4.0 (S3) | none found | no | low | export Chrome JSON or proto; NOTICE if UI bundled | screened |
| RenderDoc in-app API | S26 harness, S04 | library | MIT (S3) | none found | no | low | use | screened |
| Vulkan layers | S04 | library | Apache-2.0 (S3) | none | no | none | use | clear |
| GitHub Actions, CI runners | S62 | service | GitHub ToS | n/a | no | low | none | unscreened |
| Live++ | S48 hot reload candidate | vendor SDK | commercial licence (Molecular Matters), terms not read | not searched | yes | med | plan lists it as a vendor decision; read licence and redistribution before adoption | unscreened |
| RuntimeCompiledC++ | S48 reference | library | believed zlib, not read | not searched | no | low | reference only; confirm before copying code | unscreened |
| Windows Media Foundation, OS codecs | video and AAC route | OS API | Windows licence | n/a | no | low | route AAC and H.264 via OS | screened |

### C. Audio (S38 and tools)

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| HRTF data: SADIE II, CIPIC, MIT KEMAR | S38 binaural | data | Apache-2.0 / UC Regents notice / "no restrictions, cite" | n/a | yes: attribution and licence text stay | low | ship LICENSE and citations (S3) | screened |
| HRTF data: ITA/RWTH, Two!Ears KEMAR (CC BY-NC-SA), KU100 (CC BY-SA) | S38 | data | NC or ShareAlike | n/a | yes, even for our own reader | high if picked | do not ship; whitelist data sets; check each SOFA header (S3) | screened |
| SOFA / AES69 | S38 | format | AES standard; layout is netCDF/HDF5 | none found | spec text copyrighted | low | own reader; verify AES69 terms | unscreened |
| HRIR convolution, VBAP, 1st-order Ambisonics | S38 spatializer | method | papers | core: none / expired (modified VBAP WO2013181272A2; NRDC US4042779 expired) | yes for patented variants | low | plain variants only (S3) | screened |
| HOA compression | not planned | method | n/a | Qualcomm US9883312B2 (to 2035); Dolby/Technicolor families | yes | med if coded | uncompressed HOA only | lawyer |
| Loudness BS.1770 / R128 | mixer meters | method / standard | libebur128 MIT; standards text ITU/EBU copyright | none stated; Dolby Dialogue Intelligence US9135929B2 is separate | dialogue gating yes | low | plain K-weight plus gate; no speech gating | screened |
| FDN reverb, partitioned convolution | mixer inserts | method | papers | Dahl/Jot US7149314B2 expired 2023; Lake US5502747, Microsoft US6625629 expired; avoid variants US9805704B1, US20240379089A1 | yes for those variants | low | plain FDN, uniform partitioned FFT | screened |
| Limiters, multiband compressor, EQ, oversampling | mixer | method | textbook | not screened; many narrow patents exist | possibly | low-med | classic feed-forward only | screened |
| Opus (libopus) | S38 assets/streaming | format + library | libopus BSD-3 | royalty-free grants Xiph, Microsoft, Broadcom; Qualcomm #1520, Huawei #1712/#1741 RAND disclosures; reported Vectis pool, unverified (S3) | yes: patents bind our own codec | med | libopus; counsel view before shipping | lawyer |
| Vorbis, FLAC | S38 | format | BSD-3 / BSD | treated as free, not cited | no known | low | preferred set | screened |
| MP3 | import | format | decoders permissive (dr_mp3) | last patent expired 2017-04 | no | low | decode ok | screened |
| AAC | import | format | FDK-AAC has no patent grant | Via LA pool active | **yes: own decoder needs a licence** | high | do not decode AAC ourselves; OS decoder or licence | lawyer |
| ML denoise / declip (RNNoise, DeepFilterNet, NVIDIA Maxine) | offline tools, beyond plan | library + model | RNNoise BSD-3; DeepFilterNet code MIT/Apache, weights unresolved; Maxine commercial per GPU | crowded field, not searched | yes (weights, training data) | med | cut from scope or defer | lawyer |
| Steam Audio | research/audio.md vendorable reference | library | Apache-2.0 (Valve, since 2024-02) | none found | no | low-med | core only; audit bundled Embree, Radeon Rays, mysofa, FFT licences before vendoring | screened |
| Embree | editor picking, Steam Audio dep | library | believed Apache-2.0 (README did not load) | Apache grant | no | low | verify at adoption | unscreened |
| Radeon Rays | Steam Audio optional dep | library | MIT (AMD GPUOpen) | none found | no | low | verify at adoption | screened |
| miniaudio, SoLoud | S38 device layer | library | miniaudio public domain / MIT-0; SoLoud believed zlib | none | no | low | verify LICENSE when vendored | unscreened |
| Wwise, FMOD (event model "Wwise-style") | S38 design reference | vendor SDK / trademark | Wwise commercial licence, per title above free limits; FMOD commercial tiers | not searched | yes (names, SDK) | low | no SDK integrated; ideas only, own event names (Q38.4) | screened |
| Microsoft Project Acoustics | S38 bake option | library | code MIT, docs CC BY 4.0; prebuilt binaries not checked | not searched | no | low | bake idea only | unscreened |
| Dolby / Atmos / DTS names | docs, UI | trademark | trademarks | n/a | yes | low if nominative | never as feature names (S3) | screened |

### D. Physics, cloth, navigation, simulation

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| **XPBD** (Macklin, Mueller, Chentanez 2016) | S35 cloth and soft bodies, S34 soft bodies | method | paper | **NVIDIA US11270041B2** "Position-based dynamics simulation", granted 2022-03-08, priority 2017-09-25 (expiry about 2038, not computed); claims the incremental total-constraint-force-magnitude update, which is the XPBD update. Related NVIDIA US9589383B2, US9613449B2, US20150161810A1 | **yes: method claim** | **high** | design-around candidate: plain PBD (2006, older art) or a compliance scheme without the total-multiplier update; or licence. Jolt's soft body is a separate implementation, not cleared by this row | lawyer |
| PBD, position-level friction, mass splitting | S35 | method | papers | US9589383B2 covers mass splitting and position-level friction (NVIDIA) | yes | med | attorney to map | lawyer |
| Unified Particle Physics (FleX family) | S35, S31 | method | paper; FleX source under NVIDIA licence | US9589383B2 and family | yes | med | avoid FleX-style unified solver | lawyer |
| Jolt Physics | S34 | library | MIT | none found | no | low | see section A | clear |
| Havok, PhysX, NvCloth, Chaos | S34/S35 reference | library | Havok commercial; PhysX/NvCloth BSD-3 (believed); Chaos is UE | not searched | clean-room for Chaos/UE source | low | papers and public docs only | unscreened |
| Recast / Detour / DetourCrowd / TileCache | S37 navigation | library | zlib (README verified in plan) | none found for Recast/Detour; unrelated game-navigation patents exist (EA US10406437B1 and continuation US11235241B2, Amazon US10792568, US20090150790A1), not mapped | not if vendored | low | vendor behind a wrapper per plan; keep notice | screened |
| Hierarchical tile-graph pathfinding, flow fields | S37 | method | papers | not searched | unknown | low | none | unscreened |
| AI tick scheduling: relevance-tiered rates, phase spreading, sleep and wake on events, per-step budgets ([brain tick exploration](../topics/actors-and-scene/brain-tick-exploration.md)) | NPC brain | method | public docs and talks (UE Mass LOD, StateTree scheduled tick, Game AI Pro) | not searched; none seen in the sources read 2026-12-07 | no (own code, no UE source) | low | own code from public descriptions; patent search before ship | unscreened |
| Marching cubes | S27/S28 voxel terrain | method | 1987 paper | patent expired 2005 (reported) | no | none | free | screened |
| Transvoxel | S28 LOD seams | method | Lengyel dissertation 2010 | author states "free of patent claims" (transvoxel.org) | no | low | use; Slug patent US10373352B1 is unrelated, public domain since 2026-03 | screened |
| Dual contouring, Manifold DC, Surface Nets | S28 | method | papers (Ju 2002) | none found; cited as prior art in US7372460 | no | low | own code | screened |
| Tessendorf FFT ocean, Gerstner sums | S30 | method | papers (2001, 1986) | not searched | unknown | low | own code | unscreened |
| Sky models (Bruneton, Hillaire) | S21 | method | papers | not searched | unknown | low | own code from papers | unscreened |
| Perlin / simplex noise | S33 | method | Perlin 2002 | simplex-noise patent believed expired (author knowledge, not looked up this pass) | unknown | low | prefer classic Perlin or OpenSimplex; confirm expiry | unscreened |
| Poisson disk, blue noise, erosion, WFC, SDF masks | S33, S27 | method | papers; WFC Gumin repo MIT | none surfaced (S4) | no | low | own code | screened |
| 3D Gaussian splatting | named in plan as option | method + code | Inria/MPII licence: **research and evaluation only, no commercial use without consent**; derivative repos inherit | no patent surfaced in one search | **yes: reference code and trained models** | high if adopted | never vendor Inria code; permissive reimplementations (e.g. gsplat Apache-2.0) need their own check; patent search first | lawyer |
| Neural methods (NeRF, neural deformers) | S36 ML deformers, S20 | method + weights | per paper, many research-only | not searched | yes (code, weights, retraining) | med | licence per paper; own data; skip 2025+ arXiv | unscreened |

### E. Rendering and shading (S11 to S23)

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| SPIR-V, Vulkan | S11, S12, renderer | format / API | Khronos royalty-free specs | Khronos IP framework; none found | no | low | "Vulkan" trademark: descriptive use | clear |
| glslang | S11 GLSL oracle in tests | library | BSD-3 / Apache-2.0 mix | none found | no | low | tests only; notice if shipped | screened |
| Slang | S11 design reference, shader toolchain candidate | library | Apache-2.0 WITH LLVM-exception for current code (older forks MIT) | none found, not searched | no | low | if vendored, ship NOTICE for bundled deps (cmark-gfm, glslang, lz4, mimalloc, miniz, spirv) | screened |
| DXC, SPIRV-Cross | not adopted (own ASL backend) | library | DXC Apache-2.0 w/ LLVM exception; SPIRV-Cross Apache-2.0 (believed) | none | no | low | not planned | unscreened |
| VMA (Vulkan Memory Allocator) | S08 candidate | library | believed MIT, not in plan text | none | no | low | verify at adoption | unscreened |
| Virtual shadow maps (clipmaps, page cache) | S19 | method | Epic docs, no code licence | no Epic patent surfaced (S5, one search) | unknown | med (unverified) | assignee search Epic Games with "shadow", "virtual texture" | lawyer |
| Shadow variants (CSM, PCSS, ESM, EVSM) | S19 | method | papers | not searched | unknown | low | own code | unscreened |
| **Epic virtual geometry (Nanite-class)**: cluster DAG, group streaming, HZB culling, software raster, visibility buffer | S18, S15 | method | Karis SIGGRAPH 2021 slides; UE source proprietary | no Epic patent surfaced in 5 web searches (S4, S5); Google Patents not searchable here; NANITE trademark USPTO 88921407 | unknown: patents would bind our builder | med (unverified) | assignee search (Epic; Karis, Stubbe, Wihlidal, Scheidecker); never read UE Nanite source; call it "micropoly" | lawyer |
| Meshlets / mesh shaders | S15, S18 | method | NVIDIA sample code permissive; papers | **NVIDIA US10600229B2, US10909739** (task/mesh shader pipeline, inventor Moreton); US10963985B2 (assignee unconfirmed); US12169898B1, US12165251 (assignee unconfirmed); US20070013694A1 abandoned; no AMD/Microsoft hit | yes: pipeline claims may bind use of the hardware path | med | use `VK_EXT_mesh_shader` as shipped by vendors (exposure of API users not mapped); compute fallback is the design-around | lawyer |
| meshoptimizer | S18 meshlet builder (Q18.1) | library | MIT | none found (S4) | no | low | keep notice; METIS (clusterlod) Apache-2.0 | screened |
| QEM simplification | S18 LODs | method | Garland-Heckbert 1997 | none found, long expired if any | no | low | own or meshoptimizer-style | screened |
| Virtual texturing (page table, feedback) | S17 | method | Barrett GDC 2008, van Waveren; UE docs | hardware-side NVIDIA-style US8681169B2 / US20110157206A1 (driver, TLB); no software-VT patent surfaced | low for software VT | low-med | software VT on Vulkan sparse images; keep prior-art file (Barrett, van Waveren, Mittring) | screened |
| DDGI probe GI | S20 | method | JCGT 2019; RTXGI SDK is NVIDIA licence | NVIDIA US20210012562A1 **abandoned** (per Google); related "ray traced irradiance field probes with visibility" application not tracked; continuations not checked | yes if a continuation was granted | low-med | own implementation from paper; check continuations | lawyer |
| ReSTIR (DI, GI, PT) | S20 | method | papers; RTXDI SDK is NVIDIA licence | **NVIDIA US11315310, US11948246B2**; US12437371, US12361635, US12361633, US12299801 (assignee unconfirmed); no grant surfaced for the original 2020 DI algorithm | **yes: method claims** | **high** if built | do not build ReSTIR variants without attorney read; plain probe GI and importance sampling instead; or licence | lawyer |
| Radiance cascades, SDF/card tracing, screen probes | S20 | method | papers | not searched | unknown | low-med | own code; search | unscreened |
| Temporal upscale: FSR 2 / 3.1 | S23 (FSR first) | vendor SDK | MIT (SDK 1.x, FSR 3.1) | none found | no | low | vendor with MIT notice | screened |
| FSR 4 (ML) | S23 later | vendor binary | prebuilt signed DLLs with a separate redistribution licence, not read; reported accidental "MIT" source release (forum) | none found | yes (binary licence) | med | do not ship until the DLL licence is read | unscreened |
| DLSS / NGX | S23, deferred (vendor SDK ruling) | vendor SDK | NVIDIA RTX SDKs licence: object-code redistribution inside the app, notify NVIDIA before release, credit and NVIDIA marks, no copyleft mixing (older text seen) | NVIDIA families not searched | yes (EULA) | med | integrate only if the owner accepts notice and credit terms; read current licence | screened |
| XeSS | S23, deferred | vendor SDK | binaries under Intel Simplified Software Licence (unmodified, notice, no reverse engineering); headers MIT per third-party report | none found | yes (binary EULA) | low-med | read at adoption | screened |
| Frame generation, Reflex | S23 | vendor SDK | vendor terms | not searched | yes | unknown | out of first version | unscreened |
| TAA history handling, jitter | S23 | method | Karis 2014 | not searched | unknown | low | own code | unscreened |
| AgX, ACES, tone mapping | S23 | method / data | AgX MIT (believed); ACES reference transforms under AMPAS licence | not searched | yes if ACES transforms copied | low | own tone curve; do not copy ACES CTL unread | unscreened |
| Moment OIT, WBOIT | S22 | method | papers | not searched | unknown | low | own code | unscreened |
| Layered materials, GGX, LTC (Heitz) | S16 | method | papers; LTC reference code BSD-style | LTC lookup-table patents not checked | unknown | low-med | own code; search before shipping LTC | unscreened |
| Particle sim, flipbooks, sub-UV | S24 | method | generic | none found (S4) | unknown | low | own code | screened |
| SpeedTree, Megascans/Quixel, Substance, Houdini Engine | S25, S33, S49 interop | vendor SDK / content | per-title runtime licences; Megascans tied to Epic/Fab terms | not searched | yes (EULAs, content terms) | med | none adopted; open formats only; no Megascans in non-Epic engines unread | unscreened |
| DCC live link (Maya, Blender, UE) | S49 | protocol | per-vendor | n/a | yes: GPL for Blender code | low | own protocol; no Blender source | unscreened |
| Terrain heightfield layers, clipmaps | S27 | method | papers | not searched | unknown | low | own code | unscreened |

### F. Assets, textures, formats, import and export

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| ASTC | S17 cook, mobile | format | Khronos royalty-free for Khronos APIs; Arm astcenc Apache-2.0 | **ARM US9524535B2** (expiry est. 2032-05-04) and family US9058637, US9041723, US9524566, US9582845, US9626730, US8891886, US9177415 | **yes: own encoder or decoder** | med | astcenc unmodified (Apache grant s.3) or skip ASTC; desktop BC7 avoids it | lawyer |
| BC1 to BC5 | S17 cook | format | public | S3TC US5956431 expired 2017-10-02 | no | low | free | screened |
| BC7 / BC6H | S17 cook | format | Khronos spec | encoder-method filings Sony WO2025014616A2, US20200051285A1 | possibly for those encoders | low-med | permissive encoder (bc7enc, ISPC, DirectXTex); avoid filed mode-selection tricks | lawyer |
| Basis Universal / UASTC, KTX2 | optional interchange | format + library | Apache-2.0; KTX2 spec Khronos copyright | ASTC output inherits the ARM family; none from Binomial found | ASTC output yes | med | BC7 transcode targets only; or accept ASTC risk | lawyer |
| OpenEXR / tinyexr | HDR import, render output | format + library | BSD-3; DreamWorks DWA codec grant limited to the OpenEXR standard | none other found | no for stock codecs | low | keep notices; do not reimplement DWA outside the standard | screened |
| PNG (spng), DDS (DirectXTex MIT), OBJ, PLY, STL | import / export | format | public / permissive | none found | no | low | free | clear |
| glTF 2.0, cgltf | import, native route | format | Khronos royalty-free copyright licence; cgltf MIT | none found; reciprocal grants only for Members/Adopters | trademark "glTF" | low | descriptive use; consider free Adopter status | screened |
| FBX via Autodesk SDK | import | vendor SDK | Autodesk LSA: runtime redistribution only, mandatory notice, no copyleft mixing | none found | n/a | med (licence) | do not link the SDK | screened |
| FBX via ufbx / assimp | import | library | ufbx MIT or Unlicense (believed; verify on repo) | none found | format is proprietary, reverse-engineered | low-med | import only, never write FBX; glTF is native | lawyer |
| USD (OpenUSD) | S49, later | format + library | modified Apache-2.0 (Pixar) with patent clause | not searched | unknown | unknown | defer; screen before adoption | unscreened |
| MSDF text (msdfgen) | S42 | library | MIT core; extensions pull FreeType, libpng, TinyXML2 | none found | no | low | core only | screened |
| SDF text (Green 2007) | S42 | method | Valve SIGGRAPH 2007 | no Valve patent surfaced (S5) | no | low | free to use; prefer MSDF | screened |
| Slug text rendering | S42 option | library | commercial licence about USD 1,500/engineer (plan); reference shaders MIT | US10373352B1 dedicated to public domain 2026-03-17 (reported) | no | low | MIT reference shaders with credit, if used | screened |
| HarfBuzz, UAX bidi/line-break | S42/S52 shaping | library | HarfBuzz believed MIT | none | no | low | verify LICENSE when vendored | unscreened |
| ICU / CLDR | S52 localisation | library + data | Unicode License v3; UTS #35 spec text copyrighted; third-party bits in a full ICU build (time-zone data public domain) | none | spec text only | low | keep notice; audit third-party notices | screened |
| Fluent / MessageFormat 2 syntax | S52 | format | Fluent spec Apache-2.0 (believed); MF2 Unicode | none | no | low | own subset; verify spec licence | unscreened |
| xatlas, UVAtlas | UV unwrap | library | MIT | none found (S4) | no | low | use xatlas | screened |
| OpenTimelineIO, EDL (CMX 3600), FCPXML | sequencer export | format | Apache-2.0 / SMPTE / Apple XML | none found | CMX trademark; Apple doc terms unread | low | OTIO adapters or own writer | screened |
| Video output: ProRes | N | format | Apple ProRes licence and trademark; FFmpeg encoder unauthorised | Apple v RED US9245314B2 concerns ProRes RAW | **yes** | high | no ProRes encoder; EXR/PNG sequences only | screened |
| Video output: H.264 / HEVC | N | format | Via LA pool, encoder shipper pays | pool patents active | yes | med-high if bundled | image sequences, OS Media Foundation, or AV1/VP9 | lawyer |
| FFmpeg | spawn only | tool | LGPL/GPL by build | see codecs | GPL contamination if linked | med | user-supplied executable invoked as a process | screened |
| Third-party names in UI/docs (Blender, Houdini, Substance, Niagara, Unreal, Nanite) | UI, docs | trademark | third-party | n/a | yes | low | generic terms; nominative use only | screened |

### G. Animation, rigs, deformation, facial (S36)

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| Weighted Bezier, Hermite, slerp, swing-twist, dual quaternions, delta compression | S36 | method | maths | none found; decades of prior art | no | none | own code | clear |
| Analytic two-bone IK, CCD | S36 rig | method | academic | none found | no | low | own code | screened |
| **FABRIK** (Aristidou, Lasenby 2011) | S36 rig | method | paper | none found in two searches (S1, S5); Cambridge assignee not checked | no known | low | own code; Google Patents check on inventors | lawyer |
| **Jacobian full-body IK** | S36, if built | method | none | **US8965582B2 / EP2188685B1** Surrey (IKinema origin); likely active to about 2028+ | yes | med | avoid Jacobian-inverse FBIK until expiry, or per-limb FABRIK/CCD, or licence | lawyer |
| **Segmented full-body IK** | S36, if built | method | none | **US9959655B2** Autodesk (HumanIK), active to about 2036 | yes | med-high | per-limb solvers in rig graph; no sectioned creature solver | lawyer |
| **Hub / reference-skeleton retarget ("rig family")** | S36 RT_/RF_ | method | UE/Unity docs only | **US8797328B2 / US20120019517A1 / US20150145859A1** (Mixamo/Adobe), **US9536138B2** (Microsoft), **US12524943B2** (EA, granted 2026-01-13), **US20110292055A1** (Disney, grant not checked) | yes | med | design-around candidate: chain-pair direct retarget with per-pair mapping; else licence | lawyer |
| Auto-map by name (Humanoid-style) | S36 | method | Unity docs | none found | trademarks Avatar/Mecanim | low | own names ("Rig Family") | screened |
| Motion matching (plain pose search) | S36 blend-space samples | method | Clavet GDC 2016 | prior art; **EA US11562523B1, US11995754** (local bone phases), US20230310998A1 (phase manifold) | yes for phase variants | low plain / med phase | plain feature-vector search only | lawyer |
| **Spine** runtime / format | C2 2D skeleton | library + format | Spine Runtimes licence (editor licence needed; derivatives stay under it); "Spine" trademark | none found | yes if code or structures used | high with runtime; low-med own model | own 2D skeletal model and format; importer only after written confirmation | lawyer |
| DQS / blended DQS (Kavan) | S36 skinning | method | papers | plain: none found. **Disney US9613456B2** (scale non-compensating plus support joints, est. 2035); **SMPL US10395411B2 / US11017577B2** (Max-Planck, ~2036) | yes for those schemes | low plain / high scheme | plain LBS/DQS only | lawyer |
| Center-of-rotation skinning | S36 | method | paper | not searched | unknown | unknown | do not adopt until searched | unscreened |
| PSD / RBF pose drivers | S36 correctives | method | Lewis 2000 | core expired. **Magic Leap US10950024B2, US11328467, US11670032** (k-means pose clustering plus PCA reduction, ~2039-07); Sony US8358310B2 expired | yes for reduction | low plain / med-high reduction | artist-authored pose lists only; no clustering, no PCA | lawyer |
| Surface wrap / bind | S35 cloth proxy | method | Blender GPL (clean-room) | not searched in depth | clean-room | low-med | papers only; run wrap patent search | unscreened |
| ML deformers (Neural Morph, Neural Blend Shapes, VINECS) | S36 | method + weights | many research-only | not searched | yes | med | per-paper licence, own data | unscreened |
| Ziva-style muscle/flesh sim | DCC only | method | Ziva dead 2024, IP with Unity | about 7 Ziva patents, numbers not found | yes for any in-engine solver | low (import only) | import baked caches only | lawyer |
| Weta Animatomy | reference | method | paper public | **US20240169635A1, WO2022060230A1** (assignee unconfirmed) | yes | med if built | keep control layer abstract; no strain-curve system | lawyer |
| **MetaHuman DNA format** | rig interchange | format | DNA Calibration Licence: no distribution of the software, Unreal-only, terminable | none found | **yes: limits our own reader/writer** | high | do not read or write DNA in shipped code; own format; licence from Epic if wanted | lawyer |
| RigLogic runtime / OpenRigLogic | facial | library | MIT per S1 (UE 5.6+), DNA licence per S2: unresolved between screens | none found | clean-room if source read | med | design from whitepaper; resolve which licence governs | lawyer |
| NVIDIA Audio2Face-3D SDK and plugins | S36 facial optional | library | MIT; training framework Apache-2.0 | NVIDIA WO2024010484A1 family (US12614329B2, US20250061634A1, US20250029307A1), US12367628B2, US 2026/0278899 A1, US 2026/0360063 A1 | patents bind our own audio-to-face net | med | NVIDIA weights under their licence; no own audio-to-face network | lawyer |
| A2F-3D model weights (regression 2.3, diffusion 3.0) | S36 | data | NVIDIA Open Model License: redistributable with notice; guardrail and patent-suit termination, indemnity, unilateral change, Trustworthy AI terms | see row above | yes: licence binds | med | attorney reads the licence for a shipped product | lawyer |
| Audio2Emotion | S36 | model | custom: **use with Audio2Face only** | NVIDIA | yes | med | not standalone | screened |
| Claire dataset | training | data | **evaluation only** | n/a | yes | high in product | never train shipped models on it | screened |
| ARKit 52 names, FACS, viseme sets | S36 facial | data / trademark | Apple terms; FACS manual copyrighted; vendor viseme tables | none found | trademarks, table copyright | low | "52-shape alias set", descriptive names, own phoneme-viseme table | screened |
| CaptureLab retargeting (MHA-like) | S36 | method | MHA proprietary | **Disney US9245176B2, US9865072B2, US10019826B2, US11151767, US11836860** | yes | med-high | per-control gain/clamp/offset plus plain least squares; no facial layers or patch solver | lawyer |
| **Tear line / eye meniscus generation** | S36 | method | n/a | **Sony US9269185B2**, adj. exp. 2033-08-24, claim 1 general | yes | **high** if auto-generated | hand-authored meniscus mesh; or wait to 2033; or licence | lawyer |
| Faceware, MHA, Live Link | interop | vendor SDK | EULAs unreviewed | not searched | yes | unknown | generic CSV/curves only | unscreened |
| Eye saccade/blink/lid-follow | S36 | method | papers; SmartBody LGPL | none found | LGPL if code copied | low | papers only | screened |
| Finger IK, grip poses | S36 | method | generic | none found | product names | low | own design | screened |
| Mixamo animations | sample content | data | Adobe: commercial use ok, no raw redistribution | none | yes | low | not in a public repo as test data | screened |
| UE concepts (Control Rig, IK Rig, Sequencer, Deformer Graph) | UI, concept | clean-room | Epic EULA for source access | UE patents not searched | clean-room | low | public docs only; own names | screened |

### H. Networking, scripting, input, platform

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| QUIC (RFC 9000, 9221), HTTP/3 | S55 | protocol + library | IETF; msquic MIT (verified, Microsoft repo); quiche, ngtcp2 not read | IETF IPR disclosures not searched | yes if a declared patent | low-med | check IETF IPR page before choosing; vendor MIT stack | unscreened |
| TLS stack (SChannel, OpenSSL, BoringSSL) | S55 | library | OpenSSL Apache-2.0 (3.x, believed); BoringSSL ISC-style | none | no | low | choose at S55; encryption export classification applies to distribution | unscreened |
| Custom reliable UDP, snapshot delta compression, interest management | S55/S56 | method | own design | games-network patents may exist, not searched | unknown | low-med | search before S56 ships | unscreened |
| Steamworks, EOS, Discord, PlayFab, anti-cheat | platform services | vendor SDK | per-vendor EULAs, store agreements | n/a | yes | unknown | not adopted; read platform terms per store | unscreened |
| Agones, Kubernetes | S58 | tool | Apache-2.0 (believed) | Apache grant | no | none | keep NOTICE | unscreened |
| SDL3 gamepad mappings (gamecontrollerdb) | S39 | data | believed zlib | none | no | low | verify database licence | unscreened |
| Console SDKs (PlayStation, Xbox GDK, Switch) | not in plan | NDA SDK | platform NDA | n/a | yes | n/a | outside scope | unscreened |
| Scripting runtimes (Lua, AngelScript, Wren, WASM, .NET) | S47, S50, S60 | library | permissive, believed | not searched | no | low | none chosen; check when picked | unscreened |
| LLVM ORC JIT | S60 | library | Apache-2.0 WITH LLVM-exception | Apache grant | no | none | keep NOTICE | clear |
| Hash functions (xxHash, Murmur, SHA-256, BLAKE3) | S41 | library | permissive, believed | none | no | none | keep notice | unscreened |
| Installers (WiX, MSIX), delta patching (bsdiff, xdelta), code signing | S53 | tool | WiX MS-RL (file-level copyleft), others permissive, believed | none | MS-RL on WiX files only | low | verify per tool | unscreened |
| SteamPipe layout rules | S53 | doc | Steamworks SDK terms | n/a | yes | low | docs reading only | unscreened |

### I. Editor tools and UI

| item | where used | kind | licence | patent status | own impl. restricted? | risk | safe path / decision | status |
|---|---|---|---|---|---|---|---|---|
| Voxel remesh, sculpt brushes, dyntopo | editor mesh tools | method | Blender GPL (clean-room) | not specifically searched | clean-room | low | papers and docs, no Blender source | screened |
| Ecology scatter (Far Cry 5, Horizon, Bradbury 2015) | S33 | method | talks, no code | none surfaced | unknown | low | own code; prior-art file | screened |
| Behaviour trees, state machines, material graph codegen | S47, NPC | method | generic | none found | no | low | avoid UE "Behavior Tree" naming | screened |
| Vector canvas: Loop-Blinn, Vello, Skia, ThorVG, Blend2D, RmlUi, Yoga | S42, S43 | method + library | papers; libraries believed permissive, none read | Loop-Blinn Microsoft patent not searched | unknown | low | design references only in the plan; verify at adoption | unscreened |
| Dear ImGui | editor debug UI | library | believed MIT; not in `vendor/` | none | no | none | verify if adopted | unscreened |
| Flame graph, Gantt, mixer, profiler UI layouts | S04, S38 | UI | not code | none known | trade dress minimal | low | generic patterns, own icons | screened |
| RGP / SQTT / rocprof decoder / VK_AMD_gpa / GPUPerfAPI | profiler | format + library | MIT headers and decoder source (pin commit); GPUPerfAPI MIT; AMD driver EULA unread | none found | OpenRGP clean-room risk | low-med | read MIT headers and Mesa only; never OpenRGP | screened |
| Nsight, Intel GPA | hand-off | tool | proprietary | n/a | names | low | launch only | screened |

## Counts

183 rows: clear 29, screened 64, unscreened 55, lawyer 35 (counted 2026-12-04).

## Lawyer batch (freedom-to-operate review)

One consolidated list for a patent attorney. Each item: what we want, the documents, the design-around candidate to test. Priority is the author's judgement.

### Priority 1: product-defining, likely to block a feature

1. **XPBD and position-level solvers (S35, S34).** NVIDIA US11270041B2 (granted 2022-03-08, claims match the XPBD update), US9589383B2, US9613449B2, US20150161810A1. Does a compliance-based position solver without the total-multiplier update, or Jolt's own soft body, avoid the claims; is plain PBD safe; expiry dates.
2. **ReSTIR family (S20).** NVIDIA US11315310, US11948246B2, US12437371, US12361635, US12361633, US12299801 (last four: assignee to confirm). Scope against reservoir-resampling GI; are importance-resampling variants outside.
3. **Epic virtual geometry and virtual shadow maps (S18, S19).** Assignee search Epic Games; inventors Karis, Stubbe, Wihlidal, Scheidecker; keywords cluster hierarchy, LOD DAG, virtual shadow, page cache. Nothing surfaced; this needs the real database.
4. **Mesh shaders (S15, S18).** NVIDIA US10600229B2, US10909739; US10963985B2, US12169898B1, US12165251 (assignees to confirm). Does using the vendor `VK_EXT_mesh_shader` extension expose us; is the compute fallback a sufficient design-around.
5. **Hub-retarget claims (S36).** Mixamo/Adobe US8797328B2 family (US20120019517A1, US20150145859A1), Microsoft US9536138B2, EA US12524943B2, Disney US20110292055A1. Test the chain-pair direct-retarget design-around.
6. **Full-body IK (S36).** Surrey US8965582B2 / EP2188685B1 (Jacobian), Autodesk US9959655B2 (segmented). Also check FABRIK (Aristidou, Lasenby, Cambridge) and CCD for any grant, and XPBD-style IK.
7. **ARM ASTC grant scope (S17).** US9524535B2 and family US9058637, US9041723, US9524566, US9582845, US9626730, US8891886, US9177415. Does the Arm astcenc Apache-2.0 patent grant cover a shipped game; is our own decoder safe; or drop ASTC (also Basis/UASTC to ASTC).
8. **Sony meniscus US9269185B2.** Adjusted expiry 2033-08-24, general claim 1. Design-around: hand-authored mesh.

### Priority 2: codec, model and data licences

9. **Opus disclosures.** Huawei #1712/#1741, Qualcomm #1520 RAND; reported Vectis pool.
10. **AAC.** Via LA pool: does OS-decoder use cover redistribution; licence for tooling.
11. **H.264 / HEVC / ProRes**, only if an encoder is ever bundled.
12. **BC7 encoders.** Sony WO2025014616A2, US20200051285A1.
13. **NVIDIA Open Model License** for A2F-3D weights; patent grant against NVIDIA's audio-to-face families (WO2024010484A1 family, US12367628B2, US 2026/0278899 A1, US 2026/0360063 A1); Audio2Emotion field-of-use.
14. **MetaHuman DNA licence**, including a user-run importer; and which licence governs RigLogic (S1 says MIT, S2 says DNA licence).
15. **Gaussian splatting.** Inria/MPII research-only licence on reference code; whether any patent exists; permissive reimplementations.
16. **ML denoise / declip** weights (DeepFilterNet, RNNoise models, Maxine).

### Priority 3: deformation, facial, audio and tooling method patents

17. **Disney facial retarget and DQS.** US9245176B2, US9865072B2, US10019826B2, US11151767, US11836860 against CaptureLab; US9613456B2 and SMPL US10395411B2 / US11017577B2 against skinning.
18. **Magic Leap PSD reduction.** US10950024B2, US11328467, US11670032 against the corrective editor.
19. **Weta Animatomy.** US20240169635A1, WO2022060230A1 (assignee and status).
20. **Ziva patents** (numbers and assignee) before any in-engine tissue solver.
21. **Motion matching.** EA US11562523B1, US11995754, US20230310998A1 against pose-search blend spaces.
22. **Spine.** Is an independent importer or Spine-inspired format covered by the runtime/editor licences; trademark.
23. **HOA compression** Qualcomm US9883312B2, Dolby/Technicolor; spatial-audio families (Dolby, Qualcomm, Sony) if the spatializer goes beyond plain HRIR convolution.
24. **DDGI continuations.** NVIDIA US20210012562A1 abandoned; the related "ray traced irradiance field probes with visibility" application and any continuation.
25. **Structured merge** claim-level search (S51).

### Priority 4: licence and trademark checks

26. FBX format and ufbx licence confirmation; Autodesk assertion over FBX.
27. Nominative use of third-party names (ARKit, MetaHuman, FACS, Unreal, Nanite, Wwise, FMOD, Dolby, Atmos, Spine, glTF, Vulkan, Khronos).
28. Khronos Adopter programme for glTF and KTX2.
29. Trademark clearance for our own names ("micropoly", "ASL", "Rig Family").
30. Third-party sub-licences inside vendored libs (assimp contrib, ICU full build, Steam Audio dependencies).
31. Unchecked everywhere: non-US families (EP, CN, JP) for every number above; term adjustments and terminal disclaimers; maintenance-fee status; all claim text.

## Unscreened (never guess)

No lookup was done for: gli, libuuid and tinyexr licence files; zstd, libdeflate, GDeflate, nvCOMP; MessagePack; Perforce and Plastic; Crashpad and crash-upload services; Live++ and RuntimeCompiledC++; CI services; miniaudio, SoLoud and Embree licence text; Project Acoustics binaries; SOFA/AES69 terms; Havok, PhysX, NvCloth, Chaos; hierarchical pathfinding; Tessendorf and Gerstner; sky models; simplex noise patent expiry; shadow variants; VMA, DXC, SPIRV-Cross; radiance cascades and card tracing; FSR 4 DLL licence; current DLSS and XeSS text; frame generation; TAA; tone mapping and ACES; OIT; LTC; SpeedTree, Megascans, Substance, Houdini; DCC live link; USD; HarfBuzz; Fluent; vector-canvas libraries; Dear ImGui; QUIC IETF disclosures; TLS stack and export control; replication patents; Steamworks, EOS, anti-cheat; console SDKs; scripting runtimes; hash libraries; installers and delta tools; center-of-rotation skinning; surface wrap; ML deformer papers; Faceware and MHA SDKs; and every plan item not named here. The plan has 64 systems; this register follows technologies found by name search over topic, research and work pages, not a line-by-line read.

## How to maintain

1. **Every research pass and every work package adds rows here before its design is accepted.** New technology, library, format, data set, model, SDK, algorithm named after a paper or vendor, or third-party name in UI. Put the row in the matching section, copy the column set, set status honestly. "unscreened" is a valid status; guessing is not.
2. **Screening minimum for a new row:** licence text read (not a summary); one patent search by method keywords and likely assignees; if a patent number appears, record number, assignee, priority date and status; answer the own-implementation question with the three safe paths (expired, named design-around, licence).
3. **A vendored dependency** needs its licence file path and a row in section A in the same PR that adds it to `vendor/`. Check bundled sub-licences. No copyleft (GPL, LGPL, AGPL, CC BY-SA, non-commercial) in shipped code.
4. **Models and data:** weights, training data and sample content get their own row (kind = data); research-only and evaluation-only material stays out of the shipped product.
5. **The reviewer lens** (`/review-branch` drift or security lens) checks every new dependency, format, SDK and model in a diff against this register. A new dependency with no row is a finding; a row marked lawyer or high blocks merge of that feature until the owner decides.
6. **The lawyer batch is edited, not appended blindly:** when a row becomes `lawyer`, add or update the numbered item; when the attorney answers, record date and outcome in the row and change the status to clear or screened.
7. **Refresh:** re-check patent status and expiry for every number older than six months; re-check vendor licences when a vendored library is upgraded.
8. **Recount** the Counts section with `grep -c '| clear |$' legal-register.md` (likewise `screened`, `unscreened`, `lawyer`).
