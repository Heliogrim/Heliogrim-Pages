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
