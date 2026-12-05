# Topics

One page per topic: the target, what the engine has today (with the check date), the research behind it (with verification status) and guidance for building it in Heliogrim. Systems are the [catalog](../plan/systems.md) IDs.

| Topic | Systems | Track |
|-------|---------|-------|
| [Quality and process](quality-and-process/index.md) | S10, S26, S61 to S64 | F |
| [Diagnostics, observability, crash handling](diagnostics-and-crash/index.md) | S04, S05, S06 | A |
| [Concurrency: fibers, task graph, bridges](concurrency-fibers/index.md) | S02 | A |
| [Storage, streaming, virtual textures, world partition](storage-streaming/index.md) | S03, S08, S17, S40 | A, B, C |
| [Serialisation, reflection, VCS-friendly formats](serialization-and-reflection/index.md) | S01, S09, S41 | A, C |
| [Accel Lang: IR, pipeline kinds, variant cache, JIT](accel-lang/index.md) | S11, S12, S13, S60 | B, E |
| [Render graph v2, GPU-driven rendering, large world](render-graph-gpu-driven/index.md) | S07, S14, S15 | B |
| [Materials, transparency, post-processing](materials-post/index.md) | S16, S22, S23 | B |
| [Micropolygon geometry](micropolygon/index.md) | S18 | B |
| [Shadows and global illumination](shadows-gi/index.md) | S19, S20 | B |
| [Volumetric sky, clouds, fog, weather](volumetrics-weather/index.md) | S21, S32 | B, C |
| [Particles and foliage](particles-foliage/index.md) | S24, S25 | B |
| [Terrain: tiles, multi-level, deformation, bounded effects](terrain/index.md) | S27, S28, S29 | C |
| [Ocean and fluids](ocean-fluids/index.md) | S30, S31 | C |
| [Procedural generation](procedural-generation/index.md) | S33 | C |
| [Physics and cloth](physics-cloth/index.md) | S34, S35 | C |
| [Animation](animation/index.md) | S36 | C |
| [Navigation](navigation/index.md) | S37 | C |
| [Audio](audio/index.md) | S38 | C |
| [Input](input/index.md) | S39 | C |
| [Vector UI and uikit](vector-ui-uikit/index.md) | S42, S43 | D |
| [Editor workflows: picking, actions, search, automation](editor-workflows/index.md) | S44, S45, S46, S54 | D |
| [Visual scripting and hot reload](visual-scripting-hmr/index.md) | S47, S48 | D |
| [DCC live link, plugins, VCS](dcc-plugins-vcs/index.md) | S49, S50, S51 | D |
| [Localisation](localization/index.md) | S52 | D |
| [Build system, packaging, headless roles](build-and-deploy/index.md) | S53, S58 | D, E |
| [Networking, replication, MMO mesh, replay](networking-mmo/index.md) | S55 to S57, S59 | E |

Every page follows the same shape: Target, Current state, Research summary, Guidance, Done when, Open decisions.

Each topic is a folder: `index.md` (the shape above, after a Pages table), `research.md` (evidence with verdicts), `work.md` (work packages), and its explorations, designs and reviews.

Opened 2026-12-05, without research or work pages yet: [Actors and scene](actors-and-scene/index.md) (S65), [Engine loop and frame](engine-loop/index.md) (S66), [Editor UI design](editor-ui/index.md) (S67).
