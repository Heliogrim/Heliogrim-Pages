# ISA Measurement Loop (Exploration)

**Status**: exploration, phase 1 desk study, written 2026-12-15, phase 1 accepted (owner, 2026-12-16). Work chunk [W11.7](work.md). Nothing was downloaded, installed or run; every tool claim comes from the sources in section 7 and is marked "not verified" where no primary source was read. Context: [Accel Lang design](accel-lang-design.md) section 7.3 (reference downgrades, "each ships only after measurement shows gain, W11.7"), 7.7 (`spirv-opt` recipes) and section 11 (W11.6 value-range facts, "measure whether range facts enable optimisations"). Owner ruling 2026-11-17: the Build tier ships the `spirv-opt` performance recipe; any other list is judged by GPU run time and ISA statistics, not size or optimiser time.

## 1. Result in short

- **Hard rule**: no licensed or proprietary software in the build or CI. Only MIT, Apache-2.0 or comparable open source tools qualify for the repeatable loop. Proprietary tools (RGP, Nsight Graphics, Intel GPA) are allowed as manual, per-developer inspection tools only, never as a dependency, never redistributed or cached in CI artifacts.
- **Recommended loop**: in-engine `VK_KHR_pipeline_executable_properties` on the developer's own GPU (AMD, NVIDIA, Intel, all on Windows), driven by a test-style command that builds pipelines per recipe and dumps the statistics to CSV. It is vendor neutral, needs no extra tool, and measures the real driver compiler. Offline RGA is the optional AMD cross-check. Mesa (RADV, ANV, NVK) on Linux is the optional open-source cross-check and the only fully open ISA path.
- **Caveat**: statistic names are driver-defined strings, so the CSV needs a per-vendor name map (section 4.3).

## 1a. Owner ruling (2026-12-15)

Owner, 2026-12-15: measurement has three layers.

1. **Static gate**: `VK_KHR_pipeline_executable_properties` inside the engine, written to CSV. It is automatable.
2. **Time**: W26.4 timestamps per pass.
3. **Stall and latency-hiding analysis**: RGP or Nsight captures taken by hand and attached as evidence per Q62.1. Never part of CI.

The extension reports no wait times, clocks or latency hiding; layer 3 is the only layer that sees them.

Owner hardware is a single AMD RX 9070 XT (RDNA4) on Windows. This page was written against RDNA3 and Ada; the RDNA4 part is not in the tool survey of section 2.

The nine owner calls in section 5 stay open.

### Driver probe (2026-12-16)

Throwaway probe outside the repository: one compute pipeline (64-wide, ALU-heavy loop) and one graphics pipeline (full-screen vertex shader, 8-light GGX fragment shader), built from GLSL with `glslc -O` and created with `CAPTURE_STATISTICS` and `CAPTURE_INTERNAL_REPRESENTATIONS`. Engine shaders were not run through it.

Device: AMD Radeon RX 9070 XT (RDNA4), AMD proprietary driver 26.11.2 (LLPC), Vulkan 1.4.359, Windows 11.

- **Executables**: one per hardware stage, named `ShaderProperties.cs`, `.gs` (the vertex shader runs as the merged geometry stage), `.ps`.
- **Statistics, five per executable**: `numUsedVgprs`, `numUsedSgprs`, `ldsSizePerLocalWorkGroup`, `ldsUsageSizeInBytes`, `scratchMemUsageInBytes`. Compute: 71 VGPR, 5 SGPR, no scratch. Pixel: 20 VGPR, 38 SGPR.
- **Not reported**: instruction count, occupancy, spill count as such (scratch bytes stand in for spills).
- **Internal representations**: `ISA.<stage>` (text disassembly, one instruction per line with its encoding), `Intermediate.<stage>` (LLPC intermediate text, graphics only), `ELF.<stage>` (binary).
- **From the ISA text** (parsed by line pattern): compute 598 instructions (452 `v_`, 128 `s_`, 18 `buffer_`), 98 `s_delay_alu`, 16 `s_wait_loadcnt`; pixel 480 instructions, 43 `s_wait_alu`, 6 `s_wait_kmcnt`. These are counts of compiler-inserted waits, not wait time.

