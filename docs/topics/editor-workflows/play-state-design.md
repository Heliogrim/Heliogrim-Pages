# Play, Pause and Stop in the Editor

**Status**: <span class="hg-status design">design</span> accepted by the owner 2026-12-28; points marked **Builder's call** were not discussed one by one. No code. Issue [#652](https://github.com/Heliogrim/Heliogrim-Engine/issues/652).
**Marks**: **Ruled** = owner, 2026-12-28; **Builder's call** = decided while writing, open to objection; **Read** = read in the code of master `db80c98aa`, not tested; **Tested** = seen in a throwaway test.

## 1. Intent

While a level is edited, its simulation must not advance. Since physics runs at real time, a sphere placed in the editor falls, and saving stores the fallen position.

- **Goals**: a placed sphere stays where it was placed and is saved there; play, pause and stop are reachable in the editor; after stop the level is as it was before play.
- **Non-goals**: fixed physics steps and long frames (engine loop design), the audio runtime, a single-frame step, live tuning during play (section 8).
- **Failure would be**: a play session that can damage unsaved work, or a common path (`GetUniverse()` in game code) that gets slower or harder to use.

## 2. Today

- The editor has two sessions with one universe each: the editor's own universe and the game universe. The level being edited lives in the game universe and is edited there directly (**Read**, `UniverseInit.cpp`).
- `PhysicsTickStage` steps every universe. `PhysicsReadbackStage` then writes the poses back into the components. The three actor tick stages run, but their bodies are still TODOs (**Read**).
- A sphere placed at y = 10 was at y = 5.098 after 60 steps, and also after saving and loading (**Tested**, with direct calls to physics and serialization, not through the stages or the save action).
- Without a step the position stays exact, but the readback still rewrites the pose; the stored rotation of a rotated sphere moved by about 3e-8 (**Tested**).
- Actor guids are held in one table per process. A second live actor with the same guid is an error, and loading refuses it. Component guids are checked against all live components as well (**Read**, `Registry.cpp`, `Level.Structured.cpp`).

## 3. The states

**Ruled**: three states, stopped, playing and paused.

| State | Game session shows | Simulation of that universe |
|---|---|---|
| Stopped | the edited universe | halted |
| Playing | the play copy | runs |
| Paused | the play copy | halted |

```hg-diagram
stateDiagram-v2
    [*] --> Stopped
    Stopped --> Playing: play (make the copy)
    Playing --> Paused: pause
    Paused --> Playing: resume
    Playing --> Stopped: stop (drop the copy)
    Paused --> Stopped: stop (drop the copy)
```

**Builder's call**: the engine knows only whether a universe simulates or not. The three states belong to the editor. An engine without the editor has no use for "stopped".

## 4. Where the state lives

**Ruled**: on the universe. A universe runs by default, so a game without the editor needs no change. The editor halts the edited universe.

**Ruled**: the editor's own universe keeps running. It can host previews that simulate something while the game universe is fully halted.

**Ruled**: the state covers everything that advances the game, not only physics.

| Halted with the universe | Always runs |
|---|---|
| physics step, pose writes of the physics readback, actor ticks (before, during and after physics), later scene audio | level changes, housekeeping, cell streaming, scene update and broadcast, rendering, UI, input, the editor camera, frame timing |

