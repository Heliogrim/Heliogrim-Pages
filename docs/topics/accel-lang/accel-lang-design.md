# Accel Lang (Design)

**Status**: design record, written 2026-11-13, section 7 (SPIR-V backend, [W11.2](work.md)) added 2026-11-16 (work chunk [W11.0](work.md), issues [#82](https://github.com/Heliogrim/Heliogrim-Engine/issues/82), [#148](https://github.com/Heliogrim/Heliogrim-Engine/issues/148)). It moves the two engine-side specs onto the site: the Accel IR design (2026-10-28, milestones 1 and 2) and the region-borrow design (2026-11-07, PR [#156](https://github.com/Heliogrim/Heliogrim-Engine/pull/156)). Both milestones are on `master`. How the code works today is on the system pages [ASL Language](../../systems/accel/asl.md) and [Accel IR and Passes](../../systems/accel/ir.md); this page holds the intent, the rules and who decided them.

Markers: **Decided** = owner decision (spec review answers or the work page Decisions table). **Builder's call** = left to the implementer and taken as built; the owner may revisit it.

## 1. Intent

Before the IR, adding one shader meant stating the same thing five times: the shader text, hand-written IR annotations (`DepthPrePass.cpp`), the composed material, the render-graph subpass and the provisioning of resources. Resource identity, types and bindings lived in the author's head, and a mismatch showed up as a runtime crash (about 20 crashes after one forgotten annotation). The IR in `Engine.Accel.Lang` carries all of it, so each layer declares only what it knows, and a mismatch fails in a test without a GPU.

**Anti-goals**: a fast path that parses, assembles text or rebuilds IR at runtime; binding numbers or locations written by hand; any GPU in the contract tests.

## 2. Layers and rules

| Rule | Marker |
|---|---|
| **Shader/IR** is a shared resource holding code and interface (needs and provides, with types). **Material** is an instance with concrete bindings, constants and context. **Render-graph stage** names the outputs it requires and supplies context; each pass resolves only what it needs (a depth pass keeps morphing and drops lighting). | Decided |
| **Binding identity** is a string id (`"camera"`, `"material.albedo"`). Set, binding and location numbers are assigned after merge by the layout pass, never authored. Same id with different types fails the merge, naming both modules; within a stage, equal ids collapse into one binding. | Decided |
| **Forward declarations** state a needed signature; at merge every declaration needs exactly one body. `@redefine (allow = true)` lets a later module replace that one function; the last body wins. | Decided |
| **Toggles** are declared by the module offering them with a closed value set; `@when` applies to a block or one declaration. Exhaustiveness is checked and the error names the missing combination. The pass or profile value wins over a material; a conflicting material value is a diagnostic. | Decided |
| **Resolve order**: fix toggles, resolve toggled constructs, slice by required outputs, compute the interface, assign layout, check contracts. Required outputs come from `EffectSpecification::targetSymbols()`. | Decided |
| **Layout** trades unused slots against extra layouts and sets with a weighting function (configurable weights), deterministic for equal input. Set and binding numbers may differ from the old hand-written ones. | Decided |
| **Variant cache keys are content-based**: module, toggle values and output set. The address- and name-based `HashedState` keys must not be reused for variants (an `EffectProfile` hashes only its name). | Decided; type `VariantKey` in W13.1 |
| **Function bodies are an AST** in flat arenas, because slicing needs a call graph and def-use. | Builder's call, as built |
| **GLSL is emitted** into the existing glslang path today. W11.2 replaces it with direct SPIR-V and removes GLSL and glslang ([section 7](#7-spir-v-backend)); there is no GLSL oracle. | Decided (2026-11-14, 2026-11-16); Q11.2: Slang is neither oracle nor backend |
| **Optimisation**: no general optimiser of our own; `spirv-opt` plus the driver, and only engine-semantic passes (specialisation folding, dead-resource elimination, uniform-to-push promotion, variant dedup, the uniformity, borrow and interface checks). | Decided (Q11.3) |

## 3. IR part list

One `ir::Module` per source module, later per merged stage. It is a plain value: copyable, comparable by content, no pointers. Field-level detail is on [Accel IR and Passes](../../systems/accel/ir.md#data-model).

| Part | Holds |
|---|---|
| `name`, `entry` | Module name; `EntryKind` (vertex, tess control, tess eval, geometry, fragment, compute). The kind list stays open for mesh, task, ray tracing and a reserved work-graph value (Q12.1). |
| `attributes` | `local_size`, `early_fragment_tests`, geometry and tessellation settings. |
| `toggles` | Name, value list and default; declarations and `when` statements carry a `Condition` tree. |
| `types` | Type table: scalar, vector, matrix, array, struct, texture, sampler, image, region. |
| `bindings` | `@input`, `@output` and `workgroup` declarations, with id, class, mode, access and packing. |
| `constants` | Module-scope `const`; a spec id makes it a specialisation constant. |
| `functions` | Name, parameters (value, `&`, `&mut`, region), return type, optional body, `@redefine` flag, condition. |
| `exprs`, `stmts` | Flat arenas joined by typed 32-bit refs (`~0` = unset). Every node keeps a `SourceLoc`, which is never part of the content hash. |
| `warnings` | Non-fatal diagnostics, not hashed. |

Pass order: parse and typecheck, merge, fix and resolve toggles, slice, interface, contracts, layout, lower regions, emit GLSL. After W11.3: the last two become lower references, lower to SPIR-V form, write SPIR-V (section 7.5). Each pass takes a module by `const` reference and returns a new one or diagnostics, so each one can be tested alone.

## 4. Region borrows

**Why**: shaders need several live views into one block of memory: kernel reads at neighbouring offsets, colour blending, and the micropolygon scratchpad, where each lane splits its chunk into an index part and a vertex part and writes both through shared helpers. The old rule rejected a call whenever a `&mut` argument's root name appeared in another argument, and never checked `let` borrows against each other.

| Rule | Marker |
|---|---|
| `&mut a[lo .. hi]` and `&a[lo .. hi]` borrow a half-open range of any array (sized, trailing storage-buffer array, workgroup). A region can be indexed, sub-borrowed and measured with `len(r)`. Region parameters are spelled `&mut T[]` and `&T[]`. | Decided |
| **Disjointness by construction**: two places are disjoint when their paths split at different struct fields, different constant indices, or ranges whose shared bound is the same expression (`[0 .. n]` and `[n .. size]`). Anything unprovable overlaps and is rejected, with a message naming both places. | Decided |
| A shared bound counts only when built from names that cannot change between the two borrows: `const` locals, parameters, module and spec constants, literals, read-only builtins. `let` locals are mutable and do not count. | Decided |
| **`let` borrows** get the same check by lexical scope, with no flow analysis. A re-borrow rooted in a live alias is derived from it and is not a conflict. | Decided |
| Functions with region parameters are **specialised once per distinct root**, not per call, by an IR pass before any backend. Inside, a region is root + offset + length passed by value. | Decided |
| Read-only regions are included; a `&mut` region may be read freely; two reads never conflict. | Builder's call, as built |
| Lowering runs last, right before emission, so every earlier pass and the content hash see the borrows as written. Runtime bounds are evaluated once, at the borrow. | As built |
| **Not covered**: phase-based reuse of workgroup memory, work-graph records, runtime bounds checks, cross-lane races (the allocator and the barrier analysis own those), arithmetic proofs (`i` against `i + 1`). | Non-goals; the design keeps the first two possible |

## 5. Reserved names

A user name never collides with GLSL or a name the compiler generates; the parser rejects it at its token ([#148](https://github.com/Heliogrim/Heliogrim-Engine/issues/148), branch `fix/asl-reserved-names`). Names are not renamed on output, so a name stays the same in every backend and in diagnostics.

- Prefix `_hg_` (emitter temporaries such as `_hg_ref<k>`), on every declared name.
- GLSL 4.60 keywords and reserved words, the Vulkan GLSL type and qualifier words, `gl_*`, the vector, matrix, sampler, image and texture type spellings, and `texture` (the emitter calls it, and a variable of that name would hide it).
- Region-lowering suffixes: locals ending in `__off`, `__len`, `__end` or `__i<k>`, functions ending in `__r<k>`. Locals, parameters and functions are checked by the typechecker; module-scope constants, bindings, workgroup variables and struct names by the parser, against both the local suffixes and `__r<k>`, since they share the GLSL global scope with the generated functions.

## 6. Open

| Point | Where it goes |
|---|---|
| Borrow lowering on the GLSL path versus in a SPIR-V emitter (left open on purpose). | Settled by W11.2: borrows become root + access path references ([7.3](#73-references)) |
| GPU render of the migrated shaders never verified. | W26.2 |
| `InterfaceDesc` export for the render graph. | W11.3 |
| `HashedState` is still address- and name-based in `Engine.Accel.Storage`. | W13.1 (`VariantKey`) |
| Name collisions the reserved-name check does not catch: a user name equal to a GLSL builtin function (`max`, `textureLod`; only `texture` is reserved), a `<binding>_block` type name against a user struct, a local or parameter `f__r<k>` hiding the generated region function, the int8/16/64 and float16 extension type names. Until W11.3 lands each one surfaces as a glslang gate failure. | Settled by W11.2 ([7.5](#75-emitter)): everything is identified by result id, names are debug info only, so a collision cannot be expressed. W11.3 implements it. |

## 7. SPIR-V backend

Work chunk [W11.2](work.md), issue [#92](https://github.com/Heliogrim/Heliogrim-Engine/issues/92), written 2026-11-16 from the owner's brainstorm the same day. W11.3 implements sections 7.1 to 7.9; the later iterations are listed in 7.10. Reading material: [SPIR-V backend references](../../sources/research-spirv-backend.md). Nothing is copied from another compiler (Q11.2).

### 7.1 Intent

The owner gives three reasons (Decided):

1. **SPIR-V blocks the roadmap.** Compute, mesh and task, ray query, subgroups, descriptor indexing, the interface export for the render graph and the variant cache all need a backend that can express them.
2. **glslang goes, it does not step aside.** No new feature or fix is built on the GLSL path. W11.3 ends with glslang, `SpirvCompiler`, `GlslEmitter` and `GlslRequirements` out of the build, not with two backends side by side.
3. **One translation instead of four.** Today: ASL text, ASL IR, GLSL text, glslang AST, SPIR-V. After: ASL text, ASL IR, SPIR-V words. Shaders are compiled at runtime in shipped games (variants on demand, [W13.1](work.md)), so this latency is player-visible.

**Goals**: SPIR-V 1.6 for Vulkan 1.3 (the target glslang uses today) emitted straight from the IR for all six entry kinds the IR has (vertex, tessellation control and evaluation, geometry, fragment, compute); every compile error a `Diagnostic`; `spirv-val` on every module in tests; names and line info for RenderDoc.

**Non-goals**: new pipeline kinds (W12), new language features beyond 7.2 (W11.5), DXIL, an own general optimiser (Q11.3), a structurizer (the IR has only structured control flow).

**Anti-goals**: a GLSL-shaped middle layer under the SPIR-V path, such as string names that carry meaning, text that is emitted and parsed again, or emitter output that depends on a name not colliding.

### 7.2 Language core

GLSL used to supply these meanings; ASL now states them. Every rule holds in every backend.

| Rule | Marker |
|---|---|
| **Conversions are explicit.** No implicit conversion between any two numeric types, including widening (`u16` to `u32`, `f16` to `f32`) and signed to unsigned. A mixed operation (`f32 * s32`, `u32 + s32`) is an error whose help line names the conversion to write. Vector with scalar of the same component type stays legal. | Decided |
| **Value conversion is `T(x)`**, with `T` any scalar or vector type name (`f32(i)`, `u32vec2(uv)`); component-wise for vectors. `u32(b)` maps `bool` to 0 or 1; a number never converts to `bool` (write `x != 0u`). | Decided |
| **Rounding follows GLSL and Vulkan**: float to integer truncates toward zero; integer to float and float to narrower float round to nearest even; a float out of the integer range (or NaN) gives an undefined value. Same width signed and unsigned keep the bits; widening extends by the source's signedness. | Decided (GLSL default) |
| **Bit reinterpretation is `bitcast<T>(x)`**, equal size required. The `<T>` spelling is shared with future user generics (W11.5 B9). | Decided |
| **Literals take their type from context**: `let a : f32 = 1` is legal, `let b : u8 = 300` and `let c : s32 = 1.5` are errors. Suffixes stay for literals without context. | Decided |
| **Evaluation order** is left to right for operands and call arguments. `&&` and `\|\|` short-circuit. The ternary evaluates one side only. | Builder's call (owner may revisit) |
| **Signed integer overflow wraps** (SPIR-V does; GLSL never defined it). Integer division by zero and shifts by at least the bit width give an undefined value, as in SPIR-V. | Builder's call |
| **`discard`** ends the invocation (`OpTerminateInvocation`, the GLSL meaning). A demote statement may be added later as its own word. | Builder's call |
| **Reserved names shrink** to ASL keywords, ASL type spellings and ASL builtin names. The GLSL words, `gl_*`, `_hg_` and the region suffixes of section 5 are released when W11.3 deletes the GLSL emitter. | Builder's call; follows from 7.5 |

### 7.3 References

The owner chose real reference semantics for `&` and `&mut` (Decided, 2026-11-16). Parameters and `let` borrows behave alike.

- **A reference is a root plus an access path.** The root is a binding, a workgroup variable, a module-scope variable or a local. The path is a list of field and index steps: `&mut lights.data[i].colour` is root `lights`, path `.data [i] .colour`. Region borrows (section 4) are the same thing with a range step.
- **Global roots** (bindings, workgroup, module scope): the callee is specialised once per distinct root and constant path prefix, as region helpers are today. Dynamic indices in the path become `u32` value parameters. Every access inside rebuilds the address from the root with one `OpAccessChain`, so a write is visible at once through any other access, including the global name. No pointer crosses a call.
- **Local roots**: passed as a pointer to the whole `Function` variable plus the path's dynamic indices. If that pointer form turns out not to be legal under Vulkan's logical addressing rules (the rule was not read in W11.2; W11.3 checks it first), a local root is copied in and out instead. That is not observable: the callee cannot name the caller's local, and the borrow rules forbid a second alias.
- **No variable-pointers feature** is required by this scheme.
- **Downgrades** (allowed rewrites, each ships only after a measurement shows a gain, W11.7): an `&mut` never written becomes `&` (the Dev tier also hints "`mut` not needed"); an `&` whose root region is not written during the call may become one load into a value. The borrow check already proves that no overlapping write exists.
- **Code size** grows with distinct roots per function; W11.3 records the module sizes of the engine shaders before and after.

### 7.4 Validation tiers

Shaders compile at runtime in shipped games, so the compile path splits by cost (Decided, 2026-11-16).

| Tier | Runs | Contains |
|---|---|---|
| **Build** | every compile, including a player's machine | parse, typecheck (incl. borrow rules), merge, resolve, slice, interface, layout, reference lowering, emit; only checks needed to emit valid SPIR-V |
| **Dev** | editor, tests, Debug builds | Build plus uniformity, contract and stage-chain checks, `spirv-val` on the output, names and line info |
| **Deep** | on demand in the editor (Background task), CI | Dev plus value-range analysis (W11.6) and sweeps over all toggle combinations |

The tier is a compile option, not a build-time switch; Deep results are cached by module content hash. Today's contract and uniformity checks run inside `resolveStageIr` and typecheck; W11.3 moves them behind the Dev tier only if the Build-tier compile time shows they matter (builder measures, then decides).

### 7.5 Emitter

- **Shape**: three steps, each testable alone. (1) *Reference lowering* replaces region lowering (7.3) and leaves an IR without borrows. (2) *SPIR-V lowering* turns the tree IR into a function-scoped form: every local becomes an `OpVariable` in the `Function` storage class declared in the entry block; `if` becomes a selection with a merge block; `for` and `while` become loops with merge and continue blocks; `break`, `continue`, `return` and `discard` become branches or terminators; short-circuit and ternary with side effects become branches, otherwise `OpSelect`. (3) *Writing* assigns result ids and writes words in the module layout order the SPIR-V spec requires. Lowering and writing stay apart so the writer has no ASL knowledge.
- **Identity is by result id.** `OpName` and `OpMemberName` carry user names in the Dev tier only; no emitted name is ever looked up, so a collision cannot occur. Generated locals keep their `$` names in the Dev tier, since they help when reading disassembly (owner, 2026-11-16).
- **One module per entry point**, matching one `ir::Module` per stage. Pipelines that combine several entry points (ray tracing, work graphs) combine modules at pipeline level (W12).
- **Storage classes instead of qualifiers**: `Input`, `Output`, `Uniform` (uniform blocks), `StorageBuffer`, `UniformConstant` (textures, samplers, images), `PushConstant`, `Workgroup`, `Private`, `Function`. A later kind adds classes (task payload, ray payload, node payload) without changing this mapping.
- **Explicit layout**: block member `Offset`, `ArrayStride` and `MatrixStride` come from the layout pass (std140 for uniform blocks, std430 for storage blocks and push constants, as emitted today), together with `DescriptorSet`, `Binding`, `Location`, `Block`, `NonWritable` and `NonReadable`. glslang computed the offsets until now; the layout pass now owns them.
- **Specialisation constants**: `OpSpecConstant*` with `SpecId` from `Layout::specConstants`.
- **Builtins**: the builtin table maps each entry to a SPIR-V form (a `BuiltIn` decorated variable, a `GLSL.std.450` instruction, or a core opcode) and to the capability and extension it needs. The `glsl` name column goes away.
- **Capabilities** come from a feature walk over the IR (types used, builtins used, storage classes), not from a list the author writes. The target is a fixed profile, not the running device: Vulkan 1.3 plus the minimum-spec feature set of Q12.2 (RDNA3 and Ada class: mesh shaders, ray query, descriptor indexing, 64-bit atomics). A feature outside that profile is a diagnostic naming the construct. A device below the minimum spec is rejected once at startup, never per shader, so the device is not part of the variant key.
- **Interface numbers are per pipeline.** `InterfaceDesc` per entry point carries the string ids, types, access and stage-local facts (workgroup size, spec constant ids by name); set, binding, location and spec id numbers live in the pipeline layout record that `assignPipelineLayout` produces today, since one entry point gets different numbers in different pipelines (section 2, layout rule). W11.3 keeps both in memory on the compiled result; serialising them belongs to the cache (W13.1).
- **Statements that end a block** are one general mechanism in lowering and writing (`discard` first; the mesh and ray-tracing terminators in W11.5 reuse it).
- **IR changes needed by the emitter**: literals hold typed values (not source text); unary and binary operators are an enum (not text). Both keep `SourceLoc` and stay out of the content hash as before.
- **Enumerants** (opcodes, decorations, storage classes) come from the vendored SPIRV-Headers C++ header, not from hand-written numbers. The grammar JSON is not needed for this cut.

### 7.6 Diagnostics and debug info

- Every error is an engine `Diagnostic` (W05.2) with an ASL code and a source span. The emitter does not expect user errors: anything it rejects is a missed check earlier and is reported as an internal error naming the module and the IR node's `SourceLoc`.
- `spirv-val` messages in the Dev tier are internal errors too; they mean an emitter bug, never a user bug. Tests fail on them.
- Dev tier: `OpString` with the source module name, `OpSource`, `OpLine` per statement, `OpName` for user names. RenderDoc then shows ASL lines. `NonSemantic.Shader.DebugInfo` (local variables, scopes) is a later iteration.

### 7.7 Optimisation and SPIRV-Tools

- SPIRV-Tools (vendored, `vulkan-sdk-1.4.321.0`) is linked directly: `spvtools::SpirvTools` for validation in the Dev tier and tests, `spvtools::Optimizer` for optimisation.
- **The Build tier runs the `spirv-opt` performance recipe** (`Optimizer::RegisterPerformancePasses`, the `-O` list) on every compile (owner, 2026-11-17). The Dev tier does not optimise, so `OpLine`, `OpName` and `spirv-val` keep working on the emitted form; tests validate the optimised Build-tier output of every engine shader. If the optimiser fails, the compile keeps the unoptimised module and reports a warning, so a player's compile never fails because of it.
- **The deciding measure for any other pass list is GPU run time of the resulting shaders**, per vendor (W11.7 ISA statistics, W26.4 timing). Module size and optimiser latency are recorded but never decide; the size recipe exists for a different goal (owner, 2026-11-17). W11.3 measured: none 17151 words, performance 10786 words in 953 ms, size 10681 words in 753 ms (Debug, 21 shaders).
- **Where the recipes are**: the lists are in SPIRV-Tools `source/opt/optimizer.cpp` (`RegisterPerformancePasses`, `RegisterSizePasses`, `RegisterLegalizationPasses`); each pass is documented at its `Create*Pass()` in `include/spirv-tools/optimizer.hpp`. `spirv-opt --help` lists the flags, `--time-report` gives time per pass, `--print-all` shows the module after each pass. A custom list can be given as those flag strings (`Optimizer::RegisterPassesFromFlags`).
- Engine-semantic passes (Q11.3) and the downgrades of 7.3 come later and are gated by W11.7's numbers.
- What reaches the GPU's ISA is mostly the information the module carries, since drivers inline calls: uniformity (scalar registers, scalar loads on AMD), `NonWritable` and absent aliasing, alignment, `NonUniform`. The borrow and uniformity analyses are therefore optimisation input, not only checks.

### 7.8 What is removed

glslang (vendor, CMake and link), `SpirvCompiler` and the `Spirv*` option headers under `Engine.Accel.Compile/Module/Spirv/`, `GlslEmitter` and `GlslRequirements`, `Dialect::eVulkanGlsl460`, the GLSL text path in `VkModuleBuilder::transpile`, the GLSL-specific diagnostic codes (ASL0063 `unsupported-target`, ASL0064 `no-glsl-form`) and the GLSL-text assertions in the Lang and Compile tests (they check the SPIR-V result instead: disassembly or a reflection of the module). The `rep` symbol readers are not migrated in W11.3 (owner, 2026-11-16): bind elements in `StageIr`, vertex formats in `VkPipelineCompiler`, `SymbolId`-based resource binding in render commands and the material parameter pairing keep working through a small adapter that builds the symbol table from the interface and the pipeline layout record. The adapter exists already: the second half of `lowerToIntermediate` builds the `rep` symbols from `computeInterface` and the layout, so it stays and only loses the GLSL text. The adapter carries a `shortcut:` comment and is deleted when render graph v2 (W14.2) replaces resource binding.

`VkModuleBuilder` today maps only vertex and fragment to a target stage; all six entry kinds map after W11.3. Pipeline creation for compute stays W12.2.

### 7.9 Verification

No GLSL parity suite (owner, 2026-11-14). W11.3 is done when:

- every engine shader under `assets/shader/**` and every Lang and Compile test fixture compiles to SPIR-V and passes `spirv-val`;
- the GPU harness tests (W26.2) pass unchanged on the SPIR-V path; their expected values do not depend on the backend;
- `InterfaceDesc` is emitted per entry point;
- glslang is out of the build;
- the PR records the compile time per shader against the glslang path (measured before the removal), the `spirv-opt` results of 7.7 and the module sizes of 7.3.

### 7.10 Later iterations

| Chunk | What |
|---|---|
| W11.4 | Interface check against pass declarations with both locations; uniformity already exists (`Ir/Uniformity.cpp`). |
| W11.5 | Language extensions: `switch`, mesh, ray query, ray tracing, `nonuniform`, subgroups, workgroup reuse, buffer addresses, generics, each before its first consumer. Per-value uniformity (needed by `nonuniform` and subgroups) arrives with them. |
| W11.6 | Value-range analysis in the Deep tier: intervals per vector component through swizzles, arithmetic, loops and calls; an index proven out of range is an error, a possible one a warning that shows the chain; runtime-sized arrays need a declared bound. Also lets the borrow check prove more disjointness (the arithmetic-proofs non-goal of section 4). After it lands: measure whether range facts enable optimizations whose GPU gain pays for range contracts on interfaces; if so, decide whether the analysis ships in the Build tier. |
| W11.7 | ISA measurement loop: per-variant registers, instruction count and occupancy from an offline ISA compiler (tool and its licence to be checked against the no-licensed-software rule), plus RGP captures; gates every optimisation above. |
| W12.x | Compute, mesh and task, ray tracing pipeline kinds; work graphs stay an enum value (Q12.1). |

### 7.11 Left to the builder

Explicit-conversion fixes in the engine shaders (expected to be few: the typechecker adapts only untyped literals today); builtin memory semantics (atomics, `barrier`) and `bool` and 8-bit block members keep their present meaning; the order of the W11.3 tasks; how tests assert on SPIR-V (disassembly text, a small reflection, or both); the internal shape of the lowered form; whether the Dev-tier checks move or stay where they run now (7.4); the `spirv-opt` short list (7.7).

## Sources

- Engine checkout, untracked: `docs/superpowers/specs/2026-10-28-accel-ir-design.md`, `docs/superpowers/specs/2026-11-07-ir-region-borrows-design.md`, plans `2026-10-28-accel-ir.md`, `2026-11-07-accel-ir-coverage.md`, `2026-11-07-ir-region-borrows.md`.
- Engine source: `src/Engine.Accel.Lang/Ir/{Module,Regions,Typecheck,Parser}.*`.

## 8. W11.5 B5: `nonuniform` descriptor indices

Work chunk [W11.5](work.md) item B5, first consumer W15.1 (`BindlessSet`). Written 2026-12-03 with the owner away: every open point is an owner call in 8.10 with a default. This section adds to sections 1 to 7 and changes none of them. **Status**: accepted (owner, 2026-12-15); all eight owner calls in 8.10 are accepted as the defaults. B5 needs no decision from B6 (subgroup operations) or B8 (buffer device addresses); 8.6 and 8.10 name where they touch it.

Primary sources: SPIR-V specification (unified), sections 2.23 *Uniformity*, 3.2.19 *Decoration* (`NonUniform`), 3.3.6 (`OpTypeRuntimeArray`), 3.3.8 (`OpAccessChain`, `OpLoad`); the extension SPV_EXT_descriptor_indexing (sections *Capabilities*, *Decorations*, issues 1 and 2; taken as promoted to core in SPIR-V 1.5, so the 1.6 target of 7.1 needs no `OpExtension`; not yet traced, see 8.13); Vulkan specification, appendix *Vulkan Environment for SPIR-V*: the capability table and *Runtime SPIR-V Validation* (VUID-RuntimeSpirv-None-10148, VUID-RuntimeSpirv-subgroupSize-10149, the per-descriptor-type rules 10134 to 10140) and *Standalone SPIR-V Validation* (VUID-StandaloneSpirv-OpTypeRuntimeArray-04680, the `*ArrayDynamicIndexing` rules 10127 to 10133).

### 8.1 What the specs require

- **Dynamically uniform** means the same value in every invocation of the invocation group (one draw or one dispatch's workgroup; SPIR-V 2.23).
- An instruction that reaches memory through a descriptor assumes that descriptor is dynamically uniform. Two VUIDs say when the operand that names the resource (the pointer, the image or the sampled image) must carry `NonUniform` instead. With a subgroup size of 1, it must carry it whenever it is not dynamically uniform (Vulkan 10148). With a larger subgroup size, it must carry it when it is uniform neither in the invocation group nor in the subgroup (Vulkan 10149).
- A missing `NonUniform` is undefined behaviour that `spirv-val` cannot see. On hardware that scalarises descriptor loads it reads the wrong descriptor for some lanes.
- `NonUniform` asserts "not dynamically uniform". It applies to an object: a result id or a variable (SPV_EXT_descriptor_indexing issue 2). It needs `ShaderNonUniform`.
- Indexing a descriptor array with a value that is not a constant needs the matching `*ArrayDynamicIndexing` capability (Vulkan 10127 to 10133); a non-uniform index needs the matching `*ArrayNonUniformIndexing` capability (Vulkan 10134 to 10140). A runtime-sized array of descriptors is `OpTypeRuntimeArray` in `UniformConstant`, allowed only as the outermost dimension (Vulkan 04680), and needs `RuntimeDescriptorArray`.
- A `NonUniform` on a buffer member index is meaningless: the descriptor is the same, only the address differs. B5 marks descriptor indices only.

### 8.2 Surface syntax and grammar

Two additions. The language has no arrays of descriptors today (a `texture2d[]` binding fails `binding-class-mismatch`), so B5 adds them together with the marking.

```
binding-type  += opaque-type "[" [ array-count ] "]"     // texture*, sampler, image*<fmt>
array-count    = integer-literal | constant-name           // a module `const` without spec id
primary       += "nonuniform" "(" expression ")"
```

```
@input (mode = bind, id = "bindless.textures", class = texture) texture2d[] textures;
@input (mode = bind, id = "bindless.samplers", class = sampler) sampler[16] samplers;
@input (mode = forward, id = "material") u32 material;

fn main() {
    let albedo = sample(textures[nonuniform(material)], samplers[0u], uv);
}
```

- `T[N]` is a sized descriptor array of N descriptors in one binding; `T[]` is a runtime descriptor array whose live count the pipeline layout sets (8.7).
- `nonuniform(x)` has the type and value of `x`. It is valid only as the index operand of an index into a descriptor array, written there directly.
- Descriptor arrays exist for the classes `texture`, `sampler` and `storage image`. Arrays of uniform or storage buffer blocks are not in B5 (owner call 8.10 #4).

### 8.3 Reserved keyword and collision check

- `nonuniform` becomes an ASL keyword: a lexer token, like every keyword today (`Lexer.cpp:22`). A keyword never reaches the name check, so `let nonuniform = 1u` fails with the existing `ASL0009 unexpected-token` ("expected identifier"), as the other keywords do. `reserved-name` ASL0011 stays for identifiers that are not tokens (`Parser::declaredName` rejects only `bitcast`, `Parser.cpp:200-205`). B5 expects ASL0009 and adds no keyword check. This fits 7.2: reserved names are ASL keywords.
- Collision check, 2026-12-03: `nonuniform` occurs in none of the 34 `.asl` files under `assets/shader/**` (case-insensitive search, also no `non_uniform`), and in no Lang or Compile test fixture. No engine shader declares an array of descriptors today.

### 8.4 Type rules and errors

| Rule | Error |
|---|---|
| A descriptor array is a `bind` binding of class `texture`, `sampler` or `storage image` whose element type fits the class. Arrays of opaque types anywhere else (forward bindings, workgroup variables, block members, struct fields, locals, parameters) and arrays of arrays are rejected. In a push block an opaque member already fails in the emitter (`SpirvInterface.cpp:147`); an array of them reuses that code. | `ASL0078 invalid-descriptor-array`; push block: existing `ASL0054 invalid-push-constant-type` (as built: `ASL0078` there too) |
| The count is an integer literal or a module `const` without spec id, at least 1. A spec constant cannot size a descriptor array: the layout record needs the count before specialisation. | existing `ASL0032 invalid-array-size` |
| The index of a descriptor array is a scalar `u32` or `s32`, as for any array (7.2: no implicit conversion). | existing `ASL0033 type-mismatch` |
| An element `textures[i]` is an opaque value. It is valid only where a single binding of that type is valid today: as the resource argument of a builtin (`sample`, `sample_lod`, `texture_size`, `image_load`, `image_store`, `image_size`). It cannot be stored in a local, returned or passed to a user function. | `ASL0081 opaque-value-escape` (builder checks first whether an existing check already rejects a single opaque binding there; if so, that code is reused and ASL0081 is not added) |
| A descriptor array cannot be borrowed (`&textures`, `&textures[0 .. 4]`): it is not memory a reference can address (7.3). | existing `ASL0039 not-borrowable` |
| `image_store` takes its image as a `&` parameter (`Builtin.hpp:190`), so the call site passes a place, not `&place`: `&` is parsed only in parameter types and in `let x = &`, and master writes `image_store(img, ...)`. `image_store(images[i], c, v)` binds the element to that parameter as a reference whose root is `images` and whose path is `[i]`: 7.3 says a reference is a root plus an access path, as in `&lights.data[i]`. It is accepted there, as a single storage image binding is today; the builtin is not specialised, so the path lowers to the access chain of 8.7, and the index may be `nonuniform(i)`. A `let` borrow of an element, or an element passed to a user function, falls under the escape rule above. | escape: `ASL0081` or the reused code |
| `len(textures)` is not defined; the live count of a runtime array comes from the data W15.1 provides (8.7). | existing `ASL0035 no-matching-overload` |
| `nonuniform(x)` anywhere but directly as a descriptor array index: a buffer member index, a local array, a vector component, a plain value, nested `nonuniform(nonuniform(x))`. | `ASL0079 misplaced-nonuniform` |
| An index that can differ between invocations is not marked. | `ASL0077 missing-nonuniform` (8.6) |
| A marked index is the same in every invocation. | `ASL0080 needless-nonuniform`, warning (8.6) |
| Two modules declare the same binding id with different counts (`[8]` and `[]`). | existing `ASL0049 merge-conflict`, both modules |
| Two stages of one pipeline give a shared binding different counts. | existing `ASL0051 binding-slot-conflict`, both declarations |

Proposed codes, next free after ASL0076 (checked against `Engine.Accel.Lang/Diagnostic/Codes.hpp` on master; `diagnostic-codes.json` stops at ASL0074 and lacks ASL0075 and ASL0076, which the builder adds when registering these):

| Code | Key | Summary | Severity |
|---|---|---|---|
| ASL0077 | `missing-nonuniform` | descriptor array index can differ between invocations but is not marked `nonuniform` | error |
| ASL0078 | `invalid-descriptor-array` | array of descriptors is declared where only a single resource or plain data can go | error |
| ASL0079 | `misplaced-nonuniform` | `nonuniform` marks something other than a descriptor array index | error |
| ASL0080 | `needless-nonuniform` | `nonuniform` marks an index that is the same in every invocation | warning |
| ASL0081 | `opaque-value-escape` | texture, sampler or image value is stored, returned or passed instead of used directly | error (conditional, see above) |

### 8.5 IR representation

- **Types**: a descriptor array is the existing `TypeKind::eArray` with an opaque element (`eTexture`, `eSampler`, `eImage`); `count == 0` is the runtime array, as for buffer arrays. No new type kind.
- **Expression**: a new `ExprKind::eNonUniform`, operands `[index]`, typed as its operand, with its own `SourceLoc` (the warning of 8.6 points at it). It is part of the content hash: it changes the emitted module. No names are generated.
- **Index**: `textures[nonuniform(i)]` is the existing `eIndex` with operands `[base, eNonUniform]`.
- **Interface**: `InterfaceEntry` needs no new field. The count is already in its `type` (the array type) and its `typeName` (`describeType` spells `[N]` or `[]`, `Typecheck.cpp:1994-1995`), and both take part in `operator==` (`Interface.hpp:30-32`).
- **Layout**: `SlotAssignment` gains the count (1 for a single binding, N, or 0 for runtime), since the descriptor set layout needs it. `SlotAssignment::identity` belongs to the per-pipeline layout record, and on master it is empty for an array of opaque elements (`Layout.cpp:130` marks such an array invalid), so it is never reused. B5 makes such arrays valid with a key that includes the count, so two shaders share a slot only with equal counts.
- **Reference lowering** (7.3) passes `eNonUniform` through unchanged. Inside a specialised callee the index is a `u32` value parameter; the marking stays where the author wrote it.
- **Uniformity result**: `Uniformity` gains a per-`ExprRef` verdict (uniform or not) and, for a non-uniform value, the `SourceLoc` of its first lane-dependent source. That is the per-value uniformity that 7.10 says arrives with W11.5. It is new work in `analyzeUniformity` (`Uniformity.hpp:19`), which returns only statement and function verdicts today.

### 8.6 Uniformity: written, then checked

The marking is written by the author and checked by the uniformity analysis. The emitter decorates from the marking alone (owner call 8.10 #1).

- **Why written**: the Build tier (7.4) then emits correct SPIR-V without running the analysis. The cost is visible in the source: a non-uniform descriptor access makes some drivers loop over the distinct values in a subgroup.
- **When an index is non-uniform**: when the per-value analysis cannot prove it uniform. Sources of non-uniformity are the ones the pass knows today: forward inputs, lane-dependent builtins (`instance_index`, `frag_coord`, `local_invocation_id`, and so on), workgroup variables, reads of a buffer at a non-uniform index, results of user calls, parameters, and any value assigned under a lane-dependent condition. Literals, constants, spec constants, push constants, uniform-buffer reads at uniform indices, and builtin variables marked uniform are uniform. `view_index` is not one of them: it is lane-dependent (owner ruling 2026-12-21, 8.13), so `Builtin.hpp:82` needs the uniform mark removed.
- **Two gaps in the pass today**, each an owner call with a default:
  - A storage-buffer read at a uniform index counts as uniform whatever the access (`Uniformity.cpp:70-71`). A buffer the same dispatch writes can return different values per invocation, so an index read from it would pass unmarked, which is undefined behaviour. Default (8.10 #7): a storage-buffer read is uniform only when the binding is read-only (`Access::eRead`); a writable binding is lane-dependent. The change sits in the shared walk, so the implicit-derivative warnings of `DivergenceWarner` see it too and may fire on more branches; they stay warnings.
  - Every builtin function result is lane-dependent today (`Uniformity.cpp:81-82`: only builtin variables marked uniform count). So `textures[min(p.k, 3u)]` would be an ASL0077 error, and no needless-marking warning can follow. Default (8.10 #8): a builtin function with uniform operands is uniform. Excluded, so still lane-dependent: the implicit-derivative builtins (`sample`, `sample_sparse`, `fwidth`), the memory and image reads (`sample_lod`, `image_load`) and the atomics. The queries (`texture_size`, `image_size`) and the pure maths builtins follow their operands. Alternative: builtin calls stay among the non-uniform sources; cost: every index built with a builtin needs a marking, possibly a needless one, and the driver may loop.
- **Missing marking (ASL0077, error)**: primary span on the index, a label on the source that made it lane-dependent, a help line naming the fix. An error is new behaviour: `DivergenceWarner` only warns today (`Typecheck.cpp:2070`), so ASL0077 is a new check, not a promotion of an existing one. Owner confirmed (2026-12-21): after ruling 8.10 #7, a `barrier()` under a condition that depends on a read from a writable storage binding is an error, not a warning; the implicit-derivative warnings stay warnings. Known limit: a `read_write` binding that nothing writes also triggers it; the fix is to mark it read-only. An opt-out is deferred until a real shader needs one:
  ```
  error[ASL0077]: index of 'textures' can differ between invocations but is not marked
    --> shading.asl:12:22   textures[material]
    --> shading.asl:7:5     label: 'material' is a forward input, its value differs per invocation
    help: write 'textures[nonuniform(material)]'
  ```
- **Needless marking (ASL0080, warning)**: only when the analysis proves the index uniform. Span on the `nonuniform` token; note: "the driver may loop over values that are all equal; remove `nonuniform`". An index the analysis cannot prove either way never warns, so the warning has no false positives.
- **Scope of uniform**: B5 uses invocation-group uniformity only. That is the rule of Vulkan 10148, and it also satisfies 10149. The extra case of 10149 (with a subgroup size above 1, uniform within the subgroup is enough) needs subgroup-scope values from B6, for example the index after a subgroup broadcast. B6 may add that level; the B5 rule then reads "required unless uniform in the group or in the subgroup". B5 does not depend on it: without B6, every subgroup-uniform index is marked, which is correct and only possibly slower.
- **Tier**: the check is a uniformity check, so it sits where 7.4 puts uniformity: Dev tier on. On master the uniformity walk runs inside typecheck on every compile; if W11.3's measurement ever moves it behind the Dev tier, a shader that passed Dev still emits correctly in Build because the decoration comes from the marking. The Deep tier's toggle sweep covers variants that Dev never compiled.
- **Operand scope** (builder's call): the verdict is taken on the index operand only. Texture bindings read as lane-dependent in the pass (`Uniformity.cpp:70-71`), so the resource itself is never part of the verdict.
- **Analysis precision** (builder's call): first cut keeps parameters and user call results lane-dependent, as the pass does today. A helper that indexes a descriptor array with a parameter then needs the marking. Upgrade to "parameter uniform when every call site passes a uniform argument" only if engine shaders show markings the analysis forces needlessly.

### 8.7 Lowering to SPIR-V

**Declarations** (in `declareGlobals`):

- Sized: `OpVariable` of pointer to `OpTypeArray <image|sampler> N` in `UniformConstant`, decorated `DescriptorSet` and `Binding` from the layout record, as single opaque bindings are today.
- Runtime: the same with `OpTypeRuntimeArray <image|sampler>`.

**Access** `sample(textures[nonuniform(i)], samplers[j], uv)`:

```
%pi  = OpAccessChain %ptrUcImage %textures %i     ; NonUniform
%img = OpLoad %image %pi                          ; NonUniform
%ps  = OpAccessChain %ptrUcSampler %samplers %j
%smp = OpLoad %sampler %ps
%si  = OpSampledImage %sampledImage %img %smp     ; NonUniform
%c   = OpImageSampleImplicitLod %v4f32 %si %uv
```

**Which ids carry `NonUniform`**: every id on the path from the marked index to the operand that names the resource. That is the access chain result, the loaded image or sampler, and the `OpSampledImage` result when a marked image or sampler flows into it. For storage images the same chain ends in `OpImageRead`, `OpImageWrite` or `OpImageQuerySize`. ASL has no image atomics (8.12). The index value itself is not decorated (builder's call: harmless either way; not needed by Vulkan 10148 or 10149). Decorations go into the annotation section like the layout decorations of 7.5; no name is involved.

**Capabilities**, never written by the author. The source is the builder's choice: the existing feature walk (`Impl::features()` in `SpirvFeatures.cpp`, design 7.5), or the access and type emitters that already see the construct (`SpirvFunctions.cpp:361`, `:469`, `:559`; `SpirvTypes.cpp:92`, `:187`):

| Construct in the emitted module | Capability |
|---|---|
| any `NonUniform` decoration | `ShaderNonUniform` |
| marked index into a texture or sampler array | `SampledImageArrayNonUniformIndexing` |
| marked index into a storage image array | `StorageImageArrayNonUniformIndexing` |
| non-constant index into a texture or sampler array | `SampledImageArrayDynamicIndexing` |
| non-constant index into a storage image array | `StorageImageArrayDynamicIndexing` |
| `OpTypeRuntimeArray` of an opaque type in `UniformConstant` | `RuntimeDescriptorArray` |

The dynamic-indexing rows follow Vulkan VUID-StandaloneSpirv 10127 to 10133, the non-uniform rows 10134 to 10140, the runtime array row 04680; `NonUniform` placement follows VUID-RuntimeSpirv-None-10148 (subgroup size 1) and VUID-RuntimeSpirv-subgroupSize-10149 (larger subgroups) (8.1). All are inside the fixed profile of 7.5 (Q12.2: descriptor indexing is required), so none produces `unsupported-feature`. No `OpExtension`, on the assumption that SPIR-V 1.5 made the extension core (open check 8.13).

**`spirv-val`** (Dev tier and tests, target Vulkan 1.3): checks that each capability above is declared where the construct appears, that `NonUniform` sits on a valid object, and that a runtime array is the outermost dimension (04680). It cannot check that a non-uniform access is decorated, since that is a runtime property. So 8.6 is the only guard against the undefined behaviour of 8.1, and a `spirv-val` failure here stays an internal error (7.6), never a user error.

**`spirv-opt`**: the Build tier optimises (7.7). The tests check that `NonUniform` survives the performance recipe on the optimised output (8.9).

### 8.8 Seam to W15.1 `BindlessSet`

Named only; W15.1 designs it. What the language needs W15.1 to declare:

1. The binding ids of the bindless tables and their classes (texture, sampler, storage image), so shaders name them like any binding (section 2).
2. The upper bound of each runtime array. The layout record carries count 0; the descriptor set layout needs the bound, and W11.6 (7.10) needs a declared bound for runtime-sized arrays.
3. The binding flags of runtime arrays: partially bound, update after bind, variable descriptor count. Pipeline-layout facts, not language facts.
4. Where runtime arrays live: an `OpTypeRuntimeArray` needs no variable descriptor count, since a fixed upper bound with partially bound works. Only if W15.1 chooses a variable descriptor count does Vulkan require the array to be the highest binding of its set (valid usage of `VkDescriptorSetLayoutBindingFlagsCreateInfo`), and then the layout pass places it last (owner call 8.10 #5); W15.1 says whether it pins that set.
5. How a shader learns the live count (a push constant or a table header), since `len` is not defined (8.4).
6. Whether GPU tables reach buffers through arrays of buffer descriptors or through buffer device addresses. That choice decides between a later B5 extension (buffer arrays) and B8; B5 does not make it. *Amended 2026-12-17: decided by [geometry pool addressing 10.2](../render-graph-gpu-driven/geometry-pool-addressing-design.md) (owner, 2026-12-09): buffer device addresses; see section 12.*
7. Device features: `runtimeDescriptorArray`, `shaderSampledImageArrayNonUniformIndexing`, `shaderStorageImageArrayNonUniformIndexing`, `descriptorBindingPartiallyBound`, `descriptorBindingVariableDescriptorCount` and the update-after-bind features. `shader*ArrayDynamicIndexing` is not listed: `Device.cpp:230` already enables all Vulkan 1.0 features. For the listed ones `Device.cpp` on master (`Device.cpp:277-280` on master `18ae70934`, only `shaderInt8` and `separateDepthStencilLayouts` of the newer features) enables none. Proposal, no source yet: the minimum-spec startup check (W15.0) enables them and rejects a device without them; W15.0 or W15.1 confirms this.

### 8.9 Tests

**Lang** (`Engine.Accel.Lang.Test`):

- Parser: `nonuniform(i)` becomes `eNonUniform`; `let nonuniform = 1u` is `unexpected-token` ASL0009 (8.3); sized and runtime descriptor array bindings parse; a spec-constant count is `invalid-array-size`.
- Typecheck: each ASL0078 case (forward binding, workgroup, block member, struct field, array of arrays); each ASL0079 case (buffer member index, local array, vector, plain value, nested); ASL0081 (or the reused code) for a local, a return, a user-call argument and a `let` borrow of an element; `not-borrowable` for `&textures`; `image_store(images[nonuniform(k)], c, v)` accepted (8.4). Emit: a texture array in a push block is `invalid-push-constant-type` ASL0054 (as built: ASL0078).
- Uniformity (`IrUniformityTest`): per-expression verdicts. ASL0077 with both spans for an index from a forward input, `instance_index`, a storage read at a lane-dependent index, a value assigned under a divergent `if`, a parameter. No error for a literal, constant, spec constant, push constant or uniform-buffer value. ASL0080 for a marked push-constant index; no warning for a marked parameter. Under the defaults of 8.10 #7 and #8: ASL0077 for an index read from a writable storage buffer at a uniform index, none for a read-only one; no error for `textures[min(p.k, 3u)]`, and ASL0080 for `textures[nonuniform(min(p.k, 3u))]` (under the alternative of #8: ASL0077 and no warning).
- Merge and layout: different counts are `merge-conflict` naming both modules; `InterfaceEntry` and `SlotAssignment` carry the count; there is no last-binding constraint for a runtime array now (8.10 #5); the constraint and its test come with W15.1 choosing a variable descriptor count; slots with different counts are not shared.
- SPIR-V emit (`IrSpirvEmitTest`, disassembly or reflection per 7.11): `NonUniform` on exactly the ids of 8.7 for `sample`, `sample_lod`, `texture_size`, `image_load`, `image_store` and `image_size`; none on unmarked accesses; the capability set of the table in 8.7, and only the needed rows, asserted on the disassembly (builder's call: `spirv-val` may not check the `*Indexing` capabilities, see 8.13); `spirv-val` passes on every case.
- Golden diagnostics and `CodesTest`: the five codes, keys and wording.

**Compile** (`Engine.Accel.Compile.Test`): one bindless fragment fixture through `IrSpirvGate` in both tiers. Build tier: `NonUniform` and the capabilities survive the `spirv-opt` performance recipe, and the optimised module passes `spirv-val`. The layout record has the counts and keeps the runtime array at its declared place (8.10 #5).

**GPU** (`Engine.Graphics.Gpu.Test`, against pre-computed values):

- Test: a sized array of four 1x1 `R32G32B32A32_SFLOAT` textures with colours `c[k] = (k / 4, 1 - k / 4, 0.25, 1)`, exact in f32. The fragment function picks `k = (x ^ y) & 3` from `frag_coord`, which differs inside every quad and subgroup, and writes `sample_lod(textures[nonuniform(k)], smp, vec2(0.5), 0.0)` with nearest filtering. The expected raster is `c[(x ^ y) & 3]`, absolute epsilon 0. A second case uses a runtime array of the same four textures.
- What master can run: the function tier draws a fragment function with no descriptors bound, and `Device.cpp` enables no descriptor-indexing feature. So this test needs two prerequisites first: function-tier support for a sampler and a texture array, and the device features of 8.8 item 7 (proposed for W15.0). The sized case needs `shaderSampledImageArrayNonUniformIndexing`; the runtime case also needs `runtimeDescriptorArray`. Neither needs `descriptorBindingVariableDescriptorCount`. Until both prerequisites land, the test is written and skipped with a reason.
- What needs the owner's hardware: the positive test passes on any minimum-spec GPU. Only hardware that scalarises descriptor loads (RDNA3, Q12.2) shows a missing decoration as wrong texels. A one-off negative check (the decoration stripped by hand, the test expected to fail) is meaningful only there and runs on the owner's RDNA3 machine; it is not part of CI.

### 8.10 Owner calls

Owner, 2026-12-15: calls 1 to 8 are accepted as the defaults.

1. **The marking is written by the author and checked; the emitter decorates from the marking only.** Default: yes. Alternative: inferred silently from the analysis (no keyword), which puts the analysis on the Build-tier path and hides the cost. Note: 7.4 already puts the uniformity check in the Dev tier, so silent inference would mean changing 7.4, a settled section.
2. **Spelling and placement**: `nonuniform(expr)`, valid only directly as a descriptor array index. Default: yes. Alternative: a GLSL-like marker on any value that propagates through locals.
3. **Severity**: a missing marking is an error, a provably needless one a warning. Default: yes.
4. **Buffer descriptor arrays in B5.** B5 covers arrays of textures, samplers and storage images. Arrays of uniform or storage buffer blocks are not B8 (buffer device addresses), but W15.1 chooses between them and B8 (8.8 item 6, 8.12). Default: buffer descriptor arrays are left out of B5 until W15.1 chooses. Alternative: add them now, before a consumer asks. *Amended 2026-12-17: decided by [geometry pool addressing 10.2](../render-graph-gpu-driven/geometry-pool-addressing-design.md) (owner, 2026-12-09): buffer device addresses; see section 12.*
5. **Runtime arrays and the last binding of a set.** Section 2 says, verbatim: "Set, binding and location numbers are assigned after merge by the layout pass, never authored." and "**Layout** trades unused slots against extra layouts and sets with a weighting function (configurable weights), deterministic for equal input." An `OpTypeRuntimeArray` needs no variable descriptor count: a fixed upper bound with partially bound works, so B5 adds no constraint to the layout pass by itself. The constraint "a runtime descriptor array is the highest binding of its set, at most one per set" applies only if W15.1 chooses a variable descriptor count. Default: no constraint now; the layout pass adds it when W15.1 chooses that count; the weights stay as they are.
6. **No escape hatch** for an index the author knows is uniform but the analysis cannot prove (no `uniform(x)` assertion). Default: none; mark it `nonuniform`, which is correct and at worst slower. Revisit with B6's subgroup-uniform values.
7. **Writable storage-buffer reads are lane-dependent** (8.6). The pass today: "storage reads are uniform when their index operands are (checked by the eIndex operands)" (`Uniformity.cpp:69`). Default: a storage-buffer read is uniform only when the binding is read-only; a writable one is lane-dependent, in the shared walk. Alternative: keep the pass as is and state the gap: an index read from a buffer the same dispatch writes passes unmarked, which is undefined behaviour. Owner clarification, 2026-12-15: this covers only indices read from a writable storage-buffer binding. Read-only bindings at a uniform index stay uniform. Per-invocation scratch (locals, function memory) follows the stored value's uniformity.
8. **A builtin function with uniform operands is uniform** (8.6), except the implicit-derivative builtins, the memory and image reads, the atomics and the ray query builtins (10.11 #5). Default: yes. Alternative: builtin calls stay non-uniform sources; `textures[min(p.k, 3u)]` then needs a marking that may be needless, and ASL0080 cannot flag it.

### 8.11 Builder's calls

- `eNonUniform` as an expression node rather than a flag on `eIndex` (it needs its own location for the warning).
- The index value itself is not decorated; only the ids of 8.7.
- Name of the new `SlotAssignment` count field.
- First cut keeps parameters and user call results lane-dependent (8.6); the per-call-site upgrade waits for evidence.
- How precisely the label of ASL0077 names the source (first lane-dependent source found).
- Whether ASL0081 is needed or an existing check covers it (8.4).
- How tests assert on SPIR-V (7.11).
- The order of the plan tasks.
- Descriptor array counts: an integer literal or a plain module `const`, never a spec constant.
- `let nonuniform = ...` fails with the existing ASL0009; no keyword check is added (8.3).
- Where the capabilities are added and how the emit tests assert them (8.7, 8.9).
- The verdict is taken on the index operand only (8.6).

### 8.12 Left for later

- Subgroup-uniform indices and hand-written waterfall loops: B6.
- Arrays of buffer descriptors, or typed pointers instead: decided by the W15.1 design, then a B5 extension or B8 (owner call 8.10 #4). *Amended 2026-12-17: decided by [geometry pool addressing 10.2](../render-graph-gpu-driven/geometry-pool-addressing-design.md) (owner, 2026-12-09): buffer device addresses; see section 12.*
- Image atomics: ASL has none (atomics take only storage buffers or workgroup variables, `Typecheck.cpp:1401-1404`; `Engine.Accel.Lang` emits no `OpImageTexelPointer`). When a later feature adds them, the access chain result and the `OpImageTexelPointer` result carry `NonUniform` too.
- `len` of a runtime descriptor array, and range facts on its indices: W11.6, with the bound from 8.8 item 2.
- Input attachment and texel buffer arrays, combined image samplers: no consumer.
- Interprocedural uniformity of parameters and returns.
- `NonUniform` on non-descriptor operands (for example, a lane-dependent pointer under B8): with B8.

### 8.13 Open checks

Unverified:

- the SPIR-V specification section numbers in the primary sources list;
- whether `spirv-val` checks the `*Indexing` capabilities;
- whether the `spirv-opt` performance recipe keeps `NonUniform` (the Compile test of 8.9 checks it);
- whether SPIR-V 1.5 made SPV_EXT_descriptor_indexing core. The unified specification's appendix 4.36 *Changes from Version 1.4* should name it; one fetch on 2026-12-03 did not reach that part of the page. The "no `OpExtension`" of 8.7 rests on it; *Amended 2026-12-17: closed. Read 2026-12-17 at https://registry.khronos.org/SPIR-V/specs/unified1/SPIRV.html, appendix 4.36 "Changes Version 1.4": "Extensions Incorporated SPIR-V 1.5: SPV_KHR_8bit_storage, SPV_EXT_descriptor_indexing, ...".*;
- whether `ViewIndex` is dynamically uniform within an invocation group. *Closed 2026-12-21 by owner ruling: `view_index` is lane-dependent, since Vulkan multiview gives no dynamic-uniformity guarantee within an invocation group.*

## 9. W11.5 B2: task and mesh stages

Work chunk [W11.5](work.md) item B2, consumers W12.3 (mesh pipeline) and W18.6 (micropolygon mesh path). Written 2026-12-03 with the owner away: every open point is an owner call in 9.11 with a default. This section adds to sections 1 to 8 and changes none of them; 9.11 #1 quotes the one settled rule B2 leans on. It follows the structure of section 8.

Primary sources: SPV_EXT_mesh_shader (sections 2.2.5 *Control Flow*, 2.16.1 and 2.16.2 *Validation Rules*, 3.6 *Execution Mode*, 3.7 *Storage Class*, 3.20 *Decoration*, 3.21 *BuiltIn*, 3.31 *Capability*, 3.37.1 *Miscellaneous Instructions*); the SPIR-V specification (unified), 2.2.5 *Termination Instructions*, 2.23 *Uniformity*; Vulkan specification, appendix *Vulkan Environment for SPIR-V*: *Standalone SPIR-V Validation* (VUID-StandaloneSpirv-MeshEXT-07106 to 07111, 07330, 07331, VUID-StandaloneSpirv-None-10685) and *Runtime SPIR-V Validation* (VUID-RuntimeSpirv-TaskEXT-07117, MeshEXT-07118, MeshEXT-07115, 07116, 07332, 07333, 12333, 12380, TaskEXT-07291 to 07302, MeshEXT-07295 to 07298, maxTaskPayloadSize-08758 and the memory rules 08754 to 08760); the device limits of `VkPhysicalDeviceMeshShaderPropertiesEXT`.

### 9.1 What the specs require

- **Two execution models**, `TaskEXT` and `MeshEXT`, both need the capability `MeshShadingEXT` and `OpExtension "SPV_EXT_mesh_shader"` (not core in SPIR-V 1.6). Both are workgroup stages: they need a workgroup size (Vulkan 10685) and see the compute builtins (`local_invocation_id`, `workgroup_id`, and so on).
- **`OpEmitMeshTasksEXT`** is task-only and a block terminator: it must be the last instruction of its block (extension 2.2.5 adds it to the termination instructions). It takes three `u32` group counts and an optional payload pointer, which must be the `TaskPayloadWorkgroupEXT` variable. It acts as a workgroup barrier; only work before it has observable effects.
- **Every task invocation executes it exactly once, in dynamically uniform control flow** (Vulkan 07117). An invocation that ends without it is undefined behaviour. The counts are read from the first invocation of the workgroup and are capped by `maxMeshWorkGroupCount` and `maxMeshWorkGroupTotalCount` (07299 to 07302).
- **`OpSetMeshOutputsEXT`** is mesh-only, not a terminator. It runs at most once, in dynamically uniform control flow (07118), and before any write to an `Output` variable on every path (07106, extension 3.37.1). Its vertex and primitive counts must not exceed `OutputVertices` and `OutputPrimitivesEXT` (07332, 07333).
- **Mesh entry points declare** exactly one of `OutputPoints`, `OutputLinesEXT` or `OutputTrianglesEXT`, plus `OutputVertices` and `OutputPrimitivesEXT` (extension 2.16.2), both non-zero (07330, 07331) and at most `maxMeshOutputVertices` and `maxMeshOutputPrimitives` (07115, 07116).
- **Mesh shaders cannot read their outputs** (07107). Per-vertex and per-primitive outputs are arrays indexed by vertex or primitive; an index into a per-primitive array must be below the declared primitive count (12333).
- **`TaskPayloadWorkgroupEXT`** variables exist only in task (read-write) and mesh (read-only) entry points, have no initializer, and an entry point has at most one in its interface (extension 3.7, 2.16.2). A mesh shader that reads it needs a task stage that passes a matching payload to `OpEmitMeshTasksEXT` (12380). Its size is capped by `maxTaskPayloadSize` (08758).
- **`PerPrimitiveEXT`** decorates `Output` variables of `MeshEXT` and `Input` variables of `Fragment`; it gives one instance per primitive (extension 2.16.2, 3.20).
- **Multiview**: counts and primitive indices must not depend on `ViewIndex` (07108 to 07111).

### 9.2 Surface syntax and grammar

```
entry-annotation += "@task" "(" "local_size" "=" size3 ")"
                  | "@mesh" "(" mesh-key { "," mesh-key } ")"
mesh-key          = "local_size" "=" size3
                  | "output" "=" ( "points" | "lines" | "triangles" )
                  | "max_vertices" "=" integer-literal
                  | "max_primitives" "=" integer-literal
module-decl      += "task_payload" identifier ":" type ";"
statement        += "emit_tasks" "(" expression "," expression "," expression ")" ";"
binding-key      += "per_primitive" "=" ( "true" | "false" )
```

```
struct MeshletTask { first: u32, count: u32 }

task_payload task : MeshletTask;

@task (local_size = [32, 1, 1])
fn main() {
    if (local_invocation_id.x == 0u) {
        task.first = workgroup_id.x * 32u;
    }
    barrier();
    task.count = 32u;
    emit_tasks(1u, 1u, 1u);
}
```

```
task_payload task : MeshletTask;          // read-only here

@output (mode = forward, id = "uv") f32vec2[] uv;                               // per vertex
@output (mode = forward, id = "meshlet", per_primitive = true) u32[] meshlet;  // per primitive

@mesh (local_size = [32, 1, 1], output = triangles, max_vertices = 64, max_primitives = 124)
fn main() {
    set_mesh_outputs(vertexCount, primitiveCount);
    mesh_position[i] = clip;
    uv[i] = texcoord;
    primitive_indices[p] = u32vec3(a, b, c);
    meshlet[p] = task.first;
}
```

```
@input (mode = forward, id = "meshlet", per_primitive = true) u32 meshlet;     // fragment
```

- **`emit_tasks(x, y, z);`** is a statement, not a call: it ends its block like `discard` (7.5, "Statements that end a block are one general mechanism"). The arguments are `u32`. The module's payload, if declared, is passed implicitly; there is nothing to write for it.
- **`task_payload name : T;`** declares the one payload of a task or mesh module, like `workgroup name : T;` declares workgroup memory. It has no id: a pipeline has one payload, so the stage chain matches it by type (9.8).
- **`set_mesh_outputs(v, p)`** is a builtin call statement with two `u32` arguments.
- **Per-vertex mesh outputs** are spelled `T[] name`, the same spelling as the per-vertex inputs of geometry and tessellation; the length is `max_vertices`. **Per-primitive outputs** add `per_primitive = true` (the key mirrors `patch = true`); the length is `max_primitives`. In the fragment stage a `per_primitive = true` input is a single value.
- **Mesh builtins** (new rows of the builtin table, mesh only, writable, arrayed): `mesh_position` (`f32vec4`, per vertex), `primitive_indices` (`u32vec3`, `u32vec2` or `u32` by the `output` key, per primitive), `cull_primitive` (`bool`, per primitive). `primitive_id` and `layer` become writable per-primitive builtins in mesh. Names are a builder's call (9.12).
- `local_invocation_id`, `workgroup_id`, `num_workgroups`, `local_invocation_index`, `workgroup` variables, `barrier` and `memory_barrier_shared` extend to task and mesh.

### 9.3 Reserved keywords and collision check

- **New lexer keyword**: `emit_tasks` (it starts a statement that ends a block, so it cannot be a call). As a lexer token it never reaches the name check, so `let emit_tasks = ...` fails with the existing `ASL0009 unexpected-token`, as in 8.3 (`Lexer.cpp:22`, `Parser.cpp:200-205`).
- **Contextual, like `workgroup`** (`Parser.cpp:388` reads it as an identifier at module scope): `task_payload`. **Builtin names** (reserved by 7.2 as "ASL builtin names"): `set_mesh_outputs`, `mesh_position`, `primitive_indices`, `cull_primitive`. **Annotation words**, not reserved: `@task`, `@mesh`, `max_primitives`, `per_primitive`, `output = points | lines | triangles`.
- Collision check, 2026-12-03, all 34 `.asl` files under `assets/shader/**` and the Lang and Compile test fixtures (whole-word, case-sensitive, also `mesh`, `task`, `payload`, `primitive`): no hit for any new word. The only hit for `Mesh` is the toggle `MeshType` and a comment in `spec/defined.asl`, a different identifier. No engine shader uses a task or mesh stage today.

### 9.4 Type rules and errors

| Rule | Error |
|---|---|
| `emit_tasks` appears only in `main` of a `@task` module. In another stage: existing `ASL0046 stage-unavailable`. In a helper function: | `ASL0083 misplaced-emit-tasks` |
| Every path through task `main` ends in `emit_tasks`: falling off the end of `main` or a `return` in it is an error. The check is structural (9.6). | `ASL0082 missing-emit-tasks` |
| The arguments of `emit_tasks` and `set_mesh_outputs` are `u32` (7.2: no implicit conversion; untyped literals take `u32`). | existing `ASL0033 type-mismatch` |
| `emit_tasks` or `set_mesh_outputs` under lane-dependent control. | existing `ASL0045 divergent-control`, error (9.6) |
| `set_mesh_outputs` is a top-level statement of mesh `main`, at most once. Nested in a branch, a loop, a `when` block or a helper, or given twice (both spans): | `ASL0084 misplaced-mesh-outputs` |
| A write to a mesh output (user output or mesh builtin) comes before `set_mesh_outputs` in statement order, or the module writes outputs and never calls it. Label on the write, label on the call if present. A helper that writes outputs counts at its call site. | `ASL0085 output-before-mesh-count` |
| A mesh module reads one of its outputs (07107). This includes a store through a swizzle of two or more components (`mesh_position[i].xy = p;`): the emitter lowers it as load, shuffle, store (`SpirvFunctions.cpp:611-639`), so it reads the output. It also includes a helper that receives `&mut uv[i]` and reads through it. A one-component swizzle store (`.x = `) is a plain store and stays legal. | `ASL0087 mesh-output-read` |
| A constant count or size above its limit: a constant `set_mesh_outputs` argument above `max_vertices` or `max_primitives` (both spans: argument and annotation key); `max_vertices`, `max_primitives`, `local_size` or a constant `emit_tasks` count above the profile limit of 9.8; a payload larger than `maxTaskPayloadSize`. | `ASL0086 mesh-limit-exceeded` |
| `@mesh` without `output`, `max_vertices` or `max_primitives`; a zero value (07330, 07331). | existing `ASL0016 missing-annotation-key`, `ASL0015 invalid-annotation-value` |
| `task_payload` in a module that is not task or mesh. | existing `ASL0046 stage-unavailable` |
| A second `task_payload` in one module (both spans); a payload of an opaque type, a region, or a runtime-sized array; an initializer. | `ASL0088 invalid-task-payload` |
| A write to the payload in mesh (read-only there). | existing `ASL0038 not-assignable` |
| `per_primitive = true` on anything but a mesh forward output or a fragment forward input; a mesh output written `T[N]` instead of `T[]`; a mesh output that is not arrayed. | existing `ASL0026 misplaced-qualifier` |
| `view_index` in task or mesh (builder's call, 9.12). | existing `ASL0046 stage-unavailable` |
| Two merged modules disagree on `max_vertices`, `max_primitives` or `output`. | existing `ASL0049 merge-conflict`, both modules |
| Task payload type and mesh payload type differ; a per-primitive fragment input has no per-primitive mesh output. | existing `ASL0061 stage-interface-mismatch`, `ASL0060 unmatched-stage-input` (9.8) |

Proposed codes, after B5's ASL0077 to ASL0081 (`Codes.hpp` on master ends at ASL0076; `diagnostic-codes.json` at ASL0074, see 8.4):

| Code | Key | Summary | Severity |
|---|---|---|---|
| ASL0082 | `missing-emit-tasks` | a path through the task entry ends without `emit_tasks` | error |
| ASL0083 | `misplaced-emit-tasks` | `emit_tasks` appears outside the task entry function | error |
| ASL0084 | `misplaced-mesh-outputs` | `set_mesh_outputs` is not a single top-level statement of the mesh entry function | error |
| ASL0085 | `output-before-mesh-count` | a mesh output is written before `set_mesh_outputs` | error |
| ASL0086 | `mesh-limit-exceeded` | a mesh or task count or size is above its declared or profile limit | error |
| ASL0087 | `mesh-output-read` | a mesh shader reads one of its own outputs | error |
| ASL0088 | `invalid-task-payload` | task payload is declared twice, has a type a payload cannot have, or has an initializer | error |

### 9.5 IR representation

- **`EntryKind`** gains `eTask` and `eMesh`, appended (section 3: "The kind list stays open for mesh, task"). The builtin stage mask is a `u8` with bits up to `stageCompute = 1u << 5u` (`Builtin.hpp:26`); task and mesh take bits 6 and 7 and fill it. B4's six ray-tracing kinds will need a wider mask (builder's call when B4 lands). `checkStageChain` and `stageName` name the new kinds (today `default` prints "compute", `Contract.cpp:75-84`).
- **`EntryAttributes`** gains `meshOutput` (`Primitive`: points, lines, triangles) and `maxPrimitives`; `maxVertices` (today geometry only) is reused for mesh, and `Merge.cpp:332` already merges it by key. `localSize` is reused for task and mesh.
- **Statement**: a new `StmtKind::eEmitTasks`. `lhs` holds one `u32vec3` construct built by the parser from the three arguments (builder's call), `loc` the keyword. It is part of the content hash.
- **`set_mesh_outputs`** is an `eBuiltin` call in an `eExpr` statement: no new kind. Its table row has `needsUniformControl = true` and `errorUnderDivergence = true` (`Builtin.hpp:116`; both flags are needed, the first alone only warns), stages = mesh.
- **Payload**: a `BindingDecl` with a new `BindClass::eTaskPayload`, `input = true` in mesh and `false` in task, like `eWorkgroup` a module-scope variable, but part of the interface.
- **Per-primitive**: `BindingDecl` and `InterfaceEntry` gain `perPrimitive` (next to `patch`), part of equality and the content key. Mesh per-vertex outputs reuse `arrayed`; for outputs it now also means "one element per vertex or primitive", with `type` the element type as for inputs.
- **Reference lowering** (7.3) passes `eEmitTasks` through like `eDiscard`. The payload is a global root: a helper taking `&mut task.first` is specialised per root like any workgroup root.
- No generated names: the payload, outputs and builtins are result ids; the payload has no interface id (9.8).

### 9.6 Control flow and uniformity

`emit_tasks` ends the invocation and must run exactly once, uniformly (07117). ASL makes both rules static.

- **`when` never ends**: a `when` block (`eWhen`) never counts as ending, even if an arm ends in `emit_tasks`. An unconditional `emit_tasks` must still follow it.
- **Lowering**: `emit_tasks` goes through `Impl::terminate` (`SpirvFunctions.cpp:92`), the one place a block ends, exactly like `discard` (`:716`). Code after it in the same block is dropped by the existing `ended` flag. Inside an `if`, the branch to the merge block is then dropped too; the merge block stays reachable from the other side or is unreachable, both valid structured SPIR-V, as with `discard` and `return` today.
- **Exactly once (ASL0082, ASL0083)**: only `main` may contain it, so no call can hide it. A statement list *ends* when its last statement is `emit_tasks`, a block that ends, or an `if` with an `else` where both branches end. `main` must end; `return` in task `main` is ASL0082. An `emit_tasks` inside a loop is legal but the loop never counts as ending (its condition may be false), so `main` still needs one after it. Because an executed `emit_tasks` ends the invocation, no path can run two.
- **Uniform (ASL0045)**: the uniformity walk (`analyzeUniformity`, `Uniformity.cpp:283`) already computes `uniformStmt` per statement. A builtin whose table row has `needsUniformControl` and `errorUnderDivergence` under divergence is a fatal `divergent-control` (`errorUnderDivergence`, `Builtin.hpp:116`, `Typecheck.cpp:2114`; the `barrier` row, `Builtin.hpp:185`, is the model); with `needsUniformControl` alone it only warns. `set_mesh_outputs` gets both flags in its row. `DivergenceWarner` checks only builtin calls (`Typecheck.cpp:2149`), so `eEmitTasks`, a statement, needs its own statement check in the same walker, raising the same fatal `divergent-control`; it is its own plan task. Message and labels are the existing ones ("needs every invocation of a group together but runs under a condition that can differ between invocations", label on the condition).
- **After `emit_tasks`**: the walker treats `eEmitTasks` like `eReturn` for its sticky function taint. Since a divergent one is already an error, a legal one never taints the rest of `main`.
- **Uniform values are not required**: both instructions read their operands from the first invocation, so a lane-dependent count is legal and not diagnosed.
- **`set_mesh_outputs` once and first (ASL0084, ASL0085)**: the top-level rule (owner call 9.11 #4) makes "at most once" and "before every output write" a statement-order check in `main`, with no flow analysis. Calls count: a helper that writes a mesh output (directly or through calls) is an output write at its call site. A choice between counts is written as a value: `set_mesh_outputs(lod ? a : b, n)`.
- **Tier**: these checks sit in typecheck, where the uniformity walk runs on master (8.6). Owner call 9.11 #1 places them in the Build tier.
### 9.7 Lowering to SPIR-V

**Entry point** (`Impl::entryPoint`, `SpirvInterface.cpp:860`), two new cases:

| ASL | SPIR-V |
|---|---|
| `@task (local_size = [x, y, z])` | `OpEntryPoint TaskEXT`, `OpExecutionMode LocalSize x y z` |
| `@mesh (...)` | `OpEntryPoint MeshEXT`, `LocalSize x y z`, `OutputVertices max_vertices`, `OutputPrimitivesEXT max_primitives`, one of `OutputPoints`, `OutputLinesEXT`, `OutputTrianglesEXT` |

**Declarations** (`declareGlobals`):

- Payload: `OpVariable` of the payload type in `TaskPayloadWorkgroupEXT`, no initializer, listed in the `OpEntryPoint` interface like every global (SPIR-V 1.4 and later). No `Offset` decorations, as for `Workgroup` (open check 9.14).
- Mesh per-vertex output: `OpVariable Output` of `OpTypeArray T max_vertices`, `Location` from the layout record. Per-primitive: `OpTypeArray T max_primitives`, `Location`, `PerPrimitiveEXT`.
- Mesh builtins: `mesh_position` is an `Output` array of `max_vertices` `f32vec4` with `BuiltIn Position`; `primitive_indices` an `Output` array of `max_primitives` with `BuiltIn PrimitiveTriangleIndicesEXT` (or `Line`, `Point` by `output`); `cull_primitive`, `primitive_id`, `layer` are per-primitive arrays with their `BuiltIn` and `PerPrimitiveEXT`. Plain decorated arrays or one output block is the builder's call, whichever `spirv-val` accepts (open check 9.14).
- Fragment per-primitive input: `OpVariable Input`, `Location`, `PerPrimitiveEXT`.

**Statements**:

```
; emit_tasks(gx, gy, gz)   with a payload declared
OpEmitMeshTasksEXT %gx %gy %gz %task      ; ends the block
; set_mesh_outputs(v, p)
OpSetMeshOutputsEXT %v %p
```

The payload operand is passed whenever the task module declares one, so 12380 holds by construction. `set_mesh_outputs` is a row in the builtin lowering table (`Builtin.hpp:360` holds the `spirv_form` rows).

**Capabilities and extension**, through the feature walk (`Impl::features`, `SpirvFeatures.cpp:32`, which already keys on `mod.entry` for tessellation and geometry):

| Construct | Adds |
|---|---|
| `EntryKind::eTask` or `eMesh` | `MeshShadingEXT`, `OpExtension "SPV_EXT_mesh_shader"` (into `Impl::extensions`, written by `SpirvEmitter.cpp:71`) |
| fragment module with a `perPrimitive` input | `MeshShadingEXT`, the same extension |
| writes to `primitive_id` or `layer` in mesh | nothing more: SPV_EXT_mesh_shader 3.21 lists `MeshShadingEXT` as an enabling capability of `PrimitiveId` and `Layer` in `MeshEXT`, so no `Geometry` or `ShaderLayer` |

All of it is inside the fixed profile of 7.5 ("Vulkan 1.3 plus the minimum-spec feature set of Q12.2 (RDNA3 and Ada class: mesh shaders, ...)"), so none produces `unsupported-feature`.

**`spirv-val`** (Dev tier and tests, Vulkan 1.3 environment): checks that `OpEmitMeshTasksEXT` ends a block and sits in a `TaskEXT` entry, `OpSetMeshOutputsEXT` in `MeshEXT`, the required mesh execution modes, `PerPrimitiveEXT` only on mesh outputs and fragment inputs, at most one payload per entry point and its storage-class rules, and the workgroup size. It enforces 07330 and 07331 (`validate_mode_setting.cpp`) and 07107, reading a mesh output (`validate_memory.cpp:1534`). It does not enforce 07106 (`OpSetMeshOutputsEXT` placement); ASL0084 and ASL0085 are its only guard. It checks constant `OpSetMeshOutputsEXT` counts against the declared maxima, so a constant overshoot is also caught there. It cannot check the runtime rules: exactly once and uniform (07117, 07118), non-constant counts against the declared maxima (07332, 07333), indices below the count (12333), and device limits. 9.4 and 9.6 are the guard for those. As in 7.6, a `spirv-val` failure is an internal error.

**`spirv-opt`**: the Build-tier recipe (7.7) must keep `OpEmitMeshTasksEXT` as the terminator and the `PerPrimitiveEXT` decorations; the Compile test asserts both on the optimised output.

### 9.8 Interface and stage contracts

**`InterfaceDesc`** (`Interface.hpp:50`) for task and mesh:

- `stage` = `eTask` or `eMesh`; `workgroupSize` = `local_size` (today filled for compute only).
- The payload is one `InterfaceEntry` with `cls = eTaskPayload`, `mode = eForward`, output in task, input in mesh, `typeName` the payload type spelling, empty `id`. The layout pass gives it no slot (like `eWorkgroup`).
- Mesh outputs are entries with `arrayed = true`; per-primitive ones also `perPrimitive = true`. Fragment per-primitive inputs have `perPrimitive = true`.
- New field `meshOutput` with `primitive`, `maxVertices`, `maxPrimitives` (mesh only), and `payloadSize` in bytes (task and mesh, 0 without payload): the limits W12.3 checks against the running device.

**Stage chain** (`checkStageChain`, `Contract.cpp:74`), task to mesh to fragment:

- **Task to mesh**: the mesh payload input matches the task payload output by class, not by id, and `typeName` must be equal; else `stage-interface-mismatch` with both locations. A mesh payload with no task stage in the chain (mesh first) is `unmatched-stage-input`; this needs a check on the first stage, which the loop from index 1 does not do today. A task payload the mesh stage never reads is legal.
- **Mesh to fragment**: today an arrayed output matches only an arrayed input (`not e_.arrayed || in.arrayed`, written for tessellation control to evaluation). After a mesh stage the arrayed flag is dropped: the fragment reads one element. `perPrimitive` must be equal on both sides, as `patch` is today. A per-primitive fragment input after a vertex or geometry stage is `unmatched-stage-input`.
- **Locations**: per-vertex and per-primitive outputs share one location space and must not overlap; the layout pass assigns both from the ids as today.
- Which stage sequences form a pipeline (task optional, mesh required, no vertex stage) is the pipeline kind's rule, not the chain check's (9.9).

**Mesh output counts as limits.** The emitter writes the declared maxima as execution modes; the device limits are checked in two places:

| Limit (`VkPhysicalDeviceMeshShaderPropertiesEXT`) | Required minimum | Checked against | Where |
|---|---|---|---|
| `maxMeshOutputVertices`, `maxMeshOutputPrimitives` | 256 each | `max_vertices`, `max_primitives` | ASL0086 against the profile (9.12); W12.3 against the device |
| `maxTaskWorkGroupInvocations`, `maxMeshWorkGroupInvocations` | 128 each | `local_size` product | same |
| `maxTaskWorkGroupSize`, `maxMeshWorkGroupSize` | (128, 128, 128) each | `local_size` per axis | same |
| `maxMeshWorkGroupCount`, `maxMeshWorkGroupTotalCount` | 65535 per axis; total 2^22 | constant `emit_tasks` counts (07299 to 07302) | ASL0086 when constant; runtime otherwise |
| `maxTaskWorkGroupCount` | 65535 per axis | the task groups of the draw call, not `emit_tasks` | W12.3 only |
| `maxTaskPayloadSize` | 16384 bytes | `payloadSize` | ASL0086; W12.3 |
| `maxMeshOutputMemorySize`, `maxMeshPayloadAndOutputMemorySize`, `maxMeshSharedMemorySize`, `maxTaskSharedMemorySize`, the payload-and-shared sums | not copied | output and workgroup sizes | left for later (9.13); W12.3 checks at pipeline creation |

```hg-diagram
flowchart LR
T["task: task_payload, emit_tasks(x, y, z)"] -->|"payload, matched by type"| M["mesh: set_mesh_outputs, T[] outputs"]
M -->|"per-vertex outputs, arrayed dropped"| F["fragment"]
M -->|"per_primitive outputs"| F
M -.->|"meshOutput, payloadSize, workgroupSize"| P["W12.3 mesh pipeline: device limits"]
```

### 9.9 Seam to W12.1/W12.3 and W18.6

Named only; those chunks design it.

- **W12.1 / W12.3, the mesh pipeline kind**: reads `InterfaceDesc.stage`, `workgroupSize`, `meshOutput` and `payloadSize`; decides which stage sequences are a mesh pipeline; checks the limits of 9.8 against the running device; enables `VK_EXT_mesh_shader` with `taskShader` and `meshShader` (the minimum-spec startup check W15.0); records draws with the mesh-task draw commands, including indirect.
- **W18.6, the micropolygon mesh path**: the first engine shaders in these stages. It chooses the payload type (meshlet ids), the per-primitive data the visibility resolve needs, and `output = triangles`.

**Note (2026-12-08):** who enables `VK_EXT_mesh_shader` is refined by owner ruling 10 of the [pipeline kinds design](pipeline-kinds-design.md#11-device-features): W12.2 enables it when present, W15.0 adds only the startup rejection. The mesh pipeline itself is in [pipeline kinds 5.2](pipeline-kinds-design.md#52-mesh-task-optional).

### 9.10 Tests

**Lang** (`Engine.Accel.Lang.Test`, a new `IrMeshTest.cpp` beside `IrComputeTest.cpp` and `IrGeometryTest.cpp`; a new file needs a CMake reconfigure):

- Parser: `@task` and `@mesh` annotations with every key; missing and zero keys; `task_payload`; `emit_tasks(...)` becomes `eEmitTasks`; `let emit_tasks = 1u` is `ASL0009 unexpected-token` (9.3); `per_primitive = true` on outputs and fragment inputs; `T[]` mesh outputs.
- Typecheck: each row of 9.4 that has a code, with both spans where two places are involved; ASL0082 for a fall-off end, a `return`, an `if` without `else`, an `emit_tasks` only inside a loop; no error for `if (c) { emit_tasks(...) } else { emit_tasks(...) }`; ASL0045 for `emit_tasks` and `set_mesh_outputs` under a lane-dependent `if`; ASL0085 through a helper call; ASL0086 for each limit.
- Uniformity (`IrUniformityTest`): `eEmitTasks` under uniform control leaves the following code uniform.
- Contract (`IrContractTest`): task to mesh payload match and mismatch, mesh payload with no task stage, mesh arrayed output to fragment single input, per-primitive match and mismatch, per-primitive input after a vertex stage.
- Interface: `meshOutput`, `payloadSize`, `workgroupSize` for task and mesh; the payload entry has no slot.
- SPIR-V emit (`IrSpirvEmitTest`): execution models and modes of 9.7; `OpEmitMeshTasksEXT` as the last instruction of its block with the payload operand, also inside an `if`; `OpSetMeshOutputsEXT`; `TaskPayloadWorkgroupEXT` variable; `PerPrimitiveEXT` on mesh outputs and fragment inputs; `MeshShadingEXT` and the extension present only where 9.7 says; `spirv-val` passes on every case.
- Golden diagnostics and `CodesTest`: the seven codes, keys and wording.

**Compile** (`Engine.Accel.Compile.Test`): one task, mesh and fragment fixture through `IrSpirvGate` in both tiers. The Build-tier module after `spirv-opt` keeps the terminator and `PerPrimitiveEXT` and passes `spirv-val`; the stage chain passes; the layout record gives per-vertex and per-primitive outputs non-overlapping locations that match the fragment inputs.

**GPU** (`Engine.Graphics.Gpu.Test`, against pre-computed values):

- Test: a 32 by 32 `R32G32B32A32_SFLOAT` target. The task stage (`local_size = [1, 1, 1]`) writes `tint = [0.25, 0.75]` into its payload and runs `emit_tasks(2u, 1u, 1u)`. Mesh group `g = workgroup_id.x` calls `set_mesh_outputs(4u, 2u)` and emits the rectangle of pixels `x` in `[16g, 16g + 16)`, all `y`, as triangle 0 (top-left, top-right, bottom-right) and triangle 1 (top-left, bottom-right, bottom-left). Per-primitive outputs: `a = task.tint[g]`, `b = f32(t)` for triangle `t`. The fragment writes `(a, b, 0, 1)`. Expected texel `(x, y)`: `g = x / 16`, `lx = x - 16g`; `t = 0` when `y + 0.5 < 2 (lx + 0.5)`, else 1; value `(tint[g], t, 0, 1)`, absolute epsilon 0. The diagonal never passes through a texel centre (`y = 2 lx + 0.5` has no integer solution), so no texel depends on the fill rule.
- What master can run: nothing of it. The function tier compiles a fixed cover vertex stage plus a fragment function (`FunctionTier.cpp:76-94`) and has no mesh path. `Device.cpp` enables neither `VK_EXT_mesh_shader` (extension list `:25-33`) nor `taskShader` / `meshShader` (only the Vulkan 1.0 features at `:230` and `multiview`, `shaderInt8`, `separateDepthStencilLayouts` at `:251-256`). The test is written and skipped with that reason until W12.3 adds the mesh path and W15.0 enables the features.
- What needs the owner's hardware: the positive test passes on any minimum-spec GPU (RDNA3, Ada). Whether CI's software device runs it depends on its mesh-shader support (open check 9.14; W12.3 already plans a recorded skip there). The undefined behaviour the static checks prevent (a skipped `emit_tasks`, divergent `set_mesh_outputs`) has no reliable symptom, so no negative GPU test is planned.

### 9.11 Owner calls

1. **Tier of the B2 checks.** 7.4 says the Build tier holds "only checks needed to emit valid SPIR-V" and the Dev tier "Build plus uniformity, contract and stage-chain checks". Its last sentence: "Today's contract and uniformity checks run inside `resolveStageIr` and typecheck; W11.3 moves them behind the Dev tier only if the Build-tier compile time shows they matter (builder measures, then decides)." 7.11 leaves to the builder "whether the Dev-tier checks move or stay where they run now (7.4)". ASL0082 to ASL0088 and the divergent `emit_tasks` / `set_mesh_outputs` rule do not guard valid SPIR-V; they guard undefined behaviour on the GPU, which a player's compile should never ship. Default: run them in the Build tier (they are cheap statement walks, and today the uniformity walk runs in typecheck on every compile anyway); the stage-chain part of 9.8 stays where it runs (`checkStageChain` runs ungated in every tier, `StageIr.cpp:337`). This widens a settled rule of 7.4, and it takes away the builder's freedom of 7.4 and 7.11 to move these checks behind the Dev tier. So it needs the owner.
2. **`emit_tasks(x, y, z);` is a keyword statement**, valid only in task `main`, and every path of `main` must end in it. Default: yes. Alternative: allowed in helpers, with a call-graph check for "exactly once". Stricter than the spec, which allows `OpEmitMeshTasksEXT` anywhere it is executed exactly once and uniformly.
3. **Payload spelling `task_payload name : T;`**, contextual like `workgroup`, one per module, no id, matched by type in the stage chain. Default: yes. Alternative: a binding with an id (`@output (mode = payload, id = "...")`), which adds a name nobody needs, since a pipeline has one payload. Stricter than the spec, which leaves the task-to-mesh payload match to the runtime; the type-matched chain check is ASL's own.
4. **`set_mesh_outputs` only as a top-level statement of mesh `main`**, at most once, before any output write. Stricter than the spec, which allows it under uniform branches; it turns 07106 and 07118 into a statement-order check. Default: yes.

### 9.12 Builder's calls

- **Limit profile** (settled by 7.5 "fixed profile"): annotation values and constant counts are checked against the Vulkan required minimums of `VkPhysicalDeviceMeshShaderPropertiesEXT` (table in 9.8), not against RDNA3 or Ada values. 7.5: "The target is a fixed profile, not the running device: Vulkan 1.3 plus the minimum-spec feature set of Q12.2 (RDNA3 and Ada class: mesh shaders, ray query, descriptor indexing, 64-bit atomics)." W12.3 checks the running device. Default: required minimums. For the owner: this rejects shaders that exceed the minimums but would run on both minimum-spec vendors.
- **No `view_index` in task and mesh** in B2, which removes 07108 to 07111 (an `ASL0046` in those stages). Multiview mesh rendering waits for a consumer. Default: yes. For the owner: this defers per-view culling in multiview mesh passes. The engine enables multiview device-wide (`Device.cpp:252`), and W18.6 shadows are a possible consumer.
- **Swizzle stores to mesh outputs**: a store through a swizzle of two or more components and a read through a `&mut` to a mesh output are both ASL0087 (9.4). Default: yes, the emitter stays as it is. Alternative: lower swizzle stores per component (access chain plus store, no load) for `Output` places; see 9.13.
- **Output spelling**: per-vertex mesh outputs `T[] name` sized by `max_vertices`, per-primitive with `per_primitive = true` sized by `max_primitives`. Default: yes. Alternative: a size written by the author (`T[64]`), which can disagree with the annotation.
- How `eEmitTasks` stores its three counts (one `u32vec3` construct in `lhs`, or an operand list).
- Mesh builtin names (`mesh_position`, `primitive_indices`, `cull_primitive`) and whether they lower as plain decorated arrays or one output block.
- Width of the builtin stage mask when B4 needs more bits.
- The empty interface id of the payload versus another marker; how the layout pass skips it.
- How `payloadSize` is computed (std430 rules as an upper bound unless 9.14 finds the exact rule).
- Where the first-stage check of the chain lives (inside `checkStageChain` or beside it).
- How tests assert on SPIR-V (7.11) and the order of the plan tasks.


### 9.13 Left for later

- Multiview in mesh (07108 to 07111) and `PrimitiveShadingRateKHR`: no consumer.
- Dynamic counts against the declared maxima and per-primitive indices below the count (07332, 07333, 12333): W11.6 value ranges.
- Output and shared memory size checks (08754 to 08757, 08759, 08760): W12.3 at pipeline creation; a static estimate in ASL only if W18.6 hits them.
- `set_mesh_outputs` under uniform branches (relaxing 9.11 #4), `emit_tasks` in helpers (relaxing #2).
- Swizzle stores to mesh outputs lowered per component, which would lift that part of ASL0087 (9.12).
- Atomics on the payload, subgroup operations in task and mesh: B6.
- NV mesh shading: never (one module cannot mix NV and EXT, 07102; the profile is EXT).
- `maxMeshOutputComponents` (required minimum 128): the sum of the components of all mesh outputs is not checked statically; W12.3 checks at pipeline creation, ASL only if W18.6 hits it.

### 9.14 Open checks

Unverified: whether mesh builtins may be plain decorated arrays or must sit in an output block; whether an integer `PerPrimitiveEXT` fragment input also needs `Flat`; the exact size rule for `TaskPayloadWorkgroupEXT` against `maxTaskPayloadSize` (08758) without explicit layout; whether the CI software device exposes `VK_EXT_mesh_shader`; the section numbers of SPV_EXT_mesh_shader and the SPIR-V specification in the sources list; whether typecheck per module before merge misses mesh output writes or `emit_tasks` placement that arrive through merged helper bodies or a `@redefine` of `main`. Closed by the builder check: `spirv-val` enforces 07330, 07331 and 07107 and not 07106 (9.7), and the required minimum values are in the 9.8 table. Closed 2026-12-03: SPV_EXT_mesh_shader 3.21 lists `MeshShadingEXT` as an enabling capability of `PrimitiveId` and `Layer` in `MeshEXT` (9.7).

## 10. W11.5 B3: ray query

Work chunk [W11.5](work.md) item B3, consumers W12.3 (ray-query pipelines) and W19.4 (ray-query shadow tier). Written 2026-12-03 with the owner away: every open point is an owner call in 10.10 or a builder's call in 10.11, with a default. This section adds to sections 1 to 9. Where it leans on a settled rule, 10.11 quotes that rule (7.3, builder's call 2); the builder check found no settled ruling broken. Ray-tracing stages (B4) are out of scope. It follows the structure of sections 8 and 9.

Primary sources: SPV_KHR_ray_query (instructions `OpTypeRayQueryKHR` 4472, `OpRayQueryInitializeKHR` 4473 to `OpRayQueryProceedKHR` 4477, `OpRayQueryGetIntersectionTypeKHR` 4479, the getters 6016 to 6032; capability `RayQueryKHR`; the validation rules on storage class, `OpLoad`, `OpStore` and `OpCopyMemory`; the `RayQueryIntersection`, `RayQueryCommittedIntersectionType` and `RayQueryCandidateIntersectionType` enumerants); the SPIR-V specification (unified), 2.23 *Uniformity*, the `RayFlags` enumerant table; Vulkan specification, appendix *Vulkan Environment for SPIR-V*: the capability table (`RayQueryKHR` from `VkPhysicalDeviceRayQueryFeaturesKHR::rayQuery`; `RayTraversalPrimitiveCullingKHR` from the same feature or the ray-tracing pipeline feature), the extension table (`SPV_KHR_ray_query` from `VK_KHR_ray_query`), *Standalone SPIR-V Validation* (VUID-StandaloneSpirv-UniformConstant-04655, OpTypeImage-06924, Result-11339, OpUndef-12464) and *Runtime SPIR-V Validation* (VUID-RuntimeSpirv-OpRayQueryInitializeKHR-06348 to 06352, 06889 to 06891, OpRayQueryGenerateIntersectionKHR-06353, None-10148 and subgroupSize-10149).

### 10.1 What the specs require

- **A ray query is an opaque object** (`OpTypeRayQueryKHR`): no size, no bit pattern. A variable of that type lives only in the `Private` or `Function` storage class. No `OpLoad`, `OpStore` or `OpCopyMemory` may go through a pointer to it. Every ray query instruction takes the pointer to the variable. So the object cannot be copied, assigned or returned; it can only be named by pointer.
- **Lifecycle** (extension, per instruction): `OpRayQueryInitializeKHR` starts a traversal (acceleration structure, ray flags, 8-bit cull mask, origin, `tMin`, direction, `tMax`). `OpRayQueryProceedKHR` steps it and returns `true` while a candidate waits. On a candidate, `OpRayQueryConfirmIntersectionKHR` commits a triangle candidate and `OpRayQueryGenerateIntersectionKHR` commits an AABB candidate at a given `t`. `OpRayQueryTerminateKHR` ends the traversal. Initialising again restarts the same object.
- **Undefined behaviour**, none of it visible to `spirv-val`: any operation before the first initialise; proceed after it returned `false`; candidate getters when the last proceed did not return `true`; the candidate `t` of an AABB candidate (builder's call 9); confirm on an AABB candidate; generate on a triangle candidate; committed getters with no committed hit; triangle-only getters (barycentrics, front face) on a non-triangle hit.
- **Getters** take an `Intersection` operand (0 candidate, 1 committed) that must be a constant instruction. A few take none (ray `tMin`, ray flags, world origin and direction) or are candidate-only (AABB opaque).
- **Acceleration structure**: `OpTypeAccelerationStructureKHR`, a `UniformConstant` variable with `DescriptorSet` and `Binding` (04655, 11339). It is never stored to (06924) and never `OpUndef` (12464). The structure passed to initialise must be top-level (06352). 06354 concerns `OpRayQueryGenerateIntersectionKHR` with NV motion blur only and is dropped from this section (builder's call 8).
- **Runtime argument rules** (traced in the Vulkan appendix, 2026-12-03): origin and direction finite (06348); `tMin` and `tMax` non-negative (06349); `tMin <= tMax` (06350); no NaN in origin, direction, `tMin` or `tMax` (06351). An infinite `tMax` is legal. Flags: not both `SkipTrianglesKHR` and `SkipAABBsKHR` (06889); at most one of `SkipTrianglesKHR`, `CullBackFacingTrianglesKHR` and `CullFrontFacingTrianglesKHR` (06890); at most one of `OpaqueKHR`, `NoOpaqueKHR`, `CullOpaqueKHR` and `CullNoOpaqueKHR` (06891). The `t` of generate lies between `tMin` and the committed `t` (06353).
- **Capability and extension**: `RayQueryKHR` and `OpExtension "SPV_KHR_ray_query"` (not core in SPIR-V 1.6). The flags `SkipTrianglesKHR` and `SkipAABBsKHR` belong to `RayTraversalPrimitiveCullingKHR`, which Vulkan enables through `rayQuery` too.
- **Verified by the builder check (2026-12-03)**: a ray query variable lives only in `Private` or `Function`; no load, store or copy through its pointer; `Intersection` is a constant 0 or 1; the AABB-opaque getter is candidate-only; proceed after `false` is undefined behaviour; SPIR-V 1.6 does not make `SPV_KHR_ray_query` core. The VUIDs 04655, 06924, 11339, 12464, 06348 to 06353, 10148 and 10149 quoted here hold. `spirv-val` accepts an `OpFunctionParameter` of pointer-to-ray-query type, which is what 10.7 relies on for helper calls.
- **Uniformity**: no rule asks ray query operands to be dynamically uniform; each invocation traverses on its own. The acceleration structure is a resource, so 10148 and 10149 apply if it is ever picked from an array by a non-uniform index (not in B3, 10.13).

### 10.2 Surface syntax and grammar

No new grammar rule and no new statement. Two type spellings, one binding class, builtin functions and builtin constants.

```
type-name     += "ray_query" | "acceleration_structure"
binding-class += "acceleration_structure"
```

```
@input (mode = bind, id = "scene.tlas", class = acceleration_structure) acceleration_structure tlas;

fn shadowed(q: &mut ray_query, p: f32vec3, l: f32vec3, d: f32) -> bool {
    ray_query_init(q, tlas, ray_flag_terminate_on_first_hit | ray_flag_opaque, 0xffu, p, 0.001, l, d);
    while (ray_query_proceed(q)) {
    }
    return ray_query_committed_type(q) != ray_query_committed_none;
}

fn main() {
    let q : ray_query;
    ray_query_init(q, tlas, ray_flag_none, 0xffu, origin, 0.0, dir, 100.0);
    while (ray_query_proceed(q)) {
        if (ray_query_candidate_type(q) == ray_query_candidate_aabb) {
            ray_query_generate(q, 2.5);
        } else {
            ray_query_confirm(q);
        }
    }
    let t = ray_query_committed_t(q);

    let s : ray_query;
    let hit = shadowed(s, origin, dir, 100.0);
}
```

Call sites pass the place, as for any `&mut` parameter today (`bump(counts.data[i])`, `atomic_add(buf.data[0], 1u)`); the reference is in the signature.

`shadowed` initialises its parameter on every path, so `main` hands it a fresh query `s` (10.4, *Initialising helpers*; owner call 10.10 #3).

| Group | Builtin | Signature | SPIR-V |
|---|---|---|---|
| state | `ray_query_init` | `void(&mut ray_query, acceleration_structure, u32 flags, u32 cullMask, f32vec3 origin, f32 tMin, f32vec3 direction, f32 tMax)` | `OpRayQueryInitializeKHR` |
| | `ray_query_proceed` | `bool(&mut ray_query)` | `OpRayQueryProceedKHR` |
| | `ray_query_confirm` | `void(&mut ray_query)` | `OpRayQueryConfirmIntersectionKHR` |
| | `ray_query_generate` | `void(&mut ray_query, f32 t)` | `OpRayQueryGenerateIntersectionKHR` |
| | `ray_query_terminate` | `void(&mut ray_query)` | `OpRayQueryTerminateKHR` |
| ray | `ray_query_t_min`, `ray_query_flags`, `ray_query_world_origin`, `ray_query_world_direction` | `f32`, `u32`, `f32vec3`, `f32vec3` `(&ray_query)` | `OpRayQueryGetRayTMinKHR`, `GetRayFlagsKHR`, `GetWorldRayOriginKHR`, `GetWorldRayDirectionKHR` |
| hit, twice: `ray_query_candidate_<x>` and `ray_query_committed_<x>` | `type`, `t`, `instance_custom_index`, `instance_id`, `geometry_index`, `primitive_index`, `barycentrics`, `front_face`, `object_origin`, `object_direction`, `object_to_world`, `world_to_object` | `(&ray_query)` returning `u32`, `f32`, `u32`, `u32`, `u32`, `u32`, `f32vec2`, `bool`, `f32vec3`, `f32vec3`, `f32mat4x3`, `f32mat4x3` | `OpRayQueryGetIntersection<X>KHR` with `Intersection` 0 or 1 |
| candidate only | `ray_query_candidate_aabb_opaque` | `bool(&ray_query)` | `OpRayQueryGetIntersectionCandidateAABBOpaqueKHR` |

- **Candidate and committed are in the name**, so the constant `Intersection` operand of 10.1 holds by construction; there is no operand to get wrong.
- **Builtin constants** (`u32`, uniform, folded to `OpConstant`): the ray flags `ray_flag_none`, `ray_flag_opaque`, `ray_flag_no_opaque`, `ray_flag_terminate_on_first_hit`, `ray_flag_cull_back_facing`, `ray_flag_cull_front_facing`, `ray_flag_cull_opaque`, `ray_flag_cull_no_opaque`, `ray_flag_skip_triangles`, `ray_flag_skip_aabbs`; the hit types `ray_query_committed_none`, `ray_query_committed_triangle`, `ray_query_committed_generated`, `ray_query_candidate_triangle`, `ray_query_candidate_aabb`. Values come from the vendored SPIRV-Headers enumerants (7.5), never written by hand. `SkipClosestHitShaderKHR` has no meaning without a ray-tracing pipeline and waits for B4. The getter of the SBT record offset (`OpRayQueryGetIntersectionInstanceShaderBindingTableRecordOffsetKHR`, 6021) is left to B4 too (builder's call 7).
- **Stages**: all stages the IR has (vertex, tessellation, geometry, fragment, compute, and task and mesh after B2). Vulkan enables ray query in every stage through one feature.

### 10.3 Reserved words and collision check

- **No new lexer keyword.** `ray_query` and `acceleration_structure` are type spellings, rows of `fixedTypes` like `sampler` (`Parser.cpp:26`). The `ray_query_*` and `ray_flag_*` names are builtin names. 7.2 reserves both kinds ("ASL type spellings and ASL builtin names"). On master the parser rejects only `bitcast` as a declared name (`Parser::declaredName`, `Parser.cpp:200-205`), so `let ray_query = 1u` parses today exactly as `let sampler = 1u` does. B3 adds nothing to that check; closing the gap for all type spellings and builtin names is one task for every name, not B3's. If the owner prefers lexer keywords (10.10 #1), a keyword used as a name gives the existing `ASL0009 unexpected-token`, as in 8.3.
- `acceleration_structure` as a `class = ` value is an annotation word, not reserved.
- Collision check, 2026-12-03, all 34 `.asl` files under `assets/shader/**` and the Lang and Compile test fixtures, whole-word and substring, case-insensitive, for `ray`, `query`, `accel`, `tlas`, `blas`: no identifier hit. The only substring hit is the type spelling `texture2darray`. No engine shader uses ray queries today.

### 10.4 Type rules and errors

**Usable by reference only, the exact rule.** It is stated in terms of 7.3 ("A reference is a root plus an access path") and the borrow rules of section 4.

1. **Where a query lives**: only as a function-local variable declared `let name : ray_query;`, without initializer. Its root is that local, its path is always empty. No module scope, binding, workgroup variable, task payload, struct field, array element (no `ray_query[N]`), value parameter or return type.
2. **How it is used**: the name of a ray query, or of a `&`/`&mut` parameter or `let` borrow of one, appears only as a whole argument to a `&` or `&mut` parameter (a ray query builtin or a user function), or as the place of a `let` borrow (`let r = &mut q;`). Every other use reads the object as a value and is an error: `let b = q;`, `q2 = q;`, `return q;`, an initializer, a value argument, `==`, a ternary arm, a construct, `bitcast`.
3. **Parameters**: `q: &mut ray_query` and `q: &ray_query`. A `&` parameter cannot be passed on to a `&mut` one (the existing read-only denial of `refArguments`, `Typecheck.cpp:1157`), so a helper that only reads hits takes `&`, and one that steps the traversal takes `&mut`. For builtin calls the read-only denial and the overlap check sit at `Typecheck.cpp:1363-1375` and `:1430-1431`. A read-only `rq` argument gets no live-borrow check there today, so a live `let r = &mut q;` across `ray_query_getter(q)` goes unseen: the builder adds that check (builder's call 10).
4. **Borrows**: section 4 applies unchanged. Two queries are different roots and never overlap. A live `let r = &q;` and a call `ray_query_proceed(q)` overlap on root `q`: the existing `ASL0041 borrow-conflict`. Ranges cannot apply: a query is not an array.
5. **Lowering**: the reference always lowers to the pointer of the whole `Function` variable (7.3, local root, empty path), never to a copy (builder's call 2, 10.11).

| Rule | Error |
|---|---|
| `ray_query` anywhere rule 1 forbids it: module scope, binding of any class, `workgroup`, `task_payload`, struct field, array element, value parameter, return type. `acceleration_structure` anywhere but a `bind` binding: forward binding, workgroup, payload, struct field, local, parameter, return type, push block member. | `ASL0089 misplaced-ray-type` (both on the type token) |
| A ray query used as a value (rule 2). Label on the declaration of the query. | `ASL0090 ray-query-by-value` |
| `const q : ray_query;` | existing `ASL0024 incomplete-local-declaration`, as for any `const` without initializer |
| An acceleration structure binding whose type and class disagree (`class = texture` on `acceleration_structure`, `class = acceleration_structure` on `texture2d`). | existing `ASL0057 binding-class-mismatch` |
| An array of acceleration structures (`acceleration_structure[4]`). | `ASL0089 misplaced-ray-type` on the type token. B5's `ASL0078` stays for its three classes (texture, sampler, storage image). Arrays wait for a consumer (10.13). |
| An acceleration structure stored in a local, returned or passed to a user function. | B5's `ASL0081 opaque-value-escape`, or the existing code the builder reuses for it (8.4) |
| A ray query whose first use in statement order, in the declaring block, is neither `ray_query_init` nor a call to a helper that initialises that parameter (*Initialising helpers* below). Label on the use, label on the declaration. Inside a function, its `&mut ray_query` and `&ray_query` parameters count as initialised (the caller's check covers them). | `ASL0091 ray-query-uninitialized` |
| A constant argument that breaks a runtime rule of 10.1. Flags: both skip flags (06889); more than one of `ray_flag_skip_triangles`, `ray_flag_cull_back_facing` and `ray_flag_cull_front_facing` (06890); more than one of the four opacity flags `ray_flag_opaque`, `ray_flag_no_opaque`, `ray_flag_cull_opaque` and `ray_flag_cull_no_opaque` (06891). Interval: constant `tMin` or `tMax` negative or NaN, or `tMin > tMax` (06349 to 06351). A constant origin or direction component NaN or infinite (06348, 06351). An infinite `tMax` is legal and not diagnosed. Non-constant arguments are runtime facts and not diagnosed. | `ASL0092 invalid-ray-query-argument` |
| Argument types (`u32` flags and mask, `f32vec3`, `f32`). | existing `ASL0033 type-mismatch`, `ASL0069 implicit-conversion` (7.2) |
| A ray query builtin given something other than a ray query place. | existing `ASL0035 no-matching-overload` |
| A ray query passed twice to one call (`f(q, q)` with two `&mut` parameters). | existing `ASL0041 borrow-conflict` |

**ASL0091 is structural**, as ASL0084 and ASL0085 in 9.6: statement order in the declaring block, no flow analysis. Re-initialising later, anywhere, is legal.

**Initialising helpers** (owner call 10.10 #3, default). A user function initialises its `&mut ray_query` parameter `p` when two things hold. The first statement of its body block that names `p` is `ray_query_init(p, ...)`, or a call that passes `p` to a parameter its own callee initialises. No `return` stands before that statement, at any depth. Then `p` is initialised on every return path, without flow analysis. The ASL0091 walk computes this mark per parameter, callees before callers; a call cycle gets no mark. At a call site the mark counts as an init when the call is the statement's outermost expression (an expression statement, a `let` initializer, or the right side of an assignment) and the query is passed directly. A `&ray_query` parameter never initialises. The ordering rules that need flow (proceed after `false`, candidate getters outside a `true` proceed, confirm on an AABB) stay runtime facts (10.13).

Proposed codes, after B5's ASL0077 to ASL0081 and B2's ASL0082 to ASL0088 (`Codes.hpp` on master ends at ASL0076; `diagnostic-codes.json` at ASL0074, see 8.4):

| Code | Key | Summary | Severity |
|---|---|---|---|
| ASL0089 | `misplaced-ray-type` | ray query or acceleration structure type is used where it cannot be declared | error |
| ASL0090 | `ray-query-by-value` | ray query is read, copied or passed as a value instead of by reference | error |
| ASL0091 | `ray-query-uninitialized` | ray query is used before `ray_query_init` in its declaring block | error |
| ASL0092 | `invalid-ray-query-argument` | constant ray query argument breaks a Vulkan rule (flags, ray interval, finite values) | error |

ASL0089 and ASL0090 guard valid SPIR-V (no load, store or copy of a ray query, 10.1), so they belong to the Build tier as 7.4 stands. ASL0091 and ASL0092 guard undefined behaviour, the same case as 9.11 #1, decided together with it (owner call 10.10 #2).

### 10.5 IR representation

- **Types**: `TypeKind` gains `eRayQuery` and `eAccelerationStructure`, appended (section 3's type table lists the kinds; this adds two, as B5 reuses `eArray`). Both are opaque for every existing walk: `narrowest` returns 32 (`SpirvFeatures.cpp:8`), the layout pass gives `eRayQuery` no slot and never sees it in a binding, `describeType` spells `ray_query` and `acceleration_structure`.
- **Binding**: `BindClass` gains `eAccelerationStructure`, appended. The layout pass maps it to the acceleration-structure descriptor type and gives it a slot like a single texture. `InterfaceEntry` needs no new field: class and `typeName` say it all.
- **Local**: a ray query is an `eDeclareLocal` with type `eRayQuery` and no `lhs`. No new statement kind.
- **Calls**: every operation is an `eBuiltin` call; no new expression kind. The builtin table gets a type token for the query in signatures: `&rq` for `&mut ray_query` and `rq` for `&ray_query` (the table says today "a leading `&` marks a `&mut` argument", `Builtin.hpp:105`). The shape check of the SPIR-V rows (`Builtin.hpp:396`) treats any `(&` signature without `img` as an atomic; it learns `rq` as it learned `img`.
- **Constants**: the flag and hit-type names are a new small table of builtin `u32` constants with their SPIRV-Headers value; `eBuiltin` with a constant row is uniform and folds to `OpConstant` (builder's call, 10.11).
- **Reference lowering** (7.3, `References.cpp:405-414`): a ray query argument to a user function is a local root with an empty path. The specialisation key is root type plus path shape, there are no index parameters, and the callee receives the whole root, which is the variable itself. `let r = &mut q;` disappears as every `let` borrow does. Nothing new; builder's call 2 (10.11) only forbids the copy fallback and the load downgrade.
- No generated names: the query, the structure and every result are result ids.

### 10.6 Uniformity: proceed loops

No ray query operation needs uniform control, so no row sets `needsUniformControl` or `errorUnderDivergence` (`Builtin.hpp:116`). What the analysis must get right is that everything a query returns is lane-dependent.

- **The query is lane-dependent after `ray_query_init`.** The walk already marks every `&mut` argument of a builtin as assigned a lane-dependent value (`Uniformity.cpp:75-80`, `builtinWritesArg`). A query is written by `init`, `proceed`, `confirm`, `generate` and `terminate`, so it is lane-dependent from its first use.
- **Every getter and `proceed` is lane-dependent.** Builtin call results are lane-dependent on master (`Uniformity.cpp:81-82`). B5's owner call 8.10 #8 would make a builtin with uniform operands uniform; the ray query builtins join that call's exclusion list (builder's call 5, 10.11). Even with a uniform ray, traversal order and the committed hit are per invocation.
- **Proceed loops**: `while (ray_query_proceed(q)) { ... }` has a lane-dependent condition, so the loop body runs under divergent control (`loop`, `Uniformity.cpp:246-279`). Inside it, the existing rules apply unchanged: `sample` and the other implicit-derivative builtins warn (`DivergenceWarner`); `barrier`, `memory_barrier_shared`, and B2's `emit_tasks` and `set_mesh_outputs` are a fatal `ASL0045 divergent-control`. Confirm, generate, terminate and `break` are legal there.
- **After the loop**: control reconverges. Statements after the loop are uniform again unless a divergent `return` sat in the body (the walk's function taint). Values assigned inside the loop are lane-dependent (assigned under a lane-dependent condition), and so are all committed getters.
- **Descriptor uniformity**: the acceleration structure in B3 is one binding, so it is uniform by construction and needs no `NonUniform` (10148, 10149). Arrays of structures would reuse B5's `nonuniform` marking (10.13).
- **Tier**: unchanged from 8.6; the walk runs in typecheck on master.

```hg-diagram
stateDiagram-v2
    [*] --> Declared: let q as ray_query
    Declared --> Traversing: ray_query_init
    Traversing --> Candidate: ray_query_proceed is true
    Candidate --> Candidate: ray_query_confirm or ray_query_generate
    Candidate --> Traversing: next iteration
    Traversing --> Done: ray_query_proceed is false
    Candidate --> Done: ray_query_terminate
    Done --> Traversing: ray_query_init again
    Done --> [*]: committed getters
```

### 10.7 Lowering to SPIR-V

**Types and declarations**:

- `ray_query` lowers to `OpTypeRayQueryKHR`; a query local is an `OpVariable` of pointer-to-ray-query in `Function`, declared in the entry block with the other locals (7.5), with no initializer.
- `acceleration_structure` lowers to `OpTypeAccelerationStructureKHR`; the binding is an `OpVariable` in `UniformConstant` with `DescriptorSet` and `Binding` from the layout record, like a single texture today. 7.5 lists `UniformConstant` for "textures, samplers, images"; the acceleration structure joins that class, which is what 04655 allows.

**Operations**:

```
%as  = OpLoad %accelStruct %tlas                        ; from the bound variable (11339)
       OpRayQueryInitializeKHR %q %as %flags %mask %origin %tMin %dir %tMax
       OpBranch %header
%header: OpLoopMerge %merge %continue None
       OpBranch %cond
%cond: %more = OpRayQueryProceedKHR %bool %q
       OpBranchConditional %more %body %merge
%body: %kind = OpRayQueryGetIntersectionTypeKHR %u32 %q %c0    ; candidate
       ...
%t   = OpRayQueryGetIntersectionTKHR %f32 %q %c1               ; committed, after the merge
```

- `%q` is the variable's pointer in every instruction; no `OpLoad`, `OpStore` or `OpCopyMemory` ever names it. `%c0` and `%c1` are `OpConstant u32 0` and `1`, from the builtin name.
- **Calls**: a ray query argument always passes the variable (or the caller's own pointer parameter) as the `OpFunctionCall` operand. `Impl::call` already takes that path for a whole `Function` variable with no indices (`SpirvFunctions.cpp:1155-1159`); its copy-in and copy-out branch (`:1161-1166`) loads and stores and must never be reached for a query. If it is, that is an internal error (7.6), `ASL0072 internal-spirv-emit`, never invalid output.
- The builtin rows are `spirv_form::core` with the opcode of 10.2, so no lowering code beyond the constant `Intersection` operand.

**Capabilities and extension**, through the feature walk (`Impl::features`, `SpirvFeatures.cpp:32`):

| Construct | Adds |
|---|---|
| any `eRayQuery` or `eAccelerationStructure` type in the module | `RayQueryKHR`, `OpExtension "SPV_KHR_ray_query"` |
| `ray_flag_skip_triangles` or `ray_flag_skip_aabbs` used, or flags that are not constant | `RayTraversalPrimitiveCullingKHR` (builder's call 4, 10.11; open check 10.12) |

All of it is inside the fixed profile of 7.5 ("Vulkan 1.3 plus the minimum-spec feature set of Q12.2 (RDNA3 and Ada class: mesh shaders, ray query, ...)"), so none produces `unsupported-feature`.

**`spirv-val`** (Dev tier and tests, Vulkan 1.3 environment) checks the static rules of 10.1: the storage class of a ray query variable, no load, store or copy through a pointer to one, operand types, the constant `Intersection` operand, the acceleration structure's storage class and decorations (04655, 11339, 06924, 12464), the constant `tMin`, `tMax` and flags operands, and the capability and extension. It cannot check the runtime rules: lifecycle order, finite and ordered ray values for non-constant operands, flag groups for non-constant flags, the `t` of generate, top-level structures. 10.4 guards the constant cases and the first-use order; the rest stays undefined behaviour the language does not reach. As in 7.6, a `spirv-val` failure is an internal error.

**`spirv-opt`**: the Build-tier recipe (7.7) inlines helpers, so a query parameter becomes the caller's variable. The Compile test asserts that the optimised module still passes `spirv-val` and holds no load or store of a ray query pointer.

### 10.8 Seam to W12.3 and W19.4

Named only; those chunks design it. Ray query has no pipeline kind of its own: it runs inside compute, fragment and the other existing pipelines. What the language needs them to declare:

1. **The binding id and class** of the top-level structure (for example `"scene.tlas"`, class `acceleration_structure`), so shaders name it like any binding (section 2), and the descriptor type the pipeline layout record writes for the class. **For the owner:** until W12.3 adds that type, master maps the class wrongly and reports no error. `bindTypeOf` (`Engine.Accel.Compile/Stage/StageIr.cpp:63-76`) falls back to `BindType::eUniformBuffer` for every class it does not know, and `BindType` (`Engine.Accel.Pipeline/Bind/BindLayout.hpp:10-16`) has no acceleration structure. A ray-query shader therefore compiles into a pipeline layout with a uniform-buffer descriptor where the structure goes. Nothing fails at compile time. Plan Part 3 Task 10 pins today's value so the mismatch stays visible.
2. **That the bound structure is top-level** (06352). The language cannot see it; W12.3 or W19.4 guarantees it where the structure is built and bound.
3. **The meaning of the 8-bit cull mask and the instance custom index**, which shaders read back through the getters (W19.4: which instances cast shadows, which carry alpha-tested geometry).
4. **The flag policy of shadow rays** (W19.4): terminate on first hit and opaque, or a candidate loop for alpha-tested geometry.
5. **Device extensions and features**: `VK_KHR_ray_query`, `VK_KHR_acceleration_structure` and its dependency `VK_KHR_deferred_host_operations`; features `rayQuery`, `accelerationStructure`, and `bufferDeviceAddress` for building structures. `Device.cpp` on master enables none of them (extensions `:25-33`; features `:230` and `:251-256`: Vulkan 1.0 features, `multiview`, `shaderInt8`, `separateDepthStencilLayouts`). Proposal, as in 8.8 item 7: the minimum-spec startup check W15.0 enables them and rejects a device without them.
6. **Building, updating and synchronising the structures** (rebuild or refit per frame, barriers before the trace): not language facts.

**Note (2026-12-08):** item 5's proposal is superseded by owner rulings 6 and 10 of the [pipeline kinds design](pipeline-kinds-design.md#11-device-features): W12.1 owns these features, W12.2 enables them when present, and W15.0 adds only the startup rejection. In item 1, `bindTypeOf` is now `bindTypeOfClass` in `Engine.Accel.Pipeline/PipelineArtifact.hpp` (moved by W13.2); see [pipeline kinds 5.3](pipeline-kinds-design.md#53-ray-query-a-feature-not-a-kind).

### 10.9 Tests

**Lang** (`Engine.Accel.Lang.Test`, a new `IrRayQueryTest.cpp`; a new file needs a CMake reconfigure):

- Parser: both type spellings, `class = acceleration_structure`, the binding of 10.2, `let q : ray_query;`; a `ray_query` local with an initializer is `ray-query-by-value`.
- Typecheck: each ASL0089 site of 10.4 (both types); each ASL0090 form (copy, assign, return, value argument, compare, ternary, construct); `const q : ray_query;` is ASL0024; ASL0091 for a getter, a `proceed`, and a call to a helper that does not initialise on every path (its `init` inside an `if`, or a `return` before it), each before `init`; none after an `init` in the declaring block, and none for a fresh query passed to an initialising helper (`shadowed` of 10.2); ASL0092 for each constant case, none for non-constant values; a `&ray_query` parameter passed to `ray_query_proceed` is the existing denial; `f(q, q)` and a live `let r = &q;` across `ray_query_proceed(q)` are ASL0041; class and type mismatch is ASL0057.
- References (`IrReferenceTest`): a helper `fn h(q: &mut ray_query)` called with two different queries gets one specialisation with no index parameters.
- Uniformity (`IrUniformityTest`): the body of a proceed loop is non-uniform; `sample` in it warns, `barrier` in it is ASL0045; a statement after the loop is uniform; getters are lane-dependent, also under the B5 #8 default.
- SPIR-V emit (`IrSpirvEmitTest`): `OpTypeRayQueryKHR`, the `Function` variable in the entry block, `OpTypeAccelerationStructureKHR` in `UniformConstant` with set and binding, the `OpLoad` of the structure, each operation of 10.2 with the right `Intersection` constant, a helper call passing the variable with no temporary, no `OpLoad`/`OpStore`/`OpCopyMemory` of a ray query pointer, `RayQueryKHR` and the extension only in modules that use the types; `spirv-val` passes on every case.
- Golden diagnostics and `CodesTest`: the four codes, keys and wording.

**Compile** (`Engine.Accel.Compile.Test`): one compute fixture with a helper taking `&mut ray_query` through `IrSpirvGate` in both tiers. The Build-tier module after `spirv-opt` passes `spirv-val` and holds no load or store of a ray query; the layout record has one acceleration-structure slot.

**GPU** (`Engine.Graphics.Gpu.Test`, against pre-computed values):

- Scene: one top-level structure with two instances, identity transforms. Instance 0 (custom index 7): one triangle `v0 = (-1, -1, 2)`, `v1 = (1.1, -1, 2)`, `v2 = (-1, 1.1, 2)`, opaque. Instance 1 (custom index 9): one AABB `[0.25, 1] x [0.25, 1] x [3, 4]`, non-opaque.
- Shader: an 8 by 8 `R32G32B32A32_SFLOAT` target. Texel `(x, y)` traces from `o = ((x + 0.5) / 4 - 1, (y + 0.5) / 4 - 1, 0)` along `(0, 0, 1)`, `tMin = 0`, `tMax = 10`, flags none. In the proceed loop it generates `t = 3.5` on an AABB candidate and confirms a triangle candidate. It writes `(committed t, committed type, committed instance custom index, committed barycentrics.x)`, or `(-1, 0, 0, 0)` on no hit.
- Expected: where `ox + oy < 0.1`: `(2, 1, 7, (ox + 1) / 2.1)`. Where `ox >= 0.25` and `oy >= 0.25`: `(3.5, 2, 9, 0)`. Elsewhere `(-1, 0, 0, 0)`. Texel centres never lie on an edge: `ox + oy = 0.1` needs `x + y = 7.4`, and `0.25` is not a centre. Type and index are exact, the generated `t` is exact (the shader writes it), the triangle `t` and barycentric use absolute epsilon `1e-5` (hardware intersection arithmetic is not specified bit-exact).
- What master can run: nothing of it. `Device.cpp` enables neither ray query nor acceleration structures (10.8 item 5), the function tier draws a fragment function with no descriptors bound (8.9), and no engine code builds an acceleration structure (no `AccelerationStructure` symbol outside vendor). The test is written and skipped with that reason until W12.3 adds structure building and binding and W15.0 enables the features.
- What needs the owner's hardware: the positive test passes on any minimum-spec GPU (RDNA3, Ada). Whether CI's software device runs it depends on its ray query support (open check 10.12; W12.3 already plans a recorded skip on lavapipe). The undefined behaviour the static checks prevent has no reliable symptom, so no negative GPU test is planned.

### 10.10 Owner calls

1. **Spelling**: type spellings `ray_query` and `acceleration_structure`, class `acceleration_structure`, operations as `ray_query_*` builtins with candidate or committed in the name, flags and hit types as builtin constants; no new lexer keyword. Default: yes. Alternatives: lexer keywords (then ASL0009 for a keyword as a name, 8.3); one getter with a `committed` argument that must be constant (another check to write).
2. **Tier of ASL0091 and ASL0092.** 7.4 puts in the Build tier "only checks needed to emit valid SPIR-V". These two guard undefined behaviour, not validity. Default: the same answer as 9.11 #1, Build tier (both are cheap: a statement-order walk and constant folding the typechecker already does). It is decided together with 9.11 #1, as one question. ASL0089 and ASL0090 are needed for valid SPIR-V and are Build tier as 7.4 stands.
3. **A helper may initialise a ray query.** The ASL0091 row as first written said: "A ray query whose first use in statement order is not `ray_query_init` as a statement of the declaring block. (...) Parameters count as initialised (the caller's check covers them)." That rejected the 10.2 example: `shadowed` calls `ray_query_init` on its `&mut ray_query` parameter, but a caller handing it a fresh query broke the rule. The choice shapes the helper API. Default: a helper whose `&mut ray_query` parameter is initialised on every return path counts as an init at the call site, checked structurally (10.4, *Initialising helpers*). Alternative: the strict rule. Helpers cannot initialise a query, every caller calls `ray_query_init` itself, and `shadowed` takes an initialised query. The strict rule is simpler (no per-function mark), but it forces the init, with its structure and flags, into every caller.

### 10.11 Builder's calls

1. **Where a query may live** (10.4 rule 1): only as a function-local `let name : ray_query;` without initializer; never at module scope, in a binding, workgroup, payload, struct field or array; parameters only `&ray_query` and `&mut ray_query`. Reason: no consumer asks for module-scope (`Private`, which SPIR-V allows) or arrays of queries, and arrays would need path indices in the reference (rule 5). Moved from the owner calls.
2. **No copy fallback and no load downgrade for a query.** 7.3 says, verbatim: "**Local roots**: passed as a pointer to the whole `Function` variable plus the path's dynamic indices. If that pointer form turns out not to be legal under Vulkan's logical addressing rules (the rule was not read in W11.2; W11.3 checks it first), a local root is copied in and out instead." and "**Downgrades** (...): an `&mut` never written becomes `&` (...); an `&` whose root region is not written during the call may become one load into a value." A ray query cannot be loaded, stored or copied (10.1), so it always passes as the pointer of its whole variable, and reaching either fallback is an internal error. Reason: 7.3 already prefers the pointer form, W11.3 built it for whole `Function` variables (`SpirvFunctions.cpp:1155-1159`), and the copy fallback applies only if the pointer form is illegal, which `spirv-val` shows it is not for a query. Nothing changes for other types. Moved from the owner calls.
3. **Single acceleration structure bindings only in B3**; arrays of structures wait for a consumer and then reuse B5's descriptor arrays and `nonuniform`. Reason: no consumer asks for them. Moved from the owner calls.
4. **`RayTraversalPrimitiveCullingKHR`** is declared on a skip flag or non-constant flags (10.7), or always with `RayQueryKHR` if `spirv-val` accepts an unused capability and the open check of 10.12 says so.
5. **Ray query builtins are always lane-dependent**, also under B5's owner call 8.10 #8 ("a builtin function with uniform operands is uniform"): they join the exclusion list of 8.10 #8. There is no sound reason to treat a traversal result as uniform. 8.10 #8 names them in its exclusion list, so the owner sees one list.
6. Removed: the check of `ray_flag_skip_triangles` with a cull-facing flag is specification text, not a choice. 06890 says the flags "must not contain more than one of `SkipTrianglesKHR`, `CullBackFacingTrianglesKHR`, and `CullFrontFacingTrianglesKHR`" (10.1, 10.4). The number stays so later references hold.
7. **The SBT-offset getter** (6021) and `SkipClosestHitShaderKHR` are left to B4.
8. **06354 is dropped** from 10.1 and 10.8: it concerns `OpRayQueryGenerateIntersectionKHR` with NV motion blur only.
9. **The candidate `t` of an AABB candidate is undefined behaviour**, listed in 10.1; not diagnosed.
10. **Borrow checks for builtins**: the read-only denial and the overlap check at `Typecheck.cpp:1363-1375` and `:1430-1431`; a read-only `rq` argument needs a new live-borrow check there (10.4 rule 3). A builder task of the plan.
11. **`spirv-val` checks constant `tMin`, `tMax` and flags** (10.7); ASL0092 stays for the friendlier diagnostic and for the cases `spirv-val` lacks.
12. Getter result types: `u32` for type, indices and custom index (SPIR-V allows either signedness; 7.2 makes indices `u32`); `f32mat4x3` for the transforms.
13. Getter names (10.2).
14. The signature tokens `rq` and `&rq`, and how the shape check of `Builtin.hpp:396` learns them.
15. Builtin constants as their own table or as rows of `builtinVariables` with a fixed value; either folds to `OpConstant` and counts as uniform.
16. Where ASL0091 lives (typecheck statement walk) and how its labels read.
17. Which existing code an acceleration structure escape reuses (B5's ASL0081 decision, 8.4).
18. How tests assert on SPIR-V (7.11) and the order of the plan tasks.

### 10.12 Open checks

Unverified:

- whether `spirv-val` checks the storage-class and load/store rules for ray queries elsewhere than the checks the builder check found (the Dev-tier test of 10.9 shows it);
- whether `spirv-val` requires `RayTraversalPrimitiveCullingKHR` for constant skip flags;
- SPV_KHR_ray_query was not re-read for this section: its facts and values came from SPIRV-Headers. Re-read its storage-class and load/store rules and the `RayFlags` capability column (one fetch on 2026-12-03 did not render that included table);
- whether the CI software device (lavapipe) exposes `VK_KHR_ray_query` and `VK_KHR_acceleration_structure`;
- the SPIR-V specification section numbers in the sources list.

Closed by the builder check: `spirv-val` accepts an `OpFunctionParameter` of pointer to `OpTypeRayQueryKHR` in `Function` under logical addressing (10.1).

Closed by tracing the Vulkan appendix *Vulkan Environment for SPIR-V* (`appendices/spirvenv.adoc`, KhronosGroup/Vulkan-Docs, main, 2026-12-03): the texts of 06348 to 06351 and 06889 to 06891 (10.1). 06354 belongs to `OpRayQueryGenerateIntersectionKHR`, not to Initialize: its tag is `VUID-RuntimeSpirv-OpRayQueryGenerateIntersectionKHR-06354`, inside the `VK_NV_ray_tracing_motion_blur` block.

### 10.13 Left for later

- Ray-tracing stages, `OpTraceRayKHR`, payloads and `SkipClosestHitShaderKHR`: B4.
- Arrays of acceleration structures, with `nonuniform`: a B5 extension when a consumer asks (builder's call 3, 10.11).
- Queries at module scope or in arrays (builder's call 1, 10.11).
- Flow-sensitive lifecycle checks: proceed after `false`, candidate getters outside a `true` proceed, confirm on an AABB, generate on a triangle, committed getters with no hit. A Dev-tier lint may follow if W19.4 code shows the mistakes.
- Range checks of non-constant ray values (06348 to 06351, 06353): W11.6 value ranges.
- `OpConvertUToAccelerationStructureKHR` (structure from a 64-bit address): with B8.
- `RayQueryPositionFetchKHR` (triangle vertex positions, 08761), motion blur, opacity micromaps: no consumer.

## 11. W11.6 value-range analysis

**Status**: Proposed (W11.6, 2026-12-03), not accepted. Work chunk [W11.6](work.md), issue [#92](https://github.com/Heliogrim/Heliogrim-Engine/issues/92). Written with the owner away: every open point is an owner call in 11.14. Each has a default, except calls 9 and 12. Call 9 conflicts with accepted 7.10 text. Call 12 narrows the owner's goal. Both are left to the owner. This section adds to sections 1 to 10 and changes none of them. Sections 8, 9 and 10 (W11.5 B5, B2, B3) are not accepted either; 11.12 names where they touch this one and builds on none of them.

Engine facts are read from `master` at `54e630cc82c9069f386b2c8d6b8faa049694b611` with `git show master:<path>`. The clice index used for two reference lookups answers for branch `spike/large-world` in `X:/Dev/C++/Heliogrim-CLion-wt/large-world`, whose HEAD is that same commit.

### 11.1 Goal, rulings and settled text

The goal, as the owner stated it (2026-11-16, `docs/plan/work/accel-lang.md:104`): "track the possible values of every scalar and vector component through swizzles, arithmetic, loops and calls, so an index into a bounded array or buffer that can leave its range is reported with the chain that produced it. Runs only in the Deep validation tier ([design 7.4](#74-validation-tiers)), cached by content hash, never on the runtime compile path."

Done when (`accel-lang.md:106`): "an out-of-range index built from a swizzled, multiplied vector component is an error when proven and a warning with the chain when possible."

Rulings, verbatim from the Decisions table:

- **Q11.2** (`accel-lang.md:152`): "Neither. Slang is not a dependency, not as an oracle and not as a backend; the shader toolchain is written in the project. Its module model remains reading material. Refined 2026-11-14 (owner): Slang may be read once its licence is checked, and other stable, correct references are searched as well; they inform the design only, nothing is copied one to one."
- **Q11.3** (`accel-lang.md:153`): "No general optimiser of our own. `spirv-opt` plus the driver cover the generic passes; the project writes only engine-semantic IR passes: specialisation-constant folding into variants, dead-resource elimination, uniform-to-push-constant promotion, variant deduplication, and the uniformity, borrow and interface checks. Measured with RGP captures. Refined 2026-11-14 (owner): the first step relies on `spirv-opt` and the semantic passes only. Own optimisations (for example shader generalisation) may follow later, because `spirv-opt` lacks the semantic intent the IR carries; each one needs a measurement first."

Settled text this section builds on (this page):

- **7.4** (line 132), the Deep row: "on demand in the editor (Background task), CI | Dev plus value-range analysis (W11.6) and sweeps over all toggle combinations". Line 134: "The tier is a compile option, not a build-time switch; Deep results are cached by module content hash."
- **7.6** (line 153): "Every error is an engine `Diagnostic` (W05.2) with an ASL code and a source span."
- **7.2** (line 109): "**Signed integer overflow wraps** (SPIR-V does; GLSL never defined it). Integer division by zero and shifts by at least the bit width give an undefined value, as in SPIR-V." (Builder's call.) Line 105: "a float out of the integer range (or NaN) gives an undefined value."
- **7.10** (line 188), the W11.6 row: "an index proven out of range is an error, a possible one a warning that shows the chain; runtime-sized arrays need a declared bound. Also lets the borrow check prove more disjointness (the arithmetic-proofs non-goal of section 4). After it lands: measure whether range facts enable optimizations whose GPU gain pays for range contracts on interfaces; if so, decide whether the analysis ships in the Build tier."
- **Section 4** (line 59), non-goals of the region borrows: "arithmetic proofs (`i` against `i + 1`)".

Range analysis is a check. It never changes the module (Q11.3). Every use that would change code is owner call 17.

### 11.2 What is checked

| Indexed thing | Bound | On master |
|---|---|---|
| Fixed-size array (local, struct field, binding member, workgroup) | `TypeDesc::count` | `Module.hpp:266-268` ("array: element type and count (0 = unsized)") |
| Vector or matrix indexed with `[i]` | `n` or `m` | a dynamic index is allowed: any integer index (`Typecheck.cpp:1542`), element type for a vector or matrix base (`Typecheck.cpp:1554-1555`) |
| Region (`&T[]`, `a[lo .. hi]`) | `len(r)`; a slice's `lo` and `hi` against its base: owner call 10 | region type `Module.hpp:229-230`; `len` handled at `Typecheck.cpp:1275` |
| Runtime-sized array (`count == 0`), trailing storage-buffer array | none on master | owner call 9 |
| Descriptor array (B5, not accepted) | its count, or none for `[]` | named in 11.12 only |

An index is the second operand of an `eIndex` expression (`Module.hpp:163`: "index: [base, index]"). A negative signed index is out of range for every bound.

### 11.3 Where it attaches in the IR

- **Input**: the resolved, sliced module of one variant, `Resolved::mod` (`Variant.hpp:69-74`). Toggles are already fixed (`resolveToggles`, `StageIr.cpp:204`) and the module is sliced (`StageIr.cpp:231`), so every `when` is gone and one run covers one variant. Reference lowering has not run yet, so regions and borrows are seen as written, and every node still has its `SourceLoc`.
- **Call site**: `composePipelineIr` (`StageIr.cpp:282` takes `tier_`), once per stage after `resolveStageIr` returns, only when `tier_ == Tier::eDeep`. `Tier` is `Tier.hpp:11-15`. The pipeline cache key already carries the tier (`Variant.hpp:122`), so a Deep pipeline never shares a cache entry with a Build one.
- **New files**: `Engine.Accel.Lang/Ir/Range.hpp` and `Range.cpp`, beside `Uniformity.{hpp,cpp}`. The mechanism lives in `Engine.Accel.Lang`, the domain that owns IR analyses; `Engine.Accel.Compile` only calls it.
- **Shape**: like `analyzeUniformity` (`Uniformity.hpp:22-25`, `Uniformity.cpp:283-321`): a per-function walker over the statement tree, rerun until nothing changes. The uniformity walker keys locals by name (`Uniformity.cpp:17-18`, a `shortcut:`); the range walker keys locals by their declaring `StmtRef`, so shadowing is exact.
- **Off the runtime path**: on master nothing selects `eDeep`. `EffectCompileRequest` picks `eDev` in Debug and `eBuild` otherwise (`EffectCompileRequest.hpp:17-21`). The Build tier never calls `analyzeRanges`; a test asserts it (11.13).

Sketch (house rules: modules, `ref<const T>`, no exceptions, DenseMap):

```cpp
// Engine.Accel.Lang/Ir/Range.hpp
#pragma once

#include "Module.hpp"

#if not defined(HG_MODULE_INTERFACE_UNIT)
import Engine.Common;
#endif

namespace hg::engine::accel::lang::ir {
	struct RangeOptions {
		/* work units per function before the walk gives up (owner call 15); 0 = no cap until a measured default is set (11.9) */
		u32 budget = 0uL;
	};

	struct RangeReport {
		/* ASL0093 errors, ASL0094 warnings, ASL0095 notes */
		Diagnostics diagnostics;
		bool budgetHit = false;
	};

	[[nodiscard]] RangeReport analyzeRanges(ref<const Module> mod_, ref<const RangeOptions> options_);
}
```

The sketch shows only what every option of owner call 19 shares. Where the interval type, the chain step type (`RangeStep`: a `SourceLoc` and a label such as "'* 4u' makes it [0, 12]") and the transfer functions live is owner call 19. The integer width of a bound is a builder's call (11.15).

### 11.4 Abstract domain

- **Per component**: a vector value is one interval per component. A matrix is one per column component. A struct or array value is one per scalar leaf, up to a size cap (builder's call); above it the leaf is the full range of its type.
- **Integers**: a closed interval `[lo, hi]` in the type's range, plus a chain (11.8). Overflow is owner call 2.
- **Floats**: owner call 3.
- **Booleans**: `{false}`, `{true}` or both; comparisons produce them, branches consume them (11.6).
- **Other domains** (congruence `x mod k`, known bits) are owner call 1.

### 11.5 Transfer rules

| Construct | Rule |
|---|---|
| Swizzle (`v.yx`, sets `xyzw`, `rgba`, `stpq`, `Typecheck.cpp:1466`) | copies the selected component intervals and their chains; adds no step |
| Construct (`u32vec4(a, b, 0u, 0u)`) | component intervals from the arguments in order |
| `+`, `-`, `*` | interval arithmetic per component; vector with scalar broadcasts the scalar |
| `/` | integer: truncating division; a divisor interval containing 0 gives the full type range (7.2: "Integer division by zero (...) give an undefined value"); signed `MIN / -1` may wrap and follows owner call 2 |
| `%` | integer, divisor `[d, d]` with `d > 0`: `[0, d - 1]` for non-negative dividends; a divisor interval containing 0 gives the full type range (7.2, as for `/`); otherwise the full range |
| `&`, `\|`, `^`, `<<`, `>>`, `~` | `x & c` with `c >= 0` constant gives `[0, c]`; `>>` by a constant `c` below the bit width maps both bounds, `[lo >> c, hi >> c]`; on a signed value it is an arithmetic shift that rounds toward minus infinity (`-1 >> 1` is `-1`), so it is not a truncating division; a shift amount interval that reaches the bit width gives the full range (7.2: "shifts by at least the bit width give an undefined value"); the rest give the full range (or known bits, owner call 1) |
| Conversion `T(x)` | integer to integer: kept if it fits, else the full target range; float to integer: truncate toward zero, full range if the float may be NaN or out of range (7.2 line 105); integer to float: bounds rounded outward, as owner call 3 says (a `u32` above 2^24 is not exact in `f32`) |
| `bitcast<T>(x)` | full range of `T` |
| `min`, `max`, `clamp` (`Builtin.hpp:138-149`) | exact on intervals; `clamp(x, a, b)` is `min(max(x, a), b)` |
| `mod` (float only on master, `Builtin.hpp:136-137`) | `[0, d)` for a positive constant divisor |
| `mix(a, b, t)` (`Builtin.hpp:150`) | hull of `a` and `b` when `t` is in `[0, 1]`; else interval arithmetic |
| `abs`, `floor`, `fract` | exact bounds, rounded outward; `fract` is `[0, 1]`, not `[0, 1)`: GLSL.std.450 defines Fract as "Result is _x_ - **floor** _x_" (registry.khronos.org, read 2026-12-03), and in `f32` a tiny negative `x` gives `1 - tiny`, which rounds to 1.0 (from knowledge, not verified; check the Vulkan precision table for `Fract`). Under owner call 3 option A, `fract` of NaN or infinity is NaN (GLSL.std.450: "fract(±Inf) = NaN") |
| Other builtin calls | full range of the result type; a builtin with a known range is added to a table (builder's call) |
| Builtin variables | `local_invocation_id` is `[0, local_size - 1]` per component (`EntryAttributes::localSize`, `Module.hpp:383`); `vertex_index` (signed, `Builtin.hpp:76`) is the full `s32` range, because a signed vertex offset can make it negative; `instance_index` (signed, `Builtin.hpp:77`) is the full `s32` range: a narrower range such as `[0, max]` needs a source (the Vulkan `InstanceIndex` definition, not checked here), so none is assumed; `frag_coord` is the full float range; others the full range |
| Ternary | hull of both arms, each refined by the condition (11.6) |
| Literal, module `const` | the exact value |
| Assignment to a whole local | replaces its value (strong update) |
| Swizzle or component write (`v.y = ...`, `v.yx = ...`) | updates only the written components; the others keep their intervals and chains |
| Write at a dynamic index or path (`a[i] = x`, `v[i] = x`, a borrow `&mut a[i]`) | weak update: each leaf the index can reach joins its old value with `x` |

### 11.6 Branches, loops and calls

- **Condition refinement**: in `if (x < e)` the then arm sees `x` cut to below `hi(e)`, the else arm to at least `lo(e)`. On a float comparison the else arm keeps the NaN flag: `x < e` is false for NaN. This works for a local, a parameter or one component of either, against any expression. `&&` refines both sides in the then arm, `||` in the else arm. Detail and limits: owner call 4.
- **Loops**: the walk iterates the body until the intervals at the loop head stop growing. To end in bounded time it widens, then narrows once. Owner call 5.
- **`break`, `continue`, `return`, `discard`**: the state after them, in the same block, is unreachable (bottom). The state at the statement is not lost. A `break` state joins the loop exit. A `continue` state joins the loop head. A `return` state joins the function result. A `discard` ends the invocation, so its state goes nowhere. A check under unreachable state reports nothing. Without the `break` join, `i` after `for (i = 0u; i < 12u; i += 1u) { if (c) { break; } }` would be `[12, 12]`, and an index with it would be a false ASL0093 (test 19).
- **Calls**: owner call 6. A call resets to the full range every module-scope value the callee writes. Reaching the depth cap or a call cycle resets the result, the `&mut` roots and the written module-scope values, not only the result.
- **Recursion**: owner call 18. On master, recursion is not rejected. `Diagnostic/Codes.hpp` has no code for a recursive call; its only recursion code is ASL0027 `recursive-struct` (`Codes.hpp:37`), for types. `Typecheck.cpp:2154` skips a function already on the divergence walker's chain, which tolerates a cycle but does not reject it. Vulkan forbids cycles in the static call graph (from knowledge, not verified). A missing rejection is a language issue of its own; the range analysis does not stand in for it.
- **References**: at return, a `&mut` argument's root joins the callee's written range with the caller's range, unless the callee writes it on every path; then it takes the written range. Before reference lowering, a write through a reference is a write to its root path (7.3).

### 11.7 Inputs of unknown value

| Source | Range |
|---|---|
| Uniform and storage buffer members, push constants, forward inputs | full range of the type; a declared range is a language change (owner call 7) |
| Workgroup variables | full range (other invocations write them) |
| Specialisation constants | owner call 8 |
| Toggles | fixed per variant before the analysis (11.3); 7.4's toggle sweep runs the analysis once per combination |
| Image and texture reads | full range |

### 11.8 Verdicts, chain and diagnostics

**Rule** at each `eIndex` with bound `[0, n)` (or `[0, len)` for a region), using the index interval `I` in the state that reaches it. When the bound is itself an interval `[nlo, nhi]` (a region `len`), "inside" means inside `[0, nlo - 1]`, and "proven" means `hi(I) < 0` or `lo(I) >= nhi`. So `r[len(r)]` with a `len` of more than one value is possible, not proven, with intervals alone; owner call 4 options B and C prove it.

| Case | Verdict |
|---|---|
| state is unreachable | nothing |
| `I` lies inside `[0, n - 1]` | nothing |
| `I` shares no value with `[0, n - 1]` | **proven**: ASL0093, error |
| `I` overlaps `[0, n - 1]` and leaves it | **possible**: ASL0094, warning, only under owner call 12's filter |
| no bound known (runtime array without one) | per owner call 9 |

"Proven" means every execution that reaches the index goes out of range. A sound interval walk over-approximates. So when each transfer rule over-approximates, a proven index is out of range on every path the walk keeps. The walk over-approximates reachability too. A proven index can sit on a path that never runs, for example under a condition on an input that is never true at runtime. Such an error is a false positive in practice. Owner call 11 decides whether a proven error also needs a proven-reachable index. The tests of 11.13 check each rule against exhaustive enumeration on small types.

**Chain kept per value**: each interval carries its origin (the `SourceLoc` of the literal, input, builtin or constant it started from) and the steps that changed a bound: an arithmetic operator, a conversion, a clamp, a condition refinement, a widening. Each bound also carries a flag "touched by unknown input". A full-range unknown (11.7) sets it. Arithmetic keeps it on a result bound that a flagged operand bound fed. `clamp`, `min`, `max` and a condition refinement clear it on a bound they set from a value without the flag. Owner call 12 reads it. A join keeps the chain of the side that set the reported bound. The chain is capped (builder's call, 11.15); a cut chain ends with "and N earlier steps".

**Text**, both locations (index and origin) plus the declared size:

```
error[ASL0093]: index of 'weights' is out of range on every path
  --> blur.asl:14:17   weights[v.y * 4u]
  --> blur.asl:9:13    label: 'v.y' is 3 (from 'u32vec4(1u, 3u, 0u, 0u)')
  --> blur.asl:14:25   label: '* 4u' makes it 12
  note: 'weights' has 12 elements (blur.asl:3:5), valid indices 0 to 11
```

```
warning[ASL0094]: index of 'weights' may be out of range
  --> blur.asl:14:17   weights[v.y * 4u]
  --> blur.asl:8:13    label: 'v.y' is in [0, 3] (from 'clamp(k, 0u, 3u)')
  --> blur.asl:14:25   label: '* 4u' makes it [0, 12]
  note: 'weights' has 12 elements (blur.asl:3:5); 12 is outside
  help: clamp the index or size the array to 13
```

**Proposed codes**, not allocated. ASL0093 to ASL0095 are working labels in this section: the next free numbers after the codes that sections 8 to 10 propose (B3 ends at ASL0092). The numbers themselves are owner call 23. `diagnostic-codes.json` (main checkout) ends at ASL0074. It lags `Diagnostic/Codes.hpp` on master, which ends at ASL0076 (`Codes.hpp:85-86`).

| Code | Key | Summary | Severity |
|---|---|---|---|
| ASL0093 | `index-out-of-range` | index lies outside the array on every path that reaches it | error (owner call 13) |
| ASL0094 | `index-may-leave-range` | index can leave the array; the chain shows how | warning |
| ASL0095 | `range-analysis-budget` | range analysis stopped in this function; no verdicts below this point | note (owner call 15) |

### 11.9 Deep tier, cache and budget

- **Kept off the runtime path**: only `tier_ == Tier::eDeep` calls `analyzeRanges` (11.3). Build and Dev do not link a dependency on it beyond the bundle they already use. A test compiles one shader in `eBuild` with an out-of-range index and asserts no ASL0093 (11.13).
- **Cache**: owner call 14. Accepted 7.4 and the goal both say "cached by content hash" (11.1). The content hash is `contentHash` (`Variant.hpp:46`): "Hash of the module's content: name, entry, toggles, declarations and the code reachable from function bodies." Source locations are not part of it (`Module.hpp:166-167`: "head token; diagnostics only, not part of the content hash"). A cached diagnostic therefore points at stale lines after a line-only edit. W11.4 parked the same effect for interface entries (`accel-lang.md:78`).
- **Invalidation**: a change to the module content, the toggle values, the analysis version (a constant bumped when a transfer rule changes) or the range options. After PR #343 merges, `accelToolchainVersion` too (11.16).
- **Budget**: a work counter per function (one unit per statement visit) caps the walk. The target is stated, not assumed: Deep-tier analysis time per engine shader is measured on a RelWithDebInfo build as a follow-up, and the budget default is set from that measurement. No number is assumed here. Debug timings are not used.
- **Widening** bounds the loop iterations (11.6), so the budget is a safety net, not the termination argument.

### 11.10 Uses beyond the check

- Range facts never rewrite the module, drop a bounds check, narrow a type or pick a variant (Q11.3). The emitter does not read them.
- 7.10 names two later uses: borrow-check disjointness (owner call 16) and range-driven optimisations with "range contracts on interfaces" (owner call 17).

### 11.11 Prior art

Read for ideas only; nothing copied (Q11.2).

- **LLVM `ConstantRange`** (llvm.org doxygen, `classllvm_1_1ConstantRange`, read 2026-12-03): "This class represents a range of values." It is half-open (an exclusive upper bound) and models ranges that wrap around the unsigned or signed domain (`isWrappedSet`, `isSignWrappedSet`). Basis for owner call 2's wrapped option.
- **LLVM `LazyValueInfo`** (llvm.org doxygen, `classllvm_1_1LazyValueInfo`, read 2026-12-03): "This pass computes, caches, and vends lazy value constraint information." It answers ranges at an instruction (`getConstantRange`) and on a control-flow edge (`getConstantRangeOnEdge`), integers only. Basis for condition refinement on edges (11.6) and for the integer-only option of owner call 3.
- **LLVM range facts (search snippet, not fetched)**: the `range` attribute and `!range` metadata take integers or integer vectors only. The range is half-open, `[a, b)`, and "The range is allowed to wrap." It is not the full or empty set. <https://llvm.org/docs/LangRef.html>. `ConstantRange` "MAY wrap around the end of the numeric range". <https://llvm.org/doxygen/ConstantRange_8cpp_source.html>.
- **LLVM consumers (search snippet, not fetched)**: `CorrelatedValuePropagation` "Propagate CFG-derived info" and uses `LazyValueInfo` (not verified verbatim). `ScalarEvolution` "Returns the exact trip count of the loop if we can compute it, and the result is a small constant." <https://llvm.org/doxygen/classllvm_1_1ScalarEvolution.html>. Float range tracking in `LazyValueInfo`, `ConstantRange`, CVP and SCEV: not verified (not found).
- **Abstract interpretation, widening and narrowing**: Cousot and Cousot, POPL 1977, pp. 238-252, <https://www.di.ens.fr/~cousot/COUSOTpapers/POPL77.shtml>. Widening: Cousot and Cousot, PLILP 1992, LNCS 631, pp. 269-295, <https://www.di.ens.fr/~cousot/publications.www/CousotCousot-PLILP-92-LNCS-n631-p269--295-1992.pdf>. Congruences: Granger, "Static analysis of arithmetical congruences", IJCM 30, 1989, pp. 165-190, DOI 10.1080/00207168908803778. Citations only; the papers were not read here.
- **Floats and NaN (search snippet, not fetched)**: Mine, ESOP 2004, floating-point relational domains: plain intervals are "too coarse" with special values. <https://arxiv.org/pdf/cs/0703077>. A separate NaN flag domain: <https://arxiv.org/pdf/1903.06119>. Interval union NaN: <https://arxiv.org/pdf/2112.02804>. Floating-point TVPI, PLDI 2024, DOI 10.1145/3656395. Basis for the NaN tracking of owner call 3.
- **Known bits**: not verified as a primary source. Regehr and Duongsaa, LCTES 2006, and the tnum domain, CGO 2022, are recalled from memory only.
- **Shader compilers (search snippet, not fetched)**: Slang checks constant out-of-bounds indices at compile time and has a runtime bound-zero option for CPU and CUDA (`docs/cpu-target.md`). DXC static bounds checks: not verified (not found). Mesa `nir_unsigned_upper_bound`: a release-note mention only (Mesa 20.1.0, seen via the 23.1.0 notes), no reference doc. Naga and Tint: not verified.

Licences of the cited projects:

| Project | Licence | Source |
| --- | --- | --- |
| SPIRV-Tools | Apache-2.0 | GitHub `LICENSE` (search snippet, not fetched) |
| DXC | NCSA | `LICENSE.TXT` (search snippet, not fetched) |
| Mesa (core) | MIT | <https://docs.mesa3d.org/license.html> (search snippet, not fetched) |
| glslang | not verified, source not read | |
| Slang | not verified, source not read | |

No source code was read and nothing is copied (Q11.2): the facts above come from search snippets, not fetched pages, and inform the design only.

### 11.12 Interactions with W11.5 B5, B2, B3 (not accepted)

Named only; this section builds on none of them.

- **B5** (section 8): descriptor array indices could be range-checked; 8.12 (line 403) defers "`len` of a runtime descriptor array, and range facts on its indices" to W11.6 "with the bound from 8.8 item 2". If B5 is accepted, owner call 9 decides whether that bound feeds the analysis.
- **B2** (section 9): 9.13 (line 684) defers dynamic mesh output counts and per-primitive indices to W11.6. They would be further bound checks of the same kind.
- **B3** (section 10): 10.13 (line 966) defers range checks of non-constant ray values to W11.6. Those need float intervals with NaN tracking (owner call 3).
- **Codes**: ASL0093 to ASL0095 follow B3's proposed ASL0092 (11.8); owner call 23 compares that with allocating after master's last code.

### 11.13 Tests

- **Bundle**: `Engine.Accel.Lang.Test` (`src/Engine.Accel.Lang.Test/CMakeLists.txt:2-3`, `make_test_project(TEST_NAME Engine.Accel.Lang.Test ...)`). Build target `Heliogrim-Engine.Accel.Lang.Test`, from the CLAUDE.md naming and the built `dist/Debug/amd64-windows/Heliogrim-Engine.Accel.Lang.Test.exe` in the main checkout; the `name_to_target` mapping itself is not verified. New file `IrRangeTest.cpp` beside `IrUniformityTest.cpp`. A new file needs a CMake reconfigure.
- **Deterministic, no GPU**: inline ASL sources, parse and typecheck, `analyzeRanges`, assert on codes, spans and chain labels.

Cases:

1. **Done when, proven**: `let v = u32vec4(1u, 3u, 0u, 0u); weights[v.y * 4u]` with `weights : f32[12]`: ASL0093, both locations, chain shows the swizzle origin and the `* 4u`.
2. **Done when, possible**: `let v = u32vec4(0u, clamp(k, 0u, 3u), 0u, 0u); weights[v.y * 4u]` with `k` a uniform member and `weights : f32[12]`: ASL0094 with the chain. `clamp` clears the unknown-input flag on both bounds of `v.y` (11.8), so every option of owner call 12 shows the warning. The upper bound 12 leaves the array.
3. In range: `clamp(k, 0u, 2u) * 4u + 3u` into `[12]`: nothing.
4. Unknown input, no clamp: `weights[k]`: per owner call 12 (A: nothing; B: ASL0094; C: a note only with the option set).
5. Condition refinement, `i` from `clamp(k, 0u, 20u)`: `if (i < 12u) { weights[i] }`: nothing. The else arm sees `i` in `[12, 20]`; `weights[i]` there is ASL0093 under owner call 11's default, ASL0094 under its option B.
6. Loop: `for (let i = 0u; i < 12u; i += 1u) { weights[i] }`: nothing; `i <= 12u`: ASL0094.
7. Unsigned wrap: `0u - 1u` index: per owner call 2.
8. Signed negative: `weights[s32(-1)]` after conversion: ASL0093.
9. Float to integer: `let x = f32(clamp(k, 0u, 100u)) * 0.37; weights[u32(fract(x) * 12.0)]`: the index can be 12 (`fract` is `[0, 1]`, 11.5), so per owner calls 3 and 12 (3 A: ASL0094 under every option of call 12, the bounds are unflagged; 3 B: nothing). `u32(y * 12.0)` with `y` an unknown input: nothing under call 12 A (full range from an unknown input; NaN also gives the full range).
10. Call: helper returning `a * 4u` called with `[0, 3]`: per owner call 6.
11. Region: `r` over all of `weights` (`len` is `[12, 12]`), `r[len(r)]`: ASL0093. `r = &weights[0u .. clamp(k, 1u, 12u)]`, `r[len(r)]`: per owner call 4 (A: ASL0094, since `len` is `[1, 12]`; B and C: ASL0093).
12. Unreachable: an index after `return`: nothing.
13. Toggles: an out-of-range index under one toggle value: reported only for that variant.
14. Tier: the same module in `eBuild` and `eDev`: no ASL0093 to ASL0095.
15. Budget: a tiny budget gives ASL0095 and no false verdicts.
16. Soundness: for each transfer rule on 8-bit types, enumerate all operand values and assert the result lies in the interval.
17. Cache: a line-only edit, per owner call 14 (A: the new locations; B: the old locations, stale by design).
18. Slice: `&weights[2u .. 13u]` and `let lo = 4u; &weights[lo .. 2u]` against `f32[12]`: per owner call 10. Two literal bounds with `lo >= hi` are already ASL0037 `empty-range` at typecheck (`Typecheck.cpp:1505-1516` on master).
19. Break: `for (i = 0u; i < 12u; i += 1u) { if (c) { break; } }` with `c` an unknown input, then `weights[i]`: no ASL0093. `i` is `[0, 12]` after the loop (the `break` join, 11.6), so ASL0094; its bounds come from the loop, not from the input, so every option of owner call 12 shows it.

### 11.14 Owner calls

Each compares effort, Deep-tier compile time, false positives and risk.

1. **Abstract domain.**

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Intervals per component (default) | low | lowest | misses `x & 3`-style facts beyond 11.5's rules | low |
| B. A plus congruence (`x mod k`) | medium | small extra | fewer on strided indices (`i * 4 + j`) | medium |
| C. A plus known bits | medium | small extra | fewer on masks and shifts | medium |

Default: A. B or C later if engine shaders show warnings they would remove.

2. **Integer overflow.** 7.2: overflow wraps.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. A result that may wrap becomes the full type range (default) | low | low | an index after a wrap is unknown, so no verdict | low; a definite wrap such as `0u - 1u` also becomes the full range, so an error the analysis could prove is lost |
| B. Wrapped intervals (LLVM `ConstantRange` style) | medium | low | fewer | medium; harder to explain in a chain |
| C. A, plus a warning on possible overflow | low | low | many on hash and noise code | high noise |

Default: A.

3. **Floats.**

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Float intervals with NaN and infinity flags (default) | medium | medium | catches `u32(uv * size)` indices | medium |
| B. Integers only; any index from a float is unknown | low | low | misses float-derived indices | low |

Default: A. Rounding follows 7.2 line 105; bounds are rounded outward.

4. **Condition refinement depth.**

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Compare of one local, parameter or component against an expression, both arms, through `&&` and `\|\|` (default) | low | low | some, for relations between two variables | low |
| B. A plus relations between variables (`i < n` with `n` unknown) | high | high | fewer; proves `r[len(r)]` | high |
| C. A plus one special case: an index that is `len(r)` plus a non-negative constant, on the same region, is proven | low | none | fewer on that shape only | low; a special case to keep |

Default: A. Under A, `r[len(r)]` is proven only when `len(r)` is one value; otherwise it is possible (11.8, test 11).

5. **Loops.**

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Widen at the loop head after two passes, to thresholds from literals and array sizes, then narrow once (default) | medium | low | few on canonical `for` loops | low |
| B. A plus a trip count from the canonical `for` shape | medium | low | fewer | medium |
| C. Iterate to a fixed point without widening, with an iteration cap | low | high, unbounded until the cap | fewer | high |

Default: A.

6. **Calls.**

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Re-walk the callee per call site with the argument ranges, memoised by (function, argument intervals), depth cap (default) | medium | medium | fewest | medium; cost grows with call depth |
| B. Context-insensitive: join all call sites | low | low | many; one wide caller spoils all | low |
| C. Summaries (result as a function of argument bounds) | high | low | few | high |

Default: A. Drivers inline anyway (7.7 line 164), so per-site precision matches what runs.

7. **Declared ranges on inputs** (a language change).

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. None now; inputs are the full range (default) | none | none | none added | low; an overrun whose bound comes from an input is only found as a possible one |
| B. An annotation on binding members and push constants (`@range(0, 15)`) | medium (parser, IR, hash) | low | catches more | medium; a wrong annotation hides bugs, and nothing checks it at runtime |

Default: A. B is the "range contracts on interfaces" of 7.10; it waits for 7.10's measurement.

8. **Specialisation constants.**

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Full range of the type (default) | low | low | no verdicts from spec constants | low |
| B. The declared default value | low | low | verdicts wrong after specialisation | high, unsound |
| C. The values the pipeline sets, per variant | medium | per variant | exact | medium; needs the values at Deep time |

Default: A.

9. **Runtime-sized arrays.** Conflict with accepted text; no default. 7.10 (line 188), the W11.6 row: "runtime-sized arrays need a declared bound". Option A departs from that text. The owner decides; this section does not.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. No upper check until a bound source exists; a proven negative index is still ASL0093 | low | low | none | low; misses overruns; departs from 7.10 |
| B. A bound from the descriptor or buffer data (B5 8.8 item 2, W15.1), when accepted | medium | low | few | depends on B5 |
| C. New syntax for a declared bound now (a language change; follows 7.10's text) | medium | low | few | medium; a guess before W15.1 |

No default. A departs from 7.10. B depends on B5, which is not accepted. C is a language change.

10. **Slice bounds** (`a[lo .. hi]`). Section 4 (line 52): "`&mut a[lo .. hi]` and `&a[lo .. hi]` borrow a half-open range of any array (sized, trailing storage-buffer array, workgroup)." Section 4 (line 59) lists "runtime bounds checks" as not covered. A slice is valid when `lo <= hi` and `hi <= n`. `hi == n` is in range, unlike an index. The slice node is `eRange` (`Module.hpp:131`).

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Check `lo` and `hi` of a slice of a sized base against `[0, n]`, and `lo <= hi` on intervals; verdicts as in 11.8, reusing ASL0093 and ASL0094 (default) | low | low | as for indices; two unknown bounds give no verdict (owner call 12) | low |
| B. No slice check; only indices into the region against `len(r)` | none | none | none added | a slice past the end goes unseen, and later indices trust a wrong `len` |
| C. A, plus a sub-slice of a region against the parent's `len` | medium | low | few | medium; needs `len` as an interval through calls |

Default: A. A runtime-sized base follows owner call 9.

11. **Must a proven error need a proven-reachable index?** 11.8 calls an index proven when every execution that reaches it goes out of range. The walk over-approximates reachability. So a proven index may sit on a path that never runs.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. No: ASL0093 wherever the walk reaches a proven index (default) | none | none | an error on a path that never runs, for example a branch on an input that is never true | low; the fix (clamp or delete) is cheap |
| B. Yes: ASL0093 only when every execution of the entry reaches the index; under a condition the walk cannot decide, ASL0094, shown whatever owner call 12 filters | medium (a must-reach flag per statement, through calls) | low | fewest errors | medium; a real bug in conditional code fails no CI run |
| C. A, plus a chain label naming the nearest guarding condition | low | none | as A | low |

Default: A. 7.10 (line 188): "an index proven out of range is an error". A keeps that reading. The Done-when case is reached on every execution, so it is an error under A and B.

12. **"Possible" warnings and false positives.** Conflict with the owner's goal; no default. The goal (11.1): an index "that can leave its range is reported with the chain that produced it". Option A narrows that: an overrun from an unclamped input is not reported, including the Done-when shape when the vector comes from a uniform. The owner decides; this section does not.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Warn only when the bound that leaves the array does not carry the unknown-input flag (11.8) | low | none | low | misses overruns from unchecked inputs |
| B. Warn whenever the interval leaves the array | low | none | very high: every buffer index from an input | warnings get ignored |
| C. A, plus a Deep option to also list B's cases as notes | low | none | low by default | low |

No default. A narrows the goal. B follows it, at a high noise cost. C follows it only with the option set, and as notes. No option adds suppression syntax.

13. **Severity of ASL0093 in the Deep tier.**

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Error: the Deep compile fails (CI red); Build and Dev never run it (default) | low | none | those of owner call 11: an error on a path that may never run | low |
| B. Warning everywhere | low | none | as A, but as warnings | real bugs pass CI |

Default: A. This matches 7.10's "an index proven out of range is an error".

14. **Cache key and storage.** Option A goes beyond accepted text and the goal. 7.4 (line 134): "Deep results are cached by module content hash." The goal: "cached by content hash". A adds a hash of node locations to that key. W11.4 also set a precedent for interface entries. `accel-lang.md:78`: "a cached `at` goes stale after line-only edits (by design 7.5, locations stay out of the key)".

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. In memory, keyed by `contentHash(Resolved::mod)`, the analysis version, the options and a hash of the node locations | low | hit: a lookup | none | low; a line-only edit misses the cache once; departs from 7.4, the goal and the W11.4 precedent |
| B. A without the location hash (default) | low | fewer misses | none | stale locations in diagnostics; follows 7.4, the goal and the W11.4 precedent |
| C. The ruled key, also on disk through the PR #343 artifact store | medium | hits across runs | none | gated on #343 (11.16) |

Default: B now, the only option inside 7.4 and the goal; C after #343 merges, as its own task. A needs the owner to widen the key beyond "content hash".

15. **Budget exceeded.**

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. ASL0095 note; that function gives no verdicts (default) | low | bounded | none | low |
| B. Silent | low | bounded | none | a gap nobody sees |
| C. Error | low | bounded | a large shader fails CI | high |

Default: A.

16. **Borrow-check disjointness from ranges** (7.10: "Also lets the borrow check prove more disjointness (the arithmetic-proofs non-goal of section 4)"). The borrow check is in the Build tier (7.4 line 130: "typecheck (incl. borrow rules)"); range analysis is Deep only (the goal: "never on the runtime compile path").

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Not in W11.6 (default) | none | none | borrow check unchanged | none |
| B. A Deep-only lint: "this rejected borrow would be disjoint by ranges" | low | low | none | low |
| C. Accept borrows proven disjoint by ranges | high | moves ranges to the Build tier | fewer rejections | high; contradicts the goal's Deep-only rule |

Default: A. C would change accepted text and the owner's goal; it needs the owner.

17. **Any use of ranges that changes code.** Q11.3: "No general optimiser of our own. (...) Own optimisations (for example shader generalisation) may follow later, because `spirv-opt` lacks the semantic intent the IR carries; each one needs a measurement first." 7.10 asks to "measure whether range facts enable optimizations".

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. None; ranges only report (default) | none | none | none | none |

Default: A. It is the one option within Q11.3. A measurement under W11.7 and a separate owner decision per optimisation is not an alternative: it is the existing path that Q11.3 and 7.10 already describe, and nothing in W11.6 starts it. Any use of ranges that changes code needs a new ruling.

18. **Recursion and call cycles.** On master the language does not reject recursion (11.6). A call cycle must still end the walk.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Cut the cycle: the result, the `&mut` roots and the written module-scope values become the full range (default) | low | low | none added; verdicts after the cut are lost | low; hides nothing the language should reject, which is a separate issue |
| B. Stop the walk of every function on the cycle with an ASL0095 note | low | lowest | none | low; no verdicts in those functions |
| C. Report the cycle as a Deep error | low | low | none | high; a language rule placed in a Deep-only check, so Build and Dev still accept it |

Default: A. Rejecting recursion in the language is not part of W11.6.

19. **Where the domain lives.** The plan's open check "Domain header": test 16 needs the transfer functions callable from a test.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. `Range.hpp` exposes only the sketch of 11.3; the interval type, `RangeStep`, the chain storage and the transfer functions stay inside `Range.cpp`; test 16 tests the transfer rules only through `analyzeRanges`, one small source per rule and operand shape | low | none | none | medium; the soundness test cannot enumerate every operand pair directly |
| B. A public `Ir/RangeDomain.hpp` with the interval type, `RangeStep` and the transfer functions; `Range.hpp` as the sketch (default) | low | none | none | medium; a wider public surface: `Engine.Accel.Lang` is a `MODULE` bundle (`Engine.Accel.Lang/CMakeLists.txt:3-5`), whose named module is generated "from the bundle's headers" (`cmake/MakeLibraryProject.cmake:76`), so `RangeDomain.hpp` is visible to every importer of `Engine.Accel.Lang`; the same line names `MODULE_EXCLUDE` ("headers kept textual"), which this section does not assess |

Default: B. Test 16 enumerates each rule directly. The cost is the exported surface; A keeps it private and tests less directly.

20. **Toggle sweeps.** 7.4 (line 132), the Deep row: "Dev plus value-range analysis (W11.6) and sweeps over all toggle combinations". Under the defaults of owner calls 11 and 13, a proven index in a combination that never ships fails the Deep compile and CI.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Every combination; any ASL0093 fails Deep (default) | none | one walk per combination | errors in combinations that never ship | low; follows 7.4 |
| B. Every combination; ASL0093 from a combination outside a shipped set is a warning | medium; needs a shipped set, none found on master (not verified) | as A | fewer | medium |
| C. Only the combinations the build requests | low | lower | fewest | high; departs from 7.4's sweep |

Default: A. The call rules what a sweep reports. Building the sweep is not part of W11.6: the plan has no task for it, and under owner call 22 A nothing requests a Deep compile that would run one.

21. **Does ASL0093 block the emitted module?** The Deep tier also emits (`Tier.hpp:9`: "deep (emits as dev)").

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Yes: the compose fails and no module is returned, as for a failed stage-chain check (`StageIr.cpp:337-340`) (default) | low | none | a false ASL0093 also withholds the module | low |
| B. No: the module is emitted as Dev, and the diagnostics are returned beside it | medium; a result that carries both | none | no module lost | medium; a consumer may use a module with a proven overrun |

Default: A.

22. **What requests a Deep compile.** On master nothing selects `eDeep` (11.3). 7.4 (line 132) names "on demand in the editor (Background task), CI". The entry point, and how diagnostics reach the editor and CI, are the owner's, not a builder's.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. No entry in W11.6: only tests and an explicit `Tier::eDeep` caller run it; the entry is a later chunk (default) | none | none | none | medium; nothing outside tests reports until then |
| B. A CI job compiles every engine shader in Deep | medium | all shaders per run | as the calls above | low |
| C. An editor background task on demand | medium | per request | as the calls above | medium; result UI not designed |
| D. B and C | high | both | as the calls above | medium |

Default: A. It keeps W11.6 to the check; B and C each need their own chunk.

23. **Code numbers.** `CodesTest.TableIsWellFormed` (`CodesTest.cpp:12-33`) requires numbers dense from 1 (`CodesTest.cpp:17`: `EXPECT_EQ(info.code.number, expected)`); `Codes.hpp` on master ends at ASL0076 (`Codes.hpp:86`). So ASL0093 to ASL0095 fail that test unless B5, B2 and B3 land first. This is the code question of the plan's open checks, as one call.

| Option | Effort | Deep time | False positives | Risk |
|---|---|---|---|---|
| A. Wait for B5, B2 and B3: ASL0093 to ASL0095, after B3's proposed ASL0092 | none now; plan tasks 3 and 9 wait | none | none | high; W11.6's code tasks block on three designs that are not accepted, a forward dependency; any earlier landing leaves a gap of 16 numbers that fails the dense check |
| B. Number from ASL0077 now: the next numbers after master's last code at merge time (ASL0077 to ASL0079 today) (default) | low; this section's labels change | none | none | low; sections 8 to 10 renumber their proposals if they land later, and they are not accepted |

Default: B. Until the ruling, the plan writes the codes as placeholders. Under either option, a task that would leave a gap in `Codes.hpp` stops.

### 11.15 Builder's calls

- Integer bound storage and width (for example a signed 128-bit pair or bounds plus a flag); must hold every `u64` and `s64` value.
- Chain cap and wording of labels.
- The size cap for per-leaf intervals of structs and arrays.
- The table of builtins with known result ranges.
- Memo key and depth cap for owner call 6.
- Work unit definition for the budget.
- The order of the plan tasks.

### 11.16 Gates and open checks

- **PR #343** (render graph v2, `feat/render-graph-v2`, `e3db167a0`, not merged) changes files cited here: `StageIr.cpp` (492 lines changed; the cited line numbers will move), `StageIr.hpp` (adds `pipelineKeyOf`, replaces `appendBindLayout` with `artifactOf`), `Variant.hpp` (`ResolvedPipeline` gains `vertexOffsets`; `Resolved` and `contentHash` unchanged; 6 lines added at line 30 and 2 at line 75, so the cited `Variant.hpp:46`, `:69-74` and `:122` move), `Module.hpp` (adds `BindClass::eAccelerationStructure` and `StorageAccess`; 10 lines added at line 30, so every cited `Module.hpp` line moves) and adds `Toolchain.hpp` (`accelToolchainVersion = 2`) and `Engine.Accel.Storage/Cache/ArtifactStore`. It does not touch `Tier.hpp`, `Uniformity.*` or `Typecheck.cpp`. Gate: the plan re-reads the attach point (11.3) and the cited `Module.hpp` and `Variant.hpp` lines on master after #343 merges; the cache key adds `accelToolchainVersion` then; owner call 14 option C waits for it.
- Not verified: the exact build target name mapping (11.13); prior art beyond search snippets (11.11); glslang and Slang licences.

## 12. W11.5 B8: buffer device addresses

**Status**: Proposed (W11.5 B8, 2026-12-17); owner rulings 2026-12-17 recorded in 12.10, all "for now" (provisional). Work chunk [W11.5](work.md) item B8. This section adds to sections 1 to 11 and changes none of them. It follows the structure of section 8. Every point marked "(Proposal)" is not built.

**What B8 is now.** The author-facing surface is an **address table**: `addr_table<T, N>`, a member of a block, holding `N` device addresses of `T`. Shaders hold `u32` indices or per-table typed `handle<tbl>` values and never an address. There are no pointer values, locals or parameters in ASL. The pointer type stays inside the IR (`ePointer`, 12.4) as the lowering target. This is owner call 1, option C (12.10).

**Basis (settled, not reopened):**

- **B8 happens.** [Geometry pool addressing 10.2](../render-graph-gpu-driven/geometry-pool-addressing-design.md#102-buffer-addresses-or-buffer-arrays-for-the-slab-table), ruled by the owner on 2026-12-09 as recommended: shaders reach slabs "through `u64` device addresses (ASL W11.5 B8)", not an array of storage-buffer descriptors. That ruling is unchanged: one descriptor, `u64` entries, no descriptor per slab. Its why ends: "Measure with M4 before locking it." M4 (same page, section 8): "GPU time of the cluster pass with page addressing versus a direct storage buffer, RGP and Nsight; target within 2 %."
- So 8.8 item 6, 8.10 #4 and 8.12 (lines 350, 379, 403: "W15.1 chooses between them and B8") are stale. The choice was made by geometry pool 10.2, not by W15.1. Section 8 stays as accepted; a later mechanical pass updates those lines. 8.10 #4's default (no buffer descriptor arrays in B5) is unaffected.
- [ADR-0015](../../decisions/adr/0015-gpu-minimum-spec.md) and [GPU minimum spec 3.2](../render-graph-gpu-driven/gpu-minimum-spec.md#32-features-the-rulings-require) require `bufferDeviceAddress`, `shaderInt64` and `shaderBufferInt64Atomics`. Ruling 24 of the [pipeline kinds design](pipeline-kinds-design.md#4-rulings-decided-owner-2026-12-08-unless-dated-otherwise): "A feature or extension is enabled only in the change that adds its first user and test."
- 8.12, last bullet: "`NonUniform` on non-descriptor operands (for example, a lane-dependent pointer under B8): with B8." Under option C a lane-dependent address does not exist in author code; see 12.6 and open check 12.15. 10.13: "`OpConvertUToAccelerationStructureKHR` (structure from a 64-bit address): with B8." See 12.11 item 3.
- Engine principle: no untyped pointers in logic code. An author never holds an address; the one integer escape is `address_of` (call 2).
- Why not `VK_EXT_descriptor_heap` for the slab table: 10.2 chose addresses. The heap extension (Vulkan 1.4.340, January 2026) is not in ADR-0015, descriptors keep a per-buffer range limit, and its support is not verified on every driver (AMD on Windows). The author surface of option C does not depend on the lowering, so a later lowering to the heap stays possible.

Primary sources, all read 2026-12-17: SPIR-V specification (unified), 2.16.1 *Universal Validation Rules* (the *Physical storage buffer* rules), 2.18.2 *Aliasing*, 2.18.3 *Null pointers*, 3.2.3 *Addressing Model*, 3.2.25 *Memory Operands* (`Aligned`), appendix 4.36 *Changes from Version 1.4*; the extension [SPV_KHR_physical_storage_buffer](https://github.khronos.org/SPIRV-Registry/extensions/KHR/SPV_KHR_physical_storage_buffer.html) (validation rules, issues 3 to 6); Vulkan specification (KhronosGroup/Vulkan-Docs, `main`): appendix *Vulkan Environment for SPIR-V* (VUID-StandaloneSpirv-None-04635, OpTypeRuntimeArray-04680, None-04686, PhysicalStorageBuffer64-04708, -04709, -04710, -06314, VUID-RuntimeSpirv-PhysicalStorageBuffer64-06315, -11819, None-10148, subgroupSize-10149, None-04745, section *Buffer Indexing Calculations*), chapter *Resources* (`vkGetBufferDeviceAddress`, VUID-vkGetBufferDeviceAddress-bufferDeviceAddress-03324, VUID-VkBufferDeviceAddressInfo-buffer-02601, the capture and replay notes), chapter *Memory* (`VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT` and its note), chapter *Features* (`bufferDeviceAddressCaptureReplay`, `vertexPipelineStoresAndAtomics`); the Vulkan sample [buffer_device_address](https://docs.vulkan.org/samples/latest/samples/extensions/buffer_device_address/README.html) (tool behaviour). For the option comparison: GLSL_EXT_buffer_reference, HLSL proposal 0010 (`vk::BufferPointer`), the Slang user guide (pointers, `DescriptorHandle<T>`), gpuweb issue 4168 (search summaries only).

Engine facts are read from `master` at `18ae70934` with `git show master:<path>`.

### 12.1 What the specs require

The requirements of the lowering target. Authors hold no pointers, so the rules about pointer variables, pointer decorations and pointers in stage interfaces do not reach author code; they are kept under 12.14 for option A.

- **Addressing model.** `OpMemoryModel PhysicalStorageBuffer64 <memory model>` makes pointers in the `PhysicalStorageBuffer` storage class 64-bit physical pointers; every other storage class stays logical (3.2.3). Vulkan allows only `Logical` or `PhysicalStorageBuffer64` (04635). Capability `PhysicalStorageBufferAddresses`. SPIR-V 1.5 incorporated SPV_KHR_physical_storage_buffer (appendix 4.36), so the 1.6 target of 7.1 needs no `OpExtension`. The same list names SPV_EXT_descriptor_indexing, which closes the 8.13 check on that extension.
- **No variables.** `OpVariable` must not use `PhysicalStorageBuffer` (2.16.1). A pointer is a value: loaded from memory, built by `OpConvertUToPtr`, or derived by an access chain. The IR pointer of 12.4 is such a value and never a variable.
- **Alignment.** Every load and store through a physical pointer carries the `Aligned` memory operand (04708), a power of two (3.2.25) and a multiple of the size of the largest scalar in the pointed-to type (06314). At run time the pointer must be at least that aligned (06315). Vulkan treats `Aligned` as a minimum alignment (extension, issue 3).
- **Layout.** Composites in `PhysicalStorageBuffer` are explicitly laid out (extension, 2.16.2). A runtime array is valid only as the last member of a `Block` struct in `StorageBuffer` or `PhysicalStorageBuffer` (04680). An access chain into a `RowMajor` matrix may only feed `OpLoad` or `OpStore` (04709).
- **Null and conversion.** A load or store through a null pointer is undefined behaviour (2.18.3), so freed entries hold a sink address and not null (12.7). `OpConvertPtrToU` and `OpConvertUToPtr` take a 64-bit integer (04710).
- **Atomics** may take a `PhysicalStorageBuffer` pointer (04686). `UniformMemory` semantics cover `PhysicalStorageBuffer` (extension). Coherent and volatile access needs the Vulkan memory model (extension, issue 6).
- **Offsets are 32-bit.** Implementations may compute byte offsets within a buffer in 32-bit arithmetic, which limits access chains to 4 GB from the base; access chain indices are signed, so a stride-1 index reaches 2 GB. The base plus offset add is 64-bit (*Buffer Indexing Calculations*).
- **Host side.** The memory a shader reaches must belong to a buffer created with `VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT` (11819, 02601). `vkGetBufferDeviceAddress` needs the `bufferDeviceAddress` feature, and the buffer must be sparse or bound completely and contiguously to one memory object (03324). Memory bound to such a buffer is allocated with `VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT`; the specification's note says setting it "is not expected to reduce performance on any known implementation" and applications may set it on every allocation.
- **Robustness.** `robustBufferAccess` bounds accesses through descriptors only; an address carries no range (from knowledge, not verified; the Vulkan sample says "a raw pointer has no idea of how much memory is safe to access"). This is why the tables carry the bound (12.3, 12.7).
- **Push blocks.** Indexing an array in a push constant block needs a constant index (VUID-RuntimeSpirv-None-04745; `maintenance12` lifts it, Vulkan 1.4.367).

### 12.2 Surface syntax and grammar

One new block-member type, one typed handle, two builtins (`view<U>(place)` and `address_of(place)`) and the result type `as_address`. The `<T>` spelling is the one 7.2 shares with `bitcast<T>` and B9. No lexer keyword (as 10.10 #1 chose for ray query), so no keyword collision check applies.

```
type-name += "addr_table" "<" pointee "," count ">"     // block member only; count is a power of two
           | "handle" "<" table-name ">"                // typed per table
pointee    = type-name                                  // sized plain data, 12.3
```

```
struct GeometryPage { u32[4] header; u32[32764] words; }          // 128 KiB; the real format is W18.1's
struct GeoTables    { addr_table<GeometryPage[2048], 64> slabs; } // one entry per 256 MiB slab

@input (mode = bind, id = "geometry.slabs", class = storage) GeoTables tables;   // attributes illustrative

fn vertexWord(page: u32, word: u32) -> u32 {
    return tables.slabs[page >> 11u][page & 2047u].words[word];   // table load, then Aligned load
}

fn vertexVec(page: u32, k: u32) -> f32vec4 {
    return view<f32vec4>(tables.slabs[page >> 11u][page & 2047u].words[k]);   // one wide load, B8-1
}
```

- **Placement.** An `addr_table<T, N>` is a member of a uniform block, a read-only storage block, or a push block. It is not a new binding class. A table is read-only in a shader (`NonWritable` on the block member), except a writer table (below).
- **Index.** A table is indexed by a `u32` or by a `handle<tbl>`. A handle is a 4-byte field written by the host, typed per table, and never built from a `u32` in a shader. It arrives with the first consumer that stores indices in GPU data; the slab table indexes with computed `u32` values (`page >> 11u`) and needs none. A table index is not a pointer: `tables.slabs[i]` is a place root, as a B5 indexed binding is a root (section 8).
- **Places.** A place below a table entry is an ordinary place chain (`.field`, `[i]`). There is no dereference operator, no pointer local, parameter, return value or struct field, and no arithmetic on addresses.
- **`view<U>(place)`** (B8-1, ruled B). Reads a `U` that spans several consecutive words of the sized pointee (`f32vec4` from four `u32` words) as one wide load. The place must be aligned to `U` by layout, and the whole `U` must lie inside the pointee. Measured against plain `u32` words in M4.
- **`address_of(place)`** (call 2). Read-only. Returns an `as_address` (a `u64`-sized value) for a place reached through a table entry. For fixed-function consumers only: `accelerationStructureReference` of a TLAS instance and DGC streams (12.11). There is no inverse: an integer never becomes an address or a handle.
- **Writer tables** (B8-4, ruled A). A table may be written only by a pass that declares itself a writer (12.8). Writer tables are frame-transient: rebuilt in full every run, read only within the graph that built them, indexed by `u32`, with no handles and no generations. A writer may store only entries copied from a table of the same pointee, `address_of(place)` with a place of the pointee type, or the sink address (12.7); never an integer. `address_of` sources are persistent imports only. For a TLAS and for DGC the "table" is the instance buffer or the command stream itself, written by the pass that builds it.

### 12.3 Type rules and errors

| Rule | Error |
|---|---|
| A pointee `T` is sized plain data: a scalar other than `bool`, a vector, a matrix, a struct of plain data, or a sized array of plain data. Not: `bool`, textures, samplers, images, regions, `ray_query`, `acceleration_structure`, runtime arrays, tables, handles (B8-2). | `ASL0096 invalid-pointee` |
| A pointee is smaller than 2^31 bytes in its std430 layout, so every access chain stays inside the 32-bit offset range of 12.1. | `ASL0096 invalid-pointee` |
| `N` is a power of two and at least 1. | `ASL0096 invalid-pointee` |
| An `addr_table` is a member of a uniform, read-only storage or push block. Not a local, parameter, field of a pointee, workgroup variable, stage input or output, forward binding, mesh output or spec constant. A push-block table has `N = 1` or only constant indices (04745). | `ASL0097 table-placement` |
| A write, an atomic or a `&mut` borrow through a place reached through a table, outside a pass declared as writer for a pointee of that table (a read-only table is `NonWritable`). | `ASL0098 write-through-read-table` (the builder reuses the existing read-only denial code if one exists for `Access::eRead` bindings; then ASL0098 is not added, as ASL0081 in 8.4) |
| `handle<tbl>(x)` or an address built from an integer; `bitcast` to or from a table entry, handle or `as_address`; a handle used on another table. | `ASL0099 address-from-integer` |
| A table entry or an `addr_table` used as a value (`let p = tables.slabs[i]`, passed, returned or compared). | existing `ASL0033 type-mismatch` |
| `view<U>(place)` where `U` does not fit inside the pointee at that place or is not aligned to its layout. | existing `ASL0033 type-mismatch` |
| `address_of(x)` where `x` is not a place reached through a table entry. | existing `ASL0039 not-borrowable` |
| An atomic on a place reached through a table. Today the typecheck accepts atomics only on storage buffers or workgroup variables (`Typecheck.cpp:1401-1404`, quoted in 8.9); B8 extends that rule to places reached through a writable table. | accepted; through a read-only table: `ASL0098` |
| Two `&mut` borrows, or a `&mut` and a `&` borrow, rooted at a table, when a table index step is the only difference (12.5). | existing borrow conflict code (section 4), both places |

Proposed codes, after ASL0095 (11.8). Owner call 23 of 11.14 applies unchanged: the numbers stay dense only if B5, B2, B3 and W11.6 land first.

| Code | Key | Summary | Severity |
|---|---|---|---|
| ASL0096 | `invalid-pointee` | table pointee not sized plain data, 2 GiB or larger, or a bad `N` | error |
| ASL0097 | `table-placement` | `addr_table` outside a block member, or a push-block table with a dynamic index | error |
| ASL0098 | `write-through-read-table` | write, atomic or `&mut` through a read-only table | error (conditional, see above) |
| ASL0099 | `address-from-integer` | handle or address built from an integer | error |

All four are Build tier: they guard valid SPIR-V (ASL0096, ASL0097) or the type rules (ASL0098, ASL0099).

### 12.4 IR representation

- **Types**: `TypeKind::eAddrTable` (element, count) and `TypeKind::eHandle` (table id) are author-visible. `TypeKind::ePointer` (pointee, access) is **internal**: it is built only by the lowering of a table access, has size 8, and has no ASL spelling. It never appears in a block layout, a function signature or an `OpVariable`. Interned like every other type; part of the content hash.
- **Expressions**: `view` and `address_of` are builtins, not new expression kinds. A place reached through a table is the existing `eIndex` or `eField` chain whose base is a table-typed field; the typechecker marks the table step, as it marks a B5 indexed root.
- **Interface**: `InterfaceDesc` per entry point lists, per table the entry point uses, (block id, member path, `T`, access). The render graph needs it for 12.8. The table is the reached set of the entry point.
- **Layout**: a table is `N` `u64` entries in std430, 8 bytes each, placed like a `u64` array; a handle is a 4-byte field. Generations are not in the block (12.9). The block layout is identical in the Dev and Build tiers.
- **Reference lowering** (7.3): a reference rooted at a table is passed as the table root plus the path's dynamic indices, like a global root. Every access rebuilds the address from the root, so a write is visible at once through any other access.

### 12.5 Aliasing and region borrows

- **Borrows rooted at tables.** Section 4's disjointness by construction applies within one root. A table index step never proves disjointness: `t[i]` and `t[j]` may hold the same address, and two tables may hold addresses into one buffer. Borrows through table entries where at least one side writes are rejected unless the places differ by field path below the same entry expression, naming both places. Two reads never conflict (section 4). This is owner call 4, simplified for C: there are no pointer variables or parameters to decorate.
- **Table against binding.** A borrow reached through a table and one rooted at a binding are disjoint by contract: memory reached through a table is never also bound as a storage or uniform binding of the same pipeline when either side writes it. The render graph checks the contract from the declaration of 12.8.
- **Decorations.** The internal `ePointer` is never in an `OpVariable`, so no `AliasedPointer`, `RestrictPointer`, `Aliased` or `Restrict` decoration is emitted. Accesses are access chains on a converted value with `Aligned`. Whether a driver profits from a `Restrict`-like fact here is open check 12.15, measured in W11.7.
- **Downgrades** (7.3) apply to table roots only under the same proof: no write through any table in the module.

### 12.6 Uniformity and `NonUniform`

- **Table loads** follow 8.5 as a B5-shaped indexed root: the entry is uniform when the index is uniform. A table in a uniform block is uniform by 8.10 #7's rule for that block; a storage table at a uniform index likewise. A read below an entry is uniform when the entry and every index are uniform and the module writes nothing through any table. A write may hit the same memory; other dispatches cannot race, because the reached-set declaration of 12.8 puts barriers between them.
- **`NonUniform`** (call 5): none on reached memory, pending open check 12.15. VUID-RuntimeSpirv-None-10148 and subgroupSize-10149 ask for `NonUniform` on "the operand resource (e.g. pointer or sampled image operand)" when "the resource through which memory is accessed is not uniform". For a table access the resource is the block that holds the table, not the address (10148 and 10149 name the resource, and the resource is the block; docs.vulkan.org/spec/latest/appendices/spirvenv.html). So a divergent index into a uniform or storage table needs no marking, and a table index never needs one. Whether the rule reaches the memory behind a loaded address is open check 12.15; if it does, the fallback is `nonuniform` written by the author on the index and checked with ASL0077 and ASL0080, as in 8.6.
- **Push-block tables** need `N = 1` or a constant index (04745; `maintenance12` lifts it). `N = 1` in a push block is the per-pass base address: the descriptor-heap specification recommends "a device address stored in push data".
- **Dev perf hint** (Proposal): a divergent index into a uniform-block table gets a hint, because it serialises the load.
- A B5 descriptor index read through a table follows the rules above; where it is lane-dependent it needs `nonuniform` as any other (8.6).

### 12.7 Lowering to SPIR-V

**Module**: when the feature walk finds a table, `OpMemoryModel PhysicalStorageBuffer64 GLSL450` replaces `Logical GLSL450` (`SpirvEmitter.cpp:76`) and `PhysicalStorageBufferAddresses` is declared. A module without tables stays `Logical`. The GLSL450 memory model stays: ASL has no coherent or volatile access, and atomics keep device scope, relaxed (`SpirvFunctions.cpp:401-402`), as for storage buffers.

**Table block member**: `N` `u64` entries in std430, loaded with `NonWritable` (a writer table drops it, 12.2). The entry is converted by an internal `OpConvertUToPtr` to `OpTypePointer PhysicalStorageBuffer <T laid out>`; the pointee gets its `Offset` and `ArrayStride` decorations from the layout pass (7.5), also when the table sits in a std140 uniform block. There is no generated `Block` wrapper: a `Block` is required only for a runtime array (04680), which B8 excludes (B8-2). `Int64` is already emitted (`SpirvTypes.cpp:195`).

**Access** `tables.slabs[page >> 11u][page & 2047u].words[word]`:

```
%e   = OpLoad %u64 %slabEntryPtr                         ; table entry, NonWritable block
%s   = OpConvertUToPtr %ptrPsbSlab %e
%w   = OpAccessChain %ptrPsbU32 %s %pageIdx %c1 %word
%v   = OpLoad %u32 %w Aligned 4
```

- **`Aligned`** on every `OpLoad` and `OpStore` through a physical pointer: the std430 base alignment of the loaded or stored type. A `view<U>` load uses the alignment of `U`. Member offsets and array strides are multiples of it, so the place is as aligned as its own type whenever the entry is aligned to its pointee (the host contract of 12.9). This meets 06314. Matrices in a pointee are column-major only (04709 then never applies).
- **Safety in the Build tier** (B8-5). Freed entries hold a **sink address**: a zeroed buffer of at least `sizeof(T)`, not null. A table has `N` entries, a power of two (12.3); unused entries hold the sink address, and the lowering masks every table index and handle index with `N - 1`: one `AND`, no branch, no generation load. A dynamic index into a sized pointee array is masked (power-of-two size, one `AND`) or clamped with `umin` (otherwise); the mask or clamp is removed where W11.6 proves the range (B8-5; estimate, measured in M4). A stale or out-of-range index reads the sink or a valid entry, never an unmapped address.
- **Dev tier** (B8-3, ruled C for now). Adds checks: entry equal to the sink (freed, reported as "freed"), index against the declared bound `N`, alignment of the entry, and, for a `handle<tbl>`, the generation from the side buffer of 12.9. On failure the load gives zero and a fault word with the access's source id goes to a debug buffer owned by the render graph (S14). Section 7.4 makes the tier a compile option and Dev already emits different SPIR-V, so a Dev-only check adds no cache-key dimension beyond what 7.4 needs. The variant key of section 2 does not list the tier; that is an existing gap, and the key must include the tier for that reason.
- **Fault writes from the vertex stage** need `vertexPipelineStoresAndAtomics`, which is not in ADR-0015 (the feature's text names vertex, tessellation and geometry stages; see open check 12.15). The feature is enabled for Dev only, or vertex stages zero the load without a fault write.
- **Handles**. A handle packs `ceil(log2 N)` index bits and the remaining bits of the `u32` as generation: a table of 256 entries has 8 index bits and 24 generation bits. `N` is a power of two, which fixes the format; growth means a new table type and re-issued handles, so tables are sized generously (storage tables especially). The Build tier takes the index with the `AND` and loads no generation.
- **Atomics** take the access chain into the pointee as their pointer operand, with the existing scope and semantics.

**Capabilities and features** come from the feature walk (7.5), never from the author: `PhysicalStorageBufferAddresses` on any table. 8- and 16-bit members of a pointee need the same storage capabilities as in a storage block. A uniform-block table enables `uniformBufferStandardLayout` with the first uniform table (ruling 24; a required feature of Vulkan 1.2, 12.15), because the 8-byte entry stride is std430 and std140 would pad each entry to 16 bytes, and is capped by `maxUniformBufferRange` (minimum 16 KiB, so 2048 entries) and by the 4 KiB cap of `bindUniformData` ([queue lanes and host access](../render-graph-gpu-driven/queue-lanes-host-access-design.md), line 47). `PhysicalStorageBuffer64` appears only in modules that use it.

**`spirv-val`** checks the layout and the `Aligned` presence (04708); it cannot check runtime alignment (06315) or validity of an address. **`spirv-opt`** runs on the Build tier (7.7); the Compile test checks that `Aligned` and the masks survive it.

### 12.8 Seam to the render graph

Buffers reached through addresses are invisible to the graph's access tracking: compile step 9 derives barriers "per resource use: stage and access masks from the pass kind and the interface entry" ([render graph v2, section 6](../render-graph-gpu-driven/render-graph-v2-design.md#6-compile)), and an address is not an interface entry. Without a declaration a write through a table in one pass and a read in the next have no barrier, and a buffer only an address reaches has no recorded lifetime.

What a pass must declare: every buffer its effect may reach through tables, with read or read-write access, as a **resource set** ([4a](../render-graph-gpu-driven/render-graph-v2-design.md#4a-vocabulary-additions-from-the-review-2026-11-25-proposal): "An imported, externally owned set (all BLASes, a bindless table) with one access declaration for the whole set"). ASL supplies the check input: the per-table `InterfaceDesc` entries of 12.4. A pass whose effect reaches tables but declares no reached set, or declares read where the shader writes, fails the contract check (W11.4) naming the pass and the entry point. The same declaration lets the graph check the binding contract of 12.5.

- **Table as an interface entry.** The table block is an entry in both the writer and the reader, so ordinary barriers order them. The reader's reached set is the union of the sets its tables name.
- **Writer tables are transient** (B8-4). The graph owns a writer table as a transient resource with aliased memory, rebuilt in full each run, readable only within the graph that built it. No extra barrier beyond the ordinary one.
- **Debug buffer.** The graph provides the per-pass fault buffer of 12.7 in the Dev tier (S14).

Owner of the mechanism: render graph v2 (S14), as resource sets of 4a. This section does not design it. **Gate**: resource sets are a (Proposal) and not built. The first B8 consumer needs S14 resource sets; the chunk that builds them is not named (W15.1 or the geometry-pool G4 execute chunk must name it).

### 12.9 Host side and device features

- **Feature**: `bufferDeviceAddress` is enabled by the change that adds its first user and test (ruling 24). Two candidates: the acceleration-structure resource kind (pipeline kinds, section 11, reviewer call: enabled together with `accelerationStructure`) and B8's first consumer (12.11). Whichever lands first enables it; the minimum-spec startup check already rejects a device without it. On master `Device.cpp` enables no `Vulkan12Features` bit beyond `shaderInt8`, `separateDepthStencilLayouts` and `timelineSemaphore` (`Device.cpp:277-280`); `shaderInt64` is on where supported through the core 1.0 set (`Device.cpp:253`, `:258`). Other gates follow the same ruling: `uniformBufferStandardLayout` with the first uniform table, `vertexPipelineStoresAndAtomics` with the first Dev vertex fault write.
- **Buffers**: a buffer a shader reaches through an address is created with `VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT` (11819). Only those buffers get the bit. One **sink buffer** (zeroed, at least the largest `sizeof(T)` of any table, suitably aligned) exists per device.
- **Memory**: memory bound to such a buffer is allocated with `VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT`. (Proposal) Once the feature is on, the allocator sets the bit on every buffer memory allocation, as the specification's note allows, so pooled memory blocks shared by several buffers never need a second pool; textures keep their allocations as they are.
- **Typed host tables**: the C++ side writes entries only through a typed table wrapper (an `AddressTable<T, N>`-like type holding `VkDeviceAddress` values; name and bundle are the builder's), which asserts the alignment of 12.7 and is never built from a raw integer. The wrapper also asserts that the buffer behind the address covers the whole pointee (`offset + sizeof(T) <= buffer size`); without it the bound of B8-2 is not real. The host struct that mirrors a pointee or a table is checked against the layout pass's offsets, as today's block mirrors are.
- **Generations** (Proposal). Generations are host-only and live in an S14 Dev-only side buffer keyed (table id, index), so the table block layout is identical in both tiers.
  - **Trigger.** A generation is bumped only when a freed index is reused for a new allocation, and the host bumps it on the write that publishes the new entry. A content change, a re-stream or a rebinding of the same buffer does not bump.
  - **Free.** Free writes the sink address into the entry in the next upload. The index is not returned to the free list at once: its release is deferred to the `RetireQueue` ([frame safety design](../engine-loop/frame-safety-design.md), ~:53 tag rule, ~:63-71 `defer` and `extract`), which runs it only when its tag is complete. The free list is FIFO, which stretches generation wrap.
  - **Order.** The table write for a free is queued before `defer()`, and the frame begin and end guard (~:71) covers the window.
  - **Queues**. Retire is graphics-queue only (frame safety ~:53, ~:65). Index release and buffer destruction use the per-queue tag of frame safety 5.3 (Proposal, not built). Until it is built, the contract check rejects table use on non-graphics lanes.
  - **What this is.** Generations are a Dev diagnostic for handles that outlive a free inside GPU data. Correctness rests on retire plus the sink.
  - **Gap.** A stale S18 page id after eviction is invisible to table generations (the id is a computed `u32`, not a handle); W18.7 owns a page-level check.
- **Capture and replay**: the engine does not enable `bufferDeviceAddressCaptureReplay` and sets no capture-replay flag. A capture tool does that itself (Vulkan sample: "Applications do not have to do anything here"; the *Resources* chapter note: a tool "will add the `VK_BUFFER_CREATE_DEVICE_ADDRESS_CAPTURE_REPLAY_BIT` flag to all buffers that use `VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT`"). Where the driver lacks the feature, the sample warns that "tools like RenderDoc will mask out the `bufferDeviceAddress` feature", so under such a tool the engine's startup check rejects the device. Owner call 7.

### 12.10 Owner calls

Owner rulings of 2026-12-17. All are "for now" (provisional) and can be reopened with a consumer as justification. Alternatives considered are listed in each entry.

1. **Call 1: surface. Ruled C (v3): address tables.** `addr_table<T, N>` is a block member; shaders hold `u32` indices or typed per-table `handle<tbl>` values; no pointer values, locals or parameters; `ePointer` stays internal. Geometry-pool ruling 10.2 is unchanged: one descriptor, `u64` entries, no descriptor per slab. Why: a shader that never holds an address cannot forge, copy or leak one; the table is exactly the reached set the graph needs; the compiler needs none of the pointer aliasing analysis. Alternatives: A (author pointers), B (field-only `ref<T>`), D (descriptor-shaped binding lowered to addresses).

   | | A: `ptr<T>` and `ptr_mut<T>` values | B: `ref<T>` as block or pointee field only | C: address table (ruled) | D: `T[N]` binding, lowered to addresses |
   |---|---|---|---|---|
   | Covers | G4, W15.1 records, B3 through `u64`, DGC through `u64(p)`, linked structures | G4, W15.1 records (8-byte refs), linked structures through fields; DGC needs `address_of` | G4 exactly; W15.1 through handles; B3 as a table of structures; DGC and TLAS through `address_of` | G4 only; fails only for typed handles (it has none); a GPU pass cannot publish addresses |
   | Cost | G4: one table load, a 64-bit add, one global load; W15.1 8-byte field, no hop | as A | G4 same code; W15.1 4-byte field plus one dependent, mostly uniform table load per hop (estimate, measured in W15.2) | as C, descriptor limits apply |
   | Stability | a wild or stale address is a device loss; addresses copy into GPU data | addresses only in typed fields | the shader holds no address; sink, mask, generation in Dev | as C |
   | Compiler | all of the pointer aliasing and uniformity work (roots by expression, `AliasedPointer` and `Restrict` on variables and parameters, forward pointers) | no pointer variables or parameters; roots are place paths | `table[h]` is a B5-shaped indexed root; 8.5 unchanged; 7.3 global-root lowering | a layout pass only |
   | Precedent | Slang `Ptr<T>`; HLSL `vk::BufferPointer` (allows `u64` construction, forbids `==`) | GLSL `buffer_reference` (looser) | none for addresses; Slang `DescriptorHandle<T>` for descriptors; `vk_lod_clusters` per-group address table | WGSL has no device addresses (gpuweb 4168, post-V1) |

   Upgrade paths (Proposal): B's field `ref<T>` if W15.2 finds the hop costly; A, author-facing, only for a consumer that chases pointers through locals.
2. **B8-1: wide loads. Ruled B: typed `view<U>(place)`.** Reads a multi-word `U` inside a pointee as one wide load. Why: it needs no pointer, stays typed, and the compiler can prove alignment. Measured in M4 against plain `u32` words (estimate, measured in M4). Alternatives: A (plain `u32` words only; several loads), C (a wide pointer cast; needs author pointers).
3. **B8-2: pointee sizes. Ruled B for now: sized pointees only.** `span<T>` (address and count) later, if a consumer (W15.1) needs variable-size pointees. Why: the first consumer has a fixed slab size (geometry pool 10.1), the bound is free at run time, and W11.6 gets its declared bound (7.10). Alternatives: A (runtime arrays, no bound anywhere), C (`span<T>` now, 8 more bytes per entry).
4. **B8-3: checks. Ruled C for now: Dev checks plus the Build sink and mask.** Dev checks null (the sink), index against the declared bound, alignment, and the generation of a handle; on failure the load gives zero and a fault word goes to a debug buffer owned by the render graph (S14). Cost: a compare and a branch per access, Dev only (estimate, measured in the B8 execute chunk; no work-chunk id yet, W11.5 names it). Why: an address fault is a device loss with no location; in Dev it becomes a logged source line and Build stays one `AND`. Alternatives: A (nothing at run time; no location), B (Dev check without handle generations), every-tier checks (a Build-tier cost).
5. **Call 2: the integer escape. Ruled for now: no integer to address, ever.** `address_of(place)` is read-only and gives `as_address` (`u64`) for fixed-function consumers only: TLAS `accelerationStructureReference` and DGC. Why: no consumer needs to forge an address; arithmetic bugs cannot become wild pointers. Alternatives: both directions (any integer becomes an address), neither (no way to write TLAS or DGC data).
6. **Call 4: aliasing. Ruled for now: the rule of 12.5, simplified for C.** No pointer variables or parameters; a table index step never proves disjointness; tables against bindings are disjoint by a contract the render graph checks. Why: sound under the contract and no decoration to get wrong. Alternatives: `Aliased` on everything (slower), author-written `restrict` (an unchecked promise; after W11.7 measures).
7. **Call 5: `NonUniform`. Ruled for now: none on reached memory, pending open check 12.15.** A table index never needs a marking. Why: no driver loop is paid for a rule that, by the VUID wording, names the block and not the address. Alternatives: the author marks `nonuniform` on the index (the fallback if the check fails), the emitter decorates every access (over-decorates).
8. **Call 7: capture tools. Ruled for now: the engine does nothing** (12.9) and records which minimum-spec drivers report `bufferDeviceAddressCaptureReplay` (open check). Why: tools handle it where the driver can, and a player's device never needs it. Alternatives: require the feature (narrows adoption), a descriptor-array fallback (contradicts 10.2).
9. **B8-4: writer tables. Ruled A: frame-transient.** A writer table is rebuilt in full each run, read only within the graph that built it, indexed by `u32`, with no handles or generations; `address_of` sources are persistent imports only. Covers TLAS instances, CLAS and DGC; for a TLAS and for DGC the "table" is the instance buffer or the command stream itself. Cost: 8 bytes per entry the pass writes anyway, transient aliased memory, no extra barrier (estimate, measured in W19.4, W20.1 and the DGC execute chunk). Why: no stale address can survive a frame, so no generation protocol or deferred-free chain reaches GPU-written data. Alternatives: persistent writer tables (a buffer reachable through a writer table is freed only after the writer re-runs; handles and generations needed), no writer tables (no GPU-built TLAS).
10. **B8-5: indices into sized pointees. Ruled A: lowering masks or clamps.** The Build lowering masks (power-of-two size, one `AND`) or `umin`-clamps (otherwise) dynamic indices into sized pointee arrays; removed where W11.6 proves the range (estimate, measured in M4). Why: it keeps Build memory safe at one instruction. Alternatives: no clamp (an out-of-range index reads past the pointee), a Dev-only check (Build unsafe).

### 12.11 Seams to consumers

Named only; each consumer designs its side.

1. **Geometry-pool slab table** (first consumer). Chunk G4 of the [geometry pool design](../render-graph-gpu-driven/geometry-pool-addressing-design.md#7-migration-work-chunks-one-plan-each) follows the S18 schedule and names no work chunk. The earliest S18 chunk that reads pages is W18.2 (stage 1 meshlets in the page format of W18.1); the hardware path of W18.6 starts as vertex pulling. The table is `addr_table<GeometryPage[2048], 64>` indexed by `u32` (12.2). Streaming is a host free-list pop plus a host page-table write; shrink is a host patch; culling writes only the last-used `u32` per page (geometry pool :81, :101, :102). (Proposal) B8 is implemented in a small execute chunk of its own, run before the first of W15.2 (if W15.1 uses tables) and W18.2, as W11.5's output rule allows. M4 runs in G4; if it misses its 2 % target, the owner revisits 10.2, and this section stays as the language design.
2. **W15.1 GPU tables** (designed next). W15.1 declares: which tables it uses and their pointee types and sizes (sized, B8-2, or a need for `span<T>`); which passes write tables (frame-transient, B8-4) and which only read; the reached sets per pass (12.8); whether it is the first user that enables `bufferDeviceAddress` (12.9). Its world-anchored caches ([large world design 9.2](../render-graph-gpu-driven/large-world-design.md)) are tables with handles or plain bindings by W15.1's choice; B8 adds no constraint. A GPU-side allocation that publishes persistent addresses needs option B of call 1.
3. **B3 acceleration structures.** `OpConvertUToAccelerationStructureKHR` (10.13) is not exposed to authors. `address_of(place)` gives an `as_address`, which fills `accelerationStructureReference` of a TLAS instance (the instance buffer is the writer table of B8-4). A shader that picks a structure from a table would use a table of structures; none does yet. This replaces the typed field `as_address` and the builtin `acceleration_structure(a: as_address)` of the earlier draft; 10.13 stays accepted and its B8 hook is amended by this item.
4. **DGC** (deferred, pipeline kinds ruling 18). The command stream is the writer table; addresses inside it come from `address_of` of persistent imports. Sequence-count and preprocess addresses are host-side `VkDeviceAddress` values.
5. **RT hit data.** Hit attribute fetch is index-based (`instance_custom_index`, `geometry_index`, `primitive_index`, accel-lang-design :766), so it needs no table. The SBT is deferred to W12.4 (pipeline kinds :53).

### 12.12 Tests

**Lang** (`Engine.Accel.Lang.Test`, a new `IrAddrTableTest.cpp`; a new file needs a CMake reconfigure):

- Parser: `addr_table<T, N>` in block members of every allowed block; `handle<tbl>` in fields and parameters; `view<U>(place)` and `address_of(place)`.
- Typecheck: each ASL0096 case (`bool`, texture, region, `ray_query`, runtime array, a 2 GiB array, `N` not a power of two, a table as pointee); each ASL0097 case (local, parameter, stage output, forward binding, spec constant, push table with a dynamic index); ASL0098 (or the reused code) for a store, an atomic and a `&mut` borrow through a read-only table; ASL0099 for a handle or address from `u32` or `u64`, `bitcast`, and a handle on another table; a table entry used as a value is ASL0033; `view<U>` outside the pointee is ASL0033; `address_of(binding)` is ASL0039.
- Borrows: `f(&mut t[i].x, &t[j].x)` rejected naming both; `f(&mut t[i].a, &t[i].b)` accepted; a table root against a binding root accepted.
- References (`IrReferenceTest`): a helper taking a reference rooted at a table gets the table root and the dynamic indices as value parameters.
- Uniformity (`IrUniformityTest`): an entry at a uniform index is uniform; a read below it is uniform with no table write in the module and lane-dependent with one; a lane-dependent index is lane-dependent; a divergent index into a uniform table needs no `nonuniform` (12.6).
- SPIR-V emit (`IrSpirvEmitTest`): addressing model `PhysicalStorageBuffer64` only in modules with tables; `PhysicalStorageBufferAddresses`; the entry load is `NonWritable`; `OpConvertUToPtr` only on entries; `Aligned` with the std430 value of 12.7 on every load and store through a physical pointer (scalar 4, `f32vec3` 16, `u64` 8, a struct, a `view<f32vec4>` 16); `Offset` and `ArrayStride` on pointees; no wrapper `Block` struct; no `OpVariable` of `PhysicalStorageBuffer` class; the `AND` mask on every table index in the Build tier and the Dev checks and fault write in the Dev tier; `umin` on a non-power-of-two array; an atomic through a writable table; `spirv-val` passes on every case.
- Golden diagnostics and `CodesTest`: the four codes, keys and wording.

**Compile** (`Engine.Accel.Compile.Test`): one compute fixture reading through a slab table and writing through an atomic on a writer table, through `IrSpirvGate` in both tiers. The Build-tier module after `spirv-opt` keeps `Aligned` and the masks and passes `spirv-val`; the `InterfaceDesc` carries one (block id, member path, `T`, access) per table.

**GPU** (`Engine.Graphics.Gpu.Test`, function tier, against pre-computed values):

- Test: a buffer with `VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT` holding four `f32vec4` values `c[k] = (k / 4, 1 - k / 4, 0.25, 1)`, exact in f32. Its address goes into entry 1 of a two-entry `addr_table<f32vec4[4], 2>`, in a push block with a constant index (a second case uses a storage-block table). The fragment function writes `t[1][(x ^ y) & 3u]`. Expected raster `c[(x ^ y) & 3]`, absolute epsilon 0.
- Free case: the host writes the sink address into the entry. Build tier: expected raster is the sink contents (zero), no fault. Dev tier: expected raster zero and one fault word.
- What master can run: none of it. The function tier binds no descriptors (8.9), `Device.cpp` does not enable `bufferDeviceAddress`, and whether the function tier passes push constants is not checked. The test is written and skipped with that reason until the B8 execute chunk adds the feature, the buffer usage, the allocate flag and push constants to the harness.
- What needs the owner's hardware: the positive test passes on any minimum-spec GPU. A wild address gives no reliable symptom, so no negative GPU test beyond the sink case is planned.

### 12.13 Builder's calls

- The type kind names (`eAddrTable`, `eHandle`, `ePointer`) and how the access flag is stored.
- Whether ASL0098 is new or an existing read-only denial code is reused (12.3).
- The spelling of `handle<tbl>` (member path or table-type name) and of the `address_of` result type.
- Whether `address_of` accepts a place in a bound persistent import as well as one reached through a table (12.2 allows tables only).
- The name and bundle of the host-side typed table wrapper and the sink buffer owner (12.9).
- Where the feature walk adds the addressing model and capability, and how emit tests assert them (7.11).
- How the typechecker marks the table step in the IR (12.4).
- How the parser tells `view<U>(...)` from a comparison on a binding named `view` (one exists, 12.15), as for `bitcast<T>`.
- The order of the plan tasks.

### 12.14 Left for later

- `span<T>` (address and count) and runtime-array pointees: B8-2, when a consumer needs them. Growable W15.1 tables need it or a new table type.
- A field `ref<T>` (option B of call 1): if W15.2 finds the table hop costly.
- **Author-facing pointers (option A)**, only for a consumer that chases pointers through locals. It would bring `ptr<T>`, `ptr_mut<T>`, `ptr_of`, `is_null` and `u64(p)`, and the pointer aliasing and uniformity rules the first draft had. Spec facts kept from the first draft: an `OpVariable` that holds a physical pointer carries exactly one of `AliasedPointer` and `RestrictPointer`, and an `OpFunctionParameter` of physical pointer type exactly one of `Aliased` and `Restrict` (extension, 2.16.1; 2.18.2); `OpPtrEqual`, `OpPtrNotEqual` and `OpPtrDiff` must not take physical pointers and `OpConstantNull` must not produce one (2.16.1), so `==` lowers through `OpConvertPtrToU`; stage `Input` and `Output` variables must not contain physical pointers (VUID-StandaloneSpirv-Input-09557); `OpTypeForwardPointer` for recursive pointees (VUID-StandaloneSpirv-OpTypeForwardPointer-04711); VUID-StandaloneSpirv-Base-07650.
- A conversion from an integer to an address: never (call 2), unless a consumer justifies it.
- Persistent writer tables with handles and generations (B8-4, alternative).
- 64-bit atomics through tables or bindings (`shaderBufferInt64Atomics`, ADR-0015): ASL's atomics are 32-bit only (`Builtin.hpp:193-208`); that is its own item with its consumer (Q15.3, S18), not B8.
- Coherent or volatile access and the Vulkan memory model: no consumer.
- Author-written `restrict` (call 4): after W11.7 measures.
- `NonUniform` marking on table indices: only if open check 12.15 fails (call 5).
- 64-bit indexing (`VK_EXT_shader_64bit_indexing`): pointees stay below 2 GiB (12.3).
- A lowering of tables to `VK_EXT_descriptor_heap` (basis): when it is on the minimum spec.

### 12.15 Open checks

Unverified:

- Whether VUID-RuntimeSpirv-None-10148 and subgroupSize-10149 cover accesses through physical pointers ("accesses memory through any resource"). Call 5 rests on reading them as naming the block. A Khronos issue search, or glslang's behaviour for `buffer_reference` without `nonuniformEXT`, settles it.
- Closed: `uniformBufferStandardLayout` is a required feature of Vulkan 1.2. Read 2026-12-17 in the registry source (KhronosGroup/Vulkan-Docs, `main`): the *Feature Requirements* section of `chapters/features.adoc` is generated (`include::{generated}/featurerequirements.adoc[]`) from `xml/vk.xml`, whose `VK_VERSION_1_2` entry has `<require comment="Feature requirements">` listing `<feature name="uniformBufferStandardLayout" struct="VkPhysicalDeviceVulkan12Features" />`. The rendered list ("If Vulkan 1.2 is supported, the following features must be supported") was not read; the HTML page exceeds the fetch limit. Ruling 24 still applies: it is enabled with the first uniform table (12.7).
- **Mesh and task stages and `vertexPipelineStoresAndAtomics`: partly verified.** Read 2026-12-17 at https://docs.vulkan.org/spec/latest/chapters/features.html: the feature governs whether storage buffers and images support "stores and atomic operations in the vertex, tessellation, and geometry shader stages", and without it variables "used by these stages in shader modules must be decorated with the NonWritable decoration". Mesh and task stages are not named in that description, so the feature does not appear to gate them. Not checked: stage-specific VUIDs in the `VK_EXT_mesh_shader` chapter. Until checked, Dev fault writes in mesh and task stages are treated as allowed.
- What drivers assume about aliasing for the access chains of 12.5 without a `Restrict` fact; W11.7's ISA statistics show whether it matters.
- That `robustBufferAccess` does not cover physical pointers (12.1; the Vulkan section *Robust Buffer Access* was not read).
- Whether uniform-block tables load faster than storage-block tables on NV and AMD (M4, W11.7 ISA); and whether `vk_lod_clusters`-style scattered addresses are host-computed.
- The cost of the RT hop (W19.4, W20.1) and of the table hop (W15.2).
- Descriptor heap support on AMD on Windows (basis).
- Whether RenderDoc and Nsight Graphics capture buffer device addresses on the minimum-spec drivers, and which of them report `bufferDeviceAddressCaptureReplay` (call 7). Nsight's requirement is from knowledge, not verified.
- Whether the GPU function tier can pass push constants (12.12).
- Which chunk executes G4 (12.11 item 1); the S18 schedule names none.
- Which chunk builds S14 resource sets (12.8 gate): not named; W15.1 or the geometry-pool G4 execute chunk must name it.
- Geometry-pool M4 compares page addressing with a direct storage buffer, not addresses with buffer-descriptor arrays, so it does not test ruling 10.2 itself. Flagged to the owner; ruling unchanged.
- Closed: `bufferDeviceAddress` is a required feature of Vulkan 1.3. Read 2026-12-17 at https://registry.khronos.org/vulkan/specs/latest/html/vkspec.html, Features chapter, Feature Requirements: "If Vulkan 1.3 is supported, the following features must be supported: ... inlineUniformBlock, bufferDeviceAddress, ...".
- Closed: whether a pointee needs a `Block` wrapper. No: a `Block` is required only for a runtime array (04680), which B8 excludes (12.7).
- Closed: name collisions. Checked 2026-12-17 against the 34 `.asl` files under `assets/shader/**` (working tree; not tracked at `18ae70934`), `Engine.Accel.Lang`, `Engine.Accel.Lang.Test` and `Engine.Accel.Compile.Test` at `18ae70934`: `addr_table`, `address_of`, `as_address` and `handle` occur nowhere as ASL identifiers or builtin names. `view` is a block name (`shadow/shadowDir.vs.asl:1`, used as `view.cascadeViewProj`) and a `f32mat4` field of the camera blocks (`brdf.vs.asl`, `lighting.brdf.asl`, `sky.vs.asl`, `spec/defined.*.asl`, `IrSpirvGateTest.cpp:57`, `:96`). Both stay valid: builtin functions resolve only in call position (`Parser.Body.cpp:772`), and `Builtin.hpp` has no `view` or `handle`. A user `fn view` would be shadowed by the builtin (none exists). The parser must tell `view<U>(...)` from a comparison on a binding named `view`, as for `bitcast<T>` (12.13).

## 13. W11.5 B11: texel fetch at an explicit level

Work chunk [W11.5](work.md) item B11, first consumer W15.16 (`cull::instances` and `cull::retest`, the HZB 4-tap test of [GPU-driven design 18.7](../render-graph-gpu-driven/gpu-driven-design.md#187-two-phase-hzb-and-its-build-proposal-owner-call-oc13)); execute chunk W11.10. Written 2026-12-20. **Status**: proposed, not accepted; the owner calls in 13.7 have defaults. This section adds to sections 1 to 12 and changes none of them. B11 gates nothing: W15.16 reads with four `sample_lod` calls until it lands (18.7, ruled shape), and then switches the read only.

Primary sources: SPIR-V specification (unified), 3.2.13 *Image Operands* (`Lod` row) and 3.2.30 *Capability* (`ImageGatherBiasLodAMD`), read 2026-12-20; the *Image Instructions* section (`OpImageFetch`, `OpImageGather`) was not read (fetch truncated); Vulkan specification, chapter *Features* (`robustImageAccess`, a `VkPhysicalDeviceVulkan13Features` member); the robustness text was not read. Engine facts from `master` at `f8d33885e`.

### 13.1 What the specs require

- `OpImageFetch` reads one texel of an image whose *Sampled* operand is 1, at an integer coordinate, without a sampler and without filtering; *Dim* must not be `Cube` (from knowledge, not verified: the fetch of SPIRV.html section 3.3 was truncated). The level is the `Lod` image operand; read 2026-12-20 in 3.2.13 *Image Operands*, `Lod` row: "For fetch operations, it must be a 32-bit integer type scalar."
- Core `OpImageGather` takes no `Lod` operand; a gather at an explicit level needs `SPV_AMD_texture_gather_bias_lod` (capability `ImageGatherBiasLodAMD`, 3.2.30, read 2026-12-20; that core gather lacks `Lod` is from knowledge, not verified). A gather therefore cannot read the level the 4-tap test picks, so it does not serve the first consumer (13.7 call 2).
- A coordinate or level outside the image is not a defined read unless `robustImageAccess` or `robustImageAccess2` is enabled; with robustness the fetch returns zero (from knowledge and a secondary summary, not verified in the primary text; the engine enables neither feature explicitly). The engine's HZB math clamps every coordinate to the level (18.7, "Clamp the rectangle"), so B11 adds no clamp of its own (13.7 call 4).
- No capability beyond `Shader`; a 1D image keeps the `Sampled1D` capability its type already declares (`SpirvTypes.cpp`, `Impl::image`).

### 13.2 Surface

One builtin, no keyword, no new type:

```
texel_fetch(tex, size, s32) -> f32vec4      // texture, integer texel coordinate, mip level
```

```
@input (mode = bind, id = "hzb", class = texture) texture2d hzb;

fn farthest(t: s32vec2, level: s32) -> f32 {
    let a = texel_fetch(hzb, t, level).x;
    let b = texel_fetch(hzb, t + s32vec2(1, 0), level).x;
    let c = texel_fetch(hzb, t + s32vec2(0, 1), level).x;
    let d = texel_fetch(hzb, t + s32vec2(1, 1), level).x;
    return max(max(a, b), max(c, d));
}
```

- The coordinate uses the existing `size` family (`Builtin.hpp`, `parseBuiltinSigType`): `s32` for `texture1d`, `s32vec2` for `texture2d`, `s32vec3` for `texture3d` and `texture2darray` (layer in z). It is the same shape `texture_size` returns, so `texture_size(t, s, level) - s32vec2(1)` is the last texel of a level.
- The level is `s32`, the type `texture_size` takes for its level today.
- Takes no sampler. A texture binding is already a separate image with *Sampled* 1 (`Impl::image`, `sampledMode_`), so the fetch reads it directly and needs no `OpSampledImage`.
- An element of a B5 descriptor array is accepted as the texture, like for `sample` (8.4); a lane-dependent index needs `nonuniform`, and the `NonUniform` decoration goes on the loaded image operand as in 8.7.
- Valid in every stage: a fetch has no implicit derivatives, so the builtin row has `needsUniformControl = false`.

### 13.3 Type rules and errors

| Rule | Error |
|---|---|
| The texture is `texturecube`. | existing `ASL0035 no-matching-overload` |
| The coordinate is not the `size` shape of the texture (for example `f32vec2`, or `s32vec2` for a `texture3d`). No implicit conversion (7.2). | existing `ASL0035 no-matching-overload` |
| The level is not `s32` (a `u32` level needs `s32(level)`). | existing `ASL0035 no-matching-overload` |
| A storage image (`image2d<fmt>`) as the first argument. `image_load` reads storage images; it has no level. | existing `ASL0035 no-matching-overload` |

B11 adds no diagnostic code, so it takes no number from the ASL0077 to ASL0099 range that B5, B2, B3, W11.6 and B8 reserve.

### 13.4 IR and lowering

- **IR**: a builtin call row and a `BuiltinLowering::eTexelFetch` value in `Builtin.hpp`; no new expression kind. The `sampled` consistency check of the SPIR-V table (`Builtin.hpp`, the `static_assert` over `builtinFunctionSpirv`) holds unchanged: the signature is `(tex,size,`, not `(tex,smp,`, and the lowering is not in the sampled list.
- **Cube**: the `size` family resolves a cube to `s32vec2`, so the overload alone would accept a cube. The builtin row needs a dimension filter (Builder's call: a `tex` variant that excludes `eCube`, or a check in the typecheck's builtin match). Either way the error is ASL0035.
- **SPIR-V** (`SpirvFunctions.cpp`, beside `eTextureSize`):

```
%img = OpLoad %tex2d %hzb
%v   = OpImageFetch %v4float %img %coord Lod %level
```

- The result is `f32vec4`, as `sample` returns for every texture today (texture element types are `f32` only, `Parser.cpp:29-33`).
- **`spirv-opt`** keeps `OpImageFetch` (no generic pass rewrites a fetch into a sample); the Compile test checks it.

### 13.5 Uniformity

A fetch is a plain read: its result is uniform when the texture, the coordinate and the level are uniform. It is not a barrier or a derivative, so B11 adds nothing to the divergence checks of W11.4. Ruling 8.10 #7 and #8 decide the texture operand of an array element.

### 13.6 Tests

**Lang** (`Engine.Accel.Lang.Test`, existing builtin and emit test files):

- Typecheck: accepted for `texture1d` (`s32`), `texture2d` (`s32vec2`), `texture3d` and `texture2darray` (`s32vec3`); ASL0035 for `texturecube`, an `f32vec2` coordinate, a `u32` level, an `s32vec3` coordinate on a `texture2d`, and a storage image.
- Emit: `OpImageFetch` with the `Lod` mask and an `s32` level operand; no `OpSampledImage` and no sampler load in a module that only fetches; no capability beyond what the image type already declares; `spirv-val` passes. In a non-fragment stage (compute) the same.
- B5 interplay (once W11.9 lands): `texel_fetch(textures[nonuniform(i)], c, 0)` decorates the loaded image with `NonUniform`.

**Compile** (`Engine.Accel.Compile.Test`): a compute fixture that fetches through `IrSpirvGate` in both tiers; after the `spirv-opt` performance recipe `OpImageFetch` and its `Lod` operand remain and `spirv-val` passes.

**GPU** (`Engine.Graphics.Gpu.Test`, function tier, W11.10 done-when): an `R32_SFLOAT` image of an odd extent (for example 1917 x 1077) with its full mip chain, every texel of every level uploaded with its index in the whole mip chain (level offset plus `y * width(L) + x`): 1917 x 1077 is 2,064,609 texels at level 0 and below 2.76 M in the chain, so every value is a distinct integer exact in f32 (below 2^24, calc). A wrong level or a wrong texel reads another value. One draw per level writes `texel_fetch(img, pixel, level).x` into an `R32_SFLOAT` target of that level's size; absolute epsilon 0. Lavapipe-runnable.
- What master can run: the function tier binds no descriptors (8.9), so the test needs the function-tier sampled-texture binding that W11.9 adds for B5's GPU test (8.9). W11.10 runs after W11.9 or adds the single-texture binding itself (Builder's call).

### 13.7 Owner calls

1. **Name. Default: `texel_fetch`.** Why: it says what it reads (one texel, no filter) and stays apart from `image_load` (storage images). Alternatives: `fetch` (short, but a likely user name), `load_lod`, `sample_texel`.
2. **Gather. Default: not in B11.** Why: core `OpImageGather` has no `Lod` operand (13.1), so it cannot read the level the 4-tap test picks; the consumer needs four fetches. Alternatives: a `gather(tex, smp, coord, component)` at the implicit or base level as part of B11 (no consumer), a gather with level through `SPV_AMD_texture_gather_bias_lod` (one vendor, not in ADR-0015).
3. **Level type. Default: `s32`.** Why: `texture_size` takes `s32` today and SPIR-V needs an integer; one type for both reads keeps `texture_size(t, s, level)` and `texel_fetch(t, c, level)` written alike. Alternative: `u32` (cannot be negative, but every caller of `texture_size` converts).
4. **Out-of-range reads. Default: undefined, as the spec says; no clamp in the lowering, no Dev check.** Why: the only consumer clamps every coordinate to the level by construction (18.7), and a hidden clamp costs two `umin` per fetch. Alternatives: a Build-tier clamp to `[0, size(level) - 1]` (needs an `OpImageQuerySizeLod` per fetch or a passed size), a Dev-tier check with a fault word (needs the S14 debug buffer of 12.7).
5. **Cube images. Default: rejected (ASL0035).** Why: SPIR-V forbids `Cube` with `OpImageFetch`; a cube read at a face and texel needs a `texture2darray` view of the same image, which is the host's choice. Alternative: lower a cube fetch to a 2D-array fetch through a second view (needs a binding the author never declared).

### 13.8 Builder's calls

- How the cube exclusion is expressed (13.4).
- Whether W11.10 waits for W11.9's function-tier texture binding or adds a single-texture binding itself (13.6).
- Test file placement inside the existing Lang test files.

### 13.9 Left for later

- Gather (13.7 call 2), multisampled fetch (`Sample` operand; no multisampled texture type in ASL), fetch with `ConstOffset`, integer-typed textures (`utexture`, `itexture`): each with its first consumer.
- A storage-image read at a level: `OpImageRead` has no `Lod` operand in core SPIR-V; storage views of one level are the host's tool (18.7, views per dispatch).

### 13.10 Open checks

- Collision check, 2026-12-20: `texel_fetch` and `fetch` occur in no `.asl` file under `assets/shader/**`, in `Engine.Accel.Lang`, `Engine.Accel.Lang.Test` or `Engine.Accel.Compile.Test` at `f8d33885e`.
