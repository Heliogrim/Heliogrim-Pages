# Research: Animation

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/animation.md) and [work packages](../work/animation.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W36.0 (ACL build fit, Q36.1), W36.1 (design: pose buffers, node program, LOD, skinning pass, root motion, retargeting, start-offset playback and hit-window tracks), W36.2/W36.3 (blend, inertialisation, skinning, IK, morphs, crowd LOD, retargeting) and W36.4 (motion matching, Q36.3). Rulings taken as given: Q36.1 vendor ACL if it builds, Q36.2 dual quaternion per asset, Q36.3 motion matching after the first version, animation slots in the engine loop ([engine-loop exploration](../../architecture/engine-loop-exploration.md) 4.3), start-offset playback and hit windows ([agent-sync exploration](../../architecture/agent-sync-exploration.md)). ACL measurements are reused from [research-simulation](../sources/research-simulation.md) section 3 and its verification pass, not refetched. Skipped: W36.5 (blocked on S47), cloth/ragdoll order (see physics research).

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Clip compression | ACL (MIT) | ozz-animation runtime as in-house reference | | Own codec from scratch |
| Transitions | Inertialisation | Authored cross-fade | | Dual-state blended transitions as default |
| Motion matching | Classic pose-search node, after baseline (Q36.3) | Feature schema modelled on UE Pose Search | Learned MM, DeepPhase features | Neural controllers in the first version |
| IK and retargeting | Two-bone analytic, chain-based retarget with retarget pose | FABRIK for chains | Full-body IK; physics-tracking (SuperTrack) | |
| Skinning and morphs | Compute pre-skin into GPU tables; DQS flag; sparse morph deltas | Pose-space correctives | Nanite-style skinned clusters | Vertex-shader palette skinning as main path |
| Crowds and MMO scale | Budgeted animation LOD (ms budget, significance, rate); skinned instancing for far tier | Baked vertex or bone textures, shared animation streams | GPU-side blending of shared streams | Impostor-only crowds |
| Networked combat clips | Start-offset sampling, hit-window tracks as clip data | | Deterministic action timelines in replication | |

## Clip compression (Serves: W36.0, Q36.1)

- ACL: MIT, header-only C++11, game supplies allocator and assert hooks, no other dependencies (RTM as math backend); priorities are artefacts, then decompression speed, then size. CI covers VS2022/2026 on Windows and Clang 22+ on Linux; clang-cl is not listed, so W36.0 must build it.
- CMU database v2.1.0: 1,429 MB raw to 65.7 MB (21.8:1), max error 0.05 cm at 3 cm from each bone. Median `decompress_pose` on an iPad Pro, cold cache: 0.91, 2.30, 28.8 us for three clips. Mobile and Ryzen 2950X only; desktop-class numbers on the baseline CPU still need measuring.
- Decompression time is independent of playback direction, clip sample rate and playback rate, which suits start-offset sampling (seek to any time at the same cost).
- ozz-animation (MIT) is a second ready runtime: C++17, renderer-agnostic, data-oriented, offline pipeline from glTF/FBX; the landing page gives no benchmarks and does not mention compression or IK, so it only serves as an architectural reference.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [1] ACL README | 2017-, GitHub | full | Should | MIT, header-only, hooks fit engine style, ships with UE |
| [2] ACL decompression perf docs | 2.1.0, GitHub | full | Should | Measured, direction-independent decode; hardware not ours |
| [3] ozz-animation | 2015-, GitHub | abstract | Can | Alternative or reference runtime; lacks stated compression |

## Transitions and blend graph (Serves: W36.1, W36.2)

- Inertialisation: a transition is a decaying offset on the target pose, so source and target need not both be evaluated; the abstract says blended transitions effectively double evaluation cost and Gears of War 4 dropped them entirely. No ms figures on the abstract page; offset-decay maths (spring or polynomial) is in the slides, not read.
- UE Motion Matching exposes an optional inertial blend on its node, i.e. the two techniques compose in a shipping engine.
- Holden uses an inertializer for foot locking (contact entry/exit) with IK pinning, and says foot locking is hard and slight sliding often reads better than broken posing; useful as a caution for the IK chunk.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [4] Bollo, Inertialization in Gears of War | GDC 2018 | abstract | Should | Halves transition evaluation; matches Q36 default; maths unread |
| [5] Holden, Code vs Data Driven Displacement | 2021, author blog | full | Can | Author's own measured-by-eye notes on sim-bone vs animation reconciliation and foot locking |

## Motion matching and learned motion (Serves: W36.4, Q36.3)

- Classic MM: query from trajectory and pose features, weighted cost sum, search a database. UE Pose Search: schema channels (Trajectory default, Pose with foot bones), weights (example 3.0 trajectory vs 1.0 pose), cost biases, notify states to exclude clips, Brute Force or PCA+KD-tree search, sample rate trades memory against search quality. The docs state weights cannot fix data gaps (5 m/s gameplay vs 4 m/s clips): coverage is an authoring cost.
- Learned MM (Holden et al.): replaces three steps with networks; per the abstract and project page no animation data or matching metadata is held at runtime, memory stops scaling with data. The pages give no MB, ms or hardware; the body was not opened (PDF fetch 404).
- DeepPhase (periodic autoencoder phase manifold) improves motion queries over large databases; no numbers on the abstract page. Research-grade, not a shipping runtime.
- SuperTrack targets physics-simulated characters via learned policies and a world model; relevant only to physics-driven animation later.
- MMO fit: server-authoritative movement plus an interruptible database is workable (Holden: clamp displacement for predictable deviation, helps networking and collision); but per-instance search cost is higher than a state machine, so it is a hero and nearby-NPC node, not a crowd node.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [6] UE Motion Matching / Pose Search docs | UE 5.x, Epic | full | Should (design reference) | Concrete schema, bias, search-mode vocabulary for the node |
| [7] Clavet, Motion Matching (For Honor) | GDC 2016 | abstract (reused) | Should | Origin and shipped use; body unread here |
| [8] Holden et al., Learned Motion Matching | SIGGRAPH 2020 / TOG | abstract | Revisit | Memory-bound relief; trigger: database memory becomes the limit; no numbers verified |
| [9] Starke, Mason, Komura, DeepPhase | SIGGRAPH 2022 / TOG | abstract | Revisit | Better feature space; needs training pipeline we do not have |
| [10] Fussell, Bergamin, Holden, SuperTrack | SIGGRAPH Asia 2021 | abstract | Ignore (for now) | Physics-tracking policies; outside S36 scope until active ragdoll work |

## IK, retargeting and morphs (Serves: W36.1, W36.3)

- Two-bone IK is analytic and cheap; FABRIK (Aristidou and Lasenby, 2011) is the iterative chain solver; both abstract-only here (reused). Full-body IK stays unverified.
- UE IK Rig retargeting: chain mapping (start/end bone per chain, so differing joint counts work), fuzzy name matching, required pelvis for root motion, a retarget pose to reconcile A/T pose, an op stack with per-op LOD threshold and a profiler. Documented failure: rotation-axis alignment can be nonsensical on skeletons with different axes. Matches the planned `Retargeter` (bone map plus chain rules).
- Pose-space deformation (Lewis et al. 2000) drives correctives from joint angles; modern RBF variants unverified.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [11] UE IK Rig retargeting docs | UE 5.9, Epic | full | Should (design reference) | Chain plus retarget-pose model, per-op LOD |
| [12] Aristidou, Lasenby, FABRIK | 2011, Graph. Models | abstract (reused) | Can | Simple chain IK; no 2018+ replacement checked |
| [13] Lewis, Cordner, Fong, PSD | SIGGRAPH 2000 | abstract (reused) | Can | Still the standard corrective idea; successor not checked |

## Skinning (Serves: W36.1, W36.2, Q36.2)

- Dual quaternion skinning: Kavan et al. I3D 2007 present a GPU-friendly algorithm addressing LBS artefacts (abstract only; cost and bulging claims unverified). Q36.2 already rules it a per-asset flag.
- GPU Gems 3 skinned instancing: bone matrices for all frames of all animations in a texture, per-instance data via SV_InstanceID; 9,547 characters at about 34 fps, 160 instanced calls instead of 59,726, on a GeForce 8800 GTX; sample was fill-bound. Non-transferable numbers; the mechanism is the classic baseline for crowds.
- Nanite skinned meshes (UE 5.5 experimental): in forum and issue-tracker reports (pointers only), morph targets, cloth, groom and translucency lacked support, and enabling it stops LOD-driven anim node switch-off; Epic staff say the Witcher demo used them and they mattered for VSM cost. Not yet a primary-source spec.
- The planned compute pre-skin into GPU geometry tables is consistent with the visibility-buffer and VSM constraint (one geometry path); no peer-reviewed numbers for it were found, it needs an in-house spike.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [14] Kavan et al., Skinning with Dual Quaternions | I3D 2007 | abstract (reused) | Should | Ruled (Q36.2); classic still current, no successor named |
| [15] Dudash, Skinned Instancing, GPU Gems 3 ch.2 | 2007, NVIDIA | full | Can | Texture-baked palettes for far tier; DX10-era numbers |
| [16] UE 5.5 release notes and Nanite skeletal pointers | 2024-26, Epic | listed | Revisit | Trigger: Epic docs or papers describe the cluster deformation scheme |

## Crowds and MMO scale (Serves: W36.3, W36.1 LOD)

- UE Animation Budget Allocator: a fixed game-thread budget (default 1.0 ms; example 1.0 to 2.5 ms by quality), significance ranking, tick-rate throttling (default max rate 10), interpolation only when over budget (max 16 interpolated components, assumed 0.75 relative cost), reduced-work flags, hysteresis (state changes at most every 30 frames), `bNeverSkip` and `bForceInterpolate` flags. Directly maps to the engine-loop statement that nodes in the simulation subgraph are never skipped while distant animation thins first.
- Paduraru and Paduraru (Computers 2022, shipped in FIFA 22 on EA's engine): shared animation streams with a per-agent offset into a circular pose-history buffer, GPU blending of transitions in the skinning shader, time dilation to restore variety, part clusters with separate skeletons; about 65,000 stadium agents, 4 clusters each, 82-bone human, simultaneous transitions raised from about 128 to 4,096 within a 3 ms budget, about 293 MB saved. No hardware given; authors say it suits background characters only and animation LOD was future work.
- Matrix Awakens / City Sample used an AnimToTexture bake into vertex-animated static meshes for distant crowds (secondary descriptions; Epic doc fetch returned empty). A guide's per-agent figures (0.1 ms skeletal vs 0.002 ms VAT) are unsourced; treat as pointer.
- MMO consequence: server animates nothing by default (hit windows are clip data, see below); client crowd tiers are skeletal near, shared-stream or baked far.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| [17] UE Animation Budget Allocator docs | UE 5.x, Epic | full | Should (design reference) | Complete, parameterised budget and significance scheme |
| [18] Paduraru and Paduraru, skeletal animation in massive crowds | 2022, Computers (MDPI) | full | Can | Shipped scale numbers; GPU-blend shared streams; hardware unstated |
| [19] AnimToTexture / City Sample crowd pointers | 2021-, Epic | listed | Revisit | Trigger: far-tier design; needs primary Epic source |

## Networked combat clips (Serves: W36.1, W56.0)

- Per the agent-sync exploration, remote actions arrive late and clients start them time-shifted (shortened wind-up); the hit window must evaluate identically from (action id, start tick, params, start pose). Consequences for animation: sampling at arbitrary start time (ACL decode cost is seek-independent, [2]) and hit-window tracks stored with the clip or action asset, not derived from blended poses. Blending, root motion extraction and IK stay presentation and need not be deterministic.
- Holden's displacement clamp [5] is the nearest published pattern for reconciling a simulation capsule with animated data under correction.
- No peer-reviewed source on animation-driven hit windows under rollback or lock-step-on-actions was found here.

## Tension with rulings

None found. Note only: Q36.2 (DQS from the start) has no verified cost data; Q36.3 (motion matching later) is consistent with evidence that coverage and authoring dominate cost [6].

## Gaps

- ACL under clang-cl 22 untested (README lists Clang only on Linux); ACL numbers are iPad/Pixel/Ryzen 2950X, not RDNA3/Ada-era desktop CPUs.
- Learned MM and DeepPhase bodies unread (PDF 404 / ACM blocked): memory, runtime and hardware unverified; Clavet and Bollo bodies unread (GDC Vault is abstract-only).
- No primary source for Nanite skinned-mesh internals, compute pre-skin cost into visibility-buffer geometry, or full-body IK; need a spike and an Epic talk (SIGGRAPH Advances in Real-Time Rendering) to look up.
- Crowd LOD thresholds and per-agent ms for Heliogrim must be measured on the baseline RTX 4070 target; no source of matching setup.
- Retargeting beyond UE docs (research methods, 2018+) not surveyed; hit-window determinism literature not surveyed.

## Sources

1. Frechette. Animation Compression Library (README). GitHub nfrechette/acl, MIT. https://github.com/nfrechette/acl
2. Frechette. ACL decompression performance docs (2.1.0). https://github.com/nfrechette/acl/blob/develop/docs/decompression_performance.md (also cmu_performance.md, via research-simulation)
3. Blanc. ozz-animation. GitHub, MIT. https://github.com/guillaumeblanc/ozz-animation
4. Bollo. Inertialization: High-Performance Animation Transitions in Gears of War. GDC 2018. https://www.gdcvault.com/play/1025165/Inertialization-High-Performance-Animation-Transitions
5. Holden. Code vs Data Driven Displacement. 2021. https://theorangeduck.com/page/code-vs-data-driven-displacement
6. Epic Games. Motion Matching in Unreal Engine (Pose Search). https://dev.epicgames.com/documentation/en-us/unreal-engine/motion-matching-in-unreal-engine
7. Clavet. Motion Matching and The Road to Next-Gen Animation. GDC 2016 (see research-simulation).
8. Holden, Kanoun, Perepichka, Popa. Learned Motion Matching. ACM TOG 39(4), SIGGRAPH 2020. https://theorangeduck.com/page/learned-motion-matching
9. Starke, Mason, Komura. DeepPhase: Periodic Autoencoders for Learning Motion Phase Manifolds. ACM TOG 41(4), 2022. https://history.siggraph.org/learning/deepphase-periodic-autoencoders-for-learning-motion-phase-manifolds-by-starke-mason-and-komura/
10. Fussell, Bergamin, Holden. SuperTrack. ACM TOG 40(6), SIGGRAPH Asia 2021. DOI 10.1145/3478513.3480527 (PDF too large to fetch; abstract via search listing).
11. Epic Games. IK Rig Retargeting (UE 5.9). https://dev.epicgames.com/documentation/en-us/unreal-engine/ik-rig-animation-retargeting-in-unreal-engine
12. Aristidou, Lasenby. FABRIK. Graphical Models 73(5), 2011 (see research-simulation).
13. Lewis, Cordner, Fong. Pose Space Deformation. SIGGRAPH 2000 (see research-simulation).
14. Kavan, Collins, Zara, O'Sullivan. Skinning with Dual Quaternions. I3D 2007 (see research-simulation).
15. Dudash. Animated Crowd Rendering. GPU Gems 3 ch.2, 2007. https://developer.nvidia.com/gpugems/gpugems3/part-i-geometry/chapter-2-animated-crowd-rendering
16. Epic Games. Unreal Engine 5.5 Release Notes. https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-5-release-notes (listed; forum/issue pointers only)
17. Epic Games. Animation Budget Allocator. https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-budget-allocator-in-unreal-engine
18. Paduraru, Paduraru. Techniques for Skeletal-Based Animation in Massive Crowd Simulations. Computers 11(2):21, 2022. https://www.mdpi.com/2073-431X/11/2/21
19. Epic Games. AnimToTexture plugin / City Sample (doc fetch empty; descriptions secondary).
