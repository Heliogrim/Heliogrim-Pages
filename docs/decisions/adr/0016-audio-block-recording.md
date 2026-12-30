# ADR-0016: Audio Graphs Execute as Recorded Command Buffers

**Date**: 2026-11-03 (owner), recorded 2026-12-23
**Status**: accepted
**Source**: [audio exploration, section 10](../../topics/audio/audio-dsp-exploration.md#10-brainstorm-progress-2026-11-03), [audio runtime design, section 9](../../topics/audio/audio-runtime-design.md#9-graph-description-compilation-and-command-buffers)

## Context

The device thread renders a block about every 5 ms and must not allocate, lock or wait. Sound graphs and mixer banks change rarely while playing, but their parameters change constantly. Many voices use the same graph.

## Decision

We compile a graph into a command buffer once per graph change and replay it every block. `Live` parameters come from a table read per block and are never recorded. Voices of one graph share a buffer, each with its own state block.

## Alternatives Considered

### Re-record every block, as the render path does per frame

- **Pros**: one model for audio and graphics.
- **Cons**: recording cost in every block for a graph that did not change.
- **Why not**: the graph is stable between edits, so the work is wasted on the thread with the tightest deadline.

## Consequences

### Positive

- The device thread walks a flat list, with no graph traversal.
- Compilation can run at cook time; the client only fills in values that depend on the device rate.

### Negative

- A structural change needs a compile and a bank swap; it is heard after a short crossfade.
- The compiled format is versioned with the engine and must be cooked again when it changes.

### Risks

- State handover on a swap is the hard part; the design limits it to one crossfading bank at a time.
