# Engine Module Access (Design)

**Status**: implemented. Design draft 2026-11-24, approved by the owner the same day; merged 2026-11-24 as PR [#248](https://github.com/Heliogrim/Heliogrim-Engine/pull/248) (`9f18ed0f`). Open: Relacy (concurrency tier 2b) for the slot memory orders, and the `access_resource<engine::Input>` stub in `Engine.Scheduler/Graph/AccessResources.hpp`, left for phase 2. Prerequisite for phase 2 of the
[C++ modules design](cxx-modules-design.md) (hand-written named modules): it removes the service-locator stubs that the
[module layout](../../architecture/module-layout-design.md) lists as its first follow-up topic (rule R2).

**Origin**: owner conversation of 2026-11-24 on `master` (`286b99d2`, the merged C++ modules work). Decisions marked
**(owner)** were made there. **(proposed)** marks the author's calls, open to change on review.

## Why

`Engine.Core/Engine.hpp` declares twelve virtual getters (`getGraphics()`, `getActors()`, ...) whose return types are
forward-declared in Core: `class Graphics;`, `class ActorModule;` and ten more. Those types live in bundles above Core.

In a named module a declaration is attached to its module. `class Graphics;` written in `Engine.Core` declares
`Graphics@Engine.Core`, a different entity from `Graphics@Engine.Graphics.Core`, and a program that sees both is
ill-formed. Phase 1 only works because the generated interfaces wrap every header in `export extern "C++"`, which
attaches everything to the global module. Phase 2 removes that wrapper, so the stubs have to go first.

Importing the owners instead is not possible: Core sits below all of them, so the imports would form module cycles.

## Goals, non-goals, anti-goals

- Goal: `Engine.Core` names no type owned by a bundle above it (R2), so phase 2 can attach declarations to their modules.
- Goal: reading a module is at most one load and a null check on the hot paths (`Graphics` alone has 67 call sites, many
  on render paths).
- Goal: a module that is not there, or no longer there, reads as `None`. **(owner)** No assert and no throw: the
  accessor already returns `Opt`, and stop-ordering problems (#158, #178) must not kill the process.
- Non-goal: fixing stop order. A thread that read a valid pointer can still use the module after it is destroyed; that
  stays the job of the engine loop and teardown work (W02.11, #178).
- Non-goal: several engines alive at the same time in one process. `Engine::_cached` already rules that out.
- Non-goal: sub-modules. They are keyed by a runtime `DependencyKey`, come from the editor and later plugins, and stay on
  `Modules::getSubModule` (25 uses).
- Anti-goal: an interface per service in Core (dependency inversion). Every getter would return an abstraction and call
  sites using concrete members would change; 13 interfaces for no gain over the registry that already exists.
- Anti-goal: `extern "C++"` declarations to keep the stubs alive. Allowed only as a temporary bridge if phase 2 reaches
  Core first (see [Order](#order)).

## What exists

- `Engine.Core/Module/Modules.hpp` is already a type-keyed registry: `addRootModule<T>` / `getRootModule<T>`,
  `addCoreModule<T>(key)` / `getCoreModule<T>()`, `removeRootModule<T>` / `removeCoreModule<T>`, keyed by
  `refl::TypeId<T>()`. `TypeId` hashes the compile-time type name (`ctid` over `ctname`), so it is the same in every
  module.
- `GameEngine` and `EditorEngine` register all twelve modules (thirteen since `Physics` and the later changes, see [engine modules](../../systems/engine-modules/index.md)) there in `preInit`: root modules Platform, Resources,
  Scheduler, Serialization, Storage; core modules Actors, Assets, Audio, Graphics, Input, Network, Physics.
- Nobody reads them back: callers use the virtual getters. About 270 calls (`getActors` 74, `getGraphics` 67,
  `getAssets` 38, `getScheduler` 26, `getResources` 25, `getSerialization` 17, `getStorage` 12, `getInput` 10, rest
  single digits) in about 120 files.
- The getters are implemented by `EditorEngine`, `GameEngine` and the test engines `SpawnEngine` (Heliogrim.Test), `TestSchedulerEngine` (Engine.Scheduler.Test), `HeadlessEngine`
  (Engine.Graphics.Gpu.Test). The test engines do not register in `Modules`; they override getters, some returning
  `nullptr` (`SpawnEngine::getGraphics`).
- Outside Core, the same kind of stub for one of the twelve types sits in bundles below its owner:
  `Engine.Graphics.Event` (four register/unregister events hold `nmpt<Graphics>`; the bundle links only Engine.Common
  and Engine.Event), `Engine.Graphics.IO/Io.hpp` (`Graphics`), `Engine.Resource/LoaderManager.hpp` and
  `SourceLoader.hpp` (`StorageModule`), `Engine.Reflow/Widget/__fwd.hpp` (`Input`).
- `getSerialization()` and `getStorage()` return `nmpt<const ...>`: callers get read-only access.
- Shutdown (`EditorEngine::shutdown`) calls `destroy()` on every core module, then `removeCoreModule` for each, then
  `reset()` deletes them; root modules follow the same pattern after the core ones.

## Design

### Access **(owner)**

Two spellings of one read:

```cpp
// Engine.Core, generic
template <class Type_> [[nodiscard]] Opt<ref<Type_>> engine::module() noexcept;

// each module, one line, same style as Engine::getEngine()
[[nodiscard]] static Opt<ref<Graphics>> Graphics::get() noexcept { return engine::module<Graphics>(); }
```

Call sites use `Graphics::get()`; generic code uses `engine::module<T>()`. Both return `None` when the module is not
registered.

### Slot **(proposed)**

Each of the twelve module classes owns one **private** static slot, declared in its class and defined in the module's
own `.cpp`. **(owner)** The slot is not public: only Core's registry writes it and only the Core accessor reads it,
through one friend.

```cpp
class Graphics : public CoreModule {
    friend class ::hg::engine::core::ModuleSlotAccess;

private:
    static constinit std::atomic<ptr<Graphics>> _moduleSlot;   // defined in Graphics.cpp: ... _moduleSlot { nullptr };

public:
    [[nodiscard]] static Opt<ref<Graphics>> get() noexcept { return engine::module<Graphics>(); }
    ...
};
```

`ModuleSlotAccess` **(proposed name)** is a class in `Engine.Core` with only static member templates: `load<T>()`
(acquire), `publish<T>(ptr)` and `retract<T>()` (release), and the trait `published<T>`. It is the single gateway:
`engine::module<T>()` calls `load<T>()`, and `Modules::add…` / `remove…` call `publish<T>` / `retract<T>`. One friend
line per module covers both readers and writers; nothing else reaches `_moduleSlot`. `publish` and `retract` are
private and befriend `Modules`, so code that may read a slot still cannot write one.

The friend declaration names an entity the module already sees (each module imports `Engine.Core`), so it refers to
Core's `ModuleSlotAccess` and declares nothing new: it is no R2 stub.

The constraint on `engine::module<T>()` is `ModuleSlotAccess::published<T>` (`T::_moduleSlot` is a
`std::atomic<ptr<T>>` or `std::atomic<ptr<const T>>`). It is a requires-expression inside the friend class, so the
private member is accessible there; a public concept outside the class could not see it. To verify on clang-cl: access
checking of a requires-expression in a static data member of a befriended class (fallback: a `static_assert` in each
`load`/`publish` instead of a constraint). Core still names no foreign type. The slot's pointee carries the constness: `SerializationModule` and `StorageModule`
use `ptr<const T>`, and `engine::module<T>()` returns `Opt<ref<const T>>` for them, keeping today's read-only access
explicit **(proposed)**. The registry holds the module non-const; a `ptr<T>` converts to the slot's `ptr<const T>` on
store.

A slot defined in one TU (instead of an `inline` variable template in Core) has exactly one instance per binary that
owns the module, which keeps the DLL path open (see [DLL access](#dll-access)). In today's static build the read is
the same single load.

### Publish and retract **(proposed)**

- `Modules::addRootModule<T>` / `addCoreModule<T>` store the module through `ModuleSlotAccess::publish<T>` with
  `memory_order_release` after the registry entry exists, when `ModuleSlotAccess::published<T>` holds. `removeRootModule<T>` / `removeCoreModule<T>`
  call `retract<T>` (stores `nullptr`, release) before the entry goes.
- Release on store and acquire on load: the pointer publishes a constructed module, and the reader dereferences it, so
  the reader must see the construction. On x64 both compile to a plain `mov`; only an atomic's default `seq_cst` store
  would cost more, and stores happen twice per engine run. Every access names its ordering; the default
  operators are not used.
- Shutdown order is unchanged: `destroy()`, then remove (slot becomes `nullptr`), then `reset()` deletes. A reader
  between `destroy()` and remove still gets the destroyed-but-alive module, exactly as today's getters return it; after
  remove it gets `None` instead of today's `nullptr`. No pointer to freed memory is ever published.
- A second `add` of the same type keeps the registry's existing `assertrt` (duplicate registration is a programming
  error at boot, not a timing race).
- `Engine::_cached` becomes `std::atomic<ptr<Engine>>` with the same release/acquire rule, for the same race.

### What goes away

- The twelve virtual getters on `Engine` and their overrides (`EditorEngine`, `GameEngine`, three test engines), and the twelve forward declarations in
  `Engine.hpp` (`ActorModule`, `Assets`, `Audio`, `Graphics`, `Input`, `Network`, `Physics`, `Platform`,
  `ResourceManager`, `Scheduler`, `SerializationModule`, `StorageModule`).
- Getters for types Core owns or sits above (`getConfig`, `getEmitter`, `getModules`, `getTiming`,
  `getUniverseContexts`) stay; the `core::` stubs in `Engine.hpp` (`Session`, `Universe`, `Timing`, ...) become imports
  or same-module declarations, since those types live in `Engine.Core`.
- The stubs of the twelve types outside Core, so no bundle forward-declares a locator module **(proposed)**:
  - The four `Engine.Graphics.Event` events move into `Engine.Graphics.Core`, the bundle that owns `Graphics` and
    fires them (module layout goal: a type lives in the module of the domain that owns it). Their API, including the
    `Graphics` field, stays; listeners import `Engine.Graphics.Core`.
  - `Io.hpp`, `LoaderManager.hpp`, `SourceLoader.hpp` and `Reflow/Widget/__fwd.hpp` drop the stub: a member or
    parameter of that type is replaced by `X::get()` at the use, or the header imports the owner where the layering
    allows it. The builder picks per file.
  - Foreign stubs of other types (about 230 in 47 bundles, rule R2) are not part of this design; the phase-2 plan
    clears them per bundle.
- The private `<X>.Module` links marked `# shortcut:` mostly **stay**. 18 of them say "drop when the service-locator
  design lands", but most sit in bundles below `Engine.Graphics.Core` (Render.Subpass, Accel.Pass, Graphics.Render,
  Graphics.Scene) whose `.cpp` files use members of `Graphics` (`getCurrentDevice()`, ...). Those files import
  `Engine.Graphics.Core` with or without this design; only the lookup changes. Removing that upward use needs a
  different mechanism (pass the device in, or move the code above Graphics.Core) and is not part of this design.
  Step 5 re-checks every such link: it is dropped where the bundle already links the owner, otherwise its comment is
  rewritten to name the member use instead of the locator. R5 allows them.

### Test engines

`SpawnEngine`, `TestSchedulerEngine` and `HeadlessEngine` register the modules they provide in their `Modules`
instance like the real engines and remove them in teardown. A module a test engine does not provide (`SpawnEngine`
has no `Graphics`) is simply not registered and reads `None`.

## DLL access

Engine binaries are statically linked today; no bundle exports symbols (the only `dllimport` is the Win32 API in
`Engine.Asserts/Pal.hpp`). The question is what changes once plugins (#130) or hot reload (#128) put code in DLLs.

- With the slot as an `inline` variable template in Core (the first proposal), every DLL gets its own copy: a plugin
  would read `None` for every engine module, silently. Fixing that later means moving the slot anyway.
- With the per-class slot above, the change is the export only: the module's API macro (`dllexport` in the owner,
  `dllimport` elsewhere) on `_moduleSlot`. A DLL reads the slot through its import table: one extra load. Call sites,
  `engine::module<T>()` and the registry do not change.
- The export macros themselves are part of the plugin work (#130), not of this design. Not verified: `dllimport` on a
  static data member declared in a named-module interface under clang-cl. #130 checks it before relying on it.

**(proposed)** Take the per-class slot now; it costs one line per module more than the variable template and keeps the
DLL path a macro change.

## Migration

One branch, in this order; each step builds and passes the tests on its own.

1. Core: `ModuleSlotAccess`, `engine::module<T>()`, atomic `Engine::_cached`, publish/retract in `Modules`. A unit test
   in `Engine.Core.Test` registers a stub module, reads it, removes it, reads `None`, and reads `None` for a type never
   registered.
2. The twelve modules: private `_moduleSlot` (declaration + definition), the `ModuleSlotAccess` friend and `T::get()`. The four Graphics events move into
   `Engine.Graphics.Core`; the stubs in `Io.hpp`, `LoaderManager.hpp`, `SourceLoader.hpp`, `Reflow/Widget/__fwd.hpp`
   go.
3. Test engines register their modules.
4. Call sites: scripted rewrite `getEngine()->getX()` / `engine->getX()` → `X::get()`. **(owner)** The rewrite is
   mechanical and keeps today's behaviour: a site that null-checked the `nmpt` checks the `Opt`; a site that used the
   result unchecked (chains like `getEngine()->getGraphics()->getCurrentDevice()`, `Scheduler/Async.cpp`, `Actor.hpp`,
   `ActorRef.hpp`, `RootKind.cpp`) stays unchecked, which is today's null dereference in a new spelling. The script
   prints every unchecked site; the list goes into the PR description, and a real "module missing" path per site is
   follow-up work, not this branch.
5. Remove the getters, overrides and forward declarations; re-check and re-label the `# shortcut:` links.
6. `verifying-concurrency`: the slot is a new release/acquire publication with no wait and no counter, so the skill's
   tiers ask for a gtest stress test (tier 1: reader threads while the main thread publishes and retracts; every read is
   `None` or a fully constructed module) and Relacy (tier 2b, memory orders), not TLA+. Relacy is not vendored yet and
   needs the owner's yes; its `<atomic>` shim also does not work against `import std;` as is. Until then tier 2b is
   recorded as open in the PR.

### Order

This lands before any bundle below the module owners is rewritten by hand. If phase 2 reaches Core first, the twelve
stubs get `extern "C++"` on both sides as a temporary bridge with a `shortcut:` comment.

## Left to the builder

- Exact name of the concept and of the call-site script; how the script handles call chains like
  `getEngine()->getGraphics()->getCurrentDevice()`.
- Whether `T::get()` returns `Opt<ref<T>>` or also offers an unchecked `T::getUnsafe()` for code that runs strictly
  between start and stop (render recording). Only add it with a measured reason.
- Where the stress test lives (`Engine.Core.Test` or `Engine.Scheduler.Test`, which already has an engine fixture).

## Open questions

None. Builder check 2026-11-24 raised four; the owner ruled on unchecked call sites (mechanical rewrite), the author
settled constness, the scope of stubs outside Core and the shortcut links (marked **(proposed)**).
