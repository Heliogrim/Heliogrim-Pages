# ADR-0009: Explicit Allocators with a Debug-Only Global Hook

**Date**: 2026-11-08 (owner, Q08.1)
**Status**: accepted (recorded 2026-11-16)
**Source**: [#90](https://github.com/Heliogrim/Heliogrim-Engine/issues/90), [storage work page](../../topics/storage-streaming/work.md)

## Context

Memory per subsystem must be reported in traces and headless telemetry. The question was whether to override the global `operator new` or to route tracked allocations through explicit allocators.

## Decision

Explicit tagged allocators and arenas are the tracking mechanism. A global `operator new` hook exists in debug builds only, to find untagged allocations; it never ships in Playtest or Release tiers.

**Amendment (owner, 2026-12-10, W08.1)**: the hook may also be compiled into a dedicated verification build (a RelWithDebInfo tree with `HELIOGRIM_ALLOC_GATE=ON` and iterator debugging off) that runs the zero-allocation gate. The hook and its callback are paid for only in that target; standard Debug, Playtest, Release and shipped builds are unchanged.

## Alternatives Considered

### Global `operator new` override everywhere

- **Pros**: nothing escapes tracking.
- **Cons**: no tag information without a thread-local context, which is banned across fiber suspension points; third-party allocations pollute the numbers.
- **Why not**: tags must survive fiber migration, and only the call site knows them.

## Consequences

### Positive

- Tags are explicit at the call site and survive fiber migration.

### Negative

- Adoption is incremental; untagged code shows as "other" until migrated.

### Risks

- Vendored libraries with their own allocation paths stay outside the report unless given an allocator.
