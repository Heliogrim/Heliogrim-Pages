# Reflow and Uikit Runtime (Design)

**Status**: design accepted by the owner 2026-11-16 (second revision, same day); the phase list may be adapted during implementation. The design half of [W43.1](work.md): how UI is written, styled, fed with data, animated, virtualised, routed and placed in the world. Drawing (canvas, text, MSDF) stays in W42.
**Built**: what is on `master` is described for use on the [Uikit](../../systems/uikit/index.md) system page.

**Origin**: owner brainstorm of 2026-11-16, continuing the [editor UI exploration](../editor-ui/editor-ui-exploration.md). The first revision covered authoring and data only; the owner widened it to the whole runtime and set polling as the default for data. Decisions marked **(owner)** were made in the brainstorm; **(proposed)** marks the author's calls, open to change on review. Research: section [Evidence](#evidence).

## Why

Building UI is too expensive and the runtime does too much work:

- A panel is hundreds of lines of imperative calls; attribute sets are addressed by tuple position (`std::get<0>(attr).update<attr::BoxLayout::minHeight>(…)`, where 0 means Box and 1 means Flex).
- `ReflowEngine` runs prefetch and compute over every widget on both axes every frame; only finalisation skips clean subtrees. Rendering re-records the whole window once per dirty region (`Engine.Reflow.Render/ReflowPass.cpp`).
- Themes are class-name string maps whose values are copied into widgets; one state wins at a time.
- Events bubble only, ignore clipping, and drag-and-drop calls only `drop`.
- There is no animation, no transform, no virtualisation (`TreeView` builds one widget per item), and in-scene UI is one window per scene with no placement.

## Goals