Consequences for the CSV (section 4):

- Occupancy is computed from the VGPR count and the wave size; the RDNA4 register-file table must come from AMD's ISA documentation (not verified).
- Instruction and wait counts come from an AMD-specific ISA text parser. NVIDIA exposes no disassembly through the extension, so its rows stay register-only (not verified; no NVIDIA hardware here).
- Wait time and latency hiding stay with layer 3 (RGP), as ruled.

## 2. Tool survey per vendor

Licence verdicts: **OK** = open source, usable as a project tool; **manual only** = proprietary, free of charge, not a dependency; **not verified** = no primary text read.

### 2.1 Vendor neutral: `VK_KHR_pipeline_executable_properties`

- **What**: Khronos extension; pipelines created with `VK_PIPELINE_CREATE_CAPTURE_STATISTICS_BIT_KHR` (and optionally `..._CAPTURE_INTERNAL_REPRESENTATIONS_BIT_KHR`) expose per-executable properties, statistics and internal representations. Extension is marked "Developer tools" and meant for "debugging and performance tools".
- **Statistics**: name, description and a value of format bool32, int64, uint64 or float64 ([format enum](https://docs.vulkan.org/refpages/latest/refpages/source/VkPipelineExecutableStatisticFormatKHR.html)). Names and meaning are implementation defined (the reference page I read does not say so explicitly; a game engine issue reports the names as driver strings; not verified against the spec chapter).
- **Windows**: AMD Adrenalin has it since 19.11.1 ([AMD Vulkan driver support](https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-VULKAN.html)); still listed in 26.10.1 ([Geeks3D report](https://glslhacker.geeks3d.com/20261023/amd-radeon-adrenalin-26-10-x-graphics-driver/)). NVIDIA shipped it in developer beta drivers 2019-08 (Windows 426.06) ([NVIDIA Vulkan driver page](https://developer.nvidia.com/vulkan-driver) via search result; page not read in full). On NVIDIA Windows the extension reportedly returns statistics only (register count, binary size, stack, local and shared memory), no SASS (single GitHub issue, not verified). Intel Windows driver support: not verified.
- **Caveats**: the capture flag can inhibit compiler optimisation (same issue, not verified); the driver compiles the SPIR-V itself, so results include the driver's own optimisation, which is exactly what the question asks.
- **Licence**: Khronos specification text and Vulkan headers, Apache-2.0 / open; no tool involved. Verdict: **OK**. Source: [Khronos registry](https://registry.khronos.org/vulkan/).

### 2.2 AMD RDNA3

| Tool | Gives | CLI | Windows | Licence verdict |
|---|---|---|---|---|
| Driver, `VK_KHR_pipeline_executable_properties` | VGPR, SGPR, spills, code size, LDS, scratch, occupancy fields as the driver names them (RADV names: SGPRs, VGPRs, Spilled SGPRs, Spilled VGPRs, PrivMem VGPRs, Code Size, LDS, Scratch, Max Waves; AMD proprietary names not verified) | in-engine | yes | OK (no tool) |
| `VK_AMD_shader_info` | `numUsedVgprs`, `numUsedSgprs` (resource usage), ISA disassembly text; "all information types are optionally supported", format "not specified" ([registry page](https://docs.vulkan.org/refpages/latest/refpages/source/VK_AMD_shader_info.html)). Not marked deprecated on that page; whether the AMD Windows driver still implements it: not verified | in-engine | not verified | OK (no tool) |
| Radeon GPU Analyzer (RGA) | "Hardware resource usage statistics, such as register consumption, static memory allocation"; live register analysis; ISA disassembly. Vulkan offline mode takes SPIR-V binary: `rga -s vk-offline-spv`. SGPR, scratch and occupancy columns not verified from a primary source | yes (`rga`) | yes (Windows 11, Ubuntu 24.04) | Source: MIT ([README](https://github.com/GPUOpen-Tools/radeon_gpu_analyzer)). **But** the binary release bundles the AMD Vulkan driver (amdvlk64) under a separate EULA ([EULA.txt](https://raw.githubusercontent.com/GPUOpen-Tools/radeon_gpu_analyzer/master/EULA.txt)): copyright licence only "in conjunction with systems or components that include or incorporate AMD processors", revocable, no redistribution, no AMD patent rights. Verdict: building RGA from source is MIT, but its Vulkan back-end then lacks the driver (README: copy the `amdvlk` folder from a release, "a workaround and not the recommended configuration"). So the working Vulkan offline mode needs the EULA driver: **manual only**, not a CI dependency, not redistributable |
| Radeon GPU Profiler (RGP) | instruction timing via thread tracing, occupancy, ISA, per-wave data from a captured frame; Windows 11 and Ubuntu 24.04 (Vulkan on Linux limited with newer drivers) ([README](https://raw.githubusercontent.com/GPUOpen-Tools/radeon_gpu_profiler/master/README.md)) | GUI; capture via Radeon Developer Panel | yes | Licence text **not verified** (README names none; repo shows docs only; a distro package labels it MIT, community label only). Treat as **manual only** |
| Mesa RADV (Linux) | `RADV_DEBUG=shaders` dumps SPIR-V, NIR and assembly; `shaderstats` dumps statistics ([Mesa env vars](https://docs.mesa3d.org/envvars.html)); fossil replay: `fossilize-replay --enable-pipeline-stats out.csv` ([shader-db README](https://cgit.freedesktop.org/mesa/shader-db/tree/README.md)) with columns SGPRs, VGPRs, SpillSGPRs, SpillVGPRs, CodeSize, Scratch, MaxWaves, Instrs, Cycles, branches, copies | env var, `fossilize-replay` | no (Linux only) | Mesa, Fossilize, shader-db: MIT (Mesa and shader-db licence files not read; Fossilize licence not verified). **OK**, Linux cross-check only |

Recommendation AMD: driver extension on Windows as the loop; RADV stats as open cross-check (same hardware, different compiler, so only a sanity check); RGA and RGP manual.

### 2.3 NVIDIA Ada

| Tool | Gives | CLI | Windows | Licence verdict |
|---|---|---|---|---|
| Driver, `VK_KHR_pipeline_executable_properties` | register count, binary size, stack, local and shared memory (per one issue report, not verified on Ada); no SASS | in-engine | yes | OK (no tool) |
| Nsight Graphics (shader view, Shader Profiler) | SASS, shader performance metrics, source correlation; supports the executable-properties extension | GUI (CLI not verified) | yes | NVIDIA Software License Agreement; developer tool terms ban redistribution, derivative works and reverse engineering ([Nsight Graphics copyright and licences](https://docs.nvidia.com/nsight-graphics/2023.4/CopyrightAndLicenses/index.html), excerpt only; free of charge not verified). **Manual only** |
| `nvdisasm`, `cuobjdump`, Nsight Compute | CUDA SASS only; not a Vulkan SPIR-V path | n/a | n/a | proprietary CUDA EULA, "internal use only" unless named distributable ([CUDA EULA](https://docs.nvidia.com/cuda/pdf/EULA.pdf)); **not used** |
| NVK / NAK (Mesa, Linux) | possibly pipeline statistics from NAK; exposure **not verified** | | no (Linux only) | Mesa MIT; **not verified**, Ada support not verified |

There is no offline Vulkan ISA compiler for NVIDIA that is open or free to depend on. Recommendation NVIDIA: driver extension statistics only; Nsight Graphics manual for SASS.

### 2.4 Intel (optional)

- **Driver extension**: Intel Windows support not verified.
- **Mesa ANV (Linux)**: `INTEL_DEBUG` shader dumps and executable-properties statistics: from background knowledge, **not verified** in this study.
- **ocloc / IGC**: MIT ([IGC LICENSE.md](https://github.com/intel/intel-graphics-compiler/blob/master/LICENSE.md)), but built for compute (OpenCL / SPIR-V kernels); graphics-stage Vulkan SPIR-V not shown to compile, so it is not an answer for `brdf.fs`.
- **Intel GPA**: licence not verified; assumed proprietary freeware, manual only.
- Recommendation: skip in phase 2 unless an Arc device is at hand; the loop works unchanged on Intel if the driver exposes the extension.

### 2.5 Summary

| Vendor | Loop tool | Licence | Manual extras (not dependencies) |
|---|---|---|---|
| AMD RDNA3 | driver executable properties; RADV stats as Linux cross-check | OK (no tool); Mesa MIT | RGA (EULA driver), RGP (licence not verified) |
| NVIDIA Ada | driver executable properties | OK (no tool) | Nsight Graphics for SASS |
| Intel | driver executable properties if exposed | OK (no tool) | GPA, not verified |

## 3. Where shaders and SPIR-V come from in this repo

Checked against the working tree 2026-12-15 (clice index plus `catalog/api`); not re-read at a fixed commit.

- **Sources**: `assets/shader/**/*.asl` (ASL, 34 files). Directories: `brdf`, `depth`, `postprocessing`, `shadow`, `skybox`, `ui`, `visualize`, `test`, `shared` (library: `lighting.brdf.asl` 243 lines, `pbr.asl`, `math.asl`, `tonemap.asl`), `spec`, `template` (bodies completed by a material). `assets/shader/compile_shaders.cmd` is the dead glslang script (GLSL path removed by W11.3).
- **Heavy shaders** (by line count and library use, not by profile): `brdf/gbuffer.fs.asl` (99 lines), `brdf/brdf.fs.asl` (26 lines, pulls `shared/lighting.brdf.asl`), generators `brdf/brdfLut.gen.fs.asl` (53), `brdf/brdfPref.gen.fs.asl` (52), `brdf/brdfIrrad.gen.fs.asl` (42). Line count is a weak proxy; the first run should rank by words from the existing test output.
- **Production**: ASL text, parsed and composed by `composeStages` (`src/Engine.Accel.Compile.Test/IrSpirvGate.hpp`), emitted by `SpirvEmitter` (`src/Engine.Accel.Lang/Ir/Spirv/SpirvEmitter.hpp`). `Tier::eBuild` runs the performance recipe via `spirv::optimize` (`SpirvOptimize.hpp`); `Tier::eDev` and above leave the module unoptimised, with `OpName` and `OpLine`. The module is `Intermediate::spirv` (`Vector<u32>`). Variants come from `ToggleSet` and `PipelineKey` (`composeStages` arguments).
- **Existing measurement**: `src/Engine.Accel.Compile.Test/SpirvOptMeasureTest.cpp`. `DISABLED_SpirvOptMeasure.EngineShaders` prints a table of words (none, performance, size), optimiser time and validity for all engine shaders. Caveat found: it composes with `Tier::eBuild`, whose output is already performance-optimised, so its "none" column is the shipped module, not an unoptimised one. The new loop must take the unoptimised module from `Tier::eDev` (valid, same IR) and run the recipes itself, as the design 7.7 numbers (17151 to 10786 words) imply.
- **Cache**: variant and pipeline cache ([pipeline cache design](pipeline-cache-design.md)); the cached artifact is built by `Engine.Accel.Pipeline` / `Engine.Accel.Compile` (`VkPipelineBackend`, `VkPassBuilder`). Not needed for the measurement loop, which composes from source.
- **Shader root in tests**: `HG_TEST_SHADER_ROOT` is `${CMAKE_SOURCE_DIR}/assets/shader` (`src/Engine.Accel.Compile.Test/CMakeLists.txt`).

## 4. Proposed measurement command (sketch only)

### 4.1 Device path decision

- **In-engine `VK_KHR_pipeline_executable_properties`** (chosen for statistics): measures the compiler that ships on the player's machine, works on all three vendors on Windows, needs no extra install, no licence exposure, and the stats are machine readable. Cost: needs a Vulkan device, per-vendor name mapping, the capture flag may perturb optimisation.
- **Offline RGA** (not chosen as the loop): AMD only, Vulkan offline uses a bundled static compiler that is not the live driver (the README itself recommends live-driver mode for accuracy), EULA-bound driver, no NVIDIA or Intel equivalent.
- RGP captures stay a manual step for the shaders where statistics disagree with run time (W26.4 owns GPU time).

### 4.2 Command

- **Where**: a Google Test in `src/Engine.Accel.Compile.Test` next to `SpirvOptMeasureTest.cpp`, named `DISABLED_IsaMeasure.EngineShaders`, run with `--gtest_also_run_disabled_tests --gtest_filter=*IsaMeasure*`. A device-needing test cannot run in headless CI, so it stays disabled by default (same pattern as the existing measure test). The Vulkan device and pipeline creation reuse `Engine.Driver.Vulkan` facilities (to be located in phase 2; not searched in phase 1).
- **Inputs**: `engineShaders()` list (optionally a filter list: `brdf/brdf.fs`, `brdf/gbuffer.fs`, the three `*.gen.fs`), toggle sets per shader (default: empty plus every single toggle; full cross product only with a flag), device index, output path.
- **Recipes**: `none` (the `Tier::eDev` module, validated), `performance` (`RegisterPerformancePasses`), `size` (`RegisterSizePasses`). Optional later: custom `RegisterPassesFromFlags` lists, and the 7.3 downgrade variants.
- **Steps per (shader, toggles, recipe)**: compose Dev tier, run recipe, `spirv-val`, create a minimal pipeline with the capture-statistics flag (compute: compute pipeline; graphics: a pipeline with the shader's declared interface and dynamic rendering state; stage pairing needs a vertex or fragment partner, so pair `*.fs` with its `*.vs`), read all executable statistics, record the driver's version string.
- **Output**: one CSV, plus the raw statistics as extra columns.

### 4.3 CSV columns

`device, vendor, driver_version, shader, stage, toggles, recipe, spirv_words, valid, vgpr, sgpr, spill_vgpr, spill_sgpr, instr_count, code_size_bytes, scratch_bytes, lds_bytes, max_waves_or_occupancy, raw_stats_json`

`vgpr`, `sgpr` and the others are filled through a per-vendor name map from the driver's statistic strings (AMD RADV names listed in 2.2; AMD proprietary and NVIDIA names must be read from a real run in phase 2). Unmapped statistics land in `raw_stats_json` so nothing is lost. A second small script (Python, `tools/`) pivots the CSV into the none, performance and size comparison per vendor and prints a markdown table for the Pages.

### 4.4 Decision rule (proposal)

A recipe beats another on a shader if it lowers VGPR (or raises occupancy) without raising spills, or lowers instruction count at equal VGPR; ties go to the cheaper recipe. Result table per vendor; run-time confirmation from W26.4.

## 5. Open points (owner calls)

**Ruled (owner, 2026-12-16)**: 1 yes (settled by the three-layer ruling). 2 yes; each tool's licence is read before its first use. 3 no RADV now; Windows driver statistics plus the ISA text parser; RADV when Linux CI exists. 4 skip Intel. 5 all engine shaders on every run; the headline table shows the heavy set, ranked by SPIR-V words on the first run and by VGPR from the second run on. 6 empty plus single toggles; full cross product behind a flag for one named shader. 7 disabled test in `Engine.Accel.Compile.Test`. 8 fix the "none" column through the Dev tier; the SPIR-V size test stays device-free and shares the compose helper. 9 only none, performance and size in the first round.

Original calls, kept for reference:


1. **Loop device path**: in-engine executable properties as the loop, RGA as manual cross-check. Default: yes. Alternative: RGA as the loop (AMD only, EULA driver).
2. **Proprietary tools as manual helpers** (RGP, Nsight Graphics, Intel GPA): allowed for developers, never required, never in CI, never redistributed. Default: yes. Their full licence texts still have to be read before first use.
3. **Linux Mesa cross-check** (RADV, `fossilize-replay`) in phase 2. Default: no; Windows driver stats first; add Mesa only if a Linux box with an AMD GPU exists.
4. **Intel**: include or skip. Default: skip until an Arc device is available.
5. **Heavy shader set**: `brdf.fs`, `gbuffer.fs`, the three `*.gen.fs` plus the whole engine set for completeness. Default: that set, ranked first by SPIR-V words.
6. **Variant coverage**: single toggles only, or the full cross product. Default: empty plus single toggles.
7. **Where the test lives**: disabled test in `Engine.Accel.Compile.Test` versus a standalone tool target. Default: disabled test (matches `SpirvOptMeasureTest.cpp`, no new target).
8. **Fix the "none" column of the existing measure test** to use the Dev tier module. Default: yes, in phase 2.
9. **Recipe candidates beyond the two shipped lists**: measure single passes or custom lists now, or only the performance versus none versus size question. Default: only the three recipes in the first round.

## 6. Phase 2 install list (nothing installed in phase 1)

- Nothing beyond a current GPU driver is required for the recommended loop (AMD Adrenalin, NVIDIA Game Ready or Studio driver), plus a Vulkan 1.3 device and the already vendored SPIRV-Tools.
- Optional manual helpers, each only after reading its licence text: Radeon GPU Analyzer and Radeon GPU Profiler (Windows release archives from GPUOpen), NVIDIA Nsight Graphics.
- Optional Linux cross-check: Mesa with RADV, Fossilize (`fossilize-replay`), shader-db scripts.
- Needs an NVIDIA Ada device and an AMD RDNA3 device; which devices the owner has: not verified.

## 7. Sources

- Khronos: [VK_KHR_pipeline_executable_properties](https://docs.vulkan.org/refpages/latest/refpages/source/VK_KHR_pipeline_executable_properties.html), [VkPipelineExecutableStatisticFormatKHR](https://docs.vulkan.org/refpages/latest/refpages/source/VkPipelineExecutableStatisticFormatKHR.html), [VK_AMD_shader_info](https://docs.vulkan.org/refpages/latest/refpages/source/VK_AMD_shader_info.html).
- AMD: [RGA repository and README (MIT)](https://github.com/GPUOpen-Tools/radeon_gpu_analyzer), [RGA EULA.txt (bundled driver)](https://raw.githubusercontent.com/GPUOpen-Tools/radeon_gpu_analyzer/master/EULA.txt), [RGA manual overview](https://gpuopen.com/manuals/rga_manual/rga_manual-index/) (no Vulkan offline detail), [RGP repository](https://github.com/GPUOpen-Tools/radeon_gpu_profiler), [AMD Vulkan driver support](https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-VULKAN.html).
- NVIDIA: [Vulkan driver support](https://developer.nvidia.com/vulkan-driver), [Nsight Graphics copyright and licences](https://docs.nvidia.com/nsight-graphics/2023.4/CopyrightAndLicenses/index.html), [CUDA EULA](https://docs.nvidia.com/cuda/pdf/EULA.pdf).
- Mesa: [environment variables](https://docs.mesa3d.org/envvars.html), [shader-db README](https://cgit.freedesktop.org/mesa/shader-db/tree/README.md).
- Intel: [IGC LICENSE.md (MIT)](https://github.com/intel/intel-graphics-compiler/blob/master/LICENSE.md).
- Secondary, search result summaries only (not read in full): the GitHub issue about a runtime shader-stats gate ([Snowstorm-Engine #168](https://github.com/MegatronJeremy/Snowstorm-Engine/issues/168)) for NVIDIA and AMD statistic names, the capture flag caveat and the missing SASS; Geeks3D Adrenalin 26.10.1 report.
- Repo: `src/Engine.Accel.Compile.Test/SpirvOptMeasureTest.cpp`, `src/Engine.Accel.Compile.Test/IrSpirvGate.hpp`, `src/Engine.Accel.Lang/Ir/Spirv/SpirvOptimize.hpp`, `assets/shader/**`.

## 8. Housekeeping for the owner

`work.md` names the output `architecture/accel-isa-measurement-exploration.md`; this page lives in `topics/accel-lang/` like its siblings. The nav entry in `mkdocs.yml`, the `tools/path-map.yml` line and the `work.md` W11.7 result line were written on 2026-12-15.
