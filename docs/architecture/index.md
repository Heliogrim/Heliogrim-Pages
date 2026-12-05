# Architecture

Overview documents for the engine and editor systems. Exploration notes are not decisions; accepted parts move to [`adr/`](../decisions/adr/README.md), and what is built is described under [Systems](../systems/index.md). Priorities and order of work live in the [battle plan](../plan/index.md); the [timeline](../plan/timeline.md) logs what happened when.

<span class="hg-status exploration">exploration</span> options and evidence, nothing decided · <span class="hg-status design">design</span> a chosen direction · <span class="hg-status closed">closed</span> kept for the record · <span class="hg-status summary">summary</span> cross-cutting overview

Pages on one topic (explorations, designs, reviews) live in that topic's folder under [Topics](../topics/index.md), each listed on its topic page. This page keeps what cuts across all topics.

## Designs

| Page | Status | Scope |
|------|--------|-------|

| [Module layout](module-layout-design.md) | <span class="hg-status closed">closed</span> implemented 2026-11-24 (PR #233) | Acyclic bundle layout for C++ modules: Heliogrim is the top-only facade (R1), actor/component bases and archetypes into Engine.ACS, prebuilt components per domain (`Engine.*.Components`), `Heliogrim.Actors`, `Engine.Graphics.Types`, graphics base/front split, Reflow sub-projects |

## Explorations

| Page | Status | Scope |
|------|--------|-------|

| [Code documentation](code-documentation.md) | <span class="hg-status exploration">exploration</span> | Symbol-level reference without annotations in the engine |

## Overviews

| Page | Status | Scope |
|------|--------|-------|
| [Module map](modules.md) | <span class="hg-status summary">generated</span> | Modules, groups and links, from the engine's CMake targets |
| [Timeline](../plan/timeline.md) | <span class="hg-status summary">summary</span> | Dated log of explorations, designs, decisions and merges |
| [Battle plan](../plan/index.md) | <span class="hg-status summary">plan</span> | Vision, target architecture, systems catalog, roadmap and per-topic research and guidance |

Raw research behind some pages lives under *Sources* in the navigation.
