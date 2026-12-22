# Research: Ocean and Fluids

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](index.md) and [work packages](work.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

- Serves W30.0 (authoritative wave function spike; Q30.1), W30.1/W30.3 (FFT cascades, foam, shoreline, wakes; Q30.2), W31.0 (fluids brief; Q31.2), W31.4 (next-generation gas solver spike, the main depth area), W31.3 (shallow water, flow proxy) and W31.5 (scopes 5 to 7: local 3D liquid, large-scale liquid, world-scale gas).
- Reused from existing source reports (not refetched): [Leapfrog Flow Maps, Cirrus, Quadtree Tall Cells](../../sources/research-siggraph-2022-2025.md#p3731180), [Mixed MPM](../../sources/research-siggraph-2026.md#p3811345), [Fire in Paradise](../../sources/research-siggraph-2019-2023.md#p3450626-3459954), [rivers QSG.19](../../sources/research-siggraph-2019-2023.md#p3618350), and the bibliographic checks in [research-world](../../sources/research-world.md) sections 2 and 3.
- Skipped: Q31.1 (own bundle, ruled). Nothing else is closed by an exploration yet; no exploration page exists for W30.0, W31.0 or W31.4.
- Owner rulings respected: Sea of Thieves uses FFT (Tessendorf), not Gerstner; fluids are their own bundle with a hard dependency on particles.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Authoritative height (W30.0) | Gerstner sum with repeat-time-quantised dispersion; fixed-point-iteration inverse for buoyancy | Small set of spectral components (same code path) | Wavelet/boundary-aware waves as shared field | Per-frame FFT readback as the gameplay source |
| FFT cascades, foam (W30.3) | Tessendorf FFT, 4 cascades, Jacobian foam, cascade fade-out by distance | Energy-based foam accumulation (War Thunder "advanced") | Empirical directional spectra (Horvath), Arc Blanc coupling framework | Single large FFT tile |
| Shoreline, wakes | Distance-field + "openness" texture to attenuate and orient waves; camera-windowed wake target | Local shallow-water grid for wakes | Surface wavelets for obstacle interaction | Full 3D liquid for shores |
| Gas solver (W31.4) | Stable-Fluids grid with matrix-free multigrid-PCG as baseline | Leapfrog Flow Maps as quality tier; Loki-style combustion model (concentration + ideal-gas divergence) at game scale | Cirrus-style adaptive tiles, NVIDIA Flow 2 sparse design, Weta two-fluid mixture model | Dense-grid Jacobi-only solve, offline MPI-scale solvers as runtime |
| Splashes and liquid particles | PBF/particle splash in the particle bundle | APIC/FLIP in bounded boxes | Quadtree tall cells, MPM sand (Mixed MPM) for W31.5 | World-scale 3D liquid |
| Gameplay proxy | `sampleWater` via Jolt `ApplyBuoyancyImpulse` | Low-res CPU flow/depth field | none | Server-side fluid simulation |

## Authoritative height function (Serves: W30.0, W30.2, Q30.1)

- Tessendorf's notes treat Gerstner waves as the analytic base case and quantise the dispersion curve so the whole animation repeats after a chosen time (examples at 20 s and 100 s repeat). That is the exact hook for a deterministic, time-periodic, tile-free CPU/GPU function; it also keeps fp32 phase from drifting.
- Gerstner horizontal displacement means height at a world xy needs an inverse (iterate the displacement); a bounded iteration count is a measurable cost per sample, which is what W30.0 should record. No source gives per-sample CPU numbers for this; treat as a gap.
- Shipped games split visuals and gameplay differently; the only primary shipped reference opened (War Thunder) shows Gerstner waves used for the shore/near-island layer ("A = significant wave height, speed derived from A, normals analytic, sawtooth for foam") on top of FFT cascades. Sea of Thieves ([abstract](../../sources/research-world.md)) uses FFT; whether ship physics reads it on the CPU is not stated.
- Jolt exposes buoyancy as a surface-point plus normal and fluid velocity call or as precomputed submerged volumes, so `sampleWater` only needs to return `{height, normal, velocity}` per hull sample.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [1] Tessendorf, Simulating Ocean Water | 2001 (rev. to 2004), SIGGRAPH course notes | abstract (outline and Gerstner/repeat-time sections read; formulas in the PDF body not extracted) | **Should** | Still the basis of every shipped FFT ocean; its Gerstner and repeat-time quantisation is the cheapest deterministic path |
| [2] Fournier, Reeves, A simple model of ocean waves | 1986, SIGGRAPH | listed | **Can** | Original Gerstner use in graphics; Tessendorf covers the same maths |
| [10] Jolt Physics `Body::ApplyBuoyancyImpulse` docs | current docs | full (API section) | **Should** | Defines the exact buoyancy inputs the CPU service must supply (surface point, normal, fluid velocity); MIT |
| [7] Algis et al., Arc Blanc | 2025, JCGT 14(1), arXiv 2503.03326 | abstract | **Revisit** | Documents velocity at any depth and solid-to-fluid coupling input; read the body when designing buoyancy and wake coupling |

## FFT cascades, foam, geometry (Serves: W30.3, Q30.2)

- War Thunder (NVIDIA CGDC 2015, slides read in full): one FFT tile looks natural up close but repeats in the distance and larger FFTs cost too much, so the spectrum is split into 4 cascades, each with its own inverse FFT, results combined; distant cascades are faded out and excluded to save GPU work. This matches the owner's four-cascade start (Q30.2). The slides give no timings in the text layer (images); costs remain a measurement gap.
- Foam: Jacobian of the flat-to-displaced transform, J less than a threshold M (about 0.3 to 0.5) marks breaking; foam textures modulated by saturate(k(M-J)). Advanced variant: breaking injects turbulent energy per cascade, decays exponentially in time and blurs in space, stretching thins and squeezing thickens the foam layer. Same technique class is described in the Tessendorf notes' choppy-wave section.
- Surface mesh: frustum quadtree of precomputed vertex grids with vertex-shader geomorphing (also works with tessellation). For Heliogrim this meets the mesh-shader requirement as an open question, not a verdict (gap).
- Wake and obstacle interaction beyond foam decals: surface wavelets (Jeschke et al. 2018) generalise Fourier methods to local obstacle interaction; abstract reports large domains, no benchmark opened. Boundary-aware follow-up (2020) is listed only.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [4] Ocean simulation and rendering in War Thunder | 2015, NVIDIA CGDC | full | **Should** | Shipped 4-cascade FFT, Jacobian foam, geomorphed quadtree, shore distance field; numbers not extractable |
| [3] Ang et al., The Technical Art of Sea of Thieves | 2018, SIGGRAPH Talks (2 pp.) | abstract (see [research-world](../../sources/research-world.md)) | **Should** | Shipped FFT ocean in a sailing game; the closest genre match |
| [5] Jeschke et al., Water Surface Wavelets | 2018, ACM TOG 37(4) 94 | abstract | **Revisit** | Real-time obstacle interaction on huge domains; trigger: wake quality from the camera-window target proves insufficient. Paper PDF is CC BY-NC-SA, do not vendor |
| [6] Jeschke et al., boundary-aware water waves | 2020, TOG | listed | **Revisit** | Lead for shoreline wave behaviour; open before W30.3 shoreline design |
| [8] Dupuy, Bruneton, Real-time animation and rendering of ocean whitecaps | 2012, SIGGRAPH Asia Tech Briefs | listed | **Can** | Whitecap rendering lineage and layered displacement; modern successors need checking |
| [9] Horvath, Empirical directional wave spectra for CG | 2015 | listed | **Revisit** | Directional spectrum to map wind speed/direction to spectrum (S32 coupling); open before the spectrum choice |

## Shoreline and wakes (Serves: W30.3, W31.3)

- War Thunder: a shore distance field generated on the GPU at location load (4k x 4k texture for a 65 km x 65 km world; RGBA8 holding depth, distance to shore and gradient) supplies phase for shore waves, which run parallel to the shore. A second "downwind openness" texture (sample directions around a texel, terrain=1, water=0, blurred) shrinks ocean and shore waves in lee areas and removes them in rivers and lakes automatically. This maps directly onto the S27 terrain height service as source.
- Local interactive water near ships and rivers is a bounded 2D problem; the rivers/floods reference ([QSG.19](../../sources/research-siggraph-2019-2023.md#p3618350)) covers authoring flows from a river network.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [4] War Thunder (shore section) | 2015, CGDC | full | **Should** | Concrete, cheap shoreline recipe from depth and distance fields |
| [22] Rivers and floods (QSG.19) | 2019-2023 SIGGRAPH report | see linked entry | **Can** | River network to flow field input for W31.3 |

## Gas solver survey (Serves: W31.0, W31.4, Q31.2)

**The "everything is forces" source was not found.** Searches over Weta FX publications (key-publications page, Stomakhin, Wretborn and Batty author pages) and the opened papers do not contain that phrase; the Weta publications page lists no talk with that title. Closest primary sources, in order of likelihood: Loki (SIGGRAPH 2022, unified framework, "what is simulated, not when"), Edholm et al. 2023 (combustion in Loki), Kora (DigiPro 2026, fire toolset on the Loki combustion solver) and the two Wretborn et al. mixture/two-fluid papers (2025, 2026). Treat the attribution as unresolved until the owner supplies the talk or the Loki PDF section is read (both full PDFs exceeded the fetch size cap, 10 MB). It may also be an artist-facing description of Loki's shared force handling (drag, buoyancy, SPH forces, force fields across solvers); that is an inference, not evidence.

What the opened Weta sources do establish:

- Loki unifies FLIP liquids, adaptive volumetric fluids, SPH, MPM and mesh solids under a declarative state machine plus automatic scheduler; collision and attachment constraints are shared across object dimensions; MPI distribution and sparse structures. It is a production CPU/MPI framework, not a real-time one.
- Edholm 2023 (read in full, two pages): combustion in Loki tracks real chemicals including soot formation and oxidation, uses the ideal gas law with decoupled pressure to drive expansion through a divergence term, stores amounts of each chemical per voxel (a dimensionless concentration, so expansion can be delayed or partial), tracks the flame front with an SDF propagated at flame speed, and replaces a linear diffusion solve with Gaussian convolution for production speed. Force fields drive art-directed flow (the fire tornado through a turbine); wind is applied as a velocity boundary condition on the sparse domain border; spray is coupled to the combustion volume by a drag force. This is the strongest "forces" evidence found: coupling and art direction go through forces and divergence sources on one Eulerian gas grid.
- Kora (2026): adds an energy-cascade turbulence model (inject kinetic energy back via noise); buckets (sparse tiles) are the unit of distribution; outputs soot, temperature, heat and flame-front channels that drive shading. Only search excerpts were read, so `listed`.
- Wretborn et al. (2025, EG; 2026, TOG 45(6)): one multi-scale two-phase model spanning scattered spray/foam/bubbles and dense layered regions; relevant later for W31.5 (splash-to-sea coupling), not for a first gas solver. 2026 partitioner (optimal transport) is an offline distribution result; ignore for runtime.

What survives at real-time budgets (from existing reports, other hardware, not transferable to the 4070 baseline without measurement): Leapfrog Flow Maps run 128^3 gas at 5.6 ms per step on an RTX 4090 including rendering (CUDA, whole frame on a 4090, so a game budget implies roughly 64^3 to 96^3 or a sparse domain; inference). Its fused matrix-free tiled MGPCG is worth taking even without flow maps. Cirrus is adaptive but offline (0.1 to 3.3 s per step). Fire in Paradise runs 82 ms per step at 160^3 on a GTX 1080: reference only. NVIDIA Flow (sparse-grid gas and fire library for DX11, Windows only; Flow 2 ships in the PhysX repo under an unconfirmed per-directory licence, repo-level BSD-3) is the closest shipped real-time sparse-grid design, but is DX-bound; use as design reference.

Likely growth path implied by the evidence (for the exploration to test, not a decision): a Stable-Fluids grid on sparse 8^3 tiles with multigrid pressure; a smoke/fire state per cell with concentration plus temperature and a divergence source for expansion (Edholm); forces as the single coupling interface (wind boundary, drag from particles, force-field volumes); flow-map advection as an optional quality tier.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [12] Edholm et al., Fire and Explosions in Avatar: The Way of Water | 2023, SIGGRAPH Talks | full | **Can** | Compact, usable combustion formulation (concentration, ideal-gas divergence, SDF flame front); offline hardware |
| [11] Lesser et al., Loki | 2022, ACM TOG 41(4) 50 | abstract | **Revisit** | Unification and scheduling ideas; read body for force/coupling design when W31.4 starts |
| [13] Nielsen et al., Physics-Based Combustion Simulation | 2022, ACM TOG 41(5) 176 | abstract (first sentence only) | **Revisit** | Foundation of Edholm's model; body unread |
| [14] Stomakhin, Kora | 2026, DigiPro | listed | **Revisit** | Newest Weta gas/fire statement; open the PDF when size limits allow |
| [15] Wretborn et al., unified multi-scale (bubbles 2025; two-phase 2026) | EG 2025; TOG 45(6) 2026 | listed (author page summary) | **Revisit** | Trigger: W31.5 splash and sea coupling |
| [16] Wretborn et al., partitioner | 2026, TOG | listed | **Ignore** | Cluster-scale load balancing |
| [17] Sun et al., Leapfrog Flow Maps | 2025, TOG 44(4) | full (via existing report) | **Can** | Best real-time gas quality tier; CC BY 4.0 paper, no code release noted |
| [18] Wang et al., Cirrus | 2025, TOG 44(4) | full (via existing report) | **Revisit** | Tile hash layout and particle-driven refinement ideas; offline |
| [21] Fire in Paradise | 2023 | full (via existing report) | **Ignore** | Fire-spread reference, 82 ms at 160^3 on GTX 1080 |
| [26] Stam, Stable Fluids | 1999, SIGGRAPH | listed (see [research-world](../../sources/research-world.md)) | **Should** | Still the grid-gas base every GPU smoke starts from; modern successor Leapfrog |
| [27] Museth, VDB / NanoVDB | 2013 TOG; 2021 SIGGRAPH Talk | abstract (research-world) | **Can** | Sparse brick idea for gas, SDFs and fog; Apache-2.0/MPL status of NanoVDB to be confirmed before vendoring (ask-worthy) |
| [29] NVIDIA Flow / Flow 2 | 2017, 2022-26, repo | abstract (GitHub page) | **Revisit** | Shipped sparse-grid reference; DX11-only original, licence unconfirmed |
| [30] Unreal Niagara Fluids | docs, current | abstract | **Can** | Shows industry shape: 2D game templates, 3D cinematic templates, flipbook bake as cost control; proprietary, design reference only |

## Liquids, splashes, granular (Serves: W31.0, W31.2, W31.5)

- Splashes and spray in the first version fit particle-based methods (PBF: Macklin and Müller 2013; unified particle physics, TOG 33(4) 2014). Both are GPU friendly; numbers are 10^5 to 10^6 particles per [research-world](../../sources/research-world.md) (unverified there); measure on baseline.
- APIC/FLIP (Jiang 2015; Zhu and Bridson 2005) give lower dissipation in bounded boxes at higher complexity (grid pressure solve plus transfer).
- Local 3D liquid at scale (W31.5): Quadtree Tall Cells is a CPU offline result (41.3 s per step at 512^3 effective on a Ryzen 9 5950X); the real-time tall-cell lineage (Chentanez and Müller 2010-2011, restricted tall cell grid) could not be opened (ACM 403), so it stays `listed`.
- Mixed MPM: about 20 FPS for 673K sand particles on a workstation GPU, two-way coupled; candidate for a bounded granular region only.
- SPH survey (Koschier et al.) as reference for neighbour search cost.

| Source | Year, venue | Evidence | Verdict | Why (one line) |
|---|---|---|---|---|
| [24] Macklin, Müller, Position Based Fluids | 2013, TOG 32(4) | abstract (research-world) | **Should** | GPU-friendly, stable particle liquid for splashes |
| [25] Macklin et al., Unified Particle Physics | 2014, TOG 33(4) 153 | abstract (research-simulation) | **Can** | FleX lineage; couples liquids with solids in one particle system |
| [23] Zhu, Bridson 2005; Jiang et al. APIC 2015 | SIGGRAPH | abstract | **Can** | Bounded-box FLIP/APIC if PBF looks too compressible |
| [19] Narita et al., Quadtree Tall Cells | 2025, SIGGRAPH | full (via existing report) | **Revisit** | Natural W31.5 basin representation, trigger: W31.5 scoped |
| [20] Daviet, Mixed MPM | 2026, TOG 45(4) 151 | full (via existing report) | **Revisit** | Trigger: owner scopes granular regions |
| [28] Koschier et al., SPH techniques | 2019 EG tutorial / 2022 STAR | abstract | **Can** | Neighbour search and boundary handling reference; arXiv 2009.06944 |

## Gameplay proxy and server (Serves: W30.2, W31.3)

- Jolt's buoyancy call is fed by a surface point/normal or by precomputed submerged volumes, plus average fluid velocity: a `sampleWater` service returning height, normal and velocity per hull sample is sufficient; the buoyancy value (1 = neutral) is tuned rather than a density.
- No shipped source opened states how an MMO keeps server and client waves in agreement. The plan's approach (shared pure function, tolerance rather than bitwise) is consistent with Tessendorf's periodic Gerstner formulation but unproven; it needs the 10k-point test.
- Fluid visuals stay client-only (see Tension below for one wording risk).

## Tension with rulings

- None of the evidence contradicts the rulings. One caution on Q31.2 "the first solver is chosen for the quality it can grow into": the Weta solver evidence is offline and CPU/MPI, so quality growth from it applies to formulation (concentration, divergence, force coupling), not to cost.
- The brief named an "everything is forces" source; none was found (see gas section). The ruling's wording is kept as is.

## Gaps

- The "everything is forces" Weta source is unidentified. Next step: owner gives the talk, or read Loki sections 7.4 and the coupling sections from a local copy (fetch limit 10 MB blocked it) and the Kora body.
- No timings for FFT cascades (256^2 x 4) on RDNA3/Ada, no CPU cost per Gerstner sample with inverse iteration; both W30.0 and W30.3 must measure. War Thunder timings are in slide images.
- Sea of Thieves body (2-page talk) not opened; whether ship physics samples the CPU field is unknown.
- Chentanez and Müller restricted tall cell grid, Dupuy and Bruneton, Horvath, Fournier and Reeves, Jeschke 2020 are `listed` only.
- NanoVDB and NVIDIA Flow 2 licences need file-level confirmation before any vendoring; no Vulkan evidence for Flow 2.
- Leapfrog Flow Maps numbers are CUDA on an RTX 4090; port feasibility to ASL/Vulkan compute is unmeasured.

## Sources

1. Tessendorf. Simulating Ocean Water. SIGGRAPH course notes, 2001 (rev. 2002-04). https://jtessen.people.clemson.edu/reports/papers_files/coursenotes2002.pdf
2. Fournier, Reeves. A Simple Model of Ocean Waves. SIGGRAPH 1986. (listed)
3. Ang, Catling, Cifariello Ciardi, Kozin. The Technical Art of Sea of Thieves. SIGGRAPH Talks, 2018. (see [research-world](../../sources/research-world.md))
4. Ocean simulation and rendering in War Thunder. NVIDIA CGDC, 2015. https://developer.download.nvidia.com/assets/gameworks/downloads/regular/events/cgdc15/CGDC2015_ocean_simulation_en.pdf
5. Jeschke, Skrivan, Müller-Fischer, Chentanez, Macklin, Wojtan. Water Surface Wavelets. ACM TOG 37(4) 94, 2018. https://research-explorer.ista.ac.at/record/134 (DOI 10.1145/3197517.3201336; PDF CC BY-NC-SA 4.0)
6. Jeschke et al. Boundary-aware water waves. TOG, 2020. (listed; see research-world)
7. Algis, Bramas, Darles, Aveneau. Arc Blanc: a real time ocean simulation framework. JCGT 14(1), 2025. https://arxiv.org/abs/2503.03326 (paper only, no code released per the page)
8. Dupuy, Bruneton. Real-time animation and rendering of ocean whitecaps. SIGGRAPH Asia Technical Briefs, 2012. (listed)
9. Horvath. Empirical directional wave spectra for computer graphics. 2015. (listed)
10. Jolt Physics, `Body::ApplyBuoyancyImpulse`. https://jrouwe.github.io/JoltPhysics/class_body.html (library MIT)
11. Lesser, Stomakhin, Daviet, Wretborn, Edholm, Lee, Schweickart, Zhai, Flynn, Moffat. Loki. ACM TOG 41(4) 50, 2022. https://doi.org/10.1145/3528223.3530058 (abstract via https://history.siggraph.org/learning/loki-a-unified-multiphysics-simulation-framework-for-production-by-lesser-stomakhin-daviet-wretborn-edholm-et-al/)
12. Edholm, Stomakhin, Deshprabhu, Caeiro Cebrian, Hu, Pope. Fire and Explosions in Avatar: The Way of Water. SIGGRAPH Talks, 2023. https://doi.org/10.1145/3587421.3595406
13. Nielsen, Bojsen-Hansen, Stamatelos, Bridson. Physics-Based Combustion Simulation. ACM TOG 41(5) 176, 2022. https://doi.org/10.1145/3526213
14. Stomakhin. Kora: A Physics-Based Fire Pipeline and Toolset. DigiPro 2026. https://alexey.stomakhin.com/research/digipro2026_kora.pdf (listed)
15. Wretborn, Stomakhin, Batty. A Unified Multi-scale Method for Simulating Immersed Bubbles. Eurographics 2025; and A Unified Multi-Scale Method for Simulating Two-Phase Immiscible Flows. TOG 45(6), 2026. https://dl.acm.org/doi/10.1145/3842566
16. Wretborn, Schoo, Lee, Batty, Stomakhin. A practical partitioner for distributed simulations on sparse dynamic domains using optimal transport. TOG, 2026. https://dl.acm.org/doi/10.1145/3787521
17. Sun et al. Leapfrog Flow Maps for Real-Time Fluid Simulation. TOG 44(4), 2025. https://doi.org/10.1145/3731180
18. Wang et al. Cirrus. TOG 44(4), 2025. https://doi.org/10.1145/3731190
19. Narita, Ochiai, Kanai, Ando. Quadtree Tall Cells for Eulerian Liquid Simulation. SIGGRAPH 2025. https://doi.org/10.1145/3721238.3730652
20. Daviet. Mixed MPM. TOG 45(4) 151, 2026. (see [research-siggraph-2026](../../sources/research-siggraph-2026.md#p3811345))
21. Fire in Paradise: Mesoscale Simulation of Wildfires. SIGGRAPH 2021-23 report entry. (see [research-siggraph-2019-2023](../../sources/research-siggraph-2019-2023.md#p3450626-3459954))
22. Rivers and floods entry QSG.19. (see [research-siggraph-2019-2023](../../sources/research-siggraph-2019-2023.md#p3618350))
23. Zhu, Bridson. Animating Sand as a Fluid. SIGGRAPH 2005; Jiang et al. The Affine Particle-In-Cell Method. SIGGRAPH 2015.
24. Macklin, Müller. Position Based Fluids. TOG 32(4), 2013. https://mmacklin.com/pbf_sig_preprint.pdf
25. Macklin, Müller, Chentanez, Kim. Unified Particle Physics for Real-Time Applications. TOG 33(4) 153, 2014.
26. Stam. Stable Fluids. SIGGRAPH 1999.
27. Museth. VDB. TOG 2013 (DOI 10.1145/2487228.2487235); NanoVDB, SIGGRAPH Talks 2021.
28. Koschier, Bender, Solenthaler, Teschner. SPH Techniques for the Physics Based Simulation of Fluids and Solids. EG 2019 tutorial, arXiv 2009.06944.
29. NVIDIA Flow. https://github.com/NVIDIAGameWorks/Flow ; Flow 2 in https://github.com/NVIDIA-Omniverse/PhysX (licence to confirm)
30. Unreal Engine documentation, Niagara Fluids. https://dev.epicgames.com/documentation/en-us/unreal-engine/niagara-fluids-in-unreal-engine
