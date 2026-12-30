# Work Packages

**Status**: <span class="hg-status summary">plan</span>. The battle plan broken into chunks a single agent session can pick up. Written 2026-11-08 from the [systems catalog](systems.md), the 27 [topic pages](../topics/index.md), the existing [explorations and designs](../architecture/index.md) and the engine-side notes (Accel IR milestones, audio brainstorm, viewport and canvas requirements, test notes). Nothing here is a decision. The [progress board](progress.md) is generated from the chunk headings on these pages; keep them in the form the [workflow guide](../guides/work-and-release.md#chunk-status-grammar) gives.

## What a chunk is

Every chunk has an ID `W<system>.<n>` (for example `W02.1` is the second chunk of S02), a kind, a status, inputs, an output and a "done when". One chunk is one session.

| Kind | What the session does | Skill to run | Output lands in |
|---|---|---|---|
| **explore** | Brainstorm, spike, benchmark or read the code; answer a question with evidence | `brainstorming`, research in subagents | `topics/<topic>/<name>-exploration.md` (new section or new page), numbers with hardware stated |
| **design** | Choose a direction, write the code design, write the implementation plan | `brainstorming` (builder check), then `writing-plans` | `topics/<topic>/<name>-design.md` on this site; the plan stays untracked in the engine checkout under `docs/superpowers/plans/` |
| **execute** | Run an existing plan task by task with tests | `subagent-driven-development` (or `executing-plans`) | Atomic commits on a `<type>/<slug>` branch, a PR linking the issue, a system page under `systems/<system>/` from the [template](../systems/template.md), linked from the chunk's Result line |

Statuses: **ready** nothing blocks it · **after W..** waits for those chunks · **needs Q..** waits for an owner answer (see [questions](../decisions/questions.md)). A design chunk may start before its "after" chunks finish when only interface shapes are needed; the page says so.

## Picking up a chunk

1. Open the topic's work page below, read its cross-reference, architecture and code design sections, then the chunk.
2. Read the issue(s) in the page header; the issue is the spec, the work page is the breakdown.
3. Check the engine for drift: every "current state" claim on this site names its check date. Re-check anything older than a few weeks before building on it.
4. Apply the page's "Decisions" table where one exists; it overrides the code-design rows and the suggested defaults. If a listed question is still unanswered, use the suggested default and state the assumption in the output.
5. Finish by updating the chunk's status on its work page, adding a row to the [timeline](timeline.md), and writing the memory checkpoint.

Session prompt that works for any kind: *"Pick up `W<id>` from Heliogrim-Pages `docs/topics/<topic>/work.md`. Read the page's cross-reference, architecture, code design and Decisions sections, then the chunk and its issue. Follow the kind's skill. Do not mutate the engine unless the kind is execute; designs go on the Pages site, plans stay untracked in the engine checkout. Finish by updating the chunk status, the timeline and the memory checkpoint; an execute chunk also writes or updates its system page under `docs/systems/`. Report the output path and the status change."*

## Ready now

The [progress board](progress.md) lists every chunk with its state, generated from the chunk headings; the *Now* column of each milestone names what is in flight and what is ready. A hand-written list stood here until 2026-12-26 and went stale.

## Pages by topic

| Work page | Systems | Chunks | Questions |
|---|---|---|---|
| [Concurrency and fibers](../topics/concurrency-fibers/work.md) | S02 | W02.0 to W02.26 | Q02.1 to Q02.22 |
| [Diagnostics, observability, crash](../topics/diagnostics-and-crash/work.md) | S04, S05, S06 | W04.1 to W04.3, W05.1 to W05.5, W06.1 to W06.3 | Q04.1 to Q04.4, Q05.1, Q05.2, Q06.1, Q06.2 |
| [Storage, memory, virtual textures, partition](../topics/storage-streaming/work.md) | S03, S08, S17, S40 | W03.1 to W03.16, W08.1 to W08.2, W17.1 to W17.2, W40.1 to W40.5 | Q03.1 to Q03.4, Q03.11 to Q03.13, Q08.1, Q17.1, Q40.1 to Q40.3 |
| [Serialisation, reflection, packages](../topics/serialization-and-reflection/work.md) | S01, S09, S41 | W01.1 to W01.8, W09.1 to W09.2, W41.1 to W41.2 | Q01.1 to Q01.3, Q09.1, Q09.2, Q41.1, Q41.2 |
| [Quality and process](../topics/quality-and-process/work.md) | S10, S26, S61 to S64 | W10.1 to W10.3, W26.1 to W26.4, W61.1 to W61.3, W62.1 to W62.3, W63.1 to W63.4, W64.1 to W64.4 | Q10.1, Q26.1, Q62.1 to Q62.3, Q63.1, Q63.2, Q64.1 |
| [Accel Lang](../topics/accel-lang/work.md) | S11, S12, S13, S60 | W11.0 to W11.10, W12.1 to W12.5, W13.1 to W13.2, W60.1 | Q11.1 to Q11.3, Q12.1, Q12.2, Q13.1, Q60.1 |
| [Render graph, GPU-driven, large world](../topics/render-graph-gpu-driven/work.md) | S07, S14, S15 | W07.1 to W07.2, W14.0 to W14.3, W15.0 to W15.27 | Q07.1, Q07.2, Q14.1, Q14.2, Q15.1 to Q15.3 |
| [Materials, transparency, post](../topics/materials-post/work.md) | S16, S22, S23 | W16.1 to W16.9, W22.1 to W22.2, W23.1 to W23.3 | Q16.1, Q16.2, Q22.1, Q23.1, Q23.2 |
| [Micropolygon](../topics/micropolygon/work.md) | S18 | W18.1 to W18.11 | Q18.1 to Q18.3 |
| [Shadows and GI](../topics/shadows-gi/work.md) | S19, S20 | W19.1 to W19.4, W20.0 to W20.5 | Q19.1, Q20.1 to Q20.3 |
| [Volumetrics and weather](../topics/volumetrics-weather/work.md) | S21, S32 | W21.0 to W21.4, W32.1 to W32.3 | Q21.1, Q21.2, Q32.1, Q32.2 |
| [Particles and foliage](../topics/particles-foliage/work.md) | S24, S25 | W24.1 to W24.4, W25.1 to W25.4 | Q24.1, Q24.2, Q25.1 |
| [Terrain and bounded effects](../topics/terrain/work.md) | S27, S28, S29 | W27.0 to W27.2, W28.1 to W28.3, W29.1 to W29.2 | Q27.1, Q27.2, Q28.1, Q28.2, Q29.1 |
| [Ocean and fluids](../topics/ocean-fluids/work.md) | S30, S31 | W30.0 to W30.3, W31.0 to W31.5 | Q30.1, Q30.2, Q31.1, Q31.2 |
| [Procedural generation](../topics/procedural-generation/work.md) | S33 | W33.1 to W33.5 | Q33.1, Q33.2 |
| [Physics and cloth](../topics/physics-cloth/work.md) | S34, S35 | W34.0 to W34.5, W35.1 to W35.3 | Q34.1 to Q34.3, Q35.1 |
| [Animation](../topics/animation/work.md) | S36 | W36.0 to W36.5 | Q36.1 to Q36.3 |
| [Navigation](../topics/navigation/work.md) | S37 | W37.0 to W37.4 | Q37.1, Q37.2 |
| [Audio](../topics/audio/work.md) | S38 | W38.0 to W38.8 | Q38.1 to Q38.4 |
| [Input](../topics/input/work.md) | S39 | W39.0 to W39.4 | Q39.1, Q39.2 (decided) |
| [Vector canvas and uikit](../topics/vector-ui-uikit/work.md) | S42, S43 | W42.0 to W42.8, W43.0 to W43.15 | Q42.1 to Q42.6 (decided), Q43.1 |
| [Editor workflows](../topics/editor-workflows/work.md) | S44, S45, S46, S54 | W44.0 to W44.4, W45.1 to W45.3, W46.1 to W46.2, W54.1 to W54.2 | Q44.1 to Q44.3, Q45.1, Q46.1, Q54.1 |
| [Visual scripting and hot reload](../topics/visual-scripting-hmr/work.md) | S47, S48 | W47.0 to W47.4, W48.0 to W48.3 | Q47.1, Q47.2, Q48.1, Q48.2 |
| [DCC, plugins, VCS](../topics/dcc-plugins-vcs/work.md) | S49, S50, S51 | W49.1 to W49.7, W50.1 to W50.3, W51.1 to W51.2 | Q50.1, Q51.1 (Q49.1 decided) |
| [Localisation](../topics/localization/work.md) | S52 | W52.0 to W52.3 | Q52.1, Q52.2 |
| [Build and headless roles](../topics/build-and-deploy/work.md) | S53, S58 | W53.1 to W53.5, W58.1 to W58.4 | Q53.1, Q53.2, Q58.1, Q58.2 |
| [Networking, replication, mesh, replay](../topics/networking-mmo/work.md) | S55 to S57, S59 | W55.0 to W55.3, W56.0 to W56.3, W57.0 to W57.2, W59.0 to W59.2 | Q55.1, Q55.2, Q56.1 to Q56.4, Q57.1, Q57.2, Q59.1 |

Totals are on the [progress board](progress.md). The [questions page](../decisions/questions.md) groups the questions into batches so one conversation can clear many chunks.

## Cross-cutting findings from the cross-reference

Cross-cutting owner decision (2026-11-09): bundles get spelled-out names, `Engine.Physics` and `Engine.Graphics`, with `Engine.Particles` and `Engine.Foliage` for new ones (W10.3 on the [quality page](../topics/quality-and-process/work.md)). The rename landed in PR [#167](https://github.com/Heliogrim/Heliogrim-Engine/pull/167) (merged into `feat/wip` 2026-11-11); pages use the spelled-out names.


1. **Three paused brainstorms** hold requirements that the plan already uses but nobody closed: canvas and MSDF (W42.0), picking and gizmos (W44.1), audio design approval (W38.0, closed 2026-12-23). Closing the other two is cheap and removes the oldest open threads.
2. **Engine-side specs that are not on this site**: the Accel IR milestone 2 state and the region-borrow spec live in an untracked worktree. W11.0 recorded them on this site (done 2026-11-13).
3. **Two explorations recommend experiments that were never run**: the scheduler's five experiments (W02.0) and the bounds benchmark (W44.0). Both decide designs the plan lists as "ready".
4. **The explorations and the plan agree on direction** for scheduler, storage, serialisation and observability; the only tension found is bundle layering between `Engine.Diagnostics`, `Engine.Logging` and `Engine.Observability`, resolved on the diagnostics page.
5. **Graph compiler demand**: particles, animation, procedural generation and materials all want S47's compiler. The pages decouple them with system-specific stage or node programs first, so no system waits on S47.
6. **Vendor decisions cluster**: crash handler, meshoptimizer, ACL, Recast and Detour, SQLite FTS5, HarfBuzz and FreeType and ICU, ufbx, a QUIC library, Live++. The questions page batches them so the vendor policy is applied once.
7. **"To discuss" issues** (#100 GI, #111 fluids, #137 server mesh, #140 JIT) each get an explore chunk that prepares the conversation with numbers instead of a design.
