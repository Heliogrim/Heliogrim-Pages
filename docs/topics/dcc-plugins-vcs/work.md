# Work: DCC Live Link, Plugins, VCS

**Systems** S49, S50, S51 · **Issues** [#129](https://github.com/Heliogrim/Heliogrim-Engine/issues/129), [#130](https://github.com/Heliogrim/Heliogrim-Engine/issues/130), [#131](https://github.com/Heliogrim/Heliogrim-Engine/issues/131) · **Track** D · **Milestone** M3 to M4
**Status**: <span class="hg-status summary">plan</span>. Work breakdown for [DCC, plugins, VCS](index.md).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).

## Cross-reference

| Existing input | What it already settles | Still open or in tension |
|---|---|---|
| `Editor.Graphics.Loader` (assimp), `AutoImportAction`, issue #146 (archive kind problem in the import action) | Import exists; #146 is fixed (2026-12) | The translator pipeline replaces the action's internals; #146 is folded into W49.1 |
| [Serialisation work](../serialization-and-reflection/work.md) S41 | Text manifest, LFS pointers, blob store | VCS diff and lock targets |
| [Reflection work](../serialization-and-reflection/work.md) S09 | Module-init registration | Plugins register through it |
| [Editor workflows work](../editor-workflows/work.md) S46 | File watcher shared | `Engine.Filesystem.Watcher` owned there, consumed here |
| [Animation work](../animation/work.md) | Asset formats for skeleton and morphs | glTF translator fills them |
| [Build work](../build-and-deploy/work.md) S53 | Engine SDK | Same-toolchain plugins link against it |
| [Hot reload work](../visual-scripting-hmr/work.md) | Module boundary | Editor plugins may hot reload later (Godot's `reloadable` flag as precedent) |

## Architecture

- **Bundles**: new `Editor.Import` (`Translator`, `Pipeline`, `Factory`, sidecar settings, reimport), `Editor.Import.Gltf`, `Editor.Import.Fbx` (ufbx), `Editor.Livelink` (socket service, Blender add-on in `tools/blender`), new `Engine.Plugin` (descriptor, discovery, phases, C-ABI table) and `Editor.Plugin` (editor registration), new `Editor.VCS` (`VcsProvider`, Git and LFS implementation, status in the asset browser).
- **Provides**: deterministic, GUID-preserving import; live transforms and animation; plugin loading; VCS status, lock, diff, submit.
- **Consumes**: Background fibers (S02), diagnostics (S05), watcher (S46), residency for hot swap (S03), physics shapes (S34), SDK (S53), manifest and LFS pointers (S41), canvas and uikit for panels (S42, S43).

## Code design

| Type | Contract |
|---|---|
| `Translator` | Format to `NeutralScene` (nodes, meshes, skins, morphs, animations, materials, cameras); glTF 2.0 first, FBX via ufbx, OBJ; USD later. |
| `ImportPipeline` | Ordered, user-extensible steps over `NeutralScene` with `ImportSettings` sidecar (text, S41); diagnostics per step. |
| `AssetFactory` | Produces engine assets with stable GUIDs; reimport replaces content and keeps GUID, sidecar settings and user overrides; dependent-asset diagnostics on skeleton or morph changes. |
| `ReimportPolicy` | Watcher events debounced with stable-size checks; GPU resources and Jolt shapes hot-swap through residency and the physics scene system. |
| `LivelinkService` | Local socket; messages for transforms, camera, animation; applied as non-undoable preview state; Blender add-on first. |
| `PluginDescriptor` | Text (S41 format): name, version, modules `{ type Runtime, Editor, Developer; phase }`, dependencies, content flag; discovery in engine, project and user folders. |
| `PluginLoader` | Phases aligned with boot (before modules, after core, after editor UI); same-toolchain tier links against the SDK; binary tier crosses `PluginAbiTable { magic, size, version, fn pointers }` and never passes `Rc` or `Arci`. Version mismatch is a diagnostic. |
| `SamplePlugin` | One panel and one importer; a CI target. |
| `VcsProvider` | `status`, `lock`, `unlock`, `revert`, `diff`, `submit`; `GitLfsProvider` first using the LFS locking API; binary merge refused with a diagnostic naming both versions. |

Placement: `Editor.Import/{Translator,ImportPipeline,AssetFactory,ReimportPolicy}`, `Editor.Import.Gltf/`, `Editor.Import.Fbx/`, `Editor.Livelink/`, `tools/blender/heliogrim_livelink/`, `Engine.Plugin/{PluginDescriptor,PluginLoader,PluginAbiTable}`, `Editor.VCS/{VcsProvider,GitLfsProvider}`. Tests: Blender save refresh within the stated time; sample plugin load and version rejection; LFS lock on edit; text diff opens.

## Work chunks

### W49.1 Import pipeline design · design · done (accepted 2026-12-05)

- **Goal**: translator, pipeline, factory, sidecars, reimport policy, watcher use, hot swap, closing #146; assimp format audit (keep, drop) and the editor-only rule for format libraries; the runtime representation per asset type agreed with W53.1 (Q49.1).
- **Output**: [import pipeline design](import-pipeline-design.md) (accepted 2026-12-05, owner calls 1 to 11 in its section 17); plan `docs/superpowers/plans/2026-12-05-import-pipeline.md` (engine checkout, untracked).
- **Questions**: Q49.1 decided 2026-12-05 (owner): FBX through `ufbx` only, no Autodesk SDK; W49.1 audits assimp's formats and drops it by default unless a needed format has no other path (OBJ gets its own translator in W49.3).
- **Ready 2026-12-05**: the W03.7 texture storage rulings (texture storage design section 14) fix the texture format import writes. W01.7 does not gate this chunk (asset guids resolve inline, W01.7 call 9); a scene, prefab or level built from a glTF hierarchy is a later step. Check: placement of re-importable assets whose content streams from an external container (texture storage call 17).

### W49.2 Implement glTF translator, pipeline, factory, reimport · execute · in progress (translator, steps and record on `master`; factory and reimport open)

- **Result so far**: the pipeline core is on `master` (PR [#406](https://github.com/Heliogrim/Heliogrim-Engine/pull/406) 2026-12-08, record edits and diagnostics PR [#421](https://github.com/Heliogrim/Heliogrim-Engine/pull/421) 2026-12-15): neutral scene, glTF translator with skins, morphs and clips, the steps, the import record with change detection, `applyFix`. Only tests use it: there is no asset factory, no import service, no package write of the record, and the editor still imports through assimp. [#146](https://github.com/Heliogrim/Heliogrim-Engine/issues/146) and [#315](https://github.com/Heliogrim/Heliogrim-Engine/issues/315) are closed; [#149](https://github.com/Heliogrim/Heliogrim-Engine/issues/149) is open for the hard guid collision, [#362](https://github.com/Heliogrim/Heliogrim-Engine/issues/362) for the unchecked mesh indices of the assimp path. System page: [Import pipeline](../../systems/import-pipeline/index.md).
- **Order**: watcher-driven reimport joins after W46.2.

- **Done when** (narrowed 2026-12-05, design call 9): saving a glTF and reimporting refreshes mesh, textures and materials with GUIDs, settings and overrides kept; skins, morphs and clips are parsed into the neutral scene; #146, #149, #315 and #362 closed.

### W49.3 FBX through ufbx and OBJ · execute · after W49.2

### W49.5 Skeleton and clip assets from import · execute · after W49.2, W36.1

- **Done when**: a glTF with skins, morph targets and animations imports skeleton and clip assets that play in the animation system; reimport keeps their GUIDs. W36.2 depends on this chunk.

### W49.4 Blender live link · execute · after W49.2

- **Done when**: a live-linked camera moves the viewport; transforms stream for look development.

### W49.6 Texture codecs: KTX reader, BCn decode and encode · execute · after W49.2 (no chunk exists yet for these pieces; proposed 2026-12-07)

- **Goal**: the editor-only codec set the texture import needs. Rulings (owner 2026-12-07, D4 research (engine-checkout notes, not published)): drop gli, DDS and Compressonator; own minimal KTX1 and KTX2 reader with zlib (KTX is a rare source, keep the reader small); `bcdec` for BCn decode, wrapped with bounds checks and fuzzed; own BC4 and BC5 encoder; vendor `basis_universal` for the BC7 encoder (UASTC and BC6H are not offered). Supercompressed KTX2 (Zstd, ZLIB, BasisLZ, UASTC) stays refused with a diagnostic ([texture storage](../storage-streaming/texture-storage-design.md#14-owner-calls) call 20 (a)); no zstd is vendored now.
- **Done when**: PNG, JPEG, TGA, EXR, HDR and plain BCn KTX1 and KTX2 import; BC4, BC5 and BC7 encode round trip within stated error; a supercompressed KTX2 gives a diagnostic; the licence read for `bcdec` and `basis_universal` is recorded.

### W49.7 Import and reimport UI · execute · after W49.2, W49.3, W49.6, W42.1, W42.2, W42.3, W43.1, W43.10, W43.13

- **Goal**: the import dialogs and reimport prompts of [editor UI design](../editor-ui/editor-ui-design.md#7-import-dialogs) section 7 on the pipeline of the [import pipeline design](import-pipeline-design.md). Rulings 2026-12-07 (audit C1 to C8, D1 to D8; rulings (engine-checkout notes, not published)) are binding.
- **Dependencies** (owner 2026-12-07): (1) the UI reflow work: canvas migration of Reflow (W42.2) with the layout protocol and inputs (W43.1, W43.10), dialogs (W43.13); (2) a render system with every 2D primitive the screens need: primitive set (W42.1), canvas backend (W42.2), text and MSDF (W42.3). No chunk is named for "all screens' primitives"; W42.1 fixes the set, so the screen list here is an input to it (open dependency). Backend pieces are W49.6.
- **Texture card** (C1 research (engine-checkout notes, not published) section 4):
  - Storage dropdown, default Lossless. When the source encoding is supported internally, an extra entry "<Encoding> (Keep Source)" is offered and is the default. Named entries: Lossless, BC4, BC5, BC7. A project setting names the default encoding when Keep Source is unavailable.
  - Mip filter dropdown: Box (default), Kaiser. Toggles: renormalise, alpha coverage. Mixed selections show `mixed`.
  - Result line (stored form and origin), size estimate (raw exact, stored with `~`), and needs-a-look dots for lossy source, forced GPU decode, float32 HDR, NPOT, and a Keep Source without mips.
  - Supercompressed KTX2 is refused with a diagnostic. No DDS.
- **Model**: axis schema (up, forward, handedness, unit) through the shared `makeModelSchema()`; glTF settings schema with no orientation or unit fields; OBJ and other formats without metadata get the manual axis form (C7 and C8 research (engine-checkout notes, not published)) with an arbitrary axis orientation. `.blend` is out of scope.
- **Reimport** (C4 scope (engine-checkout notes, not published)):
  - First disk-change reimport shows the confirmation with "Don't show again". The suppression applies only to complete changes (every part maps to a known asset; nothing added, removed or renamed). Any other change asks again. Manual reimport and settings change stay in the context menu.
  - The checkbox UI that sets `PartEntry.excluded` (Q5): excluded parts show unchecked and are not reported as added.
  - The frost dot compares against schema defaults (no project-defaults store yet).
  - `FontTranslator` emits its part key through the same path as other parts; the neutral scene has no font kind.
  - Scan cost: a full translate per changed source is the shortcut; add a key-only fast path if scans of large sources stall.
- **Audio**: in scope; its import menu follows the model import and is designed in a later step (D8). Referenced only; settings and open points stay in the C7 and C8 research section 4.
- **Done when**: a texture, an OBJ and a glTF import through the dialogs with the stated defaults; a disk change prompts once, then respects "Don't show again" only for complete changes; an excluded part stays unchecked across reimport without an added-part report.

### W50.1 Plugin system design · design · after W09.1, W53.1

- **Goal**: plugin package shape (source plus assets, built locally against the installed engine, user-editable), discovery and load in editor and game, dependency and version rules; the layering keeps room for a C-ABI tier without building it (Q50.1).
- **Output**: `architecture/plugin-system-design.md`; plan.
- **Questions**: Q50.1 (decided).

### W50.2 Implement descriptor, discovery, phases, same-toolchain tier, sample plugin · execute · after W50.1, W53.2

- **Done when**: the sample plugin loads in editor and game and is rejected on version mismatch with a diagnostic.

### W50.3 Binary C-ABI tier · execute · after W50.2, only if Q50.1 says first release

### W51.1 VCS integration design · design · after W41.1

- **Output**: `architecture/vcs-integration-design.md`; plan.
- **Questions**: Q51.1 (decided: not now).

### W51.2 Implement Git and LFS provider, status, lock, diff · execute · after W51.1, W41.2, W43.3 (asset browser)

- **Done when**: the asset browser shows Git status; editing a binary asset takes an LFS lock; a text asset diff opens.

## Decisions (2026-11-08)

| ID | Decision |
|---|---|
| Q49.1 | FBX through `ufbx` only; no Autodesk SDK. glTF stays the primary interchange format. The vendored assimp has its own FBX reader under BSD-3, so licensing is not the problem; its FBX coverage (animation, newer binary versions) and speed are. W49.1 states whether assimp stays for any format once the own glTF translator and `ufbx` cover the importer's use, or is dropped. |
| Q49.1 (addendum) | Format libraries (assimp, `ufbx`, image and audio decoders) are editor-only dependencies; the runtime never links them. W49.1 audits which of assimp's formats the project needs and which can go. Distribution builds cook every source asset into one unified runtime representation per asset type and use case (the `CookStep` of [build and deploy](../build-and-deploy/work.md), content-addressed through S41); W49.1 and W53.1 state the runtime format per asset type together so import and cook agree. |
| Q51.1 | Perforce is not mandatory right away; the provider API leaves room for a Perforce provider later. |
| Q50.1 | Same-toolchain plugins only; no binary C-ABI table is built, the layering merely leaves room for one. The owner's model: plugins reach the user through a store or shop inside the editor as source packages (code plus assets) that are compiled locally against the installed engine, and the user is free to edit the pulled code. W50.1 designs the package shape and local build; the store flow is a later editor chunk. |

## Questions for the owner

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q49.1 | FBX: ufbx only, or also the Autodesk SDK (licence) for compatibility? | W49.1 | **Decided 2026-12-05**: ufbx only; assimp audited, dropped by default |
| Q50.1 | Binary C-ABI plugin tier in the first release, or same-toolchain only? | W50.1 | Same-toolchain only; the ABI table is designed, not built |
| Q51.1 | Perforce provider planned at all? | W51.1 | Not planned; provider API leaves room |
