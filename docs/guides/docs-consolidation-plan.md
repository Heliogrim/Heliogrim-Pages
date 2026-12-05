# Docs Consolidation Plan

**Status**: <span class="hg-status summary">plan</span>, approved 2026-12-05 (section 6). The five broken anchors were fixed with the plan commit; the "What v2 keeps" table, dropped from the render graph system page when it was rewritten for v2, now lives in the [render graph v2 design, appendix A](../topics/render-graph-gpu-driven/render-graph-v2-design.md#appendix-a-what-v2-keeps-from-the-v1-system-page). Written against commit `317663f` (237 pages, about 790k words, 1952 distinct external URLs). Phases 0 to 5 were carried out on 2026-12-05; section 5.1 records what was built and where it differs from this plan. Phase 6 followed the same day.

## 1. Problem

The site grew one layer at a time, so a single topic is now spread over up to seven places, and the same kind of content lives in two or three folders:

| Content kind | Where it lives today |
|---|---|
| Raw research | `architecture/sources/` (8 reports, per exploration) **and** `plan/sources/` (12 reports, per battle plan) |
| Evidence with verdicts | `plan/research/<topic>.md` (27 pages) **and** the "Research summary" section of `plan/topics/<topic>.md` |
| Topic guidance | `plan/topics/<topic>.md` (27 pages) |
| Explorations and designs | `architecture/*-exploration.md`, `*-design.md`, `*-review.md`, plus unsuffixed pages (`actor-system.md`, `audio-dsp.md`, `bounding-volumes.md`) |
| Decisions | 14 ADRs in `adr/`, **and** numbered owner rulings (up to 55) inside design and exploration pages, **and** "Decisions" tables on work pages, **and** answers in `plan/work/questions.md`, **and** "Decided" markers in designs |
| Work | `plan/work/<topic>.md` chunks, `plan/work/questions.md` |
| Built systems | `systems/` (11 systems); updated only when the owner asks |
| History | `architecture/timeline.md` |

What this costs:

- **Agents read the wrong half.** A chunk on `plan/work/audio.md` depends on `architecture/audio-dsp.md`, `architecture/audio-runtime-design.md`, `plan/research/audio.md`, `plan/topics/audio.md` and three source reports. Nothing but links and `tools/related.py` joins them.
- **No single answer to "what is decided".** Rulings are numbered globally, but their text sits in whichever page the conversation happened on (ruling 44 to 55 in `acs-storage-exploration.md`; "actor system 4.5 holds the text that counts"). Precedence between ADR, ruling, work-page decision and research verdict is only stated in passing.
- **The topic axis has holes.** The 27 plan topics follow the systems catalog, so the actor system, ACS storage, reactors, scene layer, engine loop and frame pacing have no topic and land under "Concurrency" by accident. Editor UI pages have no owning topic at all.
- **System pages lag the code.** Nothing in the chunk grammar makes an execute chunk update its system page, so it only happens on request. The pages explain how a system works, not how to use it.

## 2. Target model

One rule: **every fact has one home, chosen by what it is; every topic has one folder that links to all of it.**

Content moves through a fixed lifecycle. Each stage has one location:

```hg-diagram
sources ─► research ─► exploration ─► decision ─► design ─► work ─► system
(raw)      (verdicts)  (options)      (ruling/ADR) (chosen)  (chunks) (as built + how to use)
```

### 2.1 Folder layout

```text
docs/
  index.md                 Home: three doors (use the engine, follow the plan, contribute)
  map.md                   GENERATED: every page with type, status, topic, systems, one line. The agent entry point.
  glossary.md
  systems/                 USE IT: as built, how to use, how it works
    index.md
    <system>/index.md      overview, quick start, when to use
    <system>/*.md          guides, recipes, reference, internals, benchmarks (only the ones the system needs)
  topics/                  BUILD IT: one folder per topic, the working hub
    index.md
    <topic>/index.md       hub: target, current state, guidance, done when, open decisions, page list
    <topic>/research.md    evidence and verdicts (was plan/research/<topic>.md)
    <topic>/work.md        chunks (was plan/work/<topic>.md)
    <topic>/*-exploration.md, *-design.md, *-review.md   (were in architecture/)
  sources/                 ONE library of raw reports (was architecture/sources + plan/sources)
  decisions/
    index.md               register: every ADR, ruling, work-page decision and answered question, one line each, link to the text that counts
    questions.md           owner queue (was plan/work/questions.md)
    adr/                   (was adr/), numbering unchanged
  plan/                    STEER IT: vision, target architecture, catalog, roadmap, gap analysis, progress (generated), legal register, timeline
  architecture/            cross-cutting only: module map, module layout, code documentation
  guides/  contribute/  legal/
```

Why topic folders and not type folders: an agent given a chunk needs everything on one topic, rarely everything of one type. `ls docs/topics/audio/` then answers "what exists", and the lifecycle stage is in the file name suffix and the front matter. Humans get the same grouping in the nav.

### 2.2 Page types and front matter

Every page gets YAML front matter. MkDocs keeps unknown keys as page meta, so no plugin is needed; `tools/map.py` (new, about 60 lines) reads it to build `map.md` and the index tables.

```yaml
---
type: hub | research | source | exploration | design | review | work | decision | system | plan | guide | generated
status: draft | approved | accepted | built | superseded | closed | planned | experimental | implemented
topic: audio                  # folder name; cross-cutting pages add `also: [input, editor-workflows]`
systems: [S38]
ids: [W38.2, Q38.1, R44]      # ids this page DEFINES (not mentions)
verified: 2026-11-16 a7252c7f # system pages and "current state" sections
superseded_by: topics/audio/audio-runtime-design.md
---
```

The human `**Status**:` line stays; `tools/map.py` warns when it disagrees with the front matter.

**As built**: no front matter. Type follows from the folder and file name, status from the Status line, so front matter would only duplicate both and drift. A page about two topics names the other topic in its first lines instead of an `also:` key. Front matter can still be added later if a field appears that neither path nor Status line can carry.

### 2.3 Decisions

- **One register**, `decisions/index.md`: ADRs (`ADR-0001`), rulings (`R1` to `R55`, existing numbers kept), answered questions (`Q38.1`; all 140 rows in today's work-page "Decisions" tables already carry a `Q` id) and decisions that answer no question (`D38.1`, numbered per system like questions; new ones only). Each row: id, date, one line, status (in force, superseded by X), link to the text that counts.
- **The text stays where it was argued** (no ruling text is moved out of its design page, so no context is lost); the register only points. A ruling quoted on another page links to its register row.
- **As built**: rulings are not numbered globally. Rulings 1 to 55 are the actor-system series; other designs number their own (`R1` on the serialisation design is not `R1` on the lane policy review). The register therefore lists ruling *sections* per page, and a ruling is cited with its page. `related.py --id "ruling 44"` finds the defining heading.
- **Precedence, stated once** in `decisions/index.md`. Rank follows two things: who decided (the owner, or an agent) and how deliberately (written with alternatives and consequences, or settled in a conversation).

| Rank | Kind | Who and how | Why it sits here |
|---|---|---|---|
| 1 | ADR | Owner-accepted, written with context, options and consequences | The most deliberate record. Changing it takes a new ADR that supersedes it, so the trail stays readable. |
| 2 | Owner ruling (`R..`) | Owner, in a design conversation, narrow scope | Binding, but argued inside one page and without the ADR's review of consequences. |
| 3 | Answered question (`Q..`, `D..`) | Owner, answering a work-page question, often in a batch | Owner's call, but usually a default or a scope choice made to unblock one chunk. |
| 4 | Design "Decided" marker | Agreed in the design conversation; recorded by whoever wrote the design | Owner agreement as an agent wrote it down; not yet a numbered, citable item. |
| 5 | Research verdict (Should / Can / Revisit / Ignore) | Research agent, from evidence | Input to a decision, not a decision. Already ruled this way on the research pages ("owner rulings win over any verdict"). |
| 6 | Proposal, builder's call | Agent | Holds until anyone above it says otherwise. |

Within a rank, the newer item wins and the older one is marked superseded. Across ranks, the higher rank holds even when the lower item is newer: a newer ruling that contradicts an ADR is a signal to write the superseding ADR, not a silent override. Until that happens, an agent applies the higher rank and adds a question to `questions.md` naming both items.

### 2.4 Systems pages become usage docs

New template (`systems/template.md` replaced), sections used as needed:

| Section | Content |
|---|---|
| Overview | What it is, when to use it, when not to; one diagram |
| Quick start | The smallest working code, copied from a test or sample so it compiles |
| Concepts | Lifetimes, threading, ownership; diagrams (`hg-diagram`) and tables |
| How-to recipes | Task-shaped snippets: "load a package async", "add a render pass" |
| Reference | Public API table with links into the engine source at the verified commit |
| Performance | Benchmarks with hardware stated, charts, budgets, costs to avoid |
| How it works | Internals (today's content) |
| Configuration, debugging, limits, changing it | As today |
| Verified against | Commit, date, which tests back the snippets |

Usage guides that already exist move here: `architecture/reactor-guide.md` becomes `systems/reactors/guide.md`; `systems/scheduler/benchmarks.md` is the model for the performance section.

### 2.5 Closing the loop: who updates what

The chunk grammar in [work and release](work-and-release.md) gets one rule, checked by `tools/gen_progress.py`:

- An **execute** chunk names its system page in its output line. It is not `done` until that page's `verified` commit is at or after the merge. `gen_progress.py` prints the chunks that are done with a stale or missing system page, so the board shows the debt instead of the owner having to ask.
- A **design** chunk that lands code sets the design's status to `built` and adds `See [system]()` to it; the design stays as the record of why.
- A **decision** in any conversation gets a register row in the same commit.

**As built**: the register is generated, so a decision written in a ruling heading or a work-page Decisions table appears without a manual row. The board's "System pages owed" list checks that a done execute chunk links a page under `systems/`; whether that page's verified commit is at or after the merge is not checked automatically (it needs the engine repository), so the session that lands the code updates it.

### 2.6 Agent lookup

`CLAUDE.md` gets a routing table, and `tools/related.py` learns `--id`:

| Need | Look in |
|---|---|
| How to use or change system X | `systems/<x>/` |
| What to work on | `plan/progress.md`, then `topics/<t>/work.md` |
| Everything on a topic | `topics/<t>/index.md` (page list) |
| Is X decided, and where is the text | `decisions/index.md` |
| Evidence for a claim | `topics/<t>/research.md`, then `sources/` |
| Where an id is defined (`W38.2`, `Q38.1`, `R44`, `ADR-0011`, `S38`) | `python tools/related.py --id W38.2` |
| Which page is which | `map.md` (generated, one line per page) |

### 2.7 Topics and systems can change

The 27 topics and the systems catalog (`S01` to `S64`) are a working split, not a fixed one. Topics and systems are added, split, merged or retired when the work shows the split is wrong. This plan already adds two topics (section 4). The structure must make such a change cheap and lossless:

- **Ids are never reused.** A retired `S` id or topic slug keeps a row in `plan/systems.md` (or `topics/index.md`) marked `retired 2026-..`, with where its content went. Chunk ids (`W38.2`) and question ids (`Q38.1`) keep their old prefix after a move; the new page lists them under "Carried over from S38".
- **Split or merge = move plus redirect.** Pages move with `tools/move_pages.py`, the path map in `tools/path-map.yml` gets the new entry, `mkdocs-redirects` (if enabled, O2) keeps the old URL working, and the parity check runs as in section 3. No text is dropped because a topic disappeared.
- **Every catalog change is a decision.** It gets a register row in `decisions/index.md` (what changed, why, where the content went) and a row in the timeline.
- **Generated pages follow automatically.** `gen_progress.py`, `map.py` and the topic index read the catalog and the topic folders, so nothing lists topics or systems by hand.
- **Who may change it.** An agent may propose a change (in the work page's open decisions or in `questions.md`); the owner approves it. A proposal never moves pages by itself.

## 3. Information parity

No page text is rewritten during the restructure; it is moved, and duplicates are merged only where marked. This is checked by script, not by review.

1. **Baseline** is a git commit, not a snapshot file: `tools/parity.py <commit>` reads every page at that commit, splits it into units (each content line; a fenced code block is one unit), normalises whitespace, blanks link targets and `src`/`href` values (so link rewrites do not count as change) and hashes each unit. External URLs are compared separately. Ids are content lines, so they are covered.
2. **Moves**: `tools/move_pages.py` renames per `tools/path-map.yml` (one `old: new` line per page, 192 entries) and rewrites every relative link, image and asset reference, keeping anchors; fenced code is left as written. Git detects the renames by content, so history follows.
3. **Check**: every unit and URL of the baseline must exist somewhere in the new tree, on any page and in any order. Intended merges go in `tools/parity-exceptions.txt` (`<hash>  <reason>`); the owner reviews that file, not the whole diff. Exit code 1 on anything missing.
   Dry run 2026-12-05 against `d9bf973` in a scratch worktree: 192 pages moved, strict build passes, 28079 units and 1921 URLs, none missing; the regenerated progress board differs only in link paths.
4. **Old URLs** (optional, O2): the `mkdocs-redirects` plugin can read the same path map so links in engine issues and PRs keep working; otherwise the path map is published for manual lookup.
5. Every phase: `mkdocs build --strict` passes and `parity.py check` is green before the commit.

## 4. Page mapping (draft)

Derived from which work and topic pages link to each page; placements confirmed by the owner 2026-12-05. A page whose subject reaches into another topic keeps one home and lists the other under `also:` in its front matter (section 2.2).

| New folder | Pages moving in |
|---|---|
| `topics/quality-and-process/` | ci-design, coding-standard-design, cxx-modules-design, gpu-test-harness-design, shader-perf-adapter-design, engine-module-access-design (moves to a plugins and native modules topic if one is opened: third-party plugins and DLLs loaded at runtime shape engine module access) |
| `topics/diagnostics-and-crash/` | crash-handling-exploration, diagnostics-design, observability-design, observability-exploration |
| `topics/concurrency-fibers/` | fiber-scheduler-exploration, scheduler-waitable-design, promise-future-design, affine-thread-design, task-graph-design, worker-policy-design, lane-policy-design, lane-policy-exploration, lane-policy-review |
| `topics/actors-and-scene/` **new** | actor-system, actor-archetypes-design, acs-storage-exploration, reactor-design, scene-layer-exploration, pointer-sets-exploration, bounding-volumes |
| `topics/engine-loop/` **new** | engine-loop-exploration, frame-pacing-exploration, frame-safety-design, engine-stop-teardown-exploration |
| `topics/storage-streaming/` | storage-design, storage-exploration, texture-storage-design, world-partition-design |
| `topics/serialization-and-reflection/` | serialization-design, serialization-evolution-exploration, reflection-design |
| `topics/accel-lang/` | accel-lang-design, pipeline-cache-design |
| `topics/render-graph-gpu-driven/` | render-graph-v2-design, rendering-composition-exploration, large-world-design, gpu-minimum-spec |
| `topics/materials-post/` | post-processing-design |
| `topics/audio/` | audio-dsp (renamed audio-dsp-exploration), audio-runtime-design |
| `topics/input/` | input-exploration, input-v2-design |
| `topics/navigation/` | navigation-exploration |
| `topics/vector-ui-uikit/` | uikit-design, uikit-exploration (the UI runtime: rendering method, how UI is processed and captured, how elements combine) |
| `topics/editor-ui/` **new** | editor-ui-design, editor-ui-exploration, editor-tools-exploration (design work: building, designing and preparing the editor's user interface, with the mockups in `assets/editor-ui/`) |
| `topics/networking-mmo/` | agent-sync-exploration (`also: [actors-and-scene]`: it hooks into and affects the actor and scene layer) |
| `topics/visual-scripting-hmr/` | scripting-native-codegen-exploration, scripting-runtime-exploration |
| `topics/build-and-deploy/` | process-roles-design |
| `systems/reactors/` | reactor-guide (as `guide.md`) |
| `architecture/` (stays) | index, modules, module-layout-design, code-documentation, plus `plan/architecture.md` (target architecture) |
| `plan/` | timeline (from `architecture/`) |
| `sources/` | all 8 of `architecture/sources/` and 12 of `plan/sources/`; `plan/sources/index.md` (research standard) becomes `sources/index.md` |
| `topics/<t>/` | `plan/topics/<t>.md` as `index.md`, `plan/research/<t>.md` as `research.md`, `plan/work/<t>.md` as `work.md` (27 topics each) |

The three new topics (`actors-and-scene`, `engine-loop`, `editor-ui`) get new catalog ids S65 to S67 (O3, O5), added under the rules in 2.7. `editor-workflows` keeps its scope (picking, actions, search, automation) and links to `editor-ui` for the screens.

## 5. Phases

Each phase is one commit (or one PR), strict build and parity green.

| Phase | Work | Done when |
|---|---|---|
| 0. Fix and baseline | Fix broken anchors; write `tools/parity.py` and `tools/path-map.yml`. **Done 2026-12-05.** | Build has no anchor notices; parity against HEAD is clean |
| 1. Tooling | `tools/move_pages.py` (**done 2026-12-05**, dry run green); `tools/map.py`, `related.py --id`, `mkdocs-redirects` (optional, O2) follow in phase 4. `gen_progress.py` paths (`plan/work/*.md` becomes `topics/*/work.md`) change in the phase 2 commit, since they only work after the move | Dry run on a copy moves everything and builds strict |
| 2. Moves | `move_pages.py` per path map (links rewritten), `gen_progress.py` paths, new nav (Use / Build / Steer / Decisions / Guides), redirects if enabled. No text edits. | Strict build, parity check with zero exceptions |
| 3. Merges | Topic hub absorbs the page list; the "Research summary" section of each hub is checked against `research.md` and duplicates listed in `tools/parity-exceptions.txt`; `sources/index.md` merges the two source indexes; `architecture/index.md` shrinks to cross-cutting pages | Parity green with reviewed exceptions |
| 4. Metadata and register | Front matter on all pages (script-assisted, from path and Status line); `map.md` generated; `decisions/index.md` built from ADRs, `### Ruling N` headings, work-page Decisions tables and answered questions | Every id in the register resolves; `map.py` reports no status mismatch |
| 5. Rules | Rewrite `guides/docs-workflow.md` (where things go, lifecycle, front matter), `work-and-release.md` (execute chunk names its system page), `CLAUDE.md` (routing table), `systems/template.md` (usage template) | An agent following only `CLAUDE.md` can place a new page and find a ruling |
| 6. Systems backfill | Per system, one chunk against the engine checkout: quick start and recipes from tests, API reference table, performance section. Order: scheduler, storage, render graph, actors, reactors, accel, diagnostics, package commits, GPU test harness | Each system page has quick start, at least two recipes, and a current `verified` commit |

Phases 0 to 5 are mechanical and can run in one or two sessions. Phase 6 needs the engine source and is ongoing work; it goes onto the progress board as chunks.

### 5.1 As built (2026-12-05)

| Phase | Commit | Result |
|---|---|---|
| 0, 1 | `298cf44` | `tools/parity.py`, `tools/move_pages.py` (links in fenced code are left alone: they quote other pages, like an ADR draft), `tools/path-map.yml` |
| 2 | `7b93f9c` | 192 pages moved, links rewritten, nav rebuilt as Systems / Topics / Plan / Decisions / Sources / Architecture / Guides. Parity: nothing missing; 3 exceptions, all rows of the generated progress board that were stale before the move |
| 3, 4 | `4c76662` | Pages tables on the topic hubs (rows moved from the architecture index, missing pages added); hubs for the three new topics; old architecture sources listed in `sources/index.md`; generated `map.md` and `decisions/index.md`; `related.py --id`; `map.py --check` in CI. `focus-worker-priority` moved from `systems/scheduler/` to the concurrency topic: it is a design waiting for acceptance, not a built system |
| 5 | `01a8305` | `CLAUDE.md` routing, `docs-workflow.md`, `work-and-release.md` (execute chunks owe a system page), usage-first system template, home page doors, "System pages owed" on the progress board |
| 6 | `e80b90b` | All 11 built systems' pages rewritten usage-first against engine `f4ed2f8db` (quick start, recipes with pitfalls, API reference, performance from existing measurements only, diagrams); new [uikit](../systems/uikit/index.md) page; 516 engine permalinks checked to resolve at that commit; every done execute chunk links its system page or states why it has none. 237 lines that were wrong at `f4ed2f8db` were corrected, each listed in `tools/parity-exceptions.txt` |

Not done, on purpose: the hubs' "Research summary" sections were not merged into `research.md`; they summarise the 2026-11-07 reports, `research.md` the 2026-12-01 evidence, so neither duplicates the other. Redirects (O2) were not added. The three new topics have no catalog rows (S65 to S67) or work pages yet; their chunks stay on the pages that held them.

## 6. Decisions on this plan

Answered by the owner 2026-12-05.

| # | Question | Answer |
|---|---|---|
| O1 | Topic folders (section 2.1) or keep type folders (`architecture/`, `plan/research/`, ...) and only add hubs and the register? | **Topic folders.** Type folders keep the split that causes the problem; hubs alone would be one more page to keep in sync. |
| O2 | Add `mkdocs-redirects` so old URLs keep working? | **Nice to have, not required.** Phase 1 adds it if it costs nothing more than a dependency line; no phase waits for it, and parity does not depend on it. Without it, the path map is still published under `guides/` so old links can be resolved by hand. |
| O3 | New topics `actors-and-scene` and `engine-loop` (and `editor-ui`, see O5): give them catalog ids (S65, S66) or attach to existing systems? | **New ids.** The catalog stays open to change under the rules in 2.7. |
| O4 | Precedence order in 2.3 | **As written in 2.3.** |
| O5 | Editor UI pages: under `vector-ui-uikit` or `editor-workflows`, or a new `editor-shell` topic? | **New `editor-ui` topic** (refined 2026-12-05): vector UI is the runtime (rendering method, processing and capture, how elements fuse, correct distinctions); editor UI design is design work on the interface. Both stay separate; see section 4. |
| O6 | Work-page decision rows get ids `D<system>.<n>`? | **Yes**, refined: existing rows already carry `Q` ids and keep them; `D` ids are for new decisions that answer no question. |
