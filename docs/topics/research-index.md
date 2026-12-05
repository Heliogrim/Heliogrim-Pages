# Research

**Status**: <span class="hg-status summary">research</span>. One evidence page per battle-plan topic, gathered 2026-12-01 by research agents under the [research standard](../sources/index.md): primary sources opened where possible, each marked `full`, `abstract` or `listed`. Not a design and not a decision.

Every page classifies techniques, libraries and papers for Heliogrim:

| Verdict | Meaning |
|---|---|
| **Should** | Strong evidence (shipped or peer-reviewed, measured) that fits the constraints; default input for the design discussion |
| **Can** | Credible and fitting, but a real alternative exists; an option to weigh |
| **Revisit** | Promising but immature, unverified, hardware-gated or later-milestone; the page names the trigger |
| **Ignore** | Superseded, wrong constraints (licence, platform, hardware, managed runtime) or weak evidence |

Owner rulings on the work pages win over any verdict; conflicts are listed under *Tension with rulings* on each page, never flipped. Each page ends with *Gaps*: what still needs a spike, a measurement or a source that could not be opened.

| Topic | Systems | Sources |
|---|---|---|
| [Quality and process](quality-and-process/research.md) | S10, S26, S61 to S64 | 25 |
| [Diagnostics, observability, crash handling](diagnostics-and-crash/research.md) | S04, S05, S06 | 20 |
| [Concurrency: fibers, task graph, bridges](concurrency-fibers/research.md) | S02 | 20 |
| [Storage, streaming, virtual textures, world partition](storage-streaming/research.md) | S03, S08, S17, S40 | 22 |
| [Serialisation, reflection, VCS-friendly formats](serialization-and-reflection/research.md) | S01, S09, S41 | 26 |
| [Accel Lang: IR, pipeline kinds, variant cache, JIT](accel-lang/research.md) | S11, S12, S13, S60 | 19 |
| [Render graph v2, GPU-driven rendering, large world](render-graph-gpu-driven/research.md) | S07, S14, S15 | 19 |
| [Materials, transparency, post-processing](materials-post/research.md) | S16, S22, S23 | 24 |
| [Micropolygon geometry](micropolygon/research.md) | S18 | 25 |
| [Shadows and global illumination](shadows-gi/research.md) | S19, S20 | 34 |
| [Volumetric sky, clouds, fog, weather](volumetrics-weather/research.md) | S21, S32 | 21 |
| [Particles and foliage](particles-foliage/research.md) | S24, S25 | 23 |
| [Terrain: tiles, multi-level, deformation, bounded effects](terrain/research.md) | S27, S28, S29 | 24 |
| [Ocean and fluids](ocean-fluids/research.md) | S30, S31 | 30 |
| [Procedural generation](procedural-generation/research.md) | S33 | 19 |
| [Physics and cloth](physics-cloth/research.md) | S34, S35 | 23 |
| [Animation](animation/research.md) | S36 | 19 |
| [Navigation](navigation/research.md) | S37 | 20 |
| [Audio](audio/research.md) | S38 | 26 |
| [Input](input/research.md) | S39 | 15 |
| [Vector UI and uikit](vector-ui-uikit/research.md) | S42, S43 | 26 |
| [Editor workflows: picking, actions, search, automation](editor-workflows/research.md) | S44, S45, S46, S54 | 27 |
| [Visual scripting and hot reload](visual-scripting-hmr/research.md) | S47, S48 | 20 |
| [DCC live link, plugins, VCS](dcc-plugins-vcs/research.md) | S49, S50, S51 | 22 |
| [Localisation](localization/research.md) | S52 | 16 |
| [Build system, packaging, headless roles](build-and-deploy/research.md) | S53, S58 | 25 |
| [Networking, replication, MMO mesh, replay](networking-mmo/research.md) | S55 to S57, S59 | 26 |

The earlier raw reports stay under [Sources](../sources/index.md); the research pages link into them instead of repeating them.
