# Research Sources

Per-topic evidence pages with Should / Can / Revisit / Ignore verdicts live under [Research](../topics/research-index.md) (2026-12-01); they link back into these reports.

Raw reports written by research agents on 2026-11-07 for the battle plan, followed by a verification pass the same day. Each report marks every claim by what was opened: `verified (full text)`, `verified (abstract/landing page)`, search-summary only (`[S]` or "(search)"), or `unverified`. The topic pages summarise them; decisions must cite claims verified from an opened page.

| Report | Covers | State after the verification pass |
|--------|--------|-----------------------------------|
| [Rendering core](research-rendering.md) | GPU-driven, visibility buffer, meshlets, render graphs, shadows, GI, OIT, materials, post | Bibliographic data confirmed for nearly all sources; Vulkan and FSR pages read in full; JCGT entries rest on listings; corrections: FrameGraph single speaker, MBOIT venue, Kuth claims |
| [World, weather, fluids, terrain](research-world.md) | Sky and clouds, fluids, ocean, terrain, foliage, particles, procedural generation | Bibliographic data confirmed from abstracts and course pages; corrections: Sea of Thieves uses FFT (SIGGRAPH 2018 talk), Niagara talk title and speaker, Hillaire 2016 venue, Nanite foliage version |
| [Shader IR, hot reload, build, plugins, crash](research-tooling.md) | Slang, SPIR-V, pipeline library, ORC JIT, Live++, Godot export, Unreal plugins, Crashpad, minidumps, Git LFS | Most docs pages read in full (Live++ pricing and limits, LFS locking, LSP, SPIRV-Tools, CMake export); corrections: cr.h state model, Ksplice and Kitsune, Artifact Signing rename |
| [Scheduling, streaming, open world, networking](research-runtime.md) | Fibers, DirectStorage, large world, MMO architecture, QUIC, snapshots, headless, determinism | RFC numbers, zstd table, Jolt and Rapier determinism docs confirmed; corrections: IoRing minimum build, Rapier determinism mechanism; MMO architecture claims still weak |
| [Physics, animation, navigation, DCC, input](research-simulation.md) | Jolt, cloth, animation, ACL, interchange, Recast, Enhanced Input, SDL3 | Jolt figures, ACL measurements, glTF and Detour sources read in full; corrections: PBD venue, Büttner venue, ORCA citation |
| [UI, editor, tooling, quality](research-editor-quality.md) | Vector UI, frameworks, undo, visual scripting, test automation, search, localisation, diagnostics, standards | Most tool and standards pages read; corrections: Slug library is proprietary (patent dedication unconfirmed), ICU MessageFormat 2 still a technical preview, Vello crate layout, libFuzzer maintenance mode |
| [SIGGRAPH 2025, 2024, 2022 papers](research-siggraph-2022-2025.md) | 44 owner-supplied papers (mostly TOG 44(4) and Conference Papers '25; some other venues flagged per entry) | Added 2026-11-22. Full text read per paper (no supplements); 14 CC BY, 1 CC BY-NC, 29 ACM copyright or no licence printed |
| [Open rendering topics](research-open-topics.md) | Web search for reliable sources on the gaps, conflicts and QSG questions of the 2019 to 2023 review: BRDF and materials, lights, micropolygon, GI, atmosphere and terrain | Added 2026-11-23. Peer-reviewed papers, SIGGRAPH courses, vendor specs and published talks only; each source marked verified (fetched) or listed |
| [Rendering core: materials](research-rendering-core-materials.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): materials, slabs, forward or deferred | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [Rendering core: visibility](research-rendering-core-visibility.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): hybrid raster, visibility buffer, occlusion culling | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [Rendering core: lights-shadows](research-rendering-core-lights-shadows.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): light types, many lights, shadows | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [Rendering core: gi-architecture](research-rendering-core-gi-architecture.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): GI systems, trace scene, far field | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [Rendering core: gi-probes](research-rendering-core-gi-probes.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): probe storage, placement, leaks, guiding | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [Rendering core: volumetrics-particles](research-rendering-core-volumetrics-particles.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): fog, god rays, clouds, VDB, particles | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [Rendering core: foliage](research-rendering-core-foliage.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): foliage | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [Rendering core: hair-fur](research-rendering-core-hair-fur.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): hair and fur | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [Rendering core: water-translucency](research-rendering-core-water-translucency.md) | Research report for the [rendering core exploration](../topics/render-graph-gpu-driven/rendering-core-exploration.md): water, refraction, translucency | Added 2026-12-09. Evidence level stated per source; patents screened by web search only |
| [SIGGRAPH 2019 to 2023, Filament, radiance cascades](research-siggraph-2019-2023.md) | 36 owner-supplied sources: 2021 and 2023 papers, Nanite, Lumen, GIBS, RDR2 and TLOU Part II talks, Filament PBR and Materials docs, radiance cascades and caching, the owner's MSc thesis | Added 2026-11-23. Full text read per source (decks as slide text and notes, no images); 1 CC BY, 1 CC BY-ND, the rest ACM copyright, all rights reserved or no licence printed |
| [Editor shell prior art](research-editor-shell.md) | Layout persistence, monitor fallback, where asset editors open, named layouts, docking, modality, notifications in Unreal, Unity, Godot, Blender, Houdini, Substance, JetBrains, Dear ImGui | Added 2026-11-24 for W43.5. Search-summary only (`[S]`); modality, focus and Visual Studio thin |
| [SIGGRAPH 2026 papers](research-siggraph-2026.md) | 40 owner-supplied papers (TOG 45(4) and Conference Papers '26): rendering, geometry, rigid and multibody, cloth and animation, fluids and terrain | Added 2026-11-22. Full text read per paper (no supplements); citation and licence per entry, six papers are CC BY-NC-ND |

## Reports behind single explorations

Written for one exploration or design, before the battle-plan reports; they were in `architecture/sources/` until 2026-12-05. Each report states its own verification labels.

| Report | Covers | Used by |
|--------|--------|---------|
| [Game Audio Middleware Feature Inventory: FMOD, Wwise, Steam Audio](audio-research-middleware.md) | FMOD, Wwise, Steam Audio feature inventory (2026-11-03) | [audio-dsp-exploration.md](../topics/audio/audio-dsp-exploration.md) |
| [Game audio optimisation landscape — research for Heliogrim audio engine](audio-research-optimisation.md) | Game audio optimisation landscape (2026-11-03) | [audio-dsp-exploration.md](../topics/audio/audio-dsp-exploration.md) |
| [Audio research: creative tools and open-source libraries](audio-research-tools-libs.md) | Audio creative tools and open-source libraries (2026-11-03) | [audio-dsp-exploration.md](../topics/audio/audio-dsp-exploration.md) |
| [Audio and DSP design review (raw, Gemini)](audio-dsp-gemini-review.md) | Raw external design review, unreviewed provenance | [audio-dsp-exploration.md](../topics/audio/audio-dsp-exploration.md) |
| [Bounding volumes and spatial queries (raw, Gemini)](bounding-volumes-gemini-review.md) | Raw external design review, unreviewed provenance | [bounding-volumes.md](../topics/actors-and-scene/bounding-volumes.md) |
| [Cross-object mutation semantics in parallel engines (desk research, 2026-11-18)](actor-mutation-research.md) | Cross-object mutation semantics in parallel engines (2026-11-18) | [actor-system.md](../topics/actors-and-scene/actor-system.md) |
| [Iterating same-type components in sealed archetype clusters: desk research](archetype-iteration-research.md) | Iterating same-type components in sealed archetype clusters (2026-11-18) | [actor-system.md](../topics/actors-and-scene/actor-system.md) |
| [Reactors: related work, genre matrix and scale estimate (exploration notes, 2026-11-28)](reactor-exploration-notes.md) | Reactors: related work, genre matrix, scale estimate (2026-11-28) | [reactor-design.md](../topics/actors-and-scene/reactor-design.md) |

## What is still open

Technique descriptions and performance numbers inside paper bodies were not read in most cases (abstract-level verification only). Items that still need a hand check before they back a decision:

1. ~~Slug patent dedication~~: confirmed 2026-12-01 from primary pages (dedicated 2026-03-17; reference shaders MIT/Apache with credit), see [vector UI research](../topics/vector-ui-uikit/research.md).
2. Nishanov P1364 conclusions (PDF unreadable to the agents).
3. JCGT bodies: DDGI, WBOIT, Visibility Buffer (page fetches returned empty).
4. Epic documentation pages that returned empty: Slate, Automation, Localization Dashboard, UE 5.0 release notes body, dedicated server flags.
5. MMO architecture talks (EVE, SpatialOS, Star Citizen, Dual Universe): still marketing or blog grade.
6. Slide decks not opened: Gyrling 2015, O'Donnell 2017, Schneider 2015 to 2023, Hillaire 2016.

Tracked as [#145](https://github.com/Heliogrim/Heliogrim-Engine/issues/145) on the engine repository.
