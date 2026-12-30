# Process Roles (Design)

**Status**: Proposal, draft 2026-12-03, revised after the builder check and after verification round 2 the same day, waiting for owner acceptance. Work chunk [W58.1](work.md) (issue [#138](https://github.com/Heliogrim/Heliogrim-Engine/issues/138), system S58). Implementation is W58.2 (section 12); W58.3 (worker) and W58.4 (Linux) are named with their gates. Code read on `master` `54e630cc8` with clice and targeted reads.

Markers: **Decided** = owner ruling (work page Decisions table or a settled design named here). **Verified** = checked in code (file:line on `54e630cc8`) or traced to a primary source. **Proposal** = this document's call, open to correction. **Owner call** = listed in section 15 with a recommendation. **Builder's call** = left to the implementer (section 16). **Unverified** = stated, not checked.

Map of the W58.1 brief: point n is section n+1 (point 1 today's facts = section 2, ..., point 10 tests = section 11, point 11 migration = section 12).

## 1. Intent

Today the game process (`GameEngine`) constructs every engine module itself, including graphics, input, audio and the Win32 platform, and opens the SDL video subsystem and a Vulkan instance on every boot. Nothing can run without a GPU. This design adds a process role chosen at start, capability flags that systems query instead of the role, role compositions that pick the modules, a server loop that runs the step graph headless at a fixed tick, a worker loop seam, and an orchestration contract with a plain Kubernetes adapter first. It also moves the module choice out of `Engine.Core.Game`, so that bundle no longer links graphics or the platform backend, and plans the first Linux build of the server role.

### 1.1 Binding rulings (verbatim)

- **Q58.1 (Decided)**: "Plain Kubernetes probes and StatefulSets for the single shard now; an Agones mapping as an adapter later. The orchestration contract stays an adapter, so Kubernetes is the first target, not a hard dependency."
- **Q58.2 (Decided)**: "A Linux toolchain (clang on Ubuntu) enters CI as soon as W58.2 lands; no earlier date."
- **Standing owner rules** applied throughout: no `void*` in logic code; no exceptions; no `*_detail` namespaces; constants camelCase without a `k` prefix; "Service" only for parts detached from the engine loop, in-loop parts are `...SceneSystem`; a mechanism lives in the domain that owns the concern (process lifecycle = core, subscribers only react); the scheduler pipeline stops last, no module stop moves behind it; no new dependency without the owner (a Kubernetes or Agones client library is one); platform code behind `WIN32` guards; C++23 with one named module per bundle; perf numbers only from optimised builds; research claims traced to primary sources.

The work page Code design table is plan input, not a ruling. Each deviation from it is an owner call (section 15).

### 1.2 Covered now / left for later (#138, verbatim)

- "**Covered now:** roles, capability flags, null device, server and worker loops, orchestration contract, telemetry export, Linux server build."
- "**Left for later:** cluster membership and cell assignment (S57), Windows containers, autoscaling policies."

Also out of scope here: S53 build tooling, ACS identity work and Q-016.

### 1.3 Conflicts between issue text and rulings or settled designs

| # | Source A (verbatim) | Source B (verbatim) | Designed on | Owner call |
|---|---|---|---|---|
| C1 | #138: "Orchestration contract (ready, health, allocated, shutdown) mapped to Agones SDK or plain Kubernetes probes" | Q58.1: "Plain Kubernetes probes and StatefulSets for the single shard now; an Agones mapping as an adapter later." | Q58.1: Kubernetes adapter now, Agones as a named seam only (8.5) | none (ruling) |
| C2 | #138: "Blocked by S04." | Observability design non-goal (W04.1, not accepted): "OTLP export and server metrics (W04.3, behind S58)" | S04 is a soft gate; W58.2 provides the seam, the exporter is W04.3 | 8 |
| C3 | #138 Covered now: "telemetry export" | same non-goal as C2 | as C2 | 8 |
| C4 | Code design: "`Engine.Driver.Vulkan` device without instance or swapchain" | Code: `Engine.Driver.Vulkan` links `Engine.Graphics.Core` and is the command translator (`Engine.Driver.Vulkan/CMakeLists.txt`, `VkRCmdTranslator.cpp:30`); the device is `Engine.Graphics/Device` (`Graphics.cpp:145-146`) | Not constructing graphics (section 6) | 3, 4 |
| C5 | #138: "needs one binary that selects a role by configuration"; work page Provides: "one binary with role selection" | `Editor.Main` links 20 `Editor.*` bundles plus `Engine.Common`, `Engine.Core`, `Engine.Event` and the `Heliogrim` facade (`Editor.Main/CMakeLists.txt:3-34`) | Two binaries: editor and game (3.3) | 1 |
| C6 | World partition design 10: "render components register into the render scene system; on a server none is mounted" | `GameScene` is `Scene<physics::PhysicsSceneSystem, render::RenderSceneSystem>` (`Engine.Scene.Game/GameScene.hpp:13`) | A server scene type without the render system (6.3); finding F8 | 3 |
| C7 | Q58.1: "Plain Kubernetes probes and StatefulSets for the single shard now" | this design before verification round 2 (8.2): "The manifest is not part of W58.2"; no later chunk shipped one | The manifest is a W58.4 deliverable beside the first Linux server image (8.2) | 18 |
| C8 | Q58.2: "A Linux toolchain (clang on Ubuntu) enters CI as soon as W58.2 lands" | 10.4: the job is added right after W58.2 merges, "non-blocking (`continue-on-error`, not a required check) and expected red" | A red, non-blocking job counts as "enters CI" | 19 |
| C9 | #138 Covered now: "roles, capability flags, null device, server and worker loops, orchestration contract, telemetry export, Linux server build" | owner call 3 (no `NullDevice` in W58.2) and owner call 8 (OTLP export stays W04.3) | Amend the issue's Covered now line; #138 closes with W58.4 | 20 |

## 2. Today (point 1)

### 2.1 `GameEngine` (`Engine.Core.Game`), verified

- Imports: `Support.Platform.Win32` under `#ifdef WIN32` (`GameEngine.cpp:3-7`); `Engine.Audio`, `Engine.Graphics.Core`, `Engine.Input`, `Engine.Network`, `Engine.Physics`, `Engine.Platform` and the core set (`GameEngine.cpp:9-24`).
- Links: `Support.Platform.Win32` on Windows (`Engine.Core.Game/CMakeLists.txt:3-5`), plus `Engine.Input`, `Engine.Network`, `Engine.Physics`, `Engine.Platform`, `Engine.Audio`, `Engine.Graphics.Core` (`CMakeLists.txt:19-20`). `Engine.Graphics.Core` reaches Vulkan and the graphics bundles.
- `preInit` constructs everything itself: `WinPlatform` (`:48`; `nullptr` on non-Windows, `:50`), `ResourceManager`, `CompScheduler` (`:53-54`), root modules (`:57-61`), then `ActorModule`, `Assets`, `Audio`, `Graphics`, `Input`, `Network`, `Physics` (`:65-71`) registered as core modules (`:74-80`).
- `init`: `_platform->setup()` (`:91`), scheduler (`:94-98`), resources (`:99`), game session (`:103-104`), `setupCorePipelines` (`:108`, core, actor, scene pipelines `:405-416`), every core module `setup()` as a scheduler task (`:111-124`), sub-modules (`:126-139`). No `_storage.setup` (finding F2).
- `stop`: sub-modules forward (`:225-227`), universe removal (`:231-233`), teardown drain (`:246`), core modules (`:250-263`), composite pipeline last (`:266-276`), late drain (`:279`). Scheduler last holds.
- `shutdown`: sub-modules reverse (`:292-294`), core modules destroyed as tasks (`:304-317`), `_storage.stopIo()` (`:323`), `_platform->tidy()` while the scheduler runs (`:325-326`), resources then scheduler (`:329-330`).
- Config: `_config` default-constructed with no provider (`GameEngine.cpp:30-32`); every `getOrDefault` falls back.

### 2.2 `EditorEngine` (`Editor.Core`), differences

- Registers `SystemProvider` (`EditorEngine.cpp:38`), then editor and project providers in `preInit`.
- Calls `_storage.setup(_config)` (`EditorEngine.cpp:136`); the game does not.
- Stops sub-modules in reverse (`EditorEngine.cpp:268-270`); the game stops them forward (finding F3).
- Two sessions (editor and primary game), both removed on stop (`EditorEngine.cpp:275-285`).
- Same core pipelines (`EditorEngine.cpp:465-476`). Sub-modules `Accel`, `Reflow`, `ActionManager`, `EditorGraphicsIo`, `Editor`, `EditorUI` come from `Editor.Boot/Boot/SubModuleInit.cpp:20-37`.

### 2.3 Entry points

| | `Heliogrim.Main` | `Editor.Main` |
|---|---|---|
| Target | `make_library_project` (`Heliogrim.Main/CMakeLists.txt:3`); no bundle CMake links it, so master has no game executable | `make_app_project` APP "Editor" |
| Engine | `GameEngine` unless an initializer is set (`Heliogrim.Main.cpp:21-24`) | `EditorEngine` (`Editor.Main.cpp:26-27`) |
| Arguments | `int main()` (`:118`), none | `main()` and `WinMain` drop arguments (`Editor.Main.cpp:82-92`) |
| Results | aggregated with `&=`, returned as exit code (`:54-115`) | ignored (`Editor.Main.cpp:51-68`, finding F6) |
| Hooks | optional `USE_MAIN_THREAD_INJECTION` callbacks (`Heliogrim.Main.hpp:20-71`) | none |
| Park | `sleepFlag.wait` until `SignalShutdownEvent` (`:40-48`, `:85`) | same |

### 2.4 Does `Engine.Core` pull GFX or platform? (#138 precondition)

No. `Engine.Core` links Common, Asserts, Config, Event, Reflect, Logging, Resource.Archive (`Engine.Core/CMakeLists.txt:7`) and privately Async, Serialization, ACS, Level, Scene modules (`:10`, with a `shortcut:` comment for `Universe.cpp`). `Engine.Level`, `Engine.Assets` (`Engine.Assets/CMakeLists.txt`) and `Engine.Scene` link no graphics bundle. The precondition holds. The GFX pull sits one layer up, in `Engine.Core.Game` (2.1) and in the `Heliogrim` facade (`Heliogrim/CMakeLists.txt:43-65` link `Engine.Driver.Vulkan` and every `Engine.Graphics*` bundle).

### 2.5 What breaks without a window or a GPU

| Point | What happens | Where |
|---|---|---|
| SDL video init | runs on every boot; failure throws | `WinPlatform.cpp:119-123` |
| OLE init | asserted | `WinPlatform.cpp:113-114` |
| Window | not created at boot; only on `makeNativeWindow` | `WinPlatform.cpp:138-149` |
| Vulkan instance | created in `Graphics::setup`; failure calls `exit(-1)` unless headless | `Graphics.cpp:132-133`, `Application.cpp:101-109` |
| Device | `Device::setup` in `Graphics::setup`; failure path unverified | `Graphics.cpp:145-146` |
| GPU loaders | registered into the resource loader at setup: `register_loader` (texture, static geometry, material prototype, material, font; `Engine.Graphics.IO/Io.cpp:41-87`), `register_importer` | `Graphics.cpp:180-184` (`:181`, `:184`) |
| Render pipeline | `RenderScenePipeline` added to the composite pipeline | `Graphics.cpp:197-198` |
| Universe | `hg::CreateUniverse` always builds a `GameScene` and calls `prepare()`; `RenderSceneSystem::prepare` dereferences `Graphics::get()->getCurrentDevice()` | `Heliogrim/Universe/Universe.cpp:83-84`, `RenderSceneSystem.cpp:21-22` |
| Input | `Win32DragDropSender` under `WIN32`, `InputPipeline` added | `Input.cpp:39-49` |
| Audio | no device is opened; setup registers importers only | inputs-2 (`Audio.cpp:28-40`), not re-read |
| Network | stub; setup starts a stopwatch | inputs-2 (`Network.cpp:20-28`), not re-read |

So a GPU-less machine dies in `Application::setup` (`exit(-1)`), and even with graphics removed, the first universe dereferences a missing graphics module.

### 2.6 Open item: "Heliogrim.Main does not build with clang-cl Debug"

Reading confirms both reported errors without a build:
- `Heliogrim.Main.cpp:30` `auto* const engine { Heliogrim::getEngine() };` while `Heliogrim::getEngine()` returns `nmpt<engine::Engine>` (`Heliogrim/Heliogrim.cpp:43`), a class type, so `auto*` cannot deduce. `Editor.Main.cpp:33` uses plain `auto` and builds.
- `Heliogrim.Main.cpp:115` uses `EXIT_SUCCESS`/`EXIT_FAILURE`; the file includes only `Heliogrim.Main.hpp` and imports four bundles (`:1-6`), so the macros are undeclared. `import std;` would not help: a named module exports no macros. The fix is `return success ? 0 : 1;` (default) or `#include <cstdlib>` before the imports (the file is not a module unit, so no global module fragment is involved).

A build would show exactly these two diagnostics in `Heliogrim-Heliogrim.Main`; whether further errors hide behind them is unverified.

**Effect on the plan**: yes. The server role needs a working game entry, and on master the game entry is a library nobody links (2.3). Step 1 of section 12 fixes the two lines as their own `fix` commit (finding F1, splittable into its own PR, after a human-verified issue for F1), and step 7b turns the entry into the app target `Heliogrim-Game` (owner call 17). Nothing else in the plan depends on how the fix is spelled.

## 3. `ProcessRole` selection (point 2)

### 3.1 Type (Proposal)

```cpp
// Engine.Config/ProcessRole.ccm: export module Engine.Config:ProcessRole;
namespace hg::engine::cfg {
	enum class ProcessRole : u8 { eEditor, eClient, eServer, eWorker, eCluster };

	[[nodiscard]] Opt<ProcessRole> parseProcessRole(StringView text_) noexcept;
	[[nodiscard]] StringView toString(ProcessRole role_) noexcept;
}
```

`Engine.Config` is built from `.ccm` partitions that `CxxModule.ixx` re-exports (`:Config`, `:Enums`, `:ConfigEntry`, `:ConfigKey`, `:Provider`, `:ConfigValue`); the two new types are the partitions `:ProcessRole` and `:Capabilities`, added to that list. The table's `Editor, Client, Server, Worker, Cluster` is kept; the `e` prefix follows the enums in `Engine.Config/Enums.ccm` (builder's call on spelling). `eCluster` exists as a value from day one so configs and probes stay stable; selecting it in W58.2 reports "not available" and exits non-zero (S57).

### 3.2 Source and precedence (Proposal, owner call 2)

1. Command line `--role=<name>` (highest).
2. Project config key `RuntimeConfigProperty::eProcessRole` (new enum value).
3. Entry default: the `Heliogrim-Game` app defaults to `eClient`; `Editor.Main` fixes `eEditor`.

No environment variable: Kubernetes passes container `args`, so a third source adds nothing. The entries get `int main(int argc_, char** argv_)`; a new `CommandLineProvider` in `Engine.Config.Providers` (beside `SystemProvider`, `ProjectProvider`, `EditorProvider`, `RuntimeProvider`) holds the declared keys of the parsed command line (parser: `Engine.Cli`, [CLI foundation](../quality-and-process/cli-design.md), amended 2026-12-24); it does no parsing. `Config::get` walks the providers from the last registered to the first (`Engine.Config/Config.cpp:54-61`), so the command line is registered **last** and wins; the editor relies on the same order rule (`EditorEngine.cpp:60-62`, "Changing order will effect query lookup priority"). Unknown keys and a malformed role are fatal before any module is constructed: the entry prints the usage error and returns 2, no exception.

**Project config today.** No project file is read anywhere: the editor's `ProjectProvider` is filled from the current working directory (`Editor.Boot/Boot/ConfigInit.cpp:28-61`, root = `std::filesystem::current_path()` at `:238-242`, assets and `.cache` below it), and the game registers no provider at all (F5). Source 2 is therefore a reserved slot in W58.2: the game gets a `ProjectProvider` with `ProjectConfigProperty::eLocalBasePath`, `eLocalAssetPath`, `eLocalCachePath` taken from the working directory exactly as the editor does (a copy of those three helpers in `Heliogrim.Roles`, `RoleBoot.cpp`), and the `eProcessRole` key in it stays absent until a project file format exists. This is where a game gets its base path.

### 3.3 When fixed; one binary or several (Proposal, owner call 1)

- The role is resolved in the entry before `Heliogrim::instantiate()` and reaches the engine through the composition (section 5). It is immutable for the process lifetime; there is no setter.
- **Who parses, and how the composition reaches the constructor.** Today the entry calls `HeliogrimStatic::useEngine<engine::GameEngine>()`, which stores a function pointer that default-constructs the engine (`Heliogrim.Main.cpp:21-24`, `Heliogrim/HeliogrimStatic.hpp:17-28`, `nular_fnc`, no state). The new path:
  1. `Heliogrim.Main` parses the command line with `Engine.Cli` and calls `roles::bootComposition(arguments)` with the parsed struct (`Heliogrim.Roles/RoleBoot.{hpp,cpp}`). That function builds the `CommandLineProvider` from the parsed struct and the `ProjectProvider` from the working directory (3.2), resolves the role by the precedence of 3.2 with a scratch `Config` holding both, picks `makeClientRole`, `makeServerRole` or `makeWorkerRole`, and returns `Result<engine::RoleComposition, RoleBootError>` (`hg::Result`, `Engine.Common/Expected.hpp:20`; `hg::Expected` at `:59` is a success tag struct, not the result type) with both providers moved into it. No engine exists yet.
  2. The entry hands the composition to a new facade overload `HeliogrimStatic::useEngine(mref<std::move_only_function<uptr<engine::Engine>()>> factory_)`; the closure owns the composition and runs `make_uptr<engine::GameEngine>(std::move(composition))`. `initialize()` calls the stored factory instead of the function pointer when one is set. The template `useEngine<EngineType_>()` stays for editor and tests.
  3. `GameEngine(mref<RoleComposition>)` registers `SystemProvider` in its member initialiser as `EditorEngine` does (`EditorEngine.cpp:36-39`), then the composition's providers in order (project, then command line), before any module exists.
  A game with `USE_MAIN_THREAD_INJECTION` that set its own initializer keeps it (`hasInitializer()` check, `:21`).
- Two binaries: `Heliogrim-Game` (new app target from `Heliogrim.Main`, roles client, server, worker, cluster; `make_app_project` derives the target from `APP_NAME`, so `APP_NAME "Heliogrim"` would collide with the facade target `Heliogrim-Heliogrim`; name per owner call 17) and `Editor` (unchanged target, role editor only; `--role` other than `editor` is rejected). Reason: the editor links 20 `Editor.*` bundles, the whole UI stack among them; putting them in the server image doubles what the Linux build must port, while the server role must run without them. The issue's "one binary that selects a role by configuration" and the table's "one binary with role selection" hold for every non-editor role.
- Bundle layout per C++ modules: `ProcessRole` and `Capabilities` live in `Engine.Config` (a foundation bundle, so every system can import them without an upward link).

## 4. Capabilities (point 3)

### 4.1 Type and owner (Proposal)

```cpp
// Engine.Config/Capabilities.ccm: export module Engine.Config:Capabilities;
namespace hg::engine::cfg {
	struct Capabilities {
		bool hasGpu;
		bool hasWindow;
		bool hasAudio;
		bool hasNetwork;
	};

	[[nodiscard]] constexpr Capabilities defaultCapabilities(ProcessRole role_) noexcept;
	[[nodiscard]] constexpr bool isHeadless(cref<Capabilities> caps_) noexcept; // not hasWindow and not hasGpu
}

// Engine.Core/Engine.hpp (added)
[[nodiscard]] cref<cfg::Capabilities> Engine::getCapabilities() const noexcept;
```

| Role | `hasGpu` | `hasWindow` | `hasAudio` | `hasNetwork` |
|---|---|---|---|---|
| eEditor | true | true | true | false (stub today) |
| eClient | true | true | true | true |
| eServer | false | false | false | true |
| eWorker | false (`--gpu` is rejected in W58.2; a GPU worker is later, 6.5) | false | false | false |
| eCluster | false | false | false | true |

"Headless is the absence of window and GPU" (Code design) is `isHeadless`, nothing more. The worker's `hasNetwork` is false only in W58.2, where the worker idles; W58.3 turns it on, since the job pull talks to a coordinator (7.2).

### 4.2 Rules

- **Who sets them**: `roles::bootComposition` (3.3) takes `defaultCapabilities(role)` and stores it in the composition; `GameEngine` copies it in its constructor. Nothing else writes them. W58.2 has no overrides: `--gpu` is rejected for every role (`eMalformedArguments`), because no headless composition constructs a graphics module and `hasGpu` true without one would lie to every system that queries it. A GPU worker (6.5) brings the override together with its graphics composition.
- **Immutable after `preInit`**: stored by value in `Engine` and returned by `cref`. A capability is a boot fact; a lost device at runtime is device loss handling, not a capability change.
- **How systems query**: at construction or `setup`, never per tick, and never by role (`getRole()` is not exposed to systems; only the entry and `roles::bootComposition` see the role, and the orchestration adapter is picked from config, not from the role, 8.1). Example sites: `hg::CreateUniverse` picks the scene type by `hasGpu` (6.3); render-class asset requests find no loader when the graphics module is absent (6.3).
- **Consistency check**: `GameEngine::preInit` checks that no core module the composition registers needs a capability that is off (a table of module key to required capability in `Engine.Core.Game`, beside `preInit`, which runs it; the keys live in `Engine.Core`, `Module/CoreDependencies.hpp`, and the table holds no role code). `Modules::validateDependency` does not catch this today (finding F9).

### 4.3 Asserting "no window, GPU or audio device is opened"

The headless test (11.1) asserts all of these after `start()` and again after N steps:
1. `engine->getModules().getCoreModule(GraphicsDepKey)`, `InputDepKey`, `AudioDepKey` are empty, and `Graphics::get()` is empty (it returns `Opt<ref<Graphics>>` over the module slot, `Graphics.hpp:65`, `Graphics.cpp:33`).
2. The platform root module is the headless platform (5.4), and on Windows `SDL_WasInit(SDL_INIT_VIDEO) == 0` (`#ifdef WIN32`).
3. A `NativeWindow` count of zero, read from the headless platform (it counts `makeNativeWindow` calls, which return a failed future when `hasWindow` is false).
4. Optional, unverified feasibility: no Vulkan loader in the process (`GetModuleHandleW(L"vulkan-1.dll") == nullptr` under `WIN32`; `dlopen("libvulkan.so.1", RTLD_NOLOAD)` on Linux). This only holds if the loader is linked lazily; how `vendor/vulkan-loader` links was not checked. If it is an import library, the check is dropped and points 1 to 3 carry the assertion.

Audio opens no device today on any role (2.5), so point 1 is the audio assertion; when an audio backend lands, its device open must sit behind `hasAudio`.

## 5. `RoleComposition` and the `Engine.Core.Game` layer fix (point 4)

### 5.1 What a composition is (Proposal)

```cpp
// Engine.Core.Game/RoleComposition.hpp
namespace hg::engine {
	struct RoleComposition {
		cfg::ProcessRole role;
		cfg::Capabilities capabilities;
		Vector<uptr<cfg::Provider>> configProviders; // registered in order after SystemProvider; last wins (3.2)
		FnRef<uptr<Platform>()> makePlatform;
		FnRef<void(ref<GameEngine>, ref<core::Modules>)> addCoreModules; // registration order = stop order
		FnRef<void(ref<GameEngine>, ref<core::Modules>)> addSubModules;
		FnRef<void(ref<GameEngine>, ref<scheduler::CompositePipeline>)> addPipelines; // after the core pipelines
		Opt<FnRef<bool(ref<GameEngine>)>> openWorld; // called at the end of start(); false fails start(); empty for the client (game code opens it)
	u64 readyAfterSteps; // readiness (8.4): start() returned true and this many steps completed; client 0, server and worker 1
	};
}

// Engine.Core.Game/GameEngine.hpp (changed)
explicit GameEngine(mref<RoleComposition> composition_);

// Heliogrim/HeliogrimStatic.hpp (added overload)
static void useEngine(mref<std::move_only_function<uptr<engine::Engine>()>> factory_);

// Heliogrim.Roles/RoleBoot.hpp
namespace hg::roles {
	[[nodiscard]] Result<engine::RoleComposition, RoleBootError> bootComposition(ref<const RoleArguments> arguments_);
}

// Heliogrim.Roles/Client/ClientRole.hpp, Server/ServerRole.hpp, Worker/WorkerRole.hpp
namespace hg::roles {
	[[nodiscard]] engine::RoleComposition makeClientRole(cref<engine::Config> config_);
	[[nodiscard]] engine::RoleComposition makeServerRole(cref<engine::Config> config_);
	[[nodiscard]] engine::RoleComposition makeWorkerRole(cref<engine::Config> config_);
}
```

`FnRef` follows the review convention for non-owning callables; the referenced functions are free functions in `Heliogrim.Roles`, so lifetimes are static. Builder's call whether `FnRef` or plain function pointers. There is no `ServerLoop`, `WorkerLoop` or `ClusterLoop` type: a role's loop is its composition plus, for the server, the `StepPacer` (7.1); `eCluster` is rejected at start (owner call 12). `RoleComposition` lives in `Engine.Core.Game` because `GameEngine`'s constructor takes it and `Engine.Core.Game` must not import `Heliogrim.Roles`; the compositions that fill it live in `Heliogrim.Roles` (owner call 13).

**First universe (who creates it).** Nothing in `GameEngine` creates a universe; today game code does it through the facade (`hg::CreateUniverse` and `hg::SetUniverse`, `Heliogrim/Universe/Universe.cpp:80-98`, `:132-142`), typically from the `onEngineStart` hook (`Heliogrim.Main.hpp:32`). Loading a universe from an asset is `todo_panic` (`hg::GetUniverse(cref<AssetGuid>)`, `Universe.cpp:113-114`). So: `GameEngine::start` calls `composition.openWorld` once after `eStarted` (the lifecycle point stays in core; the role only supplies the content); a `false` return makes `start` return false, so a started server always has its world. The client composition leaves it empty, so games behave as today. The server composition creates one universe (the worker has no world and leaves `openWorld` empty, 7.2) with the default root-like level via `hg::CreateUniverse` (a `ServerScene`, 6.3) and set it on the game session. `Heliogrim-Game --role=server` in W58.2 therefore runs an **empty** world; the reference scene of owner call 11 is generated in process by `ServerRoleTest`, whose composition supplies its own `openWorld`. A level asset on the binary waits for universe loading (S40 / W40.2).

### 5.2 What `Engine.Core.Game` keeps

- The lifecycle: `preInit` to `exit`, root modules it owns by value (`_serialization`, `_storage`), resources, scheduler, session, universe contexts, core pipelines, the order of every phase.
- `GameEngine` members `_assets`, `_audio`, `_graphics`, `_input`, `_network`, `_physics` (typed `uptr`s in `GameEngine.hpp:50-64`) become one `Vector<uptr<core::CoreModule>> _ownedCoreModules` filled by `addCoreModules`. `exit` removes and resets them in reverse registration order, which is today's order (`GameEngine.cpp:341-356`).
- `_actors` and `_assets` stay constructed by `GameEngine` (every role needs actors and the asset registry; `Engine.Assets` has no GFX link, 2.4). Proposal; a worker without actors is a later optimisation.
- Its links shrink to Engine.Core, Core.Schedule, ACS, ACS.Schedule, Scene.Schedule, Scheduler, Storage, Config, Event, Common, Resource, Assets, Platform (interface only). `Engine.Graphics.Core`, `Engine.Input`, `Engine.Audio`, `Engine.Network`, `Engine.Physics` and `Support.Platform.Win32` move to `Heliogrim.Roles`. This meets W58.2's "`Engine.Core.Game` no longer includes GFX or the platform backend".
- Physics moves out with the others so the layer only knows the interface; the server and client compositions both add it.

### 5.3 Dependency direction

```hg-diagram
flowchart TB
    Main[Heliogrim-Game app entry] --> Roles[Heliogrim.Roles]
    Main --> Facade[Heliogrim facade]
    Roles --> Game[Engine.Core.Game]
    Roles --> Gfx[Engine.Graphics.Core]
    Roles --> Plat[Support.Platform.Win32]
    Main --> Orch[Engine.Orchestration]
    Roles --> Phys[Engine.Physics, Input, Audio, Network]
    Game --> Core[Engine.Core]
    Game --> PlatIf[Engine.Platform interface]
    Orch --> Core
    Orch --> Cfg[Engine.Config]
    Core --> Cfg
    EdMain[Editor.Main] --> EdCore[Editor.Core]
    EdCore --> Core
    EdCore --> Gfx
```

- `Heliogrim.Roles` sits beside `Heliogrim.Main`: a top bundle, nothing in `Engine.*` imports it, the same rule as the `Heliogrim` facade (ARCHITECTURE.md "Naming").
- `Editor.Core` does not import or link `Engine.Core.Game`: `EditorEngine` derives `engine::Engine` directly (`Editor.Core/EditorEngine.hpp:25-26`) and `Editor.Core` links Graphics.Core, Input, Audio, Network and Physics itself (`Editor.Core/CMakeLists.txt:20-21`). The `Engine.Core.Game` link shrink touches only its one consumer, `Heliogrim.Main` (`Heliogrim.Main/CMakeLists.txt`).

### 5.4 Headless platform (Proposal)

`GameEngine` dereferences the platform unconditionally (`GameEngine.cpp:57`, `:91`, `:326`), so a role without a window still needs one. `HeadlessPlatform` in `Engine.Platform` (portable; the domain that owns the platform interface) implements `Platform`: `setup` starts the platform `AffineThread` only, `tidy` drains it, `makeNativeWindow` returns a ready future holding an empty `uptr` and logs, `destroyNativeWindow` returns `false`. No SDL, no OLE. On Linux it is the only platform until a client port exists, which also removes the `nullptr` platform (finding F4).

### 5.5 Start and stop order preserved

- Registration order within a composition equals today's order minus absent modules: actors, assets, audio, graphics, input, network, physics. Core setup runs as parallel tasks (`GameEngine.cpp:111-124`), so order only matters for stop and exit, which keep registration order and reverse respectively.
- Root order is unchanged: platform, resources, scheduler, serialization, storage (`GameEngine.cpp:57-61`).
- The scheduler composite pipeline starts first and stops last; nothing in this design adds a stop after `GameEngine.cpp:269`. Orchestration (section 8) reacts to state, it never stops modules.
- Role pipelines (`addPipelines`) are added after the core pipelines inside `setupCorePipelines`, the same place graphics and input add theirs today from their `setup` (`Graphics.cpp:197-198`, `Input.cpp:46-49`). Those modules keep adding their own pipelines; `addPipelines` is for role-only pipelines (the step pacer, 7.1).

### 5.6 C++ modules layout

- New named modules: `Heliogrim.Roles`, `Engine.Orchestration`. `Engine.Config` gains two partitions, `:ProcessRole` and `:Capabilities` (`.ccm` files, re-exported from `Engine.Config/CxxModule.ixx`).
- `Engine.Core.Game`'s interface stops importing `Engine.Graphics.Core`, `Engine.Input`, `Engine.Audio`, `Engine.Network`, `Engine.Physics` (`GameEngine.hpp:6-20` becomes forward declarations of `CoreModule` only), which shortens rebuilds of everything above it.
- `Heliogrim.Main` becomes `make_app_project` (`APP_NAME "Game"`, target and executable `Heliogrim-Game`, owner call 17) linking `Heliogrim.Roles`, the facade and `Engine.Orchestration`. `Heliogrim.Main` is the only bundle that links `Engine.Orchestration` (8.3); `Heliogrim.Roles.Test` links it for `ServerRoleTest`.

## 6. Null device versus no graphics module (point 5)

### 6.1 Consumers, compared

| Consumer | NullDevice ("no instance, no swapchain") | Graphics module not constructed |
|---|---|---|
| `Graphics::setup` itself (`Graphics.cpp:126-199`) | needs a second setup path that skips `Application`, `SurfaceManager`, `Device`, pools, factories, renderer | not called |
| Render scene system (`RenderSceneSystem::prepare`, `RenderSceneSystem.cpp:21-24`) | `SceneResourcePool` built on a device with no `vk::Device`: every buffer allocation needs a null allocator | needs a scene without the render system (6.3) |
| Render scene models (`Engine.Graphics.Scene.Model/*`, `Engine.Render.Scene.Model/CameraModel.cpp`) | models created per component and updated per tick, uploading into null buffers | never created: no render system to add them to |
| GPU-uploading loaders and importers (`Graphics.cpp:180-184`) | registered; a texture request runs the loader into a null pool, a fake success | not registered; a render-class request finds no loader and gets an empty response (6.3) |
| Asset paths creating GPU objects (`VkBufferFactory::make`, `VkTextureFactory::make`, `Graphics.cpp:160-161`) | factories hold a null device; any caller crashes at the first Vulkan call | factories never made |
| Render graph and frame driver (`RenderScenePipeline`, `RenderTick`) | the frame graph runs with nothing to present; needs a guard per stage; `RenderTick` would still pace the loop against nothing | pipeline not added; task-graph 8.1 note 3: "`RenderTick` does not exist" |
| Direct `Graphics::get()->getCurrentDevice()` callers (`Engine.Driver.Vulkan/VkDescriptor.cpp:23`, `VkRCmdTranslator.cpp:30`, `Engine.Accel.Compile/Pass/VkPipelineCompiler.cpp:54`, `Engine.Reflow/Window/WindowManager.cpp:201`) | return a device whose handles are null: crash later, inside Vulkan | `Graphics::get()` is null: crash at once; these bundles are not in any headless composition |
| Sub-modules depending on `GraphicsDepKey` (`Engine.Accel/Accel.cpp:17`, `Engine.Reflow/Reflow.cpp:24`) | constructed and run | not added by headless compositions (they are editor sub-modules today, `SubModuleInit.cpp:20-23`) |
| Engine-state hooks (`Graphics.cpp:47-102`) | registered, register scenes | none |

Reachable in a headless role: five of these consumers sit on a headless role's path under either option, namely `Graphics::setup` (with the factories it makes), the render scene system with its models, the GPU loaders and importers, the render pipeline with its frame driver (which reaches the `Engine.Driver.Vulkan` descriptor and translator), and the engine-state hooks. With a `NullDevice` each of them must run against null handles. The direct callers in `Engine.Accel.Compile` (`VkPipelineCompiler`) and `Engine.Reflow` (`WindowManager`) and the `GraphicsDepKey` sub-modules `Accel` and `Reflow` are in no headless composition under either option, so they do not count.

### 6.2 Recommendation (Proposal, owner call 3)

Do not build a `NullDevice` in W58.2. A headless role does not construct the graphics module at all, `hasGpu` is false, and the scene and asset paths check `hasGpu` at their two entry points. Reasons: a null device has to lie at the five consumers a headless role reaches (6.1) and every new graphics consumer must learn to handle a device with null handles; not constructing it fails loudly at one place (`Graphics::get() == nullptr`) and is what task-graph 8.1 note 3 (stage sets accepted 2026-11-28) already assumes for the server build. The cost is the scene split (6.3) and the loader guard. Supporting context only, not a reason: world partition 10 (W40.1, not accepted) assumes the same. This deviates from the Code design row "`NullDevice` ... `Engine.Driver.Vulkan` device without instance or swapchain".

If the owner keeps a `NullDevice`, it belongs in `Engine.Graphics` beside `Device`, not in `Engine.Driver.Vulkan`, which sits above `Engine.Graphics.Core` and is the command translator (C4, owner call 4).

### 6.3 Scene without the render system (Proposal)

- `Engine.Scene.Game` gains `ServerScene final : Scene<physics::PhysicsSceneSystem>` with the same `SceneComponentQueue` base as `GameScene` (`GameScene.hpp:12-14`). Builder's call whether a second class or a template over the system list.
- `hg::CreateUniverse` (`Heliogrim/Universe/Universe.cpp:80-98`) picks `GameScene` when `hasGpu`, else `ServerScene`. The facade owns universe creation for games, so the choice sits there; the capability comes from the engine.
- Render components still exist as data on actors; with no render system they are not mirrored. This makes world partition 10's "on a server none is mounted" true (C6).
- **Render-class asset requests.** The render scene models are the requesters, and they do not exist without the render system, so no capability check sits at a request site. The backstop is in `Engine.Resource`, the domain that owns loading: the templated `LoaderManager::preload`, `load` and `loadImmediately` (`Engine.Resource/LoaderManager.hpp:169-205`) dereference `selectLoader(AssetType_::typeId)` without a null check, while the untyped `load(ptr<const Asset>)` already returns an empty response when no loader exists (`LoaderManager.cpp:75-86`). The templated overloads get the same check. The asset-type test is `LoaderManager::hasLoader(typeId)`: render-class means one of the five types `graphics::loader::register_loader` registers (`TextureAsset`, `StaticGeometry`, `GraphicsMaterialPrototype`, `GraphicsMaterial`, `FontAsset`; `Engine.Graphics.IO/Io.cpp:41-87`), and none of them has a loader when the graphics module is not constructed. A debug log on the empty path names the type, so a client with a missing loader is still visible.

### 6.4 What stays shared

`Engine.Graphics.RenderGraph` is device-free (ARCHITECTURE.md, graphics); nothing in a headless role uses it. The facade still links the graphics bundles (2.4); they are linked, never initialised, on Windows. Section 10.1 (facade row) and 10.2 step 6 cover what that means for Linux (owner call 9).

### 6.5 Lavapipe as an optional later device (unverified)

A worker that bakes lightmaps or renders server-side needs a real Vulkan device, not a null one. The existing `Graphics::setupHeadless` (`Graphics.cpp:268-289`) creates an instance with `setup(true)` and a device with no surface; it is the path for a GPU worker (a later `--gpu` override, rejected in W58.2; `hasGpu` true, `hasWindow` false) with either a hardware GPU or a software ICD. It relies on exceptions: in headless mode `Application::setup` catches the instance failure and rethrows it (`Application.cpp:103-106`, `catch` then `throw;`) instead of `exit(-1)`. Turning that into an error return is a later no-exceptions item, due before a GPU worker exists (section 17). Mesa's lavapipe is the candidate software ICD. **Unverified**: the Mesa documentation was checked at `docs.mesa3d.org/drivers/llvmpipe.html` (describes llvmpipe as "a software rasterizer that uses LLVM to do runtime code generation", no lavapipe text) and `docs.mesa3d.org/drivers/lavapipe.html` (HTTP 404 on 2026-12-03); no primary source for lavapipe's Vulkan version, conformance or Windows support was read. Nothing in W58.2 depends on it.

## 7. Server, worker and cluster loops (point 6)

### 7.1 Server loop (Proposal)

- **Stage set (today's code)**: the composite pipeline as `GameEngine` builds it today minus the two pipelines whose modules the server does not construct. Kept: `CorePipeline` (`TickBegin`, `TickEnd`, `Teardown`; `Engine.Core.Schedule/CorePipeline.hpp:18-20`), `ActorPipeline` (`ActorTickPrePhysics`, `ActorTickPostPhysics`, `ActorPhysicsOverlap`, `ActorPhysicsCollision`, `ActorHousekeeping`; `Engine.ACS.Schedule/ActorPipeline.hpp:18-22`), `ScenePipeline` (`SceneBroadcastPrePhysics`, `SceneBroadcastPostPhysics`, `SceneUpdatePrePhysics`, `SceneUpdatePostPhysics`, `ScenePostProcess`; `Engine.Scene.Schedule/ScenePipeline.hpp:18-22`), all three added in `GameEngine::setupCorePipelines` (`GameEngine.cpp:404-416`), and `PhysicsPipeline` (`PhysicsTick`, `PhysicsReadback`; `Engine.Physics.Schedule/PhysicsPipeline.hpp:18-19`), added by `Physics::setup` (`Physics.cpp:47-48`). Dropped: `RenderScenePipeline` (`Graphics.cpp:197-198`) and `InputPipeline` (`Input.cpp:46-49`).
- **Stage set (target)**: the step graph of task-graph 8.1 (stage sets accepted 2026-11-28) without the frame graph, as its note 3 states for the server build. Not yet built, each lands with its system: `ActorReactPrePhysics`, `AnimationEvaluate`, `CharacterMove`, `PhysicsInputFlush`, `AnimationOverride`, `SocketSync`, `SpatialSceneSystemUpdate`, `ActorPhysicsEvents`, `ActorReactPhysicsEvents`, `ActorReactPostPhysics`, `NetworkReplicaPatch`. `CellStreaming` joins as a step stage when W40.2 lands (named only).
- **Free-run before the pacer**: the composite pipeline starts the next frame as soon as the last node of the current one completes (`CompositePipeline::complete` calls `startFrame`, `Engine.Scheduler/Pipeline/CompositePipeline.cpp:272-279`); nothing waits between frames. Without `StepPacer` the server loop spins at full speed, as task-graph design 374 predicts. Step 9 (pacer) therefore lands before step 10 (server composition), so no server run ever free-runs.
- **Fixed tick**: task-graph design 374 notes "a headless role (S58) without Graphics drops `RenderTick`, which is the only stage that holds the frame against the GPU; nothing in this design paces a frame without it." The server composition adds a `StepPacer` in `Engine.Core.Schedule` (core owns the tick and `core::Timing`): at the end of a step it holds the next `TickBegin` until `tickPeriod` has passed since the last one, without blocking a worker thread. The scheduler has no timed resubmit: `CompScheduler::delay(task, ticks)` ignores its ticks and executes at once (`Engine.Scheduler/CompScheduler.cpp:164-166`, finding F13), and the facade's `hg::delay` is `todo_panic` (`Heliogrim/Async/Delay.cpp:8`). The timed wait therefore goes into `Engine.Scheduler` (the domain that owns waiting) as its own commit; the mechanism is owner call 14 (a `TimerQueue` with a timer thread in `CompScheduler` and a fiber `waitUntil`, or `CompScheduler::delay` made to honour its ticks). Either way it adds a thread or new atomics to `Engine.Scheduler`, so the concurrency verification rule applies: a TLA+ model as `<Primitive>.tla` + `.cfg` beside the source and a stress test (Relacy pending repo-wide). Rate: setting `RuntimeConfigProperty::eTickRate`, default 30 Hz (owner call 7). An overrun step starts the next at once and counts an overrun (8.4, 9).
- **No presentation**: no swapchain, no surface, no window (4.3).
- **Bounded run for tests**: setting `eMaxSteps` (0 = unbounded). The pacer counts steps in `core::Timing`; the counters are reset at the start of every `GameEngine::preInit`, so a second engine in one process (tests) starts from zero (owner call 15). At the limit it emits `core::SignalShutdownEvent`, the same event the entry already waits on (`Heliogrim.Main.cpp:43-48`). The mechanism lives in core; the test only sets the key.
- **Replication attach point**: `NetworkReplicaPatch` (step, Normal lane, task-graph 8.1; not built, no such stage in code), owned by S56/S57; named only. `Engine.Network` is a stub today (2.5).
- **Persistence attach points**: cell persistence (S40, world partition 7) and the content-addressed cache (S41); named only. A server-side save on shutdown is the `drain` phase of 8.3, empty in W58.2.
- **Shutdown path**: SIGTERM (or console close on Windows) reaches the entry's termination handler (8.3), which emits `core::SignalShutdownEvent`; the orchestration service is a subscriber that calls `shutdown()` on the adapter (not ready). The entry wakes and runs `stop`, `shutdown`, `exit` unchanged: sub-modules, universe removal and teardown drain, core modules, scheduler pipeline last (2.1). Exit code: `EXIT_SUCCESS` only if every phase returned true (as `Heliogrim.Main.cpp:115` does now).

```hg-diagram
stateDiagram-v2
    [*] --> Booting: process start
    Booting --> Loading: start() returned
    Loading --> Ready: world loaded, ready()
    Ready --> Ready: step, health(eHealthy)
    Ready --> Stalled: no step within stallLimit
    Stalled --> Ready: steps resume
    Ready --> Draining: SIGTERM or maxSteps
    Stalled --> Draining: SIGTERM
    Draining --> Stopped: stop, shutdown, exit
    Stopped --> [*]: exit code
```

### 7.2 Worker loop (seam to W58.3)

The worker composition has actors, assets, storage and the scheduler; no physics, graphics, input, audio. It runs no step graph: the composite pipeline is started (the scheduler needs it for tasks) with only the core pipeline, and the worker composition adds the `StepPacer` too, since even the three core stages would otherwise restart at once and spin (7.1). Jobs (cook, bake, navmesh, DAG) are scheduler tasks on the Background lane.

Job pull contract to a coordinator, named for W58.3 (Proposal, shape only):

```cpp
// Engine.Orchestration/Worker/JobSource.hpp
namespace hg::engine::orchestration {
	struct JobLease { u64 jobId; JobKind kind; String inputKey; u32 leaseSeconds; };

	class macro_novtable JobSource {
	public:
		virtual ~JobSource();
		[[nodiscard]] virtual Opt<JobLease> pull(u32 maxJobs_) = 0;      // non-blocking
		virtual void complete(u64 jobId_, StringView resultKey_) = 0;   // result already in S41
		virtual void fail(u64 jobId_, StringView reason_) = 0;
		virtual void renew(u64 jobId_) = 0;
	};
}
```

Results land in the content-addressed cache (S41) before `complete`; the coordinator only sees keys. Transport, coordinator placement and lane share are W58.3, which waits for W02.5 and S41 (gates in 12.2). W58.2 ships no worker loop; the worker composition exists only so the cold-start and footprint measurement (11.1 row 4) has a target, which requires a worker role that idles until shutdown and reports ready after its first paced step (`readyAfterSteps` 1, 8.4).

### 7.3 Cluster node

Server loop plus mesh membership, handover and telemetry export (architecture.md section 3). Named only; S57. `eCluster` is rejected at start in W58.2 (3.1).

## 8. Orchestration contract (point 7)

### 8.1 The four callbacks (Proposal)

```cpp
// Engine.Orchestration/OrchestrationAdapter.hpp
namespace hg::engine::orchestration {
	enum class Health : u8 { eStarting, eHealthy, eStalled, eFailed };

	class macro_novtable OrchestrationAdapter {
	public:
		virtual ~OrchestrationAdapter();
		virtual void ready() = 0;                 // the process accepts work or players
		virtual void health(Health state_) = 0;   // called on every change and every healthPeriod
		virtual void allocated() = 0;             // a session or shard was assigned to this process
		virtual void shutdown() = 0;              // the process is leaving: not ready from now on
	};

	[[nodiscard]] uptr<OrchestrationAdapter> makeAdapter(cref<Config> config_); // eNone, eKubernetes
}
```

- Outbound only: the engine tells the orchestrator. The inbound direction (SIGTERM, an Agones shutdown watch later) is not a callback on the adapter; it becomes `core::SignalShutdownEvent`, emitted by the entry (8.3), so the process lifecycle stays with core and the entry, and the adapter only reacts.
- The interface takes no role: `makeAdapter` picks the implementation from config (`--orchestration=none|kubernetes`), and the role never reaches the adapter.
- `eNone` is the default adapter (no-op) for clients and local runs.
- `allocated` has no Kubernetes meaning for a StatefulSet shard: the Kubernetes adapter logs it and does nothing. It exists for the Agones seam.

### 8.2 Plain Kubernetes mapping (Proposal, owner call 5)

Probe mechanisms, traced to kubernetes.io ("Liveness, Readiness, and Startup Probes", read 2026-12-03): `exec` "is considered successful if the command exits with a status code of 0"; `httpGet` "if the response has a status code greater than or equal to 200 and less than 400"; `grpc` "if the `status` of the response is `SERVING`". Readiness failure: "the EndpointSlice controller removes the Pod's IP address from the EndpointSlices of all Services that match the Pod". Liveness: "If a container fails its liveness probe more times than the configured tolerance, the kubelet restarts that container." Startup: "Kubernetes does not execute liveness or readiness probes until the startup probe succeeds". The `tcpSocket` wording was cut from the fetched page and is unverified here.

| Callback | Probe | Transport in W58.2 |
|---|---|---|
| `ready()` | readiness and startup | file `<statusDir>/ready` created |
| `health(eHealthy)` | liveness | file `<statusDir>/health` holds the time and last step, rewritten each `healthPeriod` |
| `health(eStalled or eFailed)` | liveness fails | `health` file stops being refreshed or holds the failed state |
| `shutdown()` | readiness fails | `ready` removed first |
| `allocated()` | none | log line |

- **Transport (Proposal)**: status files written atomically (write a temp file, rename) by the adapter; probes are `exec` probes that run the same binary in probe mode, `Heliogrim-Game --probe=ready|live --status-dir=...`, which reads the file, checks the age against `stallLimit` and exits 0 or 1 before the engine is instantiated. No shell is needed in the image and no socket code is needed in the engine. **No new dependency.** HTTP (`httpGet`) is the later alternative once `Engine.Network` has sockets; it adds a listener per process and platform socket code behind `WIN32` guards, which W58.2 does not need. TCP only says "port open" and cannot express a stalled loop.
- **Probe cost and timeouts**: every `exec` probe starts the full `Heliogrim-Game` binary, which loads every linked bundle (on Windows the graphics bundles too, owner call 9) before `main` reaches the probe branch. Kubernetes `timeoutSeconds` defaults to 1 s (task page, probe configuration fields), so the manifest must set `timeoutSeconds` above the measured probe-mode start time with margin (start value 5 s until measured) and must have a `startupProbe` (exec `--probe=ready`, `failureThreshold` times `periodSeconds` above the measured cold start), so that liveness and readiness do not run during boot. W58.2 step 13 measures the probe-mode start time on an optimised build beside the worker cold start. The alternative inside owner call 5 is a tiny `Heliogrim-Probe` executable linking only `Engine.Orchestration` (and what it imports), which starts in milliseconds at the cost of one more target and one more file in the image.
- **Windows rename**: on Windows, a rename over a status file that a probe holds open fails (the target is open in another process); the writer logs, keeps nothing half-written (the temp file is replaced next time) and retries at the next `healthPeriod`, while the probe reads the previous content. On POSIX the rename replaces the file regardless.
- **Stale files (owner call 16)**: an `emptyDir` survives container restarts, so a new process could be probed as `ready` from its dead predecessor's file. The entry removes `ready` and `health` first thing, right after the probe-mode branch and before `bootComposition`; the service no longer clears them. A process-id stamp is the rejected alternative: in a container the process is usually PID 1 on every restart, so the stamp would match the predecessor. The manifest puts `statusDir` on the container's writable layer, which a container restart resets, not on an `emptyDir`; the early removal covers local runs and any shared directory.
- **Graceful drain**: research verdict (traced there to the StatefulSet docs): "`terminationGracePeriodSeconds` plus a preStop or SIGTERM handler is where player drain lives". The adapter does not need a preStop hook; SIGTERM is enough. The grace period is a deployment value (owner's manifest), not engine code.
- **StatefulSet**: one replica per shard, `OnDelete` or `partition` rollout (research verdict). Q58.1 says "Plain Kubernetes probes and StatefulSets for the single shard now" (C7). W58.2 produces only a Windows binary and Windows containers are out of scope (#138 Left for later), so no image exists for a manifest to name. The manifest `deploy/kubernetes/server-statefulset.yaml` (StatefulSet, one replica, `OnDelete`, startup, readiness and liveness exec probes with the measured timeouts, `terminationGracePeriodSeconds`) is a W58.4 deliverable beside the first Linux server image (owner call 18). The W58.4 CI job (10.4) runs the binary directly.

### 8.3 Where it lives

New bundle `Engine.Orchestration` (Code design placement), linked by `Heliogrim.Main` only (5.6); the entry owns the service. It imports `Engine.Core` (events, timing), `Engine.Config`, `Engine.Common`. It holds no signal handling.

**Termination signals live in the entry, not in orchestration.** Process lifecycle belongs to core and the entry that drives it, and a client with the `eNone` adapter must stop on console close as well. The handler code lives in `Heliogrim.Roles` (`Boot/Termination.{hpp,cpp}`, testable without the binary) and `Heliogrim.Main` installs it before `preInit` (owner call 21): `SetConsoleCtrlHandler` under `#ifdef WIN32` (the handler runs on its own OS thread), and in the `#else` branch SIGTERM blocked in every thread plus a `sigwait` thread (written in W58.4, when it first compiles), so no engine call ever runs in signal context. Either path emits `core::SignalShutdownEvent` once through the engine emitter, the same event `eMaxSteps` (7.1) and game code use and the entry already waits on (`Heliogrim.Main.cpp:40-48`). Whether `emit` is safe from a non-engine thread is **unverified**; if not, the handler hands over through `scheduler::exec`. `Editor.Main` may adopt the same handler later; not in W58.2.

### 8.4 Threading (Proposal)

- `OrchestrationService` owns one thread detached from the engine loop (so "Service" is the right name). Every `healthPeriod` (start value 1 s) it reads the step counter from `core::Timing` (an atomic counter the pacer increments and each engine resets, 7.1, owner call 15), derives `Health` (`eStalled` when the counter has not moved for `stallLimit`, start value 10 s) and calls `health()`. It subscribes to `core::SignalShutdownEvent` and on it calls `shutdown()` (the `ready` file goes first); it never emits the event and never stops modules.
- `ready()` is called by the service once the entry has reported that `start()` returned true (`notifyStarted`) and the step counter has reached the composition's `readyAfterSteps` (5.1). The condition belongs to the composition: the server opens its world inside `start()` (an `openWorld` returning false fails `start`), so `start()` returning true already means the world exists, and `readyAfterSteps` 1 adds one completed step; the worker has no world and uses 1 as well (its pacer steps the core stages, 7.2); the client uses 0. The service reads only the atomic step counter, never engine state.
- No adapter call runs on a scheduler worker or inside a stage, so file IO never blocks a lane. The service stops after `exit` returns in the entry, so it can report the final exit; it never stops modules.

### 8.5 Agones adapter (seam only)

A second `OrchestrationAdapter` implementation over the Agones C++ SDK, selected by `--orchestration=agones`. Research: Agones is Apache-2.0, CNCF Sandbox, ships a C++ SDK (traced on the research page). Adding the SDK is a new dependency and an owner call when an Agones-style role exists; nothing in W58.2 prepares it beyond the interface.

## 9. Telemetry export seam to S04 (point 8)

- S04 / W04.1 is not accepted; soft gate. Observability design names `Counter`, `Gauge`, `markFrame`, `CoarseSpan` and `DetailSpan` in `Engine.Observability` and puts "OTLP export and server metrics (W04.3, behind S58)" out of its scope.
- What this design needs from it, named only: gauges `server.health` and `server.stepPeriodUs`, counters `server.steps` and `server.tickOverruns`, a span per step (the step graph's existing marks), and an exporter interface the orchestration service can flush on shutdown.
- W58.2 writes these values into the health file (8.2) only. When W04.1 is accepted, one follow-up commit registers them as `Gauge`/`Counter`. OTLP export of spans and metrics is W04.3 (owner call 8 on the issue's "Blocked by S04").

## 10. Linux target plan (point 9)

### 10.1 Windows-only parts of the server and worker closure

| Bundle | Verdict | Evidence |
|---|---|---|
| `Engine.Scheduler` | Windows-only: park and wake | `Process/Schedule.cpp:91` `WakeByAddressSingle`, `:100` `WakeByAddressAll`, `:104` `static_assert(parkForever == INFINITE)`, `:110` `WaitOnAddress`; includes guarded at `:8-12`, calls not (verified) |
| `Engine.Scheduler` | Linux branch throws or panics: thread name and affinity | inputs-3: `Thread/Thread.cpp:145-159` (`#else` throws "Unsupported operation"; affinity `todo_panic`), not re-read. A throw breaks the no-exceptions rule as well |
| `Engine.IO.Dispatcher` | Windows-only | `IoBackend.cpp:3` `stdafx.h`, `:14-24` `ERROR_*` codes, `:35` IOCP default (verified); `BlockingBackend.cpp:3`, `IocpBackend.cpp:4` |
| `Engine.Core.Game` | null platform on non-Windows | `GameEngine.cpp:50`, deref `:57`, `:91` (finding F4); fixed by `HeadlessPlatform` (5.4) |
| `Engine.Common` | MSVC attributes behind `_MSC_VER or _WIN32` | inputs-3: `__macro.hpp:28,82,106,174`; the `#else` branch unverified |
| Root CMake | MSVC-only flag blocks, no Linux branch | inputs-3: `cmake/CompileOptions.cmake:146,202,180-186` |
| Module build | "C++ modules (clang-cl only)" | ARCHITECTURE.md, Build graph; whether `make_library_project MODULE` and `import std;` work with clang and libc++ on Ubuntu is unverified |
| `Heliogrim` facade | links all graphics bundles, SDL via platform, Vulkan | `Heliogrim/CMakeLists.txt:43-65`; Linux builds of `vendor/sdl`, `vendor/vulkan-loader` unverified (owner call 9) |
| Guarded and fine | Engine.Async, Engine.Resource (watcher `#else`), Engine.Resource.Blob, Engine.Logging, Engine.Asserts, Engine.Env, Engine.Input (`Input.cpp:11-15`, `:40-43`) | inputs-3, `Input.cpp` verified |

Portable by grep (inputs-3, no Win32 hits): Storage, Serialization, ACS, Level, Core, Assets, Physics, Event, Platform, Config. Not checked: `Engine.Config.Providers`, `Engine.Pedantic`, `Engine.Crypto`, `Engine.Diagnostics`, Jolt internals.

### 10.2 Fix order (Proposal)

1. Toolchain: a clang-on-Linux branch in `cmake/CompileOptions.cmake`; module interface generation and `import std;` with libc++ (the largest unknown; a configure on Ubuntu shows it first).
2. `Engine.Common` macros: `[[deprecated]]`, `alignas`, empty `novtable` in the non-MSVC branch.
3. `Engine.Scheduler`: a Linux park/wake behind `#ifdef WIN32 ... #else` using the futex syscall (timeout-capable; `std::atomic::wait` has no timeout); thread name via `pthread_setname_np` and affinity via `pthread_setaffinity_np` instead of throw and panic. Verified by the scheduler's existing tests plus TSan.
4. `Engine.IO.Dispatcher`: portable blocking backend (POSIX `pread`) as the Linux default, Windows error codes behind the guard; `io_uring` is a later measurement-driven choice and a dependency question (liburing), not W58.4.
5. The entry's POSIX termination branch (SIGTERM blocked, `sigwait` thread, 8.3); `HeadlessPlatform` and `Engine.Orchestration` are already portable.
6. Facade and vendors: either `vendor/sdl` and `vendor/vulkan-loader` configure on Linux (linked, unused by the server), or the facade is split (owner call 9).
7. Link the `Heliogrim-Game` app with the server role; run the headless test (11.1); enable the TSan job.

### 10.3 What W58.4 needs

W58.2 merged (the server role and headless test exist); the Linux CI job, which is already running by then (10.4); the fixes in 10.2 as atomic commits, each turning more of that job green. Per Q58.2 the Linux toolchain enters CI as soon as W58.2 lands, not earlier: W58.2 itself contains no Linux code paths beyond keeping new code portable (`HeadlessPlatform`, `Engine.Orchestration`, the entry's `#else` termination branch left for W58.4).

### 10.4 CI seam to W62 (soft)

CI design (W62.1, not accepted) already reserves it: `hostedLinux` "GitHub-hosted `ubuntu-24.04`... later the Linux clang and TSan job once S58 links" and "Not in the matrix yet: ... the Linux clang job with TSan (S58)". **Timing (Q58.2; whether this counts as "enters CI" is owner call 19, C8):** the Linux job is added in the first commit after W58.2 merges, before any 10.2 fix. It is non-blocking (`continue-on-error`, not a required check) and expected red: it shows how far configure and build get. Each 10.2 fix moves it forward; when the job is green it becomes a required check and W58.4 is done. Content: configure with clang on `ubuntu-24.04`, build the `Heliogrim-Game` app and the headless test target, run 11.1, then a TSan build of the same. It goes into the existing workflow files; nothing more is asked of W62, and W62.1's acceptance does not hold it.

## 11. Tests and measurements (point 10)

### 11.1 #138 "Done when"

| # | Line (verbatim) | Test or measurement | Package |
|---|---|---|---|
| 1 | "Given the server role, when it runs the reference scene headless in CI, then it simulates for the stated ticks, reports health and exits cleanly; no window, GPU or audio device is opened (asserted)." | `ServerRoleTest` in `Heliogrim.Roles.Test`: composes the server role in process, loads the reference scene (owner call 11), `eMaxSteps = 300`, asserts the step count, the `ready` and `health` files with `eHealthy`, every lifecycle phase returning true, and 4.3 points 1 to 3. A CI smoke runs the `Heliogrim-Game` binary with `--role=server --max-steps=300 --status-dir=<tmp>` and checks exit code 0 and the status files. Headless, no GPU on the runner needed | W58.2 |
| 2 | "Given the worker role, when it cooks the template project's content, then jobs run in parallel and results land in the content-addressed cache (S41)." | `WorkerCookTest`: a coordinator stub hands out the template project's cook jobs; asserts more than one job in flight at once (a gauge of concurrent leases, max > 1) and every result key present in the S41 cache | W58.3 (gates W02.5, S41) |
| 3 | "Given a Linux CI job, when the server role builds, then it links and runs the same headless test; TSan runs on it." | the 11.1 row 1 test and smoke on `ubuntu-24.04` with clang, then under TSan, with zero TSan reports; the job exists (red, non-blocking) from the first commit after W58.2 merges (10.4) | job: right after W58.2; green: W58.4 |
| 4 | "Memory footprint and cold start time of a headless worker are recorded." | `tools/measure` script (builder's call) on a RelWithDebInfo or Profiling build: cold start = process start to `ready()` (timestamp in the `ready` file), probe-mode start = wall time of one `--probe=live` run (owner call 5), peak memory = `PeakWorkingSetSize` (`GetProcessMemoryInfo`, `WIN32`) or `VmHWM` (`/proc/self/status`, Linux) at shutdown; 10 runs, median and spread recorded on the Pages measurement page. No numbers in this design | W58.2 records the worker idle baseline; W58.3 repeats under load |

### 11.2 W58.2 "Done when"

| Line (verbatim) | Test |
|---|---|
| "the server role runs a headless simulation of the reference scene in CI and reports health" | 11.1 row 1 |
| "`Engine.Core.Game` no longer includes GFX or the platform backend" | a configure-time check in `Engine.Core.Game/CMakeLists.txt` (or the review gate) that fails if the target's link list names `Engine.Graphics*`, `Engine.Driver*`, `Engine.Input`, `Engine.Audio` or `Support.Platform.*`; plus the compile itself, since its interface no longer imports them (5.6) |

### 11.3 Unit tests

- Role parse and precedence: command line over config over entry default; malformed role fails before instantiate; `eCluster` rejected.
- Capabilities: defaults per role; `--gpu` rejected for every role in W58.2; no setter after `preInit` (compile-time: `cref` getter only).
- Engine boot: `GameEngineBootTest` in `Engine.Core.Game.Test` (new) runs `GameEngine` from `preInit` to `exit` with an empty composition (no core modules) and `HeadlessPlatform`; asserts every phase returns true, the storage IO is running after `init` (covers step 2), the providers answer in 3.2 order, an `openWorld` returning false fails `start`, and sub-modules stop in reverse registration order (a recording sub-module case, step 3).
- Loader guard: templated `LoaderManager::load` of a type without a loader returns an empty response.
- Compositions: the client composition registers exactly today's modules in today's order (regression guard for 5.5); the server composition registers no graphics, input or audio; a composition with a module needing an absent capability asserts.
- `HeadlessPlatform`: `makeNativeWindow` returns an empty window, window count stays zero.
- `ServerScene`: a universe created with `hasGpu` false has no `RenderSceneSystem`; adding render components is a no-op.
- `StepPacer`: steps at the configured rate within tolerance on a fake clock; `eMaxSteps` emits one `SignalShutdownEvent`; the step counter starts at zero for each engine (owner call 15); the timed wait has its TLA+ model and stress test (owner call 14).
- Orchestration: the entry's removal of stale `ready` and `health` before boot; readiness after `readyAfterSteps`; atomic status-file writes; probe mode exit codes for missing, fresh and stale files; a `SignalShutdownEvent` leads to exactly one `shutdown()`; `ready` removed before the process exits.
- Entry termination handler: a console-control event (Windows) emits one `SignalShutdownEvent`; tested through the binary smoke of step 12.

## 12. Migration order for W58.2 (point 11)

Each step builds the editor, the `Heliogrim-Game` target (from step 7b) and `Heliogrim-AllTests` green and is reviewable alone.

Steps 1 to 3 fix findings F1 to F3, found mid-change: each fix commit waits for its own human-verified issue (drafts beside the W58.1 ledger, gates G-F1 to G-F3) and stays splittable into its own PR.

Gate column: a gate before "soft:" blocks the step (it does not start before the gate opens). A gate after "soft:" does not hold the step: the step runs with a placeholder or a disabled test, and the gate adds a follow-up commit. `G-OCn` is owner call n of section 15.

### 12.1 Steps

| Step | Content | Tests | Gate |
|---|---|---|---|
| 1 | `fix(heliogrim-main)`: plain `auto` for the engine pointer; `return success ? 0 : 1;` instead of the undeclared `EXIT_*` macros (F1) | the target builds | G-F1 |
| 2 | `fix(core-game)`: call `_storage.setup(_config)` in `GameEngine::init` as the editor does (F2). Safe on fallback config: `StorageModule::setup` reads only the two IO limits with defaults (`Engine.Storage/StorageModule.cpp:28-38`), `StorageRegistry::setup` reads no key (memory, archive and package repositories, `Engine.Storage.Registry/Registry/StorageRegistry.cpp:41-66`), then IO starts (`StorageModule.cpp:40`) | no own test: no harness constructs `GameEngine` on master; covered by `GameEngineBootTest` in step 7a | G-F2 |
| 3 | `fix(core-game)`: stop sub-modules in reverse (F3); runs after step 7a, since no test constructs `GameEngine` before `GameEngineBootTest` | a recording-sub-module case in `GameEngineBootTest` (fails before the fix) | G-OC10, G-F3 |
| 4a | Types only: partitions `:ProcessRole` (`ProcessRole`, `parseProcessRole`, `toString`) and `:Capabilities` (`Capabilities`, `defaultCapabilities`, `isHeadless`) in `Engine.Config` | 11.3 parse and capability-default tests | none |
| 4b | Role selection: `CommandLineProvider`; entries take `argc, argv`; precedence of 3.2 | 11.3 precedence tests | G-OC1, G-OC2 |
| 5 | `Engine::getCapabilities()` in `Engine.Core`; `EditorEngine` reports editor capabilities (needs 4a) | unit | none |
| 6 | `HeadlessPlatform` in `Engine.Platform` | 11.3 platform test | none |
| 7a | `RoleComposition` in `Engine.Core.Game`; `GameEngine(mref<RoleComposition>)` registers `SystemProvider` and the composition's providers, takes its capabilities, calls `openWorld` after `start` (false fails `start`), carries `readyAfterSteps`; facade `HeliogrimStatic::useEngine(factory)` (3.3) (needs 4a, 6) | `GameEngineBootTest` (11.3) | G-OC13 |
| 7b | `Heliogrim.Roles` with `bootComposition` and the client composition reproducing today's modules; `Engine.Core.Game` links shrink; `Heliogrim.Main` becomes the `Heliogrim-Game` app; link check of 11.2 (needs 4b, 7a) | composition regression test, teardown after `preInit`, 11.2 row 2, editor build | G-OC1, G-OC13, G-OC17 |
| 8 | `ServerScene`; `hg::CreateUniverse` picks by `hasGpu`; null-loader guard in the templated `LoaderManager` loads (6.3) | 11.3 scene and loader-guard tests | G-OC3 |
| 9 | `StepPacer` and `eTickRate`, `eMaxSteps` in `Engine.Core.Schedule`; scheduler timed wait (own commit, mechanism of owner call 14); step counters reset in `preInit` (owner call 15) | 11.3 pacer tests; TLA+ model and stress test of the timed wait | G-OC7, G-OC14, G-OC15 |
| 10 | Server composition (actors, assets, physics, network stub; headless platform; pacer; `openWorld` with an empty universe) and worker composition (idle, pacer); `--role=server` and `--role=worker` accepted from here; `--gpu` rejected | composition tests | G-OC3, G-OC9, G-OC12 |
| 11 | `Engine.Orchestration`: adapter interface, none and Kubernetes adapters, status files, probe mode, `OrchestrationService`; stale status files removed by the entry before boot; termination handler in `Heliogrim.Roles` (`WIN32`), installed by the entry, emitting `SignalShutdownEvent` (8.3) | 11.3 orchestration and handler tests | G-OC5, G-OC6, G-OC16, G-OC21 |
| 12 | `ServerRoleTest` with the reference scene; binary smoke | 11.1 row 1 | G-OC11; soft: G-W62 |
| 13 | Worker cold start, footprint and probe-mode start time on an optimised build; results on Pages (needs steps 10 and 11) | 11.1 row 4 | none of its own; follows step 10 |
| 14 | Register health gauges and counters with observability: a follow-up after W04.1 is accepted, not part of the W58.2 merge (until then step 11 writes the values into the health file, section 9) | gauge test | G-W04 (hard) |

What can land before any owner call is answered: steps 1 and 2 (each once its finding's issue is verified), 4a, 5 and 6. Every other step waits for at least one owner call; step 3 also waits for step 7a, step 13 for steps 10 and 11.

### 12.2 Gates

Owner calls 4, 18 and 20 have no gate: call 4 is moot unless call 3 is rejected (then it gates a re-planned step 8), call 18 is a W58.4 deliverable, call 20 is issue text. Calls 8 and 19 gate no W58.2 step (G-S04 soft, G-OC19 after the merge).

| Gate | Item and state | Blocks |
|---|---|---|
| G-OC1 | owner call 1, editor binary stays separate | steps 4b, 7b |
| G-OC2 | owner call 2, role source and precedence | step 4b |
| G-OC3 | owner call 3, no graphics module instead of `NullDevice` | steps 8, 10 |
| G-OC5 | owner call 5, status files and exec probes | step 11 |
| G-OC6 | owner call 6, health semantics | step 11 |
| G-OC7 | owner call 7, fixed tick rate | step 9 |
| G-OC9 | owner call 9, the server runs from a binary that links the graphics bundles (Windows) | step 10 |
| G-OC10 | owner call 10, sub-module stop order | step 3 |
| G-OC11 | owner call 11, reference scene | step 12 |
| G-OC12 | owner call 12, no `*Loop` types; composition plus pacer | step 10 |
| G-OC13 | owner call 13, `RoleComposition` in `Engine.Core.Game` | steps 7a, 7b |
| G-OC14 | owner call 14, timed wait mechanism | step 9 |
| G-OC15 | owner call 15, step counter reset per engine | step 9 |
| G-OC16 | owner call 16, entry clears stale status files | step 11 |
| G-OC17 | owner call 17, game executable name | step 7b |
| G-OC19 | owner call 19, reading of "enters CI" | the Linux job commit after W58.2 merges (10.4); no W58.2 step |
| G-OC21 | owner call 21, termination handler in `Heliogrim.Roles` | step 11 |
| G-F1, G-F2, G-F3 | human-verified issue for finding F1, F2, F3 (found mid-change) | the fix commit of step 1, 2, 3 |
| G-W04 | W04.1 observability (written, not accepted) | step 14, hard (it needs the `Gauge`/`Counter` API); step 14 is a post-W04.1 follow-up, so W58.2 merges without it |
| G-W62 | W62.1 CI design (not accepted) | soft, blocks no step: step 12 runs in `Heliogrim-AllTests` locally and on the existing Windows job; the Windows CI smoke is one follow-up commit |
| G-S04 | S04 telemetry (issue: "Blocked by S04") | soft, blocks no step (owner call 8): OTLP export is W04.3 |
| G-W40 | W40.2 world partition (not built) | none in W58.2; `CellStreaming` joins the server stage set later |
| G-W02.5 | W02.5 (scheduler work for the worker) | W58.3, hard |
| G-S41 | S41 content-addressed cache (not designed) | W58.3 row 2 of 11.1, hard |
| G-Q58.2 | Q58.2 (ruling): Linux toolchain in CI as soon as W58.2 lands; its reading is owner call 19 | not a wait: the Linux job is added in the first commit after W58.2 merges, non-blocking and red until the 10.2 fixes land (10.4); W58.4 is done when it is green |

## 13. Findings (candidate issues)

F1 to F3 are fixed in W58.2 steps 1 to 3; each needs a human-verified issue before its fix commit (12.1).

- F1. `src/Heliogrim.Main/Heliogrim.Main.cpp:30` `auto* const` from `nmpt<Engine>` and `:115` `EXIT_SUCCESS` undeclared (fix: `return success ? 0 : 1;` or `#include <cstdlib>`; `import std;` exports no macros); the bundle is a library (`CMakeLists.txt:3`) that no target links, so master has no game executable. Matches the orchestrator's open draft.
- F2. `src/Engine.Core.Game/GameEngine.cpp:85-141` never calls `_storage.setup`, yet `:323` calls `_storage.stopIo()`; `EditorEngine.cpp:136` does call it. Game IO never starts.
- F3. `src/Engine.Core.Game/GameEngine.cpp:225` stops sub-modules forward; `src/Editor.Core/EditorEngine.cpp:268` stops them in reverse; both shut them down in reverse (`GameEngine.cpp:292`).
- F4. `src/Engine.Core.Game/GameEngine.cpp:50` sets `_platform = nullptr` on non-Windows, then dereferences it at `:57`, `:91`, `:326`.
- F5. `src/Engine.Core.Game/GameEngine.cpp:30-32` registers no config provider; every setting falls back to its default in the game.
- F6. `src/Editor.Main/Editor.Main.cpp:51-68` ignores the lifecycle results; the editor exits 0 after a failed boot.
- F7. `src/Engine.Graphics/Application/Application.cpp:108` calls `exit(-1)` on instance failure; `src/Support.Platform.Win32/WinPlatform.cpp:122` throws on SDL failure (no-exceptions rule).
- F8. `src/Heliogrim/Universe/Universe.cpp:83-84` always builds a `GameScene`, whose `RenderSceneSystem::prepare` (`src/Engine.Render.Scene/RenderSceneSystem.cpp:21-22`) dereferences `Graphics::get()`: no universe without graphics (C6).
- F9. `src/Engine.Core/Module/Modules.cpp:19-21` `validateDependency` accepts a dependency whose core module is absent, so `required` sub-module dependencies on `GraphicsDepKey` are not enforced (may be intended; check).
- F10. `src/Engine.Scheduler/Process/Schedule.cpp:91,100,104,110` park/wake calls Win32 outside the guard at `:8-12`.
- F11. `src/Engine.IO.Dispatcher/IoBackend.cpp:3,14-24,35` Win32 error codes and the IOCP default outside any guard.
- F12. `src/Engine.Resource/LoaderManager.hpp:169-205` templated `preload`, `load`, `loadImmediately` dereference a null loader when no loader is registered for the type; the untyped `load` checks (`LoaderManager.cpp:81-83`).
- F13. `src/Engine.Scheduler/CompScheduler.cpp:164-166` `CompScheduler::delay(task, ticks)` ignores `ticks_` and executes the task at once; the facade's `hg::delay` (`src/Heliogrim/Async/Delay.cpp:8`) is `todo_panic`. No timed resubmit exists (7.1, owner call 14).

## 14. Consumers

- World partition (W40.1/W40.2): capability query for render-class assets, server stage set, the server scene without render system (makes its section 10 true).
- Observability (W04.1/W04.3): the gauges and the exporter seam of section 9.
- CI (W62.1): the Linux job of 10.4.
- S57 cluster: `eCluster`, the adapter and the server loop.

## 15. Owner calls

1. **Two binaries: `Editor` and `Heliogrim-Game`.** What: whether the editor role lives in the same binary as client, server and worker. Recommendation: keep `Editor.Main` as the editor binary (role editor only); `Heliogrim-Game` is the one binary with role selection for every other role. Why: the server image and the Linux port must not carry 20 `Editor.*` bundles; deviates from #138 "needs one binary that selects a role by configuration" and the Provides line "one binary with role selection" (C5).
2. **Role source and precedence.** What: where the role comes from. Recommendation: command line `--role`, then project config, then the entry default; no environment variable; fixed before `instantiate`. Why: Kubernetes passes args; the provider order already gives precedence; fewer sources, fewer surprises.
3. **No graphics module instead of a `NullDevice` for headless roles.** What: how "no GPU" is realised. Recommendation: do not construct `Graphics`; add a scene without the render system and a `hasGpu` check on render-class asset requests; no `NullDevice` in W58.2. Why: a null device has to fake the five consumers a headless role reaches (6.1; the editor-only callers in Accel, Reflow, WindowManager and VkPipelineCompiler are in no headless composition under either option) and fails late inside Vulkan; absence fails at one place and matches task-graph 8.1 note 3 (stage sets accepted 2026-11-28). Deviates from the Code design `NullDevice` row (C4).
4. **Placement of a `NullDevice` if kept.** What: the bundle. Recommendation: `Engine.Graphics` beside `Device`, not `Engine.Driver.Vulkan`. Why: `Engine.Driver.Vulkan` is the command translator above `Engine.Graphics.Core` and does not own the device (C4). No gate: moot unless call 3 is rejected; then it gates a re-planned step 8.
5. **Probe transport: status files plus exec probes into the same binary.** What: how Kubernetes reads ready and health. Recommendation: atomic status files and `exec` probes running `Heliogrim-Game --probe=...`; HTTP later when `Engine.Network` has sockets. Requirements: `timeoutSeconds` above the measured probe-mode start time (Kubernetes defaults it to 1 s) and a `startupProbe` covering cold start (8.2); step 13 measures the probe-mode start on an optimised build. Alternative: a tiny `Heliogrim-Probe` executable linking only `Engine.Orchestration`, chosen if the measurement shows the full binary too slow for the timeout. Why: no dependency, no socket code, no shell in the image, testable on Windows CI.
6. **Health semantics.** What: what liveness means. Recommendation: healthy while the step counter advances; stalled after `stallLimit` (start 10 s) without a step; readiness is the composition's condition: `start()` returned true (which includes opening the role's world) and `readyAfterSteps` steps completed (server and worker 1, client 0; 8.4). Why: a stuck loop is the failure a restart fixes; a slow tick is telemetry, not a restart.
7. **Fixed tick rate.** What: the server default. Recommendation: a setting `eTickRate`, default 30 Hz, paced in core. Why: the server has no frame to pace it (task-graph design 374); the value is gameplay-facing, so the owner sets the default.
8. **#138 "Blocked by S04" and "telemetry export".** What: whether W58.2 waits for S04. Recommendation: no; W58.2 provides the gauges and the seam, OTLP export stays W04.3 as the observability design states. Why: the issue line and the observability non-goal conflict (C2, C3); waiting would block the server loop on an unaccepted design.
9. **Facade links graphics on the server.** What: whether the server binary may link the graphics bundles it never initialises. Recommendation: yes on Windows in W58.2; W58.4 decides between building `vendor/sdl` and `vendor/vulkan-loader` on Linux and splitting the `Heliogrim` facade, after a first Ubuntu configure. Why: splitting the facade now is a large change without evidence that the vendors fail on Linux. Gate: G-OC9 on step 10, where the server role first runs from that binary.
10. **Game sub-module stop order.** What: forward (game) or reverse (editor) stop. Recommendation: reverse, matching the editor and both shutdown paths, as its own `fix` commit. Why: stop is the mirror of start; the difference looks accidental (F3), and stop order is owner territory since #264.
11. **Reference scene.** What: the scene the headless test runs. Recommendation: a generated test scene (a level with a few hundred physics actors, built by a helper in `Heliogrim.Test`) until the template project (S53) exists; then switch. Why: no "reference scene" exists in code; the test must not wait for S53. The binary smoke runs an empty universe (5.1), since universe loading from an asset is `todo_panic` today.
12. **No `ServerLoop`, `WorkerLoop` or `ClusterLoop` types.** What: the Code design lists three loop types. Recommendation: none of them; a role's loop is its composition (which pipelines and modules exist) plus the core `StepPacer` for server and worker; `eCluster` is rejected at start until S57. Why: the scheduler's composite pipeline already is the loop (`CompositePipeline::complete` restarts the frame, 7.1); a second loop type per role would duplicate it and its stop order, which must stay with the scheduler (stops last). Deviates from the Code design row "ServerLoop / WorkerLoop / ClusterLoop".
13. **`RoleComposition` in `Engine.Core.Game`, compositions in `Heliogrim.Roles`.** What: the Code design places role code under `Heliogrim.Roles/`. Recommendation: the `RoleComposition` struct sits in `Engine.Core.Game` beside `GameEngine`, which takes it in its constructor; the functions that fill it (`makeClientRole`, `makeServerRole`, `makeWorkerRole`, `bootComposition`) sit in `Heliogrim.Roles`. Why: `Engine.Core.Game` must not import the top bundle `Heliogrim.Roles` (dependency direction, 5.3); the struct names only interfaces, so it adds no link to `Engine.Core.Game`.

14. **Timed wait for the step pacer.** What: how a step is held until `tickPeriod` has passed; the scheduler has no timed resubmit (`CompScheduler::delay` ignores its ticks, `CompScheduler.cpp:164-166`, F13; `hg::delay` is `todo_panic`, `Heliogrim/Async/Delay.cpp:8`). Recommendation: (a) a `TimerQueue` with one timer thread owned by `CompScheduler` and `scheduler::waitUntil(deadline)`, which parks the pace stage's fiber until the deadline; `CompositePipeline` is untouched; the timer thread stops in the scheduler's teardown after the composite pipeline (scheduler last). Alternative (b): make `CompScheduler::delay` honour its ticks (a defined tick unit and a due-time queue) and let the pace stage complete through a delayed continuation; it repairs an existing API that `hg::delay` could build on, but needs a tick unit and a stage that completes from a continuation, which the stage model does not show today (unverified). Why (a): it changes no pipeline or stage semantics, and (b)'s repair of `delay` can follow on the same queue. Either way the `verifying-concurrency` rule applies: TLA+ model `<Primitive>.tla` + `.cfg` beside the source, stress test (Relacy pending repo-wide). Gate G-OC14 on step 9 (separate from G-OC7).
15. **Step counter scope.** What: `core::Timing` holds process-global step and overrun counters, so a second engine in one process (two tests in one test binary) starts from the first one's count. Recommendation: keep the counters in `core::Timing` and reset both at the start of `GameEngine::preInit`, before any pipeline exists. Alternative: a counter per pacer instance, handed to the orchestration service through the composition. Why: one engine per process is the only shipped case; the reset is one line in the domain that owns the lifecycle, and the reader keeps one entry point. Gate G-OC15 on step 9.
16. **Stale status files.** What: an `emptyDir` survives container restarts, so a probe can see a dead predecessor's `ready` before the new process clears it. Recommendation: the entry removes `ready` and `health` first thing (after the probe-mode branch, before `bootComposition`), and the manifest puts `statusDir` on the container's writable layer, which a restart resets. Alternative: stamp a process id into the files. Why: in a container the process is usually PID 1 on every restart, so a PID stamp would match the predecessor; early removal plus a directory that does not survive the restart closes the window. Gate G-OC16 on step 11.
17. **Game executable name.** What: `make_app_project` derives the target from `APP_NAME` (`cmake/MakeExecutableProject.cmake:27`), so `APP_NAME "Heliogrim"` would make the target `Heliogrim-Heliogrim`, which is the facade library. Recommendation: `APP_NAME "Game"`: target and executable `Heliogrim-Game`, the name used throughout this design and the plan. Alternative: target `Heliogrim-Game` with the executable's output name set to `Heliogrim`. Why: one name for target, file and docs, and no override of the make function's naming. Gate G-OC17 on step 7b.
18. **StatefulSet manifest deliverable.** What: Q58.1 says "Plain Kubernetes probes and StatefulSets for the single shard now"; before verification round 2 this design said "The manifest is not part of W58.2" and no chunk shipped one (C7). Recommendation: the manifest `deploy/kubernetes/server-statefulset.yaml` (one replica, `OnDelete`, startup, readiness and liveness exec probes with measured timeouts, `terminationGracePeriodSeconds`) is a W58.4 deliverable, shipped with the first Linux server image. Alternative: an example manifest in W58.2 that names a placeholder image. Why: W58.2 produces only a Windows binary and Windows containers are out of scope (#138 Left for later), so a W58.2 manifest could not run. No gate in W58.2.
19. **Does a red, non-blocking Linux job count as "enters CI"?** What: Q58.2 says the Linux toolchain "enters CI as soon as W58.2 lands"; 10.4 adds the job in the first commit after W58.2 merges, `continue-on-error` and expected red until W58.4 (C8). Recommendation: yes, it counts; it becomes a required check when green. Alternative: the job enters as a required, green check, which pulls W58.4's fixes ahead of the W58.2 merge or holds the merge for them. Why: the ruling dates the toolchain's entry, not its result, and a required red check would block every PR. Gate G-OC19 on the Linux job commit after W58.2.
20. **#138 "Covered now" text.** What: calls 3 and 8 take "null device" and "telemetry export" out of what W58.2 to W58.4 deliver (C9). Recommendation: amend #138's Covered now line ("null device" becomes "no-GPU path: headless roles construct no graphics module"; "telemetry export" becomes "telemetry seam; OTLP export in W04.3"), so #138 closes with W58.4. Alternative: leave the text and keep #138 open past W58.4 until W04.3 (and a null device, if ever) exist. Why: the issue then matches what is built, and the rest is tracked where it lives. No gate.
21. **Termination handler placement.** What: where the console and SIGTERM handler code lives. Recommendation: in `Heliogrim.Roles` (`Boot/Termination.{hpp,cpp}`), installed by `Heliogrim.Main` before `preInit`; the entry owns installation and the shutdown wait, `Engine.Orchestration` holds no signal handling (8.3). Alternative: all of it in `Heliogrim.Main.cpp`. Why: the once-only emit needs a unit test and a stress test, and `Heliogrim.Main` has no test target. Gate G-OC21 on step 11.

## 16. Builder's calls

- Spelling of the enum values and setting keys (`eProcessRole`, `eTickRate`, `eMaxSteps`); the `--key=value` syntax.
- `FnRef` or function pointers in `RoleComposition`; `ServerScene` as a class or a template alias.
- Start values: `healthPeriod` 1 s, `stallLimit` 10 s, `eMaxSteps` 300 in the test.
- Name of the measurement script and the Pages measurement page.
- Whether the composition capability check is an assert or a logged failure of `preInit`.

## 17. Left for later

- Cluster membership, handover and cell assignment (S57); `eCluster` loop.
- Agones adapter and SDK dependency (8.5); HTTP probe transport (owner call 5).
- Lavapipe or hardware GPU worker via `setupHeadless` (6.5), with the `--gpu` override rejected in W58.2.
- Worker job pull, coordinator, parallel cook into S41 (W58.3).
- Linux build and TSan job (W58.4); StatefulSet manifest and Linux server image (W58.4, owner call 18); `io_uring` backend.
- Windows containers, autoscaling (#138 "Left for later"); OCI images per role (research verdict "Adopt", not designed here).
- Audio device open behind `hasAudio` when an audio backend exists.
- No-exceptions cleanup of the headless graphics path (`Application.cpp:103-106` rethrows in headless mode) before a GPU worker exists (6.5).
- Universe loading from an asset for the server binary (`hg::GetUniverse(AssetGuid)` is `todo_panic`), with S40 / W40.2.
- Termination handler in `Editor.Main` (8.3).

## References

- Issue [#138](https://github.com/Heliogrim/Heliogrim-Engine/issues/138) (spec).
- Work page: [build and deploy](work.md) (W58.1 to W58.4, Code design, Q58.1, Q58.2).
- Plan: [architecture](../../architecture/target-architecture.md) section 3 (role table).
- Research: [build and deploy](research.md) (StatefulSet, Agones verdicts, traced there).
- Primary sources read for this design: kubernetes.io "Liveness, Readiness, and Startup Probes" (concept page) and "Configure Liveness, Readiness and Startup Probes" (task page), 2026-12-03; docs.mesa3d.org llvmpipe page (no lavapipe content) and lavapipe page (404).
- Settled designs used: [engine stop teardown](../engine-loop/engine-stop-teardown-exploration.md) (closed, PR #264), [task graph](../concurrency-fibers/task-graph-design.md) 8.1 stage sets (accepted 2026-11-28) and notes.
- Seams (unaccepted, names only): [observability](../diagnostics-and-crash/observability-design.md) (W04.1), [CI](../quality-and-process/ci-design.md) (W62.1), [world partition](../storage-streaming/world-partition-design.md) (W40.1) section 10, [large world](../render-graph-gpu-driven/large-world-design.md) (W07.1).
- Code (`master` `54e630cc8`): `Engine.Core.Game/GameEngine.{hpp,cpp}`, `CMakeLists.txt`; `Editor.Core/EditorEngine.cpp`; `Heliogrim.Main/Heliogrim.Main.{hpp,cpp}`, `CMakeLists.txt`; `Editor.Main/Editor.Main.cpp`; `Engine.Core/CMakeLists.txt`, `Module/Modules.cpp`, `Module/CoreDependencies.hpp`; `Engine.Assets/CMakeLists.txt`; `Engine.Graphics.Core/Graphics.cpp`; `Engine.Graphics/Application/Application.cpp`; `Engine.Render.Scene/RenderSceneSystem.cpp`; `Engine.Scene.Game/GameScene.hpp`; `Heliogrim/Universe/Universe.cpp`, `Heliogrim/CMakeLists.txt`, `Heliogrim/Heliogrim.cpp`; `Engine.Platform/Platform.hpp`; `Support.Platform.Win32/WinPlatform.cpp`; `Engine.Input/Input.cpp`; `Engine.Driver.Vulkan/CMakeLists.txt`; `Engine.Scheduler/Process/Schedule.cpp`; `Engine.IO.Dispatcher/IoBackend.cpp`; `ARCHITECTURE.md`.
