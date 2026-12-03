# Editor Tool Screens (Exploration)

**Status**: exploration, autonomous design run 2026-12-01, awaiting owner review. Follows [Editor UI screens](editor-ui-design.md) (component language, interaction rules, anti-goals) and the [editor UI exploration](editor-ui-exploration.md) (shell, document tabs, islands, landscape in place).

Markers: **Decided** = an earlier owner ruling, restated here. *Claude's call* = set in this run, not yet seen by the owner. **Open** = a question for the owner. Nothing on this page is ruled yet: every design point below is *Claude's call* unless it is marked **Decided**.

Ten design passes drew one mockup each. Each mockup is self-contained HTML that links the shared `editor-kit.css`. Open them in a browser; read the CSS for exact values. Mock content (names, numbers) is illustrative. Layout, states, behaviour and rules are the design.

| Tool area | Mockup | Screens |
|-----------|--------|---------|
| Graph kit and material | [graph-material-v1](../assets/editor-ui/graph-material-v1.html) | A graph anatomy and states, B material editor, C material instance with A/B, D flavours (Coding, Reactors) |
| Logic graphs | [logic-graphs-v1](../assets/editor-ui/logic-graphs-v1.html) | A behaviour tree, B state machine, C how logic graphs differ, D blackboard panel |
| PCG | [pcg-v1](../assets/editor-ui/pcg-v1.html) | A PCG graph, B preview and generation grid, C placement sets, D in-scene component |
| Particles | [particles-v1](../assets/editor-ui/particles-v1.html) | A emitter editor, B particle system editor, C preview and budget, D placed system |
| Animation and sequence | [animation-v1](../assets/editor-ui/animation-v1.html) | A skeleton, B clip dopesheet, B2 clip curves, C Animator 2D, D Sequence editor, E blend space, F timeline kit |
| Texture | [texture-v1](../assets/editor-ui/texture-v1.html) | A viewer and compare, B slicing, C adjust, D paint |
| Mesh and sculpt | [mesh-v1](../assets/editor-ui/mesh-v1.html) | A viewer, B editor, B2 imported-mesh decision, C sculpt, D tiles and hover card |
| Viewport tools | [viewport-tools-v1](../assets/editor-ui/viewport-tools-v1.html) | A gizmos, B visualisers, C viewport toolbar, D landscape brush, E shared brush panel |
| Ops | [ops-v1](../assets/editor-ui/ops-v1.html) | A log tab, A2 log panel, B notifications, C build form, C2 build status, D status footer |
| Profiler, capture, memory, VCS | [profiler-capture-vcs-v1](../assets/editor-ui/profiler-capture-vcs-v1.html) | A CPU profiler, B GPU capture, C memory, D VCS status, E history and diff, F pull and conflict |

Several mockups are over the 45 KB target (graph-material 58 KB, animation 59 KB, profiler-capture-vcs 66 KB). They still open fine. Splitting profiler-capture-vcs into a profiler file and a VCS file is the obvious fix.

## 1. Intent

The [design page](editor-ui-design.md) fixed the component language and five everyday screens. This run draws the tool screens that sit on top: graph editors, timelines, viewport tools, asset editors for textures and meshes, and the ops and diagnostics tools. The larger deliverable is again the shared parts. Four kits (graph, timeline, viewport and brush, ops and data) cover all ten areas, so most new tools are a node set, a track set or a brush section on an existing kit.

Rules carried over unchanged (**Decided**): fixed-size rows; ember only for brand, the one primary action per view, the active tab icon and play; selection is frost 800 fill plus a 2 px frost bar; status never by colour alone; segments for exclusive options; one action per list row; batch instead of a popup per event; each asset type opens as a document tab with its own editor; axis colours X `f0564f`, Y `7cc24f`, Z `4a8ff0`; constants in camelCase.

