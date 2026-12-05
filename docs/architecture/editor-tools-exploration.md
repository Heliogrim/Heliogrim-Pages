# Editor Tool Screens (Exploration)

**Status**: exploration, autonomous design run 2026-12-01, reviewed by the owner in rounds up to 2026-12-05. Follows [Editor UI screens](editor-ui-design.md) (component language, interaction rules, anti-goals) and the [editor UI exploration](editor-ui-exploration.md) (shell, document tabs, islands, landscape in place).

Markers: **Decided** = an earlier owner ruling, restated here. *Claude's call* = set in this run, not yet seen by the owner. **Open** = a question for the owner. Every design point below is *Claude's call* unless it is marked **Decided**. Each tool section names the mockup version the owner accepted as a base, with the date; accepted means the screens are taken as a start, not that every call in them is ruled. Section 15 lists what is still open.

Ten design passes drew the first mockups; later rounds reworked them after owner feedback and added audio, DSP, GPU ISA, scene merge, retargeting, deformation and facial screens. Each mockup is self-contained HTML that links the shared `editor-kit.css`. Open them in a browser; read the CSS for exact values. Mock content (names, numbers) is illustrative. Layout, states, behaviour and rules are the design.

| Tool area | Mockup | Screens |
|-----------|--------|---------|
| Graph kit and material | [graph-material-v3](../assets/editor-ui/graph-material-v3.html) | A graph anatomy and states, B material editor, C material instance with A/B, D flavours (Coding, Reactors), D2 reactor node kit |
| Logic graphs | [logic-graphs-v2](../assets/editor-ui/logic-graphs-v2.html) | A behaviour tree, B state machine, C how logic graphs differ, D blackboard panel |
| PCG | [pcg-v3](../assets/editor-ui/pcg-v3.html), [pcg-v4](../assets/editor-ui/pcg-v4.html) (D) | v3: A PCG graph and layer stack, A2 ground maps, B volumes and PCG brush, C placement sets; v4: D1-D4 in-scene component, depth and spatial readability |
| Particles | [particles-v2](../assets/editor-ui/particles-v2.html) | A emitter editor, B particle system editor, C preview and budget, D placed system |
| Animation and sequence | [animation-v2](../assets/editor-ui/animation-v2.html), [animation-v2b](../assets/editor-ui/animation-v2b.html) | v2: A skeleton, A2 weights view, A3 mirror table and validation, B clip dopesheet, B2 clip curves (weighted tangents); v2b: C/C2 Animator 2D, D-D3 Sequence editor and render dialog, E blend space, F timeline kit |
| Retargeting | [animation-retarget-v2](../assets/editor-ui/animation-retarget-v2.html) | A Chain rig, A2 per-mesh override layer, B retargeter, B2 contact preservation, C retarget batch, C2 contact metrics and correction layer, D rig family, E skeleton editor change, F shot contact pass |
| Deformation | [deformation-v1](../assets/editor-ui/deformation-v1.html) | A/A2 weight paint, numeric, mirror and transfer, B/B2 corrective editor, C deformer stack, D ML deformer, E validation, F deformation per LOD |
| Facial animation | [facial-v1](../assets/editor-ui/facial-v1.html) | A-A3 face rig, shapes and LODs, B/B2 face board and eyes, C-C4 capture, calibration, mapping, audio to face, D facial curves, E hands |
| Texture | [texture-v2](../assets/editor-ui/texture-v2.html) | A viewer and compare, B slicing, C adjust, D paint |
| Mesh and sculpt | [mesh-v2](../assets/editor-ui/mesh-v2.html) | A viewer, A2 sockets and collision, B editor, B2 imported-mesh decision, C sculpt, D standard asset tile and hover card |
| Viewport tools | [viewport-tools-v2](../assets/editor-ui/viewport-tools-v2.html) | A gizmos, B visualisers, C viewport toolbar, D landscape brush, D2 landscape layers, E shared brush panel |
| Ops | [ops-v4](../assets/editor-ui/ops-v4.html) | A log tab, A2 log panel, B toasts and history, C build form and confirm, C2 build status |
| Profiler, capture, memory, VCS | [profiler-capture-vcs-v2](../assets/editor-ui/profiler-capture-vcs-v2.html), [vcs-scene-merge-v1](../assets/editor-ui/vcs-scene-merge-v1.html) | A CPU profiler, B GPU capture, C memory, D VCS status, E history and diff, F pull and conflict; scene merge: A merge document, B prefab instances, C conflicts, D summary |
| GPU ISA | [gpu-isa-v2](../assets/editor-ui/gpu-isa-v2.html) | A disassembly and static stats, B instruction timing, C wavefront occupancy, D unavailable states |
| Audio | [audio-v2](../assets/editor-ui/audio-v2.html) | A sound graph, B mixer console, C spatial sound in scene, D voices, DSP cost and device |
| Audio DSP | [dsp-v2](../assets/editor-ui/dsp-v2.html) | A visualizer kit, A2 states, B effect editors, C insert chain |

