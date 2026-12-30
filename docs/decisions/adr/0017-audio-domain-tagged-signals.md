# ADR-0017: Audio Signals Carry Their Domain

**Date**: 2026-11-03 (owner), recorded 2026-12-23
**Status**: accepted
**Source**: [audio exploration, section 10](../../topics/audio/audio-dsp-exploration.md#10-brainstorm-progress-2026-11-03), [audio runtime design, section 7](../../topics/audio/audio-runtime-design.md#7-signal-model)

## Context

Some effects work on samples, others on a spectrum. Converting between the two costs an FFT and adds latency. A chain that mixes both in an unlucky order converts more often than it has to.

## Decision

Every connection between DSP nodes carries its domain, time or spectral. Nodes declare whether they commute, and the graph compiler inserts the conversions and reorders commuting nodes to need fewer of them. In the first version only nodes whose parameters are all constant reorder (Q38.2).

## Alternatives Considered

### Reorder nodes with smoothed, time-varying gains as well (Q38.2)

- **Pros**: more chains can be reordered.
- **Cons**: a gain that moves during playback does not commute exactly with a filter or a spectral node.
- **Why not**: left out of the first version by the owner; an optimiser pass can add it later.

## Consequences

### Positive

- Adjacent spectral nodes share one conversion pair.
- Graph authors may connect nodes of different domains; the compiler inserts the conversion.

### Negative

- Every node must declare domain, commutativity and latency correctly; tests compare reordered with unreordered output.

### Risks

- Spectral processing is only approximately time-invariant, so reordered output matches within a tolerance, not exactly.
