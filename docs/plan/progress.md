# Progress Board

**Status**: <span class="hg-status summary">generated</span> from the [systems catalog](systems.md), the [roadmap](roadmap.md) and the chunk headings on the [work pages](work-packages.md). Do not edit by hand; run `python -I tools/gen_progress.py` (CI runs it before every build). A chunk counts as its heading says, except that an `after` chunk whose listed chunks are all done counts as ready.

Legend per chunk, in page order (hover a dot for its id): <span class="hg-chunk done" title="done"></span> done · <span class="hg-chunk flight" title="in flight"></span> in progress or in review · <span class="hg-chunk ready" title="ready"></span> ready · <span class="hg-chunk blocked" title="blocked"></span> blocked (after or needs) · <span class="hg-chunk deferred" title="deferred"></span> deferred. **Landed** counts execute chunks whose code is on `master`.

## Milestones

| Milestone | Systems | Chunks done | | In flight | Ready | Landed on `master` |
|---|---|---|---|---|---|---|
| [M1 Trustworthy core](#m1) | 13 | 24 / 73 | `▰▰▰▱▱▱▱▱▱▱` | 20 | 4 | 14 |
| [M2 Render and world core](#m2) | 14 | 10 / 44 | `▰▰▱▱▱▱▱▱▱▱` | 7 | 3 | 4 |
| [M3 A beautiful world](#m3) | 17 | 6 / 81 | `▰▱▱▱▱▱▱▱▱▱` | 1 | 10 | 1 |
| [M4 Living world and tools](#m4) | 16 | 1 / 68 | `▱▱▱▱▱▱▱▱▱▱` | 0 | 6 | 0 |
| [M5 Connected](#m5) | 2 | 1 / 8 | `▰▱▱▱▱▱▱▱▱▱` | 0 | 1 | 0 |
| [M6 Single shard](#m6) | 2 | 0 / 4 | `▱▱▱▱▱▱▱▱▱▱` | 0 | 0 | 0 |

## M1

Trustworthy core. Done when: see the [roadmap](roadmap.md#m1-trustworthy-core).

| System | Track | Done | | Explore | Design | Execute | Landed | Now |
|---|---|---|---|---|---|---|---|---|
| S01 Serialisation versions | A | 1 / 7 | `▰▱▱▱▱▱` | <span class="hg-chunk blocked" title="W01.3 blocked"></span> | <span class="hg-chunk done" title="W01.1 done"></span><span class="hg-chunk flight" title="W01.7 in flight"></span><span class="hg-chunk flight" title="W01.4 in flight"></span> | <span class="hg-chunk flight" title="W01.2 in flight"></span><span class="hg-chunk blocked" title="W01.6 blocked"></span><span class="hg-chunk blocked" title="W01.5 blocked"></span> | – | in flight: [W01.2](../topics/serialization-and-reflection/work.md), [W01.7](../topics/serialization-and-reflection/work.md), [W01.4](../topics/serialization-and-reflection/work.md) |
| S02 Scheduler v2 | A | 10 / 21 | `▰▰▰▱▱▱` | <span class="hg-chunk ready" title="W02.0 ready"></span><span class="hg-chunk blocked" title="W02.7 blocked"></span><span class="hg-chunk flight" title="W02.9 in flight"></span><span class="hg-chunk done" title="W02.13 done"></span> | <span class="hg-chunk done" title="W02.1 done"></span><span class="hg-chunk done" title="W02.4 done"></span><span class="hg-chunk deferred" title="W02.6 deferred"></span><span class="hg-chunk blocked" title="W02.18 blocked"></span><span class="hg-chunk blocked" title="W02.20 blocked"></span> | <span class="hg-chunk done" title="W02.2 done"></span><span class="hg-chunk done" title="W02.3 done"></span><span class="hg-chunk done" title="W02.5 done"></span><span class="hg-chunk done" title="W02.8 done"></span><span class="hg-chunk done" title="W02.10 done"></span><span class="hg-chunk flight" title="W02.11 in flight"></span><span class="hg-chunk blocked" title="W02.12 blocked"></span><span class="hg-chunk done" title="W02.14 done"></span><span class="hg-chunk flight" title="W02.17 in flight"></span><span class="hg-chunk done" title="W02.15 done"></span><span class="hg-chunk ready" title="W02.16 ready"></span><span class="hg-chunk flight" title="W02.19 in flight"></span> | 6 | in flight: [W02.9](../topics/concurrency-fibers/work.md), [W02.11](../topics/concurrency-fibers/work.md), [W02.17](../topics/concurrency-fibers/work.md) … |
| S03 Async storage | A | 6 / 14 | `▰▰▰▱▱▱` | <span class="hg-chunk done" title="W03.5 done"></span> | <span class="hg-chunk done" title="W03.1 done"></span><span class="hg-chunk done" title="W03.3 done"></span><span class="hg-chunk flight" title="W03.7 in flight"></span><span class="hg-chunk blocked" title="W03.8 blocked"></span> | <span class="hg-chunk done" title="W03.2 done"></span><span class="hg-chunk done" title="W03.4 done"></span><span class="hg-chunk flight" title="W03.6 in flight"></span><span class="hg-chunk done" title="W03.9 done"></span><span class="hg-chunk blocked" title="W03.10 blocked"></span><span class="hg-chunk blocked" title="W03.11 blocked"></span><span class="hg-chunk blocked" title="W03.12 blocked"></span><span class="hg-chunk flight" title="W03.13 in flight"></span><span class="hg-chunk ready" title="W03.14 ready"></span> | 3 | in flight: [W03.6](../topics/storage-streaming/work.md), [W03.7](../topics/storage-streaming/work.md), [W03.13](../topics/storage-streaming/work.md) |
| S04 Observability | A | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk flight" title="W04.1 in flight"></span><span class="hg-chunk blocked" title="W04.3 blocked"></span> | <span class="hg-chunk blocked" title="W04.2 blocked"></span> | – | in flight: [W04.1](../topics/diagnostics-and-crash/work.md) |
| S05 Diagnostics | A | 3 / 4 | `▰▰▰▰▱▱` | – | <span class="hg-chunk done" title="W05.1 done"></span> | <span class="hg-chunk done" title="W05.2 done"></span><span class="hg-chunk done" title="W05.4 done"></span><span class="hg-chunk ready" title="W05.3 ready"></span> | 2 | ready: [W05.3](../topics/diagnostics-and-crash/work.md) |
| S06 Crash | A | 0 / 3 | `▱▱▱▱▱▱` | <span class="hg-chunk flight" title="W06.1 in flight"></span> | <span class="hg-chunk blocked" title="W06.2 blocked"></span> | <span class="hg-chunk blocked" title="W06.3 blocked"></span> | – | in flight: [W06.1](../topics/diagnostics-and-crash/work.md) |
| S08 Memory model | A | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W08.1 blocked"></span> | <span class="hg-chunk blocked" title="W08.2 blocked"></span> | – | blocked |
| S10 Build speed and module structure | A | 2 / 3 | `▰▰▰▰▱▱` | – | – | <span class="hg-chunk flight" title="W10.1 in flight"></span><span class="hg-chunk done" title="W10.2 done"></span><span class="hg-chunk done" title="W10.3 done"></span> | 2 | in flight: [W10.1](../topics/quality-and-process/work.md) |
| S26 GPU harness | B | 2 / 4 | `▰▰▰▱▱▱` | – | <span class="hg-chunk done" title="W26.1 done"></span> | <span class="hg-chunk done" title="W26.2 done"></span><span class="hg-chunk blocked" title="W26.3 blocked"></span><span class="hg-chunk flight" title="W26.4 in flight"></span> | 1 | in flight: [W26.4](../topics/quality-and-process/work.md) |
| S61 Test suite expansion | F | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W61.2 blocked"></span> | <span class="hg-chunk flight" title="W61.1 in flight"></span><span class="hg-chunk blocked" title="W61.3 blocked"></span> | – | in flight: [W61.1](../topics/quality-and-process/work.md) |
| S62 CI gates | F | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk flight" title="W62.1 in flight"></span> | <span class="hg-chunk blocked" title="W62.2 blocked"></span><span class="hg-chunk blocked" title="W62.3 blocked"></span> | – | in flight: [W62.1](../topics/quality-and-process/work.md) |
| S63 Standard | F | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk flight" title="W63.1 in flight"></span> | <span class="hg-chunk blocked" title="W63.2 blocked"></span> | – | in flight: [W63.1](../topics/quality-and-process/work.md) |
| S64 Documentation system | F | 0 / 4 | `▱▱▱▱▱▱` | <span class="hg-chunk flight" title="W64.1 in flight"></span> | – | <span class="hg-chunk blocked" title="W64.2 blocked"></span><span class="hg-chunk flight" title="W64.3 in flight"></span><span class="hg-chunk flight" title="W64.4 in flight"></span> | – | in flight: [W64.1](../topics/quality-and-process/work.md), [W64.3](../topics/quality-and-process/work.md), [W64.4](../topics/quality-and-process/work.md) |

## M2

Render and world core. Done when: see the [roadmap](roadmap.md#m2-render-and-world-core).

| System | Track | Done | | Explore | Design | Execute | Landed | Now |
|---|---|---|---|---|---|---|---|---|
| S07 Large world | A | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk flight" title="W07.1 in flight"></span> | <span class="hg-chunk blocked" title="W07.2 blocked"></span> | – | in flight: [W07.1](../topics/render-graph-gpu-driven/work.md) |
| S09 Reflection v2 | A | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk flight" title="W09.1 in flight"></span> | <span class="hg-chunk blocked" title="W09.2 blocked"></span> | – | in flight: [W09.1](../topics/serialization-and-reflection/work.md) |
| S11 ASL SPIR-V | B | 5 / 8 | `▰▰▰▰▱▱` | <span class="hg-chunk ready" title="W11.7 ready"></span> | <span class="hg-chunk done" title="W11.2 done"></span><span class="hg-chunk ready" title="W11.5 ready"></span><span class="hg-chunk flight" title="W11.6 in flight"></span> | <span class="hg-chunk done" title="W11.0 done"></span><span class="hg-chunk done" title="W11.1 done"></span><span class="hg-chunk done" title="W11.3 done"></span><span class="hg-chunk done" title="W11.4 done"></span> | 4 | in flight: [W11.6](../topics/accel-lang/work.md) |
| S12 Pipeline kinds | B | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W12.1 blocked"></span> | <span class="hg-chunk blocked" title="W12.2 blocked"></span><span class="hg-chunk blocked" title="W12.3 blocked"></span> | – | blocked |
| S13 Variant cache | B | 1 / 2 | `▰▰▰▱▱▱` | – | <span class="hg-chunk ready" title="W13.1 ready"></span> | <span class="hg-chunk done" title="W13.2 done"></span> | 0 | ready: [W13.1](../topics/accel-lang/work.md) |
| S14 Render graph v2 | B | 3 / 3 | `▰▰▰▰▰▰` | <span class="hg-chunk done" title="W14.0 done"></span> | <span class="hg-chunk done" title="W14.1 done"></span> | <span class="hg-chunk done" title="W14.2 done"></span> | 0 | complete |
| S15 GPU-driven | B | 0 / 4 | `▱▱▱▱▱▱` | <span class="hg-chunk flight" title="W15.0 in flight"></span> | <span class="hg-chunk blocked" title="W15.1 blocked"></span> | <span class="hg-chunk blocked" title="W15.2 blocked"></span><span class="hg-chunk blocked" title="W15.3 blocked"></span> | – | in flight: [W15.0](../topics/render-graph-gpu-driven/work.md) |
| S16 Materials v2 | B | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W16.1 blocked"></span> | <span class="hg-chunk blocked" title="W16.2 blocked"></span> | – | blocked |
| S17 Virtual textures | B | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W17.1 blocked"></span> | <span class="hg-chunk blocked" title="W17.2 blocked"></span> | – | blocked |
| S39 Input v2 | C | 1 / 5 | `▰▱▱▱▱▱` | <span class="hg-chunk done" title="W39.0 done"></span> | <span class="hg-chunk flight" title="W39.1 in flight"></span> | <span class="hg-chunk blocked" title="W39.2 blocked"></span><span class="hg-chunk blocked" title="W39.3 blocked"></span><span class="hg-chunk blocked" title="W39.4 blocked"></span> | – | in flight: [W39.1](../topics/input/work.md) |
| S40 World partition | C | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk flight" title="W40.1 in flight"></span> | <span class="hg-chunk blocked" title="W40.2 blocked"></span> | – | in flight: [W40.1](../topics/storage-streaming/work.md) |
| S41 Content-addressed packages and VCS-friendly asset formats | C | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W41.1 blocked"></span> | <span class="hg-chunk blocked" title="W41.2 blocked"></span> | – | blocked |
| S45 Actions v2 | D | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W45.1 blocked"></span> | <span class="hg-chunk blocked" title="W45.2 blocked"></span><span class="hg-chunk blocked" title="W45.3 blocked"></span> | – | blocked |
| S58 Headless | E | 0 / 4 | `▱▱▱▱▱▱` | – | <span class="hg-chunk flight" title="W58.1 in flight"></span> | <span class="hg-chunk blocked" title="W58.2 blocked"></span><span class="hg-chunk blocked" title="W58.3 blocked"></span><span class="hg-chunk blocked" title="W58.4 blocked"></span> | – | in flight: [W58.1](../topics/build-and-deploy/work.md) |

## M3

A beautiful world. Done when: see the [roadmap](roadmap.md#m3-a-beautiful-world).

| System | Track | Done | | Explore | Design | Execute | Landed | Now |
|---|---|---|---|---|---|---|---|---|
| S18 Micropoly | B | 0 / 7 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W18.1 blocked"></span><span class="hg-chunk blocked" title="W18.3 blocked"></span><span class="hg-chunk blocked" title="W18.5 blocked"></span> | <span class="hg-chunk blocked" title="W18.2 blocked"></span><span class="hg-chunk blocked" title="W18.4 blocked"></span><span class="hg-chunk blocked" title="W18.6 blocked"></span><span class="hg-chunk blocked" title="W18.7 blocked"></span> | – | blocked |
| S19 Shadows | B | 0 / 4 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W19.1 blocked"></span> | <span class="hg-chunk blocked" title="W19.2 blocked"></span><span class="hg-chunk blocked" title="W19.3 blocked"></span><span class="hg-chunk blocked" title="W19.4 blocked"></span> | – | blocked |
| S20 GI | B | 0 / 6 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W20.0 ready"></span><span class="hg-chunk blocked" title="W20.5 blocked"></span> | <span class="hg-chunk blocked" title="W20.1 blocked"></span> | <span class="hg-chunk blocked" title="W20.2 blocked"></span><span class="hg-chunk blocked" title="W20.3 blocked"></span><span class="hg-chunk blocked" title="W20.4 blocked"></span> | – | ready: [W20.0](../topics/shadows-gi/work.md) |
| S21 Volumetrics | B | 0 / 5 | `▱▱▱▱▱▱` | <span class="hg-chunk blocked" title="W21.0 blocked"></span> | <span class="hg-chunk blocked" title="W21.1 blocked"></span> | <span class="hg-chunk blocked" title="W21.2 blocked"></span><span class="hg-chunk blocked" title="W21.3 blocked"></span><span class="hg-chunk blocked" title="W21.4 blocked"></span> | – | blocked |
| S22 Transparency | B | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W22.1 blocked"></span> | <span class="hg-chunk blocked" title="W22.2 blocked"></span> | – | blocked |
| S23 Post | B | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk flight" title="W23.1 in flight"></span> | <span class="hg-chunk blocked" title="W23.2 blocked"></span><span class="hg-chunk blocked" title="W23.3 blocked"></span> | – | in flight: [W23.1](../topics/materials-post/work.md) |
| S24 Particles | B | 0 / 4 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W24.1 blocked"></span> | <span class="hg-chunk blocked" title="W24.2 blocked"></span><span class="hg-chunk blocked" title="W24.3 blocked"></span><span class="hg-chunk blocked" title="W24.4 blocked"></span> | – | blocked |
| S25 Foliage | B | 0 / 4 | `▱▱▱▱▱▱` | <span class="hg-chunk blocked" title="W25.4 blocked"></span> | <span class="hg-chunk blocked" title="W25.1 blocked"></span> | <span class="hg-chunk blocked" title="W25.2 blocked"></span><span class="hg-chunk blocked" title="W25.3 blocked"></span> | – | blocked |
| S27 Terrain v1 | C | 0 / 3 | `▱▱▱▱▱▱` | <span class="hg-chunk blocked" title="W27.0 blocked"></span> | <span class="hg-chunk blocked" title="W27.1 blocked"></span> | <span class="hg-chunk blocked" title="W27.2 blocked"></span> | – | blocked |
| S30 Ocean | C | 0 / 4 | `▱▱▱▱▱▱` | <span class="hg-chunk blocked" title="W30.0 blocked"></span> | <span class="hg-chunk blocked" title="W30.1 blocked"></span> | <span class="hg-chunk blocked" title="W30.2 blocked"></span><span class="hg-chunk blocked" title="W30.3 blocked"></span> | – | blocked |
| S32 Weather | C | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W32.1 blocked"></span> | <span class="hg-chunk blocked" title="W32.2 blocked"></span><span class="hg-chunk blocked" title="W32.3 blocked"></span> | – | blocked |
| S42 Canvas | D | 0 / 6 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W42.0 ready"></span> | <span class="hg-chunk blocked" title="W42.1 blocked"></span> | <span class="hg-chunk blocked" title="W42.2 blocked"></span><span class="hg-chunk blocked" title="W42.3 blocked"></span><span class="hg-chunk blocked" title="W42.4 blocked"></span><span class="hg-chunk blocked" title="W42.5 blocked"></span> | – | ready: [W42.0](../topics/vector-ui-uikit/work.md) |
| S43 Uikit | D | 6 / 16 | `▰▰▱▱▱▱` | <span class="hg-chunk done" title="W43.0 done"></span> | <span class="hg-chunk blocked" title="W43.1 blocked"></span><span class="hg-chunk done" title="W43.3 done"></span><span class="hg-chunk done" title="W43.5 done"></span><span class="hg-chunk blocked" title="W43.15 blocked"></span><span class="hg-chunk blocked" title="W43.14 blocked"></span> | <span class="hg-chunk done" title="W43.2 done"></span><span class="hg-chunk ready" title="W43.4 ready"></span><span class="hg-chunk done" title="W43.6 done"></span><span class="hg-chunk done" title="W43.7 done"></span><span class="hg-chunk ready" title="W43.8 ready"></span><span class="hg-chunk ready" title="W43.9 ready"></span><span class="hg-chunk blocked" title="W43.10 blocked"></span><span class="hg-chunk ready" title="W43.11 ready"></span><span class="hg-chunk blocked" title="W43.12 blocked"></span><span class="hg-chunk ready" title="W43.13 ready"></span> | 1 | ready: [W43.4](../topics/vector-ui-uikit/work.md), [W43.8](../topics/vector-ui-uikit/work.md), [W43.9](../topics/vector-ui-uikit/work.md) … |
| S44 Picking | D | 0 / 5 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W44.0 ready"></span><span class="hg-chunk ready" title="W44.1 ready"></span> | <span class="hg-chunk blocked" title="W44.2 blocked"></span> | <span class="hg-chunk blocked" title="W44.3 blocked"></span><span class="hg-chunk blocked" title="W44.4 blocked"></span> | – | ready: [W44.0](../topics/editor-workflows/work.md), [W44.1](../topics/editor-workflows/work.md) |
| S46 Search | D | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W46.1 blocked"></span> | <span class="hg-chunk blocked" title="W46.2 blocked"></span> | – | blocked |
| S49 DCC live link | D | 0 / 4 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W49.1 blocked"></span> | <span class="hg-chunk blocked" title="W49.2 blocked"></span><span class="hg-chunk blocked" title="W49.3 blocked"></span><span class="hg-chunk blocked" title="W49.4 blocked"></span> | – | blocked |
| S59 Replay | E | 0 / 3 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W59.0 ready"></span> | <span class="hg-chunk blocked" title="W59.1 blocked"></span> | <span class="hg-chunk blocked" title="W59.2 blocked"></span> | – | ready: [W59.0](../topics/networking-mmo/work.md) |

## M4

Living world and tools. Done when: see the [roadmap](roadmap.md#m4-living-world-and-tools).

| System | Track | Done | | Explore | Design | Execute | Landed | Now |
|---|---|---|---|---|---|---|---|---|
| S28 Terrain v2 | C | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W28.1 blocked"></span> | <span class="hg-chunk blocked" title="W28.2 blocked"></span><span class="hg-chunk blocked" title="W28.3 blocked"></span> | – | blocked |
| S29 Multi-level bounded effects | C | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W29.1 blocked"></span> | <span class="hg-chunk blocked" title="W29.2 blocked"></span> | – | blocked |
| S31 Fluids | C | 0 / 6 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W31.0 ready"></span><span class="hg-chunk blocked" title="W31.4 blocked"></span> | <span class="hg-chunk blocked" title="W31.1 blocked"></span> | <span class="hg-chunk blocked" title="W31.2 blocked"></span><span class="hg-chunk blocked" title="W31.3 blocked"></span><span class="hg-chunk blocked" title="W31.5 blocked"></span> | – | ready: [W31.0](../topics/ocean-fluids/work.md) |
| S33 Procedural | C | 0 / 5 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W33.1 blocked"></span> | <span class="hg-chunk blocked" title="W33.2 blocked"></span><span class="hg-chunk blocked" title="W33.3 blocked"></span><span class="hg-chunk blocked" title="W33.4 blocked"></span><span class="hg-chunk blocked" title="W33.5 blocked"></span> | – | blocked |
| S34 Physics v2 | C | 0 / 5 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W34.0 ready"></span> | <span class="hg-chunk blocked" title="W34.1 blocked"></span> | <span class="hg-chunk blocked" title="W34.2 blocked"></span><span class="hg-chunk blocked" title="W34.3 blocked"></span><span class="hg-chunk blocked" title="W34.4 blocked"></span> | – | ready: [W34.0](../topics/physics-cloth/work.md) |
| S35 Cloth and soft body | C | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W35.1 blocked"></span> | <span class="hg-chunk blocked" title="W35.2 blocked"></span><span class="hg-chunk blocked" title="W35.3 blocked"></span> | – | blocked |
| S36 Animation | C | 0 / 6 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W36.0 ready"></span> | <span class="hg-chunk blocked" title="W36.1 blocked"></span> | <span class="hg-chunk blocked" title="W36.2 blocked"></span><span class="hg-chunk blocked" title="W36.3 blocked"></span><span class="hg-chunk blocked" title="W36.4 blocked"></span><span class="hg-chunk blocked" title="W36.5 blocked"></span> | – | ready: [W36.0](../topics/animation/work.md) |
| S37 Navigation | C | 1 / 5 | `▰▱▱▱▱▱` | <span class="hg-chunk done" title="W37.0 done"></span> | <span class="hg-chunk blocked" title="W37.1 blocked"></span> | <span class="hg-chunk blocked" title="W37.2 blocked"></span><span class="hg-chunk blocked" title="W37.3 blocked"></span><span class="hg-chunk blocked" title="W37.4 blocked"></span> | – | blocked |
| S38 Audio | C | 0 / 8 | `▱▱▱▱▱▱` | – | <span class="hg-chunk ready" title="W38.0 ready"></span><span class="hg-chunk blocked" title="W38.5 blocked"></span> | <span class="hg-chunk blocked" title="W38.1 blocked"></span><span class="hg-chunk blocked" title="W38.2 blocked"></span><span class="hg-chunk blocked" title="W38.3 blocked"></span><span class="hg-chunk blocked" title="W38.4 blocked"></span><span class="hg-chunk blocked" title="W38.6 blocked"></span><span class="hg-chunk blocked" title="W38.7 blocked"></span> | – | ready: [W38.0](../topics/audio/work.md) |
| S47 Visual scripting | D | 0 / 5 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W47.0 ready"></span> | <span class="hg-chunk blocked" title="W47.1 blocked"></span> | <span class="hg-chunk blocked" title="W47.2 blocked"></span><span class="hg-chunk blocked" title="W47.3 blocked"></span><span class="hg-chunk blocked" title="W47.4 blocked"></span> | – | ready: [W47.0](../topics/visual-scripting-hmr/work.md) |
| S48 HMR | D | 0 / 4 | `▱▱▱▱▱▱` | <span class="hg-chunk blocked" title="W48.0 blocked"></span> | <span class="hg-chunk blocked" title="W48.1 blocked"></span> | <span class="hg-chunk blocked" title="W48.2 blocked"></span><span class="hg-chunk blocked" title="W48.3 blocked"></span> | – | blocked |
| S50 Plugins | D | 0 / 3 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W50.1 blocked"></span> | <span class="hg-chunk blocked" title="W50.2 blocked"></span><span class="hg-chunk blocked" title="W50.3 blocked"></span> | – | blocked |
| S51 VCS integration | D | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W51.1 blocked"></span> | <span class="hg-chunk blocked" title="W51.2 blocked"></span> | – | blocked |
| S52 Localisation | D | 0 / 4 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W52.0 ready"></span> | <span class="hg-chunk blocked" title="W52.1 blocked"></span> | <span class="hg-chunk blocked" title="W52.2 blocked"></span><span class="hg-chunk blocked" title="W52.3 blocked"></span> | – | ready: [W52.0](../topics/localization/work.md) |
| S53 Build system | D | 0 / 5 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W53.1 blocked"></span> | <span class="hg-chunk blocked" title="W53.2 blocked"></span><span class="hg-chunk blocked" title="W53.3 blocked"></span><span class="hg-chunk blocked" title="W53.4 blocked"></span><span class="hg-chunk blocked" title="W53.5 blocked"></span> | – | blocked |
| S54 Test automation | D | 0 / 2 | `▱▱▱▱▱▱` | – | <span class="hg-chunk blocked" title="W54.1 blocked"></span> | <span class="hg-chunk blocked" title="W54.2 blocked"></span> | – | blocked |

## M5

Connected. Done when: see the [roadmap](roadmap.md#m5-connected).

| System | Track | Done | | Explore | Design | Execute | Landed | Now |
|---|---|---|---|---|---|---|---|---|
| S55 Transport | E | 0 / 4 | `▱▱▱▱▱▱` | <span class="hg-chunk ready" title="W55.0 ready"></span> | <span class="hg-chunk blocked" title="W55.1 blocked"></span> | <span class="hg-chunk blocked" title="W55.2 blocked"></span><span class="hg-chunk blocked" title="W55.3 blocked"></span> | – | ready: [W55.0](../topics/networking-mmo/work.md) |
| S56 Replication | E | 1 / 4 | `▰▰▱▱▱▱` | <span class="hg-chunk done" title="W56.0 done"></span> | <span class="hg-chunk blocked" title="W56.1 blocked"></span> | <span class="hg-chunk blocked" title="W56.2 blocked"></span><span class="hg-chunk blocked" title="W56.3 blocked"></span> | – | blocked |

## M6

Single shard. Done when: see the [roadmap](roadmap.md#m6-single-shard).

| System | Track | Done | | Explore | Design | Execute | Landed | Now |
|---|---|---|---|---|---|---|---|---|
| S57 Server mesh | E | 0 / 3 | `▱▱▱▱▱▱` | <span class="hg-chunk blocked" title="W57.0 blocked"></span> | <span class="hg-chunk blocked" title="W57.1 blocked"></span> | <span class="hg-chunk blocked" title="W57.2 blocked"></span> | – | blocked |
| S60 JIT | E | 0 / 1 | `▱▱▱▱▱▱` | <span class="hg-chunk blocked" title="W60.1 blocked"></span> | – | – | – | blocked |

Tracks: **A** foundation · **B** shading and rendering · **C** world and simulation · **D** editor and tooling · **E** runtime at scale · **F** quality and process.

## System pages owed

Execute chunks marked done whose heading or body links no page under `systems/`. Each one owes a system page (new, or an update with a current **Verified against** commit) and a link to it in the chunk's Result line.

- [W02.2](../topics/concurrency-fibers/work.md) Implement waitables and port `Engine.Async` (S02 Scheduler v2)
- [W02.3](../topics/concurrency-fibers/work.md) Affine thread seam (S02 Scheduler v2)
- [W02.5](../topics/concurrency-fibers/work.md) Implement task graph and lanes (S02 Scheduler v2)
- [W02.8](../topics/concurrency-fibers/work.md) Worker policy (S02 Scheduler v2)
- [W02.10](../topics/concurrency-fibers/work.md) Park the yield-polling waits (S02 Scheduler v2)
- [W02.15](../topics/concurrency-fibers/work.md) Wake-up fan-out (S02 Scheduler v2)
- [W03.2](../topics/storage-streaming/work.md) Implement stack cache (S03 Async storage)
- [W03.4](../topics/storage-streaming/work.md) Implement async storage (S03 Async storage)
- [W03.9](../topics/storage-streaming/work.md) Implement stage 1: crash-safe replace commit (S03 Async storage)
- [W05.2](../topics/diagnostics-and-crash/work.md) Implement `Engine.Diagnostics` and migrate ASL (S05 Diagnostics)
- [W05.4](../topics/diagnostics-and-crash/work.md) Reword ASL messages to the diagnostic wording rules (S05 Diagnostics)
- [W10.2](../topics/quality-and-process/work.md) C++ modules decision (S10 Build speed and module structure)
- [W10.3](../topics/quality-and-process/work.md) Rename `Engine.PFX` to `Engine.Physics` and `Engine.GFX` to `Engine.Graphics` (S10 Build speed and module structure)
- [W11.0](../topics/accel-lang/work.md) Land milestone 2 and record ASL state on the site (S11 ASL SPIR-V)
- [W11.1](../topics/accel-lang/work.md) Region borrows (#82) (S11 ASL SPIR-V)
- [W11.3](../topics/accel-lang/work.md) Implement SPIR-V emitter, feature analysis, interface export (S11 ASL SPIR-V)
- [W11.4](../topics/accel-lang/work.md) Uniformity and interface check passes (S11 ASL SPIR-V)
- [W13.2](../topics/accel-lang/work.md) Implement the cache (S13 Variant cache)
- [W26.2](../topics/quality-and-process/work.md) Implement the harness and the five baseline shader tests (S26 GPU harness)
- [W43.2](../topics/vector-ui-uikit/work.md) Implement invalidation protocol and inputs (#27 to #36) (S43 Uikit)
- [W43.6](../topics/vector-ui-uikit/work.md) Routing and focus core (S43 Uikit)
- [W43.7](../topics/vector-ui-uikit/work.md) Authoring core: attribute sets, cascade, contexts, descriptions (S43 Uikit)
