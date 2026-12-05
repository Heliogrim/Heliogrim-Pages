# Volumetric Sky, Clouds, Fog and Weather Simulation

**Systems**: S21, S32 · **Track** B, C · **Milestone** M3
**Status**: <span class="hg-status summary">plan</span>. Research from [world](../../sources/research-world.md) section 1 (all unverified; the Hillaire 2020 PDF exceeded the fetch limit, since read in [open topics](../../sources/research-open-topics.md#sky-atmosphere)).
**Research**: [evidence base with Should / Can / Revisit / Ignore verdicts](research.md) (2026-12-01).
**Work**: [work packages and owner decisions](work.md).

## Target

Sky, atmosphere, clouds and fog come from one physically based model driven by a weather state that changes over time and space and is replicated cheaply. Weather simulation drives wind for foliage, sails and particles, precipitation for terrain and ocean, and wetness for materials. Effects are bounded by terrain layers (S29) so a cave has its own weather.

## Current state (checked 2026-11-07)

- `SkyBoxPass` with `sky.vs.asl` and `sky.fs.asl` draws a static sky. No atmosphere, clouds, fog or weather state.

## Research summary (all unverified)

- Sky and atmosphere: Hillaire 2020 (EGSR) with small transmittance, multiple-scattering and sky-view LUTs plus a camera-aligned aerial-perspective froxel volume; fully dynamic time of day at low cost; Hillaire 2016 (Frostbite) as the earlier production system with a unified volumetric framework; Bruneton and Neyret 2008 as the precomputed reference. Hillaire 2020 verified 2026-11-23: LUTs 256×64, 200×100, 32³ aerial perspective over 32 km, 32² multi-scattering, 0.31 ms at 720p on a GTX 1080; MIT reference code ([sky and atmosphere](../../sources/research-open-topics.md#sky-atmosphere)).
- Clouds: Horizon Zero Dawn (Schneider 2015, 2017) raymarched Perlin-Worley density with a weather map, height gradients per cloud type, temporal reprojection at reduced resolution; Nubis3 (2023) voxel-based authored volumes.
- Red Dead Redemption 2 ([source](../../sources/research-siggraph-2019-2023.md#rdr2-atmosphere), SIGGRAPH 2019, read 2026-11-23): froxels to 160 m plus a half-resolution raymarch beyond, about 2.6 ms on base PS4 across seven passes; the closest shipped match to this plan.
- Froxel fog (Wronski 2014, Hillaire 2015): a frustum-aligned 3D texture with light and media injection, front-to-back integration, temporal jitter and reprojection. It doubles as the lighting volume for particles and underwater.
- Precipitation: camera-local particle shells and a top-down occlusion map so rain stops indoors; wetness as material parameters and puddle masks.
- Wind: a low-resolution vector field from noise, gusts and storm vectors sampled by foliage, cloth, particles and the ocean; shipped games drive it from a scalar weather state rather than a fluid simulation.
- Weather state: authored states with transitions driving coverage, fog, wind, wetness and audio; region-based maps in open-world titles.
- SIGGRAPH 2026 ([source](../../sources/research-siggraph-2026.md#p3811369)): Gabor Fields store authored clouds in 1 to 2 MB with built-in LOD, but trace slower than voxel grids; watch item for the voxel-authored cloud option.
- SIGGRAPH 2025 ([source](../../sources/research-siggraph-2022-2025.md#p3730928)): Multi-Dimensional Procedural Wave Noise (TOG 44(4)) fills a 256³ 3D texture in 2.6 ms against 5.6 ms for fractal Perlin and 15.15 ms for Worley on an RTX 3090; spike candidate for cloud noise.

## Guidance

### S21 Volumetric sky, atmosphere, clouds, fog

- Build the Hillaire 2020 LUT pipeline first: it is small compute passes with fixed resources, a clean first consumer of the compute pipeline (S12) and the render graph (S14).
- Froxel volume as shared infrastructure: fog, local volumetrics, cloud shadows, particle lighting (S24) and underwater (S30) all read it; transparency (S22) applies it. The local-light froxel grid (QSG.7) may share its slice function ([Filament §8.4](../../sources/research-siggraph-2019-2023.md#filament), QSG.15). Frostbite aligns fog tiles to light tiles ([froxel slice sharing](../../sources/research-open-topics.md#froxel-slice-sharing)).
- Clouds: quarter-resolution raymarch with temporal reprojection from day one; weather map from S32; cloud shadows onto terrain and ocean through a projected transmittance map; a hard time budget enforced by the trace.
- Bounded volumes: the froxel integration respects layer volumes (S29) so weather media stop at a cave ceiling.

### S32 Weather simulation

- State: a replicated, low-bandwidth structure `{ seed, state id, transition start, target state, region }` per region; clients derive sky, clouds, fog, wind, wetness and audio deterministically from it (MMO-friendly).
- Wind field service: a pure function of position, time and state on the CPU (server authoritative, used by sailing and gameplay) with a matching GPU field texture for foliage, particles and ocean spectra; both derived from the same noise and state so they agree within tolerance.
- Precipitation: occlusion map rendered top-down around each viewer from terrain and static geometry; coherence with live terrain edits (S28) through dirty-tile invalidation.
- Wetness and puddles: material parameters driven by precipitation accumulation and terrain flow maps (S33 can bake flow). The drainage area from the erosion bake is that flow map ([amplification](../../sources/research-siggraph-2019-2023.md#p3658200)).

## Done when

- A day cycle with a weather transition from clear to storm runs with correct sky, cloud and fog changes; cloud shadows move over terrain and ocean; frame cost stays within the budget recorded in the issue.
- Rain stops under a roof; a cave layer shows no precipitation and its own fog.
- Server and client wind samples at 1,000 random points agree within the stated tolerance.

## Open decisions

- Cloud technique (Horizon-style raymarch versus voxel-authored Nubis3-style) after a spike.
- Froxel resolution and slice distribution for the target view distance. RDR2 used 160×88×64 to 160 m and a raymarch beyond ([source](../../sources/research-siggraph-2019-2023.md#rdr2-atmosphere)). Conflict with the Q21.1 2 km default; W21.0 measures both, see [conflicts](../../sources/research-siggraph-2019-2023.md#conflicts-with-the-plan). Shipped sources keep froxels short and hand distance to the aerial-perspective volume and height fog; recommended change to Q21.1: see [froxel range](../../sources/research-open-topics.md#froxel-range).
- Whether weather regions are terrain tiles or authored volumes.
