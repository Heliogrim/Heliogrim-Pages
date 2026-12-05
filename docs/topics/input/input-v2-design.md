# Input v2 (Design)

**Status**: W39.1, written 2026-12-03, waiting for owner acceptance. Work chunk [W39.1](work.md) (issue [#119](https://github.com/Heliogrim/Heliogrim-Engine/issues/119), system S39). Implementation is W39.2 to W39.4. Code read on `master` `54e630cc8` (worktree `large-world`); paths are relative to `src/` unless they start with `vendor/`.

Markers: **Decided** = owner ruling (work page Decisions table, an accepted ADR or a settled design named here). **Proposal** = this document's call, open to correction. **Owner call** = listed in section 15 with a default. **Builder's call** = section 16.

## 1. Intent

Input today is a set of raw event classes, a Win32 backend that `Engine.Input` includes directly, and one editor binding list. UI, editor tools, gizmos, gameplay and brush tools need one path: raw events become actions, contexts decide who gets them, and both ends can be recorded and replayed.

This design sets the layers, the context set and its arbitration with the settled editor router, the backend registration through `Engine.Platform`, the asset form, recording, threading and latency, and the migration of `InputService`.

Binding rulings (verbatim):

- **Q39.1** (Decisions, [work page](work.md) line 74): "Not simply SDL3. Spike the difference (W39.0) with the goal of native integration for Win32, iOS, macOS, Wayland and maybe X11, so the engine reaches full platform coverage without a middle layer where it does not pay off. Resolved by W39.0 (2026-11-09): SDL3 (3.4.x) stays the base backend on every platform; native code only as capability side channels with evidence (Windows raw mouse in absolute mode, pen history, `WM_POINTER` touch now; iPadOS and Wayland with their ports; none on X11)."
- **ADR-0011** ([adr/0011](../../decisions/adr/0011-input-backend-sdl3-base.md), accepted): SDL3 owns "the window and the event pump", "keyboard and relative mouse", "gamepads", "text input and IME (IMM32 on Windows)", "the app lifecycle"; "The engine moves from SDL 3.2.22 to 3.4.x before W39.1 is implemented"; "`Engine.Platform` registers input sources per capability. `Support.Input.Win32` registers; nothing includes it. Engine code uses its own key, modifier and button enums, not SDL's."
- **Q39.2** (work page line 75): "Prioritised set of contexts. Known downsides accepted: priorities form a shared namespace that must be named constants, not magic numbers (Q18.3 rule); a modal context must say explicitly that it consumes everything; debugging needs an inspector that lists the active contexts by priority."
- **Settled editor model** ([uikit design](../vector-ui-uikit/uikit-design.md), shell model accepted 2026-11-25; W43.6 merged in PR #253): "a key event tunnels from the window root to the focused widget and bubbles back (section 9). A focused text field consumes editing keys first (settled 2026-11-24). Unhandled keys then resolve shortcuts from the innermost scope outward: widget, panel [...], window, application" (uikit-design.md:390). Modality is "application-wide (owner)" (uikit-design.md:378).

### 1.1 Goals

- One raw-to-action path for keyboard, mouse, gamepad, pen and touch, with source timestamps and sample batches.
- Contexts as a prioritised set with named priorities, an explicit modal flag, per-action consumption and an inspector.
- The editor router stays the UI's arbiter; the context set sits around it, not inside it.
- `Engine.Input` includes no platform backend.
- Recording and injection at the raw and the action boundary, into the engine's own intake.
- A measured event-to-gameplay latency with a stated bound.

### 1.2 Non-goals

Out of scope (brief and #119 "Left for later"): a full native Win32 backend, IME edge cases, haptics, accessibility beyond remapping, and any change to the shell, routing or focus model. No implementation here.

### 1.3 Anti-goals

- No second input path next to the router ("never two input paths", uikit-design.md:289).
- No OS-level injection. Tests and replays feed the engine's intake.
- No action layer shaped around haptics (research, input.md:71).
- No new dependency. The SDL 3.4.x upgrade is the one named by the chunk.

### 1.4 Constraints (standing owner rules)

No `void*` in logic code; no exceptions; no `*_detail` namespaces; constants camelCase without a `k` prefix; "Service" only for parts detached from the engine loop, in-loop parts are `...SceneSystem`; a mechanism lives in the domain that owns the concern; platform code behind `WIN32` guards; `DenseMap`/`DenseSet`; one C++23 named module per bundle; perf numbers only from optimised builds (RelWithDebInfo or Profiling); research claims traced to primary sources.

## 2. What exists (checked on `54e630cc8`)

### 2.1 Event classes and values

| Fact | Where |
|---|---|
| `KeyboardEvent { char _key; bool _down; u32 _modifier; }` | `Engine.Input/KeyboardEvent.hpp:34-36` |
| `_key` is `static_cast<char>(event_.key.key)` of the SDL keycode, so any keycode above 8 bits is truncated; `_modifier` is raw `SDL_Keymod` | `Support.Platform.Win32/WinPlatform.cpp:277,279` |
| Mouse move: modifiers forced to `0uL`, `_button` is SDL's button mask | `WinPlatform.cpp:289,297` |
| Mouse button: raw SDL button index, modifiers `0uL` | `WinPlatform.cpp:307,315` |
| Wheel: pointer from `SDL_GetMouseState` at translate time, not at event time | `WinPlatform.cpp:323-326` |
| SDL's `Uint64 timestamp` ("In nanoseconds, populated using SDL_GetTicksNS()") is dropped by every translation | `vendor/sdl/include/sdl/SDL3/SDL_events.h:291`; `WinPlatform.cpp:266-335` |
| No engine key, modifier or button enum; no text, gamepad, pen or touch translation | translate switch `WinPlatform.cpp:227-335` |
| `Engine.Reflow` reuses the input class: `using KeyboardEvent = input::event::KeyboardEvent;` | `Engine.Reflow/Event/KeyboardEvent.hpp:8` |

SDL values and magic numbers in consumers, all to be replaced by own enums (exploration section 7, input-exploration.md:184):

| Where | Literal |
|---|---|
| `Editor.UI/Widget/InputBindingProvider.cpp:64-68` | `SDL_KMOD_CTRL`, `SDL_KMOD_SHIFT` |
| `Editor.UI.Service/Input/InputServiceInit.cpp:24` | `{ 0x40u \| 0x80u, 115u }` (Ctrl, `s`) |
| `Editor.UI/Widget/Viewport/Viewport.cpp:532,577,642,653,654` | `'\x1B'`, `0x3` shift, `3u` right button, `0x3`, `0x4` right-button mask |
| `Engine.Reflow/Event/EventRouter.cpp:16,239` | `escape = 0x1B`, `shiftModifier = 0x0003u` |
| `Engine.Reflow.Uikit/Molecule/Input/InputText.cpp:112,147,150` | `4096`, `0x40`/`0x80`, `0x1`/`0x2` |
| `Editor.UI.Panel/Assets/AssetBrowserView.cpp:150` | `!= /* SDL_BUTTON_LEFT */ 1` |

### 2.2 The direct Win32 include

- `Engine.Input/Input.cpp:11-15`: under `#ifdef WIN32` it includes `Support.Input.Win32/DragDrop/Win32DragDropReceiver.hpp` and imports `Support.Input.Win32` and `Support.Platform.Win32`.
- `Input::setup` creates the `Win32DragDropSender` (`Input.cpp:40-43`); `Input::captureWindow` reads the HWND through `SDL_GetPointerProperty` and creates the receiver (`Input.cpp:167-178`). The drop callback runs on "actual external thread context" and buffers a `DragDropEvent` (`Input.cpp:182-189`).
- CMake: `Engine.Input/CMakeLists.txt:4` links both Win32 support modules; line 18 records the cycle as a `shortcut:` ("each of them links Engine.Input"). `Heliogrim/CMakeLists.txt:6` links `Support.Input.Win32`.
- `WinPlatform` is constructed by both engines under `#ifdef WIN32`: `Editor.Core/EditorEngine.cpp:70`, `Engine.Core.Game/GameEngine.cpp:48`. It calls `Input::get()->captureWindow` on window creation (`WinPlatform.cpp:167`).

### 2.3 Pump, thread and intake

- The platform thread is an `AffineThread` named "Platform Thread" with high priority (`WinPlatform.cpp:31-32`). Its loop drains posted work, waits in `MsgWaitForMultipleObjectsEx(..., QS_ALLINPUT, MWMO_INPUTAVAILABLE)`, then pumps `SDL_PollEvent` until empty (`WinPlatform.cpp:66-78`). Events are translated in an `SDL_AddEventWatch` callback (`WinPlatform.cpp:64`).
- `eventWatch` translates on the platform thread; on any other thread (SDL's raw-input thread) it re-posts quit, resize, close, key, motion, button and wheel events with `postDetached`, boxed in `uptr<SDL_Event>` (`WinPlatform.cpp:199-224`).
- SDL is started with `SDL_InitSubSystem(SDL_INIT_VIDEO)` only (`WinPlatform.cpp:119`); a failure throws (`:123`). SDL drop events are off (`:127-128`).
- Intake: `std::mutex _bufferMtx` and `Vector<pair<event_type_id, uptr<Event>>> _buffered` (`Engine.Input/Input.hpp:56-57`). `bufferEvent` locks (`Input.cpp:155-158`); `tryBufferEvent` (`Input.cpp:144-153`) has no caller.
- Drain: `Input::tick` swaps the buffer under the lock and emits outside it, because "a listener may await the platform thread" (`Input.cpp:72-79`); resize events are coalesced per window, then a switch emits each type through `GlobalEventEmitter` (`Input.cpp:81-130`).
- Stage: `InputTickStage::staticDispatch` runs `Input::get()->tick()` as a repetitive task (`Engine.Input.Schedule/InputTickStage.cpp:21-30`); `decl()` writes `Input`, `reflow::WindowManager`, `acs::Registry`, runs after `CorePipeline::Teardown` (`InputTickStage.cpp:44-58`). Listeners run inline inside the stage (task-graph-design.md:330).

### 2.4 `InputService` and the editor bindings

- `InputService : UiService` holds `DenseMap<String, UniquePtr<InputBindingList>> _bindingLists` (`Editor.UI.Service/Input/InputService.hpp:13-24`), key `general_input_binding_list = "General"sv` (`:11`). Owner: `EditorUI::_uiServices.inputService` (`Editor.UI.Main/EditorUiServices.hpp:20`, created at `Editor.UI.Main/EditorUI.cpp:79`).
- One binding exists: "Save", Ctrl+`s`, returning a `SaveLevel` action (`InputServiceInit.cpp:19-49`).
- `InputBindingProvider` wraps the whole window content (`Editor.UI.Init/EditorInit.cpp:84-86`). Its `invokeOnKeyDown` builds a key set from SDL modifiers and the key, invokes the list, applies the action deferred and consumes; a failing binding still consumes (`Editor.UI/Widget/InputBindingProvider.cpp:57-85`).
- Tests: `Editor.UI.Service.Test/Input.cpp` (binding list and service, lines 40-110).
- The service runs inside the router, so inside `InputTick`: it is in-loop. See conflict C2.

### 2.5 Routing and focus today

- `WindowManager::setup` subscribes to the input emitter: button and move route to the window under the pointer or the capture's window, wheel and drop to the window under the pointer, keys to the first live entry of `_focusOrder` (`Engine.Reflow/Window/WindowManager.cpp:56-123`). A failed swapchain transition re-buffers a resize into the intake (`WindowManager.cpp:221`).
- Key route: the active modal overrides the window; the focus path is copied; preview-key-down tunnels and stops on consume; then the path bubbles; then Tab moves focus and Escape closes the top popup if nothing consumed (`Engine.Reflow/Event/EventRouter.cpp:202-263`).
- Wheel route: hit path, bubble `invokeOnWheel`, apply (`EventRouter.cpp:193-200`). Pointer capture: `_captured`, `_captureButton` (`EventRouter.hpp:75-76`), set in `apply` (`EventRouter.cpp:673-682`).
- `InputText::invokeOnKeyDown` consumes everything except Tab and Escape while focused, filters by literal ranges and modifier bits (`InputText.cpp:92-150`). No text-input event exists; W43.8 owns the text core (uikit-design.md:272).

### 2.6 Viewport and gizmos

- `Viewport` is focusable; on blur it clears the camera controls (`Viewport.cpp:498-520`). Escape blurs through the router (`:531-536`). `a d s w q c` set fly flags on key down and up (`:543-575`, `:599-630`); shift sets boost (`:577-579`).
- Right button down returns `withCapture()` (`Viewport.cpp:640-646`). Mouse move rotates the camera from `_delta` with a fixed `deltaTime` of 1/60 s and writes the camera's transforms from the input stage, marked `shortcut:` (`Viewport.cpp:652-684`).
- `EditorSceneViewport` consumes `n` while focused (`EditorSceneViewport.cpp:14-23`).
- No gizmo code exists in `Editor.*`.

### 2.7 Vendored SDL

- 3.2.22: `vendor/sdl/include/sdl/SDL3/SDL_version.h:47,56,65`; fetched by `GIT_TAG release-3.2.22` (`vendor/sdl/CMakeLists.txt:68`).
- Switched off: `SDL_XINPUT` (`:32`), `SDL_HIDAPI` (`:40`), `SDL_HAPTIC` (`:43`), `SDL_JOYSTICK` (`:44`). So no gamepad reaches the engine today.
- 3.2.22 has pen (`SDL_EVENT_PEN_AXIS`, `SDL_events.h:245`), finger (`:212`) and gamepad (`:198`) events, but no pinch event (no `PINCH` in the header).

## 3. Layers and types

```hg-diagram
flowchart LR
    SDL["SDL3 source<br/>(platform thread)"] --> IN["RawIntake<br/>thread-safe"]
    NAT["Native side channel<br/>Support.Input.Win32"] --> IN
    INJ["Injector<br/>(tests, replay)"] --> IN
    IN -->|"drain at InputTick"| UI["UI context<br/>EventRouter"]
    UI -->|"unconsumed"| CS["Context set<br/>by priority"]
    CS --> AS["ActionStream"]
    AS --> CON["Consumers<br/>camera, gizmo, gameplay"]
    IN -.->|"raw recording"| REC["Recorder"]
    AS -.->|"action recording"| REC
```

### 3.1 Raw events (Proposal, placement is owner call 3)

```cpp
// Engine.Platform, module Engine.Platform:Input (sketch)
enum class Key : u32 { /* printable keys = Unicode code point; named keys */ eEscape, eTab, eF1, /* ... */ };
enum class Scancode : u16 { /* physical position, USB HID usage */ };
enum class KeyMod : u16 { eNone = 0, eLeftShift = 1 << 0, eRightShift = 1 << 1, eLeftCtrl = 1 << 2, /* ... */ };
enum class MouseButton : u8 { eLeft, eMiddle, eRight, eX1, eX2 };
enum class InputCapability : u8 { eKeyboard, ePointer, eRawPointerDelta, ePen, eTouch, eGesture, eGamepad, eText };
enum class SourceKind : u8 { eSdl, eNative, eInjected };

struct SourceTime {
    u64 ns;               // source clock, converted to the engine's monotonic ns
    u32 resolutionNs;     // 1'000'000 for message time, 1 for SDL_GetTicksNS
};

struct DeviceId { InputCapability capability; u32 instance; };   // SDL instance id or native handle index

struct KeyData { Key key; Scancode scancode; KeyMod mods; bool down; bool repeat; };
struct PointerData { math::fvec2 position; math::fvec2 delta; MouseButton button; bool down; };
struct WheelData { math::fvec2 position; math::fvec2 value; };
struct PenSample { math::fvec2 position; f32 pressure; math::fvec2 tilt; f32 rotation; };
struct TouchSample { u64 finger; math::fvec2 position; f32 pressure; };
struct GestureData { f32 scale; f32 rotation; math::fvec2 pan; };
struct GamepadAxisData { u8 axis; f32 value; };
struct GamepadButtonData { u8 button; bool down; };
struct TextData { InlineAutoArray<char, 16> utf8; };
struct DeviceChange { bool added; };

struct RawEvent {
    DeviceId device;
    PlatformWindowId window;   // SDL window id; resolved to a NativeWindow at drain
    SourceKind source;
    SourceTime time;
    Variant<KeyData, PointerData, WheelData, PenBatch, TouchBatch, GestureData,
            GamepadAxisData, GamepadButtonData, TextData, DeviceChange> data;
};
```

- `PenBatch` and `TouchBatch` hold a small inline array of samples with their own times (exploration section 7: "may carry a sample batch [...] Actions must not assume one sample per frame", input-exploration.md:183).
- A bounded variant, not an erased pointer. `uptr<Event>` boxing in today's intake goes away.
- Old event classes stay as the router's input during W39.2 and are built from `RawEvent` at drain (section 10).

### 3.2 Actions

```cpp
// Engine.Input (sketch)
enum class ActionValueType : u8 { eBool, eAxis1, eAxis2, eAxis3 };
enum class ActionState : u8 { eNone, eStarted, eOngoing, eTriggered, eCompleted, eCancelled };

struct ActionValue { ActionValueType type; math::fvec3 value; };   // bool = value.x != 0

class InputAction {                 // asset (section 7); runtime handle = ActionId
    String _name;
    ActionValueType _valueType;
    Vector<Modifier> _modifiers;    // applied after mapping modifiers
    Vector<Trigger> _triggers;      // default triggers when a mapping has none
    bool _consumesInput { true };   // per-action consumption (section 4)
};
```

- **Modifiers** are pure functions on an `ActionValue`: negate, swizzle, dead zone, scale, smoothing. Smoothing keeps state per mapping, so it is a small struct with a `step(value, dt)`, still free of side effects outside that state.
- **Triggers** are small state machines: pressed, released, hold (with a duration), tap, pulse, chord (needs another action triggered), blocker. Kinds explicit, implicit and blocker follow Enhanced Input: "Triggers are explicit, implicit or blocker; blockers override all; states Started, Ongoing, Triggered, Completed, Canceled" (research input.md:27). The trigger claim is traced to the research page only (open check 8).
- **Who evaluates, when**: the arbiter, inside `InputTick`, in arrival order with no clock sort (builder's call 9). Hold and tap durations use `SourceTime`, not frame time, so a replay gives the same states (section 8). An axis action with no new sample this frame keeps its last value and stays `eOngoing` until its trigger releases.

### 3.3 Contexts

```cpp
struct ContextPriority { u16 value; };   // only the named constants of section 4.1 are used

using RawBinding = Variant<KeyBinding, MouseButtonBinding, PointerAxisBinding, WheelBinding,
                           GamepadButtonBinding, GamepadAxisBinding, PenAxisBinding, GestureBinding>;

struct Mapping {
    ActionId action;
    RawBinding binding;
    InlineAutoArray<Modifier, 2> modifiers;   // e.g. negate + swizzle: WASD into one Axis2
    InlineAutoArray<Trigger, 1> triggers;
};

class InputContext {                // asset (section 7)
    String _name;
    Vector<Mapping> _mappings;
    ConsumeAll _consumeAll { ConsumeAll::eNo };   // explicit modal flag (Q39.2)
};
```

- **Ownership**: assets own `InputAction` and `InputContext` definitions. The runtime owns `ActiveContext { ref<const InputContext>, ContextPriority, u32 pushSeq, ContextOwner, InputClassSet activeFor }` entries in the arbiter's set. The priority is given at push, not stored in the asset (owner call 4, conflict C7). A push returns a move-only `ContextHandle`; destroying it removes the entry at the next drain. So a gizmo that dies mid-drag cannot leave its context behind.
- **Activation per input class** (builder's call 13): `enum class InputClass : u8 { eKey, ePointer, eWheel, eGamepad, ePen, eTouch }`; `activeFor` is a set of them. The arbiter offers a raw event only to contexts whose `activeFor` holds the event's class. The pusher keeps it current through `ContextHandle::setActiveFor(InputClassSet)`: the viewport sets `eKey` on focus and clears it on blur, sets `ePointer` and `eWheel` on hover enter and clears them on hover leave (router focus and hover events, inside `InputTick`). Contexts pushed without a set are active for every class. This is what makes `viewportTool` "keys when focused, pointer when hovered" (section 5.2, #119 test step 4).
- **Thread rule** (owner call 14): a `ContextHandle` is pushed, changed and destroyed only inside `InputTick` (router listeners, action callbacks, the deferred actions they apply); a debug assert checks an `Input`-owned in-tick flag. So the removal mark is a plain field, with no lock or atomic.
- **Lifetime**: one `Arbiter` per local user (section 6.3), owned by the `Input` module. Mapping state (trigger and smoothing state) lives in the `ActiveContext` and resets on push.

### 3.4 Consumers

- `ActionStream` is the per-frame result: for every action with a state change or a value this frame, `{ ActionId, ActionState, ActionValue, SourceTime first, SourceTime last, u64 frameIndex }`, plus the sample list for batched axis actions.
- Consumers either subscribe per action (callback inside `InputTick`, as listeners run today) or read the stream after the stage. `ActorTickPrePhysics` reads `Input` already (task-graph.md:91), so gameplay reads the stream there.
- The per-step view (events split by step time window, engine-loop-exploration.md:255) is a proposal of the engine-loop work (W02.11). The stream carries the timestamps it needs; the split itself is that work's.

## 4. Contexts as a prioritised set (Q39.2)

### 4.1 Named priorities (Proposal, values are builder's call 8)

One table, `Engine.Input/ContextPriorities.hpp`, each an `inline constexpr static` with a one-line origin (Q18.3 rule, coding-standard-design.md:46):

```cpp
struct ContextPriorities {
    // Application-wide modal dialog; uikit-design.md:378. Must set ConsumeAll::eYes.
    inline constexpr static ContextPriority modal { 1000 };
    // The editor UI router (section 5).
    inline constexpr static ContextPriority ui { 800 };
    // Gizmo or tool drag in a viewport; pushed on drag start, removed on release.
    inline constexpr static ContextPriority toolCapture { 600 };
    // Viewport tool (camera fly, picking) while the viewport is focused or hovered.
    inline constexpr static ContextPriority viewportTool { 400 };
    // Gameplay contexts of a running game session.
    inline constexpr static ContextPriority gameplay { 200 };
};
```

Gaps of 200 leave room for game contexts between bands (for example `gameplay` plus a vehicle context at 250). A game's own constants live in the game's code and are expressed relative to these bands.

### 4.2 Resolution

For each raw event, in arrival order (builder's call 9):

1. Walk active contexts whose `activeFor` holds the event's input class (section 3.3) from the highest priority down; equal priorities by later `pushSeq` first. An up event of an owned press goes straight to its owner (rules below).
2. In each context, find mappings whose binding matches. Run modifiers, then triggers. Update the action.
3. If a matched mapping's action has `_consumesInput`, mark this raw input (the key, button, axis or pen channel) consumed: lower contexts do not see it for this event. Other inputs of the same device are not affected. So a text field eats typing while the gamepad still reaches gameplay (work page, input.md:35).
4. A context with `ConsumeAll::eYes` stops the walk for every raw event, matched or not. This is the only way to block everything; there is no implicit modal (Q39.2).

Rules for held inputs (builder's call 14 unless named otherwise):

- **Press ownership**: the context that consumed a key-down or button-down owns that press. The matching up goes to that context even if focus, hover or the set changed in between (a key-down consumed by `viewportTool`, then focus moves to a text field: the key-up still completes `CameraMove`, it does not reach the field). If the owning context is gone, the up is dropped.
- **Context removed while an action is held**: at the drain that removes the entry, every action of that context in `eStarted` or `eOngoing` gets `eCancelled`, and its presses are released (their ups are dropped).
- **Window focus loss**: on `SDL_EVENT_WINDOW_FOCUS_LOST` (`SDL_events.h:149`) every held key and pointer-button press of that window gets `eCancelled` and is released; gamepad presses are not touched (a game keeps its gamepad when the editor window loses focus).
- **Device removed**: see section 6.3 (hot-plug).

An action can be mapped in several contexts; the highest active mapping wins, as in Enhanced Input ("the highest priority will be considered and the others ignored", research input.md:26). Enhanced Input's consumption flags are not traced (research gap, input.md:100), so per-action consumption here is this design's, not a copied model.

### 4.3 Inspector seam

- `Arbiter::snapshot() -> Vector<ContextInfo>`: name, priority constant name, `pushSeq`, owner tag, `ConsumeAll`, and for this frame the raw inputs it consumed and the actions it fired.
- W39.2 ships it as a debug log dump and a test query. An editor panel is a consumer for later (S45 inspector tooling); not built here.

## 5. Arbitration with the editor router

### 5.1 The UI context (Proposal, owner calls 5, 6, 7)

The router stays as built. It becomes one **routed context** at priority `ui` (owner call 5): instead of mappings, it offers each pointer, wheel, key and text event to `WindowManager`'s routes and reads the `EventReply`. Today those routes are `void` `GlobalEventEmitter` listeners (`WindowManager.cpp:56-123`); they must return the `EventReply` so the arbiter can read consumption (owner call 7).

- **Pointer and wheel**: routed by hit path as today. Consumed when the reply is consumed. The viewport widget returns unhandled for the inputs its tool context maps, so they reach `viewportTool`.
- **Keys**: routed through the focus path as today (preview tunnel, bubble, then router Tab and Escape; `EventRouter.cpp:202-263`). No shortcut scope exists in code today: `FocusScopeKind` is `{ eWindow, ePanel, ePopup, eDialog }` (`Engine.Reflow/Widget/FocusScope.hpp:21-26`), and the one shortcut resolves by bubbling into `InputBindingProvider::invokeOnKeyDown` (`InputBindingProvider.cpp:57-85`). Shortcut scopes are defined below. A key that reaches no handler is consumed by the UI context unless the focus target is a **pass-through surface** (a viewport) (owner call 6). Keys go where focus is: a key typed into the tree never reaches gameplay.
- **Text** (`TextData`): only the router sees it; it is never mapped to an action. SDL text input is enabled while a text-like widget has focus: the focus change happens inside `InputTick`, which posts `SDL_StartTextInput` / `SDL_StopTextInput` to the platform thread (`postDetached`); it is never called from the fiber. The text core itself is W43.8.
- **Gamepad, pen, touch**: not routed in W39 (no UI navigation by gamepad yet); they go straight to the context set. Pen and touch over UI panels are an open item for W43 (open check 5).
- **Modality**: while a modal dialog is open the editor pushes a `modal` context with `ConsumeAll::eYes`, and the router keeps routing only to the dialog's subtree (uikit-design.md:378). The modal context is itself routed: it owns the router while open and offers events only to the dialog's subtree (builder's call 10). Whether it also blocks a running play session's gamepad is owner call 9 (conflict C9); the default keeps `ConsumeAll::eYes` for every input class, so the gamepad is blocked.
- **Editor shortcuts** (builder's call 12): resolved inside the router's key route, from the innermost scope outward, as settled (uikit-design.md:390). W43.7 delivered typed tree contexts, not a shortcut scope: `ContextProvider<Ctx_>` (`Engine.Reflow/Context/ContextProvider.hpp`, commit `bd1bb737f`) and `Widget::context<Ctx_>()` / `contextProvider()` (`Engine.Reflow/Widget/Widget.hpp:248-259,327-335`), used by `FocusScopeContext` and `ContextMenuScope` (`Editor.UI/Widget/ContextMenuProvider.hpp:15`). The design adds a `ShortcutScope` compound widget in `Editor.UI` (as `ContextMenuProvider` does) that holds one shortcut `InputContext` (keys to actions) and provides `ShortcutScopeContext { nmpt<ShortcutScope> scope; }` (static) to its subtree for key-hint lookups. The scope walk is the router's existing bubble: `ShortcutScope::invokeOnKeyDown` matches its context's mappings and consumes on a match, so an inner scope (a widget or panel) answers before an outer one (window, application), and a key a focused text field consumed never reaches any scope. Shortcut contexts never map Tab or Escape, so the router's post-bubble Tab and Escape steps keep working. No `EventRouter` or `FocusScope` API changes; `InputBindingProvider` is replaced by the application-level `ShortcutScope` (section 10, owner call 2). Shortcut scopes are structural, not entries of the priority set.

### 5.2 Who pushes what

| Pusher | Context | Priority | When |
|---|---|---|---|
| Editor boot | `ui` (routed) | `ui` | Editor window exists |
| Modal dialog | `modal`, `ConsumeAll::eYes` | `modal` | Dialog open |
| Viewport widget | `viewportTool` (camera fly, look, boost, pick) | `viewportTool` | Focused (keys) or hovered (pointer, wheel) |
| Gizmo or tool | `toolCapture` (drag axis, snap, cancel) | `toolCapture` | Drag start to release or cancel |
| Game session | game contexts | `gameplay` + game offsets | Session running |

The viewport keeps router pointer capture during a right drag (`Viewport.cpp:642-643`), so pointer events stay on the pass-through surface while `viewportTool` or `toolCapture` consumes them.

**Escape during a tool drag** (owner call 8). The `ui` context (800) runs before `toolCapture` (600), and today the viewport blurs on Escape and consumes it (`Viewport.cpp:531-536`; key-up swallows it at `:590`), so `toolCapture` would never see Escape. Default: while the viewport holds a `toolCapture` handle, its key-down and key-up handlers return `eUnhandled` for Escape; the UI context passes it on (the focus target is a pass-through surface), `toolCapture` maps it to `DragCancel`, the drag ends, and the viewport stays focused, so a following `w` triggers `CameraMove`. Without a drag, Escape blurs as today.

### 5.3 The #119 consumption test

#119 "Done when": "Given the editor with a focused text field, a hovered viewport and a running game scene, when keys are pressed, then typing never moves the camera and the gamepad still drives the game (consumption test)."

```hg-diagram
sequenceDiagram
    participant I as RawIntake
    participant U as UI context (router)
    participant V as viewportTool
    participant G as gameplay
    I->>U: Key W down (focus: text field)
    U-->>I: consumed by InputText
    Note over V,G: W never reaches camera or game
    I->>U: Gamepad left stick
    U-->>V: not routed
    V-->>G: no mapping
    G->>G: Move (Axis2) triggered
```

Setup (the fixture pushes `RawEvent`s into `RawIntake` directly, no `Injector`, and pushes the `gameplay` context; builder's call 11): one window; `InputText` focused; pointer over the viewport (so `viewportTool` is active for pointer inputs); a game context at `gameplay` mapping left stick to `Move` and `W` to `MoveForward`.

| Step | Input | Expected |
|---|---|---|
| 1 | Keys `w`, `a`, `s`, `d`, Shift | The field's text changes; `CameraMove`, `CameraBoost` stay `eNone`; `MoveForward` stays `eNone` |
| 2 | Escape | The field commits its value (`InputText.cpp:103-105`) and stays focused; no popup is open, so none closes; the key reaches no handler and the `ui` context consumes it (owner call 6 default), so the action stream is empty |
| 3 | Gamepad left stick (0, 1) | `Move` is `eTriggered` with (0, 1) |
| 4 | Mouse wheel over the viewport | `CameraZoom` changes: `viewportTool` is active for `eWheel` by hover and for `eKey` only by focus (`activeFor`, section 3.3) |
| 5 | Click into the viewport, then `w` | `CameraMove` triggered; `MoveForward` not (consumed by `viewportTool`) |

Step 5 is the editor-over-game rule: while the editor viewport has focus, its tool context sits above the game. A play-in-editor viewport that hands keys to the game is a different surface; it pushes no `viewportTool` keys (builder's call 3).

## 6. Backend registration and devices

### 6.1 Capability sources (ADR-0011, exploration section 7)

```cpp
// Engine.Platform (sketch)
struct SourceInfo {
    InputCapability capability;
    SourceKind kind;
    u32 resolutionNs;
    bool batches;           // delivers sample batches
    StringView name;        // "sdl.pen", "win32.pointer-history"
};

class macro_novtable InputSource {
public:
    virtual ~InputSource() = default;
    [[nodiscard]] virtual SourceInfo info() const noexcept = 0;
    [[nodiscard]] virtual bool attach(ref<const NativeWindow> window_) = 0;   // false = capability absent
    virtual void detach(ref<const NativeWindow> window_) = 0;
};

class InputSourceRegistry {
    DenseMap<InputCapability, uptr<InputSource>> _sources;   // one source per capability
public:
    bool registerSource(mref<uptr<InputSource>> source_);    // native replaces SDL for its capability
    [[nodiscard]] Opt<SourceInfo> capability(InputCapability capability_) const noexcept;
};
```

- **SDL is the base**: the SDL source registers every capability it serves at platform setup. A native side channel registers later and replaces the SDL source for that one capability. The SDL translation then drops events of that capability, so each capability has one source and the `RawEvent` says which (`SourceKind`; ADR-0011: "the backend interface must make the source explicit").
- **Capability report**: `attach` returns false when the device class is absent (no digitiser); `capability()` lets tools ask "is there a pen" and "what resolution are the timestamps".
- **Native attach**: through SDL window properties (`SDL_PROP_WINDOW_WIN32_HWND_POINTER`, as `Input.cpp:169-173` does today). The SDL window stays the single owner (input-exploration.md:182).
- **Windows side channels, in ADR order**: raw mouse deltas while the cursor is visible (`eRawPointerDelta`, for editor tools), pen history (`GetPointerPenInfoHistory`, `ePen`, batches), `WM_POINTER` touch and pinch (`eTouch`, `eGesture`). They live in `Support.Input.Win32` behind `WIN32`; W39.3 builds pen and touch, S44 the raw delta (input-exploration.md:175).

### 6.2 Removing the direct include

- `Engine.Input` imports no `Support.*` module and its CMake links none (drops `Engine.Input/CMakeLists.txt:4` and the `shortcut:` at `:18`). Checked by a grep gate in review (no `Support.` in `Engine.Input/CMakeLists.txt`, no `import Support.` under `Engine.Input/`); no separate CMake check is added.
- Drag and drop: `DragDropReceiver` and `DragDropSender` stay interfaces in `Engine.Input`. The Win32 receiver attaches as an `InputSource`-like window hook registered by `Support.Input.Win32`; the sender is handed to `Input` at registration. `Input::captureWindow`'s HWND code moves to `Support.Input.Win32`. This is an API change (answered by ADR-0011 "nothing includes it", see section 15 "Answered by rulings" 2): `Input::captureWindow` loses its receiver creation, and `Input` gains a registration entry for the sender and the window hook.
- Registration happens in the composition root that already constructs `WinPlatform` (`EditorEngine.cpp:70`, `GameEngine.cpp:48`), under `WIN32`: `support::input::win32::registerSources(registry)`. Nothing includes the bundle.

### 6.3 Devices, hot-plug and users

- **Gamepad**: SDL gamepad events (`SDL_INIT_GAMEPAD`). Needs `SDL_JOYSTICK`, `SDL_HIDAPI` and `SDL_XINPUT` switched on in `vendor/sdl/CMakeLists.txt` (today off, section 2.7); `SDL_HAPTIC` stays off (haptics left for later). Answered by ADR-0011 ("Answered by rulings" 3, section 15).
- **Pen**: SDL pen events give pressure, tilt and rotation; the Windows side channel adds history as a batch. Pressure is its own `eAxis1` action next to the position action (owner call 10).
- **Touch and pinch**: fingers as `TouchBatch`; pinch as `GestureData` from the `WM_POINTER` side channel on Windows (ADR-0011), from SDL 3.4's pinch elsewhere. A `GestureBinding` maps scale to `eAxis1`.
- **Hot-plug**: device added and removed arrive as `DeviceChange` raw events. Removing a device cancels its active actions (`eCancelled`) and releases its presses, so a held gamepad button does not stick.
- **Reconnect** (builder's call 14): a gamepad that comes back returns to the user it last belonged to, matched by SDL's joystick GUID (`SDL_GetJoystickGUIDForID`), if that user has no gamepad now; otherwise the first-free rule below applies. Two identical pads share a GUID, so after a double disconnect they may swap users; a serial match is not attempted (`SDL_GetGamepadSerial` is often empty).
- **Users**: an `InputUser` owns an `Arbiter` and a device assignment. The editor is user 0 with every keyboard and mouse. A new gamepad joins the first user without a gamepad. Several local players are data-ready; the policy is owner call 12.

### 6.4 Threading of sources

- **Thread-safe intake** (exploration section 7): any source may push into `RawIntake` from any thread (native channels, the drop callback on its external thread, `Input.cpp:182-189`).
- **The hop stays** (owner call 13, default): `eventWatch` translates only on the platform thread and re-posts key, motion, button, wheel and window events from SDL's raw-input thread with `postDetached` (`WinPlatform.cpp:199-224`), as today. So the SDL source pushes from one thread, its events keep one order, translation may read `_windows` and `SDL_GetMouseState` (`WinPlatform.cpp:326`) as today, and no window-id map is needed. Order between the SDL source and a native channel is intake arrival order; a capability has one source (6.1), so no capability's events are split across threads.
- **If the hop goes** (owner call 13, alternative): the platform thread and SDL's raw-input thread both push; arrival order no longer serialises key, text and pointer events of one window; translation must touch no platform state (no `_windows`; the wheel position from `SDL_MouseWheelEvent::mouse_x/mouse_y`, `SDL_events.h:493-494`, instead of `SDL_GetMouseState`); and `Input` needs a window-id map written in `captureWindow` on the platform thread and read at drain in a fiber, behind a lock. That map's lock is a new concurrency primitive: TLA+ model and stress test per the `verifying-concurrency` rule. Risk: SDL's thread rules for its mouse and keyboard state are not traced.
- **Apple main thread**: on macOS and iOS the platform affine thread must be the process main thread (input-exploration.md:186, ADR-0011 risks). An addition to the affine thread design when a port starts; nothing changes on Windows.

### 6.5 SDL 3.4.x upgrade (first plan task)

- **What changes**: `GIT_TAG release-3.2.22` (`vendor/sdl/CMakeLists.txt:68`) to the pinned 3.4.x tag (owner call 1, default `release-3.4.22`); the copied headers under `vendor/sdl/include/sdl/SDL3/`; the prebuilt binaries under `vendor/sdl/bin/`. Gains named by the exploration: "pinch, UIScene, raw-keyboard input sink, pen fixes, GameInput sensors" (input-exploration.md:168).
- **Facts** (SDL release notes): the newest tag is `release-3.4.22` (2026-12-01). 3.4.0 adds pinch events (`SDL_EVENT_PINCH_BEGIN/UPDATE/END`), UIScene and `SDL_GetPenDeviceType`, and turns `SDL_HINT_WINDOWS_GAMEINPUT` off by default. The raw keyboard sink came in 3.4.4, GameInput sensors in 3.4.10.
- **Risks**: 3.4.22 notes "Fixed text input events using UTF-16 offsets instead of code point offsets on Windows": a bug fix that aligns Windows with the other platforms; W43.8 must use code-point offsets on every platform. Other API or behaviour changes between 3.2 and 3.4 beyond the facts above are not traced. The affine thread's measured behaviour (SDL dispatches posted messages, event watch inside the move loop, re-entrant drain; affine-thread-design.md:126-128) was measured on 3.2.22 and must be re-run. The Vulkan surface path and the disabled drop events (`WinPlatform.cpp:127-128`) must still hold.
- **Done when**: the engine builds and the existing affine thread, Reflow router and editor tests pass on 3.4.x; the owner's editor run shows no regression. No input v2 code in that change.

## 7. Assets and remapping

- **Form**: `InputAction` and `InputContext` are structured assets with `@type` and `@guid` like every asset (serialization-design.md:55-57). A context references actions by asset GUID. New fields need no version (missing optional keys keep defaults); a breaking change registers a migration step (serialization-design.md:182).
- **Remap presets**: `RemapPreset { platform tag, user, context guid, Vector<MappingOverride> }`, stored apart from the shipped defaults (research input.md:46: "an override layer separate from shipped defaults"). An override replaces the binding of one mapping slot; it never edits the context asset. Remap works on actions, not keys (XAG 107, research input.md:41). Hints and labels read the active binding every time, never cached (input.md:46).
- **Before reflection v2 is accepted** (soft gate; reflection-design.md is "waiting for owner acceptance"): contexts and actions are built in code (the editor's shortcut and viewport contexts, test contexts) and saved through hand-written `X.Structured.cpp` serialisers. Presets load and save the same way.
- **What waits**: editing actions and contexts in the property panel (needs `TypeMeta.fields`, reflection-design.md:269), and reflected asset references (reference fields are out of reflection v2, reflection-design.md:224). Text presets (`.hg.yaml`) wait for serialisation section 14, which is a proposal.

## 8. Recording and injection

- **Raw boundary** (owner call 15, conflict C8): the `Recorder` taps the drained batch at `InputTick`, after the swap and before the UI context and the context set run. The batch holds the engine `RawEvent`s exactly as SDL or a native channel produced them, in arrival order, so the recording is in the engine's own types, survives an SDL upgrade and covers side channels too; the drain knows the frame index the file form needs. Injected events are recorded too, marked `SourceKind::eInjected`.
- **Action boundary**: the `Recorder` taps `ActionStream` at the end of `InputTick`.
- **Injection**: the `Injector` pushes recorded or scripted `RawEvent`s into the same `RawIntake` with `SourceKind::eInjected`, or writes `ActionStream` entries after the arbiter. Never OS input.
- **Identity** (owner calls 16, 17): an action is recorded by its `ActionId`, a context by its id and priority. Default: `ActionId` and the context id are asset GUIDs from the start; actions and contexts built in code before assets exist (section 7) declare a GUID constant beside their name, so recordings and the W39.4 hash stay valid when they move into assets.
- **File form** (Proposal, own format is owner call 18): one flat binary stream. A header (magic, format revision, engine build id, user count, the active context set at start as `{ context GUID, priority value }` pairs, the step mode), then per drained frame `{ frameIndex, drainTime, count, RawEvent[] }`. The action log is a second stream of `{ frameIndex, ActionId, state, value, first, last }`. This is not the `access::Layout<T>` path of serialization-design.md:17-20; it follows that path's rules (flat, schema work once per stream, proven free of undefined behaviour, reader fuzzed against damaged input).
- **Determinism**: replay drains the recorded events at the recorded frame boundaries, and triggers use source times, so the arbiter sees the same input in the same frames. The UI context needs the same widget tree, focus and layout. Context pushes and pops by tools are a result of actions, so they replay too; pushes from outside (a modal raised by background work) are not allowed to happen during a test (uikit-design.md:380 already says background work never raises a modal).
- **Editor replay fixture**: one window of fixed size (the `Engine.Reflow.Test/RouterFixture.hpp` pattern), a fixed tree of an `InputText` and an editor `Viewport` with a camera actor in an empty scene, the `ui` and `viewportTool` contexts pushed by the widgets as in section 5.2, no renderer and no swapchain, and layout run once before the first frame. Whether `Viewport` can be built and laid out without a renderer is open check 6; it gates steps 5 and 7 of section 12. Fallback if it cannot: a test surface widget with the viewport's input handlers and context pushes, and the real viewport covered by the owner's editor run.
- **Hash compare**: FNV-1a over the action stream in canonical form (frame index, `ActionId`, state, value quantised to 1e-6). Same hash after replay = W39.4 "Done when".
- **Seams named only**: S54 (in-editor test automation) drives the `Injector`; S59 (determinism and replay) owns replay files for game sessions and the deterministic step mode.

## 9. Threading and latency

```hg-diagram
flowchart LR
    T0["t0 source time<br/>(SDL ns / WM time)"] --> T1["t1 intake push<br/>(platform or SDL thread)"]
    T1 --> T2["t2 drain<br/>InputTick"]
    T2 --> T3["t3 action delivery<br/>end of InputTick"]
    T3 --> T4["t4 gameplay consume<br/>ActorTickPrePhysics"]
    T4 --> T5["t5 present"]
```

- **Pump**: the platform affine thread as built (section 2.3). It blocks in `MsgWaitForMultipleObjectsEx` and wakes on input or a posted message.
- **Intake** (builder's call 2): the guarded vector with swap-on-drain stays (`Input.cpp:75-79`); the drain holds the lock only for the swap. Element type becomes `{ RawEvent, u64 pushNs }` by value, no `uptr` per event. Today's lock is a `std::mutex` (`Input.hpp:56`) taken inside a fiber task at the drain, against the house convention (SpinMutex in fibers); it becomes the house `SpinMutex` (`Engine.Common/Concurrent/SpinLock.hpp:11`). Both the lock swap and any later lock-free queue (only if the latency run shows contention) are concurrency changes: each comes with a TLA+ model (`RawIntake.tla` + `.cfg` beside the source) and a stress test (many pushing threads against the drain), per the `verifying-concurrency` rule. `tryBufferEvent` is deleted.
- **Drain**: once per frame at `InputTick`: swap, keep arrival order (no sort; source times only feed trigger durations), run the UI context and the context set, publish `ActionStream`, then deliver. The stage's writes stay `Input`, `WindowManager`, `Registry` (`InputTickStage.cpp:44-48`).
- **Measurement points** (builder's call 15): `t0` is the event's `SourceTime`; `t1` is `pushNs`, stamped by `RawIntake::push` under the intake lock and stored in the intake entry beside the event (not in `RawEvent`); `t2` and `t3` are read by the drain. All histogram writes happen at the drain, inside `InputTick`, so there is one writer and no race with the platform thread. `t4` needs a gameplay consumer: none exists in W39, so `t4` comes only from the owner's Profiling run, where a probe consumer in a test game stamps the frame time at which it reads a marked action from the stream in `ActorTickPrePhysics`.
- **Measurement**: `t0` to `t3` per event and `t0` to `t4` for gameplay actions, as histograms (p50, p99) in the existing timing and observability path. Exploration section 7: "Measure from the source timestamp to the Input stage drain, and to action delivery" (input-exploration.md:187). Numbers only from RelWithDebInfo or Profiling builds; Debug numbers are never reported. A unit test that sets `t0` itself and drains at once measures processing cost only; it logs the number and asserts nothing about time.
- **Proposed bounds** (owner call 19): event-to-gameplay (`t0` to `t4`) p99 at most one frame period plus 2 ms at the running frame rate (18.7 ms at 60 Hz), and the engine share (`t0` to `t3`) p99 at most one frame period plus 2 ms as well, since it contains the same wait for the next `InputTick`; the processing part (`t2` to `t3`) p99 at most 1 ms. All on an optimised build. Reason: the backend share is below 1 ms (input-exploration.md:62,187), so the wait for the next `InputTick` (up to one frame) dominates; 2 ms covers pump wake-up and the stage itself. Fixed-step consumption adds up to one step (engine-loop-exploration.md:256) and is measured separately, not part of these bounds. End-to-end to photons needs the hardware run (ADR-0011 risks); software numbers are not the final truth (research input.md:19).

## 10. Migration of `InputService` and the editor bindings

1. **Enums first, source compatible**: `KeyboardEvent::_key` becomes `Key`, `_modifier` becomes `KeyMod`, `MouseButtonEvent::_button` becomes `MouseButton`, and the motion mask becomes a `MouseButtons` set. Every literal of section 2.1 is replaced in the same change. `Key` values for printable keys are Unicode code points, so `'a'` comparisons migrate by wrapping, not by rewriting (builder's call 1). The old event classes are kept; they are built from `RawEvent` at drain and still drive the router.
2. **`InputBindingProvider` and `InputService`**: the "General" list becomes the application-scope shortcut context with one mapping, Ctrl+S to `editor.save`. Its triggered handler calls the same invoke lambda (`InputServiceInit.cpp:24-44`) until W45.1 replaces it with the action registry. The provider widget is replaced by the application-level `ShortcutScope` (section 5.1). `InputService`, `InputBinding` and `InputBindingList` are deleted at the end of W39.2 with their tests moved (`Editor.UI.Service.Test/Input.cpp` becomes context tests). Renaming instead of deleting, or keeping it as a context, is owner call 2.
3. **Hard-coded keys**: the viewport's fly keys, boost, Escape-blur and right-drag look become the `viewportTool` context (`CameraMove` Axis3 from WASDQC with negate and swizzle, `CameraLook` Axis2 from pointer delta while right-held, `CameraBoost` bool, `CameraZoom` Axis1). `EditorSceneViewport`'s `n` becomes a viewport-scope shortcut. Router Tab and Escape stay in the router (settled model).
4. **What the editor shortcut list becomes**: shortcut contexts per scope (application, window, panel, widget), each an `InputContext` whose actions are editor actions. Ctrl+S, Ctrl+Shift+S and Ctrl+W (uikit-design.md:347-349) move into them when W43.13 binds them. Menus and the Ctrl K palette show the active binding from the context (editor-ui-design.md:330).

## 11. Tests and measurements

| Target | Test | Where |
|---|---|---|
| #119 consumption | Section 5.3 table, steps 1-5, with the router fixture; gamepad events pushed into `RawIntake` directly (builder's call 11) | `Editor.UI.Test` (uses `Engine.Reflow.Test/RouterFixture.hpp` pattern) |
| Arbiter rules | priority order; equal priority by `pushSeq`; per-action consumption; `ConsumeAll` blocks unmatched input; handle drop removes the context | `Engine.Input.Test` |
| Triggers and modifiers | hold by source time, tap, chord, blocker; WASD to Axis2; dead zone | `Engine.Input.Test` |
| W39.2 "Done when" | editor, viewport, gizmo drag placeholder and a game context together; typing never moves the camera; `Engine.Input` links and imports no `Support.*` (grep gate in review, section 6.2) | `Editor.UI.Test`, review |
| #119 / W39.3 devices | injected gamepad axis, pen batch with pressure and a pinch gesture each drive an action through the same arbiter | `Engine.Input.Test` |
| W39.3 hardware | gamepad, pen, touch pinch on real devices | owner run (no OS input injection by agents) |
| #119 / W39.4 replay | record a scripted editor session at the raw boundary, replay through the `Injector`, same action-stream hash; fixture of section 8 | `Editor.UI.Test` |
| Recording round trip | raw stream written and read back byte-identical | `Engine.Input.Test` |
| #119 latency | `t0`-`t3` histograms recorded at the drain; processing cost logged by a unit test, no time assertion; bounds of section 9 checked on RelWithDebInfo; `t0`-`t4` from the owner's run with the probe consumer | Profiling run; hardware end-to-end per S59 evidence rules |
| SDL upgrade | existing affine thread, router and editor tests on 3.4.x | existing suites |
| Intake lock | `RawIntake.tla` model checked; stress test of many pushers against the drain | beside the source, `Engine.Input.Test` |

Seams for consumers, named only: S44 (picking, gizmos) pushes `toolCapture` and reads `CameraLook` and pick actions; S54 drives the `Injector` and reads the recorder.

## 12. Migration order and gates

| Step | Work | Hard gates | Soft gates |
|---|---|---|---|
| 0 | Design acceptance | owner | |
| 1 | SDL 3.4.x upgrade (6.5) | 0, owner call 1 | |
| 2 | Own enums, `RawEvent` with source time, translation; literals replaced (10.1) | 1, owner call 3 | |
| 3 | Source registry, intake by value with `SpinMutex` (model and stress test), Win32 registration; include removed (6.2) | 2, owner call 13 | |
| 4 | Actions, modifiers, triggers, contexts, arbiter, `ActionStream`, priorities, inspector dump | 2, owner calls 4, 11, 14, 16 | |
| 5 | UI routed context, viewport tool context, gizmo placeholder, `ShortcutScope` and shortcut contexts, `InputService` removal; consumption test (W39.2 done) | 3, 4, owner calls 2, 5, 6, 7, 8, 9; open check 6 | W45.1 action registry. W43.7 is merged (tree contexts, `bd1bb737f`); nothing of it is waited for |
| 6 | Gamepad, pen, touch, side channels; assets and remap presets (W39.3) | 5, owner calls 10, 12 | reflection v2 (W09.1) for reflected editing; serialisation section 14 for text presets |
| 7 | Recorder, injector, hash test (W39.4) | 5, owner calls 15, 16, 17, 18; open check 6 | S54, S59 designs |
| 8 | Latency instrumentation and bound check | 4, owner call 19 | hardware run (S59 evidence rules) |

Text input events depend on W43.8, which owns the text core; W39.2 only reserves `TextData` and the routing rule.

## 13. Layering and names

- `Engine.Platform`: raw event types, enums, `InputSource`, `InputSourceRegistry`, `RawIntake`.
- `Engine.Input`: actions, modifiers, triggers, contexts, `ContextPriorities`, `Arbiter`, `ActionStream`, `Recorder`, `Injector`, drag-drop interfaces, the `Input` core module. `Engine.Input.Schedule` keeps the stage.
- `Support.Platform.Win32`: the SDL source (it already owns translation). `Support.Input.Win32`: native side channels and drag and drop, registered from the composition root.
- `Engine.Reflow`: unchanged contract; it reads the old event classes, then the enums.
- No new "Service". `Input` is a core module in the loop; the arbiter is not a scene system either, because it is per user, not per scene.

## 14. Conflicts

**C1. #119 versus Q39.1 and ADR-0011.** #119 says: "raw events (SDL3 now; native Win32 later behind `Engine.Platform`, removing the direct `Support.Input.Win32` include)" and lists "Left for later: native Win32 backend". Q39.1 says "SDL3 (3.4.x) stays the base backend on every platform; native code only as capability side channels with evidence" (input.md:74), and ADR-0011 rejects "Full native backend per platform" (adr/0011:30-42). This design follows the ruling: no native Win32 backend is planned, later or now; only side channels. Answered by Q39.1 and ADR-0011; the owner may update the #119 text.

**C2. `InputService` and the Service rule.** The rule: "'Service' stays reserved for something that is detached from the core cycle of the engine loop" (actor-system.md:207; NAME-2, coding-standard-design.md:84). `InputService` (`Editor.UI.Service/Input/InputService.hpp:13`) is used from `InputBindingProvider::invokeOnKeyDown` inside the router, so inside `InputTick` (`InputBindingProvider.cpp:57-85`; task-graph-design.md:330). Its whole family derives `UiService` (`Editor.UI.Service/UiService.hpp:4`). The design removes `InputService` rather than renaming it. Owner call 2.

**C3. Work page placement versus exploration section 7.** Work page: "`Engine.Platform/InputBackend.hpp` with `Support.Input.Win32` and the SDL backend registering" and `Engine.Input/{RawEvent,...}` (input.md:40). Exploration: "Capabilities, not one monolithic backend. `Engine.Platform` registers input sources per capability" (input-exploration.md:181). This design uses per-capability sources and places `RawEvent` in `Engine.Platform`. Both placements link without a cycle (link lines in owner call 3). Owner call 3.

**C4. Who owns the binding table.** Work page: "`InputService` becomes a context" (input.md:11). Uikit: "The binding table itself is W45.1; until then W43.13 binds Ctrl+S, Ctrl+Shift+S and Ctrl+W directly at their scopes" (uikit-design.md:390), and "Execution and undo belong to Actions v2 (W45.1); key routing to the input work (S39)" (uikit-design.md:199). This design splits it: S39 owns key-to-action mapping (shortcut contexts), W45.1 owns the command registry and execution. Owner calls 2 and 5.

**C5. Naming note (one side only, not a conflict): the gizmo capture band.** #119: "gizmos push a capture context during a drag". This design names the band `toolCapture`, because brushes and other tools capture the same way. Builder's call 4; no ruling touched.

**C6. Who pushes the UI context.** #119: "Arbitration: uikit focus and hover push a context; the editor viewport pushes a tool context". Work page: "`InputContext` | [...] pushed and removed at runtime by UI focus, editor viewport hover or capture, gizmo drag, gameplay" (input.md:34), and for S43 "Pushes the UI context" (input.md:16). This design: the router is one routed context at `ui`, pushed once at editor boot; focus and hover decide consumption inside it (section 5.1). Owner call 5.

**C7. Where a context's priority lives.** #119: "contexts (`InputContext { priority, mappings, consume policy }`)". Work page: "`InputContext` | Asset: `{ priority, mappings: raw → action, consumePolicy }`" (input.md:34). This design: `InputContext { _name, _mappings, _consumeAll }` (section 3.3) and the priority given at push in `ActiveContext`. Owner call 4.

**C8. Where the raw recording taps.** #119: "Recording of raw events at the SDL boundary and actions at the action boundary". Work page: "Records raw events at the backend boundary" (input.md:37). This design: the recorder taps the drained batch at `InputTick`, which holds the events as the boundary produced them but is reached one frame boundary later (section 8). Owner call 15.

**C9. Does a modal block a play session's gamepad.** Q39.2: "a modal context must say explicitly that it consumes everything". Uikit: "While a modal dialog is open, pointer and key input to every window is blocked except the dialog's own subtree" (uikit-design.md:378) and "background tasks, toasts, progress and a running play session continue; only user input is blocked" (uikit-design.md:382). Neither says whether a gamepad driving the play session is "user input" to be blocked. Owner call 9.

## 15. Owner calls

Each call names its options with their cost and a default. Gates in section 12.

1. **SDL upgrade pin.** What: which 3.4.x tag the upgrade (6.5) pins. Sources: ADR-0011 "The engine moves from SDL 3.2.22 to 3.4.x before W39.1 is implemented"; Q39.1 "SDL3 (3.4.x)"; neither names a tag. Options: (a) `release-3.4.22`, the newest (2026-12-01): includes the raw keyboard sink (3.4.4), GameInput sensors (3.4.10) and the Windows text-offset fix (3.4.22); cost: newest tag, shortest field time, and the 3.2 to 3.4 changes beyond the listed facts are untraced. (b) An older 3.4.x (for example 3.4.10): longer field time; cost: misses the text-offset fix W43.8 wants, and a second upgrade later. Default: (a). Reason: W43.8 needs the fix, and the upgrade's Done-when re-runs the affine thread and router tests either way. Gates step 1.
2. **`InputService` (C2, C4).** What: delete it, rename it, or make it a context. Sources: actor-system.md:207, coding-standard-design.md:84, `InputService.hpp:13`, work page "`InputService` becomes a context" (input.md:11). Options: (a) delete in W39.2; its one binding moves into the application shortcut context (section 10); cost: tests move, no compatibility shim. (b) Rename to `InputBindingRegistry` and keep it as the store of shortcut contexts; cost: a second owner of shortcut data beside the scopes, and the store still needs a lookup by scope. (c) Make it a context, as the work page says: the "General" list becomes one `InputContext` pushed into the priority set; cost: shortcuts would then sit in the priority set beside `ui`, so a shortcut could fire for a key that a focused text field should get, against the settled scope order (uikit-design.md:390), unless the context sits below `ui`, where it sees only unconsumed keys and loses the innermost-scope order. Default: (a). Reason: it runs in the loop, so it may not keep "Service", and after migration it has no job left; (c) is what (a) does inside the scope tree instead of the set. Gates step 5.
3. **`RawEvent` and enums placement (C3).** Sources: input.md:40; input-exploration.md:181; ADR-0011 "`Engine.Platform` registers input sources per capability". Link facts: `Engine.Input` links `Engine.Platform` (`Engine.Input/CMakeLists.txt:16`); `Support.Platform.Win32` links `Engine.Input` (`Support.Platform.Win32/CMakeLists.txt:9`) and `Support.Input.Win32` links both (`Support.Input.Win32/CMakeLists.txt:17,19`). So both options link without a cycle once `Engine.Input/CMakeLists.txt:4` is dropped. Options: (a) `Engine.Platform` holds `RawEvent`, the enums, `InputSource`, `InputSourceRegistry`, `RawIntake`; cost: `Engine.Platform` grows an input part, and every bundle that uses `Key` imports `Engine.Platform`. (b) The work page placement: `RawEvent` and the enums in `Engine.Input`, only `InputBackend.hpp` in `Engine.Platform`, and the Support bundles push into `Engine.Input` as `Support.Platform.Win32` already does today; cost: the registry in `Engine.Platform` cannot name `RawEvent`, so the source interface pushes through an `Engine.Input` type the platform cannot see, or the registry moves to `Engine.Input` too. (c) A new small `Engine.Input.Raw` bundle below both; cost: one more bundle. Default: (a). Reason: the registry and the sources then share one vocabulary in one bundle, and ADR-0011 puts registration in `Engine.Platform`. Gates step 2.
4. **Context priority at push or in the asset (C7).** Options: (a) priority at push (`ActiveContext`, section 3.3); cost: the asset does not say its band, so every pusher names a constant, and a mis-band is caught only in review. (b) Priority in the asset, as #119 and the work page write; cost: the asset stores a number or a constant name, Q39.2's named constants must then be resolvable from data, and one context cannot be reused at two bands. Default: (a). Reason: Q39.2 wants named constants in one code table; (a) keeps numbers out of data. Gates step 4.
5. **The router as one routed UI context (5.1, C6).** Options: (a) one routed context at `ui`, pushed at editor boot; focus and hover decide consumption inside the router; cost: the arbiter has one non-mapping context kind, and the inspector shows the UI as one entry. (b) #119's wording: uikit focus and hover push contexts into the set (a focused widget or hovered panel pushes its own mapping context on focus or hover enter, pops on leave); cost: the set changes on every focus and hover move, the scope walk the router already does (uikit-design.md:390) is done a second time by priority, and text editing keys would need mappings to be consumed, which is a second input path next to the router (uikit-design.md:289). Default: (a). Reason: it keeps the settled router unchanged and "never two input paths". Gates step 5.
6. **Unhandled keys consumed by the UI context.** What: a key that reaches no handler in the routed tree. Options: (a) consumed unless the focus target is a pass-through surface (a viewport); cost: a game context never sees keys while a non-viewport widget has focus, even keys nothing used. (b) Passed down to lower contexts; cost: a key typed into a panel with no handler reaches `viewportTool` or gameplay, which breaks "typing never moves the camera" whenever a field does not consume a key (Escape, function keys). Default: (a). Gates step 5; #119 test step 2 depends on it.
7. **`WindowManager` listeners return `EventReply`.** What: the API change that lets the arbiter read consumption. Today `WindowManager.cpp:56-123` registers `void` `GlobalEventEmitter` listeners. Options: (a) the listeners return `EventReply` (the router already computes one per route); cost: the emitter's listener signature for input events changes, and every input listener is touched. (b) The arbiter calls the routes directly and `WindowManager` stops subscribing to input; cost: `WindowManager` gains a public route entry and loses its subscription, so its setup changes. Default: (a). Reason: smallest change at the place that already has the reply. Gates step 5.
8. **Escape during a tool drag (5.2).** Options: (a) while the viewport holds a `toolCapture` handle, its Escape handlers return `eUnhandled`, `toolCapture` maps Escape to `DragCancel`, the viewport stays focused; cost: a behaviour change in `Viewport.cpp:531-536,590` (Escape no longer always blurs) and the viewport must know whether it holds a drag. (b) Keep the blur: Escape blurs and is consumed by `ui`; the blur clears `eKey` from `viewportTool`, the gizmo drops its handle, and the drag gets `eCancelled` by the removal rule (4.2); cost: no code change, but every drag cancel also leaves the viewport, and the next `w` is consumed by `ui` (no `CameraMove`) until the user clicks back. Default: (a). Reason: cancel-and-stay is what a drag cancel means to users; the change is confined to the viewport. Gates step 5.
9. **Does an editor modal block a play session's gamepad (C9).** Options: (a) yes: `modal` has `ConsumeAll::eYes` for every input class; cost: a play session's pawn stops while a save dialog is open. (b) No: the modal consumes keyboard, pointer, wheel, pen and touch, and passes gamepad to `gameplay`; cost: Q39.2's "consumes everything" then needs a per-class `ConsumeAll`, which must be stated explicitly in the modal context, and a gamepad cannot answer the dialog anyway (no UI navigation by gamepad in W39). Default: (a). Reason: the simplest reading of Q39.2; modals are raised only by user actions (uikit-design.md:380), so the stop is short. Gates step 5.
10. **Pressure as its own action.** Source: work page cross-reference "`Axis3D` plus pressure value type" (input.md:18). Options: (a) no fourth value type; pressure is an `eAxis1` action fed by the same pen batch, sample-aligned with the position action; cost: brushes read two actions and align them by sample time. (b) An `eAxis3Pressure` value type; cost: a value type outside #119's four, and tilt and rotation would want the same, so the type set grows. Default: (a). Reason: keeps four value types and lets tilt and rotation work the same way. Gates step 6.
11. **Key binding by scancode or key.** Source: exploration section 7 "Own key, scancode, modifier and button enums". Options: (a) each binding says which: gameplay and viewport-fly mappings bind `Scancode` (physical WASD on any layout), editor shortcuts bind `Key` (Ctrl+S follows the layout's S); cost: two binding kinds, and remap presets must keep the kind. (b) `Key` everywhere; cost: WASD moves on AZERTY need a per-layout preset. (c) `Scancode` everywhere; cost: Ctrl+Z and Ctrl+S follow the US position, not the printed letter. Default: (a). Reason: matches what users expect for movement against menus. Gates step 4.
12. **Local users in W39.3.** Source: research input.md:28 (Unity's per-device scheme model). Options: (a) the data model carries N users; W39.3 builds user 0 plus first-free gamepad assignment, no split-screen join flow; cost: a split-screen game needs a later join flow. (b) Build the join flow (press-to-join, per-user device pairing, user removal) in W39.3; cost: about one more task plus tests, with no consumer before a split-screen game exists. (c) One user only, no `InputUser`; cost: a data-model change later. Default: (a). Reason: the editor and a single-player game need one user, and (a) keeps the model ready. Gates step 6.
13. **Platform-thread hop for SDL input events (6.4).** What: this changes the threading of the affine-thread model if (b) is chosen. Options: (a) keep the hop (`WinPlatform.cpp:199-224`): translation stays on the platform thread; cost: events from SDL's raw-input thread wait for a posted message (one wake of `MsgWaitForMultipleObjectsEx`), not measured. (b) Remove it for input events: they are translated on whichever thread runs the watch; cost: two pushing threads break one order of key, text and pointer events; translation must touch no platform state (no `_windows`; no `SDL_GetMouseState`, `WinPlatform.cpp:326`; the wheel position from the event, `SDL_events.h:493-494`); a window-id map read at drain needs a lock with a TLA+ model and a stress test; SDL's thread rules for its input state are untraced. Default: (a). Reason: no measurement shows the hop costs latency, and (b) adds a primitive and an ordering risk. Gates step 3.
14. **Where a `ContextHandle` may be destroyed (3.3).** Options: (a) only inside `InputTick` (router listeners, action callbacks and the deferred actions they apply), debug-asserted; cost: a widget torn down outside `InputTick` that holds a handle must hand it to a deferred action first, and where editor widget teardown runs is not checked (open check 9). (b) From any thread: the removal mark becomes an atomic flag on the entry, read at drain; cost: a new atomic with a TLA+ model and a stress test, and the handle must not outlive the arbiter. Default: (a). Reason: no primitive; pushes and focus changes already happen inside `InputTick`. Gates step 4.
15. **Recorder tap point (8, C8).** Options: (a) the drained batch at `InputTick`; cost: the tap is one step after the boundary, so events dropped between push and drain would be missed (none are dropped today). (b) `RawIntake::push`, as #119 writes; cost: the push has no frame index, so frame markers must be pushed at every drain, and the tap sits on the multi-thread push path, so the recorder needs its own lock with a TLA+ model and a stress test. Default: (a). Reason: the file form is per frame, and (a) needs no new primitive. Gates step 7.
16. **`ActionId` identity before assets (8).** What: the id the action stream, the recording and the W39.4 hash carry for actions built in code before assets exist. Options: (a) an asset GUID from the start: each code-built action declares a GUID constant beside its name; cost: one hand-written GUID per action (about ten in W39.2) that must stay unique. (b) `fnv1a(name)`; cost: renaming an action changes its id and invalidates recordings, a 64-bit name hash can collide silently, and ids change again when actions become assets, so W39.4 recordings and hashes made before that break. Default: (a). Reason: the id survives the move to assets. Gates steps 4 and 7.
17. **Context-set identity in the recording header (8).** Options: (a) `{ context GUID, priority value }` pairs, code-built contexts declaring a GUID constant as in call 16; cost: as call 16, and the header is not human-readable. (b) `{ name, priority }`; cost: a rename breaks replay, and names are not unique by rule. Default: (a), consistent with call 16. Gates step 7.
18. **Recording file format (8).** Sources: serialization-design.md:11-20 (structured for authored data; `access::Layout<T>` and archetype layout streams for flat runtime state, "schema work happens once per stream"). The recording is not settled by those lines. Options: (a) an own flat binary stream with magic and format revision, following the Layout rules (UB-free, schema once per stream, fuzzed reader); cost: a second binary format and its own fuzzing. (b) The `access::Layout<T>` stream path; cost: `RawEvent` holds a `Variant` and `InlineAutoArray`, and whether Layout streams carry those is not checked (open check 10); if not, Layout must learn them or `RawEvent` must be flattened for recording. Default: (a). Reason: contained in `Engine.Input`; the revision header allows a move to Layout later. Gates step 7.
19. **Latency bounds (9).** Sources: #119 "within the stated bound"; input-exploration.md:62,187; research input.md:99 (no peer-reviewed methodology opened). Options: (a) `t0` to `t4` p99 at most one frame period plus 2 ms; engine share `t0` to `t3` p99 at most one frame period plus 2 ms; processing `t2` to `t3` p99 at most 1 ms; all on RelWithDebInfo. (b) Fixed numbers independent of frame rate (for example `t0` to `t4` p99 at most 20 ms); cost: too loose at 144 Hz, too tight below 50 Hz. (c) Only `t2` to `t3`, no end-to-end bound until the hardware run; cost: #119's bound then covers processing only, not the frame wait users feel. Default: (a). Reason: the frame wait dominates and the backend share is below 1 ms. A proposal only; numbers come from the owner's run. Gates step 8.

### Answered by rulings

1. **#119's "native Win32 later" (C1).** Source: Q39.1 "native code only as capability side channels"; ADR-0011 alternatives. Superseded; conflict C1 stays, and the owner may update the #119 text.
2. **Drag and drop moves out of `Engine.Input` (6.2).** Source: ADR-0011 "`Support.Input.Win32` registers; nothing includes it". API change, noted: the receiver becomes a window hook registered by `Support.Input.Win32`; `Input::captureWindow` loses its HWND code (`Input.cpp:167-178`); `Input::setup` no longer creates the sender (`Input.cpp:40-43`); the sender is handed to `Input` at registration.
3. **Enable SDL's gamepad subsystems.** Source: ADR-0011 (gamepads on SDL). Switch on `SDL_JOYSTICK` (`vendor/sdl/CMakeLists.txt:44`), `SDL_HIDAPI` (`:40`), `SDL_XINPUT` (`:32`) in W39.3, in its own build change; keep `SDL_HAPTIC` (`:43`), `SDL_HIDAPI_LIBUSB` (`:41`) and `SDL_VIRTUAL_JOYSTICK` (`:42`) off (tests inject at `RawIntake`, not through a virtual SDL device). The prebuilt binaries under `vendor/sdl/bin/` are rebuilt with the new options.

## 16. Builder's calls

1. `Key` values for printable keys are Unicode code points, named enumerators for the rest; the SDL source translates by table.
2. The intake stays a vector swap under the house `SpinMutex` instead of `std::mutex`; a lock-free queue only on measured contention. Either change comes with a TLA+ model and a stress test.
3. A play-in-editor viewport that forwards keys to the game is its own surface kind; it pushes no `viewportTool` key mappings.
4. Band name `toolCapture` instead of "gizmo capture".
5. Equal priorities resolve by later push; no assert.
6. Names: `Arbiter`, `ActionStream`, `RawIntake`, `InputSourceRegistry`, `ContextHandle`, `InputUser`, `ShortcutScope`, `InputClass`.
7. The inspector ships as a log dump and a test query in W39.2.
8. Priority values: `modal` 1000, `ui` 800, `toolCapture` 600, `viewportTool` 400, `gameplay` 200 in one engine table, gaps for game layers (Q39.2 settles named constants).
9. The arbiter processes events in arrival order, no clock sort; source times only feed trigger durations.
10. The modal context is itself routed and owns the router while open.
11. The #119 test pushes `RawEvent` into `RawIntake` directly (no `Injector`); the fixture pushes the gameplay context.
12. `ShortcutScope` is an `Editor.UI` compound widget holding one shortcut `InputContext`, providing a static `ShortcutScopeContext`, and resolving in the router's bubble (5.1); no `EventRouter` or `FocusScope` change.
13. `ActiveContext::activeFor` (an `InputClass` set) set by the pusher through `ContextHandle::setActiveFor` (3.3).
14. Held-input rules: press ownership, cancel on context removal, cancel on window focus loss, gamepad reconnect by joystick GUID (4.2, 6.3).
15. `t1` is stamped at push into the intake entry; all latency histograms are written at the drain (9).

## Open checks

1. Enhanced Input's consumption semantics at source level (research gap, input.md:100). Per-action consumption here does not depend on it, but a comparison is untraced; it needs the engine source.
2. Closed 2026-12-03: SDL 3.4 changes and newest tag (section 6.5); the pin is owner call 1.
3. Windows pinch in SDL 3.4 (exploration open item; still unknown); this design takes pinch from `WM_POINTER` on Windows either way.
4. SDL event timestamp accuracy on Windows (exploration open item; the probe failed). The resolution field carries the uncertainty until measured.
5. Pen and touch over UI panels: whether W43 routes them as pointer events. Not covered by the uikit design.
6. Whether `Viewport` can be built and laid out without a renderer or swapchain (editor fixtures, section 8). Gates steps 5 and 7; fallback in section 8.
7. `Engine.Reflow/Event/TouchEvent.hpp` exists; its contents and users were not read.
8. The trigger claim in section 3.2 (explicit, implicit, blocker; states) is not traced beyond the research page.
9. Where editor widget teardown runs relative to `InputTick` (owner call 14).
10. Whether `access::Layout<T>` streams carry `Variant` and `InlineAutoArray` (owner call 18).
11. Closed 2026-12-03: the W43.7 shortcut-scope context. Code read: W43.7 delivered typed tree contexts (`ContextProvider`, `Widget::context`), no shortcut scope; settled in 5.1 (builder's call 12).

## Not checked

- No build, spike, hardware run or SDL 3.4 trial.
- Fix round 1 (2026-12-03) read code on `large-world` for: `FocusScope.hpp`, `ContextProvider.hpp`, `Widget.hpp` contexts, `InputBindingProvider.hpp`, `Viewport.cpp:525-595`, `WinPlatform.cpp:199-224,320-328`, `vendor/sdl/CMakeLists.txt:28-46`, the three input CMake files. Not checked: whether `SpinMutex` (`std::atomic_flag`, `SpinLock.hpp:11`) already has a model; SDL's thread rules for its input state.
- Not read: `Support.Input.Win32` sender and data-object sources, `Engine.Platform/NativeWindow.hpp`, `Editor.UI.Test/InputTest.cpp`, `Engine.Input.Schedule/CMakeLists.txt`, the viewport's camera-controls struct.
- Enhanced Input, Unity and Steam claims are taken from the research page (plan/research/input.md), not re-read at their sources.
