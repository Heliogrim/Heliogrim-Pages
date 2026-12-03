# Research: Procedural Generation

**Status**: <span class="hg-status summary">research</span>. Evidence base for [topic](../topics/procedural-generation.md) and [work packages](../work/procedural-generation.md). Gathered 2026-12-01. Not a design and not a decision; verdicts are inputs for exploration and design chunks.

## Scope

Serves W33.1 (contract, seeds, `PointSet`, cache, scatter contract, authoritative split), W33.2 (noise and scatter), W33.3 (erosion bake), W33.4 (roads, rivers, structures), W33.5 (graph authoring). Q33.1 is ruled (classify the state, not the generator) and Q33.2 is ruled (wait for the S47 compiler); neither is re-researched. Erosion, hydrology and graph-grammar papers are already read in full in the existing source reports and are linked, not refetched. The editor PCG tool mockup (editor-tools-exploration section 5) only constrains authoring UX (stat strips, per-cell cache state, hand-edit override layer) and is not evidence.

Fetch note: PDFs of Bridson 2007, Chen 2008 and Jarzynski and Olano 2020 returned unreadable binary or empty pages through the fetch tool; they are marked `listed`. Unreal PCG documentation pages returned only a landing page or empty text.

## Verdicts at a glance

| Area | Should | Can | Revisit | Ignore |
|---|---|---|---|---|
| Seeds and hashing | Integer-hash cell seed (`hash(world, cell, feature)`); XXH3 or splitmix-class mixer | PCG-family hash for per-point randomness | Pinned in-tree `sin`/`exp` for authoritative float paths | One sequential RNG across cells; `std::` distributions and `<random>` engines in authoritative paths |
| Determinism model | Integer or fixed-order float code, one compiler, same flags, same ISA for authoritative generators | Byte-compare via content hash as a CI gate | Cross-architecture (ARM) parity at Linux/ARM milestone | Assuming libm results match across machines |
| Noise | Hand-rolled gradient/value noise on integer hash; FastNoiseLite as reference | FastNoiseLite code (MIT) vendored | FastNoise2 (SIMD) for bulk baking | Wave noise as day-one library (see SIGGRAPH 2025 note) |
| Point data and scatter | Typed point set with attributes; per-cell scatter with border-halo dependency | Poisson-disk (Bridson) with halo, dart throwing on grid | GPU-side placement (Horizon) for cosmetic only | Global sequential Poisson over the world |
| Cell-boundary seams | Halo (neighbour cells read-only) for scatter, roads, erosion | Layered shifted blocks (model synthesis) for WFC-style layout | Hierarchical generation grids (UE style) | Lazy order-dependent chunk growth |
| Erosion bake | One whole-terrain pass to 8192 squared; geotransport and multi-scale amplification spiked alone and chained; Priority-Flood+ after | Stream-power (MIT code) at coarse scale | Iskra inverse design; uplift-domain for continental worlds | Mei 2007 GPU hydraulic as default (superseded by the above) |
| Rivers and roads | Rivers from drainage threshold after pit fill; roads from tensor fields or authored splines | Genevaux 2013 rivers-first for authored layouts | Meandering-rivers channel graph | City-scale Parish/Mueller L-system roads |
| Structures and layout | Authored module sets plus constraint placement (rule/shape grammar) | WFC (simple tiled) for dungeons, caves, interiors; MarkovJunior ideas | Graph grammars (patent pending) | Learned PCGML for authoritative layouts |
| Vegetation and ecosystems | Rule-based biome masks plus scatter | Makowski 2019 ecosystem simulation as offline bake | L-systems / space colonisation for hero trees | Runtime plant growth simulation |
| Cache and versioning | Content-hash key with generator version; per-cell outputs | Layered cache (inputs, output) with dependency edges | Distributed cache between server and worker role | Timestamp-based invalidation |
| Authoring graph | Wait for S47 (ruled); typed point graph shape per UE PCG and Horizon | Interpreted editor preview of the compiled graph | GPU graph evaluation | Embedding a third-party PCG runtime |

## Seeds, hashing, determinism  (Serves: W33.1, W33.2; Q33.1)

