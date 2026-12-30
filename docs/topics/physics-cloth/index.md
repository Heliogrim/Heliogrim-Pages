# Physics and Cloth

**Systems**: S34, S35 · **Track** C · **Milestone** M4
**Status**: <span class="hg-status summary">plan</span>. Research from [simulation](../../sources/research-simulation.md) sections 1 and 2 (Jolt documentation verified; solver literature unverified).
**Built**: [Physics](../../systems/physics/index.md) (system page: how to use what exists).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).
**Work**: [work packages and owner decisions](work.md).

## Pages

Explorations, designs and reviews for this topic. The [map](../../map.md) lists every page with its type.

| Page | Status | Scope |
|------|--------|-------|
| [Jolt build options and job bridge](physics-exploration.md) | <span class="hg-status exploration">exploration</span> written 2026-12-18, waiting for owner review | W34.0 spike: cost of double precision and of the deterministic option, `FiberJobSystem` on the fiber scheduler, seven owner calls, two ADR drafts |
| [Physics v2 wrapper layer](physics-v2-design.md) | <span class="hg-status design">design</span> written 2026-12-19, owner calls P1 to P8 ruled | W34.1: seam types with Jolt behind them, `FiberJobSystem` with width cap, stop rule, temp allocator, physics origin per world, body tiers, debug renderer per role, verification |

## Target

- **Physics v2**: Jolt integrated fully (shapes, constraints, characters, vehicles, heightfields, soft bodies), precision and determinism decided and configured, the job system bridged to the fiber scheduler, large-world positions, server simulation islands per cell, deterministic mode for replay.
- **Cloth and soft bodies**: XPBD cloth with character collision and LOD; cloth never feeds gameplay.

## Current state (checked 2026-11-07)

Since 2026-12-20 the engine has its own layer in front of Jolt, with queries, double positions and jobs on fibers: [Physics](../../systems/physics/index.md). The list below is the state before that.

- Jolt vendored as a shared library with `CROSS_PLATFORM_DETERMINISTIC` off, `OBJECT_LAYER_BITS` 16, exceptions and RTTI off, Vulkan debug renderer on. `Engine.Physics` initialises it; `Engine.Physics.Scene` is a `SceneSystem` with a registry; `Engine.Physics.Scene.Model` has box and sphere collision models reading `getUniverseTransform`; `Engine.Physics.Schedule` has a stage. No characters, vehicles, constraints, heightfields or queries exposed.

## Research summary