New in this run, applied by every pass (*Claude's call*): the playhead or current-time marker may be ember. It is the one time marker per view, and frost is taken by selection.

## 2. Shared kits

### 2.1 Graph kit

Owner: graph-material. Used by material, Coding, Reactors, behaviour trees, state machines, PCG and custom particle modules. Only the node set, pin types and header colours change per flavour (S47: one graph compiler).

- **Canvas** `.gc`: n2 base, minor grid 16 px, major 128 px. Positions and node widths snap to 16 px.
- **Node** `.gn`: n4 body, n6 border, radius 8. Widths in 16 px steps (112 collapsed, 128 to 144 compact, 176 to 208 standard, 224 root). Header 28 px with a 3 px category stripe and a 16 % tint. Pin rows 22 px; inputs left, outputs right, one row can hold both. Preview 64 px (96 for textures).
- **Node states**: hover border n8; selected = 2 px frost ring (a fill would hide the category tint); error = danger border plus `✕ n errors` badge and a message line; warning the same in yellow; paused = warning ring plus a "Paused here" chip; collapsed = header only.
- **Pins**: shape gives the kind, colour gives the type. Circle = one value, arrow = exec, square = many, diamond = stream, double ring = writes. Filled = connected; a free required input gets a danger ring.
- **Pin type colours**: bool d6, int d7, float d4, vec2/3 d3, colour/vec4 d5, texture d8, handle d2, string n10, exec n12. d1 (ember) is never a pin colour.
- **Wires**: cubic bezier, tangents clamp(dx/2, 40, 160) px. Data 2 px, exec 3 px, constant on screen. Selected wires 3 px with a frost glow; invalid wires danger and dashed with the reason in the status line; debug paths that ran get moving dashes.
- **Wire badges** (owner 2026-12-02): every graph flavour puts wire-owned badges on the wire itself: transition conditions (state machine), `cast → T` (material, reactor). Node problems (error, warning) stay on the node.
- **Knot**, **comment frame**, **debug value chip**, **breakpoint disc**, **minimap** (180 × 108), **breadcrumb** (Alt Up = parent).
- **Zoom levels**: full at 75 % and up; plain values from 40 %; header only from 20 %; map view below.
- **Drag from a pin** opens node search filtered by type; hits name the pin they would connect to. Compatible pins halo, cast-compatible ones show `cast → T`, incompatible ones drop to 30 %.
- **Keys**: Tab or right-click search, F frame selection, Home frame all, C comment, H collapse, Q straighten, Ctrl G make function, F7 compile, F9 breakpoint, F5 / F10 / F11 continue / step over / step into.
- **Commit**: every edit is one undo step; a drag of N nodes is one step. Live recompile 300 ms after a commit.

Added by later passes on the same kit: the node **stat strip** `.gst` (PCG; count, time, cache state as icon plus word), **attached rows** for decorators and services, the **execution order badge**, **result chips**, **condition chips**, **pill nodes** and the **active ring** (logic graphs), and per-flavour category colour lists.

### 2.2 Timeline kit

Owner: animation (screen F). Used by the clip editor, Animator 2D, Sequence editor, particle system editor, curve fields over particle lifetime and the behaviour-tree ticks drawer.

- **Island stack**: transport 38 px, ruler 24 px, rows 24 px with a 250 px header column, zoom bar 16 px.
- **Row** `.tl-row`: fixed 24 px; states group, hover, selected, muted.
- **Ruler** and **overlay**: major and minor ticks, out-of-range shade, IN and OUT markers, playhead with its tag (ember), marquee, drag tip.
- **Key**: shape shows interpolation (circle cubic, diamond linear, square constant); colour shows state (selected, hover, keyboard cursor, drag ghost). Summary keys on group rows.
- **Section** (clips, shots, audio, loops) with a blend ramp; **notify** as a flag stem with a label.
- **Transport**: play ember, record danger red with the word REC, time field, f / s / TC segment, speed, range, snap.
- **Curve view**: same lane width, normalised band, axis-coloured channels, handles on selected keys only. Dopesheet and curves are one island with a mode segment, never two windows.
- **Frame cell**: a flipbook frame whose width is its hold; reused by texture flipbooks and particle sub-UV strips.
- **Keys**: click selects, drag on empty lane = marquee across rows, Alt drag scales around the playhead, Esc during a drag returns. `,` `.` step a frame; I and O set the range. One undo step per drag.

The profiler adds a read-only sibling, the **trace track**: label column plus zone lane with 16 px zones, depth rows, hatched waits, interaction arrows and counter tracks on the same axis. It shares the ruler and the current-time marker, not the key rows.

### 2.3 Viewport and brush kit

Owner: viewport-tools. Used by scene editing, landscape, texture paint, mesh editing, sculpt and the Populate brush.

- **Gizmo**: radius 96 px on screen (setting 64 to 160), 8 px hit tolerance. Handle states change colour only, never thickness: idle axis colour, hover lighter, active n12 with the rest at 30 %, locked n9 dashed, grazing (under 25 % projected length) faded and unpickable, occluded at 30 % and dashed.
- **Drag readout** `.ro`: mono chip 16 px from the cursor; line 1 axis, delta, step in effect and space, line 2 the absolute result. Typing a number during a drag enters an exact delta.
- **Snap split button**: icon toggle plus a value that is always visible; the value opens a step list.
- **Visualiser rules**: per viewport, per system an icon checkbox and an Always / Selected / Off segment, plus icon size, distance cut and cap. Shapes are neutral n10; collision teal d7; nav links amber d3; never frost.
- **Grouped icon toolbar**: label plus icon buttons; active = frost 800 fill plus a 2 px bottom bar; tooltips give name and key.
- **Tool options strip**: one 38 px row between the tab band and the viewport; never wraps, overflow to `⋯`.
- **Brush cursor**: dashed outer ring = size, solid inner ring = falloff start, frost fill = strength × pressure, centre cross. Projected on the surface. A mirrored ghost ring shows symmetry.
- **Brush panel**: Preset, Size (World / Screen), Strength, Falloff (segment plus curve well), Stroke, Stamp grid, Pen pressure. Tools add their own sections below (Symmetry, Mask, Resolution).
- **Brush keys** (shared by landscape, texture paint and sculpt): `[` `]` size, Shift `[` `]` strength, Ctrl inverts, Shift smooths, Alt drag resizes and changes strength. One undo step per stroke.

Mesh adds the **stats island**, **view-mode dropdown** with separate overlay toggles, **overlay legend chips** (data palette, never frost), the **axis toggle group** for symmetry and constraints, and the **op island** (fields, Cancel, Apply, live preview).

### 2.4 Ops parts

Owner: ops.

- **Log row**: 22 px mono grid, fixed columns (time, level icon plus word, channel, code, message, source), `×N` duplicate badge, `+N lines` fold marker, faint red tint on errors.
- **Level chip**: toggle chip with icon, word and count; a set filter, not a segment.
- **Details strip**: fixed-height strip under a list; key/value grid plus a snippet; never changes row layout.
- **New-rows pill**: "212 new · 1 error" over a scrolled list; jumps to the tail.
- **Toasts**: bottom-right, 340 px, at most 3 plus an "N more" bar. Kinds: auto-dismiss with a timer line (6 s), sticky error, progress. Toasts never take focus; same-kind events within 2 s merge. No toast when the source is visible. Quiet mode lets only errors pop.
- **History row**: 44 px with an unread dot plus bold.
- **Phase card**: equal-width card with state word, counts and its own bar, for any multi-stage job (build, bake, navmesh, lightmap).
- **Footer slot**: fixed width, truncates; contents change, width never.
- **Check list**: ✓ / ⚠ / ✕ rows with a fix link, for pre-action validation (commit, build). From the VCS screen.

### 2.5 Data parts

- **Stat strips**: the node stat strip (PCG), stage cost bars (particles), the mesh stats island and the budget meter (6 px bar with a budget tick; over budget turns yellow, always with a number and a word).
- **Data drawer** (PCG): Data / Timing / Problems tabs, up to 4 pinned outputs, domain segment, scope picker, token filter (`@slope > 20`), row count, fixed 26 px attribute table synced with viewport selection. Ctrl C copies rows as CSV. Reusable for particle attributes and the profiler.
- **Partition grid overlay** (PCG): cells with status as glyph plus word (done, running %, stale, failed, unloaded), cost-heatmap toggle, matching cell list. Reusable for streaming, nav and lighting bakes.
- **Diff and compare**: the compare wipe (texture: A/B chips, 2 px split with a handle, metric chip, Wipe / Side by side / Difference), the material instance A/B preview, the VCS image diff, and the **diff table** (property, B, A, changed cells tinted; a merge variant with a Mine / Theirs segment per row).
- **Inheritance markers** (particles): dim "parent" and yellow "n overrides" on cards; per field the frost changed dot and ↺ from section 5.2.
- **Weighted list row** (PCG): thumbnail, name, weight bar and normalised percent. Reusable for loot tables and random sound containers.

### 2.6 Kit merge list

*Claude's call*, to do after owner review. Today each mockup copies its kit block into its own `<style>`. These move into `editor-kit.css`:

- Graph kit: `.gc .gn .gh .gp .gpv .gmsg .gbx .pi` (with `.x .a .m .w .on .ok .no`), pin type colours, `.gw .gk .gf .gdv .gbp .gmm .gbc .gst`; logic parts `.bd .bsv .eo .bst .cc .pill .bb`.
- Timeline kit: `.tl-row .tl-h .tl-l .tl-ru .tl-ov .tl-sh .tl-rm .tl-tp .tl-zb .mq .tip .sx .bl .nf .ce .cell`, the key, and the trace track.
- Viewport and brush: readout, snap split, grouped icon toolbar, tool options strip, brush cursor, falloff well, stamp grid, stats island, axis toggle group, option card, op island.
- Ops and data: log row, level chip, details strip, new-rows pill, toast kinds, history row, phase card, footer slot, check list, VCS badge, stage band `.stg`, module card, `.meter .grad .mini .heat .bnd .inh .ovr`, compare wipe, diff table.

Class-name clashes to resolve on merge:

| Class | Clash | Proposed rename |
|-------|-------|-----------------|
| `.tc` | graph pin type colour (vec4) vs timeline time field | pin types become one family: `.pt-bool .pt-int .pt-float .pt-vec .pt-col .pt-tex .pt-hnd .pt-str .pt-exec`; time field `.tl-time` |
| `.tb` | kit toolbar vs graph bool pin (worked around as `.tbo`) | kit keeps `.tb`; `.tbo` goes away with the `pt-` family |
| `.k` | kit menu shortcut `.mi .k` vs timeline key | timeline key `.tl-key` (modifiers unchanged); `.mini` uses it too |
| `.mh` | kit modal header vs particle module card header (worked around as `.mhd`) | module card parts `.mc-h` and `.mc-b`; kit keeps `.mh` |
| `.r` | kit form row `.r` vs kit `.status .r` (right group) | status group `.status .end`; `.r` stays the form row |
| `.ro` | drag readout chip (viewport, mesh, texture) vs output-side pin `.pi.ro` (graph, particles, PCG, logic) | readout `.readout`; output pin `.pi.out` |

## 3. Graph and material

**Purpose.** Technical artists build materials; programmers and designers write visual scripts (Coding) and reactor bodies (Reactors). Every graph is a document tab with the canvas in the centre and islands around it.

**Screens.** A shows the anatomy with every state. B is the material editor: parameters island, graph with per-node eye toggles, a root Surface node, preview island, root properties, and a drawer with shader stats per pass and a Problems list. C is the material instance: large preview with an A/B wipe, parent chain as chips, an Overridden / Inherited / All segment, override rows with the frost dot and ↺, inherited rows dim with their source named. D shows Coding paused at a breakpoint and a Reactor body for `checkDeath`.

**Key calls** (*Claude's call*):

- Node selection is a frost ring, not fill and bar, so the category tint stays visible and it reads at any zoom.
- Pin shape carries the kind, colour carries the type (Blender shapes, Unreal colours); colour-blind safe.
- The root node follows layer toggles (base, clearcoat, sheen, subsurface, emissive, displacement) instead of a shading-model enum, because S16 composes layers at compile time.
- Live recompile 300 ms after a commit; Compile (F7) is the one primary.
- Instance ↺ resets to the parent's value, not the material default.
- Paused node uses a warning ring, not ember.
- Reactor parameters are set by name; no write wire into the entry node.
- Handle pins use d2 (the frost hue). Selection on the canvas is a ring, never a pin colour (open, see section 15).

**New parts.** The whole graph kit (2.1), the graph search popup with target-pin hits, the A/B instance preview.

## 4. Logic graphs

**Purpose.** Designers and AI programmers author NPC behaviour as behaviour trees (BT). Animators and gameplay programmers author state machines (SM): locomotion in the animation graph, gameplay logic as plain SM assets. Both are debugged live on a running actor, in the editor or on a dedicated server.

**Screens.** A: BT_Guard paused while debugging Guard_07 on the server. Debug actor picker, blackboard with live values, Problems, an auto-laid-out tree with order badges, decorators above and services below each header with live values, result chips, the selected decorator's abort scope drawn as dashed outlines, and a ticks drawer with 10 s of history. B: ABP_Hero › Locomotion live on client 1, states that show what they play, transitions with one condition chip each, a live transition with progress, active states with a white ring. C compares logic graphs with free graphs. D: the blackboard panel with all row states, shared with Coding variables and animation parameters.

**Key calls** (*Claude's call*):

- BT and gameplay SM run in a private `Brain` component from the owner's pre-physics tick, not as reactors: they keep latent state across frames. Incoming events reach the blackboard through an engine reactor; effects go out as sends. Animation SMs run in the per-instance animation task.
- Blackboard keys are private; "Readable" mirrors a key into the actor's shared component at stage end. Nobody writes another actor's state.
- BT layout is automatic; users reorder and reparent, never place. Order can never disagree with position.
- Decorators and services stay attached as one-line rows with live values.
- Abort scope is drawn on hover and selection, the main BT debugging pain.
- Any state is scoped to its machine and lists exceptions.
- Inertialisation is the default transition blend.
- Picking an actor in the viewport or hierarchy while the tab is open makes it the debug target.

**New parts.** Attached row, execution order badge, result chip, condition chip, pill node, transition arrow, active ring, blackboard row, ticks drawer.

## 5. PCG

**Purpose.** Environment artists and level designers fill large worlds; technical artists build the rules. Engine anchors: S33 (generator is a pure function of seed, cell, version and inputs; typed point sets; content-hashed cache), S25 (foliage instances derive from scatter; only hand overrides are stored). Graph authoring waits for the S47 compiler (Q33.2); until then generators are hand-written.

**Screens.** A: the `Forest_Scatter` graph, every node with a stat strip, a Node / Graph inspector (parameters, seed Inherit / Offset / Fixed, debug points, cost and cache) and the data drawer. B: scene tab with a split viewport (result, and a top-down debug view of kept and rejected points over the partition grid), regenerate mode segment, Regenerate as primary, the Generation island with budget slider and cell list. C: the `PS_Forest_Mixed` placement set with "pick one by weight" and "each by chance" groups, seeded distribution preview, entry inspector, and the two entry points (Spawn node and Populate brush). D: the in-scene component with Live / Baked state, overrides, and a Hand edits section with orphans.

**Key calls** (*Claude's call*):

- The data source follows the scene selection (Unreal 5.4 makes you pick a debug object first).
- Stats are always on the node, so users see where points vanish.
- Default regenerate mode is On release; Live is opt-in and pauses itself when over budget.
- One placement set asset feeds both the Spawn node and the Populate brush; painted instances are S25 overrides and respect spacing against generated ones.
- Hand edits are an override layer keyed by cell and point seed. Orphans are kept and listed, never dropped.
- Bake is a state, not an export: Live → Baked → Live keeps hand edits.
- New seed, Clean and Baked → Live confirm inline in the panel, never in a modal.

**New parts.** Node stat strip, data drawer, partition grid overlay, regenerate mode segment with budget slider, weighted list row, hand-edit markers, PCG pin and category colours.

## 6. Particles

**Purpose.** VFX artists build emitters and systems; level designers place them; tech artists keep them in budget. S24 shapes the model: an `EmitterAsset` is an ordered set of modules that declare what they read and write; the compiler fuses them into GPU sim stages with fixed pools. Cosmetic particles are client-only; gameplay particles are CPU actors.

**Screens.** A: the emitter editor with the module stack in four stage bands (Spawn, Initialize, Update, Render) with measured cost per stage, module cards with attribute chips, inline mini curves and gradients, inheritance markers, the preview with fixed bounds, a custom module graph under it, emitter stats against budget and render settings. B: the system editor, a timeline with one row per emitter, an events table, exposed parameters and a scalability table. C: preview transport, debug overlays, overdraw heat ramp, budget table. D: a placed system's properties and the edit-in-place banner.

**Key calls** (*Claude's call*):

- The stack is the emitter; a graph lives only inside a custom module. Niagara users mix up stack and graph.
- Cost is shown per sim stage, not per module, because fused modules cannot be timed one by one.
- Inheritance is always visible; parent edits arrive as one batched notice.
- Fixed seed is for repeatable previews only; it does not promise gameplay determinism.
- Edit in place edits the asset, and the banner counts the affected placements. No hidden per-placement forks.
- Solo lives in the row context menu and shows as a word in the row.
- Dragging a module into another stage is refused, with the reason in the status line.

**New parts.** Stage band, module card, inheritance markers, mini curve, gradient field, budget meter, bounds overlay, heat ramp.

## 7. Animation and sequence

**Purpose.** Animators set up skeletons, clean up clips, author 2D sprite animation and cut cinematics. Engine anchors: S36 (ACL, retargeting, morph targets, root motion) and W56 (start offsets and hit windows for scheduled combat actions). Notifies and hit windows feed the A1 animation slot's event batch.

**Screens.** A: skeleton editor (bone, socket and virtual-bone tree; selected chain in the viewport; retarget section). B: clip dopesheet with Auto key on (REC), bone tracks folding to Location / Rotation / Scale, curve tracks, notifies and a hit-window track. B2: the same island in curve mode. C: Animator 2D with Flipbook / Skeletal segment, weight brush, onion skin and frame cells. D: Sequence editor with camera gate, cuts, shots, bindings, sections, audio, events, a subsequence and Render sequence as the primary. E: blend space preview. F: the timeline kit spec.

**Key calls** (*Claude's call*):

- Playhead in ember; recording in danger red with the word REC (Blender and Unreal convention).
- Key shape shows interpolation; colour stays free for state.
- Dopesheet and curves are one island with a mode segment.
- Handles on selected keys only; auto-clamped tangents by default; weighted tangents off.
- Skeleton, preview mesh and retarget profile in one editor; the preview mesh is a viewport chip.
- Bones display the selected chain by default.
- One Animator 2D with Flipbook and Skeletal modes.
- The cinematic asset is named `Sequence`; "Timeline" stays the kit's name.
- Shots are sections on one Shots track, each pointing at a sub-Sequence with takes.
- A hit-window notify track type, from W56.
- Auto key off: viewport edits are a temporary pose, discarded when the playhead moves, with a footer hint.

**New parts.** The timeline kit (2.2).

## 8. Texture

**Purpose.** Artists check what a cooked texture looks like and costs, slice sprite sheets and UI atlases, do light processing (channel packing, levels, seams) and paint small fixes. Engine anchors: per-asset import settings (design page 7.1), usage groups (7.2), LZ4HC 9 (W03.5), mip streaming and later virtual textures (S17), materials v2 channel names (S16).

**Screens.** A: viewer with channel toggles, mip slider, EV, and compare on (lossless source vs cooked BC7, PSNR chip, Wipe / Side by side / Difference ×8), a pixel inspector, the Info island and a states strip (pixel grid, alpha mask, cube cross, HDR). B: slicing with a slice list, method strip (Manual, Grid size, Grid count, Auto), 9-slice guides, pivot, and the Pack atlas dialog. C: adjust, an ordered processing stack, tiling preview with seam guides, channel pack to ORM, and the "Where edits live" segment. D: paint with layers, channel targets, a shared 3D and UV cursor and the shared brush panel.

**Key calls** (*Claude's call*):

- One document per texture with four tool groups (View, Slice, Adjust, Paint) instead of separate editors.
- Compare defaults to source vs cooked for this platform, plus "Try format" (a throwaway cook on a background fiber, never written).
- The viewer forces mip 0 while the tab is open, and the footer says so.
- Re-slicing defaults to Keep existing; slices have stable ids; naming patterns apply to new slices only.
- Processing is stored with the import settings and survives reimport. Baking writes a new sibling source file and never overwrites the artist's file.
- Channel pack builds a new texture asset with its inputs as dependencies.
- Paint layers are their own source, flattened on cook; the imported image is the locked base layer.
- One layer stack writes the ticked channels; Substance stays the authoring tool.

**New parts.** Channel toggle set, compare wipe, pixel inspector readout, ordered step stack, channel pack row, 9-point pivot picker, "Where edits live" section.

## 9. Mesh and sculpt

**Purpose.** Check a mesh (LODs, materials, collision, UVs, cost), fix small things without a DCC round trip, block out levels and do light sculpting on rocks. Not a DCC replacement. Engine up axis is Y (`vec3_up { 0, 1, 0 }` in `src/Engine.Common/Math/Coordinates.hpp`).

**Screens.** A: viewer with an outline island, view-mode dropdown, LOD split button, overlays, stats island, UV panel, material slots and the LOD table beside micropoly stand-in fields. B: editor in the same tab with tool groups Select, Model, Create, UV and Collide, an extrude op island with live preview and a short history. B2: the decision on the first edit of an imported mesh. C: sculpt with the shared options strip, symmetry, mirrored ghost cursor, mask and a Resolution section. D: tile states and the hover card.

**Key calls** (*Claude's call*):

- Edits to an imported mesh go to an editable copy (default, with "swap users" in this scene), not an override layer, because topology edits cannot be replayed reliably after reimport.
- No dyntopo: voxel remesh plus one-way subdivide.
- One tab with tool groups instead of modes; Esc backs out one layer (op, component mode, viewer).
- Classic LODs stay beside micropoly as the pinned fallback.
- Overlay colours come from the data palette; frost is selection only.
- A failed micropoly build keeps the classic LODs and says so.
- Primitives add to the open mesh; "New blockout mesh" makes a native asset that never asks B2.
- Micropoly rebuilds in the background on save, never per op or stroke.

**New parts.** Stats island, view-mode dropdown with overlay toggles, overlay legend chips, axis toggle group, option card, op island, source link chip, LOD strip.

## 10. Viewport tools

**Purpose.** Place, align and inspect scene content and shape terrain in place, and set the viewport tool language the other tools reuse. Engine anchors: S44 (picking, gizmos as a render-graph overlay), S45 (transactions, drag coalescing), S27 and S28 (terrain tiles, brush op log per tile), S25 (foliage overrides).

**Screens.** A: translate drag with snap, ghost, readout and an occluded handle; rotate, scale and handle states. B: component visualisers and the per-viewport Visualisers panel. C: viewport toolbar (Q W E R T, space, pivot, snap split buttons, camera speed, view mode, searchable Show menu). D: landscape brush in place with the Shape / Surface / Populate toolbar, options strip, projected cursor and footer stats. E: the shared brush panel and a table of which tool uses which part.

**Key calls** (*Claude's call*):

- Hover and active change colour only, never thickness (the no-shift rule, carried into the viewport).
- In the universal gizmo, translate arrows sit outside the rotate rings to remove pick ambiguity.
- Visualisers are neutral n10; collision d7, nav links d3; never frost.
- Ctrl inverts and Shift smooths on every brush (Blender habit).
- Snap values are always visible on the toolbar; the readout names the step in effect.
- Visualiser rules are per viewport.
- Brush size is World on terrain and Screen on meshes by default.
- Parts behind geometry are dimmed and dashed, never fully hidden.
- Populate hands off to the placement tools (PCG screen C), which reuse cursor and panel.
- Gizmo labels follow Y up, now confirmed in the engine.

**New parts.** The viewport and brush kit (2.3).

## 11. Ops: log, notifications, build

**Purpose.** All three report on background work. The log says what happened and where, notifications say that something finished or failed without interrupting, and the build tab turns the planned `heliogrim build` CLI (W53.3, W53.5) into a form, profiles and a live status view.

**Screens.** A: log tab with channel tree, session picker (previous runs from rotated files), level chips, token search (`level:warn+ cat:Render`), collapse duplicates, follow tail, the new-rows pill and the details strip with the rendered diagnostic. A2: docked log panel. B: toast stack and the history popup. C: build profiles (role is part of the profile) and the form, with a confirm modal only when a decision is needed. C2: six phase cards, Problems linked to assets, the run's log and a result table with size changes. D: status footer states.

**Key calls** (*Claude's call*):

- Level chips are toggles (levels are a set); "minimum level" stays as the `level:warn+` token.
- Error rows get a faint red tint as well as icon and word.
- Channels are dotted names (`Render.Pipeline`). The current `Logger::log(level, msg)` has no channel; this needs a logger change.
- Errors stay; info and success auto-dismiss after 6 s. Quiet mode = errors only. No toast when the source is visible.
- Cook continues past failed assets and lists all errors; the phase fails at its end.
- Confirm only when a decision is needed (unsaved assets, full recook, low disk).
- Enter on a log row opens the source: C++ in the IDE, `.asl` spans in the shader tab, assets in their editor.

**New parts.** The ops parts (2.4).

## 12. Profiler, capture, memory

**Purpose.** Find the cause of a slow frame fast, and inspect a render graph frame in the engine's own terms instead of API handles.

**Screens.** A: CPU profiler with a target picker, CPU / GPU / Memory segment, a frame strip stacked by Game, Physics and Render with a budget line and ▲ markers, a timeline of task-graph stages, workers and fibers (parked fibers hatched with the reason, unpark arrows), a GPU queue row, counter tracks, zone details, a statistics table with Δ against a second capture, and a flame graph. B: GPU capture with a passes-and-draws tree by shape slot, the render graph frame on a GPU time axis with barriers, async compute as ghosts, resource lifetime and aliasing, a texture viewer, pipeline state and a typed buffer table. C: memory by category over time, top consumers and streaming pools.

**Key calls** (*Claude's call*):

- Live edge in ember (playhead allowance); zone selection is a 2 px frost outline, since the fill carries the lane.
- Lane colours d7, d3, d6 plus solid, dotted and dashed outlines; d1 is not used in charts.
- Counters are tracks on the same time axis, not a separate plots window.
- Capture lives in the editor and is named by the compiled graph. Shader edit-and-replay is out of v1.
- Async compute passes show as ghosts because v2 submits everything on graphics (Q14.1).
- `[` and `]` jump to the previous or next frame over budget; Enter on a statistics row highlights every instance.

**New parts.** Frame strip, trace track and counter track, lane legend, texture viewer toolbar, target picker.

## 13. Version control

**Purpose.** Everyone saving assets into a shared repository: see status where assets are, lock binary assets before conflicts happen, and merge per property instead of per file.

**Screens.** D: badges on hierarchy rows and tiles (Modified, Added, Locked by you, Locked by a named person, Out of date, Conflicted), three edit-time states, a changelist panel with named groups, checks before commit and a disabled Commit that says why, and footer branch state. E: revision list, property diff with only changed rows, texture visual diff, and a Text mode for the canonical text form. F: one summary toast for a pull, and a conflict modal with Base, Mine and Theirs and a per-property Mine / Theirs segment; binary payloads are taken whole.

**Key calls** (*Claude's call*):

- The first edit of a binary asset takes the lock without a dialog; a failed lock makes the asset read-only with the reason.
- Named changelists for git too, one panel for both providers.
- Hierarchy rows show the status of the asset they place; no one-file-per-actor assumption.
- The conflict modal steps through all conflicted assets of a pull; Esc keeps them conflicted and badged.
- Lock and commit are not undoable; Revert is in the context menu.

**New parts.** VCS badge, check list, diff table and its merge variant, image compare.

## 14. Cross-tool consistency check

The passes ran in parallel, so some details disagree. Each resolution below is *Claude's call*.

1. **Frame keys.** Graph, viewport and mesh use F (selection) and Home (all). Timelines use F and A, and Home / End go to range in and out; the log and ticks drawer use End for "back to live". Texture uses F for fit. Resolution: F frames the selection everywhere (fit when nothing is selected). On spatial canvases Home frames all. On time surfaces Home and End move to the start and end of time (range in / out, log tail, live), and A frames all.
2. **F5 and F11.** The graph kit uses F5 / F10 / F11 for debugging; PCG uses F5 for a manual regenerate and GPU capture uses F11 for "capture next frame". Resolution: F5 / F10 / F11 stay debug keys everywhere. PCG regenerate moves to F7, the kit's rebuild key. Capture moves to Ctrl F11 (not F12: Windows reserves F12 as the debugger break key).
3. **Space.** Particles use Space for play / pause; the animation key cursor uses Space to toggle key selection. Resolution: Space plays and pauses on every timeline and preview; the key cursor toggles selection with Ctrl Space.
4. **Mesh view-mode keys.** Mesh binds 1, 2, W, N, U, V, L, C to view modes, but 1 to 4 are its select modes, W is the translate tool and V is vertex snap. Resolution: view modes move to Alt plus the same letter (Alt 1, Alt W, …), as Unreal does for view modes. Number keys always pick a tool in the active group, so mesh select modes and landscape tools follow one rule.
5. **Ember use.** Animation, particles, logic-graph ticks and the profiler live edge all use an ember time marker; the Sequence editor then shows three ember items (play, playhead, Render sequence). The ops size bar uses `--d1`, which reads as ember, while graph and profiler avoid d1 in data. Resolution: ember time marker allowed once per view, plus play and the one primary. d1 is never a data series; the ops size bar moves to d3, d7, d8.
6. **Frost outside selection.** Handle pins use d2 (frost hue); the BT "Running" state uses frost text; particles' update stage, BT subtrees and PCG instances use d2. Resolution: frost (frost 500 and its tints) only for selection, focus and links. d2 may stay as a category or pin colour because selection on canvases is a ring plus glow, never a colour on a pin or stripe. Running uses n12 text with a spinner icon and the word.
7. **Debug and live rings.** Graph paused = warning ring; SM active state = n12 ring; gizmo active axis = n12; node selection = frost ring; profiler zone selection = frost outline. These agree. Resolution: write them down as one table in the kit: frost = selected, n12 = active or live, warning = paused, danger = error, moving dashes = executed path.
8. **Modes vs tool groups.** The exploration ruled out a mode rail; mesh says "no modes, tool groups"; texture draws a "Mode group" (View, Slice, Adjust, Paint); landscape "leaves edit" on a second Esc. Resolution: call them tool groups everywhere and draw them as the grouped icon toolbar at the start of the tab's options strip. Picking a tool enters it; Esc backs out one layer, as section 6.3 says. Groups that do not apply stay visible, greyed with a reason.
9. **Where edits to imported assets live.** Texture stores processing with the import settings and paint as its own layers; mesh makes an editable copy behind a modal; PCG keeps an override layer keyed by point id; particles' edit in place writes the asset. Resolution: one rule. Edits that can be replayed on a new source live in a layer stored with the asset (texture processing and paint, PCG hand edits). Edits that cannot be replayed (mesh topology) need a copy. Source files are never overwritten. Texture's inline section and mesh's modal use the same title, "Where edits live", and the same option card.
10. **Compare names.** Texture uses Wipe / Side by side / Difference; the material instance uses Off / Wipe / Side by side; VCS uses Swipe / Side by side / Difference. Resolution: one compare component with Wipe / Side by side / Difference; on and off is a toggle (C in texture), not a segment item.
11. **Two timelines.** The profiler's trace track and the timeline kit both claim to fit sequencer tracks. Resolution: two kits that share ruler, overlay and time marker. The timeline kit is for editing (24 px rows, keys, sections); the trace track is read-only (zones, depth rows, counters). The BT ticks drawer uses the timeline kit.
12. **Override markers.** Particles mark cards with a yellow "n overrides"; material instances and PCG use the frost dot per field. Both are allowed by section 5 (frost dot per field, yellow for override notices). Resolution: frost dot and ↺ per field; the yellow count word only on a card or section header that summarises fields.
13. **Rebuild triggers.** Material recompiles 300 ms after a commit; particles compile on commit with a debounce; PCG defaults to On release with opt-in Live. Resolution: one model, "commit then debounce 300 ms", with F7 to force. PCG adds the Live / On release / Manual segment only because generation can exceed a frame budget.
14. **Problems lists.** Material, BT, PCG and build each draw a Problems list. Resolution: one Problems component (diagnostic rows with code, Enter selects and frames the source), fed per job, which is also the answer ops proposes for "one log plus Problems per job".

Brush keys (Ctrl inverts, Shift smooths, `[` `]` size), toast batching, fixed footer slots and inline confirmations already agree across all passes.

## 15. Open for the owner

All **Open**. Each line is a question; details, recommendation and reasons are in the run's `owner-decisions.md` (engine checkout, `.superpowers/brainstorm/editor-tools-2026-12-01/`).

Cross-tool:

- Kit merge and class renames from section 2.6.
- Ember time marker once per view (playhead, live edge).
- Frost only for selection; d2 allowed as a pin and category colour.
- Key map resolutions from section 14 (frame keys, F5 / F11, Space, Alt view modes).
- Tool groups instead of modes, including texture.
- One rule for where edits to imported assets live.

Graph and material:

- Curved wires only, or orthogonal routing later as a setting.
- ~~Reactor bodies authored as graphs, or read-only flow view only.~~ **Decided** 2026-12-01: reactors are built as graphs (visual programming); the engine emits the C++, which is not a UI concern.
- Built-in "tidy selection" auto layout, selection only.

Logic graphs:

- BT plus SM, or one StateTree-like asset.
- Brain tick stage: pre-physics by default.
- Debug history: 10 s per watched actor.
- Utility-scored selector in v1 or later.

PCG:

- Inspection parts before the S47 graph compiler.
- Hand edits as an override layer, or freeze touched cells.
- One placement set for graph and brush.
- Default regenerate mode On release.

Particles:

- Read-only whole-emitter graph view.
- Budget source: effect class assets or project settings.
- Event-spawned emitters across systems.
- CPU emitters in the editor.

Animation:

- Cinematic asset name `Sequence`.
- Retarget profile inside the Skeleton editor or as an asset.
- 2D skeletal scope.

Texture:

- Paint scope (in-engine painting at all, 2D first).
- Never overwrite source files when baking.
- Slices as texture data or separate Sprite assets.
- Virtual texture residency view after S17.

Mesh and sculpt:

- Replay edits on reimport.
- Stored multires levels.
- B2 defaults (copy, swap users in this scene).
- Sculpt vertex budget (warn at 4 M).

Viewport tools:

- Brush modifier keys (Ctrl invert, Shift smooth).
- Brush size unit default per tool.
- Gizmo occlusion (dimmed and dashed).
- Up axis: resolved, Y up (`Coordinates.hpp`).

Ops:

- Log channels in `Logger::log`.
- One log plus Problems per job.
- Cook continues past failures.
- Toast timings as settings.

Profiler, capture, VCS:

- Profiler data source: settled by **Decided** Q04.1 (own binary trace format plus a Perfetto converter; the in-editor viewer waits for S43). The profiler screens read that format; Tracy is reference only.
- Capture backend: Q04.1 asks for `VK_EXT_debug_utils` pass labels so external tools (RGP, RenderDoc) show stage names. The in-editor capture view (screen B) is not in the plans; owner to decide whether it stays in scope.
- VCS provider (git plus LFS first, Perforce wording later).
- Auto-lock scope (lockable types only).

## 16. Sources

Collected from the ten design notes, deduplicated. Unless marked, the passes fetched them during the run (2026-12-01).

Epic, Unreal Engine (UE 5.x docs unless noted):

- [Material Editor UI](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-material-editor-ui) (5.3); [Material Instance Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-instance-editor-user-guide?application_version=4.27) (4.27)
- [Behavior Tree overview](https://dev.epicgames.com/documentation/unreal-engine/behavior-tree-in-unreal-engine---overview); [BT decorators](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-behavior-tree-node-reference-decorators); [Overview of State Tree](https://dev.epicgames.com/documentation/unreal-engine/overview-of-state-tree-in-unreal-engine)
- [PCG overview](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-overview-for-unreal-engine); [5.4 release notes](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5.4-release-notes); forum threads on PCG [runtime regeneration](https://forums.unrealengine.com/t/how-to-switch-off-pcg-runtime-regeneration/2118780) and [partitioned generation](https://forums.unrealengine.com/t/partitioned-pcg-component-does-not-generate-on-demand-and-other-bugs/2220564)
- [Overview of Niagara Effects](https://dev.epicgames.com/documentation/unreal-engine/overview-of-niagara-effects-for-unreal-engine); [Emitter Settings](https://dev.epicgames.com/documentation/unreal-engine/emitter-settings-reference-for-niagara-effects-in-unreal-engine); [Niagara Debugger](https://dev.epicgames.com/documentation/unreal-engine/niagara-debugger-for-unreal-engine)
- [Sequencer tracks](https://dev.epicgames.com/documentation/en-us/unreal-engine/cinematic-subscequences-track-in-unreal-engine); [Sequences, Shots and Takes](https://dev.epicgames.com/documentation/en-us/unreal-engine/sequences-shots-and-takes-in-unreal-engine); forum on the [4.14 skeleton editor split](https://forums.unrealengine.com/t/skeleton-editor-window-only-shows-the-mesh-it-was-created-from/377997)
- [Texture Asset Editor](https://dev.epicgames.com/documentation/unreal-engine/texture-asset-editor-in-unreal-engine); [Texture Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-properties?application_version=4.27) (4.27)
- [Modeling Mode](https://dev.epicgames.com/documentation/unreal-engine/modeling-mode-in-unreal-engine); [PolyGroup Edit Tool](https://dev.epicgames.com/documentation/unreal-engine/polygroup-edit-tool-in-unreal-engine)
- [Landscape Brushes](https://dev.epicgames.com/documentation/unreal-engine/landscape-brushes-in-unreal-engine); [Actor Snapping](https://dev.epicgames.com/documentation/unreal-engine/actor-snapping-in-unreal-engine); [UCombinedTransformGizmo API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/InteractiveToolsFramework/UCombinedTransformGizmo)
- [Logging](https://dev.epicgames.com/documentation/en-us/unreal-engine/logging-in-unreal-engine); [FOutputLogFilterSettings](https://dev.epicgames.com/documentation/unreal-engine/API/Developer/OutputLog/FOutputLogFilterSettings?lang=en-US); [Message Log](https://unrealcommunity.wiki/message-log-4wzqj97j) (community wiki)
- [Diff tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/ue-diff-tool-in-unreal-engine)

Unity:

- [Shader Graph window](https://docs.unity3d.com/Packages/com.unity.shadergraph@17.2/manual/Shader-Graph-Window.html) (17.2); [VFX Graph contexts](https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.0/manual/Contexts.html) (17.0)
- [Behavior 1.0 UI](https://docs.unity3d.com/Packages/com.unity.behavior@1.0/manual/user-interface.html) and [changelog](https://docs.unity3d.com/Packages/com.unity.behavior@1.0/changelog/CHANGELOG.html); [Animation transitions](https://docs.unity3d.com/Manual/class-Transition.html) (from memory, not fetched)
- [Timeline 1.8 tracks](https://docs.unity3d.com/Packages/com.unity.timeline@1.8/manual/trk-add.html)
- [Sprite slicing](https://docs.unity3d.com/6000.3/Documentation/Manual/sprite/sprite-editor/automatic-slicing.html) (6000.3); [9-slicing](https://docs.unity3d.com/2023.2/Documentation/Manual/9SliceSprites.html) (2023.2)
- ProBuilder [4.3 edit mode toolbar](https://docs.unity3d.com/Packages/com.unity.probuilder@4.3/manual/edit-mode-toolbar.html) and [6.0 modes](https://docs.unity3d.com/Packages/com.unity.probuilder@6.0/manual/modes.html)
- [Gizmos menu](https://docs.unity3d.com/6000.0/Documentation/Manual/GizmosMenu.html); [Terrain tools](https://docs.unity3d.com/6000.0/Documentation/Manual/terrain-Tools.html); [brush mask filters](https://docs.unity3d.com/Packages/com.unity.terrain-tools@2.0/manual/brush-mask-filters-list.html)
- [Build profiles reference](https://docs.unity3d.com/6000.2/Documentation/Manual/build-profiles-reference.html) (6.2); [Introduction to build profiles](https://docs.unity3d.com/6000.0/Documentation/Manual/build-profiles.html)

Blender:

- [New socket shapes](https://code.blender.org/2025/08/new-socket-shapes/) (dev blog, 2025)
- [Graph Editor](https://docs.blender.org/manual/en/latest/editors/graph_editor/introduction.html) (5.2 manual); [Fundamentals: Graph Editor](https://studio.blender.org/training/blender-fundamentals-45-lts/blender-5-2-graph-editor/)
- [Viewer node](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/output/viewer.html); [Spreadsheet](https://docs.blender.org/manual/en/latest/editors/spreadsheet.html)
- [Adaptive resolution](https://docs.blender.org/manual/en/latest/sculpt_paint/sculpting/introduction/adaptive.html); [Stroke](https://docs.blender.org/manual/en/latest/sculpt_paint/brush/stroke.html) and [Brush settings](https://docs.blender.org/manual/en/latest/sculpt_paint/brush/brush_settings.html)

Godot:

- [Visual shaders](https://docs.godotengine.org/en/stable/tutorials/shaders/visual_shaders.html); [AnimationNodeStateMachineTransition](https://docs.godotengine.org/en/stable/classes/class_animationnodestatemachinetransition.html); [GPUParticles3D](https://docs.godotengine.org/en/stable/classes/class_gpuparticles3d.html); [Importing images](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html); [4.7 release notes](https://godotengine.org/releases/4.7/) (2026-06)

Other tools:

- [Spine graph](http://esotericsoftware.com/spine-graph), [ghosting](http://en.esotericsoftware.com/spine-ghosting), [weights](http://en.esotericsoftware.com/spine-weights)
- [Aseprite slices](https://aseprite.org/docs/slices/) and [Slice API](https://aseprite.org/api/slice)
- Substance 3D Painter [layer stack](https://helpx.adobe.com/substance-3d-painter/interface/layer-stack.html) and [Python Stack class](https://experienceleague.adobe.com/en/docs/substance-3d-dev/painter-python/api/substancepainter-package/textureset-module/stack)
- SideFX, [Houdini Engine for Unreal details panel](https://www.sidefx.com/docs/houdini/unreal/detailspanel.html)
- [ProtonScatter](https://github.com/HungryProton/scatter) (Godot 4)
- PopcornFX v2.5 [timeline](https://documentation.popcornfx.com/PopcornFX/v2.5/editor/effect-editor-panel-overview/timeline.html)
- Opsive, [Behavior Designer conditional aborts](https://opsive.com/support/documentation/behavior-designer/conditional-aborts/) (from memory, not fetched)
- [Tracy releases and manual](https://github.com/wolfpld/tracy/releases) (2023 to 2026); [Superluminal documentation](https://superluminal.eu/docs/documentation.html) (2025)
- RenderDoc [texture viewer](https://renderdoc.org/docs/window/texture_viewer.html) and [object details](https://renderdoc.org/docs/how/how_object_details.html)
- [UE Plastic plugin](https://github.com/SRombauts/UEPlasticPlugin); [UE Git plugin](https://github.com/getnamo/GitSourceControl-Unreal)
- [techarthub, Blueprint organisation](https://techarthub.com/tips-for-blueprint-organization-in-unreal-engine/); [Blueprint auto layout](https://github.com/ibrews/blueprint-auto-layout)
- VS Code [notification guidelines](https://code.visualstudio.com/api/ux-guidelines/notifications); JetBrains [notifications](https://jetbrains.design/intellij/controls/notifications/) and [notification balloons](https://plugins.jetbrains.com/docs/intellij/notification-balloons.html)

Not checked (budget): Godot and ZBrush for mesh editing and sculpt. The mesh mockup was not rendered in a browser during the run.
