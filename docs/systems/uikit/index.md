# Uikit

**Status**: implemented for the runtime core (incremental layout, phase-typed invalidation), routing and focus, and the authoring core (flat named slots, style cascade, contexts). The description tree is experimental: three components, no keys, no `ForEach`/`Show`. Data bindings, virtualisation, animation and the canvas do not exist yet (see [Limits](#limits-and-known-issues)).
**Verified against**: engine commit [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) (`master`), 2026-12-05. Snippets are copied from `src/Engine.Reflow.Test/*` and editor call sites at that commit; each names its source. Nothing was built or run for this page.
**Modules** (see the [module map](../../architecture/modules.md)): `Engine.Reflow` (widget base, engine, router, focus, windows, layers, contexts), `Engine.Reflow.Attributes` (named slots, phases), `Engine.Reflow.Theming` (themes, component styles, cascade), `Engine.Reflow.Uikit` (atoms, layouts, inputs, tree view, descriptions), `Engine.Reflow.Schedule` (the `::Reflow::Tick` stage), `Engine.Reflow.Components` (`UIComponent`). Drawing: `ReflowCapture` in `Engine.Graphics.Render.Passes/Ui`.
**Related**: [uikit design](../../topics/vector-ui-uikit/uikit-design.md) (the intent and the shell model; where this page and the design differ, this page describes the code and the design describes the target), [uikit work](../../topics/vector-ui-uikit/work.md) (W43.2, W43.6, W43.7 built what is here), [vector UI and uikit topic](../../topics/vector-ui-uikit/index.md), [input v2 design](../../topics/input/input-v2-design.md) (how keys reach the router and the planned shortcut scopes), [engine loop exploration](../../topics/engine-loop/engine-loop-exploration.md) (where `::Reflow::Tick` sits). Editor screens and their look are the separate [editor UI](../../topics/editor-ui/index.md) topic.

## Overview

Uikit is the editor's retained-mode UI runtime. You build a tree of widgets once, put it into a `Window`, and the runtime keeps it laid out, routes input to it and records it for drawing. Changing a widget's attribute marks only the phase that attribute affects (layout or paint); a frame in which nothing changed lays out no widget.

Use it for:

- editor panels, inputs, popups and modal dialogs;
- any UI that lives in an engine window and takes mouse and keyboard input.

Do not use it (yet) for:

- in-game HUDs or UI on planes in the world: there are no world panels, and a scene holds one `UISceneModel`;
- long lists: there is no virtualiser, `TreeView` builds one widget per item;
- animated UI: there are no transforms, timelines or layout transitions;
- data that changes often: there are no bindings. `DataWatcher` polls attached data attributes every frame, and other writes mark by hand.

```hg-diagram
flowchart LR
    IN["Engine.Input<br/>(InputTick stage)"] -->|"button, move, wheel,<br/>key, drop events"| WM["WindowManager<br/>= EventRouter"]
    WM -->|"tunnel and bubble,<br/>EventReply"| TREE["Widget tree per Window<br/>(atoms, layouts, inputs)"]
    ED["Editor.UI, Editor.UI.Panel,<br/>Editor.UI.View"] -->|"build, set&lt;attr&gt;,<br/>openPopup, openModal"| TREE
    TREE -->|"pending flags"| RE["ReflowEngine::tick<br/>(::Reflow::Tick stage)"]
    RE -->|"layout state,<br/>render versions"| TREE
    TREE -->|"Window::render"| RC["ReflowCapture<br/>(Graphics.Render.Passes/Ui)"]
    RC --> GPU["render graph v2<br/>UI fragment"]
```

## Quick start

Build a tree from a description, then lay it out. Trimmed from [`Engine.Reflow.Test/Description.cpp#L96`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Description.cpp#L96):

```cpp
const auto root = uikit::mount(
	uikit::desc::Column { .padding = Padding { 4.F } }(
		uikit::desc::Label { .text = String { "a" } },
		uikit::desc::Surface { .minHeight = abs(20.F) }
	)
);

const auto column = std::dynamic_pointer_cast<uikit::VerticalLayout>(root);
EXPECT_EQ(column->get<attr::BoxLayout::padding>(), Padding { 4.F });
```

(`abs` is a test helper returning `ReflowUnit { ReflowUnitType::eAbsolute, value_ }`.) The same tree built imperatively, from [`Description.cpp#L54`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Description.cpp#L54), trimmed:

```cpp
auto label = make_sptr<uikit::Text>();
label->set<attr::BoxLayout::minHeight>(abs(12.F));
label->set<attr::TextData::text>(String { "a" });

auto column = make_sptr<uikit::VerticalLayout>();
column->set<attr::BoxLayout::padding>(Padding { 4.F });
column->set<attr::FlexLayout::colGap>(2.F);
column->addChild(label);
```

Lay a tree out without a window, as the test fixture does ([`TreeFixture.hpp#L68`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/TreeFixture.hpp#L68)):

```cpp
engine::reflow::LayoutContext ctx { .localOffset = math::vec2 { 0.F }, .localSize = math::vec2 { 320.F, 240.F }, .localScale = 1.F };
engine::reflow::ReflowState state;

void tick(const sptr<engine::reflow::Widget> root_) {
	engine::reflow::ReflowEngine::tick(state, root_, clone(ctx));
}
```

To get input as well, put the tree into a `Window` and register the window on a router ([`RouterFixture.hpp#L158`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/RouterFixture.hpp#L158)):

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

`markLayoutPending` marks the parent chain with `eLayoutPending` (the widget's size may have changed, so its parent must re-run) until it leaves the first **layout boundary**, above which only `eSubtreePending` is set. At this commit the only boundary is a `uikit::BoxLayout` whose min and max are equal absolute units on both axes ([`BoxLayout.cpp#L216`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Atom/Layout/BoxLayout.cpp#L216)). `markPaintPending` sets only `eSubtreePending` on the ancestors.

From [`FlatAttributes.cpp#L50`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/FlatAttributes.cpp#L50):

```cpp
EXPECT_TRUE(leaf->set<attr::PaintStyle::tint>(engine::color { 0.F, 1.F, 0.F, 1.F }));
EXPECT_TRUE(leaf->state().isRenderPending());
EXPECT_FALSE(leaf->state().isLayoutPending());

EXPECT_TRUE(leaf->set<attr::BoxLayout::padding>(Padding { 9.F }));
EXPECT_TRUE(leaf->state().isLayoutPending());
```

Two write paths do not go through the owner link and still need a hand mark: writes through a data attribute leaf (`get<>().update()`) and `DataWatcher` (the `shortcut:` in [`AttributeOwnerLink.hpp#L10`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Attributes/AttributeOwnerLink.hpp#L10)). `markAsPending(layout, render)` is the legacy hand mark.

### The layout pass

`ReflowEngine::tick(state, root, ctx)` runs once per window per frame ([`ReflowEngine.cpp#L66`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/ReflowEngine.cpp#L66)):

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

`ReflowState::layoutCalls()` counts prefetch, compute and apply calls; the tests assert it does not grow on an unchanged frame ([`IncrementalLayout.cpp#L142`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/IncrementalLayout.cpp#L142)). A mark raised inside `applyLayout` survives to the next tick, because the flags are cleared before `applyLayout` runs.

### Input routing and replies

The router (`EventRouter`, which `WindowManager` derives from) builds a **hit path** from the window down: the topmost hit-testable layer band first, then the content, at each level the last visible child whose layout rectangle contains the point. Pointer button and key events **tunnel** (`invokeOnPreviewMouseButtonDown`, `invokeOnPreviewKeyDown`, root first) and then **bubble** (`invokeOnMouseButtonDown`, `invokeOnKeyDown`, target first). Wheel and drop events only bubble. Keys follow the window's focus path instead of the hit path.

Each handler returns an `EventReply`:

| Reply | Effect |
|---|---|
| `EventReply::unhandled()` | Keep routing |
| `EventReply::handled()` | Keep routing; the result counts as handled |
| `EventReply::consumed()` | Stop the tunnel or bubble here |
| `.withCapture()` | Pointer events go to this widget until released, across windows |
| `.withRelease()` | End the capture |
| `.withFocus(widget)` | Move the focus after routing |

Replies along the path are merged (`merge`): the strongest response wins, capture and release flags accumulate. The router applies them; handlers do not touch routing state. From [`Router.cpp#L17`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Router.cpp#L17):

```cpp
TEST_F(RouterFixture, TunnelThenBubble) {
	mouse(5, 5, true);
	EXPECT_EQ(log, (Log { "preview-down:a", "preview-down:b", "preview-down:c", "down:c", "down:b", "down:a" }));
}
```

Hover, press and focus are set by the router on every widget of the path (`state().isHover()`, `isPressed()`, `isFocus()`); presses are tracked per mouse button.

### Focus, scopes, layers, popups and modals

- **Focus** is a path from the window to one target (`Window::getFocusPath`, `getFocusTarget`). Every widget on the path has `eFocus` set. Only widgets whose `isFocusable()` returns true take focus from a click or Tab; the default is false. Inputs return `isEnabled()`.
- **Focus scopes**: a `FocusScope` (kinds `eWindow`, `ePanel`, `ePopup`, `eDialog`) wraps one child, is transparent to layout, remembers its last focused descendant and bounds Tab order. Tab and Shift+Tab cycle visible focusable widgets in depth-first order inside the nearest scope and wrap. A click on a non-focusable widget focuses the scope's remembered widget. `nearestScope(widget)` resolves through the `FocusScopeContext`.
- **Layer bands** per window, bottom to top: `eContent`, `eDockOverlay`, `ePopup`, `eDialog`, `eNotification`, `eDragPreview`, `eTooltip`. Higher bands are hit first; drag preview and tooltip are never hit-tested. `Window::requestLayer(band, host)` adds one.
- **Popups**: `openPopup(window, content, anchor, anchorWidget, parent, onClosed)` places the content at a `PopupAnchor` in the popup band, flipping and shifting to stay inside the window, opens a popup focus scope and moves focus in. Outside clicks (consumed, the release does not click below), Escape, or an unmounted anchor widget close it; closing restores the focus snapshot. Nested popups chain through `parent`.
- **Modals**: `openModal(window, content, onClosed)` centres the content in the dialog band, blocks pointer input on every other window and on bands below it (the notification band stays live), traps Tab, and queues further modals in order unless opened from inside the active one, which nests.

### Attribute sets and the style cascade

A widget's style values are resolved, not copied by hand. `theming::resolveStyle` writes, in this order, last wins ([`StyleCascade.hpp#L51`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Theming/StyleCascade.hpp#L51)):

1. the value stored on the widget;
2. the legacy class-name theme entry (the slots each atom copied before W43.7), matched by the first static class name such as `"[Paint]"`;
3. the `ComponentStyle` base rule of the first class name that has one;
4. every `StateLayer` whose mask is fully set in the widget's `styleStates()`, sorted by precedence (low to high: selected, hover, focus, press, drag, invalid, disable; more bits later), so `selected|hover` and focused-and-invalid combine;
5. the instance rule.

Each slot is written once and only if it changed, so a resolve that yields the same values marks nothing. Themes come from the nearest `uikit::ThemeProvider`; a nested provider's theme wins over its parent's for the same class name. Resolution runs on `cascadeContextChange`, not every frame. `uikit::Surface` resolves from its `component` string and `instance` rule only and ignores legacy class themes.

Style states: focus, hover and press come from the router; disable, drag, selected and invalid are stored with `setStyleState`. `onStyleStatesChanged()` fires once per real change.

### Contexts

A context is a typed value a subtree reads from its nearest provider. `ContextProvider<Ctx_>` provides a `Ctx_`; `widget->context<Ctx_>()` returns `Opt<ref<Ctx_>>`. The provider is resolved once and cached per widget (weakly), and re-resolved after the widget moves or the provider dies.

- A **cell context** is a struct of `Cell<T>` fields with a `cells()` function returning `std::tie(...)`. `cell.read(widget, phases)` subscribes that widget to that field only; `cell.set(value)` marks the recorded readers with their phases when the value changed. `peek()` reads without subscribing.
- A **static context** declares `static constexpr bool isStatic = true` and plain fields; reads are untracked. `FocusScopeContext` and the editor's `ContextMenuScope` are static.

Any `CompoundWidget` can provide a context by overriding `providedContext(type_id)`, as `FocusScope` and `ContextMenuProvider` do.

## Recipes

### Make a custom leaf widget

Derive from an atom and override the protocol calls you need; call the base for the rest. From [`IncrementalLayout.cpp#L19`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/IncrementalLayout.cpp#L19), a paint that reports a wrapping text size:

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

To make it take focus, override `isFocusable()`; to animate or poll, override `shouldTick()` and `tick()` ([`TreeFixture.hpp#L31`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/TreeFixture.hpp#L31)).

**Pitfall**: `computeSizing` must not add or remove children; the engine has already queued them. Change children outside the pass, and a state the size depends on through a typed slot (or `markLayoutPending()`), never by writing a member and hoping the next frame re-measures: without a mark the widget is skipped.

### React to pointer input and capture a drag

Return a reply from the `invokeOn…` override. The editor viewport captures the right button so a camera drag keeps its events when the pointer leaves the widget. From [`Editor.UI/Widget/Viewport/Viewport.cpp#L649`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.UI/Widget/Viewport/Viewport.cpp#L649):

```cpp
EventReply Viewport::invokeOnMouseButtonDown(ref<const MouseEvent> event_) {
	// Right button drives the camera rotation; capture keeps the drag on the viewport until the button is released.
	if (event_._button == 3u) {
		return EventReply { EventResponse::eConsumed }.withCapture();
	}
	return Widget::invokeOnMouseButtonDown(event_);
}
```

The capture ends on that button's release (also outside every window), on `.withRelease()`, when the capturer unmounts, or when a modal opens ([`Router.cpp#L67`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Router.cpp#L67)).

**Pitfall**: `handled()` does not stop the bubble; ancestors still see the event. Return `consumed()` when a parent must not react too (a click on a button inside a clickable row). Return `unhandled()` from a text field for Tab, or the router will not move focus ([`Focus.cpp#L187`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Focus.cpp#L187)).

### Make a panel a focus scope

Wrap the panel content in a `FocusScope` so Tab cycles inside it and a click on empty space returns to the last focused field. From [`Editor.UI.View/Scene/SceneEditorView.cpp#L14`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.UI.View/Scene/SceneEditorView.cpp#L14):

```cpp
[[nodiscard]] static sptr<FocusScope> makePanelScope(sptr<Widget> card_) {
	auto scope = make_sptr<FocusScope>(FocusScopeKind::ePanel);
	scope->setContent(::hg::move(card_));
	return scope;
}
```

Tab then wraps inside the scope ([`Focus.cpp#L99`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Focus.cpp#L99)):

```cpp
router.focus(window, i1);
key('\t');
EXPECT_EQ(window->getFocusTarget(), i2);
key('\t');
EXPECT_EQ(window->getFocusTarget(), i3);
key('\t');
EXPECT_EQ(window->getFocusTarget(), i1);
```

**Pitfall**: `Window::setContent` detaches the previous content ([#252](https://github.com/Heliogrim/Heliogrim-Engine/issues/252)). To wrap a widget that already is the window content, mount the scope first and then give it the content, as `mountPanel` does in [`Focus.cpp#L33`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Focus.cpp#L33). Widgets that are hidden (`eVisible` unset) or disabled are skipped by Tab.

### Open a popup at a widget or the pointer

From [`Editor.UI/Widget/ContextMenuProvider.cpp#L74`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Editor.UI/Widget/ContextMenuProvider.cpp#L74):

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

Pass the anchor widget as the fourth argument when the popup belongs to a field (`InputSelect` does); the popup then closes when that widget unmounts. Close it yourself with `closePopup(handle)` or, from inside the popup content, `closePopupOf(widget)`.

**Pitfall**: `onClosed` can run after the opener is gone (shutdown, anchor unmounted); guard it with a weak self as above. Popups do not yet close when the OS window loses focus ([#251](https://github.com/Heliogrim/Heliogrim-Engine/issues/251)).

### Style a component with states

Give the widget a component style in a theme, with state layers, and let the router and `setStyleState` drive it. From [`Description.cpp#L28`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Description.cpp#L28) and [`#L130`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Description.cpp#L130), trimmed:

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
theme.addComponentStyle("field"sv, ::hg::move(field));

// ...
auto provider = make_sptr<uikit::ThemeProvider>();
provider->setChild(uikit::mount(uikit::desc::Surface { .minWidth = abs(50.F), .minHeight = abs(20.F), .ref = &field, .component = "field" }));
provider->setProviderThemes(fieldTheme());

router.focus(window, field);
field->setStyleState(InteractiveStateFlagBits::eInvalid, true);
EXPECT_EQ(style.valueOf<attr::PaintStyle::tint>(), focusTint());
EXPECT_EQ(style.valueOf<attr::PaintStyle::borderRadius>(), invalidRadius());
```

**Pitfall**: only `uikit::Surface` restyles itself when its states change (it overrides `onStyleStatesChanged`). Other atoms (`Paint`, `Text`, `Image`) resolve with an empty state set on `cascadeContextChange` and never see state layers; for a stateful look use a `Surface` or override `onStyleStatesChanged` the same way ([`Surface.cpp#L22`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Desc/Surface.cpp#L22)). A `ComponentStyle` has rules for the box, paint, text and image sets only; flex slots are not themed.

### Write several slots and mark once

Open an `AttributeBatch` on the widget; marks are merged and applied when the outermost batch closes. From [`Invalidation.cpp#L281`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Invalidation.cpp#L281):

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

Declare a cell context, provide it, read it where it is used. From [`Context.cpp#L16`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Context.cpp#L16) and [`#L74`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Test/Context.cpp#L74), trimmed:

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

Links point to the headers at `f4ed2f8db`. Prefix: `https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/`.

| Type or function | What it does | Header |
|---|---|---|
| `Widget` | Base node: state, layout protocol, events, parent, contexts, marks | [`Engine.Reflow/Widget/Widget.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Widget/Widget.hpp) |
| `WidgetState`, `WidgetStateFlagBits` | Focus, hover, press, visible, pending flags; render versions | [`Engine.Reflow/Widget/WidgetState.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Widget/WidgetState.hpp) |
| `ReflowPhase`, `notifyAttributeChange`, `markPhases` | Phase mask of a slot and how it becomes a mark | [`Engine.Reflow/ReflowPhase.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/ReflowPhase.hpp) |
| `AttributeBatch` | Defers marks on one widget to scope exit | [`Engine.Reflow/Widget/AttributeBatch.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Widget/AttributeBatch.hpp) |
| `ReflowEngine::tick`, `updateTickVersion`, `getGlobalRenderTick`, `revealArea` | Lays out one tree; global render tick | [`Engine.Reflow/ReflowEngine.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/ReflowEngine.hpp) |
| `ReflowState` | Per-pass state; `layoutCalls()`, `setRenderTick()` | [`Engine.Reflow/ReflowState.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/ReflowState.hpp) |
| `NamedAttribute`, `LayoutAttribute`, `StyleAttribute` | A named, phase-typed slot | [`Engine.Reflow.Attributes/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Attributes) |
| `attr::BoxLayout`, `attr::FlexLayout`, `attr::GridCell`, `attr::PaintStyle`, `attr::TextStyle`, `attr::ImageStyle`, `attr::TextData`, `attr::InputData` | Slot names | `Engine.Reflow.Attributes/{Layout,Style,Data}/Base/*.hpp` |
| `uikit::Atom<Data, Layout, Style>` | Flat `get<>`/`set<>` across the three sets | [`Engine.Reflow.Uikit/Atom/Atom.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Atom/Atom.hpp) |
| `uikit::Paint`, `Text`, `Image`, `BoxLayout`, `VerticalLayout`, `HorizontalLayout`, `UniformGridLayout` | Atoms and layouts | [`Engine.Reflow.Uikit/Atom/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Atom) |
| `uikit::Stack`, `VScrollBox`; `InputText`, `InputFloat`, `InputIntegral`, `InputToggle`, `InputVec` | Molecules | [`Engine.Reflow.Uikit/Molecule/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Molecule) |
| `uikit::TreeView`, `TreeItem` | Tree organism (one widget per item) | [`Engine.Reflow.Uikit/Organism/Tree/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Organism/Tree) |
| `uikit::Button`, `Card` | Experimental (`Exp/`) | [`Engine.Reflow.Uikit/Exp/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Exp) |
| `uikit::Desc`, `mount`, `find<T>` | Description tree and mount | [`Engine.Reflow.Uikit/Desc/Desc.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Desc/Desc.hpp) |
| `uikit::desc::Column`, `Label`, `Surface` | Description aggregates (`.name`, `.ref`, slots) | [`Engine.Reflow.Uikit/Desc/Components.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Desc/Components.hpp) |
| `uikit::Surface` | Paint styled by component style, states and instance rule | [`Engine.Reflow.Uikit/Desc/Surface.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Desc/Surface.hpp) |
| `uikit::ThemeProvider` | Provides themes to a subtree | [`Engine.Reflow.Uikit/Atom/ThemeProvider.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Uikit/Atom/ThemeProvider.hpp) |
| `theming::Theme` | Legacy per-class entries and component styles | [`Engine.Reflow.Theming/Theme.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Theming/Theme.hpp) |
| `theming::ComponentStyle`, `StateLayer`, `stateLayerOrder` | Component rules and state layers | [`Engine.Reflow.Theming/ComponentStyle.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Theming/ComponentStyle.hpp) |
| `theming::resolveStyle` | The cascade | [`Engine.Reflow.Theming/StyleCascade.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Theming/StyleCascade.hpp) |
| `InteractiveStateFlagBits`, `StyleStates` | Style state bits | [`Engine.Reflow.Theming/StyleStates.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Theming/StyleStates.hpp) |
| `Cell<T>`, `CellBase` | Context field with per-field readers | [`Engine.Reflow/Context/Cell.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Context/Cell.hpp) |
| `ContextProvider<Ctx_>` | Provides a context to its content | [`Engine.Reflow/Context/ContextProvider.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Context/ContextProvider.hpp) |
| `EventRouter` | Hit path, routing, capture, focus, popups, modals | [`Engine.Reflow/Event/EventRouter.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Event/EventRouter.hpp) |
| `EventReply`, `EventResponse`, `merge` | Handler result | [`Engine.Reflow/Event/EventReply.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Event/EventReply.hpp) |
| `FocusScope`, `FocusScopeKind`, `FocusScopeContext` | Focus boundary | [`Engine.Reflow/Widget/FocusScope.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Widget/FocusScope.hpp) |
| `nearestScope`, `nextFocusable`, `FocusSnapshot` | Focus navigation | [`Engine.Reflow/Event/FocusNavigation.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Event/FocusNavigation.hpp) |
| `PopupAnchor`, `PopupSide`, `PopupAlign` | Popup placement | [`Engine.Reflow/Widget/Layer/PopupPlacement.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Widget/Layer/PopupPlacement.hpp) |
| `Window`, `LayerBand`, `Host` | Window root, layer bands, layer host | [`Engine.Reflow/Window/Window.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Window/Window.hpp), [`LayerBand.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Window/LayerBand.hpp) |
| `WindowManager` | Singleton router; creates windows, feeds input | [`Engine.Reflow/Window/WindowManager.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Window/WindowManager.hpp) |
| `DataWatcher` | Per-frame polling of attached data attributes | [`Engine.Reflow/DataWatcher.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/DataWatcher.hpp) |

There are no configuration options; sizes, colours and fonts come from themes (the editor's in `Editor.UI.Theme`).

## Performance

No benchmark exists at this commit. Recorded so far:

- W43.2 (Debug build, live editor, measured on the branch before merge): idle reflow tick about 1.1 ms before the change and 60 to 90 µs after, with 0 layout calls in idle frames ([work page](../../topics/vector-ui-uikit/work.md), W43.2 result). Not re-measured since W43.6 and W43.7.
- Budget accepted by the owner: idle editor UI under 0.3 ms CPU per frame, no heap allocation per frame in steady state ([uikit design, Constraints](../../topics/vector-ui-uikit/uikit-design.md#constraints)).

What costs what today:

- **Every frame, whole tree**: the ticker walk visits every widget to call `shouldTick()`, even in clean subtrees. `DataWatcher::tick()` runs before the windows.
- **Per changed widget**: prefetch and compute on both axes for pending widgets and their pending ancestors; `applyLayout` for layout-pending widgets and moved children. A fixed-size `BoxLayout` keeps a change below it from re-measuring its ancestors.
- **Per style change**: `cascadeContextChange` runs the full cascade for the subtree (no resolve cache, a `shortcut:` in `StyleCascade.hpp`).
- **Drawing**: the UI render pass records the whole window every time it fills (see How it works); render versions do not cut this yet.
- **Hit testing**: one walk from the window per pointer event, depth of the tree times the children tested.

## How it works

Per frame, in task-graph order ([`ReflowFlowStage.cpp#L107`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Schedule/ReflowFlowStage.cpp#L107): after `SceneUpdatePostPhysics` and `CorePipeline::Teardown`, before `RenderTick`; writes `WindowManager` and the ACS registry, reads `Timing`):

```hg-diagram
sequenceDiagram
    participant IT as InputTick stage
    participant WM as WindowManager (EventRouter)
    participant W as Widgets
    participant RF as ::Reflow::Tick stage
    participant RE as ReflowEngine
    participant RT as RenderTick (ReflowCapture)
    IT->>WM: Input::tick() emits button, move, wheel, key, drop
    WM->>W: hit path or focus path, tunnel, bubble
    W-->>WM: EventReply (merged, applied)
    W->>W: handlers write slots, marks climb the parents
    RF->>RF: updateTickVersion(), DataWatcher::tick()
    loop every window
        RF->>RE: tick(state, window, client size)
        RE->>W: tickers, then prefetch, compute, applyLayout on pending widgets
    end
    RT->>W: Window::render(&records) for the UISceneModel window
    RT->>RT: fill UI inputs for the render graph v2 UI fragment
```

Key types and files:

- **Stage**: `ReflowFlowStage::staticDispatch` ([`ReflowFlowStage.cpp#L26`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow.Schedule/ReflowFlowStage.cpp#L26)) bumps the global render tick, ticks the `DataWatcher`, then calls `ReflowEngine::tick` for every window with a fresh `ReflowState` and the client size.
- **Input** is routed inside the input stage, not the reflow stage: `WindowManager::setup` subscribes to the input emitter and calls `route` per event ([`WindowManager.cpp#L50`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Window/WindowManager.cpp#L49)); keys go to the first live window in focus order. Handlers therefore run before layout in the same frame.
- **Marks**: `Widget::markLayoutPending` and `markPaintPending` ([`Widget.cpp#L415`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Widget/Widget.cpp#L415)).
- **Render versions**: `finalizeLayoutAndStates` stamps each laid-out or repainted widget with the tick; `updateRenderVersion` propagates a proxy version up and stops at the first ancestor that already has it ([`Widget.cpp#L490`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Widget/Widget.cpp#L490)). Moved widgets reveal their old rectangle through `cascadeRenderVersion`. When the u16 tick wraps to 0 every version is reset and the tree renders fully once.
- **Drawing**: `ReflowCapture::fill` finds the scene's `UISceneModel`, pushes the window scissor and calls `Window::render` on the whole window ([`UiInputs.cpp#L196`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Graphics.Render.Passes/Ui/UiInputs.cpp#L196)). It does not consult render versions; `Widget::enumerateDistinctCapture` has no caller outside `Widget` at this commit. Since the legacy render graph was removed (PR #369, 2026-12-05) this is the only UI draw path; see [render graph](../render-graph/index.md).
- **Routing**: `EventRouter::hitPath` ([`EventRouter.cpp#L506`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Event/EventRouter.cpp#L506)) and the bubble loop ([`EventRouter.cpp#L920`](https://github.com/Heliogrim/Heliogrim-Engine/blob/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7/src/Engine.Reflow/Event/EventRouter.cpp#L920)). Tab and Escape are handled after the key bubble if nothing consumed the key.

## Debugging

- **Is anything laid out?** Read `ReflowState::layoutCalls()` around a tick; the tests do this. In a live frame the stage wraps each window's flow in `SCOPED_STOPWATCH_V(__reflow__singleFlow)`.
- **Why is a widget not updating?** Check `state().isLayoutPending()` / `isRenderPending()` right after your write. False means the write did not mark: an equal value, a write through a data leaf or `DataWatcher` (needs `markAsPending`), or a slot set before the widget was bound (a copied attribute set belongs to no widget until bound).
- **Which widget is it?** `getTag()` prints the type and address; `getName()` returns the description name; `uikit::find<T>(root, name)` finds it.
- **Where did my click go?** `router.hitPath(window, point)` returns the path root first; `router.captured()` shows a pointer capture; `router.activeModal()` and `hasOpenPopup(window)` show what blocks input. A widget outside its parent's rectangle cannot be hit.
- **Where is focus?** `window->getFocusTarget()` and `getFocusPath()`; `nearestScope(widget)` and `FocusScope::remembered()`.
- **Who reads a context field?** `Cell::readers()` lists the recorded readers and their phases.
- **Common signs**: a panel that never re-lays out after a size change wrote a member, not a slot. Styles that ignore hover belong to an atom that does not restyle on state changes (see the style recipe).

## Editor shell (W43.13, unmerged)

**Status**: implemented on engine branch `feat/shell-docking` (off `master` `9c7cb2a81`, head `3f64a5677`, unpushed, no PR); awaiting the owner editor run. Names below were checked against that branch, not against the commit this page is verified for; nothing was built or run for this section. The target is the [shell model](../../topics/vector-ui-uikit/uikit-design.md#shell-model-w435-2026-11-24); progress is on the [uikit work page](../../topics/vector-ui-uikit/work.md#w4313-docking-dialogs-notifications-execute-implemented-awaiting-owner-review-branch-featshell-docking-unpushed).

- **Dock layout** (`Engine.Reflow.Uikit/Organism/Dock`): `DockTree` is the layout model. `DockArea` renders it from `Split` (resizable), `TabStack` (tabbed panels), `EdgeStripBar` (collapsed edge strips) and `DropMarkers` (drop targets while dragging). Dragging uses router pointer capture until the W43.9 drag state exists; a tab can be torn out into a secondary window. Ctrl+W closes the active tab in `DockArea`.
- **`EditorShell`** (`Editor.UI.View/Shell`): owns panels and windows, `tearOut` into a secondary window and `retireSecondary`.
- **Layout file**: `ShellLayout` is the per-project layout; `ShellLayoutFile` reads and writes `shell.yaml`. The write is atomic (temp file, then rename). An unreadable, invalid or older file is renamed to `shell.yaml.bad.bak` (`.v<N>.bak` for a newer version), a warning is posted and the layout is empty. Files over 4 MiB are not read.
- **`WindowRestore`**: clamps saved window geometry to the current displays.
- **Notifications** (`Engine.Reflow.Uikit/Organism/Notification`): `NotificationCenter` holds notices and history; `NotificationHost` shows them as `ToastCard`s per window. `StatusFooter` (`Editor.UI.View/Shell`) is the footer bar.
- **Dialogs** (`Organism/Dialog/Dialog.hpp`): `showDialog` / `closeDialog` with a `DialogSpec`; `confirmDialog` builds the confirm form.
- **Keys**: Ctrl+W (close tab, `DockArea`); Ctrl+Shift+S "Save all" is an existing action in `Editor.UI.Service/Input/InputServiceInit.cpp`.

## Limits and known issues

- **No data bindings**: sources, pipes and bindings are W43.11; until then `DataWatcher` polls every attached attribute every frame and leaf writes mark by hand.
- **Description tree**: only `Column`, `Label` and `Surface`; no `ForEach`, `Show`, `.key`, variants, named tokens or per-component schema (W43.10, W43.11). An MSVC `cl` build of `Description.cpp` and an owner editor run were still open after the W43.7 merge.
- **Drawing**: whole-window recording every fill; paint caching per repaint boundary and compose wait for the canvas (W42.2).
- **Layout boundaries**: only a fixed `BoxLayout`; the ticker walk is O(n) every frame.
- **Input**: hit testing ignores clip rectangles and has no transforms; only drop is routed for drag and drop (no drag source, enter, over or leave: W43.9); touch events are not routed; no text-input event, caret or selection (W43.8).
- **Shell**: docking, dialogs and notifications exist only on the unmerged branch (see [Editor shell](#editor-shell-w4313-unmerged)); popups do not close on OS focus loss ([#251](https://github.com/Heliogrim/Heliogrim-Engine/issues/251)); `Window::setContent` detaches the current content when set again ([#252](https://github.com/Heliogrim/Heliogrim-Engine/issues/252)).
- **Lists**: no virtualiser (W43.12); asset-browser scroll was reported broken ([#204](https://github.com/Heliogrim/Heliogrim-Engine/issues/204)).
- **Accessibility**: no semantic tree (W43.4).
- **In-game UI**: one `UISceneModel` per scene, no world panels or texture mode.

Open chunks are on the [uikit work page](../../topics/vector-ui-uikit/work.md).

## Changing it

- **Tests**: `Engine.Reflow.Test` (`src/Engine.Reflow.Test`, 202 `TEST`/`TEST_F` cases at this commit): `Invalidation`, `IncrementalLayout`, `RenderVersion`, `Flex` for the engine; `Router`, `Focus`, `Popup`, `PopupPlacement`, `Modal`, `LayerBand`, `EventReply`, `Window` for routing; `FlatAttributes`, `StyleCascade`, `StyleState`, `Context`, `Description` for authoring. `TreeFixture` lays out without a window; `RouterFixture` adds a 320x240 window with `a > b > c` probes that log every routed event. `Editor.UI.Test` covers editor widgets (`PanelFocus.cpp` for panel scopes and menus).
- **Start here**: layout and marks in `ReflowEngine.cpp` and `Widget.cpp`; routing in `EventRouter.cpp`; the cascade in `StyleCascade.hpp` and each atom's `cascadeContextChange`.
- **What else breaks**: `Editor.UI*` builds every panel on these types; `Engine.Graphics.Render.Passes/Ui` reads the window through `Window::render`; the input stage writes into the router. The [input v2 design](../../topics/input/input-v2-design.md) plans shortcut scopes on top of the router without changing its API; check it before changing key routing.
- **Intent**: before adding a feature, read the matching section of the [uikit design](../../topics/vector-ui-uikit/uikit-design.md); it is the accepted target, this page is the as-built state.
