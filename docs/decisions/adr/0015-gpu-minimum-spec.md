# ADR-0015: GPU Minimum Spec, Admitted by Feature Check

**Date**: 2026-12-15 (owner)
**Status**: accepted
**Source**: [#95](https://github.com/Heliogrim/Heliogrim-Engine/issues/95), [W15.0](../../topics/render-graph-gpu-driven/work.md), [GPU minimum spec](../../topics/render-graph-gpu-driven/gpu-minimum-spec.md)

## Context

The GPU-driven renderer (S15), the shader toolchain (S12) and render graph v2 (S14) need mesh shaders, ray query, descriptor indexing and 64-bit atomics. Rulings Q12.2 and Q15.1 named the class and the baseline card. [accel-lang-design.md:145](../../topics/accel-lang/accel-lang-design.md) defines the minimum spec as a feature set with one startup rejection.

## Decision

- We require Vulkan 1.3 and the feature set of section 3.2 of the [GPU minimum spec](../../topics/render-graph-gpu-driven/gpu-minimum-spec.md), including `shaderBufferInt64Atomics` and `shaderInt64`. Image atomics are decided with QSG.16 (S18).
- Device admission is by this feature check only. The message names the missing feature. There is no driver version floor, and no driver-ID, vendor or architecture allowlist or blocklist.
- The tested and guaranteed class is RDNA3 and Ada Lovelace (Q12.2); the RTX 4070 is the budget baseline (Q15.1). A part outside the class that passes the check runs, with no guarantee: not tested, not supported. This is not a tier; no code path differs.
- lavapipe passes or fails the same check. CI pins Mesa 24.1.0 or later; spike S5 dumps the feature bits.

### Amendment 2026-12-22: indirect draws and storage-buffer limits (OC8 A, W15.10)

Decided by the owner on 2026-12-18 (OC8 = A, [gpu-driven-design.md 14.0](../../topics/render-graph-gpu-driven/gpu-driven-design.md)) and 2026-12-20 (storage-buffer limits, 18.15.0). First user: W15.10 (the indexed indirect count draw and its count split).

- The admission check also requires the features `drawIndirectCount` (Vulkan 1.2), `multiDrawIndirect` and `drawIndirectFirstInstance` (Vulkan 1.0). None of them is required by Vulkan 1.3. They are enabled explicitly; the message names the missing feature.
- It also requires these limits; the message names the limit, its value and the requirement:
  - `maxDrawIndirectCount` at least 65535 (the specification minimum when `multiDrawIndirect` is supported). The renderer splits a draw above the device's value, one GPU count per sub-range.
  - `maxPerStageDescriptorStorageBuffers` and `maxDescriptorSetStorageBuffers` at least 20, the largest set-1 storage-buffer count of any W15.2 pass (counted from the design text for `cull::instances`, not from a built pass). The chunk whose pass needs more raises the value here. Specification minimums are 4 and 24, so a device can fail this check.
- `maxStorageBufferRange` is not an admission minimum; it is clamped. No minimum beyond the specification's 2^27. Both legacy pool buffers clamp to `min(maxBufferSize, maxStorageBufferRange, 2 GiB)`, rounded down to whole elements, on all vendors (OC6 = A, for now), so a pool buffer always fits one storage descriptor.
- lavapipe (Mesa 24.1.0, read from source): all three features supported; `maxDrawIndirectCount` 4294967295; both storage-buffer limits 1000000; `maxStorageBufferRange` 2^27, so its legacy pool buffers would clamp to 128 MiB.
- The full section 3.2 check stays with its own row (W15.23, OC-P6 = A).

### Amendment 2026-12-24: non-uniform indexing of storage-image arrays (#552 A)

Decided by the owner on 2026-12-24 (#552, option A). First user: B5 (W11.9), which already requires and enables the feature at startup; this amendment brings the ADR in line with that check.

- The admission check also requires `shaderStorageImageArrayNonUniformIndexing` (Vulkan 1.2). The message names the missing feature. Section 3.2 lists it beside the sampled-image and storage-buffer bits.
- Checked on 2026-12-24: RTX 4070 Laptop (G33043, 560.94), RTX 4070 (G52754), RTX 4050 Laptop (G38395, 570.133.7), RX 7600 (G24407, 2.0.283; G51900, Mesa 26.2.2), RX 7900 XTX (G40820, Mesa 25.1.6), Radeon 780M (G40620, Mesa 25.1.4): all support it. lavapipe Mesa 24.1.0 sets it true (`lvp_device.c:377`). RTX 4060 desktop is not verified.
- The storage-image update-after-bind feature stays deferred with its first user (design 11.1, "Storage images deferred").

## Alternatives Considered

### Class gate with a vendor and architecture allowlist

- **Pros**: admits only tested hardware.
- **Cons**: refuses capable parts; new SKUs need list updates; refuses lavapipe unless it gets an exception.
- **Why not**: the owner rules out allowlists and blocklists for admission.

### RDNA2 and Turing class, mesh and ray query optional

- **Pros**: more hardware runs the engine.
- **Cons**: compute fallbacks for mesh and ray query; two paths per feature to test.
- **Why not**: Q12.2 ruled no optional tiers; a backport is later, separate work.

### Feature tiers selected at runtime

- **Pros**: one binary for a wide range of GPUs.
- **Cons**: the device enters the variant key; every pass needs a tier matrix.
- **Why not**: accel-lang-design.md:145 fixes one profile, "so the device is not part of the variant key".

### Driver version floor per vendor

- **Pros**: excludes known-old drivers.
- **Cons**: research per vendor; the first NVIDIA driver with `VK_EXT_mesh_shader` is not verified.
- **Why not**: the feature check already decides; the report drivers are recorded as known good.

## Consequences

### Positive

- One render path per feature; one shader profile.
- One startup check replaces per-shader feature checks and device lists; lavapipe needs no exception.

### Negative

- Parts outside the class that pass the check run without any test or support promise.

### Risks

- Windows RDNA3 mesh stability (third-party report, not verified); recheck when W12.3 lands its mesh test.
- The feature rows rest on vulkan.gpuinfo.org reports read through automated summaries, not on a dump from the owner's hardware.
