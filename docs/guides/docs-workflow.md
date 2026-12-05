# Working on These Docs

## Preview locally

The site needs MkDocs and the Material theme at the version pinned in `requirements.txt`. With `uv`, nothing has to be installed globally:

```powershell
uvx --with mkdocs-material==9.5.50 mkdocs serve
```

The site opens at `http://127.0.0.1:8000` and reloads on save.

!!! warning "A bare `mkdocs` tool is not enough"
    `uv tool install mkdocs` installs MkDocs without Material, and the build stops with `Unrecognised theme name: 'material'`. Install the theme with it: `uv tool install mkdocs --with mkdocs-material==9.5.50`.

## Check before you push

```powershell
uvx --with mkdocs-material==9.5.50 mkdocs build --strict
```

CI runs the same command. `--strict` turns warnings, such as a broken link or an anchor that does not exist, into failures, so nothing broken is published.

## Where things go

Every fact has one home, chosen by what it is; every topic has one folder that links to all of it. The full reasoning is in the [consolidation plan](docs-consolidation-plan.md).

| Content | Location |
|---------|----------|
| How a built system works and how to use it | `docs/systems/<system>/` (template: [system page](../systems/template.md)) |
| Everything on one topic: hub, evidence with verdicts, work packages, explorations, designs, reviews | `docs/topics/<topic>/`: `index.md`, `research.md`, `work.md`, `<name>-exploration.md`, `<name>-design.md`, `<name>-review.md` |
| Raw research reports | `docs/sources/` (one library for all topics) |
| ADRs and open questions for the owner | `docs/decisions/adr/`, `docs/decisions/questions.md` |
| Vision, target architecture, catalog, roadmap, progress, timeline, legal register | `docs/plan/` |
| Cross-cutting architecture (module map, module layout, code documentation) | `docs/architecture/` |
| How-to documents for this site and the workflow | `docs/guides/` |
| Contribution paths | `docs/contribute/` |

A page about two topics lives in the one it mainly serves and links the other in its first lines. New pages must be added to `nav` in `mkdocs.yml`, and a page in a topic folder must be listed in the Pages table of the topic's `index.md`.

The topic list and the [systems catalog](../plan/systems.md) can change: topics and systems are added, split, merged or retired when the work shows the split is wrong. An agent proposes the change, the owner approves it. Ids are never reused; pages move with `tools/move_pages.py` after adding a line to `tools/path-map.yml`, which keeps the old path on record ([plan, 2.7](docs-consolidation-plan.md#27-topics-and-systems-can-change)).

## Generated pages and tools

| Command | What it does |
|---|---|
| `python -I tools/gen_progress.py` | Writes `plan/progress.md` from the catalog, the roadmap and the chunk headings on `topics/*/work.md`, including the system pages owed |
| `python -I tools/map.py --check` | Writes `map.md` (every page with type, status and topic) and `decisions/index.md` (the decision register); fails if a topic page is missing from its hub or a page is missing from the nav |
| `python tools/related.py <page> [keyword ...]` | Links out, links in, pages sharing W/Q ids, keyword hits; run it before editing a page |
| `python tools/related.py --id W38.2` | Where an id (`W..`, `Q..`, `S..`, `ADR-..`, `ruling 44`) is defined and which pages mention it |
| `python -I tools/parity.py <commit>` | Checks that every content line and URL of `<commit>` still exists; run it after moving or merging pages |

CI runs the first two before the strict build. Never edit `progress.md`, `map.md` or `decisions/index.md` by hand.

## Conventions

- Start each page with a `**Status**:` line; the map and the register read it. Use `<span class="hg-status exploration">exploration</span>` chips only in index tables.
- Say what was checked against the source, and on which date.
- Decisions: their text stays where they were argued. The [decision register](../decisions/index.md) points to them and states which kind wins over which.
- Commit messages follow `docs(scope): summary`, for example `docs(storage-streaming): add texture storage design`.
- Specs for changes in flight belong in engine repository issues, not here.

## Publishing

Every push to `main` runs `.github/workflows/pages.yml`: build with `--strict`, upload, deploy to GitHub Pages. The repository's Pages source must be set to *GitHub Actions* (Settings, Pages).
