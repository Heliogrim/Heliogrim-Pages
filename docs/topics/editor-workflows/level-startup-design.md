# Editor Startup, New Levels and the Viewport's View

**Status**: direction accepted by the owner 2026-12-28; details marked **Proposal** are open. No code.
**Marks**: **Ruled** = decided by the owner; **Read** = read in the code of master `3bbb302e4`; **Proposal** = my recommendation, not decided.

## 1. Intent

The scene the editor shows today is generated in code. It exists only so that there is something to look at after a start (owner, 2026-12-28). The editor needs a real way to open a level, to make a new one, and to look around in it without changing it.

- **Goals**: one path that opens a level, at start and from the menu; new levels from templates; a viewport view that is not part of the level.
- **Non-goals**: play mode ([#652](https://github.com/Heliogrim/Heliogrim-Engine/issues/652)), several open levels, a project browser, gizmos.
- **Failure would be**: a start that overwrites a level it could not read, or a level that changes because someone looked around in it.

## 2. Today (**Read**)

- `UniverseInit.cpp` loads the level file if there is one. If not, it builds a skybox, a directional light and a box in code and saves them at once. If loading fails, it shows the same generated level and does not save it.
- The scene viewport adds an "Editor Camera" actor to the root level on every start. Saving writes it to the file ([#643](https://github.com/Heliogrim/Heliogrim-Engine/issues/643)).
- A scene without a directional light gets no direct light, by design (`SceneView.cpp`, result of [#339](https://github.com/Heliogrim/Heliogrim-Engine/issues/339)). New levels are meant to get their sun from the template of the editor.
- Loading refuses an actor or component whose guid is already live (`Level.Structured.cpp`, R12).

## 3. Startup

The editor opens the first of these that works:

1. the level that was open last
2. the start level of the project
3. a new, unsaved level from the default template

A level that fails to load is reported, and its file is never written by the fallback. Nothing is saved until the user saves.

Start and "Open level" use the same function. Files are read and decoded before the world changes. How a large level is then published without one long frame is the runtime level load of [deferred changes 3.6](../concurrency-fibers/deferred-apply-design.md), which follows the path of cell streaming.

The order is **Ruled** (owner, 2026-12-28). Two things have no home yet:

- The last open level needs an editor setting that survives a restart. The providers of `Engine.Config` keep their values in memory only (**Read**).
- The start level belongs in the project descriptor of [#133](https://github.com/Heliogrim/Heliogrim-Engine/issues/133), which does not exist yet.

## 4. Templates

A template is an ordinary level asset that is marked as a template. The editor ships two:

| Template | Content |
|---|---|
| Default (**Ruled**, owner, 2026-12-28) | one directional light as the sun, a skybox |
| Empty | nothing |

- The renderer adds no hidden light. The sun is a normal actor: it can be edited and deleted.
- An empty level without direct light is correct, because the user chose it.
- No template contains a camera for the viewport (section 5).
- **Proposal**: a project can add templates of its own later; nothing in the format prevents it.

**A new level needs its own guids.** Two levels made from one template would otherwise share actor guids, and the second could not be opened beside the first. So making a level from a template is a load that gives every actor and component a fresh guid and changes the references between them. The loader already scans all guids of a load and resolves references after it (**Read**), so one table from old to new guid at that point should be enough (conclusion, not tried). [Play mode](play-state-design.md#52-guids) needs the same copy; it is built once. Cells are read in the flat layout, which takes its guids at another place; that part comes later.

## 5. The viewport's view

| | View of the viewport | Camera in the scene |
|---|---|---|
| What it is | position, rotation and lens, held by the viewport | an actor |
| In the hierarchy | no | yes |
| Saved | not in the level; last pose per level in the user's editor settings (**Proposal**) | in the level |
| Used by | the editor | the game, and later the viewport when it looks through it |

- Each viewport has its own view, so two viewports can look at one level from two places.
- Looking through a scene camera and switching between cameras is a mode of the viewport, added later. Moving a scene camera by flying is then a deliberate edit that can be undone.
- Reattaching a saved camera to the viewport was rejected: looking around would change the level.

**Read**: only `Viewport.cpp` and `EditorSceneViewportPanel.cpp` use the camera actor, for its two transforms and the lens. The picking and audio designs name the "viewport camera" as the listener and the ray source; both only need a pose.

**Existing levels** keep the cameras that were saved into them. **Proposal**: no automatic removal, since a camera with that name could be wanted; the user deletes them once.

## 6. Order of work

| Step | Content | Needs |
|---|---|---|
| 1 | Done (PR [#665](https://github.com/Heliogrim/Heliogrim-Engine/pull/665)): editor edits in a stage of the editor, with the temporary boot step ([#638](https://github.com/Heliogrim/Heliogrim-Engine/issues/638), W02.26) | nothing |
| 2 | The view of the viewport ([#643](https://github.com/Heliogrim/Heliogrim-Engine/issues/643)) | nothing |
| 3 | Load a level with fresh guids ([#659](https://github.com/Heliogrim/Heliogrim-Engine/issues/659)) | nothing; shared with [#652](https://github.com/Heliogrim/Heliogrim-Engine/issues/652) |
| 4 | Templates, one open path, startup order ([#660](https://github.com/Heliogrim/Heliogrim-Engine/issues/660)); removes the generated scene and the temporary boot step | 1, 2, 3; after or together with [#440](https://github.com/Heliogrim/Heliogrim-Engine/issues/440), which moves level load and save out of the boot code |
| 5 | Look through a scene camera, switch cameras ([#661](https://github.com/Heliogrim/Heliogrim-Engine/issues/661)) | 2 |

Steps 2 to 5 have no work ids yet.

## 7. Tests

- A level made from a template twice: no shared guid; a reference inside the template points at the actor of the same copy.
- Start with a broken level file: the error is shown, a new level opens, the file is byte for byte the same.
- Start, look around, save, start again: the number of actors does not change.
- The empty template opens and renders without a light and without an error.
