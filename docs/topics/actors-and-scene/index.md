# Actors and Scene

**Systems**: S65 (new 2026-12-05, catalog row pending in [systems to build](../../plan/systems.md))
**Status**: <span class="hg-status summary">plan</span>. Topic opened 2026-12-05 by the [docs consolidation](../../guides/docs-consolidation-plan.md); its pages were in `architecture/` before. No research or work page of its own yet: chunks for it are still on the pages that held them before.

The actor and component system (ACS): archetype storage, pooled actors, handles and identity, reactors, the scene layer and spatial index, bounding volumes. How it works today is on the [actors](../../systems/actors/index.md) and [reactors](../../systems/reactors/index.md) system pages; replication of actors is under [networking](../networking-mmo/index.md).

## Pages

Explorations, designs and reviews for this topic. The [map](../../map.md) lists every page with its type.

| Page | Status | Scope |
|------|--------|-------|
| [Sealed actor archetypes](actor-archetypes-design.md) | <span class="hg-status design">design</span> approved 2026-11-03 | Actor storage and dispatch |
| [Actor system](actor-system.md) | <span class="hg-status exploration">exploration</span> | Archetype storage, dispatch, causality, serialization |
| [ACS pool and storage](acs-storage-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-30 | W02.20: a handle and a space for every actor; pools stay behind the handle table, handle order is not memory order, saved data holds guids (rulings 44 to 53, owner) |
| [NPC brain tick](brain-tick-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-12-07 | When and how the `Brain` component (BT plus SM) ticks: reaction latency, rate tiers, sleep and budgets, authority, latent requests, placement in the W02.11 step |
| [Bounding volumes](bounding-volumes.md) | <span class="hg-status exploration">exploration</span> | Spatial queries |
| [Scene layer and spatial index](scene-layer-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-14 | How the scene mediates changes (CRUD fan-out, change log, change ticks, replicas, observers) and whether a central spatial index fits; current state, scenarios, comparison, migration (W02.11) |
| [Scene change stream](scene-change-stream-design.md) | <span class="hg-status design">design</span> accepted 2026-12-27 | W02.21: how physics and render learn what changed in the scene, without visiting every object |
| [How scene changes are recorded](scene-change-options-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-12-28 | W02.21: the techniques that were compared, their times, why dense change numbers were chosen, what they cost |
| [How scene change numbers work](scene-change-numbers.md) | <span class="hg-status summary">explanation</span> | W02.21: when change numbers are given out, how they are stored and how a reader finds changes, with diagrams and one example |
| [Pointer sets](pointer-sets-exploration.md) | <span class="hg-status closed">closed</span> 2026-11-04 | Result: keep ankerl, [ADR-0001](../../decisions/adr/0001-pointer-sets.md) |
| [Cross-Actor Mutation: Tick Rule, Sends and Reactors (Design, W02.18)](reactor-design.md) | <span class="hg-status design">design</span> written 2026-11-29 from the owner's rulings 1 to 42 in [actor system](actor-system.md) 4.5 (work chunk W02.18) | |
