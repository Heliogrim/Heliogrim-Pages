# Materials

**Status**: <span class="hg-status design">experimental</span> (assets and compile path, merged 2026-12-27; nothing draws with them yet)
**Verified against**: engine commit [`ad9cc5081`](https://github.com/Heliogrim/Heliogrim-Engine/tree/ad9cc5081d3c2863d9bbad6bd165947ddceade6a) (`master`), 2026-12-27, checked by reading the code; nothing was built or run for this page.
**Modules**: `Engine.Assets.Type` ([`Material/`](https://github.com/Heliogrim/Heliogrim-Engine/tree/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Assets.Type/Material)), `Engine.Graphics.Material` ([`ParameterLayout`](https://github.com/Heliogrim/Heliogrim-Engine/blob/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Graphics.Material/ParameterLayout.hpp), [`Diagnostic/Codes`](https://github.com/Heliogrim/Heliogrim-Engine/blob/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Graphics.Material/Diagnostic/Codes.hpp)), `Engine.Graphics.Loader` ([`Material/PrototypeFunctions`](https://github.com/Heliogrim/Heliogrim-Engine/blob/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Graphics.Loader/Material/PrototypeFunctions.cpp)), `Engine.Accel.Effect` ([`MaterialFunctionSet`](https://github.com/Heliogrim/Heliogrim-Engine/blob/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Accel.Effect/MaterialFunctionSet.hpp))
**Related**: [material system v2 design](../../topics/materials-post/material-v2-design.md), [work packages](../../topics/materials-post/work.md), [compiler integration](../accel/compiler.md#material-functions-w169)

## Overview

A material **prototype** holds shader code by name, a list of inputs and named sets of static values. A material **instance** names a prototype and overrides some inputs. From a prototype and a static set the engine builds one finished ASL function, `surface` or `coverage`, which the compiler merges into a stage.

No production code calls this shader path yet. Drawing with it comes with [W16.2](../../topics/materials-post/work.md).

```hg-diagram
flowchart LR
    PA["GraphicsMaterialPrototype<br/>module, inputs, static sets"] --> F["functionsOf"]
    ASL["prototype ASL module"] --> F
    F --> SET["MaterialFunctionSet<br/>surface or coverage"]
    SET --> REQ["EffectCompileRequest /<br/>PassPipelineDesc"]
    REQ --> SC["StageComposer"]
```

## What is stored

| Asset | Fields |
|---|---|
| `GraphicsMaterialPrototype` | `module` (name of the ASL module), `inputs` (label, type, kind, `overridable`, fallback), `staticSets` (name and values by label) |
| `GraphicsMaterial` (the instance) | `prototype` and `parent` GUIDs, `staticSet` (a name), `overrides` (values by label) |

- A label is the persistent id of an input, so a rename needs a migration.
- Input types: bool, float, vec2 to vec4, uint, and 2D, 2D array, cube and 3D textures. A texture value is the GUID of its asset; an invalid GUID means none.
- Kinds: `eStatic` (compiled into the shader) and `eInstance` (read from the parameter block).
- A missing required key in an input, a static set or a value, or an unknown type, kind or value tag, fails the load. An extra key does not: the asset loads, `unknown-field` is reported, it is marked as holding unknown data, and `checkStoreAllowed` refuses to save it, so the unknown part is never lost by saving.
- Parent chains are stored but not flattened or checked for cycles yet (W16.7). Override labels and types are not checked against the prototype yet (W16.2).

## Building the functions

`functionsOf(prototype, staticSet, function, includes)` in `Engine.Graphics.Loader` returns a `MaterialFunctionSet` or diagnostics:

1. Lays out the inputs and picks the static set. An empty set name means every static input uses its fallback; an unknown name is an error.
2. Parses the prototype's module. `#include <material/inputs.asl>` is generated here: an accessor `input_<label>()` per instance input, a constant `input_<label>` per static number and a toggle named like the label (`Off`, `On`) per static bool.
3. Checks the module: no bindings, no `main`, no toggles of its own, no `@spec` constants, and exactly one `fn surface(p: SurfaceInput) -> Surface`.
4. Fixes the toggles. For `coverage`, `sliceResult` cuts `surface` down to `opacity` and renames it. Only that function is cut; its helpers stay whole. `coverage` may not read `normal` or `tangent`.
5. Renames helper functions to `material_<name>` and makes no body redefinable, so the result replaces a stage's default.

The result is identified by the **content hash** of the finished module. Static sets that give different code give different shaders; instances of the same set share one; two prototypes with equal code share too.

## Parameter block

`layoutOf(inputs)` gives one offset per instance input. The block starts with a 16 byte summary record, then the instance inputs in declaration order, 4 bytes per component with no further alignment; the size is rounded up to 16. A texture takes 4 bytes (its `TextureRef`). Static inputs take no space. The shader reads words through `materialWord(index)`, which the stage template supplies. Nothing writes this block yet.

## Error codes

Declared in [`Diagnostic/Codes.hpp`](https://github.com/Heliogrim/Heliogrim-Engine/blob/ad9cc5081d3c2863d9bbad6bd165947ddceade6a/src/Engine.Graphics.Material/Diagnostic/Codes.hpp).

| Code | Meaning |
|---|---|
| `MAT0001` to `MAT0003` | overridable static input; static texture; instance bool |
| `MAT0004` to `MAT0006` | duplicate label; label not an identifier; fallback does not fit the type |
| `MAT0007` | the static set name does not pick exactly one set |
| `MAT0008` to `MAT0011` | static set value: unknown label; names an instance input; wrong type; used twice |
| `MAT0012` | module not found |
| `MAT0013` to `MAT0015` | binding, own toggle or `main` in a material module |
| `MAT0016`, `MAT0017` | `surface` missing or wrong; reserved function name |
| `MAT0018` | `coverage` reads `normal` or `tangent` |
| `MAT0019`, `MAT0020` | function without a body; `@spec` constant |

Parse, merge and slice errors keep their `ASL` codes, with a note that names the prototype.

## Limits

- **Nothing in production uses the shader path.** No pass sets a material, and the shared module `material/surface.asl` of the [design](../../topics/materials-post/material-v2-design.md#41-what-a-prototype-compiles-to) and the stage templates are not in `assets/shader`; tests supply their own. Drawing comes with W16.2.
- **The editor cannot create material files**, so loading a material from a package (`AssetInit.cpp`) is untested.
- **Compatibility is strict.** Damaged entries and unknown types, kinds or value tags make a load fail, so a material from a newer engine may not open in an older one. If the newer engine only added keys, the material opens but cannot be saved.
- `@spec` constants are refused in material modules.
- `deform` is not built (W16.8).
- No test covers the forwarding of the material in `EffectCompiler` or its reset in `PassContext`.
- Open issues: [#613](https://github.com/Heliogrim/Heliogrim-Engine/issues/613) (the slice drops a call to a function that only discards), [#614](https://github.com/Heliogrim/Heliogrim-Engine/issues/614) (keys present but never filled are not reported on load), [#615](https://github.com/Heliogrim/Heliogrim-Engine/issues/615) (`PipelineCache.DestroyWaitsForInflight` is flaky), [#616](https://github.com/Heliogrim/Heliogrim-Engine/issues/616) (struct constructor arguments are not type checked).

## Changing it

Tests: `src/Engine.Graphics.Test/ParameterLayout.cpp` and `PrototypeFunctions.cpp`, `StageComposerIrTest.cpp` and `PipelineCacheTest.cpp` in `Engine.Accel.Compile.Test`, and the material structure tests in `FullStructuredTest.cpp`. `MaterialInputType`, `MaterialInputKind` and the value tags are stored numbers: never reorder or reuse them.
