# Heliogrim Pages: agent rules

MkDocs Material site. Conventions, layout, tools and the build check are in `docs/guides/docs-workflow.md`; read it first.

## Where to look

| Need | Look in |
|---|---|
| How to use or change a built system | `docs/systems/<system>/` |
| What to work on next | `docs/plan/progress.md`, then `docs/topics/<topic>/work.md` |
| Everything on one topic | `docs/topics/<topic>/index.md` (its Pages table lists the explorations, designs and reviews) |
| Is something decided, and where is the text that counts | `docs/decisions/index.md` (register and precedence), open ones in `docs/decisions/questions.md` |
| Evidence for a claim | `docs/topics/<topic>/research.md`, then the report in `docs/sources/` |
| Where an id is defined (`W38.2`, `Q38.1`, `S38`, `ADR-0011`, `ruling 44`) | `python tools/related.py --id <id>` |
| Which page is which | `docs/map.md` (generated: type, status, topic per page) |
| A page's old path from before 2026-12-05 | `tools/path-map.yml` |

## Where to write

- A new exploration, design or review goes into `docs/topics/<topic>/` as `<name>-exploration.md`, `<name>-design.md` or `<name>-review.md`, with a row in the topic's `index.md` Pages table and an entry in the nav.
- A raw research report goes into `docs/sources/`, with a row in `docs/sources/index.md`; the verdicts go into the topic's `research.md`.
- An owner decision is written where it was argued (ruling section, work-page Decisions table, ADR). Do not copy it elsewhere; the register finds it.
- **Code that lands updates its system page in the same session**: `docs/systems/<system>/` per `docs/systems/template.md` (usage first: quick start, recipes, then how it works), a current **Verified against** commit, and a link from the chunk's Result line. The progress board lists what is owed.
- A topic or system that should be added, split, merged or retired: propose it to the owner; never move pages on your own. Moves go through `tools/path-map.yml` and `tools/move_pages.py`.

## Find related pages before you write or answer

Topics cross over: an engine-loop or update-sync question touches the agent-sync exploration and the networking plan, the scene layer touches replication, and so on. A page's own text is never the whole picture.

Before editing a page, or answering a design question about one:

1. Run `python tools/related.py <page> [keywords ...]`. It lists links out, links in, pages sharing W/Q ids, and keyword hits.
2. Read every page in "Links out" and "Linked from" that is on the same topic, and the top pages by shared ids. At minimum read their Status line and the sections that mention the ids or keywords.
3. If you are a subagent given a list of "pages to read", treat it as a starting point, not the limit. Run step 1 anyway.
4. When your text contradicts or refines another page, link it and say which one wins (see the precedence in `docs/decisions/index.md`), or flag the conflict to the owner. Never restate a topic as if no other page exists.
5. When you add a link to page B from page A, check whether B should link back.

## Before you finish

`python -I tools/gen_progress.py`, `python -I tools/map.py --check` and `uvx --with mkdocs-material==9.5.50 mkdocs build --strict` must pass. After moving or merging pages, `python -I tools/parity.py <commit before the change>` must report nothing missing that is not listed in `tools/parity-exceptions.txt`.
