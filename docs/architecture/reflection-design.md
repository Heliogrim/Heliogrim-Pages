# Reflection v2 (Design)

**Status**: design written 2026-12-03, waiting for owner acceptance. Work chunk [W09.1](../plan/work/serialization-and-reflection.md) (issue [#91](https://github.com/Heliogrim/Heliogrim-Engine/issues/91), system S09). Implementation is W09.2; the plan sits untracked at engine `docs/superpowers/plans/2026-12-03-reflection-v2.md`.

## 1. Intent

Hot reload (S48), visual scripting (S47), editor property panels and deltas (S45), asset search tags (S46), replication schemas (S56), animation parameters (S36), audio events (S38) and plugins (S50) all need one reflection model. Each of them needs the same four things:

- a type identity that survives module reloads and other processes;
- the fields of a type with their attributes;
- the functions of a type, callable with typed arguments;
- enum names and values.

Today `Engine.Reflect` knows type identity and inheritance only. The scripting exploration describes the seam those consumers need as "a field list with names and types" plus annotations. This design builds that seam in C++23, without language reflection, so a later `std::meta` backend can replace the descriptor source without changing consumers.

## 2. Rulings this design follows

Quoted verbatim from the [work page Decisions table](../plan/work/serialization-and-reflection.md) (2026-11-08). They override the work page's Code design rows and the suggested defaults.

| ID | Decision |
|---|---|
| Q09.1 | No overload or template reflection. Visual scripting nodes are an instruction set, each node binds one reflected function. Native C++ in the same binary uses overloads as a language feature and does not need reflection for it. Console commands with varying parameter sets are reflected as one function with defaulted or `span<Value>` arguments, or as separately named commands; the reflection table never resolves overloads. |
| Q09.2 | Closed attribute set first, safe and strict in-engine types. Plugin compatibility is kept in mind for later, not built now. |

The same table holds S01 rows that bind this design at the serialisation seam:

| ID | Decision |
|---|---|
| Q01.1 | Required for evolution: type identity plus schema version, as Kubernetes' `apiVersion` and `kind` do. Top-level records (asset, actor) carry both: binary `u64` type hash plus `u16` version, text `schema: hg/Actor@3`. Nested reflected types (components, material layers) carry only a `u16` version inside their struct slot, the type being implied by the parent's field schema; plain value structs (vectors, colours, transforms) carry nothing. Length and checksum are separate concerns and exist only on top-level records: length for skipping unknown records and round-trip preservation, checksum for corruption reports with a record path. No per-package type table. Cost: about 16 bytes per top-level record, 2 bytes per nested reflected instance. |
| Q01.4 | Decided 2026-11-20 (owner review): a record the reader did not fully understand loads, its save is refused (`save-refused`). Owner review also decided: no per-type version statics or metadata; no per-asset checksum (package CRC suffices); AoS and SoA roots allowed; constant-size tag set closed, length encoding left to W01.3; structured path favours robustness, layout path raw speed proven UB-free against `memcpy`. |

Rows Q01.2, Q01.3 (S01) and Q41.1, Q41.2 (S41) do not touch reflection.

Other binding inputs:

- **#91**: type identity is a content hash of name and layout, stable across DLL reloads and processes. Registration comes from explicit module init functions, with no macros in the user-facing API and no self-registering statics (rule from #80: static libraries drop unreferenced objects). Left for later: generic type reflection, static reflection, reflection over ASL types.
- C++23 only; no C++26 features.
- [Serialisation design rev 3](serialization-design.md) and ADR 0003: `@type`, its bytes on disk and the `@rev` rule do not change.
- The W02.20 reactor/ACS rulings 44 to 55 stand. Reflection never defines actor or component identity.
- Code rules: no `void*` in logic code; no `*_detail` namespaces; constants camelCase without a `k` prefix; explicit const on handled types; `Opt` with `Some(lvalue)` as a reference and `SomeVal` as a value; `FnRef` for non-owning callables; `DenseMap`/`DenseSet`; explicit allocators (ADR 0009); diagnostics at boundaries (ADR 0007); named modules per STYLE.md.

## 3. Goals, non-goals, anti-goals

**Goals** (the #91 Done-when):

1. A type registered in two processes has the same identity, and still has it after its module is unregistered and registered again.
2. A property panel model built from reflection lists every field of an attributed struct with its display attributes.
3. A reflected function called through reflection with typed arguments runs and returns the typed result.
4. The three-level transitive inheritance test passes.

**Non-goals**: overload and template reflection (Q09.1); open attribute keys and plugin attributes (Q09.2); generic type reflection; static reflection; reflection over ASL types; the plugin ABI (S50); hot reload migration (S48, which consumes the shape query below); the scripting graph IR (S47); any change to `Engine.Serialization`; a header-parsing code generator (section 11).

**Anti-goals**:

- an identity that changes `@type` or anything else on disk;
- a macro in the user-facing API;
- a self-registering static;
- an erased pointer in a signature that logic code sees;
- a registry that resolves overloads.

## 4. Current state (master)

- **Two identity sources.** A type either declares `inline constexpr static type_id typeId { "Name"_typeId }`, which `fnv1a_86` hashes from a short name (`Engine.Common/Meta/TypeId.hpp:74-96`, 74 non-test headers). `fnv1a_86` is not 64-bit FNV-1a: it uses the 32-bit offset basis and prime in `u64` arithmetic and also hashes the terminating NUL. Otherwise `refl::ctid<T>()` hashes the `__FUNCSIG__` text of a template (`Engine.Reflect/Compile/TypeName.hpp`). `query_type_id` prefers the static and falls back to `ctid`. A third case exists: `HasStaticType` also matches an **inherited** static, so intermediates without their own `typeId` (`SceneComponent`, `ModelComponent`, `LightComponent`) report `"HierarchyComponent"_typeId`.
- **The static `typeId` is serialisation's `@type`** (serialization-design.md line 56).
- **`ctid` stability.** It depends on the compiler's spelling of the function signature. Whether that spelling differs between clang-cl and cl is **unverified**. Either way it can change with a namespace or alias rename, and it is not a registered name.
- **`TypedMetaClass<T, Bases>`** is a consteval static per type, holding a `CompileMap<type_id, nullptr_t>` of its bases' ids. `MetaClass::inherits` is virtual. Instances reach their `MetaClass` through `ClassMetaBase::_meta`, which `InheritBase` and `InheritMeta` constructors set.
- **There are no fields, functions, enums or attributes.** `MetaClass` has a placeholder "Invocation Interface" region.
- **The transitive `inherits` defect is probably in the test, not the code.** `InheritMeta::__inherit_types` appends each direct base's own list, so the list is transitive by construction. `DISABLED_ThreeLevelTransitiveInherit` (`Engine.Reflect.Test/test.cpp:153`) queries with `ctid<TestDerived01>()`, but the test types declare static `typeId`s, so the map holds the static ids and the query can never match. The negative checks in `ThreeLevelChain` pass vacuously for the same reason. W09.2 confirms this test-first (plan task 1) before touching code. The Done-when test stays as #91 words it.
- **Registration precedent**: `Editor.Boot/Boot/ActorInit.cpp` lists `RegisterActorClass<T>()` calls in one explicit init function. That is the shape #80 asks for.

## 5. Type identity

**Proposal (D-002, validated by the orchestrator, waiting for owner acceptance; owner points in section 12).**

```cpp
namespace hg::refl {
	struct TypeId {
		type_id nameId;    // "Name"_typeId; serialisation's @type, Q01.1's u64 type hash
		u64 shapeHash;     // content hash of the reflected layout, section 5.2
	};
}
```

### 5.1 nameId is the key

- `nameId` is exactly the existing `"Name"_typeId`: the same string and the same `fnv1a_86` function, unchanged. Serialisation reads it unchanged, so no byte on disk changes. Q01.1's "binary `u64` type hash" on top-level records is `nameId`.
- **Everything is keyed by `nameId`**: the registry, the `unknown-type` check, `Migration.type`, and `inherits` (the `TypedMetaClass` map, `TypedMetaClass.hpp:44-57`).
- **Pair equality (`nameId` and `shapeHash`) is only the "same shape" query.** It answers #91's "identity equal in two processes and after a reload": both parts are computed from registered data only, so they match wherever the same registration runs. A `nameId` match with a `shapeHash` mismatch is the signal hot reload (S48) and the asset loader can act on; what they do with it is theirs.
- The name string is the type's registered name. It is not a fully qualified or compiler-derived name, because a different string would change `@type`.
- `ctid` and `__FUNCSIG__` leave the identity path. `TypeId<T>()` on a type without a registered name is owner point (c).

### 5.2 shapeHash

- **What it hashes.** One 64-bit FNV-1a in loop form (as `field_hash` in `Engine.ACS/Archetype/ArchetypeLayout.inl.hpp:218` does, which avoids `fnv1a_86`'s per-character recursion and the constexpr depth limit) over a canonical byte sequence: the type's `nameId`, its base `nameId`s in declaration order, then per field in declaration order the tuple that L8 uses (serialization-design.md line 262): name, kind, size and mask. No offsets, `sizeof` or stride, so the hash is the same in every build configuration and with clang-cl and cl alike.
- **Size and mask exist only where they are fixed by the kind.** Fixed-width scalars (`bool`, `u8` to `u64`, `i8` to `i64`, `f32`, `f64`) and fixed-length arrays have them. Strings, dynamic containers and handles carry kind and element type only, because their in-memory size differs between configurations (the MSVC STL iterator debug level changes `std::vector`'s size).
- **Transitive over by-value fields** (serialization-design.md line 206: "A change to one is a change of every type that holds it"). A by-value struct field contributes that struct's own `shapeHash`. A reference field (`ActorRef`, `ComponentRef`, asset reference, pointer-like handle) contributes only the target's `nameId`, which breaks cycles.
- **Unregistered field types get a fixed spelling.** Primitives and the engine math types (`math::vec3`, `quat`, colour) get one constant spelling each, such as `"f32"` or `"vec3f"`, from a closed table in `Engine.Reflect`. None of them falls back to `ctid`. A field whose type is neither registered nor in the table is a compile error at registration.
- **One shared hash routine.** The canonical-sequence writer and hash are a single routine in `Engine.Reflect`. The proposal is that L8's layout hash and `shapeHash` use the same routine. Whether `shapeHash` IS the L8 layout hash or a sibling is owner point (b). This design does not change the serialisation design either way.

### 5.3 Name and inheritance rules (Builder's call)

- **Every registered class type declares its own static `typeId`**, matching its registered name. W09.2 adds the missing ones to the registered intermediates (`SceneComponent`, `ModelComponent`, `LightComponent` and any other the registration reaches). Those three are never constructed directly (clice: no constructor references outside their own definitions; `SceneComponent`'s constructor is protected; no "SceneComponent", "ModelComponent" or "LightComponent" name string in src), so their static id never reaches disk and nothing on disk changes. The builder rejects at compile time a `T` whose `typeId` equals a base's (`inherited-type-id`), so `inherits` and `TypeMeta::bases` cannot disagree.
- **One `ClassMetaBase` path per root.** `InheritMeta<D, B, Rest...>` with a second base that also derives `ClassMetaBase` gives several subobjects and an ambiguous downcast. The builder requires a single `ClassMetaBase` path for every registered class (compile-time check).
- **Naming.** `hg::refl::TypeId<T>` stays the existing variable template and keeps returning the `type_id` (`nameId` for registered types); it has 15 users. The pair struct is `refl::TypeIdentity`. Owner point (c) is about `TypeId<T>()` reached by an unregistered type.

### 5.4 Checks at registration (ADR 0007)

The registry checks each registration and reports a `Diagnostic`. The process continues and the offending entry is dropped:

- `duplicate-type-name`: a `nameId` is already registered with a different name string or from another registration unit.
- `type-name-mismatch`: `T` declares a static `typeId` and `"Name"_typeId` differs from it.
- `duplicate-member-name`: two fields, or two functions, of one type share a name.
- `unknown-base`: a base is not registered before the derived type. Units register in boot order, which section 6 fixes.

## 6. Registration

### 6.1 Module init functions

Each bundle that owns reflected types exports one explicit function, called from the boot sequence in a fixed list, the way `ActorInit.cpp` calls `RegisterActorClass<T>()`. The example below is illustrative: the real `PointLightComponent` lives in `Engine.Graphics.Components` and has no `intensity` or `setIntensity`. The example uses a public member. Private members go through `Access::describe<T>` (below).

```cpp
// Engine.ACS/Reflect/Types.cpp (file name and partition per STYLE.md, Builder's call)
export namespace hg::acs {
	void registerTypes(ref<refl::TypeRegistry> registry_);
}
```

```cpp
void hg::acs::registerTypes(ref<refl::TypeRegistry> registry_) {
	auto unit = registry_.beginUnit("Engine.ACS"sv);

	unit.add<PointLightComponent>("PointLightComponent"sv)
		.base<LightComponent>()
		.field<&PointLightComponent::intensity>(
			"intensity"sv,
			attr::Display { .label = "Intensity"sv, .category = "Light"sv },
			attr::Range { .min = 0., .max = 1.e5 },
			attr::Replicate { .policy = attr::ReplicatePolicy::eOnChange }
		)
		.function<&PointLightComponent::setIntensity>("setIntensity"sv, { attr::Param { "value"sv } });

	unit.addEnum<LightUnit>("LightUnit"sv)
		.value(LightUnit::eLumen, "lumen"sv)
		.value(LightUnit::eCandela, "candela"sv);
}
```

- **No macros, no statics.** The function is ordinary code that the boot list calls, so static-library dead-stripping cannot drop it.
- **The builder is a template over the member pointer.** `field<&T::m>` deduces the field type at compile time and generates the typed accessor thunks and the shape entry. `function<&T::f>` does the same for the signature.
- **Private members.** A member pointer to a private member needs access. A type with private reflected members befriends `refl::Access`, one fixed friend that the builder routes through (Builder's call). The registering TU specialises `Access::describe<T>`, and inside it `field<&T::_x>` compiles. The same call at a non-friend site is ill-formed.
- **Aggregate probing** (Boost.PFR style, research verdict "Can") is not used in v2. Every field is named in the descriptor, because attributes have to be attached per field anyway.

### 6.2 Registry and units

- `refl::TypeRegistry` is owned by the engine core, next to the ACS `Registry`, and created with an explicit allocator (ADR 0009). It is not a global.
- Lookups: `DenseMap<type_id, ptr<const TypeMeta>>` keyed by `nameId`, plus `DenseMap<type_id, ptr<const EnumMeta>>`.
- A **registration unit** (`beginUnit(name)`) owns an arena for its metas. `unregisterUnit(name)` removes its entries and frees the arena. That models a module unload. #91's "after a module reload in a test" is unregister plus re-running the same init function, then comparing `TypeId`s.
- A real DLL reload test needs a test DLL and loader. That is a spike, and it waits for the orchestrator's go (section 12).
- **Who calls the lists (Builder's call).** `Engine` gains the registry and a hook run in `init` **before** `_scheduler->setup`. Each concrete engine (`EditorEngine`, `HeadlessEngine`, test engines) supplies its own list, so the engine core does not depend on every bundle. Today `boot::initActorClasses` runs after scheduler setup, concurrently with submodule `setup()` (`Editor.Core/EditorEngine.cpp:170-184`); type registration moves ahead of that.
- **Reaching the registry (Builder's call).** `registerTypes` receives it by reference. Consumers reach it through an engine accessor, like the other engine-owned registries (`ActorModule::get()` pattern), and pass it explicitly into `refl::call` and the panel builder.
- The registry is filled during boot, before fibers start, and is read-only afterwards. Unit changes after boot belong to S48, which owns the reload barrier. This design only requires that a unit change happens while no reader holds a meta pointer.

## 7. Metadata model

```cpp
namespace hg::refl {
	struct TypeMeta {
		TypeId id;
		StringView name;
		span<const type_id> bases;           // direct bases, nameIds
		span<const FieldMeta> fields;
		span<const FunctionMeta> functions;
		span<const Attribute> attributes;
		ptr<const MetaClass> metaClass;      // address fast path for is/exact; may be null for value structs
	};

	struct FieldMeta {
		StringView name;
		FieldKind kind;                      // scalar kinds, string, enum, struct, array, container, handle kinds
		type_id type;                        // nameId of the field type or of its fixed spelling
		span<const Attribute> attributes;
		FieldAccess access;                  // generated thunks, section 7.2
	};

	struct EnumMeta {
		TypeId id;
		StringView name;
		FieldKind underlying;
		bool flags;
		span<const EnumValueMeta> values;    // { name, u64 value, span<const Attribute> }
	};
}
```

The work page's `FieldMeta` row lists an offset. Offsets are deliberately left out (section 5.2); access goes through thunks.

### 7.1 Attributes (Q09.2: closed set)

`Attribute` is a `std::variant` over a closed set of small value types:

| Attribute | Fields | First consumer |
|---|---|---|
| `Display` | label, category, tooltip, order | property panel (S45) |
| `Range` | min, max, step | property panel; replication quantisation (S56) |
| `Hidden`, `ReadOnly` | none | property panel |
| `Replicate` | policy (none, initial, onChange, always), priority | replication schema (S56) |
| `Quantise` | bits or step | replication schema (S56) |
| `Serialize` | policy (save, transient, editorOnly) | serialisation tools; does not change rev 3's record rules |
| `SearchTag` | tag | asset search (S46) |
| `Param` | name, default `Opt<Value>` | function parameters |

- Adding an attribute is an engine change, a new alternative in the variant. Plugins get no extension slot now (Q09.2).
- `Serialize` and `Replicate` describe policy for their consumers. They do not change what serialisation writes today. Using `Serialize` in the serialiser is an S01 decision.

### 7.2 Values and access: no erased pointer in a visible signature

**Provisional, sent to the orchestrator as a question.**

- **`Value`** is a bounded variant:
  - `bool`, `i64`, `u64`, `f64`, string;
  - enum (`TypeId` plus `u64`);
  - the closed math types;
  - `Guid`.
  `ActorRef`, `ComponentRef` and asset references are out of v2: they live in bundles above `Engine.Reflect` (see 12.6). Reflection adds no handle or identity of its own; the W02.20 rulings stand.
- **Roots** are `ref<ClassMetaBase>`. Actors, components and assets derive from it, and the thunk checks the root's `nameId` before stepping.
- **Field access** is `read(ref<const ClassMetaBase> root, FieldPath path) -> Result<Value, Diagnostic>` and `write(ref<ClassMetaBase> root, FieldPath path, cref<Value>) -> Result<void, Diagnostic>`. A `FieldPath` is a short span of field indices, which reaches nested value structs such as `transform.position.x`. Errors are `type-mismatch`, `read-only` and `bad-path`.
- **Internals.** Every generated thunk is typed: it knows its owner type and its field type. Only the link between steps through nested value structs is erased, and that link never travels as a bare address. One named internal type, `refl::CheckedBase` (name Builder's call), pairs the address with its `nameId`. It is checked when it is built from a typed reference and again at every step, it is not exported from the module, and it is never stored beyond one access call.
- **This is an exception the owner must grant (Q-011).** It is not covered by the ruling's sentence "type-erased byte buffers (raw record/payload bytes) stay std::byte", which concerns raw bytes, not object addresses. The alternative is a closed variant over every reflected struct type. It costs three things: the variant grows with every registration; every bundle that registers a struct changes it, which breaks the module boundary and later plugin registration; and every access pays a visit over a growing list of alternatives.
- **Const.** `read` takes `ref<const ClassMetaBase>` and `write` takes `ref<ClassMetaBase>`. Const is explicit on the handled type and does not propagate.

### 7.3 Functions (Q09.1)

```cpp
struct FunctionMeta {
	StringView name;
	type_id result;                          // nameId or fixed spelling; "void" spelled too
	span<const ParamMeta> params;            // { name, type_id, Opt<Value> defaultValue, bool variadic }
	bool isConst;
	bool isStatic;
	FunctionInvoke invoke;                   // Result<Value, Diagnostic>(Opt<ref<ClassMetaBase>> self, span<const Value> args)
};
```

- **Non-overloaded only.** `function<&T::f>` on an overloaded name does not deduce, which is a compile error at the registration site. A second function with the same name in one type is `duplicate-member-name`. The table never resolves overloads.
- **Templates.** Only named instantiations are reflected, each as its own function with its own name. The table holds no template information. An instantiation registered under its own name is "a separately named command" in Q09.1's terms.
- **Console commands with varying parameter sets** take one of the two forms Q09.1 names:
  1. One function with defaulted parameters, for example `spawn(name, count = 1, at = Opt<vec3>)`. `ParamMeta::defaultValue` fills the missing trailing arguments.
  2. One function whose last parameter is `span<const Value>` (`variadic = true`), which receives the remaining arguments unchecked. The function itself validates them and returns a `Diagnostic`.
  A command family whose forms differ in meaning is registered as separately named commands (`teleportTo`, `teleportBy`).
- **Invocation.**
  - `invoke` checks the arity and each argument's kind and type against `params`, converting only along the widening rules of `Value` (integer to `f64`, no narrowing). It returns `Result<Value, Diagnostic>` with `arity-mismatch` or `type-mismatch`.
  - The typed helper `refl::call<R>(fn, self, args...)` packs the arguments into `Value`s and unpacks the result. This is the #91 Done-when call.
- **Free functions** register on a unit with `unit.function<&f>(name, ...)` and appear in a per-unit function table with `self = None`.

### 7.4 Inheritance

- `MetaClass` and `TypedMetaClass` stay as they are. They are the consteval, address-based fast path behind `is`, `exact`, `TypeSwitch` and `Cast`, used in about 90 files, and v2 does not rewrite those callers.
- The `inherits` map stays keyed by `type_id`, which is `nameId` for registered types (section 5.1).
- `TypeMeta::bases` gives the same answer at runtime for consumers that only hold a `TypeMeta`.
- A test checks that both views agree for every registered class.

## 8. Consumers and what each takes

| Consumer | Takes |
|---|---|
| Serialisation (S01) | `nameId` (unchanged `@type`); the shared hash routine if owner point (b) says "same value" |
| Hot reload (S48) | same-`nameId`-different-`shapeHash` signal, field lists for the per-field swap diagnostic; reload barrier is S48's |
| Visual scripting (S47) | `FunctionMeta` per node, `FieldMeta` with attributes; the narrow seam the codegen exploration asks for |
| Property panel (S45) | `TypeMeta.fields` with `Display`, `Range`, `Hidden`, `ReadOnly`; `read`/`write` by `FieldPath`; editor deltas keyed by record path |
| Asset search (S46) | `SearchTag` attributes |
| Replication (S56) | `Replicate`, `Quantise`, `Range` per field |
| Animation (S36), audio (S38) | reflected parameters and events as fields and enums |
| Plugins (S50) | the same `registerTypes` entry point; ABI is S50's |

## 9. Placement

- **`Engine.Reflect`** (layer L2) gains these partitions:
  - `TypeRegistry`
  - `TypeMeta` (with `FieldMeta`, `FunctionMeta`, `EnumMeta`)
  - `Attribute`
  - `Value`
  - `ShapeHash` (the canonical writer and hash)
  - `Builder`
  Today it links `Engine.Common` and `Engine.Asserts`. The design adds `Engine.Diagnostics` (12.6). The work page's file list (`TypeId`, `FieldMeta`, `FunctionMeta`, `EnumMeta` headers) maps onto these partitions.
- **Per bundle**: one `Reflect/Types.cpp` with `registerTypes`.
- **Boot**: one list of `registerTypes` calls in engine boot, plus the editor's list for editor types.
- **Property panel model**: the editor's properties design owns it. W09.2 builds the minimal model-only builder plus its test (Done-when 2), not the widget.

## 10. Testing (W09.2 Done-when)

| Done-when | Test |
|---|---|
| Identity in two processes | the test executable spawns itself with a flag; the child registers the test unit and prints `TypeId`s; the parent compares |
| Identity after a module reload | `unregisterUnit` plus re-running the init function; equal `TypeId`s; a changed field in a second descriptor gives the same `nameId` and a different `shapeHash` |
| Property panel from attributed fields | the panel model of a test struct lists every field with its `Display` attributes, nested struct fields by path |
| Typed reflected call | `refl::call<i64>(meta, obj, 2, 3)` returns 5; arity and type mismatches return their diagnostics; defaulted and `span<const Value>` command forms |
| Three-level `inherits` | the existing `DISABLED_` test enabled with the corrected query, plus `TypeMeta::bases` agreeing |
| Hash stability | a pinned `shapeHash` for a fixture type, checked in both the clang-cl and cl builds (CI `msvc-check`) |

## 11. Left to the builder

- File and partition names, per STYLE.md.
- Whether the builder computes `shapeHash` at compile time or at registration. The value must be identical either way.
- The exact `FieldKind` enumerators.
- The `Value` conversion table within "widening only".
- **Code generator**: research rates generated descriptor tables in a UHT-like shape as "Should". v2 ships hand-written descriptors through the builder only. A generator emitting the same `registerTypes` calls can come later without changing the registry. Whether to plan one is not decided here.

## 12. Owner calls and open questions

Items marked as proposals wait for owner acceptance; the orchestrator files them.

1. **D-002, Q-009 (a)**: the identity pair, with only `nameId` on disk, satisfies #91's "content hash of name and layout".
2. **Q-009 (b)**: is `shapeHash` the same value as L8's layout hash (one shared routine, one value), or a sibling computed by the same routine? Attached: L8 is already in code as `access::Layout<T>::fields` (name, kind, size, mask) feeding `field_hash` and `layout_hash` (`ArchetypeDefinition.inl.hpp:76`). Which field list is the source: the reflection descriptor, `Layout<T>::fields`, or both with a consistency test? Provisional: both stay, for archetype layout types a test asserts the two lists agree, and `FieldKind` maps one-to-one onto Layout's kind enum.
3. **Q-009 (c)**: when an unregistered type reaches the identity path (`TypeId<T>()`), is that a compile error, or does it get a process-local id that never reaches disk or the network?
4. **Q-011, erased link inside thunks**: grant the exception for one internal `CheckedBase` type (address plus `nameId`, not exported, never stored), or take the closed-variant alternative and its costs (section 7.2)?
5. **Real DLL reload test**: the work page's W09.2 Done-when says "DLL reload", while the plan proves reload by unregister plus re-register. A true DLL unload and reload test needs a spike, which I have not run without a go.
6. **Contract changes outside `Engine.Reflect`.** These were my Builder's calls; they reach into other bundles, so the owner settles them. Current behaviour is given with each.
   - **(i) Start-up order.**
     - Today: `boot::initActorClasses` runs in `EditorEngine::init` after `_scheduler->setup`, concurrently with submodule `setup()` (`Editor.Core/EditorEngine.cpp:170-184`).
     - Proposed: type registration runs in `Engine::init` before `_scheduler->setup`, from one list per concrete engine (`EditorEngine`, `HeadlessEngine`, test engines).
     - This only adds a step ahead of scheduler setup. Actor class registration, the ACS registry and its handle domains stay where they are, so W02.20 rulings 44 to 55 are not touched.
   - **(ii) Own static `typeId` per registered class.**
     - Today: `SceneComponent`, `ModelComponent` and `LightComponent` inherit `"HierarchyComponent"_typeId` through `HasStaticType`.
     - Proposed: each declares its own, and an inherited id is a compile error at registration.
     - Verified: all three constructors take a `ComponentTypeId` from the caller, and that is the id the instance stores. Nothing constructs them directly (clice: no constructor references outside their own definitions; `SceneComponent`'s constructor is protected; no "SceneComponent", "ModelComponent" or "LightComponent" name string in src), so their static id never reaches disk.
     - Behaviour change: `Cast<SceneComponent>` in `SceneComponentQueue.hpp:92,115` and `PreviewScene.cpp:11,21` accepts any `HierarchyComponent` today (they share the inherited id) and will not afterwards.
     - Proposed handling: W09.2 checks each call site and switches it to `Cast<HierarchyComponent>` where it relied on the shared id, as part of the task that adds the ids (plan task 2).
   - **(iv) New dependency on `Engine.Diagnostics`.**
     - Today: `Engine.Reflect` links `Engine.Common` and `Engine.Asserts`; `Engine.Core` does not link `Engine.Diagnostics`.
     - Proposed: both link it (plan tasks 7 and 12), because `Diagnostic` and `CollectingSink` are needed.
   - **(v) New virtual and members on `Engine`.**
     - Today: none.
     - Proposed: `virtual void registerTypeUnits(ref<refl::TypeRegistry>)` (default empty), `initTypes()`, `getTypeRegistry()`, and the members `_typeDiagnostics` and `_typeRegistry` (plan task 12).
   - **(vi) Reference fields.**
     - Today: there is no field reflection.
     - Proposed: reference fields (`ActorRef`, `ComponentRef`, `AssetRef`) are listed but not readable or writable through `Value` in v2. How they enter (a handle kind defined low, or a consumer-side extension) is open.
   - **(iii) Registry accessor.**
     - Today: there is no type registry; actor classes go through `ActorModule::get()`.
     - Proposed: `Engine::getTypeRegistry()` returns `ref<refl::TypeRegistry>`. It is not a "Service", because the registry is part of the engine loop's state.
   - **(ii) addendum**: with their own ids, `is<SceneComponent>()` (and `ModelComponent`, `LightComponent`) stops matching every `HierarchyComponent`-derived type that merely inherited the id; callers of those queries change meaning.
7. **Found while planning** (plan conflicts, provisional handling in the plan):
   - `Engine.Reflect` generates its module and exports every header: `CheckedBase` can be made unusable outside its friends, not unexported (affects Q-011's wording).
   - Layout's kind enum has two values, so `FieldKind` maps to it through a function, not one-to-one (Q-009 (b) default adjusted).
   - Enums cannot carry a static `typeId`; the plan adds `refl::enumTypeId<E>` from the registered name (touches Q-009 (c)).
   - A fifth diagnostic, `unknown-field-type`; `read`, `write` and `call` take the registry explicitly; private fields register through `Access::describe<T>` specialisations because `&T::_private` does not compile outside a friend.
8. My calls, to check while reading:
   - `refl::Access` as the single friend for private members.
   - Named template instantiations count as separately named functions.
   - The `Value` variant's closed set.
   - Units own arenas.
   - Hand-written descriptors only in v2.
   - Fixed spellings for primitives and math types, with a compile error for anything else unregistered.