- Compose UI from uikit components by declaring a tree of widgets and attributes **(owner)**. Editor UI is C++ and compiled; project UI (HUDs, menus, launchers) is composed in the editor without code and shows changes live **(owner)**.
- Address attributes by named slot, never by access path **(owner)**.
- **Bind and forget**: a developer binds a value and never writes push, notify or invalidation code. Polling at a declared rate is the default; Reflow makes it cheap **(owner)**.
- Contexts across subtrees for theming, user state, menus and input scopes ([#74](https://github.com/Heliogrim/Heliogrim-Engine/issues/74)) **(owner)**.
- Motion: transforms, motion graphs and morphing on UI elements without large subtree invalidations **(owner)**.
- Virtualised lists, trees and grids over large data **(owner)**.
- UI rendered into the scene, with 3D interaction **(owner)**.
- A complete event model: hover, drag-and-drop, context actions **(owner)**.
- Unchanged UI costs nothing per frame; work scales with what changed and what is visible.

## Anti-goals: the React problems

The owner's list of what fails in React at enterprise scale, and the rule in this design that prevents each **(owner list, rules proposed)**:

| Problem | Rule here |
|---------|-----------|
| Big data updates invalidate massive trees | Components build once; nothing re-renders. A change reaches only the attributes that read it (section 4) |
| Memoisation everywhere | Not needed: there is no re-render to skip. Derived values are cached by their inputs automatically |
| Contexts invalidate too many elements | Contexts hold cells, and readers subscribe to the field they read, not the context (section 5) |
| Contexts are hard to track | Every context read is recorded; the inspector shows provider, readers and changes (section 11) |
| Piping data between external state and the UI | Sources adapt external state in place (polled, versioned) without copying it into a UI store (section 4) |
| Imprecise invalidation | Each attribute declares the phase it affects; a change marks only that phase (section 1) |
| Massive numbers of widgets | Virtualisation by extent, so only visible items exist; layout skips clean subtrees (sections 1, 7) |
| Value vs reference identity | Identity is an explicit `key`; equality decides change. Re-creating an equal object changes nothing (section 4) |
| Transition handling | Mount, unmount and layout transitions are part of the runtime, not user code (section 8) |
| Background rendering | Hidden and off-screen surfaces do no work; expensive derivations run as scheduler tasks and land at the evaluation point (section 10) |
| Virtualised lists show empty space while scrolling | Placeholders of the predicted size, a per-frame materialisation budget and overscan (section 7) |
| Type safety | Typed slots, typed sources, typed payloads; an invalid slot or binding fails to compile |
| Data piping across the application (RxJS-style) | Typed pipe operators over sources (section 4) |

Also anti-goals: two UI systems (editor and project UI share everything), and uikit components that hard-code the Heliogrim identity (the editor's look is its theme).

## Constraints

- C++23 on clang-cl and MSVC, no modules. Designated initialisers carry the declarative syntax.
- UI reads engine state at one point in the frame: the reflow stage, ordered by the task graph after every stage that writes scene and actor state. When a render replica exists ([engine loop 5.2a](../engine-loop/engine-loop-exploration.md)), reads move there; the interfaces do not change.
- `Engine.Reflect` knows type identity only, not fields. Schemas and source paths are registered explicitly until S09 reflection exists.
- Performance gates (accepted by the owner, 2026-11-16): idle editor UI under 0.3 ms CPU per frame; no heap allocation per frame in steady state; one transform change costs work proportional to visible rows, not scene size. A recompile target was dropped **(owner)**.

## Design

### 1. Phases and invalidation

Each frame, the reflow stage runs these phases per surface, and each has its own dirty flag **(proposed)**:

| Phase | Work | Dirtied by |
|-------|------|-----------|
| Bind | Evaluate due bindings, advance animations | Time, rates, signals |
| Structure | Mount or unmount children (`ForEach`, `Show`, virtualised windows) | Keyed collection changes |
| Layout | Constraints down, sizes up | Layout attributes: sizes, padding, gap, flex, font size |
| Paint | Record draw commands | Paint attributes: colour, border, image, text content without size change |
| Compose | Apply transform, opacity, clip and effects to recorded layers | Transform channels |

Rules:

- **Every attribute declares its phase** in its type. Setting it marks that phase on the widget; nobody calls `markAsPending` by hand. Theme and token changes mark layout when they change spacing or size tokens and paint when they change only colours; today every theme change marks layout because paddings and gaps can change **(owner)**, and that stays the conservative fallback.
- **Layout skips clean subtrees.** A node whose constraints are unchanged and whose subtree is clean reuses its cached size (#10). A **layout boundary** (a node with a fixed or externally determined size, such as a panel, a list cell of fixed extent or a scroll viewport) stops propagation upward.
- **Paint is cached per repaint boundary.** Panels, list items and animated layers record into their own command lists; only dirty boundaries re-record. Render-version propagation stops at the first ancestor already marked (#43).
- **Compose never touches layout or paint.** Moving, scaling, fading or clipping a boundary re-composes cached commands.

Done when an unchanged frame lays out no widget and records no command; this is W43.2's acceptance.

### 2. Attributes

Keep the named slot (`NamedAttribute<"minHeight", T>`) and its compile-time lookup **(owner)**; remove the positional grouping **(proposed)**:

- A component's attribute set is **one flat named set**, composed from reusable groups (Box, Flex, Text, Paint). The group is an implementation detail: `widget.set<attr::minHeight>(36)` and `Button { .minHeight = 36 }` work without knowing which group holds the slot. Duplicate names across groups fail to compile.
- Each slot carries: value type, default, phase (section 1), whether it can be animated, and an equality.
- The registered schema per component (slot name, type, default, phase, member pointer into the builder aggregate) drives the composer's property panel, serialisation of project UI and the inspector. It is declared once, next to the builder.

### 3. Style

A slot's value resolves through a cascade, last wins **(proposed)**:

1. **Tokens**: palette, spacing, radii, type scale, motion durations and curves. The editor's tokens are the [brand identity](../../guides/brand-identity.md); a project brings its own.
2. **Component style**: which tokens a component uses.
3. **Variant**: `primary`, `danger`, `compact`.
4. **States**: hover, pressed, focused, selected, dragging, disabled. **States combine** with a fixed precedence per slot (disabled overrides hover; selected and hover can both apply) instead of today's single winner.
5. **Context overrides**: a subtree can override tokens (a dense table, a warning banner).
6. **Instance override**: sparse slots on one node.
7. **Binding or animation**: a bound or animated slot sits on top.

Style keys are typed slots, not class-name strings. Resolved values are computed and cached per (component, variant, state set, context override version); widgets do not copy theme values into themselves. Switching theme invalidates the cache, and the phase rule in section 1 decides what gets marked.

### 4. Data: sources and bindings

Every bound slot reads a `Source<T>`. **Polling is the default** **(owner)**; Reflow keeps it cheap:

| Adapter | When the value is read | Use |
|---------|------------------------|-----|
| `poll(fn, rate)` (default) | At a declared rate (every frame, 30 Hz, 4 Hz, 1 Hz); default rate per slot kind | Anything; no cooperation from the owner of the data |
| `Versioned<T>` (fast path) | When a change counter moved | Systems that already count changes (scene, assets) |
| `Signal<T>` (fast path) | When set | UI state, editor models |
| `computed(fn, inputs…)` | When an input changed | Derived values; cached, so no manual memoisation |

What keeps polling cheap **(proposed)**:

- **Only visible bindings are evaluated**: not in a collapsed panel, a background tab, a hidden window or outside a virtualised window. Resuming reads once.
- **Equality gate before invalidation**: a polled value that compares equal marks nothing. Identity is never compared by address; a re-created equal value is "unchanged".
- **Phase-precise**: a changed value marks only the phase of the slot it feeds.
- **Spread over frames**: due bindings with the same rate are distributed across frames, so a 4 Hz group does not spike one frame.
- **Measured**: the inspector shows each binding's rate, cost and change frequency, so a hot binding can be moved to a fast path when it matters.

**Pipes**: typed operators over sources, in the spirit of RxJS but evaluated inside the bind phase: `map`, `filter`, `combine`, `distinct`, `throttle`, `debounce`, `format`. Example: `bind(poll(&Queue::size, 4_hz) | map(percentOf(capacity)) | format("{:.0f} %"))`.

**Collections**: a list binds to a `ListSource<T>` that exposes `count()`, `key(i)`, `item(i)` and a version, and optionally change ranges (inserted, removed, moved, changed). Large data is never copied into the UI. Without change ranges, only the visible window is diffed by key.

**Project UI** names sources by path (`"player.health"`). Projects expose sources explicitly (`exposeSource(path, source)`) until reflection exists; unresolved paths are diagnostics at mount.

`DataWatcher` becomes the polling scheduler; `Editor.UI.Rx` subjects map onto `Signal`.

### 5. Contexts

A context is a typed value provided to a subtree ([#74](https://github.com/Heliogrim/Heliogrim-Engine/issues/74)) **(proposed)**:

- A provider holds **cells**, not values. A reader reads a field through the context and subscribes to that field only; changing another field notifies nobody.
- Nearest-provider lookup is resolved at mount and cached per widget; moving a widget re-resolves it. No subtree walk on change.
- `staticContext` for values that never change after mount (the window, the services); reads are free and untracked.
- Theming, the context-menu scope, input and shortcut scopes, and selection become tree contexts instead of global services with focus push and pop.
- Every read is recorded with its reader, so the inspector can answer "who reads this, who provides it, what changed".

### 6. Structure, identity, authoring

As in the first revision **(owner agreed)**:

- One **description tree** produced by C++ builders (editor) and by assets (project UI). Mounting turns it into widgets. Components build **once**; dynamic parts come only from structural nodes and bindings.
- Structural nodes: `ForEach(source, key, item)`, `Show(source, node)`, `Switch`. They reconcile by key and mount only what changed.
- Addressing: `.ref = &slot` (typed handle, C++), `.name` plus `find<T>(name)` (assets, tests), `.key` (identity in lists, keeps state and animations alive).
- In assets, handlers are action ids and bindings are source paths; in C++, either a callable or an id.

```cpp
auto sceneHierarchy(ref<SceneHierarchyModel> model_) -> Desc {
    return Island { .title = "Scene" } (
        SearchField { .placeholder = "Filter…", .value = bind(model_.filter) },
        TreeView {
            .items   = model_.visibleNodes,                 // ListSource<SceneNode>
            .extent  = Extent::fixed(22),
            .item    = [](ref<const SceneNode> node_) {
                return TreeRow { .icon = iconFor(node_), .label = bind(node_.name) };
            },
            .context = ActionContext::SceneSelection,
            .drop    = DropTarget<AssetRef> { .onDrop = placeIntoScene },
            .ref     = &model_.treeRef
        }
    );
}
```

### 7. Virtualisation

Lists, trees (flattened), tile grids and tables share one virtualiser **(proposed)**:

- **Anchor**: first visible item index plus pixel offset. Scroll position never depends on knowing every item's size.
- **Extent modes**: `fixed(px)` (offset is index × extent), `perIndex(fn)` (prefix sums, rebuilt when the version moves), `estimated(px)` (measured sizes cached by key; when a measurement differs, the anchor is kept and positions below it shift, so content under the cursor does not jump). Grids: fixed cell size and column count from width.
- **Materialisation**: an overscan window above and below; widgets are pooled by item type and rebound to new items, with item state kept by key, not on the pooled widget.
- **No empty space**: if more items enter the window than the per-frame budget can build, the rest are drawn as placeholders of their predicted extent and built over the next frames, nearest to the viewport first.
- Only materialised items have bindings, layout and paint; a million-row source costs as much as the visible rows.

### 8. Animation and motion

**(proposed)**:

- **Animated values**: any slot marked animatable can be driven by a timeline (duration, curve from tokens) or a spring. An animation marks only its slot's phase each frame.
- **Transform and opacity channels**: every repaint boundary has translate, scale, rotate, skew, opacity and clip channels applied in compose. Animating them never touches layout or paint; hit testing uses the same transform (section 9).
- **Layout transitions** (a panel resizing, a list reordering, an element moving to another parent): the runtime lays out the target state once, then animates each moved boundary's transform from its old to its new rectangle (FLIP), with scale correction for children, corner radii and borders. One layout, not one per frame.
- **Morphing and shared elements**: two elements with the same transition key across a structure change (an asset tile opening into a tab, a toast collapsing into the status bar) animate between their rectangles and styles.
- **Enter and exit**: `ForEach` and `Show` keep an unmounting child alive until its exit animation finishes; enter animations start from a declared state.
- **Motion graphs**: a component can declare named states and transitions (state machine), each transition with its channels and curves; inputs are bindings or events. The same graph format serves editor and project UI.
- Animations advance in the bind phase with the frame time and stop costing anything when settled.

### 9. Events and input

**(proposed)**:

- **Hit path**: computed once per pointer event from the root, respecting clip rectangles and inverting each boundary's transform. World panels (section 10) enter the same path after a ray hit.
- **Routing**: tunnel from root to target, then bubble back. A handler returns a reply as data: `handled`, `capture pointer`, `release capture`, `focus`, `begin drag`. The router applies replies; handlers never mutate routing state.
- **Pointer capture** keeps events with the capturing widget during drags and slider scrubs.
- **Hover, pressed, focused** are states set by the router; visuals come from style (section 3), cursor shape from the component default with instance override. `onHover` is for behaviour only.
- **Drag and drop**: drag starts after a distance threshold. `DragSource<T>` declares payload and preview; `DropTarget<T>` declares `accept` (payload and position: into, before, after), `onEnter`, `onOver`, `onLeave`, `onDrop` and feedback. Only targets whose `T` matches are asked. Payloads are values, so drags work across OS windows.
- **Focus and keyboard**: a focus scope per surface, tab order from structure with overrides, arrow-key navigation inside lists and grids, focus ring from style.
- **Actions**: one registry feeds context menus, the Ctrl K palette, toolbars and shortcuts. A widget declares `ActionContext`; menus are built from the actions of the contexts on the hit path. Execution and undo belong to [Actions v2 (W45.1)](../editor-workflows/work.md); key routing to the input work (S39).

### 10. Surfaces, in-scene UI and background work

**(proposed)**:

- A **surface** hosts one UI tree: an OS window, an overlay on a viewport, or a **world panel**. A scene can hold any number of world panels (today: one `UISceneModel`, first one wins).
- A world panel has a transform in the scene, a size in panel pixels and a pixels-per-unit. Two draw modes: **direct** (UI commands drawn in the scene pass, depth-tested; sharp and lit consistently) and **texture** (rendered to a texture and cached; for screens and distant panels that change rarely).
- **Input**: a ray from the cursor, a controller or a VR pointer hits the panel's plane, converts to panel pixels and enters the normal router (section 9). Focus and capture work the same.
- **Background work**: surfaces that are hidden, minimised or out of view skip all phases. `computed` sources marked expensive run as scheduler tasks and publish their result at the next bind phase. Per-frame budgets apply to materialisation, structure changes and texture panel refresh.

### 11. Tooling

**(proposed)**: an inspector panel (editor) and overlay showing per surface: phases run and their cost, dirty boundaries flashing, bindings with rate and change frequency, context providers and readers, and virtualiser windows. It answers "why did this update" without a debugger.

## Settled after the builder check (2026-11-16)

A reviewer read this revision as a builder would. Answered from the brainstorm: OS file drops into the editor already exist and stay (the owner imports assets by dragging files in). Calls made by the author, for review:

| Gap | Call |
|-----|------|
| Paint caching and compose on today's flat vertex buffer would be thrown away by the canvas | Migration step 1 covers layout only (#10, #43, layout boundaries, phase-typed attributes). Paint caching per boundary and compose channels arrive with or after the canvas (W42.2); until then a changed boundary repaints its region as today |
| Recording happens in `ReflowPass` on the render side, reading the live tree | Paint records in the reflow stage into per-boundary command lists, double-buffered and handed to the render pass, which reads lists only and never the widget tree. This lands with the canvas; until then today's split stays |
| Polled sources read arbitrary engine state, but the task graph relaxes order by declared access | The reflow stage declares that it reads all engine state and stays ordered after every writer. Per-source access keys are a later refinement, if the measured cost of that ordering matters |
| Live editing of project UI: re-mount or in-place patch | Re-mount the edited subtree. Keyed state (expansion, scroll, selection) lives in a per-surface store keyed by path and `key`, not in widgets, so it survives re-mounts; running animations restart |
| Drag across "OS windows" | Between engine windows: in scope (step 3). Into the editor from the OS (file drops): kept, routed as a `DragSource<FileList>` from outside. Out to other applications: later; payload types then need an external format |

## Migration

1. **Runtime core** (W43.2): phase flags and phase-typed attributes, layout skipping and layout boundaries (#10), render-version early exit (#43). Existing widgets keep working; their attributes get phases. Paint caching and compose follow the canvas (see above). Built 2026-11-18, merged on 2026-11-19 (now on `master`) as [PR #205](https://github.com/Heliogrim/Heliogrim-Engine/pull/205) (`d1bd944e`). As built:
    - The only layout boundary for now is a `BoxLayout` with absolute `min == max` on both axes.
    - Theme cascades stay conservative and mark layout.
    - A wrap of the u16 render tick resets every widget's render versions, so the tree renders fully once.
    - Leaf writes still mark by hand until step 2.
2. **Authoring and data**: flat named attribute sets, the cascade (with an adapter so existing atoms read resolved styles), description tree and mount, sources with polling and pipes, contexts, the action registry; scene hierarchy rewritten as the proof.
3. **Events**: hit path with clip and transforms, tunnel and bubble, replies, full drag and drop.
4. **Virtualisation and animation**: virtualiser with the asset browser and hierarchy; channels, timelines, FLIP layout transitions, enter and exit.
5. **Surfaces**: in-game overlays and world panels in texture mode with ray input; then the asset form of descriptions and the project-UI composer (after S01 serialisation); direct drawing in the scene pass last.

Each step lands on today's Reflow drawing; the canvas (W42.2) replaces drawing underneath without changing this layer.

## Editor rework split (W43.3, 2026-11-24)

**Status**: accepted 2026-11-24 after a builder check. Output of the W43.3 split session. W43.3 as written ("lists, trees, tables, docking, dialogs, menus, notifications", done when a 100k-row list scrolls) is too large for one chunk and starts at the wrong end for the editor as it is used today.

### Why this order

The owner's pain is everyday editing in the property panel, not long lists: inputs give no feedback (no caret, no hover, focus or invalid state), assets cannot be dragged onto fields, material and geometry pickers are flat menus, text areas and GUID fields are missing. Lists and the virtualiser follow soon after, because once the editor maintains content the asset browser and hierarchy fill up. Docking, dialogs and notifications are required to rework the editor at all, and they shape focus, layers and input routing, so their design comes first even though their build comes later.

Owner rulings (2026-11-24): existing input widgets and widgets in general may be redesigned, not only moved; look and brand come later through theme tokens, so chunks build states and behaviour and expose them to the theme, they do not design visuals.

### Current state (checked 2026-11-24, `master` `3c985ce28`)

| Area | Today |
|---|---|
| Text entry | Append and backspace only in `InputText::invokeOnKeyDown`; no caret, selection, clipboard, IME, text-input event (`SDL_EVENT_TEXT_INPUT` is not handled), US-layout uppercasing; the key filter swallows `-` (bug); no tab order |
| States | `InteractiveStateFlagBits` (focus, hover, disable, press, drag, selected) and theme state variants exist; only `uikit::Button` and tree rows apply them. `Input<T>` tracks valid, invalid, pending, disabled, but nothing displays it |
| Drag and drop | OS file and text drops only, dispatched as `invokeOnDrop` (no enter, over, leave); no in-UI drag source; the only target is the unused `InputAsset` |
| Asset fields | Static geometry and materials use `InputSelect` with a flat menu of every asset of the type; skybox geometry is a GUID text field; no texture field; `InputAsset` is unused and its search button has no handler |
| Layers, focus | `Window::requestLayer` appends a `Host` as an extra window child; popups close on blur; no modality; `FocusPath` rebuilt on mouse-down only; `Widget/Dialog` is empty |
| Shell | No docking, tabs, splits or notifications; `SceneEditorView` is hard-coded nested layouts |
| Lists | Tree view and asset browser rebuild every row on change; `VScrollBox` has no virtual range |
| Data | `DataWatcher` polls per frame; selection change rebuilds the whole property view |

### Chunks

W43.3 is replaced by the chunks below. IDs continue after W43.4. Each execute chunk gets its own plan in its session; this section is their design input together with sections 3 to 9 above.

| Chunk | Kind | After | Goal | Done when |
|---|---|---|---|---|
| W43.5 Shell model | design | W43.2 | Layer and overlay stack per window (popups, menus, dialogs, drag previews, notifications), modality and input blocking, focus scopes with tab order and focus restore, popup anchoring, global drag state across windows, dock tree (splits, tab stacks, persisted layout), dialog and notification contracts | Design section on this page accepted; plan for W43.6 |
| W43.6 Routing and focus core | execute | W43.5 | Section 9 routing (hit path, tunnel and bubble, replies, pointer capture) replaces today's dispatcher; every panel's handlers are ported in the same chunk. Router-set hover, pressed, focus; tab order, modality and layer stack from W43.5. Popups (`InputSelect`, context menus) move onto it | Tab cycles inputs in the property panel; a popup blocks input below it and returns focus on close; all editor panels work on the router |
| W43.7 Authoring core | execute | W43.6 | The authoring part of migration step 2: flat named attribute sets, the section 3 cascade with combined states (a field can be focused and invalid at once), section 5 contexts (focus, input and context-menu scopes become contexts), the description tree and mount, with the adapter so existing atoms keep working | Existing widgets render unchanged through the cascade; one widget built as a description shows combined state styles |
| W43.8 Interaction baseline | execute | W43.7 | One text-edit core for every text-like input: text-input events, keyboard layouts and an *IME* composition hook (full *CJK* waits for W42.3), caret, selection, clipboard, word and line navigation, undo inside the field; a focused text field takes editing keys before editor shortcuts. State styling on every input from router states through the cascade; validation feedback (invalid, clamped, rejected) through theme tokens; fix the `-` filter | Typing in any property field shows a caret and selection, supports copy and paste and non-US layouts; an invalid value is visible on the field |
| W43.9 Drag and drop and asset fields | execute | W43.7 | Section 9 drag and drop in one window (`DragSource<T>`, `DropTarget<T>`, enter, over, leave, drop, drop-zone feedback; drag state global per W43.5, so cross-window drags extend it later); asset browser and hierarchy items as drag sources; one asset field (type icon and name, picker with search and type filter, drop target, reset) replacing the material and geometry `InputSelect` pickers and the skybox GUID field, plus a texture field. Writes go straight to the component through one mutation function that Actions v2 (W45.1) replaces; no undo yet. The picker list is a plain filtered list until W43.12. OS drops stay as `DragSource<FileList>` | A material, mesh or texture dragged from the asset browser onto its property field assigns it; the picker filters by name and type |
| W43.10 Input set | execute | W43.8 | Text area (#31), GUID input, checkbox (#33), switch (#34), radio group (#36), select (#35) and buttons rebuilt as descriptions on the W43.7 and W43.8 cores; `InputSelect` and the menu molecule move into uikit, one menu (`reflow::Menu` and the editor `Menu` merged) | All inputs from #27 to #36 are uikit components with states and tests; the editor uses no editor-local input |
| W43.11 Data bindings | execute | W43.7 | The data part of migration step 2 (section 4): sources, pipes and bindings replacing `DataWatcher` and hand marks; the property panel updates in place on selection change; scene hierarchy rewritten as the proof | No hand `markAsPending` in inputs; selecting another actor rebinds the property panel without a rebuild |
| W43.12 Virtualiser, lists, trees, tables | execute | W43.11 | Section 7 virtualiser; asset browser grid, hierarchy tree and the W43.9 picker list on it, with keyed expansion and selection; table | A 100k-row asset list scrolls at full frame rate; expansion and selection survive data changes |
| W43.13 Docking, dialogs, notifications | execute | W43.7 | The W43.5 shell: dockable panels with tabs and splits and a persisted layout, modal and non-modal dialogs, a notification host per window; `SceneEditorView` rebuilt on the dock tree | Panels can be rearranged and the layout survives a restart; a confirm dialog and a toast work in the editor |
| W43.14 Asset thumbnails | design | W43.9 | Rendered previews for materials, meshes and textures: render to texture, a cache keyed by asset and version, async generation; the W43.9 asset field and the asset browser show them | Design section accepted; plan |

Order: W43.5, W43.6, W43.7, then W43.8 and W43.9 (either order), W43.10, W43.11, W43.12; W43.13 any time after W43.7; W43.14 after W43.9. W43.4 (semantic tree) stays independent; the W43.6 router and the W43.7 contexts are its natural attachment points.

### Settled after the builder check (2026-11-24)

| Question | Answer |
|---|---|
| Inputs built on today's widget classes, then rebuilt for step 2? | **Owner:** no; the authoring core (W43.7) lands before the inputs, sources and bindings stay in W43.11 |
| Asset field preview | **Owner:** type icon and name; thumbnails are their own chunk (W43.14) |
| *IME* and *CJK* scope | Author's call: layouts plus a composition hook in W43.8; candidate window and CJK glyphs with the text service (W42.3) |
| Old dispatcher next to the new router? | Author's call: W43.6 replaces it and ports every panel; never two input paths |
| Write path for drops and picks | Author's call: one mutation function writing the component directly; W45.1 replaces it with actions and undo |
| Picker list before the virtualiser | Author's call: plain filtered list, moved onto the virtualiser in W43.12 |
| Key precedence in text fields | Author's call: a focused text field consumes editing keys first; in-field undo is W43.8 |
| Drag across engine windows | Author's call: drag state global (W43.5 design), W43.9 builds one window first |
| Focus scopes as contexts | Author's call: they are section 5 contexts, delivered by W43.7 |

### Not in these chunks

- Visual design, brand, icons and theme values (owner, later); chunks expose states and tokens only.
- Actions v2, undo and shortcuts (W45.1, S39); W43.6 routes keys but does not define the action registry.
- Canvas drawing (W42.2); every chunk draws through today's atoms.

## Shell model (W43.5, 2026-11-24)

**Status**: <span class="hg-status accepted">accepted</span> by the owner 2026-11-25 after a builder check. Output of the W43.5 brainstorm with the owner. It defines the window, layer, modality, focus, popup, drag, dock, dialog and notification contracts that W43.6 (routing and focus), W43.9 (drag and drop) and W43.13 (docking, dialogs, notifications) build. It extends section 9 and replaces the "editor shell layout, docking and tabs" line under [Out of scope](#out-of-scope). Prior art: [shell prior art](../../sources/research-editor-shell.md) (web summaries, not read against source).

### Intent

The editor is the owner's daily workplace across one to several monitors. People arrange it per task: a running scene on the main screen and a behaviour tree on the left screen while debugging NPCs; a near-full-screen sculpt view with a second camera on another screen; a large animation viewport over a full-width sequencer. The shell must let users build such arrangements once and then keep them: every editor opens where its kind last lived, the arrangement survives a restart and a missing monitor, and nothing can freeze, vanish off screen or swallow focus.

### Goals

- One main window on the main monitor by default; any number of further OS windows created by tearing out tabs.
- A dock tree per window (splits and tab stacks), collapsible edge strips, floating windows with their own dock tree.
- Everything the user arranges is remembered per user: each window's rectangle and monitor, each panel's window, dock place, size and collapsed state, and the place where each editor kind last opened.
- An application-wide modal dialog that locks every window, with focus returned on close.
- Keyboard focus that stays where the user put it, with a clear order for which scope a key reaches.
- Toast notifications and a notification history, with progress in the status footer.

### Non-goals (this chunk)

- Visual design: card look, colours, icons, motion and sizes come from theme tokens (owner, later).
- Named task layouts (Blender workspaces, Houdini desktops). The owner arranges one layout that evolves; the file format leaves room for names later.
- Popups or tooltips as separate OS windows that leave the client area of their window.
- Drag out of the editor into other applications; notification history across restarts.
- The action registry, shortcut binding and undo (W45.1, S39). This design fixes key routing, not the action set.

### Anti-goals: what would make it a failure even if it works

- A window restored off screen or onto a monitor that is gone (Godot, ImGui and Unreal all have reports of this).
- A modal dialog hidden behind another editor window while input is blocked.
- A layout file from an older build that fails to load and resets the user's arrangement without notice.
- A panel that can no longer be reached (closed floating window, hidden edge strip) with no way back short of deleting files.
- Toasts that cover the running game or stack into a wall of repeats.

### Owner decisions (2026-11-24)

| Topic | Decision |
|---|---|
| Default | One main window on the main monitor with the default layout: hierarchy left (collapsible), viewport centre, properties right, asset browser bottom. Multi-monitor arrangements are the user's |
| Persistence | Save, per window, where each panel is docked, whether it starts collapsed, and where the window sits across all monitors |
| Where an editor opens | An opened model, texture, data asset or other document opens where its kind of editor last lived |
| Second asset of the same kind | Opens as a new tab next to the first, in the same tab stack |
| Modality | A modal dialog locks the whole editor (every window) until it is answered; reason: safety |
| Toasts | Bottom right of the main window; card with a severity icon on the left, title and description on the right, optional call to action. An error from a user-initiated action stays until dismissed |
| History | Every toast is also kept in a list; clicking the status and notification area at the bottom right of the footer opens a tile list of the history |
| Toast refinements | All five accepted (severity rules, grouping and a visible cap, progress turning into the result, quiet while playing, click and unread count), with proper UX and visual design |
| Ctrl+S, Ctrl+Shift+S | Ctrl+S saves the focused editor only; Ctrl+Shift+S saves everything in every window. Focus stays where it is |
| Delete in a tree | Runs the delete action on the focused selection and then selects the next entry |
| Ctrl+W | Closes the focused tab; focus moves to the next tab in the same stack (like Chrome) |
| Multi-window scene rendering | Wanted, but its own chunk (W43.15); until then scene views stay in the main window |

### 1. Windows and monitors

- **Main window**: exists for the life of the editor; closing it quits (after the save prompt). It hosts the header bar, the status footer and the notification host.
- **Secondary windows**: created by tearing out a tab or by restoring a layout; each holds its own dock tree. A secondary window closes when its last panel closes or moves out; its record (rectangle, monitor) stays in the layout so the next panel of a kind that lived there reopens it in place.
- **Monitor identity**: stored as the display name plus its bounds and scale at save time. A window record stores its rectangle in virtual-desktop coordinates, its monitor, and maximised or fullscreen state.
- **Restore rule** (every restore path, at start and on display change, not only at start): a window whose monitor is gone, or of which less than a visible title-bar strip lies on an attached monitor, moves to the main monitor and is clamped to its work area. Leaving fullscreen or maximised re-runs the clamp. *Author's call*: when a whole secondary window is displaced at startup it is clamped onto the main monitor, not merged into the main window; the record keeps its original monitor, and the next start with that monitor present restores it there.
- **Platform need**: display enumeration and display-change events (SDL3 `SDL_GetDisplays`, `SDL_EVENT_DISPLAY_*`) are not used today; `Engine.Platform` exposes them. `WindowManager::requestWindow` already creates further OS windows.

### 2. Layer stack per window

Each window has a fixed order of layers, bottom to top. Each layer is a separate root in the hit path (section 9), tested from the top down.

| Band | Layer | Notes |
|---|---|---|
| 0 | Content | Title bar, dock tree, footer |
| 1 | Dock overlay | Drop markers while a panel or tab is dragged |
| 2 | Popups | Menus, select lists, pickers, hover cards; nested popups chain |
| 3 | Dialogs | Modal and non-modal dialogs owned by this window |
| 4 | Notifications | Toast host; main window only |
| 5 | Drag preview | Follows the pointer; never hit-tested |
| 6 | Tooltip | Never hit-tested |

This replaces `Window::requestLayer`, which appends a `Host` as an extra window child without order. A layer that contains a modal dialog blocks hit testing of every band below it; bands above it (notifications, drag preview, tooltips) stay live so toasts can still be dismissed.

### 3. Modality

- **Scope**: application-wide (owner). While a modal dialog is open, pointer and key input to every window is blocked except the dialog's own subtree and the notification layer of the main window.
- **Placement**: the dialog sits in the dialog band of the window that raised it, centred on that window. That window is raised and given OS focus. A click into a blocked window raises the owning window and flashes the dialog, so it can never sit hidden behind another editor window.
- **Who raises modals**: only user-initiated actions (close, delete, overwrite, quit). Background work never raises a modal; its failures are notifications (section 10). So a modal never appears while the user is typing elsewhere.
- **Queue**: one modal at a time. A second modal request (closing a window with three unsaved documents asks three times) waits in a FIFO queue and opens after the first closes. *Author's call*: a modal raised from inside a modal's own handler (confirm inside confirm) nests instead of queueing.
- **Work continues**: background tasks, toasts, progress and a running play session continue; only user input is blocked.
- **Non-modal dialogs** (find and replace, kept-open import options) live in the dialog band and block nothing.
- **OS window actions** (move, minimise) on blocked windows stay allowed; closing a blocked window is refused.

### 4. Focus and keyboard

- **Focus scopes** are section 5 contexts (delivered by W43.7; W43.6 builds them as plain router state first): application, window, panel (a tab's content) and dialog. Each scope remembers its last focused widget.
- **Active window** follows OS focus. Clicking a panel focuses the clicked widget if it is focusable, otherwise the panel's remembered widget, otherwise the panel itself. (As built, a click on empty space focuses the panel and forgets the remembered widget.) Focus never moves on its own when work finishes or a toast appears.
- **Key routing**: a key event tunnels from the window root to the focused widget and bubbles back (section 9). A focused text field consumes editing keys first (settled 2026-11-24). Unhandled keys then resolve shortcuts from the innermost scope outward: widget, panel (the editor: Ctrl+S saves this editor's document), window, application (Ctrl+Shift+S saves all). The binding table itself is W45.1; until then W43.13 binds Ctrl+S, Ctrl+Shift+S and Ctrl+W directly at their scopes.
- **Tab order**: Tab and Shift+Tab move within the focused panel scope in structural order, with overrides; they wrap inside the scope. Inside a modal dialog focus is trapped. *Author's call*: Ctrl+Tab and Ctrl+Shift+Tab switch tabs in the focused tab stack; F6 and Shift+F6 cycle panels in the window.
- **Focus restore**: opening a popup or dialog records the focused widget; closing restores it. If that widget is gone, focus goes to its nearest surviving ancestor in the same scope, then the panel.
- **Closing a tab** (Ctrl+W, close button): the next tab to the right in the same stack becomes active and focused, else the one to the left; an empty stack is removed and focus goes to the panel that takes its place.
- **Delete in lists and trees**: after the delete action removes the focused entries, selection and focus move to the entry that followed the last removed one, else the one before. The rule is recorded here and built with the list and tree widgets (W43.12; today's tree in W43.6 if cheap).

### 5. Popups

- A popup is placed from an **anchor**: a rectangle in window coordinates (a widget's bounds or the pointer), a preferred side and alignment. If it does not fit inside the window's client area it flips to the opposite side, then shifts along the edge; it never leaves the window (OS-level popups are a non-goal).
- Popups close on outside click, Escape, owning window losing OS focus (not built, [#251](https://github.com/Heliogrim/Heliogrim-Engine/issues/251)), or their anchor widget unmounting. A nested popup (submenu) chains to its parent; closing a parent closes its children.
- `InputSelect`, context menus and the asset picker (W43.9) use this placement; W43.6 moves `InputSelect` and context menus onto it.

### 6. Drag state

- One drag state per process: payload (a value), source, preview, current target, and the window under the pointer. A drag starts after a distance threshold (section 9). The preview lives in the drag-preview band of the window under the pointer and moves between windows with it.
- Dock moves are ordinary drags with a panel payload; dock drop markers are drop targets in the dock-overlay band, so they always draw above content and floating windows in the same window.
- W43.9 builds drags inside one window; the state is global from the start so cross-window drops extend it without a redesign. OS file drops stay a `DragSource<FileList>` from outside (settled 2026-11-16).

### 7. Dock tree

- **Panel**: one unit of content with a **kind** (stable string id, e.g. `editor.scene-hierarchy`, `editor.mesh`) and an **instance key**. Three classes: **tool panels** exist once (empty key); **documents** once per asset (key: asset GUID); **views** any number of times (key: a small number, e.g. viewport 1 and viewport 2 of the same scene, the second camera of the sculpt setup).
- **Dock tree** per window: a node is either a **split** (axis, child nodes, size fractions) or a **tab stack** (ordered panels, active index). There is no special document area; any stack holds any panel.
- **Edge strips**: a panel can be collapsed to the left, right or bottom edge strip of its window. A collapsed panel opens as an overlay on hover or click and keeps its docked place for when it is expanded; "collapsed" is part of the saved state.
- **Tear out**: dropping a tab outside every window creates a secondary window at the drop point holding that panel. Dropping it onto a window's markers docks it there (split left, right, top, bottom, or into a stack). **Owner (2026-11-24)**: until multi-window scene rendering exists (W43.15), panels that render a scene (viewports, previews) cannot be torn out and dock only inside the main window; every other panel can.
- **Opening a document** (owner rules plus the author's resolution order):
    1. Already open: activate and focus its tab.
    2. Else open a new tab after the active tab in the stack where this kind was last placed.
    3. Else, if that stack is gone, in the first stack of the window it lived in, reopening a closed secondary window at its recorded rectangle (subject to the restore rule).
    4. Else in the main window's central stack (the viewport's stack in the default layout).
- **Last placement** of a kind is updated whenever a panel of that kind is opened, moved or torn out; it is the stack and window, not the asset.
- **Recovering panels**: the View menu lists every tool panel kind; choosing one shows it where it last lived, or in the main window if that place is gone. Closing a tool panel's floating window docks nothing away for good.
- **Reset layout**: restores the built-in default without a restart; the built-in default cannot be overwritten.

### 8. Layout persistence

- **Scope**: per user, not per project (monitor setups belong to the machine). *Left to the builder*: the location, following the engine's user-config conventions.
- **Content**: format version; windows (id, rectangle, monitor, state, dock tree); panels (kind, instance key, collapsed edge, sizes); last placement per kind. Open documents are stored per project (each record carries the project id) inside the same per-user file: opening project B hides project A's document tabs and keeps them for when A is opened again; the arrangement itself (windows, stacks, tool panels, views) is shared.
- **Format**: versioned text. Unknown panel kinds (a plugin not loaded) are kept as placeholders, not dropped, so their place survives. A panel saved but not created yet (lazy panels, documents whose asset is missing) restores as a placeholder that resolves when it is created, or is dropped with its tab if its asset no longer exists.
- **Versions**: an older format is migrated; a newer or unreadable file is renamed aside, the default loads, and a warning notification says so (never a silent reset).
- **When**: written debounced after a change and at exit; read once at start. Restore on start is separate from "reset layout" and from any later "load layout".

### 9. Dialogs

- A dialog has a title, a body subtree, buttons with roles (primary, cancel, destructive), one default button and one cancel button, and returns its result through a callback or future.
- Keys: Enter activates the default button, Escape the cancel button; focus starts on the default button unless the body requests otherwise.
- Modal or non-modal per section 3. Standard confirmations ("save changes?", "delete?", "overwrite?") are modal.

### 10. Notifications

- **Notification**: id, severity (info, success, warning, error), origin (user-initiated or background), title, description, up to two actions, optional progress handle, optional group key, timestamp. Posting is thread-safe; posts are applied in the reflow stage.
- **Host**: the main window's notification band, bottom right, newest at the bottom. At most three visible; the rest go to the history only.
- **Lifetime**: info and success fade after a short time, warnings after a longer one (*author's call*: about 4 s and 8 s, theme-tunable); a user-initiated error stays until dismissed; hover pauses the fade.
- **Background errors** do not toast; they add to the unread count on the footer's notification area.
- **Grouping**: posts with the same group key while one is visible update it with a count ("20 shaders failed", action "Show all").
- **Progress**: a notification with a progress handle shows progress and becomes its own result card in place. When it is dismissed while running, its progress stays in the footer.
- **During play-in-editor** only errors toast; everything else goes to the history.
- **Footer**: the bottom-right area shows running tasks as collapsed progress and the unread count. Clicking it opens the history as a popup (section 5) anchored to the footer: a tile list, newest first, with each entry's actions. Opening it clears the unread count. Clicking a toast opens its history entry or runs its primary action.
- **History**: kept for the session, capped (*author's call*: 500 entries, oldest dropped).

### 11. Ownership across bundles

| Bundle | Gets |
|---|---|
| `Engine.Platform` | Display enumeration and display-change events |
| `Engine.Reflow` | Layer bands, application-wide modality and queue, focus scopes and restore, popup placement, the drag state |
| `Engine.Reflow.Uikit` | Split, tab stack and edge-strip widgets, drop markers, dialog, toast card, notification host, history list |
| `Editor.UI` | Panel kinds and their registry, document opening and last placement, layout file, the default layout, the footer, key bindings until W45.1 |

### 12. What each chunk builds

| Chunk | From this design |
|---|---|
| W43.6 | Section 9 router with layer bands (section 2), application-wide modality with queue (3), focus scopes as router state, tab order, focus restore (4), popup placement (5); `InputSelect` and context menus ported. Until the dock tree exists, today's panel cards (the MVC panel triples in `SceneEditorView`) are marked as panel scopes; W43.13 moves the marker onto tab stack content. Done when stays as written |
| W43.9 | The drag state (6), one window first |
| W43.15 | Scene views (viewports, previews) in secondary windows: one swapchain per window, scene output shared or per window, frame pacing across windows. Lifts the tear-out restriction of section 7 |
| W43.13 | Display enumeration and the restore rule (1), dock tree and edge strips (7), the tab-close focus rule and Ctrl+Tab and F6 (4), persistence (8), dialogs (9), notifications and footer (10), `SceneEditorView` on the dock tree |

### Left to the builder

- Data structures for the dock tree, layer bands, focus scopes and the notification queue.
- The layout file's location, exact schema and migration code.
- Animation of toasts, edge-strip overlays and drop markers (later, through section 8 and theme tokens).

## Evidence

Research of 2026-11-16, primary sources where marked; the full notes are in the session record and should move to `sources/` with the next revision.

- Unreal Slate's architecture tenets prefer polling for developer time ("A programmer's time is expensive; CPUs are fast and cheap", [Slate architecture](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-the-slate-ui-architecture-in-unreal-engine)); UMG's optimisation guide warns that bound attributes poll every frame ([UMG optimisation](https://dev.epicgames.com/documentation/en-us/unreal-engine/optimization-guidelines-for-umg-in-unreal-engine)); Epic later added invalidation boxes, global invalidation and the MVVM viewmodel plugin ([invalidation](https://dev.epicgames.com/documentation/en-us/unreal-engine/invalidation-in-slate-and-umg-for-unreal-engine), [viewmodel](https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-viewmodel-for-unreal-engine)). This design keeps polling as the developer default and puts the invalidation work inside the runtime. The owner's phrasing "compute is cheap, game dev time is not" was not found verbatim.
- React re-renders every context consumer on change, and `memo` does not prevent it ([useContext](https://react.dev/reference/react/useContext)). Fine-grained signals (Solid, Preact, Angular) and Compose's tracked `CompositionLocal` subscribe at the read site ([Solid](https://docs.solidjs.com/concepts/intro-to-reactivity), [Compose locals](https://developer.android.com/develop/ui/compose/compositionlocal)).
- Compose tracks reads per phase, so a read in placement or draw does not recompose ([Compose phases](https://developer.android.com/develop/ui/compose/phases)); FLIP and Motion layout animations solve layout once and interpolate transforms ([FLIP](https://aerotwist.com/blog/flip-your-animations/), [Motion](https://motion.dev/docs/react-layout-animations)); Flutter's `RepaintBoundary` caches subtrees ([Flutter](https://api.flutter.dev/flutter/widgets/RepaintBoundary-class.html)).
- Virtualisation: Flutter's `itemExtent` and dead reckoning with scroll correction ([ListView](https://api.flutter.dev/flutter/widgets/ListView-class.html), [RenderSliverList](https://api.flutter.dev/flutter/rendering/RenderSliverList-class.html)); Compose's index plus offset anchor ([lists](https://developer.android.com/develop/ui/compose/lists)); WPF's recycling pitfalls ([WPF](https://learn.microsoft.com/en-us/dotnet/desktop/wpf/advanced/optimizing-performance-controls)).
- Events: WPF tunnel and bubble ([routed events](https://learn.microsoft.com/en-us/dotnet/desktop/wpf/events/routed-events-overview)), Slate's `FReply` as data ([FReply](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/SlateCore/FReply)), Flutter hit testing through inverse paint transforms ([hit test](https://api.flutter.dev/flutter/rendering/BoxHitTestResult/addWithPaintTransform.html)).
- World UI: Unreal's widget component and interaction component ([widget interaction](https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-widget-interaction-components-in-unreal-engine)), Unity's world-space UI Toolkit ([Unity](https://docs.unity3d.com/6000.2/Documentation/Manual/ui-systems/create-world-space-ui.html)). No primary measurement of direct versus texture cost was found.

## Out of scope

The canvas, text shaping and MSDF (W42); the widget catalogue (W43.3); the semantic tree and accessibility (W43.4, Q43.1); the project-UI composer tool; editor shell layout, docking and tabs (now [Shell model](#shell-model-w435-2026-11-24)); the design guide's component specs.

## Left to the builder

- Builder mechanics, as long as the example in section 6 reads about that way.
- Storage of descriptions, mounted state, subscriptions and caches.
- Default polling rates per slot kind, and the spreading scheme.
- Asset format for descriptions (follow S01).
- The motion-graph file format.

## Owner decisions (2026-11-16)

| Question | Decision |
|----------|----------|
| Phases as in section 1, attributes typed by phase | Agreed; adapt the phase list if implementation shows a need |
| Migration order | Agreed |
| Surfaces and world panels | Editor UI rendering comes first: the UI is the primary surface and the game is a viewport inside it. In-game use of Reflow (overlays and world panels) starts with **texture mode only**: the UI renders to an intermediate texture that the scene samples. Direct drawing in the scene pass is a later step |