The table links the latest version of each mockup; earlier versions stay in the same folder as the iteration trail.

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
- **Wires** (**Decided** 2026-12-01): orthogonal with 8 px rounded corners by default; curved bezier (tangents clamp(dx/2, 40, 160) px) is a per-user setting. Data 2 px, exec 3 px, constant on screen. Selected wires 3 px with a frost glow; invalid wires danger and dashed with the reason in the status line; debug paths that ran get moving dashes.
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

- **Content tier and quality preset** (two scales, never mixed). The content tier is set by the author on an asset or scene and is never shown to players: **Cinematic** (cutscenes, close-ups, offline renders) > **Hero** > **Standard** > **Background**. The quality preset is what the player picks in game settings: Low, Medium, High, Ultra. Cinematic is also a preset, but only in the editor, capture and offline render paths. The preset decides how far down the content tiers full effort reaches. Every tool that grades by importance uses these names: retarget contact limits (Cinematic 1 / 0.5 mm, Hero 2 / 1, Standard 4 / 2, Background 20 / 10), LOD, animation compression, streaming priority, audio priority, particle scalability.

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

**Accepted as a base 2026-12-01** (graph-material-v3, the accepted graph look; logic-graphs-v2 follows it). **Purpose.** Technical artists build materials; programmers and designers write visual scripts (Coding) and reactor bodies (Reactors). Every graph is a document tab with the canvas in the centre and islands around it.

**Screens.** A shows the anatomy with every state: opaque badges in one style, plain header icons, four zoom levels where labels hide instead of shrinking. B is the material editor: parameters island with a Set by kind (Static, Instance, Runtime), graph with per-node eye toggles, a root Surface node, preview island, and a drawer with shader stats per pass and a Problems list. C is the material instance with an A/B wipe, parent chain chips, an Overridden / Inherited / All segment and override rows with the frost dot and ↺. D shows Coding paused at a breakpoint and the reactor `takeDamage`: an overview island with Inboxes, Wake on and bound components, a single Step entry, flag nodes and the D2 reactor node kit.

**Key calls.**

- **Decided** (2026-12-01): wires are orthogonal with 8 px rounded corners by default; curved is a per-user setting (Settings > Graphs > Wire style). Reactors are authored as graphs. Wire-owned badges sit on the wire (2026-12-02). A reactor step may read other actors through a read-only `ActorView`, shared fields only. The "Lift to Exclude" hint is a click, never automatic. Getter evaluation order is not a user concern.
- *Claude's call*: node selection is a frost ring, so the category tint stays visible. Pin shape gives the kind, colour gives the type. The root node follows layer toggles instead of a shading-model enum (S16). Live recompile 300 ms after a commit, Compile (F7) is the one primary. Instance ↺ resets to the parent's value. Paused nodes use a warning ring, not ember. Reactor parameters are set by name. Handle pins use d2 (open, section 15).

**New parts.** The whole graph kit (2.1), the graph search popup with target-pin hits, the A/B instance preview, the runtime-parameter tag.

## 4. Logic graphs

**Accepted as a base 2026-12-01** (logic-graphs-v2, settled). **Purpose.** Designers and AI programmers author NPC behaviour as behaviour trees (BT). Animators and gameplay programmers author state machines (SM): locomotion in the animation graph, gameplay logic as plain SM assets. Both are debugged live on a running actor, in the editor or on a dedicated server.

**Screens.** A: BT_Guard paused while debugging Guard_07 on the server, with the blackboard, an auto-laid-out tree with order badges, attached decorators and services with live values, the abort scope drawn as dashed outlines, and a 10 s ticks drawer. B: ABP_Hero › Locomotion live, with states that show what they play and transitions with one condition chip each, now ending flush at the pills, and a live transition with progress. C compares logic graphs with free graphs. D: the blackboard panel, shared with Coding variables and animation parameters.

