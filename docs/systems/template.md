# System Page Template

Copy this structure into `systems/<system>/index.md`. A system page is the "how to use it" documentation for code that exists: someone who has never seen the system should be able to use it correctly from this page, and someone who has to change it should know where to start. Keep a section only if the system needs it; a small system can be one page, a large one splits into sub-pages (`guide.md`, `reference.md`, `benchmarks.md`, one page per subsystem) listed in `systems/index.md` and the nav. The [scheduler](scheduler/index.md) is the example of a split system, its [reference measurements](scheduler/benchmarks.md) of a performance page.

```markdown
# <System name>

**Status**: implemented | experimental | planned
**Verified against**: engine commit `<hash>`, <date>. Snippets compile against it; they are taken from `<test or sample files>`.
**Modules**: `Module.A`, `Module.B` (see the [module map](../../architecture/modules.md))
**Related**: the topic page, design and exploration pages (the reasons), ADRs

## Overview
What the system is for, when to use it and when not to, in a few sentences. One diagram of where it sits: what feeds it and what consumes its output.

## Quick start
The smallest complete code that does something useful, copied from a test or sample so it compiles at the verified commit.

## Concepts
The ideas a user must hold: lifetimes, ownership, threading and which lane or thread calls what, error handling. Diagrams (`hg-diagram` fences) and tables over prose.

## Recipes
Task-shaped snippets, one heading each: "Load a package asynchronously", "Add a render pass". Each says what it does, the code, and the pitfall that goes with it.

## Reference
The public API as a table (type or function, what it does, link to the header at the verified commit). Configuration options with defaults and where they are set.

## Performance
Measured numbers with hardware and build stated, budgets, what is expensive and how to avoid it. Charts where a trend matters.

## How it works
The data flow and the per-frame or per-load lifecycle. Name the key types and link their source files at the verified commit.

## Debugging
How to see what the system is doing: logs, capture tools, common failure signs and what they mean.

## Limits and known issues
What is missing, slow or fragile today. Link the issues.

## Changing it
Where to start, which tests exist, what else breaks.
```

Rules:

- Describe the code as it is, not as intended. Anything intended belongs on the topic's exploration or design page.
- Code links and snippets are permalinks to, or copies from, the verified commit, never `main`. When a later merge changes behaviour, update the page and the **Verified against** line in the same session (see [work and release](../guides/work-and-release.md#chunk-status-grammar)).
- Usage comes first: Overview, Quick start, Concepts and Recipes are what most readers need. How it works is for the person changing the system.
