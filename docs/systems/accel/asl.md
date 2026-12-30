# ASL Language

**Status**: <span class="hg-status design">experimental</span>
**Verified against**: engine commit [`8b499b96d`](https://github.com/Heliogrim/Heliogrim-Engine/tree/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60) (`master`), 2026-12-26, checked by reading the code; nothing was built or run. Rechecked: types, descriptor arrays, annotation keys, uniformity, builtin variables, keywords, the codes `ASL0077` to `ASL0081`, and every snippet and link that names `8b499b96d`. Not rechecked since [`f4ed2f8db`](https://github.com/Heliogrim/Heliogrim-Engine/tree/f4ed2f8db42bc435538a092bd5d386cfc8adcdf7) (2026-12-05): functions, toggles and the wording of the older errors. The borrow and region rules are from [`d0c66b4a`](https://github.com/Heliogrim/Heliogrim-Engine/tree/d0c66b4a10d9f2e1395b4f134044fa228f330ea4) (2026-11-08). Shader files under `assets/shader/` are in the separate asset checkout, so they have no permalink; they were read on 2026-12-05.
**Source of truth**: [`Ir/Lexer.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Lexer.cpp), [`Ir/Parser.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Parser.cpp), [`Ir/Parser.Body.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Parser.Body.cpp), [`Ir/Typecheck.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Typecheck.cpp), [`Ir/Builtin.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Builtin.ccm), [`Diagnostic/Codes.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Diagnostic/Codes.ccm)

**Related**: [ASL design](../../topics/accel-lang/accel-lang-design.md) (sections 2 to 5, 7.2 language core, 7.3 references, [8 `nonuniform`](../../topics/accel-lang/accel-lang-design.md#8-w115-b5-nonuniform-descriptor-indices)), [diagnostics](../diagnostics/index.md) (the code table), [render graph](../render-graph/index.md) (how a pass binds what a shader declares).

ASL (Accel Shading Language) is the engine's shader language. It reads like GLSL with Rust-style declarations. One `.asl` file is one **module**; a module with `fn main` is a shader stage, a module without one is a library. Part of the [Accel shader toolchain](index.md).

!!! note "What ASL is for"
    ASL exists so that a shader states its own interface. You name every input, output and binding with a string id; the toolchain assigns set, binding, location and `constant_id` numbers. You never write a number for any of them.

## Overview

Write ASL for every engine shader: there is no other shader source. Use it when a render graph pass, a GPU harness test or an editor default effect needs a vertex, fragment, geometry, tessellation or compute stage.

Do not use it (yet) for mesh, task or ray-tracing stages: no entry kind exists. A compute module becomes a Vulkan compute pipeline since [#426](https://github.com/Heliogrim/Heliogrim-Engine/pull/426) ([recipe](#write-a-compute-shader)). How a module is compiled is on the [IR page](ir.md) and the [compiler page](compiler.md).

## Quick start

The smallest complete stage: one output, one function, a `main`. It is the stage source the compile tests use, from [`StageComposerIrTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/StageComposerIrTest.cpp#L44-L56) at `8b499b96d`, as ASL text (the test holds it as C++ string literals). The first block is a profile module that supplies the body of `Tint`; the second is the shader, which only declares it:

```c
// profile module
@input (mode = bind, id = "camera", class = uniform) block camera { f32vec4 tint; };
@input (mode = bind, id = "block", class = push) block push { u32 cascade; };
fn Tint() -> f32vec4 { return camera.tint * f32(push.cascade); }
```

```c
// fragment stage
@output (mode = forward, id = "color") f32vec4 color;
@output (mode = forward, id = "other") f32vec4 other;
fn Tint() -> f32vec4;
fn main() {
	color = Tint();
	other = f32vec4(0.0, 0.0, 0.0, 1.0);
}
```

`f32(push.cascade)` is an explicit conversion: `camera.tint * push.cascade` would be `implicit-conversion` (`ASL0069`). To compile a file and use it in a pass, follow the [toolchain quick start](index.md#quick-start).

## Module structure

A module is, in order:

1. `#include <path>` lines (must come before any declaration).
2. Declarations, in any order: toggles, constants, structs, bindings, `workgroup` variables and functions.

```c
#include <shared/math.asl>                         // 1. includes first

toggle Shadows : { Off, Pcf } = Pcf;               // toggle
const EXPOSURE: f32 = 4.5;                         // module constant
struct Light { f32vec4 position; f32vec4 color; }; // struct

@input (mode = bind, id = "lights", class = storage) block lights { Light[] items; };
@output (mode = forward, id = "color") f32vec4 color;

fn shade(l: &Light) -> f32vec3 { return l.color.rgb * EXPOSURE; }  // function
fn main() { color = f32vec4(shade(lights.items[0u]), 1.0); }      // entry point
```

`#include` is module-level, not textual: the included module is parsed into the same result before the includer, each module at most once per parse. The stage kind (vertex, fragment, ...) is not written in the file; the loader passes it to `parseModule`, and the file name convention is `name.vs.asl`, `name.fs.asl`.

## Types

| Kind | Spelling | Notes |
|------|----------|-------|
| Scalar | `f16`, `f32`, `f64`, `s8` to `s64`, `u8` to `u64`, `bool` | `s` = signed, `u` = unsigned; the number is the bit width |
| Vector | `f32vec3`, `u32vec2`, `s16vec4`, ... | 2 to 4 components |
| Matrix | `f32mat4`, `f32mat4x3` | float only; `matCxR` = C columns, R rows |
| Array | `T[4]`, `T[]` | the count is an integer literal. `T[]` (unsized) only as the last member of a storage block, as a stage input array, or as a [descriptor array](#descriptor-arrays) |
| Struct | `struct Name { T a; U b; };` | |
| Texture | `texture1d`, `texture2d`, `texture2darray`, `texture3d`, `texturecube` | sampled with a separate `sampler` |
| Sampler | `sampler` | |
| Storage image | `image2d<rgba8>` | formats `rgba8`, `rgba16f`, `r32f`, `r32ui`; compute modules only |
| Descriptor array | `texture2d[4]`, `texture2d[]`, `sampler[4]`, `image2d<rgba8>[4]` | only as a bound resource, one dimension; see [descriptor arrays](#descriptor-arrays) |

Textures, samplers and images are **opaque**: use one directly in a builtin call. Storing it in a local, passing it to your own function, returning it or borrowing it is `opaque-value-escape` (`ASL0081`).

There are **no implicit numeric conversions**. An untyped literal adapts to its context (`0` compared to an `f32` is `0.0`), but `s32 * f32` is an error. Types narrower or wider than 32 bits make the SPIR-V emitter declare the capability they need (`Int8`, `Float16`, `StorageBuffer16BitAccess`, `StoragePushConstant8`, ...; [`SpirvFeatures.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Spirv/SpirvFeatures.cpp#L38-L93)). An 8-bit type in a stage input or output is `unsupported-feature` (`ASL0073`); 16-bit ones need `StorageInputOutput16`.

Convert with a constructor, reinterpret bits with `bitcast<T>`. From [`IrConversionTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrConversionTest.cpp#L67-L147) at `8b499b96d`, lines combined from several tests, each a statement inside `fn main`:

```c
let i: s32 = 1;
let x = f32(i);                    // constructor converts; s32vec2 -> u32vec2 and bool -> u32 work the same way
let f: f32 = 1.0;
let v = s32vec2(s32(f), 1);        // constructor arguments convert explicitly too
let bits = bitcast<u32>(f);        // same size only; bitcast<u64>(f) is bitcast-size (ASL0070)
let b: u8 = 300;                   // literal-out-of-range (ASL0068)
```

`bool(x)` from a number is a `type-mismatch`; write a comparison. The `implicit-conversion` error carries a fix such as ``write `f32(a)` ``.

## Inputs, outputs and bindings

Every interface variable carries an annotation. `mode` says how the value arrives:

- `mode = forward`: passed between stages (vertex attributes, varyings, fragment outputs). Gets a location.
- `mode = bind`: a resource bound through a descriptor or push constant. Needs a `class`.

```c
// stage-to-stage values
@input  (mode = forward, id = "local-uv") f32vec2 local_uv;
@output (mode = forward, id = "color")    f32vec4 color;

// descriptor resources
@input (mode = bind, id = "material.albedo",         class = texture) texture2darray mat_albedo;
@input (mode = bind, id = "material.albedo-sampler", class = sampler) sampler mat_albedo_sampler;

// a bound block: anonymous struct type, used as camera.vp
@input (mode = bind, id = "camera", class = uniform) block camera { f32mat4 vp; };

// writable storage buffer
@input (mode = bind, id = "buf", class = storage, access = read_write) block buf { u32[] data; };

// push constants
@input (mode = bind, id = "draw", class = push) block draw { u32 cascade; };
```

| Key | Values | Meaning |
|-----|--------|---------|
| `mode` | `forward`, `bind` | see above |
| `id` | string | identity across modules, stages, passes and materials |
| `class` | `uniform`, `storage`, `texture`, `sampler`, `push`, `image` | descriptor kind (bind only) |
| `access` | `read`, `write`, `read_write` | storage and image bindings; default `read` |
| `packing` | `std140`, `std430` | block layout |
| `patch` | `true` | per-patch value between tessellation stages |

**The `id` is the identity**, not the variable name. Two modules may name the variable differently; if the ids match, they are the same resource. The same id with a different type in two modules of one stage is a merge error naming both.

`implicit` marks an output with no GLSL variable behind it. The depth-only fragment shader uses it to declare that it produces `depth` (written by fixed-function hardware), so the pass can require it:

```c
@output (mode = forward, id = "depth") implicit f32 depth;

@fragment (early_fragment_tests = true)
fn main() {
}
```

Geometry and tessellation inputs are written as unsized arrays, one element per vertex: `@input (mode = forward, id = "world-pos") f32vec4[] p;`.

### Descriptor arrays

A binding of class `texture`, `sampler` or `image` may be an array. The element index picks the descriptor:

```c
@input (mode = bind, id = "textures", class = texture) texture2d[] textures;
@input (mode = bind, id = "samplers", class = sampler) sampler[4] samplers;
@input (mode = bind, id = "p", class = push) block p { u32 k; };
@input (mode = forward, id = "material") u32 material;
@input (mode = forward, id = "uv") f32vec2 uv;
@output (mode = forward, id = "color") f32vec4 color;
fn main() {
	color = sample(textures[nonuniform(material)], samplers[p.k], uv);
}
```

(from [`IrSpirvGateTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/IrSpirvGateTest.cpp#L307-L317) at `8b499b96d`)

| Form | Descriptors in the set | Where the size comes from |
|---|---|---|
| `T[N]` | N, from 1 to 1024: an integer literal, or a module `const` (not `@spec`) with a literal value (`maxLayoutDescriptorCount`, [`Module.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Module.ccm#L267); otherwise `invalid-array-size`, `ASL0032`) | the shader |
| `T[]` | 4 (`runtimeArrayBound`, [`BindLayout.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Pipeline/Bind/BindLayout.hpp#L24)) | a fixed engine bound; nothing checks the index in the shader, so an index of 4 or more is out of bounds |
| `T[]` with a bindless id | the capacity of the device's `BindlessSet` | the device; see below |

The ids `bindless.texture2d`, `bindless.texture2darray`, `bindless.texturecube`, `bindless.texture3d` and `bindless.sampler` name the device-wide table. The layout pass puts them in set 0 at the binding with their number in that list ([`Layout.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Layout.ccm#L55-L64)), and every other binding of the pipeline then starts at set 1. The pass binds nothing for it: the C++ side adds a view to the table and passes the slot number to the shader.

An index that is the same in every invocation needs no mark (`samplers[p.k]`). An index that can differ needs `nonuniform(...)`, otherwise the hardware may read one invocation's descriptor for all of them; the checker enforces it. The [recipe](#index-a-descriptor-array-with-nonuniform) shows both sides, [the code table](#asl0077-to-asl0081-descriptor-arrays-and-opaque-values) the errors.

## Constants and specialisation constants

```c
const EXPOSURE: f32 = 4.5;                                   // must be a constant expression
@spec (id = "sample-count") const SAMPLE_COUNT: u32 = 1024u; // Vulkan specialisation constant
```

A `@spec` constant gets its `constant_id` from the layout pass, numbered once per pipeline from the sorted spec ids. Inside functions, `const` is an immutable local whose initialiser may be any expression.

## Functions

```c
fn saturate(v: f32vec3) -> f32vec3 {
	return clamp(v, 0.0, 1.0);
}

fn GetWorldNormal() -> f32vec4;   // forward declaration: a body must come from another module
```

- **Overloads** are allowed and resolved by exact parameter types; there are no generics.
- **Forward declarations** state a signature the module needs. After merging, every declared function needs exactly one body per toggle combination; the error names the function and the missing combination.
- **`@redefine (allow = true)`** on a function lets a later module replace its body (last one wins). Without it, a second body is an error.

### Parameters and references

Everything is immutable unless you say otherwise.

| Parameter | Meaning | Emitted GLSL (before W11.3) |
|-----------|---------|--------------|
| `x: T` | immutable value | `const in T x` |
| `x: &T` | immutable reference | `const in T x` |
| `x: &mut T` | mutable reference | `inout T x` |

Since W11.3 there is no GLSL: `lowerReferences` rewrites a reference parameter before SPIR-V is emitted. A reference into a global (binding, `workgroup` variable, constant, builtin) disappears and the callee reads the place itself; a reference into a local keeps a parameter of the root's type; each runtime index becomes an extra `u32` parameter. One copy of the callee is made per argument shape ([`References.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/References.ccm#L12-L31)).

Locals:

```c
struct Light { f32vec4 position; f32vec4 color; };
@input (mode = bind, id = "lights", class = storage) block lights { Light[] items; };
@input (mode = bind, id = "out", class = storage, access = read_write) block out_data { f32vec4[] values; };

fn main() {
	let i: u32 = 0u;
	let v = f32vec3(1.0);

	let a = 1.0;            // mutable, type inferred
	let b: u32 = 0u;        // mutable, typed
	f32vec3 c = f32vec3(0); // GLSL-style typed local, mutable
	const n = normalize(v); // immutable; any initialiser

	let L = &lights.items[i];         // read-only alias: no copy
	let o = &mut out_data.values[i];  // writable alias (index the member, not the block)
	o = L.color;
}
```

A local reference is an **alias**, not a variable: reference lowering (the GLSL emitter before W11.3) replaces every use with the place expression and freezes a non-constant index into a `const` temporary at the alias point. `let L = &lights.items[i]; L.color` therefore costs no copy of the struct.

Rules that keep references safe without lifetimes:

- references exist only as parameters and locals: no reference returns, no references in structs;
- an alias cannot be re-bound; `const l = &mut x;` is an error;
- you cannot assign through `&`, to a read-only binding, a constant or a read-only builtin;
- a `&mut` argument may not share its root with another argument of the same call (`F(a, a)` is an error), because GLSL `inout` copies in and out and aliasing would change the result.

## Control flow

`if`/`else`, `for`, `while`, `break`, `continue`, `return`, `discard` and the ternary `c ? a : b` work as in GLSL, with two rules for GPU execution:

!!! warning "Loops must have a real exit condition"
    On SIMT hardware, a `break` under a lane-dependent condition only masks that lane; the wave stays in the loop until every active lane has left. `while (true)` and `for (;;)` are rejected: write a bounded condition.

```c
// rejected: lanes that never reach break keep the whole wave looping
while (true) { if (done) { break; } }

// accepted: bounded
let minLod = 1.0;
while (!sparse_resident(code) && minLod < 14.0) {
	code = sample_sparse_clamp(tex, smp, uv, minLod, value);
	minLod += 1.0;
}
```

The **uniformity analysis** gives every statement a verdict (uniform or lane-dependent control) and, since [#522](https://github.com/Heliogrim/Heliogrim-Engine/pull/522), every value too:

- `barrier()` under lane-dependent control (directly or inside a called function) is an **error**: lanes that skip it deadlock the workgroup.
- Derivatives (`dFdx`, `fwidth`), implicit-LOD `sample` and `sample_sparse*` under lane-dependent control are **warnings**: GLSL leaves their result undefined. The sparse retry loops in `brdf/gbuffer.fs.asl` trigger this warning on purpose; the file says so in a comment.
- A lane-dependent index into a descriptor array without `nonuniform` is an **error** (`ASL0077`).

Uniform means: the same in every invocation of the group, which for compute is the workgroup. What counts as uniform ([`Uniformity.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Uniformity.cpp#L124-L217)):

| Uniform | Lane-dependent |
|---|---|
| literals, constants, `@spec` constants | stage inputs (`mode = forward`), function parameters |
| push constants, uniform buffers | storage buffers with `access = write` or `read_write` (another invocation may have written), `workgroup` variables |
| storage buffers with `access = read`, at a uniform index | samples, image loads, atomics, derivatives |
| `workgroup_id`, `num_workgroups`, `patch_vertices` | every other builtin variable, `view_index` included |
| maths, `bitcast`, `texture_size` and `image_size` of uniform operands | the result of any call to your own function |
| a local whose every assignment is uniform and under uniform control | a local assigned in a lane-dependent branch |

The table is conservative: a function that returns its uniform argument still counts as lane-dependent.

## Toggles and `@when`

A toggle is a named switch with a closed set of values and a default. `@when` makes a declaration, a block of declarations or a statement depend on toggle values. The toolchain resolves one combination per variant; code that is not active does not exist in that variant, including its bindings.

```c
#include <spec/defined.static.asl>   // declares VertexOutputPosition, VertexWorldPosition, ...
#include <spec/defined.skeletal.asl>

toggle PassContext : { DepthOnly, Material } = Material;

@when (PassContext == Material) {
	@output (mode = forward, id = "world-position") f32vec4 world_position;

	fn main() {
		position = VertexOutputPosition();
		world_position = VertexWorldPosition();
	}
}

@when (PassContext == DepthOnly)
fn main() {
	position = VertexOutputPosition();
}
```

Conditions combine with `&&`, `||`, `!`, `any(...)`, `all(...)` and `none(...)`.

Values are fixed from four sources, strongest first: **pass > profile > material > module default**. A weaker source that disagrees with a stronger one is a warning and the stronger value wins; an unknown toggle or a value outside the declared set is an error.

Exhaustiveness is checked for code that is actually used. `spec/defined.asl` declares `fn GetWorldNormal() -> f32vec4;` next to `toggle MeshType : { Static, Skeletal }`. If a shader includes it and calls `GetWorldNormal()`, but only `defined.static.asl` is merged in, resolving `MeshType = Skeletal` fails with `no body for 'GetWorldNormal()' at MeshType=Skeletal`. A forward declaration nobody calls needs no body. Calling a function that no included module declares fails earlier, at parse: `unknown function 'GetWorldNormal'` (`ASL0031`).

## Stage attributes

Execution attributes go on `fn main`. An attribute that does not fit the stage is an error.

```c
@compute (local_size = [8, 8, 1])
@geometry (input = triangles, output = triangle_strip, max_vertices = 3, invocations = 1)
@tess_ctrl (output_vertices = 3)
@tess_eval (domain = triangles, spacing = equal, winding = ccw)
@fragment (early_fragment_tests = true)
```

## Compute: workgroup memory and region borrows

A module-scope `workgroup` variable is shared by the workgroup (GLSL `shared`):

```c
workgroup tile: f32[64];

@compute (local_size = [64, 1, 1])
fn main() {
	tile[local_invocation_index] = 1.0;
	barrier();
}
```

**Region borrows** hand out windows of a buffer or workgroup array, for example one slice of a scratchpad per thread. A region parameter is `&mut T[]`; a region is made with `base[lo .. hi]`; `len(r)` is its length.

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
		let r = &mut scratch[b .. b + 8u];   // this lane's window
		r[1u] = 5u;                          // writes scratch[b + 1u]
	}
	fill(scratch[0u .. 8u], 0u);             // pass a region to a function
}
```

A borrow stays live until the end of its block. Without the inner `{ }`, the `fill` call is rejected: `'&mut' argument 'scratch[0u .. 8u]' overlaps live borrow 'scratch[b .. (b + 8u)]' of call to 'fill'`. `b .. b + 8u` and `0u .. 8u` may overlap, and the checker cannot prove otherwise.

Rules:

- the root must be a storage buffer or a `workgroup` array; a local or parameter array is an error;
- the root itself may not carry a runtime index (`buf.data[i][0 .. 4]` is rejected);
- while a region is live, other borrows of the same root must be provably disjoint (different fields, constant indices, non-intersecting constant ranges, or ranges where one's `hi` is literally the other's `lo`); anything unprovable counts as an overlap;
- no user name is reserved for the lowering: since W11.3 the generated names contain `$` (`v$off`, `v$len`, `v$end`, `p$i<k>`; [`References.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/References.cpp#L367-L384)), which no identifier can contain. Reserved are the keywords and the builtin `bitcast` (`reserved-name`, `ASL0011`). At `d0c66b4a` the suffixes `__off`, `__len`, `__end`, `__i<k>`, `__r<k>` and the prefix `_hg_` were reserved.

The [IR page](ir.md#lowerregions-borrows-become-index-math) shows what this lowers to.

## Builtins

Builtin variables use readable names and map to GLSL:

| ASL | GLSL | Stages |
|-----|------|--------|
| `position` | `gl_Position` | vertex, geometry, tessellation |
| `frag_coord`, `front_facing`, `frag_depth` | `gl_FragCoord`, `gl_FrontFacing`, `gl_FragDepth` | fragment |
| `vertex_index`, `instance_index` | `gl_VertexIndex`, `gl_InstanceIndex` | vertex |
| `view_index` | `gl_ViewIndex` | all graphics stages; needs multiview |
| `input_position[i]`, `output_position[i]` | `gl_in[i].gl_Position`, `gl_out[i].gl_Position` | input: geometry, tessellation; output: tessellation control |
| `global_invocation_id`, `local_invocation_id`, `local_invocation_index`, `workgroup_id`, `num_workgroups` | `gl_GlobalInvocationID`, ... | compute |
| `tess_level_outer`, `tess_level_inner`, `patch_vertices` | `gl_TessLevelOuter`, `gl_TessLevelInner`, `gl_PatchVerticesIn` | tessellation control and evaluation; the levels are writable in control |
| `tess_coord` | `gl_TessCoord` | tessellation evaluation |
| `invocation_id` | `gl_InvocationID` | geometry, tessellation control |
| `primitive_id`, `layer` | `gl_PrimitiveID`, `gl_Layer` | geometry only; `layer` is an output. A fragment shader cannot read `primitive_id` ([#497](https://github.com/Heliogrim/Heliogrim-Engine/issues/497)) |

Builtin functions: GLSL math (`abs`, `clamp`, `mix`, `smoothstep`, `pow`, `dot`, `cross`, `normalize`, `reflect`, `inverse`, ...), derivatives, sampling (`sample`, `sample_lod`, `sample_sparse`, `sample_sparse_clamp`, `sparse_resident`, `texture_size`), images (`image_load`, `image_store`, `image_size`), atomics (`atomic_add`, `atomic_min`, ..., `atomic_comp_swap`), `barrier`, `memory_barrier_shared`, `cameraRelative` for large-world positions, and `emit_vertex`/`end_primitive` for geometry. Using a builtin the stage does not have is an error on the merged stage.

## Recipes

### Write a compute shader

Read one storage buffer, write another, with the element count as a push constant. From the test harness, [`ComputeEffect.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Harness/ComputeEffect.hpp#L12-L20) at `8b499b96d`:

```c
@input (mode = bind, id = "src", class = storage, access = read) block src { u32[] values; };
@output (mode = bind, id = "dst", class = storage, access = write) block dst { u32[] values; };
@input (mode = bind, id = "count", class = push) block count { u32 n; };
@compute (local_size = [64, 1, 1])
fn main() {
	let i = global_invocation_id.x;
	if (i < count.n) { dst.values[i] = src.values[i] * 3u + i; }
}
```

1. State the group size with `@compute (local_size = [x, y, z])`. The dispatch counts groups, not elements, so guard the tail (`i < count.n`).
2. Set `access` on every storage binding. The render graph derives the pass's barriers from it, and `access = read` makes a value uniform for the checks.
3. Parse the module with `EntryKind::eCompute`; the stage kind is not in the file.
4. Build the effect, compile it and dispatch it: [compiler page, compute recipe](compiler.md#compile-and-dispatch-a-compute-shader).

A workgroup reduction with `workgroup` memory and barriers, from [`IrSpirvGateTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/IrSpirvGateTest.cpp#L372-L391) at `8b499b96d`:

```c
@input (mode = bind, id = "data", class = storage, access = read_write) block data { f32[] values; };
workgroup scratch: f32[64];
@compute (local_size = [64, 1, 1])
fn main() {
	let lid = local_invocation_index;
	scratch[lid] = data.values[global_invocation_id.x];
	barrier();
	for (let stride = 32u; stride > 0u; stride = stride / 2u) {
		if (lid < stride) { scratch[lid] += scratch[lid + stride]; }
		barrier();
	}
	if (lid == 0u) { data.values[workgroup_id.x] = scratch[0]; }
}
```

**Pitfalls**: every `barrier()` must be reached by the whole workgroup. Moving the second `barrier()` into the `if (lid < stride)` block is `divergent-control` (`ASL0045`), and so is a `return` or `break` under a condition on `local_invocation_id` before a barrier. A condition on `workgroup_id`, a push constant or an `access = read` buffer is uniform and allowed. A count read from a writable buffer is not: declare it `access = read`, or put it into a push constant ([#498](https://github.com/Heliogrim/Heliogrim-Engine/issues/498)). `sample` in a compute shader reads mip level 0, because there are no derivatives; use `sample_lod` to choose the level.

### Index a descriptor array with `nonuniform`

Pick one of four textures per pixel. The shader, from [`FunctionTierTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/FunctionTierTest.cpp#L39-L49) at `8b499b96d` (the test runs it once with `texture2d[4]` and once with `texture2d[]`):

```c
@input (mode = bind, id = "gpu-test.textures", class = texture) texture2d[4] textures;
@input (mode = bind, id = "gpu-test.sampler", class = sampler) sampler smp;
@output (mode = forward, id = "color") f32vec4 color;

fn main() {
	let x = u32(frag_coord.x);
	let y = u32(frag_coord.y);
	let k = (x ^ y) & 3u;
	color = sample_lod(textures[nonuniform(k)], smp, f32vec2(0.5, 0.5), 0.0);
}
```

1. Declare the array on the binding: `texture2d[4]`, `sampler[4]`, `image2d<rgba8>[4]` (images in compute only).
2. Write `nonuniform(...)` directly inside the index brackets, around the whole index. `let k = nonuniform(i);` is `ASL0079`.
3. Use the element in the call itself. `let t = textures[k];` is `ASL0081`.
4. Bind exactly as many views as the array has elements, 4 for `T[]`: `commands.bindMaterialImages(id, views)` ([`RenderCommandBuffer.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Render.Command/RenderCommandBuffer.hpp#L254)). Fewer or more throws when the draw or dispatch is recorded. One sampler bound to a sampler array goes into every element.

With the bindless table there is no array to bind. From [`BindlessSetTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics.Gpu.Test/Test/BindlessSetTest.cpp#L51-L61) at `8b499b96d`:

```c
@input (mode = bind, id = "bindless.texture2d", class = texture) texture2d[] textures;
@input (mode = bind, id = "bindless.sampler", class = sampler) sampler[] samplers;
@input (mode = bind, id = "block", class = push) block slots { u32[5] values; };
@output (mode = forward, id = "color") f32vec4 color;

fn main() {
	let k = (u32(frag_coord.x) ^ u32(frag_coord.y)) & 3u;
	color = sample_lod(textures[nonuniform(slots.values[k])], samplers[slots.values[4u]], f32vec2(0.5, 0.5), 0.0);
}
```

`device.bindless().add(cls, view)` returns the slot number to send ([`BindlessSet.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Graphics/Bindless/BindlessSet.hpp)).

**Pitfalls**: a pipeline that uses the bindless table may push at most 64 bytes. A graph pass with a bindless id must declare a read of an image resource set, otherwise the graph reports `RG0026` `bindless-without-set`. A graph image (`bindImage`) is one view, so an array with more than one element cannot be bound from graph resources; `bindMaterialImages` takes sampled textures only. A storage image array with more than one element therefore compiles, but no pass can bind it yet ([#496](https://github.com/Heliogrim/Heliogrim-Engine/issues/496) is the language side of it).

### Add a shader variant toggle

Declare the toggle and its values in the module, put the variant code under `@when`, and fix the value from the profile. From [`StageComposerIrTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/StageComposerIrTest.cpp#L255-L267) at `8b499b96d`, the ASL as text, then the C++ that picks the value:

```c
toggle Quality : { Low, High } = Low;
@output (mode = forward, id = "color") f32 color;
@when (Quality == High) fn Pick() -> f32 { return 1.0; }
@when (Quality == Low) fn Pick() -> f32 { return 0.5; }
fn main() { color = Pick(); }
```

```cpp
auto high = EffectProfile {};
high._toggles.emplace_back("Quality", "High");

const auto lowVariant = resolveStageIr(toggledStage, EffectProfile {}, spec, StageFlagBits::eFragment, cache);
const auto highVariant = resolveStageIr(toggledStage, high, spec, StageFlagBits::eFragment, cache);
```

Each value is its own cached variant (`lowVariant` and `highVariant` are different objects; asking again for `High` returns the same one). **Pitfalls**: toggle names and values are case-sensitive; a profile that sets `quality` to `high` is an error, not a new variant (`unknown-toggle`). Every function that live code calls needs exactly one body per combination: a missing one is `no body for 'Pick()' at Quality=...`, two active ones are `overlapping bodies`. Only the profile feeds toggle values today; pass and material values are not wired ([compiler limits](compiler.md#limits)).

### Give each invocation a window of a buffer

A region borrow instead of index arithmetic. From [`IrSpirvGateTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Compile.Test/IrSpirvGateTest.cpp#L393-L413) at `8b499b96d`:

```c
@input (mode = bind, id = "result", class = storage, access = read_write) block result { f32[] data; };
workgroup tile: f32[324];
@compute (local_size = [16, 16, 1])
fn main() {
	let x = local_invocation_id.x;
	let row = local_invocation_id.y;
	let base = (workgroup_id.x * 16u + row) * 16u;
	tile[local_invocation_index] = 1.0;
	barrier();
	let src = &tile[row * 18u .. row * 18u + 18u];
	let acc = src[x] + src[x + 1u] + src[x + 2u];
	let dst = &mut result.data[base .. base + 16u];
	dst[x] = acc;
}
```

**Pitfall**: the root of a region must be a storage buffer member or a `workgroup` array; a local array is `region-not-rooted` (`ASL0047`). Two live `&mut` regions of one root must be provably disjoint, so close the first one's block before taking an overlapping one (see [region borrows](#compute-workgroup-memory-and-region-borrows)).

## Reference

### Keywords

`fn`, `struct`, `block`, `toggle`, `when`, `return`, `if`, `else`, `let`, `implicit`, `mut`, `const`, `for`, `while`, `break`, `continue`, `discard`, `nonuniform` (the 18 entries of the lexer table, [`Lexer.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Lexer.cpp#L24-L36)). `workgroup`, `true`, `false`, `bitcast` and `len` are recognised by the parser, not the lexer; `bitcast` may not be declared as a name. There is no `switch`, `do`, `loop`, `enum` or generic syntax.

### Declarations and annotations

| Annotation | Goes on | Keys |
|---|---|---|
| `@input`, `@output` | a module-scope variable or `block` | `mode` (`forward`, `bind`), `id`, `class` (`uniform`, `storage`, `texture`, `sampler`, `push`, `image`), `access` (`read`, `write`, `read_write`), `packing` (`std140`, `std430`), `patch` |
| `@spec` | a module `const` | `id` |
| `@when (cond)` | a declaration, a `{ }` group of declarations, or a statement | toggle condition with `==`, `&&`, `||`, `!`, `any(...)`, `all(...)`, `none(...)` |
| `@redefine (allow = true)` | a function | lets a later module replace the body |
| `@compute`, `@geometry`, `@tess_ctrl`, `@tess_eval`, `@fragment` | `fn main` | see [stage attributes](#stage-attributes) |

The key spellings are checked in [`Parser.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Parser.cpp#L704-L765); an unknown key is `unknown-annotation` (`ASL0012`).

### Builtin functions

From the builtin table, [`Builtin.ccm`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang/Ir/Builtin.ccm#L117-L207) at `8b499b96d`. `genF` is `f32` or `f32vec2` to `f32vec4` (all arguments of one call alike), `genI` the same for `s32`, `genU` for `u32`; `&` marks a `&mut` argument.

| Group | Functions | Stages and notes |
|---|---|---|
| Sampling | `sample(tex, smp, coord)`, `sample_lod(tex, smp, coord, f32)`, `texture_size(tex, smp, s32)` | `sample` needs uniform control (warning otherwise) |
| Sparse | `sample_sparse(tex, smp, coord, &f32vec4) -> s32`, `sample_sparse_clamp(tex, smp, coord, f32, &f32vec4) -> s32`, `sparse_resident(s32) -> bool` | need the sparse device features; `sample_sparse*` need uniform control |
| Common | `abs`, `sign`, `floor`, `ceil`, `fract`, `mod`, `min`, `max`, `clamp`, `mix`, `step`, `smoothstep` | `abs`, `min`, `max`, `clamp` also for `genI`; `min`, `max`, `clamp` for `genU` |
| Exponential | `sqrt`, `inversesqrt`, `pow`, `exp`, `log` | float only |
| Trigonometry | `sin`, `cos`, `tan`, `asin`, `acos`, `atan` (one or two arguments) | float only |
| Geometry | `length`, `distance`, `dot`, `cross` (`f32vec3` only), `normalize`, `reflect` | float only |
| Large world (since `094d2f3bc`) | `cameraRelative(cell, offset, camCell, camOffset, cellSize) -> f32vec3` with `s32vec3`, `f32vec3`, `s32vec3`, `f32vec3`, `f32` | all stages; no device feature, no uniform-control rule |
| Matrix | `transpose`, `inverse` | square `f32` matrices |
| Derivatives | `dFdx`, `dFdy`, `fwidth` | fragment only; uniform control (warning otherwise) |
| Synchronisation | `barrier`, `memory_barrier_shared` | compute and tessellation control; error under divergent control |
| Geometry stage | `emit_vertex`, `end_primitive` | geometry only |
| Images | `image_load(img, icoord)`, `image_store(&img, icoord, value)`, `image_size(img)` | storage images, compute modules only; `image_store` needs `access = write` or `read_write` |
| Atomics | `atomic_add`, `atomic_min`, `atomic_max`, `atomic_and`, `atomic_or`, `atomic_xor`, `atomic_exchange` (`&u32`/`&s32`, value), `atomic_comp_swap` (`&u32`/`&s32`, compare, value) | the place must be a storage buffer or `workgroup` variable, not a local or a parameter |
| Language | `bitcast<T>(x)`, `len(region)` | `bitcast` between numeric types of equal size |

`cameraRelative` returns the position relative to the camera, `f32vec3(cell - camCell) * cellSize + (offset - camOffset)`, in the unit of the offsets. The cells are subtracted as integers first, so precision does not drop far from the origin. `cellSize` must be a power of two; the compiler does not check this. Four arguments or other types are an error. The result is uniform if all arguments are. How to use it with the instance table: [GPU scene tables](../gpu-scene-tables/index.md#use-camerarelative-in-a-shader).

### Diagnostic codes of the errors above

| Message | Code and key |
|---|---|
| `unknown function 'F'` | `ASL0031` `unknown-function` |
| `no body for 'F()' at A=x` | `ASL0021` `missing-variant-body` |
| `overlapping bodies for 'F' at ...` | `ASL0022` `overlapping-variant-bodies` |
| `'&mut' argument ... overlaps ...` | `ASL0041` `borrow-conflict` |
| `cannot take '&mut' into a 'const' alias`, `cannot assign through immutable reference 'x'` | `ASL0038` `not-assignable` |
| `loop condition is always true` | `ASL0044` `constant-loop-condition` |
| `'barrier' needs every invocation ...`, `'sample' picks its detail level ...` | `ASL0045` `divergent-control` (error for barriers, warning for derivatives) |
| `... must be rooted in a buffer or workgroup array` | `ASL0047` `region-not-rooted` |
| `... shadows the root of live region '...'` | `ASL0048` `region-root-shadowed` |

#### ASL0077 to ASL0081: descriptor arrays and opaque values

Added with [#522](https://github.com/Heliogrim/Heliogrim-Engine/pull/522). `ASL0080` is a warning, the others are errors. `ASL0077` and `ASL0080` are checked only when the module has no other type error, so fixing one error can bring them up.

| Code and key | Wrong | What it means | Fix |
|---|---|---|---|
| `ASL0077` `missing-nonuniform` | `textures[u32(material)]`, `material` a stage input | the index can differ between invocations; the label names the value that differs | copy the note: `textures[nonuniform(u32(material))]`. If the value really is the same everywhere, make that visible instead: push constant, uniform buffer or `access = read` |
| `ASL0078` `invalid-descriptor-array` | `@input (mode = forward, ...) texture2d[4] t;`, an array in a `block`, a `workgroup`, a local, a parameter, `texture2d[2][2]` | descriptor arrays exist only as a bound resource with one dimension | declare it `mode = bind` with its own `class`, outside any block; make two dimensions one and compute the index |
| `ASL0079` `misplaced-nonuniform` | `let x = nonuniform(i);`, `buf.data[nonuniform(i)]`, `v[nonuniform(i)]`, `nonuniform(nonuniform(i))` | the mark is valid only as the whole index of a descriptor array | remove it from plain data (buffers and arrays need no mark); move it into the brackets of the descriptor array |
| `ASL0080` `needless-nonuniform` | `textures[nonuniform(p.k)]`, `p` a push constant | the index is uniform, so the mark is useless and can cost speed | remove `nonuniform` |
| `ASL0081` `opaque-value-escape` | `let t = tex;`, `g(tex)`, `return textures[0u];`, `let t = &tex;` | a texture, sampler or image was treated as a value | keep the index in a local instead of the texture, and write `textures[k]` in the `sample` or `image_*` call |

Related, with older codes: `&textures` or `&textures[0 .. 4]` is `not-borrowable`, `textures[1.0]` is `type-mismatch`, `len(textures)` is `no-matching-overload`. The cases are tests in [`IrTypecheckTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrTypecheckTest.cpp#L628-L687).

The full list with one rendered example each is the golden table in [`IrDiagnosticGoldenTest.cpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrDiagnosticGoldenTest.cpp); the code table is described on the [diagnostics page](../diagnostics/index.md#the-asl-code-table).

## Errors you will meet

Diagnostics carry the file, line and column of the offending token. Parsing continues after an error, so one run reports all of them.

| Message (shortened) | Cause |
|---------------------|-------|
| `unknown function 'F'` | a call to a function no included module declares |
| `no body for 'F()' at A=x` | a called function has no body for that toggle combination |
| `overlapping bodies for 'F' at ...` | two `@when` bodies are active at once |
| `cannot assign through immutable reference 'x'` | write through a `&T` parameter or alias |
| `cannot take '&mut' into a 'const' alias` | `const l = &mut x;` |
| `'&mut' argument 'a' overlaps argument 'a' of call to 'F'` | two arguments of one call share a root |
| `'&mut' argument '...' overlaps live borrow '...' of call to 'F'` | passing a region that may overlap a live borrow |
| `cannot index type '...'` | indexing a block instead of its array member (`buf[i]` instead of `buf.data[i]`) |
| `loop condition is always true` | `while (true)` / `for (;;)` |
| `'barrier' needs every invocation of a group together but runs under a condition that can differ between invocations` | barrier inside a lane-dependent branch; a label points at the condition |
| `'sample' picks its detail level automatically under a condition that can differ between invocations` | warning: derivative or implicit-LOD sample in a lane-dependent branch or loop; the note says to use `sample_lod` |
| `... must be rooted in a buffer or workgroup array` | region over a local array |
| `index into 'textures' can differ between invocations but is not marked 'nonuniform'` | a per-pixel or per-invocation index into a descriptor array; [the fix](#asl0077-to-asl0081-descriptor-arrays-and-opaque-values) |
| `a texture, sampler or image can only be used directly` | a texture stored in a local or passed to your own function |
| `storage images require a compute module` | `class = image` in a graphics stage (`stage-unavailable`) |
| `... shadows the root of live region '...'` | a local, or a parameter of a region-taking function, named like the root of a live region (reported by region lowering) |

## Debugging

- **Read the whole report.** A diagnostic names the file (the module or the include it came from), line and column, and often a second place as a label (`this condition can differ between invocations`, `overlaps the '&mut' argument`). The log shows it without the source line; a test that renders with a `SourceLookup` shows the caret ([diagnostics](../diagnostics/index.md#text-rendering)).
- **See the SPIR-V of a module.** The test helper `spirvOf` in [`IrSpirvText.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/8b499b96d6371a6e79a3ddb4b3a64bb49f6bde60/src/Engine.Accel.Lang.Test/IrSpirvText.hpp#L23-L41) lowers references, lays out, emits at the Dev tier (names, `OpLine`, validation) and disassembles with SPIRV-Tools. Parse a module in a `Lang.Test`, call it, and print `text`. The [IR page](ir.md#debugging) has the steps.
- **A warning appears once and then never again.** Module warnings are logged when a variant is built; a cache hit does not log them again.
- **The shader compiles in a test but not in the game.** Includes resolve through the reader the pass was given (`ShaderReader` for render graph passes, `read_shader_file` for the editor's default effects), both rooted at `shader/` below the asset path. A missing include is `unknown-include` (`ASL0008`). The render graph's `makeStageEffect` returns an empty effect on a parse error without logging it ([compiler page](compiler.md#recipes)).
