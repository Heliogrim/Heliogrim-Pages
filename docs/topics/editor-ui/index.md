# Editor UI Design

**Systems**: S67 (new 2026-12-05, catalog row pending in [systems to build](../../plan/systems.md))
**Status**: <span class="hg-status summary">plan</span>. Topic opened 2026-12-05 by the [docs consolidation](../../guides/docs-consolidation-plan.md); its pages were in `architecture/` before. No research or work page of its own yet: chunks for it are still on the pages that held them before.

Design work on the editor's user interface: shell and layout, screens, tool screens and their mockups in `assets/editor-ui/`, with the look set by the [design system](../../guides/design-system.md) and [brand identity](../../guides/brand-identity.md). How UI is rendered, processed and composed is the separate [vector UI and uikit](../vector-ui-uikit/index.md) topic; editor actions, picking and search are [editor workflows](../editor-workflows/index.md).

## Pages

Explorations, designs and reviews for this topic. The [map](../../map.md) lists every page with its type.

| Page | Status | Scope |
|------|--------|-------|
| [Editor UI screens](editor-ui-design.md) | <span class="hg-status design">design</span> accepted 2026-11-30 | Shared component language (tokens, field states, segments, checkbox, fixed-size rows, path field, token autocompletion), interaction behaviour per component and in combination, and five screens: import dialogs, properties panel, settings tab, Search Anywhere, reimport on disk change |
| [Editor UI and UX](editor-ui-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-16 | Editor shell, tabs, panels, asset tiles, in-place scene editing, current UI construction cost; identity accepted separately in [Brand identity](../../guides/brand-identity.md) |
| [Editor tool screens](editor-tools-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-12-01 | Autonomous run, awaiting owner review: shared graph, timeline, viewport/brush and ops kits; tool screens for materials, logic graphs, PCG, particles, animation and Sequence, texture, mesh and sculpt, gizmos and landscape brush, log, notifications, build, profiler, GPU capture, memory, version control |
| [Editor icon inventory](../../assets/editor-ui/icons/README.md) | generated 2026-12-20 | Every icon drawn in the mockups as one sprite, with a contact sheet and the owner's [icon picks](../../assets/editor-ui/icons/picks.md) (round 1, review still open) |
