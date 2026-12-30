# Editor Components

**Status**: implemented. Fields, buttons, dialogs, toasts and the dock are in use in the editor. Checkbox, toggle, segment, tooltip, the bindable choice inputs, the dropdown, the unit field and the code link exist and have tests, but only the debug gallery uses them. Tear-out into a second window is switched off in the running editor. The [form controls](#form-controls) (read-only state, `FieldRow`, bindable choice inputs, dropdown, unit field, code link, keyboard use of menus) and the menu icons and headings are on `master`.
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26; checked by reading the code, nothing was built or run. Snippets are copied from the tests, the gallery and editor code named with each one. The form control parts were first checked by reading commit `9524cd568`, before the merge. After the merge, these were checked again at [`704f0b051`](https://github.com/Heliogrim/Heliogrim-Engine/tree/704f0b05119b77da20265b096639b701d49ea966) (`master`, 2026-12-30): that the types and tests exist, silent `SegmentGroup::select`, mixed and blank `Toggle`, keyboard use of menus and `InputSelect`, menu icons and headings, the unit field width, and who uses the new parts. The rest of the page was not checked again. The vector input, form rows with several inputs, sections, listed and conditional rows, the scroll distance, the button press rule and the tab header sizes were added on 2026-12-30 from branch `feat/property-sections` at `92f69e11c`, which is not pushed yet, so they have no links. Their recipes were not compiled.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Reflow` (`InputBase`, `TextEditModel`, `UiQueue`), `Engine.Reflow.Uikit` (`Molecule/Input`, `Atom/Label`, `Exp`, `Organism/{Dialog,Dock,Notification,Tooltip}`), `Editor.UI.Theme` (tokens and theme), `Editor.UI.View` (`Shell/`), `Editor.UI.Panel` (`Kit/`, the gallery).
**Related**: [Uikit](index.md) (the runtime below: layout, routing, focus, style cascade; read its Concepts first), [shell model](../../topics/vector-ui-uikit/uikit-design.md#shell-model-w435-2026-11-24) (the target), [uikit work](../../topics/vector-ui-uikit/work.md) (W43.8, W43.10, W43.13, W43.15), [editor UI](../../topics/editor-ui/index.md) (the look).

## Overview

These are the ready-made parts of an editor screen: form fields, buttons and small controls, dialogs, toasts, and the dock that holds the panels. All of them take colours and sizes from the theme through component keys, so a panel sets structure and text, not colours.

In a debug build, View > Panels > Kit gallery shows the primitives and fields in their states ([`KitGalleryPanel.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Panel/Kit/KitGalleryPanel.cpp)). It is also the best place to copy from.

| You need | Use | Not for |
|---|---|---|
| A number or a line of text | `makeInputFloat`, `makeInputIntegral`, `makeInputText` | Multi-line text: there is no text area |
| An action | `makeKitButton` | |
| On or off | `makeCheckbox`, `makeToggle` | Values a `DataWatcher` must poll: they hold no data attribute |
| One of a few options | `makeSegmentGroup` | Long lists: `InputSelect` in `Editor.UI` |
| A labelled form line | `makeFieldRow` | |
| Two or three numbers as one value | `makeInputVec` | Four components |
| A foldable block of a form | `makeSection`, `makeAdvancedFold` | |
| Rows that depend on a value or a list | `makeShow`, `makeForEach` | |
| A bound on or off, or a bound choice | `makeInputCheckbox`, `makeInputSwitch`, `makeInputSegment` | |
| One of a short list | `makeInputDropdown` | Long lists: the list does not scroll yet |
| A number with a unit to pick | `makeUnitField` | |
| A source file and line | `makeCodeLink` | Opening the IDE: the caller does that |
| A question that must be answered | `showDialog` | Results and errors: post a notice |
| A result or background news | `NotificationCenter::post` | |

## Quick start

A labelled number field with a default, and a listener. From the `SetUp` of [`Engine.Reflow.Test/FieldLabel.cpp#L37`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/FieldLabel.cpp#L37), without the lines that set test sizes:

```cpp
host = make_sptr<uikit::VerticalLayout>();
input = uikit::makeInputFloat();
input->setDefaultValue(SomeVal<f64>(1.));
input->setValue(1.);
label = uikit::makeFieldLabel("Label", input, host);

host->addChild(label);
host->addChild(input);

::hg::discard = input->onInputChange([this](ref<const InputChangeEvent> event_) {
	phases.push_back(event_.phase);
	values.push_back(input->value());
	return EventResponse::eConsumed;
});
```

The sizes and colours come from the nearest `ThemeProvider` or the window. The editor sets its theme once on the main window ([`EditorInit.cpp#L85`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Init/EditorInit.cpp#L85)):

```cpp
window_->setProviderThemes({ getEditorTheming().getBaseTheme().value() });
```

Without a theme the components have no size of their own and draw with default styles.

## Concepts

### Fields

`InputText`, `InputFloat` and `InputIntegral` are the editable fields. They derive from `InputBase` and share these rules:

- **Commit**: Enter or losing focus commits typed text. A commit sends one `InputChangeEvent`. Enter then selects the whole value.
- **Cancel**: Escape on an edited field restores the last value. Escape on an unchanged field leaves the field and focuses the dialog or panel around it, so a second Escape can close the dialog.
- **Validation**: text is checked while it is typed. Text that is not a number, does not fit the precision or lies outside `limits` sets the `eInvalid` state. A commit of such text sends nothing and keeps the last valid value; the text stays so the user can fix it. For `InputText`, `limits` is the length in code points: the maximum stops typing, the minimum rejects the commit.
- **`setValue` is silent**: only user edits and `reset()` send an event.
- **Editing keys**: arrows, Ctrl+arrow by word, Home, End, Backspace, Delete, Ctrl+A, C, X, V, Z, Y and Ctrl+Shift+Z. Undo is per field and holds 64 steps. IME composition is supported.
- **Number text**: a typed or pasted `,` becomes `.`; an empty field commits 0.

Number fields also step and scrub:

| Gesture | Change | With Shift | With Ctrl |
|---|---|---|---|
| Up, Down | One `step` | A tenth of a step (`InputIntegral`: always 1) | Ten steps; wins over Shift |
| Sideways drag, from 3 px | A tenth of a step per pixel | A hundredth of a step per pixel | Rounds to ten steps, the same distance as Ctrl+arrow |

Both clamp to the limits and set the `eWarning` state when they had to. Typed text is never clamped. `InputFloat` starts with step 0.1, no limits and `f32` precision; `InputIntegral` with step 1 and `s64`. A float step of 0 falls back to 0.1.

**Phases** (`InputChangeEvent::phase`): typing, a step and `reset()` send one `eCommit`. A scrub sends `eLive` for every changed value, then one `eCommit`, or one `eCancel` with the old value restored (Escape, lost capture, or a scrub that ends where it began). Record undo on `eCommit`, not on `eLive`.

**Mixed values** (several selected objects differ): `setMixed(true)` shows `mixed`. In the listener, test `isMixed()`. If true, set each object to its value from before the gesture plus `gestureDelta()`; if false, the user typed one value for all, so set `value()`. A cancel reports a delta of 0.

**Default and reset**: `setDefaultValue()`, `isChanged()`, `reset()`. Without a default, `isChanged()` is false and `reset()` does nothing. It also does nothing while the value is missing.

### Buttons, checkbox, toggle, segment

These four are plain widgets with one callback member, not `InputBase` inputs: no `InputChangeEvent`, no default, no mixed gesture, no `DataWatcher`.

| Control | Callback | Keys | Set from code |
|---|---|---|---|
| `makeKitButton` | `onClick()` on left release | Enter, Space | |
| `makeCheckbox` | `onChange(CheckState)` on left press | Space; mixed goes to on | `setState`: silent |
| `makeToggle` | `onChange(bool)` on left press | Space | `setOn`: silent |
| `makeSegmentGroup` | `onChange(u32)` on left press | Left, Right; one tab stop | `select`: silent |

All have `setEnabled`; a disabled one ignores mouse and keys, leaves the Tab order and still shows tooltips.

### Form controls

`SegmentGroup::select` is silent, so `onChange` fires only for a click or a key. `Toggle` can also show mixed and blank.

**Read-only** (`setReadOnly` on an `InputBase`) sits next to disabled. A read-only input takes no edits. It draws with the disabled state. Text and number fields still take focus, so their text can be selected and copied. Checkbox, switch, segment, dropdown and `InputSelect` take no focus while read-only.

**FieldRow** puts the label, the control, the reset button and a message in one line of a form. The message sits under the control and takes no space while it is empty. The row also takes another control in place of the input, such as a unit field. Without an input it has no changed dot, reset or message.

**Rejected entry**: the message says why the entry was rejected and that the last valid value stays in use. It appears only when a commit fails (Enter or leaving the field). It stays while the user types on. It goes away with a good entry, or when the field settles (for example with Escape).

**Bindable choices**: `InputSegment`, `InputCheckbox` and `InputSwitch` are inputs with a value, an `InputChangeEvent`, a default, mixed and missing values. They share the base `InputChoice`. `SegmentGroup`, `Checkbox` and `Toggle` stay the plain visuals below them. A click on the label of a `FieldRow` flips a checkbox or switch. Form rows use the lamp checkbox (`eLamp`); the tick (`eTick`) is for selectable rows.

**Mixed segment**: `InputSegment::setMixedValues(values)` turns mixed on and draws a thin line under every option that occurs in the selection. The line sits on the bottom edge of the control, clear of the text. Nothing is selected. Call it on each selection change, with an empty set if the values are unknown, or call `setMixed(false)`. A new bound value does not remove the lines.

**Dropdown**: `InputDropdown` shows a `DropdownField` and opens a `DropdownList`. The value is the index of the entry.

- Click, Enter, Space or Alt+Down opens the list.
- Up and Down move, typing jumps to the first entry that starts with the typed letters, Enter or a click picks.
- Escape and a click outside close without a change.
- A bound value that changes, or turns mixed or missing, closes the list.
- The list does not scroll yet.

**Unit field**: `makeUnitField(number, unit)` places an `InputFloat` and an `InputDropdown` in one shared frame, with a thin line between them and a 78 px unit part. Both stay inputs of their own.

**Code link**: `makeCodeLink` shows a file name and a line number (0 hides the line). A click, Enter or Space calls `onOpen`. The caller supplies the two icons. The link opens nothing by itself.

**Menus by keyboard**: an editor `Menu` takes the focus when it opens. Up and Down move, Right or Enter opens a submenu, Left goes back, Enter runs the entry, Escape closes. `InputSelect` opens with Enter, Space or Alt+Down. After the popup closes, the focus goes back.

**Menu rows**: `MenuBuilderItem::setIcon(id)` puts an icon in front of the title; the id is one of the icon ids of `makeIcon`. A row without an icon keeps the empty slot, so the titles line up. A row with sub items shows "›" in place of its key text. `setHeading(text)` puts a heading in capitals above the row, after its separator; keys and mouse skip it. The options of `InputSelect` use the same rows.

**Several inputs in one row**: `makeFieldRow(label, Vector<SharedPtr<InputBase>>, control)` watches all of them, for example `{ number, unit }` around a unit field. Null entries are dropped. The changed dot shows if any input is changed. Reset shows if a changed input is editable; it runs from the last input to the first, so a unit can convert its number before the number is asked. The message is the first non-empty one, and a click on the label goes to the first input. `makeFieldLabel` takes the same list, without dropping nulls.

### Vector input

`makeInputVec(axes, unit, link)` is one `Input<math::dvec3>` made of 2 or 3 number fields with X, Y and Z tabs inside their left edge. With two axes `z` is always 0. The fields share the width, their wells 6 px apart. `axis(i)` gives one field, `setStep` and `setLimits(min, max)` apply to all of them. Set limits on the vector, not on an axis: the vector overwrites the axis limits.

- **Events**: one `InputChangeEvent` per gesture on one axis, with the same phases as a number field. The listener reads the whole `value()`.
- **Link**: the button exists only when a `link` icon widget is passed; `setLinked` works without it. Off at the start. While linked, a typed value, a step or a scrub on one axis multiplies the others by the same factor. If the edited axis starts at 0, the others stay, unless all axes were 0; then they take the new value. A cancel restores all of them.
- **Limits while linked**: each axis' limits are narrowed so that the others stay inside too. No axis is clamped alone: typed text is rejected and a scrub stops. Axes which are 0 or already outside do not narrow them (`linkedLimits`).
- **Reset**: `reset()` (the row's button) restores the whole default with one commit. `resetAxis(i)` restores one axis with one commit. Both ignore the link.
- **Mixed**: `setMixed(i, true)` per axis; `isMixed()` is true if any axis is. In the listener, ask `axis(i)->isMixed()` and add `axis(i)->gestureDelta()` for a mixed axis. The link pauses and its button is disabled while any axis is mixed.
- **Default**: `setDefaultValue()` sets all axes; `isChanged()` is true if any axis differs.
- **Bound value**: bind the vector's `InputData::value`. A scrub holds back the whole vector until it ends; typed or rejected text holds back only its own axis.
- **Messages and states**: the message is that of the first axis with one, as "Y: ...". Disabled and read-only apply to all axes and to the link button. The vector itself takes no focus; Tab goes through the axes.

### Sections

`makeSection(title, icon)` ([`Editor.UI/Widget/Section.hpp`](#reference)) returns a `Collapse` with a `FoldHeader`, open at the start, which draws the space and hairline below itself. `makeAdvancedFold(count, hint)` returns a `Collapse` titled "Advanced · N more" with the hint on the right, closed at the start; it goes into the content of a section, and the count is not updated later.

- `setContent` fills the body, `setFooter` adds a part which stays visible when closed (`makeSection` uses it for its hairline).
- A click on the header, Enter or Space toggles it. `onToggle` runs only then, not for `collapse()`, `expand()` or `setCollapsed()`.
- A closed body stays in the tree but is not drawn and takes no space.
- Closing or replacing the body first settles its edits (valid typed text commits) and, if the focus is inside, moves it to the header.
- `Collapse` does not clip its children, so focus rings stay whole.

### Rows that depend on a value or a list

Both nodes are a `VerticalLayout` with row gap 0, so they can sit between fixed rows. A column of form rows should set `rowGap` 0 too (the default is 4 px): each field already keeps room for its focus ring, which puts the wells 6 px apart.

- `makeShow(when, make)` ([`Data/Show.hpp`](#reference)) shows the child while the `Source<bool>` is true. A missing value hides. `make` runs once, at the first show; a hidden child is kept, so its values return. A child shown again has present bound values one tick later.
- `makeForEach(source, make)` ([`Data/ForEach.hpp`](#reference)) is [`bindChildren`](index.md) on a node of its own: `make(key, signal)` runs once per key, a kept row keeps its widget.
- A row which leaves is settled first: valid typed text commits, to whatever object the row still writes to. Rejected text is not committed. If the focus is inside, it then goes to the nearest focusable parent, or is cleared. A removed row is gone; a hidden one keeps its text.
- If a commit listener changes the source or unmounts the host during this, nothing is removed and a later tick takes over.

**Scrolling**: a `VScrollBox` keeps its scroll distance in pixels when its content changes. If the content becomes too short while the focus is inside the box, the distance stays and empty space shows at the end, so the focused control does not move. The next wheel step or `scrollTo` removes it; without the focus inside, the next layout does.

### Tokens and component keys

`editorTokens` ([`EditorTokens.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Theme/EditorTokens.hpp)) is a `constexpr` struct with every colour, radius, font size and measure of the editor. `makeEditorTheme` turns it into one `Theme`: a `ComponentStyle` per component key, with a layer per state. Widgets name the key (`UikitComponentNames::field`, `EditorUiComponentNames::statusFooter`) and never read the tokens. Code reads a token only where a layout needs a number, because flex and grid slots are not themed.

| Group | Content |
|---|---|
| `coal` | Neutral ramp `n0` (darkest) to `n12` (lightest) |
| `ember`, `frost` | Accent ramps `v900` to `v200`: ember marks the primary action and the active tab icon, frost focus and selection |
| `semantic`, `axis`, `badge` | Success, warning, danger, info; X, Y, Z; badge fills and text |
| `radius`, `type`, `size`, `tint` | Corner radii, font sizes, measures in px, alphas of tinted fills |

The tab header takes its sizes from the theme: `size.tabBandPadStart`, `tabBandPadEnd`, `tabGap`, `tabPadX`, `tabPadY` and `tabContentGap`, with component keys of the same names in `UikitComponentNames`. Without a theme, tabs have no padding or gaps. Further new keys: `UikitComponentNames::vectorTab`, `vectorTabX`, `vectorTabY`, `vectorTabZ`, `vectorTabText`, `vectorLink`, `vectorLinkIcon` (sizes `size.vectorTabWidth`, `vectorLinkSize`), and `EditorUiComponentNames::section*`, `advanced*` and `fold*` for the fold.

### Dialogs, notices and threads

- A **dialog** belongs to one window. `showDialog` returns a `DialogHandle` and calls the result function exactly once: with the pressed button, or with the cancel button if the dialog is closed any other way. Modal dialogs queue; a non-modal one blocks nothing.
- A **notice** goes to the `NotificationCenter`, which keeps the history and decides what is shown. `post` and `complete` may be called from any thread; everything else is for the UI tick only.

| Notice | Shown as a toast | Fades after |
|---|---|---|
| Info, success | Yes | 4 s |
| Warning | Yes | 8 s |
| Error with `eUser` origin | Yes | Never; the user dismisses it |
| Error with `eBackground` origin | **No**: it only raises the unread count in the footer | |
| With `progress` | Yes, and in the footer | Not before `complete(...)` |

At most three toasts show, newest first; hovering one stops its timer. A notice keeps two actions and drops the rest. Notices with the same `group` replace each other and count up. The history holds 500.

## Recipes

### Build a form row with a number field and validation

Label above the field, from the gallery ([`KitGalleryPanel.cpp#L367`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Panel/Kit/KitGalleryPanel.cpp#L367)). The column is the hover host: the reset button shows only while the mouse is over it.

```cpp
auto column = make_sptr<VerticalLayout>();
auto label = makeFieldLabel(title_, field_, column);
label->set<attr::BoxLayout::minWidth>({ ReflowUnitType::eAbsolute, width_ });
label->set<attr::BoxLayout::maxWidth>({ ReflowUnitType::eAbsolute, width_ });

column->addChild(::hg::move(label));
column->addChild(field_);
```

The field itself takes a unit, a value and limits (gallery, [`#L291`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Panel/Kit/KitGalleryPanel.cpp#L291) and [`#L313`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Panel/Kit/KitGalleryPanel.cpp#L313)):

```cpp
auto field = makeInputFloat("m");
field->setValue(0.45);

// ...
clamped->getDataAttributes().update<attr::InputData::limits>(math::dvec2 { 0., 1. });
```

Write the value back in the listener. From the transform section of the property panel ([`PropertyServiceInit.cpp#L78`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Service/Property/PropertyServiceInit.cpp#L78)):

```cpp
discard = inputPosX->onInputChange(
	[root](ref<const InputChangeEvent> event_) mutable {
		const auto& target = *static_cast<const ptr<const uikit::InputFloat>>(event_.target.get());
		root->getLocalTransform().location().setX(target.value());
		return EventResponse::eConsumed;
	}
);
```

What the limits do, from [`InputNumber.cpp#L248`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/InputNumber.cpp#L248) (`commit` types the text and presses Enter):

```cpp
input->getDataAttributes().update<attr::InputData::limits>(math::dvec2 { 0., 1. });
input->setValue(0.5);
listen();

commit("5");
EXPECT_EQ(input->value(), 0.5);
EXPECT_EQ(input->edit().text(), "5");
EXPECT_TRUE(invalid());
EXPECT_TRUE(input->isDirty());
EXPECT_FALSE(warning());
EXPECT_TRUE(phases.empty());
```

The listener therefore never sees a value outside the limits; no check is needed there.

If the value also changes elsewhere, give the field a query instead of calling `setValue`; `DataWatcher` then reads it every frame ([`PropertyServiceInit.cpp#L73`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Service/Property/PropertyServiceInit.cpp#L73)):

```cpp
inputPosX->getDataAttributes().setQuery<attr::InputData::value>(
	[root]() {
		return root->getUniverseLocation().into().x;
	}
);
```

**Pitfalls**:

- A row or grid that forces a height must use `editorTokens.size.fieldHostHeight` (34 px: the 28 px field and room for its focus ring). A lower row squeezes the field.
- `makeFieldLabel` holds the field and the hover host weakly and does not set its own width.
- The field takes its width from `getContent()`: set `minWidth` and `maxWidth`, or `widthGrow`, there.
- For other checks than a range or a length there is no hook. Reject in the listener and call `setValue` with the old value; a focused field keeps showing the typed text until it loses focus.
- For paths, keys and GUIDs use `makeInputText(UikitComponentNames::fieldMonoText)`; it cuts the front of a long value instead of the end.

### Add a vector row with a default

```cpp
// Not compiled. Link icon left out: pass a widget as third argument to get the button.
auto position = uikit::makeInputVec(3u, "m");
position->setDefaultValue(SomeVal<math::dvec3>(math::dvec3 { 0., 0., 0. }));
position->setValue(math::dvec3 { 1., 2., 3. });

::hg::discard = position->onInputChange([](ref<const InputChangeEvent> event_) {
	const auto& target = *static_cast<const ptr<const uikit::InputVec>>(event_.target.get());
	const auto value = target.value(); // write it back to the object here
	return EventResponse::eConsumed;
});

auto row = uikit::makeFieldRow("Position", position);
row->set<attr::BoxLayout::minWidth>({ ReflowUnitType::eAbsolute, 376.F });
row->set<attr::BoxLayout::maxWidth>({ ReflowUnitType::eAbsolute, 376.F });
```

**Pitfall**: give the row a width. In a parent which sizes itself to its content, the fields collapse.

### Make a section with rows that depend on a segment

```cpp
// Not compiled.
const auto mode = make_sptr<Signal<u32>>(0u);
auto shape = uikit::makeInputSegment(Vector<String> { "Box", "Sphere" });
shape->setValue(0u);
::hg::discard = shape->onInputChange([mode](ref<const InputChangeEvent> event_) {
	const auto& target = *static_cast<const ptr<const uikit::InputSegment>>(event_.target.get());
	mode->set(target.value());
	return EventResponse::eConsumed;
});

auto rows = make_sptr<uikit::VerticalLayout>();
rows->set<attr::BoxLayout::widthGrow>(1.F);
rows->set<attr::FlexLayout::rowGap>(0.F);
rows->addChild(uikit::makeFieldRow("Shape", shape));
rows->addChild(uikit::makeShow(
	mode->source() | map([](ref<const u32> mode_) { return mode_ == 1u; }),
	[]() -> sptr<Widget> { return uikit::makeFieldRow("Radius", uikit::makeInputFloat("m")); }
));

auto section = makeSection("Collider");
section->setContent(::hg::move(rows));
```

### Use a button, checkbox, toggle or segment

Button, from [`KitButton.cpp#L20`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/KitButton.cpp#L20) and the gallery:

```cpp
auto button = makeKitButton(KitButtonOptions { .label = "Ok", .onClick = [&clicks]() { ++clicks; } });
button->setEnabled(false);

// ...
auto button = makeKitButton(KitButtonOptions { .variant = variant, .size = size, .label = name });
```

Variants are `eSecondary` (default), `ePrimary`, `eDestructive` and `eGhost`; sizes `eDefault` (28 px) and `eSmall` (24 px). Use one primary button per view.

Checkbox, toggle and segment, from [`Checkbox.cpp#L32`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Checkbox.cpp#L32), [`#L78`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Checkbox.cpp#L78) and `SegmentGroup.cpp` ([`#L37`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/SegmentGroup.cpp#L37), [`#L63`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/SegmentGroup.cpp#L63)):

```cpp
const auto box = makeCheckbox(CheckboxStyle::eLamp, "Label");
box->onChange = [&changes](const CheckState state_) { changes.emplace_back(state_); };

const auto toggle = makeToggle();
toggle->onChange = [&changes](const bool on_) { changes.emplace_back(on_); };

const auto group = makeSegmentGroup(Vector<String> { "A", "B", "C" });
group->onChange = [&changes](const u32 index_) { changes.emplace_back(index_); };
```

`CheckboxStyle` picks the glyph: `eLamp` or `eTick`.

**Pitfalls**: set `onChange` after an initial `select(...)`, because `select` fires it. A button (`ActionButton`, and with it `makeKitButton`, the reset button and the fold header), the code link and a toast card fire on a left release only if the press started on them; the release is consumed either way. The callback may delete the button; `ActionButton` copies it before the call, but the callback must not use a captured widget afterwards.

### Show a tooltip

Attach the text once; the service opens it after 500 ms of hover. From the gallery ([`#L282`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Panel/Kit/KitGalleryPanel.cpp#L282)):

```cpp
auto live = sptr<Widget> { makeKitButton(KitButtonOptions { .label = "Hover for a tooltip" }) };
tooltips_.attach(live, TooltipContent { .text = "Live tooltip", .kbd = "F1" });
```

The editor's service is `EditorShell::tooltips()`. A press, wheel or key closes the tooltip until the mouse leaves the widget.

### Read a theme token

In a layout, read the number. From [`PropertyServiceInit.cpp#L52`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Service/Property/PropertyServiceInit.cpp#L52), with `#include <Editor.UI.Theme/EditorTokens.hpp>`:

```cpp
grid->set<attr::GridCell::cellMinHeight>(
	{ ReflowUnitType::eAbsolute, editorTokens.size.fieldHostHeight }
);
```

For a colour, add a component style to `makeEditorTheme` and name its key on the widget, so all states stay in one place ([`EditorTheme.cpp#L611`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Theme/EditorTheme.cpp#L611)):

```cpp
auto changedDot = surface(t.frost.v500, sz.fieldChangedDot * 0.5F);
fixedSize(changedDot, sz.fieldChangedDot, sz.fieldChangedDot);
theme.addComponentStyle(Names::fieldChangedDot, ::hg::move(changedDot));
```

(`t` is `editorTokens`; `surface` and `fixedSize` are helpers in that file.)

**Pitfalls**: token colours run from 0 to 255 per channel, alpha included; make variants with `withAlpha(color, 0.3F)` and `dimmed(color)`. The theme stores the key as a `StringView`, so add it to `EditorUiComponentNames` or `UikitComponentNames` instead of building a string.

### Open a dialog

`confirmDialog` builds the common form: button 0 is Cancel, button 1 confirms and is the default. From [`EditorShell.cpp#L317`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.View/Shell/EditorShell.cpp#L317):

```cpp
_dialog = showDialog(
	_router,
	window,
	confirmDialog("Reset layout?", "Every panel returns to its default place.", "Reset", true),
	[this](const u32 button_) {
		_dialog = None;
		if (button_ == 1u) {
			applyState(makeDefaultProjectState());
			// setTree fires no onChanged, the debounce needs the mark.
			_dirty = true;
		}
	}
);
```

For your own buttons or a body widget, fill a `DialogSpec` ([`Dialog.cpp#L26`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Dialog.cpp#L26)):

```cpp
return DialogSpec {
	.title = "Title",
	.body = nullptr,
	.buttons = { DialogButton { "Cancel", DialogRole::eCancel }, DialogButton { "Ok", DialogRole::ePrimary } },
	.defaultButton = 1u,
	.cancelButton = 0u,
	.modal = modal_
};
```

The router is `*WindowManager::get()` in the editor. Enter runs the focused button, or the default one; Escape runs the cancel button.

**Pitfalls**: `defaultButton` and `cancelButton` must be valid indices, also in release builds, and both are 0 unless you set them. The result function also runs when the dialog is closed on shutdown, so guard what it captures. The card is always 320 px wide.

### Post a toast

From [`EditorShell.cpp#L518`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.View/Shell/EditorShell.cpp#L518):

```cpp
_center.post(
	Notice {
		.id = 0uLL,
		.severity = NoticeSeverity::eWarning,
		.origin = NoticeOrigin::eBackground,
		.title = "Shell layout not saved",
		.description = String { written.error().message() },
		.actions = {},
		.progress = nullptr,
		.group = {},
		.posted = std::chrono::steady_clock::now()
	}
);
```

`EditorUI::notificationCenter()` returns the editor's centre. The id in the notice is ignored; `post` returns the real one. For a long task, set `progress` to a shared `NoticeProgress`, update its atomic value, and end with `complete(id, severity, title, description)`.

**Pitfalls**: a background error shows no toast. Use `eUser` when the user started the action that failed. Hold the centre as a `wptr` in a job that can outlive the editor UI. Give repeating messages a `group`, or they push everything else out of the three slots.

### Add a dock panel

Register a `PanelKind` before the shell is mounted. From [`EditorInit.cpp#L115`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Init/EditorInit.cpp#L115):

```cpp
editorUi_._panelRegistry->add(
	PanelKind {
		.id = String { "editor.cells" }, .title = String { "Cells" }, .icon = String { "panel.scene-hierarchy" }, .rendersScene = false, .tool = true,
		.make = [&controller](ref<const uikit::PanelId>, StringView) { return controller.cellView->getView().main; },
		.saveState = {}
	}
);
```

| Field | Meaning |
|---|---|
| `id` | Stable and unique; it is stored in the layout file |
| `tool` | One instance, listed under View > Panels |
| `make` | Builds the content for a `PanelId { kind, key }` and the saved state; `nullptr` drops the tab |
| `saveState` | Text stored with the layout and passed back to `make`; empty for a stateless panel |
| `rendersScene` | The panel draws the scene: it is bound to the main window and is released on the Teardown stage |

Open it with `showToolPanel(kind)` for a tool or `openPanel(kind, key)` for a document. To place it in the default layout, add it to `makeDefaultProjectState` ([`EditorShell.cpp#L56`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.View/Shell/EditorShell.cpp#L56)).

**Pitfalls**: `make` runs again after a close or a layout reset; return the same widget or build a new one, but do not assume one call. The objects it captures must live until the shell is unmounted. Set `widthGrow` and `heightGrow` on the content, or it takes only its own size in the tab.

## Reference

| Type or function | What it does | Header |
|---|---|---|
| `InputBase`, `Input<T>`, `InputControlStatus` | Status, dirty and touched flags, default, `enable`, `disable`, `reset` | [`Engine.Reflow/Widget/Input.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/Input.hpp) |
| `InputChangeEvent`, `InputChangePhase` | Target and phase of a change | [`Engine.Reflow/Event/InputChangeEvent.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Event/InputChangeEvent.hpp) |
| `TextEditModel` | Buffer, caret, selection, undo, composition of one line; no widget | [`Engine.Reflow/Widget/Input/TextEditModel.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/Input/TextEditModel.hpp) |
| `makeInputText(valueComponent)` | Text field | [`Engine.Reflow.Uikit/Molecule/Input/InputText.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/InputText.hpp) |
| `makeInputFloat(unit)`, `makeInputIntegral(unit)` | Number fields | [`InputFloat.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/InputFloat.hpp), [`InputIntegral.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/InputIntegral.hpp) |
| `makeFieldLabel(label, input, hoverHost)` | Label, changed dot, reset button | [`FieldLabel.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/FieldLabel.hpp) |
| `TextEditEscapeStop`, `textEditEscapeTarget` | Where Escape on an unchanged field moves the focus | [`TextEditInput.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/TextEditInput.hpp) |
| `makeCheckbox(style, label, state)` | Checkbox | [`Checkbox.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/Checkbox.hpp) |
| `makeToggle(on)` | Switch | [`Toggle.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/Toggle.hpp) |
| `makeSegmentGroup(labels, selected)` | One of a few options | [`SegmentGroup.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/SegmentGroup.hpp) |
| `InputBase::setReadOnly`, `message` | Read-only state; why the last commit was rejected | `Engine.Reflow/Widget/Input.hpp` |
| `makeFieldRow(label, input, control)` | Form line with message | `Engine.Reflow.Uikit/Molecule/Input/FieldRow.hpp` |
| `makeInputVec(axes, unit, link)`, `InputVec`, `linkedLimits` | Vector input | `InputVec.hpp` in the same folder |
| `makeSection`, `makeAdvancedFold`, `Collapse`, `FoldHeader` | Foldable sections | `Editor.UI/Widget/Section.hpp`, `Collapse.hpp`, `FoldHeader.hpp` |
| `makeShow`, `makeForEach` | Conditional and listed rows | `Engine.Reflow.Uikit/Data/Show.hpp`, `ForEach.hpp` |
| `InputChoice`, `makeInputSegment`, `makeInputCheckbox`, `makeInputSwitch` | Bindable choices | `InputChoice.hpp`, `InputSegment.hpp`, `InputCheckbox.hpp`, `InputSwitch.hpp` in the same folder |
| `makeInputDropdown(labels)`, `DropdownField`, `DropdownList` | Pick from a short list | `InputDropdown.hpp`, `DropdownField.hpp`, `DropdownList.hpp` |
| `makeUnitField(number, unit)` | Number and unit | `UnitField.hpp` |
| `makeCodeLink(options)` | Link to a source location | `CodeLink.hpp` |
| `InputToggle` | Older on/off input with two child widgets; the property panel still uses it | [`InputToggle.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule/Input/InputToggle.hpp) |
| `makeKitButton(options)`, `ActionButton` | Button of the kit; a button without a look | [`Engine.Reflow.Uikit/Exp/KitButton.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Exp/KitButton.hpp), [`ActionButton.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Exp/ActionButton.hpp) |
| `makeBadge`, `makeChip`, `makeDot`, `makeKbd`, `makeNotice`, `Tone` | Labels: upper-case tag, pill, status dot, key cap, inline message | [`Engine.Reflow.Uikit/Atom/Label/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Atom/Label) |
| `TooltipService`, `TooltipContent`, `makeTooltip` | Delayed tooltips | [`Engine.Reflow.Uikit/Organism/Tooltip/TooltipService.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Organism/Tooltip/TooltipService.hpp) |
| `showDialog`, `closeDialog`, `confirmDialog`, `DialogSpec` | Dialogs | [`Engine.Reflow.Uikit/Organism/Dialog/Dialog.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Organism/Dialog/Dialog.hpp) |
| `NotificationCenter`, `Notice` | Notices, history, unread count | [`Engine.Reflow.Uikit/Organism/Notification/NotificationCenter.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Organism/Notification/NotificationCenter.hpp) |
| `NotificationHost` | Draws the toasts of one window | [`NotificationHost.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Organism/Notification/NotificationHost.hpp) |
| `DockTree`, `DockArea`, `TabStack`, `Split` | Dock model and its widgets | [`Engine.Reflow.Uikit/Organism/Dock/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Organism/Dock) |
| `PanelRegistry`, `PanelKind` | Which panels exist | [`Editor.UI.View/Shell/PanelRegistry.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.View/Shell/PanelRegistry.hpp) |
| `EditorShell` | Opens panels, saves the layout, owns the tooltips | [`Editor.UI.View/Shell/EditorShell.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.View/Shell/EditorShell.hpp) |
| `editorTokens`, `hex`, `withAlpha`, `dimmed` | Tokens and colour helpers | [`Editor.UI.Theme/EditorTokens.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Theme/EditorTokens.hpp) |
| `makeEditorTheme`, `getEditorTheming` | The editor theme | [`Editor.UI.Theme/EditorTheme.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Theme/EditorTheme.hpp) |
| `UikitComponentNames`, `EditorUiComponentNames` | Component keys | [`Engine.Reflow.Uikit/UikitComponentNames.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/UikitComponentNames.hpp), [`Editor.UI/EditorUiComponentNames.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI/EditorUiComponentNames.hpp) |

## How it works

### The shell

```hg-diagram
flowchart TD
    REG["PanelRegistry<br/>(kinds)"] -->|"make(id, state)"| SH["EditorShell"]
    FILE["shell-layout.yaml"] <-->|"read on mount,<br/>write 1 s after a change"| SH
    SH --> HB["HeaderBar"]
    SH --> DA["DockArea<br/>(draws a DockTree)"]
    SH --> SF["StatusFooter"]
    DA --> SP["Split"]
    DA --> TS["TabStack<br/>(one focus scope per tab)"]
    DA --> ES["EdgeStripBar<br/>(collapsed panels)"]
    NC["NotificationCenter"] --> SF
    NC --> NH["NotificationHost<br/>(toasts)"]
```

- **Dock**: `DockTree` is the model (splits, stacks, collapsed panels); `DockArea` builds the widgets from it. Dragging a tab uses the router's pointer capture (until the drag state of W43.9 exists) and shows `DropMarkers` over the stack below. Release drops it, Escape cancels.
- **Layout file**: `%LOCALAPPDATA%\Heliogrim\Editor\shell-layout.yaml` ([`ShellLayoutFile.cpp#L53`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.View/Shell/ShellLayoutFile.cpp#L53)), one entry per project. The write is atomic (temp file, then rename) and runs 1 s after the last change and on unmount. A file that is unreadable, invalid, older or over 4 MiB is renamed to `.bad.bak`, one from a newer version to `.v<N>.bak`; a warning is posted and the default layout is used. Panels of a kind nobody registers stay in the file.
- **Default layout**: scene hierarchy, viewport and properties side by side, the asset browser below.
- **Window geometry**: `WindowRestore` moves a saved window back until enough of its title strip lies on a connected display.
- **Tear-out**: `EditorShell` can move a panel into a second window (`tearOut`) and take it back (`retireSecondary`) through a `ShellWindowFactory`. `EditorInit` sets that factory without `open` ([`EditorInit.cpp#L193`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Init/EditorInit.cpp#L193)), so a tab dropped outside the window stays where it was, and secondary windows in the file are folded into the main one. Panels with `rendersScene` could not be torn out in any case.
- **Stop**: `EditorUI::stop` runs between frames, so it saves and unmounts the shell directly and waits for no stage ([PR #581](https://github.com/Heliogrim/Heliogrim-Engine/pull/581)). The controllers are destroyed next, then the `UiQueue` is closed, then the shell objects and the notification centre go.

| Key | Effect | Handled in |
|---|---|---|
| Ctrl+Tab, Ctrl+Shift+Tab | Next, previous tab of the stack | `TabStack` |
| F6, Shift+F6 | Next, previous panel; returns to its last field | `DockArea` |
| Ctrl+W | Close the focused panel | `DockArea` |
| Ctrl+Shift+S | Save all | `Editor.UI.Service/Input/InputServiceInit.cpp` |

### Fields

A field is a `Stack` (`fieldHost`) with the `field` surface behind a row of padding, value text and unit. The surface and both texts resolve with the states of the input, so hover, focus, warning, invalid and disabled need no code in the field. `TextEditModel` holds the text while it is edited; the value attribute changes only on a commit, a step or a scrub. Text is centred on the cap height of the font, not on its line box ([PR #541](https://github.com/Heliogrim/Heliogrim-Engine/pull/541)).

## Debugging

- **A checkbox or label has no size**: its theme key is missing, or the tree has no theme. `Editor.UI.Test/KitLayout.cpp` mounts a component with the editor theme and measures it without a window.
- **A field ignores typing**: check `state().isFocus()`. A press on empty space moves the focus to the panel.
- **A toast does not appear**: look at `history()` and `unread()`. A background error is only counted, and a notice is applied on the next UI tick.
- **A panel is missing after a restart**: a `make` that returns `nullptr` drops the tab, and a "Shell layout reset" warning means the file was replaced; the old one lies next to it.
- **Every state at once**: the Kit gallery panel (debug builds).

## Limits and known issues

- **Missing inputs** (W43.10): text area ([#31](https://github.com/Heliogrim/Heliogrim-Engine/issues/31)), radio group ([#36](https://github.com/Heliogrim/Heliogrim-Engine/issues/36)), GUID field. The property panel still uses `InputSelect` in `Editor.UI` and `InputToggle`. It does not use the new dropdown, checkbox or switch inputs yet.
- **Fields**: a disabled field that keeps the focus still takes keys ([#482](https://github.com/Heliogrim/Heliogrim-Engine/issues/482)); no drag-select and no double-click word select ([#539](https://github.com/Heliogrim/Heliogrim-Engine/issues/539)); the reset glyph is not in the loaded font and draws as `?` ([#537](https://github.com/Heliogrim/Heliogrim-Engine/issues/537)).
- **Vector input**: in a parent sized by its content the fields collapse. A `FieldRow` takes the free width of its parent, so give the parent a width. If the bound vector goes missing while an axis has typed text, that text is dropped. A single field keeps its text until the edit ends; `PropertyTarget` then refuses the write if the object is gone.
- **Sections and leaving rows**: a field in a popup which belongs to a hidden, removed or folded row is not settled and keeps the focus, because a popup's parent is the window. A closed Advanced fold as the last item of a scroll box can lose the bottom edge of its focus ring. A body wider than its fold paints over its neighbours. A list source which changes on every refresh delays the removal of a row until it rests.
- **Buttons**: the press does not record the mouse button for the widget, so with the right button held on a button a left click there counts.
- **Fixed measures**: header, footer, dialog and toast sizes are constants in their files, because layouts other than `Stack` do not take box rules from the theme ([#500](https://github.com/Heliogrim/Heliogrim-Engine/issues/500)). The toast card is 280 px wide although `editorTokens.size.toastWidth` says 340.
- **Tooltips**: the delays are constants ([#531](https://github.com/Heliogrim/Heliogrim-Engine/issues/531)).
- **Tear-out** is off until W43.15; see [The shell](#the-shell).
- **Header bar**: only View opens a menu; File, Edit, Build, Window and Help are plain text, and the Ctrl+K field does nothing. The header bar is the title bar of the main window since 2026-12-26 ([PR #595](https://github.com/Heliogrim/Heliogrim-Engine/pull/595)); torn-out windows keep the native bar.
- **Notifications**: `setPlayMode` (errors only while playing) has no caller. The footer's progress number only moves when a notice changes.

## Changing it

- **Tests** in `src/Engine.Reflow.Test`: `InputNumber`, `InputText`, `TextEditModel`, `FieldLabel` for fields; `KitButton`, `Checkbox` (also the toggle), `SegmentGroup`, `Tooltip` for primitives; `InputVec`, `FieldRow`, `ActionButton`, `Show`, `ListSource`, `VScrollBox` for vectors and rows (`Section` in `src/Editor.UI.Test`); `Dialog`, `NotificationCenter`, `NotificationHost`; `DockTree`, `DockArea`, `TabStack`, `Split`. In `src/Editor.UI.Test`: `EditorShell`, `ShellLayoutFile`, `WindowRestore`, `StatusFooter`, `EditorTheme`, `KitLayout`.
- **A new primitive**: add its keys to `UikitComponentNames`, its style to `makeEditorTheme`, a section to the gallery, and a size test to `KitLayout`.
- **Form controls**: tests `FieldRow`, `InputChoice`, `InputDropdown`, `CodeLink` in `src/Engine.Reflow.Test`. The Kit gallery has form rows in the default, mixed, no value, disabled, read-only and rejected states.
- **A new state colour** goes into the component's `StateLayer`s, not into the widget.
- **The layout file** has version 1 and no migration yet; changing its format needs the upgrade step marked in `ShellLayoutFile.cpp`.
- **Intent**: the [shell model](../../topics/vector-ui-uikit/uikit-design.md#shell-model-w435-2026-11-24) and the open chunks W43.9 (drag and drop), W43.10 (inputs) and W43.15 (several windows) on the [work page](../../topics/vector-ui-uikit/work.md).
