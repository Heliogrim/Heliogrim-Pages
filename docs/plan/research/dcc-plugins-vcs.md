# Research: DCC Live Link, Plugins and VCS

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/dcc-plugins-vcs.md) and [work packages](../work/dcc-plugins-vcs.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W49.1 to W49.4 (import pipeline, glTF, FBX via ufbx, Blender live link), W50.1/W50.2 (source-package plugins), W51.1/W51.2 (Git plus LFS provider). W50.3 (binary C-ABI tier) is closed by Q50.1 and only touched where the evidence is cheap. Reused, not refetched: Git LFS pointer spec, Unreal Interchange, glTF coverage and FBX SDK vs ufbx in [tooling](../sources/research-tooling.md) and [simulation](../sources/research-simulation.md). Skipped: Maya/Max/Houdini bridges (SDKs and Houdini Engine are proprietary/paid, outside the no-licensed-software rule; nothing opened), Perforce (Q51.1), Omniverse and other licensed live-sync products.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| FBX import | ufbx | assimp FBX reader (only while migrating) | | Autodesk FBX SDK |
| glTF import | fastgltf (own translator on top) | cgltf | KHR_materials_openpbr when registry adds it | tinygltf-style DOM loaders (not evaluated) |
| Material interchange | glTF KHR_materials_* set as the import target | MaterialX as editor-side material description | OpenPBR Surface; MaterialX shader generation | MaterialX runtime codegen for Vulkan (no evidence) |
| DCC live link | Blender add-on over local socket; glTF exporter for save-driven reimport | Python handler `save_post`/depsgraph for push | OpenUSD layers as collaboration format; Hydra delegate | Maya/Max/Houdini bridges (licensed SDKs) |
| Plugin architecture | Source package + descriptor + CMake package export; versioned minimum/maximum compat fields | Unreal-style module types and load phases; `reloadable` flag later | Binary C-ABI tier (Godot-style entry symbol) | Binary-distributed plugins in v1 |
| VCS large binaries | Git + LFS with locking API; sparse-checkout cone mode as documentation | Partial clone `blob:none` for CI and artists; Scalar for big repos | Large object promisors; VFS for Git | Treeless clones for daily work; non-cone sparse |

## Import pipelines  (Serves: W49.1, W49.2, W49.3, Q49.1)

- ufbx: single-file C99/C++11, MIT or Unlicense. Reads binary and ASCII FBX from version 3000, meshes, skinning, blend shapes, animation curve evaluation and layer blending, cameras, lights, unified PBR material from vendor materials, OBJ; triangulation and index generation compile-out. Stated goal is feature parity with the FBX SDK. Robustness evidence: 592 tests, AFL fuzzing, 4.7 GB public plus 33.6 GB private corpus, about 95% branch coverage, bit-exact across Windows, macOS, Linux, WASI. README makes no speed claim and no adoption claim: speed vs assimp is unmeasured here. Pre-1.0 minors may break the API; pin a version.
- fastgltf: MIT, C++20 (v0.9.x for C++17; can be a C++20 named module, matching the repo's module rule), simdjson and simdutf embedded (MIT). Claims the entire glTF 2.0 spec incl. many extensions; README gives no benchmark numbers (points to its docs), exceptions policy unstated. Use tagged releases, not `main`.
- cgltf: MIT, C99 single header, no dependencies beyond jsmn embedded; parses .gltf/.glb, meshes, skins, animations, cameras, morph targets, plus extensions: lights_punctual, texture_transform, basisu, meshopt, Draco (needs external decoder), many KHR_materials_*. Does not auto-load external buffers/images; the caller does. Used by bgfx, Filament, gltfpack, raylib.
- Ratified glTF extensions relevant to material fidelity (registry read): anisotropy, clearcoat, dispersion, emissive_strength, ior, iridescence, retroreflection, sheen, specular, transmission, unlit, variants, volume; plus draco, meshopt, quantization, basisu, texture_transform, webp, animation_pointer. `KHR_materials_diffuse_transmission` is Release Candidate, `KHR_materials_subsurface` Initial Draft, pbrSpecularGlossiness archived. No OpenPBR extension in the registry.
- Blender's official glTF exporter/importer (Apache-2.0) ships inside Blender 2.80+ and is CI-validated with the glTF Validator and round-trip tests: a save-then-reimport path needs no custom exporter.
- MaterialX (Apache-2.0, C++17, CMake; Python bindings) is a material/look-dev interchange standard; the repo page names GLSL generation only, nothing on Vulkan GLSL, glTF mapping or OpenPBR. OpenPBR Surface (Apache-2.0, ASWF) is a spec plus a MaterialX reference implementation, no tagged release, no glTF mention on its page. Both stay editor-side data at most; the runtime gets cooked materials (Q49.1 addendum).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| ufbx README [1] | 2020-, GitHub (MIT/Unlicense) | full | **Should** | Matches Q49.1; fuzzed, safe on malformed files, one TU; benchmark against assimp in a spike |
| fastgltf README [2] | 2021-, GitHub (MIT) | full | **Should** | C++20 and module-ready, full spec; no numbers seen, so spike on real assets |
| cgltf README [3] | 2018-, GitHub (MIT) | full | **Can** | Simpler C fallback; manual buffer loading, fewer typed helpers |
| glTF extension registry [4] | Khronos, ongoing | full | **Should** | Defines the PBR feature set the translator can promise |
| glTF-Blender-IO [5] | Khronos, ongoing (Apache-2.0) | full | **Should** | Official, validated exporter; basis of save-driven reimport |
| MaterialX repo [6] | ASWF (Apache-2.0) | abstract | **Revisit** | Trigger: material authoring/node-graph chunk needs a DCC-neutral graph |
| OpenPBR repo [7] | ASWF (Apache-2.0) | abstract | **Revisit** | Trigger: a glTF extension or DCC export gains it; no release yet |
| Autodesk FBX SDK (named in [simulation](../sources/research-simulation.md)) | vendor | listed | **Ignore** | Q49.1 ruling, proprietary |

## DCC live link and OpenUSD  (Serves: W49.4)

- No source opened shows a shipped, open Blender-to-engine live-link protocol; the design inference already in the topic page (local socket from a Python add-on, watcher with debounce, GUID-preserving reimport) stays unverified here. Blender's `bpy.app.handlers` page returned 403, so `save_post` semantics are `listed` (taken from the topic page).
- OpenUSD: layers stack into LayerStacks (SubLayers), references, payloads (deferred load), variant sets, inherits/specializes, strength order resolves uniformly; multiple artists work in separate layer files and the ordering lives in the files; non-destructive overrides and deactivation. Limit stated by Pixar: overrides bind by namespace path, not GUID, so a renamed namespace makes higher-layer overrides "fall off". That conflicts directly with Heliogrim's GUID identity.
- Hydra: scene delegates link to render delegates (Storm: OpenGL, Vulkan and Metal; Embree example; HdPrman). A Hydra render delegate is a large integration against an existing renderer, not the same problem as a visibility-buffer engine.
- Licence: OpenUSD is the Tomorrow Open Source Technology License 1.0, Apache-2.0 with only the trademark clause (section 6) changed (affiliates covered; the "describe origin" allowance dropped). Permissive for vendoring in practice, but a non-standard text: ask-worthy under the owner rule. Bundled third-party parts carry their own licences, including the JSON License (excludable by dropping `bin/jsonchecker/`).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| OpenUSD composition intro [8] | Pixar, docs | full | **Revisit** | Trigger: collaborative scene layering chunk (S46/world authoring); GUID-vs-path override gap must be solved first |
| OpenUSD Hydra intro [8] | same page | full | **Ignore** | A render-delegate integration is out of scope for a bespoke renderer |
| OpenUSD LICENSE.txt [9] | GitHub | full | **Revisit** | Needs owner OK (modified Apache); heavy dependency footprint unverified |
| Houdini Engine, Maya/Max SDKs | vendor | listed | **Ignore** | Licensed/paid; owner rule |

## Plugin architecture for source packages  (Serves: W50.1, W50.2; W50.3 closed)

- Unreal: JSON `.uplugin` (only `FileVersion` required; modules with type Runtime, RuntimeNoCommandlet, Developer, Editor, EditorNoCommandlet, Program; Developer never loads in shipping); plugin folders `Source/`, `Content/` (needs `CanContainContent`), `Config/`, `Resources/`; a plugin with `Source` and `.Build.cs` is added to project files and compiled with the game by the build tool. Dependencies point only to the same or higher level. Config files are not packaged automatically. This is the shipped precedent for "source package built locally": it matches Q50.1 closely. `EngineVersion` semantics were not on the page (listed only).
- Godot GDExtension: shared library loaded through a `.gdextension` file with `entry_symbol`, `compatibility_minimum` (4.1+), `compatibility_maximum` (4.3+), per-platform library paths, `reloadable` (default false, godot-cpp, 4.2+, reloads when the editor regains focus). godot-cpp (MIT) versions separately since 10.x; extensions built for an older Godot run on newer minors, not backwards. That is a binary-ABI model: not the Q50.1 model, but the compat-min/max fields are a cheap pattern for a source-package descriptor (min/max engine version checked before build).
- CMake package export: `install(EXPORT)` with a namespace gives imported targets carrying include dirs and definitions; a `Config.cmake` plus `ConfigVersion.cmake` (`write_basic_package_version_file`, e.g. `AnyNewerVersion`/same-major policies) lets a plugin `find_package(Heliogrim)` against an installed engine; `find_dependency` forwards public dependencies; no absolute paths (use `$<INSTALL_INTERFACE:...>`); `COMPATIBLE_INTERFACE_STRING` can reject mixed major versions at configure time. This is the mechanism for the SDK of S53 and for rejecting version mismatch with a diagnostic at configure time.
- Gap: a source package compiled by the user means every plugin must build with the engine's exact clang-cl and flags, and engine modules (named C++ modules, `import std;`) must be consumable from an installed prefix. Whether CMake's module BMI install/export works for this setup was not checked (spike).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Unreal plugins docs [10] | Epic, docs | full | **Should** | Descriptor, module types, source plugins compiled with the project; closest to Q50.1 |
| CMake packages manual [11] | Kitware, docs (BSD-3) | full | **Should** | Standard export/version/compat mechanism for an installed engine SDK |
| GDExtension `.gdextension` fields [12] | Godot docs via search result, godot-cpp [13] (MIT) | abstract (docs fetch 404; fields confirmed in search summary plus godot-cpp README) | **Can** | `compatibility_minimum/maximum` as descriptor fields; `reloadable` later |
| GDExtension C ABI entry symbol model [12] | same | abstract | **Revisit** | Trigger: reopening Q50.1 for closed-source plugins |
| Unreal Interchange (see [simulation](../sources/research-simulation.md)) | Epic | abstract (reused) | **Can** | Translator/pipeline/factory layout for W49.1 |

## Large binaries under Git  (Serves: W51.1, W51.2)

- Git LFS locking API v2.0+ (spec read): `POST /locks` (create, 201 or 409 with the clashing lock), `GET /locks` (filter path/id/refspec, cursor pagination), `POST /locks/verify` (splits `ours`/`theirs`; push halts on files locked by others), `POST /locks/:id/unlock` (`force` for others' locks). Locks are exclusive per user; the server may return 404 if locking is unsupported, which does not block pushes. Single-branch semantics only (`ref` used for auth). Implication: `GitLfsProvider::lock` maps one-to-one; lock state is server-side, so the provider needs network and an LFS server that implements locking.
- LFS limits seen: GitHub per-file cap 2 GB (Free/Pro), 4 GB (Team), 5 GB (Enterprise Cloud); quota not on the page; LFS unsupported in template repositories; `git lfs migrate` needed for existing history. Git LFS home states v3.8.1 as a security release.
- Partial clone (GitHub blog): `blob:none` fetches all commits and trees, blobs on demand incl. checkout; helps repos large because of big blobs; `tree:0` strongly discouraged for daily work (tree refetch cost, bad with submodules). github.com supports only these two filters. The article reports no measurements.
- Sparse checkout (git docs): cone mode is the default and recommended; non-cone is deprecated (O(N*M) pattern matches); sparse index only works in cone mode and is experimental.
- Scalar (microsoft/git, MIT): partial clone, sparse-checkout, fsmonitor, background maintenance (prefetch, commit-graph, multi-pack-index, incremental repack); now a thin shell around core Git, the old .NET Scalar replaced. VFS for Git: Windows-only, needs the `microsoft/git` fork and a GVFS-protocol server such as Azure DevOps, Microsoft recommends Scalar for new deployments.
- Scale evidence: Windows repo in 2017: about 3.5 M files, about 300 GB, about 4,000 engineers, 8,421 pushes/day; vanilla Git commands took 30 minutes up to hours; with GVFS most commands under 20 s, clone p80 127 s (Redmond), nearly 25 min from North Carolina without a proxy, 70 s with one. Vendor-reported, 2017, a code monorepo of small files, not a game-asset repo with huge blobs: non-transferable to LFS throughput, but shows the problem class is file count, not blob size.
- Large object promisors (microsoft/git design doc): a plan for separate promisor remotes holding large blobs in object storage as a server-side alternative to LFS; mostly unimplemented (only `remote-object-info` work). Not usable now.
- The owner's ruling splits state: in-house asset index and derived cache live outside VCS, so only sources and sidecars are versioned; this shrinks what LFS and partial clone must carry.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| Git LFS locking API [14] | git-lfs docs | full | **Should** | Exact protocol for `lock/unlock/verify`; known limits listed |
| Git LFS spec/home (reused from [tooling](../sources/research-tooling.md), [15]) | git-lfs | full (spec) / abstract (home) | **Should** | Pointer format already matches S41 content addressing |
| GitHub LFS limits [16] | GitHub docs | full | **Can** | Per-file caps matter if hosting on GitHub; check quota separately |
| Partial clone blog [17] | GitHub Blog, 2020 | full | **Can** | `blob:none` for CI and artists; no numbers; avoid `tree:0` |
| git-sparse-checkout [18] | git-scm docs | full | **Should** | Cone mode is the only supported mode to document |
| Scalar [19] | Microsoft, MIT | abstract | **Can** | Opt-in for large checkouts; now plain Git features |
| VFS for Git [20] | Microsoft, MIT | abstract | **Ignore** | Superseded by Scalar; Windows-only, special server |
| Largest Git repo on the planet [21] | Harry, Microsoft DevBlogs, 2017 | full (text; charts unreadable) | **Can** | Only scale datapoint; vendor-reported code monorepo |
| Large object promisors [22] | microsoft/git design doc | abstract | **Revisit** | Trigger: implemented in released Git plus a hosting server |

## Tension with rulings

None. Q49.1 (ufbx only), Q50.1 (source packages, no binary ABI), Q51.1 (no Perforce) are consistent with evidence. One caution for W50.1: the OpenUSD note about path-bound overrides is a tension with GUID identity only if USD is adopted later.

## Gaps

- No open source of a shipped Blender-to-engine live link; Blender handler docs (403) and Blender USD manual (403) unread. Needs a spike: `save_post` latency, glTF exporter output stability across saves (GUID mapping needs stable node/mesh names).
- ufbx vs assimp FBX and fastgltf vs cgltf speed, memory and animation fidelity are unmeasured; the sources make no claims.
- Source-package build: whether the engine's C++ modules can be exported and consumed via an installed CMake package with clang-cl (BMI/module install support) is unverified; Godot's `.gdextension` page and Unreal `EngineVersion` semantics were not read directly.
- LFS at game-asset scale (hosting quota, locking server behaviour, partial clone with LFS interplay) has no measured source; GitHub LFS quotas not read.
- MaterialX/OpenPBR to Vulkan: no generator evidence opened; OpenUSD dependency footprint unverified.

## Sources

1. ufbx. https://github.com/ufbx/ufbx (MIT or Unlicense)
2. fastgltf. https://github.com/spnda/fastgltf (MIT; simdjson/simdutf MIT)
3. cgltf. https://github.com/jkuhlmann/cgltf (MIT)
4. Khronos. glTF 2.0 extension registry. https://github.com/KhronosGroup/glTF/blob/main/extensions/README.md
5. Khronos. glTF-Blender-IO. https://github.com/KhronosGroup/glTF-Blender-IO (Apache-2.0)
6. ASWF. MaterialX. https://github.com/AcademySoftwareFoundation/MaterialX (Apache-2.0)
7. ASWF. OpenPBR Surface. https://github.com/AcademySoftwareFoundation/OpenPBR (Apache-2.0)
8. Pixar. OpenUSD introduction (layers, composition, Hydra). https://openusd.org/release/intro.html
9. Pixar. OpenUSD LICENSE.txt (Tomorrow Open Source Technology License 1.0). https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/dev/LICENSE.txt
10. Epic Games. Plugins in Unreal Engine. https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine
11. Kitware. cmake-packages(7). https://cmake.org/cmake/help/latest/manual/cmake-packages.7.html
12. Godot. The .gdextension file. https://docs.godotengine.org/en/latest/engine_details/engine_api/gdextension/gdextension_file.html (page itself not opened; fields from search summary)
13. godot-cpp. https://github.com/godotengine/godot-cpp (MIT)
14. Git LFS. File locking API. https://github.com/git-lfs/git-lfs/blob/main/docs/api/locking.md
15. Git LFS. https://git-lfs.com/ and spec (see tooling report)
16. GitHub Docs. About Git LFS. https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage
17. GitHub Blog. Get up to speed with partial clone and shallow clone. https://github.blog/open-source/git/get-up-to-speed-with-partial-clone-and-shallow-clone/
18. Git. git-sparse-checkout. https://git-scm.com/docs/git-sparse-checkout
19. Microsoft. Scalar. https://github.com/microsoft/scalar (MIT)
20. Microsoft. VFS for Git. https://github.com/microsoft/VFSForGit (MIT)
21. Brian Harry. The largest Git repo on the planet. https://devblogs.microsoft.com/bharry/the-largest-git-repo-on-the-planet/
22. microsoft/git. Large object promisors design. https://github.com/microsoft/git/blob/HEAD/Documentation/technical/large-object-promisors.adoc
