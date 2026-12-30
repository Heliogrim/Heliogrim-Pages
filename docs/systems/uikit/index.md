# Uikit

**Status**: implemented for the runtime core (incremental layout, phase-typed invalidation), routing and focus, the authoring core (flat named slots, style cascade, contexts), the editable fields, data bindings, the dock shell, dialogs and notifications. Primitive set A (buttons, checkbox, toggle, segment, labels, tooltip) is implemented; checkbox, toggle, segment and tooltip have no user outside the debug gallery yet. The description tree is experimental: three components, no keys, no `ForEach`/`Show`. Virtualisation, animation and the canvas do not exist yet (see [Limits](#limits-and-known-issues)). Inputs have a read-only state, and there are more [form controls](#form-controls); the new controls have no user outside the debug gallery yet.
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26. The whole page and its sub-page were checked by reading the code; nothing was built or run. The exception is what came with the form controls and menu rows: see [Form controls](#form-controls) and the sub-page for what was checked at [`704f0b051`](https://github.com/Heliogrim/Heliogrim-Engine/tree/704f0b05119b77da20265b096639b701d49ea966) (2026-12-30). Snippets are copied from `src/Engine.Reflow.Test/*` and editor call sites at that commit; each names its source. The timings under [Performance](#performance) are older and were not measured again.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Reflow` (widget base, engine, router, focus, windows, layers, contexts, text-edit model), `Engine.Reflow.Attributes` (named slots, phases), `Engine.Reflow.Theming` (themes, component styles, cascade), `Engine.Reflow.Uikit` (atoms, layouts, inputs, dock, dialogs, notifications, tree view, descriptions), `Engine.Reflow.Schedule` (the `::Reflow::Tick` stage), `Engine.Reflow.Components` (`UIComponent`). Editor side: `Editor.UI.Theme` (tokens and theme), `Editor.UI.View` (the shell). Drawing: `ReflowCapture` in `Engine.Graphics.Render.Passes/Ui`.
**Sub-page**: [Editor components](editor-components.md): form fields, buttons and the other primitives, theme tokens, dialogs, toasts, dock panels and the editor shell. This page covers the runtime below them.
**Related**: [uikit design](../../topics/vector-ui-uikit/uikit-design.md) (the intent and the shell model; where this page and the design differ, this page describes the code and the design describes the target), [uikit work](../../topics/vector-ui-uikit/work.md) (W43.2, W43.6, W43.7, W43.8 and W43.13 built what is here), [vector UI and uikit topic](../../topics/vector-ui-uikit/index.md), [input v2 design](../../topics/input/input-v2-design.md) (how keys reach the router and the planned shortcut scopes), [engine loop exploration](../../topics/engine-loop/engine-loop-exploration.md) (where `::Reflow::Tick` sits). Editor screens and their look are the separate [editor UI](../../topics/editor-ui/index.md) topic.

## Overview

Uikit is the editor's retained-mode UI runtime. You build a tree of widgets once, put it into a `Window`, and the runtime keeps it laid out, routes input to it and records it for drawing. Changing a widget's attribute marks only the phase that attribute affects (layout or paint); a frame in which nothing changed lays out no widget.

Use it for:

- editor panels, inputs, popups and modal dialogs;
- any UI that lives in an engine window and takes mouse and keyboard input.

Do not use it (yet) for:

- in-game HUDs or UI on planes in the world: there are no world panels, and a scene holds one `UISceneModel`;
- long lists: there is no virtualiser, `TreeView` builds one widget per item;
- animated UI: there are no transforms, timelines or layout transitions.

```hg-diagram
flowchart LR
    IN["Engine.Input<br/>(InputTick stage)"] -->|"button, move, wheel,<br/>key, text, drop events"| WM["WindowManager<br/>= EventRouter"]
    WM -->|"tunnel and bubble,<br/>EventReply"| TREE["Widget tree per Window<br/>(atoms, layouts, inputs)"]
    ED["Editor.UI, Editor.UI.Panel,<br/>Editor.UI.View"] -->|"build, set&lt;attr&gt;,<br/>openPopup, openModal"| TREE
    TREE -->|"pending flags"| RE["ReflowEngine::tick<br/>(::Reflow::Tick stage)"]
    RE -->|"layout state,<br/>render versions"| TREE
    TREE -->|"Window::render"| RC["ReflowCapture<br/>(Graphics.Render.Passes/Ui)"]
    RC --> GPU["render graph v2<br/>UI fragment"]
```

## Quick start

Build a tree from a description, then lay it out. Trimmed from [`Engine.Reflow.Test/Description.cpp#L181`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Description.cpp#L181):

```cpp
const auto root = uikit::mount(
	uikit::desc::Column { .padding = Padding { 4.F } }(
		uikit::desc::Label { .text = String { "a" } },
		uikit::desc::Surface { .minHeight = abs(20.F) }
	)
);

const auto column = Cast<uikit::VerticalLayout>(root);
EXPECT_EQ(column->get<attr::BoxLayout::padding>(), Padding { 4.F });
```

(`abs` is a test helper returning `ReflowUnit { ReflowUnitType::eAbsolute, value_ }`.) The same tree built imperatively, from [`Description.cpp#L139`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Description.cpp#L139), trimmed:

```cpp
auto label = make_sptr<uikit::Text>();
label->set<attr::BoxLayout::minHeight>(abs(12.F));
label->set<attr::TextData::text>(String { "a" });

auto column = make_sptr<uikit::VerticalLayout>();
column->set<attr::BoxLayout::padding>(Padding { 4.F });
column->set<attr::FlexLayout::colGap>(2.F);
column->addChild(label);
```

Lay a tree out without a window, as the test fixture does ([`TreeFixture.hpp#L68`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/TreeFixture.hpp#L68)):

```cpp
engine::reflow::LayoutContext ctx { .localOffset = math::vec2 { 0.F }, .localSize = math::vec2 { 320.F, 240.F }, .localScale = 1.F };
engine::reflow::ReflowState state;

void tick(const sptr<engine::reflow::Widget> root_) {
	engine::reflow::ReflowEngine::tick(state, root_, clone(ctx));
}
```

To get input as well, put the tree into a `Window` and register the window on a router ([`RouterFixture.hpp#L173`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/RouterFixture.hpp#L173)):

```cpp
window = make_sptr<engine::reflow::Window>();
window->setClientSize(math::vec2 { 320.F, 240.F });
window->setContent(a);
router.registerWindow(window);
tick(window);
```

In the editor the router is the `WindowManager` singleton, which registers windows created through `WindowManager::requestWindow` and is fed by the input stage; you do not route events yourself.

## Concepts

### Widgets and the tree

Every node is a `Widget` (`Engine.Reflow/Widget/Widget.hpp`), owned by `sptr` and holding a weak pointer to its parent. Leaves derive from `LeafWidget` or a uikit atom such as `uikit::Paint`; containers from `CompoundWidget` or a layout atom (`uikit::BoxLayout`, `VerticalLayout`, `HorizontalLayout`, `UniformGridLayout`). The layout protocol is five virtual calls per axis: `prefetchSizing` (desired size, bottom up), `passPrefetchSizing` and `computeReferenceSize` (constraints, top down), `computeSizing`, then `applyLayout` (absolute offset and size into `getLayoutState()`). `render(ReflowCommandBuffer*)` records draw commands.

A uikit atom (`uikit::Atom<Data, Layout, Style>`) holds up to three attribute sets. `get<attr::…>()` and `set<attr::…>(value)` find the slot in whichever set has it; duplicate slot names across the sets fail to compile (`uniqueSlotNames`).

### Invalidation: phases and pending flags

Each slot is typed with the phase it affects: `LayoutAttribute<T>` slots (sizes, padding, gaps, font size) mark layout, `StyleAttribute<T>` slots (tint, radius, text colour) mark paint unless declared `ReflowPhase::eLayout`. `set` returns whether the value changed; an equal value marks nothing.

| Flag (`WidgetStateFlagBits`) | Meaning | Set by |
|---|---|---|
| `eLayoutPending` | This widget must be measured and placed again | A layout slot write, `markLayoutPending()`, a moved child |
| `eRenderPending` | This widget must be drawn again, layout unchanged | A paint slot write, `markPaintPending()` |
| `eSubtreePending` | Something below is pending; this widget itself is clean | Propagation from a pending descendant |

`markLayoutPending` marks the parent chain with `eLayoutPending` (the widget's size may have changed, so its parent must re-run) until it leaves the first **layout boundary**, above which only `eSubtreePending` is set. At this commit the only boundary is a `uikit::BoxLayout` whose min and max are equal absolute units on both axes ([`BoxLayout.cpp#L216`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Atom/Layout/BoxLayout.cpp#L216)). `markPaintPending` sets only `eSubtreePending` on the ancestors.

From [`FlatAttributes.cpp#L50`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/FlatAttributes.cpp#L50):

```cpp
EXPECT_TRUE(leaf->set<attr::PaintStyle::tint>(engine::color { 0.F, 1.F, 0.F, 1.F }));
EXPECT_TRUE(leaf->state().isRenderPending());
EXPECT_FALSE(leaf->state().isLayoutPending());

EXPECT_TRUE(leaf->set<attr::BoxLayout::padding>(Padding { 9.F }));
EXPECT_TRUE(leaf->state().isLayoutPending());
```

Writes through a data attribute leaf (`get<>().update()`) do not go through the owner link and still need a hand mark (the `shortcut:` in [`AttributeOwnerLink.hpp#L10`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Attributes/AttributeOwnerLink.hpp#L10)). `markAsPending(layout, render)` is the legacy hand mark.

### The layout pass

`ReflowEngine::tick(state, root, ctx)` runs once per window per frame ([`ReflowEngine.cpp#L66`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/ReflowEngine.cpp#L66)):

```hg-diagram
flowchart TD
    W{"render tick == 0?"} -->|yes| RV["reset every render version"]
    W -->|no| T
    RV --> T["tick every widget whose shouldTick() is true<br/>(whole tree, even clean subtrees)"]
    T --> S{"root resized or moved?"}
    S -->|yes| ML["root.markLayoutPending()"]
    S -->|no| P
    ML --> P{"root has any pending flag?"}
    P -->|no| DONE["return: no layout call"]
    P -->|yes| X["X axis: prefetch (bottom up) then compute (top down),<br/>descending only into pending widgets"]
    X --> Y["Y axis: same, against the new widths"]
    Y --> F["finalize: applyLayout on layout-pending widgets,<br/>clear flags, bump render versions, reveal moved areas"]
```

`ReflowState::layoutCalls()` counts prefetch, compute and apply calls; the tests assert it does not grow on an unchanged frame ([`IncrementalLayout.cpp#L142`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/IncrementalLayout.cpp#L142)). A mark raised inside `applyLayout` survives to the next tick, because the flags are cleared before `applyLayout` runs.

### Input routing and replies

The router (`EventRouter`, which `WindowManager` derives from) builds a **hit path** from the window down: the topmost hit-testable layer band first, then the content, at each level the last visible child whose layout rectangle contains the point. Pointer button and key events **tunnel** (`invokeOnPreviewMouseButtonDown`, `invokeOnPreviewKeyDown`, root first) and then **bubble** (`invokeOnMouseButtonDown`, `invokeOnKeyDown`, target first). Wheel, drop and text input events only bubble. Keys and text input follow the window's focus path instead of the hit path; while a modal is open they go to the modal's window.

Each handler returns an `EventReply`:

| Reply | Effect |
|---|---|
| `EventReply::unhandled()` | Keep routing |
| `EventReply::handled()` | Keep routing; the result counts as handled |
| `EventReply::consumed()` | Stop the tunnel or bubble here |
| `.withCapture()` | Pointer events go to this widget until released, across windows |
| `.withRelease()` | End the capture |
| `.withFocus(widget)` | Move the focus after routing |

Replies along the path are merged (`merge`): the strongest response wins, capture and release flags accumulate. The router applies them; handlers do not touch routing state. From [`Router.cpp#L17`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Router.cpp#L17):

```cpp
TEST_F(RouterFixture, TunnelThenBubble) {
	mouse(5, 5, true);
	EXPECT_EQ(log, (Log { "preview-down:a", "preview-down:b", "preview-down:c", "down:c", "down:b", "down:a" }));
}
```

Hover, press and focus are set by the router on every widget of the path (`state().isHover()`, `isPressed()`, `isFocus()`); presses are tracked per mouse button.

A `RouterObserver` (`addObserver`, `removeObserver`) sees the hover path of each window and is told before a press, wheel or key down is routed. The tooltip service uses it; it cannot change the routing.

### Focus, scopes, layers, popups and modals

- **Focus** is a path from the window to one target (`Window::getFocusPath`, `getFocusTarget`). Every widget on the path has `eFocus` set. Only widgets whose `isFocusable()` returns true take focus from a click or Tab; the default is false. Inputs return `isEnabled()`.
- **Focus scopes**: a `FocusScope` (kinds `eWindow`, `ePanel`, `ePopup`, `eDialog`) wraps one child, is transparent to layout, remembers its last focused descendant and bounds Tab order. Tab and Shift+Tab cycle visible focusable widgets in depth-first order inside the nearest scope and wrap. A click that hits nothing focusable moves the focus to the nearest scope itself ([`EventRouter.cpp#L1048`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Event/EventRouter.cpp#L1048)): the field that had it blurs, which commits its text, and the scope forgets that field. Only keyboard and programmatic focus, such as F6 in the dock, return to the remembered widget. Ctrl+Tab never moves the focus; `TabStack` uses it to switch tabs. `nearestScope(widget)` resolves through the `FocusScopeContext`.
- **Layer bands** per window, bottom to top: `eContent`, `eDockOverlay`, `ePopup`, `eDialog`, `eNotification`, `eDragPreview`, `eTooltip`. Higher bands are hit first; drag preview and tooltip are never hit-tested. `Window::requestLayer(band, host)` adds one.
- **Popups**: `openPopup(window, content, anchor, anchorWidget, parent, onClosed)` places the content at a `PopupAnchor` in the popup band, flipping and shifting to stay inside the window, opens a popup focus scope and moves focus in. Outside clicks (consumed, the release does not click below), a click on the anchor widget, Escape, or an unmounted anchor widget close it; closing restores the focus snapshot. Nested popups chain through `parent`. A popup opened from inside a modal is placed in the dialog band, above the modal.
- **Modals**: `openModal(window, content, onClosed, onActivated)` centres the content in the dialog band, blocks pointer input on every other window and on bands below it (the notification band stays live), traps Tab, and queues further modals in order unless opened from inside the active one, which nests. `onActivated` runs when a queued modal gets its turn. For a titled dialog with buttons use [`showDialog`](editor-components.md#open-a-dialog).

### Attribute sets and the style cascade

A widget's style values are resolved, not copied by hand. `theming::resolveStyle` writes, in this order, last wins ([`StyleCascade.hpp#L51`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Theming/StyleCascade.hpp#L51)):

1. the value stored on the widget;
2. the legacy class-name theme entry (the slots each atom copied before W43.7), matched by the first static class name such as `"[Paint]"`;
3. the `ComponentStyle` base rule of the first class name that has one;
4. every `StateLayer` whose mask is fully set in the widget's `styleStates()`, sorted by precedence (low to high: selected, hover, focus, press, drag, warning, invalid, disable; more bits later), so `selected|hover` and focused-and-invalid combine;
5. the instance rule.

Each slot is written once and only if it changed, so a resolve that yields the same values marks nothing. Themes come from the nearest `uikit::ThemeProvider`; a nested provider's theme wins over its parent's for the same class name. Resolution runs on `cascadeContextChange`, not every frame. `uikit::Surface` resolves from its `component` string and `instance` rule only and ignores legacy class themes. It also takes the component's box rule, but without its states: a state never resizes a surface.

Style states: focus, hover and press come from the router; disable, drag, selected, warning and invalid are stored with `setStyleState`. `onStyleStatesChanged()` fires once per real change. All eight bits of `StyleStates` are in use.

### Contexts

A context is a typed value a subtree reads from its nearest provider. `ContextProvider<Ctx_>` provides a `Ctx_`; `widget->context<Ctx_>()` returns `Opt<ref<Ctx_>>`. The provider is resolved once and cached per widget (weakly), and re-resolved after the widget moves or the provider dies.

- A **cell context** is a struct of `Cell<T>` fields with a `cells()` function returning `std::tie(...)`. `cell.read(widget, phases)` subscribes that widget to that field only; `cell.set(value)` marks the recorded readers with their phases when the value changed. `peek()` reads without subscribing.
- A **static context** declares `static constexpr bool isStatic = true` and plain fields; reads are untracked. `FocusScopeContext` and the editor's `ContextMenuScope` are static.

Any `CompoundWidget` can provide a context by overriding `providedContext(type_id)`, as `FocusScope` and `ContextMenuProvider` do.

## Recipes

### Make a custom leaf widget

Derive from an atom and override the protocol calls you need; call the base for the rest. From [`IncrementalLayout.cpp#L19`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/IncrementalLayout.cpp#L19), a paint that reports a wrapping text size:

```cpp
class WrapProbe final :
	public uikit::Paint {
public:
	PrefetchSizing prefetchSizing(ReflowAxis axis_, ref<const ReflowState> state_) const override {
		auto sizing = Paint::prefetchSizing(axis_, state_);
		if (axis_ == ReflowAxis::eXAxis) {
			sizing.sizing.x = 400.F;
			return sizing;
		}
		const auto width = std::max(getLayoutState().computeSize.x, 1.F);
		sizing.sizing.y = std::ceil(400.F / width) * 10.F;
		return sizing;
	}
};
```

To make it take focus, override `isFocusable()`; to animate or poll, override `shouldTick()` and `tick()` ([`TreeFixture.hpp#L31`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/TreeFixture.hpp#L31)).

**Pitfall**: `computeSizing` must not add or remove children; the engine has already queued them. Change children outside the pass, and a state the size depends on through a typed slot (or `markLayoutPending()`), never by writing a member and hoping the next frame re-measures: without a mark the widget is skipped.

### React to pointer input and capture a drag

Return a reply from the `invokeOn…` override. The editor viewport captures the right button so a camera drag keeps its events when the pointer leaves the widget. From [`Editor.UI/Widget/Viewport/Viewport.cpp#L649`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI/Widget/Viewport/Viewport.cpp#L649):

```cpp
EventReply Viewport::invokeOnMouseButtonDown(ref<const MouseEvent> event_) {
	// Right button drives the camera rotation; capture keeps the drag on the viewport until the button is released.
	if (event_._button == 3u) {
		return EventReply { EventResponse::eConsumed }.withCapture();
	}
	return Widget::invokeOnMouseButtonDown(event_);
}
```

The capture ends on that button's release (also outside every window), on `.withRelease()`, when the capturer unmounts, or when a modal opens ([`Router.cpp#L67`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Router.cpp#L67)).

**Pitfall**: `handled()` does not stop the bubble; ancestors still see the event. Return `consumed()` when a parent must not react too (a click on a button inside a clickable row). Return `unhandled()` from a text field for Tab, or the router will not move focus ([`Focus.cpp#L218`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Focus.cpp#L218)).

### Make a panel a focus scope

A dock tab does this for you: `TabStack::addTab` puts the panel content into its own scope. From [`TabStack.cpp#L233`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Organism/Dock/TabStack.cpp#L233):

```cpp
auto scope = make_sptr<FocusScope>(FocusScopeKind::ePanel);
scope->setContent(content_);
```

Do the same for content outside the dock. Tab then wraps inside the scope ([`Focus.cpp#L130`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Focus.cpp#L130)):

```cpp
router.focus(window, i1);
key('\t');
EXPECT_EQ(window->getFocusTarget(), i2);
key('\t');
EXPECT_EQ(window->getFocusTarget(), i3);
key('\t');
EXPECT_EQ(window->getFocusTarget(), i1);
```

**Pitfall**: `Window::setContent` detaches the previous content. To wrap a widget that already is the window content, mount the scope first and then give it the content, as `mountPanel` does in [`Focus.cpp#L35`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Focus.cpp#L35). Setting the same content again is safe since [#252](https://github.com/Heliogrim/Heliogrim-Engine/issues/252) was fixed. Widgets that are hidden (`eVisible` unset) or disabled are skipped by Tab.

### Open a popup at a widget or the pointer

From [`Editor.UI/Widget/ContextMenuProvider.cpp#L74`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI/Widget/ContextMenuProvider.cpp#L74):

```cpp
_menu = WindowManager::get()->openPopup(
	window,
	service.buildContextMenu(*window, *this),
	PopupAnchor { .offset = event_._pointer, .size = math::vec2 {}, .side = PopupSide::eBelow, .align = PopupAlign::eStart },
	{},
	None,
	[this, self = weak_from_this()]() {
		if (not self.expired()) {
			_menu = None;
		}
	}
);
```

Pass the anchor widget as the fourth argument when the popup belongs to a field (`InputSelect` does); the popup then closes when that widget unmounts, and a second click on it closes the popup instead of opening it again. Close it yourself with `closePopup(handle)` or, from inside the popup content, `closePopupOf(widget)`.

**Pitfall**: `onClosed` can run after the opener is gone (shutdown, anchor unmounted); guard it with a weak self as above. Popups do not yet close when the OS window loses focus ([#251](https://github.com/Heliogrim/Heliogrim-Engine/issues/251)).

### Style a component with states

Give the widget a component style in a theme, with state layers, and let the router and `setStyleState` drive it. From [`Description.cpp#L46`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Description.cpp#L46) and [`#L215`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Description.cpp#L215), trimmed:

```cpp
theming::ComponentStyle field {};
field.paint.with<attr::PaintStyle::tint>(baseTint());

theming::StateLayer focus { .mask = StyleStates { InteractiveStateFlagBits::eFocus } };
focus.paint.with<attr::PaintStyle::tint>(focusTint());
theming::StateLayer invalid { .mask = StyleStates { InteractiveStateFlagBits::eInvalid } };
invalid.paint.with<attr::PaintStyle::borderRadius>(invalidRadius());
field.states.emplace_back(::hg::move(focus));
field.states.emplace_back(::hg::move(invalid));

theming::Theme theme {};
theme.addComponentStyle(uikit::UikitComponentNames::field, ::hg::move(field));

// ...
auto provider = make_sptr<uikit::ThemeProvider>();
provider->setChild(uikit::mount(uikit::desc::Surface {
	.minWidth = abs(50.F),
	.minHeight = abs(20.F),
	.ref = &field,
	.component = String { uikit::UikitComponentNames::field }
}));
provider->setProviderThemes(fieldTheme());

router.focus(window, field);
field->setStyleState(InteractiveStateFlagBits::eInvalid, true);
EXPECT_EQ(style.valueOf<attr::PaintStyle::tint>(), focusTint());
EXPECT_EQ(style.valueOf<attr::PaintStyle::borderRadius>(), invalidRadius());
```

The theme keeps the `StringView` you pass as the key, so a component name needs static storage; the names live in `UikitComponentNames` and, for the editor, `EditorUiComponentNames`.

**Pitfall**: a widget sees state layers only if it knows whose states to use:

| Atom | States it resolves with |
|---|---|
| `Surface` | Its own; also its parent's with `inheritStates`, or another widget's with `stateHost` (a plain pointer: the host must outlive the surface) |
| `Text`, `Image` | None by default. With `stateHost` (weak) set, their own and the host's |
| `Paint` | Never |

A hosted `Text` or `Image` is not told when the host's state changes; the host must call its `onStyleStatesChanged()`. `Button` does that for its content ([`Button.cpp#L80`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Exp/Button.cpp#L80)), the inputs for their value text. A `ComponentStyle` has rules for the box, paint, text and image sets only; flex slots are not themed, and of the containers only `Stack` takes box rules. `makeStateSurface(component)` builds the usual background: a surface that follows its parent.

### Write several slots and mark once

Open an `AttributeBatch` on the widget; marks are merged and applied when the outermost batch closes. From [`Invalidation.cpp#L281`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Invalidation.cpp#L281):

```cpp
{
	AttributeBatch batch { *box };
	box->getLayoutAttributes().update<attr::BoxLayout::minWidth>(
		ReflowUnit { .type = ReflowUnitType::eAbsolute, .value = 40.F }
	);
	box->getLayoutAttributes().update<attr::BoxLayout::padding>(Padding { 3.F });

	EXPECT_FALSE(box->state().isAnyPending());
}

EXPECT_TRUE(box->state().isLayoutPending());
```

**Pitfall**: the batch holds a plain reference; the widget must outlive it. A batch covers one widget only.

### Share a value with a subtree

Declare a cell context, provide it, read it where it is used. From [`Context.cpp#L16`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Context.cpp#L16) and [`#L74`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Test/Context.cpp#L74), trimmed:

```cpp
struct ThemeContext {
	Cell<int> accent;
	Cell<int> size;

	[[nodiscard]] auto cells() noexcept {
		return std::tie(accent, size);
	}
};

auto provider = make_sptr<ContextProvider<ThemeContext>>();
provider->setContent(reader);

auto& theme = reader->context<ThemeContext>().value();
EXPECT_EQ(theme.accent.read(*reader, ReflowPhase::ePaint), 0);

EXPECT_TRUE(theme.size.set(4));           // reader did not read size: not marked
EXPECT_FALSE(reader->state().isRenderPending());

EXPECT_TRUE(theme.accent.set(2));         // reader read accent for paint: marked
EXPECT_TRUE(reader->state().isRenderPending());
```

**Pitfall**: `read` records the reader and needs it owned by a `sptr`; do not read from a constructor. A static context (`isStatic = true`) is untracked: changing its fields marks nobody.

## Reference

Links point to the headers at `8b499b96d`. Fields, buttons, labels, dock, dialogs, notifications and tokens have their own table on [Editor components](editor-components.md#reference). Prefix: `https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/`.

| Type or function | What it does | Header |
|---|---|---|
| `Widget` | Base node: state, layout protocol, events, parent, contexts, marks | [`Engine.Reflow/Widget/Widget.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/Widget.hpp) |
| `WidgetState`, `WidgetStateFlagBits` | Focus, hover, press, visible, pending flags; render versions | [`Engine.Reflow/Widget/WidgetState.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/WidgetState.hpp) |
| `ReflowPhase`, `notifyAttributeChange`, `markPhases` | Phase mask of a slot and how it becomes a mark | [`Engine.Reflow/ReflowPhase.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/ReflowPhase.hpp) |
| `AttributeBatch` | Defers marks on one widget to scope exit | [`Engine.Reflow/Widget/AttributeBatch.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/AttributeBatch.hpp) |
| `ReflowEngine::tick`, `updateTickVersion`, `getGlobalRenderTick`, `revealArea` | Lays out one tree; global render tick | [`Engine.Reflow/ReflowEngine.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/ReflowEngine.hpp) |
| `ReflowState` | Per-pass state; `layoutCalls()`, `setRenderTick()` | [`Engine.Reflow/ReflowState.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/ReflowState.hpp) |
| `NamedAttribute`, `LayoutAttribute`, `StyleAttribute` | A named, phase-typed slot | [`Engine.Reflow.Attributes/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Attributes) |
| `attr::BoxLayout`, `attr::FlexLayout`, `attr::GridCell`, `attr::PaintStyle`, `attr::TextStyle`, `attr::ImageStyle`, `attr::TextData`, `attr::InputData` | Slot names | `Engine.Reflow.Attributes/{Layout,Style,Data}/Base/*.hpp` |
| `uikit::Atom<Data, Layout, Style>` | Flat `get<>`/`set<>` across the three sets | [`Engine.Reflow.Uikit/Atom/Atom.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Atom/Atom.hpp) |
| `uikit::Paint`, `Text`, `Image`, `BoxLayout`, `VerticalLayout`, `HorizontalLayout`, `UniformGridLayout` | Atoms and layouts | [`Engine.Reflow.Uikit/Atom/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Atom) |
| `uikit::Stack`, `VScrollBox`; the inputs | Molecules; see [Editor Components](editor-components.md) for the inputs | [`Engine.Reflow.Uikit/Molecule/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Molecule) |
| `uikit::TreeView`, `TreeItem` | Tree organism (one widget per item) | [`Engine.Reflow.Uikit/Organism/Tree/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Organism/Tree) |
| `uikit::Button`, `Card` | Experimental (`Exp/`) | [`Engine.Reflow.Uikit/Exp/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Exp) |
| `uikit::Desc`, `mount`, `find<T>` | Description tree and mount | [`Engine.Reflow.Uikit/Desc/Desc.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Desc/Desc.hpp) |
| `uikit::desc::Column`, `Label`, `Surface` | Description aggregates (`.name`, `.ref`, slots) | [`Engine.Reflow.Uikit/Desc/Components.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Desc/Components.hpp) |
| `uikit::Surface` | Paint styled by component style, states and instance rule | [`Engine.Reflow.Uikit/Desc/Surface.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Desc/Surface.hpp) |
| `uikit::ThemeProvider` | Provides themes to a subtree | [`Engine.Reflow.Uikit/Atom/ThemeProvider.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Uikit/Atom/ThemeProvider.hpp) |
| `theming::Theme` | Legacy per-class entries and component styles | [`Engine.Reflow.Theming/Theme.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Theming/Theme.hpp) |
| `theming::ComponentStyle`, `StateLayer`, `stateLayerOrder` | Component rules and state layers | [`Engine.Reflow.Theming/ComponentStyle.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Theming/ComponentStyle.hpp) |
| `theming::resolveStyle` | The cascade | [`Engine.Reflow.Theming/StyleCascade.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Theming/StyleCascade.hpp) |
| `InteractiveStateFlagBits`, `StyleStates` | Style state bits | [`Engine.Reflow.Theming/StyleStates.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow.Theming/StyleStates.hpp) |
| `Cell<T>`, `CellBase` | Context field with per-field readers | [`Engine.Reflow/Context/Cell.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Context/Cell.hpp) |
| `ContextProvider<Ctx_>` | Provides a context to its content | [`Engine.Reflow/Context/ContextProvider.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Context/ContextProvider.hpp) |
| `EventRouter`, `RouterObserver` | Hit path, routing, capture, focus, popups, modals; passive observers | [`Engine.Reflow/Event/EventRouter.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Event/EventRouter.hpp) |
| `EventReply`, `EventResponse`, `merge` | Handler result | [`Engine.Reflow/Event/EventReply.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Event/EventReply.hpp) |
| `FocusScope`, `FocusScopeKind`, `FocusScopeContext` | Focus boundary | [`Engine.Reflow/Widget/FocusScope.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/FocusScope.hpp) |
| `nearestScope`, `nextFocusable`, `FocusSnapshot` | Focus navigation | [`Engine.Reflow/Event/FocusNavigation.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Event/FocusNavigation.hpp) |
| `PopupAnchor`, `PopupSide`, `PopupAlign` | Popup placement | [`Engine.Reflow/Widget/Layer/PopupPlacement.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/Layer/PopupPlacement.hpp) |
| `Window`, `LayerBand`, `Host` | Window root, layer bands, layer host | [`Engine.Reflow/Window/Window.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Window/Window.hpp), [`LayerBand.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Window/LayerBand.hpp) |
| `WindowManager` | Singleton router; creates windows, feeds input | [`Engine.Reflow/Window/WindowManager.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Window/WindowManager.hpp) |
| `UiQueue` | Thread-safe `post` onto the UI tick, `addTicker` for per-frame work | [`Engine.Reflow/UiQueue.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/UiQueue.hpp) |
| `BindingScheduler` | Runs the [data bindings](#data-bindings) that are due | [`Engine.Reflow/Data/BindingScheduler.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8cef21c21e5d173df6d91dc138722d9859ecb189/src/Engine.Reflow/Data/BindingScheduler.hpp) |

There are no configuration options; sizes, colours and fonts come from themes (the editor's in `Editor.UI.Theme`, see [Read a theme token](editor-components.md#read-a-theme-token)).

## Performance

No benchmark exists at this commit. Recorded so far:

- W43.2 (Debug build, live editor, measured on the branch before merge): idle reflow tick about 1.1 ms before the change and 60 to 90 µs after, with 0 layout calls in idle frames ([work page](../../topics/vector-ui-uikit/work.md), W43.2 result). Not measured again since; W43.6, W43.7, W43.8 and W43.13 landed after it.
- Budget accepted by the owner: idle editor UI under 0.3 ms CPU per frame, no heap allocation per frame in steady state ([uikit design, Constraints](../../topics/vector-ui-uikit/uikit-design.md#constraints)).

What costs what today:

- **Every frame, whole tree**: the ticker walk visits every widget to call `shouldTick()`, even in clean subtrees. `BindingScheduler::tick()` runs the due [data bindings](#data-bindings) before the windows.
- **Per changed widget**: prefetch and compute on both axes for pending widgets and their pending ancestors; `applyLayout` for layout-pending widgets and moved children. A fixed-size `BoxLayout` keeps a change below it from re-measuring its ancestors.
- **Per style change**: `cascadeContextChange` runs the full cascade for the subtree (no resolve cache, a `shortcut:` in `StyleCascade.hpp`).
- **Drawing**: the UI render pass records the whole window every time it fills (see How it works); render versions do not cut this yet.
- **Hit testing**: one walk from the window per pointer event, depth of the tree times the children tested.

## How it works

Per frame, in task-graph order ([`ReflowFlowStage.cpp#L108`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8cef21c21e5d173df6d91dc138722d9859ecb189/src/Engine.Reflow.Schedule/ReflowFlowStage.cpp#L108): after `SceneUpdatePostPhysics` and `CorePipeline::Teardown`, before `RenderTick`; writes `WindowManager` and the ACS registry, reads `Timing`):

```hg-diagram
sequenceDiagram
    participant IT as InputTick stage
    participant WM as WindowManager (EventRouter)
    participant W as Widgets
    participant RF as ::Reflow::Tick stage
    participant RE as ReflowEngine
    participant RT as RenderTick (ReflowCapture)
    IT->>WM: Input::tick() emits button, move, wheel, key, text, drop
    WM->>W: hit path or focus path, tunnel, bubble
    W-->>WM: EventReply (merged, applied)
    W->>W: handlers write slots, marks climb the parents
    RF->>RF: UiQueue::drain(), updateTickVersion(), BindingScheduler::tick()
    loop every window
        RF->>RE: tick(state, window, client size)
        RE->>W: tickers, then prefetch, compute, applyLayout on pending widgets
    end
    RT->>W: Window::render(&records) for the UISceneModel window
    RT->>RT: fill UI inputs for the render graph v2 UI fragment
```

Key types and files:

- **Stage**: `ReflowFlowStage::staticDispatch` ([`ReflowFlowStage.cpp#L26`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8cef21c21e5d173df6d91dc138722d9859ecb189/src/Engine.Reflow.Schedule/ReflowFlowStage.cpp#L26)) drains the `UiQueue` (posted jobs, then tickers), bumps the global render tick, ticks the `BindingScheduler`, then calls `ReflowEngine::tick` for every window with a fresh `ReflowState` and the client size.
- **Input** is routed inside the input stage, not the reflow stage: `WindowManager::setup` subscribes to the input emitter and calls `route` per event ([`WindowManager.cpp#L49`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Window/WindowManager.cpp#L49)); keys go to the first live window in focus order. Handlers therefore run before layout in the same frame. On teardown it removes each listener and waits until no call of it is running (`emitter.remove`, `emitter.waitIdle`), so a late event never reaches a dead router.
- **Marks**: `Widget::markLayoutPending` and `markPaintPending` ([`Widget.cpp#L419`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/Widget.cpp#L419)).
- **Render versions**: `finalizeLayoutAndStates` stamps each laid-out or repainted widget with the tick; `updateRenderVersion` propagates a proxy version up and stops at the first ancestor that already has it ([`Widget.cpp#L494`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Widget/Widget.cpp#L494)). Moved widgets reveal their old rectangle through `cascadeRenderVersion`. When the u16 tick wraps to 0 every version is reset and the tree renders fully once.
- **Drawing**: `ReflowCapture::fill` finds the scene's `UISceneModel`, pushes the window scissor and calls `Window::render` on the whole window ([`UiInputs.cpp#L100`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Passes/Ui/UiInputs.cpp#L100)). Each render target keeps its own recording buffer, which is reset and reused ([PR #438](https://github.com/Heliogrim/Heliogrim-Engine/pull/438)). It does not consult render versions; `Widget::enumerateDistinctCapture` has no caller outside `Widget` at this commit. Since the legacy render graph was removed (PR #369, 2026-12-05) this is the only UI draw path; see [render graph](../render-graph/index.md).
- **Routing**: `EventRouter::hitPath` ([`EventRouter.cpp#L588`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Event/EventRouter.cpp#L588)) and the bubble loop ([`EventRouter.cpp#L1032`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Reflow/Event/EventRouter.cpp#L1032)). Tab and Escape are handled after the key bubble if nothing consumed the key.

## Debugging

- **Is anything laid out?** Read `ReflowState::layoutCalls()` around a tick; the tests do this. The stage has no stopwatch or profiler zone of its own at this commit.
- **Why is a widget not updating?** Check `state().isLayoutPending()` / `isRenderPending()` right after your write. False means the write did not mark: an equal value, a write through a data leaf (needs `markAsPending`), or a slot set before the widget was bound (a copied attribute set belongs to no widget until bound). For a bound slot see [Data bindings](#data-bindings).
- **Which widget is it?** `getTag()` prints the type and address; `getName()` returns the description name; `uikit::find<T>(root, name)` finds it.
- **Where did my click go?** `router.hitPath(window, point)` returns the path root first; `router.captured()` shows a pointer capture; `router.activeModal()` and `hasOpenPopup(window)` show what blocks input. A widget outside its parent's rectangle cannot be hit.
- **Where is focus?** `window->getFocusTarget()` and `getFocusPath()`; `nearestScope(widget)` and `FocusScope::remembered()`.
- **Who reads a context field?** `Cell::readers()` lists the recorded readers and their phases.
- **Common signs**: a panel that never re-lays out after a size change wrote a member, not a slot. A text or image that ignores hover has no `stateHost`, or its host does not forward the change (see the style recipe). A field squeezed to a line sits in a row lower than `editorTokens.size.fieldHostHeight`.

## Editor shell (W43.13)

Merged as [PR #444](https://github.com/Heliogrim/Heliogrim-Engine/pull/444) (2026-12-19), with the shell chrome from [PR #499](https://github.com/Heliogrim/Heliogrim-Engine/pull/499). `EditorShell` owns the dock layout, header bar, status footer, dialogs and the per-project layout file; `NotificationHost` shows toasts. Dock tabs can be moved, split, collapsed and closed. **Tear-out into a second window is implemented and tested, but switched off in the running editor** until the engine draws and routes input per window ([W43.15](../../topics/vector-ui-uikit/work.md#w4315-multi-window-scene-rendering-design-after-w4313)).

Use it: [add a dock panel](editor-components.md#add-a-dock-panel), [open a dialog](editor-components.md#open-a-dialog), [post a toast](editor-components.md#post-a-toast). How it works, the layout file and the keys: [the shell](editor-components.md#the-shell). The target is the [shell model](../../topics/vector-ui-uikit/uikit-design.md#shell-model-w435-2026-11-24).

## Editable fields (W43.8)

Merged as [PR #544](https://github.com/Heliogrim/Heliogrim-Engine/pull/544), [#548](https://github.com/Heliogrim/Heliogrim-Engine/pull/548), [#550](https://github.com/Heliogrim/Heliogrim-Engine/pull/550) and [#567](https://github.com/Heliogrim/Heliogrim-Engine/pull/567) (2026-12-25). `InputText`, `InputFloat` and `InputIntegral` have a caret, selection, clipboard, undo, IME composition, validation while typing, step and scrub, mixed values and a default with reset; `FieldLabel` shows the changed dot and the reset button.

Use them: [build a form row](editor-components.md#build-a-form-row-with-a-number-field-and-validation). Rules for commit, cancel, validation, scrub and mixed values: [fields](editor-components.md#fields).

## Form controls

First checked by reading commit `9524cd568`, before the merge; the parts, keyboard use and the read-only rule of the properties panel were checked again at `704f0b051` (`master`). `InputBase` has a read-only state next to disabled, and a message that says why the last commit was rejected. New parts are `FieldRow`, bindable segment, checkbox and switch inputs, a dropdown, a unit field and a code link. Editor menus and `InputSelect` can be used by keyboard. In the properties panel, a field without `write` is read-only.

Rules and types: [form controls](editor-components.md#form-controls).

## Data bindings

Merged as [PR #598](https://github.com/Heliogrim/Heliogrim-Engine/pull/598) (sources, pipes, inputs), [#599](https://github.com/Heliogrim/Heliogrim-Engine/pull/599) (keyed lists, `settleEdit`, properties panel) and [#600](https://github.com/Heliogrim/Heliogrim-Engine/pull/600) (`watch`, scene hierarchy), 2026-12-27.

A **source** delivers a value, or no value. A **binding** connects a source to one named slot of one widget. The `BindingScheduler` runs the bindings. The code is in `Engine.Reflow/Data/`. Each type has its own header.

| Source or pipe | What it does |
|---|---|
| `poll(fn, rate)` | Calls `fn` for each read. `fn` returns `T`, `ref<const T>` or `Opt<T>` (`None` = no value). The rate is optional |
| `Signal<T>` | Holds a value. `source()` gives a source that is not polled. `set` marks the bindings due only if the value differs |
| `computed(fn, sources...)` | Calls `fn` again only when an input differs. No value unless every input has one |
| `map(fn)`, `combine(other, fn)` | `computed` as a pipe, with one or two inputs |
| `filter(predicate)` | Keeps the last value that passed |
| `distinct(equal)` | Keeps the old value while `equal` says the new one is the same |
| `format("{} %")` | Makes a `String` from one `{}` argument |

Pipes are applied with `|`. A source with several inputs is polled as fast as its fastest polled input. A source fed only by signals is not polled.

`bindSlot<Name>(widget, source)` binds a slot. The source type must be the slot type. A second call for the same slot replaces the binding.

```cpp
// A polled source (the properties panel uses bindField, see below)
bindSlot<attr::InputData::value>(
	*inputPosX,
	poll<f64>(
		[root]() { return root->getUniverseLocation().into().x; }
	)
);

// A signal and a pipe (illustration, not compiled)
auto count = Signal<int> { 0 };
bindSlot<attr::TextData::text>(*label, count.source() | format("{} items"));
count.set(3);
```

**Scheduler**

- There is one for the whole UI. The `::Reflow::Tick` stage ticks it after `UiQueue::drain()` and before the windows.
- A binding runs only while its widget is in a window that has the scheduler. `WindowManager::requestWindow` sets it.
- A new or newly mounted binding reads at the next tick. Later polls are spread over the frames.
- Default rates: 30 Hz for `attr::InputData::value`, 4 Hz for every other slot. `poll` can set `eFrame`, `eHz30`, `eHz4` or `eHz1`.
- A binding does not run while its widget or an ancestor is hidden. A due mark is kept until the widget is visible. A minimised window does not count as hidden.
- An equal value marks nothing.
- A field with an open edit (changed or rejected text, IME composition, scrub) does not read its value. It reads after the commit or Escape.

**Missing values** (`None`, a `filter` that nothing has passed yet, a `computed` without an input)

- The slot is not written. By default the widget keeps the last value.
- An input empties and disables its field until the value returns. `InputSelect` also closes its menu. `InputToggle` shows neither state and is disabled.
- `uikit::Text` clears its text.

**Pitfalls**

- Call `Signal::set` only from code that is serialised with the flow stage. Other threads post through `UiQueue`.
- A source must not throw. The scheduler does not catch it.
- Sources keep values between reads, so value types must own their data. `Signal`, `computed`, `filter` and `distinct` reject views at compile time. `poll` does not check this.
- A malformed format string is not found at compile time. It panics when the source is read.
- What `fn` captures must live as long as the binding.

**Keyed lists**

`listOf(source, keyOf)` (`Data/KeyedList.hpp`) turns a `Source<Vector<Item>>` into a `ListSource`. `bindChildren(host, list, make)` (`Engine.Reflow.Uikit/Data/ListBinding.hpp`) fills a `VerticalLayout` from it. `make` runs once per key. A row whose key stays keeps its widget and gets a changed item through its `Signal`. Keys must be unique, items must have `==`, and `make` must not refresh the list source. `makeForEach` and `makeShow` (`Engine.Reflow.Uikit/Data/`, on branch `feat/property-sections`, not pushed yet) do this on a node of their own and settle leaving rows, see [editor components](editor-components.md#rows-that-depend-on-a-value-or-a-list).

```cpp
// Illustration, not compiled. Slot has an id, a String name and operator==
auto slots = Signal<Vector<Slot>> { Vector<Slot> {} };
uikit::bindChildren(
	*column,
	listOf(slots.source(), [](ref<const Slot> slot_) { return slot_.id; }),
	[](ref<const u32>, ref<const sptr<Signal<Slot>>> slot_) -> sptr<Widget> {
		auto label = make_sptr<uikit::Text>();
		bindSlot<attr::TextData::text>(*label, slot_->source() | map([](ref<const Slot> item_) -> String { return item_.name; }));
		return label;
	}
);
```

**Settling open edits**

`Widget::settleEdit` ends an open edit before a field shows another object. A text or number field commits as if it lost the focus, drops text that is still rejected and forgets its undo history; focus stays. A number field also cancels a running scrub. `InputSelect` closes its menu. `settleEdits(root)` does this for `root` and every widget below it, hidden and collapsed parts included.

**Properties panel**

Each field is bound with `bindField<Subject>(input, target, read, write)` (`Editor.UI.Service/Property/PropertyFields.hpp`). The `PropertyTarget` holds the key of an actor or component. Without `write` the field is read-only. Every write goes through `PropertyTarget::edit`, which refuses it if the subject is gone or is no longer the one the shown value was read from.

A selection change does not rebuild the panel. `PropertyModel::changeSubject` calls `settleEdits` on the panel and then sets the new key. The sections are a keyed list: those both subjects have stay, others appear or go away. An actor also shows the sections of its components.

- The sections follow at the next tick and the values one tick later. For that frame a kept field can show the old value; an edit is refused.
- When a component is removed, later sections of the same type move up by one. An open edit there is lost, and a running scrub leaves its last live value in the old component.
- An asset renamed while it is shown keeps its old name in the field until the object is selected again.

**Running a function on a change**

`watch(widget, name, source, fn)` (`Data/WatchBinding.hpp`) calls `fn` with the first value and with every value that differs. It writes no slot. No value means no call. `name` shares the namespace of the slot names of that widget; a second `watch` with the same name replaces the first. Like every binding it does not run while the widget is hidden. The properties panel uses it to follow the selection.

**Scene hierarchy**

`EditorUiModel::scene.selected` is a `Signal` with the key of an actor or component, `scene.instance` is a `Signal` with the shown scene. `Editor.UI.Rx` is gone.

The panel is one keyed list of its visible rows. It reads the scene 4 times a second, and at the next tick after the selection, the scene or an expansion changed. It reads only while no editor action has claimed the level: `ActionManager::tryRead(key, fn)` does not wait and returns `false` if the claim is taken. The list then keeps its last rows, including the old highlight.

- Members of streamed cells are not listed.
- A task that adds or removes actors without the claim of an editor action is not covered.
- `scene.instance` holds a raw pointer. Code that switches the scene must set `instance` and `selected` before the old universe is destroyed.

## Limits and known issues

- **Description tree**: only `Column`, `Label` and `Surface`; no `ForEach`, `Show`, `.key`, variants, named tokens or per-component schema (W43.10; `ForEach` and `Show` come with the new properties panel, [#631](https://github.com/Heliogrim/Heliogrim-Engine/issues/631)). The fields, buttons and shell are built imperatively, not from descriptions.
- **Drawing**: whole-window recording every fill; paint caching per repaint boundary and compose wait for the canvas (W42.2).
- **Layout boundaries**: only a fixed `BoxLayout`; the ticker walk is O(n) every frame.
- **Input**: hit testing ignores clip rectangles and has no transforms; only drop is routed for drag and drop (no drag source, enter, over or leave: W43.9); touch events are not routed; text fields have no drag-select or double-click word select ([#539](https://github.com/Heliogrim/Heliogrim-Engine/issues/539)).
- **Popups** do not close when the OS window loses focus ([#251](https://github.com/Heliogrim/Heliogrim-Engine/issues/251)).
- **Shell and components**: see [the limits of the sub-page](editor-components.md#limits-and-known-issues). The header bar is the title bar of the main window (merged 2026-12-26, PR [#595](https://github.com/Heliogrim/Heliogrim-Engine/pull/595)); torn-out windows keep the native bar.
- **Lists**: no virtualiser (W43.12). The wheel scrolls a `VScrollBox` 32 px per notch ([#204](https://github.com/Heliogrim/Heliogrim-Engine/issues/204) is fixed).
- **Accessibility**: no semantic tree (W43.4).
- **In-game UI**: one `UISceneModel` per scene, no world panels or texture mode.

Open chunks are on the [uikit work page](../../topics/vector-ui-uikit/work.md).

## Changing it

- **Tests**: `Engine.Reflow.Test` (`src/Engine.Reflow.Test`, 640 `TEST`, `TEST_F` and `TEST_P` definitions at this commit): `Invalidation`, `IncrementalLayout`, `RenderVersion`, `Flex` for the engine; `Router`, `Focus`, `Popup`, `PopupPlacement`, `Modal`, `LayerBand`, `EventReply`, `Window` for routing; `FlatAttributes`, `StyleCascade`, `StyleState`, `Context`, `Description` for authoring; `UiQueue` for posted jobs; `Source` for sources and pipes; `Binding` for bindings and the scheduler. The component tests are listed on [Editor components](editor-components.md#changing-it). `TreeFixture` lays out without a window; `RouterFixture` adds a 320x240 window with `a > b > c` probes that log every routed event. `Editor.UI.Test` covers editor widgets (`PanelFocus.cpp` for panel scopes and menus).
- **Start here**: layout and marks in `ReflowEngine.cpp` and `Widget.cpp`; routing in `EventRouter.cpp`; the cascade in `StyleCascade.hpp` and each atom's `cascadeContextChange`.
- **What else breaks**: `Editor.UI*` builds every panel on these types; `Engine.Graphics.Render.Passes/Ui` reads the window through `Window::render`; the input stage writes into the router. The [input v2 design](../../topics/input/input-v2-design.md) plans shortcut scopes on top of the router without changing its API; check it before changing key routing.
- **Intent**: before adding a feature, read the matching section of the [uikit design](../../topics/vector-ui-uikit/uikit-design.md); it is the accepted target, this page is the as-built state.
