# Work: Vector Canvas and Uikit

**Systems** S42, S43 · **Issues** [#122](https://github.com/Heliogrim/Heliogrim-Engine/issues/122), [#123](https://github.com/Heliogrim/Heliogrim-Engine/issues/123); absorbed #10 to #17, #22, #25 to #37, #39, #41, #43, #44, #74 · **Track** D · **Milestone** M3 (start when S12 exists)
**Status**: <span class="hg-status summary">plan</span>. Work breakdown for [Vector UI and uikit](index.md).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01); [canvas primitives and tiled compute rasteriser](canvas-primitives-exploration.md) (2026-12-09).

## Cross-reference

| Existing input | What it already settles | Still open or in tension |
|---|---|---|
| Viewport and MSDF notes (memory, 2026-10-29) | Canvas is an all-shape 2D renderer; tiled compute rationale; failure criteria (slower than today, cannot draw all elements, no quality gain); acceptance: current UI on both paths with frame times and diff; animation goals and the notification-card benchmark; backdrop effects need a backdrop pass | Brainstorm paused before design; nothing built |
| Issues #11 to #17, #26, #41 | Primitive list, icon atlas, text shaping | Become the canvas command set |
| Issues #10, #22, #39, #43, #44, #74 | Invalidation, data provisioning, contexts | S43 layout protocol and invalidation |
| Issues #25, #27 to #37 | Widget list | S43 widget set |
| Modules page layer violation | Reflow includes `GFX` and `Render.Scene` | The canvas backend absorbs the dependency |
| [Localisation work](../localization/work.md) | Font fallback, ICU size | `TextService` is shared |
| [Editor workflows work](../editor-workflows/work.md) S54 | Semantic tree drives tests | Defined here |

The editor input widgets (`Editor.UI/Widget/Input/*`) are committed on `feat/wip` and touch S43's widget set; `MainEditorView` no longer exists. [Uikit: editor widget review](uikit-exploration.md) (W43.0) gives a recommendation per file.

## Architecture

- **Bundles**: new `Engine.Canvas` (command interface, scene encoding, animation values) with backends `Engine.Canvas.Render.Quads` (instanced SDF quads) and `Engine.Canvas.Render.Tiled` (compute binning, coarse and fine) and `Engine.Canvas.Text` (`TextService` over HarfBuzz, FreeType, Unicode algorithms; glyph caches). `Engine.Reflow` draws through `Engine.Canvas` only; `Engine.Reflow.Uikit` completes molecules and organisms; new `Engine.Reflow.Semantics` (semantic tree, UI Automation provider).
- **Provides**: 2D drawing for editor, in-game UI and world planes; shaped text; animations; widget set; semantic tree.
- **Consumes**: compute pipelines (S12), render graph fragments (S14), input contexts (S39), reflection for bindings (S09), localisation (S52).

## Code design

