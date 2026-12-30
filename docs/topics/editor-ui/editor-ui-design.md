# Editor UI Screens (Design)

**Status**: design, screens accepted by the owner 2026-11-29 and 2026-11-30. Builder check done 2026-11-30; owner answers folded in. Follows the [editor UI exploration](editor-ui-exploration.md); identity and palette come from [Brand identity](../../guides/brand-identity.md); the widget runtime is [Reflow and uikit runtime](../vector-ui-uikit/uikit-design.md).

Markers: **Decided** = accepted or ruled by the owner. **Builder default (Claude's call, not objected)** = drawn or written in an accepted mockup as Claude's call; the owner accepted the mockup without objecting, but did not rule on the point itself. Keep it unless building shows a reason not to, and say so. **Claude's call** = set after the builder check and not yet ruled by the owner. **Builder's call** = left to the implementer. **Open** = not designed.

Mockups are self-contained HTML in the engine checkout (git-excluded, so copy before deleting the brainstorm folders). Open them in a browser; read the CSS for exact values. Only the final versions count; earlier versions in the same folders are the iteration trail.

| Screen | Accepted mockup |
|--------|-----------------|
| Import dialogs | [import-v4](../../assets/editor-ui/import-v4.html) |
| Properties panel | [properties-v3](../../assets/editor-ui/properties-v3.html) |
| Settings tab | [settings-v4](../../assets/editor-ui/settings-v4.html) |
| Search Anywhere | [search-anywhere-v4](../../assets/editor-ui/search-anywhere-v4.html) |
| Reimport on disk change | [reimport-v2](../../assets/editor-ui/reimport-v2.html) |

Mock content (asset names, option lists, numbers) is illustrative. Layout, states, behaviour and rules are the design.

## 1. Intent and why

The editor is the engine's test bench, and its UI is too expensive to build and too rough to use: hand-assembled C++ views, no reusable parts, no field states, no design guide ([exploration, current state](editor-ui-exploration.md)). The owner's pain list for the properties panel sums it up: no field structure, no colour difference, no caret or focus state, cramped sections, assets entered as UUID text or plain dropdowns.

This page fixes five screens the owner works with daily (import, properties, settings, search, reimport) and the shared component language they are built from. The shared parts are the larger deliverable: every later editor screen reuses them.

## 2. Goals

1. **Decided.** One component language across all screens: the same field, segment, checkbox, list row, button and popup everywhere (section 5).
2. **Decided.** Importing hundreds of files is fast: one shared form for files that yield one asset each, a queue with "Import all remaining" for container files.
3. **Decided.** Every value shows its state: idle, hover, focus, editing, mixed, changed from default, invalid, disabled.
4. **Decided.** Assets are picked visually (preview, name, subline), never as UUID text.
5. **Decided.** Editor and project settings live in one searchable place, and the user always sees which value is in effect.
6. **Decided.** One search (Ctrl K) finds assets, scenes, commands, settings, project code files and the session log, and stays usable at hundreds of hits.
7. **Decided.** Source changes on disk are noticed and handled without one popup per file.
8. **Decided.** No layout shifts: nothing changes size on hover, selection or focus.

## 3. Non-goals

**Decided: this page is UI and design only.** Out of scope, each handled as its own effort:

- Implementation, and how UI gets written (C++ builder, declarative files, in-editor authoring). Decided out of scope; a separate effort.
- All backend systems the screens show: the two-scope settings store, per-asset import settings, listing a container's parts, streamed external assets, the file watcher, and the code and log search sources.
- The editor shell (header, document tabs, docking, asset browser, tiles, context menus). Covered as preferences in the exploration; this page only uses them.
- Per-type import option lists. The mockup lists are layout stand-ins; the real lists come from what each importer supports.
- Micropoly build settings. Our own builder; the mockup fields are a stand-in with Unreal Nanite as reference only (**Decided**).
- Shadow settings other than directional cascaded (section 8.4).

**Dependencies** (*Claude's call*; prerequisites, not questions): the W43 shell (document tabs, router, authoring core), and a uikit that can draw background blur, overlays over a dimmed editor, and dim inline completion text inside a field.

## 4. Anti-goals

- Rows, tabs or buttons that grow, shrink or reflow on hover, selection or focus.
- Ember used for anything but brand, the one primary action per view, the active tab icon and play. Never selection.
- Status shown by colour alone. Every badge, notice and dot comes with a word, icon or tooltip.
- Popups per file or per event where one batched question will do.
- Segment groups with trailing empty space; checkboxes standing in for mutually exclusive options.
- A second action on a list row without a clear need (section 10.4).

## 5. Shared component language

### 5.1 Tokens

Palette from [Brand identity](../../guides/brand-identity.md); roles repeated here as the screens use them.

| Token | Values | Use in these screens |
|-------|--------|----------------------|
| n0 to n12 | `060607 0b0b0d 111113 151518 1b1b1f 232328 2e2e34 3d3d44 55555d 75757e 9a9aa2 c4c4ca ececee` | n0 to n1 window base and tab band, n2 field wells, n3 islands and modals, n4 popups and hover lift, n5 to n7 surfaces and borders, n8 decoration only, n9 to n10 secondary text, n11 to n12 text |
| ember 900 to 200 | `2a0e05 4d1907 7a2609 b5390d ff6a1f ff8a4a ffab7a ffd3b8` | primary button tint (500 fill and border, 300 text), active tab icon (400) |
| frost 900 to 200 | `06202f 0b3550 115079 1f7cb5 5cc8ff 86d7ff b3e7ff daf3ff` | focus ring (500), selected row (800 fill, 500 left bar), toggle on (700 fill), lamp and tick checkbox frost glyph (5.4), slider fill (700), links, variables and filter tokens (400 text), tick (200), changed dot (500) |
| semantic | success `3fbf7f`, warning `f2c94c`, danger `f0555a`, info `5cc8ff` | warning = override notices and yellow nav dot; danger = invalid fields, destructive buttons, risky rows |
| axes | X `f0564f`, Y `7cc24f`, Z `4a8ff0` | axis tabs on vector fields |

Naming note: the mockup CSS calls frost 700 `--frost8` and frost 800 `--frost9`. Use the brand scale names in code.

Typography: 13 px base, secondary 11.5 to 12 px, mono (`ui-monospace`, Consolas) for paths, setting keys and filter tokens. The font itself (IBM Plex Sans or Inter) is still open; the mockups fall back to Inter.

Geometry: fields and buttons 28 px high, radius 6; islands radius 10 with 1 px n5 border; modals radius 12, n3 with n6 border and a deep shadow over a dimmed editor (n0 at 62 %); popups n4 with n6 border, radius 8 to 10. Form rows stacked 4 px apart (**Decided**). Hover is a quiet background lift of about 120 ms ([exploration, feel](editor-ui-exploration.md)).

### 5.2 Field states

**Decided** (properties-v3, "Field states" strip), applies to every input:

| State | Look and behaviour |
|-------|--------------------|
| Idle | dark well (n2), n6 border, unit dim at the right |
| Hover | lift (n4 background, n7 border); scrub cursor on number fields |
| Focus, editing | frost 500 border plus a 3 px frost ring at 18 %, visible caret; focusing selects the whole value |
| Dragging (scrub) | shows the delta (`↔ +0.45`); Shift = fine, Ctrl = snap. *Builder default (Claude's call, not objected).* |
| Mixed (multi-select) | shows `mixed`; typing overwrites all selected |
| Changed from default | frost dot in the label; ↺ reset appears on row hover only, no extra column; one ↺ per packed row (a vector resets as a whole), per-component reset via context menu |
| Invalid | danger border and ring, message under the field ("must be ≥ 0 · last valid kept"); the last valid value stays in effect until fixed |
| Disabled, read-only | not-allowed cursor; tooltip says why |

### 5.3 Segments

**Decided.** Mutually exclusive options are segments, never checkboxes. A segment group fills the full width of its control column: items share the width equally, no trailing space, no wrapping (labels stay on one line, e.g. the gloss segment). Track n2 with n6 border, radius 7, 2 px padding and gap; the active item n6 with a 1 px n7 ring and n12 text.

### 5.4 Checkbox and toggle

**Decided** (2026-12-01, supersedes the earlier frost-fill checkbox). Two styles by use case, both 14 px, radius 4, off = n2 fill, n7 border, hover border n9, focus ring frost 1.5 px offset 2, disabled 40 % opacity.
- Lamp (default: forms, settings, dialogs, property rows, toolbars): on = n2 fill, frost 600 border, an 8 px radius 2 frost block lit inside; on hover the border goes frost.
- Tick (selectable rows: lists, tables, trees, menus, multi-select lists such as the import file list, reimport rows and changelists): on = n6 fill, n8 border, frost tick (10 px stroked SVG); on hover the fill goes n7.
- Why: selected rows are frost, and a lit lamp would merge with the selection fill; the grey box keeps the checkbox readable there.
- Mixed is the same thin frost line (10 px, rounded) in both styles, inside each style's box.
- Mockup: [checkbox-v2](../../assets/editor-ui/checkbox-v2.html). Older mockups still show the previous checkbox until they are revised.

Toggles: off n6 track, on frost 700 track with frost 500 knob.

### 5.5 Lists and highlighting

**Decided: fixed-size rows are the default for all lists.** A row keeps its height and layout on hover, keyboard highlight and selection; only colours change. Highlight and selection = frost 800 fill with a 2 px frost 500 bar on the left (inset, so nothing moves). Extra details (key hints, actions) never appear by expanding a row.

Row heights in the mockups: context menu 26 px, settings nav 28 px (sub-pages 26 px), autocomplete 24 to 26 px, search result row 48 px (40 px preview), folded child row 32 px (28 px preview). Exact values are the builder's call as long as each list's rows are uniform.

Text matches are highlighted `<mark>`-style: frost 500 at 22 % behind the matched characters plus a 1 px ring of the same tint, text n12. Used in properties search, settings search and Search Anywhere.

### 5.6 Buttons, notices, chips

- **Primary button** (**Decided**): ember tint, not full ember: ember 500 at 13 % fill, at 45 % border, ember 300 (`#ffab7a`) text. One per view.
- Secondary: n5 fill, n6 border, n11 text. Destructive: danger at 8 % fill, at 35 % border, light red text.
- Notices inside a row: warning (yellow at 9 % fill, 28 % border, light yellow text) for overrides; neutral grey (n4 fill, n6 border) for "No effect". A link at the right jumps to the related setting.
- Chips: small rounded labels in n5 or n6; filter tokens in mono with frost 400 text.

### 5.7 Path field

**Decided** (settings-v4, "Path field states"):

- Folder or file icon by expected kind (folder, file type, executable); mono text; parent segments dim (n9), last segment bright (n12).
- Variables (`%LOCALAPPDATA%`) in frost 400 text, **no background**; hover shows what they resolve to. Variables stay as typed.
- Exists check (✓) at the right; Show in Explorer; Browse… (the dialog filters to the expected kind).
- Long paths truncate at the front so the leaf stays visible; full path in the tooltip.
- Missing drive or folder: danger state, "not found", a Create button; the last valid path stays in use.
- Project settings store project-relative paths (`Project/Content/Maps`); picking an absolute path inside the project converts it.
- Autocompletion while typing: the rest of the best folder name shows dim inline, Tab accepts; a dropdown lists matching siblings with a size or age hint; `\` steps into the folder and lists its children; only folders or files of the expected type are offered.

### 5.8 Token autocompletion

**Decided** (search-anywhere-v4 C): after a filter key (`t:` `in:` `tag:` `is:` `used:`) the rest of the best value shows dim inline; Tab turns it into a token chip, so `t:Ma⇥ in:Fo⇥` gives two chips. The dropdown is at least 240 px wide, grows with content to at most 320 px, and ellipsizes beyond. Each suggestion shows how many hits it would leave; aliases say so (`Map · alias of Scene`). A plain word never triggers it; a key followed by `:` does. The footer hint stays on one line. Backspace on an empty query removes the last token (*builder default, Claude's call, not objected*).

## 6. Interaction behaviour

Expected behaviour, written so it can be checked by hand or by a UI test. The owner asked for it after the builder check (2026-11-30). Points marked **Decided** come from rulings or accepted mockups. Everything else in this section is *Claude's call*, worked out from the accepted screens. The owner has not ruled on it yet; flag any point that does not hold up in building.

### 6.1 Rules for every component

- Hover changes colour only (about 120 ms lift) and never moves or resizes anything (**Decided**).
- Keyboard focus is always visible: a frost ring on fields, buttons and segments, and the frost highlight on list rows.
- Tab and Shift Tab follow reading order: top to bottom, then left to right; inside a vector row X, Y, Z. Collapsed sections, hidden rows and disabled fields are skipped. Read-only fields can take focus, so their text can be copied.
- Esc acts on the innermost layer only. One press undoes or closes one thing (section 6.3).
- A value is committed by Enter, by Tab, or by focus leaving the field. Typing alone never applies a value. Sliders, scrubbing and the color picker apply live as a preview and commit on release or close.
- A typed value is validated when it is committed, not on every key press. An invalid commit shows the invalid state and its message. The last valid value stays in effect (**Decided**), and the typed text stays in the field until it is fixed or Esc reverts it.

### 6.2 Per component

| Component | Mouse | Keyboard | Commit |
|-----------|-------|----------|--------|
| Text field | Click focuses and selects the whole value (**Decided**); a second click places the caret; double-click selects a word | Enter commits and selects the whole value again; Esc reverts to the value from before editing, and a second Esc leaves the field | Enter, Tab, focus loss |
| Number field | Dragging sideways scrubs and shows the delta. Shift = fine, Ctrl = snap. A click without a drag enters editing | Up and Down step by one unit, Shift steps fine; otherwise like a text field. Esc during a scrub returns to the start value | Scrub: live, committed on release. Typed: like a text field |
| Segment | Click selects | One Tab stop for the whole group; Left and Right move the selection | Immediately |
| Checkbox, toggle | Click on the box or its label | Space | Immediately |
| Dropdown (unit, format) | Click opens; click on an item picks it; a click outside closes without a change | Enter, Space or Alt Down opens; Up and Down move; typing jumps to the first match; Enter picks; Esc closes without a change | On pick |
| Slider, dual range | Click on the track jumps there; drag the handle | Each handle is one Tab stop. Arrows step, Shift = fine, Page Up and Page Down = coarse, Home and End = min and max | Live, committed on release |
| Asset slot | Click or Browse opens the picker; Open or double-click opens the asset in its editor; dropping an asset of the right type assigns it; a wrong type shows the not-allowed cursor and no drop highlight | Enter opens the picker; Delete clears the slot when the property allows none | On assign |
| Asset picker | Click on a row assigns; greyed (wrong-type) rows do nothing and their tooltip says why | The query has focus. Up and Down move and skip greyed rows; Enter assigns; holding Alt previews the asset in the scene (**Decided**); Esc closes without a change | On assign |
| Color picker | Edits preview live on the object; the eyedropper picks from the screen | Enter commits and closes; Esc reverts to the color from before opening. In eyedropper mode, Esc leaves only the eyedropper | On close |
| Path field | Browse opens the system dialog; Create makes the missing folder, then the check turns ✓ | Tab accepts the dim completion; without one, Tab moves focus. `\` descends; Up and Down pick a sibling; Enter commits | Enter, Tab, focus loss. The exists check runs on commit; a missing path is stored, and the last valid one stays in use (**Decided**) |
| List | Click selects. Ctrl click toggles and Shift click selects a range, where the list allows multi-select. Double-click = Enter. Right-click selects the row unless it is already selected, then opens the context menu | Up and Down, Page Up and Page Down, Home and End move. Enter runs the one action (**Decided**); Right and Left unfold and fold | Not applicable |
| Section header | Click toggles | Enter or Space toggles | Not applicable; the open or closed state is remembered per panel and object type |
| Context menu | Opens at the pointer | Up and Down, Enter, Esc | Runs the item and closes |
| Modal dialog | Search Anywhere closes on a click outside. Import and reimport dialogs ignore clicks outside, so work is never lost by a stray click | Initial focus goes to the query field (Search Anywhere) or the primary button (consent modal). Enter in a form field commits that field only; Ctrl Enter runs the primary action. Esc = Cancel or Not now | Not applicable |

### 6.3 Combinations

1. **Field inside a list row.** Clicking the field selects the row and focuses the field; both show, and the row height does not change. Keys go to the field, so Up and Down step a number instead of moving the list. Enter commits the field and does not run the row's action. Esc leaves the field and gives focus back to the row; after that, Up and Down move the list again.
2. **Popup over popup.** An autocomplete over the asset picker's query or over a modal's field sits on top. While it is open it owns Up, Down, Tab and Enter: Enter picks the suggestion and does not assign or open a hit. Only one popup is open per layer; opening a sibling popup closes the first.
3. **Esc order.** Innermost first, one layer per press: autocomplete dropdown and inline completion, then the edit inside a field (revert), then the popup (picker, dropdown, color picker), then the modal. Esc never skips a layer.
4. **Focus return.** When a popup or modal closes, focus goes back to the element that opened it: the slot after an assign, the field after its dropdown, the previously focused element after Search Anywhere. If that element is gone, focus goes to its nearest container (list, section, panel).
5. **Modal over a document tab.** Focus is trapped: Tab cycles inside the modal. The editor behind is dimmed (n0 at 62 %), blurred and takes no input, while the viewport keeps rendering and toasts still show above the dim. Editor shortcuts are off while a modal is open. Ctrl K is ignored while a blocking modal (import, reimport) is open. Inside Search Anywhere, Ctrl K selects the query text. Search Anywhere never stacks on another modal.
6. **Search field with a filtered list.** Typing stays in the field. Up and Down, Page Up and Page Down move the list highlight; Home and End stay with the text caret. Results update on every key press. The highlight stays on the same item while that item is still in the results; otherwise it goes to the first row. Hovering lifts rows but does not move the keyboard highlight.
7. **Tokens, autocompletion, Backspace.** When a completion shows, Tab turns it into a chip; Enter with the dropdown open picks the suggestion. Backspace in an empty query removes the last chip (*builder default*, section 5.8). Clicking a chip's × removes that chip. The results update as soon as a chip is added or removed.
8. **Selection, keyboard focus and hover at once.** Fill colour goes by priority: selected (frost 800 fill and 2 px frost 500 bar) wins over hover (lift), and hover wins over plain. In lists with a single highlight (search, menus, autocomplete), the highlight is the selection. In multi-select lists, the keyboard cursor is a separate 1 px frost 500 inset outline, so it reads on selected and unselected rows alike. None of these states changes the row size (**Decided**).
9. **Multi-select editing and undo.** A committed value on a `mixed` field sets every selected object to that value as one undo step; undo restores each object's own previous value, so the field shows `mixed` again. Scrubbing a `mixed` number adds the same delta to each object and keeps their differences. ↺ on a mixed row resets all of them as one step.
10. **Segment with dependent rows** (shadow method). Switching the method swaps the dependent rows in place, inside their own section. Content above does not move, and the segment stays where it is on screen, because the scroll position is anchored to it. Values of the hidden rows are kept, so switching back restores them. Focus stays on the segment.
11. **Live override notice.** When the editor value or the project value changes, the effective value, the notice under the row ("Lowers…", "No effect…" or none), the yellow nav dot and the status-footer chip update at once. The project value counts unsaved edits made in this session. A slider updates its notice during the drag. A notice appearing or going away moves the rows below it; this is a content change, not a hover change, so the no-shift rule does not apply.

### 6.4 Undo

*Claude's call*:

- One undo step per scrub gesture, per multi-object edit and per reset.
- Ctrl Z while editing inside a field first undoes the typing in that field; outside a field it undoes the last committed step.
- Editor settings are not undoable, because they apply and save immediately; each one can be reset with ↺.
- Project setting edits go through undo until they are saved with Ctrl S.

## 7. Import dialogs

Mockup: import-v4 (A group form, B container queue, C OBJ manual axis, D naming rules).

### 7.1 Which dialog

**Decided.** Files that yield exactly one asset (textures, sounds) join one group dialog with a shared form. Files that yield several assets (FBX, glTF and other containers) go to a per-file dialog queue. Import settings are stored with each asset for reimport. The asset browser shows each asset as soon as it exists.

*Claude's call*: an import form shows only options the importer supports; its field list is data-driven per importer, so the forms in the mockups are examples of the layout, not fixed field sets.

### 7.2 Group form (A)

- Header: "Import textures · 40 files · into" plus a target folder picker.
- Left: file list with a filter box and chips with counts (All, Color, Normal, ORM, Check); chips select a group. Ctrl/Shift multi-select. Files grouped under "Detected by name" by name stem, unmatched files last. Each row shows a usage badge (COLOR, NORMAL, USAGE?, NPOT).
- Right: "Editing 13 files · changes apply to the selection only". Fields with one value across the selection show it; differing fields show `mixed`; picking a value overwrites all selected.
- Sections: Kind (Single 2D, Array, Volume 3D, Cube); Usage as chips in groups Surface / Metal-Rough / Spec-Gloss / Shading / Other, with suffix text **not** on the chips but in their tooltip (**Decided**); "Gloss input → Roughness: Keep gloss | invert" for Metal/Rough materials; Size and mips (source extent, max extent, mip chain Full / Limit / None, mip filter); Encoding (color space, format, normal convention OpenGL +Y / DirectX −Y).
- Storage default is lossless (2026-12-07); the mock values (BC5, Kaiser, "Result BC5") are placeholders pending research.
- A preview card of the last clicked row: source, result, size on disk, asset name (from the project naming rule, editable per file).
- Footer: "38 ready · 2 need a look", Cancel, "Import all 40", and the primary "Import 13 selected" (**Decided**: primary = "Import N selected" next to "Import all N").
- *Builder default (Claude's call, not objected)*: grouping by name stem; the status dot means ready or needs a look (unclear usage, non-power-of-two extent); the primary imports the selection and leaves the rest in the dialog; "Import all" takes flagged files with their guessed values.

### 7.3 Container queue (B)

- Header: file name, exporter (from the file), target folder, "File 3 of 100 · 2 imported".
- Left: tree "Found in file · pick what to import": meshes, skeleton, animations, materials, embedded textures; cameras and lights ignored. Each item has a checkbox and, at the right, the asset type it becomes. Summary "Creates 13 assets · reuses M_Steel".
- Right: orientation and scale (detected from the header: up axis file → engine with Convert / Keep, unit scale, pivot), parts (one asset / one per mesh / by hierarchy), processing (triangulate, normals, tangents MikkTSpace or from file, bake node transform), micropoly stand-in with an estimate, and info notes (skinned mesh: no geometry LODs, morph targets fall back).
- Footer: Cancel queue, Skip file, "Import all remaining · 98" (uses defaults), primary "Import, next file".
- **Decided** (2026-12-07): the first disk-change reimport shows the auto-reimport confirmation with "Don't show again"; suppression applies only to complete changes (every part maps to a known asset, nothing added, removed, renamed or refactored); otherwise the dialog shows again. Manual reimport and settings change via the context menu are always available.
- *Builder default (Claude's call, not objected)*: click the type column to change what an item becomes (mesh to collision); an existing project material is reused by default; "Import all remaining" sends files it cannot settle to a review list at the end; collision and LOD parts match by name (`UCX_`, `_LOD1`) and fold into their mesh instead of becoming assets.

### 7.4 Formats without metadata (C)

**Decided.** When a format carries no axis or unit (OBJ), the section turns manual: source up axis and source unit as segments (custom unit with a factor), and "Remember for: This folder | All OBJ | Only this file", so a pack of 100 OBJs asks once. *Builder default (Claude's call, not objected)*: a size check showing the bounds next to a 1.8 m person silhouette.

### 7.5 Naming rules (D)

**Decided.** A rule table: suffixes, usage, material model, color space, row menu. Material model = Metal / Rough, Spec / Gloss or Detect per set; a rule tagged with one model only fires for that model, which keeps short suffixes unambiguous. Rules are checked in order, first match wins; case-insensitive; separators `_ - .` and space. "+ Add rule", "Test a file name…", Reset to defaults, Save. Rules apply to new imports only; existing assets keep their stored usage.

**Decided: naming rules are project settings** (shared by the team; conventions differ between projects). The editor's Import page links to them. The mockup heading "Editor settings → Import → Naming" is superseded.

Owner's suffix set: AO, albedo/diffuse, bump, cavity, normal, opacity, roughness, alpha/translucency, specular, arm, gloss, metalness (the mockup table lists the spellings).

*Builder default (Claude's call, not objected)*: a set with `_spec` + `_gloss` is detected as Spec / Gloss, and with a Metal / Rough target the importer offers to invert gloss into roughness; specular defaults to sRGB (check against our shading model).

### 7.6 Import settings from the tile

**Decided.** The asset tile context menu has "Import settings…". See section 11.4.

## 8. Properties panel

Mockup: properties-v3 (an actor with asset and color pickers open, a light, the field-state strip). Everything in this section is **Decided** unless marked.

### 8.1 Header and components

- Header: object name and type; a lock button pins the panel to its selection, shown as a lock bar ("Locked to Knight_01 · selection in the scene no longer changes this panel"); an IDE button jumps to code.
- Component chips in one row; the rest folds into "+N", which opens a searchable component tree nested by attachment; "+ Add".
- Search box filters by property names **and** values, highlights hits (section 5.5) and shows hit counts per section.

### 8.2 Sections and rows

- Section headers lift on hover (background, brighter chevron and label). *Builder default (Claude's call, not objected)*: 12 px below each section and a hairline between sections.
- Advanced properties fold into "▸ Advanced · N more" with a hint of what is inside.
- Vector rows: axis tabs with a light letter on a tinted axis color (X red, Y green, Z blue at about 18 %). *Builder default*: a link toggle for proportional scale.
- Code link as a field: `KnightController.cpp : 42` (spaces around the colon), opens the IDE.

### 8.3 Value editors

- **Asset slots** use the tile anatomy: preview with type badge bottom-left, name, subline (type, key facts, folder or parent), browse and open buttons. Material slots list index and slot name; drop an asset onto a slot.
- **Asset picker** popup: query with type token (`steel t:Material`), tabs Matches / Recent / Used in scene / Favourites, best match first, wrong-type assets greyed under "Wrong type for this slot", key hints (↑↓ move, Enter assign, Alt preview in scene).
- **Mutually exclusive options** as full-width segments (Shadows Off / Static / Dynamic).
- **Color picker**: Temperature / RGB / HSV tabs, Kelvin bar with named stops (candle, day, sky), hex field, recents, eyedropper. The row shows Kelvin and hex.
- **Intensity with unit dropdown**: lux, lumen, candela. *Builder default*: lux for directional lights, lumen or candela for point and spot. **Decided** (2026-12-28): number and unit share one frame with a thin line between them, and the focus ring goes around the whole field. The mockup still shows two boxes.
- **Direction helper**: a globe with azimuth and elevation fields.
- **Sliders and dual-range sliders** (Distance 0.1 to 320 m).
- **Cascade split**: a bar of cascade ends on the distance axis with draggable borders, plus a linear-to-log slider.

### 8.4 Shadows

**Decided.** Method (Cascaded / Virtual VSM) comes first; the rows below depend on it. Cascade rows show only for Cascaded. VSM and the spot, point and area light shadow sets differ and are **not designed** (section 13).

## 9. Settings tab

Mockup: settings-v4 (A Editor › Performance, B search "cache", path field states). Everything **Decided** unless marked.

### 9.1 Shell

- Settings open as a document tab. The tab strip uses the interaction-v3 pills in a darker n0 band with a 1 px n5 border, 4 px below the header; the active tab's icon is ember. The dirty dot and the close button share one fixed slot, so hovering never changes the tab width.
- One navigation for both scopes: **EDITOR** "this machine · you" and **PROJECT** "<project name>", each header on one line, store path in the tooltip and on the page header (`%APPDATA%\Heliogrim\editor.toml`).
- Nav rows are a grid chevron | icon | label | marker. Sub-pages sit under their parent with a guide line. Rows can carry a summary (`14.6 GB`, `12` plugins).
- Nav markers: yellow dot = this page overrides a project value; frost dot = unsaved project changes.
- Page: breadcrumb, title with scope chip and store path, a short description, collapsible sections with setting counts, rows with label and help left, control right (340 px column).

### 9.2 Override rules

Each setting has one rule:

| Rule | Behaviour |
|------|-----------|
| Editor can only lower | effective value = min(editor, project). Lowering shows a yellow notice "Lowers the project's 4 GiB on this machine…" with a link to the project setting. A higher editor value shows a grey "No effect: the project caps at 4K…" notice |
| Editor replaces | the editor value wins; the row carries an "editor replaces" chip |
| Project-only | appears only under Project |
| Editor-only | appears only under Editor |

On the project side a lowered setting shows "This machine uses 2 GiB", and the status footer shows a chip "1 project setting lowered locally".

*Builder default (Claude's call, not objected)*: only the unusual rule (editor replaces) gets a chip; lowering-only rows show their rule through the notice; a slider shows the project value as a yellow tick; the setting key (`editor.streaming.poolSize`) shows on row hover.

### 9.3 Saving

Editor settings apply and save immediately. Project settings mark the tab dirty and save with Ctrl S (the project file belongs in source control).

### 9.4 Action rows

Rows can be actions: icon, label, help, meta (size, entry count, last cleared) and a button. A clear that forces a rebuild (shader cache, thumbnails) asks for confirmation; a trim that only removes unused entries runs without asking. *Builder default*: the confirmation says what it costs ("next open recompiles ~3 400 pipelines").

### 9.5 Search

Searches both scopes by label, category and current value. The nav filters to categories with hits, with counts; categories without a hit hide. Results replace the page as one flat list grouped by scope › category › sub-page, with `<mark>` highlights; actions are results too. *Builder default (Claude's call, not objected)*: Esc clears; clicking a group heading opens that page with the row flashed; Search Anywhere shows the same rows and opens this tab on pick.

## 10. Search Anywhere

Mockup: search-anywhere-v4 (A "grass" list, B grid, C token autocompletion, filter syntax table).

### 10.1 Purpose

**Decided.** Ctrl K in the header. Mostly jumping to assets and scenes in asset-heavy projects; commands second (they run on pick). Also settings, code and logs. **Decided**: Code = the project's code file names only; Logs = the current session's log only. Symbols and engine source come later. Hundreds of hits for "grass" or "tree" must stay manageable.

### 10.2 Layout

**Decided.**

- A 720 px modal over the dimmed (and blurred) editor. **No side pane, no quick look** (quick look DROPPED).
- Query field with tokens, hit and row counts (`312 hits · 41 rows`), list/grid toggle.
- Scope chips with counts: All, Scenes, Assets, Commands, Settings, Code, Logs; Tab moves to the next scope.
- "Recent and used here" first, capped at 3 rows plus "Show N more".
- Folding: a material folds its textures ("▸ 6 textures"), meshes fold variants ("+3 variants"); → unfolds.
- Each row: preview with type badge, name with highlight, subline type · folder · meta (used count, opened when, LODs); favourites ★.
- Commands show their shortcut.
- Footer: key hints and filter hints on one line.

### 10.3 Filter syntax

**Decided**, same as the asset browser, combinable:

| Syntax | Meaning |
|--------|---------|
| `t:Material` | type; several `t:` mean any of |
| `in:Foliage` | folder and everything below; completes from the asset tree |
| `used:here`, `used:none` | used in the open scene; unused anywhere |
| `tag:wind`, `is:fav`, `is:changed` | tag, favourite, unsaved or changed since last commit |
| `>` `@` `#` | leading character jumps to commands, settings, code (same as the chips) |
| `-dry`, `"grass dry"` | exclude a word; exact phrase; otherwise words match in any order, fuzzy |

Autocompletion per section 5.8.

### 10.4 One-action rule

**Decided.** Rows never change size on hover or selection (section 5.5). Enter is the one action: open the hit, or focus its document tab when it is already open; a command runs and the modal closes. A second action is added only when a real need shows up, with one explicit key; anything beyond that goes into a context menu.

### 10.5 Grid view

*Builder default (Claude's call, not objected)*: Ctrl G toggles a grid grouped by folder with counts, so "where it should be" shows at a glance; arrow keys move, Space shows variants; the view is remembered per scope; dragging a tile into the viewport places it and closes the modal.

## 11. Reimport on disk change

Mockup: reimport-v2 (A modal, B setting, C tile menu, badges). Part C's form is a placeholder; the real form is import-v4 A.

### 11.1 Consent modal (A)

**Decided.** For the automated case: the editor watches the source files of imported assets. Changes collected while the editor is in the background are asked about once, in one batched modal, when the editor regains focus.

- Title "5 source files changed on disk", a line on what happens ("Assets keep their import settings; the asset browser updates as each one finishes"), Select all.
- One row per asset with checkbox (section 5.4), preview, name, folder · source file · what changed, and a status chip:
  - *same content*: reimports in place once confirmed ("Don't show again" applies to complete changes only);
  - *parts changed · opens import*: a container with parts added or missing goes through its per-file import dialog;
  - *edits would be lost* (red): an asset with unsaved edits in an open tab starts unchecked.
- Footer: "Don't show again" (complete changes only), Not now, primary "Reimport N".
- Progress in a toast ("Reimporting 3 of 4…", what waits for a dialog); the asset browser refreshes per asset.
- "Not now" leaves the assets marked in the asset browser until reimported or dismissed.

### 11.2 Setting (B)

**Decided.** Editor › Assets & import › "When source files change on disk": Ask | Reimport | Mark outdated (full-width segment). "Don't show again" sets it to Reimport for complete changes only (every part maps to a known asset, nothing added, removed, renamed or refactored); other changes show the dialog again. "Mark outdated" only badges the tile and never imports on its own. Assets with unsaved edits and containers with added, removed or refactored parts always ask; that cannot be turned off.

### 11.3 Badge: outdated

**Decided** (owner rule; revised 2026-12-06): every import stores our own processed copy in the asset package ([import pipeline design](../dcc-plugins-vcs/import-pipeline-design.md#17-owner-calls), call 2), so a changed source never breaks an asset. One badge covers it:

| Badge | When | Meaning |
|-------|------|---------|
| `outdated` | the asset's source file changed on disk | keeps working with the old content and settings; reimport brings the newer source in |

There is no hard "needs reimport" state: assets that stream from an external file are not supported (owner, 2026-12-06: the existing assets are closed source with no users, so they get no compatibility path).

### 11.4 "Import settings…" from the tile (C)

**Decided.** The tile context menu has "Import settings…", which opens the group import form (section 7.2) filled with the asset's stored values and its source path (with "changed on disk" when it did). Changing values and confirming reimports from the source.

*Builder default (Claude's call, not objected)*: values changed from the schema defaults get the frost dot (no project-defaults store yet; project defaults are future work); "Apply and reimport" is the only primary action; for a container asset it opens that file's page of the per-file queue instead; the menu order and shortcuts drawn (Open Enter, Rename F2, Duplicate Ctrl D, Reimport Ctrl R, Import settings…, Show source in Explorer, Add to favourites, Copy path Ctrl Shift C, Delete Del in red).

## 12. Left to the builder

- Exact sizes and spacing not stated above, as long as list rows are uniform per list and nothing shifts on hover or selection.
- Animation curves and durations beyond the 120 ms hover lift.
- Search Anywhere ranking beyond: recent / used here / favourites first, then by scope.
- Whether to keep each *builder default* above; drop one only with a stated reason.

## 13. Open, not designed

- **Shadow sets** for Virtual (VSM) directional shadows and for spot, point and area lights. Only cascaded directional is drawn.
- **Per-type import options** (textures, meshes, sounds, animation, landscape). The mockup lists are stand-ins; options from other engines are unverified, landscape import is unresearched.
- **Micropoly build settings**, pending our own builder.
- **Curves** as a property editor (on the owner's pain list, not drawn).
- **Units** beyond light intensity (lux, lumen, candela).
- **Settings page contents** other than Performance › Rendering & streaming and the Storage & caches actions.
- **Review list** at the end of a container queue ("Import all remaining" leftovers) and **dismissing** an `outdated` badge: named, not drawn.
- Editor font and icon set ([exploration](editor-ui-exploration.md)).
