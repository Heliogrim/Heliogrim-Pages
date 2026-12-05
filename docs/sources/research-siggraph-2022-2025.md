# Research: SIGGRAPH 2025, 2024 and 2022 papers

**Status**: <span class="hg-status summary">sources</span>. Collected 2026-11-22 for the battle plan. Nothing here is a decision; topic pages link the entries that matter to them. Companion to [SIGGRAPH 2026](research-siggraph-2026.md), which uses the same format; entries cross-link where one paper is the predecessor or competitor of another.

**Method note**: The owner supplied 44 papers: 42 in a "SIGGRAPH 2025" folder, one in "2024" (Ray Tracing Harmonic Functions) and one in "2022" (Grid-Free Monte Carlo for PDEs). Text was extracted with `pdftotext -layout` and read by five review agents on 2026-11-22, one per domain. Each agent read the title block, the ACM reference line, abstract, contributions, method, results, limitations and the copyright block. They did not read proofs, appendices or supplements. Each entry is `verified (full text)` for the parts its **Locators** line names. Numbers are the authors' own, measured on their hardware; "(inference)" marks a reviewer's reading. Where an extraction garbled a table, only readable cells are quoted.

**Venues**: The venue in each entry is the one printed in the paper. Not everything in the 2025 folder is from SIGGRAPH 2025:

- Particle-Laden Fluid on Flow Maps is TOG 43(6), SIGGRAPH Asia 2024.
- Kinematic Motion Retargeting is TOG 44(2), a regular journal issue.
- Texture Size Reduction is TOG 44(1).
- MatCLIP, MaterialPicker and the glint paper are arXiv versions with no venue, DOI or licence printed.
- Sphere Carving is a preprint whose title page still has template placeholders.
- Dynamic Mesh Processing on the GPU is the authors' version from eScholarship, marked "Not for redistribution".

Entries without a DOI use a short anchor name instead.

## Attribution and licences

Each entry cites authors, venue and DOI as printed and quotes the copyright block. Unlike the 2026 set, most of these papers are not CC licensed.

- **CC BY 4.0**: 14 papers. Text, figures and numbers may be reused with attribution.
- **CC BY-NC 4.0**: 1 paper, the SVBRDF uncertainty paper, marked **NC**.
- **ACM copyright, no CC statement**: 25 papers ("Publication rights licensed to ACM" or "© 2025 ACM"). Cite and summarise them in our own words; do not copy figures or text.
- **No licence printed**: 4 papers (the three arXiv versions and Sphere Carving). Treat them as all rights reserved.

The licence covers the paper, not the algorithm (inference, not legal advice). No paper prints a licence for its code; check each repository before vendoring. Under [Q48.1](../decisions/questions.md) (no licensed or paid software), Pardiso in the garment retargeting paper and the model weights behind MatCLIP and MaterialPicker need a terms check before any use.

## Summary