**Key calls** (*Claude's call*; the owner prefers condition badges on the wire, now a kit rule):

- BT and gameplay SM run in a private `Brain` component from the owner's pre-physics tick, not as reactors, because they keep latent state. Events reach the blackboard through an engine reactor; effects go out as sends. Animation SMs run in the per-instance animation task.
- Blackboard keys are private; "Readable" mirrors a key into the actor's shared component at stage end.
- BT layout is automatic: users reorder and reparent, never place.
- Abort scope is drawn on hover and selection.
- Any state is scoped to its machine and lists exceptions. Inertialisation is the default transition blend.
- Picking an actor in the viewport or hierarchy while the tab is open makes it the debug target.

**New parts.** Attached row, execution order badge, result chip, condition chip, pill node, transition arrow, active ring, blackboard row, ticks drawer.

## 5. PCG

**Accepted as a base**: pcg-v3 A, A2, B, C on 2026-12-02; the D property panel on 2026-12-04; pcg-v4 (in-scene readability) as a base on 2026-12-04, to be reworked once it runs in the editor, because it is too costly and detached from the real scene rendering. **Purpose.** Environment artists and level designers fill large worlds; technical artists build the rules. Engine anchors: S33 (generator is a pure function of seed, cell, version and inputs; typed point sets; content-hashed cache), S25 (foliage instances derive from scatter; only hand overrides are stored). Graph authoring waits for the S47 compiler (Q33.2).

**Screens.** A: the `Forest_Scatter` graph with an ordered layer stack (child layers, Avoid plus priority, context subgraphs such as "Inside"), a stat strip on every node, content-driven density maps, a Node / Graph inspector and the data drawer. A2: ground maps. B: split viewport with kept and rejected points, one common Volume scene object (shape stack to weight) that converts per consumer, a PCG brush with a sphere cursor, and the Generation island. C: the `PS_Forest_Mixed` placement set. D and pcg-v4 D1-D4: the in-scene component with Live / Baked state, hand edits and orphans, and depth cues so markers and volumes read in a populated scene (Depth toolbar group).

**Key calls.**

- **Decided** (2026-12-02): ground maps are project level, per world. Surfaces per layer (Terrain / Tagged / Any static, default Terrain). Two output kinds first, Render instances and Actors; promotion later. Brush weights may be 3D. Children follow the parent's hand edit.
- *Claude's call*: the data source follows the scene selection; stats are always on the node; default regenerate mode is On release, Live is opt-in; one placement set feeds both the Spawn node and the Populate brush; hand edits are an override layer keyed by cell and point seed, orphans kept and listed; Bake is a state, not an export.

**New parts.** Node stat strip, data drawer, partition grid overlay, regenerate mode segment with budget slider, weighted list row, hand-edit markers, Volume object, depth cues.

## 6. Particles

**Accepted as a base 2026-12-02** (particles-v2, A to D). **Purpose.** VFX artists build emitters and systems; level designers place them; tech artists keep them in budget. S24 shapes the model: an `EmitterAsset` is an ordered set of modules that declare what they read and write; the compiler fuses them into GPU sim stages with fixed pools. Cosmetic particles are client-only; gameplay particles are CPU actors.

**Screens.** A: the emitter editor with the module stack in four stage bands (Spawn, Initialize, Update, Render), cost per stage, module cards with chips that fold into "+N", inheritance markers, a preview with bounds (Box, AABB, Sphere) and a contract-break report. B: the system editor with one timeline row per emitter, a composed-effect preview, events, exposed parameters and a scalability table. C: preview transport, debug overlays, heat ramp, budget table. D: a placed system showing only exposed properties, and the edit-in-place banner.

**Key calls** (*Claude's call*; the owner liked the read/write chips, the contract-break report and the exposed-only property pane):

- The stack is the emitter; a graph lives only inside a custom module.
- Cost is shown per sim stage, not per module, because fused modules cannot be timed one by one.
- Inheritance is always visible; parent edits arrive as one batched notice.
- Fixed seed is for repeatable previews only.
- Edit in place edits the asset, and the banner counts the affected placements.
- Solo lives in the row context menu. A module cannot be dragged into another stage; the reason shows in the status line.
- Selection is on the card header only.

**New parts.** Stage band, module card, inheritance markers, mini curve, gradient field, budget meter, bounds overlay, heat ramp.

## 7. Animation and sequence

**Accepted as a base 2026-12-04** (animation-v2, animation-v2b), with the retarget, deformation and facial passes below. **Purpose.** Animators set up skeletons, clean up clips, author 2D sprite animation, cut cinematics, retarget one library across many characters, and tune deformation and faces. The quality target includes film and single-player work, not only game-at-scale content. Engine anchors: S36 (ACL, retargeting, morph targets, root motion) and W56 (start offsets and hit windows for scheduled combat actions). Notifies and hit windows feed the A1 animation slot's event batch. All inputs are the standard kit inputs (asset slot, vector field, full-width segments).

### 7.1 Skeleton (animation-v2 A, A2, A3)

Taken 2026-12-04. A is the skeleton editor: a bone, socket, virtual-bone and twist-bone tree, a pose segment (Reference, Retarget, Bind read-only, Anim), joint limits per bone (Fixed, Hinge, Cone, Ball) with a viewport gizmo, and link chips to the physics asset and the Chain rig. A2 is the weights view: heatmap per bone, influence count, per-vertex inspector, max influences, normalise, prune, mesh validation. A3 has the mirror table, a validation list with one fix per issue and the import report.

- **Decided** (2026-12-03/04): joint limits are authored once on the bone, and physics and IK inherit and may override. Skin weights live on the mesh asset and are shown and edited from the skeleton editor too. The retarget pose lives on the skeleton.
- *Claude's call*: twist bones are configured on the driver bone; the preview mesh is a viewport chip; bones display the selected chain by default.

### 7.2 Clip (animation-v2 B, B2)

B (taken, with fixes for icon centring, the base-pose asset slot and the track filter) is the dopesheet: root lock, additive base pose, compression codecs with an error-over-time view, a sync-marker row, a hit-window track, and a Keys menu shared with the curve mode. B2 is the curve view with weighted tangents. **Decided** 2026-12-04: tangent weight is a fraction of the segment, clamped 0..1, default 1/3, with a Weighted flag per side; the UI key toggle sets both sides, Broken unlocks per-side editing. Playhead in ember, recording in danger red with the word REC; dopesheet and curves are one island with a mode segment; auto key off makes viewport edits a temporary pose. Animator 2D (C, C2; Flipbook first, Skeletal on the Spine model) and the blend space (E, E2, E3; 1D, 2D and aim offset variants, auto placement from root motion, sync groups, an own per-pose table for aim offsets, smoothing and problem checks marked "Later") were taken 2026-12-04.

### 7.3 Sequence (animation-v2b D, D2, D3, F)

Taken 2026-12-04 (D as a start). The cinematic asset is named `Sequence`. Shots are sections on one Shots track, each pointing at a sub-Sequence with takes. Bindings carry a mode (possess, spawn, runtime) and a missing-binding state. The camera has filmback, lens and focus with rack-focus keys; the render dialog (D3) holds preset, range, passes and tokens. Tracks have a dense 24 px mode and an expanded 64 px mode. In expanded curve tracks (volume, focus, fade) the curve is a grey line and the effective value is the fill under it; an expanded audio track fills with the waveform scaled by the volume curve. The timeline kit spec (F) is in section 2.2.

### 7.4 Retargeting (animation-retarget-v2)

Taken as the start 2026-12-04. The goal is production scale: hundreds or thousands of characters, clips and IK, with film-precise contacts.

- **Chain rig** (`CRG_`, renamed from "IK rig" 2026-12-04): one per skeleton, bound to the Skeleton, so all mesh variants share it. It holds chains, goals, an ordered solver stack and the retarget root. Full-body IK defaults to damped least squares, with FABRIK as the alternative; the choice waits for the lawyer batch (section 14.1).
- **Rig family** (`RF_`): its own asset with template slots and a canonical hub rig. Retargeters are generated hub to member (N-1 instead of pairs). Delivery is baked clips per skeleton by default; runtime retarget is a per-member opt-in. Hub retargeting is pending a lawyer; the fallback is direct pair retargeting.
- **Retargeter** (`RT_`): chain map with auto-map (family slot, exact name, fuzzy) and a confidence bar, per-chain FK and IK, and an op stack. The retarget pose stays on the skeleton; a retargeter stores per-pair offsets only. A **retarget batch** (`RB_`) is a saved clips-by-targets recipe; a source change marks outputs outdated, never auto re-runs.
- **Per-mesh override layer**: lives on the mesh asset, like skin weights, and is edited from the rig and retargeter screens (reference pose delta, proportion deltas, contact points, bone tolerance, validation per mesh). The rig family holds only per-tier limits.
- **Contact pipeline**: contact curves are detected per effector (edits survive re-detect), IK pins the effector within a tolerance, and slide and penetration are measured in mm per clip and mesh. Limits per content tier (editable per family, slide / penetration): Cinematic 1 / 0.5, Hero 2 / 1, Standard 4 / 2, Background 20 / 10. An over-limit cell blocks "done"; waiving needs a note.
- **Correction layer**: hand fixes are an additive local-space layer over the bake. A re-bake re-applies it and re-measures.
- **Shot contact pass** (screen F, Sequence editor): resolves contacts against the shot's terrain and props on demand, per shot and binding, writes a shot layer, and goes outdated when a collider moves.

### 7.5 Deformation (deformation-v1)

Taken for now 2026-12-04. A: weight paint in the skeleton editor's weights view (Weights, Mask and View groups, per-bone locks, symmetry, paint target Bone weights or DQ blend). A2: numeric matrix, mirror, transfer to other meshes and LODs. B and B2: the corrective editor (`CR_`, bound to the skeleton, shapes stored on the mesh as sparse morphs), with an RBF solver and Sculpt in pose. C: a fixed deformer stack per mesh (Skin, Correctives, ML deformer, Morph targets, Surface bind, Cloth proxy). D: the ML deformer with training data, error heatmap and licence fields. E: validation sweeps. F: deformation per LOD.

- *Claude's call*: auto-normalise into unlocked bones only; a fixed stack before any deformer graph; muscle and flesh stay in the DCC (the binding point is a baked cache); only the neural morph model; LOD weights transferred from LOD 0.
- Licence screen: plain RBF, plain dual-quaternion skinning, no vendor names.

### 7.6 Facial (facial-v1)

Taken as a base 2026-12-04; the primary actions (Bake, Apply) and their siblings get repositioned later. A to A3: the face rig asset (`FR_`) with controls, deformers and behaviour tables, a shape library, and a LOD matrix with budgets. B and B2: the face board, on-face controls, pose library, eyes (gaze target, saccades, lid follow, blinks). C to C4: capture takes, actor calibration, the mapping asset (per-control curve, least-squares fit), audio to face and lip sync (rule-based visemes built in, an audio model only as an optional plugin). D: curve layers (Solve, Audio, Pose, Edits), filter and key reduction. E: hands, fingertip IK, prop grips.

- *Claude's call*: clips store control curves only; one hybrid rig kind with LOD membership in one asset; layers everywhere, so cleanup never overwrites edits; grips live on the prop; own rig format with neutral names.

**New parts.** The timeline kit (2.2), the stack component (solver, op and deformer stacks), the contact metrics table.

## 8. Texture

**Accepted as a base 2026-12-02** (texture-v2 A, B, B2, C, D; the R toggle fix 2026-12-03). D (paint) is provisional and will be revisited once it runs. **Purpose.** Artists check what a cooked texture looks like and costs, slice sprite sheets and UI atlases, do light processing (channel packing, levels, seams) and paint small fixes. Engine anchors: per-asset import settings (design page 7.1), usage groups (7.2), LZ4HC 9 (W03.5), mip streaming and later virtual textures (S17), materials v2 channel names (S16).

**Screens.** A: viewer with in-place toggle groups (Channels, View), mip slider, EV, compare (lossless source vs cooked, metric chip, Wipe / Side by side / Difference), pixel inspector and Info island; nearest, alpha mask, cube face and HDR EV are strip states. B: slicing (Rect, Grid, Auto) on a 16 px base grid with off-grid warnings, 9-slice guides, pivot picker and the Pack atlas dialog. C: adjust, an ordered processing stack, tiling preview with seam guides, channel pack to ORM, "Where edits live". D: paint with layers and channel targets, one view by default (2D, 3D or side by side, with tear-out) and the shared brush panel.

**Key calls** (*Claude's call*):

- One document per texture with four tool groups (View, Slice, Adjust, Paint).
- Compare defaults to source vs cooked, plus "Try format" (a throwaway cook, never written). The viewer forces mip 0 while open.
- Re-slicing defaults to Keep existing; slices have stable ids. Base grid 16 px so BC blocks never straddle slices.
- Processing is stored with the import settings and survives reimport. Baking writes a sibling file, never over the artist's source.
- Paint layers are their own source, flattened on cook; the imported image is the locked base layer.
- First open: material in 3D, texture in 2D, then the last layout per user.

**New parts.** Channel toggle set, compare wipe, pixel inspector readout, ordered step stack, channel pack row, 9-point pivot picker, "Where edits live" section, in-place toggle group.

## 9. Mesh and sculpt

**Accepted as a base 2026-12-03** (mesh-v2 A, A2, B, B2, C, D; B2 was taken 2026-12-03 in v1). **Purpose.** Check a mesh (LODs, materials, collision, UVs, cost), fix small things without a DCC round trip, block out levels and do light sculpting on rocks. Not a DCC replacement. Engine up axis is Y (`vec3_up { 0, 1, 0 }` in `src/Engine.Common/Math/Coordinates.hpp`).

**Screens.** A: viewer with outline island, view-mode dropdown, LOD split button, stats island, UV panel, material slots and the LOD table. Dimmed text on a selected row keeps its contrast. A2: sockets and collision, flat per mesh (static in mesh space, skeletal sockets with one parent bone). B: the editor with tool groups Select, Model, Create, UV and Collide, an extrude op island and a short history. B2: the decision on the first edit of an imported mesh. C: sculpt with the shared options strip, axis toggles that fill their track, mirrored ghost cursor, mask and Resolution. D: the **standard asset tile** and its hover card.

**Key calls.**

- **Decided** (2026-12-03): the asset tile is one standard component (interaction-v3 tile as the base; title plus subline and thumbnail size from mesh-v1; a border so bounds read; type icons per type; one status tag set shared with reimport-v2: copy, outdated, needs reimport, failed). The hover card shows identity, status, per-type summary and cost; the rest is drill-down.
- *Claude's call*: edits to an imported mesh go to an editable copy (default, with "swap users" in this scene), because topology edits cannot be replayed. No dyntopo: voxel remesh plus one-way subdivide. One tab with tool groups; Esc backs out one layer. Classic LODs stay beside micropoly as the fallback; a failed micropoly build says so. Micropoly rebuilds on save, never per op.

**New parts.** Standard asset tile and hover card, stats island, view-mode dropdown with overlay toggles, overlay legend chips, axis toggle group, option card, op island, LOD strip.

## 10. Viewport tools

**Accepted as a base 2026-12-03** (viewport-tools-v2 A to E, D2; the light icons were updated). **Purpose.** Place, align and inspect scene content and shape terrain in place, and set the viewport tool language the other tools reuse. Engine anchors: S44 (picking, gizmos as a render-graph overlay), S45 (transactions, drag coalescing), S27 and S28 (terrain tiles, brush op log per tile), S25 (foliage overrides).

**Screens.** A: translate with cone heads, plane squares and a view-plane centre ring, rotate and scale (the same stroke weight for all three), snap, ghost and readout. B: visualisers (sphere, rect-base cone, AABB, oriented box, 3D camera frustum) and spline direction (violet forward with chevrons, pink backward with an open circle). C: the viewport toolbar built from in-place toggle groups, kit segments and per-axis grid step. D: landscape brush in place. D2: the ordered edit-layer stack (child layers, Add or Replace height blend, weights normalised once at the end, eye and lock). E: the shared brush panel.

**Key calls** (*Claude's call*):

- Hover and active change colour only, never thickness. Translate arrows sit outside the rotate rings.
- Visualisers are neutral n10; collision d7, nav links d3; never frost. Rules are per viewport.
- Ctrl inverts and Shift smooths on every brush. Brush size is World on terrain and Screen on meshes.
- Snap values are always visible; parts behind geometry are dimmed and dashed.
- Edit layers decide where strokes live; surface layers decide what is painted. A stroke on a locked or hidden active layer is refused with the reason in the footer.
- Populate hands off to the placement tools (section 5), which reuse cursor and panel.

**New parts.** The viewport and brush kit (2.3), the edit-layer stack.

## 11. Ops: log, notifications, build

**Accepted as a base 2026-12-02** (ops-v4; the progress ring in B1 was the last piece). **Purpose.** All three report on background work. The log says what happened and where, notifications say that something finished or failed without interrupting, and the build tab turns the planned `heliogrim build` CLI (W53.3, W53.5) into a form, profiles and a live status view.

**Screens.** A: log tab with channel tree, session picker, level chips, token search (`level:warn+ cat:Render`), collapse duplicates, the new-rows pill and the details strip. A2: docked log panel. B: toast stack (info, warning, error, success, each in progress and done) and the history popup; progress is a 22 px ring, segmented for stepped jobs (a failed step reads as error) and smooth for timed jobs. C0 and C: build profiles and the form, with a confirm modal only when a decision is needed. C2: phase cards, Problems linked to assets and a result table. D: status footer states.

**Key calls** (*Claude's call*; the v3 severity icon was picked by Claude from two accepted options):

- Level chips are toggles; "minimum level" stays as the `level:warn+` token. Error rows get a faint red tint as well as icon and word.
- Channels are dotted names (`Render.Pipeline`). `Logger::log(level, msg)` has no channel today; this needs a logger change (section 15).
- Errors stay; info and success auto-dismiss after 6 s. Quiet mode = errors only. No toast when the source is visible.
- Cook continues past failed assets and lists all errors; the phase fails at its end.
- Enter on a log row opens the source: C++ in the IDE, `.asl` spans in the shader tab, assets in their editor.

**New parts.** The ops parts (2.4), the severity icon, the progress ring.

## 12. Profiler, capture, memory, GPU ISA

**Accepted as a base 2026-12-02** (profiler-capture-vcs-v2 A, A2, B1 to B3, C1 to C3); **2026-12-03** (gpu-isa-v2). **Purpose.** Find the cause of a slow frame fast, and inspect a render graph frame in the engine's own terms instead of API handles.

**Screens.** A: CPU profiler with a frame strip, a timeline of task-graph stages, workers and fibers (parked fibers hatched with the reason), counter tracks, a statistics table with Δ against a second capture; A2 adds a flame graph with search that dims instead of recolouring. B1 to B3: GPU capture with auto-capture (burst control, cooldown and per-session limits), a passes-and-draws tree by queue, the render graph frame as a gantt with barriers, async compute as ghosts, and tabbed inspector. C: memory in three tabs (CPU, GPU, pools) with a ceiling, allocators and streaming pools; CPU and GPU are never summed. GPU ISA (gpu-isa-v2): disassembly with static stats, instruction timing and wavefront occupancy behind a view-switch segment, op-class tint always on, a selection island for waves and blocks.

**Key calls.**

- **Decided** (Q04.1): the profiler reads the engine's own binary trace format plus a Perfetto converter; Tracy is reference only. Capture uses `VK_EXT_debug_utils` labels with the engine's stage names.
- **Decided** (2026-12-03): no external capture import (no `.rgp`); all ISA tooling is self-contained in the editor and engine from an in-engine trace. Other GPU vendors join at parity once the data is obtainable. No source-to-ISA mapping for now. The decoder itself is out of scope for this design run.
- *Claude's call*: live edge in ember; zone selection is a 2 px frost outline; lane colours d7, d3, d6 with solid, dotted and dashed outlines, d1 never in charts; counters are tracks on the same axis; `[` and `]` jump to the previous or next frame over budget.

**New parts.** Frame strip, trace track and counter track, lane legend, texture viewer toolbar, target picker, occupancy meter, heat gutter.

## 13. Version control

**Accepted as a base 2026-12-02** (profiler-capture-vcs-v2 D, E, E2, F); **2026-12-03** (vcs-scene-merge-v1 A to D). **Purpose.** Everyone saving assets into a shared repository: see status where assets are, lock binary assets before conflicts happen, and merge per property instead of per file.

**Screens.** D: status badges on hierarchy rows and tiles, a changelist panel, checks before commit and a footer branch state. E and E2: revision list, property diff, per-type diffs (texture visual diff, Text mode for the canonical form). F: one summary toast for a pull and a conflict modal for assets. Scene merge: A the merge document, B prefab instances (prefab change versus instance overrides), C conflicts, D the summary.

**Key calls.**

- **Decided** (2026-12-02/03): text assets get a structured 3-way merge; binary assets keep lock and shelve. A scene (its hierarchy) is saved as one file holding actors, components and instances as data; it is not one file per actor. Actors may also be prefab assets instanced into the scene with per-instance overrides. Scene diff and merge work on the whole hierarchy.
- *Claude's call*: the first edit of a binary asset takes the lock without a dialog; a failed lock makes the asset read-only with the reason. Named changelists for git too. The scene merge works by stable ids; overrides win with a Review note, orphaned overrides are kept and listed; unresolved conflicts preview as Mine with no preselection. Lock and commit are not undoable.

**New parts.** VCS badge, check list, diff table and its merge variant, image compare, scene merge document.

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

### 14.1 Licence and patent constraints

The owner asked (2026-12-04) that every adopted technology, format, SDK, model or data set is free to use and redistribute commercially. The web screens are not legal clearance. The central list is the [legal register](../plan/legal-register.md). Design consequences for the tools on this page:

- Facial and rig data use an own rig format with neutral names; no external format or brand names.
- Pose-space correctives use a plain RBF solver, with no automatic pose reduction.
- Skinning offers plain dual-quaternion skinning and a per-vertex linear / dual-quaternion blend, no scale-preserving variant.
- Facial retargeting is a per-control curve mapping with a least-squares fit, not a learned or semantic retarget.
- The eye meniscus is hand-authored, not procedural.
- Hub retargeting (rig family) stays pending a lawyer; the fallback is direct pair retargeting.
- The full-body IK solver is pending a lawyer: damped least squares is the default, FABRIK the alternative.
- XPBD is pending a lawyer (owner 2026-12-05); the W02.11 agent solver and S35 designs stay unchanged until the claims are read.
- Texture compression offers ASTC only through the unmodified astcenc encoder, otherwise BC7 only.
- No vendor product names in the UI or in asset names (the "IK rig" to "Chain rig" rename follows this).

## 15. Open for the owner

Only questions without a ruling are listed. A question is dropped once the owner ruled it or took the screen that settles it; the rulings sit in sections 3 to 13 as **Decided**. Details, recommendation and reason for each question are in the notes file named for it (paths below are in the engine checkout). Cross-tool questions are in `owner-decisions.md` in the same folder.

Folder: `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/`

Cross-tool (`owner-decisions.md`, items 1 to 6):

- Kit merge and class renames from section 2.6.
- Ember time marker once per view.
- Frost only for selection; d2 as a pin and category colour (also in graph-material.md).
- Key map resolutions from section 14.
- Tool groups instead of modes.
- One rule for where edits to imported assets live.

Animation, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/animation.md`:

- Deformation v1: paint home in the skeleton editor; auto-normalise while painting; correctives as their own asset; fixed stack before a deformer graph.
- Facial v1: clips store controls only; one hybrid rig with per-LOD lists; audio model only as an optional plugin; grips stored on the prop.
- 2D skeletal scope of Animator 2D.

PCG, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/pcg.md` (the four v4 questions wait for the in-editor build):

- Occluded bound edges; near fade in forests; auto top-down inset; overlap colours by role.

Mesh, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/mesh.md`:

- Flat sockets and collision; one tag on the tile; per-type colour table for the tile.

Viewport tools, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/viewport-tools.md`:

- Replace height blend; hidden layers on cook; spline direction colours.

Texture, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/texture.md`:

- Base grid size; Auto overlay colour; paint default view.

Audio, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/audio.md`:

- Container trigger model; spatializer on the emitter; snapshots as parameter layers; volume-driven reverb sends.

Version control, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/vcs-scene-merge.md`:

- Sibling order as a sort key; override against a changed asset value; orphaned overrides; "one record per file" meaning one asset.

Profiler and capture, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/profiler-capture-vcs.md`:

- Auto-capture defaults; async lanes drawn now; whether the in-editor capture view (screen B) stays in scope.

Graph and material, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/graph-material.md`:

- Selection-only "tidy" auto layout; d2 for handle pins.

Logic graphs, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/logic-graphs.md`:

- BT plus SM or one StateTree-like asset; Brain tick stage; debug history size; utility selector.

Particles, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/particles.md`:

- Read-only whole-emitter graph; budget source; cross-system events; CPU emitters.

Ops, `X:/Dev/C++/Heliogrim-CLion/.superpowers/brainstorm/editor-tools-2026-12-01/notes/ops.md`:

- Log channels in `Logger::log`; one log plus Problems per job; cook continues past failures; toast timings as settings.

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
