# Engine Loop and Frame

**Systems**: S66 (new 2026-12-05, catalog row pending in [systems to build](../../plan/systems.md))
**Status**: <span class="hg-status summary">plan</span>. Topic opened 2026-12-05 by the [docs consolidation](../../guides/docs-consolidation-plan.md); its pages were in `architecture/` before. No research or work page of its own yet: chunks for it are still on the pages that held them before.

The frame and its stages: stage access and ordering, frame pacing, frame-safe resource access, start and stop. The scheduler it runs on is under [concurrency and fibers](../concurrency-fibers/index.md).

## Pages

Explorations, designs and reviews for this topic. The [map](../../map.md) lists every page with its type.

| Page | Status | Scope |
|------|--------|-------|
| [Engine loop](engine-loop-exploration.md) | <span class="hg-status exploration">exploration</span> 2026-11-14 | The frame as intended, data dependencies, other engines' loops, fixed step and overload, render on a snapshot, UI and scene render cycle (W02.11) |
| [Engine stop teardown](engine-stop-teardown-exploration.md) | <span class="hg-status closed">closed</span> implemented 2026-11-27 (PR #264) | Stop vs. in-flight frames: ownership retire, stage-owned teardown on `CorePipeline::Teardown` (#178) |
| [Frame Pacing](frame-pacing-exploration.md) | <span class="hg-status exploration">exploration</span> written 2026-12-03, waiting for owner review | |
| [Frame-Safe Resource Access](frame-safety-design.md) | <span class="hg-status design">design</span> draft 2026-12-04 | |