The Fit values are the same as on the [2026 page](research-siggraph-2026.md#summary).

| Paper | Fit | Verdict | Systems |
|-------|-----|---------|---------|
| [Offset Geometric Contact](#p3731205) | runtime-with-budget | adopt-candidate | S35 |
| [Leapfrog Flow Maps](#p3731180) | runtime-with-budget | spike | S31 |
| [Multi-Dimensional Procedural Wave Noise](#p3730928) | runtime-with-budget | spike | S21, S16, S33 |
| [Sphere Carving](#sphere-carving) | bake, editor/audit | spike | bounding volumes, S20 |
| [Intersection-Free Garment Retargeting](#p3721238-3730590) | bake | watch (spike ahead of LoBoFit if body variants become a goal) | S36, S49 |
| [High-performance CPU Cloth (domain-decomposed PD)](#p3731182) | none at game scale | watch | S35 |
| [Optimal Cloth Mesh Resolution](#p3721238-3730619) | bake | watch | S35 |
| [Real-Time Knit Deformation and Rendering](#p3731184) | runtime-with-budget | watch | S35, S16 |
| [Stressful Tree Modeling](#p3721238-3730745) | runtime-with-budget, bake | watch | S25, S33 |
| [Cirrus](#p3731190) | bake | watch | S31 |
| [Quadtree Tall Cells](#p3721238-3730652) | none today | watch | S31 |
| [Fast Subspace Fluids (DMD)](#p3730826) | bake | watch | S31 |
| [Feature-Preserving Mesh Repair](#p3721238-3730671) | bake, editor/audit | watch | S49, S18, S34 |
| [Empty Spheres in Discrete Distance Fields](#p3721238-3730748) | bake, editor/audit | watch | S28, S20 |
| [Rectangular Surface Parameterization](#p3731176) | bake | watch | S49 |
| [Dynamic Mesh Processing on the GPU](#p3731162) | editor/audit, bake | watch | S18, S49 |
| [Texture Size Reduction](#p3714408) | bake | watch | S17, S53 |
| [Practical Inverse Rendering](#p3730855) | bake | watch | S49 |
| [Spherical Harmonics Hessian](#p3721238-3730689) | bake | watch | S20 |
| [MatCLIP](#matclip) | editor/audit | watch | S46, S49 |
| [Ray Tracing Harmonic Functions](#p3658201) (2024) | editor/audit | watch | S49 |
| MaterialPicker, glint P-NDF, Radiance Surfaces, Bernstein caustics, SVBRDF uncertainty, Vortex/Compressible/Particle-Laden flow maps, Phase-Field-FLIP, Gaussian Fluids, Shape Space Spectra, Cholesky reorder reuse, Gothic microarchitecture, Geometric Contact Potential, Progressive Dynamics++, ANIME-Rod, r-adaptive remeshing, differentiable rotation dynamics, hand retargeting, Rags2Riches, Walk on Stars guiding, fast BEM, grid-free Monte Carlo PDE (2022) | mostly none or offline | skip | none |

Spikes, optional spikes and checks still owed for both years are consolidated in [follow-ups](research-siggraph-2026.md#follow-ups-from-the-siggraph-reviews).

## Gaps in the plan these papers expose

Each reviewer checked its claim by grepping `docs/plan` on 2026-11-22. These are gaps in the battle plan, not things any single paper closes.

1. **GPU cloth solver family.** W35.3 says "GPU XPBD", but OGC and the 2026 [Divide and Truncate](research-siggraph-2026.md#p3811143) are shown only with VBD (Vertex Block Descent), an energy-based solver, and "VBD" appears nowhere in the plan. Linked from [physics-cloth](../topics/physics-cloth/index.md).
2. **Cloth self-collision and layered garments.** S35 states no policy for either.
3. **Cloth particle spacing per LOD tier.** There is no rule; the mesh-resolution paper gives a closed-form candidate.
4. **Gas solver inputs.** [W31.4](../topics/ocean-fluids/work.md) (next-generation gas solver spike) has no sources yet, and the plan picks no pressure solver and sets no ms or resolution budget. Leapfrog Flow Maps and Cirrus are its first inputs. Linked from [ocean-fluids](../topics/ocean-fluids/index.md).
5. **Mesh validation and repair at import.** No step checks or repairs meshes for being watertight or manifold. Several later stages assume clean input: the S18 simplifier, the S20 voxelised SDF, S34 cooked shapes and PR-Cage.
6. **Shared GPU noise library.** Noise exists only as an S33 generator; S21 clouds and S16 materials have none.
7. **Specular anti-aliasing and normal-map filtering.** S16 has none: no Toksvig-, LEAN- or glint-style filtering is mentioned anywhere. Partly addressed: Filament gives a per-material contract only ([2019 to 2023](research-siggraph-2019-2023.md#filament)). Linked from [materials-post](../topics/materials-post/index.md).
8. **Per-tier texture resolution reduction at cook.** W03.7 covers only BCn compression.
9. **Destruction and fracture, character customisation, finger and grasp IK.** None has a system. Flagged only.

## Physics, contact and cloth

### Offset Geometric Contact { #p3731205 }

- **Citation**: Anka He Chen, Jerry Hsu, Ziheng Liu, Miles Macklin, Yin Yang, Cem Yuksel. ACM Trans. Graph. 44, 4 (August 2025), 21 pages. <https://doi.org/10.1145/3731205>
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License." (CC BY 4.0). Code: "We plan to open-source both the C++ and Warp versions of our code" (§5); no URL printed.
- **What it does**: A contact model for codimensional objects (cloth, yarn) that offsets the surface as a whole, so the normal contact force is always orthogonal to the face; IPC's per-primitive capsule offset is not, which causes bulging and oscillation at large contact radii (Fig. 2). Penetration is prevented without CCD: each vertex gets its own conservative displacement bound, computed alongside collision detection, and the solver step is truncated to it. All operations are local, so it parallelises without global synchronisation; it is shown with Vertex Block Descent (VBD), and the paper says it works with any solver that uses its energy (Newton, gradient descent, block coordinate descent, §4).
- **Numbers**: CPU C++ on an AMD Ryzen 7950X; GPU in NVIDIA Warp on an RTX 4090 (§5).
    - 50 cloth layers dropped on a cylinder, r = 3 mm, dt = 1/1200, 40 iterations: 0.21/0.55 s per step (avg/max) on the CPU, 6.3/11.5 ms on the GPU (Fig. 10 caption). The caption says 246K vertices; Table 1 lists 1M for the same scene, so the vertex count is uncertain.
    - Clothing on an animated body (C-IPC benchmark, 14 stitched pieces): 0.24 s per 0.04 s frame on the CPU, 9.6 ms on the GPU, against 24 s reported by C-IPC (§5.1.3).
    - Twisting volumetric mat, 15.3K vertices, dt = 1/240: 5.51 ms per step on average and 8.5 ms at most on the GPU, against 1893 ms for GIPC (343×); 0.540 s on the CPU against 61.18 s for IPC (§5.4, Fig. 19).
    - The rest of Table 1 is garbled in the extraction and is not quoted.
- **Fit**: `runtime-with-budget` on the GPU (single-digit ms for 10K to 250K vertices at small dt). CPU timings are hundreds of ms on large scenes, which is offline for games.
- **Heliogrim**: S35, [physics-cloth](../topics/physics-cloth/index.md). The 2026 adopt-candidate [Divide and Truncate](research-siggraph-2026.md#p3811143) (same first author and Macklin) runs "GPU VBD with OGC contact", so OGC is the contact model inside the W35.3 GPU cloth design that the 2026 review already chose. Divide and Truncate keeps the OGC contact energy and replaces its isotropic per-vertex bound with planar per-pair truncation; it reports about 10% extra cost per iteration over isotropic truncation and fixes the damping and deadlock the isotropic bound causes ([2026 entry](research-siggraph-2026.md#p3811143), §5.3 there). So for the truncation step, Divide and Truncate supersedes OGC; for the contact energy, it depends on OGC. Both papers show VBD, not XPBD, and OGC needs an energy-based solver, so pairing OGC with W35.3's planned "GPU XPBD" is unproven (inference). Body–cloth contact against skinned colliders uses a volumetric energy and can still penetrate, because the body is animated rather than simulated (§5.1.3, Fig. 13b). This matches S35's bone-capsule setup and is the case Divide and Truncate's animated-collider handling (§3.7 there) addresses.
- **Verdict**: `adopt-candidate` as the contact model of the W35.3 GPU cloth design, together with Divide and Truncate. It reopens the solver choice in W35.3 (XPBD or VBD).
- **Locators**: abstract; §1; §3 (offset geometry, Fig. 2–3); §4 (Alg. 4, conservative bounds); §5, §5.1.3, §5.4; Table 1; Fig. 10, 19, 20; §6 limitations (force discontinuity at concave open boundaries, Fig. 22a; slower than CCD line search with few collisions and high velocity, Fig. 22b).

### Geometric Contact Potential { #p3731142 }

- **Citation**: Zizhou Huang, Maxwell Paik, Zachary Ferguson, Daniele Panozzo, Denis Zorin. ACM Trans. Graph. 44, 4 (August 2025), 24 pages. <https://doi.org/10.1145/3731142>
- **License**: No CC statement. "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." Code: "Our reference implementation ... will be released as an open-source project" (§6); built on the IPC Toolkit and PolyFEM; no URL for its own code.
- **What it does**: Derives a barrier contact potential from natural requirements (barrier, locality, smooth dependence on shape, no force at rest) for smooth and piecewise smooth surfaces, then discretises it as a drop-in replacement for the IPC potential. It removes IPC's spurious rest forces when the contact distance exceeds the edge length, and it allows a contact distance that adapts to the local mesh size. It treats existing barrier methods as variations of this potential.
- **Numbers**: AMD Threadripper PRO 3995WX limited to 16 threads, 440 GiB RAM (§6). Steps take 0.07 s to about 700 s. Mat twist (45K nodes): 22.2 s per step against 64.4 s for IPC (Table 3; the column layout is partly garbled, so only this row is quoted).
- **Fit**: `none` at runtime. At most `editor/audit`, as an offline reference for contact artefact tests.
- **Heliogrim**: No runtime use. It attacks the same IPC defect as OGC: wrong forces near contact, spurious rest forces here, non-orthogonal forces in OGC. It does so offline for closed volumetric surfaces. Codimensional surfaces (cloth) are left to future work (§7.1), so OGC, and Divide and Truncate after it, remain the cloth path. Neither OGC nor this paper cites the other (checked by text search). Its rest-force tests (Fig. 17, 20, 21) could become regression cases if Heliogrim ever has a barrier contact model (inference).
- **Verdict**: `skip`; offline FEM contact theory. OGC is the realtime answer to the same problem.
- **Locators**: abstract; Fig. 1; §6, §6.1; Table 3; §7.1.

### High-performance CPU Cloth Simulation Using Domain-decomposed Projective Dynamics { #p3731182 }

- **Citation**: Zixuan Lu, Ziheng Liu, Lei Lan, Huamin Wang, Yuko Ishiwaka, Chenfanfu Jiang, Kui Wu, Yin Yang. ACM Trans. Graph. 44, 4, Article 51 (August 2025), 17 pages. <https://doi.org/10.1145/3731182>
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License." (CC BY 4.0). No code URL.
- **What it does**: A projective dynamics (PD) cloth solver built for multicore CPUs. It splits the garment into domains along its sewn panels. The global step is solved exactly with a primal-dual split: a few corner DOFs stay coupled, and forward and back substitution run in parallel per domain. A condensed steepest-descent step, preconditioned by the collision-free global solver, handles the changing collision constraints. The local step uses Gauss-Seidel inside each domain, with domains in parallel. CCD uses Halley's method, 10–15% faster than Newton's (§7.3).
- **Numbers**: AMD Threadripper PRO 5975WX (32 cores, CHOLMOD) and Intel i9-13900K (24 cores, MKL); dt = 1/120, 32 threads (§7, Table 1).
    - 150K to 1.1M DOF garments: about 200 to 1060 ms per step on average (Table 1). Single handstand, 376K DOF, 72 domains: 296 ms. Fashion show, 1.1M DOF: about 1.06 s (Fig. 17).
    - 10× to 100× faster than multithreaded CPU PD and FEM; 66× faster than C-IPC and 2.6× faster than GPU PD-BFGS on the kick scene (444K DOF, 588 ms, Fig. 15). GPU PD-EXP is faster (734 ms against 1.06 s on the fashion show, Fig. 17).
    - Collision culling plus narrow phase take 46 to 145 ms per step on the garment scenes (Table 1, Cull|Nrw). The authors call collision the CPU's weak point (§8).
- **Fit**: `none` at game scale as published: hundreds of ms per step on a 32-core workstation for 150K+ DOF garments. The domain-parallel structure is the reusable part.
- **Heliogrim**: S35 ([physics-cloth](../topics/physics-cloth/index.md)), S02. Against the CPU-first plan of Jolt XPBD soft bodies (W35.2):
    - Scale: the paper targets offline-quality garments. A game cape is a few thousand particles, where a 32-domain split and a prefactored global solve would mostly be overhead (inference; the paper gives no small-mesh numbers).
    - Integration: Jolt soft bodies share the rigid collision world and need no new dependency (topic page). This method needs a sparse Cholesky (CHOLMOD or MKL), its own BVH and CCD, and a constant system matrix, so a stiffness or topology change means refactoring (inference from PD's constant matrix, §8).
    - Useful ideas if Jolt's per-instance cost fails the 100-instance budget: domains from garment panels, Gauss-Seidel inside a domain and domains across fiber tasks, and an exact global solve for fast convergence at dt = 1/60–1/120. PD-Jacobi wins only at small steps, dt = 1/240 (§7.4, Fig. 13).
    - The paper assumes cores of equal speed and names P/E-core hybrids as an open problem (§8). That bears on the worker policy and lanes design for any domain-parallel physics job (inference).
- **Verdict**: `watch`. It is the reference design if W35.2 measurements show Jolt soft bodies too slow or too low-quality per instance. It does not replace Jolt for capes.
- **Locators**: abstract; §1; §4–6; §7.1–7.4; Table 1; Fig. 9, 10, 13, 15, 17; §8 limitations.

### Physics-inspired Estimation of Optimal Cloth Mesh Resolution { #p3721238-3730619 }

- **Citation**: Diyang Zhang, Zhendong Wang, Zegao Liu, Xinming Pei, Weiwei Xu, Huamin Wang. SIGGRAPH Conference Papers '25, August 10–14, 2025, Vancouver, BC, Canada, 11 pages. <https://doi.org/10.1145/3721238.3730619>
- **License**: No CC statement. "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No code URL.
- **What it does**: Chooses cloth mesh resolution before any simulation runs. The source of the formula is Cerda–Mahadevan's scaling law, wrinkle wavelength λ ∼ (B/K)^1/4 (Eq. 1), driven by bending stiffness B and Young's modulus E. Seams, shirring and down filling raise the local resolution, and Vandeparre's transition distance blends between resolutions. A sizing map then drives Poisson sampling and Delaunay meshing. It replaces dynamic remeshing, which the authors show to be slow (1–2 s per remesh) and to cause oscillation (Fig. 20).
- **Numbers**: Intel i9-12900K and an NVIDIA "GTX 3090" as printed; Newton solver, dt = 1/30 (§5).
    - Optimal resolutions are 6.7–9.6 mm for garments, against a 2.5 mm uniform baseline (Table 1).
    - Pinkish Puff: 322K vertices and 17.4 + 3.8 ms (solve + collision per frame), against 1.38M vertices and 97.5 + 12.9 ms (Table 1).
    - Overall 2–10× faster solving and 2–4× faster collision handling (§5.1).
- **Fit**: `bake`. A closed-form sizing rule at import or cook, with no runtime cost.
- **Heliogrim**: S35 cloth asset import (W35.1 design), S49 importer. Game cloth is far coarser than mm scale, so the rule would not choose the runtime mesh. It can predict which wrinkle wavelengths a given particle spacing or LOD tier can resolve, and from that set LOD tier spacing and the distance at which wrinkle detail moves to normal maps (inference). Seam-aware densification is a useful authoring check. Precomputed and static; no dynamic adaptation (§6).
- **Verdict**: `watch`. A cheap input to the W35.1 cloth design (LOD tier spacing), not a system.
- **Locators**: abstract; §3.1 (Eq. 1); §4.1; §5, §5.1; Table 1; Fig. 15, 20; §6.

### Progressive Dynamics++ { #p3731202 }

- **Citation**: Jiayi Eris Zhang, Doug L. James, Danny M. Kaufman. ACM Trans. Graph. 44, 4, Article 53 (August 2025). <https://doi.org/10.1145/3731202>
- **License**: No CC statement. "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM."
- **What it does**: A framework of coarse-to-fine cloth and shell integrators for offline animation design. Its new VelPro integrator stays stable and continuous across resolution levels, so a coarse C-IPC preview predicts the fine result. Preview speedups over direct fine simulation are 30× and 55× (§8.2); the finest level costs the same as direct simulation.
- **Verdict**: `skip`. Offline authoring. Its volumetric successor [Progressing LOD Elastodynamics](research-siggraph-2026.md#p3811383) (same authors) was also skipped.
- **Locators**: abstract; §8.2; §8.3; §9.

### ANIME-Rod { #p3731208 }

- **Citation**: Huanyu Chen, Jiahao Wen, Jernej Barbič. ACM Trans. Graph. 44, 4 (August 2025), 23 pages. <https://doi.org/10.1145/3731208>
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License." (CC BY 4.0). No code URL.
- **What it does**: Rod energies derived from any nonlinear isotropic 3D material, with stretching, bending and twisting terms separated and adjustable. Newton steps take 0.05 to 19 s on a 48-core Xeon (Tables 2–3); about 50% slower per frame than discrete elastic rods (§6).
- **Verdict**: `skip`. Offline. Relevant only if a strand or rope system appears (2026 gap 4; compare [Knitwear DRS](research-siggraph-2026.md#p3811277)).
- **Locators**: abstract; §4.5; §6; Tables 2–3.

### Optimal r-Adaptive In-Timestep Remeshing for Elastodynamics { #p3731204 }

- **Citation**: Jiahao Wen, Jernej Barbič, Danny M. Kaufman. ACM Trans. Graph. 44, 4 (August 2025), 19 pages. <https://doi.org/10.1145/3731204>
- **License**: No CC statement. "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM."
- **What it does**: Each timestep solves jointly for an r-adapted (node-moving) mesh and the implicit IPC state, for frictional elastodynamics. It reaches fine-mesh accuracy with far fewer DOFs: 8.4× faster than the fine mesh and 73× faster than greedy ITR (Fig. 1), up to 27,000× in statics (§5). Runs on an Apple M3 Pro CPU (§6).
- **Verdict**: `skip`. Offline FEM.
- **Locators**: abstract; Fig. 1; §5–7.

### Painless Differentiable Rotation Dynamics { #p3730944 }

- **Citation**: Magí Romanyà-Serrasolsas, Juan J. Casafranca, Miguel A. Otaduy. ACM Trans. Graph. 44, 4 (August 2025), 13 pages. <https://doi.org/10.1145/3730944>
- **License**: No CC statement. "© 2025 Association for Computing Machinery." The paper index lists "Creative Commons license"; that phrase refers to a third-party 3D model in the acknowledgements, not to the paper.
- **What it does**: Forward and differentiable rigid-body and Cosserat-rod dynamics using Lie-algebra rotation derivatives inside incremental-potential solvers, giving simpler derivatives and better conditioning than rotation vectors. It is 4.4× faster on a colonoscopy rod (Fig. 7) and 4.8× faster in optimisation (Fig. 1), on a single-threaded prototype on an AMD Ryzen 7 6800HS (§7).
- **Verdict**: `skip`. Differentiable offline dynamics; Jolt owns rigid rotation integration (S34).
- **Locators**: abstract; §4; §7, §7.1; Table 1; §8.

### Group notes: physics

- **Cross-cutting**:
    - The 2025 contact work splits into offline barrier theory (Geometric Contact Potential, r-adaptive ITR, Progressive Dynamics++ all build on IPC or C-IPC) and a realtime line: OGC (2025), then Divide and Truncate (2026). Only the second line fits Heliogrim.
    - The realtime line was shown with VBD, a GPU solver by the same group. Every GPU result in this group and in Divide and Truncate is CUDA or Warp. A Vulkan compute port is assumed and unmeasured.
    - The CPU paper (Lu et al.) is the only CPU-first result, and it is offline-scale. Nothing here shows a CPU cloth solver beating Jolt-class XPBD at game scale (a few thousand particles, dt = 1/60), so the CPU-first S35 plan stands (inference).
- **Plan gaps** (checked by grepping `docs/plan` and `docs/architecture` on 2026-11-22):
    1. **GPU cloth solver choice.** W35.3 is named "GPU XPBD cloth". Both contact papers the plan now leans on (OGC; Divide and Truncate) are demonstrated with VBD, and OGC needs an energy-based solver. "VBD" appears nowhere in the plan. Suggest W35.1 records XPBD against VBD as an open decision for W35.3.
    2. **Cloth self-collision and layered garments.** The topic and work pages for S35 never mention self-collision or cloth-against-cloth contact. Only [research-simulation](research-simulation.md) §2 notes that self-collision "is the expensive part". Whether Jolt soft bodies handle self-collision was not verified here. W35.1 should state the policy: none, simple layering, or the GPU path.
    3. **Cloth resolution and LOD tier spacing.** S35 gives "LOD tiers by distance" but no rule for particle spacing per tier. The scaling law in Zhang et al. 2025 is a candidate rule.
- **Conflicts with recorded decisions**: none. Q35.1 keeps GPU cloth out of the first release; OGC and Divide and Truncate stay W35.3 material. No paper here needs licensed software (Q48.1); Lu et al. use CHOLMOD or MKL, so a port would need a sparse Cholesky of our own or a vendored one (inference). Determinism (S59) is unaffected, since cloth never feeds gameplay.
- **Not checked**:
    - Supplemental material.
    - The proofs in Progressive Dynamics++, Geometric Contact Potential and ANIME-Rod.
    - Garbled Table 1 rows in OGC and Table 3 rows in Geometric Contact Potential.
    - Whether the promised OGC and Geometric Contact Potential code has been released, and under which licence.
    - Jolt soft-body self-collision support and per-instance cost.
## Fluids

### Leapfrog Flow Maps for Real-Time Fluid Simulation { #p3731180 }

- **Citation**: Yuchen Sun, Junlin Li, Ruicheng Wang, Sinan Wang, Zhiqi Li, Bart G. van Bloemen Waanders, Bo Zhu. ACM Trans. Graph. 44, 4 (August 2025), 12 pages. <https://doi.org/10.1145/3731180>
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License." No code URL printed.
- **What it does**: A real-time incompressible gas solver in the impulse flow-map family. Intermediate steps advect velocity with a leapfrog midpoint integrator, so each step needs one advection and one projection instead of NFM's two projections and O(n²) marching. A long-range bidirectional flow-map step at the end of each reinitialisation cycle (n = 4–10 steps) restores vortical detail. A matrix-free AMG-preconditioned CG on 8³ tiles, with fused kernels and coefficient trimming, makes the projection about as cheap as advection.
- **Numbers**:
    - RTX 4090, CUDA. Per step, Table 4: 128³ in 5.6 ms (Trefoil), 128×256×128 in 11.7 ms (Fire Ball), 256×128×128 in 11.1–14.1 ms, 256³ in 40.7 ms, 384×256² in 70 ms. For the real-time examples (Fire Ball, Trefoil, Delta Wing) the timing includes CUDA-to-Vulkan ray-march rendering (§6).
    - Against NFM on Leapfrog Vortex Rings: 122.5 → 14.1 ms per step, 8.7× (Table 3).
    - Solver: one V-cycle at 256³ goes from 2.78 to 0.81 ms with fused kernels and trimming (§6.1, Fig. 13). CG runs a fixed 5–15 iterations, so there is no host readback (Table 4).
    - Memory: a velocity-history buffer of n snapshots per cycle. The authors name memory as the main limit for large domains (§7).
- **Fit**: `runtime-with-budget`. 128³ takes a whole 5.6 ms frame on a 4090, so a game-budget gas volume (1–2 ms on the baseline GPU) means roughly 64³–96³ or a sparse domain (inference, scaling by cell count).
- **Heliogrim**: S31 gas scope (Q31.2) and direct input to W31.4, [ocean-fluids](../topics/ocean-fluids/index.md). It complements the plan's Stable-Fluids smoke grid and does not replace it. The LFM pipeline is Stable Fluids (advect, project) plus a velocity-history ring and a periodic long-range backtrace, so it can be a quality tier on the same `FluidVolume` grid and brick allocator (inference). Its matrix-free multigrid-PCG is worth taking even without flow maps: the plan has not chosen a projection solver, and [Cirrus](#p3731190) Fig. 11 shows that 10 Jacobi iterations leave visible artifacts. It does no liquids (no free surface), so PBF and the height-field water are untouched. No two-way solid coupling yet (§7).
- **Verdict**: `spike`: port the tiled matrix-free MGPCG and LFM advection to ASL compute at 64³–128³, and measure ms per step and history memory against plain Stable Fluids on the baseline GPU.
- **Locators**: abstract; §1 contributions; §4 (Alg. 1, §4.2 leapfrog midpoint, §4.4 forces); §5.2–5.4 data structure and trimming; §6.1; Tables 3–5; Figs. 4, 7, 9, 13; §7.

### Quadtree Tall Cells for Eulerian Liquid Simulation { #p3721238-3730652 }

- **Citation**: Fumiya Narita, Nimiko Ochiai, Takashi Kanai, Ryoichi Ando. SIGGRAPH Conference Papers '25, August 10–14, 2025, Vancouver. <https://doi.org/10.1145/3721238.3730652>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement. No code URL.
- **What it does**: A tall-cell liquid grid (a uniform near-surface layer over vertically stretched cells built from a height field) that is also subdivided horizontally as a quadtree, so calm regions coarsen. A variational pressure formulation handles cell-size transitions with plain PCG and gives monolithic two-way rigid coupling. Advection is semi-Lagrangian with narrow-band FLIP; surfaces are meshed with dual contouring.
- **Numbers**:
    - CPU only, Ryzen 9 5950X (§5). Projection is 5–10× faster than uniform grids and uniform tall cells (§5; Tables 1–2, partly garbled in the extraction).
    - 512³ effective "Merging animals": 41.3 s per step on average (Fig. 8).
    - Breaking-wave scene in Fig. 1: 512×192² effective.
- **Fit**: `none` today; offline CPU, seconds per step. GPU real time is only named as future work (§7).
- **Heliogrim**: No replacement now. Conceptually it is the missing middle between the plan's 2D shallow-water inserts and full 3D liquid: a height field with a 3D layer only near the surface. It is therefore the natural representation to consider for W31.5 basins, waterfalls and rivers (inference). The real-time GPU tall-cell lineage is Chentanez and Müller 2011, cited here and `unverified` by us. The variational rigid coupling assumes two-way bodies, while [Q34.2](../decisions/questions.md) defaults the server to kinematic proxies, so coupling would be client-cosmetic only.
- **Verdict**: `watch`. Revisit when W31.5 scopes local 3D liquid, together with Chentanez and Müller 2011. Authors are GAME FREAK and the University of Tokyo.
- **Locators**: abstract; §1 contributions; §4.2, §4.4–4.5; §5; Tables 1–2; Figs. 1, 5–8; §6 (numerical damping, optimal thickness); §7.

### Cirrus: Adaptive Hybrid Particle-Grid Flow Maps on GPU { #p3731190 }

- **Citation**: Mengdi Wang, Fan Feng, Junlin Li, Bo Zhu. ACM Trans. Graph. 44, 4 (August 2025), 17 pages. <https://doi.org/10.1145/3731190>
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License." The page also prints "© 2018 Copyright held by the owner/author(s)", which looks like a template artifact. No code URL.
- **What it does**: Particle flow maps (PFM) on an octree-like GPU grid of 8³ tiles stored per level in a hash table. Particles on the finest level carry impulse and its gradient (APIC) and also act as the refinement indicator. Coarse regions use grid-only long-range flow maps. MGPCG on the adaptive grid uses constant interpolation at T-junctions.
- **Numbers**:
    - RTX 4090 and i9-14900KF (§7). Dense PFM sphere at 128³: 126 ms per step. Adaptive scenes at 512³–512×512×2048 effective: about 0.1–3.3 s per step (Table 4; the per-row mapping is garbled in the extraction, so the range is the safe reading).
    - 2× over GPU-PFM dense, 1.5× adaptive, and 1–2 orders of magnitude in effective-resolution throughput (abstract, Table 3).
    - A dense 512×512×2048 would need 40 GB for the grid and 240 GB for particles (§9.1).
- **Fit**: `bake` or offline; not real time at any reported size.
- **Heliogrim**: No runtime use. Two ideas carry over to S31's sparse brick allocator (inference): a hash-table-per-level 8³-tile layout with dynamic topology, and refinement driven by particle presence instead of a sizing function. Fig. 11 (Jacobi artifacts) supports choosing multigrid over Jacobi.
- **Verdict**: `watch`; the data-structure ideas feed W31.4.
- **Locators**: abstract; §1; §5–6 (tiles, hash, G2P/P2G shared memory); Tables 1–4; Figs. 10–11; §9.1–9.2 limitations.

### Fluid Simulation on Vortex Particle Flow Maps { #p3731198 }

- **Citation**: Sinan Wang, Junwei Zhou, Fan Feng, Zhiqi Li, Yuchen Sun, Duowen Chen, Greg Turk, Bo Zhu. ACM Trans. Graph. 44, 4, Article 91 (August 2025), 24 pages. <https://doi.org/10.1145/3731198> (the extracted text is the arXiv 2505.21946v1 version)
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License."
- **What it does**: Carries vorticity on particle flow maps, which allows flow maps 3–12× longer than impulse- or velocity-based ones. It adds Hessian evolution on particles and Brinkmann-penalised no-slip boundaries, and reconstructs velocity on a grid.
- **Numbers**: RTX 4090, Taichi. 3D steps take about 0.25–0.43 s with 5–13 GB of GPU memory (Table 6, partly garbled). The bottleneck is P2G (§10).
- **Fit**: `none` (offline).
- **Heliogrim**: no use. No free surface and no two-way coupling (§12).
- **Verdict**: `skip`.
- **Locators**: abstract; §10; Table 6; §12.

### Fluid Simulation on Compressible Flow Maps { #p3731192 }

- **Citation**: Duowen Chen, Zhiqi Li, Taiyuan Zhang, Jinjin He, Junwei Zhou, Bart G. van Bloemen Waanders, Bo Zhu. ACM Trans. Graph. 44, 4 (August 2025), 17 pages. <https://doi.org/10.1145/3731192>
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License."
- **What it does**: Extends flow maps to compressible flow: shocks, weakly compressible smoke and ink, and shallow-water equations with vortex shedding behind ships on free surfaces.
- **Numbers**: RTX 4090, Taichi. 3D cases at 0.44–0.82 s per substep; 2D SWE cases up to 3600×900 at under 0.1 s per substep; whole runs take 1–12 h (§10, Table 1).
- **Fit**: `none`.
- **Heliogrim**: No runtime use. Its SWE ship-wake results (Figs. 3–4) are a possible quality reference for `ShallowWaterInsert` and `WakeTarget` (inference).
- **Verdict**: `skip`.
- **Locators**: abstract; §10; Table 1; limitation paragraph.

### Particle-Laden Fluid on Flow Maps { #p3687916 }

- **Citation**: Zhiqi Li, Duowen Chen, Candong Lin, Jinyuan Liu, Bo Zhu. ACM Trans. Graph. 43, 6 (December 2024), 13 pages. <https://doi.org/10.1145/3687916> (not SIGGRAPH 2025: TOG issue 6 is SIGGRAPH Asia 2024; the extracted text is arXiv 2409.06246v1)
- **License**: "© 2024 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement.
- **What it does**: Ink-in-water as a particle-laden flow, coupling sediment particles and flow-map particles through a grid Poisson solve, with viscosity and drag in the path integral.
- **Numbers**: Tesla A100, Taichi. About 1.8–2.3 s per substep with about 11.5 GB at 128×256×128 (Table 2, §7).
- **Verdict**: `skip`; offline, and no sediment-to-sediment interaction (§8).
- **Locators**: abstract; §7; Table 2; §8.

### Fast Subspace Fluid Simulation with a Temporally-Aware Basis { #p3730826 }

- **Citation**: Siyuan Chen, Yixin Chen, Jonathan Panuelos, Otman Benchekroun, Yue Chang, Eitan Grinspun, Zhecheng Wang. ACM Trans. Graph. 44, 4, Article 43 (August 2025), 18 pages. <https://doi.org/10.1145/3730826>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement. No code URL.
- **What it does**: Dynamic Mode Decomposition (OptDMD plus DMD with control) learns a low-rank Koopman operator from simulation snapshots. Each runtime step is then one small matrix multiply, and artists can edit modes by frequency and decay, reverse time, or add detail to a low-resolution sequence.
- **Numbers**: 2D plume at 256×512 on a 32-core Intel CPU in Python and Taichi: full solve 754 ms; subspace step 16.15 ms with external force and 0.95 ms without; precompute 79 s (Table 1, §5). SVD memory is O(n²), so 3D training is costly (§7.1).
- **Fit**: `bake` (training) plus a cheap `runtime` replay, but only for states near the training data (§7.1).
- **Heliogrim**: Possibly a cheap, controllable LOD for repeated, non-interactive gas effects such as distant chimney plumes or W31.5 volcano plumes: train once in the cook and replay with mode edits (inference). Poor generalisation to unseen forces rules out interactive gameplay smoke. The Koopman idea is shared with [Low-Rank Koopman Deformables](research-siggraph-2026.md#p3811273).
- **Verdict**: `watch`; revisit only if distant baked gas effects become a budget problem.
- **Locators**: abstract; §1 contributions; §4.1; §5; Table 1; §7.1.

### Adaptive Phase-Field-FLIP for Very Large Scale Two-Phase Fluid Simulation { #p3730854 }

- **Citation**: Bernhard Braun, Jan Bender, Nils Thuerey. ACM Trans. Graph. 44, 4 (August 2025), 23 pages. <https://doi.org/10.1145/3730854>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement. Code: "A public implementation of the MSBG framework is available at https://github.com/tum-pbs/MSBG." (code licence not checked)
- **What it does**: Two-phase (air and water) FLIP with a phase field instead of surface reconstruction. It runs on a treeless multiresolution sparse block grid (MSBG) with adaptive particles and an adaptive Poisson solver for high density ratios, producing spray and breaking waves without white-water heuristics.
- **Numbers**: CPU only, 32-core Threadripper with 256 GB. 30–100 s per step at 2–7 steps per frame; about 3 billion particles at about 2 min per step (Fig. 1, §8, Table 7). A laptop example is Fig. 13.
- **Fit**: `editor/audit`, at most as offline reference footage for ocean spray and foam.
- **Heliogrim**: No runtime use. It could produce ground-truth breaking-wave and spray references to judge S30's Jacobian-foam heuristics against (inference). It is the predecessor of [Spatiotemporal FLIP](research-siggraph-2026.md#p3811289) (same group: Braun, Bender, Thuerey), which reuses this line of work.
- **Verdict**: `skip` for the engine.
- **Locators**: abstract; §1; §8; Tables 6–7; Figs. 1, 22; §9.

### Gaussian Fluids: A Grid-Free Fluid Solver based on Gaussian Spatial Representation { #p3721238-3730620 }

- **Citation**: Jingrui Xing, Bin Wang, Mengyu Chu, Baoquan Chen. SIGGRAPH Conference Papers '25, August 10–14, 2025, Vancouver. <https://doi.org/10.1145/3721238.3730620>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement. Code: https://github.com/xjr01/Gaussian-Fluids-Code.
- **What it does**: Represents velocity as a sum of Gaussians and steps the Navier-Stokes equations by first-order optimisation with soft divergence and boundary losses.
- **Numbers**: RTX 4090. Average costs in Table 1 are tens to hundreds of seconds. The authors say it is "much longer than … traditional Lagrangian and Eulerian methods" (§6.5).
- **Verdict**: `skip`; slower than grid solvers and only approximately divergence-free (§6.5, limitations).
- **Locators**: abstract; §6.5; Table 1.

### Group notes: fluids

- **Answer to the realtime question.** None of these replaces anything in the S31 plan. PBF for splashes and the height-field ocean with 2D shallow-water inserts stay as they are.
    - Leapfrog is the only paper here with true real-time numbers, and it covers gas only.
    - It is best read as a quality tier on top of the planned Stable-Fluids grid, not a different system. Build semi-Lagrangian advection and projection first; add a velocity-history ring and periodic flow-map backtrace as an option for hero volumes (inference).
    - Quadtree Tall Cells and Cirrus are offline (CPU seconds per step, or GPU 0.1–3 s per step). Tall cells are a W31.5 lead for 3D liquid coupled to height fields, not a near-term change.
- **Cross-cutting.**
    - Five of the nine papers are from one lab's flow-map line: LFM, Cirrus, VPFM, compressible flow maps and particle-laden flow maps. All are CUDA or Taichi on an RTX 4090 or A100, so every one needs a Vulkan/ASL port.
    - The reusable pieces are the matrix-free tiled MGPCG (LFM §5), the 8³-tile hash-per-level layout (Cirrus §5), and evidence that Jacobi projection is visibly worse (Cirrus Fig. 11).
    - The 2026 set continues these lines: [Spatiotemporal FLIP](research-siggraph-2026.md#p3811289) follows PF-FLIP, and [Koopman deformables](research-siggraph-2026.md#p3811273) shares the DMD/Koopman idea.
- **Plan gaps**, checked by grepping `docs/plan` on 2026-11-22:
    1. **No projection-solver decision.** The plan names Stable Fluids but never says Jacobi, multigrid or MGPCG. The only mention is the open risk "Pressure-solve iteration counts vs. frame budget" in [research-world](research-world.md) §2.
    2. **No vorticity-preservation strategy.** Nothing in the plan mentions vorticity confinement, flow maps or detail noise. The topic page says nothing about how smoke keeps small-scale swirl.
    3. **W31.4 has no sources yet.** `architecture/fluids-solver-exploration.md` and `architecture/fluids-exploration.md` do not exist. The Weta FX solver the owner referred to has no citation anywhere in `docs/`. LFM and Cirrus are the obvious first entries.
    4. **No numeric gas budget.** There is no grid resolution or ms target for the gas scope. "Within the particle budget" in the work page is the only bound.
- **Conflicts with recorded decisions.**
    - None hard. Q31.2 (splashes plus local gas first) fits LFM's scope.
    - Tall Cells' two-way rigid coupling would be client-cosmetic only under Q34.2 (kinematic proxies by default).
    - None of these solvers is deterministic across GPUs, so the server `FlowProxy` contract is unchanged.
    - Q48.1 is not touched: Houdini appears only as the papers' renderer.
- **Not checked**:
    - Supplements and appendices.
    - The garbled table rows in Quadtree Tall Cells (Tables 1–2), Cirrus (Table 4), VPFM (Table 6) and Gaussian Fluids (Table 1); only unambiguous cells or ranges are quoted.
    - Licences of the MSBG and Gaussian-Fluids repositories.
    - Whether LFM code is public anywhere; none is printed.
    - Chentanez and Müller 2011, which is cited but not opened.
    - Any cost on the baseline GPU; all scaling estimates are inference.
## Rendering and materials

### Texture Size Reduction Through Symmetric Overlap and Texture Carving { #p3714408 }

- **Citation**: Julian Knodt, Xifeng Gao. ACM Trans. Graph. 44, 1, Article 11 (February 2025) (journal issue 1, not the SIGGRAPH 2025 issue 44(4); the folder places it under SIGGRAPH 2025). <https://doi.org/10.1145/3714408>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement. No code release stated.
- **What it does**: A cook-time tool that shrinks a textured model's atlas without touching the mesh. First it overlaps identical UV charts and folds mirror-symmetric regions inside a chart, using an optimal-transport fit across all texture channels. Then it carves redundant and empty texels, adapting seam carving to UV space without flipping triangles. A short differentiable-rendering pass then sharpens the result. It accepts messy input UVs (flips, overlaps, inconsistent winding).
- **Numbers**:
    - Halving each axis (1024² → 512²) scores on average 1 to 3 dB PSNR higher than other methods on rendered images; 110 Google Scanned Objects and 64 Sketchfab models (abstract, §4).
    - Figure 1 example: carving 44.6 dB, bilinear resize 40.1 dB, xatlas + Knodt 2023 43.3 dB.
    - Runtime on an RTX 3090 and a 64-core Ryzen, in Rust and Python (PyTorch, GeomLoss): carving a 1024² texture to 512² takes about 5 min on a CPU software rasteriser. The differentiable-render pass takes about 3 min (5 min at most). Chart overlap is O(charts²), with outliers of thousands of seconds (§4, §4.7, Fig. 19).
- **Fit**: `bake`. Minutes per asset, CPU-bound; no runtime cost.
- **Caveats**: The output UVs are not bijective, so it cannot be used for lightmaps or anything else that needs unique UVs. It does not control padding, so mips can bleed; the authors leave this unsolved. It may break an artist's deliberate chart layout. It is not always better than plain downsampling (§6).
- **Heliogrim**: S53 cook and S17. W03.7 plans BCn at cook, and the W03.5 result says BCn is "the bigger lever" (4 to 8 times smaller). This method would be a further, optional texture-resolution step per asset class. The mip-bleed caveat collides with S17's mip-based page streaming, and possibly with BCn 4×4 blocks along carved seams (inference). Needs a Python/PyTorch cook worker, which is 2026 [gap 5](research-siggraph-2026.md#gaps-in-the-plan-these-papers-expose).
- **Verdict**: `watch`. A real cook-time win for a texture budget, but the mip bleed and the Python dependency block it until S17 and the cook pipeline exist.
- **Locators**: abstract; §1; §3.1; §4; §4.6; §4.7; Fig. 1; Fig. 19; §5; §6.

### Practical Inverse Rendering of Textured and Translucent Appearance { #p3730855 }

- **Citation**: Philippe Weier, Jérémy Riviere, Ruslan Guseinov, Stephan Garbin, Philipp Slusallek, Bernd Bickel, Thabo Beeler, Delio Vicini. ACM Trans. Graph. 44, 4 (August 2025). <https://doi.org/10.1145/3730855>
- **License**: "© 2025 Association for Computing Machinery. This is the author's version of the work. It is posted here for your personal use. Not for redistribution." No CC statement. No code release stated.
- **What it does**: Two inverse-rendering tools. Laplacian mipmapping treats an optimised texture as a Laplacian pyramid, which acts as a preconditioner: high-resolution texture fits converge regardless of render or texture resolution, with no schedule or extra hyperparameters. A gradient algorithm for path-traced subsurface scattering on textured parameters fits SSS albedo, extinction and phase textures. Applied to faces, it produces principled-BSDF and SSS textures that production renderers can use.
- **Numbers**:
    - Dr.Jit/Mitsuba on a Threadripper PRO 3945WX with an RTX A6000; 128 steps by default (§3.3).
    - On the GPU, the texture-update cost per step is about the same as cross-bilateral filtering; on the CPU it is up to 4× faster (§3.3, Fig. 6).
    - A Cholesky preconditioner (Nicolet 2021) takes 13 min to factor a 4096² texture (§3.3).
    - Face capture uses 13 cameras, 14 lights and OLAT images. Phase 1 takes about 4 h 15 min and phase 2 (SSS) about 1 h (§5.2).
- **Fit**: `bake`. Material capture and texture fitting; offline hours.
- **Heliogrim**: No capture pipeline exists (S49 imports authored assets only). Laplacian mipmapping is the reusable part: any future cook step that fits textures by differentiable rendering would want it (inference). That includes texture carving's sharpening pass above, LOD texture re-bakes for S18, and impostor bakes for S25. Its companion is the 2026 paper from overlapping authors, [Radiance Caching for Differentiable Path Tracing](research-siggraph-2026.md#p3811398), which handles unknown lighting; both are capture tools.
- **Verdict**: `watch`. Note the preconditioner for whoever designs a texture-fitting bake; skin capture itself is out of scope.
- **Locators**: abstract; §1; §3.2; §3.3; Fig. 6; Fig. 10; §5.1–5.3; §6 limitations.

### Spherical Lighting with Spherical Harmonics Hessian { #p3721238-3730689 }

- **Citation**: Kei Iwasaki, Yoshinori Dobashi. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730689>
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License." No code release stated.
- **What it does**: Derives the analytic Hessian of SH coefficients via solid spherical harmonics, with a code generator for arbitrary order. The Hessian gives an error metric for gradient (Hermite) interpolation of SH lighting from many spherical lights stored on a grid. An octree is subdivided only where interpolation would be wrong.
- **Numbers**:
    - The SH Hessian evaluates up to 3× faster than sphericart (§1, §6.1).
    - CPU only (Apple M1 Max, 10 cores), order-4 SH, 1024×768, per-vertex PRT (§6.2).
    - Dragon scene, equal build time to a 16³ grid (T_g ≈ 1.53 s): MSE is 1/30 and PSNR is +24 dB (§6.2, Table 2).
    - Living room: 4.36 ms build against 4.70 ms for a uniform 32³ grid, +18 dB. A 64³ grid matches its quality at 30.36 ms, 7× slower. A frame renders in 87.46 ms (11.4 fps) (§6.2).
    - Lookup in the adaptive grid is 13 to 17% slower than in a uniform grid; Hessian evaluation adds 44 to 77% per grid point (§6.3).
- **Fit**: `bake` at most. CPU, PRT-style, spherical lights with uniform emission only.
- **Heliogrim**: S20. The plan's DDGI-style probe volumes per cell are uniform grids. A Hessian-style interpolation-error metric is a principled way to choose probe density at bake time, but this paper covers direct light from spherical lights only, not GI or occlusion (inference). Same family as the 2026 [SH products](research-siggraph-2026.md#p3811322) paper, also skipped there; games use L2 SH, not order 4 and above. Runtime probe placement alternatives: [Lumen adaptive screen probes](research-siggraph-2019-2023.md#lumen-radiance-caching-2021).
- **Verdict**: `watch`. The idea of adaptive probe placement driven by an error metric is relevant; the method itself is not.
- **Locators**: abstract; §1; §2.2; §6.1; §6.2; §6.3; Table 2; Figs. 5–8.

### MatCLIP: Light- and Shape-Insensitive Assignment of PBR Material Models { #matclip }

- **Citation**: Michael Birsak, John Femiani, Biao Zhang, Peter Wonka. The extraction is arXiv:2501.15981v2 (9 Aug 2025). It prints no ACM Reference Format, venue or DOI, so the venue is unverified. The index DOI `10.1145/3588432.3591503` belongs to TEXTure (SIGGRAPH '23), cited in this paper's references, not to MatCLIP. No DOI.
- **License**: None printed in the arXiv version. Project page as printed: "All code and data will be released at https://birsakm.github.io/matclip/."
- **What it does**: Fine-tunes Alpha-CLIP so that renders of a PBR material under varied shapes and lighting share one embedding. Shape parts in an image (a photo or a depth-conditioned Stable Diffusion output) can then be matched to materials in a library. Tested with MatSynth (over 4,000 4K materials) and 3DCoMPaT++ shapes.
- **Numbers**: Top-1 accuracy is 76.69% on MatSynth, more than 15 points above PhotoShape and MatAtlas; it drops to 55.47% on manually annotated unseen materials (§4.1, §5, Table 1). Training takes about 48 h on 4× A100 40 GB (§3.3). In an MTurk study, the procedural baseline was preferred in only 22.63% of pairs (§4.8).
- **Fit**: `editor/audit`. Suggests materials for untextured imports or searches a material library by image.
- **Heliogrim**: S46 (asset search) and S49 (import). It could rank library materials for an imported mesh's parts or for a reference photo (inference). It needs an ML runtime in the editor and depends on Alpha-CLIP and Stable Diffusion, whose licences were not checked. It falls under 2026 gap 5 (Python in the pipeline).
- **Verdict**: `watch`. Useful as an editor helper only if the owner wants ML tooling.
- **Locators**: abstract; §1; §3.3; §4.1; §4.4; §4.8; §5; Table 1.

### MaterialPicker: Multi-Modal DiT-Based Material Generation { #materialpicker }

- **Citation**: Xiaohe Ma, Valentin Deschaintre, Miloš Hašan, Fujun Luan, Kun Zhou, Hongzhi Wu, Yiwei Hu. The extraction is arXiv:2412.03225v3 (26 Jul 2025) and prints no venue or DOI, so the venue is unverified. The index entry `doi.org/10.1111` is a truncated CGF reference from the bibliography. No DOI.
- **License**: None printed in the arXiv version. No code or weights release stated.
- **What it does**: A text-to-video DiT (architecture "similar to" HunyuanVideo) is fine-tuned to emit albedo, normal, roughness, height and metallic maps as video frames. The input is a rough photo crop (distorted or occluded) and/or a text prompt.
- **Numbers**: 12 s per material on an A100 (50 DDIM steps), against 3 min for Material Palette. Output is natively 256², upsampled to 512² (§3.4, §4.2). Fine-tuning takes 90 h on 8 A100s. Tileable output comes from noise rolling (§4.4.6). No opacity output; shading and albedo can be confused (§5).
- **Fit**: `editor/audit`. An authoring aid; 256² native output is below production texture size.
- **Heliogrim**: S16/S49 authoring only. No use until the plan has ML-assisted content tools.
- **Verdict**: `skip`. Low resolution, no released weights stated, large model.
- **Locators**: abstract; §1; §3.3; §3.4; §4.2; §4.4.6; §5; Fig. 15.

### Position-Normal Manifold for Efficient Glint Rendering on High-Resolution Normal Maps { #pnm-glint }

- **Citation**: Liwen Wu, Fujun Luan, Miloš Hašan, Ravi Ramamoorthi. The extraction is arXiv:2505.08985v1 (13 May 2025) and prints no venue or DOI, so the venue is unverified (the folder says SIGGRAPH 2025). No DOI.
- **License**: None printed in the arXiv version. Code as printed: <https://github.com/lwwu2/glint24>.
- **What it does**: Treats a normal map as a 2D manifold in 4D position-normal space. The glint NDF of a pixel footprint (P-NDF) then becomes exact mesh intersections instead of Yan 2014/2016 numerical convolution, with a cluster hierarchy for large footprints. It also derives analytic shadowing-masking, which anti-aliases normal-mapped diffuse surfaces.
- **Numbers**: Mitsuba 0.6 on a Ryzen 9900X CPU. 1024² normal maps (8 MB) need 34 MB of hierarchy each, built in under a minute. A full render takes minutes: 0.37 to 3.92 min against 2.29 to 79.2 min for Yan 2016 at 256 spp, 800² (§5, Table 2). The paper states about 14× faster than Yan 2016 (§1).
- **Fit**: `none` for runtime; `editor/audit` as ground truth for a realtime glint or normal-map-filtering approximation (inference).
- **Heliogrim**: S16, S26. See group note on specular anti-aliasing.
- **Verdict**: `skip`. Offline, CPU, minutes per frame.
- **Locators**: abstract; §1; §4.1–4.3; §5; §5.1; Table 2; limitations paragraph after Fig. 16.

### Radiance Surfaces: Optimizing Surface Representations with a 5D Radiance Field Loss { #p3721238-3730713 }

- **Citation**: Ziyi Zhang, Nicolas Roussel, Thomas Muller, Tizian Zeltner, Merlin Nimier-David, Fabrice Rousselle, Wenzel Jakob. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730713>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement. No code release stated.
- **What it does**: Changes the NeRF loss to supervise each sample along a ray independently instead of the alpha-blended colour. Photo-based reconstruction then converges to opaque surfaces that can be meshed at any iteration, at Instant NGP speed.
- **Numbers**: Average PSNR is 0.1 dB below the volumetric baseline (abstract). Ray-marched surface rendering takes 22 to 23 ms/frame against 57 to 58 ms for NeRF (Figs. 9–10; GPU not named in the sections read). DTU Chamfer distance is 0.80 in about 1 min, against NeuS 0.77 in 8 h and NeuS2 0.68 in 5 min (Table 2).
- **Fit**: `bake`. Photogrammetry-style import.
- **Heliogrim**: No photo-to-asset pipeline in S49. Same first and last author as the 2026 [radiance caching](research-siggraph-2026.md#p3811398) entry.
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §3.4; §4.1; §4.2; §5.3; Table 2; Figs. 8–10.

### Bernstein Bounds for Caustics { #p3731145 }

- **Citation**: Zhimin Fan, Chen Wang, Yiming Wang, Boxuan Li, Yuxuan Guo, Ling-Qi Yan, Yanwen Guo, Jie Guo. ACM Trans. Graph. 44, 4, Article 1 (August 2025). <https://doi.org/10.1145/3731145>
- **License**: "© 2025 Association for Computing Machinery. This is the author's version of the work. It is posted here for your personal use. Not for redistribution." Code as printed: <https://github.com/mollnn/bound-caustics>.
- **What it does**: Offline path tracing of sharp specular caustics. Bernstein-basis bounds on caustic position and irradiance per triangle tuple drive unbiased stochastic tuple sampling before root-finding.
- **Numbers**: Mitsuba 0.6 on an i9-13900KF CPU (§6). Dragon (0.35M triangles): 9 s of precompute and 1 min total for roughly equal quality (Fig. 1). Bounds are stored on a 512² texture-space grid (§6.1). It handles at most two specular vertices and one small light, and ignores Fresnel and visibility in the bounds (abstract, §1).
- **Fit**: `none`.
- **Heliogrim**: No use. Underwater caustics in [ocean-fluids](../topics/ocean-fluids/index.md) are "a later extra" and would be a realtime trick, not this.
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §6; §6.1; Figs. 1, 13–15; §7.

### Uncertainty for SVBRDF Acquisition using Frequency Analysis { #p3721238-3730592 }

- **Citation**: Ruben Wiersma, Julien Philip, Miloš Hašan, Krishna Mullia, Fujun Luan, Elmar Eisemann, Valentin Deschaintre. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730592>
- **License**: "This work is licensed under a Creative Commons Attribution-NonCommercial 4.0 International License." **NC**. Code as printed: <https://github.com/rubenwiersma/svbrdf_uncertainty>.
- **What it does**: Computes a per-texel entropy (uncertainty) map for SVBRDF recovery from casual multi-view photos, using the SH power spectrum. It applies the map to capture guidance (next best view), to sharing information across similar surface regions, and to diffusion inpainting.
- **Numbers**: Entropy at 16³ sampling takes 0.0006 s, against 13.2 s in the angular domain and about 47 min in Mitsuba (RTX 4090) (§4, §4.2). Capture guidance takes about 1 s per added view (§5.1).
- **Fit**: `editor/audit` for a capture tool.
- **Heliogrim**: No capture pipeline; no use.
- **Verdict**: `skip`.
- **Locators**: abstract; §4; §4.2; §5.1; Table 3.

### Group notes: rendering and materials

- **Cross-cutting**: Five of the nine papers (Radiance Surfaces, Practical Inverse Rendering, SVBRDF Uncertainty, MaterialPicker, MatCLIP) assume a photo or ML content pipeline, as does the 2026 radiance-caching paper. The plan has none: S49 imports authored glTF/FBX only. If the owner ever wants scanned or AI-assisted materials, these form a ready reading list; until then they are `skip` or `watch`. The two reusable ideas are an interpolation-error metric for placing probes (SH Hessian → S20) and a pyramid preconditioner for any texture-fitting bake (Laplacian mipmapping).
- **Plan gaps** (checked by grepping `docs/plan` on 2026-11-22):
    1. **Specular anti-aliasing and normal-map filtering.** `docs/plan` has no mention of glints, Toksvig, LEAN or normal-map filtering. S16 has a metal-roughness base layer, and S18 micropolygon detail will make specular aliasing worse (inference). A cheap roughness-from-normal-variance step at mip generation (Toksvig 2005 or LEAN, cited in the glint paper §2; `unverified`, not opened) belongs in S16 or the W03.7 texture cook.
    2. **Texture-size budget at cook.** W03.7 and the W03.5 result cover BCn and codecs, but no step reduces texture resolution per asset or platform tier. Texture carving would be an advanced option; plain mip-drop per tier is the baseline the plan also lacks (inference).
    3. **Python/ML in the editor or cook**: MatCLIP, MaterialPicker, texture carving (PyTorch) and Laplacian mipmapping (Dr.Jit) all need one. This repeats 2026 gap 5.
- **Conflicts with recorded decisions**: None directly. Q48.1 (no licensed or paid software) is not violated by any paper, but MaterialPicker's base model and MatCLIP's Alpha-CLIP and Stable Diffusion dependencies have unchecked weight licences; check them before any spike. Q18.1 and Q34.2 are unaffected.
- **Not checked**: Supplements, appendices and code-repository licences. Whether MatCLIP, MaterialPicker and the glint paper have an ACM version of record: the extractions are arXiv versions, so venue and licence are unverified for all three. Radiance Surfaces' GPU model, which is not named in the sections read. Texture carving's per-model PSNR tables beyond the averages quoted. Times are the authors' own, not measured on Heliogrim targets.
## Geometry, bounds and procedural

### Sphere Carving: Bounding Volumes for Signed Distance Fields { #sphere-carving }

- **Citation**: Hugo Schott, Theo Thonat, Thibaud Lambert, Eric Guérin, Eric Galin, Axel Paris. The copy is an author preprint whose reference line still carries template placeholders: "ACM Trans. Graph. 1, 1, Article 1 (May 2025)", DOI `10.1145/nnnnnnn.nnnnnnn`. No final venue or DOI is printed, so it is unverified that this is SIGGRAPH 2025.
- **License**: No licence or copyright statement is printed. Code: "A simple code is available at link will be added upon acceptance" (§6), so there is no URL.
- **What it does**: The input is any conservative SDF, meaning one whose value is a lower bound of the true distance: exact, Lipschitz, BlobTree or neural. Starting from a large initial volume, the method carves away empty spheres taken from field queries and keeps the trilateration points of the sphere set. It then builds a convex bound from those points: a hull simplified to about 20 half-spaces, a k-DOP, an OBB or an ellipsoid. An approximate convex decomposition can split that bound into several pieces. The bound is folded into the function itself, as `f̃`, so queries outside it skip the expensive field.
- **Numbers** (GLSL compute shaders on an RTX 3080 Ti Laptop with an i7-12800H; decomposition in C++; §6, Table 1):
    - Near-exact SDF (Pipe): 1 iteration, 42 field calls, under 1 ms.
    - Conservative SDF (Teapot): 7 iterations, 2,713 calls, 18 ms.
    - Overly conservative SDFs (Dalek and Ship): 2,160 ms and 4,418 ms. Intersecting every sphere with every other is O(n³) (§6.4).
    - Approximate convex decomposition into 3 to 8 parts takes 2.7–49.9 s (Table 2).
    - About 1M queries in a box 1.5–2× the object size run 3.3–4.9× faster with the bound. Sphere tracing is up to 50% faster (§6.1, Fig. 20).
- **Fit**: `bake`, or `editor/audit`. A single bound takes milliseconds for good fields, so it could run when an author edits a shape; decomposition takes seconds.
- **Heliogrim**: This applies directly to [bounding volumes](../topics/actors-and-scene/bounding-volumes.md) (inference throughout):
    - Zones are CSG trees, and §2 of that page already shows that `min`, `max` and hull-as-`max`-of-planes give lower bounds. Sphere Carving's input condition is therefore met for union, intersection and hulls. Smooth union needs a separate Lipschitz check.
    - It answers the §8 open question on maximum CSG depth with a third option besides "evaluate the tree" or "bake a field": wrap a deep tree in a carved bound of about 20 planes, and evaluate the tree only inside that bound.
    - The same carved bound gives the leaf box for the dynamic-zone BVH (§4) and the "possibly relevant" outer check (§3).
    - It does **not** help falloff weights, which need exact outside distance.
    - For S20's planned global SDF (Q20.1: meshlet bounds plus voxelised static geometry), it adds nothing, because mesh bounds are already known.
    - It complements [PR-Cage](research-siggraph-2026.md#p3811300): PR-Cage builds tight cages for meshes, Sphere Carving for implicit shapes.
- **Verdict**: `spike`. Fold it into the CPU zone prototype that bounding-volumes §9 already plans, as the carved-bound variant. It needs a clean-room implementation, since no code or licence is published.
- **Locators**: abstract; §1; §3.1; §4; §5.1–5.2; §6, §6.1–6.4; Tables 1–2; Figs. 18, 20–22.

### Multi-Dimensional Procedural Wave Noise { #p3730928 }

- **Citation**: Pascal Guehl, Rémi Allègre, Guillaume Gilet, Basile Sauvage, Marie-Paule Cani, Jean-Michel Dischler. ACM Trans. Graph. 44, 4, Article 37 (August 2025). <https://doi.org/10.1145/3730928>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement. No code URL printed.
- **What it does**: The noise is defined in the spectral domain and evaluated as a sum of precomputed, complex-valued hyperplanar waves in random directions, stored in 1D tables. This replaces sparse convolution, so the cost does not grow exponentially with dimension. The paper reproduces Lewis, Gabor, by-example and Phasor noise and adds new cellular noises that are distinct from Worley. It runs in 2D, 3D, 3D+t and 4D, and animation does not change the cost.
- **Numbers** (OpenGL compute and fragment shaders on an RTX 3090; §7.2, Table 1, Figs. 19 and 21):
    - Generating a 256³ 3D texture: wave noise with 10 directions takes 2.6 ms in 3D, 2.74 ms in 3D+t and 7.45 ms in 4D, and 22 ms in 3D with 100 directions. Fractal Perlin takes 5.6 ms, fractal Worley 15.15 ms and Gabor with 10 kernels 40.86 ms. Other cells of Table 1 are garbled in the extraction and not quoted.
    - Rendering a 1024² viewport: 712 fps against 598 fps for 8-octave fractal Perlin, 720 fps against 316 fps for Phasor, and 731 fps against 679 fps for Worley.
    - About 1 KB per 3D example (Fig. 1).
- **Fit**: `runtime-with-budget` as shader noise, or `bake` to 3D textures at load time.
- **Heliogrim**:
    - S21 ([volumetrics-weather](../topics/volumetrics-weather/index.md)): the plan's clouds use Horizon-style Perlin-Worley density. One wave-noise generator could produce both the Gaussian and the cellular part with spectral control, and 3D+t animates the noise rather than scrolling it (inference).
    - S16 ([materials-post](../topics/materials-post/index.md)): UV-free solid materials (§6, Fig. 14).
    - S33 ([procedural-generation](../topics/procedural-generation/index.md)): a cosmetic noise node only. The guidance keeps float transcendentals out of authoritative generation, and this noise is float evaluation over float tables (inference).
    - It is unrelated to [Gabor Fields](research-siggraph-2026.md#p3811369), which is a storage format for authored volumes, not a noise.
- **Caveats**: Distance filtering (MIP levels) works only for linearly combined waves; cellular noise and transfer functions are unfiltered. High frequencies need more slicing, which costs spectral accuracy. By-example 3D is limited to Gaussian noise (§7.5).
- **Verdict**: `spike`. Measure it against Perlin-Worley in the S21 cloud-noise prototype; adopt it only if the aliasing of the unfiltered modes is acceptable.
- **Locators**: abstract; §1; §6; §7.2–7.5; Table 1; Figs. 1, 19–21.

### A Polyhedral Construction of Empty Spheres in Discrete Distance Fields { #p3721238-3730748 }

- **Citation**: Maximilian Kohlbrenner, Marc Alexa. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730748>
- **License**: "This work is licensed under a Creative Commons Attribution International 4.0 License." No code URL printed.
- **What it does**: In Lie sphere geometry, the spheres that do not intersect a union of spheres form a convex polyhedron intersected with a quadric. Maximal empty spheres, the 3D Apollonius vertices, therefore come from one convex hull plus one univariate quadratic per hull edge. Applied to discrete SDF samples, this places one oriented point per SDF sphere, and Poisson reconstruction turns the points into a surface. It is deterministic and needs no optimisation, unlike Reach for the Arcs (RFTA).
- **Numbers**:
    - Implemented in Python with Qhull. The convex hull is the only global and nonlinear step, and it dominates runtime (§4.6).
    - "Considerably faster [than RFTA] by approximately a constant factor", with similar Hausdorff and Chamfer error, and more stable on very sparse grids (§5.1, §6; Figs. 11–13). No hardware is stated and no absolute times appear in the text; Fig. 5 was not legible in the extraction.
- **Fit**: `bake` or `editor/audit`.
- **Heliogrim**: (inference)
    - It could mesh coarse SDF bricks at bake time with fewer artefacts than Marching Cubes. Candidates are far proxies of the S28 voxel overlay ([terrain](../topics/terrain/index.md)) or of a global SDF.
    - It is not a candidate for S28's live meshing, which needs per-frame local remeshing; Dual Contouring or Surface Nets stay the open choice there.
    - The dual cone also yields a discrete medial axis (Fig. 7), a possible source of sphere-tree proxies. The paper does not show that use.
- **Verdict**: `watch`.
- **Locators**: abstract; §1; §4.4–4.6; §5.1; §6; Figs. 6–13.

### Feature-Preserving Mesh Repair via Restricted Power Diagram { #p3721238-3730671 }

- **Citation**: Huibiao Wen, Guilong He, Rui Xu, Shuangmin Chen, Shiqing Xin, Zhenyu Shu, Taku Komura, Jieqing Feng, Wenping Wang, Changhe Tu.
    - The copyright block says SIGGRAPH Conference Papers '25.
    - The ACM Reference Format line still shows the template "ACM Trans. Graph. 1, 1 (May 2025)". The conference DOI is taken as authoritative.

    <https://doi.org/10.1145/3721238.3730671>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No CC statement. No code. It is built on Eigen, libigl and Ceres (§4.1).
- **What it does**: A manifold wrap surface mediates the repair. Samples on the wrap are projected to the defective input and pulled onto feature lines by a QEM-style energy. A restricted power diagram, weighted by how far each sample moved, then gives connectivity that follows sharp features. The output is watertight and manifold, with feature lines kept. It handles self-intersections, non-manifold vertices, duplicate faces, cracks and fragmented triangle soups.
- **Numbers**:
    - 26.6–54.4 s per Fig. 7 model on an i9-13900K. Baselines: MeshFix (MF) 0.04–0.9 s, alpha wrapping (AW) 15.6–42.5 s (Table 3).
    - 17 failures on 2K defective ABC and Thingi10K meshes: 5 from wrap failure and 12 from sparse sampling (§4.2).
    - Best triangle quality (0.778) and normal consistency (0.993) in Table 2, with zero open boundaries, non-manifold elements and self-intersections.
- **Fit**: `bake` or `editor/audit`: an import or cook step, at tens of seconds per asset.
- **Heliogrim**: S49 import ([dcc-plugins-vcs](../topics/dcc-plugins-vcs/index.md)). (inference) Three downstream steps want clean input, and the plan has no repair or validation stage for any of them:
    - The in-house simplifier that Q18.1 allows for S18 stage 2.
    - The voxelised static geometry that Q20.1 plans for the S20 global SDF, where inside and outside need closed meshes.
    - Cooked S34 shapes and [PR-Cage](research-siggraph-2026.md#p3811300), which comes from the same group.
- **Caveats**: Slow as the sample count grows; fails when feature lines are close together; cannot handle large holes or near-zero volumes (§5).
- **Verdict**: `watch`. A cheap validator plus an existing repair comes first (see Group notes); this paper is the feature-preserving upgrade.
- **Locators**: abstract; §1; §3; §4.1–4.5; Tables 2–3; §5.

### Rectangular Surface Parameterization { #p3731176 }

- **Citation**: Etienne Corman, Keenan Crane. ACM Trans. Graph. 44, 4 (August 2025). <https://doi.org/10.1145/3731176>
- **License**: "© 2025 ACM." No CC statement and no code URL printed.
- **What it does**: Builds frame fields that are exactly orthogonal and integrable in the limit of refinement, then integrates them into maps that send squares to rectangles. It supports sharp-feature alignment, automatic or prescribed cones, and boundary sizing. Quantising and contouring the map gives anisotropic quad meshes without any element optimisation.
- **Numbers**:
    - In MATLAB on a 2019 iMac (i9, 3.6 GHz), the parameterisation step takes at most about 1 minute at about 50K triangles. Field generation and mesh extraction are excluded (§6.1).
    - It produces more rectangular quads than Instant Meshes, QuadriFlow, QuadWild and Exoside, ZBrush's retopology tool, on 88 MAMBO CAD models and on organic shapes (§6.4, Figs. 25–26).
- **Fit**: `bake`.
- **Heliogrim**: (inference)
    - An in-house auto-retopology path for S49. Q48.1 excludes paid tools such as ZBrush or Exoside, and the paper reports results competitive with them.
    - Its quads would feed [quad-dominant LOD reduction](research-siggraph-2026.md#p3811043) for skinned assets (S36).
    - Anisotropic cloth meshes for S35.
    - Nothing in the plan asks for retopology today.
- **Caveats**: The energy is nonconvex. Some models failed quantisation with Coudert-Osmont et al. and were left out (§6.4.1, §7).
- **Verdict**: `watch`.
- **Locators**: abstract; §1; §6.1; §6.4; §7; Figs. 1, 25–26.

### Dynamic Mesh Processing on the GPU { #p3731162 }

- **Citation**: Ahmed H. Mahmoud, Serban D. Porumbescu, John D. Owens. ACM Trans. Graph. 44, 4 (August 2025). The copy is the author's version from eScholarship. <https://doi.org/10.1145/3731162>
- **License**: "© 2025 Copyright held by the owner/author(s). This is the author's version of the work. It is posted here for your personal use. Not for redistribution." Code: <https://github.com/owensgroup/RXMesh/>; its licence is not printed.
- **What it does**: A CUDA system for dynamic triangle meshes. Each patch of about 256 faces is processed in shared memory. Conflicts are handled speculatively, and a "cavity operator" removes elements and fills the void, which expresses split, collapse and flip uniformly. Demonstrated on isotropic remeshing, surface tracking, shortest-edge decimation and Delaunay flips.
- **Numbers** (RTX 4090, CUDA 12.6; i9-14900KF for the CPU baselines; §5–6):
    - Remeshing: geometric-mean speedup of 30× over WMTK and 4.6× over PMP (Table 1).
    - Delaunay flips: 2.53M faces in 0.17 s against 6.36 s for WMTK on 32 threads. At 6K faces it is slower: 0.04 s against 0.02 s (Table 2).
    - Shortest-edge collapse: 2.9× and 4.7× over the single-threaded and multithreaded CPU implementations (§6.4).
    - Half the memory of RXMesh for static use (§1).
- **Fit**: `editor/audit` or `bake`. Seconds on multi-million-face meshes; worse than serial on small meshes.
- **Heliogrim**: (inference)
    - No runtime use.
    - The patch-in-shared-memory and cavity model is a design reference if S18's stage-2 simplification goes in-house (Q18.1), or for import-time remeshing in S49. That requires a port from CUDA to Vulkan compute.
    - Its decimation is shortest-edge, not QEM with locked borders, so it does not replace the DAG simplifier.
    - Same group as [fast sparse permutation](research-siggraph-2026.md#p3811189).
- **Caveats**: Cavities must stay within a one-triangle ribbon. Memory is pre-allocated, and under-allocation fails. Operations that rewrite the whole mesh, such as subdivision, are out of scope (§1, §6.6, §7).
- **Verdict**: `watch`.
- **Locators**: abstract; §1; §3–5; §6.1–6.6; Tables 1–4; §7.

### Shape Space Spectra { #p3731148 }

- **Citation**: Yue Chang, Otman Benchekroun, Maurizio M. Chiaramonte, Peter Yichen Chen, Eitan Grinspun. ACM Trans. Graph. 44, 4, Article 121 (August 2025). <https://doi.org/10.1145/3731148>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM."
- **What it does**: Neural-field eigenfunctions (Laplace and elastic) over a whole parametric shape family, for reduced-order simulation and shape optimisation for sound or locomotion. Training takes 69 s to 5 h; evaluating all eigenfunctions at 30K cubature points takes 3–8 ms on an RTX 4090 (Table 1). The reduced simulation runs at 9.6 ms against 311 ms for the full simulation (Fig. 17).
- **Verdict**: `skip`. It needs hours of neural training per shape family and has no engine consumer. It is the predecessor line of [Koopman deformables](research-siggraph-2026.md#p3811273), from the same authors.
- **Locators**: abstract; §5; Table 1; Fig. 17; §7.

### Adaptive Algebraic Reuse of Reordering in Cholesky Factorizations with Dynamic Sparsity Patterns { #p3731179 }

- **Citation**: Behrooz Zarebavani, Danny M. Kaufman, David I.W. Levin, Maryam Mehri Dehnavi. ACM Trans. Graph. 44, 4 (August 2025); the copy is arXiv 2501.04011v2. <https://doi.org/10.1145/3731179>
- **License**: "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." Code: <https://github.com/BehroozZare/Parth>.
- **What it does**: Parth reuses fill-reducing orderings when sparsity changes locally: up to 14× faster reordering and about 2× faster Cholesky solves on top of MKL, CHOLMOD and Accelerate (abstract; §5, on a Xeon Gold 6248 and an M2 Pro).
- **Verdict**: `skip`. No planned system uses sparse Cholesky. It is the same line as [fast sparse permutation](research-siggraph-2026.md#p3811189), which was also skipped.
- **Locators**: abstract; §1; §5; §6.

### Computational Modeling of Gothic Microarchitecture { #p3721238-3730649 }

- **Citation**: Aviv Segall, Jing Ren, Martin Schwarz, Olga Sorkine-Hornung. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730649>
- **License**: "This work is licensed under a Creative Commons Attribution 4.0 International License." Code and web demo: <https://github.com/llorz/SIG25_goldschmiedrisse>.
- **What it does**: Reconstructs 3D Gothic curve networks with compass-and-straightedge rules from historical top-view drawings, and lets users edit them interactively.
- **Verdict**: `skip`. Its only link is a possible structure generator for S33, which is a niche (inference).
- **Locators**: abstract; §1 contributions; §6.

### Group notes: geometry

- **Cross-cutting**:
    - Sphere Carving and the Empty Spheres paper both build on the empty-sphere criterion of Sellán et al. (2023, 2024): any conservative SDF sample bounds an empty ball. [Bounding volumes](../topics/actors-and-scene/bounding-volumes.md) §2 already records which CSG operators keep that property. Read together, the three give the zone system a carved outer bound (Sphere Carving) next to the exact-distance requirement for falloff.
    - Mesh repair, PR-Cage and RSP all assume the import pipeline can run tens-of-seconds geometry jobs per asset in the worker role (S58), as the micropolygon stage-2 build already does.
- **Plan gaps** (checked by grep over `docs/plan` and `docs/architecture` on 2026-11-22):
    1. **No mesh validation or repair stage at import.** No topic or work page mentions watertight, manifold, non-manifold or mesh repair. Assimp import goes straight to static geometry ([micropolygon](../topics/micropolygon/index.md) "Current state"). Several later steps depend on clean input:
        - S18 stage 2 in-house simplification (Q18.1),
        - the S20 voxelised global SDF (Q20.1),
        - S34 cooked shapes,
        - PR-Cage cages.

        A validator that emits S05 diagnostics would come first (inference). The mesh-repair paper is the upgrade path.
    2. **Noise is planned only as an S33 generator** (`Engine.World.Procedural.Generators/Noise` in work/procedural-generation). S21 cloud noise and any S16 solid-texture noise have no shared GPU noise library or decision. A grep for "noise" in the topics finds only the procedural-generation research line and the wind field.
- **Conflicts with recorded decisions**:
    - None direct.
    - Q48.1 (no licensed or paid software) favours the in-house retopology (RSP) and repair paths over ZBrush/Exoside-style tools.
    - Q18.1 (vendor meshoptimizer) is untouched. Dynamic Mesh Processing is only a reference if the stage-2 simplifier goes in-house.
    - RXMesh is CUDA. The engine is Vulkan-only, so any use means a port (inference; no recorded decision names CUDA).
    - Q34.2 (kinematic proxies) is unaffected.
- **Not checked**:
    - Supplements and appendices, including Sphere Carving's parallel implementation in Appendix A.3.
    - The Empty Spheres runtime plot (Fig. 5).
    - The per-row input statistics of Dynamic Mesh Table 1 and most cells of Wave Noise Table 1, both garbled in the extraction.
    - The final venue and DOI of Sphere Carving, whose copy has template placeholders.
    - Licences of released code: RXMesh, Parth and the Gothic repository.
    - The licences of Eigen, libigl and Ceres, the mesh-repair dependencies.
## Animation, garments, foliage and Monte Carlo PDE

### Intersection-Free Garment Retargeting { #p3721238-3730590 }

- **Citation**: Zizhou Huang, Chrystiano Araújo, Andrew Kunz, Denis Zorin, Daniele Panozzo, Victor Zordan. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730590>
- **License**: CC BY 4.0 ("This work is licensed under a Creative Commons Attribution 4.0 International License."). The first page also prints the stray template line "Please use nonacm option or ACM Engage class to enable CC licenses". No code link printed.
- **What it does**: Takes a garment authored on a mannequin and refits it to another avatar, including non-human game avatars with extreme proportions, floating parts or voids. It needs no correspondence between the two body surfaces. The avatar is first shrunk onto its skeleton, the garment is placed around it without intersections, and the avatar is then inflated back to full size inside an IPC-constrained optimisation. Losses keep the garment's local shape and seam curves and hold cuffs and hems at skeleton-relative positions. Garments can be layered by freezing the inner layer and fitting the next one.
- **Numbers**:
    - 6 garments × 9 avatars = 54 fits. Mean 97 s, max 432 s. Avatars have 2,000–6,000 vertices and garments 600–6,000 (§4.1).
    - Apple M3 Max CPU limited to 16 threads, 64 GB (§3.7).
    - Built on IPC Toolkit, OpenVDB and Pardiso, with Sympy-generated derivatives (§3.7).
- **Fit**: `bake`. Minutes per garment–avatar pair on a CPU, and the output is an ordinary intersection-free mesh.
- **Heliogrim**: An S49 import or cook step for S36/S35: authored garments fitted to body variants or non-human characters, giving a simulation-ready mesh for XPBD cloth (S35). It competes with [LoBoFit](research-siggraph-2026.md#p3811125) (2026). This paper guarantees no intersections (LoBoFit leaves some), handles non-human bodies, and is CC BY rather than **NC-ND**. LoBoFit is faster on a GPU (about 1 min) and keeps the skinning frames. Both need matching limb structure. No plan page has garment fitting or character customisation as a goal (inference). Pardiso may need a licence, which matters under Q48.1 (see group notes).
- **Verdict**: `watch`. If body-variant garments become a goal, spike this paper ahead of LoBoFit because of the licence and the intersection guarantee.
- **Locators**: abstract; §1; §3.2 (overview); §3.5–3.7; §4.1–4.4; §5 limitations (same arm and leg count, same pose, no physics, manifold meshes only).

### Real-Time Knit Deformation and Rendering { #p3731184 }

- **Citation**: Tao Huang, Haoyang Shi, Mengdi Wang, Yuxing Qiu, Yin Yang, Kui Wu. ACM Trans. Graph. 44, 4 (August 2025), 12 pages. The reference line prints no article number. <https://doi.org/10.1145/3731184>
- **License**: No CC statement. "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No code link printed.
- **What it does**: The input is an animated stitch mesh, which ordinary cloth simulation can drive. Per stitch, the method places "knots" by interpolation from the mesh. It then fits yarn control points through a GPU Gauss–Newton solve of a 2.5D, physically inspired energy (the paper calls it physics-aware stitch optimisation). Yarns are rasterised as billboards with fibre-level detail. Dual-scattering-style shading for regular and flyaway fibres uses textures baked offline with a path tracer, and environment light is fitted with 16 SRBFs.
- **Numbers**:
    - NVIDIA RTX 3090, with a Threadripper 3970X host (§6). Per-model figures in Table 1:
        - Yarn simulation: 1.02–1.58 ms per frame for 38K–200K yarn control points. Relaxing 319K control points takes 2.5 ms.
        - Rendering: 3.0–31.1 ms for 6.5M–180M fibre segments. The Flame patch takes 23.6 ms with environment light at 1920×1280.
    - Full yarn-level simulation takes 7,680 ms per step and volumetric homogenisation (Yuan et al. 2024) 96 ms, against about 1 ms here (§6.1). Rendering is "120,000× faster" than a path-traced fibre reference (§6.2).
- **Fit**: `runtime-with-budget`. Yarn simulation fits a frame. Fibre rendering takes 3–31 ms for one patch or garment on a 3090, which is close-up hero content at most.
- **Heliogrim**: S35 and S16. It sits downstream of mesh cloth, so S35's XPBD garment could drive it without changing the solver (inference). It complements rather than replaces [Knitwear DRS](research-siggraph-2026.md#p3811277), which is a full yarn simulation from the same group (Kui Wu, Yin Yang). Practical engine use needs a stitch-mesh authoring path, which S49 does not have, and a fibre-billboard pass in S15. A cheaper reuse would be its baked yarn-shading textures as a material LOD for knit (inference). The authors list as limits: no curl or flattening under tension, no layered stitches such as cables, and billboard artefacts (§7).
- **Verdict**: `watch`. Not worth a pass until hero-garment close-ups are a target.
- **Locators**: abstract; §1; §3.1–3.2; §4.2–4.5; §5.1–5.2; §6.1–6.3; Table 1; §7.

### Stressful Tree Modeling: Breaking Branches with Strands { #p3721238-3730745 }

- **Citation**: Bosheng Li, Nikolas A. Schwarz, Wojtek Pałubicki, Sören Pirk, Dominik L. Michels, Bedrich Benes. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730745>
- **License**: No CC statement. "© 2025 Copyright held by the owner/author(s). Publication rights licensed to ACM." No code link printed.
- **What it does**: Converts a strand-based tree model (Li et al. 2024) into Cosserat rod elements plus a rod-element graph that carries volumetric coupling. Simulation runs in two XPBD stages: a 1D chain pass initialises a solve on the full graph. Strain thresholds split strand groups, which gives splintering, clean fracture and transverse buckling, and tension or compression wood changes how a branch breaks. A topology-aware alpha-shape mesher rebuilds the surface mesh every step. Operators cover bending, pruning, breaking and wind.
- **Numbers**:
    - Intel i9-10850K, RTX 3090. Simulation and rendering run on Vulkan compute (§5).
    - Table 1, 25 iterations at 1024²:
        - 18K rod elements and 800 strands: 20–21 ms simulation, about 6 ms render.
        - 37K–41K rod elements: 27–53 ms simulation.
        - 82K rod elements and 1,992 strands: 107.5 ms simulation, 19.6 ms render.
- **Fit**: `runtime-with-budget` at best: 20 ms or more per step for one tree on a 3090. In practice it is `bake` or `editor/audit`, for pre-broken branch variants and fracture meshes.
- **Heliogrim**: S25, S33 and S34. Today's foliage is vertex-bent and wind-driven, with no simulated branches (particles-foliage). This paper could cook pre-fractured branch and trunk variants for scatter (S33), or serve as an editor tool for authoring breakable trees (inference). Its rods are XPBD, the same family as S35, and the [Knitwear DRS](research-siggraph-2026.md#p3811277) crossover (XPBD faster below about 45 segments) suggests XPBD fits short branch chains (inference). [Rhizomorph](research-siggraph-2019-2023.md#p3592145) is from the same group. It is the predecessor-in-topic of [Woodstock](research-siggraph-2026.md#p3811376) (2026, wood decay, skipped). A Vulkan implementation would be easy to port if code is released. The plan has no destruction or fracture system (see group notes).
- **Verdict**: `watch`. No destruction system to host it, and the per-tree cost is too high for scattered forests.
- **Locators**: abstract; §1 contributions; §3; §4.1–4.3; §5; §5.1.1–5.1.3; Table 1; §6.

### Kinematic Motion Retargeting for Contact-Rich Anthropomorphic Manipulations { #p3723872 }

- **Citation**: Arjun S. Lakshmipathy, Jessica K. Hodgins, Nancy S. Pollard. ACM Trans. Graph. 44, 2, Article 14 (April 2025). TOG issue 2 is a regular journal issue (not SIGGRAPH 2025, whose papers are TOG 44(4)). <https://doi.org/10.1145/3723872>
- **License**: CC BY 4.0. No code link printed.
- **What it does**: Retargets captured hand–object manipulations from the GRAB dataset (MANO hand) to hands with different geometry, degrees of freedom or finger counts. Contact areas are transferred through nonisometric shape matching and then fitted with staged IK into B-spline DOF curves.
- **Numbers**: 4–22 h per clip, single-threaded on an Intel Xeon W-1250 with no GPU (§4.1). The worst case is 20.57 h (§6.2).
- **Fit**: `bake` (DCC side).
- **Heliogrim**: S36 lists retargeting and IK, but no hand–object contact. No engine use; at most an offline DCC tool. Compare [Skinned Motion Retargeting](research-siggraph-2026.md#p3811354) (2026, skipped).
- **Verdict**: `skip`. Hours per clip, and S36's baseline retargeting comes first.
- **Locators**: abstract; §1 contributions; §3.2–3.3; §4.1; §6.2; §7.

### Rags2Riches: Computational Garment Reuse { #p3721238-3730703 }

- **Citation**: Anran Qi, Nico Pietroni, Maria Korosteleva, Olga Sorkine-Hornung, Adrien Bousseau. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730703>
- **License**: No CC statement. "© 2025 Copyright held by the owner/author(s). This is the author's version of the work. It is posted here for your personal use. Not for redistribution." The copy in the folder is the author's version.
- **What it does**: Plans sewing patterns for upcycling a real garment into a new one. Panel shapes are quantised and the search is solved as an ILP with CP-SAT; a run takes minutes to 30 min on an Apple M2 Pro (§5).
- **Fit**: `none`.
- **Verdict**: `skip`. It is for physical fabrication and has no engine consumer.
- **Locators**: abstract; §4.1; §5; §5.1.

The next four papers belong to the same family as [Walk on Probes](research-siggraph-2026.md#p3811366) (2026, `skip`). Engine uses that were considered:

- **Editor-side diffusion fields**: interpolating artist curves into masks, temperature or biome blends.
- **Queries without SDFs**.
- **Acoustics**.
- **GI**.

The verdicts are one entry each below. The summary is in the group notes.

### Grid-Free Monte Carlo for PDEs with Spatially Varying Coefficients { #p3528223-3530134 }

- **Citation**: Rohan Sawhney, Dario Seyb, Wojciech Jarosz, Keenan Crane. ACM Trans. Graph. 41, 4, Article 53 (July 2022). <https://doi.org/10.1145/3528223.3530134>
- **License**: No CC statement. "© 2022 Copyright held by the owner/author(s)." The standard ACM permission notice is printed ("For all other uses, contact the owner/author(s)"). No code link printed; pseudocode is in the supplement.
- **What it does**: Extends walk on spheres (WoS) from constant to spatially varying coefficients: diffusion α, drift ω and absorption σ. It borrows delta tracking and next-flight ideas from volume rendering, giving unbiased pointwise estimates with no mesh. Applications:
    - Heterogeneous diffusion curves, with painted α, σ and source f.
    - A hybrid of volumetric path tracing and WoS for dense subsurface scattering.
    - WoS on curved surfaces through conformal coefficients.
- **Numbers**:
    - A GPU version in Unity on SDF geometry with CSG edits runs at 60 fps. It solves only a 2D slice plane with progressive accumulation (§6.2, Fig. 18).
    - The Fig. 1 scene takes about 10 min with the CPU WoS. FEM needs about 1.5 h of TetWild meshing plus 1 h of adaptive refinement (Fig. 23).
- **Fit**: `editor/audit` at most. An interactive preview is possible only for a slice or a 2D canvas.
- **Heliogrim**: No current consumer.
    - Its most plausible role is an editor tool that diffuses values from authored curves with painted coefficients (heterogeneous diffusion curves), for example terrain or biome blend masks around roads and rivers in S33 (inference).
    - However, S27 terrain is already a heightfield grid, where a grid Poisson or multigrid solve is simpler and has no noise. That removes WoS's main advantage, which is not having to mesh (inference).
    - The subsurface hybrid is offline.
- **Verdict**: `skip`. Revisit only if S33 grows curve-driven field authoring on non-grid domains.
- **Locators**: abstract; §1; §4–5; §5.3; §6.1–6.5; Figs. 18–21, 23; §8.

### Ray Tracing Harmonic Functions { #p3658201 }

- **Citation**: Mark Gillespie, Denise Yang, Mario Botsch, Keenan Crane. ACM Trans. Graph. 43, 4, Article 99 (July 2024). <https://doi.org/10.1145/3658201>
- **License**: No CC statement. "© 2024 Copyright held by the owner/author(s)." ACM permission notice printed. Code: GLSL in the supplemental material; Blender implementation at <https://github.com/MarkGillespie/harnack-blender>, licence not printed.
- **What it does**: "Harnack tracing", a sphere-tracing analogue for level sets of harmonic functions. Conservative Harnack bounds give a safe step, using only pointwise evaluation. It renders surfaces straight from point clouds (Poisson dipoles) and from polygon soup (generalised winding number), with no linear solve and no mesh extraction. It also renders nonplanar polygons and angle-valued functions.
- **Numbers**:
    - GLSL in ShaderToy on an RTX 3090 at 1890×1062 runs in real time, "often in excess of 60 fps". Point-cloud reconstruction runs at 20–30 fps with naive O(n) dipole evaluation (§4.8).
    - It takes significantly more iterations than sphere tracing (§4.9–4.10, Fig. 23).
- **Fit**: `editor/audit`. It is slower than sphere tracing an SDF, so it has no runtime advantage for game geometry.
- **Heliogrim**: A possible editor or import-validation view in S49: ray-trace the generalised-winding-number surface of a broken import (polygon soup, holes) directly in the viewport, to show the solid the cook would infer, without meshing or a voxel pass (inference). It does not replace SDF tracing for GI (S20; the shadows-gi scene representation is still open). The authors note it can render WoS-evaluated functions (§5.4).
- **Verdict**: `watch`. A cheap shader-only debug view if import repair (S49) ever uses winding numbers.
- **Locators**: abstract; §2; §3.1; §4.2–4.4; §4.8–4.9; §5.4; §6.

### Guiding-Based Importance Sampling for Walk on Stars { #p3721238-3730593 }

- **Citation**: Tianyu Huang, Jingwang Ling, Shuang Zhao, Feng Xu. SIGGRAPH Conference Papers '25. <https://doi.org/10.1145/3721238.3730593>
- **License**: CC BY 4.0. Code: <https://github.com/tyanyuy3125/elaina>, licence not printed. Built on tiny-cuda-nn (CUDA).
- **What it does**: Path guiding for the recursive term of walk on stars. An online-learned neural field (hash grid plus MLP) outputs vMF mixtures and a learned MIS weight, with sample reflection at Neumann boundaries, in a wavefront GPU solver.
- **Numbers**: RTX 4090D; on average 13% runtime overhead per walk (Fig. 6). Equal-time 3D tests run 102–680 s, and 2D tests 46–109 s (Figs. 9, 13).
- **Fit**: `none`.
- **Heliogrim**: No use. It is a variance reducer for an offline solver the engine does not run. It is a direct predecessor of Walk on Probes, which reuses paths instead of guiding them.
- **Verdict**: `skip`.
- **Locators**: abstract; §4.1–4.3; §5; §6.1–6.2; Table 2; §7.

### Lightning-fast Boundary Element Method { #p3731196 }

- **Citation**: Jiong Chen, Florian Schäfer, Mathieu Desbrun. ACM Trans. Graph. 44, 4, Article 38 (August 2025). <https://doi.org/10.1145/3731196>
- **License**: CC BY 4.0. Code: <https://gitlab.inria.fr/geomerix/public/lubie>, licence not printed. Uses Intel MKL sparse BLAS and FMM2D/FMM3D (§4.1).
- **What it does**: Builds a sparse inverse-LU preconditioner for dense, asymmetric boundary-integral matrices. It is built in parallel on the GPU, and the GMRES solve runs on the CPU with FMM. Demonstrated on diffusion curves, magnetostatics (ferrofluid), mixed Laplace problems and low-wavenumber Helmholtz.
- **Numbers**:
    - Xeon w7-3555 with an RTX 5000 (32 GB) (§4.1).
    - Van Gogh diffusion image from 6.6M segments: 15 min per colour channel, against 2.1 days with Jacobi (Fig. 1). A 4632-element diffusion image: 1.8 s (Fig. 8).
    - Scaling is near-linear; GMRES needs 7–13 iterations from 65K to 1.1M elements (Fig. 14).
    - The advantage over Jacobi fades as the Helmholtz wavenumber k rises (Fig. 13, 16.2K-triangle turbine).
- **Fit**: `none`, or `bake` at most.
- **Heliogrim**: Acoustics was checked. BEM Helmholtz is how precomputed acoustic transfer works (James et al. 2006, cited §2.4, not opened). This method only helps at low wavenumber, which means low audio frequencies. The audio plan uses geometric occlusion and probe-based reverb with Steam Audio as the spatialiser candidate, and no wave solver ([audio-dsp](../topics/audio/audio-dsp-exploration.md), S38). So BEM has no consumer. Diffusion-curve texture authoring is a DCC task.
- **Verdict**: `skip`.
- **Locators**: abstract; §1; §2.4; §3; §4.1–4.2; §4.5; Figs. 1, 8, 13, 14; §5.

### Group notes: animation

**Cross-cutting.**

- **Garment fitting has two candidates.** [Intersection-Free Garment Retargeting](#p3721238-3730590) (CC BY, CPU, IPC) and [LoBoFit](research-siggraph-2026.md#p3811125) (2026, **NC-ND**, GPU, bone-local) solve the same import problem with opposite trade-offs. Both require the same limb structure. If a spike happens, compare them on the same garments.
- **Rods everywhere.** Tree strands (XPBD Cosserat), knit yarns (Gauss–Newton on control points) and 2026's Knitwear DRS all point to a shared GPU rod primitive. That only matters if hair, ropes, cables or breakable vegetation become goals ([gap 4 in the 2026 review](research-siggraph-2026.md#gaps-in-the-plan-these-papers-expose)).
- **Monte Carlo PDE verdict.** None of the four PDE or harmonic papers, nor Walk on Probes, has an engine consumer today:
    - GI uses probes or cascades and ray or SDF tracing, not diffusion solves (shadows-gi).
    - Audio is geometric (audio-dsp).
    - Terrain fields live on grids, where grid solvers win (inference).
    - The one plausible lane is an editor tool: heterogeneous diffusion curves (2022) or Harnack tracing of winding-number surfaces (2024) as import-validation views. Neither is requested by any plan page.
    - Keep the family at `skip` or `watch` and do not open a topic for it.

**Plan gaps exposed** (checked by grepping `docs/plan` on 2026-11-22):

1. **Destruction and fracture.** `grep -i "fractur|destruction"` over `docs/plan` returns no hits. No system ID covers breakable props, vegetation or structures. Stressful Tree Modeling would feed one; so would the Divide and Truncate and MPM papers from 2026, partly. Flag only.
2. **Character customisation and garment fitting.** No plan page names body variants, garment refitting or layered clothing (the grep for "garment|clothing|customi" hits only the 2026 source page and Interchange's "customizable"). This is the same gap the 2026 LoBoFit entry points at.
3. **Hand–object contact.** S36 lists two-bone, FABRIK and full-body IK, but not finger or grasp IK for props (animation.md). This is minor and not raised by any paper as an engine method.

**Conflicts with recorded decisions.**

- **Q48.1** (no licensed or paid software):
    - Garment retargeting uses "Pardiso [Alappat et al. 2020; Bollhöfer et al. 2019, 2020]". The Bollhöfer citations are the Panua-Pardiso line, which as far as I know is licensed (inference; licence terms not checked). A cook-side reimplementation would need MKL Pardiso or an open sparse solver (CHOLMOD, Eigen) instead.
    - The BEM paper's Intel MKL is proprietary but free of charge (inference, not checked against Q48.1's wording).
    - Guiding WoSt depends on tiny-cuda-nn, whose licence was not checked.
- **Q18.1 and Q34.2**: no conflict.

**Not checked.** Supplements and videos; Appendix C of the hand-retargeting paper (speed-up ideas); the Rags2Riches and BEM timing supplements; licences of every linked repository (elaina, lubie, harnack-blender); whether Stressful Tree Modeling released its Vulkan code; Panua-Pardiso licence terms; James et al. 2006 precomputed acoustic transfer (cited, not opened); the knit paper's article number, which the extracted reference line omits.
