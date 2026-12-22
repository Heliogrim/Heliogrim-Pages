# Systems

How each engine system works, written for someone who has to change it. Explorations argue what *could* be built; system pages describe what *is* built, and say which engine commit they were checked against.

| System | Status | Modules |
|--------|--------|---------|
| [Accel shader toolchain](accel/index.md): [ASL](accel/asl.md), [IR and passes](accel/ir.md), [compiler](accel/compiler.md) | <span class="hg-status design">experimental</span> | `Engine.Accel.Lang`, `Engine.Accel.Compile` |
| [Scheduler](scheduler/index.md): [fibers and workers](scheduler/fibers-and-workers.md), [lanes and priority](scheduler/lanes.md), [waitables](scheduler/waitables.md), [futures](scheduler/futures.md), [affine threads](scheduler/affine-threads.md), [task graph](scheduler/task-graph.md) | <span class="hg-status accepted">implemented</span> | `Engine.Scheduler`, `Engine.Async`, `Heliogrim/Async` |
| [Storage](storage/index.md) | <span class="hg-status accepted">implemented</span> (sync and async IOCP, [#180](https://github.com/Heliogrim/Heliogrim-Engine/pull/180) merged) | `Engine.Storage*` |
| [Observability](observability/index.md) | <span class="hg-status accepted">implemented</span> (spans, trace file, converter with worker view, merged 2026-12-17) | `Engine.Observability*`, `Tool.Trace.Main` |
| [Memory](memory/index.md) | <span class="hg-status accepted">implemented</span> (render and reflow, merged 2026-12-15) | `Engine.Memory` |
| [Package commits](package-commits/index.md) | <span class="hg-status accepted">implemented</span> (Windows; on `master` via [PR #268](https://github.com/Heliogrim/Heliogrim-Engine/pull/268)) | `Engine.Storage.Package`, `Engine.Resource.Blob`, `Engine.IO.Dispatcher` |
| [Diagnostics](diagnostics/index.md) | <span class="hg-status design">experimental</span> | `Engine.Diagnostics`, `Engine.Logging` |
| [Actors](actors/index.md) | <span class="hg-status design">experimental</span> | `Heliogrim` (public actor API), `Engine.ACS`, `Engine.Level`, `Engine.Scene.Game` |
| [Reactors](reactors/index.md) | <span class="hg-status design">experimental</span> (core only, [PR #350](https://github.com/Heliogrim/Heliogrim-Engine/pull/350) merged) | `Engine.ACS` (`Reactor/`) |
| [Render graph](render-graph/index.md) | <span class="hg-status accepted">implemented</span> (v2 merged 2026-12-04; legacy graph deleted 2026-12-05, [#298](https://github.com/Heliogrim/Heliogrim-Engine/issues/298)) | `Engine.Graphics.RenderGraph*`, `Engine.Graphics.Render.Passes` |
| [GPU test harness](gpu-test-harness/index.md) | <span class="hg-status design">experimental</span> | `Engine.Graphics.Gpu.Test` |
| [Uikit](uikit/index.md) | <span class="hg-status accepted">implemented</span> (runtime core, routing and focus, authoring core; description tree experimental) | `Engine.Reflow`, `Engine.Reflow.Attributes`, `Engine.Reflow.Theming`, `Engine.Reflow.Uikit`, `Engine.Reflow.Schedule`, `Engine.Reflow.Components` |
| [Micropoly renderer](micropoly-renderer/index.md) | <span class="hg-status planned">planned</span> | none in the engine yet |
| [Animation pipeline](animation-pipeline/index.md) | <span class="hg-status planned">planned</span> | none in the engine yet |

Statuses: <span class="hg-status accepted">implemented</span> written and checked against the code · <span class="hg-status design">experimental</span> exists but changes often · <span class="hg-status planned">planned</span> page or system not there yet.

New pages start from the [page template](template.md) and are added to this table, to `nav` in `mkdocs.yml`, and to the [timeline](../plan/timeline.md) log. Overview of all modules: [module map](../architecture/modules.md).
