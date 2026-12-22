# Research: SIGGRAPH 2026 papers

**Status**: <span class="hg-status summary">sources</span>. Collected 2026-11-22 for the battle plan. Nothing here is a decision; topic pages link the entries that matter to them.

**Method note**: The owner supplied 40 papers from SIGGRAPH 2026: 13 from SIGGRAPH Conference Papers '26 (DOI prefix `10.1145/3799902.*`) and 27 from ACM Transactions on Graphics 45(4) (`10.1145/3811*`). Text was extracted with `pdftotext -layout` and read by five review agents on 2026-11-22, one per domain. Each agent read the abstract, contributions, method overview, results, limitations and licence statement, but not proofs, appendices or supplements. Every entry below is therefore `verified (full text)` for the parts it cites; the **Locators** line names the sections. Two points were re-checked by hand against the extracted text: Divide and Truncate's main text names no GPU model, and M-ABD's Table 1 gives 17 ms for the ragdoll scene.

Some limits on the numbers. Hardware and timings are the authors' own and were not measured on Heliogrim targets. Where a table came out garbled in the extraction, only unambiguous cells are quoted. "(inference)" marks a reviewer's reading, not something the paper states.

## Attribution and licences

Each paper below is cited by authors, venue and DOI; that citation is the attribution the licence requires. The licence in each entry is quoted from the paper's first page.

- **CC BY 4.0**: 33 papers. Text, figures and numbers may be reused with attribution.
- **CC BY-NC-ND 4.0**: 6 papers, marked **NC-ND** below: DJM, LoBoFit, PR-Cage, the parametric CCD paper, Skinned Motion Retargeting and Iskra. Quote them, cite them, and do not copy their figures or text into engine material.
- **No CC statement, ACM copyright**: 1 paper, Progressing LOD Elastodynamics.

The licence covers the paper, not the algorithm. A clean-room implementation of a method is a separate question from the text licence (inference, not legal advice). No paper prints a licence for its released code, so check each repository before vendoring anything.

## Summary

Fit values:

- `runtime`: per frame in a shipped game.
- `runtime-with-budget`: realtime, but heavy, bounded in scope or high tier.
- `bake`: asset pipeline, import or cook.
- `editor/audit`: reference solutions, validation or test sources.
- `none`: no engine use.

