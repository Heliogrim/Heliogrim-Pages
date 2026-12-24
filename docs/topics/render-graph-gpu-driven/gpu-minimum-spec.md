# GPU Minimum Spec (Feature Matrix)

**Status**: accepted (owner, 2026-12-15). Written 2026-12-03 as an exploration. Work chunk [W15.0](work.md) (issue [#95](https://github.com/Heliogrim/Heliogrim-Engine/issues/95), systems S12 and S15). Code read on `master` `54e630cc8` and on `feat/render-graph-v2` `e3db167a0` (PR #343, not merged).

This page records what the decided class guarantees. Owner calls OC1 to OC9 were ruled on 2026-12-15; the rulings are in section 5, the ADR is [ADR-0015](../../decisions/adr/0015-gpu-minimum-spec.md).

Markers: **Decided** = owner ruling, quoted. **Owner call** = listed in section 5 with a default. **not verified** = no public source was found or read. **†** = added in fix round 1 from an automated summary of the report page (G33043, G24407; fetched 2026-12-03, first 100,000 characters of each page); not checked by hand.

## 1. Rulings (verbatim, Decided)

The class is decided. This page adds no tiers and no fallbacks. Relative links inside a quote are rebased to this page; the words are unchanged. Line numbers into render-graph-gpu-driven.md and accel-lang.md are those of the uncommitted working tree on 2026-12-03.

- Q15.1, [render-graph-gpu-driven.md:109](work.md): "Baseline GPU is the RTX 4070. Frame budget stays the proposed 16.6 ms at 1440p until the owner states otherwise."
- Q12.2, [render-graph-gpu-driven.md:110](work.md): "Shared with S12: RDNA3 and Ada Lovelace class, mesh shaders and ray query required. W15.0 records the feature matrix against that class only."
- Q12.2 (S12 row), [accel-lang.md:155](../accel-lang/work.md): "Minimum spec is RDNA3 and Ada Lovelace class. Mesh shaders and ray query are required features, together with descriptor indexing and 64-bit atomics. If a backport to older hardware is ever needed, it is done later as its own work; no optional tiers are designed in now."
- Q15.3, [render-graph-gpu-driven.md:115](work.md), in full: "Visibility buffer as 2x32 for the hardware raster path; the 64-bit atomic path arrives with the software rasteriser in S18. Conflict: Nanite writes 64-bit atomics from both raster paths; how the S18 hardware path writes the 64-bit target is open (QSG.16), the [thesis](../../sources/research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan) used fragment-shader atomics into the same storage buffer; see [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan)."
- Q14.1, [render-graph-gpu-driven.md:113](work.md) (queue rows): "Hint-only in the render graph v2 that W14.2 implements: passes declare queue affinity and the graph derives the barriers, but everything submits on the graphics queue. Async compute is enabled after a measurement, with no API change. Intended async-compute work once enabled: GI probe updates, SSAO and SSR denoise, particle simulation, next-frame cluster culling, VSM page allocation, froxel integration, light culling and atmosphere LUTs, overlapped with the shadow and depth passes that leave ALUs idle."
- Q14.2, [render-graph-gpu-driven.md:114](work.md) (dynamic rendering row): "One primary command buffer per pass, recorded in parallel on fibers and submitted in graph order. Secondaries only if a single pass needs parallel recording inside one render pass instance, which dynamic rendering makes rare."
- Q15.2, [render-graph-gpu-driven.md:117](work.md) (visibility buffer format and resolve rows): "Resolve the visibility buffer into a thin G-buffer through material-classified resolve passes; transparency and exotic BRDFs forward. Two additions from the owner: materials with tessellation, displacement or other geometry effects need a separate geometry variant that runs before the visibility buffer is written; and W16.1 analyses whether materials can be merged, up to uber-shaders per material class, to cut control and dispatch overhead in the resolve. Counter-evidence for the merge analysis: [TLOU2](../../sources/research-siggraph-2019-2023.md#tlou2-tech-art) kept one G-buffer shader per material and de-duplicated only depth and shadow."
- S12 profile, [accel-lang-design.md:145](../accel-lang/accel-lang-design.md) (accepted design, not a work-page ruling): "The target is a fixed profile, not the running device: Vulkan 1.3 plus the minimum-spec feature set of Q12.2 (RDNA3 and Ada class: mesh shaders, ray query, descriptor indexing, 64-bit atomics). A feature outside that profile is a diagnostic naming the construct. A device below the minimum spec is rejected once at startup, never per shader, so the device is not part of the variant key."
- No allowlists (general owner rule): "Owner, 2026-12-15: the engine never uses driver-ID, vendor or architecture allowlists or blocklists for device admission; admission is by feature check only. lavapipe passes or fails the same check."

## 2. Sources

Device facts come from public reports. A gpuinfo report shows one driver build on one machine. It is evidence, not a vendor guarantee.

| Key | Device | Platform, driver | API | Source |
|---|---|---|---|---|
| G33043 | RTX 4070 **Laptop** | Windows 11, NVIDIA 560.94.0.0 | 1.3.280 | https://vulkan.gpuinfo.org/displayreport.php?id=33043 |
| G38395 | RTX 4050 Laptop | **Linux**, NVIDIA 570.133.7.0 | 1.4.303 | https://vulkan.gpuinfo.org/displayreport.php?id=38395 |
| G24407 | RX 7600 | Windows, AMD 2.0.283 (driverInfo 23.20.11.04) | 1.3.262 | https://vulkan.gpuinfo.org/displayreport.php?id=24407 |
| G51900 | RX 7600 (RADV NAVI33) | Linux, Mesa 26.2.2 | 1.4.354 | https://vulkan.gpuinfo.org/displayreport.php?id=51900 |
| G52754 | RTX 4070 (desktop) | Windows 11, NVIDIA 621.1.0.0 (driverInfo 621.01) | not read | https://vulkan.gpuinfo.org/displayreport.php?id=52754 |
| G40820 | RX 7900 XTX (RADV NAVI31) | Linux, Mesa 25.1.6 | 1.4.311 | https://vulkan.gpuinfo.org/displayreport.php?id=40820 |
| G40620 | Radeon 780M (RADV PHOENIX) | Linux, Mesa 25.1.4 | 1.4.311 | https://vulkan.gpuinfo.org/displayreport.php?id=40620 |
| MESA-F | lavapipe feature table | Mesa, no version per row | n/a | https://docs.mesa3d.org/features.txt |
| MESA-R | lavapipe release notes | 23.2.1, 24.1.0, 25.0.0 (search snippets) | n/a | https://docs.mesa3d.org/relnotes/23.2.1.html , https://docs.mesa3d.org/relnotes/24.1.0.html , https://docs.mesa3d.org/relnotes/25.0.0.html |
| AMD-RN | Adrenalin Vulkan release notes (search snippet, page not fetched) | 22.11.1 preview, 23.3.2 regular | n/a | https://www.amd.com/en/resources/support-articles/release-notes/RN-RAD-WIN-VULKAN.html |
| KHR-I64 | `VK_EXT_shader_image_atomic_int64` refpage, as quoted in [research-open-topics.md:276](../../sources/research-open-topics.md) | spec | n/a | https://docs.vulkan.org/refpages/latest/refpages/source/VK_EXT_shader_image_atomic_int64.html |

Honest gaps in the evidence:

- The RTX 4070 data is a **laptop** report only (G33043). No desktop RTX 4070 report was found.
- RTX 4060 desktop rows are **not verified**. A search snippet lists it at API 1.4.351 with no driver or feature rows (https://vulkan.gpuinfo.org/vulkansupport.php).
- The RTX 4050 Laptop rows are from **Linux** (G38395). Its Windows rows are not verified.
- The Windows RX 7600 report (G24407) does **not show** maintenance5 or maintenance6. It is a 2023 driver.
- No Windows report was read for the RX 7900 XTX or the 780M.
- The "lowest RDNA3 desktop part" is taken as the RX 7600. Whether a lower desktop RDNA3 part exists is not verified.

## 3. Feature matrix

One row per need. "Who needs it" links the design or work page and line. Device cells give the value and the source key with its driver. "yes" means the report shows the feature as true.

Status columns: master = `54e630cc8`, #343 = `e3db167a0`. `Device.cpp` = `src/Engine.Graphics/Device/Device.cpp`. `Application.cpp` = `src/Engine.Graphics/Application/Application.cpp`.

### 3.1 Core version and existing features

| Need | Who needs it | Vulkan name | RTX 4070 | RX 7600 | Lowest Ada | lavapipe | master | #343 |
|---|---|---|---|---|---|---|---|---|
| Vulkan core version | S12 profile, [accel-lang-design.md:145](../accel-lang/accel-lang-design.md); S14, [render-graph-v2-design.md:315](render-graph-v2-design.md) | `apiVersion` 1.3 | 1.3.280 (G33043, 560.94) | 1.3.262 (G24407, 2.0.283); 1.4.354 (G51900, Mesa 26.2.2) | 4060: not verified (1.4.351 in a search snippet of https://vulkan.gpuinfo.org/vulkansupport.php, no driver). 4050 Laptop: 1.4.303 (G38395, 570.133.7) | 1.4 since Mesa 25.0.0 (MESA-R, snippet) | requests 1.3, `Application.cpp:78`. Device floor 1.2 headless only, `Device.cpp:92`. No floor windowed, `Device.cpp:161-176` | requests 1.3, `Application.cpp:96`. Floor 1.3 on both paths, `Device.cpp:88`, used at `:102` and `:179` |
| Barriers and submit | S14, [render-graph-v2-design.md:175](render-graph-v2-design.md), [:315](render-graph-v2-design.md) | `synchronization2` (1.3 core; required in 1.3 (from knowledge, not verified against the specification)) | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | DONE (MESA-F, no version) | not enabled | enabled `Device.cpp:281`, required `:96` |
| Frame pacing | S14, [render-graph-v2-design.md:223](render-graph-v2-design.md) | `timelineSemaphore` (1.2 core; required in 1.2 (from knowledge, not verified against the specification)) | yes (G33043, 560.94)† | yes (G24407, 2.0.283)† | not verified | not verified | not enabled | enabled `Device.cpp:278`, required `:95` |
| Render pass free recording | S14 Q14.10, [render-graph-v2-design.md:402](render-graph-v2-design.md); Q14.2 | `dynamicRendering` (1.3 core; required in 1.3 (from knowledge, not verified against the specification)) | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | DONE (MESA-F, no version) | not enabled | enabled `Device.cpp:282`, required `:97` |
| Present | windowed engine (existing) | `VK_KHR_swapchain` | not verified (row not read) | not verified (row not read) | not verified | n/a (headless in CI) | `Device.cpp:25, 31` | `Device.cpp:25, 31` |
| Existing multiview | existing engine | `multiview`, `VK_KHR_multiview` | not verified (row not read) | not verified (row not read) | not verified | not verified | ext `Device.cpp:26, 32`; feature `:251-252` | ext `:26, 32`; feature `:272-273`; headless required `:116` |
| Existing depth layouts | existing engine | `separateDepthStencilLayouts` | not verified (row not read) | not verified (row not read) | not verified | not verified | `Device.cpp:256`; headless required `:101` | `Device.cpp:277`; headless required `:116` |
| Existing 8-bit ints | existing engine | `shaderInt8` | not verified (row not read) | not verified (row not read) | not verified | not verified | `Device.cpp:255`; headless required `:101` | `Device.cpp:276`; headless required `:116` |
| Core 1.0 features | existing engine | `VkPhysicalDeviceFeatures` (all supported) | n/a | n/a | n/a | n/a | all supported enabled, `Device.cpp:230` | same, `Device.cpp:251` |

### 3.2 Features the rulings require

| Need | Who needs it | Vulkan name | RTX 4070 | RX 7600 | Lowest Ada | lavapipe | master | #343 |
|---|---|---|---|---|---|---|---|---|
| Mesh and task shaders | Q12.2; S12 [accel-lang.md:117](../accel-lang/work.md), [:128](../accel-lang/work.md); [accel-lang-design.md:636](../accel-lang/accel-lang-design.md); S14 [render-graph-v2-design.md:326](render-graph-v2-design.md) | `VK_EXT_mesh_shader`, `taskShader`, `meshShader` | yes / yes (G33043, 560.94) | yes / yes (G24407, 2.0.283; G51900, Mesa 26.2.2). First Adrenalin: 22.11.1 preview, 23.3.2 regular (AMD-RN, snippet) | 4060: not verified. 4050 Laptop: yes / yes (G38395, 570.133.7) | Mesa 23.2 (MESA-R 23.2.1, snippet); feature bits not verified | not enabled (ext list `Device.cpp:24-33`) | not enabled (ext list `Device.cpp:24-33`) |
| Mesh output limits | [accel-lang-design.md:636](../accel-lang/accel-lang-design.md) ("checks the limits of 9.8") | `maxMeshOutputVertices` / `maxMeshOutputPrimitives` | 256 / 256 (G33043, 560.94) | 256 / 256 (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: same as G33043 (G38395, 570.133.7) | not verified | not queried | not queried |
| Mesh and task workgroup size | [accel-lang-design.md:636](../accel-lang/accel-lang-design.md) | `maxTaskWorkGroupInvocations` / `maxMeshWorkGroupInvocations` | task 128 (G33043, 560.94); mesh not read | mesh 256 (G24407, 2.0.283; G51900, Mesa 26.2.2); task not read | not verified | not verified | not queried | not queried |
| Ray query | Q12.2; S12 [accel-lang.md:128](../accel-lang/work.md); [accel-lang-design.md:767](../accel-lang/accel-lang-design.md) | `VK_KHR_ray_query`, `rayQuery` | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | Mesa 24.1.0 (MESA-R, snippet) | not enabled | not enabled |
| Acceleration structures | S14 [render-graph-v2-design.md:328](render-graph-v2-design.md); needed by ray query | `VK_KHR_acceleration_structure`, `accelerationStructure` | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | Mesa 24.1.0 (MESA-R, snippet) | not enabled | not enabled |
| Acceleration structure dependency | specification dependency of `VK_KHR_acceleration_structure` (from knowledge, not verified; to be checked against the Vulkan specification) | `VK_KHR_deferred_host_operations` | present (G33043, 560.94)† | present (G24407, 2.0.283)† | not verified | Mesa 24.1.0 (MESA-R, snippet) | not enabled | not enabled |
| Bindless runtime arrays | Q12.2 S12 row; S12 B5 [accel-lang.md:91](../accel-lang/work.md); S15 `BindlessSet` [render-graph-gpu-driven.md:44](work.md); [accel-lang-design.md:335](../accel-lang/accel-lang-design.md) | descriptor indexing: `runtimeDescriptorArray` | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | DONE (MESA-F, no version) | not enabled | not enabled |
| Sparse bindless slots | same | `descriptorBindingPartiallyBound` | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | DONE (MESA-F, descriptor indexing row) | not enabled | not enabled |
| Update after bind | same | `descriptorBindingUpdateUnusedWhilePending` | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | DONE (MESA-F, descriptor indexing row) | not enabled | not enabled |
| Per-type update after bind | Q12.2 S12 row ("descriptor indexing"); [accel-lang-design.md:351](../accel-lang/accel-lang-design.md) (8.8 item 7, "the update-after-bind features") | `descriptorBindingSampledImageUpdateAfterBind`, `descriptorBindingStorageBufferUpdateAfterBind`, `descriptorBindingStorageImageUpdateAfterBind` | yes / yes / yes (G33043, 560.94)† | yes / yes / yes (G24407, 2.0.283)† | not verified | DONE for descriptor indexing (MESA-F); per-type bits not verified | not enabled | not enabled |
| Non-uniform indexing | S12 B5 [accel-lang.md:91](../accel-lang/work.md); [accel-lang-design.md:370](../accel-lang/accel-lang-design.md) | `shaderSampledImageArrayNonUniformIndexing`, `shaderStorageBufferArrayNonUniformIndexing`, `shaderStorageImageArrayNonUniformIndexing` (ADR-0015 amendment 2026-12-24) | yes / yes / yes (G33043, 560.94)† | yes / yes / yes (G24407, 2.0.283)† | not verified | DONE (MESA-F, descriptor indexing row) | not enabled | not enabled |
| Bindless set size | S15 `BindlessSet` [render-graph-gpu-driven.md:44](work.md) | limit `maxDescriptorSetUpdateAfterBindSampledImages` | 1048576 (G33043, 560.94) | not verified (row not read) | not verified | not verified | not queried | not queried |
| Buffer addresses | S12 B8 [accel-lang-design.md:187](../accel-lang/accel-lang-design.md), [:350](../accel-lang/accel-lang-design.md) (decided: geometry pool 10.2, 2026-12-09; [section 12](../accel-lang/accel-lang-design.md#12-w115-b8-buffer-device-addresses)); needed by acceleration structures | `bufferDeviceAddress` (1.2 core; required in 1.3 (from knowledge, not verified against the specification)) | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | DONE (MESA-F, no version) | not enabled | not enabled |
| 64-bit buffer atomics | Q12.2 S12 row ("64-bit atomics"); Q15.3 (S18 path); S14 [render-graph-v2-design.md:327](render-graph-v2-design.md) | `shaderBufferInt64Atomics` (`VK_KHR_shader_atomic_int64`, 1.2 core) | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | DONE (MESA-F, no version) | not enabled | not enabled |
| 64-bit image atomics | **pending owner call 8**: Q15.3 does not require it (S18 path, QSG.16 open); recommendation, not a ruling: [research-open-topics.md:280](../../sources/research-open-topics.md) | `VK_EXT_shader_image_atomic_int64`, `shaderImageInt64Atomics` | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | DONE (MESA-F, no version) | not enabled | not enabled |
| 64-bit integers in shaders | needed by any 64-bit atomic | `shaderInt64` | yes (G33043, 560.94) | yes (G24407, 2.0.283; G51900, Mesa 26.2.2) | 4060: not verified. 4050 Laptop: yes (G38395, 570.133.7) | **not verified** (no row in MESA-F) | enabled if supported, via core 1.0 set `Device.cpp:230` | same, `Device.cpp:251` |

Specification dependencies (from knowledge, not verified; to be checked against the Vulkan specification): `VK_KHR_acceleration_structure` requires `VK_KHR_deferred_host_operations`, buffer device address and descriptor indexing. `VK_KHR_ray_query` also requires SPIR-V 1.4.

### 3.3 Other plan needs

| Need | Who needs it | Vulkan name | RTX 4070 | RX 7600 | Lowest Ada | lavapipe | master | #343 |
|---|---|---|---|---|---|---|---|---|
| Subgroup operations | S12 B6 [accel-lang-design.md:187](../accel-lang/accel-lang-design.md), [:286](../accel-lang/accel-lang-design.md) | `subgroupSize`, `supportedOperations` | size 32; basic, vote, arithmetic, ballot, shuffle, shuffle-relative, clustered, quad (G33043, 560.94) | size 32 / 64 (G24407, 2.0.283; G51900, Mesa 26.2.2); operation bits not read | 4060: not verified. 4050 Laptop: size 32 (G38395, 570.133.7) | not verified | 1.1 core, not queried | 1.1 core, not queried |
| Subgroup size control | S12 B6 (wave32 and wave64 on RDNA3) | `subgroupSizeControl`, `computeFullSubgroups` (1.3 core; required in 1.3 (from knowledge, not verified against the specification)) | not verified (row not read) | yes; required-size stages include task, mesh (G51900, Mesa 26.2.2); yes (G24407, 2.0.283) | not verified | not verified | not enabled | not enabled |
| Indirect draws and dispatch | S15 [render-graph-gpu-driven.md:42](work.md), [:99](work.md) | `multiDrawIndirect` (1.0) | yes (G33043, 560.94)† | yes (G24407, 2.0.283)† | not verified | supported (Mesa 24.1.0 source) | required and enabled, W15.10 | same, `Device.cpp:251` |
| GPU-generated draw count | S15 two-pass culling [render-graph-gpu-driven.md:42](work.md) | `drawIndirectCount` (1.2 core) | yes (G33043, 560.94)† | yes (G24407, 2.0.283)† | not verified | supported (Mesa 24.1.0 source) | required and enabled, W15.10 | not enabled |
| Visibility buffer 2x32 | Q15.3; S15 [render-graph-gpu-driven.md:43](work.md) | format `R32G32_UINT`, color attachment and storage | not verified | not verified | not verified | not verified | no format check | no format check |
| Visibility buffer 64-bit (S18) | Q15.3; [research-open-topics.md:276](../../sources/research-open-topics.md), [:280](../../sources/research-open-topics.md) | format `R64_UINT`, storage image atomics | guaranteed for optimal tiling when the extension is supported (KHR-I64) | same (KHR-I64) | same (KHR-I64) | same if the extension is exposed (KHR-I64) | no format check | no format check |
| Headless readback target | GPU harness (existing) | format `R32G32B32A32_SFLOAT`, color attachment and transfer src | not verified | not verified | not verified | Spike S5 checks it, [ci-design.md:234](../quality-and-process/ci-design.md) | headless required `Device.cpp:107` | headless required `Device.cpp:122` |
| Depth target | existing engine | format `D32_SFLOAT` | not verified | not verified | not verified | not verified | fixed, `src/Engine.Graphics/Inc.hpp:12`, no check | same, no check |
| Queues | Q14.1 (graphics queue only) | a graphics queue family | n/a | n/a | n/a | n/a | first match, `Device.cpp:478` area | first match, `Device.cpp:550` area |
| Work graphs | Q12.1, [accel-lang.md:154](../accel-lang/work.md) (enum only) | none | n/a | n/a | n/a | n/a | n/a | n/a |
| Device-generated commands | Q12.3 (owner, 2026-12-08: required feature, added after this page was written) | `VK_EXT_device_generated_commands` | not verified (NVIDIA support since launch 2024, version not traced) | not verified (AMD Windows driver 25.8.1, 2025-08, per AMD release notes) | not verified | not verified | not enabled | not enabled |

*Amended 2026-12-10 (owner): mesh and task stay in the minimum spec, but the micropolygon path does not depend on them; it needs compute, indirect draws and 64-bit atomics first (the 64-bit image atomics check on RDNA3 and Ada is an open check; the DGC compute dispatch token is not verified). See [micropolygon position](../micropolygon/research.md#frame-architecture-position-2026-12-10).*

Notes:

- `maintenance4` (required in 1.3 (from knowledge, not verified against the specification)), `maintenance5`, `maintenance6` and `VK_EXT_descriptor_buffer` have no need in the plan today. G33043 and G51900 show them true. G24407 (Windows RX 7600) shows maintenance4 but not 5 or 6.
- **Note (2026-12-08):** the [pipeline kinds design, section 11](../accel-lang/pipeline-kinds-design.md#11-device-features) (proposed) now has needs for two of these. `VK_EXT_device_generated_commands` depends on `VK_KHR_maintenance5` or `VK_KHR_extended_flags` (`vk.xml`, read 2026-12-08), and `LocalSizeId` for W11.5 B10 needs `maintenance4` enabled. The device-generated-commands row above also needs the compute bit of `supportedIndirectCommandsShaderStagesPipelineBinding`; the extension alone does not guarantee it. The specification dependencies marked "from knowledge" on this page (`VK_KHR_acceleration_structure` needs deferred host operations, buffer device address and descriptor indexing; `VK_KHR_ray_query` needs SPIR-V 1.4) match `vk.xml` as read that day. Until this page is accepted, features are enabled when present and nothing is rejected (owner ruling 10 there).
- Device selection checks no vendor ID and no device type in either revision. Discrete is only a headless preference (`Device.cpp:134` master, `:149` #343).
- #343 also reads `samplerAnisotropy` at runtime (`Device.cpp:426`).
- Descriptor indexing is not required by core 1.2 or 1.3 (from knowledge, not verified against the specification). The startup check has to test it.

### 3.4 Not required by a ruling; named for the owner

No ruling and no accepted design requires these rows. They are named so the owner can decide whether the startup check covers them.

| Need | Plan need (no ruling) | Vulkan name | RTX 4070 | RX 7600 | Lowest Ada | lavapipe | master | #343 |
|---|---|---|---|---|---|---|---|---|
| Indirect draw parameters | S15 indirect draws, [render-graph-gpu-driven.md:42](work.md) (work-page code design) | `shaderDrawParameters` (1.1) | yes (G33043, 560.94)† | yes (G24407, 2.0.283)† | not verified | not verified | not enabled | not enabled |
| First instance in indirect draws | same | `drawIndirectFirstInstance` (1.0) | yes (G33043, 560.94)† | yes (G24407, 2.0.283)† | not verified | supported (Mesa 24.1.0 source) | required and enabled, W15.10 | same, `Device.cpp:251` |
| Indirect draw count limit | same | limit `maxDrawIndirectCount` | 4294967295 (G33043, 560.94)† | 4294967295 (G24407, 2.0.283)† | not verified | 4294967295 (Mesa 24.1.0 source) | required at least 65535, W15.10 | not queried |
| Variable bindless count | [accel-lang-design.md:348](../accel-lang/accel-lang-design.md) (8.8 item 4: only if W15.1 chooses a variable count) | `descriptorBindingVariableDescriptorCount` | yes (G33043, 560.94)† | yes (G24407, 2.0.283)† | not verified | not verified | not enabled | not enabled |
| Per-stage update-after-bind limits | S15 `BindlessSet` [render-graph-gpu-driven.md:44](work.md); [accel-lang-design.md:346](../accel-lang/accel-lang-design.md) (8.8 item 2, upper bound per runtime array) | `maxPerStageDescriptorUpdateAfterBindSampledImages` / `...StorageBuffers` (other `maxPerStageDescriptorUpdateAfterBind*` not read) | 1048576 / 1048576 (G33043, 560.94)† | 4294967295 / 4294967295 (G24407, 2.0.283)† | not verified | not verified | not queried | not queried |
| Block-compressed textures | S03 import format, [storage-streaming.md:136](../storage-streaming/work.md) ("a block format (BCn) left to cook") | `textureCompressionBC` (1.0) | yes (G33043, 560.94)† | yes (G24407, 2.0.283)† | not verified | not verified | enabled if supported, `Device.cpp:230`; never checked | same, `Device.cpp:251` |
| Sparse binding and residency | S17 `VirtualTexture`, [storage-streaming.md:46](../storage-streaming/work.md) ("`sparseResidency` evaluated behind a flag"), Q17.1 still a question at [:257](../storage-streaming/work.md); S19 VSM page pool, [shadows-gi.md:30](../shadows-gi/work.md) (Q19.1 requires VSM, not sparse residency) | `sparseBinding`, `sparseResidencyBuffer`, `sparseResidencyImage2D` (1.0) | yes / yes / yes (G33043, 560.94)† | yes / yes / yes (G24407, 2.0.283)† | not verified | not verified | enabled if supported, `Device.cpp:230`; not checked | same, `Device.cpp:251` |
| Timestamp queries | the measurement Q14.1 waits for ("Async compute is enabled after a measurement"; the ruling names no timestamps); W26.4 adapter, [quality-and-process.md:93](../quality-and-process/work.md) | limits `timestampComputeAndGraphics`, `timestampPeriod` | 1 / 1 (G33043, 560.94)† | 1 / not read (G24407, 2.0.283)† | not verified | not verified | no query in `Device.cpp` | no query in `Device.cpp` |
| Multiview in mesh shaders | [accel-lang-design.md:669](../accel-lang/accel-lang-design.md) ("Multiview mesh rendering waits for a consumer") | `multiviewMeshShader` (`VK_EXT_mesh_shader`) | yes (G33043, 560.94)† | yes (G24407, 2.0.283)† | not verified | not verified | not enabled | not enabled |

## 4. Gaps

Required by the rulings or the designs named per row; enabled on neither master nor #343 unless the row says so. Recorded only; the device-setup change is out of scope.

| Gap | Ruling or design | master | #343 |
|---|---|---|---|
| `VK_EXT_mesh_shader`, `taskShader`, `meshShader` | Q12.2 | absent | absent |
| `VK_KHR_ray_query`, `rayQuery` | Q12.2 | absent | absent |
| `VK_KHR_acceleration_structure`, `VK_KHR_deferred_host_operations` | Q12.2 (ray query); [render-graph-v2-design.md:328](render-graph-v2-design.md) | absent | absent |
| `bufferDeviceAddress` | needed by acceleration structures; S12 B8 | absent | absent |
| Descriptor indexing (`runtimeDescriptorArray`, `descriptorBindingPartiallyBound`, update after bind, non-uniform indexing) | Q12.2 S12 row | absent | absent |
| `shaderBufferInt64Atomics` | Q12.2 S12 row ("64-bit atomics") | absent | absent |
| `shaderImageInt64Atomics` | **pending owner call 8**; Q15.3 does not require it (S18 path open) | absent | absent |
| `drawIndirectCount` | S15 culling | absent | absent |
| `subgroupSizeControl` | S12 B6 | absent | absent |
| `synchronization2`, `timelineSemaphore`, `dynamicRendering` | S14 | absent | present |
| Vulkan 1.3 device floor (windowed) | [accel-lang-design.md:145](../accel-lang/accel-lang-design.md) | absent | present |
| Startup refusal for a device below the minimum spec | [accel-lang-design.md:145](../accel-lang/accel-lang-design.md) | headless throw only (`Device.cpp:144`); windowed none | throws for 1.3 plus S14 features only (`Device.cpp:159-160`, `:195-196`) |
| Mesh limit check | [accel-lang-design.md:636](../accel-lang/accel-lang-design.md) | absent | absent |

Scope of "required" here: required by a ruling or a named design. It does not mean checked at startup.

- `shaderInt64` and `multiDrawIndirect` are enabled when supported, through the core 1.0 feature struct (master `Device.cpp:230`, #343 `:251`).
- Neither is checked. A device without them still starts.

## 5. Owner calls

Each call compares options on effort, runtime cost and risk, and names a default. The owner ruled on all nine calls on 2026-12-15; each ruling is quoted under its call as "Owner, 2026-12-15:".

The rulings add no tier and no allowlist. Device admission is by feature check only (section 1).

### OC1. Required Vulkan core version

Today master requests 1.3 but checks 1.2 headless and nothing windowed. #343 checks 1.3 on both paths.

[accel-lang-design.md:145](../accel-lang/accel-lang-design.md), an accepted design, already says: "The target is a fixed profile, not the running device: Vulkan 1.3 plus the minimum-spec feature set of Q12.2 (RDNA3 and Ada class: mesh shaders, ray query, descriptor indexing, 64-bit atomics)." This call may already be settled by it. The owner confirms.

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. Vulkan 1.3 | none beyond #343 | none | Older Windows drivers in the reports are 1.3 (G33043, G24407); all pass |
| B. Vulkan 1.4 | raise one constant | none | Excludes drivers in G33043 and G24407; lavapipe needs Mesa 25.0.0 or later |

Default: **A, Vulkan 1.3.** It matches the S12 profile at [accel-lang-design.md:145](../accel-lang/accel-lang-design.md) and #343.

**Ruling.** Owner, 2026-12-15: A, Vulkan 1.3.

### OC2. Minimum driver versions per vendor

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. No version floor; the feature check at startup decides | small | none | A buggy old driver that reports the features passes |
| B. Version floor per vendor | small code, research per vendor | none | First NVIDIA driver with `VK_EXT_mesh_shader` is not verified; AMD first regular driver is 23.3.2 by snippet only |
| C. A blocklist of known-bad drivers | ongoing upkeep | none | Needs evidence the project does not have yet |

Default: **A**, plus the driver versions of G33043 and G24407 recorded as "known good" on this page.

Ruling fit: no ruling names a driver version. A leaves the feature check as the only gate.

**Ruling.** Owner, 2026-12-15: A. No driver version floor; the startup feature check decides. Record the report drivers as known good: 560.94 (G33043) and 2.0.283, driverInfo 23.20.11.04 (G24407); also 621.1.0.0 (G52754, read in the OC6 check).

### OC3. Does the class include mobile parts and iGPUs?

Candidates: RTX 4050 Laptop (Ada), Radeon 780M (RDNA3 iGPU).

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. Architecture class; any part that passes the startup check runs | none | none | Budgets (Q15.1) do not hold on these parts; 780M Windows mesh stability (OC7) |
| B. Refuse integrated: refuse by `deviceType` | small | none | Refuses the 780M only. `deviceType` cannot tell a laptop discrete GPU from a desktop one (from knowledge, not verified), so the RTX 4050 Laptop still runs |
| C. Desktop discrete only, by a device-ID list | medium; the list needs upkeep per SKU | none | Refuses parts that meet every feature; laptop developers locked out |

Default: **A.** Q15.1 names the RTX 4070 as the budget baseline; it says nothing about other parts.

Ruling fit: Q12.2 names an architecture class and no form factor. A reads "class" as the architecture; B and C narrow it. None adds a tier.

**Ruling.** Owner, 2026-12-15: A. Architecture class; any part that passes the startup check runs.

### OC4. Intel Arc and anything outside the class

This is a default change at device selection. #343 already throws `"no GPU with these capabilities found"` (`Device.cpp:160`, `:196`) with the log line `"No vk::PhysicalDevice provides Vulkan 1.3 with synchronization2, timelineSemaphore and dynamicRendering"`.

Two sources define the minimum spec differently (section 6): Q12.2 as a class, [accel-lang-design.md:145](../accel-lang/accel-lang-design.md) as a feature set with a startup rejection. This call does not resolve that conflict.

| Option | Effort | Runtime cost | Risk | Ruling fit |
|---|---|---|---|---|
| A. Feature gate only: extend the #343 check to the full section 3.2 set; the message names the missing feature | small | one query at startup | Parts outside the class that expose every feature run untested | Widens admission beyond Q12.2; needs a new ruling |
| B. Class gate: A's check plus an allowlist by vendor and architecture (RDNA3, Ada); refuse the rest | medium; device-ID lists need upkeep | one query at startup | Refuses capable hardware; new SKUs need list updates; refuses lavapipe (see below) | Matches Q12.2 ("against that class only") |
| C. A plus "run unsupported": parts outside the class that pass the feature check log a warning | small | one query at startup | Users report bugs on untested hardware | A run mode outside the class is a soft tier, against the S12 row ("no optional tiers are designed in now"); needs a new ruling |

Default: **B.** It is the only option that does not widen admission beyond Q12.2's wording. A and C stay options; each needs a new ruling.

- Who A and C admit (from knowledge, not verified): Turing, RDNA2 and Intel Arc parts expose mesh shaders and ray query on current drivers. A feature-only gate admits them, not only "older parts".
- Cost of B: lavapipe is not an RDNA3 or Ada part. A class allowlist refuses it and breaks the `gpu` CI job of OC5.
- Admitting lavapipe is itself an exception to "class only". That exception is OC9.

**Ruling.** Owner, 2026-12-15: A. Feature check only: the full section 3.2 set, and the message names the missing feature.

New ruling, Owner, 2026-12-15: parts outside the RDNA3 and Ada class that pass the feature check run, but come with no guarantee (not tested, not supported). This is not a tier: no code path differs. The class of Q12.2 stays the tested and guaranteed class.

### OC5. lavapipe for CI

Rules (verbatim):

- [gpu-test-harness-design.md:45](../quality-and-process/gpu-test-harness-design.md): "**One contract for every implementation**: a software GPU such as lavapipe must meet the same contract as real hardware (owner, 2026-11-14). There are no baselines per implementation. If lavapipe misses a contract, either the contract is tighter than the Vulkan precision rules allow or the shader relies on precision it should not. Both need a person to look; the harness never adjusts a contract by itself."
- [gpu-test-harness-design.md:104](../quality-and-process/gpu-test-harness-design.md): "| W26.3 | CI on lavapipe with the same contracts. |"
- [ci-design.md:15](../quality-and-process/ci-design.md), Q62.1: "GitHub-hosted runners with lavapipe for unit and small automated tests, without stressing the runners. Evidence that needs a real GPU (performance, driver behaviour, image quality at scale) is produced on a developer workstation with the local fixture and benchmark tools and attached to the issue or ticket; W62.1 defines that evidence format and the CI job that validates an attached report. No self-hosted GPU runner for now."
- [ci-design.md:227](../quality-and-process/ci-design.md): "| `gpu` | Debug (validation layer is Debug-only today, W26.2 open item 1) | `Engine.Graphics.Gpu.Test` on lavapipe, `VK_DRIVER_FILES` pointing at the pinned `lvp_icd.x86_64.json` | 30 min | issue |"
- [accel-lang.md:128](../accel-lang/work.md): "a mesh-shader test and a ray-query shadow test pass in the harness on a capable GPU and skip with a recorded reason on lavapipe."

Gap: once startup refuses a device below the spec, lavapipe must pass the full check or the `gpu` job gets no device. Mesh needs Mesa 23.2. Ray query and acceleration structures need Mesa 24.1.0. `shaderInt64` on lavapipe is not verified. The pinned `pal1000/mesa-dist-win` version is not named on the site.

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. Pin Mesa 24.1.0 or later (25.0.0 or later if OC1 picks 1.4); extend Spike S5 to dump the section 3.2 feature bits | small | none | Mesa feature bits for `taskShader`, `meshShader`, `shaderInt64` unverified until S5 runs |
| B. Headless test exemption from the minimum-spec check | small | none | Contradicts "one contract for every implementation"; reads as a tier |
| C. Drop lavapipe from the `gpu` job | none | none | Contradicts Q62.1 and W26.3 |

Default: **A.** If S5 shows lavapipe runs mesh and ray query, the "skip on lavapipe" in accel-lang.md:128 becomes stale.

Link: if OC4 picks B, lavapipe also needs the OC9 exception, whatever this call picks.

**Ruling.** Owner, 2026-12-15: A. Pin Mesa 24.1.0 or later for lavapipe; spike S5 dumps the section 3.2 feature bits.

### OC6. Ruling features the class does not guarantee

No conflict found. Every section 3.2 row that was read in G33043, G24407, G51900 and G38395 reads true. Rows not read: some mesh workgroup limits and the bindless set-size limit on the RX 7600 (see section 3.2). The non-uniform indexing flags, the per-type update-after-bind flags and `VK_KHR_deferred_host_operations` are read from automated summaries only (†). This is report evidence, not a vendor guarantee. The RTX 4060 desktop and the desktop RTX 4070 are not verified.

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. Accept the report evidence | none | none | A desktop driver could differ from the laptop report |
| B. Attach a `vulkaninfo` dump from the owner's RTX 4070 as Q62.1 evidence | small, owner hardware | none | none |

Default: **B.**

**Ruling.** Owner, 2026-12-15: check the feature rows against vulkan.gpuinfo.org reports instead of an owner `vulkaninfo` dump.

#### OC6 check (2026-12-15)

Reports read:

- RTX 4070 (desktop), Windows 11, driver 621.1.0.0 (driverInfo 621.01): [G52754](https://vulkan.gpuinfo.org/displayreport.php?id=52754). The id came from a search result; the report listing pages returned no rows when fetched.
- RX 7600, Windows 11, driver 2.0.283 (driverInfo 23.20.11.04, API 1.3.262): [G24407](https://vulkan.gpuinfo.org/displayreport.php?id=24407). This is the report already used in section 3.2. The site lists a newer API for the RX 7600 (1.4.355); no newer Windows report was found or read.

Both reports were read through an automated summary of the first 100,000 of about 370,000 and 335,000 characters. Treat every cell as † (not checked by hand). Rows not asked are "not verified". API version of G52754 was not read.

| Section 3.2 row | RTX 4070 desktop (G52754, 621.1.0.0) | RX 7600 (G24407, 2.0.283) |
|---|---|---|
| Mesh and task shaders | true / true (meshShader, taskShader; VK_EXT_mesh_shader and VK_NV_mesh_shader) | true / true |
| Mesh output limits | 256 / 256 (EXT); NV 256 / 512 | 256 / 256 |
| Mesh and task workgroup size | not verified (not asked) | not verified (not asked) |
| Ray query | true | true |
| Acceleration structures | true | true |
| `VK_KHR_deferred_host_operations` | supported, revision 4 | supported, revision 4 |
| `runtimeDescriptorArray` | true | true |
| `descriptorBindingPartiallyBound` | true | true |
| `descriptorBindingUpdateUnusedWhilePending` | true | true |
| Per-type update after bind (sampled image, storage buffer, storage image) | true / true / true | true / true / true |
| Non-uniform indexing (sampled image, storage buffer) | true / true | true / true |
| `maxDescriptorSetUpdateAfterBindSampledImages` | 1048576 | 4294967295 |
| `bufferDeviceAddress` | not verified (not asked) | not verified (not asked) |
| `shaderBufferInt64Atomics` | true | true |
| `shaderImageInt64Atomics` | true (`VK_EXT_shader_image_atomic_int64`) | true |
| `shaderInt64` | true | true |

Result: every row that was read is supported on both parts. The RTX 4070 desktop column no longer rests on the laptop report G33043 for these rows. Mesh and task workgroup limits and `bufferDeviceAddress` stay "not verified" for both.

### OC7. Windows RDNA3 mesh stability (risk)

A third-party report says native task and mesh draws time out on a 780M on Windows, and that RADV resets within minutes on RX 6000, 7000 and 9000. Single source, not verified: https://github.com/zortos293/Lichii/pull/814 .

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. Record as a risk; recheck when W12.3 lands its mesh test | none | none | Found late |
| B. Run the W12.3 mesh test on an RDNA3 Windows card before the mesh path merges | owner or contributor hardware | none | Needs access to the hardware |

Default: **A**, with B when hardware is available.

**Ruling.** Owner, 2026-12-15: A. Record as a risk; recheck when W12.3 lands its mesh test.

### OC8. Which 64-bit atomics the Q12.2 S12 row means

Q12.2 (S12 row) says "64-bit atomics". Q15.3 places the 64-bit path in S18. The image form is a recommendation only ([research-open-topics.md:280](../../sources/research-open-topics.md)).

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. `shaderBufferInt64Atomics` and `shaderInt64` in the startup check now; image atomics decided with QSG.16 | small | none | Startup check changes again at S18 |
| B. Both buffer and image 64-bit atomics now | small | none | Ties the check to an open S18 choice |

Default: **A.**

**Ruling.** Owner, 2026-12-15: A. `shaderBufferInt64Atomics` and `shaderInt64` go in the startup check now; image atomics are decided with QSG.16 (S18).

### OC9. Admitting lavapipe as an exception to the class (linked to OC4 and OC5)

Q12.2 ([render-graph-gpu-driven.md:110](work.md)): "W15.0 records the feature matrix against that class only." lavapipe is a CPU implementation, neither RDNA3 nor Ada. Under OC4 B it is refused, and the `gpu` job ([ci-design.md:227](../quality-and-process/ci-design.md)) gets no device, against Q62.1 ([ci-design.md:15](../quality-and-process/ci-design.md)).

| Option | Effort | Runtime cost | Risk |
|---|---|---|---|
| A. Named exception: admit lavapipe by driver ID (`VK_DRIVER_ID_MESA_LLVMPIPE`, from knowledge, not verified), still through the full feature check | small | none | An exception to "class only"; needs a new ruling |
| B. No exception; the `gpu` job keeps only tests that need no minimum-spec device | medium; split the tests | none | Most GPU tests leave CI; partly against Q62.1 and W26.3 |
| C. No exception; drop lavapipe from the `gpu` job (OC5 C) | none | none | Against Q62.1 and W26.3 |

Default: **A**, if OC4 picks B. Under OC4 A or C this call is moot; lavapipe then needs only the feature bits of OC5.

**Ruling.** Owner, 2026-12-15: moot. General owner rule: the engine never uses driver-ID, vendor or architecture allowlists or blocklists for device admission; admission is by feature check only. lavapipe passes or fails the same check.

## 6. Conflicts

The rulings stand. Rows settled by the owner rulings of 2026-12-15 are marked; the other rows are not settled by them.

| Source | Text (verbatim) | Ruling it contradicts |
|---|---|---|
| Issue #95, "What should the system provide?" | "A decided GPU minimum spec (descriptor indexing and 64-bit atomics required; mesh shaders and ray query optional with compute fallbacks), recorded as an ADR." | Q12.2: "mesh shaders and ray query required"; S12 row: "no optional tiers are designed in now" |
| Issue #95, "Left for later" | "micropolygon clusters and software raster (S18), virtual shadow maps (S19), mesh-shader path, deferred versus forward-from-visibility-buffer final decision (made here, revisited with S22)." | Q12.2 makes mesh shaders required; W12.3 plans the mesh pipeline ([accel-lang.md:126](../accel-lang/work.md)) |
| [accel-lang.md:167](../accel-lang/work.md), Questions row | "GPU minimum spec (shared with S15): descriptor indexing and 64-bit atomics required; mesh shaders and ray query optional? \| W12.1, W15.0 \| Yes to that split; baseline named as RDNA2 and Turing class" | Q12.2 at accel-lang.md:155 ("RDNA3 and Ada Lovelace class") |
| [render-graph-gpu-driven.md:127](work.md), Questions default | "RTX 2070 or RX 6600 class, 16.6 ms at 1440p" | Q15.1: "Baseline GPU is the RTX 4070." |
| [accel-lang-design.md:145](../accel-lang/accel-lang-design.md) (accepted design) | "Vulkan 1.3 plus the minimum-spec feature set of Q12.2 (RDNA3 and Ada class: mesh shaders, ray query, descriptor indexing, 64-bit atomics)." and "A device below the minimum spec is rejected once at startup, never per shader, so the device is not part of the variant key." | Q12.2, [render-graph-gpu-driven.md:110](work.md), defines the minimum spec as a class: "RDNA3 and Ada Lovelace class, mesh shaders and ray query required. W15.0 records the feature matrix against that class only." The design defines it as a feature set. Settled by OC4 (Owner, 2026-12-15: A, feature check only): the feature set at accel-lang-design.md:145 decides admission, and the Q12.2 "class" stays the tested and guaranteed class |
| [topics/render-graph-gpu-driven.md:42](index.md) | "descriptor indexing and 64-bit atomics are required; mesh shaders and ray query are optional with compute fallbacks" (already marked stale there) | Q12.2 |

## 7. ADR

Accepted by the owner on 2026-12-15 as [ADR-0015: GPU minimum spec, admitted by feature check](../../decisions/adr/0015-gpu-minimum-spec.md). The draft that stood here moved there.

## 8. Draft text for #95

A draft only. The issue is not touched; posting is the owner's.

Replacement for the fifth bullet of "What should the system provide?":

> - A decided GPU minimum spec: RDNA3 and Ada Lovelace class, with mesh shaders, ray query, descriptor indexing and 64-bit atomics required and no optional tiers (Q12.2); RTX 4070 as the baseline GPU, frame budget 16.6 ms at 1440p until the owner states otherwise (Q15.1). Parts outside the class that pass the feature check run, untested and unsupported (OC4). Feature matrix: https://heliogrim.github.io/Heliogrim-Pages/architecture/gpu-minimum-spec/ (URL not verified). Recorded as ADR-0015.

"Left for later" needs an owner word on "mesh-shader path" (section 6). This draft does not change it.

## 9. Not checked

- RTX 4060 reports: none found. The desktop RTX 4070 was read in G52754 (OC6 check), by automated summary only.
- RTX 4050 Laptop on Windows: no full report.
- RX 7900 XTX and 780M on Windows.
- Any lower desktop RDNA3 part than the RX 7600.
- The Adrenalin release behind G24407 (driverInfo 23.20.11.04).
- The first NVIDIA driver with `VK_EXT_mesh_shader`.
- Rows not read in any report: swapchain, multiview, `shaderInt8`, `separateDepthStencilLayouts`, subgroup size control on NVIDIA, formats `R32G32_UINT` and `D32_SFLOAT`.
- Cells marked † come from automated summaries of G33043, G24407 and G52754; not checked by hand.
- The specification dependencies of `VK_KHR_acceleration_structure` and `VK_KHR_ray_query` (from knowledge; the registry lookup redirected and was not followed).
- The core-version guarantees in sections 3.1 to 3.3 (from knowledge, not checked against the specification).
- What `deviceType` reports for laptop discrete GPUs (OC3). The lavapipe driver ID is no longer needed (OC9 is moot).
- lavapipe: actual device `apiVersion` on Mesa 25.x and 26.x; feature bits for `taskShader`, `meshShader`, `shaderInt64`; Mesa versions for the DONE rows.
- The pinned `pal1000/mesa-dist-win` version in CI.
- Intel Arc, RDNA2 and Turing feature support.
- The Khronos specification pages themselves, except as quoted in research-open-topics.md:276.
- The vendored Vulkan header version (not tracked in git).
- `Surface.cpp` and `Swapchain.cpp` format and present-mode requirements.
- Line numbers in issue #95 (quoted by section instead).
- Line numbers in accel-lang.md and render-graph-gpu-driven.md are from the uncommitted working tree; they shift if those files change.
- The site URL in section 8.
- Not fixed here, reported only: a blank line at [render-graph-gpu-driven.md:116](work.md) splits the Decisions table, so the Q15.2 row renders without a header on the site.