- Jolt (verified): sequential impulse solver with warm starting and a position pass, island splitting for parallel solve, XPBD soft bodies, symplectic Euler; islands sleep as a whole; `LinearCast` continuous collision can miss fast-rotating long objects; same binary and call order give determinism, cross-platform needs the CMake option (about 8% slower per Jolt's own statement, less tested) plus application discipline (no `std::sort`, `std::hash`, std trig; precise FP, no contraction); broadphase queries are not deterministic; the float build is accurate to about 5 km from the origin; `JPH_DOUBLE_PRECISION` stores positions as doubles (5 to 10% slower), broadphase stays float; bodies and constraints cannot be shared between `PhysicsSystem` instances; `Update` fans out through a `JobSystem` interface with callbacks from multiple threads.
- Solver background: XPBD (Macklin et al. MIG 2016) and small steps beat iterations (SCA 2019) have verified abstracts; Catto 2005 and later, PhysX 5 TGS and Havok's deterministic option remain unverified.
- Cloth (abstracts verified 2026-11-07): PBD (Müller et al., VRIPhys 2006), XPBD (MIG 2016), Unified Particle Physics (TOG 2014), strain limiting (Provot 1995, Thomaszewski 2009), Chaos Cloth and NvCloth as shipped references; collision through capsule proxies on the skeleton; LOD by iteration and particle count, baked beyond distance.
- SIGGRAPH 2026 (full text read 2026-11-22, [source](../../sources/research-siggraph-2026.md)): [Better Bending](../../sources/research-siggraph-2026.md#p3811373) recommends quadratic bending with an intrinsic-Delaunay Laplacian for rest-flat cloth and shows dihedral bending does not converge; its benchmarks suit golden tests. [Divide and Truncate](../../sources/research-siggraph-2026.md#p3811143) is a solver-agnostic GPU post-step that keeps cloth penetration-free (0.4 to 1.8 ms per step on small scenes, CUDA). [M-ABD](../../sources/research-siggraph-2026.md#p3811276) solves 1.5K-link articulated scenes in 2 to 17 ms on one CPU thread, a spike candidate for chains, ropes and ragdolls against Jolt. [PR-Cage](../../sources/research-siggraph-2026.md#p3811300) cooks tight enclosing collision cages in seconds. [Distributed ABD](../../sources/research-siggraph-2026.md#p3811106) gives an overlap-band and load-balancing model for cross-cell handover.
- SIGGRAPH 2025 ([source](../../sources/research-siggraph-2022-2025.md), full text read 2026-11-22): [Offset Geometric Contact](../../sources/research-siggraph-2022-2025.md#p3731205) (TOG 44(4), CC BY 4.0) is the contact model under Divide and Truncate: about 5.5 ms per step for 15K vertices on an RTX 4090, but it needs an energy-based solver (VBD), not XPBD. [Domain-decomposed projective dynamics](../../sources/research-siggraph-2022-2025.md#p3731182) is the CPU reference if Jolt soft bodies fall short (200 to 1060 ms per step at 150K to 1.1M DOF on 32 cores). [Optimal cloth mesh resolution](../../sources/research-siggraph-2022-2025.md#p3721238-3730619) gives a closed-form particle spacing usable for LOD tiers.

## Guidance

### S34 Physics v2

- **Decide once, early**: `JPH_DOUBLE_PRECISION` on (the MMO world target and S07 make per-region rebasing more complex than the 5 to 10% cost), `CROSS_PLATFORM_DETERMINISTIC` off by default with a deterministic build profile that turns it on for replay and rollback tests (S59). Record both as ADRs.
- **Job bridge**: implement Jolt's `JobSystem` on the fiber scheduler (S02) with a Critical-lane fan-out; callbacks are queued into the ACS stage that owns the component, not applied from Jolt's threads.
- **Scene system**: extend `PhysicsSceneSystem` with the full shape set (convex, mesh, heightfield per terrain tile, compound), constraints, character controllers, vehicles, ragdolls (from the animation skeleton, S36), queries (ray, shape cast, overlap) exposed as a scene query service shared with picking (S44).
- **World and islands**: one `PhysicsSystem` per world-partition cell group on the server (bodies cannot be shared across systems, so cross-cell interaction is an explicit handover with the cell authority, S57); the client runs one system for its loaded cells; positions are doubles with Jolt's base offset for queries.
- **Determinism discipline**: physics bundles compile with strict FP; a clang-tidy check bans `std::sort` and std trig there; the state-hash harness (S59) runs the physics test scenes.

### S35 Cloth and soft body

- Start with Jolt soft bodies (XPBD) for cloth: no new dependency, shares the collision world, CPU cost measured per instance. A GPU XPBD solver as a compute stage (S24 infrastructure) is the upgrade if crowd-scale cloth is needed.
- Cloth runs after skinning in the animation pipeline (S36) against capsule colliders bound to bones; LOD tiers by distance; far cloth is vertex-skinned.
- Cloth results never feed gameplay or the server.

## Done when

- Characters, vehicles, ragdolls and heightfield terrain simulate in a test scene; 10k sleeping bodies cost near zero; a replay of a physics scene gives identical hashes in the deterministic profile.
- A body 100 km from the origin simulates without precision artefacts.
- Jolt's update runs on fibers and the trace shows the fan-out; no callback touches ACS from a Jolt thread.
- A cloth cape collides with its character at 60 Hz; 100 cloth instances stay within the stated budget.

## Open decisions

- Server-side physics scope at MMO density (full rigid bodies versus kinematic proxies for most actors).
- GPU cloth timing.
- Cloth bending constraint: quadratic bending (intrinsic Delaunay) for rest-flat cloth versus dihedral; see [Better Bending](../../sources/research-siggraph-2026.md#p3811373).
- GPU cloth solver family: XPBD as W35.3 says, or VBD, which OGC and Divide and Truncate require; see [gap 1](../../sources/research-siggraph-2022-2025.md#gaps-in-the-plan-these-papers-expose).
