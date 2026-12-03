# Research: Physics v2 and Cloth

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/physics-cloth.md) and [work packages](../work/physics-cloth.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

- Serves W34.0 (build options, job bridge spike), W34.1 (design: wrapper layer, worlds per cell group, adaptive body tiers Q34.2), W34.2 to W34.4 (job bridge, shapes, characters, vehicles, ragdolls, heightfields, deterministic profile), W35.1 to W35.3 (cloth design, Jolt soft-body cloth, later GPU XPBD cloth).
- Rulings taken as given: Jolt stays vendored (the wrapper layer is the seam); Q34.1 double precision if cost is at most 10%; Q34.2 design level 3, implement level 2; Q34.3 debug renderer only in roles with a GPU; Q35.1 crowd cloth is not first release; physics needs no determinism for sync ([agent-sync exploration](../../architecture/agent-sync-exploration.md)); the XPBD agent solver and T1 contact streaming are accepted in [engine-loop](../../architecture/engine-loop-exploration.md) (so this page does not re-open character crowd contact).
- Reused, not refetched: Jolt docs facts from [research-simulation](../sources/research-simulation.md#1-rigid-body-physics-quality-precision-determinism-scale) (full text read 2026-11-07), SIGGRAPH 2022 to 2026 papers from [2022-2025](../sources/research-siggraph-2022-2025.md) and [2026](../sources/research-siggraph-2026.md) (full text read 2026-11-22).
- Skipped: S44 picking (query service is only noted), animation retargeting and skeleton evaluation (see animation research), GPU compute infrastructure (S24).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Rigid-body core | Jolt (MIT, shipped in Horizon Forbidden West) | Box2D-style soft-step solver ideas for the agent layer | Replacing Jolt (trigger: measured wall at tier switch or body count) | PhysX 5 as replacement (GPU features CUDA-only) |
| Precision and determinism build | Measure `JPH_DOUBLE_PRECISION` (Q34.1); strict-FP discipline only if replay tests are kept | `CROSS_PLATFORM_DETERMINISTIC` profile for debugging and test replay | Cross-platform replay as a sync mechanism | Determinism as a design requirement |
| Job bridge | Custom `JobSystem` over fibers, callbacks queued out of Jolt threads | | Lock-step Jolt update inside the frame graph | Jolt's own thread pool alongside fibers |
| Server scope and tiers | Per-actor tier switch behind the wrapper (level 3); kinematic proxies default (level 2) | Overlap-band handover model for full bodies across cells | Mobile-game style reconciliation of tier changes with sync tiers | Full rigid bodies for all actors |
| Characters, vehicles, ragdolls, terrain | Jolt `CharacterVirtual`, `VehicleConstraint`, ragdoll with `GroupFilterTable`, `HeightFieldShape` | Hard/soft/motor keying for animated ragdolls | Specialist chain solver (M-ABD) for ropes, cables | Dynamic meshes against heightfields (Jolt forbids) |
| CPU cloth | Jolt soft bodies with skinned constraints and back-stop | Own CPU XPBD cloth on the fiber scheduler | Chaos-style panel/LOD config model | NvCloth (stale, GPU DX11) |
| GPU cloth (W35.3) | XPBD with small steps and graph-coloured Gauss-Seidel | VBD + OGC + Divide and Truncate | Domain-decomposed PD as CPU reference | Offline IPC-class solvers |
| Cloth model quality | Quadratic bending with intrinsic Delaunay Laplacian for rest-flat cloth; closed-form particle spacing for LOD tiers | Dihedral bending where rest shape is curved and accuracy is not needed | Cosserat bending (BAC) | Naive dihedral as the default |
| Cloth collision proxies | Bone-bound capsules; Jolt back-stop spheres | Cooked cages (PR-Cage) | | Full self-collision in first release |

## Rigid-body core, precision, determinism, job bridge  (Serves: W34.0, W34.2, W34.4, Q34.1)

- Jolt: MIT licence; sequential impulse, symplectic Euler, island splitting, XPBD soft bodies; shipped in Horizon Forbidden West and Death Stranding 2. Guerrilla reports doubled simulation frequency at less CPU time than the replaced commercial engine, plus lower memory and executable size (their statement, PS5-class target, not transferable as a number).
- Docs state double precision costs 5 to 10% and the cross-platform deterministic option about 8%; both are vendor statements, not independent measurements (W34.0 measures on Heliogrim scenes). Float is accurate to about 5 km. Serialized shape data depends on `JPH_DOUBLE_PRECISION`, so the flag is a content-format decision too.
- Threading facts that shape the bridge: `Update` locks all body and constraint mutexes; contact, activation and step callbacks run on several threads in unspecified order; the broadphase tree is rebuilt in the background during the next step; bodies cannot be added or removed during a step; several `CharacterVirtual` updates may run concurrently. This supports "queue events, apply in the owning ACS stage".
- Broadphase is a quad tree (4 children, SIMD-friendly); batch add is required for large body counts (single adds can degrade the tree and, in extreme cases, abort). Plan streaming loads as batches.
- Rocket League (Psyonix, GDC 2018) shipped server-authoritative physics with client prediction and rollback re-simulation on a modified open-source engine (Bullet); the lesson is control over the engine and fixed-step discipline, not a number. Heliogrim's ruling avoids physics determinism, so this is context for the reconciliation path only.
- Box2D v3 "Soft Step" (Catto, 2024) concludes that soft constraints plus substepping plus relaxation beat PGS/NGS variants and plain XPBD for rigid bodies in his tests; XPBD friction was hard to get right in that comparison. Relevant to the agent-solver design, not to replacing Jolt.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Jolt Physics docs and README | 2026, vendor docs (MIT) | full | **Should** | Already vendored, shipped, covers every surface in W34; numbers are vendor claims |
| [2] Rouwe, Horizon Forbidden West | GDC 2022 | abstract | **Should** | Shipped-title evidence for streaming and multithreaded game-object update fit |
| [3] Catto, Solver2D | 2024, Box2D blog (author's own work) | full | **Can** | Substep plus soft constraint design informs the XPBD agent layer; no numeric benchmarks on the page |
| [4] Cone, Rocket League physics | GDC 2018 | abstract (slides not machine-readable) | **Revisit** | Reconciliation by rollback re-simulation; only if physics replay ever returns |
| [5] PhysX 5 docs | 2024, vendor docs (BSD-3) | abstract | **Ignore** | Cloth, soft bodies and PBD particles run only on CUDA GPUs; Vulkan-only target |

## Server scope, adaptive tiers, cell handover  (Serves: W34.1, Q34.2)

- No primary source describes MMO-scale physics tiering; this is design territory. The only physics-specific facts: Jolt bodies and constraints cannot cross `PhysicsSystem`s (only shapes can), sleeping islands cost near nothing, `CharacterVirtual` is query-based and not in the world, `Character` is a cheap translate-only rigid body (Jolt docs, [1]).
- The three Jolt-native cheap tiers map naturally onto the ruled levels: kinematic body or `Character` (proxy), `CharacterVirtual` (query-only), full dynamic body; the tier switch is add/remove plus state copy and must happen between updates (no add/remove during a step).
- Distributed ABD (SIGGRAPH 2026) offers a handover model, not a solver: regions share an overlap band of width w = max(2 v_max dt, smallest body AABB diagonal) and plane positions move by PD control from per-frame timings. Its solver is offline (44 to 93 s per frame on RTX 4090 nodes), irrelevant.
- Tier switching interacts with sync tiers only through the actor identity; the ruling says they stay independent.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Jolt docs (islands, sleeping, character classes) | vendor docs | full | **Should** | Gives the proxy, query and full-body tiers for free |
| [6] Distributed ABD with adaptive consensus (Liu et al.) | SIGGRAPH 2026, CC BY 4.0 | full ([source](../sources/research-siggraph-2026.md#p3811106)) | **Can** | Overlap-band and PD load-balancing model for full bodies at cell borders |
| [4] Rocket League (Cone) | GDC 2018 | abstract | **Revisit** | Predict-everything-nearby lesson for client side of full-body tier |

## Characters, vehicles, ragdolls, heightfields, queries  (Serves: W34.2, W34.3)

- Jolt feature set (README and docs, [1]): `CharacterVirtual` with wall sliding, moving platforms, stairs, slope handling, custom local frame; wheeled, tracked and motorcycle vehicles via `VehicleConstraint`; animated ragdolls with hard keying, soft keying and motor posing, and mapping between high-detail animation skeletons and low-detail ragdoll skeletons; `HeightFieldShape` on a static body only; ray/shape casts and sensors.
- Known limits: `CharacterVirtual` updates after the world so small ordering artefacts appear (platform hover); dynamic meshes must not touch heightfields; cylinders are the least stable shape; dynamic meshes are expensive.
- M-ABD (SIGGRAPH 2026): articulated affine bodies solved directly (chains, trees, loops); one thread of a Ryzen 9950X3D: pulley with 1.5K links 2 ms; 27 ragdolls (1.5K links) 17 ms (table value; text says 33 ms); trees with 21 to 29K links 18 to 23 ms; contact is penalty-only; Jolt was not in the comparison, so "better than Jolt" is unproven. Fit is a rope/cable/chain specialist, not a ragdoll replacement.
- Müller et al. 2020 ("Detailed rigid body simulation with XPBD") is the XPBD rigid-body reference behind engine-loop's agent solver; only its listing was reachable.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Jolt docs and README | vendor docs | full | **Should** | One library covers characters, vehicles, ragdolls, heightfields |
| [8] M-ABD (He et al.) | TOG 45(4) 2026, CC BY 4.0 | full ([source](../sources/research-siggraph-2026.md#p3811276)) | **Revisit** | Trigger: Jolt chains or ropes drift in the W34.3 test scene |
| [9] Müller, Macklin, Chentanez, Jeschke, Kim, Detailed Rigid Body Simulation with XPBD | SCA 2020 | listed | **Revisit** | Cited for the agent layer; body not read here |

## Solver background (rigid and soft)  (Serves: W34.1, W35.1, W35.3)

- XPBD removes the iteration and timestep dependence of PBD stiffness by compliance with a Lagrange multiplier per constraint; the multiplier is the constraint force over the substep (used by engine-loop for crowd pressure). Small Steps reports n substeps with one iteration beat one step with n iterations on constraint error and damping; engine-loop quotes a cloth test of 13.5 ms (30 x 1) against 12.4 ms (1 x 30) with less stretching (abstract-level here, [verified in engine-loop](../../architecture/engine-loop-exploration.md)).
- Unified Particle Physics (FleX lineage) established particle-based cloth, soft bodies and fluids on GPU; PhysX 5 absorbed it but only for CUDA ([5]).
- Vivace (SIGGRAPH Asia 2016): randomised graph colouring each frame, independent unknowns per colour, whole algorithm on the GPU, works in both PD and PBD; the method behind a coloured Gauss-Seidel compute stage.
- VBD (SIGGRAPH 2024): vertex-level block Gauss-Seidel on the implicit Euler energy, unconditionally stable, fixed budget by capping iterations; reference implementation in the author's Gaia engine (licence not stated on the page).

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [10] Macklin, Müller, Chentanez, XPBD | MIG 2016 | abstract | **Should** | Compliance-based, iteration-independent stiffness; basis of Jolt soft bodies and Chaos cloth |
| [11] Macklin et al., Small Steps in Physics Simulation | SCA 2019 | abstract | **Should** | Substeps over iterations; cheap to adopt in any PBD/XPBD stage |
| [12] Müller et al., Position Based Dynamics | VRIPhys 2006 | abstract | **Ignore** | Superseded by XPBD (same authors); history only |
| [13] Macklin et al., Unified Particle Physics | TOG 33(4) 2014 | abstract | **Ignore** | Superseded in practice by XPBD with small steps; GPU PBD ideas are kept via [14] |
| [14] Fratarcangeli et al., Vivace | TOG 35(6) 2016 | abstract | **Should** | Colouring plus GS on GPU is the standard route to a parallel XPBD cloth stage |
| [15] Chen et al., Vertex Block Descent | TOG 43(4) 2024, CC BY 4.0 | abstract (page has no numbers) | **Can** | Stable energy-based alternative; required by OGC and D&T |
| [3] Catto, Solver2D | 2024 | full | **Can** | Soft Step as comparison point against XPBD friction handling |

## CPU cloth: Jolt soft bodies  (Serves: W35.1, W35.2, Q35.1)

- Jolt soft bodies: `SoftBodySharedSettings` with edge, dihedral bend, Cosserat rod, tetrahedron volume and long-range tether constraints, internal pressure, collision with rigid bodies. Skinned constraints tie vertices to animated joints with per-vertex `MaxDistance` (a sphere around the skinned position) and `BackStopDistance`/`BackStopRadius` (a sphere the vertex may not enter, stopping penetration of the character); `SkinVertices` is called each step.
- Stated limits: documented as a work in progress; soft bodies do not collide with each other; `AddImpulse` and angular velocity calls have no effect; rotation never updates; position and velocity queries return particle averages; regular constraints cannot act on soft bodies; contact callbacks run multithreaded and the other body is not stable. No stated LOD, self-collision or determinism guarantee; cost per instance is unmeasured, so the 100-instance budget is an open spike.
- Epic's Chaos Cloth is the shipped reference for config shape: Panel Cloth adds XPBD constraint types and LSV collision on top of the legacy constraints; collision comes from a physics asset transformed by bones; a tapered capsule shape exists for limbs; substeps and solver iterations are set per LOD, and removing the solver config at higher LODs falls back to skinning. The docs carry no numbers.
- NvCloth is a standalone GPU-leaning solver (README names 1.1.6 for PhysX 4); no activity or licence statement visible on the page; treat as stale.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Jolt docs, soft bodies | vendor docs | full (soft-body section) | **Should** | No new dependency; skinned back-stop fits capes; limits to measure |
| [16] Epic, Chaos Cloth / Panel Cloth docs | 2024 to 2026, vendor docs | abstract (two pages, partial) | **Can** | Model for per-LOD substep/iteration config and bone-capsule colliders |
| [17] NvCloth README | vendor repo | abstract | **Ignore** | Old PhysX-4 era, licence not confirmed, no Vulkan solver |

## GPU cloth and contact (later, W35.3)  (Serves: W35.3, open decision on solver family)

- Offset Geometric Contact (2025): contact force always orthogonal to the face, penetration prevented without CCD through per-vertex displacement bounds; CPU on Ryzen 7950X, GPU in NVIDIA Warp on RTX 4090: 50 cloth layers 6.3/11.5 ms avg/max per step on the GPU (0.21/0.55 s on the CPU); garment on animated body 9.6 ms on the GPU against 24 s for the C-IPC baseline. Needs an energy-based solver, so it pairs with VBD not XPBD.
- Divide and Truncate (2026): solver-agnostic post-step with exclusive regions per contact pair; 200 cloth layers, 4M vertices, 20M contacts 12.6 ms per step at dt 1/600 and 0.4 to 1.8 ms on small scenes, in CUDA on an unnamed GPU; handles animated colliders such as bone capsules; momentum is lost if iterations are cut, acceptable since cloth never feeds gameplay. A Vulkan port and XPBD pairing are inference.
- Domain-decomposed projective dynamics (2025): the CPU high-resolution reference (200 to 1060 ms per step at 150K to 1.1M DOF on 32 cores); not real-time, so it only matters if Jolt soft bodies prove inadequate for offline or cinematic use.
- Optimal cloth mesh resolution (2025): closed-form particle spacing, usable as the LOD tier generator.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [14] Vivace | 2016 | abstract | **Should** | Colouring scheme for XPBD compute |
| [11] Small Steps | 2019 | abstract | **Should** | Substep structure of the compute stage |
| [18] Chen et al., Offset Geometric Contact | TOG 44(4) 2025, CC BY 4.0 | full ([source](../sources/research-siggraph-2022-2025.md#p3731205)) | **Can** | Best-documented GPU cloth contact; forces the VBD choice |
| [19] Chen, Hsu, Ayman, Macklin, Divide and Truncate | SIGGRAPH 2026, CC BY 4.0 | full ([source](../sources/research-siggraph-2026.md#p3811143)) | **Can** | Penetration-free guarantee; CUDA only today, no code URL |
| [15] VBD | 2024 | abstract | **Can** | See above |
| [20] Domain-decomposed projective dynamics | SIGGRAPH 2025 | full ([source](../sources/research-siggraph-2022-2025.md#p3731182)) | **Revisit** | Trigger: Jolt cloth quality unacceptable and a CPU high-res path is wanted |
| [21] Optimal cloth mesh resolution | SIGGRAPH 2025 | full ([source](../sources/research-siggraph-2022-2025.md#p3721238-3730619)) | **Should** | Cheap, closed form, feeds LOD tier spacing |

## Cloth model quality: bending, collision proxies  (Serves: W35.1, open decision on bending)

- Better Bending (2026): dihedral Discrete Shells and Crouzeix-Raviart quadratic bending do not converge with mesh refinement; the director models DKT and DCS lose bending energy once a hinge closes below 90 degrees; recommends quadratic bending with an intrinsic-Delaunay Laplacian (QB(int)) for rest-flat cloth, constant Hessian (suits XPBD and PD is the review's inference); dihedral stays acceptable for curved rest shapes when accuracy is not needed; its benchmarks suit golden tests. Timings are hours per sequence in IPC on an M3 laptop, so no runtime numbers transfer.
- Jolt exposes dihedral bending natively; adopting QB(int) there is not possible without an own solver. This is a real fork for W35.1: Jolt-native dihedral (cheap, known limits) or own CPU/GPU XPBD with QB(int).
- PR-Cage (2026): progressive relaxation produces tight enclosing cages in seconds; cloth and rigid-contact proxies jitter less than competing cages. A cooking-time input for collision proxies, not a runtime piece.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [22] Chen, Vouga, Kaufman, Better Bending | TOG 45(4) 2026, CC BY 4.0 | full ([source](../sources/research-siggraph-2026.md#p3811373)) | **Should** | Settles the open bending question for rest-flat cloth; also golden tests |
| [23] PR-Cage | SIGGRAPH 2026 | full ([source](../sources/research-siggraph-2026.md#p3811300)) | **Can** | Cheaper, tighter collision proxies than hand-made capsules |

## Tension with rulings

- The work page keeps W34.4 (deterministic profile and replay hash) and the topic page's "Done when" requires identical replay hashes, while the agent-sync ruling says physics needs no determinism. Evidence does not conflict (Jolt determinism is a build option and docs flag broadphase queries as non-deterministic), but the chunk's value now rests on test and debug use only. Not flipped; flagged for the owner when W34.4 is scheduled.
- Q35.1 defers crowd cloth, yet Jolt soft bodies have no documented per-instance cost; the 100-instance "Done when" in W35.2 is unmeasured, not contradicted.

## Gaps

- No measurement of Jolt soft-body cost per instance, LOD behaviour or character-collider quality; needs the W35.1 spike. Jolt determinism and large-world docs sections were only read through the earlier source report (truncated fetch this time).
- No primary source for MMO-scale server physics tiering or proxy-to-full-body switch cost; Rocket League slides could not be machine-read (listed in effect). Needs a spike (W34.1) and a later search of GDC server-authoritative talks.
- Müller 2020 (XPBD rigid bodies), PhysX TGS docs, Havok and Catto 2005 not opened; Chaos cloth LOD figures and NvCloth licence unverified; VBD/Gaia licence and the D&T Vulkan port unverified.

## Sources

1. Rouwe, J. Jolt Physics documentation and README. https://jrouwe.github.io/JoltPhysics/ , https://github.com/jrouwe/JoltPhysics (MIT)
2. Rouwe, J. Architecting Jolt Physics for Horizon Forbidden West. GDC 2022. https://www.gdcvault.com/play/1027560/Architecting-Jolt-Physics-for-Horizon
3. Catto, E. Solver2D. Box2D blog, 2024. https://box2d.org/posts/2024/02/solver2d/ (Box2D: MIT)
4. Cone, J. It IS Rocket Science! The Physics of Rocket League Detailed. GDC 2018. https://www.gdcvault.com/play/1024972/It-IS-Rocket-Science-The , slides https://media.gdcvault.com/gdc2018/presentations/Cone_Jared_It_Is_Rocket.pdf
5. NVIDIA. PhysX 5.4 documentation. https://nvidia-omniverse.github.io/PhysX/physx/5.4.1/index.html (BSD-3 CPU source; GPU binaries proprietary)
6. Liu et al. Distributed Affine Body Dynamics with Adaptive Consensus. SIGGRAPH 2026. https://doi.org/10.1145/3799902.3811106 (CC BY 4.0)
7. (unused; Cone is 4)
8. He et al. M-ABD. ACM TOG 45(4), 2026. https://doi.org/10.1145/3811276 (CC BY 4.0)
9. Müller, Macklin, Chentanez, Jeschke, Kim. Detailed Rigid Body Simulation with Extended Position Based Dynamics. SCA 2020. https://matthias-research.github.io/pages/publications/publications.html (listing only)
10. Macklin, Müller, Chentanez. XPBD: Position-Based Simulation of Compliant Constrained Dynamics. MIG 2016. https://doi.org/10.1145/2994258.2994272
11. Macklin et al. Small Steps in Physics Simulation. SCA 2019. https://doi.org/10.1145/3309486.3340247
12. Müller, Heidelberger, Hennix, Ratcliff. Position Based Dynamics. VRIPhys 2006. https://matthias-research.github.io/pages/publications/publications.html
13. Macklin, Müller, Chentanez, Kim. Unified Particle Physics for Real-Time Applications. ACM TOG 33(4), 2014. https://doi.org/10.1145/2601097.2601152
14. Fratarcangeli, Tibaldo, Pellacini. Vivace: a Practical Gauss-Seidel Method for Stable Soft Body Dynamics. ACM TOG 35(6), 2016. https://doi.org/10.1145/2980179.2982437
15. Chen, Liu, Yang, Yuksel. Vertex Block Descent. ACM TOG 43(4), 2024. https://arxiv.org/abs/2403.06321 , https://doi.org/10.1145/3658179 (CC BY 4.0; code in Gaia, licence unchecked)
16. Epic Games. Panel Cloth Editor Overview; Chaos performance playbook. https://dev.epicgames.com/documentation/unreal-engine/panel-cloth-editor-overview
17. NVIDIA. NvCloth. https://github.com/NVIDIAGameWorks/NvCloth (licence not confirmed)
18. Chen et al. Offset Geometric Contact. ACM TOG 44(4), 2025. https://doi.org/10.1145/3731205 (CC BY 4.0)
19. Chen, Hsu, Ayman, Macklin. Divide and Truncate. SIGGRAPH 2026. https://doi.org/10.1145/3799902.3811143 (CC BY 4.0)
20. Domain-decomposed projective dynamics. SIGGRAPH 2025. https://doi.org/10.1145/3731182 (see [source](../sources/research-siggraph-2022-2025.md#p3731182))
21. Optimal cloth mesh resolution. SIGGRAPH 2025. https://doi.org/10.1145/3721238.3730619
22. Chen, Vouga, Kaufman. Better Bending. ACM TOG 45(4), 2026. https://doi.org/10.1145/3811373 (CC BY 4.0)
23. PR-Cage. SIGGRAPH 2026. https://doi.org/10.1145/3799902.3811300 (CC BY 4.0)