- Per-cell seeds from an integer hash of world seed, cell coordinates and feature ID remove all ordering dependence. Order-dependent growth is the documented failure mode of lazy chunked WFC: the same seed gives different results depending on visit order ([Boris the Brave](https://www.boristhebrave.com/2021/11/08/infinite-modifying-in-blocks/)).
- Jarzynski and Olano benchmark integer hashes (PCG variants, xxhash32, Murmur and others) for GPU rendering quality and cost; the body could not be opened here, so only the title is evidence (`listed`). It is the standard citation for choosing a hash for per-point randomness.
- xxHash: BSD-2-Clause library, output guaranteed identical on all platforms including big-endian, and stable across releases once an algorithm is finalised; XXH3 about 31 GB/s on SSE2 and about 59 GB/s on AVX2 on an i7-9700K (bulk data; not a per-point-hash figure). Not cryptographic.
- PCG (O'Neill, HMC tech report 2014): permuted LCG, strong statistical headroom against TestU01 per the author. Not for prediction resistance, which matters little here. Reference implementation licence not confirmed on the page (the C++ reference is Apache-2.0 per the project; verify before vendoring).
- Float determinism (Fiedler, author's own shipped-game account): achievable on one binary, one compiler, one architecture with FPU modes fixed (Supreme Commander, Demigod shipped lockstep without AMD/Intel divergence), very hard across compilers or architectures. Transcendentals (`sin`, `cos`) are explicitly not bit-reproducible; compiler contraction (FMA) and re-association must be controlled. This supports the topic's rule: integer hashes for randomness, pinned `sin`/`exp` for authoritative paths.
- Heliogrim implication: server and client builds share one clang-cl toolchain, so same-binary-family determinism is realistic; an ARM or Linux/GCC client breaks it. Define "authoritative" outputs as integer or quantised before leaving the generator (heights as fixed-point deltas, placements on an integer grid) so float drift is cut at the boundary.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Fiedler, Floating Point Determinism [1] | 2010, Gaffer On Games | full | Should | Author's shipped evidence; states exactly what is and is not achievable |
| xxHash [2] | maintained, BSD-2 | abstract (README) | Should | Platform-identical, versioned-stable output; fits cell/feature hashing |
| O'Neill, PCG [3] | 2014, HMC-CS-2014-0905 | abstract | Can | Good per-point generator; splitmix-class mixer is an equal choice |
| Jarzynski, Olano, Hash Functions for GPU Rendering [4] | 2020, JCGT 9(3) | listed | Can | Standard hash comparison; body unread, read before choosing the final hash |

## Noise and base fields  (Serves: W33.2)

- FastNoiseLite (MIT) supplies OpenSimplex2, Perlin, value, cellular, domain warp and fractals in C++ with no platform-specific code; on an i7-7820X at 4.9 GHz, clang-cl /O2: 3D Perlin 47.9 M points/s, OpenSimplex 36.8 M, cellular 12.5 M; 2D Perlin 92.8 M. The page does not promise cross-platform bit-identical float output; test before relying on it for authoritative fields.
- FastNoise2 (SIMD) is far faster (2D value 776 M points/s on the same bench) and is the README's recommendation for bulk work; relevant for the baking worker, not for authoritative determinism, because SIMD width selection changes the code path.
- Wave noise ([SIGGRAPH 2025 note](../sources/research-siggraph-2022-2025.md#p3730928)) stays a candidate for a shared GPU noise library but is not needed for W33.2.
- Gradient noise over an integer lattice hash is deterministic if the interpolation is plain `+ - *` arithmetic with fixed evaluation order; this is the cheap route and matches the topic's Math guidance.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| FastNoiseLite [5] | maintained, MIT | abstract (README) | Can | Vendorable reference; verify bit-identity on our two builds |
| FastNoise2 [5] | maintained | listed | Revisit | Bake-time throughput only; trigger: noise cost visible in W33.3 profile |
| Wave noise | SIGGRAPH 2025, linked | see link | Revisit | Shared GPU noise library question belongs to S21/S16 |

## Point data, scatter and cell seams  (Serves: W33.1, W33.2)

- Guerrilla's Horizon Zero Dawn placement (van Muijden, GDC 2017) is the shipped reference for graph-driven, artist-ruled placement that fills the world around the player, with sounds, effects, wildlife and gameplay elements derived from the same rules. Only the abstract was readable (no numbers, no determinism discussion); it supports the shape (rule graph, derived instances) rather than any measured claim. It ran on the GPU, so it fits cosmetic classes under Q33.1, not authoritative ones.
- Unreal PCG, per the topic page and the editor exploration, uses typed point data with attributes and hierarchical generation grids tied to world partition; the official documentation pages could not be read for details (`listed`), so grid and determinism semantics remain unverified.
- Fast Poisson-disk sampling (Bridson, SIGGRAPH 2007 sketch) is a background-grid dart-throwing method with linear time; chunk determinism needs a halo: generate the cell plus the neighbour band with the neighbours' own seeds and reject conflicts in a fixed order. This is an inference from the algorithm's structure, not a finding in the source (PDF unreadable).
- Far Cry 5 (Carrier, GDC 2018) is a shipped case for 100 km squared of procedurally filled terrain with tech-artist-owned tools, fine local overrides and many iterations; abstract only, no determinism information. Relevant to the hand-edit override layer in the editor mockup.
- Model synthesis "modifying in blocks" with layered shifted grids gives deterministic, lazy, constant-time chunk generation (each final block depends on 12 earlier blocks) at about 4 times the work and a block-size limit on pattern scale ([Boris the Brave](https://www.boristhebrave.com/2021/11/08/infinite-modifying-in-blocks/), updated 2025). The same layered-dependency idea generalises to scatter and roads: make dependency radius explicit and finite.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| van Muijden, GPU-Based Procedural Placement in HZD [6] | 2017, GDC | abstract | Can | Shape of rule graph and derived instances; GPU-only suits cosmetic classes |
| Carrier, Procedural World Generation of Far Cry 5 [7] | 2018, GDC | abstract | Can | Shipped scale proof and workflow (overrides, iteration); no determinism content |
| UE PCG documentation [8] | maintained | listed | Revisit | Re-read hierarchical generation and seed semantics before W33.1 |
| Bridson, Fast Poisson Disk Sampling [9] | 2007, SIGGRAPH sketch | listed | Can | Classic; still the baseline, needs a halo to be seam-free |
| Boris the Brave, Infinite modifying in blocks [10] | 2021 (upd. 2025), author blog | full | Can | Explicit deterministic chunk dependency scheme; author blog, not peer-reviewed: the primary is Merrell's model synthesis (Merrell, Manocha, I3D 2007; PhD thesis 2009), not opened here, so held below Should |

## Erosion bake and hydrology  (Serves: W33.3; QSG.19)

Closed by existing reads; one line each.

- [Geotransport](../sources/research-siggraph-2026.md#p3811336) (McDonald, Cordonnier, TOG 45(4) 78, CC BY 4.0, open source): 1024 squared in 41 to 204 s on RTX 5070 Ti, momentum, resolution-invariant. Should as spike input.
- [Multi-scale amplification](../sources/research-siggraph-2019-2023.md#p3658200) (TOG 43(4), 2024): up to 8192 squared, under 11 ms per erosion step, breaching guarantees drainage. Should as spike input; code licence unchecked ([licences](../sources/research-siggraph-2019-2023.md)).
- [Uplift-domain stream power](../sources/research-siggraph-2019-2023.md#p3592787): Revisit for continental worlds (80 to 600 m cells). Code H-Schott/StreamPowerErosion is MIT (README read this session).
- Priority-Flood (Barnes, Lehman, Mulla, Computers and Geosciences 62, 2014; arXiv 1511.04463): O(n) integer, O(n lg n) float, under 100 lines of C++, also labels watersheds and flow directions. Should as the post-bake pit-fill; reimplement (RichDEM is GPL-3, see [terrain hydrology](../sources/research-open-topics.md#terrain-hydrology)).
- [Procedural Riverscapes](../sources/research-open-topics.md#terrain-hydrology) (Peytavie 2019): rivers from drainage threshold; Should for W33.4. Genevaux 2013 (rivers first, terrain follows): Can if authored river layouts are wanted.
- Mei 2007 GPU hydraulic erosion (listed in the topic page, not reopened): superseded by the above for a bake; Ignore as default.
- Determinism note: erosion is float-heavy and GPU-based, so by the Fiedler account it is not bit-reproducible across machines. It is safe only because it is baked once in the worker role and shipped as data; this matches the topic's design and means erosion output never needs to be regenerated on clients.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Barnes et al., Priority-Flood [11] | 2014, Comput. Geosci. | abstract | Should | Cheap, guarantees drainage; reimplementable |
| Geotransport, amplification, rivers, uplift, graph grammars | see links | full (existing) | see above | Already read; not repeated |
| Schott et al. StreamPowerErosion code [12] | 2023, MIT | abstract (README) | Revisit | Permissive reference; only for continental scale |

## Roads, structures and layout  (Serves: W33.4)

- Chen et al. 2008 (tensor-field street modelling, SIGGRAPH) is the standard road method: user-editable tensor fields traced into street graphs. PDF unreadable here (`listed`); it is 2008 and still the basis of later urban tools. Fit: an editable field gives deterministic output when seeded from integer inputs and traced in a fixed order.
- Wave function collapse (Gumin, README read): overlapping and simple tiled models, minimal-entropy observation, AC-4 propagation, no backtracking in the reference code; contradictions are possible and deciding feasibility is NP-hard. Shipped in Bad North, Caves of Qud, Townscaper and Matrix Awakens per the README. Fit: well-bounded layouts (dungeons, interiors, small settlements). Large worlds need block-wise modification and backtracking. Licence not shown on the page; MIT per the project (verify before vendoring; a port is trivial to write).
- Karth and Smith (FDG 2017) frame WFC as constraint solving and study backtracking and heuristics; ACM returned 403 (`listed`).
- [Graph grammars](../sources/research-siggraph-2019-2023.md#p3592119): patent pending, so Revisit with a legal check; not for vendoring.
- Learned PCG (Summerville et al. 2018 survey, arXiv 1702.00539): covers functional content generation by ML (LSTMs, autoencoders, Markov models, n-grams); open problems include small datasets and tuning. Ignore for authoritative layouts: non-deterministic across hardware and hard to version-pin.
- Rule or shape grammars and Parish and Mueller 2001 city L-systems: classic, still the vocabulary for settlements. Parish 2001 is old; prefer tensor fields (2008) for roads and authored modules for buildings.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Chen et al., Interactive Procedural Street Modeling [13] | 2008, SIGGRAPH | listed | Can | Editable, seedable road fields; read before W33.4 |
| Gumin, WaveFunctionCollapse [14] | 2016, github | abstract (README) | Can | Bounded layouts; add block-wise chunking and backtracking |
| Karth, Smith, WFC is constraint solving in the wild [15] | 2017, FDG | listed | Can | Backtracking and heuristics; body unread |
| Summerville et al., PCGML survey [16] | 2018, IEEE Trans. Games | abstract | Ignore | ML outputs unsuitable for authoritative layouts |

## Vegetation and ecosystems  (Serves: W33.2, W33.4; consumer S25)

- Makowski et al. 2019 (Synthetic Silviculture, TOG 38(4)): multi-scale ecosystem simulation. The landing page was blocked by bot protection, so no method detail verified (`listed`); the existing reports mention it as an uncited predecessor ([siggraph 2019-2023](../sources/research-siggraph-2019-2023.md)). Offline bake only; a population simulation is not a pure function of cell seed unless run once and stored.
- Rule-based biome masks (slope, height, moisture from drainage) plus scatter are the practical shipped answer (Horizon, Far Cry 5 as above) and give S25 its instances. Hand overrides stay stored, generated instances stay derived, as the topic page and Q33.1 already require.
- Hero trees via L-systems or space colonisation (topic page lists Prusinkiewicz 1990, Runions 2007): old classics; the modern pipeline shape is offline asset generation, not runtime growth. Revisit only if S25 asks for generated tree assets.

| Source | Year, venue | Evidence | Verdict | Why |
|---|---|---|---|---|
| Makowski et al., Synthetic Silviculture [17] | 2019, TOG 38(4) | listed | Revisit | Offline ecosystem bake; trigger: biome density rules feel flat |
| Horizon, Far Cry 5 (above) | 2017/2018, GDC | abstract | Can | Rule-graph biome scatter is the shipped norm |

## Cache, versioning and scheduling  (Serves: W33.1)

- No peer-reviewed source covers content-hashed generator caches; the pattern is engineering practice (content-addressed build caches). Treat the topic's design (key = hash of inputs plus generator version) as an engineering choice with no external validation to cite. Mark Gap.
- Order-independent dependency (layered blocks above) is what makes caching per cell sound: if a cell's output depends only on its finite halo, a cache key over halo inputs is complete.
- Q33.1 consequence for cache layering (inference): authoritative outputs are keyed and stored with the world state; cosmetic ones may be regenerated freely and may be keyed by authoritative inputs plus a local version, so a cosmetic version bump never invalidates authoritative data.

## Tension with rulings

None found. Evidence supports Q33.1 (classify the state): the lazy-chunk WFC non-determinism and the float-determinism limits both argue for keeping authoritative generation to integer-exact, order-independent code and for treating visual layers as local. Q33.2 (wait for S47) is not contradicted; Horizon and UE show the graph shape but neither evidence base requires an early interpreter.

## Gaps

- Body unread: Jarzynski and Olano 2020, Bridson 2007, Chen 2008, Karth and Smith 2017, Makowski 2019, van Muijden 2017 slides; the first three decide hash choice, seam handling and roads.
- UE PCG semantics (hierarchical grids, seeds, determinism, GPU nodes) unverified; the documentation pages returned no content. Read Epic's PCG development guides before W33.1.
- Measure on our toolchain: FastNoiseLite and any float generator for bit-identity across two machines (Done-when test), hash throughput, and cell-regeneration latency versus streaming speed.
- Chained erosion (geotransport then amplification) spike, and code licence of the multi-scale amplification repository.
- Licences to confirm before vendoring: PCG C++ reference, Gumin WFC.

## Sources

1. Fiedler, G. Floating Point Determinism. Gaffer On Games, 2010. https://gafferongames.com/post/floating_point_determinism/
2. Collet, Y. xxHash. https://github.com/Cyan4973/xxHash (BSD-2-Clause library; xxhsum tool GPLv2, do not use)
3. O'Neill, M. PCG: A Family of Simple Fast Space-Efficient Statistically Good Algorithms for Random Number Generation. HMC-CS-2014-0905, 2014. https://www.pcg-random.org/paper.html
4. Jarzynski, M., Olano, M. Hash Functions for GPU Rendering. JCGT 9(3), 2020. https://jcgt.org/published/0009/03/02/
5. Auburn. FastNoiseLite / FastNoise2. https://github.com/Auburn/FastNoiseLite (MIT)
6. van Muijden, J. GPU-Based Procedural Placement in Horizon Zero Dawn. GDC, 2017. https://www.guerrilla-games.com/read/gpu-based-procedural-placement-in-horizon-zero-dawn
7. Carrier, E. Procedural World Generation of Far Cry 5. GDC, 2018. https://www.gdcvault.com/play/1025557/Procedural-World-Generation-of-Far
8. Epic Games. Procedural Content Generation Framework in Unreal Engine (documentation). https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-in-unreal-engine
9. Bridson, R. Fast Poisson Disk Sampling in Arbitrary Dimensions. SIGGRAPH sketches, 2007. https://www.cs.ubc.ca/~rbridson/docs/bridson-siggraph07-poissondisk.pdf
10. Boris the Brave. Infinite Modifying in Blocks. 2021, updated 2025. https://www.boristhebrave.com/2021/11/08/infinite-modifying-in-blocks/
11. Barnes, R., Lehman, C., Mulla, D. Priority-Flood. Computers and Geosciences 62, 2014. https://arxiv.org/abs/1511.04463
12. Schott, H. et al. Large-scale terrain authoring through interactive erosion simulation. TOG, 2023; code https://github.com/H-Schott/StreamPowerErosion (MIT)
13. Chen, G. et al. Interactive Procedural Street Modeling. SIGGRAPH, 2008. https://www.sci.utah.edu/~chengu/street_sig08/street_sig08.pdf
14. Gumin, M. WaveFunctionCollapse. 2016. https://github.com/mxgmn/WaveFunctionCollapse
15. Karth, I., Smith, A. WaveFunctionCollapse is Constraint Solving in the Wild. FDG, 2017. https://dl.acm.org/doi/10.1145/3105762.3105792
16. Summerville, A. et al. Procedural Content Generation via Machine Learning (PCGML). IEEE Trans. Games, 2018. https://arxiv.org/abs/1702.00539
17. Makowski, M. et al. Synthetic Silviculture: Multi-scale Modeling of Plant Ecosystems. TOG 38(4), SIGGRAPH 2019. https://hal.science/hal-02156084
18. McKendrick, I. Continuous World Generation in No Man's Sky. GDC, 2017. https://www.gdcvault.com/play/1024265/Continuous-World-Generation-in-No (abstract read; voxel generation and polygonisation pipeline, no determinism content; Can as a streaming-generation reference, not evidence for seeds)
19. Already-read reports: [siggraph 2026](../sources/research-siggraph-2026.md), [siggraph 2019-2023](../sources/research-siggraph-2019-2023.md), [open topics (terrain hydrology)](../sources/research-open-topics.md#terrain-hydrology), [world section 7](../sources/research-world.md).