| Paper | Fit | Verdict | Systems |
|-------|-----|---------|---------|
| [Better Bending](#p3811373) | editor/audit | adopt-candidate (as reference and tests) | S35 |
| [Divide and Truncate](#p3811143) | runtime-with-budget | adopt-candidate (GPU cloth design) | S35 |
| [Stochastic geomorphological transport](#p3811336) | bake | adopt-candidate | S33, S27 |
| [M-ABD](#p3811276) | runtime-with-budget | spike | S34 |
| [Mixed MPM](#p3811345) | runtime-with-budget | spike | S31, S28, S34 |
| [PR-Cage](#p3811300) | bake | spike | S34, S35, culling bounds |
| [LightOpt](#p3811072) | bake | watch (spike once local lights exist) | S19, S20 |
| [LoBoFit](#p3811125) | bake | watch (spike if body variants become a goal) | S36, S49 |
| [Distributed ABD](#p3811106) | bake | watch (partition idea only) | S57, S34 |
| [Floating-point robust CCD](#p3811310) | editor/audit | watch (test-generation method) | S61, S62, S34 |
| [Koopman deformables](#p3811273) | runtime-with-budget | watch | S35, S25 |
| [Implicit surface compression](#p3811298) | runtime-with-budget | watch | S28, S20, S40 |
| [Gabor Fields](#p3811369) | none or bake | watch | S21 |
| [Fur and hair multiple scattering](#p3811343) | none | watch | none yet |
| [Knitwear DRS](#p3811277) | runtime-with-budget or bake | watch | S35 |
| [B-spline cloth](#p3811278) | editor/audit | watch | S35 |
| [Quad-dominant reduction](#p3811043) | bake | watch | S36, S49 |
| [DJM](#p3811145) | bake | watch | S18 |
| [Spatiotemporal FLIP](#p3811289) | bake | watch | S31 |
| [MPM Lite](#p3811294) | bake | watch | S31 |
| [Iskra](#p3811371) | bake | watch | S33, S49 |
| Smith multi-bounce, SH products, radiance caching, Walk on Probes, Lucky HDR, sparse permutation, Coons volumes, MegaNorm, implicit minimal surfaces, HSC, Progressing LOD, mpcGear, hair curvature editing, motion retargeting, Schrödinger bridges, LBM-MPM, Woodstock, both GPIS papers | mostly none or offline | skip | none |

## Gaps in the plan these papers expose

These are gaps in the battle plan, not things any one paper fixes. Checked against `docs/plan/topics/*` on 2026-11-22.

1. **Local-light culling and budget.** No topic page covers clustered or tiled culling of local lights, or a lights-per-pixel budget; the only mention is particle lighting in [research-world](research-world.md). LightOpt's premise, that cost scales with lights per pixel, has nowhere to land until that exists. Linked from [shadows-gi](../topics/shadows-gi/index.md).
2. **BRDF multiple-scattering energy compensation.** S16 has no energy compensation. The cheap realtime answer is a Kulla–Conty (2017) or Turquin (2019) lookup table; both are cited in the Smith multi-bounce paper's §2 but were not opened here, so they are `unverified`. The multi-bounce paper itself is offline and could only produce ground truth. Filament gives a realtime reference ([2019 to 2023](research-siggraph-2019-2023.md#filament)). Linked from [materials-post](../topics/materials-post/index.md).
3. **Cloth bending model.** S35 does not say which bending constraint the cloth uses. Better Bending gives a recommendation and benchmarks. Linked from [physics-cloth](../topics/physics-cloth/index.md).
4. **Hair and grooms.** No system ID covers strand hair. Three papers (fur scattering, coiled-hair editing, knitwear rods) would feed one if the owner wants it. Not raised as a question; flagged here only.
5. **Python or PyTorch in the asset pipeline.** LoBoFit, Iskra, motion retargeting and the Warp-based Mixed MPM all assume one. Whether the S49 or S58 tooling may host a Python worker is undecided.

## Rendering

### LightOpt: Lights Optimization for Real-time Rendering { #p3811072 }

- **Citation**: Tuo Chen, Luyan Cao, Kui Wu, Shimin Hu. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811072>
- **License**: CC BY 4.0. No code release stated.
- **What it does**: An offline differentiable optimiser rewrites an artist's point and spot lights into fewer lights. It can move, recolour, re-aim, merge, delete or add lights so that surface irradiance stays close to the original. An overlap loss reduces lights per pixel; an attraction loss prevents under-lit areas. It also handles time-of-day lights.
- **Numbers**:
    - About 10 min per scene. Scenes have 80 to more than 300 lights in open worlds of about 16 × 16 km, optimised in spatial batches (§4).
    - 20–53% fewer lights and 18–52% lower lighting cost (abstract, §1).
    - Valley scene, deferred pass on an RTX 3090 at 1080p: 0.95 → 0.57 ms (Table 3). Average speedup 1.37–1.67×, up to 2.07× (Table 2).
- **Fit**: `bake`, as an editor or cook step.
- **Caveats**: Assumes visibility = 1, so shadow-casting lights are excluded. Ignores specular and area lights. Uses Frostbite/Unity attenuation (§3.1, Eq. 3–4).
- **Heliogrim**: S19/S20. Would write a per-tier light set at cook time, but needs gap 1 closed first.
- **Verdict**: `watch`; spike once clustered local lighting exists and real scenes have hundreds of lights.
- **Locators**: abstract; §1; §3.1, §3.5–3.8; §4; Tables 2–3; §5 limitations.

### Successive Height Preintegration for Multiple Bounces in Smith Microfacet BRDFs { #p3811194 }

- **Citation**: Siyuan Zhang, Takuya Funatomi, Yuki Fujimura, Yasuhiro Mukaigawa, Hiroyuki Kubo. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811194>
- **License**: CC BY 4.0.
- **What it does**: A multi-bounce Smith BRDF with height-interdependent bounces, preintegrated over height. It has lower variance than Bitterli–d'Eon 2022 and Cui 2023, with a very small bias.
- **Numbers**: Evaluation is stochastic, in Mitsuba on a CPU (§5). There is no closed form.
- **Fit**: `editor/audit` at most, as ground truth for fitting a realtime compensation table (inference).
- **Heliogrim**: S16. See gap 2. Related offline Smith multiple-scattering work: [non-uniform heightfields](research-siggraph-2019-2023.md#p3588432-3591486).
- **Verdict**: `skip` for the engine.
- **Locators**: abstract; §1; §2; §4.4; §5; §6.

### Efficient Fur and Hair Multiple Scattering Using Volumetric Approximation { #p3811343 }

- **Citation**: Ruike Hu, Junqiu Zhu, Minghao Lin, Ruian Zhang, Lu Wang, Jie Guo, Yanwen Guo, Lingqi Yan. ACM TOG 45(4), Article 92. <https://doi.org/10.1145/3811343>. A corrected version of record was published 2026-11-10.
- **License**: CC BY 4.0. Code: <https://github.com/NJUCG/efficient-fur-hair-ms-vol-approx>, no licence printed.
- **What it does**: Computes direct light on the explicit fibres. Multiple scattering comes from an anisotropic medium voxelised from the strands, using one stochastic single-scatter event per pixel, re-weighted to stand in for higher orders.
- **Numbers**:
    - Mitsuba 0.6 on a CPU, 1024²: human hair 1.17 min, against 9.98 min for path tracing and 2.27 min for Dual Scattering (§4).
    - A 128³ grid is about 12 MB (§4 ablation).
    - The authors call the method "amenable to real-time" but give no GPU implementation (§6).
- **Fit**: `none` today.
- **Heliogrim**: No hair system (gap 4). The density grid could also serve hair self-shadowing (inference).
- **Verdict**: `watch`.
- **Locators**: abstract; §1; §3; §4; §6.

### Generalized Spherical Harmonics Products using Spherical Grids { #p3811322 }

- **Citation**: Di An, Jiaqi Wu, Bowen Xu, Lingqi Yan, Kun Xu. ACM TOG 45(4), Article 63. <https://doi.org/10.1145/3811322>
- **License**: CC BY 4.0.
- **What it does**: Computes products of SH functions of mixed orders through a Gauss–Legendre × uniform spherical grid.
- **Numbers**: It only beats the traditional method at order n ≥ 6 on a GPU or n ≥ 5 on a CPU (§7.1.2).
- **Fit**: `none`. Games use L2.
- **Heliogrim**: S20 has no PRT or high-order SH.
- **Verdict**: `skip`.
- **Locators**: §1; §7; §7.1.2; Table 2.

### Radiance Caching for Differentiable Path Tracing { #p3811398 }

- **Citation**: Ziyi Zhang, Delio Vicini, Sebastian Winberg, Stephan Garbin, Wenzel Jakob. ACM TOG 45(4), Article 135. <https://doi.org/10.1145/3811398>
- **License**: CC BY 4.0.
- **What it does**: Inverse rendering recovers materials under unknown lighting. A learned hashgrid radiance cache is blended with the BSDF estimator through a learned field α(x).
- **Numbers**: 0.094 s per iteration against 0.091 s for PRB at 2¹⁸ pixels (§4.6, Table 5). The cache is 240 MB (App. D).
- **Fit**: `bake`, for material capture.
- **Heliogrim**: No capture pipeline in S49. Not the real-time radiance caching of [Lumen](research-siggraph-2019-2023.md#lumen-radiance-caching-2021).
- **Verdict**: `skip`.
- **Locators**: §1; §3; §4.6; Table 5; App. D.

### Gabor Fields: Orientation-Selective Level-of-Detail for Volume Rendering { #p3811369 }

- **Citation**: Jorge Condor, Nicolai Hermann, Mehmet Ata Yurtsever, Piotr Didyk. ACM TOG 45(4), Article 62. <https://doi.org/10.1145/3811369>
- **License**: CC BY 4.0. The WDAS cloud asset used in Fig. 10 is CC BY-SA 3.0.
- **What it does**: Represents density as Gaussian and Gabor kernels in a frequency and orientation pyramid. LOD is kernel masking: no extra memory and smooth transitions.
- **Numbers**:
    - Assets are 1–2 MB, against 10–7765 MB as voxel grids (Table 4).
    - Multiple scattering at 8 spp takes 4–5.7 s per frame on an RTX 4090 (Fig. 9).
    - At about 4300× compression it is "substantially slower" to trace than a voxel grid (§8).
- **Fit**: `none` at runtime; possibly a storage format.
- **Heliogrim**: S21 clouds. A compact authored-cloud format, if a fast splatting renderer for it appears.
- **Verdict**: `watch`.
- **Locators**: §1; §4.6; §5; §7.3; §8; Table 4; Figs. 2, 9.

### Probe-based Walk on Spheres for Efficient Path Reusing { #p3811366 }

- **Citation**: Wanchao Huang, Yutian Zhu, Qing Fang, Ligang Liu. ACM TOG 45(4), Article 129. <https://doi.org/10.1145/3811366>
- **License**: CC BY 4.0. Code: <https://github.com/USTCGCL-WoS/Walk-on-Probes>.
- **What it does**: A variance-reduced Monte Carlo PDE solver. Its "probes" are not lighting probes.
- **Numbers**: Seconds to minutes on a CPU. Memory makes a GPU version hard (§6).
- **Fit**: `none`.
- **Verdict**: `skip`.
- **Locators**: §1; §5; §6.

### Lucky High Dynamic Range Smartphone Imaging { #p3811374 }

- **Citation**: Baiang Li, Ruyu Yan, Ethan Tseng, Zhoutong Zhang, Adam Finkelstein, Jiawen Chen, Felix Heide. ACM TOG 45(4), Article 157. <https://doi.org/10.1145/3811374>
- **License**: CC BY 4.0. Project page: <https://lucky-hdr.github.io/>.
- **What it does**: Merges handheld RAW bursts into HDR images.
- **Numbers**: 7 ms per merge at 512² on an RTX A6000 (Table 2).
- **Fit**: `none` for the engine. At most an HDR capture tool for IBL reference, outside the engine (inference).
- **Verdict**: `skip`.
- **Locators**: §1; §5.3; §6.

## Geometry and asset processing

### Global Discrete Optimization for Quad-Dominant Mesh Reduction { #p3811043 }

- **Citation**: Yuzhe Luo, Jingchen Gao, Zherong Pan, Kui Wu, Xuebo Ji, Xiaogang Jin, Xifeng Gao. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811043>
- **License**: CC BY 4.0. No code. The solver is OR-Tools CP-SAT.
- **What it does**: A global ILP picks which edges to keep, with quad topology as a hard constraint. The resulting LODs keep their edge loops, so they still deform under skinning.
- **Numbers**:
    - The ILP always hits its 180 s limit; the other stages take under 12 s, on an 8-core i7-9700 (§4.1).
    - Quad preservation ratio 0.928, against 0.792 for the baseline (Table 1).
- **Fit**: `bake`. About 3 minutes per asset per LOD.
- **Heliogrim**: LODs for skinned crowds (S36, S49). Not the S18 DAG, which needs triangle simplification with locked borders.
- **Verdict**: `watch`.
- **Locators**: §1; §3.2–3.3; §4.1; Table 1; §5.

### DJM: Compact Base Meshes for Displacement Mapping using Triangle Jacobians { #p3811145 }

- **Citation**: Congyi Zhang, Nicholas Vining, Yanhong Lin, Alireza Khatami, Ziyu Sun, Xiaohu Guo, Wenping Wang, Alla Sheffer. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811145>
- **License**: **NC-ND**. Code and inputs: <https://www.cs.ubc.ca/labs/imager/tr/2026/djm/>.
- **What it does**: A bijectivity- and Jacobian-bounded QEM simplifier that builds base meshes for vector displacement in the micromesh style.
- **Numbers**:
    - About 15 min for the base mesh plus 28 min for the maps per asset; no hardware stated (§5.1).
    - RMS max 0.427, against 2.581 for Micromesh (Table 1).
    - Closed meshes only (§6).
- **Fit**: `bake`.
- **Heliogrim**: S18 plans a Nanite-style DAG, not micromesh. Only relevant if a displaced format is added. Its predecessor is [Micro-Mesh Construction](research-siggraph-2019-2023.md#micro-mesh-construction).
- **Verdict**: `watch`.
- **Locators**: §1; §3.2; §4.1; §5; Table 1; §6.

### PR-Cage: Progressive Feasibility Relaxation for Tight Bounding Cage Generation { #p3811300 }

- **Citation**: Huibiao Wen, Kaikai Qin, Xinxin Su, Jingcheng Mei, Shuangmin Chen, Chongyang Deng, Changhe Tu, Shiqing Xin, Wenping Wang. ACM TOG 45(4), Article 149. <https://doi.org/10.1145/3811300>
- **License**: **NC-ND**. No code.
- **What it does**: Builds a strictly enclosing, self-intersection-free, manifold low-poly cage. It uses constrained QEM collapses, each a small QP, with a progressively relaxed thickness bound.
- **Numbers**:
    - Average 43 s on Thingi10K and 15 s on ABC, with 100% success on an i9-13900K. Baselines take 2152–2611 s and succeed 94–96% (Table 1).
    - Median Hausdorff error 1.4–2.3%; median size 302 faces (§4.2).
    - Cloth and rigid-contact proxies jitter less than competing cages (§5.1–5.2).
- **Fit**: `bake`.
- **Heliogrim**: Three uses:
    - Cooked collision proxies for static or kinematic Jolt mesh shapes (S34).
    - Cloth-versus-environment proxies (S35).
    - A tight conservative bound for [bounding volumes](../topics/actors-and-scene/bounding-volumes.md).

    It is non-convex, so it does not replace convex decomposition for dynamic bodies, and it cannot be an occluder (inference).
- **Verdict**: `spike`, as a clean-room cook-step prototype.
- **Locators**: §1; §3.1–3.4; §4.1–4.3; Table 1; §5.1–5.4; §6.

### Fast Sparse Matrix Permutation for Mesh-Based Direct Solvers { #p3811189 }

- **Citation**: Behrooz Zarebavani, Ahmed H. Mahmoud, Ana Dodik, Changcheng Yuan, Serban D. Porumbescu, John D. Owens, Maryam Mehri Dehnavi, Justin Solomon. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811189>
- **License**: CC BY 4.0. Code: <https://github.com/BehroozZare/fast-permute>.
- **What it does**: A patch-based fill-reducing ordering for sparse Cholesky.
- **Numbers**: Up to 10.27× faster than METIS; only pays off above about 50K vertices (§6.1, §6.6).
- **Heliogrim**: No current system uses sparse Cholesky.
- **Verdict**: `skip`.
- **Locators**: §4; §6; §7.

### C0 Generalized Coons Volumes over Arbitrary Polyhedra { #p3811087 }

- **Citation**: Kaikai Qin, Zeqi Ge, Péter Salvi, Chenhao Ying, Huibiao Wen, Kepeng Xu, Shiqing Xin, Chongyang Deng. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811087>
- **License**: CC BY 4.0.
- **What it does**: Transfinite volumes over arbitrary polyhedra, for modelling and cage deformation.
- **Verdict**: `skip`; no topic covers it.
- **Locators**: §1; §4.4; Table 1.

### MegaNorm: Point Normal Orientation at Super-Large Scale { #p3799902-3811139 }

- **Citation**: Zhuodong Li, Zengke Liu, Fei Hou, Xuhui Chen, Wencheng Wang, Ying He. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811139>
- **License**: CC BY 4.0. Code: <https://github.com/zd-lee/MegaNorm>.
- **What it does**: Orients scan normals with a Point Transformer v3 network plus a 0-1 program solved with Gurobi.
- **Numbers**: 50–55M points in under 10 min on 4× RTX 4090 (abstract).
- **Heliogrim**: Only relevant to a scan-to-mesh import, which is not planned.
- **Verdict**: `skip`.
- **Locators**: abstract; §6.1; Tables 2, 4, 5.

### Implicit Surface Compression with Discrete Cosine Transform and Motion Compensation { #p3811298 }

- **Citation**: Tao Jin, Shengxi Wu, Tianshu Huang, Mallesham Dasari, Srinivasan Seshan, Anthony Rowe. ACM TOG 45(4), Article 109. <https://doi.org/10.1145/3811298>
- **License**: CC BY 4.0. Encoder and decoder: <https://implicit-surface-codec.github.io/>.
- **What it does**: Codes sparse 8³ TSDF blocks with a 3D DCT that keeps the K lowest coefficients, then range-codes them per coefficient index, with per-block rigid motion compensation between frames.
- **Numbers**:
    - About 400K-face human sequences encode in 30 ms and decode in 21 ms per frame, using 6 GB, on an RTX 4090 (Table 1).
    - 35% bitrate saving on humans (abstract).
    - The authors say it is unsuitable for authored assets (§1).
- **Fit**: `runtime-with-budget`, and only for volumetric video.
- **Heliogrim**: The block-DCT brick coding could compress three kinds of SDF bricks (inference):
    - the S28 voxel overlay,
    - a global SDF for GI tracing (S20),
    - SDF data in cell packages (S40).
- **Verdict**: `watch`, until S28 has a brick format.
- **Locators**: §1; §3.1–3.6; §4.2–4.3; Table 1.

### Implicit Minimal Surfaces for Bijective Correspondences { #p3811368 }

- **Citation**: Etienne Corman, Yousuf Soliman, Robin Magnet, Mark Gillespie. ACM TOG 45(4), Article 162. <https://doi.org/10.1145/3811368>
- **License**: CC BY 4.0. Code: <https://github.com/yousufmsoliman/implicit-minimal-surfaces>.
- **What it does**: Computes bijective surface maps.
- **Numbers**: Minutes to hours per mesh pair; memory grows as |V_A|·|V_B| (§6).
- **Verdict**: `skip`.
- **Locators**: §1; §6.

## Rigid bodies, multibody and collision

### Distributed Affine Body Dynamics with Adaptive Consensus { #p3811106 }

- **Citation**: Jiafeng Liu, Wenhui Zhou, Xinming Pei, Yifan Peng, Huamin Wang, Yin Yang, Lei Lan, Weiwei Xu. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811106>
- **License**: CC BY 4.0.
- **What it does**: Runs ABD with IPC contact across GPU nodes. Space is split by planes into regions that share an overlap band. Bodies in the band are reconciled by consensus ADMM, and a PD controller moves the planes for load balance.
- **Numbers**: 44–93 s per frame on RTX 4090 nodes (Table 1). Scaling is near-linear at 2–4 workers (§6.1).
- **Fit**: `bake`.
- **Heliogrim**: The solver is of no use. The partition model can carry over to Jolt per-cell handover in S57 (relevant to [Q34.2](../decisions/questions.md), decided as kinematic proxies by default, so this applies to the bodies that stay full), since Jolt cannot share bodies across `PhysicsSystem`s:
    - an overlap band of width w = max(2·v_max·dt, smallest body AABB diagonal) (§4),
    - PD-controlled boundary moves driven by per-frame timings (§5.2).
- **Verdict**: `watch`.
- **Locators**: §1; §4; §5.1–5.2; §6; Table 1; §7.

### M-ABD: Scalable, Efficient, and Robust Multi-Affine-Body Dynamics { #p3811276 }

- **Citation**: Zhiyong He, Dewen Guo, Minghao Guo, Yili Zhao, Wojciech Matusik, Hao Su, Chenfanfu Jiang, Peter Yichen Chen, Yin Yang. ACM TOG 45(4), Article 99. <https://doi.org/10.1145/3811276>
- **License**: CC BY 4.0. Code and data: <https://minsuglly.github.io/mabd/>.
- **What it does**: Articulated affine bodies with constant pre-factorised system matrices. Joints are exact through KKT. The solver matches the topology: block-Thomas for chains, Featherstone-style ABA for trees, Schur complement for loops, block Gauss-Seidel for graphs.
- **Numbers**: One CPU thread on an AMD 9950X3D (Table 1):
    - Pulley, 1.5K links: 2 ms per step.
    - 27 ragdolls, 1.5K links: 17 ms. The §6.3 text says 33 ms; the table value was re-checked.
    - Trees with 21–29K links: 18–23 ms.
    - MuJoCo, Bullet and PhysX drift, diverge or crash on the nets and pulleys (§6.2). Jolt was not tested.
    - Contact is penalty-only (§6.4).
- **Fit**: `runtime-with-budget`.
- **Heliogrim**: S34. A candidate specialist solver for long chains, ropes, cables and many ragdolls, where sequential-impulse joints drift (inference). Single-threaded direct solves should also be deterministic for a fixed binary (inference, S59).
- **Verdict**: `spike` against Jolt constraints on a chain, rope and ragdoll scene.
- **Locators**: §1; §3–4; §5.2–5.5; §6; Table 1; §6.2–6.4; §7.

### Heterogeneous Subspace Corrections for GPU Deformable Multibody Dynamics { #p3811275 }

- **Citation**: Dewen Guo, Zhendong Wang, Minchen Li, Sheng Li, Guoping Wang, Huamin Wang, Chenfanfu Jiang, Yin Yang. ACM TOG 45(4), Article 100. <https://doi.org/10.1145/3811275>
- **License**: CC BY 4.0. Project page: <https://sites.google.com/view/multibody>.
- **What it does**: A GPU Newton-CG solver for mixed FEM and affine bodies under IPC contact.
- **Numbers**: 0.8–380 s per step on an RTX 4090 (Table 1).
- **Verdict**: `skip`; offline.
- **Locators**: §1; §5; Table 1; §6.

### Divide and Truncate: A Penetration and Inversion Free Framework for Coupled Multi-physics System { #p3811143 }

- **Citation**: Anka H. Chen, Jerry Hsu, Youssef Ayman, Miles Macklin. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811143>
- **License**: CC BY 4.0. No code URL.
- **What it does**: A post-step that works with any solver. It splits space into exclusive regions per contact pair and truncates each vertex's displacement to stay inside its region. The planar variant only cuts motion toward a surface, which avoids the damping and deadlock of isotropic trust regions. It covers cloth, soft bodies, rods, rigid bodies and animated colliders, and also prevents element inversion.
- **Numbers**: Fused into GPU VBD with OGC contact in CUDA; the GPU model is not stated in the main text.
    - 200 cloth layers, 4M vertices, more than 20M contacts: 12.6 ms per step at dt = 1/600 (Fig. 5).
    - Small scenes: 0.4–1.8 ms per step (Figs. 7–14).
    - About 10% per-iteration overhead over isotropic truncation; CCD-based truncation is about 16× slower (§5.3).
- **Fit**: `runtime-with-budget`.
- **Heliogrim**: S35 GPU cloth upgrade:
    - A hard no-penetration guarantee without CCD line search.
    - Applied after each colour of a coloured Gauss-Seidel XPBD or VBD Vulkan stage (§5.1; inference for XPBD).
    - Handles animated colliders such as bone capsules (§3.7).
    - Loses momentum when iterations are cut early (§6), which is acceptable because cloth never feeds gameplay.
- **Verdict**: `adopt-candidate` for the GPU cloth design; needs a CUDA-to-Vulkan port.
- **Locators**: §1; §3.2–3.7; §4; §5.1–5.3; Table 1; Fig. 13; §6.

### Floating-Point Robustness in Parametric Surface Continuous Collision Detection { #p3811310 }

- **Citation**: Xuwen Chen, Junyu Wang, Cheng Yu, Xingyu Ni, Meng Zhang, Bin Wang, Mengyu Chu, Baoquan Chen. ACM TOG 45(4), Article 141. <https://doi.org/10.1145/3811310>
- **License**: **NC-ND**. Code and dataset are promised but no URL is given.
- **What it does**: FP-safe CCD for Bézier patches. Its exact ground-truth benchmark works backwards: start from a prescribed contact, solve for valid configurations in rational arithmetic, and use dyadic inputs that convert to double exactly. The dataset has 24,246 cases (§5.5).
- **Fit**: `editor/audit`.
- **Heliogrim**: The solver is no use, since Jolt uses triangles and convex shapes. The test-generation method can seed a collision-query regression suite for S61 and S62 that covers Jolt `LinearCast`. The Wang et al. 2021 triangle CCD dataset (App. F.3) is a ready-made suite, not opened here.
- **Verdict**: `watch`.
- **Locators**: §1; §4; §5.1–5.5; §6; Table 1; App. F.3; §7.

### Low-Rank Koopman Deformables with Log-Linear Time Integration { #p3811273 }

- **Citation**: Yue Chang, Peter Yichen Chen, Eitan Grinspun, Maurizio M. Chiaramonte. ACM TOG 45(4), Article 153. <https://doi.org/10.1145/3811273>
- **License**: CC BY 4.0.
- **What it does**: Learns a linear time-stepping operator, so any step size costs one exponentiation of a small matrix.
- **Numbers**:
    - 2–11 ms per step on an RTX 3070 laptop (Table 2).
    - Precompute takes up to 2.93 h (Table 1).
    - No contact; no extrapolation beyond the training range.
- **Fit**: `runtime-with-budget` after a bake.
- **Heliogrim**: Cosmetic secondary motion only (S35, S25).
- **Verdict**: `watch`, until it supports contact and costs under 1 ms per instance.
- **Locators**: §1; §4; §6; Tables 1–2; final section.

### Progressing Level-of-Detail Animation for Volumetric Elastodynamics { #p3811383 }

- **Citation**: Jiayi Eris Zhang, Doug L. James, Danny M. Kaufman. ACM TOG 45(4), Article 150. <https://doi.org/10.1145/3811383>
- **License**: No CC statement; "© 2026 Copyright held by the owner/author(s). Publication rights licensed to ACM." Cite only.
- **What it does**: Coarse-to-fine consistent tet FEM previews for offline authoring.
- **Verdict**: `skip`.
- **Locators**: §1.1; §5.

### mpcGear: Multi-Point Conjugation Gear Mechanisms { #p3811089 }

- **Citation**: Ke Chen, Joshua John Shi Kai Lee, Jianmin Zheng, Ligang Liu, Peng Song. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811089>
- **License**: CC BY 4.0.
- **What it does**: Fabrication-oriented gear design.
- **Verdict**: `skip`.

## Cloth, hair, animation and inverse tools

### Efficient B-Spline Finite Elements for Cloth Simulation { #p3811278 }

- **Citation**: Yuqi Meng, Yihao Shi, Kemeng Huang, Zixuan Lu, Ning Guo, Taku Komura, Yin Yang, Minchen Li. ACM TOG 45(4), Article 102. <https://doi.org/10.1145/3811278>
- **License**: CC BY 4.0. Code: <https://simulation-intelligence.github.io/BS-Cloth/>.
- **What it does**: Quadratic B-spline cloth with IPC contact. It shows less membrane locking and less mesh dependence than linear FEM.
- **Numbers**: 1.43–2.92 s per 10 ms step on a CPU; about 2× faster than linear FEM at comparable quality (Table 1, §1).
- **Fit**: `editor/audit`. Its hanging-cloth and cloth-on-sphere locking tests are useful reference comparisons.
- **Verdict**: `watch`.
- **Locators**: §1; §5.3; §6; Table 1; §7.

### Interactive Yarn-level Knitwear with Nested Douglas-Rachford Splitting { #p3811277 }

- **Citation**: Chun Yuan, Zixuan Lu, Haoyang Shi, Dewen Guo, Huamin Wang, Chenfanfu Jiang, Zherong Pan, Kui Wu, Yin Yang. ACM TOG 45(4), Article 103. <https://doi.org/10.1145/3811277>
- **License**: CC BY 4.0.
- **What it does**: A matrix-free GPU rod solver that needs no line search.
- **Numbers**:
    - On an RTX 4090 (Table 1): 6.1 ms per step at 165K DOF; 72 ms for a 2.7M-DOF sweater.
    - XPBD rods are faster below about 45 segments; DRS wins above about 200 (§8.1).
- **Fit**: `runtime-with-budget` for small patches; `bake` otherwise.
- **Heliogrim**: The crossover matters if long rods (hair, ropes, cables) arrive.
- **Verdict**: `watch`.
- **Locators**: §7; §8; §8.1; Table 1; §9.

### Better Bending: Discrete Bending Models for Kirchhoff-Love Shells { #p3811373 }

- **Citation**: Zhen Chen, Etienne Vouga, Danny M. Kaufman. ACM TOG 45(4), Article 101. <https://doi.org/10.1145/3811373>
- **License**: CC BY 4.0. Benchmarks and all evaluated energies are in the supplemental materials; no code licence printed.
- **What it does**: Verifies more than 10 discrete bending models against analytic convergence tests, a creased-vee sharp-bend test and large dynamic scenes. Findings:
    - Dihedral "Discrete Shells" bending, DS(θ), and Crouzeix-Raviart quadratic bending do not converge and depend on the mesh.
    - The director models DKT and DCS lose bending energy once a hinge closes below 90°.
    - It proposes a new model, Bending-Active Cosserat (BAC).
- **Numbers**:
    - Hours per sequence in IPC on an M3 laptop (Table 7).
    - DS(θ) runs up to 6× faster than QB(PL) in practice (§10.4).
- **Recommendations (§12)**:
    - Rest-flat cloth: QB(int), quadratic bending with an intrinsic-Delaunay Laplacian. Its Hessian is constant, which should suit XPBD and projective dynamics (inference).
    - Curved rest shapes where accuracy is not needed: DS(θ) stays acceptable.
    - Accuracy: BAC.
- **Fit**: `editor/audit`.
- **Heliogrim**: S35. Settles the bending constraint (gap 3), and its benchmarks become golden tests for any in-house or GPU cloth. Jolt's soft-body bend constraint type was not checked here.
- **Verdict**: `adopt-candidate`, as a design reference and test source.
- **Locators**: §1.1; §5.0.1; §8–9; Tables 4–5; §10; Table 7; §12.

### Curvature Space Editing of Highly-Coiled Hair { #p3811115 }

- **Citation**: Alvin Shi, Florence Bertails-Descoubes, A.M. Darke, Theodore Kim. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811115>
- **License**: CC BY 4.0.
- **What it does**: Edits coiled grooms through super-helix fits.
- **Numbers**: Minutes to hours per groom on a CPU (Table 1).
- **Fit**: `bake`, as a DCC-side tool.
- **Verdict**: `skip`; no hair system (gap 4).
- **Locators**: §1; §6.6; Table 1; §7.1.

### LoBoFit: Flexible Garment Refitting via Local Bone Mapping Blending { #p3811125 }

- **Citation**: Meng Zhang, Yu Xin, Feiya Guo, Kaizhang Kang, Mengyu Chu, Ruizhen Hu. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811125>
- **License**: **NC-ND**. No code.
- **What it does**: Refits a garment to another avatar with the same skeleton topology. Each vertex is stored in the frames of nearby bones; bone-local and weight residuals are then optimised against penetration, detail loss and fit style.
- **Numbers**: About 1 min per 10K–30K-vertex garment on an RTX 5090 (§6.1). Some penetrations remain; no self-collision (§7).
- **Fit**: `bake`.
- **Heliogrim**: An S49/S36 import step for body variants in character customisation. Its output is ordinary skinned meshes.
- **Verdict**: `watch`; `spike` if body-variant garments become a goal. Needs an optimiser in the pipeline (gap 5).
- **Locators**: §1; §3; §5.4; §6.1; §7.

### Skinned Motion Retargeting with Spatially Adaptive Interaction Guidance { #p3811354 }

- **Citation**: Soojin Choi, Seokhyeon Hong, Chaelin Kim, Junghyun Nam, Junhyuk Jeon, Junyong Noh. ACM TOG 45(4), Article 96. <https://doi.org/10.1145/3811354>
- **License**: **NC-ND**.
- **What it does**: Learned retargeting that preserves contact between characters.
- **Numbers**: About 48 h of training; no inference timing reported (§4).
- **Limits**: Requires the same joint count and connectivity (§5).
- **Verdict**: `skip`. The S36 baseline of skeletal retargeting plus IK comes first.
- **Locators**: §1; §3; §4; §5.

### Iskra: A System for Inverse Geometry Processing { #p3811371 }

- **Citation**: Ana Dodik, Ahmed H. Mahmoud, Justin Solomon. ACM TOG 45(4), Article 112. <https://doi.org/10.1145/3811371>
- **License**: **NC-ND**. Code: <https://github.com/anadodik/iskra>, code licence not printed.
- **What it does**: Makes geometry-processing solvers differentiable in PyTorch through the adjoint method: ARAP, geodesics, mean-curvature flow and others.
- **Numbers**: Inverse ARAP is two orders of magnitude faster than Theseus (Table 1). §7.4 designs terrain heights to hit target geodesic travel distances.
- **Fit**: `bake`, for tooling.
- **Heliogrim**: An "inverse design" cook pass for S33, shaping terrain against traversal or slope constraints. Python (gap 5).
- **Verdict**: `watch`.
- **Locators**: §1; §5.2; §6; §7.1–7.4; Table 1.

### Schrödinger Bridges on Discretized Geometric Domains { #p3811314 }

- **Citation**: Leticia Mattos Da Silva, Mohammad Sina Nabizadeh, Justin Solomon. ACM TOG 45(4), Article 114. <https://doi.org/10.1145/3811314>
- **License**: CC BY 4.0.
- **What it does**: Entropic optimal-transport interpolation of distributions on meshes and grids.
- **Verdict**: `skip`; no engine consumer.
- **Locators**: §1; §7; Table 2.

## Fluids, terrain and procedural content

### Spatiotemporal FLIP for Fast Free-Surface and Two-Phase Simulation With Very Large Time Steps { #p3811289 }

- **Citation**: Bernhard Braun, Rene Winchenbach, Jan Bender, Nils Thuerey. ACM TOG 45(4), Article 76. <https://doi.org/10.1145/3811289>
- **License**: CC BY 4.0.
- **What it does**: Gives each particle a random time offset and deposits with a 4D space-time kernel. This allows CFL 10–20 without surface ripples. It is a drop-in change to FLIP, APIC and related solvers.
- **Numbers**: 62M particles take 1.86 s per step on a 32-core CPU, against 2.3 s for FLIP at CFL 16 (Table 1). Calm surfaces get noisy (§5).
- **Fit**: `bake`.
- **Heliogrim**: S31 only if it moves from PBF to FLIP or APIC.
- **Verdict**: `watch`.
- **Locators**: §3.10; §4; §4.3; Tables 1–2; §5.

### MPM Lite: Linear Kernels and Integration without Particles { #p3811294 }

- **Citation**: Xiang Feng, Yunuo Chen, Chang Yu, Hao Su, Demetri Terzopoulos, Yin Yang, Joe Masterjohn, Alejandro Castro, Chenfanfu Jiang. ACM TOG 45(4), Article 152. <https://doi.org/10.1145/3811294>
- **License**: CC BY 4.0. Code: <https://mpmlite.github.io>.
- **What it does**: MPM whose solve runs entirely on the grid, with one quadrature point per cell; particles carry state only.
- **Numbers**: 1.68–14.4 s per frame at 1.2–8M particles (Table 3).
- **Fit**: `bake`.
- **Verdict**: `watch`.
- **Locators**: §1; §6; Tables 1, 3; §7.

### Volume-Preserving LBM-MPM Coupling for Air-Water-Sand Mixtures { #p3811302 }

- **Citation**: Xiaoyu Xiao, Haoxiang Wang, Xiaokang Yang, Mathieu Desbrun, Wei Li. ACM TOG 45(4), Article 77. <https://doi.org/10.1145/3811302>
- **License**: CC BY 4.0.
- **Numbers**: 4.9–312 s per frame on a 96 GB GPU (Table 1).
- **Verdict**: `skip`; offline.
- **Locators**: §5.1–5.2; Table 1; §6.

### Mixed Material Point Methods for Stiff Elastoplasticity { #p3811345 }

- **Citation**: Gilles Daviet. ACM TOG 45(4), Article 151. <https://doi.org/10.1145/3811345>
- **License**: CC BY 4.0. Code ships in the Newton physics engine, <https://github.com/newton-physics/newton> (NVIDIA Warp). The paper prints no licence; Newton's own licence was not checked.
- **What it does**: Mixed velocity, stress and collision discretisations with compact stencils. One implicit GPU solve handles sand and snow through stiff solids, with two-way rigid coupling.
- **Numbers**:
    - Interactive sandbox, 673K particles plus 6 rigid bodies: about 20 FPS, or 30 FPS without particle rendering, on an RTX PRO 6000 Blackwell Max-Q (§6.3).
    - Sand column: 106 ms per frame (§6.2).
- **Fit**: `runtime-with-budget`, for a small bounded region.
- **Heliogrim**: A possible "bounded granular region" mode for S31: sand, snow or mud coupled to Jolt, with the deformed surface written back to S28 (inference). This is a scope addition the owner would need to approve. Warp means a full rewrite.
- **Verdict**: `spike`, on a 100–200K particle patch.
- **Locators**: §1; §6.2–6.4; Table 4; Fig. 22; §7.1.

### Stochastic geomorphological transport for terrain erosion simulation { #p3811336 }

- **Citation**: Nicholas McDonald, Guillaume Cordonnier. ACM TOG 45(4), Article 78. <https://doi.org/10.1145/3811336>
- **License**: CC BY 4.0. Code: <https://github.com/erosiv/geotransport>, code licence not printed.
- **What it does**: Grid-free Monte Carlo particle transport of water, sediment, debris and momentum. It produces meanders, braided rivers, deltas and fans without the directional artifacts of steepest-descent routing, and holds up across resolutions.
- **Numbers**:
    - On an RTX 5070 Ti, a consumer GPU: 51 ms per iteration at 1024² (Table 2).
    - 800–4000 iterations per terrain, so 41–204 s.
    - Domains of 16–64 km².
- **Fit**: `bake`.
- **Heliogrim**: S33, upgrading the plan's Mei 2007 / Jákó 2011 erosion. Needs seeded per-cell RNG and a pinned GPU implementation for the "pure function of seed" contract, plus border overlap for tiling. The water-thickness field doubles as a river mask (inference). Complemented by [multi-scale amplification](research-siggraph-2019-2023.md#p3658200), which guarantees drainage after breaching.
- **Verdict**: `adopt-candidate`; check the repository licence first.
- **Locators**: §1; §6; §7; Tables 1–2; §7.4–7.5; §8.

### Woodstock: Interactive Modeling of Fungal Wood Decay { #p3811376 }

- **Citation**: Zhanyu Yang, Nikolas A. Schwarz, Bosheng Li, Dominik L. Michels, Bedrich Benes, Sören Pirk, Wojtek Pałubicki. ACM TOG 45(4), Article 155. <https://doi.org/10.1145/3811376>
- **License**: CC BY 4.0.
- **Numbers**: 0.1–0.4 s per iteration on an RTX 3090 (App. C).
- **Verdict**: `skip`.

### Adaptive Ray Marching for Rendering Gaussian Process Implicit Surfaces { #p3799902-3811101 }

- **Citation**: Zhiqian Zhou, Dario Seyb, Shuang Zhao. SIGGRAPH Conference Papers '26. <https://doi.org/10.1145/3799902.3811101>
- **License**: CC BY 4.0.
- **Numbers**: Minutes per image on a CPU (Fig. 6).
- **Verdict**: `skip`.

### Bounding Stratified Bernoulli Impulses for Ray Marching Gaussian Process Implicit Surfaces { #p3811311 }

- **Citation**: Junjie Chen, Zhimin Fan, Ling-Qi Yan, Junqiu Zhu, Yanwen Guo, Kun Zhou, Jie Guo. ACM TOG 45(4), Article 120. <https://doi.org/10.1145/3811311>
- **License**: CC BY 4.0. Code: <https://github.com/Cchen-77/bounded-gpis>.
- **Numbers**: 41–118× over Seyb et al. at equal time, on a CPU (Fig. 14).
- **Verdict**: `skip`.

## Cross-cutting

- **Realtime is rare.** Only Divide and Truncate, M-ABD, Mixed MPM and, at a stretch, knitwear and Koopman report frame-scale costs, and all on top-tier hardware. Most useful items are cook steps or reference tests.
- **Constrained QEM.** The quad ILP, DJM and PR-Cage papers each extend QEM edge collapse with constraints. [Q18.1](../decisions/questions.md) decided to vendor meshoptimizer after a comparison, so this does not reopen the DAG simplifier. It matters only if a cook step needs a custom collapse check, such as PR-Cage's enclosure QP for collision proxies (inference).
- **References as tests.** Better Bending, the B-spline cloth locking tests and the CCD benchmark method all fit the "editor/audit" role: golden or regression tests that check realtime approximations (S61, S62).
- **CUDA and Warp only.** Every GPU solver here needs a Vulkan compute port.
- **No paid software.** [Q48.1](../decisions/questions.md) rules out licensed or paid software. MegaNorm (Gurobi) is excluded on that ground too; the quad ILP uses OR-Tools CP-SAT, which is open source.

## Follow-ups from the SIGGRAPH reviews

Consolidated on 2026-11-22 for this page and the [2022 to 2025 page](research-siggraph-2022-2025.md); rows from the [2019 to 2023 page](research-siggraph-2019-2023.md) added 2026-11-23. Nothing here is scheduled yet; each item names where it lands when it becomes a work chunk. Scope questions are in [questions](../decisions/questions.md#siggraph-review-questions).

### Should spike

These back an open decision or a planned chunk, so a measured prototype is due when that chunk starts.

| Item | Measure | Lands in | Source |
|------|---------|----------|--------|
| GPU cloth: VBD + OGC + Planar Divide and Truncate versus XPBD | ms per step and penetration count on a cape and a layered outfit; Vulkan port cost | W35.3, open decision on physics-cloth | [DAT](#p3811143), [OGC](research-siggraph-2022-2025.md#p3731205) |
| Cloth bending: quadratic (intrinsic Delaunay) versus dihedral | Better Bending's creased-vee and cylinder tests, plus the B-spline hanging and sphere locking tests, as golden tests | W35.1, S61 | [Better Bending](#p3811373), [B-spline cloth](#p3811278) |
| Erosion bake: stochastic transport | tile time on the baseline GPU, seeded determinism, border-overlap seams; repo licence first | S33 erosion pass | [geotransport](#p3811336) |
| Gas solver: Leapfrog Flow Maps | ms per step at 64³ to 128³ in ASL compute, history memory | W31.4 | [LFM](research-siggraph-2022-2025.md#p3731180), [Cirrus](research-siggraph-2022-2025.md#p3731190) |
| Cloud noise: wave noise versus Perlin-Worley | ms per 256³ volume, aliasing of the cellular modes | S21 cloud prototype | [wave noise](research-siggraph-2022-2025.md#p3730928) |
| Cooked collision proxies: PR-Cage | build time and contact jitter against convex hull and compound baselines on project assets | W34 `ShapeFactory`, S35 | [PR-Cage](#p3811300) |
| Lumen-style screen-probe gather (8×8 octahedral probes every 16 px, adaptive refinement, BRDF × last-frame guiding, probe-space filter, SH3 integration) on the visibility buffer, tracer behind an interface | ms per stage at ½ and ⅛ ray per pixel on the RTX 4070 at 1080p, against slide 102 (3.74 ms on PS5); FLIP against the path-traced Cornell and reference scenes | W20.0 comparison, then W20.1 | [Lumen final gather](research-siggraph-2019-2023.md#lumen-radiance-caching-2021) |
| Add to the planned W20.5 cascade spike: memory per km² and the bilinear-fix cost | MB per km² for cascade 0; ms and ringing error with and without the bilinear fix | W20.5 | [Sannikov](research-siggraph-2019-2023.md#radiance-cascades-sannikov), [DexRT](research-siggraph-2019-2023.md#radiance-cascades-dexrt) |
| Multiscatter DFG LUT and energy compensation on the existing `brdfLut` path | white furnace golden over a roughness sweep at f0 = 1 (pass when the sphere vanishes within a FLIP tolerance); ALU and LUT cost per pixel against today's shader | W16.1, W16.2, S26 golden | [Filament](research-siggraph-2019-2023.md#filament) |
| Froxel light lists for local lights | assignment ms for 100, 1,000 and 4,000 lights at 1080p and 4K on the baseline GPU, GPU compute against CPU rasterised assignment; lights-per-froxel histogram against a cap of 16; consumed by both the thin G-buffer resolve and the S22 forward pass | QSG.7 owner (S15), S19 | [Filament](research-siggraph-2019-2023.md#filament) |
| Specular anti-aliasing (screen-space normal variance widening roughness) | highlight shimmer on a glossy normal-mapped test under slow camera motion, per-frame FLIP variance with AA on and off; cost per pixel | W16.1 | [Filament](research-siggraph-2019-2023.md#filament) (contract only; algorithm still to source) |
| Builder fitness for the DAG split step | For meshoptimizer's meshlet builder and a METIS dual-graph partition on the same assets: boundary edges per cluster, fill of 128 triangles, then triangles reached per DAG level after group simplification with locked boundaries | W18.1 (Q18.1 comparison table) | [Nanite](research-siggraph-2019-2023.md#nanite-deep-dive) |
| SW vs HW raster crossover on the RTX 4070 | Cluster raster time by triangle edge length, mesh-shader path vs compute half-space and scanline paths, both writing 64-bit atomics | W18.5 | [Nanite](research-siggraph-2019-2023.md#nanite-deep-dive), [thesis](research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan) (start from its 2x2 px threshold; re-measure wave64 results on Ada) |
| Error-metric scale normalisation | Triangles drawn per frame across two scenes of different object scale, with and without per-group area normalisation | W18.3 | [Nanite](research-siggraph-2019-2023.md#nanite-deep-dive) |
| Erosion bake, second arm: multi-scale amplification alone and chained after geotransport (this extends the existing geotransport row) | bake time for a 10 km² terrain at 1 m (4096²) on the baseline GPU; breaching volume (Table 3 metric) after the bake; bit-identical rerun; flow-map output for S32 | W33.3 | [amplification](research-siggraph-2019-2023.md#p3658200), [geotransport](#p3811336) |
| Froxel far plane: 2 km froxels against froxels to about 150 m plus raymarch beyond | temporal stability (flicker metric on a camera path) and ms at the target view distance | W21.0 | [RDR2](research-siggraph-2019-2023.md#rdr2-atmosphere) |
| Hardware path into the 64-bit target | cost of fragment-shader 64-bit `atomicMax` versus a 2x32 attachment plus a merge pass | W18.5, Q15.3 | [thesis](research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan) |

### Optional spike

Worth a prototype only if the named condition comes true.

| Item | Condition | Source |
|------|-----------|--------|
| M-ABD chains, ropes and ragdolls versus Jolt constraints | Jolt joints drift on long chains or many ragdolls | [M-ABD](#p3811276) |
| Mixed MPM granular region (100K to 200K particles, coupled to Jolt, written back to terrain) | owner puts sand, snow or mud in scope (QSG.2) | [Mixed MPM](#p3811345) |
| LightOpt local-light reduction per tier | clustered local lighting exists and scenes have hundreds of lights | [LightOpt](#p3811072) |
| Sphere Carving bounds for CSG zones | the CPU zone prototype in [bounding volumes](../topics/actors-and-scene/bounding-volumes.md) needs a cheaper bound | [Sphere Carving](research-siggraph-2022-2025.md#sphere-carving) |
| Garment refit: Intersection-Free Garment Retargeting ahead of LoBoFit | body-variant garments become a goal (QSG.4); check Pardiso terms against Q48.1 | [IFGR](research-siggraph-2022-2025.md#p3721238-3730590), [LoBoFit](#p3811125) |
| Domain-decomposed projective dynamics on the CPU | W35.2 shows Jolt soft bodies too slow or too poor per instance | [CPU PD](research-siggraph-2022-2025.md#p3731182) |
| Distributed ABD overlap band and PD load balancing for physics handover | S57 cell handover design | [Distributed ABD](#p3811106) |
| Exact CCD test generation (rational, dyadic inputs) plus the Wang et al. 2021 triangle set | a collision regression suite is built under S61 | [FP-robust CCD](#p3811310) |
| Cloth particle spacing per LOD tier from the closed-form rule | W35.1 sets tiers | [mesh resolution](research-siggraph-2022-2025.md#p3721238-3730619) |
| Mesh repair at import | the validator (gap 5 on the 2022 to 2025 page) finds defects it cannot fix | [mesh repair](research-siggraph-2022-2025.md#p3721238-3730671) |
| SDF brick compression with block DCT | S28 has a brick format and its size is measured | [implicit surface codec](#p3811298) |
| SH Hessian error-driven probe placement | S20 keeps baked per-cell probe grids after W20.0 (Lumen and GIBS place probes at runtime, so a bake-time metric needs that consumer; [2019 to 2023](research-siggraph-2019-2023.md#lumen-radiance-caching-2021)) | [SH Hessian](research-siggraph-2022-2025.md#p3721238-3730689) |
| Texture carving at cook | a per-tier texture reduction step exists | [texture carving](research-siggraph-2022-2025.md#p3714408) |
| GIBS surfel world cache behind the screen gather | W20.0 rejects per-cell DDGI grids for the world-space layer | [GIBS](research-siggraph-2019-2023.md#gibs-surfels-2021) |
| On-surface caches | S18 keeps a fixed proxy mesh per instance and import gains a UV-island step | [OSC](research-siggraph-2019-2023.md#p3675382) |
| Screen-space radiance cascades as a low tier or near-field term | W20.0 wants a tier below the RTX 4070 baseline or a cheap emissive-only path | [Sannikov](research-siggraph-2019-2023.md#radiance-cascades-sannikov) |
| Projected-solid-angle and LTC sampling for area lights | area lights become a light type (QSG.11) | [Peters](research-siggraph-2019-2023.md#p3450626-3459672) |
| SpongeCake layers for leaves, fabric and varnished wood, with the network baked to tables | Filament cloth and diffuse transmission fail the S16 quality bar for foliage or fabric | [SpongeCake](research-siggraph-2019-2023.md#spongecake) |
| Persistent-thread hierarchy culling | After level-by-level culling is measured on the baseline GPU, and only if the forward-progress question has an answer for the target drivers | [Nanite](research-siggraph-2019-2023.md#nanite-deep-dive) |
| Displaced base mesh (DJM, not Micro-Mesh) | Only if S18 adds a displacement path | [Micro-Mesh](research-siggraph-2019-2023.md#micro-mesh-construction), [DJM](#p3811145) |
| River channel graph plus meander migration as an editor tool, carving through the S28 op log | the owner scopes river generation (QSG.19) and wants authored lowland rivers | [meandering rivers](research-siggraph-2019-2023.md#p3618350) |
| Uplift-domain stream power as the macro stage before geotransport and amplification | a project world is 100 km or more on a side | [large-scale erosion](research-siggraph-2019-2023.md#p3592787) |
| Per-tree combustion state (authoritative) with a cosmetic gas-solver plume | the owner scopes fire spread (QSG.20) | [Fire in Paradise](research-siggraph-2019-2023.md#p3450626-3459954) |
| Graph-grammar layouts for structures and caves against WFC | W33.4 needs example-driven layouts and the patent is cleared | [graph grammars](research-siggraph-2019-2023.md#p3592119) |
| Cosmetic snow and mud footprints through a per-mesh render target with POM and depth output | if a project needs snow or mud | [TLOU2](research-siggraph-2019-2023.md#tlou2-tech-art) |
| Fake-interior windows (interior mapping) | if a city or building-heavy scene enters the reference scenes | [TLOU2](research-siggraph-2019-2023.md#tlou2-tech-art) |
| Port the msc-vhr reference rasteriser to ASL as a stage 3 starting point | if the repository's licence allows reuse and W11.5 has 64-bit atomics | [thesis](research-siggraph-2019-2023.md#msc-hybrid-raster-vulkan) |

The remaining `watch` entries need nothing until a system adopts their topic.

### Research still owed

- Plan gaps without an owner: local-light culling and budget, BRDF energy compensation (Kulla and Conty, Turquin: open and verify; Filament gives a realtime reference, [2019 to 2023](research-siggraph-2019-2023.md#filament)), specular anti-aliasing and normal-map filtering (Toksvig, LEAN), mesh validation at import, a shared GPU noise library, per-tier texture reduction, cloth self-collision and layered-garment policy. Each needs a system owner and an explore chunk. Partly answered: local-light culling, energy compensation (Kulla and Conty, Turquin verified) and the specular AA algorithm in [open topics](research-open-topics.md#what-changes-for-the-plan); Toksvig and LEAN are still unread.
- From the 2019 to 2023 review: plan gaps without an owner (light units, anisotropy, specular occlusion, decals, rivers, drainage, geometry quantisation, multi-view cluster rendering and more) are listed in its [gaps](research-siggraph-2019-2023.md#gaps-in-the-plan-these-sources-expose); checks and unread predecessors in its [research still owed](research-siggraph-2019-2023.md#research-still-owed).
- Uncited source: the Weta FX unified solver named in W31.4.
- Checks: code-repository licences of every paper marked adopt-candidate or spike; Jolt's soft-body bend-constraint type and self-collision support; the GPU behind Divide and Truncate's timings (supplement); M-ABD's 17 ms (Table 1) versus 33 ms (text) ragdoll time; Sphere Carving's venue; Newton's licence (Mixed MPM code); Pardiso and the MatCLIP and MaterialPicker weight licences against Q48.1; supplements of all spike papers.
