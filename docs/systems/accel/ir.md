# Accel IR and Passes

**Status**: <span class="hg-status design">experimental</span>
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, checked by reading the code; nothing was built or run. Rechecked: the module files and their names, the `Module` fields, the expression kinds, signatures and result types, `lowerToIntermediate`, the layout pass, uniformity, the variant and pipeline keys and caches, the recipes and every snippet that links `8b499b96d`. Not rechecked: the descriptions of merge, toggle resolution, slice and compact, which are from [`d0c66b4a`](https://github.com/Heliogrim/Heliogrim-Engine/tree/d0c66b4a10d9f2e1395b4f134044fa228f330ea4) (2026-11-08), as is the GLSL listing below.
**Module**: `Engine.Accel.Lang`, namespace `hg::engine::accel::lang::ir`, folder [`src/Engine.Accel.Lang/Ir`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir). Since [#508](https://github.com/Heliogrim/Heliogrim-Engine/pull/508) it is a hand-written C++ module: each part is a partition file (`Ir/Layout.ccm`), [`CxxModule.ixx`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/CxxModule.ixx) exports them all, and a user writes `import Engine.Accel.Lang;`.

The IR is what a parsed [ASL](asl.md) module becomes, and what every step between parsing and SPIR-V emission reads and writes. This page describes the data model, then each pass in the order the compiler runs them. Part of the [Accel shader toolchain](index.md).

## Overview

Read this page to run a pass by hand, to write a test against a pass, or to add a pass. A shader author does not call these functions: `resolveStageIr` and `composePipelineIr` in `Engine.Accel.Compile` run them in order ([compiler page](compiler.md)). The design reasons are in the [ASL design](../../topics/accel-lang/accel-lang-design.md) (section 3, the part list, and section 7, the SPIR-V backend).

```hg-diagram
flowchart LR
    SRC[".asl text"] --> PM["parseModule"]
    PM --> MOD[("ir::Module")]
    MOD --> PASSES["merge, fixToggles, resolveToggles,<br/>slice, computeInterface, checkContract"]
    PASSES --> LAY["assignPipelineLayout"]
    LAY --> LR["lowerReferences"]
    LR --> EM["spirv::emit (Tier)"]
    EM --> IM["lang::Intermediate<br/>spirv, interface, warnings"]
```

## Quick start

Parse a module and slice it to one output. From [`IrResolveTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrResolveTest.cpp#L344-L354) at `8b499b96d` (`parse` is the test's wrapper around `parseModule(name, source, EntryKind::eFragment, resolver)`; `sliceChecked` calls `slice` and checks that the input was not changed):

```cpp
TEST(SliceTest, DropsUnusedConstant) {
	const auto mod = parse(
		"const USED: f32 = 1.0;\nconst DEAD: f32 = 2.0;\n"
		"@output (mode = forward, id = \"color\") f32vec4 color;\n"
		"fn main() {\n\tcolor = f32vec4(USED);\n}\n"
	);
	ASSERT_EQ(mod.constants.size(), 2uz);
	const auto sliced = sliceChecked(mod, { "color" });
	ASSERT_EQ(sliced.constants.size(), 1uz);
	EXPECT_EQ(sliced.constants[0].name, "USED");
}
```

Every pass works like this: a `const` module in, a new module (or diagnostics) out.

## Data model

One `ir::Module` per source module (and later per merged stage). It is a plain value type: copyable, comparable by content, no pointers.

```cpp
struct Module {
	String name;
	Vector<String> sources;       // since W05.2: SourceLoc::source -> module or include name
	EntryKind entry;              // eVertex, eTessCtrl, eTessEval, eGeometry, eFragment, eCompute
	EntryAttributes attributes;   // local_size, early_fragment_tests, geometry/tess settings
	Vector<Toggle> toggles;
	Vector<TypeDesc> types;       // type table
	Vector<BindingDecl> bindings; // @input / @output / workgroup
	Vector<ConstantDecl> constants;
	Vector<FunctionDecl> functions;
	Vector<Expr> exprs;           // expression arena
	Vector<Stmt> stmts;           // statement arena
	Diagnostics warnings;         // non-fatal, not hashed
};
```

### Arenas and index handles

Function bodies are an AST stored in two flat arenas, `exprs` and `stmts`. Nodes point at each other with typed 32-bit indices (`ExprRef`, `StmtRef`, `TypeRef`, `BindingRef`, `FunctionRef`, `ConstantRef`); `~0` means "unset". Because nothing is a pointer, a module can be copied, two modules can be appended (shift every ref by an offset), and a pass can rebuild the arenas while keeping the meaning.

```hg-diagram
flowchart LR
    subgraph F["functions"]
        F0["[0] main()<br/>body = stmt 0"]
    end
    subgraph S["stmts"]
        S0["[0] eBlock<br/>children = 1"]
        S1["[1] eAssign<br/>lhs = expr 0, rhs = expr 1"]
    end
    subgraph E["exprs"]
        E0["[0] eNameRef 'color'<br/>binding = 2"]
        E1["[1] eConstruct f32vec4<br/>operands = 2, 3"]
        E2["[2] eNameRef 'src'<br/>local"]
        E3["[3] eLiteral '1.0'"]
    end
    subgraph B["bindings"]
        B2["[2] @output 'color'"]
    end
    F0 --> S0 --> S1
    S1 --> E0
    S1 --> E1
    E1 --> E2
    E1 --> E3
    E0 --> B2
```

The picture is `color = f32vec4(src, 1.0);` from the post-processing shader. `Expr` and `Stmt` are flat tagged structs: one `kind`, and only the members that kind uses are meaningful (see the comments in [`Ir/Module.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Module.ccm)).

| Arena | Kinds |
|-------|-------|
| `ExprKind` | literal, name ref, call, field (incl. swizzle), index, unary, binary, construct, builtin, ternary, range (`base[lo .. hi]`), non-uniform (`nonuniform(index)`, typed as its operand) |
| `StmtKind` | declare local, declare ref (alias), assign (`=`, `+=`, ...), expression, return, block, when, if, for, while, break, continue, discard |
| `TypeKind` | scalar, vector, matrix, array, struct, texture, sampler, image, region |

A descriptor array is an ordinary `array` type whose element is a texture, sampler or image (`isOpaque`); its count is 0 for `T[]`.

Every node keeps a `SourceLoc` for diagnostics; locations are never part of the content hash.

### Conditions and toggles

A `Toggle` is a name, its value list and a default. Declarations and `when` statements carry a `Condition` tree (`eTrue`, `eEquals`, `eNot`, `eAnd`, `eOr`). A `ToggleSet` is a sorted list of `(toggle, value)` pairs. `findUncovered` enumerates the combinations and returns the first one no arm covers; that is how "no body for 'F' at A=x, B=y" is found.

### The legacy bridge: `lang::Intermediate`

The older parts of the engine (module builder, pipeline compiler, effects) speak `lang::Intermediate`: a `Language` (dialect plus GLSL text blocks) and a `Representation` (variables with `SymbolId`, linkage and Vulkan location annotations). The IR rides along inside it as `smr<const ir::Module> ir`. Loading an `.asl` file fills `ir` (and the loaders mirror the declared interface into `rep`, so effect-level symbol enumeration still works). After composition, `lowerToIntermediate` fills `spirv` (the emitted words), `interface` (the `InterfaceDesc`), `warnings` and `ir`; it no longer builds a lowered `rep` (the adapter was removed in `84d4a21ae`). At `d0c66b4a` it filled `lang` and `rep` from the resolved module so the older code kept working. ([`Intermediate.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Intermediate.ccm#L30-L38), [`Lower.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Lower.cpp#L114-L147))

## The passes, in order

```hg-diagram
flowchart LR
    A["parse +<br/>typecheck"] --> B["merge"] --> C["fix +<br/>resolve toggles"] --> E["slice"] --> F["interface"] --> G["contracts"] --> H["layout"] --> D["lower<br/>references"] --> I["emit SPIR-V<br/>(spirv::emit)"]
```

Each pass takes a module by `const` reference and returns a new one (or diagnostics), so a pass can be tested alone with a hand-written input.

### parseModule

[`Ir/Parser.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Parser.ccm)

```cpp
using ModuleResolver = FnRef<Opt<String>(StringView name_)>;

Result<Module, Diagnostics> parseModule(
	StringView name_, StringView source_, EntryKind entry_, ModuleResolver includes_);
```

`Result` is `hg::Result`; it replaced `std::expected` across the engine in [#439](https://github.com/Heliogrim/Heliogrim-Engine/pull/439).

The lexer and a hand-written recursive-descent parser build the arenas. `#include <x>` asks the resolver for the source of `x` and parses it into the same module first. Parsing does not stop at the first error. `typecheck` then types every expression, infers `let` types, resolves overloaded calls by exact parameter types, and enforces the mutability, reference and loop rules from the [language page](asl.md). Two checks run only on a module without other errors, because they need the uniformity result: derivatives and barriers under divergent control, and unmarked or needlessly marked descriptor indices (`ASL0077`, `ASL0080`).

### merge

[`Ir/Merge.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Merge.ccm)

An `EffectProfile` injects library modules into every stage it compiles (for example the mesh-type bodies of `spec/defined.static.asl`). `merge` combines them with the stage module, profile modules first and the shader last:

- **Functions** by signature. Bodies under the same `@when` condition are the same variant; a second body is an error unless the earlier one is `@redefine (allow = true)`. Satisfied forward declarations disappear.
- **Bindings** by id. The same id collapses into one binding (conditions OR-ed) if type, mode, class, direction and `implicit` agree; anything else is an error naming both modules.
- **Toggles** by name, if value list and default agree.
- **Types** structurally, so `f32vec4` from two modules is one type.

```c
// profile module (merged first)
@redefine (allow = true) fn Albedo() -> f32vec3 { return f32vec3(1.0); }

// shader module (merged last): replaces the body, allowed by @redefine
// (its bindings albedo, albedo_sampler and the uv input are declared as usual)
fn Albedo() -> f32vec3 { return sample(albedo, albedo_sampler, uv).rgb; }
```

Merge holds no state and is deterministic for the same input order. It replaced the old text concatenation in `StageComposer` (preamble + macros + module text + shader text).

### fixToggles and resolveToggles

[`Ir/Resolve.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Resolve.ccm)

`fixToggles` picks one value per declared toggle from the `ToggleSources` (pass, profile, material, default; first wins and conflicts are warnings). `resolveToggles` then produces the module for exactly that combination:

- declarations whose condition is false are dropped;
- a `when` statement becomes its active arm;
- calls and binding uses re-resolve against what survives;
- the arenas are rebuilt by `compact` so they hold only the surviving code.

For `brdf/gbuffer.vs.asl` at `PassContext = DepthOnly`, the three `@output` declarations and the material `main` vanish; the result is a module with one `main` that writes `position`.

### lowerReferences: references become places (since W11.3)

[`Ir/References.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/References.ccm)

`lowerReferences(mod)` replaced `lowerRegions`. It runs inside `lowerToIntermediate`, right before `spirv::emit`, so every earlier pass and the content hash still see references and regions as written. The result has no range expression, region-typed value or reference declaration left:

- `let a = &mut P;` disappears. Each runtime index of `P` is frozen into a `const` at the borrow (`a$i<n>`), and every use of `a` becomes the full place.
- A region borrow `&mut P[lo .. hi]` becomes `a$off` and `a$len`; `a[i]` becomes `P[a$off + i]`, `len(a)` becomes `a$len`.
- A call that passes a reference or region to a function with a body is retargeted to a specialisation, one per callee and argument shape. A reference into a global root removes the parameter (each runtime index becomes a `u32` parameter `p$i<k>`); one into a local root passes the whole root; a region becomes `p$off, p$end` and `p$len` in the prologue.

`$` cannot appear in an ASL identifier, so these names never collide with user names (the reason the `__off` reservation went away). The header comment still spells them `a__off`; the code (`References.cpp`) uses `$`. A Dev-tier disassembly shows them sanitised, for example `%r_off` in `RegionTest.LowerRewritesIndex` ([`IrRegionTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrRegionTest.cpp#L85-L99)).

### lowerRegions: borrows become index math

[`Ir/Regions.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/d0c66b4a10d9f2e1395b4f134044fa228f330ea4/src/Engine.Accel.Lang/Ir/Regions.hpp)

!!! note "Historical: the `d0c66b4a` GLSL path"
    This section and its listing describe `lowerRegions` and the GLSL emitter at `d0c66b4a`. Both were removed in W11.3; `lowerReferences` above replaces them and the generated names now use `$` instead of `__`. The ASL side (the left tab) is unchanged and still compiles.

GLSL has no pointers or slices, so region borrows are rewritten into offsets. This runs last, inside `lowerToIntermediate` right before the GLSL emitter, so every earlier pass (and the content hash) sees the borrows as written. A local region becomes two constants; a function that takes a region is cloned per call site root.

=== "ASL"

    ```c
    workgroup scratch: u32[256];

    fn fill(v: &mut u32[], value: u32) {
    	for (let i: u32 = 0u; i < len(v); i += 1u) {
    		v[i] = value;
    	}
    }

    @compute (local_size = [32, 1, 1])
    fn main() {
    	const b: u32 = local_invocation_index * 8u;
    	{
    		let r = &mut scratch[b .. b + 8u];
    		r[1u] = 5u;
    	}
    	fill(scratch[0u .. 8u], 0u);
    }
    ```

=== "Emitted GLSL"

    ```glsl
    #version 460

    layout(std430) buffer;
    layout(local_size_x = 32, local_size_y = 1, local_size_z = 1) in;

    shared uint scratch[256];

    void fill__r0(const in uint v__off, const in uint v__end, const in uint value);

    void main()
    {
    	const uint b = (gl_LocalInvocationIndex * 8u);
    	{
    		const uint r__off = b;
    		const uint r__len = ((b + 8u) - r__off);
    		scratch[(r__off + 1u)] = 5u;
    	}
    	fill__r0(0u, 8u, 0u);
    }

    void fill__r0(const in uint v__off, const in uint v__end, const in uint value)
    {
    	const uint v__len = (v__end - v__off);
    	for (uint i = 0u; (i < v__len); i += 1u)
    	{
    		scratch[(v__off + i)] = value;
    	}
    }
    ```

The right tab is the emitter's actual output for the left tab (checked 2026-11-08). The region-taking `fill` is replaced by `fill__r0`, one copy per callee and region root, which takes the region as `[off, end)`. `len(v)` becomes `v__len`. A nested region (`&mut r[2u .. 4u]`) adds its offset to the parent's. The inner `{ }` is needed: while `r` is live, the call's `scratch[0u .. 8u]` might overlap it and is rejected (see [region rules](asl.md#compute-workgroup-memory-and-region-borrows)).

### slice

[`Ir/Slice.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Slice.ccm)

A pass rarely needs everything a shader can produce. `slice(mod, requiredOutputIds)` keeps only what the required outputs depend on, using a def-use walk over the function bodies:

- outputs not in the list are dropped with the statements writing them; builtins (`position`, `frag_depth`) always stay;
- a statement is live if it writes a kept output, a builtin or a non-local, or if its expressions call a function that might; a local definition is live if a live statement reads it;
- functions survive if `main` reaches them from live code; bindings survive if live code touches them.

Example, sliced to `["a"]`:

```c
@input (mode = forward, id = "uv") f32vec3 uv;
@input (mode = bind, id = "tex", class = texture) texture2darray tex;
@input (mode = bind, id = "tex-sampler", class = sampler) sampler smp;
@output (mode = forward, id = "a") f32vec4 a;
@output (mode = forward, id = "b") f32vec4 b;

fn helper() -> f32vec4 { return sample(tex, smp, uv); }

fn main() {
	a = f32vec4(1.0);
	b = helper();   // dropped with output b, helper and the tex, tex-sampler, uv bindings
}
```

The slice is conservative. A function that passes anything by `&mut`, whether to a user function or to a builtin like `sample_sparse(..., value)`, counts as "may write a kept target", even when the written place is a local. A statement calling it stays live, and so does the output it writes. For the same module with `fn helper() -> f32vec4 { let v = f32vec4(0.0); let c = sample_sparse(tex, smp, uv, v); return v; }`, the slice keeps `b` and all its bindings. In the shipped shaders this means slicing `brdf/gbuffer.fs.asl` (at `PassContext = Material`) to `["brdf-albedo"]` keeps every output and every function, because all three samplers use `sample_sparse`. Sound, but no saving.

An empty list keeps the module as it is. Slicing comes after toggle resolution because unresolved `@when` variants can name the wrong function.

### sliceResult

Added by W16.9; checked at [`ad9cc5081`](https://github.com/Heliogrim/Heliogrim-Engine/tree/ad9cc5081d3c2863d9bbad6bd165947ddceade6a), 2026-12-27. [`Ir/SliceResult.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Accel.Lang/Ir/SliceResult.ccm)

`sliceResult(mod, function, field)` rewrites a function that returns a struct so it returns only that member, and drops what it no longer needs. Toggles must be resolved first. It cuts only the named function. Where the whole struct is still built (`?:`, some constructors, a call that returns the struct) that work stays, and a `whole-struct-result` warning says so. Materials use it to make `coverage` from `surface`.

One `merge` rule changed with it: a later `@redefine (allow = true)` body no longer conflicts with an earlier fixed body; the fixed body stays. This is what lets a material replace a stage's default.

### computeInterface

[`Ir/Interface.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Interface.ccm)

Lists every binding of the resolved, sliced module as an `InterfaceEntry` (id, type, mode, class, direction, implicit, arrayed, patch, the declaration's source location `at`, `access` for storage buffers and images, and a module-independent `typeName`), sorted inputs first, then by id. Implicit outputs are entries too. This list is what tests assert and what the layout and contract checks read. The render graph uses `access` to derive a pass's reads and writes from its shader.

### checkContract and checkStageChain

[`Ir/Contract.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Contract.ccm)

```hg-diagram
flowchart LR
    VS["vertex interface<br/>out: world-position f32vec4"] -- "checkStageChain<br/>id + type must match" --> FS["fragment interface<br/>in: world-position f32vec4"]
    MAT["material bindings<br/>material.albedo, ..."] -- "checkContract" --> FS
    PASS["pass StageContract<br/>provides / requires"] -- "checkContract" --> FS
```

- `checkContract`: every bind input must have a class and be provided by the material or the pass; every requirement of the pass must be met by some shader output.
- `checkStageChain`: every forward input of stage N+1 must match a non-implicit forward output of stage N by id and type. Extra outputs are fine; vertex inputs are attributes and not checked.

Intended rule (battle plan S11): when the pass and the shader disagree, the shader interface is the contract and the pass gets the diagnostic. There are two callers. `resolveStageIr` uses the specification's `stageContract()` when it has one and treats every bind input the contract does not name as provided by the stage (a `shortcut:` until material bindings are wired); without a contract that is "provides every bind input, requires nothing", so only a missing bind class and unknown target symbols fail. The render graph's bind step (`Engine.Graphics.RenderGraph/Compile/Bind.cpp`) builds a `StageContract` per interface from the resources a pass binds and runs `checkContract` on it. Since W11.4 (`2795a882`) entries carry their declaration span and contract and stage-chain errors label both sides; see [compiler integration](compiler.md#limits) for the declared contract.

### assignLayout and assignPipelineLayout

[`Ir/Layout.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Layout.ccm)

This is where every number comes from. `assignPipelineLayout` runs one layout over the union of all stages, so an id used by vertex and fragment stage has the same slot in both. An id with another class, type or array count in two stages is an error that names both.

| Output | Rule |
|--------|------|
| Descriptor slots | set 0, ordered by class (uniform, storage, texture, sampler) then id, packed from binding 0. An array is one slot with a `count`: 1 for a single binding, N for `T[N]`, 0 for `T[]` |
| Bindless slots | an id in `bindlessIds` (`bindless.texture2d`, `.texture2darray`, `.texturecube`, `.texture3d`, `.sampler`) takes set 0 with its position in that list as binding. If a pipeline has one, every other slot is laid out from set 1 |
| Push ranges | packed in id order, offsets aligned to `max(alignment, 4)`, size = std430 size rounded to 4 |
| Input locations | ascending from 0 in id order; a matrix takes one per column, an array one per element. A stage directly behind another IR stage instead reads each input at the location its producer writes it |
| Output locations | numbered in interface (id) order, each taking its location count |
| Spec constant ids | distinct spec ids sorted, from 0, once per pipeline |

The layout can also **reuse** slots of existing layouts so shaders share descriptor set layouts. It trades three configurable costs:

```cpp
struct LayoutWeights {
	float unusedSlotCost = 1.0f;  // per binding number skipped to line up with an existing layout
	float extraLayoutCost = 4.0f; // per binding that gets a new number instead of reusing one
	float extraSetCost = 8.0f;    // for opening another descriptor set
};
```

A slot of an existing layout with the same class and structural type is reused if `unusedSlotCost * skipped < extraLayoutCost`. Example: an existing layout has `camera` (uniform, `f32mat4`) at binding 3; a new shader with a structurally equal uniform reuses binding 3 and skips 0..2 (cost 3 < 4). Had it been at binding 5, skipping 5 numbers costs more than a new binding, so it gets binding 0 instead. Output is deterministic for the same entries and weights, whatever their order.

std430 rules used for blocks and push ranges: `vec3` is 12 bytes aligned to 16, `mat4` is 64 bytes, array stride is the element size rounded to its alignment, structs are not rounded to `vec4` (unlike std140). An unsized array is valid only as the last member of a block; elsewhere the type is not laid out and no diagnostic says so ([#521](https://github.com/Heliogrim/Heliogrim-Engine/issues/521)).

### Uniformity and analysis

[`Ir/Uniformity.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Uniformity.ccm), [`Ir/Analysis.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Analysis.ccm)

`analyzeUniformity(mod, needsUniform)` answers three questions at once:

| Result | Per | Meaning |
|---|---|---|
| `uniformStmt`, `divergedBy` | statement | whether it can run under lane-dependent control, and the outermost condition that causes it |
| `uniformExpr`, `laneSource`, `laneKind`, `laneLeaf` | expression | whether the value is the same in every invocation of the group, and if not, the first operand that differs, where it is and why (`LaneSource`: forward input, builtin variable or call, user call, parameter, storage read, local, workgroup, resource) |
| `requiresUniform` | function | whether it holds a builtin that needs uniform control (`barrier`), directly or through calls |

The typechecker uses the first and the last for the barrier error and the derivative warnings, and the per-expression verdicts (new with [#522](https://github.com/Heliogrim/Heliogrim-Engine/pull/522)) for `nonuniform`: an index into a descriptor array whose verdict is lane-dependent needs the mark. What counts as uniform is listed on the [language page](asl.md#control-flow). Three rules are easy to miss:

- A read of a writable storage buffer is lane-dependent even at a uniform index; a read of an `access = read` one is uniform.
- A `return` or `break` makes the rest of the function or loop lane-dependent only when it stands under a lane-dependent condition.
- The result of a user function call is always lane-dependent (a `shortcut:` until there is a return-uniformity pass).

`usageOf` and `reachableFunctions` give per-function call and read/write sets; slicing and merge build on them.

### compact

[`Ir/Compact.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Compact.ccm)

The shared back half of `resolveToggles` and `slice`: given which functions, bindings, constants and statements survive, it rebuilds the arenas in one canonical order (pre-order per body, functions in order). Equal surviving code gives equal arenas whatever was dropped, which keeps content hashes stable.

## Variants and caching

[`Ir/Variant.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Variant.ccm)

```cpp
struct VariantKey {
	u64 mod;     // contentHash(module): name, entry, toggles, declarations, reachable code
	u64 toggles; // sorted toggle values
	u64 outputs; // sorted required output ids
};
```

`contentHash` is a streaming FNV-1a over the module's content. Types are hashed by structure, never by arena index, and unreachable arena nodes are never visited, so two equal modules hash equal even if their arenas differ. This replaces the old `HashedState` keys, which hashed object addresses and profile names and collided or missed.

| Cache | Key | Value |
|-------|-----|-------|
| `VariantCache` | `VariantKey` | `Resolved`: resolved + sliced module, interface, key |
| `PipelineLayoutCache` | `PipelineKey`: the stage `VariantKey`s in order, the follow mask and the `Tier` (at `d0c66b4a`: `Vector<VariantKey>`) | `ResolvedPipeline`: stages, per-stage layouts, lowered intermediates, vertex inputs |

Both build outside the lock; if two threads build the same key, the first result is kept and returned to both. A null build result is not cached, so a failing variant is retried (and reported) on the next request.

Both caches guard their map with a `FiberSharedMutex`: a lookup takes the shared lock, only an insert takes the exclusive one ([`Variant.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Variant.cpp#L238-L278)). The disk cache above them is on the [compiler page](compiler.md#pipeline-cache-w132).

## Testing a pass

Every pass is a free function over values, so a test is "parse, run, compare":

```cpp
TEST(IrSliceTest, DropsUnrequestedOutput) {
	const auto mod = parse(
		"@output (mode = forward, id = \"a\") f32 a;\n"
		"@output (mode = forward, id = \"b\") f32 b;\n"
		"fn main() { a = 1.0; b = 2.0; }\n");
	const auto sliced = slice(mod, std::array { String { "a" } });
	const auto entries = computeInterface(sliced);
	ASSERT_EQ(entries.size(), 1uz);
	EXPECT_EQ(entries[0].id, "a");
}
```

(Illustrative; the real tests live in `src/Engine.Accel.Lang.Test/Ir*Test.cpp`.)

A real one, [`SliceTest.DepthOnlyDropsLightingAndItsFunctionsAndBindings`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrResolveTest.cpp#L321-L342), slices a lit shader to `depth` and asserts the surviving functions (`Depth`, `main`) and bindings. There is no `IrSliceTest.cpp`; the slice tests live in `IrResolveTest.cpp`.

## Recipes

### Run a module through the whole back end in a test

Parse, lower references, lay out, emit at the Dev tier and disassemble. This is the helper the Lang tests use, [`IrSpirvText.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrSpirvText.hpp#L23-L41) at `8b499b96d`:

```cpp
[[nodiscard]] inline SpirvText spirvOf(hg::ref<const hg::engine::accel::lang::ir::Module> parsed_) {
	using namespace hg::engine::accel::lang::ir;
	auto lowered = lowerReferences(parsed_);
	if (not lowered.has_value()) {
		return SpirvText { std::move(lowered).error(), {} };
	}

	auto layout = assignLayout(computeInterface(*lowered), lowered->types, {});
	layout.specConstants = assignSpecConstants(lowered->constants);
	auto res = spirv::emit(*lowered, layout, Tier::eDev);
	if (not res.diagnostics.empty()) {
		return SpirvText { std::move(res.diagnostics), {} };
	}

	spvtools::SpirvTools tools { SPV_ENV_VULKAN_1_3 };
	std::string text {};
	EXPECT_TRUE(tools.Disassemble(res.words, &text, SPV_BINARY_TO_TEXT_OPTION_NO_HEADER | SPV_BINARY_TO_TEXT_OPTION_FRIENDLY_NAMES));
	return SpirvText { {}, hg::String { text } };
}
```

**Pitfall**: this skips merge, toggles, slice and the stage chain, and lays out one stage alone. Binding numbers can differ from a real pipeline, where `assignPipelineLayout` lays out all stages together. For pipeline-level checks use `composePipelineIr` as `StageComposerIrTest.cpp` does ([compiler page](compiler.md#quick-start)).

### Add an IR pass

1. Write it as a free function over values in `Engine.Accel.Lang`: declare it in a partition `Ir/<Name>.ccm` (`export module Engine.Accel.Lang:Ir.<Name>;`), define it in `Ir/<Name>.cpp`, and add `export import :Ir.<Name>;` to `CxxModule.ixx`. `ref<const Module>` in, `Module` or `Result<Module, Diagnostics>` out. Never mutate the input; `sliceChecked` in `IrResolveTest.cpp` asserts exactly that for `slice`.
2. If it drops code, finish through `compact` so equal surviving code gives equal arenas and equal content hashes.
3. Report failures as `Diagnostic`s with a code from `Diagnostic/Codes.ccm` and a span from `spanIn(mod, loc)` ([diagnostics walkthrough](../diagnostics/index.md#walkthrough-add-a-code-emit-it-word-it-test-it)); add the golden row.
4. Call it from `resolveStageIr` (per stage, before the variant is cached) or from `lowerToIntermediate` (per pipeline, after layout), in `Engine.Accel.Compile/Stage/StageIr.cpp` or `Ir/Lower.cpp`.
5. Test it alone in a new `Ir<Name>Test.cpp` with parsed modules, as the quick start does.

**Pitfall**: a pass that changes what is emitted for the same input changes shipped pipelines. Bump `accelToolchainVersion` in [`Ir/Toolchain.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Toolchain.ccm#L10), or players keep stale SPIR-V from the disk cache. A new IR field must go into `contentHash` in `Ir/Variant.cpp`, or two different modules share one cached variant.

### Check what a variant resolves to

Call `fixToggles(mod, ToggleSources { .pass = ..., .profile = ..., .material = ... })` and then `resolveToggles(mod, fixed->toggles)`; `ResolveTest.PassValueWinsOverMaterialWithWarning` in [`IrResolveTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrResolveTest.cpp#L245-L256) shows the precedence and the warning. **Pitfall**: in the engine only the profile source is fed (`StageIr.cpp` passes empty pass and material sources), so a test that sets `.pass` shows behaviour the engine does not use yet.

## Reference

All in namespace `hg::engine::accel::lang::ir`, folder [`Ir/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir) at `8b499b96d`.

| Function or type | What it does | Module file |
|---|---|---|
| `Module`, `Expr`, `Stmt`, `TypeDesc`, `BindingDecl`, `FunctionDecl`, `spanIn` | the data model; `spanIn` turns a `SourceLoc` into a `diag::SourceSpan` | [`Module.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Module.ccm) |
| `parseModule(name, source, entry, includes)`, `ModuleResolver` | lex, parse, includes, typecheck | [`Parser.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Parser.ccm) |
| `merge(modules)` | profile modules first, shader last | [`Merge.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Merge.ccm) |
| `fixToggles`, `resolveToggles`, `ToggleSources` | pick one combination, drop inactive code | [`Resolve.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Resolve.ccm) |
| `slice(mod, requiredOutputIds)` | keep what the outputs need | [`Slice.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Slice.ccm) |
| `computeInterface`, `describeInterface`, `InterfaceEntry`, `InterfaceDesc` | the interface list; the per-entry description stored in the intermediate | [`Interface.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Interface.ccm) |
| `checkContract`, `checkStageChain`, `StageContract`, `ContractEntry`, `declared` | interface checks against the pass and the previous stage | [`Contract.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Contract.ccm) |
| `assignLayout`, `assignPipelineLayout`, `assignSpecConstants`, `assignPipelineSpecConstants`, `bindlessBinding`, `Layout`, `LayoutWeights` | every set, binding, descriptor count, location, push offset and `constant_id` | [`Layout.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Layout.ccm) |
| `lowerReferences` | references and regions to places | [`References.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/References.ccm) |
| `lowerToIntermediate(resolved, layout, tier, vertexOffsets)` | `lowerReferences`, `spirv::emit`, `describeInterface`; checks vertex offsets | [`Lower.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Lower.ccm) |
| `spirv::emit(lowered, layout, tier)`, `EmitResult` | SPIR-V words for `main`; `eBuild` runs `spirv-opt`, `eDev` keeps names and `OpLine` and validates | [`Spirv/SpirvEmitter.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Spirv/SpirvEmitter.ccm) |
| `spirv::validate`, `spirv::optimize` | `spirv-val` and the `spirv-opt` performance recipe, Vulkan 1.3 | [`SpirvValidate.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Spirv/SpirvValidate.ccm), [`SpirvOptimize.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Spirv/SpirvOptimize.ccm) |
| `Tier` | `eBuild`, `eDev`, `eDeep` (emits as `eDev`) | [`Tier.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Tier.ccm) |
| `contentHash`, `VariantKey`, `makeVariantKey`, `PipelineKey`, `VariantCache`, `PipelineLayoutCache`, `Resolved`, `ResolvedPipeline` | content keys and the in-memory caches | [`Variant.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Variant.ccm) |
| `accelToolchainVersion` | bump when emitted output changes for the same input | [`Toolchain.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Toolchain.ccm) |
| `analyzeUniformity`, `usageOf`, `reachableFunctions` | uniformity per statement and per expression; per-function call and read/write sets | [`Uniformity.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Uniformity.ccm), [`Analysis.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Analysis.ccm) |

## Debugging

- **Disassemble.** In a test, `spirvOf` (above) or `spvtools::SpirvTools { SPV_ENV_VULKAN_1_3 }.Disassemble(intermediate.spirv, &text, ...)` on a composed stage, as `disassembly()` in `StageComposerIrTest.cpp` does. Use `Tier::eDev`: the Build tier drops names and runs `spirv-opt`, so its output is hard to read.
- **`internal-spirv-invalid` (`ASL0071`)** means `spirv-val` rejected the emitter's output: an emitter bug, not a shader bug. Reproduce it with `spirvOf` and add the construct to `IrSpirvGateTest.cpp`.
- **`internal-spirv-optimize` (`ASL0074`)** is a warning: `spirv-opt` failed and the unoptimised module ships. `SpirvOptBuild.EngineShadersOptimizedAreValid` fails on it for engine shaders.
- **A variant is not reused.** Compare `makeVariantKey` of the two inputs: the module hash, the sorted toggle values and the sorted required outputs. A different contract (ids, classes, type names) is a different key too; contract locations are not.

## Changing it

- Tests: `Heliogrim-Engine.Accel.Lang.Test` (one `Ir*Test.cpp` per area, plus `IrSpirvEmitTest`, `IrSpirvWriterTest`, `IrReferenceTest`, `IrConversionTest`, the diagnostic goldens) and `Heliogrim-Engine.Accel.Compile.Test` (`IrSpirvGateTest` validates composed modules and every engine shader; it needs the asset checkout at `assets/shader`).
- A new statement kind must be handled by `Analysis`, `Slice`, `Compact`, `Resolve`, `References`, `Uniformity`, the SPIR-V emitter (`Spirv/SpirvFunctions.cpp`) and `contentHash`.
- A new expression kind that only has operands is walked generically by most passes. `eNonUniform` shows the places that need code: `Parser.Body.cpp`, `Typecheck.cpp`, `Uniformity.cpp`, `Spirv/SpirvFunctions.cpp` and `Spirv/SpirvTypes.cpp`.
- Anything that changes emitted words for an unchanged input bumps `accelToolchainVersion`.