- **One place for the check** (**Builder's call**): simulation stages ask one shared function for the universes that simulate. A new simulation stage uses it and needs no check of its own.
- **The readback skips halted universes too.** Bodies that are added and removed between two readbacks no longer fill a buffer. The physics step still visits them, with a time step of zero: nothing moves, but Jolt frees the tree nodes of removed bodies only in a step, and without that a long editing session aborts (**Tested**).
- **The frame time is not touched.** Setting it to zero would freeze the editor camera too.
- **The state changes only between frames** (**Builder's call**): a change is a request that the `Teardown` stage applies, like level changes ([deferred changes](../concurrency-fibers/deferred-apply-design.md)). Otherwise one frame could step the physics and then skip the readback.
- **Scene audio** follows the [audio design](../audio/audio-runtime-design.md) (call A7) when it gets a link to the scene: a paused scene pauses its banks, global banks keep playing.
- A frame without a step still shows edits; the [scene change stream](../actors-and-scene/scene-change-stream-design.md) already plans for that.

## 5. The play copy

**Ruled**: play runs on a copy of the level in a second universe. The edited level is not touched. Stop drops the copy.

Rejected: playing in the edited level and restoring it on stop. The restore replaces every actor, so undo and selection lose their targets, and a failed restore loses unsaved work. Also rejected: a second process, which needs a way to talk to the running game.

### 5.1 Making it

1. Write the edited level into memory with the level serializer, including unsaved edits. No file is written.
2. Load it with fresh guids (5.2) into a new universe with its own scene.
3. Make that universe the current one of the game session.

If a step fails, play does not start, the error is shown and the edited level is unchanged. If the edited level carries records the serializer does not know, the copy lacks them; the editor warns about it.

**All levels of the edited universe are copied** (**Builder's call**), not only the root level. They share one table of guids, and references are resolved after the last level is loaded. Today's loader resolves them per level (**Read**, `Level.Structured.cpp`).

**The level must not change while the snapshot is taken.** Holding the claims of a save is not enough: property fields write directly, and "Remove" in the hierarchy destroys the actor directly, both without a claim (**Read**, `PropertyFields.hpp`, `SceneHierarchyView.cpp`). So play first turns all editing off (section 6) and waits for running actions, then takes the snapshot. An ordinary save has the same gap today; that is a separate issue.

### 5.2 Guids

**Ruled**: ids of the copy may be generated anew. The owner asked whether guids can collide: they can, because they are tracked per process (section 2).

- Every actor and component of the copy gets a fresh guid. One table from old to new guid is kept for the load; references inside the level are changed through it. Without that step a reference in the copy would point at the edited actor.
- The guid of the level itself stays, because cell streaming finds the cells of a level by it, and each universe has its own cell streaming.
- [Startup and new levels, section 4](level-startup-design.md#4-templates) needs the same load for levels made from a template. It is built once.
- **Cells streamed in during play** come from their files with the original guids. They must go through the same table, so for a partitioned level the table lives as long as the play session. Nothing streams in the running engine yet, so this is part of the first partitioned level that can be played, not of the steps below.
- The table is also what a later live link between the edited level and the copy would need (section 8).

Not chosen: one guid table per universe. It would avoid the new guids for play, but not for templates, and it changes the registry for everyone.

### 5.3 Reaching the right universe

**Ruled**: game code and editor code must be able to tell the two universes apart, and the normal gameplay universe stays the fast and easy path.

**Builder's call**:

- `GetUniverse()` does not change. It returns the current universe of the game session: the edited one while stopped, the copy during play. Game code needs nothing new and pays nothing.
- The editor engine holds the edited universe and offers it through its own accessor. The three spawn actions, both save shortcuts and the undo path use it, whatever the state is.
- During play the edited universe is in no session, so no stage visits it. It is neither simulated nor rendered and costs only memory.
- When the editor closes during play, both universes are removed.

## 6. The editor during play and pause

**Ruled**: editing is off for now, to be revisited (section 8).

| Part | Playing and paused |
|---|---|
| Viewport, hierarchy, cells, properties | show the copy; properties are read-only |
| Spawn, delete, undo, redo | disabled |
| Save, save all | work and always store the edited level |
| Selection | belongs to the copy; the selection from before play returns on stop |
| Undo history | unchanged by play |

- Hierarchy, cells and properties follow the scene the editor model names, so play and stop set it to the new universe.
- The viewport does not follow the model. It gets its universe and camera once and keeps them (**Read**, `EditorSceneViewportPanel.cpp`, `Viewport.cpp`), so play and stop must point it at the new universe as well.
- **Builder's call**: play, pause and stop sit in the header bar as buttons from the design system, with shortcuts. The exact place, icons and keys are agreed with the owner on a mockup before that step is built.
- A running play session keeps running under a modal dialog, and during play only errors appear as toasts. Both are fixed in the [UI kit design](../vector-ui-uikit/uikit-design.md).

## 7. Order of work

| Step | Content | Needs |
|---|---|---|
| 1 | State on the universe, shared function for the simulating universes, physics, readback and actor stages use it, the editor halts the edited universe | nothing |
| 2 | Load a level with fresh guids | nothing; shared with [startup and new levels](level-startup-design.md) |
| 3 | Play and stop on the copy, the accessor for the edited universe, buttons, panels read-only | 1, 2, and the view of the viewport from [startup and new levels, section 5](level-startup-design.md#5-the-viewports-view), as today's viewport camera is an actor in the level |
| 4 | Pause | 3 |

Step 1 fixes the falling spheres and the wrong saves by itself, and nothing in it is replaced later. Until step 3, physics cannot be watched in the editor.

Before step 3 the time to copy a large level is measured. Users of Unreal report long starts on large maps, and the copy has the same shape. The first version may block the editor while it copies; the owner decides with the numbers whether loading over several frames is needed.

No work package covers this yet. The steps have no work ids; the owner assigns them.

## 8. Open and to revisit

### Open for the owner: view and input during play

Does play look through the free view of the editor or through a camera of the scene, and does the game receive keyboard and mouse? **Proposal**: the free view and no game input in step 3. The actors do not tick yet, so there is nothing to control. The game view then follows with scene cameras ([startup and new levels, section 5](level-startup-design.md#5-the-viewports-view)) and input. This does not affect steps 1 and 2.

### To revisit: edits during play

Owner's idea, 2026-12-28: allow edits in the original level and replicate them into the live view, so that an edit is visible at once. Not decided. Known pitfalls:

- An edit and the simulation may write the same value, such as the position of a falling body.
- An edited actor may no longer exist in the copy, or the copy may have actors the level never had.
- Each edit needs the guid table and a change record. The transactions of actions v2 (W45.1) would provide the record.
- Cost per edit, and for keeping the table during play.

## 9. Tests

- Step 1: a halted universe keeps the exact position and rotation of a placed sphere over many frames, also when rotated; a new universe simulates by default; halting one universe does not halt another; a halted universe with active bodies runs for long without filling the event buffer; an edit in a halted universe still reaches the physics body.
- Step 2: a level and its copy are live together without a shared guid; a reference inside the copy points into the copy.
- Step 3: after play, simulation and stop the edited level serializes to the same bytes as before; saving during play stores the edited level; undo works after stop; a failed copy leaves the editor stopped.
- Step 4: a paused copy does not move and continues from the same state.

## 10. What other engines do

Checked 2026-12-28 on the linked pages.

| | Unreal | Unity | Godot |
|---|---|---|---|
| States | [play, simulate, pause, single step](https://dev.epicgames.com/documentation/en-us/unreal-engine/playing-and-simulating-in-unreal-engine) | [play, pause, step](https://docs.unity.com/en-us/engine/6000.0/manual/unity-editor/editor-windows-views-reference/game-view) | [run, suspend, next frame](https://github.com/godotengine/godot/pull/97257) |
| Level | [a duplicate; the editor's world is untouched](https://dev.epicgames.com/documentation/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine) | [in place, with backup and reload](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/code-reload-serialization/code-reloading-editor/configurable-enter-play-mode-details) | [separate process](https://github.com/godotengine/godot/blob/master/editor/run/editor_run.cpp) |
| Edits during play | lost, unless "Keep Simulation Changes" is used | lost on stop | [the running game can be changed remotely](https://docs.godotengine.org/en/stable/tutorials/scripting/debug/overview_of_debugging_tools.html) |

Not established: undo and saving during play in Unreal. The engines' source was not read for Unreal and Unity.
