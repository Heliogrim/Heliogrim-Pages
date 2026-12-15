# Import Pipeline (Design)

**Status**: W49.1, written 2026-12-05, **accepted 2026-12-05**. Owner calls 1 to 11 ruled on 2026-12-05 (section 17). Work chunk [W49.1](work.md) (issue [#129](https://github.com/Heliogrim/Heliogrim-Engine/issues/129); folds in [#146](https://github.com/Heliogrim/Heliogrim-Engine/issues/146), [#149](https://github.com/Heliogrim/Heliogrim-Engine/issues/149), [#315](https://github.com/Heliogrim/Heliogrim-Engine/issues/315), [#362](https://github.com/Heliogrim/Heliogrim-Engine/issues/362)). Code read on `master` `f4ed2f8db` with `clice` and targeted reads.

This page is the backend of the accepted import and reimport UI ([editor UI design](../editor-ui/editor-ui-design.md) sections 7 and 11, mockups `import-v4.html` and `reimport-v2.html`). It calls the texture writer that W03.7 builds ([texture storage design](../storage-streaming/texture-storage-design.md), plan `2026-12-03-texture-import-format.md`) and does not redesign it.

Markers: **Decided** = owner ruling (quoted or referenced). **Proposal** = this design's call, open to correction. **Owner call** = section 17. **Builder's call** = section 18.

## 1. Intent

An artist saves in Blender and the asset in the editor updates, with the same identity, the same material assignments and the same import settings it had before. A team clones the project on another machine and every imported asset still knows where its source is. A shipping build never parses an FBX.

Today none of that holds (section 4). This design replaces the internals of `AutoImportAction` with a translator, pipeline, factory model. Every importer writes our own processed content into the asset's package. A per-source import record keeps settings, the part-to-GUID map and user overrides, so a reimport replaces content and nothing else.

## 2. Goals, non-goals, anti-goals

**Goals**

- One import path for every format: `Translator` → `NeutralScene` → ordered `ImportStep`s → `AssetFactory` → one package commit.
- Stable identity: a reimport keeps every asset GUID, the import settings and the user overrides.
- Processed content in the asset's package. No format library on any load or runtime path (Q49.1 addendum, call 2).
- Manual reimport first (W49.2). Watcher-driven reimport joins when W46.2 provides the watcher.
- Live GPU content replaced in place on reimport (call 4), which also fixes #315.
- Fix #146, #149 and #362 as part of the new path.
- An audited exit for assimp (call 8).
- Audio import (owner, 2026-12-07). Its import menu follows the model import; the UI is not designed yet, and no audio translator is designed here.

**Non-goals (this chunk)**

- Scene, prefab or level hierarchies built from a glTF node tree. The `NeutralScene` keeps the hierarchy and the seam is named (section 15). W01.7 is not needed for asset references, which resolve by GUID inline (call 9 of W01.7).
- The cooked runtime formats (W53.1), the micropoly cluster format (W18.1) and the animation runtime formats (W36.1). This page states what import writes and where those designs take over (section 11).
- The live link (W49.4), USD, and DCC-side physics setups (#129 "left for later").

**Anti-goals**

- A source change that silently changes or breaks an asset. Every content change goes through an import.
- An import that leaves a half-registered asset, or a crash or debugger break on bad input (#149, #362).
- Overwriting a source file. The only exception is "Import and delete source", which removes the source, never rewrites it (editor-tools decision 6).

## 3. Constraints (rulings, as written)

- **Q49.1**: FBX through ufbx only, no Autodesk SDK. glTF is the primary interchange format. Audit assimp's formats and drop it by default, unless a needed format has no other path. OBJ gets its own translator (W49.3). Format libraries are editor-only; the runtime never links them.
- **Import UI** (accepted 2026-11-29/30): one-asset files join the group form; containers go to the per-file queue with "Import all remaining". The first disk-change reimport shows the auto-reimport confirmation with "Don't show again"; it is suppressed only for complete changes, and a dialog shows again when parts are added, removed or refactored (section 12.3). Import settings are stored with the asset; "Import settings…" reopens the prefilled form. Reimport consent modal with the setting Ask | Reimport | Mark outdated (risky cases always ask). Soft "outdated" badge where we store our own processed content; hard "needs reimport" for metadata-only assets that stream from an external container (superseded 2026-12-06: "outdated" only, UI 11.3). OBJ: manual axis and unit, remembered per folder. Naming rules at project scope. The asset browser refreshes as soon as an asset exists.
- **Editor-tools decision 6**: replayable edits live in a layer stored with the asset; non-replayable edits (mesh topology) need a copy; source files are never overwritten; plus "Import and delete source".
- **Textures** (W03.7, accepted): raw tiles, LZ4HC 9, chunked archive inside the asset's package, one package per source file until W03.10. Mips at import (linear-space box filter). RGB expanded to RGBA. Plain BCn KTX stays BCn; supercompressed KTX is refused. No legacy read path or batch reimport (section 16).
- **Integrity**: no repeated crc checks on reads. Verify at boundaries.
- **Unknown data** (Q01.4): a record or archive the reader does not understand loads, and its save is refused (`CommitError::eRefused`, SER0013 `save-refused`).
- **Commit failures are values**; failed saves keep assets dirty and never crash.
- **References** resolve by asset GUID inline (W01.7 call 9).

## 4. Today on master

| Area | What the code does | Where |
|---|---|---|
| Trigger | The user import copies the source into the project import folder, then runs `AutoImportAction`. Boot indexing runs `auto_import` too. | `Editor.Assets.Actions/UnknownImport.cpp:93-109`, `Editor.Boot/Boot/AssetInit.cpp:789` |
| Routing | By extension only, through three hard-coded lists (image, model, font). A folder import takes the first image or model and stops (`break`). | `AutoImportAction.cpp:159, 210-351` |
| Store | One `<source>.imp` package per source file. Fails if it already exists. Four copies of one `autoStoreX` body; the archive kind is hard-coded per type (#146). The registry insert runs after the package is written and its result is ignored. `undo` is `todo_panic`. | `AutoImportAction.cpp:112-118, 292, 345, 455-667` |
| Meshes | assimp in **runtime** bundles. Import parses the file once to count vertices; every load parses it again from the absolute source path. `PreTransformVertices` flattens all meshes into one buffer and drops skins and animations. Materials are empty GUIDs. Face indices are not checked (#362). | `Engine.Graphics/Importer/FbxImporter.cpp:42-140`, `Engine.Graphics.Loader/Geometry/StaticGeometryTransformer.cpp:51-307` |
| Textures | Only `KtxImporter` (gli) is registered. PNG, JPEG, EXR and HDR are routed but likely have no importer (unverified). Decoders run at load time. | `Engine.Graphics.IO/Io.cpp:112-120`, `Editor.Graphics.Loader/Texture/Transformer/` |
| Identity | `generate_asset_guid` is random, so a second import makes a new asset. | `Engine.Assets/AssetGuid.cpp:18-24` |
| Sources | `Vector<fs::Url> sources` holds an absolute path (TODO "remap"). No import settings are stored anywhere. | `StaticGeometry.hpp:40`, `ImageAsset.hpp:37`, `KtxImporter.cpp:168` |
| Registry | `insertOrFail` returns `IndexFailure` (guid), `IndexSoftFailure` (secondary) or `RepositoryFailure`; only package loading uses it, with a rename retry and a `breakpoint()` on hard failure (#149). | `AssetRegistry.cpp:313-342`, `AssetInit.cpp:694-727` |
| Linking | assimp, freetype, ogg, vorbis, spng and others are in `DEFAULT_LIBRARIES`, so every bundle links them. assimp builds all its default importers. | `cmake/CompileOptions.cmake:35, 52-68`, `vendor/assimp/CMakeLists.txt:15-40` |
| Reimport, watcher, hot swap | None. `Resource<T>` has no way to replace its payload. | `Engine.Resource/Manage/Resource.hpp` |

The mesh row is the "metadata-only asset that streams from an external container" the UI's hard badge describes. Call 2 removes that kind for new imports (section 10).

## 5. Shape

```hg-diagram
flowchart LR
    S["Source file(s)<br/>project-relative"] --> T["Translator<br/>(per format, editor-only lib)"]
    T --> N["NeutralScene<br/>parts with PartKeys"]
    N --> V["Validate (#362)"]
    V --> P["ImportSteps<br/>space, normals, tangents,<br/>naming, folding, mips"]
    P --> F["AssetFactory<br/>part map → GUIDs,<br/>overrides applied"]
    F --> W["Writers<br/>texture tiles (W03.7),<br/>mesh streams, records"]
    W --> C["One package commit<br/>(import record + assets + content)"]
    C --> R["Registry insert (#149)<br/>+ browser event"]
    C --> H["Hot swap live resources<br/>(content serial, #315)"]
```

**Proposal: bundles.** All editor-only.

| Bundle | Holds | Links |
|---|---|---|
| `Editor.Import` | `Translator`, `NeutralScene`, `ImportStep`, `ImportPipeline`, `AssetFactory`, `ImportRecord`, `ImportService` (jobs, reimport scan), `IMP` diagnostic table, the image and font translators | `Editor.Graphics.Loader` (W03.7 `readSourceImage`), `Engine.Graphics.Loader` (`writeTiled`), storage, assets, meshoptimizer |
| `Editor.Import.Gltf` | `GltfTranslator` | cgltf (call 5), meshoptimizer for meshopt decode (call 6) |
| `Editor.Import.Fbx` | `FbxTranslator`, `ObjTranslator` (W49.3) | ufbx |

`Editor.Action` keeps a thin `ImportAction` and `ReimportAction` that hand work to `ImportService`. `AutoImportAction`'s routing and `autoStoreX` copies are deleted, not wrapped; its model branch goes in W49.3 (section 14).

## 6. Translator and NeutralScene

```cpp
struct TranslatorInfo {
    StringView id;                 // "gltf", "fbx", "obj", "image", "font"
    u32 version;                   // bumped when output for the same input changes
    Span<const StringView> extensions;
    bool container;                // true: per-file queue; false: group form (UI 7.1)
};

class Translator {
public:
    virtual ~Translator() = default;
    [[nodiscard]] virtual ref<const TranslatorInfo> info() const noexcept = 0;
    // Fields shown by the import form; data-driven per importer (UI 7.1).
    [[nodiscard]] virtual SettingsSchema settingsSchema() const = 0;
    // Header-only read for the form: exporter, axes, units, part tree, stats.
    [[nodiscard]] virtual Result<ScenePreview, diag::Diagnostic> preview(ref<const SourceSet>) const = 0;
    [[nodiscard]] virtual Result<NeutralScene, diag::Diagnostic> translate(ref<const SourceSet>, ref<const ImportSettings>) const = 0;
};
```

- `SourceSet` is the main file plus every file it pulls in (glTF `.bin` and images, OBJ `.mtl`). The translator reports the dependencies it read, so change detection covers them (section 12.1).
- Translators run on Background fibers and own no global state. ufbx and the glTF parser read from memory buffers the service loaded, so all file access stays in one place.
- `TranslatorRegistry` maps extensions to translators. Plugins register more later (S50).

**`NeutralScene`** is plain data in metres, radians and engine axes. Translators convert space themselves when the library can (ufbx `target_axes`, `target_unit_meters`); glTF is metres, right-handed, +Y up, +Z forward by spec. The settings' axis and unit overrides (OBJ, "Keep" on the form) apply in the `ConvertSpace` step.

| Element | Fields |
|---|---|
| `Node` | key, name, parent, local TRS, mesh/skin/camera/light index |
| `Mesh` | key, name, primitives: attribute streams (position, normal, tangent, uv0..n, colour0, joints0..n, weights0..n), u32 indices, material slot, morph targets, `faceSizes` (corners per polygon, empty for triangles, cleared by `Triangulate`); per mesh `collision` (folded `UCX_` meshes) and `lods` (folded `_LOD<n>` meshes by level) |
| `Skin` | key, joint node indices, inverse bind matrices |
| `Animation` | key, name, channels (node, path TRS or morph weights, keys, interpolation) |
| `Material` | key, name, model (metal/rough, spec/gloss), factors, texture slots (image index, uv set, transform) |
| `Image` | key, name, source (file in the `SourceSet` or embedded bytes), usage hint (colour, data, normal, cube), `faces` (cube only: six square, equal faces) |
| `Camera`, `Light` | parsed and kept; ignored by the factory (UI 7.3) |
| scene | `dependencies`: project-relative files the translator actually read (section 12.1) |

**PartKey** (Proposal): a string that identifies one part across reimports: `kind:` plus the node path of names (`mesh:/Root/Spruce/SM_Spruce`). If a name is empty or repeated among its siblings, the sibling index fills in (`mesh:/Root/#2`). Keys never come from pointer values or handle counters. The part diff in section 12 compares key sets.

## 7. Pipeline steps

`ImportPipeline` runs an ordered list of `ImportStep { id; run(ref<NeutralScene>, ref<const ImportSettings>, ref<DiagnosticSink>) }`. Each step reports diagnostics with the part key. A step error rejects that part; the rest of the file still imports unless the error is fatal for the file.

| Order | Step | Does |
|---|---|---|
| 1 | `Validate` | #362: every index < vertex count, finite positions, joints < joint count, weights non-negative and summing to 1 (renormalised with a warning when off by more than a tolerance), stream lengths match, counts within limits (u32 indices, 2^31 bytes per stream). Texture kind Cube requires 6 square faces. |
| 2 | `ConvertSpace` | Axis, unit and pivot from settings (OBJ manual, "Remember for" scope) |
| 3 | `FoldParts` | `UCX_` → collision of the named mesh, `_LODn` → LOD of the named mesh (UI 7.3) |
| 4 | `PartsMode` | Merge, one per mesh, or by hierarchy (UI 7.3), with bake node transform |
| 5 | `Triangulate` | Quads and n-gons (counts reported for the form) |
| 6 | `Normals`, `Tangents` | From file or recompute (angle); MikkTSpace or from file |
| 7 | `Optimize` | meshoptimizer vertex cache and fetch order |
| 8 | `NameAndUsage` | Project naming rules (UI 7.5): asset names, texture usage, material model, colour space |
| 9 | `ResolveMaterials` | Map each source material onto the chosen prototype's labelled slots (section 11.1); reuse an existing project material by name (UI 7.3), else create an instance |
| 10 | `PrepareImages` | W03.7 `normaliseSource` and `generateMips` per image |

**Proposal**: steps are registered per asset kind with a fixed order number, so a plugin step slots between two built-in ones. A user-defined step order per project is left for later.

The micropoly cluster build (`Editor.Graphics.Geometry.Build`, W18.1) is a later step after `Optimize` that writes its own archive (section 11). The UI's micropoly fields stay placeholders until W18.1.

## 8. Factory, identity and the registry

### 8.1 GUIDs that survive reimport

The import record (section 9) holds `partMap: PartKey → AssetGuid`. On first import the factory draws a random GUID per created asset, as `generate_asset_guid` does today, and stores it in the part map. On reimport it looks every part up in the map and reuses its GUID. A part that disappears keeps its map entry, marked missing, until the user chooses what happens to it in the parts dialog (section 12.3).

**Proposal**: GUIDs are not derived from a hash of path and part key. A derived GUID changes when a source moves or a node is renamed, and the part map already gives stable identity without that risk.

### 8.2 One commit per source

The factory builds every record and content archive in memory, then:

1. **Pre-check** against the registry: a GUID that is already present and belongs to another import record or package is a hard collision (section 8.3). Names are checked too.
2. **Commit** the package: import record, asset records, content archives. One commit per package (Q03.13). A failed commit is a value: nothing is registered, the old package (reimport) stays as it was, and the job reports the diagnostic.
3. **Register** with `insertOrFail` only after the commit succeeded, and publish an "asset created" or "asset updated" event per asset, so the browser shows each one as soon as it exists (UI 7.1).

Today's order (write the package, then an ignored `insert`) is reversed. The `.imp` "already exists" failure goes away: a reimport writes into the existing package.

### 8.3 #149: telling collisions apart

**Proposal**: extend `AssetRegistryError` instead of adding a second error type (issue #149, option 2). `IndexFailure` and `IndexSoftFailure` carry the colliding index (guid, url, name) and the GUID of the asset already present.

- **GUID collision** (same identity already loaded): `IMP` error naming both origins (this source and the package that holds the present asset). The part is not imported. No `breakpoint()`.
- **Secondary collision** (name or url): the existing `RetryContext` rename (`"<base> (N)"`) moves from `AssetInit.cpp` into a shared helper that both package loading and import use. It is deterministic: the lowest free N. The renamed name is stored, so a reimport does not rename again.
- **Repository failure**: internal error, reported, part not imported.

Package loading (`AssetInit.cpp:694-727`) uses the same helper and drops its `breakpoint()` for the same diagnostic.

### 8.4 #146: the archive kind travels with the archive

The factory writes each archive through one generic `storeRecord<T>(asset)` (replacing the four `autoStoreX` copies), and every archive it adds states its `ArchiveType` and its GUID at creation. **Proposal**: `addArchiveToPackage` takes the type from the archive, so the package index entry (`PackageArchiveHeader` type) is right at write time, and `PackArchive.cpp:44` no longer has to invent `eUndefined` for archives the writer knew. A reader meeting a type it does not know follows Q01.4 (loads, unavailable with STO0005, save refused). This is the storage-side fix the issue asks for; it lands in storage, not in the importer (W49.2 checks it against what W03.10 already did and lands only the rest).

## 9. The import record

**Decided (call 3)**: one import record per source file, stored as its own archive in that source's package. No separate `.import` file.

| Field | Meaning |
|---|---|
| `source` | Project-relative path of the main file (call 1) |
| `dependencies` | Project-relative paths of the other files the translator read |
| `contentHash` | SHA-256 per file in the source set, plus size and mtime as the cheap pre-check |
| `translator` | `{ id, version }` |
| `settings` | The form values that differ from the schema defaults (the frost dot, UI 11.4); defaults are not frozen into the record. Project defaults (no store yet) are future work |
| `partMap` | `PartKey → { AssetGuid, asset type, missing flag }` |
| `overrides` | The replayable edit layer (decision 6): per part key, e.g. material slot → material GUID, LOD settings, a type change (mesh → collision), the user's rename |
| `state` | `normal`, `sourceDeleted` ("Import and delete source"), `sourceMissing` |
| `importedAt` | Time of the last successful import |

- **Format**: the record serializer (`Structure<T>`, versioned, Q01.4 rules for unknown fields). It moves to the canonical text form when W01.5 lands; W01.4 is in review, so the text form is an assumption here, not a dependency.
- Settings are stored as a typed map keyed by the schema's field ids, so a translator version that adds a field reads old records with the default for it.
- `overrides` are replayed after every reimport by the factory. Non-replayable edits (mesh topology) are not stored here: they need an editable copy (decision 6), and a copy has no import record, so it is never reimported (tile status `copy`).

## 10. Where sources and content live

**Decided (call 1)**: a source already inside the project tree is referenced in place, with no copy. A source from outside is copied into the project import folder, as today. Both are stored as project-relative paths. The watcher covers the project tree only; an artist who wants live refresh exports into the project.

**Decided (call 2)**: every importer writes processed content into the asset's own package; nothing streams from a glTF, FBX or OBJ at load. This answers texture storage call 17's open check: the placement call 17 (a) chose for textures holds for every re-importable asset. Disk use on the editor side roughly doubles per asset (source plus processed copy); "Import and delete source" removes the source for files nobody will update, and shipping carries only cooked output (owner, 2026-12-05).

Consequences:

- Imports only ever get the **"outdated"** badge (UI 11.3); there is no hard "needs reimport" state.
- The runtime and cook never parse a source format, so assimp can leave the runtime (section 14).

## 11. What import writes, per asset type

The cook (W53.1) re-encodes from these forms. Only the texture form is decided by another design; the rest is this design's proposal for W53.1 to agree with.

| Asset | Import writes | Owner of the runtime form | Status |
|---|---|---|---|
| Texture | W03.7 tiled chunked archive (kind 1), `ImageAsset` source repointed to `archive` | W03.7; cook re-encodes to BCn | **Decided** |
| Static mesh (classic) | Chunked archive, new kind 2 "mesh streams": a header (submesh ranges, material slots, bounds, vertex layout, LOD table) and one stream per attribute plus indices, LZ4HC 9 per chunk through W03.7's generic `ChunkedArchiveWriter` | This design; W53.1 agrees | **Proposal** (owner direction, call 7) |
| Micropoly mesh | Derived from the classic mesh by the cluster build, its own archive | W18.1 (meshlet and page format) | Seam |
| Skeleton, skin | Skeleton record (joint names, parents, rest pose, inverse binds) keyed by joint name | W36.1 | Seam; import fills it |
| Animation | Clip record of sampled TRS and morph-weight tracks at the source rate; compression (ACL, Q36.1) is W36.1's | W36.1 | Seam |
| Material | A material instance (`GraphicsMaterial`: prototype GUID plus parameters) of the chosen prototype, its texture parameters by asset GUID; bound to the mesh's material slots | W16.1 (standard surface prototype, canonical parameters); cooked materials (dcc research) | **Decided (call 11)**, section 11.1 |
| Font | Font file bytes as an `eRaw` archive in the package (the font file is already the processed form; freetype stays the runtime rasteriser) | Fonts | Proposal |
| Collision | Folded `UCX_` parts as convex hull data on the mesh | Physics (S34) | Seam |

**Decided (call 7)**: in the end there are two mesh representations. The classic mesh holds everything that ends up in the engine as a mesh, whether imported (fbx, gltf, obj) or sculpted. The micropoly format is optimised together with the micropoly renderer for performance and quality. Import writes the classic one; the micropoly format is derived from it and owned by the micropoly design.

### 11.1 Materials: mapping onto our models

**Decided (call 11)**: import maps the source onto our models, never the other way round; a prototype does not know meshes. The engine has a **standard surface prototype** built on our lighting model, whose parameters are **labelled slots** (base colour, metallic, roughness, normal, occlusion, emissive, …). Labels are what the editor and the shader graph show. A glTF, FBX or Blender material that follows a standard model becomes, or keeps up to date, a **material instance** of that prototype (or of another prototype the user chose on the form), and the instance is bound to the material slots of the meshes that use it.

- Parameter names follow Q16.2 (decided): the engine's canonical set, glTF names canonical, OpenPBR as the semantic reference with a mapping table. The prototype, its slots and labels are W16.1's (materials v2); this design consumes them.
- `ResolveMaterials` holds one mapping table per source model: glTF metal/rough (including `occlusionTexture` and ORM packing), FBX and Blender Principled (through ufbx's PBR material view), spec/gloss converted to metal/rough at import (gloss inverted, the form's "keep gloss or invert" field). A source input with no matching slot is reported as a warning naming the input; the rest still maps.
- A user change to an instance parameter is an override in the import record (section 9), keyed by material part key and slot label, and is replayed on reimport. Assigning another material to a mesh slot is an override too.
- Existing `GraphicsMaterial` already has the right shape (`Engine.Assets.Type/Material/GraphicsMaterial.hpp`: `_prototype` GUID plus parameters whose value may be an `AssetGuid`); the missing parts are the standard prototype and the slot labels.
- **Order (builder's call)**: if W16.1's prototype has not landed when W49.2 runs, W49.2 maps onto today's default material prototype for the slots it has and marks it `shortcut: default prototype, switch to the standard surface prototype when W16.1 lands`.

**Open with W53.1**: cooked mesh encoding (quantisation, meshopt codec), whether the cook keeps the classic mesh beside the micropoly one, the cooked material form, and the audio form.

## 12. Reimport

### 12.1 Change detection

- **Cheap pre-check**: size and mtime of every file in the source set against the record.
- **Content check**: only when the pre-check differs, hash the file (SHA-256, the hash in the record). Same hash: refresh the stored mtime, nothing to import.
- **Also stale**: the translator version is newer than the record's (shown as outdated with "importer updated").
- A source that no longer exists sets `state = sourceMissing`. The asset keeps working on its stored content. **Proposal**: the browser shows the soft badge with a "source missing" tooltip, and the tile menu offers "Locate source…" (the UI has no state for this yet; section 19).

### 12.2 What triggers it

**W49.2 (no watcher)**:

- "Reimport" on the tile (Ctrl R), and "Apply and reimport" from "Import settings…".
- A **scan** of all import records when the project opens and when the editor regains focus. That alone gives the batched consent modal on focus regain (UI 11.1), without a watcher.

**After W46.2 (watcher)**: watcher events for files in any source set feed the same queue while the editor has focus. That is what #129's "save in Blender refreshes the editor" needs.

- **Debounce**: a path is considered after 300 ms with no further event for it (Builder's call on the number).
- **Stable size**: two `stat`s 250 ms apart with equal size and mtime, then an open with read access and no write sharing. Only when that open succeeds is the file read. A writer that still holds the file makes the open fail; the path goes back to the debounce. Tested with a slow writer (#129 "Done when").
- Atomic-rename saves (write temp, rename over) show up as a rename event on the source path and go through the same check.

### 12.3 Consent and the parts dialog

The policy setting (Ask | Reimport | Mark outdated, editor level) applies to queued changes. The scan classifies each changed source:

| Class | Rule | UI |
|---|---|---|
| Same structure | Part key set unchanged | "same content" chip; confirmed like any other change, see below |
| Parts changed | Keys added or missing | "parts changed · opens import"; **always asks** |
| Edits would be lost | An asset of the source has unsaved edits in an open tab | red chip, row unchecked; **always asks** |

The parts dialog is that file's page of the per-file queue, prefilled from the record. Added parts are checked by default; a missing part can be deleted, kept as is (stays on its stored content, flagged missing in the part map), or **mapped to an added part** so its GUID and overrides carry over a rename in the DCC (Proposal; the UI shows added and missing but no mapping control yet, section 19).

The first disk-change reimport shows the auto-reimport confirmation with "Don't show again". Suppression applies only to complete changes: every part maps to a known asset, and nothing is added, removed, renamed or refactored. Any other change shows the dialog again. Manual reimport and a settings change via the context menu are always available.

Mark outdated only sets the badge from the record comparison; nothing is imported.

### 12.4 Running a reimport

A reimport is an import with the record as input: same translator, stored settings, part map and overrides. It writes into the existing package (one commit), then hot-swaps live resources (section 13). If the commit fails, the old content stays live, the asset shows `failed`, and the diagnostic is in the job log. Undo of an import is not offered (today's `todo_panic` becomes "not undoable" in the action metadata); the VCS is the undo for content.

### 12.5 Import and delete source

After a successful commit the source set is moved to the OS recycle bin (Proposal; never a permanent delete, so a mistake is recoverable). The record keeps its settings and hashes with `state = sourceDeleted`: no scan, no badge, "Import settings…" opens read-only, and "Reimport" asks for a new source file, which then becomes the record's source.

## 13. Hot swap and the content serial (#315)

**Decided (call 4)**: `Resource<T>` gets a content serial and an in-place swap.

- `serial`: a `u64` from one global counter, starting at 1, unique across all resources, below 2^62 (the `PersistentStore::identityScope` limit). Each load and each swap draws a new one.
- `swap(mref<T> next)`: installs the new payload under the resource's guard and bumps the serial. The old payload is retired through the frame-safe deferred release that #360 introduces, so frames in flight finish on the old content. Until #360 lands, `swap` waits for device idle first (call 10, `shortcut:`). Holders keep their `smr<Resource<T>>` and see the new content at the next acquire; nobody is repointed.
- The render graph's `ImportedResource::identity` becomes the resource's serial (`GraphRenderer.hpp:28-33` already asks for "a content serial"). `SceneViewSource::serial` and its handle-change counter (`SceneView.cpp:67-75`, the `shortcut:` at line 68) go away. Identical content keeps its identity; a swap gives a new identity, so `eOnChange` passes (sky prefilter) rerun exactly when content changed. This closes #315 and the recycled-handle hole.
- Residency (`Engine.Resource.Residency`, not built) will call the same `swap` when it streams; the serial is the contract between the two.
- Jolt shapes swap through the physics scene system once collision import exists (seam).

## 14. Format libraries and the assimp audit

All format libraries are editor-only (Q49.1 addendum). Licences checked 2026-12-05 at the project repositories; no patent text found for any library named below except where noted.

| Library | Use | Licence | Verdict |
|---|---|---|---|
| ufbx 0.23.x | FBX (binary and ASCII from 3000), OBJ and MTL | MIT or Unlicense | **Decided**: add (Q49.1); also backs `ObjTranslator` (W49.3) |
| cgltf | glTF 2.0 and GLB; meshopt decode through meshoptimizer | MIT | **Decided (call 5)**: vendored |
| meshoptimizer | vertex cache and fetch order, LOD simplification, meshopt decode | MIT | Add |
| MikkTSpace (original C) | tangent recompute, matching the bakers (glTF spec names it) | zlib-style; no patent statement found | **Decided (owner, 2026-12-06)**: vendored, `Editor.Import` only |
| Draco | `KHR_draco_mesh_compression` | Apache-2.0 library; no patent grant located | **Decided (call 6)**: not added; Draco files refused with a diagnostic |
| spng, stb_image, tinyexr | image decoders (W03.7 `readSourceImage`) | BSD-2, MIT/PD, BSD-3 | Keep; editor-only once W03.7 removes load-time decoding |
| gli | KTX read path | MIT | Keep for KTX reads; no legacy path (section 16) |

**assimp audit.** Vendored with every default importer compiled in and linked into every bundle through `DEFAULT_LIBRARIES`.

| Format (assimp importer) | Used by the project? | Replacement | Verdict |
|---|---|---|---|
| FBX | Yes (`FbxImporter`, `.fbx`) | ufbx `FbxTranslator` | Drop |
| OBJ | Yes (`.obj`) | ufbx OBJ reader behind `ObjTranslator` (W49.3) | Drop |
| glTF 1/2, GLB | Hinted in the transformer, rejected by `canImport` | `GltfTranslator` | Drop |
| Collada, 3DS, PLY, STL, Blend (see below), X, MD2/MD3/MD5, LWO, LWS, MS3D, IFC, B3D, AC, AMF, 3MF, OFF, Q3BSP, HMP, SMD, NFF, OGRE, OpenGEX, X3D, and the rest | No | none needed | Drop |

`.blend` is out of scope for the first pipeline (owner, 2026-12-07); a Blender bridge/socket may come later, not mandatory.

**Decided (call 8)**: delete assimp after W49.3. Order: W49.2 builds the new path with glTF; FBX and OBJ keep running through today's assimp path until W49.3 (Builder's call, builder check Q3). W49.3 adds FBX and OBJ through ufbx, removes assimp from runtime code, deletes the legacy `StaticGeometryTransformer` and the old `AutoImportAction` model branch; assimp leaves `DEFAULT_LIBRARIES` and `vendor/` in the same step. Legacy-generation assets are dropped, not read (section 16). New format libraries (ufbx, the glTF parser, meshoptimizer) are linked only into the `Editor.Import*` bundles with `target_link_libraries`, never through `DEFAULT_LIBRARIES` (Builder's call, builder check Q6).

Finding outside this chunk: `DEFAULT_LIBRARIES` links every vendor library into every bundle (`cmake/CompileOptions.cmake:52-68`). Moving the image decoders out of the runtime needs per-bundle linking; that is a build-system issue, filed separately, not part of W49.2.

## 15. Seams for later steps

- **Scene, prefab, level from a hierarchy**: `NeutralScene` keeps nodes, transforms, cameras and lights. A later `SceneFactory` turns them into a prefab whose components reference the imported assets by GUID. W01.7 (post-materialize references) is the dependency there, not here.
- **Live link (W49.4)**: sends transforms to an editor service and applies them as preview state; it does not go through this pipeline. A live-link "push mesh" uses `ImportService` with an in-memory `SourceSet`.
- **USD**: another translator.
- **Plugins (S50)**: register translators and steps.
- **Micropoly build (W18.1)**: a step after `Optimize`.

## 16. Legacy assets

No compatibility path (owner, 2026-12-06: the existing assets are closed source with no users). Old metadata-only assets are imported fresh through the new pipeline; their GUIDs are not carried over, so references to them are re-made by hand. No legacy read path, no batch "Reimport legacy meshes" command.

## 17. Owner calls

Round 1 and round 2, 2026-12-05. Full text in the session's owner-decisions file.

| # | Call | Ruling |
|---|---|---|
| 1 | Where the source file lives | In place if inside the project, copied otherwise; project-relative paths (as recommended) |
| 2 | Where imported content lives | Processed content in the asset package (as recommended). Owner: yes, this duplicates content on the editor side; we store our own optimised format and drop external libraries from load and hot paths |
| 3 | Where import settings live | Archive in the source's package (as recommended) |
| 4 | Hot swap | In-place swap with a content serial; the serial is the render-graph import identity (as recommended) |
| 5 | glTF parser | [cgltf](https://github.com/jkuhlmann/cgltf), vendored (as recommended) |
| 6 | Compressed glTF meshes | meshopt decoded, Draco refused (as recommended) |
| 7 | Mesh format | Chunked plus header is the right direction; two representations, classic and micropoly (section 11) |
| 8 | assimp | Delete after W49.3 (as recommended) |
| 9 | Skeleton and animation scope | Split: W49.2 parses skins, morphs and clips into the `NeutralScene` and tests them but writes static meshes, textures and materials only. New chunk **W49.5** writes skeleton and clip assets after W36.1 defines them; W36.2 depends on W49.5 (as recommended) |
| 10 | Order against W03.7 and #360 | W49.2 starts after W03.7 lands and reuses its chunk writer for mesh streams. Until #360 lands, `swap` waits for device idle (editor-only, rare), with a `shortcut:` to switch to deferred release (as recommended) |
| 11 | Materials | Discussed: import maps onto our models; a standard surface prototype on our lighting model with labelled slots; source materials that follow a standard model generate and maintain an instance linked to the mesh slots; labels for editor and shader graph (section 11.1) |

## 18. Builder's calls

- Debounce and stable-size timings (300 ms, 250 ms) are starting values, tuned with the slow-writer test.
- Content hash: **SHA-256** (owner, 2026-12-06): stable and collision-resistant; not performance critical, since it runs only when the size and mtime pre-check differs. Matches Git LFS OIDs and the Q53.3 manifest. Engine has none yet; the plan adds a portable one to `Engine.Crypto` (Windows, Linux, macOS).
- `SettingsSchema` field types: bool, enum, int and float ranges, axis, unit, string; enough for the mockup fields.
- Job granularity: one fiber job per source file; the group form submits N jobs.
- Memory: a whole file and its `NeutralScene` in memory per job; streaming translation is left for later (`shortcut:`).
- Mesh-streams kind header carries a version from day one; a later layout change (W53.1) bumps it, and the migration is a reimport from the kept source (builder check Q4).
- FBX and OBJ stay on the assimp path until W49.3; format libraries link only into `Editor.Import*` (section 14).
- Default prototype stopgap if W16.1 has not landed (section 11.1).

## 19. Conflicts and follow-ups

- **UI gaps** this design fills with proposals: "source missing" state, mapping a missing part to an added one, read-only settings after "Import and delete source".
- **Work page path**: W49.1's output says `architecture/import-pipeline-design.md`; the page lives at `topics/dcc-plugins-vcs/` per the 2026-12-05 layout.
- **#362 sky check**: the sky cube shape check (`SceneView.cpp:174-187`) is render code; W49.2 fixes it as its own commit (no sky and a diagnostic on a shape mismatch), next to the import-side cube validation.
- **PNG, JPEG, EXR, HDR importers** may not be registered today (code map, unverified); W03.7 Task 8 replaces that path anyway.
- **Audio**: unreachable from import today; needs its own translator chunk.

## 20. Tests for W49.2 "Done when"

| Done when | Test |
|---|---|
| Saving a glTF refreshes mesh, textures and materials with GUIDs kept (skeleton and animation: W49.5, call 9) | Import fixture, rewrite the file with a moved vertex, rescan: same GUIDs, new content, new serial; skins, morphs and clips present in the `NeutralScene` |
| #146 closed | A package written by import has the right type on every index entry; `PackArchive` never links `eUndefined` for them |
| #149 | Guid collision gives the `IMP` error with both origins; name collision renames deterministically; no `breakpoint()` |
| #362 | Malformed fixture (index out of range) is rejected with a diagnostic; sky with 1 layer renders no sky |
| #315 | Same content twice gives the same identity; a swap gives a new one |
| Overrides survive | Assign a material to slot 0 and change one instance parameter, reimport: both kept |
| Material mapping | glTF metal/rough and a spec/gloss fixture map onto the prototype's labelled slots; an unmapped input gives a warning |
| Parts changed always asks | Fixture with an added mesh: classified "parts changed" under every policy |
| Commit failure | Injected commit failure on reimport: old content stays live, asset `failed`, no crash |
| Slow writer (after W46.2) | A writer that appends in steps: no read before the stable-size check passes |
