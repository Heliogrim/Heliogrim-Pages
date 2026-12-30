# Engine Modules

**Status**: <span class="hg-status accepted">implemented</span> for registration, ordering, module access and the stop phases. Cycle detection beyond direct contradictions and safe lookup during teardown are open, see [limits](#limits-and-known-issues).
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, whole page checked by reading the code; nothing was built or run. The start and stop order of the editor's sub-modules was worked out by hand from `Modules::addSubModule`. Snippets are copied from `Engine.Accel`, `Editor.Boot`, `Engine.Platform` and `Engine.Module.Test`.
**Modules**: `Engine.Module` (types and registry), `Engine.Core` (`Engine`, engine states; re-exports `Engine.Module`), `Engine.Core.Schedule` (`TeardownStage`), `Editor.Core` and `Engine.Core.Game` (the two engines that drive the phases), `Editor.Boot` (editor sub-module list).
**Related**: [engine module access design](../../topics/quality-and-process/engine-module-access-design.md) (why modules are reached through slots), [stop teardown exploration](../../topics/engine-loop/engine-stop-teardown-exploration.md) (what overlapped before the stop phases), [task graph and frame runner](../scheduler/task-graph.md), [affine threads](../scheduler/affine-threads.md), [deferred changes](../deferred-changes/index.md), [text and type conventions](text-and-types.md). PRs [#492](https://github.com/Heliogrim/Heliogrim-Engine/pull/492) (`Engine.Module`), [#478](https://github.com/Heliogrim/Heliogrim-Engine/pull/478) (stop between frames), [#453](https://github.com/Heliogrim/Heliogrim-Engine/pull/453) (shutdown order), [#581](https://github.com/Heliogrim/Heliogrim-Engine/pull/581) (shell unmount).

## Overview

An engine module is a part of the engine with a lifetime managed by the engine: it is registered once, set up, started, stopped and destroyed at fixed points. There are three kinds.

| Kind | Base class | Examples | Owned by | Reached with |
|---|---|---|---|---|
| Root | `RootModule` | `Platform`, `ResourceManager`, `Scheduler`, `SerializationModule`, `StorageModule`, `ObservabilityModule` | the engine | `Platform::get()` |
| Core | `CoreModule` | `ActorModule`, `Assets`, `Audio`, `Graphics`, `Input`, `Network`, `Physics` | the engine | `Graphics::get()` |
| Sub | `SubModule` | `Accel`, `Reflow`, `ActionManager`, `Editor`, `EditorUI` | the `Modules` registry | `modules.getSubModule(key)` |

A new feature is almost always a sub-module: it can be added without touching the engine classes, it declares what it needs, and it is stopped before the core modules. Adding a root or core module means editing both `EditorEngine` and `GameEngine`.

```hg-diagram
flowchart LR
  Root[Root modules] --> Core[Core modules] --> Sub[Sub-modules, by declared order]
  Sub -. stop and destroy first .-> Core
  Core -. then core, then root .-> Root
```

## Quick start

A sub-module has a key, a dependency list and four phase functions. From [`Engine.Accel/Accel.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel/Accel.cpp#L12-L61), shortened:

```cpp
Accel::Accel(const non_owning_rptr<Engine> engine_) :
	SubModule(engine_),
	_dependencies(
		{
			SubModuleDependency {
				GraphicsDepKey,
				SubModuleOrder::eSuccessor,
				true
			}
		}
	) {}

core::DependencyKey Accel::moduleKey() const noexcept {
	return AccelDepKey;
}

cref<CompactSet<core::SubModuleDependency>> Accel::dependencies() const noexcept {
	return _dependencies;
}

void Accel::setup() {

	_globalStorage = make_smr<accel::GlobalStorage>();

	auto& loader = ResourceManager::get()->loader();
	accel::register_loader(loader, clone(_globalStorage));
}
```

`Accel` leaves `start` and `stop` empty and unregisters its loader in `destroy`. Register the module in the editor's list, [`Editor.Boot/Boot/SubModuleInit.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Boot/Boot/SubModuleInit.cpp#L13-L39):

```cpp
auto result = modules.addSubModule(make_uptr<engine::Accel>(engine.get()));
::hg::assertrt(result == engine::core::DependencyValidationResult::eSuccess);
```

## Concepts

### Dependencies and order

A `SubModuleDependency` has three fields: `key`, `order` and `required`. Read `order` as "I am the ... of that module".

| `order` | Meaning | Effect |
|---|---|---|
| `eSuccessor` | I come after that module | set up and started after it, stopped and destroyed before it |
| `ePredecessor` | I come before that module | the reverse; rejected with `eFailedOrder` if the key is a registered core module |

`required` does not affect the order and does not block `addSubModule`. Only `validate()` looks at it, and it only checks that a sub-module or core module with that key exists.

Declare every module you touch in `stop()` or `destroy()`, not only those you need at start. `EditorUI` names `Reflow` for this reason: the shell must be unmounted while the windows still live.

`addSubModule` places a new module directly behind the last module it must follow. **If it has nothing to follow, it goes to the front of the list.** Registration order therefore does not decide the start order. A dependency on a core module does not count here, because all sub-modules come after all core modules anyway.

The six editor sub-modules end up in this order:

| | Order |
|---|---|
| Registered | `Accel`, `Reflow`, `ActionManager`, `EditorGraphicsIo`, `Editor`, `EditorUI` |
| Set up and started | `EditorGraphicsIo`, `ActionManager`, `Reflow`, `Editor`, `EditorUI`, `Accel` |
| Stopped and destroyed | `Accel`, `EditorUI`, `Editor`, `Reflow`, `ActionManager`, `EditorGraphicsIo` |

### Phases

Each engine phase returns `false` and does nothing when the engine is in the wrong state.

| Phase | Core modules | Sub-modules | Frames |
|---|---|---|---|
| `preInit` | constructed and registered | constructed and registered (editor) | no |
| `init` | `setup()`, **all in parallel**, one task each | `setup()`, one after another, in order, after all core modules | no |
| `postInit` | | | the scheduler builds the stage graph |
| `start` | `start()`, one after another | `start()`, in order | already running |
| `stop` | `stop()`, second window | `stop()`, first window, in reverse order | see below |
| `shutdown` | `destroy()`, **all in parallel** | `destroy()`, in reverse order, before the core modules | no |
| `exit` | removed from the registry, deleted | already gone in the editor | no |

Consequences:

- A core module cannot rely on another core module being set up in `setup()`, or still being alive in `destroy()`: they all run at the same time.
- A pipeline or stage must be added in `setup()`. `postInit` builds the graph, so `start()` is too late.
- Frames run while `start()` runs. A stage of your module must cope with a module that has not started yet.
- Core modules stop in registration order, not in reverse.

### Publishing

`addRootModule` and `addCoreModule` store the module's address in an atomic slot inside its class, after the registry entry exists. `removeRootModule` and `removeCoreModule` clear the slot first. `T::get()` reads the slot and returns `Opt<ref<T>>`: `None` before registration and after removal, no assert and no exception. `SerializationModule` and `StorageModule` have a const slot, so `get()` returns `Opt<ref<const T>>`.

A slot tells you that the module was there when you read it. It does not keep the module alive, and it says nothing about its phase: between `destroy()` and `exit()` it still returns the destroyed module.

Sub-modules have no slot. `getSubModule(key)` returns a raw pointer or `nullptr`.

### The stop phases

[`EditorEngine::stop`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Core/EditorEngine.cpp#L261-L332) and [`GameEngine::stop`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Core.Game/GameEngine.cpp#L219-L283) run the same steps. Two of them run inside `CompositePipeline::runBetweenFrames`, called a window below: the frame in flight ends, the function runs, frames start again.

```hg-diagram
flowchart TB
  W1["Window 1: sub-modules stop in reverse, universes removed"] --> D["Frames run: Teardown releases the universes"]
  D --> W2["Window 2: core modules stop"]
  W2 --> C["Frames run: trace capture ends"]
  C --> P["Pipeline stops after the frame in flight"]
  P --> R["Late universe removals are released"]
  R --> S["shutdown: sub destroy, core destroy, IO thread, platform thread, resources, scheduler"]
```

What may still run in each step:

| Step | Frame stages | Tasks from `scheduler::exec` | Platform thread | IO thread |
|---|---|---|---|---|
| Window 1: sub-module `stop()` | no | yes | yes | yes |
| Universe drain | yes | yes | yes | yes |
| Window 2: core `stop()` | no | yes | yes | yes |
| Capture end | yes | yes | yes | yes |
| After the pipeline stopped | no, not again | yes | yes | yes |
| Sub-module, then core `destroy()` | no | yes | yes | yes |
| `StorageModule::stopIo()` | no | yes | yes | stops |
| `Platform::tidy()` | no | yes, its last items may post some | stops | no |
| `ResourceManager::destroy()` | no | yes | no | no |
| `Scheduler::destroy()` | no | workers join | no | no |

A window stops frames, not the engine. A task your module started earlier, or a drag and drop, can run at the same time as your `stop()`.

### What `stop()` may do

| Action | In `stop()` |
|---|---|
| Unmount widgets, release GPU owners, drop state that stages read | yes, directly; no stage reads it now |
| Wait for a task made with `scheduler::exec` | yes, if that task does not wait for a stage |
| Await a platform-thread call (`Surface::destroy` does, to destroy its window) | yes |
| `execOnStage` and wait for it | **deadlock**: no stage runs until `stop()` returns |
| `execOnStage` without waiting | no; it runs after the window, maybe after the core modules stopped. Debug builds assert it when the calling fiber posts |
| Throw | panics: "Exception escaped runBetweenFrames window." |

All work of a sub-module must be finished when `stop()` returns. Nothing waits for it afterwards.

## Recipes

### Add a sub-module

1. Declare a key next to the class: `inline constexpr core::DependencyKey AccelDepKey { "::hg::engine::accel::Accel"sv };` ([`Accel.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel/Accel.hpp#L10)). It must be unique.
2. Derive from `SubModule` and implement `moduleKey`, `dependencies`, `setup`, `start`, `stop`, `destroy`. Keep the dependency set as a member, because `dependencies()` returns a reference.
3. Create it in `preInitSubModules` and check the result with `assertrt`. A rejected module is deleted, so an unchecked failure means the feature is silently missing.
4. Undo in `destroy` what `setup` did, and in `stop` what `start` did.

Pitfall: `GameEngine` registers no sub-modules. See [limits](#limits-and-known-issues) before you add one there.

### Depend on a module

Core keys are in [`CoreDependencies.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/CoreDependencies.ccm): `ActorDepKey`, `AssetsDepKey`, `AudioDepKey`, `GraphicsDepKey`, `InputDepKey`, `NetworkDepKey`, `PhysicsDepKey`. A sub-module's key is in its own header. From [`Editor.Boot/Editor.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Boot/Editor.cpp#L10-L30), one of three entries:

```cpp
SubModuleDependency {
	.key = ActionDepKey,
	.order = SubModuleOrder::eSuccessor,
	.required = true
},
```

The order holds no matter which of the two is registered first. From [`Engine.Module.Test/Modules.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module.Test/Modules.cpp#L83-L91):

```cpp
Modules modules {};
(void)modules.addSubModule(make("a"));

const auto res = modules.addSubModule(make("b", { SubModuleDependency { "a", SubModuleOrder::eSuccessor, true } }));

EXPECT_EQ(res, DependencyValidationResult::eSuccess);
EXPECT_TRUE(orderIs(modules, { "a", "b" }));
```

Pitfall: only a direct contradiction (a after b, b after a) is rejected. A cycle over three modules is inserted in some order without an error.

### Give a root or core module a `get()`

Declare the slot and the friend in the class ([`Platform.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Platform/Platform.hpp#L26-L54)):

```cpp
	private:
		friend class ::hg::engine::core::ModuleSlotAccess;
		// ...
		static constinit std::atomic<ptr<Platform>> _moduleSlot;

	public:
		[[nodiscard]] static Opt<ref<Platform>> get() noexcept {
			return engine::module<Platform>();
		}
```

Define it in the `.cpp` and let the compiler check that the registry sees it ([`Platform.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Platform/Platform.cpp#L6-L7)):

```cpp
constinit std::atomic<ptr<engine::Platform>> engine::Platform::_moduleSlot { nullptr };
static_assert(engine::core::ModuleSlotAccess::published<engine::Platform>);
```

Pitfall: without a slot the module still registers and nothing complains, it just is not published (test `TypeWithoutSlotRegistersWithoutPublishing`). Keep the `static_assert`.

### Change state that stages read, outside of stop

Call `runBetweenFrames` from a normal task, never from a stage. Both engines do this for the module stops ([`EditorEngine.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Core/EditorEngine.cpp#L297-L305)):

```cpp
_scheduler->getCompositePipeline()->runBetweenFrames(
	[this] {
		_modules.forEachCoreModule(
			[](ref<CoreModule> module_) {
				module_.stop();
			}
		);
	}
);
```

Pitfall: it asserts in every build that the pipeline runs and is not stopping, and it must not run at the same time as `stop()`. For a change that can wait for its owner's turn in the frame, use an [`ApplyQueue`](../deferred-changes/index.md) instead.

## Reference

| API | What it does | File |
|---|---|---|
| `RootModule` | base without virtual functions; the engine calls each root module by its own functions | [`RootModule.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/RootModule.ccm) |
| `CoreModule` | `setup`, `start`, `stop`, `destroy`; holds `ref<Engine> _engine` | [`CoreModule.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/CoreModule.ccm) |
| `SubModule` | the same four, plus `moduleKey()` and `dependencies()` | [`SubModule.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/SubModule.ccm) |
| `SubModuleDependency`, `SubModuleOrder` | one declared dependency | [`SubModuleDependency.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/SubModuleDependency.ccm) |
| `DependencyValidationResult` | `eSuccess`, `eFailedRequired`, `eFailedOrder`, `eFailedUnique` | [`DependencyValidationResult.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/DependencyValidationResult.ccm) |
| `Modules::addSubModule`, `getSubModule`, `getSubModules`, `removeSubModule` | the ordered sub-module list | [`Modules.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/Modules.ccm), [`Modules.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/Modules.cpp#L141-L292) |
| `Modules::addRootModule`, `addCoreModule`, `getRootModule`, `getCoreModule`, `forEachCoreModule`, `remove...` | registry by type; a second module of the same type asserts | same |
| `Modules::validate()` | are all required keys present | [`Modules.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/Modules.cpp#L294-L320) |
| `engine::module<T>()`, `ModuleSlotAccess` | read a published module; only `Modules` can write a slot | [`ModuleSlotAccess.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/ModuleSlotAccess.ccm) |
| `Engine::preInit`, `init`, `postInit`, `start`, `stop`, `shutdown`, `exit` | the phases; `false` on a wrong state | [`Engine.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Core/Engine.hpp) |
| `CompositePipeline::runBetweenFrames(FnRef<void()>)` | run a function while no stage runs | [`CompositePipeline.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Scheduler/Pipeline/CompositePipeline.hpp#L41-L49) |
| `TeardownStage::waitRemovedUniversesDrained(engine)` | park until removed universes are released; needs running frames | [`TeardownStage.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Core.Schedule/TeardownStage.cpp#L20-L27) |

## How it works

**Why sub-modules stop between frames.** Before PR #478 the stops ran as tasks beside running frames, so a stop could destroy a window or a scene that a stage was reading. The window removes that overlap without access keys for every module.

**Why there are two windows.** A removed universe is released on the `Teardown` stage, so frames must run once more. Core modules stop only after `waitRemovedUniversesDrained` returned, while the universes' systems still have their core modules. A universe that is removed after the pipeline stopped is released at once and logs "A universe was removed after the engine stopped its frames."

**Why the shell unmounts directly.** `EditorUI::stop` calls `unmountShellUi`, which saves the layout and unmounts the notification host and the shell ([`EditorUI.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.UI.Main/EditorUI.cpp#L97-L120)). During normal use the shell hands scene panels to the `Teardown` stage, because they own render targets. In `stop()` that stage does not run, so the shell keeps the panels and they are destroyed in place (tests `EditorUiStopNeedsNoStage` and `UnmountNeverReleasesSceneOfSecondaryWindow`; `ProjectSwitchReleasesSceneOfSecondaryWindow` covers the normal path).

**The shutdown order** in [`EditorEngine::shutdown`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Core/EditorEngine.cpp#L334-L392) follows from what each step still needs:

1. Sub-modules and core modules are destroyed while workers, IO and platform thread still run. `Graphics::destroy` waits for the queues, then destroys the surfaces, whose windows belong to the platform thread. Renderers must die before the scheduler: `~GraphRenderer` waits for its compile tasks.
2. The IO thread stops.
3. The platform thread stops. Its last items complete promises and post tasks, so the scheduler must still run. The [affine thread page](../scheduler/affine-threads.md#shutdown-order) has the details.
4. Resources, then the scheduler.

**Drag and drop.** `DoDragDrop` holds the platform thread in its own loop. When that thread is asked to stop, a drag in progress is woken by a posted mouse move and cancels itself, and a drag that begins afterwards is cancelled at once ([`WinPlatform.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Support.Platform.Win32/WinPlatform.cpp#L595-L642)). `Input` deletes the drop sender in its destructor, after the platform thread has joined.

**Who starts the stop.** The main thread sleeps after `start()`. SDL's quit event posts a task that emits `SignalShutdownEvent`; the main thread wakes and calls `stop`, `shutdown` and `exit` ([`Editor.Main.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Editor.Main/Editor.Main.cpp#L36-L76)). It ignores their results.

## Debugging

`assertrt` panics in every build: it writes a stack trace and aborts, without a message. `assertd` does the same in Debug only, after a breakpoint.

### The editor hangs on exit

Break into the process and look at which step the stop task is in.

| Where it waits | Likely cause |
|---|---|
| `runBetweenFrames`, before your function runs | the frame in flight never ends: a stage waits for something |
| inside a module's `stop()` | the module waits for a stage. A post from the stopping fiber asserts in Debug. A post through another task does not assert; it only hangs |
| `waitRemovedUniversesDrained` | the `Teardown` stage does not finish releasing a universe |
| `ActionManager::destroy` | an editor action is still running |
| `~GraphRenderer` | graph compile tasks have not finished |
| `Platform::tidy`, with the warning "Affine thread ... is stopping while an item (e.g. a modal dialog) still runs; waiting for it to return." | a file dialog is open. It is not cancelled; close it |

### The editor crashes on exit

| Sign | Cause |
|---|---|
| "Exception escaped runBetweenFrames window." | a module's `stop()` threw |
| "GraphRenderer destroyed after its scheduler stopped with compile tasks in flight" | something kept a renderer alive past `Scheduler::destroy()` |
| panic in `Graphics::destroy` | a render target still holds a cached driver: a widget, panel or viewport outlived `stop()` |
| "Tidy up platform interface failed due to undestructed windows." (breakpoint in Debug) | a native window was not destroyed before `Platform::tidy()` |
| panic in `removeCoreModule` or `removeRootModule` | a sub-module or core module is still registered |
| panic in `~Engine` | a removed universe was never released |
| pure virtual call in `~Engine` | the engine was deleted without calling `stop`, `shutdown` and `exit`. The destructor calls them itself, but the derived class is already gone, so it is no safety net |
| access violation in a task during `shutdown` | the task used a sub-module pointer or a module after `destroy()`, see [#285](https://github.com/Heliogrim/Heliogrim-Engine/issues/285) |

### A module is missing

- "Failed to resolve all module dependencies." in the log: a required key is not registered. The editor logs it and **continues**.
- `T::get()` returns `None`: not registered yet, already removed, or the type has no slot.
- `getSubModule` returns `nullptr`: wrong key, or this engine does not register the module.

## Limits and known issues

- **Lookup is not synchronised with teardown** ([#285](https://github.com/Heliogrim/Heliogrim-Engine/issues/285)). `getSubModule` reads the list without a lock and returns a raw pointer, while `EditorEngine::shutdown` removes modules and workers still run tasks. `applyDeferred` in the action manager looks its module up from such a task.
- **`GameEngine` is not ready for sub-modules.** It registers none and never calls `validate()`. Its `shutdown` destroys sub-modules but does not remove them, so `exit` would panic in `removeCoreModule`. It also never calls `StorageModule::setup`.
- **A failed `validate()` does not stop the editor**, it is only logged.
- **Transitive cycles are not detected** (test `DISABLED_TransitiveOrderCycleIsRejected`).
- **Work left in a general task** after `stop()` is not drained by the engine. Drain it yourself.
- `ObservabilityModule` is not removed in `exit`; its slot is cleared when the registry is destroyed.

## Changing it

- Registry and ordering: [`Engine.Module/Modules.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module/Modules.cpp), tests in [`Engine.Module.Test/Modules.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module.Test/Modules.cpp).
- Slots: `ModuleSlotAccess.ccm`; tests `ModuleSlot.cpp` in `Engine.Core.Test` and the stress test [`ModuleSlotStress.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Module.Test/ModuleSlotStress.cpp).
- Phases: change `EditorEngine.cpp` and `GameEngine.cpp` together, they are separate copies of the same steps.
- Windows: `CompositePipeline.cpp`, tests `RunBetweenFramesRunsNoStage`, `StopAfterRunBetweenFramesStops` and `StagePostFromWindowDies`, and the model `CompositePipelineWindow.tla` beside the source.
- Universe drain on stop: `Engine.Core.Test/UniverseDrain.cpp`.
- Editor stop: `Editor.UI.Test/EditorShell.cpp`.