| Type | Contract |
|---|---|
| `CanvasCommand` | `{ Shape (box, rounded box, line, circle, arc, triangle, path), Style (fill, stroke, shadow, glow, opacity), Transform, Clip, LayerEffect (backdrop blur), TextRun, Icon }`; encoded into a per-frame command stream; no vertex buffers built by callers. |
| `CanvasBackend` | Interface over the command stream; `QuadBackend` (baseline) and `TiledBackend` (compute) selected by config; both must pass the same golden set. |
| `AnimatedValue<T>` | Curve, duration, transition; the canvas re-encodes commands per frame; ties to Reflow invalidation with repaint boundaries. |
| `TextService` | `itemise`, `shape`, `break`, `fallback`; glyph cache classes: hinted bitmap for small editor text, MSDF for large and in-world text; fonts and fallback chains from S52. |
| `IconAtlas` | #26; MSDF icons in one atlas. |
| `LayoutProtocol` | Constraints down, sizes up; explicit invalidation with repaint boundaries; stable node identity. |
| Widgets | Inputs (#27 to #36), lists and trees with virtualisation, tables, tabs, docking, dialogs, menus (#37), notifications, tooltips; built from atoms; theme tokens (#74). |
| `SemanticNode` | `{ role, name, state, actions }` per widget; feeds UI Automation, the test driver (S54), localisation tooling. |
| `Observable<T>` | #22; signal model with stability-based skipping. |

Placement: `Engine.Canvas/{CanvasCommand,CanvasBackend,AnimatedValue}`, `Engine.Canvas.Render.Quads/`, `Engine.Canvas.Render.Tiled/`, `Engine.Canvas.Text/TextService`, `Engine.Reflow.Semantics/`. Tests: canvas goldens through the GPU harness; shaping samples (Arabic, Devanagari); notification-card benchmark on both backends; 100k-row list scroll; screen reader smoke test.

## Work chunks

### W42.0 Finish the canvas brainstorm · explore · ready

- **Goal**: resume the paused brainstorm with the recorded answers: day-one primitive scope, backdrop effects, animation API, acceptance scenario; confirm the Slug licence status before any outline path; estimate ICU and HarfBuzz footprint.
- **Output**: `architecture/canvas-exploration.md`.
- **Questions**: Q42.1, Q42.2.

### W42.1 Canvas design · design · after W42.0, W12.2

- **Goal**: command interface, primitive set checked against issues #12 to #17 (Q42.2), two backends, text service, glyph caches, animation values, Reflow integration and the `GFX` dependency move.
- **Output**: `architecture/canvas-design.md`; plan (quad backend first, text service second, tiled backend third).

### W42.2 Implement canvas with the quad backend and migrate Reflow · execute · after W42.1

- **Done when**: the editor draws every widget through the canvas on the quad backend; Reflow no longer includes `GFX`.

### W42.3 Implement the text service · execute · after W42.2

- **Done when**: Arabic and Devanagari samples render correctly; small text uses hinted bitmaps, large text MSDF.

### W42.4 Implement the tiled compute backend and run the acceptance comparison · execute · after W42.2, W42.6, W12.2

- **Done when**: both backends render the current UI; frame times and a visual diff are recorded; the compute path ships or is closed by the failure criteria.
- **Owner input (2026-12-08)**: the compute backend is an uber-shader: one shader fed by binned tiles, sorted by shape type (wavefront efficiency, fewer masked lanes) and by instance group (composed, merged or cut shapes). Device-generated commands are not needed for it; this supersedes the per-shape-type DGC routing of [pipeline kinds 7.3](../accel-lang/pipeline-kinds-design.md#73-vector-ui-as-the-reference-case), which stays as a deferred option.
- **Stages (2026-12-09)**: [canvas primitives exploration, section 4](canvas-primitives-exploration.md#4-tiled-compute-rasteriser-recommended-setup): per-kind encoder streams, `bin_count`, `scan`, `bin_scatter`, `tile_sort` fused with `ptcl_build`, then the `fine` uber shader walking each tile's command list (kind branch uniform per workgroup), optional `composite`; dirty tiles via `vkCmdDispatchIndirect` (Q42.6, decided). ASL: B10 tile size, B6 for binning (B1 optional). First draft: [uber-shader draft](canvas-uber-shader-draft.md).

### W42.5 Animation values and the notification-card benchmark · execute · after W42.2

### W42.6 Primitive set: records, ASL evaluators, goldens · execute · after W42.1

- **Goal**: the primitive set of the [canvas primitives exploration](canvas-primitives-exploration.md#1-primitives-the-accepted-screens-need): rounded box (per-corner and elliptic radii, bulk-rect path), circle, ellipse, point, ring and arc, line with caps, polyline with joins, dashes, quadratic Bézier (exact) and cubic (flattened on the CPU, Q42.4 decided), open curve with filled area, triangle and convex polygon, closed path with non-zero and even-odd fill. One record format and one ASL evaluator library shared by the quad fragment shader and the tiled fine shader.
- **Issues**: #12, #13, #14, #15, #16, #17; polygons and paths from #11.
- **Done when**: every primitive has a golden on the quad backend through the GPU harness, including stroke, dash and cap variants; the editor screens' shapes in section 1 of the exploration all render.

### W42.7 Composition: boolean groups, clip stack, opacity layers · execute · after W42.6

- **Goal**: groups combined on signed distance (union, subtract, intersect, smooth union) and converted to coverage once; rounded-rect clip stack; opacity layers (depth 4). See [section 4.5](canvas-primitives-exploration.md#45-groups-clips-layers).
- **Issues**: #11.
- **Done when**: goldens for a knocked-out status icon (subtract), a union with a shared anti-aliased edge, nested rounded clips and a faded group; same goldens on both backends once W42.4 lands.

### W42.8 Paint and effects: gradients, patterns, shadows, backdrop layer · execute · after W42.6

- **Goal**: linear, radial and conic gradients (up to 8 stops); checker, hatch and grid patterns; analytic rounded-box shadow and erf glow for other shapes; inset border and focus ring; then the backdrop layer split with a blur pass (second step; v1 scrim is a plain dim, Q42.5 decided). See [section 4.6](canvas-primitives-exploration.md#46-effects).
- **Issues**: #11, #13.
- **Done when**: popup shadow, focus ring, accent bar, checker behind alpha and a gradient-filled plot match their mockups in goldens; backdrop step after the first one ships.

### W43.0 Review uncommitted editor widget work · explore · done

- **Goal**: read the uncommitted `Editor.UI/Widget/Input/*` and `MainEditorView` files in the engine checkout; decide what moves into uikit and what is editor-specific.
- **Output**: a short note in `architecture/uikit-exploration.md` and a recommendation per file.
- **Result (2026-11-20)**: [Uikit: editor widget review](uikit-exploration.md). The input widgets were committed in the meantime, and `MainEditorView` is gone. Six input widgets, their attribute and event headers, and eight tests move to `Engine.Reflow.Uikit`/`Engine.Reflow` almost as-is (W43.2 inputs). `InputAsset` and `InputBindingProvider` stay editor (W46, W39.1). Only a minimal `initDefaultUi` goes into [#209](https://github.com/Heliogrim/Heliogrim-Engine/issues/209); the context-menu prototype is kept as W43.3 reference, and the bench tweaks are an owner call. Proposals, not owner decisions.

### W43.1 Uikit design · design · after W43.0, W42.1

- **Goal**: layout protocol and invalidation (#39, #43, #10: today prefetch and compute run over every widget on both axes every frame), stable identity, widget set, theming tokens, semantic tree, accessibility, data provisioning (#22).
- **Output**: `architecture/uikit-design.md`; plan grouped by issue cluster.
- **Questions**: Q43.1.

### W43.2 Implement invalidation protocol and inputs (#27 to #36) · execute · done (runtime core [PR #205](https://github.com/Heliogrim/Heliogrim-Engine/pull/205) 2026-11-19; inputs [PR #247](https://github.com/Heliogrim/Heliogrim-Engine/pull/247) merged into `master` 2026-11-24, `3c985ce28`)

- **Done when**: an unchanged frame lays out no widget (#10), render-version propagation stops early (#43), and the input widgets are uikit components.
- **System page**: [Uikit](../../systems/uikit/index.md)
- **Result (runtime core, 2026-11-18)**: [uikit design](uikit-design.md) migration step 1. Nine signed commits on `feat/reflow-runtime-core`, rebase-merged into `feat/wip` on 2026-11-19 (nine commits on `2795a882`, head `d1bd944e`); #10 and #43 closed:
    - **Subtree skipping:** an `eSubtreePending` bit lets prefetch and compute skip clean subtrees.
    - **Layout boundary:** a `BoxLayout` with absolute `min == max` on both axes stops upward propagation.
    - **Phase-typed attributes:** `ReflowPhase` lives in `Engine.Reflow`, and `AttributeOwnerLink` plus `AttributeBatch` mark the owning widget.
    - **Render-version early exit:** propagation stops at the first ancestor that already has the version. When the u16 tick wraps, every widget's versions reset, so the tree renders fully once every 2^16 ticks.
    - **Numbers (Debug, live editor):** the idle reflow tick is ~1.1 ms on the base and 60 to 90 µs on the branch, with 0 layout calls in idle frames. What remains is the O(n) ticker walk.
    - **Tests:** Engine.Reflow.Test 86 pass, 1 skip that is older than the branch.
    - **Still open:** the input widgets (#27 to #36) are not uikit components yet. Leaf writes (`get<>().update()`, `DataWatcher`) still mark by hand, which is a `shortcut:` until the step 2 bindings. Asset-browser scroll is broken on the base too (#204, fixed 2026-11-24).
- **Result (inputs, 2026-11-24)**: two commits off `master` `286b99d23`, merged as PR #247:
    - **Reflow:** `InputDataAttributes` into `Engine.Reflow.Attributes/Data/Base`, `InputChangeEvent` into `Engine.Reflow/Event`, its name into `ReflowEventNames` (out of `EditorUiEventNames`).
    - **Uikit:** `InputText`, `InputFloat`, `InputIntegral`, `InputToggle`, `InputVec` into `Engine.Reflow.Uikit/Molecule/Input`, namespace `engine::reflow::uikit`; hand marks kept until step 2. Callers `PropertyServiceInit` and `InputAsset` updated.
    - **Tests:** four input cases moved to `Engine.Reflow.Test` (90/90 pass); `Editor.UI.Test` keeps `InputAsset` (4 pass, 2 older skips).
    - **Owner rulings (2026-11-24):** `InputSelect` stays editor; it opens its popup through the editor `MenuBuilder`/`Menu` (a coupling W43.0 missed) and moves with menus in W43.3. The missing widgets (#31 text area, #33 checkbox, #34 switch, #36 radio group) are built in W43.3.
    - **Review:** `/review-branch`: style, drift, security, correctness clean; the major (duplicate test helper) fixed and squashed (head `eddc0fbdf`, 90/90 on a cold worktree build). Open minor: the `Editor.UI.Test` fixture copies the reflow one (older than the branch, no shared test-support home yet). [PR #247](https://github.com/Heliogrim/Heliogrim-Engine/pull/247) merged into `master` 2026-11-24 (`d1fb0d997`, `3c985ce28`); worktree and branch removed.

### W43.3 Implement lists, trees, tables, docking, dialogs, menus, notifications · design · done 2026-11-24 (split into W43.5 to W43.14)

- **Result (2026-11-24)**: split session with the owner, builder-checked: [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24). The owner's pain is everyday editing (no caret or field feedback, no drag and drop onto fields, flat asset pickers); docking, dialogs and notifications shape the shell and are designed first. Owner rulings: widgets may be redesigned; look and brand come later through theme tokens; the authoring core lands before the inputs; asset fields show type icon and name, thumbnails are W43.14.

### W43.4 Semantic tree and UI Automation provider · execute · after W43.2

- **Done when**: a screen reader reads the main panels; a workflow test drives a dialog through the tree.

### W43.5 Shell model: layers, modality, focus, docking, dialogs, notifications · design · done 2026-11-25 (accepted; W43.6 plan written)

- **Goal**: Layer stack, modality, focus scopes and tab order, popup anchoring, global drag state, dock tree, dialog and notification contracts. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: design section accepted; plan for W43.6.
- **Result (2026-11-24)**: brainstorm with the owner, prior-art research ([editor shell prior art](../../sources/research-editor-shell.md), search summaries only) and a builder check: [Shell model](uikit-design.md#shell-model-w435-2026-11-24). Owner rulings: one main window by default, per-user layout remembering every panel's window, dock place, collapsed state and window monitor; documents open where their kind last lived, as a new tab; modal dialogs lock the whole editor; toasts bottom right of the main window with history in the footer; Ctrl+S per editor, Ctrl+Shift+S all, Ctrl+W focuses the next tab. Multi-window scene rendering split out as W43.15. Accepted by the owner 2026-11-25; W43.6 plan in the engine checkout (`docs/superpowers/plans/2026-11-25-routing-focus-core.md`, untracked).

### W43.6 Routing and focus core · execute · done 2026-11-26 (on `master`, [PR #253](https://github.com/Heliogrim/Heliogrim-Engine/pull/253))

- **Goal**: Section 9 router replaces the dispatcher; panels ported; router-set states; tab order, modality, layer stack. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: Tab cycles property inputs; a popup blocks input below and returns focus on close.
- **System page**: [Uikit](../../systems/uikit/index.md)
- **Result (code, 2026-11-25)**: 16 commits on `feat/routing-focus-core` off `master` `9f18ed0f7` (local, not pushed), plan executed task by task with a review per task. `EventRouter` replaces `EventDispatcher`: hit path over ordered layer bands, tunnel and bubble with replies, pointer capture across windows, router-set hover and press, focus scopes with Tab order and focus restore, anchored popups with chaining, application-wide modals with queue and nesting; editor panels are focus scopes; `InputSelect` and context menus open as popups. Tests: Engine.Reflow.Test 146/146 (56 new), Editor.UI.Test 6 pass. Branch review: no blockers, 9 major groups.
- **Result (review fixes, 2026-11-25)**: the owner had every review finding fixed or ruled out; fixes folded into the commits that introduced the code (17 commits). Fixed: a select flipped over its own field closed on every option click; the release of a dismissing click still clicked what lay below; focus could land on an unmounted or foreign widget; hover handling kept a pointer across handlers that (un)register windows; menu items and selects closed popups on a destroyed manager at shutdown; presses are per mouse button; a release outside every window reaches its owner; opening a modal ends the pointer capture; an Escape that closes a modal keeps the uncovered popups. Tests: Engine.Reflow.Test 159/159, Editor.UI.Test 6 pass. Pushed as [PR #253](https://github.com/Heliogrim/Heliogrim-Engine/pull/253). Follow-ups: [#251](https://github.com/Heliogrim/Heliogrim-Engine/issues/251) (close popups on OS focus loss, no platform event yet), [#252](https://github.com/Heliogrim/Heliogrim-Engine/issues/252) (`Window::setContent` detaches the current content when set again). Moved to W43.13: a modal opened from a menu restores focus to the window content, and a modal raised from an unanchored popup inside a modal queues. Open: owner editor run, owner PR review and re-sign.
- **Result (merged, 2026-11-26)**: style pass folded into the commits that introduced the code; merged into `master` as `821780e0`. Follow-ups [#251](https://github.com/Heliogrim/Heliogrim-Engine/issues/251) and [#252](https://github.com/Heliogrim/Heliogrim-Engine/issues/252) stay open (#252 was fixed 2026-11-28).

### W43.7 Authoring core: attribute sets, cascade, contexts, descriptions · execute · done 2026-11-26 (on `master`, [PR #254](https://github.com/Heliogrim/Heliogrim-Engine/pull/254))

- **Goal**: Authoring half of migration step 2; combined state styles; focus scopes as contexts. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: existing widgets render unchanged through the cascade; a description widget shows combined states.
- **System page**: [Uikit](../../systems/uikit/index.md)
- **Result (code, 2026-11-25)**: autonomous run while the owner was away. The decisions are recorded in the run log and checked by an independent reviewer. The plan has seven tasks, each reviewed. There are 13 signed commits, 6 of them `fixup!`, on `feat/authoring-core`, stacked on `feat/routing-focus-core` (PR #253). They are local and not pushed.
    - **Flat named attribute access**: `set<attr::…>`/`get<…>` work across the groups.
    - **Migration**: all positional `std::get<N>` callers are migrated, and `attributeSets` is private. `UniformGridLayout`'s cell set is renamed `GridCell` so slot names are unique.
    - **Style states**: widgets store disabled, dragged, selected and invalid. The router sets focus, hover and press, and a hook fires on each real change.
    - **Style cascade**:
        - Legacy class-name themes are applied first, with exactly the slots each atom copied before.
        - Component styles come next.
        - State layers follow. They are keyed by mask, so `selected|hover` can be styled, and disabled overrides hover.
        - Instance overrides apply last.
    - **Typed contexts**: cells with per-field readers; the provider is cached per widget as a weak pointer and re-resolved after a move.
    - **Scopes as contexts**: focus scopes and the editor's context-menu scope are now contexts, and the global push and pop stack is gone. Context menus list the nearest provider first.
    - **Description tree**: `Column`, `Label` and `Surface`, mounted with `.ref`, `.name` and `find<T>`. A `Surface` shows focus and invalid at once.
    - **Tests**: Engine.Reflow.Test 196/196 (159 at the base); Editor.UI.Test 9 pass, 2 older skips; the editor builds.
    - **Open**:
        - the Task 7 fix re-review
        - folding the fixups into their commits
        - the whole-branch review
        - an owner editor run (rendering unchanged; right-click menus)
        - an MSVC build of the description code
        - owner questions Q1 (state precedence) and Q2 (no input or shortcut context in this chunk)
    - **Deferred**: named tokens, variants, the resolve cache, the per-component schema, the inspector records, `ForEach`/`Show`/`.key` (planned in W43.11, moved to the new properties panel, C6, [#631](https://github.com/Heliogrim/Heliogrim-Engine/issues/631)), and inputs as descriptions (W43.10).
- **Result (merge, 2026-11-26)**: the review fixes and the owner's style pass were folded into the commits that introduced the lines; each of the 8 commits builds the editor and passes its Reflow tests (162 to 196), so the branch bisects. Merged into `master` as [PR #254](https://github.com/Heliogrim/Heliogrim-Engine/pull/254) (`394d250b`). Q1 and Q2 confirmed by the owner. Closes [#74](https://github.com/Heliogrim/Heliogrim-Engine/issues/74) (input and shortcut contexts move to S39).
    - **Still open after merge**: an owner editor run (rendering unchanged; right-click menus nearest first; grid cell placement) and an MSVC `cl` build of `Description.cpp`.

### W43.8 Interaction baseline: text-edit core, states, validation feedback · execute · done 2026-12-25 (on `master`)

- **Goal**: Caret, selection, clipboard, layouts, IME composition hook, in-field undo; state styling and invalid feedback on every input; `-` filter fix. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: every property field shows caret and selection, copy and paste works, invalid values are visible.
- **System page**: [Editable fields](../../systems/uikit/index.md#editable-fields-w438).
- **Result (2026-12-25)**: text-edit core ([PR #544](https://github.com/Heliogrim/Heliogrim-Engine/pull/544)), then the editor fields ([#546](https://github.com/Heliogrim/Heliogrim-Engine/issues/546)) in three parts: text and visuals ([PR #548](https://github.com/Heliogrim/Heliogrim-Engine/pull/548)), step and scrub ([PR #550](https://github.com/Heliogrim/Heliogrim-Engine/pull/550)), mixed values, changed dot and reset ([PR #567](https://github.com/Heliogrim/Heliogrim-Engine/pull/567)). Owner rulings: a typed value out of range is invalid and keeps the last value, only scrub and step clamp; Ctrl+Up/Down steps x10; no scrub delta in the field; without a default a field never counts as changed. Still open: drag-select and double-click word select ([#539](https://github.com/Heliogrim/Heliogrim-Engine/issues/539)), a disabled input that keeps focus still takes keys ([#482](https://github.com/Heliogrim/Heliogrim-Engine/issues/482)).

### W43.9 Drag and drop and asset fields · execute · after W43.7

- **Goal**: In-window drag and drop; asset browser and hierarchy as sources; one asset field (icon, name, searchable picker, drop, reset) for materials, meshes, textures. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: dragging an asset onto its property field assigns it; the picker filters by name and type.
- **Known gap**: `InputAsset::invokeOnDrop` does not check `isEnabled()`, so a disabled field takes a drop. The widget is not used yet and its layout functions are stubs.

### W43.10 Input set: text area, GUID, checkbox, switch, radio, select, buttons (#27 to #36) · execute · in progress (buttons, checkbox and toggle on `master`)

- **Result so far**: `KitButton`, `Checkbox`, `Toggle` and `SegmentGroup` are on `master` (PR [#510](https://github.com/Heliogrim/Heliogrim-Engine/pull/510), 2026-12-22). System page: [Editor components](../../systems/uikit/editor-components.md).
- **Open**: checkbox ([#33](https://github.com/Heliogrim/Heliogrim-Engine/issues/33)), switch ([#34](https://github.com/Heliogrim/Heliogrim-Engine/issues/34)) and toggle ([#32](https://github.com/Heliogrim/Heliogrim-Engine/issues/32)) are only in the debug gallery and not bound to data; the select still lives in `Editor.UI`; no text area ([#31](https://github.com/Heliogrim/Heliogrim-Engine/issues/31)), radio group ([#36](https://github.com/Heliogrim/Heliogrim-Engine/issues/36)) or GUID field; none of them is a description yet.
- **Goal**: Inputs rebuilt as descriptions; `InputSelect` and menus into uikit, one menu. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: all inputs from #27 to #36 are uikit components with states and tests.

### W43.11 Data bindings: sources, pipes, bindings · execute · done 2026-12-27 (on `master`)

- **Goal**: Data half of migration step 2; property panel rebinds in place; scene hierarchy as proof. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: no hand marks in inputs; selection change rebinds without a rebuild.

### W43.12 Virtualiser, lists, trees, tables · execute · after W43.11

- **Goal**: Section 7 virtualiser for the asset browser, hierarchy and picker; keyed expansion and selection; table. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: a 100k-row asset list scrolls at full frame rate.
- **From W43.11 (hierarchy)**: after Remove, select the next entry, else the one before (the selection is only cleared today); a right click selects the row; expansion survives undo and redo of a removed actor; list the members of streamed cells.

### W43.13 Docking, dialogs, notifications · execute · done 2026-12-19 (on `master`)

- **Goal**: Build the W43.5 shell; `SceneEditorView` on the dock tree. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: panels rearrange and the layout survives a restart; a confirm dialog and a toast work.
- **Plan (2026-12-10)**: 14 tasks in the engine checkout (`docs/superpowers/plans/2026-12-10-shell-docking.md`, untracked); worktree `shell-docking`, branch `feat/shell-docking` off `master` `9c7cb2a81`, nothing committed yet. Planning calls for owner review: P1 layout file as YAML through rapidyaml under `%LOCALAPPDATA%\Heliogrim\Editor`; P2 dock drag on router pointer capture until the W43.9 drag state exists; P3 `KeyboardEvent` key widened to the SDL keycode (F6); P4 a UI tick queue for thread-safe posts; P5 "Reset layout?" as the confirm dialog, save results and failing bindings as toasts; P6 no header bar, named layouts or toast animation; P7 tear-out last and separable. Gaps found: no display enumeration, no window geometry setters, no UI-thread queue, no settings store.
- **Timeline**: 2026-12-10 plan written and 7 plan reviews. 2026-12-10 executed (tasks 1 to 13, subagent-driven), whole-branch review (6 lenses) and all fix batches (correctness, tests, reuse and style) done; 158 commits on `master` `9c7cb2a81`, head `3f64a5677`, unpushed, no PR. Task 14 (owner editor run) pending. System page: [Editor shell](../../systems/uikit/index.md#editor-shell-w4313).
- **Result (2026-12-19)**: merged as [PR #444](https://github.com/Heliogrim/Heliogrim-Engine/pull/444). The new shell chrome (islands, tab pills, header bar, footer) followed on 2026-12-20 ([PR #499](https://github.com/Heliogrim/Heliogrim-Engine/pull/499), [#495](https://github.com/Heliogrim/Heliogrim-Engine/issues/495)); its provisional values are tracked in [#500](https://github.com/Heliogrim/Heliogrim-Engine/issues/500). Still open: the header bar does not replace the Windows title bar yet ([#587](https://github.com/Heliogrim/Heliogrim-Engine/issues/587)).

### W43.15 Multi-window scene rendering · design · after W43.13

- **Goal**: viewports and previews in torn-out secondary windows (owner, 2026-11-24: wanted, but its own chunk): swapchain per window, shared or per-window scene output, frame pacing across windows. See [Shell model](uikit-design.md#shell-model-w435-2026-11-24).
- **Done when**: design accepted; a second viewport of the running scene renders on another monitor.

### W43.14 Asset thumbnails · design · after W43.9

- **Goal**: Rendered material, mesh and texture previews: render to texture, cache, async generation. See [editor rework split](uikit-design.md#editor-rework-split-w433-2026-11-24).
- **Done when**: design section accepted; plan.

## Decisions (2026-11-08)

| ID | Decision |
|---|---|
| Q42.1 | HarfBuzz, FreeType and ICU are acceptable text vendors, ICU with trimmed data. The design chunk records each licence (HarfBuzz old-MIT, FreeType FTL with its attribution clause or GPLv2, ICU Unicode licence) and each limitation (binary size, data trimming, platform builds) before adoption. |
| Q42.2 | Full primitive list for day one, paths last; W42.1 first checks GitHub issues #12 to #17 for what each primitive is actually needed for and trims nothing without that check. |
| Q43.1 | Semantic tree first, the Windows UI Automation provider planned as a later chunk; the design plans for it, but it is not a priority right now. |

## Decisions (owner, 2026-12-09)

| ID | Decision |
|---|---|
| Q42.3 | The shape-kind sort goes before binning: the encoder writes one stream per kind, so binning waves are uniform. Each tile's list is sorted by z (total key: z, then primitive index). Kind reordering inside a tile only for commuting runs, as a measured option. |
| Q42.4 | Curves in v1: quadratic Béziers exact in the shader; cubic Béziers flattened on the CPU into polylines, tolerance by zoom. |
| Q42.5 | No backdrop blur in v1: the modal scrim is a plain dim. The layer split with a blur pass is W42.8's second step. |
| Q42.6 | The fine stage skips unchanged tiles by running over a compacted dirty-tile list through `vkCmdDispatchIndirect` (core Vulkan, not device-generated commands). |

## Questions for the owner

| ID | Question | Blocks | Suggested default |
|---|---|---|---|
| Q42.1 | Is HarfBuzz plus FreeType plus ICU acceptable as vendored platform libraries for text (size estimate from W42.0)? | W42.1 | Yes; ICU reduced to break iteration data |
| Q42.2 | Day-one primitive scope: the full #12 to #17 list, or boxes, rounded boxes, lines, text and icons first? | W42.1 | Full list; paths last |
| Q43.1 | Accessibility: Windows UI Automation provider in the first release, or the semantic tree only (automation and localisation) with the provider later? | W43.1 | Semantic tree first; provider in a later chunk |
