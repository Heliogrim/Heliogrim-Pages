# Research: Input System

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/input.md) and [work packages](../work/input.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W39.1 (design: actions, contexts, arbiter, recorder, remap presets), W39.3 (gamepad, pen, touch, remap presets) and Q39.2 (resolved: prioritised set). Also feeds S56 (prediction inputs) and S59 (replay).

Closed, summarised only: **W39.0 / Q39.1** ([Input backends exploration](../../architecture/input-exploration.md), [ADR-0011](../../adr/0011-input-backend-sdl3-base.md)): SDL3 (3.4.x) is the base backend on every platform; native code only as capability side channels (Windows raw mouse deltas, pen history, `WM_POINTER` touch). SDL's gamepad stack already covers HIDAPI drivers, Steam Input cooperation and per-platform fallbacks. Not re-researched. Already covered elsewhere and linked, not repeated: Enhanced Input basics and SDL3 events ([simulation sources, section 6](../sources/research-simulation.md)), prediction and lag compensation ([networking research](networking-mmo.md)).

Note: source pages were read through a fetch tool that summarises the page body; "full" below means the page body was returned and checked, not a PDF read end to end.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Action and context model | Prioritised contexts with per-action consumption; value types; modifiers and triggers split (Enhanced Input) | Steam-style action-set layers as a naming/structuring idea for contexts | Control-scheme groups per device type (Unity) once gamepad and KB/M presets exist | Per-game full custom rebind UI for Steam builds (Steam configurator does it) |
| Rebinding and accessibility | Remap actions not keys; overrides stored apart from defaults; digital alternative for every analog action; hold/toggle and sensitivity options; labels follow bindings | Macro or chord-to-single-button remap | Switch/assistive-device schemes, mobile touch-target rules | Fixed-key schemes |
| Latency measurement | Own per-stage timestamps (source event, drain, action, sim, present); end-to-end camera/photodiode run on hardware | NVIDIA Reflex markers as optional integration | Reflex SDK licence and marker docs | Software-only "input lag" numbers as final truth |
| Haptics and adaptive triggers | Capability query plus plain rumble through SDL | `SDL_SendGamepadEffect` raw reports for DualSense triggers | Per-platform native trigger APIs (Apple), GameInput haptics | Designing the action layer around haptics |
| Input for networked prediction | Tick-indexed input commands, redundant resend of unacked inputs, source timestamps | Playout buffer with small fixed delay for remote inputs | Source-style cmd handling; Overwatch command frames (body unread) | Lockstep or GGPO rollback for the MMO world |
| Platform input APIs | SDL3 base (closed) | GameInput as Windows side channel (haptics, timestamps) | Steam Input API when shipping on Steam | DirectInput, bare XInput |

## Action and context mapping models (Serves: W39.1, Q39.2)

- Enhanced Input: several mapping contexts per local player, each added with a priority; when several map the same action "the highest priority will be considered and the others ignored". The doc page does not describe consumption flags in detail (gap). Matches the ruled prioritised set; the ruling's "named constants" caveat is not addressed by Epic's page.
- Modifiers run in sequence on the raw value before triggers (negate, swizzle, dead zone, smoothing); WASD to one 2D action is negate plus swizzle per key. Triggers are explicit, implicit or blocker; blockers override all; states Started, Ongoing, Triggered, Completed, Canceled. Hold defaults to 1.0 s with a one-shot flag. This is the model already in the work page's code design; it is validated, not contradicted.
- Unity Input System: composites (1D, 2D, 3D, one/two modifier) are stateless and pull from part bindings; groups per binding tie bindings to control schemes (device types), and `PlayerInput` picks a scheme from the joining device. Useful as the "which preset applies to this device" model.
- Steam Input: actions declared in a manifest (`game_actions_<AppID>.vdf`), grouped in action sets with layers on top of a parent set (activate/deactivate per controller). Limits 16 analog and 128 digital actions per game. Stick/pad/gyro actions come as `absolute_mouse` (deltas, required for camera) or `joystick_move` (-1..1). The page advises a dedicated Menu set for accessibility. Layers are the same idea as additive contexts.
- Common shape across all three: named actions with value types, grouped sets, runtime enable/disable, a per-device or per-user preset layer. No source describes editor-versus-game arbitration (confirmed gap, as in the topic page).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| UE Enhanced Input docs [1] | current, vendor docs | full | Should | Contexts with priority, modifiers, triggers, injection API; fits the ruling and the design table |
| Unity Input System, bindings [2] | v1.11 manual | full | Can | Composites and control-scheme groups; override model is a good remap reference |
| Steam Input getting started [3] | current, Valve docs | full | Can | Action set layers and menu-set advice; API itself only if shipping on Steam |
| Steam Input gamepad emulation [4] | current, Valve docs | full | Revisit | Relevant when Steam is a target; SDL already has the cooperation hint |

## Rebinding UX and accessibility (Serves: W39.1, W39.3)

- XAG 107: remap "actions instead of individual controls" so a two-button action can become one button; players should be able to assign an action to any input rather than only swap; remap analog and digital, invert each stick axis separately, and allow remapping Esc on PC; in-game remap even where the platform has its own.
- Barriers beyond remapping: speed, complexity (simultaneous or ordered combos) and duration (long holds). Mitigations named: game speed control, toggles and auto-holds, quick-tap versus press-and-hold choice, alternative for QTEs.
- Every analog use needs a single-press digital alternative; UI navigable by single non-simultaneous presses; keyboard alone must reach start, settings, play and exit; labels in hints and tutorials must reflect remaps; pointer activation on the up event with a cancel path unless the action is essential on down (shooting).
- Sensitivity per analog source (sticks, triggers, wheels, mouse), with at least plus or minus 50 % of default. Touch targets: 15 mm phones, 24 mm tablets, customisable size and position.
- Game Accessibility Guidelines list the same at levels: basic remap and sensitivity; intermediate macro system, avoid holds, avoid simultaneous and repeated input, more than one input device; advanced simple schemes for assistive devices and timing alternatives.
- Mapping to design: action-level remap needs presets that can map one action to a single input, trigger variants selectable per action (hold versus toggle, tap versus hold) as player settings, an override layer separate from shipped defaults (Unity saves overrides apart from the actions), and glyph lookup that is never cached (Steam advises per-frame origin lookup so prompts update after a rebind). Editor tools (S44) should reuse the same model.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Xbox Accessibility Guideline 107 [5] | 2026-11 revision, Microsoft Learn | full | Should | Concrete, testable requirements for remap, digital alternatives, sensitivity |
| Game Accessibility Guidelines, full list [6] | gameaccessibilityguidelines.com | abstract | Should | Tiered checklist; use as acceptance list for W39.3 presets |
| Unity binding overrides and interactive rebinding [2] | v1.11 manual | full | Can | Capture-next-input rebind with highest-magnitude winner, cancel control, JSON overrides |
| Steam Input `ShowBindingPanel` and glyphs [3] | Valve docs | full | Revisit | Offloads rebinding UI on Steam; glyph fallback `TranslateActionOrigin` is a good pattern |

## Input latency measurement (Serves: W39.1 scheduling note, exploration open item "hardware end-to-end run")

- Reflex describes latency split into input, simulation, render submission, driver, render queue and GPU render, reported from developer-inserted markers (page does not list marker names, LDAT or the flash indicator; SDK docs inside the download needed). Access is via Streamline (open source, licence not named on the page) or a standalone SDK for Windows and NVAPI; licence terms unknown, so not vendorable on current evidence.
- Heliogrim already has measured software numbers for keyboard (0.3 ms p50) and relative mouse (0.08 ms p50) through SDL with injected input ([exploration, section 3](../../architecture/input-exploration.md)); those exclude USB polling, OS queueing and display scanout. A methodology page with peer-reviewed numbers was not reachable (see gaps).
- Method implied by sources and the engine's own stages: timestamp at source (SDL event timestamp or `WM_INPUT` time), at pump drain, at action resolution, at simulation consume and at present; end-to-end only by external capture (photodiode or high-speed camera). Keep it on RelWithDebInfo or Profiling builds, never Debug (house rule).

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| NVIDIA Reflex [7] | developer page | abstract | Revisit | Stage breakdown is a good template; licence and markers unverified, vendor-specific |
| Input backends exploration, section 3 [14] | 2026-11-09, internal | full | Should | Own baseline numbers to extend with the hardware run |

## Gamepad haptics and adaptive triggers (Serves: W39.3)

- SDL3 exposes `SDL_RumbleGamepad`, `SDL_RumbleGamepadTriggers`, `SDL_SetGamepadLED` and `SDL_SendGamepadEffect` (custom report); capability depends on controller and OS and is queried through `SDL_GetGamepadProperties`. The wiki category page gives no durations or ranges; per-function pages and `SDL_haptic.h` not read.
- Apple `GCDualSenseAdaptiveTrigger` modes (feedback, weapon, vibration, slope; ten positional zones, values 0..1; iOS 14.5+, macOS 11.3+, slope and zones 15.4+) and a read-back `status` for syncing events. The fetched page body was empty; these details come from the fetching model's recall, so treat as unverified until the Apple page is read.
- GameInput (Microsoft) is a lock-free, thread-safe API with one time base across keyboard, mouse, gamepad and raw devices, with haptics, sensors and force feedback, via NuGet on PC from Windows 10 19H1. It is a candidate Windows side channel for haptics and device timestamps; a redistributable licence check is needed (NuGet package, licence not read).
- The action layer should not carry haptic assets in W39.3; haptics are an output capability queried per device.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| SDL3 gamepad category [8] | wiki, zlib licence | abstract | Should | Rumble and trigger rumble through the existing backend, capability-gated |
| Apple GCDualSenseAdaptiveTrigger [9] | Apple docs | listed | Revisit | Needed only with an Apple port; body not verified |
| Microsoft GameInput overview [10] | 2026-10 GDK docs | full | Revisit | Windows side channel candidate after the SDL 3.4 upgrade; check licence and gain against SDL |

## Input for networked prediction (Serves: W56.3, W59; cross-link [networking research](networking-mmo.md))

- Fiedler (deterministic lockstep): inputs are sampled at the start of each fixed simulation frame, indexed by frame, and sent with every unacknowledged input redundantly over UDP so loss needs no retransmit; worst case 2 s at 60 Hz is 120 inputs, about 90 bytes with delta coding (1 bit unchanged, 7 bits changed). The receiver acks the newest input and the sender trims. A playout buffer of 100 ms fixed delay with at most 4 catch-up steps per render frame was used; production would need clock-drift handling.
- Determinism needs the same fixed delta and bit-identical simulation; Fiedler states it holds only for the same machine, binary and OS. This is why lockstep and rollback do not fit a server-authoritative MMO, but the input-command part (tick-indexed, redundant, delta-coded) is reusable for client-to-server input streams and for replay (W59).
- Rocket League (Cone, GDC 2018) and Overwatch (Ford, GDC 2017) are the shipped references for prediction with input buffering; only the Overwatch abstract was read (it says the networked simulation "leverages determinism"; it does not mention input buffering or command frames). Valve's Source networking page returned 403. Already tracked in the networking research; nothing new verified here.
- Implication for the input layer only: the recorder and `ActionStream` should carry a monotonically increasing tick index and a source timestamp per sample batch (already in the exploration's consequences), so prediction code can consume actions per tick without re-timestamping.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Fiedler, Deterministic Lockstep [11] | 2014, gafferongames.com (author's own work) | full | Should (input encoding only) | Redundant unacked inputs plus delta coding; numbers are for a 6-bool input struct, not an engine action set |
| Ford, Overwatch gameplay architecture and netcode [12] | GDC 2017 | abstract | Revisit | Open in W56.1; abstract does not cover input buffering |
| Cone, Rocket League physics and networking [13] | GDC 2018 | listed | Revisit | Per networking research; read slides before use |
| GGPO-style rollback | n/a | listed | Ignore | Needs deterministic fast resimulation; server authority makes it unnecessary |

## Tension with rulings

None. Q39.2 (prioritised set with named priority constants, explicit modal consumption, inspector) is consistent with Enhanced Input; no source contradicts it. GameInput and Steam Input are side-channel candidates only, so they do not reopen ADR-0011.

## Gaps

- No peer-reviewed input-latency methodology or player-performance study was opened (candidate: Claypool et al. on latency and player performance; WPI page returned 404). Needed before claiming a latency budget.
- Enhanced Input consumption semantics and key profiles at depth; Epic's page only names priorities. Read the C++ source or the Lyra example if consumption is designed against it.
- Reflex marker names, LDAT and the flash indicator; the SDK licence.
- Apple adaptive trigger body and SDL per-function haptic pages; DualSense trigger over USB/Bluetooth without Sony SDK.
- Overwatch and Rocket League talk bodies; Valve Source page (403).
- GameInput licence and redistribution terms; whether it would beat SDL on pen or gamepad timestamps (needs a measurement spike).
- A measured hardware end-to-end run on the editor and the game loop.

## Sources

1. Epic Games. Enhanced Input in Unreal Engine. Documentation, current. https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine (proprietary engine, reference only)
2. Unity Technologies. Input System 1.11, Action Bindings. https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/ActionBindings.html (reference only)
3. Valve. Steam Input: Getting Started for Developers. https://partner.steamgames.com/doc/features/steam_controller/getting_started_for_devs (Steamworks SDK terms)
4. Valve. Steam Input Gamepad Emulation, Best Practices. https://partner.steamgames.com/doc/features/steam_controller/steam_input_gamepad_emulation_bestpractices
5. Microsoft. Xbox Accessibility Guideline 107, Input. https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/107
6. Ellis et al. Game Accessibility Guidelines, full list. https://gameaccessibilityguidelines.com/full-list/
7. NVIDIA. Reflex SDK. https://developer.nvidia.com/performance-rendering-tools/reflex (licence not stated on page; Streamline open source, licence unnamed)
8. SDL project. SDL3 CategoryGamepad. https://wiki.libsdl.org/SDL3/CategoryGamepad (zlib)
9. Apple. GCDualSenseAdaptiveTrigger. https://developer.apple.com/documentation/gamecontroller/gcdualsenseadaptivetrigger (page body not retrievable)
10. Microsoft. GameInput introduction, Game Development Kit. https://learn.microsoft.com/en-us/gaming/gdk/_content/gc/input/overviews/input-overview (NuGet Microsoft.GameInput; licence not read)
11. Fiedler. Deterministic Lockstep. Gaffer On Games, 2014. https://gafferongames.com/post/deterministic_lockstep/
12. Ford. Overwatch Gameplay Architecture and Netcode. GDC 2017. https://www.gdcvault.com/play/1024001/Overwatch-Gameplay-Architecture-and
13. Cone. It IS Rocket Science: The Physics of Rocket League Detailed. GDC 2018 (listed via the [networking research](networking-mmo.md)).
14. Heliogrim. [Input backends exploration](../../architecture/input-exploration.md) and [ADR-0011](../../adr/0011-input-backend-sdl3-base.md), 2026-11-09 (closed W39.0).
15. Heliogrim. [Simulation sources, section 6 Input systems](../sources/research-simulation.md) (Enhanced Input, SDL3 events, Unity InputEventTrace, SDL3 pen axes).
