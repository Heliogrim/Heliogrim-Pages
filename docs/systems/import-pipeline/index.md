# Import Pipeline

**Status**: <span class="hg-status design">experimental</span>. The core and the glTF translator merged 2026-12-08 with [PR #406](https://github.com/Heliogrim/Heliogrim-Engine/pull/406), the diagnostics side changed 2026-12-15 with [PR #421](https://github.com/Heliogrim/Heliogrim-Engine/pull/421). **Only tests use it.** The factory, the import service and reimport are not built, so no glTF can be imported in the editor yet.
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, checked by reading the code; nothing was built or run. The vendored libraries (cgltf, meshoptimizer, MikkTSpace) were not read. Snippets are copied from `GltfTranslatorTest.cpp`, `ValidateTest.cpp`, `TranslatorRegistryTest.cpp`, `ImportRecordTest.cpp` and `ChangeDetectionTest.cpp`; "..." marks a cut.
**Modules**: `Editor.Import`, `Editor.Import.Gltf` (see the [module map](../../architecture/modules.md)). The importers the editor runs today are in `Editor.Action`, `Engine.Graphics` and `Engine.Audio`.
**Related**: [import pipeline design](../../topics/dcc-plugins-vcs/import-pipeline-design.md) (the target and the reasons), [work page](../../topics/dcc-plugins-vcs/work.md) W49.1 to W49.7, [diagnostics](../diagnostics/index.md#storage-import-and-serialisation), [package commits](../package-commits/index.md), [texture storage design](../../topics/storage-streaming/texture-storage-design.md), issue [#129](https://github.com/Heliogrim/Heliogrim-Engine/issues/129)

## Overview

The pipeline turns a source file from a content tool into clean, format-neutral data. A **translator** reads one format and returns a `NeutralScene`. The **pipeline** runs an ordered list of steps on that scene: check it, convert its axes, triangulate, compute normals and tangents, optimise. A **factory** should then write engine assets, and an **import record** should let a later import find the same assets again.

| Part | At `8b499b96d` |
|---|---|
| Translator interface, registry, glTF translator | built, tested |
| Pipeline and eight steps | built, tested |
| Import record: format, read, write, change detection, `applyFix` | built, tested; nothing stores or loads one outside tests |
| Factory: assets, guids from the part map, overrides applied, package commit | not built |
| Import service: loads files, runs jobs, reimports | not built |
| Replacing live GPU content on reimport | `Resource::swap` exists, nothing outside tests calls it |

```hg-diagram
flowchart LR
    F["Source file and<br/>its dependencies"] -.-> S["SourceSet<br/>(bytes in memory)"]
    S --> T["Translator"]
    T --> N["NeutralScene"]
    N --> P["ImportPipeline<br/>steps in order"]
    P -.-> A["Factory"]
    R["ImportRecord"] -.-> A
    A -.-> K["Package commit<br/>and registry"]
```

Dashed arrows are not built. A caller has to fill the `SourceSet` itself, and nothing consumes the processed scene.

Use this code to write a translator or a step, or to build the missing service. To get an asset into the editor today, use the [old importers](#what-the-editor-does-today).

## Quick start

**Translate.** Put the bytes of the main file into a `SourceSet` and call the translator. It never opens a file.

```cpp
SourceSet makeSet(ptr<const char> main_, ref<const String> json_) {
	auto set = SourceSet {};
	set.main = path(main_);
	set.bytes.emplace(path(main_), toBytes(json_));
	return set;
}
...
const auto json = triangleJson("\"uri\":\"" + dataUri(triangleBytes()) + "\"");
const auto set = makeSet("tri.gltf", json);

const auto scene = GltfTranslator {}.translate(set, ImportSettings {}, discard);
ASSERT_TRUE(scene.has_value());
ASSERT_EQ(scene->meshes.size(), 1u);
```

From [`GltfTranslatorTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import.Gltf.Test/GltfTranslatorTest.cpp#L96-L115). `discard` is a `CollectingSink`; `path`, `toBytes` and `triangleJson` are helpers of the test.

**Run the steps.** The pipeline starts empty. Add the steps you want, then run them on the scene:

```cpp
auto pipeline = ImportPipeline {};
pipeline.add(makeValidateStep());
auto sink = engine::diag::CollectingSink {};
const auto result = pipeline.run(scene_, ImportSettings {}, "a/b.gltf", defaultMaterial_, sink, overrides_);
EXPECT_TRUE(result.has_value());
```

From [`ValidateTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import.Test/ValidateTest.cpp#L36-L47). `run` changes the scene in place. No test feeds a translated glTF through the steps.

## Concepts

### Source set

A `SourceSet` holds the main path, the dependency paths and a map from path to bytes. Paths are project-relative. The glTF translator reads only `main` and `bytes`; `root` and `dependencies` are for the caller. `preview` and `translate` both report the files they need, so a caller can load the main file, call `preview`, load what it lists, then call `translate`.

### Neutral scene

[`NeutralScene`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Scene/NeutralScene.hpp) is plain data in metres, radians and engine axes (+Y up). It has nodes, meshes, skins, animations, materials, images, cameras and lights. Parts refer to each other by index, and `noIndex` means none. Attributes are separate streams of `f32`; joints are `u16`. A mesh can also hold collision primitives and levels of detail.

### Part keys

A part key is a string that names one part of a source across imports. `ImportPipeline::run` fills all keys once, before the first step.

| Part | Key |
|---|---|
| Mesh, skin | path of the first node that uses it: `mesh:/Root/Spruce/SM_Spruce` |
| Mesh or skin without a node | `mesh:#/Foo` |
| Material, image, animation | own name: `material:/Steel` |
| Merged mesh | `mesh:/#merged`, or `mesh:/<root>/#merged` by hierarchy |

An empty or repeated name is replaced by its index, `#2`. So a key is stable when an unrelated part is added, but not when:

- a node is renamed or moved to another parent;
- a second sibling with the same name appears: both then get an index, also the one that had its name before;
- unnamed or repeated siblings change order.

Unique names in the content tool avoid the last two. Mapping a missing part to a new one is [designed](../../topics/dcc-plugins-vcs/import-pipeline-design.md#123-consent-and-the-parts-dialog), not built.

### Settings

`ImportSettings` maps field ids to a bool, integer, float or string. A `SettingsSchema` lists the fields and their defaults. `get` returns the default for a missing value; `diffAgainst` keeps only values that differ from it, which is what a record should store. The glTF translator has an empty schema and ignores its settings. The [geometry fields](#geometry-settings) come from `makeGeometrySchema()`.

### Import record

[`ImportRecord`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Record/ImportRecord.hpp) is the memory of one source file. It is meant to live in the package of that source.

| Field | Holds |
|---|---|
| `source`, `dependencies` | path, size, modification time and SHA-256 per file |
| `translatorId`, `translatorVersion` | which translator made the content |
| `settings` | the user's choices |
| `partMap` | part key to asset guid and type, with the flags `missing` and `excluded` |
| `overrides` | part key to the user's edits: `material`, `slot:<n>`, `param:<label>`, `name`, `type` |
| `state`, `importedAt` | normal, source deleted or source missing; time of the import |

### What survives a reimport

There is no reimport yet. The record can store everything one needs, and it round-trips (`ImportRecord.RoundTrip`). The code that would use it is missing:

| To keep | Stored in | Missing |
|---|---|---|
| Asset guids | `partMap` | the factory that looks a key up and reuses its guid |
| Settings | `settings` | a caller that passes them to the next run |
| User edits | `overrides` | the code that applies them. Only `Validate` reads one (`material`), and only to stay silent |

## Recipes

### Load the files a glTF needs

`preview` parses the document without its buffers and lists the external files. The test checks both calls against one set:

```cpp
auto set = makeSet("models/tri.gltf", json);
set.bytes.emplace(path("models/tri.bin"), triangleBytes());
set.bytes.emplace(path("models/tex a.png"), toBytes("png"));
...
const auto preview = GltfTranslator {}.preview(set);
ASSERT_TRUE(preview.has_value());
EXPECT_EQ(preview->exporter, "unit");
EXPECT_EQ(preview->dependencies.size(), 2u);
```

From [`GltfTranslatorTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import.Gltf.Test/GltfTranslatorTest.cpp#L179-L201). **Pitfall**: a missing buffer fails with `IMP0010`, but a missing image does not. The translator only stores its path in `Image::file`. The preview's part keys are taken before the steps run, so do not compare them with a part map.

### Add a translator for another format

1. Create a bundle `Editor.Import.<Format>`. Link the format library there and nowhere else. [`Editor.Import.Gltf/CMakeLists.txt`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import.Gltf/CMakeLists.txt) shows how: a header that includes the C library goes under `MODULE_EXCLUDE`.
2. Implement [`Translator`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Translator/Translator.hpp). The smallest one, from [`TranslatorRegistryTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import.Test/TranslatorRegistryTest.cpp#L14-L37):

    ```cpp
    constexpr auto gltfExtensions = std::array<StringView, 2> { ".gltf", ".glb" };

    class FakeTranslator final :
    	public Translator {
    public:
    	TranslatorInfo _info { "gltf", 1u, gltfExtensions, true };

    	ref<const TranslatorInfo> info() const noexcept override { return _info; }

    	SettingsSchema settingsSchema() const override { return {}; }

    	Result<ScenePreview, engine::diag::Diagnostic> preview(ref<const SourceSet>) const override {
    		return ScenePreview {};
    	}

    	Result<NeutralScene, engine::diag::Diagnostic> translate(
    		ref<const SourceSet>,
    		ref<const ImportSettings>,
    		ref<engine::diag::DiagnosticSink>
    	) const override {
    		return NeutralScene {};
    	}
    };
    ```

3. Read only from `SourceSet::bytes` and report each file you used in `NeutralScene::dependencies`. Refuse paths that leave the source folder.
4. Convert to metres and +Y up. If the format does not state its axes, leave the data and let the user set `upAxis` and `unitScale`.
5. Leave polygons as they are: fill `faceSizes` and let `Triangulate` split them.
6. Return an error only when the whole file is unusable. Report a skipped part to the sink.
7. Raise `version` whenever the same input gives different output. Change detection then reports `eTranslatorNewer`.
8. Register it with `TranslatorRegistry::add`. Lookup ignores case and the leading dot; the first match wins. No engine or editor code creates a registry yet.

### Add a step

An `ImportStep` has an id, an order number and a function. Steps run in ascending order, and equal numbers keep insertion order. The built-in numbers in `stepOrder` leave gaps, so a new step fits between two of them. Inside a step, call `reject(ctx, key, diagnostic)` to drop one mesh, skin or image, or set `ctx.fatal` to stop the whole run. References to a dropped part become `noIndex`.

### Store and read a record

```cpp
auto written = writeRecord(record);
ASSERT_TRUE(written.has_value());
written->seek(0);
auto read = readRecord(written.value());
ASSERT_TRUE(read.has_value());
EXPECT_EQ(read.value(), record);
```

From [`ImportRecordTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import.Test/ImportRecordTest.cpp#L53-L62). A record with a newer version or with unknown data loads with `readOnly` set, and `writeRecord` then refuses it with `IMP0014`. That way an older editor cannot drop data it does not know. A stored path that is absolute or contains `..` fails the load.

### Check whether a source changed

```cpp
const auto probe = FileProbe { stat, hash };
return detect(record, registry, probe);
```

From [`ChangeDetectionTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import.Test/ChangeDetectionTest.cpp), where `stat` and `hash` are lambdas over fake files. For real files, resolve the project-relative path and call `statFile` and `hashFile`.

`detect` hashes a file only when its size or time differs from the record. It checks the source, then each dependency, then the translator version, and returns the first finding: `eCurrent`, `eContentChanged`, `eTranslatorNewer`, `eSourceMissing` or `eSourceLocked`.

**Pitfalls**: `detect` changes the record. It refreshes the stamp of a touched but equal file, and sets `eSourceMissing` when a file is gone, but never sets the state back to normal. A translator that is no longer registered reads as `eCurrent`.

### Apply a fix to a record

`Validate` warns with `IMP0015` when a primitive names no material. If the caller passes a default material guid to `run`, the warning carries a fix. `applyFix(record, fix)` writes it as the override `overrides/<part key>/material`. It applies all edits of a fix or none. The [diagnostics page](../diagnostics/index.md#storage-import-and-serialisation) has the details.

## What the editor does today

The editor does not link `Editor.Import`. Two paths lead to the old [`AutoImportAction`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Action/Action/Import/AutoImportAction.cpp):

- **Import in the asset browser menu** opens a file dialog, copies the chosen file into the project's asset folder and runs the action on the copy.
- **Editor start** runs it for every file in the editor and project asset folders that has no `.imp` package beside it.

| File | Result |
|---|---|
| `.fbx`, `.obj` | a static mesh asset through assimp. It points at the source file, which is parsed again on every load. Skins and animations are lost |
| `.ktx`, `.ktx2` | an image and a texture asset that point at the source file |
| `.ttf`, `.otf` | a font asset |
| `.png`, `.jpg`, `.exr`, `.hdr` | nothing: the type is known, but no importer is registered |
| `.wav`, `.flac`, `.ogg` | nothing: audio importers are registered, but the action has no audio branch |
| `.gltf`, `.glb` | nothing: the extension is not registered |

"Nothing" is silent. `AutoImportAction::apply` returns success either way, and a file chosen in the dialog has already been copied. The dialog has no glTF filter, but "All Files" lets you pick one.

There is no reimport on this path. Each import draws new guids, and the action refuses to run when the `.imp` package already exists. To import again you have to delete the package, which breaks references to the old guids.

## glTF support

The translator reads `.gltf` and `.glb` (glTF 2.0) through cgltf.

| Area | Read | Not read |
|---|---|---|
| Buffers and images | external files, data URIs, the GLB chunk, images in a buffer view | image content: bytes or path are passed on, not decoded |
| Geometry | triangles, strips, fans; indexed or not; sparse accessors; integer and normalised attributes as `f32` | points and lines, primitives without `POSITION` (skipped with a warning) |
| Attributes | position, normal, tangent, `TEXCOORD_0` to `3`, `COLOR_0`, `JOINTS_0` and `1`, `WEIGHTS_0` and `1` | higher sets and custom attributes (dropped silently) |
| Compression | `EXT_meshopt_compression`, `KHR_meshopt_compression` | Draco: the whole file is refused |
| Materials | metal/rough, `KHR_materials_pbrSpecularGlossiness`, alpha mode, emissive, normal scale, occlusion strength, `KHR_texture_transform` | other material extensions, double-sided, samplers |
| Skins | joints, inverse bind matrices (identity when absent) | |
| Morph targets | position, normal and tangent deltas, target names | default weights |
| Animations | translation, rotation, scale and weights; step, linear and cubic | |
| Cameras, lights | name only | all parameters |

Three material losses give no diagnostic:

- The occlusion texture is ignored when the material also has a metallic-roughness texture. Both would use the slot `arm`.
- The specular-glossiness texture is ignored; only its factors are kept.
- A texture without a plain image source, as some texture extensions write it, is dropped.

The translator looks for Draco but does not check the list of required extensions for others it cannot read.

**These refuse the whole file:** Draco, a URI that leaves the source folder, a missing buffer, a document that fails cgltf's validation, an index past the vertex count, a `texCoord` that names a missing set, normalised or 32-bit joint indices, corrupt meshopt data, and anything over the caps.

| Cap | Value |
|---|---|
| Memory for data sized by the file, per translate | 1 GiB |
| Values per accessor | 2^28 |
| Decoded meshopt view | 256 MiB |
| One stream in `Validate` | 2 GiB |

The caps are constants; there is no setting for them.

## Reference

### Steps

| Order | Step | Does | Runs |
|---|---|---|---|
| 100 | `makeValidateStep` | rejects a mesh with bad indices, non-finite values, unequal stream lengths or bad joints, and a cube image without six equal square faces; renormalises weights; reports missing materials | always |
| 200 | `makeConvertSpaceStep` | rotates to +Y up, scales, moves the pivot | by settings |
| 300 | `makeFoldPartsStep` | makes `UCX_<Name>` the collision and `<Name>_LOD<n>` a level of the mesh `<Name>` | on by default |
| 400 | `makePartsModeStep` | merges meshes into one, or one per root node | off by default |
| 500 | `makeTriangulateStep` | splits polygons as fans | when polygons exist |
| 600 | `makeNormalsStep` | recomputes normals by angle | off by default |
| 650 | `makeTangentsStep` | recomputes tangents with MikkTSpace | off by default |
| 700 | `makeOptimizeStep` | reorders for vertex cache and fetch with meshoptimizer | always |

`stepOrder` also reserves `nameAndUsage` (800), `resolveMaterials` (900) and `prepareImages` (1000). Those steps do not exist.

### Geometry settings

From [`makeGeometrySchema()`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Pipeline/Steps/GeometrySettings.cpp). The steps do not check a value against its range or list.

| Id | Values | Default |
|---|---|---|
| `upAxis` | `keep`, `+X`, `+Y`, `+Z` | `keep` |
| `unitScale` | 1e-6 to 1e6 | 1.0 |
| `pivot` | `source`, `center`, `bottom` | `source` |
| `partsMode` | `merge`, `perMesh`, `byHierarchy` | `perMesh` |
| `bakeNodeTransform` | bool; only read when meshes are merged | true |
| `foldCollision`, `foldLods` | bool | true |
| `normals`, `tangents` | `fromFile`, `recompute` | `fromFile` |
| `normalAngle` | 0 to 180 degrees | 60 |

### Main types

| Type or function | Use |
|---|---|
| [`Translator`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Translator/Translator.hpp), [`TranslatorRegistry`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Translator/TranslatorRegistry.hpp) | format interface; lookup by extension or id |
| [`GltfTranslator`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import.Gltf/GltfTranslator.hpp) | id `gltf`, version 1 |
| [`ImportPipeline`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Pipeline/ImportPipeline.hpp), [`ImportStep`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Pipeline/ImportStep.hpp) | ordered steps and their context |
| [`makePartKeys`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Scene/PartKey.hpp) | keys for one kind of part |
| [`writeRecord`, `readRecord`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Record/ImportRecord.hpp) | record to and from an archive |
| [`detect`, `statFile`, `hashFile`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Record/ChangeDetection.hpp) | change detection |
| [`applyFix`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Record/ApplyFix.hpp) | applies a diagnostic's record edits |

## Errors

There are two channels. The returned `Result` holds one `Diagnostic` when the whole file or run failed. The `DiagnosticSink` receives everything about single parts, while the rest goes on. A run can succeed with every mesh rejected, so check the sink as well. Codes are in [`Codes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Import/Diagnostic/Codes.hpp).

| Code | Key | Channel |
|---|---|---|
| `IMP0002` | `source-unreadable` | result |
| `IMP0003` | `part-invalid` | result from `translate`; sink for a skipped primitive, a dropped texture slot or a rejected part |
| `IMP0006` | `input-unmapped` | result of `applyFix`, for a fix without record edits or a bad guid |
| `IMP0007` | `compression-refused` | result |
| `IMP0008` | `uri-outside-source` | result |
| `IMP0009` | `weights-renormalised` | sink, warning |
| `IMP0010` | `source-missing` | result |
| `IMP0011` | `polygons-triangulated` | sink, note |
| `IMP0012` | `tangents-skipped` | sink, warning |
| `IMP0013`, `IMP0014` | `record-unreadable`, `record-read-only` | result of the record functions; `applyFix` also returns `IMP0014` |
| `IMP0015` | `material-missing` | sink, warning, once per mesh |
| `IMP0016` | `record-path-unknown` | result of `applyFix` |

`IMP0001` (`format-unsupported`), `IMP0004` (`guid-collision`) and `IMP0005` (`commit-failed`) are declared for the missing service. No code emits them.

The old importers do not use these codes. They write to the log.

## Limits and known issues

**Not built** (W49.2 unless noted):

- The factory, the import service and reimport, and with them any use of the pipeline in the editor.
- Naming, material mapping and image preparation. The tiled texture writer of the [texture storage design](../../topics/storage-streaming/texture-storage-design.md) is not on `master` either.
- Other translators: FBX and OBJ (W49.3), textures (W49.6). Skeleton and clip assets are W49.5, the dialogs W49.7.

**In the pipeline:**

- With the default `perMesh`, node transforms are not baked. They stay on the nodes.
- One bad mesh in a glTF refuses the file in the translator. Only `Validate` rejects single parts.
- The fan split is exact for convex polygons only. glTF has none, so this waits for W49.3.
- `center` and `bottom` use one offset for the whole file and ignore node transforms.
- Merging does not bake morph deltas, and bakes normals exactly only for uniform scale.
- Recomputing normals or tangents drops the matching morph deltas.
- Off Windows, a locked file counts as missing.
- An unknown record state loads as normal and is lost on the next save ([#403](https://github.com/Heliogrim/Heliogrim-Engine/issues/403)).
- The meshopt stride check is quadratic in counts taken from the file ([#404](https://github.com/Heliogrim/Heliogrim-Engine/issues/404)), and its JSON lookup can match inside a string value ([#405](https://github.com/Heliogrim/Heliogrim-Engine/issues/405)).
- Speed and memory were never measured. A file and its scene are held in memory whole.

**In the old path:**

- Mesh loading through assimp does not check face indices or empty meshes ([#362](https://github.com/Heliogrim/Heliogrim-Engine/issues/362)). `Validate` has the index check, but this path does not run it.
- A folder whose first file by extension length is a font or audio file never leaves the loop in [`autoImportBundle`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Action/Action/Import/AutoImportAction.cpp#L230-L275), because nothing advances the iterator. The editor treats a folder as such a bundle when it has at least two files that all start with the folder's name. Found by reading, not reproduced; filed as [#602](https://github.com/Heliogrim/Heliogrim-Engine/issues/602).
- The action ignores a failed registry insert, so an asset can be in its package but not in the registry until the next start.
- When a package holds an asset whose guid is already loaded, the asset is skipped with the general warning "asset record was skipped" ([#149](https://github.com/Heliogrim/Heliogrim-Engine/issues/149)). A name collision is renamed to the lowest free `<name> (N)`.

## Changing it

- **Tests**: `Editor.Import.Test` (113 cases: steps, keys, settings, record, change detection, fixes) and `Editor.Import.Gltf.Test` (36 cases). A new code also shows up in `Engine.DiagnosticCodes.Test`.
- **Codes** are append-only. Add the next number, never reuse one.
- **Record format**: a field an older build does not know makes the record read-only there. Raise `ImportRecord::version` when the meaning of a field changes.
- **Key format**: a change to `makePartKeys` breaks the link between stored records and their parts. No record is stored yet, so it is still free today.
- **Next step**: build the factory and the service after design sections [8](../../topics/dcc-plugins-vcs/import-pipeline-design.md#8-factory-identity-and-the-registry) and [12](../../topics/dcc-plugins-vcs/import-pipeline-design.md#12-reimport). The service should pass `assets::materials::default_brdf_guid` as the default material and the record's overrides to `run`.
